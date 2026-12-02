# -*- coding: utf-8 -*-
"""
Vetorização das áreas do mapa de calor (v1.4.0) — "poligonizar as áreas
afetadas e as não afetadas".

Para o índice escolhido, classifica cada pixel válido em:

- AFETADA   — vigor baixo/muito baixo (índice < -0.05: faixas laranja e
              vermelha da rampa; o usuário estimar tamanho em ha para
              replantio/tratamento);
- NÃO AFETADA — vigor moderado/bom/ótimo (índice >= -0.05: amarelo-esverdeado
              e verdes).

Cada classe é vetorizada com gdal.Polygonize em GeoPackage (subpasta de
execução), com campo de ÁREA EM HECTARES por polígono (calculada pela
geometria real da feição — QgsGeometry.area() em m² ÷ 10000). A camada é
carregada no QGIS com o somatório por classe no NOME (ex.: "Áreas afetadas —
2,34 ha") para o total ficar visível sem abrir tabela de atributos, e as
áreas por polígono ficam no campo "area_ha" (ordenável/filtrável).

Qt5/Qt6: estilo por QgsFillSymbol.createSimple (nunca setFillColor do
QgsLayoutItemShape, removido no Qt6).
"""

import os

import numpy as np
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsField,
    QgsFillSymbol,
    QgsGeometry,
    QgsProject,
    QgsSingleSymbolRenderer,
    QgsVectorLayer,
)

from .qt_compat import TIPO_DOUBLE

CLASSES = (
    # (chave, rotulo, condição, cor de contorno, preenchimento)
    ("afetada", "Áreas afetadas", lambda a: a < -0.05, "#d7191c", "255,120,120,110"),
    ("nao_afetada", "Áreas não afetadas", lambda a: a >= -0.05, "#1a9641", "150,220,160,70"),
)

LIMIAR_AFETADA = -0.05


def _mascara_classe(arr, condicao):
    masc = np.zeros(arr.shape, dtype=np.uint8)
    masc[np.isfinite(arr) & condicao(arr)] = 1
    return masc


def _vetorizar_mascara(caminho_gpkg, nome_tabela, mascara, extent_tupla, authid):
    """Grava a máscara binária e roda gdal.Polygonize → GeoPackage.

    Retorna a lista de geometrias WKB (as feições do GeoPackage).
    """
    from osgeo import gdal, ogr, osr

    if os.path.exists(caminho_gpkg):
        try:
            ogr.GetDriverByName("GPKG").DeleteDataSource(caminho_gpkg)
        except Exception:
            pass

    altura, largura = mascara.shape
    xmin, ymin, xmax, ymax = (float(v) for v in extent_tupla)
    driver = gdal.GetDriverByName("GTiff")
    if driver is None:
        raise RuntimeError("Driver GTiff indisponível nesta instalação do QGIS")
    caminho_mask = caminho_gpkg.replace(".gpkg", "_mascara.tif")
    ds = driver.Create(caminho_mask, largura, altura, 1, gdal.GDT_Byte)
    if ds is None:
        raise RuntimeError("não foi possível criar a máscara para vetorizar")
    ds.SetGeoTransform([xmin, (xmax - xmin) / largura, 0.0, ymax, 0.0, -(ymax - ymin) / altura])
    if authid:
        try:
            ds.SetProjection(authid)
        except Exception:
            pass  # sem CRS válido: vetor sem projeção
    banda = ds.GetRasterBand(1)
    banda.WriteArray(mascara)
    banda.FlushCache()

    srs = None
    if authid:
        srs = osr.SpatialReference()
        try:
            srs.SetFromUserInput(authid)
        except Exception:
            srs = None

    driver_vec = ogr.GetDriverByName("GPKG")
    ds_vec = driver_vec.CreateDataSource(caminho_gpkg)
    camada_ogr = ds_vec.CreateLayer(nome_tabela, srs, ogr.wkbPolygon)
    camada_ogr.CreateField(ogr.FieldDefn("valor", ogr.OFTInteger))
    # Passando a própria banda como máscara, só pixels == 1 viram polígonos
    gdal.Polygonize(banda, banda, camada_ogr, 0)
    n_feicoes = camada_ogr.GetFeatureCount()
    wkbs = []
    camada_ogr.ResetReading()
    for _i in range(n_feicoes):
        feat = camada_ogr.GetNextFeature()
        if feat is None:
            continue
        geom = feat.GetGeometryRef()
        if geom is not None:
            wkbs.append(bytes(geom.ExportToWkb()))
        feat = None
    camada_ogr = None
    ds_vec = None
    ds = None
    try:
        os.remove(caminho_mask)
    except OSError:
        pass
    return wkbs


def _area_ha_de_wkb(wkb, authid):
    """Área da feição em hectares (geometria real, não contagem de pixels).

    A área é calculada no CRS da feição (m² → ha). Quando o CRS não é
    métrico (graus), a área é medida reprojetando para UTM 22S (EPSG:31982,
    CRS de referência do projeto).
    """
    try:
        geom = QgsGeometry.fromWkb(wkb)
        if geom.isNull() or geom.isEmpty():
            return 0.0
        crs_fonte = QgsCoordinateReferenceSystem(authid) if authid else None
        if crs_fonte is None or not crs_fonte.isValid():
            return max(0.0, geom.area() / 10000.0)
        try:
            unidade = crs_fonte.mapUnits()
            from .qt_compat import UNIDADE_GRAUS, UNIDADE_METROS

            if unidade == UNIDADE_METROS:
                return max(0.0, geom.area() / 10000.0)
            if unidade == UNIDADE_GRAUS:
                crs_destino = QgsCoordinateReferenceSystem("EPSG:31982")
                if crs_destino.isValid():
                    transf = QgsCoordinateTransform(
                        crs_fonte, crs_destino, QgsProject.instance()
                    )
                    g2 = QgsGeometry(geom)
                    g2.transform(transf)
                    return max(0.0, g2.area() / 10000.0)
            # pés e outras unidades: fator linear
            fator = crs_fonte.convertUnitToMeters()
            return max(0.0, geom.area() * fator * fator / 10000.0)
        except Exception:
            return max(0.0, geom.area() / 10000.0)
    except Exception:
        return 0.0


def _carregar_camada_poligonos(caminho_gpkg, nome_tabela, nome_camada, cor, wkbs):
    """Camada vetorial final com campo area_ha por polígono; retorna-a."""
    camada = QgsVectorLayer(
        "{}|layername={}".format(caminho_gpkg, nome_tabela), nome_camada
    )
    if not camada.isValid():
        return None, "camada {} criada, mas inválida no QGIS".format(nome_tabela)

    # campo de área em hectares (o usuário quer estimar tamanho em ha)
    try:
        from qgis.core import QgsVectorLayerEditBuffer  # noqa: F401

        ok_campo = camada.dataProvider().addAttributes(
            [QgsField("area_ha", TIPO_DOUBLE, len=12, prec=4)]
        )
        camada.updateFields()
    except Exception:
        ok_campo = False

    total_ha = 0.0  # inicializado antes do try: no caminho de exceção o
    # retorno (camada, total_ha) não pode referenciar nome indefinido
    try:
        camada.startEditing()
        idx = camada.fields().indexOf("area_ha") if ok_campo else -1
        for wkb in wkbs:
            area_ha = _area_ha_de_wkb(wkb, camada.crs().authid())
            total_ha += area_ha
            feat = QgsFeature(camada.fields())
            feat.setGeometry(QgsGeometry.fromWkb(wkb))
            if idx >= 0:
                feat.setAttribute(idx, round(area_ha, 4))
            camada.addFeature(feat)
        camada.commitChanges()

        # renomeia a camada para o somatório ficar visível sem abrir atributos
        try:
            camada.setName("{} — {:.2f} ha".format(nome_camada, total_ha))
        except Exception:
            camada.setName(nome_camada)
        simbolo = QgsFillSymbol.createSimple(
            {
                "color": cor.split(",")[0] + "," + cor.split(",")[1] + ","
                + cor.split(",")[2] + "," + cor.split(",")[3],
                "outline_color": cor.split(",")[0] + "," + cor.split(",")[1] + ","
                + cor.split(",")[2],
                "outline_width": "0.6",
                "outline_width_unit": "MM",
            }
        )
        camada.setRenderer(QgsSingleSymbolRenderer(simbolo))
        camada.triggerRepaint()
    except Exception:
        from .qt_compat import registrar_erro

        registrar_erro("Falha ao gravar áreas nos polígonos " + nome_camada)
        camada.setName(nome_camada)
        try:
            camada.rollBack()
        except Exception:
            pass

    QgsProject.instance().addMapLayer(camada, True)
    return camada, total_ha


def poligonizar_areas(
    array,
    extent_tupla,
    pasta_execucao,
    authid="",
    limiar=-0.05,
    prefixo="areas",
):
    """Poligoniza as classes afetada/não afetada do mapa de calor (v1.4.0).

    array:        array 2D do índice normalizado -1..1 (NaN = NoData).
    extent_tupla: (xmin, ymin, xmax, ymax) da extensão do mapa.
    limiar:       divisor de classes (padrão -0.05 = início de "vigor
                  moderado"; abaixo disso é área afetada).

    Retorna (resultado, erros) — resultado é dict:
    {"afetada":     (QgsVectorLayer|None, total_ha|None),
     "nao_afetada": (QgsVectorLayer|None, total_ha|None)}
    para o relatório citar os totais e o QGIS mostrar por polígono.
    """
    erros = []
    if array is None:
        return {}, ["sem valores do índice para poligonizar as áreas"]
    try:
        arr = np.asarray(array, dtype=np.float32)
    except Exception:
        return {}, ["valores do índice corrompidos no cache da sessão"]
    if arr.ndim != 2 or arr.shape[0] < 1 or arr.shape[1] < 1:
        return {}, ["valores do índice vazios"]
    if not extent_tupla or len(extent_tupla) != 4:
        return {}, ["sem a extensão geográfica do voo"]
    try:
        xmin, ymin, xmax, ymax = (float(v) for v in extent_tupla)
    except (TypeError, ValueError):
        return {}, ["extensão geográfica do voo inválida"]
    if xmax <= xmin or ymax <= ymin:
        return {}, ["extensão geográfica do voo inválida"]

    os.makedirs(pasta_execucao, exist_ok=True)
    try:
        from osgeo import gdal  # noqa: F401 — valida a disponibilidade
        from osgeo import ogr
    except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
        return {}, ["GDAL/OGR indisponível nesta instalação do QGIS ({})".format(exc)]

    limiar = float(limiar if limiar is not None else LIMIAR_AFETADA)
    resultado = {}
    for chave, rotulo, condicao, cor, _preench in CLASSES:
        # condição é recalculada com o limiar escolhido pelo usuário
        if chave == "afetada":
            cond = lambda a, lim=limiar: a < lim  # noqa: E731
        else:
            cond = lambda a, lim=limiar: a >= lim  # noqa: E731
        masc = _mascara_classe(arr, cond)
        if not masc.any():
            resultado[chave] = (None, None)
            continue

        caminho_gpkg = os.path.join(pasta_execucao, "{}_{}.gpkg".format(prefixo, chave))
        try:
            wkbs = _vetorizar_mascara(
                caminho_gpkg, "areas_" + chave, masc, (xmin, ymin, xmax, ymax), authid
            )
        except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
            erros.append("{}: falha ao vetorizar ({})".format(rotulo, exc))
            resultado[chave] = (None, None)
            continue

        camada, total = _carregar_camada_poligonos(
            caminho_gpkg, "areas_" + chave, rotulo, cor, wkbs
        )
        if camada is None:
            erros.append("{}: {}".format(rotulo, total))
            resultado[chave] = (None, None)
        else:
            resultado[chave] = (camada, total)
    return resultado, erros

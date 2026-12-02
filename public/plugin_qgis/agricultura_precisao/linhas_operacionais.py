# -*- coding: utf-8 -*-
"""
Linhas de plantio e pulverização (v1.4.0) — novo comando da aba Índices.

Gera, sobre o talhão (extensão do ortomosaico), camada vetorial de LINHAS
(LINESTRING — nome WKB exato exigido pelo provedor memory do QGIS; nunca
"Line?") com espaçamento em metros configurável pelo usuário. Direção:

1. configurada no diálogo do comando (norte-sul 90° ou leste-oeste 0°);
2. ou DETECTADA: ajusta a linha reta de melhor encaixe (PCA) entre os
   vértices do polígono da talha (ou contorno do mapa) e usa o ângulo
   dominante, que normalmente acompanha as ruas de plantio.

Saída: GeoPackage "linhas_operacionais.gpkg" na subpasta de execução,
camada "linhas_operacao" com campos classe ("Plantio"/"Pulverização"),
espaçamento_m e ângulo_graus; carregada no QGIS com cores distintas
(plantio verde-escuro, pulverização azul) e largura fina.

Qt5/Qt6: nunca enums curtos do Qt5; estilo por QgsLineSymbol.createSimple
(criar_raster_shader/setFillColor não se aplicam a linhas).
"""

import math
import os

import numpy as np
from qgis.core import (
    QgsFillSymbol,
    QgsGeometry,
    QgsLineSymbol,
    QgsPointXY,
    QgsProject,
    QgsRectangle,
    QgsSingleSymbolRenderer,
    QgsUnitTypes,
    QgsVectorLayer,
)

COR_PLANTIO = "#1a9641"  # verde-escuro
COR_PULVERIZACAO = "#2166ac"  # azul


def direcao_detectada(array, extent_tupla, limiar=-0.05):
    """Ângulo dominante (graus, 0-180) da área cultivada, quando detectável.

    Procura, entre os pixels válidos do mapa de calor, os que pertencem à
    lavoura (índice > limiar = vegetação ativa) e ajusta a linha de melhor
    encaixe (PCA das coordenadas desses pixels): o eixo principal é a
    direção mais alongada — normalmente acompanha as linhas de plantio.
    Retorna None quando o padrão não é claro (poucos pixels, dispersão
    quase circular) — nesse caso a direção é a escolhida pelo usuário.
    """
    if array is None:
        return None
    try:
        arr = np.asarray(array, dtype=np.float32)
    except Exception:
        return None
    if arr.ndim != 2 or arr.size == 0:
        return None
    try:
        xmin, ymin, xmax, ymax = (float(v) for v in extent_tupla)
    except (TypeError, ValueError):
        return None
    altura, largura = arr.shape
    if xmax <= xmin or ymax <= ymin or altura < 3 or largura < 3:
        return None

    masc = np.isfinite(arr) & (arr > limiar)
    if int(masc.sum()) < 20:  # amostra pequena demais para uma direção confiável
        return None
    linhas, cols = np.nonzero(masc)
    xs = xmin + (cols + 0.5) * (xmax - xmin) / largura
    ys = ymax - (linhas + 0.5) * (ymax - ymin) / altura
    xs = xs - xs.mean()
    ys = ys - ys.mean()
    try:
        cov = np.cov(np.vstack([xs, ys]))
        autoval, autovec = np.linalg.eigh(cov)
    except Exception:
        return None
    if float(autoval.max()) <= 0:
        return None
    razao = float(autoval.max()) / max(float(autoval.min()), 1e-12)
    if razao < 2.0:  # dispersão quase circular: sem direção dominante
        return None
    vx, vy = autovec[:, int(np.argmax(autoval))]
    ang = math.degrees(math.atan2(vy, vx)) % 180.0
    return ang


def _linhas_retangulo(extent_tupla, ang_graus, passo):
    """Centros (QgsGeometry line) das faixas paralelas ao longo do retângulo.

    ang_graus 0 = leste-oeste (linhas horizontais), 90 = norte-sul.
    O passo em metros é convertido para unidades do CRS (graus não é
    suportado de forma precisa — nesse caso usa fração do próprio extent).
    """
    xmin, ymin, xmax, ymax = (float(v) for v in extent_tupla)
    w = xmax - xmin
    h = ymax - ymin
    # distância perpendicular entre linhas, em unidades do mapa.
    # O chamador converte o passo de METROS para unidades do CRS (ver
    # gerar_linhas_operacionais): em CRS geográfico (graus) isso ficaria
    # absurdo (0.5 m "reprojetado" viraria 0.5 grau ≈ 55 km) — por isso o
    # gerador reprojeta a extensão para UTM 22S (EPSG:31982, métrico) e
    # gera as linhas LÁ, nunca aplicando passo em graus.

    rad = math.radians(ang_graus)
    dx, dy = math.cos(rad), math.sin(rad)

    linhas = []
    # varre perpendicular à direção, do centro para fora
    cx, cy = (xmin + xmax) / 2.0, (ymin + ymax) / 2.0
    alcance = (w * abs(math.sin(rad)) + h * abs(math.cos(rad))) / 2.0
    t = -alcance
    while t <= alcance:
        # ponto central da linha deslocado t na perpendicular (-dy, dx)
        px, py = cx - dy * t, cy + dx * t
        # linha na direção (dx, dy), comprida o bastante para cruzar tudo
        comprimento = (w * abs(dy) + h * abs(dx)) / 2.0 + max(w, h)
        p1 = (px - dx * comprimento, py - dy * comprimento)
        p2 = (px + dx * comprimento, py + dy * comprimento)
        geom = QgsGeometry.fromPolylineXY(
            [QgsPointXY(p1[0], p1[1]), QgsPointXY(p2[0], p2[1])]
        )
        # QgsGeometry.fromRect recebe UM QgsRectangle — nunca os 4 floats
        # soltos (QGIS 3.x recusa "argument 1 has unexpected type 'float'").
        caixa = QgsGeometry.fromRect(QgsRectangle(xmin, ymin, xmax, ymax))
        cortada = geom.intersection(caixa)
        if not cortada.isEmpty():
            linhas.append(cortada)
        t += passo
    return linhas


def gerar_linhas_operacionais(
    extent_tupla,
    pasta_execucao,
    authid="",
    espacamento_m=0.5,
    angulo_graus=90.0,
    classe="Plantio",
    nome_camada="Linhas de operação",
):
    """Camada vetorial de linhas de plantio/pulverização sobre a talha.

    espacamento_m: distância entre linhas em METROS (padrão 0,5 — soja;
                   0,45-0,6 é a faixa comum de soja e milho). Com CRS não
                   métrico, cai para fração do próprio extent.
    angulo_graus:  90 = norte-sul (default), 0 = leste-oeste; direção
                   detectada pelo polígono da talha pode ser passada aqui.
    classe:        "Plantio" ou "Pulverização" (campo da camada).

    Retorna (QgsVectorLayer, caminho_gpkg, "") ou (None, None, erro_pt).
    """
    if not extent_tupla or len(extent_tupla) != 4:
        return None, None, "sem a extensão geográfica da talha"
    try:
        xmin, ymin, xmax, ymax = (float(v) for v in extent_tupla)
    except (TypeError, ValueError):
        return None, None, "extensão geográfica da talha inválida"
    if xmax <= xmin or ymax <= ymin:
        return None, None, "extensão geográfica da talha inválida"
    try:
        passo = float(espacamento_m)
        if passo <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return None, None, "espaçamento inválido (informe em metros, ex.: 0.5)"

    # CRS PROJETADO (métrico): o passo do usuário é sempre em METROS, e o
    # provider "memory" do QGIS só aceita nome WKB exato ("LineString?").
    # Em CRS geográfico (graus) o passo em metros não tem correspondência
    # direta (1 grau ≈ 111 km) — em vez de aplicar um passo absurdo em
    # graus, reprojeta a extensão para UTM 22S (EPSG:31982, métrico, CRS de
    # referência do projeto), gera as linhas lá e reprojeta de volta.
    from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform

    crs_fonte = QgsCoordinateReferenceSystem(authid) if authid else None
    crs_metros = crs_fonte
    if crs_metros is None or not crs_metros.isValid() or crs_metros.mapUnits() != (
        QgsUnitTypes.DistanceMeters
    ):
        crs_metros = QgsCoordinateReferenceSystem("EPSG:31982")
    if not crs_metros.isValid():
        crs_metros = QgsCoordinateReferenceSystem("EPSG:4326")

    authid_metros = crs_metros.authid() or authid
    if crs_fonte and crs_fonte.isValid() and crs_fonte.authid() != authid_metros:
        transf_ida = QgsCoordinateTransform(crs_fonte, crs_metros, QgsProject.instance())
        transf_volta = QgsCoordinateTransform(crs_metros, crs_fonte, QgsProject.instance())
        canto1 = transf_ida.transform(QgsPointXY(xmin, ymin))
        canto2 = transf_ida.transform(QgsPointXY(xmax, ymax))
        xmin_m, xmax_m = sorted((canto1.x(), canto2.x()))
        ymin_m, ymax_m = sorted((canto1.y(), canto2.y()))
        extent_m = (xmin_m, ymin_m, xmax_m, ymax_m)
    else:
        transf_volta = None
        extent_m = (xmin, ymin, xmax, ymax)

    os.makedirs(pasta_execucao, exist_ok=True)
    try:
        from osgeo import gdal, ogr, osr
    except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
        return None, None, "GDAL/OGR indisponível nesta instalação do QGIS ({})".format(exc)

    caminho_gpkg = os.path.join(pasta_execucao, "linhas_operacionais.gpkg")
    try:
        # 1) gera as linhas no CRS MÉTRICO (passo em metros é exato aqui)
        geoms_m = _linhas_retangulo(extent_m, angulo_graus, passo)

        # 2) volta para o CRS de origem (quando houve reprojeção)
        if transf_volta is not None:
            geoms_m = [g.transform(transf_volta) for g in geoms_m]

        # 3) grava no GeoPackage no CRS ORIGINAL do projeto
        if os.path.exists(caminho_gpkg):
            try:
                ogr.GetDriverByName("GPKG").DeleteDataSource(caminho_gpkg)
            except Exception:
                pass

        srs = None
        if authid:
            srs = osr.SpatialReference()
            try:
                srs.SetFromUserInput(authid)
            except Exception:
                srs = None

        driver_vec = ogr.GetDriverByName("GPKG")
        ds_vec = driver_vec.CreateDataSource(caminho_gpkg) if driver_vec else None
        if ds_vec is None:
            return None, None, "não foi possível criar o GeoPackage das linhas"
        camada_ogr = ds_vec.CreateLayer("linhas_operacao", srs, ogr.wkbLineString)
        camada_ogr.CreateField(ogr.FieldDefn("classe", ogr.OFTString))
        camada_ogr.CreateField(ogr.FieldDefn("espacamento_m", ogr.OFTReal))
        camada_ogr.CreateField(ogr.FieldDefn("angulo_graus", ogr.OFTReal))

        for geom in geoms_m:
            feat = ogr.Feature(camada_ogr.GetLayerDefn())
            feat.SetField("classe", classe)
            feat.SetField("espacamento_m", float(passo))
            feat.SetField("angulo_graus", float(angulo_graus))
            # QgsGeometry não tem exportToWkb (método OGR) — converte pela
            # representação em pontos: a linha gerada é sempre um segmento
            # reto de 2 vértices, recriada direto no OGR.
            vertices = []
            try:
                # QGIS 3.x/4.x: itera os pontos da linha sem conversão extra
                vertices = [(v.x(), v.y()) for v in geom.vertices()]
            except Exception:
                vertices = []
            if not vertices:
                feat = None
                continue
            if len(vertices) == 1:
                vertices.append(vertices[0])  # degenerada: evita wkb de ponto
            linha_ogr = ogr.Geometry(ogr.wkbLineString)
            for x, y in vertices:
                linha_ogr.AddPoint_2D(float(x), float(y))
            feat.SetGeometry(linha_ogr)
            camada_ogr.CreateFeature(feat)
            feat = None
        camada_ogr = None
        ds_vec = None
    except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
        return None, None, "falha ao gerar as linhas de {} ({})".format(classe.lower(), exc)

    camada = QgsVectorLayer(
        "{}|layername=linhas_operacao".format(caminho_gpkg), nome_camada
    )
    if not camada.isValid():
        return None, None, "camada de linhas criada, mas inválida no QGIS"
    try:
        cor = COR_PLANTIO if classe == "Plantio" else COR_PULVERIZACAO
        simbolo = QgsLineSymbol.createSimple(
            {
                "color": cor,
                "width": "0.26",
                "width_unit": "MM",
            }
        )
        camada.setRenderer(QgsSingleSymbolRenderer(simbolo))
        camada.triggerRepaint()
    except Exception:
        pass  # estilo é melhor-esforço
    QgsProject.instance().addMapLayer(camada, True)
    return camada, caminho_gpkg, ""

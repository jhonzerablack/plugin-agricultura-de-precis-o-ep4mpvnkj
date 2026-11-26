# -*- coding: utf-8 -*-
"""
Geração das camadas de resultado (já estilizadas) da Análise de Terreno
para o Plugin de Agricultura de Precisão (QGIS 3.x / 4.x).

Três produtos entram no projeto do usuário:
1. Raster de declividade (%), colorido pelas classes de relevo Embrapa.
2. Vetor de drenagem (linhas) por ordem de canal Strahler, com espessura
   e cor crescendo com a ordem.
3. Vetor de terraços (polígonos, cópia editável) por comportamento hídrico:
   água retida x transbordada em cascata.

Todas as camadas usam o mesmo vocabulário de cores de `terreno.py`,
garantindo que o mapa e o relatório falem a mesma língua visual.

Desde a v1.1.6, cada execução grava seus arquivos em uma SUBPASTA própria
com data/hora no nome (ex.: execucao_20261126_111430). Isso evita o erro
"Deleting ... failed: Permission denied" no Windows: a camada da geração
anterior continua carregada no projeto travando o TIFF antigo, e a nova
execução nunca precisa apagar/regravar o mesmo caminho. Qualquer tentativa
de limpeza de arquivos antigos ignora falhas silenciosamente.
"""

import os
import re
import shutil
from datetime import datetime

import numpy as np

from qgis.core import (
    QgsCategorizedSymbolRenderer,
    QgsColorRampShader,
    QgsFeature,
    QgsFeatureRequest,
    QgsField,
    QgsFillSymbol,
    QgsGeometry,
    QgsLineSymbol,
    QgsProject,
    QgsRasterLayer,
    QgsRendererCategory,
    QgsSingleBandPseudoColorRenderer,
    QgsVectorFileWriter,
    QgsVectorLayer,
)
from qgis.PyQt.QtGui import QColor

from .qt_compat import (
    ACAO_SOBRESCREVER_ARQUIVO,
    ACAO_SOBRESCREVER_CAMADA,
    RAMPA_DISCRETA,
    TIPO_DOUBLE,
    TIPO_INT,
    TIPO_TEXTO,
    criar_item_rampa,
    criar_raster_shader,
)
from .terreno import CLASSES_EMBRAPA, CORES_TERRACO, ROTULOS_TERRACO

# ---------------------------------------------------------------------------
# Paleta compartilhada com o relatório (azul → verde → amarelo → laranja)
# ---------------------------------------------------------------------------
CORES_ORDENS_DRENAGEM = [
    "#2171b5",  # ordem 1 — nascentes (azul)
    "#4292c6",  # ordem 2
    "#6baed6",  # ordem 3
    "#08519c",  # ordem 4
    "#08306b",  # ordem 5+
]
COR_CURVAS_NIVEL = "#8b5e3c"  # marrom-terra, discreto sob o raster colorido

DIRETORIO_RESULTADOS = "agricultura_precisao_terreno"

# Máximo de subpastas de execução mantidas na pasta de resultados: as mais
# antigas são removidas (best-effort, sem nunca falhar a análise).
MAX_PASTAS_EXECUCAO = 10

_PADRAO_PASTA_EXECUCAO = re.compile(r"^execucao_\d{8}_\d{6}$")


def cor_ordem_drenagem(ordem):
    """Cor da linha de drenagem para uma ordem Strahler (1 = azul)."""
    idx = min(max(int(ordem), 1), len(CORES_ORDENS_DRENAGEM)) - 1
    return CORES_ORDENS_DRENAGEM[idx]


def espessura_ordem_drenagem(ordem):
    """Espessura (mm) da linha de drenagem cresce com a ordem do canal."""
    return 0.26 + 0.22 * float(min(max(int(ordem), 1), 5) - 1)


def pasta_resultados():
    """Pasta raiz (no perfil do usuário) das execuções de Análise de Terreno."""
    base = os.path.join(
        os.path.expanduser("~"), ".qgis_agricultura_precisao", DIRETORIO_RESULTADOS
    )
    if not os.path.isdir(base):
        os.makedirs(base, exist_ok=True)
    return base


def _rotulo_execucao(marcador=None):
    """Rótulo de subpasta da execução: execucao_AAAAMMDD_HHMMSS."""
    return "execucao_{}".format((marcador or datetime.now()).strftime("%Y%m%d_%H%M%S"))


def nova_pasta_execucao(marcador=None):
    """Cria (e devolve) a subpasta exclusiva da execução atual.

    `marcador` permite reproduzir o mesmo rótulo em testes. Em caso de colisão
    (duas análises no mesmo segundo), um sufixo numérico é acrescentado.
    """
    base = pasta_resultados()
    rotulo = _rotulo_execucao(marcador)
    pasta = os.path.join(base, rotulo)
    if os.path.isdir(pasta):
        n = 2
        while os.path.isdir(os.path.join(base, "{}_{}".format(rotulo, n))):
            n += 1
        pasta = os.path.join(base, "{}_{}".format(rotulo, n))
    os.makedirs(pasta, exist_ok=True)
    _limpar_execucoes_antigas(pasta_atual=pasta)
    return pasta


def _arquivos_em_uso():
    """Caminhos de arquivos usados pelas camadas de resultado do projeto atual."""
    em_uso = set()
    for camada in QgsProject.instance().mapLayers().values():
        fonte = ""
        try:
            fonte = camada.source() or ""
        except Exception:
            continue
        parte = fonte.split("|")[0]
        if DIRETORIO_RESULTADOS in parte:
            em_uso.add(os.path.abspath(parte))
    return em_uso


def _limpar_execucoes_antigas(pasta_atual=None):
    """Remove as subpastas de execução mais antigas (best-effort).

    Nunca apaga a pasta de uma execução cujos arquivos ainda estão carregados
    como camadas no projeto (o Windows travaria o arquivo) nem a pasta da
    execução em andamento (`pasta_atual`). Falhas de remoção (arquivo travado
    pelo QGIS/antivírus) são silenciosas: a análise nunca falha por limpeza.
    """
    try:
        base = pasta_resultados()
        em_uso = _arquivos_em_uso()
        atual = os.path.abspath(pasta_atual) if pasta_atual else None

        pastas = []
        for nome in os.listdir(base):
            caminho = os.path.join(base, nome)
            if not os.path.isdir(caminho) or not _PADRAO_PASTA_EXECUCAO.match(nome):
                continue
            em_uso_esta = any(caminho in u for u in em_uso)
            if atual is not None and os.path.abspath(caminho) == atual:
                em_uso_esta = True
            pastas.append((nome, caminho, em_uso_esta))

        pastas.sort(reverse=True)  # nomes AAAAMMDD_HHMMSS ordenam cronologicamente
        removiveis = [p for p in pastas if not p[2]][MAX_PASTAS_EXECUCAO:]
        for _nome, caminho, _uso in removiveis:
            try:
                shutil.rmtree(caminho, ignore_errors=True)
            except Exception:
                pass
    except Exception:
        pass  # limpeza é opcional — nunca bloqueia a análise


def remover_camadas_resultado():
    """Tenta remover as camadas de resultado da análise anterior do projeto.

    Retorna a lista dos nomes efetivamente removidos. No Windows, se alguma
    camada não puder ser removida (travamento de arquivo), a falha é ignorada:
    a nova execução grava em arquivos novos e nunca depende desta remoção.
    """
    removidas = []
    projeto = QgsProject.instance()
    for camada in list(projeto.mapLayers().values()):
        try:
            fonte = (camada.source() or "").split("|")[0]
        except Exception:
            continue
        if DIRETORIO_RESULTADOS not in fonte:
            continue
        try:
            projeto.removeMapLayer(camada.id())
            removidas.append(camada.name())
        except Exception:
            continue  # camada travada: ignorar silenciosamente
    return removidas


def _registrar_camada(camada, nome):
    """Adiciona a camada ao projeto com um nome amigável."""
    camada.setName(nome)
    QgsProject.instance().addMapLayer(camada, True)
    return camada


def _cor_qcolor(hex_cor):
    return QColor(hex_cor)


def _criar_funcao_rampa_discreta(itens_defs):
    """Cria uma QgsColorRampShader discreta a partir de definições simples.

    itens_defs: lista de (valor, cor_hex, rotulo).
    """
    funcao = QgsColorRampShader()
    funcao.setColorRampType(RAMPA_DISCRETA)
    funcao.setColorRampItemList(
        [criar_item_rampa(v, _cor_qcolor(cor), rot) for v, cor, rot in itens_defs]
    )
    return funcao


def _driver_gdal_tiff():
    """Driver GDAL GTiff (import preguiçoso: nem todo build expõe `osgeo`)."""
    from osgeo import gdal

    return gdal.GetDriverByName("GTiff")


def _gdal_tipo_float32():
    from osgeo import gdal

    return gdal.GDT_Float32


# ---------------------------------------------------------------------------
# 1) Raster de declividade colorido pelas classes Embrapa
# ---------------------------------------------------------------------------
def criar_camada_declividade(resultado_declive, pasta_execucao, nome_camada="Declividade (classes Embrapa)"):
    """Cria e registra o raster de declividade com paleta Embrapa.

    `resultado_declive` é o dict retornado por terreno.calcular_declividade.
    `pasta_execucao` é a subpasta exclusiva desta geração (nova_pasta_execucao).
    """
    meta = resultado_declive["meta"]
    classes = resultado_declive["classes"]

    # Índice de classe +1 (0 fica reservado para NoData)
    band = np.where(classes >= 0, classes + 1, 0).astype(np.float32)

    altura, largura = band.shape
    xmin, ymin, xmax, ymax = meta["extent"]
    geo_transform = [xmin, meta["pixel_x"], 0.0, ymax, 0.0, -meta["pixel_y"]]

    raster_path = os.path.join(pasta_execucao, "declividade_embrapa.tif")
    driver = _driver_gdal_tiff()
    ds = driver.Create(raster_path, largura, altura, 1, _gdal_tipo_float32())
    ds.SetGeoTransform(geo_transform)
    if meta.get("crs_authid"):
        ds.SetProjection(meta["crs_authid"])
    banda = ds.GetRasterBand(1)
    banda.SetNoDataValue(0.0)
    banda.WriteArray(band)
    banda.FlushCache()
    ds = None

    camada = QgsRasterLayer(raster_path, nome_camada)
    if not camada.isValid():
        raise RuntimeError("Falha ao criar o raster de declividade no QGIS")

    shader = criar_raster_shader(
        _criar_funcao_rampa_discreta(
            [
                (float(idx + 1), cor, nome_classe)
                for idx, (_lo, _hi, nome_classe, cor) in enumerate(CLASSES_EMBRAPA)
            ]
        )
    )
    # Construtor do renderer é o mesmo nas duas versões (QGIS 3.x e 4.x);
    # a única mudança relevante é no QgsRasterShader, resolvido por qt_compat.
    renderer = QgsSingleBandPseudoColorRenderer(camada.dataProvider(), 1, shader)
    camada.setRenderer(renderer)
    camada.triggerRepaint()

    return _registrar_camada(camada, nome_camada)


# ---------------------------------------------------------------------------
# Curvas de nível — derivadas do próprio MDE (algoritmo nativo do QGIS)
# ---------------------------------------------------------------------------
def adicionar_curvas_nivel(raster_mde, pasta_execucao, intervalo_m=5.0, nome_camada="Curvas de nível (MDE)"):
    """Gera curvas de nível do MDE via o algoritmo nativo `native:contour`.

    Retorna a camada registrada, ou None se o algoritmo não estiver
    disponível no QGIS do usuário (falha silenciosa, não bloqueia a análise).
    """
    try:
        import processing
    except ImportError:
        return None

    caminho = os.path.join(pasta_execucao, "curvas_nivel.gpkg")
    try:
        resultado = processing.run(
            "native:contour",
            {
                "INPUT": raster_mde,
                "BAND": 1,
                "INTERVAL": float(intervalo_m),
                "FIELD_NAME": "ELEV",
                "OUTPUT": caminho,
            },
        )
    except Exception:
        return None

    caminho_saida = resultado.get("OUTPUT", caminho)
    camada = QgsVectorLayer("{}|layername=contour".format(caminho_saida), nome_camada, "ogr")
    if not camada.isValid():
        # fallback: sem sufixo de layername (algumas versões nomeiam diferente)
        camada = QgsVectorLayer(caminho_saida, nome_camada, "ogr")
        if not camada.isValid():
            return None

    simbolo = camada.renderer().symbol()
    simbolo.setColor(_cor_qcolor(COR_CURVAS_NIVEL))
    simbolo.setWidth(0.15)
    camada.triggerRepaint()
    return _registrar_camada(camada, nome_camada)  # noqa: RET504


# ---------------------------------------------------------------------------
# 2) Drenagem por ordem Strahler
# ---------------------------------------------------------------------------
def criar_camada_drenagem(resultado_drenagem, nome_camada="Rede de drenagem (Strahler)"):
    """Cria e registra o vetor de linhas de drenagem, estilizado por ordem.

    `resultado_drenagem` é o dict retornado por terreno.calcular_drenagem.
    """
    meta = resultado_drenagem["meta"]
    authid = meta.get("crs_authid") or ""

    # IMPORTANTE: o provedor "memory" resolve o tipo de geometria da URI via
    # QgsWkbTypes.parseType(), que só reconhece nomes WKB exatos ("Point",
    # "LineString", "Polygon"...). A forma curta "Line" NÃO é reconhecida
    # (no QGIS 3.x era tolerado; no 4.x a URI vira WkbType::Unknown) e a
    # camada nascia INVÁLIDA: triângulo de alerta no painel de Camadas e
    # nenhuma linha desenhada no canvas ou no relatório (que mostrava só o
    # MDE em cinza). Por isso a URI usa "LineString".
    #
    # O CRS só entra na URI quando o MDE tem um CRS válido. Quando não tem
    # (carimbo mostra "CRS: —"), a camada herda o CRS (igualmente indefinido)
    # do próprio MDE via setCrs: atribuir EPSG:4326 por padrão faria o QGIS
    # reprojetar coordenadas métricas como graus e as linhas sumiriam do mapa.
    camada = QgsVectorLayer(
        "LineString?crs={}".format(authid) if authid else "LineString?",
        nome_camada,
        "memory",
    )
    if not camada.isValid():
        raise RuntimeError(
            "Falha ao criar a camada 'Rede de drenagem (Strahler)': fonte "
            "vetorial inválida (LineString). Verifique o CRS do MDE."
        )
    if not authid:
        from qgis.core import QgsCoordinateReferenceSystem

        camada.setCrs(QgsCoordinateReferenceSystem())
    prov = camada.dataProvider()
    prov.addAttributes([QgsField("ordem", TIPO_INT), QgsField("extensao_m", TIPO_DOUBLE)])
    camada.updateFields()

    feats = []
    for trecho in resultado_drenagem["trechos"]:
        f = QgsFeature(camada.fields())
        f.setGeometry(QgsGeometry(trecho["geometria"]))
        f.setAttributes([int(trecho["ordem"]), float(trecho["extensao_m"])])
        feats.append(f)
    prov.addFeatures(feats)
    camada.updateExtents()

    categorias = []
    for o in sorted({int(t["ordem"]) for t in resultado_drenagem["trechos"]}):
        simbolo = QgsLineSymbol.createSimple(
            {
                "line_color": cor_ordem_drenagem(o),
                "line_width": "{:.2f}".format(espessura_ordem_drenagem(o)),
                "line_width_unit": "MM",
                "capstyle": "round",
                "joinstyle": "round",
            }
        )
        categorias.append(QgsRendererCategory(o, simbolo, "Ordem {}".format(o)))
    camada.setRenderer(QgsCategorizedSymbolRenderer("ordem", categorias))
    camada.triggerRepaint()
    camada.renderer().setOrderBy(QgsFeatureRequest.OrderBy([QgsFeatureRequest.OrderByClause("ordem", True)]))

    return _registrar_camada(camada, nome_camada)


# ---------------------------------------------------------------------------
# 3) Terraços por comportamento hídrico
# ---------------------------------------------------------------------------
def criar_camada_terracos(resultado_terraco, nome_camada="Terraços (comportamento hídrico)"):
    """Cria e registra uma cópia em memória dos terraços, colorida por
    comportamento (água retida x transbordada).

    `resultado_terraco` é o dict retornado por
    terreno.calcular_terraco_comportamento.
    """
    meta = resultado_terraco["meta"]
    authid = meta.get("crs_authid") or ""

    # "Polygon" é um nome WKB válido para o provedor memory (diferente de
    # "Line"); a validação explícita abaixo garante que uma eventual
    # mudança de API não registre uma camada quebrada silenciosamente.
    # Como na drenagem: sem CRS válido no MDE, o CRS indefinido do próprio
    # MDE é herdado (evita reprojetar coordenadas métricas como graus).
    camada = QgsVectorLayer(
        "Polygon?crs={}".format(authid) if authid else "Polygon?",
        nome_camada,
        "memory",
    )
    if not camada.isValid():
        raise RuntimeError(
            "Falha ao criar a camada 'Terraços (comportamento hídrico)': "
            "fonte vetorial inválida (Polygon)."
        )
    if not authid:
        from qgis.core import QgsCoordinateReferenceSystem

        camada.setCrs(QgsCoordinateReferenceSystem())
    prov = camada.dataProvider()
    prov.addAttributes(
        [
            QgsField("comportamento", TIPO_TEXTO),
            QgsField("area_ha", TIPO_DOUBLE),
            QgsField("elevacao_m", TIPO_DOUBLE),
        ]
    )
    camada.updateFields()

    feats = []
    for i, feat_original in enumerate(resultado_terraco["feats"]):
        cat, _agua_recebida = resultado_terraco["comportamento"].get(i, ("retida", 0.0))
        geom = feat_original.geometry()
        if geom is None or geom.isEmpty():
            continue
        elev = resultado_terraco["elevacoes"].get(i, float("nan"))
        f = QgsFeature(camada.fields())
        f.setGeometry(QgsGeometry(geom))
        f.setAttributes(
            [
                ROTULOS_TERRACO.get(cat, cat),
                float(resultado_terraco["areas_ha"].get(i, 0.0)),
                float(elev) if np.isfinite(elev) else 0.0,
            ]
        )
        feats.append(f)
    prov.addFeatures(feats)
    camada.updateExtents()

    categorias = []
    for cat, rotulo in ROTULOS_TERRACO.items():
        simbolo = QgsFillSymbol.createSimple(
            {
                "color": CORES_TERRACO.get(cat, "#d9d9d9"),
                "outline_color": "#4d4d4d",
                "outline_width": "0.18",
                "outline_width_unit": "MM",
                "style": "solid",
            }
        )
        categorias.append(QgsRendererCategory(cat, simbolo, rotulo))
    camada.setRenderer(QgsCategorizedSymbolRenderer("comportamento", categorias))
    camada.triggerRepaint()

    return _registrar_camada(camada, nome_camada)


def exportar_gpkg(camadas, pasta_execucao, nome_arquivo="resultados_terreno.gpkg"):
    """Exporta as camadas vetoriais de resultado para um GeoPackage único."""
    if not camadas:
        return None
    caminho = os.path.join(pasta_execucao, nome_arquivo)
    if os.path.exists(caminho):
        try:
            os.remove(caminho)
        except OSError:
            pass
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName = "GPKG"
    opts.actionOnExistingFile = ACAO_SOBRESCREVER_ARQUIVO
    for cam in camadas:
        if not isinstance(cam, QgsVectorLayer) or not cam.isValid():
            continue
        QgsVectorFileWriter.writeAsVectorFormatV3(
            cam, caminho, QgsProject.instance().transformContext(), opts
        )
        opts.actionOnExistingFile = ACAO_SOBRESCREVER_CAMADA
    return caminho

# -*- coding: utf-8 -*-
"""
Mapa de calor dos índices de vegetação (v1.2.0).

Gera, para cada índice marcado pelo usuário (VARI, ExG, GLI, TGI), um
GeoTIFF de 1 banda (float32) cobrindo a extensão do ortomosaico RGB, com
os pixels de borda/nodata em NoData. A rampa de cores é vermelho → amarelo
→ verde (baixo → alto vigor), aplicada via QgsColorRampShader criado por
qt_compat.criar_raster_shader() (compatível com QGIS 3.x/Qt5 e 4.x/Qt6).

Arquivos são gravados na SUBPASTA de execução (nova_pasta_execucao),
mesmo padrão da Análise de Terreno — nunca sobrescreve arquivo aberto.
"""

import os

import numpy as np
from qgis.core import (
    QgsColorRampShader,
    QgsProject,
    QgsRasterLayer,
    QgsSingleBandPseudoColorRenderer,
)
from qgis.PyQt.QtGui import QColor

from .qt_compat import (
    RAMPA_DISCRETA,
    criar_item_rampa,
    criar_raster_shader,
)

ROTULOS_INDICES = {
    "vari": "VARI",
    "exg": "ExG",
    "gli": "GLI",
    "tgi": "TGI",
}

# Rampa de vigor: vermelho → amarelo → verde (baixo → alto)
# Mesmos tons usados na legenda do relatório de vegetação.
FAIXAS_VIGOR = [
    (-1.0, "#d7191c"),   # vigor muito baixo (vermelho)
    (-0.30, "#fdae61"),  # vigor baixo (laranja)
    (-0.05, "#d9d159"),  # vigor moderado (amarelo-esverdeado)
    (0.15, "#a6d96a"),   # vigor bom (verde claro)
    (0.30, "#1a9641"),   # vigor ótimo (verde)
    (1.0, "#1a9641"),    # fecha o topo da rampa
]


def _funcao_rampa_indice():
    """QgsColorRampShader discreta com os limites das faixas de vigor."""
    funcao = QgsColorRampShader()
    funcao.setColorRampType(RAMPA_DISCRETA)
    itens = []
    for i, (limite, cor) in enumerate(FAIXAS_VIGOR[:-1]):
        proximo = FAIXAS_VIGOR[i + 1][0]
        rotulo = "{:.2f} a {:.2f}".format(limite, proximo)
        itens.append(criar_item_rampa(limite, QColor(cor), rotulo))
    funcao.setColorRampItemList(itens)
    return funcao


def aplicar_estilo_mapa_calor(camada):
    """Aplica a rampa vermelho→amarelo→verde a uma camada de índice."""
    shader = criar_raster_shader(_funcao_rampa_indice())
    renderer = QgsSingleBandPseudoColorRenderer(camada.dataProvider(), 1, shader)
    camada.setRenderer(renderer)
    camada.triggerRepaint()
    return camada


def _gravar_tiff(caminho, array, extent_tupla, authid, nodata=-9999.0):
    """Grava um array float32 como GeoTIFF de 1 banda. Retorna (ok, erro)."""
    try:
        from osgeo import gdal

        altura, largura = array.shape
        xmin, ymin, xmax, ymax = extent_tupla
        pixel_x = (xmax - xmin) / largura
        pixel_y = (ymax - ymin) / altura

        driver = gdal.GetDriverByName("GTiff")
        if driver is None:
            return False, "Driver GTiff indisponível nesta instalação do QGIS"

        ds = driver.Create(caminho, largura, altura, 1, gdal.GDT_Float32)
        if ds is None:
            return False, "Não foi possível criar o arquivo {}".format(os.path.basename(caminho))
        ds.SetGeoTransform([xmin, pixel_x, 0.0, ymax, 0.0, -pixel_y])
        if authid:
            try:
                ds.SetProjection(authid)
            except Exception:
                pass  # sem CRS válido no ortomosaico: raster sem projeção
        banda = ds.GetRasterBand(1)
        banda.SetNoDataValue(float(nodata))
        banda.WriteArray(array)
        banda.FlushCache()
        ds = None
        return True, ""
    except Exception as exc:  # falha de gravação não derruba o cálculo
        return False, str(exc)


def gerar_mapas_calor(raster_layer, valores_indices, arrays_indices, extent_tupla, pasta_execucao):
    """Grava os GeoTIFFs dos índices marcados e adiciona ao QGIS.

    raster_layer:    ortomosaico RGB de origem (para CRS e nomes).
    valores_indices: dict {"vari": (array2d|-1..1), ...} SOMENTE dos
                     índices marcados (chaves ausentes são ignoradas).
    arrays_indices:  alias de valores_indices (mesma dict) — mantido para
                     clareza da chamada na dialog.
    extent_tupla:    (xmin, ymin, xmax, ymax) do ortomosaico.
    pasta_execucao:  subpasta exclusiva desta execução (nova_pasta_execucao).

    Retorna (lista_de_camadas_criadas, lista_de_erros_str).
    """
    camadas = []
    erros = []

    if not isinstance(raster_layer, QgsRasterLayer) or not raster_layer.isValid():
        return camadas, ["Ortomosaico de origem inválido — mapa de calor não gerado"]

    authid = raster_layer.crs().authid() if raster_layer.crs().isValid() else ""
    mapa_indices = valores_indices or {}

    for chave, array in mapa_indices.items():
        rotulo = ROTULOS_INDICES.get(chave, chave.upper())
        if array is None:
            erros.append("{}: sem valores calculados".format(rotulo))
            continue

        arr = np.asarray(array, dtype=np.float32)
        altura, largura = arr.shape
        if altura < 1 or largura < 1:
            erros.append("{}: imagem vazia".format(rotulo))
            continue

        nome_arquivo = "mapa_calor_{}.tif".format(chave)
        caminho = os.path.join(pasta_execucao, nome_arquivo)
        ok, erro = _gravar_tiff(caminho, arr, extent_tupla, authid)
        if not ok:
            erros.append("{}: {}".format(rotulo, erro))
            continue

        nome_camada = "Mapa de calor — {}".format(rotulo)
        camada = QgsRasterLayer(caminho, nome_camada)
        if not camada.isValid():
            erros.append("{}: raster criado mas inválido no QGIS".format(rotulo))
            continue

        try:
            aplicar_estilo_mapa_calor(camada)
        except Exception as exc:
            erros.append("{}: falha ao aplicar a rampa de cores ({})".format(rotulo, exc))
            continue

        camada.setName(nome_camada)
        QgsProject.instance().addMapLayer(camada, True)
        camadas.append(camada)

    return camadas, erros


def ler_array_indice(raster_layer, chave_indice, red_band, green_band, blue_band, amostra=400):
    """Lê os 4 arrays de índice (amostrados) do ortomosaico para o mapa de calor.

    Retorna dict {"vari": array2d, "exg": ..., "gli": ..., "tgi": ...}
    (normalizados -1..1, nodata = NaN) — usado por mapa_calor.py.
    """
    provider = raster_layer.dataProvider()
    extent = raster_layer.extent()
    width = max(2, min(int(raster_layer.width() or 2), int(amostra)))
    height = max(2, min(int(raster_layer.height() or 2), int(amostra)))

    block_r = provider.block(red_band, extent, width, height)
    block_g = provider.block(green_band, extent, width, height)
    block_b = provider.block(blue_band, extent, width, height)

    R = np.full((height, width), np.nan, dtype=np.float32)
    G = np.full((height, width), np.nan, dtype=np.float32)
    B = np.full((height, width), np.nan, dtype=np.float32)

    for row in range(height):
        for col in range(width):
            if block_r.isNoData(row, col) or block_g.isNoData(row, col) or block_b.isNoData(row, col):
                continue
            vr = float(block_r.value(row, col))
            vg = float(block_g.value(row, col))
            vb = float(block_b.value(row, col))
            if (vr + vg + vb) <= 10:  # borda preta/nula do ortomosaico
                continue
            R[row, col] = vr
            G[row, col] = vg
            B[row, col] = vb

    with np.errstate(divide="ignore", invalid="ignore"):
        # VARI — já em -1..1
        vari = (G - R) / (G + R - B)
        vari = np.clip(vari, -1.0, 1.0)

        # GLI — já em -1..1
        gli = (2.0 * G - R - B) / (2.0 * G + R + B)
        gli = np.clip(gli, -1.0, 1.0)

        # ExG e TGI — bruto em DN, normalizado min-max para -1..1
        exg_bruto = 2.0 * G - R - B
        tgi_bruto = G - 0.39 * R - 0.61 * B

    exg = _normalizar_mascara(exg_bruto)
    tgi = _normalizar_mascara(tgi_bruto)

    return {"vari": vari, "exg": exg, "gli": gli, "tgi": tgi}


def _normalizar_mascara(array):
    """min-max para -1..1 ignorando NaN; imagem homogênea → zeros."""
    validos = array[np.isfinite(array)]
    if validos.size == 0:
        return np.full_like(array, np.nan)
    vmin = float(np.min(validos))
    vmax = float(np.max(validos))
    if (vmax - vmin) < 1e-6:
        saida = np.where(np.isfinite(array), 0.0, np.nan)
        return saida.astype(np.float32)
    normalizado = 2.0 * (array - vmin) / (vmax - vmin) - 1.0
    return normalizado.astype(np.float32)

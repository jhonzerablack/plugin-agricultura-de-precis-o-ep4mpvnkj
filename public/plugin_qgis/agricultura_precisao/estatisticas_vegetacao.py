# -*- coding: utf-8 -*-
"""
Estatísticas de vigor por faixa (v1.3.0) — usadas pelo relatório de
vegetação para mostrar, além da média, mínimo/máximo/desvio-padrão/
mediana do índice e a área (% e hectares) de cada faixa de vigor, no
mesmo estilo dos relatórios de terreno ("{:.1f}% da área ({:.2f} ha)").

As faixas são as MESMAS da legenda do relatório e da rampa do mapa de
calor (mapa_calor.py.FAIXAS_VIGOR): vermelho → amarelo → verde =
baixo → alto vigor, no índice normalizado -1..1.

Funções puras (numpy) — sem dependência do QGIS — para poderem rodar
sobre os arrays amostrados por ler_array_indice() na vegetacao_dialog.
"""

import numpy as np

from .mapa_calor import FAIXAS_VIGOR

ROTULOS_FAIXAS = [
    "Vigor muito baixo",
    "Vigor baixo",
    "Vigor moderado",
    "Vigor bom",
    "Vigor ótimo",
]

# Limites da legenda do relatório (relatorio_vegetacao.py.FAIXAS_VIGOR):
# a primeira faixa é aberta embaixo (-1) e a última fecha em 1.
LIMITES_FAIXAS = [(-1.0, -0.30), (-0.30, -0.05), (-0.05, 0.15), (0.15, 0.30), (0.30, 1.0)]


def estatisticas_indice(array):
    """Média, mínimo, máximo, desvio-padrão e mediana do índice (-1..1).

    Ignora NaN (borda/nodata do ortomosaico). Retorna None quando não há
    pixels válidos.
    """
    arr = np.asarray(array, dtype=np.float32)
    if arr.size == 0:
        return None
    validos = arr[np.isfinite(arr)]
    if validos.size == 0:
        return None
    return {
        "media": float(np.mean(validos)),
        "minimo": float(np.min(validos)),
        "maximo": float(np.max(validos)),
        "desvio": float(np.std(validos)),
        "mediana": float(np.median(validos)),
        "pixels": int(validos.size),
    }


def _pixel_ha_da_resolucao(raster_layer=None, extent_tupla=None, largura=None, altura=None):
    """Área de um pixel do mapa de calor em hectares (ou None).

    Preferência: extensão real do ortomosaico ÷ dimensão do array amostrado
    (o mapa de calor cobre exatamente essa extensão), convertendo a unidade
    do CRS para metros (mesma regra dos relatórios de terreno: pés →
    0,3048 m, graus → impreciso, tratado como metro).
    """
    try:
        if raster_layer is None:
            return None
        if extent_tupla is not None and largura and altura:
            xmin, ymin, xmax, ymax = (float(v) for v in extent_tupla)
            pixel_x = abs(xmax - xmin) / float(largura)
            pixel_y = abs(ymax - ymin) / float(altura)
            if pixel_x > 0 and pixel_y > 0:
                unidade_m = _unidade_do_crs_em_metros(raster_layer)
                return (pixel_x * pixel_y * unidade_m * unidade_m) / 10000.0
    except Exception:
        pass
    return None


def _unidade_do_crs_em_metros(raster_layer):
    """Fator de conversão da unidade do CRS do raster para metros."""
    from .qt_compat import UNIDADE_METROS, UNIDADE_PES

    try:
        crs = raster_layer.crs()
        unidade = crs.mapUnits() if crs.isValid() else UNIDADE_METROS
        if unidade == UNIDADE_PES:
            return 0.3048
        return 1.0  # metros; graus → impreciso, tratado como metro
    except Exception:
        return 1.0


def area_por_faixa_vigor(array, pixel_ha=None):
    """Área (%) e hectares de cada faixa de vigor do índice.

    array:    array 2D do índice normalizado -1..1 (NaN = nodata).
    pixel_ha: área de cada pixel em hectares (calculada a partir da extensão
              do ortomosaico e da dimensão do array amostrado — ver
              _pixel_ha_da_resolucao). Sem ela, os campos "area_ha" ficam
              None e o relatório mostra só o percentual.

    Retorna lista de dicts na MESMA ordem das faixas da legenda:
    [{"nome", "cor", "faixa": (lo, hi), "pixels", "percentual",
      "area_ha"}, ...] — apenas as faixas com pelo menos 1 pixel.
    """
    arr = np.asarray(array, dtype=np.float32)
    validos = arr[np.isfinite(arr)]
    total = int(validos.size)
    if total == 0:
        return []

    cores = [cor for (_limite, cor) in FAIXAS_VIGOR[:-1]]
    saida = []
    for (lo, hi), nome, cor in zip(LIMITES_FAIXAS, ROTULOS_FAIXAS, cores):
        if lo == -1.0:
            dentro = validos < hi
        elif hi >= 1.0:
            dentro = validos >= lo
        else:
            dentro = (validos >= lo) & (validos < hi)
        n = int(dentro.sum())
        if n == 0:
            continue
        saida.append(
            {
                "nome": nome,
                "cor": cor,
                "faixa": (lo, hi),
                "pixels": n,
                "percentual": 100.0 * n / total,
                "area_ha": (n * pixel_ha) if pixel_ha else None,
            }
        )
    return saida


def estatisticas_completas_indice(array, raster_layer=None, extent_tupla=None):
    """Junta estatísticas do índice + área por faixa de vigor.

    É o formato consumido pelo relatório de vegetação:
    {"estatisticas": estatisticas_indice(array)|None,
     "faixas": area_por_faixa_vigor(array, pixel_ha),
     "area_total_ha": float|None}
    """
    if array is None:
        return {"estatisticas": None, "faixas": [], "area_total_ha": None}
    arr = np.asarray(array, dtype=np.float32)
    altura, largura = arr.shape if arr.ndim == 2 else (0, 0)
    pixel_ha = _pixel_ha_da_resolucao(
        raster_layer, extent_tupla, largura=largura, altura=altura
    )
    faixas = area_por_faixa_vigor(arr, pixel_ha=pixel_ha)
    area_total = (
        float(sum(f["pixels"] for f in faixas)) * pixel_ha if pixel_ha else None
    )
    return {
        "estatisticas": estatisticas_indice(arr),
        "faixas": faixas,
        "area_total_ha": area_total,
    }

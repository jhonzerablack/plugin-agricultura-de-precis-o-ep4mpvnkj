# -*- coding: utf-8 -*-
"""
Estatísticas de vigor por faixa (v1.3.2) — usadas pelo relatório de
vegetação para mostrar, além da média, mínimo/máximo/desvio-padrão/
mediana do índice e a área (% e hectares) de cada faixa de vigor, no
mesmo estilo dos relatórios de terreno ("{:.1f}% da área ({:.2f} ha)").

As faixas são as MESMAS da legenda do relatório e da rampa do mapa de
calor (mapa_calor.py.FAIXAS_VIGOR): vermelho → amarelo → verde =
baixo → alto vigor, no índice normalizado -1..1.

Novidades v1.3.2 (anomalias dos relatórios):
- percentual_nodata(): % de pixels sem dados (NoData/borda branca do
  ortomosaico) — alimenta o item "Sem dados (x%)" da legenda.
- estatisticas_indice() agora EXCLUI os pixels de borda da área válida
  (vizinhos de NoData, erodidos por 8-vizinhança) antes de calcular
  mín/máx/média/desvio/mediana. Esses "pixels sujos" de contorno eram os
  responsáveis pelos extremos saturados em exatamente -1 e 1.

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


def percentual_nodata(array):
    """% de pixels SEM dados (NaN/nodata) no array do índice (0.0 a 100.0).

    NaN no array vem da borda preta/nula do ortomosaico e de pixels
    NoData das bandas RGB — é o que o mapa de calor pinta de branco.
    Array vazio/None → 100.0 (nada é dado válido).
    """
    if array is None:
        return 100.0
    arr = np.asarray(array, dtype=np.float32)
    if arr.size == 0:
        return 100.0
    validos = int(np.count_nonzero(np.isfinite(arr)))
    return 100.0 * (arr.size - validos) / arr.size


def _mascara_sem_borda(mascara_validos):
    """Erosão da máscara de válidos: remove pixels que tocam NoData.

    Os pixels válidos imediatamente vizinhos de NoData/borda (8-vizinhança)
    carregam mistura de solo/nulo do ortomosaico e saturações os extremos
    do índice em exatamente -1/1. Erodir a máscara 1 pixel elimina esse
    contorno sujo das estatísticas. Imagens pequenas (<= 3 px de lado)
    voltam sem erosão para não zerar a amostra.
    """
    if mascara_validos.size == 0 or not mascara_validos.any():
        return mascara_validos
    altura, largura = mascara_validos.shape
    if altura < 3 or largura < 3:
        return mascara_validos
    p = np.pad(mascara_validos, 1, mode="constant", constant_values=False)
    interna = mascara_validos.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            interna &= p[
                1 + dy : 1 + dy + altura,
                1 + dx : 1 + dx + largura,
            ]
    return interna


def estatisticas_indice(array, excluir_borda=True):
    """Média, mínimo, máximo, desvio-padrão e mediana do índice (-1..1).

    Ignora NaN (borda/nodata do ortomosaico). Com excluir_borda=True
    (padrão v1.3.2) também ignora os pixels válidos VIZINHOS de NoData —
    a borda suja que satura mín/máx em exatamente -1 e 1. Se a erosão
    esvaziar a amostra, cai para os pixels válidos simples.
    Retorna None quando não há pixels válidos.
    """
    arr = np.asarray(array, dtype=np.float32)
    if arr.size == 0:
        return None
    mascara = np.isfinite(arr)
    if not mascara.any():
        return None
    if excluir_borda:
        interna = _mascara_sem_borda(mascara)
        if interna.any():
            mascara = interna
    validos = arr[mascara]
    if validos.size == 0:
        return None
    return {
        "media": float(np.mean(validos)),
        "minimo": float(np.min(validos)),
        "maximo": float(np.max(validos)),
        "desvio": float(np.std(validos)),
        "mediana": float(np.median(validos)),
        "pixels": int(validos.size),
        "nodata_percentual": percentual_nodata(arr),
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
    Percentuais são relativos aos pixels VÁLIDOS (sem NoData).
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
     "area_total_ha": float|None,
     "nodata_percentual": float (v1.3.2 — legenda "Sem dados (x%)")}
    """
    if array is None:
        return {
            "estatisticas": None,
            "faixas": [],
            "area_total_ha": None,
            "nodata_percentual": 100.0,
        }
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
        "nodata_percentual": percentual_nodata(arr),
    }

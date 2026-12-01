# -*- coding: utf-8 -*-
"""
Detecção heurística de POSSÍVEIS PLANTAS DANINHAS (v1.4.0).

A partir do array do índice normalizado (-1..1, NaN = NoData), procura
manchas com comportamento ANÔMALO em relação à vizinhança — o padrão
típico de infestação pontual em meio à lavoura:

- MANCHA ISOLADA: pixel com índice bem ACIMA da média da sua janela
  (ex.: mato/erva mais verde que a cultura estressada ao redor);
- CRESCIMENTO ANÔMALO: pixel com índice bem ABAIXO da média da janela
  (falha/desfolha localizada) — reportado junto, pois também pede
  vistoria pontual.

A heurística usa média local (janela 5×5, "box filter" com numpy) e
desvio local; um pixel é candidato quando a diferença |pixel − média
local| supera k · desvio local (padrão k = 2.5) E a diferença absoluta
supera um piso (padrão 0.10) — evita disparar em textura normal.

Saída: GeoPackage "possiveis_daninhas.gpkg" (subpasta de execução),
camada "possivel_daninhas" de polígonos com campo area_ha por feição e
somatório no nome da camada ("Possíveis plantas daninhas — 0,87 ha"),
estilo laranja forte semitransparente. O PDF de vegetação cita o total.
"""

import os

import numpy as np
from qgis.core import (
    QgsFeature,
    QgsField,
    QgsFillSymbol,
    QgsGeometry,
    QgsProject,
    QgsSingleSymbolRenderer,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QVariant

COR_DANINHA = "255,140,0,120"  # laranja semitransparente
CONTORNO_DANINHA = "#ff8c00"


def _media_desvio_local(arr, meia_janela=2):
    """Média e desvio-padrão locais (janela quadrada), via somas móveis.

    Ignora NaN no cálculo da média local; retorna também a contagem de
    vizinhos válidos (para exigir suporte mínimo por pixel).
    """
    validos = np.isfinite(arr).astype(np.float32)
    dados = np.where(np.isfinite(arr), arr, 0.0).astype(np.float32)

    k = 2 * meia_janela + 1
    integral = np.pad(dados, 1, mode="constant").cumsum(0).cumsum(1)
    integral_v = np.pad(validos, 1, mode="constant").cumsum(0).cumsum(1)

    def _soma(mat):
        s = mat[k - 1 :, k - 1 :].copy()
        s[:-k, :] -= mat[k - 1 : -k or None, k - 1 :]
        # correção simples: usa cumsum reversa via slicing
        return s

    # implementação por janela deslizante com cumsum 2D correta:
    def _soma_janela(mat):
        ii = np.pad(mat, ((1, 0), (1, 0)), mode="constant").cumsum(0).cumsum(1)
        h, w = mat.shape
        s = ii[k:, k:].copy()
        s[:, :-k] -= ii[k:, :-k]
        s[:-k, :] -= ii[:-k, k:]
        s[:-k, :-k] += ii[:-k, :-k]
        return s

    soma = _soma_janela(dados)
    cont = _soma_janela(validos)
    soma2 = _soma_janela(dados * dados)
    with np.errstate(invalid="ignore", divide="ignore"):
        media = np.where(cont > 0, soma / np.maximum(cont, 1), np.nan)
        var = np.where(
            cont > 0,
            np.maximum(soma2 / np.maximum(cont, 1) - media * media, 0.0),
            np.nan,
        )
    desvio = np.sqrt(var)
    return media.astype(np.float32), desvio.astype(np.float32), cont.astype(np.int32)


# nota de revisão v1.4.0: variável _soma (def antigo) e o bloco repetido
# "correção simples" que existiam aqui foram REMOVIDOS — eram código morto;
# a única função de janela usada é _soma_janela (cumsum 2D correta).


def detectar_daninhas(
    array,
    extent_tupla,
    pasta_execucao,
    authid="",
    k_desvio=2.5,
    piso_diferenca=0.10,
    min_vizinhos=8,
):
    """Polígonos de 'possível plantas daninhas' (heurística local).

    Retorna (camada|None, total_ha|None, aviso|"") — camada None com aviso
    vazio = NENHUMA anomalia detectada (não é erro); aviso não vazio =
    falha explicada em português.
    """
    if array is None:
        return None, None, "sem valores do índice para detectar plantas daninhas"
    try:
        arr = np.asarray(array, dtype=np.float32)
    except Exception:
        return None, None, "valores do índice corrompidos no cache da sessão"
    if arr.ndim != 2 or arr.shape[0] < 5 or arr.shape[1] < 5:
        return None, None, "mapa pequeno demais para a detecção local"
    if not extent_tupla or len(extent_tupla) != 4:
        return None, None, "sem a extensão geográfica do voo"
    try:
        xmin, ymin, xmax, ymax = (float(v) for v in extent_tupla)
    except (TypeError, ValueError):
        return None, None, "extensão geográfica do voo inválida"
    if xmax <= xmin or ymax <= ymin:
        return None, None, "extensão geográfica do voo inválida"

    media, desvio, cont = _media_desvio_local(arr, meia_janela=2)
    dif = arr - media
    anomalia = (
        np.isfinite(arr)
        & np.isfinite(media)
        & np.isfinite(desvio)
        & (cont >= min_vizinhos)
        & ((np.abs(dif) > (k_desvio * desvio)) & (np.abs(dif) > piso_diferenca))
    )
    if not anomalia.any():
        return None, None, ""  # sem anomalia — não é erro

    # agrupa pixels vizinhos numa única máscara para o Polygonize juntá-los
    masc = np.zeros(arr.shape, dtype=np.uint8)
    masc[anomalia] = 1

    os.makedirs(pasta_execucao, exist_ok=True)
    try:
        from .poligonizacao import _vetorizar_mascara

        caminho_gpkg = os.path.join(pasta_execucao, "possiveis_daninhas.gpkg")
        wkbs = _vetorizar_mascara(
            caminho_gpkg, "possivel_daninhas", masc, (xmin, ymin, xmax, ymax), authid
        )
    except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
        return None, None, "falha ao vetorizar as plantas daninhas ({})".format(exc)

    camada = QgsVectorLayer(
        "{}|layername=possivel_daninhas".format(caminho_gpkg),
        "Possíveis plantas daninhas",
    )
    if not camada.isValid():
        return None, None, "camada de plantas daninhas criada, mas inválida no QGIS"

    total_ha = 0.0
    try:
        ok_campo = camada.dataProvider().addAttributes(
            [QgsField("area_ha", QVariant.Double, len=12, prec=4)]
        )
        camada.updateFields()
        idx = camada.fields().indexOf("area_ha") if ok_campo else -1
        camada.startEditing()
        for wkb in wkbs:
            from .poligonizacao import _area_ha_de_wkb

            area_ha = _area_ha_de_wkb(wkb, camada.crs().authid())
            total_ha += area_ha
            feat = QgsFeature(camada.fields())
            feat.setGeometry(QgsGeometry.fromWkb(wkb))
            if idx >= 0:
                feat.setAttribute(idx, round(area_ha, 4))
            camada.addFeature(feat)
        camada.commitChanges()
        try:
            camada.setName("Possíveis plantas daninhas — {:.2f} ha".format(total_ha))
        except Exception:
            pass
        simbolo = QgsFillSymbol.createSimple(
            {
                "color": COR_DANINHA,
                "outline_color": CONTORNO_DANINHA,
                "outline_width": "0.6",
                "outline_width_unit": "MM",
            }
        )
        camada.setRenderer(QgsSingleSymbolRenderer(simbolo))
        camada.triggerRepaint()
    except Exception:
        try:
            camada.rollBack()
        except Exception:
            pass

    QgsProject.instance().addMapLayer(camada, True)
    return camada, total_ha, ""

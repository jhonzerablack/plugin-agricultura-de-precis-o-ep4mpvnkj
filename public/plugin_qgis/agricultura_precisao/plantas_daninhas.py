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
    QgsCoordinateReferenceSystem,
    QgsFeature,
    QgsField,
    QgsFillSymbol,
    QgsGeometry,
    QgsProject,
    QgsSingleSymbolRenderer,
    QgsVectorLayer,
)

from .qt_compat import TIPO_DOUBLE, UNIDADE_GRAUS

COR_DANINHA = "255,140,0,120"  # laranja semitransparente
CONTORNO_DANINHA = "#ff8c00"

# Aproximação p/ CRS geográfico (graus): 1 grau de latitude ≈ 111,32 km.
METROS_POR_GRAU = 111320.0


def _area_pixel_m2(extent_tupla, shape, authid):
    """Área de UM pixel em m², a partir da extensão e do grid da máscara.

    Em CRS métrico (metros): largura_m × altura_m direto. Em CRS geográfico
    (graus): converte com a aproximação 1° ≈ 111 320 m, com fator cos(lat)
    na largura (graus de longitude encolhem perto dos polos). Retorna 0.0
    quando não dá para calcular — quem chama decide o aviso.
    """
    try:
        xmin, ymin, xmax, ymax = (float(v) for v in extent_tupla)
        h, w = shape
        if h <= 0 or w <= 0 or xmax <= xmin or ymax <= ymin:
            return 0.0
        largura_unid = (xmax - xmin) / w
        altura_unid = (ymax - ymin) / h
        eh_geografico = False
        lat_media = 0.0
        try:
            crs = QgsCoordinateReferenceSystem(authid) if authid else None
            if crs is not None and crs.isValid():
                eh_geografico = bool(crs.isGeographic())
                # centro do recorte, para o fator de cos(lat)
                lat_media = (ymax + ymin) / 2.0
        except Exception:
            eh_geografico = False
        if eh_geografico:
            largura_m = largura_unid * METROS_POR_GRAU * max(
                0.0, np.cos(np.deg2rad(lat_media))
            )
            altura_m = altura_unid * METROS_POR_GRAU
            return abs(largura_m * altura_m)
        return abs(largura_unid * altura_unid)
    except Exception:
        return 0.0


def _area_ha_segura(wkb, authid):
    """Área da feição em ha (geometria real) via poligonizacao; 0.0 se falhar.

    Nunca levanta: quem chama tem fallback por contagem de pixels × área
    do pixel — o "0,00 ha" só pode aparecer quando a área é realmente ~0.
    """
    try:
        from .poligonizacao import _area_ha_de_wkb

        return float(_area_ha_de_wkb(wkb, authid) or 0.0)
    except Exception:
        return 0.0


def _media_desvio_local(arr, meia_janela=2):
    """Média e desvio-padrão locais (janela quadrada), via somas móveis.

    Ignora NaN no cálculo da média local; retorna também a contagem de
    vizinhos válidos (para exigir suporte mínimo por pixel).
    """
    validos = np.isfinite(arr).astype(np.float32)
    dados = np.where(np.isfinite(arr), arr, 0.0).astype(np.float32)

    k = 2 * meia_janela + 1

    def _soma_janela(mat):
        """Soma móvel k×k por imagem integral, SEMPRE com a forma de `mat`.

        A imagem integral é maior (H+k) que a saída nas duas dimensões e as
        QUATRO somas precisam sair dela com a MESMA janela do ii — fatias
        de tamanhos diferentes era o que gerava o erro de broadcast
        "operands could not be broadcast together with shapes (596,596)
        (600,596) (596,596)" no QGIS 3.x: com a janela k=5, a fatia
        ii[k:k+h] perde k-1 linhas do topo e ii[0:h] não, e a soma resultava
        com h+k-1 linhas. Correção: recorta TUDO com o mesmo padrão
        s = ii[k:k+h, k:k+w] - ii[0:h, k:k+w] - ii[k:k+h, 0:w] + ii[0:h, 0:w].
        """
        h, w = mat.shape
        ii = np.pad(mat, ((k, 0), (k, 0)), mode="constant").cumsum(0).cumsum(1)
        if ii.shape[0] < h + k or ii.shape[1] < w + k:
            raise ValueError(
                "imagem integral menor que a janela ({} vs {}x{})".format(
                    ii.shape, h, w
                )
            )
        s = ii[k : k + h, k : k + w].copy()
        if s.shape != (h, w):
            raise ValueError(
                "soma móvel com forma {} em vez de {}x{}".format(s.shape, h, w)
            )
        s -= ii[0:h, k : k + w]
        s -= ii[k : k + h, 0:w]
        s += ii[0:h, 0:w]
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


# nota de revisão v1.4.0: a função morta _soma que existia aqui foi removida;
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
    # Garantia de shapes iguais (v1.4.0): tudo que combina com `arr` (média,
    # desvio, contagem) sai de _media_desvio_local com a MESMA forma — o
    # erro de broadcast "operands could not be broadcast together with
    # shapes (596,591) (596,596) (596,591)" vinha da soma móvel com fatias
    # de tamanhos diferentes, corrigida em _media_desvio_local.
    if not extent_tupla or len(extent_tupla) != 4:
        return None, None, "sem a extensão geográfica do voo"
    try:
        xmin, ymin, xmax, ymax = (float(v) for v in extent_tupla)
    except (TypeError, ValueError):
        return None, None, "extensão geográfica do voo inválida"
    if xmax <= xmin or ymax <= ymin:
        return None, None, "extensão geográfica do voo inválida"

    # média/desvio/contagem locais: sempre com a MESMA forma de `arr`
    # (soma móvel corrigida — ver _media_desvio_local).
    try:
        media, desvio, cont = _media_desvio_local(arr, meia_janela=2)
    except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
        return None, None, (
            "falha ao calcular a média local do índice ({}) — "
            "regenere o mapa de calor e tente novamente".format(exc)
        )
    for nome, mat in (("média", media), ("desvio", desvio), ("contagem", cont)):
        if mat.shape != arr.shape:
            return None, None, (
                "matrizes do índice com dimensões diferentes ({}×{} vs {}×{} na "
                "{}) — regenere o mapa de calor e tente novamente".format(
                    arr.shape[0], arr.shape[1], mat.shape[0], mat.shape[1], nome
                )
            )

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

    # Área do pixel em m² (fallback da área por geometria e do total por
    # contagem): em CRS métrico é |pixel_x * pixel_y|; em graus, a conversão
    # aproximada 1° ≈ 111 320 m (com fator de cos(lat) na largura).
    px_m2 = _area_pixel_m2(
        extent_tupla, masc.shape, authid
    )
    if px_m2 <= 0:
        px_m2 = _area_pixel_m2(extent_tupla, masc.shape, "")

    total_ha = 0.0
    areas_por_pixel = []
    try:
        ok_campo = camada.dataProvider().addAttributes(
            [QgsField("area_ha", TIPO_DOUBLE, len=12, prec=4)]
        )
        camada.updateFields()
        idx = camada.fields().indexOf("area_ha") if ok_campo else -1
        camada.startEditing()
        for wkb in wkbs:
            area_ha = _area_ha_segura(wkb, camada.crs().authid())
            if area_ha <= 0 and px_m2 > 0:
                # geometria sem área utilizável: cai para n_pixels × área
                n_px = int((masc == 1).sum()) or 1
                area_ha = px_m2 * n_px / 10000.0
            total_ha += area_ha
            areas_por_pixel.append(area_ha)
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
        from .qt_compat import registrar_erro

        registrar_erro("Falha ao gravar áreas nas manchas de plantas daninhas")
        try:
            camada.rollBack()
        except Exception:
            pass

    if total_ha <= 0 and px_m2 > 0:
        # Última linha de defesa contra "3903 mancha(s), 0,00 ha": mesmo que
        # TODA a etapa de atributos tenha falhado, o total sai pela contagem
        # de pixels da máscara × área do pixel (o vetor fica no GPKG).
        n_px_total = int((masc == 1).sum())
        if n_px_total > 0:
            total_ha = px_m2 * n_px_total / 10000.0

    QgsProject.instance().addMapLayer(camada, True)
    return camada, total_ha, ""

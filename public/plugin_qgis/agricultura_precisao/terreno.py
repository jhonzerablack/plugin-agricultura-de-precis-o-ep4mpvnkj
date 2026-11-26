# -*- coding: utf-8 -*-
"""
Módulo de análise de terreno a partir do MDE (Modelo Digital de Elevação)
para o Plugin de Agricultura de Precisão (QGIS 3.x).

Tudo é calculado com NumPy (já presente no QGIS) — sem dependência de
instalação extra pelo usuário.

Análises geradas:
1. Declividade do terreno — classes de relevo Embrapa
2. Rede de drenagem — caminho da água por ordem de canal (Strahler)
3. Retenção e transbordamento dos terraços — para onde vai a água
"""

import math

import numpy as np

try:
    from osgeo import gdal  # noqa: F401  (garante o GDAL no ambiente do QGIS)

    GDAL_DISPONIVEL = True
except ImportError:  # pragma: no cover
    GDAL_DISPONIVEL = False


# ---------------------------------------------------------------------------
# Leitura do MDE
# ---------------------------------------------------------------------------
def _ler_mde(raster_layer, max_dim=1000):
    """Lê o MDE como array NumPy 2D float64 e devolve metadados geoespaciais."""
    provider = raster_layer.dataProvider()
    extent = raster_layer.extent()
    w = max(2, raster_layer.width())
    h = max(2, raster_layer.height())
    escala = min(1.0, float(max_dim) / max(w, h))
    larg = max(2, int(round(w * escala)))
    alt = max(2, int(round(h * escala)))

    bloco = provider.block(1, extent, larg, alt)
    dt_tipo = int(getattr(bloco.dataType(), "value", bloco.dataType()))  # enum Qgis.DataType
    dt_map = {
        0: np.uint8, 1: np.uint16, 2: np.int16, 3: np.uint32,
        4: np.int32, 5: np.float32, 6: np.float64,
    }
    np_dtype = dt_map.get(int(dt_tipo))
    raw = bytes(bloco.data())
    if np_dtype and len(raw) >= alt * larg * np.dtype(np_dtype).itemsize:
        arr = np.frombuffer(raw[: alt * larg * np.dtype(np_dtype).itemsize], dtype=np_dtype)
        arr = arr.reshape(alt, larg).astype(np.float64)
    else:
        # fallback dtype-agnóstico: lê via value() célula a célula
        arr = np.full((alt, larg), np.nan, dtype=np.float64)
        for r in range(alt):
            for c in range(larg):
                if not bloco.isNoData(r, c):
                    arr[r, c] = float(bloco.value(r, c))

    # NoData como NaN
    if provider.sourceHasNoDataValue(1):
        nd = provider.sourceNoDataValue(1)
        arr[arr == nd] = np.nan
    arr[~np.isfinite(arr)] = np.nan

    xmin, ymin, xmax, ymax = (
        extent.xMinimum(),
        extent.yMinimum(),
        extent.xMaximum(),
        extent.yMaximum(),
    )
    px = (xmax - xmin) / larg
    py = (ymax - ymin) / alt

    from .qt_compat import UNIDADE_METROS, UNIDADE_PES

    crs = raster_layer.crs()
    unidade = crs.mapUnits() if crs.isValid() else UNIDADE_METROS
    if unidade == UNIDADE_PES:
        unidade_m = 0.3048
    elif unidade == UNIDADE_METROS:
        unidade_m = 1.0
    else:
        unidade_m = 1.0  # graus: impreciso — o usuário deve reprojetar para métrico

    return {
        "array": arr,
        "largura": larg,
        "altura": alt,
        "pixel_x": px,
        "pixel_y": py,
        "pixel_area_m2": px * py * unidade_m * unidade_m,
        "unidade_m": unidade_m,
        "extent": (xmin, ymin, xmax, ymax),
        "crs_authid": crs.authid() if crs.isValid() else "",
    }


# ---------------------------------------------------------------------------
# Declividade — classes de relevo Embrapa
# ---------------------------------------------------------------------------
CLASSES_EMBRAPA = [
    (0.0, 3.0, "0-3% Plano", "#d9f0d3"),
    (3.0, 8.0, "3-8% Suave ondulado", "#a1d99b"),
    (8.0, 20.0, "8-20% Ondulado", "#fde79a"),
    (20.0, 45.0, "20-45% Forte ondulado", "#fdae6b"),
    (45.0, 1e9, ">45% Montanhoso", "#e6550d"),
]


def _gradientes(z, pixel_x, pixel_y):
    """Gradientes (dz/dx, dz/dy) por Horn (1981), com NaN propagado."""
    z_pad = np.pad(z, 1, mode="constant", constant_values=np.nan)
    a = z_pad[0:-2, 0:-2]
    b = z_pad[0:-2, 1:-1]
    c = z_pad[0:-2, 2:]
    d = z_pad[1:-1, 0:-2]
    f = z_pad[1:-1, 2:]
    g = z_pad[2:, 0:-2]
    h = z_pad[2:, 1:-1]
    i = z_pad[2:, 2:]

    dzdx = ((c + 2 * f + i) - (a + 2 * d + g)) / (8.0 * pixel_x)
    dzdy = ((a + 2 * b + c) - (g + 2 * h + i)) / (8.0 * pixel_y)
    return dzdx, dzdy


def calcular_declividade(raster_layer, max_dim=1000):
    """Declividade em % classificada nas classes Embrapa.

    Retorna dict com array de classes (índice em CLASSES_EMBRAPA),
    estatísticas por classe (área em ha e %) e metadados.
    """
    m = _ler_mde(raster_layer, max_dim)
    z = m["array"]
    dzdx, dzdy = _gradientes(z, m["pixel_x"] * m["unidade_m"], m["pixel_y"] * m["unidade_m"])
    slope_pct = np.hypot(dzdx, dzdy) * 100.0
    slope_pct[~np.isfinite(slope_pct)] = np.nan

    validos = np.isfinite(slope_pct)
    classes = np.full(z.shape, -1, dtype=np.int16)
    for idx, (lo, hi, _nome, _cor) in enumerate(CLASSES_EMBRAPA):
        classes[validos & (slope_pct >= lo) & (slope_pct < hi)] = idx

    pixel_ha = m["pixel_area_m2"] / 10000.0
    total_validos = int(validos.sum())
    estatisticas = []
    for idx, (lo, hi, nome, cor) in enumerate(CLASSES_EMBRAPA):
        n = int((classes == idx).sum())
        if n == 0:
            continue
        estatisticas.append(
            {
                "nome": nome,
                "cor": cor,
                "faixa": (lo, hi),
                "pixels": n,
                "area_ha": n * pixel_ha,
                "percentual": 100.0 * n / total_validos if total_validos else 0.0,
            }
        )

    area_total_ha = total_validos * pixel_ha
    pct_ondulado = next((e["percentual"] for e in estatisticas if e["nome"].startswith("8-20%")), 0.0)
    pct_suave = next((e["percentual"] for e in estatisticas if e["nome"].startswith("3-8%")), 0.0)

    if pct_ondulado > 0 and pct_suave > 0:
        resumo = "{:.0f}% do talhão é ondulado (8 a 20%) e {:.0f}% é suave ondulado (3 a 8%)".format(
            round(pct_ondulado), round(pct_suave)
        )
    elif estatisticas:
        dom = max(estatisticas, key=lambda e: e["percentual"])
        resumo = "{:.0f}% do talhão é {}".format(round(dom["percentual"]), dom["nome"].split(" ", 1)[1])
    else:
        resumo = "Não foi possível classificar o relevo — verifique o MDE"

    return {
        "slope_pct": slope_pct,
        "classes": classes,
        "estatisticas": estatisticas,
        "area_total_ha": area_total_ha,
        "resumo": resumo,
        "meta": m,
    }


# ---------------------------------------------------------------------------
# Rede de drenagem — direção D8, acumulação de fluxo e ordem Strahler
# ---------------------------------------------------------------------------
_D8_OFFSETS = [
    (-1, 0),  # N
    (-1, 1),  # NE
    (0, 1),  # L
    (1, 1),  # SE
    (1, 0),  # S
    (1, -1),  # SO
    (0, -1),  # O
    (-1, -1),  # NO
]
_D8_CODES = [1, 2, 4, 8, 16, 32, 64, 128]
_D8_DIST = [math.hypot(dr, dc) for dr, dc in _D8_OFFSETS]


def _flats_resolviveis(z):
    """Resolve platôs com Priority-Flood + epsilon (Barnes et al. 2014)."""
    import heapq

    rows, cols = z.shape
    z_ajustado = z.copy().astype(np.float64)
    visitado = np.zeros((rows, cols), dtype=bool)

    # bordas e células adjacentes a NoData entram primeiro (são as "fozes")
    borda = np.zeros((rows, cols), dtype=bool)
    borda[0, :] = borda[-1, :] = True
    borda[:, 0] = borda[:, -1] = True
    nodata_viz = ~np.isfinite(z)
    for dr, dc in _D8_OFFSETS:
        deslocado = np.roll(np.roll(nodata_viz, dr, axis=0), dc, axis=1)
        borda |= deslocado
    borda &= np.isfinite(z)

    pilha = [
        (z_ajustado[r, c], int(r), int(c))
        for r, c in zip(*np.where(borda))
    ]
    heapq.heapify(pilha)
    visitado[borda] = True

    epsilon = 1e-5
    while pilha:
        zc, r, c = heapq.heappop(pilha)
        for dr, dc in _D8_OFFSETS:
            rn, cn = r + dr, c + dc
            if 0 <= rn < rows and 0 <= cn < cols and not visitado[rn, cn]:
                zn = z_ajustado[rn, cn]
                if not np.isfinite(zn):
                    visitado[rn, cn] = True
                    continue
                novo = max(zn, zc + epsilon)
                z_ajustado[rn, cn] = novo
                heapq.heappush(pilha, (novo, rn, cn))
                visitado[rn, cn] = True
    return z_ajustado


def _direcoes_fluxo(z):
    """Direção D8 (código: 1=E, 2=SE, 4=S, 8=SO, 16=O, 32=NO, 64=N, 128=NE)."""
    rows, cols = z.shape
    direcao = np.zeros((rows, cols), dtype=np.int32)
    z_flood = _flats_resolviveis(z)

    melhor_queda = np.full((rows, cols), -np.inf)
    for cod, (dr, dc), dist in zip(_D8_CODES, _D8_OFFSETS, _D8_DIST):
        rn = np.arange(rows)[:, None] + dr
        cn = np.arange(cols)[None, :] + dc
        valido = (rn >= 0) & (rn < rows) & (cn >= 0) & (cn < cols) & np.isfinite(z)
        rn_c = np.clip(rn, 0, rows - 1)
        cn_c = np.clip(cn, 0, cols - 1)
        queda = np.where(
            valido,
            (z_flood - z_flood[rn_c, cn_c]) / dist,
            -np.inf,
        )
        substituir = queda > melhor_queda
        direcao[substituir] = cod
        melhor_queda[substituir] = queda[substituir]
    direcao[~np.isfinite(z)] = 0
    return direcao


def _acumulacao(direcao):
    """Fluxo acumulado (nº de células a montante) via ordenação topológica."""
    rows, cols = direcao.shape
    acum = np.ones((rows, cols), dtype=np.float64)
    cod_to_off = dict(zip(_D8_CODES, _D8_OFFSETS))

    rr_idx, cc_idx = np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij")
    dr = np.vectorize(lambda c: cod_to_off[c][0] if c in cod_to_off else 0)(direcao)
    dc = np.vectorize(lambda c: cod_to_off[c][1] if c in cod_to_off else 0)(direcao)
    rn = rr_idx + dr
    cn = cc_idx + dc
    valido = (direcao != 0) & (rn >= 0) & (rn < rows) & (cn >= 0) & (cn < cols)

    receptores = np.full((rows, cols, 2), -1, dtype=np.int64)
    receptores[valido, 0] = rn[valido]
    receptores[valido, 1] = cn[valido]

    indeg = np.zeros((rows, cols), dtype=np.int32)
    np.add.at(indeg, (rn[valido], cn[valido]), 1)

    fila = [
        (int(r), int(c))
        for r, c in zip(*np.where(indeg == 0))
    ]
    processadas = 0
    while processadas < len(fila):
        r, c = fila[processadas]
        processadas += 1
        rn2, cn2 = receptores[r, c]
        if rn2 >= 0:
            acum[rn2, cn2] += acum[r, c]
            indeg[rn2, cn2] -= 1
            if indeg[rn2, cn2] == 0:
                fila.append((rn2, cn2))
    return acum, receptores


def _strahler(receptores, acum, limiar_celulas):
    """Ordem Strahler em cada célula com fluxo acima do limiar.

    Passada única correta (bug da v1.1.6 corrigido na v1.1.7): antes o
    laço lia a ordem das células a montante ANTES de tê-la escrito — toda
    célula lia 0, canais com um único afluente recebiam ordem 0 e sumiam
    da rede, deixando o resumo com "0,00 km" apesar de haver trechos.

    Agora: (1) coleta os contribuintes de canal de cada receptor e
    (2) processa as células da nascente (menor acumulação) para a foz —
    todo contribuinte tem acumulação estritamente menor que o receptor,
    então sua ordem já está calculada quando o receptor é processado.
    """
    rows, cols = receptores.shape[:2]
    ordem = np.zeros((rows, cols), dtype=np.int16)
    canal_mask = (acum >= limiar_celulas) & (receptores[:, :, 0] >= 0)

    cells = [
        (int(r), int(c))
        for r, c in zip(*np.where(canal_mask))
    ]
    # 1. contribuintes de canal de cada receptor
    contribuintes = {}
    for r, c in cells:
        rn, cn = int(receptores[r, c][0]), int(receptores[r, c][1])
        contribuintes.setdefault((rn, cn), []).append((r, c))

    # 2. nascente -> foz: regra de Strahler
    #    sem afluente de canal = ordem 1; com 2+ afluentes de ordem máxima
    #    igual a ordem sobe; com um só afluente máximo, mantém a ordem dele.
    cells.sort(key=lambda rc: acum[rc[0], rc[1]])
    for r, c in cells:
        afluentes = contribuintes.get((r, c))
        if not afluentes:
            ordem[r, c] = 1
        else:
            ordens = [int(ordem[a[0], a[1]]) for a in afluentes]
            mx = max(ordens)
            ordem[r, c] = mx + 1 if ordens.count(mx) > 1 else mx
    return ordem


def _tracos_vetoriais(receptores, ordem, meta):
    """Constrói linhas (QgsGeometry) dos canais, agrupadas por ordem Strahler."""
    from qgis.core import QgsGeometry, QgsPointXY

    rows, cols = receptores.shape[:2]
    xmin, ymin, xmax, ymax = meta["extent"]
    px, py = meta["pixel_x"], meta["pixel_y"]
    um = meta["unidade_m"]

    def xy(c, r):
        return QgsPointXY(xmin + (c + 0.5) * px, ymax - (r + 0.5) * py)

    visitados = np.zeros((rows, cols), dtype=bool)
    trechos = []
    for r, c in zip(*np.where(ordem >= 1)):
        if visitados[r, c]:
            continue
        pontos = []
        rr, cc = int(r), int(c)
        ordem_atual = int(ordem[rr, cc])
        while (
            0 <= rr < rows and 0 <= cc < cols
            and ordem[rr, cc] >= 1
            and not visitados[rr, cc]
        ):
            visitados[rr, cc] = True
            pontos.append(xy(cc, rr))
            rn, cn = receptores[rr, cc]
            if rn < 0 or ordem[rn, cn] < 1:
                break
            if ordem[rn, cn] > ordem_atual:
                pontos.append(xy(cn, rn))
                break
            rr, cc = int(rn), int(cn)
        if len(pontos) >= 2:
            ext_m = sum(
                math.hypot(
                    (pontos[i + 1].x() - pontos[i].x()) * um,
                    (pontos[i + 1].y() - pontos[i].y()) * um,
                )
                for i in range(len(pontos) - 1)
            )
            trechos.append(
                {
                    "geometria": QgsGeometry.fromPolylineXY(pontos),
                    "ordem": ordem_atual,
                    "extensao_m": ext_m,
                }
            )
    return trechos


def calcular_drenagem(raster_layer, limiar_ha=0.5, max_dim=1000):
    """Gera a rede de drenagem classificada por ordem Strahler.

    limiar_ha: área mínima de contribuição (hectares) para formar um canal.
    """
    m = _ler_mde(raster_layer, max_dim)
    z = m["array"]
    direcao = _direcoes_fluxo(z)
    acum, receptores = _acumulacao(direcao)

    area_celula_ha = m["pixel_area_m2"] / 10000.0
    limiar_celulas = max(1, int(round(limiar_ha / max(area_celula_ha, 1e-9))))
    ordem = _strahler(receptores, acum, limiar_celulas)
    trechos = _tracos_vetoriais(receptores, ordem, m)

    por_ordem = {}
    for t in trechos:
        o = t["ordem"]
        por_ordem.setdefault(o, {"trechos": 0, "extensao_m": 0.0})
        por_ordem[o]["trechos"] += 1
        por_ordem[o]["extensao_m"] += t["extensao_m"]

    ordem_max = max(por_ordem.keys()) if por_ordem else 0
    total_km = sum(v["extensao_m"] for v in por_ordem.values()) / 1000.0
    if ordem_max >= 3:
        pct_principal = 100.0 * por_ordem[ordem_max]["extensao_m"] / max(
            1e-9, sum(v["extensao_m"] for v in por_ordem.values())
        )
        resumo = "{:.1f} km de canais; o principal ({}ª ordem) concentra {:.0f}% da extensão".format(
            total_km, ordem_max, pct_principal
        )
    elif por_ordem:
        resumo = (
            "{:.1f} km de canais mapeados na rede de drenagem do talhão".format(total_km)
        )
        if total_km <= 0.005:
            # havia trecho(s) mas extensão (quase) nula: o usuário deve
            # reduzir o limiar para traçar canais mais longos
            sugestao = max(0.05, limiar_ha / 5.0)
            resumo += (
                " — rede muito curta: reduza a área mínima de contribuição "
                "(teste {:.2f} ha ou menos)".format(sugestao)
            )
    else:
        sugestao = max(0.05, limiar_ha / 5.0)
        resumo = (
            "Nenhum canal identificado — reduza a área mínima de contribuição "
            "(teste {:.2f} ha ou menos) e verifique se o MDE cobre uma área "
            "com relevo e CRS métrico (UTM/SIRGAS 2000)".format(sugestao)
        )

    return {
        "trechos": trechos,
        "por_ordem": por_ordem,
        "ordem_max": ordem_max,
        "total_km": total_km,
        "resumo": resumo,
        "meta": m,
    }


# ---------------------------------------------------------------------------
# Terraços — retenção e transbordamento
# ---------------------------------------------------------------------------
CORES_TERRACO = {
    "retida": "#a1d99b",
    "recebe_retida": "#a1d99b",
    "transborda_recebe": "#fdae6b",
    "transborda_sai": "#d9d9d9",
    "sai_borda": "#f4a582",
}

ROTULOS_TERRACO = {
    "retida": "Retida no próprio terraço",
    "recebe_retida": "Terraço que recebe e retém",
    "transborda_recebe": "Transborda e fica retida",
    "transborda_sai": "Transborda e sai",
    "sai_borda": "Sai pelas bordas",
}


def calcular_terraco_comportamento(raster_layer, camada_terraco, max_dim=800):
    """Classifica o comportamento hídrico de cada terraço.

    camada_terraco: QgsVectorLayer (polígonos) desenhado/importado pelo
    usuário. O MDE fornece a elevação média de cada terraço, usada para
    ordenar a cascata e estimar onde a água transborda.
    """
    from qgis.core import QgsFeatureRequest, QgsGeometry, QgsPointXY

    m = _ler_mde(raster_layer, max_dim)
    z = m["array"]
    xmin, ymin, xmax, ymax = m["extent"]
    px, py = m["pixel_x"], m["pixel_y"]

    # grade de centros de célula (para teste de contenção vetoriazado)
    centros_x = xmin + (np.arange(m["largura"]) + 0.5) * px
    centros_y = ymax - (np.arange(m["altura"]) + 0.5) * py
    XX, YY = np.meshgrid(centros_x, centros_y)
    pontos_grades = [QgsPointXY(x, y) for x, y in zip(XX.ravel(), YY.ravel())]
    geoms_grades = [QgsGeometry.fromPointXY(p) for p in pontos_grades]

    feats = [f for f in camada_terraco.getFeatures(QgsFeatureRequest()) if f.geometry() and not f.geometry().isEmpty()]
    elevacoes = {}
    areas = {}
    for i, feat in enumerate(feats):
        geom = feat.geometry()
        dentro = np.array([geom.contains(g) for g in geoms_grades])  # lento, mas aceitável
        dentro = dentro.reshape(m["altura"], m["largura"])
        vals = z[dentro & np.isfinite(z)]
        if vals.size:
            elevacoes[i] = float(np.mean(vals))
        else:
            bb = geom.boundingBox()
            c0 = max(0, int((bb.xMinimum() - xmin) / px))
            c1 = min(m["largura"] - 1, int((bb.xMaximum() - xmin) / px))
            r0 = max(0, int((ymax - bb.yMaximum()) / py))
            r1 = min(m["altura"] - 1, int((ymax - bb.yMinimum()) / py))
            sub = z[r0 : r1 + 1, c0 : c1 + 1]
            elevacoes[i] = float(np.nanmean(sub)) if sub.size else np.nan
        areas[i] = geom.area() / 10000.0  # m² -> ha (CRS métrico)

    # cascata: terraços ordenados da montante (cota alta) para a jusante (cota baixa)
    idx_ordenado = sorted(
        [i for i in elevacoes if np.isfinite(elevacoes[i])],
        key=lambda i: -elevacoes[i],
    )

    comportamento = {}
    for pos, i in enumerate(idx_ordenado):
        a_montante = [
            j
            for j in idx_ordenado[:pos]
            if not comportamento.get(j, ("",))[0].startswith(("transborda_sai", "sai"))
        ]
        agua_recebida = sum(areas[j] for j in a_montante)

        if not a_montante:
            cat = "retida"
        else:
            capacidade = _capacidade_estimada(z, feats[i].geometry(), m, elevacoes[i])
            if agua_recebida > capacidade:
                jusante = [
                    j
                    for j in idx_ordenado[pos + 1 :]
                    if not comportamento.get(j, ("",))[0].startswith(("transborda_sai", "sai"))
                ]
                cat = "transborda_recebe" if jusante else "transborda_sai"
            else:
                cat = "recebe_retida"
        comportamento[i] = (cat, agua_recebida)

    por_categoria = {}
    for i, (cat, agua) in comportamento.items():
        por_categoria.setdefault(cat, {"area_ha": 0.0, "n": 0})
        por_categoria[cat]["area_ha"] += areas.get(i, 0.0)
        por_categoria[cat]["n"] += 1

    total_ha = sum(a for a in areas.values()) or 1.0
    pct_retida = (
        sum(v["area_ha"] for k, v in por_categoria.items() if k in ("retida", "recebe_retida"))
        / total_ha
        * 100.0
    )
    pct_transborda = (
        sum(v["area_ha"] for k, v in por_categoria.items() if k.startswith("transborda"))
        / total_ha
        * 100.0
    )

    resumo = "Os terraços seguram a água de {:.0f}% da área; {:.0f}% transborda em cascata".format(
        round(pct_retida), round(pct_transborda)
    )

    return {
        "comportamento": comportamento,
        "feats": feats,
        "areas_ha": areas,
        "elevacoes": elevacoes,
        "cores": dict(CORES_TERRACO),
        "rotulos": dict(ROTULOS_TERRACO),
        "por_categoria": por_categoria,
        "pct_retida": pct_retida,
        "pct_transborda": pct_transborda,
        "resumo": resumo,
        "meta": m,
    }


def _capacidade_estimada(z, geom, meta, cota_media):
    """Volume relativo retido antes de transbordar (m³·ha/ha, proxy).

    Usa a diferença entre a cota média interna e a cota do "vertedor"
    (ponto mais baixo da borda do bounding box), multiplicada pela área.
    """
    xmin, ymin, xmax, ymax = meta["extent"]
    px, py = meta["pixel_x"], meta["pixel_y"]
    bb = geom.boundingBox()
    c0 = max(0, int((bb.xMinimum() - xmin) / px))
    c1 = min(meta["largura"] - 1, int((bb.xMaximum() - xmin) / px))
    r0 = max(0, int((ymax - bb.yMaximum()) / py))
    r1 = min(meta["altura"] - 1, int((ymax - bb.yMinimum()) / py))

    borda_vals = []
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            if r in (r0, r1) or c in (c0, c1):
                if np.isfinite(z[r, c]):
                    borda_vals.append(z[r, c])
    vertedor = min(borda_vals) if borda_vals else cota_media
    profundidade = max(0.0, cota_media - vertedor)
    area_m2 = geom.area()
    return profundidade * area_m2 / 10000.0  # proxy de capacidade (m³/ha)

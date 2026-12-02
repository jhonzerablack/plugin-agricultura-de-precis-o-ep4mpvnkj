# -*- coding: utf-8 -*-
"""
Linhas de plantio e pulverização (v1.4.0) — comando da aba Índices.

Gera, sobre o talhão (extensão do ortomosaico), DUAS camadas vetoriais de
LINHAS (LINESTRING — nome WKB exato exigido pelo provedor memory do QGIS;
nunca "Line?") num único GeoPackage:

- "linhas_plantio"      — espaçamento escolhido pelo usuário (padrão 0,5 m);
- "linhas_pulverizacao" — faixas largas de pulverização (padrão 12 m).

Padrão agronômico (v1.4.0, corrigido após teste de campo):

1. BORDADURA — uma faixa de margem SEM plantio ao longo das bordas do
   talhão (padrão 3 m, configurável). O gerador encolhe o polígono da área
   (buffer negativo) e traça as linhas só dentro da área útil.

2. LINHAS SEGUINDO O NÍVEL DO TERRENO — quando há um MDE (raster de
   elevação, 1 banda) no projeto, cada linha é amostrada no MDE e curvada
   passo a passo para acompanhar as curvas de nível (a direção é desviada
   na direção de menor declive cruzado). Sem MDE, as linhas são retas na
   direção escolhida — e o aviso diz isso ao usuário.

O GeoPackage é recriado com sobrescrita (DeleteDataSource antes de
CreateDataSource + opção OVERWRITE=YES na camada) e, se o arquivo estiver
preso por outro processo, cai para um nome alternativo — gerar de novo na
mesma pasta NUNCA falha com "already exists". As duas camadas são gravadas
ANTES de qualquer registro no projeto (o QGIS prende o .gpkg aberto quando
a camada entra no painel — gravar depois era a causa do erro antigo das
linhas de pulverização).

Qt5/Qt6: nunca enums curtos do Qt5; estilo por QgsLineSymbol.createSimple;
vértices convertidos via geom.vertices() (QgsGeometry não tem exportToWkb).
"""

import math
import os

import numpy as np
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsGeometry,
    QgsLineSymbol,
    QgsPointXY,
    QgsProject,
    QgsRectangle,
    QgsSingleSymbolRenderer,
    QgsUnitTypes,
    QgsVectorLayer,
)

from .qt_compat import GEOM_LINHA, UNIDADE_GRAUS, UNIDADE_METROS
from .terreno import _ler_mde

COR_PLANTIO = "#1a9641"  # verde-escuro
COR_PULVERIZACAO = "#2166ac"  # azul

ESPACAMENTO_PULVERIZACAO_M = 12.0  # faixa larga padrão da pulverização
BORDADURA_PADRAO_M = 3.0

_PESO_CURVA = 0.35  # intensidade do desvio em direção ao nível (0 = reto)


# ---------------------------------------------------------------------------
# Direção detectada (mantida da 1.4.0 original — PCA dos pixels de lavoura)
# ---------------------------------------------------------------------------
def direcao_detectada(array, extent_tupla, limiar=-0.05):
    """Ângulo dominante (graus, 0-180) da área cultivada, quando detectável.

    Procura, entre os pixels válidos do mapa de calor, os que pertencem à
    lavoura (índice > limiar = vegetação ativa) e ajusta a linha de melhor
    encaixe (PCA das coordenadas desses pixels). Retorna None quando o
    padrão não é claro.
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
    if int(masc.sum()) < 20:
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
    if razao < 2.0:
        return None
    vx, vy = autovec[:, int(np.argmax(autoval))]
    return math.degrees(math.atan2(vy, vx)) % 180.0


# ---------------------------------------------------------------------------
# MDE: preparo e amostragem (elevação e gradiente)
# ---------------------------------------------------------------------------
def _preparar_mde(camada_mde, crs_linhas):
    """Contexto de amostragem do MDE (dict) ou None quando indisponível."""
    if camada_mde is None:
        return None
    try:
        info = _ler_mde(camada_mde)
    except Exception:
        return None
    arr = info.get("array")
    if arr is None or arr.size == 0 or info.get("largura", 0) < 2:
        return None

    crs_mde = None
    if info.get("crs_authid"):
        crs_mde = QgsCoordinateReferenceSystem(info["crs_authid"])
    transf = None
    if (
        crs_mde is not None and crs_mde.isValid() and crs_linhas is not None
        and crs_mde.authid() != crs_linhas.authid()
    ):
        try:
            transf = QgsCoordinateTransform(crs_linhas, crs_mde, QgsProject.instance())
        except Exception:
            transf = None

    fator_m = 1.0
    try:
        if crs_mde and crs_mde.isValid() and crs_mde.mapUnits() == UNIDADE_GRAUS:
            fator_m = 111320.0  # 1 grau ≈ 111,32 km — amostragem aproximada
    except Exception:
        pass

    xmin, ymin, xmax, ymax = info["extent"]
    return {
        "arr": arr,
        "larg": int(info["largura"]),
        "alt": int(info["altura"]),
        "xmin": xmin,
        "ymax": ymax,
        "px": float(info["pixel_x"]),
        "py": float(info["pixel_y"]),
        "px_m": float(info["pixel_x"]) * fator_m,
        "py_m": float(info["pixel_y"]) * fator_m,
        "transf": transf,
    }


def _elevacao(ctx, x, y):
    """Elevação (bilinear) no ponto; NaN fora do MDE ou sem dado."""
    xm, ym = x, y
    if ctx["transf"] is not None:
        try:
            p = ctx["transf"].transform(QgsPointXY(x, y))
            xm, ym = p.x(), p.y()
        except Exception:
            return float("nan")
    col = (xm - ctx["xmin"]) / ctx["px"] - 0.5
    lin = (ctx["ymax"] - ym) / ctx["py"] - 0.5
    c0, l0 = int(math.floor(col)), int(math.floor(lin))
    if l0 < 0 or c0 < 0 or l0 >= ctx["alt"] or c0 >= ctx["larg"]:
        return float("nan")
    arr = ctx["arr"]
    alt, larg = ctx["alt"], ctx["larg"]
    fx, fy = col - c0, lin - l0
    total, peso = 0.0, 0.0
    for l, c, w in (
        (l0, c0, (1 - fx) * (1 - fy)),
        (l0, min(c0 + 1, larg - 1), fx * (1 - fy)),
        (min(l0 + 1, alt - 1), c0, (1 - fx) * fy),
        (min(l0 + 1, alt - 1), min(c0 + 1, larg - 1), fx * fy),
    ):
        v = float(arr[l, c])
        if np.isfinite(v):
            total += v * w
            peso += w
    return total / peso if peso > 0 else float("nan")


def _direcao_nivel(ctx, x, y, direcao):
    """Direção (dx, dy) desviada para acompanhar o nível do terreno.

    Amostra o gradiente do MDE no ponto e mistura a direção atual com a
    direção de curva de nível (perpendicular ao gradiente). Sem dado do
    MDE no ponto, devolve a direção original (segue reto).
    """
    dx, dy = direcao
    e_c = _elevacao(ctx, x, y)
    e_l = _elevacao(ctx, x - ctx["px"], y)
    e_r = _elevacao(ctx, x + ctx["px"], y)
    e_d = _elevacao(ctx, x, y - ctx["py"])
    e_u = _elevacao(ctx, x, y + ctx["py"])
    if not all(np.isfinite(v) for v in (e_c, e_l, e_r, e_d, e_u)):
        return dx, dy
    gx = (e_r - e_l) / (2.0 * ctx["px_m"]) if ctx["px_m"] > 0 else 0.0
    gy = (e_u - e_d) / (2.0 * ctx["py_m"]) if ctx["py_m"] > 0 else 0.0
    norm = math.hypot(gx, gy)
    if norm < 1e-6:
        return dx, dy  # terreno plano no entorno: segue reto
    # direção de nível = perpendicular ao gradiente
    lx, ly = -gy / norm, gx / norm
    if lx * dx + ly * dy < 0:  # mantém o sentido original da linha
        lx, ly = -lx, -ly
    vx, vy = dx + _PESO_CURVA * lx, dy + _PESO_CURVA * ly
    norm_v = math.hypot(vx, vy)
    if norm_v < 1e-9:
        return dx, dy
    return vx / norm_v, vy / norm_v


# ---------------------------------------------------------------------------
# Traçado das linhas (área útil = polígono já com bordadura)
# ---------------------------------------------------------------------------
def _poligono_util(extent_tupla, bordadura_m):
    """Polígono da área em CRS métrico com a bordadura aplicada.

    Retorna (QgsGeometry, avisos): o polígono do talhão (extensão) encolhido
    pela bordadura; se a bordadura consome toda a área, volta ao polígono
    original com aviso.
    """
    xmin, ymin, xmax, ymax = extent_tupla
    poligono = QgsGeometry.fromRect(QgsRectangle(xmin, ymin, xmax, ymax))
    avisos = []
    if bordadura_m > 0:
        encolhido = poligono.buffer(-float(bordadura_m), 8)
        if encolhido is not None and not encolhido.isEmpty() and encolhido.area() > 1.0:
            poligono = encolhido
        else:
            avisos.append(
                "Bordadura de {:.1f} m consumiria toda a área do talhão — "
                "as linhas foram traçadas até as margens.".format(bordadura_m)
            )
    return poligono, avisos


def _tracar_linha(ponto, direcao, poligono_m, comprimento_max, passo_m, mde_ctx):
    """Polilinha que sai de `ponto` seguindo `direcao`, curvada pelo MDE.

    Para ao sair da área útil; devolve a lista de pontos (CRS métrico).
    """
    pontos = [ponto]
    x, y = ponto.x(), ponto.y()
    dx, dy = direcao
    restante = comprimento_max
    while restante > 0:
        if mde_ctx is not None:
            dx, dy = _direcao_nivel(mde_ctx, x, y, (dx, dy))
        novo = QgsPointXY(x + dx * passo_m, y + dy * passo_m)
        if not poligono_m.contains(novo):
            break
        pontos.append(novo)
        x, y = novo.x(), novo.y()
        restante -= passo_m
    return pontos


def _comprimento(pontos):
    total = 0.0
    for a, b in zip(pontos, pontos[1:]):
        total += math.hypot(b.x() - a.x(), b.y() - a.y())
    return total


def _gerar_geometrias(poligono_m, ang_graus, passo, mde_ctx):
    """Linhas da área útil: (linhas, tentadas, candidatas).

    linhas     = [(lista_de_pontos, comprimento_m), ...];
    tentadas   = sementes varridas (passo a passo do espaçamento);
    candidatas = sementes cujo recorte no polígono deu uma linha válida —
                 diferença grande entre os dois números indica polígono/área
                 incompatível com a varredura.

    Varre o polígono perpendicular à direção escolhida; cada semente é
    curvada pelo MDE (quando disponível) ou permanece a reta recortada.
    """
    rad = math.radians(float(ang_graus))
    dx, dy = math.cos(rad), math.sin(rad)
    caixa = poligono_m.boundingBox()
    w, h = caixa.width(), caixa.height()
    cx, cy = caixa.center().x(), caixa.center().y()
    alcance = (w * abs(math.sin(rad)) + h * abs(math.cos(rad))) / 2.0
    comprimento = (w * abs(dy) + h * abs(dx)) / 2.0 + max(w, h)
    passo_m = max(0.25, min(float(passo), 2.0))  # refinamento da curva

    saida = []
    tentadas = 0
    candidatas = 0
    t = -alcance
    while t <= alcance:
        tentadas += 1
        px, py = cx - dy * t, cy + dx * t
        semente = QgsGeometry.fromPolylineXY([
            QgsPointXY(px - dx * comprimento, py - dy * comprimento),
            QgsPointXY(px + dx * comprimento, py + dy * comprimento),
        ])
        cortada = semente.intersection(poligono_m)
        # QGIS 4.x: type() devolve o enum escoped Qgis.GeometryType, que NÃO
        # compara com int cru (comparar com 1 descartava TODAS as linhas no
        # QGIS 4.2 — era a causa do "nenhuma linha gerada" mesmo com bordadura
        # pequena e CRS métrico). Comparar sempre com GEOM_LINHA do qt_compat.
        if cortada.isEmpty():
            t += passo
            continue
        try:
            eh_linha = cortada.type() == GEOM_LINHA
        except Exception:
            eh_linha = True  # build sem .type(): aceita e deixa o recorte falar
        if not eh_linha:
            t += passo
            continue
        candidatas += 1
        vertices = [(v.x(), v.y()) for v in cortada.vertices()]
        if len(vertices) < 2:
            t += passo
            continue
        p_ini = QgsPointXY(*vertices[0])
        p_fim = QgsPointXY(*vertices[-1])
        if mde_ctx is not None:
            ddx, ddy = p_fim.x() - p_ini.x(), p_fim.y() - p_ini.y()
            norm = math.hypot(ddx, ddy)
            if norm < 1e-9:
                t += passo
                continue
            ddx, ddy = ddx / norm, ddy / norm
            ida = _tracar_linha(p_ini, (ddx, ddy), poligono_m, comprimento * 1.5, passo_m, mde_ctx)
            volta = _tracar_linha(p_ini, (-ddx, -ddy), poligono_m, comprimento * 1.5, passo_m, mde_ctx)
            pontos = list(reversed(volta)) + ida[1:]
            comp = _comprimento(pontos)
            # curvou pouco e perdeu cobertura? mantém a reta recortada
            reta_comp = cortada.length()
            if comp < reta_comp * 0.8:
                pontos = [QgsPointXY(x, y) for x, y in vertices]
                comp = reta_comp
        else:
            pontos = [QgsPointXY(x, y) for x, y in vertices]
            comp = _comprimento(pontos)
        if comp >= passo:  # descarta fragmentos minúsculos
            saida.append((pontos, comp))
        t += passo
    return saida, tentadas, candidatas


# ---------------------------------------------------------------------------
# GeoPackage: sobrescrita garantida (nunca "already exists")
# ---------------------------------------------------------------------------
def _abrir_gpkg(pasta_execucao):
    """Cria/limpa o GeoPackage desta execução. Retorna (caminho, ds, erro)."""
    from osgeo import ogr

    driver = ogr.GetDriverByName("GPKG")
    if driver is None:
        return None, None, "driver GPKG do OGR indisponível nesta instalação do QGIS"
    base = os.path.join(pasta_execucao, "linhas_operacionais.gpkg")
    for tentativa in range(1, 6):
        alvo = base if tentativa == 1 else os.path.join(
            pasta_execucao, "linhas_operacionais_{}.gpkg".format(tentativa)
        )
        if os.path.exists(alvo):
            # Sobrescrita: remove o arquivo antigo (reexecução na mesma pasta
            # ou camada antiga de outra execução que prendeu o caminho).
            try:
                driver.DeleteDataSource(alvo)
            except Exception:
                pass
        if not os.path.exists(alvo):
            try:
                ds = driver.CreateDataSource(alvo)
            except Exception as exc:
                return None, None, "não foi possível criar o GeoPackage das linhas ({})".format(exc)
            if ds is not None:
                return alvo, ds, ""
    return None, None, (
        "o GeoPackage das linhas está travado por outro processo "
        "(feche as camadas antigas ou reabra o QGIS e tente de novo)"
    )


def _camada_ogr_limpa(ds, nome, srs):
    """Cria a camada OGR sobrescrevendo a de mesmo nome, se existir."""
    from osgeo import ogr

    try:
        for i in range(ds.GetLayerCount()):
            if ds.GetLayerByIndex(i).GetName() == nome:
                ds.DeleteLayer(i)
                break
    except Exception:
        pass
    return ds.CreateLayer(nome, srs, ogr.wkbLineString, ["OVERWRITE=YES"])


def _gravar_linhas_ogr(camada_ogr, classe, passo, bordadura, angulo, linhas):
    """Grava as feições; linhas = [(pontos, comprimento_m), ...]."""
    from osgeo import ogr

    camada_ogr.CreateField(ogr.FieldDefn("classe", ogr.OFTString))
    camada_ogr.CreateField(ogr.FieldDefn("espacamento_m", ogr.OFTReal))
    camada_ogr.CreateField(ogr.FieldDefn("comprimento_m", ogr.OFTReal))
    camada_ogr.CreateField(ogr.FieldDefn("bordadura_m", ogr.OFTReal))
    camada_ogr.CreateField(ogr.FieldDefn("angulo_graus", ogr.OFTReal))
    n, total = 0, 0.0
    for pontos, comp in linhas:
        feat = ogr.Feature(camada_ogr.GetLayerDefn())
        feat.SetField("classe", classe)
        feat.SetField("espacamento_m", float(passo))
        feat.SetField("comprimento_m", float(comp))
        feat.SetField("bordadura_m", float(bordadura))
        feat.SetField("angulo_graus", float(angulo))
        linha = ogr.Geometry(ogr.wkbLineString)
        for p in pontos:
            linha.AddPoint_2D(float(p.x()), float(p.y()))
        feat.SetGeometry(linha)
        if camada_ogr.CreateFeature(feat):
            n += 1
            total += float(comp)
        feat = None
    return n, total


# ---------------------------------------------------------------------------
# Função principal
# ---------------------------------------------------------------------------
def gerar_linhas_operacionais(
    extent_tupla,
    pasta_execucao,
    authid="",
    espacamento_m=0.5,
    angulo_graus=90.0,
    bordadura_m=BORDADURA_PADRAO_M,
    camada_mde=None,
):
    """Gera as DUAS camadas de linhas (plantio e pulverização) num GeoPackage.

    espacamento_m: distância entre linhas de PLANTIO em metros (0,5 padrão).
    angulo_graus:  90 = norte-sul (padrão), 0 = leste-oeste.
    bordadura_m:   faixa sem plantio junto às margens (3 m padrão; 0 desliga).
    camada_mde:    raster de elevação (QgsRasterLayer) p/ curvar as linhas
                   com o relevo; None = linhas retas.

    Retorna (resultado, erros):
      resultado = {"gpkg": caminho,
                   "plantio": {"camada", "n", "comprimento_m"} | None,
                   "pulverizacao": {...} | None, "avisos": [...]}
      Em falha fatal: (None, [mensagem_em_português]).
    """
    if not extent_tupla or len(extent_tupla) != 4:
        return None, ["sem a extensão geográfica da talha"]
    try:
        xmin, ymin, xmax, ymax = (float(v) for v in extent_tupla)
    except (TypeError, ValueError):
        return None, ["extensão geográfica da talha inválida"]
    if xmax <= xmin or ymax <= ymin:
        return None, ["extensão geográfica da talha inválida"]
    try:
        passo = float(espacamento_m)
        if passo <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return None, ["espaçamento inválido (informe em metros, ex.: 0.5)"]
    try:
        bordadura = max(0.0, float(bordadura_m))
    except (TypeError, ValueError):
        bordadura = BORDADURA_PADRAO_M

    # CRS MÉTRICO: o passo do usuário é em METROS — em CRS geográfico (graus)
    # 1 "metro" viraria 1 grau (~111 km). Reprojeta para UTM 22S quando o CRS
    # de origem não é métrico e volta ao CRS original ao final.
    crs_fonte = QgsCoordinateReferenceSystem(authid) if authid else None
    crs_metros = crs_fonte
    if crs_metros is None or not crs_metros.isValid() or crs_metros.mapUnits() != (
        UNIDADE_METROS
    ):
        # fallback: projeta para UTM 22S (o CRS padrão dos voos no Brasil).
        # Nunca 4326: com graus, o passo de espaçamento/bordadura em "metros"
        # viraria graus (~111 km) e o buffer interno consumiria a área toda
        # na primeira iteração do laço (a origem do "nenhuma linha gerada"
        # em CRS geográfico).
        crs_metros = QgsCoordinateReferenceSystem("EPSG:31982")
    if not crs_metros.isValid():
        return None, [
            "nenhum CRS métrico disponível nesta instalação do QGIS (nem o "
            "EPSG:31982) — instale o banco de SRIDs do QGIS (Menu Preferências/"
            "Options) e tente de novo; sem CRS métrico o espaçamento em metros "
            "não pode ser respeitado."
        ]
    authid_metros = crs_metros.authid() or authid
    transf_volta = None
    if crs_fonte and crs_fonte.isValid() and crs_fonte.authid() != authid_metros:
        transf_ida = QgsCoordinateTransform(crs_fonte, crs_metros, QgsProject.instance())
        transf_volta = QgsCoordinateTransform(crs_metros, crs_fonte, QgsProject.instance())
        canto1 = transf_ida.transform(QgsPointXY(xmin, ymin))
        canto2 = transf_ida.transform(QgsPointXY(xmax, ymax))
        xmin_m, xmax_m = sorted((canto1.x(), canto2.x()))
        ymin_m, ymax_m = sorted((canto1.y(), canto2.y()))
        extent_m = (xmin_m, ymin_m, xmax_m, ymax_m)
    else:
        extent_m = (xmin, ymin, xmax, ymax)

    os.makedirs(pasta_execucao, exist_ok=True)
    avisos = []

    poligono_m, avisos_b = _poligono_util(extent_m, bordadura)
    avisos.extend(avisos_b)

    mde_ctx = _preparar_mde(camada_mde, crs_metros)

    try:
        from osgeo import ogr, osr
    except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
        return None, ["GDAL/OGR indisponível nesta instalação do QGIS ({})".format(exc)]

    linhas_plantio, tentadas_p, candidatas_p = _gerar_geometrias(
        poligono_m, angulo_graus, passo, mde_ctx
    )
    linhas_pulv, tentadas_s, candidatas_s = _gerar_geometrias(
        poligono_m, angulo_graus, ESPACAMENTO_PULVERIZACAO_M, mde_ctx
    )
    if not linhas_plantio and not linhas_pulv:
        # Diagnóstico numérico real (extensão, área útil, tentativas) em vez
        # do genérico "verifique a bordadura e a extensão": com estes números o
        # usuário vê se a bordadura consumiu a área, se a varredura nem tentou
        # linhas (extensão/CRS errado) ou se as tentativas não recortaram nada.
        caixa = poligono_m.boundingBox()
        area_util_ha = poligono_m.area() / 10000.0
        area_total_ha = (xmax_m - xmin_m) * (ymax_m - ymin_m) / 10000.0
        erros.append(
            "Nenhuma linha pôde ser gerada — diagnóstico: extensão do talhão "
            "{:.1f} × {:.1f} m (área total {:.2f} ha) em {}; área útil após a "
            "bordadura de {:.1f} m: {:.2f} ha ({}); espaçamento do plantio "
            "{:.2f} m; linhas varridas: plantio {} ({} válidas), pulverização "
            "{} ({} válidas). {}".format(
                xmax_m - xmin_m, ymax_m - ymin_m, area_total_ha, authid_metros,
                bordadura, area_util_ha,
                "bordadura consumiu a área útil"
                if area_util_ha <= 0.0001
                else "área útil OK",
                passo, tentadas_p, candidatas_p, tentadas_s, candidatas_s,
                "Se a área útil está OK e as linhas varridas são dezenas, "
                "reporte o erro ao suporte."
                if tentadas_p > 0
                else "A varredura nem começou — a extensão da talha está "
                "vazia ou invertida (xmin≥xmax ou ymin≥ymax).",
            )
        )
        return None, erros

    # Gravação: as DUAS camadas entram no MESMO GeoPackage ANTES de qualquer
    # registro no projeto (o QGIS prende o .gpkg aberto no Windows quando a
    # camada entra no painel — gravar depois era o erro das pulverizações).
    caminho_gpkg, ds_vec, erro = _abrir_gpkg(pasta_execucao)
    if erro:
        return None, [erro]
    srs = None
    if authid_metros:
        # O SRS do GeoPackage é o CRS MÉTRICO das coordenadas gravadas
        # (authid_metros) — nunca o CRS de origem (a extensão foi reprojectada).
        srs = osr.SpatialReference()
        try:
            srs.SetFromUserInput(authid_metros)
        except Exception:
            srs = None

    especificacoes = (
        ("linhas_plantio", "Plantio", passo, linhas_plantio),
        ("linhas_pulverizacao", "Pulverização", ESPACAMENTO_PULVERIZACAO_M, linhas_pulv),
    )
    totais = {}
    erros_classe = {
        "Plantio": (tentadas_p, candidatas_p),
        "Pulverização": (tentadas_s, candidatas_s),
    }
    for nome_ogr, classe, passo_classe, linhas in especificacoes:
        camada_ogr = _camada_ogr_limpa(ds_vec, nome_ogr, srs)
        if camada_ogr is None:
            ds_vec = None
            return None, ["não foi possível criar a camada {} no GeoPackage".format(classe)]
        n, total = _gravar_linhas_ogr(
            camada_ogr, classe, passo_classe, bordadura, angulo_graus, linhas
        )
        camada_ogr = None
        totais[classe] = (n, total)
        if n == 0:
            tentadas, candidatas = erros_classe[classe]
            avisos.append(
                "{}: nenhuma linha gerada — diagnóstico: linhas varridas {}, "
                "recortes válidos na área útil {}, geradas 0; espaçamento "
                "{:.2f} m; bordadura {:.1f} m (área útil {:.2f} ha).".format(
                    classe, tentadas, candidatas, passo_classe,
                    bordadura, poligono_m.area() / 10000.0,
                )
            )
            continue
    ds_vec = None  # fecha o arquivo ANTES de registrar as camadas no QGIS

    resultado = {"gpkg": caminho_gpkg, "plantio": None, "pulverizacao": None, "avisos": avisos}
    nomes_qgis = {
        "Plantio": "Linhas de plantio ({:.2f} m)".format(passo),
        "Pulverização": "Linhas de pulverização ({:.2f} m)".format(ESPACAMENTO_PULVERIZACAO_M),
    }
    chaves = {"Plantio": "plantio", "Pulverização": "pulverizacao"}
    for classe, (n, total) in totais.items():
        if n == 0:
            continue  # o aviso com diagnóstico numérico já foi registrado acima
        nome_camada = nomes_qgis[classe]
        camada = QgsVectorLayer(
            "{}|layername={}".format(caminho_gpkg, nome_ogr_da(chaves[classe])), nome_camada
        )
        if not camada.isValid():
            avisos.append(
                "{}: camada gravada, mas inválida no QGIS — reabra o GeoPackage "
                "{} manualmente.".format(classe, os.path.basename(caminho_gpkg))
            )
            continue
        try:
            cor = COR_PLANTIO if classe == "Plantio" else COR_PULVERIZACAO
            simbolo = QgsLineSymbol.createSimple(
                {"color": cor, "width": "0.26", "width_unit": "MM"}
            )
            camada.setRenderer(QgsSingleSymbolRenderer(simbolo))
            camada.triggerRepaint()
        except Exception:
            pass  # estilo é melhor-esforço
        resultado[chaves[classe]] = {
            "camada": camada,
            "n": n,
            "comprimento_m": total,
        }
    return resultado, avisos


def nome_ogr_da(chave):
    """Nome da tabela OGR de cada classe ('plantio'/'pulverizacao')."""
    return "linhas_plantio" if chave == "plantio" else "linhas_pulverizacao"

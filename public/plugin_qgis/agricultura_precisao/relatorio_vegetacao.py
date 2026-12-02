# -*- coding: utf-8 -*-
"""
Relatório de Vegetação e relatório comparativo (série temporal) do Plugin
Agricultura de Precisão — v1.4.0.

Reutiliza a mesma gramática visual dos relatórios de terreno
(relatorio_mapa.py): página A4 paisagem, cabeçalho verde-campo, mapa
emoldurado com norte e barra de escala, coluna lateral com o carimbo
"Dados da análise", resumo e legenda da rampa, rodapé com créditos.

Novidades v1.3.0 (o relatório agora mostra os detalhes do índice):
- TABELA DE ESTATÍSTICAS por índice: mínimo, máximo, média, desvio-padrão
  e mediana (calculadas por estatisticas_vegetacao.py e repassadas pelo
  vegetacao_dialog.py) — além da tabela de médias dos 4 índices.
- LEGENDA COM ÁREA: cada faixa de vigor mostra, no padrão dos relatórios
  de terreno, "{:.1f}% da área ({:.2f} ha)".
- RESUMO CIENTE DA CULTURA: com cultura/estágio informados no diálogo,
  ExG/TGI negativos no início do ciclo são explicados como solo exposto
  entre as linhas de plantio (padrão esperado), e não como estresse.

Páginas geradas:
1. "Mapa de Saúde da Vegetação — <índice>": mapa de calor do raster do
   índice (gerado por mapa_calor.py) com legenda de faixas de vigor,
   tabela de estatísticas e tabela de médias dos índices.
2. Comparativo entre dois voos: dois mapas lado a lado (mesma talha,
   datas escolhidas do histórico) + tabela com os 4 índices nas duas
   datas e a variação (seta ↑/↓, verde = melhora / vermelho = piora).

Exporta PNG/JPG via exportToImage e PDF via exportToPdf do
QgsLayoutExporter.
"""

import os
from datetime import datetime

from qgis.core import QgsRectangle

from .relatorio_mapa import (
    COR_HEADER,
    COR_SUAVE,
    CREDITOS_VEGETACAO,
    LARGURA_PAGINA,
    _adicionar_cabecalho,
    _adicionar_escala,
    _adicionar_norte,
    _adicionar_rodape,
    _adicionar_carimbo,
    _adicionar_titulo_legenda,
    _criar_mapa,
    _exportar_imagem,
    _exportar_pdf,
    _nova_pagina_a4_paisagem,
    _posicionar,
    _rotulo,
)
from .camadas_vivas import camada_viva
from .relatorio_tabela import _linha_tabela, _linha_tabela_n, _montar_tabela
from .mapa_calor import recriar_mapa_de_array

ROTULOS_INDICES = {
    "vari": "VARI",
    "exg": "ExG",
    "gli": "GLI",
    "tgi": "TGI",
}

# CRS padrão dos relatórios (SIRGAS 2000 / UTM zona 22S) — v1.4.0 apresenta
# este CRS em TODOS os relatórios quando o voo não traz um CRS explícito.
CRS_PADRAO = "EPSG:31982"

# Faixas da legenda (mesmas cores da rampa do mapa de calor, mapa_calor.py:
# vermelho → amarelo → verde = baixo → alto vigor)
FAIXAS_VIGOR = [
    (-1.0, -0.30, "Vigor muito baixo", "#d7191c"),
    (-0.30, -0.05, "Vigor baixo", "#fdae61"),
    (-0.05, 0.15, "Vigor moderado", "#d9d159"),
    (0.15, 0.30, "Vigor bom", "#a6d96a"),
    (0.30, 1.01, "Vigor ótimo", "#1a9641"),
]


def _texto_faixa_valor(lo, hi):
    if lo == -1.0:
        return "menor que {:.2f}".format(hi)
    if hi > 1.0:
        return "{:.2f} ou mais".format(lo)
    return "{:.2f} a {:.2f}".format(lo, hi)


def _entradas_legenda_indice(faixas_vigor=None, nodata_percentual=None):
    """Amostras de cor da legenda, com área por faixa quando disponível.

    faixas_vigor: saída de estatisticas_vegetacao.area_por_faixa_vigor()
    (lista de dicts com "nome", "percentual", "area_ha"). Com ela, cada
    faixa mostra "{:.1f}% da área ({:.2f} ha)" — mesmo padrão da legenda
    dos relatórios de declividade. Sem ela, mostra a faixa de valores.
    """
    por_nome = {}
    for f in faixas_vigor or []:
        try:
            por_nome[str(f.get("nome", ""))] = f
        except AttributeError:
            continue

    entradas = []
    for lo, hi, rotulo, cor in FAIXAS_VIGOR:
        dados = por_nome.get(rotulo)
        if dados is not None:
            pct = dados.get("percentual")
            area_ha = dados.get("area_ha")
            if pct is not None:
                if area_ha is not None:
                    detalhe = "{:.1f}% da área ({:.2f} ha)".format(pct, area_ha)
                else:
                    detalhe = "{:.1f}% da área".format(pct)
            else:
                detalhe = _texto_faixa_valor(lo, hi)
        else:
            detalhe = _texto_faixa_valor(lo, hi)
        entradas.append((rotulo, cor, detalhe))

    # Item "Sem dados (x%)" (v1.4.0): os pixels NoData (borda erodida / NaN,
    # já marcados pelo _gravar_tiff de mapa_calor.py) ficam fora das faixas
    # de vigor e aparecem em cinza na legenda com o percentual da área.
    if nodata_percentual is not None:
        try:
            pct_nodata = float(nodata_percentual)
        except (TypeError, ValueError):
            pct_nodata = None
        if pct_nodata is not None:
            entradas.append((
                "Sem dados ({:.1f}%)".format(pct_nodata),
                "#d9d9d9",
                "borda/NoData — fora da análise",
            ))
    return entradas


def _entradas_com_percentual(layout, entradas, x, y, w):
    """Desenha as entradas da legenda (mesmo estilo de relatorio_mapa)."""
    from .relatorio_mapa import _caixa

    yy = y
    for rotulo, cor, detalhe in entradas:
        _caixa(layout, cor, x, yy + 0.5, 5, 4)
        texto = "{} — {}".format(rotulo, detalhe) if detalhe else rotulo
        rot_entrada = _rotulo(layout, texto, 7.5, "#333333")
        _posicionar(rot_entrada, x + 6.5, yy, w - 6.5, 5)
        yy += 6
    return yy


def _interpretacao(indice, valor):
    """Frase de leitura da média do índice (sem contexto de cultura)."""
    rotulo = ROTULOS_INDICES.get(indice, indice.upper())
    if valor >= 0.30:
        leitura = "predomínio de vigor ótimo — vegetação fotossinteticamente ativa em quase toda a área."
    elif valor >= 0.15:
        leitura = "vigor bom na maior parte da área, com pontos a monitorar."
    elif valor >= -0.05:
        leitura = "vigor moderado — áreas com estresse leve a moderado; observe o mapa."
    elif valor >= -0.30:
        leitura = "vigor baixo predominante — recomenda-se vistoria de campo nas áreas vermelhas."
    else:
        leitura = "vigor muito baixo — grande parte da área com estresse; priorize a vistoria imediata."
    return "{}".format(leitura)


def _resumo_ciente_cultura(indice, valor, cultura=None, estagio=None):
    """Resumo interpretativo ciente da cultura e do estágio (v1.3.0).

    Num talhão de "Soja" em estágio inicial, ExG/TGI negativos são
    explicados como solo exposto entre as linhas de plantio (padrão
    esperado no fechamento do dossel), e não como alerta de estresse.
    Sem cultura definida, cai no texto genérico atual (_interpretacao).
    """
    rotulo = ROTULOS_INDICES.get(indice, indice.upper())
    if valor is None:
        return (
            "Média do {} indisponível: calcule os índices antes de gerar o "
            "relatório de vegetação.".format(rotulo)
        )

    base = "Média do {}: {:.4f} (escala -1 a 1).".format(rotulo, valor)
    if not cultura:
        return "{} {}".format(base, _interpretacao(indice, valor))

    estagio_txt = (estagio or "não informado").strip()
    cabeca = "Cultura: {} · estágio {}. {}".format(cultura, estagio_txt, base)

    negativo = valor < -0.05
    fase_inicial = "inicial" in estagio_txt.lower()

    if indice in ("exg", "tgi") and negativo and fase_inicial:
        return (
            cabeca + " Média negativa esperada nesta fase: com o dossel ainda em "
            "fechamento, o solo exposto entre as linhas de plantio puxa o índice "
            "para baixo — padrão típico do início do ciclo, e NÃO alerta de "
            "estresse. Acompanhe os próximos voos: o índice deve subir com o "
            "crescimento da cultura."
        )
    if indice in ("exg", "tgi") and negativo:
        return (
            cabeca + " Média negativa indica predomínio de solo exposto ou "
            "vegetação esparsa; no estágio {} verifique se é falha de plantio, "
            "desfolha ou estresse hídrico.".format(estagio_txt.lower())
        )
    return "{} {}".format(cabeca, _interpretacao(indice, valor))


def _aviso_cultura_divergente(cultura, cultura_cadastrada):
    """Aviso quando a cultura escolhida diverge da cadastrada do talhão."""
    if not cultura or not cultura_cadastrada:
        return None
    if str(cultura).strip().lower() == str(cultura_cadastrada).strip().lower():
        return None
    return (
        "ATENÇÃO: a cultura selecionada ({}) diverge da cultura cadastrada "
        "para este talhão ({}). Confirme o cadastro do talhão antes de "
        "interpretar os índices.".format(cultura, cultura_cadastrada)
    )


def _adicionar_aviso_cultura(layout, texto, x, y, w):
    """Caixa amarela de aviso de divergência de cultura no PDF (v1.4.0)."""
    from .relatorio_mapa import _caixa

    _caixa(layout, "#fdae61", x, y, w, 12, cor_borda="#b36b00")
    rot_aviso = _rotulo(layout, texto, 7.5, "#4a2b00")
    _posicionar(rot_aviso, x + 2, y + 3, w - 4, 8)
    return y + 14


# ---------------------------------------------------------------------------
# Caixa de diagnóstico (v1.4.0) — destaque colorido conforme o pior quadro
# ---------------------------------------------------------------------------
COR_DIAG_CRITICO = "#d7191c"   # vermelho — ação imediata
COR_DIAG_ATENCAO = "#fdae61"   # amarelo — atenção
COR_DIAG_BOM = "#1a9641"       # verde — saudável

DIAGNOSTICO_NIVEIS = {
    "critico": (
        "AÇÃO IMEDIATA",
        COR_DIAG_CRITICO,
        "#ffffff",
        "Vigor CRÍTICO no índice {rotulo}: grande parte da área com estresse "
        "severo. Vistorie as zonas vermelhas do mapa — verifique irrigação, "
        "nutrientes, pragas ou doenças.",
    ),
    "atencao": (
        "ATENÇÃO",
        COR_DIAG_ATENCAO,
        "#4a2b00",
        "Vigor abaixo do esperado no índice {rotulo}: áreas em declínio. "
        "Monitore as zonas amarelas/vermelhas e repita o voo em 7 a 10 dias "
        "para confirmar a tendência.",
    ),
    "bom": (
        "SAUDÁVEL",
        COR_DIAG_BOM,
        "#ffffff",
        "Vigor BOM no índice {rotulo}: vegetação fotossinteticamente ativa. "
        "Mantenha o monitoramento nas próximas datas de voo.",
    ),
}


def _nivel_diagnostico(media):
    """Nível de diagnóstico pela média do índice (None quando sem média)."""
    if not isinstance(media, (int, float)) or isinstance(media, bool):
        return None
    if media < -0.30:
        return "critico"
    if media < 0.15:
        return "atencao"
    return "bom"


def _adicionar_caixa_diagnostico(layout, indice, media, x, y, w):
    """Caixa de diagnóstico em destaque (v1.4.0) na coluna direita.

    Cor de fundo conforme o pior quadro do índice: vermelho (crítico),
    amarelo (atenção) ou verde (bom), com recomendação curta por índice.
    O estilo da forma é aplicado por _caixa de relatorio_mapa (que usa
    qt_compat.aplicar_estilo_forma — nunca setFillColor direto).

    Retorna o y final da caixa.
    """
    nivel = _nivel_diagnostico(media)
    if nivel is None:
        return y
    rotulo = ROTULOS_INDICES.get(indice, str(indice).upper())
    titulo, cor_fundo, cor_texto, recomendacao = DIAGNOSTICO_NIVEIS[nivel]

    from .relatorio_mapa import _caixa

    altura = 22
    _caixa(layout, cor_fundo, x, y, w, altura)
    rot_titulo = _rotulo(
        layout,
        "DIAGNÓSTICO — {}: {}".format(rotulo, titulo),
        8.5, cor_texto, negrito=True,
    )
    _posicionar(rot_titulo, x + 2.5, y + 2, w - 5, 5)
    rot_recom = _rotulo(layout, recomendacao.format(rotulo=rotulo), 7.5, cor_texto)
    _posicionar(rot_recom, x + 2.5, y + 8, w - 5, 13)
    return y + altura


def _linha_5(layout, x, y, w, celulas, negrito=False):
    """Linha de tabela com 5 células (estatísticas: mín/máx/média/desvio/mediana)."""
    larguras = (w * 0.20, w * 0.20, w * 0.20, w * 0.20, w * 0.20)
    xs = (
        x,
        x + larguras[0],
        x + larguras[0] + larguras[1],
        x + larguras[0] + larguras[1] + larguras[2],
        x + larguras[0] + larguras[1] + larguras[2] + larguras[3],
    )
    for i, texto in enumerate(celulas):
        rot = _rotulo(layout, str(texto), 7.5, "#222222", negrito=negrito)
        _posicionar(rot, xs[i], y, larguras[i], 5)


def _tabela_estatisticas_indice(layout, estatisticas, x, y, w):
    """Tabela com mín/máx/média/desvio-padrão/mediana do índice (v1.3.0).

    estatisticas: dict de estatisticas_vegetacao.estatisticas_indice()
    ({"minimo", "maximo", "media", "desvio", "mediana", "pixels"}).
    """
    _montar_tabela(layout, x, y, w, "Estatísticas do índice (escala -1 a 1)")
    yy = y + 6.5
    _linha_5(
        layout, x, yy, w,
        ("Mín", "Máx", "Média", "Desvio-padrão", "Mediana"),
        negrito=True,
    )
    yy += 5.5

    def _fmt(chave):
        v = estatisticas.get(chave)
        return "{:.4f}".format(v) if isinstance(v, (int, float)) else "—"

    _linha_5(
        layout, x, yy, w,
        (_fmt("minimo"), _fmt("maximo"), _fmt("media"), _fmt("desvio"), _fmt("mediana")),
    )
    return yy + 5.5


def _linhas_carimbo_vegetacao(
    talhao, raster_nome, data_voo, media, agora, crs_authid=None, area_total_ha=None,
    cultura=None, estagio=None, totais_poligonizacao=None,
    saidas_vetoriais=None,
):
    linhas = [
        "Ortomosaico: {}".format(raster_nome or "—"),
        "Talhão: {}".format(talhao or "—"),
        "Cultura: {}".format(
            "{} (estágio {})".format(cultura, estagio) if cultura else "—"
        ),
        "Data do voo: {}".format(data_voo or "—"),
        "CRS: {}".format(crs_authid or "—"),
    ]
    if media is not None:
        linhas.append("Média do índice: {:.4f}".format(media))
    if area_total_ha:
        linhas.append("Área analisada: {:.2f} ha".format(area_total_ha))
    # Totais da poligonização (v1.4.0): hectares de área afetada/não afetada
    if isinstance(totais_poligonizacao, dict) and totais_poligonizacao:
        afetada = totais_poligonizacao.get("afetada_ha")
        nao_afetada = totais_poligonizacao.get("nao_afetada_ha")
        if afetada is not None:
            linhas.append("Área afetada: {:.2f} ha".format(float(afetada)))
        if nao_afetada is not None:
            linhas.append("Área não afetada: {:.2f} ha".format(float(nao_afetada)))
    # Saídas vetoriais (v1.4.0): linhas operacionais e plantas daninhas
    linhas.extend(_linhas_saidas_vetoriais(saidas_vetoriais))
    linhas.append("Gerado em: {}".format(agora))
    return linhas


def _linhas_saidas_vetoriais(saidas_vetoriais):
    """Linhas do carimbo com os totais das saídas vetoriais (v1.4.0).

    Ex.: "linhas: 48, espaçamento 0,50 m; daninhas: 1,25 ha". Cada bloco
    só aparece quando tem dados (dict não vazio), mantendo compatibilidade
    com a v1.3.1 (saidas_vetoriais=None não acrescenta nada).
    """
    if not isinstance(saidas_vetoriais, dict) or not saidas_vetoriais:
        return []

    partes = []
    saida_linhas = saidas_vetoriais.get("linhas")
    if isinstance(saida_linhas, dict) and saida_linhas:
        qtd = saida_linhas.get("quantidade")
        passo = saida_linhas.get("espacamento_m")
        detalhe_linhas = []
        if qtd is not None:
            detalhe_linhas.append("{} linhas".format(int(qtd)))
        if passo is not None:
            detalhe_linhas.append("espaçamento {:.2f} m".format(float(passo)))
        if detalhe_linhas:
            partes.append(", ".join(detalhe_linhas))

    saida_daninhas = saidas_vetoriais.get("daninhas")
    if isinstance(saida_daninhas, dict) and saida_daninhas:
        area = saida_daninhas.get("area_ha")
        if area is not None:
            partes.append("daninhas: {:.2f} ha".format(float(area)))

    saida_poly = saidas_vetoriais.get("poligonizacao")
    if isinstance(saida_poly, dict) and saida_poly:
        afetada_ha = saida_poly.get("afetada_ha")
        nao_afetada_ha = saida_poly.get("nao_afetada_ha")
        detalhe_poly = []
        if afetada_ha is not None:
            detalhe_poly.append("afetada {:.2f} ha".format(float(afetada_ha)))
        if nao_afetada_ha is not None:
            detalhe_poly.append("não afetada {:.2f} ha".format(float(nao_afetada_ha)))
        n_poly = saida_poly.get("n_poligonos")
        if n_poly:
            detalhe_poly.append("{} polígono(s)".format(int(n_poly)))
        if detalhe_poly:
            partes.append("poligonização: {}".format("; ".join(detalhe_poly)))

    if not partes:
        return []
    return ["Saídas vetoriais: {}".format("; ".join(partes))]


def _crs_da_camada(camada, crs_authid=None):
    """CRS da camada (fallback: parâmetro explícito; senão '—')."""
    if crs_authid:
        return crs_authid
    try:
        crs = camada.crs()
        if crs is not None and crs.isValid():
            return crs.authid() or CRS_PADRAO
    except Exception:
        pass
    return CRS_PADRAO


def _extensao_valida(extent, camada):
    """Devolve a extensão em tupla, com fallback para a da própria camada.

    O acesso à camada é protegido: se o QGIS já destruiu o objeto C++
    ("wrapped C/C++ object has been deleted"), a extensão passada pelo
    cache da sessão é usada — nunca se toca na camada morta.
    """
    try:
        if extent is not None and len(extent) == 4:
            xmin, ymin, xmax, ymax = (float(v) for v in extent)
            if xmax > xmin and ymax > ymin:
                return (xmin, ymin, xmax, ymax)
    except (TypeError, ValueError):
        pass
    try:
        ext = camada.extent()
        return (ext.xMinimum(), ext.yMinimum(), ext.xMaximum(), ext.yMaximum())
    except Exception:
        raise ValueError(
            "Extensão geográfica do voo indisponível no cache da sessão — "
            "gere o mapa de calor novamente para exportar o relatório."
        )


def _mapas_ou_erro(camada1, camada2, voos, pasta_saida, indice="vari"):
    """Valida as duas camadas do comparativo; regenera quando possível.

    Camada viva → passa direto. Camada destruída pelo QGIS (fechada,
    removida, projeto recarregado) → tenta regravar o GeoTIFF a partir do
    array de índices guardado no cache da sessão do voo. Sem dados
    guardados → aviso amigável em português (nunca o erro do Qt).
    """
    resultado = []
    chave = _indice_comparativo(indice)
    for posicao, camada, voo in (
        ("do voo 1", camada1, voos[0]),
        ("do voo 2", camada2, voos[1]),
    ):
        voo = voo or {}
        if camada_viva(camada):
            resultado.append(camada)
            continue
        array = (voo.get("arrays") or {}).get(chave)
        if array is not None:
            nova, _erro = recriar_mapa_de_array(
                chave,
                array,
                voo.get("extent"),
                pasta_saida,
                authid=voo.get("authid"),
            )
            if nova is not None:
                resultado.append(nova)
                continue
        raise ValueError(
            "O mapa de calor {} não está mais disponível (a camada foi fechada "
            "ou removida do projeto) e não há dados guardados suficientes para "
            "regenerá-lo — gere o mapa de calor do índice {} nesse voo "
            "novamente para comparar.".format(
                posicao, ROTULOS_INDICES.get(chave, chave.upper())
            )
        )
    return resultado[0], resultado[1]


def _tabela_medias(layout, medias, x, y, w):
    """Tabela com a média dos 4 índices (cabeçalho + linha de valores).

    medias: dict {"vari": float|None, "exg": ..., "gli": ..., "tgi": ...}.
    """
    chaves = list(ROTULOS_INDICES.keys())
    _montar_tabela(layout, x, y, w, "Médias dos índices nesta sessão (escala -1 a 1)")
    yy = y + 6.5
    _linha_tabela(
        layout, x, yy, w,
        tuple(ROTULOS_INDICES[ch] for ch in chaves),
        negrito=True,
    )
    yy += 5.5
    _linha_tabela(
        layout, x, yy, w,
        tuple(
            "{:.4f}".format(medias[ch]) if medias.get(ch) is not None else "—"
            for ch in chaves
        ),
    )
    return yy + 5.5


def gerar_relatorio_vegetacao(
    camada_mapa,
    extent,
    indice,
    media_indice,
    talhao,
    raster_nome,
    data_voo,
    pasta_saida,
    prefixo="relatorio_vegetacao",
    formato="png",
    medias_indices=None,
    crs_authid=None,
    estatisticas=None,
    faixas_vigor=None,
    area_total_ha=None,
    camada_zona=None,
    cultura=None,
    estagio_cultural=None,
    cultura_cadastrada=None,
    nodata_percentual=None,
    totais_poligonizacao=None,
    saidas_vetoriais=None,
    **kwargs,
):
    """Gera o relatório "Mapa de Saúde da Vegetação — <índice>".

    camada_mapa:   QgsRasterLayer do mapa de calor do índice (mapa_calor.py).
    extent:        (xmin, ymin, xmax, ymax) da extensão do ortomosaico
                   (opcional — cai para a extensão da camada do mapa).
    indice:        chave do índice ("vari", "exg", "gli" ou "tgi").
    media_indice:  média normalizada (-1..1) do índice escolhido (ou None).
    medias_indices: dict com as médias dos 4 índices (opcional — alimenta
                   a tabela do relatório).
    crs_authid:    CRS do ortomosaico de origem (ex.: "EPSG:31982"); sem ele
                   usa o CRS da própria camada do mapa.
    estatisticas:  dict de estatisticas_vegetacao.estatisticas_indice()
                   (mín/máx/média/desvio/mediana — alimenta a tabela v1.3.0).
    faixas_vigor:  lista de estatisticas_vegetacao.area_por_faixa_vigor()
                   (percentual + hectares por faixa — alimenta a legenda).
    area_total_ha: área total analisada em hectares (carimbo).
    camada_zona:   QgsVectorLayer da zona crítica (mapa_calor.py — v1.3.1);
                   desenhada semitransparente por cima do mapa de calor.
    cultura:       cultura cadastrada da talha / escolhida no diálogo
                   (ex.: "Soja") — deixa o resumo ciente do estágio.
    estagio_cultural: estágio da lavoura ("Inicial", "Pleno", ...).
    cultura_cadastrada: cultura registrada no cadastro do talhão (v1.4.0);
                   quando diverge de "cultura", o PDF mostra caixa de aviso.
    nodata_percentual: percentual de pixels NoData (estatisticas_vegetacao.py,
                   percentual_nodata()) — inclui "Sem dados (x%)" na legenda.
    totais_poligonizacao: dict de poligonizacao.py
                  ({"afetada_ha", "nao_afetada_ha"} — totais em ha no carimbo).
    saidas_vetoriais: dict agregador do vegetacao_dialog.py (v1.4.0) com os
                  blocos "poligonizacao", "linhas" e "daninhas" — acrescenta
                  a linha "Saídas vetoriais: ..." no carimbo (None = nada).
    **kwargs:      aceita parâmetros extras (futuras versões) sem TypeError;
                  por enquanto ignorados silenciosamente.
    formato:       "png", "jpg" ou "pdf".
    """
    if camada_mapa is None:
        raise ValueError("Nenhum mapa de calor disponível para compor o relatório")
    # Guarda anti "wrapped C/C++ object has been deleted": teste ANTES de
    # qualquer acesso à camada (isValid/extent) — se o QGIS destruiu o
    # objeto C++, o erro sai amigável aqui, nunca como RuntimeError do Qt.
    if not camada_viva(camada_mapa):
        raise ValueError(
            "O raster do mapa de calor não está mais disponível (a camada foi "
            "fechada ou removida do projeto) — gere o mapa de calor novamente "
            "antes de exportar o relatório."
        )
    try:
        if not camada_mapa.isValid():
            raise ValueError(
                "O raster do mapa de calor está inválido no QGIS — gere o mapa "
                "de calor novamente antes de exportar o relatório."
            )
    except AttributeError:
        pass
    if not os.path.isdir(pasta_saida):
        os.makedirs(pasta_saida, exist_ok=True)

    formato = (formato or "png").lower()
    if formato in ("jpg", "jpeg"):
        formato = "jpg"

    rotulo = ROTULOS_INDICES.get(indice, str(indice).upper())
    titulo = "Mapa de Saúde da Vegetação — {}".format(rotulo)
    subtitulo = "Talhão: {}".format(talhao) if talhao else "Mapa de calor do índice"
    agora = datetime.now().strftime("%d/%m/%Y %H:%M")

    layout = _nova_pagina_a4_paisagem("Relatório de vegetação — " + rotulo)
    _adicionar_cabecalho(layout, titulo, subtitulo)

    # Layout v1.3.0 (nada se sobrepõe na página A4 paisagem):
    # - mapa 24..152 no lado esquerdo (x=10, w=190), barra de escala 155..167;
    # - tabela de ESTATÍSTICAS do índice abaixo da escala (170..187);
    # - tabela de MÉDIAS dos 4 índices à direita (abaixo da legenda);
    # - coluna direita (x=206): carimbo → resumo → legenda → estatísticas;
    # - rodapé em 200..210 (faixa própria, sem contato com os blocos).
    x_mapa, y_mapa, w_mapa, h_mapa = 10, 24, 190, 128
    extent_final = _extensao_valida(extent, camada_mapa)
    # Zona crítica semitransparente por cima do mapa (v1.3.1), quando gerada
    camadas_mapa = [camada_mapa]
    if camada_zona is not None and camada_viva(camada_zona):
        camadas_mapa.append(camada_zona)
    mapa = _criar_mapa(layout, camadas_mapa, extent_final, x_mapa, y_mapa, w_mapa, h_mapa)
    _adicionar_norte(layout, x_mapa + w_mapa - 18, y_mapa + 4)
    _adicionar_escala(layout, mapa, x_mapa + 4, y_mapa + h_mapa + 3, w=70, h=12)

    # Tabela de estatísticas do índice (mín/máx/média/desvio/mediana) abaixo
    # da barra de escala (que termina em y=167; rodapé começa em 200)
    if isinstance(estatisticas, dict) and estatisticas:
        _tabela_estatisticas_indice(layout, estatisticas, 10, y_mapa + h_mapa + 18, w_mapa)
    else:
        # Sem estatísticas calculadas, mantém a tabela de médias no lugar
        medias = medias_indices if isinstance(medias_indices, dict) else {}
        if media_indice is not None:
            medias = dict(medias)
            medias.setdefault(indice, media_indice)
        if medias:
            _tabela_medias(layout, medias, 10, y_mapa + h_mapa + 18, w_mapa)

    x_col = 206
    w_col = LARGURA_PAGINA - x_col - 10

    # CRS padronizado (v1.4.0): o valor explícito vence; sem ele, apresenta
    # o CRS padrão EPSG:31982 em todos os relatórios.
    crs_final = crs_authid or _crs_da_camada(camada_mapa)
    if crs_final in (None, "", "—"):
        crs_final = CRS_PADRAO
    linhas = _linhas_carimbo_vegetacao(
        talhao, raster_nome, data_voo, media_indice, agora,
        crs_authid=crs_final,
        area_total_ha=area_total_ha,
        cultura=cultura, estagio=estagio_cultural,
        totais_poligonizacao=totais_poligonizacao,
        saidas_vetoriais=saidas_vetoriais,
    )
    _adicionar_carimbo(layout, linhas, x_col, 24, w_col)
    yy = 24 + 7 + 6 * len(linhas)

    # Aviso de divergência de cultura (v1.4.0), logo abaixo do carimbo
    aviso_cultura = _aviso_cultura_divergente(cultura, cultura_cadastrada)
    if aviso_cultura:
        yy = _adicionar_aviso_cultura(layout, aviso_cultura, x_col, yy + 2, w_col)

    rot_resumo = _rotulo(layout, "Resumo", 9.5, COR_HEADER, negrito=True)
    _posicionar(rot_resumo, x_col, yy + 2, w_col, 6)
    rot_texto = _rotulo(
        layout,
        _resumo_ciente_cultura(indice, media_indice, cultura, estagio_cultural),
        8, "#333333",
    )
    _posicionar(rot_texto, x_col, yy + 9, w_col, 26)
    yy = yy + 9 + 26

    _adicionar_titulo_legenda(
        layout, "Legenda — Vigor da vegetação ({})".format(rotulo), x_col, yy + 2, w_col
    )
    fim_legenda = _entradas_com_percentual(
        layout,
        _entradas_legenda_indice(faixas_vigor, nodata_percentual=nodata_percentual),
        x_col, yy + 9, w_col,
    )

    # Tabela de médias dos 4 índices na coluna direita (abaixo da legenda —
    # a esquerda fica com as estatísticas detalhadas do índice escolhido)
    medias = medias_indices if isinstance(medias_indices, dict) else {}
    if media_indice is not None:
        medias = dict(medias)
        medias.setdefault(indice, media_indice)
    if medias and isinstance(estatisticas, dict) and estatisticas:
        fim_bloco = _tabela_medias(layout, medias, x_col, fim_legenda + 4, w_col)
    else:
        fim_bloco = fim_legenda

    # Caixa de diagnóstico colorida (v1.4.0) — destaque conforme o pior quadro
    _adicionar_caixa_diagnostico(layout, indice, media_indice, x_col, fim_bloco + 4, w_col)

    _adicionar_rodape(
        layout,
        "Mapa de calor dos índices visíveis RGB (VARI, ExG, GLI, TGI) — escala -1 a 1",
        creditos=CREDITOS_VEGETACAO,
    )

    return _exportar(layout, pasta_saida, "{}_{}".format(prefixo, indice), formato)


# ---------------------------------------------------------------------------
# Relatório comparativo (série temporal)
# ---------------------------------------------------------------------------
def _tabela_comparativo(voos, chaves):
    """Linhas da tabela comparativa: índice | voo 1 | voo 2 | variação."""
    dados = []
    for chave in chaves:
        rotulo = ROTULOS_INDICES.get(chave, chave.upper())
        v1 = float(voos[0].get(chave, 0.0) or 0.0)
        v2 = float(voos[1].get(chave, 0.0) or 0.0)
        delta = v2 - v1
        dados.append((rotulo, v1, v2, delta))
    return dados


def _voo_tem_camada(voo):
    """True quando o voo do cache da sessão tem camada de mapa de calor viva."""
    try:
        mapa = (voo or {}).get("mapa") or {}
        for camada in mapa.values():
            if camada_viva(camada):
                return True
    except Exception:
        pass
    return False


def gerar_relatorio_comparativo(
    camadas_voos,
    extent,
    voos,
    pasta_saida,
    prefixo="relatorio_comparativo",
    formato="png",
    crs_authid=None,
    indice="vari",
    voos_sessao=None,
    **kwargs,
):
    """Gera o relatório comparativo (série temporal) — 2 voos ou N voos.

    camadas_voos:    camadas dos mapas de calor de um MESMO índice, uma por
                     voo, na MESMA ordem de "voos" (mapa_calor.py — cada
                     arquivo gravado por execução). Com 3+ voos marcados o
                     comparativo N voos é acionado; com 2, o clássico.
    voos:            lista com os registros do histórico, mais antigo
                     primeiro (2 voos = comparativo clássico; 3+ voos =
                     comparativo com tabela de N voos — v1.4.0).
    voos_sessao:     série histórica do talhão (todos os voos da sessão,
                     mesmo os não marcados) — alimenta o bloco de tendência
                     do comparativo de N voos (None ignora).
    formato:         "png", "jpg" ou "pdf".
    indice:          índice dos mapas (o escolhido na aba Índices); usado
                     também para regenerar mapas de camadas mortas.
    **kwargs:        aceita parâmetros extras (futuras versões) sem
                     TypeError; por enquanto ignorados silenciosamente.
    """
    if len(voos) < 2:
        raise ValueError("Comparativo exige dois voos no histórico")

    # Comparativo de N voos (v1.4.0): quando o diálogo repassa as camadas de
    # TODOS os voos marcados (3+), cada voo ganha um mapa próprio e a tabela
    # traz todos os voos (um por coluna, _linha_tabela_n).
    if camadas_voos is not None and len(camadas_voos) >= 3 and len(camadas_voos) == len(voos):
        return _gerar_comparativo_n_voos(
            camadas_voos, voos, extent, pasta_saida,
            prefixo=prefixo, formato=formato, crs_authid=crs_authid,
            indice=indice, voos_sessao=voos_sessao,
        )

    # Se as camadas vieram do cache e algum voo tem camada viva, caímos no
    # modo de N voos: assim 3+ voos marcados nunca caem no modo de 2 voos
    # (que só desenha 2 mapas) mesmo quando o diálogo passa camada_1/2.
    if camadas_voos is None and voos_sessao:
        vivos = [v for v in voos_sessao if _voo_tem_camada(v)]
        if len(vivos) >= 3:
            return _gerar_comparativo_n_voos(
                None, [v["registro"] for v in vivos], extent, pasta_saida,
                prefixo=prefixo, formato=formato, crs_authid=crs_authid,
                indice=indice, voos_sessao=voos_sessao,
            )

    # Modo clássico de 2 voos: camadas_voos é a lista [camada_1, camada_2]
    # (ou None → 2 voos do histórico); compatível com a v1.3.1.
    if camadas_voos is not None and len(camadas_voos) >= 2:
        camada_mapa_1, camada_mapa_2 = camadas_voos[0], camadas_voos[1]
    else:
        camada_mapa_1 = camada_mapa_2 = None

    if camada_mapa_1 is None or camada_mapa_2 is None:
        raise ValueError(
            "Mapas de calor ausentes para um dos voos — gere o mapa de calor "
            "em cada voo antes de comparar."
        )
    # Guarda anti "wrapped C/C++ object has been deleted": se alguma camada
    # do cache já foi destruída pelo QGIS, tenta REGENERAR o mapa a partir
    # dos arrays guardados no cache da sessão (dados do voo) — e só avisa
    # em português quando nem assim há mapa, nunca deixando escapar o erro
    # do Qt.
    camada_mapa_1, camada_mapa_2 = _mapas_ou_erro(
        camada_mapa_1, camada_mapa_2, voos, pasta_saida, indice
    )
    if not os.path.isdir(pasta_saida):
        os.makedirs(pasta_saida, exist_ok=True)

    formato = (formato or "png").lower()
    if formato in ("jpg", "jpeg"):
        formato = "jpg"

    indice = _indice_comparativo(indice)
    rotulo = ROTULOS_INDICES.get(indice, "VARI")
    titulo = "Comparativo de Vigor — {} entre Voos".format(rotulo)
    subtitulo = "Talhão: {}".format(voos[0].get("talha", "Talhão sem nome"))
    agora = datetime.now().strftime("%d/%m/%Y %H:%M")

    layout = _nova_pagina_a4_paisagem("Relatório comparativo — " + rotulo)
    _adicionar_cabecalho(layout, titulo, subtitulo)

    # Dois mapas lado a lado (norte + escala por mapa)
    y_mapa, h_mapa = 24, 118
    # Mesma extensão COMPLETA para os dois quadros (união feita dentro de
    # _criar_mapa com os extents reais de cada camada + margem de 5%) —
    # os dois voos do mesmo talhão ficam alinhados lado a lado. O acesso
    # à camada é protegido: cache morto usa a extensão guardada.
    extent_final = _extensao_valida(extent, camada_mapa_1)
    mapa1 = _criar_mapa(layout, [camada_mapa_1], extent_final, 10, y_mapa, 138, h_mapa)
    _adicionar_norte(layout, 10 + 138 - 16, y_mapa + 3, lado=12)
    _adicionar_escala(layout, mapa1, 12, y_mapa + h_mapa + 3, w=60, h=12)

    mapa2 = _criar_mapa(layout, [camada_mapa_2], extent_final, 154, y_mapa, 138, h_mapa)
    if crs_authid is None:
        crs_authid = _crs_da_camada(camada_mapa_1)
    rot_crs = _rotulo(layout, "CRS: {}".format(crs_authid), 7.5, COR_SUAVE)
    _posicionar(rot_crs, 10, y_mapa + h_mapa + 21, 138, 4)
    _adicionar_norte(layout, 154 + 138 - 16, y_mapa + 3, lado=12)
    _adicionar_escala(layout, mapa2, 156, y_mapa + h_mapa + 3, w=60, h=12)

    # Rótulos de data sob cada mapa
    lbl1 = _rotulo(layout, _data_rotulo(voos[0]), 8, COR_SUAVE)
    _posicionar(lbl1, 10, y_mapa + h_mapa + 16, 138, 5)
    lbl2 = _rotulo(layout, _data_rotulo(voos[1]), 8, COR_SUAVE)
    _posicionar(lbl2, 154, y_mapa + h_mapa + 16, 138, 5)

    # Tabela comparativa dos 4 índices
    _montar_tabela(layout, 10, y_mapa + h_mapa + 24, 282, "Comparação dos índices (escala -1 a 1)")
    dados = _tabela_comparativo(voos, ROTULOS_INDICES.keys())
    yy = y_mapa + h_mapa + 31
    _linha_tabela(layout, 10, yy, 282, ("Índice", _data_rotulo(voos[0]), _data_rotulo(voos[1]), "Variação"), negrito=True)
    yy += 5.5
    for rotulo_idx, v1, v2, delta in dados:
        _linha_tabela(
            layout,
            10,
            yy,
            282,
            (
                rotulo_idx,
                "{:.4f}".format(v1),
                "{:.4f}".format(v2),
                "{:.4f} {}".format(delta, _variacao_rotulo(delta)),
            ),
            cor_delta=delta,
        )
        yy += 5.5

    _adicionar_rodape(
        layout,
        "Série temporal: seta ↑ verde = melhora do vigor · seta ↓ vermelha = piora",
    )

    return _exportar(layout, pasta_saida, prefixo, formato)


# ---------------------------------------------------------------------------
# Comparativo de N voos (v1.4.0) — 3 ou mais voos marcados na sessão
# ---------------------------------------------------------------------------
def _cabecalho_tabela_n(voos):
    """Linha de cabeçalho da tabela de N voos: Índice | data 1 | ... | Var."""
    celulas = ["Índice"]
    for voo in voos:
        celulas.append(_data_rotulo(voo))
    celulas.append("Variação (1º → último)")
    return tuple(celulas)


def _linhas_dados_tabela_n(voos, chaves):
    """Linhas da tabela de N voos: uma por índice, uma coluna por voo.

    A última célula traz a variação (1º → último voo) com seta ↑/↓/→;
    _linha_tabela_n colore essa célula (verde = melhora, vermelho = piora).
    """
    linhas = []
    for chave in chaves:
        rotulo = ROTULOS_INDICES.get(chave, chave.upper())
        valores = []
        for voo in voos:
            try:
                valores.append(float(voo.get(chave, 0.0) or 0.0))
            except (TypeError, ValueError):
                valores.append(0.0)
        delta = valores[-1] - valores[0]
        celulas = [rotulo] + ["{:.4f}".format(v) for v in valores] + [
            "{:.4f} {}".format(delta, _variacao_rotulo(delta))
        ]
        linhas.append((celulas, delta))
    return linhas


def _bloco_explicacao_tecnica(layout, x, y, w, enxuto=False):
    """Bloco "Explicação técnica" (v1.4.0) — o que cada índice mede.

    Texto curto em linguagem simples: o que VARI/ExG/GLI/TGI medem, o que
    significa subir/descer entre voos e as faixas de variação relevantes
    (escala -1 a 1). Com enxuto=True (4+ voos, página cheia) usa um texto
    mais curto para caber. Retorna o y final do bloco.
    """
    from .relatorio_mapa import _caixa

    altura = 42 if enxuto else 48
    _caixa(layout, "#eef4ea", x, y, w, altura, cor_borda="#b8ccae")
    rot_titulo = _rotulo(
        layout, "Explicação técnica — o que os índices medem", 9.5,
        COR_HEADER, negrito=True,
    )
    _posicionar(rot_titulo, x + 2.5, y + 2, w - 5, 6)

    if enxuto:
        explicacao = (
            "• VARI: vigor pela luz visível, corrigindo a atmosfera — subiu = mais folha verde.\n"
            "• ExG: realça o verde — subiu = dossel denso; desceu = menos folha/solo exposto.\n"
            "• GLI: cobertura de folhas verdes — subiu = mais cobertura; desceu = solo aparecendo.\n"
            "• TGI: clorofila foliar — subiu = folhas verdes; desceu = clorofila em queda.\n"
            "• Escala -1 a 1: variação até ±0,05 = estável; 0,05-0,15 = relevante; >0,15 = forte."
        )
    else:
        explicacao = (
            "• VARI — Visual Atmospheric Resistance Index: estima o vigor da planta "
            "com as cores visíveis, corrigindo o efeito da atmosfera. Subiu entre os "
            "voos = mais folha verde ativa; desceu = perda de vigor ou solo exposto.\n"
            "• ExG — Excess of Green: realça o que é verde na imagem. Subiu = dossel "
            "mais denso; desceu = menos folha (colheita, seca, ataque de pragas).\n"
            "• GLI — Green Leaf Index: mede o quanto a área é coberta por folhas "
            "verdes. Subiu = maior cobertura vegetal; desceu = solo aparecendo.\n"
            "• TGI — Triangular Greenness Index: está ligado à clorofila das folhas. "
            "Subiu = folhas mais nutritivas/verdes; desceu = clorofila em queda.\n"
            "• Escala dos valores: -1 a 1. Variação até ±0,05 entre voos = estável "
            "(variação normal de iluminação/altura). De 0,05 a 0,15 = mudança "
            "relevante. Acima de 0,15 = mudança forte — investigue em campo."
        )
    rot_texto = _rotulo(layout, explicacao, 7.5, "#333333")
    _posicionar(rot_texto, x + 2.5, y + 9, w - 5, altura - 11)
    return y + altura + 2

def _bloco_tendencia_historica(layout, voos, chaves, x, y, w):
    """Bloco "Tendência histórica" (v1.4.0) — evolução por índice.

    Para cada índice, compara o último voo com o primeiro da SÉRIE da
    sessão (voos_sessao) e descreve se piorou/melhorou/manteve, com o
    valor numérico da variação. Retorna o y final do bloco.
    """
    from .relatorio_mapa import _caixa

    n = len(voos)
    _caixa(layout, "#eef4ea", x, y, w, 24 + 6 * len(chaves), cor_borda="#b8ccae")
    rot_titulo = _rotulo(
        layout, "Tendência histórica ({} voos na série)".format(n), 9.5,
        COR_HEADER, negrito=True,
    )
    _posicionar(rot_titulo, x + 2.5, y + 2, w - 5, 6)

    yy = y + 9
    for chave in chaves:
        rotulo = ROTULOS_INDICES.get(chave, chave.upper())
        valores = []
        for voo in voos:
            try:
                valores.append(float(voo.get(chave, 0.0) or 0.0))
            except (TypeError, ValueError):
                valores.append(None)
        validos = [v for v in valores if v is not None]
        if len(validos) < 2:
            texto = "  • {} — dados insuficientes para a tendência.".format(rotulo)
        else:
            delta = valores[-1] - valores[0]
            texto = "  • {} — {:.4f} → {:.4f} ({}{:.4f}): {}".format(
                rotulo, valores[0], valores[-1],
                "+" if delta >= 0 else "", delta,
                _texto_tendencia(delta),
            )
        rot = _rotulo(layout, texto, 7.5, "#333333")
        _posicionar(rot, x + 2.5, yy, w - 5, 5)
        yy += 6
    return yy + 2


def _texto_tendencia(delta):
    """Frase curta da tendência por índice (piorou/melhorou/manteve)."""
    if delta > 0.05:
        return "MELHOROU — vigor em alta consistente entre o primeiro e o último voo."
    if delta > 0.005:
        return "melhorou levemente."
    if delta < -0.05:
        return "PIOROU — queda expressiva de vigor; recomenda-se vistoria de campo."
    if delta < -0.005:
        return "piorou levemente — acompanhe o próximo voo."
    return "manteve-se estável (variação dentro da faixa normal)."


def _gerar_comparativo_n_voos(
    camadas_voos,
    voos,
    extent,
    pasta_saida,
    prefixo="relatorio_comparativo",
    formato="pdf",
    crs_authid=None,
    indice="vari",
    voos_sessao=None,
    **kwargs,
):
    """Relatório comparativo de 3+ voos (v1.4.0) — série temporal completa.

    Uma grade de mapas (até 3 colunas por linha) com um quadro por voo +
    tabela com TODOS os voos (_linha_tabela_n de relatorio_tabela.py) +
    bloco "Explicação técnica" (o que cada índice mede) e bloco
    "Tendência histórica" (evolução por índice ao longo da série).
    """
    if not os.path.isdir(pasta_saida):
        os.makedirs(pasta_saida, exist_ok=True)
    formato = (formato or "png").lower()
    if formato in ("jpg", "jpeg"):
        formato = "jpg"

    indice = _indice_comparativo(indice)
    rotulo = ROTULOS_INDICES.get(indice, "VARI")
    serie = voos_sessao if voos_sessao and len(voos_sessao) > len(voos) else voos
    # Extensão da grade: a repassada pelo diálogo; sem ela, a da 1ª camada
    # (protegido — camada morta no cache não derruba o relatório).
    try:
        primeira = camadas_voos[0] if camadas_voos else None
        if primeira is not None:
            extent = _extensao_valida(extent, primeira)
    except (ValueError, TypeError):
        pass
    titulo = "Comparativo de Vigor — {} ({} voos)".format(rotulo, len(voos))
    subtitulo = "Talhão: {}".format(voos[0].get("talha", "Talhão sem nome"))
    agora = datetime.now().strftime("%d/%m/%Y %H:%M")

    layout = _nova_pagina_a4_paisagem("Relatório comparativo — " + rotulo)
    _adicionar_cabecalho(layout, titulo, subtitulo)

    # Grade de mapas em UMA linha (até 6 voos: largura distribuída) — com
    # 2 linhas de quadros a tabela e os blocos de texto sairiam por baixo
    # do rodapé; uma linha garante página única sempre legível.
    n_voos = len(voos)
    n_voos_grade = min(6, n_voos)
    gap = 5
    w_total = 282
    w_quadro = (w_total - gap * (n_voos_grade - 1)) / n_voos_grade
    h_quadro = 62
    yy = 24
    for col in range(n_voos_grade):
        camada = camadas_voos[col] if camadas_voos is not None else None
        if camada is None:
            continue
        x_quadro = 10 + col * (w_quadro + gap)
        m = _criar_mapa(
            layout, [camada], extent, x_quadro, yy, w_quadro, h_quadro
        )
        _adicionar_norte(layout, x_quadro + w_quadro - 14, yy + 3, lado=11)
        _adicionar_escala(layout, m, x_quadro + 2, yy + h_quadro + 2, w=40, h=9)
        lbl = _rotulo(layout, _data_rotulo(voos[col]), 8, COR_SUAVE)
        _posicionar(lbl, x_quadro, yy + h_quadro + 12, w_quadro, 5)
    yy += h_quadro + 20

    # Tabela comparativa com TODOS os voos (helper _linha_tabela_n)
    y_tabela = yy + 2
    chaves = list(ROTULOS_INDICES.keys())
    _montar_tabela(layout, 10, y_tabela, 282, "Comparação dos índices (escala -1 a 1)")
    y_linha = y_tabela + 7
    _linha_tabela_n(layout, 10, y_linha, 282, _cabecalho_tabela_n(voos), negrito=True)
    y_linha += 5.5
    for celulas, delta in _linhas_dados_tabela_n(voos, chaves):
        _linha_tabela_n(layout, 10, y_linha, 282, celulas, cor_delta=True)
        y_linha += 5.5

    # Blocos explicação técnica + tendência histórica (abaixo da tabela,
    # largura total da página). Com 2 linhas de mapas (4+ voos) o espaço
    # vertical fica apertado: a "Explicação técnica" é enxuta (menos itens)
    # e a "Tendência histórica" pode sair em coluna dupla. Com 3 voos (1
    # linha de mapas) cabe folgado. Nunca abaixo do rodapé (200 mm).
    y_blocos = y_linha + 4
    enxuto = y_blocos > 150
    _bloco_explicacao_tecnica(layout, 10, y_blocos, 282, enxuto=enxuto)
    # Tendência: coluna única quando cabe, dupla quando a explicação já
    # ocupou boa parte da altura útil.
    if enxuto:
        meia = (282 - 5) / 2
        _bloco_tendencia_historica(layout, serie, chaves[:2], 10, y_blocos + 44, meia)
        _bloco_tendencia_historica(layout, serie, chaves[2:], 10 + meia + 5, y_blocos + 44, meia)
    else:
        _bloco_tendencia_historica(layout, serie, chaves, 10, y_blocos + 50, 282)

    _adicionar_rodape(
        layout,
        "Série temporal ({} voos): seta ↑ verde = melhora do vigor · "
        "seta ↓ vermelha = piora".format(n_voos),
    )

    return _exportar(layout, pasta_saida, "{}_nvoos".format(prefixo), formato)


# ---------------------------------------------------------------------------
# Helpers locais (mantidos fora de relatorio_mapa.py para não mexer nele)
# ---------------------------------------------------------------------------
def _data_rotulo(registro):
    """Data curta de um voo para os rótulos do comparativo."""
    bruta = str(registro.get("data_voo", ""))
    if len(bruta) >= 10 and bruta[4] == "-":
        return "{}/{}/{}".format(bruta[8:10], bruta[5:7], bruta[0:4])
    return bruta or "Voo"


def _variacao_rotulo(delta):
    if delta > 0.005:
        return "↑"
    if delta < -0.005:
        return "↓"
    return "→"


def _indice_comparativo(indice="vari"):
    """Índice usado nos mapas do comparativo (o escolhido na interface)."""
    return str(indice or "vari")


# Arquivo de saída menor que isto é considerado "em branco" (só fundo e a
# rosa dos ventos textual cabem em poucos KB; mapa + textos passam disso).
TAMANHO_MINIMO_BYTES = 20000


def _verificar_arquivo_nao_vazio(caminho, formato):
    """Verificação anti-PDF/imagem-em-branco.

    Um layout que saiu sem conteúdo gera um arquivo minúsculo (só fundo e a
    rosa dos ventos). Nesse caso o arquivo é removido e um erro claro em
    português é lançado — em vez de entregar um relatório vazio ao usuário.
    """
    try:
        tamanho = os.path.getsize(caminho)
    except OSError:
        tamanho = 0
    if tamanho >= TAMANHO_MINIMO_BYTES:
        return
    try:
        os.remove(caminho)
    except OSError:
        pass
    raise RuntimeError(
        "O relatório de vegetação saiu SEM CONTEÚDO (arquivo de {} KB — só o "
        "fundo e a rosa dos ventos foram renderizados) e foi descartado.\n\n"
        "Causas mais comuns:\n"
        "• o raster do mapa de calor foi removido do projeto — gere o mapa de "
        "calor novamente (botão 'Gerar Mapa de Calor');\n"
        "• a fonte usada nos rótulos não está instalada — o texto pode ter sido "
        "exportado como contorno vazio;\n"
        "• o arquivo {} não pôde ser gravado na pasta escolhida.\n\n"
        "Tente exportar novamente em PNG; se persistir, reinicie o QGIS e gere "
        "o mapa de calor de novo.".format(
            max(1, tamanho // 1024), formato.upper()
        )
    )


def _exportar(layout, pasta_saida, nome_base, formato):
    """Exporta o layout no formato pedido (PNG, JPG ou PDF)."""
    if formato == "pdf":
        caminho = os.path.join(pasta_saida, "{}.pdf".format(nome_base))
        if _exportar_pdf(layout, caminho) and os.path.exists(caminho):
            _verificar_arquivo_nao_vazio(caminho, "PDF")
            return [caminho]
        raise RuntimeError("Falha ao exportar o PDF do relatório")

    caminho = os.path.join(pasta_saida, "{}.{}".format(nome_base, formato))
    if _exportar_imagem(layout, caminho) and os.path.exists(caminho):
        _verificar_arquivo_nao_vazio(caminho, formato.upper())
        return [caminho]
    raise RuntimeError("Falha ao exportar a imagem do relatório")

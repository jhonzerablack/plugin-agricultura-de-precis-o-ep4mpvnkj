# -*- coding: utf-8 -*-
"""
Relatório de Vegetação e relatório comparativo (série temporal) do Plugin
Agricultura de Precisão — v1.2.0.

Reutiliza a mesma gramática visual dos relatórios de terreno
(relatorio_mapa.py): página A4 paisagem, cabeçalho verde-campo, mapa
emoldurado com norte e barra de escala, coluna lateral com o carimbo
"Dados da análise", resumo e legenda da rampa, rodapé com créditos.

Páginas geradas:
1. "Mapa de Saúde da Vegetação — <índice>": mapa de calor do raster do
   índice (gerado por mapa_calor.py) com legenda de faixas de vigor.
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
from .relatorio_tabela import _linha_tabela, _montar_tabela

ROTULOS_INDICES = {
    "vari": "VARI",
    "exg": "ExG",
    "gli": "GLI",
    "tgi": "TGI",
}

# Faixas da legenda (mesmas cores da rampa do mapa de calor, mapa_calor.py:
# vermelho → amarelo → verde = baixo → alto vigor)
FAIXAS_VIGOR = [
    (-1.0, -0.30, "Vigor muito baixo", "#d7191c"),
    (-0.30, -0.05, "Vigor baixo", "#fdae61"),
    (-0.05, 0.15, "Vigor moderado", "#d9d159"),
    (0.15, 0.30, "Vigor bom", "#a6d96a"),
    (0.30, 1.01, "Vigor ótimo", "#1a9641"),
]


def _entradas_legenda_indice():
    """Amostras de cor com as faixas de valor do índice (-1 a 1)."""
    entradas = []
    for lo, hi, rotulo, cor in FAIXAS_VIGOR:
        if lo == -1.0:
            faixa = "menor que {:.2f}".format(hi)
        elif hi > 1.0:
            faixa = "{:.2f} ou mais".format(lo)
        else:
            faixa = "{:.2f} a {:.2f}".format(lo, hi)
        entradas.append((rotulo, cor, faixa))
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
    """Frase de resumo do mapa (média do índice normalizado -1..1)."""
    rotulo = ROTULOS_INDICES.get(indice, indice.upper())
    if valor is None:
        return (
            "Média do {} indisponível: calcule os índices antes de gerar o "
            "relatório de vegetação.".format(rotulo)
        )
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
    return (
        "Média do {}: {:.4f} (escala -1 a 1). {}".format(rotulo, valor, leitura)
    )


def _linhas_carimbo_vegetacao(talhao, raster_nome, data_voo, media, agora, crs_authid=None):
    linhas = [
        "Ortomosaico: {}".format(raster_nome or "—"),
        "Talhão: {}".format(talhao or "—"),
        "Data do voo: {}".format(data_voo or "—"),
        "CRS: {}".format(crs_authid or "—"),
        "Gerado em: {}".format(agora),
    ]
    if media is not None:
        linhas.insert(4, "Média do índice: {:.4f}".format(media))
    return linhas


def _crs_da_camada(camada, crs_authid=None):
    """CRS da camada (fallback: parâmetro explícito; senão '—')."""
    if crs_authid:
        return crs_authid
    try:
        crs = camada.crs()
        if crs is not None and crs.isValid():
            return crs.authid() or "—"
    except Exception:
        pass
    return "—"


def _extensao_valida(extent, camada):
    """Devolve a extensão em tupla, com fallback para a da própria camada."""
    try:
        if extent is not None and len(extent) == 4:
            xmin, ymin, xmax, ymax = (float(v) for v in extent)
            if xmax > xmin and ymax > ymin:
                return (xmin, ymin, xmax, ymax)
    except (TypeError, ValueError):
        pass
    ext = camada.extent()
    return (ext.xMinimum(), ext.yMinimum(), ext.xMaximum(), ext.yMaximum())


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
    formato:       "png", "jpg" ou "pdf".
    """
    if camada_mapa is None:
        raise ValueError("Nenhum mapa de calor disponível para compor o relatório")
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

    # Mapa mais curto (antes ia até y=180): deixa folga entre a barra de
    # escala (logo abaixo do mapa) e a tabela de médias / rodapé — no PDF
    # os rótulos da escala ("0 100 200 300...") encostavam no título
    # "Médias dos índices nesta sessão".
    x_mapa, y_mapa, w_mapa, h_mapa = 10, 24, 190, 136
    extent_final = _extensao_valida(extent, camada_mapa)
    mapa = _criar_mapa(layout, [camada_mapa], extent_final, x_mapa, y_mapa, w_mapa, h_mapa)
    _adicionar_norte(layout, x_mapa + w_mapa - 18, y_mapa + 4)
    _adicionar_escala(layout, mapa, x_mapa + 4, y_mapa + h_mapa + 3, w=70, h=12)

    # Tabela com as médias dos 4 índices (abaixo da barra de escala, antes
    # do rodapé) — título em y=182, abaixo dos rótulos da escala (163+12=175)
    medias = medias_indices if isinstance(medias_indices, dict) else {}
    if media_indice is not None:
        medias = dict(medias)
        medias.setdefault(indice, media_indice)
    if medias:
        _tabela_medias(layout, medias, 10, y_mapa + h_mapa + 22, w_mapa)

    x_col = 206
    w_col = LARGURA_PAGINA - x_col - 10

    linhas = _linhas_carimbo_vegetacao(
        talhao, raster_nome, data_voo, media_indice, agora,
        crs_authid=_crs_da_camada(camada_mapa, crs_authid),
    )
    _adicionar_carimbo(layout, linhas, x_col, 24, w_col)
    yy = 24 + 7 + 6 * len(linhas)

    rot_resumo = _rotulo(layout, "Resumo", 9.5, COR_HEADER, negrito=True)
    _posicionar(rot_resumo, x_col, yy + 2, w_col, 6)
    rot_texto = _rotulo(layout, _interpretacao(indice, media_indice), 8, "#333333")
    _posicionar(rot_texto, x_col, yy + 9, w_col, 26)
    yy = yy + 9 + 26

    _adicionar_titulo_legenda(
        layout, "Legenda — Vigor da vegetação ({})".format(rotulo), x_col, yy + 2, w_col
    )
    _entradas_com_percentual(
        layout, _entradas_legenda_indice(), x_col, yy + 9, w_col
    )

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


def gerar_relatorio_comparativo(
    camada_mapa_1,
    camada_mapa_2,
    extent,
    voos,
    pasta_saida,
    prefixo="relatorio_comparativo",
    formato="png",
    crs_authid=None,
):
    """Gera o relatório comparativo entre dois voos.

    camada_mapa_1/2: mapas de calor de um MESMO índice nos dois voos
                     (mapa_calor.py — cada arquivo gravado por execução).
    voos:            lista com 2 registros do histórico (mais antigo primeiro).
    formato:         "png", "jpg" ou "pdf".
    """
    if len(voos) < 2:
        raise ValueError("Comparativo exige dois voos no histórico")
    if camada_mapa_1 is None or camada_mapa_2 is None:
        raise ValueError(
            "Mapas de calor ausentes para um dos voos — calcule os índices "
            "em cada voo antes de comparar."
        )
    if not os.path.isdir(pasta_saida):
        os.makedirs(pasta_saida, exist_ok=True)

    formato = (formato or "png").lower()
    if formato in ("jpg", "jpeg"):
        formato = "jpg"

    indice = _indice_comparativo()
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
    # os dois voos do mesmo talhão ficam alinhados lado a lado.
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


def _indice_comparativo():
    """Índice usado nos mapas do comparativo (o mais representativo)."""
    return "vari"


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

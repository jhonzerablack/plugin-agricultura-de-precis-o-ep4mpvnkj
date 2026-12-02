# -*- coding: utf-8 -*-
"""
Composição do relatório/mapa da Análise de Terreno
para o Plugin de Agricultura de Precisão (QGIS 3.x).

Gera um relatório profissional por tema (declividade, rede de drenagem e
comportamento de terraços), no estilo das cartas de manejo do campo:

- cabeçalho com o título da análise e o nome do talhão;
- mapa emoldurado (camadas de resultado já estilizadas);
- legenda com as cores das classes e os percentuais de área;
- rosa dos ventos (norte) e barra de escala gráfica;
- carimbo de dados (MDE de origem, CRS, área, data/hora);
- rodapé com créditos e data de geração.

Cada página é um QgsPrintLayout A4 paisagem independente, exportado em PNG
ou JPG via QgsLayoutExporter — os arquivos ficam prontos para impressão,
WhatsApp ou anexo em laudo.
"""

import os
from datetime import datetime

from qgis.core import (
    QgsApplication,
    QgsLayoutExporter,
    QgsLayoutItemLabel,
    QgsLayoutItemMap,
    QgsLayoutItemPicture,
    QgsLayoutItemScaleBar,
    QgsLayoutItemShape,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsLayoutItemPage,
    QgsPrintLayout,
    QgsProject,
    QgsRectangle,
)
from qgis.PyQt.QtCore import QRectF
from qgis.PyQt.QtGui import QColor, QFont

from .qt_compat import (
    EXPORT_SUCESSO,
    FORMA_RETANGULO,
    PAGINA_PAISAGEM,
    UNIDADE_METROS,
    UNIDADE_MM,
    aplicar_estilo_forma,
    aplicar_texto_como_texto,
)

VERSAO_PLUGIN = "1.4.0"
COR_HEADER = "#2e5d34"  # verde-campo do cabeçalho
COR_SUAVE = "#5a6b5d"   # cinza-esverdeado dos textos auxiliares
CREDITOS = "Plugin Agricultura de Precisão v{} · Classes de relevo Embrapa".format(VERSAO_PLUGIN)
# Créditos do relatório de vegetação: a referência a classes de relevo
# (Embrapa) é específica dos relatórios de terreno — aqui não se aplica.
CREDITOS_VEGETACAO = "Plugin Agricultura de Precisão v{} · Índices visíveis RGB".format(VERSAO_PLUGIN)

LARGURA_PAGINA = 297.0  # A4 paisagem (mm)
ALTURA_PAGINA = 210.0


# ---------------------------------------------------------------------------
# Utilitários de composição
# ---------------------------------------------------------------------------
def _posicionar(item, x, y, w, h):
    """Move/redimensiona um item de layout em milímetros."""
    item.attemptMove(QgsLayoutPoint(x, y, UNIDADE_MM))
    item.attemptResize(QgsLayoutSize(w, h, UNIDADE_MM))


def _rotulo(layout, texto, tamanho_pt, cor="#222222", negrito=False):
    """Cria e adiciona um rótulo de texto ao layout (sem posição)."""
    lab = QgsLayoutItemLabel(layout)
    fonte = QFont()
    fonte.setPointSizeF(float(tamanho_pt))
    fonte.setBold(bool(negrito))
    lab.setFont(fonte)
    lab.setFontColor(QColor(cor))
    lab.setText(texto)
    layout.addLayoutItem(lab)
    return lab


def _caixa(layout, cor, x, y, w, h, cor_borda="#666666"):
    """Retângulo decorativo (faixas, fundos de blocos).

    No QGIS 4.x o QgsLayoutItemShape não tem mais setFillColor/setStrokeColor:
    a formatação vai pelo helper aplicar_estilo_forma() (símbolo QgsFillSymbol),
    compatível com 3.x e 4.x.
    """
    caixa = QgsLayoutItemShape(layout)
    caixa.setShapeType(FORMA_RETANGULO)
    aplicar_estilo_forma(caixa, cor, cor_borda, 0.2)
    _posicionar(caixa, x, y, w, h)
    layout.addLayoutItem(caixa)
    return caixa


def _nova_pagina_a4_paisagem(nome):
    layout = QgsPrintLayout(QgsProject.instance())
    layout.initializeDefaults()
    layout.setName(nome)
    pagina = layout.pageCollection().page(0)
    if PAGINA_PAISAGEM is not None:
        pagina.setPageSize("A4", PAGINA_PAISAGEM)
    else:
        pagina.setPageSize("A4")
    return layout


def _adicionar_cabecalho(layout, titulo, subtitulo):
    """Faixa verde superior com o título da análise e o nome do talhão.

    v1.4.0: a faixa de texto vai até a borda direita da página (menos a
    área da rosa dos ventos), e o rótulo tem quebra automática — o nome
    do talhão não é mais truncado ("Soja Norte" inteiro, não "S Norte").
    """
    _caixa(layout, COR_HEADER, 0, 0, LARGURA_PAGINA, 16, cor_borda=COR_HEADER)
    rot_titulo = _rotulo(layout, titulo, 13, "#ffffff", negrito=True)
    _posicionar(rot_titulo, 10, 2.5, LARGURA_PAGINA - 30, 7)
    _ajustar_fonte_uma_linha(rot_titulo, titulo, LARGURA_PAGINA - 30)
    rot_sub = _rotulo(layout, subtitulo, 9, "#e8f2e6")
    _posicionar(rot_sub, 10, 9.5, LARGURA_PAGINA - 30, 5)
    _ajustar_fonte_uma_linha(rot_sub, subtitulo, LARGURA_PAGINA - 30)


def _ajustar_fonte_uma_linha(rotulo, texto, largura_mm, tamanho_inicial=13.0, minimo=7.0):
    """Reduz o ponto do rótulo até o texto caber em UMA linha (v1.4.0).

    Evita o truncamento no cabeçalho: nomes longos de talhão (ex.
    "Soja Norte") entram inteiros, encolhendo a fonte até o limite de
    7 pt em vez de cortar o final do texto. Nada é feito quando o texto
    já cabe no tamanho inicial.
    """
    try:
        texto = str(texto or "")
        if not texto:
            return
        fonte = rotulo.font()
        if not fonte.pointSizeF() or fonte.pointSizeF() <= 0:
            return
        # Largura real do texto renderizado (milímetros) — via QFontMetricsF
        from qgis.PyQt.QtGui import QFontMetricsF
        metricas = QFontMetricsF(fonte)
        converter = rotulo.size(QgsLayoutSize(1, 1, UNIDADE_MM))
        fator = converter.width() if converter and converter.width() > 0 else 1.0
        largura_pt = largura_mm / fator
        while metricas.horizontalAdvance(texto) > largura_pt and fonte.pointSizeF() > minimo:
            fonte.setPointSizeF(fonte.pointSizeF() - 0.5)
            metricas = QFontMetricsF(fonte)
        rotulo.setFont(fonte)
    except Exception:
        # Nunca bloquear o relatório por um ajuste de fonte: sem o ajuste,
        # o comportamento é o de antes (texto completo no rótulo largo).
        pass


def _ajustar_fonte_multilinha(rotulo, texto, largura_mm, altura_mm, tamanho_inicial=8.0, minimo=7.0):
    """Reduz o ponto de um rótulo DE MÚLTIPLAS linhas até caber na caixa.

    Conta quantas linhas o texto quebra com a fonte atual (largura da maior
    linha vs. largura da caixa) e encolhe a fonte até o bloco caber na
    altura disponível — o carimbo nunca corta o final do texto (v1.4.0).
    """
    try:
        texto = str(texto or "")
        if not texto:
            return
        fonte = rotulo.font()
        if not fonte.pointSizeF() or fonte.pointSizeF() <= 0:
            return
        from qgis.PyQt.QtGui import QFontMetricsF
        converter = rotulo.size(QgsLayoutSize(1, 1, UNIDADE_MM))
        fator = converter.width() if converter and converter.width() > 0 else 1.0
        largura_pt = largura_mm / fator
        altura_pt = altura_mm / fator
        while fonte.pointSizeF() > minimo:
            metricas = QFontMetricsF(fonte)
            n_linhas = 0
            for linha in texto.split("\n"):
                n_linhas += max(1, int(metricas.horizontalAdvance(linha) // largura_pt) + 1)
            altura_linha = metricas.height()
            if n_linhas * altura_linha <= altura_pt:
                break
            fonte.setPointSizeF(fonte.pointSizeF() - 0.5)
        rotulo.setFont(fonte)
    except Exception:
        pass


def _adicionar_rodape(layout, info_extra="", creditos=None):
    """Rodapé com créditos, data/hora de geração e informação adicional.

    creditos: linha de créditos do relatório (padrão: CREDITOS, usado pelos
    relatórios de terreno). O relatório de vegetação passa créditos próprios
    (sem a referência "Classes de relevo Embrapa", que lá não se aplica).
    """
    _caixa(layout, "#f2f5f0", 0, ALTURA_PAGINA - 10, LARGURA_PAGINA, 10, cor_borda="#d7dfd4")
    texto = "{} — gerado em {}".format(
        creditos or CREDITOS, datetime.now().strftime("%d/%m/%Y %H:%M")
    )
    if info_extra:
        texto = "{} | {}".format(info_extra, texto)
    rodape = _rotulo(layout, texto, 7.5, COR_SUAVE)
    _posicionar(rodape, 10, ALTURA_PAGINA - 7.5, LARGURA_PAGINA - 20, 5)


def _rect_enquadramento(extent, camadas=()):
    """Extent COMPLETO a enquadrar, como QgsRectangle com margem de ~5%.

    Faz a UNIÃO do extent informado com o extent real de cada camada do
    mapa (camada principal + camadas de contexto, ex.: drenagem sobre o
    relevo) — nunca a extensão atual do canvas do QGIS, que fazia o
    relatório sair só com a parte do talhão visível na tela.
    """
    candidatos = []
    if extent is not None:
        try:
            if len(extent) == 4:
                candidatos.append(tuple(float(v) for v in extent))
        except (TypeError, ValueError):
            pass
    for cam in camadas or ():
        if cam is None:
            continue
        try:
            ext = cam.extent()
            if (ext is not None and not ext.isEmpty()
                    and ext.width() > 0 and ext.height() > 0):
                candidatos.append((
                    ext.xMinimum(), ext.yMinimum(),
                    ext.xMaximum(), ext.yMaximum(),
                ))
        except Exception:
            continue
    if not candidatos:
        raise ValueError(
            "Sem extensão válida para enquadrar o mapa do relatório — "
            "verifique se a camada analisada ainda está carregada no projeto."
        )
    xmin, ymin, xmax, ymax = candidatos[0]
    for c_xmin, c_ymin, c_xmax, c_ymax in candidatos[1:]:
        xmin, ymin = min(xmin, c_xmin), min(ymin, c_ymin)
        xmax, ymax = max(xmax, c_xmax), max(ymax, c_ymax)
    rect = QgsRectangle(xmin, ymin, xmax, ymax)
    rect.scale(1.05)  # margem de ~5% ao redor da área analisada
    return rect


def _aplicar_extent(mapa, rect):
    """Enquadra o item de mapa no extent pedido SEM alterar o quadro.

    zoomToExtent (QGIS 3.x+) mantém o tamanho do item e ajusta apenas o
    zoom/proporção. setExtent pode REDIMENSIONAR o item para casar com a
    proporção do extent — o quadro do mapa crescia além da página e o
    relatório saía mostrando só uma parte da camada analisada.
    """
    try:
        mapa.zoomToExtent(rect)
    except AttributeError:  # QGIS muito antigo, sem zoomToExtent
        mapa.setExtent(rect)


def _criar_mapa(layout, camadas, extent, x, y, w, h):
    """Item de mapa emoldurado com as camadas de resultado.

    No QGIS 4.x o item de mapa PRECISA ser adicionado ao layout antes de
    receber extent/camadas: configurar antes de addLayoutItem deixava o
    quadro vazio no PDF/PNG exportado (relatório "em branco").

    O enquadramento é SEMPRE a extensão COMPLETA das camadas (união dos
    extents + margem de 5%) — nunca a extensão do canvas do QGIS, e o
    tamanho do quadro (w×h) é preservado (sem distorção).
    """
    mapa = QgsLayoutItemMap(layout)
    layout.addLayoutItem(mapa)
    # Tamanho/posição FINAIS antes do extent: os cálculos de proporção de
    # setExtent/zoomToExtent usam o tamanho do item.
    _posicionar(mapa, x, y, w, h)
    mapa.setRect(QRectF(0, 0, w, h))
    mapa.setLayers([c for c in camadas if c is not None])
    rect = _rect_enquadramento(extent, camadas)
    _aplicar_extent(mapa, rect)
    # Reafirma o quadro do layout e reenquadra: o fallback setExtent (só em
    # QGIS muito antigo) pode redimensionar o item para casar com a
    # proporção do extent — o quadro volta ao tamanho do layout e a camada
    # inteira permanece dentro do quadro final.
    _posicionar(mapa, x, y, w, h)
    mapa.setRect(QRectF(0, 0, w, h))
    _aplicar_extent(mapa, rect)
    _posicionar(mapa, x, y, w, h)
    mapa.setRect(QRectF(0, 0, w, h))
    mapa.setBackgroundColor(QColor("#ffffff"))
    mapa.setFrameEnabled(True)
    mapa.setFrameStrokeColor(QColor("#4d4d4d"))
    return mapa


def _adicionar_norte(layout, x, y, lado=14):
    """Rosa dos ventos (SVG nativo do QGIS) com fallback textual."""
    caminho_svg = os.path.join(
        QgsApplication.instance().pkgDataPath(), "svg", "arrows", "NorthArrow_02.svg"
    )
    if os.path.exists(caminho_svg):
        norte = QgsLayoutItemPicture(layout)
        norte.setPicturePath(caminho_svg)
        _posicionar(norte, x, y, lado, lado)
        layout.addLayoutItem(norte)
    else:  # fallback: seta textual estilizada
        fallback = _rotulo(layout, "▲\nN", 11, "#333333", negrito=True)
        _posicionar(fallback, x, y, lado, lado)


def _adicionar_escala(layout, mapa, x, y, w=70, h=14):
    """Barra de escala gráfica vinculada ao mapa."""
    barra = QgsLayoutItemScaleBar(layout)
    barra.setStyle("Single Box")
    barra.setLinkedMap(mapa)
    try:
        barra.applyDefaultSize(UNIDADE_METROS)
    except TypeError:  # QGIS < 3.10: sem argumento de unidade
        barra.applyDefaultSize()
    barra.setNumberOfSegments(4)
    barra.setHeight(3)
    barra.setNumberOfSegmentsLeft(0)
    _posicionar(barra, x, y, w, h)
    layout.addLayoutItem(barra)


def _adicionar_legenda(layout, titulo, entradas, x, y, w):
    """Legenda manual com amostras de cor e percentuais de área.

    entradas: lista de (rotulo, cor_hex, detalhe).
    """
    rot_titulo = _rotulo(layout, titulo, 9.5, COR_HEADER, negrito=True)
    _posicionar(rot_titulo, x, y, w, 6)
    yy = y + 7
    for rotulo, cor, detalhe in entradas:
        _caixa(layout, cor, x, yy + 0.5, 5, 4)
        texto = "{} — {}".format(rotulo, detalhe) if detalhe else rotulo
        rot_entrada = _rotulo(layout, texto, 7.5, "#333333")
        _posicionar(rot_entrada, x + 6.5, yy, w - 6.5, 5)
        yy += 6
    return yy


def _adicionar_titulo_legenda(layout, titulo, x, y, w):
    """Só o título da legenda (usado quando as entradas têm layout próprio)."""
    rot_titulo = _rotulo(layout, titulo, 9.5, COR_HEADER, negrito=True)
    _posicionar(rot_titulo, x, y, w, 6)


def _adicionar_carimbo(layout, linhas, x, y, w):
    """Carimbo de dados do relatório (origem do MDE, CRS, área, data).

    v1.4.0: o texto inteiro entra no rótulo sem truncar — a fonte é
    reduzida (até 7 pt) quando há muitas linhas (ex. carimbo do relatório
    de vegetação com as saídas vetoriais) e a caixa cresce com elas.
    """
    rot_titulo = _rotulo(layout, "Dados da análise", 9.5, COR_HEADER, negrito=True)
    _posicionar(rot_titulo, x, y, w, 6)
    texto = "\n".join(linhas)
    rot_dados = _rotulo(layout, texto, 8, "#333333")
    _posicionar(rot_dados, x, y + 7, w, 6 * len(linhas))
    _ajustar_fonte_multilinha(rot_dados, texto, w, 6 * len(linhas), tamanho_inicial=8.0)
    return y + 7 + 6 * len(linhas)


# ---------------------------------------------------------------------------
# Legendas por tema (cores + percentuais)
# ---------------------------------------------------------------------------
def _entradas_declividade(resultado):
    return [
        (
            e["nome"],
            e["cor"],
            "{:.1f}% da área ({:.2f} ha)".format(e["percentual"], e["area_ha"]),
        )
        for e in resultado["estatisticas"]
    ]


def _entradas_drenagem(resultado):
    from .camadas_resultado import cor_ordem_drenagem, espessura_ordem_drenagem

    entradas = []
    for ordem in sorted(resultado["por_ordem"].keys()):
        dados = resultado["por_ordem"][ordem]
        entradas.append(
            (
                "Ordem {} (linha {:.2f} mm)".format(ordem, espessura_ordem_drenagem(ordem)),
                cor_ordem_drenagem(ordem),
                "{:.2f} km em {} trechos".format(
                    dados["extensao_m"] / 1000.0, dados["trechos"]
                ),
            )
        )
    return entradas


def _entradas_terracos(resultado):
    return [
        (
            resultado["rotulos"].get(cat, cat),
            resultado["cores"].get(cat, "#d9d9d9"),
            "{:.2f} ha ({} terraços)".format(dados["area_ha"], dados["n"]),
        )
        for cat, dados in sorted(resultado["por_categoria"].items())
    ]


# ---------------------------------------------------------------------------
# Montagem de uma página por tema
# ---------------------------------------------------------------------------
def _montar_pagina(
    nome_layout,
    titulo,
    subtitulo,
    camadas_mapa,
    extent,
    entradas_legenda,
    titulo_legenda,
    linhas_carimbo,
    resumo_texto,
    info_rodape,
):
    layout = _nova_pagina_a4_paisagem(nome_layout)
    _adicionar_cabecalho(layout, titulo, subtitulo)

    x_mapa, y_mapa, w_mapa, h_mapa = 10, 24, 190, 150
    mapa = _criar_mapa(layout, camadas_mapa, extent, x_mapa, y_mapa, w_mapa, h_mapa)
    _adicionar_norte(layout, x_mapa + w_mapa - 18, y_mapa + 4)
    _adicionar_escala(layout, mapa, x_mapa + 4, y_mapa + h_mapa + 4)

    x_col = 206
    w_col = LARGURA_PAGINA - x_col - 10

    yy = _adicionar_carimbo(layout, linhas_carimbo, x_col, 24, w_col)

    if resumo_texto:
        rot_resumo = _rotulo(layout, "Resumo", 9.5, COR_HEADER, negrito=True)
        _posicionar(rot_resumo, x_col, yy + 2, w_col, 6)
        rot_texto = _rotulo(layout, resumo_texto, 8, "#333333")
        _posicionar(rot_texto, x_col, yy + 9, w_col, 20)
        yy = yy + 9 + 20

    if entradas_legenda:
        _adicionar_legenda(layout, titulo_legenda, entradas_legenda, x_col, yy + 2, w_col)

    _adicionar_rodape(layout, info_rodape)
    return layout


def _exportar_imagem(layout, caminho_saida, dpi=200):
    """Exporta o layout para PNG/JPG (formato definido pela extensão)."""
    exporter = QgsLayoutExporter(layout)
    settings = aplicar_texto_como_texto(QgsLayoutExporter.ImageExportSettings())
    settings.dpi = dpi
    resultado = exporter.exportToImage(caminho_saida, settings)
    return resultado == EXPORT_SUCESSO and os.path.exists(caminho_saida)


def _exportar_pdf(layout, caminho_saida, dpi=200):
    """Exporta o layout para PDF (disponível no QGIS 3.x e 4.x).

    O texto vai como texto real (textRenderFormat = AlwaysText) — no padrão
    do QGIS (AlwaysOutlines) os rótulos podiam virar contornos vazios e o
    PDF saía sem título, carimbo nem legenda.
    """
    exporter = QgsLayoutExporter(layout)
    settings = aplicar_texto_como_texto(QgsLayoutExporter.PdfExportSettings())
    settings.dpi = dpi
    try:
        resultado = exporter.exportToPdf(caminho_saida, settings)
    except Exception:
        return False
    return resultado == EXPORT_SUCESSO and os.path.exists(caminho_saida)


# ---------------------------------------------------------------------------
# API principal
# ---------------------------------------------------------------------------
def gerar_relatorios_terreno(
    mde_layer,
    titulo,
    talhao,
    resultados,
    camadas,
    pasta_saida,
    prefixo="relatorio_terreno",
    formato="png",
):
    """Gera um relatório (PNG, JPG ou PDF) por tema e devolve a lista de arquivos.

    mde_layer:  QgsRasterLayer do MDE original (usado como base nos mapas).
    titulo:     título da análise (ex.: "Mapa de Declividade e Drenagem").
    talhao:     nome do talhão exibido no cabeçalho e no carimbo.
    resultados: dict com "declividade", "drenagem" e, opcionalmente,
                "terracos" — saídas de terreno.py.
    camadas:    dict com as camadas de resultado criadas por
                camadas_resultado.py: "declividade", "curvas", "drenagem",
                "terracos" (qualquer uma pode faltar).
    pasta_saida: diretório destino dos arquivos.
    prefixo:    prefixo do nome de arquivo.
    formato:    "png", "jpg" ou "pdf" (v1.2.0).
    """
    if formato.lower() in ("jpg", "jpeg"):
        formato = "jpg"
    elif formato.lower() == "pdf":
        formato = "pdf"
    else:
        formato = "png"

    if not os.path.isdir(pasta_saida):
        os.makedirs(pasta_saida, exist_ok=True)

    res_decl = resultados.get("declividade")
    res_dren = resultados.get("drenagem")
    res_terr = resultados.get("terracos")
    if not res_decl and not res_dren:
        raise ValueError("Nenhum resultado de terreno para compor o relatório")

    extent = (res_decl or res_dren)["meta"]["extent"]
    agora = datetime.now().strftime("%d/%m/%Y %H:%M")
    nome_mde = mde_layer.name() if mde_layer is not None else "MDE"
    authid = (res_decl or res_dren)["meta"].get("crs_authid") or "—"

    area_ha = res_decl["area_total_ha"] if res_decl else None
    linhas_base = [
        "MDE: {}".format(nome_mde),
        "Talhão: {}".format(talhao or "—"),
        "CRS: {}".format(authid),
    ]
    if area_ha:
        linhas_base.append("Área analisada: {:.2f} ha".format(area_ha))
    linhas_base.append("Gerado em: {}".format(agora))

    arquivos = []
    subtitulo = "Talhão: {}".format(talhao) if talhao else "Análise de terreno"

    # Página 1 — Declividade (classes Embrapa)
    if res_decl:
        caminho = os.path.join(pasta_saida, "{}_declividade.{}".format(prefixo, formato))
        layout = _montar_pagina(
            "Relatório de declividade",
            titulo or "Mapa de Declividade",
            subtitulo,
            [camadas.get("declividade"), camadas.get("curvas"), camadas.get("drenagem")],
            extent,
            _entradas_declividade(res_decl),
            "Legenda — Declividade (Embrapa)",
            linhas_base,
            res_decl["resumo"],
            "Declividade calculada por gradiente de Horn (1981)",
        )
        if _exportar_pagina(layout, caminho, formato):
            arquivos.append(caminho)

    # Página 2 — Rede de drenagem (Strahler)
    if res_dren:
        caminho = os.path.join(pasta_saida, "{}_drenagem.{}".format(prefixo, formato))
        linhas_dren = list(linhas_base)
        linhas_dren.insert(3, "Extensão total de canais: {:.2f} km".format(res_dren["total_km"]))
        layout = _montar_pagina(
            "Relatório de drenagem",
            "Mapa da Rede de Drenagem",
            subtitulo,
            [camadas.get("drenagem"), mde_layer, camadas.get("curvas")],
            extent,
            _entradas_drenagem(res_dren),
            "Legenda — Ordem dos canais (Strahler)",
            linhas_dren,
            res_dren["resumo"],
            "Fluxo D8 com acumulação topológica e Strahler",
        )
        if _exportar_pagina(layout, caminho, formato):
            arquivos.append(caminho)

    # Página 3 — Terraços (comportamento hídrico)
    if res_terr and res_terr.get("feats"):
        caminho = os.path.join(pasta_saida, "{}_terracos.{}".format(prefixo, formato))
        linhas_terr = list(linhas_base)
        linhas_terr.insert(
            3,
            "Água retida: {:.0f}% · Transborda: {:.0f}%".format(
                res_terr["pct_retida"], res_terr["pct_transborda"]
            ),
        )
        layout = _montar_pagina(
            "Relatório de terraços",
            "Mapa de Comportamento dos Terraços",
            subtitulo,
            [camadas.get("terracos"), camadas.get("declividade"), camadas.get("drenagem")],
            extent,
            _entradas_terracos(res_terr),
            "Legenda — Comportamento hídrico",
            linhas_terr,
            res_terr["resumo"],
            "Cascata por cota entre terraços",
        )
        if _exportar_pagina(layout, caminho, formato):
            arquivos.append(caminho)

    if not arquivos:
        raise RuntimeError("Nenhuma página do relatório pôde ser exportada")
    return arquivos


def _exportar_pagina(layout, caminho, formato):
    """Exporta uma página do relatório no formato pedido (PNG/JPG/PDF)."""
    if formato == "pdf":
        return _exportar_pdf(layout, caminho)
    return _exportar_imagem(layout, caminho)

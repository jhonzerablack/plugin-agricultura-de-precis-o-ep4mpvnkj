# -*- coding: utf-8 -*-
"""
Tabela comparativa dos relatórios (v1.2.0) — itens de texto coloridos
montados como linhas do layout (mesma gramática visual dos relatórios
de terreno). Funções com prefixo "_" são internas ao pacote, mas são
reutilizadas por relatorio_vegetacao.py.
"""


def _linha_tabela(layout, x, y, w, celulas, negrito=False, cor_delta=None):
    """Escreve uma linha da tabela comparativa (4 células lado a lado).

    celulas: tupla de textos (índice, voo 1, voo 2, variação).
    cor_delta: cor da célula de variação (verde = melhora, vermelho = piora).
    """
    from .relatorio_mapa import _rotulo, _posicionar

    larguras = (w * 0.16, w * 0.28, w * 0.28, w * 0.28)
    xs = (x, x + larguras[0], x + larguras[0] + larguras[1],
          x + larguras[0] + larguras[1] + larguras[2])

    cores = ["#222222", "#222222", "#222222", "#222222"]
    if cor_delta is not None:
        cores[3] = "#1a9641" if cor_delta >= 0 else "#d7191c"

    for i, texto in enumerate(celulas):
        rot = _rotulo(layout, str(texto), 7.5, cores[i], negrito=negrito)
        _posicionar(rot, xs[i], y, larguras[i], 5)


def _montar_tabela(layout, x, y, w, titulo):
    """Título da tabela comparativa (linha de cabeçalho visual)."""
    from .relatorio_mapa import COR_HEADER, _rotulo, _posicionar

    rot = _rotulo(layout, titulo, 9.5, COR_HEADER, negrito=True)
    _posicionar(rot, x, y, w, 6)

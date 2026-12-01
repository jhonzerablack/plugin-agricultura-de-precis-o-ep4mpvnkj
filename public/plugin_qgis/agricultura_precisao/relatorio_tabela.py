# -*- coding: utf-8 -*-
"""
Tabelas dos relatórios (v1.2.0 → v1.4.0) — itens de texto coloridos
montados como linhas do layout (mesma gramática visual dos relatórios
de terreno). Funções com prefixo "_" são internas ao pacote, mas são
reutilizadas por relatorio_vegetacao.py.

v1.4.0: _linha_tabela_n() — linha de tabela com N células (para o
comparativo de três ou mais voos: primeira coluna = índice, colunas
do meio = um voo cada, última = variação 1º → último).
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


def _linha_tabela_n(layout, x, y, w, celulas, negrito=False, cor_delta=False,
                    cor_primaria="#222222"):
    """Linha de tabela com N células (comparativo de 3+ voos — v1.4.0).

    A 1ª coluna (índice) fica com 16% da largura; as demais dividem o
    resto igualmente. Com cor_delta=True, a ÚLTIMA célula (variação entre
    o primeiro e o último voo) sai em verde (≥0) ou vermelho (<0).
    """
    from .relatorio_mapa import _rotulo, _posicionar

    n = max(1, len(celulas))
    w_primeira = w * 0.16
    w_demais = (w - w_primeira) / (n - 1) if n > 1 else 0.0
    xs = [x + w_primeira + i * w_demais for i in range(n - 1)]

    cores = [cor_primaria] * n
    if cor_delta and n >= 2:
        try:
            bruto = str(celulas[-1])
            delta = float(bruto.replace("↑", "").replace("↓", "")
                          .replace("→", "").strip())
            cores[-1] = "#1a9641" if delta >= 0 else "#d7191c"
        except ValueError:
            pass

    for i, texto in enumerate(celulas):
        xi = x if i == 0 else xs[i - 1]
        wi = w_primeira if i == 0 else w_demais
        rot = _rotulo(layout, str(texto), 7.5, cores[i], negrito=negrito)
        _posicionar(rot, xi, y, wi, 5)


def _montar_tabela(layout, x, y, w, titulo):
    """Título da tabela comparativa (linha de cabeçalho visual)."""
    from .relatorio_mapa import COR_HEADER, _rotulo, _posicionar

    rot = _rotulo(layout, titulo, 9.5, COR_HEADER, negrito=True)
    _posicionar(rot, x, y, w, 6)

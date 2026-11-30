# -*- coding: utf-8 -*-
"""
Camadas vivas (v1.3.0) — guardas de segurança para o cache de voos.

Os mapas de calor ficam em cache na sessão como referências diretas a
QgsRasterLayer. Quando o QGIS destrói a camada C++ por trás do objeto
Python (camada fechada, removida do painel ou projeto recarregado),
qualquer acesso ao objeto levanta RuntimeError("wrapped C/C++ object of
type QgsRasterLayer has been deleted").

Este módulo centraliza o teste "a camada ainda está utilizável?" para os
demais módulos perguntarem ANTES de tocar na camada — e nunca deixarem
escapar o erro do Qt ao usuário.

Regra Qt5/Qt6: o sip só existe dentro do Python do QGIS; a checagem é
best-effort — quando a detecção não é possível, assume-se que a camada
está viva e o fluxo segue (o QGIS também levanta erro controlável se
estiver morta).
"""

# sip é o binder do Qt — disponível dentro do Python do QGIS nas duas
# versões (PyQt5/PyQt6). Import best-effort: sem sip, sem isdeleted.
try:
    from sip import isdeleted  # type: ignore
except Exception:  # pragma: no cover - QGIS sempre tem sip
    try:
        from PyQt5.sip import isdeleted  # type: ignore
    except Exception:
        try:
            from PyQt6.sip import isdeleted  # type: ignore
        except Exception:
            isdeleted = None


def camada_viva(camada):
    """True quando a camada Python ainda tem o objeto C++ vivo e válida.

    - objeto Python None  → False (não há o que usar);
    - C++ já destruído    → False (o caso do bug: nunca toca na camada);
    - inválida no QGIS    → False (raster sem fonte legível);
    - qualquer dúvida     → True (deixa o fluxo seguir como hoje).
    """
    if camada is None:
        return False
    if isdeleted is not None:
        try:
            if isdeleted(camada):
                return False
        except Exception:
            pass  # sem detecção possível: segue para os testes normais
    try:
        return bool(camada.isValid())
    except Exception:
        # RuntimeError aqui é exatamente o "wrapped C/C++ object deleted"
        return False


def valores_indices_disponiveis(entrada_cache):
    """True quando a entrada do cache tem os valores dos índices guardados.

    O cache de mapas (historico_mapas) guarda, além das camadas, os arrays
    amostrados de cada índice; com eles o comparativo pode ser regenerado
    mesmo depois de o QGIS destruir as camadas raster antigas.
    """
    if not isinstance(entrada_cache, dict):
        return False
    arrays = entrada_cache.get("arrays")
    return isinstance(arrays, dict) and len(arrays) > 0

# -*- coding: utf-8 -*-
"""
Plugin Agricultura de Precisão para QGIS 3.x
Inicialização do plugin para carregamento no QGIS.
"""

def classFactory(iface):
    """Carrega a classe do plugin quando o QGIS inicia o módulo."""
    from .plugin import AgriculturaPrecisaoPlugin
    return AgriculturaPrecisaoPlugin(iface)

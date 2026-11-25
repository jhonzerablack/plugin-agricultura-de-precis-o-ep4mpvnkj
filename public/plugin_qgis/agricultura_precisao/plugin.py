# -*- coding: utf-8 -*-
"""
Classe principal do Plugin de Agricultura de Precisão para QGIS 3.x.
Adiciona botão na barra de ferramentas e menu de Plugins do QGIS.
"""

import os
from qgis.PyQt.QtCore import QSettings, QTranslator, qVersion, QCoreApplication
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from .dialog import AgriculturaPrecisaoDialog

class AgriculturaPrecisaoPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        self.action = None
        self.dialog = None

    def initGui(self):
        """Cria itens de menu e botões de barra de ferramentas no QGIS."""
        icon_path = os.path.join(self.plugin_dir, 'icon.png')
        if not os.path.exists(icon_path):
            icon = QIcon()
        else:
            icon = QIcon(icon_path)

        self.action = QAction(
            icon,
            "Agricultura de Precisão - Índices RGB",
            self.iface.mainWindow()
        )
        self.action.setStatusTip("Calcula índices VARI, ExG, GLI e TGI e sincroniza com o Painel Web")
        self.action.triggered.connect(self.run)

        # Adiciona ao menu 'Raster' e ao menu 'Plugins'
        self.iface.addPluginToRasterMenu("Agricultura de Precisão", self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self):
        """Remove itens de menu e botões ao desativar o plugin."""
        if self.action:
            self.iface.removePluginRasterMenu("Agricultura de Precisão", self.action)
            self.iface.removeToolBarIcon(self.action)
            del self.action

    def run(self):
        """Abre a janela de diálogo do plugin."""
        if not self.dialog:
            self.dialog = AgriculturaPrecisaoDialog(self.iface)
        self.dialog.show()
        self.dialog.exec_()

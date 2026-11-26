# -*- coding: utf-8 -*-
"""
Classe principal do Plugin de Agricultura de Precisão para QGIS 3.x e 4.x.
Adiciona botões na barra de ferramentas e nos menus do QGIS:

- "Índices de Vegetação" (VARI, ExG, GLI, TGI + sincronização com o painel);
- "Análise de Terreno" (MDE → declividade, drenagem e terraços + relatório).

Abre a mesma janela, garantindo que a aba correspondente fique ativa.
"""

import os
from qgis.PyQt.QtCore import QSettings, QTranslator, qVersion, QCoreApplication  # noqa: F401
from qgis.PyQt.QtGui import QIcon

from .qt_compat import QAction, executar_dialogo
from .dialog import AgriculturaPrecisaoDialog

MENU = "Agricultura de Precisão"
ICONE = "icon.svg"


class AgriculturaPrecisaoPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        self.action_vegetacao = None
        self.action_terreno = None
        self.dialog = None

    def _icone(self):
        icon_path = os.path.join(self.plugin_dir, ICONE)
        if os.path.exists(icon_path):
            return QIcon(icon_path)
        return QIcon()

    def initGui(self):
        """Cria itens de menu e botões de barra de ferramentas no QGIS."""
        icon = self._icone()

        self.action_vegetacao = QAction(
            icon,
            "Agricultura de Precisão — Índices de Vegetação",
            self.iface.mainWindow(),
        )
        self.action_vegetacao.setStatusTip(
            "Calcula índices VARI, ExG, GLI e TGI e sincroniza com o Painel Web"
        )
        self.action_vegetacao.triggered.connect(self.run_indices)

        self.action_terreno = QAction(
            icon,
            "Agricultura de Precisão — Análise de Terreno",
            self.iface.mainWindow(),
        )
        self.action_terreno.setStatusTip(
            "Gera mapas de declividade, drenagem e terraços a partir do MDE, com relatório PNG/JPG"
        )
        self.action_terreno.triggered.connect(self.run_terreno)

        self.iface.addPluginToRasterMenu(MENU, self.action_vegetacao)
        self.iface.addPluginToRasterMenu(MENU, self.action_terreno)
        self.iface.addToolBarIcon(self.action_vegetacao)

    def unload(self):
        """Remove itens de menu e botões ao desativar o plugin."""
        if self.action_vegetacao:
            self.iface.removePluginRasterMenu(MENU, self.action_vegetacao)
            self.iface.removeToolBarIcon(self.action_vegetacao)
            del self.action_vegetacao
        if self.action_terreno:
            self.iface.removePluginRasterMenu(MENU, self.action_terreno)
            del self.action_terreno

    def _abrir_dialogo(self, indice_aba):
        if not self.dialog:
            self.dialog = AgriculturaPrecisaoDialog(self.iface)
        self.dialog.abas.setCurrentIndex(indice_aba)
        self.dialog.show()
        executar_dialogo(self.dialog)

    def run_indices(self):
        """Abre a janela do plugin na aba de Índices de Vegetação."""
        self._abrir_dialogo(0)

    def run_terreno(self):
        """Abre a janela do plugin na aba de Análise de Terreno."""
        self._abrir_dialogo(1)

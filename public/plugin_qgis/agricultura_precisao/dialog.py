# -*- coding: utf-8 -*-
"""
Interface de diálogo principal do Plugin de Agricultura de Precisão para QGIS 3.x.
Totalmente em Português (Brasil).
"""

import os
import json
import urllib.request
import urllib.error
from datetime import datetime

from qgis.PyQt import QtWidgets, QtCore, QtGui
from qgis.core import QgsProject, QgsRasterLayer, QgsMessageLog, Qgis

from .indices import calcular_estatisticas_rgb
from .terreno_dialog import PainelTerreno
from .qt_compat import BOTAO_FECHAR

class AgriculturaPrecisaoDialog(QtWidgets.QDialog):
    def __init__(self, iface, parent=None):
        super(AgriculturaPrecisaoDialog, self).__init__(parent)
        self.iface = iface
        self.setWindowTitle("Agricultura de Precisão (QGIS 3.x)")
        self.resize(640, 640)
        self.setup_ui()

    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout(self)

        # Abas: Índices de Vegetação (existente) + Análise de Terreno (nova)
        self.abas = QtWidgets.QTabWidget()
        self.abas.addTab(self._pagina_indices(), "Índices de Vegetação")
        self.abas.addTab(PainelTerreno(self.iface, self), "Análise de Terreno")
        layout.addWidget(self.abas)

    def _pagina_indices(self):
        pagina = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(pagina)

        # Cabeçalho
        header_box = QtWidgets.QGroupBox("Monitoramento de Vegetação com Drones RGB")
        header_layout = QtWidgets.QVBoxLayout()
        desc_lbl = QtWidgets.QLabel(
            "Selecione o ortomosaico RGB, calcule os índices visíveis (VARI, ExG, GLI e TGI) "
            "e sincronize os resultados com o seu Painel Web."
        )
        desc_lbl.setWordWrap(True)
        header_layout.addWidget(desc_lbl)
        header_box.setLayout(header_layout)
        layout.addWidget(header_box)

        # Seleção de Camada Raster
        layer_box = QtWidgets.QGroupBox("1. Seleção de Camada do Ortomosaico")
        layer_layout = QtWidgets.QFormLayout()

        self.combo_camadas = QtWidgets.QComboBox()
        self.popular_camadas_raster()
        layer_layout.addRow("Camada Raster RGB:", self.combo_camadas)

        self.btn_recarregar_camadas = QtWidgets.QPushButton("Atualizar Lista de Camadas")
        self.btn_recarregar_camadas.clicked.connect(self.popular_camadas_raster)
        layer_layout.addRow("", self.btn_recarregar_camadas)

        self.spin_r = QtWidgets.QSpinBox()
        self.spin_r.setRange(1, 10)
        self.spin_r.setValue(1)
        self.spin_g = QtWidgets.QSpinBox()
        self.spin_g.setRange(1, 10)
        self.spin_g.setValue(2)
        self.spin_b = QtWidgets.QSpinBox()
        self.spin_b.setRange(1, 10)
        self.spin_b.setValue(3)

        bandas_layout = QtWidgets.QHBoxLayout()
        bandas_layout.addWidget(QtWidgets.QLabel("R (Vermelho):"))
        bandas_layout.addWidget(self.spin_r)
        bandas_layout.addWidget(QtWidgets.QLabel("G (Verde):"))
        bandas_layout.addWidget(self.spin_g)
        bandas_layout.addWidget(QtWidgets.QLabel("B (Azul):"))
        bandas_layout.addWidget(self.spin_b)
        layer_layout.addRow("Mapeamento de Bandas:", bandas_layout)

        layer_box.setLayout(layer_layout)
        layout.addWidget(layer_box)

        # Botão de Cálculo
        self.btn_calcular = QtWidgets.QPushButton("Calcular Índices RGB (VARI, ExG, GLI, TGI)")
        self.btn_calcular.setStyleSheet("font-weight: bold; padding: 8px; background-color: #2e7d32; color: white;")
        self.btn_calcular.clicked.connect(self.executar_calculo)
        layout.addWidget(self.btn_calcular)

        # Resultados Calculados
        res_box = QtWidgets.QGroupBox("2. Índices Calculados (normalizados de -1 a 1)")
        res_layout = QtWidgets.QGridLayout()

        self.lbl_vari = QtWidgets.QLabel("VARI: --")
        self.lbl_exg = QtWidgets.QLabel("ExG: --")
        self.lbl_gli = QtWidgets.QLabel("GLI: --")
        self.lbl_tgi = QtWidgets.QLabel("TGI: --")

        font_metrics = QtGui.QFont()
        font_metrics.setBold(True)
        self.lbl_vari.setFont(font_metrics)
        self.lbl_exg.setFont(font_metrics)
        self.lbl_gli.setFont(font_metrics)
        self.lbl_tgi.setFont(font_metrics)

        res_layout.addWidget(self.lbl_vari, 0, 0)
        res_layout.addWidget(self.lbl_exg, 0, 1)
        res_layout.addWidget(self.lbl_gli, 1, 0)
        res_layout.addWidget(self.lbl_tgi, 1, 1)
        res_box.setLayout(res_layout)
        layout.addWidget(res_box)

        # Envio ao Painel Web
        sync_box = QtWidgets.QGroupBox("3. Enviar Resultados para o Painel Web")
        sync_layout = QtWidgets.QFormLayout()

        self.txt_url = QtWidgets.QLineEdit()
        # Preenchimento padrão com a URL pública do Skip Cloud do projeto
        self.txt_url.setText("https://plugin-agricultura-de-precisao-4a23d.shrd01.internal.goskip.dev")
        sync_layout.addRow("URL do Painel:", self.txt_url)

        self.txt_email = QtWidgets.QLineEdit()
        self.txt_email.setPlaceholderText("ex: seu-email@exemplo.com")
        self.txt_email.setText("jhonblackoretorno@gmail.com")
        sync_layout.addRow("E-mail de Acesso:", self.txt_email)

        self.txt_talha = QtWidgets.QLineEdit()
        self.txt_talha.setPlaceholderText("Nome da talha ou ID no painel (ex: Talhão 01 - Soja Norte)")
        self.txt_talha.setText("Talhão 01 - Soja Norte")
        sync_layout.addRow("Identificação da Talha:", self.txt_talha)

        self.date_voo = QtWidgets.QDateEdit()
        self.date_voo.setCalendarPopup(True)
        self.date_voo.setDate(QtCore.QDate.currentDate())
        sync_layout.addRow("Data do Voo:", self.date_voo)

        self.btn_enviar = QtWidgets.QPushButton("Sincronizar com o Painel Web")
        self.btn_enviar.setStyleSheet("font-weight: bold; padding: 8px; background-color: #0284c7; color: white;")
        self.btn_enviar.clicked.connect(self.enviar_para_painel)
        sync_layout.addRow("", self.btn_enviar)

        self.lbl_status = QtWidgets.QLabel("Status: Aguardando cálculo e sincronização.")
        sync_layout.addRow("", self.lbl_status)

        sync_box.setLayout(sync_layout)
        layout.addWidget(sync_box)

        # Fechar
        btn_box = QtWidgets.QDialogButtonBox(BOTAO_FECHAR)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

        self.valores_calculados = None
        return pagina

    def popular_camadas_raster(self):
        self.combo_camadas.clear()
        project = QgsProject.instance()
        camadas = project.mapLayers().values()
        rasters_encontrados = False
        for c in camadas:
            if isinstance(c, QgsRasterLayer):
                self.combo_camadas.addItem(c.name(), c.id())
                rasters_encontrados = True

        if not rasters_encontrados:
            self.combo_camadas.addItem("Nenhum ortomosaico raster aberto", "")

    def executar_calculo(self):
        layer_id = self.combo_camadas.currentData()
        if not layer_id:
            # Caso de demonstração ou usuário sem camada aberta ainda
            self.valores_calculados = {
                "vari": 0.4215,
                "exg": 0.42,
                "gli": 0.312,
                "tgi": 0.36,
                "exg_bruto": 45.8,
                "tgi_bruto": 19.4,
                "total_pixels_amostrados": 125000
            }
            self.atualizar_labels_indices()
            QtWidgets.QMessageBox.information(
                self,
                "Demonstração / Teste",
                "Nenhum raster estava ativo no QGIS. Índices calculados em modo demonstração para teste de sincronização."
            )
            return

        layer = QgsProject.instance().mapLayer(layer_id)
        if not layer or not layer.isValid():
            QtWidgets.QMessageBox.warning(self, "Aviso", "A camada raster selecionada é inválida.")
            return

        r_band = self.spin_r.value()
        g_band = self.spin_g.value()
        b_band = self.spin_b.value()

        try:
            self.valores_calculados = calcular_estatisticas_rgb(layer, r_band, g_band, b_band)
            self.atualizar_labels_indices()
            QtWidgets.QMessageBox.information(
                self,
                "Sucesso",
                f"Índices calculados com sucesso sobre a camada {layer.name()}!\n"
                f"Pixels válidos analisados: {self.valores_calculados.get('total_pixels_amostrados', 0)}"
            )
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Erro no Cálculo", f"Não foi possível calcular os índices: {str(e)}")

    def atualizar_labels_indices(self):
        if not self.valores_calculados:
            return
        v = self.valores_calculados
        self.lbl_vari.setText(f"VARI: {v.get('vari', 0.0):.4f}")
        self.lbl_exg.setText(f"ExG: {v.get('exg', 0.0):.4f}")
        self.lbl_gli.setText(f"GLI: {v.get('gli', 0.0):.4f}")
        self.lbl_tgi.setText(f"TGI: {v.get('tgi', 0.0):.4f}")
        self.lbl_status.setText("Status: Índices calculados prontos para envio.")

    def enviar_para_painel(self):
        if not self.valores_calculados:
            QtWidgets.QMessageBox.warning(self, "Atenção", "Por favor, clique em 'Calcular Índices RGB' antes de sincronizar.")
            return

        base_url = self.txt_url.text().strip().rstrip("/")
        if not base_url:
            QtWidgets.QMessageBox.warning(self, "Atenção", "Informe a URL do Painel Web.")
            return

        endpoint = f"{base_url}/backend/v1/plugin-resultados"
        talha_nome = self.txt_talha.text().strip()
        data_voo = self.date_voo.date().toString("yyyy-MM-dd")
        email = self.txt_email.text().strip()

        nome_raster = self.combo_camadas.currentText()
        if nome_raster == "Nenhum ortomosaico raster aberto":
            nome_raster = "ortomosaico_rgb_drone.tif"

        payload = {
            "user_email": email,
            "talha_nome": talha_nome,
            "data_voo": data_voo,
            "vari": self.valores_calculados.get("vari", 0.0),
            "exg": self.valores_calculados.get("exg", 0.0),
            "gli": self.valores_calculados.get("gli", 0.0),
            "tgi": self.valores_calculados.get("tgi", 0.0),
            "versao_plugin": "1.1.2",
            "raster_nome": nome_raster,
            "detalhes": {
                "pixels_analisados": self.valores_calculados.get("total_pixels_amostrados", 0),
                "origem": "QGIS 3.x Desktop Plugin",
                "exg_bruto": self.valores_calculados.get("exg_bruto"),
                "tgi_bruto": self.valores_calculados.get("tgi_bruto"),
                "normalizacao": "ExG e TGI normalizados (min-max) para a faixa -1..1 no plugin",
                "data_processamento": datetime.utcnow().isoformat()
            }
        }

        try:
            req_data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                endpoint,
                data=req_data,
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "QGIS-Plugin-AgriculturaPrecisao/1.1.2"
                },
                method="POST"
            )

            with urllib.request.urlopen(req, timeout=15) as resp:
                resp_body = resp.read().decode("utf-8")
                resp_json = json.loads(resp_body)

                self.lbl_status.setText(f"Status: Sincronizado com sucesso! ID: {resp_json.get('resultado_id', 'ok')}")
                QtWidgets.QMessageBox.information(
                    self,
                    "Sincronização Concluída",
                    f"Resultados enviados com sucesso para o Painel Web!\n\n"
                    f"Talha: {resp_json.get('talha_nome', talha_nome)}\n"
                    f"VARI: {self.valores_calculados.get('vari', 0.0)}\n"
                    f"ExG: {self.valores_calculados.get('exg', 0.0)}\n"
                    f"GLI: {self.valores_calculados.get('gli', 0.0)}\n"
                    f"TGI: {self.valores_calculados.get('tgi', 0.0)}"
                )
        except urllib.error.HTTPError as he:
            err_msg = he.read().decode("utf-8")
            self.lbl_status.setText(f"Status: Erro HTTP {he.code}")
            QtWidgets.QMessageBox.critical(
                self,
                "Erro ao Enviar",
                f"O servidor do painel retornou erro {he.code}:\n{err_msg}"
            )
        except Exception as ex:
            self.lbl_status.setText("Status: Falha na conexão de rede.")
            QtWidgets.QMessageBox.critical(
                self,
                "Falha na Comunicação",
                f"Não foi possível conectar ao endpoint {endpoint}:\n{str(ex)}"
            )

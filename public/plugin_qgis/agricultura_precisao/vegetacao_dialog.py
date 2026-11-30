# -*- coding: utf-8 -*-
"""
Seção "Mapas de Calor, Comparação de Voos e Relatórios" (v1.3.0) da aba
Índices de Vegetação do Plugin de Agricultura de Precisão.

Fica em módulo próprio para manter dialog.py enxuto. Recebe o diálogo pai
(AgriculturaPrecisaoDialog) e usa os controles já existentes nele:
combo_camadas, spin_r/g/b, txt_talha, date_voo e lbl_status.

Três recursos, todos seguindo o padrão Qt6/QGIS4 de qt_compat.py (nunca
enums curtos do Qt5, nunca setFillColor direto; shader de raster só via
criar_raster_shader()/criar_item_rampa()):

1. MAPA DE CALOR — raster colorido (vermelho → amarelo → verde) do índice
   selecionado, gravado pela mapa_calor.py na SUBPASTA de execução da vez
   (execucao_AAAAMMDD_HHMMSS, nova_pasta_execucao) — nunca sobrescreve
   arquivo que o QGIS possa segurar aberto.

2. COMPARAR VOOS — relatório comparativo (série temporal) entre dois voos
   registrados no histórico local (historico.py): dois mapas lado a lado +
   tabela com os 4 índices nas duas datas e a variação (↑ verde / ↓ vermelho).

3. RELATÓRIO DE VEGETAÇÃO — PDF ou imagem (PNG/JPG) do "Mapa de Saúde da
   Vegetação" do índice escolhido, via relatorio_vegetacao.py.
"""

import numpy as np
from qgis.PyQt import QtWidgets
from qgis.core import QgsProject, QgsRasterLayer

from .camadas_resultado import nova_pasta_execucao, pasta_resultados
from .estatisticas_vegetacao import estatisticas_completas_indice
from .historico import listar_voos, registrar_voo, rotulo_voo
from .mapa_calor import ROTULOS_INDICES, gerar_mapas_calor as gerar_mapas, ler_array_indice
from .qt_compat import POLICY_INSERIR_NO_TOPO
from .relatorio_vegetacao import (
    gerar_relatorio_comparativo,
    gerar_relatorio_vegetacao,
)

MAX_MAPAS_EM_CACHE = 10

# Culturas sugeridas no diálogo (texto livre no campo, com sugestões).
CULTURAS_SUGERIDAS = ["Soja", "Milho", "Café", "Cana-de-açúcar", "Algodão", "Feijão", "Trigo"]
ESTAGIOS_CULTURA = ["Inicial", "Desenvolvimento", "Pleno", "Final"]


class SecaoVegetacao(QtWidgets.QWidget):
    """Seção 4 da aba Índices de Vegetação (v1.3.0)."""

    def __init__(self, dlg, parent=None):
        super(SecaoVegetacao, self).__init__(parent)
        self.dlg = dlg
        # Mapas de calor gerados na sessão, por voo (talha + data) — alimenta
        # a comparação entre voos (o raster antigo precisa continuar carregado)
        self.historico_mapas = []
        # Última geração: {chave_indice: camada_raster} e médias normalizadas
        self.ultimos_mapas = {}
        self.medias_indices = {}
        # Estatísticas completas por índice (média/mín/máx/desvio + % e ha
        # por faixa de vigor) — alimentam o relatório de vegetação
        self.estatisticas_indices = {}
        self.faixas_por_indice = {}
        self.area_total_ha = None
        self._montar_ui()
        self.atualizar_voos()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def _montar_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        caixa = QtWidgets.QGroupBox("4. Mapas de Calor, Comparação de Voos e Relatórios (v1.3.0)")
        form = QtWidgets.QFormLayout()

        desc = QtWidgets.QLabel(
            "Gere o mapa de calor do índice escolhido (raster colorido sobre o talhão), "
            "compare dois voos do histórico local e exporte o relatório de vegetação em PDF ou imagem."
        )
        desc.setWordWrap(True)
        form.addRow(desc)

        # (a) Mapa de calor --------------------------------------------
        linha_indices = QtWidgets.QHBoxLayout()
        self.chk_indices = {}
        for chave in ("vari", "exg", "gli", "tgi"):
            chk = QtWidgets.QCheckBox(ROTULOS_INDICES[chave])
            chk.setChecked(True)
            self.chk_indices[chave] = chk
            linha_indices.addWidget(chk)
        linha_indices.addStretch(1)
        form.addRow("Índices do mapa de calor:", linha_indices)

        self.btn_mapa_calor = QtWidgets.QPushButton("Gerar Mapa de Calor do Índice Selecionado")
        self.btn_mapa_calor.setStyleSheet(
            "font-weight: bold; padding: 6px; background-color: #2e7d32; color: white;"
        )
        self.btn_mapa_calor.clicked.connect(self.gerar_mapa_calor)
        form.addRow("", self.btn_mapa_calor)

        # (b) Comparar voos --------------------------------------------
        self.combo_voo_1 = QtWidgets.QComboBox()
        self.combo_voo_2 = QtWidgets.QComboBox()
        self.btn_atualizar_voos = QtWidgets.QPushButton("Atualizar Voos")
        self.btn_atualizar_voos.clicked.connect(self.atualizar_voos)

        linha_voos = QtWidgets.QHBoxLayout()
        linha_voos.addWidget(self.combo_voo_1, 1)
        linha_voos.addWidget(QtWidgets.QLabel("vs."))
        linha_voos.addWidget(self.combo_voo_2, 1)
        linha_voos.addWidget(self.btn_atualizar_voos)
        form.addRow("Comparar Voos (do mais antigo ao mais recente):", linha_voos)

        self.btn_comparar = QtWidgets.QPushButton("Comparar Dois Voos (Série Temporal)")
        self.btn_comparar.clicked.connect(self.comparar_voos)
        form.addRow("", self.btn_comparar)

        # (c) Relatório de vegetação -----------------------------------
        # Cultura e estágio (v1.3.0): deixam o resumo do relatório ciente do
        # ciclo da lavoura (ExG/TGI negativos no início = solo exposto entre
        # as linhas, e não estresse). Editável — não bloqueia o relatório.
        self.combo_cultura = QtWidgets.QComboBox()
        self.combo_cultura.setEditable(True)
        self.combo_cultura.addItem("— sem cultura definida —", None)
        for cultura in CULTURAS_SUGERIDAS:
            self.combo_cultura.addItem(cultura, cultura)
        # Política de inserção via qt_compat (QComboBox.InsertAtTop curto não
        # existe no Qt6/QGIS 4 — AttributeError que impedia a aba de abrir).
        if POLICY_INSERIR_NO_TOPO is not None:
            self.combo_cultura.setInsertPolicy(POLICY_INSERIR_NO_TOPO)

        self.combo_estagio = QtWidgets.QComboBox()
        self.combo_estagio.addItem("— não informado —", None)
        for estagio in ESTAGIOS_CULTURA:
            self.combo_estagio.addItem(estagio, estagio)
        self.combo_estagio.setCurrentIndex(0)

        self.combo_indice_rel = QtWidgets.QComboBox()
        for chave in ("vari", "exg", "gli", "tgi"):
            self.combo_indice_rel.addItem(ROTULOS_INDICES[chave], chave)
        self.combo_indice_rel.setCurrentIndex(0)

        self.combo_formato_rel = QtWidgets.QComboBox()
        self.combo_formato_rel.addItem("PDF (relatório)", "pdf")
        self.combo_formato_rel.addItem("PNG (imagem)", "png")
        self.combo_formato_rel.addItem("JPG (imagem)", "jpg")

        self.btn_relatorio = QtWidgets.QPushButton("Exportar Relatório de Vegetação (PDF/PNG)")
        self.btn_relatorio.setStyleSheet(
            "font-weight: bold; padding: 6px; background-color: #0284c7; color: white;"
        )
        self.btn_relatorio.clicked.connect(self.exportar_relatorio)

        linha_rel = QtWidgets.QHBoxLayout()
        linha_rel.addWidget(QtWidgets.QLabel("Índice:"))
        linha_rel.addWidget(self.combo_indice_rel)
        linha_rel.addWidget(QtWidgets.QLabel("Formato:"))
        linha_rel.addWidget(self.combo_formato_rel)
        linha_rel.addWidget(self.btn_relatorio, 1)
        form.addRow("Relatório de Vegetação:", linha_rel)

        linha_cultura = QtWidgets.QHBoxLayout()
        linha_cultura.addWidget(QtWidgets.QLabel("Cultura:"))
        linha_cultura.addWidget(self.combo_cultura, 1)
        linha_cultura.addWidget(QtWidgets.QLabel("Estágio:"))
        linha_cultura.addWidget(self.combo_estagio, 1)
        form.addRow("Cultura e estágio (para o resumo do relatório):", linha_cultura)

        caixa.setLayout(form)
        layout.addWidget(caixa)
        layout.addStretch(1)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _set_status(self, texto):
        lbl = getattr(self.dlg, "lbl_status", None)
        if lbl is not None:
            lbl.setText(texto)

    def _cultura_escolhida(self):
        """Cultura digitada/escolhida no diálogo (None quando 'sem cultura')."""
        try:
            cultura = self.combo_cultura.currentData()
        except Exception:
            cultura = None
        if isinstance(cultura, str) and cultura.strip():
            return cultura.strip()
        return None

    def _estagio_escolhido(self):
        """Estágio escolhido no diálogo (None quando 'não informado')."""
        try:
            estagio = self.combo_estagio.currentData()
        except Exception:
            estagio = None
        if isinstance(estagio, str) and estagio.strip():
            return estagio.strip()
        return None

    def _extensao_tupla(self, camada):
        ext = camada.extent()
        return (ext.xMinimum(), ext.yMinimum(), ext.xMaximum(), ext.yMaximum())

    def _raster_indices(self, silencioso=False):
        """Valida e devolve o ortomosaico RGB selecionado (ou None, avisando).

        silencioso=True devolve None sem caixas de diálogo (usado quando só
        queremos o CRS de origem para o carimbo do relatório).
        """
        layer_id = self.dlg.combo_camadas.currentData()
        if not layer_id:
            if not silencioso:
                QtWidgets.QMessageBox.warning(
                    self,
                    "Nenhum ortomosaico selecionado",
                    "Selecione o ortomosaico RGB do drone (3 bandas) na seção 1 antes de "
                    "gerar o mapa de calor.",
                )
            return None
        camada = QgsProject.instance().mapLayer(layer_id)
        if not isinstance(camada, QgsRasterLayer) or not camada.isValid():
            if not silencioso:
                QtWidgets.QMessageBox.warning(
                    self, "Camada inválida", "A camada raster selecionada é inválida."
                )
            return None
        bandas = self.dlg._bandas_camada(camada)
        if 0 < bandas < 3:
            if not silencioso:
                QtWidgets.QMessageBox.warning(
                    self,
                    "Camada inadequada para índices RGB",
                    "A camada selecionada tem apenas {} banda(s) e parece ser um MDE/DEM.\n\n"
                    "Selecione o ortomosaico RGB do drone (3 bandas: R, G, B).".format(bandas),
                )
            return None
        return camada

    def _indices_marcados(self):
        return [ch for ch, chk in self.chk_indices.items() if chk.isChecked()]

    def _pasta_destino(self, contexto):
        return QtWidgets.QFileDialog.getExistingDirectory(
            self, "Escolha a {}".format(contexto), pasta_resultados()
        ) or None

    # ------------------------------------------------------------------
    # (a) Mapa de calor
    # ------------------------------------------------------------------
    def gerar_mapa_calor(self):
        raster = self._raster_indices()
        if raster is None:
            return
        marcados = self._indices_marcados()
        if not marcados:
            QtWidgets.QMessageBox.warning(
                self,
                "Nenhum índice selecionado",
                "Marque ao menos um índice (VARI, ExG, GLI ou TGI) para o mapa de calor.",
            )
            return

        self._set_status("Status: amostrando os pixels do ortomosaico e gravando os GeoTIFFs...")
        QtWidgets.QApplication.processEvents()

        pasta = nova_pasta_execucao()
        extent_tupla = self._extensao_tupla(raster)
        try:
            arrays = ler_array_indice(
                raster,
                marcados[0],
                self.dlg.spin_r.value(),
                self.dlg.spin_g.value(),
                self.dlg.spin_b.value(),
                amostra=600,
            )
        except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
            self._set_status("Status: falha ao gerar o mapa de calor.")
            QtWidgets.QMessageBox.critical(
                self,
                "Erro no Mapa de Calor",
                "Não foi possível amostrar os índices do ortomosaico:\n{}".format(exc),
            )
            return

        valores = {ch: arrays.get(ch) for ch in marcados}
        camadas, erros = gerar_mapas(raster, valores, valores, extent_tupla, pasta)

        self.ultimos_mapas = {}
        self.medias_indices = {}
        self.estatisticas_indices = {}
        self.faixas_por_indice = {}
        self.area_total_ha = None
        for chave in marcados:
            rotulo = ROTULOS_INDICES.get(chave, chave.upper())
            for cam in camadas:
                if cam.name() == "Mapa de calor — {}".format(rotulo):
                    self.ultimos_mapas[chave] = cam
                    arr = np.asarray(valores.get(chave), dtype=np.float32)
                    validos = arr[np.isfinite(arr)]
                    self.medias_indices[chave] = (
                        float(np.mean(validos)) if validos.size else None
                    )
                    break

        # Estatísticas completas (média/mín/máx/desvio + área por faixa de
        # vigor) por índice — alimentam a tabela nova do relatório de
        # vegetação. Falha aqui não derruba o mapa de calor.
        try:
            for chave in marcados:
                self.estatisticas_indices[chave] = estatisticas_completas_indice(
                    valores.get(chave), raster_layer=raster, extent_tupla=extent_tupla
                )
            self.faixas_por_indice = {
                chave: (dados or {}).get("faixas", [])
                for chave, dados in self.estatisticas_indices.items()
            }
            totais = [
                (d or {}).get("area_total_ha")
                for d in self.estatisticas_indices.values()
                if (d or {}).get("area_total_ha") is not None
            ]
            self.area_total_ha = totais[0] if totais else None
        except Exception as exc:  # noqa: BLE001 — estatística é melhor-esforço
            self._set_status(
                "Status: mapa gerado, mas sem estatísticas detalhadas ({}).".format(exc)
            )

        if self.ultimos_mapas:
            talha = self.dlg.txt_talha.text().strip() or "Talhão sem nome"
            data_voo = self.dlg.date_voo.date().toString("yyyy-MM-dd")
            self.historico_mapas = [
                e for e in self.historico_mapas
                if not (e["talha"] == talha and e["data_voo"] == data_voo)
            ]
            self.historico_mapas.insert(
                0, {"talha": talha, "data_voo": data_voo, "camadas": dict(self.ultimos_mapas)}
            )
            self.historico_mapas = self.historico_mapas[:MAX_MAPAS_EM_CACHE]

        if camadas:
            self._set_status(
                "Status: {} mapa(s) de calor gerado(s) em {}.".format(len(camadas), pasta)
            )
        else:
            self._set_status("Status: falha ao gerar o mapa de calor.")

        if erros:
            QtWidgets.QMessageBox.warning(
                self,
                "Mapa de Calor (gerado com avisos)",
                "Mapas gerados: {}\nAvisos:\n- {}".format(len(camadas), "\n- ".join(erros)),
            )
        elif camadas:
            QtWidgets.QMessageBox.information(
                self,
                "Mapa de Calor gerado",
                "{} mapa(s) de calor adicionado(s) ao projeto (pasta {}):\n{}".format(
                    len(camadas), pasta, "\n".join(c.name() for c in camadas)
                ),
            )
        else:
            QtWidgets.QMessageBox.critical(
                self,
                "Erro no Mapa de Calor",
                "Nenhum mapa de calor pôde ser gerado. Verifique se o ortomosaico possui "
                "pixels válidos (área com dados, sem borda preta/nula).",
            )

    # ------------------------------------------------------------------
    # Histórico de voos
    # ------------------------------------------------------------------
    def registrar_voo_atual(self, raster_nome=""):
        """Grava o cálculo atual no histórico local (alimenta Comparar Voos)."""
        if not getattr(self.dlg, "valores_calculados", None):
            return
        talha = self.dlg.txt_talha.text().strip() or "Talhão sem nome"
        data_voo = self.dlg.date_voo.date().toString("yyyy-MM-dd")
        registro = registrar_voo(self.dlg.valores_calculados, talha, data_voo, raster_nome)
        self.atualizar_voos()
        if registro is not None:
            self._set_status(
                "Status: voo registrado no histórico local ({} — {}).".format(data_voo, talha)
            )

    def atualizar_voos(self):
        voos = listar_voos()
        self.combo_voo_1.clear()
        self.combo_voo_2.clear()
        if len(voos) < 2:
            self.combo_voo_1.addItem("Cadastre ao menos dois voos (calcule os índices)", -1)
            self.combo_voo_2.addItem("—", -1)
            self.btn_comparar.setEnabled(False)
            return
        self.btn_comparar.setEnabled(True)
        for i, voo in enumerate(voos):
            rotulo = rotulo_voo(voo)
            self.combo_voo_1.addItem(rotulo, i)
            self.combo_voo_2.addItem(rotulo, i)
        self.combo_voo_1.setCurrentIndex(len(voos) - 2)
        self.combo_voo_2.setCurrentIndex(len(voos) - 1)

    def _camada_cache(self, voo, indice):
        """Mapa de calor do índice gerado para o voo (talha+data), se houver."""
        talha = str(voo.get("talha", ""))
        data = str(voo.get("data_voo", ""))
        for entrada in self.historico_mapas:
            if entrada["talha"] == talha and entrada["data_voo"] == data:
                return entrada["camadas"].get(indice)
        return None

    # ------------------------------------------------------------------
    # (b) Comparar dois voos
    # ------------------------------------------------------------------
    def comparar_voos(self):
        voos = listar_voos()
        i1 = self.combo_voo_1.currentData()
        i2 = self.combo_voo_2.currentData()
        if not isinstance(i1, int) or not isinstance(i2, int) or i1 == i2 \
                or not (0 <= i1 < len(voos)) or not (0 <= i2 < len(voos)):
            QtWidgets.QMessageBox.warning(
                self,
                "Voos insuficientes",
                "Cadastre ao menos dois voos diferentes no histórico (calcule os índices "
                "em cada voo) antes de comparar.",
            )
            return

        voo1, voo2 = voos[i1], voos[i2]
        indice = self.combo_indice_rel.currentData() or "vari"
        cam1 = self._camada_cache(voo1, indice)
        cam2 = self._camada_cache(voo2, indice)
        if cam1 is None or cam2 is None:
            QtWidgets.QMessageBox.warning(
                self,
                "Mapas de calor ausentes",
                "Para comparar os voos com mapas, gere o mapa de calor do índice {} em cada "
                "voo:\n\n1. Abra o ortomosaico de cada voo no QGIS;\n"
                "2. Ajuste a data do voo e clique em 'Gerar Mapa de Calor';\n"
                "3. Volte aqui e compare.\n\n"
                "Os mapas ficam guardados na sessão enquanto o QGIS estiver aberto.".format(
                    ROTULOS_INDICES.get(indice, indice.upper())
                ),
            )
            return

        pasta = self._pasta_destino("pasta de destino do relatório comparativo")
        if not pasta:
            return
        formato = self.combo_formato_rel.currentData() or "png"

        self._set_status("Status: montando o relatório comparativo entre os voos...")
        QtWidgets.QApplication.processEvents()
        try:
            arquivos = gerar_relatorio_comparativo(
                cam1, cam2, self._extensao_tupla(cam1), [voo1, voo2], pasta, formato=formato
            )
        except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
            self._set_status("Status: falha ao gerar o relatório comparativo.")
            QtWidgets.QMessageBox.critical(
                self,
                "Erro no Relatório Comparativo",
                "Não foi possível gerar o comparativo entre os voos:\n{}".format(exc),
            )
            return

        self._pos_sucesso(arquivos, formato, pasta, "Relatório Comparativo gerado")

    # ------------------------------------------------------------------
    # (c) Relatório de vegetação
    # ------------------------------------------------------------------
    def exportar_relatorio(self):
        indice = self.combo_indice_rel.currentData() or "vari"
        camada = self.ultimos_mapas.get(indice)
        if camada is None:
            QtWidgets.QMessageBox.warning(
                self,
                "Mapa de calor necessário",
                "Gere primeiro o mapa de calor do índice {} (botão 'Gerar Mapa de Calor'). "
                "O relatório usa esse raster como mapa.".format(
                    ROTULOS_INDICES.get(indice, indice.upper())
                ),
            )
            return

        pasta = self._pasta_destino("pasta de destino do relatório de vegetação")
        if not pasta:
            return
        formato = self.combo_formato_rel.currentData() or "png"

        raster_nome = self.dlg.combo_camadas.currentText()
        if raster_nome == "Nenhum raster aberto no projeto":
            raster_nome = "ortomosaico_rgb_drone.tif"

        self._set_status("Status: montando o relatório de vegetação...")
        QtWidgets.QApplication.processEvents()
        try:
            # CRS do ortomosaico de origem (ex.: EPSG:31982) — o mapa de
            # calor herda o mesmo, mas a origem é a referência do carimbo.
            raster_origem = self._raster_indices(silencioso=True)
            crs_authid = None
            if raster_origem is not None and raster_origem.crs().isValid():
                crs_authid = raster_origem.crs().authid()

            # estatisticas_indices guarda o dict COMPLETO de
            # estatisticas_completas_indice(); o relatório espera o dict
            # plano (mín/máx/média/desvio/mediana) em "estatisticas".
            dados_completos = self.estatisticas_indices.get(indice) or {}

            arquivos = gerar_relatorio_vegetacao(
                camada_mapa=camada,
                extent=self._extensao_tupla(camada),
                indice=indice,
                media_indice=self.medias_indices.get(indice),
                medias_indices=dict(self.medias_indices),
                talhao=self.dlg.txt_talha.text().strip(),
                raster_nome=raster_nome,
                data_voo=self.dlg.date_voo.date().toString("yyyy-MM-dd"),
                pasta_saida=pasta,
                formato=formato,
                crs_authid=crs_authid,
                estatisticas=(dados_completos or {}).get("estatisticas"),
                faixas_vigor=self.faixas_por_indice.get(indice, []),
                area_total_ha=self.area_total_ha,
                cultura=self._cultura_escolhida(),
                estagio_cultural=self._estagio_escolhido(),
            )
        except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
            self._set_status("Status: falha ao exportar o relatório de vegetação.")
            QtWidgets.QMessageBox.critical(
                self,
                "Erro na Exportação",
                "Não foi possível exportar o relatório de vegetação:\n{}".format(exc),
            )
            return

        self._pos_sucesso(arquivos, formato, pasta, "Relatório de Vegetação gerado")

    def _pos_sucesso(self, arquivos, formato, pasta, titulo):
        self._set_status(
            "Status: {} arquivo(s) exportado(s) em {}.".format(len(arquivos), pasta)
        )
        QtWidgets.QMessageBox.information(
            self,
            titulo,
            "{} arquivo(s) exportado(s) em {}:\n\n{}".format(
                len(arquivos), formato.upper(), "\n".join(arquivos)
            ),
        )

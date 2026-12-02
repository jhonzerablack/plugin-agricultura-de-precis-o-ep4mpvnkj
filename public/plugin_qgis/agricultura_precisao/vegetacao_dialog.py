# -*- coding: utf-8 -*-
"""
Seção "Mapas de Calor, Comparação de Voos e Relatórios" (v1.4.0) da aba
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
   Vegetação" do índice escolhido, via relatorio_vegetacao.py, com caixa
   de diagnóstico colorida e zona crítica vermelha semitransparente
   desenhada sobre o mapa (v1.3.1).

4. COMPARTILHAR PDF (v1.3.1) — envia o PDF gerado ao Painel Web (rede.py)
   e devolve um link público (rota GET /backend/v1/plugin-compartilhamentos/
   {id}/pdf) para abrir/baixar o relatório no navegador.

5. SAÍDAS VETORIAIS (v1.4.0) — poligoniza as áreas afetada/não afetada do
   mapa de calor (poligonizacao.py), gera as linhas operacionais de
   plantio/pulverização (linhas_operacionais.py) e detecta possíveis
   plantas daninhas (plantas_daninhas.py). Os totais (ha, nº de polígonos,
   espaçamento) vão para o carimbo do PDF de vegetação via o agregador
   saidas_vetoriais.
"""

import os

import numpy as np
from qgis.PyQt import QtWidgets
from qgis.core import QgsProject, QgsRasterLayer

from .camadas_resultado import nova_pasta_execucao, pasta_resultados
from .camadas_vivas import camada_viva
from .estatisticas_vegetacao import estatisticas_completas_indice
from .historico import listar_voos, registrar_voo, rotulo_voo
from .linhas_operacionais import gerar_linhas_operacionais
from .mapa_calor import (
    ROTULOS_INDICES,
    gerar_mapas_calor as gerar_mapas,
    gerar_zona_critica,
    ler_array_indice,
    recriar_mapa_de_array,
)
from .plantas_daninhas import detectar_daninhas
from .poligonizacao import poligonizar_areas
from .qt_compat import (
    BOTAO_CANCELAR,
    BOTAO_OK,
    POLICY_INSERIR_NO_TOPO,
    RESULTADO_ACEITO,
    executar_dialogo,
    registrar_erro,
)
from .rede import BASE_URL_PADRAO, enviar_arquivo
from .relatorio_vegetacao import (
    gerar_relatorio_comparativo,
    gerar_relatorio_vegetacao,
)

MAX_MAPAS_EM_CACHE = 10


def _data_curta(voo):
    """Data do voo em formato curto para as mensagens (yyyy-mm-dd)."""
    try:
        return str(voo.get("data_voo", "?"))
    except Exception:
        return "?"

# Culturas sugeridas no diálogo (texto livre no campo, com sugestões).
CULTURAS_SUGERIDAS = ["Soja", "Milho", "Café", "Cana-de-açúcar", "Algodão", "Feijão", "Trigo"]
ESTAGIOS_CULTURA = ["Inicial", "Desenvolvimento", "Pleno", "Final"]


class SecaoVegetacao(QtWidgets.QWidget):
    """Seção 4 da aba Índices de Vegetação (v1.3.0)."""

    def __init__(self, dlg, parent=None):
        super(SecaoVegetacao, self).__init__(parent)
        self.dlg = dlg
        # Mapas de calor gerados na sessão, por voo (talha + data) — alimenta
        # a comparação entre voos. Cada entrada guarda as camadas raster E os
        # dados do voo (arrays dos índices, extensão e CRS): com os dados
        # guardados, o comparativo é regenerado mesmo depois de o QGIS
        # destruir as camadas antigas (fechadas, removidas ou projeto
        # recarregado) — sem o erro "wrapped C/C++ object has been deleted".
        self.historico_mapas = []
        # Extensão e CRS do último mapa gerado (fallback do comparativo)
        self.ultima_extent = None
        self.ultimo_authid = ""
        # Última geração: {chave_indice: camada_raster} e médias normalizadas
        self.ultimos_mapas = {}
        self.medias_indices = {}
        # Estatísticas completas por índice (média/mín/máx/desvio + % e ha
        # por faixa de vigor) — alimentam o relatório de vegetação
        self.estatisticas_indices = {}
        self.faixas_por_indice = {}
        self.area_total_ha = None
        # Últimos arquivos exportados (alimenta "Compartilhar PDF")
        self.ultimos_arquivos = []
        # Zona crítica vermelha semitransparente (v1.3.1) da última geração
        self.zona_critica = None
        self.ultima_extent = None
        self.ultimo_authid = ""
        # Saídas vetoriais (v1.4.0) — agregador repassado ao PDF:
        # {"poligonizacao": {...}, "linhas": {...}, "daninhas": {...}}
        self.saidas_vetoriais = None
        self.ultima_poligonizacao = {}
        self._montar_ui()
        self._pre_selecionar_cultura()
        self.atualizar_voos()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def _montar_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        caixa = QtWidgets.QGroupBox("4. Mapas de Calor, Comparação de Voos e Relatórios (v1.4.0)")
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

        # Saídas vetoriais (v1.4.0) ------------------------------------
        self.btn_poligonizar = QtWidgets.QPushButton("Poligonizar Áreas")
        self.btn_poligonizar.setToolTip(
            "Vetoriza as classes afetada/não afetada do mapa de calor "
            "(polígonos com área em ha por feição)."
        )
        self.btn_poligonizar.setStyleSheet(
            "padding: 6px; background-color: #388e3c; color: white;"
        )
        self.btn_poligonizar.clicked.connect(self.poligonizar_agora)

        self.btn_linhas = QtWidgets.QPushButton("Linhas Operacionais")
        self.btn_linhas.setToolTip(
            "Gera as linhas de plantio e de pulverização sobre o talhão "
            "(espaçamento e bordadura em metros, informados antes de gerar; "
            "as linhas de plantio seguem o relevo quando há MDE no projeto)."
        )
        self.btn_linhas.setStyleSheet(
            "padding: 6px; background-color: #00695c; color: white;"
        )
        self.btn_linhas.clicked.connect(self.gerar_linhas_agora)

        self.btn_daninhas = QtWidgets.QPushButton("Plantas Daninhas")
        self.btn_daninhas.setToolTip(
            "Detecta manchas anômalas no mapa de calor (possíveis plantas "
            "daninhas) e cria a camada de vistoria pontual."
        )
        self.btn_daninhas.setStyleSheet(
            "padding: 6px; background-color: #ef6c00; color: white;"
        )
        self.btn_daninhas.clicked.connect(self.detectar_daninhas_agora)

        linha_vetorial = QtWidgets.QHBoxLayout()
        linha_vetorial.addWidget(self.btn_poligonizar, 1)
        linha_vetorial.addWidget(self.btn_linhas, 1)
        linha_vetorial.addWidget(self.btn_daninhas, 1)
        form.addRow("Saídas vetoriais (polígonos, linhas e daninhas):", linha_vetorial)

        # (b) Comparar voos (v1.4.0: 2 ou mais voos, por caixas de seleção)
        self.chk_voos = {}
        self.area_voos = QtWidgets.QVBoxLayout()
        self.area_voos.setContentsMargins(0, 0, 0, 0)
        painel_voos = QtWidgets.QWidget()
        painel_voos.setLayout(self.area_voos)
        self.btn_atualizar_voos = QtWidgets.QPushButton("Atualizar Voos")
        self.btn_atualizar_voos.clicked.connect(self.atualizar_voos)

        linha_voos = QtWidgets.QHBoxLayout()
        linha_voos.addWidget(painel_voos, 1)
        linha_voos.addWidget(self.btn_atualizar_voos)
        form.addRow(
            "Voos a comparar (marque 2 ou mais, do mais antigo ao mais recente):",
            linha_voos,
        )

        self.btn_comparar = QtWidgets.QPushButton(
            "Comparar Voos Selecionados (Série Temporal)"
        )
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

        self.btn_compartilhar = QtWidgets.QPushButton("Compartilhar PDF")
        self.btn_compartilhar.setToolTip(
            "Envia o último PDF gerado ao Painel Web e copia um link público "
            "para abrir o relatório no navegador."
        )
        self.btn_compartilhar.setStyleSheet(
            "font-weight: bold; padding: 6px; background-color: #6d28d9; color: white;"
        )
        self.btn_compartilhar.clicked.connect(self.compartilhar_pdf)

        linha_rel = QtWidgets.QHBoxLayout()
        linha_rel.addWidget(QtWidgets.QLabel("Índice:"))
        linha_rel.addWidget(self.combo_indice_rel)
        linha_rel.addWidget(QtWidgets.QLabel("Formato:"))
        linha_rel.addWidget(self.combo_formato_rel)
        linha_rel.addWidget(self.btn_relatorio, 1)
        form.addRow("Relatório de Vegetação:", linha_rel)

        linha_compartilhar = QtWidgets.QHBoxLayout()
        linha_compartilhar.addWidget(self.btn_compartilhar, 1)
        form.addRow("", linha_compartilhar)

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
            registrar_erro("Falha ao gerar o mapa de calor", exc)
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

        # Dados do último voo: fallback do comparativo quando um voo não tem
        # dados próprios no cache (extensão + CRS de origem do ortomosaico).
        try:
            authid_atual = raster.crs().authid() if raster.crs().isValid() else ""
        except Exception:
            authid_atual = ""

        # Zona crítica vermelha semitransparente (v1.3.1) sobre o mapa de
        # calor, para o PRIMEIRO índice marcado — falha aqui não derruba
        # o mapa (é melhor-esforço).
        self.zona_critica = None
        if camadas and marcados:
            chave_zona = marcados[0]
            zona, _gpkg, erro_zona = gerar_zona_critica(
                valores.get(chave_zona), extent_tupla, pasta, authid=authid_atual
            )
            if zona is None and erro_zona:
                erros.append("Zona crítica: {}".format(erro_zona))
            else:
                self.zona_critica = zona

        if self.ultimos_mapas:
            talha = self.dlg.txt_talha.text().strip() or "Talhão sem nome"
            data_voo = self.dlg.date_voo.date().toString("yyyy-MM-dd")
            self.historico_mapas = [
                e for e in self.historico_mapas
                if not (e["talha"] == talha and e["data_voo"] == data_voo)
            ]
            self.historico_mapas.insert(
                0,
                {
                    "talha": talha,
                    "data_voo": data_voo,
                    "camadas": dict(self.ultimos_mapas),
                    "arrays": {
                        chave: valores.get(chave) for chave in marcados
                    },
                    "extent": extent_tupla,
                    "authid": authid_atual,
                },
            )
            self.historico_mapas = self.historico_mapas[:MAX_MAPAS_EM_CACHE]

        self.ultima_extent = extent_tupla
        self.ultimo_authid = authid_atual

        if camadas:
            texto_zona = " com zona crítica destacada" if self.zona_critica is not None else ""
            self._set_status(
                "Status: {} mapa(s) de calor gerado(s) em {}{}.".format(
                    len(camadas), pasta, texto_zona
                )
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
        """Preenche as caixas de seleção de voos (2+ selecionáveis — v1.4.0)."""
        voos = listar_voos()
        # Limpa a lista anterior (widgets removidos junto com o layout)
        while self.area_voos.count():
            item = self.area_voos.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.chk_voos = {}

        if len(voos) < 2:
            aviso = QtWidgets.QLabel(
                "Cadastre ao menos dois voos (gere o mapa de calor ou calcule "
                "os índices em cada voo) para comparar."
            )
            aviso.setWordWrap(True)
            self.area_voos.addWidget(aviso)
            self.btn_comparar.setEnabled(False)
            return
        self.btn_comparar.setEnabled(True)
        for i, voo in enumerate(voos):
            chk = QtWidgets.QCheckBox(rotulo_voo(voo))
            # Os dois voos mais recentes já vêm marcados (comparação imediata)
            chk.setChecked(i >= len(voos) - 2)
            self.chk_voos[i] = chk
            self.area_voos.addWidget(chk)

    def _voos_selecionados(self):
        """Índices dos voos marcados (ordem do histórico, mais antigo primeiro)."""
        return sorted(
            i for i, chk in self.chk_voos.items() if chk is not None and chk.isChecked()
        )

    def _entrada_cache(self, voo):
        """Entrada do cache de mapas do voo (talha + data), se houver."""
        talha = str(voo.get("talha", ""))
        data = str(voo.get("data_voo", ""))
        for entrada in self.historico_mapas:
            if entrada["talha"] == talha and entrada["data_voo"] == data:
                return entrada
        return None

    def _camada_cache(self, voo, indice):
        """Mapa de calor do índice gerado para o voo (talha+data), se houver."""
        entrada = self._entrada_cache(voo)
        if entrada is None:
            return None
        return entrada["camadas"].get(indice)

    def _mapa_comparativo(self, voo, indice, pasta_execucao):
        """Mapa de calor do índice do voo, pronto para o comparativo.

        Nunca deixa escapar o erro do Qt ("wrapped C/C++ object of type
        QgsRasterLayer has been deleted"):
        1. camada do cache viva → usa direto (nada é recalculado);
        2. camada morta/ausente, mas os VALORES do índice guardados no
           cache → regrava o GeoTIFF a partir do array guardado e recarrega
           (sem tocar no ortomosaico de origem);
        3. sem camada e sem valores suficientes → None + aviso amigável
           pedindo para gerar o mapa de calor daquele voo de novo.

        Retorna (camada|None, aviso|None).
        """
        indice = str(indice or "vari")
        rotulo = ROTULOS_INDICES.get(indice, indice.upper())
        entrada = self._entrada_cache(voo)

        # 1) Camada do cache viva: caminho feliz, nada é recalculado
        camada = (entrada or {}).get("camadas", {}).get(indice)
        if camada_viva(camada):
            return camada, None

        # 2) Camada morta (ou nunca gerada): tenta regenerar do array guardado
        arrays = (entrada or {}).get("arrays") or {}
        array = arrays.get(indice)
        if array is not None:
            extent = entrada.get("extent") or self.ultima_extent
            authid = entrada.get("authid") or self.ultimo_authid
            nova, erro = recriar_mapa_de_array(
                indice, array, extent, pasta_execucao, authid=authid
            )
            if nova is not None:
                entrada.setdefault("camadas", {})[indice] = nova
                return nova, None
            return None, erro or (
                "não foi possível regenerar o mapa do índice {} a partir dos "
                "dados guardados".format(rotulo)
            )

        # 3) Sem dados suficientes: aviso claro em português
        if entrada is None:
            return None, (
                "o voo de {} (talhão {}) não tem mapa de calor guardado nesta "
                "sessão — gere o mapa de calor do índice {} nesse voo antes de "
                "comparar".format(
                    voo.get("data_voo", "?"),
                    voo.get("talha", "Talhão sem nome"),
                    rotulo,
                )
            )
        return None, (
            "os dados do índice {} do voo de {} não estão mais disponíveis — "
            "gere o mapa de calor desse voo de novo para comparar".format(
                rotulo, voo.get("data_voo", "?")
            )
        )

    # ------------------------------------------------------------------
    # (b) Comparar voos (2 ou mais — v1.4.0)
    # ------------------------------------------------------------------
    def comparar_voos(self):
        voos = listar_voos()
        if not voos:
            QtWidgets.QMessageBox.information(
                self,
                "Nenhum voo registrado nesta sessão",
                "Nenhum voo registrado nesta sessão — gere um mapa de calor "
                "primeiro.\n\nPara comparar voos:\n\n"
                "1. Abra o ortomosaico de cada voo no QGIS;\n"
                "2. Ajuste a data do voo e o talhão;\n"
                "3. Clique em 'Gerar Mapa de Calor' (ou calcule os índices) em "
                "CADA voo;\n"
                "4. Volte aqui, clique em 'Atualizar Voos', marque os voos e "
                "compare.",
            )
            return

        marcados = self._voos_selecionados()
        if len(marcados) < 2:
            QtWidgets.QMessageBox.warning(
                self,
                "Voos insuficientes para comparar",
                "Marque ao menos DOIS voos na lista (a partir da v1.4.0 é "
                "possível comparar 3 ou mais voos de uma vez).\n\nNo momento "
                "há {} voo(s) no histórico e {} marcado(s).".format(
                    len(voos), len(marcados)
                ),
            )
            return

        selecionados = [voos[i] for i in marcados]
        indice = self.combo_indice_rel.currentData() or "vari"

        # Pasta antes dos mapas: se o usuário cancelar, nada é regenerado
        pasta = self._pasta_destino("pasta de destino do relatório comparativo")
        if not pasta:
            return
        pasta_execucao = nova_pasta_execucao()
        formato = self.combo_formato_rel.currentData() or "png"

        self._set_status(
            "Status: verificando os mapas de calor dos {} voos "
            "selecionados...".format(len(selecionados))
        )
        QtWidgets.QApplication.processEvents()

        avisos = []
        camadas_voos = []
        voos_ok = []
        for posicao, voo in enumerate(selecionados, 1):
            camada, aviso = self._mapa_comparativo(voo, indice, pasta_execucao)
            if aviso:
                avisos.append(
                    "Voo {} ({}): {}".format(posicao, _data_curta(voo), aviso)
                )
            if camada is not None:
                camadas_voos.append(camada)
                voos_ok.append(voo)

        if len(camadas_voos) < 2:
            self._set_status("Status: falha ao gerar o relatório comparativo.")
            QtWidgets.QMessageBox.warning(
                self,
                "Mapas de calor indisponíveis",
                "Não foi possível montar o comparativo do índice {}:\n\n{}".format(
                    ROTULOS_INDICES.get(indice, indice.upper()),
                    "\n\n".join(avisos) or "Gere o mapa de calor do índice em cada voo.",
                ),
            )
            return

        # Extensão comum aos quadros: a do primeiro voo COM mapa disponível
        # (mesmo talhão); sem tocar na camada morta — usa a guardada no cache.
        extent = self.ultima_extent
        for voo in voos_ok:
            entrada = self._entrada_cache(voo) or {}
            if entrada.get("extent") is not None:
                extent = entrada.get("extent")
                break
        if extent is None and camadas_voos and camada_viva(camadas_voos[0]):
            try:
                extent = self._extensao_tupla(camadas_voos[0])
            except Exception:
                extent = None
        if extent is None:
            self._set_status("Status: falha ao gerar o relatório comparativo.")
            QtWidgets.QMessageBox.warning(
                self,
                "Extensão do voo indisponível",
                "Não foi possível determinar a extensão geográfica dos voos para "
                "o comparativo.\n\nGere o mapa de calor de um dos voos novamente "
                "(botão 'Gerar Mapa de Calor') e tente de novo.",
            )
            return

        authid = None
        for voo in voos_ok:
            entrada = self._entrada_cache(voo) or {}
            if entrada.get("authid"):
                authid = entrada.get("authid")
                break
        authid = authid or self.ultimo_authid or None

        # O relatório comparativo também regenera mapas de camadas mortas —
        # para isso ele precisa dos dados guardados no cache da sessão
        # (arrays/extent/authid) junto dos registros dos voos.
        for voo in voos_ok:
            entrada = self._entrada_cache(voo) or {}
            voo["arrays"] = entrada.get("arrays") or {}
            voo["extent"] = entrada.get("extent") or self.ultima_extent
            voo["authid"] = entrada.get("authid") or self.ultimo_authid

        # Tendência histórica (v1.4.0): TODOS os voos do talhão registrados
        # na sessão (mesmo os não marcados), alimentando o bloco de tendência
        # do PDF comparativo.
        talhao = str(voos_ok[0].get("talha", ""))
        voos_sessao = [
            v for v in voos if str(v.get("talha", "")) == talhao
        ] or list(voos_ok)

        self._set_status("Status: montando o relatório comparativo entre os voos...")
        QtWidgets.QApplication.processEvents()
        try:
            arquivos = gerar_relatorio_comparativo(
                camadas_voos, extent, voos_ok, pasta,
                formato=formato, crs_authid=authid, indice=indice,
                voos_sessao=voos_sessao,
            )
        except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
            registrar_erro("Falha no relatório comparativo", exc)
            self._set_status("Status: falha ao gerar o relatório comparativo.")
            QtWidgets.QMessageBox.critical(
                self,
                "Erro no Relatório Comparativo",
                "Não foi possível gerar o comparativo entre os voos:\n{}\n\n"
                "Se o problema persistir, gere o mapa de calor dos voos "
                "novamente e compare de novo.".format(exc),
            )
            return

        self._pos_sucesso(arquivos, formato, pasta, "Relatório Comparativo gerado")

    # ------------------------------------------------------------------
    # (c) Relatório de vegetação
    # ------------------------------------------------------------------
    def exportar_relatorio(self):
        indice = self.combo_indice_rel.currentData() or "vari"
        camada = self.ultimos_mapas.get(indice)
        if not camada_viva(camada):
            # Camada ausente OU destruída pelo QGIS (fechada/removida/projeto
            # recarregado): tenta regenerar do array guardado no cache da
            # sessão antes de pedir para o usuário refazer o mapa.
            entrada = self._entrada_cache(
                {"talha": self.dlg.txt_talha.text().strip() or "Talhão sem nome",
                 "data_voo": self.dlg.date_voo.date().toString("yyyy-MM-dd")}
            )
            arrays = (entrada or {}).get("arrays") or {}
            array = arrays.get(indice)
            if array is not None:
                pasta_exec = nova_pasta_execucao()
                nova, erro = recriar_mapa_de_array(
                    indice, array,
                    (entrada or {}).get("extent") or self.ultima_extent,
                    pasta_exec,
                    authid=(entrada or {}).get("authid") or self.ultimo_authid,
                )
                if nova is not None:
                    camada = nova
                    self.ultimos_mapas[indice] = nova
                    QtWidgets.QMessageBox.information(
                        self,
                        "Mapa de calor regenerado",
                        "A camada do mapa de calor do índice {} não estava mais "
                        "disponível (fechada ou removida do projeto). O mapa foi "
                        "regenerado a partir dos dados guardados nesta sessão.".format(
                            ROTULOS_INDICES.get(indice, indice.upper())
                        ),
                    )
            if not camada_viva(camada):
                QtWidgets.QMessageBox.warning(
                    self,
                    "Mapa de calor necessário",
                    "O mapa de calor do índice {} não está mais disponível nesta "
                    "sessão.\n\nGere o mapa de calor novamente (botão 'Gerar Mapa "
                    "de Calor') — o relatório usa esse raster como mapa.".format(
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
                camada_zona=self.zona_critica,
                cultura=self._cultura_escolhida(),
                estagio_cultural=self._estagio_escolhido(),
                cultura_cadastrada=self._cultura_cadastrada(),
                nodata_percentual=self._nodata_percentual(indice),
                totais_poligonizacao=self._totais_poligonizacao(),
                saidas_vetoriais=self.saidas_vetoriais,
            )
        except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
            registrar_erro("Falha ao exportar o relatório de vegetação", exc)
            self._set_status("Status: falha ao exportar o relatório de vegetação.")
            QtWidgets.QMessageBox.critical(
                self,
                "Erro na Exportação",
                "Não foi possível exportar o relatório de vegetação:\n{}".format(exc),
            )
            return

        self._pos_sucesso(arquivos, formato, pasta, "Relatório de Vegetação gerado")

    # ------------------------------------------------------------------
    # Saídas vetoriais (v1.4.0)
    # ------------------------------------------------------------------
    def _dados_indice_atual(self, indice):
        """(array, extent, authid) do índice do voo atual, do cache da sessão."""
        entrada = self._entrada_cache(
            {"talha": self.dlg.txt_talha.text().strip() or "Talhão sem nome",
             "data_voo": self.dlg.date_voo.date().toString("yyyy-MM-dd")}
        ) or {}
        arrays = entrada.get("arrays") or {}
        array = arrays.get(indice)
        extent = entrada.get("extent") or self.ultima_extent
        authid = entrada.get("authid") or self.ultimo_authid or ""
        return array, extent, authid

    def _preparar_vetorial(self, titulo, exige_array=True):
        """Valida índice/extensão e devolve (indice, array, extent, authid, pasta)."""
        indice = self.combo_indice_rel.currentData() or "vari"
        array, extent, authid = self._dados_indice_atual(indice)
        if exige_array and array is None:
            QtWidgets.QMessageBox.warning(
                self,
                "Mapa de calor necessário",
                "Gere o mapa de calor do índice {} neste voo antes de {} — a "
                "análise usa os valores do índice guardados na sessão.".format(
                    ROTULOS_INDICES.get(indice, indice.upper()), titulo
                ),
            )
            return None
        if extent is None:
            QtWidgets.QMessageBox.warning(
                self,
                "Extensão indisponível",
                "Sem a extensão geográfica do voo — gere o mapa de calor antes "
                "de {}.".format(titulo),
            )
            return None
        pasta_execucao = nova_pasta_execucao()
        return indice, array, extent, authid, pasta_execucao

    def _adicionar_camada_ao_projeto(self, camada):
        """Registra a camada de resultado no projeto (idempotente)."""
        if camada is None:
            return
        try:
            if QgsProject.instance().mapLayersByName(camada.name()):
                return
        except Exception:
            pass
        try:
            QgsProject.instance().addMapLayer(camada, True)
        except Exception:
            pass

    def _registrar_saidas(self, poligonizacao=None, linhas=None, daninhas=None):
        """Atualiza o agregador saidas_vetoriais repassado ao PDF."""
        saidas = dict(self.saidas_vetoriais or {})
        if poligonizacao is not None:
            saidas["poligonizacao"] = poligonizacao
        if linhas is not None:
            saidas["linhas"] = linhas
        if daninhas is not None:
            saidas["daninhas"] = daninhas
        self.saidas_vetoriais = saidas or None

    def poligonizar_agora(self):
        preparado = self._preparar_vetorial("poligonizar as áreas")
        if preparado is None:
            return
        indice, array, extent, authid, pasta_execucao = preparado
        self._set_status("Status: poligonizando as áreas afetada/não afetada...")
        QtWidgets.QApplication.processEvents()
        try:
            resultado, erros = poligonizar_areas(
                array, extent, pasta_execucao, authid=authid
            )
        except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
            registrar_erro("Falha ao poligonizar as áreas", exc)
            self._set_status("Status: falha ao poligonizar as áreas.")
            QtWidgets.QMessageBox.critical(
                self, "Erro na Poligonização",
                "Não foi possível poligonizar as áreas:\n{}".format(exc),
            )
            return
        self.ultima_poligonizacao = resultado or {}
        afetada = resultado.get("afetada") or (None, None)
        nao_afetada = resultado.get("nao_afetada") or (None, None)
        n_poly = 0
        for camada, _total in (afetada, nao_afetada):
            if camada is None:
                continue
            self._adicionar_camada_ao_projeto(camada)
            try:
                n_poly += int(camada.featureCount())
            except Exception:
                pass
        self._registrar_saidas(poligonizacao={
            "afetada_ha": afetada[1],
            "nao_afetada_ha": nao_afetada[1],
            "n_poligonos": n_poly or None,
        })
        texto_afetada = (
            "{:.2f} ha".format(float(afetada[1])) if afetada[1] is not None else "—"
        )
        texto_nao = (
            "{:.2f} ha".format(float(nao_afetada[1]))
            if nao_afetada[1] is not None else "—"
        )
        if erros:
            self._set_status("Status: poligonização concluída com avisos.")
            QtWidgets.QMessageBox.warning(
                self, "Poligonização (gerada com avisos)",
                "Avisos:\n- {}".format("\n- ".join(erros)),
            )
        elif n_poly:
            self._set_status(
                "Status: {} polígono(s) criado(s) (afetada: {}; não afetada: {}).".format(
                    n_poly, texto_afetada, texto_nao
                )
            )
            QtWidgets.QMessageBox.information(
                self, "Poligonização concluída",
                "Camadas de polígonos adicionadas ao projeto.\n\n"
                "Área afetada: {}\nÁrea não afetada: {}\n\nOs totais entram no "
                "carimbo do próximo relatório de vegetação.".format(
                    texto_afetada, texto_nao
                ),
            )
        else:
            self._set_status("Status: nenhuma área poligonizada (sem pixels nas classes).")
            QtWidgets.QMessageBox.information(
                self, "Poligonização",
                "Nenhuma área foi poligonizada — o mapa de calor não tem pixels "
                "válidos nas classes afetada/não afetada.",
            )

    def gerar_linhas_agora(self):
        preparado = self._preparar_vetorial(
            "gerar as linhas operacionais", exige_array=False
        )
        if preparado is None:
            return
        _indice, _array, extent, authid, pasta_execucao = preparado

        # Parâmetros do usuário (QtWidgets.QDialog em vez de QInputDialog:
        # três valores de uma vez, com validação).
        caixa = QtWidgets.QDialog(self)
        caixa.setWindowTitle("Linhas Operacionais")
        forma = QtWidgets.QFormLayout(caixa)

        spin_passo = QtWidgets.QDoubleSpinBox()
        spin_passo.setRange(0.1, 20.0)
        spin_passo.setDecimals(2)
        spin_passo.setValue(0.5)
        spin_passo.setSuffix(" m")
        forma.addRow("Espaçamento entre linhas de plantio (metros):", spin_passo)

        spin_bordadura = QtWidgets.QDoubleSpinBox()
        spin_bordadura.setRange(0.0, 50.0)
        spin_bordadura.setDecimals(1)
        spin_bordadura.setValue(3.0)
        spin_bordadura.setSuffix(" m")
        forma.addRow("Bordadura sem plantio nas margens (metros):", spin_bordadura)

        # MDE opcional: curva as linhas de plantio conforme o relevo.
        combo_mde = QtWidgets.QComboBox()
        combo_mde.addItem("Sem MDE — linhas retas", None)
        for cam in QgsProject.instance().mapLayers().values():
            if isinstance(cam, QgsRasterLayer) and cam.isValid() and cam.bandCount() == 1:
                combo_mde.addItem("{} (seguir o relevo)".format(cam.name()), cam.id())
        forma.addRow("MDE para seguir o nível do terreno (opcional):", combo_mde)

        botoes = QtWidgets.QDialogButtonBox(BOTAO_OK | BOTAO_CANCELAR)
        botoes.accepted.connect(caixa.accept)
        botoes.rejected.connect(caixa.reject)
        forma.addRow(botoes)
        if executar_dialogo(caixa) != RESULTADO_ACEITO:
            return
        passo = float(spin_passo.value())
        bordadura = float(spin_bordadura.value())
        camada_mde = QgsProject.instance().mapLayer(combo_mde.currentData() or "")

        self._set_status("Status: gerando as linhas de plantio e pulverização...")
        QtWidgets.QApplication.processEvents()
        try:
            resultado, erros = gerar_linhas_operacionais(
                extent, pasta_execucao, authid=authid,
                espacamento_m=passo, angulo_graus=90.0,
                bordadura_m=bordadura, camada_mde=camada_mde,
            )
        except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
            registrar_erro("Falha ao gerar linhas operacionais", exc)
            self._set_status("Status: falha ao gerar as linhas operacionais.")
            QtWidgets.QMessageBox.critical(
                self, "Erro nas Linhas Operacionais",
                "Não foi possível gerar as linhas de plantio/pulverização — "
                "verifique a extensão da talha e o espaçamento informado.\n"
                "Detalhe técnico: {}".format(exc),
            )
            return

        # Registra as camadas válidas no projeto (depois do gpkg fechado).
        camadas = []
        n_linhas = 0
        comprimento_total = 0.0
        for chave in ("plantio", "pulverizacao"):
            saida = (resultado or {}).get(chave) or {}
            camada = saida.get("camada")
            if camada is None:
                continue
            self._adicionar_camada_ao_projeto(camada)
            camadas.append(camada)
            n_linhas += int(saida.get("n") or 0)
            comprimento_total += float(saida.get("comprimento_m") or 0.0)

        self._registrar_saidas(linhas={
            "quantidade": n_linhas or None,
            "espacamento_m": passo,
            "bordadura_m": bordadura,
            "comprimento_total_m": round(comprimento_total, 1) or None,
            "classes": ["Plantio", "Pulverização"],
        })

        texto_total = "Comprimento total das linhas: {:.0f} m ({:.2f} km).".format(
            comprimento_total, comprimento_total / 1000.0
        ) if comprimento_total > 0 else ""
        if not camadas:
            self._set_status("Status: falha ao gerar as linhas operacionais.")
            QtWidgets.QMessageBox.warning(
                self, "Linhas Operacionais",
                "As linhas não puderam ser geradas:\n- {}\n\nDica: confira os "
                "números do diagnóstico acima — extensão e área útil após a "
                "bordadura, espaçamento e quantas linhas foram varridas "
                "(a bordadura não pode consumir toda a área).".format(
                    "\n- ".join(erros) or "erro desconhecido"
                ),
            )
        elif erros:
            self._set_status("Status: linhas operacionais geradas com avisos.")
            QtWidgets.QMessageBox.warning(
                self, "Linhas Operacionais (geradas com avisos)",
                "{} linha(s) criada(s).{}{}\nAvisos:\n- {}".format(
                    n_linhas,
                    "\n" + texto_total if texto_total else "",
                    "\nSem MDE: as linhas ficaram retas (o MDE não foi encontrado "
                    "no projeto)." if camada_mde is None and not any(
                        "MDE" in e or "relevo" in e for e in erros
                    ) else "",
                    "\n- ".join(erros),
                ),
            )
        else:
            self._set_status(
                "Status: {} linha(s) criada(s) — plantio {:.2f} m e pulverização "
                "{:.2f} m; comprimento total {:.0f} m.".format(
                    n_linhas, passo, 12.0, comprimento_total
                )
            )
            QtWidgets.QMessageBox.information(
                self, "Linhas Operacionais geradas",
                "{} linha(s) adicionadas ao projeto (plantio {:.2f} m; "
                "pulverização 12,00 m).\n{}\n\nOs totais entram no carimbo do "
                "próximo relatório de vegetação.".format(
                    n_linhas, passo, texto_total
                ),
            )

    def detectar_daninhas_agora(self):
        preparado = self._preparar_vetorial("detectar plantas daninhas")
        if preparado is None:
            return
        indice, array, extent, authid, pasta_execucao = preparado
        self._set_status("Status: procurando manchas anômalas (possíveis daninhas)...")
        QtWidgets.QApplication.processEvents()
        try:
            camada, total_ha, aviso = detectar_daninhas(
                array, extent, pasta_execucao, authid=authid
            )
        except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
            registrar_erro("Falha na detecção de plantas daninhas", exc)
            self._set_status("Status: falha na detecção de plantas daninhas.")
            QtWidgets.QMessageBox.critical(
                self, "Erro na Detecção de Daninhas",
                "Não foi possível detectar as plantas daninhas — verifique se o "
                "mapa de calor do índice foi gerado nesta sessão e tente "
                "novamente.\nDetalhe técnico: {}".format(exc),
            )
            return
        if aviso:
            self._set_status("Status: falha na detecção de plantas daninhas.")
            QtWidgets.QMessageBox.warning(self, "Detecção de Daninhas", aviso)
            return
        if camada is None:
            self._set_status(
                "Status: nenhuma anomalia detectada para o índice {}.".format(
                    ROTULOS_INDICES.get(indice, indice.upper())
                )
            )
            QtWidgets.QMessageBox.information(
                self, "Detecção de Daninhas",
                "Nenhuma mancha anômala foi detectada no índice {} — não há "
                "indício de plantas daninhas nesta passagem.".format(
                    ROTULOS_INDICES.get(indice, indice.upper())
                ),
            )
            return
        self._adicionar_camada_ao_projeto(camada)
        n_poly = 0
        try:
            n_poly = int(camada.featureCount())
        except Exception:
            pass
        self._registrar_saidas(daninhas={
            "area_ha": total_ha,
            "n_poligonos": n_poly or None,
        })
        self._set_status(
            "Status: detecção concluída — {} mancha(s), {:.2f} ha.".format(
                n_poly, float(total_ha or 0.0)
            )
        )
        QtWidgets.QMessageBox.information(
            self, "Detecção de Daninhas concluída",
            "{} mancha(s) de possível planta daninha (total {:.2f} ha) "
            "adicionadas ao projeto. O total entra no carimbo do próximo "
            "relatório de vegetação.".format(n_poly, float(total_ha or 0.0)),
        )

    # ------------------------------------------------------------------
    # Cultura cadastrada / NoData (v1.4.0)
    # ------------------------------------------------------------------
    def _cultura_cadastrada(self):
        """Cultura registrada no cadastro do talhão, quando acessível.

        O cadastro de talhões vem do Painel Web; quando o diálogo pai o
        expõe (dict talhao → cultura ou campo texto/combo), é usado para
        pré-selecionar a cultura e para o aviso de divergência no PDF.
        """
        try:
            talhao = self.dlg.txt_talha.text().strip()
        except Exception:
            talhao = ""
        cadastros = getattr(self.dlg, "talhoes_cadastrados", None)
        if isinstance(cadastros, dict) and talhao and talhao in cadastros:
            dados = cadastros.get(talhao)
            cultura = None
            if isinstance(dados, dict):
                cultura = dados.get("cultura")
            elif isinstance(dados, str):
                cultura = dados
            if isinstance(cultura, str) and cultura.strip():
                return cultura.strip()
        for attr in ("combo_cultura_talhao", "txt_cultura_talhao"):
            campo = getattr(self.dlg, attr, None)
            if campo is None:
                continue
            try:
                texto = (
                    campo.currentText() if hasattr(campo, "currentText")
                    else campo.text()
                )
            except Exception:
                continue
            if isinstance(texto, str) and texto.strip():
                return texto.strip()
        return None

    def _pre_selecionar_cultura(self):
        """Pré-seleciona a cultura cadastrada do talhão no combo (v1.4.0)."""
        try:
            cadastrada = self._cultura_cadastrada()
            if not cadastrada:
                return
            idx = self.combo_cultura.findText(cadastrada)
            if idx >= 0:
                self.combo_cultura.setCurrentIndex(idx)
            else:
                self.combo_cultura.setEditText(cadastrada)
        except Exception:
            pass  # pré-seleção é melhor-esforço

    def _nodata_percentual(self, indice):
        """Percentual de pixels NoData do array do índice (v1.4.0)."""
        array, _extent, _authid = self._dados_indice_atual(indice)
        if array is None:
            return None
        try:
            arr = np.asarray(array, dtype=np.float32)
            if arr.size == 0:
                return None
            return float(
                np.count_nonzero(~np.isfinite(arr)) / arr.size * 100.0
            )
        except Exception:
            return None

    def _totais_poligonizacao(self):
        """Totais da última poligonização (dict p/ o carimbo do PDF)."""
        resultado = self.ultima_poligonizacao or {}
        if not resultado:
            return None
        afetada = (resultado.get("afetada") or (None, None))[1]
        nao_afetada = (resultado.get("nao_afetada") or (None, None))[1]
        if afetada is None and nao_afetada is None:
            return None
        return {"afetada_ha": afetada, "nao_afetada_ha": nao_afetada}

    # ------------------------------------------------------------------
    # (d) Compartilhar PDF no Painel Web (v1.3.1)
    # ------------------------------------------------------------------
    def _url_painel(self):
        """URL base do Painel Web (campo do diálogo pai, quando houver)."""
        campo = getattr(self.dlg, "txt_url_painel", None)
        if campo is not None:
            try:
                url = campo.text().strip()
                if url:
                    return url.rstrip("/")
            except Exception:
                pass
        return BASE_URL_PADRAO

    def compartilhar_pdf(self):
        """Envia o último PDF gerado ao Painel Web e devolve o link público."""
        pdfs = [
            a for a in (self.ultimos_arquivos or [])
            if str(a).lower().endswith(".pdf")
        ]
        if not pdfs:
            QtWidgets.QMessageBox.information(
                self,
                "Nenhum PDF para compartilhar",
                "Gere o relatório de vegetação em PDF primeiro (botão 'Exportar "
                "Relatório de Vegetação', formato PDF) e depois clique em "
                "'Compartilhar PDF'.",
            )
            return

        url_painel = self._url_painel()
        caminho_pdf = pdfs[0]

        self._set_status("Status: enviando o PDF ao Painel Web...")
        QtWidgets.QApplication.processEvents()
        resposta, erro = enviar_arquivo(
            url_painel + "/backend/v1/plugin-compartilhamentos",
            caminho_pdf,
            {
                "talhao": self.dlg.txt_talha.text().strip() or "Talhão sem nome",
                "data_voo": self.dlg.date_voo.date().toString("yyyy-MM-dd"),
                "indice": self.combo_indice_rel.currentData() or "vari",
                "cultura": self._cultura_escolhida() or "",
                "estagio": self._estagio_escolhido() or "",
                "nome_arquivo": os.path.basename(caminho_pdf),
            },
        )
        if erro:
            self._set_status("Status: falha ao compartilhar o PDF.")
            QtWidgets.QMessageBox.warning(
                self,
                "Falha ao compartilhar o PDF",
                "Não foi possível enviar o PDF ao Painel Web:\n\n{}".format(erro),
            )
            return

        rel_id = ""
        if isinstance(resposta, dict):
            rel_id = str(resposta.get("id") or resposta.get("data", {}).get("id") or "")
        if not rel_id:
            self._set_status("Status: o Painel não devolveu o link do relatório.")
            QtWidgets.QMessageBox.warning(
                self,
                "Link não recebido",
                "O Painel Web recebeu o PDF, mas não devolveu o identificador do "
                "relatório compartilhado. Tente novamente.",
            )
            return

        link = "{}/relatorio/{}".format(url_painel, rel_id)
        clipboard = QtWidgets.QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(link)
        self._set_status("Status: link do relatório copiado — {}".format(link))
        QtWidgets.QMessageBox.information(
            self,
            "Relatório compartilhado",
            "Link do relatório copiado:\n\n{}\n\nQualquer pessoa com o link pode "
            "abrir o PDF no navegador (página pública do Painel Web).".format(link),
        )

    def _pos_sucesso(self, arquivos, formato, pasta, titulo):
        self.ultimos_arquivos = list(arquivos or [])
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

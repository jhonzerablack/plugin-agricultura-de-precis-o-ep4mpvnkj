# -*- coding: utf-8 -*-
"""
Painel "Análise de Terreno" do Plugin de Agricultura de Precisão (QGIS 3.x).

É a aba segunda do diálogo do plugin: o usuário escolhe o MDE (modelo
digital de elevação), opcionalmente uma camada vetorial de terraços, roda
a análise e o painel:

1. calcula declividade (classes Embrapa), rede de drenagem (D8 + Strahler)
   e comportamento dos terraços — terreno.py;
2. adiciona ao projeto as camadas de resultado já estilizadas
   (declividade colorida, curvas de nível, drenagem por ordem, terraços
   por comportamento) — camadas_resultado.py;
3. gera o relatório/mapa profissional (cabeçalho, legenda com percentuais,
   norte, escala, carimbo e rodapé) e exporta em PNG ou JPG
   — relatorio_mapa.py.
"""

import os

from qgis.PyQt import QtWidgets
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QFont
from qgis.core import (
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
)

from .qt_compat import GEOM_POLIGONO, NIVEL_INFO, NIVEL_SUCESSO
from .terreno import (
    calcular_declividade,
    calcular_drenagem,
    calcular_terraco_comportamento,
)
from .camadas_resultado import (
    adicionar_curvas_nivel,
    criar_camada_declividade,
    criar_camada_drenagem,
    criar_camada_terracos,
    exportar_gpkg,
    nova_pasta_execucao,
    pasta_resultados,
    remover_camadas_resultado,
)
from .relatorio_mapa import gerar_relatorios_terreno

VERSAO_PLUGIN = "1.4.0"


class PainelTerreno(QtWidgets.QWidget):
    """Aba 'Análise de Terreno' do diálogo principal."""

    def __init__(self, iface, parent=None):
        super(PainelTerreno, self).__init__(parent)
        self.iface = iface
        self.resultados = {}
        self.camadas = {}
        self._montar_ui()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def _montar_ui(self):
        layout = QtWidgets.QVBoxLayout(self)

        header_box = QtWidgets.QGroupBox("Relatórios de Terreno a partir do MDE")
        header_layout = QtWidgets.QVBoxLayout()
        desc = QtWidgets.QLabel(
            "Selecione o MDE (modelo digital de elevação) e gere três mapas no formato de "
            "relatório: declividade nas classes Embrapa, rede de drenagem por ordem Strahler "
            "e comportamento dos terraços — com legenda, norte, escala e carimbo de dados, "
            "exportáveis em PNG ou JPG."
        )
        desc.setWordWrap(True)
        header_layout.addWidget(desc)
        header_box.setLayout(header_layout)
        layout.addWidget(header_box)

        # 1. Entradas --------------------------------------------------
        entradas_box = QtWidgets.QGroupBox("1. Dados de Entrada")
        form = QtWidgets.QFormLayout()

        self.combo_mde = QtWidgets.QComboBox()
        self.combo_terraco = QtWidgets.QComboBox()
        self.btn_recarregar = QtWidgets.QPushButton("Atualizar Lista de Camadas")
        self.btn_recarregar.clicked.connect(self.popular_camadas)

        form.addRow("MDE — Modelo Digital de Elevação (raster):", self.combo_mde)
        form.addRow("Camada de terraços (polígonos, opcional):", self.combo_terraco)
        form.addRow("", self.btn_recarregar)

        self.spin_limiar = QtWidgets.QDoubleSpinBox()
        self.spin_limiar.setRange(0.05, 50.0)
        self.spin_limiar.setSingleStep(0.25)
        self.spin_limiar.setValue(0.5)
        self.spin_limiar.setSuffix(" ha")
        form.addRow("Área mínima de contribuição p/ nascente de canal:", self.spin_limiar)

        self.spin_curvas = QtWidgets.QDoubleSpinBox()
        self.spin_curvas.setRange(0.5, 100.0)
        self.spin_curvas.setSingleStep(0.5)
        self.spin_curvas.setValue(5.0)
        self.spin_curvas.setSuffix(" m")
        form.addRow("Equidistância das curvas de nível:", self.spin_curvas)

        entradas_box.setLayout(form)
        layout.addWidget(entradas_box)

        # 2. Execução --------------------------------------------------
        self.btn_executar = QtWidgets.QPushButton("Gerar Mapas e Relatório de Terreno")
        self.btn_executar.setStyleSheet(
            "font-weight: bold; padding: 8px; background-color: #2e5d34; color: white;"
        )
        self.btn_executar.clicked.connect(self.executar_analise)
        layout.addWidget(self.btn_executar)

        self.progresso = QtWidgets.QProgressBar()
        self.progresso.setRange(0, 4)
        self.progresso.setValue(0)
        layout.addWidget(self.progresso)

        self.lbl_status = QtWidgets.QLabel("Status: aguardando a análise.")
        layout.addWidget(self.lbl_status)

        # 3. Resultados -------------------------------------------------
        resultado_box = QtWidgets.QGroupBox("2. Resultados da Última Análise")
        res_layout = QtWidgets.QVBoxLayout()
        self.txt_resumo = QtWidgets.QPlainTextEdit()
        self.txt_resumo.setReadOnly(True)
        self.txt_resumo.setMaximumHeight(150)
        self.txt_resumo.setPlaceholderText(
            "Os resumos de declividade, drenagem e terraços aparecem aqui após a análise."
        )
        res_layout.addWidget(self.txt_resumo)

        linha_export = QtWidgets.QHBoxLayout()
        self.lbl_export = QtWidgets.QLabel("Formato do relatório:")
        self.combo_formato = QtWidgets.QComboBox()
        self.combo_formato.addItem("PNG (recomendado)", "png")
        self.combo_formato.addItem("JPG", "jpg")
        self.btn_exportar = QtWidgets.QPushButton("Exportar Relatórios Agora")
        self.btn_exportar.clicked.connect(self.exportar_relatorios)
        linha_export.addWidget(self.lbl_export)
        linha_export.addWidget(self.combo_formato)
        linha_export.addWidget(self.btn_exportar)
        res_layout.addLayout(linha_export)

        self.lbl_pasta = QtWidgets.QLabel()
        self.lbl_pasta.setWordWrap(True)
        try:
            self.lbl_pasta.setText("Pasta de resultados: {}".format(pasta_resultados()))
        except Exception:
            pass
        res_layout.addWidget(self.lbl_pasta)

        resultado_box.setLayout(res_layout)
        layout.addWidget(resultado_box)
        # Sem o "addStretch" (v1.4.0): o painel vive dentro de uma
        # QScrollArea no diálogo principal — o stretch fazia o conteúdo
        # "grudar" no topo e o fim da aba sumir em telas de notebook.
        self.popular_camadas()

    # ------------------------------------------------------------------
    # Limpeza tolerante da execução anterior
    # ------------------------------------------------------------------
    def _remover_camadas_anteriores(self):
        """Tenta remover as camadas de resultado da análise anterior.

        No Windows, a camada antiga carregada no projeto mantém o TIFF
        travado — se a remoção falhar, seguimos com arquivos novos (a
        pasta da execução tem data/hora no nome) e apenas avisamos.
        """
        try:
            return remover_camadas_resultado()
        except Exception:
            return []

    # ------------------------------------------------------------------
    # Camadas disponíveis
    # ------------------------------------------------------------------
    def _camadas_do_projeto(self):
        return QgsProject.instance().mapLayers().values()

    def popular_camadas(self):
        """Preenche os combos com rasters (MDE) e polígonos (terraços)."""
        atual_mde = self.combo_mde.currentData()
        atual_terraco = self.combo_terraco.currentData()

        self.combo_mde.clear()
        self.combo_terraco.clear()
        self.combo_terraco.addItem("Nenhuma — ignorar análise de terraços", "")

        tem_mde = False
        for cam in self._camadas_do_projeto():
            if isinstance(cam, QgsRasterLayer):
                self.combo_mde.addItem(cam.name(), cam.id())
                tem_mde = True
            elif isinstance(cam, QgsVectorLayer) and cam.geometryType() == GEOM_POLIGONO:
                self.combo_terraco.addItem(cam.name(), cam.id())

        if not tem_mde:
            self.combo_mde.addItem("Nenhum raster MDE aberto no projeto", "")

        if atual_mde:
            idx = self.combo_mde.findData(atual_mde)
            if idx >= 0:
                self.combo_mde.setCurrentIndex(idx)
        if atual_terraco:
            idx = self.combo_terraco.findData(atual_terraco)
            if idx >= 0:
                self.combo_terraco.setCurrentIndex(idx)

    def _camada_por_id(self, id_camada):
        if not id_camada:
            return None
        return QgsProject.instance().mapLayer(id_camada)

    # ------------------------------------------------------------------
    # Execução
    # ------------------------------------------------------------------
    def executar_analise(self):
        mde = self._camada_por_id(self.combo_mde.currentData())
        if not isinstance(mde, QgsRasterLayer) or not mde.isValid():
            QtWidgets.QMessageBox.warning(
                self,
                "MDE necessário",
                "Selecione um raster MDE (modelo digital de elevação) válido no projeto.\n"
                "Se necessário, clique em 'Atualizar Lista de Camadas'.",
            )
            return

        terraco = self._camada_por_id(self.combo_terraco.currentData())
        if terraco is not None and (
            not isinstance(terraco, QgsVectorLayer) or not terraco.isValid()
        ):
            QtWidgets.QMessageBox.warning(
                self, "Camada de terraços inválida", "A camada de terraços selecionada é inválida."
            )
            return

        self.btn_executar.setEnabled(False)
        self.progresso.setValue(0)
        self.lbl_status.setText("Status: preparando a pasta desta execução...")
        QtWidgets.QApplication.processEvents()

        # Avisos de limpeza (arquivos antigos travados etc.) — nunca falham a análise
        avisos = []

        try:
            self.resultados = {}
            self.camadas = {}

            # Pasta exclusiva desta execução: cada geração grava em arquivos
            # próprios e nunca precisa apagar o TIFF da geração anterior
            # (que pode estar travado pela camada antiga no Windows).
            pasta_execucao = nova_pasta_execucao()
            self.pasta_execucao = pasta_execucao
            try:
                removidas = remover_camadas_resultado()
                if removidas:
                    avisos.append(
                        "{} camada(s) da análise anterior foram removidas do projeto "
                        "(as novas entram no lugar).".format(len(removidas))
                    )
            except Exception:
                avisos.append(
                    "Não foi possível remover as camadas da análise anterior "
                    "(arquivo travado no Windows) — a análise segue com arquivos novos."
                )

            self.resultados["declividade"] = calcular_declividade(mde)
            self.progresso.setValue(1)

            self.lbl_status.setText("Status: traçando a rede de drenagem (D8 + Strahler)...")
            QtWidgets.QApplication.processEvents()
            self.resultados["drenagem"] = calcular_drenagem(
                mde, limiar_ha=self.spin_limiar.value()
            )
            self.progresso.setValue(2)

            if terraco is not None:
                self.lbl_status.setText("Status: classificando o comportamento dos terraços...")
                QtWidgets.QApplication.processEvents()
                self.resultados["terracos"] = calcular_terraco_comportamento(mde, terraco)
            self.progresso.setValue(3)

            self.lbl_status.setText("Status: criando camadas de resultado estilizadas...")
            QtWidgets.QApplication.processEvents()
            self.camadas["declividade"] = criar_camada_declividade(
                self.resultados["declividade"], pasta_execucao
            )
            self.camadas["curvas"] = adicionar_curvas_nivel(
                mde,
                pasta_execucao,
                intervalo_m=self.spin_curvas.value(),
            )
            self.camadas["drenagem"] = criar_camada_drenagem(self.resultados["drenagem"])
            if "terracos" in self.resultados:
                self.camadas["terracos"] = criar_camada_terracos(self.resultados["terracos"])

            try:
                exportar_gpkg(
                    [c for c in self.camadas.values() if isinstance(c, QgsVectorLayer)],
                    pasta_execucao,
                )
            except Exception:
                pass  # export vetorial é opcional; não bloqueia o relatório

            self.progresso.setValue(4)
            self._mostrar_resumos(avisos)
            self.lbl_status.setText("Status: análise concluída — camadas e relatórios prontos.")
            self.iface.messageBar().pushMessage(
                "Agricultura de Precisão",
                "Análise de terreno concluída. Exporte os relatórios na seção 'Resultados'.",
                level=NIVEL_INFO,
            )
        except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
            from .qt_compat import registrar_erro

            registrar_erro("Falha na análise de terreno", exc)
            self.progresso.setValue(0)
            self.lbl_status.setText("Status: falha na análise.")
            QtWidgets.QMessageBox.critical(
                self,
                "Erro na Análise de Terreno",
                "Não foi possível concluir a análise:\n{}".format(exc),
            )
        finally:
            self.btn_executar.setEnabled(True)

    # ------------------------------------------------------------------
    # Relatórios
    # ------------------------------------------------------------------
    def exportar_relatorios(self):
        if "declividade" not in self.resultados and "drenagem" not in self.resultados:
            QtWidgets.QMessageBox.warning(
                self,
                "Nada para exportar",
                "Rode a análise antes de exportar os relatórios de terreno.",
            )
            return

        formato = self.combo_formato.currentData() or "png"
        pasta = QtWidgets.QFileDialog.getExistingDirectory(
            self,
            "Escolha a pasta de destino dos relatórios",
            getattr(self, "pasta_execucao", None) or pasta_resultados(),
        )
        if not pasta:
            return

        mde = self._camada_por_id(self.combo_mde.currentData())
        talhao, ok = QtWidgets.QInputDialog.getText(
            self,
            "Nome do talhão",
            "Nome do talhão para o cabeçalho do relatório:",
            text=self._talhao_sugerido(),
        )
        talhao = talhao.strip() if ok and talhao else "Talhão sem nome"

        try:
            arquivos = gerar_relatorios_terreno(
                mde_layer=mde,
                titulo="Relatório de Análise de Terreno",
                talhao=talhao,
                resultados=self.resultados,
                camadas=self.camadas,
                pasta_saida=pasta,
                formato=formato,
            )
        except Exception as exc:  # noqa: BLE001 — mensagem ao usuário
            from .qt_compat import registrar_erro

            registrar_erro("Falha ao exportar relatórios de terreno", exc)
            QtWidgets.QMessageBox.critical(
                self,
                "Erro na Exportação",
                "Não foi possível exportar os relatórios:\n{}".format(exc),
            )
            return

        QtWidgets.QMessageBox.information(
            self,
            "Relatórios gerados",
            "{} arquivo(s) exportado(s) em {}:\n\n{}".format(
                len(arquivos), formato.upper(), "\n".join(arquivos)
            ),
        )
        self.iface.messageBar().pushMessage(
            "Agricultura de Precisão",
            "Relatórios de terreno exportados em {}".format(pasta),
            level=NIVEL_SUCESSO,
        )
        self.lbl_status.setText(
            "Status: {} relatório(s) exportado(s) em {}.".format(len(arquivos), pasta)
        )

    def _talhao_sugerido(self):
        try:
            from .dialog import AgriculturaPrecisaoDialog  # noqa: F401

            # a aba de índices guarda o nome da talha usado na sincronização
            janela = self.window()
            if hasattr(janela, "txt_talha"):
                return janela.txt_talha.text().strip()
        except Exception:
            pass
        return "Talhão do MDE {}".format(self.combo_mde.currentText() or "selecionado")

    # ------------------------------------------------------------------
    def _mostrar_resumos(self, avisos=None):
        linhas = []

        pasta = getattr(self, "pasta_execucao", None)
        if pasta:
            linhas.append("GERAÇÃO ATUAL: {}".format(pasta))
            linhas.append(
                "  (cada análise grava em uma pasta própria — as gerações não se misturam)"
            )
            linhas.append("")

        for aviso in avisos or []:
            linhas.append("AVISO: {}".format(aviso))
        if avisos:
            linhas.append("")

        decl = self.resultados.get("declividade")
        if decl:
            linhas.append("DECLIVIDADE (classes Embrapa) — {:.2f} ha analisados".format(decl["area_total_ha"]))
            for e in decl["estatisticas"]:
                linhas.append(
                    "  • {}: {:.1f}% da área ({:.2f} ha)".format(
                        e["nome"], e["percentual"], e["area_ha"]
                    )
                )
            linhas.append("  {}".format(decl["resumo"]))
            linhas.append("")

        dren = self.resultados.get("drenagem")
        if dren:
            linhas.append("REDE DE DRENAGEM (D8 + Strahler)")
            for ordem in sorted(dren["por_ordem"].keys()):
                d = dren["por_ordem"][ordem]
                linhas.append(
                    "  • Ordem {}: {:.2f} km em {} trecho(s)".format(
                        ordem, d["extensao_m"] / 1000.0, d["trechos"]
                    )
                )
            linhas.append("  {}".format(dren["resumo"]))
            linhas.append("")

        terr = self.resultados.get("terracos")
        if terr:
            linhas.append("TERRAÇOS (comportamento hídrico)")
            linhas.append(
                "  • Água retida: {:.0f}%  |  Transborda: {:.0f}%".format(
                    terr["pct_retida"], terr["pct_transborda"]
                )
            )
            for cat, dados in sorted(terr["por_categoria"].items()):
                rotulo = terr["rotulos"].get(cat, cat)
                linhas.append(
                    "  • {}: {:.2f} ha ({} terraço(s))".format(rotulo, dados["area_ha"], dados["n"])
                )
            linhas.append("  {}".format(terr["resumo"]))

        self.txt_resumo.setPlainText("\n".join(linhas) or "Sem resultados.")
        fonte = QFont()
        fonte.setPointSize(9)
        self.txt_resumo.setFont(fonte)

        # Rodapé da aba aponta para a geração atual (não para a pasta raiz)
        if pasta:
            self.lbl_pasta.setText("Pasta desta geração: {}".format(pasta))

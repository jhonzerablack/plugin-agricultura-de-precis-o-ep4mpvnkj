# -*- coding: utf-8 -*-
"""
Compatibilidade entre QGIS 3.x (Qt5 / PyQt5) e QGIS 4.x (Qt6 / PyQt6).

No QGIS 4 os enums do Qt e do qgis.core são "scoped" (ex.: ``QDialogButtonBox.StandardButton.Close``,
``Qgis.MessageLevel.Info``) e vários nomes antigos deixaram de existir. Este módulo resolve
cada enum uma única vez, tentando primeiro a forma nova e depois a antiga, para que o restante
do plugin use as mesmas constantes nas duas versões do QGIS.
"""

from qgis import core as qgis_core
from qgis.PyQt import QtCore, QtGui, QtWidgets

try:  # Qt6: QAction passou a viver em QtGui
    from qgis.PyQt.QtGui import QAction  # noqa: F401
except ImportError:  # Qt5: QAction em QtWidgets
    from qgis.PyQt.QtWidgets import QAction  # noqa: F401


def _resolver(*candidatos):
    """Devolve o primeiro atributo encontrado, percorrendo 'A.B' como caminho."""
    for base, caminho in candidatos:
        valor = base
        for parte in caminho.split("."):
            valor = getattr(valor, parte, None)
            if valor is None:
                break
        if valor is not None:
            return valor
    return None


def _obter(nome):
    return getattr(qgis_core, nome, None)


_Qgis = _obter("Qgis")
_QgsUnitTypes = _obter("QgsUnitTypes")
_QgsWkbTypes = _obter("QgsWkbTypes")
_QgsLayoutItemPage = _obter("QgsLayoutItemPage")
_QgsLayoutItemShape = _obter("QgsLayoutItemShape")
_QgsLayoutExporter = _obter("QgsLayoutExporter")
_QgsColorRampShader = _obter("QgsColorRampShader")
_QgsVectorFileWriter = _obter("QgsVectorFileWriter")
_QMetaType = getattr(QtCore, "QMetaType", None)
_QVariant = getattr(QtCore, "QVariant", None)
_QDialogButtonBox = QtWidgets.QDialogButtonBox

# Botões padrão da caixa de diálogo. No Qt6/QGIS 4 os enums viraram scoped
# (QDialogButtonBox.StandardButton.Ok) e o nome curto deixou de existir —
# usar SEMPRE estes, nunca QtWidgets.QDialogButtonBox.Ok direto.
BOTAO_FECHAR = _resolver(
    (_QDialogButtonBox, "StandardButton.Close"),
    (_QDialogButtonBox, "Close"),
)
BOTAO_OK = _resolver(
    (_QDialogButtonBox, "StandardButton.Ok"),
    (_QDialogButtonBox, "Ok"),
)
BOTAO_CANCELAR = _resolver(
    (_QDialogButtonBox, "StandardButton.Cancel"),
    (_QDialogButtonBox, "Cancel"),
)

# Resultado de QDialog.exec() — mesmo caso do Ok/Cancel: scoped no Qt6
# (QDialog.DialogCode.Accepted), nome curto no Qt5.
RESULTADO_ACEITO = _resolver(
    (QtWidgets.QDialog, "DialogCode.Accepted"),
    (QtWidgets.QDialog, "Accepted"),
)

# Tipos de campo para QgsField
TIPO_INT = _resolver((_QMetaType, "Type.Int"), (_QMetaType, "Int"), (_QVariant, "Int"))
TIPO_DOUBLE = _resolver(
    (_QMetaType, "Type.Double"), (_QMetaType, "Double"), (_QVariant, "Double")
)
TIPO_TEXTO = _resolver(
    (_QMetaType, "Type.QString"), (_QMetaType, "QString"), (_QVariant, "String")
)

# Níveis de mensagem na barra do QGIS
NIVEL_INFO = _resolver((_Qgis, "MessageLevel.Info"), (_Qgis, "Info"))
NIVEL_SUCESSO = _resolver((_Qgis, "MessageLevel.Success"), (_Qgis, "Success"))

# Unidades (layout em milímetros, distâncias em metros e pés)
UNIDADE_MM = _resolver(
    (_Qgis, "LayoutUnit.Millimeters"),
    (_QgsUnitTypes, "LayoutMillimeters"),
)
UNIDADE_METROS = _resolver(
    (_Qgis, "DistanceUnit.Meters"),
    (_QgsUnitTypes, "DistanceMeters"),
)
UNIDADE_PES = _resolver(
    (_Qgis, "DistanceUnit.Feet"),
    (_QgsUnitTypes, "DistanceFeet"),
)
UNIDADE_GRAUS = _resolver(
    (_Qgis, "DistanceUnit.Degrees"),
    (_QgsUnitTypes, "DistanceDegrees"),
)
# Rede de segurança (builds sem os dois nomes acima): valores legados do
# QgsUnitTypes — metros = 0, graus = 6. Nunca deixar None, senão a checagem
# de CRS métrico dos módulos (ex.: linhas_operacionais) decide errado.
if UNIDADE_METROS is None:
    UNIDADE_METROS = 0  # QgsUnitTypes.DistanceMeters
if UNIDADE_GRAUS is None:
    UNIDADE_GRAUS = 6  # QgsUnitTypes.DistanceDegrees

# Layout de impressão
PAGINA_PAISAGEM = _resolver(
    (_QgsLayoutItemPage, "Orientation.Landscape"),
    (_QgsLayoutItemPage, "Landscape"),
)
FORMA_RETANGULO = _resolver(
    (_QgsLayoutItemShape, "ShapeType.Rectangle"),
    (_QgsLayoutItemShape, "Rectangle"),
)
EXPORT_SUCESSO = _resolver(
    (_QgsLayoutExporter, "ExportResult.Success"),
    (_QgsLayoutExporter, "Success"),
)

# Formato de renderização de texto na exportação (PDF/imagem). No padrão
# "AlwaysOutlines" o QGIS converte cada glifo em contorno vetorial — no
# Qt6/QGIS 4, com fonte ausente ou substituída, isso faz os rótulos do
# relatório sumirem (só sobra a rosa dos ventos textual). "AlwaysText"
# grava título, carimbo e legenda como texto real nas duas versões.
FORMATO_TEXTO = _resolver(
    (_Qgis, "TextRenderFormat.AlwaysText"),
    (_obter("QgsRenderContext"), "TextFormatAlwaysText"),
)


def aplicar_texto_como_texto(settings):
    """Marca as configurações de exportação para gravar texto como texto.

    Recebe QgsLayoutExporter.PdfExportSettings() ou ImageExportSettings() e
    define textRenderFormat = AlwaysText quando disponível (QGIS 3.4.3+).
    Retorna as próprias settings, para uso encadeado. Em builds sem o
    atributo, segue com o padrão do QGIS sem falhar.
    """
    if settings is not None and FORMATO_TEXTO is not None:
        try:
            settings.textRenderFormat = FORMATO_TEXTO
        except Exception:
            pass  # build antigo sem textRenderFormat: usa o padrão
    return settings

# Política de inserção do QComboBox editável (combo de cultura, v1.3.0):
# no Qt6/QGIS 4 o enum é escoped (QComboBox.InsertPolicy.InsertAtTop) e o
# nome curto "QComboBox.InsertAtTop" não existe; no Qt5/QGIS 3.x é o
# contrário. Resolvido uma vez aqui, como os demais enums.
POLICY_INSERIR_NO_TOPO = _resolver(
    (QtWidgets.QComboBox, "InsertPolicy.InsertAtTop"),
    (QtWidgets.QComboBox, "InsertAtTop"),
)

# Renderização e geometria
RAMPA_DISCRETA = _resolver(
    (_QgsColorRampShader, "Type.Discrete"),
    (_QgsColorRampShader, "Discrete"),
    (_Qgis, "ColorRampType.Discrete"),
)
GEOM_POLIGONO = _resolver(
    (_Qgis, "GeometryType.Polygon"),
    (_QgsWkbTypes, "PolygonGeometry"),
)
GEOM_LINHA = _resolver(
    (_Qgis, "GeometryType.Line"),
    (_QgsWkbTypes, "LineGeometry"),
)

# Tipo de geometria "linha" para comparar com QgsGeometry.type(). No QGIS
# 3.30+/4.x o método devolve o enum escoped Qgis.GeometryType, que NÃO
# compara com int cru (um `geom.type() != 1` descartava TODAS as linhas no
# QGIS 4.2 — bug das Linhas Operacionais); no 3.x antigo devolve o int de
# QgsWkbTypes (LineGeometry = 1). Usar SEMPRE GEOM_LINHA/GEOM_POLIGONO,
# nunca números crus.

# Shader de raster: no QGIS 4.x (PyQt6/sip atual) o construtor de QgsRasterShader
# não aceita mais a função de shader como argumento (erro "argument 1 has
# unexpected type 'QgsColorRampShader'"); no 3.x aceitava. O caminho comum às
# duas versões é construir sem argumentos e chamar setRasterShaderFunction().
def criar_raster_shader(funcao_shader):
    """Cria um QgsRasterShader com a função dada, compatível com 3.x e 4.x.

    funcao_shader: instância de QgsColorRampShader (ou outra
    QgsRasterShaderFunction). A função passa a pertencer ao shader (o QGIS
    assume a propriedade).
    """
    QgsRasterShader = _obter("QgsRasterShader")
    if QgsRasterShader is None:
        raise RuntimeError("QgsRasterShader não disponível nesta versão do QGIS")
    shader = QgsRasterShader()
    setter = getattr(shader, "setRasterShaderFunction", None)
    if setter is not None:
        setter(funcao_shader)
    else:  # QGIS 3.x muito antigo: aceita via construtor
        shader = QgsRasterShader(funcao_shader)
    return shader


# Itens de rampa de cor do QgsColorRampShader (construtor é o mesmo nas duas
# versões, mas a classe pode não existir em builds muito antigos)
def criar_item_rampa(valor, cor, rotulo=""):
    """Cria um QgsColorRampShader.ColorRampItem compatível com 3.x e 4.x."""
    if _QgsColorRampShader is None:
        raise RuntimeError("QgsColorRampShader não disponível nesta versão do QGIS")
    if rotulo is None:
        rotulo = ""
    return _QgsColorRampShader.ColorRampItem(float(valor), cor, str(rotulo))


# Cor e símbolo: no QGIS 4.x (Qt6/sip atual) QgsLayoutItemShape deixou de ter
# setFillColor()/setStrokeColor()/setStrokeWidth() — a formatação passou a ser
# feita pelo símbolo (QgsFillSymbol). No 3.x os dois caminhos funcionam, então
# centralizamos aqui o caminho comum às duas versões.
def aplicar_estilo_forma(forma, cor_preenchimento, cor_borda=None, largura_borda_mm=None):
    """Aplica preenchimento e borda a um QgsLayoutItemShape em 3.x e 4.x.

    No QGIS 4.x não existem mais setFillColor/setStrokeColor/setStrokeWidth no
    item: o estilo vai num QgsFillSymbol aplicado via setSymbol(). Nas versões
    antigas usamos os setters diretos, que são mais simples e preservam o
    comportamento original.
    """
    if forma is None:
        return forma
    if hasattr(forma, "setFillColor"):  # QGIS 3.x
        forma.setFillColor(QtGui.QColor(cor_preenchimento))
        if cor_borda is not None:
            forma.setStrokeColor(QtGui.QColor(cor_borda))
        if largura_borda_mm is not None:
            forma.setStrokeWidth(float(largura_borda_mm))
        return forma

    # QGIS 4.x: estilo via QgsFillSymbol no item
    cor = QtGui.QColor(cor_preenchimento)
    QgsFillSymbol = _obter("QgsFillSymbol")
    if QgsFillSymbol is None:
        raise RuntimeError("QgsFillSymbol não disponível nesta versão do QGIS")

    simbolo = None
    getter = getattr(forma, "symbol", None)
    if getter is not None:
        try:  # reutiliza o símbolo existente para não perder outros ajustes
            simbolo = getter()
        except Exception:
            simbolo = None
    if simbolo is None:
        simbolo = QgsFillSymbol.createSimple({})

    camadas = []
    for_camadas = getattr(simbolo, "symbolLayers", None)
    if for_camadas is not None:
        try:
            camadas = list(for_camadas())
        except Exception:
            camadas = []
    if not camadas:
        # símbolo vazio (ou build sem camadas): cria uma camada de preenchimento
        QgsSimpleFillSymbolLayer = _obter("QgsSimpleFillSymbolLayer")
        if QgsSimpleFillSymbolLayer is None:
            raise RuntimeError("QgsSimpleFillSymbolLayer não disponível nesta versão do QGIS")
        camada = QgsSimpleFillSymbolLayer(cor)
        simbolo.appendSymbolLayer(camada)
        camadas = [camada]

    primeira = camadas[0]
    primeira.setColor(cor)
    setter_stroke = getattr(primeira, "setStrokeColor", None)
    if cor_borda is not None:
        if setter_stroke is not None:
            setter_stroke(QtGui.QColor(cor_borda))
        else:  # símbolos sem contorno separada (raro): aplica no mesmo layer
            primeira.setColor(QtGui.QColor(cor_borda))
    setter_largura = getattr(primeira, "setWidth", None)
    if largura_borda_mm is not None and setter_largura is not None:
        setter_largura(float(largura_borda_mm))

    setter_simbolo = getattr(forma, "setSymbol", None)
    if setter_simbolo is not None:
        setter_simbolo(simbolo)
    return forma


# Escrita de GeoPackage
ACAO_SOBRESCREVER_ARQUIVO = _resolver(
    (_QgsVectorFileWriter, "ActionOnExistingFile.CreateOrOverwriteFile"),
    (_QgsVectorFileWriter, "CreateOrOverwriteFile"),
)
ACAO_SOBRESCREVER_CAMADA = _resolver(
    (_QgsVectorFileWriter, "ActionOnExistingFile.CreateOrOverwriteLayer"),
    (_QgsVectorFileWriter, "CreateOrOverwriteLayer"),
)


def executar_dialogo(dialogo):
    """Abre um diálogo modal: ``exec`` no PyQt6 e ``exec_`` no PyQt5."""
    metodo = getattr(dialogo, "exec", None) or getattr(dialogo, "exec_")
    return metodo()


# Janela redimensionável com botões de maximizar/minimizar (v1.4.0): no Qt6
# o flag é escoped (Qt.WindowType.WindowMinMaxButtonsHint); no Qt5 é o nome
# curto. Resolvido uma vez, como os demais enums.
BOTOES_MIN_MAX_JANELA = _resolver(
    (QtCore.Qt, "WindowType.WindowMinMaxButtonsHint"),
    (QtCore.Qt, "WindowMinMaxButtonsHint"),
)

# QScrollArea sem moldura (v1.4.0): enum Shape.NoFrame no Qt6, NoFrame no Qt5.
MOLDURA_NENHUMA = _resolver(
    (QtWidgets.QFrame, "Shape.NoFrame"),
    (QtWidgets.QFrame, "NoFrame"),
)


def envolver_em_scroll(conteudo):
    """Envolve o conteúdo de uma aba numa QScrollArea (compatível 3.x/4.x).

    Janelas longas (Seção 4 com botões, Cultura/Estágio e Fechar) não cabem
    em telas de notebook: com o widget dentro de uma QScrollArea com
    ``widgetResizable``, tudo fica acessível por rolagem quando a janela é
    menor que o conteúdo — sem mudar nada no layout interno da aba.
    """
    area = QtWidgets.QScrollArea()
    area.setWidgetResizable(True)
    if MOLDURA_NENHUMA is not None:
        try:
            area.setFrameShape(MOLDURA_NENHUMA)
        except Exception:
            pass  # moldura padrão é melhor-esforço
    if conteudo is not None:
        area.setWidget(conteudo)
    return area


# Nível crítico do registro de mensagens (aba "Erro Python" do QGIS):
# scoped no Qt6/QGIS 4 (Qgis.MessageLevel.Critical), nome curto no Qt5.
NIVEL_CRITICO = _resolver(
    (_Qgis, "MessageLevel.Critical"),
    (_Qgis, "Critical"),
)


def registrar_erro(contexto, exc=None):
    """Registra o traceback COMPLETO no QgsMessageLog, aba "Erro Python".

    A barra amarela do QGIS só avisa que houve erro — sem o traceback o
    usuário não consegue reportar a causa (foi o caso do QGIS 4.2: só o
    log de inicialização chegava). Esta função grava o contexto + pilha
    completa na aba "Erro Python" e devolve o texto para a caixa de
    diálogo. Log é melhor-esforço: nunca mascara o erro original.
    Chamar de dentro de um bloco ``except`` (usa traceback.format_exc()).
    """
    import traceback

    from qgis.core import QgsMessageLog

    pilha = traceback.format_exc()
    texto = "{}\n{}".format(contexto, pilha) if contexto else pilha
    try:
        QgsMessageLog.logMessage(
            texto,
            "Erro Python",
            NIVEL_CRITICO if NIVEL_CRITICO is not None else 2,
        )
    except Exception:
        pass  # sem registro de mensagens disponível: segue com o erro
    return texto

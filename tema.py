"""Sistema visual do WinOptimus: cores semânticas e estilos compartilhados.

As duas aparências usam a mesma geometria. Nenhuma preferência de tema altera
os comandos, dados persistentes ou o protocolo de atualização.
"""
from pathlib import Path
import re

# Papéis independentes: contrastes podem ser ajustados sem alterar os widgets.
PALETAS = {
    "escuro": {
        "fundo":"#091421", "lateral":"#0c1d30", "cartao":"#102438",
        "superficie":"#122a42", "alternado":"#142c43", "borda":"#315675",
        "texto":"#edf4fd", "titulo":"#f3f8ff", "secao":"#bbd9f5",
        "secundario":"#afc4d9", "desativado":"#8da1b7",
        "acento":"#83c8ff", "foco":"#66c4ff", "hover":"#1b3956",
        "selecao":"#21496d", "primario":"#205eb5", "primario_hover":"#276dcc",
        "perigo":"#943b4d", "perigo_hover":"#ac4357", "botao_texto":"#ffffff",
        "sucesso":"#7fe6b6", "aviso":"#ffd18b", "erro":"#ff9ba4", "info":"#a2d6ff",
        "trilho":"#233d54", "progresso_inicio":"#205ba9", "progresso_fim":"#237ca4",
        "grafico":"#62bcff", "fundo_grafico":"#0c1d30", "icone_fundo":"#183653",
        "icone":"#9bd1ff", "scroll":"#466885", "tooltip":"#183653",
    },
    "claro": {
        "fundo":"#f1f5fa", "lateral":"#e6eef8", "cartao":"#ffffff",
        "superficie":"#f0f5fc", "alternado":"#e9f0f8", "borda":"#b8cce2",
        "texto":"#213449", "titulo":"#102741", "secao":"#294d72",
        "secundario":"#4d6580", "desativado":"#64778d",
        "acento":"#205ea8", "foco":"#245fa8", "hover":"#e1edfb",
        "selecao":"#cce1fa", "primario":"#215fae", "primario_hover":"#194d94",
        "perigo":"#a32f43", "perigo_hover":"#8c2436", "botao_texto":"#ffffff",
        "sucesso":"#14734b", "aviso":"#845411", "erro":"#a52c3d", "info":"#215f9d",
        "trilho":"#d6e3f2", "progresso_inicio":"#8dbcef", "progresso_fim":"#a2d9ef",
        "grafico":"#2269bc", "fundo_grafico":"#e8f1fb", "icone_fundo":"#dceafb",
        "icone":"#2262a4", "scroll":"#809dbb", "tooltip":"#183653",
    },
}

# Tokens de geometria reutilizados pelos componentes Python.
ESPACO = {"pequeno":6, "medio":10, "cartao_x":14, "cartao_y":12,
          "dialogo_x":20, "dialogo_y":18, "icone":36}
_ATUAL = "escuro"
CORES = {k: PALETAS[_ATUAL][k] for k in ("sucesso","aviso","erro","info")}

# QSS comum: contraste, seleção exclusiva/múltipla, foco e desabilitado distinguíveis.
_MODELO = """
QWidget{color:@texto@;font:13px 'Segoe UI';}
QWidget#root,QWidget#page,QDialog,QMessageBox,QInputDialog,QFileDialog{background:@fundo@}
QFrame#side{background:@lateral@;border:1px solid @borda@;border-radius:10px}
QScrollArea#navScroll,QScrollArea#navScroll > QWidget,QWidget#navBody{background:@lateral@;border:none}
QFrame#card{background:@cartao@;border:1px solid @borda@;border-radius:10px}
QFrame#stripe{background:@alternado@;border-radius:4px}
QLabel#heading{font-size:20px;font-weight:600;color:@titulo@}
QLabel#section{font-size:14px;font-weight:600;color:@secao@;padding-top:3px}
QLabel#success,QLabel[estado="sucesso"],QLabel#section[estado="sucesso"],QLabel#heading[estado="sucesso"],QLabel#sub[estado="sucesso"]{color:@sucesso@;font-weight:600}
QLabel#warning,QLabel[estado="aviso"],QLabel#section[estado="aviso"],QLabel#heading[estado="aviso"],QLabel#sub[estado="aviso"]{color:@aviso@;font-weight:600}
QLabel#error,QLabel[estado="erro"],QLabel#section[estado="erro"],QLabel#heading[estado="erro"],QLabel#sub[estado="erro"]{color:@erro@;font-weight:600}
QLabel#info,QLabel[estado="info"],QLabel#section[estado="info"],QLabel#heading[estado="info"],QLabel#sub[estado="info"]{color:@info@;font-weight:600}
QLabel[estado="neutro"],QLabel#section[estado="neutro"],QLabel#heading[estado="neutro"],QLabel#sub[estado="neutro"]{color:@secundario@}
QLabel#brand{font-size:16px;font-weight:600;color:@titulo@}
QLabel#metric{font-size:22px;font-weight:bold;color:@acento@}
QLabel#sub{color:@secundario@;font-size:12px}
QPushButton,QComboBox,QLineEdit,QSpinBox,QDoubleSpinBox{background:@superficie@;border:1px solid @borda@;border-radius:7px;padding:7px 10px}
QPushButton:hover,QComboBox:hover{background:@hover@;border-color:@foco@}
QPushButton:pressed{background:@selecao@}
QPushButton:focus,QComboBox:focus,QLineEdit:focus,QSpinBox:focus,QDoubleSpinBox:focus,
QCheckBox:focus,QRadioButton:focus{border:1px solid @foco@}
QPushButton#danger{background:@perigo@;border:1px solid @perigo@;color:@botao_texto@;font-weight:600}
QPushButton#danger:hover{background:@perigo_hover@;border-color:@foco@}
QPushButton#action{text-align:left;padding:0;background:@cartao@;border:1px solid @borda@;border-radius:8px}
QPushButton#action:hover{background:@hover@;border-color:@foco@}
QPushButton#action:focus{border-color:@foco@}
QLabel#actionIcon{background:@icone_fundo@;border-radius:8px;border:1px solid @borda@}
QLabel#actionTitle{color:@texto@;font-weight:600;font-size:13px}
QLabel#actionDescription{color:@secundario@;font-size:11px}
QPushButton#nav{background:transparent;text-align:left;border:1px solid transparent;padding:6px 10px}
QPushButton#nav:hover,QPushButton#nav:checked{background:@selecao@;color:@texto@;border-color:@borda@}
QPushButton#nav:focus{border-color:@foco@}
QPushButton#blue{background:@primario@;border:1px solid @primario@;color:@botao_texto@;font-weight:600}
QPushButton#blue:hover{background:@primario_hover@;border-color:@foco@}
QPushButton#blue:focus,QPushButton#danger:focus{border-color:@foco@}
QPushButton:disabled,QPushButton#blue:disabled,QPushButton#danger:disabled,QPushButton#action:disabled,
QComboBox:disabled,QLineEdit:disabled,QSpinBox:disabled,QDoubleSpinBox:disabled{color:@desativado@;background:@fundo@;border-color:@borda@}
QListWidget::item{padding:6px 5px;min-height:30px}
QProgressBar{border:0;border-radius:5px;background:@trilho@;text-align:center;min-height:8px;color:@texto@;font-weight:600}
QProgressBar::chunk{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 @progresso_inicio@,stop:1 @progresso_fim@);border-radius:5px}
QTabWidget::pane{border:1px solid @borda@;border-radius:8px;background:@cartao@}
QTabBar::tab{background:@superficie@;border:1px solid @borda@;border-radius:7px;padding:8px 14px;margin-right:4px}
QTabBar::tab:selected{background:@selecao@;color:@texto@;border-color:@foco@}
QListWidget#appGrid{background:transparent}
QListWidget#appGrid::item{background:@cartao@;border:1px solid @borda@;border-radius:8px;padding:8px}
QListWidget#appGrid::item:hover{border-color:@foco@}
QListWidget#appGrid::item:selected{background:@selecao@;border-color:@foco@}
QPushButton#filter:checked{background:@selecao@;color:@texto@;border-color:@foco@}
QSlider::groove:horizontal{background:@trilho@;height:6px;border-radius:3px}
QSlider::handle:horizontal{background:@acento@;width:16px;margin:-5px 0;border-radius:8px}
QCheckBox,QRadioButton{spacing:8px;border:1px solid transparent}
QCheckBox::indicator,QAbstractItemView::indicator,QRadioButton::indicator{width:16px;height:16px;border:1px solid @scroll@;background:@superficie@}
QCheckBox::indicator,QAbstractItemView::indicator{border-radius:4px}
QCheckBox::indicator:checked,QAbstractItemView::indicator:checked{background:@primario@;border-color:@primario@;image:url(@check@)}
QCheckBox::indicator:indeterminate,QAbstractItemView::indicator:indeterminate{background:@primario@;border-color:@primario@;image:url(@mixed@)}
QCheckBox#interruptor::indicator{width:38px;height:20px;border:0;background:transparent;image:url(@switch_off@)}
QCheckBox#interruptor::indicator:checked{background:transparent;image:url(@switch_on@)}
QCheckBox#interruptor::indicator:indeterminate{background:transparent;image:url(@switch_unknown@)}
QCheckBox#interruptor::indicator:disabled{background:transparent}
QRadioButton::indicator{border-radius:9px}
QRadioButton::indicator:checked{background:@acento@;border:4px solid @primario@;width:10px;height:10px}
QCheckBox::indicator:disabled,QRadioButton::indicator:disabled,QAbstractItemView::indicator:disabled{border-color:@borda@;background:@trilho@}
QTableWidget,QTreeWidget,QPlainTextEdit,QAbstractItemView{background:@cartao@;alternate-background-color:@alternado@;border:none;selection-background-color:@selecao@;selection-color:@texto@}
QHeaderView::section{background:@superficie@;color:@texto@;border:none;padding:8px}
QScrollArea,QScrollArea > QWidget,QWidget#scrollBody{border:none;background:@fundo@}
QScrollBar:vertical{width:10px;background:@fundo@}
QScrollBar::handle:vertical{background:@scroll@;border-radius:5px;min-height:26px}
QToolTip{background:@tooltip@;color:@botao_texto@;border:1px solid @scroll@}
"""


def folha(valor):
    """Gera CSS a partir de tokens; recursos locais também funcionam empacotados."""
    if valor not in PALETAS:
        raise ValueError("Tema inválido.")
    icones = Path(__file__).resolve().parent / "icones"
    tokens = dict(PALETAS[valor], check='"'+(icones/"check.svg").as_posix()+'"',
                  mixed='"'+(icones/"mixed.svg").as_posix()+'"',
                  **{k:'"'+(icones/(k+".svg")).as_posix()+'"' for k in ("switch_off","switch_on","switch_unknown")})
    return re.sub(r"@([a-z_]+)@", lambda m: tokens[m.group(1)], _MODELO)


STYLE = folha("escuro")  # API legada dos testes e do ponto de entrada.


def tom(papel):
    """Obtém uma cor do tema ativo inclusive para gráficos desenhados à mão."""
    return PALETAS[_ATUAL][papel]


def tema_atual():
    """Retorna a aparência aplicada, sem ler o disco durante a pintura."""
    return _ATUAL


def estado_visual(widget, papel):
    """Atualiza apenas a apresentação; a propriedade responde a mudanças de tema."""
    if papel not in (*CORES, "neutro"):
        raise ValueError("Estado visual inválido.")
    widget.setProperty("estado", papel)
    estilo = widget.style()
    estilo.unpolish(widget)
    estilo.polish(widget)
    widget.update()


def ler_tema():
    """Mantém preferência independente dos arquivos do atualizador."""
    from sistema import DATA
    try:
        valor = (DATA/"tema.txt").read_text(encoding="utf8").strip()
    except OSError:
        valor = "escuro"
    return valor if valor in PALETAS else "escuro"


def aplicar_tema(app, valor):
    """Aplica paleta Qt e QSS sem recriar páginas ou alterar seleção/estado."""
    from PySide6.QtGui import QPalette, QColor
    global _ATUAL
    css = folha(valor)
    _ATUAL = valor
    CORES.update({k: tom(k) for k in CORES})
    paleta = QPalette()
    for role, papel in (
        (QPalette.Window,"fundo"),(QPalette.WindowText,"texto"),
        (QPalette.Base,"cartao"),(QPalette.AlternateBase,"alternado"),
        (QPalette.Text,"texto"),(QPalette.Button,"superficie"),
        (QPalette.ButtonText,"texto"),(QPalette.Highlight,"selecao"),
        (QPalette.HighlightedText,"texto"),(QPalette.PlaceholderText,"secundario"),
        (QPalette.ToolTipBase,"tooltip"),(QPalette.ToolTipText,"botao_texto"),
    ):
        paleta.setColor(role, QColor(tom(papel)))
    for role in (QPalette.WindowText,QPalette.Text,QPalette.ButtonText):
        paleta.setColor(QPalette.Disabled, role, QColor(tom("desativado")))
    app.setPalette(paleta)
    app.setStyleSheet(css)


def salvar_tema(valor):
    """Salva atomicamente somente um valor permitido."""
    from PySide6.QtCore import QSaveFile, QIODevice
    from sistema import DATA
    if valor not in PALETAS:
        raise ValueError("Tema inválido.")
    DATA.mkdir(parents=True,exist_ok=True)
    f=QSaveFile(str(DATA/"tema.txt"));raw=valor.encode("ascii")
    if not f.open(QIODevice.WriteOnly) or f.write(raw)!=len(raw) or not f.commit():
        raise OSError("Não foi possível salvar o tema.")

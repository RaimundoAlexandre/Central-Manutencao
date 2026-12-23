"""Estilo visual e paleta oficiais do WinOptimus."""

STYLE = """
QWidget{color:#e5e7eb;font:13px 'Segoe UI';}
QWidget#root,QWidget#page,QDialog,QMessageBox,QInputDialog,QFileDialog{background:#121417}
QFrame#side{background:#1b1e24;border-radius:10px}
QFrame#card{background:#191c22;border:1px solid #2c3037;border-radius:10px}
QLabel#heading{font-size:19px;font-weight:600;color:#f1f5fb}
QLabel#section{font-size:14px;font-weight:600;color:#b8cbe3;padding-top:3px}
QLabel#success{color:#82d9bb;font-weight:600}
QLabel#warning{color:#f3c479;font-weight:600}
QLabel#error{color:#fa8484;font-weight:600}
QLabel#info{color:#91bdf9;font-weight:600}
QLabel#brand{font-size:16px;font-weight:600;color:#f1f5fb}
QLabel#metric{font-size:22px;font-weight:bold;color:#86bbff}
QLabel#sub{color:#a7b7ca;font-size:12px}
QPushButton,QComboBox,QLineEdit,QSpinBox{background:#232c38;border:1px solid #354150;border-radius:6px;padding:7px 10px}
QPushButton:disabled{color:#8290a3;background:#1b222c;border-color:#2a3441}
QPushButton#danger{background:#973d46;border:1px solid #b75b64;font-weight:600}
QPushButton#danger:hover{background:#b34a55}
QPushButton#action{text-align:left;padding:0;background:#1c2026;border:1px solid #303640;border-radius:8px}
QPushButton#action:hover{background:#253447;border-color:#527aa3}
QPushButton#action:focus{border-color:#91c5ff}
QLabel#actionIcon{background:#263344;border-radius:7px;border:none}
QLabel#actionTitle{color:#e5eaf0;font-weight:600;font-size:13px}
QLabel#actionDescription{color:#929eae;font-size:11px}
QPushButton:hover{background:#294672;border-color:#598bd1}
QPushButton#nav{background:transparent;text-align:left;border:none;padding:8px 10px}
QPushButton#nav:hover,QPushButton#nav:checked{background:#253b59;color:#91c2ff}
QPushButton#blue{background:#2563cd;border:none;font-weight:600}
QPushButton#blue:hover{background:#397fee}
QListWidget::item{padding:6px 5px;min-height:30px}
QProgressBar{border:0;border-radius:4px;background:#292f39;text-align:center;min-height:8px;color:#f1f5fb}
QProgressBar::chunk{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #3468ad,stop:1 #83c9ff);border-radius:4px}
QTabWidget::pane{border:1px solid #303640;border-radius:8px;background:#191c22}
QTabBar::tab{background:#1d2632;border-radius:6px;padding:9px 15px;margin-right:4px}
QTabBar::tab:selected{background:#253b59;color:#91c2ff}
QListWidget#appGrid{background:transparent}
QListWidget#appGrid::item{background:#191c22;border:1px solid #2c3037;border-radius:8px;padding:8px}
QListWidget#appGrid::item:hover{border-color:#527aa3}
QListWidget#appGrid::item:selected{background:#253b59;border-color:#527aa3}
QListWidget#appGrid::indicator{width:15px;height:15px;border:1px solid #527aa3;border-radius:3px;background:#232c38}
QListWidget#appGrid::indicator:checked{background:#2563cd;border:2px solid #86bbff}
QPushButton#filter:checked{background:#253b59;color:#91c2ff;border-color:#527aa3}
QSlider::groove:horizontal{background:#354150;height:6px;border-radius:3px}
QSlider::handle:horizontal{background:#86bbff;width:16px;margin:-5px 0;border-radius:8px}
QCheckBox{spacing:8px}
QCheckBox::indicator{width:15px;height:15px}
QTableWidget,QPlainTextEdit,QAbstractItemView{background:#191f27;alternate-background-color:#202731;border:none;selection-background-color:#275088}
QHeaderView::section{background:#263342;color:#e5e7eb;border:none;padding:8px}
QScrollArea,QScrollArea > QWidget,QWidget#scrollBody{border:none;background:#121417}
QScrollBar:vertical{width:9px;background:#171c22}
QScrollBar::handle:vertical{background:#425470;border-radius:4px;min-height:24px}
QToolTip{background:#28374c;color:white}
"""

CORES = {"sucesso": "#82d9bb", "aviso": "#f3c479", "erro": "#fa8484", "info": "#91bdf9"}

# A aparência escura continua padrão; o tema claro usa a mesma geometria.
CLARO = {
    "#e5e7eb":"#253548","#121417":"#f4f6fa","#1b1e24":"#e5ebf3","#191c22":"#ffffff",
    "#2c3037":"#d6dfeb","#f1f5fb":"#152a43","#b8cbe3":"#365474","#82d9bb":"#157451",
    "#f3c479":"#946016","#fa8484":"#a52836","#91bdf9":"#2761a0","#86bbff":"#245ca5",
    "#a7b7ca":"#586b82","#232c38":"#eaf0f8","#354150":"#cbd6e4","#8290a3":"#6e7d90",
    "#1b222c":"#e9edf2","#2a3441":"#d4deeb","#1c2026":"#ffffff","#303640":"#d1dce9",
    "#253447":"#e4edf9","#527aa3":"#638bbe","#91c5ff":"#3269aa","#263344":"#dce8f7",
    "#e5eaf0":"#20354f","#929eae":"#586c84","#294672":"#d5e5ff","#598bd1":"#437abf",
    "#253b59":"#d1e3fb","#91c2ff":"#244f85","#292f39":"#d8e2ed","#1d2632":"#e1e9f3",
    "#191f27":"#ffffff","#202731":"#eef3fa","#275088":"#c9ddf9","#263342":"#dce7f5",
    "#171c22":"#e8edf4","#425470":"#9aaec7","#28374c":"#2d435f",
}

def ler_tema():
    """Mantém preferência independente dos arquivos do atualizador."""
    from sistema import DATA
    try:valor=(DATA/"tema.txt").read_text(encoding="utf8").strip()
    except OSError:valor="escuro"
    return valor if valor in ("escuro","claro") else "escuro"

def aplicar_tema(app,valor):
    """Aplica a paleta mantendo as mesmas dimensões e a semântica de estado."""
    import re
    if valor not in ("escuro","claro"):raise ValueError("Tema inválido.")
    css=re.sub(r"#[0-9a-fA-F]{6}\b",lambda m:CLARO.get(m.group().lower(),m.group()),STYLE) if valor=="claro" else STYLE
    if valor=="claro":
        css+="QPushButton#blue,QPushButton#danger{color:white} QToolTip{color:white}"
    CORES.update({"sucesso": "#157451", "aviso":"#946016","erro":"#a52836","info":"#2761a0"} if valor=="claro" else
                 {"sucesso":"#82d9bb","aviso":"#f3c479","erro":"#fa8484","info":"#91bdf9"})
    app.setStyleSheet(css)

def salvar_tema(valor):
    """Salva atomicamente somente um valor permitido."""
    from PySide6.QtCore import QSaveFile,QIODevice
    from sistema import DATA
    if valor not in ("escuro","claro"):raise ValueError("Tema inválido.")
    DATA.mkdir(parents=True,exist_ok=True)
    f=QSaveFile(str(DATA/"tema.txt"));raw=valor.encode("ascii")
    if not f.open(QIODevice.WriteOnly) or f.write(raw)!=len(raw) or not f.commit():
        raise OSError("Não foi possível salvar o tema.")

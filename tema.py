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
QCheckBox{spacing:8px}
QCheckBox::indicator{width:15px;height:15px}
QTableWidget,QPlainTextEdit,QAbstractItemView{background:#191f27;alternate-background-color:#202731;border:none;selection-background-color:#275088}
QHeaderView::section{background:#263342;color:#e5e7eb;border:none;padding:8px}
QScrollArea{border:none;background:transparent}
QScrollBar:vertical{width:9px;background:#171c22}
QScrollBar::handle:vertical{background:#425470;border-radius:4px;min-height:24px}
QToolTip{background:#28374c;color:white}
"""

CORES = {"sucesso": "#82d9bb", "aviso": "#f3c479", "erro": "#fa8484", "info": "#91bdf9"}

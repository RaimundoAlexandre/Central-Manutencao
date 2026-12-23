"""Componentes reutilizáveis da interface e execução em segundo plano."""
from PySide6.QtCore import Qt, QThread, Signal, QPointF, QRectF, QSize, QEvent, QObject
from PySide6.QtGui import QIcon, QPainter, QColor, QPen, QPolygonF
from PySide6.QtWidgets import QLabel, QFrame, QHBoxLayout, QVBoxLayout, QPushButton, QWidget, QStyledItemDelegate
from sistema import ASSETS
from idioma import tr

# Centraliza tradução, estilo e renderização de texto não interpretado como HTML.
def label(s, style=""):
    x = QLabel(tr(s))
    x.setObjectName(style)
    x.setTextFormat(Qt.PlainText)
    return x

# Cria um cartão com espaçamento padronizado e retorna seu layout.
def box(layout, h=False, style="card", weight=0):
    w = QFrame()
    w.setObjectName(style)
    l = (QHBoxLayout if h else QVBoxLayout)(w)
    l.setContentsMargins(13, 11, 13, 11)
    l.setSpacing(9)
    layout.addWidget(w, weight)
    return l

# Conecta o callback sem repassar o argumento checked do Qt.
def button(title, fn, icon=None, style=""):
    b = QPushButton(tr(title))
    b.setObjectName(style)
    if icon is not None:
        b.setIcon(QIcon(str(ASSETS / f"icones/{icon}.svg")))
    b.setToolTip("Abrir " + title.strip() if style == "nav" else title)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda checked=False: fn())
    return b

# Executa tarefas fora da interface e devolve exceções como resultados.
class Job(QThread):
    result = Signal(object)

    def __init__(self, fn, parent):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            r = self.fn()
        except Exception as e:
            r = e
        self.result.emit(r)

# Mantém uma janela limitada de amostras para o gráfico de monitoramento.
class Curve(QWidget):
    def __init__(self):
        super().__init__()
        self.values = []
        self.setFixedHeight(32)

    def append(self, n):
        if n is not None:
            self.values = (self.values + [n])[-45:]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#17202c"))
        top = max([100, *self.values])
        pts = [
            QPointF(self.width() * (45 - len(self.values) + i) / 45, 29 - 26 * v / top)
            for i, v in enumerate(self.values)
        ]
        if len(pts) > 1:
            p.setPen(QPen(QColor("#478fff"), 2))
            p.drawPolyline(QPolygonF(pts))
        p.end()

# Representa um valor percentual sem criar componentes adicionais.
class Gauge(QWidget):
    def __init__(self):
        super().__init__()
        self.value=None
        self.setFixedSize(54,54)

    def set_value(self,value):
        self.value=value
        self.update()

    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        rect=QRectF(5,5,44,44)
        p.setPen(QPen(QColor("#303844"),5,Qt.SolidLine,Qt.RoundCap))
        p.drawArc(rect,0,360*16)
        if self.value is not None:
            p.setPen(QPen(QColor("#83c9ed"),5,Qt.SolidLine,Qt.RoundCap))
            p.drawArc(rect,90*16,-round(max(0,min(100,self.value))*360*16/100))
        p.end()

def painel(layout, titulo, subtitulo="", icone=None):
    """Cabeçalho compacto usado pelas ferramentas, respeitando a paleta global."""
    row=QHBoxLayout();row.setSpacing(12)
    if icone:
        marca=label("","actionIcon");marca.setFixedSize(46,46)
        marca.setPixmap(QIcon(str(ASSETS/f"icones/{icone}.svg")).pixmap(30,30))
        marca.setAlignment(Qt.AlignCenter);row.addWidget(marca)
    col=QVBoxLayout();col.setSpacing(3);col.addWidget(label(titulo,"heading"))
    if subtitulo:
        sub=label(subtitulo,"sub");sub.setWordWrap(True);col.addWidget(sub)
    row.addLayout(col,1);layout.addLayout(row)

class _CartoesDelegate(QStyledItemDelegate):
    """Ocupa a célula inteira, inclusive quando o texto da aplicação é curto."""
    def sizeHint(self, option, index):
        tamanho=self.parent().gridSize()
        return QSize(max(1,tamanho.width()-8),max(1,tamanho.height()-8))

class _GradeResponsiva(QObject):
    """Ajusta a largura das duas colunas ao viewport, sem refazer a lista."""
    def __init__(self,lista,altura):
        super().__init__(lista);self.lista=lista;self.altura=altura
        lista.viewport().installEventFilter(self)
    def eventFilter(self,obj,event):
        if event.type()==QEvent.Resize:
            w=event.size().width()
            novo=QSize(max(1,(w-8)//2 if w>=480 else w-8),self.altura)
            if self.lista.gridSize()!=novo:self.lista.setGridSize(novo)
        return super().eventFilter(obj,event)

def configurar_grade(lista, largura=380, altura=64):
    """Grade de cartões com fluxo horizontal e rolagem vertical."""
    from PySide6.QtWidgets import QListView
    lista.setViewMode(QListView.ListMode)
    lista.setFlow(QListView.LeftToRight)
    lista.setWrapping(True)
    lista.setResizeMode(QListView.Adjust)
    lista.setMovement(QListView.Static)
    lista.setGridSize(QSize(largura,altura))
    lista.setSpacing(4)
    lista.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    lista.setWordWrap(True)
    lista.setObjectName("appGrid")
    lista.setItemDelegate(_CartoesDelegate(lista))
    lista._grade_responsiva=_GradeResponsiva(lista,altura)

def cartao_grade(grid, i, titulo, icone=None):
    """Mesmo cartão e geometria para controles de configuração em duas colunas."""
    frame=QFrame();frame.setObjectName("card")
    v=QVBoxLayout(frame);v.setContentsMargins(13,11,13,11);v.setSpacing(9)
    header=QHBoxLayout()
    if icone:
        simb=label("");simb.setPixmap(QIcon(str(ASSETS/f"icones/{icone}.svg")).pixmap(22,22));header.addWidget(simb)
    header.addWidget(label(titulo,"section"),1);v.addLayout(header)
    grid.addWidget(frame,i//2,i%2)
    return v

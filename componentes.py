"""Componentes reutilizáveis da interface e execução em segundo plano."""
from PySide6.QtCore import Qt, QThread, Signal, QPointF, QRectF
from PySide6.QtGui import QIcon, QPainter, QColor, QPen, QPolygonF
from PySide6.QtWidgets import QLabel, QFrame, QHBoxLayout, QVBoxLayout, QPushButton, QWidget
from sistema import ASSETS
from idioma import tr

def label(s, style=""):
    x = QLabel(tr(s))
    x.setObjectName(style)
    x.setTextFormat(Qt.PlainText)
    return x

def box(layout, h=False, style="card", weight=0):
    w = QFrame()
    w.setObjectName(style)
    l = (QHBoxLayout if h else QVBoxLayout)(w)
    l.setContentsMargins(13, 11, 13, 11)
    l.setSpacing(9)
    layout.addWidget(w, weight)
    return l

def button(title, fn, icon=None, style=""):
    b = QPushButton(tr(title))
    b.setObjectName(style)
    if icon is not None:
        b.setIcon(QIcon(str(ASSETS / f"icones/{icon}.svg")))
    b.setToolTip("Abrir " + title.strip() if style == "nav" else title)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda checked=False: fn())
    return b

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

"""Ilustrações locais da proposta visual oficial, sem dependência externa.

A imagem é decorativa: nunca representa o hardware efetivamente instalado,
uma medição de desempenho ou uma certificação de segurança.
"""
from pathlib import Path
from PySide6.QtCore import Qt,QRectF
from PySide6.QtGui import QPixmap,QPainter,QColor,QLinearGradient,QRadialGradient
from PySide6.QtWidgets import QLabel,QSizePolicy,QFrame

PASTA = Path(__file__).resolve().parent / "icones" / "redesign"


def ilustracao(nome, largura, altura):
    """Carrega arte estática local preservando proporção e tamanho lógico."""
    arte = QLabel()
    arte.setObjectName("ilustracaoRedesign")
    arte.setAlignment(Qt.AlignCenter)
    arte.setSizePolicy(QSizePolicy.Fixed,QSizePolicy.Fixed)
    arte.setFixedSize(largura,altura)
    pix = QPixmap(str(PASTA / (nome + ".png")))
    if not pix.isNull():
        dpr=arte.devicePixelRatioF()
        preparado=pix.scaled(round(largura*dpr),round(altura*dpr),Qt.KeepAspectRatio,Qt.SmoothTransformation)
        preparado.setDevicePixelRatio(dpr);arte.setPixmap(preparado)
    arte.setAccessibleName("Ilustração de " + nome)
    arte.setToolTip("Ilustração visual; não representa uma leitura do sistema.")
    return arte

class BannerIntegrado(QFrame):
    """Composição única em cache: brilho de fundo e monitor com máscara alfa.

    Os textos e controles continuam sendo widgets; cache limitado a um pixmap
    por banner e regenerado apenas ao mudar geometria, escala, tema ou arte.
    """
    def __init__(self,parent=None):
        super().__init__(parent)
        self._composicao=None
        self._chave=None
        self._arte=QPixmap(str(PASTA/"monitor.png"))
        self.exibir_arte=True

    def mostrar_arte(self,mostrar):
        """Oculta a ilustração em largura compacta sem retirar a luz do banner."""
        if self.exibir_arte!=bool(mostrar):
            self.exibir_arte=bool(mostrar);self.update()

    def paintEvent(self,event):
        """Pinta decoração atrás dos widgets filhos, sem efeitos animados."""
        super().paintEvent(event)
        from tema import tema_atual
        w,h=self.width(),self.height()
        if w<4 or h<4:return
        dpr=self.devicePixelRatioF();escuro=tema_atual()=="escuro"
        chave=(w,h,dpr,escuro,self.exibir_arte)
        if chave!=self._chave:
            self._chave=chave
            pm=QPixmap(max(1,round(w*dpr)),max(1,round(h*dpr)));pm.setDevicePixelRatio(dpr);pm.fill(Qt.transparent)
            p=QPainter(pm);p.setRenderHint(QPainter.Antialiasing);p.setRenderHint(QPainter.SmoothPixmapTransform)
            luz=QRadialGradient(.86*w,.86*h,.65*w)
            luz.setColorAt(0,QColor(26,118,225,82 if escuro else 40));luz.setColorAt(.52,QColor(18,91,186,29));luz.setColorAt(1,Qt.transparent)
            p.fillRect(QRectF(2,2,w-4,h-4),luz)
            trilho=QLinearGradient(0,0,w,h)
            trilho.setColorAt(0,Qt.transparent);trilho.setColorAt(.58,QColor(30,100,192,12));trilho.setColorAt(1,QColor(85,64,210,30 if escuro else 15))
            p.fillRect(QRectF(2,2,w-4,h-4),trilho)
            if self.exibir_arte and not self._arte.isNull():
                aw=min(.47*w,3.1*h);ah=h-4
                arte=QPixmap(max(1,round(aw*dpr)),max(1,round(ah*dpr)));arte.setDevicePixelRatio(dpr);arte.fill(Qt.transparent)
                q=QPainter(arte);q.setRenderHint(QPainter.SmoothPixmapTransform)
                escala=min(aw/self._arte.width(),ah/self._arte.height())
                dw,dh=self._arte.width()*escala,self._arte.height()*escala
                q.drawPixmap(QRectF(aw-dw,(ah-dh)/2,dw,dh),self._arte,QRectF(self._arte.rect()))
                q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                mascara=QLinearGradient(0,0,aw,0);mascara.setColorAt(0,Qt.transparent);mascara.setColorAt(.22,QColor(255,255,255,180));mascara.setColorAt(.42,Qt.white);mascara.setColorAt(.92,Qt.white);mascara.setColorAt(1,Qt.transparent)
                q.fillRect(QRectF(0,0,aw,ah),mascara)
                mascara_y=QLinearGradient(0,0,0,ah);mascara_y.setColorAt(0,Qt.transparent);mascara_y.setColorAt(.12,Qt.white);mascara_y.setColorAt(.88,Qt.white);mascara_y.setColorAt(1,Qt.transparent)
                q.fillRect(QRectF(0,0,aw,ah),mascara_y);q.end()
                p.drawPixmap(QRectF(w-aw-3,2,aw,ah),arte,QRectF(0,0,arte.width(),arte.height()))
            p.end();self._composicao=pm
        p=QPainter(self);p.drawPixmap(0,0,self._composicao);p.end()

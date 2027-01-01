"""Ilustrações locais da proposta visual oficial, sem dependência externa.

A imagem é decorativa: nunca representa o hardware efetivamente instalado,
uma medição de desempenho ou uma certificação de segurança.
"""
from pathlib import Path
from PySide6.QtCore import Qt,QRectF
from PySide6.QtGui import QPixmap,QPainter,QColor,QLinearGradient,QRadialGradient,QPainterPath,QPen,QBrush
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
            # Uma única superfície: curvas atravessam o cartão e passam
            # atrás do monitor recortado, sem carregar o fundo retangular.
            limite=QPainterPath();limite.addRoundedRect(QRectF(2,2,w-4,h-4),8,8)
            p.setClipPath(limite)
            luz=QRadialGradient(.82*w,.94*h,.63*w)
            luz.setColorAt(0,QColor(35,110,245,100 if escuro else 39))
            luz.setColorAt(.5,QColor(23,75,171,45 if escuro else 17));luz.setColorAt(1,Qt.transparent)
            p.fillRect(QRectF(0,0,w,h),luz)
            for deslocamento,cor in ((0.0,(16,164,255)),(.20,(53,76,236)),(.37,(133,76,246))):
                trilho=QPainterPath();trilho.moveTo(0,h*(1.04+deslocamento))
                trilho.cubicTo(.30*w,h*(1.07+deslocamento),.46*w,h*(.72+deslocamento),.61*w,h*(.63+deslocamento))
                trilho.cubicTo(.78*w,h*(.36+deslocamento),.88*w,h*(.10+deslocamento),w,h*(.55+deslocamento))
                faixa=QPainterPath(trilho);faixa.lineTo(w,h);faixa.lineTo(0,h);faixa.closeSubpath()
                grad=QLinearGradient(0,0,w,0)
                grad.setColorAt(0,Qt.transparent);grad.setColorAt(.30,QColor(*cor,12))
                grad.setColorAt(.70,QColor(*cor,54 if escuro else 25));grad.setColorAt(1,QColor(*cor,90 if escuro else 30))
                p.fillPath(faixa,grad)
                brilho=QLinearGradient(0,0,w,0);brilho.setColorAt(0,Qt.transparent)
                brilho.setColorAt(.35,QColor(*cor,13));brilho.setColorAt(.80,QColor(*cor,130 if escuro else 55))
                brilho.setColorAt(1,QColor(*cor,70 if escuro else 28))
                for largura,alpha in ((7,.12),(3,.28),(1.2,1)):
                    p.setOpacity(alpha);p.setPen(QPen(QBrush(brilho),largura));p.drawPath(trilho)
                p.setOpacity(1)
            if self.exibir_arte and not self._arte.isNull():
                # O PNG original contém o monitor e o antigo fundo.
                # Recortar apenas o contorno do monitor e do pedestal no espaço
                # de origem (310 x 114), preservando pixels e proporções da arte.
                escala=min(h*.94/114,w*.22/145)
                x=w-18-234*escala;y=(h-114*escala)/2
                p.save();p.translate(x,y);p.scale(escala,escala)
                contorno=QPainterPath();contorno.moveTo(104,8);contorno.lineTo(231,0)
                contorno.quadTo(235,0,234,7);contorno.lineTo(226,88)
                contorno.quadTo(225,94,215,95);contorno.lineTo(193,96);contorno.lineTo(193,105)
                contorno.lineTo(210,109);contorno.lineTo(210,113);contorno.lineTo(150,113)
                contorno.lineTo(150,108);contorno.lineTo(166,104);contorno.lineTo(166,94)
                contorno.lineTo(97,90);contorno.quadTo(94,89,96,83);contorno.closeSubpath()
                p.setClipPath(contorno,Qt.IntersectClip)
                p.drawPixmap(QRectF(0,0,310,114),self._arte,QRectF(self._arte.rect()))
                p.restore()
            p.end();self._composicao=pm
        p=QPainter(self);p.drawPixmap(0,0,self._composicao);p.end()

"""Componentes reutilizáveis da interface e execução em segundo plano."""
from PySide6.QtCore import Qt, QThread, Signal, QPointF, QRectF, QSize, QEvent, QObject
from PySide6.QtGui import QIcon, QPainter, QColor, QPen, QPolygonF, QPixmap, QFontMetrics, QLinearGradient, QPainterPath
from PySide6.QtWidgets import QLabel, QFrame, QHBoxLayout, QVBoxLayout, QPushButton, QWidget, QStyledItemDelegate, QProgressBar, QCheckBox, QScrollArea, QSizePolicy, QDialog
from sistema import ASSETS
from idioma import tr
from functools import lru_cache
import re
from tema import ESPACO, tom, tema_atual, cor_inicio

@lru_cache(maxsize=128)
def _icone(nome, tema, cor):
    """Recolore somente os SVG monocromáticos locais; mantém a marca original."""
    caminho = ASSETS / "icones" / f"{nome}.svg"
    try:
        dados = caminho.read_bytes()
    except OSError:
        return QIcon()
    cores = set(re.findall(rb"#[0-9a-fA-F]{6}\b", dados))
    if len(cores) != 1 or nome in ("check", "mixed", "central"):
        return QIcon(str(caminho))
    dados = dados.replace(next(iter(cores)), cor.encode("ascii"))
    pix = QPixmap()
    # O SVG dos ícones tem viewBox 24x24; renderizar em resolução superior
    # preserva nitidez quando o Qt reduz a imagem em diferentes escalas.
    from PySide6.QtSvg import QSvgRenderer
    renderer = QSvgRenderer(dados)
    if not renderer.isValid():
        return QIcon(str(caminho))
    pix = QPixmap(96, 96)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    renderer.render(painter)
    painter.end()
    return QIcon(pix)


def icone(nome):
    """Ícone local com contraste apropriado ao tema ativo."""
    return _icone(str(nome), tema_atual(), tom("icone"))


class RotuloElidido(QLabel):
    """Rótulo de uma linha, com reticências e conteúdo integral no tooltip."""
    def __init__(self,texto="",style=""):
        super().__init__()
        self.integral=""
        self.setObjectName(style)
        self.setTextFormat(Qt.PlainText)
        self.setMinimumWidth(0)
        from PySide6.QtWidgets import QSizePolicy
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.setText(tr(texto))

    def setText(self,texto):
        self.integral=str(texto)
        self.setToolTip(self.integral)
        self.atualizar()

    def atualizar(self):
        if hasattr(self,"integral"):
            largura=max(1,self.contentsRect().width())
            super().setText(QFontMetrics(self.font()).elidedText(self.integral,Qt.ElideRight,largura))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.atualizar()

    def changeEvent(self,event):
        super().changeEvent(event)
        if event.type() in (QEvent.FontChange,QEvent.StyleChange):
            self.atualizar()



class DescricaoCartao(QLabel):
    """Apresenta até duas linhas completas; texto integral permanece no tooltip.

    A altura disponível pode diminuir quando o título ocupa duas linhas.
    Em vez de cortar a metade de uma linha, usa reticências no espaço real.
    """
    def __init__(self, texto):
        super().__init__(tr(texto))
        self.setObjectName("actionDescription")
        self.setTextFormat(Qt.PlainText)
        self.setWordWrap(True)
        self.setMaximumHeight(28)

    def paintEvent(self, event):
        fm = QFontMetrics(self.font())
        rect = self.contentsRect()
        largura = rect.width()
        limite = min(2, rect.height() // max(1, fm.lineSpacing()))
        if largura <= 0 or limite <= 0:
            return
        restante = " ".join(self.text().split())
        linhas = []
        for indice in range(limite):
            if not restante:
                break
            if indice == limite-1 or fm.horizontalAdvance(restante) <= largura:
                linhas.append(fm.elidedText(restante, Qt.ElideRight, largura))
                break
            corte = 0
            for palavra in restante.split(" "):
                fim = corte + (1 if corte else 0) + len(palavra)
                if fm.horizontalAdvance(restante[:fim]) > largura:
                    break
                corte = fim
            if not corte:
                linhas.append(fm.elidedText(restante, Qt.ElideRight, largura))
                break
            linhas.append(restante[:corte])
            restante = restante[corte:].lstrip()
        p = QPainter(self)
        p.setPen(QColor(tom("secundario")))
        p.setFont(self.font())
        y = rect.top() + max(0,(rect.height()-len(linhas)*fm.lineSpacing())//2) + fm.ascent()
        for linha in linhas:
            p.drawText(rect.left(), y, linha)
            y += fm.lineSpacing()
        p.end()



class IconeLabel(QLabel):
    """Atualiza o pictograma quando o tema muda, sem reconstruir a tela."""
    def __init__(self, nome, tamanho, style="", quadro=None, acento=None):
        """Acento opcional do painel inicial; demais chamadas mantêm o ícone original."""
        super().__init__()
        self.nome, self.tamanho, self.acento = nome, tamanho, acento
        if acento:self.setProperty("acentoInicio",acento)
        self.setObjectName(style)
        self.setAlignment(Qt.AlignCenter)
        if quadro:
            self.setFixedSize(quadro, quadro)
        self.atualizar()

    def atualizar(self):
        escala = self.devicePixelRatioF()
        cor = cor_inicio(self.acento) if self.acento else tom("icone")
        self.setPixmap(_icone(str(self.nome),tema_atual(),cor).pixmap(QSize(self.tamanho,self.tamanho), escala))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.PaletteChange, QEvent.StyleChange) and hasattr(self, "nome"):
            self.atualizar()


class Botao(QPushButton):
    """Botão compatível com o existente, com ícone adaptável ao tema."""
    def __init__(self, titulo, nome_icone):
        super().__init__(titulo)
        self.nome_icone = nome_icone
        if nome_icone is not None:
            self.atualizar_icone()

    def atualizar_icone(self):
        """Em botões principais, usa o mesmo contraste do texto branco."""
        cor = tom("botao_texto") if self.objectName() in ("blue","danger") else tom("icone")
        self.setIcon(_icone(str(self.nome_icone), tema_atual(), cor))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.PaletteChange, QEvent.StyleChange) and getattr(self,"nome_icone",None) is not None:
            self.atualizar_icone()


def colunas_legiveis(tabela, principal, limites=None):
    """Reserva espaço ao texto principal, sem esconder conteúdo essencial.

    As demais colunas são limitadas pela fonte e pelo tipo de dado; tooltips,
    detalhes e rolagem interna preservam valores que não cabem.
    """
    from PySide6.QtWidgets import QHeaderView
    h=tabela.horizontalHeader();h.setStretchLastSection(False);h.setResizeContentsPrecision(80)
    h.setSectionResizeMode(QHeaderView.Interactive)
    h.setSectionResizeMode(principal,QHeaderView.Stretch)
    tabela.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    tabela.setTextElideMode(Qt.ElideRight)
    fm=tabela.fontMetrics()
    for j in range(tabela.columnCount()):
        if j==principal or tabela.isColumnHidden(j):continue
        item=tabela.horizontalHeaderItem(j)
        cabecalho=fm.horizontalAdvance(item.text())+26 if item else 75
        cap=(limites or {}).get(j,150)
        tabela.setColumnWidth(j,max(cabecalho,min(cap,max(75,tabela.sizeHintForColumn(j)))))

def barra_progresso(altura=18, indeterminado=False, texto=True):
    """Cria barra real; não estima progresso nem modifica a tarefa associada."""
    barra = QProgressBar()
    barra.setFixedHeight(altura)
    barra.setRange(0, 0 if indeterminado else 100)
    barra.setTextVisible(texto and not indeterminado)
    return barra


# Centraliza tradução, estilo e renderização de texto não interpretado como HTML.
def label(s, style=""):
    x = QLabel(tr(s))
    x.setObjectName(style)
    x.setTextFormat(Qt.PlainText)
    return x


class Interruptor(QCheckBox):
    """Controle acessível: posição central indica preferência não configurada."""
    def __init__(self, texto=""):
        super().__init__(tr(texto))
        self.setObjectName("interruptor")

    def nextCheckState(self):
        """Uma escolha sempre é explícita; estado ausente não é um terceiro ajuste."""
        self.setCheckState(Qt.Unchecked if self.checkState()==Qt.Checked else Qt.Checked)

# Cria um cartão com espaçamento padronizado e retorna seu layout.
def box(layout, h=False, style="card", weight=0):
    w = QFrame()
    w.setObjectName(style)
    l = (QHBoxLayout if h else QVBoxLayout)(w)
    l.setContentsMargins(ESPACO["cartao_x"], ESPACO["cartao_y"], ESPACO["cartao_x"], ESPACO["cartao_y"])
    l.setSpacing(ESPACO["medio"])
    layout.addWidget(w, weight)
    return l

# Conecta o callback sem repassar o argumento checked do Qt.
def button(title, fn, icon=None, style=""):
    b = Botao(tr(title), icon)
    b.setObjectName(style)
    if icon is not None:
        b.atualizar_icone()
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
    def __init__(self, acento=None):
        """Acento opcional ativa preenchimento luminoso apenas no Início."""
        super().__init__()
        self.acento = acento
        self.values = []
        self.setFixedHeight(32)

    def append(self, n):
        if n is not None:
            self.values = (self.values + [n])[-45:]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.acento:
            p.fillRect(self.rect(), QColor(tom("fundo_grafico")))
        top = max([100, *self.values])
        pts = [
            QPointF(self.width() * (45 - len(self.values) + i) / 45, max(1,self.height()-3) - max(1,self.height()-6) * v / top)
            for i, v in enumerate(self.values)
        ]
        if len(pts) > 1:
            cor=QColor(cor_inicio(self.acento) if self.acento else tom("grafico"))
            if self.acento:
                # Preenchimento translúcido e halo de traço, sem blur ou efeitos vivos.
                area=QPainterPath(pts[0]);area.lineTo(pts[0].x(),self.height());area.lineTo(pts[-1].x(),self.height())
                for ponto in reversed(pts):area.lineTo(ponto)
                area.closeSubpath();grad=QLinearGradient(0,0,0,self.height())
                cima=QColor(cor);cima.setAlpha(92);baixo=QColor(cor);baixo.setAlpha(0)
                grad.setColorAt(0,cima);grad.setColorAt(1,baixo);p.fillPath(area,grad)
                halo=QColor(cor);halo.setAlpha(36);p.setPen(QPen(halo,5,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin));p.drawPolyline(QPolygonF(pts))
            p.setPen(QPen(cor,1.8 if self.acento else 2,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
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
        p.setPen(QPen(QColor(tom("trilho")),5,Qt.SolidLine,Qt.RoundCap))
        p.drawArc(rect,0,360*16)
        if self.value is not None:
            p.setPen(QPen(QColor(tom("grafico")),5,Qt.SolidLine,Qt.RoundCap))
            p.drawArc(rect,90*16,-round(max(0,min(100,self.value))*360*16/100))
        p.end()

def area_interna(conteudo):
    """Área única de conteúdo, mantendo cabeçalhos e abas externos fixos."""
    area=QScrollArea();area.setObjectName("conteudoModerno")
    area.setWidgetResizable(True)
    area.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    area.setWidget(conteudo)
    return area


def painel(layout, titulo, subtitulo="", icone=None):
    """Cabeçalho compacto usado pelas ferramentas, respeitando a paleta global."""
    # Diálogos de ferramentas recebem o mesmo cabeçalho destacado dos painéis.
    # Em Programas e Início o cabeçalho aprovado permanece intacto.
    dono=layout.parentWidget()
    if (isinstance(dono,QDialog) and not dono.property("visualProgramas")
            and type(dono).__name__ not in ("PainelProgramas","CatalogoIntegrado","NativosIntegrados")):
        dono.setProperty("visualModerno",True)
        row=box(layout,True,"cabecalhoModerno")
        row.setContentsMargins(12,8,12,8)
    else:
        row=QHBoxLayout()
        layout.addLayout(row)
    row.setSpacing(12)
    if icone:
        marca=IconeLabel(icone,30,"actionIcon",46);row.addWidget(marca)
    col=QVBoxLayout();col.setSpacing(3);col.addWidget(label(titulo,"heading"))
    if subtitulo:
        sub=label(subtitulo,"sub");sub.setWordWrap(True);col.addWidget(sub)
    row.addLayout(col,1)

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
        if event.type() in (QEvent.Resize,QEvent.Show):
            w=event.size().width() if event.type()==QEvent.Resize else obj.width()
            # O Qt reserva espaçamento em ambos os lados de cada célula.
            # Considere duas células completas para não perder a segunda
            # coluna quando barras ou o tema mudam a largura disponível.
            # 360 px lógicos ainda admitem duas células compactas; a escala
            # do Windows pode reduzir o viewport mesmo em janelas de 1024 px.
            margem=4*self.lista.spacing()+8
            novo=QSize(max(1,(w-margem)//2 if w>=360 else w-2*self.lista.spacing()-4),self.altura)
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
    v=QVBoxLayout(frame);v.setContentsMargins(ESPACO["cartao_x"],ESPACO["cartao_y"],ESPACO["cartao_x"],ESPACO["cartao_y"]);v.setSpacing(ESPACO["medio"])
    header=QHBoxLayout()
    if icone:
        simb=IconeLabel(icone,22);header.addWidget(simb)
    # O título pode ocupar duas linhas nas colunas compactas, sem ampliar o diálogo.
    nome=label(titulo,"section");nome.setWordWrap(True);header.addWidget(nome,1);v.addLayout(header)
    grid.addWidget(frame,i//2,i%2)
    return v

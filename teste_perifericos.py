"""Teste de periféricos restrito à janela em foco, sem ganchos globais ou registro de teclas."""
import ctypes as C
from ctypes import wintypes as W
from time import monotonic
from collections import deque
from PySide6.QtCore import Qt,QEvent,QTimer,QRectF
from PySide6.QtGui import QPainter,QColor,QPen,QPainterPath
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QGridLayout,QTabWidget,QWidget,QPushButton
from componentes import painel,box,button,label
from tema import estado_visual,tom

# Scan codes do conjunto de teclado PC, incluindo extensão E0 no bit 8.
# ABNT2: tecla extra à esquerda do Z (0x56) e /? à esquerda do Shift direito (0x73).
ROWS=[
[(1,"Esc"),(59,"F1"),(60,"F2"),(61,"F3"),(62,"F4"),(63,"F5"),(64,"F6"),(65,"F7"),(66,"F8"),(67,"F9"),(68,"F10"),(87,"F11"),(88,"F12"),(0x137,"PrtSc"),(70,"Scroll"),(0x145,"Pause")],
[(41,"'"),(2,"1"),(3,"2"),(4,"3"),(5,"4"),(6,"5"),(7,"6"),(8,"7"),(9,"8"),(10,"9"),(11,"0"),(12,"-"),(13,"="),(14,"Backspace")],
[(15,"Tab"),(16,"Q"),(17,"W"),(18,"E"),(19,"R"),(20,"T"),(21,"Y"),(22,"U"),(23,"I"),(24,"O"),(25,"P"),(26,"´"),(27,"["),(28,"Enter")],
[(58,"Caps"),(30,"A"),(31,"S"),(32,"D"),(33,"F"),(34,"G"),(35,"H"),(36,"J"),(37,"K"),(38,"L"),(39,"Ç"),(40,"~"),(43,"]")],
[(42,"Shift E"),(86,"\\ "),(44,"Z"),(45,"X"),(46,"C"),(47,"V"),(48,"B"),(49,"N"),(50,"M"),(51,","),(52,"."),(53,";"),(115,"/?"),(54,"Shift D")],
[(29,"Ctrl E"),(0x15b,"Win E"),(56,"Alt"),(57,"Espaço"),(0x138,"AltGr"),(0x15c,"Win D"),(0x15d,"Menu"),(0x11d,"Ctrl D")]]
EXTRAS=[[(0x152,"Ins"),(0x147,"Home"),(0x149,"PgUp"),(69,"Num"),(0x135,"/"),(55,"*"),(74,"-")],
[(0x153,"Del"),(0x14f,"End"),(0x151,"PgDn"),(71,"7"),(72,"8"),(73,"9"),(78,"+")],
[(0x148,"↑"),(0x14b,"←"),(0x150,"↓"),(75,"4"),(76,"5"),(77,"6"),(0x11c,"Enter")],
[(0x14d,"→"),(79,"1"),(80,"2"),(81,"3"),(82,"0"),(83,","),(126,".")]]
# ANSI de 104 teclas: mesmos scan codes físicos, sem as três teclas adicionais ABNT2.
# O leiaute Estados Unidos (Internacional) usa as mesmas posições ANSI.
ANSI_ROTULOS={41:"` ~",26:"[ {",27:"] }",43:"\\ |",39:"; :",40:"' \"",53:"/ ?",83:".",0x138:"AltGr"}
ROWS_ANSI=[[(scan,ANSI_ROTULOS.get(scan,nome)) for scan,nome in row if scan not in (86,115)] for row in ROWS]
# ANSI: barra invertida na fileira do Q e Enter na fileira do A.
ROWS_ANSI[2][-1],ROWS_ANSI[3][-1]=ROWS_ANSI[3][-1],ROWS_ANSI[2][-1]
EXTRAS_ANSI=[[(scan,ANSI_ROTULOS.get(scan,nome)) for scan,nome in row if scan!=126] for row in EXTRAS]

def codigo_fisico(make, flags, vk):
    """Converte RAWKEYBOARD para as chaves físicas já usadas pelos dois mapas."""
    if vk==0xff or make==0xff:return None
    if vk==0x13:return 0x145  # Pause: sequência E1, sem release em alguns dispositivos.
    if vk==0x2c:return 0x137  # Snapshot, inclusive evento apenas de liberação.
    if vk==0x90:return 69    # Num Lock, distinto de Pause.
    if not make or flags&4 or (flags&2 and make in (0x2a,0x36)):return None
    return (make&0x7f)|(0x100 if flags&2 else 0)

class Teclado(QWidget):
    """Mapa físico indicativo; cada instância registra apenas seus próprios eventos."""
    def __init__(self, rows=ROWS, extras=EXTRAS):
        super().__init__();self.setFocusPolicy(Qt.StrongFocus)
        self.teclas={};self.testadas=set();self.ativas=set();self.repeticoes=0;self.raw_ativo=False
        l=QVBoxLayout(self);l.setContentsMargins(4,4,4,4);l.setSpacing(4)
        self.info=label("Clique nesta área e pressione as teclas. Atalhos reservados ao Windows podem não chegar ao app.","sub");self.info.setWordWrap(True);l.addWidget(self.info)
        card=box(l);card.setContentsMargins(6,5,6,5);card.setSpacing(3)
        for row in rows:
            r=QHBoxLayout();r.setSpacing(3);card.addLayout(r)
            for scan,nome in row:self.criar(r,scan,nome)
        extra=box(l);extra.setContentsMargins(6,5,6,5);extra.setSpacing(3)
        for row in extras:
            r=QHBoxLayout();r.setSpacing(3);extra.addLayout(r)
            for scan,nome in row:self.criar(r,scan,nome)
        self.estado=label(f"0/{len(self.teclas)} testadas • 0 pressionadas • 0 autorrepetições","section");l.addWidget(self.estado)
        r=QHBoxLayout();r.addWidget(button("Reiniciar teste",self.limpar));r.addStretch();l.addLayout(r)
        l.addStretch()
    def criar(self,row,scan,nome):
        b=QPushButton(nome);b.setFocusPolicy(Qt.NoFocus);b.setAutoDefault(False);b.setMinimumWidth(0);b.setToolTip(nome);b.setStyleSheet("padding:3px 2px;")
        b.clicked.connect(lambda _=False:self.setFocus());self.teclas[scan]=b;row.addWidget(b,3 if scan==57 else 1)
    def pintar(self,scan):
        b=self.teclas.get(scan)
        if b:
            b.setObjectName("blue" if scan in self.ativas else "")
            b.setStyleSheet("padding:3px 2px;"+("background:#217347;color:white;" if scan in self.testadas and scan not in self.ativas else ""))
            b.style().unpolish(b);b.style().polish(b);b.update()
    def registrar(self,scan,premida,repeticao=False):
        """Atualiza somente posições conhecidas e trata teclas de pulso."""
        if scan not in self.teclas:return
        if premida:
            if repeticao or scan in self.ativas:self.repeticoes+=1
            else:self.testadas.add(scan);self.ativas.add(scan)
            if scan==0x145:self.ativas.discard(scan)
        elif not repeticao:
            if scan==0x137:self.testadas.add(scan)
            self.ativas.discard(scan)
        self.pintar(scan)
        self.estado.setText(f"{len(self.testadas)}/{len(self.teclas)} testadas • {len(self.ativas)} pressionadas • {self.repeticoes} autorrepetições")
    def evento(self,e,premida):
        """Fallback Qt quando Raw Input não está disponível; evita contagem dupla."""
        if not self.raw_ativo:
            scan=int(e.nativeScanCode())&0x1ff
            if e.key()==Qt.Key_Print:scan=0x137
            elif e.key()==Qt.Key_Pause:scan=0x145
            elif e.key()==Qt.Key_NumLock:scan=69
            elif not (e.modifiers()&Qt.KeypadModifier) and e.key() in (
                    Qt.Key_Insert,Qt.Key_Home,Qt.Key_PageUp,Qt.Key_Delete,Qt.Key_End,
                    Qt.Key_PageDown,Qt.Key_Up,Qt.Key_Left,Qt.Key_Down,Qt.Key_Right):
                if scan in (0x52,0x47,0x49,0x53,0x4f,0x51,0x48,0x4b,0x50,0x4d):scan|=0x100
            self.registrar(scan,premida,e.isAutoRepeat())
        e.accept()
    def event(self,e):
        if e.type()==QEvent.ShortcutOverride:e.accept();return True
        if e.type()==QEvent.KeyPress:self.evento(e,True);return True
        if e.type()==QEvent.KeyRelease:self.evento(e,False);return True
        return super().event(e)
    def mousePressEvent(self,e):self.setFocus();super().mousePressEvent(e)
    def focusOutEvent(self,e):
        anteriores=set(self.ativas);self.ativas.clear()
        for scan in anteriores:self.pintar(scan)
        self.estado.setText(f"{len(self.testadas)}/{len(self.teclas)} testadas • 0 pressionadas • {self.repeticoes} autorrepetições")
        super().focusOutEvent(e)
    def limpar(self):
        self.ativas.clear();self.testadas.clear();self.repeticoes=0
        for scan in self.teclas:self.pintar(scan)
        self.estado.setText(f"0/{len(self.teclas)} testadas • 0 pressionadas • 0 autorrepetições");self.setFocus()

class DesenhoMouse(QWidget):
    """Representação vetorial dos botões, colorida conforme o teste."""
    def __init__(self,area):
        super().__init__(area);self.area=area;self.setMinimumHeight(130)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        escala=min(self.width()/180,self.height()/230);p.translate((self.width()-180*escala)/2,(self.height()-230*escala)/2);p.scale(escala,escala)
        p.setPen(QPen(QColor(tom("borda")),2));p.setBrush(QColor(tom("superficie")));p.drawRoundedRect(QRectF(25,5,130,220),58,58)
        def parte(k,r):
            cor="#2563eb" if self.area.press.get(k) else "#217347" if k in self.area.testados else tom("cartao")
            p.setBrush(QColor(cor));p.drawRoundedRect(r,12,12)
        parte(Qt.LeftButton,QRectF(34,15,54,89));parte(Qt.RightButton,QRectF(92,15,54,89))
        parte(Qt.MiddleButton,QRectF(80,35,20,48))
        parte(Qt.BackButton,QRectF(17,92,15,35));parte(Qt.ForwardButton,QRectF(17,130,15,35))
        p.end()

class AreaMouse(QWidget):
    """Área interativa; acompanha botões, rolagem e movimento sem captura externa."""
    def __init__(self):
        super().__init__();self.setMouseTracking(True);self.setMinimumHeight(150)
        self.setObjectName("card");self.press={};self.testados=set();self.rodas=[0,0];self.mov=0
        self.ultimo=None;self.amostras=deque(maxlen=2048)
        l=QVBoxLayout(self);l.addWidget(label("Mova o mouse e teste os botões nesta área","heading"))
        self.desenho=DesenhoMouse(self);l.addWidget(self.desenho,1)
        self.btns={};r=QHBoxLayout();l.addLayout(r)
        for k,n in ((Qt.LeftButton,"Esquerdo"),(Qt.MiddleButton,"Central"),(Qt.RightButton,"Direito"),(Qt.BackButton,"Lateral 1"),(Qt.ForwardButton,"Lateral 2")):
            x=label(n);x.setAlignment(Qt.AlignCenter);x.setMinimumHeight(40);self.btns[k]=x;r.addWidget(x,1)
        self.info=label("Movimento: 0 • Rolagem: 0","sub");l.addWidget(self.info)
        self.hz=label("Frequência de eventos: aguardando movimento","section");l.addWidget(self.hz);l.addStretch()
        for w in (self.info,self.hz,*self.btns.values()):w.setAttribute(Qt.WA_TransparentForMouseEvents)
    def atualizar(self):
        for k,b in self.btns.items():
            b.setStyleSheet("background:#2563eb;color:white;border-radius:5px;" if self.press.get(k) else "background:#217347;color:white;border-radius:5px;" if k in self.testados else "")
        self.desenho.update()
        self.info.setText(f"Movimentos: {self.mov} • Rolagem vertical: {self.rodas[0]} • Horizontal: {self.rodas[1]}")
    def mousePressEvent(self,e):
        self.press[e.button()]=True;self.testados.add(e.button());self.atualizar();e.accept()
    def mouseDoubleClickEvent(self,e):self.mousePressEvent(e)
    def mouseReleaseEvent(self,e):
        self.press[e.button()]=False;self.atualizar();e.accept()
    def mouseMoveEvent(self,e):
        self.mov+=1;self.atualizar();e.accept()
    def wheelEvent(self,e):
        a=e.angleDelta();self.rodas[0]+=a.y();self.rodas[1]+=a.x();self.atualizar();e.accept()
    def leaveEvent(self,e):
        self.press.clear();self.atualizar();super().leaveEvent(e)
    def limpar(self):
        self.press.clear();self.testados.clear();self.mov=0;self.rodas=[0,0];self.amostras.clear();self.atualizar()

class RAWINPUTDEVICE(C.Structure):
    _fields_=[("page",W.USHORT),("usage",W.USHORT),("flags",W.DWORD),("hwnd",W.HWND)]
class RAWHEADER(C.Structure):
    _fields_=[("type",W.DWORD),("size",W.DWORD),("device",W.HANDLE),("param",W.WPARAM)]
class RAWMOUSE(C.Structure):
    _fields_=[("flags",W.USHORT),("buttons",W.ULONG),("rawbuttons",W.ULONG),("x",W.LONG),("y",W.LONG),("extra",W.ULONG)]

class RAWKEYBOARD(C.Structure):
    """Estrutura Win32 com códigos make e flags de extensão/liberação."""
    _fields_=[("make",W.USHORT),("flags",W.USHORT),("reserved",W.USHORT),
              ("vk",W.USHORT),("message",W.UINT),("extra",W.ULONG)]

class TelaPerifericos(QDialog):
    """Registra Raw Input para mouse apenas na janela de teste, sem INPUTSINK."""
    def __init__(self,parent):
        super().__init__(parent);self.resize(930,590);self.setWindowTitle("Testar teclado e mouse")
        l=QVBoxLayout(self);painel(l,"Testar teclado e mouse","Teste interativo de teclas, botões, rolagem e movimento.","mouse")
        self.tabs=QTabWidget();l.addWidget(self.tabs,1);self.teclado=Teclado();self.tabs.addTab(self.teclado,"Teclado ABNT2")
        self.teclado_ansi=Teclado(ROWS_ANSI,EXTRAS_ANSI);self.tabs.addTab(self.teclado_ansi,"Internacional (US)")
        pg=QWidget();col=QVBoxLayout(pg);self.mouse=AreaMouse();col.addWidget(self.mouse,1)
        nota=label("Taxa de eventos Raw Input observada; não equivale necessariamente ao polling USB nominal.","sub");nota.setWordWrap(True);col.addWidget(nota)
        col.addWidget(button("Reiniciar teste",self.mouse.limpar));self.tabs.addTab(pg,"Mouse");self.pagina_mouse=pg
        row=QHBoxLayout();row.addStretch();row.addWidget(button("Fechar",self.reject));l.addLayout(row)
        self.registrado=False;self.teclado_registrado=False;self.tabs.currentChanged.connect(self.aba)
        self.timer=QTimer(self);self.timer.setInterval(500);self.timer.timeout.connect(self.atualizar_hz)
    def raw(self,ativar):
        """RIDEV_REMOVE exige hwnd nulo; não usa INPUTSINK nem intercepta eventos."""
        if ativar==self.registrado:return
        try:
            fn=C.windll.user32.RegisterRawInputDevices;fn.argtypes=[C.POINTER(RAWINPUTDEVICE),W.UINT,W.UINT];fn.restype=W.BOOL
            d=RAWINPUTDEVICE(1,2,0 if ativar else 1,int(self.winId()) if ativar else None)
            if fn(C.byref(d),1,C.sizeof(d)):self.registrado=ativar
            elif ativar:self.mouse.hz.setText("Raw Input indisponível.")
        except (OSError,AttributeError):self.mouse.hz.setText("Raw Input indisponível.")
    def raw_teclado(self,ativar):
        """Registra somente a aba ativa, sem INPUTSINK, NOLEGACY ou hooks."""
        if ativar!=self.teclado_registrado:
            try:
                fn=C.windll.user32.RegisterRawInputDevices
                fn.argtypes=[C.POINTER(RAWINPUTDEVICE),W.UINT,W.UINT];fn.restype=W.BOOL
                d=RAWINPUTDEVICE(1,6,0 if ativar else 1,int(self.winId()) if ativar else None)
                if fn(C.byref(d),1,C.sizeof(d)):self.teclado_registrado=ativar
            except (OSError,AttributeError):pass
        for p in (self.teclado,self.teclado_ansi):
            p.raw_ativo=self.teclado_registrado and ativar and self.tabs.currentWidget() is p

    def aba(self,i):
        """Ativa a captura do mouse somente na aba correspondente; foca o teclado selecionado."""
        pagina=self.tabs.widget(i);mouse=pagina is self.pagina_mouse
        self.raw(mouse and self.isVisible());self.raw_teclado(not mouse and self.isVisible());self.mouse.amostras.clear()
        if not mouse:
            self.timer.stop()
            if isinstance(pagina,Teclado):pagina.setFocus()
        elif self.isVisible():self.timer.start()
    def nativeEvent(self,t,m):
        # O processamento é restrito à janela em foco e à aba selecionada;
        # deixa o Qt/DefWindowProc concluir a limpeza de WM_INPUT.
        p=self.tabs.currentWidget() if hasattr(self,"tabs") else None
        if (getattr(self,"teclado_registrado",False) and self.isActiveWindow()
                and isinstance(p,Teclado) and p.hasFocus()):
            msg=W.MSG.from_address(int(m))
            if msg.message==0x00ff:
                get=C.windll.user32.GetRawInputData
                get.argtypes=[W.HANDLE,W.UINT,C.c_void_p,C.POINTER(W.UINT),W.UINT];get.restype=W.UINT
                n=W.UINT(0);hsize=C.sizeof(RAWHEADER)
                if get(msg.lParam,0x10000003,None,C.byref(n),hsize)==0 and hsize+C.sizeof(RAWKEYBOARD)<=n.value<=4096:
                    buf=C.create_string_buffer(n.value)
                    if get(msg.lParam,0x10000003,buf,C.byref(n),hsize)==n.value:
                        h=RAWHEADER.from_buffer_copy(buf)
                        if h.type==1:
                            raw=RAWKEYBOARD.from_buffer_copy(buf,hsize)
                            p.registrar(codigo_fisico(raw.make,raw.flags,raw.vk),not bool(raw.flags&1))
        if getattr(self,'registrado',False) and self.isActiveWindow() and self.tabs.currentWidget() is self.pagina_mouse:
            msg=W.MSG.from_address(int(m))
            if msg.message==0x00ff:
                get=C.windll.user32.GetRawInputData;get.argtypes=[W.HANDLE,W.UINT,C.c_void_p,C.POINTER(W.UINT),W.UINT];get.restype=W.UINT
                n=W.UINT(0)
                if get(msg.lParam,0x10000003,None,C.byref(n),C.sizeof(RAWHEADER))==0 and C.sizeof(RAWHEADER)+C.sizeof(RAWMOUSE)<=n.value<=4096:
                    buf=C.create_string_buffer(n.value)
                    if get(msg.lParam,0x10000003,buf,C.byref(n),C.sizeof(RAWHEADER))==n.value:
                        h=RAWHEADER.from_buffer_copy(buf)
                        if h.type==0:
                            raw=RAWMOUSE.from_buffer_copy(buf,C.sizeof(RAWHEADER))
                            if raw.x or raw.y:self.mouse.amostras.append(monotonic())
        return super().nativeEvent(t,m)
    def atualizar_hz(self):
        if not self.registrado:return
        a=self.mouse.amostras;agora=monotonic()
        while a and agora-a[0]>1.5:a.popleft()
        if len(a)>1 and a[-1]-a[0]>=.2 and agora-a[-1]<.5:
            self.mouse.hz.setText(f"{round((len(a)-1)/(a[-1]-a[0]))} Hz • eventos de movimento recebidos")
        else:self.mouse.hz.setText("Frequência de eventos: mova o mouse continuamente")
    def showEvent(self,e):
        super().showEvent(e);self.aba(self.tabs.currentIndex())
    def hideEvent(self,e):
        self.raw(False);self.raw_teclado(False);self.timer.stop();super().hideEvent(e)

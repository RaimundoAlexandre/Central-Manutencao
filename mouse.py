"""Velocidade do ponteiro por API documentada, sem escrever chaves de Registro."""
import ctypes
from ctypes import wintypes
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QSlider,QGridLayout,QCheckBox,QComboBox,QWidget
from apps_nativos import conta
from componentes import button,label,painel,cartao_grade
from desempenho import Tarefa
from visual import confirmar,resultado
from sistema import launch

def api():
    # As configurações são da conta interativa, não de outra conta usada na elevação.
    conta()
    fn=ctypes.WinDLL("user32",use_last_error=True).SystemParametersInfoW
    fn.argtypes=[wintypes.UINT,wintypes.UINT,ctypes.c_void_p,wintypes.UINT]
    fn.restype=wintypes.BOOL
    return fn

def ler(fn=None):
    if fn is None:fn=api()
    n=ctypes.c_int()
    if not fn(0x70,0,ctypes.byref(n),0) or not 1<=n.value<=20:
        raise OSError("Velocidade do ponteiro indisponível.")
    return n.value

def aplicar(antes,n):
    """Confirma a identidade da sessão e revalida a configuração anterior."""
    if type(n) is not int or not 1<=n<=20:raise ValueError("Velocidade inválida.")
    fn=api()
    if ler(fn)!=antes:raise RuntimeError("A velocidade mudou. Consulte novamente.")
    if not fn(0x71,0,ctypes.c_void_p(n),3):raise OSError("O Windows recusou a alteração.")
    if ler(fn)!=n:raise RuntimeError("O Windows não confirmou a velocidade.")
    return n

def consultar_mouse(fn=None,user=None):
    """Lê as preferências da sessão pelas APIs documentadas do user32."""
    if fn is None:fn=api()
    if user is None:user=ctypes.WinDLL("user32",use_last_error=True)
    def get(code,typ):
        n=typ()
        if not fn(code,0,ctypes.byref(n),0):raise OSError("Configuração do mouse indisponível.")
        return n.value
    aceleracao=(ctypes.c_int*3)()
    if not fn(0x0003,0,aceleracao,0):raise OSError("Aceleração indisponível.")
    return dict(speed=ler(fn),accel=tuple(aceleracao),swap=bool(user.GetSystemMetrics(23)),
        click=user.GetDoubleClickTime(),scroll=get(0x0068,wintypes.UINT),
        route=get(0x201C,wintypes.DWORD),trails=get(0x005E,wintypes.UINT))

def configurar_mouse(antes,novo):
    """Altera somente campos modificados; restaura os anteriores se houver falha."""
    fn=api();user=ctypes.WinDLL("user32",use_last_error=True)
    if consultar_mouse(fn,user)!=antes:raise RuntimeError("As configurações mudaram. Consulte novamente.")
    def setar(k,v):
        if k=="speed":args=(0x71,0,ctypes.c_void_p(v))
        elif k=="accel":args=(0x0004,0,(ctypes.c_int*3)(*v))
        elif k=="route":args=(0x201D,0,ctypes.byref(wintypes.DWORD(v)))
        else:args=({"swap":0x0021,"click":0x0020,"scroll":0x0069,"trails":0x005D}[k],int(v),None)
        if not fn(*args,3):raise OSError("Windows recusou: "+k)
    checks={"speed":lambda v:type(v) is int and 1<=v<=20,
        "accel":lambda v:isinstance(v,tuple) and len(v)==3 and v[:2]==antes["accel"][:2] and v[2] in (0,1,2),
        "swap":lambda v:type(v) is bool,"click":lambda v:type(v) is int and 100<=v<=5000,
        "scroll":lambda v:type(v) is int and (0<=v<=100 or v==0xffffffff),
        "route":lambda v:v in (0,1,2),"trails":lambda v:type(v) is int and 0<=v<=7}
    mudancas={k:v for k,v in novo.items() if k in antes and v!=antes[k]}
    if any(k not in checks or not checks[k](v) for k,v in mudancas.items()):raise ValueError("Configuração inválida.")
    feitas=[]
    try:
        for k,v in mudancas.items():
            feitas.append(k);setar(k,v)
        atual=consultar_mouse(fn,user)
        if any(atual[k]!=v for k,v in mudancas.items()):raise RuntimeError("Windows não confirmou todas as alterações.")
        return atual
    except Exception as exc:
        falhas=[]
        for k in reversed(feitas):
            try:setar(k,antes[k])
            except Exception:falhas.append(k)
        raise RuntimeError(str(exc)+(" • Não foi possível restaurar: "+", ".join(falhas) if falhas else " • Valores anteriores solicitados novamente.")) from exc

class TelaMouse(QDialog):
    """Quatro cartões com preferências reais; nenhuma alteração ao abrir."""
    def __init__(self,parent):
        super().__init__(parent);self.job=None;self.atual=None;self.first=True
        self.setWindowTitle("Configurações do mouse");self.resize(850,465)
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(12)
        painel(l,"Configurações do mouse","Personalize os botões, o ponteiro e a rolagem.","mouse")
        self.body=QWidget();grid=QGridLayout(self.body);grid.setContentsMargins(0,0,0,0);grid.setSpacing(10);l.addWidget(self.body,1)
        a=cartao_grade(grid,0,"Ponteiro","pointer")
        def slider(card,titulo,lo,hi,sufixo=""):
            row=QHBoxLayout();row.addWidget(label(titulo));row.addStretch();v=label("","info");row.addWidget(v);card.addLayout(row)
            x=QSlider(Qt.Horizontal);x.setRange(lo,hi);x.valueChanged.connect(lambda n:v.setText(str(n)+sufixo));card.addWidget(x);return x
        self.slider=slider(a,"Velocidade",1,20,"/20")
        self.precision=QCheckBox("Aprimorar precisão do ponteiro");a.addWidget(self.precision);a.addStretch()
        b=cartao_grade(grid,1,"Botões","mouse")
        b.addWidget(label("Botão principal","sub"));self.primary=QComboBox();self.primary.addItems(["Esquerdo","Direito"]);b.addWidget(self.primary)
        self.click=slider(b,"Intervalo do clique duplo",100,5000," ms");b.addStretch()
        c=cartao_grade(grid,2,"Rolagem","scroll")
        self.scroll=slider(c,"Linhas por movimento",0,100)
        self.page=QCheckBox("Rolar uma tela de cada vez");c.addWidget(self.page);self.page.toggled.connect(lambda v:self.scroll.setEnabled(not v))
        self.inactive=QCheckBox("Rolar janelas inativas");c.addWidget(self.inactive);c.addStretch()
        d=cartao_grade(grid,3,"Personalização","monitor")
        self.trails=slider(d,"Rastros do ponteiro",0,7)
        d.addWidget(button("Aparência e opções avançadas",self.avancado,"pointer"));d.addStretch()
        self.notice=label("Consultando configurações atuais…","sub");l.addWidget(self.notice)
        row=QHBoxLayout();l.addLayout(row)
        self.restore=button("Restaurar padrão",self.padrao);row.addWidget(self.restore)
        self.consultar=button("Atualizar",lambda:self.executar(consultar_mouse));row.addWidget(self.consultar)
        row.addStretch();self.fechar=button("Fechar",self.reject);row.addWidget(self.fechar)
        self.apply=button("Aplicar alterações",self.confirmar,style="blue");row.addWidget(self.apply);self.estado()
    def showEvent(self,event):
        super().showEvent(event)
        if self.first:self.first=False;self.executar(consultar_mouse)
    def estado(self):
        habilitado=not self.job and self.atual is not None
        self.body.setEnabled(habilitado);self.apply.setEnabled(habilitado);self.restore.setEnabled(habilitado)
        self.consultar.setEnabled(not self.job);self.fechar.setEnabled(not self.job)
    def executar(self,fn):
        if self.job:return
        self.job=Tarefa(fn,self);self.estado()
        self.job.resultado.connect(self.receber);self.job.finished.connect(self.fim);self.job.start()
    def exibir(self,r):
        self.slider.setValue(r["speed"]);self.precision.setChecked(bool(r["accel"][2]))
        self.primary.setCurrentIndex(int(r["swap"]));self.click.setValue(r["click"])
        self.page.setChecked(r["scroll"]==0xffffffff);self.scroll.setValue(min(100,r["scroll"]) if r["scroll"]!=0xffffffff else 3)
        self.inactive.setChecked(r["route"]==2);self.trails.setValue(r["trails"])
    def receber(self,r):
        if isinstance(r,Exception):
            self.atual=None;self.notice.setText(str(r));return
        self.atual=r;self.exibir(r);self.notice.setText("Configurações atuais carregadas.")
    def fim(self):
        self.job.deleteLater();self.job=None;self.estado()
    def padrao(self):
        if self.atual:
            self.exibir(dict(speed=10,accel=(0,0,1),swap=False,click=500,scroll=3,route=2,trails=0))
            self.notice.setText("Valores de referência selecionados. Aplique para confirmar.")
    def confirmar(self):
        if self.job or self.atual is None:return
        a=self.atual
        novo=dict(speed=self.slider.value(),accel=(*a["accel"][:2],(a["accel"][2] or 1) if self.precision.isChecked() else 0),
            swap=bool(self.primary.currentIndex()),click=a["click"] if a["click"]<100 and self.click.value()==100 else self.click.value(),scroll=0xffffffff if self.page.isChecked() else a["scroll"] if a["scroll"]!=0xffffffff and a["scroll"]>100 and self.scroll.value()==100 else self.scroll.value(),
            route=a["route"] if self.inactive.isChecked()==(a["route"]==2) else 2 if self.inactive.isChecked() else 0,
            trails=a["trails"] if self.trails.value()==min(7,a["trails"]) else self.trails.value())
        if novo!=a and confirmar(self,"Aplicar as configurações selecionadas do mouse?","Aplicar"):
            self.executar(lambda:configurar_mouse(a,novo))
    def avancado(self):
        if not self.job:
            try:launch("main.cpl")
            except Exception as e:resultado(self,"Mouse","Erro",str(e))
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,e):
        if self.job:e.ignore()
        else:super().closeEvent(e)

"""Velocidade do ponteiro por API documentada, sem escrever chaves de Registro."""
import ctypes
from ctypes import wintypes
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QSlider
from apps_nativos import conta
from componentes import button,label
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

class TelaMouse(QDialog):
    def __init__(self,parent):
        super().__init__(parent);self.job=None;self.atual=None
        self.setWindowTitle("Configurações do mouse");self.resize(670,340)
        l=QVBoxLayout(self);l.addWidget(label("Configurações do mouse","heading"))
        l.addWidget(label("Velocidade do ponteiro","section"))
        self.slider=QSlider(Qt.Horizontal);self.slider.setRange(1,20);self.slider.setValue(10)
        self.valor=label("Consulte a velocidade atual.","sub");l.addWidget(self.valor);l.addWidget(self.slider)
        self.slider.valueChanged.connect(lambda n:self.valor.setText(f"Velocidade selecionada: {n}/20"))
        row=QHBoxLayout();l.addLayout(row)
        self.consultar=button("Consultar",lambda:self.executar(ler));row.addWidget(self.consultar)
        self.apply=button("Aplicar",self.confirmar,style="blue");row.addWidget(self.apply)
        self.advanced=button("Outras opções do Windows",self.avancado);row.addWidget(self.advanced)
        row.addStretch();self.fechar=button("Fechar",self.reject);row.addWidget(self.fechar);self.estado()
    def estado(self):
        self.slider.setEnabled(not self.job and self.atual is not None)
        self.apply.setEnabled(not self.job and self.atual is not None)
        for b in (self.consultar,self.fechar,self.advanced):b.setEnabled(not self.job)
    def executar(self,fn):
        if self.job:return
        self.job=Tarefa(fn,self);self.estado()
        self.job.resultado.connect(self.receber);self.job.finished.connect(self.fim);self.job.start()
    def receber(self,r):
        if isinstance(r,Exception):
            self.atual=None;resultado(self,"Configurações do mouse","Erro",str(r));return
        self.atual=r;self.slider.setValue(r);self.valor.setText(f"Velocidade atual: {r}/20")
    def fim(self):
        self.job.deleteLater();self.job=None;self.estado()
    def confirmar(self):
        n=self.slider.value();antes=self.atual
        if self.job or antes is None or n==antes:return
        if confirmar(self,f"Alterar a velocidade do ponteiro de {antes} para {n}?","Aplicar"):
            self.executar(lambda:aplicar(antes,n))
    def avancado(self):
        if not self.job and confirmar(self,"Abrir as opções avançadas do mouse?","Abrir"):
            try:launch("main.cpl")
            except Exception as e:resultado(self,"Mouse","Erro",str(e))
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,e):
        if self.job:e.ignore()
        else:super().closeEvent(e)

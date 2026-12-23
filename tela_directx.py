"""Painel de diagnóstico e instalação do DirectX."""
from directx import instalar,presentes
# Painel visual: instalação silenciosa do redistribuível oficial após consentimento.
from PySide6.QtCore import Signal,QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QProgressBar,QGridLayout
from componentes import painel,cartao_grade,button,label
from desempenho import Tarefa
from visual import confirmar,resultado
from sistema import SYS,launch

def componentes_directx():
    """Consulta a presença de bibliotecas representativas, não a capacidade da GPU."""
    return {"Direct3D 12":(SYS/"d3d12.dll").is_file(),"Direct3D 11":(SYS/"d3d11.dll").is_file(),**presentes()}

class TelaDirectX(QDialog):
    """Consulta integrada e andamento real do instalador oficial validado."""
    etapa=Signal(int,int,str)
    def __init__(self,parent):
        super().__init__(parent);self.job=None
        self.setWindowTitle("Atualizar DirectX");self.resize(820,440)
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(12)
        painel(l,"Atualizar DirectX","Bibliotecas gráficas e compatibilidade de jogos.","monitor")
        grid=QGridLayout();l.addLayout(grid)
        atual=cartao_grade(grid,0,"DirectX do Windows","monitor")
        legado=cartao_grade(grid,1,"Componentes legados","package")
        self.campos={}
        for i,n in enumerate(componentes_directx()):
            card=atual if i<2 else legado
            row=QHBoxLayout();row.addWidget(label(n));row.addStretch()
            item=label("Consultando…","sub");row.addWidget(item);card.addLayout(row);self.campos[n]=item
        atual.addWidget(label("Mantido pelo Windows Update.","sub"))
        legado.addWidget(label("Bibliotecas representativas (x86/x64 quando disponíveis).","sub"))
        self.status=label("Pronto para verificar os componentes.","sub");self.status.setWordWrap(True);l.addWidget(self.status)
        self.barra=QProgressBar();self.barra.setRange(0,0);self.barra.setFixedHeight(8);self.barra.setTextVisible(False);self.barra.hide();l.addWidget(self.barra)
        l.addStretch()
        row=QHBoxLayout();l.addLayout(row)
        self.diagnostico=button("Diagnóstico DirectX",lambda:self.abrir("dxdiag.exe"));row.addWidget(self.diagnostico)
        self.windows=button("Windows Update",lambda:self.abrir("ms-settings:windowsupdate"));row.addWidget(self.windows)
        self.termos=button("Termos e download oficial",lambda:QDesktopServices.openUrl(QUrl("https://www.microsoft.com/pt-br/download/details.aspx?id=8109")));row.addWidget(self.termos)
        row.addStretch();self.fechar=button("Fechar",self.reject);row.addWidget(self.fechar)
        self.install=button("Atualizar componentes",self.iniciar,style="blue");row.addWidget(self.install)
        self.etapa.connect(self.progresso);self.carregar()
    def carregar(self):
        for n,ok in componentes_directx().items():
            self.campos[n].setText("Presente" if ok else "Não encontrado")
            self.campos[n].setObjectName("success" if ok else "sub")
            self.campos[n].style().unpolish(self.campos[n]);self.campos[n].style().polish(self.campos[n])
    def abrir(self,cmd):
        if not self.job:
            try:launch(cmd)
            except Exception as e:resultado(self,"DirectX","Erro",str(e))
    def iniciar(self):
        if self.job or not confirmar(self,"Baixar o redistribuível Microsoft (~96 MB) e instalar as bibliotecas legadas em modo silencioso? Consulte os termos da Microsoft no Centro de Download (id=8109). Os componentes não podem ser desinstalados isoladamente. A versão do DirectX do Windows não será alterada.","Atualizar componentes"):return
        self.job=Tarefa(lambda:instalar(self.etapa.emit),self)
        for b in (self.install,self.fechar,self.diagnostico,self.windows,self.termos):b.setEnabled(False)
        self.barra.setRange(0,0);self.barra.show()
        self.job.resultado.connect(self.receber);self.job.finished.connect(self.fim);self.job.start()
    def progresso(self,i,total,nome):
        self.barra.setRange(0,total);self.barra.setValue(i);self.status.setText(nome)
    def receber(self,r):
        self.carregar()
        if isinstance(r,Exception):
            self.barra.hide();self.status.setText("Não concluído: "+str(r));return
        estado,mensagem=r;self.status.setText(estado+" • "+mensagem)
        if estado=="Concluído":self.barra.setRange(0,1);self.barra.setValue(1)
        else:self.barra.hide()
    def fim(self):
        self.job.deleteLater();self.job=None
        for b in (self.install,self.fechar,self.diagnostico,self.windows,self.termos):b.setEnabled(True)
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,e):
        if self.job:e.ignore()
        else:super().closeEvent(e)

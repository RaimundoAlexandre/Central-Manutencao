"""Gerencia somente entradas Run da conta interativa, com cópia reversível.

Não altera StartupApproved (formato não documentado), HKLM, RunOnce, tarefas,
serviços ou o estado de aplicativos gerenciados por outros mecanismos.
"""
import winreg as reg
from apps_nativos import conta
from consultas_windows import consultar
from componentes import painel,button,label,box
from desempenho import Tarefa
from visual import confirmar
from sistema import launch,ASSETS
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QScrollArea,QWidget,QCheckBox,QLineEdit

RUN=r"Software\Microsoft\Windows\CurrentVersion\Run"
BACKUP=r"Software\WinOptimus\StartupDisabled"

def valores(caminho):
    """Enumera somente valores string válidos, sem executar comandos."""
    try:key=reg.OpenKey(reg.HKEY_CURRENT_USER,caminho,0,reg.KEY_READ)
    except FileNotFoundError:return {}
    result={}
    with key:
        quantidade=reg.QueryInfoKey(key)[1]
        for i in range(quantidade):
            nome,dado,tipo=reg.EnumValue(key,i)
            if nome and tipo in (reg.REG_SZ,reg.REG_EXPAND_SZ) and isinstance(dado,str):
                result[nome]=(dado,tipo)
    return result

def inventario():
    """Diferencia entradas registradas de entradas suspensas pelo WinOptimus."""
    conta();run=valores(RUN);backup=valores(BACKUP)
    outras=consultar("Inicialização")
    return run,backup,outras

def mover(nome,identidade,habilitar):
    """Copia e verifica o valor antes de apagar a origem; nunca sobrescreve outro."""
    if not nome or not isinstance(nome,str) or len(nome)>16383 or "\0" in nome:
        raise ValueError("Identidade inválida.")
    conta()
    origem,destino=(BACKUP,RUN) if habilitar else (RUN,BACKUP)
    with reg.OpenKey(reg.HKEY_CURRENT_USER,origem,0,reg.KEY_QUERY_VALUE|reg.KEY_SET_VALUE) as a:
        if reg.QueryValueEx(a,nome)!=identidade:raise RuntimeError("A entrada mudou; atualize a lista.")
        with reg.CreateKeyEx(reg.HKEY_CURRENT_USER,destino,0,reg.KEY_QUERY_VALUE|reg.KEY_SET_VALUE) as b:
            try:reg.QueryValueEx(b,nome)
            except FileNotFoundError:pass
            else:raise RuntimeError("Já existe outra entrada com este nome; nenhuma alteração.")
            reg.SetValueEx(b,nome,0,identidade[1],identidade[0]);reg.FlushKey(b)
            if reg.QueryValueEx(b,nome)!=identidade:raise RuntimeError("A cópia não pôde ser verificada.")
            if reg.QueryValueEx(a,nome)!=identidade:raise RuntimeError("A origem mudou; cópia preservada.")
            reg.DeleteValue(a,nome);reg.FlushKey(a)

def aplicar(mudancas):
    """Opera apenas sobre itens selecionados, reportando falhas individualmente."""
    erros=[]
    for nome,identidade,habilitar in mudancas:
        try:mover(nome,identidade,habilitar)
        except Exception as e:erros.append(nome+": "+str(e))
    return inventario(),erros

class TelaInicializacao(QDialog):
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle("Inicialização");self.resize(860,505)
        self.job=None;self.first=True;self.rows=[]
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(10)
        painel(l,"Gerenciar inicialização","Controle os programas registrados para iniciar com sua conta.","power")
        self.busca=QLineEdit();self.busca.setPlaceholderText("Buscar aplicativos…");l.addWidget(self.busca)
        scroll=QScrollArea();scroll.setWidgetResizable(True);self.content=QWidget();self.content.setObjectName("scrollBody");self.cards=QVBoxLayout(self.content)
        self.cards.setContentsMargins(0,0,0,0);scroll.setWidget(self.content);l.addWidget(scroll,1)
        self.notice=label("Consultando…","sub");self.notice.setWordWrap(True);l.addWidget(self.notice)
        row=QHBoxLayout();l.addLayout(row);self.native=button("Gerenciar demais entradas no Windows",self.avancado);row.addWidget(self.native)
        self.refresh=button("Atualizar",lambda:self.executar(inventario));row.addWidget(self.refresh)
        row.addStretch();self.close_button=button("Fechar",self.reject);row.addWidget(self.close_button)
        self.apply=button("Aplicar alterações",self.confirmar,style="blue");self.apply.setEnabled(False);row.addWidget(self.apply)
        self.busca.textChanged.connect(self.filtrar)
    def showEvent(self,e):
        super().showEvent(e)
        if self.first:self.first=False;self.executar(inventario)
    def executar(self,fn):
        if self.job:return
        self.job=Tarefa(fn,self);self.content.setEnabled(False);self.notice.setText("Consultando…")
        for b in (self.native,self.refresh,self.close_button,self.apply):b.setEnabled(False)
        self.job.resultado.connect(self.receber);self.job.finished.connect(self.fim);self.job.start()
    def receber(self,r):
        if isinstance(r,Exception):self.notice.setText(str(r));return
        erros=[]
        if len(r)==2:r,erros=r
        run,backup,outras=r
        while self.cards.count():
            i=self.cards.takeAt(0)
            if i.widget():i.widget().deleteLater()
        self.rows=[]
        def card(nome,desc,ident=None,estado=None):
            l=box(self.cards);row=QHBoxLayout();l.addLayout(row)
            ico=label("");ico.setPixmap(QIcon(str(ASSETS/"icones/package.svg")).pixmap(28,28));row.addWidget(ico)
            col=QVBoxLayout();col.addWidget(label(nome,"section"));sub=label(desc,"sub");sub.setWordWrap(True);col.addWidget(sub);row.addLayout(col,1)
            chk=None
            if ident is not None:
                chk=QCheckBox("Registrar na inicialização");chk.setChecked(estado);chk.toggled.connect(self.estado);row.addWidget(chk)
                chk.setToolTip(ident[0])
            self.rows.append((l.parentWidget(),nome,ident,estado,chk))
        nomes={n.casefold() for n in run}|{n.casefold() for n in backup}
        for nome,ident in sorted(run.items(),key=lambda x:x[0].casefold()):
            card(nome,"Entrada registrada • conta atual" if nome not in backup else "Conflito de cópia; gerencie pelo Windows",ident if nome not in backup else None,True)
        for nome,ident in sorted(backup.items(),key=lambda x:x[0].casefold()):
            if nome not in run:card(nome,"Suspensa pelo WinOptimus • conta atual",ident,False)
        for d in outras:
            nome=str(d.get("Name") or "Aplicativo")
            if nome.casefold() not in nomes:card(nome,"Outra origem • gerenciamento pelo Windows")
        self.cards.addStretch();self.filtrar(self.busca.text())
        self.notice.setText("\n".join(erros) if erros else "A lista mostra registros, não o estado de execução dos aplicativos.")
    def filtrar(self,t):
        for widget,nome,*_ in self.rows:widget.setVisible(t.casefold() in nome.casefold())
    def estado(self,*_):
        self.apply.setEnabled(not self.job and any(c is not None and c.isChecked()!=estado for _,_,_,estado,c in self.rows))
    def fim(self):
        self.job.deleteLater();self.job=None;self.content.setEnabled(True)
        for b in (self.native,self.refresh,self.close_button):b.setEnabled(True)
        self.estado()
    def confirmar(self):
        mudancas=[(nome,ident,c.isChecked()) for _,nome,ident,estado,c in self.rows if c is not None and estado!=c.isChecked()]
        if mudancas and confirmar(self,"Alterar os registros de inicialização selecionados da sua conta?\n\n"+"\n".join(n for n,_,_ in mudancas),"Aplicar alterações"):
            self.executar(lambda:aplicar(mudancas))
    def avancado(self):
        if not self.job:
            try:launch("ms-settings:startupapps")
            except Exception as e:self.notice.setText(str(e))
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,e):
        if self.job:e.ignore()
        else:super().closeEvent(e)

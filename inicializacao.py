"""Gerencia somente entradas Run da conta interativa, com cópia reversível.

Não altera StartupApproved (formato não documentado), HKLM, RunOnce, tarefas,
serviços ou o estado de aplicativos gerenciados por outros mecanismos.
"""
import winreg as reg
import os
import re
import ctypes
from pathlib import Path
from apps_nativos import conta
from consultas_windows import consultar
from componentes import painel,button,label,box,Interruptor,RotuloElidido
from desempenho import Tarefa
from visual import confirmar
from sistema import launch,ASSETS
from PySide6.QtCore import Qt,QFileInfo
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QScrollArea,QWidget,QCheckBox,QLineEdit,QFileIconProvider,QComboBox

RUN=r"Software\Microsoft\Windows\CurrentVersion\Run"
BACKUP=r"Software\WinOptimus\StartupDisabled"
APPROVED=r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"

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

def estado_aprovacao(dado,tipo):
    """Interpreta somente formatos conhecidos em leitura; demais são inconclusivos.
    StartupApproved não é uma API pública de alteração de estado."""
    if tipo!=reg.REG_BINARY or not isinstance(dado,bytes) or len(dado)!=12 or dado[1:4]!=b"\0"*3:
        return None
    if dado[0]==2 and dado[4:]==b"\0"*8:return True
    if dado[0]==3:return False
    return None


def aprovacoes():
    """Diferencia ausência de registro de falha de consulta."""
    try:key=reg.OpenKey(reg.HKEY_CURRENT_USER,APPROVED,0,reg.KEY_READ)
    except FileNotFoundError:return {}
    with key:
        result={}
        for i in range(reg.QueryInfoKey(key)[1]):
            nome,dado,tipo=reg.EnumValue(key,i)
            result[nome.casefold()]=estado_aprovacao(dado,tipo)
        return result


def icone_inicializacao(nome,comando,provider):
    """Extrai ícone apenas de executável absoluto em disco local; não executa comandos."""
    from selecao import icone_pacote
    match=re.match(r'^"([^"]+)"|^(.+?\.exe)(?:\s|$)',os.path.expandvars(comando or "").strip(),re.I)
    if match:
        p=Path(match.group(1) or match.group(2))
        try:
            if p.is_absolute() and p.drive and not p.drive.startswith("\\") and ctypes.windll.kernel32.GetDriveTypeW(p.anchor)==3 and p.suffix.lower()==".exe" and p.is_file():
                icon=provider.icon(QFileInfo(str(p)))
                if not icon.isNull():return icon
        except OSError:pass
    return icone_pacote(nome,nome,{},provider)


def inventario():
    """Diferencia entradas registradas de entradas suspensas pelo WinOptimus."""
    conta();run=valores(RUN);backup=valores(BACKUP)
    outras=consultar("Inicialização")
    return run,backup,outras,aprovacoes()

def mover(nome,identidade,habilitar,sid_esperado=None):
    """Copia e verifica o valor antes de apagar a origem; nunca sobrescreve outro."""
    if not nome or not isinstance(nome,str) or len(nome)>16383 or "\0" in nome:
        raise ValueError("Identidade inválida.")
    sid=conta()
    if sid_esperado is not None and sid!=sid_esperado:raise ValueError("A conta mudou; consulte novamente.")
    if aprovacoes().get(nome.casefold(),True) is not True:
        raise RuntimeError("O Windows controla ou não informou o estado desta entrada.")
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
        super().__init__(parent);self.setWindowTitle("Inicialização");self.resize(920,540)
        self.job=None;self.first=True;self.rows=[]
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(10)
        painel(l,"Gerenciar inicialização","Controle os programas registrados para iniciar com sua conta.","power")
        resumo=QHBoxLayout();l.addLayout(resumo);self.resumos={}
        for estado,titulo in ((True,"Registrados"),(False,"Desativados"),(None,"Não confirmados")):
            c=box(resumo,weight=1);c.setContentsMargins(10,6,10,6);c.setSpacing(2)
            n=label("—","metric");c.addWidget(n);c.addWidget(label(titulo,"sub"));self.resumos[estado]=n
        topo=QHBoxLayout();l.addLayout(topo)
        self.busca=QLineEdit();self.busca.setPlaceholderText("Buscar aplicativos…");topo.addWidget(self.busca,1)
        self.filtro=QComboBox()
        for nome,valor in (("Todos","todos"),("Registrados","ativos"),("Desativados","inativos"),("Não confirmados","externos")):
            self.filtro.addItem(nome,valor)
        topo.addWidget(self.filtro);self.filtro.currentIndexChanged.connect(lambda _:self.filtrar(self.busca.text()))
        scroll=QScrollArea();scroll.setWidgetResizable(True);self.content=QWidget();self.content.setObjectName("scrollBody");self.cards=QVBoxLayout(self.content)
        self.cards.setContentsMargins(0,0,0,0);scroll.setWidget(self.content);l.addWidget(scroll,1)
        l.addWidget(label("Impacto não medido • mantenha os aplicativos de segurança e os serviços de que precisa.","sub"))
        self.notice=label("Consultando…","sub");self.notice.setWordWrap(True);l.addWidget(self.notice)
        row=QHBoxLayout();l.addLayout(row);self.native=button("Gerenciar demais entradas no Windows",self.avancado);row.addWidget(self.native)
        self.refresh=button("Atualizar",lambda:self.executar(inventario));row.addWidget(self.refresh)
        row.addStretch();self.discard=button("Descartar",self.descartar);row.addWidget(self.discard)
        self.discard.setEnabled(False);self.close_button=button("Fechar",self.reject);row.addWidget(self.close_button)
        self.apply=button("Aplicar alterações",self.confirmar,style="blue");self.apply.setEnabled(False);row.addWidget(self.apply)
        self.busca.textChanged.connect(self.filtrar)
    def showEvent(self,e):
        super().showEvent(e)
        if self.first:self.first=False;self.executar(inventario)
    def executar(self,fn):
        if self.job:return
        self.job=Tarefa(fn,self);self.content.setEnabled(False);self.notice.setText("Consultando…")
        for b in (self.native,self.refresh,self.close_button,self.apply,self.discard):b.setEnabled(False)
        self.job.resultado.connect(self.receber);self.job.finished.connect(self.fim);self.job.start()
    def receber(self,r):
        if isinstance(r,Exception):
            self.notice.setText(str(r))
            self.rows=[(w,n,None,e,None) for w,n,_,e,_ in self.rows]
            for chk in self.content.findChildren(Interruptor):chk.setEnabled(False)
            return
        erros=[]
        if len(r)==2:r,erros=r
        run,backup,outras,aprovados=r
        while self.cards.count():
            i=self.cards.takeAt(0)
            if i.widget():i.widget().deleteLater()
        self.rows=[]
        provider=QFileIconProvider()
        contagem={True:0,False:0,None:0}
        def card(nome,desc,ident=None,estado=None,comando=""):
            contagem[estado]+=1
            l=box(self.cards);l.setContentsMargins(12,7,12,7);row=QHBoxLayout();l.addLayout(row)
            ico=label("");ico.setPixmap(icone_inicializacao(nome,comando or (ident[0] if ident else ""),provider).pixmap(34,34));row.addWidget(ico)
            col=QVBoxLayout();col.setSpacing(3);col.addWidget(RotuloElidido(nome,"section"));sub=label(desc,"sub");sub.setWordWrap(True);col.addWidget(sub)
            # Não deduz atraso nem consumo pelo nome do aplicativo.
            cmd=RotuloElidido(comando or (ident[0] if ident else ""),"sub")
            if cmd.integral:col.addWidget(cmd)
            row.addLayout(col,1)
            chk=None
            if ident is not None:
                chk=Interruptor("Registrado" if estado else "Suspenso");chk.setAccessibleName(nome);chk.setChecked(estado);chk.toggled.connect(lambda v,c=chk:c.setText("Registrar" if v else "Suspender"));chk.toggled.connect(self.estado);row.addWidget(chk)
                chk.setToolTip(ident[0])
            self.rows.append((l.parentWidget(),nome,ident,estado,chk))
        nomes={n.casefold() for n in run}|{n.casefold() for n in backup}
        run_keys={n.casefold() for n in run};backup_keys={n.casefold() for n in backup}
        for nome,ident in sorted(run.items(),key=lambda x:x[0].casefold()):
            chave=nome.casefold()
            estado=aprovados.get(chave,True)
            if chave in backup_keys:card(nome,"Conflito de cópia • Gerenciar no Windows",comando=ident[0])
            elif estado is False:card(nome,"Desativado pelo Windows • controle nativo",estado=False,comando=ident[0])
            elif estado is None:card(nome,"Estado não confirmado • controle nativo",comando=ident[0])
            else:card(nome,"Conta atual • "+("Ativado pelo Windows" if chave in aprovados else "Registrado, sem bloqueio conhecido"),ident,True)
        for nome,ident in sorted(backup.items(),key=lambda x:x[0].casefold()):
            if nome.casefold() not in run_keys:
                permitido=aprovados.get(nome.casefold(),True) is True
                card(nome,"Suspenso pelo WinOptimus",ident if permitido else None,False,ident[0])
        for d in outras:
            nome=str(d.get("Name") or "Aplicativo")
            if nome.casefold() not in nomes:card(nome,"Outra origem • estado não confirmado",comando=str(d.get("Command") or ""))
        self.cards.addStretch();self.filtrar(self.busca.text())
        for estado,n in self.resumos.items():n.setText(str(contagem[estado]))
        self.notice.setText("\n".join(erros) if erros else f"{contagem[True]} registrados sem bloqueio conhecido  •  {contagem[False]} desativados  •  {contagem[None]} não confirmados")
        self.estado()
    def filtrar(self,t):
        """Filtra o estado consultado sem modificar os interruptores pendentes."""
        filtro=self.filtro.currentData()
        for widget,nome,_,estado,_ in self.rows:
            widget.setVisible(t.casefold() in nome.casefold() and (filtro=="todos" or filtro=={True:"ativos",False:"inativos",None:"externos"}[estado]))

    def descartar(self):
        """Retorna às escolhas consultadas, sem gravar na inicialização."""
        for _,_,_,estado,c in self.rows:
            if c is not None:
                c.setChecked(estado);c.setText("Registrado" if estado else "Suspenso")
        self.estado()

    def estado(self,*_):
        """Contabiliza escolhas reais e impede atualizar a lista perdendo alterações."""
        n=sum(c is not None and c.isChecked()!=estado for _,_,_,estado,c in self.rows)
        self.apply.setEnabled(not self.job and bool(n));self.discard.setEnabled(not self.job and bool(n))
        self.refresh.setEnabled(not self.job and not n);self.native.setEnabled(not self.job and not n)
        self.apply.setText(f"Aplicar ({n})" if n else "Aplicar alterações")
    def fim(self):
        self.job.deleteLater();self.job=None;self.content.setEnabled(True)
        for b in (self.native,self.refresh,self.close_button):b.setEnabled(True)
        self.estado()
    def confirmar(self):
        mudancas=[(nome,ident,c.isChecked()) for _,nome,ident,estado,c in self.rows if c is not None and estado!=c.isChecked()]
        if mudancas and confirmar(self,"Alterar os registros de inicialização selecionados da sua conta?\n\n"+"\n".join(n+": "+("registrar" if v else "suspender") for n,_,v in mudancas),"Aplicar alterações"):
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

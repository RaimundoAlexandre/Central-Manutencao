"""Controles locais documentados e reversíveis de diagnóstico e assistentes."""
import json
import winreg as reg
from sistema import DATA, SYS, ps
from politicas import verificar_pc, valor, VIEW
from apps_nativos import conta
from desempenho import Tarefa
from visual import texto, confirmar
from componentes import cartao_grade,painel
from idioma import tr
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QComboBox, QPushButton, QFrame, QScrollArea, QWidget, QGridLayout

FIELDS={
    "windows":(reg.HKEY_LOCAL_MACHINE,r"SOFTWARE\Policies\Microsoft\Windows\DataCollection","AllowTelemetry",{0:"Desativado (edições compatíveis)",1:"Somente dados obrigatórios",2:"Avançado (legado)",3:"Dados opcionais"}),
    "office":(reg.HKEY_CURRENT_USER,r"SOFTWARE\Policies\Microsoft\office\common\clienttelemetry","SendTelemetry",{1:"Somente dados obrigatórios",2:"Dados opcionais",3:"Nenhum dado de diagnóstico"}),
    "copilot":(reg.HKEY_CURRENT_USER,r"SOFTWARE\Policies\Microsoft\Windows\WindowsCopilot","TurnOffWindowsCopilot",{0:"Permitido",1:"Bloqueado (legado)"}),
    "cortana":(reg.HKEY_LOCAL_MACHINE,r"SOFTWARE\Policies\Microsoft\Windows\Windows Search","AllowCortana",{0:"Bloqueado (legado)",1:"Permitido"}),
}
DESCRIPTIONS={
    "windows":("Dados de diagnóstico do Windows","Limita a coleta pela política oficial. O nível zero só é aceito em Enterprise/Education/IoT Enterprise; Pro mantém os dados obrigatórios."),
    "office":("Dados de diagnóstico do Office","Política do perfil para Microsoft 365 Apps compatíveis. Não desativa dados necessários aos serviços conectados."),
    "copilot":("Copilot integrado (legado)","Vale apenas para o painel antigo. Para o aplicativo moderno, use Programas → Aplicativos nativos. Não bloqueia Copilot na web."),
    "cortana":("Cortana (legado)","Controla a Cortana integrada em versões compatíveis do Windows 10. Nas versões novas, ela foi descontinuada."),
}

def contexto():
    verificar_pc()
    sid=conta()
    edition=valor(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion","EditionID")[0]
    build=int(valor(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion","CurrentBuildNumber")[0])
    zero=edition.startswith(("Enterprise","Education","IoTEnterprise"))
    return sid,zero,build

def opcoes(field,ctx):
    _,zero,build=ctx
    if field=="windows":return (0,1,3) if zero else (1,3)
    if field=="office":return (1,2,3)
    if field=="copilot":return (0,1) if (SYS.parent/"PolicyDefinitions/WindowsCopilot.admx").is_file() else ()
    if field=="cortana":return (0,1) if 10240<=build<22000 else ()
    return ()

def ler(field):
    root,key,name,options=FIELDS[field]
    try:
        with reg.OpenKey(root,key,0,reg.KEY_READ|VIEW) as h:
            value,kind=reg.QueryValueEx(h,name)
    except FileNotFoundError:return None
    if kind!=reg.REG_DWORD or type(value) is not int or value not in options:
        raise ValueError("Política existente não reconhecida; não será alterada.")
    return value

def gravar(field,value):
    root,key,name,_=FIELDS[field]
    if value is None:
        try:
            with reg.OpenKey(root,key,0,reg.KEY_SET_VALUE|VIEW) as h:reg.DeleteValue(h,name)
        except FileNotFoundError:pass
    else:
        with reg.CreateKeyEx(root,key,0,reg.KEY_SET_VALUE|VIEW) as h:reg.SetValueEx(h,name,0,reg.REG_DWORD,value)
    if ler(field)!=value:raise OSError("O Windows não confirmou a gravação.")

def journal(field,ctx):
    suffix="machine" if FIELDS[field][0]==reg.HKEY_LOCAL_MACHINE else ctx[0]
    return DATA/f"privacidade-{field}-{suffix}.json"

def anterior(field,ctx):
    try: data=json.loads(journal(field,ctx).read_text(encoding="utf-8"))
    except FileNotFoundError:return None
    if not isinstance(data,dict) or set(data)!={"original","aplicado"} or any(v is not None and (type(v) is not int or v not in FIELDS[field][3]) for v in data.values()):
        raise ValueError("Registro de reversão inválido.")
    return data

def salvar(path,data):
    if data is None:path.unlink(missing_ok=True);return
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(data),encoding="utf-8");tmp.replace(path)

def alterar(field,value,restore=False,esperado=None):
    """Restaura somente a identidade e o valor previamente revisados pela central."""
    ctx=contexto()
    prev=anterior(field,ctx);before=ler(field);path=journal(field,ctx)
    if esperado is not None and (not restore or esperado!=(ctx[0],prev)):
        raise ValueError("Registro de reversão mudou; consulte novamente.")
    if prev and before!=prev["aplicado"]:
        raise RuntimeError("A política foi modificada externamente. Nenhuma alteração realizada.")
    if restore:
        if not prev:raise ValueError("Nenhuma configuração anterior salva.")
        value=prev["original"]
    elif type(value) is not int or value not in opcoes(field,ctx):
        raise ValueError("Configuração não suportada neste Windows.")
    if before==value:
        if restore:salvar(path,None)
        return consultar()
    if not restore:salvar(path,{"original":prev["original"] if prev else before,"aplicado":value})
    try:
        if ler(field)!=before:raise RuntimeError("A configuração mudou durante a operação.")
        gravar(field,value)
        if restore:salvar(path,None)
    except Exception:
        if ler(field)==value:gravar(field,before)
        if ler(field)==before:salvar(path,prev)
        raise
    return consultar()

def consultar():
    ctx=contexto();result={}
    for key in FIELDS:
        try:
            value=ler(key); prev=anterior(key,ctx)
            if prev and value!=prev["aplicado"]:raise ValueError("Política alterada externamente; bloqueada para edição.")
            result[key]=(value,opcoes(key,ctx),bool(prev),None)
        except Exception as exc:result[key]=(None,(),False,str(exc))
    return result

class TelaPrivacidade(QDialog):
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle(tr("Privacidade do Windows e Office"));self.resize(920,520)
        self.job=None;self.first=True;self.state={};self.rows={}
        layout=QVBoxLayout(self);painel(layout,"Privacidade do Windows e Office","Gerencie as políticas de privacidade da conta e do sistema.","shield")
        layout.addWidget(texto("Políticas locais • Aplicação manual e reversível. Não desativa serviços de segurança nem garante anonimato.","sub"))
        scroll=QScrollArea();scroll.setWidgetResizable(True);layout.addWidget(scroll,1)
        body=QWidget();body.setObjectName("scrollBody");cards=QGridLayout(body);scroll.setWidget(body)
        for i,(key,(title,description)) in enumerate(DESCRIPTIONS.items()):
            card=cartao_grade(cards,i,title,"shield");desc=texto(description,"sub");desc.setWordWrap(True);desc.setToolTip(description);card.addWidget(desc)
            status=texto("Consultando…","sub");card.addWidget(status)
            row=QHBoxLayout();card.addLayout(row);combo=QComboBox();combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon);combo.setMinimumContentsLength(14);row.addWidget(combo,1)
            apply=QPushButton(tr("Aplicar"));apply.hide()
            restore=QPushButton(tr("Restaurar"));restore.clicked.connect(lambda _,k=key:self.mudar(k,True));row.addWidget(restore)
            self.rows[key]=(status,combo,apply,restore)
        self.notice=texto("Consultando configurações…","sub");layout.addWidget(self.notice)
        row=QHBoxLayout();layout.addLayout(row);row.addStretch()
        self.close_button=QPushButton(tr("Fechar"));row.addWidget(self.close_button);self.close_button.clicked.connect(self.reject);self.apply_all=QPushButton(tr("Aplicar alterações"));self.apply_all.setObjectName("blue");self.apply_all.clicked.connect(self.aplicar_pendentes);row.addWidget(self.apply_all);self.enable()

    def showEvent(self,event):
        super().showEvent(event)
        if self.first:self.first=False;self.executar(consultar)

    def enable(self):
        for key,(_,combo,apply,restore) in self.rows.items():
            state=self.state.get(key,(None,(),False,None))
            combo.setEnabled(not self.job and bool(state[1]));apply.setEnabled(combo.isEnabled());restore.setEnabled(not self.job and state[2])
        self.close_button.setEnabled(not self.job);self.apply_all.setEnabled(not self.job and bool(self.state))

    def executar(self,fn):
        if self.job:return
        self.job=Tarefa(fn,self);self.enable();self.notice.setText("Aguarde…")
        self.job.resultado.connect(self.resultado);self.job.finished.connect(self.fim);self.job.start()

    def resultado(self,result):
        if isinstance(result,Exception):
            self.state={};self.notice.setText(str(result)[:450]);return
        self.state=result
        for key,(value,options,restore,error) in result.items():
            status,combo,_,_=self.rows[key];labels=FIELDS[key][3]
            status.setText(error or ("Política local: "+("0 (efetivamente obrigatório nesta edição)" if key=="windows" and value==0 and 0 not in options else labels.get(value,"Não configurada")) + (" • indisponível nesta versão" if not options else "")))
            combo.clear()
            for option in options:combo.addItem(labels[option],option)
            combo.setCurrentIndex(combo.findData(value))
        self.notice.setText("Configurações consultadas. Alterações podem exigir sair da sessão ou reiniciar o programa / PC.")

    def fim(self):
        self.job.deleteLater();self.job=None;self.enable()

    def aplicar_pendentes(self):
        """Preserva os registros de reversão individuais; relata falhas parciais."""
        if self.job:return
        changes={}
        for key,(_,combo,_,_) in self.rows.items():
            value=combo.currentData()
            atual,options,*_=self.state.get(key,(None,()))
            if value is not None and value in options and value!=atual:changes[key]=value
        if not changes:
            self.notice.setText("Nenhuma alteração selecionada.");return
        resumo="\n".join(DESCRIPTIONS[k][0]+": "+FIELDS[k][3][v] for k,v in changes.items())
        if not confirmar(self,"Aplicar as escolhas a seguir?\n\n"+resumo,"Aplicar"):return
        def executar():
            for key,value in changes.items():
                try:alterar(key,value)
                except Exception as exc:
                    raise RuntimeError("Aplicação interrompida em "+DESCRIPTIONS[key][0]+". Consulte novamente; alterações anteriores podem estar aplicadas e podem ser restauradas. "+str(exc)) from exc
            return consultar()
        self.executar(executar)

    def mudar(self,key,restore=False):
        if self.job or key not in self.state:return
        value=self.rows[key][1].currentData()
        if not restore and value is None:return
        msg=("Restaurar a configuração anterior de " if restore else "Aplicar a política selecionada em ")+DESCRIPTIONS[key][0]+"? Poderá ser necessário reiniciar."
        if confirmar(self,msg,"Restaurar" if restore else "Aplicar"):
            self.executar(lambda:alterar(key,value,restore))

    def reject(self):
        if not self.job:super().reject()

    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)

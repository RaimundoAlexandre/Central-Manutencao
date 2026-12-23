"""Políticas locais documentadas; somente valores permitidos, reversíveis."""
import json
import re
import winreg as reg
from sistema import DATA, SYS, run, ps, launch
from desempenho import Tarefa
from visual import texto, confirmar
from componentes import cartao_grade,painel
from idioma import tr
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFrame, QPushButton,
    QComboBox, QSpinBox, QSlider, QScrollArea, QWidget, QGridLayout, QCheckBox)

WU = r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate"
DO = r"SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization"
CAMPOS = {
    "auto": (WU+r"\AU", "NoAutoUpdate", (0,1)),
    "peer": (DO, "DODownloadMode", (0,1,3)),
    "band": (DO, "DOPercentageMaxBackgroundBandwidth", range(101)),
    "active": (WU, "SetActiveHours", (0,1)),
    "start": (WU, "ActiveHoursStart", range(24)),
    "end": (WU, "ActiveHoursEnd", range(24)),
}
VIEW = reg.KEY_WOW64_64KEY

def valor(key, name):
    try:
        with reg.OpenKey(reg.HKEY_LOCAL_MACHINE,key,0,reg.KEY_READ|VIEW) as handle:
            return reg.QueryValueEx(handle,name)
    except FileNotFoundError:
        return None, None

def ler(campo):
    key,name,_=CAMPOS[campo]
    value,kind=valor(key,name)
    if kind is None: return None
    if kind!=reg.REG_DWORD or type(value) is not int:
        raise ValueError("Tipo inesperado na política "+name+". Nenhuma alteração realizada.")
    return value

def permitido(campo,value):
    return value is None or (type(value) is int and value in CAMPOS[campo][2])

def escrever(campo,value):
    key,name,_=CAMPOS[campo]
    if value is None:
        try:
            with reg.OpenKey(reg.HKEY_LOCAL_MACHINE,key,0,reg.KEY_SET_VALUE|VIEW) as handle:
                reg.DeleteValue(handle,name)
        except FileNotFoundError:
            pass
    else:
        with reg.CreateKeyEx(reg.HKEY_LOCAL_MACHINE,key,0,reg.KEY_SET_VALUE|VIEW) as handle:
            reg.SetValueEx(handle,name,0,reg.REG_DWORD,value)
    if ler(campo)!=value:
        raise OSError("Não foi possível verificar "+name)

def verificar_pc():
    edition,_=valor(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion","EditionID")
    if not isinstance(edition,str) or not edition.startswith(("Professional","Enterprise","Education","IoTEnterprise")):
        raise RuntimeError("Políticas disponíveis somente nas edições Pro, Enterprise e Education compatíveis.")
    output=run([SYS/"dsregcmd.exe","/status"],timeout=15)
    if not re.search(r"\bDomainJoined\s*:\s*(?:YES|NO)\b",output,re.I):
        raise RuntimeError("Não foi possível confirmar que o computador é pessoal.")
    if re.search(r"\b(?:DomainJoined|AzureAdJoined|EnterpriseJoined)\s*:\s*YES\b",output,re.I):
        raise RuntimeError("Computador vinculado a uma organização. As políticas administrativas não serão alteradas.")
    try:
        with reg.OpenKey(reg.HKEY_LOCAL_MACHINE,r"SOFTWARE\Microsoft\Provisioning\OMADM\Accounts",0,reg.KEY_READ|VIEW) as handle:
            if reg.QueryInfoKey(handle)[0]:
                raise RuntimeError("Gerenciamento externo detectado. Nenhuma política será alterada.")
    except FileNotFoundError:
        pass
    if valor(WU+r"\AU","UseWUServer")[0]==1:
        raise RuntimeError("Servidor corporativo de atualizações configurado. Nenhuma política será alterada.")

def arquivo():
    return DATA/"politicas-locais.json"

def diario():
    try: data=json.loads(arquivo().read_text(encoding="utf-8"))
    except FileNotFoundError: return {}
    if not isinstance(data,dict):
        raise ValueError("Registro de reversão inválido.")
    for campo,item in data.items():
        if campo not in CAMPOS or not isinstance(item,dict) or set(item)!={"original","aplicado"}:
            raise ValueError("Registro de reversão inválido.")
        if not permitido(campo,item["original"]):
            raise ValueError("Registro de reversão inválido.")
        if not permitido(campo,item["aplicado"]):
            raise ValueError("Registro de reversão inválido.")
    return data

def salvar(data):
    DATA.mkdir(parents=True,exist_ok=True)
    dest=arquivo(); tmp=dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
    tmp.replace(dest)

def transacao(changes, restaurar=False, esperado=None):
    """Revalida o diário revisado pela central antes de restaurar o conjunto."""
    verificar_pc()
    previous=diario()
    if esperado is not None and (not restaurar or previous!=esperado):
        raise ValueError("Registro de reversão mudou; consulte novamente.")
    pending=dict(previous)
    if restaurar:
        changes={k:v["original"] for k,v in previous.items()}
    else:
        if not changes or any(k not in CAMPOS or not permitido(k,v) for k,v in changes.items()):
            raise ValueError("Configuração não permitida.")
    before={k:ler(k) for k in changes}
    for k,v in before.items():
        if k in previous and v!=previous[k]["aplicado"] and not (restaurar and v==previous[k]["original"]):
            raise RuntimeError("Uma política foi alterada fora do WinOptimus. Não será sobrescrita.")
        # Nunca sobrescreve formatos ou valores fora do escopo reconhecido.
        if not permitido(k,v) and k not in previous:
            raise RuntimeError("Política existente não reconhecida; não foi modificada.")
        if not restaurar and changes[k]!=v:
            pending[k]={"original":previous.get(k,{}).get("original",v),"aplicado":changes[k]}
    modified=[]
    # Salva antes de aplicar. Se a gravação falhar, nenhuma política é alterada.
    if not restaurar: salvar(pending)
    try:
        for k,v in changes.items():
            if before[k]!=v:
                if ler(k)!=before[k]:
                    raise RuntimeError("A política mudou durante a operação.")
                modified.append(k)
                escrever(k,v)
        if restaurar: salvar({})
    except Exception as exc:
        failures=[]
        for k in reversed(modified):
            try:
                if ler(k)==changes[k]: escrever(k,before[k])
                elif ler(k)!=before[k]: failures.append(k)
            except Exception: failures.append(k)
        if not failures:
            salvar(previous)
        raise RuntimeError(str(exc)+(" • Reversão parcial; revise as configurações." if failures else " • Alterações revertidas.")) from exc

def consultar():
    verificar_pc()
    state={k:ler(k) for k in CAMPOS}
    state["restore"]=bool(diario())
    state["peer_efetivo"]=None
    # O cmdlet, quando presente, informa o modo efetivo (não somente a política).
    try:
        current=ps("if(Get-Command Get-DODownloadMode -ErrorAction SilentlyContinue){(Get-DODownloadMode).ToString()}",timeout=10).strip()
        state["peer_efetivo"]={"CdnOnly":0,"Lan":1,"Internet":3,"0":0,"1":1,"3":3}.get(current)
    except Exception:
        pass
    state["auoption"]=valor(WU+r"\AU","AUOptions")[0]
    return state

def aplicar(changes=None, restaurar=False):
    transacao(changes or {},restaurar)
    return consultar()

class TelaPoliticas(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle(tr("Políticas do Windows"))
        self.resize(930,520)
        self.job=None; self.state={}; self.first=True
        layout=QVBoxLayout(self)
        painel(layout,"Políticas do Windows","Controle local das atualizações e reinicializações.","shield")
        layout.addWidget(texto("Configuração local • Nenhum ajuste é aplicado sem confirmação. Outras políticas podem prevalecer; algumas alterações exigem reiniciar o PC.","sub"))
        scroll=QScrollArea(); scroll.setWidgetResizable(True); layout.addWidget(scroll)
        body=QWidget();body.setObjectName("scrollBody"); self.cards=QGridLayout(body);self.card_count=0; scroll.setWidget(body)
        self.controls=[]
        update=self.card("Windows Update","Controla apenas as atualizações automáticas. A verificação manual e os serviços permanecem disponíveis.")
        self.upstate=texto("Consultando…","sub"); update.addWidget(self.upstate)
        self.auto=QComboBox()
        for titulo,valor_ in (("Manter atual",None),("Ativar",0),("Desativar",1)):self.auto.addItem(titulo,valor_)
        self.controls.append(self.auto);self.auto.setMaximumWidth(220);update.addWidget(self.auto)
        peer=self.card("Compartilhamento de atualizações","Impedir o envio a outros dispositivos evita consumo de upload. Os servidores da Microsoft continuam disponíveis.")
        self.peerstate=texto("Consultando…","sub");peer.addWidget(self.peerstate)
        row=QHBoxLayout();self.peer=QComboBox()
        for name,val in (("Somente servidores Microsoft (sem compartilhamento)",0),("Somente rede local (sem internet)",1),("Rede local e internet",3)): self.peer.addItem(tr(name),val)
        self.controls.append(self.peer);self.peer.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon);self.peer.setMinimumContentsLength(18);row.addWidget(self.peer,1);peer.addLayout(row)
        band=self.card("Limite de downloads em segundo plano","Restringe a banda usada pela Otimização de Entrega. 0% deixa o controle automático do Windows.")
        self.bandstate=texto("Consultando…","sub");band.addWidget(self.bandstate)
        row=QHBoxLayout();self.band=QSpinBox();self.band.setRange(0,100);self.band.setSuffix("%");self.controls.append(self.band)
        slider=QSlider(Qt.Horizontal);slider.setRange(0,100)
        slider.valueChanged.connect(self.band.setValue);self.band.valueChanged.connect(slider.setValue)
        self.controls.append(slider);row.addWidget(slider,1);row.addWidget(self.band);band.addLayout(row)
        hours=self.card("Evitar reinicializações automáticas","Impede reinicializações automáticas de rotina para instalar atualizações durante o horário definido. Atualizações obrigatórias ainda podem exigir reinício.")
        self.hourstate=texto("Consultando…","sub");hours.addWidget(self.hourstate)
        row=QHBoxLayout();self.begin=QSpinBox();self.end=QSpinBox()
        for spin in (self.begin,self.end):
            spin.setRange(0,23);spin.setSuffix("h");self.controls.append(spin)
        row.addWidget(texto("Início"));row.addWidget(self.begin);row.addWidget(texto("Fim"));row.addWidget(self.end);row.addStretch();hours.addLayout(row)
        self.apply_hours=QCheckBox("Definir horário ativo");self.controls.append(self.apply_hours);hours.addWidget(self.apply_hours)
        self.cards.setRowStretch(2,1)
        self.notice=texto("Consultando as configurações atuais…","sub");layout.addWidget(self.notice)
        bar=QHBoxLayout();self.restore=self.btn("Restaurar configurações originais",self.restaurar)
        bar.addWidget(self.restore);bar.addStretch()
        if (SYS/"gpedit.msc").is_file():
            editor=QPushButton(tr("Editor completo"));editor.clicked.connect(self.editor)
            bar.addWidget(editor)
        self.close_button=QPushButton(tr("Fechar"));self.close_button.clicked.connect(self.reject);bar.addWidget(self.close_button);self.apply_button=self.btn("Aplicar alterações",self.aplicar_pendentes);self.apply_button.setObjectName("blue");bar.addWidget(self.apply_button);layout.addLayout(bar)
        self.enable(False)

    def card(self,title,description):
        layout=cartao_grade(self.cards,self.card_count,title,("repair","network","power","history")[self.card_count%4]);self.card_count+=1
        desc=texto(description,"sub");desc.setWordWrap(True);desc.setToolTip(description);layout.addWidget(desc);return layout

    def btn(self,name,fn):
        button=QPushButton(tr(name));button.clicked.connect(lambda _:fn());self.controls.append(button);return button

    def enable(self,enabled):
        for control in self.controls: control.setEnabled(enabled)
        self.close_button.setEnabled(not self.job)

    def showEvent(self,event):
        super().showEvent(event)
        if self.first:
            self.first=False;self.executar(consultar)

    def executar(self,fn):
        if self.job:return
        self.job=Tarefa(fn,self);self.enable(False)
        self.notice.setText("Consultando ou aplicando a configuração…")
        self.job.resultado.connect(self.resultado);self.job.finished.connect(self.fim);self.job.start()

    def resultado(self,result):
        if isinstance(result,Exception):
            self.state={};self.notice.setText(str(result)[:450]);return
        self.state=result
        auto=result["auto"]
        self.auto.setCurrentIndex(0)
        self.upstate.setText("Desativado • Atualizações automáticas bloqueadas pela política." if auto==1 else
            "Ativado • Atualizações automáticas não bloqueadas por esta política." if auto in (None,0) else "Política não reconhecida.")
        if result["auoption"]==2 and auto!=1:
            self.upstate.setText(self.upstate.text()+" Outra política exige confirmação do download.")
        peer=result["peer_efetivo"] if result["peer_efetivo"] is not None else result["peer"]
        self.peerstate.setText(("Modo efetivo: " if result["peer_efetivo"] is not None else "Política local: ")+
            {0:"Sem compartilhamento",1:"Apenas rede local",3:"Rede local e internet",None:"Não configurada / modo efetivo indisponível"}.get(peer,"Modo não reconhecido"))
        self.peer.setCurrentIndex(self.peer.findData(peer))
        value=result["band"];self.band.setValue(value if isinstance(value,int) and 0<=value<=100 else 0)
        self.bandstate.setText("Política: "+(f"{value}%" if value not in (None,0) else "Automático"))
        self.begin.setValue(result["start"] if result["start"] in range(24) else 8)
        self.end.setValue(result["end"] if result["end"] in range(24) else 18)
        self.hourstate.setText(f"Política: {result['start']}h–{result['end']}h" if result["active"]==1 else "Controlado pelo Windows / usuário")
        self.base_peer=self.peer.currentData();self.base_band=self.band.value();self.apply_hours.setChecked(False)
        self.notice.setText("Configurações consultadas. As alterações locais podem exigir reiniciar o computador.")

    def fim(self):
        self.job.deleteLater();self.job=None
        self.enable(bool(self.state));self.close_button.setEnabled(True)
        if self.state:
            self.restore.setEnabled(self.state["restore"])

    def aplicar_pendentes(self):
        """Envia somente as escolhas realmente alteradas ao mecanismo transacional."""
        if self.job or not self.state:return
        changes={}
        auto=self.auto.currentData()
        if auto is not None and auto!=self.state["auto"]:changes["auto"]=auto
        peer=self.peer.currentData()
        if peer is not None and peer!=self.base_peer:changes["peer"]=peer
        if self.band.value()!=self.base_band:changes["band"]=self.band.value()
        if self.apply_hours.isChecked():
            start,end=self.begin.value(),self.end.value()
            if not 1<=(end-start)%24<=18:
                self.notice.setText("Escolha um intervalo de 1 a 18 horas.");return
            changes.update(start=start,end=end,active=1)
        if not changes:
            self.notice.setText("Nenhuma alteração selecionada.");return
        descricoes={"auto":"Atualizações automáticas", "peer":"Compartilhamento", "band":"Limite de banda", "start":"Início", "end":"Fim", "active":"Horário ativo"}
        msg="Aplicar as configurações selecionadas?\n\n"+"\n".join(descricoes[k]+": "+str(v) for k,v in changes.items())
        if changes.get("auto")==1:msg+="\n\nDesativar atualizações automáticas pode deixar o computador exposto. Recomendamos mantê-las ativadas."
        self.mudar(changes,msg)

    def mudar(self,changes,msg):
        if self.job or not self.state:return
        if any(not permitido(k,v) for k,v in changes.items()) or any(v is None for v in changes.values()):
            self.notice.setText("Selecione uma configuração válida.");return
        if confirmar(self,msg,"Aplicar"):
            self.executar(lambda:aplicar(changes))

    def atualizar(self,enabled):
        self.mudar({"auto":0 if enabled else 1},
            "Reativar as atualizações automáticas do Windows?" if enabled else
            "Desativar as atualizações automáticas pode deixar o computador exposto a falhas de segurança. Recomendamos mantê-las ativadas. Você ainda poderá procurar atualizações manualmente. Continuar?")

    def horario(self):
        start,end=self.begin.value(),self.end.value()
        if not 1<=(end-start)%24<=18:
            self.notice.setText("Escolha um intervalo de 1 a 18 horas.");return
        self.mudar({"start":start,"end":end,"active":1},"Aplicar esse horário ativo?")

    def restaurar(self):
        if self.state.get("restore") and confirmar(self,"Restaurar os valores que existiam antes das alterações feitas pelo WinOptimus? Isso também pode restaurar uma política que desativava as atualizações automáticas.","Restaurar"):
            self.executar(lambda:aplicar(restaurar=True))

    def editor(self):
        if self.job:return
        try: launch("gpedit.msc")
        except Exception as exc: self.notice.setText(str(exc))

    def reject(self):
        if not self.job:super().reject()

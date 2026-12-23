"""Aplicativos opcionais do Windows: somente o perfil da sessão, sem remoção em massa."""
import json
import re
from sistema import ps
from visual import texto, confirmar
from desempenho import Tarefa
from idioma import tr
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
    QListWidget, QListWidgetItem, QLineEdit, QComboBox,QFileIconProvider)

# Lista deliberadamente restrita: não inclui Store, App Installer, dependências,
# segurança, shell, componentes de login ou pacotes de infraestrutura.
APPS = {
    "Microsoft.BingNews":"Notícias", "Microsoft.BingWeather":"Clima",
    "Microsoft.MicrosoftSolitaireCollection":"Microsoft Solitaire",
    "Microsoft.WindowsFeedbackHub":"Hub de Comentários",
    "Microsoft.GetHelp":"Obter Ajuda", "Microsoft.Getstarted":"Dicas",
    "Microsoft.People":"Pessoas", "Microsoft.MicrosoftOfficeHub":"Microsoft 365 (hub)",
    "Microsoft.Todos":"Microsoft To Do", "Microsoft.YourPhone":"Vincular ao Celular",
    "Microsoft.WindowsMaps":"Mapas", "Microsoft.WindowsSoundRecorder":"Gravador de Som",
    "Microsoft.Windows.Photos":"Fotos", "Microsoft.WindowsCalculator":"Calculadora",
    "Microsoft.Paint":"Paint", "Microsoft.MSPaint":"Paint 3D",
    "Microsoft.ScreenSketch":"Ferramenta de Captura", "Microsoft.WindowsCamera":"Câmera",
    "Microsoft.ZuneMusic":"Media Player", "Microsoft.ZuneVideo":"Filmes e TV",
    "Microsoft.Clipchamp":"Clipchamp", "Clipchamp.Clipchamp":"Clipchamp",
    "Microsoft.PowerAutomateDesktop":"Power Automate",
    "Microsoft.Copilot":"Microsoft Copilot", "Microsoft.549981C3F5F10":"Cortana",
    "MicrosoftTeams":"Microsoft Teams (pessoal)", "MSTeams":"Microsoft Teams",
    "Microsoft.OutlookForWindows":"Novo Outlook", "microsoft.windowscommunicationsapps":"Email e Calendário",
    "Microsoft.WindowsAlarms":"Relógio", "Microsoft.WindowsNotepad":"Bloco de Notas",
    "Microsoft.MicrosoftStickyNotes":"Notas Autoadesivas",
    "Microsoft.GamingApp":"Xbox", "Microsoft.XboxGamingOverlay":"Xbox Game Bar",
}
NAMES = {k.casefold():v for k,v in APPS.items()}
# A classificação é sugestiva; nunca remove automaticamente nem amplia a allowlist.
BLOAT = {k.casefold() for k in ("Microsoft.BingNews","Microsoft.MicrosoftSolitaireCollection",
    "Microsoft.Clipchamp","Clipchamp.Clipchamp","Microsoft.Todos","Microsoft.Getstarted",
    "Microsoft.WindowsFeedbackHub","Microsoft.MicrosoftOfficeHub")}
DESCRICOES = {"microsoft.bingnews":"Notícias", "microsoft.microsoftsolitairecollection":"Jogos",
    "microsoft.todos":"Organização de tarefas", "clipchamp.clipchamp":"Editor de vídeos",
    "microsoft.clipchamp":"Editor de vídeos", "microsoft.windowscalculator":"Cálculos",
    "microsoft.windowsnotepad":"Editor de texto", "microsoft.windows.photos":"Visualizador de imagens"}

IDENT = re.compile(r"[A-Za-z0-9._-]{1,250}\Z")
# A elevação por credenciais de outra conta não deve selecionar o perfil errado.
SESSION = """
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
$session=(Get-Process -Id $PID).SessionId
$matching=@(Get-CimInstance Win32_Process -Filter "Name='explorer.exe' AND SessionId=$session" | ForEach-Object {
    (Invoke-CimMethod -InputObject $_ -MethodName GetOwnerSid).Sid
} | Where-Object {$_ -eq $identity.User.Value})
if($matching.Count -eq 0){throw 'Conta em execução diferente da sessão do Explorer (ou sessão indisponível). Abra o WinOptimus na sua conta.'}
"""

def conta():
    result=ps(SESSION+"$identity.User.Value", timeout=20).strip()
    if not re.fullmatch(r"S-1-(?:\d+-)*\d+",result):
        raise RuntimeError("Não foi possível identificar a conta atual.")
    return result

def elegiveis(rows):
    if not isinstance(rows,list): raise ValueError("Lista de aplicativos inválida.")
    result={}
    for item in rows:
        if not isinstance(item,dict): continue
        name=item.get("Name"); package=item.get("PackageFullName")
        if not isinstance(name,str) or not isinstance(package,str): continue
        if name.casefold() not in NAMES or not IDENT.fullmatch(package): continue
        if not package.casefold().startswith(name.casefold()+"_"): continue
        if any(item.get(k) is not False for k in ("NonRemovable","IsFramework","IsResourcePackage")): continue
        result[package]=(NAMES[name.casefold()], name)
    return result

def listar():
    raw=ps(SESSION+"""
$apps=@(Get-AppxPackage -PackageTypeFilter Main |
    Select-Object Name,PackageFullName,NonRemovable,IsFramework,IsResourcePackage)
ConvertTo-Json -InputObject $apps -Compress
""",timeout=45)
    return elegiveis(json.loads(raw))

def remover(selecionados):
    atuais=listar()
    if not selecionados or any(p not in atuais for p in selecionados):
        raise ValueError("A lista mudou. Atualize e selecione novamente.")
    results=[]
    for package in dict.fromkeys(selecionados):
        try:
            # O identificador passou por lista de permissão e validação estrita.
            ps(SESSION+f"""
$p=Get-AppxPackage -PackageTypeFilter Main | Where-Object {{$_.PackageFullName -eq '{package}'}}
if(@($p).Count -ne 1 -or $p.NonRemovable -ne $false -or $p.IsFramework -ne $false -or $p.IsResourcePackage -ne $false){{throw 'Pacote indisponível ou protegido.'}}
$bundle=@(Get-AppxPackage -PackageTypeFilter Bundle | Where-Object {{$_.Name -eq $p.Name -and $_.PublisherId -eq $p.PublisherId}})
if($bundle.Count -gt 1){{throw 'Mais de um pacote associado; operação cancelada.'}}
if($bundle.Count -eq 1){{
    if($bundle[0].NonRemovable -ne $false -or $bundle[0].IsFramework -ne $false){{throw 'Pacote associado protegido.'}}
    $target=$bundle[0].PackageFullName
}}else{{$target=$p.PackageFullName}}
Remove-AppxPackage -Package $target -Confirm:$false
if(Get-AppxPackage -PackageTypeFilter Main | Where-Object {{$_.PackageFullName -eq '{package}'}}){{throw 'O pacote continua instalado.'}}
""",timeout=120)
            results.append(atuais[package][0]+": removido")
        except Exception as exc:
            results.append(atuais[package][0]+": falha — "+str(exc)[:220])
    return results, listar()

class TelaAppsNativos(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle(tr("Aplicativos nativos"));self.resize(850,480)
        self.job=None;self.first=True
        layout=QVBoxLayout(self)
        layout.addWidget(texto("Aplicativos nativos","heading"))
        layout.addWidget(texto("Selecione aplicativos opcionais da sua conta. A remoção pode excluir dados locais do aplicativo. Componentes essenciais não são exibidos.","sub"))
        self.search=QLineEdit();self.search.setPlaceholderText(tr("Buscar aplicativo"));layout.addWidget(self.search)
        self.filtro=QComboBox();self.filtro.addItems(["Todos","Bloatware (opcional)","Utilitários"]);layout.addWidget(self.filtro)
        from componentes import box
        area=QHBoxLayout();layout.addLayout(area,1)
        self.lista=QListWidget();area.addWidget(self.lista,3)
        card=box(area,weight=2);card.addWidget(texto("Aplicativo selecionado","section"))
        self.detalhe=texto("Selecione um aplicativo para ver seus detalhes.","sub");card.addWidget(self.detalhe);card.addStretch()
        self.lista.currentItemChanged.connect(self.detalhar)
        self.provider=QFileIconProvider()
        self.filtro.currentIndexChanged.connect(lambda:self.filtrar(self.search.text()))
        self.lista.setSpacing(4)
        self.lista.setAlternatingRowColors(True)
        self.search.textChanged.connect(self.filtrar);self.lista.itemChanged.connect(self.estado)
        self.notice=texto("Consultando…","sub");layout.addWidget(self.notice)
        row=QHBoxLayout();layout.addLayout(row)
        self.refresh=QPushButton(tr("Atualizar lista"));self.refresh.clicked.connect(lambda:self.executar(listar));row.addWidget(self.refresh)
        self.remove=QPushButton(tr("Desinstalar selecionados"));self.remove.clicked.connect(self.confirmar);row.addWidget(self.remove)
        self.selecionar=QPushButton("Selecionar bloatware visível");self.selecionar.clicked.connect(self.marcar);row.addWidget(self.selecionar)
        self.limpar=QPushButton("Limpar seleção");self.limpar.clicked.connect(self.desmarcar);row.addWidget(self.limpar)
        row.addStretch();self.close_button=QPushButton(tr("Fechar"));self.close_button.clicked.connect(self.reject);row.addWidget(self.close_button)
        self.estado()

    def showEvent(self,event):
        super().showEvent(event)
        if self.first:self.first=False;self.executar(listar)

    def detalhar(self,item,*_):
        """Distingue a recomendação de remoção da identidade real do pacote."""
        self.detalhe.setText((item.text()+"\n\n"+item.toolTip()+"\n\n"+("Opcional: revise se utiliza este aplicativo." if item.data(Qt.UserRole+1) else "Utilitário: mantenha se utilizar.")) if item else "Selecione um aplicativo.")

    def selecionados(self):
        return [self.lista.item(i).data(Qt.UserRole) for i in range(self.lista.count()) if self.lista.item(i).checkState()==Qt.Checked]

    def filtrar(self,s):
        for i in range(self.lista.count()):
            item=self.lista.item(i)
            bloat=bool(item.data(Qt.UserRole+1))
            filtro=self.filtro.currentIndex()
            item.setHidden(s.casefold() not in item.text().casefold() or (filtro==1 and not bloat) or (filtro==2 and bloat))

    def marcar(self):
        if self.job:return
        for i in range(self.lista.count()):
            item=self.lista.item(i)
            if not item.isHidden() and item.data(Qt.UserRole+1):item.setCheckState(Qt.Checked)

    def desmarcar(self):
        if self.job:return
        for i in range(self.lista.count()):self.lista.item(i).setCheckState(Qt.Unchecked)

    def estado(self,*_):
        self.remove.setEnabled(not self.job and bool(self.selecionados()))
        self.remove.setText(f"Desinstalar selecionados ({len(self.selecionados())})")
        self.refresh.setEnabled(not self.job);self.lista.setEnabled(not self.job)
        self.close_button.setEnabled(not self.job)
        self.selecionar.setEnabled(not self.job);self.limpar.setEnabled(not self.job)

    def executar(self,fn):
        if self.job:return
        self.job=Tarefa(fn,self);self.estado();self.notice.setText("Aguarde a conclusão…")
        self.job.resultado.connect(self.resultado);self.job.finished.connect(self.fim);self.job.start()

    def resultado(self,result):
        if isinstance(result,Exception):
            self.lista.clear();self.notice.setText(str(result)[:500]);return
        messages=[]
        if isinstance(result,tuple):messages,result=result
        self.lista.clear()
        for package,(name,ident) in sorted(result.items(),key=lambda kv:kv[1][0].casefold()):
            bloat=ident.casefold() in BLOAT
            descricao=DESCRICOES.get(ident.casefold(),"Aplicativo opcional")
            item=QListWidgetItem(name+"  •  "+descricao+("  •  Remoção opcional" if bloat else ""))
            from selecao import icone_pacote
            item.setIcon(icone_pacote(name,ident,{},self.provider))
            item.setData(Qt.UserRole,package);item.setData(Qt.UserRole+1,bloat);item.setToolTip(ident)
            item.setFlags(item.flags()|Qt.ItemIsUserCheckable);item.setCheckState(Qt.Unchecked);self.lista.addItem(item)
        self.filtrar(self.search.text())
        self.notice.setText(f"{len(result)} aplicativos opcionais encontrados." + (f" {sum(': removido' in s for s in messages)} removido(s); {sum(': falha' in s for s in messages)} falha(s)." if messages else ""))
        if messages:
            from visual import resultado as mostrar
            mostrar(self,"Remoção de aplicativos","Parcial" if any(": falha" in s for s in messages) else "Concluído","Resultado por aplicativo:", "\n".join(messages))

    def fim(self):
        self.job.deleteLater();self.job=None;self.estado()

    def confirmar(self):
        selected=self.selecionados()
        if not selected or self.job:return
        names=[self.lista.item(i).text() for i in range(self.lista.count()) if self.lista.item(i).checkState()==Qt.Checked]
        if confirmar(self,"Desinstalar somente da conta atual? Dados destes aplicativos podem ser perdidos.\n\n"+"\n".join(names),"Desinstalar"):
            self.executar(lambda:remover(selected))

    def reject(self):
        if not self.job:super().reject()

    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)

"""Aplicativos opcionais do Windows: somente o perfil da sessão, sem remoção em massa."""
import json
import re
from pathlib import Path
from xml.etree import ElementTree
from sistema import ps
from visual import texto, confirmar
from desempenho import Tarefa
from idioma import tr
from selecao import normalizar
from PySide6.QtCore import Qt,QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
    QListWidget, QListWidgetItem, QLineEdit, QComboBox,QFileIconProvider,QButtonGroup)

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

def inventario_visual():
    """Obtém ícones dos manifestos locais, sem baixar imagens ou alterar pacotes."""
    raw=ps(SESSION+"""
$apps=@(Get-AppxPackage -PackageTypeFilter Main |
    Select-Object Name,PackageFullName,NonRemovable,IsFramework,IsResourcePackage,InstallLocation)
ConvertTo-Json -InputObject $apps -Compress
""",timeout=45)
    rows=json.loads(raw);validos=elegiveis(rows);icones={}
    for row in rows:
        pacote=row.get("PackageFullName")
        if pacote not in validos or not row.get("InstallLocation"):continue
        try:
            raiz=Path(row["InstallLocation"]).resolve()
            manifest=raiz/"AppxManifest.xml"
            if manifest.stat().st_size>2*1024*1024:continue
            xml=ElementTree.parse(manifest)
            logos=[e.attrib.get("Square44x44Logo") for e in xml.iter()
                   if e.tag.rsplit("}",1)[-1]=="VisualElements"]
            for logo in filter(None,logos):
                alvo=(raiz/logo.replace(chr(92),"/")).resolve()
                if not alvo.is_relative_to(raiz) or alvo.suffix.lower()!=".png":continue
                variantes=[alvo,*sorted(alvo.parent.glob(alvo.stem+".*.png"))]
                for arquivo in variantes:
                    if arquivo.is_file() and arquivo.resolve().is_relative_to(raiz) and arquivo.stat().st_size<4*1024*1024:
                        icones[pacote]=str(arquivo);break
                if pacote in icones:break
        except (OSError,ValueError,ElementTree.ParseError):continue
    return validos,icones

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
        self.setWindowTitle(tr("Aplicativos nativos"));self.resize(920,560)
        self.job=None;self.first=True;self.ico={};self.erro_consulta=False;self.consultado=False
        from componentes import painel,configurar_grade,button,box,label,barra_progresso
        layout=QVBoxLayout(self);layout.setContentsMargins(18,16,18,16);layout.setSpacing(10)
        painel(layout,"Aplicativos nativos","Somente aplicativos opcionais da conta atual; componentes essenciais preservados.","package")
        resumo=QHBoxLayout();layout.addLayout(resumo);self.resumos=[]
        for titulo in ("Opcionais encontrados","Bloatware sugerido","Utilitários e outros"):
            c=box(resumo,weight=1);c.setContentsMargins(12,6,12,6);c.setSpacing(2)
            v=label("—","metric");c.addWidget(v);c.addWidget(label(titulo,"sub"));self.resumos.append(v)
        self.search=QLineEdit();self.search.setPlaceholderText("Pesquisar aplicativos…");self.search.setClearButtonEnabled(True);layout.addWidget(self.search)
        filtros=QHBoxLayout();layout.addLayout(filtros)
        self.filtro=QButtonGroup(self);self.filtro.setExclusive(True)
        for i,n in enumerate(("Todos","Bloatware","Utilitários e outros")):
            b=QPushButton(n);b.setObjectName("filter");b.setCheckable(True);self.filtro.addButton(b,i)
            b.setChecked(i==0);filtros.addWidget(b)
        filtros.addStretch()
        aviso=label("Classificação sugestiva","sub");filtros.addWidget(aviso)
        self.lista=QListWidget();self.lista.setIconSize(QSize(34,34));configurar_grade(self.lista,410,68)
        layout.addWidget(self.lista,1);self.provider=QFileIconProvider()
        self.filtro.idToggled.connect(lambda _,checked:self.filtrar(self.search.text()) if checked else None)
        self.search.textChanged.connect(self.filtrar);self.lista.itemChanged.connect(self.estado)
        row=QHBoxLayout();layout.addLayout(row)
        self.notice=texto("Consultando…","sub");self.notice.setWordWrap(True);row.addWidget(self.notice,1)
        self.limpar=button("Limpar seleção",self.desmarcar);row.addWidget(self.limpar)
        self.progresso=barra_progresso(indeterminado=True,texto=False);self.progresso.hide();layout.addWidget(self.progresso)
        row=QHBoxLayout();layout.addLayout(row)
        self.refresh=button("Atualizar lista",lambda:self.executar(inventario_visual));row.addWidget(self.refresh)
        self.selecionar=button("Selecionar bloatware",self.marcar);row.addWidget(self.selecionar)
        row.addStretch()
        self.remove=button("Desinstalar (0)",self.confirmar,style="danger");row.addWidget(self.remove)
        self.close_button=button("Fechar",self.reject);row.addWidget(self.close_button)
        self.estado()

    def showEvent(self,event):
        super().showEvent(event)
        if self.first:self.first=False;self.executar(inventario_visual)

    def selecionados(self):
        return [self.lista.item(i).data(Qt.UserRole) for i in range(self.lista.count()) if self.lista.item(i).checkState()==Qt.Checked]

    def filtrar(self,s):
        """Categorias mutuamente exclusivas; seleção preservada entre filtros."""
        filtro=self.filtro.checkedId()
        for i in range(self.lista.count()):
            item=self.lista.item(i)
            bloat=bool(item.data(Qt.UserRole+1))
            mostrar=normalizar(s) in normalizar(item.text()+" "+str(item.data(Qt.UserRole))) and (filtro==0 or (filtro==1 and bloat) or (filtro==2 and not bloat))
            item.setHidden(not mostrar)
        self.lista.doItemsLayout()
        self.estado()

    def atualizar_resumo(self):
        """Contabiliza todos os itens e informa seleções fora do filtro."""
        itens=[self.lista.item(i) for i in range(self.lista.count())]
        marcados=[i for i in itens if i.checkState()==Qt.Checked]
        ocultos=sum(i.isHidden() for i in marcados)
        self.notice.setText(f"{sum(not i.isHidden() for i in itens)} de {len(itens)} aplicativos • {len(marcados)} selecionado(s)"+(f" ({ocultos} fora do filtro)" if ocultos else ""))

    def marcar(self):
        """Marca bloatware visível para revisão, sem executar nenhuma remoção."""
        if self.job:return
        self.lista.blockSignals(True)
        for i in range(self.lista.count()):
            item=self.lista.item(i)
            if not item.isHidden() and item.data(Qt.UserRole+1):item.setCheckState(Qt.Checked)
        self.lista.blockSignals(False);self.estado()

    def desmarcar(self):
        if self.job:return
        self.lista.blockSignals(True)
        for i in range(self.lista.count()):self.lista.item(i).setCheckState(Qt.Unchecked)
        self.lista.blockSignals(False);self.estado()

    def estado(self,*_):
        self.remove.setEnabled(not self.job and bool(self.selecionados()))
        self.remove.setText(f"Desinstalar ({len(self.selecionados())})")
        self.refresh.setEnabled(not self.job);self.lista.setEnabled(not self.job)
        self.close_button.setEnabled(not self.job)
        self.selecionar.setEnabled(not self.job and any(not self.lista.item(i).isHidden() and self.lista.item(i).data(Qt.UserRole+1) and self.lista.item(i).checkState()!=Qt.Checked for i in range(self.lista.count())))
        self.limpar.setEnabled(not self.job and bool(self.selecionados()))
        if not self.job and not self.erro_consulta and self.consultado:self.atualizar_resumo()

    def executar(self,fn):
        if self.job:return
        self.erro_consulta=False;self.job=Tarefa(fn,self);self.estado();self.progresso.show();self.notice.setText("Aguarde a conclusão…")
        self.job.resultado.connect(self.resultado);self.job.finished.connect(self.fim);self.job.start()

    def resultado(self,result):
        if isinstance(result,Exception):
            self.erro_consulta=True;self.lista.clear();self.notice.setText(str(result)[:500])
            for item in self.resumos:item.setText("—")
            return
        messages=[]
        if isinstance(result,tuple):
            if isinstance(result[0],dict):result,self.ico=result
            else:messages,result=result
        self.consultado=True;self.lista.blockSignals(True);self.lista.clear()
        for package,(name,ident) in sorted(result.items(),key=lambda kv:kv[1][0].casefold()):
            bloat=ident.casefold() in BLOAT
            descricao=DESCRICOES.get(ident.casefold(),"Aplicativo opcional")
            item=QListWidgetItem(name+"\n"+descricao+(" • Bloatware sugerido" if bloat else ""))
            icon=QIcon(self.ico.get(package,""))
            if icon.isNull():
                from sistema import ASSETS
                icon=QIcon(str(ASSETS/"icones/package.svg"))
            item.setIcon(icon)
            item.setData(Qt.UserRole,package);item.setData(Qt.UserRole+1,bloat);item.setToolTip(name+"\n"+ident+("\nRemoção opcional" if bloat else ""))
            item.setFlags(item.flags()|Qt.ItemIsUserCheckable);item.setCheckState(Qt.Unchecked);self.lista.addItem(item)
        self.lista.blockSignals(False)
        bloat_count=sum(self.lista.item(i).data(Qt.UserRole+1) for i in range(self.lista.count()))
        for widget,n in zip(self.resumos,(self.lista.count(),bloat_count,self.lista.count()-bloat_count)):widget.setText(str(n))
        self.filtrar(self.search.text())
        if not messages:self.notice.setText(f"{sum(not self.lista.item(i).isHidden() for i in range(self.lista.count()))} de {self.lista.count()} aplicativos.")
        if messages:self.notice.setText(f"{sum(': removido' in s for s in messages)} removido(s); {sum(': falha' in s for s in messages)} falha(s).")
        if messages:
            from visual import resultado as mostrar
            mostrar(self,"Remoção de aplicativos","Parcial" if any(": falha" in s for s in messages) else "Concluído","Resultado por aplicativo:", "\n".join(messages))

    def fim(self):
        self.job.deleteLater();self.job=None;self.progresso.hide();self.estado()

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

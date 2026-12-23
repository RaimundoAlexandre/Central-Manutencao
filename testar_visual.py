"""Captura janelas reais Qt, com dados simulados e nenhuma ação no Windows."""
import os
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","windows" if os.name=="nt" else "offscreen")
import idioma
idioma.IDIOMA="pt"
from PySide6.QtWidgets import QApplication,QPushButton
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
from central import Window,STYLE
from apps_nativos import TelaAppsNativos,APPS
from gerenciar_apps import TelaProgramas
from inicializacao import TelaInicializacao
from mouse import TelaMouse
from tela_directx import TelaDirectX
from integradas import TelaIntegrada
from politicas import TelaPoliticas
from privacidade_windows import TelaPrivacidade,FIELDS
from selecao import Seletor,CATALOGO
from tema import aplicar_tema

app=QApplication([]);app.setStyle("Fusion");app.setStyleSheet(STYLE)
w=Window(False);w.resize(1100,660);w.show()
out=Path("capturas-visuais");out.mkdir(exist_ok=True)

def capturar(dlg,nome):
    """Captura o widget renderizado, sem redimensionamento artificial da imagem."""
    dlg.show();app.processEvents();QTest.qWait(70)
    if dlg.width()>1200 or dlg.height()>760:raise AssertionError((nome,dlg.size(),dlg.minimumSizeHint()))
    assert dlg.grab().save(str(out/(nome+".png"))),nome

def fechar(dlg):
    dlg.close();dlg.deleteLater();app.processEvents()

# Abrir uma janela nativa não pede confirmação nem dispara novo processamento.
with patch.object(w,"confirm") as confirm,patch("operacoes.launch",return_value=("Solicitado","teste")) as launch,patch.object(w,"complete"):
    for nome in ("Painel de Controle","Propriedades do sistema"):w.start(nome)
    confirm.assert_not_called();assert launch.call_count==2
with patch.object(w,"confirm",return_value=False) as confirm,patch.object(w,"dispatch") as dispatch:
    w.start("Reparar Windows");confirm.assert_called_once();dispatch.assert_not_called()

dlg=TelaAppsNativos(w);dlg.first=False
dlg.resultado({k+"_1.0_x64__exemplo":(v,k) for k,v in list(APPS.items())[:16]})
capturar(dlg,"01-aplicativos-nativos")
assert dlg.lista.count()==16
rect1=dlg.lista.visualItemRect(dlg.lista.item(0))
rect2=dlg.lista.visualItemRect(dlg.lista.item(1))
assert rect1.y()==rect2.y() and rect1.x()!=rect2.x(),(rect1,rect2)
assert rect1.width()>=dlg.lista.gridSize().width()-16,(rect1,dlg.lista.gridSize())
dlg.lista.item(0).setCheckState(Qt.Checked);assert dlg.remove.isEnabled()
fechar(dlg)

dlg=TelaProgramas(w);dlg.primeira=False;dlg.carregadas.update(dlg.tables)
dlg.mode="inventario";dlg.receber([{"DisplayName":n,"DisplayVersion":v,"Publisher":"Fabricante","EstimatedSize":33000,"InstallDate":"20261201","InstallLocation":r"C:\Program Files\Exemplo"} for n,v in (("7-Zip","26.04"),("Discord","1.0"),("AMD Chipset Software","7.06"),("Steam","2.10"),("Visual Studio Code","1.109"))])
dlg.tables["inventario"].selectRow(0);capturar(dlg,"02-aplicativos-info")
assert dlg.controls[6].isVisible() and not dlg.controls[3].isVisible()
dlg.mode="upgrade";dlg.receber([["7-Zip","7zip.7zip","26.00","26.04","winget"]]);dlg.tabs.setCurrentIndex(1);dlg.tables["upgrade"].selectRow(0);capturar(dlg,"03-aplicativos-atualizacoes")
assert dlg.controls[3].isVisible() and not dlg.controls[5].isVisible()
dlg.mode="list";dlg.receber([["Discord","Discord.Discord","1.0","winget"]]);dlg.tabs.setCurrentIndex(2);dlg.tables["list"].selectRow(0);capturar(dlg,"04-aplicativos-desinstalacao")
assert dlg.controls[5].isVisible() and not dlg.controls[3].isVisible();fechar(dlg)

with patch("selecao.Seletor.icone_online"):
    dlg=Seletor(w,"Instalar aplicativos",[(g,n,k,k) for g,itens in CATALOGO.items() for n,k in itens.items()],pacotes=True,mais=[("Outros","Exemplo","Exemplo.App","Exemplo")])
    capturar(dlg,"05-instalar-aplicativos");fechar(dlg)
dlg=TelaMouse(w);dlg.first=False
dlg.receber(dict(speed=10,accel=(6,10,1),swap=False,click=500,scroll=3,route=2,trails=0));dlg.estado()
capturar(dlg,"06-mouse");fechar(dlg)

dlg=TelaDirectX(w);capturar(dlg,"07-directx");fechar(dlg)
dlg=TelaInicializacao(w);dlg.first=False;dlg.receber(({"Steam":("teste",1),"Discord":("teste2",1)},{"Spotify":("teste3",1)},[{"Name":"Microsoft OneDrive"}]))
capturar(dlg,"08-inicializacao");fechar(dlg)

volume=[{"DriveLetter":"C","FileSystemLabel":"Windows","FileSystem":"NTFS","Size":512*2**30,"SizeRemaining":250*2**30,"HealthStatus":"Healthy","UniqueId":"x","MediaType":"SSD"},
        {"DriveLetter":"D","FileSystemLabel":"Arquivos","FileSystem":"NTFS","Size":2*2**40,"SizeRemaining":1*2**40,"HealthStatus":"Healthy","UniqueId":"y","MediaType":"HDD"}]
dlg=TelaIntegrada(w,"Otimizar discos");dlg.first=False;dlg.modo="consulta";dlg.concluido(volume);capturar(dlg,"09-otimizar-discos");dlg.escolha.button(0).click();assert dlg.unidade_selecionada()==volume[0];fechar(dlg)
info={"Manufacturer":"Exemplo","Model":"Workstation","SystemType":"x64","Name":"COMPUTADOR","TotalPhysicalMemory":32*2**30,"NumberOfLogicalProcessors":16,"Domain":"WORKGROUP","Windows":"Microsoft Windows 11 Pro","Build":"26100","CPU":"AMD Ryzen 7","BIOS":"1.0.0"}
dlg=TelaIntegrada(w,"Informações do sistema");dlg.first=False;dlg.modo="consulta";dlg.concluido([info]);capturar(dlg,"10-informacoes");fechar(dlg)
part={"DiskNumber":0,"PartitionNumber":1,"DriveLetter":"C","Type":"Basic","Size":900,"Offset":100,"IsBoot":True,"IsSystem":False}
dlg=TelaIntegrada(w,"Gerenciar discos");dlg.first=False;dlg.modo="discos_completo";dlg.concluido(([part],[{"Number":0,"Name":"SSD NVMe","Size":1000,"Partitions":[part]}]));capturar(dlg,"11-gerenciar-discos");fechar(dlg)
dlg=TelaIntegrada(w,"Windows Update");dlg.first=False;dlg.modo="historico";dlg.concluido([{"Title":"Atualização cumulativa do Windows","Date":"2026-12-21 10:45","Result":2,"Operation":1}]);capturar(dlg,"12-windows-update");fechar(dlg)
dlg=TelaPoliticas(w);dlg.first=False;dlg.resultado(dict(auto=0,auoption=None,peer_efetivo=0,peer=0,band=30,start=8,end=18,active=1,restore=True));dlg.enable(True);capturar(dlg,"13-politicas");fechar(dlg)
dlg=TelaPrivacidade(w);dlg.first=False;dlg.resultado({k:(None,tuple(v[3]),False,None) for k,v in FIELDS.items()});dlg.enable();capturar(dlg,"14-privacidade");fechar(dlg)
w.go(8);capturar(w,"15-configuracoes")
aplicar_tema(app,"claro");capturar(w,"16-configuracoes-claro")
w.close()
print("Capturas dos widgets reais geradas; verificações de fluxo e layout aprovadas.")

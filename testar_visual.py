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
from apps_nativos import TelaAppsNativos,APPS,BLOAT
from gerenciar_apps import TelaProgramas
from inicializacao import TelaInicializacao,estado_aprovacao
from armazenamento import TelaArmazenamento
from limpeza import EscolherLimpeza
import winreg
from mouse import TelaMouse
from tela_directx import TelaDirectX
from integradas import TelaIntegrada
from politicas import TelaPoliticas
from privacidade_windows import TelaPrivacidade,FIELDS
from selecao import Seletor,CATALOGO
from tema import aplicar_tema
from paineis_consulta import TelaConsultaVisual
from desempenho import TelaDesempenho
from selecao_manutencao import TelaManutencao
from dicas import DICAS
from sistema import VERIFICACOES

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
dlg.filtro.button(1).click();app.processEvents()
bloat={dlg.lista.item(i).data(Qt.UserRole) for i in range(dlg.lista.count()) if not dlg.lista.item(i).isHidden()}
dlg.filtro.button(2).click();app.processEvents()
utils={dlg.lista.item(i).data(Qt.UserRole) for i in range(dlg.lista.count()) if not dlg.lista.item(i).isHidden()}
assert bloat and utils and not bloat & utils and len(bloat|utils)==dlg.lista.count()
assert bloat=={dlg.lista.item(i).data(Qt.UserRole) for i in range(dlg.lista.count()) if dlg.lista.item(i).data(Qt.UserRole+1)}
dlg.filtro.button(0).click()
fechar(dlg)

dlg=TelaProgramas(w);dlg.primeira=False;dlg.carregadas.update(dlg.tables)
dlg.mode="inventario";dlg.receber([{"DisplayName":n,"DisplayVersion":v,"Publisher":"Fabricante","EstimatedSize":33000,"InstallDate":"20261201","InstallLocation":r"C:\Program Files\Exemplo"} for n,v in (("7-Zip","26.04"),("Discord","1.0"),("AMD Chipset Software","7.06"),("Steam","2.10"),("Visual Studio Code","1.109"))])
dlg.tables["inventario"].selectRow(0);capturar(dlg,"02-aplicativos-info")
assert dlg.controls[6].isVisible() and not dlg.controls[3].isVisible()
dlg.mode="upgrade";dlg.receber([["7-Zip","7zip.7zip","26.00","26.04","winget"]]);dlg.tabs.setCurrentIndex(1);dlg.tables["upgrade"].selectRow(0);capturar(dlg,"03-aplicativos-atualizacoes")
assert dlg.controls[3].isVisible() and not dlg.controls[5].isVisible()
dlg.mode="list";dlg.receber([["Discord","Discord.Discord","1.0","winget"],["7-Zip","7zip.7zip","26.04","winget"]]);dlg.tabs.setCurrentIndex(2);dlg.tables["list"].selectRow(0)
assert not dlg.controls[5].isEnabled()
for i in range(2):dlg.tables["list"].item(i,0).setCheckState(Qt.Checked)
assert dlg.marcados("list")==["Discord.Discord","7zip.7zip"] and "(2)" in dlg.controls[5].text()
with patch("gerenciar_apps.confirmar",return_value=False) as c,patch.object(dlg,"executar") as ex:
    dlg.acao("list");c.assert_called_once();ex.assert_not_called()
capturar(dlg,"04-aplicativos-desinstalacao")
assert dlg.controls[5].isVisible() and not dlg.controls[3].isVisible();fechar(dlg)

with patch("selecao.Seletor.icone_online"):
    dlg=Seletor(w,"Instalar aplicativos",[(g,n,k,k) for g,itens in CATALOGO.items() for n,k in itens.items()],pacotes=True,mais=[("Outros","Exemplo","Exemplo.App","Exemplo")])
    capturar(dlg,"05-instalar-aplicativos");fechar(dlg)
dlg=TelaMouse(w);dlg.first=False
dlg.receber(dict(speed=10,accel=(6,10,1),swap=False,click=500,scroll=3,route=2,trails=0));dlg.estado()
capturar(dlg,"06-mouse");fechar(dlg)

dlg=TelaDirectX(w);capturar(dlg,"07-directx");fechar(dlg)
dlg=TelaInicializacao(w);dlg.first=False;dlg.receber(({"Steam":("teste",1),"Discord":("teste2",1)},{"Spotify":("teste3",1)},[{"Name":"Microsoft OneDrive"}],{"discord":False}))
assert [row[1] for row in dlg.rows if row[4] is not None and row[4].isChecked()]==["Steam"]
assert not dlg.apply.isEnabled()
assert estado_aprovacao(bytes([3])+bytes(11),winreg.REG_BINARY) is False
assert estado_aprovacao(bytes([9])+bytes(11),winreg.REG_BINARY) is None
capturar(dlg,"08-inicializacao");fechar(dlg)

volume=[{"DriveLetter":"C","FileSystemLabel":"Windows","FileSystem":"NTFS","Size":512*2**30,"SizeRemaining":250*2**30,"HealthStatus":"Healthy","UniqueId":"x","MediaType":"SSD"},
        {"DriveLetter":"D","FileSystemLabel":"Arquivos","FileSystem":"NTFS","Size":2*2**40,"SizeRemaining":1*2**40,"HealthStatus":"Healthy","UniqueId":"y","MediaType":"HDD"}]
dlg=TelaIntegrada(w,"Otimizar discos");dlg.first=False;dlg.modo="consulta";dlg.concluido(volume);capturar(dlg,"09-otimizar-discos");dlg.escolha.button(0).click();dlg.escolha.button(1).click();assert dlg.unidades_selecionadas()==volume and all(b.isEnabled() for b in dlg.acoes)
with patch("integradas.confirmar",return_value=False),patch.object(dlg,"executar") as ex:
    dlg.otimizar(False);ex.assert_not_called()
capturar(dlg,"09b-otimizar-selecao");fechar(dlg)
dlg=TelaArmazenamento(w);dlg.first=False;dlg.receber([("C:/","Windows","SSD",512*2**30,250*2**30),("D:/","Arquivos","HDD",2*2**40,2**40)])
assert not dlg.iniciar.isEnabled();next(b for b in dlg.group.buttons() if b.property("path")=="D:/").click();assert dlg.selecao()[0]=="D:/" and dlg.iniciar.isEnabled()
capturar(dlg,"22-armazenamento");fechar(dlg)
dlg=EscolherLimpeza(w);assert dlg.analisar_btn.text()=="Iniciar limpeza";capturar(dlg,"23-limpeza-completa");fechar(dlg)
info={"Manufacturer":"Exemplo","Model":"Workstation","SystemType":"x64","Name":"COMPUTADOR","TotalPhysicalMemory":32*2**30,"NumberOfLogicalProcessors":16,"Domain":"WORKGROUP","Windows":"Microsoft Windows 11 Pro","Build":"26100","CPU":"AMD Ryzen 7","BIOS":"1.0.0"}
dlg=TelaIntegrada(w,"Informações do sistema");dlg.first=False;dlg.modo="consulta";dlg.concluido([info]);capturar(dlg,"10-informacoes");fechar(dlg)
part={"DiskNumber":0,"PartitionNumber":1,"DriveLetter":"C","Type":"Basic","Size":900,"Offset":100,"IsBoot":True,"IsSystem":False}
dlg=TelaIntegrada(w,"Gerenciar discos");dlg.first=False;dlg.modo="discos_completo";dlg.concluido(([part],[{"Number":0,"Name":"SSD NVMe","Size":1000,"Partitions":[part]}]));capturar(dlg,"11-gerenciar-discos");fechar(dlg)
dlg=TelaIntegrada(w,"Windows Update");dlg.first=False;dlg.modo="historico";dlg.concluido([{"Title":"Atualização cumulativa do Windows","Date":"2026-12-21 10:45","Result":2,"Operation":1}]);capturar(dlg,"12-windows-update");fechar(dlg)
dlg=TelaPoliticas(w);dlg.first=False;dlg.resultado(dict(auto=0,auoption=None,peer_efetivo=0,peer=0,band=30,start=8,end=18,active=1,restore=True));dlg.enable(True);capturar(dlg,"13-politicas");fechar(dlg)
dlg=TelaPrivacidade(w);dlg.first=False;dlg.resultado({k:(None,tuple(v[3]),False,None) for k,v in FIELDS.items()});dlg.enable();capturar(dlg,"14-privacidade");fechar(dlg)
som=[{"Name":n,"Manufacturer":"Exemplo","Status":"OK","PNPDeviceID":"TESTE"} for n in ("Realtek High Definition Audio","Dispositivo de áudio USB","NVIDIA High Definition Audio","AMD High Definition Audio","NVIDIA Virtual Audio Device")]
dlg=TelaConsultaVisual(w,"Som");dlg.first=False;dlg.receber(som);capturar(dlg,"17-som");fechar(dlg)
adap=[{"Name":"Ethernet","InterfaceDescription":"Realtek PCIe GbE Family Controller","Status":"Up","LinkSpeed":"1 Gbps","MacAddress":"00-11-22-33-44-55","MediaType":"802.3"}]
dlg=TelaConsultaVisual(w,"Adaptadores de rede");dlg.first=False;dlg.receber(adap);capturar(dlg,"18-adaptadores");fechar(dlg)
rede=[{"InterfaceAlias":"Ethernet","InterfaceDescription":"Realtek PCIe GbE","InterfaceIndex":2,"Status":"Up","IPv4":["192.168.1.105"],"PrefixLength":[24],"IPv4Gateway":["192.168.1.1"],"DNS":["1.1.1.1","8.8.8.8"],"Dhcp":"Automática (DHCP)","LinkSpeed":"1 Gbps","MacAddress":"00-11-22-33-44-55","IPv6":["fe80::1"]}]
dlg=TelaConsultaVisual(w,"Informações de rede");dlg.first=False;dlg.receber(rede);capturar(dlg,"19-informacoes-rede");assert dlg.atual()==rede[0];fechar(dlg)
dlg=TelaDesempenho(w);dlg.initial_read=True;dlg.concluir_consulta({"data":"Última avaliação do Windows","scores":{"SystemScore":8.15,"CpuScore":9.2,"MemoryScore":9.2,"GraphicsScore":9.9,"DiskScore":8.15},"metrics":{},"consulta":True});capturar(dlg,"20-desempenho");fechar(dlg)
dlg=TelaManutencao(w,[("Diagnóstico",n,n,DICAS[n]) for n in VERIFICACOES]);dlg.marcar(True);assert dlg.selecionados()==list(VERIFICACOES);capturar(dlg,"21-manutencao");dlg.marcar(False);assert not dlg.revisar.isEnabled();fechar(dlg)
w.go("configuracoes");capturar(w,"15-configuracoes")
aplicar_tema(app,"claro");capturar(w,"16-configuracoes-claro")
dlg=TelaConsultaVisual(w,"Informações de rede");dlg.first=False;dlg.receber(rede);capturar(dlg,"22-rede-claro");fechar(dlg)
w.close()
print("Capturas dos widgets reais geradas; verificações de fluxo e layout aprovadas.")

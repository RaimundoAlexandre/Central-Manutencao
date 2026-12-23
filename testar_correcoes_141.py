"""Regressões das pendências manuais 1.4.0; sem alterações reais."""
import os,sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
if os.name!="nt":
    sys.modules.setdefault("winreg",SimpleNamespace(HKEY_LOCAL_MACHINE=1,HKEY_CURRENT_USER=2,KEY_WOW64_64KEY=256,KEY_WOW64_32KEY=512,REG_DWORD=4,REG_BINARY=3,REG_SZ=1,REG_EXPAND_SZ=2))
from PySide6.QtWidgets import QApplication,QSlider
from central import Window
from tema import aplicar_tema
from inicializacao import TelaInicializacao
from tela_som import TelaSom
from dispositivos import TelaDispositivos
from disco_operacoes import proteger,editar_volume,criar_virtual
from sistema import dados_discos,disk_cards
from integradas import TelaIntegrada
import sistema

def recusa(fn):
    try:fn()
    except (ValueError,RuntimeError):pass
    else:raise AssertionError("Operação deveria ser recusada.")

with patch.object(sistema,"read_json",return_value=[{"FriendlyName":"NVMe","Size":1024**3,"BusType":17,"MediaType":4,"HealthStatus":0,"ObjectId":"x"}]),patch.object(sistema,"ps",side_effect=TimeoutError):
    r=dados_discos();assert r[0]["HealthStatus"]==0 and "ObjectId" not in r[0]
    assert disk_cards(r)[0][1]["Temperatura"]=="Não informado"
with patch.object(sistema,"read_json",side_effect=[RuntimeError("WMI"),[{"FriendlyName":"Fallback","HealthStatus":None}]]):
    assert disk_cards(dados_discos())[0][1]["Saúde informada pelo Windows"]=="Não informado"
with patch("gpu_sensores.nvml",return_value={}),patch.object(sistema,"read_json",return_value={"uso":None}):
    assert sistema.gpu().get("uso") is None
with patch("gpu_sensores.nvml",return_value={"uso":0,"temp":42}):
    assert sistema.gpu()["uso"]==0

ident=dict(DiskNumber=2,PartitionNumber=1,Offset=1048576,Size=2**30,DriveLetter="D",Guid="{12345678-1234-1234-1234-123456789abc}",UniqueId="part",DiskUniqueId="disco",IsBoot=False,IsSystem=False,BusType="NVMe")
recusa(lambda:proteger(ident))
with patch("disco_operacoes.ps") as ps:
    editar_volume(ident,"nome","Arquivos");assert "Set-Volume" in ps.call_args.args[0]
    recusa(lambda:editar_volume(dict(ident,IsBoot=True),"nome","Outro"))
    recusa(lambda:editar_volume(ident,"letra","C"))
    recusa(lambda:criar_virtual({"BusType":"NVMe","Number":2},2**20))
    assert ps.call_count==1
    criar_virtual(dict(BusType="File Backed Virtual",Number=2,UniqueId="teste"),2**20)
    script=ps.call_args.args[0]
    assert script.index("$atual=Get-Disk") < script.index("Format-Volume -Partition $q") and "$q.UniqueId -cne $p.UniqueId" in script

app=QApplication([]);app.setStyle("Fusion");w=Window(False)
dest=Path("capturas-correcoes");dest.mkdir(exist_ok=True)
ini=TelaInicializacao(w);ini.first=False
ini.receber(({}, {}, [{"Name":"Exemplo","Command":"teste.exe","Escopo":"Computador 64 bits","Ident":("teste.exe",1),"Estado":True,"Conflito":False}], {}))
assert ini.rows[0][4].isEnabled()
ini.rows[0][4].click();assert ini.apply.isEnabled()
with patch("inicializacao.confirmar",return_value=False),patch.object(ini,"executar") as ex:
    ini.confirmar();ex.assert_not_called()
ini.descartar();assert not ini.apply.isEnabled()

som=TelaSom(w);som.first=False
som.render([dict(id="x",nome="Saída simulada",fluxo=0,estado=1,padrao=True,volume=40,mudo=False),dict(id="y",nome="Microfone simulado",fluxo=1,estado=1,padrao=True,volume=80,mudo=False)])
assert len(som.findChildren(QSlider))==2
with patch("tela_som.confirmar",return_value=False),patch.object(som,"executar") as ex:
    som.aplicar({"id":"x","nome":"Saída"},25,False);ex.assert_not_called()
dev=TelaDispositivos(w);dev.first=False
dev.receber([{"Nome":"GPU simulada","Classe":"Display","Estado":"OK","Problema":0,"Versao":"1.0"},{"Nome":"Dispositivo desconhecido","Classe":None,"Estado":"Error","Problema":28}])
assert dev.tree.topLevelItemCount()==2
dev.filtro.setCurrentIndex(1);assert dev.tree.topLevelItemCount()==1
dev.filtro.setCurrentIndex(0)
d=TelaIntegrada(w,"Otimizar discos");d.first=False;d.modo="otimizacao"
with patch.object(w,"complete") as rec,patch("integradas.resultado") as popup:
    d.concluido((0,"Saída do teste"));popup.assert_not_called();assert rec.call_args.kwargs["mostrar_popup"] is False
for tema in ("escuro","claro"):
    aplicar_tema(app,tema)
    for nome,dlg in (("inicio",w),("som",som),("dispositivos",dev),("inicializacao",ini)):
        dlg.show();app.processEvents();assert dlg.grab().save(str(dest/f"{nome}-{tema}.png"));dlg.hide()
print("Correções 1.4.1: inventário, GPU, autorização, Qt e proteção de discos verificadas.")
if os.name=="nt" and os.getenv("WINOPTIMUS_TEST_NATIVE_CORRECOES")=="1":
    import audio_windows,dispositivos
    nativos=dados_discos();assert isinstance(nativos,list) and nativos
    pnp=dispositivos.consultar();assert isinstance(pnp,list) and pnp
    # A VM pode não possuir hardware de áudio, sem criar dispositivos artificiais.
    try:assert isinstance(audio_windows.consultar(),list)
    except OSError as e:
        print("Core Audio indisponível nesta VM:",e)
    print("Consultas nativas de discos e PnP aprovadas; nenhum comando de alteração executado.")

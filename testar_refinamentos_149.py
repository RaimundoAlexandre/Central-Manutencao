"""Validação direcionada no Windows: sem tráfego M-Lab ou escrita em mídia física."""
import asyncio
import os
from pathlib import Path
from threading import Event
from unittest.mock import patch, AsyncMock
from PySide6.QtWidgets import QApplication
from central import Window
from tema import aplicar_tema
import rede_motor as rede
from capacidade_disco import candidatos, inventario, volume_guid
from particionamento import formatavel, acao_volume, limpar_disco, nova_particao, MIB

assert os.name=="nt","Executar somente no Windows."
alvo=dict(machine="mlab1.measurement-lab.org",download="wss://fixture.invalid/download",upload="wss://fixture.invalid/upload")
etapas=[]
with patch.object(rede,"latencia_inicial",AsyncMock(return_value=50)),patch.object(rede,"_teste",AsyncMock(side_effect=[(592.,50.),RuntimeError("token privado")])) as t:
    r=rede.medir(alvo,lambda *a:etapas.append(a),Event())
    assert r["download"]==592 and r["upload"] is None and r["ping"]==50 and t.await_count==2
    assert "token privado" not in str(r) and etapas[0][0]=="ping"
with patch.object(rede,"latencia_inicial",AsyncMock(return_value=50)),patch.object(rede,"_teste",AsyncMock(side_effect=[RuntimeError(),(300.,51.)])) as t:
    r2=rede.medir(alvo,lambda *_:None,Event())
    assert r2["download"] is None and r2["upload"]==300 and t.await_count==2
d=dict(dns=True,gateways=1,adaptador="{12345678-1234-1234-1234-123456789abc}",rss=False,
    tcp=dict(AutoTuningLevelLocal="Disabled",AutoTuningLevelGroupPolicy="NotConfigured",AutoTuningLevelEffective="Disabled"))
assert rede.recomendacoes(d)==["tcp","rss"]
assert rede.recomendacoes(dict(d,rss=None,tcp=dict(d["tcp"],AutoTuningLevelGroupPolicy="Normal")))==[]
# USB com identificador do modelo genérico e GUID de montagem realista.
g=r"\\?\Volume{12345678-1234-1234-1234-123456789abc}"+"\\"
p=dict(PartitionNumber=1,Size=256*MIB,Offset=MIB,DriveLetter="E",GptType="{EBD0A0A2-B9E5-4433-87C0-68B6B72699C7}",UniqueId=None,FileSystem="EXFAT",VolumePath=g,SizeRemaining=200*MIB,IsBoot=False,IsSystem=False,IsHidden=False,IsReadOnly=False,IsOffline=False)
disk=dict(Number=4,Name="Generic Flash Disk",Path="USB-instance",UniqueId=None,Size=512*MIB,BusType="USB",PartitionStyle="GPT",IsBoot=False,IsSystem=False,IsReadOnly=False,IsOffline=False,IsClustered=False,BootFromDisk=False,HealthStatus="Healthy",Partitions=[p])
assert volume_guid(g) and len(candidatos([disk]))==1
assert not candidatos([dict(disk,IsReadOnly=None)])
raw=dict(p,FileSystem="RAW",DriveLetter=None,VolumePath=None)
assert formatavel(disk,raw)
with patch("particionamento.ps") as ps:
    acao_volume(disk,raw,"formatar","exFAT",False)
    script=ps.call_args.args[0]
    assert "Clear-Disk" not in script and script.index("Format-Volume")<script.index("Add-PartitionAccessPath")
    limpar_disco(disk,True,False,"exFAT")
    script=ps.call_args.args[0]
    assert script.index("Clear-Disk")<script.index("New-Partition")<script.index("Format-Volume")<script.index("Add-PartitionAccessPath")
    assert "Path -ceq" in script
assert "-AssignDriveLetter" not in nova_particao().split("New-Partition")[1].splitlines()[0]
assert "Formate" in inventario([dict(disk,Partitions=[dict(p,FileSystem="RAW")])])[0][2]
app=QApplication([]);w=Window(False);w.go("rede");w.show()
painel=w.painel_rede
with patch.object(w,"complete"):
    painel.receber_teste(r);assert "592.0" in painel.medidas["download"].text()
    painel.receber_diag(dict(d,ativas=1,dns_configurado=True,local=rede.sondas([1]*4),externo=rede.sondas([50]*4)))
    assert painel.btn_opt.isEnabled()
    painel.receber_teste(r2);assert "300.0" in painel.medidas["upload"].text()
out=Path("capturas-refinamentos-149");out.mkdir(exist_ok=True)
for tema in ("escuro","claro"):
    aplicar_tema(app,tema)
    for largura,altura in ((850,545),(1280,720)):
        w.resize(largura,altura);app.processEvents()
        assert w.stack.currentWidget().verticalScrollBar().maximum()==0
        assert w.stack.currentWidget().horizontalScrollBar().maximum()==0
        assert painel.vel.height()>=112
        assert painel.width()<=w.rede_tabs.width() and painel.height()<=w.rede_tabs.height()
        assert w.grab().save(str(out/f"rede-{tema}-{largura}.png"))
w.close()
print("Refinamentos 1.4.9: fases, proteção, formatação e layout validados.")

"""Regressões de saúde e autenticidade de discos, sem alterar partições."""
import ctypes as C
import os,sys
from pathlib import Path
from threading import Event
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from central import Window
from tema import aplicar_tema
from tela_saude_discos import TelaSaudeDiscos
from capacidade_disco import candidatos,inventario,testar_blocos,BLOCO,RESERVA

def recusa(fn):
    try:fn()
    except (ValueError,OSError,RuntimeError):return
    raise AssertionError("Operação deveria ser recusada.")

# Simula armazenamento bom e falso (sobrescreve os blocos anteriores).
class Arq:
    def __init__(self,_):self.dados=[];self.i=0
    def __enter__(self):return self
    def __exit__(self,*_):self.closed=True
    def transferir(self,buf,gravar):
        if gravar:self.dados.append(C.string_at(buf,BLOCO))
        else:C.memmove(buf,self.dados[self.i],BLOCO);self.i+=1
    def preparar_leitura(self):self.i=0
class Falso(Arq):
    def transferir(self,buf,gravar):
        if gravar:self.dados=[C.string_at(buf,BLOCO)]*2
        else:super().transferir(buf,gravar)
for cls,erro in ((Arq,None),(Falso,0)):
    r=testar_blocos("teste",RESERVA+2*BLOCO,Event(),lambda *_:None,cls)
    assert r["erro"]==erro and r["verificados"]==(2 if erro is None else 0)
e=Event();e.set();assert testar_blocos("teste",RESERVA+BLOCO,e,lambda *_:None,Arq)["cancelado"]

def disco(n,bus="NVMe",critico=False):
    p=dict(DiskNumber=n,PartitionNumber=1,Offset=2**20,Size=2**30,DriveLetter=chr(67+n),Type="Basic",GptType="{EBD0A0A2-B9E5-4433-87C0-68B6B72699C7}",Guid="{12345678-1234-1234-1234-123456789abc}",UniqueId="p"+str(n),DiskUniqueId="d"+str(n),BusType=bus,VolumePath=r"\\?\Volume{12345678-1234-1234-1234-123456789abc}"+"\\",FileSystem="NTFS",FileSystemLabel="Dados",VolumeSize=2**30,SizeRemaining=900*2**20,IsBoot=critico,IsSystem=False,IsOffline=False,IsReadOnly=False,IsHidden=False)
    return dict(Number=n,Size=2**31,Name="Disco exemplo "+str(n),BusType=bus,UniqueId="d"+str(n),PartitionStyle="GPT",BootFromDisk=False,IsClustered=False,HealthStatus="Healthy",LargestFreeExtent=512*2**20,IsBoot=critico,IsSystem=False,IsOffline=False,IsReadOnly=False,Partitions=[p])
d0,d1,d2=disco(0,critico=True),disco(1),disco(2,"USB")
assert len(candidatos([d0,d1,d2]))==1,candidatos([d0,d1,d2])
d2["Partitions"][0]["VolumePath"]="D:\\";assert not candidatos([d2]);d2=disco(2,"USB")
app=QApplication([]);app.setStyle("Fusion");w=Window(False)
saude=TelaSaudeDiscos(w);saude.first=False;saude.carregado=True
saude.receber(0,[("SSD NVMe",{"Saúde informada pelo Windows":"Saudável","Temperatura":"53 °C","Desgaste informado":"0%","Capacidade":"476,9 GiB","Tipo":"SSD NVMe"}),("Kingston",{"Saúde informada pelo Windows":"Saudável","Temperatura":"Não informado","Capacidade":"931 GiB"})])
saude.modo="lista";saude.receber_job(inventario([d2]));assert saude.tabs.count()==2
with patch("tela_saude_discos.confirmar",return_value=False),patch.object(saude,"executar") as ex:saude.autorizar(saude.combo.currentData());ex.assert_not_called()
# Modo completo permanece padrão; rápido é explícito e exige identidade física.
assert saude.tipo_teste.currentData() is False
d2["Path"]="usb-confirmado"
saude.modo="lista";saude.receber_job(inventario([d2]))
saude.tipo_teste.setCurrentIndex(1);assert saude.testar.isEnabled()
with patch("tela_saude_discos.confirmar",return_value=False),patch.object(saude,"executar") as ex:
    saude.autorizar(saude.combo.currentData(),True);ex.assert_not_called()
virtual=dict(saude.combo.currentData(),BusType="File Backed Virtual",VhdTeste={"ImagePath":"teste"})
saude.combo.addItem("VHD laboratório",virtual);saude.combo.setCurrentIndex(saude.combo.count()-1)
assert not saude.testar.isEnabled()
saude.tipo_teste.setCurrentIndex(0);assert saude.testar.isEnabled()
saude.modo="lista";saude.receber_job(inventario([d2]))
dest=Path("capturas-discos-142");dest.mkdir(exist_ok=True)
for tema in ("escuro","claro"):
    aplicar_tema(app,tema)
    for nome,janela,aba in (("saude",saude,0),("capacidade",saude,1)):
        if aba is not None:saude.tabs.setCurrentIndex(aba)
        janela.resize(960,550);janela.show();app.processEvents();assert janela.width()<=960 and janela.height()<=570
        assert janela.grab().save(str(dest/f"{nome}-{tema}.png"));janela.hide()
print("Discos 1.4.2: proteção, teste de mídia falsa, cancelamento e capturas aprovados.")

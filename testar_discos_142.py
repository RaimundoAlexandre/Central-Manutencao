"""Regressões de saúde e autenticidade de discos, sem alterar partições."""
import ctypes as C
import os,sys
from pathlib import Path
from threading import Event
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from time import monotonic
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
with patch.object(saude,"executar") as ex:saude.autorizar();ex.assert_not_called()
# Modo completo permanece padrão; rápido é explícito e exige identidade física.
assert saude.tipo_teste.currentData() is False
d2["Path"]="usb-confirmado"
saude.modo="lista";saude.receber_job(inventario([d2]))
saude.tipo_teste.setCurrentIndex(1);assert saude.testar.isEnabled()
with patch.object(saude,"executar") as ex:
    saude.autorizar();ex.assert_not_called()
virtual=dict(saude.combo.currentData(),BusType="File Backed Virtual",VhdTeste={"ImagePath":"teste"})
saude.combo.addItem("VHD laboratório",virtual);saude.combo.setCurrentIndex(saude.combo.count()-1)
assert not saude.testar.isEnabled()
saude.tipo_teste.setCurrentIndex(0);assert saude.testar.isEnabled()
saude.modo="lista";saude.receber_job(inventario([d2]))
# Exercise the actual UI click and QThread signals, with no physical disk writes.
def aguardar(pred):
    limite=monotonic()+5
    while not pred() and monotonic()<limite:QTest.qWait(20)
    assert pred(),saude.etapa.text()
for modo in (0,1):
    saude.tipo_teste.setCurrentIndex(modo)
    assert saude.testar.isEnabled()
    def flash(p,rapido,cancel,progress,limpar_autorizado=False):
        assert rapido==bool(modo) and p["DriveLetter"]=="E"
        progress("Writing",4,8,(1,)*160)
        return dict(status="ok",mensagem="Resultado de homologação",estados=(2,2) if rapido else (),verificados=8192,cobertura=8192)
    with patch("tela_saude_discos.prevalidar_flash",return_value=("volume",900*2**20)) as pre,patch("tela_saude_discos.executar_flash",side_effect=flash) as motor:
        saude.testar.click()
        aguardar(lambda:saude.job is None and saude.autorizacao is not None)
        assert saude.testar.text()=="Iniciar teste" and not saude.parar.isHidden()
        assert not saude.combo.isEnabled() and not saude.tipo_teste.isEnabled()
        assert "backup" in saude.aviso.text() and "E:" in saude.aviso.text()
        motor.assert_not_called()
        saude.testar.click()
        aguardar(lambda:saude.job is None and "Resultado de homologação" in saude.etapa.text())
        pre.assert_called_once();motor.assert_called_once()
        assert not motor.call_args.kwargs["limpar_autorizado"]
        assert saude.autorizacao is None and saude.aviso.text()==saude.aviso_padrao
    saude.selecao()
# Inline cancellation: no engine, visible terminal state, retry permitted.
with patch("tela_saude_discos.prevalidar_flash",return_value=("volume",900*2**20,True)),patch("tela_saude_discos.executar_flash") as motor:
    saude.testar.click()
    aguardar(lambda:saude.job is None and saude.autorizacao is not None)
    assert "Resíduos identificados" in saude.aviso.text()
    saude.parar.click()
    assert "cancelado antes de iniciar" in saude.etapa.text()
    motor.assert_not_called();assert saude.testar.isEnabled() and saude.autorizacao is None
    # Changing mode invalidates a pending authorization; no write/cleanup.
    saude.testar.click()
    aguardar(lambda:saude.job is None and saude.autorizacao is not None)
    saude.tipo_teste.setCurrentIndex(0)
    assert saude.autorizacao is None
    saude.autorizar();motor.assert_not_called()
    # Closing also discards consent.
    saude.testar.click()
    aguardar(lambda:saude.job is None and saude.autorizacao is not None)
    saude.reject()
    assert saude.autorizacao is None
    saude.autorizar();motor.assert_not_called()
# Residue removal requires the second explicitly confirmed action.
with patch("tela_saude_discos.prevalidar_flash",return_value=("volume",900*2**20,True)),patch("tela_saude_discos.executar_flash",return_value=dict(status="ok",mensagem="Limpeza confirmada",estados=(),verificados=8192,cobertura=8192)) as motor:
    saude.testar.click()
    aguardar(lambda:saude.job is None and saude.autorizacao is not None)
    motor.assert_not_called();saude.testar.click()
    aguardar(lambda:saude.job is None and "Limpeza confirmada" in saude.etapa.text())
    assert motor.call_args.kwargs["limpar_autorizado"] is True
# Native progress strings are translated without changing phase or map values.
saude.atualizar_flash("Probe pass 2/2: reading",4,8,(1,)*160)
assert "Amostragem 2/2: verificando" in saude.etapa.text() and saude.barra.value()==500
# Active cancellation and actual consecutive clicks, no disk writes in this Qt test.
from threading import Event
entered=Event()
def cancel_motor(p,rapido,cancel,progress,limpar_autorizado=False):
    entered.set();progress("Writing",1,8,(1,)*160)
    assert cancel.wait(4)
    return dict(status="cancelled",mensagem="Cancelamento confirmado",estados=(),verificados=0,cobertura=0)
saude.tipo_teste.setCurrentIndex(0)
with patch("tela_saude_discos.prevalidar_flash",return_value=("volume",900*2**20)),patch("tela_saude_discos.executar_flash",side_effect=cancel_motor):
    saude.testar.click();aguardar(lambda:saude.job is None and saude.autorizacao is not None);saude.testar.click();aguardar(lambda:entered.is_set() and not saude.parar.isHidden())
    saude.parar.click();aguardar(lambda:saude.job is None and "Cancelamento confirmado" in saude.etapa.text())
    assert saude.testar.isEnabled()
# A failed preflight must not authorize the engine.
with patch("tela_saude_discos.prevalidar_flash",side_effect=ValueError("Mídia não vazia")),patch("tela_saude_discos.executar_flash") as motor:
    saude.testar.click();aguardar(lambda:saude.job is None and "Mídia não vazia" in saude.etapa.text())
    assert saude.autorizacao is None;motor.assert_not_called()
saude.tipo_teste.setCurrentIndex(0);saude.selecao()
dest=Path("capturas-discos-142");dest.mkdir(exist_ok=True)
for tema in ("escuro","claro"):
    aplicar_tema(app,tema)
    for nome,janela,aba in (("saude",saude,0),("capacidade",saude,1)):
        if aba is not None:saude.tabs.setCurrentIndex(aba)
        janela.resize(960,550);janela.show();app.processEvents();assert janela.width()<=960 and janela.height()<=570
        assert janela.grab().save(str(dest/f"{nome}-{tema}.png"))
        if aba==1:
            with patch("tela_saude_discos.prevalidar_flash",return_value=("volume",900*2**20,True)),patch("tela_saude_discos.executar_flash") as motor:
                saude.testar.click();aguardar(lambda:saude.job is None and saude.autorizacao is not None)
                app.processEvents()
                assert saude.aviso.isVisible() and saude.testar.isVisible() and saude.parar.isVisible()
                assert app.activeModalWidget() is None or app.activeModalWidget() is saude
                assert saude.grab().save(str(dest/f"confirmacao-integrada-{tema}.png"))
                saude.parar.click();motor.assert_not_called()
        janela.hide()
print("Discos 1.4.2: proteção, teste de mídia falsa, cancelamento e capturas aprovados.")

"""Regressões de armazenamento 1.4.2; operações reais só em VHD criado pela CI."""
import ctypes as C
import os,sys
from pathlib import Path
from threading import Event
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from central import Window
from tema import aplicar_tema
from tela_discos import TelaDiscos,disco_dados
from tela_saude_discos import TelaSaudeDiscos
from capacidade_disco import candidatos,inventario,testar_blocos,BLOCO,RESERVA
from disco_operacoes import proteger,criar_particao,executar,limites,editar_volume
from consultas_windows import mapa_discos
from particionamento import dividir,unir,receptor,acao_volume,limites_volume,limpar_disco,criar,redimensionavel,tamanho_divisao
from sistema import ps,read_json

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
assert not disco_dados(d0) and disco_dados(d1)
n,lib=tamanho_divisao(dict(Offset=121634816,Size=160939621888),64*2**20)
assert (121634816+n)%2**20==0 and 64*2**20<=lib<65*2**20
recusa(lambda:acao_volume(d0,d0["Partitions"][0],"formatar","NTFS",False))
recusa(lambda:limpar_disco(d0,virtual=False))
assert len(candidatos([d0,d1,d2]))==1,candidatos([d0,d1,d2])
d2["Partitions"][0]["VolumePath"]="D:\\";assert not candidatos([d2]);d2=disco(2,"USB")
p=d1["Partitions"][0]
assert "Volume alterado" in proteger(p,False) and "Disco contém partição crítica" in proteger(p,False)
recusa(lambda:executar(d0["Partitions"][0],"formatar",somente_virtual=False))
with patch("disco_operacoes.ps") as runner:
    executar(p,"excluir",somente_virtual=False)
    assert "Remove-Partition -InputObject" in runner.call_args.args[0]
    recusa(lambda:executar(dict(p,VolumePath=None),"formatar",somente_virtual=False))
app=QApplication([]);app.setStyle("Fusion");w=Window(False)
dlg=TelaDiscos(w);dlg.first=False;dlg.render([d0,d1,d2]);dlg.selecionar(d0,d0["Partitions"][0]);assert dlg.botoes["redimensionar"].isEnabled() and not dlg.botoes["formatar"].isEnabled() and not dlg.botoes["excluir"].isEnabled() and not dlg.disco_btn.isEnabled()
dlg.detalhes();assert dlg.tabs.currentIndex()==1;dlg.tabs.setCurrentIndex(0)
dlg.selecionar(d1,p);assert dlg.botoes["formatar"].isEnabled()
with patch("tela_discos.QInputDialog.getItem",return_value=("NTFS",True)),patch("tela_discos.confirmar",return_value=False) as c,patch.object(dlg,"iniciar") as i:
    dlg.alterar("formatar");c.assert_called_once();i.assert_not_called();assert "D:" in c.call_args.args[1]
dlg.selecionar(d2,None);assert dlg.botoes["criar"].isEnabled() and not dlg.botoes["excluir"].isEnabled()
saude=TelaSaudeDiscos(w);saude.first=False;saude.carregado=True
saude.receber(0,[("SSD NVMe",{"Saúde informada pelo Windows":"Saudável","Temperatura":"53 °C","Desgaste informado":"0%","Capacidade":"476,9 GiB","Tipo":"SSD NVMe"}),("Kingston",{"Saúde informada pelo Windows":"Saudável","Temperatura":"Não informado","Capacidade":"931 GiB"})])
saude.modo="lista";saude.receber_job(inventario([d2]));assert saude.tabs.count()==2
with patch("tela_saude_discos.confirmar",return_value=False),patch.object(saude,"executar") as ex:saude.autorizar(saude.combo.currentData());ex.assert_not_called()
dest=Path("capturas-discos-142");dest.mkdir(exist_ok=True)
for tema in ("escuro","claro"):
    aplicar_tema(app,tema)
    for nome,janela,aba in (("gerenciador",dlg,None),("saude",saude,0),("capacidade",saude,1)):
        if aba is not None:saude.tabs.setCurrentIndex(aba)
        janela.resize(960,550);janela.show();app.processEvents();assert janela.width()<=960 and janela.height()<=570
        assert janela.grab().save(str(dest/f"{nome}-{tema}.png"));janela.hide()
print("Discos 1.4.2: seleção, proteção, teste de mídia falsa, cancelamento e capturas aprovados.")
if os.name=="nt" and os.getenv("WINOPTIMUS_TEST_VHD_142")=="1":
    # Apenas o VHD criado nesta execução, identificado pelo caminho e tipo de barramento.
    import tempfile,subprocess
    from disco_operacoes import literal
    with tempfile.TemporaryDirectory(prefix="wo-vhd-") as tmp:
        vhd=Path(tmp)/"descartavel.vhd";script=Path(tmp)/"criar.txt"
        script.write_text(f'create vdisk file="{vhd}" maximum=256 type=expandable\nselect vdisk file="{vhd}"\nattach vdisk\n',encoding="ascii")
        subprocess.run(["diskpart.exe","/s",str(script)],check=True,capture_output=True,timeout=90)
        try:
            # Não usa número de disco fornecido pelo ambiente nem inicializa o host.
            alvo=literal(str(vhd))
            r=read_json(f"$d=Get-DiskImage -ImagePath {alvo} | Get-Disk; if(@($d).Count -ne 1 -or $d.BusType.ToString() -ne 'File Backed Virtual' -or $d.IsBoot -ne $false -or $d.IsSystem -ne $false -or $d.PartitionStyle -ne 'RAW'){{throw 'VHD não confirmado'}}; Initialize-Disk -InputObject $d -PartitionStyle GPT; ConvertTo-Json -InputObject @((Get-DiskImage -ImagePath {alvo} | Get-Disk).Number) -Compress")
            assert len(r)==1
            def consultar():
                ds=[d for d in mapa_discos() if d["Number"]==r[0] and d["BusType"]=="File Backed Virtual"]
                assert len(ds)==1;return ds[0]
            d=consultar();criar_particao(d,128*2**20,False)
            def volume():
                ps=[p for p in consultar()["Partitions"] if p.get("DriveLetter") and p.get("FileSystem")=="NTFS"]
                assert len(ps)==1;return ps[0]
            p=volume();editar_volume(p,"nome","WinOptimusTeste");p=volume();assert p["FileSystemLabel"]=="WinOptimusTeste"
            letra=read_json("ConvertTo-Json -InputObject @([char[]](90..68) | Where-Object {-not (Get-PSDrive -Name ([string]$_) -ErrorAction SilentlyContinue)} | Select-Object -First 1 | ForEach-Object {[string]$_}) -Compress")[0]
            editar_volume(p,"letra",letra);p=volume();assert p["DriveLetter"]==letra
            dados=testar_blocos(p["VolumePath"],RESERVA+2*BLOCO,Event(),lambda *_:None);assert dados["verificados"]==2 and dados["erro"] is None
            lim=limites(p,False);n=160*2**20;assert lim["SizeMin"]<=n<=lim["SizeMax"];executar(p,"redimensionar",n,False)
            p=volume();assert p["Size"]==n;executar(p,"formatar",somente_virtual=False)
            executar(volume(),"excluir",somente_virtual=False);assert not any(p.get("DriveLetter") for p in consultar()["Partitions"])
            d=consultar();criar(d,192*2**20);p=volume()
            amostra=Path(p["DriveLetter"]+":/winoptimus-teste.txt");amostra.write_text("preservar dados")
            dividir(consultar(),p,64*2**20)
            d=consultar();volumes=sorted([p for p in d["Partitions"] if p.get("DriveLetter")],key=lambda p:p["Offset"])
            assert len(volumes)==2 and volumes[0]["Size"]==128*2**20 and volumes[1]["Size"]==64*2**20
            assert amostra.read_text()=="preservar dados" and receptor(d,volumes[1])==volumes[0]
            unir(d,volumes[1],volumes[0]);assert volume()["Size"]==192*2**20 and amostra.read_text()=="preservar dados"
            d=consultar();acao_volume(d,volume(),"formatar","NTFS");assert not amostra.exists()
            limpar_disco(consultar());d=consultar();assert d["PartitionStyle"]=="RAW" and not d["Partitions"]
            criar(d,128*2**20);assert volume()["Size"]==128*2**20
            limpar_disco(consultar(),True);assert volume()["Size"]>128*2**20
            print("VHD: dividir, preservar arquivo, reincorporar, formatar, limpar e recriar confirmados.")
            # Windows real: apenas leitura de limites, nunca mutação do disco de boot da CI.
            for real in mapa_discos():
                for parte in real["Partitions"]:
                    if parte.get("IsBoot") and redimensionavel(real,parte):
                        l=limites_volume(real,parte,False);assert l["SizeMin"]>0 and l["SizeMax"]>=parte["Size"]
            print("Consulta dos limites do Windows concluída (somente leitura).")
        finally:ps(f"Dismount-DiskImage -ImagePath {literal(str(vhd))}",60)

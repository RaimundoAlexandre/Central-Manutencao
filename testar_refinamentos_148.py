"""Verificações dirigidas no Windows, sem gravar em mídia física nem acessar M-Lab."""
import os
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from PySide6.QtWidgets import QApplication
from central import Window
from tema import aplicar_tema
import limpeza
import rede_motor as rede
from capacidade_disco import inventario
from tela_saude_discos import TelaSaudeDiscos

assert os.name=="nt","Validação exclusiva no Windows."
# Progresso do DISM não repete AnalyzeComponentStore.
import sistema
with patch.object(sistema,"run",return_value="Component Store Cleanup Recommended : Yes") as run,patch.object(sistema,"run_progress",return_value="ok") as rp:
    assert sistema.limpar_componentes(lambda *_:None)[0]=="Executado"
    run.assert_called_once();rp.assert_called_once()
    assert run.call_args.args[0][-2]=="/AnalyzeComponentStore"
    assert rp.call_args.args[0][-1]=="/StartComponentCleanup"
with patch.object(limpeza,"analisar_completa",return_value=([],0,[])),patch.object(limpeza.shutil,"disk_usage",side_effect=[SimpleNamespace(free=2**30),SimpleNamespace(free=2**30+2**20)]),patch.object(sistema,"limpar_componentes",return_value=("Executado","ok")) as dism:
    eventos=[]
    est,txt=limpeza.limpar_categorias([],["componentes"],lambda *a:eventos.append(a))
    assert est=="Concluído" and "+1.00 MiB" in txt and all(e[1]==0 for e in eventos);dism.assert_called_once()
# DNS: only suggest if the IP probe worked and DNS failed.
dados=dict(ativas=1,gateways=1,gateway="192.168.1.1",dns_configurado=True,dns=False,
           externo=rede.sondas([10,13,None,12]),local=rede.sondas([1,1,2,1]))
assert rede.recomenda_dns(dados) and dados["externo"]["perda"]==25
assert not rede.recomenda_dns(dict(dados,dns=True))
assert not rede.recomenda_dns(dict(dados,externo=rede.sondas([None]*4)))
with patch.object(rede,"diagnosticar",side_effect=[dados,dict(dados,dns=True)]),patch.object(sistema,"ps") as ps:
    antes,depois,alterou=rede.otimizar_dns()
    assert alterou and not antes["dns"] and depois["dns"];ps.assert_called_once_with("Clear-DnsClientCache",timeout=15)
server="mlab1-gru01.mlab-oti.measurement-lab.org"
row={"machine":server,"location":{"city":"São Paulo","country":"BR"},"urls":{f"wss:///ndt/v7/{m}":f"wss://ndt-{server}/ndt/v7/{m}?access_token=fake" for m in ("download","upload")}}
assert rede.servidor_seguro(row)["cidade"]=="São Paulo"
assert rede.servidor_seguro(dict(row,urls={"wss:///ndt/v7/download":"ws://evil.test/"})) is None
assert rede.medida('{"AppInfo":{"NumBytes":75000000,"ElapsedTime":1000000},"TCPInfo":{"MinRTT":12000}}')==(600.,1000000,12.)
# Conexões de protocolo simuladas: sem tráfego externo, inclusive upload pelo receptor.
import asyncio,itertools
from threading import Event
from websockets.exceptions import ConnectionClosedOK
class SocketNDT:
    subprotocol=rede.PROTOCOLO
    def __init__(self,msgs):self.msgs=iter(msgs);self.closed=False;self.enviados=0
    async def __aenter__(self):return self
    async def __aexit__(self,*_):pass
    async def recv(self):
        try:return next(self.msgs)
        except StopIteration:self.closed=True;raise ConnectionClosedOK(None,None)
    async def send(self,data):
        if self.closed:raise ConnectionClosedOK(None,None)
        self.enviados+=len(data)
    async def close(self):self.closed=True
dl=SocketNDT([b"x"*1024]*5+['{"TCPInfo":{"MinRTT":12000}}'])
with patch("websockets.asyncio.client.connect",return_value=dl),patch.object(rede,"time",SimpleNamespace(monotonic=lambda c=itertools.count():next(c)*.7)):
    velocidade,ping,origem=asyncio.run(rede._teste("wss://fixture.invalid","download",lambda *_:None,Event()))
    assert velocidade>0 and ping==12. and dl.enviados==0 and origem is None
class SocketUpload(SocketNDT):
    async def recv(self):
        while not self.enviados:await asyncio.sleep(0)
        return await super().recv()
ul=SocketUpload(['{"AppInfo":{"NumBytes":50000000,"ElapsedTime":1000000}}','{"AppInfo":{"NumBytes":675000000,"ElapsedTime":9000000}}'])
with patch("websockets.asyncio.client.connect",return_value=ul),patch.object(rede,"time",SimpleNamespace(monotonic=lambda c=itertools.count():next(c)*.3)):
    velocidade,ping,origem=asyncio.run(rede._teste("wss://fixture.invalid","upload",lambda *_:None,Event()))
    assert abs(velocidade-600.)<.001 and ul.enviados>0 and origem=='app',(velocidade,ul.enviados)
# UI real: no external call on launch, no sample until explicitly started.
app=QApplication([]);w=Window(False);w.resize(1280,720)
with patch("painel_rede.servidores") as locate,patch("painel_rede.diagnosticar") as diag:
    w.go("rede");w.show();app.processEvents();locate.assert_not_called();diag.assert_not_called()
p=w.painel_rede
assert w.rede_tabs.count()==2
assert w.rede_area.horizontalScrollBar().maximum()==0
p.receber_diag(dados);assert p.btn_opt.isEnabled()
p.receber_amostra("download",592.,12.);p.receber_teste(dict(machine=server,download=592.,upload=290.,ping=12.))
assert "592.0" in p.medidas["download"].text()
with patch.object(w,"confirm",return_value=False),patch.object(p,"executar") as execu:p.escolher();execu.assert_not_called()
prot=dict(Number=0,Name="SSD",BusType="NVMe",IsBoot=True,Partitions=[dict(DriveLetter="C")])
rows=inventario([prot]);assert rows[0][1] is None and "protegido" in rows[0][2]
s=TelaSaudeDiscos(w);s.first=False;s.carregado=True;s.modo="lista";s.receber_job(rows);s.tabs.setCurrentIndex(1);s.estado()
assert not s.testar.isEnabled() and not s.barra.isTextVisible()
out=Path("capturas-refinamentos-148");out.mkdir(exist_ok=True)
for tema in ("escuro","claro"):
    aplicar_tema(app,tema);app.processEvents();assert w.grab().save(str(out/f"rede-{tema}.png"))
    s.show();app.processEvents();assert s.grab().save(str(out/f"capacidade-{tema}.png"));s.hide()
w.close();print("Refinamentos 1.4.8: regressões dirigidas aprovadas.")

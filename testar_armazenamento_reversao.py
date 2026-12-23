"""Regressões de armazenamento, utilitários e reversão; sem alterações no Windows."""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","windows" if os.name=="nt" else "offscreen")
if os.name!="nt":
    sys.modules.setdefault("winreg",SimpleNamespace(HKEY_LOCAL_MACHINE=1,HKEY_CURRENT_USER=2,KEY_WOW64_64KEY=256,REG_DWORD=4,REG_BINARY=3,REG_SZ=1,REG_EXPAND_SZ=2))
from PySide6.QtWidgets import QApplication,QDialog
from central import Window
from tema import aplicar_tema
from armazenamento import TelaArmazenamento,TelaResultadoArmazenamento,TelaSaudeDiscos
from integradas import TelaIntegrada
from utilitarios import TelaQR,analisar_pasta
from buscar_arquivos import TelaBusca
from arquivos_bloqueados import TelaBloqueios
from disco_operacoes import proteger
import reversao as rev
import otimizacoes as ot
import politicas as pol
import privacidade_windows as priv
import inicializacao as ini

def recusa(fn):
    try:fn()
    except (ValueError,RuntimeError):pass
    else:raise AssertionError("Operação deveria ser recusada.")

sid="S-1-5-21-1";ctx=(sid,26100,True)
# Testa os motores reais em memória: originais ausentes, conflitos e diário alterado.
with TemporaryDirectory() as tmp:
    path=Path(tmp)/"diario.json";valores={k:None for k in ot.AJUSTES};valores["tarefas"]=0
    ot.salvar(path,{"tarefas":{"original":None,"aplicado":0}})
    with patch.object(ot,"contexto",return_value=ctx),patch.object(ot,"caminho",return_value=path),patch.object(ot,"ler",side_effect=valores.get),patch.object(ot,"gravar",side_effect=lambda k,v:valores.update({k:v})) as gravar:
        r=rev.ajustes()[0];assert not r.bloqueio;gravar.assert_not_called()
        valores["tarefas"]=1
        recusa(lambda:rev.restaurar(r));gravar.assert_not_called()
        valores["tarefas"]=0
        assert rev.restaurar(r)[0]=="Concluído" and valores["tarefas"] is None and not ot.diario(path)
        recusa(lambda:rev.restaurar(r))
prev={"auto":{"original":None,"aplicado":1}};valores={"auto":1}
with patch.object(pol,"verificar_pc"),patch.object(pol,"diario",return_value=prev),patch.object(pol,"ler",side_effect=valores.get),patch.object(pol,"escrever",side_effect=lambda k,v:valores.update({k:v})) as gravar,patch.object(pol,"salvar") as salvar:
    r=rev.politicas()[0];assert not r.bloqueio
    with patch.object(pol,"diario",return_value={}):recusa(lambda:rev.restaurar(r))
    gravar.assert_not_called();rev.restaurar(r);assert valores["auto"] is None;salvar.assert_called_once_with({})
with patch.object(priv,"contexto",return_value=(sid,False,26100)),patch.object(priv,"anterior",side_effect=lambda k,c:{"original":None,"aplicado":1} if k=="office" else None),patch.object(priv,"ler",return_value=1),patch.object(priv,"gravar") as gravar:
    r=rev.privacidade()[0];assert r.chave=="office"
    with patch.object(priv,"contexto",return_value=("S-1-5-21-2",False,26100)):
        recusa(lambda:rev.restaurar(r))
    gravar.assert_not_called()
with patch.object(ini,"conta",return_value=sid),patch.object(ini,"valores",side_effect=[{"EXEMPLO":("outro",1)},{"exemplo":("original",1),"Steam":("original",1)}]),patch.object(ini,"aprovacoes",return_value={}),patch.object(ini,"escopos_maquina",return_value=[]):
    rows=rev.inicio();assert rows[0].bloqueio and not rows[1].bloqueio
    with patch.object(ini,"mover") as mover:rev.restaurar(rows[1]);mover.assert_called_once_with("Steam",("original",1),True,sid_esperado=sid)
    with patch.object(ini,"conta",return_value="S-1-5-21-2"):recusa(lambda:ini.mover("Steam",("original",1),True,sid_esperado=sid))
with patch.object(rev,"ajustes",side_effect=RuntimeError("Indisponível")),patch.object(rev,"politicas",return_value=[]),patch.object(rev,"privacidade",return_value=[]),patch.object(rev,"inicio",return_value=[]):
    r=rev.consultar();assert isinstance(r["ajustes"],Exception) and r["inicio"]==[]

app=QApplication([]);app.setStyle("Fusion");w=Window(False);w.resize(1280,720);w.show()
dest=Path(os.environ.get("WINOPTIMUS_CAPTURAS_ARMAZENAMENTO","capturas-armazenamento"));dest.mkdir(parents=True,exist_ok=True)

# Página central não executa nem consulta automaticamente ao navegar.
p=w.painel_reversao
with patch.object(w,"worker") as worker:
    w.go("reversao");worker.assert_not_called();p.refresh.click();worker.assert_called_once()
ex=rev.Registro("ajustes","tarefas","Ocultar Visão de Tarefas","Valor original: Não configurado",(sid,{"original":None,"aplicado":0}))
p.receber({"ajustes":[ex],"politicas":[rev.Registro("politicas","grupo","Restaurar políticas registradas","Horário ativo: Não configurado",{}, "Política alterada externamente.")],"privacidade":[],"inicio":RuntimeError("Conta indisponível")})
assert [x.text() for x in p.resumos]==["1","2"]
with patch.object(w,"dispatch") as dispatch,patch("reversao.confirmar",return_value=False) as confirmar:
    p.revisar(ex);confirmar.assert_called_once();dispatch.assert_not_called()
    w.busy=True;p.revisar(ex);assert confirmar.call_count==1;w.busy=False
with patch.object(w,"dispatch") as dispatch,patch("reversao.confirmar",return_value=True):
    p.revisar(ex);assert dispatch.call_args.args[:2]==("Reversão","reversao")

a=TelaArmazenamento(w);a.first=False
volumes=[("C:/","Windows","SSD • NTFS",512*2**30,250*2**30),("D:/","Dados","HDD • NTFS",2*2**40,2**40)]
a.receber(volumes);assert not a.iniciar.isEnabled()
next(b for b in a.group.buttons() if b.property("path")=="D:/").click()
assert a.selecao()[0]=="D:/" and a.iniciar.isEnabled()
a.receber(volumes);assert not a.iniciar.isEnabled() and len(a.group.buttons())==3
with TemporaryDirectory() as tmp:
    raiz=Path(tmp);(raiz/"vazia").mkdir();(raiz/"a.txt").write_text("abc");(raiz/"b.txt").write_text("abc")
    dados=analisar_pasta(raiz,1,True,Event(),estruturado=True)
    assert dados["total_grandes"]==2 and dados["total_vazias"]==1 and dados["total_repetidos"]==1 and dados["economia"]==3
    assert (raiz/"a.txt").exists()
    resultado=TelaResultadoArmazenamento(w,dados)

base=dict(PartitionNumber=1,DriveLetter="C",Type="Basic",Size=900*2**20,Offset=100*2**20,IsBoot=True,IsSystem=False)
fisico=dict(base,DiskNumber=0,BusType="NVMe")
virtual=dict(base,DiskNumber=1,DriveLetter="E",IsBoot=False,BusType="File Backed Virtual",Guid="{12345678-1234-1234-1234-123456789abc}",UniqueId="part",DiskUniqueId="disco")
recusa(lambda:proteger(fisico));recusa(lambda:proteger(dict(virtual,Size=0)))
assert "File Backed Virtual" in proteger(virtual)
mapa=[dict(Number=i,Name=n,Size=1000*2**20,Partitions=[part]) for i,n,part in ((0,"SSD físico",fisico),(1,"VHD de teste",virtual))]
d=TelaIntegrada(w,"Gerenciar discos");d.first=False;d.modo="discos_completo";d.concluido(([fisico,virtual],mapa))
d.table.selectRow(0);assert not any(b.isEnabled() for b in d.acoes)
d.disco_filtro.setCurrentIndex(2);assert d.table.isRowHidden(0) and not d.table.isRowHidden(1)
d.table.selectRow(1);assert d.particao_selecionada()==virtual
with patch("integradas.confirmar",return_value=False) as confirmar,patch.object(d,"executar") as executar:
    d.particao("formatar");confirmar.assert_called_once();executar.assert_not_called()
    assert "E:" in confirmar.call_args.args[1] and "C:" not in confirmar.call_args.args[1]
d.disco_filtro.setCurrentIndex(0)
q=TelaQR(w);assert not q.salvar.isEnabled();q.entrada.setPlainText("WinOptimus");q.atualizar()
assert q.salvar.isEnabled() and q.imagem.width()==512
q.tamanho.setCurrentIndex(0);assert not q.salvar.isEnabled() and q.imagem is None
q.tamanho.setCurrentIndex(2);q.atualizar()
b=TelaBusca(w);b.first=False;b.scope.blockSignals(True);b.scope.addItem("C:/","C:/");b.scope.blockSignals(False);b.ready=True
b.kind="search";b.pending=False;b.resultado((([("teste.pdf",str(Path.home()/"teste.pdf"),1024,1700000000)],False,1,0,1700000000),1,1))
bloq=TelaBloqueios(w);bloq.path.setText("C:/Exemplo/teste.txt");bloq.resultado(([("Explorador",1234,"")],0))
saude=TelaSaudeDiscos(w);saude.first=False
saude.receber(0,[("SSD NVMe",{"Saúde informada pelo Windows":"Saudável","Temperatura":"43 °C","Capacidade":"512 GiB","Desgaste informado":"Não informado"}),("HDD",{"Saúde informada pelo Windows":"Atenção","Temperatura":"36 °C","Capacidade":"2 TiB"})])
with patch("ferramentas.localizar",return_value=Path("smartctl.exe")),patch("ferramentas.obter",return_value=None) as obter,patch.object(saude,"executar") as executar:
    saude.consultar_smart();obter.assert_called_once();executar.assert_not_called()
for tema in ("escuro","claro"):
    aplicar_tema(app,tema);w.resize(1280,720) if tema=="escuro" else w.resize(850,600);app.processEvents()
    assert w.stack.currentWidget().horizontalScrollBar().maximum()==0
    assert w.grab().save(str(dest/("reversao-"+tema+".png")))
    for name,dlg in (("unidades",a),("analise",resultado),("particoes",d),("qr",q),("busca",b),("bloqueios",bloq),("saude",saude)):
        dlg.resize(960 if tema=="escuro" else 850,560 if tema=="escuro" else 545)
        dlg.show();app.processEvents();assert dlg.grab().save(str(dest/(name+"-"+tema+".png")));dlg.hide()
d.modo="discos_completo";d.concluido(RuntimeError("unidade desconectada"))
assert not d.dados and d.table.rowCount()==0 and not any(x.isEnabled() for x in d.acoes)
a.receber(RuntimeError("consulta indisponível"));assert not a.iniciar.isEnabled() and len(a.group.buttons())==1
# Capturas das ferramentas opcionais sem baixar ou iniciar executáveis.
import midia,privacidade,ferramentas
def capturar_opcional(dlg):
    dlg.show();app.processEvents()
    nome={"Baixar vídeos e áudios":"midia","Navegação com Tor Browser":"tor"}.get(dlg.windowTitle(),"ferramenta-opcional")
    assert dlg.grab().save(str(dest/(nome+"-escuro.png")))
    dlg.hide();return QDialog.Rejected
aplicar_tema(app,"escuro")
with TemporaryDirectory() as tmp,patch.object(QDialog,"exec",new=capturar_opcional),patch.object(ferramentas,"localizar",return_value=None),patch.object(privacidade,"DATA",Path(tmp)):
    midia.midia(w);privacidade.abrir_tor(w);ferramentas.obter(w,"chip",True)
print("Armazenamento, reversão e utilitários: regressões e capturas Qt aprovadas.")

"""Regressões direcionadas: diário, conflitos, escolhas pendentes e widgets reais."""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","windows" if os.name=="nt" else "offscreen")
import otimizacoes as m

# O motor nunca toca no Registro real durante estes testes.
sid="S-1-5-21-1";ctx=(sid,26100,True)
valores={k:None for k in m.AJUSTES}
def gravar(k,v):valores[k]=v
with TemporaryDirectory() as tmp,patch.object(m,"contexto",return_value=ctx),patch.object(m,"caminho",return_value=Path(tmp)/"diario.json"),patch.object(m,"ler",side_effect=valores.get),patch.object(m,"gravar",side_effect=gravar) as escrita:
    path=m.caminho(sid)
    assert m.consultar()[0]==sid and not path.exists()
    escrita.assert_not_called()
    _,ok,erros=m.aplicar(sid,{"tarefas":(None,0,False)})
    assert ok==["tarefas"] and not erros and valores["tarefas"]==0
    assert m.diario(path)=={"tarefas":{"original":None,"aplicado":0}}
    _,ok,erros=m.aplicar(sid,{"tarefas":(0,1,False)})
    assert ok==["tarefas"] and m.diario(path)["tarefas"]["original"] is None
    _,ok,erros=m.aplicar(sid,{"tarefas":(1,None,True)})
    assert ok==["tarefas"] and not erros and valores["tarefas"] is None and not m.diario(path)
    valores["alinhamento"]=1
    _,ok,erros=m.aplicar(sid,{"alinhamento":(None,0,False)})
    assert not ok and erros and valores["alinhamento"]==1
    valores["pesquisa"]=0
    assert m.consultar()[1]["pesquisa"][2]
    _,ok,erros=m.aplicar(sid,{"pesquisa":(0,1,False)})
    assert not ok and erros and valores["pesquisa"]==0
    with patch.object(m,"contexto",return_value=(sid,22000,False)):
        assert m.consultar()[1]["relogio"][2] and m.consultar()[1]["pesquisa"][2]
    with patch.object(m,"contexto",return_value=("S-1-5-21-2",26100,True)):
        try:m.aplicar(sid,{})
        except RuntimeError:pass
        else:raise AssertionError("Conta alterada")
    with patch.object(m,"gravar",side_effect=OSError("Falha")):
        _,ok,erros=m.aplicar(sid,{"tarefas":(None,0,False)})
        assert not ok and erros and not m.diario(path)
    m.aplicar(sid,{"tarefas":(None,0,False)})
    valores["tarefas"]=1
    assert m.consultar()[1]["tarefas"][2]
    path.write_text('{"desconhecido":{}}',encoding="utf-8")
    try:m.consultar()
    except ValueError:pass
    else:raise AssertionError("Diário inválido aceito")

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from central import Window
from tema import aplicar_tema
app=QApplication([]);app.setStyle("Fusion")
w=Window(False);w.resize(1280,720);w.show();w.go("otimizacao")
p=w.painel_otimizacoes
dest=Path(os.environ.get("WINOPTIMUS_CAPTURAS_OTIMIZACOES","capturas-otimizacoes"));dest.mkdir(parents=True,exist_ok=True)
dados={"tarefas":(1,None,None),"relogio":(None,None,None),"alinhamento":(0,{"original":1,"aplicado":0},None),"pesquisa":(None,None,None)}
with patch.object(w,"worker") as worker:
    assert not p.apply.isEnabled()
    p.receber((sid,dados));assert not p.pendentes()
    p.marcar();assert set(p.pendentes())=={"pesquisa"};worker.assert_not_called()
    p.busca.setText("relógio");assert set(p.pendentes())=={"pesquisa"}
    with patch("painel_otimizacoes.confirmar",return_value=False):
        p.aplicar();worker.assert_not_called()
    p.busca.clear();p.repor();assert not p.pendentes()
    p.rows["relogio"][1].click();assert p.pendentes()["relogio"]==(None,1,False)
    p.repor()
    with patch("painel_otimizacoes.confirmar",return_value=True):
        p.restaurar("alinhamento");worker.assert_called_once()
    p.receber(((sid,dados),["alinhamento"],[]))
for tema in ("escuro","claro"):
    aplicar_tema(app,tema)
    for tamanho in ((1280,720),(850,600)):
        w.resize(*tamanho);app.processEvents()
        from PySide6.QtWidgets import QScrollArea
        areas=[a for a in w.stack.currentWidget().findChildren(QScrollArea,"conteudoModerno") if a.isVisible()]
        assert len(areas)==1 and areas[0].horizontalScrollBar().maximum()==0
        assert w.grab().save(str(dest/f"ajustes-{tema}-{tamanho[0]}.png"))

# O inventário simulado não consulta nem executa comandos reais.
if os.name!="nt":sys.modules.setdefault("winreg",SimpleNamespace(REG_BINARY=3))
from inicializacao import TelaInicializacao
dlg=TelaInicializacao(w);dlg.first=False
dlg.receber(({"Steam":("teste",1),"Discord":("teste2",1)},{"Spotify":("teste3",1)},[{"Name":"OneDrive"}],{"discord":False}))
assert not dlg.apply.isEnabled() and [dlg.resumos[k].text() for k in (True,False,None)]==["1","2","1"]
assert [r[1] for r in dlg.rows if r[4] and r[4].isChecked()]==["Steam"]
dlg.rows[1][4].click()
assert dlg.apply.isEnabled() and not dlg.refresh.isEnabled()
dlg.descartar();assert not dlg.apply.isEnabled()
dlg.show()
for tema in ("escuro","claro"):
    aplicar_tema(app,tema);app.processEvents()
    assert dlg.grab().save(str(dest/f"inicializacao-{tema}.png"))
dlg.reject();w.close()
print("Ajustes, reversão, conflitos, conta, seleção e capturas Qt verificadas.")

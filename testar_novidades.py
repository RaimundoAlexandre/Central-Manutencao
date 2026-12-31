"""Verificações pontuais para a 1.3.6; sem executar WinSAT nem alterar o registro."""
import os, tempfile, time
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer, Qt
from central import ACTIONS, STYLE, Window
from desempenho import interpretar, TelaDesempenho
from hardware import formatar, adaptadores_dxgi
import desempenho

assert ACTIONS["Avaliar desempenho do computador"] == "winsat"
assert "Otimizar memória RAM" not in ACTIONS and ACTIONS["Memória RAM"] == "mdsched.exe"
with tempfile.TemporaryDirectory() as tmp:
    xml=Path(tmp)/"Formal.Assessment (Recent).WinSAT.xml"
    xml.write_text("<WinSAT><IsFormal/><WinSPR><SystemScore>8.1</SystemScore><CpuScore>9</CpuScore><MemoryScore>8.5</MemoryScore><DiskScore>8.1</DiskScore><GamingScore>9.9</GamingScore></WinSPR><Metrics><MemoryMetrics><Bandwidth units='MB/s'>21000</Bandwidth></MemoryMetrics></Metrics></WinSAT>")
    result=interpretar(xml)
    assert result["scores"]["SystemScore"]==8.1 and "GamingScore" not in result["scores"]
    assert "MB/s" in result["metrics"]["MemoryScore"] and "GraphicsScore" not in result["scores"]
    xml.write_text("<WinSAT><WinSPR><SystemScore>9.9</SystemScore></WinSPR></WinSAT>")
    try: interpretar(xml)
    except ValueError: pass
    else: raise AssertionError("Avaliação incompleta aceita")
    app=QApplication([]); app.setStyleSheet(STYLE); w=Window(False)
    with patch.object(desempenho,"historico",return_value=[result]):
        dialog=TelaDesempenho(w)
        assert "8,1" in dialog.score.text()
        assert "Não disponível" in dialog.cards["GraphicsScore"][0].text()
        dialog.close()
    with patch.object(w, "dispatch") as dispatch:
        def fechar():
            app.activeModalWidget().reject()
        QTimer.singleShot(0, fechar)
        w.start("Corrigir referências do registro")
        dispatch.assert_not_called()
        QTimer.singleShot(0, lambda: app.activeModalWidget().accept())
        w.start("Corrigir referências do registro")
        dispatch.assert_called_once()
    w.close()
# Exemplo de pontuações CIM com precisão decimal.
cim = {"WinSATAssessmentState":1, "WinSPRLevel":8.15, "CPUScore":9.2,
       "MemoryScore":9.2, "GraphicsScore":9.9, "DiskScore":8.15, "D3DScore":9.9}
with patch.object(desempenho, "read_json", return_value=cim), patch.object(desempenho, "arquivos", return_value={}):
    cached = desempenho.consultar()
    assert cached["scores"] == {"SystemScore":8.15, "CpuScore":9.2, "MemoryScore":9.2, "GraphicsScore":9.9, "DiskScore":8.15}
    assert cached["consulta"] and not cached["metrics"]
    with patch.object(desempenho, "run", return_value=""), patch.object(desempenho, "historico", return_value=[]):
        # Sem XML novo: não perde os dados nem inventa histórico.
        fallback=desempenho.avaliar()
        assert fallback["consulta"] and fallback["scores"]==cached["scores"]
    dialog=TelaDesempenho(w)
    dialog.concluir_consulta(cached)
    assert dialog.score.text()=="8,15 / 9,9"
    assert dialog.cards["CpuScore"][0].text()=="9,2 / 9,9"
    dialog.close()
with patch.object(desempenho, "read_json", return_value={**cim,"WinSATAssessmentState":2}):
    try: desempenho.consultar_cim()
    except ValueError: pass
    else: raise AssertionError("Avaliação de hardware incompatível aceita")
assert formatar(8*2**30,"GiB")=="8.00 GiB"
assert formatar(34,"tipo")=="DDR5"
assert formatar(None,"MHz")=="Não disponível"
# Valida a ABI do DXGI no Windows; adaptadores podem não existir na VM.
assert isinstance(adaptadores_dxgi(),list)
print("Novidades da 1.3.6 verificadas.")

# Políticas: nenhum teste altera o registro real.
import politicas, limpeza
assert ACTIONS["Políticas de grupo"]=="politicas"
assert ACTIONS["Limpeza completa"]=="limpeza_completa"
with tempfile.TemporaryDirectory() as tmp, patch.object(politicas,"DATA",Path(tmp)), patch.object(politicas,"verificar_pc"):
    values={key:None for key in politicas.CAMPOS}
    def fake_write(key,value): values[key]=value
    with patch.object(politicas,"ler",side_effect=values.__getitem__), patch.object(politicas,"escrever",side_effect=fake_write):
        politicas.transacao({"auto":1})
        assert values["auto"]==1 and politicas.diario()["auto"]["original"] is None
        politicas.transacao({"auto":0})
        assert values["auto"]==0
        politicas.transacao(restaurar=True,changes={})
        assert values["auto"] is None and not politicas.diario()
        try: politicas.transacao({"band":101})
        except ValueError: pass
        else: raise AssertionError("Limite inválido aceito")
with tempfile.TemporaryDirectory() as tmp, patch.object(limpeza,"perfil",return_value=Path(tmp)):
    cache=Path(tmp)/"Packages/Microsoft.WindowsStore_8wekyb3d8bbwe/LocalCache"
    cache.mkdir(parents=True)
    localstate=cache.parent/"LocalState";localstate.mkdir()
    sample=cache/"sample.bin";sample.write_bytes(b"cache")
    personal=localstate/"settings.dat";personal.write_bytes(b"preservar")
    with patch.object(limpeza,"remover_windows",side_effect=lambda item: item.caminho.unlink() is None):
        state,message=limpeza.cache_store()
        assert state=="Concluído" and not sample.exists() and personal.exists()

# Etapa 1: políticas simuladas e lista de segurança, sem alterar o sistema.
import apps_nativos as natives
import privacidade_windows as privacy
assert ACTIONS["Configurações do mouse"]=="main.cpl"
assert ACTIONS["Aplicativos nativos"]=="apps_nativos"
assert ACTIONS["Privacidade do Windows e Office"]=="privacidade_windows"
sample={"Name":"Microsoft.BingWeather","PackageFullName":"Microsoft.BingWeather_1.0.0.0_x64__8wekyb3d8bbwe",
        "NonRemovable":False,"IsFramework":False,"IsResourcePackage":False}
protected={**sample,"Name":"Microsoft.WindowsStore","PackageFullName":"Microsoft.WindowsStore_1.0.0.0_x64__8wekyb3d8bbwe"}
assert list(natives.elegiveis([sample,protected,{**sample,"NonRemovable":True}]))==[sample["PackageFullName"]]
assert not natives.elegiveis([{**sample,"IsFramework":True},{**sample,"PackageFullName":"bad';command"}])
with patch.object(natives,"listar",return_value=natives.elegiveis([sample])), patch.object(natives,"ps") as command:
    try:natives.remover([protected["PackageFullName"]])
    except ValueError:pass
    else:raise AssertionError("Pacote protegido aceito")
    command.assert_not_called()
ctx=("S-1-5-21-123",False,22631)
assert 0 not in privacy.opcoes("windows",ctx) and 0 in privacy.opcoes("windows",(ctx[0],True,22631))
with tempfile.TemporaryDirectory() as tmp, patch.object(privacy,"DATA",Path(tmp)), patch.object(privacy,"contexto",return_value=ctx):
    values={k:None for k in privacy.FIELDS}
    with patch.object(privacy,"ler",side_effect=values.__getitem__),patch.object(privacy,"gravar",side_effect=lambda k,v:values.__setitem__(k,v)):
        privacy.alterar("office",3)
        assert values["office"]==3 and privacy.anterior("office",ctx)["original"] is None
        privacy.alterar("office",1)
        privacy.alterar("office",None,True)
        assert values["office"] is None and privacy.anterior("office",ctx) is None
        try:privacy.alterar("windows",0)
        except ValueError:pass
        else:raise AssertionError("Telemetria zero aceita no Pro")
        dlg=privacy.TelaPrivacidade(w);dlg.resultado(privacy.consultar());dlg.close()
dlg=natives.TelaAppsNativos(w);dlg.resultado(natives.elegiveis([sample,protected]))
assert dlg.lista.count()==1 and not dlg.remove.isEnabled()
dlg.lista.item(0).setCheckState(Qt.Checked)
assert dlg.remove.isEnabled()
dlg.close()
print("Etapa 1: escopo, proteção de pacotes, reversão e interface verificados.")

# Etapa 2: mecanismos locais, indexação cancelável e prévias não destrutivas.
import indice_arquivos as indice
import arquivos_bloqueados as bloqueios
import buscar_arquivos as busca
import residuos
from threading import Event
import ctypes
assert ACTIONS["Buscar arquivos"]=="buscar_arquivos"
assert ACTIONS["Identificar arquivos bloqueados"]=="arquivos_bloqueados"
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/"files";root.mkdir()
    a=root/"Árvore.txt";a.write_text("controle",encoding="utf-8")
    b=root/"foto [1].jpg";b.write_bytes(b"fake")
    dest=Path(tmp)/"indice.db";stop=Event()
    assert indice.montar(root,dest,stop)==(2,0)
    assert indice.consultar([dest],"ÁRV")[0]==[(a.name,str(a))]
    assert indice.consultar([dest],"[1]")[0]==[(b.name,str(b))]
    assert not indice.consultar([dest],"controle")[0] # não pesquisa conteúdo
    assert indice.consultar([dest],"t",limit=1)[1]
    stop.set();assert indice.montar(root,dest,stop) is None
    assert indice.consultar([dest],"ÁRV")[2]==2 # mantém índice prévio
    if os.name=="nt":
        assert ctypes.sizeof(bloqueios.ProcessInfo)==668
        # Consulta nativa somente num arquivo temporário, sem encerrar processos.
        with a.open("rb"):
            processes,reason=bloqueios.identificar(a)
            assert isinstance(processes,list) and isinstance(reason,int)
        assert a.read_text(encoding="utf-8")=="controle"
    # A pasta temporária simula uma identidade previamente confirmada para testar a seleção.
    with patch.object(residuos,"identidade_pasta",return_value=(1,2,3)):
        dlg=residuos.PreviaResiduos(w,[("Exemplo",root)],1)
    assert not dlg.selecionados() and not dlg.review.isEnabled()
    dlg.table.item(0,0).setCheckState(Qt.Checked)
    assert dlg.selecionados()==[("Exemplo",root)] and dlg.review.isEnabled()
    dlg.close()
    dlg=residuos.PreviaResiduos(w,[],0)
    assert not dlg.selecionados();dlg.close()
    dlg=bloqueios.TelaBloqueios(w)
    dlg.resultado(([bloqueios.Bloqueio("Exemplo",123,"",1234,1,1)],0))
    assert dlg.table.item(0,1).text()=="123";dlg.close()
    dlg=busca.TelaBusca(w)
    dlg.kind="search";dlg.resultado((indice.consultar([dest],"ÁRV"),1,1))
    assert dlg.table.rowCount()==1 and dlg.table.item(0,0).data(Qt.UserRole)==str(a)
    dlg.close()
print("Busca, cancelamento, leitura nativa e prévias da 1.3.8 verificadas.")

# 1.3.9: filtros e atualização transacional, sem manter handles abertos.
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/"dados";root.mkdir()
    a=root/"relatorio.pdf";a.write_bytes(b"12345")
    b=root/"relatorio.txt";b.write_bytes(b"12")
    dest=Path(tmp)/"index.sqlite";stop=Event()
    assert indice.montar(root,dest,stop)==(2,0)
    assert indice.consultar([dest],"relatorio",extension=".pdf",min_size=4)[0]==[(a.name,str(a))]
    assert not indice.consultar([dest],"relatorio",max_size=2)[0]
    assert not indice.consultar([dest],"",since=time.time()+100)[0]
    # Atualização mantém ID de registros não alterados, remove antigos e inclui novos.
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(dest)) as db:
        original=db.execute("SELECT id FROM entries WHERE path=?",(str(a),)).fetchone()
    b.unlink()
    c=root/"relatorio.xlsx";c.write_bytes(b"123")
    assert indice.montar(root,dest,stop)==(2,0)
    with closing(sqlite3.connect(dest)) as db:
        assert db.execute("SELECT id FROM entries WHERE path=?",(str(a),)).fetchone()==original
    assert not indice.consultar([dest],"",extension=".txt")[0]
    assert indice.consultar([dest],"",extension=".xlsx")[0]==[(c.name,str(c))]
    (root/"novo.txt").write_text("teste")
    try:indice.montar(root,dest,stop,valid=lambda:False)
    except RuntimeError:pass
    else:raise AssertionError("Volume alterado não foi detectado")
    assert not indice.consultar([dest],"novo")[0]
    dlg=busca.TelaBusca(w)
    dlg.kind="search";dlg.resultado((indice.consultar([dest],"relatorio",details=True),1,1,0.001))
    assert dlg.table.columnCount()==4 and dlg.table.rowCount()==2
    dlg.extension.setCurrentText(".pdf");assert dlg.filtros()["extension"]==".pdf"
    dlg.close()
    assert residuos._aliases("Exemplo 2.3.4")=={"exemplo234","exemplo"}
    p=root/"Exemplo";p.mkdir();(p/"file").write_bytes(b"123")
    assert residuos._medir(p,time.monotonic()+2)==(3,False)
    with patch.object(residuos,"inventario",return_value=[]),patch.object(residuos,"_historico",return_value=[{"DisplayName":"Exemplo 2.3.4"}]),patch.object(residuos,"_nomes_eventos",return_value=[]),patch.object(residuos,"_raizes",return_value=[root]):
        itens,evidencias,sizes=residuos.analisar_detalhado()
        assert itens==[("Exemplo 2.3.4",p)] and sizes[str(p)]==(3,False)
        dlg=residuos.PreviaResiduos(w,itens,evidencias,sizes)
        dlg.table.item(0,0).setCheckState(Qt.Checked)
        assert "3 bytes" in dlg.selection_label.text()
        dlg.close()
        with patch.object(residuos,"inventario",return_value=[{"DisplayName":"Exemplo 9.0"}]):
            assert not residuos.analisar()[0]
    # Arquivo pode ser excluído logo após consultar, crucial para Windows.
    dest.unlink()
print("1.3.9: filtros, sincronização, proteção de resíduos e fechamento SQLite verificados.")


# Auditoria: falhas de inventário não autorizam limpeza e a identidade
# da pasta é reconferida antes de enviá-la à Lixeira.
with patch.object(residuos,"read_json",return_value={"DisplayName":"Exemplo"}):
    try:residuos.inventario()
    except RuntimeError:pass
    else:raise AssertionError("Inventário incompleto aceito")
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);candidate=root/"Exemplo";candidate.mkdir()
    with patch.object(residuos,"_raizes",return_value=[root]),patch.object(residuos,"analisar",return_value=([("Exemplo",candidate)],1)),patch("send2trash.send2trash") as trash:
        identity=residuos.identidade_pasta(candidate)
        assert identity is not None
        (candidate/"novo.txt").write_text("preservar")
        # Garante mudança da data mesmo em sistemas de baixa resolução.
        os.utime(candidate,ns=(candidate.stat().st_atime_ns,identity[2]+2_000_000_000))
        assert residuos.remover([("Exemplo",candidate)],{str(candidate):identity})[0]=="Parcial"
        trash.assert_not_called()
        current=residuos.identidade_pasta(candidate)
        assert residuos.remover([("Exemplo",candidate)],{str(candidate):current})[0]=="Concluído"
        trash.assert_called_once_with(str(candidate))
print("Auditoria: inventário e identidade de resíduos verificados.")

# Limpeza em lote: uma prévia, nenhuma remoção ao abrir e só etapas explícitas.
with patch("limpeza.analisar",return_value=([],0)),patch("limpeza.analisar_store",return_value=([],0)),patch("limpeza.estimar_lixeira",return_value=(2,1024)),patch("sistema.analisar_componentes",return_value=("no","")):
    arquivos,falhas,extras=limpeza.analisar_completa(["Temporários"],["store","lixeira","componentes"])
    assert not arquivos and not falhas
    assert extras[0][0]=="lixeira" and extras[0][2] and extras[1][0]=="componentes" and not extras[1][2]
with patch("sistema.limpar_componentes",return_value=("Executado","ok")) as componentes,patch("sistema.launch",return_value=("Executado","ok")) as executar:
    assert limpeza.executar_completa([],["componentes"])[0]=="Concluído"
    componentes.assert_called_once();executar.assert_not_called()
print("Limpeza unificada: somente as categorias selecionadas são executadas.")

# Autorização única: análise e execução encadeadas, sem ampliar categorias.
with patch("limpeza.analisar_completa",return_value=([],0,[("lixeira","Lixeira",True)])) as analisar,patch("limpeza.executar_completa",return_value=("Concluído","ok")) as executar,patch("sistema.limpar_componentes",return_value=("Sem reparo","Não recomendado")) as dism:
    assert limpeza.limpar_categorias([],["lixeira","componentes"])[0]=="Concluído"
    assert analisar.call_args.args[:2]==([],["lixeira"])
    dism.assert_called_once()
    assert executar.call_args.args[:2]==([],["lixeira"])

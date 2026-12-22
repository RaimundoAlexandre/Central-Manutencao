"""Testes de regressão sem executar comandos do Windows ou abrir interface."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch
import sistema as s
import indice_arquivos as idx
from dicas import DICAS

assert set(DICAS)==set(s.ACTIONS)
with patch.object(s,"run",side_effect=["DISM ok","Windows Resource Protection did not find any integrity violations."]) as run:
    assert s.integridade_windows(True)[0]=="Sistema íntegro"
    assert run.call_args_list[0].args[0][-1]=="/RestoreHealth"
    assert run.call_args_list[1].args[0][-1]=="/scannow"
with patch.object(s,"run",side_effect=RuntimeError("falha")) as run:
    try:s.integridade_windows(True)
    except RuntimeError:pass
    else:raise AssertionError("Falha do DISM não interrompeu a sequência")
    assert run.call_count==1
with patch.object(s,"ps",return_value="Repairable"),patch.object(s,"run",return_value="did not find any integrity violations") as run:
    assert s.integridade_windows()[0]=="Reparo necessário"
    assert run.call_args.args[0][-1]=="/verifyonly"
for output in ("Component Store Cleanup Recommended : No","desconhecido"):
    with patch.object(s,"run",return_value=output) as run:
        assert s.limpar_componentes()[0] in ("Sem reparo","Inconclusivo")
        assert run.call_count==1
with patch.object(s,"run",side_effect=["Component Store Cleanup Recommended : Yes","ok"]) as run:
    assert s.limpar_componentes()[0]=="Executado"
    assert run.call_args_list[-1].args[0][-1]=="/StartComponentCleanup"
with TemporaryDirectory() as d:
    p=Path(d); root=p/"files";root.mkdir()
    (root/"teste.pdf").write_text("exemplo")
    db=p/"index.sqlite"
    assert idx.montar(root,db,Event())==(1,0)
    assert idx.consultar([db],"teste")[0][0][0]=="teste.pdf"
    (root/"teste.pdf").rename(root/"novo.pdf")
    assert idx.montar(root,db,Event())==(1,0)
    assert not idx.consultar([db],"teste")[0]
    assert idx.consultar([db],"novo")[0][0][0]=="novo.pdf"
    stop=Event();stop.set()
    assert idx.montar(root,db,stop) is None
    assert idx.consultar([db],"novo")[0]
print("Manutenção unificada e indexação: OK (simulação, sem executar operações reais).")

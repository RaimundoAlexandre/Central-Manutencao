"""Verificações pontuais para a 1.3.4; sem executar WinSAT nem alterar o registro."""
import os, tempfile
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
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
        assert "8.1" in dialog.score.text()
        assert "Não disponível" in dialog.cards["GraphicsScore"][0].text()
        dialog.close()
    w.close()
assert formatar(8*2**30,"GiB")=="8.00 GiB"
assert formatar(34,"tipo")=="DDR5"
assert formatar(None,"MHz")=="Não disponível"
# Valida a ABI do DXGI no Windows; adaptadores podem não existir na VM.
assert isinstance(adaptadores_dxgi(),list)
print("Novidades da 1.3.4 verificadas.")

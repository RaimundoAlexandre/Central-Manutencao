import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from central import *

app = QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(STYLE)
w = Window(False)
w.show()
seen = []
w.start = seen.append
for width, height in ((1280, 720), (1024, 650), (850, 600)):
    w.resize(width, height)
    for i, b in enumerate(w.nav):
        b.click()
        app.processEvents()
        assert w.stack.currentIndex() == i
        page = w.stack.currentWidget()
        if i != 7:
            print(
                width,
                i,
                page.horizontalScrollBar().maximum(),
                page.verticalScrollBar().maximum(),
            )
        for item in page.findChildren(QPushButton):
            if item.text() in ACTIONS:
                item.click()
                assert seen[-1] == item.text()
assert set(seen) == set(ACTIONS)
print(len(ACTIONS), "ações verificadas sem executar comandos.")
w.resize(1280, 720)
w.go(0)
app.processEvents()
assert w.stack.currentWidget().verticalScrollBar().maximum() == 0
assert w.stack.currentWidget().horizontalScrollBar().maximum() == 0
assert not w.windowIcon().isNull()
import tempfile, central
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    central.DATA = Path(tmp)
    w.logfile = central.DATA / "teste.jsonl"
    w.complete("Dispositivos", ("Solicitado", "devmgmt.msc"))
    assert w.table.item(0, 1).text() == "Dispositivos"
    w.busy = True
    w.dispatch("Verificação", "", lambda: ("Solicitado", "simulação"))
    for _ in range(200):
        app.processEvents()
        if not w.jobs:
            break
        central.time.sleep(0.01)
    assert not w.busy and w.table.item(0, 1).text() == "Verificação"

import sistema
from unittest.mock import patch

assert set(DICAS) == set(ACTIONS)
assert "Capturas" not in ACTIONS and "Economia de energia" not in ACTIONS
assert ACTIONS["Rastrear rota"] == "tracert"
with patch("sistema.ps", return_value=""):
    assert "Consulta parcial" in inventory()
with patch("sistema.ps", return_value='\ufeff{"CPU":"Exemplo"}'):
    assert inventory()["CPU"] == "Exemplo"
guid = "12345678-1234-1234-1234-123456789abc"
assert plans(guid + "  (Alto desempenho) *") == [(guid, "Alto desempenho", "*")]
with patch("sistema.run", side_effect=["", guid]):
    assert "sucesso" in activate(guid, "Plano")[1]
with patch("sistema.run", side_effect=["", "outro"]):
    try:
        activate(guid, "Plano")
    except RuntimeError:
        pass
    else:
        raise AssertionError("Plano sem confirmação")
with tempfile.TemporaryDirectory() as tmp, patch(
    "central.launch", return_value=("Solicitado", "teste")
) as call:
    central.DATA = Path(tmp)
    w.logfile = central.DATA / "teste.jsonl"
    del w.start
    w.busy = True
    for n in (
        "Gerenciador de tarefas",
        "Gerenciar discos",
        "Dispositivos",
        "Pasta Prefetch",
        "Adaptadores de rede",
    ):
        w.start(n)
        call.assert_called_with(ACTIONS[n])
        assert w.busy
    w.busy = False
print("Testes de inventário, planos e atalhos simultâneos concluídos.")

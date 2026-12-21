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

from selecao import Seletor, salvar_favoritos, ler_favoritos
from utilitarios import imagem_qr, analisar_pasta
from threading import Event

with tempfile.TemporaryDirectory() as tmp:
    raiz = Path(tmp)
    arquivo = raiz / "Dados" / "favoritos.json"
    fav = set()
    tela = Seletor(w, "Busca", [("Rede", "Conexões", "rede", "DNS")], favoritos=fav)
    tela.busca.setText("conexoes dns")
    assert tela.abrir.isEnabled()
    tela.extra.click()
    assert fav == {"rede"}
    salvar_favoritos(arquivo, fav)
    assert ler_favoritos(arquivo, {"rede"}) == fav
    arquivo.write_text("incompleto")
    assert not ler_favoritos(arquivo, {"rede"})
    tela.somente.setChecked(True)
    tela.extra.click()
    assert not tela.abrir.isEnabled()
    tela.busca.setText("inexistente")
    assert not tela.extra.isEnabled()
    (raiz / "vazia").mkdir()
    for nome, conteudo in (("a", "123"), ("b", "123"), ("c", "124")):
        (raiz / nome).write_text(conteudo)
    cancelar = Event()
    resumo = analisar_pasta(raiz, 1000, True, cancelar)
    assert "estimado: 3 bytes" in resumo and "Pastas vazias: 1" in resumo
    assert str(raiz / "c") not in resumo and (raiz / "b").exists()
    cancelar.set()
    assert "cancelada" in analisar_pasta(raiz, 1, True, cancelar)
    qr = imagem_qr("WinOptimus • manutenção", 512)
    assert qr.width() == qr.height() == 512
    assert qr.pixelColor(0, 0) == QColor(Qt.white)
    assert qr.save(str(raiz / "qr.png"), "PNG")

tela = Seletor(w, "Apps", [("A", "Um", "A.Um", ""), ("B", "Dois", "B.Dois", "")], True)
tela.lista.item(0).setCheckState(Qt.Checked)
tela.grupo.setCurrentIndex(2)
tela.lista.item(1).setCheckState(Qt.Checked)
assert tela.selecionados() == ["A.Um", "B.Dois"]
tela.busca.setText("fora do catálogo")
assert not tela.extra.isEnabled()
with patch.object(w, "dispatch") as executar, patch.object(w, "confirm", return_value=False):
    def selecionar():
        dlg = app.activeModalWidget()
        dlg.lista.item(0).setCheckState(Qt.Checked)
        dlg.abrir.click()
    QTimer.singleShot(0, selecionar)
    w.catalogo("Instalar com WinGet", [])
    executar.assert_not_called()

with patch("sistema.ps", return_value="Healthy"), patch("sistema.run", return_value="SFC") as cmd:
    assert diagnosticar_windows()[0] == "Healthy"
    assert cmd.call_count == 1 and cmd.call_args.args[0][-1] == "/verifyonly"
with patch("sistema.ps", return_value="Unknown"), patch("sistema.run") as cmd:
    assert reparar_imagem()[0] == "Sem reparo"
    cmd.assert_not_called()
with patch("sistema.ps", side_effect=["Repairable", "Healthy"]), patch("sistema.run", return_value="OK") as cmd:
    assert reparar_imagem()[0] == "Imagem validada"
    assert cmd.call_args_list[0].args[0][-1] == "/RestoreHealth"
    assert cmd.call_args_list[1].args[0][-1] == "/verifyonly"
with patch("sistema.read_json", return_value=[dict(FriendlyName="Teste", MediaType=4, HealthStatus=1, Size=2**30)]):
    assert "SSD" in saude_discos()[1] and "Atenção" in saude_discos()[1]
with patch("sistema.read_json", return_value=dict(ativas=0, gateway=0, dns=0)):
    assert "cabo" in diagnosticar_rede()[1]
print("Busca, favoritos, catálogo, QR, armazenamento e diagnósticos simulados concluídos.")

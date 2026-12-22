"""Regressão da composição da interface e do ponto de entrada."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "windows" if os.name == "nt" else "offscreen")

import central
import componentes
import dashboard
import detalhes
import historico
import janela
import navegacao
import operacoes
import tema
import visual

assert central.Window is janela.Window
assert central.STYLE is tema.STYLE
assert visual.CORES is tema.CORES
assert janela.Job is componentes.Job
for modulo, nomes in (
    (navegacao, "montar_interface go action grid reflow buscar"),
    (dashboard, "dashboard got_hw got_sensor tick"),
    (historico, "history filtrar_historico row complete"),
    (visual, "showtext confirm"),
    (detalhes, "iniciar_registro resumo_registro hardware_detalhes mostrar_cartoes details"),
    (operacoes, "catalogo mostrar_etapa revisar_fila selecionar_operacoes start dispatch handle"),
):
    for nome in nomes.split():
        assert getattr(janela.Window, nome) is getattr(modulo, nome), nome

app = central.QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(central.STYLE)
w = central.Window(False)
assert len(w.nav) == w.stack.count()
for i in range(len(w.nav)):
    w.go(i)
    assert w.stack.currentIndex() == i
w.close()
print("Composição modular, importações e navegação aprovadas.")

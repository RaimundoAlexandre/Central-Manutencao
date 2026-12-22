"""Janela principal: composição dos módulos independentes."""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QWidget
from componentes import Job
from sistema import ASSETS, DATA, inventory
from versao import VERSION
import navegacao
import dashboard
import historico
import visual
import detalhes
import operacoes

class Window(QWidget):
    andamento = Signal(int, int, str)

    montar_interface = navegacao.montar_interface
    go = navegacao.go
    action = navegacao.action
    grid = navegacao.grid
    reflow = navegacao.reflow
    buscar = navegacao.buscar
    dashboard = dashboard.dashboard
    got_hw = dashboard.got_hw
    got_sensor = dashboard.got_sensor
    tick = dashboard.tick
    history = historico.history
    filtrar_historico = historico.filtrar_historico
    row = historico.row
    complete = historico.complete
    showtext = visual.showtext
    confirm = visual.confirm
    iniciar_registro = detalhes.iniciar_registro
    resumo_registro = detalhes.resumo_registro
    hardware_detalhes = detalhes.hardware_detalhes
    mostrar_cartoes = detalhes.mostrar_cartoes
    details = detalhes.details
    catalogo = operacoes.catalogo
    mostrar_etapa = operacoes.mostrar_etapa
    revisar_fila = operacoes.revisar_fila
    selecionar_operacoes = operacoes.selecionar_operacoes
    start = operacoes.start
    dispatch = operacoes.dispatch
    handle = operacoes.handle

    def __init__(self, live=True):
        super().__init__()
        self.setObjectName("root")
        self.setWindowTitle(f"WinOptimus {VERSION}")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, False)
        self.setWindowIcon(QIcon(str(ASSETS / "central.ico")))
        self.resize(1280, 720)
        self.progress = None
        self.jobs = set()
        self.andamento.connect(self.mostrar_etapa, Qt.QueuedConnection)
        self.busy = False
        self.hw = {}
        self.sensor = {}
        self.logfile = DATA / "historico.jsonl"
        self.prev = None
        self.montar_interface(live)
        if live:
            self.worker(inventory, self.got_hw)
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.tick)
            self.timer.start(1500)
            self.counter = 0
            self.reading = False
            self.tick()


    def worker(self, fn, slot):
        j = Job(fn, self)
        self.jobs.add(j)
        j.result.connect(slot, Qt.QueuedConnection)
        j.finished.connect(self.finished)
        j.start()


    def finished(self):
        j = self.sender()
        self.jobs.discard(j)
        j.deleteLater()


    def closeEvent(self, e):
        if self.jobs or self.busy:
            e.ignore()
            self.status.setText("Aguarde a operação terminar para fechar.")
            if hasattr(self, "timer") and not self.busy:
                self.timer.stop()
                QTimer.singleShot(500, self.close)


    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.reflow()

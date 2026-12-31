"""Janela principal: composição dos módulos independentes."""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QWidget
from componentes import Job
from sistema import ASSETS, DATA, inventory
from versao import VERSION
import navegacao
import dashboard as painel
import historico
import visual
import detalhes
import operacoes

# A janela agrega os módulos; os métodos mantêm o mesmo contrato de chamada.
class Window(QWidget):
    andamento = Signal(int, int, str)
    percentual = Signal(int, int)

    montar_interface = navegacao.montar_interface
    go = navegacao.go
    action = navegacao.action
    grid = navegacao.grid
    reflow = navegacao.reflow
    buscar = navegacao.buscar
    dashboard = painel.dashboard
    got_hw = painel.got_hw
    got_sensor = painel.got_sensor
    tick = painel.tick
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
    mostrar_percentual = operacoes.mostrar_percentual
    revisar_fila = operacoes.revisar_fila
    selecionar_operacoes = operacoes.selecionar_operacoes
    start = operacoes.start
    dispatch = operacoes.dispatch
    handle = operacoes.handle
    atualizar_fila = operacoes.atualizar_fila
    avancar_fila = operacoes.avancar_fila
    ver_fila = operacoes.ver_fila

    # Inicializa estado e conexões antes de montar os widgets; live=False evita consultas reais em testes.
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
        self.percentual.connect(self.mostrar_percentual, Qt.QueuedConnection)
        self.busy = False
        self.fila_espera = []
        self.hw = {}
        self.sensor = {}
        self.logfile = DATA / "historico.jsonl"
        self.prev = None
        self.montar_interface(live)
        if live:
            self.painel_protecao.iniciar_monitor()
            self.worker(inventory, self.got_hw)
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.tick)
            self.timer.start(1500)
            self.counter = 0
            self.reading = False
            self.tick()


    # Mantém referência ao QThread e encaminha resultados à thread da interface.
    def worker(self, fn, slot):
        j = Job(fn, self)
        self.jobs.add(j)
        j.result.connect(slot, Qt.QueuedConnection)
        j.finished.connect(self.finished)
        j.start()


    # Libera a referência e agenda a destruição segura do worker.
    def finished(self):
        j = self.sender()
        self.jobs.discard(j)
        j.deleteLater()


    # Bloqueia o fechamento enquanto houver operação ativa; não interrompe comandos do Windows.
    def closeEvent(self, e):
        protecao=getattr(self,"painel_protecao",None)
        if protecao and protecao.job:
            protecao.parar_monitor()
            e.ignore()
            self.status.setText("Aguarde a consulta de proteção terminar.");self.status.show()
            QTimer.singleShot(500,self.close);return
        painel_apps=getattr(self,"painel_programas",None)
        if painel_apps and (painel_apps.job or getattr(painel_apps.nativos_ui,"job",None)):
            e.ignore();self.status.setText("Aguarde a operação em Programas.");self.status.show();return
        if self.jobs or self.busy:
            e.ignore()
            self.status.setText("Aguarde a operação terminar para fechar.")
            if hasattr(self, "timer") and not self.busy:
                self.timer.stop()
                QTimer.singleShot(500, self.close)
        elif self.fila_espera:
            if not self.confirm("Descartar as operações que aguardam na fila e fechar?","Fechar"):
                e.ignore()
                if protecao and self.live and not protecao.timer.isActive():protecao.iniciar_monitor()
                return
            self.fila_espera.clear()
        if e.isAccepted() and protecao:protecao.parar_monitor()


    # Reorganiza a grade quando o tamanho da janela muda.
    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.reflow()

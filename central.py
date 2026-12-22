import limpeza
import manutencao
from desempenho import TelaDesempenho
from hardware import TelaHardware
import registro
import residuos
import smart
import ferramentas as ferramentas_ext
from versao import VERSION, APP_MUTEX
from tela_atualizacao import verificar_atualizacoes
from idioma import tr, IDIOMAS, ESCOLHA, salvar as salvar_idioma
from midia import midia
from recuperacao import recuperar
from threading import Event
from utilitarios import gerar_qr, analisar_pasta
from dicas import DICAS, descricao_acao, icone_acao
from selecao import Seletor, CATALOGO, CATALOGO_EXTRA, ler_favoritos, salvar_favoritos
from sistema import *
import re, platform, datetime
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from functools import partial
from visual import confirmar, cor_estado, CORES

STYLE = """
QWidget{color:#e5e7eb;font:13px 'Segoe UI';}
QWidget#root,QWidget#page,QDialog,QMessageBox,QInputDialog,QFileDialog{background:#121417}
QFrame#side{background:#1b1e24;border-radius:10px}
QFrame#card{background:#191c22;border:1px solid #2c3037;border-radius:10px}
QLabel#heading{font-size:19px;font-weight:600;color:#f1f5fb}
QLabel#section{font-size:14px;font-weight:600;color:#b8cbe3;padding-top:3px}
QLabel#success{color:#82d9bb;font-weight:600}
QLabel#warning{color:#f3c479;font-weight:600}
QLabel#error{color:#fa8484;font-weight:600}
QLabel#info{color:#91bdf9;font-weight:600}
QLabel#brand{font-size:16px;font-weight:600;color:#f1f5fb}
QLabel#metric{font-size:22px;font-weight:bold;color:#86bbff}
QLabel#sub{color:#a7b7ca;font-size:12px}
QPushButton,QComboBox,QLineEdit,QSpinBox{background:#232c38;border:1px solid #354150;border-radius:6px;padding:7px 10px}
QPushButton:disabled{color:#8290a3;background:#1b222c;border-color:#2a3441}
QPushButton#danger{background:#973d46;border:1px solid #b75b64;font-weight:600}
QPushButton#danger:hover{background:#b34a55}
QPushButton#action{text-align:left;padding:0;background:#1c2026;border:1px solid #303640;border-radius:8px}
QPushButton#action:hover{background:#253447;border-color:#527aa3}
QPushButton#action:focus{border-color:#91c5ff}
QLabel#actionIcon{background:#263344;border-radius:7px;border:none}
QLabel#actionTitle{color:#e5eaf0;font-weight:600;font-size:13px}
QLabel#actionDescription{color:#929eae;font-size:11px}
QPushButton:hover{background:#294672;border-color:#598bd1}
QPushButton#nav{background:transparent;text-align:left;border:none;padding:8px 10px}
QPushButton#nav:hover,QPushButton#nav:checked{background:#253b59;color:#91c2ff}
QPushButton#blue{background:#2563cd;border:none;font-weight:600}
QPushButton#blue:hover{background:#397fee}
QListWidget::item{padding:6px 5px;min-height:30px}
QProgressBar{border:0;border-radius:7px;background:#292f39;text-align:center;min-height:14px;color:#f1f5fb}
QProgressBar::chunk{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #3468ad,stop:1 #83c9ff);border-radius:6px}
QTableWidget,QPlainTextEdit,QAbstractItemView{background:#191f27;alternate-background-color:#202731;border:none;selection-background-color:#275088}
QHeaderView::section{background:#263342;color:#e5e7eb;border:none;padding:8px}
QScrollArea{border:none;background:transparent}
QScrollBar:vertical{width:9px;background:#171c22}
QScrollBar::handle:vertical{background:#425470;border-radius:4px;min-height:24px}
QToolTip{background:#28374c;color:white}
"""

SECOES = {
    1: [("Sistema e hardware", ("Hardware", "Informações do sistema", "Versão do Windows", "DirectX • diagnóstico", "Ativação")),
        ("Integridade e recuperação", ("Verificar integridade", "Reparar Windows", "Verificar disco", "Reparar disco", "Memória RAM", "Saúde dos discos", "Recuperação do Windows")),
        ("Segurança e eventos", ("Segurança", "Verificação rápida", "Remover malware", "Confiabilidade", "Eventos"))],
    2: [("Arquivos e armazenamento", ("Arquivos temporários", "Pasta temporária", "Temporários Windows", "Limpeza de disco", "Esvaziar lixeira", "Cache da Store", "Pasta Prefetch", "Analisar armazenamento", "Limpeza seletiva", "Limpeza de componentes")),
        ("Registro", ("Corrigir referências do registro",))],
    3: [("Desempenho e reparo", ("Otimizar discos", "Inicialização", "Manutenção personalizada", "Avaliar desempenho do computador", "Reparar barra de tarefas", "Atualizar ícones")),
        ("Energia", ("Planos de energia", "Tela e suspensão", "Diagnóstico energético", "Hibernação")),
        ("Jogos e gráficos", ("Modo de Jogo", "Xbox Game Bar", "Gráficos e HAGS"))],
    4: [("Informações e conexões", ("Informações de rede", "Adaptadores de rede", "Estatísticas", "Conexões ativas", "Consultar senhas Wi-Fi")),
        ("Diagnóstico e ajustes", ("Diagnosticar rede", "Ping", "Rastrear rota", "Limpar cache DNS", "Propriedades avançadas"))],
    5: [("Instalação e atualizações", ("Instalar com WinGet", "Atualizar com WinGet", "Programas instalados")),
        ("Aplicativos e desinstalação", ("Detalhes dos aplicativos", "Desinstalar programas", "Desinstalar com WinGet", "Revisar resíduos de aplicativos", "Aplicativos nativos"))],
    6: [("Administração do Windows", ("Gerenciador de tarefas", "Dispositivos", "Gerenciar discos", "Recursos", "Serviços", "Agendador", "Windows Update", "Recursos opcionais", "Painel de Controle", "Propriedades do sistema", "Som", "Configurações do mouse", "Políticas de grupo", "Privacidade do Windows e Office")),
        ("Drivers e desligamento", ("3DP Chip", "Instalador DirectX", "Agendar desligamento", "Cancelar desligamento")),
        ("Utilitários", ("Gerar QR Code", "Buscar arquivos", "Identificar arquivos bloqueados", "Vídeos e áudios", "Navegação privada com Tor", "Recuperar arquivos apagados"))],
}


def label(s, style=""):
    x = QLabel(tr(s))
    x.setObjectName(style)
    x.setTextFormat(Qt.PlainText)
    return x


def box(layout, h=False, style="card", weight=0):
    w = QFrame()
    w.setObjectName(style)
    l = (QHBoxLayout if h else QVBoxLayout)(w)
    l.setContentsMargins(13, 11, 13, 11)
    l.setSpacing(9)
    layout.addWidget(w, weight)
    return l


def button(title, fn, icon=None, style=""):
    b = QPushButton(tr(title))
    b.setObjectName(style)
    if icon is not None:
        b.setIcon(QIcon(str(ASSETS / f"icones/{icon}.svg")))
    b.setToolTip("Abrir " + title.strip() if style == "nav" else title)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda checked=False: fn())
    return b


class Job(QThread):
    result = Signal(object)

    def __init__(self, fn, parent):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            r = self.fn()
        except Exception as e:
            r = e
        self.result.emit(r)


class Curve(QWidget):
    def __init__(self):
        super().__init__()
        self.values = []
        self.setFixedHeight(32)

    def append(self, n):
        if n is not None:
            self.values = (self.values + [n])[-45:]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#17202c"))
        top = max([100, *self.values])
        pts = [
            QPointF(self.width() * (45 - len(self.values) + i) / 45, 29 - 26 * v / top)
            for i, v in enumerate(self.values)
        ]
        if len(pts) > 1:
            p.setPen(QPen(QColor("#478fff"), 2))
            p.drawPolyline(QPolygonF(pts))
        p.end()


class Gauge(QWidget):
    def __init__(self):
        super().__init__()
        self.value=None
        self.setFixedSize(54,54)

    def set_value(self,value):
        self.value=value
        self.update()

    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        rect=QRectF(5,5,44,44)
        p.setPen(QPen(QColor("#303844"),5,Qt.SolidLine,Qt.RoundCap))
        p.drawArc(rect,0,360*16)
        if self.value is not None:
            p.setPen(QPen(QColor("#83c9ed"),5,Qt.SolidLine,Qt.RoundCap))
            p.drawArc(rect,90*16,-round(max(0,min(100,self.value))*360*16/100))
        p.end()

class Window(QWidget):
    andamento = Signal(int, int, str)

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
        main = QHBoxLayout(self)
        main.setContentsMargins(0, 0, 12, 0)
        side = box(main, False, "side")
        side.parentWidget().setFixedWidth(197)
        side.setSpacing(5)
        logo = label("")
        logo.setPixmap(self.windowIcon().pixmap(40, 40))
        side.addWidget(logo)
        side.addWidget(label("WinOptimus", "brand"))
        self.arquivo_favoritos = DATA / "favoritos.json"
        self.favoritos = ler_favoritos(self.arquivo_favoritos, ACTIONS)
        buscar = button("Buscar e favoritos", self.buscar)
        buscar.setShortcut(QKeySequence("Ctrl+K"))
        buscar.setToolTip("Pesquisar ferramentas e gerenciar favoritos (Ctrl+K)")
        side.addWidget(buscar)
        self.nav = []
        for i, n in enumerate(PAGES):
            b = button(
                "  " + n, partial(self.go, i), [0, 1, 2, 3, 4, 9, 5, 6, 7, 8][i], "nav"
            )
            b.setCheckable(True)
            side.addWidget(b)
            self.nav.append(b)
        side.addStretch()
        side.addWidget(label("●  Administrador" if live else "Teste local", "sub"))
        host = label(platform.node(), "sub")
        host.setWordWrap(True)
        side.addWidget(host)
        area = QVBoxLayout()
        main.addLayout(area, 1)
        bar = box(area, True, "")
        self.title = label("", "heading")
        self.title.setWordWrap(True)
        bar.addWidget(self.title, 1)
        bar.addWidget(self.action("Limpeza de disco"))
        bar.addWidget(self.action("Ponto de restauração"))
        self.stack = QStackedWidget()
        self.stack.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        area.addWidget(self.stack, 1)
        self.grids = []
        self.metrics = []
        self.gauges = []
        for i in range(len(PAGES)):
            w = QWidget()
            w.setObjectName("page")
            l = QVBoxLayout(w)
            l.setContentsMargins(10, 8, 10, 8)
            l.setSpacing(8)
            if i == 7:
                self.history(l)
                self.stack.addWidget(w)
                continue
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
            scroll.setWidget(w)
            self.stack.addWidget(scroll)
            if i == 0:
                self.dashboard(l)
            elif i == 9:
                card = box(l)
                pic = label("")
                pic.setPixmap(self.windowIcon().pixmap(84, 84))
                top = QHBoxLayout()
                top.addWidget(pic,0,Qt.AlignTop)
                top.addStretch()
                top.addWidget(button("Verificar atualizações", lambda: verificar_atualizacoes(self), style="blue"),0,Qt.AlignTop)
                card.addLayout(top)
                card.addWidget(label(f"WinOptimus   •   {VERSION}", "heading"))
                card.addWidget(label("Criador   •   Raimundo Alexandre"))
                card.addWidget(
                    label("Manutenção, diagnóstico e gerenciamento de programas do Windows.", "sub")
                )
                gratis = label("Distribuição oficial gratuita. Não pague por cópias apresentadas como oficiais. Código próprio: MIT.", "sub")
                gratis.setWordWrap(True)
                card.addWidget(gratis)
                card.addWidget(button("Baixar instalador oficial", lambda: QDesktopServices.openUrl(QUrl("https://github.com/RaimundoAlexandre/Central-Manutencao/releases/latest/download/WinOptimus-Setup.exe")), style="blue"), 0, Qt.AlignLeft)
                url = "https://github.com/RaimundoAlexandre"
                card.addWidget(
                    button(
                        "github.com/RaimundoAlexandre  ↗",
                        lambda: QDesktopServices.openUrl(QUrl(url)),
                        style="blue",
                    ),
                    0,
                    Qt.AlignLeft,
                )
            else:
                icone = [0, 1, 2, 3, 4, 9, 5, 6, 7, 8][i]
                usados = set()
                for titulo, nomes in SECOES.get(i, ()):
                    nomes = [n for n in nomes if n in GROUPS[i] and n not in usados]
                    if nomes:
                        l.addWidget(label(titulo, "section"))
                        self.grid(l, nomes, icone)
                        usados.update(nomes)
                restantes = [n for n in GROUPS[i] if n not in usados and n != "Ponto de restauração"]
                if restantes:
                    if usados:
                        l.addWidget(label("Outras ferramentas", "section"))
                    self.grid(l, restantes, icone)
                if i == 8:
                    card=box(l)
                    card.addWidget(label("Idioma","heading"))
                    combo=QComboBox()
                    for codigo, nome in IDIOMAS.items(): combo.addItem(nome,codigo)
                    combo.setCurrentIndex(combo.findData(ESCOLHA))
                    card.addWidget(combo)
                    def mudar_idioma(c=combo):
                        try:
                            salvar_idioma(c.currentData())
                            QMessageBox.information(self,"WinOptimus","Reinicie o aplicativo / Restart the application.")
                        except OSError as e: QMessageBox.warning(self,"WinOptimus",str(e))
                    card.addWidget(button("Salvar idioma", mudar_idioma))
            l.addStretch()
        self.status = label("Pronto", "sub")
        self.status.setWordWrap(True)
        self.status.hide()
        self.atividade = button("Ver operação em andamento", lambda: self.progress.show() if self.progress else None)
        self.atividade.hide()
        area.addWidget(self.status)
        area.addWidget(self.atividade)
        self.go(0)
        self.reflow()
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

    def go(self, i):
        self.stack.setCurrentIndex(i)
        self.title.setText(tr("Painel de controle" if not i else PAGES[i]))
        self.reflow()
        for j, b in enumerate(self.nav):
            b.setChecked(i == j)

    def action(self, name, icon=None, style=""):
        b = button(name, lambda: self.start(name), icon, style)
        b.setToolTip(DICAS[name])
        b.setProperty("acao", name)
        return b

    def grid(self, l, names, i):
        g = QGridLayout()
        g.setSpacing(8)
        l.addLayout(g)
        bs = []
        for n in names:
            b = self.action(n, None, "action")
            b.setText("")
            b.setAccessibleName(tr(n))
            b.setMinimumWidth(0)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            b.setFixedHeight(62)
            h = QHBoxLayout(b)
            h.setContentsMargins(9, 5, 8, 5)
            h.setSpacing(8)
            badge = QLabel()
            badge.setObjectName("actionIcon")
            badge.setFixedSize(34,34)
            badge.setAlignment(Qt.AlignCenter)
            badge.setPixmap(QIcon(str(ASSETS / "icones" / (icone_acao(n, i)+".svg"))).pixmap(21,21))
            h.addWidget(badge)
            words = QVBoxLayout()
            words.setSpacing(1)
            title = label(n, "actionTitle")
            title.setWordWrap(True)
            title.setMinimumWidth(0)
            description = label(descricao_acao(n) or DICAS[n], "actionDescription")
            description.setWordWrap(True)
            description.setMinimumWidth(0)
            description.setMaximumHeight(28)
            words.addWidget(title)
            words.addWidget(description)
            h.addLayout(words,1)
            for child in (badge,title,description):
                child.setAttribute(Qt.WA_TransparentForMouseEvents)
            arrow = label("›", "sub")
            arrow.setAttribute(Qt.WA_TransparentForMouseEvents)
            h.addWidget(arrow)
            bs.append(b)
        self.grids.append((g, bs))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.reflow()

    def reflow(self):
        # Use a largura do conteúdo e as medidas reais dos botões, inclusive
        # quando a fonte do Windows ou a escala de exibição for maior.
        largura = max(1, self.width() - 197 - 12 - 40)
        for g, bs in self.grids:
            espaco = largura - (26 if g.parentWidget().objectName() == "card" else 0)
            minimo = 280
            cols = max(1, min(3, (espaco + g.spacing()) // (minimo + g.spacing())))
            for b in bs:
                g.removeWidget(b)
            for c in range(3):
                g.setColumnStretch(c, 1 if c < cols else 0)
                g.setColumnMinimumWidth(c, 0)
            for j, b in enumerate(bs):
                g.addWidget(b, j // cols, j % cols)
        k = max(1, min(5, (largura + 6) // 154))
        for j, (frame, *_) in enumerate(self.metrics):
            self.stats.removeWidget(frame)
            self.stats.addWidget(frame, j // k, j % k)

    def dashboard(self, l):
        l.addWidget(label("Hardware e monitoramento", "section"))
        self.stats = QGridLayout()
        l.addLayout(self.stats)
        for n in ["CPU", "GPU", "Memória RAM", "Armazenamento", "Rede"]:
            f = QFrame()
            f.setObjectName("card")
            v = QVBoxLayout(f)
            nome = label(n)
            nome.setWordWrap(True)
            nome.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            v.addWidget(nome)
            a = label("—", "metric")
            a.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            d = label("Aguardando", "sub")
            d.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            c = Curve()
            head=QHBoxLayout()
            head.addWidget(a,1)
            gauge=Gauge() if n!="Rede" else None
            if gauge:head.addWidget(gauge)
            self.gauges.append(gauge)
            v.addLayout(head)
            v.addWidget(d)
            v.addWidget(c)
            self.metrics.append((f, a, d, c))
        fast = box(l)
        fast.addWidget(label("Acesso rápido e otimização", "section"))
        self.grid(
            fast,
            [
                "Arquivos temporários",
                "Verificar integridade",
                "Otimizar discos",
                "Buscar arquivos",
                "Modo de Jogo",
                "Inicialização",
            ],
            3,
        )
        bottom = QHBoxLayout()
        l.addLayout(bottom)
        left = box(bottom, weight=1)
        left.addWidget(label("Ferramentas administrativas", "section"))
        for n in ["Gerenciador de tarefas", "Dispositivos", "Gerenciar discos"]:
            left.addWidget(self.action(n, 5))
        right = box(bottom, weight=1)
        right.addWidget(label("Sistema", "section"))
        self.os = label("Consultando Windows…", "sub")
        self.os.setWordWrap(True)
        self.up = label("", "sub")
        self.space = label("", "sub")
        self.up.setWordWrap(True)
        self.space.setWordWrap(True)
        for x in (self.os, self.up, self.space):
            right.addWidget(x)
        right.addWidget(self.action("Hardware", 1, "blue"))

    def got_hw(self, r):
        if isinstance(r, Exception):
            self.os.setText("Dados indisponíveis")
            return
        self.hw = r
        self.os.setText(r["Windows"])

    def got_sensor(self, r):
        self.reading = False
        self.sensor = r if isinstance(r, dict) else {}

    def tick(self):
        if self.stack.currentIndex() != 0:
            return
        if self.counter % 6 == 0 and not self.reading:
            self.reading = True
            self.worker(gpu, self.got_sensor)
        self.counter += 1
        try:
            cpu = psutil.cpu_percent()
            ram = psutil.virtual_memory()
            disk = psutil.disk_usage(DRIVE + "/")
            net = psutil.net_io_counters()
            t = time.monotonic()
            dt = max(0.01, t - self.prev[0]) if self.prev else 1
            rx, tx = [
                max(0, (v - self.prev[i]) * 8e-6 / dt) if self.prev else 0
                for i, v in enumerate([net.bytes_recv, net.bytes_sent], 1)
            ]
            self.prev = (t, net.bytes_recv, net.bytes_sent)
            u = self.sensor.get("uso")
            z = self.sensor.get("zona")
            self.up.setText(
                "Atividade • "
                + str(datetime.timedelta(seconds=int(time.time() - psutil.boot_time())))
            )
            self.space.setText(
                f"{DRIVE}  {disk.free/2**30:.1f} GiB livres"
                + (f"   •   ACPI {z} °C" if z else "")
            )
            details = [
                self.hw.get("CPU", "Processador"),
                (str(self.sensor["temp"]) + " °C • " if self.sensor.get("temp") else "")
                + self.hw.get("GPU", "Motor mais ativo"),
                f"{ram.used/2**30:.1f} / {ram.total/2**30:.1f} GiB",
                DRIVE + "  •  ocupado",
                f"↑ {tx:.1f} Mbps",
            ]
            for j, v in enumerate([cpu, u, ram.percent, disk.percent, rx]):
                f, a, d, c = self.metrics[j]
                c.append(v)
                if self.gauges[j]:self.gauges[j].set_value(v)
                a.setText(
                    "N/D" if v is None else f"{v:.0f}%" if j != 4 else f"↓ {v:.1f}"
                )
                d.setToolTip(details[j])
                d.setText(
                    d.fontMetrics().elidedText(
                        details[j], Qt.ElideRight, max(60, f.width() - 28)
                    )
                )
        except Exception as e:
            self.status.setText(str(e)[:90])

    def history(self, l):
        self.table = QTableWidget(0, 3)
        t = self.table
        t.setHorizontalHeaderLabels(["Data e hora", "Operação", "Resultado"])
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.verticalHeader().hide()
        t.setShowGrid(False)
        t.setAlternatingRowColors(True)
        t.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        t.setColumnWidth(0, 180)
        t.setColumnWidth(2, 145)
        t.cellDoubleClicked.connect(
            lambda r, c: self.showtext(
                t.item(r, 1).text(), t.item(r, 1).data(Qt.UserRole)
            )
        )
        filters=QHBoxLayout()
        self.history_query=QLineEdit()
        self.history_query.setPlaceholderText("Buscar por data, operação ou resultado…")
        self.history_group=QComboBox()
        self.history_group.addItem("Todas as categorias",None)
        for idx, group in GROUPS.items():
            self.history_group.addItem(tr(PAGES[idx]),idx)
        filters.addWidget(self.history_query,1)
        filters.addWidget(self.history_group)
        l.addLayout(filters)
        self.history_query.textChanged.connect(self.filtrar_historico)
        self.history_group.currentIndexChanged.connect(self.filtrar_historico)
        l.addWidget(label("Clique duas vezes para consultar os detalhes.", "sub"))
        l.addWidget(t)
        try:
            from collections import deque

            with self.logfile.open(encoding="utf8") as file:
                for line in deque(file, 500):
                    try:
                        row = json.loads(line)
                        if (
                            isinstance(row, list)
                            and len(row) == 4
                            and all(isinstance(x, str) for x in row)
                        ):
                            self.row(row)
                    except ValueError:
                        continue
        except OSError:
            pass

    def filtrar_historico(self,*_):
        q=self.history_query.text().casefold()
        group=self.history_group.currentData()
        for i in range(self.table.rowCount()):
            items=[self.table.item(i,j) for j in range(3)]
            if any(item is None for item in items):continue
            matches=not q or q in " ".join(item.text() for item in items).casefold()
            self.table.setRowHidden(i,not(matches and (group is None or items[1].text() in GROUPS[group])))

    def row(self, row):
        t = self.table
        t.insertRow(0)
        for j, v in enumerate(row[:3]):
            cell = QTableWidgetItem(v)
            cell.setData(Qt.UserRole, row[3])
            if j == 2:
                cell.setForeground(QColor(cor_estado(v)))
            t.setItem(0, j, cell)
        if t.rowCount() > 500:
            t.removeRow(500)
        self.filtrar_historico()

    def showtext(self, name, s, export=False):
        dlg = QDialog(self)
        dlg.setWindowTitle(tr(name))
        l = QVBoxLayout(dlg)
        area = QPlainTextEdit()
        area.setReadOnly(True)
        area.setPlainText(s)
        l.addWidget(area)
        bar = box(l, True, "")

        def save():
            p, _ = QFileDialog.getSaveFileName(
                dlg, "Salvar relatório", "Armazenamento.txt" if name == "Analisar armazenamento" else "Hardware.txt", "Texto (*.txt)"
            )
            if p:
                try:
                    Path(p).write_text(s, encoding="utf-8-sig")
                except OSError as e:
                    QMessageBox.warning(dlg, "Erro", str(e))

        if (
            name == "Diagnóstico energético"
            and s.splitlines()
            and s.splitlines()[-1].lower().endswith(".html")
        ):
            dest = Path(s.splitlines()[-1])
            if dest.parent == DATA and dest.is_file():
                bar.addWidget(
                    button(
                        "Abrir relatório",
                        lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(dest))),
                    )
                )
                summary = re.findall(
                    r"(?im)^\\s*\\d+\\s+(?:erros?|avisos?|informaç(?:ão|ões)|errors?|warnings?|information)",
                    s,
                )
                if summary:
                    l.insertWidget(0, label("   •   ".join(summary), "heading"))
        bar.addWidget(button("Copiar", lambda: QApplication.clipboard().setText(s)))
        if export:
            bar.addWidget(button("Exportar TXT", save))
        bar.addStretch()
        bar.addWidget(button("Fechar", dlg.accept, style="blue"))
        dlg.resize(min(760, self.width()-40), min(530, max(260, 155 + 19 * (s.count("\n") + len(s) // 70))))
        dlg.exec()

    def confirm(self, s, acao="Continuar"):
        return confirmar(self, s, acao)

    def buscar(self):
        registros = [(PAGES[i], n, n, DICAS[n]) for i, grupo in GROUPS.items() for n in grupo]
        anterior = self.favoritos.copy()
        dlg = Seletor(self, "Ferramentas e favoritos", registros, favoritos=self.favoritos)
        aceito = dlg.exec()
        if anterior != self.favoritos:
            try:
                salvar_favoritos(self.arquivo_favoritos, self.favoritos)
            except OSError:
                QMessageBox.warning(self, "WinOptimus", "Favoritos alterados apenas nesta sessão.")
        if aceito and dlg.escolha:
            self.start(dlg.escolha)
        dlg.deleteLater()

    def catalogo(self, name, rows):
        instalados = {r[1].casefold() for r in rows}
        registros = []
        for grupo, apps in CATALOGO.items():
            for titulo, ident in apps.items():
                suffix = "  •  Instalado" if ident.casefold() in instalados else ""
                registros.append((grupo, titulo + suffix, ident, ident))
        extras=[(grupo,titulo+("  •  Instalado" if ident.casefold() in instalados else ""),ident,ident)
                for grupo,apps in CATALOGO_EXTRA.items() for titulo,ident in apps.items()]
        dlg = Seletor(self, "Instalar aplicativos", registros, pacotes=True, mais=extras)
        if not rows:
            dlg.setWindowTitle("Instalar aplicativos • inventário indisponível")
        if dlg.exec():
            term = dlg.consulta
            ids = dlg.selecionados()
            if term:
                self.dispatch(name, "packages:install", lambda: package_rows("search", term))
            elif ids:
                self.revisar_fila(name, "install", ids)
        dlg.deleteLater()

    def mostrar_etapa(self, indice, total, nome):
        if not self.busy or self.pending[1] not in ("fila","sequencia"):
            return
        barra = self.progress.findChild(QProgressBar)
        barra.setRange(0, total)
        barra.setValue(indice)
        barra.setTextVisible(True)
        barra.setFormat("%v de %m etapas")
        self.etapa.setText(f"Etapa {indice+1} de {total} • {nome}")
        if self.pending[1]=="sequencia":
            for k,(line,title) in enumerate(self.etapas_ui):
                prefix="✓" if k<indice else "●" if k==indice else "○"
                line.setText(prefix+"  "+title)
                line.setStyleSheet("color:"+("#82d9bb" if k<indice else "#91bdf9" if k==indice else "#929eae"))
        self.status.setText(f"Etapa {indice+1} de {total} • {nome[:40]}")
        if indice + 1 == total and self.pending[1]=="fila":
            self.parar.setEnabled(False)

    def revisar_fila(self, name, modo, ids):
        itens = list(dict.fromkeys(ids))
        if not itens:
            return
        verbo = {"install": "Instalar", "upgrade": "Atualizar", "uninstall": "Desinstalar", "verificar": "Verificar sem reparar"}[modo]
        if not self.confirm(f"{verbo} em sequência ({len(itens)})?\n\n" + "\n".join(itens)):
            return
        cancelar = Event()
        def executar():
            if modo == "verificar":
                return verificar_lote(itens, cancelar, self.andamento.emit)
            if modo == "uninstall":
                return executar_fila(itens, residuos.desinstalar, cancelar, self.andamento.emit)
            return package_batch(modo, itens, cancelar, self.andamento.emit)
        self.dispatch(name, "fila", executar)
        self.etapa = label("Preparando operações…")
        self.etapa.setWordWrap(True)
        self.progress.layout().insertWidget(1, self.etapa)
        self.parar = button("Parar após a etapa atual", cancelar.set)
        self.parar.clicked.connect(lambda: self.parar.setEnabled(False))
        self.parar.clicked.connect(lambda: self.parar.setText("Parada solicitada"))
        self.parar.setVisible(len(itens) > 1)
        self.progress.layout().addWidget(self.parar)

    def selecionar_operacoes(self, name, modo, registros):
        dlg = Seletor(self, name, registros, pacotes=True, remoto=False, app_icons=modo!="verificar")
        if dlg.exec():
            self.revisar_fila(name, modo, dlg.selecionados())
        dlg.deleteLater()

    def start(self, name):
        cmd = ACTIONS[name]
        if cmd == "mrt.exe" and not (SYS / cmd).is_file():
            self.showtext(name, "O MRT não está disponível neste Windows. Consulte a ferramenta Segurança para abrir o Microsoft Defender.")
            return
        if (
            cmd.endswith((".msc", ".cpl", ".exe"))
            and not cmd.startswith(("!", "$"))
            and cmd != "mdsched.exe"
            or cmd.startswith(("ms-settings:", "windowsdefender:"))
            or cmd in ("temp", "wtemp", "prefetch", "tools", "root", "data")
        ):
            try:
                result = launch(cmd)
            except Exception as exc:
                result = exc
            self.complete(name, result)
            return
        if cmd == "info" and self.hw and "Consulta parcial" not in self.hw:
            self.details(self.hw)
            return
        if self.busy:
            self.status.setText("Aguarde o fim de " + self.pending[0])
            self.progress.show()
            self.progress.raise_()
            return
        if cmd in ("buscar_arquivos", "arquivos_bloqueados"):
            if cmd == "buscar_arquivos":
                from buscar_arquivos import TelaBusca as Tela
            else:
                from arquivos_bloqueados import TelaBloqueios as Tela
            dlg=Tela(self)
            dlg.exec()
            dlg.deleteLater()
            return
        if cmd in ("privacidade_windows", "apps_nativos"):
            if cmd == "privacidade_windows":
                from privacidade_windows import TelaPrivacidade as Tela
            else:
                from apps_nativos import TelaAppsNativos as Tela
            dlg = Tela(self)
            dlg.exec()
            dlg.deleteLater()
            return
        if cmd == "politicas":
            from politicas import TelaPoliticas
            dlg = TelaPoliticas(self)
            dlg.exec()
            dlg.deleteLater()
            return
        if cmd == "cache_store":
            if self.confirm("Feche a Microsoft Store antes de continuar. Remover somente os arquivos de cache local da Store, sem abrir ou redefinir o aplicativo?"):
                self.dispatch(name, "", limpeza.cache_store)
            return
        if cmd == "registro":
            if self.iniciar_registro(name):
                self.dispatch(name, "registro", registro.analisar)
            return
        if cmd == "winsat":
            dlg = TelaDesempenho(self)
            dlg.exec()
            dlg.deleteLater()
            return
        if cmd == "explorer":
            if self.confirm("Reiniciar o Explorer? Salve o trabalho e interrompa operações de cópia antes de continuar. As janelas do Explorer poderão fechar."):
                self.dispatch(name, "", manutencao.explorer_reparar)
            return
        if cmd == "icones":
            self.dispatch(name, "", manutencao.atualizar_icones)
            return
        if cmd == "wifi":
            self.dispatch(name, "wifi-list", manutencao.wifi_lista)
            return
        if cmd == "programas":
            self.dispatch(name, "programas", manutencao.programas)
            return
        if cmd == "uninstall":
            self.dispatch(name, "packages:uninstall", lambda: package_rows("list"))
            return
        if cmd == "residuos":
            self.dispatch(name, "residuos", residuos.analisar_detalhado)
            return
        if cmd == "midia":
            midia(self)
            return
        if cmd == "tor":
            from privacidade import abrir_tor
            abrir_tor(self)
            return
        if cmd == "winfr":
            recuperar(self)
            return
        if cmd == "limpeza_seletiva":
            self.dispatch(name, "previa_limpeza", limpeza.analisar)
            return
        if cmd == "fila":
            self.selecionar_operacoes(name, "verificar",
                [("Diagnóstico", n, n, DICAS[n]) for n in VERIFICACOES])
            return
        if cmd == "qr":
            gerar_qr(self)
            return
        if cmd == "armazenamento":
            opcoes = {}
            for part in psutil.disk_partitions(all=False):
                try:
                    u = psutil.disk_usage(part.mountpoint)
                except OSError:
                    continue
                opcoes[f"{part.mountpoint} • {part.fstype} • {u.free/2**30:.1f} GiB livres de {u.total/2**30:.1f} GiB"] = part.mountpoint
            escolha, ok = QInputDialog.getItem(self, name, "Escolha uma unidade ou uma pasta específica:", [*opcoes, "Selecionar pasta específica…"], 0, False)
            if not ok:
                return
            pasta = opcoes.get(escolha) or QFileDialog.getExistingDirectory(self, "Escolha a pasta a analisar")
            if not pasta:
                return
            limite, ok = QInputDialog.getInt(self, name, "Arquivos grandes a partir de (MiB)", 100, 1, 1000000)
            if not ok:
                return
            escolha = QMessageBox.question(self, name,
                "Procurar também arquivos duplicados? A leitura pode demorar.",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.No)
            if escolha == QMessageBox.Cancel:
                return
            cancelar = Event()
            self.dispatch(name, "pastas", lambda: analisar_pasta(
                pasta, limite * 1048576, escolha == QMessageBox.Yes, cancelar))
            self.progress.layout().addWidget(button("Cancelar análise", cancelar.set))
            return
        if cmd == "discos":
            exe = ferramentas_ext.obter(self, "smart", confirmar_execucao=True)
            # Cancelar a ferramenta opcional preserva o diagnóstico nativo.
            self.dispatch(name, "discos", lambda: smart.diagnostico(exe))
            return
        if cmd == "$Start-MpScan -ScanType QuickScan":
            if self.confirm("Iniciar a verificação rápida do Microsoft Defender?"):
                self.dispatch(name, "", verificar_defender)
            return
        if cmd == "diagnostico_rede":
            self.dispatch(name, "", diagnosticar_rede)
            return
        if cmd in ("integridade_windows","reparar_windows"):
            reparar=cmd=="reparar_windows"
            if reparar and not self.confirm("Reparar a imagem do Windows com DISM e, após sua conclusão, executar o SFC? Pode usar o Windows Update.","Iniciar reparação"):
                return
            self.dispatch(name,"sequencia",lambda: integridade_windows(reparar,self.andamento.emit))
            self.etapa=label("Preparando operações…","sub")
            self.progress.layout().insertWidget(2,self.etapa)
            self.etapas_ui=[]
            for title in (("Reparar imagem do Windows","Reparar arquivos protegidos") if reparar else ("Verificar imagem do Windows","Verificar arquivos protegidos")):
                line=label("○  "+title,"sub")
                self.etapas_ui.append((line,title))
                self.progress.layout().insertWidget(self.progress.layout().count()-2,line)
            return
        if cmd == "componentes":
            self.dispatch(name,"componentes",analisar_componentes)
            return
        if cmd == "reparar_disco":
            if self.confirm(f"Corrigir erros na unidade {DRIVE}? Salve seu trabalho. O Windows poderá solicitar o agendamento para a próxima reinicialização. A confirmação do agendamento será feita no console.","Reparar disco"):
                try:
                    sp.Popen([str(SYS/"chkdsk.exe"),DRIVE,"/f"],cwd=SYS,creationflags=sp.CREATE_NEW_CONSOLE)
                    self.complete(name,("Solicitado","Confira a janela do CHKDSK."))
                except OSError as exc:self.complete(name,exc)
            return
        if cmd == "recuperacao_windows":
            if self.confirm("Reiniciar agora nas opções avançadas do Windows? Salve todos os documentos e feche os aplicativos antes de continuar.","Reiniciar"):
                self.dispatch(name,"",lambda: launch("!shutdown.exe /r /o /t 0"))
            return
        if cmd == "advanced":
            self.dispatch(name, cmd, advanced)
            return
        if cmd == "hibernate":
            choice, ok = QInputDialog.getItem(
                self, name, "Hibernação", ["Ativar", "Desativar"], 0, False
            )
            if not ok or not self.confirm(
                choice + " a hibernação? Desativar também afeta a Inicialização Rápida."
            ):
                return
            cmd = "!powercfg.exe /h " + ("on" if choice == "Ativar" else "off")
        if cmd in ("list", "install", "upgrade", "search"):
            if cmd == "list":
                self.dispatch(name, "", lambda: package("list", ""))
                return
            term = ""
            if cmd in ("install", "search"):
                self.dispatch(name, "catalogo", lambda: package_rows("list"))
                return
            query = "upgrade" if cmd == "upgrade" else "search"
            self.dispatch(name, "packages:" + ("upgrade" if cmd == "upgrade" else "install"), lambda: package_rows(query, term.strip()))
            return
        if cmd in ("power", "info"):
            self.dispatch(
                name,
                cmd,
                {
                    "power": lambda: run([SYS / "powercfg.exe", "/list"]),
                    "info": inventory,
                }[cmd],
            )
            return
        if cmd in ("ping", "tracert"):
            host, ok = QInputDialog.getText(self, name, "Nome do host ou endereço IP")
            if not ok:
                return
            if not re.fullmatch(r"[A-Za-z0-9:][A-Za-z0-9.:-]{0,252}", host):
                QMessageBox.warning(self, "WinOptimus", "Endereço inválido.")
                return
            cmd = "!" + cmd + ".exe " + host
        if cmd == "shutdown":
            n, ok = QInputDialog.getInt(self, name, "Minutos até desligar", 30, 1, 1440)
            if not ok or not self.confirm(
                f"Desligar em {n} minutos? O Windows poderá fechar programas e perder trabalho não salvo."
            ):
                return
            cmd = f"!shutdown.exe /s /t {n*60}"
        if cmd in ("chip", "directx"):
            file = ferramentas_ext.obter(self, cmd, confirmar_execucao=True)
            if file is None:
                return
            folder = file.parent
            def external():
                sp.Popen([file], cwd=folder)
                return "Iniciado", str(file)

            self.dispatch(name, "", external)
            return
        warnings = {
            "restore": "Verificar novamente e reparar somente se a imagem for reparável? Pode usar Windows Update.",
            "Reparar SFC": "Verificar e reparar arquivos protegidos do Windows?",
            "Esvaziar lixeira": "Excluir permanentemente todo o conteúdo da Lixeira de todas as unidades?",
            "Ponto de restauração": "Solicitar um novo ponto? O Windows pode limitar a frequência. Confira a data retornada.",
            "Memória RAM": "Abrir o diagnóstico? Salve tudo antes de aceitar a reinicialização.",
            "Limpar cache DNS": "Limpar as entradas DNS armazenadas?",
            "Verificação rápida": "Iniciar a verificação rápida do Defender?",
            "Cancelar desligamento": "Cancelar o desligamento pendente?",
        }
        warning = warnings.get(cmd, warnings.get(name))
        if warning and not self.confirm(warning):
            return
        self.dispatch(name, "", lambda: launch(cmd))

    def dispatch(self, name, mode, fn):
        self.busy = True
        self.status.hide()
        self.status.setText(name + " • Em andamento…")
        self.progress = QDialog(self)
        self.progress.setWindowTitle(tr(name))
        self.atividade.show()
        layout = QVBoxLayout(self.progress)
        self.progress.setMinimumWidth(460)
        layout.setContentsMargins(20,18,20,18)
        layout.setSpacing(12)
        layout.addWidget(label(name,"heading"))
        description = label(DICAS.get(name, "Processando…"))
        description.setWordWrap(True)
        layout.addWidget(description)
        indicator = QProgressBar()
        indicator.setRange(0, 0)
        indicator.setTextVisible(False)
        layout.addWidget(indicator)
        layout.addWidget(
            label(
                "Em andamento • "
                + (
                    "cerca de 60 segundos"
                    if name == "Diagnóstico energético"
                    else "aguarde a conclusão"
                ),
                "sub",
            )
        )
        layout.addWidget(button("Ocultar", self.progress.hide))
        elapsed = label("Tempo decorrido: 00:00", "sub")
        layout.addWidget(elapsed)
        inicio = time.monotonic()
        timer = QTimer(self.progress)
        timer.timeout.connect(lambda: elapsed.setText("Tempo decorrido: " + time.strftime("%M:%S",time.gmtime(time.monotonic()-inicio))))
        timer.start(1000)
        self.progress.show()
        self.pending = (name, mode)
        self.worker(fn, self.handle)

    def handle(self, r):
        name, mode = self.pending
        self.busy = False
        self.progress.close()
        self.progress.deleteLater()
        self.progress = None
        self.atividade.hide()
        self.status.setText("Pronto")
        if mode in ("wifi-list", "wifi-secret"):
            if isinstance(r, Exception):
                self.showtext(name, "Não foi possível consultar os perfis nesta conta.")
                return
            self.showtext(name, r)
            if mode == "wifi-list":
                perfil, ok = QInputDialog.getText(self, name, "Nome exato do perfil Wi-Fi:")
                if ok and perfil.strip() and self.confirm("Exibir a senha salva deste perfil nesta tela? Ela não será gravada no histórico."):
                    self.dispatch(name, "wifi-secret", lambda: manutencao.wifi_perfil(perfil.strip()))
            return
        if mode == "componentes" and not isinstance(r,Exception):
            recomendado,raw=r
            if recomendado=="yes":
                self.complete(name,("Análise concluída","O DISM recomenda limpar componentes antigos."),detalhes=raw)
                if self.confirm("Remover componentes substituídos conforme recomendação do Windows? A operação pode demorar.","Iniciar limpeza"):
                    self.dispatch(name,"",limpar_componentes)
            else:
                self.complete(name,("Sem necessidade" if recomendado=="no" else "Inconclusivo","Limpeza não iniciada."),detalhes=raw)
            return
        if mode == "registro" and not isinstance(r, Exception):
            entradas, total, falhas = r
            if not self.resumo_registro(name, len(entradas), total, falhas):
                return
            dlg = Seletor(self, f"{name} • {len(entradas)} de {total} referências", [
                (e.categoria, e.chave.rsplit("\\",1)[-1]+" "+e.nome, str(i), e.chave+" • "+e.valor)
                for i,e in enumerate(entradas)], pacotes=True, remoto=False)
            itens = [entradas[int(i)] for i in dlg.selecionados()] if dlg.exec() else []
            dlg.deleteLater()
            if itens and self.confirm("Excluir permanentemente as referências selecionadas? Sem backup.\n\n" + "\n".join(e.chave+" "+e.nome for e in itens)):
                self.dispatch(name, "", lambda: registro.corrigir(itens))
            return
        if mode == "residuos" and not isinstance(r, Exception):
            itens, evidencias, *tamanhos = r
            dlg=residuos.PreviaResiduos(self,itens,evidencias,tamanhos[0] if tamanhos else None)
            escolhidos=dlg.selecionados() if dlg.exec() else []
            identidades=dlg.identidades
            dlg.deleteLater()
            if escolhidos and self.confirm("Mover as pastas selecionadas para a Lixeira? Revise se contêm dados que deseja manter.\n\n"+"\n".join(str(p) for _,p in escolhidos)):
                self.dispatch(name, "", lambda: residuos.remover(escolhidos,identidades))
            return
        if mode == "discos" and not isinstance(r, Exception):
            nativos, detalhes_smart = r
            if not nativos and not detalhes_smart:
                self.showtext(name, "Nenhum disco identificado.")
            else:
                self.mostrar_cartoes(name, detalhes_smart + nativos)
            return
        if mode == "programas" and not isinstance(r, Exception):
            if not r:
                self.showtext(name, "Nenhum programa registrado encontrado.")
                return
            dlg = Seletor(self, name, manutencao.registros_programas(r), remoto=False, app_icons=True)
            dlg.abrir.setText("Abrir desinstalador do Windows")
            if dlg.exec():
                self.complete(name, launch("appwiz.cpl"))
            dlg.deleteLater()
            return
        if mode == "catalogo":
            self.catalogo(name, [] if isinstance(r, Exception) else r)
            return
        if mode == "previa_limpeza":
            if isinstance(r, Exception):
                self.showtext(name, "Não foi possível consultar o perfil local. Nenhum arquivo foi alterado.")
                return
            arquivos, falhas = r
            dlg = limpeza.Previa(self, arquivos, falhas)
            itens = dlg.selecionados() if dlg.exec() else []
            dlg.deleteLater()
            if itens:
                total = limpeza.tamanho(sum(a.tamanho for a in itens))
                if self.confirm(f"Excluir permanentemente {len(itens)} arquivo(s) ({total}) sem passar pela Lixeira?"
                                + "\n\n" + "\n".join(str(a.caminho) for a in itens), acao="Excluir permanentemente"):
                    self.dispatch(name, "limpeza_final", lambda: limpeza.limpar(itens))
            return
        if mode == "limpeza_final" and isinstance(r, Exception):
            r = RuntimeError("Limpeza interrompida. Repita a análise para conferir o estado dos arquivos.")
        if isinstance(r, Exception):
            self.complete(name, r)
            return
        if mode == "fila":
            estado, texto = r
            resumo = texto.split("\n\n", 1)[0]
            self.complete(name, (estado, resumo), detalhes=texto, registrar_detalhes=False)
            if name == "Desinstalar com WinGet" and self.confirm("Analisar os resíduos dos aplicativos desinstalados?"):
                self.dispatch(name, "residuos", residuos.analisar_detalhado)
            return
        if mode == "pastas":
            self.showtext(name, r, export=True)
            return
        if mode == "info":
            self.got_hw(r)
            self.details(r)
            return
        if mode.startswith("packages:"):
            if not r:
                self.showtext(name, "Nenhum pacote selecionável encontrado. Tente outro nome ou confira o WinGet.")
                return
            registros = [("WinGet", f[0] + "  •  " + f[2] + (" → " + f[3] if mode == "packages:upgrade" and len(f)>3 else ""), f[1], "Identificador: " + f[1] + "\n" + " • ".join(f[2:])) for f in r]
            self.selecionar_operacoes(name, mode.split(":")[1], registros)
            return
        if mode == "power":
            items = plans(r)
            if not items:
                self.complete(name, RuntimeError("Não foi possível listar os planos."))
                return
            options = [n + (" • ativo" if a else "") for g, n, a in items]
            current = next((i for i, x in enumerate(items) if x[2]), 0)
            dlg = QDialog(self)
            dlg.setWindowTitle(tr(name))
            layout = QVBoxLayout(dlg)
            combo = QComboBox()
            combo.addItems(options)
            combo.setCurrentIndex(current)
            layout.addWidget(combo)
            layout.addWidget(
                button(
                    "Ajustes avançados", lambda: launch("control.exe powercfg.cpl,,1")
                )
            )
            layout.addWidget(button("Aplicar", dlg.accept, style="blue"))
            layout.addWidget(button("Cancelar", dlg.reject))
            if dlg.exec():
                guid, title, _ = items[combo.currentIndex()]
                self.dispatch(name, "", lambda: activate(guid, title))
            return
        if mode == "advanced":
            items = [
                x
                for x in r
                if x.get("value")
                and (
                    any(x["choices"])
                    or (x.get("min") is not None and x.get("max") is not None)
                )
            ]
            if not items:
                self.showtext(
                    name, "O driver não informou opções compatíveis para edição."
                )
                return
            options = [f"{x['adapter']} • {x['label']} ({x['value']})" for x in items]
            opt, ok = QInputDialog.getItem(
                self, name, "Adaptador e configuração atual", options, 0, False
            )
            if not ok:
                return
            item = items[options.index(opt)]
            choices = [v for v in item["choices"] if v]
            if choices:
                value, ok = QInputDialog.getItem(
                    self,
                    name,
                    item["label"],
                    choices,
                    choices.index(item["value"]) if item["value"] in choices else 0,
                    False,
                )
            else:
                low, high, step = (
                    int(item["min"]),
                    int(item["max"]),
                    int(item["step"] or 1),
                )
                value, ok = QInputDialog.getInt(
                    self, name, item["label"], int(item["value"]), low, high, step
                )
                if (value - low) % step:
                    self.showtext(name, "Incremento inválido.")
                    return
                value = str(value)
            if (
                ok
                and value != str(item["value"])
                and self.confirm(
                    opt
                    + " → "
                    + value
                    + "? O adaptador pode reiniciar e desconectar a rede."
                )
            ):
                self.dispatch(name, "", lambda: change_net(item, value))
            return
        self.complete(name, r)

    def iniciar_registro(self, nome):
        dlg = QDialog(self)
        dlg.setWindowTitle(tr(nome))
        layout = QVBoxLayout(dlg)
        layout.addWidget(label("Analisar registro do Windows", "heading"))
        info = label("Verifica referências de aplicativos, inicialização e desinstaladores. Nenhuma referência será removida sem sua confirmação.", "sub")
        info.setWordWrap(True); layout.addWidget(info)
        footer = QHBoxLayout(); footer.addStretch()
        footer.addWidget(button("Fechar", dlg.reject))
        footer.addWidget(button("Iniciar análise", dlg.accept, style="blue"))
        layout.addLayout(footer)
        dlg.resize(460, dlg.sizeHint().height())
        iniciar = dlg.exec() == QDialog.Accepted
        dlg.deleteLater()
        return iniciar

    def resumo_registro(self, nome, invalidas, total, falhas):
        dlg = QDialog(self)
        dlg.setWindowTitle(tr(nome))
        layout = QVBoxLayout(dlg)
        layout.addWidget(label("Resultado da análise do registro", "heading"))
        layout.addWidget(label("Análise concluída em " + datetime.datetime.now().strftime("%d/%m/%Y às %H:%M:%S"), "sub"))
        if falhas:
            state, mensagem = "warning", "Análise parcial: algumas referências não puderam ser lidas."
        elif invalidas:
            state, mensagem = "warning", "Foram encontradas referências para revisão."
        else:
            state, mensagem = "success", "Nenhuma referência inválida encontrada nos critérios examinados."
        if not total and not invalidas:
            state, mensagem = "warning", "Nenhuma referência pôde ser examinada."
        resumo = label(mensagem, state); resumo.setWordWrap(True); layout.addWidget(resumo)
        row = QHBoxLayout(); layout.addLayout(row)
        for titulo, valor, estilo in (("Examinadas", total, "metric"), ("Possíveis erros", invalidas, "warning" if invalidas else "success"), ("Falhas de leitura", falhas, "warning" if falhas else "success")):
            card = box(row); card.addWidget(label(titulo, "sub")); card.addWidget(label(str(valor), estilo))
        nota = label("Escopo: caminhos de aplicativos, inicialização e desinstaladores. Nenhuma alteração foi feita.", "sub")
        nota.setWordWrap(True); layout.addWidget(nota)
        footer = QHBoxLayout(); footer.addStretch()
        if invalidas:
            footer.addWidget(button("Revisar referências", dlg.accept, style="blue"))
        footer.addWidget(button("Fechar", dlg.reject)); layout.addLayout(footer)
        dlg.resize(460, dlg.sizeHint().height())
        revisar = dlg.exec() == QDialog.Accepted and bool(invalidas)
        dlg.deleteLater()
        return revisar

    def hardware_detalhes(self, componente):
        dlg = TelaHardware(self, componente)
        dlg.exec()
        dlg.deleteLater()

    def mostrar_cartoes(self,nome,cartoes):
        dlg=QDialog(self)
        dlg.setWindowTitle(tr(nome))
        layout=QVBoxLayout(dlg)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        content=QWidget()
        hardware = nome == "Hardware"
        if hardware:
            header=QHBoxLayout()
            header.addWidget(label("Hardware","heading"))
            header.addStretch()
            header.addWidget(button("Ver detalhes completos",lambda: self.hardware_detalhes("Processador"),style="blue"))
            layout.addLayout(header)
        cards=QGridLayout(content) if hardware else QVBoxLayout(content)
        texto=[]
        for idx,(titulo, campos) in enumerate(cartoes):
            if hardware:
                frame=QFrame(); frame.setObjectName("card")
                card=QVBoxLayout(frame); card.setContentsMargins(13,11,13,11); card.setSpacing(7)
                cards.addWidget(frame,idx//2,idx%2)
            else:
                card=box(cards)
            h=label(titulo,"heading")
            h.setWordWrap(True)
            card.addWidget(h)
            texto.append(titulo)
            for k,v in campos.items():
                linha=QHBoxLayout()
                a=label(k,"sub"); a.setWordWrap(True)
                b=label(str(v)); b.setWordWrap(True); b.setTextInteractionFlags(Qt.TextSelectableByMouse)
                linha.addWidget(a,1); linha.addWidget(b,2)
                card.addLayout(linha)
                texto.append(f"{k}: {v}")
        if hardware:
            cards.setRowStretch((len(cartoes)+1)//2,1)
        else:
            cards.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll)
        rodape=QHBoxLayout()
        rodape.addWidget(button("Copiar",lambda: QApplication.clipboard().setText("\n".join(texto))))
        def salvar():
            p,_=QFileDialog.getSaveFileName(dlg,"Salvar relatório",nome+".txt","Texto (*.txt)")
            if p:
                try: Path(p).write_text("\n".join(texto),encoding="utf-8-sig")
                except OSError as e: QMessageBox.warning(dlg,"Erro",str(e))
        rodape.addWidget(button("Exportar TXT",salvar))
        rodape.addStretch()
        rodape.addWidget(button("Fechar",dlg.accept,style="blue"))
        layout.addLayout(rodape)
        dlg.resize(min(1050 if hardware else 760,self.width()-40),min(590,self.height()-40))
        dlg.exec()
        dlg.deleteLater()

    def details(self, r):
        titulos={"CPU":"Processador","GPU":"Placa de vídeo","RAM":"Memória RAM","Windows":"Sistema operacional"}
        campos = {"Windows": ("Edição", "Arquitetura", "Versão"),
                  "CPU": ("Modelo", "Núcleos", "Processadores lógicos", "Frequência máxima")}
        cartoes = []
        for k, v in r.items():
            valor = str(v).replace("\\n", "\n")
            partes = valor.split(" | ")
            if k in campos and len(partes) == len(campos[k]):
                info = dict(zip(campos[k], partes))
            elif k == "GPU":
                info = {}
                placas = re.split(r", (?=[^,]+ \| driver )", valor)
                for idx, placa in enumerate(placas, 1):
                    modelo, sep, driver = placa.partition(" | driver ")
                    info[f"Adaptador {idx}"] = modelo
                    if sep: info[f"Driver {idx}"] = driver
            elif k in ("RAM", "Discos", "Rede"):
                prefixo = {"RAM":"Módulo", "Discos":"Unidade", "Rede":"Adaptador"}[k]
                info = {f"{prefixo} {i+1}": v for i,v in enumerate(valor.split(", "))}
            else:
                info = {"Informações": valor}
            cartoes.append((titulos.get(k,k), info))
        self.mostrar_cartoes("Hardware", cartoes)

    def complete(self, name, result, detalhes=None, registrar_detalhes=True):
        state, msg = ("Erro", str(result)) if isinstance(result, Exception) else result
        row = [time.strftime("%d/%m/%Y %H:%M:%S"), name, state, (msg + ("\n\n"+str(detalhes) if detalhes and registrar_detalhes else ""))[:4000] or state]
        self.row(row)
        self.status.setText(name + " • " + state)
        self.status.setStyleSheet("color:" + cor_estado(state))
        self.status.show()
        QTimer.singleShot(7000,lambda current=self.status.text(): self.status.hide() if not self.busy and self.status.text()==current else None)
        try:
            DATA.mkdir(exist_ok=True)
            with self.logfile.open("a", encoding="utf8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError:
            QMessageBox.warning(self,"WinOptimus","Não foi possível salvar o histórico. O resultado permanece nesta sessão.")
        if state not in ("Solicitado", "Iniciado"):
            from visual import resultado
            if name == "Esvaziar lixeira" and state == "Executado" and not msg:
                msg = "A lixeira foi esvaziada."
            if detalhes or len(msg) <= 350:
                resultado(self, tr(name), state, msg or "Operação concluída pelo Windows.", detalhes)
            else:
                self.showtext(name, msg)


if __name__ == "__main__":
    admin()
    if len(sys.argv) == 8 and sys.argv[1] == "--apply-incremental":
        from aplicar_incremental import apply
        sys.exit(apply(sys.argv[2:]))
    app = QApplication(sys.argv)
    # Impede instalação/atualização concorrente e duas instâncias ativas.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel.CreateMutexW.restype = ctypes.c_void_p
    ctypes.set_last_error(0)
    app_mutex = kernel.CreateMutexW(None, False, APP_MUTEX)
    if not app_mutex or ctypes.get_last_error() == 183:
        QMessageBox.information(None, "WinOptimus", "O WinOptimus já está aberto ou não pôde iniciar.")
        sys.exit(1)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    qt_translator = QTranslator()
    if qt_translator.load(QLocale.system(), "qtbase", "_", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(qt_translator)
    win = Window()
    screen = app.primaryScreen().availableGeometry()
    win.resize(min(1280, screen.width() - 20), min(720, screen.height() - 50))
    win.show()
    if len(sys.argv) == 4 and sys.argv[1] == "--update-probe":
        from aplicar_incremental import probe
        probe(win, app, sys.argv[2], sys.argv[3])
    sys.exit(app.exec())

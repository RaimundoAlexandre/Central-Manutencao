"""Painel inicial, gráficos e métricas de monitoramento."""
import datetime
import time
import psutil
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QSizePolicy, QVBoxLayout
from componentes import Curve, Gauge, box, label
from sistema import DRIVE, gpu

# Cria os cartões e guarda referências aos widgets atualizados posteriormente.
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

# Aplica os dados de inventário recebidos do worker.
def got_hw(self, r):
    if isinstance(r, Exception):
        self.os.setText("Dados indisponíveis")
        return
    self.hw = r
    self.os.setText(r["Windows"])

# Atualiza a amostra dos sensores após consulta em segundo plano.
def got_sensor(self, r):
    self.reading = False
    self.sensor = r if isinstance(r, dict) else {}

# Atualiza métricas e limita consultas mais caras para evitar sobreposição.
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

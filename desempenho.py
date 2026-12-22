"""Avaliação nativa WinSAT sob demanda, sem alterar ajustes do sistema."""
import datetime as dt
import json
import math
import xml.etree.ElementTree as ET
from sistema import SYS, DATA, run
from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
    QFrame, QPushButton, QProgressBar, QComboBox)
from visual import texto, confirmar
from idioma import tr

COMPONENTES = {"CpuScore": "Processador", "MemoryScore": "Memória RAM",
               "GraphicsScore": "Gráficos", "DiskScore": "Disco do sistema"}
METRICAS = {"CPUMetrics/CompressionMetric": ("CpuScore", "Compressão"),
            "MemoryMetrics/Bandwidth": ("MemoryScore", "Taxa de transferência"),
            "DiskMetrics/AvgThroughput": ("DiskScore", "Leitura sequencial")}

def numero(valor):
    try:
        n = float(valor)
        return n if math.isfinite(n) and n > 0 else None
    except (TypeError, ValueError):
        return None

def interpretar(path):
    root = ET.parse(path).getroot()
    if root.find("IsFormal") is None:
        raise ValueError("O resultado não é uma avaliação completa.")
    scores = {k: numero(root.findtext("WinSPR/" + k))
              for k in ("SystemScore", *COMPONENTES)}
    scores = {k: v for k, v in scores.items() if v is not None and v <= 9.9}
    if not scores.get("SystemScore") or not all(k in scores for k in ("CpuScore","MemoryScore","DiskScore")):
        raise ValueError("O Windows não retornou pontuações suficientes.")
    metrics = {}
    for key, (component, label) in METRICAS.items():
        node = root.find("Metrics/" + key)
        if node is not None and numero(node.text) and node.get("units"):
            metrics[component] = f"{label}: {float(node.text):,.1f} {node.get('units')}"
    return {"data": dt.datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
            "scores": scores, "metrics": metrics}

def historico():
    try:
        rows = json.loads((DATA / "desempenho.json").read_text(encoding="utf-8"))
        return [r for r in rows if isinstance(r, dict) and isinstance(r.get("scores"), dict)
                and isinstance(r.get("metrics"), dict) and isinstance(r.get("data"), str)][-30:]
    except (ValueError, OSError, TypeError):
        return []

def avaliar():
    exe = SYS / "winsat.exe"
    if not exe.is_file():
        raise RuntimeError("WinSAT indisponível nesta edição do Windows.")
    store = SYS.parent / "Performance/WinSAT/DataStore"
    def arquivos():
        return {p: (p.stat().st_mtime_ns, p.stat().st_size)
                for p in store.glob("*Formal.Assessment*.WinSAT.xml") if p.is_file()}
    before = arquivos()
    run([exe, "formal", "-restart", "clean"], timeout=900)
    candidates = sorted((p for p, signature in arquivos().items() if before.get(p) != signature),
                        key=lambda p:p.stat().st_mtime_ns, reverse=True)
    row = None
    for p in candidates:
        try:
            row = interpretar(p)
            break
        except (ET.ParseError, ValueError, OSError):
            continue
    if row is None:
        raise RuntimeError("Nenhum novo resultado válido foi criado pelo Windows. Conecte o computador à energia e tente novamente.")
    rows = historico() + [row]
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        dest = DATA / "desempenho.json"
        temp = dest.with_suffix(".tmp")
        temp.write_text(json.dumps(rows[-30:], ensure_ascii=False), encoding="utf-8")
        temp.replace(dest)
    except OSError:
        row["aviso"] = "Resultado disponível, mas não foi possível salvar o histórico."
    return row

class Tarefa(QThread):
    resultado = Signal(object)
    def __init__(self, fn, parent):
        super().__init__(parent)
        self.fn = fn
    def run(self):
        try:
            result = self.fn()
        except Exception as exc:
            result = exc
        self.resultado.emit(result)

class TelaDesempenho(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(tr("Avaliar desempenho do computador"))
        self.resize(620, 480)
        self.job = None
        self.rows = historico()
        layout = QVBoxLayout(self)
        layout.addWidget(texto("Índice de desempenho do Windows", "heading"))
        layout.addWidget(texto("Avaliação nativa WinSAT • escala histórica até 9,9; não é um benchmark de jogos modernos.", "sub"))
        self.score = texto("— / 9,9", "metric")
        layout.addWidget(self.score, 0, Qt.AlignHCenter)
        self.cards = {}
        grid = QGridLayout()
        for i, (key, name) in enumerate(COMPONENTES.items()):
            frame = QFrame(); frame.setObjectName("card")
            card = QVBoxLayout(frame)
            card.addWidget(texto(name, "section"))
            score = texto("—", "metric"); metric = texto("Sem avaliação", "sub")
            card.addWidget(score); card.addWidget(metric)
            grid.addWidget(frame, i//2, i%2)
            self.cards[key] = (score, metric)
        layout.addLayout(grid)
        layout.addWidget(texto("Desempenho 3D em jogos: não medido pelo WinSAT moderno.", "sub"))
        self.status = texto("Nenhuma avaliação salva.", "sub"); layout.addWidget(self.status)
        self.progress = QProgressBar(); self.progress.setRange(0,0); self.progress.hide(); layout.addWidget(self.progress)
        bar = QHBoxLayout()
        self.history = QComboBox(); self.history.currentIndexChanged.connect(self.render)
        bar.addWidget(self.history, 1)
        self.start = QPushButton(tr("Iniciar avaliação")); self.start.setObjectName("blue")
        self.start.clicked.connect(self.iniciar); bar.addWidget(self.start)
        self.close_button = QPushButton(tr("Fechar")); self.close_button.clicked.connect(self.accept)
        bar.addWidget(self.close_button); layout.addLayout(bar)
        self.refresh()

    def refresh(self):
        self.history.blockSignals(True)
        self.history.clear()
        for row in reversed(self.rows):
            self.history.addItem(row["data"].replace("T", " "))
        if not self.rows:
            self.history.addItem("Sem histórico")
        self.history.blockSignals(False)
        self.render(0)

    def render(self, index):
        if not self.rows or index < 0:
            return
        pos = len(self.rows)-1-index
        row = self.rows[pos]; scores = row["scores"]
        prior = self.rows[pos-1]["scores"] if pos else {}
        def fmt(key):
            v = numero(scores.get(key))
            if v is None: return "Não disponível"
            old = numero(prior.get(key))
            change = f"  ({v-old:+.1f})" if old is not None else ""
            return f"{v:.1f} / 9,9{change}"
        self.score.setText(fmt("SystemScore"))
        for key,(score, metric) in self.cards.items():
            score.setText(fmt(key))
            metric.setText(row["metrics"].get(key, "Métrica adicional indisponível"))
        self.status.setText(row.get("aviso") or ("Comparação com a avaliação anterior." if prior else "Primeira avaliação registrada."))

    def iniciar(self):
        if self.job or not confirmar(self, "O teste usa intensamente o processador e o disco por alguns minutos. Salve seu trabalho, feche tarefas pesadas e conecte o computador à energia.", "Iniciar avaliação"):
            return
        self.start.setEnabled(False); self.close_button.setEnabled(False); self.history.setEnabled(False)
        self.progress.show(); self.status.setText("Avaliação em andamento. Aguarde o resultado do Windows…")
        self.job = Tarefa(avaliar, self)
        self.job.resultado.connect(self.concluir)
        self.job.finished.connect(self.finalizar)
        self.job.start()

    def concluir(self, result):
        if isinstance(result, Exception):
            self.status.setText("Não foi possível avaliar: " + str(result)[:300])
        else:
            self.rows = (self.rows + [result])[-30:]
            self.refresh()

    def finalizar(self):
        self.job.deleteLater(); self.job = None
        self.progress.hide(); self.start.setEnabled(True); self.close_button.setEnabled(True); self.history.setEnabled(True)

    def reject(self):
        if not self.job:
            super().reject()

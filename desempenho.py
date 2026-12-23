"""Avaliação nativa WinSAT sob demanda, sem alterar ajustes do sistema."""
import datetime as dt
import json
import math
import time
import xml.etree.ElementTree as ET
from sistema import SYS, DATA, run, read_json
from PySide6.QtCore import QThread, Signal, Qt, QTimer
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
    QFrame, QPushButton, QProgressBar, QMenu)
from visual import texto, confirmar
from idioma import tr

COMPONENTES = {"CpuScore": "Processador", "MemoryScore": "Memória RAM",
               "GraphicsScore": "Gráficos", "DiskScore": "Disco do sistema"}
METRICAS = {"CPUMetrics/CompressionMetric": ("CpuScore", "Compressão"),
            "MemoryMetrics/Bandwidth": ("MemoryScore", "Taxa de transferência"),
            "DiskMetrics/AvgThroughput": ("DiskScore", "Leitura sequencial")}

def numero(valor):
    try:
        n = float(valor.replace(",", ".") if isinstance(valor, str) else valor)
        return n if math.isfinite(n) and n > 0 else None
    except (TypeError, ValueError):
        return None

def interpretar(path):
    root = ET.parse(path).getroot()
    # Algumas versões do Windows incluem namespace no relatório.
    for node in root.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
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
            metrics[component] = f"{label}: {numero(node.text):,.1f} {node.get('units')}"
    return {"data": dt.datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
            "scores": scores, "metrics": metrics}

def historico():
    try:
        rows = json.loads((DATA / "desempenho.json").read_text(encoding="utf-8"))
        return [r for r in rows if isinstance(r, dict) and isinstance(r.get("scores"), dict)
                and isinstance(r.get("metrics"), dict) and isinstance(r.get("data"), str)][-30:]
    except (ValueError, OSError, TypeError):
        return []

def consultar_cim():
    """Pontuações da última avaliação válida, sem inventar data ou métricas."""
    raw = read_json("""
        Get-CimInstance -ClassName Win32_WinSAT -Filter "TimeTaken='MostRecentAssessment'" |
        Select-Object -First 1 WinSATAssessmentState, WinSPRLevel, CPUScore, MemoryScore, GraphicsScore, DiskScore |
        ConvertTo-Json -Compress
    """)
    if not isinstance(raw, dict) or raw.get("WinSATAssessmentState") != 1:
        raise ValueError("O Windows não possui uma avaliação válida para o hardware atual.")
    names = {"SystemScore": "WinSPRLevel", "CpuScore": "CPUScore",
             "MemoryScore": "MemoryScore", "GraphicsScore": "GraphicsScore", "DiskScore": "DiskScore"}
    scores = {key: numero(raw.get(name)) for key,name in names.items()}
    scores = {k: round(v, 2) for k,v in scores.items() if v is not None and v <= 9.9}
    if "SystemScore" not in scores:
        raise ValueError("O Windows não informou o índice geral.")
    return {"data": "Última avaliação do Windows", "scores": scores, "metrics": {},
            "consulta": True, "aviso": "Última avaliação válida do Windows • data da execução não informada."}

def consultar():
    """Usa CIM para validar as notas; XML acrescenta métricas quando coincidem."""
    row = consultar_cim()
    reports = arquivos()
    for path in sorted(reports, key=lambda p: reports[p][0], reverse=True)[:20]:
        try:
            xml = interpretar(path)
        except (ET.ParseError, ValueError, OSError):
            continue
        if xml["scores"] and all(abs(xml["scores"].get(k, -1) - v) < 0.015
                                 for k,v in row["scores"].items()):
            row["metrics"] = xml["metrics"]
            row["data"] = xml["data"]
            row["aviso"] = "Última avaliação válida do Windows • métricas de relatório com notas correspondentes."
            break
    return row

def arquivos():
    store = SYS.parent / "Performance/WinSAT/DataStore"
    result = {}
    try:
        for path in store.glob("*Formal.Assessment*.WinSAT.xml"):
            try:
                stat = path.stat()
                result[path] = (stat.st_mtime_ns, stat.st_size)
            except OSError:
                pass
    except OSError:
        pass
    return result

def avaliar():
    # Não elimina o último resultado válido da interface se o novo teste falhar.
    try:
        anterior = consultar()
    except Exception:
        anterior = None
    exe = SYS / "winsat.exe"
    before = arquivos()
    erro = None
    try:
        if not exe.is_file():
            raise RuntimeError("WinSAT indisponível nesta edição do Windows.")
        run([exe, "formal", "-restart", "clean"], timeout=900)
    except Exception as exc:
        erro = str(exc)[:220]
    after = arquivos()
    candidates = sorted((p for p, signature in after.items() if before.get(p) != signature),
                        key=lambda p: after[p][0], reverse=True)
    row = None
    if not erro:
        for path in candidates:
            try:
                row = interpretar(path)
                break
            except (ET.ParseError, ValueError, OSError):
                continue
    if row is None:
        try:
            row = consultar()
        except Exception:
            if anterior is None:
                raise RuntimeError(erro or "O Windows não retornou uma avaliação válida.") from None
            row = anterior
        row["aviso"] = ("Novo teste falhou; exibindo a avaliação disponível. " + erro if erro else
                         "Última avaliação válida do Windows. Não foi possível confirmar uma nova execução pelo relatório.")
        return row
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
        self.resize(840, 490)
        self.job = None
        self.rows = historico()
        self.current = None
        self.initial_read = False
        from componentes import painel,cartao_grade,button
        layout=QVBoxLayout(self);layout.setContentsMargins(18,16,18,16);layout.setSpacing(10)
        painel(layout,"Avaliar desempenho do computador","Índice de desempenho do Windows • escala de 1 a 9,9.","cpu")
        self.score=texto("— / 9,9","metric");layout.addWidget(self.score,0,Qt.AlignHCenter)
        self.cards={};self.barras={}
        grid=QGridLayout();grid.setSpacing(10);layout.addLayout(grid,1)
        icones=("cpu","monitor","monitor","disk")
        for i,(key,name) in enumerate(COMPONENTES.items()):
            card=cartao_grade(grid,i,name,icones[i])
            score=texto("—","metric");metric=texto("Sem avaliação","sub");metric.setWordWrap(True)
            barra=QProgressBar();barra.setRange(0,99);barra.setValue(0);barra.setTextVisible(False);barra.setFixedHeight(7)
            card.addWidget(score);card.addWidget(barra);card.addWidget(metric)
            self.cards[key]=(score,metric);self.barras[key]=barra
        layout.addWidget(texto("Resultados da última avaliação concluída • não mede desempenho em jogos modernos.","sub"))
        self.status=texto("Nenhuma avaliação salva.","sub");self.status.setWordWrap(True);layout.addWidget(self.status)
        self.progress=QProgressBar();self.progress.setRange(0,0);self.progress.setTextVisible(False);self.progress.setFixedHeight(8);self.progress.hide();layout.addWidget(self.progress)
        self.timer=QTimer(self);self.timer.setInterval(1000);self.timer.timeout.connect(self.tempo)
        self.relogio=texto("","sub");self.relogio.hide();layout.addWidget(self.relogio)
        bar=QHBoxLayout();layout.addLayout(bar)
        self.history=button("Último resultado",lambda:self.render(0),"history");bar.addWidget(self.history)
        self.historico_button=QPushButton("Histórico");self.menu=QMenu(self.historico_button);self.historico_button.setMenu(self.menu);bar.addWidget(self.historico_button)
        bar.addStretch();self.start=button("Iniciar avaliação",self.iniciar,style="blue");bar.addWidget(self.start)
        self.close_button=button("Fechar",self.accept);bar.addWidget(self.close_button)
        self.refresh()

    def refresh(self):
        """Preserva históricos antigos sem expor um seletor técnico 'Windows'."""
        self.menu.clear()
        rows=self.rows+([self.current] if self.current else [])
        for i,row in enumerate(reversed(rows)):
            name=row["data"].replace("T"," ")
            if row.get("consulta"):name="Windows • "+name
            self.menu.addAction(name,lambda checked=False,index=i:self.render(index))
        self.history.setEnabled(bool(rows));self.historico_button.setEnabled(len(rows)>1)
        self.render(0)

    def tempo(self):
        segundos=int(time.monotonic()-self.inicio)
        self.relogio.setText(f"Tempo decorrido: {segundos//60:02d}:{segundos%60:02d}")

    def render(self, index):
        rows = self.rows + ([self.current] if self.current else [])
        if not rows or not 0 <= index < len(rows):
            return
        pos = len(rows)-1-index
        row = rows[pos]; scores = row["scores"]
        prior = rows[pos-1]["scores"] if pos and not row.get("consulta") else {}
        def fmt(key):
            v = numero(scores.get(key))
            if v is None: return "Não disponível"
            old = numero(prior.get(key))
            change = f"  ({v-old:+.2f})".replace(".", ",") if old is not None else ""
            return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " / 9,9" + change
        self.score.setText(fmt("SystemScore"))
        for key,(score, metric) in self.cards.items():
            score.setText(fmt(key))
            metric.setText(row["metrics"].get(key,"Métrica adicional indisponível"))
            n=numero(scores.get(key));self.barras[key].setValue(round(n*10) if n is not None and n<=9.9 else 0)
        self.status.setText(row.get("aviso") or ("Comparação com a avaliação anterior." if prior else "Primeira avaliação registrada."))

    def showEvent(self, event):
        super().showEvent(event)
        if not self.initial_read:
            self.initial_read = True
            self.executar(consultar, self.concluir_consulta, "Consultando a última avaliação do Windows…")

    def executar(self, fn, slot, mensagem):
        self.start.setEnabled(False);self.close_button.setEnabled(False);self.history.setEnabled(False);self.historico_button.setEnabled(False)
        self.inicio=time.monotonic();self.relogio.show();self.tempo();self.timer.start()
        self.progress.show();self.status.setText(mensagem)
        self.job = Tarefa(fn, self)
        self.job.resultado.connect(slot)
        self.job.finished.connect(self.finalizar)
        self.job.start()

    def concluir_consulta(self, result):
        if isinstance(result, Exception):
            self.status.setText("Nenhuma avaliação válida pôde ser consultada. Inicie uma avaliação para tentar novamente.")
        else:
            self.current = result
            self.refresh()

    def iniciar(self):
        if self.job or not confirmar(self, "O teste usa intensamente o processador e o disco por alguns minutos. Salve seu trabalho, feche tarefas pesadas e conecte o computador à energia.", "Iniciar avaliação"):
            return
        self.executar(avaliar, self.concluir, "Avaliação em andamento. Aguarde o resultado do Windows…")

    def concluir(self, result):
        if isinstance(result, Exception):
            self.status.setText("Não foi possível avaliar: " + str(result)[:300])
        else:
            if result.get("consulta"):
                self.current = result
            else:
                self.current = None
                self.rows = (self.rows + [result])[-30:]
            self.refresh()

    def finalizar(self):
        self.job.deleteLater(); self.job = None
        self.timer.stop();self.relogio.hide();self.progress.hide();self.start.setEnabled(True);self.close_button.setEnabled(True)
        rows=self.rows+([self.current] if self.current else [])
        self.history.setEnabled(bool(rows));self.historico_button.setEnabled(len(rows)>1)

    def reject(self):
        if not self.job:
            super().reject()

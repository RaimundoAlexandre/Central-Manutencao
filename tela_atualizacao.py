"""Diálogo leve de atualização, independente das tarefas de manutenção."""
import time
from threading import Event
from PySide6.QtCore import QThread, Signal, QTimer, Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QLabel, QPushButton, QProgressBar,
                               QPlainTextEdit, QMessageBox)
from atualizador import consultar_incremental, baixar_incremental, Cancelada
from aplicar_incremental import start_helper
from versao import VERSION
from sistema import ROOT
from idioma import tr
from componentes import barra_progresso
from tema import estado_visual


class Tarefa(QThread):
    resultado = Signal(object)
    progresso = Signal(object, object)

    def __init__(self, release=None, parent=None):
        super().__init__(parent)
        self.release = release
        self.cancelar = Event()

    def run(self):
        try:
            r = consultar_incremental(ROOT) if self.release is None else baixar_incremental(self.release, ROOT, self.progresso.emit, self.cancelar)
            self.resultado.emit(r)
        except Exception as e:
            self.resultado.emit(e)


class Tela(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(tr("Atualizações do WinOptimus"))
        self.resize(500, 330)
        self.worker = None
        self.release = None
        self.instalador = None
        self.resultado_pendente = None
        l = QVBoxLayout(self)
        l.setContentsMargins(20, 18, 20, 18); l.setSpacing(12)
        titulo = QLabel(tr("Atualizações do WinOptimus")); titulo.setObjectName("heading"); l.addWidget(titulo)
        self.status = QLabel(f"{tr('Versão instalada')}: {VERSION}")
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.PlainText)
        estado_visual(self.status,"info")
        l.addWidget(self.status)
        self.notas = QPlainTextEdit()
        self.notas.setReadOnly(True)
        self.notas.hide()
        l.addWidget(self.notas)
        self.barra = barra_progresso(20)
        self.barra.hide()
        l.addWidget(self.barra)
        self.acao = QPushButton(tr("Verificar atualizações"))
        self.acao.setObjectName("blue")
        self.acao.clicked.connect(self.iniciar)
        l.addWidget(self.acao)
        self.fechar = QPushButton(tr("Fechar"))
        self.fechar.clicked.connect(self.reject)
        l.addWidget(self.fechar)
        QTimer.singleShot(0, self.iniciar)

    def iniciar(self):
        if self.worker is not None:
            return
        if self.release and self.instalador is None:
            if QMessageBox.question(self, tr("Atualizar agora"),
                    tr("O WinOptimus será fechado e reaberto automaticamente após a atualização. Continuar?")) != QMessageBox.Yes:
                return
        estado_visual(self.status,"info")
        self.status.setText(tr("Baixando atualização…") if self.release else tr("Consultando GitHub…"))
        self.barra.setRange(0, 0)
        self.barra.show()
        self.acao.setEnabled(False)
        self.fechar.setText(tr("Cancelar") if self.release else tr("Aguarde…"))
        self.fechar.setEnabled(self.release is not None)
        self.inicio = time.monotonic()
        self.worker = Tarefa(self.release, self)
        self.worker.progresso.connect(self.progresso)
        self.worker.resultado.connect(self.receber)
        self.worker.finished.connect(self.finalizar)
        self.worker.start()

    def progresso(self, atual, total):
        self.barra.setRange(0, 100)
        self.barra.setValue(min(100, atual * 100 // max(1, total)))
        velocidade=atual/max(.1,time.monotonic()-self.inicio)/2**20
        self.status.setText(f"{atual/2**20:.1f} / {total/2**20:.1f} MiB • {velocidade:.1f} MiB/s")

    def receber(self, r):
        self.resultado_pendente = r

    def finalizar(self):
        r = self.resultado_pendente
        cancelada = self.worker.cancelar.is_set()
        self.worker.deleteLater()
        self.worker = None
        self.barra.hide()
        self.fechar.setEnabled(True)
        self.fechar.setText(tr("Fechar"))
        self.acao.setEnabled(True)
        # Um clique recebido enquanto o resultado estava na fila Qt ainda cancela.
        # Nunca aceitamos/ativamos uma geração após esse pedido.
        if cancelada:
            estado_visual(self.status,"info")
            self.status.setText(tr("Atualização cancelada"))
            return
        if isinstance(r, Exception):
            estado_visual(self.status,"erro")
            self.status.setText(str(r))
            return
        if self.release is not None:
            self.instalador = r
            self.accept()
        elif r is None:
            estado_visual(self.status,"sucesso")
            self.status.setText(tr("Você já possui a versão mais recente.") + f" ({VERSION})")
        else:
            self.release = r
            estado_visual(self.status,"sucesso")
            self.status.setText(f"{tr('Nova versão disponível')}: {r.tag}  •  {r.tamanho/2**20:.1f} MiB")
            self.notas.setPlainText(r.notas)
            self.notas.show()
            self.acao.setText(tr("Atualizar agora"))

    def reject(self):
        if self.worker is not None:
            if self.release is not None:
                self.worker.cancelar.set()
                self.status.setText(tr("Cancelando download…"))
                self.fechar.setEnabled(False)
            return
        super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
            self.reject()
        else:
            super().closeEvent(event)


def verificar_atualizacoes(parent):
    if parent.busy or getattr(parent,"fila_espera",[]):
        QMessageBox.information(parent, "WinOptimus", tr("Aguarde a operação atual terminar."))
        return
    tela = Tela(parent)
    if not tela.exec() or tela.instalador is None:
        return
    # Para o monitor e aguarda os workers existentes sem encerrar tarefas à força.
    if hasattr(parent, "timer"):
        parent.timer.stop()
    parent.setEnabled(False)
    tentativas = 0
    def aplicar():
        nonlocal tentativas
        if parent.jobs or parent.busy:
            tentativas += 1
            if tentativas < 120:
                QTimer.singleShot(250, aplicar)
                return
            falhar("Operações em andamento. Tente atualizar novamente.")
            return
        try:
            start_helper(tela.instalador, tela.release.tag, tela.release.sha256)
        except Exception as e:
            falhar(str(e))
            return
        parent.close()
    def falhar(msg):
        parent.setEnabled(True)
        if hasattr(parent, "timer"):
            parent.timer.start()
        QMessageBox.warning(parent, "WinOptimus", msg)
    QTimer.singleShot(0, aplicar)

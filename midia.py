"""Conversão local e download autorizado com executáveis portáteis opcionais."""
from pathlib import Path
from urllib.parse import urlparse
from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QCheckBox, QPlainTextEdit, QFileDialog, QMessageBox)
from sistema import ROOT, SYS
from componentes import painel,barra_progresso,label
import ferramentas as ferramentas_ext
import os
from processo_restrito import comando as comando_restrito


def youtube_valido(url):
    try:
        p = urlparse(url)
    except ValueError:
        return False
    return p.scheme == "https" and p.hostname in (
        "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"
    ) and p.username is None and p.password is None


def midia(parent):
    dlg = QDialog(parent)
    dlg.setWindowTitle("YouTube MP3/MP4")
    dlg.resize(850, 540)
    l = QVBoxLayout(dlg)
    painel(l,"YouTube MP3/MP4","Baixar vídeos e músicas do YouTube","media")
    aviso = label("Use apenas conteúdos que você tem autorização para baixar. "
                   "As ferramentas portáteis ficam na pasta Ferramentas.","sub")
    aviso.setWordWrap(True)
    l.addWidget(aviso)
    entrada = QLineEdit()
    entrada.setPlaceholderText("URL HTTPS do YouTube")
    l.addWidget(entrada)
    modo = QComboBox(); modo.addItems(["MP4 • YouTube", "MP3 • YouTube", "MP3 • arquivo local"])
    l.addWidget(modo)
    qualidade = QComboBox()
    formatos=QHBoxLayout();l.removeWidget(modo);formatos.addWidget(label("Formato","sub"));formatos.addWidget(modo,1);formatos.addWidget(label("Qualidade","sub"));formatos.addWidget(qualidade,1);l.addLayout(formatos)
    playlist = QCheckBox("Baixar playlist inteira")
    capa = QCheckBox("Incluir metadados e capa quando disponíveis")
    l.addWidget(playlist); l.addWidget(capa)
    estado = QLabel(); estado.setWordWrap(True); l.addWidget(estado)
    baixar = QPushButton("Download oficial"); localizar = QPushButton("Localizar executável")
    opcoes=QHBoxLayout();opcoes.addWidget(baixar);opcoes.addWidget(localizar);opcoes.addStretch();l.addLayout(opcoes)
    def requeridas():
        return ("ff",) if modo.currentIndex() == 2 else ("yt", "ff", "probe", "deno")
    def faltam():
        return [k for k in requeridas() if not ferramentas_ext.localizar(k)]
    def atualizar():
        ausentes = faltam()
        estado.setText("Ferramentas disponíveis" if not ausentes else "Não encontradas: " + ", ".join(ferramentas_ext.TOOLS[k][0] for k in ausentes))
        baixar.setVisible(bool(ausentes)); localizar.setVisible(bool(ausentes))
        iniciar.setEnabled(not ausentes and processo.state() == QProcess.NotRunning)
        return ausentes
    def escolher_ausente(download=False):
        ausentes = atualizar()
        if not ausentes: return
        if download: ferramentas_ext.download(dlg, ausentes[0])
        else: ferramentas_ext.selecionar(dlg, ausentes[0])
        atualizar()
    baixar.clicked.connect(lambda: escolher_ausente(True))
    localizar.clicked.connect(lambda: escolher_ausente(False))
    def mudar():
        video = modo.currentIndex() == 0
        qualidade.clear()
        qualidade.addItems(["360", "480", "720", "1080", "2160"] if video else ["128", "192", "256", "320"])
        qualidade.setCurrentIndex(3 if video else 1)
        playlist.setEnabled(modo.currentIndex() != 2)
        capa.setEnabled(modo.currentIndex() != 2)
        atualizar()
    modo.currentIndexChanged.connect(mudar)
    texto = QPlainTextEdit(); texto.setReadOnly(True); texto.setMaximumBlockCount(300)
    l.addWidget(texto)
    progresso=barra_progresso(12,True,False);progresso.hide();l.addWidget(progresso)
    processo = QProcess(dlg)
    processo.stateChanged.connect(lambda state:progresso.setVisible(state!=QProcess.NotRunning))
    processo.setProcessChannelMode(QProcess.MergedChannels)
    processo.readyReadStandardOutput.connect(lambda: texto.appendPlainText(bytes(processo.readAllStandardOutput()).decode("utf8", errors="replace").strip()))
    iniciar = QPushButton("Executar")
    parar = QPushButton("Cancelar"); parar.setEnabled(False)
    iniciar.setObjectName("blue");rodape=QHBoxLayout();rodape.addStretch();rodape.addWidget(parar);rodape.addWidget(iniciar);l.addLayout(rodape)
    mudar()
    def finalizado(codigo, estado):
        texto.appendPlainText("Concluído." if codigo == 0 and estado == QProcess.NormalExit else "Interrompido ou falhou. Confira a saída.")
        atualizar(); parar.setEnabled(False)
    processo.finished.connect(finalizado)
    processo.errorOccurred.connect(lambda _: (texto.appendPlainText(processo.errorString()), atualizar(), parar.setEnabled(False)))
    def executar():
        local = modo.currentIndex() == 2
        if processo.state() != QProcess.NotRunning or atualizar():
            return
        ff = ferramentas_ext.localizar("ff")
        yt = ferramentas_ext.localizar("yt") if not local else None
        probe = ferramentas_ext.localizar("probe") if not local else None
        deno = ferramentas_ext.localizar("deno") if not local else None
        if not ff or (not local and not all((yt, probe, deno))):
            atualizar()
            return
        if local:
            origem, _ = QFileDialog.getOpenFileName(dlg, "Selecionar vídeo")
            if not origem: return
            destino, _ = QFileDialog.getSaveFileName(dlg, "Salvar MP3", str(Path(origem).with_suffix(".mp3")), "MP3 (*.mp3)")
            if not destino: return
            if Path(origem).resolve() == Path(destino).resolve() or Path(destino).exists():
                QMessageBox.warning(dlg, "Destino", "Escolha um arquivo de destino novo.")
                return
            exe, args = ff, ["-nostdin","-n","-i",origem,"-vn","-codec:a","libmp3lame","-b:a",qualidade.currentText()+"k",destino]
        else:
            url = entrada.text().strip()
            if not youtube_valido(url):
                QMessageBox.warning(dlg, "URL", "Informe um endereço HTTPS válido do YouTube."); return
            destino = QFileDialog.getExistingDirectory(dlg, "Pasta de destino")
            if not destino: return
            exe = yt
            args = ["--ignore-config","--no-plugin-dirs","--no-overwrites","--newline",
                    "--js-runtimes","deno:"+str(deno),"-P",destino,"--windows-filenames",
                    "--yes-playlist" if playlist.isChecked() else "--no-playlist"]
            if modo.currentIndex() == 0:
                args += ["-f",f"bv*[height<={qualidade.currentText()}][ext=mp4]+ba[ext=m4a]/b[height<={qualidade.currentText()}][ext=mp4]","--merge-output-format","mp4"]
            else:
                args += ["-x","--audio-format","mp3","--audio-quality",qualidade.currentText()+"K"]
            if capa.isChecked(): args += ["--embed-metadata","--embed-thumbnail"]
            args += ["--",url]
        # Mantém a revisão da procedência; execução administrativa não é necessária.
        ferramentas = [ff] if local else [yt, ff, probe, deno]
        aviso = QMessageBox(dlg)
        aviso.setIcon(QMessageBox.Warning)
        aviso.setWindowTitle("Confirmar ferramentas externas")
        aviso.setTextFormat(Qt.PlainText)
        aviso.setText("Os seguintes executáveis serão utilizados sem privilégios administrativos. Confira a procedência e a assinatura digital.")
        aviso.setInformativeText("\n".join(str(p) for p in ferramentas))
        aviso.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        aviso.setDefaultButton(QMessageBox.No)
        if aviso.exec() != QMessageBox.Yes:
            return
        if not all(ferramentas_ext._valid(p) for p in ferramentas):
            QMessageBox.warning(dlg, "Ferramentas", "Um executável deixou de ser válido.")
            atualizar(); return
        texto.clear(); iniciar.setEnabled(False); parar.setEnabled(True)
        env = QProcessEnvironment.systemEnvironment()
        if not local:
            # Usa as pastas reais dos executáveis, inclusive instalações separadas.
            paths = list(dict.fromkeys(str(p.parent) for p in (ff, probe, deno, yt)))
            env.insert("PATH", os.pathsep.join(paths + [env.value("PATH")]))
            if ff.parent == probe.parent:
                args[0:0] = ["--ffmpeg-location", str(ff.parent)]
        processo.setProcessEnvironment(env)
        processo.setWorkingDirectory(str(exe.parent))
        try:
            cmd=comando_restrito(exe,args);processo.start(cmd[0],cmd[1:])
        except OSError as erro:
            texto.appendPlainText(str(erro));atualizar();parar.setEnabled(False)
    iniciar.clicked.connect(executar)
    def cancelar():
        if processo.state() != QProcess.NotRunning:
            pid = processo.processId()
            if pid > 0:
                QProcess.execute(str(SYS / "taskkill.exe"), ["/PID",str(pid),"/T","/F"])
            else:
                processo.kill()
    parar.clicked.connect(cancelar)
    dlg.finished.connect(cancelar)
    from PySide6.QtCore import QObject, QEvent
    class AtualizarAoVoltar(QObject):
        def eventFilter(self, obj, event):
            if event.type() == QEvent.WindowActivate:
                atualizar()
            return False
    filtro = AtualizarAoVoltar(dlg); dlg.installEventFilter(filtro)
    dlg.exec()
    if processo.state() != QProcess.NotRunning:
        processo.kill(); processo.waitForFinished(3000)
    dlg.deleteLater()

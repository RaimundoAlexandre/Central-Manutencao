"""Conversão local e download autorizado com executáveis portáteis opcionais."""
from pathlib import Path
from urllib.parse import urlparse
from PySide6.QtCore import QProcess, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QCheckBox, QPlainTextEdit, QFileDialog, QMessageBox)
from sistema import ROOT, SYS


def youtube_valido(url):
    try:
        p = urlparse(url)
    except ValueError:
        return False
    return p.scheme == "https" and p.hostname in (
        "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"
    ) and p.username is None and p.password is None


def midia(parent):
    ferramentas = ROOT / "Ferramentas"
    yt = ferramentas / "yt-dlp.exe"
    ff = ferramentas / "ffmpeg.exe"
    probe = ferramentas / "ffprobe.exe"
    dlg = QDialog(parent)
    dlg.setWindowTitle("Baixar vídeos e áudios")
    dlg.resize(660, 480)
    l = QVBoxLayout(dlg)
    aviso = QLabel("Use apenas conteúdos que você tem autorização para baixar. "
                   "Os executáveis oficiais yt-dlp, FFmpeg e FFprobe devem estar em Ferramentas.")
    aviso.setWordWrap(True)
    l.addWidget(aviso)
    links = QHBoxLayout()
    for titulo, url in (("yt-dlp oficial", "https://github.com/yt-dlp/yt-dlp/releases"),
                        ("FFmpeg oficial", "https://ffmpeg.org/download.html")):
        b = QPushButton(titulo)
        b.clicked.connect(lambda checked=False, u=url: QDesktopServices.openUrl(QUrl(u)))
        links.addWidget(b)
    l.addLayout(links)
    entrada = QLineEdit()
    entrada.setPlaceholderText("URL HTTPS do YouTube")
    l.addWidget(entrada)
    modo = QComboBox(); modo.addItems(["MP4 • YouTube", "MP3 • YouTube", "MP3 • arquivo local"])
    l.addWidget(modo)
    qualidade = QComboBox()
    l.addWidget(qualidade)
    playlist = QCheckBox("Baixar playlist inteira")
    capa = QCheckBox("Incluir metadados e capa quando disponíveis")
    l.addWidget(playlist); l.addWidget(capa)
    def mudar():
        video = modo.currentIndex() == 0
        qualidade.clear()
        qualidade.addItems(["360", "480", "720", "1080", "2160"] if video else ["128", "192", "256", "320"])
        qualidade.setCurrentIndex(3 if video else 1)
        playlist.setEnabled(modo.currentIndex() != 2)
        capa.setEnabled(modo.currentIndex() != 2)
    modo.currentIndexChanged.connect(mudar); mudar()
    texto = QPlainTextEdit(); texto.setReadOnly(True); texto.setMaximumBlockCount(300)
    l.addWidget(texto)
    processo = QProcess(dlg)
    processo.setProcessChannelMode(QProcess.MergedChannels)
    processo.readyReadStandardOutput.connect(lambda: texto.appendPlainText(bytes(processo.readAllStandardOutput()).decode("utf8", errors="replace").strip()))
    iniciar = QPushButton("Iniciar")
    parar = QPushButton("Cancelar"); parar.setEnabled(False)
    l.addWidget(iniciar); l.addWidget(parar)
    def finalizado(codigo, estado):
        texto.appendPlainText("Concluído." if codigo == 0 and estado == QProcess.NormalExit else "Interrompido ou falhou. Confira a saída.")
        iniciar.setEnabled(True); parar.setEnabled(False)
    processo.finished.connect(finalizado)
    processo.errorOccurred.connect(lambda _: (texto.appendPlainText(processo.errorString()), iniciar.setEnabled(True), parar.setEnabled(False)))
    def executar():
        local = modo.currentIndex() == 2
        if not ff.is_file() or (not local and (not yt.is_file() or not probe.is_file())):
            QMessageBox.information(dlg, "Ferramentas ausentes", "Coloque os executáveis oficiais em Ferramentas e tente novamente.")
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
                    "--ffmpeg-location",str(ferramentas),"-P",destino,"--windows-filenames",
                    "--yes-playlist" if playlist.isChecked() else "--no-playlist"]
            if modo.currentIndex() == 0:
                args += ["-f",f"bv*[height<={qualidade.currentText()}][ext=mp4]+ba[ext=m4a]/b[height<={qualidade.currentText()}][ext=mp4]","--merge-output-format","mp4"]
            else:
                args += ["-x","--audio-format","mp3","--audio-quality",qualidade.currentText()+"K"]
            if capa.isChecked(): args += ["--embed-metadata","--embed-thumbnail"]
            args += ["--",url]
        texto.clear(); iniciar.setEnabled(False); parar.setEnabled(True)
        processo.setWorkingDirectory(str(ferramentas))
        processo.start(str(exe),args)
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
    dlg.exec()
    if processo.state() != QProcess.NotRunning:
        processo.kill(); processo.waitForFinished(3000)
    dlg.deleteLater()

"""Tor Browser separado do tráfego geral do Windows e iniciado pelo desktop."""
from pathlib import Path
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QPushButton,QFileDialog,QMessageBox
from sistema import ROOT,DATA,ps
from componentes import painel,label
import os
import base64
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices


def abrir_tor(parent):
    dlg=QDialog(parent)
    dlg.setWindowTitle("Navegação com Tor Browser")
    layout=QVBoxLayout(dlg)
    painel(layout,"Tor Browser","Navegador opcional, separado do tráfego geral do Windows.","shield")
    aviso=label("O Tor Browser protege apenas a navegação feita nele. Não é VPN. O navegador é iniciado pelo desktop do usuário, sem elevação.","sub")
    aviso.setWordWrap(True); layout.addWidget(aviso)
    cfg=DATA/"tor.txt"
    candidatos=[ROOT/"Ferramentas"/"Tor Browser"/"Browser"/"firefox.exe",
                Path.home()/"Desktop"/"Tor Browser"/"Browser"/"firefox.exe"]
    try: candidatos.insert(0,Path(cfg.read_text(encoding="utf8")))
    except OSError: pass
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if os.environ.get(var):
            candidatos.append(Path(os.environ[var])/"Tor Browser"/"Browser"/"firefox.exe")
    caminho=next((p for p in candidatos if p.is_file() and (p.parent/"TorBrowser").is_dir()),None)
    status=label(""); status.setWordWrap(True); layout.addWidget(status)
    abrir=QPushButton("Abrir Tor Browser"); abrir.setObjectName("blue"); layout.addWidget(abrir)
    escolher=QPushButton("Localizar Tor Browser instalado"); layout.addWidget(escolher)
    baixar=QPushButton("Download oficial"); layout.addWidget(baixar)
    baixar.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://www.torproject.org/download/")))
    fechar=QPushButton("Fechar"); layout.addWidget(fechar)
    fechar.clicked.connect(dlg.reject)
    def atualizar():
        status.setText(str(caminho) if caminho else "Tor Browser ainda não localizado. Se já estiver instalado, selecione o executável Browser/firefox.exe.")
        abrir.setEnabled(caminho is not None)
        baixar.setVisible(caminho is None)
    def selecionar():
        nonlocal caminho
        p,_=QFileDialog.getOpenFileName(dlg,"Escolher firefox.exe do Tor Browser","","Executável (firefox.exe)")
        if not p: return
        p=Path(p)
        if p.name.casefold()!="firefox.exe" or not (p.parent/"TorBrowser").is_dir():
            QMessageBox.warning(dlg,"Tor Browser","Selecione o navegador da distribuição oficial do Tor Browser."); return
        caminho=p
        try:
            DATA.mkdir(exist_ok=True); cfg.write_text(str(p),encoding="utf8")
        except OSError: pass
        atualizar()
    def iniciar():
        # Usa o objeto Shell do desktop já existente, que mantém o token do usuário.
        # Não há fallback que inicie o navegador com o token administrativo.
        literal="'"+str(caminho).replace("'","''")+"'"
        try:
            ps("$sh=New-Object -ComObject Shell.Application;$h=0;$desktop=$sh.Windows().FindWindowSW(0,0,8,[ref]$h,1);if(-not $desktop){throw 'Desktop indisponível'};$desktop.Document.Application.ShellExecute("+literal+",'', '', 'open', 1)",15)
            status.setText("Solicitada abertura pelo desktop. Conecte-se na janela do Tor Browser.")
        except Exception:
            QMessageBox.warning(dlg,"Tor Browser","Não foi possível iniciar pelo desktop. Abra o navegador diretamente pelo Explorador de Arquivos, sem executar como administrador.")
    escolher.clicked.connect(selecionar); abrir.clicked.connect(iniciar)
    atualizar(); dlg.resize(700,330); dlg.exec(); dlg.deleteLater()

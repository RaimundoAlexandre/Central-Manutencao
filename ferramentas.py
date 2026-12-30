"""Localização sob demanda de ferramentas opcionais, sem baixar ou executar na busca."""
import os
import sys
import json
from pathlib import Path

from estrutura import pasta_app
ROOT = pasta_app()
CONFIG = ROOT / "Dados" / "ferramentas.json"
TOOLS = {
    "chip": ("3DP Chip", ("3DP_Chip.exe", "3DP Chip.exe", "3DP_Chip_Lite.exe"), "https://www.3dpchip.com/3dp/chip_down_lite.php?pl=pt_br"),
    "directx": ("DirectX", ("dxwebsetup.exe", "DXSETUP.exe"), "https://www.microsoft.com/pt-br/download/details.aspx?id=35"),
    "yt": ("yt-dlp", ("yt-dlp.exe",), "https://github.com/yt-dlp/yt-dlp/releases"),
    "ff": ("FFmpeg", ("ffmpeg.exe",), "https://ffmpeg.org/download.html"),
    "probe": ("FFprobe", ("ffprobe.exe",), "https://ffmpeg.org/download.html"),
    "deno": ("Deno", ("deno.exe",), "https://github.com/denoland/deno/releases"),
    "smart": ("Smartmontools", ("smartctl.exe",), "https://www.smartmontools.org/"),
}

def _saved():
    try:
        value = json.loads(CONFIG.read_text(encoding="utf8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}

def _nome_valido(key,path):
    """Restringe inclusive caminhos já gravados às ferramentas reconhecidas."""
    nome=path.name.casefold()
    return nome in {n.casefold() for n in TOOLS[key][1]} or (key=="chip" and nome.startswith("3dp_chip") and nome.endswith(".exe"))

def _local(path):
    """Evita consultar ou executar binários em compartilhamentos de rede."""
    if not path.is_absolute():return False
    if os.name=="nt":
        import ctypes
        if path.drive.startswith("\\"):return False
        return ctypes.windll.kernel32.GetDriveTypeW(path.anchor) in (2,3)
    return True

def _valid(path):
    """Verifica o cabeçalho PE e a localização; isso não autentica o fornecedor."""
    try:
        if not _local(path) or not _local(path.resolve()) or not path.is_file():
            return False
        with path.open("rb") as f:
            header = f.read(64)
            if len(header) != 64 or header[:2] != b"MZ":
                return False
            offset = int.from_bytes(header[60:64], "little")
            if offset < 64 or offset > path.stat().st_size - 4:
                return False
            f.seek(offset)
            return f.read(4) == b"PE\0\0"
    except (OSError, ValueError, RuntimeError):
        return False

def _path_dirs():
    paths = os.environ.get("PATH", "").split(os.pathsep)
    if sys.platform == "win32":
        # Instaladores podem atualizar PATH após o WinOptimus ser aberto.
        import winreg
        for hive, key in ((winreg.HKEY_CURRENT_USER, "Environment"),
                          (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
            try:
                with winreg.OpenKey(hive, key) as k:
                    value, _ = winreg.QueryValueEx(k, "Path")
                    paths.extend(os.path.expandvars(value).split(os.pathsep))
            except OSError:
                pass
    return [Path(p.strip('"')) for p in paths if p.strip('"')]

def localizar(key):
    names = TOOLS[key][1]
    config = _saved().get(key)
    candidates = []
    if isinstance(config, str):
        candidates.append(Path(config))
    local = ROOT / "Ferramentas"
    dirs = [local, local/"bin", local/"ffmpeg"/"bin", local/"smartmontools"/"bin"]
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if base:
            p = Path(base)
            dirs.extend([p/"3DP Chip", p/"3DP_Chip", p/"FFmpeg"/"bin",
                         p/"smartmontools"/"bin", p/"Deno", p/"Programs"/"Deno",
                         p/"Programs"/"FFmpeg"/"bin", p/"Programs"/"3DP Chip",
                         p/"Microsoft"/"WinGet"/"Links"])
    # Chocolatey instala FFmpeg em tools/ffmpeg/bin e publica um shim no PATH.
    # Preferimos o executável real: shims podem abrir outro console, incompatível
    # com a execução sem privilégios. Não executar ou interpretar arquivos .shim.
    if key in ("ff","probe"):
        choco=os.environ.get("ChocolateyInstall")
        if not choco and os.environ.get("ProgramData"):
            choco=str(Path(os.environ["ProgramData"])/"chocolatey")
        if choco:
            dirs.extend(Path(choco)/"lib"/pkg/"tools"/"ffmpeg"/"bin" for pkg in ("ffmpeg","ffmpeg-full","ffmpeg-shared"))
        scoop=Path(os.environ.get("SCOOP") or str(Path.home()/"scoop"))
        dirs.extend([scoop/"apps"/"ffmpeg"/"current"/"bin",scoop/"apps"/"ffmpeg-shared"/"current"/"bin"])
    dirs += [Path.home()/".deno"/"bin", Path.home()/"scoop"/"shims"]
    # Não procurar no diretório de trabalho implícito.
    dirs += _path_dirs()
    candidates.extend(d/n for d in dirs if d.is_absolute() for n in names)
    for p in candidates:
        if key in ("ff","probe") and choco and p.parent==Path(choco)/"bin":
            diretos=[Path(choco)/"lib"/pkg/"tools"/"ffmpeg"/"bin"/p.name for pkg in ("ffmpeg","ffmpeg-full","ffmpeg-shared")]
            p=next((q for q in diretos if _valid(q)),p)
        if _nome_valido(key,p) and _valid(p):
            if key == "directx" and p.name.casefold() == "dxsetup.exe":
                if not (p.parent / "dsetup.dll").is_file() or not any(p.parent.glob("*.cab")):
                    continue
            return p.resolve()
    return None

def selecionar(parent, key):
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    name, names, _ = TOOLS[key]
    filtro = "Executáveis (*.exe)" if key == "chip" else "Executáveis ("+" ".join(names)+")"
    path, _ = QFileDialog.getOpenFileName(parent, "Localizar " + name, "", filtro)
    if not path:
        return None
    p = Path(path)
    nome_valido = _nome_valido(key,p)
    if not _valid(p) or not nome_valido:
        QMessageBox.warning(parent, name, "Selecione o executável original: " + ", ".join(names))
        return None
    if key == "directx" and p.name.casefold() == "dxsetup.exe" and (not (p.parent / "dsetup.dll").is_file() or not any(p.parent.glob("*.cab"))):
        QMessageBox.warning(parent, name, "DXSETUP precisa dos arquivos originais do pacote. Use dxwebsetup.exe ou extraia o pacote completo.")
        return None
    data = _saved()
    data[key] = str(p.resolve())
    try:
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        from incremental import atomic
        atomic(CONFIG,json.dumps(data,ensure_ascii=False,indent=2).encode("utf8"))
    except OSError as e:
        QMessageBox.warning(parent, name, "Não foi possível salvar o caminho: " + str(e))
    return p.resolve()

def download(parent, key):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtWidgets import QMessageBox
    if not QDesktopServices.openUrl(QUrl(TOOLS[key][2])):
        QMessageBox.warning(parent, TOOLS[key][0], "Não foi possível abrir a página oficial.")

def obter(parent, key, confirmar_execucao=False):
    """Mostra a ação correta; downloads só aparecem quando não há executável."""
    from PySide6.QtCore import Qt, QEvent, QObject
    from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFrame,
                                   QPushButton, QLineEdit)
    from visual import texto
    from componentes import painel
    from tema import estado_visual
    from idioma import tr
    found = localizar(key)
    if found and not confirmar_execucao:
        return found
    nome, _, _ = TOOLS[key]
    dlg = QDialog(parent)
    dlg.setWindowTitle(nome)
    l = QVBoxLayout(dlg)
    l.setContentsMargins(20, 18, 20, 18)
    l.setSpacing(12)
    descricao = {"chip": "Identifique os componentes do computador e os drivers disponíveis.",
                 "directx": "Instale as bibliotecas adicionais do DirectX quando necessário.",
                 "smart": "Consulte informações de saúde dos discos com o Smartmontools."}
    painel(l,nome,descricao.get(key, "Ferramenta opcional do WinOptimus."),"package")
    card = QFrame(); card.setObjectName("card"); l.addWidget(card)
    c = QVBoxLayout(card); c.setContentsMargins(14, 12, 14, 12); c.setSpacing(8)
    estado = texto(""); c.addWidget(estado)
    caminho = QLineEdit(); caminho.setReadOnly(True); c.addWidget(caminho)
    aviso = texto(""); c.addWidget(aviso)
    executar = QPushButton(tr("Executar" if confirmar_execucao else "Continuar"))
    executar.setObjectName("blue")
    localizar_btn = QPushButton(tr("Localizar executável"))
    baixar = QPushButton(tr("Download oficial")); baixar.setObjectName("blue")
    rever = QPushButton(tr("Verificar novamente"))
    for b in (executar, baixar, localizar_btn, rever):
        l.addWidget(b); b.setAutoDefault(False)
    fechar = QPushButton(tr("Cancelar")); fechar.setDefault(True); l.addWidget(fechar)
    def mostrar():
        estado.setText(("✓  " if found else "⚠  ") + tr("Ferramenta disponível" if found else "Ferramenta não encontrada"))
        estado_visual(estado,"sucesso" if found else "aviso")
        caminho.setVisible(found is not None)
        if found:
            caminho.setText(str(found)); caminho.setToolTip(str(found)); caminho.setCursorPosition(0)
        aviso.setText(("Será executada como administrador. Confira a procedência e a assinatura digital."
                        if confirmar_execucao else "A ferramenta será utilizada na consulta.")
                       if found else "Localize uma cópia existente ou abra a página oficial.")
        executar.setVisible(found is not None)
        for b in (localizar_btn, baixar, rever): b.setVisible(found is None)
        dlg.adjustSize()
    def atualizar():
        nonlocal found
        found = localizar(key)
        mostrar()
    def escolher():
        nonlocal found
        p = selecionar(dlg, key)
        if p:
            found = p
            mostrar()
    def aceitar():
        nonlocal found
        if not found or not _valid(found):
            atualizar()
            return
        dlg.accept()
    executar.clicked.connect(aceitar)
    fechar.clicked.connect(dlg.reject)
    baixar.clicked.connect(lambda: download(dlg, key))
    localizar_btn.clicked.connect(escolher)
    rever.clicked.connect(atualizar)
    class Revalidar(QObject):
        def eventFilter(self, obj, event):
            if event.type() == QEvent.WindowActivate and found is None:
                atualizar()
            return False
    filtro = Revalidar(dlg); dlg.installEventFilter(filtro)
    dlg.setMinimumWidth(430)
    mostrar()
    resultado = found if dlg.exec() == QDialog.Accepted else None
    dlg.deleteLater()
    return resultado

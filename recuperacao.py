"""Interface para o Windows File Recovery, sem recuperação automática."""
import os
import re
import subprocess as sp
from pathlib import Path
from PySide6.QtWidgets import QInputDialog, QMessageBox
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
import psutil


def recuperar(parent):
    exe = Path(os.getenv("LOCALAPPDATA", "")) / "Microsoft/WindowsApps/winfr.exe"
    if not exe.is_file():
        exe = next((Path(d.strip('"')) / "winfr.exe" for d in os.environ.get("PATH", "").split(os.pathsep)
                    if Path(d.strip('"')).is_absolute() and (Path(d.strip('"')) / "winfr.exe").is_file()), exe)
    if not exe.is_file():
        if QMessageBox.question(parent, "Windows File Recovery",
                "Instale o Windows File Recovery oficial da Microsoft gratuitamente pela Store. Abrir a página?") == QMessageBox.Yes:
            QDesktopServices.openUrl(QUrl("https://apps.microsoft.com/detail/9n26s50ln705"))
        return
    unidades = sorted({p.device[:2].upper() for p in psutil.disk_partitions(all=False)
                       if re.fullmatch(r"[A-Za-z]:", p.device[:2])})
    if len(unidades) < 2:
        QMessageBox.information(parent, "Recuperação", "Conecte outra unidade, preferencialmente um disco físico diferente.")
        return
    origem, ok = QInputDialog.getItem(parent, "Recuperação", "Unidade de origem (arquivos apagados):", unidades, 0, False)
    if not ok: return
    destino, ok = QInputDialog.getItem(parent, "Recuperação", "Unidade de destino (disco físico diferente recomendado):", [u for u in unidades if u != origem], 0, False)
    if not ok: return
    modo, ok = QInputDialog.getItem(parent, "Recuperação", "Modo: regular para NTFS recente; extensivo para os demais casos.", ["Regular", "Extensivo"], 0, False)
    if not ok: return
    extensao, ok = QInputDialog.getText(parent, "Recuperação", "Extensão a buscar (ex.: jpg, pdf; vazio para todos):")
    if not ok: return
    extensao = extensao.strip().lstrip(".")
    if extensao and not re.fullmatch(r"[A-Za-z0-9]{1,16}", extensao):
        QMessageBox.warning(parent, "Recuperação", "Extensão inválida."); return
    if QMessageBox.question(parent, "Confirmar recuperação",
        f"Origem: {origem}\nDestino: {destino}\nEvite gravar na origem. O WinFR abrirá um console para confirmação e progresso. Não há garantia de recuperação.") != QMessageBox.Yes:
        return
    args = [str(exe), origem, destino, "/regular" if modo == "Regular" else "/extensive"]
    if extensao: args += ["/n", "*." + extensao]
    try:
        sp.Popen(args, creationflags=sp.CREATE_NEW_CONSOLE)
    except OSError as exc:
        QMessageBox.warning(parent, "Recuperação", str(exc))

"""Seleção de ferramentas e pacotes. Nenhum comando é executado aqui."""
import json
import unicodedata
from idioma import tr

from PySide6.QtCore import Qt, QSaveFile, QIODevice, QFileInfo, QSize
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
import hashlib
import os
import re
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QComboBox, QCheckBox, QFileIconProvider,
)

CATALOGO = {
    "Navegadores": {"Google Chrome": "Google.Chrome", "Firefox": "Mozilla.Firefox", "Brave": "Brave.Brave"},
    "Utilitários": {"7-Zip": "7zip.7zip", "WinRAR": "RARLab.WinRAR", "PowerToys": "Microsoft.PowerToys"},
    "Multimídia": {"VLC": "VideoLAN.VLC", "OBS Studio": "OBSProject.OBSStudio", "Audacity": "Audacity.Audacity"},
    "Desenvolvimento": {"Visual Studio Code": "Microsoft.VisualStudioCode", "Git": "Git.Git", "Python 3.12": "Python.Python.3.12"},
    "Produtividade": {"LibreOffice": "TheDocumentFoundation.LibreOffice", "Notepad++": "Notepad++.Notepad++"},
    "Comunicação": {"Discord": "Discord.Discord", "Telegram": "Telegram.TelegramDesktop"},
    "Jogos": {"Steam": "Valve.Steam"},
}

CATALOGO_EXTRA = {
    "Navegadores": {"Opera": "Opera.Opera", "Vivaldi": "Vivaldi.Vivaldi", "Chromium": "Hibbiki.Chromium"},
    "Utilitários": {"Everything":"voidtools.Everything", "Rufus":"Rufus.Rufus", "CPU-Z":"CPUID.CPU-Z", "GPU-Z":"TechPowerUp.GPU-Z", "CrystalDiskInfo":"CrystalDewWorld.CrystalDiskInfo", "HWiNFO":"REALiX.HWiNFO", "TreeSize Free":"JAMSoftware.TreeSize.Free", "SumatraPDF":"SumatraPDF.SumatraPDF", "ShareX":"ShareX.ShareX", "KeePass":"DominikReichl.KeePass"},
    "Multimídia": {"HandBrake":"HandBrake.HandBrake", "GIMP":"GIMP.GIMP", "Krita":"KDE.Krita", "Inkscape":"Inkscape.Inkscape", "Blender":"BlenderFoundation.Blender", "Paint.NET":"dotPDN.PaintDotNet", "Spotify":"Spotify.Spotify", "AIMP":"AIMP.AIMP", "MusicBee":"MusicBee.MusicBee"},
    "Desenvolvimento": {"Node.js":"OpenJS.NodeJS.LTS","GitHub Desktop":"GitHub.GitHubDesktop","PowerShell":"Microsoft.PowerShell","Windows Terminal":"Microsoft.WindowsTerminal","Docker Desktop":"Docker.DockerDesktop","Postman":"Postman.Postman","DBeaver":"DBeaver.DBeaver.Community","Visual Studio Community":"Microsoft.VisualStudio.2022.Community","Sublime Text":"SublimeHQ.SublimeText.4"},
    "Produtividade": {"OpenOffice":"Apache.OpenOffice","Obsidian":"Obsidian.Obsidian","Notion":"Notion.Notion","Thunderbird":"Mozilla.Thunderbird","PDF24":"geeksoftwareGmbH.PDF24Creator"},
    "Comunicação": {"Zoom":"Zoom.Zoom","Signal":"OpenWhisperSystems.Signal","TeamViewer":"TeamViewer.TeamViewer","AnyDesk":"AnyDeskSoftwareGmbH.AnyDesk","Microsoft Teams":"Microsoft.Teams"},
    "Jogos": {"Epic Games Launcher":"EpicGames.EpicGamesLauncher","GOG Galaxy":"GOG.Galaxy","EA app":"ElectronicArts.EADesktop","Ubisoft Connect":"Ubisoft.Connect","Battle.net":"Blizzard.BattleNet"},
}


def normalizar(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.casefold())
                   if not unicodedata.combining(c))

def icones_locais():
    """Ícones reais dos programas instalados; nunca baixa imagens da Internet."""
    if os.name != "nt":
        return {}
    import ctypes
    import winreg
    icons = {}
    chave = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(hive, chave, 0, winreg.KEY_READ | view) as root:
                    for i in range(winreg.QueryInfoKey(root)[0]):
                        try:
                            with winreg.OpenKey(root, winreg.EnumKey(root, i)) as app:
                                nome = winreg.QueryValueEx(app, "DisplayName")[0]
                                raw = winreg.QueryValueEx(app, "DisplayIcon")[0]
                                path = Path(os.path.expandvars(re.sub(r",\s*-?\d+$", "", str(raw)).strip('"')))
                                # Não consultar compartilhamentos, caminhos relativos ou unidades de rede.
                                if not path.is_absolute() or not path.drive or path.drive.startswith("\\"):
                                    continue
                                if ctypes.windll.kernel32.GetDriveTypeW(path.anchor) != 3:
                                    continue
                                if path.suffix.lower() not in (".exe", ".ico") or not path.is_file():
                                    continue
                                icons[normalizar(str(nome))] = str(path)
                        except (OSError, ValueError, TypeError):
                            continue
            except OSError:
                continue
    return icons

def icone_pacote(nome, ident, locais, provider):
    nome = nome.split("  •  ")[0]
    match = normalizar(nome)
    path = locais.get(match)
    if path:
        icon = provider.icon(QFileInfo(path))
        if not icon.isNull():
            return icon
    # Monograma próprio e neutro para apps ainda não instalados.
    paleta = ("#315c8a", "#466c78", "#605b95", "#785478", "#356e60", "#835d45")
    cor = paleta[hashlib.sha256(ident.encode()).digest()[0] % len(paleta)]
    pix = QPixmap(36, 36); pix.fill(Qt.transparent)
    p = QPainter(pix); p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen); p.setBrush(QColor(cor)); p.drawRoundedRect(1,1,34,34,8,8)
    p.setPen(QColor("#ffffff")); font = QFont("Segoe UI", 11, QFont.DemiBold); p.setFont(font)
    partes = nome.split()
    iniciais = ((partes[0][0] + partes[1][0]) if len(partes) > 1 else nome[:2]).upper() if nome else "?"
    p.drawText(pix.rect(), Qt.AlignCenter, iniciais)
    p.end()
    return QIcon(pix)


class Seletor(QDialog):
    def __init__(self, parent, titulo, registros, pacotes=False, favoritos=None, remoto=True, mais=None):
        super().__init__(parent)
        self.setWindowTitle(tr(titulo))
        self.resize(620, 470)
        self.pacotes = pacotes
        self.remoto = remoto
        self.favoritos = favoritos
        self.mais = list(mais or [])
        self.consulta = ""
        self.escolha = None
        layout = QVBoxLayout(self)
        filtros = QHBoxLayout()
        layout.addLayout(filtros)
        self.busca = QLineEdit()
        self.busca.setClearButtonEnabled(True)
        self.busca.setPlaceholderText("Filtrar por nome ou descrição…")
        filtros.addWidget(self.busca, 1)
        self.grupo = QComboBox()
        self.grupo.setVisible(len({r[0] for r in registros}) > 1)
        self.grupo.addItems(["Todas as categorias", *dict.fromkeys(r[0] for r in registros)])
        filtros.addWidget(self.grupo)
        self.somente = QCheckBox(tr("Somente favoritas"))
        if favoritos is not None:
            layout.addWidget(self.somente)
        self.lista = QListWidget()
        self.lista.setAlternatingRowColors(True)
        self.icones = icones_locais() if pacotes and remoto else {}
        self.icon_provider = QFileIconProvider()
        self.lista.setIconSize(QSize(32, 32))
        layout.addWidget(self.lista)
        self.detalhe = QLabel()
        self.detalhe.setTextFormat(Qt.PlainText)
        self.detalhe.setWordWrap(True)
        layout.addWidget(self.detalhe)
        rodape = QHBoxLayout()
        layout.addLayout(rodape)
        self.extra = QPushButton()
        if favoritos is not None or pacotes:
            rodape.addWidget(self.extra)
            self.extra.clicked.connect(self.alternar)
        if pacotes:
            self.limpar = QPushButton(tr("Limpar seleção"))
            self.limpar.clicked.connect(self.desmarcar)
            rodape.addWidget(self.limpar)
        self.vermais = QPushButton(tr("Ver mais"))
        self.vermais.setVisible(bool(self.mais))
        self.vermais.clicked.connect(self.adicionar_mais)
        rodape.addWidget(self.vermais)
        rodape.addStretch()
        self.abrir = QPushButton("Revisar seleção" if pacotes else "Abrir ferramenta")
        self.abrir.setObjectName("blue")
        self.abrir.clicked.connect(self.aceitar)
        rodape.addWidget(self.abrir)
        cancelar = QPushButton(tr("Cancelar"))
        cancelar.clicked.connect(self.reject)
        rodape.addWidget(cancelar)
        for botao in self.findChildren(QPushButton):
            botao.setAutoDefault(False)
        self.adicionar(registros)
        self.busca.textChanged.connect(self.filtrar)
        self.grupo.currentIndexChanged.connect(self.filtrar)
        self.somente.toggled.connect(self.filtrar)
        self.lista.currentItemChanged.connect(self.atualizar)
        self.lista.itemChanged.connect(self.atualizar)
        self.filtrar()
        self.busca.setFocus()

    def adicionar(self, registros):
        for grupo, nome, chave, dica in registros:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, (grupo, nome, chave, dica))
            item.setToolTip(dica)
            if self.pacotes and self.remoto:
                item.setIcon(icone_pacote(nome, chave, self.icones, self.icon_provider))
            if self.pacotes:
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Unchecked)
            self.lista.addItem(item)
    def adicionar_mais(self):
        lote,self.mais=self.mais[:25],self.mais[25:]
        self.adicionar(lote)
        self.vermais.setVisible(bool(self.mais))
        self.filtrar()

    def itens(self):
        return [self.lista.item(i) for i in range(self.lista.count())]

    def selecionados(self):
        return [i.data(Qt.UserRole)[2] for i in self.itens() if i.checkState() == Qt.Checked]

    def filtrar(self):
        termos = normalizar(self.busca.text()).split()
        self.lista.blockSignals(True)
        visiveis = []
        for item in self.itens():
            grupo, nome, chave, dica = item.data(Qt.UserRole)
            favorito = chave in (self.favoritos or set())
            item.setText(("★  " if favorito else "") + nome + "   •   " + grupo)
            texto = normalizar(" ".join((grupo, nome, chave, dica)))
            mostrar = (not self.grupo.currentIndex() or grupo == self.grupo.currentText())
            mostrar &= favorito or not self.somente.isChecked()
            mostrar &= all(t in texto for t in termos)
            item.setHidden(not mostrar)
            if mostrar:
                visiveis.append(item)
        if self.lista.currentItem() not in visiveis:
            self.lista.setCurrentRow(self.lista.row(visiveis[0]) if visiveis else -1)
        self.lista.blockSignals(False)
        self.atualizar()

    def atualizar(self):
        item = self.lista.currentItem()
        valido = item is not None and not item.isHidden()
        dados = item.data(Qt.UserRole) if valido else None
        self.detalhe.setText(dados[3] if dados else "Nenhum resultado para estes filtros.")
        if self.pacotes:
            n = len(self.selecionados())
            self.abrir.setText(f"Revisar seleção ({n})")
            self.abrir.setEnabled(n > 0)
            self.limpar.setEnabled(bool(n))
            self.extra.setVisible(self.remoto)
            self.extra.setText(tr("Pesquisar no WinGet"))
            self.extra.setEnabled(bool(self.busca.text().strip()) and not n)
        else:
            self.abrir.setEnabled(valido)
            self.extra.setEnabled(valido)
            self.extra.setText("Remover dos favoritos" if dados and dados[2] in (self.favoritos or set())
                               else "Adicionar aos favoritos")

    def desmarcar(self):
        self.lista.blockSignals(True)
        for item in self.itens():
            item.setCheckState(Qt.Unchecked)
        self.lista.blockSignals(False)
        self.atualizar()

    def alternar(self):
        if self.pacotes:
            self.consulta = self.busca.text().strip()
            self.accept()
        elif self.extra.isEnabled():
            self.favoritos.symmetric_difference_update({self.lista.currentItem().data(Qt.UserRole)[2]})
            self.filtrar()

    def aceitar(self):
        if self.abrir.isEnabled():
            if not self.pacotes:
                self.escolha = self.lista.currentItem().data(Qt.UserRole)[2]
            self.accept()


def ler_favoritos(path, validos):
    try:
        dados = json.loads(path.read_text(encoding="utf8"))
        if isinstance(dados, list):
            return {x for x in dados if isinstance(x, str) and x in validos}
    except (OSError, ValueError):
        pass
    return set()


def salvar_favoritos(path, favoritos):
    path.parent.mkdir(exist_ok=True)
    arquivo = QSaveFile(str(path))
    dados = json.dumps(sorted(favoritos), ensure_ascii=False).encode()
    if not arquivo.open(QIODevice.WriteOnly) or arquivo.write(dados) != len(dados) or not arquivo.commit():
        raise OSError(arquivo.errorString())

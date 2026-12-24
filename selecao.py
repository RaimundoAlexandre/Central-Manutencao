"""Seleção de ferramentas e pacotes. Nenhum comando é executado aqui."""
import json
import unicodedata
from idioma import tr

from PySide6.QtCore import Qt, QSaveFile, QIODevice, QFileInfo, QSize, QUrl, QBuffer, QByteArray, QTimer, QEvent
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from PySide6.QtGui import QImageReader
from sistema import ASSETS, DATA
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
import hashlib
import os
import re
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QListView, QPushButton, QComboBox, QCheckBox, QFileIconProvider,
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
                                def value(key):
                                    try: return str(winreg.QueryValueEx(app,key)[0])
                                    except OSError: return ""
                                raw=value("DisplayIcon")
                                raw=re.sub(r",\s*-?\d+$","",raw).strip().strip('"')
                                candidates=[Path(os.path.expandvars(raw))]
                                loc=value("InstallLocation").strip().strip('"')
                                if loc:
                                    base=Path(os.path.expandvars(loc))
                                    short=re.sub(r"\s+[0-9].*$","",str(nome)).strip()
                                    candidates.extend([base/(short+".exe"),base/(short.replace(" ","")+".exe")])
                                # Fallback explícito para WinRAR, inclusive versões registradas.
                                if normalizar(str(nome)).startswith("winrar"):
                                    candidates.append(Path(os.getenv("ProgramFiles","C:/Program Files"))/"WinRAR/WinRAR.exe")
                                for path in candidates:
                                    if not path.is_absolute() or not path.drive or path.drive.startswith("\\"):
                                        continue
                                    if ctypes.windll.kernel32.GetDriveTypeW(path.anchor)!=3:
                                        continue
                                    if path.suffix.lower() not in (".exe",".ico") or not path.is_file():
                                        continue
                                    icons[normalizar(str(nome))]=str(path)
                                    break
                        except (OSError, ValueError, TypeError):
                            continue
            except OSError:
                continue
    return icons

def icone_pacote(nome, ident, locais, provider):
    nome = nome.split("  •  ")[0]
    match = normalizar(nome)
    path = locais.get(match)
    if not path:
        # Versões e arquitetura no nome registrado, sem associação por substring arbitrária.
        keys=[k for k in locais if k.startswith(match+" ") and re.match(r"^(?:[0-9v(]|64-bit|32-bit|x64|x86)", k[len(match)+1:])]
        if len(keys)==1: path=locais[keys[0]]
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


# Fontes oficiais; falhas de rede ou ausência de favicon mantêm o monograma.
DOMINIOS = {
    "google.chrome":"www.google.com","mozilla.firefox":"www.mozilla.org","brave.brave":"brave.com",
    "7zip.7zip":"www.7-zip.org","rarlab.winrar":"www.rarlab.com","microsoft.powertoys":"learn.microsoft.com",
    "videolan.vlc":"www.videolan.org","obsproject.obsstudio":"obsproject.com","audacity.audacity":"www.audacityteam.org",
    "microsoft.visualstudiocode":"code.visualstudio.com","git.git":"git-scm.com","python.python.3.12":"www.python.org",
    "thedocumentfoundation.libreoffice":"www.libreoffice.org","notepad++.notepad++":"notepad-plus-plus.org",
    "discord.discord":"discord.com","telegram.telegramdesktop":"desktop.telegram.org","valve.steam":"store.steampowered.com",
    "opera.opera":"www.opera.com","vivaldi.vivaldi":"vivaldi.com","voidtools.everything":"www.voidtools.com",
    "rufus.rufus":"rufus.ie","blenderfoundation.blender":"www.blender.org","gimp.gimp":"www.gimp.org",
    "kde.krita":"krita.org","inkscape.inkscape":"inkscape.org","spotify.spotify":"www.spotify.com",
    "obsidian.obsidian":"obsidian.md","signal.signal":"signal.org","openwhispersystems.signal":"signal.org",
    "github.githubdesktop":"desktop.github.com","openjs.nodejs.lts":"nodejs.org","docker.dockerdesktop":"www.docker.com",
}
def ler_icone(raw):
    if len(raw)>256*1024 or not raw.startswith((b"\x89PNG\r\n\x1a\n",b"\0\0\1\0")): return QIcon()
    buf=QBuffer();buf.setData(QByteArray(raw));buf.open(QIODevice.ReadOnly)
    reader=QImageReader(buf)
    size=reader.size()
    if not size.isValid() or size.width()>512 or size.height()>512: return QIcon()
    img=reader.read()
    return QIcon(QPixmap.fromImage(img)) if not img.isNull() else QIcon()

class Seletor(QDialog):
    def __init__(self, parent, titulo, registros, pacotes=False, favoritos=None, remoto=True, mais=None, app_icons=False):
        super().__init__(parent)
        self.setWindowTitle(tr(titulo))
        self.resize(880 if pacotes and remoto else 620, 510 if pacotes and remoto else 470)
        self.pacotes = pacotes
        self.remoto = remoto
        self.favoritos = favoritos
        self.mais = list(mais or [])
        self.consulta = ""
        self.escolha = None
        layout = QVBoxLayout(self)
        if pacotes and remoto:
            from componentes import painel
            painel(layout,titulo,"Selecione aplicativos e revise antes de instalar.","package")
        elif favoritos is not None:
            from componentes import painel
            painel(layout,titulo,"Encontre ferramentas e gerencie favoritos.","search")
        filtros = QHBoxLayout()
        layout.addLayout(filtros)
        self.busca = QLineEdit()
        self.busca.setClearButtonEnabled(True)
        self.busca.setPlaceholderText("Filtrar por nome ou descrição…")
        filtros.addWidget(self.busca, 1)
        self.grupo = QComboBox()
        self.grupo.setVisible(len({r[0] for r in [*registros,*self.mais]}) > 1)
        self.grupo.addItem(tr("Todas as categorias"),None)
        for grupo in dict.fromkeys(r[0] for r in [*registros,*self.mais]):
            self.grupo.addItem(tr(grupo) if favoritos is not None else grupo,grupo)
        filtros.addWidget(self.grupo)
        self.somente = QCheckBox(tr("Somente favoritas"))
        if favoritos is not None:
            layout.addWidget(self.somente)
        self.lista = QListWidget()
        self.lista.setAlternatingRowColors(True)
        self.lista.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lista.setTextElideMode(Qt.ElideRight)
        self.app_icons = app_icons or (pacotes and remoto)
        self.icones = icones_locais() if self.app_icons else {}
        self.network = QNetworkAccessManager(self) if self.app_icons else None
        self.ico_pendentes = {}
        self.ico_falhas = set()
        self.ico_solicitados = set()
        # Carrega ícones remotos apenas para cartões no viewport; nunca bloqueia a pesquisa.
        self.ico_timer=QTimer(self);self.ico_timer.setSingleShot(True);self.ico_timer.setInterval(120)
        self.ico_timer.timeout.connect(self.icones_visiveis)
        if self.app_icons:
            self.lista.viewport().installEventFilter(self)
            self.lista.verticalScrollBar().valueChanged.connect(lambda _:self.ico_timer.start())
        self.icon_provider = QFileIconProvider()
        self.lista.setIconSize(QSize(32, 32))
        if pacotes and remoto:
            from componentes import configurar_grade
            configurar_grade(self.lista, 375, 62)
        layout.addWidget(self.lista)
        self.detalhe = QLabel()
        self.detalhe.setTextFormat(Qt.PlainText)
        self.detalhe.setWordWrap(True)
        layout.addWidget(self.detalhe)
        self.contagem=QLabel();self.contagem.setObjectName("sub")
        if pacotes:layout.addWidget(self.contagem)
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
            if self.app_icons:
                item.setIcon(icone_pacote(nome, chave, self.icones, self.icon_provider))

            elif self.favoritos is not None:
                from catalogo_acoes import GRUPO_ACAO, ICONES
                from componentes import icone
                from dicas import icone_acao
                if chave in GRUPO_ACAO:
                    item.setIcon(icone(icone_acao(chave,ICONES[GRUPO_ACAO[chave]])))
            if self.pacotes:
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Unchecked)
            self.lista.addItem(item)
    def eventFilter(self,obj,event):
        """Atualiza ícones ao redimensionar a lista, com debounce curto."""
        if obj is self.lista.viewport() and event.type() in (QEvent.Resize,QEvent.Show) and self.app_icons:
            self.ico_timer.start()
        return super().eventFilter(obj,event)

    def icones_visiveis(self):
        """Limita solicitações aos itens realmente visíveis e evita repetição."""
        if not self.isVisible() or not self.app_icons:return
        area=self.lista.viewport().rect()
        for item in self.itens():
            if item.isHidden() or not self.lista.visualItemRect(item).intersects(area):continue
            _,nome,chave,_=item.data(Qt.UserRole)
            if chave in self.ico_solicitados:continue
            self.ico_solicitados.add(chave);self.icone_online(item,nome,chave)

    def icone_online(self,item,nome,chave):
        # Solicita favicon oficial somente para itens sem ícone no Windows.
        match=normalizar(nome.split("  •  ")[0])
        if match in self.icones or any(k.startswith(match+" ") for k in self.icones): return
        host=DOMINIOS.get(chave.casefold())
        if not host: return
        cache=DATA/"icones"/(hashlib.sha256(chave.casefold().encode()).hexdigest()+".png")
        try:
            if cache.is_file() and cache.stat().st_size<256*1024:
                ico=ler_icone(cache.read_bytes())
                if not ico.isNull(): item.setIcon(ico);return
        except OSError: pass
        if chave in self.ico_falhas: return
        if chave in self.ico_pendentes:
            self.ico_pendentes[chave].append(item);return
        self.ico_pendentes[chave]=[item]
        req=QNetworkRequest(QUrl("https://"+host+"/favicon.ico"))
        req.setAttribute(QNetworkRequest.RedirectPolicyAttribute,QNetworkRequest.SameOriginRedirectPolicy)
        req.setTransferTimeout(5000)
        reply=self.network.get(req)
        reply.readyRead.connect(lambda: reply.abort() if reply.bytesAvailable()>256*1024 else None)
        def done():
            itens=self.ico_pendentes.pop(chave,[])
            try:
                if reply.error()!=QNetworkReply.NoError or reply.bytesAvailable()>256*1024: return
                ico=ler_icone(bytes(reply.readAll()))
                if ico.isNull(): return
                for it in itens: it.setIcon(ico)
                try:
                    cache.parent.mkdir(parents=True,exist_ok=True)
                    ico.pixmap(48,48).save(str(cache),"PNG")
                except OSError: pass
            finally:
                self.ico_falhas.add(chave)
                reply.deleteLater()
        reply.finished.connect(done)

    def marcar_instalados(self, rows):
        """Atualiza somente a indicação do inventário; nunca altera a seleção."""
        if isinstance(rows,Exception):
            self.detalhe.setToolTip("Inventário indisponível; a lista do catálogo continua utilizável.")
            return
        ids={r[1].casefold() for r in rows if len(r)>1}
        def marcar(r):
            g,n,k,d=r
            return (g,n+("  •  Instalado" if k.casefold() in ids and not n.endswith("  •  Instalado") else ""),k,d)
        for item in self.itens():
            item.setData(Qt.UserRole,marcar(item.data(Qt.UserRole)))
        self.mais=[marcar(r) for r in self.mais]
        self.filtrar()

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
        # A pesquisa local abrange também os aplicativos ainda não expandidos.
        if self.pacotes and self.remoto and self.mais and (termos or self.grupo.currentIndex()):
            grupo=self.grupo.currentData()
            novos=[r for r in self.mais if (grupo is None or r[0]==grupo)
                   and all(t in normalizar(" ".join(r)) for t in termos)]
            if novos:
                ids={r[2] for r in novos};self.mais=[r for r in self.mais if r[2] not in ids]
                self.adicionar(novos);self.vermais.setVisible(bool(self.mais))
        visiveis = []
        for item in self.itens():
            grupo, nome, chave, dica = item.data(Qt.UserRole)
            favorito = chave in (self.favoritos or set())
            item.setText(("★  " if favorito else "") + (tr(nome) if self.favoritos is not None else nome) + ("   •   " + (tr(grupo) if self.favoritos is not None else grupo) if self.grupo.count()>2 else ""))
            texto = normalizar(" ".join((grupo, nome, chave, dica, tr(grupo), tr(nome))))
            mostrar = (not self.grupo.currentIndex() or grupo == self.grupo.currentData())
            mostrar &= favorito or not self.somente.isChecked()
            mostrar &= all(t in texto for t in termos)
            item.setHidden(not mostrar)
            if mostrar:
                visiveis.append(item)
        if self.lista.currentItem() not in visiveis:
            self.lista.setCurrentRow(self.lista.row(visiveis[0]) if visiveis else -1)
        self.lista.blockSignals(False)
        self.atualizar()
        if self.app_icons:self.ico_timer.start()

    def atualizar(self):
        item = self.lista.currentItem()
        valido = item is not None and not item.isHidden()
        dados = item.data(Qt.UserRole) if valido else None
        self.detalhe.setText((tr(dados[1]) + "\n" + (dados[3] if dados[3]!=dados[2] else "Aplicativo do catálogo WinGet")) if dados else "Nenhum resultado para estes filtros.")
        self.detalhe.setToolTip(dados[2] if dados else "")
        if self.pacotes:
            n = len(self.selecionados())
            visiveis=sum(not i.isHidden() for i in self.itens())
            ocultos=sum(i.isHidden() and i.checkState()==Qt.Checked for i in self.itens())
            self.contagem.setText(f"{visiveis} aplicativo(s) exibido(s) • {n} selecionado(s)"+(f" ({ocultos} fora do filtro)" if ocultos else ""))
            self.abrir.setText(f"{'Instalar selecionados' if self.remoto else 'Revisar seleção'} ({n})")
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
            aliases={"Verificar SFC":"Verificar integridade","Verificar DISM":"Verificar integridade",
                     "Reparar SFC":"Reparar Windows","Reparar DISM":"Reparar Windows",
                     "Verificar e Reparar Windows":"Verificar integridade",
                     "Rastrear rota":"Rotas de rede","Instalar com WinGet":"Instalar aplicativos","Instalador DirectX":"Atualizar DirectX"}
            # Atualizações devem reaproveitar favoritos das ferramentas agrupadas.
            aliases.update({x:"Limpeza completa" for x in (
                "Arquivos temporários","Pasta temporária","Temporários Windows","Limpeza de disco",
                "Esvaziar lixeira","Cache da Store","Pasta Prefetch","Limpeza seletiva","Limpeza de componentes")})
            aliases.update({x:"Gerenciar aplicativos" for x in (
                "Desinstalar programas","Programas instalados","Atualizar com WinGet",
                "Detalhes dos aplicativos","Desinstalar com WinGet","Revisar resíduos de aplicativos")})
            from catalogo_acoes import INTERNAS
            aliases.update(INTERNAS)
            aliases.update({x:"Energia" for x in ("Planos de energia","Tela e suspensão","Diagnóstico energético","Hibernação")})
            aliases.update({x:"Jogos e gráficos" for x in ("Modo de Jogo","Xbox Game Bar","Gráficos e HAGS")})
            aliases.update({x:"Reparar interface" for x in ("Reparar barra de tarefas","Atualizar ícones")})
            return {aliases.get(x,x) for x in dados if isinstance(x,str) and aliases.get(x,x) in validos}
    except (OSError, ValueError):
        pass
    return set()


def salvar_favoritos(path, favoritos):
    path.parent.mkdir(exist_ok=True)
    arquivo = QSaveFile(str(path))
    dados = json.dumps(sorted(favoritos), ensure_ascii=False).encode()
    if not arquivo.open(QIODevice.WriteOnly) or arquivo.write(dados) != len(dados) or not arquivo.commit():
        raise OSError(arquivo.errorString())

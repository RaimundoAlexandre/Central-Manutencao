"""Seleção de ferramentas e pacotes. Nenhum comando é executado aqui."""
import json
import unicodedata

from PySide6.QtCore import Qt, QSaveFile, QIODevice
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QComboBox, QCheckBox,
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


def normalizar(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.casefold())
                   if not unicodedata.combining(c))


class Seletor(QDialog):
    def __init__(self, parent, titulo, registros, pacotes=False, favoritos=None, remoto=True):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.resize(620, 470)
        self.pacotes = pacotes
        self.remoto = remoto
        self.favoritos = favoritos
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
        self.somente = QCheckBox("Somente favoritas")
        if favoritos is not None:
            layout.addWidget(self.somente)
        self.lista = QListWidget()
        self.lista.setAlternatingRowColors(True)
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
            self.limpar = QPushButton("Limpar seleção")
            self.limpar.clicked.connect(self.desmarcar)
            rodape.addWidget(self.limpar)
        rodape.addStretch()
        self.abrir = QPushButton("Revisar seleção" if pacotes else "Abrir ferramenta")
        self.abrir.setObjectName("blue")
        self.abrir.clicked.connect(self.aceitar)
        rodape.addWidget(self.abrir)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        rodape.addWidget(cancelar)
        for botao in self.findChildren(QPushButton):
            botao.setAutoDefault(False)
        for grupo, nome, chave, dica in registros:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, (grupo, nome, chave, dica))
            item.setToolTip(dica)
            if pacotes:
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Unchecked)
            self.lista.addItem(item)
        self.busca.textChanged.connect(self.filtrar)
        self.grupo.currentIndexChanged.connect(self.filtrar)
        self.somente.toggled.connect(self.filtrar)
        self.lista.currentItemChanged.connect(self.atualizar)
        self.lista.itemChanged.connect(self.atualizar)
        self.filtrar()
        self.busca.setFocus()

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
            self.extra.setText("Pesquisar no WinGet")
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

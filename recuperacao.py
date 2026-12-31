"""Tela integrada de busca e recuperação, com tabela virtualizada e trabalho assíncrono."""
from threading import Event
from pathlib import Path, PureWindowsPath
from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Signal, QThread, QStandardPaths
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QComboBox, QLineEdit,
                               QTableView, QHeaderView, QInputDialog, QAbstractItemView, QFileDialog)
from componentes import box, label, button, painel, barra_progresso, icone, RotuloElidido
from consultas_windows import formatar
from idioma import tr
import recuperacao_motor as motor

CATEGORIAS = {
    "Imagens": ({"jpg", "jpeg", "png", "gif", "bmp", "webp", "heic", "tif", "tiff", "ico", "raw"}, "image"),
    "Documentos": ({"txt", "pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "odt", "csv", "rtf", "md"}, "file"),
    "Vídeos": ({"mp4", "avi", "mkv", "mov", "wmv", "webm", "mpeg", "m4v"}, "media"),
    "Áudios": ({"mp3", "wav", "flac", "ogg", "aac", "m4a", "wma"}, "speaker"),
    "Compactados": ({"zip", "rar", "7z", "gz", "tar", "iso"}, "package"),
    "Programas": ({"exe", "msi", "dll", "bat", "py", "js", "sys"}, "cpu"),
}


def categoria(r):
    """Classifica por extensão, sem abrir arquivos nem gerar miniaturas."""
    ext = r.extensao.lstrip(".")
    return next((k for k, (exts, _) in CATEGORIAS.items() if ext in exts), "Outros")


class Modelo(QAbstractTableModel):
    """Mantém somente registros e seleção; Qt desenha as linhas visíveis."""
    alterado = Signal()
    colunas = ("", "Nome do arquivo", "Local original", "Tamanho", "Situação")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.registros = []
        self.selecionados = set()
        self.situacoes = {}
        self.possiveis = 0
        self.indices = {}
        self.icones = {k: icone(v[1]) for k, v in CATEGORIAS.items()}
        self.icones["Outros"] = icone("file")

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.registros)

    def columnCount(self, parent=QModelIndex()):
        return len(self.colunas)

    def headerData(self, secao, orientacao, papel=Qt.DisplayRole):
        if orientacao == Qt.Horizontal and papel == Qt.DisplayRole:
            return self.colunas[secao]
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        r = self.registros[index.row()]
        c = index.column()
        if role == Qt.CheckStateRole and c == 0 and r.possivel and r not in self.situacoes:
            return Qt.Checked if r in self.selecionados else Qt.Unchecked
        if role == Qt.DecorationRole and c == 1:
            return self.icones[categoria(r)]
        situacao = self.situacoes.get(r, "Possível" if r.possivel else "Indisponível / incerto")
        if role == Qt.DisplayRole:
            return ("", r.nome, r.local, formatar("Size", r.tamanho), situacao)[c]
        if role == Qt.ToolTipRole:
            return f"{r.original or r.caminho}\n{situacao}"
        return None

    def flags(self, index):
        flags = super().flags(index)
        if index.isValid() and index.column() == 0:
            r = self.registros[index.row()]
            if r.possivel and r not in self.situacoes:
                flags |= Qt.ItemIsUserCheckable
        return flags

    def setData(self, index, value, role=Qt.EditRole):
        if role != Qt.CheckStateRole or not self.flags(index) & Qt.ItemIsUserCheckable:
            return False
        r = self.registros[index.row()]
        if value == Qt.Checked or value == Qt.Checked.value:
            self.selecionados.add(r)
        else:
            self.selecionados.discard(r)
        self.dataChanged.emit(index, index, [Qt.CheckStateRole])
        self.alterado.emit()
        return True

    def limpar(self):
        """Reinicia resultados ao mudar unidade ou iniciar nova busca."""
        self.beginResetModel()
        self.registros.clear()
        self.indices.clear()
        self.selecionados.clear()
        self.situacoes.clear()
        self.possiveis = 0
        self.endResetModel()
        self.alterado.emit()

    def adicionar(self, lote):
        """Insere lotes sem recriar a tabela nem perder seleções."""
        unicos = []
        vistos = set()
        for r in lote:
            if r not in self.indices and r not in vistos:
                unicos.append(r)
                vistos.add(r)
        if not unicos:
            return
        self.beginInsertRows(QModelIndex(), len(self.registros), len(self.registros)+len(unicos)-1)
        for r in unicos:
            self.indices[r] = len(self.registros)
            self.registros.append(r)
            self.possiveis += int(r.possivel)
        self.endInsertRows()
        self.alterado.emit()

    def resultado(self, r, situacao):
        """Atualiza somente a linha correspondente ao arquivo processado."""
        self.situacoes[r] = situacao
        self.selecionados.discard(r)
        i = self.indices[r]
        self.dataChanged.emit(self.index(i, 0), self.index(i, 4))
        self.alterado.emit()


class Filtro(QSortFilterProxyModel):
    """Filtra localmente sem reler o dispositivo."""
    termo = ""
    grupo = "Todos"

    def filterAcceptsRow(self, row, parent):
        r = self.sourceModel().registros[row]
        return (self.grupo == "Todos" or categoria(r) == self.grupo) and (
            not self.termo or (r.extensao == self.termo if self.termo.startswith(".") else self.termo in r.nome.casefold()))

    def mudar(self, termo, grupo):
        self.termo, self.grupo = termo.strip().casefold(), grupo
        self.invalidateFilter()


class Trabalho(QThread):
    """Entrega lotes e resultados na thread gráfica, sem bloquear navegação."""
    lote = Signal(object)
    progresso = Signal(int, int, object, str)
    resultado = Signal(object)

    def __init__(self, fn, parent):
        super().__init__(parent)
        self.fn = fn
        self.cancelar = Event()

    def run(self):
        try:
            r = self.fn(self)
        except Exception as erro:
            r = erro
        self.resultado.emit(r)


class TelaRecuperacao(QDialog):
    """Fluxo de duas ações: pesquisar excluídos e recuperar a seleção."""
    def __init__(self, parent, carregar=True):
        super().__init__(parent)
        self.setWindowTitle(tr("Recuperar arquivos apagados"))
        self.resize(960, 550)
        self.job = None
        self.modo = ""
        self.unidades = []
        self.escopo = ""
        self.pasta_escolhida = ""
        self.lixeira = False
        l = QVBoxLayout(self)
        painel(l, "Recuperar arquivos apagados", "Busque arquivos excluídos e recupere em outro disco físico.", "history")
        top = QHBoxLayout()
        top.addWidget(label("Unidade de origem"))
        self.origem = QComboBox()
        top.addWidget(self.origem, 1)
        self.buscar = button("Buscar arquivos", self.iniciar_busca, "search")
        top.addWidget(self.buscar)
        l.addLayout(top)
        local = QHBoxLayout()
        local.addWidget(label("Local da busca"))
        self.local_busca = QComboBox()
        self.local_busca.addItems(["Unidade inteira", "Pasta específica", "Lixeira esvaziada", "Imagens", "Documentos", "Downloads"])
        local.addWidget(self.local_busca)
        self.pasta_rotulo = RotuloElidido("Todas as pastas", "sub")
        local.addWidget(self.pasta_rotulo, 1)
        self.escolher = button("Escolher pasta", self.escolher_pasta, "file")
        self.escolher.hide()
        local.addWidget(self.escolher)
        l.addLayout(local)
        cards = QHBoxLayout()
        self.contadores = []
        for titulo in ("Encontrados", "Possíveis", "Comprometidos / incertos"):
            c = box(cards, weight=1)
            c.addWidget(label(titulo, "sub"))
            n = label("0", "heading")
            c.addWidget(n)
            self.contadores.append(n)
        l.addLayout(cards)
        filtros = QHBoxLayout()
        self.grupo = QComboBox()
        self.grupo.addItems(["Todos", *CATEGORIAS, "Outros"])
        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText("Buscar nome ou extensão (.jpg, .pdf…)") 
        filtros.addWidget(self.grupo)
        filtros.addWidget(self.filtro, 1)
        l.addLayout(filtros)
        self.modelo = Modelo(self)
        self.proxy = Filtro(self)
        self.proxy.setSourceModel(self.modelo)
        self.tabela = QTableView()
        self.tabela.setModel(self.proxy)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.verticalHeader().hide()
        self.tabela.verticalHeader().setDefaultSectionSize(32)
        self.tabela.setAlternatingRowColors(True)
        h = self.tabela.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Fixed)
        self.tabela.setColumnWidth(0, 35)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        self.tabela.setColumnWidth(3, 95)
        self.tabela.setColumnWidth(4, 188)
        l.addWidget(self.tabela, 1)
        self.aviso = label("Evite gravar na origem. Em SSDs, o TRIM pode eliminar os dados definitivamente.", "sub")
        self.aviso.setWordWrap(True)
        l.addWidget(self.aviso)
        self.status = label("Escolha uma unidade para iniciar.", "sub")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        l.addWidget(self.status)
        self.progresso = barra_progresso(9, texto=False)
        self.progresso.hide()
        l.addWidget(self.progresso)
        rodape = QHBoxLayout()
        self.selecao = label("0 selecionado(s)", "sub")
        rodape.addWidget(self.selecao, 1)
        self.recuperar = button("Recuperar selecionados", self.iniciar_recuperacao, "history")
        rodape.addWidget(self.recuperar)
        rodape.addWidget(button("Fechar", self.close))
        l.addLayout(rodape)
        self.origem.currentIndexChanged.connect(self.mudar_origem)
        self.local_busca.currentIndexChanged.connect(self.mudar_local)
        self.filtro.textChanged.connect(self.filtrar)
        self.grupo.currentIndexChanged.connect(self.filtrar)
        self.modelo.alterado.connect(self.atualizar)
        self.atualizar()
        if carregar:
            self.trabalhar("unidades", lambda _: motor.volumes())

    def preencher(self, unidades):
        """Apresenta apenas volumes elegíveis na seleção."""
        self.unidades = unidades
        self.origem.clear()
        for v in unidades:
            self.origem.addItem(v.titulo, v)
        self.status.setText("Escolha uma unidade para iniciar." if unidades else "Nenhum volume NTFS, FAT32 ou exFAT elegível encontrado.")

    def mudar_origem(self):
        """Uma mudança de unidade invalida a seleção e a pasta anterior."""
        self.modelo.limpar()
        if self.local_busca.currentIndex() not in (0, 2):
            self.local_busca.setCurrentIndex(0)

    def mudar_local(self):
        """Configura o escopo sem iniciar leitura nem abrir confirmação."""
        self.modelo.limpar()
        self.escopo = ""
        self.lixeira = self.local_busca.currentIndex() == 2
        self.pasta_escolhida = ""
        self.escolher.setVisible(self.local_busca.currentIndex() == 1)
        tipo = self.local_busca.currentIndex()
        if tipo == 0:
            self.pasta_rotulo.setText("Todas as pastas")
        elif tipo == 1:
            self.pasta_rotulo.setText("Selecione uma pasta")
        elif tipo == 2:
            self.pasta_rotulo.setText("Arquivos removidos da Lixeira desta unidade")
        else:
            locais = {3: QStandardPaths.PicturesLocation, 4: QStandardPaths.DocumentsLocation, 5: QStandardPaths.DownloadLocation}
            self.definir_pasta(QStandardPaths.writableLocation(locais[tipo]))
        self.atualizar()

    def definir_pasta(self, caminho):
        """Resolve redirecionamentos e seleciona a unidade física correspondente."""
        self.escopo = ""
        self.pasta_escolhida = ""
        try:
            pasta = Path(caminho).resolve(strict=True)
            if not pasta.is_dir():
                raise ValueError("Pasta indisponível.")
            letra = PureWindowsPath(str(pasta)).drive
            i = next(i for i, v in enumerate(self.unidades) if letra.upper() == v.letra + ":")
            escopo = motor.caminho_relativo(str(pasta), self.unidades[i].letra)
        except (OSError, ValueError, StopIteration):
            self.pasta_rotulo.setText("Pasta indisponível em uma unidade elegível")
            self.atualizar()
            return
        bloqueio = self.origem.blockSignals(True)
        self.origem.setCurrentIndex(i)
        self.origem.blockSignals(bloqueio)
        self.escopo, self.pasta_escolhida = escopo, str(pasta)
        self.pasta_rotulo.setText(str(pasta))
        self.modelo.limpar()
        self.atualizar()

    def escolher_pasta(self):
        """O seletor de pastas não realiza recuperação nem altera arquivos."""
        origem = self.origem.currentData()
        inicial = self.pasta_escolhida or (origem.letra + ":/" if origem else "")
        caminho = QFileDialog.getExistingDirectory(self, "Escolher pasta de origem", inicial)
        if caminho:
            self.definir_pasta(caminho)

    def filtrar(self):
        self.proxy.mudar(self.filtro.text(), self.grupo.currentText())

    def atualizar(self):
        """Atualiza os contadores sem percorrer novamente a lista."""
        m = self.modelo
        for w, n in zip(self.contadores, (len(m.registros), m.possiveis, len(m.registros)-m.possiveis)):
            w.setText(f"{n:,}".replace(",", "."))
        self.selecao.setText(f"{len(m.selecionados)} selecionado(s)")
        self.buscar.setEnabled(self.modo == "busca" or (not self.modo and self.origem.count() > 0 and (self.local_busca.currentIndex() in (0, 2) or bool(self.pasta_escolhida))))
        self.recuperar.setEnabled(self.modo == "recuperacao" or (not self.modo and bool(m.selecionados)))

    def trabalhar(self, modo, fn):
        """Mantém o objeto QThread vivo até sua conclusão."""
        if self.job is not None:
            return
        self.modo = modo
        self.origem.setEnabled(False)
        self.local_busca.setEnabled(False)
        self.escolher.setEnabled(False)
        self.progresso.setRange(0, 0)
        self.progresso.show()
        self.job = Trabalho(fn, self)
        self.job.lote.connect(self.modelo.adicionar)
        self.job.progresso.connect(self.receber_progresso)
        self.job.resultado.connect(self.receber)
        self.job.finished.connect(self.terminar)
        self.buscar.setText("Cancelar busca" if modo == "busca" else "Buscar arquivos")
        self.recuperar.setText("Cancelar recuperação" if modo == "recuperacao" else "Recuperar selecionados")
        self.atualizar()
        self.job.start()

    def iniciar_busca(self):
        if self.job:
            self.job.cancelar.set()
            return
        origem = self.origem.currentData()
        if origem is None:
            return
        self.modelo.limpar()
        self.status.setText("Buscando registros excluídos…")
        escopo, lixeira = self.escopo, self.lixeira
        self.trabalhar("busca", lambda job: motor.buscar(origem, job.cancelar, job.lote.emit, escopo=escopo, lixeira=lixeira))

    def iniciar_recuperacao(self):
        if self.job:
            self.job.cancelar.set()
            return
        origem = self.origem.currentData()
        selecionados = sorted(self.modelo.selecionados, key=self.modelo.indices.__getitem__)
        if origem and selecionados:
            self.status.setText("Consultando discos de destino…")
            self.trabalhar("destinos", lambda _: (origem, selecionados, motor.listar_destinos(origem)))

    def receber_progresso(self, i, total, r, situacao):
        self.progresso.setRange(0, total)
        self.progresso.setValue(i)
        self.status.setText(f"Processados {i} de {total}")
        self.modelo.resultado(r, situacao)

    def receber(self, resultado):
        """Processa conclusão sem janelas redundantes de sucesso."""
        self.ultimo = resultado
        if isinstance(resultado, Exception):
            self.status.setText(str(resultado))
        elif self.modo == "busca":
            self.status.setText(("Busca concluída. Nomes originais aparecem quando disponíveis." if self.lixeira else "Busca concluída. Possível não significa íntegro.") if resultado else
                                "Limite de resultados atingido; busca parcial.")
        elif self.modo == "unidades":
            self.preencher(resultado)
        elif self.modo == "recuperacao":
            pasta, itens = resultado
            n = sum(s.startswith("Extraído") for _, s in itens)
            self.status.setText(f"{n} extraído(s), {len(itens)-n} não recuperado(s). Destino: {self.destino_atual.letra}:\\{PureWindowsPath(pasta).name}")

    def terminar(self):
        modo, resultado = self.modo, self.ultimo
        job = self.job
        self.job = None
        self.modo = ""
        job.deleteLater()
        self.origem.setEnabled(True)
        self.local_busca.setEnabled(True)
        self.escolher.setEnabled(True)
        self.progresso.hide()
        self.buscar.setText("Buscar arquivos")
        self.recuperar.setText("Recuperar selecionados")
        self.atualizar()
        if modo == "destinos" and not isinstance(resultado, Exception):
            origem, registros, destinos = resultado
            if not destinos:
                self.status.setText("Conecte outro disco físico para salvar os arquivos.")
                return
            nomes = [v.titulo for v in destinos]
            nome, ok = QInputDialog.getItem(self, "Destino da recuperação",
                  f"Salvar {len(registros)} arquivo(s) em outro disco. Escolha o destino:", nomes, 0, False)
            if ok:
                destino = destinos[nomes.index(nome)]
                self.destino_atual = destino
                self.status.setText("Revalidando os registros selecionados…")
                escopo, lixeira = self.escopo, self.lixeira
                self.trabalhar("recuperacao", lambda j: motor.recuperar_selecao(origem, destino, registros, j.cancelar, j.progresso.emit, escopo=escopo, lixeira=lixeira))
            else:
                self.status.setText("Recuperação cancelada.")

    def reject(self):
        """Cancelar antes de destruir a thread e seus sinais."""
        if self.job:
            self.job.cancelar.set()
            self.status.setText("Cancelando… feche após a conclusão.")
            return
        super().reject()

    def closeEvent(self, event):
        if self.job:
            self.reject()
            event.ignore()
        else:
            super().closeEvent(event)


def recuperar(parent):
    """Preserva o ponto de entrada existente do catálogo."""
    TelaRecuperacao(parent).exec()

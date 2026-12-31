"""Apresentação e persistência do histórico de operações."""
import json
import time
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView,
    QLineEdit, QTableWidget, QTableWidgetItem, QMessageBox)
from componentes import label
from idioma import tr
from sistema import DATA
from catalogo_acoes import SECOES, NOMES, GRUPO_ACAO
from visual import cor_estado, papel_estado
from tema import estado_visual

# Monta a tabela e carrega o histórico disponível.
def history(self, l):
    self.table = QTableWidget(0, 3)
    t = self.table
    t.setHorizontalHeaderLabels(["Data e hora", "Operação", "Resultado"])
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.verticalHeader().hide()
    t.setShowGrid(False)
    t.setAlternatingRowColors(True)
    t.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
    t.setColumnWidth(0, 180)
    t.setColumnWidth(2, 145)
    def abrir_registro(r,c):
        """Expõe o estado registrado, não um relatório bruto sem contexto."""
        from visual import resultado
        if not t.item(r,1):return
        resultado(self,t.item(r,1).text(),t.item(r,2).text(),
                  "Registro de "+t.item(r,0).text(),str(t.item(r,1).data(Qt.UserRole) or ""))
    t.cellDoubleClicked.connect(abrir_registro)
    filters=QHBoxLayout()
    self.history_query=QLineEdit()
    self.history_query.setPlaceholderText("Buscar por data, operação ou resultado…")
    self.history_group=QComboBox()
    self.history_group.addItem("Todas as categorias",None)
    for chave in SECOES:
        self.history_group.addItem(tr(NOMES[chave]),chave)
    filters.addWidget(self.history_query,1)
    filters.addWidget(self.history_group)
    l.addLayout(filters)
    self.history_query.textChanged.connect(self.filtrar_historico)
    self.history_group.currentIndexChanged.connect(self.filtrar_historico)
    l.addWidget(label("Clique duas vezes para consultar os detalhes.", "sub"))
    l.addWidget(t)
    t.setUpdatesEnabled(False)
    try:
        from collections import deque

        with self.logfile.open(encoding="utf8") as file:
            for line in deque(file, 500):
                try:
                    row = json.loads(line)
                    if (
                        isinstance(row, list)
                        and len(row) == 4
                        and all(isinstance(x, str) for x in row)
                    ):
                        self.row(row, refiltrar=False)
                except ValueError:
                    continue
    except OSError:
        pass
    finally:
        # Filtrar apenas uma vez, em vez de percorrer toda a tabela a cada linha.
        self.filtrar_historico()
        t.setUpdatesEnabled(True)

# Aplica os filtros à tabela sem modificar o arquivo persistido.
def filtrar_historico(self,*_):
    q=self.history_query.text().casefold()
    group=self.history_group.currentData()
    for i in range(self.table.rowCount()):
        items=[self.table.item(i,j) for j in range(3)]
        if any(item is None for item in items):continue
        matches=not q or q in " ".join(item.text() for item in items).casefold()
        self.table.setRowHidden(i,not(matches and (group is None or GRUPO_ACAO.get(items[1].text())==group)))

# Insere o resultado no topo e limita a quantidade de linhas na interface.
def row(self, row, refiltrar=True):
    t = self.table
    t.insertRow(0)
    for j, v in enumerate(row[:3]):
        cell = QTableWidgetItem(v)
        cell.setToolTip(v)
        cell.setData(Qt.UserRole, row[3])
        if j == 2:
            cell.setForeground(QColor(cor_estado(v)))
        t.setItem(0, j, cell)
    if t.rowCount() > 500:
        t.removeRow(500)
    if refiltrar:self.filtrar_historico()
    # Apenas manutenção concluída (não mera consulta ou solicitação) alimenta o resumo.
    if hasattr(self,"ultima_manutencao") and row[2] in ("Concluído","Executado","Reparo concluído") and row[1] in (
            "Limpeza completa","Reparar Windows","Otimizar discos","Corrigir referências do registro","Reparar barra de tarefas","Atualizar ícones"):
        self.ultima_manutencao.setText(tr("Última manutenção")+": "+row[0])
        self.ultima_manutencao.setToolTip(row[1]+" • "+row[0])

# Registra o resultado com limite de texto e permite omitir detalhes sensíveis.
def complete(self, name, result, detalhes=None, registrar_detalhes=True, mostrar_popup=True):
    state, msg = ("Erro", str(result)) if isinstance(result, Exception) else result
    row = [time.strftime("%d/%m/%Y %H:%M:%S"), name, state, (msg + ("\n\n"+str(detalhes) if detalhes and registrar_detalhes else ""))[:4000] or state]
    self.row(row)
    self.status.setText(name + " • " + state)
    estado_visual(self.status,papel_estado(state))
    self.status.show()
    QTimer.singleShot(7000,lambda current=self.status.text(): self.status.hide() if not self.busy and self.status.text()==current else None)
    try:
        DATA.mkdir(exist_ok=True)
        with self.logfile.open("a", encoding="utf8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        QMessageBox.warning(self,"WinOptimus","Não foi possível salvar o histórico. O resultado permanece nesta sessão.")
    if mostrar_popup and state not in ("Solicitado", "Iniciado"):
        from visual import resultado
        if name == "Esvaziar lixeira" and state == "Executado" and not msg:
            msg = "A lixeira foi esvaziada."
        # Saída de console extensa não é o resumo da operação.
        if name!="Limpeza completa" and (len(msg) > 350 or msg.count("\n") > 6):
            detalhes = msg + ("\n\n"+str(detalhes) if detalhes else "")
            msg = "Consulte os detalhes técnicos para conferir a saída do Windows."
        resultado(self, tr(name), state, msg or "Operação concluída pelo Windows.", detalhes)

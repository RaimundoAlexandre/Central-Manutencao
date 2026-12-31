"""Consultas estruturadas e somente leitura; reutilizam os resultados existentes."""
from html import escape
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget,
    QTableWidget, QTableWidgetItem, QAbstractItemView, QLineEdit, QComboBox,
    QPlainTextEdit, QScrollArea, QGridLayout,
)
from componentes import painel, box, label, button, colunas_legiveis, icone
from visual import texto
from tema import estado_visual
from apresentacao_rede import conexoes, perfis, regras, alteracoes


def dialogo(parent, titulo, subtitulo, simbolo, largura=900, altura=570):
    """Limita o tamanho inicial à área útil do monitor."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(titulo)
    l = QVBoxLayout(dlg)
    l.setContentsMargins(14, 12, 14, 12)
    l.setSpacing(8)
    painel(l, titulo, subtitulo, simbolo)
    tela = parent.screen().availableGeometry() if parent else QApplication.primaryScreen().availableGeometry()
    dlg.resize(min(largura, tela.width()-40), min(altura, tela.height()-70))
    return dlg, l


def tabela(colunas, linhas, principal=0, limites=None):
    """Tabela somente leitura, com rolagem interna e valores integrais nos tooltips."""
    t = QTableWidget(len(linhas), len(colunas))
    t.setHorizontalHeaderLabels(colunas)
    t.verticalHeader().hide()
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setAlternatingRowColors(True)
    t.setShowGrid(False)
    for i, valores in enumerate(linhas):
        for j, valor in enumerate(valores):
            v = str(valor)
            item = QTableWidgetItem(v)
            item.setToolTip("<p>"+escape(v)+"</p>")
            t.setItem(i, j, item)
    colunas_legiveis(t, principal, limites or {})
    return t


def tabela_campos(campos):
    """Campos em duas colunas, preservando valores completos e ausências."""
    linhas = [(k, "Não informado" if v is None or v == "" else v) for k,v in campos]
    t = tabela(("Informação", "Valor"), linhas, 1, {0:230})
    return t


def cartao_campos(campos):
    """Consulta curta organizada em duas colunas de cartões, com rolagem interna."""
    area=QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    conteudo=QWidget()
    grid=QGridLayout(conteudo)
    grid.setContentsMargins(0,0,0,0)
    for i,(k,v) in enumerate(campos):
        widget=QWidget()
        layout=QVBoxLayout(widget)
        layout.setContentsMargins(0,0,0,0)
        card=box(layout)
        card.addWidget(texto(k,"sub"))
        campo=texto("Não informado" if v is None or v=="" else str(v))
        campo.setTextInteractionFlags(Qt.TextSelectableByMouse)
        card.addWidget(campo)
        grid.addWidget(widget,i//2,i%2)
    grid.setColumnStretch(0,1);grid.setColumnStretch(1,1)
    grid.setRowStretch((len(campos)+1)//2,1)
    area.setWidget(conteudo)
    return area


class ListaConsulta(QWidget):
    """Lista pesquisável com detalhes somente do registro selecionado."""
    def __init__(self, colunas, registros, principal=0, limites=None, categorias=(), vazio="Nenhum registro na amostra."):
        super().__init__()
        self.registros = registros
        l = QVBoxLayout(self)
        l.setContentsMargins(6,6,6,6)
        row = QHBoxLayout()
        l.addLayout(row)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Filtrar resultados…")
        row.addWidget(self.busca, 1)
        self.filtro = QComboBox(self)
        self.filtro.addItem("Todos", None)
        for categoria in categorias:
            self.filtro.addItem(categoria, categoria)
        if categorias:
            row.addWidget(self.filtro)
        else:
            self.filtro.hide()
        self.contagem = label("", "sub")
        row.addWidget(self.contagem)
        self.tabela = tabela(colunas, [r["linha"] for r in registros], principal, limites)
        l.addWidget(self.tabela, 3)
        self.vazio = vazio
        self.detalhe = QPlainTextEdit()
        self.detalhe.setReadOnly(True)
        self.detalhe.setPlaceholderText("Selecione uma linha para consultar os detalhes.")
        self.detalhe.setMinimumHeight(65)
        self.detalhe.setMaximumHeight(130)
        l.addWidget(label("Detalhes do registro", "sub"))
        l.addWidget(self.detalhe, 1)
        self.busca.textChanged.connect(self.filtrar)
        self.filtro.currentIndexChanged.connect(self.filtrar)
        self.tabela.itemSelectionChanged.connect(self.selecao)
        self.filtrar()

    def filtrar(self, *_):
        """Filtra localmente sem executar novas consultas do Windows."""
        termos = self.busca.text().casefold().split()
        categoria = self.filtro.currentData()
        n = 0
        for i,r in enumerate(self.registros):
            visivel = (not categoria or categoria == r.get("categoria")) and all(x in r["busca"] for x in termos)
            self.tabela.setRowHidden(i, not visivel)
            n += int(visivel)
        self.contagem.setText(f"{n}/{len(self.registros)}" if self.registros else self.vazio)
        if self.tabela.currentRow() >= 0 and self.tabela.isRowHidden(self.tabela.currentRow()):
            self.tabela.clearSelection()
        self.selecao()

    def selecao(self):
        """Preserva texto integral sem interpretar caminhos ou mensagens como HTML."""
        i = self.tabela.currentRow()
        if i < 0 or self.tabela.isRowHidden(i) or not self.tabela.selectedItems():
            self.detalhe.clear()
        else:
            self.detalhe.setPlainText(self.registros[i]["detalhe"])


def fechar(l, dlg, relatorio=None):
    """Copiar somente sob ação explícita, mantendo acesso ao relatório integral."""
    row = QHBoxLayout()
    l.addLayout(row)
    if relatorio is not None:
        row.addWidget(button("Copiar relatório",lambda: QApplication.clipboard().setText(relatorio)))
    row.addStretch()
    row.addWidget(button("Fechar", dlg.accept, style="blue"))


def tela_portas(parent, dados):
    """Perfis, conexões e regras separados; sem inferir ameaças por endereço ou porta."""
    import protecao
    dlg,l = dialogo(parent,"Portas e conexões","Inventário local do Firewall e da atividade de rede.","network")
    cards = QHBoxLayout()
    l.addLayout(cards)
    for p in perfis(dados):
        card = box(cards, weight=1)
        card.addWidget(label(p["nome"],"heading"))
        estado = label(p["estado"],"")
        estado_visual(estado,p["tom"])
        card.addWidget(estado)
        card.addWidget(label("Entrada: "+p["entrada"],"sub"))
        card.addWidget(label("Saída: "+p["saida"],"sub"))
    tabs = QTabWidget()
    l.addWidget(tabs,1)
    dlg.conexoes = ListaConsulta(("Aplicativo","Protocolo","Porta local","Porta remota","Endereço remoto","Estado"),
        conexoes(dados),0,{1:80,2:100,3:105,4:165,5:110},("TCP conectado","TCP em escuta","UDP"),
        "Sem registros disponíveis")
    for i in range(dlg.conexoes.tabela.rowCount()):
        dlg.conexoes.tabela.item(i,0).setIcon(icone("monitor"))
    tabs.addTab(dlg.conexoes,"Conexões e portas")
    dlg.regras = ListaConsulta(("Regra","Perfil","Protocolo","Portas","Indício"),regras(dados),0,
        {1:92,2:82,3:110,4:110},vazio="Sem registros disponíveis")
    tabs.addTab(dlg.regras,"Regras de entrada")
    l.addWidget(texto("Amostra: até 300 TCP, 200 UDP e 24 regras locais. Uma porta em escuta não comprova exposição pela internet.","sub"))
    ausentes = [nome for chave,nome in (("perfis","Firewall"),("tcp","TCP"),("udp","UDP"),("processos","Processos"),("regras","Regras")) if dados.get(chave) is None]
    erros = [str(e) for e in dados.get("erros",[])]
    if ausentes or erros:
        aviso = texto("Consulta parcial. "+("Fontes indisponíveis: "+", ".join(ausentes)+"." if ausentes else "Consulte as pendências."),"sub")
        l.addWidget(aviso)
        area = QPlainTextEdit("\n".join(erros) or "Fontes sem resultado: "+", ".join(ausentes))
        area.setReadOnly(True)
        area.setMaximumHeight(100)
        area.hide()
        l.addWidget(button("Detalhes da consulta",lambda:area.setVisible(not area.isVisible())))
        l.addWidget(area)
    fechar(l,dlg,protecao.resumo_rede(dados))
    return dlg


def tela_alteracoes(parent, eventos):
    """Histórico do Defender sem atribuição de autoria nem risco presumido."""
    dlg,l = dialogo(parent,"Alterações recentes do Defender","Últimos 30 dias, até 100 eventos consultados.","shield",780,520)
    dlg.lista = ListaConsulta(("Data","Alteração"),alteracoes(eventos),1,{0:185})
    l.addWidget(dlg.lista,1)
    l.addWidget(texto("O registro não identifica necessariamente o autor da alteração.","sub"))
    fechar(l,dlg,"\n\n".join(eventos))
    return dlg

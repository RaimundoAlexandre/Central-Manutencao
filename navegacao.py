"""Navegação, categorias, cartões de ações e composição da janela."""
import platform
from functools import partial
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QIcon, QKeySequence, QDesktopServices
from PySide6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QLabel, QMessageBox,
    QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)
from componentes import label, box, button
from dicas import DICAS, descricao_acao, icone_acao
from idioma import tr, IDIOMAS, ESCOLHA, salvar as salvar_idioma
from selecao import Seletor, ler_favoritos, salvar_favoritos
from sistema import ACTIONS, ASSETS, DATA, GROUPS, PAGES
from versao import VERSION
from tela_atualizacao import verificar_atualizacoes

SECOES = {
    1: [("Sistema e hardware", ("Hardware", "Informações do sistema", "Versão do Windows", "DirectX • diagnóstico", "Ativação")),
        ("Integridade e recuperação", ("Verificar integridade", "Reparar Windows", "Verificar disco", "Reparar disco", "Memória RAM", "Saúde dos discos", "Recuperação do Windows")),
        ("Segurança e eventos", ("Segurança", "Verificação rápida", "Remover malware", "Confiabilidade", "Eventos"))],
    2: [("Arquivos e armazenamento", ("Limpeza completa", "Analisar armazenamento")),
        ("Registro", ("Corrigir referências do registro",))],
    3: [("Desempenho e reparo", ("Otimizar discos", "Inicialização", "Manutenção personalizada", "Avaliar desempenho do computador", "Reparar interface")),
        ("Energia", ("Energia",)),
        ("Jogos e gráficos", ("Jogos e gráficos",))],
    4: [("Informações e conexões", ("Informações de rede", "Adaptadores de rede", "Estatísticas", "Conexões ativas", "Consultar senhas Wi-Fi")),
        ("Diagnóstico e ajustes", ("Diagnosticar rede", "Ping", "Rotas de rede", "Limpar cache DNS", "Propriedades avançadas"))],
    5: [("Instalação e atualizações", ("Instalar aplicativos", "Gerenciar aplicativos")),
        ("Aplicativos e desinstalação", ("Aplicativos nativos",))],
    6: [("Administração do Windows", ("Dispositivos", "Gerenciar discos", "Recursos", "Serviços", "Agendador", "Windows Update", "Recursos opcionais", "Painel de Controle", "Propriedades do sistema", "Som", "Configurações do mouse", "Políticas de grupo", "Privacidade do Windows e Office")),
        ("Drivers e desligamento", ("3DP Chip", "Atualizar DirectX", "Agendar desligamento", "Cancelar desligamento")),
        ("Utilitários", ("Gerar QR Code", "Buscar arquivos", "Identificar arquivos bloqueados", "Vídeos e áudios", "Navegação privada com Tor", "Recuperar arquivos apagados"))],
}

# Cria a barra lateral, páginas e atalhos; consultas ao sistema são iniciadas pela janela.
def montar_interface(self, live):
    main = QHBoxLayout(self)
    main.setContentsMargins(0, 0, 12, 0)
    side = box(main, False, "side")
    side.parentWidget().setFixedWidth(197)
    side.setSpacing(5)
    logo = label("")
    logo.setPixmap(self.windowIcon().pixmap(40, 40))
    side.addWidget(logo)
    side.addWidget(label("WinOptimus", "brand"))
    self.arquivo_favoritos = DATA / "favoritos.json"
    self.favoritos = ler_favoritos(self.arquivo_favoritos, ACTIONS)
    buscar = button("Buscar e favoritos", self.buscar)
    buscar.setShortcut(QKeySequence("Ctrl+K"))
    buscar.setToolTip("Pesquisar ferramentas e gerenciar favoritos (Ctrl+K)")
    side.addWidget(buscar)
    self.nav = []
    for i, n in enumerate(PAGES):
        b = button(
            "  " + n, partial(self.go, i), [0, 1, 2, 3, 4, 9, 5, 6, 7, 8][i], "nav"
        )
        b.setCheckable(True)
        side.addWidget(b)
        self.nav.append(b)
    side.addStretch()
    side.addWidget(label("●  Administrador" if live else "Teste local", "sub"))
    host = label(platform.node(), "sub")
    host.setWordWrap(True)
    side.addWidget(host)
    area = QVBoxLayout()
    main.addLayout(area, 1)
    bar = box(area, True, "")
    self.title = label("", "heading")
    self.title.setWordWrap(True)
    bar.addWidget(self.title, 1)
    bar.addWidget(self.action("Buscar arquivos","search"))
    bar.addWidget(self.action("Ponto de restauração"))
    self.stack = QStackedWidget()
    self.stack.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
    area.addWidget(self.stack, 1)
    self.grids = []
    self.metrics = []
    self.gauges = []
    for i in range(len(PAGES)):
        w = QWidget()
        w.setObjectName("page")
        l = QVBoxLayout(w)
        l.setContentsMargins(10, 8, 10, 8)
        l.setSpacing(8)
        if i == 7:
            self.history(l)
            self.stack.addWidget(w)
            continue
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        scroll.setWidget(w)
        self.stack.addWidget(scroll)
        if i == 0:
            self.dashboard(l)
        elif i == 9:
            card = box(l)
            pic = label("")
            pic.setPixmap(self.windowIcon().pixmap(84, 84))
            top = QHBoxLayout()
            top.addWidget(pic,0,Qt.AlignTop)
            top.addStretch()
            top.addWidget(button("Verificar atualizações", lambda: verificar_atualizacoes(self), style="blue"),0,Qt.AlignTop)
            card.addLayout(top)
            card.addWidget(label(f"WinOptimus   •   {VERSION}", "heading"))
            card.addWidget(label("Criador   •   Raimundo Alexandre"))
            card.addWidget(
                label("Manutenção, diagnóstico e gerenciamento de programas do Windows.", "sub")
            )
            gratis = label("Distribuição oficial gratuita. Não pague por cópias apresentadas como oficiais. Código próprio: MIT.", "sub")
            gratis.setWordWrap(True)
            card.addWidget(gratis)
            card.addWidget(button("Baixar instalador oficial", lambda: QDesktopServices.openUrl(QUrl("https://github.com/RaimundoAlexandre/Central-Manutencao/releases/latest/download/WinOptimus-Setup.exe")), style="blue"), 0, Qt.AlignLeft)
            url = "https://github.com/RaimundoAlexandre"
            card.addWidget(
                button(
                    "github.com/RaimundoAlexandre  ↗",
                    lambda: QDesktopServices.openUrl(QUrl(url)),
                    style="blue",
                ),
                0,
                Qt.AlignLeft,
            )
        else:
            icone = [0, 1, 2, 3, 4, 9, 5, 6, 7, 8][i]
            usados = set()
            for titulo, nomes in SECOES.get(i, ()):
                nomes = [n for n in nomes if n in GROUPS[i] and n not in usados]
                if nomes:
                    l.addWidget(label(titulo, "section"))
                    self.grid(l, nomes, icone)
                    usados.update(nomes)
            restantes = [n for n in GROUPS[i] if n not in usados and n != "Ponto de restauração"]
            if restantes:
                if usados:
                    l.addWidget(label("Outras ferramentas", "section"))
                self.grid(l, restantes, icone)
            if i == 8:
                configs=QHBoxLayout();l.addLayout(configs)
                card=box(configs,weight=1)
                card.addWidget(label("Idioma","heading"))
                combo=QComboBox()
                for codigo, nome in IDIOMAS.items(): combo.addItem(nome,codigo)
                combo.setCurrentIndex(combo.findData(ESCOLHA))
                combo.setMaximumWidth(260)
                card.addWidget(combo)
                def mudar_idioma(c=combo):
                    try:
                        salvar_idioma(c.currentData())
                        QMessageBox.information(self,"WinOptimus","Reinicie o aplicativo / Restart the application.")
                    except OSError as e: QMessageBox.warning(self,"WinOptimus",str(e))
                salvar=button("Salvar idioma", mudar_idioma);salvar.setMaximumWidth(180);card.addWidget(salvar)
                from tema import ler_tema, aplicar_tema, salvar_tema
                from PySide6.QtWidgets import QApplication
                card=box(configs,weight=1);card.addWidget(label("Aparência","heading"))
                tema=QComboBox();tema.addItem("Escuro","escuro");tema.addItem("Claro","claro")
                tema.setCurrentIndex(tema.findData(ler_tema()));tema.setMaximumWidth(260);card.addWidget(tema)
                def mudar_tema(c=tema):
                    try:
                        salvar_tema(c.currentData());aplicar_tema(QApplication.instance(),c.currentData())
                    except OSError as e:QMessageBox.warning(self,"WinOptimus",str(e))
                aplicar=button("Aplicar tema",mudar_tema,style="blue");aplicar.setMaximumWidth(180);card.addWidget(aplicar)
        l.addStretch()
    self.status = label("Pronto", "sub")
    self.status.setWordWrap(True)
    self.status.hide()
    self.atividade = button("Ver operação em andamento", self.ver_fila)
    self.atividade.hide()
    area.addWidget(self.status)
    area.addWidget(self.atividade)
    self.go(0)
    self.reflow()

# Sincroniza página, título e estado dos botões de navegação.
def go(self, i):
    self.stack.setCurrentIndex(i)
    self.title.setText(tr("Painel de controle" if not i else PAGES[i]))
    self.reflow()
    for j, b in enumerate(self.nav):
        b.setChecked(i == j)

# Vincula o identificador da ação ao despachante e à dica técnica.
def action(self, name, icon=None, style=""):
    b = button(name, lambda: self.start(name), icon, style)
    b.setToolTip(DICAS[name])
    b.setProperty("acao", name)
    return b

# Monta os cartões com rótulos acessíveis e registra a grade para redimensionamento.
def grid(self, l, names, i):
    g = QGridLayout()
    g.setSpacing(8)
    l.addLayout(g)
    bs = []
    for n in names:
        b = self.action(n, None, "action")
        b.setText("")
        b.setAccessibleName(tr(n))
        b.setMinimumWidth(0)
        b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        b.setFixedHeight(62)
        h = QHBoxLayout(b)
        h.setContentsMargins(9, 5, 8, 5)
        h.setSpacing(8)
        badge = QLabel()
        badge.setObjectName("actionIcon")
        badge.setFixedSize(34,34)
        badge.setAlignment(Qt.AlignCenter)
        badge.setPixmap(QIcon(str(ASSETS / "icones" / (icone_acao(n, i)+".svg"))).pixmap(21,21))
        h.addWidget(badge)
        words = QVBoxLayout()
        words.setSpacing(1)
        title = label(n, "actionTitle")
        title.setWordWrap(True)
        title.setMinimumWidth(0)
        description = label(descricao_acao(n) or DICAS[n], "actionDescription")
        description.setWordWrap(True)
        description.setMinimumWidth(0)
        description.setMaximumHeight(28)
        words.addWidget(title)
        words.addWidget(description)
        h.addLayout(words,1)
        for child in (badge,title,description):
            child.setAttribute(Qt.WA_TransparentForMouseEvents)
        arrow = label("›", "sub")
        arrow.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(arrow)
        bs.append(b)
    self.grids.append((g, bs))

# Recalcula a distribuição dos cartões sem reconstruir as páginas.
def reflow(self):
    # Use a largura do conteúdo e as medidas reais dos botões, inclusive
    # quando a fonte do Windows ou a escala de exibição for maior.
    largura = max(1, self.width() - 197 - 12 - 40)
    for g, bs in self.grids:
        espaco = largura - (26 if g.parentWidget().objectName() == "card" else 0)
        minimo = 280
        cols = max(1, min(3, (espaco + g.spacing()) // (minimo + g.spacing())))
        for b in bs:
            g.removeWidget(b)
        for c in range(3):
            g.setColumnStretch(c, 1 if c < cols else 0)
            g.setColumnMinimumWidth(c, 0)
        for j, b in enumerate(bs):
            g.addWidget(b, j // cols, j % cols)
    k = max(1, min(5, (largura + 6) // 154))
    for j, (frame, *_) in enumerate(self.metrics):
        self.stats.removeWidget(frame)
        self.stats.addWidget(frame, j // k, j % k)

# Abre o seletor de ferramentas e favoritos.
def buscar(self):
    registros = [(PAGES[i], n, n, DICAS[n]) for i, grupo in GROUPS.items() for n in grupo]
    anterior = self.favoritos.copy()
    dlg = Seletor(self, "Ferramentas e favoritos", registros, favoritos=self.favoritos)
    aceito = dlg.exec()
    if anterior != self.favoritos:
        try:
            salvar_favoritos(self.arquivo_favoritos, self.favoritos)
        except OSError:
            QMessageBox.warning(self, "WinOptimus", "Favoritos alterados apenas nesta sessão.")
    if aceito and dlg.escolha:
        self.start(dlg.escolha)
    dlg.deleteLater()

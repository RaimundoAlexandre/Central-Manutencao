"""Navegação, categorias, cartões de ações e composição da janela."""
import platform
from functools import partial
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QIcon, QKeySequence, QDesktopServices, QPainter, QPixmap, QColor, QPolygonF
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QLabel, QMessageBox,
    QScrollArea, QBoxLayout, QSizePolicy, QStackedWidget, QTabWidget, QVBoxLayout, QWidget, QApplication, QLayout)
from componentes import label, box, button, IconeLabel, DescricaoCartao, area_interna
from dicas import DICAS, descricao_acao, icone_acao
from idioma import tr, IDIOMAS, ESCOLHA, salvar as salvar_idioma
from selecao import Seletor, ler_favoritos, salvar_favoritos
from sistema import ACTIONS, ASSETS, DATA, PAGES
from catalogo_acoes import PAGINAS, INDICES, ICONES, NOMES, SECOES, registros_busca
from versao import VERSION
from tela_atualizacao import verificar_atualizacoes
from tema import ler_tema, aplicar_tema, salvar_tema
from ilustracoes import ilustracao

# Cria a barra lateral, páginas e atalhos; consultas ao sistema são iniciadas pela janela.
def montar_interface(self, live):
    main = QHBoxLayout(self)
    # A janela não herda o mínimo transitório das páginas durante a troca de
    # grade/tema. As páginas têm rolagem própria e se ajustam à largura disponível.
    # Mantém dimensões compactas válidas mesmo com métricas de fonte do Windows.
    main.setSizeConstraint(QLayout.SetNoConstraint)
    self.setMinimumSize(850,545)
    main.setContentsMargins(0, 0, 12, 0)
    side = box(main, False, "side")
    side.parentWidget().setFixedWidth(197)
    side.setContentsMargins(10,7,10,7);side.setSpacing(3)
    logo = label("")
    logo.setPixmap(self.windowIcon().pixmap(34, 34))
    marca=QHBoxLayout();marca.setSpacing(7);marca.addWidget(logo);marca.addWidget(label("WinOptimus", "brand"),1);side.addLayout(marca)
    self.arquivo_favoritos = DATA / "favoritos.json"
    self.favoritos = ler_favoritos(self.arquivo_favoritos, ACTIONS)
    buscar = button("Buscar ferramenta", self.buscar,"search")
    buscar.setShortcut(QKeySequence("Ctrl+K"))
    buscar.setToolTip("Pesquisar ferramentas e gerenciar favoritos (Ctrl+K)")
    side.addWidget(buscar)
    # A barra rola em telas menores; todos os destinos continuam alcançáveis.
    self.nav = []
    nav_scroll = QScrollArea()
    nav_scroll.setObjectName("navScroll")
    nav_scroll.setWidgetResizable(True)
    nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    menu = QWidget();menu.setObjectName("navBody")
    menu_layout = QVBoxLayout(menu)
    menu_layout.setContentsMargins(0,0,0,0);menu_layout.setSpacing(1)
    for chave,n,icone in PAGINAS:
        b = button("  "+n,partial(self.go,chave),icone,"nav")
        b.setProperty("pagina",chave)
        b.setCheckable(True)
        menu_layout.addWidget(b)
        self.nav.append(b)
    menu_layout.addStretch()
    nav_scroll.setWidget(menu)
    self.nav_scroll = nav_scroll
    side.addWidget(nav_scroll,1)
    # Tema e idioma ficam apenas em Configurações; rodapé compacto.
    self.idioma_escolhido=ESCOLHA
    side.addWidget(label("WinOptimus "+VERSION,"sub"))
    side.addWidget(label("●  Administrador" if live else "Teste local", "sub"))
    area = QVBoxLayout()
    main.addLayout(area, 1)
    bar = box(area, True, "");bar.setContentsMargins(9,4,9,4)
    self.title = label("", "heading")
    self.title.setWordWrap(True)
    bar.addWidget(self.title, 1)
    bar.addWidget(self.action("Buscar arquivos","search"))
    bar.addWidget(self.action("Ponto de restauração"))
    self.stack = QStackedWidget()
    self.stack.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
    area.addWidget(self.stack, 1)
    self.live = live
    self.grids = []
    self.metrics = []
    self.gauges = []
    for chave,nome,icone in PAGINAS:
        w = QWidget()
        w.setObjectName("page")
        w.setProperty("visualRedesign",True)  # Identidade compartilhada, sem substituir os leiautes especializados.
        l = QVBoxLayout(w)
        l.setContentsMargins(10, 8, 10, 8)
        l.setSpacing(8)
        if chave not in ("inicio","programas"):
            w.setProperty("visualModerno",True)
            w.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
            l.setSizeConstraint(QLayout.SetNoConstraint)
        if chave == "historico":
            self.history(l)
            self.stack.addWidget(w)
            continue
        if chave == "rede":
            # A aba principal é compacta; somente as ferramentas avançadas têm rolagem própria.
            from painel_rede import PainelRede
            tabs=QTabWidget();tabs.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored);l.addWidget(tabs,1);self.rede_tabs=tabs
            self.painel_rede=PainelRede(self)
            self.rede_area=area_interna(self.painel_rede)
            tabs.addTab(self.rede_area,tr("Diagnóstico e otimização"))
            avancadas=QWidget();avancadas.setObjectName("scrollBody");fl=QVBoxLayout(avancadas);fl.setContentsMargins(8,8,8,8)
            for titulo,nomes in SECOES[chave]:
                fl.addWidget(label(titulo,"section"));self.grid(fl,tuple(n for n in nomes if n!="Diagnosticar rede"),icone)
            fl.addStretch()
            tabs.addTab(area_interna(avancadas),tr("Ferramentas avançadas"))
            self.stack.addWidget(w)
            continue
        if chave == "protecao":
            from painel_protecao import PainelProtecao
            self.painel_protecao=PainelProtecao(self)
            l.addWidget(self.painel_protecao,1)
            self.stack.addWidget(w)
            continue
        if chave == "programas":
            # Página fixa: não existe área de rolagem externa, nem oculta.
            # As abas e listas internas ocupam o espaço restante da janela.
            from painel_programas import PainelProgramas
            self.painel_programas=PainelProgramas(self)
            w.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
            l.setSizeConstraint(QLayout.SetNoConstraint)
            l.addWidget(self.painel_programas,1)
            self.stack.addWidget(w)
            continue
        if chave == "sistema":
            from detalhes import PainelHardwareResumo
            tabs=QTabWidget();tabs.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored);l.addWidget(tabs,1)
            self.sistema_tabs=tabs;self.hardware_resumo=PainelHardwareResumo(self)
            tabs.addTab(self.hardware_resumo,tr("Hardware"))
            corpo=QWidget();corpo.setObjectName("scrollBody");fl=QVBoxLayout(corpo);fl.setContentsMargins(8,8,8,8)
            for titulo,nomes in SECOES[chave]:
                fl.addWidget(label(titulo,"section"));self.grid(fl,tuple(n for n in nomes if n!="Hardware"),icone)
            fl.addWidget(label("Periféricos","section"));self.grid(fl,("Testar teclado e mouse",),icone)
            fl.addStretch();tabs.addTab(area_interna(corpo),tr("Administração"))
            self.stack.addWidget(w)
            continue
        if chave == "inicio":
            # O Início aprovado conserva sua geometria e os painéis internos.
            scroll=QScrollArea();scroll.setWidgetResizable(True)
            scroll.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Expanding)
            scroll.setWidget(w);self.stack.addWidget(scroll)
            self.dashboard(l)
            continue
        self.stack.addWidget(w)
        if chave not in ("otimizacao","reversao"):
            conteudo=QWidget();conteudo.setObjectName("scrollBody")
            l.addWidget(area_interna(conteudo),1)
            l=QVBoxLayout(conteudo);l.setContentsMargins(0,0,5,0);l.setSpacing(10)
        if chave == "sobre":
            card = box(l)
            pic = label("")
            pic.setPixmap(self.windowIcon().pixmap(84, 84))
            top = QBoxLayout(QBoxLayout.LeftToRight);self.sobre_top=top
            top.addWidget(pic,0,Qt.AlignTop)
            top.addStretch()
            top.addWidget(button("Verificar atualizações", lambda: verificar_atualizacoes(self), style="blue"),0,Qt.AlignTop)
            card.addLayout(top)
            for texto,estilo in ((f"WinOptimus   •   {VERSION}","heading"),("Criador   •   Raimundo Alexandre","")):
                titulo=label(texto,estilo);titulo.setWordWrap(True);card.addWidget(titulo)
            # Descrições podem ocupar mais de uma linha em telas compactas,
            # mesmo quando a fonte de fallback do Windows é mais larga.
            descricao = label("Manutenção, diagnóstico e gerenciamento de programas do Windows.", "sub")
            descricao.setWordWrap(True)
            card.addWidget(descricao)
            gratis = label("Distribuição oficial gratuita. Não pague por cópias apresentadas como oficiais. Código próprio: MIT.", "sub")
            gratis.setWordWrap(True)
            card.addWidget(gratis)
            card.addWidget(button("Baixar instalador", lambda: QDesktopServices.openUrl(QUrl("https://github.com/RaimundoAlexandre/Central-Manutencao/releases/latest/download/WinOptimus-Setup.exe")), style="blue"), 0, Qt.AlignLeft)
            url = "https://github.com/RaimundoAlexandre"
            link=button("GitHub do autor",lambda: QDesktopServices.openUrl(QUrl(url)),style="blue")
            link.setToolTip(url);card.addWidget(link,0,Qt.AlignLeft)
            # Link discreto, área toda clicável; nenhum acesso externo até o clique.
            canal="https://www.youtube.com/@alexandregaldino5508"
            yt=button("",lambda:QDesktopServices.openUrl(QUrl(canal)));self.canal_autor=yt
            yt.setObjectName("action");yt.setAccessibleName(tr("Canal do autor"));yt.setToolTip(canal)
            yt.setMinimumHeight(58);yt.setFixedWidth(300)
            linha=QHBoxLayout(yt);linha.setContentsMargins(10,7,10,7)
            ic=QLabel();pm=QPixmap(36,28);pm.fill(Qt.transparent)
            p=QPainter(pm);p.setRenderHint(QPainter.Antialiasing);p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ff0000"));p.drawRoundedRect(1,2,34,24,6,6)
            p.setBrush(QColor("white"));p.drawPolygon(QPolygonF([QPointF(15,8),QPointF(15,20),QPointF(25,14)]));p.end();ic.setPixmap(pm)
            linha.addWidget(ic);textos=QVBoxLayout();textos.setSpacing(1);linha.addLayout(textos,1)
            a=label("Canal do autor","section");a.setWordWrap(True);b=label("Conheça meu canal no YouTube","sub");b.setWordWrap(True)
            textos.addWidget(a);textos.addWidget(b)
            for widget in (ic,a,b):widget.setAttribute(Qt.WA_TransparentForMouseEvents)
            card.addWidget(yt,0,Qt.AlignRight)
        elif chave == "otimizacao":
            # Uma única instância de ajustes compartilha escolhas nas duas áreas.
            from painel_otimizacoes import PainelOtimizacoes
            tabs=QTabWidget();tabs.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored);l.addWidget(tabs,1)
            self.otimizacao_tabs=tabs
            for titulo,descricao,nomes in (
                ("Desempenho","Avalie o computador, revise a manutenção e configure jogos e gráficos.",("Avaliar desempenho do computador","Manutenção personalizada","Jogos e gráficos")),
                ("Inicialização","Revise os programas que iniciam com o Windows.",("Inicialização",)),
                ("Energia","Consulte planos de energia, suspensão e diagnóstico energético.",("Energia",)),
            ):
                pagina=QWidget();fl=QVBoxLayout(pagina);fl.setContentsMargins(8,8,8,8);fl.setSpacing(10)
                info=label(descricao,"sub");info.setWordWrap(True);fl.addWidget(info)
                if titulo=="Desempenho":
                    # A proposta mostra uma área de ação; cada ação existente mantém sua revisão.
                    painel=box(fl);painel.setContentsMargins(16,16,16,16);painel.setSpacing(12);painel.parentWidget().setProperty("heroRedesign",True)
                    composicao=QBoxLayout(QBoxLayout.LeftToRight);painel.addLayout(composicao);self.desempenho_composicao=composicao
                    hero=QHBoxLayout();hero.setSpacing(14);composicao.addLayout(hero,2)
                    hero.addWidget(ilustracao("velocimetro",132,104),0,Qt.AlignVCenter)
                    texto_hero=QVBoxLayout();texto_hero.setSpacing(6);hero.addLayout(texto_hero,1);texto_hero.addStretch()
                    t=label("Desempenho do sistema","heading");t.setWordWrap(True);texto_hero.addWidget(t)
                    d=label("Avalie e revise ajustes adequados ao seu computador, sem mudanças automáticas.","sub");d.setWordWrap(True);texto_hero.addWidget(d);texto_hero.addStretch()
                    escolhas=QVBoxLayout();escolhas.setSpacing(8);composicao.addLayout(escolhas,3)
                    for nome,explica,ico in (
                        ("Avaliar desempenho do computador","Execute a avaliação do Windows e consulte os resultados.","activity"),
                        ("Manutenção personalizada","Escolha os itens de manutenção e revise antes de aplicar.","clean"),
                        ("Jogos e gráficos","Revise as configurações existentes de jogos e gráficos.","game"),
                    ):
                        acao=self.action(nome)
                        acao.setText("");acao.setObjectName("action");acao.setAccessibleName(nome);acao.setToolTip(nome)
                        acao.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);acao.setMinimumHeight(80)
                        row=QHBoxLayout(acao);row.setContentsMargins(12,8,12,8);row.setSpacing(10)
                        marca=IconeLabel(ico,28,"actionIcon",42);row.addWidget(marca,0,Qt.AlignVCenter)
                        col=QVBoxLayout();col.setSpacing(4);row.addLayout(col,1);col.addStretch()
                        t=label({"Avaliar desempenho do computador":"Avaliar desempenho","Manutenção personalizada":"Revisar manutenção","Jogos e gráficos":"Jogos e gráficos"}[nome],"section");t.setWordWrap(True);col.addWidget(t)
                        d=label(explica,"sub");d.setWordWrap(True);col.addWidget(d);col.addStretch()
                        seta=label("›","heading");row.addWidget(seta,0,Qt.AlignVCenter)
                        for filho in (marca,t,d,seta):filho.setAttribute(Qt.WA_TransparentForMouseEvents)
                        escolhas.addWidget(acao)
                    rodape=QHBoxLayout();fl.addLayout(rodape);rodape.addStretch()
                    rodape.addWidget(button("Restaurar alterações",lambda:self.go("reversao"),"history","blue"));fl.addStretch()
                else:
                    self.grid(fl,nomes,icone);fl.addStretch()
                tabs.addTab(area_interna(pagina),tr(titulo))
            self.painel_otimizacoes=PainelOtimizacoes(self)
            self.ajustes_paginas=[]
            for titulo in ("Personalização","Privacidade"):
                pagina=QWidget();fl=QVBoxLayout(pagina);fl.setContentsMargins(4,4,4,4)
                self.ajustes_paginas.append(fl);tabs.addTab(pagina,tr(titulo))
                if titulo=="Privacidade":fl.addWidget(self.action("Privacidade do Windows e Office","shield"),0,Qt.AlignLeft)
            self.ajustes_paginas[0].addWidget(self.painel_otimizacoes,1)
            def selecionar_ajustes(idx):
                """Move o mesmo painel, sem recarregar nem descartar escolhas."""
                if idx in (3,4):
                    self.ajustes_paginas[idx-3].addWidget(self.painel_otimizacoes,1)
                    self.painel_otimizacoes.show()
                    self.painel_otimizacoes.mostrar_grupo("personalizacao" if idx==3 else "privacidade")
            tabs.currentChanged.connect(selecionar_ajustes)
        elif chave == "reversao":
            from reversao import PainelReversao
            self.painel_reversao=PainelReversao(self);l.addWidget(self.painel_reversao,1)
            continue
        else:
            if chave=="armazenamento":
                from armazenamento import PainelCapacidade
                self.painel_capacidade=PainelCapacidade(self)
                l.addWidget(self.painel_capacidade)
            for titulo, nomes in SECOES.get(chave, ()):
                l.addWidget(label(titulo, "section"))
                self.grid(l, nomes, icone)
            if chave == "configuracoes":
                configs=QBoxLayout(QBoxLayout.LeftToRight);l.addLayout(configs);self.configs_layout=configs
                card=box(configs,weight=1)
                card.addWidget(label("Idioma","heading"))
                combo=QComboBox()
                for codigo, nome in IDIOMAS.items(): combo.addItem(nome,codigo)
                combo.setCurrentIndex(combo.findData(ESCOLHA))
                combo.setMaximumWidth(260)
                card.addWidget(combo)
                self.idioma_config=combo
                salvar=button("Salvar idioma",lambda:alterar_idioma(self,combo.currentData()));salvar.setMaximumWidth(180);card.addWidget(salvar)
                card=box(configs,weight=1);card.addWidget(label("Aparência","heading"))
                tema=QComboBox();tema.addItem(tr("Escuro"),"escuro");tema.addItem(tr("Claro"),"claro")
                tema.setCurrentIndex(tema.findData(ler_tema()));tema.setMaximumWidth(260);card.addWidget(tema)
                self.tema_config=tema
                aplicar=button("Aplicar tema",lambda:alterar_tema(self,tema.currentData()),style="blue");aplicar.setMaximumWidth(180);card.addWidget(aplicar)
        if chave!="otimizacao":
            l.addStretch()
    self.status = label("Pronto", "sub")
    self.status.setWordWrap(True)
    self.status.hide()
    self.atividade = button("Ver operação em andamento", self.ver_fila)
    self.atividade.hide()
    area.addWidget(self.status)
    area.addWidget(self.atividade)
    self.go("inicio")
    self.reflow()

def alterar_tema(self,valor):
    """Salva a preferência existente e sincroniza as duas apresentações."""
    try:
        salvar_tema(valor);aplicar_tema(QApplication.instance(),valor)
    except (OSError,ValueError) as e:
        QMessageBox.warning(self,"WinOptimus",str(e));valor=ler_tema()
    self.tema_config.setCurrentIndex(self.tema_config.findData(valor))


def alterar_idioma(self,valor):
    """Mantém o fluxo de reinício já existente; só grava quando o usuário escolhe."""
    if valor!=self.idioma_escolhido:
        try:
            salvar_idioma(valor);self.idioma_escolhido=valor
            QMessageBox.information(self,"WinOptimus","Reinicie o aplicativo / Restart the application.")
        except OSError as e:
            QMessageBox.warning(self,"WinOptimus",str(e))
    self.idioma_config.setCurrentIndex(self.idioma_config.findData(self.idioma_escolhido))


# Sincroniza página, título e estado dos botões de navegação.
def go(self, i):
    """Resolve um ID estável; aceita índice apenas por compatibilidade interna."""
    i = INDICES[i] if isinstance(i,str) else i
    if not isinstance(i,int) or not 0<=i<len(PAGINAS):
        raise ValueError("Página inválida.")
    self.pagina_atual = PAGINAS[i][0]
    self.stack.setCurrentIndex(i)
    self.title.setText(tr("Painel de controle" if self.pagina_atual=="inicio" else PAGES[i]))
    self.reflow()
    for j, b in enumerate(self.nav):
        b.setChecked(i == j)
    self.nav_scroll.ensureWidgetVisible(self.nav[i])
    if self.pagina_atual=="armazenamento" and self.live and not self.painel_capacidade.iniciado:
        self.painel_capacidade.carregar()
    if self.pagina_atual=="otimizacao" and self.live and not self.painel_otimizacoes.iniciado and not self.busy:
        self.painel_otimizacoes.carregar()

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
        b.setMinimumHeight(76)
        b.setMaximumHeight(100)
        b.setProperty("acaoSetor",True)
        h = QHBoxLayout(b)
        h.setContentsMargins(12, 8, 10, 8)
        h.setSpacing(8)
        badge = IconeLabel(icone_acao(n, i),27,"actionIcon",44,acento="azul")
        h.addWidget(badge)
        words = QVBoxLayout()
        words.setSpacing(1)
        title = label(n, "actionTitle")
        title.setWordWrap(True)
        title.setMinimumWidth(0)
        description = DescricaoCartao(descricao_acao(n) or DICAS[n])
        description.setMinimumWidth(0)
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
    if not hasattr(self,"grids") or not hasattr(self,"stats"):
        return
    largura = max(1, self.width() - 197 - 12 - 40)
    for g, bs in self.grids:
        espaco = largura - (26 if g.parentWidget().objectName() == "card" else 0)
        minimo = 280
        cols = max(1, min(3, (espaco + g.spacing()) // (minimo + g.spacing())))
        if g.parentWidget().property("visualModerno") or g.parentWidget().objectName()=="scrollBody":
            cols=min(cols,max(1,len(bs)))
        for b in bs:
            g.removeWidget(b)
        for c in range(3):
            g.setColumnStretch(c, 1 if c < cols else 0)
            g.setColumnMinimumWidth(c, 0)
        for j, b in enumerate(bs):
            # Altura proporcional à fonte, sem cortar títulos em acessibilidade.
            altura=max(76,16+2*b.fontMetrics().lineSpacing()+28)
            b.setMaximumHeight(altura);b.setMinimumHeight(altura)
            g.addWidget(b, j // cols, j % cols)
    k = max(1, min(5, (largura + 6) // 154))
    if largura<800:
        # A fonte do sistema pode alargar os cartões na tela compacta;
        # a janela ampla continua com os cinco indicadores aprovados.
        minimo=max(154,*(frame.minimumSizeHint().width() for frame,*_ in self.metrics))
        k=min(k,max(1,(largura+6)//(minimo+6)))
    for j, (frame, *_) in enumerate(self.metrics):
        self.stats.removeWidget(frame)
        self.stats.addWidget(frame, j // k, j % k)
    for c in range(5):
        self.stats.setColumnStretch(c,int(c<k));self.stats.setColumnMinimumWidth(c,0)
    from dashboard import reflow_painel
    reflow_painel(self, largura)
    if hasattr(self,"hardware_resumo"):self.hardware_resumo.reflow(largura-20)
    if hasattr(self,"painel_reversao"):self.painel_reversao.reflow(largura)
    if hasattr(self,"painel_protecao"):self.painel_protecao.reflow(largura)
    if hasattr(self,"desempenho_composicao"):self.desempenho_composicao.setDirection(QBoxLayout.LeftToRight if largura>=800 and self.fontMetrics().height()<24 else QBoxLayout.TopToBottom)
    if hasattr(self,"painel_otimizacoes"):self.painel_otimizacoes.reflow(largura-30)
    if hasattr(self,"painel_rede"):self.painel_rede.reflow(largura+12)
    if hasattr(self,"painel_programas"):self.painel_programas.reflow(largura)
    if hasattr(self,"configs_layout"):
        self.configs_layout.setDirection(QBoxLayout.LeftToRight if largura>=650 else QBoxLayout.TopToBottom)
    if hasattr(self,"canal_autor"):
        yt=self.canal_autor;layout=yt.layout()
        yt.setMinimumHeight(max(58,layout.totalHeightForWidth(yt.width())+2 if layout.hasHeightForWidth() else layout.sizeHint().height()+2))
    if hasattr(self,"sobre_top"):
        self.sobre_top.setDirection(QBoxLayout.LeftToRight if largura>=800 else QBoxLayout.TopToBottom)

# Abre o seletor de ferramentas e favoritos.
def buscar(self):
    registros = registros_busca(DICAS)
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

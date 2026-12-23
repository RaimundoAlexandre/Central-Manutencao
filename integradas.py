"""Consultas nativas em tabelas Qt, sem executar alterações ao abrir a janela."""
import csv
from PySide6.QtCore import Qt, QRectF, Signal,QSize,QSignalBlocker
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QHeaderView, QLineEdit, QLabel,
    QTabWidget, QWidget, QComboBox, QFileDialog, QMessageBox, QScrollArea, QInputDialog,QProgressBar,QRadioButton,QCheckBox,QButtonGroup,QGridLayout,QPlainTextEdit)
from componentes import button, label, box, painel, cartao_grade,barra_progresso
from tema import estado_visual
from consulta_componentes import resumo_cards,mostrar_resumo,render_seguranca,render_estatisticas
from desempenho import Tarefa
from sistema import ps, launch, verificar_defender
from visual import confirmar, resultado

from consultas_windows import CONSULTAS, FALLBACK, consultar, formatar, otimizar, rastrear, mapa_discos, segmentos_disco, atualizacoes_disponiveis,historico_atualizacoes

class BarraDisco(QWidget):
    """Desenha a geometria real em escala; a legenda mantém partições pequenas legíveis."""
    def __init__(self,total,segmentos):
        super().__init__()
        self.total=total
        self.segmentos=segmentos
        self.setFixedHeight(30)

    @staticmethod
    def cor(particao):
        """Distingue partições do sistema, regiões listadas e intervalos."""
        if particao is None:
            return "#4b5563"
        return "#9878d5" if particao.get("IsSystem") or particao.get("IsBoot") else "#4b91e3"

    def paintEvent(self,event):
        painter=QPainter(self)
        for inicio,tamanho,p in self.segmentos:
            painter.fillRect(QRectF(self.width()*inicio/self.total,0,
                self.width()*tamanho/self.total,self.height()),QColor(self.cor(p)))
        painter.end()


# Consultas longas usam lista compacta + detalhes sem popup ao selecionar.
LISTAS_DETALHES={
    "Dispositivos":(0,1,2),"Serviços":(0,2,3),"Agendador":(0,2),
    "Recursos opcionais":(0,1),"Eventos":(0,1,2),"Confiabilidade":(0,1,2),
    "Recursos":(0,1,3),"Conexões ativas":(0,2,4),
}
ICONES_CONSULTA={"Segurança":"shield","Firewall":"shield","Ameaças":"shield",
    "Rotas de rede":"network","Estatísticas":"network","Conexões ativas":"network",
    "Eventos":"history","Confiabilidade":"activity","Recursos":"cpu","Serviços":"settings",
    "Agendador":"calendar","Dispositivos":"monitor","Recursos opcionais":"package",
    "Windows Update":"refresh"}

class TelaIntegrada(QDialog):
    """Painel pesquisável; operações administrativas ainda não validadas ficam no atalho avançado."""
    etapa_disco=Signal(int,int,str)

    def __init__(self,parent,nome):
        super().__init__(parent)
        self.nome=nome;self.job=None;self.dados=[];self.first=True
        self.setWindowTitle(nome);self.resize(960 if nome in LISTAS_DETALHES else 920,550)
        self.estado_consultas={};self.resumos={};self.botoes_consulta=[]
        layout=QVBoxLayout(self)
        layout.setContentsMargins(18,16,18,16);layout.setSpacing(10)
        icone="disk" if nome in ("Gerenciar discos","Otimizar discos") else "monitor" if nome in ("Informações do sistema","Versão do Windows") else ICONES_CONSULTA.get(nome,"repair")
        subtitulo={"Segurança":"Estado do Microsoft Defender e das proteções do Windows.", "Estatísticas":"Contadores acumulados por adaptador.", "Rotas de rede":"Tabela de roteamento local e rastreamento sob demanda.", "Recursos":"Processos e consumo registrados pelo Windows; consulta somente leitura.", "Windows Update":"Histórico e disponibilidade consultados pelo Windows Update."}.get(nome,"Consulta integrada do Windows.")
        painel(layout,nome,subtitulo,icone)
        self.tabs=QTabWidget();layout.addWidget(self.tabs,1)
        page=QWidget();body=QVBoxLayout(page);self.tabs.addTab(page,"Consulta")
        if nome in LISTAS_DETALHES:
            self.resumos["consulta"]=resumo_cards(body,("Registros consultados","Exibidos no filtro"))
        self.busca=QLineEdit();self.busca.setClearButtonEnabled(True);self.busca.setPlaceholderText("Filtrar resultados…");body.addWidget(self.busca)
        self.table=self.tabela(CONSULTAS[nome][2]);body.addWidget(self.table,1)
        self.busca.textChanged.connect(self.filtrar)
        if nome in LISTAS_DETALHES:
            body.removeWidget(self.table);area=QHBoxLayout();body.addLayout(area,1);area.addWidget(self.table,3)
            card=box(area,weight=2);card.setContentsMargins(12,10,12,10)
            card.addWidget(label("Detalhes do registro","section"))
            self.detalhe=QPlainTextEdit();self.detalhe.setReadOnly(True);self.detalhe.setPlaceholderText("Selecione uma linha para consultar todos os campos.")
            card.addWidget(self.detalhe,1)
            visiveis=LISTAS_DETALHES[nome]
            for j in range(self.table.columnCount()):self.table.setColumnHidden(j,j not in visiveis)
            self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
            self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.table.cellDoubleClicked.disconnect()
            if nome=="Conexões ativas":self.table.setHorizontalHeaderLabels(("Local","Porta local","Remoto","Porta remota","Estado","PID"))
            self.table.itemSelectionChanged.connect(self.detalhar_linha)
        if nome in ("Informações do sistema","Versão do Windows","Otimizar discos","Inicialização","Segurança","Estatísticas"):
            self.busca.setVisible(nome in ("Inicialização","Estatísticas"))
            self.table.hide()
            scroll=QScrollArea();scroll.setWidgetResizable(True)
            self.cards_widget=QWidget();self.cards_widget.setObjectName("scrollBody");self.cards_layout=QVBoxLayout(self.cards_widget)
            self.cards_layout.setContentsMargins(0,0,0,0);scroll.setWidget(self.cards_widget)
            body.insertWidget(1,scroll,1)
            self.escolha=QButtonGroup(self);self.escolha.setExclusive(nome!="Otimizar discos")
            self.escolha.idClicked.connect(lambda _:self.estado())
        if nome not in ("Windows Update","Rotas de rede","Segurança"):
            self.tabs.tabBar().hide()
        row=QHBoxLayout();body.addLayout(row)
        self.consulta=button("Atualizar lista",self.recarregar,style="blue")
        row.addWidget(self.consulta)
        if nome!="Otimizar discos":row.addWidget(button("Exportar CSV",self.exportar))
        if nome not in ("Informações do sistema","Versão do Windows","Otimizar discos","Inicialização","Segurança","Estatísticas") and nome not in LISTAS_DETALHES:
            row.addWidget(button("Ver detalhes",lambda:self.detalhes_registro(self.table,self.table.currentRow())))
        row.addStretch()
        self.acoes=[]
        if nome=="Otimizar discos":
            for title, modo in (("Analisar seleção",True),("Otimizar seleção",False)):
                b=button(title,lambda a=modo:self.otimizar(a));row.addWidget(b);self.acoes.append(b)
        if nome in FALLBACK:
            row.addWidget(button("Abrir no Windows",self.avancado))
        if nome=="Gerenciar discos":
            self.busca.hide()
            filtros=QHBoxLayout();filtros.addWidget(label("Disco","sub"))
            self.disco_filtro=QComboBox();self.disco_filtro.addItem("Todos os discos",None);filtros.addWidget(self.disco_filtro,1)
            self.disco_filtro.currentIndexChanged.connect(self.filtrar_particoes)
            legenda=label("Azul: dados • Roxo: sistema • Cinza: intervalo","sub");legenda.setWordWrap(True);filtros.addWidget(legenda)
            body.insertLayout(0,filtros)
            scroll=QScrollArea();scroll.setWidgetResizable(True)
            self.map_widget=QWidget();self.map_widget.setObjectName("scrollBody");self.map_layout=QGridLayout(self.map_widget)
            self.map_layout.setContentsMargins(0,0,0,0)
            scroll.setWidget(self.map_widget);scroll.setMinimumHeight(125);body.insertWidget(1,scroll,2)
            self.table.setMinimumHeight(105);self.table.setMaximumHeight(190)
            self.particao_nota=label("Selecione uma partição para revisar o alvo.","sub");self.particao_nota.setWordWrap(True);body.addWidget(self.particao_nota)
            aviso=label("Formatar, excluir, criar e redimensionar: somente VHD de teste. Nome/letra: volumes de dados elegíveis.","warning");aviso.setWordWrap(True);body.addWidget(aviso)
            partrow=QHBoxLayout();body.addLayout(partrow)
            for titulo,acao in (("Formatar","formatar"),("Excluir partição","excluir"),("Redimensionar","redimensionar")):
                b=button(titulo,lambda a=acao:self.particao(a),style="danger" if acao!="redimensionar" else "")
                partrow.addWidget(b);self.acoes.append(b)
            self.edicao=[]
            for titulo,acao in (("Alterar nome","nome"),("Alterar letra","letra")):
                b=button(titulo,lambda a=acao:self.editar_disco(a));partrow.addWidget(b);self.edicao.append(b)
            self.criar=button("Criar partição (VHD)",self.criar_particao);partrow.addWidget(self.criar)
        if nome=="Windows Update":
            self.tabs.setTabText(0,"Histórico de atualizações")
            self.busca.hide()
            self.table.setColumnCount(4);self.table.setHorizontalHeaderLabels(("Atualização","Data","Resultado","Operação"))
            self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
            self.update_summary=label("Verifique as atualizações disponíveis para obter seu estado atual.","sub")
            body.insertWidget(0,self.update_summary)
            pg=QWidget();col=QVBoxLayout(pg);self.tabs.addTab(pg,"Atualizações disponíveis")
            self.update_table=self.tabela(("Atualização","KB","Baixada","Tamanho máximo","Reinício"));col.addWidget(self.update_table,1)
            self.update_table.horizontalHeader().setStretchLastSection(False);self.update_table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
            self.update_button=button("Verificar atualizações",lambda:self.executar(atualizacoes_disponiveis,"updates"),style="blue")
            acoes=QHBoxLayout();col.addLayout(acoes);acoes.addWidget(self.update_button);acoes.addWidget(button("Exportar CSV",self.exportar));acoes.addStretch();acoes.addWidget(button("Abrir Windows Update",self.avancado))
            aviso=label("A instalação permanece no Windows Update para não interferir no orquestrador do sistema.","sub");aviso.setWordWrap(True);col.addWidget(aviso)
        if nome=="Rotas de rede":
            self.tabs.setTabText(0,"Tabela de rotas")
            self.resumos["rotas"]=resumo_cards(body,("Rotas IPv4","Rotas IPv6"),posicao=0)
            # Move o resumo e o filtro acima da lista, mantendo todas as colunas na exportação.
            filtros=QHBoxLayout();body.removeWidget(self.busca);filtros.addWidget(self.busca,1)
            self.familia=QComboBox();self.familia.addItems(["Todas as famílias","IPv4","IPv6"]);filtros.addWidget(self.familia);body.insertLayout(1,filtros)
            self.familia.currentIndexChanged.connect(self.filtrar)
            self.table.horizontalHeader().setStretchLastSection(False);self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
            trace=QWidget();col=QVBoxLayout(trace);self.tabs.addTab(trace,"Rastrear rota")
            nota=label("Informe um host ou IP. * indica tentativa sem resposta, não necessariamente falha de conexão.","sub");nota.setWordWrap(True);col.addWidget(nota)
            self.host=QComboBox();self.host.setEditable(True)
            self.host.addItems(["google.com","cloudflare.com","microsoft.com","8.8.8.8"]);col.addWidget(self.host)
            self.traces=self.tabela(("Salto","Tentativa 1","Tentativa 2","Tentativa 3","Endereço"));col.addWidget(self.traces,1)
            self.tracebutton=button("Iniciar rastreamento",self.trace,style="blue");col.addWidget(self.tracebutton)
            col.addWidget(button("Exportar CSV",self.exportar))
        if nome=="Segurança":
            self.tabs.setTabText(0,"Microsoft Defender")
            self.seguranca_tables={}
            self.seguranca_notas={}
            for consulta in ("Firewall","Ameaças"):
                pg=QWidget();col=QVBoxLayout(pg);self.tabs.addTab(pg,consulta)
                nota=label("Consulte os estados dos perfis." if consulta=="Firewall" else "Histórico de detecções; não indica necessariamente ameaças ativas.","sub");nota.setWordWrap(True);col.addWidget(nota)
                self.seguranca_notas[consulta]=nota
                table=self.tabela(CONSULTAS[consulta][2]);col.addWidget(table,1)
                table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
                self.seguranca_tables[consulta]=table
                b=button("Consultar",lambda c=consulta:self.executar(lambda:consultar(c),c),style="blue")
                acoes=QHBoxLayout();col.addLayout(acoes);acoes.addWidget(b);self.botoes_consulta.append(b);acoes.addWidget(button("Exportar CSV",self.exportar));acoes.addStretch()
            scanrow=QHBoxLayout();body.addLayout(scanrow)
            for titulo,script in (("Verificação rápida","Start-MpScan -ScanType QuickScan"),("Verificação completa","Start-MpScan -ScanType FullScan"),("Atualizar definições","Update-MpSignature")):
                b=button(titulo,lambda t=titulo,s=script:self.defender(t,s));scanrow.addWidget(b);self.acoes.append(b)
        self.status=label("Aguardando consulta…","sub");self.status.setWordWrap(True);layout.addWidget(self.status)
        self.barra_consulta=barra_progresso(altura=12,indeterminado=True,texto=False);self.barra_consulta.hide();layout.addWidget(self.barra_consulta)
        if nome=="Otimizar discos":
            self.barra_operacao=QProgressBar();self.barra_operacao.hide();layout.addWidget(self.barra_operacao)
            self.etapa_disco.connect(self.progresso_disco)
        rodape=QHBoxLayout();rodape.addStretch();self.fechar=button("Fechar",self.reject);rodape.addWidget(self.fechar);layout.addLayout(rodape)
        self.table.itemSelectionChanged.connect(self.estado)
        self.tabs.currentChanged.connect(self.status_aba)
        self.estado()

    def showEvent(self,event):
        super().showEvent(event)
        if self.first:
            self.first=False;self.recarregar()

    def recarregar(self):
        """Leitura automática; a seleção e a consulta nunca iniciam reparos."""
        if self.nome=="Gerenciar discos":
            self.executar(lambda:(consultar(self.nome),mapa_discos()),"discos_completo")
        elif self.nome=="Windows Update":
            self.executar(historico_atualizacoes,"historico")
        else:self.executar(lambda:consultar(self.nome),"consulta")

    def render_cartoes(self):
        """Apresentações específicas para dados curtos, armazenamento e inicialização."""
        while self.cards_layout.count():
            item=self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().hide();item.widget().deleteLater()
        for b in self.escolha.buttons():self.escolha.removeButton(b)
        if self.nome=="Segurança":
            render_seguranca(self.cards_layout,self.dados);self.cards_layout.addStretch();return
        if self.nome=="Estatísticas":
            render_estatisticas(self.cards_layout,self.dados,self.busca.text().casefold());self.cards_layout.addStretch();return
        if self.nome in ("Informações do sistema","Versão do Windows"):
            if not self.dados:self.cards_layout.addWidget(label("Nenhum registro disponível.","sub"));return
            grid=QGridLayout();wrap=QWidget();wrap.setLayout(grid)
            self.cards_layout.addWidget(wrap)
            campos=dict(zip(CONSULTAS[self.nome][1],CONSULTAS[self.nome][2]))
            grupos=(("Computador","monitor",("Name","Manufacturer","Model","Domain")),
                    ("Sistema operacional","repair",("Windows","Build","SystemType")),
                    ("Processador e memória","cpu",("CPU","NumberOfLogicalProcessors","TotalPhysicalMemory")),
                    ("Firmware","monitor",("BIOS",))) if self.nome=="Informações do sistema" else (
                    ("Sistema operacional","monitor",("Caption","Version","BuildNumber","OSArchitecture")),
                    ("Datas","history",("InstallDate","LastBootUpTime")))
            for i,(titulo,icone,chaves) in enumerate(grupos):
                card=cartao_grade(grid,i,titulo,icone)
                for k in chaves:
                    linha=QHBoxLayout();chave=label(campos[k],"sub");chave.setWordWrap(True);linha.addWidget(chave,1)
                    texto=label(formatar(k,self.dados[0].get(k) if self.dados else None))
                    texto.setWordWrap(True);texto.setTextInteractionFlags(Qt.TextSelectableByMouse);linha.addWidget(texto,2);card.addLayout(linha)
                card.addStretch()
        else:
            q=self.busca.text().casefold()
            for i,d in enumerate(self.dados):
                if q and not any(q in str(v).casefold() for v in d.values()):continue
                card=box(self.cards_layout)
                if self.nome=="Otimizar discos":
                    row=QHBoxLayout();card.addLayout(row)
                    radio=QCheckBox(f"{d.get('DriveLetter','?')}:  {d.get('FileSystemLabel') or 'Unidade local'}")
                    radio.setEnabled(self.volume_valido(d))
                    self.escolha.addButton(radio,i);row.addWidget(radio,1)
                    row.addWidget(label(f"{d.get('MediaType') or 'Mídia não identificada'} • {d.get('FileSystem') or 'Formato desconhecido'}","sub"))
                    total=d.get("Size");livre=d.get("SizeRemaining")
                    if isinstance(total,(int,float)) and isinstance(livre,(int,float)) and 0<=livre<=total and total>0:
                        barra=QProgressBar();barra.setRange(0,100);barra.setValue(round(100*(total-livre)/total));barra.setFixedHeight(16);card.addWidget(barra)
                        card.addWidget(label(f"{formatar('Size',total-livre)} utilizados • {formatar('Size',livre)} livres","sub"))
                    card.addWidget(label("Saúde: "+formatar("HealthStatus",d.get("HealthStatus"))+" • Última otimização: não consultada","sub"))
                    if not self.volume_valido(d):card.addWidget(label("Volume não suportado para esta operação.","sub"))
                else:
                    row=QHBoxLayout();card.addLayout(row)
                    row.addWidget(label(str(d.get("Name") or "Aplicativo"),"section"),1)
                    row.addWidget(button("Detalhes",lambda j=i:self.detalhes_registro(self.table,j)))
                    origem=label(str(d.get("User") or "Conta não informada"),"sub");origem.setWordWrap(True);card.addWidget(origem)
        self.cards_layout.addStretch()

    def tabela(self,headers):
        t=QTableWidget(0,len(headers));t.setHorizontalHeaderLabels(headers)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers);t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.SingleSelection);t.setAlternatingRowColors(True)
        t.verticalHeader().hide();t.verticalHeader().setDefaultSectionSize(35);t.setShowGrid(False);t.setWordWrap(False);t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        t.horizontalHeader().setResizeContentsPrecision(80)
        t.horizontalHeader().setStretchLastSection(True)
        t.cellDoubleClicked.connect(lambda i,j: self.detalhes_registro(t,i))
        return t

    def detalhar_linha(self):
        """Mostra todos os campos da linha atual, inclusive colunas ocultas."""
        if not hasattr(self,"detalhe"):return
        i=self.table.currentRow()
        if i<0 or self.table.isRowHidden(i) or not self.table.selectedItems():self.detalhe.clear();return
        self.detalhe.setPlainText("\n\n".join(f"{self.table.horizontalHeaderItem(j).text()}: {self.table.item(i,j).text()}" for j in range(self.table.columnCount()) if self.table.item(i,j)))

    def status_aba(self,*_):
        """Evita exibir o resultado de uma aba como se pertencesse a outra."""
        if self.job:return
        i=self.tabs.currentIndex()
        modo=({"Windows Update":("historico","updates"),"Rotas de rede":("consulta","trace"),"Segurança":("consulta","Firewall","Ameaças")}.get(self.nome,("consulta",)))[i]
        mensagem=self.estado_consultas.get(modo,"Ainda não consultado.")
        self.status.setText(mensagem);estado_visual(self.status,"aviso" if mensagem.startswith("Consulta indisponível") else "neutro")

    def detalhes_registro(self,table,i):
        """Lê a linha inteira sem executar qualquer ação administrativa."""
        if not 0<=i<table.rowCount() or table.isRowHidden(i):
            return
        campos=[]
        for j in range(table.columnCount()):
            item=table.item(i,j)
            if item:
                campos.append(f"{table.horizontalHeaderItem(j).text()}: {item.text()}")
        if campos:
            resultado(self,self.nome,"Consulta","Detalhes do registro selecionado.","\n\n".join(campos))

    def filtrar(self,*_):
        q=self.busca.text().casefold()
        for i in range(self.table.rowCount()):
            corresponde=any(q in self.table.item(i,j).text().casefold() if self.table.item(i,j) else False for j in range(self.table.columnCount()))
            if self.nome=="Rotas de rede" and self.familia.currentIndex():
                corresponde=corresponde and self.table.item(i,4).text()==self.familia.currentText()
            self.table.setRowHidden(i,not corresponde)
        if self.nome in ("Inicialização","Estatísticas") and hasattr(self,"cards_layout"):self.render_cartoes()
        if self.nome in LISTAS_DETALHES and "consulta" in self.estado_consultas and not self.estado_consultas["consulta"].startswith("Consulta indisponível"):
            mostrar_resumo(self.resumos["consulta"],(self.table.rowCount(),sum(not self.table.isRowHidden(i) for i in range(self.table.rowCount()))))
        self.detalhar_linha()
        self.estado()

    @staticmethod
    def volume_valido(dado):
        """Somente volumes fixos NTFS com identidade utilizável."""
        return bool(dado.get("UniqueId") and dado.get("DriveLetter") and dado.get("FileSystem")=="NTFS")

    def unidades_selecionadas(self):
        """A seleção é independente da tabela oculta e permite vários volumes."""
        return [self.dados[i] for i in range(len(self.dados))
                if self.escolha.button(i) and self.escolha.button(i).isChecked()
                and self.volume_valido(self.dados[i])]

    def unidade_selecionada(self):
        """Compatibilidade com consultas que usam um único volume."""
        return next(iter(self.unidades_selecionadas()),None)

    def particao_selecionada(self,somente_virtual=True):
        """Somente um alvo visível e elegível pode entrar no fluxo destrutivo."""
        i=self.table.currentRow()
        if not 0<=i<len(self.dados) or self.table.isRowHidden(i) or not self.table.selectedItems():return None
        dado=self.dados[i]
        try:
            from disco_operacoes import proteger
            proteger(dado,somente_virtual=somente_virtual)
        except ValueError:return None
        return dict(dado)

    @staticmethod
    def alvo_texto(dado):
        """Identificação legível apenas da partição selecionada."""
        letra=dado.get("DriveLetter")
        return f"Disco {dado.get('DiskNumber','?')} • Partição {dado.get('PartitionNumber','?')} • {str(letra)+':' if letra else 'Sem letra'} • {formatar('Size',dado.get('Size'))} • {formatar('Type',dado.get('Type'))}"

    def filtrar_particoes(self,*_):
        """Filtra a visão sem reordenar a lista usada para validar a identidade."""
        if not hasattr(self,"disco_filtro"):return
        numero=self.disco_filtro.currentData()
        self.table.clearSelection()
        for n,widget in getattr(self,"map_cards",[]):widget.setVisible(numero is None or numero==n)
        for i,d in enumerate(self.dados):
            self.table.setRowHidden(i,numero is not None and d.get("DiskNumber")!=numero)
        self.estado()

    def particao(self,acao):
        from disco_operacoes import executar,limites
        dado=self.particao_selecionada()
        if self.job or self.manutencao_ativa() or dado is None:return
        self.alvo_particao=dado
        if acao=="redimensionar":
            self.executar(lambda:limites(dado),"limites_particao")
            return
        nome="Formatar" if acao=="formatar" else "Excluir partição"
        alvo=self.alvo_texto(dado)+" • NTFS (revalidado antes de executar)"
        if confirmar(self,f"{alvo}\nTodos os dados da partição selecionada serão perdidos. Confirme que este é um VHD de teste.",nome):
            self.executar(lambda:executar(dado,acao),"particao_alterada")

    def editar_disco(self,acao):
        from disco_operacoes import editar_volume
        dado=self.particao_selecionada(False)
        if not dado or self.job or self.manutencao_ativa():return
        alvo=self.alvo_texto(dado)
        valor,ok=QInputDialog.getText(self,"Alterar volume",alvo+" • "+("Novo nome" if acao=="nome" else "Nova letra (D–Z)"))
        if acao=="letra":valor=valor.strip().upper().rstrip(":")
        if ok and valor and confirmar(self,f"{alvo}\nNovo valor: {valor}. Alterar letra pode interromper aplicativos e atalhos.","Aplicar"):
            self.executar(lambda:editar_volume(dado,acao,valor),"particao_alterada")
    def criar_particao(self):
        from disco_operacoes import criar_virtual
        d=next((x for x in getattr(self,"mapa_atual",[]) if x.get("Number")==self.disco_filtro.currentData()),None)
        if self.job or self.manutencao_ativa() or not d or d.get("BusType")!="File Backed Virtual":return
        maximo=min(2147483647,int(d.get("LargestFreeExtent") or 0)//1048576)
        if maximo<1:return
        n,ok=QInputDialog.getInt(self,"Criar partição",f"Disco VHD {d['Number']} • tamanho MiB",maximo,1,maximo)
        if ok and confirmar(self,f"Criar e formatar uma nova partição NTFS de {n} MiB no VHD {d['Number']}?","Criar"):
            self.executar(lambda:criar_virtual(d,n*1048576),"particao_alterada")
    def estado(self,*_):
        self.consulta.setEnabled(not self.job);self.fechar.setEnabled(not self.job)
        for b in self.botoes_consulta:b.setEnabled(not self.job)
        if self.nome=="Otimizar discos":
            self.cards_widget.setEnabled(not self.job)
            if not self.job:
                n=len(self.unidades_selecionadas());self.acoes[0].setText(f"Analisar seleção ({n})");self.acoes[1].setText(f"Otimizar seleção ({n})")
        if self.nome=="Gerenciar discos":
            i=self.table.currentRow()
            if not 0<=i<len(self.dados) or self.table.isRowHidden(i) or not self.table.selectedItems():
                self.particao_nota.setText("Selecione uma partição para revisar o alvo.")
            else:
                self.particao_nota.setText(self.alvo_texto(self.dados[i])+(" • Alterações disponíveis apenas em VHD de teste." if self.particao_selecionada() else " • Somente leitura (partição protegida ou fora do escopo)."))
        for b in self.acoes:
            valido=(self.unidade_selecionada() is not None if self.nome=="Otimizar discos"
                    else self.particao_selecionada() is not None if self.nome=="Gerenciar discos" else True)
            b.setEnabled(not self.job and valido and not getattr(self.parent(),"busy",False))
        if hasattr(self,"edicao"):
            for b in self.edicao:b.setEnabled(not self.job and self.particao_selecionada(False) is not None and not getattr(self.parent(),"busy",False))
            selecionado=next((d for d in getattr(self,"mapa_atual",[]) if d.get("Number")==self.disco_filtro.currentData()),{})
            self.criar.setEnabled(not self.job and selecionado.get("BusType")=="File Backed Virtual" and (selecionado.get("LargestFreeExtent") or 0)>=1048576)
        if hasattr(self,"update_button"):self.update_button.setEnabled(not self.job)
        if hasattr(self,"map_button"):self.map_button.setEnabled(not self.job)
        if hasattr(self,"tracebutton"):self.tracebutton.setEnabled(not self.job)
    def executar(self,fn,modo):
        if self.job:return
        self.modo=modo;self.job=Tarefa(fn,self);self.status.setText("Em andamento…");estado_visual(self.status,"info");self.barra_consulta.setVisible(modo!="otimizacao");self.estado()
        self.job.resultado.connect(self.concluido);self.job.finished.connect(self.fim);self.job.start()
    def preencher(self,table,rows):
        table.setUpdatesEnabled(False);table.blockSignals(True);table.clearSelection()
        table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,v in enumerate(row):
                item=QTableWidgetItem(str(v));item.setToolTip(str(v));table.setItem(i,j,item)
        table.resizeColumnsToContents()
        for j in range(table.columnCount()):
            if table.isColumnHidden(j):continue
            if table is self.table and self.nome in LISTAS_DETALHES:
                # A primeira coluna ocupa o espaço restante; os demais campos têm largura compacta.
                if j:table.setColumnWidth(j,min(125,max(75,table.columnWidth(j))))
            else:
                # Cabeçalhos compactos não devem perder texto em telas menores.
                largura=table.fontMetrics().horizontalAdvance(table.horizontalHeaderItem(j).text())+22
                table.setColumnWidth(j,min(360,max(85,largura,table.columnWidth(j))))
        table.blockSignals(False);table.setUpdatesEnabled(True)
    def concluido(self,r):
        if isinstance(r,Exception):
            modo=self.modo
            msg="Consulta indisponível: "+str(r)[:320] if modo in ("consulta","historico","updates","Firewall","Ameaças","trace") else "Não concluído: "+str(r)[:320]
            if modo=="consulta":
                self.dados=[];self.table.setRowCount(0)
                if hasattr(self,"cards_layout"):self.render_cartoes()
                for vals in self.resumos.values():mostrar_resumo(vals)
                self.detalhar_linha()
            elif modo in ("discos_completo","mapa","particao_alterada","limites_particao"):
                self.dados=[];self.table.setRowCount(0);self.preencher_mapa([])
            elif modo in ("historico","updates","Firewall","Ameaças","trace"):
                tabela=self.table if modo=="historico" else self.update_table if modo=="updates" else self.traces if modo=="trace" else self.seguranca_tables[modo]
                tabela.setRowCount(0)
                if modo=="updates":self.update_summary.setText("Última consulta indisponível.")
            self.estado_consultas[modo]=msg;self.status.setText(msg);estado_visual(self.status,"aviso");self.estado();return
        if self.modo=="consulta":
            self.dados=r;self.estado_consultas["consulta"]=f"{len(r)} registro(s) encontrados."
            self.preencher(self.table,[[formatar(k,d.get(k)) for k in CONSULTAS[self.nome][1]] for d in r]);self.filtrar()
            if hasattr(self,"cards_layout") and self.nome not in ("Inicialização","Estatísticas"):self.render_cartoes()
            if self.nome=="Rotas de rede":mostrar_resumo(self.resumos["rotas"],(sum(formatar("AddressFamily",d.get("AddressFamily"))=="IPv4" for d in r),sum(formatar("AddressFamily",d.get("AddressFamily"))=="IPv6" for d in r)))
            self.status.setText(self.estado_consultas["consulta"])
            self.estado()
        elif self.modo=="otimizacao":
            falhas,detalhes=r
            self.status.setText("Operações com falhas; consulte o histórico." if falhas else ("Análise concluída com sucesso." if getattr(self,"analisando_disco",False) else "Discos selecionados otimizados com sucesso."))
            estado_visual(self.status,"aviso" if falhas else "sucesso")
            pai=self.parent()
            if hasattr(pai,"complete"):
                pai.complete(self.nome,("Parcial" if falhas else "Consultado" if getattr(self,"analisando_disco",False) else "Executado",self.status.text()),detalhes,mostrar_popup=False)
            self.status.setToolTip(detalhes)
        elif self.modo=="discos_completo":
            self.dados,discos=r
            self.preencher(self.table,[[formatar(k,d.get(k)) for k in CONSULTAS[self.nome][1]] for d in self.dados])
            self.preencher_mapa(discos)
            self.status.setText(f"{len(discos)} disco(s) • {len(self.dados)} partição(ões)");self.estado()
        elif self.modo=="historico":
            estados={0:"Não iniciado",1:"Em andamento",2:"Concluído",3:"Concluído com erros",4:"Falhou",5:"Cancelado"}
            self.preencher(self.table,[[d.get("Title",""),d.get("Date",""),estados.get(d.get("Result"),"Desconhecido"),"Instalação" if d.get("Operation")==1 else "Desinstalação" if d.get("Operation")==2 else "Desconhecida"] for d in r])
            self.status.setText(f"{len(r)} eventos recentes do Windows Update.")
        elif self.modo in ("Firewall","Ameaças"):
            self.preencher(self.seguranca_tables[self.modo],[[formatar(k,d.get(k)) for k in CONSULTAS[self.modo][1]] for d in r])
            self.status.setText(f"{len(r)} registro(s) encontrados.")
        elif self.modo=="updates":
            self.preencher(self.update_table,[[formatar(k,d.get(k)) for k in ("Title","KB","Downloaded","Size","Reboot")] for d in r])
            self.status.setText(f"{len(r)} atualização(ões) de software encontradas.")
            from datetime import datetime
            self.update_summary.setText(f"Última verificação nesta sessão: {datetime.now():%d/%m/%Y %H:%M} • {len(r)} disponíveis")
        elif self.modo=="limites_particao":
            self.limites_resultado=r
        elif self.modo=="particao_alterada":
            self.dados=[];self.table.setRowCount(0);self.preencher_mapa([])
            self.status.setText("Operação retornou sem erro. Consulte novamente o disco.")
            resultado(self,self.nome,"Executado","Consulte novamente a geometria do disco.",str(r))
        elif self.modo=="mapa":
            self.preencher_mapa(r)
            self.status.setText(f"{len(r)} disco(s) encontrados.")
        elif self.modo=="trace":
            self.preencher(self.traces,r);self.status.setText(f"{len(r)} salto(s) identificados.")
        elif self.modo=="defender_rapido":
            estado,mensagem=r;self.status.setText(estado);resultado(self,self.nome,estado,mensagem)
        else:
            self.status.setText("Comando concluído pelo Windows. Consulte os detalhes.")
            resultado(self,self.nome,"Executado","O comando retornou sem erro.",str(r))
        if self.modo in ("consulta","historico","updates","Firewall","Ameaças","trace"):
            self.estado_consultas[self.modo]=self.status.text();estado_visual(self.status,"neutro")
    def preencher_mapa(self,discos):
        """Reconstrói o mapa em cartões sem oferecer alterações de partição."""
        while self.map_layout.count():
            item=self.map_layout.takeAt(0)
            if item.widget():
                item.widget().hide();item.widget().deleteLater()
        self.map_cards=[];self.mapa_atual=discos
        self.disco_filtro.blockSignals(True);self.disco_filtro.clear();self.disco_filtro.addItem("Todos os discos",None)
        for i,d in enumerate(discos):
            self.disco_filtro.addItem(f"Disco {d.get('Number','?')} — {d.get('Name') or 'Sem nome'}",d.get("Number"))
            card=cartao_grade(self.map_layout,i,f"Disco {d.get('Number','?')} • {d.get('Name') or 'Sem nome'}","disk");self.map_cards.append((d.get("Number"),card.parentWidget()))
            card.setContentsMargins(8,5,8,5);card.setSpacing(3)
            card.addWidget(label(formatar("Size",d.get("Size"))+" • Maior espaço não alocado: "+formatar("Size",d.get("LargestFreeExtent")),"sub"))
            try:segmentos=segmentos_disco(d)
            except ValueError:
                card.addWidget(label("Geometria indisponível; consulte a tabela de partições.","warning"))
                continue
            barra=BarraDisco(d["Size"],segmentos);barra.setFixedHeight(20);card.addWidget(barra)
            linhas=[]
            for _,tamanho,p in segmentos:
                if p is None:nome="Intervalo sem partição listada"
                else:
                    letra=p.get("DriveLetter")
                    nome=f"Partição {p.get('PartitionNumber','?')}"+(f" • {letra}:" if letra else "")+f" • {formatar('Type',p.get('Type'))}"
                if p is not None and isinstance(p.get("VolumeSize"),int) and isinstance(p.get("SizeRemaining"),int) and 0<=p["SizeRemaining"]<=p["VolumeSize"]:
                    nome+=f" • Ocupado {formatar('Size',p['VolumeSize']-p['SizeRemaining'])} / Livre {formatar('Size',p['SizeRemaining'])}"
                linhas.append(f"{nome} — {formatar('Size',tamanho)}")
            barra.setToolTip("\n".join(linhas))
            for linha_texto in linhas:
                if "Ocupado" in linha_texto:
                    info=label(linha_texto,"sub");info.setWordWrap(True);card.addWidget(info)
            linha=label(f"{len(d.get('Partitions',[]))} partição(ões) • detalhes na lista abaixo","sub");linha.setWordWrap(True);card.addWidget(linha)
        self.disco_filtro.blockSignals(False);self.filtrar_particoes()
    def fim(self):
        self.job.deleteLater();self.job=None;self.barra_consulta.hide();self.estado()
        if self.nome=="Otimizar discos":self.barra_operacao.hide()
        if self.modo in ("consulta","historico","updates","Firewall","Ameaças","trace") and self.nome in ("Segurança","Windows Update","Rotas de rede"):self.status_aba()
        if self.modo=="limites_particao" and hasattr(self,"limites_resultado"):
            r=self.limites_resultado;del self.limites_resultado
            self.revisar_tamanho(r)
    def revisar_tamanho(self,r):
        """Mostra limites em MiB e confirma apenas a partição anteriormente capturada."""
        from disco_operacoes import executar
        dado=self.alvo_particao
        if not isinstance(r,dict) or any(type(r.get(k)) is not int for k in ("SizeMin","SizeMax")):return
        minimo=(r["SizeMin"]+1048575)//1048576;maximo=min(2147483647,r["SizeMax"]//1048576)
        if maximo<minimo:return
        alvo=self.alvo_texto(dado)
        val,ok=QInputDialog.getInt(self,"Redimensionar partição",alvo+" — tamanho final em MiB",max(minimo,min(maximo,dado["Size"]//1048576)),minimo,maximo)
        if ok and confirmar(self,f"{alvo}\nNovo tamanho: {val} MiB. Faça backup antes de redimensionar.","Redimensionar"):
            self.executar(lambda:executar(dado,"redimensionar",val*1048576),"particao_alterada")
    def manutencao_ativa(self):
        """Não permite abrir controles de alteração concorrentes à manutenção."""
        if getattr(self.parent(),"busy",False) or getattr(getattr(self.parent(),"painel_otimizacoes",None),"escrita",False):
            self.status.setText("Aguarde o fim da manutenção para alterar configurações.")
            return True
        return False
    def avancado(self):
        if not self.job and not self.manutencao_ativa():
            try:launch(FALLBACK[self.nome])
            except Exception as err:resultado(self,self.nome,"Erro",str(err))
    def progresso_disco(self,i,n,letra):
        """Mostra etapas reais; não estima percentual interno do comando."""
        self.barra_operacao.setRange(0,n);self.barra_operacao.setValue(i)
        self.barra_operacao.setFormat(f"{i}/{n} concluídas")
        self.status.setText(f"Unidade {letra}: • etapa {i+1} de {n}")

    def otimizar(self,analisar):
        """Captura apenas os volumes selecionados e executa sequencialmente."""
        dados=self.unidades_selecionadas()
        if self.job or self.manutencao_ativa() or not dados:return
        alvos=[(str(d["DriveLetter"]).upper(),d["UniqueId"]) for d in dados]
        if not analisar and not confirmar(self,"Otimizar conforme o tipo de mídia: "+", ".join(l+":" for l,_ in alvos)+"?","Iniciar"):return
        def executar():
            falhas=0;resultados=[]
            for i,(letra,identidade) in enumerate(alvos):
                self.etapa_disco.emit(i,len(alvos),letra)
                try:resultados.append(f"{letra}:\n"+str(otimizar(letra,identidade,analisar)))
                except Exception as e:
                    falhas+=1;resultados.append(f"{letra}: Falha — {e}")
            return falhas,"\n\n".join(resultados)
        self.analisando_disco=analisar
        self.barra_operacao.setRange(0,len(alvos));self.barra_operacao.setValue(0);self.barra_operacao.show()
        self.executar(executar,"otimizacao")

    def defender(self,titulo,script):
        if not self.job and not self.manutencao_ativa() and confirmar(self,titulo+"?","Iniciar"):
            if script=="Start-MpScan -ScanType QuickScan":self.executar(verificar_defender,"defender_rapido")
            else:self.executar(lambda:ps(script,3600),"operacao")
    def trace(self):
        host=self.host.currentText().strip()
        if not self.job:
            self.executar(lambda:rastrear(host),"trace")
    def exportar(self):
        table=self.traces if self.nome=="Rotas de rede" and self.tabs.currentIndex()==1 else self.table
        if self.nome=="Windows Update" and self.tabs.currentIndex()==1:table=self.update_table
        if self.nome=="Segurança" and self.tabs.currentIndex()>0:
            table=self.seguranca_tables.get(self.tabs.tabText(self.tabs.currentIndex()),self.table)
        path,_=QFileDialog.getSaveFileName(self,"Exportar relatório","WinOptimus.csv","CSV (*.csv)")
        if path:
            try:
                # Evita fórmulas em planilhas ao exportar conteúdo de nomes e eventos.
                def safe(s):return "'"+s if s.startswith(("=","+","-","@","\t","\r")) else s
                with open(path,"w",encoding="utf-8-sig",newline="") as f:
                    w=csv.writer(f,delimiter=";");w.writerow([table.horizontalHeaderItem(j).text() for j in range(table.columnCount())])
                    for i in range(table.rowCount()):
                        if not table.isRowHidden(i):
                            w.writerow([safe(table.item(i,j).text()) if table.item(i,j) else "" for j in range(table.columnCount())])
            except OSError as exc:QMessageBox.warning(self,"Erro",str(exc))
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)

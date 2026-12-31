"""Consultas nativas em tabelas Qt, sem executar alterações ao abrir a janela."""
import csv
from PySide6.QtCore import Qt, QTimer, QElapsedTimer
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QHeaderView, QLineEdit, QLabel,
    QTabWidget, QWidget, QComboBox, QFileDialog, QMessageBox, QScrollArea, QButtonGroup,QGridLayout,QPlainTextEdit)
from componentes import button, label, box, painel, cartao_grade,barra_progresso,colunas_legiveis
from tema import estado_visual
from consulta_componentes import resumo_cards,resumo_linha,mostrar_resumo,render_seguranca,render_estatisticas
from desempenho import Tarefa
from sistema import ps, launch, verificar_defender
from visual import confirmar, resultado
from eventos_diagnostico import verificar_evento, corrigir_evento
from apresentacao_eventos import resumos_registros

from consultas_windows import CONSULTAS, FALLBACK, consultar, formatar, rastrear, atualizacoes_disponiveis,historico_atualizacoes

# Consultas longas usam lista compacta + detalhes sem popup ao selecionar.
LISTAS_DETALHES={
    "Dispositivos":(0,1,2),"Serviços":(0,2,3),"Agendador":(0,2),
    "Recursos opcionais":(0,1),"Eventos":(0,1,5),"Confiabilidade":(0,5),
    "Recursos":(0,1,3),"Conexões ativas":(0,2,4),
}
HISTORICOS=("Eventos","Confiabilidade")
ICONES_CONSULTA={"Segurança":"shield","Firewall":"shield","Ameaças":"shield",
    "Rotas de rede":"network","Estatísticas":"network","Conexões ativas":"network",
    "Eventos":"history","Confiabilidade":"activity","Recursos":"cpu","Serviços":"settings",
    "Agendador":"calendar","Dispositivos":"monitor","Recursos opcionais":"package",
    "Windows Update":"refresh"}

class TelaIntegrada(QDialog):
    """Painel pesquisável; operações administrativas ainda não validadas ficam no atalho avançado."""

    def __init__(self,parent,nome):
        super().__init__(parent)
        self.nome=nome;self.job=None;self.dados=[];self.first=True
        self.setWindowTitle(nome);self.resize(960 if nome in LISTAS_DETALHES else 920,550)
        self.estado_consultas={};self.resumos={};self.botoes_consulta=[]
        if nome=="Eventos":
            self.evento_verificado=None;self.evento_em_operacao=None;self.evento_selecionado=None
        self.relogio_operacao=QElapsedTimer();self.timer_operacao=QTimer(self)
        self.timer_operacao.setInterval(500);self.timer_operacao.timeout.connect(self.progresso_operacao)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(18,16,18,16);layout.setSpacing(10)
        icone="monitor" if nome in ("Informações do sistema","Versão do Windows") else ICONES_CONSULTA.get(nome,"repair")
        subtitulo={"Eventos":"Histórico do sistema; selecione um registro para avaliar o estado atual.", "Confiabilidade":"Histórico de falhas e operações registradas pelo Windows.", "Segurança":"Estado do Microsoft Defender e das proteções do Windows.", "Estatísticas":"Contadores acumulados por adaptador.", "Rotas de rede":"Tabela de roteamento local e rastreamento sob demanda.", "Recursos":"Processos e consumo registrados pelo Windows; consulta somente leitura.", "Windows Update":"Histórico e disponibilidade consultados pelo Windows Update."}.get(nome,"Consulta integrada do Windows.")
        painel(layout,nome,subtitulo,icone)
        self.tabs=QTabWidget();layout.addWidget(self.tabs,1)
        page=QWidget();body=QVBoxLayout(page);self.tabs.addTab(page,"Consulta")
        if nome in LISTAS_DETALHES:
            self.resumos["consulta"]=resumo_linha(body,("Registros","Visíveis"))
        self.busca=QLineEdit();self.busca.setClearButtonEnabled(True);self.busca.setPlaceholderText("Filtrar resultados…");body.addWidget(self.busca)
        self.table=self.tabela(CONSULTAS[nome][2]+(("Resumo",) if nome in HISTORICOS else ()));body.addWidget(self.table,1)
        self.busca.textChanged.connect(self.filtrar)
        if nome in LISTAS_DETALHES:
            body.removeWidget(self.table);area=QHBoxLayout();body.addLayout(area,1);area.addWidget(self.table,3)
            card=box(area,weight=2);card.setContentsMargins(12,10,12,10)
            card.addWidget(label("Detalhes do registro","section"))
            self.detalhe=QPlainTextEdit();self.detalhe.setReadOnly(True);self.detalhe.setPlaceholderText("Selecione uma linha para consultar todos os campos.")
            card.addWidget(self.detalhe,1)
            visiveis=LISTAS_DETALHES[nome]
            for j in range(self.table.columnCount()):self.table.setColumnHidden(j,j not in visiveis)
            colunas_legiveis(self.table,5 if nome in HISTORICOS else 0,{0:210,1:130})
            self.table.cellDoubleClicked.disconnect()
            if nome=="Conexões ativas":self.table.setHorizontalHeaderLabels(("Local","Porta local","Remoto","Porta remota","Estado","PID"))
            self.table.itemSelectionChanged.connect(self.detalhar_linha)
        if nome in ("Informações do sistema","Versão do Windows","Inicialização","Segurança","Estatísticas"):
            self.busca.setVisible(nome in ("Inicialização","Estatísticas"))
            self.table.hide()
            scroll=QScrollArea();scroll.setWidgetResizable(True)
            self.cards_widget=QWidget();self.cards_widget.setObjectName("scrollBody");self.cards_layout=QVBoxLayout(self.cards_widget)
            self.cards_layout.setContentsMargins(0,0,0,0);scroll.setWidget(self.cards_widget)
            body.insertWidget(1,scroll,1)
            self.escolha=QButtonGroup(self);self.escolha.setExclusive(True)
            self.escolha.idClicked.connect(lambda _:self.estado())
        if nome not in ("Windows Update","Rotas de rede","Segurança"):
            self.tabs.tabBar().hide()
        row=QHBoxLayout();body.addLayout(row)
        self.consulta=button("Atualizar lista",self.recarregar,style="blue")
        row.addWidget(self.consulta)
        row.addWidget(button("Exportar CSV",self.exportar))
        if nome not in ("Informações do sistema","Versão do Windows","Inicialização","Segurança","Estatísticas") and nome not in LISTAS_DETALHES:
            row.addWidget(button("Ver detalhes",lambda:self.detalhes_registro(self.table,self.table.currentRow())))
        row.addStretch()
        self.acoes=[]
        if nome=="Eventos":
            self.verificar_btn=button("Verificar",self.verificar_selecionado,style="blue")
            self.corrigir_btn=button("Corrigir",self.corrigir_selecionado)
            self.verificar_btn.setToolTip("Verifica o estado atual do registro selecionado, sem fazer alterações.")
            self.corrigir_btn.setToolTip("Corrige apenas a falha identificada, após confirmação.")
            row.insertWidget(2,self.verificar_btn);row.insertWidget(3,self.corrigir_btn)
        if nome in FALLBACK:
            row.addWidget(button("Abrir no Windows",self.avancado))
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
        if self.nome=="Windows Update":
            self.executar(historico_atualizacoes,"historico")
        else:
            if self.nome=="Eventos":self.evento_verificado=None
            self.executar(lambda:consultar(self.nome),"consulta")

    def render_cartoes(self):
        """Apresentações específicas para dados curtos e inicialização."""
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
        if self.nome=="Eventos":
            atual=self.evento_atual()
            if atual is not self.evento_selecionado:
                self.evento_selecionado=atual;self.evento_verificado=None
                if not self.job:self.status.setText("Selecione Verificar para avaliar o estado atual." if atual else self.estado_consultas.get("consulta","Selecione um registro."))
        if i<0 or self.table.isRowHidden(i) or not self.table.selectedItems():self.detalhe.clear();return
        if self.nome in HISTORICOS and self.table.item(i,5):
            resumo=self.table.item(i,5).text()
            campos=[f"{self.table.horizontalHeaderItem(j).text()}: {self.table.item(i,j).text()}" for j in range(5) if self.table.item(i,j)]
            self.detalhe.setPlainText(resumo+"\n\n"+"\n\n".join(campos))
        else:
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

    def evento_atual(self):
        """Retorna o registro visível selecionado, sem usar texto formatado ou índice obsoleto."""
        i=self.table.currentRow()
        if 0<=i<len(self.dados) and self.table.selectedItems() and not self.table.isRowHidden(i):
            return self.dados[i]
        return None

    def verificar_selecionado(self):
        """Consulta o estado atual do evento em worker, sem alterações."""
        evento=self.evento_atual()
        if self.job or evento is None or self.manutencao_ativa():return
        self.evento_verificado=None;self.evento_em_operacao=evento
        self.executar(lambda:verificar_evento(evento),"evento_verificar")

    def corrigir_selecionado(self):
        """Confirma somente o alvo verificado; o motor revalida antes de iniciar."""
        evento=self.evento_atual();verificado=self.evento_verificado
        if self.job or evento is None or not verificado or verificado[0] is not evento or self.manutencao_ativa():return
        alvo=verificado[1]
        if not confirmar(self,f"Iniciar somente o serviço {alvo}? O estado será revalidado.","Corrigir"):return
        self.evento_verificado=None;self.evento_em_operacao=evento
        self.executar(lambda:corrigir_evento(evento,alvo),"evento_corrigir")

    def progresso_operacao(self):
        """Apresenta tempo real e etapa atual, sem inventar percentual."""
        if not self.job:return
        segundos=self.relogio_operacao.elapsed()//1000
        etapa={"evento_verificar":"Verificando estado atual","evento_corrigir":"Revalidando / corrigindo serviço","updates":"Consultando atualizações","historico":"Consultando histórico","trace":"Rastreando rota","defender_rapido":"Verificando proteção","operacao":"Executando operação"}.get(self.modo,"Consultando "+self.nome)
        self.status.setText(f"{etapa} • {segundos//60:02d}:{segundos%60:02d}")

    def estado(self,*_):
        self.consulta.setEnabled(not self.job);self.fechar.setEnabled(not self.job)
        for b in self.botoes_consulta:b.setEnabled(not self.job)
        for b in self.acoes:b.setEnabled(not self.job and not getattr(self.parent(),"busy",False))
        if hasattr(self,"update_button"):self.update_button.setEnabled(not self.job)
        if hasattr(self,"tracebutton"):self.tracebutton.setEnabled(not self.job)
        if self.nome=="Eventos":
            atual=self.evento_atual();livre=not self.job and not getattr(self.parent(),"busy",False)
            self.verificar_btn.setEnabled(livre and atual is not None)
            self.corrigir_btn.setEnabled(livre and atual is not None and bool(self.evento_verificado) and self.evento_verificado[0] is atual)
            self.table.setEnabled(not self.job);self.busca.setEnabled(not self.job)
    def executar(self,fn,modo):
        if self.job:return
        self.modo=modo;self.job=Tarefa(fn,self);self.status.setText("Em andamento…");estado_visual(self.status,"info");self.barra_consulta.show();self.estado()
        self.relogio_operacao.start();self.timer_operacao.start();self.progresso_operacao()
        self.job.resultado.connect(self.concluido);self.job.finished.connect(self.fim);self.job.start()
    def preencher(self,table,rows):
        table.setUpdatesEnabled(False);table.blockSignals(True);table.clearSelection()
        table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,v in enumerate(row):
                item=QTableWidgetItem(str(v));item.setToolTip(str(v));table.setItem(i,j,item)
        if table is self.table and self.nome in LISTAS_DETALHES:
            colunas_legiveis(table,5 if self.nome in HISTORICOS else 0,{0:210,1:130})
        else:
            # Preserva uma coluna textual larga e evita cortar as demais em janelas compactas.
            colunas_legiveis(table,table.columnCount()-1 if table is getattr(self,"traces",None) else 0,{1:210,2:175,3:175})
        table.blockSignals(False);table.setUpdatesEnabled(True)
    def concluido(self,r):
        self.timer_operacao.stop()
        if self.nome=="Eventos" and self.modo.startswith("evento_"):
            if isinstance(r,Exception):
                self.evento_verificado=None;self.status.setText("Não concluído: "+str(r)[:320]);estado_visual(self.status,"aviso");return
            estado,explicacao,alvo=r
            self.evento_verificado=(self.evento_em_operacao,alvo) if self.modo=="evento_verificar" and alvo and self.evento_atual() is self.evento_em_operacao else None
            self.status.setText(f"{estado} — {explicacao}")
            estado_visual(self.status,"neutro" if estado in ("Em funcionamento","Corrigido") else "aviso")
            return
        if isinstance(r,Exception):
            modo=self.modo
            msg="Consulta indisponível: "+str(r)[:320] if modo in ("consulta","historico","updates","Firewall","Ameaças","trace") else "Não concluído: "+str(r)[:320]
            if modo=="consulta":
                self.dados=[];self.table.setRowCount(0)
                if hasattr(self,"cards_layout"):self.render_cartoes()
                for vals in self.resumos.values():mostrar_resumo(vals)
                self.detalhar_linha()
            elif modo in ("historico","updates","Firewall","Ameaças","trace"):
                tabela=self.table if modo=="historico" else self.update_table if modo=="updates" else self.traces if modo=="trace" else self.seguranca_tables[modo]
                tabela.setRowCount(0)
                if modo=="updates":self.update_summary.setText("Última consulta indisponível.")
            self.estado_consultas[modo]=msg;self.status.setText(msg);estado_visual(self.status,"aviso");self.estado();return
        if self.modo=="consulta":
            self.dados=r;self.estado_consultas["consulta"]=f"{len(r)} registro(s) encontrados."
            rows=[[formatar(k,d.get(k)) for k in CONSULTAS[self.nome][1]] for d in r]
            if self.nome in HISTORICOS:
                for row,resumo in zip(rows,resumos_registros(r)):row.append(resumo)
            self.preencher(self.table,rows);self.filtrar()
            if hasattr(self,"cards_layout") and self.nome not in ("Inicialização","Estatísticas"):self.render_cartoes()
            if self.nome=="Rotas de rede":mostrar_resumo(self.resumos["rotas"],(sum(formatar("AddressFamily",d.get("AddressFamily"))=="IPv4" for d in r),sum(formatar("AddressFamily",d.get("AddressFamily"))=="IPv6" for d in r)))
            self.status.setText(self.estado_consultas["consulta"])
            self.estado()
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
        elif self.modo=="trace":
            self.preencher(self.traces,r);self.status.setText(f"{len(r)} salto(s) identificados.")
        elif self.modo=="defender_rapido":
            estado,mensagem=r;self.status.setText(estado);resultado(self,self.nome,estado,mensagem)
        else:
            self.status.setText("Comando concluído pelo Windows. Consulte os detalhes.")
            resultado(self,self.nome,"Executado","O comando retornou sem erro.",str(r))
        if self.modo in ("consulta","historico","updates","Firewall","Ameaças","trace"):
            self.estado_consultas[self.modo]=self.status.text();estado_visual(self.status,"neutro")
    def fim(self):
        self.timer_operacao.stop()
        self.job.deleteLater();self.job=None;self.barra_consulta.hide();self.estado()
        if self.modo in ("consulta","historico","updates","Firewall","Ameaças","trace") and self.nome in ("Segurança","Windows Update","Rotas de rede"):self.status_aba()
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
                    colunas=range(len(CONSULTAS[self.nome][1])) if table is self.table and self.nome in HISTORICOS else range(table.columnCount())
                    w=csv.writer(f,delimiter=";");w.writerow([table.horizontalHeaderItem(j).text() for j in colunas])
                    for i in range(table.rowCount()):
                        if not table.isRowHidden(i):
                            w.writerow([safe(table.item(i,j).text()) if table.item(i,j) else "" for j in colunas])
            except OSError as exc:QMessageBox.warning(self,"Erro",str(exc))
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)

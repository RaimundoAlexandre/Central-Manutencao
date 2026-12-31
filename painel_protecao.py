"""Página independente de proteção: monitor leve e auditoria explícita com ações individuais."""
from PySide6.QtCore import Qt,QTimer,QElapsedTimer,QRect
from PySide6.QtGui import QColor,QPainter
from html import escape
from ilustracoes import ilustracao
from PySide6.QtWidgets import QStackedWidget,QBoxLayout
from componentes import area_interna
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QTableWidget,QTableWidgetItem,QAbstractItemView,QPlainTextEdit,QSizePolicy,QPushButton,QFrame,QStyledItemDelegate,QStyleOptionViewItem,QStyle
from componentes import painel,button,label,barra_progresso,colunas_legiveis,box,IconeLabel
from desempenho import Tarefa
from visual import confirmar
from sistema import DATA,launch
from idioma import tr
import protecao as motor
from tema import RISCOS_PROTECAO,tema_atual

NIVEIS=("Confirmado","Alto","Atenção","Revisão")

class RiscoDelegate(QStyledItemDelegate):
    """Pílula de nível com contraste nos dois temas e seleção nativa preservada."""
    def paint(self,painter,option,index):
        nivel=index.data()
        if nivel not in NIVEIS:return super().paint(painter,option,index)
        opt=QStyleOptionViewItem(option);self.initStyleOption(opt,index);opt.text=""
        opt.widget.style().drawControl(QStyle.CE_ItemViewItem,opt,painter,opt.widget)
        cor,fundo=RISCOS_PROTECAO[tema_atual()][nivel]
        rect=QRect(option.rect.left()+8,option.rect.center().y()-11,min(option.rect.width()-15,option.fontMetrics.horizontalAdvance(nivel)+28),23)
        painter.save();painter.setRenderHint(QPainter.Antialiasing);painter.setPen(Qt.NoPen);painter.setBrush(QColor(fundo));painter.drawRoundedRect(rect,6,6)
        painter.setBrush(QColor(cor));painter.drawEllipse(rect.left()+7,rect.center().y()-3,6,6)
        painter.setPen(QColor(cor));painter.drawText(rect.adjusted(17,0,-4,0),Qt.AlignVCenter|Qt.AlignLeft,nivel);painter.restore()

class PainelProtecao(QWidget):
    """Não cria serviço ou tarefa persistente. Monitora apenas durante execução do app."""
    def __init__(self,janela):
        super().__init__(janela)
        self.janela=janela;self.job=None;self.modo="";self.alvo=None
        self.estado_rows=[];self.outros=[];self.rows=[];self.eventos=[];self.erros_estado=[];self.erros_scan=[]
        self.pendencias=[];self.pendencias_omitidas=0;self.hashes_verificados=0;self.pendencia_alvo=None;self.exibindo_pendencias=False
        self.autorizadas=motor.autorizadas(DATA/"protecao_autorizadas.json")
        self.ignoradas=set();self.analisado=False;self.monitor_consultado=False;self.rede_consultada=False;self.rede_parcial=False;self.status_escopo={};self.filtro=None;self.cartoes={};self.numeros={}
        self.setProperty("visualProtecao",True);self.setProperty("visualModerno",True)
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        l=QVBoxLayout(self);l.setContentsMargins(0,0,0,0);l.setSpacing(7)
        # Visão geral e alertas compartilham o mesmo motor, estado e seleção.
        topo=QHBoxLayout();l.addLayout(topo)
        desc=label("Verifica configurações de segurança, alterações e possíveis riscos.","sub");desc.setWordWrap(True);topo.addWidget(desc,1)
        self.alternar_alertas=button("Ver alertas e evidências",self.alternar_vista,"shield");topo.addWidget(self.alternar_alertas)
        self.vistas=QStackedWidget();self.vistas.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Expanding);l.addWidget(self.vistas,1)
        geral=QWidget();g=QBoxLayout(QBoxLayout.LeftToRight,geral);g.setContentsMargins(0,0,0,0);g.setSpacing(8)
        self.composicao_geral=g;self.vistas.addWidget(area_interna(geral))
        escopo=box(g,weight=2);escopo.setContentsMargins(15,14,15,14);escopo.setSpacing(10);escopo.parentWidget().setProperty("heroRedesign",True)
        escopo.addStretch()
        self.arte_protecao=QStackedWidget();self.arte_protecao.setFixedSize(146,140)
        self.arte_protecao.addWidget(IconeLabel("shield-neutral",112,acento="azul"))
        self.arte_protecao.addWidget(ilustracao("escudo",146,140))
        self.arte_protecao.addWidget(IconeLabel("shield-alert",112,acento="ambar"))
        escopo.addWidget(self.arte_protecao,0,Qt.AlignHCenter)
        self.titulo_protecao=label("Aguardando análise","heading");self.titulo_protecao.setWordWrap(True);self.titulo_protecao.setAlignment(Qt.AlignCenter);escopo.addWidget(self.titulo_protecao)
        self.estado_protecao=label("Consulte o estado do Windows. A auditoria complementa o antivírus, não o substitui.","sub");self.estado_protecao.setWordWrap(True);self.estado_protecao.setAlignment(Qt.AlignCenter);escopo.addWidget(self.estado_protecao)
        self.monitor=label("Monitoramento: aguardando primeira consulta.","sub");self.monitor.setWordWrap(True);self.monitor.setAlignment(Qt.AlignCenter);escopo.addWidget(self.monitor)
        self.analisar=janela.action("Analisar proteção",style="blue");self.analisar.setText(tr("Analisar proteção"));escopo.addWidget(self.analisar)
        escopo.addStretch()
        direita=QVBoxLayout();direita.setSpacing(8);g.addLayout(direita,3)
        for titulo,descricao,icone in (
            ("Configurações de segurança","Microsoft Defender, exclusões e controle de conta.","shield"),
            ("Portas e conexões","Conexões de rede e regras do Firewall, sob demanda.","network"),
            ("Alterações do sistema","Eventos recentes do Defender e configurações verificadas.","settings"),
            ("Itens de inicialização","Persistência e hashes de arquivos candidatos, sob demanda.","power"),
        ):
            row=box(direita,True);row.parentWidget().setMinimumHeight(76);row.setContentsMargins(12,9,12,9);row.setSpacing(12);row.parentWidget().setProperty("linhaCompacta",True)
            row.addWidget(IconeLabel(icone,27,"actionIcon",42),0,Qt.AlignVCenter)
            col=QVBoxLayout();col.setSpacing(4);row.addLayout(col,1);col.addStretch()
            t=label(titulo,"section");t.setWordWrap(True);t.setMinimumWidth(0);col.addWidget(t)
            d=label(descricao,"sub");d.setWordWrap(True);d.setMinimumWidth(0);col.addWidget(d)
            indicador=label("Não consultado","sub");indicador.setWordWrap(True);col.addWidget(indicador)
            self.status_escopo[titulo]=indicador;col.addStretch()
            if titulo=="Configurações de segurança":
                self.defender=button("Defender",lambda:self.abrir("windowsdefender:"));row.addWidget(self.defender)
            elif titulo=="Portas e conexões":
                self.rede_btn=button("Consultar",self.consultar_rede);row.addWidget(self.rede_btn)
            elif titulo=="Alterações do sistema":
                self.eventos_btn=button("Eventos",self.mostrar_eventos);self.eventos_btn.setEnabled(False);row.addWidget(self.eventos_btn)
        direita.addStretch()
        g.setAlignment(escopo.parentWidget(),Qt.AlignTop)
        alertas=QWidget();l=QVBoxLayout(alertas);l.setContentsMargins(0,0,0,0);l.setSpacing(7)
        self.vistas.addWidget(alertas)
        cards=QHBoxLayout();cards.setSpacing(8);l.addLayout(cards)
        for nivel in NIVEIS:
            b=QPushButton();b.setObjectName("cartaoRisco");b.setProperty("nivel",nivel);b.setCheckable(True)
            b.setMinimumHeight(64);b.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
            b.setToolTip("Filtrar por "+nivel+"; clique novamente para mostrar todos.")
            lay=QVBoxLayout(b);lay.setContentsMargins(12,5,12,5);lay.setSpacing(0)
            numero=label("—","numeroRisco");nome=label(nivel,"nomeRisco")
            for widget in (numero,nome):
                widget.setAttribute(Qt.WA_TransparentForMouseEvents);lay.addWidget(widget)
            b.setAccessibleName(nivel+": aguardando consulta");b.clicked.connect(lambda checked,n=nivel:self.filtrar(n if checked else None))
            self.cartoes[nivel]=b;self.numeros[nivel]=numero;cards.addWidget(b,1)
        self.resumo=label("Análise de persistência e hashes sob demanda.","section");self.resumo.setWordWrap(True);l.addWidget(self.resumo)
        self.table=QTableWidget(0,3);self.table.setHorizontalHeaderLabels(["Risco","Problema","Alvo"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection);self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().hide();self.table.setShowGrid(False);self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False);self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setItemDelegateForColumn(0,RiscoDelegate(self.table))
        self.table.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Expanding);self.table.setMinimumHeight(95)
        colunas_legiveis(self.table,2,{0:150,1:350})
        # A tabela está vazia neste ponto: sizeHintForColumn mede apenas o cabeçalho.
        # Reserve espaço para os títulos reais, com alvo flexível e ajuste manual.
        fm=self.table.fontMetrics()
        self.table.setColumnWidth(0,max(120,fm.horizontalAdvance("Confirmado")+28))
        self.table.setColumnWidth(1,max(285,fm.horizontalAdvance("Exclusão ampla do Defender")+36))
        self.table.horizontalHeader().setMinimumSectionSize(75)
        self.table.itemSelectionChanged.connect(self.selecao);l.addWidget(self.table,1)
        detalhe_card=QFrame();detalhe_card.setObjectName("detalheProtecao");self.detalhe_card=detalhe_card
        detalhes=QVBoxLayout(detalhe_card);detalhes.setContentsMargins(12,6,12,8);detalhes.setSpacing(4);l.addWidget(detalhe_card)
        self.detalhe_titulo=label("Evidência selecionada","section");detalhes.addWidget(self.detalhe_titulo)
        self.detalhe=QPlainTextEdit();self.detalhe.setReadOnly(True);self.detalhe.setMinimumHeight(55);self.detalhe.setMaximumHeight(100)
        self.detalhe.setPlaceholderText("Selecione um item para consultar a evidência.");detalhes.addWidget(self.detalhe)
        acoes=QHBoxLayout();detalhes.addLayout(acoes)
        self.verificar=button("Verificar",self.verificar_agora,style="blue");acoes.addStretch();acoes.addWidget(self.verificar)
        self.corrigir=button("Corrigir",self.corrigir_agora,style="danger");acoes.addWidget(self.corrigir)
        self.ignorar=button("Ignorar",self.ignorar_agora);acoes.addWidget(self.ignorar)
        # Detalhes sob demanda, fora da lista de riscos: pendência não é ameaça.
        self.pendencias_painel=QFrame();self.pendencias_painel.setObjectName("detalheProtecao")
        pend=QVBoxLayout(self.pendencias_painel);pend.setContentsMargins(10,8,10,8);pend.setSpacing(6)
        topo=QHBoxLayout();topo.addWidget(label("Cobertura da análise","section"));topo.addStretch()
        topo.addWidget(button("Voltar aos alertas",lambda:self.mostrar_pendencias(False)));pend.addLayout(topo)
        self.pendencias_info=label("","sub");self.pendencias_info.setWordWrap(True);pend.addWidget(self.pendencias_info)
        self.pendencias_table=QTableWidget(0,3);self.pendencias_table.setHorizontalHeaderLabels(["Arquivo","Motivo","Tamanho"])
        self.pendencias_table.setShowGrid(False);self.pendencias_table.verticalHeader().setDefaultSectionSize(38)
        self.pendencias_table.setSelectionBehavior(QAbstractItemView.SelectRows);self.pendencias_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.pendencias_table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.pendencias_table.setAlternatingRowColors(True)
        self.pendencias_table.verticalHeader().hide();self.pendencias_table.setWordWrap(False)
        self.pendencias_table.setMinimumHeight(95);self.pendencias_table.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Expanding)
        colunas_legiveis(self.pendencias_table,0,{1:400,2:120})
        self.pendencias_table.setColumnWidth(1,250);self.pendencias_table.setColumnWidth(2,92)
        self.pendencias_table.setTextElideMode(Qt.ElideMiddle)
        pend.addWidget(self.pendencias_table,1)
        self.pendencias_detalhe=QPlainTextEdit();self.pendencias_detalhe.setReadOnly(True);self.pendencias_detalhe.setMinimumHeight(85);self.pendencias_detalhe.setMaximumHeight(140)
        self.pendencias_detalhe.setPlaceholderText("Selecione um arquivo para ver o caminho e o motivo.");pend.addWidget(self.pendencias_detalhe)
        self.resultado_pendencia=label("","resultadoPendencia");self.resultado_pendencia.setWordWrap(True);pend.addWidget(self.resultado_pendencia)
        pa=QHBoxLayout();pa.addStretch();self.pendencias_verificar=button("Verificar selecionado",self.verificar_pendencia_agora,style="blue")
        self.pendencias_verificar.setEnabled(False);pa.addWidget(self.pendencias_verificar);pend.addLayout(pa)
        self.pendencias_table.itemSelectionChanged.connect(self.selecao_pendencia)
        l.addWidget(self.pendencias_painel,1);self.pendencias_painel.hide()
        rodape=QHBoxLayout();self.layout().addLayout(rodape)
        self.status=label("Nenhuma alteração automática será aplicada.","sub");self.status.setWordWrap(True);rodape.addWidget(self.status,1)
        self.pendencias_btn=button("Ver pendências",lambda:self.mostrar_pendencias(not self.exibindo_pendencias));self.pendencias_btn.hide();rodape.addWidget(self.pendencias_btn)
        self.progresso=barra_progresso(12,True,False);self.progresso.hide();self.layout().addWidget(self.progresso)
        self.timer=QTimer(self);self.timer.setInterval(60000);self.timer.timeout.connect(self.monitorar)
        self.crono=QElapsedTimer();self.tempo=QTimer(self);self.tempo.setInterval(1000);self.tempo.timeout.connect(self.atualizar_tempo)
        self.msg_atual="";self.rede_resultado=None
        self.selecao()
    def reflow(self,largura):
        """Empilha o resumo em janelas estreitas ou fontes ampliadas."""
        minimo=sum(self.composicao_geral.itemAt(i).minimumSize().width() for i in range(self.composicao_geral.count()) if self.composicao_geral.itemAt(i)) + self.composicao_geral.spacing()
        amplo=largura>=800 and minimo+16<=largura
        self.composicao_geral.setDirection(QBoxLayout.LeftToRight if amplo else QBoxLayout.TopToBottom)

    def alternar_vista(self):
        """Alterna entre o escopo ilustrado e a tabela de evidências sem nova consulta."""
        alertas=self.vistas.currentIndex()==0
        self.vistas.setCurrentIndex(1 if alertas else 0)
        self.alternar_alertas.setText("Voltar à visão geral" if alertas else "Ver alertas e evidências")

    def iniciar_monitor(self):
        """Primeira consulta adiada e repetição sem sobreposição; somente janela real."""
        self.timer.start();QTimer.singleShot(3000,self.monitorar)
    def parar_monitor(self):
        """Impede nova consulta durante o encerramento."""
        self.timer.stop()
    def _ocupado(self):
        apps=getattr(self.janela,"painel_programas",None)
        ot=getattr(self.janela,"painel_otimizacoes",None)
        return bool(self.job or self.janela.busy or (apps and (apps.job or getattr(apps.nativos_ui,"job",None))) or (ot and ot.escrita))
    def monitorar(self):
        """Consulta apenas status e exclusões; não usa hash, disco ou inventário periódico."""
        if not self.timer.isActive() or self._ocupado():return
        self.iniciar("monitor",motor.estado,"")
    def analisar_agora(self):
        """Análise de persistência e arquivos candidatos apenas sob solicitação."""
        if self._ocupado():return
        self.iniciar("analisar",motor.auditar,"Consultando proteções, persistência e indicadores locais…")
    def iniciar(self,modo,fn,msg):
        """Trabalho em segundo plano, com progresso indeterminado quando não mensurável."""
        if self.job:return
        self.modo=modo
        if msg:
            self.msg_atual=msg;self.crono.start();self.tempo.start()
            self.atualizar_tempo();self.progresso.show()
        else:self.monitor.setText("Monitoramento: consultando status e exclusões…")
        self.job=Tarefa(fn,self);self.job.resultado.connect(self.receber);self.job.finished.connect(self.fim)
        self.analisar.setEnabled(False);self.rede_btn.setEnabled(False);self.selecao();self.selecao_pendencia();self.job.start()
    def atualizar_tempo(self):
        """Informa tempo decorrido real sem uma porcentagem inventada."""
        if self.crono.isValid():self.status.setText(self.msg_atual+f" • {self.crono.elapsed()//1000} s")
    def selecionado(self):
        i=self.table.currentRow()
        return self.rows[i] if 0<=i<len(self.rows) and self.table.selectedItems() else None
    def selecao(self):
        """Nenhuma ação de correção fica habilitada sem evidência selecionada."""
        a=self.selecionado();livre=self.job is None
        self.verificar.setEnabled(livre and a is not None)
        self.corrigir.setEnabled(livre and a is not None and bool(a.acao))
        self.ignorar.setEnabled(livre and a is not None and a.tipo not in ("arquivo","ameaca") and a.risco!="Confirmado")
        self.corrigir.setText(tr("Abrir configuração" if a and a.acao in ("defender","uac","firewall") else "Corrigir"))
        self.ignorar.setText(tr("Reativar alerta" if a and self._ignorado(a) else "Autorizar exclusão" if a and a.tipo=="exclusao" else "Ignorar"))
        self.detalhe_titulo.setText(a.risco+" · "+a.titulo if a else "Evidência selecionada")
        self.detalhe.setPlainText((a.detalhe
            +("\nIndício isolado: não confirma malware nem segurança." if a.risco=="Revisão" else "")
            +("\nExclusão autorizada; a redução de proteção permanece." if self._ignorado(a) and a.tipo=="exclusao"
              else "\nIndício ignorado nesta sessão; não comprova segurança." if self._ignorado(a) else "")) if a else "")
    def _ignorado(self,a):
        return a.chave in (self.autorizadas if a.tipo=="exclusao" else self.ignoradas)
    def filtrar(self,nivel):
        if self.exibindo_pendencias:self.mostrar_pendencias(False)
        self.filtro=nivel
        self.render()
    def render(self):
        """Mantém a seleção e exibe autorizações sem transformar risco em segurança."""
        a=self.selecionado();chave=a.chave if a else None
        ordem={"Confirmado":0,"Alto":1,"Atenção":2,"Revisão":3}
        todas=sorted(self.estado_rows+self.outros,key=lambda x:(self._ignorado(x),ordem.get(x.risco,9),x.titulo,x.alvo))
        for nivel,b in self.cartoes.items():
            total=sum(x.risco==nivel and not self._ignorado(x) for x in todas)
            self.numeros[nivel].setText(str(total));b.setAccessibleName(f"{nivel}: {total}");b.setChecked(nivel==self.filtro)
        self.rows=[x for x in todas if self.filtro is None or (x.risco==self.filtro and not self._ignorado(x))]
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.rows));ind=-1
        for i,x in enumerate(self.rows):
            alvo=x.dados.get("valor",x.alvo) if x.tipo=="exclusao" else x.alvo
            titulo=x.titulo+(" (autorizado)" if x.tipo=="exclusao" and self._ignorado(x) else " (ignorado)" if self._ignorado(x) else "")
            for j,v in enumerate((x.risco,titulo,alvo)):
                item=QTableWidgetItem(v);item.setToolTip("<p>"+escape(v)+"</p>")
                if j==1:
                    f=item.font();f.setBold(True);item.setFont(f)
                self.table.setItem(i,j,item)
            if x.chave==chave:ind=i
        self.table.clearSelection()
        if ind>=0:self.table.selectRow(ind)
        self.table.blockSignals(False)
        n=sum(not self._ignorado(x) and x.risco!="Revisão" for x in todas)
        revisoes=sum(not self._ignorado(x) and x.risco=="Revisão" for x in todas)
        permitidos=sum(self._ignorado(x) for x in todas)
        if self.analisado:
            parcial=bool(self.erros_estado or self.erros_scan or self.pendencias or self.pendencias_omitidas)
            self.titulo_protecao.setText("Alertas identificados" if n else "Análise parcial" if parcial else "Análise concluída")
        else:
            self.titulo_protecao.setText("Alertas identificados" if n else "Auditoria pendente")
        self.arte_protecao.setCurrentIndex(2 if n or revisoes else 1 if self.analisado and not (self.erros_estado or self.erros_scan or self.pendencias or self.pendencias_omitidas) else 0)
        self.estado_protecao.setText(f"{n} alerta(s) • {revisoes} para revisão. A auditoria não certifica ausência de malware.")
        self.resumo.setText(f"{n} alerta(s) • {revisoes} para revisão • {permitidos} autorizado(s)/ignorado(s)" + (" • análise de persistência realizada" if self.analisado else " • análise de persistência pendente") + (" • filtro: "+self.filtro if self.filtro else ""))
        for b in self.janela.nav:
            if b.property("pagina")=="protecao":
                b.setText("  "+tr("Proteção")+(f" ({n})" if n else ""));break
        self.selecao();self.atualizar_escopo()
    def atualizar_escopo(self):
        """Indica cobertura real, nunca um certificado de segurança."""
        estados=self.status_escopo
        ativos=[a for a in self.estado_rows+self.outros if not self._ignorado(a)]
        seg=sum(a.tipo in ("exclusao","estado","ameaca") for a in ativos)
        rede=sum(a.tipo in ("firewall","regra") for a in ativos)
        estados["Configurações de segurança"].setText(f"{seg} alerta(s)/revisão(ões)" if seg else "Consulta parcial" if self.erros_estado or self.erros_scan else "Consulta realizada" if self.monitor_consultado or self.analisado else "Não consultado")
        estados["Portas e conexões"].setText(f"{rede} alerta(s)/revisão(ões)" if rede else "Consulta parcial" if self.rede_parcial else "Consulta realizada" if self.rede_consultada else "Sob demanda")
        estados["Alterações do sistema"].setText(f"{len(self.eventos)} evento(s) relevante(s)" if self.eventos else "Consulta parcial" if self.analisado and self.erros_scan else "Consultado" if self.analisado else "Não consultado")
        estados["Itens de inicialização"].setText(f"{len(self.pendencias)+self.pendencias_omitidas} pendente(s)" if self.pendencias or self.pendencias_omitidas else "Consulta parcial" if self.erros_scan else "Consultado" if self.analisado else "Sob demanda")
    def mostrar_pendencias(self,mostrar=True):
        if mostrar and self.vistas.currentIndex()==0:self.alternar_vista()
        self.exibindo_pendencias=bool(mostrar)
        self.table.setVisible(not mostrar);self.detalhe_card.setVisible(not mostrar)
        self.pendencias_painel.setVisible(mostrar)
        self.atualizar_pendencias()
    def atualizar_pendencias(self):
        total=len(self.pendencias)+self.pendencias_omitidas
        self.pendencias_btn.setText(f"Pendências ({total})" if total else "Cobertura da análise")
        self.pendencias_btn.setVisible(bool(total or self.erros_scan or self.exibindo_pendencias))
        texto=f"{self.hashes_verificados} arquivo(s) com hash verificado • {total} pendente(s). Verificação individual: até 256 MiB."
        if self.pendencias_omitidas:texto+=f" {self.pendencias_omitidas} não listados por limite de exibição."
        if self.erros_scan:texto+="\nOutras consultas parciais: "+ "; ".join(self.erros_scan)[:320]
        self.pendencias_info.setText(texto);self.pendencias_info.setToolTip("<p>"+escape("; ".join(self.erros_scan))+"</p>")
        if not self.exibindo_pendencias:return
        # Use o caminho da linha anterior, não o índice (a lista pode diminuir).
        i=self.pendencias_table.currentRow()
        item=self.pendencias_table.item(i,0)
        anterior=item.text() if item is not None and self.pendencias_table.selectedItems() else None
        self.pendencias_table.blockSignals(True)
        self.pendencias_table.setRowCount(len(self.pendencias))
        for i,p in enumerate(self.pendencias):
            tamanho="—" if p.tamanho is None else f"{p.tamanho/1024/1024:.2f} MiB"
            for j,v in enumerate((p.caminho,p.motivo,tamanho)):
                item=QTableWidgetItem(v);item.setToolTip("<p>"+escape(v)+"</p>");self.pendencias_table.setItem(i,j,item)
        self.pendencias_table.clearSelection()
        for i,p in enumerate(self.pendencias):
            if p.caminho==anterior:self.pendencias_table.selectRow(i);break
        self.pendencias_table.blockSignals(False);self.selecao_pendencia()
    def selecionado_pendente(self):
        i=self.pendencias_table.currentRow()
        return self.pendencias[i] if 0<=i<len(self.pendencias) and self.pendencias_table.selectedItems() else None
    def selecao_pendencia(self):
        p=self.selecionado_pendente()
        self.pendencias_verificar.setEnabled(self.job is None and p is not None)
        self.pendencias_detalhe.setPlainText(p.caminho+"\n"+p.motivo+"\nPendência de leitura não é ameaça confirmada." if p else "")
    def verificar_pendencia_agora(self):
        p=self.selecionado_pendente()
        if p is None:return
        if self._ocupado():
            self.resultado_pendencia.setText("Aguarde a operação em andamento e tente novamente.");return
        self.resultado_pendencia.setText("Verificando o arquivo selecionado…")
        self.pendencia_alvo=p
        self.iniciar("pendencia",lambda:motor.verificar_pendencia(p),"Verificando somente o arquivo selecionado…")
    def status_cobertura(self):
        total=len(self.pendencias)+self.pendencias_omitidas
        texto=f"{self.hashes_verificados} arquivo(s) verificado(s)"
        if total or self.erros_scan:
            texto+=f" • Análise parcial: {total} pendente(s)"
            if self.erros_scan:texto+=" • outras consultas incompletas"
        else:texto+=" • Análise limitada aos candidatos; não certifica ausência de malware"
        self.status.setText(texto+".")
    def receber(self,r):
        """Falha ou consulta parcial nunca vira zero ameaças ou estado saudável."""
        self.tempo.stop()
        if isinstance(r,Exception):
            if self.modo=="monitor":
                self.monitor_consultado=False;self.erros_estado=[str(r)[:220]];self.monitor.setText("Monitoramento indisponível; dados anteriores podem estar desatualizados: "+str(r)[:220]);self.atualizar_escopo()
            else:
                self.status.setText("Não concluído: "+str(r)[:300])
                if self.modo=="pendencia":self.resultado_pendencia.setText(self.status.text())
                if self.modo=="rede":self.rede_parcial=True;self.atualizar_escopo()
            return
        if self.modo=="monitor":
            self.monitor_consultado=True;self.erros_estado=r.get("erros",[])
            atuais=motor.achados_estado(r)
            # Em caso de falha parcial mantenha indicadores anteriores daquela fonte.
            if r.get("pref") is None:atuais += [x for x in self.estado_rows if x.tipo=="exclusao"]
            if r.get("status") is None:atuais += [x for x in self.estado_rows if x.tipo=="estado" and x.acao=="defender" and not x.alvo.startswith("Disable")]
            if r.get("uac") is None:atuais += [x for x in self.estado_rows if x.acao=="uac"]
            if r.get("notificacoes") is None:atuais += [x for x in self.estado_rows if x.alvo.startswith("Disable") and x.tipo=="estado"]
            self.estado_rows=atuais;self.render()
            self.monitor.setText("Monitoramento parcial: "+"; ".join(self.erros_estado)[:240] if self.erros_estado else "Monitoramento ativo • consulta a cada 60 s com o WinOptimus aberto.")
        elif self.modo=="analisar":
            itens,erros,n,eventos=r;self.erros_scan=list(getattr(r,"erros_fontes",erros));self.eventos=eventos;self.analisado=True
            self.pendencias=list(getattr(r,"pendencias",()));self.pendencias_omitidas=getattr(r,"omitidas",0)
            self.hashes_verificados=getattr(r,"verificados",n);self.resultado_pendencia.clear()
            # Consulta parcial não apaga alertas anteriores sem revalidação específica.
            novos={x.chave:x for x in itens}
            if erros:
                descartadas=getattr(r,"revisoes_descartadas",())
                for x in self.estado_rows+self.outros:
                    if x.risco=="Revisão" and x.chave in descartadas:continue
                    novos.setdefault(x.chave,x)
            self.estado_rows=[x for x in novos.values() if x.tipo in ("estado","exclusao")]
            self.outros=[x for x in novos.values() if x.tipo not in ("estado","exclusao")]
            self.eventos_btn.setEnabled(bool(eventos));self.render()
            self.atualizar_pendencias();self.status_cobertura()
        elif self.modo=="pendencia":
            p=self.pendencia_alvo
            if p is None or not isinstance(r,motor.ResultadoPendente) or r.caminho!=p.caminho:
                self.status.setText("Não foi possível confirmar a verificação individual.");self.resultado_pendencia.setText(self.status.text());return
            i=next((i for i,x in enumerate(self.pendencias) if x==p),-1)
            if i<0:
                self.resultado_pendencia.setText("A lista mudou. Selecione a pendência novamente.");return
            if r.pendencia is not None:self.pendencias[i]=r.pendencia
            else:
                self.pendencias.pop(i);self.hashes_verificados+=1
                if r.achado is not None:
                    self.outros=[x for x in self.outros if x.chave!=r.achado.chave]+[r.achado];self.render()
            self.atualizar_pendencias();self.status_cobertura();self.atualizar_escopo()
            aviso=(r.pendencia.motivo if r.pendencia else "Hash malicioso conhecido: consulte os alertas." if r.achado else "Hash sem correspondência nos indicadores locais; não certifica segurança.")
            self.status.setText(aviso+" • "+self.status.text())
            self.resultado_pendencia.setText(("Não verificado: " if r.pendencia else "Verificação concluída: ")+aviso)
        elif self.modo=="rede":
            self.rede_consultada=True;self.rede_parcial=bool(r.get("erros"))
            self.outros=[x for x in self.outros if x.tipo not in ("firewall","regra")]+motor.achados_rede(r)
            self.render()
            self.status.setText("Consulta de rede concluída." if not r.get("erros") else "Consulta de rede parcial: "+"; ".join(r["erros"])[:200])
            self.rede_resultado=r
        elif self.modo=="corrigir":
            if self.alvo:
                self.estado_rows=[x for x in self.estado_rows if x.chave!=self.alvo.chave]
                self.outros=[x for x in self.outros if x.chave!=self.alvo.chave]
                self.render()
            self.status.setText(str(r))
        else:self.status.setText(str(r))
    def fim(self):
        self.tempo.stop();self.job.deleteLater();self.job=None;self.alvo=None;self.pendencia_alvo=None;self.progresso.hide()
        self.analisar.setEnabled(True);self.rede_btn.setEnabled(True);self.selecao();self.selecao_pendencia()
        resultado=self.rede_resultado;self.rede_resultado=None
        if resultado is not None and self.timer.isActive():
            from relatorios_visuais import tela_portas
            dlg=tela_portas(self.janela,resultado);dlg.exec();dlg.deleteLater()
    def consultar_rede(self):
        if not self._ocupado():self.iniciar("rede",motor.rede,"Consultando Firewall, portas e conexões…")
    def verificar_agora(self):
        a=self.selecionado()
        if a and not self._ocupado():self.iniciar("verificar",lambda:motor.verificar(a),"Revalidando o problema selecionado…")
    def corrigir_agora(self):
        """Confirma o efeito exato; não aplica correção baseada somente em nome."""
        a=self.selecionado()
        if not a or self._ocupado() or not a.acao:return
        if a.acao in ("defender","uac","firewall"):
            self.abrir({"defender":"windowsdefender:","uac":"UserAccountControlSettings.exe","firewall":"wf.msc"}[a.acao]);return
        efeito={"exclusao":"Remover somente a exclusão selecionada.","tarefa":"Desabilitar a tarefa selecionada (reversível pelo Agendador). Não encerrará processos já iniciados.",
                "arquivo":"Excluir definitivamente somente o arquivo cujo hash malicioso foi confirmado. A ação não é reversível.",
                "regra":"Desabilitar somente a regra de entrada local selecionada. Pode interromper acessos ou serviços; é reversível no Firewall."}.get(a.acao)
        if not efeito:return
        if not confirmar(self,efeito+"\n\n"+a.detalhe,"Corrigir"):return
        self.alvo=a;self.iniciar("corrigir",lambda:motor.corrigir(a),"Revalidando e corrigindo o alvo selecionado…")
    def ignorar_agora(self):
        a=self.selecionado()
        if not a or self.job or a.tipo in ("arquivo","ameaca") or a.risco=="Confirmado":return
        if self._ignorado(a):
            if a.tipo=="exclusao":
                nova=self.autorizadas-{a.chave}
                try:motor.salvar_autorizadas(DATA/"protecao_autorizadas.json",nova)
                except OSError as ex:self.status.setText(str(ex));return
                self.autorizadas=nova
            else:self.ignoradas.discard(a.chave)
        elif a.tipo=="exclusao":
            if not confirmar(self,"Autorizar esta exclusão? O risco continuará visível, mas o alerta deixará de contar como não autorizado.\n\n"+a.detalhe,"Autorizar"):return
            nova=self.autorizadas|{a.chave}
            try:motor.salvar_autorizadas(DATA/"protecao_autorizadas.json",nova)
            except OSError as ex:self.status.setText(str(ex));return
            self.autorizadas=nova
        else:self.ignoradas.add(a.chave)
        self.render()
    def mostrar_eventos(self):
        """Exibe histórico limitado e somente leitura, sem atribuir autoria ao evento."""
        if self.eventos:
            from relatorios_visuais import tela_alteracoes
            dlg=tela_alteracoes(self.janela,self.eventos);dlg.exec();dlg.deleteLater()
    def abrir(self,cmd):
        try:launch(cmd)
        except Exception as ex:self.status.setText(str(ex))

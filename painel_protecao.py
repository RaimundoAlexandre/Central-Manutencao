"""Página independente de proteção: monitor leve e auditoria explícita com ações individuais."""
from PySide6.QtCore import Qt,QTimer,QElapsedTimer
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QTableWidget,QTableWidgetItem,QAbstractItemView,QPlainTextEdit,QSizePolicy
from componentes import painel,button,label,barra_progresso,colunas_legiveis
from desempenho import Tarefa
from visual import confirmar
from sistema import DATA,launch
from idioma import tr
import protecao as motor

class PainelProtecao(QWidget):
    """Não cria serviço ou tarefa persistente. Monitora apenas durante execução do app."""
    def __init__(self,janela):
        super().__init__(janela)
        self.janela=janela;self.job=None;self.modo="";self.alvo=None
        self.estado_rows=[];self.outros=[];self.rows=[];self.eventos=[];self.erros_estado=[];self.erros_scan=[]
        self.autorizadas=motor.autorizadas(DATA/"protecao_autorizadas.json")
        self.ignoradas=set();self.analisado=False
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        l=QVBoxLayout(self);l.setContentsMargins(0,0,0,0);l.setSpacing(7)
        painel(l,"Proteção","Detectar, investigar e corrigir riscos específicos do Windows.","shield")
        superior=QHBoxLayout();l.addLayout(superior)
        # Usa o mesmo despachante do catálogo/favoritos e a identidade da ação.
        self.analisar=janela.action("Analisar proteção",style="blue")
        self.analisar.setText(tr("Analisar"));superior.addWidget(self.analisar)
        self.eventos_btn=button("Alterações",self.mostrar_eventos);self.eventos_btn.setEnabled(False);superior.addWidget(self.eventos_btn)
        self.rede_btn=button("Portas e conexões",self.consultar_rede);superior.addWidget(self.rede_btn)
        superior.addStretch()
        self.defender=button("Defender",lambda:self.abrir("windowsdefender:"));superior.addWidget(self.defender)
        self.monitor=label("Monitoramento: aguardando primeira consulta.","sub");self.monitor.setWordWrap(True);l.addWidget(self.monitor)
        self.resumo=label("Análise de persistência e hashes sob demanda.","section");self.resumo.setWordWrap(True);l.addWidget(self.resumo)
        self.table=QTableWidget(0,3);self.table.setHorizontalHeaderLabels(["Risco","Problema","Alvo"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection);self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().hide();self.table.setShowGrid(False);self.table.setAlternatingRowColors(True)
        self.table.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Expanding);self.table.setMinimumHeight(95)
        colunas_legiveis(self.table,2,{0:150,1:350})
        # A tabela está vazia neste ponto: sizeHintForColumn mede apenas o cabeçalho.
        # Reserve espaço para os títulos reais, com alvo flexível e ajuste manual.
        fm=self.table.fontMetrics()
        self.table.setColumnWidth(0,max(120,fm.horizontalAdvance("Confirmado")+28))
        self.table.setColumnWidth(1,max(285,fm.horizontalAdvance("Exclusão ampla do Defender")+36))
        self.table.horizontalHeader().setMinimumSectionSize(75)
        self.table.itemSelectionChanged.connect(self.selecao);l.addWidget(self.table,1)
        self.detalhe=QPlainTextEdit();self.detalhe.setReadOnly(True);self.detalhe.setMinimumHeight(55);self.detalhe.setMaximumHeight(130)
        self.detalhe.setPlaceholderText("Selecione um item para consultar a evidência.");l.addWidget(self.detalhe)
        acoes=QHBoxLayout();l.addLayout(acoes)
        self.verificar=button("Verificar",self.verificar_agora);acoes.addWidget(self.verificar)
        self.corrigir=button("Corrigir",self.corrigir_agora,style="blue");acoes.addWidget(self.corrigir)
        self.ignorar=button("Ignorar",self.ignorar_agora);acoes.addWidget(self.ignorar);acoes.addStretch()
        self.status=label("Nenhuma alteração automática será aplicada.","sub");self.status.setWordWrap(True);l.addWidget(self.status)
        self.progresso=barra_progresso(12,True,False);self.progresso.hide();l.addWidget(self.progresso)
        self.timer=QTimer(self);self.timer.setInterval(60000);self.timer.timeout.connect(self.monitorar)
        self.crono=QElapsedTimer();self.tempo=QTimer(self);self.tempo.setInterval(1000);self.tempo.timeout.connect(self.atualizar_tempo)
        self.msg_atual="";self.rede_resultado=None
        self.selecao()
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
        self.analisar.setEnabled(False);self.rede_btn.setEnabled(False);self.selecao();self.job.start()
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
        self.detalhe.setPlainText((a.detalhe
            +("\nIndício isolado: não confirma malware nem segurança." if a.risco=="Revisão" else "")
            +("\nExclusão autorizada; a redução de proteção permanece." if self._ignorado(a) and a.tipo=="exclusao"
              else "\nIndício ignorado nesta sessão; não comprova segurança." if self._ignorado(a) else "")) if a else "")
    def _ignorado(self,a):
        return a.chave in (self.autorizadas if a.tipo=="exclusao" else self.ignoradas)
    def render(self):
        """Mantém a seleção e exibe autorizações sem transformar risco em segurança."""
        a=self.selecionado();chave=a.chave if a else None
        ordem={"Confirmado":0,"Alto":1,"Atenção":2,"Revisão":3}
        self.rows=sorted(self.estado_rows+self.outros,key=lambda x:(self._ignorado(x),ordem.get(x.risco,9),x.titulo,x.alvo))
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.rows));ind=-1
        for i,x in enumerate(self.rows):
            alvo=x.dados.get("valor",x.alvo) if x.tipo=="exclusao" else x.alvo
            titulo=x.titulo+(" (autorizado)" if x.tipo=="exclusao" and self._ignorado(x) else " (ignorado)" if self._ignorado(x) else "")
            for j,v in enumerate((x.risco,titulo,alvo)):
                item=QTableWidgetItem(v);item.setToolTip(v);self.table.setItem(i,j,item)
            if x.chave==chave:ind=i
        self.table.clearSelection()
        if ind>=0:self.table.selectRow(ind)
        self.table.blockSignals(False)
        n=sum(not self._ignorado(x) and x.risco!="Revisão" for x in self.rows)
        revisoes=sum(not self._ignorado(x) and x.risco=="Revisão" for x in self.rows)
        permitidos=sum(self._ignorado(x) for x in self.rows)
        self.resumo.setText(f"{n} alerta(s) • {revisoes} para revisão • {permitidos} autorizado(s)/ignorado(s)" + (" • análise de persistência realizada" if self.analisado else " • análise de persistência pendente"))
        for b in self.janela.nav:
            if b.property("pagina")=="protecao":
                b.setText("  "+tr("Proteção")+(f" ({n})" if n else ""));break
        self.selecao()
    def receber(self,r):
        """Falha ou consulta parcial nunca vira zero ameaças ou estado saudável."""
        self.tempo.stop()
        if isinstance(r,Exception):
            if self.modo=="monitor":self.monitor.setText("Monitoramento indisponível; dados anteriores podem estar desatualizados: "+str(r)[:220])
            else:self.status.setText("Não concluído: "+str(r)[:300])
            return
        if self.modo=="monitor":
            self.erros_estado=r.get("erros",[])
            atuais=motor.achados_estado(r)
            # Em caso de falha parcial mantenha indicadores anteriores daquela fonte.
            if r.get("pref") is None:atuais += [x for x in self.estado_rows if x.tipo=="exclusao"]
            if r.get("status") is None:atuais += [x for x in self.estado_rows if x.tipo=="estado" and x.acao=="defender" and not x.alvo.startswith("Disable")]
            if r.get("uac") is None:atuais += [x for x in self.estado_rows if x.acao=="uac"]
            if r.get("notificacoes") is None:atuais += [x for x in self.estado_rows if x.alvo.startswith("Disable") and x.tipo=="estado"]
            self.estado_rows=atuais;self.render()
            self.monitor.setText("Monitoramento parcial: "+"; ".join(self.erros_estado)[:240] if self.erros_estado else "Monitoramento ativo • consulta a cada 60 s com o WinOptimus aberto.")
        elif self.modo=="analisar":
            itens,erros,n,eventos=r;self.erros_scan=erros;self.eventos=eventos;self.analisado=True
            # Consulta parcial não apaga alertas anteriores sem revalidação específica.
            novos={x.chave:x for x in itens}
            if erros:
                for x in self.estado_rows+self.outros:novos.setdefault(x.chave,x)
            self.estado_rows=[x for x in novos.values() if x.tipo in ("estado","exclusao")]
            self.outros=[x for x in novos.values() if x.tipo not in ("estado","exclusao")]
            self.eventos_btn.setEnabled(bool(eventos));self.render()
            self.status.setText(f"{n} arquivo(s) candidato(s) consultado(s). "+("Análise parcial: "+"; ".join(erros)[:230] if erros else "Análise limitada; ausência de alertas não comprova ausência de malware."))
        elif self.modo=="rede":
            self.outros=[x for x in self.outros if x.tipo not in ("firewall","regra")]+motor.achados_rede(r)
            self.render()
            self.status.setText("Consulta de rede concluída." if not r.get("erros") else "Consulta de rede parcial: "+"; ".join(r["erros"])[:200])
            self.rede_resultado=motor.resumo_rede(r)
        elif self.modo=="corrigir":
            if self.alvo:
                self.estado_rows=[x for x in self.estado_rows if x.chave!=self.alvo.chave]
                self.outros=[x for x in self.outros if x.chave!=self.alvo.chave]
                self.render()
            self.status.setText(str(r))
        else:self.status.setText(str(r))
    def fim(self):
        self.tempo.stop();self.job.deleteLater();self.job=None;self.alvo=None;self.progresso.hide()
        self.analisar.setEnabled(True);self.rede_btn.setEnabled(True);self.selecao()
        resultado=self.rede_resultado;self.rede_resultado=None
        if resultado is not None and self.timer.isActive():
            self.janela.showtext("Portas e conexões",resultado)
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
        if self.eventos:self.janela.showtext("Alterações recentes do Defender","Últimos 30 dias, até 100 eventos consultados. O registro não identifica necessariamente o autor.\n\n"+"\n\n".join(self.eventos))
    def abrir(self,cmd):
        try:launch(cmd)
        except Exception as ex:self.status.setText(str(ex))

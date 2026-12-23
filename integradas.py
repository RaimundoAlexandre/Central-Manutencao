"""Consultas nativas em tabelas Qt, sem executar alterações ao abrir a janela."""
import csv
from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QHeaderView, QLineEdit, QLabel,
    QTabWidget, QWidget, QComboBox, QFileDialog, QMessageBox, QScrollArea, QInputDialog,QProgressBar,QRadioButton,QCheckBox,QButtonGroup,QGridLayout)
from componentes import button, label, box, painel, cartao_grade
from desempenho import Tarefa
from sistema import ps, launch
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


class TelaIntegrada(QDialog):
    """Painel pesquisável; operações administrativas ainda não validadas ficam no atalho avançado."""
    etapa_disco=Signal(int,int,str)

    def __init__(self,parent,nome):
        super().__init__(parent)
        self.nome=nome;self.job=None;self.dados=[];self.first=True
        self.setWindowTitle(nome);self.resize(920,530)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(18,16,18,16);layout.setSpacing(10)
        icone="disk" if nome in ("Gerenciar discos","Otimizar discos") else "monitor" if nome in ("Informações do sistema","Versão do Windows") else "repair"
        painel(layout,nome,"",icone)
        self.tabs=QTabWidget();layout.addWidget(self.tabs,1)
        page=QWidget();body=QVBoxLayout(page);self.tabs.addTab(page,"Consulta")
        self.busca=QLineEdit();self.busca.setPlaceholderText("Filtrar resultados…");body.addWidget(self.busca)
        self.table=self.tabela(CONSULTAS[nome][2]);body.addWidget(self.table,1)
        self.busca.textChanged.connect(self.filtrar)
        if nome in ("Informações do sistema","Versão do Windows","Otimizar discos","Inicialização"):
            self.busca.setVisible(nome=="Inicialização")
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
        if nome not in ("Informações do sistema","Versão do Windows","Otimizar discos","Inicialização"):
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
            body.insertWidget(0,label("Discos e partições","section"))
            body.insertWidget(1,label("Azul: dados • Roxo: sistema • Cinza: intervalo não listado","sub"))
            scroll=QScrollArea();scroll.setWidgetResizable(True)
            self.map_widget=QWidget();self.map_widget.setObjectName("scrollBody");self.map_layout=QVBoxLayout(self.map_widget)
            self.map_layout.setContentsMargins(0,0,0,0)
            scroll.setWidget(self.map_widget);body.insertWidget(2,scroll,2)
            self.table.setMaximumHeight(190)
            body.addWidget(label("Alterações de partição habilitadas somente em discos virtuais VHD/VHDX de teste.","warning"))
            partrow=QHBoxLayout();body.addLayout(partrow)
            for titulo,acao in (("Formatar","formatar"),("Excluir partição","excluir"),("Redimensionar","redimensionar")):
                b=button(titulo,lambda a=acao:self.particao(a),style="danger" if acao!="redimensionar" else "")
                partrow.addWidget(b);self.acoes.append(b)
        if nome=="Windows Update":
            self.tabs.setTabText(0,"Histórico de atualizações")
            self.busca.hide()
            self.table.setColumnCount(4);self.table.setHorizontalHeaderLabels(("Atualização","Data","Resultado","Operação"))
            self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
            self.update_summary=label("Verifique as atualizações disponíveis para obter seu estado atual.","sub")
            body.insertWidget(0,self.update_summary)
            pg=QWidget();col=QVBoxLayout(pg);self.tabs.addTab(pg,"Atualizações disponíveis")
            self.update_table=self.tabela(("Atualização","KB","Baixada","Tamanho máximo","Reinício"));col.addWidget(self.update_table,1)
            self.update_button=button("Verificar atualizações",lambda:self.executar(atualizacoes_disponiveis,"updates"),style="blue")
            col.addWidget(self.update_button)
            col.addWidget(label("A instalação permanece no Windows Update para não interferir no orquestrador do sistema.","sub"))
        if nome=="Rotas de rede":
            self.tabs.setTabText(0,"Tabela de rotas")
            trace=QWidget();col=QVBoxLayout(trace);self.tabs.addTab(trace,"Rastrear rota")
            self.host=QComboBox();self.host.setEditable(True)
            self.host.addItems(["google.com","cloudflare.com","microsoft.com","8.8.8.8"]);col.addWidget(self.host)
            self.traces=self.tabela(("Salto","Tentativa 1","Tentativa 2","Tentativa 3","Endereço"));col.addWidget(self.traces,1)
            self.tracebutton=button("Iniciar rastreamento",self.trace,style="blue");col.addWidget(self.tracebutton)
            col.addWidget(button("Exportar CSV",self.exportar))
        if nome=="Segurança":
            self.seguranca_tables={}
            for consulta in ("Firewall","Ameaças"):
                pg=QWidget();col=QVBoxLayout(pg);self.tabs.addTab(pg,consulta)
                table=self.tabela(CONSULTAS[consulta][2]);col.addWidget(table,1)
                self.seguranca_tables[consulta]=table
                b=button("Consultar",lambda c=consulta:self.executar(lambda:consultar(c),c),style="blue")
                col.addWidget(b)
            for titulo,script in (("Verificação rápida","Start-MpScan -ScanType QuickScan"),("Verificação completa","Start-MpScan -ScanType FullScan"),("Atualizar definições","Update-MpSignature")):
                b=button(titulo,lambda t=titulo,s=script:self.defender(t,s));row.addWidget(b);self.acoes.append(b)
        self.status=label("Carregando dados atuais…","sub");layout.addWidget(self.status)
        if nome=="Otimizar discos":
            self.barra_operacao=QProgressBar();self.barra_operacao.hide();layout.addWidget(self.barra_operacao)
            self.etapa_disco.connect(self.progresso_disco)
        rodape=QHBoxLayout();rodape.addStretch();self.fechar=button("Fechar",self.reject);rodape.addWidget(self.fechar);layout.addLayout(rodape)
        self.table.itemSelectionChanged.connect(self.estado)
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
            if item.widget():item.widget().deleteLater()
        for b in self.escolha.buttons():self.escolha.removeButton(b)
        if self.nome in ("Informações do sistema","Versão do Windows"):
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
        t.verticalHeader().hide();t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        t.horizontalHeader().setStretchLastSection(True)
        t.cellDoubleClicked.connect(lambda i,j: self.detalhes_registro(t,i))
        return t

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
            self.table.setRowHidden(i,not any(q in self.table.item(i,j).text().casefold() if self.table.item(i,j) else False for j in range(self.table.columnCount())))
        if self.nome=="Inicialização" and hasattr(self,"cards_layout"):self.render_cartoes()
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

    def particao_selecionada(self):
        """Somente um alvo visível e elegível pode entrar no fluxo destrutivo."""
        i=self.table.currentRow()
        if not 0<=i<len(self.dados) or self.table.isRowHidden(i) or not self.table.selectedItems():return None
        dado=self.dados[i]
        try:
            from disco_operacoes import proteger
            proteger(dado)
        except ValueError:return None
        return dict(dado)

    def particao(self,acao):
        from disco_operacoes import executar,limites
        dado=self.particao_selecionada()
        if self.job or self.manutencao_ativa() or dado is None:return
        self.alvo_particao=dado
        if acao=="redimensionar":
            self.executar(lambda:limites(dado),"limites_particao")
            return
        nome="Formatar" if acao=="formatar" else "Excluir partição"
        alvo=f"Disco {dado['DiskNumber']} • Partição {dado['PartitionNumber']} • {dado['DriveLetter']}: • {formatar('Size',dado['Size'])}"
        if confirmar(self,f"{alvo}\nTodos os dados da partição selecionada serão perdidos. Confirme que este é um VHD de teste.",nome):
            self.executar(lambda:executar(dado,acao),"particao_alterada")

    def estado(self,*_):
        self.consulta.setEnabled(not self.job);self.fechar.setEnabled(not self.job)
        if self.nome=="Otimizar discos":
            self.cards_widget.setEnabled(not self.job)
            if not self.job:
                n=len(self.unidades_selecionadas());self.acoes[0].setText(f"Analisar seleção ({n})");self.acoes[1].setText(f"Otimizar seleção ({n})")
        for b in self.acoes:
            valido=(self.unidade_selecionada() is not None if self.nome=="Otimizar discos"
                    else self.particao_selecionada() is not None if self.nome=="Gerenciar discos" else True)
            b.setEnabled(not self.job and valido)
        if hasattr(self,"update_button"):self.update_button.setEnabled(not self.job)
        if hasattr(self,"map_button"):self.map_button.setEnabled(not self.job)
        if hasattr(self,"tracebutton"):self.tracebutton.setEnabled(not self.job)
    def executar(self,fn,modo):
        if self.job:return
        self.modo=modo;self.job=Tarefa(fn,self);self.status.setText("Em andamento…");self.estado()
        self.job.resultado.connect(self.concluido);self.job.finished.connect(self.fim);self.job.start()
    def preencher(self,table,rows):
        table.clearSelection()
        table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,v in enumerate(row):
                item=QTableWidgetItem(str(v));item.setToolTip(str(v));table.setItem(i,j,item)
        table.resizeColumnsToContents()
        for j in range(table.columnCount()):table.setColumnWidth(j,min(360,max(85,table.columnWidth(j))))
    def concluido(self,r):
        if isinstance(r,Exception):
            self.status.setWordWrap(True);self.status.setText("Não concluído: "+str(r)[:400]);return
        if self.modo=="consulta":
            self.dados=r;self.preencher(self.table,[[formatar(k,d.get(k)) for k in CONSULTAS[self.nome][1]] for d in r]);self.filtrar()
            if hasattr(self,"cards_layout") and self.nome!="Inicialização":self.render_cartoes()
            self.status.setText(f"{len(r)} registro(s) encontrados.")
            self.estado()
        elif self.modo=="otimizacao":
            falhas,detalhes=r
            self.status.setText("Operações com falhas; consulte os detalhes." if falhas else "Comandos concluídos; consulte o resultado do Windows.")
            resultado(self,self.nome,"Parcial" if falhas else "Executado",self.status.text(),detalhes)
        elif self.modo=="discos_completo":
            self.dados,discos=r
            self.preencher(self.table,[[formatar(k,d.get(k)) for k in CONSULTAS[self.nome][1]] for d in self.dados])
            self.preencher_mapa(discos)
            self.status.setText(f"{len(discos)} disco(s) • {len(self.dados)} partição(ões)")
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
            self.preencher(self.traces,r);self.status.setText(f"{len(r)} salto(s).")
        else:
            self.status.setText("Comando concluído pelo Windows. Consulte os detalhes.")
            resultado(self,self.nome,"Executado","O comando retornou sem erro.",str(r))
    def preencher_mapa(self,discos):
        """Reconstrói o mapa em cartões sem oferecer alterações de partição."""
        while self.map_layout.count():
            item=self.map_layout.takeAt(0)
            if item.widget():item.widget().deleteLater()
        for d in discos:
            card=box(self.map_layout)
            titulo=label(f"Disco {d.get('Number','?')} • {d.get('Name') or 'Sem nome'} • {formatar('Size',d.get('Size'))}","section")
            titulo.setWordWrap(True);card.addWidget(titulo)
            try:segmentos=segmentos_disco(d)
            except ValueError:
                card.addWidget(label("Geometria indisponível; consulte a tabela de partições.","warning"))
                continue
            card.addWidget(BarraDisco(d["Size"],segmentos))
            for _,tamanho,p in segmentos:
                if p is None:nome="Intervalo sem partição listada"
                else:
                    letra=p.get("DriveLetter")
                    nome=f"Partição {p.get('PartitionNumber','?')}"+(f" • {letra}:" if letra else "")+f" • {formatar('Type',p.get('Type'))}"
                linha=label(f"{nome} — {formatar('Size',tamanho)}","sub")
                linha.setWordWrap(True);card.addWidget(linha)
        self.map_layout.addStretch()
    def fim(self):
        self.job.deleteLater();self.job=None;self.estado()
        if self.nome=="Otimizar discos":self.barra_operacao.hide()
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
        alvo=f"Disco {dado['DiskNumber']} • Partição {dado['PartitionNumber']} • {dado['DriveLetter']}:"
        val,ok=QInputDialog.getInt(self,"Redimensionar partição",alvo+" — tamanho final em MiB",max(minimo,min(maximo,dado["Size"]//1048576)),minimo,maximo)
        if ok and confirmar(self,f"{alvo}\nNovo tamanho: {val} MiB. Faça backup antes de redimensionar.","Redimensionar"):
            self.executar(lambda:executar(dado,"redimensionar",val*1048576),"particao_alterada")
    def manutencao_ativa(self):
        """Não permite abrir controles de alteração concorrentes à manutenção."""
        if getattr(self.parent(),"busy",False):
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
        self.barra_operacao.setRange(0,len(alvos));self.barra_operacao.setValue(0);self.barra_operacao.show()
        self.executar(executar,"otimizacao")

    def defender(self,titulo,script):
        if not self.job and not self.manutencao_ativa() and confirmar(self,titulo+"?","Iniciar"):
            self.executar(lambda:ps(script,3600),"operacao")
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

"""Consultas nativas em tabelas Qt, sem executar alterações ao abrir a janela."""
import csv
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QHeaderView, QLineEdit, QLabel,
    QTabWidget, QWidget, QComboBox, QFileDialog, QMessageBox, QScrollArea, QInputDialog)
from componentes import button, label, box
from desempenho import Tarefa
from sistema import ps, launch
from visual import confirmar, resultado

from consultas_windows import CONSULTAS, FALLBACK, consultar, formatar, otimizar, rastrear, mapa_discos, segmentos_disco, atualizacoes_disponiveis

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
    def __init__(self,parent,nome):
        super().__init__(parent)
        self.nome=nome;self.job=None;self.dados=[]
        self.setWindowTitle(nome);self.resize(920,530)
        layout=QVBoxLayout(self)
        layout.addWidget(label(nome,"heading"))
        self.tabs=QTabWidget();layout.addWidget(self.tabs,1)
        page=QWidget();body=QVBoxLayout(page);self.tabs.addTab(page,"Consulta")
        self.busca=QLineEdit();self.busca.setPlaceholderText("Filtrar resultados…");body.addWidget(self.busca)
        self.table=self.tabela(CONSULTAS[nome][2]);body.addWidget(self.table,1)
        self.busca.textChanged.connect(self.filtrar)
        row=QHBoxLayout();body.addLayout(row)
        self.consulta=button("Consultar",lambda:self.executar(lambda:consultar(nome), "consulta"),style="blue")
        row.addWidget(self.consulta);row.addWidget(button("Exportar CSV",self.exportar));row.addWidget(button("Ver detalhes",lambda:self.detalhes_registro(self.table,self.table.currentRow())));row.addStretch()
        self.acoes=[]
        if nome=="Otimizar discos":
            for title, modo in (("Analisar unidade",True),("Otimizar unidade",False)):
                b=button(title,lambda a=modo:self.otimizar(a));row.addWidget(b);self.acoes.append(b)
        if nome in FALLBACK:
            row.addWidget(button("Ferramenta avançada do Windows",self.avancado))
        if nome=="Gerenciar discos":
            pg=QWidget();col=QVBoxLayout(pg);self.tabs.addTab(pg,"Mapa dos discos")
            col.addWidget(label("Azul: partição • Roxo: sistema/inicialização • Cinza: intervalo sem partição listada","sub"))
            aviso=label("O mapa não indica espaço livre dentro das partições nem garante que os intervalos possam ser utilizados.","sub")
            aviso.setWordWrap(True);col.addWidget(aviso)
            scroll=QScrollArea();scroll.setWidgetResizable(True)
            self.map_widget=QWidget();self.map_layout=QVBoxLayout(self.map_widget)
            scroll.setWidget(self.map_widget);col.addWidget(scroll,1)
            self.map_button=button("Consultar mapa",lambda:self.executar(mapa_discos,"mapa"),style="blue")
            col.addWidget(self.map_button)
            body.addWidget(label("Alterações de partição habilitadas somente em discos virtuais VHD/VHDX de teste.","warning"))
            partrow=QHBoxLayout();body.addLayout(partrow)
            for titulo,acao in (("Formatar","formatar"),("Excluir partição","excluir"),("Redimensionar","redimensionar")):
                b=button(titulo,lambda a=acao:self.particao(a),style="danger" if acao!="redimensionar" else "")
                partrow.addWidget(b);self.acoes.append(b)
        if nome=="Windows Update":
            body.addWidget(label("Lista de correções registradas pelo Windows; não representa todo o histórico de atualizações.","sub"))
            pg=QWidget();col=QVBoxLayout(pg);self.tabs.addTab(pg,"Atualizações disponíveis")
            self.update_table=self.tabela(("Atualização","KB","Baixada","Tamanho máximo","Reinício"));col.addWidget(self.update_table,1)
            self.update_button=button("Verificar disponibilidade",lambda:self.executar(atualizacoes_disponiveis,"updates"),style="blue")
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
        self.status=label("Clique em Consultar para obter dados atuais.","sub");layout.addWidget(self.status)
        rodape=QHBoxLayout();rodape.addStretch();self.fechar=button("Fechar",self.reject);rodape.addWidget(self.fechar);layout.addLayout(rodape)
        self.table.itemSelectionChanged.connect(self.estado)
        self.estado()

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
        self.estado()

    def unidade_selecionada(self):
        """Recusa seleção vazia, filtrada ou sem identidade utilizável."""
        i=self.table.currentRow()
        if not 0<=i<len(self.dados) or self.table.isRowHidden(i) or not self.table.selectedItems():
            return None
        dado=self.dados[i]
        if not dado.get("UniqueId") or not dado.get("DriveLetter") or dado.get("FileSystem")!="NTFS":
            return None
        return dado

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
            self.status.setText("Consulta ou operação não concluída. Consulte os detalhes.")
            resultado(self,self.nome,"Erro","Não foi possível concluir a operação.",str(r));return
        if self.modo=="consulta":
            self.dados=r;self.preencher(self.table,[[formatar(k,d.get(k)) for k in CONSULTAS[self.nome][1]] for d in r]);self.filtrar()
            self.status.setText(f"{len(r)} registro(s) encontrados.")
        elif self.modo in ("Firewall","Ameaças"):
            self.preencher(self.seguranca_tables[self.modo],[[formatar(k,d.get(k)) for k in CONSULTAS[self.modo][1]] for d in r])
            self.status.setText(f"{len(r)} registro(s) encontrados.")
        elif self.modo=="updates":
            self.preencher(self.update_table,[[formatar(k,d.get(k)) for k in ("Title","KB","Downloaded","Size","Reboot")] for d in r])
            self.status.setText(f"{len(r)} atualização(ões) de software encontradas.")
        elif self.modo=="limites_particao":
            self.limites_resultado=r
        elif self.modo=="particao_alterada":
            self.dados=[];self.table.setRowCount(0)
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
                    nome=f"Partição {p.get('PartitionNumber','?')}"+(f" • {letra}:" if letra else "")+f" • {p.get('Type') or 'Tipo não informado'}"
                linha=label(f"{nome} — {formatar('Size',tamanho)}","sub")
                linha.setWordWrap(True);card.addWidget(linha)
        self.map_layout.addStretch()
    def fim(self):
        self.job.deleteLater();self.job=None;self.estado()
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
        if not self.job and not self.manutencao_ativa() and confirmar(self,"Abrir a ferramenta nativa para operações avançadas não integradas?","Abrir"):
            try:launch(FALLBACK[self.nome])
            except Exception as err:resultado(self,self.nome,"Erro",str(err))
    def otimizar(self,analisar):
        dado=self.unidade_selecionada()
        if self.job or self.manutencao_ativa() or dado is None:return
        letra=str(dado["DriveLetter"]).upper()
        identidade=dado["UniqueId"]
        if confirmar(self,("Analisar " if analisar else "Otimizar conforme o tipo da mídia ")+letra+":?","Iniciar"):
            self.executar(lambda:otimizar(letra,identidade,analisar),"operacao")
    def defender(self,titulo,script):
        if not self.job and not self.manutencao_ativa() and confirmar(self,titulo+"?","Iniciar"):
            self.executar(lambda:ps(script,3600),"operacao")
    def trace(self):
        host=self.host.currentText().strip()
        if not self.job and confirmar(self,"Rastrear rota até "+host+"?","Iniciar"):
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

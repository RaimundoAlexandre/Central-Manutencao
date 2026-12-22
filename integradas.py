"""Consultas nativas em tabelas Qt, sem executar alterações ao abrir a janela."""
import csv
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QHeaderView, QLineEdit, QLabel,
    QTabWidget, QWidget, QComboBox, QFileDialog, QMessageBox)
from componentes import button, label
from desempenho import Tarefa
from sistema import ps, launch
from visual import confirmar, resultado

from consultas_windows import CONSULTAS, FALLBACK, consultar, formatar, otimizar, rastrear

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
        row.addWidget(self.consulta);row.addWidget(button("Exportar CSV",self.exportar));row.addStretch()
        self.acoes=[]
        if nome=="Otimizar discos":
            for title, modo in (("Analisar unidade",True),("Otimizar unidade",False)):
                b=button(title,lambda a=modo:self.otimizar(a));row.addWidget(b);self.acoes.append(b)
        if nome in FALLBACK:
            row.addWidget(button("Ferramenta avançada do Windows",self.avancado))
        if nome=="Windows Update":
            body.addWidget(label("Lista de correções registradas pelo Windows; não representa todo o histórico de atualizações.","sub"))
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
        t.horizontalHeader().setStretchLastSection(True);return t

    def filtrar(self,*_):
        q=self.busca.text().casefold()
        for i in range(self.table.rowCount()):
            self.table.setRowHidden(i,not any(q in self.table.item(i,j).text().casefold() if self.table.item(i,j) else False for j in range(self.table.columnCount())))
    def estado(self,*_):
        self.consulta.setEnabled(not self.job);self.fechar.setEnabled(not self.job)
        for b in self.acoes:b.setEnabled(not self.job and (self.nome!="Otimizar discos" or self.table.currentRow()>=0))
        if hasattr(self,"tracebutton"):self.tracebutton.setEnabled(not self.job)
    def executar(self,fn,modo):
        if self.job:return
        self.modo=modo;self.job=Tarefa(fn,self);self.status.setText("Em andamento…");self.estado()
        self.job.resultado.connect(self.concluido);self.job.finished.connect(self.fim);self.job.start()
    def preencher(self,table,rows):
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
        elif self.modo=="trace":
            self.preencher(self.traces,r);self.status.setText(f"{len(r)} salto(s).")
        else:
            self.status.setText("Comando concluído pelo Windows. Consulte os detalhes.")
            resultado(self,self.nome,"Executado","O comando retornou sem erro.",str(r))
    def fim(self):
        self.job.deleteLater();self.job=None;self.estado()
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
        i=self.table.currentRow()
        if self.job or self.manutencao_ativa() or not 0<=i<len(self.dados):return
        letra=str(self.dados[i].get("DriveLetter","")).upper()
        if confirmar(self,("Analisar " if analisar else "Otimizar conforme o tipo da mídia ")+letra+":?","Iniciar"):
            self.executar(lambda:otimizar(letra,self.dados[i].get("UniqueId"),analisar),"operacao")
    def defender(self,titulo,script):
        if not self.job and not self.manutencao_ativa() and confirmar(self,titulo+"?","Iniciar"):
            self.executar(lambda:ps(script,3600),"operacao")
    def trace(self):
        host=self.host.currentText().strip()
        if not self.job and confirmar(self,"Rastrear rota até "+host+"?","Iniciar"):
            self.executar(lambda:rastrear(host),"trace")
    def exportar(self):
        table=self.traces if self.nome=="Rotas de rede" and self.tabs.currentIndex()==1 else self.table
        path,_=QFileDialog.getSaveFileName(self,"Exportar relatório","WinOptimus.csv","CSV (*.csv)")
        if path:
            try:
                # Evita fórmulas em planilhas ao exportar conteúdo de nomes e eventos.
                def safe(s):return "'"+s if s.startswith(("=","+","-","@","\t","\r")) else s
                with open(path,"w",encoding="utf-8-sig",newline="") as f:
                    w=csv.writer(f,delimiter=";");w.writerow([table.horizontalHeaderItem(j).text() for j in range(table.columnCount())])
                    for i in range(table.rowCount()):w.writerow([safe(table.item(i,j).text()) if table.item(i,j) else "" for j in range(table.columnCount())])
            except OSError as exc:QMessageBox.warning(self,"Erro",str(exc))
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)

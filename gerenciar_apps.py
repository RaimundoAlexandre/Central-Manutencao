"""Gerenciamento de aplicativos com inventário e ações WinGet por identificador exato."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QTableWidget,QTableWidgetItem,
    QAbstractItemView,QHeaderView,QTabWidget,QLineEdit,QWidget,QFileIconProvider)
from componentes import button,label,box,painel
from selecao import icones_locais,icone_pacote
from desempenho import Tarefa
from manutencao import programas
from sistema import package_rows,package_batch,executar_fila,launch
from residuos import desinstalar, analisar_detalhado, PreviaResiduos, remover
from visual import confirmar,resultado

class TelaProgramas(QDialog):
    """Inventário independente do WinGet; falha do catálogo não apaga dados do Registro."""
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle("Gerenciar aplicativos");self.resize(940,540)
        self.job=None;self.depois=None;self.locais=None;self.provider=QFileIconProvider();self.primeira=True
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);painel(l,"Gerenciar aplicativos","Consulte, atualize ou desinstale seus programas.","package")
        self.search=QLineEdit();self.search.setPlaceholderText("Pesquisar aplicativos…");l.addWidget(self.search)
        area=QHBoxLayout();l.addLayout(area,1)
        self.tabs=QTabWidget();area.addWidget(self.tabs,3)
        card=box(area,weight=2);card.addWidget(label("Detalhes do aplicativo","section"))
        self.detalhes=label("Selecione um aplicativo para consultar seus dados.","sub")
        self.detalhes.setWordWrap(True);card.addWidget(self.detalhes);card.addStretch()
        self.tables={}
        for mode,title,cols in (
            ("inventario","Informações",("Aplicativo","Versão","Fabricante","Tamanho","Instalado em","Local")),
            ("upgrade","Atualizações",("Aplicativo","Identificador","Instalada","Disponível","Origem")),
            ("list","Desinstalação",("Aplicativo","Identificador","Versão","Origem"))):
            p=QWidget();v=QVBoxLayout(p);t=QTableWidget(0,len(cols));t.setHorizontalHeaderLabels(cols)
            t.setEditTriggers(QAbstractItemView.NoEditTriggers);t.setSelectionBehavior(QAbstractItemView.SelectRows)
            t.setSelectionMode(QAbstractItemView.ExtendedSelection);t.setAlternatingRowColors(True);t.verticalHeader().hide()
            t.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
            t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            # O painel lateral mantém todos os detalhes, sem colunas enormes.
            visiveis={"inventario":(0,1),"upgrade":(0,2,3),"list":(0,2)}[mode]
            for j in range(len(cols)):t.setColumnHidden(j,j not in visiveis)
            v.addWidget(t);self.tables[mode]=t
            self.tabs.addTab(p,title)
            t.itemSelectionChanged.connect(self.detalhar)
            t.itemChanged.connect(self.estado_selecao)
        self.search.textChanged.connect(self.filtrar)
        self.tabs.currentChanged.connect(self.aba)
        self.status=label("Consulte o inventário ou o WinGet para começar.","sub");l.addWidget(self.status)
        rodape=QHBoxLayout();l.addLayout(rodape)
        self.controls=[button("Atualizar lista",lambda:self.load("inventario")),
            button("Verificar atualizações",lambda:self.load("upgrade")),
            button("Atualizar lista",lambda:self.load("list")),
            button("Atualizar selecionados",lambda:self.acao("upgrade"),style="blue"),
            button("Atualizar todos",lambda:self.acao("upgrade",todos=True)),
            button("Desinstalar selecionados",lambda:self.acao("list"),style="danger"),
            button("Desinstalador clássico",self.classico),
            button("Revisar resíduos",lambda:self.executar(analisar_detalhado,"residuos"))]
        for i in (0,1,2,3,4,5,7):rodape.addWidget(self.controls[i])
        rodape.addStretch();rodape.addWidget(self.controls[6])
        self.close_button=button("Fechar",self.reject);rodape.addWidget(self.close_button)
        self.carregadas=set();self.aba()

    def aba(self,*_):
        """Exibe apenas ações da aba; a consulta inicial ocorre em segundo plano."""
        mode=list(self.tables)[self.tabs.currentIndex()]
        visiveis={"inventario":(0,6),"upgrade":(1,3,4,6),"list":(2,5,6,7)}[mode]
        for i,b in enumerate(self.controls):b.setVisible(i in visiveis)
        self.detalhar();self.estado_selecao()
        if not self.primeira and not self.job and mode=="list" and mode not in self.carregadas:
            self.load(mode)

    def showEvent(self,event):
        super().showEvent(event)
        if self.primeira:
            self.primeira=False;self.load("inventario")
    def detalhar(self,*_):
        """Mostra detalhes da linha selecionada; nunca executa comandos."""
        mode=list(self.tables)[self.tabs.currentIndex()]
        t=self.tables[mode];i=t.currentRow()
        if i<0 or t.isRowHidden(i) or not t.selectedItems():self.detalhes.setText("Selecione um aplicativo.");return
        self.detalhes.setText("\n\n".join(f"{t.horizontalHeaderItem(j).text()}: {t.item(i,j).text()}" for j in range(t.columnCount()) if t.item(i,j)))

    def marcados(self,mode):
        """Seleção explícita, independente da linha de detalhes e da pesquisa."""
        t=self.tables[mode]
        return list(dict.fromkeys(t.item(i,1).text() for i in range(t.rowCount())
            if t.item(i,0) and t.item(i,1) and t.item(i,0).checkState()==Qt.Checked))

    def estado_selecao(self,*_):
        if not hasattr(self,"controls"):return
        for mode,idx,nome in (("upgrade",3,"Atualizar selecionados"),("list",5,"Desinstalar selecionados")):
            n=len(self.marcados(mode));b=self.controls[idx]
            b.setText(f"{nome} ({n})");b.setEnabled(not self.job and n>0)
        self.controls[4].setEnabled(not self.job and self.tables["upgrade"].rowCount()>0)

    def load(self,mode):
        self.tabs.setCurrentIndex(list(self.tables).index(mode))
        self.executar(programas if mode=="inventario" else lambda:package_rows(mode),mode)
    def executar(self,fn,mode):
        if self.job:return
        self.mode=mode;self.job=Tarefa(fn,self);self.status.setText("Em andamento…");self.tabs.setEnabled(False)
        for b in (*self.controls,self.close_button):b.setEnabled(False)
        self.job.resultado.connect(self.receber);self.job.finished.connect(self.fim);self.job.start()
    def receber(self,r):
        if isinstance(r,Exception):
            self.status.setText("Não foi possível concluir.");resultado(self,"Gerenciar aplicativos","Erro","Confira os detalhes.",str(r));return
        if self.mode=="residuos":
            itens,evidencias,*tamanhos=r
            dlg=PreviaResiduos(self,itens,evidencias,tamanhos[0] if tamanhos else None)
            escolhidos=dlg.selecionados() if dlg.exec() else []
            identidades=dlg.identidades;dlg.deleteLater()
            if escolhidos and confirmar(self,"Mover os resíduos selecionados para a Lixeira? Revise os dados antes de continuar.","Mover para a Lixeira"):
                # Agenda a ação somente quando o worker atual emitir finished.
                fn=lambda:remover(escolhidos,identidades)
                if self.job:self.depois=(fn,"acao")
                else:self.executar(fn,"acao")
            return
        if self.mode=="acao":
            state,msg=r;self.status.setText(state)
            # As versões e identificadores anteriores podem estar obsoletos.
            for table in self.tables.values():table.setRowCount(0)
            self.carregadas.clear()
            resultado(self,"Gerenciar aplicativos",state,msg.split("\n\n",1)[0],msg);return
        t=self.tables[self.mode]
        if self.mode=="inventario":
            r=[[x.get("DisplayName"),x.get("DisplayVersion"),x.get("Publisher"),
                f"{x['EstimatedSize']/1024:.1f} MiB" if isinstance(x.get("EstimatedSize"),(int,float)) else None,
                x.get("InstallDate"),x.get("InstallLocation")] for x in r]
        # Não colapsa registros de inventário distintos (x86/x64), mas remove
        # duplicatas visualmente idênticas; IDs WinGet iguais são executados uma vez.
        r=list(dict.fromkeys(tuple(v) for v in r))
        t.blockSignals(True);t.clearSelection();t.setRowCount(len(r))
        if self.locais is None:self.locais=icones_locais()
        for i,values in enumerate(r):
            for j in range(t.columnCount()):
                value=str(values[j]) if j<len(values) and values[j] not in (None,"") else "Não informado"
                item=QTableWidgetItem(value);item.setToolTip(value)
                if j==0:item.setIcon(icone_pacote(value,str(values[1]) if len(values)>1 else value,self.locais,self.provider))
                if j==0 and self.mode in ("upgrade","list"):
                    item.setFlags(item.flags()|Qt.ItemIsUserCheckable)
                    item.setCheckState(Qt.Unchecked)
                t.setItem(i,j,item)
        t.resizeColumnsToContents()
        for j in range(1,t.columnCount()):
            if not t.isColumnHidden(j):t.setColumnWidth(j,min(125,max(85,t.columnWidth(j))))
        t.blockSignals(False)
        self.carregadas.add(self.mode);self.status.setText(f"{len(r)} registro(s).");self.filtrar();self.detalhar();self.estado_selecao()
    def filtrar(self,*_):
        q=self.search.text().casefold()
        for t in self.tables.values():
            for i in range(t.rowCount()):
                t.setRowHidden(i,not any(q in t.item(i,j).text().casefold() for j in range(t.columnCount())))
    def acao(self,mode,todos=False):
        t=self.tables[mode]
        if self.job or self.tabs.currentIndex()!=list(self.tables).index(mode):return
        ids=list(dict.fromkeys(t.item(i,1).text() for i in range(t.rowCount()))) if todos else self.marcados(mode)
        if not ids:return
        verbo="Atualizar" if mode=="upgrade" else "Desinstalar"
        if not confirmar(self,verbo+(" todos os pacotes listados?" if todos else " os pacotes selecionados?")+"\n\n"+"\n".join(ids),verbo):return
        def executar():
            # Reconsulta antes da alteração: evita usar pacote que deixou de estar elegível.
            atuais={r[1] for r in package_rows(mode)}
            if any(i not in atuais for i in ids):raise RuntimeError("A lista mudou. Consulte novamente.")
            return package_batch("upgrade",ids) if mode=="upgrade" else executar_fila(ids,desinstalar)
        self.executar(executar,"acao")
    def classico(self):
        if not self.job:
            try:launch("appwiz.cpl")
            except Exception as err:resultado(self,"Gerenciar aplicativos","Erro",str(err))
    def fim(self):
        self.job.deleteLater();self.job=None;self.tabs.setEnabled(True)
        for b in (*self.controls,self.close_button):b.setEnabled(True)
        self.estado_selecao()
        if self.depois:
            fn,mode=self.depois;self.depois=None;self.executar(fn,mode)
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)

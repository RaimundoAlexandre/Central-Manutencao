"""Página Programas: compõe as ferramentas existentes sem duplicar os motores."""
from collections import Counter, defaultdict
from pathlib import Path
from PySide6.QtCore import Qt, QSignalBlocker, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QHeaderView, QComboBox, QSizePolicy, QTableWidgetItem
from componentes import button, label, icone
from gerenciar_apps import TelaProgramas, consultar, formatar_tamanho, formatar_data
from desinstalacao import comando
from desinstalacao_ui import JanelaDesinstalacao
from selecao import Seletor, CATALOGO, CATALOGO_EXTRA
from apps_nativos import TelaAppsNativos
from residuos import PreviaResiduos, analisar_detalhado, remover
from visual import confirmar, resultado


def vinculos_exatos(inventario, identidades):
    """Associa somente nome e versão exatos e únicos nas duas fontes."""
    chaves=[(n.casefold().strip(),v.strip()) for n,v in inventario]
    contagem=Counter(chaves);pacotes=defaultdict(list)
    for ident,dados in identidades.items():
        pacotes[(dados[0].casefold().strip(),dados[2].strip())].append(ident)
    return {i:pacotes[k][0] for i,k in enumerate(chaves)
            if k[0] and k[1] not in ("","Não informado","Unknown") and contagem[k]==1 and len(pacotes[k])==1}


class CatalogoIntegrado(Seletor):
    """Catálogo já aprovado, mantendo a revisão e a fila de instalação da janela."""
    def __init__(self,painel):
        registros=[(g,n,k,k) for g,apps in CATALOGO.items() for n,k in apps.items()]
        extras=[(g,n,k,k) for g,apps in CATALOGO_EXTRA.items() for n,k in apps.items()]
        super().__init__(painel,"Instalar aplicativos",registros,pacotes=True,mais=extras)
        self.painel_programas=painel
        self.setWindowFlags(Qt.Widget)
    def accept(self):
        p=self.painel_programas
        if p.ocupado():return
        term=self.consulta;self.consulta=""
        if term:
            from sistema import package_rows
            p.owner.dispatch("Instalar aplicativos","packages:install",lambda:package_rows("search",term,timeout=60))
        else:
            p.owner.revisar_fila("Instalar aplicativos","install",self.selecionados())
    def reject(self):
        self.desmarcar()


class NativosIntegrados(TelaAppsNativos):
    """Mantém inventário, classificação e confirmação do painel nativo."""
    def __init__(self,painel):
        super().__init__(painel);self.painel_programas=painel;self.setWindowFlags(Qt.Widget)
        self.close_button.hide()
    def confirmar(self):
        if not self.painel_programas.ocupado():super().confirmar()
    def executar(self,fn):
        if not self.painel_programas.ocupado():super().executar(fn)
    def reject(self):
        if not self.job:self.painel_programas.tabs.setCurrentIndex(0)


class PainelProgramas(TelaProgramas):
    """Gerenciamento no corpo da janela; consultas e alterações usam os workers existentes."""
    def __init__(self,owner):
        super().__init__(owner,integrado=True);self.setWindowFlags(Qt.Widget)
        self.catalogo_ui=None;self.nativos_ui=None;self.previa=None;self.pendentes=[]
        self.setProperty("visualProgramas",True);self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        # A área central cede altura ao cabeçalho e rodapé; só os itens internos rolam.
        self.tabs.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Ignored)
        self.tabs.setMinimumHeight(0)
        self.primeira=owner.live
        t=self.tables["inventario"]
        t.setColumnCount(7);t.setHorizontalHeaderItem(6,QTableWidgetItem("Ações"))
        t.horizontalHeader().setSectionResizeMode(6,QHeaderView.Fixed);t.setColumnWidth(6,146)
        for modo,tabela in self.tables.items():
            tabela.setMinimumWidth(0)
            tabela.setMinimumHeight(0)
            tabela.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Ignored)
        self.vinculos={};self.atualizaveis={};self.alvos={};self.registros=[]
        self.selecionar.setText("Marcar todos");self.selecionar.setToolTip("Marca todos os programas elegíveis visíveis no filtro")
        # As tabelas WinGet continuam como fontes internas, não como abas redundantes.
        with QSignalBlocker(self.tabs):
            for idx in (2,1):self.tabs.removeTab(idx)
        self.filtro=QComboBox();self.filtro.addItems(["Todos os programas","Identificados pelo WinGet","Com atualização"])
        self.filtro.currentIndexChanged.connect(self.filtrar)
        self.ordem=QComboBox();self.ordem.addItems(["Nome (A–Z)","Nome (Z–A)","Versão"])
        self.ordem.currentIndexChanged.connect(self.ordenar)
        topo=self.search.parentWidget().layout().itemAt(2).layout()
        # A busca e os filtros compartilham uma linha; em telas menores a tabela adapta colunas.
        if topo is not None:
            topo.insertWidget(1,self.filtro);topo.insertWidget(2,self.ordem)
        self.controls[0].setText("Atualizar")
        self.controls[0].setToolTip("Atualiza o inventário e as identificações WinGet")
        self.controls[7].setText("Analisar resíduos")
        self.lote_instalados=button("Desinstalar selecionados",self.desinstalar_instalados,style="danger")
        rodape=self.layout().itemAt(self.layout().count()-1).layout()
        rodape.insertWidget(1,self.lote_instalados)
        self.lote_instalados.setEnabled(False)
        self.extras={}
        for nome in ("Instalar aplicativos","Aplicativos nativos","Resíduos"):
            pagina=QWidget();l=QVBoxLayout(pagina);l.setContentsMargins(6,6,6,6)
            self.tabs.addTab(pagina,nome);self.extras[nome]=l
        self.residuos_btn=button("Analisar resíduos",lambda:self.executar(analisar_detalhado,"residuos"),"clean","blue")
        self.extras["Resíduos"].addWidget(self.residuos_btn,0,Qt.AlignLeft)
        self.residuos_label=label("A análise procura possíveis sobras identificadas, sem remover arquivos automaticamente.","sub")
        self.residuos_label.setWordWrap(True);self.extras["Resíduos"].addWidget(self.residuos_label)
        self.extras["Resíduos"].addStretch()
        # O catálogo e os nativos só são construídos quando visitados, sem consultas na inicialização.
        self.tabs.setTabIcon(0,icone("monitor"))
        self.tabs.setTabIcon(1,icone("package"))
        self.tabs.setTabIcon(2,icone("monitor"))
        self.tabs.setTabIcon(3,icone("clean"))
        self.aba()

    def ocupado(self):
        """Bloqueia concorrência com a fila principal, ajustes e trabalhos deste painel."""
        return bool(self.job or self.owner.busy or getattr(getattr(self.owner,"painel_otimizacoes",None),"escrita",False)
                    or getattr(getattr(self,"nativos_ui",None),"job",None))

    def mostrar_aba(self,nome):
        """Atalhos e favoritos apontam para o destino integrado."""
        idx={"Gerenciar aplicativos":0,"Instalar aplicativos":1,"Aplicativos nativos":2}[nome]
        if not self.ocupado():self.tabs.setCurrentIndex(idx)

    def aba(self,*args):
        idx=self.tabs.currentIndex()
        if idx==0:
            anterior=self.primeira
            if not self.owner.live:self.primeira=True
            try:super().aba(*args)
            finally:self.primeira=anterior
        else:
            for b in self.controls:b.hide()
            self.search.hide();self.selecionar.hide();self.limpar.hide()
            self.status.setText("")
            if self.owner.live and idx==1 and self.catalogo_ui is None:
                self.catalogo_ui=CatalogoIntegrado(self);self.extras["Instalar aplicativos"].addWidget(self.catalogo_ui)
                if "list" in self.carregadas:self.catalogo_ui.marcar_instalados(list(self.identidades.get("list",{}).values()))
            if self.owner.live and idx==2 and self.nativos_ui is None:
                if self.ocupado():return
                self.nativos_ui=NativosIntegrados(self);self.extras["Aplicativos nativos"].addWidget(self.nativos_ui)
        if hasattr(self,"filtro"):
            self.search.setVisible(idx==0);self.filtro.setVisible(idx==0);self.ordem.setVisible(idx==0)
            self.lote_instalados.setVisible(idx==0)
            if idx==0:
                self.selecionar.show();self.limpar.show()
            self.estado_selecao()

    def carregar_inicial(self):
        """Uma consulta por fonte; falhas não impedem o inventário independente."""
        self.pendentes=["list","upgrade"] if self.owner.live else []
        self.load("inventario")

    def showEvent(self,event):
        QWidget.showEvent(self,event)
        if self.primeira:
            self.primeira=False;self.carregar_inicial()

    def load(self,mode):
        if self.ocupado():return
        if mode=="inventario" and self.owner.live:self.pendentes=["list","upgrade"]
        if mode=="inventario":super().load(mode)
        else:self.executar(lambda:consultar(mode,self.locais is None),mode)

    def executar(self,fn,mode):
        if self.ocupado():return
        if mode=="residuos":self.tabs.setCurrentIndex(3)
        # Controles por linha são desabilitados também durante a consulta.
        for t in self.tables.values():t.setEnabled(False)
        if hasattr(self,"lote_instalados"):self.lote_instalados.setEnabled(False)
        super().executar(fn,mode)

    def receber(self,r):
        if self.mode=="residuos" and not isinstance(r,Exception):
            itens,evidencias,*tamanhos=r
            if self.previa is not None:self.previa.deleteLater()
            self.previa=PreviaResiduos(self,itens,evidencias,tamanhos[0] if tamanhos else None)
            self.resumos["residuos"].setText(self.previa.resumo(itens))
            self.previa.setWindowFlags(Qt.Widget)
            if self.previa.table:
                self.previa.review.clicked.disconnect()
                self.previa.review.clicked.connect(self.revisar_residuos)
            self.previa.rejected.connect(self.previa.hide)
            self.extras["Resíduos"].insertWidget(2,self.previa,1);self.previa.show()
            return
        if self.mode=="remover_residuos":
            self.resumos["residuos"].setText("—")
            if self.previa:self.previa.deleteLater();self.previa=None
            if isinstance(r,Exception):resultado(self,"Resíduos","Erro",str(r))
            else:resultado(self,"Resíduos",r[0],r[1])
            return
        if self.mode=="residuos" and isinstance(r,Exception):
            self.resumos["residuos"].setText("—")
            if self.previa:self.previa.deleteLater();self.previa=None
            resultado(self,"Resíduos","Erro",str(r));return
        if self.mode=="inventario":
            self.registros=[] if isinstance(r,Exception) else (r[0] if isinstance(r,tuple) else r)
        if self.mode=="acao":
            self.registros=[];self.pendentes=["list","upgrade"] if self.owner.live else []
        if self.mode in ("inventario","acao"):self.limpar_widgets_acoes()
        super().receber(r)
        if self.mode in ("inventario","list","upgrade"):
            self.reconstruir_acoes()
            if self.mode=="list" and self.catalogo_ui:self.catalogo_ui.marcar_instalados(list(self.identidades.get("list",{}).values()))

    def revisar_residuos(self):
        """Reusa alvos e identidades da prévia; nunca remove automaticamente."""
        if self.ocupado() or not self.previa:return
        itens=self.previa.selecionados();identidades=self.previa.identidades
        if itens and confirmar(self,"Mover os resíduos selecionados para a Lixeira?\n\n"+"\n".join(str(p) for _,p in itens),"Mover para a Lixeira"):
            self.executar(lambda:remover(itens,identidades),"remover_residuos")

    def fim(self):
        super().fim()
        if self.job:return
        for t in self.tables.values():t.setEnabled(True)
        self.reconstruir_acoes()
        if self.pendentes and not self.ocupado():
            modo=self.pendentes.pop(0);self.executar(lambda:consultar(modo,self.locais is None),modo)
        else:self.estado_selecao()

    def detalhar(self,*args):
        if self.tabs.currentIndex()==0:super().detalhar(*args)
    def atualizar_status(self):
        if self.tabs.currentIndex()==0:super().atualizar_status()
    def estado_selecao(self,*args):
        if self.tabs.currentIndex()!=0:return
        super().estado_selecao(*args)
        if hasattr(self,"lote_instalados") and self.tabs.currentIndex()==0:
            n=len(self.alvos_selecionados())
            self.lote_instalados.setText(f"Desinstalar selecionados ({n})")
            self.lote_instalados.setEnabled(not self.ocupado() and n>0)
            self.selecionar.setEnabled(not self.ocupado() and bool(self.alvos))
            self.limpar.setEnabled(not self.ocupado() and n>0)

    def ids_instalados(self):
        t=self.tables["inventario"]
        return [ident for i,ident in self.vinculos.items() if t.item(i,0) and t.item(i,0).checkState()==Qt.Checked]
    def alvos_selecionados(self):
        """Retorna registros elegíveis marcados, inclusive fora do filtro atual."""
        t=self.tables["inventario"]
        return [alvo for i,alvo in self.alvos.items() if t.item(i,0) and t.item(i,0).checkState()==Qt.Checked]
    def marcar_visiveis(self):
        if self.tabs.currentIndex()!=0:return super().marcar_visiveis()
        if self.ocupado():return
        t=self.tables["inventario"]
        with QSignalBlocker(t):
            for i in self.alvos:
                if not t.isRowHidden(i):t.item(i,0).setCheckState(Qt.Checked)
        self.estado_selecao()
    def limpar_selecao(self):
        if self.tabs.currentIndex()!=0:return super().limpar_selecao()
        if self.ocupado():return
        t=self.tables["inventario"]
        with QSignalBlocker(t):
            for i in self.alvos:t.item(i,0).setCheckState(Qt.Unchecked)
        self.estado_selecao()
    def desinstalar_instalados(self):
        self.abrir_desinstalacao(self.alvos_selecionados())
    def abrir_desinstalacao(self,alvos):
        """Uma revisão para a ação individual ou lote; atualiza as fontes após a operação."""
        if self.ocupado() or not alvos:return
        dlg=JanelaDesinstalacao(self,alvos);dlg.exec();alterado=dlg.alterado;dlg.deleteLater()
        if alterado:self.load("inventario")
    def acao(self,*args,**kwargs):
        if not self.ocupado():super().acao(*args,**kwargs)
    def abrir_pasta(self,local):
        """Abre somente diretórios locais existentes, nunca comandos do Registro."""
        p=Path(local)
        if p.is_absolute() and not str(p).startswith("\\\\") and p.is_dir():QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))

    def limpar_widgets_acoes(self):
        """Oculta widgets antigos imediatamente; Qt os destrói em evento posterior."""
        t=self.tables["inventario"]
        for i in range(t.rowCount()):
            antigo=t.cellWidget(i,6)
            if antigo is not None:
                antigo.hide();t.removeCellWidget(i,6)

    def reconstruir_acoes(self):
        if not hasattr(self,"vinculos"):return
        t=self.tables["inventario"]
        nomes=[(t.item(i,0).data(Qt.UserRole+1) or t.item(i,0).text(),t.item(i,1).text()) for i in range(t.rowCount())]
        marcados={t.item(i,0).data(Qt.UserRole+2) for i in range(t.rowCount()) if t.item(i,0).checkState()==Qt.Checked}
        self.alvos={}
        def fmt(v):return str(v) if v not in (None,"") else "Não informado"
        registros=defaultdict(list)
        for r in self.registros:
            chave=tuple(fmt(v) for v in (r.get("DisplayName"),r.get("DisplayVersion"),r.get("Publisher"),formatar_tamanho(r.get("EstimatedSize")),formatar_data(r.get("InstallDate")),r.get("InstallLocation")))
            registros[chave].append(r)
        self.vinculos=vinculos_exatos(nomes,self.identidades.get("list",{}))
        upgrades=vinculos_exatos(nomes,self.identidades.get("upgrade",{}))
        self.atualizaveis={i:k for i,k in upgrades.items() if self.vinculos.get(i)==k}
        self.limpar_widgets_acoes()
        with QSignalBlocker(t):
            for i in range(t.rowCount()):
                item=t.item(i,0);ident=self.vinculos.get(i);up=self.atualizaveis.get(i)
                nome=nomes[i][0];fabricante=t.item(i,2).text()
                item.setData(Qt.UserRole+1,nome)
                item.setText(nome+("\n"+fabricante if fabricante!="Não informado" else ""))
                t.item(i,6).setText("")
                t.item(i,6).setToolTip("")
                item.setData(Qt.UserRole,ident)
                matches=registros.get((nome,*(t.item(i,j).text() for j in range(1,6))),[])
                alvo=None
                if len(matches)==1 and matches[0].get("PSPath") and (ident or comando(matches[0])):
                    alvo=(matches[0],self.identidades.get("list",{}).get(ident));self.alvos[i]=alvo
                key=alvo[0]["PSPath"] if alvo else None
                item.setData(Qt.UserRole+2,key)
                if alvo:item.setFlags(item.flags()|Qt.ItemIsUserCheckable);item.setCheckState(Qt.Checked if key in marcados else Qt.Unchecked)
                else:item.setData(Qt.CheckStateRole,None);item.setFlags(item.flags()&~Qt.ItemIsUserCheckable)
                item.setToolTip(item.text()+"\n"+(ident or ("Desinstalador registrado no Windows" if alvo else "Comando não confirmado; use o desinstalador clássico.")))
                local=t.item(i,5).text()
                w=QWidget();l=QHBoxLayout(w);l.setContentsMargins(2,0,2,0);l.setSpacing(3)
                for titulo,ico,fn,ok,estilo in (
                    ("Atualizar","refresh",lambda x=up:self.acao("upgrade",ids_explicitos=[x]),bool(up),"blue"),
                    ("Abrir pasta","file",lambda x=local:self.abrir_pasta(x),local!="Não informado",""),
                    ("Desinstalar","clean",lambda x=alvo:self.abrir_desinstalacao([x] if x else []),bool(alvo),"danger")):
                    b=button("",fn,ico,estilo);b.setFixedWidth(40);b.setToolTip(titulo);b.setAccessibleName(titulo);b.setEnabled(ok and not self.ocupado());l.addWidget(b)
                t.setCellWidget(i,6,w)
        t.setColumnWidth(6,146);t.setColumnWidth(3,104);t.setColumnWidth(4,116)
        self.filtrar()

    def ordenar(self,*_):
        if self.ocupado():return
        t=self.tables["inventario"]
        # A identidade acompanha o item; recompõe vínculos após a ordenação.
        idx=self.ordem.currentIndex()
        t.sortItems(1 if idx==2 else 0,Qt.DescendingOrder if idx==1 else Qt.AscendingOrder)
        self.vinculos={i:t.item(i,0).data(Qt.UserRole) for i in range(t.rowCount()) if t.item(i,0).data(Qt.UserRole)}
        self.reconstruir_acoes()

    def filtrar(self,*args):
        super().filtrar(*args)
        if not hasattr(self,"filtro"):return
        t=self.tables["inventario"];f=self.filtro.currentIndex()
        if f:
            ids=self.vinculos if f==1 else self.atualizaveis
            for i in range(t.rowCount()):t.setRowHidden(i,t.isRowHidden(i) or i not in ids)
        self.estado_selecao()

    def reflow(self,largura):
        """Em telas compactas, preserva ações e versão; dados completos nos tooltips."""
        t=self.tables["inventario"]
        for c in (3,4):t.setColumnHidden(c,largura<810)
        self.ordem.setVisible(largura>=810 and self.tabs.currentIndex()==0)
        self.filtro.setMaximumWidth(200 if largura>=810 else 150)

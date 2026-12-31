"""Gerenciamento de aplicativos com inventário e ações WinGet por identificador exato."""
from PySide6.QtCore import Qt,QSize,QSignalBlocker,Signal
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QTableWidget,QTableWidgetItem,
    QAbstractItemView,QHeaderView,QTabWidget,QLineEdit,QWidget,QFileIconProvider,QGridLayout)
from componentes import button,label,box,painel,icone,RotuloElidido,barra_progresso,IconeLabel,colunas_legiveis
from tema import estado_visual
import re
from datetime import datetime
from threading import Event
from selecao import icones_locais,icone_pacote,normalizar
from desempenho import Tarefa
from manutencao import programas
from sistema import package_rows,package_batch,executar_fila,launch
from residuos import desinstalar, analisar_detalhado, PreviaResiduos, remover
from visual import confirmar,resultado

def formatar_tamanho(valor):
    """Tamanho estimado pelo Registro em KiB, sem inventar valores desconhecidos."""
    if type(valor) not in (int,float) or not 0<valor<float("inf"):return None
    return f"{valor/1024:.1f} MiB" if valor<1024**2 else f"{valor/1024**2:.2f} GiB"

def formatar_data(valor):
    """Exibe datas do Registro somente se válidas; mantém ausência explícita."""
    try:return datetime.strptime(str(valor),"%Y%m%d").strftime("%d/%m/%Y") if len(str(valor))==8 else None
    except ValueError:return None

def linha_inventario(r):
    """Representação compartilhada do Registro, sem alterar a identidade original."""
    return (r.get("DisplayName"),r.get("DisplayVersion"),r.get("Publisher"),
            formatar_tamanho(r.get("EstimatedSize")),formatar_data(r.get("InstallDate")),r.get("InstallLocation"))

def resumo_espaco(r):
    """Evita somar duplicatas visuais e distingue tamanho desconhecido."""
    conhecidos={(x.get("DisplayName"),x.get("DisplayVersion"),x.get("Publisher"),x.get("EstimatedSize"),x.get("InstallDate"),x.get("InstallLocation")) for x in r}
    tamanhos=[x[3] for x in conhecidos if type(x[3]) in (int,float) and 0<x[3]<float("inf")]
    return ("≥ " if len(tamanhos)<len(conhecidos) else "")+(formatar_tamanho(sum(tamanhos)) or "—") if tamanhos else "—"

def consultar(modo,carregar_icones=False):
    """Consulta independente e coleta opcional dos caminhos de ícones fora da UI."""
    rows=programas() if modo=="inventario" else package_rows(modo,timeout=60)
    return rows,icones_locais() if carregar_icones else None

def identidades_win_get(rows):
    """Recusa IDs inválidos e IDs repetidos com versões/dados divergentes.

    O identificador e os campos consultados são conferidos novamente antes da ação.
    """
    found={};ambiguos=set()
    for row in rows:
        if len(row)<3 or not isinstance(row[1],str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*",row[1]):continue
        ident=row[1].casefold();dados=tuple(row)
        if ident in found and found[ident]!=dados:ambiguos.add(ident)
        else:found[ident]=dados
    return {v[1]:v for k,v in found.items() if k not in ambiguos}


class TelaProgramas(QDialog):
    """Inventário independente do WinGet; falha do catálogo não apaga dados do Registro."""
    progresso_lote=Signal(int,int,str)
    def __init__(self,parent,integrado=False):
        super().__init__(parent);self.integrado=integrado
        if integrado:self.owner=parent
        self.setWindowTitle("Gerenciar aplicativos");self.resize(1040,590)
        self.job=None;self.depois=None;self.locais=None;self.provider=QFileIconProvider();self.primeira=True
        self.falhas={};self.identidades={};self.cancelamento=None
        self.progresso_lote.connect(self.mostrar_progresso,Qt.QueuedConnection)
        l=QVBoxLayout(self);l.setContentsMargins(0,0,0,0) if integrado else l.setContentsMargins(18,16,18,16)
        cabecalho=box(l) if integrado else l
        if integrado:cabecalho.parentWidget().setProperty("cabProgramas",True)
        if integrado:
            cabecalho.setContentsMargins(10,5,10,5)
            descricao=label("Gerencie, atualize, desinstale e revise resíduos.","sub");descricao.setWordWrap(True);cabecalho.addWidget(descricao)
        else:
            painel(cabecalho,"Gerenciar aplicativos","Consulte, atualize ou desinstale seus programas.","package")
        resumo=QHBoxLayout();l.addLayout(resumo);self.resumos={}
        for modo,titulo in ((("inventario","Aplicativos instalados"),("upgrade","Atualizações disponíveis"),("espaco","Espaço estimado"),("residuos","Resíduos encontrados")) if integrado else (("inventario","Instalados • Registro"),("upgrade","Atualizações identificadas"),("list","Registros • WinGet"))):
            c=box(resumo,weight=1);c.setContentsMargins(12,8,12,8);c.setSpacing(2)
            numero=label("—","metric");self.resumos[modo]=numero
            if integrado:
                linha=QHBoxLayout();linha.setSpacing(6);c.addLayout(linha)
                marca=IconeLabel({"inventario":"package","upgrade":"refresh","espaco":"disk","residuos":"clean"}[modo],29,"actionIcon",42,acento={"inventario":"azul","upgrade":"violeta","espaco":"verde","residuos":"ambar"}[modo])
                linha.addWidget(marca);dados=QVBoxLayout();dados.setSpacing(2);linha.addLayout(dados,1);dados.addWidget(numero)
            else:c.addWidget(numero);dados=c
            rotulo=label(titulo,"sub");rotulo.setWordWrap(True);dados.addWidget(rotulo)
            if integrado:
                acento={"inventario":"azul","upgrade":"violeta","espaco":"verde","residuos":"ambar"}[modo]
                c.parentWidget().setProperty("acentoProgramas",acento);numero.setProperty("acentoProgramas",acento)
                numero.setToolTip({"inventario":"Registros de instalação do Windows","upgrade":"Atualizações identificadas pelo WinGet","espaco":"Soma estimada informada pelo Registro; pode ser parcial","residuos":"Tamanho identificado na última análise de resíduos"}[modo])
        topo=QHBoxLayout();l.addLayout(topo);self.filtros_layout=topo
        self.search=QLineEdit();self.search.setPlaceholderText("Pesquisar nome, versão ou fabricante…");self.search.setClearButtonEnabled(True);topo.addWidget(self.search,1)
        self.abrir_nativos=button("Aplicativos nativos",self.nativos,"package");topo.addWidget(self.abrir_nativos)
        self.selecionar=button("Marcar visíveis",self.marcar_visiveis);topo.addWidget(self.selecionar)
        self.limpar=button("Limpar seleção",self.limpar_selecao);topo.addWidget(self.limpar)
        area=QHBoxLayout();l.addLayout(area,1)
        self.tabs=QTabWidget();area.addWidget(self.tabs,3)
        card=box(area,weight=2);card.setContentsMargins(14,12,14,12)
        if integrado:card.parentWidget().hide()
        card.addWidget(label("Detalhes do aplicativo","section"))
        cab=QHBoxLayout();card.addLayout(cab)
        self.detalhe_icone=label("");self.detalhe_icone.setFixedSize(40,40);cab.addWidget(self.detalhe_icone)
        self.detalhe_nome=label("Nenhum aplicativo selecionado","heading");self.detalhe_nome.setWordWrap(True);cab.addWidget(self.detalhe_nome,1)
        self.detalhes=label("Selecione uma linha para consultar seus dados.","sub")
        self.detalhes.setWordWrap(True);card.addWidget(self.detalhes)
        self.detalhe_campos=QGridLayout();self.detalhe_campos.setSpacing(8);card.addLayout(self.detalhe_campos)
        self.campos=[]
        for i in range(5):
            campo=label("","sub");campo.setWordWrap(True)
            valor=RotuloElidido("","");self.detalhe_campos.addWidget(campo,i,0);self.detalhe_campos.addWidget(valor,i,1)
            self.campos.append((campo,valor))
        self.detalhe_campos.setColumnStretch(1,1)
        card.addStretch()
        self.tables={}
        for mode,title,cols in (
            ("inventario","Informações",("Aplicativo","Versão","Fabricante","Tamanho","Instalado em","Local")),
            ("upgrade","Atualizações",("Aplicativo","Identificador","Instalada","Disponível","Origem")),
            ("list","Desinstalação",("Aplicativo","Identificador","Versão","Origem"))):
            p=QWidget();v=QVBoxLayout(p);t=QTableWidget(0,len(cols));t.setHorizontalHeaderLabels(cols)
            t.setEditTriggers(QAbstractItemView.NoEditTriggers);t.setSelectionBehavior(QAbstractItemView.SelectRows)
            t.setSelectionMode(QAbstractItemView.SingleSelection);t.setAlternatingRowColors(True);t.verticalHeader().hide()
            t.setIconSize(QSize(28,28));t.verticalHeader().setDefaultSectionSize(42)
            t.setShowGrid(False);t.setWordWrap(False)
            t.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
            t.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            # O painel lateral mantém todos os detalhes, sem colunas enormes.
            visiveis=({"inventario":(0,1,3,4),"upgrade":(0,2,3),"list":(0,2)} if integrado else {"inventario":(0,1),"upgrade":(0,2,3),"list":(0,2)})[mode]
            for j in range(len(cols)):t.setColumnHidden(j,j not in visiveis)
            v.setContentsMargins(6,6,6,6);v.addWidget(t);self.tables[mode]=t
            self.tabs.addTab(p,"Programas instalados" if integrado and mode=="inventario" else title)
            t.itemSelectionChanged.connect(self.detalhar)
            t.itemChanged.connect(self.estado_selecao)
        self.search.textChanged.connect(self.filtrar)
        self.tabs.currentChanged.connect(self.aba)
        self.status=label("Consulte o inventário ou o WinGet para começar.","sub");self.status.setWordWrap(True);l.addWidget(self.status)
        self.progresso=barra_progresso();self.progresso.setRange(0,0);self.progresso.setTextVisible(False);self.progresso.hide()
        progress_row=QHBoxLayout();l.addLayout(progress_row);progress_row.addWidget(self.progresso,1)
        self.interromper=button("Parar após o atual",self.parar_lote);progress_row.addWidget(self.interromper);self.interromper.hide()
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
        if integrado:
            # A aba WinGet mantém todas as identidades confirmadas, independente do Registro.
            self.resumos["list"]=label("—","metric");self.resumos["list"].setParent(self);self.resumos["list"].hide()
            self.close_button.hide();self.abrir_nativos.hide()

    def aba(self,*_):
        """Exibe apenas ações da aba; a consulta inicial ocorre em segundo plano."""
        mode=list(self.tables)[self.tabs.currentIndex()]
        visiveis={"inventario":(0,6,7),"upgrade":(1,3,4,6),"list":(2,5,6,7)}[mode]
        for i,b in enumerate(self.controls):b.setVisible(i in visiveis)
        self.selecionar.setVisible(mode!="inventario");self.limpar.setVisible(mode!="inventario")
        self.detalhar();self.estado_selecao();self.atualizar_status()
        if not self.primeira and not self.job and mode in ("inventario","list") and mode not in self.carregadas and mode not in self.falhas:
            self.load(mode)

    def showEvent(self,event):
        super().showEvent(event)
        if self.primeira:
            self.primeira=False;self.load("inventario")
    def detalhar(self,*_):
        """Mostra detalhes da linha selecionada; nunca executa comandos."""
        mode=list(self.tables)[self.tabs.currentIndex()]
        t=self.tables[mode];i=t.currentRow()
        valido=i>=0 and not t.isRowHidden(i) and bool(t.selectedItems())
        self.detalhe_nome.setText(t.item(i,0).text() if valido else "Nenhum aplicativo selecionado")
        self.detalhe_icone.setPixmap(t.item(i,0).icon().pixmap(40,40) if valido else icone("package").pixmap(40,40))
        self.detalhes.setText(("Inventário do Registro" if mode=="inventario" else "Pacote identificado pelo WinGet") if valido else "Selecione uma linha para consultar seus dados.")
        campos=[(t.horizontalHeaderItem(j).text(),t.item(i,j).text()) for j in range(1,t.columnCount()) if valido and t.item(i,j)]
        for idx,(campo,valor) in enumerate(self.campos):
            visivel=idx<len(campos)
            campo.setVisible(visivel);valor.setVisible(visivel)
            if visivel:campo.setText(campos[idx][0]);valor.setText(campos[idx][1])

    def nativos(self):
        """Reutiliza o mesmo painel, sem consultar nem desinstalar em duplicidade."""
        if self.job:return
        from apps_nativos import TelaAppsNativos
        dlg=TelaAppsNativos(self);dlg.exec();dlg.deleteLater()

    def marcar_visiveis(self):
        """Marca somente pacotes elegíveis no filtro; seleções ocultas são mantidas."""
        if self.job:return
        mode=list(self.tables)[self.tabs.currentIndex()];t=self.tables[mode]
        if mode=="inventario":return
        with QSignalBlocker(t):
            for i in range(t.rowCount()):
                it=t.item(i,0)
                if not t.isRowHidden(i) and it.flags()&Qt.ItemIsUserCheckable:it.setCheckState(Qt.Checked)
        self.estado_selecao()

    def limpar_selecao(self):
        """Limpa a seleção apenas da aba atual."""
        mode=list(self.tables)[self.tabs.currentIndex()];t=self.tables[mode]
        if self.job or mode=="inventario":return
        with QSignalBlocker(t):
            for i in range(t.rowCount()):
                it=t.item(i,0)
                if it.flags()&Qt.ItemIsUserCheckable:it.setCheckState(Qt.Unchecked)
        self.estado_selecao()

    def atualizar_status(self):
        """Distingue consulta ausente, erro e zero registros; não presume atualização."""
        if self.job:return
        mode=list(self.tables)[self.tabs.currentIndex()];t=self.tables[mode]
        if mode in self.falhas:
            self.status.setText(self.falhas[mode]);estado_visual(self.status,"aviso");return
        if mode not in self.carregadas:
            self.status.setText("Clique em Verificar atualizações para consultar o WinGet." if mode=="upgrade" else "Inventário ainda não consultado.")
        else:
            visiveis=sum(not t.isRowHidden(i) for i in range(t.rowCount()))
            selecionados=self.marcados(mode) if mode!="inventario" else []
            ocultos=sum(t.isRowHidden(i) and t.item(i,0).checkState()==Qt.Checked for i in range(t.rowCount())) if selecionados else 0
            bloqueados=t.rowCount()-len(self.identidades.get(mode,{})) if mode!="inventario" else 0
            self.status.setText(f"{visiveis} de {t.rowCount()} registros"+(f" • {len(selecionados)} selecionado(s)"+(f" ({ocultos} fora do filtro)" if ocultos else "") if mode!="inventario" else " • tamanhos informados pelo Registro")+(f" • {bloqueados} sem identificação inequívoca" if bloqueados else ""))
        estado_visual(self.status,"neutro")

    def marcados(self,mode):
        """Seleção explícita, independente da linha de detalhes e da pesquisa."""
        t=self.tables[mode]
        return list(dict.fromkeys(t.item(i,1).text() for i in range(t.rowCount())
            if t.item(i,0) and t.item(i,1) and t.item(i,0).flags()&Qt.ItemIsUserCheckable and t.item(i,0).checkState()==Qt.Checked))

    def estado_selecao(self,*_):
        if not hasattr(self,"controls"):return
        for mode,idx,nome in (("upgrade",3,"Atualizar selecionados"),("list",5,"Desinstalar selecionados")):
            n=len(self.marcados(mode));b=self.controls[idx]
            b.setText(f"{nome} ({n})");b.setEnabled(not self.job and n>0)
        self.controls[4].setEnabled(not self.job and bool(self.identidades.get("upgrade")))
        mode=list(self.tables)[self.tabs.currentIndex()];t=self.tables[mode]
        self.selecionar.setEnabled(not self.job and mode!="inventario" and any(not t.isRowHidden(i) and t.item(i,0).flags()&Qt.ItemIsUserCheckable and t.item(i,0).checkState()!=Qt.Checked for i in range(t.rowCount())))
        self.limpar.setEnabled(not self.job and mode!="inventario" and bool(self.marcados(mode)))
        self.atualizar_status()

    def load(self,mode):
        if self.job:return
        with QSignalBlocker(self.tabs):self.tabs.setCurrentIndex(list(self.tables).index(mode))
        self.executar(lambda:consultar(mode,self.locais is None),mode)
    def executar(self,fn,mode):
        if self.job:return
        self.mode=mode;self.job=Tarefa(fn,self);self.status.setText("Em andamento…");estado_visual(self.status,"info")
        self.progresso.setRange(0,0);self.progresso.setTextVisible(False);self.progresso.show()
        self.tabs.setEnabled(False);self.selecionar.setEnabled(False);self.limpar.setEnabled(False);self.abrir_nativos.setEnabled(False)
        self.interromper.setVisible(mode=="acao" and self.cancelamento is not None);self.interromper.setEnabled(True)
        for b in (*self.controls,self.close_button):b.setEnabled(False)
        self.job.resultado.connect(self.receber);self.job.finished.connect(self.fim);self.job.start()
    def mostrar_progresso(self,indice,total,pacote):
        """O contador representa itens efetivamente processados pelo lote."""
        if not self.job or self.mode!="acao":return
        self.progresso.setRange(0,total);self.progresso.setValue(indice)
        if self.cancelamento is not None and self.cancelamento.is_set():
            self.status.setText("Interrupção solicitada; aguarde o instalador atual.")
        else:self.status.setText(f"Pacote {indice+1} de {total} • {pacote} ({indice} processado(s))")

    def parar_lote(self):
        """Cancela somente os próximos itens; o instalador em curso não é terminado."""
        if self.cancelamento is not None:
            self.cancelamento.set();self.interromper.setEnabled(False)
            self.status.setText("Interrupção solicitada; aguarde o instalador atual.")

    def receber(self,r):
        if isinstance(r,Exception):
            if self.mode in self.tables:
                # Uma falha não elimina inventários independentes, mas impede ações sobre leitura antiga.
                self.tables[self.mode].setRowCount(0);self.carregadas.discard(self.mode)
                self.identidades.pop(self.mode,None);self.resumos[self.mode].setText("—")
                if self.integrado and self.mode=="inventario":self.resumos["espaco"].setText("—")
                self.falhas[self.mode]="Consulta indisponível: "+(str(r).splitlines() or [type(r).__name__])[0][:220]
                self.status.setToolTip(str(r));self.detalhar();self.estado_selecao()
            else:
                if self.mode=="acao":
                    for numero in self.resumos.values():numero.setText("—")
                    for modo,t in self.tables.items():
                        t.setRowCount(0);self.resumos[modo].setText("—")
                    self.carregadas.clear();self.identidades.clear();self.falhas.clear()
                    self.falhas[list(self.tables)[self.tabs.currentIndex()]]="Operação interrompida. Atualize a lista antes de continuar."
                self.status.setText("Não foi possível concluir.");resultado(self,"Gerenciar aplicativos","Erro","Confira os detalhes.",str(r))
            return
        if self.mode=="residuos":
            itens,evidencias,*tamanhos=r
            dlg=PreviaResiduos(self,itens,evidencias,tamanhos[0] if tamanhos else None)
            escolhidos=dlg.selecionados() if dlg.exec() else []
            identidades=dlg.identidades;dlg.deleteLater()
            if escolhidos and confirmar(self,"Mover os resíduos selecionados para a Lixeira?\n\n"+"\n".join(str(p) for _,p in escolhidos),"Mover para a Lixeira"):
                # Agenda a ação somente quando o worker atual emitir finished.
                fn=lambda:remover(escolhidos,identidades)
                if self.job:self.depois=(fn,"acao")
                else:self.executar(fn,"acao")
            return
        if self.mode=="acao":
            state,msg=r;self.status.setText(state)
            # As versões e identificadores anteriores podem estar obsoletos.
            for table in self.tables.values():table.setRowCount(0)
            self.carregadas.clear();self.identidades.clear();self.falhas.clear()
            for numero in self.resumos.values():numero.setText("—")
            resumo=msg.split("\n\n",1)[0]
            if len(resumo)>350 or resumo.count("\n")>5:resumo="Confira o resultado individual de cada pacote nos detalhes."
            resultado(self,"Gerenciar aplicativos",state,resumo,msg)
            modo=list(self.tables)[self.tabs.currentIndex()]
            self.locais=None;self.cancelamento=None;fn=lambda:consultar(modo,True)
            # O sinal finished pode chegar durante o diálogo modal de resultado.
            if self.job:self.depois=(fn,modo)
            else:self.executar(fn,modo)
            return
        t=self.tables[self.mode]
        if isinstance(r,tuple):
            r,locais=r
            if locais is not None:self.locais=locais
        if self.mode=="inventario":
            if self.integrado:self.resumos["espaco"].setText(resumo_espaco(r))
            r=[linha_inventario(x) for x in r]
        # Não colapsa registros de inventário distintos (x86/x64), mas remove
        # duplicatas visualmente idênticas; IDs WinGet iguais são executados uma vez.
        r=list(dict.fromkeys(tuple(v) for v in r))
        self.falhas.pop(self.mode,None)
        elegiveis=identidades_win_get(r) if self.mode!="inventario" else {}
        self.identidades[self.mode]=elegiveis
        t.blockSignals(True);t.clearSelection();t.setRowCount(len(r))
        if self.locais is None:self.locais={}
        for i,values in enumerate(r):
            for j in range(t.columnCount()):
                value=str(values[j]) if j<len(values) and values[j] not in (None,"") else "Não informado"
                item=QTableWidgetItem(value);item.setToolTip(value)
                if j==0:item.setIcon(icone_pacote(value,str(values[1]) if len(values)>1 else value,self.locais,self.provider))
                if j==0 and self.mode in ("upgrade","list"):
                    if len(values)>1 and values[1] in elegiveis:
                        item.setFlags(item.flags()|Qt.ItemIsUserCheckable);item.setCheckState(Qt.Unchecked)
                    else:
                        item.setFlags(item.flags()&~Qt.ItemIsUserCheckable)
                        item.setToolTip(value+" • Identificador ambíguo ou inválido; use o desinstalador oficial.")
                t.setItem(i,j,item)
        colunas_legiveis(t,0,{1:118,2:118,3:110,4:150})
        if self.integrado and self.mode=="inventario" and t.columnCount()==7:
            t.horizontalHeader().setSectionResizeMode(6,QHeaderView.Fixed);t.setColumnWidth(6,146)
        t.blockSignals(False)
        self.carregadas.add(self.mode);self.resumos[self.mode].setText(str(len(r)));self.status.setToolTip("");self.filtrar();self.detalhar();self.estado_selecao()
    def filtrar(self,*_):
        q=normalizar(self.search.text())
        for t in self.tables.values():
            for i in range(t.rowCount()):
                t.setRowHidden(i,not any(q in normalizar(t.item(i,j).text()) for j in range(t.columnCount())))
        self.detalhar();self.estado_selecao()
    def acao(self,mode,todos=False,ids_explicitos=None):
        """Revisa IDs selecionados, inclusive os vinculados inequivocamente pelo painel."""
        t=self.tables[mode]
        if self.job or (ids_explicitos is None and self.tabs.currentIndex()!=list(self.tables).index(mode)):return
        ids=list(self.identidades.get(mode,{})) if todos else self.marcados(mode) if ids_explicitos is None else list(dict.fromkeys(ids_explicitos))
        if any(i not in self.identidades.get(mode,{}) for i in ids):return
        esperados={i:self.identidades[mode][i] for i in ids}
        if not ids:return
        verbo="Atualizar" if mode=="upgrade" else "Desinstalar"
        if not confirmar(self,verbo+(" todos os pacotes identificados sem ambiguidade (inclusive fora do filtro)?" if todos else " os pacotes selecionados?")+"\n\n"+"\n".join(ids),verbo):return
        cancelar=Event();self.cancelamento=cancelar
        def executar():
            # Reconsulta antes da alteração: evita usar pacote que deixou de estar elegível.
            atuais=identidades_win_get(package_rows(mode,timeout=60))
            if any(i not in atuais or atuais[i][1:]!=esperados[i][1:] for i in ids):raise RuntimeError("A lista ou versão dos pacotes mudou. Consulte novamente.")
            return package_batch("upgrade",ids,cancelar,self.progresso_lote.emit) if mode=="upgrade" else executar_fila(ids,desinstalar,cancelar,self.progresso_lote.emit)
        self.executar(executar,"acao")
    def classico(self):
        if not self.job:
            try:launch("appwiz.cpl")
            except Exception as err:resultado(self,"Gerenciar aplicativos","Erro",str(err))
    def fim(self):
        self.job.deleteLater();self.job=None;self.cancelamento=None;self.tabs.setEnabled(True);self.progresso.hide();self.interromper.hide();self.abrir_nativos.setEnabled(True)
        for b in (*self.controls,self.close_button):b.setEnabled(True)
        self.estado_selecao();self.detalhar()
        if self.depois:
            fn,mode=self.depois;self.depois=None;self.executar(fn,mode)
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)

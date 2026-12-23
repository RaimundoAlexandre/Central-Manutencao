"""Seleção de armazenamento para análise somente leitura, sem varredura ao abrir."""
import os
import psutil
from consultas_windows import consultar
from componentes import painel, cartao_grade, label, button, Job, barra_progresso
from consulta_componentes import resumo_cards,mostrar_resumo
from consultas_windows import formatar
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QScrollArea,QWidget,
    QGridLayout,QRadioButton,QButtonGroup,QProgressBar,QFileDialog,QSpinBox,QCheckBox)


def unidades():
    """Enumera montagens acessíveis; informação de mídia é opcional e não inferida."""
    try:info={str(d["DriveLetter"]).upper()+":":d for d in consultar("Otimizar discos")}
    except Exception:info={}
    items=[];vistos=set()
    for p in psutil.disk_partitions(all=False):
        if "remote" in p.opts.lower().split(","):continue
        chave=os.path.normcase(os.path.normpath(p.mountpoint))
        if chave in vistos:continue
        if os.name=="nt":
            import ctypes
            # Não consulta capacidade de compartilhamentos, CD ou montagem desconhecida.
            if ctypes.windll.kernel32.GetDriveTypeW(p.mountpoint) not in (2,3):continue
        vistos.add(chave)
        try:u=psutil.disk_usage(p.mountpoint)
        except OSError:continue
        d=info.get(os.path.splitdrive(p.mountpoint)[0].upper(),{})
        items.append((p.mountpoint,d.get("FileSystemLabel") or "Unidade",(str(d.get("MediaType") or "Mídia não identificada")+" • "+(p.fstype or "Formato não informado")),u.total,u.free))
    return items


class TelaArmazenamento(QDialog):
    """Cartões de unidades dinâmicos e opções de análise em uma única janela."""
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle("Analisar armazenamento");self.resize(900,540)
        self.pasta="";self.job=None;self.first=True
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(10)
        painel(l,"Analisar armazenamento","Escolha uma unidade ou pasta para localizar arquivos grandes e duplicados.","disk")
        self.resumos=resumo_cards(l,("Volumes acessíveis","Capacidade das unidades listadas","Espaço livre nas unidades listadas"))
        scroll=QScrollArea();scroll.setWidgetResizable(True);content=QWidget();content.setObjectName("scrollBody")
        self.grid=QGridLayout(content);self.grid.setSpacing(10);scroll.setWidget(content);l.addWidget(scroll,1)
        self.group=QButtonGroup(self)
        self.group.buttonClicked.connect(self.estado)
        row=QHBoxLayout();self.folder=QRadioButton("Pasta específica");self.group.addButton(self.folder);row.addWidget(self.folder)
        row.addWidget(button("Escolher pasta",self.escolher,"file"));self.path=label("Nenhuma pasta selecionada","sub");self.path.setWordWrap(True);row.addWidget(self.path,1);l.addLayout(row)
        row=QHBoxLayout();row.addWidget(label("Arquivos grandes a partir de"));self.limite=QSpinBox();self.limite.setRange(1,1000000);self.limite.setValue(100);self.limite.setSuffix(" MiB");row.addWidget(self.limite)
        self.duplicados=QCheckBox("Procurar duplicados (mais demorado)");row.addWidget(self.duplicados);row.addStretch();l.addLayout(row)
        self.status=label("Consultando unidades…","sub");l.addWidget(self.status)
        self.progresso=barra_progresso(12,True,False);l.addWidget(self.progresso)
        row=QHBoxLayout();row.addStretch();row.addWidget(button("Cancelar",self.reject));self.iniciar=button("Iniciar análise",self.accept,"search","blue");row.addWidget(self.iniciar);l.addLayout(row);self.estado()

    def showEvent(self,event):
        super().showEvent(event)
        if self.first:
            self.first=False;self.job=Job(unidades,self);self.job.result.connect(self.receber);self.job.finished.connect(self.fim);self.job.start()

    def receber(self,result):
        """Preenche todos os volumes encontrados, sem selecionar automaticamente."""
        self.progresso.hide()
        while self.grid.count():
            item=self.grid.takeAt(0)
            if item.widget():item.widget().hide();item.widget().deleteLater()
        for b in self.group.buttons():
            if b is not self.folder:self.group.removeButton(b)
        if isinstance(result,Exception):
            mostrar_resumo(self.resumos);self.status.setText("Não foi possível consultar as unidades.");self.estado();return
        validos=[(t,f) for _,_,_,t,f in result if type(t) is int and type(f) is int and t>0 and 0<=f<=t]
        mostrar_resumo(self.resumos,(len(result),formatar("Size",sum(t for t,_ in validos)) if len(validos)==len(result) else "Parcial",formatar("Size",sum(f for _,f in validos)) if len(validos)==len(result) else "Parcial"))
        for i,(path,nome,media,total,livre) in enumerate(result):
            card=cartao_grade(self.grid,i,f"{nome} ({path})","disk")
            radio=QRadioButton("Selecionar unidade");radio.setProperty("path",path);self.group.addButton(radio);card.addWidget(radio)
            card.addWidget(label(str(media),"sub"))
            if total>0 and 0<=livre<=total:
                b=barra_progresso(18);b.setRange(0,100);b.setValue(round(100*(total-livre)/total));card.addWidget(b)
                card.addWidget(label(f"{(total-livre)/2**30:.1f} GiB usados • {livre/2**30:.1f} GiB livres","sub"))
                card.addWidget(label(f"Capacidade: {total/2**30:.1f} GiB","sub"))
        self.grid.setRowStretch((len(result)+1)//2,1);self.status.setText("Selecione uma unidade ou uma pasta local." if result else "Nenhuma unidade acessível. Você pode escolher uma pasta local.")
        self.estado()

    def fim(self):
        self.job.deleteLater();self.job=None;self.progresso.hide();self.estado()

    def escolher(self):
        """Seleciona caminho sem iniciar tarefa."""
        p=QFileDialog.getExistingDirectory(self,"Escolher pasta")
        if p:self.pasta=p;self.path.setText(p);self.folder.setChecked(True);self.estado()

    def selecao(self):
        b=self.group.checkedButton()
        return (self.pasta if b is self.folder else b.property("path") if b else "",self.limite.value(),self.duplicados.isChecked())

    def estado(self,*_):
        self.iniciar.setEnabled(bool(self.selecao()[0]) and self.job is None)

    def reject(self):
        if self.job is None:super().reject()

    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)


class TelaResultadoArmazenamento(QDialog):
    """Resultados limitados da análise; nenhuma remoção é oferecida implicitamente."""
    def __init__(self,parent,dados):
        super().__init__(parent)
        from PySide6.QtWidgets import QTabWidget,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QPlainTextEdit,QApplication
        from PySide6.QtCore import Qt
        from visual import resultado
        self.dados=dados;self.setWindowTitle("Resultado da análise");self.resize(960,550)
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(10)
        painel(l,"Análise de armazenamento","Nenhum arquivo foi alterado. Resultados limitados a 500 por categoria.","disk")
        local=label(dados["raiz"],"sub");local.setWordWrap(True);local.setTextInteractionFlags(Qt.TextSelectableByMouse);l.addWidget(local)
        cards=resumo_cards(l,("Arquivos grandes","Pastas vazias","Grupos duplicados","Itens ignorados"))
        mostrar_resumo(cards,(dados["total_grandes"],dados["total_vazias"],dados["total_repetidos"] if dados["total_repetidos"] is not None else "—",dados["ignorados"]))
        tabs=QTabWidget();l.addWidget(tabs,1)
        for titulo,colunas,linhas in (
            ("Arquivos grandes",("Arquivo","Tamanho"),[(p,formatar("Size",n)) for n,p in dados["grandes"]]),
            ("Pastas vazias",("Pasta",),[(p,) for p in dados["vazias"]]),
        ):
            t=QTableWidget(len(linhas),len(colunas));t.setHorizontalHeaderLabels(colunas);t.verticalHeader().hide()
            t.setEditTriggers(QAbstractItemView.NoEditTriggers);t.setSelectionBehavior(QAbstractItemView.SelectRows);t.setAlternatingRowColors(True);t.setShowGrid(False)
            t.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
            for i,row in enumerate(linhas):
                for j,v in enumerate(row):
                    item=QTableWidgetItem(v);item.setToolTip(v);t.setItem(i,j,item)
            tabs.addTab(t,titulo)
        duplicados=QPlainTextEdit();duplicados.setReadOnly(True)
        duplicados.setPlainText("\n\n".join(dados["repetidos"]) if dados["total_repetidos"] else "Não pesquisados." if dados["total_repetidos"] is None else "Nenhum grupo encontrado no escopo consultado.")
        tabs.addTab(duplicados,"Duplicados")
        nota=label("Cópias adicionais (tamanho lógico estimado): "+formatar("Size",dados["economia"]) if dados["economia"] is not None else "Pesquisa de duplicados não selecionada.","sub");nota.setWordWrap(True);l.addWidget(nota)
        row=QHBoxLayout();l.addLayout(row);row.addWidget(button("Copiar relatório",lambda:QApplication.clipboard().setText(dados["texto"])))
        def exportar():
            path,_=QFileDialog.getSaveFileName(self,"Exportar relatório","armazenamento.txt","Texto (*.txt)")
            if path:
                try:
                    with open(path,"w",encoding="utf-8") as f:f.write(dados["texto"])
                except OSError as e:resultado(self,"Armazenamento","Erro",str(e))
        row.addWidget(button("Exportar TXT",exportar));row.addStretch();row.addWidget(button("Fechar",self.reject))


class TelaSaudeDiscos(QDialog):
    """Consulta nativa em primeiro plano; SMART opcional somente sob solicitação."""
    def __init__(self,parent):
        super().__init__(parent)
        from PySide6.QtWidgets import QTabWidget
        self.setWindowTitle("Saúde dos discos");self.resize(960,565);self.first=True;self.job=None;self.dados={0:[],1:[]}
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(10)
        painel(l,"Saúde dos discos","Dados reportados pelo Windows e pelo controlador; não garantem ausência de falhas.","disk")
        self.tabs=QTabWidget();l.addWidget(self.tabs,1);self.grids=[];self.notas=[]
        for titulo in ("Diagnóstico do Windows","SMART avançado (opcional)"):
            page=QWidget();pg=QVBoxLayout(page);self.tabs.addTab(page,titulo)
            nota=label("Ainda não consultado.","sub");nota.setWordWrap(True);pg.addWidget(nota);self.notas.append(nota)
            scroll=QScrollArea();scroll.setWidgetResizable(True);content=QWidget();content.setObjectName("scrollBody")
            g=QGridLayout(content);scroll.setWidget(content);pg.addWidget(scroll,1);self.grids.append(g)
        self.progresso=barra_progresso(12,True,False);self.progresso.hide();l.addWidget(self.progresso)
        row=QHBoxLayout();l.addLayout(row)
        self.refresh=button("Atualizar diagnóstico",self.recarregar,"refresh","blue");row.addWidget(self.refresh)
        self.avancado=button("Consultar SMART",self.consultar_smart);row.addWidget(self.avancado)
        row.addWidget(button("Exportar TXT",self.exportar));row.addStretch();self.fechar=button("Fechar",self.reject);row.addWidget(self.fechar)

    def showEvent(self,event):
        super().showEvent(event)
        if self.first:self.first=False;self.recarregar()

    def recarregar(self):
        """Usa exclusivamente os cmdlets nativos na abertura."""
        from sistema import dados_discos,disk_cards
        self.executar(0,lambda:disk_cards(dados_discos()))

    def consultar_smart(self):
        """A ferramenta externa mantém a autorização e a revalidação existentes."""
        if self.job or getattr(self.parent(),"busy",False):return
        from ferramentas import obter
        from smart import consultar
        exe=obter(self,"smart",confirmar_execucao=True)
        if exe:self.executar(1,lambda:consultar(exe))

    def executar(self,aba,fn):
        if self.job:return
        self.aba=aba;self.tabs.setCurrentIndex(aba);self.job=Job(fn,self)
        self.notas[aba].setText("Consultando…");self.progresso.show()
        for b in (self.refresh,self.avancado,self.fechar):b.setEnabled(False)
        self.job.result.connect(self.receber_job);self.job.finished.connect(self.fim);self.job.start()

    def receber_job(self,r):
        """Entrega o resultado à thread da interface, na aba da consulta capturada."""
        self.receber(self.aba,r)

    def receber(self,aba,r):
        """Reconstrói apenas a origem consultada, sem misturar SMART e estado lógico."""
        from consulta_componentes import campos_cartao
        g=self.grids[aba]
        while g.count():
            item=g.takeAt(0)
            if item.widget():item.widget().hide();item.widget().deleteLater()
        self.dados[aba]=[] if isinstance(r,Exception) else r
        if isinstance(r,Exception):self.notas[aba].setText("Consulta indisponível: "+str(r)[:240]);return
        self.notas[aba].setText(f"{len(r)} registro(s) reportado(s)." if r else "Nenhum dado reportado por esta consulta; a saúde física permanece inconclusiva.")
        for i,(nome,campos) in enumerate(r):
            card=cartao_grade(g,i,nome,"disk")
            saude=campos.get("Saúde informada pelo Windows") or campos.get("Saúde SMART") or "Não informado"
            card.addWidget(label(saude,"success" if saude in ("Saudável","Aprovado") else "warning" if saude in ("Atenção","Com falha","ATENÇÃO — falha SMART") else "sub"))
            campos_cartao(card,campos.items())
        g.setRowStretch((len(r)+1)//2,1)

    def fim(self):
        self.job.deleteLater();self.job=None;self.progresso.hide()
        for b in (self.refresh,self.avancado,self.fechar):b.setEnabled(True)

    def exportar(self):
        """Exporta resultados revisados, sem registrar serial ou dados no histórico."""
        from visual import resultado
        texto="\n\n".join(nome+"\n"+"\n".join(f"{k}: {v}" for k,v in campos.items()) for dados in self.dados.values() for nome,campos in dados)
        if not texto:return
        path,_=QFileDialog.getSaveFileName(self,"Exportar relatório","saude-discos.txt","Texto (*.txt)")
        if path:
            try:
                with open(path,"w",encoding="utf-8") as f:f.write(texto)
            except OSError as e:resultado(self,"Saúde dos discos","Erro",str(e))

    def reject(self):
        if not self.job:super().reject()

    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)

"""Seleção de armazenamento para análise somente leitura, sem varredura ao abrir."""
import os
import psutil
from consultas_windows import volumes_locais
from componentes import painel, cartao_grade, label, button, Job, barra_progresso, box, colunas_legiveis, IconeLabel
from consulta_componentes import resumo_cards,mostrar_resumo
from consultas_windows import formatar
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QScrollArea,QWidget,
    QGridLayout,QRadioButton,QButtonGroup,QProgressBar,QFileDialog,QSpinBox,QCheckBox,QSizePolicy)
from PySide6.QtCore import Qt


def unidades():
    """Enumera montagens acessíveis; informação de mídia é opcional e não inferida."""
    try:info={str(d["DriveLetter"]).upper()+":":d for d in volumes_locais()}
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


class PainelCapacidade(QWidget):
    """Resumo de volumes locais: consulta somente leitura, com os workers existentes."""
    def __init__(self,janela):
        super().__init__(janela);self.janela=janela;self.iniciado=False
        l=QVBoxLayout(self);l.setContentsMargins(0,0,0,0);l.setSpacing(8)
        card=box(l);card.setContentsMargins(12,9,12,9)
        topo=QHBoxLayout();card.addLayout(topo)
        # O cabeçalho pode quebrar linha com fontes de acessibilidade, sem
        # impor um mínimo horizontal maior que o viewport.
        titulo=label("Capacidade de armazenamento","section");titulo.setWordWrap(True)
        titulo.setMinimumWidth(0);titulo.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        topo.addWidget(titulo,1)
        self.refresh=button("Atualizar",self.carregar,"refresh");topo.addWidget(self.refresh)
        self.info=label("Capacidade ainda não consultada.","sub");self.info.setWordWrap(True);card.addWidget(self.info)
        self.barra=barra_progresso(8,False,False);self.barra.hide();card.addWidget(self.barra)
        self.volumes=QVBoxLayout();self.volumes.setSpacing(6);card.addLayout(self.volumes)

    def carregar(self):
        """Não bloqueia a navegação nem acessa compartilhamentos de rede."""
        if not self.refresh.isEnabled():return
        self.iniciado=True;self.refresh.setEnabled(False)
        self.info.setText("Consultando unidades locais…")
        self.janela.worker(unidades,self.receber)

    def receber(self,dados):
        """Mostra somente capacidades confirmadas, sem estimar saúde ou mídia."""
        self.refresh.setEnabled(True)
        while self.volumes.count():
            item=self.volumes.takeAt(0)
            if item.widget():item.widget().hide();item.widget().deleteLater()
        if isinstance(dados,Exception) or not dados:
            self.info.setText("Nenhuma unidade acessível ou consulta indisponível.");self.barra.hide();return
        validos=[(p,n,t,f) for p,n,_,t,f in dados if type(t) is int and type(f) is int and t>0 and 0<=f<=t]
        total=sum(t for _,_,t,_ in validos);livre=sum(f for _,_,_,f in validos)
        if total:
            self.info.setText(f"{len(validos)} unidades com capacidade confirmada • {livre/2**30:.1f} GiB livres de {total/2**30:.1f} GiB"+(" • Dados parciais" if len(validos)!=len(dados) else ""))
            self.barra.setValue(round(100*(total-livre)/total));self.barra.show()
        else:
            self.info.setText("Capacidade não informada.");self.barra.hide()
        for caminho,nome,midia,t,f in dados:
            linha=box(self.volumes,True);linha.setContentsMargins(12,8,12,8);linha.setSpacing(12)
            linha.addWidget(IconeLabel("disk",28,"actionIcon",44,acento="azul"),0,Qt.AlignVCenter)
            dados_linha=QVBoxLayout();dados_linha.setSpacing(4);linha.addLayout(dados_linha,1)
            titulo=label(f"{nome} ({caminho})","section");titulo.setWordWrap(True);dados_linha.addWidget(titulo)
            tipo=label(midia,"sub");tipo.setWordWrap(True);dados_linha.addWidget(tipo)
            if type(t) is int and type(f) is int and t>0 and 0<=f<=t:
                b=barra_progresso(7,False,False);b.setValue(round(100*(t-f)/t));dados_linha.addWidget(b)
                detalhe=label(f"{(t-f)/2**30:.1f} GiB usados • {f/2**30:.1f} GiB livres • {t/2**30:.1f} GiB total","sub");detalhe.setWordWrap(True);dados_linha.addWidget(detalhe)
            else:dados_linha.addWidget(label("Capacidade não informada","sub"))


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
            colunas_legiveis(t,0,{1:130})
            tabs.addTab(t,titulo)
        from relatorios_visuais import ListaConsulta
        from apresentacao_rede import registro
        grupos=[]
        for g in dados.get("grupos_duplicados",[]):
            caminhos=g["caminhos"];quantidade=g["quantidade"]
            detalhe="\n".join(caminhos)+("\n…demais caminhos omitidos." if len(caminhos)<quantidade else "")
            grupos.append(registro((caminhos[0] if caminhos else "Caminhos omitidos",formatar("Size",g["tamanho"]),quantidade),detalhe))
        # Compatibilidade com resultados anteriores sem o campo estruturado.
        if "grupos_duplicados" not in dados:
            for g in dados["repetidos"]:
                cab,_,detalhe=g.partition("\n")
                grupos.append(registro((cab,"—","—"),detalhe))
        duplicados=ListaConsulta(("Arquivo do grupo","Tamanho por cópia","Arquivos"),grupos,0,{1:150,2:85},
            vazio="Não pesquisados." if dados["total_repetidos"] is None else "Nenhum grupo encontrado.")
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


# A ferramenta de saúde possui módulo próprio; importação histórica preservada.
from tela_saude_discos import TelaSaudeDiscos

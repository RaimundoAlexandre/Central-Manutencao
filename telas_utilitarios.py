"""Interfaces compactas dos novos utilitários; tarefas longas não bloqueiam o Qt."""
from pathlib import Path
from threading import Event
from time import monotonic
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QTabWidget,QWidget,QListWidget,
    QAbstractItemView,QComboBox,QFileDialog,QLineEdit,QSpinBox,QTableWidget,QTableWidgetItem,QHeaderView)
from componentes import painel,box,button,label,barra_progresso,Job
from visual import confirmar
from tema import estado_visual
import conversor as cv
import renomear as rn
import descoberta_rede as dr

class TarefaDialogo(QDialog):
    """Gerencia ciclo de vida do worker e impede destruição da janela durante trabalho."""
    progresso=Signal(object)
    def __init__(self,parent,titulo,sub,icone):
        super().__init__(parent);self.setWindowTitle(titulo);self.resize(900,545)
        self.l=QVBoxLayout(self);self.l.setContentsMargins(14,10,14,10);self.l.setSpacing(6)
        painel(self.l,titulo,sub,icone)
        self.job=None;self.cancelar=Event();self.r=None;self.inicio=0
        self.timer=QTimer(self);self.timer.setInterval(500);self.timer.timeout.connect(self.tempo)
        self.controles=[]
    def rodape(self,acao,fn):
        """Rodapé único: status informativo, tempo, ação e cancelamento."""
        self.status=label("Aguardando","sub");self.status.setWordWrap(True);self.l.addWidget(self.status)
        self.barra=barra_progresso(14);self.barra.hide();self.l.addWidget(self.barra)
        row=QHBoxLayout();self.rodape_l=row;self.l.addLayout(row);self.tempo_lbl=label("","sub");row.addWidget(self.tempo_lbl);row.addStretch()
        self.fechar=button("Fechar",self.reject);row.addWidget(self.fechar)
        self.parar=button("Cancelar",self.cancelar_job);self.parar.hide();row.addWidget(self.parar)
        self.iniciar=button(acao,fn,style="blue");row.addWidget(self.iniciar)
    def tempo(self):
        segundos=int(monotonic()-self.inicio);self.tempo_lbl.setText(f"{segundos//60:02d}:{segundos%60:02d}")
    def cancelar_job(self):
        self.cancelar.set();self.parar.setEnabled(False);self.status.setText("Cancelando…")
    def executar(self,fn,receber,cancelavel=True):
        """A conclusão ocorre após o thread terminar, não apenas após o sinal de resultado."""
        if self.job:return
        self.cancelar.clear();self.inicio=monotonic();self.timer.start();self.tempo_lbl.show();self.tempo()
        for w in self.controles:w.setEnabled(False)
        self.iniciar.setEnabled(False);self.fechar.setEnabled(False)
        self.parar.setVisible(cancelavel);self.parar.setEnabled(True)
        self.barra.setRange(0,0);self.barra.setTextVisible(False);self.barra.show()
        self.job=Job(fn,self);self.job.result.connect(self.guardar)
        self.job.finished.connect(lambda:self.terminar(receber));self.job.start()
    def guardar(self,r):self.r=r
    def terminar(self,receber):
        self.timer.stop();self.tempo();self.job.deleteLater();self.job=None
        self.parar.hide();self.fechar.setEnabled(True)
        for w in self.controles:w.setEnabled(True)
        self.barra.hide();self.iniciar.setEnabled(True)
        receber(self.r)
    def reject(self):
        if self.job:
            if self.parar.isVisible():self.cancelar_job()
        else:super().reject()
    def closeEvent(self,event):
        if self.job:
            event.ignore()
            if self.parar.isVisible():self.cancelar_job()
        else:super().closeEvent(event)

class ListaArquivos(QListWidget):
    """Drop exclusivamente de arquivos locais; não interpreta URLs remotas."""
    novos=Signal(object)
    def __init__(self):
        super().__init__();self.setAcceptDrops(True);self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setMinimumHeight(86)
    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls() and all(u.isLocalFile() for u in e.mimeData().urls()):e.acceptProposedAction()
        else:e.ignore()
    def dragMoveEvent(self,e):e.acceptProposedAction()
    def dropEvent(self,e):
        if self.isEnabled():
            self.novos.emit([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]);e.acceptProposedAction()
    def caminhos(self):
        return [self.item(i).text() for i in range(self.count())]
    def remover(self):
        for item in self.selectedItems():self.takeItem(self.row(item))
    def incluir(self,paths,validar=lambda p:True):
        existentes={x.casefold() for x in self.caminhos()}
        for path in paths:
            p=Path(path)
            if p.is_absolute() and not str(p).startswith('\\\\') and p.is_file() and not p.is_symlink() and validar(p) and str(p).casefold() not in existentes:
                self.addItem(str(p));existentes.add(str(p).casefold())

def tabela(headers):
    """Tabela compacta, somente leitura, com nomes precavidos contra edição."""
    t=QTableWidget(0,len(headers));t.setHorizontalHeaderLabels(headers);t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows);t.verticalHeader().hide();t.setAlternatingRowColors(True)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    return t

def linhas(t,dados):
    t.setRowCount(len(dados))
    for i,row in enumerate(dados):
        for j,v in enumerate(row):
            item=QTableWidgetItem(str(v));item.setToolTip(str(v));t.setItem(i,j,item)

class TelaConversor(TarefaDialogo):
    """Três abas, arquivos em lote, qualidade e destino; originais intocados."""
    def __init__(self,parent):
        super().__init__(parent,"Conversor de arquivos","Converta arquivos locais sem alterar os originais.","refresh")
        self.tabs=QTabWidget();self.l.addWidget(self.tabs,1);self.paginas={}
        for cat,formatos in cv.FORMATOS.items():
            page=QWidget();col=QVBoxLayout(page);col.setContentsMargins(6,4,6,4);col.setSpacing(5)
            card=box(col,weight=1);card.setContentsMargins(8,6,8,6);card.setSpacing(5)
            head=QHBoxLayout();head.addWidget(label("Arquivos para conversão • arraste e solte","section"));head.addStretch()
            count=label("0 arquivos","sub");head.addWidget(count);card.addLayout(head)
            lista=ListaArquivos();card.addWidget(lista,1);lista.setToolTip("Arraste os arquivos para a lista ou use Adicionar arquivos.")
            row=QHBoxLayout();row.addWidget(button("Adicionar arquivos",lambda c=cat:self.adicionar(c),"file"));row.addWidget(button("Remover seleção",lista.remover));row.addStretch();card.addLayout(row)
            opts=QHBoxLayout();formato=QComboBox();formato.addItems(formatos);qualidade=QComboBox();qualidade.addItems(["Alta","Equilibrada","Compacta"])
            opts.addWidget(label("Formato de saída"));opts.addWidget(formato,1);opts.addWidget(label("Qualidade"));opts.addWidget(qualidade,1);col.addLayout(opts)
            row2=QHBoxLayout();dest=QLineEdit();dest.setReadOnly(True);dest.setPlaceholderText("Mesma pasta dos arquivos originais")
            row2.addWidget(label("Destino"));row2.addWidget(dest,1);row2.addWidget(button("Escolher pasta",lambda c=cat:self.pasta(c),"file"));row2.addWidget(button("Original",dest.clear));col.addLayout(row2)
            if cat!="Imagens":
                aviso=label("FFmpeg e FFprobe portáteis necessários. Primeira faixa de áudio/vídeo; legendas não incluídas.","sub");aviso.setWordWrap(True);col.addWidget(aviso)
                row3=QHBoxLayout();row3.addWidget(button("Localizar FFmpeg / FFprobe",self.localizar));row3.addWidget(button("Download oficial",self.download));row3.addStretch();col.addLayout(row3)
                if cat=="Áudio":lista.setToolTip("Também aceita vídeos para extrair áudio.")
            else:
                aviso=label("Transparência em JPG/BMP: fundo branco. ICO: até 256 px. Imagens animadas não suportadas.","sub");aviso.setWordWrap(True);col.addWidget(aviso)
            self.paginas[cat]=(lista,formato,qualidade,dest,count)
            lista.novos.connect(lambda paths,c=cat:self.incluir(c,paths))
            lista.model().rowsInserted.connect(lambda *_args,c=cat:self.atualizar(c))
            lista.model().rowsRemoved.connect(lambda *_args,c=cat:self.atualizar(c))
            self.tabs.addTab(page,cat)
        self.controles=[self.tabs]
        self.rodape("Converter arquivos",self.converter)
        self.ultimo=None;self.ver_resultados=button("Ver resultados",self.resultados);self.ver_resultados.setEnabled(False);self.rodape_l.insertWidget(1,self.ver_resultados)
        self.tabs.currentChanged.connect(lambda _:self.atualizar(self.categoria()))
        self.progresso.connect(self.avanco);self.atualizar(self.categoria())
    def categoria(self):return self.tabs.tabText(self.tabs.currentIndex())
    def atualizar(self,cat):
        lista,_,_,_,count=self.paginas[cat];count.setText(f"{lista.count()} arquivo(s)")
        if hasattr(self,"iniciar") and self.categoria()==cat and not self.job:self.iniciar.setEnabled(lista.count()>0)
    def incluir(self,cat,paths):
        permitidos={x.lower() for x in cv.FORMATOS[cat]}
        if cat=="Áudio":permitidos.update(x.lower() for x in cv.FORMATOS["Vídeo"])
        self.paginas[cat][0].incluir(paths,lambda p:cv.extensao(p) in permitidos)
    def adicionar(self,cat):
        exts=list(cv.FORMATOS[cat])+ (["JPEG"] if cat=="Imagens" else list(cv.FORMATOS["Vídeo"]) if cat=="Áudio" else [])
        paths,_=QFileDialog.getOpenFileNames(self,"Adicionar arquivos","","Arquivos ("+" ".join("*."+e.lower() for e in exts)+")")
        self.incluir(cat,paths)
    def pasta(self,cat):
        p=QFileDialog.getExistingDirectory(self,"Pasta de destino")
        if p:self.paginas[cat][3].setText(p)
    def localizar(self):
        import ferramentas
        for k in ("ff","probe"):
            if not ferramentas.localizar(k):
                ferramentas.selecionar(self,k);return
        self.status.setText("FFmpeg e FFprobe encontrados.")
    def download(self):
        import ferramentas
        ferramentas.download(self,"ff")
    def converter(self):
        import ferramentas
        cat=self.categoria();lista,fmt,qual,dest,_=self.paginas[cat];paths=lista.caminhos()
        if not paths:return
        ff=probe=None
        if cat!="Imagens":
            ff=ferramentas.localizar("ff");probe=ferramentas.localizar("probe")
            if not ff or not probe:
                self.status.setText("Localize FFmpeg e FFprobe ou obtenha a versão portátil oficial.");return
            if not confirmar(self,"Executáveis externos com privilégios administrativos. Verifique a procedência:\n"+str(ff)+"\n"+str(probe),"Converter arquivos"):return
            if not ferramentas._valid(ff) or not ferramentas._valid(probe):return
        formato=fmt.currentText();qualidade=qual.currentIndex();pasta=dest.text() or None
        self.status.setText("Preparando conversão…");self.ver_resultados.setEnabled(False)
        self.executar(lambda:cv.converter_lote(paths,pasta,cat,formato,qualidade,self.cancelar,
            lambda *r:self.progresso.emit(r),ff,probe),self.receber)
    def avanco(self,r):
        i,n,nome,pct=r;self.status.setText(f"{min(i+1,n)}/{n} • {nome}")
        self.barra.setRange(0,0 if pct is None else 100);self.barra.setTextVisible(pct is not None)
        if pct is not None:self.barra.setValue(pct)
    def receber(self,r):
        self.atualizar(self.categoria())
        if isinstance(r,Exception):self.status.setText(str(r));estado_visual(self.status,"erro");return
        ok=sum(1 for _,d,e in r if d and not e);falhas=[f"{Path(p).name}: {e}" for p,d,e in r if e]
        total=self.paginas[self.categoria()][0].count()
        txt=f"{ok}/{total} arquivo(s) convertido(s) • {len(falhas)} falha(s)"
        if self.cancelar.is_set():txt+=" • Cancelado"
        self.status.setText(txt);estado_visual(self.status,"sucesso" if ok==total else "aviso")
        self.ultimo=("Concluído" if ok==total else "Parcial",txt,
                      "\n".join([f"{Path(p).name} → {d}" for p,d,e in r if d]+falhas))
        self.ver_resultados.setEnabled(True)
    def resultados(self):
        """Detalhes somente quando o usuário pede; resumo permanece na janela."""
        if self.ultimo:
            from visual import resultado
            resultado(self,"Conversor de arquivos",*self.ultimo)


class TelaRenomear(TarefaDialogo):
    """Prévia lado a lado e revisão antes da alteração; desfazer somente o último lote."""
    def __init__(self,parent):
        super().__init__(parent,"Renomear arquivos em lote","Revise os nomes antes de aplicar. As extensões serão mantidas.","file")
        self.lista=ListaArquivos();self.lista.novos.connect(self.incluir)
        row=QHBoxLayout();self.l.addLayout(row,1);left=box(row,weight=1);right=box(row,weight=2)
        left.addWidget(label("Arquivos","section"));left.addWidget(self.lista,1)
        left.addWidget(button("Adicionar arquivos",self.adicionar,"file"));left.addWidget(button("Remover seleção",self.lista.remover))
        right.addWidget(label("Prévia","section"));self.prev=tabela(["Original","Novo nome"]);right.addWidget(self.prev,1)
        opts=box(self.l);r=QHBoxLayout();opts.addLayout(r);r.addWidget(label("Modo"))
        self.modo=QComboBox();self.modo.addItems(["Prefixo","Sufixo","Substituir","Numeração","Maiúsculas","Minúsculas"]);r.addWidget(self.modo,1)
        self.a=QLineEdit();self.a.setPlaceholderText("Texto");r.addWidget(self.a,1)
        self.b=QLineEdit();self.b.setPlaceholderText("Substituir por");r.addWidget(self.b,1)
        self.n=QSpinBox();self.n.setRange(0,999999);self.n.setValue(1);r.addWidget(self.n)
        self.undo=[];self.plano=[];self.desfazer=button("Desfazer último lote",self.voltar);self.desfazer.setEnabled(False);opts.addWidget(self.desfazer)
        self.controles=[self.lista,left.parentWidget(),self.modo,self.a,self.b,self.n,self.desfazer]
        self.rodape("Renomear arquivos",self.aplicar)
        self.lista.model().rowsInserted.connect(self.atualizar);self.lista.model().rowsRemoved.connect(self.atualizar)
        self.modo.currentIndexChanged.connect(self.atualizar);self.a.textChanged.connect(self.atualizar);self.b.textChanged.connect(self.atualizar);self.n.valueChanged.connect(self.atualizar)
        self.atualizar()
    def incluir(self,paths):self.lista.incluir(paths)
    def adicionar(self):
        p,_=QFileDialog.getOpenFileNames(self,"Adicionar arquivos")
        self.incluir(p)
    def atualizar(self,*_):
        if self.job:return
        modo=self.modo.currentText();self.a.setVisible(modo not in ("Maiúsculas","Minúsculas"));self.b.setVisible(modo=="Substituir");self.n.setVisible(modo=="Numeração")
        self.plano=[]
        try:
            self.plano=rn.plano(self.lista.caminhos(),modo,self.a.text(),self.b.text(),self.n.value())
            linhas(self.prev,[(p.name,q.name) for p,q,_ in self.plano])
            self.status.setText(f"{len(self.plano)} arquivo(s) terão o nome alterado.")
        except Exception as e:linhas(self.prev,[]);self.status.setText(str(e))
        self.iniciar.setEnabled(bool(self.plano));self.desfazer.setEnabled(bool(self.undo))
    def aplicar(self):
        if not self.plano:return
        if not confirmar(self,f"Renomear {len(self.plano)} arquivo(s) conforme a prévia? Nenhum arquivo será sobrescrito.","Renomear arquivos"):return
        plano=list(self.plano)
        self.executar(lambda:rn.aplicar(plano),lambda r:self.receber(r,False),False)
    def voltar(self):
        if self.undo and confirmar(self,f"Restaurar os nomes de {len(self.undo)} arquivo(s)?","Desfazer"):
            planos=list(self.undo);self.executar(lambda:rn.aplicar(planos),lambda r:self.receber(r,True),False)
    def receber(self,r,undo):
        if isinstance(r,Exception):self.atualizar();self.status.setText(str(r));estado_visual(self.status,'erro');return
        feitos,erro=r
        if undo:
            if not erro:self.undo=[]
            else:self.undo=[x for x in self.undo if x[0].exists()]
        else:
            # Guardar alterações que de fato ocorreram, inclusive se a reversão parcial falhou.
            if feitos:self.undo=feitos
        self.lista.clear();self.atualizar()
        self.status.setText(erro or ("Nomes restaurados." if undo else f"{len(feitos)} arquivo(s) renomeado(s)."))
        estado_visual(self.status,"aviso" if erro else "sucesso")

class TelaRedeLocal(TarefaDialogo):
    """Descoberta explícita da interface selecionada; nenhum tráfego ao abrir."""
    def __init__(self,parent):
        super().__init__(parent,"Dispositivos da rede local","Identifique vizinhos IPv4 no segmento conectado.","network")
        row=QHBoxLayout();self.l.addLayout(row);row.addWidget(label("Adaptador"));self.combo=QComboBox();row.addWidget(self.combo,1)
        self.atualizar_btn=button("Atualizar adaptadores",self.carregar,"refresh");row.addWidget(self.atualizar_btn)
        self.faixa=label("Selecione uma interface.","sub");self.l.addWidget(self.faixa)
        self.table=tabela(["Endereço IP","MAC","Tipo / função","Nome"]);self.l.addWidget(self.table,1)
        self.l.addWidget(label("Dispositivos isolados podem não responder; fabricante não consultado externamente.","sub"))
        self.controles=[self.combo,self.atualizar_btn];self.rodape("Buscar dispositivos",self.buscar)
        self.combo.currentIndexChanged.connect(self.selecao);self.progresso.connect(self.avanco)
        self.iniciar.setEnabled(False)
        QTimer.singleShot(0,self.carregar)
    def carregar(self):
        self.status.setText("Consultando adaptadores locais…");self.executar(dr.interfaces,self.receber_interfaces,False)
    def receber_interfaces(self,r):
        self.combo.clear()
        if isinstance(r,Exception):self.status.setText(str(r));self.iniciar.setEnabled(False);return
        for d in r:self.combo.addItem(f"{d['nome']} • {d['ip']}/{d['prefixo']}",d)
        self.selecao();self.status.setText(f"{len(r)} interface(s) disponível(is).")
    def selecao(self,*_):
        d=self.combo.currentData()
        try:
            faixa,lista=dr.alvos(d);self.faixa.setText(f"Faixa: {faixa} • {len(lista)} endereços"+(" • rede maior limitada ao /24 local" if d["prefixo"]<24 else ""));self.iniciar.setEnabled(not self.job)
        except Exception:self.iniciar.setEnabled(False);self.faixa.setText("Nenhuma faixa IPv4 elegível.")
    def buscar(self):
        d=self.combo.currentData()
        if not d:return
        self.table.setRowCount(0);self.status.setText("Procurando vizinhos locais…")
        def tarefa():
            atuais=dr.interfaces()
            if not any(x["indice"]==d["indice"] and x["ip"]==d["ip"] and x["prefixo"]==d["prefixo"] for x in atuais):raise ValueError("Adaptador alterado. Atualize a lista.")
            return dr.descobrir(d,self.cancelar,lambda *r:self.progresso.emit(r))
        self.executar(tarefa,self.receber)
    def avanco(self,r):
        i,n,achados=r;self.barra.setRange(0,max(1,n));self.barra.setTextVisible(True);self.barra.setValue(i);self.status.setText(f"{i}/{n} endereços • {achados} encontrados")
    def receber(self,r):
        if isinstance(r,Exception):self.status.setText(str(r));estado_visual(self.status,"erro");return
        faixa,rows=r;linhas(self.table,rows)
        self.status.setText(f"{len(rows)} dispositivo(s) identificado(s), incluindo este PC"+(" • Busca cancelada" if self.cancelar.is_set() else ""))
        estado_visual(self.status,"aviso" if self.cancelar.is_set() else "sucesso")

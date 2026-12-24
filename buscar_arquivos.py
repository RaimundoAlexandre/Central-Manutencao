"""Busca por nome e metadados; indexação incremental em segundo plano."""
import os, subprocess, time
from pathlib import Path
from threading import Event
from sistema import SYS
import indice_arquivos as index
import ntfs_indice as ntfs
from desempenho import Tarefa
from visual import texto
from componentes import painel,barra_progresso,box
from idioma import tr
from PySide6.QtCore import Qt,QTimer,QMimeData,QUrl,Signal,QFileInfo
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QPushButton,QComboBox,QLineEdit,
    QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QApplication,QMenu,QFileIconProvider)

def tamanho(n):
    if n is None:return "—"
    for suffix,unit in (("GB",1024**3),("MB",1024**2),("KB",1024)):
        if n>=unit:return f"{n/unit:.1f} {suffix}".replace(".",",")
    return f"{n} B"

class TelaBusca(QDialog):
    progresso=Signal(str)
    unidade_pronta=Signal()
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle(tr("Buscar arquivos"));self.resize(1024,576)
        self.job=None;self.update_job=None;self.kind="";self.stop=Event();self.pending=False;self.closing=False
        self.selected_volumes={};self.ready=False;self.first=True
        self.preview_stop=Event();self.preview_key=None;self.preview_rows=[];self.preview_more=False;self.preview_used=False
        self.icons={};self.provider=QFileIconProvider()
        self.retry_after={}
        layout=QVBoxLayout(self);layout.setContentsMargins(18,16,18,16);layout.setSpacing(10)
        painel(layout,"Buscar arquivos","Pesquise por nome, unidade e filtros; índice local.","search")
        filtros_card=box(layout);filtros_card.setContentsMargins(10,8,10,8);filtros_card.setSpacing(6)
        row=QHBoxLayout();filtros_card.addLayout(row)
        self.scope=QComboBox();row.addWidget(self.scope)
        self.query=QLineEdit();self.query.setPlaceholderText("Nome completo ou parcial do arquivo…");row.addWidget(self.query,1)
        self.refresh=QPushButton(tr("Atualizar índice"));self.refresh.setObjectName("blue");self.refresh.clicked.connect(lambda:self.indexar());row.addWidget(self.refresh)
        self.cancel=QPushButton(tr("Cancelar"));self.cancel.clicked.connect(self.cancelar_indexacao);self.cancel.hide();row.addWidget(self.cancel)
        filters=QHBoxLayout();filtros_card.addLayout(filters)
        self.extension=QComboBox();self.extension.setEditable(True);self.extension.setInsertPolicy(QComboBox.NoInsert)
        self.extension.addItems(["Todas",".pdf",".docx",".xlsx",".txt",".jpg",".png",".mp4",".mp3",".zip",".exe"])
        self.size_filter=QComboBox()
        for title,data in (("Todos",(None,None)),("Até 1 MB",(None,1024**2)),("1–100 MB",(1024**2,100*1024**2)),("100 MB ou mais",(100*1024**2,None)),("1 GB ou mais",(1024**3,None))):self.size_filter.addItem(title,data)
        self.date_filter=QComboBox()
        for title,data in (("Qualquer",0),("Últimas 24 horas",1),("Últimos 7 dias",7),("Últimos 30 dias",30),("Último ano",365)):self.date_filter.addItem(title,data)
        for title,control in (("Extensão",self.extension),("Tamanho",self.size_filter),("Modificado",self.date_filter)):
            filters.addWidget(texto(title,"sub"));filters.addWidget(control,1)
        self.table=QTableWidget(0,4);self.table.setHorizontalHeaderLabels(["Nome","Tamanho","Modificado","Pasta"])
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Interactive);self.table.setColumnWidth(0,250)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2,QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3,QHeaderView.Stretch);self.table.verticalHeader().hide()
        self.table.setShowGrid(False);self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection);self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.menu);self.table.cellDoubleClicked.connect(lambda *_:self.acao("open"))
        self.table.itemSelectionChanged.connect(self.estado);layout.addWidget(self.table,1)
        self.notice=texto("Consultando unidades…","sub");self.notice.setWordWrap(True);layout.addWidget(self.notice)
        self.index_notice=texto("A indexação começa automaticamente e permanece em segundo plano enquanto esta janela estiver aberta.","sub")
        self.index_notice.setWordWrap(True);layout.addWidget(self.index_notice);self.barra_indice=barra_progresso(12,True,False);self.barra_indice.hide();layout.addWidget(self.barra_indice);self.progresso.connect(self.index_notice.setText);self.unidade_pronta.connect(self.atualizar_resultados)
        row=QHBoxLayout();layout.addLayout(row)
        self.buttons={}
        for key,label in (("open","Abrir"),("folder","Mostrar na pasta"),("copy","Copiar arquivo(s)"),("path","Copiar caminho")):
            b=QPushButton(tr(label));b.clicked.connect(lambda _,k=key:self.acao(k));row.addWidget(b);self.buttons[key]=b
        row.addStretch();self.close_button=QPushButton(tr("Fechar"));self.close_button.setObjectName("blue");self.close_button.clicked.connect(self.reject);row.addWidget(self.close_button)
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.setInterval(200);self.timer.timeout.connect(self.buscar)
        self.auto_timer=QTimer(self);self.auto_timer.setInterval(60000);self.auto_timer.timeout.connect(lambda:self.indexar(auto=True))
        self.preview_timer=QTimer(self);self.preview_timer.setInterval(2500);self.preview_timer.timeout.connect(self.atualizar_resultados)
        self.query.textChanged.connect(self.mudou);self.scope.currentIndexChanged.connect(self.mudou);self.scope.currentIndexChanged.connect(lambda *_:self.indexar(auto=True))
        self.extension.currentTextChanged.connect(self.mudou);self.size_filter.currentIndexChanged.connect(self.mudou);self.date_filter.currentIndexChanged.connect(self.mudou)
        self.query.setFocus()
        self.estado()
    def cancelar_indexacao(self):
        self.stop.set();self.preview_stop.set();self.preview_timer.stop();self.auto_timer.stop()
    def showEvent(self,event):
        super().showEvent(event)
        if self.first:self.first=False;self.carregar()
    def carregar(self):
        if not self.job:self.executar(index.volumes,"volumes")
    def roots(self):
        choice=self.scope.currentData()
        return {k:v for k,v in self.selected_volumes.items() if choice=="all" or k==choice}
    def paths(self,roots):
        return [index.database(k,v) for k,v in roots.items()]
    def estado(self):
        selected=len(self.table.selectionModel().selectedRows())
        for k,b in getattr(self,"buttons",{}).items():b.setEnabled(not self.job and not self.closing and selected>0 and (k=="copy" or selected==1))
        self.scope.setEnabled(self.ready and not self.closing)
        self.refresh.setEnabled(self.ready and not self.update_job and not self.closing)
        self.cancel.setVisible(bool(self.update_job));self.barra_indice.setVisible(bool(self.update_job))
    def mudou(self,*_):
        if self.closing:return
        self.preview_stop.set();self.preview_key=None;self.preview_rows=[];self.preview_more=False;self.preview_used=False
        self.table.setRowCount(0);self.pending=True
        if not self.job:self.timer.start()
    def atualizar_resultados(self):
        if self.closing or not self.ready:return
        if self.job:return
        if not self.query.text().strip() and not any(v is not None and v!="" for v in self.filtros().values()):return
        self.pending=True
        self.timer.start()

    def executar(self,fn,kind):
        self.kind=kind;self.job=Tarefa(fn,self);self.estado()
        self.job.resultado.connect(self.resultado);self.job.finished.connect(self.fim);self.job.start()
    def indexar(self,auto=False):
        if self.update_job or not self.ready or self.closing:return
        roots=self.roots()
        if not roots:return
        self.indexed_scope=set(roots)
        self.stop.clear()
        if not auto:self.auto_timer.start()
        def build():
            live=index.volumes();done=0
            for root,identity in roots.items():
                if self.stop.is_set():break
                if live.get(root)!=identity:raise RuntimeError("A unidade mudou. Feche e abra a busca novamente.")
                dest=index.database(root,identity);previous=index.estado(dest)
                if auto and time.time()<self.retry_after.get(root,0):continue
                if auto and previous is not None and time.time()-previous[0]<index.intervalo(dest):continue
                self.progresso.emit(f"{'Atualizando' if previous else 'Criando'} índice de {root}…")
                result=index.montar(root,dest,self.stop,lambda n:self.progresso.emit(f"Verificando {root}: {n:,} arquivos"),lambda:index.volumes().get(root)==identity,auto=auto,notice=self.progresso.emit)
                if result is not None:
                    self.retry_after.pop(root,None)
                    done+=1
                    self.unidade_pronta.emit()
                elif previous and auto and not self.stop.is_set():
                    # Não releia todo o diário inválido a cada minuto.
                    self.retry_after[root]=max(time.time()+index.JOURNAL_INTERVAL,previous[0]+index.INTERVAL)
            return done,self.stop.is_set()
        self.update_job=Tarefa(build,self)
        self.update_job.resultado.connect(self.index_result);self.update_job.finished.connect(self.index_fim)
        self.estado();self.preview_timer.start();self.update_job.start()
    def index_result(self,result):
        if isinstance(result,Exception):self.index_notice.setText(str(result)[:450]);return
        done,stopped=result
        if stopped:self.index_notice.setText("Indexação cancelada. O índice anterior foi preservado.")
        elif done:self.index_notice.setText(f"Índice atualizado • {done} unidade(s). Atualização automática ativa nesta janela.")
        if done and not self.closing:
            self.preview_stop.set();self.pending=True
            if not self.job:self.timer.start()
    def index_fim(self):
        self.update_job.deleteLater();self.update_job=None;self.preview_timer.stop();self.estado();self.finalizar()
        if not self.closing and not self.stop.is_set() and set(self.roots()) != self.indexed_scope:self.indexar(auto=True)
    def filtros(self):
        ext=self.extension.currentText().strip().casefold()
        if ext in ("","todas"):ext=""
        elif not ext.startswith("."):ext="."+ext
        low,high=self.size_filter.currentData()
        days=self.date_filter.currentData()
        return dict(extension=ext,min_size=low,max_size=high,since=time.time()-days*86400 if days else None)
    def buscar(self):
        if self.job or not self.ready or self.closing:return
        roots=self.roots();query=self.query.text();filters=self.filtros()
        self.pending=False
        # O filtro de data usa relógio móvel. A chave de prévia é estável por consulta.
        stable_key=(tuple(roots.items()),query,filters["extension"],filters["min_size"],filters["max_size"],self.date_filter.currentData())
        new_preview=self.preview_key!=stable_key
        if new_preview:
            self.preview_key=stable_key;self.preview_rows=[];self.preview_more=False;self.preview_used=False
        cancel=Event();self.preview_stop=cancel
        use_mft=not self.preview_used and bool(self.update_job)
        old_preview=list(self.preview_rows);old_more=self.preview_more
        def run():
            live=index.volumes()
            if any(live.get(k)!=v for k,v in roots.items()):raise RuntimeError("Uma unidade foi desconectada ou trocada. Reabra a busca.")
            paths=self.paths(roots);started=time.perf_counter()
            missing=[root for root,dest in zip(roots,paths) if index.estado(dest) is None]
            result=index.consultar([dest for root,dest in zip(roots,paths) if root not in missing],query,details=True,**filters)
            cached=len(paths)-len(missing)
            interim,interim_more,interim_total,_,_=index.consultar_parcial([index.database(r,roots[r]) for r in missing],query,**filters)
            preview_rows=old_preview;preview_more=old_more;mft_attempted=False
            if missing and use_mft and len(query.strip())>=3 and not interim and not cancel.is_set():
                preview_rows=[];preview_more=False;mft_attempted=True
                for root in missing:
                    if cancel.is_set():break
                    try:
                        rows,more,used=ntfs.preview(root,query,filters,cancel,max(1,index.LIMIT-len(preview_rows)))
                        preview_rows.extend(rows);preview_more|=more
                    except (OSError,ntfs.Unsupported):continue
                    if len(preview_rows)>=index.LIMIT:break
            # Somente raízes ainda sem índice completo podem usar prévias antigas.
            preview_rows=[r for r in preview_rows if Path(r[1]).anchor in missing]
            full,more,total,skipped,date=result
            unique={r[1]:r for r in full}
            for row in (*interim,*preview_rows):unique.setdefault(row[1],row)
            combined=list(unique.values())
            elapsed=time.perf_counter()-started
            return ((combined[:index.LIMIT],more or interim_more or preview_more or len(combined)>index.LIMIT,total+interim_total,skipped,date),
                    cached,len(paths),elapsed,stable_key,preview_rows,preview_more,mft_attempted,bool(missing))
        self.executar(run,"search")
    def caminho_local(self,path):
        """Valida um resultado do cache antes de consultar seu caminho ou ícone."""
        if (not path.is_absolute() or path.anchor not in self.selected_volumes
                or any(part in (".","..") or ":" in part for part in path.parts[1:])):
            return False
        try:
            # Confere os pais antes de acessar o arquivo, inclusive caminhos redirecionados.
            return ntfs.safe_parent(path.anchor,path.parent,{}) and ntfs.row_for(path)[0] is not None
        except (OSError,ValueError,ntfs.Unsupported):
            return False

    def icone(self,name,path):
        ext=Path(name).suffix.casefold()
        if ext not in self.icons:
            generic=self.provider.icon(QFileIconProvider.IconType.File)
            # Um ícone por extensão; evita consultas por arquivo em grandes resultados.
            if ext and ext not in (".exe",".dll",".lnk",".ico") and len(self.icons)<64 and self.caminho_local(Path(path)):
                generic=self.provider.icon(QFileInfo(path))
            if len(self.icons)<64:self.icons[ext]=generic
            return generic
        return self.icons[ext]
    def resultado(self,result):
        if isinstance(result,Exception):
            self.notice.setText(str(result)[:450]);return
        if self.kind=="volumes":
            self.selected_volumes=result;self.scope.blockSignals(True)
            self.scope.clear()
            for root in result:self.scope.addItem(root,root)
            self.scope.addItem("Todas as unidades locais","all")
            default=self.scope.findData(os.getenv("SystemDrive","C:")+"\\")
            if default>=0:self.scope.setCurrentIndex(default)
            self.scope.blockSignals(False);self.ready=bool(result);self.pending=self.ready
            if self.ready:
                self.auto_timer.start()
                QTimer.singleShot(0,lambda:self.indexar(auto=True))
            else:self.notice.setText("Nenhuma unidade local disponível.")
        elif self.kind=="search" and not self.pending:
            # Compatibilidade com as prévias/testes anteriores.
            (rows,more,total,skipped,date),cached,scopes,*timing=result
            if len(timing)>=6:
                _,key,preview_rows,preview_more,attempted,partial=timing
                if key==self.preview_key:
                    self.preview_rows=preview_rows;self.preview_more=preview_more
                    self.preview_used|=attempted
            else:partial=cached<scopes
            self.table.setUpdatesEnabled(False);self.table.blockSignals(True)
            try:
                self.table.setRowCount(len(rows))
                for i,row in enumerate(rows):
                    name,path,*meta=row;size,modified=meta if meta else (None,None)
                    item=QTableWidgetItem(self.icone(name,path),name);item.setData(Qt.UserRole,path);item.setToolTip(path)
                    self.table.setItem(i,0,item)
                    self.table.setItem(i,1,QTableWidgetItem(tamanho(size)))
                    self.table.setItem(i,2,QTableWidgetItem(time.strftime("%d/%m/%Y %H:%M",time.localtime(modified)) if modified is not None else "—"))
                    folder=QTableWidgetItem(str(Path(path).parent));folder.setToolTip(path);self.table.setItem(i,3,folder)
            finally:self.table.blockSignals(False);self.table.setUpdatesEnabled(True)
            self.estado()
            if partial or date is None:
                self.notice.setText(f"{len(rows)}{'+' if more else ''} resultado(s) provisório(s) • {total:,} arquivos indexados • {cached}/{scopes} unidades completas. Aguarde ou atualize o índice para completar a pesquisa.")
            else:
                stamp=time.strftime("%d/%m/%Y %H:%M",time.localtime(date))
                elapsed=f" • {timing[0]:.3f} s".replace(".",",") if timing else ""
                self.notice.setText(f"{len(rows)}{'+' if more else ''} resultado(s){elapsed} • {total:,} arquivos indexados • {cached}/{scopes} unidades • índice: {stamp}"+(f" • {skipped} acessos não disponíveis." if skipped else "")+(" • refine a busca." if more else ""))
    def fim(self):
        self.job.deleteLater();self.job=None;self.kind="";self.estado()
        if self.closing:self.finalizar()
        elif self.pending:self.timer.start()
    def finalizar(self):
        if self.closing and not self.job and not self.update_job:super().reject()
    def selecionados(self):
        return [Path(self.table.item(i.row(),0).data(Qt.UserRole)) for i in self.table.selectionModel().selectedRows() if self.table.item(i.row(),0)]
    def menu(self,point):
        item=self.table.itemAt(point)
        if item is None:return
        if item.row() not in [x.row() for x in self.table.selectionModel().selectedRows()]:self.table.selectRow(item.row())
        menu=QMenu(self)
        for key,b in self.buttons.items():
            a=menu.addAction(b.text());a.setEnabled(b.isEnabled());a.triggered.connect(lambda _,k=key:self.acao(k))
        menu.exec(self.table.viewport().mapToGlobal(point))
    def acao(self,key):
        if self.job or self.closing:return
        paths=self.selecionados()
        if not paths or (key!="copy" and len(paths)!=1):return
        try:
            live=index.volumes()
            if any(live.get(p.anchor)!=self.selected_volumes.get(p.anchor) or p.anchor not in live for p in paths):raise OSError("A unidade mudou. Reabra a busca.")
            for p in paths:
                if not self.caminho_local(p):
                    raise FileNotFoundError("Arquivo movido, redirecionado ou excluído. Atualize o índice.")
            if key=="copy":
                mime=QMimeData();mime.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
                QApplication.clipboard().setMimeData(mime);self.notice.setText(f"{len(paths)} arquivo(s) copiado(s). Cole no Explorador de Arquivos.")
            elif key=="path":QApplication.clipboard().setText(str(paths[0]));self.notice.setText("Caminho copiado.")
            elif key=="folder":subprocess.Popen([str(SYS.parent/"explorer.exe"),"/select,",str(paths[0])])
            elif key=="open":subprocess.Popen([str(SYS.parent/"explorer.exe"),str(paths[0])])
        except (OSError,ntfs.Unsupported) as exc:self.notice.setText(str(exc))
    def reject(self):
        self.closing=True;self.auto_timer.stop();self.timer.stop();self.preview_timer.stop();self.preview_stop.set();self.stop.set()
        if self.job or self.update_job:self.notice.setText("Encerrando consulta…")
        self.estado();self.finalizar()
    def closeEvent(self,event):
        if self.job or self.update_job:event.ignore();self.reject()
        else:self.auto_timer.stop();self.timer.stop();self.preview_timer.stop();self.preview_stop.set();super().closeEvent(event)

"""Busca rápida por nome com índice próprio; operações delegadas ao Explorer."""
import os, subprocess, time
from pathlib import Path
from threading import Event
from sistema import SYS
import indice_arquivos as index
from desempenho import Tarefa
from visual import texto
from idioma import tr
from PySide6.QtCore import Qt,QTimer,QMimeData,QUrl,Signal
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QPushButton,QComboBox,QLineEdit,
    QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QApplication,QMenu)

class TelaBusca(QDialog):
    progresso=Signal(str)
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle(tr("Buscar arquivos"));self.resize(850,550)
        self.job=None;self.kind="";self.stop=Event();self.pending=False;self.closing=False
        self.selected_volumes={};self.ready=False
        layout=QVBoxLayout(self);layout.addWidget(texto("Buscar arquivos","heading"))
        layout.addWidget(texto("Busca por nome em unidades locais. Crie o índice na primeira vez; atualize-o para incluir arquivos novos ou movidos. Não lê conteúdo nem segue atalhos de diretório.","sub"))
        row=QHBoxLayout();layout.addLayout(row)
        self.scope=QComboBox();row.addWidget(self.scope)
        self.query=QLineEdit();self.query.setPlaceholderText("Nome completo ou parcial do arquivo…");row.addWidget(self.query,1)
        self.refresh=QPushButton(tr("Atualizar índice"));self.refresh.clicked.connect(self.indexar);row.addWidget(self.refresh)
        self.cancel=QPushButton(tr("Cancelar"));self.cancel.clicked.connect(self.stop.set);self.cancel.hide();row.addWidget(self.cancel)
        self.table=QTableWidget(0,2);self.table.setHorizontalHeaderLabels(["Nome","Pasta"])
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Interactive);self.table.setColumnWidth(0,260)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch);self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection);self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.menu);self.table.cellDoubleClicked.connect(lambda *_:self.acao("open"))
        self.table.itemSelectionChanged.connect(self.estado);layout.addWidget(self.table,1)
        self.notice=texto("Consultando unidades…","sub");layout.addWidget(self.notice);self.progresso.connect(self.notice.setText)
        row=QHBoxLayout();layout.addLayout(row)
        self.buttons={}
        for key,label in (("open","Abrir"),("folder","Mostrar na pasta"),("copy","Copiar arquivo(s)"),("path","Copiar caminho")):
            b=QPushButton(tr(label));b.clicked.connect(lambda _,k=key:self.acao(k));row.addWidget(b);self.buttons[key]=b
        row.addStretch();self.close_button=QPushButton(tr("Fechar"));self.close_button.clicked.connect(self.reject);row.addWidget(self.close_button)
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.setInterval(200);self.timer.timeout.connect(self.buscar)
        self.query.textChanged.connect(self.mudou);self.scope.currentIndexChanged.connect(self.mudou)
        self.estado()
        self.first=True
    def showEvent(self,event):
        super().showEvent(event)
        if self.first:self.first=False;self.carregar()
    def carregar(self):
        if self.job:return
        self.executar(index.volumes,"volumes")
    def roots(self):
        choice=self.scope.currentData()
        return {k:v for k,v in self.selected_volumes.items() if choice=="all" or k==choice}
    def paths(self,roots):
        return [index.database(k,v) for k,v in roots.items()]
    def estado(self):
        selected=len(self.table.selectionModel().selectedRows())
        for k,b in self.buttons.items():b.setEnabled(not self.job and selected>0 and (k=="copy" or selected==1))
        self.scope.setEnabled(self.ready and self.kind!="index")
        self.refresh.setEnabled(self.ready and not self.job)
        self.cancel.setVisible(self.kind=="index")
    def mudou(self,*_):
        self.table.setRowCount(0);self.pending=True
        if not self.job:self.timer.start()
    def executar(self,fn,kind):
        self.kind=kind;self.job=Tarefa(fn,self);self.estado()
        self.job.resultado.connect(self.resultado);self.job.finished.connect(self.fim);self.job.start()
    def indexar(self):
        if self.job or not self.ready:return
        roots=self.roots()
        if not roots:return
        self.stop.clear();self.table.setRowCount(0)
        def build():
            live=index.volumes()
            done=0
            for root,identity in roots.items():
                if self.stop.is_set():break
                if live.get(root)!=identity:raise RuntimeError("A unidade mudou. Feche e abra a busca novamente.")
                self.progresso.emit(f"Indexando {root}…")
                result=index.montar(root,index.database(root,identity),self.stop,lambda n:self.progresso.emit(f"Indexando {root}: {n:,} arquivos"),lambda:index.volumes().get(root)==identity)
                if result is not None:done+=1
            return done,self.stop.is_set()
        self.executar(build,"index")
    def buscar(self):
        if self.job or not self.ready:return
        roots=self.roots();query=self.query.text()
        self.pending=False
        def run():
            live=index.volumes()
            if any(live.get(k)!=v for k,v in roots.items()):raise RuntimeError("Uma unidade foi desconectada ou trocada. Reabra a busca.")
            paths=self.paths(roots)
            return index.consultar(paths,query),sum(p.is_file() for p in paths),len(paths)
        self.executar(run,"search")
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
            if not self.ready:self.notice.setText("Nenhuma unidade local disponível.")
        elif self.kind=="index":
            done,stopped=result;self.notice.setText("Indexação cancelada." if stopped else f"{done} unidade(s) indexada(s).")
            self.pending=not self.closing
        elif self.kind=="search" and not self.pending:
            (rows,more,total,skipped,date),cached,scopes=result
            self.table.setRowCount(len(rows))
            for i,(name,path) in enumerate(rows):
                item=QTableWidgetItem(name);item.setData(Qt.UserRole,path);item.setToolTip(path)
                self.table.setItem(i,0,item);self.table.setItem(i,1,QTableWidgetItem(str(Path(path).parent)))
            if not cached:self.notice.setText("Índice indisponível. Clique em Atualizar índice para começar.")
            else:
                stamp=time.strftime("%d/%m/%Y %H:%M",time.localtime(date))
                self.notice.setText(f"{len(rows)}{'+' if more else ''} resultado(s) • {total:,} arquivos indexados • {cached}/{scopes} unidades • índice mais antigo: {stamp}"+(f" • {skipped} acessos não disponíveis." if skipped else "")+(" • refine a busca para ver mais." if more else ""))
    def fim(self):
        self.job.deleteLater();self.job=None;self.kind="";self.estado()
        if self.closing:super().reject()
        elif self.pending:self.timer.start()
    def selecionados(self):
        return [Path(self.table.item(i.row(),0).data(Qt.UserRole)) for i in self.table.selectionModel().selectedRows()]
    def menu(self,point):
        if not self.table.selectionModel().selectedRows():return
        menu=QMenu(self)
        for key,b in self.buttons.items():
            a=menu.addAction(b.text());a.setEnabled(b.isEnabled());a.triggered.connect(lambda _,k=key:self.acao(k))
        menu.exec(self.table.viewport().mapToGlobal(point))
    def acao(self,key):
        if self.job:return
        paths=self.selecionados()
        if not paths or (key!="copy" and len(paths)!=1):return
        try:
            live=index.volumes()
            if any(live.get(p.anchor)!=self.selected_volumes.get(p.anchor) or p.anchor not in live for p in paths):raise OSError("A unidade mudou. Reabra a busca.")
            if any(not p.is_file() for p in paths):raise FileNotFoundError("Arquivo movido ou excluído. Atualize o índice.")
            if key=="copy":
                mime=QMimeData();mime.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
                QApplication.clipboard().setMimeData(mime);self.notice.setText(f"{len(paths)} arquivo(s) copiado(s). Cole no Explorador de Arquivos.")
            elif key=="path":QApplication.clipboard().setText(str(paths[0]));self.notice.setText("Caminho copiado.")
            elif key=="folder":subprocess.Popen([str(SYS.parent/"explorer.exe"),"/select,",str(paths[0])])
            elif key=="open":
                # Explorer abre com suas associações, em vez de iniciar um executável diretamente pelo app elevado.
                subprocess.Popen([str(SYS.parent/"explorer.exe"),str(paths[0])])
        except OSError as exc:self.notice.setText(str(exc))
    def reject(self):
        if self.job:
            self.closing=True;self.stop.set();self.notice.setText("Encerrando consulta…")
        else:super().reject()
    def closeEvent(self,event):
        if self.job:event.ignore();self.reject()
        else:super().closeEvent(event)

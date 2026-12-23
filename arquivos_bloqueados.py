"""Consulta o Restart Manager; nunca encerra processos ou altera o arquivo."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
from desempenho import Tarefa
from visual import texto
from componentes import painel,barra_progresso
from idioma import tr
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QPushButton,QLineEdit,
    QFileDialog,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView)

class UniqueProcess(c.Structure):
    _fields_=[("pid",w.DWORD),("started",w.FILETIME)]

class ProcessInfo(c.Structure):
    _fields_=[("process",UniqueProcess),("name",w.WCHAR*256),("service",w.WCHAR*64),
        ("kind",c.c_int),("status",w.ULONG),("session",w.DWORD),("restartable",w.BOOL)]

def identificar(path):
    p=Path(path)
    if not p.is_absolute() or not p.is_file():
        raise ValueError("Selecione um arquivo existente, não uma pasta.")
    rm=c.WinDLL("Rstrtmgr.dll")
    pd=c.POINTER(w.DWORD);pu=c.POINTER(w.UINT)
    signatures={
        "RmStartSession":([pd,w.DWORD,w.LPWSTR],w.DWORD),
        "RmRegisterResources":([w.DWORD,w.UINT,c.POINTER(w.LPCWSTR),w.UINT,c.POINTER(UniqueProcess),w.UINT,c.POINTER(w.LPCWSTR)],w.DWORD),
        "RmGetList":([w.DWORD,pu,pu,c.POINTER(ProcessInfo),pd],w.DWORD),
        "RmEndSession":([w.DWORD],w.DWORD),
    }
    for name,(args,result) in signatures.items():
        fn=getattr(rm,name);fn.argtypes=args;fn.restype=result
    def check(code):
        if code:raise OSError(f"Restart Manager: erro {code} — {c.FormatError(code).strip()}")
    handle=w.DWORD();key=c.create_unicode_buffer(33)
    check(rm.RmStartSession(c.byref(handle),0,key))
    try:
        names=(w.LPCWSTR*1)(str(p))
        check(rm.RmRegisterResources(handle,1,names,0,None,0,None))
        needed=w.UINT();count=w.UINT();reason=w.DWORD()
        code=rm.RmGetList(handle,c.byref(needed),c.byref(count),None,c.byref(reason))
        for _ in range(5):
            if code==0:return [],reason.value
            if code!=234:check(code)
            if not 0<needed.value<=100000:raise RuntimeError("Quantidade de processos inválida.")
            count=w.UINT(needed.value);arr=(ProcessInfo*count.value)()
            code=rm.RmGetList(handle,c.byref(needed),c.byref(count),arr,c.byref(reason))
            if code==0:
                return [(a.name or a.service or "Processo",a.process.pid,a.service) for a in arr[:count.value]],reason.value
        raise RuntimeError("A lista de processos mudou durante a consulta. Tente novamente.")
    finally:
        rm.RmEndSession(handle)

class TelaBloqueios(QDialog):
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle(tr("Identificar arquivos bloqueados"));self.resize(850,455)
        self.job=None
        layout=QVBoxLayout(self);layout.setContentsMargins(18,16,18,16);layout.setSpacing(10)
        painel(layout,"Identificar arquivos bloqueados","Consulte aplicativos e serviços que utilizam o arquivo. Nenhum processo será encerrado.","file")
        row=QHBoxLayout();layout.addLayout(row)
        self.path=QLineEdit();self.path.setPlaceholderText("Caminho do arquivo");row.addWidget(self.path,1)
        self.choose=QPushButton(tr("Selecionar arquivo"));self.choose.clicked.connect(self.selecionar);row.addWidget(self.choose)
        self.go=QPushButton(tr("Consultar"));self.go.clicked.connect(self.consultar);row.addWidget(self.go)
        self.table=QTableWidget(0,3);self.table.setHorizontalHeaderLabels(["Aplicativo","PID","Serviço"])
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeToContents)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.table.verticalHeader().hide();self.table.setShowGrid(False);self.table.setAlternatingRowColors(True);self.table.setSelectionBehavior(QAbstractItemView.SelectRows);layout.addWidget(self.table,1)
        self.notice=texto("Selecione o arquivo e clique em Consultar.","sub");self.notice.setWordWrap(True);layout.addWidget(self.notice)
        self.barra=barra_progresso(12,True,False);self.barra.hide();layout.addWidget(self.barra)
        self.close_button=QPushButton(tr("Fechar"));self.close_button.clicked.connect(self.reject);rodape=QHBoxLayout();rodape.addStretch();rodape.addWidget(self.close_button);layout.addLayout(rodape)
    def selecionar(self):
        path,_=QFileDialog.getOpenFileName(self,"Selecionar arquivo")
        if path:self.path.setText(path)
    def consultar(self):
        if self.job:return
        path=self.path.text().strip()
        self.table.setRowCount(0);self.notice.setText("Consultando…");self.barra.show()
        self.job=Tarefa(lambda:identificar(path),self)
        for control in (self.go,self.choose,self.path,self.close_button):control.setEnabled(False)
        self.job.resultado.connect(self.resultado);self.job.finished.connect(self.fim);self.job.start()
    def resultado(self,result):
        if isinstance(result,Exception):self.notice.setText(str(result));return
        rows,reason=result;self.table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,value in enumerate(row):self.table.setItem(i,j,QTableWidgetItem(str(value)))
        self.notice.setText((f"{len(rows)} processo(s) identificado(s)." if rows else "Nenhum processo identificado. Isso não garante que o arquivo esteja desbloqueado.")+(" O Windows sinalizou uma condição que pode exigir reinício." if reason else ""))
    def fim(self):
        self.job.deleteLater();self.job=None;self.barra.hide()
        for control in (self.go,self.choose,self.path,self.close_button):control.setEnabled(True)
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)

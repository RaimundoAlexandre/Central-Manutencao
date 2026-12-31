"""Identifica bloqueios e solicita fechamento normal de aplicativos selecionados."""
import ctypes as c
import os
import time
from dataclasses import dataclass
from ctypes import wintypes as w
from pathlib import Path
from desempenho import Tarefa
from visual import texto, confirmar
from componentes import painel,barra_progresso,colunas_legiveis
from idioma import tr
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QPushButton,QLineEdit,
    QFileDialog,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView)

class UniqueProcess(c.Structure):
    _fields_=[("pid",w.DWORD),("started",w.FILETIME)]

class ProcessInfo(c.Structure):
    _fields_=[("process",UniqueProcess),("name",w.WCHAR*256),("service",w.WCHAR*64),
        ("kind",c.c_int),("status",w.ULONG),("session",w.DWORD),("restartable",w.BOOL)]

@dataclass(frozen=True)
class Bloqueio:
    """Identidade do processo, incluindo criação para prevenir reutilização de PID."""
    nome: str
    pid: int
    servico: str
    inicio: int
    tipo: int
    sessao: int

    @property
    def elegivel(self):
        """Somente aplicativos de janela principal, nunca serviços ou o WinOptimus."""
        return self.tipo == 1 and not self.servico and self.pid > 4 and self.pid != os.getpid()

def _filetime(v):
    return (v.dwHighDateTime << 32) | v.dwLowDateTime

def identificar(path, detalhado=False):
    """Consulta o Restart Manager; mantém a saída original quando não detalhada."""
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
                rows = [Bloqueio(a.name or a.service or "Processo", a.process.pid, a.service,
                                 _filetime(a.process.started), a.kind, a.session)
                        for a in arr[:count.value]]
                return (rows if detalhado else [(a.nome,a.pid,a.servico) for a in rows]),reason.value
        raise RuntimeError("A lista de processos mudou durante a consulta. Tente novamente.")
    finally:
        rm.RmEndSession(handle)

def fechar_aplicativo(alvo):
    """Solicita WM_CLOSE a uma única janela normal; não termina processos nem fecha handles alheios."""
    if not alvo.elegivel:
        raise ValueError("Processo protegido ou sem janela principal elegível.")
    k=c.WinDLL("kernel32",use_last_error=True)
    u=c.WinDLL("user32",use_last_error=True)
    pd=c.POINTER(w.DWORD)
    ft=c.POINTER(w.FILETIME)
    enumerador=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    assinaturas = (
        (k,"OpenProcess",[w.DWORD,w.BOOL,w.DWORD],w.HANDLE),
        (k,"CloseHandle",[w.HANDLE],w.BOOL),
        (k,"GetProcessTimes",[w.HANDLE,ft,ft,ft,ft],w.BOOL),
        (k,"WaitForSingleObject",[w.HANDLE,w.DWORD],w.DWORD),
        (k,"ProcessIdToSessionId",[w.DWORD,pd],w.BOOL),
        (k,"IsProcessCritical",[w.HANDLE,c.POINTER(w.BOOL)],w.BOOL),
        (k,"QueryFullProcessImageNameW",[w.HANDLE,w.DWORD,w.LPWSTR,pd],w.BOOL),
        (k,"GetWindowsDirectoryW",[w.LPWSTR,w.UINT],w.UINT),
        (u,"EnumWindows",[enumerador,w.LPARAM],w.BOOL),
        (u,"GetWindowThreadProcessId",[w.HWND,pd],w.DWORD),
        (u,"IsWindowVisible",[w.HWND],w.BOOL),
        (u,"GetWindow",[w.HWND,w.UINT],w.HWND),
        (u,"GetShellWindow",[],w.HWND),
        (u,"PostMessageW",[w.HWND,w.UINT,w.WPARAM,w.LPARAM],w.BOOL),
    )
    for dll,nome,args,tipo in assinaturas:
        fn=getattr(dll,nome);fn.argtypes=args;fn.restype=tipo
    # Não pede direitos de terminar o processo, escrever memória ou duplicar handles.
    h=k.OpenProcess(0x1000|0x100000,False,alvo.pid)
    if not h:raise OSError("Não foi possível validar o processo selecionado.")
    try:
        inicio,saida,kernel,user=(w.FILETIME() for _ in range(4))
        if not k.GetProcessTimes(h,c.byref(inicio),c.byref(saida),c.byref(kernel),c.byref(user)) or _filetime(inicio)!=alvo.inicio:
            raise ValueError("O processo mudou desde a consulta. Consulte novamente.")
        sessao=w.DWORD();local=w.DWORD();critico=w.BOOL()
        if (not k.ProcessIdToSessionId(alvo.pid,c.byref(sessao)) or
            not k.ProcessIdToSessionId(os.getpid(),c.byref(local)) or
            sessao.value!=local.value or sessao.value!=alvo.sessao or sessao.value==0 or
            not k.IsProcessCritical(h,c.byref(critico)) or critico.value):
            raise ValueError("Processo crítico, protegido ou de outra sessão.")
        imagem=c.create_unicode_buffer(32768);n=w.DWORD(len(imagem))
        windows=c.create_unicode_buffer(32768)
        tamanho=k.GetWindowsDirectoryW(windows,len(windows))
        if not k.QueryFullProcessImageNameW(h,0,imagem,c.byref(n)) or not 0<tamanho<len(windows):
            raise ValueError("Não foi possível validar o caminho do aplicativo.")
        # Conservador: não fechar executáveis dentro da pasta do Windows.
        exe=os.path.normcase(os.path.realpath(imagem.value))
        raiz=os.path.normcase(os.path.realpath(windows.value))
        if exe==raiz or exe.startswith(raiz+os.sep):
            raise ValueError("Aplicativo do sistema protegido; feche-o manualmente se apropriado.")
        def pid_janela(hwnd):
            pid=w.DWORD()
            if not hwnd or not u.GetWindowThreadProcessId(hwnd,c.byref(pid)):return 0
            return pid.value
        if pid_janela(u.GetShellWindow())==alvo.pid:
            raise ValueError("A interface do Windows não pode ser encerrada por esta ferramenta.")
        janelas=[]
        @enumerador
        def coletar(hwnd,_):
            if pid_janela(hwnd)==alvo.pid and u.IsWindowVisible(hwnd) and not u.GetWindow(hwnd,4):
                janelas.append(hwnd)
            return True
        if not u.EnumWindows(coletar,0) or len(janelas)!=1:
            raise ValueError("Não há uma única janela segura para fechar. Feche o aplicativo manualmente.")
        hwnd=janelas[0]
        if k.WaitForSingleObject(h,0)!=258 or pid_janela(hwnd)!=alvo.pid:
            raise ValueError("O aplicativo mudou ou já foi fechado. Consulte novamente.")
        if not u.PostMessageW(hwnd,0x0010,0,0):
            raise OSError("O Windows não aceitou a solicitação de fechamento.")
    finally:
        k.CloseHandle(h)

def desbloquear(path,alvo):
    """Revalida o bloqueador, pede fechamento e consulta novamente sem alterar o arquivo."""
    if not alvo.elegivel:raise ValueError("Esse processo não pode ser fechado pela ferramenta.")
    rows,reason=identificar(path,detalhado=True)
    atual=next((r for r in rows if (r.pid,r.inicio)==(alvo.pid,alvo.inicio)),None)
    if atual is None:
        return rows,reason,"O processo selecionado não está mais associado ao arquivo."
    if not atual.elegivel:raise ValueError("O processo deixou de ser elegível. Nenhuma ação realizada.")
    fechar_aplicativo(atual)
    # Solicitação não equivale a sucesso: o programa pode pedir para salvar ou recusar o fechamento.
    for _ in range(3):
        time.sleep(1)
        rows,reason=identificar(path,detalhado=True)
        if not any((r.pid,r.inicio)==(alvo.pid,alvo.inicio) for r in rows):break
    if any((r.pid,r.inicio)==(alvo.pid,alvo.inicio) for r in rows):
        msg="O aplicativo ainda utiliza o arquivo. Verifique se ele está pedindo para salvar ou fechar."
    elif rows:
        msg="O aplicativo selecionado não foi mais detectado; outros processos ainda utilizam o arquivo."
    else:
        msg="Nenhum processo bloqueador detectado agora. Tente realizar a operação no arquivo."
    return rows,reason,msg

class TelaBloqueios(QDialog):
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle(tr("Identificar arquivos bloqueados"));self.resize(850,455)
        self.job=None;self.rows=[];self.consultado=""
        layout=QVBoxLayout(self);layout.setContentsMargins(18,16,18,16);layout.setSpacing(10)
        painel(layout,"Identificar arquivos bloqueados","Identifique o aplicativo que usa o arquivo e solicite seu fechamento.","file")
        row=QHBoxLayout();layout.addLayout(row)
        self.path=QLineEdit();self.path.setPlaceholderText("Caminho do arquivo");row.addWidget(self.path,1)
        self.choose=QPushButton(tr("Selecionar arquivo"));self.choose.clicked.connect(self.selecionar);row.addWidget(self.choose)
        self.go=QPushButton(tr("Consultar"));self.go.clicked.connect(self.consultar);row.addWidget(self.go)
        self.table=QTableWidget(0,3);self.table.setHorizontalHeaderLabels(["Aplicativo","PID","Serviço"])
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeToContents)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.table.verticalHeader().hide();self.table.setShowGrid(False);self.table.setAlternatingRowColors(True);self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setSelectionMode(QAbstractItemView.SingleSelection);layout.addWidget(self.table,1)
        self.table.itemSelectionChanged.connect(self.selecao)
        self.path.textChanged.connect(self.selecao)
        self.notice=texto("Selecione o arquivo e clique em Consultar.","sub");self.notice.setWordWrap(True);layout.addWidget(self.notice)
        self.barra=barra_progresso(12,True,False);self.barra.hide();layout.addWidget(self.barra)
        self.close_button=QPushButton(tr("Fechar"));self.close_button.clicked.connect(self.reject)
        self.unlock=QPushButton(tr("Desbloquear arquivo"));self.unlock.setObjectName("blue");self.unlock.setEnabled(False);self.unlock.clicked.connect(self.solicitar)
        rodape=QHBoxLayout();rodape.addStretch();rodape.addWidget(self.unlock);rodape.addWidget(self.close_button);layout.addLayout(rodape)
    def selecionar(self):
        path,_=QFileDialog.getOpenFileName(self,"Selecionar arquivo")
        if path:self.path.setText(path)
    def alvo(self):
        """Retorna somente a seleção atual, associada ao caminho consultado."""
        row=self.table.currentRow()
        if self.path.text().strip()==self.consultado and 0<=row<len(self.rows) and self.table.selectedItems():
            return self.rows[row]
        return None
    def selecao(self):
        """Desabilita ações sobre resultados antigos e processos não elegíveis."""
        alvo=self.alvo()
        self.unlock.setEnabled(not self.job and alvo is not None and alvo.elegivel)
    def iniciar(self,fn,mensagem):
        """Executa consulta ou fechamento em segundo plano; sem porcentagem fictícia."""
        self.notice.setText(mensagem);self.barra.show()
        self.job=Tarefa(fn,self)
        for control in (self.go,self.choose,self.path,self.close_button,self.unlock,self.table):control.setEnabled(False)
        self.job.resultado.connect(self.resultado);self.job.finished.connect(self.fim);self.job.start()
    def consultar(self):
        """Descarta a seleção anterior antes da nova consulta."""
        if self.job:return
        path=self.path.text().strip()
        self.rows=[];self.consultado=path;self.table.setRowCount(0)
        self.iniciar(lambda:identificar(path,detalhado=True),"Consultando…")
    def solicitar(self):
        """Confirma uma única ação não forçada sobre o aplicativo escolhido."""
        alvo=self.alvo()
        if self.job or not alvo or not alvo.elegivel:return
        path=self.consultado
        if not confirmar(self,f"Solicitar fechamento de {alvo.nome} (PID {alvo.pid})?\n"
                         "Salve o trabalho antes de continuar. O aplicativo pode abrir uma confirmação própria.",
                         "Desbloquear arquivo"):return
        self.iniciar(lambda:desbloquear(path,alvo),"Solicitando fechamento e verificando o arquivo…")
    def resultado(self,result):
        """Atualiza lista e mensagem sem confundir solicitação com desbloqueio confirmado."""
        if isinstance(result,Exception):self.notice.setText(str(result));return
        rows,reason=result[:2];self.rows=rows;self.table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,value in enumerate((row.nome,row.pid,row.servico or "—")):
                item=QTableWidgetItem(str(value));item.setToolTip(str(value));self.table.setItem(i,j,item)
        self.table.clearSelection()
        colunas_legiveis(self.table,0,{1:95,2:180})
        msg=result[2] if len(result)>2 else (f"{len(rows)} processo(s) identificado(s). Selecione um aplicativo para tentar liberar o arquivo." if rows else "Nenhum processo identificado. Isso não garante que o arquivo esteja desbloqueado.")
        self.notice.setText(msg+(" O Windows sinalizou uma condição que pode exigir reinício." if reason else ""))
    def fim(self):
        """Restaura controles ao terminar, inclusive em caso de erro."""
        self.job.deleteLater();self.job=None;self.barra.hide()
        for control in (self.go,self.choose,self.path,self.close_button,self.table):control.setEnabled(True)
        self.selecao()
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)

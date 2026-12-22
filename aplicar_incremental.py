"""Executado pelo mesmo binário em modo auxiliar; sem interface/instalação extra."""
import ctypes
import hashlib
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

import psutil
from incremental import MANIFEST, MAX_MANIFEST, active, atomic, reparse, verify_slot
from estrutura import pasta_app

LOCK = r"Local\WinOptimus.Update.RaimundoAlexandre"

class Mutex:
    def __enter__(self):
        self.k = ctypes.WinDLL("kernel32",use_last_error=True)
        self.k.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p]
        self.k.CreateMutexW.restype=ctypes.c_void_p
        self.k.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint]
        self.k.ReleaseMutex.argtypes=[ctypes.c_void_p]
        self.k.CloseHandle.argtypes=[ctypes.c_void_p]
        self.h=self.k.CreateMutexW(None,False,LOCK)
        if not self.h: raise ctypes.WinError(ctypes.get_last_error())
        if self.k.WaitForSingleObject(self.h,0) not in (0,0x80):
            self.k.CloseHandle(self.h)
            raise RuntimeError("Já existe uma atualização em andamento")
        return self
    def __exit__(self,*_):
        self.k.ReleaseMutex(self.h); self.k.CloseHandle(self.h)

def marker(root,token,kind):
    if not re.fullmatch(r"[0-9a-f]{32}",token): raise ValueError("Token inválido")
    return root/"App"/(kind+"-"+token)

def start_helper(slot, tag, digest):
    root=pasta_app()
    a=active(root)
    if slot!=a.parent/("B" if a.name=="A" else "A"):
        raise RuntimeError("Destino de atualização inválido")
    token=secrets.token_hex(16)
    ready=marker(root,token,"helper")
    p=subprocess.Popen([sys.executable,"--apply-incremental",str(os.getpid()),str(psutil.Process().create_time()),slot.name,tag,digest,token],
                       cwd=str(root),creationflags=subprocess.CREATE_NO_WINDOW,close_fds=True)
    end=time.monotonic()+10
    while time.monotonic()<end:
        if ready.is_file(): return
        if p.poll() is not None: break
        time.sleep(.05)
    if p.poll() is None: p.terminate()
    ready.unlink(missing_ok=True)
    raise RuntimeError("Não foi possível preparar o componente de atualização")

def apply(args):
    root=pasta_app()
    parent_id,created,slot,tag,digest,token=args
    ready=marker(root,token,"helper"); health=marker(root,token,"health")
    result=marker(root,token,"commit")
    candidate=None; old=None; closed=False; committed=False
    try:
        with Mutex():
            old=active(root)
            if Path(sys.executable).parent!=old or slot not in ("A","B") or slot==old.name: raise ValueError("Geração inválida")
            new=old.parent/slot
            manifest=new/MANIFEST
            if reparse(new) or reparse(manifest):raise ValueError("Manifesto redirecionado")
            with manifest.open("rb") as stream:raw=stream.read(MAX_MANIFEST+1)
            if len(raw)>MAX_MANIFEST:raise ValueError("Manifesto grande demais")
            if hashlib.sha256(raw).hexdigest()!=digest: raise ValueError("Manifesto alterado")
            parent=psutil.Process(int(parent_id))
            if abs(parent.create_time()-float(created))>.01: raise ValueError("Processo original não encontrado")
            atomic(ready,b"ready")
            parent.wait(timeout=90)
            closed=True
            verify_slot(new,raw,tag)
            candidate=subprocess.Popen([str(new/"WinOptimus.exe"),"--update-probe",token,tag],cwd=str(root),close_fds=True)
            deadline=time.monotonic()+45
            while time.monotonic()<deadline and candidate.poll() is None:
                if health.is_file() and health.read_text("ascii")==tag:
                    # Só agora o novo aplicativo é considerado ativo. Uma queda
                    # de energia antes deste ponto mantém a geração anterior.
                    atomic(old.parent/"current.txt",(slot+"\n").encode("ascii"))
                    committed=True
                    atomic(result,b"ok")
                    break
                time.sleep(.2)
            if not committed: raise RuntimeError("A nova versão não iniciou corretamente")
        return 0
    except Exception as e:
        if not committed:
            if candidate is not None and candidate.poll() is None:
                candidate.terminate()
                try: candidate.wait(10)
                except subprocess.TimeoutExpired: pass
            if closed and old is not None:
                subprocess.Popen([str(old/"WinOptimus.exe")],cwd=str(root),close_fds=True)
        ctypes.windll.user32.MessageBoxW(None,("Atualização concluída, mas reabra o WinOptimus." if committed else "Atualização interrompida. A versão anterior foi mantida.")+"\n"+str(e),"WinOptimus",48)
        return 1
    finally:
        ready.unlink(missing_ok=True)
        health.unlink(missing_ok=True)
        # A confirmação é consumida pela nova instância.
        if not committed: result.unlink(missing_ok=True)

def probe(win,app,token,tag):
    from PySide6.QtCore import QTimer
    from versao import VERSION
    root=pasta_app()
    if tag!="v"+VERSION or not re.fullmatch(r"[0-9a-f]{32}",token):
        raise ValueError("Versão candidata incompatível")
    health=marker(root,token,"health"); result=marker(root,token,"commit")
    win.setEnabled(False)
    def ready():
        atomic(health,tag.encode("ascii"))
    QTimer.singleShot(1200,ready)
    timer=QTimer(win)
    started=time.monotonic()
    def check():
        # Se o auxiliar cair após gravar o ponteiro, a geração já é válida.
        if active(root)==Path(sys.executable).parent:
            timer.stop(); result.unlink(missing_ok=True); win.setEnabled(True)
        elif time.monotonic()-started>65:
            timer.stop(); app.quit()
    timer.timeout.connect(check); timer.start(250)

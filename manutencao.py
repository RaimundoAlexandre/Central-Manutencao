"""Operações adicionais com escopo explícito; nenhuma é executada ao iniciar."""
import os
import re
import ctypes
from pathlib import Path

from sistema import SYS, run, read_json, ps, psutil


def memoria():
    m = psutil.virtual_memory()
    processos = sorted(
        (p.info for p in psutil.process_iter(["name", "memory_info"]) if p.info.get("memory_info")),
        key=lambda p: p["memory_info"].rss, reverse=True
    )[:15]
    linhas = [f"RAM disponível: {m.available / 2**30:.2f} GiB de {m.total / 2**30:.2f} GiB",
              f"Uso atual: {m.percent}%", "", "Processos com maior memória residente:"]
    linhas += [f"{p['name']} — {p['memory_info'].rss / 2**20:.0f} MiB" for p in processos]
    linhas += ["", "Feche aplicativos que não estiver usando. O Windows gerencia o cache automaticamente."]
    return "Consultado", "\n".join(linhas)


def programas():
    return read_json(r"""
    $paths=@('HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
             'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
             'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*')
    $p=@(Get-ItemProperty $paths -ErrorAction SilentlyContinue | Where-Object {$_.DisplayName -and -not $_.SystemComponent} |
      Sort-Object DisplayName | Select-Object DisplayName,DisplayVersion,Publisher,EstimatedSize)
    ConvertTo-Json -InputObject $p -Compress
    """)


def wifi_lista():
    return run([SYS / "netsh.exe", "wlan", "show", "profiles"], timeout=30)


def wifi_perfil(nome):
    if not nome.strip() or any(c in nome for c in '\r\n\0'):
        raise ValueError("Nome inválido.")
    return run([SYS / "netsh.exe", "wlan", "show", "profile", "name=" + nome, "key=clear"], timeout=30)


def explorer_reparar():
    # Limite ao Explorer da sessão atual, mantendo os outros usuários intactos.
    script = """
    $sessao=(Get-Process -Id $PID).SessionId
    $p=@(Get-Process explorer -ErrorAction SilentlyContinue | Where-Object {$_.SessionId -eq $sessao})
    if(-not $p){throw 'Explorer indisponível nesta sessão.'}
    $p | Stop-Process -Force
    Start-Process explorer.exe
    """
    return "Solicitado", ps(script, 30) or "Reinício do Explorer solicitado."


def registros_programas(rows):
    return [("Aplicativos", str(r.get("DisplayName", "")), str(i),
             " • ".join([str(r.get("DisplayVersion") or "Versão não informada"),
                         str(r.get("Publisher") or "Fabricante não informado"),
                         f"{r['EstimatedSize']/1024:.1f} MiB" if isinstance(r.get("EstimatedSize"), (int,float)) else "Tamanho não informado"]))
            for i, r in enumerate(rows)]


def atualizar_icones():
    exe = SYS / "ie4uinit.exe"
    if not exe.is_file():
        raise RuntimeError("Atualização de ícones indisponível neste Windows.")
    run([exe, "-show"], timeout=30)
    return "Solicitado", "Atualização dos ícones solicitada."

# Somente janelas visíveis de aplicativos da conta atual; não encerrar
# processos por nome, serviços, Windows, nem usar TerminateProcess.
def janelas_usuario():
    if os.name != "nt": return []
    import ctypes.wintypes as wt
    u=ctypes.windll.user32
    u.IsWindowVisible.argtypes=[wt.HWND]
    u.GetWindowTextLengthW.argtypes=[wt.HWND]
    u.GetWindowThreadProcessId.argtypes=[wt.HWND,ctypes.POINTER(wt.DWORD)]
    callback=ctypes.WINFUNCTYPE(wt.BOOL,wt.HWND,wt.LPARAM)
    rows=[]
    @callback
    def visit(hwnd,_):
        if u.IsWindowVisible(hwnd) and u.GetWindowTextLengthW(hwnd)>0:
            pid=wt.DWORD()
            u.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
            rows.append((int(hwnd),pid.value))
        return True
    u.EnumWindows(visit,0)
    return rows

def memoria_aplicativos():
    """Agrupa RSS por executável; soma pode incluir memória compartilhada."""
    me=psutil.Process()
    user=me.username().casefold()
    excluded={me.pid,*[p.pid for p in me.parents()],*[p.pid for p in me.children(recursive=True)]}
    win=Path(os.getenv("SystemRoot","C:/Windows"))
    windows={}
    for hwnd,pid in janelas_usuario(): windows.setdefault(pid,[]).append(hwnd)
    groups={}
    for p in psutil.process_iter(["pid","exe","username","memory_info","create_time"]):
        try:
            i=p.info
            if i["pid"] in excluded or not i["exe"] or not i["username"] or i["username"].casefold()!=user or not i["memory_info"]: continue
            exe=Path(i["exe"])
            if exe.is_relative_to(win) or exe.name.casefold() in {"winoptimus.exe","explorer.exe","taskmgr.exe","systemsettings.exe","applicationframehost.exe"}: continue
            key=str(exe).casefold()
            g=groups.setdefault(key,{"nome":exe.stem,"exe":str(exe),"mem":0,"windows":[]})
            g["mem"]+=i["memory_info"].rss
            for hwnd in windows.get(p.pid,[]): g["windows"].append((hwnd,p.pid,i["create_time"]))
        except (psutil.Error,OSError,ValueError): continue
    return sorted((g for g in groups.values() if g["windows"]),key=lambda g:g["mem"],reverse=True)

def fechar_aplicativos(grupos):
    import ctypes.wintypes as wt
    import time
    before=psutil.virtual_memory()
    # Recalcula permissões e identidade antes de enviar WM_CLOSE.
    current={g["exe"].casefold():g for g in memoria_aplicativos()}
    u=ctypes.windll.user32
    u.PostMessageW.argtypes=[wt.HWND,wt.UINT,wt.WPARAM,wt.LPARAM]
    sent=[]
    skipped=[]
    for g in grupos:
        novo=current.get(g["exe"].casefold())
        ok=False
        if novo is not None:
            for h,p,t in set(g["windows"]) & set(novo["windows"]):
                try:
                    if abs(psutil.Process(p).create_time()-t)>.01: continue
                    if u.PostMessageW(h,0x0010,0,0): ok=True
                except (psutil.Error,OSError): pass
        (sent if ok else skipped).append(g["nome"])
    time.sleep(2)
    after=psutil.virtual_memory()
    return "Solicitado", ("Fechamento normal solicitado: "+(", ".join(sent) or "nenhum")+
        "\nNão solicitados: "+(", ".join(skipped) or "nenhum")+
        f"\nRAM disponível antes: {before.available/2**30:.2f} GiB\nRAM disponível após 2 segundos: {after.available/2**30:.2f} GiB"+
        "\nOs programas podem pedir para salvar ou permanecer abertos. Nenhum processo foi encerrado à força.")

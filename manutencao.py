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

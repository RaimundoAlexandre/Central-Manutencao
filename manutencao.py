"""Operações adicionais com escopo explícito; nenhuma é executada ao iniciar."""

from sistema import SYS, run, read_json, ps


def programas():
    return read_json(r"""
    $ErrorActionPreference='Stop'
    $paths=@('HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall',
             'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall',
             'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall',
             'HKCU:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall')
    $p=@(foreach($path in $paths){if(Test-Path -LiteralPath $path){Get-ChildItem -LiteralPath $path | ForEach-Object {Get-ItemProperty -LiteralPath $_.PSPath} | Where-Object {$_.DisplayName -and -not $_.SystemComponent} | Select-Object DisplayName,DisplayVersion,Publisher,EstimatedSize,InstallDate,InstallLocation,PSPath,PSChildName,UninstallString,WindowsInstaller}})
    $p=@($p | Sort-Object DisplayName)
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


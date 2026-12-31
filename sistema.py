import os, sys, subprocess as sp, ctypes, time, json, base64
from pathlib import Path
import psutil

ASSETS = Path(__file__).resolve().parent
from estrutura import pasta_app
ROOT = pasta_app()
SYS = Path(os.getenv("SystemRoot", "C:/Windows")) / "System32"
DRIVE = SYS.drive or "C:"
PS = SYS / "WindowsPowerShell/v1.0/powershell.exe"


def admin():
    if sys.platform != "win32":
        raise SystemExit("Requer Windows.")
    shell = ctypes.windll.shell32
    if not shell.IsUserAnAdmin():
        if not getattr(sys, "frozen", False):
            result = shell.ShellExecuteW(
                None,
                "runas",
                sys.executable,
                sp.list2cmdline([str(ASSETS / "central.py")]),
                str(ROOT),
                1,
            )
            if result > 32:
                raise SystemExit
        ctypes.windll.user32.MessageBoxW(
            None, "É necessário autorizar a execução como administrador.", "Central", 48
        )
        raise SystemExit(1)
    shell.SetCurrentProcessExplicitAppUserModelID("RaimundoAlexandre.Central.1")


def run(args, utf=False, timeout=None):
    r = sp.run(
        args,
        cwd=SYS,
        stdout=sp.PIPE,
        stdin=sp.DEVNULL,
        stderr=sp.PIPE if utf else sp.STDOUT,
        timeout=timeout,
        creationflags=sp.CREATE_NO_WINDOW,
    )
    raw = r.stdout
    if r.returncode and r.stderr:
        raw += r.stderr
    enc = "utf-8-sig" if utf else ("utf-16le" if b"\0" in raw[:100] else "oem")
    s = raw.decode(enc, errors="replace").replace("\0", "").strip()
    if r.returncode:
        raise RuntimeError(
            f"Código {r.returncode}. Consulte a saída.\n{s}"
        )
    return s


def ps(script, timeout=None):
    script = (
        "$ProgressPreference='SilentlyContinue';$WarningPreference='SilentlyContinue';$ErrorActionPreference='Stop';[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
        + script
    )
    return run(
        [
            PS,
            "-NoProfile",
            "-NonInteractive",
            "-EncodedCommand",
            base64.b64encode(script.encode("utf-16le")).decode(),
        ],
        True,
        timeout,
    )


def read_json(script):
    raw = ps(script, 30).strip().lstrip("\ufeff")
    try:
        return json.loads(raw)
    except ValueError:
        raise RuntimeError(
            "O Windows não retornou dados válidos. Confira a disponibilidade do PowerShell e do serviço WMI."
        ) from None


def inventory():
    import platform

    result = {
        "Windows": platform.platform(),
        "CPU": platform.processor() or "N/D",
        "GPU": "N/D",
        "RAM": f"{psutil.virtual_memory().total/2**30:.1f} GiB",
    }
    try:
        data = cim()
        result.update({k: v for k, v in data.items() if str(v or "").strip(" |")})
    except Exception as e:
        result["Consulta parcial"] = str(e)[:350]
    return result


def cim():
    return read_json("""
    $ErrorActionPreference='SilentlyContinue'
    $o=Get-CimInstance Win32_OperatingSystem
    $c=Get-CimInstance Win32_Processor|select -First 1
    $g=Get-CimInstance Win32_VideoController
    $b=Get-CimInstance Win32_BaseBoard|select -First 1
    $f=Get-CimInstance Win32_BIOS
    [ordered]@{
      Windows="$($o.Caption) | $($o.OSArchitecture) | $($o.Version)"
      CPU="$($c.Name) | $($c.NumberOfCores) núcleos | $($c.NumberOfLogicalProcessors) threads | $($c.MaxClockSpeed) MHz"
      GPU=(($g|%{"$($_.Name) | driver $($_.DriverVersion)"}) -join ', ')
      'Placa-mãe'="$($b.Manufacturer) $($b.Product)"
      BIOS="$($f.Manufacturer) $($f.SMBIOSBIOSVersion) $($f.ReleaseDate)"
      RAM=((Get-CimInstance Win32_PhysicalMemory|%{"$($_.Capacity/1GB) GB $($_.Speed) MT/s"}) -join ', ')
      Discos=((Get-CimInstance Win32_DiskDrive|%{"$($_.Model) $([math]::Round($_.Size/1GB)) GiB"}) -join ', ')
      Rede=((Get-NetAdapter|%{"$($_.Name) / $($_.InterfaceDescription) / $($_.LinkSpeed)"}) -join ', ')
    }|ConvertTo-Json -Compress
    """)


def gpu():
    """NVML fornece sensores reais NVIDIA; contadores WDDM são alternativa de uso."""
    from gpu_sensores import nvml
    dados=nvml()
    if dados.get("uso") is not None:return dados
    try:
        wddm=read_json("""
        $engines=@(Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine -ErrorAction Stop |
            Where-Object {$_.Name -match '_luid_.*_phys_.*_eng_' -and $null -ne $_.UtilizationPercentage})
        $val=$null
        if($engines.Count -gt 0){
          $val=($engines | Group-Object {$_.Name -replace '^.*?_luid_', ''} |
            ForEach-Object {($_.Group | Measure-Object UtilizationPercentage -Sum).Sum} |
            Measure-Object -Maximum).Maximum
        }
        @{uso=$val}|ConvertTo-Json -Compress
        """)
        if isinstance(wddm,dict) and isinstance(wddm.get("uso"),(int,float)):
            dados["uso"]=min(100,max(0,wddm["uso"]))
    except Exception:pass
    return dados


PAGES = [
    "Início",
    "Diagnóstico",
    "Limpeza",
    "Otimização",
    "Rede",
    "Ferramentas",
    "Histórico",
    "Configurações",
    "Sobre",
]
GROUPS = {
    1: {
        "Hardware": "info",
        "Verificar SFC": "!sfc.exe /verifyonly",
        "Reparar SFC": "!sfc.exe /scannow",
        "Verificar DISM": "!Dism.exe /Online /Cleanup-Image /ScanHealth",
        "Reparar DISM": "restore",
        "Verificar disco": f"!chkdsk.exe {DRIVE} /scan",
        "Memória RAM": "mdsched.exe",
        "Confiabilidade": "perfmon.exe /rel",
        "Eventos": "eventvwr.msc",
        "Informações do sistema": "msinfo32.exe",
        "DirectX • diagnóstico": "dxdiag.exe",
        "Ativação": "!cscript.exe //nologo slmgr.vbs /xpr",
        "Segurança": "windowsdefender:",
        "Verificação rápida": "$Start-MpScan -ScanType QuickScan",
        "Ponto de restauração": "$Checkpoint-Computer -Description 'Central de Manutenção' -RestorePointType MODIFY_SETTINGS; Get-ComputerRestorePoint|Sort-Object SequenceNumber|Select-Object -Last 1|Format-List Description,CreationTime",
    },
    2: {
        "Arquivos temporários": "ms-settings:storagesense",
        "Pasta temporária": "temp",
        "Temporários Windows": "wtemp",
        "Limpeza de disco": "cleanmgr.exe",
        "Esvaziar lixeira": "$Clear-RecycleBin -Force",
        "Cache da Store": "cache_store",
    },
    3: {
        "Inicialização": "ms-settings:startupapps",
        "Planos de energia": "power",
        "Tela e suspensão": "ms-settings:powersleep",
        "Ajustar ou restaurar plano": "control.exe powercfg.cpl,,1",
        "Diagnóstico energético": "energy",
        "Modo de Jogo": "ms-settings:gaming-gamemode",
        "Xbox Game Bar": "ms-settings:gaming-gamebar",
        "Capturas": "ms-settings:gaming-gamedvr",
        "Gráficos e HAGS": "ms-settings:display-advancedgraphics",
    },
    4: {
        "Adaptadores": "$Get-NetAdapter|Format-Table Name,Status,LinkSpeed,InterfaceDescription -AutoSize|Out-String -Width 180",
        "Estatísticas": "$Get-NetAdapterStatistics|Format-List",
        "Limpar cache DNS": "!ipconfig.exe /flushdns",
        "DNS e conexões": "ncpa.cpl",
        "Ping": "ping",
        "Rotas": "tracert",
        "Configuração IP": "!ipconfig.exe /all",
        "Conexões ativas": "!netstat.exe -ano",
        "Endereços MAC": "!getmac.exe /v",
        "Propriedades avançadas": "advanced",
        "Economia de energia": "devmgmt.msc",
        "Salvar ajustes atuais": "backup",
    },
    5: {
        "Gerenciador de tarefas": "Taskmgr.exe",
        "Dispositivos": "devmgmt.msc",
        "Recursos": "resmon.exe",
        "Serviços": "services.msc",
        "Agendador": "taskschd.msc",
        "Windows Update": "ms-settings:windowsupdate",
        "Programas": "appwiz.cpl",
        "Recursos opcionais": "OptionalFeatures.exe",
        "Agendar desligamento": "shutdown",
        "Cancelar desligamento": "!shutdown.exe /a",
        "3DP Chip": "chip",
        "Instalador DirectX": "directx",
    },
    7: {
        "Pasta do aplicativo": "root",
        "Ferramentas locais": "tools",
        "Dados e histórico": "data",
    },
}
GROUPS[3].pop("Capturas")
GROUPS[3].pop("Ajustar ou restaurar plano")
GROUPS[4].pop("Economia de energia")
GROUPS[4]["Rotas de rede"] = GROUPS[4].pop("Rotas")
GROUPS[1]["Versão do Windows"] = "winver.exe"
GROUPS[2]["Pasta Prefetch"] = "prefetch"
GROUPS[3]["Hibernação"] = "hibernate"
GROUPS[5].update(
    {
        "Painel de Controle": "control.exe",
        "Propriedades do sistema": "sysdm.cpl",
        "Som": "mmsys.cpl",
    }
)
PAGES.insert(5, "Programas")
GROUPS[6] = GROUPS.pop(5)
GROUPS[8] = GROUPS.pop(7)
GROUPS[5] = {
    "Desinstalar programas": GROUPS[6].pop("Programas"),
    "Programas instalados": "list",
    "Instalar com WinGet": "install",
    "Atualizar com WinGet": "upgrade",
    "Buscar pacote": "search",
}
GROUPS[6]["Políticas de grupo"] = "politicas"
for key in ("Adaptadores", "DNS e conexões", "Configuração IP", "Endereços MAC", "Salvar ajustes atuais"):
    GROUPS[4].pop(key)
GROUPS[4]["Adaptadores de rede"] = "ncpa.cpl"
GROUPS[4]["Informações de rede"] = "backup"
GROUPS[1].update({"Saúde dos discos": "discos", "Remover malware": "mrt.exe"})
GROUPS[2]["Analisar armazenamento"] = "armazenamento"
GROUPS[3]["Verificar e Reparar Windows"] = "diagnostico"
GROUPS[4]["Diagnosticar rede"] = "diagnostico_rede"
GROUPS[6]["Gerar QR Code"] = "qr"
GROUPS[3]["Manutenção personalizada"] = "fila"
GROUPS[2]["Limpeza seletiva"] = "limpeza_seletiva"
GROUPS[2]["Corrigir referências do registro"] = "registro"
GROUPS[3].update({"Avaliar desempenho do computador": "winsat", "Reparar barra de tarefas": "explorer", "Atualizar ícones": "icones"})
GROUPS[4]["Consultar senhas Wi-Fi"] = "wifi"
GROUPS[5].update({"Detalhes dos aplicativos": "programas", "Desinstalar com WinGet": "uninstall", "Revisar resíduos de aplicativos": "residuos"})
GROUPS[6].update({"Vídeos e áudios": "midia", "Navegação privada com Tor": "tor", "Recuperar arquivos apagados": "winfr"})
GROUPS[6].update({"Configurações do mouse": "main.cpl", "Privacidade do Windows e Office": "privacidade_windows"})
GROUPS[5]["Aplicativos nativos"] = "apps_nativos"
GROUPS[6].update({"Buscar arquivos": "buscar_arquivos", "Identificar arquivos bloqueados": "arquivos_bloqueados"})
# Unificar o acesso às operações de integridade, mantendo as rotinas internas.
for _nome in ("Verificar SFC","Reparar SFC","Verificar DISM","Reparar DISM"):
    GROUPS[1].pop(_nome)
GROUPS[1].update({"Verificar integridade":"integridade_windows", "Reparar Windows":"reparar_windows",
                  "Reparar disco":"reparar_disco", "Recuperação do Windows":"recuperacao_windows"})
GROUPS[3].pop("Verificar e Reparar Windows")
GROUPS[2]["Limpeza de componentes"]="componentes"
GROUPS[6].pop("Gerenciador de tarefas", None)
GROUPS[6]["Atualizar DirectX"]=GROUPS[6].pop("Instalador DirectX")
# As ações internas permanecem disponíveis através dos novos gerenciadores.
for _nome in ("Desinstalar programas","Programas instalados","Atualizar com WinGet","Detalhes dos aplicativos","Desinstalar com WinGet"):
    GROUPS[5].pop(_nome,None)
GROUPS[5]["Gerenciar aplicativos"]="programas"
GROUPS[5]["Instalar aplicativos"]=GROUPS[5].pop("Instalar com WinGet")
GROUPS[5].pop("Revisar resíduos de aplicativos",None)
for _nome in ("Arquivos temporários","Pasta temporária","Temporários Windows","Limpeza de disco","Esvaziar lixeira","Cache da Store","Pasta Prefetch","Limpeza seletiva","Limpeza de componentes"):
    GROUPS[2].pop(_nome,None)
GROUPS[2]["Limpeza completa"]="limpeza_completa"


GROUPS[3].update({"Energia":"energia_painel","Jogos e gráficos":"jogos_painel","Reparar interface":"interface_painel"})
GROUPS[6].update({"Conversor de arquivos":"conversor","Renomear arquivos em lote":"renomear_lote"})
GROUPS[4]["Dispositivos da rede local"]="rede_local"
GROUPS[1]["Testar teclado e mouse"]="testar_perifericos"
ACTIONS = {k: v for g in GROUPS.values() for k, v in g.items()}
ACTIONS["Analisar proteção"]="protecao_auditoria"
GROUPS[5].pop("Buscar pacote")
# Os comandos antigos permanecem no catálogo interno para compatibilidade de favoritos.
for _nome in ("Planos de energia","Tela e suspensão","Diagnóstico energético","Hibernação",
              "Modo de Jogo","Xbox Game Bar","Gráficos e HAGS","Reparar barra de tarefas","Atualizar ícones"):
    GROUPS[3].pop(_nome,None)
# O catálogo de comandos acima permanece intacto. A organização visual é
# derivada de IDs estáveis e validada contra todas as chaves originais.
from catalogo_acoes import PAGINAS, agrupar
PAGES = [nome for _,nome,_ in PAGINAS]
GROUPS = agrupar(ACTIONS)
DATA = ROOT / "Dados"


def launch(cmd):
    if cmd == "prefetch":
        os.startfile(str(SYS.parent / "Prefetch"))
        return "Solicitado", "Prefetch"
    if cmd.startswith("!"):
        args = cmd[1:].split()
        return "Executado", run([SYS / args[0], *args[1:]])
    if cmd.startswith("$"):
        return "Executado", ps(cmd[1:])
    if cmd == "restore":
        check = ps(
            "(Repair-WindowsImage -Online -ScanHealth).ImageHealthState.ToString()"
        )
        if check != "Repairable":
            return "Sem reparo", "Estado da imagem: " + check
        return "Executado", run(
            [SYS / "Dism.exe", "/Online", "/Cleanup-Image", "/RestoreHealth"]
        )
    if cmd == "energy":
        dest = DATA / time.strftime("energia-%Y%m%d-%H%M%S.html")
        DATA.mkdir(exist_ok=True)
        out = run([SYS / "powercfg.exe", "/energy", "/output", dest])
        if not dest.is_file():
            raise RuntimeError("Relatório não encontrado.")
        return "Relatório", out.replace(
            str(dest), ""
        ).strip() + "\n" + str(dest)
    if cmd == "backup":
        content = run([SYS / "ipconfig.exe", "/all"]) + "\n\n" + run([SYS / "getmac.exe", "/v"]) + "\n\n" + ps(
            "Get-NetAdapter|Format-Table Name,Status,LinkSpeed,InterfaceDescription;Get-NetAdapterAdvancedProperty|Format-List Name,DisplayName,DisplayValue,RegistryKeyword,RegistryValue;Get-DnsClientServerAddress|Format-List;Get-NetAdapterPowerManagement -ErrorAction SilentlyContinue|Format-List"
        )
        DATA.mkdir(exist_ok=True)
        file = DATA / time.strftime("rede-%Y%m%d-%H%M%S.txt")
        file.write_text(content, encoding="utf-8-sig")
        return (
            "Salvo",
            str(file) + "\n" + content,
        )
    if cmd.startswith(("ms-settings:", "windowsdefender:")):
        os.startfile(cmd)
    elif cmd in ("root", "data", "tools", "temp", "wtemp"):
        dest = dict(
            root=ROOT,
            data=DATA,
            tools=ROOT / "Ferramentas",
            temp=Path(os.environ["TEMP"]),
            wtemp=SYS.parent / "Temp",
        )[cmd]
        if cmd in ("tools", "data"):
            dest.mkdir(exist_ok=True)
        os.startfile(str(dest))
    else:
        exe, *args = cmd.split()
        if exe.endswith(".msc"):
            if not (SYS / exe).is_file():
                raise RuntimeError("Ferramenta indisponível nesta edição do Windows: " + exe)
            args = [str(SYS / exe)]
            exe = "mmc.exe"
        elif exe.endswith(".cpl"):
            args = [str(SYS / exe)]
            exe = "control.exe"
        sp.Popen([SYS / exe, *args], cwd=SYS)
    return "Solicitado", cmd


import re

GUID = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"


def plans(text):
    return re.findall(
        "("
        + GUID
        + r")\s+\(([^\r\n]+)\)[ \t]*(\*?)",
        text,
    )


def activate(guid, name):
    run([SYS / "powercfg.exe", "/setactive", guid])
    if guid.lower() not in run([SYS / "powercfg.exe", "/getactivescheme"]).lower():
        raise RuntimeError("Não foi possível confirmar a troca do plano.")
    return "Executado", name + " • Plano aplicado com sucesso!"


def package(mode, term, timeout=None):
    """Comando WinGet existente; consultas opcionais podem ter prazo limite."""
    exe = Path(os.environ["LOCALAPPDATA"]) / "Microsoft/WindowsApps/winget.exe"
    if not exe.exists():
        raise RuntimeError(
            "WinGet indisponível nesta conta. Confira o Instalador de Aplicativo da Microsoft."
        )
    args = [exe, mode]
    if mode == "search" and term:
        args += ["--query", term]
    if mode == "search" and not term:
        args += ["--query", ""]
    if mode in ("install", "upgrade", "uninstall") and term:
        args += ["--id", term, "--exact", "--interactive"]
    args += ["--source", "winget"]
    argumentos=args+["--disable-interactivity"]
    saida=run(argumentos,True,timeout=timeout) if timeout is not None else run(argumentos,True)
    return "Executado", saida


def advanced():
    return read_json("""
    $items=foreach($a in @(Get-NetAdapter -Physical)){
      foreach($p in (Get-NetAdapterAdvancedProperty -Name ([WildcardPattern]::Escape($a.Name)) -ErrorAction SilentlyContinue)){
        if($p.RegistryKeyword -match '^[*]?(SpeedDuplex|JumboPacket|ReceiveBuffers|TransmitBuffers)$'){
          [pscustomobject]@{adapter=$a.Name;key=$p.RegistryKeyword;label=$p.DisplayName;value=$p.DisplayValue;
          choices=@($p.ValidDisplayValues);min=$p.NumericParameterMinValue;max=$p.NumericParameterMaxValue;step=$p.NumericParameterStepValue}
        }
      }
    }
    ConvertTo-Json -InputObject @($items) -Depth 5 -Compress
    """)


def change_net(item, new):
    old = str(item["value"])

    def literal(x):
        return "'" + str(x).replace("'", "''") + "'"

    if not new or not old or old == "None":
        raise ValueError("Valor ausente.")
    folder = DATA / "Rede"
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f"{time.time_ns()}.json"
    dest.write_text(
        json.dumps(dict(item, novo=new), ensure_ascii=False, indent=2), encoding="utf8"
    )
    script = f"""
    $name=[WildcardPattern]::Escape({literal(item['adapter'])})
    $key={literal(item['key'])}
    $prop=Get-NetAdapterAdvancedProperty -Name $name | Where-Object {{$_.RegistryKeyword -eq $key}}
    if(@($prop).Count -ne 1 -or $prop.DisplayValue -ne {literal(old)}){{throw 'Valor alterado. Consulte novamente.'}}
    $prop | Set-NetAdapterAdvancedProperty -DisplayValue {literal(new)} -Confirm:$false
    """
    ps(script)
    for i in range(4):
        time.sleep(1)
        if any(
            p["adapter"] == item["adapter"]
            and p["key"] == item["key"]
            and str(p["value"]) == new
            for p in advanced()
        ):
            return (
                "Executado",
                f"Ajuste confirmado. Valor anterior: {old}. Para reverter, selecione esse valor novamente.\n{dest}",
            )
    raise RuntimeError(
        f"Não foi possível confirmar a alteração. Confira o adaptador. Cópia em {dest}"
    )


def package_rows(mode, term="", timeout=None):
    # WinGet emits fixed-width columns; locate columns by header positions.
    output = (package(mode, term, timeout=timeout) if timeout is not None else package(mode, term))[1]
    lines = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", output).splitlines()
    for i, line in enumerate(lines):
        if re.fullmatch(r"\s*-{5,}\s*", line) and i:
            header = lines[i-1]
            cols = list(re.finditer(r"\S+(?: \S+)*", header))
            if len(cols) < 3:
                continue
            rows = []
            inicio, fim = cols[1].start(), cols[2].start()
            for row in lines[i+1:]:
                # Uma linha desalinhada pode transformar parte do ID em outro pacote.
                if len(row) <= fim or not row[inicio-1].isspace() or not row[fim-1].isspace():
                    continue
                fields = [row[m.start():cols[j+1].start() if j+1<len(cols) else None].strip() for j,m in enumerate(cols)]
                if len(fields)>2 and fields[0] and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", fields[1]) and fields[2] and "…" not in fields[1]:
                    rows.append(fields)
            return rows
    return []


def executar_fila(itens, executar, cancelar=None, progresso=None):
    linhas, detalhes = [], []
    falhas = 0
    total = len(itens)
    if not total:
        raise ValueError("Selecione ao menos uma operação.")
    for i, item in enumerate(itens):
        if cancelar is not None and cancelar.is_set():
            linhas.extend(f"{nome} • Pendente (cancelado)" for nome in itens[i:])
            estado = "Interrompido"
            break
        if progresso:
            progresso(i, total, item)
        try:
            status, saida = executar(item)
        except Exception as erro:
            falhas += 1
            status, saida = "Falha", str(erro)
        linhas.append(f"{item} • {status}")
        if saida:
            detalhes.append(f"{item}\n{saida}")
    else:
        estado = "Erro" if falhas == total else "Falha parcial" if falhas else "Executado"
    return estado, "\n".join(linhas) + "\n\n" + "\n\n".join(detalhes)


def package_batch(mode, ids, cancelar=None, progresso=None):
    if mode not in ("install", "upgrade", "uninstall"):
        raise ValueError("Operação inválida.")
    if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", x) for x in ids):
        raise ValueError("Identificador de pacote inválido.")
    return executar_fila(list(dict.fromkeys(ids)), lambda x: package(mode, x), cancelar, progresso)


VERIFICACOES = ("Diagnosticar rede", "Saúde dos discos", "Verificar integridade", "Verificar disco")


def verificar_lote(itens, cancelar, progresso):
    if any(x not in VERIFICACOES for x in itens):
        raise ValueError("Somente verificações sem reparo são permitidas.")
    def verificar(nome):
        if nome == "Diagnosticar rede":
            return diagnosticar_rede()
        if nome == "Saúde dos discos":
            return saude_discos()
        if nome == "Verificar integridade":
            return integridade_windows(False)
        return launch(ACTIONS[nome])
    return executar_fila(itens, verificar, cancelar, progresso)


def dados_discos():
    """Consulta propriedades CIM sem converter enums textualizados pelo PowerShell.
    A ausência de contadores não invalida o inventário; Win32 é fallback de leitura.
    """
    try:
        dados=read_json("""
        $fisicos=@(Get-CimInstance -Namespace root/Microsoft/Windows/Storage -ClassName MSFT_PhysicalDisk -ErrorAction Stop)
        $itens=@(foreach($d in $fisicos){
          [pscustomobject]@{FriendlyName=$d.FriendlyName; MediaType=$d.MediaType; BusType=$d.BusType;
            HealthStatus=$d.HealthStatus; OperationalStatus=($d.OperationalStatus -join ', ');
            Size=$d.Size; SerialNumber=$d.SerialNumber; Fonte='MSFT_PhysicalDisk'; ObjectId=$d.ObjectId}
        })
        ConvertTo-Json -InputObject $itens -Depth 4 -Compress
        """)
    except Exception:dados=[]
    if not dados:
        dados=read_json("""
        $itens=@(Get-CimInstance Win32_DiskDrive -ErrorAction Stop | ForEach-Object {
          [pscustomobject]@{FriendlyName=$_.Model;Size=$_.Size;SerialNumber=$_.SerialNumber;BusType=$_.InterfaceType;
            MediaType=$_.MediaType;HealthStatus=$null;OperationalStatus=$_.Status;Fonte='Win32_DiskDrive'}
        })
        ConvertTo-Json -InputObject $itens -Depth 4 -Compress
        """)
    if not isinstance(dados,list) or any(not isinstance(d,dict) for d in dados):
        raise RuntimeError("Inventário de discos inválido.")
    if any(d.get("ObjectId") for d in dados):
        try:
            raw=ps("""
            $itens=@(foreach($d in Get-CimInstance -Namespace root/Microsoft/Windows/Storage -ClassName MSFT_PhysicalDisk){
              try {
                $r=Get-StorageReliabilityCounter -PhysicalDisk $d -ErrorAction Stop
                [pscustomobject]@{ObjectId=$d.ObjectId;Temperature=$r.Temperature;TemperatureMax=$r.TemperatureMax;
                  Wear=$r.Wear;PowerOnHours=$r.PowerOnHours;ReadErrorsTotal=$r.ReadErrorsTotal;
                  ReadErrorsUncorrected=$r.ReadErrorsUncorrected;WriteErrorsTotal=$r.WriteErrorsTotal;
                  WriteErrorsUncorrected=$r.WriteErrorsUncorrected;StartStopCycleCount=$r.StartStopCycleCount}
              } catch {}
            })
            ConvertTo-Json -InputObject $itens -Depth 4 -Compress
            """,12)
            contadores=json.loads(raw)
            for d in dados:
                encontrados=[r for r in contadores if d.get("ObjectId") and r.get("ObjectId")==d["ObjectId"]]
                if len(encontrados)==1:d.update(encontrados[0])
        except Exception:pass  # Um controlador lento não apaga os discos identificados.
    for d in dados:d.pop("ObjectId",None)
    return dados


def disk_cards(discos):
    estados = {0: "Saudável", 1: "Atenção", 2: "Com falha", 5: "Desconhecido"}
    tipos = {3: "HDD", 4: "SSD", 5: "Memória persistente", "HDD":"HDD", "SSD":"SSD"}
    barramentos={1:"SCSI",2:"ATAPI",3:"ATA",7:"USB",8:"RAID",10:"SAS",11:"SATA",12:"SD",13:"MMC",14:"Virtual",15:"VHD",17:"NVMe",18:"SCM",19:"UFS"}
    estados.update({"Healthy":"Saudável","Warning":"Atenção","Unhealthy":"Com falha","Unknown":"Desconhecido"})
    campos = {"Temperature": ("Temperatura", " °C"), "TemperatureMax": ("Temperatura máxima", " °C"),
              "Wear": ("Desgaste informado", "%"), "PowerOnHours": ("Horas de uso", " h"),
              "ReadErrorsTotal": ("Erros de leitura", ""), "ReadErrorsUncorrected": ("Erros de leitura não corrigidos", ""),
              "WriteErrorsTotal": ("Erros de escrita", ""), "WriteErrorsUncorrected": ("Erros de escrita não corrigidos", ""),
              "StartStopCycleCount": ("Ciclos de partida/parada", "")}
    cards = []
    for d in discos:
        tipo = tipos.get(d.get("MediaType"), "Não informado")
        bus = barramentos.get(d.get("BusType"),d.get("BusType") or "")
        if bus=="NVMe":tipo="SSD NVMe"
        status = estados.get(d.get("HealthStatus"), "Não informado")
        info = {"Saúde informada pelo Windows": status, "Tipo": f"{tipo} {bus}".strip(),
                "Capacidade": f"{d['Size']/2**30:.1f} GiB" if isinstance(d.get("Size"),(int,float)) and d["Size"]>0 else "Não informado",
                "Fonte":d.get("Fonte") or "Windows", "Estado operacional":str(d.get("OperationalStatus") or "Não informado")}
        for key,(nome,unidade) in campos.items():
            v = d.get(key)
            info[nome] = f"{v}{unidade}" if v is not None and not (key.startswith("Temperature") and v == 0) else "Não informado"
        if all(info[n] == "Não informado" for n,_ in campos.values()):
            info["Contadores"] = "O controlador não disponibilizou dados de confiabilidade. Não é possível concluir a saúde física pelo nome do disco."
        cards.append((str(d.get("FriendlyName") or "Disco"),info))
    return cards


def saude_discos():
    discos = dados_discos()
    if not discos:
        raise RuntimeError("O Windows não informou o estado dos discos.")
    return "Consultado", "\n\n".join(n+"\n"+"\n".join(f"{k}: {v}" for k,v in campos.items()) for n,campos in disk_cards(discos))


def verificar_defender():
    # Start-MpScan não retorna relatório; consulta status e detecções da janela da verificação.
    raw = ps("""
    $inicio=Get-Date
    Start-MpScan -ScanType QuickScan
    $s=Get-MpComputerStatus
    $d=@(Get-MpThreatDetection -ErrorAction SilentlyContinue | Where-Object {$_.InitialDetectionTime -ge $inicio})
    [pscustomobject]@{inicio=[string]$s.QuickScanStartTime;fim=[string]$s.QuickScanEndTime;
      concluida=($s.QuickScanEndTime -ge $inicio.AddSeconds(-5));realtime=$s.RealTimeProtectionEnabled;
      ameaças=$d.Count;definicoes=[string]$s.AntivirusSignatureLastUpdated} | ConvertTo-Json -Compress
    """)
    d=json.loads(raw)
    return ("Verificação concluída" if d.get("concluida") else "Verificação solicitada",
            f"Início: {d.get('inicio')}\nFim registrado: {d.get('fim')}\nDetecções registradas durante a operação: {d.get('ameaças')}\n"
            f"Proteção em tempo real: {'Ativa' if d.get('realtime') else 'Inativa'}\n"
            f"Definições atualizadas em: {d.get('definicoes')}\n"
            "Confira Segurança do Windows > Histórico de proteção para detalhes. Ausência de detecção não garante ausência de malware.")

def diagnosticar_windows():
    resultado = []
    try:
        estado = ps("(Repair-WindowsImage -Online -ScanHealth).ImageHealthState.ToString()").strip()
    except Exception as erro:
        estado = "Indisponível"
        resultado.append(str(erro))
    resumo = {"Healthy": "Nenhuma corrupção detectada na imagem.",
              "Repairable": "O Windows identificou danos reparáveis na imagem.",
              "NonRepairable": "A imagem não admite reparo pelo DISM."}
    resultado.insert(0, "Imagem do Windows • " + resumo.get(estado, "Diagnóstico inconclusivo."))
    try:
        saida = launch("!sfc.exe /verifyonly")[1]
        status, resumo_sfc = resultado_sfc(saida)
        resultado.append("Arquivos protegidos • " + status + ": " + resumo_sfc)
    except Exception as erro:
        resultado.append("Verificação do SFC não concluída:\n" + str(erro)[-1600:])
    return estado, "\n\n".join(resultado)


def reparar_imagem():
    # launch revalida a necessidade imediatamente antes da alteração.
    estado, detalhe = launch("restore")
    if estado != "Executado":
        return estado, detalhe
    situacao, relatorio = diagnosticar_windows()
    return ("Imagem validada" if situacao == "Healthy" else "Revisão necessária", relatorio)


def diagnosticar_rede():
    dados = read_json("""
    $interfaces = @(Get-NetIPConfiguration | Where-Object {$_.NetAdapter.Status -eq 'Up'})
    [pscustomobject]@{
      ativas=$interfaces.Count
      gateway=@($interfaces | Where-Object {$_.IPv4DefaultGateway -or $_.IPv6DefaultGateway}).Count
      dns=@($interfaces.DNSServer | Where-Object {$_.ServerAddresses}).Count
    } | ConvertTo-Json -Compress
    """)
    linhas = [f"Interfaces ativas: {dados['ativas']}",
              "Rota padrão: " + ("encontrada" if dados["gateway"] else "não encontrada"),
              "Servidor DNS configurado: " + ("sim" if dados["dns"] else "não identificado")]
    if not dados["ativas"]:
        linhas.append("Confira o cabo ou a conexão Wi-Fi.")
    elif not dados["gateway"]:
        linhas.append("Confira o roteador e as configurações de endereço IP.")
    elif not dados["dns"]:
        linhas.append("Revise o DNS nas propriedades do adaptador.")
    else:
        linhas.append("Configuração local detectada. Use Ping para testar o destino desejado.")
    return "Consultado", "\n".join(linhas)

def resultado_sfc(texto):
    import unicodedata
    t=" ".join("".join(c for c in unicodedata.normalize("NFKD",texto.lower()) if not unicodedata.combining(c)).split())
    if any(x in t for x in ("did not find any integrity violations","nao encontrou nenhuma violacao de integridade","nao encontrou violacoes de integridade")):
        return "Sistema íntegro", "Nenhuma violação foi identificada nos arquivos protegidos."
    if any(x in t for x in ("but was unable to fix some of them","nao conseguiu corrigir alguns","nao foi possivel corrigir alguns")):
        return "Reparo necessário", "Foram encontrados arquivos corrompidos que não puderam ser corrigidos."
    if any(x in t for x in ("successfully repaired them","corrigiu-os com exito","reparou-os com sucesso","corrigiu com exito")):
        return "Reparo concluído", "O SFC informou que corrigiu os arquivos identificados."
    if any(x in t for x in ("found integrity violations","found corrupt files","encontrou violacoes de integridade","encontrou arquivos corrompidos")):
        return "Reparo necessário", "O SFC identificou violações ou arquivos corrompidos; revise os detalhes."
    if any(x in t for x in ("could not perform the requested operation","nao pode executar a operacao solicitada","nao conseguiu executar a operacao solicitada")):
        return "Falha", "O SFC não conseguiu concluir a operação."
    return "Inconclusivo", "Não foi possível interpretar com segurança o resultado do SFC."

def verificar_integridade(nome):
    if nome in ("Verificar DISM", "Reparar DISM"):
        detalhes=""
        if nome=="Reparar DISM":
            _,detalhes=launch("restore")
        estado=ps("(Repair-WindowsImage -Online -ScanHealth).ImageHealthState.ToString()").strip()
        status, msg={"Healthy":("Sistema íntegro","Nenhuma corrupção detectada na imagem do Windows."),
                     "Repairable":("Reparo necessário","A imagem possui danos reparáveis."),
                     "NonRepairable":("Reparo necessário","A imagem possui danos que o DISM não consegue reparar.")}.get(estado,("Inconclusivo","O Windows não informou um estado reconhecido."))
        return status,msg,estado+("\n"+detalhes if detalhes else "")
    cmd="!sfc.exe /scannow" if nome=="Reparar SFC" else "!sfc.exe /verifyonly"
    raw=launch(cmd)[1]
    estado,resumo=resultado_sfc(raw)
    return estado,resumo,raw

def run_progress(args,callback):
    """Lê a saída incremental do Windows e emite apenas percentuais observados."""
    import codecs
    partes=[];decoder=None;janela="";ultimo=-1
    with sp.Popen(args,cwd=SYS,stdout=sp.PIPE,stderr=sp.STDOUT,stdin=sp.DEVNULL,creationflags=sp.CREATE_NO_WINDOW) as proc:
        while True:
            bloco=proc.stdout.read1(4096)
            if not bloco:break
            if decoder is None:
                encoding="utf-16le" if b"\0" in bloco[:100] else "oem"
                decoder=codecs.getincrementaldecoder(encoding)(errors="replace")
            trecho=decoder.decode(bloco).replace("\0","");partes.append(trecho)
            janela=(janela[-32:]+trecho)
            valores=re.findall(r"(?<![\d.])(\d{1,3})(?:[.,]\d+)?\s*%",janela)
            if valores:
                v=int(valores[-1])
                if ultimo<=v<=100 and v!=ultimo:ultimo=v;callback(v)
        if decoder:partes.append(decoder.decode(b"",final=True))
        codigo=proc.wait()
    texto="".join(partes).strip()
    if codigo:raise RuntimeError(f"Código {codigo}. Consulte a saída.\n{texto}")
    return texto

def integridade_windows(reparar=False, progresso=lambda *_:None, percentual=None):
    """DISM antecede SFC. Uma falha do DISM interrompe a sequência de reparo."""
    etapas = ("Reparar imagem do Windows", "Reparar arquivos protegidos") if reparar else (
        "Verificar imagem do Windows", "Verificar arquivos protegidos")
    progresso(0,2,etapas[0])
    if reparar:
        args=[SYS/"Dism.exe","/Online","/Cleanup-Image","/RestoreHealth"]
        dism=run_progress(args,lambda n:percentual(0,n)) if percentual else run(args)
        estado_imagem = "Reparo da imagem concluído pelo DISM."
    else:
        estado = ps("(Repair-WindowsImage -Online -ScanHealth).ImageHealthState.ToString()").strip()
        estado_imagem = {"Healthy":"Imagem íntegra.", "Repairable":"Imagem com danos reparáveis.",
                          "NonRepairable":"Imagem com danos não reparáveis pelo DISM."}.get(estado,"Imagem: diagnóstico inconclusivo.")
        dism = estado
    progresso(1,2,etapas[1])
    try:
        args=[SYS/"sfc.exe","/scannow" if reparar else "/verifyonly"]
        raw=run_progress(args,lambda n:percentual(1,n)) if percentual else run(args)
    except Exception as erro:
        return "Falha parcial", estado_imagem+"\nSFC não concluído: "+str(erro)
    status, resumo = resultado_sfc(raw)
    if not reparar and estado != "Healthy" and status != "Falha":
        status = "Reparo necessário" if estado in ("Repairable","NonRepairable") else "Inconclusivo"
    return status, estado_imagem+"\n"+resumo+"\n\nDISM: "+dism+"\n\nSFC: "+raw

def analisar_componentes():
    raw = run([SYS/"Dism.exe","/Online","/Cleanup-Image","/AnalyzeComponentStore","/English"])
    match = re.search(r"Component Store Cleanup Recommended\s*:\s*(Yes|No)\b",raw,re.I)
    return (match.group(1).lower() if match else None),raw

def limpar_componentes(progresso=None):
    """Reanalisa antes de remover componentes; transmite avanço do DISM quando disponível."""
    # Revalidação evita executar limpeza com base em análise desatualizada.
    recomendado,saida=analisar_componentes()
    if recomendado != "yes":
        return "Sem reparo" if recomendado == "no" else "Inconclusivo",saida
    args=[SYS/"Dism.exe","/Online","/Cleanup-Image","/StartComponentCleanup"]
    if progresso:
        progresso("Limpando componentes do Windows · pode demorar")
        raw=run_progress(args,lambda v:progresso("DISM · limpeza de componentes",v))
    else:raw=run(args)
    return "Executado",raw

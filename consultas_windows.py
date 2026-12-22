"""Consultas e operações nativas com parâmetros validados; independentes do Qt."""
import re
from sistema import read_json, ps, run, SYS

# Cada consulta usa campos explícitos, evitando texto de Format-List e interpretação de comandos do usuário.
CONSULTAS = {
    "Estatísticas": ("Get-NetAdapterStatistics | Select-Object Name,ReceivedBytes,SentBytes,ReceivedUnicastPackets,SentUnicastPackets,ReceivedPacketErrors,OutboundPacketErrors",
        ("Name","ReceivedBytes","SentBytes","ReceivedUnicastPackets","SentUnicastPackets","ReceivedPacketErrors","OutboundPacketErrors"),
        ("Adaptador","Recebido","Enviado","Pacotes RX","Pacotes TX","Erros RX","Erros TX")),
    "Rotas de rede": ("Get-NetRoute | Select-Object DestinationPrefix,NextHop,InterfaceAlias,RouteMetric,AddressFamily",
        ("DestinationPrefix","NextHop","InterfaceAlias","RouteMetric","AddressFamily"),("Destino","Gateway","Interface","Métrica","Família")),
    "Dispositivos": ("Get-PnpDevice -PresentOnly | Select-Object FriendlyName,Class,Status,InstanceId",
        ("FriendlyName","Class","Status","InstanceId"),("Dispositivo","Classe","Estado","Identificador")),
    "Serviços": ("Get-CimInstance Win32_Service | Select-Object DisplayName,Name,State,StartMode",
        ("DisplayName","Name","State","StartMode"),("Serviço","Nome interno","Estado","Inicialização")),
    "Agendador": ("Get-ScheduledTask | Select-Object TaskName,TaskPath,@{n='State';e={$_.State.ToString()}}",
        ("TaskName","TaskPath","State"),("Tarefa","Pasta","Estado")),
    "Recursos opcionais": ("Get-WindowsOptionalFeature -Online | Select-Object FeatureName,@{n='State';e={$_.State.ToString()}}",
        ("FeatureName","State"),("Recurso","Estado")),
    "Eventos": ("Get-WinEvent -LogName System -MaxEvents 200 | Select-Object @{n='Date';e={$_.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss')}},LevelDisplayName,Id,ProviderName,Message",
        ("Date","LevelDisplayName","Id","ProviderName","Message"),("Data","Nível","Evento","Origem","Descrição")),
    "Som": ("Get-CimInstance Win32_SoundDevice | Select-Object Name,Manufacturer,Status,PNPDeviceID",
        ("Name","Manufacturer","Status","PNPDeviceID"),("Dispositivo","Fabricante","Estado","Identificador")),
    "Windows Update": ("Get-HotFix | Select-Object HotFixID,Description,@{n='InstalledOn';e={if($_.InstalledOn){$_.InstalledOn.ToString('yyyy-MM-dd')}}},InstalledBy",
        ("HotFixID","Description","InstalledOn","InstalledBy"),("Identificador","Descrição","Instalado em","Responsável")),
    "Inicialização": ("Get-CimInstance Win32_StartupCommand | Select-Object Name,Location,User,Command",
        ("Name","Location","User","Command"),("Aplicativo","Origem","Usuário","Comando")),
    "Adaptadores de rede": ("Get-NetAdapter | Select-Object Name,InterfaceDescription,Status,LinkSpeed,MacAddress",
        ("Name","InterfaceDescription","Status","LinkSpeed","MacAddress"),("Adaptador","Descrição","Estado","Velocidade","MAC")),
    "Conexões ativas": ("Get-NetTCPConnection | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,@{n='State';e={$_.State.ToString()}},OwningProcess",
        ("LocalAddress","LocalPort","RemoteAddress","RemotePort","State","OwningProcess"),("Local","Porta","Remoto","Porta","Estado","PID")),
    "Segurança": ("Get-MpComputerStatus | Select-Object AntivirusEnabled,RealTimeProtectionEnabled,AntivirusSignatureVersion,AntivirusSignatureAge,QuickScanAge,FullScanAge",
        ("AntivirusEnabled","RealTimeProtectionEnabled","AntivirusSignatureVersion","AntivirusSignatureAge","QuickScanAge","FullScanAge"),("Antivírus","Proteção em tempo real","Definições","Dias desde atualização","Dias desde verificação rápida","Dias desde verificação completa")),
    "Firewall": ("Get-NetFirewallProfile | Select-Object Name,Enabled",
        ("Name","Enabled"),("Perfil","Ativo")),
    "Ameaças": ("Get-MpThreatDetection | Sort-Object InitialDetectionTime -Descending | Select-Object -First 100 ThreatID,@{n='Date';e={$_.InitialDetectionTime.ToString('yyyy-MM-dd HH:mm:ss')}},ActionSuccess,Resources",
        ("ThreatID","Date","ActionSuccess","Resources"),("Identificador","Detectada em","Ação bem-sucedida","Recursos")),
    "Gerenciar discos": ("Get-Partition | Select-Object DiskNumber,PartitionNumber,DriveLetter,Type,Size,IsBoot,IsSystem",
        ("DiskNumber","PartitionNumber","DriveLetter","Type","Size","IsBoot","IsSystem"),("Disco","Partição","Letra","Tipo","Capacidade","Inicialização","Sistema")),
    "Otimizar discos": ("Get-Volume | Where-Object {$_.DriveLetter -and $_.DriveType -eq 'Fixed'} | Select-Object DriveLetter,FileSystemLabel,FileSystem,Size,SizeRemaining,HealthStatus,UniqueId",
        ("DriveLetter","FileSystemLabel","FileSystem","Size","SizeRemaining","HealthStatus"),("Unidade","Nome","Formato","Capacidade","Livre","Saúde")),
}

FALLBACK = {"Dispositivos":"devmgmt.msc", "Serviços":"services.msc", "Agendador":"taskschd.msc",
    "Recursos opcionais":"OptionalFeatures.exe","Eventos":"eventvwr.msc","Inicialização":"ms-settings:startupapps",
    "Adaptadores de rede":"ncpa.cpl","Gerenciar discos":"diskmgmt.msc","Segurança":"windowsdefender:",
    "Som":"mmsys.cpl","Windows Update":"ms-settings:windowsupdate"}

def consultar(nome):
    """Consulta somente leitura. Falhas não viram dados vazios ou sucesso simulado."""
    comando, _, _ = CONSULTAS[nome]
    dados = read_json("ConvertTo-Json -InputObject @(" + comando + ") -Depth 4 -Compress")
    if not isinstance(dados, list) or any(not isinstance(x, dict) for x in dados):
        raise RuntimeError("Resposta inválida do Windows.")
    return dados

def formatar(chave, valor):
    if valor is None or valor == "": return "Não informado"
    if isinstance(valor, bool): return "Sim" if valor else "Não"
    if chave=="AddressFamily":return {2:"IPv4",23:"IPv6","IPv4":"IPv4","IPv6":"IPv6"}.get(valor,str(valor))
    if chave=="NextHop" and valor in ("0.0.0.0","::"):return "Direto"
    if chave in ("State","Status","HealthStatus","StartMode"):
        return {"Running":"Em execução","Stopped":"Parado","Enabled":"Ativado","Disabled":"Desativado",
                "Ready":"Pronto","Healthy":"Íntegro","OK":"OK","Auto":"Automático","Manual":"Manual",
                "Up":"Conectado","Down":"Desconectado"}.get(str(valor),str(valor))
    if chave in ("Size", "SizeRemaining", "ReceivedBytes", "SentBytes") and isinstance(valor, (int,float)):
        n=float(valor)
        for u in ("B","KiB","MiB","GiB","TiB"):
            if n<1024 or u=="TiB": return f"{n:.2f} {u}"
            n/=1024
    return str(valor)

def otimizar(letra, identidade, analisar):
    """Usa a escolha de operação do Windows por tipo de mídia (não força desfragmentação).
    Revalida unidade fixa e formato, e recusa letras inválidas.
    """
    if not isinstance(letra,str) or not re.fullmatch(r"[A-Z]", letra):
        raise ValueError("Unidade inválida.")
    if not isinstance(identidade,str) or not identidade or len(identidade)>1024 or any(c in identidade for c in "\r\n\0"):
        raise ValueError("Identidade do volume indisponível.")
    ident=identidade.replace("'","''")
    script=f"$v=Get-Volume -DriveLetter '{letra}';if(@($v).Count -ne 1 -or $v.UniqueId -cne '{ident}' -or $v.DriveType -ne 'Fixed' -or $v.FileSystem -ne 'NTFS'){{throw 'Unidade alterada ou não suportada.'}};"
    script+=f"Optimize-Volume -DriveLetter '{letra}'"+(" -Analyze" if analisar else "")+" -Verbose 4>&1 | Out-String"
    return ps(script, 1800)

def rastrear(host):
    """Restringe a um único host e usa argumentos separados, sem shell."""
    if not re.fullmatch(r"[A-Za-z0-9:][A-Za-z0-9.:-]{0,252}",host):
        raise ValueError("Endereço inválido.")
    raw=run([SYS/"tracert.exe","-d","-h","30","-w","1000",host],timeout=180)
    linhas=[]
    for line in raw.splitlines():
        m=re.match(r"^\s*(\d+)\s+(.+)$",line)
        if m:
            valores=re.findall(r"(?:<\s*)?\d+\s*ms|\*",m[2],re.I)
            if len(valores)>=3:
                destino=re.sub(r"^\s*(?:(?:<\s*)?\d+\s*ms\s*|\*\s*){3}","",m[2]).strip()
                linhas.append((m[1],*valores[:3],destino or "Sem resposta"))
    if not linhas: raise RuntimeError("Nenhum salto identificado. "+raw[:300])
    return linhas


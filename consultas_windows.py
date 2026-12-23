"""Consultas e operações nativas com parâmetros validados; independentes do Qt."""
import re
from sistema import read_json, ps, run, SYS

# Cada consulta usa campos explícitos, evitando texto de Format-List e interpretação de comandos do usuário.
CONSULTAS = {
    "Informações do sistema": ("""Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer,Model,SystemType,Name,TotalPhysicalMemory,NumberOfLogicalProcessors,Domain,@{n='Windows';e={(Get-CimInstance Win32_OperatingSystem).Caption}},@{n='Build';e={(Get-CimInstance Win32_OperatingSystem).BuildNumber}},@{n='CPU';e={((Get-CimInstance Win32_Processor).Name -join ' / ')}},@{n='BIOS';e={(Get-CimInstance Win32_BIOS).SMBIOSBIOSVersion}}""",
        ("Manufacturer","Model","SystemType","Name","TotalPhysicalMemory","NumberOfLogicalProcessors","Domain","Windows","Build","CPU","BIOS"),
        ("Fabricante","Modelo","Arquitetura","Computador","Memória física","Processadores lógicos","Domínio","Windows","Compilação","Processador","BIOS")),
    "Versão do Windows": ("""Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber,OSArchitecture,InstallDate,LastBootUpTime""",
        ("Caption","Version","BuildNumber","OSArchitecture","InstallDate","LastBootUpTime"),
        ("Edição","Versão","Compilação","Arquitetura","Instalação","Última inicialização")),
    "Confiabilidade": ("""Get-CimInstance Win32_ReliabilityRecords | Sort-Object TimeGenerated -Descending | Select-Object -First 100 @{n='Date';e={$_.TimeGenerated.ToString('yyyy-MM-dd HH:mm:ss')}},SourceName,EventIdentifier,ProductName,Message""",
        ("Date","SourceName","EventIdentifier","ProductName","Message"),("Data","Origem","Evento","Aplicativo","Descrição")),
    "Recursos": ("""Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object Name,Id,CPU,WorkingSet64,Handles""",
        ("Name","Id","CPU","WorkingSet64","Handles"),("Processo","PID","CPU acumulada (s)","Memória residente","Handles")),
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
    "Adaptadores de rede": ("Get-NetAdapter | Select-Object Name,InterfaceDescription,Status,LinkSpeed,MacAddress,@{n='MediaType';e={if($_.MediaType){$_.MediaType.ToString()}}}",
        ("Name","InterfaceDescription","Status","LinkSpeed","MacAddress"),("Adaptador","Descrição","Estado","Velocidade","MAC")),
    "Conexões ativas": ("Get-NetTCPConnection | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,@{n='State';e={$_.State.ToString()}},OwningProcess",
        ("LocalAddress","LocalPort","RemoteAddress","RemotePort","State","OwningProcess"),("Local","Porta","Remoto","Porta","Estado","PID")),
    "Segurança": ("Get-MpComputerStatus | Select-Object AntivirusEnabled,RealTimeProtectionEnabled,AntivirusSignatureVersion,AntivirusSignatureAge,QuickScanAge,FullScanAge",
        ("AntivirusEnabled","RealTimeProtectionEnabled","AntivirusSignatureVersion","AntivirusSignatureAge","QuickScanAge","FullScanAge"),("Antivírus","Proteção em tempo real","Definições","Dias desde atualização","Dias desde verificação rápida","Dias desde verificação completa")),
    "Firewall": ("Get-NetFirewallProfile | Select-Object Name,Enabled",
        ("Name","Enabled"),("Perfil","Ativo")),
    "Ameaças": ("Get-MpThreatDetection | Sort-Object InitialDetectionTime -Descending | Select-Object -First 100 ThreatID,@{n='Date';e={$_.InitialDetectionTime.ToString('yyyy-MM-dd HH:mm:ss')}},ActionSuccess,Resources",
        ("ThreatID","Date","ActionSuccess","Resources"),("Identificador","Detectada em","Ação bem-sucedida","Recursos")),
    "Gerenciar discos": ("""Get-Partition | ForEach-Object {$p=$_;$d=Get-Disk -Number $p.DiskNumber; $v=Get-Volume -Partition $p -ErrorAction SilentlyContinue; if(!$v -and $p.DriveLetter -and [int][char]$p.DriveLetter -ne 0){$v=Get-Volume -DriveLetter $p.DriveLetter -ErrorAction SilentlyContinue}; $p | Select-Object DiskNumber,PartitionNumber,DriveLetter,Type,Size,IsBoot,IsSystem,Offset,Guid,UniqueId,@{n='DiskUniqueId';e={$d.UniqueId}},@{n='BusType';e={$d.BusType.ToString()}},@{n='FileSystem';e={$v.FileSystem}},@{n='FileSystemLabel';e={$v.FileSystemLabel}},@{n='VolumeSize';e={$v.Size}},@{n='SizeRemaining';e={$v.SizeRemaining}}}""",
        ("DiskNumber","PartitionNumber","DriveLetter","Type","Size","FileSystemLabel","SizeRemaining"),("Disco","Partição","Letra","Tipo","Capacidade","Nome","Livre")),
    "Otimizar discos": ("Get-Volume | Where-Object {$_.DriveLetter -and $_.DriveType -eq 'Fixed'} | ForEach-Object {$v=$_;$media='';try{$d=Get-Partition -DriveLetter $v.DriveLetter -ErrorAction Stop | Get-Disk -ErrorAction Stop;$m=@(Get-PhysicalDisk | Where-Object {$_.UniqueId -and $_.UniqueId -eq $d.UniqueId});if($m.Count -eq 1){$media=$m[0].MediaType.ToString()}}catch{};$v | Select-Object DriveLetter,FileSystemLabel,FileSystem,Size,SizeRemaining,HealthStatus,UniqueId,@{n='MediaType';e={$media}}}",
        ("DriveLetter","FileSystemLabel","FileSystem","Size","SizeRemaining","HealthStatus"),("Unidade","Nome","Formato","Capacidade","Livre","Saúde")),
}

FALLBACK = {"Dispositivos":"devmgmt.msc", "Serviços":"services.msc", "Agendador":"taskschd.msc",
    "Recursos opcionais":"OptionalFeatures.exe","Eventos":"eventvwr.msc","Inicialização":"ms-settings:startupapps",
    "Adaptadores de rede":"ncpa.cpl","Gerenciar discos":"diskmgmt.msc","Segurança":"windowsdefender:",
    "Som":"mmsys.cpl","Windows Update":"ms-settings:windowsupdate",
    "Informações do sistema":"msinfo32.exe","Confiabilidade":"perfmon.exe /rel","Recursos":"resmon.exe"}

def consultar(nome):
    """Consulta somente leitura. Falhas não viram dados vazios ou sucesso simulado."""
    comando, _, _ = CONSULTAS[nome]
    dados = read_json("ConvertTo-Json -InputObject @(" + comando + ") -Depth 4 -Compress")
    if not isinstance(dados, list) or any(not isinstance(x, dict) for x in dados):
        raise RuntimeError("Resposta inválida do Windows.")
    return dados

def informacoes_rede():
    """Identifica todas as interfaces sem misturar gateways/DNS de adaptadores diferentes."""
    dados=read_json("""
    # As consultas independentes evitam o erro interno de Get-NetIPConfiguration
    # quando o Windows devolve mais de um adaptador para um índice.
    $interfaces=@(Get-NetIPInterface)
    $adapters=@(Get-NetAdapter -IncludeHidden)
    $addresses=@(Get-NetIPAddress)
    $routes=@(Get-NetRoute | Where-Object {$_.DestinationPrefix -in @('0.0.0.0/0','::/0')})
    $dns=@(Get-DnsClientServerAddress)
    $rows=@($interfaces | Group-Object InterfaceIndex | ForEach-Object {
        $grupo=$_.Group; $i=$grupo[0].InterfaceIndex
        $v4=@($grupo | Where-Object {$_.AddressFamily -eq 'IPv4'})
        $a=@($adapters | Where-Object {$_.InterfaceIndex -eq $i -and $_.Name -eq $grupo[0].InterfaceAlias})
        $ips4=@($addresses | Where-Object {$_.InterfaceIndex -eq $i -and $_.AddressFamily -eq 'IPv4'})
        $ips6=@($addresses | Where-Object {$_.InterfaceIndex -eq $i -and $_.AddressFamily -eq 'IPv6'})
        [ordered]@{InterfaceAlias=$grupo[0].InterfaceAlias;
            InterfaceDescription=if($a.Count -eq 1){$a[0].InterfaceDescription}else{''};
            InterfaceIndex=$i;Status=if($a.Count -eq 1){$a[0].Status.ToString()}else{''};
            IPv4=@($ips4 | ForEach-Object {$_.IPAddress});
            PrefixLength=@($ips4 | ForEach-Object {$_.PrefixLength});
            IPv6=@($ips6 | ForEach-Object {$_.IPAddress});
            IPv4Gateway=@($routes | Where-Object {$_.InterfaceIndex -eq $i -and $_.DestinationPrefix -eq '0.0.0.0/0'} | ForEach-Object {$_.NextHop});
            IPv6Gateway=@($routes | Where-Object {$_.InterfaceIndex -eq $i -and $_.DestinationPrefix -eq '::/0'} | ForEach-Object {$_.NextHop});
            DNS=@($dns | Where-Object {$_.InterfaceIndex -eq $i} | ForEach-Object {$_.ServerAddresses} | Select-Object -Unique);
            Dhcp=if($v4.Count -eq 1){$v4[0].Dhcp.ToString()}else{''};
            LinkSpeed=if($a.Count -eq 1){$a[0].LinkSpeed}else{''};MacAddress=if($a.Count -eq 1){$a[0].MacAddress}else{''}}
    })
    ConvertTo-Json -InputObject $rows -Depth 5 -Compress
    """)
    if not isinstance(dados,list) or any(not isinstance(d,dict) for d in dados):
        raise RuntimeError("Resposta de rede inválida.")
    for d in dados:
        for campo in ("IPv4","IPv6","IPv4Gateway","IPv6Gateway","DNS","PrefixLength"):
            if not isinstance(d.get(campo),list):d[campo]=[] if d.get(campo) is None else [d[campo]]
        d["Dhcp"]={"Enabled":"Automática (DHCP)","Disabled":"Manual"}.get(d.get("Dhcp"),"Não informado")
    return dados

def mapa_discos():
    """Obtém geometria de discos e partições sem abrir ou alterar unidades."""
    dados = read_json("""
    $particoes=@(Get-Partition -ErrorAction Stop)
    $discos=@(Get-Disk -ErrorAction Stop | Sort-Object Number | ForEach-Object {
        $d=$_
        [ordered]@{Number=$d.Number;Name=$d.FriendlyName;Size=$d.Size;UniqueId=$d.UniqueId;Path=$d.Path;SerialNumber=$d.SerialNumber;BusType=$d.BusType.ToString();
            PartitionStyle=$d.PartitionStyle.ToString();BootFromDisk=$d.BootFromDisk;IsClustered=$d.IsClustered;HealthStatus=$d.HealthStatus.ToString();IsBoot=$d.IsBoot;IsSystem=$d.IsSystem;IsOffline=$d.IsOffline;IsReadOnly=$d.IsReadOnly;LargestFreeExtent=$d.LargestFreeExtent;
            Partitions=@($particoes | Where-Object DiskNumber -eq $d.Number |
            Sort-Object Offset | ForEach-Object {$p=$_;$v=Get-Volume -Partition $p -ErrorAction SilentlyContinue; if(!$v -and $p.DriveLetter -and [int][char]$p.DriveLetter -ne 0){$v=Get-Volume -DriveLetter $p.DriveLetter -ErrorAction SilentlyContinue};$p | Select-Object DiskNumber,PartitionNumber,DriveLetter,Type,Offset,Size,IsSystem,IsBoot,IsHidden,IsReadOnly,IsOffline,Guid,UniqueId,GptType,@{n='MbrType';e={if($d.PartitionStyle -eq 'MBR'){[int]$p.MbrType}else{$null}}},@{n='DiskUniqueId';e={$d.UniqueId}},@{n='BusType';e={$d.BusType.ToString()}},@{n='FileSystem';e={$v.FileSystem}},@{n='FileSystemLabel';e={$v.FileSystemLabel}},@{n='VolumePath';e={if($v.Path){$v.Path}else{@($p.AccessPaths | Where-Object {$_ -like '*Volume{*}'}) | Select-Object -First 1}}},@{n='VolumeSize';e={$v.Size}},@{n='SizeRemaining';e={$v.SizeRemaining}}})}
    })
    ConvertTo-Json -InputObject $discos -Depth 5 -Compress
    """)
    if not isinstance(dados,list) or any(not isinstance(d,dict) for d in dados):
        raise RuntimeError("Resposta inválida para o mapa de discos.")
    # A letra nula e a capitalização do exFAT variam conforme o provedor.
    for d in dados:
        for part in d.get("Partitions", []):
            if not re.fullmatch("[A-Z]", str(part.get("DriveLetter"))):
                part["DriveLetter"] = None
            fs = str(part.get("FileSystem") or "").upper()
            part["FileSystem"] = {"EXFAT":"exFAT","NTFS":"NTFS","FAT32":"FAT32"}.get(fs,part.get("FileSystem"))
            # Alguns controladores USB não informam Path no provedor de volumes.
            if part.get("DriveLetter") and not part.get("VolumePath"):
                try:
                    import ctypes as C
                    from ctypes import wintypes as W
                    fn=C.WinDLL("kernel32",use_last_error=True).GetVolumeNameForVolumeMountPointW
                    fn.argtypes=[W.LPCWSTR,W.LPWSTR,W.DWORD];fn.restype=W.BOOL
                    buf=C.create_unicode_buffer(128)
                    if fn(part["DriveLetter"]+":\\",buf,len(buf)):part["VolumePath"]=buf.value
                except (AttributeError,OSError):pass
    return dados


def segmentos_disco(disco):
    """Retorna segmentos em bytes, sem estimar espaço livre dentro de partições.

    Intervalos não listados podem incluir metadados GPT/MBR: não são rotulados
    como utilizáveis. Geometrias ambíguas ou inconsistentes são recusadas.
    """
    total=disco.get("Size")
    particoes=disco.get("Partitions")
    if type(total) is not int or total<=0 or not isinstance(particoes,list):
        raise ValueError("Geometria indisponível.")
    segmentos=[]
    fim=0
    if any(not isinstance(p,dict) or type(p.get("Offset")) is not int or type(p.get("Size")) is not int for p in particoes):
        raise ValueError("Geometria de partição inválida.")
    for p in sorted(particoes,key=lambda x:x["Offset"]):
        inicio=p["Offset"];tamanho=p["Size"]
        if inicio<fim or tamanho<=0 or inicio+tamanho>total:
            raise ValueError("Geometria de partição inconsistente.")
        if inicio>fim:
            segmentos.append((fim,inicio-fim,None))
        segmentos.append((inicio,tamanho,p))
        fim=inicio+tamanho
    if fim<total:
        segmentos.append((fim,total-fim,None))
    return segmentos

def formatar(chave, valor):
    if valor is None or valor == "": return "Não informado"
    if isinstance(valor, bool): return "Sim" if valor else "Não"
    if chave=="Type":return {"Basic":"Dados","System":"Sistema EFI","Reserved":"Reservada","Recovery":"Recuperação","Unknown":"Desconhecida"}.get(str(valor),str(valor))
    if chave=="AddressFamily":return {2:"IPv4",23:"IPv6","IPv4":"IPv4","IPv6":"IPv6"}.get(valor,str(valor))
    if chave=="NextHop" and valor in ("0.0.0.0","::"):return "Direto"
    if chave in ("State","Status","HealthStatus","StartMode"):
        return {"Running":"Em execução","Stopped":"Parado","Enabled":"Ativado","Disabled":"Desativado",
                "Ready":"Pronto","Healthy":"Íntegro","OK":"OK","Auto":"Automático","Manual":"Manual",
                "Up":"Conectado","Down":"Desconectado"}.get(str(valor),str(valor))
    if chave in ("Size", "SizeRemaining", "ReceivedBytes", "SentBytes", "TotalPhysicalMemory", "WorkingSet64") and isinstance(valor, (int,float)):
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



def atualizacoes_disponiveis():
    """Consulta WUA usando a origem configurada; não altera políticas nem instala."""
    import json
    raw=ps("""
    $session=New-Object -ComObject Microsoft.Update.Session
    $searcher=$session.CreateUpdateSearcher()
    $searcher.CanAutomaticallyUpgradeService=$false
    $r=$searcher.Search("IsInstalled=0 and IsHidden=0 and Type='Software'")
    if($r.ResultCode -ne 2){throw 'A consulta de atualizações não foi concluída.'}
    $rows=@(foreach($u in $r.Updates){
        [ordered]@{Title=$u.Title;KB=($u.KBArticleIDs -join ', ');Downloaded=$u.IsDownloaded;Size=$u.MaxDownloadSize;Reboot=$u.RebootRequired}
    })
    ConvertTo-Json -InputObject $rows -Compress
    """,180)
    dados=json.loads(raw)
    if not isinstance(dados,list) or any(not isinstance(d,dict) for d in dados):raise RuntimeError("Resposta WUA inválida.")
    return dados

def historico_atualizacoes():
    """Histórico da WUA, incluindo sucesso, falha e cancelamento (somente leitura)."""
    rows=read_json("""
    $s=(New-Object -ComObject Microsoft.Update.Session).CreateUpdateSearcher()
    $count=[Math]::Min(150,$s.GetTotalHistoryCount())
    $rows=@()
    if($count -gt 0){$rows=@($s.QueryHistory(0,$count) | ForEach-Object {
        [ordered]@{Title=$_.Title;Date=$_.Date.ToLocalTime().ToString('yyyy-MM-dd HH:mm');Result=[int]$_.ResultCode;Operation=[int]$_.Operation}
    })}
    ConvertTo-Json -InputObject $rows -Depth 3 -Compress
    """)
    if not isinstance(rows,list) or any(not isinstance(r,dict) for r in rows):
        raise RuntimeError("Histórico de atualizações indisponível.")
    return rows

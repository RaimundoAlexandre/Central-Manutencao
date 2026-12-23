"""Gerenciamento de volumes básicos por operações nativas do Windows.

A interface propõe ações; somente a reconsulta no executor autoriza alterações.
Operações compostas não são transações: erros indicam o estado parcial possível.
"""
import re
import json
from subprocess import TimeoutExpired
from disco_operacoes import literal, BARRAMENTOS
from consultas_windows import segmentos_disco
from sistema import ps

MIB = 2**20
DADOS = "{EBD0A0A2-B9E5-4433-87C0-68B6B72699C7}"
BARRAMENTOS = (*BARRAMENTOS, "SD", "MMC")
FORMATOS = ("NTFS", "exFAT", "FAT32")

def disco_editavel(d):
    """Disco básico identificado e disponível; não permite Storage Spaces."""
    return (d.get("BusType") in BARRAMENTOS and d.get("PartitionStyle") in ("GPT","MBR","RAW")
            and bool(d.get("Path") or d.get("UniqueId")) and type(d.get("Number")) is int
            and d.get("IsOffline") is False and d.get("IsReadOnly") is False
            and d.get("IsClustered") is False and d.get("HealthStatus")=="Healthy")

def volume_editavel(d,p):
    """A partição de arranque do Windows admite apenas redimensionamento."""
    if not disco_editavel(d) or not p or not all(p.get(k) is False for k in ("IsSystem","IsHidden","IsOffline","IsReadOnly")):
        return False
    return (bool(p.get("UniqueId")) and bool(p.get("VolumePath")) and
            bool(re.fullmatch("[A-Z]",str(p.get("DriveLetter")))) and
            p.get("FileSystem") in FORMATOS and
            (str(p.get("GptType")).upper()==DADOS if d["PartitionStyle"]=="GPT" else p.get("MbrType") in (7,11,12,14)))

def redimensionavel(d,p):
    """Ajustes de tamanho são restritos a NTFS básico."""
    return volume_editavel(d,p) and p.get("FileSystem")=="NTFS"

def limpar_permitido(d):
    """Disco inteiro nunca é limpo caso hospede o Windows ou sua inicialização."""
    return (disco_editavel(d) and all(d.get(k) is False for k in ("IsBoot","IsSystem","BootFromDisk"))
            and all(p.get("IsBoot") is False and p.get("IsSystem") is False for p in d.get("Partitions",[])))

def espaco_livre(d):
    """RAW ainda não possui extensão alocável: reserva margem para inicialização."""
    if d.get("PartitionStyle")=="RAW" and type(d.get("Size")) is int:
        return max(0,d["Size"]-4*MIB)
    return int(d.get("LargestFreeExtent") or 0)

def pode_estender(d,p):
    """Só apresenta Estender quando existe intervalo contíguo relevante à direita."""
    if not redimensionavel(d,p):return False
    try:
        fim=p["Offset"]+p["Size"]
        return any(q is None and inicio==fim and n>=MIB for inicio,n,q in segmentos_disco(d))
    except ValueError:return False

def receptor(d,p):
    """Só oferece reincorporação ao volume NTFS imediatamente anterior, sem mover dados."""
    if not volume_editavel(d,p) or p.get("IsBoot") is not False:return None
    try:
        for _,_,q in segmentos_disco(d):
            if q and q["Offset"]+q["Size"]==p["Offset"] and redimensionavel(d,q):return q
    except ValueError:pass
    return None

def numero(n,minimo=0):
    """Limites de valores interpolados, sem conversão de entradas arbitrárias."""
    if type(n) is not int or not minimo<=n<2**63:raise ValueError("Valor numérico inválido.")
    return str(n)

def inicio(d,virtual=True,identidade_fisica=False):
    """Reconsulta identidade única, estado e estilo de disco antes de qualquer alteração."""
    if not disco_editavel(d) or (virtual and d["BusType"]!="File Backed Virtual"):raise ValueError("Disco não elegível.")
    # Path identifica a instância física mesmo quando a assinatura GPT/MBR muda.
    if identidade_fisica and not d.get("Path"):
        raise ValueError("Identidade física estável indisponível para recriar o disco.")
    campo="Path" if identidade_fisica or not d.get("UniqueId") else "UniqueId"
    uid=literal(d[campo])
    critico=" -or $a.IsBoot -ne $false -or $a.IsSystem -ne $false -or $a.BootFromDisk -ne $false" if identidade_fisica else ""
    serial=f" -or [string]$a.SerialNumber -cne {literal(d['SerialNumber'])}" if d.get("SerialNumber") else ""
    uid_inicial=f"if($d.UniqueId -cne {literal(d['UniqueId'])}){{throw 'Identidade inicial alterada.'}}" if d.get("UniqueId") else ""
    return f"""
function DiscoAtual {{
 $r=@(Get-Disk | Where-Object {{ $_.{campo} -ceq {uid} }})
 if($r.Count -ne 1){{throw 'Identidade do disco ambígua ou ausente.'}}
 $a=$r[0]
 if($a.Number -ne {numero(d['Number'])} -or $a.Size -ne {numero(d['Size'],1)} -or $a.BusType.ToString() -ne {literal(d['BusType'])} -or $a.IsOffline -ne $false -or $a.IsReadOnly -ne $false -or $a.IsClustered -ne $false -or $a.HealthStatus.ToString() -ne 'Healthy'{serial}{critico}){{throw 'Disco alterado ou indisponível.'}}
 return $a
}}
$d=DiscoAtual
{uid_inicial}
if($d.PartitionStyle.ToString() -ne {literal(d['PartitionStyle'])}){{throw 'Estilo de disco alterado.'}}
function ProtegerDados($p) {{
 if($p.IsBoot -ne $false -or $p.IsSystem -ne $false -or ($p.DriveLetter -and $env:SystemDrive -eq ($p.DriveLetter+':'))){{throw 'Volume do Windows protegido.'}}
 $pg=@(Get-CimInstance Win32_PageFileUsage)
 if($p.DriveLetter -and @($pg | Where-Object {{$_.Name -like ($p.DriveLetter+':*')}}).Count -gt 0){{throw 'Volume contém arquivo de paginação.'}}
 foreach($c in $p.AccessPaths){{if($c -and @($pg | Where-Object {{$_.Name.StartsWith($c,[StringComparison]::OrdinalIgnoreCase)}}).Count -gt 0){{throw 'Volume contém arquivo de paginação.'}}}}
}}
"""

def proteger_recuperacao(var=None,especial=False):
    """Consulta Windows RE antes de apagar, sem modificar sua configuração.
    O caminho é independente do idioma; reservas antigas sem localização
    verificável são mantidas. O comando nunca desabilita a recuperação.
    """
    alvo_id = f" -and [int]$m.Groups[2].Value -eq ${var}.PartitionNumber" if var else ""
    script=r"""
$info=(& "$env:SystemRoot\System32\reagentc.exe" /info | Out-String)
if($LASTEXITCODE -ne 0){throw 'Não foi possível verificar a recuperação do Windows.'}
$localizacoes=[regex]::Matches($info,'(?i)harddisk(\d+)\\partition(\d+)')
"""
    if especial:script+="if($localizacoes.Count -eq 0){throw 'Localização da recuperação não confirmada.'}\n"
    return script+f"foreach($m in $localizacoes){{if([int]$m.Groups[1].Value -eq $d.Number{alvo_id}){{throw 'A recuperação do Windows utiliza este alvo.'}}}}\n"

def alvo(d,p,var="p",resize=False):
    """Confirma partição, volume e identidade de montagem no instante da ação."""
    if not volume_editavel(d,p) or (resize and not redimensionavel(d,p)) or (not resize and p.get("IsBoot") is not False):raise ValueError("Volume não elegível ou protegido.")
    tipo=(f"${var}.GptType -ne {literal(DADOS)}" if d["PartitionStyle"]=="GPT" else f"[int]${var}.MbrType -ne {numero(p['MbrType'])}")
    guard=f"if(${var}.IsBoot -eq $true){{if($env:SystemDrive -ne (${var}.DriveLetter+':')){{throw 'Volume de inicialização não confirmado.'}}}}else{{ProtegerDados ${var}}}" if resize else f"ProtegerDados ${var}"
    return f"""
${var}=Get-Partition -DiskNumber $d.Number -PartitionNumber {numero(p['PartitionNumber'],1)}
if(@(${var}).Count -ne 1 -or ${var}.UniqueId -cne {literal(p['UniqueId'])} -or ${var}.Offset -ne {numero(p['Offset'])} -or ${var}.Size -ne {numero(p['Size'],1)} -or ${var}.DriveLetter -ne {literal(p['DriveLetter'])} -or ${var}.IsSystem -ne $false -or ${var}.IsHidden -ne $false -or ${var}.IsOffline -ne $false -or ${var}.IsReadOnly -ne $false -or ({tipo})){{throw 'Partição alterada ou protegida.'}}
$v=Get-Volume -Partition ${var}
if(@($v).Count -ne 1 -or $v.Path -cne {literal(p['VolumePath'])} -or $v.FileSystem -ne {literal(p['FileSystem'])} -or $v.HealthStatus.ToString() -ne 'Healthy'){{throw 'Volume alterado ou indisponível.'}}
{guard}
"""

def tamanho_seguro(p,n):
    """Valida tamanho em disco e deixa margem de 20 GiB no volume ativo."""
    return f"""
$lim=Get-PartitionSupportedSize -InputObject ${p}
if({numero(n,MIB)} -lt $lim.SizeMin -or {n} -gt $lim.SizeMax){{throw 'Tamanho fora dos limites atuais do Windows.'}}
if(${p}.IsBoot -eq $true -and {n} -lt ${p}.Size -and ($v.SizeRemaining - (${p}.Size-{n})) -lt 20GB){{throw 'Preserve pelo menos 20 GiB livres no Windows.'}}
"""

def limites_volume(d,p,virtual=True):
    """Consulta nativa; limita a redução do Windows também pela reserva de espaço."""
    script=inicio(d,virtual)+alvo(d,p,resize=True)+"""
$l=Get-PartitionSupportedSize -InputObject $p
$m=$l.SizeMin
if($p.IsBoot -eq $true){$m=[Math]::Max([long]$m,[long]($p.Size-[Math]::Max([long]0,([long]$v.SizeRemaining-20GB))))}
@{SizeMin=$m;SizeMax=$l.SizeMax} | ConvertTo-Json -Compress
"""
    try:return json.loads(ps(script,180).strip().lstrip("\ufeff"))
    except TimeoutExpired:raise RuntimeError("O Windows demorou demais para calcular os limites. Tente novamente após encerrar outras atividades de disco.") from None
    except ValueError:raise RuntimeError("O Windows não retornou limites válidos.") from None

def formatar_particao(var,fs):
    """Formata antes de montar e confirma o sistema de arquivos e a letra."""
    if fs not in FORMATOS:raise ValueError("Formato inválido.")
    return f"""
$esperadoOffset=${var}.Offset;$esperadoSize=${var}.Size
ProtegerDados ${var}
Format-Volume -Partition ${var} -FileSystem {literal(fs)} -Confirm:$false | Out-Null
Update-HostStorageCache
$d=DiscoAtual
$r=Get-Partition -DiskNumber $d.Number -PartitionNumber ${var}.PartitionNumber
if(@($r).Count -ne 1 -or $r.Offset -ne $esperadoOffset -or $r.Size -ne $esperadoSize -or $r.IsBoot -ne $false -or $r.IsSystem -ne $false){{throw 'Formatação: identidade do volume não confirmada.'}}
$v=Get-Volume -Partition $r
if($v.FileSystem -ne {literal(fs)}){{throw 'Formatação: sistema de arquivos não confirmado.'}}
if(-not $r.DriveLetter -or [int][char]$r.DriveLetter -eq 0){{Add-PartitionAccessPath -InputObject $r -AssignDriveLetter}}
Update-HostStorageCache
$d=DiscoAtual
$r=Get-Partition -DiskNumber $d.Number -PartitionNumber $r.PartitionNumber
$v=Get-Volume -Partition $r
if($r.Offset -ne $esperadoOffset -or $r.Size -ne $esperadoSize -or -not $r.DriveLetter -or [int][char]$r.DriveLetter -eq 0 -or $v.FileSystem -ne {literal(fs)} -or -not $v.Path){{throw 'Volume formatado, mas montagem não confirmada.'}}
"""

def nova_particao(offset=None,n=None,fs="NTFS"):
    """Cria sem letra (impede aviso RAW) e valida a geometria antes de formatar."""
    args="-UseMaximumSize" if n is None else "-Size "+numero(n,MIB)
    if offset is not None:args+=" -Offset "+numero(offset,MIB)
    return f"""
$d=DiscoAtual
$q=New-Partition -InputObject $d {args}
$r=$null
for($tentativa=0;$tentativa -lt 8;$tentativa++){{
 Update-HostStorageCache
 $d=DiscoAtual
 $r=Get-Partition -DiskNumber $d.Number -PartitionNumber $q.PartitionNumber -ErrorAction SilentlyContinue
 if($r -and $r.Offset -eq $q.Offset -and $r.Size -eq $q.Size){{break}}
 Start-Sleep -Milliseconds 350
}}
if(@($r).Count -ne 1 -or $r.Offset -ne $q.Offset -or $r.Size -ne $q.Size -or ($q.UniqueId -and $r.UniqueId -cne $q.UniqueId) -or $r.IsSystem -ne $false -or $r.IsBoot -ne $false -or $r.IsHidden -ne $false -or $r.IsReadOnly -ne $false -or $r.IsOffline -ne $false){{throw 'Partição criada, mas identidade não confirmada para formatar.'}}
{formatar_particao("r",fs)}
"""

def tamanho_divisao(p,quantia):
    """Alinha o início da nova unidade a 1 MiB, mesmo se o fim atual não estiver alinhado."""
    numero(quantia,32*MIB)
    if quantia%MIB:raise ValueError("Escolha o tamanho em MiB inteiros.")
    n=((p["Offset"]+p["Size"]-quantia)//MIB)*MIB-p["Offset"]
    numero(n,MIB)
    return n,p["Size"]-n

def dividir(d,p,quantia,virtual=True):
    """Reduz e cria uma unidade exatamente no intervalo liberado."""
    n,liberado=tamanho_divisao(p,quantia)
    script=inicio(d,virtual)+alvo(d,p,resize=True)+tamanho_seguro("p",n)+f"""
Resize-Partition -InputObject $p -Size {n}
try {{
 $d=DiscoAtual
 $a=Get-Partition -DiskNumber $d.Number -PartitionNumber $p.PartitionNumber
 if($a.UniqueId -cne $p.UniqueId -or $a.Offset -ne $p.Offset -or $a.Size -ne {n}){{throw 'Redução não confirmada.'}}
 {nova_particao(p['Offset']+n,liberado)}
}} catch {{throw ('Redução efetuada; confira o espaço não alocado antes de tentar novamente. '+$_.Exception.Message)}}
"""
    return ps(script,3600)

def unir(d,p,q,virtual=True):
    """Exclui a unidade selecionada e devolve exatamente seu espaço à anterior."""
    if receptor(d,p)!=q:raise ValueError("Não há volume contíguo elegível.")
    n=q["Size"]+p["Size"]
    return ps(inicio(d,virtual)+alvo(d,p)+alvo(d,q,"q",True)+f"""
if($q.Offset+$q.Size -ne $p.Offset){{throw 'Volumes não contíguos.'}}
$l=Get-PartitionSupportedSize -InputObject $q
if($l.SizeMax -lt $q.Size -or $l.SizeMin -gt $q.Size){{throw 'Destino não admite redimensionamento.'}}
{proteger_recuperacao("p")}
$d=DiscoAtual
{alvo(d,p)}
Remove-Partition -InputObject $p -Confirm:$false
try {{
 $d=DiscoAtual
 {alvo(d,q,"q",True)}
 {tamanho_seguro("q",n)}
 Resize-Partition -InputObject $q -Size {n}
}} catch {{throw ('Partição removida; espaço pode estar não alocado. Use Estender após atualizar. '+$_.Exception.Message)}}
""",3600)

def formatavel(d,p):
    """Aceita volume de dados RAW sem letra; nunca reservas ou Windows."""
    if not disco_editavel(d) or not p or not all(p.get(k) is False for k in ("IsBoot","IsSystem","IsHidden","IsOffline","IsReadOnly")):
        return False
    return (p.get("DriveLetter") != "C" and (p.get("UniqueId") or d.get("Path")) and
            (str(p.get("GptType")).upper()==DADOS if d["PartitionStyle"]=="GPT" else p.get("MbrType") in (7,11,12,14))
            and str(p.get("FileSystem") or "").upper() in ("NTFS","EXFAT","FAT32","RAW","UNKNOWN",""))

def alvo_formatar(d,p):
    """Revalida geometria e tipo da partição, inclusive quando ainda não montada."""
    if not formatavel(d,p):raise ValueError("Partição protegida ou formato não suportado.")
    tipo=(f"$p.GptType -ne {literal(DADOS)}" if d["PartitionStyle"]=="GPT" else f"[int]$p.MbrType -ne {numero(p['MbrType'])}")
    uid=f" -or $p.UniqueId -cne {literal(p['UniqueId'])}" if p.get("UniqueId") else ""
    volume=""
    if p.get("VolumePath"):
        volume=f"$v=Get-Volume -Partition $p;if(@($v).Count -ne 1 -or $v.Path -cne {literal(p['VolumePath'])}){{throw 'Montagem alterada.'}}"
    letra=f" -or $p.DriveLetter -ne {literal(p['DriveLetter'])}" if p.get("DriveLetter") else ""
    return f"""
$p=Get-Partition -DiskNumber $d.Number -PartitionNumber {numero(p['PartitionNumber'],1)}
if(@($p).Count -ne 1 -or $p.Offset -ne {numero(p['Offset'])} -or $p.Size -ne {numero(p['Size'],1)}{uid}{letra} -or $p.IsSystem -ne $false -or $p.IsBoot -ne $false -or $p.IsHidden -ne $false -or $p.IsOffline -ne $false -or $p.IsReadOnly -ne $false -or ({tipo})){{throw 'Partição alterada ou protegida.'}}
{volume}
ProtegerDados $p
"""

def acao_volume(d,p,acao,valor=None,virtual=True):
    """Executa ação individual sem modificar outras partições."""
    script=inicio(d,virtual)+(alvo_formatar(d,p) if acao=="formatar" else alvo(d,p,resize=acao=="estender"))
    if acao=="formatar" and valor=="FAT32" and p["Size"]>32*2**30:raise ValueError("FAT32 acima de 32 GiB não é suportado em todas as versões do Windows; use exFAT.")
    if acao=="estender":
        script+=tamanho_seguro("p",valor)+f"if({valor} -le $p.Size){{throw 'Tamanho não aumenta o volume.'}};Resize-Partition -InputObject $p -Size {valor}"
    elif acao=="excluir":script+=proteger_recuperacao("p")+"\n$d=DiscoAtual\n"+alvo(d,p)+"Remove-Partition -InputObject $p -Confirm:$false"
    elif acao=="formatar":
        if valor not in FORMATOS:raise ValueError("Formato inválido.")
        script+=proteger_recuperacao("p")+"\n$d=DiscoAtual\n"+alvo_formatar(d,p)+formatar_particao("p",valor)
    elif acao=="nome":script+="Set-Volume -InputObject $v -NewFileSystemLabel "+literal(valor)
    elif acao=="letra":
        if not re.fullmatch("[D-Z]",valor):raise ValueError("Letra inválida.")
        script+=f"if(Get-Volume -DriveLetter '{valor}' -ErrorAction SilentlyContinue){{throw 'Letra já utilizada.'}}; Set-Partition -InputObject $p -NewDriveLetter '{valor}'"
    else:raise ValueError("Ação inválida.")
    return ps(script,3600)

def criar(d,n,virtual=True):
    """Cria em espaço não alocado; RAW é inicializado explicitamente como GPT."""
    numero(n,32*MIB)
    script=inicio(d,virtual,identidade_fisica=d["PartitionStyle"]=="RAW")
    if d["PartitionStyle"]=="RAW":
        if not limpar_permitido(d) or d.get("Partitions"):raise ValueError("Disco RAW não elegível.")
        script+="\nif($d.IsBoot -ne $false -or $d.IsSystem -ne $false -or $d.BootFromDisk -ne $false){throw 'Disco protegido.'}; Initialize-Disk -InputObject $d -PartitionStyle GPT | Out-Null\nUpdate-HostStorageCache\n"
    script+=f"\n$d=DiscoAtual;if($d.LargestFreeExtent -lt {n}){{throw 'Espaço não alocado insuficiente.'}}\n"+nova_particao(n=n)
    return ps(script,3600)

def limpar_disco(d,formatar=False,virtual=True,fs="NTFS"):
    """Apaga partições do disco secundário, inclusive antigas reservas verificáveis.
    Se houver WinRE e sua localização não puder ser confirmada, recusa por segurança.
    """
    if not limpar_permitido(d):raise ValueError("Disco protegido.")
    if fs not in FORMATOS:raise ValueError("Formato inválido.")
    if formatar and fs=="FAT32" and d["Size"]>32*2**30:raise ValueError("Use exFAT para discos acima de 32 GiB.")
    partes=d.get("Partitions",[])
    # Um único volume já existente não precisa perder a tabela de partições.
    if formatar and len(partes)==1 and formatavel(d,partes[0]) and d["Size"]-partes[0]["Size"]<=4*MIB:
        return acao_volume(d,partes[0],"formatar",fs,virtual)
    especial=any(p.get("Type")=="Recovery" or str(p.get("GptType")).upper()=="{DE94BBA4-06D1-4D40-A16A-BFD50179D6AC}" or p.get("MbrType")==39 for p in partes)
    script=inicio(d,virtual,identidade_fisica=True)+proteger_recuperacao(especial=especial)+"""
$d=DiscoAtual
if($d.IsBoot -ne $false -or $d.IsSystem -ne $false -or $d.BootFromDisk -ne $false){throw 'Disco de inicialização protegido.'}
$partes=@(Get-Partition | Where-Object DiskNumber -eq $d.Number)
"""
    script+=f"if($partes.Count -ne {len(partes)}){{throw 'Mapa alterado.'}}\n"
    for p in partes:
        uid=f" -and $_.UniqueId -ceq {literal(p['UniqueId'])}" if p.get("UniqueId") else ""
        script+=f"""
$t=@($partes | Where-Object {{$_.PartitionNumber -eq {numero(p['PartitionNumber'],1)}{uid} -and $_.Offset -eq {numero(p['Offset'])} -and $_.Size -eq {numero(p['Size'],1)}}})
if($t.Count -ne 1){{throw 'Mapa alterado.'}}
ProtegerDados $t[0]
"""
    if d['PartitionStyle']!='RAW':script+="\nClear-Disk -InputObject $d -RemoveData -RemoveOEM -Confirm:$false\nUpdate-HostStorageCache\n"
    script+="\n$d=DiscoAtual;if($d.PartitionStyle.ToString() -ne 'RAW'){throw 'Limpeza não confirmada.'}\n"
    if formatar:
        script+="\n$d=DiscoAtual;if($d.PartitionStyle -ne 'RAW'){throw 'Disco não está vazio.'};Initialize-Disk -InputObject $d -PartitionStyle GPT | Out-Null\nUpdate-HostStorageCache\n"+nova_particao(fs=fs)
    return ps(script,3600)

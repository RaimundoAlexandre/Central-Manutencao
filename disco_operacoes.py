"""Operações de partição por identidade, com proteção de discos do sistema.
Sem inicialização ou limpeza de disco inteiro; somente dados GPT/NTFS elegíveis.
"""
import re
from sistema import read_json, ps

BARRAMENTOS = ("File Backed Virtual","SATA","NVMe","USB","SAS","ATA","SCSI")

GUID = re.compile(r"\{?[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\}?")

def literal(value):
    """Escapa um valor retornado pelo Windows como literal PowerShell."""
    if not isinstance(value,str) or not value or len(value)>1024 or any(c in value for c in "\r\n\0"):
        raise ValueError("Identidade inválida.")
    return "'" + value.replace("'","''") + "'"

def proteger_disco_script():
    """Bloqueia discos com partições de arranque/recuperação ou pagefile em qualquer volume."""
    return """
$particoesAlvo=@(Get-Partition -ErrorAction Stop | Where-Object DiskNumber -eq $d.Number)
if(@($particoesAlvo | Where-Object {$_.IsBoot -ne $false -or $_.IsSystem -ne $false -or $_.GptType -in @('{C12A7328-F81F-11D2-BA4B-00A0C93EC93B}','{DE94BBA4-06D1-4D40-A16A-BFD50179D6AC}')}).Count -gt 0){throw 'Disco contém partição crítica.'}
$paginas=@(Get-CimInstance Win32_PageFileUsage -ErrorAction Stop)
foreach($particaoAlvo in $particoesAlvo){
  if($particaoAlvo.DriveLetter -and ($env:SystemDrive -eq ($particaoAlvo.DriveLetter+':') -or @($paginas | Where-Object {$_.Name -like ($particaoAlvo.DriveLetter+':*')}).Count -gt 0)){throw 'Disco em uso pelo sistema.'}
}
"""


def proteger(dado,somente_virtual=True):
    """Recusa alvo ausente, ambíguo ou fora do escopo de testes."""
    if not isinstance(dado,dict) or (somente_virtual and dado.get("BusType")!="File Backed Virtual") or dado.get("BusType") not in BARRAMENTOS:
        raise ValueError("Tipo de disco não permitido para esta operação.")
    for k in ("DiskNumber","PartitionNumber","Offset","Size"):
        if type(dado.get(k)) is not int or dado[k]<0:
            raise ValueError("Identidade numérica inválida.")
    if dado["Size"]<=0 or dado["PartitionNumber"]<=0:raise ValueError("Partição vazia ou inválida.")
    letra=dado.get("DriveLetter")
    guid=dado.get("Guid")
    if not isinstance(letra,str) or not re.fullmatch("[A-Z]",letra) or not isinstance(guid,str) or not GUID.fullmatch(guid):
        raise ValueError("Partição sem identidade GPT ou sem letra.")
    if dado.get("IsBoot") is not False or dado.get("IsSystem") is not False:
        raise ValueError("Partição protegida.")
    bus=literal(dado.get("BusType"))
    disco=literal(dado.get("DiskUniqueId"))
    part=literal(dado.get("UniqueId"))
    # O estado real sempre é reconsultado; para mutações físicas o volume
    # também precisa ter GUID de montagem inequívoco.
    volume_guard=""
    if not somente_virtual and dado.get("VolumePath"):
        volume_guard=f"if($v.Path -cne {literal(dado['VolumePath'])}){{throw 'Volume alterado.'}}"
    return f"""
$d=Get-Disk -Number {dado['DiskNumber']}
if(@($d).Count -ne 1 -or $d.UniqueId -cne {disco} -or $d.BusType.ToString() -ne {bus} -or
    $d.IsBoot -ne $false -or $d.IsSystem -ne $false -or $d.IsOffline -ne $false -or $d.IsReadOnly -ne $false -or $d.PartitionStyle -ne 'GPT'){{throw 'Disco alterado ou protegido.'}}
{proteger_disco_script()}
$p=@(Get-Partition -Disk $d | Where-Object PartitionNumber -eq {dado['PartitionNumber']})
if($p.Count -ne 1){{throw 'Partição não identificada.'}}
$p=$p[0]
if(@($p).Count -ne 1 -or $p.UniqueId -cne {part} -or $p.Guid -ne {literal(guid)} -or
    $p.Offset -ne {dado['Offset']} -or $p.Size -ne {dado['Size']} -or $p.DriveLetter -ne '{letra}' -or
    $p.IsBoot -ne $false -or $p.IsSystem -ne $false -or $p.IsReadOnly -ne $false -or $p.IsHidden -ne $false -or $p.IsOffline -ne $false -or
    $p.GptType -ne '{{EBD0A0A2-B9E5-4433-87C0-68B6B72699C7}}'){{throw 'Partição alterada ou protegida.'}}
$v=Get-Volume -Partition $p
if(@($v).Count -ne 1 -or $v.DriveLetter -ne '{letra}' -or $v.FileSystem -ne 'NTFS' -or $v.HealthStatus -ne 'Healthy'){{throw 'Volume não suportado.'}}
{volume_guard}
if($env:SystemDrive -eq '{letra}:' -or @(Get-CimInstance Win32_PageFileUsage | Where-Object {{$_.Name -like '{letra}:*'}}).Count -gt 0){{throw 'Volume em uso pelo sistema.'}}
"""

def limites(dado,somente_virtual=True):
    """Consulta limites atuais do sistema de arquivos, sem redimensionar."""
    return read_json(proteger(dado,somente_virtual)+"Get-PartitionSupportedSize -InputObject $p | Select-Object SizeMin,SizeMax | ConvertTo-Json -Compress")

def executar(dado,acao,tamanho=None,somente_virtual=True):
    """Revalida todos os identificadores imediatamente antes do comando."""
    if not somente_virtual and dado.get("BusType")!="File Backed Virtual" and not dado.get("VolumePath"):raise ValueError("Identidade do volume indisponível.")
    script=proteger(dado,somente_virtual)
    if acao=="formatar":
        script+="Format-Volume -Partition $p -FileSystem NTFS -Confirm:$false | Out-String"
    elif acao=="excluir":
        script+="Remove-Partition -InputObject $p -Confirm:$false"
    elif acao=="redimensionar":
        if type(tamanho) is not int or tamanho<=0 or tamanho>2**63-1:
            raise ValueError("Tamanho inválido.")
        script+=f"$lim=Get-PartitionSupportedSize -InputObject $p;if({tamanho} -lt $lim.SizeMin -or {tamanho} -gt $lim.SizeMax){{throw 'Limite alterado.'}};Resize-Partition -InputObject $p -Size {tamanho}"
    else:raise ValueError("Operação inválida.")
    return ps(script,3600)


def editar_volume(dado,acao,valor):
    """Somente volumes de dados GPT/NTFS identificados; alteração de rótulo/letra
    exige revisão e revalidação.
    """
    script=proteger(dado,somente_virtual=False)
    if acao=="nome":
        if not isinstance(valor,str) or len(valor)>32 or not valor.strip():raise ValueError("Nome de volume inválido.")
        script+="Set-Volume -InputObject $v -NewFileSystemLabel "+literal(valor)
    elif acao=="letra":
        if not isinstance(valor,str) or not re.fullmatch("[D-Z]",valor):raise ValueError("Letra inválida.")
        script+=f"if(Get-Volume -DriveLetter '{valor}' -ErrorAction SilentlyContinue){{throw 'Letra já utilizada.'}}; Set-Partition -InputObject $p -NewDriveLetter '{valor}'"
    else:raise ValueError("Operação inválida.")
    return ps(script,90)

def criar_particao(disco,tamanho,somente_virtual=True):
    """Cria em intervalo livre de um disco GPT de dados; não inicializa."""
    if not isinstance(disco,dict) or disco.get("BusType") not in BARRAMENTOS or (somente_virtual and disco.get("BusType")!="File Backed Virtual") or type(disco.get("Number")) is not int or disco["Number"]<0:
        raise ValueError("Escolha um disco de dados elegível.")
    if type(tamanho) is not int or tamanho<2**20 or tamanho>2**63-1:raise ValueError("Tamanho inválido.")
    uid=literal(disco.get("UniqueId"));bus=literal(disco.get("BusType"))
    script=f"""
$d=Get-Disk -Number {disco['Number']}
if(@($d).Count -ne 1 -or $d.UniqueId -cne {uid} -or $d.BusType.ToString() -ne {bus} -or
  $d.IsBoot -ne $false -or $d.IsSystem -ne $false -or $d.IsOffline -ne $false -or $d.IsReadOnly -ne $false -or $d.PartitionStyle -ne 'GPT' -or $d.LargestFreeExtent -lt {tamanho}){{throw 'Disco alterado, protegido ou espaço insuficiente.'}}
{proteger_disco_script()}
$p=New-Partition -InputObject $d -Size {tamanho} -AssignDriveLetter
if(@($p).Count -ne 1 -or $p.DiskNumber -ne $d.Number -or $p.IsBoot -ne $false -or $p.IsSystem -ne $false){{throw 'Partição recém-criada não confirmada.'}}
# Revalida o mesmo disco e a partição criada antes de formatar.
$atual=Get-Disk -Number $d.Number
if(@($atual).Count -ne 1 -or $atual.UniqueId -cne {uid} -or $atual.BusType.ToString() -ne {bus} -or $atual.IsBoot -ne $false -or $atual.IsSystem -ne $false -or $atual.IsOffline -ne $false -or $atual.IsReadOnly -ne $false -or $atual.PartitionStyle -ne 'GPT'){{throw 'Disco alterado após criação.'}}
$q=Get-Partition -DiskNumber $atual.Number -PartitionNumber $p.PartitionNumber
if(@($q).Count -ne 1 -or -not $p.UniqueId -or -not $p.Guid -or $q.UniqueId -cne $p.UniqueId -or $q.Guid -ne $p.Guid -or $q.Offset -ne $p.Offset -or $q.Size -ne $p.Size -or $q.IsBoot -ne $false -or $q.IsSystem -ne $false -or $q.GptType -ne '{{EBD0A0A2-B9E5-4433-87C0-68B6B72699C7}}'){{throw 'Identidade da nova partição não confirmada.'}}
Format-Volume -Partition $q -FileSystem NTFS -Confirm:$false | Out-String
"""
    return ps(script,3600)


def criar_virtual(disco,tamanho):
    """Compatibilidade com o fluxo anterior, restrito a VHD."""
    return criar_particao(disco,tamanho,True)

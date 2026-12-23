"""Operações de partição por identidade, limitadas a VHD nesta revisão de testes.

A liberação para discos físicos depende de validação real no Windows. Nenhum
comando de inicialização ou limpeza de disco inteiro é fornecido.
"""
import re
from sistema import read_json, ps

GUID = re.compile(r"\{?[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\}?")

def literal(value):
    """Escapa um valor retornado pelo Windows como literal PowerShell."""
    if not isinstance(value,str) or not value or len(value)>1024 or any(c in value for c in "\r\n\0"):
        raise ValueError("Identidade inválida.")
    return "'" + value.replace("'","''") + "'"

def proteger(dado,somente_virtual=True):
    """Recusa alvo ausente, ambíguo ou fora do escopo de testes."""
    if not isinstance(dado,dict) or (somente_virtual and dado.get("BusType")!="File Backed Virtual") or dado.get("BusType") not in ("File Backed Virtual","SATA","NVMe","USB","SAS","ATA","SCSI"):
        raise ValueError("Nesta versão de testes, operações de partição estão restritas a VHD/VHDX.")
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
    return f"""
$d=Get-Disk -Number {dado['DiskNumber']}
if(@($d).Count -ne 1 -or $d.UniqueId -cne {disco} -or $d.BusType.ToString() -ne {bus} -or
    $d.IsBoot -ne $false -or $d.IsSystem -ne $false -or $d.IsOffline -ne $false -or $d.IsReadOnly -ne $false -or $d.PartitionStyle -ne 'GPT'){{throw 'Disco alterado ou protegido.'}}
$p=Get-Partition -DiskNumber $d.Number -PartitionNumber {dado['PartitionNumber']}
if(@($p).Count -ne 1 -or $p.UniqueId -cne {part} -or $p.Guid -ne {literal(guid)} -or
    $p.Offset -ne {dado['Offset']} -or $p.Size -ne {dado['Size']} -or $p.DriveLetter -ne '{letra}' -or
    $p.IsBoot -ne $false -or $p.IsSystem -ne $false -or $p.IsReadOnly -ne $false -or $p.IsHidden -ne $false -or $p.IsOffline -ne $false -or
    $p.GptType -ne '{{EBD0A0A2-B9E5-4433-87C0-68B6B72699C7}}'){{throw 'Partição alterada ou protegida.'}}
$v=Get-Volume -DriveLetter '{letra}'
if(@($v).Count -ne 1 -or $v.FileSystem -ne 'NTFS' -or $v.HealthStatus -ne 'Healthy'){{throw 'Volume não suportado.'}}
if($env:SystemDrive -eq '{letra}:' -or @(Get-CimInstance Win32_PageFileUsage | Where-Object {{$_.Name -like '{letra}:*'}}).Count -gt 0){{throw 'Volume em uso pelo sistema.'}}
"""

def limites(dado):
    """Consulta limites atuais do sistema de arquivos, sem redimensionar."""
    return read_json(proteger(dado)+"Get-PartitionSupportedSize -InputObject $p | Select-Object SizeMin,SizeMax | ConvertTo-Json -Compress")

def executar(dado,acao,tamanho=None):
    """Revalida todos os identificadores imediatamente antes do comando."""
    script=proteger(dado)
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
    exige revisão e revalidação. Operações destrutivas continuam limitadas a VHD.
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

def criar_virtual(disco,tamanho):
    """Cria partição somente em VHD GPT de teste, sem limpar ou inicializar disco."""
    if not isinstance(disco,dict) or disco.get("BusType")!="File Backed Virtual" or type(disco.get("Number")) is not int or disco["Number"]<0:
        raise ValueError("Escolha um VHD de teste.")
    if type(tamanho) is not int or tamanho<2**20 or tamanho>2**63-1:raise ValueError("Tamanho inválido.")
    uid=literal(disco.get("UniqueId"))
    script=f"""
$d=Get-Disk -Number {disco['Number']}
if(@($d).Count -ne 1 -or $d.UniqueId -cne {uid} -or $d.BusType.ToString() -ne 'File Backed Virtual' -or
  $d.IsBoot -ne $false -or $d.IsSystem -ne $false -or $d.IsOffline -ne $false -or $d.IsReadOnly -ne $false -or $d.PartitionStyle -ne 'GPT' -or $d.LargestFreeExtent -lt {tamanho}){{throw 'Disco alterado, protegido ou espaço insuficiente.'}}
$p=New-Partition -DiskNumber $d.Number -Size {tamanho} -AssignDriveLetter
if(@($p).Count -ne 1 -or $p.DiskNumber -ne $d.Number -or $p.IsBoot -ne $false -or $p.IsSystem -ne $false){{throw 'Partição recém-criada não confirmada.'}}
# Revalida o mesmo disco virtual e a partição criada antes de formatar.
$atual=Get-Disk -Number $d.Number
if(@($atual).Count -ne 1 -or $atual.UniqueId -cne {uid} -or $atual.BusType.ToString() -ne 'File Backed Virtual' -or $atual.IsBoot -ne $false -or $atual.IsSystem -ne $false -or $atual.IsOffline -ne $false -or $atual.IsReadOnly -ne $false -or $atual.PartitionStyle -ne 'GPT'){{throw 'Disco alterado após criação.'}}
$q=Get-Partition -DiskNumber $atual.Number -PartitionNumber $p.PartitionNumber
if(@($q).Count -ne 1 -or -not $p.UniqueId -or -not $p.Guid -or $q.UniqueId -cne $p.UniqueId -or $q.Guid -ne $p.Guid -or $q.Offset -ne $p.Offset -or $q.Size -ne $p.Size -or $q.IsBoot -ne $false -or $q.IsSystem -ne $false -or $q.GptType -ne '{{EBD0A0A2-B9E5-4433-87C0-68B6B72699C7}}'){{throw 'Identidade da nova partição não confirmada.'}}
Format-Volume -Partition $q -FileSystem NTFS -Confirm:$false | Out-String
"""
    return ps(script,3600)

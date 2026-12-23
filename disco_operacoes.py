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

def proteger(dado):
    """Recusa alvo ausente, ambíguo ou fora do escopo de testes."""
    if not isinstance(dado,dict) or dado.get("BusType")!="File Backed Virtual":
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
    disco=literal(dado.get("DiskUniqueId"))
    part=literal(dado.get("UniqueId"))
    return f"""
$d=Get-Disk -Number {dado['DiskNumber']}
if(@($d).Count -ne 1 -or $d.UniqueId -cne {disco} -or $d.BusType.ToString() -ne 'File Backed Virtual' -or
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

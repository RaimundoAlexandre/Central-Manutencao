# Somente consulta. Nenhuma gravação, formatação, desmontagem ou mudança de configuração.
param([ValidatePattern('^[D-Z]$')][string]$Letra='E')
$ErrorActionPreference='Stop'
try {
    $p=Get-Partition -DriveLetter $Letra
    $d=$p | Get-Disk
    $v=Get-Volume -DriveLetter $Letra
    $root="$Letra`:\"
    $r=[ordered]@{
        Windows=(Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber)
        Elevado=([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
        Unidade=$Letra
        Disco=($d | Select-Object Number,FriendlyName,BusType,Size,PartitionStyle,IsBoot,IsSystem,IsOffline,IsReadOnly,BootFromDisk,IsClustered,LogicalSectorSize,PhysicalSectorSize)
        Particao=($p | Select-Object DiskNumber,PartitionNumber,Offset,Size,IsBoot,IsSystem,IsHidden,IsReadOnly,IsOffline,OperationalStatus,MbrType)
        Volume=($v | Select-Object FileSystem,Size,SizeRemaining,HealthStatus,Path)
        Pagefiles=@(Get-CimInstance Win32_PageFileUsage | Select-Object Name)
        Entradas=@(Get-ChildItem -LiteralPath $root -Force | Select-Object Name,Attributes,Length)
        VhdTeste=(Test-Path -LiteralPath (Join-Path $root 'WinOptimusTeste.vhdx'))
    }
    $r | ConvertTo-Json -Depth 6
} catch { Write-Error $_ }

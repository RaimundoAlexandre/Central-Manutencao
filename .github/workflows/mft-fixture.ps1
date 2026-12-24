# Somente CI descartável: cria mídia virtual própria, nunca seleciona disco físico.
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {
    throw 'Fixture permitida somente em runner hospedado descartável.'
}
$path = Join-Path $env:RUNNER_TEMP ('winoptimus-' + [guid]::NewGuid() + '.vhd')
$script = "$path.txt"
$attached = $false
try {
    try {
        @("create vdisk file=`"$path`" maximum=2048 type=expandable", "select vdisk file=`"$path`"", "attach vdisk") | Set-Content -Encoding ascii $script
        & diskpart.exe /s $script | Out-Host
        if ($LASTEXITCODE -ne 0) { throw 'Não foi possível montar mídia virtual' }
        $image = Get-DiskImage -ImagePath $path -ErrorAction Stop
        $attached = $image.Attached
        $disks = @($image | Get-Disk -ErrorAction Stop)
        if ($disks.Count -ne 1) { throw 'Identidade da mídia virtual ambígua' }
        $disk = $disks[0]
        if (-not $attached -or $disk.IsBoot -or $disk.IsSystem -or $disk.PartitionStyle -ne 'RAW' -or
            $disk.BusType -ne 'File Backed Virtual' -or $disk.Size -ne 2GB) {
            throw 'Identidade da mídia virtual recusada; nenhum disco será formatado'
        }
        # Exclusivamente o objeto associado ao arquivo VHD novo e verificado.
        $partition = $disk | Initialize-Disk -PartitionStyle GPT -PassThru | New-Partition -UseMaximumSize -AssignDriveLetter
        $volume = $partition | Format-Volume -FileSystem NTFS -NewFileSystemLabel 'WinOptimusFixture' -Confirm:$false
        $letter = $volume.DriveLetter
        if (-not $letter -or $partition.DiskNumber -ne $disk.Number) { throw 'Partição de teste sem identidade' }
        $root = "${letter}:\"
        # Diário criado APENAS na mídia descartável, jamais pelo WinOptimus.
        & fsutil usn createjournal m=33554432 a=8388608 "${letter}:"
        if ($LASTEXITCODE -ne 0) { throw 'Diário de teste indisponível' }
        $env:WINOPTIMUS_TEST_VHD = $root
    } catch {
        Write-Warning ("VHD indisponível; usar pasta NTFS real: " + $_.Exception.Message)
        Remove-Item Env:WINOPTIMUS_TEST_VHD -ErrorAction SilentlyContinue
    }
    python benchmark_mft_integrado.py | Tee-Object -FilePath benchmark-mft-integrado.json
    if ($LASTEXITCODE -ne 0) { throw 'Falha de equivalência do índice integrado' }
} finally {
    if (Test-Path -LiteralPath $path) {
        # Desmontar pela identidade do arquivo, jamais por número de disco.
        $image = Get-DiskImage -ImagePath $path -ErrorAction SilentlyContinue
        if ($image -and $image.Attached) {
            Dismount-DiskImage -ImagePath $path -ErrorAction Stop | Out-Null
        }
        Remove-Item -LiteralPath $path -Force
    }
    Remove-Item -LiteralPath $script -ErrorAction SilentlyContinue
}

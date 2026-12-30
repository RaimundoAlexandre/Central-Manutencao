# Dedicated GitHub Windows runner only. No physical disk is initialized/formatted.
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or !$env:RUNNER_TEMP) {throw 'Requires disposable GitHub Actions Windows runner'}
$base=(Resolve-Path "$PSScriptRoot/..").Path
$src=Join-Path $base '.buildenv/flash-source'
$py=Join-Path $base '.buildenv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $py -PathType Leaf)) {throw 'Python environment not prepared'}
& $py -c "import psutil, capacidade_flash, mapa_flash"
if ($LASTEXITCODE -ne 0) {throw 'Required validation dependencies missing'}
$exe=Join-Path $base '.buildenv/flash_engine/winoptimus_flash.exe'
$dir=Join-Path $env:RUNNER_TEMP ("WinOptimus-flash-"+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $dir | Out-Null
$image=Join-Path $dir 'lab.vhdx'
$script=Join-Path $dir 'create.txt'
try {
    # DiskPart only creates and attaches a brand-new file. Partitioning is done
    # separately after verifying its exact image-to-disk association.
    @("create vdisk file=`"$image`" maximum=1024 type=expandable","select vdisk file=`"$image`"","attach vdisk","exit") | Set-Content -LiteralPath $script -Encoding ASCII
    & diskpart /s $script
    if ($LASTEXITCODE -ne 0) {throw 'Cannot create isolated VHD'}
    $i=Get-DiskImage -ImagePath $image
    $ds=@($i | Get-Disk)
    if (!$i.Attached -or $ds.Count -ne 1) {throw 'VHD mapping ambiguous'}
    $d=$ds[0]
    if ($d.Number -eq 0 -or $d.IsBoot -or $d.IsSystem -or $d.BootFromDisk -or $d.IsOffline -or $d.IsReadOnly -or $d.PartitionStyle -ne 'RAW' -or "$($d.BusType)" -ne 'File Backed Virtual' -or $d.Size -ne 1GB) {throw 'Refusing non-laboratory disk'}
    Initialize-Disk -InputObject $d -PartitionStyle MBR
    $d=Get-DiskImage -ImagePath $image | Get-Disk
    if ($d.IsBoot -or $d.IsSystem -or "$($d.BusType)" -ne 'File Backed Virtual' -or $d.Size -ne 1GB) {throw 'VHD identity changed'}
    $p=New-Partition -InputObject $d -UseMaximumSize -AssignDriveLetter
    if ($p.DiskNumber -ne $d.Number -or "$($p.DriveLetter)" -notmatch '^[D-Z]$') {throw 'VHD partition identity changed'}
    $v=Format-Volume -Partition $p -FileSystem NTFS -NewFileSystemLabel WOPT_FLASH_LAB -Force -Confirm:$false
    $v=Get-Volume -DriveLetter $p.DriveLetter
    $env:WINOPTIMUS_FLASH_LAB_GUID=$v.Path
    $env:WINOPTIMUS_FLASH_LAB_DISK="$($d.Number)"
    # Production executable must reject this same virtual disk and system disk.
    & $py -c "import json,subprocess,sys; r=subprocess.run([sys.argv[1],'test',*sys.argv[2:]],capture_output=True,text=True); print(r.stdout); assert r.returncode==2 and json.loads(r.stdout)['type']=='error'" $exe $v.Path "$($d.Number)" "$($p.Offset)" "$($p.Size)" "$($d.Size)"
    if ($LASTEXITCODE -ne 0) {throw 'Production VHD refusal failed'}
    $c=Get-Partition -DriveLetter C
    $cd=$c | Get-Disk
    $cv=Get-Volume -DriveLetter C
    & $py -c "import json,subprocess,sys; r=subprocess.run([sys.argv[1],'test',*sys.argv[2:]],capture_output=True,text=True); print(r.stdout); assert r.returncode==2 and json.loads(r.stdout)['type']=='error'" $exe $cv.Path "$($cd.Number)" "$($c.Offset)" "$($c.Size)" "$($cd.Size)"
    if ($LASTEXITCODE -ne 0) {throw 'Production system disk refusal failed'}
    # Same Rust engine and lifecycle as production, test-only virtual target.
    $logs = & cargo test --locked --release --manifest-path "$src/Cargo.toml" --target-dir "$src/target" --bin winoptimus_flash native_file_lifecycle -- --nocapture
    if ($LASTEXITCODE -ne 0) {throw 'Native cancellation/quick/full lifecycle failed'}
    $logs | Write-Host
    $logs | Set-Content -LiteralPath (Join-Path $dir 'native.log') -Encoding utf8
    & $py "$base/flash_engine/validar_mapa_nativo.py" (Join-Path $dir 'native.log')
    if ($LASTEXITCODE -ne 0) {throw 'Native map protocol failed'}
} finally {
    Remove-Item Env:WINOPTIMUS_FLASH_LAB_GUID,Env:WINOPTIMUS_FLASH_LAB_DISK -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $image) {
        $i=Get-DiskImage -ImagePath $image -ErrorAction SilentlyContinue
        if ($i -and $i.Attached) {Dismount-DiskImage -ImagePath $image -ErrorAction Stop}
        Remove-Item -LiteralPath $image -Force
    }
    if (Test-Path -LiteralPath $script) {Remove-Item -LiteralPath $script -Force}
    if (Test-Path -LiteralPath (Join-Path $dir "native.log")) {Remove-Item -LiteralPath (Join-Path $dir "native.log") -Force}
    Remove-Item -LiteralPath $dir
}

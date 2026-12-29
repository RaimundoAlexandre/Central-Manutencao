# Compile the reviewed upstream revision, never download a random executable.
$ErrorActionPreference='Stop'
$base=(Resolve-Path "$PSScriptRoot/..").Path
$src=Join-Path $base '.buildenv/flash-source'
$out=Join-Path $base '.buildenv/flash_engine'
$sha='206380abd9e96346afa4cf42c850417ebde5fa1e'
$novo=!(Test-Path $src)
if ($novo) {
    git clone --no-checkout https://github.com/Dissimilis/FlashTester.git $src
    if ($LASTEXITCODE -ne 0) {throw 'FlashTester source unavailable'}
    git -C $src config core.autocrlf false
    if ($LASTEXITCODE -ne 0) {throw 'Cannot configure source line endings'}
}
# Only undo the exact telemetry-only patch from a previous build.
$patch=Join-Path $PSScriptRoot 'probe_eventos.patch'
if (!$novo -and (git -C $src status --porcelain --untracked-files=no)) {
    git -C $src apply --ignore-space-change --reverse --check $patch
    if ($LASTEXITCODE -ne 0) {throw 'Unexpected tracked changes'}
    git -C $src apply --ignore-space-change --reverse $patch
    if ($LASTEXITCODE -ne 0) {throw 'Cannot reset telemetry patch'}
}
git -C $src checkout --detach $sha
if ($LASTEXITCODE -ne 0 -or (git -C $src rev-parse HEAD).Trim() -ne $sha) {throw 'FlashTester revision mismatch'}
# Do not reuse modified upstream sources.
if (git -C $src status --porcelain --untracked-files=no) {throw 'Unexpected tracked changes in FlashTester source'}
git -C $src apply --ignore-space-change --check $patch
if ($LASTEXITCODE -ne 0) {throw 'Telemetry patch does not match reviewed source'}
git -C $src apply --ignore-space-change $patch
if ($LASTEXITCODE -ne 0) {throw 'Telemetry patch failed'}
New-Item -ItemType Directory -Force "$src/src/bin",$out | Out-Null
Copy-Item -LiteralPath "$PSScriptRoot/winoptimus_flash.rs" -Destination "$src/src/bin/winoptimus_flash.rs" -Force
cargo build --locked --release --manifest-path "$src/Cargo.toml" --target-dir "$src/target" --bin winoptimus_flash
if ($LASTEXITCODE -ne 0) {throw 'FlashTester build failed'}
Copy-Item "$src/target/release/winoptimus_flash.exe" "$out/winoptimus_flash.exe" -Force
Copy-Item "$src/LICENSE" "$out/LICENSE-FlashTester.txt" -Force
Copy-Item "$src/Cargo.lock" "$out/Cargo.lock" -Force
$metadata=cargo metadata --locked --format-version 1 --manifest-path "$src/Cargo.toml"
if ($LASTEXITCODE -ne 0) {throw 'Cargo metadata failed'}
$notices=New-Item -ItemType Directory -Force "$out/licenses"
$lines=foreach($pkg in ($metadata | ConvertFrom-Json).packages) {
    if (!$pkg.source) {continue}
    "$($pkg.name) $($pkg.version) | $($pkg.license) | $($pkg.repository)"
    $folder=New-Item -ItemType Directory -Force "$($notices.FullName)/$($pkg.name)-$($pkg.version)"
    $dir=Split-Path $pkg.manifest_path
    Get-ChildItem -LiteralPath $dir -File | Where-Object {$_.Name -match '^(LICENSE|LICENCE|COPYING|NOTICE|COPYRIGHT)'} | Copy-Item -Destination $folder.FullName
    if ($pkg.license_file) {Copy-Item -LiteralPath (Join-Path $dir $pkg.license_file) -Destination $folder.FullName}
}
$lines | Set-Content -Encoding utf8 "$out/licenses/COMPONENTES.txt"
@{source=$sha;protocol=2;sha256=(Get-FileHash "$out/winoptimus_flash.exe" -Algorithm SHA256).Hash.ToLower()} | ConvertTo-Json -Compress | Set-Content -Encoding utf8 "$out/motor.json"
$v=& "$out/winoptimus_flash.exe" --version | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $v.engine -ne 'FlashTester 0.4.1' -or $v.protocol -ne 2) {throw 'Invalid engine protocol'}
# Non-destructive native refusal: the adapter must reject disk arguments and C: with no write.
# Actions enables native-command error handling. Test expected nonzero exit
# inside Python so a successful refusal does not fail the PowerShell step.
python -c "import json,subprocess,sys; r=subprocess.run([sys.argv[1],'probe','C:','0','1','1','1'],capture_output=True,text=True); print(r.stdout); assert r.returncode==2 and json.loads(r.stdout)['type']=='error'" "$out/winoptimus_flash.exe"
if ($LASTEXITCODE -ne 0) {throw 'Protected target refusal failed'}

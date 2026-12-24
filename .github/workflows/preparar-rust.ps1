# Compila uma única wheel para o Python 3.12 do instalador e preserva licenças Rust.
$ErrorActionPreference = 'Stop'
rustup toolchain install stable --profile minimal
if ($LASTEXITCODE -ne 0) { throw 'Falha no toolchain Rust' }
$env:RUSTUP_TOOLCHAIN = 'stable'
python -m pip install 'maturin==1.17.0'
if ($LASTEXITCODE -ne 0) { throw 'Falha no Maturin' }
cargo generate-lockfile --manifest-path rust_index/Cargo.toml
if ($LASTEXITCODE -ne 0) { throw 'Falha no lockfile' }
$venv = (Resolve-Path .buildenv/Scripts/python.exe).Path
maturin build --locked --release --manifest-path rust_index/Cargo.toml --interpreter "$venv" --out .buildenv/rust-wheel
if ($LASTEXITCODE -ne 0) { throw 'Falha na extensão Rust' }
$wheel = @(Get-ChildItem .buildenv/rust-wheel/*.whl)
if ($wheel.Count -ne 1) { throw 'Wheel Rust ausente ou ambígua' }
& $venv -m pip install $wheel[0].FullName
if ($LASTEXITCODE -ne 0) { throw 'Falha na instalação da extensão' }
& $venv -c "import winoptimus_index as n; assert n.API_VERSION == 1 and hasattr(n,'MftScanner')"
if ($LASTEXITCODE -ne 0) { throw 'API Rust incompatível' }
$metadata = cargo metadata --locked --format-version 1 --manifest-path rust_index/Cargo.toml
if ($LASTEXITCODE -ne 0) { throw 'Falha nos metadados Rust' }
$packages = ($metadata | ConvertFrom-Json).packages
$notices = New-Item -ItemType Directory -Force .buildenv/rust-licenses
$lines = foreach ($pkg in $packages) {
    if (-not $pkg.source) { continue }
    "$($pkg.name) $($pkg.version) | $($pkg.license) | $($pkg.repository)"
    $base = Split-Path $pkg.manifest_path
    $folder = New-Item -ItemType Directory -Force (Join-Path $notices.FullName "$($pkg.name)-$($pkg.version)")
    Get-ChildItem -LiteralPath $base -File | Where-Object { $_.Name -match '^(LICENSE|LICENCE|COPYING|NOTICE|COPYRIGHT)' } | Copy-Item -Destination $folder.FullName
    if ($pkg.license_file) { Copy-Item -LiteralPath (Join-Path $base $pkg.license_file) -Destination $folder.FullName }
}
$lines | Set-Content -Encoding utf8 (Join-Path $notices.FullName 'COMPONENTES.txt')
Copy-Item rust_index/Cargo.lock -Destination $notices.FullName

# Compila uma única wheel para o Python 3.12 do instalador e preserva licenças Rust.
$ErrorActionPreference = 'Stop'
rustup toolchain install stable --profile minimal
if ($LASTEXITCODE -ne 0) { throw 'Falha no toolchain Rust' }
$env:RUSTUP_TOOLCHAIN = 'stable'
python -m pip install 'maturin==1.17.0'
if ($LASTEXITCODE -ne 0) { throw 'Falha no Maturin' }
# Lock versionado, atualização direcionada do PyO3; nunca resolver novamente em CI.
if (!(Test-Path rust_index/Cargo.lock -PathType Leaf)) { throw 'Cargo.lock versionado ausente' }
# Auditor oficial pré-compilado e com digest conferido; evita compilar outro projeto.
$auditZip = '.buildenv/rust-audit.zip'
Invoke-WebRequest 'https://github.com/rustsec/rustsec/releases/download/cargo-audit/v0.23.0/cargo-audit-x86_64-pc-windows-msvc-v0.23.0.zip' -OutFile $auditZip
if ((Get-FileHash $auditZip -Algorithm SHA256).Hash.ToLower() -ne 'aafeb61206730029601a72e669a12231f8674427e6248d02f6cb382cb36d56b4') { throw 'Digest do RustSec não corresponde' }
Expand-Archive $auditZip -DestinationPath .buildenv/rust-audit -Force
$auditor = @(Get-ChildItem .buildenv/rust-audit -Recurse -Filter cargo-audit.exe -File)
if ($auditor.Count -ne 1) { throw 'Auditor Rust ausente ou ambíguo' }
& $auditor[0].FullName audit --file rust_index/Cargo.lock --json | Set-Content -Encoding utf8 auditoria-rust.json
if ($LASTEXITCODE -ne 0) { Get-Content auditoria-rust.json; throw 'Auditoria Rust não aprovada' }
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

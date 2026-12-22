# Somente testes. O token é necessário para o GitHub CLI, não para o aplicativo.
$ErrorActionPreference = 'Stop'
$folder = 'old-134-source'
New-Item -ItemType Directory -Force $folder | Out-Null
foreach ($name in @('incremental.py','atualizador.py','versao.py')) {
  $encoded = gh api "repos/$env:GITHUB_REPOSITORY/contents/${name}?ref=v1.3.4" --jq .content
  if ($LASTEXITCODE -ne 0) { throw "Fonte da 1.3.4 indisponível: $name" }
  [IO.File]::WriteAllBytes((Join-Path (Resolve-Path $folder) $name), [Convert]::FromBase64String(($encoded -join '')))
}
$env:WINOPTIMUS_134_SOURCE = (Resolve-Path $folder).Path
$python = '.\.buildenv\Scripts\python.exe'
& $python testar_compatibilidade_134.py
if ($LASTEXITCODE -ne 0) { throw 'Protocolo original da 1.3.4 incompatível' }
if ($env:WINOPTIMUS_134_PROTOCOL_ONLY -ne '1') {
  gh release download v1.3.4 --dir old-134 --pattern 'WinOptimus-Setup.exe*' --clobber
  if ($LASTEXITCODE -ne 0) { throw 'Instalador original 1.3.4 indisponível' }
  $expected = (Get-Content old-134/WinOptimus-Setup.exe.sha256).Split(' ')[0]
  if ((Get-FileHash old-134/WinOptimus-Setup.exe -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected) { throw 'Instalador 1.3.4 inválido' }
  $env:WINOPTIMUS_OLD_SETUP = 'old-134/WinOptimus-Setup.exe'
  $env:WINOPTIMUS_TEST_FROM_134 = '1'
  & $python testar_migracao.py
  if ($LASTEXITCODE -ne 0) { throw 'Migração real da 1.3.4 não validada' }
}

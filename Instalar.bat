@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
echo [1/5] Preparando Python...
set "PY=py -3"
py -3 -V >nul 2>&1 || set "PY=python"
if defined WINOPTIMUS_CI set "PY=python"
%PY% -c "import sys;assert sys.version_info>=(3,10) and sys.maxsize>2**32" || goto erro
if not defined ISCC (echo Inno Setup nao encontrado. Use Gerar-instalador.vbs. & goto erro)
if not exist "%ISCC%" (echo Compilador Inno Setup nao encontrado. & goto erro)
for %%F in (LICENSE central.ico central.py WinOptimus.iss Launcher.cs requirements.txt) do (
  if not exist "%%F" (echo Arquivo obrigatorio ausente: %%F & goto erro)
)
if exist dist\WinOptimus\Dados (echo Preserve seus dados. Mova a pasta dist\WinOptimus antes de compilar. & goto erro)
if not exist .buildenv\Scripts\python.exe (
  %PY% -m venv .buildenv || goto erro
)
set "P=.buildenv\Scripts\python.exe"
echo [2/5] Preparando dependencias...
if not defined WINOPTIMUS_DEPS_READY (
  if defined WINOPTIMUS_CI (
    "%P%" -m pip install --upgrade pip || goto erro
  )
  "%P%" -m pip install -r requirements.txt || goto erro
)
"%P%" -m pip check || goto erro
"%P%" preparar_tsk.py || goto erro
if not exist ".buildenv\flash_engine\winoptimus_flash.exe" (
  powershell.exe -NoProfile -File flash_engine\preparar.ps1 || goto erro
)
echo [3/5] Gerando WinOptimus...
"%P%" -c "from versao import VERSION; print(VERSION)" > .buildenv\winoptimus-version.txt || goto erro
set /p APPVER=<.buildenv\winoptimus-version.txt
if not defined APPVER goto erro
set "RUST_HIDDEN="
"%P%" -c "import winoptimus_index as n; assert n.API_VERSION == 1 and hasattr(n,'MftScanner')" >nul 2>&1 && set "RUST_HIDDEN=--hidden-import winoptimus_index"
if defined WINOPTIMUS_CI if not defined RUST_HIDDEN goto erro
"%P%" -m PyInstaller %RUST_HIDDEN% --noconfirm --clean --onedir --windowed --name WinOptimus --uac-admin --icon central.ico --add-data "central.ico;." --add-data "icones;icones" --add-data ".buildenv\tsk;tsk" --add-data ".buildenv\flash_engine;flash_engine" central.py || goto erro
echo [4/5] Incluindo ferramentas...
if not exist dist\WinOptimus\Ferramentas mkdir dist\WinOptimus\Ferramentas
copy /Y "Ferramentas\Leia.txt" "dist\WinOptimus\Ferramentas\Leia.txt" >nul || goto erro
copy /Y "Ferramentas\Licencas\LICENCAS_TERCEIROS.txt" "dist\WinOptimus\Ferramentas\LICENCAS_TERCEIROS.txt" >nul || goto erro
"%P%" licencas_build.py "dist\WinOptimus\Licencas" || goto erro
if exist .buildenv\rust-licenses\COMPONENTES.txt (
  xcopy /E /I /Y ".buildenv\rust-licenses" "dist\WinOptimus\Licencas\Rust" >nul || goto erro
)
echo [5/5] Preparando atualizacao incremental e instalador...
if exist release\incremental rmdir /s /q release\incremental
"%P%" organizar_build.py || goto erro
"%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:x64 /optimize+ /reference:System.Windows.Forms.dll /win32icon:central.ico /out:dist\WinOptimus\WinOptimus.exe Launcher.cs || goto erro
"%ISCC%" "/DAppVersion=%APPVER%" WinOptimus.iss || goto erro
"%P%" -c "import hashlib,pathlib; p=pathlib.Path('release/WinOptimus-Setup.exe'); h=hashlib.file_digest(p.open('rb'),'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(p.read_bytes()).hexdigest(); pathlib.Path(str(p)+'.sha256').write_text(h+'  '+p.name+'\n', encoding='ascii')" || goto erro
echo [OK] Instalador e SHA-256 gerados em release.
popd
exit /b 0
:erro
echo [ERRO] Confira o log de geracao.
popd
exit /b 1

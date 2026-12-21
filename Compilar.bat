@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "PY=py -3"
py -3 -V >nul 2>&1 || set "PY=python"
%PY% -c "import sys;assert sys.version_info>=(3,10) and sys.maxsize>2**32" || goto erro
%PY% -m venv .buildenv || goto erro
set "P=.buildenv\Scripts\python.exe"
"%P%" -m pip install -r requirements.txt || goto erro
"%P%" testar.py || goto erro
if exist dist\WinOptimus\Dados (echo Preserve seus dados. Mova a pasta dist\WinOptimus antes de recompilar. & goto erro)
"%P%" -m PyInstaller --noconfirm --clean --onedir --windowed --name WinOptimus --uac-admin --icon central.ico --add-data "central.ico;." --add-data "icones;icones" central.py || goto erro
if not exist dist\WinOptimus\Ferramentas mkdir dist\WinOptimus\Ferramentas
copy /y Ferramentas\*.txt dist\WinOptimus\Ferramentas\ >nul || goto erro
if exist Ferramentas\*.exe copy /y Ferramentas\*.exe dist\WinOptimus\Ferramentas\ >nul
echo Pronto! Copie a pasta dist\WinOptimus inteira. Execute WinOptimus.exe.
pause
popd
exit /b 0
:erro
echo Falha. Confira o erro acima. Use Python 3.12 x64 e internet para compilar.
pause
popd
exit /b 1

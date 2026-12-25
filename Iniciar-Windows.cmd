@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
where py >nul 2>nul
if errorlevel 1 (
    python -B -m quantirect painel
) else (
    py -3 -B -m quantirect painel
)
if errorlevel 1 (
    echo Verifique se o Python 3.11 ou mais recente esta disponivel. Consulte README.md.
    pause
)

@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_trinetra.ps1" -OpenBrowser
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_trinetra.ps1" %*
)
exit /b %ERRORLEVEL%

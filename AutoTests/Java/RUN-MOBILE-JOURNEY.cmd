@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0run.ps1" -Visible -MobileCandidate
set "RC=%ERRORLEVEL%"
pause
exit /b %RC%

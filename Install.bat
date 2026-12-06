@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1"
set "VE_INSTALL_RESULT=%ERRORLEVEL%"
pause
exit /b %VE_INSTALL_RESULT%

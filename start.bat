@echo off
cd /d "%~dp0"
set PORT=%1
if "%PORT%"=="" set PORT=7860
echo Starting Mukhrij Studio on http://127.0.0.1:%PORT% ...
start http://127.0.0.1:%PORT%
python server.py %PORT%
pause

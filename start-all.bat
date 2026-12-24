@echo off
setlocal
echo Launching ApplyPilot Backend and Frontend in separate windows...
start "ApplyPilot Backend (Port 8000)" cmd /k call "%~dp0start-backend.bat"
start "ApplyPilot Frontend (Port 3000)" cmd /k call "%~dp0start-frontend.bat"
endlocal

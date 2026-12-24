@echo off
setlocal
pushd "%~dp0frontend"

where npm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] npm is not installed or not on PATH. Install Node.js 20+ first.
    popd
    pause
    exit /b 1
)

if not exist "node_modules" (
    echo [ApplyPilot Frontend] node_modules missing, running npm install...
    call npm install
    if errorlevel 1 (
        echo [ERROR] npm install failed.
        popd
        pause
        exit /b 1
    )
)

echo [ApplyPilot Frontend] Starting Next.js dev server on http://localhost:3000 ...
call npm run dev
if errorlevel 1 (
    echo [ERROR] Next.js dev server exited with an error.
    popd
    pause
    exit /b 1
)

popd
endlocal

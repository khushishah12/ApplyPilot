@echo off
setlocal
pushd "%~dp0backend"

if not exist "..\.env" (
    echo [ERROR] Missing .env file at "%~dp0.env".
    echo Copy .env.example to .env and configure DATABASE_URL, DATABASE_URL_DIRECT, and JWT_SECRET_KEY.
    popd
    pause
    exit /b 1
)

if not exist ".venv\Scripts\uvicorn.exe" (
    echo [ERROR] Backend virtual environment not found at "%~dp0backend\.venv".
    echo Run: python -m venv .venv ^&^& .\.venv\Scripts\pip.exe install -r requirements.txt
    popd
    pause
    exit /b 1
)

echo [ApplyPilot Backend] Applying pending Alembic migrations...
".venv\Scripts\alembic.exe" upgrade head
if errorlevel 1 (
    echo [ERROR] Alembic migration failed. Check your Neon DATABASE_URL_DIRECT in .env.
    popd
    pause
    exit /b 1
)

echo [ApplyPilot Backend] Starting FastAPI on http://127.0.0.1:8000 ...
".venv\Scripts\uvicorn.exe" app.main:app --reload --port 8000
if errorlevel 1 (
    echo [ERROR] Uvicorn exited with an error.
    popd
    pause
    exit /b 1
)

popd
endlocal

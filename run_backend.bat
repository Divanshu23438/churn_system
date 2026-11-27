@echo off
cd /d "%~dp0backend"
echo Checking and freeing port 8000 if occupied...
powershell -NoProfile -Command "Get-Process -Id (Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue).OwningProcess -ErrorAction SilentlyContinue | Stop-Process -Force" >nul 2>&1
timeout /t 1 /nobreak >nul
echo Starting TeleGuard FastAPI Backend on http://127.0.0.1:8000 ...
"%~dp0.venv\Scripts\uvicorn.exe" app.main:app --host 127.0.0.1 --port 8000 --reload

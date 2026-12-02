@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

if exist "%~dp0.venv\Scripts\python.exe" (
  set "PY=%~dp0.venv\Scripts\python.exe"
) else (
  set "PY=python"
)

if not exist "frontend\dist\index.html" (
  echo Vue build not found. Run npm ci and npm run build inside frontend.
  pause
  exit /b 1
)
"%PY%" -c "import fastapi, uvicorn, pandas, scipy, sqlalchemy, ortools" >nul 2>&1
if errorlevel 1 (
  echo Backend dependencies are missing. Run: "%PY%" -m pip install -r requirements.txt
  pause
  exit /b 1
)

REM 8000 被占用（包括 Windows 偶发的僵尸 socket）时自动顺延到 8001、8002……
set "PORT=8000"
:findport
netstat -ano | findstr /R /C:":!PORT!" | findstr /I "LISTENING" >nul
if not errorlevel 1 (
  set /a PORT+=1
  if !PORT! GTR 8010 goto noport
  goto findport
)

echo Starting Vue + FastAPI: http://127.0.0.1:!PORT!
echo Press Ctrl+C in this window to stop.
"%PY%" -m uvicorn src.api:app --host 127.0.0.1 --port !PORT!
pause
exit /b 0

:noport
echo No free port between 8000 and 8010.
pause
exit /b 1

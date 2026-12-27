@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
echo ============================================================
echo FoodGuard AI - Setup and Environment Verification
echo ============================================================

set PY_CMD=
for %%P in ("py -3.11" "py -3.10" "py -3.12" "python") do (
  if not defined PY_CMD (
    %%~P --version >nul 2>nul
    if not errorlevel 1 set PY_CMD=%%~P
  )
)

if not defined PY_CMD (
  echo [ERROR] Python 3.10+ was not found. Install Python 64-bit from https://www.python.org/downloads/
  pause
  exit /b 1
)
echo [OK] Using Python command: %PY_CMD%

where node >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js 18+ was not found. Install from https://nodejs.org/
  pause
  exit /b 1
)
echo [OK] Node.js detected.

if not exist .venv\Scripts\python.exe (
  echo Creating virtual environment in .venv...
  %PY_CMD% -m venv .venv
  if errorlevel 1 goto fail
)

echo Installing Python backend and AI dependencies...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail

echo Installing and building React frontend...
pushd frontend
call npm install
if errorlevel 1 (
  popd
  goto fail
)
call npm run build
if errorlevel 1 (
  popd
  goto fail
)
popd

if not exist .env (
  copy .env.example .env >nul
  echo [INFO] Created .env from .env.example. Update secrets before production use.
)

echo Running safe database migration...
.venv\Scripts\python.exe -c "from backend.models.database import run_migrations; run_migrations()"
if errorlevel 1 goto fail

set "OLLAMA_EXE=ollama"
where ollama >nul 2>nul
if errorlevel 1 (
  if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" (
    set "OLLAMA_EXE=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
  ) else (
    set "OLLAMA_EXE="
  )
)

if not defined OLLAMA_EXE (
  echo [WARN] Ollama CLI not found on PATH.
  echo        Download Ollama from https://ollama.com/download and run: ollama pull qwen2.5:1.5b
  echo        FoodGuard core complaint workflows still operate without Ollama.
) else (
  echo Checking Ollama service and Qwen2.5 1.5B model...
  curl -fsS http://127.0.0.1:11434/api/tags >nul 2>nul
  if errorlevel 1 (
    start "" /min "%OLLAMA_EXE%" serve
    timeout /t 5 /nobreak >nul
  )
  "%OLLAMA_EXE%" list | findstr /i "qwen2.5:1.5b" >nul
  if errorlevel 1 (
    echo Pulling qwen2.5:1.5b...
    "%OLLAMA_EXE%" pull qwen2.5:1.5b
  )
)

echo Running health verification...
.venv\Scripts\python.exe check_setup.py
if errorlevel 1 goto fail

echo.
echo ============================================================
echo SETUP COMPLETE. Run start.bat to launch FoodGuard AI.
echo ============================================================
pause
exit /b 0

:fail
echo.
echo [ERROR] Setup failed. Review the error messages above.
pause
exit /b 1

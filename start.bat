@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

if not exist .venv\Scripts\python.exe (
  echo [ERROR] Virtual environment missing. Run setup.bat first.
  pause
  exit /b 1
)

if exist foodguard.pid (
  set /p EXISTING_PID=<foodguard.pid
  if defined EXISTING_PID (
    tasklist /FI "PID eq !EXISTING_PID!" 2>nul | find "!EXISTING_PID!" >nul
    if not errorlevel 1 (
      echo [INFO] FoodGuard AI is already running ^(PID !EXISTING_PID!^).
      echo Open http://127.0.0.1:5000 in your browser.
      pause
      exit /b 0
    )
  )
  del /q foodguard.pid >nul 2>nul
)

set "OLLAMA_EXE=ollama"
where ollama >nul 2>nul
if errorlevel 1 (
  if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" (
    set "OLLAMA_EXE=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
  ) else (
    set "OLLAMA_EXE="
  )
)

if defined OLLAMA_EXE (
  curl -fsS http://127.0.0.1:11434/api/tags >nul 2>nul
  if errorlevel 1 (
    echo Starting Ollama service in background...
    start "" /min "%OLLAMA_EXE%" serve
    timeout /t 5 /nobreak >nul
  )
) else (
  echo [WARN] Ollama not detected. Core complaint workflows will start; AI chat/translation will use fallback.
)

if not exist frontend\dist\index.html (
  echo Building frontend bundle...
  pushd frontend
  call npm run build
  popd
)

echo Starting FoodGuard AI server and background worker on http://127.0.0.1:5000 ...
powershell -NoProfile -Command "$p = Start-Process -FilePath '%CD%\.venv\Scripts\python.exe' -ArgumentList '-m','backend.app' -WorkingDirectory '%CD%' -PassThru -WindowStyle Minimized; Set-Content -Path '%CD%\foodguard.pid' -Value $p.Id; Write-Host ('FoodGuard started with PID ' + $p.Id)"

ping -n 4 127.0.0.1 >nul
start "" "http://127.0.0.1:5000"
echo FoodGuard AI is running. Run stop.bat to shut down FoodGuard processes cleanly.
exit /b 0

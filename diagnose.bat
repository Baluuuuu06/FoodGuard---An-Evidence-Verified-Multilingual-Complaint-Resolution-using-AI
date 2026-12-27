@echo off
setlocal
cd /d "%~dp0"

echo ===== FOODGUARD ENVIRONMENT DIAGNOSTICS =====
if exist .venv\Scripts\python.exe (
  .venv\Scripts\python.exe --version
  .venv\Scripts\python.exe check_setup.py
) else (
  echo [WARN] .venv not found. Run setup.bat first.
)
echo.
echo ===== NODE.JS =====
node --version 2>nul
echo.
echo ===== OLLAMA =====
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
  echo Ollama not installed or not on PATH.
) else (
  "%OLLAMA_EXE%" --version
  "%OLLAMA_EXE%" list
  curl -s http://127.0.0.1:11434/api/tags
)
echo.
pause

@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

if exist foodguard.pid (
  set /p FG_PID=<foodguard.pid
  if defined FG_PID (
    echo Stopping FoodGuard process PID !FG_PID!...
    taskkill /PID !FG_PID! /T /F >nul 2>nul
  )
  del /q foodguard.pid >nul 2>nul
  echo FoodGuard server stopped.
) else (
  echo No foodguard.pid file found. Checking for FoodGuard-owned Python backend processes...
  powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*backend.app*' -and $_.CommandLine -like '*FoodGuard*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; Write-Host ('Stopped FoodGuard PID ' + $_.ProcessId) }"
)
pause
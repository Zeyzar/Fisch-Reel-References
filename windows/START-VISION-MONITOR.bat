@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run SETUP-DEPENDENCIES.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" vision_monitor.py
if errorlevel 1 pause

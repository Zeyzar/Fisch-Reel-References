@echo off
cd /d "%~dp0"
python diagnostic_capture.py
if errorlevel 1 (
  echo.
  echo Diagnostic capture failed. Check Python and requirements.
  pause
)

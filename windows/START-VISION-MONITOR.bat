@echo off
cd /d "%~dp0"
py vision_monitor.py
if errorlevel 1 (
  echo.
  echo Vision Monitor failed. Check dependencies and vision-monitor.log.
  pause
)

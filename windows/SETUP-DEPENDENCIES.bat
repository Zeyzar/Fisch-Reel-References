@echo off
cd /d "%~dp0"
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
echo.
echo Dependencies installed. Run START-FISCH-AUTO.bat
pause

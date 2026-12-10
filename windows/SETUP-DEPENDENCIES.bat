@echo off
setlocal
cd /d "%~dp0"

echo [1/3] Updating pip...
py -m pip install --upgrade pip
if errorlevel 1 goto :failed

echo.
echo [2/3] Installing Fisch macro dependencies...
py -m pip install -r requirements.txt
if errorlevel 1 goto :failed

echo.
echo [3/3] Verifying the same Python used by START-FISCH-AUTO...
py -c "import cv2, mss, numpy, pynput; print('All macro dependencies OK')"
if errorlevel 1 goto :failed

echo.
echo SETUP BERHASIL. Jalankan START-FISCH-AUTO.bat
pause
exit /b 0

:failed
echo.
echo SETUP GAGAL. Catat pesan error di atas; jangan lanjut menjalankan macro.
pause
exit /b 1

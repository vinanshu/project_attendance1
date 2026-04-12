@echo off
echo ============================================
echo   RFID Attendance System - Setup and Build
echo ============================================
echo.
echo 1. Installing dependencies...
python -m pip install -r requirements.txt
echo.
echo 2. Building the Desktop Application (.exe)...
python build_app.py
echo.
echo ============================================
echo   DONE! Your app is in the 'dist' folder.
echo ============================================
pause

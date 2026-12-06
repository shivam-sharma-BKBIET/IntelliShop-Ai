@echo off
title IntelliShop Backend
color 0A
echo.
echo  ========================================
echo   IntelliShop AI - Backend Starting...
echo  ========================================
echo.
cd /d "%~dp0backend"
echo  [OK] Folder: %CD%
echo.
echo  Starting on http://localhost:8000
echo  Press CTRL+C to stop
echo.
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
pause

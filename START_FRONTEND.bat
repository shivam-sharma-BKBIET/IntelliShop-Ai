@echo off
title IntelliShop Frontend
color 0B
echo.
echo  ========================================
echo   IntelliShop AI - Frontend Starting...
echo  ========================================
echo.
cd /d "%~dp0frontend"
echo  [OK] Folder: %CD%
echo.
echo  Starting on http://localhost:3000
echo  Press CTRL+C to stop
echo.
call npm run start
pause

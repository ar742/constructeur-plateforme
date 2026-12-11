@echo off
chcp 65001 >nul
title Constructeur de plateforme
cd /d "%~dp0"
set "PY="
where py >nul 2>nul && py -3 -c "import sys; sys.exit(sys.version_info<(3,9))" >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && python -c "import sys; sys.exit(sys.version_info<(3,9))" >nul 2>nul && set "PY=python"
if not defined PY goto sanspython
%PY% -X utf8 moteur\plateforme.py formulaire
if errorlevel 1 pause
exit /b

:sanspython
echo.
echo   Il manque Python (gratuit) sur cet ordinateur.
echo.
echo   1. Ouvrir  https://www.python.org/downloads/
echo   2. Installer, en cochant la case "Add python.exe to PATH".
echo   3. Relancer DEMARRER.
echo.
pause

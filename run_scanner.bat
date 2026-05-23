@echo off
setlocal

set "PROJECT_DIR=%~dp0"
set "PYTHON_EXE=%PROJECT_DIR%.venv\Scripts\python.exe"

if not exist "%PYTHON_EXE%" (
    echo Virtual environment not found.
    echo Creating .venv and installing requirements...
    py -m venv "%PROJECT_DIR%.venv"
    if errorlevel 1 goto :error
    "%PYTHON_EXE%" -m pip install -r "%PROJECT_DIR%requirements.txt"
    if errorlevel 1 goto :error
)

if "%~1"=="" (
    "%PYTHON_EXE%" "%PROJECT_DIR%main.py" --help
    echo.
    echo Example:
    echo   run_scanner.bat --keywords "vpn,launcher" --limit 25 --skip-website-checks
    echo.
    pause
    exit /b 0
)

"%PYTHON_EXE%" "%PROJECT_DIR%main.py" %*
if errorlevel 1 goto :error
exit /b 0

:error
echo.
echo Scanner failed. Check logs\scraper.log for details.
pause
exit /b 1

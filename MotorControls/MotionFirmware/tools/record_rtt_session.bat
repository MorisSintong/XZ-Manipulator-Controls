@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul 2>&1
cd /d "%~dp0"

set "PYTHON_CMD="
where python >nul 2>&1
if not errorlevel 1 set "PYTHON_CMD=python"
if not defined PYTHON_CMD (
    where py >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=py -3"
)
if not defined PYTHON_CMD (
    echo [ERROR] Python 3 not found on PATH.
    pause
    exit /b 1
)

%PYTHON_CMD% "record_rtt_session.py" %*
set "RC=!ERRORLEVEL!"
echo.
pause
endlocal & exit /b !RC!

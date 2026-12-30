@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul 2>&1
cd /d "%~dp0\.."
echo.
echo ================================================================
echo  TEST KOMUNIKASI SERIAL UART KE STM32 / ESP32 (HUSEIN TA)
echo ================================================================
echo.
set PYTHONIOENCODING=utf-8

:: Auto-detect Python: prefer project .venv, then active venv/conda/system
set "PYTHON_CMD="
if exist ".venv\Scripts\python.exe" set "PYTHON_CMD=.venv\Scripts\python.exe"
if not defined PYTHON_CMD (
    where python >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=python"
)
if not defined PYTHON_CMD (
    echo [ERROR] Python tidak ditemukan. Pastikan Python 3.10+ terinstall dan ada di PATH.
    pause
    exit /b 1
)

set "UART_PORT=AUTO"
set /p UART_PORT="  Port COM STM32/ESP32 (mis. COM11, default AUTO): "
if not defined UART_PORT set "UART_PORT=AUTO"
set "UART_PORT=!UART_PORT:"=!"

if /i not "!UART_PORT!"=="AUTO" (
    echo(!UART_PORT!| findstr /r /i "^COM[0-9][0-9]*$" >nul
    if errorlevel 1 (
        echo [ERROR] Port COM tidak valid: "!UART_PORT!". Gunakan AUTO atau COM^<n^>.
        pause
        endlocal & exit /b 1
    )
)

"%PYTHON_CMD%" "04_Source_Code\test_uart_esp32.py" --port "!UART_PORT!" --angle 180.0 %*
set "RC=!ERRORLEVEL!"
echo.
if !RC! equ 0 (
    echo ================================================================
    echo   SELESAI.
    echo ================================================================
) else (
    echo [ERROR] Pengujian UART berakhir dengan kode galat !RC!.
)
pause
endlocal & exit /b %RC%

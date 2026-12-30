@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul 2>&1
title Pengujian Video QC Kapasitor + STM32 UART - Husein Alhamid TA

echo ============================================================
echo   PENGUJIAN VIDEO QC KAPASITOR + STM32 UART
echo   Tugas Akhir: Husein Alhamid (4212301035)
echo ============================================================
echo.

:: Minta input path video dari pengguna
set "VIDEO_PATH="
set /p VIDEO_PATH="  Masukkan path file video (contoh: D:\video\test.mp4): "
if defined VIDEO_PATH set "VIDEO_PATH=!VIDEO_PATH:"=!"

if "!VIDEO_PATH!"=="" (
    echo [ERROR] Path video tidak boleh kosong!
    pause
    exit /b 1
)

echo.
echo   Pilih mode pengujian:
echo   [1] Dengan STM32 UART (AUTO detect port)
echo   [2] Dengan STM32 UART (Pilih port manual)
echo   [3] Tanpa UART / Offline (--no-uart)
echo.
set "MODE=3"
set /p MODE="  Pilihan (1/2/3, default 3): "
if "!MODE!"=="" set "MODE=3"

cd /d "%~dp0\.."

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

set "HOMO_ARG="
if exist "homography.json" set "HOMO_ARG=--homography homography.json"

set "RC=0"
if "!MODE!"=="1" (
    echo.
    echo   [INFO] Menjalankan dengan UART AUTO...
    "!PYTHON_CMD!" "04_Source_Code\6_test_video.py" --video "!VIDEO_PATH!" !HOMO_ARG! --uart-port AUTO --save-video %*
    set "RC=!ERRORLEVEL!"
) else if "!MODE!"=="2" (
    set "COM_PORT=AUTO"
    set /p COM_PORT="  Masukkan port COM STM32 [default AUTO, contoh: COM11]: "
    if not defined COM_PORT set "COM_PORT=AUTO"
    set "COM_PORT=!COM_PORT:"=!"
    if /i not "!COM_PORT!"=="AUTO" (
        echo(!COM_PORT!| findstr /r /i "^COM[0-9][0-9]*$" >nul
        if errorlevel 1 (
            echo [ERROR] Port COM tidak valid: "!COM_PORT!". Gunakan AUTO atau COM^<n^>.
            pause
            endlocal & exit /b 1
        )
    )
    echo.
    echo   [INFO] Menjalankan dengan UART port !COM_PORT!...
    "!PYTHON_CMD!" "04_Source_Code\6_test_video.py" --video "!VIDEO_PATH!" !HOMO_ARG! --uart-port "!COM_PORT!" --save-video %*
    set "RC=!ERRORLEVEL!"
) else (
    echo.
    echo   [INFO] Menjalankan mode OFFLINE ^(tanpa UART^)...
    "!PYTHON_CMD!" "04_Source_Code\6_test_video.py" --video "!VIDEO_PATH!" !HOMO_ARG! --no-uart --save-video %*
    set "RC=!ERRORLEVEL!"
)

echo.
if !RC! equ 0 (
    echo ============================================================
    echo   SELESAI. Hasil tersimpan di 05_Hasil_Pengujian\video_test_results\
    echo ============================================================
) else (
    echo [ERROR] Pengujian video berakhir dengan kode galat !RC!.
)
pause
endlocal & exit /b %RC%

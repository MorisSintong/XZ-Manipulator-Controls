@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul 2>&1
set "PYTHONIOENCODING=utf-8"
title Kumpul Dataset Gambar Kapasitor

echo ============================================================
echo   KUMPUL DATASET GAMBAR KAPASITOR
echo ============================================================
echo.

echo   Pilih backend kamera:
echo   [1] Auto (Hikrobot MVS SDK jika terpasang, fallback OpenCV)
echo   [2] Kamera OpenCV (Webcam / USB UVC / RTSP / Video)
echo   [3] Kamera SDK Hikrobot (MV-CE050-30UC / MVS)
set "CAM_CHOICE=1"
set /p CAM_CHOICE="  Pilihan [default 1]: "
if "!CAM_CHOICE!"=="" set "CAM_CHOICE=1"
set "CAM_BACKEND=auto"
if "!CAM_CHOICE!"=="2" set "CAM_BACKEND=opencv"
if "!CAM_CHOICE!"=="3" set "CAM_BACKEND=sdk"

echo.
set "CAM_SOURCE=0"
set /p CAM_SOURCE="  Sumber kamera/video [default 0]: "
if defined CAM_SOURCE set "CAM_SOURCE=!CAM_SOURCE:"=!"
if "!CAM_SOURCE!"=="" set "CAM_SOURCE=0"

echo.
echo   Pilih mode pengambilan:
echo   [1] Manual/Interaktif
echo   [2] Auto-Capture tiap 1 detik
set "MODE=1"
set /p MODE="  Pilihan [default 1]: "
if "!MODE!"=="" set "MODE=1"

cd /d "%~dp0\.."

:: Deteksi Python: utamakan .venv proyek, lalu Python di PATH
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

set "CAM_CFG_ARG="
if exist "camera_config.json" if /i not "!CAM_BACKEND!"=="opencv" set "CAM_CFG_ARG=--camera-config camera_config.json"

set "RC=0"
if "!MODE!"=="2" (
    echo.
    echo   [INFO] Mode AUTO-CAPTURE tiap 1 detik, backend: !CAM_BACKEND!, sumber: !CAM_SOURCE!
    "!PYTHON_CMD!" "04_Source_Code\tools\capture_dataset.py" --camera-backend !CAM_BACKEND! --source "!CAM_SOURCE!" !CAM_CFG_ARG! --auto --interval 1.0 %*
    set "RC=!ERRORLEVEL!"
) else (
    echo.
    echo   [INFO] Mode MANUAL/INTERAKTIF, backend: !CAM_BACKEND!, sumber: !CAM_SOURCE!
    "!PYTHON_CMD!" "04_Source_Code\tools\capture_dataset.py" --camera-backend !CAM_BACKEND! --source "!CAM_SOURCE!" !CAM_CFG_ARG! %*
    set "RC=!ERRORLEVEL!"
)

echo.
if !RC! equ 0 (
    echo ============================================================
    echo   SELESAI.
    echo ============================================================
) else (
    echo [ERROR] Pengambilan dataset berakhir dengan kode galat !RC!.
)
pause
endlocal & exit /b %RC%

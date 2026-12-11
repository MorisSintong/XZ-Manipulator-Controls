@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul 2>&1
set "PYTHONIOENCODING=utf-8"
title Kumpul Dataset Gambar Kapasitor

echo ============================================================
echo   KUMPUL DATASET GAMBAR KAPASITOR
echo ============================================================
echo.

set "CAM_SOURCE=0"
set /p CAM_SOURCE="  Sumber kamera/video [default 0]: "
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

if "!MODE!"=="2" (
    echo.
    echo   [INFO] Mode AUTO-CAPTURE tiap 1 detik, sumber: !CAM_SOURCE!
    !PYTHON_CMD! "04_Source_Code\tools\capture_dataset.py" --source "!CAM_SOURCE!" --auto --interval 1.0
) else (
    echo.
    echo   [INFO] Mode MANUAL/INTERAKTIF, sumber: !CAM_SOURCE!
    !PYTHON_CMD! "04_Source_Code\tools\capture_dataset.py" --source "!CAM_SOURCE!"
)

echo.
echo ============================================================
echo   SELESAI.
echo ============================================================
pause
endlocal

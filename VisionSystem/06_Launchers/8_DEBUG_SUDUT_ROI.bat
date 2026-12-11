@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul 2>&1
set "PYTHONIOENCODING=utf-8"
title Debug Sudut ROI Kapasitor

echo ============================================================
echo   DEBUG SUDUT ROI KAPASITOR
echo ============================================================
echo.

set "INPUT_PATH="
set /p INPUT_PATH="  Masukkan path gambar atau folder gambar: "
if defined INPUT_PATH set "INPUT_PATH=!INPUT_PATH:"=!"

if "!INPUT_PATH!"=="" (
    echo [ERROR] Path gambar/folder tidak boleh kosong!
    pause
    exit /b 1
)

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

echo.
echo   [INFO] Menjalankan debug sudut ROI untuk: !INPUT_PATH!
!PYTHON_CMD! "04_Source_Code\tools\debug_angle_roi.py" --input "!INPUT_PATH!"

echo.
echo ============================================================
echo   SELESAI.
echo ============================================================
pause
endlocal

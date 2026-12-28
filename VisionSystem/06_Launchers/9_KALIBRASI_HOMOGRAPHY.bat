@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul 2>&1
set "PYTHONIOENCODING=utf-8"
title Kalibrasi Homography Interaktif

echo ============================================================
echo   KALIBRASI HOMOGRAPHY INTERAKTIF
echo ============================================================
echo.
echo   Pilih sumber gambar:
echo   [1] Kamera Live
echo   [2] File Gambar
set "MODE=1"
set /p MODE="  Pilihan [default 1]: "
if "!MODE!"=="" set "MODE=1"

set "SRC_VALUE=0"
set "CAM_BACKEND=auto"
if "!MODE!"=="2" (
    set "SRC_VALUE="
    set /p SRC_VALUE="  Masukkan path file gambar: "
    if defined SRC_VALUE set "SRC_VALUE=!SRC_VALUE:"=!"
    if "!SRC_VALUE!"=="" (
        echo [ERROR] Path gambar tidak boleh kosong!
        pause
        exit /b 1
    )
) else (
    echo.
    echo   Pilih backend kamera:
    echo   [1] Auto ^(Hikrobot MVS SDK jika terpasang, fallback OpenCV^)
    echo   [2] Kamera OpenCV ^(Webcam / USB UVC / RTSP^)
    echo   [3] Kamera SDK Hikrobot ^(MV-CE050-30UC / MVS^)
    set "CAM_CHOICE=1"
    set /p CAM_CHOICE="  Pilihan [default 1]: "
    if "!CAM_CHOICE!"=="" set "CAM_CHOICE=1"
    if "!CAM_CHOICE!"=="2" set "CAM_BACKEND=opencv"
    if "!CAM_CHOICE!"=="3" set "CAM_BACKEND=sdk"
    set /p SRC_VALUE="  Indeks kamera [default 0]: "
    if "!SRC_VALUE!"=="" set "SRC_VALUE=0"
)

set "OUT_PATH=homography.json"
set /p OUT_PATH="  Path output JSON [default homography.json]: "
if "!OUT_PATH!"=="" set "OUT_PATH=homography.json"
set "OUT_PATH=!OUT_PATH:"=!"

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

echo.
echo   [INFO] Kontrol: klik=tambah titik, Z=undo, ENTER/C=hitung, S=simpan, Q/ESC=keluar
set "RC=0"
if "!MODE!"=="2" (
    "!PYTHON_CMD!" "04_Source_Code\tools\interactive_homography.py" --image "!SRC_VALUE!" --output "!OUT_PATH!" %*
    set "RC=!ERRORLEVEL!"
) else (
    "!PYTHON_CMD!" "04_Source_Code\tools\interactive_homography.py" --camera-backend !CAM_BACKEND! --source "!SRC_VALUE!" !CAM_CFG_ARG! --output "!OUT_PATH!" %*
    set "RC=!ERRORLEVEL!"
)

echo.
if !RC! equ 0 (
    echo ============================================================
    echo   SELESAI. Hasil: !OUT_PATH!
    echo ============================================================
) else (
    echo [ERROR] Kalibrasi homography berakhir dengan kode galat !RC!.
)
pause
endlocal & exit /b %RC%

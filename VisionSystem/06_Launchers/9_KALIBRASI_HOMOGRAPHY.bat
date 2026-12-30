@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul 2>&1
set "PYTHONIOENCODING=utf-8"
title Kalibrasi Homography 1-Langkah (Grid 160x100 mm)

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

set "GRID_160X100_MM=0,0;80,0;160,0;0,50;80,50;160,50;0,100;80,100;160,100"
set "OUT_PATH=homography.json"
set "CAM_CFG_ARG="
if exist "camera_config.json" set "CAM_CFG_ARG=--camera-config camera_config.json"

echo ============================================================
echo   KALIBRASI HOMOGRAPHY 1-LANGKAH (GRID 160 x 100 mm)
echo ============================================================
echo.
echo   [1] Kalibrasi Cepat 1-Langkah ^(Kamera Live + P1..P9 + Tepi Sabuk^) [DEFAULT]
echo   [2] Mode Lanjutan ^(File Gambar / Ukuran Grid Custom^)
set "MODE=1"
set /p MODE="  Pilihan [langsung ENTER untuk 1]: "
if "!MODE!"=="" set "MODE=1"

set "RC=0"
if "!MODE!"=="1" (
    echo.
    echo   PANDUAN SINGKAT OPERATOR:
    echo     1. Letakkan kertas calibration_grid_a4.pdf ^(160x100 mm^) rata di sabuk ^& fokuskan lensa.
    echo     2. Tekan SPASI untuk membekukan gambar.
    echo     3. Klik P1 s/d P9 sesuai petunjuk di atas layar ^(Z / klik kanan = undo^).
    echo     4. Klik TEPI KIRI lalu TEPI KANAN sabuk hitam.
    echo     5. Periksa garis grid ^& RMS ^(^< 0.5 mm^), lalu tekan S untuk SIMPAN.
    echo.
    "!PYTHON_CMD!" "04_Source_Code\tools\interactive_homography.py" --camera-backend auto --source 0 !CAM_CFG_ARG! --mm "!GRID_160X100_MM!" --pick-belt-edges --output "!OUT_PATH!" %*
    set "RC=!ERRORLEVEL!"
) else (
    echo.
    set "SRC_VALUE="
    set /p SRC_VALUE="  Path file gambar (kosongkan untuk kamera live indeks 0): "
    if defined SRC_VALUE set "SRC_VALUE=!SRC_VALUE:"=!"
    set "GRID_MM=!GRID_160X100_MM!"
    set /p GRID_MM="  Titik grid --mm [ENTER = 160x100 mm]: "
    if "!GRID_MM!"=="" set "GRID_MM=!GRID_160X100_MM!"
    set "GRID_MM=!GRID_MM:"=!"
    set /p OUT_PATH="  Path output JSON [default homography.json]: "
    if "!OUT_PATH!"=="" set "OUT_PATH=homography.json"
    set "OUT_PATH=!OUT_PATH:"=!"
    if "!SRC_VALUE!"=="" (
        "!PYTHON_CMD!" "04_Source_Code\tools\interactive_homography.py" --camera-backend auto --source 0 !CAM_CFG_ARG! --mm "!GRID_MM!" --pick-belt-edges --output "!OUT_PATH!" %*
        set "RC=!ERRORLEVEL!"
    ) else (
        "!PYTHON_CMD!" "04_Source_Code\tools\interactive_homography.py" --image "!SRC_VALUE!" --mm "!GRID_MM!" --pick-belt-edges --output "!OUT_PATH!" %*
        set "RC=!ERRORLEVEL!"
    )
)

echo.
if !RC! equ 0 (
    echo ============================================================
    echo   SELESAI.
    echo ============================================================
) else (
    echo [ERROR] Kalibrasi homography dibatalkan atau gagal ^(kode !RC!^).
)
pause
endlocal & exit /b %RC%

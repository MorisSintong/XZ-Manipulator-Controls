@echo off
setlocal
:: ============================================================================
:: LAUNCHER PENGUJIAN DETEKSI & SUDUT OFFLINE (NON-REALTIME)
:: Tugas Akhir: Quality Control Kapasitor Berdasarkan Polaritas
:: Husein Alhamid (4212301035)
:: ============================================================================

cd /d "%~dp0"

echo.
echo ================================================================
echo  PENGUJIAN BATCH DATASET TEST OFFLINE (NON-REALTIME)
echo  Model   : 03_Models\best.pt
echo  Dataset : 02_Dataset\Kapasitor_Labeling_1500.v1i.yolo26\test\images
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

%PYTHON_CMD% 04_Source_Code\3_test_offline.py

echo.
pause

@echo off
cd /d "%~dp0\.."
echo.
echo ================================================================
echo  DETEKSI REAL-TIME KAMERA + UART ESP32
echo  Tugas Akhir Machine Vision - Husein Alhamid (4212301035)
echo ================================================================
echo.
echo   Pilih sumber kamera:
echo   [1] Auto (Hikrobot MVS SDK jika terpasang, fallback OpenCV)
echo   [2] Kamera OpenCV (Webcam / USB UVC / RTSP / Video)
echo   [3] Kamera SDK Hikrobot (MV-CE050-30UC / MVS)
echo.
set CAM_CHOICE=1
set /p CAM_CHOICE="  Pilihan (1/2/3, default 1): "

set CAM_BACKEND=auto
if "%CAM_CHOICE%"=="2" set CAM_BACKEND=opencv
if "%CAM_CHOICE%"=="3" set CAM_BACKEND=sdk

set PYTHONIOENCODING=utf-8
:: Auto-detect Python: local venv > conda env > system Python
set PYTHON_CMD=python
if exist "%~dp0..\.venv\Scripts\python.exe" set PYTHON_CMD=%~dp0..\.venv\Scripts\python.exe
if defined CONDA_PREFIX if exist "%CONDA_PREFIX%\python.exe" set PYTHON_CMD=%CONDA_PREFIX%\python.exe
"%PYTHON_CMD%" 04_Source_Code\4_detect_realtime.py --camera-backend %CAM_BACKEND% --source 0 --uart-port AUTO
echo.
pause

@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul 2>&1
cd /d "%~dp0\.."
echo.
echo ================================================================
echo  DETEKSI REAL-TIME KAMERA + UART STM32 (MOTION DIAGNOSTICS)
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

set "CAM_CFG_ARG="
if exist "camera_config.json" if /i not "%CAM_BACKEND%"=="opencv" set "CAM_CFG_ARG=--camera-config camera_config.json"

set "HOMO_ARG="
if exist "homography.json" set "HOMO_ARG=--homography homography.json"

echo.
echo   Arah gerak sabuk konveyor pada layar:
echo   [1] down  (atas ke bawah — sesuai arah konveyor, default)
echo   [2] up    (bawah ke atas)
echo   [3] right (kiri ke kanan)
echo   [4] left  (kanan ke kiri)
set FLOW_CHOICE=1
set /p FLOW_CHOICE="  Pilihan arah (1/2/3/4, default 1): "
set FLOW_DIR=down
if "%FLOW_CHOICE%"=="2" set FLOW_DIR=up
if "%FLOW_CHOICE%"=="3" set FLOW_DIR=right
if "%FLOW_CHOICE%"=="4" set FLOW_DIR=left

echo.
echo   Port serial STM32 (ketik COMx, mis. COM11, AUTO, atau OFF untuk tanpa UART):
set "UART_INPUT=AUTO"
set /p UART_INPUT="  Port UART (default AUTO): "
if not defined UART_INPUT set "UART_INPUT=AUTO"
set "UART_INPUT=!UART_INPUT:"=!"

set "UART_ARG="
if /i "!UART_INPUT!"=="AUTO" (
    set "UART_ARG=--uart-port AUTO"
) else if /i "!UART_INPUT!"=="OFF" (
    set "UART_ARG=--no-uart"
) else (
    echo(!UART_INPUT!| findstr /r /i "^COM[0-9][0-9]*$" >nul
    if errorlevel 1 (
        echo [ERROR] Port UART tidak valid: "!UART_INPUT!". Gunakan AUTO, OFF, atau COM^<n^>.
        pause
        endlocal & exit /b 1
    )
    set "UART_ARG=--uart-port "!UART_INPUT!""
)

"%PYTHON_CMD%" "04_Source_Code\4_detect_realtime.py" --camera-backend "%CAM_BACKEND%" --source 0 !CAM_CFG_ARG! !HOMO_ARG! --conf 0.55 --flow-dir "%FLOW_DIR%" !UART_ARG! %*
set "RC=!ERRORLEVEL!"
echo.
if !RC! equ 0 (
    echo ================================================================
    echo   SELESAI.
    echo ================================================================
) else (
    echo [ERROR] Program berakhir dengan kode galat !RC!.
)
pause
endlocal & exit /b %RC%

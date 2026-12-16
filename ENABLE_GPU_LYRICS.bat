@echo off
setlocal
title Video Montage Studio - Enable GPU AI Lyrics (CUDA)
set "PYTHONUTF8=1"
cd /d "%~dp0"

set "VENV_PY=%~dp0.venv\Scripts\python.exe"
set "CUDA_MARK=%~dp0.venv\.cuda_whisper_checked"

echo.
echo ================================================================
echo   Video Montage Studio - Enable NVIDIA CUDA for AI Lyrics
echo   Wlaczanie akceleracji NVIDIA CUDA dla napisow AI (Whisper)
echo ================================================================
echo.

if not exist "%VENV_PY%" (
    echo [ERROR] Environment .venv not found. Please run START.bat once first.
    echo [BLAD] Nie znaleziono srodowiska .venv. Najpierw uruchom raz START.bat.
    echo.
    pause
    exit /b 1
)

where nvidia-smi >nul 2>nul
if errorlevel 1 goto :no_gpu
nvidia-smi >nul 2>nul
if errorlevel 1 goto :no_gpu

"%VENV_PY%" -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('nvidia.cublas') and importlib.util.find_spec('nvidia.cudnn') else 1)" >nul 2>nul
if not errorlevel 1 (
    echo cuda> "%CUDA_MARK%"
    echo [OK] NVIDIA CUDA runtime for AI Lyrics is already installed!
    echo [OK] Biblioteki NVIDIA CUDA dla napisow AI sa juz zainstalowane!
    echo.
    pause
    exit /b 0
)

echo [INFO] Installing nvidia-cublas-cu12 + nvidia-cudnn-cu12 (~1.2 GB, 1-3 min)...
echo [INFO] Instaluje nvidia-cublas-cu12 + nvidia-cudnn-cu12 (~1.2 GB, 1-3 min)...
echo.

if exist "%~dp0.tools\uv\uv.exe" (
    "%~dp0.tools\uv\uv.exe" pip install --python "%VENV_PY%" nvidia-cublas-cu12 nvidia-cudnn-cu12
) else (
    "%VENV_PY%" -m pip install nvidia-cublas-cu12 nvidia-cudnn-cu12
)
if errorlevel 1 (
    echo.
    echo [ERROR] CUDA installation failed. Check your internet connection and disk space.
    echo [BLAD] Instalacja CUDA nie powiodla sie. Sprawdz polaczenie z internetem i miejsce na dysku.
    echo.
    pause
    exit /b 1
)

echo cuda> "%CUDA_MARK%"
echo.
echo [OK] NVIDIA CUDA runtime installed! AI Lyrics will now run up to 10x faster on GPU.
echo [OK] Biblioteki NVIDIA CUDA zainstalowane! Napisy AI beda teraz do 10x szybsze na GPU.
echo      Launch the app with START.bat / Uruchom aplikacje przez START.bat.
echo.
pause
exit /b 0

:no_gpu
echo [ERROR] No working NVIDIA GPU detected (nvidia-smi unavailable).
echo [BLAD] Nie wykryto dzialajacej karty NVIDIA (brak nvidia-smi).
echo        AI Lyrics will continue to work in CPU mode automatically.
echo.
pause
exit /b 1

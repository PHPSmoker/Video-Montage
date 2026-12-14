@echo off
setlocal
title Video Montage Studio
set "PYTHONUTF8=1"
cd /d "%~dp0"

set "VENV_PY=%~dp0.venv\Scripts\python.exe"
set "DEPS_MARK=%~dp0.venv\.deps_installed_v3"

if not exist "%VENV_PY%" goto :need_setup
if exist "%DEPS_MARK%" goto :check_cuda_whisper
"%VENV_PY%" -c "import fastapi, uvicorn, multipart, faster_whisper, numpy" >nul 2>nul
if not errorlevel 1 (
    echo ok> "%DEPS_MARK%"
    goto :check_cuda_whisper
)

:need_setup
echo.
echo ================================================================
echo   Video Montage Studio - First-time automatic setup
echo   Pierwsze uruchomienie - automatyczna konfiguracja srodowiska
echo ================================================================
echo.

REM If .venv already exists (e.g. upgrading dependencies), just install into it
if exist "%VENV_PY%" goto :install_into_existing_venv

REM 1. Check for real system Python 3.10+ (ignore Microsoft Store stub)
set "SYS_PY="
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if not errorlevel 1 (
    set "SYS_PY=python"
    goto :setup_with_sys_python
)

py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if not errorlevel 1 (
    set "SYS_PY=py -3"
    goto :setup_with_sys_python
)

REM 2. No Python found - download portable Python 3.12 via uv (no admin needed)
echo [INFO] Python 3.10+ not found on this PC.
echo [INFO] Nie wykryto Pythona 3.10+ - pobieram lokalna, przenosna wersje...
echo.

set "TOOLS_DIR=%~dp0.tools"
set "UV_DIR=%TOOLS_DIR%\uv"
set "UV_EXE=%UV_DIR%\uv.exe"
set "UV_PYTHON_INSTALL_DIR=%TOOLS_DIR%\python"
set "UV_PYTHON_PREFERENCE=only-managed"
set "UV_ARCH=x86_64"
if /I "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "UV_ARCH=aarch64"

if exist "%UV_EXE%" goto :uv_ready

echo [1/3] Downloading portable Python manager (uv)...
if not exist "%UV_DIR%" mkdir "%UV_DIR%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; $url='https://github.com/astral-sh/uv/releases/latest/download/uv-'+$env:UV_ARCH+'-pc-windows-msvc.zip'; $zip=Join-Path $env:UV_DIR 'uv.zip'; Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing; Expand-Archive -Path $zip -DestinationPath $env:UV_DIR -Force; Remove-Item $zip -Force -ErrorAction SilentlyContinue; $f=Get-ChildItem -Path $env:UV_DIR -Filter 'uv.exe' -Recurse | Select-Object -First 1; if ($f -and $f.FullName -ne $env:UV_EXE) { Copy-Item $f.FullName $env:UV_EXE -Force }"
if errorlevel 1 goto :setup_failed

:uv_ready
if not exist "%UV_EXE%" goto :setup_failed

echo [2/3] Downloading portable Python 3.12 and creating .venv...
"%UV_EXE%" venv "%~dp0.venv" --python 3.12
if errorlevel 1 goto :setup_failed

echo [3/3] Installing app dependencies (FastAPI, faster-whisper, NumPy)...
"%UV_EXE%" pip install --python "%VENV_PY%" -r "%~dp0requirements.txt"
if errorlevel 1 goto :setup_failed

echo ok> "%DEPS_MARK%"
goto :check_cuda_whisper

:setup_with_sys_python
echo [1/2] Creating virtual environment (.venv) using system Python...
%SYS_PY% -m venv "%~dp0.venv"
if errorlevel 1 goto :setup_failed

:install_into_existing_venv
echo [2/2] Installing / updating app dependencies (FastAPI, faster-whisper, NumPy)...
if exist "%~dp0.tools\uv\uv.exe" (
    "%~dp0.tools\uv\uv.exe" pip install --python "%VENV_PY%" -r "%~dp0requirements.txt"
    if errorlevel 1 goto :setup_failed
) else (
    "%VENV_PY%" -m pip install --upgrade pip
    "%VENV_PY%" -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 goto :setup_failed
)

echo ok> "%DEPS_MARK%"
goto :check_cuda_whisper

:check_cuda_whisper
set "CUDA_MARK=%~dp0.venv\.cuda_whisper_checked"
if exist "%CUDA_MARK%" goto :check_ffmpeg
where nvidia-smi >nul 2>nul
if errorlevel 1 (
    echo cpu> "%CUDA_MARK%"
    goto :check_ffmpeg
)
nvidia-smi >nul 2>nul
if errorlevel 1 (
    echo cpu> "%CUDA_MARK%"
    goto :check_ffmpeg
)
"%VENV_PY%" -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('nvidia.cublas') and importlib.util.find_spec('nvidia.cudnn') else 1)" >nul 2>nul
if not errorlevel 1 (
    echo cuda> "%CUDA_MARK%"
    goto :check_ffmpeg
)
echo.
echo [GPU] NVIDIA GPU detected - installing CUDA runtime for fast Whisper AI (one-time)...
echo [GPU] Wykryto karte NVIDIA - instaluje biblioteki CUDA dla szybkiego Whisper AI (jednorazowo)...
if exist "%~dp0.tools\uv\uv.exe" (
    "%~dp0.tools\uv\uv.exe" pip install --python "%VENV_PY%" nvidia-cublas-cu12 nvidia-cudnn-cu12
) else (
    "%VENV_PY%" -m pip install nvidia-cublas-cu12 nvidia-cudnn-cu12
)
echo checked> "%CUDA_MARK%"
goto :check_ffmpeg

:check_ffmpeg
set "FF_FOUND=0"
call :try_ffmpeg_dir "%~dp0bin"
if "%FF_FOUND%"=="1" goto :launch

REM Reuse portable FFmpeg from sibling EventCut Studio installation if present
call :try_ffmpeg_dir "%~dp0..\apka do skracania\bin"
if "%FF_FOUND%"=="1" goto :launch
call :try_ffmpeg_dir "%~dp0..\Video-Trimmer\bin"
if "%FF_FOUND%"=="1" goto :launch
call :try_ffmpeg_dir "%~dp0..\eventcut-studio\bin"
if "%FF_FOUND%"=="1" goto :launch

where ffmpeg >nul 2>nul
if errorlevel 1 goto :download_ffmpeg
where ffprobe >nul 2>nul
if errorlevel 1 goto :download_ffmpeg
goto :launch

:download_ffmpeg
echo.
echo [FFmpeg] Downloading portable FFmpeg + FFprobe (~80 MB, one-time setup)...
echo [FFmpeg] Pobieranie przenosnego FFmpeg + FFprobe (jednorazowo)...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; New-Item -ItemType Directory -Force -Path '.\bin' | Out-Null; $zip='.\bin\ffmpeg.zip'; Invoke-WebRequest -Uri 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' -OutFile $zip -UseBasicParsing; Expand-Archive -Path $zip -DestinationPath '.\bin\_tmp' -Force; Get-ChildItem '.\bin\_tmp' -Recurse -Include 'ffmpeg.exe','ffprobe.exe' | Move-Item -Destination '.\bin\' -Force; Remove-Item -Recurse -Force '.\bin\_tmp', $zip"
if not exist "%~dp0bin\ffmpeg.exe" goto :ffmpeg_failed
if not exist "%~dp0bin\ffprobe.exe" goto :ffmpeg_failed
call :try_ffmpeg_dir "%~dp0bin"
echo [FFmpeg] Ready!
goto :launch

:ffmpeg_failed
echo.
echo [ERROR] Failed to download FFmpeg automatically.
echo Download manually from https://www.gyan.dev/ffmpeg/builds/
echo and place ffmpeg.exe and ffprobe.exe inside the bin folder.
pause
exit /b 1

:launch
echo.
echo Starting Video Montage Studio...
"%VENV_PY%" "%~dp0run.py" %*
if errorlevel 1 goto :app_failed
exit /b 0

:try_ffmpeg_dir
set "CAND_DIR=%~1"
if not exist "%CAND_DIR%\ffmpeg.exe" exit /b 0
if not exist "%CAND_DIR%\ffprobe.exe" exit /b 0
set "FFMPEG_PATH=%CAND_DIR%\ffmpeg.exe"
set "FFPROBE_PATH=%CAND_DIR%\ffprobe.exe"
set "PATH=%CAND_DIR%;%PATH%"
set "FF_FOUND=1"
exit /b 0

:app_failed
echo.
echo [ERROR] Application exited with an error.
pause
exit /b 1

:setup_failed
echo.
echo [ERROR] Automatic setup failed. Check your internet connection and try again.
echo [BLAD] Automatyczna konfiguracja nie powiodla sie. Sprawdz polaczenie z internetem i sprobuj ponownie.
pause
exit /b 1

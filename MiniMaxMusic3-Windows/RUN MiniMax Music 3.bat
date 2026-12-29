@echo off
setlocal EnableExtensions
cd /d "%~dp0"

rem Find the Python for the app: the portable Python in the "python" subfolder
rem first, when it can load the window library, then the private .venv folder.
call :find_python
if not defined PYW goto :setup

rem The app can run with the CPU files or with the separate GPU (CUDA) files.
if exist "runtime\audiocpp_cli.exe" if exist "models\MiniMax-Music3-GGUF\language_model_q4_0.gguf" goto :run
if exist "cuda_runtime\mm-server.exe" if exist "models\MiniMax-Music3-CUDA-8GB\mm3-lm-Q3_K_M.gguf" goto :run
goto :setup

:run
start "" "%PYW%" "MiniMaxMusic3.py"
exit /b 0

:setup
echo MiniMax Music 3 is not set up yet. Starting SETUP.bat for the CPU version...
echo For the NVIDIA GPU version with 8 GB, close this window and run SETUP_CUDA.bat instead.
call "SETUP.bat"
if errorlevel 1 (
  echo Setup did not finish. Run SETUP.bat again when the problem is fixed.
  echo For the GPU version, run SETUP_CUDA.bat instead.
  pause
  exit /b 1
)
call :find_python
if not defined PYW (
  echo The Python folder is missing. Run SETUP.bat again.
  pause
  exit /b 1
)
if not exist "runtime\audiocpp_cli.exe" (
  echo The CPU engine is missing. Run SETUP.bat again.
  pause
  exit /b 1
)
if not exist "models\MiniMax-Music3-GGUF\language_model_q4_0.gguf" (
  echo The compressed model is missing. Run SETUP.bat again.
  pause
  exit /b 1
)
goto :run

:find_python
set "PYW="
if exist "python\pythonw.exe" (
  "python\pythonw.exe" -c "import sys,struct,PySide6; raise SystemExit(0 if (3,11)<=sys.version_info[:2]<=(3,13) and struct.calcsize('P')==8 else 1)" >nul 2>nul
  if not errorlevel 1 set "PYW=python\pythonw.exe"
)
if not defined PYW if exist ".venv\Scripts\pythonw.exe" set "PYW=.venv\Scripts\pythonw.exe"
exit /b 0

@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title MiniMax Music 3 - Setup

echo ============================================================
echo   MiniMax Music 3 - one-time setup
echo ============================================================
echo.
echo This script will:
echo   1. Find a usable Python: the portable Python in subfolder
echo      "python" first, then a Python installed from python.org
echo   2. Install the Qt window library and the download helper
echo   3. Download the CPU engine and the compressed model (about 8.1 GB)
echo   4. Put a shortcut on your desktop
echo.
echo Nothing is installed outside this folder, except the desktop shortcut
echo and, only when an installed Python is used, a private .venv folder.
echo Keep the computer and the internet connection on during the download.
echo.

set "PORTABLE_PY=%~dp0python\python.exe"
set "PY="
set "PY_KIND="
set "VPY="
set "PORTABLE_INFO="
set "INSTALLED_INFO="
set "INSTALLED_CMD="
set "PY_PROBE=%TEMP%\mm3_py_probe.txt"

echo Checking Python versions...
call :probe_portable
if defined PORTABLE_INFO (
  echo   Found portable Python %PORTABLE_INFO% in subfolder "python".
) else if exist "%PORTABLE_PY%" (
  echo   Found a "python" subfolder, but it is not a usable Python 3.11 to 3.13 ^(64-bit^).
) else (
  echo   No portable Python was found in subfolder "python".
)
call :probe_installed py -3.12
call :probe_installed py -3.13
call :probe_installed py -3.11
call :probe_installed python
if not defined INSTALLED_CMD echo   No installed Python 3.11 to 3.13 was found with "py" or "python".
echo.

if defined PORTABLE_INFO goto :use_portable
goto :choose_installed

:use_portable
set "PY=%PORTABLE_PY%"
set "PY_KIND=portable"
set "VPY=%PORTABLE_PY%"
"%PORTABLE_PY%" -m pip --version >nul 2>nul
if not errorlevel 1 goto :pip_ready
echo Portable Python has no pip. Adding pip to the "python" subfolder...
for %%F in ("%~dp0python\*._pth") do (
  if exist "%%~fF" powershell -NoProfile -ExecutionPolicy Bypass -Command "(Get-Content -LiteralPath '%%~fF') -replace '^#\s*import site','import site' | Set-Content -LiteralPath '%%~fF' -Encoding ASCII"
)
curl -fsSL -o "%TEMP%\mm3_get_pip.py" https://bootstrap.pypa.io/get-pip.py
if errorlevel 1 goto :portable_failed
"%PORTABLE_PY%" "%TEMP%\mm3_get_pip.py" --no-warn-script-location
if errorlevel 1 goto :portable_failed
del "%TEMP%\mm3_get_pip.py" >nul 2>nul
"%PORTABLE_PY%" -m pip --version >nul 2>nul
if not errorlevel 1 goto :pip_ready
:portable_failed
echo.
echo The portable Python in subfolder "python" could not be made ready.
if not defined INSTALLED_CMD (
  echo No installed Python was found to use instead.
  goto :py_missing
)
echo The installed Python will be used instead.
goto :choose_installed

:pip_ready
echo Using portable Python %PORTABLE_INFO% in subfolder "python".
goto :install

:choose_installed
if not defined INSTALLED_CMD goto :py_missing
set "PY=%INSTALLED_CMD%"
set "PY_KIND=installed"
set "VPY=%~dp0.venv\Scripts\python.exe"
echo Using installed Python %INSTALLED_INFO% ^(command: %PY%^).
if exist "%VPY%" goto :install
echo Creating the private Python folder .venv ...
%PY% -m venv ".venv"
if errorlevel 1 goto :fail
if not exist "%VPY%" (
  echo Could not create .venv. Check the Python installation and try again.
  goto :fail
)

:install
echo.
echo Updating the pip installer...
"%VPY%" -m pip install --upgrade pip
if errorlevel 1 goto :fail

echo.
echo Installing the Qt window library and the download helper...
"%VPY%" -m pip install -r requirements.txt
if errorlevel 1 goto :fail

echo.
echo Downloading the CPU engine and the compressed model (about 8.1 GB)...
"%VPY%" download_model.py
if errorlevel 1 goto :fail

echo.
echo Creating the desktop shortcut...
call "Create Desktop Shortcut.bat"

echo.
echo ============================================================
echo   Setup is complete.
echo ============================================================
echo.
if "%PY_KIND%"=="portable" (
  echo Python used: portable Python %PORTABLE_INFO% in subfolder "python".
) else (
  echo Python used: installed Python %INSTALLED_INFO% ^(private .venv folder^).
)
echo.
echo Double-click the desktop shortcut "MiniMax Music 3",
echo or double-click "RUN MiniMax Music 3.bat" in this folder.
echo.
echo After this, the app does not need the internet.
echo.
pause
exit /b 0

:py_missing
echo.
echo No usable Python was found.
echo.
echo Option 1: Put a portable Python 3.11 to 3.13 ^(64-bit^) in the subfolder
echo "python" of this folder. For example, use the Windows embeddable
echo package from:
echo   https://www.python.org/downloads/windows/
echo Option 2: Install Python 3.12 ^(64-bit^) from the same page and keep
echo the "py launcher" option ticked during installation.
echo Then run SETUP.bat again.
echo.
pause
exit /b 1

:fail
echo.
echo ============================================================
echo   Setup stopped because of an error above.
echo ============================================================
echo.
echo Fix the problem shown above, then run SETUP.bat again.
echo Steps that already finished are kept, so you do not start over.
echo.
pause
exit /b 1

:probe_portable
set "PORTABLE_INFO="
if not exist "%PORTABLE_PY%" exit /b 0
if not exist "%~dp0python\pythonw.exe" exit /b 0
if exist "%PY_PROBE%" del "%PY_PROBE%" >nul 2>nul
"%PORTABLE_PY%" -c "import sys,struct; ok=(3,11)<=sys.version_info[:2]<=(3,13) and struct.calcsize('P')==8; print('v'+'.'.join(map(str,sys.version_info[:3]))+' (64-bit)' if ok else '')" > "%PY_PROBE%" 2>nul
if exist "%PY_PROBE%" set /p PORTABLE_INFO=<"%PY_PROBE%"
if exist "%PY_PROBE%" del "%PY_PROBE%" >nul 2>nul
exit /b 0

:probe_installed
set "PROBED="
if exist "%PY_PROBE%" del "%PY_PROBE%" >nul 2>nul
%* -c "import sys,struct; ok=(3,11)<=sys.version_info[:2]<=(3,13) and struct.calcsize('P')==8; print('v'+'.'.join(map(str,sys.version_info[:3]))+' (64-bit)' if ok else '')" > "%PY_PROBE%" 2>nul
if not exist "%PY_PROBE%" exit /b 0
set /p PROBED=<"%PY_PROBE%"
del "%PY_PROBE%" >nul 2>nul
if not defined PROBED exit /b 0
echo   Found installed Python %PROBED% ^(command: %*^).
if not defined INSTALLED_CMD (
  set "INSTALLED_INFO=%PROBED%"
  set "INSTALLED_CMD=%*"
)
exit /b 0

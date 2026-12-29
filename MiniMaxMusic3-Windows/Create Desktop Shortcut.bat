@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "APP_DIR=%~dp0"

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference = 'Stop'; $ws = New-Object -ComObject WScript.Shell; $desktop = [Environment]::GetFolderPath('Desktop'); $link = Join-Path $desktop 'MiniMax Music 3.lnk'; $sc = $ws.CreateShortcut($link); $sc.TargetPath = Join-Path $env:APP_DIR 'RUN MiniMax Music 3.bat'; $sc.WorkingDirectory = $env:APP_DIR; $sc.WindowStyle = 7; $sc.Description = 'Make songs locally with MiniMax Music 3 on the CPU'; $sc.Save(); Write-Host ('Shortcut created: ' + $link)"
if errorlevel 1 (
  echo.
  echo Could not create the desktop shortcut.
  echo You can still start the app by double-clicking "RUN MiniMax Music 3.bat".
  exit /b 1
)
exit /b 0

@echo off
setlocal EnableExtensions
title MixLab Lab Shortcut Installer

set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"

echo ========================================================
echo   MixLab - Standalone Windows Lab Shortcut Installer
echo ========================================================
echo   MixLab folder: %APP_DIR%
echo.

if not exist "%APP_DIR%\mixlab_config.json" (
    if exist "%APP_DIR%\mixlab_config.example.json" (
        copy /Y "%APP_DIR%\mixlab_config.example.json" "%APP_DIR%\mixlab_config.json" >nul 2>&1
        if errorlevel 1 (
            echo [NOTE] mixlab_config.json is missing and this folder is read-only.
            echo        Run "Rebuild Loop Index.bat" once from your teacher account first.
        ) else (
            echo [OK] Created mixlab_config.json ^(locked to Z:\Loops^).
        )
    )
) else (
    echo [OK] mixlab_config.json found.
)

set "PY_STATUS=MISSING"
if exist "%APP_DIR%\python\pythonw.exe" (
    set "PY_STATUS=Portable Python found (%APP_DIR%\python\pythonw.exe)"
) else if exist "%APP_DIR%\python\python.exe" (
    set "PY_STATUS=Portable Python found (%APP_DIR%\python\python.exe)"
) else (
    where pythonw.exe >nul 2>&1 && set "PY_STATUS=System pythonw.exe found"
    if "%PY_STATUS%"=="MISSING" where python.exe >nul 2>&1 && set "PY_STATUS=System python.exe found"
    if "%PY_STATUS%"=="MISSING" where pyw.exe >nul 2>&1 && set "PY_STATUS=System pyw.exe found"
)
echo [PY] %PY_STATUS%
echo.

set "SHORTCUT_SCOPE=USER"
set "DESKTOP_DIR=%USERPROFILE%\Desktop"
net session >nul 2>&1
if not errorlevel 1 (
    set "SHORTCUT_SCOPE=ALL"
    set "DESKTOP_DIR=C:\Users\Public\Desktop"
) else (
    echo [TIP] Right-click this file and choose "Run as administrator" to install
    echo       the MixLab icon on the Public Desktop for ALL student logins.
    echo       Installing to the current user's Desktop for now...
    echo.
)

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$appDir = '%APP_DIR%';" ^
    "$lnkPath = Join-Path '%DESKTOP_DIR%' 'MixLab.lnk';" ^
    "$ws = New-Object -ComObject WScript.Shell;" ^
    "$sc = $ws.CreateShortcut($lnkPath);" ^
    "$sc.TargetPath = 'wscript.exe';" ^
    "$sc.Arguments = '\"' + (Join-Path $appDir 'Launch MixLab.vbs') + '\"';" ^
    "$sc.WorkingDirectory = $appDir;" ^
    "$ico = Join-Path $appDir 'mixlab.ico';" ^
    "if (Test-Path $ico) { $sc.IconLocation = $ico + ',0' };" ^
    "$sc.Description = 'MixLab Loop DAW';" ^
    "$sc.Save();" ^
    "Write-Host ('[OK] Created shortcut: ' + $lnkPath)"

if errorlevel 1 (
    echo.
    echo [ERROR] Could not create shortcut. Try running as administrator.
) else (
    if "%SHORTCUT_SCOPE%"=="ALL" (
        echo [OK] Installed for ALL users on this PC ^(survives ephemeral sign-out^).
    )
)

echo.
pause

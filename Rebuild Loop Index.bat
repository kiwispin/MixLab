@echo off
setlocal EnableExtensions
title MixLab - Rebuild Loop Index Cache

set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"

echo ========================================================
echo   MixLab - Rebuild Shared Loop Index Cache
echo ========================================================
echo   Folder: %APP_DIR%
echo.

if not exist "%APP_DIR%\mixlab_config.json" (
    if exist "%APP_DIR%\mixlab_config.example.json" (
        copy /Y "%APP_DIR%\mixlab_config.example.json" "%APP_DIR%\mixlab_config.json" >nul
        echo [OK] Created mixlab_config.json ^(locked to Z:\Loops^).
    )
)

set "PY_CMD="
if exist "%APP_DIR%\python\python.exe" (
    set "PY_CMD="%APP_DIR%\python\python.exe""
) else (
    where python.exe >nul 2>&1 && set "PY_CMD=python.exe"
    if not defined PY_CMD where py.exe >nul 2>&1 && set "PY_CMD=py.exe -3"
)

if not defined PY_CMD (
    echo [ERROR] Python 3 was not found.
    echo         Extract the portable Python embeddable zip into:
    echo         %APP_DIR%\python\
    echo         or install Python 3 from python.org.
    echo.
    pause
    exit /b 1
)

echo Scanning configured loop folders and saving mixlab_index_cache.json...
echo (First run on 56,000 NAS loops can take a minute or two.)
echo.
%PY_CMD% "%APP_DIR%\mixlab_server.py" --reindex --index-only
if errorlevel 1 (
    echo.
    echo [ERROR] Index rebuild failed. Check the messages above.
) else (
    echo.
    echo [OK] Done! All student PCs will now load the cached index instantly.
)
echo.
pause

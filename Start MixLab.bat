@echo off
title MixLab - Loop Studio (Local / NAS Server)
cd /d "%~dp0"
echo Starting MixLab on http://localhost:8000/ ...
echo Keep this window open while using MixLab. Press Ctrl+C to stop.
start "" /b cmd /c "timeout /t 1 /nobreak >nul && start http://localhost:8000/"
python mixlab_server.py --port 8000
pause

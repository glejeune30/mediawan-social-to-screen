@echo off
rem Daily collection of Story Radar: collects this week's data, enriches it, scores it and rebuilds
rem the interface (web/data/radar.json). Started every morning by the Windows task "Story Radar - collecte"
rem (see web/README.md to remove it). Log: %USERPROFILE%\.mediawan-radar\collecte.log
cd /d "%~dp0"
set "VENV=%USERPROFILE%\.mediawan-radar\venv"
if not exist "%VENV%\Scripts\python.exe" exit /b 1
echo ==== %date% %time% >> "%USERPROFILE%\.mediawan-radar\collecte.log"
"%VENV%\Scripts\python.exe" -X utf8 scripts\run_watchlist.py >> "%USERPROFILE%\.mediawan-radar\collecte.log" 2>&1

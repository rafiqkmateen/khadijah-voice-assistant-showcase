@echo off
rem Closes every Claude desktop app process and opens the app again. Khadijah is not touched.
powershell -NoProfile -ExecutionPolicy Bypass -File "%USERPROFILE%\projects\khadijah\scripts\powershell\restart_claude.ps1"
timeout /t 3 >nul

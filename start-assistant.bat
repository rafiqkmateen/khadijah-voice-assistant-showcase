@echo off
setlocal enableextensions

:: Works from whatever folder this file sits in (the install folder).
cd /d "%~dp0"

:: The program's own Python environment: the packages it needs are in .venv, not in the system Python.
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" goto no_python

:: 1. Close the old server of THIS install, and free its ports (8340 server, 3101 WhatsApp bridge). Server shells are found
::    by what they RUN, not by title: a window hosted in Windows Terminal has no title taskkill can see. Only this install's
::    server (its command line holds this folder's server.py) is closed: the earlier app's server is left alone.
taskkill /FI "WINDOWTITLE eq Assistant Server*" /F >nul 2>&1
set "ASSISTANT_SERVER=%~dp0server.py"
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -in 'cmd.exe','py.exe','python.exe' -and $_.CommandLine -and $_.CommandLine.IndexOf($env:ASSISTANT_SERVER,[StringComparison]::OrdinalIgnoreCase) -ge 0 } | ForEach-Object { & taskkill /PID $_.ProcessId /F /T | Out-Null }" >nul 2>&1
set "ASSISTANT_ROOT=%~dp0"
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8340,3101 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { $p = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $_.OwningProcess); if (($p.CommandLine -and $p.CommandLine.IndexOf($env:ASSISTANT_ROOT,[StringComparison]::OrdinalIgnoreCase) -ge 0) -or ($p.ExecutablePath -and $p.ExecutablePath.StartsWith($env:ASSISTANT_ROOT,[StringComparison]::OrdinalIgnoreCase))) { & taskkill /PID $p.ProcessId /F /T | Out-Null } }" >nul 2>&1

:: 2. Find Chrome: Program Files, then Program Files (x86), then this user's own install
set "CHROME="
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not defined CHROME if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set "CHROME=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not defined CHROME if exist "%LocalAppData%\Google\Chrome\Application\chrome.exe" set "CHROME=%LocalAppData%\Google\Chrome\Application\chrome.exe"

:: 2b. Warn, never close, when a running Chrome started before Chrome updated itself (CL-059): such a Chrome can open the page blank.
::     The warning is also a message box, because this window closes when the script ends. The start goes on either way.
::     Not when the page opens in another browser (Setup's open-page.ps1, exit code 10; a copy without that file always checks).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\installer\open-page.ps1" -TestChrome >nul 2>&1
if %ERRORLEVEL% equ 10 goto chrome_checked
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\powershell\chrome_update_check.ps1" || start "" powershell -NoProfile -WindowStyle Hidden -Command "Add-Type -AssemblyName System.Windows.Forms; [void][System.Windows.Forms.MessageBox]::Show('Chrome has updated since it was started. Close all Chrome windows and restart it, or Khadijah may open as a blank page.','Khadijah')"

:chrome_checked
:: 3. Boot the server. The full path of server.py is in the window's command line: that is how Stop finds this window.
:: 3a. The file tripwire (CL-045), in a console of its own. Its full path is in the window's command line: that is how Stop finds this window.
::     An old one is closed whole (window and the powershell inside it, and any powershell left without its window), so only one runs.
set "ASSISTANT_WATCHER=%~dp0scripts\powershell\file_revert_watch.ps1"
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -in 'cmd.exe','powershell.exe' -and $_.CommandLine -and $_.CommandLine.IndexOf($env:ASSISTANT_WATCHER,[StringComparison]::OrdinalIgnoreCase) -ge 0 } | ForEach-Object { & taskkill /PID $_.ProcessId /F /T | Out-Null }" >nul 2>&1
::     Both consoles start hidden (the owner, 2026-11-04: they need no looking at, and `start /min` did not keep a Windows Terminal window down).
::     Each is still a cmd.exe started with /k whose command line holds the script's full path, so Stop finds and ends it.
set "WATCHER_ARGS=/k powershell -NoProfile -ExecutionPolicy Bypass -File "%ASSISTANT_WATCHER%""
powershell -NoProfile -Command "Start-Process -FilePath cmd -ArgumentList $env:WATCHER_ARGS -WindowStyle Hidden"

set "SERVER_ARGS=/k ""%PY%" "%~dp0server.py"""
powershell -NoProfile -Command "Start-Process -FilePath cmd -ArgumentList $env:SERVER_ARGS -WindowStyle Hidden"

:: 4. Wait for the server to listen on 8340 (up to about two minutes), then open the page
set /a TRIES=0
:: each try waits one second (ping); "timeout" quits at once when there is no console, as in the Terminal panel
:poll_server
"%SystemRoot%\System32\PING.EXE" -n 2 127.0.0.1 >nul
netstat -ano | findstr /C:":8340 " | findstr LISTENING >nul
if not errorlevel 1 goto open_dashboard
set /a TRIES+=1
if %TRIES% lss 120 goto poll_server
echo The server did not start within two minutes. The reason is in %~dp0logs\assistant_server.log
pause
exit /b 1

:open_dashboard
:: the browser picked at Setup; without that file, or when it fails, the lines below
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\installer\open-page.ps1" -Url "http://localhost:8340" >nul 2>&1 && goto done
if defined CHROME (
    start "" "%CHROME%" "http://localhost:8340"
) else (
    start "" "http://localhost:8340"
)
goto done

:no_python
echo The program's Python environment was not found: %PY%
echo Build it once, then run this file again:
echo     cd "%~dp0" ^&^& "%LocalAppData%\Programs\Python\Python314\python.exe" -m venv .venv ^&^& .venv\Scripts\python.exe -m pip install -r requirements.txt
pause
exit /b 1

:done

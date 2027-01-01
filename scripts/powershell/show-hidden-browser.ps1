<#
show-hidden-browser.ps1
Purpose: open Khadijah's hidden browser (remote-debugging port 9322) in a window on the screen, so you can sign in
to a site yourself, or close it with -Hide.
Owner: the owner. Version 2.0.1. Date: 2026-12-24. The browser normally runs on a separate Windows desktop that is never
on screen, and a window cannot be moved from one desktop to another: so the browser is closed and started again as a
window, with the same sign-ins. The work is done by services\chrome_debug.py; this script asks it and says the answer.
It looks for this app's own port, 9322, and never the earlier app's.

A window that is on the screen already is only brought to the front. While a read is under way nothing is touched.
Close the window when you are done; left alone for five minutes while the app runs, it is closed for you. Until it
is closed, a card that needs the browser says so. With -Hide the browser is closed, and the next read starts it hidden.

Usage (works from any folder):
  powershell -File $env:USERPROFILE\projects\khadijah\scripts\powershell\show-hidden-browser.ps1          # on screen, in front
  powershell -File $env:USERPROFILE\projects\khadijah\scripts\powershell\show-hidden-browser.ps1 -Hide    # closed
  Add -WhatIf to say what it would do without opening or closing anything.
#>
param(
    [switch]$Hide,
    [switch]$WhatIf
)

$notRunning = "The hidden browser isn't running right now."

if ($WhatIf) {
    if (-not $Hide) { Write-Host "Would open it on your screen."; exit 0 }
    $running = Get-CimInstance Win32_Process | Where-Object {
        $_.Name -eq 'chrome.exe' -and $_.CommandLine -match 'remote-debugging-port=9322'
    }
    if ($running) { Write-Host "Would close it, unless it is another tool's." } else { Write-Host $notRunning }
    exit 0
}

if ($Hide) { $ask = 'close' } else { $ask = 'show' }
$sentences = @{
    'opened'  = "It is on your screen. Close the window when you are done."
    'there'   = "It is on your screen already."
    'closed'  = "Closed. The next read starts it hidden."
    'off'     = $notRunning
    'reading' = "A read is under way. Try again in a minute."
}

# No double quotes in the Python: this PowerShell drops them on the way.
$project = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$code = 'import sys; sys.path.insert(0, sys.argv[1]); from services import chrome_debug; ' +
    'print(getattr(chrome_debug, sys.argv[2])())'
$answer = & (Join-Path $project '.venv\Scripts\python.exe') -I -B -c $code $project $ask | Select-Object -Last 1

if ($answer -and $sentences.ContainsKey($answer)) {
    Write-Host $sentences[$answer]
} elseif ($Hide) {
    Write-Host "The browser could not be closed."
} else {
    Write-Host "The browser could not be opened on your screen."
}
exit 0

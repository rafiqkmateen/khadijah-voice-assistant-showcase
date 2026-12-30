# chrome_update_check.ps1 -- warns when a running Chrome started before Chrome updated itself (CL-059).
# Why: a Chrome that was running when it updated cannot draw new tabs, so the page opens blank (2026-11-04 0927).
# How: the oldest running Chrome's start time is compared with the time the newest installed version folder was made.
# It only warns. It never closes Chrome, and it exits 0 (no warning) or 1 (warning) so the start script can go on either way.
# Test hooks (used by tests\test_chrome_update_check.py): -ApplicationDir names a made-up Chrome folder;
#   -OldestChromeStart gives the start time to use ("none" means no Chrome is running).

param(
    [string]$ApplicationDir = '',
    [string]$OldestChromeStart = ''
)

$ErrorActionPreference = 'SilentlyContinue'

if (-not $ApplicationDir) {
    $candidates = @(
        "$env:ProgramFiles\Google\Chrome\Application",
        "${env:ProgramFiles(x86)}\Google\Chrome\Application",
        "$env:LocalAppData\Google\Chrome\Application"
    )
    $ApplicationDir = $candidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
}
if (-not $ApplicationDir -or -not (Test-Path -LiteralPath $ApplicationDir)) { exit 0 }

$newest = Get-ChildItem -LiteralPath $ApplicationDir -Directory |
    Where-Object { $_.Name -match '^\d+\.\d+\.\d+\.\d+$' } |
    Sort-Object CreationTime -Descending |
    Select-Object -First 1
if (-not $newest) { exit 0 }

if ($OldestChromeStart -eq 'none') { exit 0 }
if ($OldestChromeStart) {
    $oldest = [datetime]$OldestChromeStart
} else {
    $chromeExe = Join-Path $ApplicationDir 'chrome.exe'
    $starts = Get-Process -Name chrome |
        Where-Object { $_.Path -eq $chromeExe } |
        ForEach-Object { $_.StartTime }
    if (-not $starts) { exit 0 }
    $oldest = ($starts | Sort-Object | Select-Object -First 1)
}

if ($oldest -lt $newest.CreationTime) {
    $startedAt = $oldest.ToString('HHmm') + ' on ' + $oldest.ToString('yyyy-MM-dd')
    $updatedAt = $newest.CreationTime.ToString('HHmm') + ' on ' + $newest.CreationTime.ToString('yyyy-MM-dd')
    Write-Host "WARNING: Chrome has updated since it was started (it started at $startedAt; the update came at $updatedAt)."
    Write-Host 'A Chrome in that state can open Khadijah as a blank page. Close all Chrome windows and restart it.'
    exit 1
}
exit 0

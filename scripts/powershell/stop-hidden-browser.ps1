<#
stop-hidden-browser.ps1
Purpose: close Khadijah's hidden browser, and only that one.
Owner: the owner. Version 1.0.0. Date: 2026-11-03. Lifted from the earlier app's stop-debug-chrome.bat. That one closed
every Chrome whose command line held "chrome-profile", which would also close the earlier app's browser. This one
names this project's whole profile folder, <project>\.cache\chrome-profile, so the earlier app's browser and your own
Chrome are never touched.

Usage (works from any folder):
  powershell -File $env:USERPROFILE\projects\khadijah\scripts\powershell\stop-hidden-browser.ps1
  Add -WhatIf to list what it would close without closing anything.
#>
param(
    [switch]$WhatIf
)

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$profile = Join-Path (Join-Path $root '.cache') 'chrome-profile'

$found = @(Get-CimInstance Win32_Process -Filter "Name='chrome.exe'" |
    Where-Object { $_.CommandLine -and $_.CommandLine.ToLower().Contains($profile.ToLower()) })

if ($found.Count -eq 0) {
    Write-Host "The hidden browser isn't running right now."
    exit 0
}

if ($WhatIf) {
    Write-Host "Would close $($found.Count) hidden-browser processes (profile $profile)."
    exit 0
}

# The closing is show-hidden-browser.ps1's: it asks chrome_debug, which leaves a browser alone during a read.
& (Join-Path $PSScriptRoot 'show-hidden-browser.ps1') -Hide

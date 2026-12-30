# install_chrome_graphics.ps1 -- makes Windows give Chrome the strongest graphics card on this laptop. Safe to run again.
# Owner: the owner. Version 1.0.0, 2026-11-16. Designed and directed by the owner, built with Claude.
#   1. Looks for Chrome (the preferred browser for Khadijah). If it is missing it says so and, by your answer or
#      -IfNoChrome Stop|Continue, stops or skips this step.
#   2. Counts the real graphics cards (dedicated memory read from the display-class registry key; the Microsoft Basic
#      Render Driver and remote-display adapters are skipped). With two or more, it picks the one with the most memory.
#      With one, there is nothing to pick and nothing is changed.
#   3. Writes one value for your own account only (no administrator rights), the same one Settings > System > Display >
#      Graphics writes: the name is Chrome's full path, the data is  GpuPreference=2;  (high performance).
#      Windows makes the final pick; the script says which card it expects Chrome to use.
# What it changes: that one value in HKCU:\Software\Microsoft\DirectX\UserGpuPreferences, and a small note of the old
# value in data\chrome_graphics_before.json (only when it changed something). A value you set yourself that differs
# is left alone unless you answer yes (or pass -ReplaceExisting Yes); then the old value is noted first.
# Undo: add -Undo (puts the noted old value back, or removes the value this script wrote; a value it did not set is
# left alone). scripts\powershell\uninstall_scheduled_tools.ps1 calls it with -Undo.
# Run it:   powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\projects\khadijah\scripts\powershell\install_chrome_graphics.ps1"
# See what it would do and change nothing, add:  -WhatIf
# Options for tests and other callers: -KeyPath (an HKCU:\ key, default is the live one), -ChromePath, -CardsJson (a file
# of {Name, MemoryBytes} entries instead of the real cards), -StateFile.

param(
    [string]$KeyPath = 'HKCU:\Software\Microsoft\DirectX\UserGpuPreferences',
    [string]$ChromePath = '',
    [string]$CardsJson = '',
    [ValidateSet('Stop', 'Continue')][string]$IfNoChrome,
    [ValidateSet('Yes', 'No')][string]$ReplaceExisting,
    [string]$StateFile = '',
    [switch]$Undo,
    [switch]$WhatIf
)

$ErrorActionPreference = 'Stop'
$prefer = 'GpuPreference=2;'
$notFound = 'Chrome is the preferred browser for Khadijah. It was not found on this computer.'

function Find-Chrome {
    # the three places, in order: the registry's App Paths entry, Program Files, the user's own folder
    $suffix = 'Google\Chrome\Application\chrome.exe'
    $found = @()
    foreach ($hive in @([Microsoft.Win32.Registry]::LocalMachine, [Microsoft.Win32.Registry]::CurrentUser)) {
        try {
            $sub = $hive.OpenSubKey('SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe')
            if ($sub) { $found += [string]$sub.GetValue(''); $sub.Close() }
        } catch { }
    }
    foreach ($base in @($env:ProgramFiles, ${env:ProgramFiles(x86)})) {
        if ($base) { $found += (Join-Path $base $suffix) }
    }
    if ($env:LOCALAPPDATA) { $found += (Join-Path $env:LOCALAPPDATA $suffix) }
    foreach ($candidate in $found) {
        $candidate = ([string]$candidate).Trim().Trim('"')
        if ($candidate -and (Test-Path -LiteralPath $candidate -PathType Leaf)) { return $candidate }
    }
    return $null
}

function Ask([string]$question) {
    # returns the typed answer, or '' when nobody answers
    try { $answer = Read-Host $question } catch { $answer = '' }
    if ($null -eq $answer) { return '' }
    return ([string]$answer).Trim()
}

function Get-RealCards {
    # each real card with its dedicated memory in bytes, strongest first
    $skip = 'Basic Render|Basic Display|Remote Display|Remote Desktop|Mirror'
    $cards = @()
    if ($CardsJson) {
        foreach ($entry in @((Get-Content -LiteralPath $CardsJson -Raw -Encoding UTF8 | ConvertFrom-Json))) {
            if ([string]$entry.Name -notmatch $skip) {
                $cards += [pscustomobject]@{ Name = [string]$entry.Name; Bytes = [uint64]$entry.MemoryBytes }
            }
        }
    } else {
        $class = '{4d36e968-e325-11ce-bfc1-08002be10318}'
        $base = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey("SYSTEM\CurrentControlSet\Control\Class\$class")
        if ($base) {
            foreach ($number in $base.GetSubKeyNames()) {
                if ($number -notmatch '^\d{4}$') { continue }
                try {
                    $sub = $base.OpenSubKey($number)
                    $name = [string]$sub.GetValue('DriverDesc')
                    $raw = $sub.GetValue('HardwareInformation.qwMemorySize')
                    if ($null -eq $raw) { $raw = $sub.GetValue('HardwareInformation.MemorySize') }
                    $sub.Close()
                } catch { continue }
                if ($raw -is [byte[]]) {
                    $padded = New-Object byte[] 8
                    [Array]::Copy($raw, $padded, [Math]::Min(8, $raw.Length))
                    $raw = [BitConverter]::ToUInt64($padded, 0)
                }
                if ($raw -is [int]) { $raw = [BitConverter]::ToUInt32([BitConverter]::GetBytes($raw), 0) }
                if ($name -and $null -ne $raw -and $name -notmatch $skip) {
                    $cards += [pscustomobject]@{ Name = $name; Bytes = [uint64]$raw }
                }
            }
            $base.Close()
        }
    }
    return @($cards | Sort-Object -Property Bytes -Descending)
}

function Show-Memory([uint64]$bytes) { return ('{0} GB' -f [Math]::Round($bytes / 1GB, 1)) }

function Open-Key([bool]$write) {
    # only HKCU keys; a name with brackets or spaces is safe because the .NET calls take it literally
    if ($KeyPath -notmatch '^(HKCU:|HKEY_CURRENT_USER:?)\\?(.*)$') { throw "-KeyPath must be an HKCU:\ key: $KeyPath" }
    $sub = $Matches[2]
    if ($write) { return [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($sub) }
    return [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($sub)
}

function Get-Value([string]$name) {
    $k = Open-Key $false
    if (-not $k) { return $null }
    try { return $k.GetValue($name, $null) } finally { $k.Close() }
}

function Save-State($state) {
    $folder = Split-Path -Parent $StateFile
    if ($folder -and -not (Test-Path -LiteralPath $folder)) { New-Item -ItemType Directory -Path $folder -Force | Out-Null }
    [IO.File]::WriteAllText($StateFile, ($state | ConvertTo-Json), (New-Object Text.UTF8Encoding($false)))
}

function Read-State {
    if (-not (Test-Path -LiteralPath $StateFile)) { return $null }
    try { return (Get-Content -LiteralPath $StateFile -Raw -Encoding UTF8 | ConvertFrom-Json) } catch { return $null }
}

if (-not $StateFile) { $StateFile = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'data\chrome_graphics_before.json' }

# ---------------------------------------------------------------- the undo (needs no Chrome, only its path)
if ($Undo) {
    $state = Read-State
    $name = $ChromePath
    if (-not $name -and $state) { $name = [string]$state.ChromePath }
    if (-not $name) { $name = Find-Chrome }
    if (-not $name) { Write-Host 'Nothing to undo: no Chrome path is known and nothing was noted.'; exit 0 }

    $current = Get-Value $name
    if ($null -eq $current) { Write-Host "Nothing to undo: no graphics choice is set for $name."; exit 0 }

    $mine = $state -and ([string]$state.ChromePath -ieq $name)
    if (-not $mine) { Write-Host "Left as it is: this script did not set the graphics choice for $name ($current)."; exit 0 }
    if ([string]$current -ne $prefer) { Write-Host "Left as it is: the value for $name is no longer the one this script wrote ($current)."; exit 0 }

    $verb = $(if ($WhatIf) { 'Would put back' } else { 'Putting back' })
    $verb2 = $(if ($WhatIf) { 'Would remove' } else { 'Removing' })
    if ($state.HadOld) {
        Write-Host "$verb the old value for $name : $($state.OldValue)"
    } else {
        Write-Host "$verb2 the graphics choice for $name (it was not set before)."
    }
    if ($WhatIf) { Write-Host '[-WhatIf: nothing was changed]'; exit 0 }

    $k = Open-Key $true
    try {
        if ($state.HadOld) { $k.SetValue($name, [string]$state.OldValue, [Microsoft.Win32.RegistryValueKind]::String) }
        else { $k.DeleteValue($name, $false) }
    } finally { $k.Close() }
    Remove-Item -LiteralPath $StateFile -ErrorAction SilentlyContinue
    Write-Host "Undone: Chrome's graphics choice is back to what it was."
    exit 0
}

# ---------------------------------------------------------------- step 1: is Chrome there
if ($ChromePath) {
    $chrome = $(if (Test-Path -LiteralPath $ChromePath -PathType Leaf) { $ChromePath } else { $null })
} else {
    $chrome = Find-Chrome
}

if (-not $chrome) {
    Write-Host $notFound
    $choice = $IfNoChrome
    if (-not $choice) {
        $answer = Ask 'Stop here, or continue without Chrome and skip this step? (Stop/Continue)'
        $choice = $(if ($answer -match '^(c|continue)$') { 'Continue' } else { 'Stop' })
    }
    if ($choice -eq 'Continue') {
        Write-Host 'Skipping the Chrome graphics step; nothing was changed.'
        exit 0
    }
    Write-Host 'Stopped; nothing was changed.'
    exit 1
}
Write-Host "Chrome found: $chrome"

# ---------------------------------------------------------------- step 2: pick the strongest card
$cards = @(Get-RealCards)
if ($cards.Count -lt 2) {
    Write-Host "Real graphics cards found: $($cards.Count). There is nothing to pick, so nothing was changed."
    exit 0
}
Write-Host 'Real graphics cards, strongest first:'
foreach ($card in $cards) { Write-Host ("  {0}  ({1} of its own memory)" -f $card.Name, (Show-Memory $card.Bytes)) }
$best = $cards[0]
Write-Host ("I expect Chrome to use {0} ({1}). Windows makes the final pick." -f $best.Name, (Show-Memory $best.Bytes))

# ---------------------------------------------------------------- step 3: write the value
$old = Get-Value $chrome
if ($null -ne $old -and [string]$old -eq $prefer) {
    Write-Host "Already set: $chrome = $prefer. Nothing was changed."
    exit 0
}

$hadOld = ($null -ne $old)
if ($hadOld) {
    Write-Host "A different graphics choice is already set for Chrome: $old"
    $replace = $ReplaceExisting
    if (-not $replace) {
        if ($WhatIf) { Write-Host 'Would ask whether to replace it.'; $replace = 'No' }
        else { $replace = $(if ((Ask 'Replace it with the high-performance choice? The old one is noted so -Undo can put it back. (Yes/No)') -match '^(y|yes)$') { 'Yes' } else { 'No' }) }
    }
    if ($replace -ne 'Yes') {
        Write-Host 'Left unchanged: your own choice stays.'
        exit 0
    }
}

Write-Host "Writing: $chrome = $prefer"
if ($WhatIf) { Write-Host '[-WhatIf: nothing was written or noted]'; exit 0 }

Save-State ([ordered]@{
    Version = '1.0.0'
    ChromePath = $chrome
    KeyPath = $KeyPath
    HadOld = $hadOld
    OldValue = $(if ($hadOld) { [string]$old } else { $null })
    Written = (Get-Date).ToString('yyyy-MM-dd HH:mm')
})
$k = Open-Key $true
try { $k.SetValue($chrome, $prefer, [Microsoft.Win32.RegistryValueKind]::String) } finally { $k.Close() }

$open = Get-Process chrome -ErrorAction SilentlyContinue
if ($open) { Write-Host 'Chrome is open now: close every Chrome window and open it again for this to take effect.' }
else { Write-Host 'Chrome is closed: it uses the new choice the next time it opens.' }
Write-Host 'Done.'
exit 0

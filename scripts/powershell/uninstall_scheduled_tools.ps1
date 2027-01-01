# uninstall_scheduled_tools.ps1 -- takes off the laptop everything Khadijah put outside her own folder to run on its own.
# Which scheduled tasks and which Desktop shortcut go depends on this copy:
#   A. scripts\python\health_check.py is in this folder: these six tasks, wherever they point, and the shortcut:
#      "Khadijah health check" (wakes daily at 12:00 and runs its checks every second day; also its old name
#      "Khadijah weekly health check"), "Khadijah shutdown notice" and "Khadijah health logger" (both at sign-in,
#      added by shutdown_notice.py install, CL-341), and two old backup tasks an older copy may have left,
#      "Khadijah daily backup" and "Khadijah weekly backup". The shortcut is "Back Up Khadijah" on the Desktop.
#      health_check.py uninstall also takes the session-start hook out of .claude\settings.local.json.
#   B. it is not there (a copy made by Setup): only a task whose program, start folder or script is in this
#      folder, and only a Desktop shortcut that runs a .bat in this folder's scripts\powershell. Nothing is found
#      by its name, so a task of another copy stays, and so does any task that only mentions this folder.
# Both: Chrome's graphics-card choice, if install_chrome_graphics.ps1 set one: it calls install_chrome_graphics.ps1 -Undo, which
#      puts the old value back or removes the value it wrote (a value you set yourself is left alone).
# It leaves alone: the project folder, any backup zips you keep (your files; delete them
# yourself if you want them gone), and the logs. Safe to run again: anything already gone is skipped.
# Run it:   powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\projects\khadijah\scripts\powershell\uninstall_scheduled_tools.ps1"
# See what it would remove and change nothing, add:  -WhatIf

param([switch]$WhatIf)

$ErrorActionPreference = 'Stop'

# ---- choosing: these four only look at what they are given and change nothing
#      (tests\test_uninstall_choice.py runs them on made-up lists)

function Test-InFolder([string]$Root, [string]$Path) {
    # True when the path is this folder or inside it: a separator right after the folder, so "Sheldon 2"
    # is never "Sheldon". Never for an unknown folder or a whole drive: every program would be inside it.
    $folder = $Root.TrimEnd('\')
    if (-not $folder -or $folder -match '^[A-Za-z]:$') { return $false }
    $p = "$Path".Trim().Trim('"')
    if ($p -match '(^|[\\/])\.\.([\\/]|$)') {  # a path that climbs: judged by where it ends up
        if (-not [System.IO.Path]::IsPathRooted($p)) { return $false }
        try { $p = [System.IO.Path]::GetFullPath($p) } catch { return $false }
    }
    return ($p.TrimEnd('\') + '\').StartsWith($folder + '\', [StringComparison]::OrdinalIgnoreCase)
}

function Get-ScriptArgument([string]$Program, [string]$Arguments) {
    # the script file a task's arguments run, or ''. Only a program that runs scripts has one, and it
    # is the first word that is neither a switch nor a switch's value: a later word is only named.
    $runner = $Program.Trim().Trim('"') -replace '^.*\\', '' -replace '\.exe$', ''
    if ($runner -notmatch '^(cmd|powershell|pwsh|pyw?|pythonw?[\d.]*|wscript|cscript|node)$') { return '' }
    $skip = $false
    foreach ($m in [regex]::Matches("$Arguments", '"([^"]+)"|(\S+)')) {
        $word = if ($m.Groups[1].Success) { $m.Groups[1].Value } else { $m.Groups[2].Value }
        $word = $word.Trim('"')
        if ($skip) { $skip = $false; continue }
        if ($word -eq '-') { return '' }  # the code comes from the input, not from a file
        if ($runner -match '^(powershell|pwsh)$') {
            if ($word -match '^[-/](c|co|com.*|e|ec|en.*)$') { return '' }  # a command, not a script file
            $skip = $word -match '^[-/](ex.*|ep|w|wi.*|wo.*|wd|v.*|inp.*|if|o|of|ou.*|config.*|psc.*|settings.*|custom.*)$'
        } elseif ($runner -match '^py') {
            if ($word -cmatch '^-[bBdEhiIOPqRsSuvx]*[mc]') { return '' }  # a module or code
            $skip = $word -cmatch '^-[bBdEhiIOPqRsSuvx]*[XW]$'
        } elseif ($runner -eq 'node' -and $word -match '^(-e|-p|-pe|-c|--check|--eval|--print)(=.*)?$') {
            return ''  # code, or a script that is only checked
        }
        if ($word -match '^-' -or ($runner -notmatch '^(py|node)' -and $word -like '/*')) { continue }
        if ($word -match '\.(ps1|py|pyw|bat|cmd|vbs|js)$') { return $word }
        return ''
    }
    return ''
}

function Test-TaskOurs([string]$Root, $Task) {
    # this copy's only when its program, its start folder or the script its arguments run is in
    # this folder: a task that only names the folder (a backup job copying it) is not
    foreach ($a in @($Task.Actions)) {
        if ((Test-InFolder $Root $a.Execute) -or (Test-InFolder $Root $a.WorkingDirectory) -or
                (Test-InFolder $Root (Get-ScriptArgument $a.Execute $a.Arguments))) { return $true }
    }
    return $false
}

function Select-WhatGoes([string]$Root, [bool]$ByName, [string[]]$KnownTasks, [string]$KnownShortcut, $Tasks, $Shortcuts) {
    # returns the tasks and shortcuts, out of the two lists, that would go
    if ($ByName) {
        $goTasks = @($Tasks | Where-Object { $KnownTasks -contains $_.TaskName })
        $goShortcuts = @($Shortcuts | Where-Object { $_.Path -eq $KnownShortcut })
    } else {
        $goTasks = @($Tasks | Where-Object { Test-TaskOurs $Root $_ })
        $goShortcuts = @($Shortcuts | Where-Object {
                $_.Target -like '*.bat' -and (Test-InFolder $Root $_.Target) -and
                (Test-InFolder "$($Root.TrimEnd('\'))\scripts\powershell" $_.Target) })
    }
    return [pscustomobject]@{ Tasks = $goTasks; Shortcuts = $goShortcuts }
}

# ---- reading the laptop

function Read-DesktopShortcuts([string]$Desktop) {
    # every Desktop shortcut and what it runs ('' when Windows cannot read it)
    if (-not $Desktop -or -not (Test-Path -LiteralPath $Desktop)) { return }
    $shell = try { New-Object -ComObject WScript.Shell } catch { $null }
    foreach ($f in @(Get-ChildItem -LiteralPath $Desktop -Filter '*.lnk' -File -Force)) {
        $target = try { "$($shell.CreateShortcut($f.FullName).TargetPath)" } catch { '' }
        [pscustomobject]@{ Path = $f.FullName; Target = $target }
    }
}

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$python = Join-Path $root '.venv\Scripts\python.exe'
$healthCheck = Join-Path $root 'scripts\python\health_check.py'
$desktop = [Environment]::GetFolderPath('Desktop')
$rule = @{
    Root          = $root
    ByName        = Test-Path -LiteralPath $healthCheck
    KnownShortcut = "$desktop\Back Up Khadijah.lnk"
    # the second is an old health-check name; the last two are old backup tasks an older copy may have left
    KnownTasks    = @('Khadijah health check', 'Khadijah weekly health check', 'Khadijah shutdown notice', 'Khadijah health logger', 'Khadijah daily backup', 'Khadijah weekly backup')
}
$go = Select-WhatGoes @rule -Tasks @(Get-ScheduledTask) -Shortcuts @(Read-DesktopShortcuts $desktop)

# ---- saying what goes

if ($rule.ByName) {
    foreach ($name in $rule.KnownTasks) { Write-Host "Scheduled task : '$name'" }
    Write-Host "Session hook   : removed from .claude\settings.local.json by health_check.py uninstall"
    Write-Host "Desktop shortcut: $($rule.KnownShortcut)"
} else {
    foreach ($task in $go.Tasks) { Write-Host "Scheduled task : '$($task.TaskName)'" }
    foreach ($link in $go.Shortcuts) { Write-Host "Desktop shortcut: $($link.Path)" }
}
Write-Host "Chrome graphics : the graphics-card choice for Chrome is taken back by install_chrome_graphics.ps1 (only if that script set it)"

if ($WhatIf) {
    Write-Host '[-WhatIf: nothing was removed]'
    exit 0
}

# ---- removing: the session hook, then exactly the chosen tasks and shortcuts, then the graphics choice

if ($rule.ByName) {
    if (Test-Path -LiteralPath $python) {
        & $python -I $healthCheck uninstall
        if ($LASTEXITCODE -ne 0) { throw "health_check.py uninstall failed (exit $LASTEXITCODE)" }
    } else {
        Write-Host 'The Python of health_check.py was not found; removing the task directly, the session hook stays.'
    }
}

foreach ($task in $go.Tasks) {
    # the same name in the same scheduler folder; health_check.py may just have removed it
    $there = @(Get-ScheduledTask | Where-Object { $_.TaskName -eq $task.TaskName -and $_.TaskPath -eq $task.TaskPath })
    if ($there) {
        $there | Stop-ScheduledTask -ErrorAction SilentlyContinue  # ends a running logger
        $there | Unregister-ScheduledTask -Confirm:$false -ErrorAction Stop
        Write-Host "Removed task '$($task.TaskName)'."
    } else {
        Write-Host "Task '$($task.TaskName)' is already gone."
    }
}
if (-not $go.Tasks) { Write-Host 'No scheduled task to remove.' }

foreach ($link in $go.Shortcuts) {
    Remove-Item -LiteralPath $link.Path -ErrorAction Stop
    Write-Host "Removed the Desktop shortcut $($link.Path)."
}
if (-not $go.Shortcuts) { Write-Host 'No Desktop shortcut to remove.' }

# Chrome graphics: undo what install_chrome_graphics.ps1 wrote, if anything
$chromeGraphicsScript = Join-Path $PSScriptRoot 'install_chrome_graphics.ps1'
if (Test-Path -LiteralPath $chromeGraphicsScript) {
    & (Join-Path $PSScriptRoot 'install_chrome_graphics.ps1') -Undo
    if ($LASTEXITCODE -ne 0) { throw "install_chrome_graphics.ps1 -Undo failed (exit $LASTEXITCODE)" }
} else {
    Write-Host 'install_chrome_graphics.ps1 was not found; the Chrome graphics step is skipped.'
}

if ($rule.ByName) {
    $left = @(Get-ScheduledTask | Where-Object { $_.TaskName -like 'Khadijah*' })
    $done = 'Done: no Khadijah scheduled task is left.'
} else {
    $left = @((Select-WhatGoes @rule -Tasks @(Get-ScheduledTask) -Shortcuts @()).Tasks)
    $done = 'Done: no scheduled task that runs from this folder is left.'
}
if ($left) { throw "Still scheduled: $($left.TaskName -join ', ')" }
Write-Host $done

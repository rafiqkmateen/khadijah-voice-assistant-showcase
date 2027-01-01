# Purpose: close the Claude desktop app's own processes, then open the app again, so its memory is released.
# Version: see Get-RestartClaudeVersion (the one place it is kept). Date: 2027-01-01.
# 1.0.2: the reused-id rule is written once (Test-ReusedParentId). What is closed does not change.
# 1.0.1: a failure no longer waits for a key; the window closes by itself after 30 s.
# 1.0.0: finds the app with Get-AppxPackage; also closes leftover bundled Claude Code processes whose app parent has
# gone; -DryRun lists what would close; says roughly how much memory was released; stops by the picked ids only.
# A Claude Code typed into a terminal (its own install), and every other program, is left alone.
# Every session stays saved; open one again from the sidebar.
#
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File restart_claude.ps1 [-DryRun] [-Pause]
#   -DryRun  list what would close and the memory it holds; close and open nothing.
#   -Pause   on a failure, close the window after about 30 s; on success close it after about 3 s.
# Dot-sourcing this file only loads its functions; it runs nothing.

param([switch]$DryRun, [switch]$Pause)

function Get-RestartClaudeVersion { '1.0.2' }

function Get-ClaudePackageInfo {
    # From Get-AppxPackage rows, take the publisher id and family name of the highest version. Reads only.
    param([object[]]$Packages)
    $usable = @($Packages | Where-Object { $_ -and $_.PublisherId -and $_.PackageFamilyName })
    if ($usable.Count -eq 0) { return $null }
    $best = $usable | Sort-Object -Property @{ Expression = { [version][string]$_.Version } } -Descending |
        Select-Object -First 1
    [pscustomobject]@{
        PublisherId = [string]$best.PublisherId
        FamilyName  = [string]$best.PackageFamilyName
        AppId       = "$($best.PackageFamilyName)!Claude"
    }
}

function Test-ReusedParentId {
    # True when the process holding the child's parent id started after the child: Windows reused the id, so that
    # process did not start the child. The same moment, or a start time that is missing, is not called reused.
    param([object]$Parent, [object]$Child)
    [bool]($Parent.CreationDate -and $Child.CreationDate -and $Parent.CreationDate -gt $Child.CreationDate)
}

function Select-ClaudeAppProcess {
    # Pick the desktop app's own processes from rows with ProcessId, ParentProcessId, Name, ExecutablePath and
    # CreationDate (every process, so a parent can be looked up). Reads only; closes nothing.
    #  1. claude.exe run from the app's package folder (any version folder of this publisher);
    #  2. leftover claude.exe run from the app's bundled Claude Code folder whose parent has gone (no process has that
    #     id, or the id was reused);
    #  3. any claude.exe started by one already picked (not when the id was reused).
    param([object[]]$Processes, [string]$PublisherId)
    $byId = @{}
    foreach ($proc in $Processes) { $byId[[int]$proc.ProcessId] = $proc }
    $named = @($Processes | Where-Object { $_.Name -eq 'claude.exe' })
    $appPattern = "*\WindowsApps\Claude_*_$PublisherId\*"
    $bundledPattern = "*\Claude-Data\claude_$PublisherId\claude-code\*"
    $picked = @{}
    foreach ($proc in $named) {
        $path = [string]$proc.ExecutablePath
        if ($path -like $appPattern) { $picked[[int]$proc.ProcessId] = $true; continue }
        if ($path -like $bundledPattern) {
            $parent = $byId[[int]$proc.ParentProcessId]
            if ($null -eq $parent -or (Test-ReusedParentId -Parent $parent -Child $proc)) {
                $picked[[int]$proc.ProcessId] = $true
            }
        }
    }
    do {
        $added = $false
        foreach ($proc in $named) {
            if ($picked.ContainsKey([int]$proc.ProcessId) -or -not $picked.ContainsKey([int]$proc.ParentProcessId)) {
                continue
            }
            if (-not (Test-ReusedParentId -Parent $byId[[int]$proc.ParentProcessId] -Child $proc)) {
                $picked[[int]$proc.ProcessId] = $true
                $added = $true
            }
        }
    } while ($added)
    $named | Where-Object { $picked.ContainsKey([int]$_.ProcessId) }
}

function Get-ApproxMemoryMB {
    # Sum of the rows' working sets, in whole MB. Approximate: shared memory is counted once per process.
    param([object[]]$Processes)
    $bytes = 0.0
    foreach ($proc in $Processes) { if ($proc) { $bytes += [double]$proc.WorkingSetSize } }
    [int][math]::Round($bytes / 1MB)
}

function New-HelperCommandLine {
    # The helper waits until the picked processes are gone (at most 60 seconds), then opens the app.
    param([int[]]$Ids, [string]$AppId)
    $idList = $Ids -join ','
    "powershell -NoProfile -WindowStyle Hidden -Command `"Wait-Process -Id $idList -Timeout 60 " +
    "-ErrorAction SilentlyContinue; Start-Sleep -Seconds 2; Start-Process explorer.exe 'shell:AppsFolder\$AppId'`""
}

function Open-ClaudeApp {
    param([string]$AppId)
    Start-Process explorer.exe "shell:AppsFolder\$AppId"
}

function Start-ReopenHelper {
    # Win32_Process.Create starts the helper outside this script's process tree, so closing Claude cannot close it.
    # Returns the Create return value (0 means it started). A missing value is not success: it returns -1.
    param([string]$CommandLine)
    $made = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $CommandLine }
    if ($null -eq $made -or $null -eq $made.ReturnValue) { return -1 }
    [int]$made.ReturnValue
}

function Stop-ClaudeById {
    # Stop each picked id, but only while its process is still named claude (an id can be reused by another program).
    # SilentlyContinue: one process that has already gone, or cannot be closed, must not stop the rest being closed.
    param([int[]]$Ids)
    $live = @(Get-Process -Id $Ids -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -eq 'claude' })
    foreach ($proc in $live) { Stop-Process -InputObject $proc -Force -ErrorAction SilentlyContinue }
}

function Invoke-RestartClaude {
    # The main run. Returns the exit code.
    param([switch]$DryRun)
    $ErrorActionPreference = 'Stop'

    $package = Get-ClaudePackageInfo -Packages @(Get-AppxPackage -Name Claude)
    if ($null -eq $package) {
        Write-Host 'The Claude desktop app is not installed for this user, so nothing was closed.'
        return 1
    }

    $all = @(Get-CimInstance -ClassName Win32_Process)
    $targets = @(Select-ClaudeAppProcess -Processes $all -PublisherId $package.PublisherId)
    $targetIds = @($targets | ForEach-Object { [int]$_.ProcessId })

    if ($DryRun) {
        Write-Host 'Dry run: nothing is closed or opened.'
        if ($targets.Count -eq 0) {
            Write-Host 'Claude is not running. A real run would open it.'
            return 0
        }
        foreach ($proc in $targets) {
            $mb = Get-ApproxMemoryMB -Processes @($proc)
            Write-Host ('  {0,6}  {1,6} MB  {2}' -f $proc.ProcessId, $mb, $proc.ExecutablePath)
        }
        $total = Get-ApproxMemoryMB -Processes $targets
        Write-Host "Would close $($targets.Count) Claude processes, holding about $total MB (approximate)."
        return 0
    }

    if ($targets.Count -eq 0) {
        Write-Host 'Claude was not running, so nothing was closed. Opening it.'
        Open-ClaudeApp -AppId $package.AppId
        return 0
    }

    $made = Start-ReopenHelper -CommandLine (New-HelperCommandLine -Ids $targetIds -AppId $package.AppId)
    if ($made -ne 0) {
        Write-Host "Could not start the helper that opens Claude again (code $made). Nothing was closed."
        return 1
    }

    Write-Host "Closing Claude ($($targetIds.Count) processes)... it opens again by itself in a few seconds."
    Stop-ClaudeById -Ids $targetIds
    # A slow exit takes a few seconds: wait for it (up to ten) before counting what is still running.
    Wait-Process -Id $targetIds -Timeout 10 -ErrorAction SilentlyContinue
    $left = @(Get-Process -Id $targetIds -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -eq 'claude' })
    $leftIds = @($left | ForEach-Object { [int]$_.Id })
    $closed = @($targets | Where-Object { $leftIds -notcontains [int]$_.ProcessId })
    $released = Get-ApproxMemoryMB -Processes $closed
    Write-Host ("Closed $($closed.Count) of $($targetIds.Count) Claude processes, " +
        "releasing about $released MB (approximate).")
    if ($leftIds.Count -gt 0) {
        Write-Host "Still running: $($leftIds -join ', ')."
        return 1
    }
    return 0
}

function Start-RestartClaude {
    # Runs the main run inside one try/catch: an error is printed and gives exit code 1.
    # With -Pause, a failure closes it after about 30 s; success closes it after about 3 s.
    param([switch]$DryRun, [switch]$Pause)
    $code = 1
    try {
        $code = Invoke-RestartClaude -DryRun:$DryRun
    } catch {
        Write-Host "Restart Claude stopped on an error: $($_.Exception.Message)"
        $code = 1
    }
    if ($Pause) {
        if ($code -ne 0) {
            Write-Host 'This window closes by itself in 30 seconds.'
            Start-Sleep -Seconds 30
        } else {
            Start-Sleep -Seconds 3
        }
    }
    return $code
}

if ($MyInvocation.InvocationName -ne '.') {
    exit (Start-RestartClaude -DryRun:$DryRun -Pause:$Pause)
}

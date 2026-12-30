# Purpose: close the Claude desktop app's own processes, then open the app again, so its memory is released.
# Version 0.3.1. Date: 2026-11-14. (0.3.1: waits up to ten seconds for the closed processes to end
# before counting what is still running, so a slow exit is not logged as still running; 0.3.0: closes only the desktop app's own processes, not every process
# named claude, so a Claude Code typed into a Terminal shell is left alone; says how many it closed and which are still
# running. 0.2.0: the app is opened again by a separate helper that is not a child of this script, because closing
# Claude also closed this script when Claude had started it, and nothing opened the app again.)
# The assistant's server, its Chrome window, Terminal shells and every other program are not touched.
# Every session stays saved; open one again from the sidebar.

$ErrorActionPreference = 'Stop'
$packageId = 'pzs8sxrjxfjjc'
$appId = "Claude_$packageId!Claude"

function Select-ClaudeAppProcess {
    # Pick the Claude desktop app's own processes from rows with ProcessId, ParentProcessId, Name and ExecutablePath:
    # claude.exe run from the app's package folder, and any claude.exe started by one already picked. The Python side
    # (services/claude_restart.py select_app_pids) uses the same rule. Reads only; closes nothing.
    param([object[]]$Processes, [string]$PackageId)
    $named = @($Processes | Where-Object { $_.Name -eq 'claude.exe' })
    $picked = @{}
    foreach ($proc in $named) {
        if ([string]$proc.ExecutablePath -like "*\WindowsApps\Claude_*_$PackageId\*") { $picked[[int]$proc.ProcessId] = $true }
    }
    do {
        $added = $false
        foreach ($proc in $named) {
            if (-not $picked.ContainsKey([int]$proc.ProcessId) -and $picked.ContainsKey([int]$proc.ParentProcessId)) {
                $picked[[int]$proc.ProcessId] = $true
                $added = $true
            }
        }
    } while ($added)
    $named | Where-Object { $picked.ContainsKey([int]$_.ProcessId) }
}

$all = @(Get-CimInstance -ClassName Win32_Process -Filter "Name = 'claude.exe'")
$targets = @(Select-ClaudeAppProcess -Processes $all -PackageId $packageId)
if ($targets.Count -eq 0) {
    Write-Host 'Claude was not running, so nothing was closed. Opening it.'
    Start-Process explorer.exe "shell:AppsFolder\$appId"
    exit 0
}
$targetIds = @($targets | ForEach-Object { [int]$_.ProcessId })

# The helper waits until the picked processes are gone (at most 60 seconds), then opens the app. Win32_Process.Create
# starts it outside this script's process tree, so closing Claude cannot close it.
$idList = $targetIds -join ','
$helper = "powershell -NoProfile -WindowStyle Hidden -Command `"Wait-Process -Id $idList -Timeout 60 -ErrorAction SilentlyContinue; Start-Sleep -Seconds 2; Start-Process explorer.exe 'shell:AppsFolder\$appId'`""
$made = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $helper }
if ($made.ReturnValue -ne 0) {
    Write-Host "Could not start the helper that opens Claude again (code $($made.ReturnValue)). Nothing was closed."
    exit 1
}

Write-Host "Closing Claude ($($targetIds.Count) processes)... it opens again by itself in a few seconds."
# SilentlyContinue: one process that has already gone, or cannot be closed, must not stop the rest being closed.
Get-Process -Name claude -ErrorAction SilentlyContinue | Where-Object { $targetIds -contains $_.Id } | Stop-Process -Force -ErrorAction SilentlyContinue
# A slow exit takes a few seconds: wait for it (up to ten) before counting what is still running.
Wait-Process -Id $targetIds -Timeout 10 -ErrorAction SilentlyContinue
$left = @(Get-Process -Id $targetIds -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -eq 'claude' })
Write-Host "Closed $($targetIds.Count - $left.Count) of $($targetIds.Count) Claude processes."
if ($left.Count -gt 0) {
    Write-Host "Still running: $(($left | ForEach-Object { $_.Id }) -join ', ')."
    exit 1
}

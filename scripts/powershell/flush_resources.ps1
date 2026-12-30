# Purpose: list, or close, background programs and helpers to free memory, for Khadijah's Flush System Resources node.
# Owner: the owner. Version 0.5.0 (0.5.0: a run closes only the program copies the scan listed, by id and start time, -ProgramIds; 0.4.1: one function, Select-Helpers, makes the whole helper choice; 0.4.0: closes only the helpers the scan listed, by id and start time, never network, sound or extension helpers, -Deadline refused at the parameters; 0.3.0: names match exactly, never-close list, -Deadline; 0.2.0: writes a progress file after each step, and reports the name cache and the trim, CL-093). Date: 2026-11-14.
# Copied from FlushStaleProcesses.ps1, which lives in C:\Users\<you>\projects\flush-system-resources (the owner's own separate app; that file is left alone) and changed: it lists first, it
# skips every process id in -ProtectPids (her server and its children, her Chrome window's tree, every Claude
# process), it never closes a process named claude, it has no Claude sweep, and it writes its result as JSON to
# -OutFile so her server can read it back.
# -Mode scan: reads only, needs no Administrator rights. -Mode run: closes and trims, run elevated by her server.
# -Deadline: Unix seconds; a run started after it is refused at the parameters, so no line of it runs (a late Yes).
# -HelperIds: in run mode, the helpers the scan listed as id:start-time; no other helper is closed.
# -ProgramIds: in run mode, the program copies the scan listed as id:start-time; a copy started later is not closed.
# -ProgressFile: in run mode the same JSON is written after each finished step (steps_done), so the card can tick them.
param(
    [Parameter(Mandatory = $true)][ValidateSet('scan', 'run')][string]$Mode,
    [Parameter(Mandatory = $true)][string]$OutFile,
    [string]$Programs = '',
    [string]$ProtectPids = '',
    [string]$ProgressFile = '',
    [string]$HelperIds = '',
    [string]$ProgramIds = '',
    [ValidateScript({ $_ -le 0 -or [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() -le $_ })][long]$Deadline = 0
)

$ErrorActionPreference = 'SilentlyContinue'
$protect = @{}
foreach ($p in ($ProtectPids -split ',')) { if ($p.Trim()) { $protect[[int]$p.Trim()] = $true } }
$names = @(($Programs -split ',') | ForEach-Object { $_.Trim() } | Where-Object { $_ })
# The same never-close names as her server's NEVER_CLOSE, so neither side alone can close them.
$neverClose = @('claude', 'python', 'pythonw', 'node', 'powershell', 'pwsh', 'cmd', 'explorer', 'chrome', 'msedge', 'cowork-svc')
$listed = @{}
foreach ($h in ($HelperIds -split ',')) { if ($h.Trim()) { $listed[$h.Trim()] = $true } }
$programKeys = @{}
foreach ($k in ($ProgramIds -split ',')) { if ($k.Trim()) { $programKeys[$k.Trim()] = $true } }

function Get-FreeMb { [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024, 1) }

# The copies of one listed program. In run mode only the copies the scan listed (id and start time), so a copy
# started after the list was shown is never closed.
function Get-ProgramProcesses($name) {
    if ($neverClose -contains $name.ToLower()) { return }
    $found = @(Get-Process | Where-Object {
        $_.ProcessName -eq $name -and $neverClose -notcontains $_.ProcessName.ToLower() -and -not $protect.ContainsKey($_.Id)
    })
    if ($Mode -eq 'run') { $found = @($found | Where-Object { $key = $startKeys[[int]$_.Id]; $key -and $programKeys.ContainsKey($key) }) }
    $found
}

# A Chrome or Edge helper that may close: a utility or crash-report process, but never the network or sound
# service and never an extension (Claude in Chrome is one).
function Test-ClosableHelper([string]$CommandLine) {
    if ($CommandLine -like '*--extension-process*') { return $false }
    if ($CommandLine -like '*network.mojom.NetworkService*') { return $false }
    if ($CommandLine -like '*audio.mojom.AudioService*') { return $false }
    return ($CommandLine -like '*--type=utility*' -or $CommandLine -like '*--type=crashpad*')
}

# A helper's key: its id and start time, so a reused id never matches.
function Get-HelperKey($proc) {
    if (-not $proc.CreationDate) { return '' }
    '{0}:{1}' -f $proc.ProcessId, ([datetime]$proc.CreationDate).ToFileTimeUtc()
}

# Only the helpers whose key the scan listed.
function Select-ListedHelpers($procs, $keys) {
    @($procs | Where-Object { $key = Get-HelperKey $_; $key -and $keys.ContainsKey($key) })
}

# Every Chrome and Edge process, unfiltered. Only Select-Helpers may use this.
function Get-BrowserProcesses {
    Get-CimInstance Win32_Process -Filter "Name='chrome.exe' OR Name='msedge.exe'"
}

# The whole helper choice, in one place: not a protected id (her Chrome trees), a closable helper, and in run
# mode only the id:start-time pairs the scan listed. Nothing else chooses helpers.
function Select-Helpers($Mode, $Keys, $Procs) {
    $found = @($Procs | Where-Object { -not $protect.ContainsKey([int]$_.ProcessId) -and (Test-ClosableHelper $_.CommandLine) })
    if ($Mode -eq 'run') { $found = @(Select-ListedHelpers $found $Keys) }
    $found
}

# Every process's id:start-time key, read once, so a program copy is named exactly (reading the process table needs
# no Administrator rights). Only keys come out: nothing here chooses what closes.
function Get-StartKeys {
    $keys = @{}
    foreach ($proc in (Get-CimInstance Win32_Process)) { $key = Get-HelperKey $proc; if ($key) { $keys[[int]$proc.ProcessId] = $key } }
    $keys
}
$startKeys = @{}
if ($names.Count -gt 0) { $startKeys = Get-StartKeys }

$result = [ordered]@{ mode = $Mode; free_mb_before = (Get-FreeMb); programs = @(); helpers = @{ count = 0; mb = 0 }; steps_done = @() }

# Write the result so far to the progress file; a half-written file is ignored by her server, which reads it again.
function Save-Progress($stepKey) {
    if ($stepKey) { $script:result.steps_done += $stepKey }
    if ($ProgressFile -and $Mode -eq 'run') {
        $text = $script:result | ConvertTo-Json -Depth 5
        [System.IO.File]::WriteAllText($ProgressFile, $text, (New-Object System.Text.UTF8Encoding($false)))
    }
}

foreach ($n in $names) {
    $procs = @(Get-ProgramProcesses $n)
    if ($procs.Count -gt 0) {
        $mb = [math]::Round((($procs | Measure-Object WorkingSet64 -Sum).Sum) / 1MB, 1)
        $ids = @($procs | ForEach-Object { $startKeys[[int]$_.Id] } | Where-Object { $_ })
        $result.programs += [ordered]@{ name = $n; count = $procs.Count; mb = $mb; ids = $ids }
    }
}
$helpers = @(Select-Helpers $Mode $listed (Get-BrowserProcesses))
$result.helpers = [ordered]@{
    count = $helpers.Count
    mb    = [math]::Round((($helpers | Measure-Object WorkingSetSize -Sum).Sum) / 1MB, 1)
    ids   = @($helpers | ForEach-Object { Get-HelperKey $_ } | Where-Object { $_ })
}

if ($Mode -eq 'run') {
    $closed = @()
    foreach ($n in $names) {
        $procs = @(Get-ProgramProcesses $n)
        foreach ($proc in $procs) { Stop-Process -Id $proc.Id -Force }
        if ($procs.Count -gt 0) { $closed += [ordered]@{ name = $n; count = $procs.Count } }
    }
    $result.closed = $closed
    Save-Progress 'programs'

    $helperCount = 0
    foreach ($h in $helpers) { Stop-Process -Id $h.ProcessId -Force; $helperCount++ }
    $result.helpers_closed = $helperCount
    Save-Progress 'helpers'

    Clear-DnsClientCache
    ipconfig /flushdns | Out-Null
    $result.dns_cleared = $true
    Save-Progress 'dns'

    Add-Type -ErrorAction SilentlyContinue @"
using System;
using System.Runtime.InteropServices;
public class MemoryCleaner {
    [DllImport("psapi.dll")]
    public static extern int EmptyWorkingSet(IntPtr hwProc);
}
"@
    $trim = Get-Process | Where-Object {
        $_.SessionId -ne 0 -and -not $protect.ContainsKey($_.Id) -and
        $_.ProcessName -notmatch '^(explorer|dwm|csrss|lsass|services|smss|svchost|claude)$'
    }
    $trimmed = 0
    foreach ($proc in $trim) { [MemoryCleaner]::EmptyWorkingSet($proc.Handle) | Out-Null; $trimmed++ }
    $result.trimmed = $trimmed
    Save-Progress 'trim'

    Start-Sleep -Seconds 2
    $result.free_mb_after = (Get-FreeMb)
    Save-Progress ''
}

$json = $result | ConvertTo-Json -Depth 5
[System.IO.File]::WriteAllText($OutFile, $json, (New-Object System.Text.UTF8Encoding($false)))

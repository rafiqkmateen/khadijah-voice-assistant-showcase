# file_revert_watch.ps1
#
# A file integrity monitor (a tripwire) over this install's folder, lifted from the earlier app's
# file_revert_watch_17oct26.ps1 (CL-045). It exists to catch the "reverted after it was committed"
# pattern first seen on 17-OCT-26, when a file that had just been written and verified on disk went
# back to its pre-edit content within under a second. It does not explain WHY. It proves WHEN, with a
# hash either side.
#
# It logs one line per change -- timestamp to the millisecond, what happened, which file, its size and
# a SHA-256 of its content -- to <DataDir>\file_revert_watch_log.txt. When a file's content comes back
# to a hash it held earlier (not merely an unchanged re-save) it writes a !!! REVERT DETECTED !!! line,
# pops a Windows notification and beeps.
#
# Design (the standard tripwire shape, and the reason the earlier app's event-based version was
# replaced): a baseline of every file's hash kept ON DISK, and a census every $Interval seconds that
# compares what is there now against it. Nothing is queued, so nothing can be dropped. A revert is a
# file going back to older content and STAYING there, and that evidence is still on the disk when the
# next pass looks. Hashing only what moved keeps a pass cheap. The baseline on disk makes a restart
# safe: it says plainly what moved while the watcher was down.
#
# What it gives up, honestly: it notices a change up to one interval late, and a change made and
# undone entirely between two passes is invisible to it.
#
# Differences from the earlier script (CL-045): it watches this install only; its log and baseline live
# in data\tripwire; it skips the voice environment and the speech models; and it takes -Once (the start
# comparison, then exit), -Passes N (N census passes, then exit), -Interval and -Quiet (no notification
# or beep) so that tests can run it. start-assistant.bat opens it in its own console window titled
# "Khadijah File Watcher"; Stop closes that window.

param(
    [string]$WatchPath = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [string]$DataDir = '',
    [int]$Interval = 20,
    [int]$Passes = 0,
    [switch]$Once,
    [switch]$Quiet
)

$ErrorActionPreference = 'Continue'

if (-not $DataDir) { $DataDir = Join-Path $WatchPath 'data\tripwire' }
$watchPaths = @($WatchPath)
$logPath = Join-Path $DataDir 'file_revert_watch_log.txt'
$baselineFile = Join-Path $DataDir 'file_revert_baseline.json'

# How far back a reappearing hash still counts as a revert, and how many past hashes to keep per file
# so the baseline on disk cannot grow without limit.
$RevertWindowMinutes = 30
$HistoryPerFile = 12

# How often the "still alive" line is written, so a silent death is visible in the log itself.
$HeartbeatMinutes = 15

# Folders whose churn has nothing to do with a revert, or that git and the backup rule already cover.
# WhatsApp's auth_state and the debug Chrome profile rewrite constantly. The voice environment and the
# speech models are large and never edited by hand.
$skipFolders = '(?i)\\(backup|_backups|__pycache__|\.pytest_cache|\.ruff_cache|\.git|node_modules|auth_state|chrome-profile|jarvis_chrome_profile|logs|originals|\.venv|\.venv-voice|\.cache|\.claude|Missions|dist|build|whisper-models|tripwire|protected|tests|docs)\\'
# This script's own log and baseline are skipped by name as well as by folder: without that, every line
# it writes would be a change it has to log, for ever.
$skipFiles = '(?i)(file_revert_watch_log\.txt$|file_revert_baseline\.json$|\.(log|tmp|pyc|pyo|lnk)$|\.bak_)'

if (-not (Test-Path -LiteralPath $WatchPath)) {
    Write-Host "Watch path not found: $WatchPath"
    exit 1
}
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

$NotifyIcon = $null
if (-not $Quiet) {
    $null = Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    $NotifyIcon = New-Object System.Windows.Forms.NotifyIcon
    $NotifyIcon.Icon = [System.Drawing.SystemIcons]::Warning
    $NotifyIcon.Visible = $true
}

function Show-RevertAlert {
    param([string]$FilePath, [string]$SeenAt)
    if ($Quiet) { return }
    $name = Split-Path -Leaf $FilePath
    $NotifyIcon.BalloonTipIcon = 'Warning'
    $NotifyIcon.BalloonTipTitle = "Khadijah: a file reverted"
    $NotifyIcon.BalloonTipText = "$name just went back to content it had at $SeenAt. See file_revert_watch_log.txt."
    $NotifyIcon.ShowBalloonTip(15000)
    # A console beep too, in case the balloon is missed while away from the screen.
    [console]::beep(900, 300)
}

function Write-Log {
    param([string]$Text)
    try {
        Add-Content -LiteralPath $logPath -Value $Text -Encoding UTF8 -ErrorAction Stop
    } catch {
        Write-Host "could not write the log: $($_.Exception.Message)"
    }
}

function Get-Census {
    # One pass: every file under the watched roots that is not skipped, with its size and last-write
    # time. Deliberately NOT hashed here -- hashing happens only for the files that actually moved.
    #
    # The walk prunes as it goes rather than listing everything and filtering afterwards: a skipped
    # folder is never descended into at all.
    $map = @{}
    foreach ($root in $watchPaths) {
        $stack = New-Object System.Collections.Stack
        $stack.Push($root)
        while ($stack.Count -gt 0) {
            $dir = $stack.Pop()
            try {
                foreach ($d in [System.IO.Directory]::EnumerateDirectories($dir)) {
                    if (($d + '\') -match $skipFolders) { continue }
                    [void]$stack.Push($d)
                }
                foreach ($f in [System.IO.Directory]::EnumerateFiles($dir)) {
                    if ($f -match $skipFiles) { continue }
                    try {
                        $fi = New-Object System.IO.FileInfo -ArgumentList $f
                        $map[$f] = @{
                            size  = $fi.Length
                            write = $fi.LastWriteTimeUtc.ToString('o')
                        }
                    } catch {
                        # A file that vanished between being listed and being read is not an error:
                        # the next pass sees it as gone, which is exactly right.
                    }
                }
            } catch {
                Write-Log "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff') | census could not read $dir | $($_.Exception.Message)"
            }
        }
    }
    return $map
}

function Get-Sha256 {
    param([string]$Path)
    try {
        return (Get-FileHash -LiteralPath $Path -Algorithm SHA256 -ErrorAction Stop).Hash
    } catch {
        return "ERR: $($_.Exception.Message)"
    }
}

function Save-Baseline {
    param($State)
    try {
        $payload = @{
            saved = (Get-Date).ToString('o')
            files = $State
        }
        $tmp = "$baselineFile.writing"
        $payload | ConvertTo-Json -Depth 6 -Compress | Set-Content -LiteralPath $tmp -Encoding UTF8 -ErrorAction Stop
        Move-Item -LiteralPath $tmp -Destination $baselineFile -Force -ErrorAction Stop
    } catch {
        Write-Log "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff') | could not save the baseline | $($_.Exception.Message)"
    }
}

function Get-SavedBaseline {
    if (-not (Test-Path -LiteralPath $baselineFile)) { return $null }
    try {
        $raw = Get-Content -LiteralPath $baselineFile -Raw -Encoding UTF8 -ErrorAction Stop
        $obj = $raw | ConvertFrom-Json -ErrorAction Stop
        $state = @{}
        foreach ($p in $obj.files.PSObject.Properties) {
            $hist = New-Object System.Collections.ArrayList
            if ($p.Value.history) {
                foreach ($h in $p.Value.history) { [void]$hist.Add(@{ t = [string]$h.t; h = [string]$h.h }) }
            }
            $state[$p.Name] = @{
                hash    = [string]$p.Value.hash
                size    = $p.Value.size
                write   = [string]$p.Value.write
                history = $hist
            }
        }
        return @{ saved = [string]$obj.saved; files = $state }
    } catch {
        Write-Log "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff') | baseline unreadable, starting a fresh one | $($_.Exception.Message)"
        return $null
    }
}

# ---- state: path -> @{ hash; size; write; history = ArrayList of @{ t; h } } -----------------------

$state = @{}
$eventCount = 0
$revertCount = 0

function Add-History {
    param($Entry, [string]$Hash, [datetime]$When)
    if (-not $Entry.history) { $Entry.history = New-Object System.Collections.ArrayList }
    [void]$Entry.history.Add(@{ t = $When.ToString('o'); h = $Hash })
    while ($Entry.history.Count -gt $HistoryPerFile) { $Entry.history.RemoveAt(0) }
}

function Find-Revert {
    param($Entry, [string]$Hash, [datetime]$Now)
    # The revert signature: this content matches something OLDER than the immediately previous entry
    # -- it went away, and now it is back. Anything past the window no longer counts.
    if (-not $Entry.history) { return $null }
    $cutoff = $Now.AddMinutes(-$RevertWindowMinutes)
    for ($i = 0; $i -lt $Entry.history.Count - 1; $i++) {
        $h = $Entry.history[$i]
        $t = [datetime]::MinValue
        if ([datetime]::TryParse($h.t, [ref]$t) -and $t -ge $cutoff -and $h.h -eq $Hash) { return $h.t }
    }
    return $null
}

$loaded = Get-SavedBaseline
$census = Get-Census
$now = Get-Date
$stamp = $now.ToString('yyyy-MM-dd HH:mm:ss.fff')

if ($loaded) {
    # Carry the saved baseline forward, then report anything that moved while this was not running.
    $state = $loaded.files
    Write-Log "$stamp | WATCHER STARTED (tripwire, census every $Interval s) on $($watchPaths -join ' + ') | baseline loaded: $($state.Count) files, saved $($loaded.saved)"
    $whileDown = 0
    foreach ($p in @($state.Keys)) {
        if (-not $census.ContainsKey($p)) {
            Write-Log "$stamp | Deleted while the watcher was down | $p | size=n/a | sha256=(file gone)"
            $state.Remove($p)
            $whileDown++
            $eventCount++
        }
    }
    foreach ($p in $census.Keys) {
        $c = $census[$p]
        if (-not $state.ContainsKey($p)) {
            $h = Get-Sha256 $p
            $e = @{ hash = $h; size = $c.size; write = $c.write; history = (New-Object System.Collections.ArrayList) }
            if ($h -notmatch '^ERR:') { Add-History -Entry $e -Hash $h -When $now }
            $state[$p] = $e
            Write-Log "$stamp | Created while the watcher was down | $p | size=$($c.size) | sha256=$h"
            $whileDown++
            $eventCount++
            continue
        }
        $e = $state[$p]
        if ($e.size -ne $c.size -or $e.write -ne $c.write) {
            $h = Get-Sha256 $p
            $e.size = $c.size
            $e.write = $c.write
            if ($h -notmatch '^ERR:' -and $h -ne $e.hash) {
                $seen = Find-Revert -Entry $e -Hash $h -Now $now
                Write-Log "$stamp | Changed while the watcher was down | $p | size=$($c.size) | sha256=$h"
                $whileDown++
                $eventCount++
                if ($seen) {
                    Write-Log "$stamp | !!! REVERT DETECTED !!! (while the watcher was down) | $p | back to the hash it had at $seen"
                    $revertCount++
                    Show-RevertAlert -FilePath $p -SeenAt $seen
                }
                $e.hash = $h
                Add-History -Entry $e -Hash $h -When $now
            } elseif ($h -match '^ERR:') {
                Write-Log "$stamp | Changed while the watcher was down | $p | size=$($c.size) | sha256=$h"
                $whileDown++
                $eventCount++
            }
        }
    }
    Write-Log "$stamp | while the watcher was down: $whileDown change(s)"
    Write-Host "Baseline loaded ($($state.Count) files). Changes while it was down: $whileDown."
} else {
    # No baseline on disk: this is the first run, so there is nothing to compare against yet.
    foreach ($p in $census.Keys) {
        $c = $census[$p]
        $h = Get-Sha256 $p
        $e = @{ hash = $h; size = $c.size; write = $c.write; history = (New-Object System.Collections.ArrayList) }
        Add-History -Entry $e -Hash $h -When $now
        $state[$p] = $e
    }
    Write-Log "$stamp | WATCHER STARTED (tripwire, census every $Interval s) on $($watchPaths -join ' + ') | first baseline: $($state.Count) files"
    Write-Host "First baseline taken: $($state.Count) files."
}

Save-Baseline -State $state

if ($Once) { exit 0 }

Write-Host "Watching by census every $Interval seconds:"
foreach ($p in $watchPaths) { Write-Host "  $p" }
Write-Host "Log:      $logPath"
Write-Host "Baseline: $baselineFile"
Write-Host "Everything is watched except backups, git, caches, node_modules, the voice environment, speech models, WhatsApp's auth_state, the Chrome profile, logs, the protected history copy, tests, docs, and this script's own two files."
Write-Host "A revert pops a Windows notification and a beep as well as a log line."
Write-Host "Leave this running. Close this window or press Ctrl+C to stop."

$lastHeartbeat = Get-Date
$passesDone = 0

while ($true) {
    if ($Passes -gt 0 -and $passesDone -ge $Passes) { break }
    Start-Sleep -Seconds $Interval
    $passesDone++

    $census = Get-Census
    $now = Get-Date
    $stamp = $now.ToString('yyyy-MM-dd HH:mm:ss.fff')
    $changed = $false

    # Gone: in the baseline, not on disk any more.
    foreach ($p in @($state.Keys)) {
        if (-not $census.ContainsKey($p)) {
            Write-Log "$stamp | Deleted | $p | size=n/a | sha256=(file gone)"
            $state.Remove($p)
            $eventCount++
            $changed = $true
        }
    }

    # New or moved: hash only the files whose size or last-write time changed, so a quiet pass costs
    # nothing beyond the walk itself.
    foreach ($p in $census.Keys) {
        $c = $census[$p]

        if (-not $state.ContainsKey($p)) {
            $h = Get-Sha256 $p
            $e = @{ hash = $h; size = $c.size; write = $c.write; history = (New-Object System.Collections.ArrayList) }
            if ($h -notmatch '^ERR:') { Add-History -Entry $e -Hash $h -When $now }
            $state[$p] = $e
            Write-Log "$stamp | Created | $p | size=$($c.size) | sha256=$h"
            $eventCount++
            $changed = $true
            continue
        }

        $e = $state[$p]
        if ($e.size -eq $c.size -and $e.write -eq $c.write) { continue }

        $h = Get-Sha256 $p
        $e.size = $c.size
        $e.write = $c.write
        $changed = $true

        if ($h -match '^ERR:') {
            Write-Log "$stamp | Changed | $p | size=$($c.size) | sha256=$h"
            $eventCount++
            continue
        }

        # An unchanged re-save is not a content change: the file was touched, the content is the same.
        if ($h -eq $e.hash) { continue }

        Write-Log "$stamp | Changed | $p | size=$($c.size) | sha256=$h"
        $eventCount++

        $seen = Find-Revert -Entry $e -Hash $h -Now $now
        if ($seen) {
            Write-Log "$stamp | !!! REVERT DETECTED !!! | $p | back to the hash it had at $seen"
            $revertCount++
            Show-RevertAlert -FilePath $p -SeenAt $seen
        }

        $e.hash = $h
        Add-History -Entry $e -Hash $h -When $now
    }

    if ($changed) { Save-Baseline -State $state }

    # The heartbeat exists so a silent death is never silent again: if the log shows heartbeats and no
    # file lines while files are plainly being edited, the census is the thing to look at, not the disk.
    if (($now - $lastHeartbeat).TotalMinutes -ge $HeartbeatMinutes) {
        Write-Log "$stamp | watcher alive | files watched: $($census.Count) | changes logged: $eventCount | reverts: $revertCount"
        $lastHeartbeat = $now
    }
}

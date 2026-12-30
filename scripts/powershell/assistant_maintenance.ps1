# assistant_maintenance.ps1 -- the housekeeping job for the project: it thins the per-file safety copies.
#
# The package has no backup job. If you keep dated backup zips of the folder in -ZipFolder, the
# thinning below can run; without one from the last -ZipMaxAgeDays days it thins nothing.
#
# This script makes no zip, copies nothing elsewhere, pauses nothing and writes no backup status.
#
# It does these things, in this order, and the order matters:
#   1. Thins the per-file backups to the standing rule -- current version plus the newest three -- both the
#      underscore-style copies in backup\ and frontend\backup and the hyphen-style copies (Handover.md.bak-20261117e).
#      Only when there is a dated zip (<name>_YYYYMMDD_HHMM.zip, the name in small letters) no older than
#      -ZipMaxAgeDays (2) days in -ZipFolder: the copies it retires are then inside a recent backup. With -SkipTidy,
#      or with no such zip, nothing is thinned. Only whole dated zips count: a .broken or .partial file never does.
#   2. Only with -IncludeScreenshots: sends the Pictures\Screenshots folder to the Recycle Bin as one item
#      (after a size check). Off by default: the Storage cleaner already offers the Screenshots folder.
#
# The copies in backup\ and frontend\backup are NOT in such a zip (folders named backup are left out, as
# they only hold older copies): a copy retired from there goes to the Recycle Bin, and git holds the history. The
# standing rule (CLAUDE.md, Guide sections 10, 17 and 24) is that older backups are deleted outright and never zipped
# individually -- and backups of a file that no longer exists under that name go too.
#
# Every removal goes to the Recycle Bin, so any wrong call is undoable. Nothing here is ever deleted for good.
#
# <name> is "Assistant", or the name your own folder chose for this program (its key-store.json); -ZipFolder
# is then backups\<name> in your user folder. A chosen name that cannot be read ends the run with code 1 and
# nothing done, so one program is never thinned against another's zips.
#
# Only one run at a time (the named lock Global\<name>Backup). A second run prints
# "ANOTHER BACKUP IS RUNNING: nothing done", touches nothing, and ends with code 2.
#
# Run it:
#   powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Users\<you>\projects\assistant\scripts\powershell\assistant_maintenance.ps1"
#
# See what it would do and change nothing, add:  -WhatIf
# It never touches the earlier app's folders or its backups.
#
# It writes what it did to logs\results_maintenance.txt and prints the same thing on screen.
# -SkipTidy is still accepted; with it this script does nothing.

param(
    [int]$Keep = 3,                                                  # per-file .bak copies kept
    [string]$ZipFolder = '',                                         # empty: backups\<name> in your user folder
    [int]$ZipMaxAgeDays = 2,                                         # thin only when a dated zip there is no older than this
    [switch]$SkipTidy,
    [switch]$IncludeScreenshots,
    [string]$ScreenshotFolder = "$env:USERPROFILE\Pictures\Screenshots",
    [string]$LogFile = '',                                           # empty: logs\results_maintenance.txt (tests pass a temporary file)
    [string]$ProjectRoot = '',                                       # empty: this project. Tests only: a temporary copy to thin
    [string]$RecycleStandIn = '',                                    # empty: the real Recycle Bin. Tests only: a text file that
                                                                     # is given the paths instead, and nothing is removed at all
    [switch]$WhatIf
)

$ErrorActionPreference = 'Stop'

if ($ProjectRoot) {
    $root = [System.IO.Path]::GetFullPath($ProjectRoot).TrimEnd('\')
} else {
    $root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
}

function Get-ProgramName([string]$Folder) {
    # "Assistant" with no personal folder switch. With one, the program's own rule (util\personal.py) says which
    # name your folder chose; '' when that cannot be read.
    if (-not (Test-Path -LiteralPath (Join-Path $Folder 'config\personal.json'))) { return 'Assistant' }
    $program = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
    $ask = "import importlib.util as u, sys; s = u.spec_from_file_location('personal', sys.argv[1]); " +
           "m = u.module_from_spec(s); s.loader.exec_module(m); print(m.chosen_store(sys.argv[2]))"
    try {
        $found = & (Join-Path $program '.venv\Scripts\python.exe') -I -B -c $ask (Join-Path $program 'util\personal.py') $Folder
        if ($LASTEXITCODE -ne 0) { return '' }
    } catch { return '' }
    $found = "$found".Trim()
    if ($found -notmatch '^[A-Za-z0-9][A-Za-z0-9 -]{0,39}$') { return '' }  # it goes into a path and a lock name
    return $found
}

$name = Get-ProgramName $root
if (-not $name) {
    Write-Host "THE PROGRAM'S NAME COULD NOT BE READ from your folder (key-store.json): nothing done"
    exit 1
}
$prefix = $name.ToLowerInvariant()
if (-not $ZipFolder) { $ZipFolder = "$env:USERPROFILE\backups\$name" }

# One backup at a time. Checked before anything is written, so a second run touches nothing at all.
$backupLock = New-Object System.Threading.Mutex($false, "Global\${name}Backup")
$haveLock = $false
try { $haveLock = $backupLock.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $haveLock = $true }  # a run that died left it
if (-not $haveLock) {
    Write-Host 'ANOTHER BACKUP IS RUNNING: nothing done'
    $backupLock.Dispose()
    exit 2
}
function Exit-Run([int]$Code) {
    # Let go of the lock, then end with $Code.
    try { $script:backupLock.ReleaseMutex() } catch { }
    $script:backupLock.Dispose()
    exit $Code
}

Add-Type -AssemblyName Microsoft.VisualBasic

if ($LogFile) {
    $log = $LogFile
    $logDir = Split-Path -Parent $log
} else {
    $logDir = Join-Path $root 'logs'
    $log = Join-Path $logDir 'results_maintenance.txt'
}
if ($logDir -and -not (Test-Path -LiteralPath $logDir)) { New-Item -ItemType Directory -Path $logDir | Out-Null }

$lines = @()
function Say($t) { $script:lines += $t; Write-Host $t }
function Recycle($path) {
    if ($RecycleStandIn) {
        Add-Content -LiteralPath $RecycleStandIn -Value $path -Encoding UTF8
        return
    }
    if ([System.IO.Directory]::Exists($path)) {
        [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory($path, 'OnlyErrorDialogs', 'SendToRecycleBin')
    } else {
        [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($path, 'OnlyErrorDialogs', 'SendToRecycleBin')
    }
}

Say ("$prefix maintenance   {0}{1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm'), $(if ($WhatIf) { '   [-WhatIf: nothing will be touched]' } else { '' }))
Say ("project: $root")

# Everything from here to the report runs inside one try, as a net for an error nobody planned for: the run then
# says so (RUN STOPPED PART-WAY), still writes its report and status file below, and fails. Each step also
# catches its own expected errors.
$runError = ''
try {
    # ---------------------------------------------------------------- 1. is there a recent backup zip?
    # A backup job names its zips <name>_YYYYMMDD_HHMM.zip (or _2, _3 for a second one in the same minute)
    # and sets a failed one aside as .broken, so the pattern is anchored at both ends.
    $zipPattern = '^' + [regex]::Escape($prefix) + '_\d{8}_\d{4}(_\d+)?\.zip$'
    $recentZip = $null
    if (Test-Path -LiteralPath $ZipFolder -PathType Container) {
        $cutoff = (Get-Date).AddDays(-$ZipMaxAgeDays)
        $recentZip = Get-ChildItem -LiteralPath $ZipFolder -File |
            Where-Object { $_.Name -match $zipPattern -and $_.LastWriteTime -ge $cutoff } |
            Sort-Object LastWriteTime -Descending | Select-Object -First 1
    }

    # ---------------------------------------------------------------- 2. thin the per-file backups
    $binned = 0; $freed = 0; $failed = 0; $orphans = 0
    if ($SkipTidy) {
        Say ''
        Say 'thinning skipped (-SkipTidy)'
    } elseif (-not $recentZip) {
        # What thinning retires should be inside a recent zip first, so with none nothing is retired.
        Say ''
        Say ("thinning skipped: no backup zip from the last {0} days in {1}, so no per-file backup is retired" -f $ZipMaxAgeDays, $ZipFolder)
    } else {
        Say ''
        Say ("a recent backup zip is there: {0}" -f $recentZip.Name)
        Say "--- thinning backups, keeping the newest $Keep of each ---"
        $pairs = @(
            @{ Backups = Join-Path $root 'backup';          Live = $root },
            @{ Backups = Join-Path $root 'frontend\backup'; Live = Join-Path $root 'frontend' }
        )
        # Which originals still exist. A backup in backup\ is stored FLAT, so its name alone does not say which
        # folder it came from -- cards.js.bak_... could be frontend\cards.js, and services_chat.py.bak_... is
        # services\chat.py. Looking in one folder got this wrong and called live files orphans, so instead we
        # collect every filename in the whole project once and ask whether the name exists ANYWHERE. Getting this
        # wrong in the safe direction just keeps a few extra backups; getting it wrong the other way deletes the
        # backups of a file in daily use.
        $liveNames = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
        $liveJoined = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
        $skipScan = @('.git', 'node_modules', '.venv', '.cache', '__pycache__', 'backup', '_backups')
        # The project itself, plus the two folders outside it whose files are also backed up in here
        $scanRoots = @($root)  # this project only: the earlier app's folders are never scanned
        foreach ($sr in $scanRoots) {
            if (-not (Test-Path -LiteralPath $sr)) { continue }
            $scan = New-Object System.Collections.Stack
            $scan.Push($sr)
            while ($scan.Count -gt 0) {
                $d = $scan.Pop()
                foreach ($sub in [System.IO.Directory]::EnumerateDirectories($d)) {
                    if ($skipScan -contains ([System.IO.Path]::GetFileName($sub))) { continue }
                    $scan.Push($sub)
                }
                foreach ($f in [System.IO.Directory]::EnumerateFiles($d)) {
                    [void]$liveNames.Add([System.IO.Path]::GetFileName($f))
                    # Build the name a flat backup of this file would carry: its path below the root with the
                    # separators turned into underscores (services\chat.py -> services_chat.py). Matching the
                    # whole string is exact, where splitting a name on underscores is a guess that breaks on
                    # any filename containing one (docs\the owner_Pricing.md).
                    if ($f.StartsWith($sr, [StringComparison]::OrdinalIgnoreCase)) {
                        [void]$liveJoined.Add(($f.Substring($sr.Length).TrimStart('\') -replace '\\', '_'))
                    }
                }
            }
        }
        Say ("  (checked {0} filenames to tell a dead backup from a live one)" -f $liveNames.Count)

        foreach ($pair in $pairs) {
            $dir = $pair.Backups
            Say ''
            if (-not (Test-Path -LiteralPath $dir)) { Say ("$dir  --  not there, skipped"); continue }
            Say $dir

            $baks = Get-ChildItem -LiteralPath $dir -File | Where-Object { $_.Name -match '\.bak[_.]' }
            if (-not $baks) { Say '  nothing to do'; continue }

            foreach ($g in ($baks | Group-Object { $_.Name -replace '\.bak[_.].*$', '' })) {
                # Alive if a file of that exact name exists anywhere scanned, or if the name matches the
                # underscore-joined path of a real file, or if it is the same name with a leading dot
                # (gitignore.bak_... is .gitignore).
                $base = $g.Name
                $alive = $liveNames.Contains($base) -or $liveJoined.Contains($base) -or $liveNames.Contains('.' + $base)

                $sorted = $g.Group | Sort-Object LastWriteTime -Descending
                if ($alive) {
                    $dropThese = $sorted | Select-Object -Skip $Keep
                    Say ("  {0}  --  {1} backups, keeping {2}" -f $base, $g.Count, [Math]::Min($Keep, $g.Count))
                } else {
                    $dropThese = $sorted
                    $orphans++
                    Say ("  {0}  --  {1} backups, and no file by that name any more, so all of them go" -f $base, $g.Count)
                }

                foreach ($f in $dropThese) {
                    if ($WhatIf) { Say ("      would recycle  {0}   {1:N0}" -f $f.Name, $f.Length); continue }
                    try {
                        $sz = $f.Length
                        Recycle $f.FullName
                        $binned++; $freed += $sz
                        Say ("      recycled  {0}   {1:N0}" -f $f.Name, $sz)
                    } catch {
                        $failed++
                        Say ("      FAILED    {0}  --  {1}" -f $f.Name, $_.Exception.Message)
                    }
                }
            }
        }

        # Safety copies made beside the file itself, named like Handover.md.bak-20261117e (the date, then a letter for
        # each copy that day). The standing rule: keep each file's current version plus its newest $Keep copies. They are
        # grouped by folder and file name, and "newest" is the file time (a copy keeps the time of the version it saved),
        # with the name as the tie-break when two times are equal. The name alone is not used: names come in more than
        # one style (Handover.md.bak-20261117e, last.json.bak-2026-11-16-1500) and do not sort into time order.
        # There is no "no original left" rule here: the newest $Keep always stay. Older ones go to the Recycle Bin.
        # Never looked into: protected\ (the owner's own), the environments, node_modules, .git, the speech models, the
        # backup folders, logs, data and .claude. Links to other folders are not followed.
        $neverTouch = @('protected', 'node_modules', '.git', 'whisper-models', 'backup', 'logs', 'data', '.claude')
        Say ''
        Say "--- safety copies named like Handover.md.bak-20261117e, keeping the newest $Keep of each ---"
        $hyphenCopies = New-Object System.Collections.Generic.List[System.IO.FileInfo]
        $walk = New-Object System.Collections.Stack
        $walk.Push($root)
        while ($walk.Count -gt 0) {
            $d = $walk.Pop()
            foreach ($sub in [System.IO.Directory]::EnumerateDirectories($d)) {
                $leaf = [System.IO.Path]::GetFileName($sub)
                if ($neverTouch -contains $leaf -or $leaf -like '.venv*') { continue }
                if ((New-Object System.IO.DirectoryInfo $sub).Attributes -band [System.IO.FileAttributes]::ReparsePoint) { continue }
                $walk.Push($sub)
            }
            foreach ($f in [System.IO.Directory]::EnumerateFiles($d)) {
                if ([System.IO.Path]::GetFileName($f) -match '\.bak-') { $hyphenCopies.Add((New-Object System.IO.FileInfo $f)) }
            }
        }
        if ($hyphenCopies.Count -eq 0) { Say '  nothing to do' }
        foreach ($g in ($hyphenCopies | Group-Object { $_.DirectoryName + '\' + ($_.Name -replace '\.bak-.*$', '') })) {
            $sorted = $g.Group | Sort-Object -Property @{ Expression = { $_.LastWriteTime }; Descending = $true }, @{ Expression = { $_.Name }; Descending = $true }
            $dropThese = @($sorted | Select-Object -Skip $Keep)
            if ($dropThese.Count -eq 0) { continue }
            Say ("  {0}  --  {1} copies, keeping {2}" -f $g.Name.Substring($root.Length).TrimStart('\'), $g.Count, $Keep)
            foreach ($f in $dropThese) {
                $rel = $f.FullName.Substring($root.Length).TrimStart('\')
                if ($WhatIf) { Say ("      would recycle  {0}   {1:N0}" -f $rel, $f.Length); continue }
                try {
                    $sz = $f.Length
                    Recycle $f.FullName
                    $binned++; $freed += $sz
                    Say ("      recycled  {0}   {1:N0}" -f $rel, $sz)
                } catch {
                    $failed++
                    Say ("      FAILED    {0}  --  {1}" -f $rel, $_.Exception.Message)
                }
            }
        }
    }

    # ---------------------------------------------------------------- 4. screenshots folder
    # Windows saves every screenshot to Pictures\Screenshots and never clears them. The whole folder goes to the
    # Recycle Bin as ONE item, and the folder is made again empty afterwards. Nothing inside is opened or sorted.
    # Recycle Bin only, never permanent. Windows deletes an item permanently, without asking, when it is larger than
    # the Recycle Bin's capacity for that drive (or when the drive is set to "delete immediately"), so the size is
    # checked first and the folder is left exactly as it is if there is any doubt.
    $shotsBinned = 0; $shotsFreed = 0; $shotsFailed = 0
    if (-not $IncludeScreenshots) {
        Say ''
        Say 'screenshots left alone (add -IncludeScreenshots to send them to the Recycle Bin)'
    } else {
        Say ''
        Say "--- screenshots folder $ScreenshotFolder ---"
        $full = ''
        if (-not [string]::IsNullOrWhiteSpace($ScreenshotFolder)) { $full = [System.IO.Path]::GetFullPath($ScreenshotFolder).TrimEnd('\') }
        if ([string]::IsNullOrWhiteSpace($full)) {
            Say '  no folder given, skipped'
        } elseif ((Split-Path -Leaf $full) -ine 'Screenshots') {
            Say "  REFUSED -- the folder is not called Screenshots: $full"
            $shotsFailed = 1
        } elseif (-not (Test-Path -LiteralPath $full -PathType Container)) {
            Say '  folder not there, skipped'
        } elseif ((Get-Item -LiteralPath $full).Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
            Say "  REFUSED -- the folder is a link to somewhere else: $full"
            $shotsFailed = 1
        } else {
            # 1. How big is it?
            $sz = 0L; $count = 0
            $sizeErr = ''
            try {
                foreach ($f in [System.IO.Directory]::EnumerateFiles($full, '*', [System.IO.SearchOption]::AllDirectories)) {
                    $sz += (New-Object System.IO.FileInfo $f).Length; $count++
                }
            } catch { $sizeErr = $_.Exception.Message }
            Say ("  {0:N0} file(s), {1:N1} MB" -f $count, ($sz / 1MB))

            # 2. What can the Recycle Bin hold on that drive?
            $go = $false; $why = ''
            if ($count -eq 0 -and -not $sizeErr) { Say '  already empty, nothing to do' } else {
            try {
                if ($sizeErr) { throw "the folder could not be measured ($sizeErr)" }
                $letter = (Split-Path -Qualifier ([System.IO.Path]::GetFullPath($full)))
                $vol = Get-CimInstance -ClassName Win32_Volume -Filter ("DriveLetter='{0}'" -f $letter)
                if (-not $vol) { throw "no volume found for $letter" }
                $guid = [regex]::Match($vol.DeviceID, '\{[0-9A-Fa-f\-]+\}').Value.ToUpper()
                $key = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\BitBucket\Volume\$guid"
                if (-not (Test-Path -LiteralPath $key)) { throw "no Recycle Bin setting recorded for $letter ($guid)" }
                $props = Get-ItemProperty -LiteralPath $key
                $nuke = $props.NukeOnDelete
                $capMB = $props.MaxCapacity
                if ($nuke -eq 1) { $why = "the Recycle Bin on $letter is set to delete immediately, so it would be permanent" }
                elseif ($null -eq $capMB) { $why = "the Recycle Bin size for $letter could not be read" }
                else {
                    Say ("  Recycle Bin on {0} holds up to {1:N0} MB" -f $letter, $capMB)
                    if (($sz / 1MB) -ge ($capMB * 0.9)) { $why = ("the folder ({0:N1} MB) is not safely under the Recycle Bin limit ({1:N0} MB), so Windows would delete it permanently" -f ($sz / 1MB), $capMB) }
                    else { $go = $true }
                }
            } catch { $why = "could not check the Recycle Bin: $($_.Exception.Message)" }

            # 3. Only when the check passed
            if (-not $go) {
                $shotsFailed = 1
                Say "  NOT TOUCHED -- $why."
                Say '  The folder was left exactly as it was.'
            } elseif ($WhatIf) {
                Say ("  would send the whole folder to the Recycle Bin ({0:N0} files, {1:N1} MB)" -f $count, ($sz / 1MB))
            } else {
                try {
                    Recycle $full  # the whole folder, to the Recycle Bin (SendToRecycleBin)
                    $shotsBinned = $count; $shotsFreed = $sz
                    if (-not (Test-Path -LiteralPath $full)) { New-Item -ItemType Directory -Path $full | Out-Null }
                    Say ("  recycled the folder: {0:N0} file(s), {1:N1} MB. An empty folder is back in its place." -f $count, ($sz / 1MB))
                } catch {
                    $shotsFailed = 1
                    Say ("  FAILED  --  {0}" -f $_.Exception.Message)
                }
            }
            }
        }
    }
} catch {
    $runError = "RUN STOPPED PART-WAY BY AN UNEXPECTED ERROR: $($_.Exception.Message)"
    Say ''
    Say $runError
}

Say ''
Say ("backups recycled {0}   failed {1}   freed {2:N1} KB   files with no original left: {3}   screenshot files recycled {4}   screenshot folder problems {5}" -f $binned, $failed, ($freed / 1KB), $orphans, $shotsBinned, $shotsFailed)
if ($WhatIf) { Say 'Nothing was touched. Run it again without -WhatIf to do it.' }
if ($runError) {
    Say 'DONE, BUT THE RUN STOPPED PART-WAY -- see the RUN STOPPED line above; nothing after that point was done'
} else {
    Say 'DONE'
}

$lines | Set-Content -LiteralPath $log -Encoding UTF8
Write-Host ''
Write-Host "written to $log"
# A run that stopped on an error nobody planned for exits 1, so a scheduled run shows a failed run, not a clean one.
if ($runError) { Exit-Run 1 }
Exit-Run 0

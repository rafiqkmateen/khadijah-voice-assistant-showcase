# uninstall_khadijah.ps1 -- takes Khadijah off this laptop, in the safe order.
#   1. Stops her, if she is running (her own stop command, the same one the stop button uses).
#   2. Only with -RemoveFolder: checks that a whole zip of her exists that is newer than her newest changed file. It makes
#      no zip itself, and nothing on this laptop makes one any more (the shared backup job is retired, CL-390).
#      Make one by hand first, with her stopped, and name it khadijah_YYYYMMDD_HHMM.zip.
#      The Veeam backup never counts here: it drops its old copies, so it cannot be the only one left.
#   3. Removes everything she put outside her folder: the two Windows scheduled tasks (the health check and the
#      daily backup, also under its old name "Khadijah weekly backup"), the session-start hook and the Desktop shortcut (uninstall_scheduled_tools.ps1).
#   4. Only if you add -RemoveFolder: asks Windows to put her whole project folder in the Recycle Bin after you type the
#      word REMOVE. Without -RemoveFolder her folder stays exactly where it is.
# Step 2 looks at her newest zip in -ZipFolder (default C:\Users\you\backups\Khadijah). A newer file does not count in
# what her zips leave out (whisper-models, backup, _backups, logs, .claude, Missions, network-doctor, node_modules, .venv, .venv-voice,
# __pycache__, .cache, and .zip, .pyc and .tmp files). But if her Missions folder holds any file it refuses: footage
# there may be the only copy, so move that folder away first. Only zips named like hers count
# (khadijah_YYYYMMDD_HHMM.zip, or with _2, _3); a zip with a time in the future does not count; the newest must open as
# a whole zip that holds her start-assistant.bat. If there is no such zip, the zip is not newer, or a file has a time in the
# future, it stops: no task and nothing of her folder was removed (she was already stopped). The check is made again after the word REMOVE, just before the folder goes, so a file saved while it waited
# for the word is caught. Like the other checks, it does not follow folder links (CL-249, the owner's decision, 2026-11-18).
# It never touches her zips in C:\Users\you\backups\Khadijah or on drive Z, and it refuses any folder that does not hold start-assistant.bat.
# With no switch it only lists what it would do and changes nothing. Add -Go to do steps 1 to 3.
#   List only:            powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Users\you\projects\khadijah\scripts\powershell\uninstall_khadijah.ps1"
#   Remove her tasks:     ... -Go
#   Remove everything:    ... -Go -RemoveFolder
# Before her folder goes, the Recycle Bin of the drive it is on is looked at three times: before she is stopped, after
# step 3, and after the word REMOVE. The run refuses if that bin is set to delete at once, is too small or too full, is
# limited by a Windows rule, or cannot be read; if nobody is signed in at the screen; or if her folder cannot be
# measured whole or holds a full path of 260 characters or more. It also refuses if a program still runs from her folder
# (looked for before and after the word). A refusal at the first look, or a missing script of step 3, leaves her
# running. If Windows itself asks whether to delete for good, answer No: her folder then stays and the run says so.
# -ZipFolder <folder>: where her zips are, for the zip check (default C:\Users\you\backups\Khadijah). Another folder
# is refused unless -ProjectRoot lies inside the Windows temp folder, as a made-up one does, so her real folder is always
# checked against her real zips. A switch or word it does not know is refused before anything else is done.
# Switches for testing only: -ProjectRoot <folder>, -ConfirmWord <word>, -SkipStop, -SkipTasks.
# -ProjectRoot is made one full path at the start; a folder that does not exist is refused.

param(
    [switch]$Go,
    [switch]$RemoveFolder,
    [string]$ZipFolder = 'C:\Users\you\backups\Khadijah',
    [string]$ProjectRoot = '',
    [string]$ConfirmWord = '',
    [switch]$SkipStop,
    [switch]$SkipTasks
)

$ErrorActionPreference = 'Stop'
# PowerShell puts what it does not know in $args without a word, a retired switch too.
if ($args.Count -gt 0) {
    Write-Host "REFUSED: this script does not know '$($args -join ' ')'. Nothing was changed."
    exit 1
}
if (-not $ProjectRoot) { $ProjectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot) }
if (-not (Test-Path -LiteralPath $ProjectRoot -PathType Container)) {
    Write-Host "REFUSED: there is no folder $ProjectRoot. Nothing was changed."
    exit 1
}
# One full path for every look and for the delete, whatever folder this run stands in later.
$ProjectRoot = [IO.Path]::GetFullPath((Resolve-Path -LiteralPath $ProjectRoot).ProviderPath)
$marker = Join-Path $ProjectRoot 'start-assistant.bat'
$tools = Join-Path $PSScriptRoot 'uninstall_scheduled_tools.ps1'

function Get-FolderBytes([string]$path) {
    # Bytes and files of the folder, and the first path that spoils the measure: one that cannot be read, or whose
    # full name has 260 characters or more, which is too long for the Recycle Bin.
    $measure = @{ Bytes = [int64]0; Files = 0; Bad = '' }
    $unread = @()
    Get-ChildItem -LiteralPath $path -Recurse -Force -ErrorAction SilentlyContinue -ErrorVariable unread |
        ForEach-Object {
            if ($_.FullName.Length -ge 260 -and -not $measure.Bad) { $measure.Bad = $_.FullName }
            if (-not $_.PSIsContainer) { $measure.Bytes += $_.Length; $measure.Files++ }
        }
    if (@($unread).Count -gt 0 -and -not $measure.Bad) {
        $measure.Bad = [string]$unread[0].TargetObject
        if (-not $measure.Bad) { $measure.Bad = [string]$unread[0] }
    }
    return $measure
}

function Read-BinSetting([string]$key, [string]$name) {
    if (-not (Test-Path -LiteralPath $key)) { return $null }
    return (Get-ItemProperty -LiteralPath $key).$name
}

function Add-BinQuestion {
    # Only makes the question known to PowerShell; asks nothing.
    if (-not ('KhadijahBin' -as [type])) {
        Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
public static class KhadijahBin {
    [StructLayout(LayoutKind.Sequential)] public struct Info { public int cbSize; public long i64Size; public long i64NumItems; }
    [DllImport("shell32.dll", CharSet = CharSet.Unicode)] public static extern int SHQueryRecycleBinW(string root, ref Info info);
}
'@
    }
}

function Get-BinUsedBytes([string]$root) {
    # Asks Windows how much is in the bin of one drive. Reads only.
    Add-BinQuestion
    $info = New-Object KhadijahBin+Info
    $info.cbSize = [Runtime.InteropServices.Marshal]::SizeOf([type][KhadijahBin+Info])
    if ([KhadijahBin]::SHQueryRecycleBinW($root, [ref]$info) -ne 0) { throw 'Windows did not say how full it is' }
    return [int64]$info.i64Size
}

function Get-BinFacts([string]$path) {
    # The bin of the drive the folder is on, never another drive's. Reads only.
    $facts = @{ Drive = ''; Interactive = [Environment]::UserInteractive; Unread = '' }
    try {
        for ($d = Get-Item -LiteralPath $path -Force; $d; $d = $d.Parent) {
            if ($d.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "$($d.FullName) is a link to another place" }
            $top = $d.FullName
        }
        if ($top -notmatch '^[A-Za-z]:\\$') { throw "$top is not a drive of this laptop" }
        $facts.Drive = $top.Substring(0, 2).ToUpper()
        $vol = @(Get-CimInstance -ClassName Win32_Volume -Filter ("DriveLetter='{0}'" -f $facts.Drive))
        if ($vol.Count -ne 1 -or $vol[0].DriveType -ne 3) { throw "$($facts.Drive) is not a fixed drive of this laptop" }
        $guid = [regex]::Match([string]$vol[0].DeviceID, '\{[0-9A-Fa-f-]{36}\}').Value
        if (-not $guid) { throw "Windows gave no name for $($facts.Drive)" }
        $win = 'Software\Microsoft\Windows\CurrentVersion'
        $rules = @("HKCU:\$win\Policies\Explorer", "HKLM:\$win\Policies\Explorer")
        $facts.NoRecycle = @($rules | Where-Object { Read-BinSetting $_ 'NoRecycleFiles' }).Count
        $facts.SizeRule = @($rules | Where-Object { $null -ne (Read-BinSetting $_ 'RecycleBinSize') }).Count
        $facts.Nuke = Read-BinSetting "HKCU:\$win\Explorer\BitBucket\Volume\$guid" 'NukeOnDelete'
        $facts.LimitMB = Read-BinSetting "HKCU:\$win\Explorer\BitBucket\Volume\$guid" 'MaxCapacity'
        $facts.Used = Get-BinUsedBytes $top
    } catch { $facts.Unread = $_.Exception.Message }
    return $facts
}

function Get-BinRefusal([hashtable]$facts, [hashtable]$measure) {
    # 'fits' = go on; anything else is the sentence that says why not. Reads nothing.
    $unsure = "The Recycle Bin of her folder's drive could not be checked ({0}), so this run cannot tell whether Windows would delete her folder for good."
    $set = "In the Recycle Bin's Properties choose drive {0}, set a Custom size and press OK, then run this again."
    if ($null -eq $facts -or -not $facts.ContainsKey('Interactive')) { return ($unsure -f 'nothing was read') }
    if ($facts.Unread) { return ($unsure -f $facts.Unread) }
    if ($facts.Interactive -isnot [bool] -or -not $facts.Interactive) {
        return 'Nobody is signed in at the screen, and Windows then deletes a folder for good. Run this from a window on the laptop itself.'
    }
    if ($facts.NoRecycle -isnot [int] -or $facts.SizeRule -isnot [int]) { return ($unsure -f 'the Windows rules were not read') }
    if ($facts.NoRecycle -ne 0 -or $facts.SizeRule -ne 0) {
        return 'A Windows rule on this laptop limits the Recycle Bin or keeps deleted files out of it, so Windows could delete her folder for good.'
    }
    foreach ($number in $facts.Nuke, $facts.LimitMB, $facts.Used) {
        if ($number -isnot [int] -and $number -isnot [uint32] -and $number -isnot [int64]) {
            return ($unsure -f "no size or setting is recorded for drive $($facts.Drive)") + ' ' + ($set -f $facts.Drive)
        }
    }
    if ($facts.LimitMB -lt 1 -or $facts.Used -lt 0) {
        return ($unsure -f "no size or setting is recorded for drive $($facts.Drive)") + ' ' + ($set -f $facts.Drive)
    }
    if ($facts.Nuke -ne 0) {
        return "The Recycle Bin of drive $($facts.Drive) is set to delete at once, so Windows would delete her folder for good. In the Recycle Bin's Properties choose drive $($facts.Drive) and Custom size, then run this again."
    }
    if ($null -eq $measure -or $measure.Bad -or $measure.Bytes -isnot [int64] -or $measure.Bytes -lt 0) {
        $bad = if ($measure -and $measure.Bad) { $measure.Bad } else { 'nothing was measured' }
        return "Her folder could not be measured whole, or a name in it is too long for the Recycle Bin (the first: $bad), so this run cannot tell whether the Recycle Bin can hold it. Remove or shorten that path, then run this again."
    }
    $limit = [int64]$facts.LimitMB * 1MB
    $room = $limit * 0.9   # a margin
    if ($measure.Bytes -gt $room) {
        return ("On drive {0} the Recycle Bin can hold only {1:N1} GB. Her folder is {2:N1} GB and does not fit with room to spare, so Windows could delete it for good. Raise the bin's size in its Properties, then run this again." -f $facts.Drive, ($limit / 1GB), ($measure.Bytes / 1GB))
    }
    if ($facts.Used + $measure.Bytes -gt $room) {
        return ("On drive {0} the Recycle Bin can hold {1:N1} GB and already holds {2:N1} GB, so her folder ({3:N1} GB) does not fit with room to spare. Windows could delete the oldest things in the bin, or her folder, for good. Empty the bin or raise its size in its Properties, then run this again." -f $facts.Drive, ($limit / 1GB), ($facts.Used / 1GB), ($measure.Bytes / 1GB))
    }
    return 'fits'
}

function Assert-BinHoldsHer {
    # Her folder first and the bin last, so the bin's answer is the freshest. Only 'fits' goes on.
    $script:measured = Get-FolderBytes $ProjectRoot
    $why = [string](Get-BinRefusal (Get-BinFacts $ProjectRoot) $script:measured)
    if ($why -cne 'fits') { Stop-TheRun $why }
}

function Assert-NoneRunsFromHer {
    # Windows cannot take a folder away while a program runs from it.
    $rootFull = $ProjectRoot.TrimEnd('\') + '\'
    $running = Get-Process -ErrorAction SilentlyContinue | Where-Object {
        $_.Id -ne $PID -and $_.Path -and $_.Path.StartsWith($rootFull, [StringComparison]::OrdinalIgnoreCase) }
    if ($running) {
        $names = ($running | ForEach-Object { "$($_.ProcessName) ($($_.Id))" }) -join ', '
        Stop-TheRun "Still running from her folder: $names. Close them (or restart the laptop) and run this again."
    }
}

# What her zips leave out, so a newer file there does not count as a change (CL-249).
$zipSkipFolders = @('whisper-models', 'backup', '_backups', 'logs', '.claude', 'Missions',
    'network-doctor', 'node_modules', '.venv', '.venv-voice', '__pycache__', '.cache')
$zipSkipTypes = @('.zip', '.pyc', '.tmp')

$zipNameRule = '^khadijah_\d{8}_\d{4}(_\d+)?\.zip$'   # how her zips are named
$byHand = 'Make a whole zip of her folder by hand there, with her stopped, named khadijah_YYYYMMDD_HHMM.zip, then run this again. The Veeam backup does not count, because it drops its old copies.'
$stayed = 'No task and nothing of her folder was removed.'

function Get-NewestChangedFile([string]$root) {
    # Walks the folder, never going into a left-out folder (or a folder link), so the big ones are not read.
    $newest = $null
    $todo = New-Object System.Collections.Generic.Stack[string]
    $todo.Push($root)
    while ($todo.Count -gt 0) {
        $dir = $todo.Pop()
        foreach ($item in Get-ChildItem -LiteralPath $dir -Force -ErrorAction SilentlyContinue) {
            if ($item.PSIsContainer) {
                if ($zipSkipFolders -contains $item.Name) { continue }
                if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
                $todo.Push($item.FullName)
            } elseif ($zipSkipTypes -notcontains $item.Extension) {
                if ($null -eq $newest -or $item.LastWriteTimeUtc -gt $newest.LastWriteTimeUtc) {
                    $newest = $item
                }
            }
        }
    }
    return $newest
}

function Get-HerZips([string]$folder) {
    # Her zips in the folder (top level only), named the way hers are, newest first by file time.
    if (-not (Test-Path -LiteralPath $folder -PathType Container)) { return @() }
    return @(Get-ChildItem -LiteralPath $folder -File -Force -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match $zipNameRule } | Sort-Object LastWriteTimeUtc -Descending)
}

function Test-ZipOpens([string]$path) {
    # '' when the zip opens and holds her start file, else the reason. A zero-byte, garbage or half-written zip
    # has no readable index at its end, so it does not open.
    try {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [System.IO.Compression.ZipFile]::OpenRead($path)
        try { $held = @($zip.Entries | Where-Object { -not $_.FullName.EndsWith('/') } | ForEach-Object { $_.FullName }) } finally { $zip.Dispose() }
        if ($held.Count -lt 1) { return 'it holds no files' }
        # A zip made by hand can hold the wrong folder: her start file must be at its top, or one folder down.
        if (@($held | Where-Object { $_ -match '^([^/\\]+[/\\])?start-assistant\.bat$' }).Count -lt 1) { return 'her start-assistant.bat is not in it, so it is not her whole folder' }
        return ''
    } catch { return "it does not open: $($_.Exception.InnerException.Message)$($_.Exception.Message)" }
}

function Get-LoneFootage([string]$root) {
    # The first file in her Missions folder, or the first part of it that cannot be read; '' when it holds none.
    # Her zips leave that folder out, so a file in it may be the only copy.
    $missions = Join-Path $root 'Missions'
    if (-not (Test-Path -LiteralPath $missions)) { return '' }
    $unread = @()
    $files = @(Get-ChildItem -LiteralPath $missions -Recurse -Force -ErrorAction SilentlyContinue -ErrorVariable unread |
        Where-Object { -not $_.PSIsContainer })
    if ($files.Count -gt 0) { return $files[0].FullName }
    if (@($unread).Count -gt 0) { return "$missions, which cannot be read whole" }
    return ''
}

function Test-MadeUpFolder([string]$path) {
    # Only a folder inside the Windows temp folder is a made-up one, whatever was typed to get here.
    $temp = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\') + '\'
    $full = [IO.Path]::GetFullPath($path).TrimEnd('\') + '\'
    return ($full.Length -gt $temp.Length -and $full.StartsWith($temp, [StringComparison]::OrdinalIgnoreCase))
}

function Stop-TheRun([string]$why) {
    # Said on the normal output, so the whole sentence reaches the screen unbroken, then the run ends with code 1.
    Write-Host "REFUSED: $why $stayed"
    exit 1
}

function Assert-ZipNewerThanChanges {
    # Her newest zip must be a whole zip of hers, not dated in the future, and newer than her newest changed file.
    $lone = Get-LoneFootage $ProjectRoot
    if ($lone) {
        Stop-TheRun "Her Missions folder is not empty ($lone). The zip check does not look in it, so its footage may be the only copy. Move the Missions folder out of her folder first, then run this again."
    }
    $now = [DateTime]::UtcNow
    $all = Get-HerZips $ZipFolder
    $usable = @($all | Where-Object { $_.LastWriteTimeUtc -le $now })
    if ($usable.Count -eq 0) {
        $ahead = @($all | Where-Object { $_.LastWriteTimeUtc -gt $now })
        if ($ahead.Count -gt 0) {
            Stop-TheRun ("No zip of hers was found in $ZipFolder that is not dated in the future: {0} has a time in the future ({1:yyyy-MM-dd HHmm}), so it cannot count as her backup. $byHand" -f $ahead[0].FullName, $ahead[0].LastWriteTime)
        }
        Stop-TheRun "No zip of hers (khadijah_YYYYMMDD_HHMM.zip) was found in $ZipFolder, so her folder has no copy that lasts. $byHand"
    }
    $zip = $usable[0]
    $broken = Test-ZipOpens $zip.FullName
    if ($broken) {
        Stop-TheRun "Her newest zip, $($zip.FullName), is not a whole zip ($broken), so it cannot count as her backup. $byHand"
    }
    $changed = Get-NewestChangedFile $ProjectRoot
    if ($changed -and $changed.LastWriteTimeUtc -gt $now) {
        Stop-TheRun ("A file in her folder, {0}, has a time in the future ({1:yyyy-MM-dd HHmm}), so the zip check cannot tell whether it was backed up. Correct the file's time or the laptop's clock and run this again." -f $changed.FullName, $changed.LastWriteTime)
    }
    if ($changed -and $zip.LastWriteTimeUtc -le $changed.LastWriteTimeUtc) {
        Stop-TheRun ("Her newest zip, {0} ({1:yyyy-MM-dd HHmm}), is older than her newest changed file, {2} ({3:yyyy-MM-dd HHmm}), so the changes since the zip would be lost. {4}" -f $zip.FullName, $zip.LastWriteTime, $changed.FullName, $changed.LastWriteTime, $byHand)
    }
    Write-Host ("Her newest zip, {0} ({1:yyyy-MM-dd HHmm}), is whole and newer than her newest changed file." -f $zip.FullName, $zip.LastWriteTime)
}

$defaultZips = 'C:\Users\you\backups\Khadijah'
if ([IO.Path]::GetFullPath($ZipFolder).TrimEnd('\') -ne $defaultZips -and -not (Test-MadeUpFolder $ProjectRoot)) {
    Write-Host "REFUSED: -ZipFolder other than $defaultZips is only for tests on a made-up folder: -ProjectRoot must then lie inside the Windows temp folder, so her real folder is always checked against her real zips. Nothing was changed."
    exit 1
}

Write-Host "Her folder       : $ProjectRoot"
Write-Host '1. Stop her      : her own stop command, if she answers on port 8340'
if ($RemoveFolder) {
    Write-Host "2. Zip check     : her newest zip in $ZipFolder must be whole and newer than her newest changed file, and her Missions folder empty; looked at again after the word"
} else {
    Write-Host '2. Zip check     : only with -RemoveFolder. This script makes no backup of her'
}
Write-Host '3. Scheduled     : the health check task, the daily backup task, the session hook, the Desktop shortcut'
if ($RemoveFolder) {
    Write-Host "4. Her folder    : sent to the Recycle Bin after you type REMOVE"
} else {
    Write-Host '4. Her folder    : stays where it is (add -RemoveFolder to send it to the Recycle Bin)'
}

if ($RemoveFolder) {
    $measure = Get-FolderBytes $ProjectRoot
    $facts = Get-BinFacts $ProjectRoot
    $why = [string](Get-BinRefusal $facts $measure)
    if (-not $facts.Unread -and $facts.LimitMB -and $null -ne $facts.Used -and -not $measure.Bad) {
        Write-Host ("Her folder is {0:N1} GB; the Recycle Bin can hold {1:N1} GB and holds {2:N1} GB" -f ($measure.Bytes / 1GB), ($facts.LimitMB / 1KB), ($facts.Used / 1GB))
    }
    if ($why -cne 'fits') { Write-Host "WARNING: with -Go this run will refuse before it stops her. $why" }
}

if (-not $Go) {
    Write-Host '[no -Go: nothing was changed]'
    exit 0
}

if ($RemoveFolder -and -not (Test-Path -LiteralPath $marker)) {
    throw "Refusing: $ProjectRoot does not hold start-assistant.bat, so it is not Khadijah's folder."
}

# looked at before she is stopped, so a refusal here leaves her running
if (-not $SkipTasks) {
    if (-not (Test-Path -LiteralPath $tools)) { throw "The script that removes her tasks was not found: $tools; nothing was removed." }
}
if ($RemoveFolder) { Assert-BinHoldsHer }

function Test-Her { & curl.exe -s -m 3 -o NUL http://localhost:8340/api/health; return ($LASTEXITCODE -eq 0) }

if (-not $SkipStop) {
    if (Test-Her) {
        & curl.exe -s -m 5 -X POST -H 'Origin: http://localhost:8340' http://localhost:8340/api/kill | Out-Null
        $waited = 0
        while ((Test-Her) -and $waited -lt 30) { Start-Sleep -Seconds 2; $waited += 2 }
        if (Test-Her) { throw 'She is still answering 30 seconds after the stop command; nothing was removed.' }
        Write-Host 'She is stopped.'
    } else {
        Write-Host 'She is not running.'
    }
}

if ($RemoveFolder) {
    # Her newest zip must be newer than her newest changed file, or nothing is removed (CL-249).
    Assert-ZipNewerThanChanges
}

if (-not $SkipTasks) {
    & powershell -NoProfile -ExecutionPolicy Bypass -File $tools
    if ($LASTEXITCODE -ne 0) { throw "Removing the scheduled tasks failed (exit $LASTEXITCODE). Some of her tasks may already be gone; nothing of her folder was removed." }
    $stayed = 'Her tasks were already removed in step 3; nothing of her folder was removed.'
}

if ($RemoveFolder) {
    Assert-BinHoldsHer   # again: the folder may have grown since the look before the stop
    Assert-NoneRunsFromHer
    $fault = $false
    $word = $ConfirmWord
    if (-not $word) { $word = Read-Host "Type REMOVE to send $ProjectRoot to the Recycle Bin" }
    if ($word -cne 'REMOVE') { Stop-TheRun 'The word was not REMOVE; her folder was left in place.' }
    Assert-ZipNewerThanChanges
    Assert-NoneRunsFromHer   # again: he may have started one while this run waited for the word
    Assert-BinHoldsHer
    # Never delete the folder we are standing in: PowerShell's own place, and the one Windows keeps for this program.
    Set-Location -LiteralPath ([IO.Path]::GetTempPath())
    [Environment]::CurrentDirectory = [IO.Path]::GetTempPath()
    Add-Type -AssemblyName Microsoft.VisualBasic
    Write-Host 'If Windows asks whether to delete her folder for good, answer No.'
    try {
        [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory($ProjectRoot, 'AllDialogs', 'SendToRecycleBin')
    } catch { $fault = $true }
    $tasks = if ($SkipTasks) { '' } else { ' Her tasks were already removed in step 3.' }
    if (Test-Path -LiteralPath $ProjectRoot) {
        $left = Get-FolderBytes $ProjectRoot
        if (-not $left.Bad -and $left.Files -eq $script:measured.Files -and $left.Bytes -eq $script:measured.Bytes) {
            Write-Host "Her folder was not removed. It is still at $ProjectRoot. If you did not answer No, close every window and program that uses her folder, then run this again. $stayed"
        } else {
            Write-Host "The delete did not go through, or stopped part way. Her folder is still at $ProjectRoot, but part of it may be gone. Look in the Recycle Bin.$tasks"
        }
        exit 1
    }
    if ($fault) {
        Write-Host "Her folder is gone from $ProjectRoot, but Windows reported a problem. Look for it in the Recycle Bin.$tasks"
        exit 1
    }
    Write-Host "Her folder is gone from $ProjectRoot. Look for it in the Recycle Bin."
}

Write-Host 'Done.'

# recycle_bin.ps1 -- will the Recycle Bin of a folder's drive really keep that folder?
# Version 1.0.0. Loaded by uninstall_khadijah.ps1 and assistant_maintenance.ps1; it does nothing by itself.
# It only reads: the folder's size, the drive's bin settings and rules, and how full the bin is.
#   Get-FolderBytes $path, Get-BinFacts $path, then Get-BinRefusal $facts $measure $what $atStart: 'fits', or why not.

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
    if (-not ('RecycleBinQuestion' -as [type])) {
        Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
public static class RecycleBinQuestion {
    [StructLayout(LayoutKind.Sequential)] public struct Info { public int cbSize; public long i64Size; public long i64NumItems; }
    [DllImport("shell32.dll", CharSet = CharSet.Unicode)] public static extern int SHQueryRecycleBinW(string root, ref Info info);
}
'@
    }
}

function Get-BinUsedBytes([string]$root) {
    # Asks Windows how much is in the bin of one drive. Reads only.
    Add-BinQuestion
    $info = New-Object RecycleBinQuestion+Info
    $info.cbSize = [Runtime.InteropServices.Marshal]::SizeOf([type][RecycleBinQuestion+Info])
    if ([RecycleBinQuestion]::SHQueryRecycleBinW($root, [ref]$info) -ne 0) { throw 'Windows did not say how full it is' }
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

function Get-BinRefusal([hashtable]$facts, [hashtable]$measure, [string]$What = 'the folder', [string]$AtStart = 'The folder') {
    # 'fits' = go on; anything else is the sentence that says why not. Reads nothing.
    $unsure = "The Recycle Bin of $($What)'s drive could not be checked ({0}), so this run cannot tell whether Windows would delete $What for good."
    $set = "In the Recycle Bin's Properties choose drive {0}, set a Custom size and press OK, then run this again."
    if ($null -eq $facts -or -not $facts.ContainsKey('Interactive')) { return ($unsure -f 'nothing was read') }
    if ($facts.Unread) { return ($unsure -f $facts.Unread) }
    if ($facts.Interactive -isnot [bool] -or -not $facts.Interactive) {
        return 'Nobody is signed in at the screen, and Windows then deletes a folder for good. Run this from a window on the laptop itself.'
    }
    if ($facts.NoRecycle -isnot [int] -or $facts.SizeRule -isnot [int]) { return ($unsure -f 'the Windows rules were not read') }
    if ($facts.NoRecycle -ne 0 -or $facts.SizeRule -ne 0) {
        return "A Windows rule on this laptop limits the Recycle Bin or keeps deleted files out of it, so Windows could delete $What for good."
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
        return "The Recycle Bin of drive $($facts.Drive) is set to delete at once, so Windows would delete $What for good. In the Recycle Bin's Properties choose drive $($facts.Drive) and Custom size, then run this again."
    }
    if ($null -eq $measure -or $measure.Bad -or $measure.Bytes -isnot [int64] -or $measure.Bytes -lt 0) {
        $bad = if ($measure -and $measure.Bad) { $measure.Bad } else { 'nothing was measured' }
        return "$AtStart could not be measured whole, or a name in it is too long for the Recycle Bin (the first: $bad), so this run cannot tell whether the Recycle Bin can hold it. Remove or shorten that path, then run this again."
    }
    $limit = [int64]$facts.LimitMB * 1MB
    $room = $limit * 0.9   # a margin
    if ($measure.Bytes -gt $room) {
        return ("On drive {0} the Recycle Bin can hold only {1:N1} GB. $AtStart is {2:N1} GB and does not fit with room to spare, so Windows could delete it for good. Raise the bin's size in its Properties, then run this again." -f $facts.Drive, ($limit / 1GB), ($measure.Bytes / 1GB))
    }
    if ($facts.Used + $measure.Bytes -gt $room) {
        return ("On drive {0} the Recycle Bin can hold {1:N1} GB and already holds {2:N1} GB, so $What ({3:N1} GB) does not fit with room to spare. Windows could delete the oldest things in the bin, or $What, for good. Empty the bin or raise its size in its Properties, then run this again." -f $facts.Drive, ($limit / 1GB), ($facts.Used / 1GB), ($measure.Bytes / 1GB))
    }
    return 'fits'
}

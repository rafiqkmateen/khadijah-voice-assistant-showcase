# own_icons.ps1 -- which Desktop and Start menu icons Setup itself made for an install folder
# (CL-376, R-INS-80). PS 5.1. The one copy of the rule (installer order F2, 2026-12-21): dot-sourced
# by settings_page\open-settings.ps1 beside it after a Save, and by the installer's install.ps1 and
# uninstall.ps1, only when they are about to remove or re-point icons. It never removes one (that
# is the caller's job); Update-PickedIcons changes only an icon's picture and the Installed apps
# entry's picture.
# A shortcut is Setup's own only when ALL of these hold:
#   - it starts THIS folder's start-assistant.bat;
#   - its description is exactly "Start the personal assistant";
#   - its picture is empty, or is this folder's assistant.ico or frontend\city\home\assistant.ico.
# Anything else stays (the person's own shortcut to the same file with another picture or no
# description, another copy's icon, the Settings icon). When a shortcut cannot be read, it stays.
# The picture's file is read apart from its number (so a comma in a folder name is no trouble),
# environment variables are expanded, and full paths are compared ignoring case, as strings (no
# file need exist).
# Names outside the Windows code page (finding 6 of the CL-376 review): WScript.Shell reads such a
# shortcut as empty, with "?" in place of the letters, or with look-alike plain letters (C for C
# with a caron, so another folder's name could match, and nothing shows it happened). So every
# shortcut is read with Shell.Application, which keeps every letter. One it cannot read stays.

$OwnIconDescription = 'Start the personal assistant'

function Read-IconLink([string]$Path) {
    # What a shortcut starts, its description and its picture file: @{ Target; Description;
    # Picture }, or $null when it cannot be read.
    try {
        $app = New-Object -ComObject Shell.Application
        $dir = $app.NameSpace((Split-Path -Parent $Path))
        $item = if ($dir) { $dir.ParseName((Split-Path -Leaf $Path)) } else { $null }
        if (-not $item -or -not $item.IsLink) { return $null }  # gone, or not a shortcut at all
        $link = $item.GetLink
        $pic = ''  # the picture's file; the number after it comes back on its own
        [void]$link.GetIconLocation([ref]$pic)
        $target = [string]$link.Path
        if (-not $target) { return $null }
        return @{ Target = $target; Description = [string]$link.Description; Picture = [string]$pic
            Arguments = [string]$link.Arguments }
    } catch { return $null }
}

function Get-IconPathText([string]$Text) {
    # A path as text, ready to compare: quotes and spaces trimmed, variables expanded, made full
    # when it is rooted. '' for no path.
    $t = [Environment]::ExpandEnvironmentVariables("$Text".Trim().Trim('"').Trim())
    if (-not $t) { return '' }
    try {
        if ([System.IO.Path]::IsPathRooted($t)) { $t = [System.IO.Path]::GetFullPath($t) }
    } catch { }
    return $t.TrimEnd('\')
}

function Test-OwnPicture([string]$Root, [string]$Picture) {
    # The picture rule: empty, or this folder's head or robot icon file.
    $pic = Get-IconPathText $Picture
    if (-not $pic) { return $true }
    return ($pic -ieq (Join-Path $Root 'assistant.ico')) -or
        ($pic -ieq (Join-Path $Root 'frontend\city\home\assistant.ico'))
}

function Test-OwnIcon([string]$InstallFolder, $Link) {
    # True only when the shortcut read by Read-IconLink is one Setup made for this folder.
    if (-not $Link) { return $false }
    $root = Get-IconPathText $InstallFolder
    if (-not $root) { return $false }
    if ((Get-IconPathText $Link.Target) -ine (Join-Path $root 'start-assistant.bat')) { return $false }
    if ([string]$Link.Description -cne $OwnIconDescription) { return $false }
    return Test-OwnPicture $root $Link.Picture
}

# ---- the Settings icon and the picked picture (R-INS-88) -----------------------------------------
# A Settings icon is this folder's own only when ALL hold: its arguments run this folder's
# settings_page\open-settings.ps1 (its home since layout step E) or, for icons an older Setup made,
# scripts\installer\open-settings.ps1 or scripts\private\open-settings.ps1; its description is
# exactly "Change what the personal assistant does"; its
# picture passes the same picture rule. The picked picture is data\app_icon.txt: "head" is
# assistant.ico, "robot" is frontend\city\home\assistant.ico (the head when that file is missing).
# Only existing icons at the top of the Desktop and the Start menu's Programs are changed; none is
# made, and taskbar pins and copies elsewhere are left.

$OwnSettingsDescription = 'Change what the personal assistant does'

function Test-OwnSettingsIcon([string]$InstallFolder, $Link) {
    # True only when the shortcut read by Read-IconLink is this folder's own Settings icon.
    if (-not $Link) { return $false }
    $root = Get-IconPathText $InstallFolder
    if (-not $root) { return $false }
    if ([string]$Link.Description -cne $OwnSettingsDescription) { return $false }
    $script = ''
    foreach ($m in [regex]::Matches([string]$Link.Arguments, '"([^"]+)"|(\S+)')) {
        $word = if ($m.Groups[1].Success) { $m.Groups[1].Value } else { $m.Groups[2].Value }
        if ($word -match '\.ps1$') { $script = Get-IconPathText $word; break }
    }
    if (-not $script) { return $false }
    $ours = $false
    foreach ($place in 'settings_page', 'scripts\installer', 'scripts\private') {
        if ($script -ieq (Join-Path $root "$place\open-settings.ps1")) { $ours = $true }
    }
    return $ours -and (Test-OwnPicture $root $Link.Picture)
}

function Get-IconPick([string]$InstallFolder) {
    # "head" or "robot" from data\app_icon.txt; '' when there is none or it holds anything else.
    $file = Join-Path $InstallFolder 'data\app_icon.txt'
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { return '' }
    try { $word = ([string](Get-Content -LiteralPath $file -Raw -ErrorAction Stop)).Trim() } catch { return '' }
    if ($word -ceq 'head' -or $word -ceq 'robot') { return $word }
    return ''
}

function Get-IconFile([string]$InstallFolder, [string]$Pick) {
    # The picked picture's own file in the install; the head for anything but a robot that is there.
    $robot = Join-Path $InstallFolder 'frontend\city\home\assistant.ico'
    if ($Pick -ceq 'robot' -and (Test-Path -LiteralPath $robot -PathType Leaf)) { return $robot }
    return (Join-Path $InstallFolder 'assistant.ico')
}

function Set-IconPicture([string]$Path, [string]$File) {
    # Point one shortcut at the picture file, through Shell.Application (any letter in a name);
    # everything else about it stays. Throws when Windows refuses.
    $app = New-Object -ComObject Shell.Application
    $item = $app.NameSpace((Split-Path -Parent $Path)).ParseName((Split-Path -Leaf $Path))
    $link = $item.GetLink
    $link.SetIconLocation($File, 0)
    $link.Save()
}

function Update-PickedIcons([string]$InstallFolder, [string]$DesktopDir = '', [string]$ProgramsDir = '') {
    # Point this folder's own start and Settings icons at the picked picture. Without a known pick
    # nothing is read or changed. Returns the icons that could not be changed (the rest go on).
    $failed = @()
    $pick = Get-IconPick $InstallFolder
    if (-not $pick) { return $failed }
    $file = Get-IconFile $InstallFolder $pick
    $dirs = @($(if ($DesktopDir) { $DesktopDir } else { [Environment]::GetFolderPath('Desktop') }),
        $(if ($ProgramsDir) { $ProgramsDir } else { [Environment]::GetFolderPath('Programs') }))
    foreach ($dir in @($dirs | Where-Object { $_ })) {
        foreach ($f in @(Get-ChildItem -LiteralPath $dir -Filter '*.lnk' -File -ErrorAction SilentlyContinue)) {
            if ($f.Extension -ine '.lnk') { continue }
            $link = Read-IconLink $f.FullName
            if (-not ((Test-OwnIcon $InstallFolder $link) -or (Test-OwnSettingsIcon $InstallFolder $link))) { continue }
            if ((Get-IconPathText $link.Picture) -ieq (Get-IconPathText $file)) { continue }  # already so
            try { Set-IconPicture $f.FullName $file } catch { $failed += $f.FullName }
        }
    }
    $failed += @(Update-EntryIcon $InstallFolder $pick)  # the Installed apps entry too (R-INS-88)
    return $failed
}

# ---- the Installed apps entry's picture (R-INS-88, layout step E) --------------------------------
# Setup writes its entry (UninstallDisplayIcon) before install.ps1 -FromSetup opens the page whose
# Save writes data\app_icon.txt, so on a fresh install that entry names the head. Update-PickedIcons
# runs after that Save (install.ps1) and after every Settings Save (settings_page\open-settings.ps1), and
# points this folder's own entry at the picked picture. An entry is this folder's own only when its
# InstallLocation is this folder AND it is Setup's (its AppId key) or runs this folder's uninstall.ps1.
$OwnEntryRoot = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall'
$OwnSetupEntryKey = '{A57EC3BA-6709-4270-87F4-DC57ECDAB290}_is1'  # the installer's AppId + _is1

function Test-OwnAppEntry([string]$InstallFolder, [string]$KeyName, [string]$InstallLocation, [string]$UninstallString) {
    $root = Get-IconPathText $InstallFolder
    $loc = Get-IconPathText $InstallLocation
    if (-not $root -or -not $loc -or ($loc -ine $root)) { return $false }
    if ($KeyName -ieq $OwnSetupEntryKey) { return $true }
    $un = Join-Path $root 'scripts\installer\uninstall.ps1'
    return ("$UninstallString".IndexOf($un, [StringComparison]::OrdinalIgnoreCase) -ge 0)
}

function Get-OwnAppEntries([string]$InstallFolder) {
    # The registry paths of this folder's own Installed apps entries (per user); none on a fault.
    $found = @()
    foreach ($k in @(Get-ChildItem -LiteralPath $OwnEntryRoot -ErrorAction SilentlyContinue)) {
        try { $p = Get-ItemProperty -LiteralPath $k.PSPath -ErrorAction Stop } catch { continue }
        if (Test-OwnAppEntry $InstallFolder $k.PSChildName ([string]$p.InstallLocation) ([string]$p.UninstallString)) {
            $found += $k.PSPath
        }
    }
    return $found
}

function Set-EntryIcon([string]$Key, [string]$File) {
    Set-ItemProperty -LiteralPath $Key -Name 'DisplayIcon' -Value $File -ErrorAction Stop
}

function Update-EntryIcon([string]$InstallFolder, [string]$Pick) {
    # Point this folder's own Installed apps entries at the picked picture. Without a known pick
    # nothing is read. Returns the entries that could not be changed.
    $failed = @()
    if (-not $Pick) { return $failed }
    $file = Get-IconFile $InstallFolder $Pick
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { return $failed }
    foreach ($key in @(Get-OwnAppEntries $InstallFolder)) {
        try { Set-EntryIcon $key $file } catch { $failed += "Installed apps entry $key" }
    }
    return $failed
}

function Get-OwnIcons([string]$InstallFolder, [string[]]$Dirs, [string]$KeepName = '') {
    # The full paths of Setup's own icons for this folder in the given folders (the top level only),
    # leaving out one named $KeepName (Setup's current icons). Nothing is removed here.
    $found = @()
    foreach ($dir in @($Dirs | Where-Object { $_ })) {
        foreach ($f in @(Get-ChildItem -LiteralPath $dir -Filter '*.lnk' -File -ErrorAction SilentlyContinue)) {
            if ($f.Extension -ine '.lnk') { continue }
            if ($KeepName -and $f.Name -ieq ($KeepName + '.lnk')) { continue }
            if (Test-OwnIcon $InstallFolder (Read-IconLink $f.FullName)) { $found += $f.FullName }
        }
    }
    return $found
}

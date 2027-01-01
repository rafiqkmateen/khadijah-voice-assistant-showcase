# open-settings.ps1 - the assistant's Settings launcher (CL-364, R-PRV-36 to R-PRV-38).
# Owner: the owner. Version 0.4.0 (2026-12-21, installer order F2, Tier 3: the one Settings
# launcher, for the running assistant and the installed copy, with every after-save step; 0.3.1,
# 2026-12-14, layout step F: a broken folder with history is sent back to a saved version; 0.3.0,
# step E: moved to its own home, settings_page, with its page and icon rule beside it).
# Started by the SETTINGS button (its route starts it through cmd's start, so a restart of the
# assistant never closes this window) and by the Start menu Settings icon. It opens the setup page
# in settings mode, filled with what is saved; a page closed without Save changes nothing and
# restarts nothing. After a Save, in this order: the two Reverse Engineer programs are put in if
# ticked (scripts\installer\re_tools.py, when the folder has it), DRS Companion is set up if ticked
# (helpers\companion_setup.py), the icons and the Installed apps entry get the picked picture
# (own_icons.ps1), picked backdrops become loops (FFmpeg is installed only if one waits and it is
# missing), a new sports key clears its refused mark, and a running assistant is restarted only
# through its own start script, which frees only its own ports. A warning keeps this window open
# for Enter. It has no rule about the folder's name or place.
#   powershell -NoProfile -ExecutionPolicy Bypass -File open-settings.ps1 [-Folder <dir>]
#       [-NoPause]
# -Folder defaults to ASSISTANT_PROJECT_ROOT when set, else the folder that holds settings_page
# (the program's own); -NoPause skips the closing "press Enter" wait.
# -DesktopDir, -ProgramsDir: where to look for this folder's icons when the picked icon picture
# is applied (R-INS-88); without them, the Desktop and Start menu Windows reports.
# One page: a copy of this launcher in your own tools folder is never used (installer item 53).
# -HiddenStart: the start script's window is not shown (for the checks; Settings never passes it).
# -GoneSeconds, -UpSeconds: after a restart, how long the old server may take to go and the new one
# to answer its health address (wait-back-up.ps1, screenshot fix 8, 2026-12-15). Once it answers,
# this window says so and closes by itself; when it does not, it stays open and says what to do.
param(
    [string]$Folder = '',
    [switch]$NoPause,
    [string]$DesktopDir = '',
    [string]$ProgramsDir = '',
    [int]$GoneSeconds = 60,
    [int]$UpSeconds = 180,
    [switch]$HiddenStart
)
$ErrorActionPreference = 'Stop'

function Close-Window([int]$Code = 0) {
    if (-not $NoPause) {
        Write-Host ''
        Read-Host 'Press Enter to close this window' | Out-Null
    }
    exit $Code
}

function Get-Full([string]$path) { return [IO.Path]::GetFullPath($path).TrimEnd('\', '/') }

function Invoke-Quiet([scriptblock]$Block) {
    $old = $ErrorActionPreference
    try { $ErrorActionPreference = 'Continue'; & $Block } finally { $ErrorActionPreference = $old }
}

# 0. The folder is the one named, else the one the program names (ASSISTANT_PROJECT_ROOT, for a
#    copy run from your tools folder), else the one that holds this script's settings_page
if (-not $Folder) { $Folder = $env:ASSISTANT_PROJECT_ROOT }
if (-not $Folder) { $Folder = Split-Path -Parent $PSScriptRoot }
$Folder = Get-Full $Folder
try { $Host.UI.RawUI.WindowTitle = 'Settings' } catch { }
$venvPy = Join-Path $Folder '.venv\Scripts\python.exe'
$page = Join-Path $PSScriptRoot 'page\server.py'
$mediaPy = Join-Path $PSScriptRoot 'helpers\process_media.py'
if (-not (Test-Path -LiteralPath $venvPy) -or -not (Test-Path -LiteralPath $page)) {
    if (Test-Path -LiteralPath (Join-Path $Folder '.git')) {
        # a folder with history is repaired from a saved version; the add-on refuses it
        Write-Host "The assistant's files are not all there ($Folder). Go back to a saved version to repair it."
    } elseif (Test-Path -LiteralPath (Join-Path $Folder 'scripts\installer\uninstall.ps1')) {
        # a copy Setup installed
        Write-Host "The assistant's files are not all there ($Folder). Run Setup again to repair it."
    } else {
        Write-Host "The assistant's files are not all there ($Folder). Lay the private add-on again to repair it."
    }
    Close-Window 1
}

# 0c. The assistant's saved name (assistant_name) for this window's words, read by the page server
#     (--name prints it as JSON text and opens nothing). Anything odd: plain words without a name.
#     The page is told the program folder first, as in step 1, so a copy run from your tools folder finds it.
$env:ASSISTANT_PROJECT_ROOT = $Folder  # the page saves to this program's settings and key store
$Name = ''
try {
    $said = Invoke-Quiet { & $venvPy $page --folder $Folder --name 2>$null }
    if ($LASTEXITCODE -eq 0) { $Name = [string]("$(@($said) | Select-Object -Last 1)" | ConvertFrom-Json) }
} catch { $Name = '' }
$Name = ($Name -replace '[\x00-\x1f\x7f]', '').Trim()
$Who = if ($Name) { $Name } else { 'the assistant' }
$WhoFirst = if ($Name) { $Name } else { 'The assistant' }
try { $Host.UI.RawUI.WindowTitle = $(if ($Name) { "$Name Settings" } else { 'Settings' }) } catch { }

# 1. The private page in settings mode. Exit 0: saved. Exit 3: not saved, and the page has said why
#    (closed, or it could not be shown). Anything else: it could not start. Nothing is changed.
# A Save with a new sports key leaves this note (an older one never counts): see step 4.
$sportsNote = Join-Path $Folder 'data\sports-key-new.note'
Remove-Item -LiteralPath $sportsNote -Force -ErrorAction SilentlyContinue
Write-Host $(if ($Name) { "Opening $Name Settings in your browser..." } else { 'Opening Settings in your browser...' })
Push-Location $Folder
try {
    Invoke-Quiet { & $venvPy $page --folder $Folder --settings }
    $code = $LASTEXITCODE
} finally { Pop-Location }
if ($code -eq 3) {
    Write-Host 'Nothing was changed and nothing was restarted.'
    Close-Window 0
}
# Exit 6: a Save kept a part, or its end is not known. She is restarted as after a good Save, but
# no step below that replaces or clears an older thing runs (Companion, icons, backdrops, the sports key's mark).
$part = $code -eq 6
if ($code -ne 0 -and -not $part) {
    $what = if ($Name) { "$Name Settings" } else { 'Settings' }
    if ($code -in 1, 2) { Write-Host "$what could not open: nothing was changed and nothing was restarted." }
    else { Write-Host "It cannot be told whether anything was saved in $what. Open it again to see what is stored. Nothing was restarted." }
    Close-Window 1
}

# 1b and 1c say what went wrong in their words (they end with exit 0 either way, which install.ps1
# relies on): one that asks to open Settings again, to rerun Companion's own setup, or names a
# program that could not be put in. Each line is shown as it is said (-u); a warning keeps the
# window open for Enter at the end.
$warned = $false
$helperWarn = 'Open Settings|setup file again|could not be put in|Traceback'
function Invoke-Helper([string]$Script) {
    Invoke-Quiet {
        & $venvPy -u $Script --folder $Folder 2>&1 | ForEach-Object {
            $line = "$_"; Write-Host $line
            if ($line -match $helperWarn) { $script:warned = $true }
        }
        if ($LASTEXITCODE -ne 0) { $script:warned = $true }
    }
}

# 1b. Reverse Engineer ticked: its two free programs are put in if missing (never stops here).
$reTools = Join-Path $Folder 'scripts\installer\re_tools.py'
if (Test-Path -LiteralPath $reTools) { Invoke-Helper $reTools }

# 1c. DRS Companion ticked: the latest release is fetched, checked and set up if no Companion of
# that version or newer is there (never stops here).
$companion = Join-Path $PSScriptRoot 'helpers\companion_setup.py'
if (-not $part -and (Test-Path -LiteralPath $companion)) { Invoke-Helper $companion }

# 1d. The icon picture picked on the page (R-INS-88): this folder's own Desktop and Start menu
# icons (start and Settings) and its Installed apps entry get its file, by the one rule in
# own_icons.ps1 beside this script. Never stops here.
$iconRule = Join-Path $PSScriptRoot 'own_icons.ps1'
try {
    if (-not $part -and (Test-Path -LiteralPath $iconRule -PathType Leaf)) {
        . $iconRule
        foreach ($l in @(Update-PickedIcons $Folder $DesktopDir $ProgramsDir)) {
            Write-Host "The icon $l could not be changed to the picture you picked."
            $warned = $true
        }
    }
} catch { Write-Host "The icons keep their picture for now ($($_.Exception.Message))."; $warned = $true }

# 2. Backdrops picked on the page become loops (FFmpeg is installed only if one waits and it is
# missing).
$bdWait = @(if (-not $part) { Get-ChildItem -LiteralPath (Join-Path $Folder 'backdrops-in') -Filter '*.json' -File -ErrorAction SilentlyContinue })
if ($bdWait.Count -gt 0 -and -not (Test-Path -LiteralPath $mediaPy)) {
    Write-Host "The backdrops you picked could not be made: a file is missing. $WhoFirst works without them."
    $warned = $true
} elseif ($bdWait.Count -gt 0) {
    $ffLink = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\ffmpeg.exe'
    if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -and -not (Test-Path -LiteralPath $ffLink)) {
        if (Get-Command winget -ErrorAction SilentlyContinue) {
            Write-Host 'Your backdrops need FFmpeg (free). Installing it with winget...'
            Invoke-Quiet { & winget install --id Gyan.FFmpeg -e --source winget --accept-source-agreements --accept-package-agreements }
            if ($LASTEXITCODE -ne 0 -and -not (Test-Path -LiteralPath $ffLink)) {
                Write-Host 'FFmpeg could not be installed, so your backdrops wait. Install it (winget install --source winget Gyan.FFmpeg), then open Settings again.'
                $warned = $true
            }
            $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
        } else {
            Write-Host 'winget is missing, so FFmpeg could not be installed and your backdrops wait. Install FFmpeg, then open Settings again.'
            $warned = $true
        }
    }
    Write-Host 'Making the backdrops you picked (a video can take a few minutes)...'
}
if (-not $part -and (Test-Path -LiteralPath $mediaPy)) {
    Invoke-Quiet { & $venvPy $mediaPy --folder $Folder }
    if ($LASTEXITCODE -ne 0) { Write-Host "The backdrops could not be made. $WhoFirst works without them."; $warned = $true }
}

# 3. Apply: the assistant reads its settings when it starts, so a running one (a python running
#    this folder's server.py) is restarted, only through its own start script.
$server = Join-Path $Folder 'server.py'
$running = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
    $_.Name -in 'python.exe', 'py.exe' -and $_.CommandLine -and
    $_.CommandLine.IndexOf($server, [StringComparison]::OrdinalIgnoreCase) -ge 0 })
Write-Host $(if ($part) { 'Some of your settings may be saved. Open Settings again to see what is stored.' } else { 'Your settings are saved.' })
if ($running.Count -gt 0) {
    Write-Host "Restarting $Who so they take effect..."
    # 4. Back up (screenshot fix 8): the old server gone first, then its health address answering.
    #    The port is the program's own (KHADIJAH_PORT, else 8340, as util\run_mode.server_port). The
    #    helper is loaded before the restart, so a missing helper stops nothing halfway.
    $port = 8340
    if ("$env:KHADIJAH_PORT" -match '^\d{1,5}$') { $port = [int]$env:KHADIJAH_PORT }
    . (Join-Path $PSScriptRoot 'wait-back-up.ps1')
    $startStyle = if ($HiddenStart) { 'Hidden' } else { 'Normal' }  # hidden: for the checks
    Remove-Item Env:ASSISTANT_PROJECT_ROOT -ErrorAction SilentlyContinue  # the server never inherits it
    Start-Process -FilePath (Join-Path $Folder 'start-assistant.bat') -WorkingDirectory $Folder -WindowStyle $startStyle
    $oldIds = @($running | ForEach-Object { [int]$_.ProcessId })
    if (-not $part -and (Test-Path -LiteralPath $sportsNote)) {
        # The old server kept the old sports key until it stopped, and a card opened meanwhile can
        # mark the key refused again: once it has gone, the mark goes so the new key is tried.
        $oldIds | ForEach-Object { Wait-Process -Id $_ -Timeout $GoneSeconds -ErrorAction SilentlyContinue }
        $clear = 'import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); ' +
            'from services.sports_store import SportsStore; SportsStore(Path(sys.argv[1]) / ''data'').clear_refused()'
        Invoke-Quiet { & $venvPy -c $clear $Folder }
    }
    $back = Wait-BackUp -OldIds $oldIds `
        -Url "http://127.0.0.1:$port/api/health" -GoneSeconds $GoneSeconds -UpSeconds $UpSeconds `
        -Server $server -Port $port
    Remove-Item -LiteralPath $sportsNote -Force -ErrorAction SilentlyContinue
    if ($back -eq 'up') {
        if ($warned -or $part) {
            Write-Host "$WhoFirst is back up."
            Close-Window 0
        }
        Write-Host "$WhoFirst is back up. This window closes by itself."
        Start-Sleep -Seconds 5
        exit 0
    }
    if ($back -eq 'stuck') {
        Write-Host "$WhoFirst did not restart: the old one is still running. Your settings are kept; they take effect when $Who next starts."
    } else {
        Write-Host "$WhoFirst did not answer within $UpSeconds seconds. Your settings are kept. If it does not open, start it from its icon."
    }
    Close-Window 1
} else {
    Write-Host "They take effect the next time $Who starts."
}
Remove-Item -LiteralPath $sportsNote -Force -ErrorAction SilentlyContinue
Close-Window 0

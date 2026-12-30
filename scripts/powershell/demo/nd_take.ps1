param(
  [ValidateSet("page", "terminal")][string]$Take = "page",
  [ValidateSet("rehearsal", "real")][string]$Mode = "rehearsal",
  [string]$Demo = "C:\Users\you\Claude finished work\network-doctor-demo",
  [switch]$Click,
  [int]$HoldSeconds = 8,
  [int]$MaxWaitSeconds = 120,
  [switch]$AllowSecondSpeedTest,
  [string]$Command = "netdoctor check --quick",
  [string]$Name = ""
)
# Purpose: record one take of the plain Network Doctor demo with OBS (the page, or the terminal).
# Owner: maintainer. Version 0.4.0 (0.4.0: -Command and -Name for the fix list take, his go 2026-11-18;
# 0.3.0: after the independent audit: waits for the page to say it
# is done before stopping; refuses a second real take; aborts when the window size would put the
# crop wrong, when his own OBS is running, or when OBS does not stop; names the page window so
# only the throwaway is ever chosen; records his Chrome processes and any scrolling; 0.2.0: no
# keystroke or mouse click goes to the screen; 0.1.0: first version, 2026-11-18).
# Rehearsal: the page is the made-up stub and the terminal runs --quick, so no speed test runs.
# Real: the page is the real program and its one click makes the ONE speed test of the demo.
# Never kills Chrome by name: only the process tree that carries the throwaway profile folder.
$ErrorActionPreference = "Stop"
$win = Join-Path $PSScriptRoot "nd_win.ps1"
$cdp = Join-Path $PSScriptRoot "nd_cdp.ps1"
$bin = "C:\Program Files\obs-studio\bin\64bit"
$chrome = "C:\Program Files\Google\Chrome\Application\chrome.exe"
$exe = Join-Path $Demo "build\netdoctor.exe"
$appdata = Join-Path $Demo "appdata"
$videos = "C:\Users\you\Videos\NetworkDoctorDemo"
$port = 8777
$debugPort = 9333
$pageTitle = "NDDemoPage"
$wantClient = "client 1328x1489"   # the size the OBS crop was measured on; any other aborts
$tag = "$Take-$Mode"
if ($Name) { $tag = "$tag-$Name" }   # a named extra take (the fix list take) never overwrites a log
$log = Join-Path $Demo "take-$tag.log"
function Note($t) { $line = "$(Get-Date -Format 'HH:mm:ss') $t"; $line | Tee-Object -FilePath $log -Append }
function Stop-Tree($needle) {
  Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($needle) } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}
function Get-HisChrome($profile) {
  # his own Chrome's main processes: not the throwaway profile, not a helper (--type=)
  (Get-CimInstance Win32_Process -Filter "Name='chrome.exe'" | Where-Object {
    $_.CommandLine -and -not $_.CommandLine.Contains("--type=") -and -not $_.CommandLine.Contains($profile)
  } | Sort-Object ProcessId | ForEach-Object { "$($_.ProcessId)" }) -join "`n"
}
$script:obsProc = $null
function Start-Obs($scene) {
  $script:obsProc = Start-Process "$bin\obs64.exe" -WorkingDirectory $bin -PassThru -ArgumentList '--profile', 'NetworkDoctorDemo',
    '--collection', 'NetworkDoctorDemo', '--scene', $scene, '--startrecording', '--disable-shutdown-check'
  Start-Sleep 12
  Note "obs recording ($scene), process $($script:obsProc.Id)"
}
function Stop-Obs {
  $r = & (Join-Path $PSScriptRoot "nd_obs_stop.ps1") -ObsPid $script:obsProc.Id | Out-String
  Note $r
  if ($r -notmatch "obs left: 0") { throw "OBS did not stop; nothing else was closed. Look at OBS by hand." }
  $raw = Get-ChildItem $videos -Filter *.mp4 | Sort-Object LastWriteTime | Select-Object -Last 1
  if (-not $raw -or $raw.Length -lt 1MB) { throw "no recording file was written" }
  Note "raw take: $($raw.FullName) ($([int]($raw.Length / 1MB)) MB)"
}

"" | Set-Content $log
if (Get-Process obs64 -ErrorAction SilentlyContinue) { throw "OBS is already running (his own?). Close it first; nothing was started." }
$profile = Join-Path $env:TEMP "ndchrome-$tag"
$hisBefore = Get-HisChrome $profile
$hisBefore | Set-Content (Join-Path $Demo "chrome-before-$tag.txt")
if ($Mode -eq "real" -and $Take -eq "page") { $hisBefore | Set-Content (Join-Path $Demo "chrome-before.txt") }
Note "take $Take, mode $Mode; his Chrome main processes listed"

if ($Take -eq "page") {
  $speedLast = Join-Path $appdata "NetworkDoctor\speed-last.json"
  $speedBefore = Join-Path $Demo "speed-before.json"
  $speedAfter = Join-Path $Demo "speed-after.json"
  $speedLog = Join-Path $Demo "speed-log.txt"
  if ($Mode -eq "real") {
    if ((Test-Path $speedAfter) -and -not $AllowSecondSpeedTest) {
      throw "a real take already made its speed test; a second one needs -AllowSecondSpeedTest and his word"
    }
    $env:APPDATA = $appdata
    if (-not (Test-Path $speedBefore)) {
      if (Test-Path $speedLast) { Copy-Item $speedLast $speedBefore } else { "{}" | Set-Content $speedBefore }
    }
    Remove-Item $speedAfter -ErrorAction SilentlyContinue
    Add-Content $speedLog "$(Get-Date -Format s) before: $(if (Test-Path $speedLast) { (Get-Content $speedLast -Raw).Trim() } else { 'none' })"
  }
  if (Test-Path $profile) { Remove-Item $profile -Recurse -Force }
  $server = $null
  if ($Mode -eq "rehearsal") {
    $stub = (Resolve-Path (Join-Path $PSScriptRoot "..\..\python\netdoctor_demo_stub.py")).Path
    $server = Start-Process python -ArgumentList '-I', ('"' + $stub + '"'), ('"' + (Join-Path $Demo "quick.json") + '"'), $port -WindowStyle Hidden -PassThru
  } else {
    $server = Start-Process $exe -ArgumentList 'serve', '--listen', "127.0.0.1:$port" -WindowStyle Hidden -PassThru
  }
  $up = $false
  for ($i = 0; $i -lt 15 -and -not $up; $i++) {
    Start-Sleep 1
    try { $up = (Invoke-WebRequest "http://127.0.0.1:$port/" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { $up = $false }
  }
  if (-not $up) { if ($server) { Stop-Process -Id $server.Id -Force }; throw "the page server did not start; nothing was opened or recorded" }
  Note "page server is up"
  Start-Process $chrome -ArgumentList "--app=http://127.0.0.1:$port/", "--user-data-dir=$profile", "--no-first-run", "--no-default-browser-check", "--remote-debugging-port=$debugPort", "--disable-features=CalculateNativeWinOcclusion", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding", "--hide-scrollbars", "--window-position=60,40", "--window-size=900,1000"
  # name the throwaway window (its title bar is cropped out of the video) so nothing else can match
  $named = $false
  for ($i = 0; $i -lt 20 -and -not $named; $i++) {
    Start-Sleep 1
    try { & $cdp -Port $debugPort -UrlPrefix "http://127.0.0.1:$port" -Expression "document.title='$pageTitle'" | Out-Null; $named = $true } catch { $named = $false }
  }
  $info = ""
  for ($i = 0; $i -lt 10 -and -not ($info -like "win *"); $i++) {
    Start-Sleep 1
    $info = & $win -Do move -X 60 -Y 40 -W 1350 -H 1500 -Class Chrome_WidgetWin_1 -Title $pageTitle
  }
  Note "page window: $info"
  if (-not $named -or $info -notlike "*$wantClient*") {
    Stop-Tree $profile; if ($server) { Stop-Process -Id $server.Id -Force }
    throw "the page window is not the size the crop was measured on ($wantClient); nothing was recorded"
  }
  & $cdp -Port $debugPort -UrlPrefix "http://127.0.0.1:$port" -Expression "window.__maxScroll=0;addEventListener('scroll',()=>{window.__maxScroll=Math.max(window.__maxScroll,window.scrollY)},true);1" | Out-Null
  Start-Obs "Page"
  $launched = Get-Date
  Start-Sleep 4
  if ($Click) {
    Note "click Run a full check (over the debugging port)"
    & $cdp -Port $debugPort -UrlPrefix "http://127.0.0.1:$port" | Out-Null
    $clicked = Get-Date
    $state = ""
    for ($i = 0; $i -lt $MaxWaitSeconds; $i++) {
      Start-Sleep 1
      $state = (& $cdp -Port $debugPort -UrlPrefix "http://127.0.0.1:$port" -Expression "document.getElementById('state').textContent").Trim()
      if ($state -eq "Done." -or $state -like "*did not finish*") { break }
    }
    Note "page says: '$state' after $([int]((Get-Date) - $clicked).TotalSeconds) s; answer shown about $([int]((Get-Date) - $launched).TotalSeconds) s after OBS was started"
  }
  Start-Sleep $HoldSeconds
  $scrolled = (& $cdp -Port $debugPort -UrlPrefix "http://127.0.0.1:$port" -Expression "window.__maxScroll").Trim()
  Note "page was scrolled by at most: $scrolled pixels (anything above 0 means look at the frames)"
  Note "hold finished"
  Stop-Obs
  Stop-Tree $profile
  if ($server) { Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue }
  if ($Mode -eq "real") {
    if (Test-Path $speedLast) { Copy-Item $speedLast $speedAfter }
    Add-Content $speedLog "$(Get-Date -Format s) after: $(if (Test-Path $speedLast) { (Get-Content $speedLast -Raw).Trim() } else { 'none' })"
    Note "speed file after: $(if (Test-Path $speedAfter) { 'saved' } else { 'NOT saved: the check did not finish' })"
  }
} else {
  $cmdline = 'title NDTerm& chcp 65001>nul& powershell -NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $PSScriptRoot "nd_term_font.ps1") + '" -Size 20& mode con cols=120 lines=36& set PATH=' + (Join-Path $Demo "build") + ';%PATH%& set APPDATA=' + $appdata + '& prompt $G$S& cls'
  Start-Process conhost.exe -ArgumentList "cmd.exe /k $cmdline"
  Start-Sleep 4
  $info = & $win -Do info -Title NDTerm -Class ConsoleWindowClass
  Note "terminal window: $info"
  $cmdPid = (Get-Process cmd | Where-Object { $_.MainWindowTitle -eq "NDTerm" } | Select-Object -First 1).Id
  if (-not $cmdPid) { throw "the demo terminal did not open; nothing was recorded" }
  Start-Obs "Terminal"
  Start-Sleep 2
  & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "nd_conin.ps1") -ConsolePid $cmdPid -Text $Command -Enter
  Note "ran: $Command"
  Start-Sleep $HoldSeconds
  Stop-Obs
  Stop-Tree "NDTerm"
}
$hisAfter = Get-HisChrome $profile
$hisAfter | Set-Content (Join-Path $Demo "chrome-after-$tag.txt")
if ($Mode -eq "real" -and $Take -eq "page") { $hisAfter | Set-Content (Join-Path $Demo "chrome-after.txt") }
Note "his Chrome main processes unchanged: $($hisAfter -eq $hisBefore)"
Note "done"

param(
  [ValidateSet("rehearsal", "real")][string]$Mode = "rehearsal",
  [string]$Job = "C:\Users\you\Claude finished work\khadijah-demo-2",
  [int]$HoldSeconds = 16,
  [int]$MaxWaitSeconds = 120,
  [switch]$AllowSecondSpeedTest
)
# Purpose: record the Network Doctor part of the second Khadijah demo with OBS: her real page (port 8340, dusk
#   hour), Home, the System Applications place, then the Network Doctor card, which runs its check when it opens.
# Owner: maintainer. Version 0.1.0 (0.1.0: first version, 2026-11-18).
# Rehearsal: the card is never opened; her own card code draws the card from a quick check (no speed test), so
#   the window, the crop and the timing are checked on real frames. Real: ONE click on the card = the ONE speed test.
# The page runs in a throwaway Chrome profile with a debugging port, so no mouse or key goes to the screen and
#   his own Chrome profile and its saved page settings are never touched. Only that profile's processes are closed.
# Never presses a button on the card (no fix, no Check again). Writes only into the job folder.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\city_lib.ps1"
$script:JobDir = $Job                                   # marks and the log go to the job folder, never the City folder
$script:BuilderLog = Join-Path $Job "builder-log.txt"
$cdp = Join-Path $PSScriptRoot "nd_cdp.ps1"
$chrome = "C:\Program Files\Google\Chrome\Application\chrome.exe"
$bin = "C:\Program Files\obs-studio\bin\64bit"
$state = "C:\ProgramData\NetworkDoctor"
$port = 9335
$url = "http://localhost:8340"
$tag = "nd-$Mode"
$profile = Join-Path $env:TEMP "kd2chrome-$tag"
$after = Join-Path $Job "after"
$before = Join-Path $Job "before"
New-Item -ItemType Directory -Force $after | Out-Null

function Note($t) { Write-Step "$tag $t"; Write-Host "$(Get-Date -Format 'HH:mm:ss') $t" }
function Js($expr) { (& $cdp -Port $port -UrlPrefix $url -Expression $expr | Out-String).Trim() }
function Stop-Tree($needle) {
  Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($needle) } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}
function Get-HisChrome {
  (Get-CimInstance Win32_Process -Filter "Name='chrome.exe'" | Where-Object {
    $_.CommandLine -and -not $_.CommandLine.Contains("--type=") -and -not $_.CommandLine.Contains("kd2chrome-")
  } | Sort-Object ProcessId | ForEach-Object { "$($_.ProcessId)" }) -join "`n"
}
function Click-At($cssX, $cssY) {   # a click on the page's own element at a spot (css pixels), through the debugging port
  Js "(()=>{const e=document.elementFromPoint($cssX,$cssY);if(!e)return 'none';e.click();return e.tagName+': '+(e.textContent||'').trim().slice(0,40)})()"
}
function Css-X($x) { [math]::Round($x * 1.28 / 1.5, 1) }          # a spot of the 2000-wide measuring picture, as css pixels
function Css-Y($y) { [math]::Round(($y * 1.28 - 45) / 1.5, 1) }
function Menu-Place($name) { Click-At (Css-X 150) (Css-Y $script:Menu[$name]) | Out-Null }

# ---- before anything opens ----
if (Get-Process obs64 -ErrorAction SilentlyContinue) { throw "OBS is already running; nothing was started." }
$health = (Invoke-WebRequest "$url/api/health" -UseBasicParsing -TimeoutSec 5).Content
if ($health -notmatch '"ok":true') { throw "she is not answering on 8340; nothing was started" }
Initialize-City
if ([CityWin]::CountStarting("Khadijah") -ne 0) { throw "a Khadijah window is already open (his?); nothing was opened" }
if ($Mode -eq "real" -and (Test-Path (Join-Path $after "nd-speed-last.json")) -and -not $AllowSecondSpeedTest) {
  throw "the real take was already made (its speed reading is saved); a second one needs his word"
}
Get-HisChrome | Set-Content (Join-Path $before "chrome-before-$tag.txt")
if ($Mode -eq "real") {
  Copy-Item "$state\speed-last.json" (Join-Path $before "nd-speed-last.json") -Force
  Get-FileHash "$state\fix-log.txt", "$state\fix-saved.json", "$state\config.json" | ForEach-Object { "$($_.Hash)  $(Split-Path $_.Path -Leaf)" } |
    Set-Content (Join-Path $before "nd-hashes.txt")
  Get-HisChrome | Set-Content (Join-Path $before "chrome-before.txt")
}
Note "start; his Chrome main processes listed; speed file before: $((Get-Content "$state\speed-last.json" -Raw).Trim())"

# ---- the throwaway window ----
if (Test-Path $profile) { Remove-Item $profile -Recurse -Force }
Start-Process $chrome -ArgumentList "--app=$url/city/home/?hour=16.95", "--user-data-dir=$profile", "--no-first-run", "--no-default-browser-check",
  "--remote-debugging-port=$port", "--disable-features=CalculateNativeWinOcclusion,Translate", "--disable-backgrounding-occluded-windows",
  "--disable-renderer-backgrounding", "--window-position=0,0", "--window-size=1500,900"
$ready = $false
for ($i = 0; $i -lt 30 -and -not $ready; $i++) {
  Start-Sleep 1
  try { $ready = (Js "document.readyState") -eq "complete" } catch { $ready = $false }
}
if (-not $ready) { Stop-Tree $profile; throw "the page did not open; nothing was recorded" }
# the page settings of the other parts: planet look, speaker on, Narrate off (this profile only)
Js "localStorage.setItem('khadijahLook','sphere');localStorage.setItem('city-speaker','on');localStorage.setItem('sh-narrate','off');1" | Out-Null
try { Js "setTimeout(()=>location.reload(),200);1" | Out-Null } catch { }
Start-Sleep 9
try {
  Set-CityWindow | Out-Null
  $singles = [CityWin]::CountStarting("Khadijah")
  if ($singles -ne 1) { throw "$singles Khadijah windows" }
  Note "window placed: $([CityWin]::Render((Get-CityHandle)))"
  Click-At 469 823 | Out-Null          # skip her title (it plays on a reload), as the dusk third does
  Start-Sleep 4
  foreach ($p in 'market', 'system', 'personal', 'claude', 'google', 'cartagena', 'drone') { Menu-Place $p; Hold 3 }   # warm every place
  Menu-Place 'home'; Hold 2
} catch {
  Stop-Tree $profile; throw
}

# ---- the take ----
$obsProc = $null
try {
  $began = Get-Date
  $obsProc = Start-Process "$bin\obs64.exe" -WorkingDirectory $bin -PassThru -ArgumentList '--profile', 'KhadijahDemo', '--collection', 'KhadijahDemo', '--startrecording', '--disable-shutdown-check'
  $rec = $null
  for ($i = 0; $i -lt 30 -and -not $rec; $i++) {
    Start-Sleep 1
    $rec = Get-ChildItem $script:ObsOut -Filter *.mp4 -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $began.AddSeconds(-2) } | Select-Object -First 1
  }
  if (-not $rec) { throw "OBS did not start a file" }
  Start-Sleep 3
  [CityWin]::MinimizeTitleStarting('OBS 3')
  Start-Marks -Name $tag -RecordingFile $rec.FullName
  Note "obs recording: $($rec.FullName)"
  Add-Mark 'take-starts'
  Hold 3
  Menu-Place 'system'
  Add-Mark 'system-open'
  Hold 3.5
  # what sits under the click on the card's list spot (looked at, never clicked, in a rehearsal)
  $find = "let n=document.elementFromPoint($(Css-X 1640),$(Css-Y 828));for(let i=0;n&&i<7;i++,n=n.parentElement){const t=n.textContent.trim();if(/^Network Doctor/.test(t)&&t.length<500)break;}"
  $probe = Js "(()=>{$find return n&&n.textContent?n.textContent.trim().slice(0,60):'none'})()"
  Note "under the card spot: $probe"
  if ($probe -notmatch "^Network Doctor") { throw "the spot does not show the Network Doctor card, so nothing was clicked (saw: $probe)" }
  if ($Mode -eq "real") {
    Add-Mark 'nd-click'
    Note "ONE click on the Network Doctor card: this is the one speed test"
    Js "(()=>{$find if(!n)return 0;document.elementFromPoint($(Css-X 1640),$(Css-Y 828)).click();return 1})()" | Out-Null
    $clicked = Get-Date
    $text = ""
    for ($i = 0; $i -lt $MaxWaitSeconds; $i++) {
      Start-Sleep 1
      $text = Js "(()=>{const b=document.getElementById('card-body');return b?b.innerText.slice(0,60):''})()"
      if ($text -and $text -notmatch "Checking your connection") { break }
    }
    Add-Mark 'nd-result'
    Note "card text after $([int]((Get-Date) - $clicked).TotalSeconds) s: '$($text -replace '\s+', ' ')'"
  } else {
    Add-Mark 'nd-click'
    Js "(()=>{closeCard();const tk=openPanel('Network Doctor','Checking your connection... about 35 seconds.','network-doctor',{closeMs:NETDOCTOR_CARD_MS});window.__tk=tk;return 1})()" | Out-Null
    Start-Sleep 4
    $data = Get-Content (Join-Path $Job "rehearsal-card-data.json") -Raw
    Js "(()=>{showCard(window.__tk, netDoctorBox($data, ()=>{}));return 1})()" | Out-Null
    Add-Mark 'nd-result'
    Note "rehearsal card drawn from a quick check (no speed test)"
  }
  Hold $HoldSeconds
  Add-Mark 'take-done'
  $cardText = Js "(()=>{const b=document.getElementById('card-body');return b?b.innerText:''})()"
  Set-Content (Join-Path $Job "card-text-$tag.txt") $cardText -Encoding UTF8
} finally {
  $r = if ($obsProc) { & (Join-Path $PSScriptRoot "nd_obs_stop.ps1") -ObsPid $obsProc.Id | Out-String } else { "obs left: 0" }
  Note $r
  if ($Mode -eq "real") {
    Copy-Item "$state\speed-last.json" (Join-Path $after "nd-speed-last.json") -Force
    Note "speed file after: $((Get-Content "$state\speed-last.json" -Raw).Trim())"
  }
  $path = if ($script:Marks) { Save-Marks } else { "" }
  Stop-Tree $profile
  Get-HisChrome | Set-Content (Join-Path $after "chrome-after-$tag.txt")
  if ($Mode -eq "real") { Get-HisChrome | Set-Content (Join-Path $after "chrome-after.txt") }
  Note "marks: $path ; throwaway window closed ; his Chrome unchanged: $((Get-HisChrome) -eq ((Get-Content (Join-Path $before "chrome-before-$tag.txt")) -join "`n"))"
}

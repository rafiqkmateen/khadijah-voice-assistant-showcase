param([string]$LinesFile)
$Scratch = "$env:USERPROFILE\Claude finished work\demo-video"
New-Item -ItemType Directory -Force $Scratch | Out-Null
$win = "$PSScriptRoot\win.ps1"
$serverLog = "$env:USERPROFILE\projects\khadijah\logs\assistant_server.log"
$stamp = Join-Path $Scratch "take_lang_steps.log"
Set-Content $stamp "take started $(Get-Date -Format HH:mm:ss) $LinesFile"
function Note($m) { Add-Content $stamp "$(Get-Date -Format HH:mm:ss) $m" }
function SpeechWait($maxSec) {
  $start = Get-Date
  Start-Sleep 3
  while (((Get-Date) - $start).TotalSeconds -lt $maxSec) {
    $tail = Get-Content $serverLog -Tail 40
    $tts = $tail | Where-Object { $_ -match 'TTS chunk|LLM reply|Result: ok|Model:' } | Select-Object -Last 1
    if ($tts) {
      $t = [datetime]::ParseExact(($tts.Substring(11, 8)), "HH:mm:ss", $null)
      if (((Get-Date) - $t).TotalSeconds -gt 5 -and ((Get-Date) - $start).TotalSeconds -gt 8) { break }
    }
    Start-Sleep 2
  }
  Start-Sleep 2
}
function LogSize { (Get-Item $serverLog).Length }
function NewHeard($offset) {
  $fs = [System.IO.File]::Open($serverLog, 'Open', 'Read', 'ReadWrite')
  try { [void]$fs.Seek($offset, 'Begin'); $sr = New-Object System.IO.StreamReader($fs); $txt = $sr.ReadToEnd() } finally { $fs.Close() }
  return ($txt -match 'Heard:')
}
Add-Type -TypeDefinition @"
using System; using System.Text; using System.Runtime.InteropServices;
public class ObsMin {
 public delegate bool EnumProc(IntPtr h, IntPtr l);
 [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc p, IntPtr l);
 [DllImport("user32.dll")] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int c);
 public static void MinimizeObs() { EnumWindows((h,l)=>{ if (IsWindowVisible(h)) { var t=new StringBuilder(300); GetWindowText(h,t,300); if (t.ToString().StartsWith("OBS 3")) ShowWindow(h, 6); } return true; }, IntPtr.Zero); }
}
"@
function Say($text) {
  Note "say: $text"
  $off = LogSize
  & $win -Do say -Text $text -ClickX 898 -ClickY 1341 | Out-Null
  $ok = $false
  for ($i = 0; $i -lt 8; $i++) { Start-Sleep 2; if (NewHeard $off) { $ok = $true; break } }
  if (-not $ok) { Note "not heard, retrying"; $off = LogSize; & $win -Do say -Text $text -ClickX 898 -ClickY 1341 | Out-Null
    for ($i = 0; $i -lt 8; $i++) { Start-Sleep 2; if (NewHeard $off) { $ok = $true; break } } }
  if (-not $ok) { Note "STILL NOT HEARD"; throw "line not heard" }
  SpeechWait 70
}
$lines = Get-Content $LinesFile -Encoding UTF8 | Where-Object { $_.Trim() -ne "" }

$info = & $win -Do move -X 30 -Y 15 -W 2400 -H 1400
Note "window: $info"
if ($info -notmatch 'client (\d+)x' -or [int]$Matches[1] -lt 2300) { throw "window wrong size" }
& $win -Do key -Text "{F5}" -ClickX 2200 -ClickY 1000 | Out-Null
Start-Sleep 12
& $win -Do click -ClickX 119 -ClickY 171 | Out-Null
Start-Sleep 2
$bin = "C:\Program Files\obs-studio\bin\64bit"
Start-Process "$bin\obs64.exe" -WorkingDirectory $bin -ArgumentList '--profile','KhadijahDemo','--collection','KhadijahDemo','--startrecording','--disable-shutdown-check'
Start-Sleep 12
$rec = Get-ChildItem "$env:USERPROFILE\Videos\KhadijahDemo" -Filter *.mp4 | Where-Object { $_.LastWriteTime -gt (Get-Date).AddSeconds(-40) }
if (-not $rec) { throw "OBS did not start a file" }
[ObsMin]::MinimizeObs()
Start-Sleep 2
Note "recording started"
& $win -Do click -ClickX 119 -ClickY 171 | Out-Null
Start-Sleep 4
foreach ($l in $lines) { Say $l }
Start-Sleep 3
Note "steps finished"
Add-Type -AssemblyName Microsoft.VisualBasic
Add-Type -AssemblyName System.Windows.Forms
for ($try = 1; $try -le 4; $try++) {
  if (-not (Get-Process obs64 -ErrorAction SilentlyContinue)) { break }
  Get-Process obs64 -ErrorAction SilentlyContinue | ForEach-Object { [void]$_.CloseMainWindow() }
  Start-Sleep 4
  try { [Microsoft.VisualBasic.Interaction]::AppActivate("Active Outputs"); Start-Sleep 1; [System.Windows.Forms.SendKeys]::SendWait("{ENTER}") } catch { Note "no stop box (try $try)" }
  Start-Sleep 14
}
Note "obs left: $((Get-Process obs64 -ErrorAction SilentlyContinue | Measure-Object).Count)"

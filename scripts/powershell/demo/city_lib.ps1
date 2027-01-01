# Purpose: shared helpers for the City demo video take scripts (find and size her recording window, click by measured
#   place, type a line into her message box, wait until she has finished speaking, start and stop OBS).
# Owner: the owner. Version 1.0.0 (2026-11-16). Dot-source it: `. .\city_lib.ps1`. It only defines functions; nothing runs on load.
# Rules it keeps (CLAUDE.md): her page is opened only with chrome.exe; one Khadijah window; no click for a money card
#   or Network Doctor's Devices tab exists in it; WhatsApp is a look only; no Flush run is ever typed or confirmed here.

$script:CityRoot = "$env:USERPROFILE\projects\khadijah"
$script:ServerLog = Join-Path $script:CityRoot 'logs\assistant_server.log'
$script:ChromeExe = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$script:JobDir = "$env:USERPROFILE\Claude finished work\demo-video\city"
$script:BuilderLog = Join-Path $script:JobDir 'builder-log.txt'
$script:ObsBin = 'C:\Program Files\obs-studio\bin\64bit'
$script:ObsOut = "$env:USERPROFILE\Videos\KhadijahDemo"
$script:WinTitle = 'Khadijah'
# The window title is "Khadijah" and changes with the view ("Khadijah · System Applications"), so it is found by that start.
# The window is placed so that her page measures 2560 by 1481 screen pixels (1707 by 987 browser pixels at 150 percent).
$script:WinRect = @(-11, 0, 2582, 1536)
$script:RenderExpect = @(0, 45, 2560, 1481)

function Write-Step {
    <# Add one line with the clock time to the progress log. #>
    param([string]$Message)
    Add-Content -Path $script:BuilderLog -Value ("{0} {1}" -f (Get-Date -Format 'HH:mm'), $Message)
}

function Initialize-City {
    <# Load the Windows helper once per session and make this process DPI aware. #>
    if (-not ('CityWin' -as [type])) {
        Add-Type -AssemblyName System.Windows.Forms, System.Drawing
        Add-Type -TypeDefinition @"
using System; using System.Text; using System.Runtime.InteropServices;
public class CityWin {
 public delegate bool EnumProc(IntPtr h, IntPtr l);
 [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc p, IntPtr l);
 [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr p, EnumProc e, IntPtr l);
 [DllImport("user32.dll")] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
 [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr h, int x, int y, int w, int hh, bool r);
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
 [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
 [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
 [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L,T,R,B; }
 public static IntPtr FindExact(string cls, string title) { IntPtr f = IntPtr.Zero;
  EnumWindows((h,l)=>{ if (IsWindowVisible(h)) { var c=new StringBuilder(100); GetClassName(h,c,100); var t=new StringBuilder(300); GetWindowText(h,t,300);
   var ts=t.ToString(); if (c.ToString()==cls && (ts==title || ts.StartsWith(title+" "))) { f=h; return false; } } return true; }, IntPtr.Zero); return f; }
 public static string Render(IntPtr p) { string res=""; EnumChildWindows(p,(h,l)=>{ var c=new StringBuilder(100); GetClassName(h,c,100);
   if (c.ToString()=="Chrome_RenderWidgetHostHWND") { RECT r; GetWindowRect(h,out r); res=r.L+","+r.T+","+(r.R-r.L)+","+(r.B-r.T); } return true; }, IntPtr.Zero); return res; }
 public static void Click(int x, int y) { SetCursorPos(x,y); System.Threading.Thread.Sleep(150); mouse_event(2,0,0,0,UIntPtr.Zero); mouse_event(4,0,0,0,UIntPtr.Zero); }
 [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h, uint cmd);
 public static System.Collections.Generic.List<string> SmallOwned(IntPtr owner, string part) { var r=new System.Collections.Generic.List<string>();
  EnumWindows((h,l)=>{ if (IsWindowVisible(h) && GetWindow(h,4)==owner) { var t=new StringBuilder(300); GetWindowText(h,t,300); RECT q; GetWindowRect(h,out q);
   if (t.ToString().Contains(part) && (q.R-q.L)<900 && (q.B-q.T)<500) r.Add(h.ToInt64()+"|"+t+"|"+(q.R-q.L)+"x"+(q.B-q.T)); } return true; }, IntPtr.Zero); return r; }
 public static int CountStarting(string prefix) { int n=0;
  EnumWindows((h,l)=>{ if (IsWindowVisible(h)) { var c=new StringBuilder(100); GetClassName(h,c,100); var t=new StringBuilder(300); GetWindowText(h,t,300);
   if (c.ToString()=="Chrome_WidgetWin_1" && t.ToString().StartsWith(prefix)) n++; } return true; }, IntPtr.Zero); return n; }
 public static void MinimizeTitleStarting(string prefix) { EnumWindows((h,l)=>{ if (IsWindowVisible(h)) { var t=new StringBuilder(300); GetWindowText(h,t,300); if (t.ToString().StartsWith(prefix)) ShowWindow(h,6); } return true; }, IntPtr.Zero); }
}
"@
    }
    [void][CityWin]::SetProcessDPIAware()
}

function Get-CityHandle {
    <# The one recording window: Chrome class, title "Khadijah" or "Khadijah · <view>" (an app window, never the user's own tabbed window). #>
    Initialize-City
    return [CityWin]::FindExact('Chrome_WidgetWin_1', $script:WinTitle)
}

function Open-CityPage {
    <# Open her page in a Chrome app window with chrome.exe only. Closes an older recording window first. #>
    param([Parameter(Mandatory)][string]$Url)
    Initialize-City
    $old = Get-CityHandle
    if ($old -ne [IntPtr]::Zero) { [void][CityWin]::PostMessage($old, 0x10, [IntPtr]::Zero, [IntPtr]::Zero); Start-Sleep 3 }
    Start-Process -FilePath $script:ChromeExe -ArgumentList "--app=$Url"
    for ($i = 0; $i -lt 30; $i++) { Start-Sleep 1; if ((Get-CityHandle) -ne [IntPtr]::Zero) { break } }
    Start-Sleep 6
    Set-CityWindow
}

function Close-CityPage {
    <# Close the recording window (never any other Chrome window). #>
    Initialize-City
    $h = Get-CityHandle
    if ($h -ne [IntPtr]::Zero) { [void][CityWin]::PostMessage($h, 0x10, [IntPtr]::Zero, [IntPtr]::Zero) }
}

function Set-CityWindow {
    <# Place the window and check that her page measures 2560 by 1481 (give or take one pixel). #>
    $h = Get-CityHandle
    if ($h -eq [IntPtr]::Zero) { throw 'no Khadijah recording window' }
    [void][CityWin]::ShowWindow($h, 9)
    Start-Sleep 1
    [void][CityWin]::MoveWindow($h, $script:WinRect[0], $script:WinRect[1], $script:WinRect[2], $script:WinRect[3], $true)
    Start-Sleep 2
    [void][CityWin]::SetForegroundWindow($h)
    Start-Sleep 1
    $r = [CityWin]::Render($h).Split(',') | ForEach-Object { [int]$_ }
    $ok = ($r[0] -eq 0) -and ($r[1] -eq 45) -and ([math]::Abs($r[2] - 2560) -le 1) -and ([math]::Abs($r[3] - 1481) -le 1)
    if (-not $ok) { throw "page area is $($r -join ',') not 0,45,2560,1481" }
    return ($r -join ',')
}

function Set-CityFocus {
    <# Bring the recording window to the front and check it is there; if Windows will not give it the front, press Alt
       once and try again (no click, so nothing else is touched). #>
    $h = Get-CityHandle
    if ($h -eq [IntPtr]::Zero) { throw 'no Khadijah recording window' }
    for ($i = 0; $i -lt 3; $i++) {
        [void][CityWin]::SetForegroundWindow($h)
        Start-Sleep -Milliseconds 300
        if ([CityWin]::GetForegroundWindow() -eq $h) { return }
        [System.Windows.Forms.SendKeys]::SendWait('%')   # an Alt press lets Windows hand over the front
        Start-Sleep -Milliseconds 300
    }
    if ([CityWin]::GetForegroundWindow() -ne $h) { throw 'could not bring the recording window to the front' }
}

function Invoke-CityClick {
    <# Click at a spot given in screen pixels of the 2000-wide measuring picture (x and y times 1.28 = real pixels). #>
    param([double]$X, [double]$Y)
    Set-CityFocus
    [CityWin]::Click([int]($X * 1.28), [int]($Y * 1.28))
}

function Move-CityCursorAway {
    <# Park the cursor on an empty part of the picture, out of the text boxes. #>
    [void][CityWin]::SetCursorPos(700, 1300)
}

function Save-CityShot {
    <# Save the whole laptop screen as a picture; Crop is optional x,y,w,h in real pixels. #>
    param([Parameter(Mandatory)][string]$Path, [int[]]$Crop)
    Initialize-City
    $b = New-Object System.Drawing.Bitmap 2560, 1600
    $g = [System.Drawing.Graphics]::FromImage($b)
    $g.CopyFromScreen(0, 0, 0, 0, $b.Size)
    $g.Dispose()
    if ($Crop) {
        $c = $b.Clone((New-Object System.Drawing.Rectangle $Crop[0], $Crop[1], $Crop[2], $Crop[3]), $b.PixelFormat)
        $c.Save($Path); $c.Dispose()
    } else { $b.Save($Path) }
    $b.Dispose()
}

function Get-LogSize { return (Get-Item $script:ServerLog).Length }

function Read-LogFrom {
    <# The server log text added after a byte offset (the log is read by offset, never dumped). #>
    param([long]$Offset)
    $fs = [System.IO.File]::Open($script:ServerLog, 'Open', 'Read', 'ReadWrite')
    try {
        [void]$fs.Seek($Offset, 'Begin')
        $sr = New-Object System.IO.StreamReader($fs, [System.Text.Encoding]::UTF8)
        return $sr.ReadToEnd()
    } finally { $fs.Close() }
}

function Send-CityLine {
    <# Type one line into her message box and press Enter; wait for her to be heard, then to finish speaking.
       Returns an object with the typed line, her logged reply text, and the speech wait in seconds. #>
    param([Parameter(Mandatory)][string]$Text, [int]$MaxSpeechSeconds = 90, [switch]$NoSpeech)
    $off = Get-LogSize
    for ($attempt = 1; $attempt -le 2; $attempt++) {
        Invoke-CityClick -X 900 -Y 1115
        [System.Windows.Forms.SendKeys]::SendWait('^a')
        Start-Sleep -Milliseconds 200
        Set-Clipboard -Value $Text
        Start-Sleep -Milliseconds 300
        [System.Windows.Forms.SendKeys]::SendWait('^v')
        Start-Sleep -Milliseconds 400
        [System.Windows.Forms.SendKeys]::SendWait('{ENTER}')
        $heard = $false
        for ($i = 0; $i -lt 8; $i++) {
            Start-Sleep 2
            if ((Read-LogFrom $off) -match '  Heard:') { $heard = $true; break }
        }
        if ($heard) { break }
        Write-Step "line not heard, retry: $Text"
    }
    if (-not $heard) { throw "line not heard: $Text" }
    Move-CityCursorAway
    $waited = Wait-Speech -Offset $off -MaxSeconds $MaxSpeechSeconds -NoSpeech:$NoSpeech
    $log = Read-LogFrom $off
    $reply = ''
    if ($log -match '(?m)LLM reply: \d+ chars \| (.*)$') { $reply = $Matches[1].Trim() }
    elseif ($log -match '(?m)\(summary\) \| (.*)$') { $reply = $Matches[1].Trim() }
    elseif ($log -match '(?m)^\S+ \S+ O   Khadijah: (?!\d+ chars sent)(.*)$') { $reply = $Matches[1].Trim() }
    return [pscustomobject]@{ Typed = $Text; Reply = $reply; Waited = $waited }
}

function Get-PillGold {
    <# Count gold pixels in the state word of her pill (THINKING and TALKING are gold, STANDBY is grey). #>
    Initialize-City
    $b = New-Object System.Drawing.Bitmap 200, 40
    $g = [System.Drawing.Graphics]::FromImage($b)
    $g.CopyFromScreen(2180, 118, 0, 0, $b.Size)
    $g.Dispose()
    $n = 0
    for ($x = 0; $x -lt 200; $x += 2) {
        for ($y = 0; $y -lt 40; $y += 2) {
            $p = $b.GetPixel($x, $y)
            if ($p.R -gt 170 -and $p.G -gt 120 -and $p.B -lt 110 -and ($p.R - $p.B) -gt 90) { $n++ }
        }
    }
    $b.Dispose()
    return $n
}

function Wait-Speech {
    <# Wait until she has finished: her pill goes back to STANDBY (no gold in the state word) and stays so for 2.5 seconds.
       The speech chunks in the server log are not used for this: her page starts playing a few seconds after a chunk
       arrives, so the log ends early. #>
    param([long]$Offset, [int]$MaxSeconds = 90, [switch]$NoSpeech)
    $start = Get-Date
    Start-Sleep 3
    $quiet = 0
    while (((Get-Date) - $start).TotalSeconds -lt $MaxSeconds) {
        if ((Get-PillGold) -lt 10) { $quiet++ } else { $quiet = 0 }
        if ($quiet -ge 5) { break }
        Start-Sleep -Milliseconds 500
    }
    return [int]((Get-Date) - $start).TotalSeconds
}

function Start-ObsRecording {
    <# Start OBS (profile and collection KhadijahDemo) already recording, then minimize its window. Returns the file. #>
    if (Get-Process obs64 -ErrorAction SilentlyContinue) { throw 'OBS is already running' }
    $before = Get-Date
    Start-Process -FilePath "$script:ObsBin\obs64.exe" -WorkingDirectory $script:ObsBin `
        -ArgumentList '--profile', 'KhadijahDemo', '--collection', 'KhadijahDemo', '--startrecording', '--disable-shutdown-check'
    $rec = $null
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep 1
        $rec = Get-ChildItem $script:ObsOut -Filter *.mp4 -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $before.AddSeconds(-2) } | Select-Object -First 1
        if ($rec) { break }
    }
    if (-not $rec) { throw 'OBS did not start a file' }
    Start-Sleep 3
    [CityWin]::MinimizeTitleStarting('OBS 3')
    Start-Sleep 1
    Set-CityFocus
    Move-CityCursorAway
    return $rec.FullName
}

function Stop-ObsRecording {
    <# Stop the recording and close OBS the way that finishes the file (close box, then Enter on the stop question). #>
    Add-Type -AssemblyName Microsoft.VisualBasic
    for ($try = 1; $try -le 4; $try++) {
        if (-not (Get-Process obs64 -ErrorAction SilentlyContinue)) { break }
        Get-Process obs64 -ErrorAction SilentlyContinue | ForEach-Object { [void]$_.CloseMainWindow() }
        Start-Sleep 4
        try {
            [Microsoft.VisualBasic.Interaction]::AppActivate('Active Outputs')
            Start-Sleep 1
            [System.Windows.Forms.SendKeys]::SendWait('{ENTER}')
        } catch { Write-Step "no stop box (try $try)" }
        Start-Sleep 12
    }
    $left = (Get-Process obs64 -ErrorAction SilentlyContinue | Measure-Object).Count
    Write-Step "OBS processes left: $left"
    return $left
}

# ---- marks: where each step falls in the recording, for the build script -------------------------------------------

function Start-Marks {
    <# Begin a list of marks; time zero is when OBS made its file. #>
    param([Parameter(Mandatory)][string]$Name, [Parameter(Mandatory)][string]$RecordingFile)
    $script:Marks = New-Object System.Collections.ArrayList
    $script:MarksName = $Name
    $script:MarksFile = $RecordingFile
    $script:MarksZero = (Get-Item $RecordingFile).CreationTime
}

function Add-Mark {
    <# Note a step with its seconds since the recording began. #>
    param([Parameter(Mandatory)][string]$Step, [hashtable]$Extra = @{})
    $row = [ordered]@{ step = $Step; at = [math]::Round(((Get-Date) - $script:MarksZero).TotalSeconds, 1) }
    foreach ($k in $Extra.Keys) { $row[$k] = $Extra[$k] }
    [void]$script:Marks.Add([pscustomobject]$row)
    Write-Step ("{0}: {1} at {2}s" -f $script:MarksName, $Step, $row.at)
}

function Save-Marks {
    <# Write the marks beside the other job files; a new name each run, so nothing is overwritten. #>
    $dir = Join-Path $script:JobDir 'takes'
    New-Item -ItemType Directory -Force $dir | Out-Null
    $path = Join-Path $dir ("{0}-{1}.json" -f $script:MarksName, (Get-Date -Format 'yyyyMMdd-HHmmss'))
    [pscustomobject]@{ take = $script:MarksName; recording = $script:MarksFile; marks = $script:Marks } |
        ConvertTo-Json -Depth 6 | Set-Content -Path $path -Encoding UTF8
    return $path
}

# ---- looks: measured spots (2000-wide measuring picture) -----------------------------------------------------------

$script:Menu = @{ home = 80; financial = 134; market = 188; system = 242; personal = 296; claude = 350; google = 404;
    cartagena = 458; drone = 511; calendar = 583; tasks = 637; whatsapp = 691 }

function Open-Place {
    <# Click a place in the menu. The money place (Financial Engines) is not in this list on purpose; WhatsApp is a look
       only (the owner's order 2026-11-16), never a click inside the card. #>
    param([Parameter(Mandatory)][ValidateSet('home', 'market', 'system', 'personal', 'claude', 'google', 'cartagena', 'drone', 'calendar', 'tasks', 'whatsapp')][string]$Place)
    Invoke-CityClick 150 $script:Menu[$Place]
    Move-CityCursorAway
}

function Open-FirstCard {
    <# Click the first card in the list at the right of a place (Reverse Engineer, Sports Teams, Local News,
       Google News and Claude Usage are each the first and only safe one in their place). #>
    Invoke-CityClick 1640 351
    Move-CityCursorAway
}

function Open-SystemCard {
    <# System Applications list: Flush System Resources or Network Doctor only. #>
    param([Parameter(Mandatory)][ValidateSet('flush', 'networkdoctor')][string]$Card)
    if ($Card -eq 'flush') { Invoke-CityClick 1670 693 } else { Invoke-CityClick 1640 828 }
    Move-CityCursorAway
}

function Hold {
    <# Stay on a view for some seconds, closing Chrome's translate bubble if it shows. #>
    param([double]$Seconds)
    $end = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $end) { Close-TranslateBubble; Start-Sleep -Milliseconds 400 }
}

function Close-TranslateBubble {
    <# Chrome offers to translate a page that holds Spanish. Close that small bubble, but only a small window owned by
       the recording window (never another Chrome window); no setting is changed. #>
    Initialize-City
    $owner = Get-CityHandle
    if ($owner -eq [IntPtr]::Zero) { return }
    foreach ($w in [CityWin]::SmallOwned($owner, 'Translate')) {
        [void][CityWin]::PostMessage([IntPtr][long]($w.Split('|')[0]), 0x10, [IntPtr]::Zero, [IntPtr]::Zero)
    }
}

function Test-OneKhadijahWindow {
    <# True when exactly one recording window exists and no other Chrome window carries her name. #>
    Initialize-City
    return ([CityWin]::CountStarting('Khadijah') -eq 1)
}

function Wait-LogLine {
    <# Wait until a pattern shows in the server log after an offset; return the line or $null at the time limit. #>
    param([long]$Offset, [string]$Pattern, [int]$MaxSeconds)
    $end = (Get-Date).AddSeconds($MaxSeconds)
    while ((Get-Date) -lt $end) {
        $m = [regex]::Match((Read-LogFrom $Offset), $Pattern)
        if ($m.Success) { return $m.Value }
        Start-Sleep 3
    }
    return $null
}

function Invoke-WarmPlaces {
    <# Visit every place once before the camera starts, so each place's footage is loaded when the camera sees it. #>
    foreach ($p in 'market', 'system', 'personal', 'claude', 'google', 'cartagena', 'drone') { Open-Place $p; Hold 3 }
    Open-Place 'home'
    Hold 2
}

$Scratch = "$env:USERPROFILE\Claude finished work\demo-video"
New-Item -ItemType Directory -Force $Scratch | Out-Null
$win = "$PSScriptRoot\win.ps1"
$serverLog = "$env:USERPROFILE\projects\khadijah\logs\assistant_server.log"
$stamp = Join-Path $Scratch "take_english_steps.log"
Set-Content $stamp "take started $(Get-Date -Format HH:mm:ss)"
function Note($m) { Add-Content $stamp "$(Get-Date -Format HH:mm:ss) $m" }

function Section($y) { & $win -Do click -ClickX 119 -ClickY $y | Out-Null; Start-Sleep -Milliseconds 1800 }
function Card($y, $cx, $cy, $hold) { Section $y; & $win -Do click -ClickX $cx -ClickY $cy | Out-Null; Start-Sleep $hold }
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
function Say($text) { Note "say: $text"; & $win -Do say -Text $text -ClickX 898 -ClickY 1341 | Out-Null; SpeechWait 120 }

# OBS start
$bin = "C:\Program Files\obs-studio\bin\64bit"
Start-Process "$bin\obs64.exe" -WorkingDirectory $bin -ArgumentList '--profile','KhadijahDemo','--collection','KhadijahDemo','--startrecording','--disable-shutdown-check'
Start-Sleep 12
Note "recording started"
& $win -Do click -ClickX 119 -ClickY 171 | Out-Null   # Home
& $win -Do click -ClickX 1100 -ClickY 1000 | Out-Null  # park the pointer on empty background
Start-Sleep 5                                          # row 1: the look
Say "As Salaam Alaikum, Khadijah."                     # row 2
Say "How many features do you have"                    # row 3
foreach ($y in 328, 380, 432, 485, 537, 590) { Section $y; Start-Sleep 1 }   # row 4: section pages
Card 328 502 475 56                                     # row 5: Network Doctor (look)
Card 328 536 404 6                                     # row 6: Flush list (look, not run)
Card 275 504 197 2                                     # row 7: Reverse Engineer
& $win -Do say -Text "https://example.com" -ClickX 1285 -ClickY 258 | Out-Null
Start-Sleep 1
& $win -Do click -ClickX 797 -ClickY 356 | Out-Null
Start-Sleep 40
Card 380 523 197 25                                    # row 8: Sports Teams (look)
Card 537 502 198 22                                    # row 9: Local News (look, loaded before she speaks)
Say "What is the weather today"
Section 669; Start-Sleep 3                             # row 10: Calendar
Say "What is on my calendar this week"
Section 723; Start-Sleep 2                             # row 11: Tasks
Say "Read my tasks"
Card 485 488 198 3
Card 432 488 198 4
Section 775; Start-Sleep 3                             # row 13: WhatsApp (look)
Section 171; Start-Sleep 1                             # row 14-16: Home
Say "Which model are you using"
Say "How do you say thank you in Swahili"
Say "Thank you, Khadijah."
Start-Sleep 3
Note "steps finished"

# stop OBS: ask it to close, then confirm the stop-and-exit box
Get-Process obs64 -ErrorAction SilentlyContinue | ForEach-Object { [void]$_.CloseMainWindow() }
Start-Sleep 3
Add-Type -AssemblyName Microsoft.VisualBasic
Add-Type -AssemblyName System.Windows.Forms
try { [Microsoft.VisualBasic.Interaction]::AppActivate("Active Outputs"); Start-Sleep 1; [System.Windows.Forms.SendKeys]::SendWait("{ENTER}") } catch { Note "no stop box: $_" }
Start-Sleep 20
Note "obs left: $((Get-Process obs64 -ErrorAction SilentlyContinue | Measure-Object).Count)"

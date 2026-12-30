# Purpose: record one third of the English part of the City demo video (demo-video.md section 4.1, short version) with OBS.
#          The three thirds are recorded as separate takes, each on its own hidden hour setting (decimal hours):
#          third 1 day (hour=12), third 2 dusk (hour=16.95, about 1657), third 3 night (hour=22), then spliced in order.
# Owner: maintainer. Version 1.2.0 (2026-11-16; 1.2.0: three thirds on three hours; 1.1.0: short holds, no Flush run).
# Run:   powershell -File scripts\powershell\demo\city_take_english.ps1 -Third 1   (then 2, then 3)
#        extra switches: -IncludeNetworkDoctor, -IncludeReverseEngineer, -IncludeWhatsApp (all off by default)
# Third 1: her title (plays on a reload), opening look, greeting, what can you do, the place walk.
# Third 2: [Network Doctor], [Reverse Engineer], Philly Sports, Cartagena News with the weather line, Calendar with its
#          line, Tasks with its line.
# Third 3: Google News, Claude Usage, [WhatsApp], the Flush list look (nothing typed, no "go"), Home with the model line, the
#          Swahili line and the goodbye.
# Needs: her running on 8340; the planet picked (G pressed once, off camera); Narrate off; speaker on; mic off;
#        no other Khadijah page. Thirds 2 and 3 skip her title with a click before the camera starts.
# Safe to run twice: it opens a fresh window, makes a new OBS file and a new marks file each time and never deletes
# anything. Importing or reading it runs nothing (dot-source guard at the foot).
# Never opened: Network Doctor's Devices tab and the money cards (no click for them exists in city_lib.ps1).
# Switches: -IncludeNetworkDoctor (its tool is blocked by Windows Application Control on this laptop),
#   -IncludeReverseEngineer (its card is empty until a read has been made), -IncludeWhatsApp (a look only, never a click inside).
param(
    [Parameter(Mandatory)][ValidateSet(1, 2, 3)][int]$Third,
    [switch]$IncludeNetworkDoctor,
    [switch]$IncludeReverseEngineer,
    [switch]$IncludeWhatsApp
)

. "$PSScriptRoot\city_lib.ps1"

$script:ThirdHour = @{ 1 = '12'; 2 = '16.95'; 3 = '22' }

function Invoke-EnglishThird {
    Initialize-City
    if (Get-Process obs64 -ErrorAction SilentlyContinue) { throw 'OBS is already running' }
    $url = "http://localhost:8340/city/home/?hour=$($script:ThirdHour[$Third])"
    Open-CityPage -Url $url | Out-Null
    if (-not (Test-OneKhadijahWindow)) { throw 'more than one Khadijah window' }
    if ($Third -ne 1) { Invoke-CityClick 550 1000; Move-CityCursorAway; Hold 3 }   # skip her title before the camera starts
    Invoke-WarmPlaces   # footage loaded before the camera starts
    $rec = Start-ObsRecording
    Start-Marks -Name "english$Third" -RecordingFile $rec
    $lines = New-Object System.Collections.ArrayList
    try {
        Add-Mark 'take-starts'
        if ($Third -eq 1) { Invoke-Third1 $lines }
        if ($Third -eq 2) { Invoke-Third2 $lines }
        if ($Third -eq 3) { Invoke-Third3 $lines }
        Hold 1.5
        Add-Mark 'third-done'
    } finally {
        $left = Stop-ObsRecording
        $path = Save-Marks
        $linesPath = $path -replace '\.json$', '-lines.json'
        $lines | ConvertTo-Json -Depth 4 | Set-Content -Path $linesPath -Encoding UTF8
        Write-Step "english third $Third saved: $rec ; marks $path ; obs left $left"
    }
}

function Invoke-Third1 {
    param($Lines)
    # row 1: her title, then Home by day; reload so the title runs on camera
    Set-CityFocus
    [System.Windows.Forms.SendKeys]::SendWait('{F5}')
    Add-Mark 'reload-title-starts'
    Hold 6
    Add-Mark 'home-look-starts'
    Hold 8.5      # the opening text (3 s) and the day-and-night caption (4 s) are added over this stretch in the build
    [void][CityWin]::SetCursorPos([int](459 * 1.28), [int](678 * 1.28))   # point at Philly Sports Teams: it lights
    Hold 2
    Move-CityCursorAway
    Add-Mark 'row1-done'
    Add-Line $Lines 'row2' 'As Salaam Alaikum, Khadijah.'
    Add-Line $Lines 'row3' 'What can you do'
    # row 4: the places, about 3 seconds each (the footage fades in over about a second), no card opened
    Add-Mark 'row4-starts'
    foreach ($p in 'market', 'system', 'personal', 'claude', 'google', 'cartagena', 'drone') { Open-Place $p; Hold 3 }
    Add-Mark 'row4-done'
}

function Invoke-Third2 {
    param($Lines)
    Hold 1
    if ($IncludeNetworkDoctor) {
        Open-Place 'system'; Hold 1.5
        Open-SystemCard 'networkdoctor'
        Add-Mark 'row5-starts'
        Hold 8
    }
    if ($IncludeReverseEngineer) {
        Open-Place 'market'; Hold 1.5
        Open-FirstCard
        Add-Mark 'row7-starts'
        Hold 3
    }
    Open-Place 'personal'; Hold 1.5
    Open-FirstCard
    Add-Mark 'row8-starts'
    Hold 5
    Open-Place 'cartagena'; Hold 1.5
    Open-FirstCard
    Add-Mark 'row9-starts'
    Hold 3
    Open-Place 'home'; Hold 1
    Add-Line $Lines 'row9-weather' 'What is the weather in Cartagena'
    Open-Place 'calendar'; Hold 2
    Add-Line $Lines 'row10-calendar' 'What is on my calendar this week'
    Open-Place 'tasks'; Hold 2
    Add-Line $Lines 'row11-tasks' 'Read my tasks'
}

function Invoke-Third3 {
    param($Lines)
    Hold 1
    Open-Place 'google'; Hold 1.5
    Open-FirstCard
    Add-Mark 'row12-google-news'
    Hold 3
    Open-Place 'claude'; Hold 1.5
    Open-FirstCard
    Add-Mark 'row12-claude-usage'
    Hold 3
    if ($IncludeWhatsApp) {
        Open-Place 'whatsapp'; Hold 1
        Save-CityShot (Join-Path $script:JobDir 'takes\whatsapp-look-at-take.png')
        Add-Mark 'row12-whatsapp'
        Hold 4
    }
    # Flush System Resources: the list look only (no "go", nothing typed)
    Open-Place 'system'; Hold 1.5
    Open-SystemCard 'flush'
    Add-Mark 'row6-list-starts'
    Hold 4
    Open-Place 'home'; Hold 1.5
    Add-Line $Lines 'row13-model' 'Which model are you using'
    Add-Line $Lines 'row14-swahili' 'How do you say thank you in Swahili'
    Add-Line $Lines 'row15-goodbye' 'Thank you, Khadijah.'
}

function Add-Line {
    <# Send one line, note when it was typed and when she finished, keep her logged reply. #>
    param($List, [string]$Step, [string]$Text)
    Add-Mark "$Step-typed"
    $r = Send-CityLine -Text $Text
    Add-Mark "$Step-spoken" @{ typed = $Text; reply = $r.Reply }
    [void]$List.Add($r)
}

if ($MyInvocation.InvocationName -ne '.') { Invoke-EnglishThird }

# Purpose: the trial of demo-video.md section 5 for typed lines: send the first Spanish line, the first Portuguese line and
#          the model line to her on the real page while OBS records the computer's sound, then save marks so each
#          spoken answer can be cut out and checked by speech to text.
# Owner: maintainer. Version 1.0.0 (2026-11-16).
# Run:   powershell -File scripts\powershell\demo\city_trial_lines.ps1
# Safe to run twice; runs nothing when dot-sourced.
param([string]$Url = 'http://localhost:8340/city/home/?hour=12')

. "$PSScriptRoot\city_lib.ps1"

function Invoke-TrialLines {
    Initialize-City
    if (Get-Process obs64 -ErrorAction SilentlyContinue) { throw 'OBS is already running' }
    $all = Get-Content (Join-Path $PSScriptRoot 'city_lines.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $typed = @($all.es[0], $all.pt[0], 'Which model are you using')
    Open-CityPage -Url $Url | Out-Null
    if (-not (Test-OneKhadijahWindow)) { throw 'more than one Khadijah window' }
    $rec = Start-ObsRecording
    Start-Marks -Name 'trial' -RecordingFile $rec
    $rows = New-Object System.Collections.ArrayList
    try {
        Hold 2
        # the window title changes with the view; check that OBS stays on her window through a change
        Open-Place 'system'
        Add-Mark 'title-change-system'
        Hold 4
        Open-Place 'home'
        Add-Mark 'title-change-home'
        Hold 3
        $n = 0
        foreach ($t in $typed) {
            $n++
            Add-Mark "line$n-typed"
            $r = Send-CityLine -Text $t
            Add-Mark "line$n-spoken" @{ typed = $t; reply = $r.Reply }
            [void]$rows.Add($r)
        }
        Hold 2
    } finally {
        $left = Stop-ObsRecording
        $path = Save-Marks
        $rows | ConvertTo-Json -Depth 4 | Set-Content -Path ($path -replace '\.json$', '-lines.json') -Encoding UTF8
        Write-Step "trial lines saved: $rec ; marks $path ; obs left $left"
    }
}

if ($MyInvocation.InvocationName -ne '.') { Invoke-TrialLines }

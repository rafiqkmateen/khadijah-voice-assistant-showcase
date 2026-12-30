# Purpose: record the Spanish or the Portuguese part of the City demo video (demo-video.md sections 4.2 and 4.3, lines 1 and 2 only) with OBS.
# Owner: maintainer. Version 1.1.0 (2026-11-16: two lines per language, lines 1 and 2) (2026-11-16).
# Run:   powershell -File scripts\powershell\demo\city_take_lang.ps1 -Language es    (or pt)
# Needs: the same state as city_take_english.ps1. The typed lines are read from city_lines.json (UTF-8).
# Safe to run twice (fresh window, new OBS file, new marks file, nothing deleted). Runs nothing when dot-sourced.
param(
    [Parameter(Mandatory)][ValidateSet('es', 'pt')][string]$Language,
    [string]$Url = 'http://localhost:8340/city/home/?hour=22'
)

. "$PSScriptRoot\city_lib.ps1"

function Invoke-LanguageTake {
    Initialize-City
    if (Get-Process obs64 -ErrorAction SilentlyContinue) { throw 'OBS is already running' }
    $all = Get-Content (Join-Path $PSScriptRoot 'city_lines.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $typed = @($all.$Language)
    if ($typed.Count -ne 2) { throw "expected 2 lines for $Language" }
    Open-CityPage -Url $Url | Out-Null
    if (-not (Test-OneKhadijahWindow)) { throw 'more than one Khadijah window' }
    Invoke-CityClick 550 1000; Move-CityCursorAway; Hold 3   # skip her title before the camera starts
    Invoke-WarmPlaces   # footage loaded before the camera starts
    $rec = Start-ObsRecording
    Start-Marks -Name $Language -RecordingFile $rec
    $lines = New-Object System.Collections.ArrayList
    try {
        # no reload: the part opens on Home, already loaded, with her planet in the pill (the night third, hour=22)
        Hold 2
        Add-Mark 'part-starts'
        $n = 0
        foreach ($t in $typed) {
            $n++
            Add-Mark "line$n-typed"
            $r = Send-CityLine -Text $t
            Add-Mark "line$n-spoken" @{ typed = $t; reply = $r.Reply }
            [void]$lines.Add($r)
        }
        Hold 2
        Add-Mark 'part-done'
    } finally {
        $left = Stop-ObsRecording
        $path = Save-Marks
        $lines | ConvertTo-Json -Depth 4 | Set-Content -Path ($path -replace '\.json$', '-lines.json') -Encoding UTF8
        Write-Step "$Language take saved: $rec ; marks $path ; obs left $left"
    }
}

if ($MyInvocation.InvocationName -ne '.') { Invoke-LanguageTake }

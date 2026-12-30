# wait-back-up.ps1 - after a Save restarts the assistant, wait until it answers again (screenshot fix 8, 2026-12-15).
# Dot-sourced by open-settings.ps1 beside it. Read only: it stops nothing and starts nothing.
#   Wait-BackUp -OldIds <process ids of the old server> -Url <health address>
#       [-GoneSeconds 60] [-UpSeconds 180] [-Every 2] [-Server <this folder's server.py> -Port <n>]
# First every old server process must have gone (the start script closes it), so the old server's own
# answer is never taken for the new one; then the health address must answer 200. With -Server, that
# file's own server must also be the one listening on the port, started after the old one (step 19,
# notes item 8): another program on the port never counts.
# Returns 'up', 'stuck' (an old process is still there after GoneSeconds) or 'timeout' (no 200 in UpSeconds).

function Test-HealthAnswer([string]$Url) {
    try {
        $ask = [Net.HttpWebRequest]::Create($Url)
        $ask.Proxy = $null
        $ask.Timeout = 3000
        $answer = $ask.GetResponse()
        try { return [int]$answer.StatusCode -eq 200 } finally { $answer.Close() }
    } catch { return $false }
}

function Test-OwnServerListening([string]$Server, [int]$Port, [int[]]$OldIds) {
    $owners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique)
    foreach ($id in $owners) {
        if ($OldIds -contains $id) { continue }
        $p = Get-CimInstance Win32_Process -Filter "ProcessId = $id" -ErrorAction SilentlyContinue
        if ($p -and $p.CommandLine -and
            $p.CommandLine.IndexOf($Server, [StringComparison]::OrdinalIgnoreCase) -ge 0) { return $true }
    }
    return $false
}

function Wait-BackUp([int[]]$OldIds = @(), [string]$Url, [int]$GoneSeconds = 60, [int]$UpSeconds = 180,
        [double]$Every = 2, [string]$Server = '', [int]$Port = 0) {
    $until = (Get-Date).AddSeconds($GoneSeconds)
    while (@($OldIds | Where-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue }).Count -gt 0) {
        if ((Get-Date) -ge $until) { return 'stuck' }
        Start-Sleep -Milliseconds 250
    }
    $until = (Get-Date).AddSeconds($UpSeconds)
    while ($true) {
        if ((-not $Server -or (Test-OwnServerListening $Server $Port $OldIds)) -and
            (Test-HealthAnswer $Url)) { return 'up' }
        if ((Get-Date) -ge $until) { return 'timeout' }
        Start-Sleep -Milliseconds ([int]($Every * 1000))
    }
}

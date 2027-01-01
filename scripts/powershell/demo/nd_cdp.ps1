param(
  [int]$Port = 9333,
  [string]$UrlPrefix = "http://127.0.0.1:8777",
  [string]$Expression = "document.getElementById('go').click()"
)
# Purpose: run one line of script inside the demo's throwaway Chrome page (the Run a full check
# click, a title change, a read of the state text) over Chrome's own debugging port, so no mouse
# or keyboard event is sent to the screen. Prints the value the line returned.
# Owner: the owner. Version 0.2.1 (0.2.1: reads a long reply whole; 0.2.0: picks the page by its address, returns the value;
# 0.1.0: first version, 2026-11-18). The port listens on this computer only and belongs to the
# throwaway Chrome profile, never to his own Chrome.
$tabs = Invoke-RestMethod "http://127.0.0.1:$Port/json" -TimeoutSec 5
$page = $tabs | Where-Object { $_.type -eq "page" -and $_.url.StartsWith($UrlPrefix) } | Select-Object -First 1
if (-not $page) { "no page at $UrlPrefix on port $Port"; exit 1 }
$ws = New-Object System.Net.WebSockets.ClientWebSocket
$ws.ConnectAsync([Uri]$page.webSocketDebuggerUrl, [Threading.CancellationToken]::None).Wait()
$msg = @{ id = 1; method = "Runtime.evaluate"; params = @{ expression = $Expression; returnByValue = $true } } |
  ConvertTo-Json -Compress -Depth 5
$bytes = [Text.Encoding]::UTF8.GetBytes($msg)
$ws.SendAsync([ArraySegment[byte]]$bytes, "Text", $true, [Threading.CancellationToken]::None).Wait()
$buf = New-Object byte[] 8192
$all = New-Object System.IO.MemoryStream
do {  # a long reply arrives in pieces
  $res = $ws.ReceiveAsync([ArraySegment[byte]]$buf, [Threading.CancellationToken]::None).Result
  $all.Write($buf, 0, $res.Count)
} until ($res.EndOfMessage)
$reply = [Text.Encoding]::UTF8.GetString($all.ToArray()) | ConvertFrom-Json
$ws.Dispose()
if ($reply.result.result.PSObject.Properties.Name -contains "value") { [string]$reply.result.result.value } else { "" }

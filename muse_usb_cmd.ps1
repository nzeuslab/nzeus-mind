# Muse S Athena USB command tester.
# Sends ONE plain-text Muse command at a time over the USB serial port,
# saves every byte the headband sends back, then asks "v1" (version) to
# check the headband is still healthy before the next command.
#
# Example:
#   powershell -ExecutionPolicy Bypass -File muse_usb_cmd.ps1 -Commands s -Listen 2
#   powershell -ExecutionPolicy Bypass -File muse_usb_cmd.ps1 -Commands d,h -Listen 3
param(
  [string[]]$Commands,          # commands to send, in order (e.g. s, d, h)
  [double]$Listen = 2,          # seconds to listen after each command
  [string]$Port = 'COM16',
  [string]$OutDir = "$PSScriptRoot\logs"
)

# Read everything that arrives for $seconds and return it as a byte array
function Read-For($p, $seconds) {
  $buf = New-Object System.Collections.Generic.List[byte]
  $end = (Get-Date).AddSeconds($seconds)
  while ((Get-Date) -lt $end) {
    $n = $p.BytesToRead
    if ($n -gt 0) { $b = New-Object byte[] $n; [void]$p.Read($b, 0, $n); $buf.AddRange($b) }
    Start-Sleep -Milliseconds 20
  }
  return ,$buf.ToArray()
}

# Send one plain-text command ending in a newline (the form that worked for v1)
function Send-Cmd($p, $text) {
  $bytes = [System.Text.Encoding]::ASCII.GetBytes("$text`n")
  $p.Write($bytes, 0, $bytes.Length)
}

# Show bytes as readable text (non-printable bytes become '.')
function Show-Text($arr) {
  -join ($arr | ForEach-Object { if ($_ -ge 32 -and $_ -lt 127 -or $_ -eq 10) { [char]$_ } else { '.' } })
}

# When run with -File, "a,b,c" arrives as one string: split it into separate commands
$Commands = @($Commands | ForEach-Object { $_ -split ',' } | Where-Object { $_ -ne '' })

New-Item -ItemType Directory -Force $OutDir | Out-Null
$stamp = Get-Date -Format 'yyyy-MM-dd_HHmmss'

$p = New-Object System.IO.Ports.SerialPort $Port, 115200
$p.DtrEnable = $true; $p.RtsEnable = $true
$p.ReadBufferSize = 1MB          # room for a data stream
$p.Open()
$p.DiscardInBuffer()

foreach ($c in $Commands) {
  Send-Cmd $p $c
  $reply = Read-For $p $Listen
  $safe = ($c -replace '[^A-Za-z0-9]', '_')
  $file = Join-Path $OutDir "${stamp}_cmd-$safe.bin"
  [IO.File]::WriteAllBytes($file, $reply)

  "=== Sent: '$c'  -> $($reply.Length) bytes in $Listen s  (saved $([IO.Path]::GetFileName($file)))"
  if ($reply.Length -gt 0) {
    "Text: " + (Show-Text ($reply | Select-Object -First 600))
    "Hex (first 96): " + (($reply | Select-Object -First 96 | ForEach-Object { $_.ToString('X2') }) -join ' ')
  }
}

# Health check: does it still answer the version request?
$p.DiscardInBuffer()
Send-Cmd $p 'v1'
$v = Read-For $p 2
$healthy = (Show-Text $v) -match '"rc":0'
"=== Health check v1: $($v.Length) bytes, healthy=$healthy"
$p.Close()

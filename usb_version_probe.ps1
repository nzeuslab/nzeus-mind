# Muse S Athena USB probe: asks "what version are you?" and prints any reply.
# Only sends version requests (read-only). Nothing is written or changed on the headband.
# Run:  powershell -ExecutionPolicy Bypass -File usb_version_probe.ps1

$portName = 'COM16'

# Each test = a name + the exact bytes to send.
# Over Bluetooth, Muse commands are: [length byte] + text + newline.
# e.g. "v1" is sent as 03 'v' '1' '\n'. We try that form, and plain text too.
$tests = @(
  @{ Name = 'v1 (Bluetooth style, length byte first)'; Bytes = [byte[]](3, [byte][char]'v', [byte][char]'1', 10) },
  @{ Name = 'v6 (Athena style, length byte first)';    Bytes = [byte[]](3, [byte][char]'v', [byte][char]'6', 10) },
  @{ Name = 'v1 (plain text + newline)';               Bytes = [System.Text.Encoding]::ASCII.GetBytes("v1`n") },
  @{ Name = 'v1 (plain text + CR LF)';                 Bytes = [System.Text.Encoding]::ASCII.GetBytes("v1`r`n") }
)

$p = New-Object System.IO.Ports.SerialPort $portName, 115200
$p.DtrEnable = $true   # tell the device someone is listening
$p.RtsEnable = $true
$p.Open()

foreach ($t in $tests) {
  $p.DiscardInBuffer()
  $p.Write($t.Bytes, 0, $t.Bytes.Length)

  # Listen for 2 seconds for an answer
  $reply = New-Object System.Collections.Generic.List[byte]
  $end = (Get-Date).AddSeconds(2)
  while ((Get-Date) -lt $end) {
    $n = $p.BytesToRead
    if ($n -gt 0) { $b = New-Object byte[] $n; [void]$p.Read($b, 0, $n); $reply.AddRange($b) }
    Start-Sleep -Milliseconds 50
  }

  "=== Sent: $($t.Name) ==="
  "Reply bytes: $($reply.Count)"
  if ($reply.Count -gt 0) {
    $arr = $reply.ToArray()
    "Text: " + [System.Text.Encoding]::ASCII.GetString($arr)
    "Hex:  " + (($arr | Select-Object -First 128 | ForEach-Object { $_.ToString('X2') }) -join ' ')
    break   # got an answer, stop trying other forms
  }
}

$p.Close()

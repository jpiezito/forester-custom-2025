# Runs from the GitHub Actions repair artifact on Windows PowerShell.
# One command handles checksum, transfer, parked validation, and local log.
# It does not install an unverified vehicle-control build.
param([string]$DeviceIP = "192.168.1.168")
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ($DeviceIP -notmatch '^[0-9]{1,3}(\.[0-9]{1,3}){3}$') {
  throw "Provide the comma 3X IPv4 address with -DeviceIP"
}
$directory = Split-Path -Parent $MyInvocation.MyCommand.Path
$archive = Join-Path $directory "forester-2025-source-overlay.tar.gz"
$checksums = Join-Path $directory "forester-2025-source-overlay.sha256"
if (!(Test-Path -LiteralPath $archive) -or !(Test-Path -LiteralPath $checksums)) {
  throw "Download and extract the complete GitHub Actions artifact first. Expected tar.gz and sha256 next to this script."
}
$expected = ((Get-Content -Raw -LiteralPath $checksums).Trim() -split '\s+')[0].ToLowerInvariant()
$actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash.ToLowerInvariant()
if ($actual -ne $expected) {
  throw "Repair bundle checksum mismatch: stopped without connecting to device."
}
Write-Host "PASS: repair bundle checksum verified"
# Fail fast if IP changed or device is offline, rather than hang on SSH.
$probe = New-Object System.Net.Sockets.TcpClient
try {
  $pending = $probe.BeginConnect($DeviceIP, 22, $null, $null)
  if (-not $pending.AsyncWaitHandle.WaitOne(4000, $false)) {
    throw "Cannot reach $($DeviceIP):22 (timeout). Read the current IP on comma 3X under Settings > Network, check both devices are on the same Wi-Fi, and confirm SSH access."
  }
  $probe.EndConnect($pending)
} catch {
  throw "SSH connectivity check failed at $($DeviceIP):22. Read the current comma 3X Wi-Fi IP in Settings > Network. Details: $($_.Exception.Message)"
} finally {
  $probe.Close()
}
Write-Host "PASS: comma 3X SSH port reachable at $($DeviceIP):22"
$hostSpec = "comma@" + $DeviceIP
$logDirectory = Join-Path $HOME "Desktop\ForesterLogs"
New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
$log = Join-Path $logDirectory "forester-onevisit-install.txt"

# Transfer and execute via ONE SSH connection. The old script used SCP followed
# by a second independent SSH session, which timed out after a successful copy.
# Base64 is ASCII, so the PowerShell-to-SSH pipe cannot corrupt the tarball.
# The remote compares SHA256 before extracting anything.
$remoteArchive = "/data/forester-2025-source-overlay.tar.gz"
$remote = "set -eu; umask 077; base64 -di > /data/forester-2025-source-overlay.tar.gz.part; mv /data/forester-2025-source-overlay.tar.gz.part $remoteArchive; printf '%s  %s\n' '$expected' '$remoteArchive' | sha256sum -c -; mkdir -p /data/forester-2025-repair-payload; tar -xzf $remoteArchive -C /data/forester-2025-repair-payload; bash /data/forester-2025-repair-payload/tools/forester/prepare_onevisit_candidate.sh --offroad-confirmed"
Write-Host "Opening ONE connection to $hostSpec for verified transfer and parked preparation..."
Write-Host "Saving output to $log"
$encoded = [Convert]::ToBase64String([System.IO.File]::ReadAllBytes($archive))
$encoded | & ssh -T -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=6 $hostSpec $remote 2>&1 | Tee-Object -FilePath $log
$sshExitCode = $LASTEXITCODE
$encoded = $null
if ($sshExitCode -ne 0) {
  throw "Remote preparation failed (SSH exit $sshExitCode). Existing boot/install remain unchanged. Log: $log"
}
Write-Host "Candidate staged. Existing installed boot target unchanged; live DM functionality still requires validation."

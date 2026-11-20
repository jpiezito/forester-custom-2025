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
$hostSpec = "comma@" + $DeviceIP
$remoteArchive = "/data/forester-2025-source-overlay.tar.gz"
Write-Host "Transferring single bundle to $hostSpec ..."
& scp $archive ($hostSpec + ":" + $remoteArchive)
if ($LASTEXITCODE -ne 0) { throw "SCP failed; nothing installed" }

$remote = "mkdir -p /data/forester-2025-repair-payload && tar -xzf /data/forester-2025-source-overlay.tar.gz -C /data/forester-2025-repair-payload && bash /data/forester-2025-repair-payload/tools/forester/prepare_onevisit_candidate.sh --offroad-confirmed"
$logDirectory = Join-Path $HOME "Desktop\ForesterLogs"
New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
$log = Join-Path $logDirectory "forester-onevisit-install.txt"
Write-Host "Running parked-only Qualcomm candidate preparation; output will be saved to $log"
& ssh $hostSpec $remote 2>&1 | Tee-Object -FilePath $log
if ($LASTEXITCODE -ne 0) {
  throw "Candidate preparation failed. Existing boot and installed software are unchanged. See $log"
}
Write-Host "Candidate staged. Installed boot configuration unchanged. Real-world steering NOT validated."

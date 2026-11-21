@echo off
setlocal
cd /d "%~dp0"
echo Forester 2025 DM - comma 3X candidate transfer
echo.
echo Check comma 3X Settings - Network - Wi-Fi for its CURRENT IP address.
echo Your previous connection to 192.168.1.168 timed out.
echo.
set /p "DeviceIP=Enter current comma 3X IP (Enter = 192.168.1.168): "
if not defined DeviceIP set "DeviceIP=192.168.1.168"
echo Connecting to %DeviceIP%...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Repair-Forester.ps1" -DeviceIP "%DeviceIP%"
if errorlevel 1 (
  echo.
  echo Transfer or candidate preparation did not complete.
  echo The existing install and boot target were not replaced.
  pause
  exit /b 1
)
echo.
echo Candidate preparation finished. Active boot target unchanged.
pause
endlocal

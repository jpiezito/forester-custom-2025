@echo off
setlocal
cd /d "%~dp0"
echo Forester 2025 DM - parked comma 3X candidate preparation
echo Existing vehicle-control installation will NOT be replaced.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Repair-Forester.ps1"
if errorlevel 1 (
  echo.
  echo Candidate preparation failed. See Desktop\ForesterLogs\forester-onevisit-install.txt.
  echo Your existing installation and boot target were not replaced.
  pause
  exit /b 1
)
echo.
echo Candidate preparation command completed.
echo Actual live driver monitoring and steering are NOT approved by this source test.
pause
endlocal

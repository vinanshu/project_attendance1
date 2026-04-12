# --- RFID Attendance System - Local Installer (PowerShell) ---
$AppName = "RFID Attendance System"
$ExeName = "RFID_Attendance_System.exe"
$SourceExe = Join-Path $PSScriptRoot "dist\$ExeName"
$DestFolder = Join-Path $env:LOCALAPPDATA $AppName
$ShortcutPath = Join-Path ([Environment]::GetFolderPath("Desktop")) "$AppName.lnk"

Write-Host "--- Installing $AppName ---" -ForegroundColor Cyan

if (-not (Test-Path $SourceExe)) {
    Write-Host "Error: dist\$ExeName not found! Please build the app first with setup_dist.bat" -ForegroundColor Red
    Pause
    exit
}

# 1. Create Destination Folder
if (-not (Test-Path $DestFolder)) {
    New-Item -ItemType Directory -Path $DestFolder | Out-Null
    Write-Host "Created folder: $DestFolder"
}

# 2. Copy Executable
Copy-Item $SourceExe (Join-Path $DestFolder $ExeName) -Force
Write-Host "Copied application to: $DestFolder"

# 3. Copy Icon if exists
$IconSource = Join-Path $PSScriptRoot "app_icon.png"
if (Test-Path $IconSource) {
    Copy-Item $IconSource (Join-Path $DestFolder "app_icon.png") -Force
}

# 4. Create Desktop Shortcut
$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = Join-Path $DestFolder $ExeName
$Shortcut.WorkingDirectory = $DestFolder
if (Test-Path (Join-Path $DestFolder "app_icon.png")) {
    $Shortcut.IconLocation = Join-Path $DestFolder "app_icon.png"
}
$Shortcut.Save()

Write-Host "--- Installation Complete! ---" -ForegroundColor Green
Write-Host "You can now find '$AppName' on your Desktop."
Pause

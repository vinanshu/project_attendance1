; --- Inno Setup Script for RFID Attendance System ---
[Setup]
AppId={{C0A2E2A8-4192-4AE5-9B1D-66D60C083D2A}
AppName=RFID Attendance System
AppVersion=1.0
AppPublisher=Villanueva Senior High School
DefaultDirName={autopf}\RFID Attendance System
DefaultGroupName=RFID Attendance System
AllowNoIcons=yes
OutputDir=setup_output
OutputBaseFilename=RFID_Attendance_System_Setup
SetupIconFile=app_icon.ico
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\RFID_Attendance_System.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "app_icon.png"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\RFID Attendance System"; Filename: "{app}\RFID_Attendance_System.exe"; IconFilename: "{app}\app_icon.png"
Name: "{autodesktop}\RFID Attendance System"; Filename: "{app}\RFID_Attendance_System.exe"; Tasks: desktopicon; IconFilename: "{app}\app_icon.png"

[Run]
Filename: "{app}\RFID_Attendance_System.exe"; Description: "{cm:LaunchProgram,RFID Attendance System}"; Flags: nowait postinstall skipifsilent

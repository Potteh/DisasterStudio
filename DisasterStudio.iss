[Setup]
AppId=DisasterStudio.Desktop
AppName=Disaster Studio
AppVersion=0.35
DefaultDirName={localappdata}\Programs\DisasterStudio
DefaultGroupName=Disaster Studio
PrivilegesRequired=lowest
OutputDir=installer
OutputBaseFilename=DisasterStudio-Setup-v0.35
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked
[Files]
Source: "dist\DisasterStudio.exe"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\Disaster Studio"; Filename: "{app}\DisasterStudio.exe"
Name: "{userdesktop}\Disaster Studio"; Filename: "{app}\DisasterStudio.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\DisasterStudio.exe"; Description: "Launch Disaster Studio"; Flags: nowait postinstall skipifsilent

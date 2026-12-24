[Setup]
AppId=Kaskader.Browser.Test
AppName=Kaskader Browser
AppVersion=2.2.0
AppPublisher=Kaskader
VersionInfoVersion=2.2.0.0
DefaultDirName={localappdata}\Programs\Kaskader Browser
DefaultGroupName=Kaskader Browser
UninstallDisplayIcon={app}\Kaskader.exe
OutputDir=..\installer
OutputBaseFilename=Kaskader-Setup
SetupIconFile=Kaskader.ico
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern
Compression=lzma2/normal
SolidCompression=yes
DisableProgramGroupPage=yes
CloseApplications=yes
RestartApplications=no
DisableWelcomePage=no
[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked
[Files]
Source: "..\win-publish\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{group}\Kaskader Browser"; Filename: "{app}\Kaskader.exe"
Name: "{userdesktop}\Kaskader Browser"; Filename: "{app}\Kaskader.exe"; Tasks: desktopicon

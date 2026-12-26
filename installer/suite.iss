[Setup]
AppId=KaskaderLocalTest
AppName=Kaskader Suite Test
AppVersion=1.0
DefaultDirName={localappdata}\Programs\KaskaderSuiteTest
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
DefaultGroupName=Kaskader Suite Test
OutputDir=output
OutputBaseFilename=Kaskader-Suite-Test-x64
Compression=lzma2/fast
WizardStyle=modern
UninstallDisplayIcon={app}\Browser\Kaskader.exe

[Files]
Source: "..\bundle\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "..\Kaskader-Windows-2.1\*"; DestDir: "{app}\Browser"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Kaskader Browser"; Filename: "{app}\Browser\Kaskader.exe"; WorkingDir: "{app}\Browser"
#include "shortcuts.iss"

[Run]
Filename: "{app}\python.exe"; Parameters: "start.py hub"; WorkingDir: "{app}"; Description: "Deschide Kaskader Hub"; Flags: postinstall nowait skipifsilent

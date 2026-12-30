; Inno Setup: iscc /DVersion=0.21.2 packaging\windows.iss
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId={{6F0B7C52-3C1E-4C0B-9A64-7E5B8D2F41A3}
AppName=MPCNC Vision Control
AppVersion={#Version}
AppPublisher=MPCNC Vision Control
DefaultDirName={autopf}\MPCNC Vision Control
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=MPCNC-Vision-Control-{#Version}-Windows-Setup
UninstallDisplayIcon={app}\MPCNC-Vision-Control.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=yes

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\MPCNC-Vision-Control\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

; The app reads its language from here until another one is chosen in the settings.
[INI]
Filename: "{app}\install.ini"; Section: "setup"; Key: "language"; String: "{language}"

[UninstallDelete]
Type: files; Name: "{app}\install.ini"

[Icons]
Name: "{autoprograms}\MPCNC Vision Control"; Filename: "{app}\MPCNC-Vision-Control.exe"
Name: "{autodesktop}\MPCNC Vision Control"; Filename: "{app}\MPCNC-Vision-Control.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\MPCNC-Vision-Control.exe"; Description: "{cm:LaunchProgram,MPCNC Vision Control}"; Flags: nowait postinstall skipifsilent

; --- FEFC Finance Installer Script (with upgrade detection) ---

[Setup]
AppId={{E2B9F590-1234-4C9A-9AB3-FFECFINANCE2025}}
AppName=FEFC Finance
AppVersion=1.0.0
AppPublisher=FEFC
AppPublisherURL=https://fefc.org
DefaultDirName={autopf}\FEFC Finance
DefaultGroupName=FEFC Finance
UninstallDisplayIcon={app}\FEFC Finance.exe
OutputBaseFilename=FEFC_Finance_Installer
SetupIconFile=resources\icon.ico
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
DisableProgramGroupPage=yes
AlwaysShowDirOnReadyPage=no
AlwaysShowGroupOnReadyPage=no
; ✅ Automatically upgrades old versions when reinstalled
AppModifyPath={app}\FEFC Finance.exe

[Files]
; Main application executable
Source: "dist\FEFC Finance.exe"; DestDir: "{app}"; Flags: ignoreversion
; Optional icon
Source: "resources\icon.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; Start Menu shortcut
Name: "{group}\FEFC Finance"; Filename: "{app}\FEFC Finance.exe"; IconFilename: "{app}\icon.ico"
; Desktop shortcut
Name: "{commondesktop}\FEFC Finance"; Filename: "{app}\FEFC Finance.exe"; IconFilename: "{app}\icon.ico"

[Run]
Filename: "{app}\FEFC Finance.exe"; Description: "Launch FEFC Finance"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

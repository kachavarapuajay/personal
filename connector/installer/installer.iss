; Inno Setup script — builds OpenTallyConnector-0.1.0-setup.exe on Windows
;   ISCC.exe installer\installer.iss      (after: pyinstaller build\opentally-connector.spec)
#define AppName "OpenTally Connector"
#define AppVersion "0.1.0"
#define AppPublisher "OpenTally contributors"
#define AppExe "OpenTallyConnector.exe"

[Setup]
AppId={{8E2A5C64-2F7B-4C1E-9A3D-0B6F1D5C7A21}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\OpenTally Connector
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=..\build
OutputBaseFilename=OpenTallyConnector-{#AppVersion}-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName={#AppName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "autostart"; Description: "Start the connector when I sign in"; GroupDescription: "Startup:"

[Files]
Source: "..\..\dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\connector\README.md"; DestDir: "{app}"; Flags: ignoreversion isreadme

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; Parameters: "tray"
Name: "{group}\{#AppName} setup"; Filename: "{app}\{#AppExe}"; Parameters: "setup"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Parameters: "tray"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; \
  ValueName: "OpenTallyConnector"; ValueData: """{app}\{#AppExe}"" tray"; \
  Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#AppExe}"; Parameters: "setup"; Description: "Open the setup wizard"; \
  Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM {#AppExe} /F"; Flags: runhidden; RunOnceId: "StopConnector"

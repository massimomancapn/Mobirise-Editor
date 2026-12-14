; -- MobiriseEditor Installer Script for Inno Setup --
; Versione: 2.2
; Autore: Massimo Manca - AIoTech

#define AppName "MobiriseEditor"
#define AppVersion "1.0"
#define BuildDir "C:\Dati\workspaces\PythonEclipse\mobiBeauty\build\exe.win-amd64-3.13"
#define SourceRoot "C:\Dati\workspaces\PythonEclipse\mobiBeauty"
#define OutputDir "C:\Dati\workspaces\PythonEclipse\mobiBeauty\installer\win\output"

[Setup]
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Massimo Manca
AppPublisherURL=https://aiotech.net
AppSupportURL=https://aiotech.net/support
AppUpdatesURL=https://aiotech.net/updates
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
UninstallDisplayIcon={app}\mobieditor.exe
OutputDir={#OutputDir}
OutputBaseFilename=MobiriseEditor-Setup
Compression=lzma2/ultra64
SolidCompression=yes
DisableProgramGroupPage=no
SetupIconFile={#SourceRoot}\res\icons\win\mobieditor.ico
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
WizardStyle=modern
LicenseFile={#SourceRoot}\installer\license.txt

[Languages]
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
; File principali
Source: "{#BuildDir}\mobieditor.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#BuildDir}\*.dll"; DestDir: "{app}"; Flags: ignoreversion
; Source: "{#BuildDir}\*.pyd"; DestDir: "{app}"; Flags: ignoreversion

; Risorse
Source: "{#BuildDir}\lib\*"; DestDir: "{app}\lib"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#BuildDir}\locales\*"; DestDir: "{app}\locales"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#BuildDir}\share\*"; DestDir: "{app}\share"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#SourceRoot}\res\icons\win\mobieditor.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\mobieditor.exe"; IconFilename: "{app}\mobieditor.ico"
Name: "{commondesktop}\{#AppName}"; Filename: "{app}\mobieditor.exe"; IconFilename: "{app}\mobieditor.ico"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Run]
Filename: "{app}\mobieditor.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[InstallDelete]
Type: filesandordirs; Name: "{app}\lib"
Type: filesandordirs; Name: "{app}\locales"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\tmp"
Type: files; Name: "{app}\*.log"
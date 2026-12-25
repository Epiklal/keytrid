; Builds dist\Keytrid-VERSION-setup.exe from dist\Keytrid with Inno Setup 6.3 or newer.
; Run from the root of the repository: iscc /DVersion=0.9.0 paket\windows\keytrid.iss
#ifndef Version
  #error Pass the version with /DVersion=
#endif

[Setup]
AppId={{2B65E134-09BD-420E-AB3C-0FED11EFD40B}
AppName=Keytrid
AppVersion={#Version}
AppPublisher=Epiklal
AppPublisherURL=https://github.com/Epiklal/keytrid
AppSupportURL=https://github.com/Epiklal/keytrid/issues
DefaultDirName={autopf}\Keytrid
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
LicenseFile=..\..\LICENSE
SetupIconFile=keytrid.ico
UninstallDisplayIcon={app}\Keytrid.exe
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
OutputDir=..\..\dist
OutputBaseFilename=Keytrid-{#Version}-setup

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[InstallDelete]
; Libraries of the old version that the new one no longer has
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\..\dist\Keytrid\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{autoprograms}\Keytrid"; Filename: "{app}\Keytrid.exe"; AppUserModelID: "Epiklal.Keytrid"
Name: "{autodesktop}\Keytrid"; Filename: "{app}\Keytrid.exe"; AppUserModelID: "Epiklal.Keytrid"; Tasks: desktopicon

[Registry]
; The app creates this entry itself when you turn on the autostart.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "Keytrid"; Flags: dontcreatekey uninsdeletevalue

[Run]
Filename: "{app}\Keytrid.exe"; Description: "{cm:LaunchProgram,Keytrid}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\Keytrid.exe"; Parameters: "--beenden"; RunOnceId: "Quit"

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  { A running Keytrid gives the devices back their own memory before its files are replaced. }
  if FileExists(ExpandConstant('{app}\Keytrid.exe')) then
    Exec(ExpandConstant('{app}\Keytrid.exe'), '--beenden', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;

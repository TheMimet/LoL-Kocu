; Yönetici izni istemez; güncelleme de aynı dosyayı /VERYSILENT ile çalıştırır.
[Setup]
AppId={{6B0F6C5E-6F0B-4B57-9C1B-2D9A5C1E7A41}
AppName=LoL Koçu
AppVersion={#Surum}
AppVerName=LoL Koçu {#Surum}
DefaultDirName={localappdata}\Programs\LoL Kocu
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=cikti
OutputBaseFilename=LoL-Kocu-Kurulum-{#Surum}
SetupIconFile=simge.ico
UninstallDisplayIcon={app}\LoL Kocu.exe
CloseApplications=no
WizardStyle=modern
[Languages]
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
[Files]
Source: "cikti\LoL Kocu\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
[Icons]
Name: "{userdesktop}\LoL Koçu"; Filename: "{app}\LoL Kocu.exe"
Name: "{userprograms}\LoL Koçu"; Filename: "{app}\LoL Kocu.exe"
Name: "{userstartup}\LoL Kocu Takipci"; Filename: "{app}\LoL Kocu.exe"; Parameters: "takipci"
[Run]
Filename: "{app}\LoL Kocu.exe"; Parameters: "takipci --devam"; Flags: nowait
Filename: "{app}\LoL Kocu.exe"; Parameters: "--devam"; Flags: nowait; Check: YenidenAc
Filename: "{app}\LoL Kocu.exe"; Parameters: "--devam"; Description: "LoL Koçu'nu aç"; Flags: nowait postinstall skipifsilent
[Code]
function YenidenAc: Boolean;
begin
  Result := ExpandConstant('{param:AC|0}') = '1';
end;
procedure Kapat;
var Kod: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM "LoL Kocu.exe"', '', SW_HIDE, ewWaitUntilTerminated, Kod);
  Sleep(700);
end;
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Kapat;
  Result := '';
end;
function InitializeUninstall: Boolean;
begin
  Kapat;
  Result := True;
end;

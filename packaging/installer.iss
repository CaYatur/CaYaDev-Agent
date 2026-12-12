; Inno Setup betiği: ISCC /DAppVersion=1.0.0 packaging\installer.iss
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef NumVersion
  #define NumVersion "1.0.0"
#endif
#define AppName "CaYaDev Agent"
#define AppExe "CaYaDev Agent.exe"

[Setup]
AppId={{6C3F2A8E-4B1D-4E7A-9C55-CA7ADE5A6E01}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=CaYaDev
AppPublisherURL=https://cayadev.com
AppSupportURL=https://github.com/CaYatur/CaYaDev-Agent/issues
AppUpdatesURL=https://github.com/CaYatur/CaYaDev-Agent/releases
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=CaYaDev-Agent-Setup-{#AppVersion}
SetupIconFile=cayadev.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
LicenseFile=..\LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
VersionInfoVersion={#NumVersion}
VersionInfoCompany=CaYaDev
VersionInfoProductName={#AppName}

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\CaYaDev Agent\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
const WV2 = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

function HasWV2(Root: Integer; Key: String): Boolean;
var v: String;
begin
  Result := RegQueryStringValue(Root, Key, 'pv', v) and (v <> '') and (v <> '0.0.0.0');
end;

function WebView2Installed(): Boolean;
begin
  Result := HasWV2(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\' + WV2) or
            HasWV2(HKLM, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\' + WV2) or
            HasWV2(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\' + WV2);
end;

function InitializeSetup(): Boolean;
var code: Integer;
begin
  Result := True;
  if not WebView2Installed() then
  begin
    if MsgBox('CaYaDev Agent, Microsoft Edge WebView2 Runtime gerektirir ve bu bilgisayarda bulunamadı.' + #13#10 + #13#10 +
              'İndirme sayfası açılsın mı? (Kurulum yine de devam eder.)', mbConfirmation, MB_YESNO) = IDYES then
      ShellExec('open', 'https://developer.microsoft.com/microsoft-edge/webview2/', '', '', SW_SHOWNORMAL, ewNoWait, code);
  end;
end;

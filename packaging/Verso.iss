#define AppVersion "1.4.3"
#define ProjectDir AddBackslash(SourcePath) + ".."

[Setup]
AppId={{7BB7302F-ACD4-44ED-B925-EFD79D681942}
AppName=Verso
AppVersion={#AppVersion}
AppPublisher=2adrian210
AppPublisherURL=https://github.com/2adrian210/Verso-Discord-Lyrics-Sync
AppSupportURL=https://discord.gg/Qny9Xn5p9D
DefaultDirName={localappdata}\Programs\Verso
DefaultGroupName=Verso
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
UninstallDisplayIcon={app}\Verso.exe
SetupIconFile={#ProjectDir}\assets\verso-app.ico
OutputDir={#ProjectDir}\dist
OutputBaseFilename=Verso-Setup-{#AppVersion}
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
CloseApplicationsFilter=Verso.exe
VersionInfoVersion={#AppVersion}.0
LicenseFile={#ProjectDir}\LICENSE

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"; Flags: unchecked

[Files]
Source: "{#ProjectDir}\dist\Verso\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Verso"; Filename: "{app}\Verso.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Verso"; Filename: "{app}\Verso.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\Verso.exe"; Description: "Abrir o Verso"; Flags: nowait postinstall skipifsilent

; User data is intentionally kept in LocalAppData\Verso on upgrade/uninstall.

[Code]
procedure RequestAppExit();
var
  ResultCode: Integer;
  VersionMS, VersionLS: Cardinal;
  AppExecutable: String;
begin
  AppExecutable := ExpandConstant('{app}\Verso.exe');
  { Earlier portable builds do not recognize --quit. Let Restart Manager close them. }
  if GetVersionNumbers(AppExecutable, VersionMS, VersionLS) then
    if VersionMS >= $00010004 then
      Exec(AppExecutable, '--quit', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  RequestAppExit();
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  StartupFile: String;
  StartupCommand: AnsiString;
begin
  if CurUninstallStep = usUninstall then
  begin
    RequestAppExit();
    StartupFile := ExpandConstant('{userstartup}\DiscordLyricsStatus.vbs');
    { Do not delete the startup entry of a separate portable/source installation. }
    if LoadStringFromFile(StartupFile, StartupCommand) then
      if Pos(Lowercase(ExpandConstant('{app}\Verso.exe')), Lowercase(String(StartupCommand))) > 0 then
        DeleteFile(StartupFile);
  end;
end;

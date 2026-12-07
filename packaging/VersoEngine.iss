; Private, payload-free Inno helper for the Qt installer.
; The one-file bootstrap has already extracted the shared application runtime.
#define AppVersion "1.4.3"
#define ProjectDir AddBackslash(SourcePath) + ".."

[Setup]
AppId={{7BB7302F-ACD4-44ED-B925-EFD79D681942}
AppName=Verso
AppVersion={#AppVersion}
AppPublisher=2adrian210
AppPublisherURL=https://github.com/2adrian210/Verso-Discord-Lyrics-Sync
AppSupportURL=https://discord.gg/4X8MpAveNM
DefaultDirName={localappdata}\Programs\Verso
DefaultGroupName=Verso
DisableProgramGroupPage=yes
DisableWelcomePage=yes
DisableFinishedPage=yes
ShowLanguageDialog=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
UninstallDisplayIcon={app}\Verso.exe
SetupIconFile={#ProjectDir}\assets\verso-app.ico
OutputDir={#ProjectDir}\build\installer-engine
OutputBaseFilename=VersoEngine
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
CloseApplicationsFilter=Verso.exe
VersionInfoVersion={#AppVersion}.0
VersionInfoDescription=Verso installation engine

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"; Flags: unchecked

[Files]
; Leading backslash anchors the exclusion at the payload root.
Source: "{param:PAYLOADDIR}\*"; DestDir: "{app}\_internal"; Excludes: "\_installer\*"; Flags: external ignoreversion recursesubdirs createallsubdirs
Source: "{param:APPBINARY}"; DestDir: "{app}"; DestName: "Verso.exe"; Flags: external ignoreversion

[Icons]
Name: "{group}\Verso"; Filename: "{app}\Verso.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Verso"; Filename: "{app}\Verso.exe"; WorkingDir: "{app}"; Tasks: desktopicon

; No [Run]: only the Qt frontend offers to open the installed application.
; User data in LocalAppData\Verso is preserved on upgrade and uninstall.

[Code]
var
  ProgressFile: String;
  LastProgressPercent: Integer;

function HasVerySilentParameter(): Boolean;
var
  Index: Integer;
begin
  Result := False;
  for Index := 1 to ParamCount do
    if CompareText(ParamStr(Index), '/VERYSILENT') = 0 then
    begin
      Result := True;
      Exit;
    end;
end;

procedure WriteProgress(Percent: Integer);
var
  Fraction: String;
begin
  if Percent = LastProgressPercent then
    Exit;
  if Percent >= 100 then
    Fraction := '1.0'
  else
    Fraction := '0.' + IntToStr(Percent div 10) + IntToStr(Percent mod 10);
  { ASCII is also valid UTF-8. The frontend tolerates a read during overwrite. }
  if SaveStringToFile(ProgressFile,
    '{"progress":' + Fraction + ',"stage":"installing"}' + #13#10, False) then
    LastProgressPercent := Percent
  else
    Log('Unable to write installer progress: ' + ProgressFile);
end;

function HasPythonRuntime(const PayloadDirectory: String): Boolean;
var
  Found: TFindRec;
begin
  Result := False;
  if FindFirst(AddBackslash(PayloadDirectory) + 'python3*.dll', Found) then
  begin
    try
      repeat
        if (Found.Attributes and FILE_ATTRIBUTE_DIRECTORY = 0) and
          (CompareText(Found.Name, 'python3.dll') <> 0) then
        begin
          Result := True;
          Break;
        end;
      until not FindNext(Found);
    finally
      FindClose(Found);
    end;
  end;
end;

function InitializeSetup(): Boolean;
var
  PayloadDirectory, AppBinary: String;
begin
  Result := False;
  LastProgressPercent := -1;
  { Never expose a second wizard if this private helper is opened directly. }
  if not HasVerySilentParameter() then
  begin
    Log('VersoEngine requires /VERYSILENT and the Qt installer parameters.');
    Exit;
  end;
  PayloadDirectory := ExpandConstant('{param:PAYLOADDIR}');
  AppBinary := ExpandConstant('{param:APPBINARY}');
  ProgressFile := ExpandConstant('{param:PROGRESSFILE}');
  if (PayloadDirectory = '') or (AppBinary = '') or (ProgressFile = '') then
  begin
    Log('Missing required PAYLOADDIR, APPBINARY or PROGRESSFILE parameter.');
    Exit;
  end;
  if not DirExists(PayloadDirectory) or
    not HasPythonRuntime(PayloadDirectory) or
    not FileExists(AddBackslash(PayloadDirectory) + 'python3.dll') or
    not FileExists(AddBackslash(PayloadDirectory) + 'base_library.zip') or
    not FileExists(AddBackslash(PayloadDirectory) + 'PySide6\Qt6Core.dll') then
  begin
    Log('PAYLOADDIR does not contain the complete Verso Python/Qt runtime.');
    Exit;
  end;
  if not FileExists(AppBinary) then
  begin
    Log('APPBINARY does not exist.');
    Exit;
  end;
  if not SaveStringToFile(ProgressFile,
    '{"progress":0.0,"stage":"installing"}' + #13#10, False) then
  begin
    Log('PROGRESSFILE is not writable.');
    Exit;
  end;
  LastProgressPercent := 0;
  Result := True;
end;

procedure RequestAppExit();
var
  ResultCode: Integer;
  VersionMS, VersionLS: Cardinal;
  AppExecutable: String;
begin
  AppExecutable := ExpandConstant('{app}\Verso.exe');
  { Older portable releases do not recognize --quit. }
  if GetVersionNumbers(AppExecutable, VersionMS, VersionLS) then
    if VersionMS >= $00010004 then
      Exec(AppExecutable, '--quit', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  RequestAppExit();
end;

procedure CurInstallProgressChanged(CurProgress, MaxProgress: Integer);
var
  Percent: Integer;
begin
  if MaxProgress > 0 then
  begin
    Percent := Round((CurProgress / MaxProgress) * 100);
    { Reserve 100% for a successful ssDone, including registration/shortcuts. }
    if Percent > 99 then
      Percent := 99;
    if Percent < 0 then
      Percent := 0;
    WriteProgress(Percent);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssDone then
    WriteProgress(100);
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
    { Leave startup entries belonging to separate portable/source installs. }
    if LoadStringFromFile(StartupFile, StartupCommand) then
      if Pos(Lowercase(ExpandConstant('{app}\Verso.exe')), Lowercase(String(StartupCommand))) > 0 then
        DeleteFile(StartupFile);
  end;
end;

; Compilado localmente pelo Inno Setup 6.3+ ou 7.
#ifndef AppVersion
#define AppVersion "1.3.6"
#endif
[Setup]
AppId={{A58BFE8A-8BFA-43CD-BB32-6798609B7801}
AppName=WinOptimus
AppVersion={#AppVersion}
AppVerName=WinOptimus {#AppVersion}
AppPublisher=Raimundo Alexandre Galdino
AppPublisherURL=https://github.com/RaimundoAlexandre/Central-Manutencao
AppUpdatesURL=https://github.com/RaimundoAlexandre/Central-Manutencao/releases
DefaultDirName={userdocs}\WinOptimus
DefaultGroupName=WinOptimus
DisableProgramGroupPage=yes
DisableDirPage=no
UsePreviousAppDir=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=release
OutputBaseFilename=WinOptimus-Setup
SetupIconFile=central.ico
UninstallDisplayIcon={app}\WinOptimus.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=auto
AppMutex=Local\WinOptimus.RaimundoAlexandre,WinOptimus.RaimundoAlexandre,Local\WinOptimus.Update.RaimundoAlexandre
SetupMutex=WinOptimus.Setup.RaimundoAlexandre
CloseApplications=yes
RestartApplications=no
AllowCancelDuringInstall=no
DirExistsWarning=no
VersionInfoVersion={#AppVersion}
VersionInfoCompany=Raimundo Alexandre Galdino
VersionInfoDescription=WinOptimus Installer
[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"
[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
[Files]
Source: "dist\WinOptimus\WinOptimus.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\WinOptimus\App\*"; DestDir: "{app}\App"; Flags: ignoreversion recursesubdirs createallsubdirs
; Never overwrite a user-provided copy of a tool during an upgrade.
Source: "dist\WinOptimus\Ferramentas\Leia.txt"; DestDir: "{app}\Ferramentas"; Flags: ignoreversion
Source: "dist\WinOptimus\Ferramentas\LICENCAS_TERCEIROS.txt"; DestDir: "{app}\Ferramentas"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{userprograms}\WinOptimus"; Filename: "{app}\WinOptimus.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\WinOptimus"; Filename: "{app}\WinOptimus.exe"; WorkingDir: "{app}"; Tasks: desktopicon; Check: not IsUpdate
[Run]
Filename: "{app}\WinOptimus.exe"; Description: "{cm:LaunchProgram,WinOptimus}"; Flags: nowait postinstall skipifsilent shellexec; Check: not IsUpdate
[Code]
var
  Backup: String;
  SavedExe, SavedInternal, SavedApp, CreatedBackup, Success: Boolean;

function IsUpdate: Boolean;
begin
  Result := ExpandConstant('{param:WINOPTIMUSUPDATE|0}') = '1';
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Target, OldExe, OldInternal: String;
begin
  Result := '';
  Target := ExpandConstant('{app}');
  OldExe := Target + '\WinOptimus.exe';
  OldInternal := Target + '\_internal';
  Backup := Target + '\.winoptimus-rollback';
  if DirExists(Backup) or FileExists(Backup) then begin
    Result := 'Uma cópia de recuperação anterior existe em ' + Backup +
      '. Preserve essa pasta e recupere a instalação antes de tentar novamente.';
    Exit;
  end;
  if IsUpdate and (not FileExists(OldExe)) then begin
    Result := 'A instalação original do WinOptimus não foi encontrada.';
    Exit;
  end;
  if (DirExists(OldInternal) or DirExists(Target + '\App')) and not FileExists(OldExe) then begin
    Result := 'O destino contém uma pasta _internal sem WinOptimus.exe. Escolha uma pasta exclusiva para o aplicativo.';
    Exit;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Target, OldExe, OldInternal: String;
begin
  if CurStep = ssInstall then begin
    Target := ExpandConstant('{app}');
    Backup := Target + '\.winoptimus-rollback';
    OldExe := Target + '\WinOptimus.exe';
    OldInternal := Target + '\_internal';
    if FileExists(OldExe) then begin
      if DirExists(Backup) or FileExists(Backup) then
        RaiseException('Cópia de recuperação já existente. Nenhum arquivo será substituído.');
      if not ForceDirectories(Backup) then
        RaiseException('Não foi possível criar a cópia de recuperação.');
      CreatedBackup := True;
      if not RenameFile(OldExe, Backup + '\WinOptimus.exe') then
        RaiseException('Não foi possível preservar o executável anterior. Feche o WinOptimus.');
      SavedExe := True;
      if DirExists(OldInternal) then begin
        if not RenameFile(OldInternal, Backup + '\_internal') then
          RaiseException('Não foi possível preservar os arquivos anteriores. Feche os aplicativos em execução.');
        SavedInternal := True;
      end;
      if DirExists(Target + '\App') then begin
        if not RenameFile(Target + '\App', Backup + '\App') then
          RaiseException('Não foi possível preservar a versão anterior.');
        SavedApp := True;
      end;
    end;
  end;
  if CurStep = ssDone then begin
    Success := True;
    if CreatedBackup then
      DelTree(Backup, True, True, True);
  end;
end;

procedure DeinitializeSetup;
var
  Target: String;
  Restored: Boolean;
begin
  if CreatedBackup and not Success then begin
    Target := ExpandConstant('{app}');
    Restored := True;
    if SavedApp then begin
      if DirExists(Target + '\App') then
        DelTree(Target + '\App', True, True, True);
      if not RenameFile(Backup + '\App', Target + '\App') then
        Restored := False;
    end;
    if SavedInternal then begin
      if DirExists(Target + '\_internal') then
        DelTree(Target + '\_internal', True, True, True);
      if not RenameFile(Backup + '\_internal', Target + '\_internal') then
        Restored := False;
    end;
    if SavedExe then begin
      if FileExists(Target + '\WinOptimus.exe') then
        DeleteFile(Target + '\WinOptimus.exe');
      if not RenameFile(Backup + '\WinOptimus.exe', Target + '\WinOptimus.exe') then
        Restored := False;
    end;
    if Restored then
      RemoveDir(Backup)
    else
      MsgBox('A restauração automática não pôde ser concluída. A cópia anterior está em ' +
        Backup + '. Preserve essa pasta.', mbError, MB_OK);
  end;
end;

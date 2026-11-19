#define AppName "Bet-Assist"
#define AppVersion "1.0.0"
#define AppExe "dist\BetAssist.exe"
#define LicenseExe "dist\BetAssistLicense.exe"

[Setup]
AppId={{A9122ED5-791A-4BB6-9AAC-33428D14934E}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\Bet-Assist
DefaultGroupName=Bet-Assist
UninstallDisplayIcon={app}\BetAssist.exe
OutputDir=installer-output
OutputBaseFilename=Bet-Assist-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes

[Dirs]
Name: "{commonappdata}\Bet-Assist"; Permissions: users-readexec; Flags: uninsneveruninstall

[Files]
Source: "{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#LicenseExe}"; DestDir: "{tmp}"; Flags: dontcopy

[Icons]
Name: "{autoprograms}\Bet-Assist"; Filename: "{app}\BetAssist.exe"
Name: "{autodesktop}\Bet-Assist"; Filename: "{app}\BetAssist.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Run]
Filename: "{app}\BetAssist.exe"; Description: "Launch Bet-Assist"; Flags: postinstall nowait skipifsilent

[Code]
var
  ActivationPage: TInputQueryWizardPage;
  ActivationFile: String;

function ActivationRequest: String;
begin
  Result :=
    '{"admin_password":"' + Trim(ActivationPage.Values[0]) +
    '","plan_password":"' + Trim(ActivationPage.Values[1]) + '"}';
end;

procedure InitializeWizard;
begin
  ActivationPage := CreateInputQueryPage(
    wpWelcome,
    'Activate Bet-Assist',
    'Enter the activation passwords',
    'Enter the Admin password and either the Demo or License password.'
  );
  ActivationPage.Add('Admin password', True);
  ActivationPage.Add('Demo or License password', True);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  LicenseTool: String;
  ResultCode: Integer;
begin
  Result := True;
  if CurPageID <> ActivationPage.ID then
    Exit;

  if (Trim(ActivationPage.Values[0]) = '') or
     (Trim(ActivationPage.Values[1]) = '') then
  begin
    MsgBox('Enter the Admin password and a Demo or License password.', mbError, MB_OK);
    Result := False;
    Exit;
  end;

  ActivationFile := ExpandConstant('{tmp}\bet-assist-activation.json');
  if not SaveStringToFile(ActivationFile, ActivationRequest, False) then
  begin
    MsgBox('Could not prepare the activation request.', mbError, MB_OK);
    Result := False;
    Exit;
  end;

  ExtractTemporaryFile('BetAssistLicense.exe');
  LicenseTool := ExpandConstant('{tmp}\BetAssistLicense.exe');
  if not Exec(
    LicenseTool,
    'validate-activation-file "' + ActivationFile + '"',
    ExpandConstant('{tmp}'),
    SW_HIDE,
    ewWaitUntilTerminated,
    ResultCode
  ) then
  begin
    MsgBox('Could not validate the activation keys.', mbError, MB_OK);
    Result := False;
    Exit;
  end;
  if ResultCode <> 0 then
  begin
    MsgBox(
      'The passwords are invalid, activation was already used, or the plan has expired. This version does not allow renewal.',
      mbError,
      MB_OK
    );
    Result := False;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
begin
  if CurStep = ssPostInstall then
  begin
    if not Exec(
      ExpandConstant('{tmp}\BetAssistLicense.exe'),
      'activate-file "' + ActivationFile + '"',
      ExpandConstant('{tmp}'),
      SW_HIDE,
      ewWaitUntilTerminated,
      ResultCode
    ) then
      MsgBox('Bet-Assist was installed, but activation could not be completed.', mbError, MB_OK)
    else if ResultCode <> 0 then
      MsgBox('Bet-Assist was installed, but activation could not be completed. Contact your administrator.', mbError, MB_OK);
    DeleteFile(ActivationFile);
  end;
end;

procedure DeinitializeSetup;
begin
  if (ActivationFile <> '') and FileExists(ActivationFile) then
    if not DeleteFile(ActivationFile) then
      MsgBox(
        'The temporary activation request could not be removed. Delete this file manually: ' + ActivationFile,
        mbError,
        MB_OK
      );
end;

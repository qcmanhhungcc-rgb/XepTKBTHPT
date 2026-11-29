#define AppVersion "0.9.9.2.1"
[Setup]
AppId=XepTKBTHPT.Windows
AppName=Xếp TKB THPT
AppVersion={#AppVersion}
AppPublisher=Xếp TKB THPT
DefaultDirName={localappdata}\Programs\XepTKBTHPT
DefaultGroupName=Xếp TKB THPT
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
OutputDir=..\release9921
OutputBaseFilename=XepTKBTHPT_Setup_v09921_x64
SetupIconFile=tkb.ico
UninstallDisplayIcon={app}\XepTKBTHPT.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
RestartApplications=no
[Languages]
Name: "vi"; MessagesFile: "compiler:Default.isl"
[Messages]
vi.SetupAppTitle=Cài đặt
vi.SetupWindowTitle=Cài đặt - %1
vi.WelcomeLabel1=Chào mừng đến với bộ cài đặt [name]
vi.WelcomeLabel2=Chương trình sẽ cài đặt [name/ver] trên máy tính. Hãy dừng phần mềm đang chạy trước khi tiếp tục.
vi.ButtonNext=Tiếp tục >
vi.ButtonBack=< Quay lại
vi.ButtonCancel=Hủy bỏ
vi.ButtonInstall=Cài đặt
vi.ButtonFinish=Hoàn tất
vi.SelectDirLabel3=Chương trình sẽ được cài đặt vào thư mục sau.
vi.ReadyLabel1=Đã sẵn sàng cài đặt [name].
vi.FinishedHeadingLabel=Hoàn tất cài đặt [name]
vi.UninstallAppFullTitle=Gỡ cài đặt %1
[Tasks]
Name: desktopicon; Description: "Tạo biểu tượng trên Desktop"; GroupDescription: "Tùy chọn bổ sung:"
[Files]
Source: "..\setup_payload\XepTKBTHPT\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\Xếp TKB THPT"; Filename: "{app}\XepTKBTHPT.exe"
Name: "{group}\Dừng TKB THPT"; Filename: "{app}\XepTKBTHPT.exe"; Parameters: "--stop"
Name: "{group}\Gỡ cài đặt"; Filename: "{uninstallexe}"
Name: "{userdesktop}\Xếp TKB THPT"; Filename: "{app}\XepTKBTHPT.exe"; Tasks: desktopicon
Name: "{userdesktop}\Dừng TKB THPT"; Filename: "{app}\XepTKBTHPT.exe"; Parameters: "--stop"; Tasks: desktopicon
[Run]
Filename: "{app}\XepTKBTHPT.exe"; Description: "Mở Xếp TKB THPT"; Flags: nowait postinstall skipifsilent unchecked
[Code]
function StopInstalled(const Exe: String): Boolean;
var ResultCode: Integer;
begin
  Result := True;
  if FileExists(Exe) then begin
    Result := Exec(Exe, '--stop --quiet', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    if Result then Result := ResultCode = 0;
  end;
end;
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if not StopInstalled(ExpandConstant('{app}\XepTKBTHPT.exe')) then
    Result := 'Hãy dừng Xếp TKB THPT trước khi cập nhật.';
end;
function InitializeUninstall(): Boolean;
begin
  Result := StopInstalled(ExpandConstant('{app}\XepTKBTHPT.exe'));
  if not Result then begin
    Log('Cannot stop Xep TKB THPT.');
    if not UninstallSilent then
      MsgBox('Hãy dừng phần mềm trước khi gỡ cài đặt.', mbError, MB_OK);
  end;
end;

#define AppVersion "1.0.0"
[Setup]
AppId=XepTKBTHPTAlpha.Windows.Alpha1
AppName=Thời Khóa Biểu hTKB
AppVersion={#AppVersion}
AppPublisher=Thời Khóa Biểu hTKB
DefaultDirName={localappdata}\Programs\XepTKBTHPTAlpha
DefaultGroupName=Thời Khóa Biểu hTKB
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
OutputDir=..\..\release_alpha3
OutputBaseFilename=hTKB-1.0.0-Windows-x64-Setup
SetupIconFile=tkb.ico
UninstallDisplayIcon={app}\XepTKBTHPTAlpha.exe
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
Source: "..\..\setup_payload_alpha3\XepTKBTHPTAlpha\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\Thời Khóa Biểu hTKB"; Filename: "{app}\XepTKBTHPTAlpha.exe"
Name: "{group}\Gỡ cài đặt"; Filename: "{uninstallexe}"
Name: "{userdesktop}\Thời Khóa Biểu hTKB"; Filename: "{app}\XepTKBTHPTAlpha.exe"; Tasks: desktopicon
[InstallDelete]
Type: files; Name: "{group}\Dừng TKB THPT Alpha.lnk"
Type: files; Name: "{userdesktop}\Dừng TKB THPT Alpha.lnk"
Type: files; Name: "{app}\DungTKB.bat"
[Run]
Filename: "{app}\XepTKBTHPTAlpha.exe"; Description: "Mở Thời Khóa Biểu hTKB"; Flags: nowait postinstall skipifsilent unchecked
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
  if not StopInstalled(ExpandConstant('{app}\XepTKBTHPTAlpha.exe')) then
    Result := 'Hãy dừng Thời Khóa Biểu hTKB trước khi cập nhật.';
end;
function InitializeUninstall(): Boolean;
begin
  Result := StopInstalled(ExpandConstant('{app}\XepTKBTHPTAlpha.exe'));
  if not Result then MsgBox('Hãy dừng phần mềm trước khi gỡ cài đặt.', mbError, MB_OK);
end;

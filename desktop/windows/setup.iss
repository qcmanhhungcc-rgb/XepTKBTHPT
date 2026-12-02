#define AppVersion "1.0.0-alpha.5-final.2"
[Setup]
AppId=XepTKBTHPTAlpha.Windows.Alpha1
AppName=THỜI KHÓA BIỂU hTKB
AppVersion={#AppVersion}
AppPublisher=THỜI KHÓA BIỂU hTKB
DefaultDirName={localappdata}\Programs\XepTKBTHPTAlpha
DefaultGroupName=THỜI KHÓA BIỂU hTKB
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
OutputDir=..\..\release_alpha3
OutputBaseFilename=XepTKBTHPTAlpha_Setup_alpha3_x64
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
Name: "{group}\THỜI KHÓA BIỂU hTKB"; Filename: "{app}\XepTKBTHPTAlpha.exe"
Name: "{group}\Gỡ cài đặt"; Filename: "{uninstallexe}"
Name: "{userdesktop}\THỜI KHÓA BIỂU hTKB"; Filename: "{app}\XepTKBTHPTAlpha.exe"; Tasks: desktopicon
[InstallDelete]
Type: files; Name: "{group}\Dừng TKB THPT Alpha.lnk"
Type: files; Name: "{userdesktop}\Dừng TKB THPT Alpha.lnk"
Type: files; Name: "{app}\DungTKB.bat"
[Run]
Filename: "{app}\XepTKBTHPTAlpha.exe"; Description: "Mở THỜI KHÓA BIỂU hTKB"; Flags: nowait postinstall skipifsilent unchecked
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
    Result := 'Hãy dừng THỜI KHÓA BIỂU hTKB trước khi cập nhật.';
end;
function InitializeUninstall(): Boolean;
begin
  Result := StopInstalled(ExpandConstant('{app}\XepTKBTHPTAlpha.exe'));
  if not Result then MsgBox('Hãy dừng phần mềm trước khi gỡ cài đặt.', mbError, MB_OK);
end;

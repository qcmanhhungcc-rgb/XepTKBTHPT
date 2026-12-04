# hTKB RC.2 – nghiệm thu bộ cài

Giữ AppId, tên EXE, bundle identifier, thư mục dữ liệu và cấu trúc CSDL của RC.1. Không tự chuyển dữ liệu. CI macOS Intel kiểm tra chạy bản đóng gói, thay thế app cùng phiên bản, khởi động lại, kiểm tra SQLite và xóa app không xóa dữ liệu. Windows kiểm tra cài lại/gỡ cài đặt trên LOCALAPPDATA thử nghiệm. Đây không phải kiểm thử nâng cấp giữa hai phiên bản.

## Cài đặt thử
- Windows: giải nén artifact Setup, chạy Setup.exe; cần WebView2. Đóng ứng dụng trước khi cài lại hoặc gỡ. Dữ liệu tại `%LOCALAPPDATA%\XepTKBTHPT-alpha1`.
- macOS: chọn DMG đúng kiến trúc (`uname -m`), kéo hTKB.app vào Applications. Thoát ứng dụng trước khi thay thế. Dữ liệu tại `~/Library/Application Support/hTKB`. Chưa notarize/ký Developer ID; chỉ thử nội bộ từ nguồn tin cậy, không tắt Gatekeeper toàn hệ thống.
- Không dùng ứng dụng phát triển và bản đóng gói để thao tác cùng một CSDL. Không xóa thư mục dữ liệu khi gỡ app.

## Chuyển dữ liệu
1. Dừng Solver; tạo bản sao lưu bằng chức năng sao lưu của bản đang dùng và tải xuống tệp SQLite. Giữ thêm một bản ở vị trí độc lập.
2. Mở bản đóng gói, kiểm tra phiên bản và đường dẫn dữ liệu. Sao lưu dữ liệu đích nếu đã có.
3. Nhập bản sao lưu và phục hồi bằng chức năng phục hồi có xác nhận. Không chép đè SQLite đang mở.
4. Kiểm tra số giáo viên, lớp, phân công, ràng buộc, phương án TKB, xuất Excel; đóng/mở lại. Giữ bản nguồn để quay lại nếu cần.

## Điều kiện phát hành
- CI Windows, Ubuntu, macOS Intel xanh; kiểm tra log và artifact.
- Trên máy thử riêng: cài RC.1, nhập dữ liệu mẫu, đóng app, nâng cấp RC.2, kiểm tra dữ liệu, xếp TKB, xuất Excel, đóng/mở lại, gỡ và cài lại. Không dùng CSDL trường làm dữ liệu thử gỡ/cài.
- Kiểm tra WebView, tải Excel, khởi động trùng, đóng khi Solver đang chạy, không cần Python/Node trên máy đích.
- Apple Silicon cần build native và kiểm thử riêng; chưa được xác nhận. Chữ ký/notarization và phân phối chính thức còn cần quyết định.
- Chỉ tạo GitHub Release sau khi các điều kiện trên được xác nhận; ghi rõ kiến trúc hỗ trợ và checksum SHA-256 của từng bộ cài. Không phát hành dữ liệu trường.

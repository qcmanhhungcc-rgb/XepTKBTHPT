# RC.1 – đóng gói thử nghiệm

Windows giữ nguyên AppId, tên EXE và thư mục dữ liệu để tương thích nâng cấp. CI kiểm tra cài lại và gỡ cài đặt không thay đổi tệp SQLite thử nghiệm. Không phải kiểm thử nâng cấp từ phiên bản cũ.

macOS: build DMG theo kiến trúc máy build bằng `python desktop/macos/build_macos.py` (cần Python 3.13, Node 22 và npm trên máy build). CI build Intel; Apple Silicon cần build riêng trên máy ARM64. Ứng dụng dùng WebView Cocoa, không cần Python/Node trên máy người dùng. Chưa ký Developer ID hoặc notarize; chưa phân phối rộng.

Dữ liệu bản đóng gói macOS nằm tại `~/Library/Application Support/hTKB/edu.sqlite3`, không tự động dùng dữ liệu bản phát triển. Lần đầu là CSDL mới. Dùng chức năng sao lưu/phục hồi để chuyển dữ liệu; giữ bản gốc và thử trên bản sao. Không chép SQLite đang mở. Dừng bằng đóng cửa sổ ứng dụng. Không dùng Dừng hTKB.app của bản phát triển để dừng bản đóng gói.

Kiểm thử RC.2: cài trên máy sạch, khởi động, mở hai lần, lưu dữ liệu, đóng cửa sổ khi Solver đang chạy, tải Excel, phục hồi, cài lại, nâng cấp và gỡ ứng dụng. Kiểm tra Intel và ARM64 riêng. Không coi CI build là kiểm thử giao diện thực tế.

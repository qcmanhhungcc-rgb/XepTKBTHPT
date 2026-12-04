# Hướng dẫn cài đặt và sử dụng hTKB 1.0.0

## Windows x64
Dừng hTKB và Solver, sao lưu dữ liệu bằng chức năng sao lưu của ứng dụng. Chạy Setup.exe từ gói đã nghiệm thu, chọn thư mục cài đặt hiện có khi nâng cấp. Mở biểu tượng hTKB. Bản Portable cần giải nén toàn bộ ZIP trước khi chạy XepTKBTHPTAlpha.exe. Không chạy trực tiếp trong ZIP. Không cần tự cài Python hoặc Node.js; cần WebView2 tương thích.

## macOS Intel
Dừng hTKB và Solver, sao lưu dữ liệu. Mở DMG, kéo hTKB.app vào Applications, thay thế bản cũ nếu nâng cấp. Mở ứng dụng. Kiểm tra kiến trúc bằng `uname -m`: x86_64 là Intel, arm64 là Apple Silicon. Chỉ dùng gói phù hợp đã nghiệm thu. Bản chưa ký/notarize có thể bị Gatekeeper chặn; không vô hiệu hóa bảo vệ hệ thống. Chỉ sử dụng gói có nguồn gốc xác minh được.

## Dữ liệu
Windows: `%LOCALAPPDATA%\XepTKBTHPT-alpha1\edu.sqlite3`.
macOS đóng gói: `~/Library/Application Support/hTKB/edu.sqlite3`.
Bản phát triển có thể dùng đường dẫn riêng. Chuyển dữ liệu bằng chức năng sao lưu và phục hồi, không ghi đè trực tiếp CSDL đang mở. Kiểm tra số lớp, giáo viên, phân công và phiên bản TKB sau phục hồi. Không xóa thư mục dữ liệu khi gỡ cài đặt. Giữ bản sao lưu ngoài thư mục cài đặt.

## Quy trình sử dụng
1. Chọn dự án và học kỳ; nhập danh mục giáo viên, lớp, môn, phòng.
2. Nhập kế hoạch giảng dạy, phân công giáo viên, thiết lập ràng buộc và hoạt động.
3. Kiểm tra toàn vẹn dữ liệu và điều kiện trước khi xếp.
4. Xếp tự động; xem chất lượng, lưu phiên bản và điều chỉnh thủ công khi cần.
5. Xuất Excel theo lớp, giáo viên, tổ hoặc mẫu vnEdu; kiểm tra ngày áp dụng và nội dung trước khi sử dụng.
6. Sao lưu định kỳ và trước mỗi lần nâng cấp.

## Xác minh tệp
Đối chiếu SHA-256 với tệp `.sha256` đi kèm từ nguồn phát hành đáng tin cậy. Windows: `Get-FileHash -Algorithm SHA256 <file>`. macOS: `shasum -a 256 <file>`. Không sử dụng gói có mã khác. Checksum không thay thế chữ ký số.

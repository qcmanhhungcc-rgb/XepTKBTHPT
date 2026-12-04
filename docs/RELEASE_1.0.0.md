# hTKB 1.0.0 THPT – Ghi chú phát hành

Kế thừa RC.2: an toàn dữ liệu, Solver CP-SAT, chất lượng TKB, xếp lại một phần, điều chỉnh thủ công, tìm kiếm tiếng Việt, bảo vệ bản nháp, kiểm tra nghiệp vụ, xuất Excel/vnEdu và sửa lỗi ngày áp dụng. Không đổi schema, thuật toán hay mô hình 3 tiết chiều.

## Gói phân phối dự kiến
- hTKB-1.0.0-Windows-x64-Setup.exe
- hTKB-1.0.0-Windows-x64-Portable.zip
- hTKB-1.0.0-macOS-Intel.dmg
- Mỗi gói có tệp SHA-256 đi kèm.

Apple Silicon chưa nằm trong CI phát hành; không công bố hỗ trợ native trước khi build và nghiệm thu. Chữ ký số Windows và Developer ID/notarization macOS chưa được xác nhận.

## Điều kiện phát hành
1. CI Windows, macOS Intel, Ubuntu thành công trên đúng commit 1.0.0; xác nhận 222 kiểm thử Backend và 10 kiểm thử JS.
2. Kiểm thử bộ cài thực tế, bao gồm nâng cấp RC.2, khởi động, xếp TKB, xuất Excel, bảo toàn dữ liệu và gỡ cài đặt. Dùng bản sao dữ liệu thử nghiệm.
3. Tải artifact của đúng workflow, đối chiếu checksum, kiểm tra không có CSDL nhà trường.
4. Tạo tag v1.0.0 trên đúng commit đã nghiệm thu; tạo GitHub Release dạng draft, đính kèm ba gói và checksum, tài liệu, công bố giới hạn ký số và nền tảng. Chỉ publish khi các điều kiện đạt.

Không tự động publish từ CI. Giữ nguyên AppId, EXE nội bộ, bundle identifier và đường dẫn dữ liệu RC.2. Bảo lưu nhánh dự phòng và develop-flexible.

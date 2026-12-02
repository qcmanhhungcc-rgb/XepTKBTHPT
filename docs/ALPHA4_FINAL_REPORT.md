# Alpha.4 Final — ứng viên nghiệm thu

Nền tảng: 27138886d2d2ebf714fdb15cbe03c552f278eeb4.

- Bổ sung LocalBoundary cho hai Launcher: kiểm tra Host, Origin và Sec-Fetch-Site; không phải cơ chế xác thực người dùng cục bộ.
- Không đổi schema, thuật toán Solver, phiên bản hoặc thư mục dữ liệu.
- GitHub Actions chạy unittest trước khi đóng gói Windows.
- Bỏ đường dẫn CSDL khỏi cảnh báo phiên gián đoạn; phân biệt sự kiện lỗi khi thoát Windows.
- Thêm 8 kiểm thử, gồm khóa liên tiến trình và phục hồi marker sau os._exit.

## Kết quả kiểm thử
Linux: baseline 107/107 (3.372s); Final 115/115 (5.598s). OR-Tools chưa có trong môi trường này. Frontend chưa build được do cache npm thiếu vite 6.4.6. Chưa chạy GitHub Actions mới, macOS hoặc Windows thực tế.

## Tồn tại
Khóa chỉ bảo vệ Launcher hợp tác; Uvicorn trực tiếp và SQLite ngoài ứng dụng không bị khóa. API không xác thực ứng dụng cục bộ. Nhật ký backend.log/startup.log chưa xoay vòng; operations.log đã xoay vòng từ Step 9. Chưa kiểm chứng CP-SAT thực tế, đóng ứng dụng khi giải, nâng cấp dữ liệu thực và đóng gói trên hai hệ điều hành. Không coi đây là bản nghiệm thu cuối cùng trước khi hoàn thành checklist.

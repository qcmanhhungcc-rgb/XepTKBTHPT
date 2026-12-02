# Beta.1 – Kiểm thử nghiệp vụ thực tế

Mốc nền c09f8f4, Alpha.5 Final.2. Không đổi schema, Solver, trọng số hay mô hình 3 tiết chiều.

## Kiểm tra dữ liệu chỉ đọc
Dừng ứng dụng, sao lưu CSDL bằng chức năng sao lưu hiện có. Dùng bản sao độc lập để thử nghiệm. `python backend/beta1_audit.py /path/to/copy.sqlite3` liệt kê ID phương án; thêm `--project ID` để kiểm tra. Báo cáo JSON không chứa tên người, lớp hay đường dẫn CSDL. Mã thoát 2 nếu có lỗi. Số GV/lớp/môn là danh mục toàn CSDL; kế hoạch/phân công theo học kỳ; hoạt động theo phương án. Đơn vị kế hoạch giữ nguyên (chiều là buổi, không nhân 3). Chênh lệch phân công lưu với kế hoạch một GV chỉ là cảnh báo vì cơ chế phân công hiệu lực hiện có. Báo cáo không thay thế kiểm tra trước khi xếp, không chứng minh khả thi CP-SAT.

## Nghiệm thu thực tế
1. Kiểm tra số liệu danh mục và kế hoạch, báo cáo audit, kiểm tra trước khi xếp trong UI.
2. Xếp toàn trường cả hai buổi ở 30/120/300 giây (hoặc các mức UI hỗ trợ), ghi trạng thái, thời gian, objective, lỗi, số tiết thiếu; không so objective khác phạm vi.
3. Kiểm tra hoạt động, tiết khóa, tiết cố định, nhóm ghép, cụm chiều, xếp lại một phần và điều chỉnh thủ công trên bản sao.
4. So sánh phương án cùng phạm vi; kiểm tra Excel theo lớp/GV/tổ và VNEDU; không nhập thử vào dữ liệu VNEDU chính thức.
5. Kiểm tra sao lưu/phục hồi trên bản sao, khởi động lại, build Windows CI và thử bộ cài trên máy Windows riêng.

209 tests chạy trong môi trường phát triển Linux; chưa có OR-Tools, chưa build frontend hoặc kiểm thử dữ liệu trường thực tế. Beta.1 chỉ là mốc bắt đầu nghiệm thu, chưa phải bản phát hành.

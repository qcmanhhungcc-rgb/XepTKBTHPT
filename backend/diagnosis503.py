"""Read-only explanations; never infer infeasibility from a search limit."""

def explain(status):
    messages = {
        'INFEASIBLE': ('proven_infeasible', 'CP-SAT xác nhận mô hình hiện tại vô nghiệm. Chưa xác định được nhóm ràng buộc gây vô nghiệm nếu kiểm tra trước khi xếp không phát hiện xung đột.', ['Kiểm tra tiết cố định, tiết cấm và yêu cầu bắt buộc.', 'Rà soát giới hạn giáo viên, lớp, môn và số tiết kép.']),
        'UNKNOWN': ('undetermined', 'Chưa xác định được mô hình có nghiệm hay không.', ['Thử tăng giới hạn thời gian tìm kiếm.', 'Kiểm tra dữ liệu và phạm vi xếp.']),
        'MODEL_INVALID': ('invalid_model', 'Mô hình CP-SAT không hợp lệ.', ['Liên hệ quản trị phần mềm để kiểm tra mô hình.']),
        'CANCELLED': ('cancelled', 'Đã dừng lượt xếp; không kết luận vô nghiệm.', ['Bắt đầu lượt xếp mới khi cần.']),
    }
    if status not in messages:
        return None
    code, message, actions = messages[status]
    return dict(code=code, message=message, actions=actions, proven=status=='INFEASIBLE')


def preflight_report(problems):
    return dict(code='preflight_failed', message='Kiểm tra trước khi xếp phát hiện vấn đề.', issues=list(problems[:20]), total=len(problems), actions=['Đối chiếu kế hoạch, phân công và vị trí hợp lệ theo từng thông báo.', 'Kiểm tra các ràng buộc liên quan trước khi xếp lại.'])

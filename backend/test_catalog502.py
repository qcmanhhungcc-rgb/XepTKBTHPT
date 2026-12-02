import unittest
from fastapi import HTTPException
from constraint_catalog502 import audit_position, validate_limits, MATRIX_KINDS, POSITION_MODES

class CatalogTest(unittest.TestCase):
    def rules(self,*kinds):
        return {'teacher_rules':[dict(target_id=1,slot_id=2,kind=k) for k in kinds]}
    def test_matrix_vocabulary(self):
        self.assertEqual(set(MATRIX_KINDS.values()),set(POSITION_MODES))
        self.assertEqual(POSITION_MODES[MATRIX_KINDS['must_teach']],'hard')
    def test_hard_conflict(self):
        self.assertEqual(audit_position(self.rules('Cấm tiết','Bắt buộc dạy'))[0][0],'Lỗi')
    def test_scope(self):
        self.assertEqual(audit_position(self.rules('Cấm tiết','Bắt buộc dạy'),{3}),[])
    def test_duplicate(self):
        self.assertEqual(audit_position(self.rules('Ưu tiên tiết','Ưu tiên tiết'))[0][0],'Cảnh báo')
    def test_soft_conflict(self):
        self.assertEqual(audit_position(self.rules('Ưu tiên tiết','Hạn chế tiết'))[0][0],'Cảnh báo')
    def test_blocked_soft(self):
        self.assertEqual(audit_position(self.rules('Cấm tiết','Ưu tiên tiết'))[0][0],'Cảnh báo')
    def test_modes_preserved(self):
        for mode in ('hard','soft'):
            cfg={'max_day':dict(mode=mode,value=2,weight=50)}
            validate_limits(cfg,{'max_day':20},set())
            self.assertEqual(cfg['max_day']['mode'],mode)
    def test_soft_only(self):
        with self.assertRaises(HTTPException):
            validate_limits({'spread':dict(mode='hard',weight=50)}, {}, {'spread'})
    def test_invalid_weight(self):
        with self.assertRaises(HTTPException):
            validate_limits({'spread':dict(mode='soft',weight=True)}, {}, {'spread'})

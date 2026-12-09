import unittest
from flexible_certification11 import validate_selection

class CertificationTests(unittest.TestCase):
    def setUp(self):
        self.data=dict(slots=[dict(id=i,day=2,session='Sáng',period=i,activity='Linh hoạt') for i in range(1,6)],units=[dict(assignment_ids=[1],actual_periods=2,block_length=1,legacy_c123=False,session='Sáng',activity='Chính khóa')],assignments=[dict(assignment_id=1,plan_id=1,teacher_id=1,room_id=1,actual_periods=2)],plans=[dict(plan_id=1,class_id=1,subject_id=1,activity='Chính khóa',session='Sáng')],teachers=[dict(id=1,subject_id=1),dict(id=2,subject_id=1)])
        self.rules=dict(hard=[dict(source='double_period_rules',original=dict(subject_id=1,pairs=1))],blocked=[],occupied=[])
    def verify(self,ids=((0,(1,)),(0,(2,))),policy='legacy'):
        return validate_selection(self.data,self.rules,ids,policy)
    def test_valid(self): self.assertTrue(self.verify()['valid'])
    def test_gap(self): self.assertIn('legacy pair',self.verify(((0,(1,)),(0,(3,))))['violations'])
    def test_missing(self): self.assertIn('unit quantity',self.verify(((0,(1,)),))['violations'])
    def test_collision(self): self.assertIn('resource collision',self.verify(((0,(1,)),(0,(1,))))['violations'])
    def test_blocked(self):
        self.rules['blocked']=[('teacher',1,1)]; self.assertIn('blocked resource',self.verify()['violations'])
    def test_activity(self):
        self.rules['occupied']=[(1,1)]; self.assertIn('class activity overlap',self.verify()['violations'])
    def test_fixed(self):
        self.rules['hard'].append(dict(source='fixed_lessons',original=dict(assignment_id=1,slot_id=3))); self.assertIn('fixed lesson',self.verify()['violations'])
    def test_teacher(self):
        self.rules['hard'].append(dict(source='teacher_limits',target_id=1,rule='max_session',config=dict(value=1))); self.assertIn('max_session',self.verify()['violations'])
    def test_reserve(self):
        self.rules['hard'].append(dict(source='reserve_rules',original=dict(subject_id=1),config=dict(value=1,present=True))); self.assertIn('reserve',self.verify()['violations'])
    def test_flexible(self):
        self.rules['hard']=[]
        for n in range(1,6):
            self.data['units'][0].update(actual_periods=n,block_length=n); self.data['assignments'][0]['actual_periods']=n
            self.assertTrue(self.verify(((0,tuple(range(1,n+1))),),'flexible')['valid'])
    def test_conversion(self): self.assertIn('legacy pair conversion required',self.verify(policy='flexible')['violations'])
    def test_subject(self):
        self.rules['hard'].append(dict(source='subject_limits',target_id=1,rule='min_days',config=dict(value=2))); self.assertIn('subject min_days',self.verify()['violations'])

"""Experimental read-only timeframe domain model; not wired into V1.0 solver."""
from dataclasses import dataclass
from types import MappingProxyType

ACTIVITIES = ('Chính khóa', 'Dạy học buổi 2', 'Học ôn', 'Phụ đạo',
              'Bồi dưỡng HSG', 'Chuyên đề', 'Khác')
SESSIONS = ('Sáng', 'Chiều')

@dataclass(frozen=True)
class Slot:
    id: int
    term_id: int
    day: int
    session: str
    period: int
    activity: str | None

    @property
    def key(self):
        return self.day, self.session, self.period

    def accepts(self, activity, session='Cả hai'):
        return (activity in ACTIVITIES and session in ('Cả hai', self.session)
                and self.activity != 'Không sử dụng'
                and self.activity in (None, '', 'Linh hoạt', activity))

class Timeframe:
    """One term snapshot. Missing positions are unavailable, never synthesized."""
    def __init__(self, term_id, rows):
        if type(term_id) is not int or term_id <= 0:
            raise ValueError('Invalid term')
        by_id, by_key = {}, {}
        for row in rows:
            s = Slot(**{k: row[k] for k in Slot.__dataclass_fields__})
            if (type(s.id) is not int or s.id <= 0 or s.term_id != term_id
                or type(s.day) is not int or not 2 <= s.day <= 8
                or s.session not in SESSIONS or type(s.period) is not int
                or not 1 <= s.period <= 5
                or s.activity not in (*ACTIVITIES, None, '', 'Linh hoạt', 'Không sử dụng')):
                raise ValueError(f'Invalid slot: {s.id}')
            if s.id in by_id or s.key in by_key:
                raise ValueError(f'Duplicate slot: {s.id}')
            by_id[s.id] = by_key[s.key] = s
        self.term_id = term_id
        self.by_id = MappingProxyType(by_id)
        self.by_key = MappingProxyType(by_key)

    def candidates(self, activity, session='Cả hai'):
        if activity not in ACTIVITIES or session not in (*SESSIONS, 'Cả hai'):
            raise ValueError('Invalid teaching activity or session')
        return tuple(s.id for s in sorted(self.by_id.values(), key=lambda s: (s.day, SESSIONS.index(s.session), s.period)) if s.accepts(activity, session))

    def blocks(self, activity, length, session='Cả hai'):
        if type(length) is not int or not 1 <= length <= 5:
            raise ValueError('Invalid block length')
        valid = set(self.candidates(activity, session))
        result = []
        for sid in self.candidates(activity, session):
            s = self.by_id[sid]
            block = [self.by_key.get((s.day, s.session, s.period+i)) for i in range(length)]
            if all(x is not None and x.id in valid for x in block):
                result.append(tuple(x.id for x in block))
        return tuple(result)

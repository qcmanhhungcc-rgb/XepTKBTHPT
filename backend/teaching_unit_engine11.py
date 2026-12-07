"""Experimental period accounting and structural placement; no database writes."""
from dataclasses import dataclass
from timeframe_engine11 import ACTIVITIES, SESSIONS


def integer(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError('Invalid integer quantity')
    return value


@dataclass(frozen=True)
class TeachingUnit:
    assignment_ids: tuple[int, ...]
    activity: str
    session: str
    periods: int
    block_length: int = 1
    legacy_c123: bool = False

    def __post_init__(self):
        if (not isinstance(self.assignment_ids, tuple) or not self.assignment_ids
                or any(type(i) is not int or i <= 0 for i in self.assignment_ids)
                or len(set(self.assignment_ids)) != len(self.assignment_ids)):
            raise ValueError('Invalid assignment IDs')
        if self.activity not in ACTIVITIES or self.session not in (*SESSIONS, 'Cả hai'):
            raise ValueError('Invalid activity or session')
        integer(self.periods)
        integer(self.block_length, 1)
        if self.block_length > 5 or self.periods % self.block_length:
            raise ValueError('Invalid block length or indivisible periods')
        if type(self.legacy_c123) is not bool or (self.legacy_c123 and (self.session != 'Chiều' or self.block_length != 3)):
            raise ValueError('Invalid legacy placement policy')

    @property
    def block_count(self):
        return self.periods // self.block_length

    def candidates(self, timeframe):
        if not self.periods:
            return ()
        blocks = timeframe.blocks(self.activity, self.block_length, self.session)
        if self.legacy_c123:
            blocks = tuple(b for b in blocks if timeframe.by_id[b[0]].period == 1)
        return blocks


def from_legacy(row):
    """Convert an effective, NOT already expanded, V1.0 assignment exactly once."""
    n = integer(row['periods'])
    session = row['session']
    if session not in SESSIONS:
        raise ValueError('Legacy assignment needs explicit session')
    length = 3 if session == 'Chiều' else 1
    return TeachingUnit((row['id'],), row['activity'], session, n * length,
                        length, session == 'Chiều')


def split_shared(units, groups):
    """Allocate shared blocks from compatible individual units without double counting.

    Caller must validate same teacher/subject/room, distinct classes and term.
    Groups are TeachingUnit instances; no implicit policy conversion is allowed.
    """
    units, groups = tuple(units), tuple(groups)
    remaining = {}
    for u in units:
        if len(u.assignment_ids) != 1 or u.assignment_ids[0] in remaining:
            raise ValueError('Expected unique individual assignments')
        remaining[u.assignment_ids[0]] = u.periods
    by_id = {u.assignment_ids[0]: u for u in units}
    for g in groups:
        if len(g.assignment_ids) < 2 or not g.periods:
            raise ValueError('Invalid shared unit')
        for i in g.assignment_ids:
            u = by_id.get(i)
            if u is None or (u.activity, u.session, u.block_length, u.legacy_c123) != (g.activity, g.session, g.block_length, g.legacy_c123):
                raise ValueError('Incompatible shared assignment')
            remaining[i] -= g.periods
            if remaining[i] < 0:
                raise ValueError('Shared periods exceed assignment')
    from dataclasses import replace
    return groups + tuple(replace(u, periods=remaining[i]) for i,u in by_id.items() if remaining[i])

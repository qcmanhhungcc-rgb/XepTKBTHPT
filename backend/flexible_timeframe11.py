"""Read-only V2 structural placement report, not a feasibility solver."""
from flexible_repository11 import read_term
from timeframe_engine11 import Timeframe, SESSIONS
from teaching_unit_engine11 import TeachingUnit


def inspect_term(path, term_id):
    data = read_term(path, term_id)
    frame = Timeframe(term_id, data['slots'])
    sessions = []
    for day in range(2, 9):
        for session in SESSIONS:
            slots = [frame.by_key.get((day, session, p)) for p in range(1, 6)]
            sessions.append(dict(day=day, session=session,
                positions=[dict(period=p, slot_id=s.id if s else None,
                    activity=s.activity if s else None,
                    enabled=bool(s and s.activity != 'Không sử dụng'))
                    for p,s in enumerate(slots,1)],
                active_count=sum(s is not None and s.activity != 'Không sử dụng' for s in slots)))
    units = []
    for row in data['units']:
        unit = TeachingUnit(tuple(row['assignment_ids']), row['activity'], row['session'],
            row['actual_periods'], row['block_length'], bool(row['legacy_c123']))
        blocks = unit.candidates(frame)
        # Equal-length intervals: earliest finish greedy gives maximum disjoint blocks.
        used = set()
        capacity = 0
        for block in blocks:
            if not used.intersection(block):
                used.update(block)
                capacity += 1
        units.append(dict(unit_id=row['id'], assignment_ids=list(unit.assignment_ids),
            activity=unit.activity, session=unit.session, legacy_c123=unit.legacy_c123,
            actual_periods=unit.periods, block_length=unit.block_length,
            required_blocks=unit.block_count, candidate_blocks=blocks,
            disjoint_capacity=capacity, structural_shortage=capacity < unit.block_count))
    return dict(term_id=term_id, totals=data['totals'], slot_count=len(frame.by_id),
        sessions=sessions, units=units, structural_shortages=sum(u['structural_shortage'] for u in units))


if __name__ == '__main__':
    import argparse, json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database'); parser.add_argument('term', type=int)
    args = parser.parse_args()
    print(json.dumps(inspect_term(args.database, args.term), ensure_ascii=False, indent=2))

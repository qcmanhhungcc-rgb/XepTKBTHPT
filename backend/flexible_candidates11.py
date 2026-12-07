"""Per-compilation block cache and exact disjoint capacity diagnostics."""
from collections import defaultdict

class BlockCache:
    def __init__(self, timeframe):
        self.timeframe = timeframe
        self.cache = {}

    def blocks(self, unit):
        key = (unit.activity, unit.session, unit.block_length, unit.legacy_c123)
        if not unit.periods:
            return ()
        if key not in self.cache:
            self.cache[key] = unit.candidates(self.timeframe)
        return self.cache[key]


def capacities(timeframe, counts, candidates):
    """Maximum nonoverlapping blocks per unit, ignoring other units."""
    groups = defaultdict(list)
    for c in candidates:
        first, last = (timeframe.by_id[s] for s in (c.slots[0], c.slots[-1]))
        groups[c.unit, first.day, first.session].append((first.period, last.period))
    result = [0] * len(counts)
    for (i, _, _), intervals in groups.items():
        end = 0
        for start, finish in sorted(intervals, key=lambda x: (x[1], x[0])):
            if start > end:
                result[i] += 1
                end = finish
    return tuple(result)

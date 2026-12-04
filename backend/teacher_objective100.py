"""Shared teacher objective semantics (active days only)."""

def daily_range(loads):
    active = [n for n in loads if n > 0]
    return max(active)-min(active) if active else 0


def add_daily_range(model, day_counts):
    # 20 is the supported maximum daily load (two sessions of ten).
    sentinel = 20
    lows = []
    for on, count in day_counts:
        low = model.NewIntVar(0, sentinel, 'active_daily_load')
        model.Add(low == count).OnlyEnforceIf(on)
        model.Add(low == sentinel).OnlyEnforceIf(on.Not())
        lows.append(low)
    hi = model.NewIntVar(0, sentinel, 'max_daily_load')
    lo = model.NewIntVar(0, sentinel, 'min_active_daily_load')
    spread = model.NewIntVar(0, sentinel, 'daily_range')
    model.AddMaxEquality(hi, [n for _, n in day_counts])
    model.AddMinEquality(lo, lows)
    model.AddMaxEquality(spread, [0, hi-lo])
    return spread

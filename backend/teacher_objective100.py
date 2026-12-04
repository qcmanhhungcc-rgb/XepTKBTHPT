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


def daily_balance(loads):
    """Range plus mean pairwise squared difference, rounded up (active days)."""
    from itertools import combinations
    active = [n for n in loads if n > 0]
    pairs = list(combinations(active, 2))
    return daily_range(active) + ((sum((a-b)**2 for a,b in pairs)+len(pairs)-1)//len(pairs) if pairs else 0)


def add_daily_balance(model, day_counts):
    from itertools import combinations
    costs = []
    for (on_a,a),(on_b,b) in combinations(day_counts,2):
        both = model.NewBoolVar('balance_pair_active')
        model.AddMinEquality(both,[on_a,on_b])
        diff = model.NewIntVar(-20,20,'balance_difference')
        model.Add(diff == a-b).OnlyEnforceIf(both)
        model.Add(diff == 0).OnlyEnforceIf(both.Not())
        square = model.NewIntVar(0,400,'balance_square')
        model.AddMultiplicationEquality(square,[diff,diff])
        costs.append((both,square))
    spread = add_daily_range(model,day_counts)
    if not costs:
        return spread
    count = model.NewIntVar(0,len(costs),'balance_pairs')
    model.Add(count == sum(on for on,_ in costs))
    divisor = model.NewIntVar(1,len(costs),'balance_divisor')
    model.AddMaxEquality(divisor,[1,count])
    numerator = model.NewIntVar(0,401*len(costs),'balance_numerator')
    model.Add(numerator == sum(v for _,v in costs)+divisor-1)
    mean = model.NewIntVar(0,400,'balance_mean')
    model.AddDivisionEquality(mean,numerator,divisor)
    return spread+mean

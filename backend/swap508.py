"""Deterministic ranking and bounded search helpers for manual adjustments."""

def impact(changes, steps):
    return dict(periods=len(changes), units=len(steps),
                classes=len({r['class_id'] for r in changes}),
                teachers=len({r['teacher_id'] for r in changes if r.get('teacher_id') is not None}))


def rank(option):
    a=option['after']; i=option['impact']
    return (a['hard'], i['periods'], i['classes'], i['teachers'],
            a['gaps'], a['cost'], a['class_gaps'], i['units'])


def new_issues(before, after):
    from collections import Counter
    return list((Counter(after)-Counter(before)).elements())

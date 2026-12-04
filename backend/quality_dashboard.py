"""Read-only overview of existing quality checks; no new scoring formula."""

def summarize(q, session_scope=None):
    t, c, s = (q[k] for k in ('teacher_quality','class_quality','subject_quality'))
    teachers = t['teachers']
    expected, actual = q['expected'], q['actual']
    return dict(expected=expected, actual=actual,
                completion_percent=round(100*actual/expected, 2) if expected else None,
                issue_count=len(q['issues']), partial=q['scope'] is not None or session_scope in ('morning','afternoon'),
                session_scope=session_scope, active_teachers=t['active_teachers'], active_classes=c['active_classes'],
                single_sessions=t['total_single_sessions'], teachers_with_single=sum(r['single_sessions']>0 for r in teachers),
                sessions_over_four=sum(r['sessions_over_four'] for r in teachers),
                teacher_gaps=t['total_gaps'], class_gaps=c['total_gaps'],
                activity_periods=sum(r['activity_periods'] for r in c['classes']),
                fixed_ok=q['fixed_ok'], fixed_total=q['fixed_total'],
                required_pairs=s['required_double_periods'], missing_pairs=s['missing_double_periods'],
                unexpected_pairs=s['unexpected_double_periods'])

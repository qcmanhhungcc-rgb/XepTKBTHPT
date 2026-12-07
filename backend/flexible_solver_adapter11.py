"""Read-only bridge from V2 repository to experimental structural CP-SAT model."""
from flexible_repository11 import read_term
from flexible_candidates11 import capacities
from timeframe_engine11 import Timeframe
from flexible_final11 import compile_draft
from solver_integration11 import compile_preview, build_model


def adapt(data, *, blocked=(), occupied=()):
    report = compile_draft(data)
    if not report['ready']:
        raise ValueError('Flexible data not ready')
    # Use persisted units, not regenerated draft units, preserving their identity.
    units = [dict(assignment_ids=u['assignment_ids'], periods=u['actual_periods'],
                  activity=u['activity'], session=u['session'],
                  block_length=u['block_length'], legacy_c123=bool(u['legacy_c123']))
             for u in data['units']]
    preview = dict(format='legacy-preview-v1', ready=True, errors=[],
                   term_id=data['term_id'], slots=data['slots'], units=units,
                   plans=[dict(p,id=p['plan_id']) for p in data['plans']],
                   assignments=[dict(a,id=a['assignment_id']) for a in data['assignments']])
    counts,candidates = compile_preview(preview, blocked=blocked, occupied=occupied)
    totals = dict(plan_periods=sum(p['actual_periods'] for p in data['plans']),
                  assignment_periods=sum(a['actual_periods'] for a in data['assignments']),
                  teacher_periods=sum(u['periods'] for u in units))
    if totals != data['totals'] or totals != {k:report['totals'][k] for k in totals}:
        raise ValueError('Period accounting mismatch')
    capacity = capacities(Timeframe(data['term_id'], data['slots']), counts, candidates)
    return dict(capacity=capacity,counts=counts,candidates=candidates,unit_ids=tuple(u['id'] for u in data['units']),totals=totals)


def load(path,term_id,**kwargs):
    return adapt(read_term(path,term_id),**kwargs)


def model_for(path,term_id,**kwargs):
    adapted=load(path,term_id,**kwargs)
    return adapted,build_model(adapted['counts'],adapted['candidates'])


if __name__=='__main__':
    import argparse,json
    from collections import Counter
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('database'); p.add_argument('term',type=int); a=p.parse_args()
    r=load(a.database,a.term); n=Counter(c.unit for c in r['candidates'])
    print(json.dumps(dict(persisted=False,totals=r['totals'],units=len(r['counts']),
                          required_blocks=sum(r['counts']),candidates=len(r['candidates']),
                          insufficient_disjoint_capacity=[uid for i,uid in enumerate(r['unit_ids']) if r['capacity'][i]<r['counts'][i]],
                          insufficient_candidates=[uid for i,uid in enumerate(r['unit_ids']) if n[i]<r['counts'][i]]),indent=2))

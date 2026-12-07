"""Experimental structural model, deliberately not a production scheduling entrypoint."""
from collections import defaultdict
from dataclasses import dataclass
from timeframe_engine11 import Timeframe
from teaching_unit_engine11 import TeachingUnit
from flexible_candidates11 import BlockCache

@dataclass(frozen=True)
class Candidate:
    unit: int
    slots: tuple
    resources: tuple


def compile_preview(report, *, blocked=(), occupied=()):
    """Compile a ready legacy projection; blocked keys: (kind,id,slot).
    occupied keys: (class_id,slot). Caller supplies current project restrictions.
    """
    if report.get('format') != 'legacy-preview-v1' or report.get('ready') is not True or report.get('errors'):
        raise ValueError('Compatibility preview is not ready')
    tf = Timeframe(report['term_id'], report['slots'])
    cache = BlockCache(tf)
    plans = {p['id']:p for p in report['plans']}
    assignments = {a['id']:a for a in report['assignments']}
    if len(plans)!=len(report['plans']) or len(assignments)!=len(report['assignments']):
        raise ValueError('Duplicate source IDs')
    blocked, occupied = set(blocked), set(occupied)
    candidates, counts, totals = [], [], defaultdict(int)
    for i, raw in enumerate(report['units']):
        u = TeachingUnit(**dict(raw, assignment_ids=tuple(raw['assignment_ids'])))
        counts.append(u.block_count)
        targets, classes, signatures = set(), set(), set()
        for aid in u.assignment_ids:
            a = assignments[aid]; p = plans[a['plan_id']]
            cl = p['class_id']
            if cl in classes or p['term_id'] != tf.term_id or (p['activity'],p['session']) != (u.activity,u.session):
                raise ValueError('Incompatible unit members')
            classes.add(cl)
            signatures.add((a['teacher_id'],p['subject_id'],a['room_id']))
            totals[aid] += u.periods
            for kind, target in [('class',cl),('teacher',a['teacher_id']),('subject',p['subject_id']),('room',a['room_id'])]:
                if target is not None: targets.add((kind,target))
        if len(signatures)!=1 or next(iter(signatures))[0] is None:
            raise ValueError('Incompatible teaching resources')
        for block in cache.blocks(u):
            if any((k,t,s) in blocked for k,t in targets for s in block) or any((cl,s) in occupied for cl in classes for s in block):
                continue
            candidates.append(Candidate(i,block,tuple(sorted((k,t,s) for k,t in targets if k!='subject' for s in block))))
    if any(totals[a]!=row['actual_periods'] for a,row in assignments.items()):
        raise ValueError('Unit totals differ from assignments')
    return tuple(counts), tuple(candidates)


def build_model(counts, candidates):
    """CP-SAT structural prototype: exact block counts and resource exclusivity only."""
    from ortools.sat.python import cp_model
    model = cp_model.CpModel()
    variables, by_unit, resources = [], defaultdict(list), defaultdict(list)
    for i,c in enumerate(candidates):
        v = model.NewBoolVar(f'placement_{i}')
        variables.append(v); by_unit[c.unit].append(v)
        for r in c.resources: resources[r].append(v)
    for i,n in enumerate(counts): model.Add(sum(by_unit[i]) == n)
    for vs in resources.values(): model.Add(sum(vs)<=1)
    return model, tuple(variables)

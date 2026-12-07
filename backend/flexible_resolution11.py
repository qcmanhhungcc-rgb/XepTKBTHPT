"""Read-only preflight gate and explicit, snapshot-bound relaxation confirmation."""
import hashlib
import json
from contextlib import closing
import sqlite3
from flexible_repository11 import connect, validate, term_snapshot
from flexible_hard_constraints11 import inventory
from flexible_hard_integration11 import compile_hard
from flexible_advanced_hard11 import classify
from flexible_preflight11 import capacity_report, changed_rules, verify


def fingerprint(data, rules):
    return hashlib.sha256(json.dumps([data,rules],sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def resolve(data,rules,adapted,obligations,report,*,confirmation=None,seconds=30,budget=10):
    if not 0 < seconds <= 120 or type(budget) is not int or not 0 <= budget <= 100:
        raise ValueError('Invalid budget')
    token=fingerprint(data,rules)
    out=dict(snapshot=token,persisted=False,solver_ready=False,diagnostic_only=True,
             baseline_report=report,state='blocked',baseline=None,proposals=[],confirmed=None)
    if classify(rules)[1]:
        out['state']='unsupported_hard'; return out
    if confirmation is not None:
        if not isinstance(confirmation,dict) or set(confirmation)!={'snapshot','teacher_id','old_limit','new_limit'}:
            raise ValueError('Invalid confirmation')
        if confirmation['snapshot']!=token:
            out['state']='stale_confirmation'; return out
    baseline=verify(data,adapted,obligations,rules,seconds); out['baseline']=baseline
    if baseline['verified']:
        out['state']='original_feasible'; return out
    if baseline['status']!='INFEASIBLE':
        out['state']='undetermined'; return out
    proposals=[dict(snapshot=token,teacher_id=r['teacher_id'],old_limit=r['max_session'],new_limit=r['proposed_max_session'])
               for r in capacity_report(data,adapted,rules) if r['deficit'] and r['proposed_max_session'] is not None]
    if confirmation is not None:
        if any(type(confirmation[k]) is not int for k in ('teacher_id','old_limit','new_limit')) or confirmation not in proposals:
            out['state']='invalid_confirmation'; return out
        trial=verify(data,adapted,obligations,changed_rules(rules,confirmation['teacher_id'],confirmation['new_limit']),seconds)
        out['confirmed']=dict(confirmation=confirmation,**trial)
        out['state']='confirmed_preview' if trial['verified'] else 'confirmation_not_verified'
        return out
    for p in proposals[:budget]:
        trial=verify(data,adapted,obligations,changed_rules(rules,p['teacher_id'],p['new_limit']),seconds)
        out['proposals'].append(dict(confirmation=p,**trial))
    out['state']='awaiting_confirmation' if any(p['verified'] for p in out['proposals']) else 'no_verified_resolution'
    return out


def run(path,project_id,**kwargs):
    with closing(connect(path)) as c:
        c.execute('BEGIN'); validate(c); c.row_factory=sqlite3.Row
        rules=inventory(c,project_id); data=term_snapshot(c,rules['term_id'])
        adapted,obligations,report=compile_hard(data,rules)
    return resolve(data,rules,adapted,obligations,report,**kwargs)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('project',type=int)
    p.add_argument('--confirmation'); p.add_argument('--seconds',type=float,default=30); p.add_argument('--budget',type=int,default=10)
    a=p.parse_args(); confirmation=None
    if a.confirmation:
        with open(a.confirmation,encoding='utf-8') as f: confirmation=json.load(f)
    print(json.dumps(run(a.database,a.project,confirmation=confirmation,seconds=a.seconds,budget=a.budget),ensure_ascii=False,indent=2))

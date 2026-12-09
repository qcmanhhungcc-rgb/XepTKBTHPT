"""Read-only soft objective inventory; coefficients, not objective expressions."""
import json
import sqlite3
from collections import Counter
from contextlib import closing
from flexible_repository11 import connect, validate, term_snapshot
from flexible_hard_constraints11 import inventory
from optimization import DEFAULT, KEYS, PRESETS, quality_config



def profile(rows):
    if not rows:
        return {'preset':'balanced','weights':DEFAULT.copy()}
    if len(rows) != 1:
        raise ValueError('Duplicate optimization profiles')
    p = json.loads(rows[0]['config'])
    if not isinstance(p,dict):
        raise ValueError('Invalid optimization profile')
    w, name = p.get('weights'), p.get('preset')
    if name not in (*PRESETS,'custom') or not isinstance(w,dict) or set(w)!=set(KEYS) or any(type(v)!=int or not 0<=v<=100 for v in w.values()):
        raise ValueError('Invalid optimization profile')
    return {'preset':'custom' if name in PRESETS and w!=PRESETS[name] else name,'weights':dict(w)}


def audit(data, rules):
    errors = list(rules['errors'])
    result = dict(project_id=rules['project_id'],term_id=data['term_id'],persisted=False,
                  solver_ready=False,objective_ready=False,compatibility_gate_pass=False,
                  explicit_soft=len(rules['soft']),hard_total=len(rules['hard']),
                  counts=dict(Counter(r['source'] for r in rules['soft'])),errors=errors,
                  terms=[],profile=None)
    try:
        p=profile(rules['optimization_profiles'])
    except (ValueError,TypeError,KeyError) as e:
        errors.append({'message':str(e)}); result['audit_valid']=False; return result
    result['profile']=p; w=p['weights']
    plans={r['plan_id']:r for r in data['plans']}
    active={'teacher':{a['teacher_id'] for a in data['assignments']},
            'class':{plans[a['plan_id']]['class_id'] for a in data['assignments']},
            'subject':{plans[a['plan_id']]['subject_id'] for a in data['assignments']}}
    configs={g:{} for g in active}
    terms=result['terms']
    for r in rules['hard']+rules['soft']:
        source=r['source']; g=r.get('kind'); key=r.get('rule')
        if g in configs and source==g+'_limits':
            cfg=configs[g].setdefault(r['target_id'],{})
            if key in cfg: errors.append({'message':'Duplicate advanced rule','source':source,'target_id':r['target_id'],'rule':key})
            cfg[key]=dict(r['config'])
        if r['mode']!='soft': continue
        if source in ('teacher_rules','class_rules','subject_rules','room_rules') and key in ('Hạn chế tiết','Ưu tiên tiết'):
            terms.append(dict(source=source,target_id=r['target_id'],slot_id=r['slot_id'],rule=key,origin='explicit',raw_weight=r['original']['weight'],coefficient=r['original']['weight']*w['position']*100*(-1 if key=='Ưu tiên tiết' else 1),applicable=True,stage='4D'))
        elif source=='reserve_rules':
            terms.append(dict(source=source,target_id=r['original']['subject_id'],rule='reserve',origin='explicit',raw_weight=r['config']['weight'],coefficient=r['config']['weight']*10000,config=dict(r['config']),applicable=True,stage='4D'))
        elif not (g in configs and source==g+'_limits'):
            errors.append({'message':'Unsupported soft source','source':source,'rule':key})
    for g in active:
        for target in sorted(active[g] | set(configs[g])):
            raw=configs[g].get(target,{})
            scaled=quality_config(raw,w,g) if target in active[g] else {k:{**v,'weight':v['weight']*w[g]*w.get(g+'_'+k,100)} for k,v in raw.items()}
            for key,cfg in sorted(scaled.items()):
                if cfg['mode']!='soft': continue
                terms.append(dict(source=g+'_limits',target_id=target,rule=key,origin='explicit' if key in raw else 'implicit',raw_weight=raw.get(key,{'weight':1})['weight'],coefficient=cfg['weight'],config=dict(raw.get(key,{'mode':'soft','weight':1})),applicable=target in active[g],stage='4B' if g=='teacher' else '4C'))
    result['implicit_soft']=sum(t['origin']=='implicit' for t in terms)
    result['explicit_accounted']=sum(t['origin']=='explicit' for t in terms)
    result['zero_coefficient']=sum(t['coefficient']==0 for t in terms)
    result['inactive_advanced']=sum(not t['applicable'] for t in terms)
    result['audit_valid']=bool(rules['inventory_valid'] and not errors and result['explicit_accounted']==result['explicit_soft'] and rules['term_id']==data['term_id'])
    return result


def run(path, project_id):
    with closing(connect(path)) as c:
        c.execute('BEGIN'); validate(c); c.row_factory=sqlite3.Row
        rules=inventory(c,project_id)
        return audit(term_snapshot(c,rules['term_id']),rules)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('project',type=int); a=p.parse_args()
    r=run(a.database,a.project); print(json.dumps(r,ensure_ascii=False,indent=2)); raise SystemExit(0 if r['audit_valid'] else 2)

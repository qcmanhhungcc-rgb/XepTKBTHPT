"""Step 3A: read-only project constraint inventory; not a solver enforcement layer."""
import json
import sqlite3
from contextlib import closing
from flexible_repository11 import connect, validate
from constraint_catalog502 import POSITION_MODES, LIMIT_KINDS, validate_limits
import teacher_limits, class_limits, subject_limits
from fastapi import HTTPException


def read_constraints(path, project_id):
    with closing(connect(path)) as c:
        c.execute('BEGIN')
        validate(c)
        c.row_factory = sqlite3.Row
        return inventory(c, project_id)


def inventory(c, project_id):
    project = c.execute('SELECT term_id FROM projects WHERE id=?', (project_id,)).fetchone()
    if project is None:
        raise ValueError('Unknown project')
    term = project[0]
    slots = {r[0] for r in c.execute('SELECT id FROM slots WHERE term_id=?', (term,))}
    assignments = {r[0] for r in c.execute('SELECT a.id FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE p.term_id=?', (term,))}
    entities = {k: {r[0] for r in c.execute('SELECT id FROM '+t)} for k,t in [('teacher','teachers'),('class','classes'),('subject','subjects'),('room','rooms'),('activity','activities')]}
    hard, soft, errors = [], [], []
    blocked, occupied = set(), set()
    def rows(table):
        return [dict(r) for r in c.execute('SELECT * FROM '+table+' WHERE project_id=? ORDER BY rowid', (project_id,))]
    def issue(table, row, message):
        errors.append(dict(source=table, row=row, message=message))
    def add(table, row, mode, stage, **fields):
        (hard if mode=='hard' else soft).append(dict(source=table, mode=mode, stage=stage, original=row, **fields))
    for kind in ('teacher','class','subject','room'):
        table=kind+'_rules'
        for r in rows(table):
            target, slot, rule = r['target_id'], r['slot_id'], r['kind']
            if target not in entities[kind]:
                issue(table,r,'Unknown target'); continue
            if rule in POSITION_MODES:
                mode=POSITION_MODES[rule]
                if slot not in slots or r['limit_value'] is not None or (mode=='soft' and (type(r['weight'])!=int or not 1<=r['weight']<=100)):
                    issue(table,r,'Invalid position rule'); continue
                add(table,r,mode,'3B' if mode=='hard' else '4',kind=kind,target_id=target,slot_id=slot,rule=rule)
                if rule=='Cấm tiết': blocked.add((kind,target,slot))
            elif rule in LIMIT_KINDS:
                if slot is not None or type(r['limit_value'])!=int or not 1<=r['limit_value']<=40:
                    issue(table,r,'Invalid basic limit'); continue
                add(table,r,'hard','3C',kind=kind,target_id=target,rule=rule,value=r['limit_value'])
            else: issue(table,r,'Unknown position rule')
    for kind,module in [('teacher',teacher_limits),('class',class_limits),('subject',subject_limits)]:
        table=kind+'_limits'
        for r in rows(table):
            target=r[kind+'_id']
            try:
                cfg=json.loads(r['config'])
                if target not in entities[kind] or not isinstance(cfg,dict): raise ValueError('Invalid target/config')
                validate_limits(cfg,module.LIMITS,module.SOFT)
            except (ValueError,TypeError,HTTPException) as e:
                issue(table,r,str(getattr(e,'detail',str(e)))); continue
            for key,value in sorted(cfg.items()):
                add(table,r,value['mode'],'3C' if value['mode']=='hard' else '4',kind=kind,target_id=target,rule=key,config=value)
    for r in rows('reserve_rules'):
        try:
            cfg=json.loads(r['config'])
            if r['subject_id'] not in entities['subject'] or not isinstance(cfg,dict) or cfg.get('mode') not in ('hard','soft') or type(cfg.get('value'))!=int or not 1<=cfg['value']<=20 or type(cfg.get('weight'))!=int or not 1<=cfg['weight']<=100 or type(cfg.get('present'))!=bool: raise ValueError('Invalid reserve rule')
        except (ValueError,TypeError) as e:
            issue('reserve_rules',r,str(e)); continue
        add('reserve_rules',r,cfg['mode'],'3C' if cfg['mode']=='hard' else '4',config=cfg)
    for r in rows('double_period_rules'):
        if r['subject_id'] not in entities['subject'] or r['enabled'] not in (0,1) or type(r['pairs'])!=int or r['pairs']<0:
            issue('double_period_rules',r,'Invalid double rule'); continue
        if r['enabled']: add('double_period_rules',r,'hard','3C')
    for r in rows('fixed_lessons'):
        if r['assignment_id'] not in assignments or r['slot_id'] not in slots:
            issue('fixed_lessons',r,'Invalid assignment or slot'); continue
        add('fixed_lessons',r,'hard','3B')
    for r in rows('class_activities'):
        if r['class_id'] not in entities['class'] or r['activity_id'] not in entities['activity'] or r['slot_id'] not in slots:
            issue('class_activities',r,'Invalid class, activity or slot'); continue
        occupied.add((r['class_id'],r['slot_id']))
        add('class_activities',r,'hard','3B')
    for r in hard:
        if r.get('rule')=='Bắt buộc dạy' and (r['kind'],r['target_id'],r['slot_id']) in blocked:
            issue(r['source'],r['original'],'Conflicting ban and mandatory teaching')
    return dict(project_id=project_id,term_id=term,persisted=False,inventory_valid=not errors,solver_ready=False,hard=hard,soft=soft,errors=errors,blocked=sorted(blocked),occupied=sorted(occupied),pending_hard=len(hard),implicit_policies=['Legacy morning double-period policy (including unconfigured subjects)','Resource exclusivity and activity compatibility'],optimization_profiles=rows('optimization_profiles'),disabled_double_rules=[r for r in rows('double_period_rules') if r['enabled']==0])


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('project',type=int); a=p.parse_args()
    report=read_constraints(a.database,a.project)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    raise SystemExit(0 if report['inventory_valid'] else 1)

"""Read-only factorial diagnostic; partial models are not valid timetables."""
from contextlib import closing
from itertools import product
import sqlite3
from flexible_repository11 import connect, validate, term_snapshot
from flexible_hard_constraints11 import inventory
from flexible_hard_integration11 import compile_hard
from flexible_advanced_hard11 import add_advanced, classify
from solver_integration11 import build_model


def scenarios():
    # Double rules and default policy are coupled: test default alone separately.
    return [(teacher, policy) for teacher, policy in product((False, True), ('off','default','configured'))]


def diagnose(path, project_id, seconds=30):
    from ortools.sat.python import cp_model
    if not 0 < seconds <= 120: raise ValueError('seconds must be in (0,120]')
    with closing(connect(path)) as c:
        c.execute('BEGIN'); validate(c); c.row_factory=sqlite3.Row
        rules=inventory(c,project_id); data=term_snapshot(c,rules['term_id'])
        adapted, obligations, report=compile_hard(data,rules)
    supported,pending=classify(rules)
    if pending: raise ValueError('Unsupported advanced rules')
    results=[]
    for teacher,policy in scenarios():
        model,variables=build_model(adapted['counts'],adapted['candidates'])
        for indices,exact in obligations:
            total=sum(variables[i] for i in indices)
            model.Add(total==1 if exact else total>=1)
        selected=[r for r in supported if (teacher and r['source']=='teacher_limits') or (policy=='configured' and r['source']=='double_period_rules')]
        add_advanced(model,variables,data,adapted,dict(hard=selected),morning_policy=policy!='off')
        error=model.Validate()
        if error: raise ValueError(error)
        solver=cp_model.CpSolver(); solver.parameters.max_time_in_seconds=seconds; solver.parameters.num_search_workers=4
        status=solver.Solve(model)
        result=dict(teacher_limits=teacher,morning_policy=policy,status=solver.StatusName(status),wall_time=solver.WallTime(),advanced_rules=len(selected))
        if status in (cp_model.FEASIBLE,cp_model.OPTIMAL): result['selected_blocks']=sum(solver.Value(v) for v in variables)
        results.append(result)
    return dict(baseline=report,persisted=False,solver_ready=False,diagnostic_only=True,scenarios=results)


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('project',type=int); p.add_argument('--seconds',type=float,default=30); a=p.parse_args()
    print(json.dumps(diagnose(a.database,a.project,a.seconds),ensure_ascii=False,indent=2))

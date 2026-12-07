"""Read-only teacher-rule conflict isolation; never publishes a timetable."""
import sqlite3
from contextlib import closing
from flexible_repository11 import connect, validate, term_snapshot
from flexible_hard_constraints11 import inventory
from flexible_hard_integration11 import compile_hard
from flexible_advanced_hard11 import add_advanced, classify
from solver_integration11 import build_model


def isolate(indices, solve, budget=100):
    """Deletion filter: only proven infeasible subsets replace the current set."""
    core=list(indices); trials=[]
    def run(ids):
        status=solve(ids); trials.append(dict(indices=list(ids),status=status)); return status
    if run([]) not in ('OPTIMAL','FEASIBLE'):
        return dict(core=[],minimal=False,trials=trials,reason='baseline_not_proven_feasible')
    if run(core)!='INFEASIBLE':
        return dict(core=[],minimal=False,trials=trials,reason='full_not_proven_infeasible')
    for i in list(core):
        if len(trials)>=budget: break
        subset=[j for j in core if j!=i]
        if run(subset)=='INFEASIBLE': core=subset
    minimal=all(any(set(j for j in core if j!=i)<=set(t['indices']) and t['status'] in ('OPTIMAL','FEASIBLE') for t in trials) for i in core)
    return dict(core=core,minimal=minimal,trials=trials,reason='proven_infeasible_subset')


def diagnose(path, project_id, seconds=5, budget=100):
    from ortools.sat.python import cp_model
    if not 0<seconds<=30 or not 2<=budget<=200: raise ValueError('Invalid diagnostic budget')
    with closing(connect(path)) as c:
        c.execute('BEGIN'); validate(c); c.row_factory=sqlite3.Row
        rules=inventory(c,project_id); data=term_snapshot(c,rules['term_id'])
        adapted,obligations,report=compile_hard(data,rules)
        names={r['id']:r['name'] for r in c.execute('SELECT id,name FROM teachers')}
    supported,pending=classify(rules)
    if pending: raise ValueError('Unsupported advanced rules')
    teacher=[r for r in supported if r['source']=='teacher_limits']
    def solve(ids):
        model,vs=build_model(adapted['counts'],adapted['candidates'])
        for ix,exact in obligations:
            total=sum(vs[i] for i in ix); model.Add(total==1 if exact else total>=1)
        add_advanced(model,vs,data,adapted,dict(hard=[teacher[i] for i in ids]),morning_policy=False)
        error=model.Validate()
        if error: raise ValueError(error)
        solver=cp_model.CpSolver(); solver.parameters.max_time_in_seconds=seconds; solver.parameters.num_search_workers=4
        return solver.StatusName(solver.Solve(model))
    result=isolate(range(len(teacher)),solve,budget)
    result.update(persisted=False,solver_ready=False,diagnostic_only=True,baseline=report,
                  rules=[dict(index=i,teacher_id=r['target_id'],teacher_name=names.get(r['target_id']),rule=r['rule'],config=r['config']) for i,r in enumerate(teacher)])
    return result


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('project',type=int); p.add_argument('--seconds',type=float,default=5); p.add_argument('--budget',type=int,default=100); a=p.parse_args()
    print(json.dumps(diagnose(a.database,a.project,a.seconds,a.budget),ensure_ascii=False,indent=2))

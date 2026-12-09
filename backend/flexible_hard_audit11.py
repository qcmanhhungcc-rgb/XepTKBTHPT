"""Read-only coverage gate; classification is not proof of semantic parity."""
from collections import Counter
from contextlib import closing
import sqlite3
from flexible_repository11 import connect, validate, term_snapshot
from flexible_hard_constraints11 import inventory
from flexible_hard_integration11 import compile_hard
from flexible_advanced_hard11 import classify


def audit(rules, data, baseline=None):
    supported, pending = classify(rules)
    position = [r for r in rules['hard'] if r['stage']=='3B']
    counts = Counter((r['source'], r.get('rule','')) for r in pending)
    gaps = ['legacy_pair_same_unit_and_activity_parity_unverified',
            'flexible_morning_block_policy_unverified',
            'independent_result_validation_pending']
    if rules.get('errors') or not rules['inventory_valid']:
        gaps.append('invalid_inventory')
    if pending:
        gaps.append('unsupported_hard_rules')
    if baseline is None or not baseline['step3b_precheck_ok']:
        gaps.append('position_precheck_not_passed')
    return dict(project_id=rules['project_id'], term_id=data['term_id'],
                persisted=False, diagnostic_only=True, solver_ready=False,
                compatibility_gate_pass=False, hard_total=len(rules['hard']),
                position_classified=len(position), advanced_classified=len(supported),
                unsupported_hard=len(pending), soft_pending=len(rules['soft']),
                unsupported_types=[dict(source=s,rule=k,count=n) for (s,k),n in sorted(counts.items())],
                unsupported_rules=pending, inventory_errors=rules['errors'],
                compatibility_gaps=gaps, baseline_report=baseline)


def run(path, project_id):
    with closing(connect(path)) as c:
        c.execute('BEGIN'); validate(c); c.row_factory=sqlite3.Row
        rules=inventory(c,project_id); data=term_snapshot(c,rules['term_id'])
        baseline=None
        if rules['inventory_valid']:
            _,_,baseline=compile_hard(data,rules)
        return audit(rules,data,baseline)


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('database'); p.add_argument('project',type=int)
    a=p.parse_args(); report=run(a.database,a.project)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    raise SystemExit(0 if report['compatibility_gate_pass'] else 2)

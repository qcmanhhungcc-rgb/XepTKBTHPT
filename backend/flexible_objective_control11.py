"""Experimental optimization controls; no persistence."""
from collections import defaultdict
from threading import Event, Thread
from math import isfinite

MAX_EXACT_OBJECTIVE = (1 << 53) - 1


def validate_seconds(seconds):
    if type(seconds) not in (int, float) or not isfinite(seconds) or not 0 < seconds <= 120:
        raise ValueError("Invalid time limit")


def validate_objective_bound(model):
    """Conservative bound on the integer objective, including its offset."""
    proto = model.proto
    objective = proto.objective
    bound = abs(int(objective.offset))
    for index, coefficient in zip(objective.vars, objective.coeffs):
        # Materialize the pybind repeated field before using Python indexing.
        domain = list(proto.variables[index if index >= 0 else -index-1].domain)
        if not domain:
            raise ValueError("Empty objective variable domain")
        bound += abs(coefficient) * max(abs(domain[0]), abs(domain[-1]))
    if bound > MAX_EXACT_OBJECTIVE:
        raise ValueError("Aggregate objective exceeds exact integer range")
    return bound



def solve_controlled(model, seconds, cancel=None):
    from ortools.sat.python import cp_model
    validate_seconds(seconds)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.num_search_workers = 4
    done = Event()
    requested = Event()
    if cancel is not None and cancel.is_set():
        return solver, cp_model.UNKNOWN, True
    def watch():
        while not done.wait(.02):
            if cancel.is_set():
                requested.set()
                solver.stop_search()
    thread = Thread(target=watch, daemon=True) if cancel is not None else None
    if thread: thread.start()
    try:
        status = solver.solve(model)
    finally:
        done.set()
        if thread: thread.join()
    return solver, status, requested.is_set() and status in (cp_model.UNKNOWN, cp_model.FEASIBLE)


def summarize(values):
    groups = defaultdict(int)
    for row in values:
        if row['raw'] * row['coefficient'] != row['weighted']:
            raise ValueError('Inconsistent weighted penalty')
        groups[row['source']] += row['weighted']
    return dict(groups)


def position_score(selected, data, term):
    from flexible_reserve_pairs11 import member_index
    index = member_index(data)
    key = (term['source'][:-6], term['target_id'], term['slot_id'])
    return sum(key in (set(c.resources) | {('subject', p['subject_id'], s)
               for p in index[c.unit] for s in c.slots}) for c in selected)

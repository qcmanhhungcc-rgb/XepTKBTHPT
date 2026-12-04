"""Bounded, read-only CP-SAT assumption analysis on a cloned model."""
import time


def mark(model, groups, start, label):
    indices = [i for i in range(start, len(model.Proto().constraints))
               if (
        model.Proto().constraints[i].has_linear()
        if hasattr(model.Proto().constraints[i], "has_linear")
        else model.Proto().constraints[i].HasField("linear")
    )]
    if indices:
        groups.append((label, indices))


def analyze(model, groups, stop=None, seconds=10):
    from ortools.sat.python import cp_model
    import threading
    started = time.monotonic()
    clone = model.Clone()
    clone.ClearObjective()
    clone.ClearHints()
    clone.ClearAssumptions()
    labels = {}
    for label, indices in groups:
        literal = clone.NewBoolVar('diagnostic_group')
        labels[literal.Index()] = label
        for i in indices:
            clone.Proto().constraints[i].enforcement_literal.append(literal.Index())
        clone.AddAssumption(literal)
    if stop is not None and stop.is_set():
        return {'status': 'cancelled', 'groups': []}
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.max_time_in_seconds = max(0.01, seconds - (time.monotonic()-started))
    done = threading.Event()
    def watch():
        while not done.wait(.05):
            if stop.is_set():
                solver.StopSearch()
                return
    watcher = threading.Thread(target=watch, daemon=True) if stop is not None else None
    if watcher: watcher.start()
    try:
        status = solver.Solve(clone)
    finally:
        done.set()
        if watcher: watcher.join()
    if stop is not None and stop.is_set():
        return {'status': 'cancelled', 'groups': []}
    core = solver.SufficientAssumptionsForInfeasibility() if status == cp_model.INFEASIBLE else []
    # Keep a proven core if the shared time budget expires. Omitted assumptions
    # are free, so an infeasible trial proves the smaller set is sufficient.
    core = list(core)
    minimal = bool(core)
    for index in list(core):
        remaining = seconds - (time.monotonic()-started)
        if remaining <= 0 or (stop is not None and stop.is_set()):
            minimal = False
            break
        trial = [i for i in core if i != index]
        clone.ClearAssumptions()
        for i in trial:
            clone.AddAssumption(clone.GetBoolVarFromProtoIndex(i))
        solver.parameters.max_time_in_seconds = remaining
        done.clear()
        watcher = threading.Thread(target=watch, daemon=True) if stop is not None else None
        if watcher: watcher.start()
        try:
            outcome = solver.Solve(clone)
        finally:
            done.set()
            if watcher: watcher.join()
        if outcome == cp_model.INFEASIBLE:
            core = trial
        elif outcome not in (cp_model.FEASIBLE, cp_model.OPTIMAL):
            minimal = False
            break
    if stop is not None and stop.is_set():
        return {'status': 'cancelled', 'groups': []}
    return {'status': solver.StatusName(status), 'groups': [labels[i] for i in core if i in labels],
            'seconds': time.monotonic()-started, 'minimal': minimal and bool(core)}

"""Equivalent candidate filtering and bounded search telemetry."""
from collections import defaultdict


def candidate_index(slots):
    index = defaultdict(list)
    for sid, slot in slots.items():
        index[slot['session']].append(sid)
    return index


def candidate_positions(ids, assignments, slots, index, allowed):
    session = assignments[ids[0]]['session']
    candidates = slots if session == 'Cả hai' else index.get(session, ())
    return [sid for sid in candidates
            if all(allowed(assignments[i], slots[sid]) for i in ids)]


class SearchMetrics:
    def __init__(self):
        self.solutions = 0
        self.first_solution_seconds = None
        self.objective = None
        self.bound = None

    def record(self, seconds, objective, bound):
        self.solutions += 1
        if self.first_solution_seconds is None:
            self.first_solution_seconds = seconds
        self.objective = objective
        self.bound = bound

    def report(self):
        return dict(solutions=self.solutions,
                    first_solution_seconds=self.first_solution_seconds)

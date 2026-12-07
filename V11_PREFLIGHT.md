# Teacher preflight
Read-only CLI: `python -m flexible_preflight11 DB 1 --seconds 30 --budget 10` from backend.
Capacity is an upper bound, not a feasibility guarantee. Shared teaching counts once per teacher.
Each trial independently increases one hard max_session to the smallest value that removes its capacity deficit, preserving all other currently supported hard rules and the configured legacy morning policy. No combined trials, no automatic changes. Unsupported advanced rules prevent verification. Verified means feasible for the current experimental model only; solver_ready remains false. No UI or production solver changes.

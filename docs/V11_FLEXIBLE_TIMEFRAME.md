# Alpha.2 Step 3 — Flexible Timeframe Integration

`python backend/flexible_timeframe11.py DATABASE 1` reads a V2 term in a single SQLite read transaction via the repository. It reports 14 day/session rows with five display positions each, preserving existing slot IDs. Missing positions have null IDs and are disabled; blank activity is legacy unrestricted. No slots are created or edited.

Each teaching unit reports eligible consecutive blocks, required block count and maximum disjoint block capacity in isolation. Equal-length blocks are ordered by day/session/start; greedy earliest finish is exact for this isolated interval problem. Legacy C123 units still start at C1. A shortage is necessary evidence of structural impossibility, not a complete feasibility diagnosis. No teacher/class/room bans, fixed lessons, shared resource contention or soft constraints are applied here.

V2 remains offline/read-only. Synthetic tests exercise flexible afternoon official lessons and variable block lengths by modifying temporary fixtures only; no production write API is introduced. The existing V1 application must not open V2. Preserve source and migration output. Run `python -m unittest test_flexible_timeframe11 -v` from backend and the full release gate from root.

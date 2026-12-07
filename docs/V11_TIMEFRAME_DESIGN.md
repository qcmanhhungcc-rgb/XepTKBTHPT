# V1.1 Alpha.1 Step 2 — Timeframe Engine Design
Base: eb927ad494f44da3370ca02bf444b9bdc21a1d7c.

## Contract
Reuse slots.id and UNIQUE(term_id,day,session,period). IDs are opaque, not arithmetic coordinates. Days 2–8, sessions Sáng/Chiều, periods 1–5. Missing and Không sử dụng positions cannot host teaching. Existing outside-range rows must be reported before adoption, never deleted. Null/empty activity retains legacy wildcard behavior (solver60.allowed); Linh hoạt accepts all seven teaching activities in main.ACTIVITIES. Class activities are separate occupancy and may exist in disabled teaching slots (Timeframe.tsx). No new schema or API in this step.

The experimental pure Python module reads one term snapshot, validates coordinates and uniqueness, returns ordered candidate IDs and consecutive block candidates. Blocks never cross day/session, missing or disabled slots, or incompatible activity. These are structural candidates only: teacher/class/room bans, occupancy, fixed lessons, locks, grouping and quotas must be applied by later layers. No solver integration or writes.

## Later integration
- timeframe.py: preserve IDs, backup, transactional validation; add preview of affected fixed lessons, rules, assignments and historical runs before changing configuration. Do not silently invalidate history. Use shared exclusive activity gate before writes.
- Timeframe.tsx: preserve all nine existing modes; review presets (current THPT preset enables five afternoon positions on weekdays). Separate school presets from solver capability. Keep per-slot editing.
- Teaching Unit Engine: actual periods and block length separate from session; preserve legacy afternoon factor 3 during migration. No migration here.
- solver60.py / performance509.py / preflight301.py: shared candidate semantics, remove block3 assumption only after unit migration; apply resource constraints separately. Double periods in either session only when eligible.
- manual70.py, reschedule507.py, result_guard943.py, quality and exports: preserve historical interpretation and validate against snapshot/version. VNEDU mapping unchanged until tested.

## Acceptance and open decisions
Pure tests cover 70 slots, mixed activities, blank legacy slots, missing/disabled positions, arbitrary IDs, duplicates, invalid term/coordinates, consecutive blocks and no boundary crossing. Five periods per session is a provisional scope, not a new permanent limit. Per-class availability remains a constraint layer; multiple school-wide activity permissions per slot beyond Linh hoạt are deferred. Decide migration/version policy and impact preview in later design steps. Do not enable this prototype in production.

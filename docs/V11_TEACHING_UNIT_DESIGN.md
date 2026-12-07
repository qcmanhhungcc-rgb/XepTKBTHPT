# V1.1 Alpha.1 Step 3 — Teaching Unit Engine Design
Base archive commit: e848f024c2405bed0cb7ccb53af16ec82b9dac4f.

## Contract
Actual periods are per assignment/class, independent of session. A homogeneous unit has assignment IDs, activity, session, actual periods, block length (1–5), and explicit legacy C1–C3 placement policy. Count = periods / length, exact division required. Zero demand yields no candidates. Candidate blocks come from Step 2 Timeframe, not arithmetic slot IDs. Candidates overlap and are alternatives, not a feasibility proof. Mixed single/double requirements need separate units and a later allocation policy; do not force every lesson into pairs.

## Legacy conversion
Use effective plan/assignment counts before afternoon955.expanded, never convert expanded data again. Morning factor 1; afternoon factor 3, with C1–C3 restriction retained explicitly. Reject ambiguous Cả hai legacy rows rather than guessing (current solver rejects them). Existing morning double rules remain separate; conversion does not encode those rules. No DB migration or automatic write in this step. Later migration needs an explicit schema/version marker and transactional verification to prevent repeated conversion, including plans, assignments, groups, fixed lessons and historical runs.

## Shared units
Each member consumes the full shared period count from its own assignment. A shared block consumes teacher time once, not once per class, when resource identity is verified. split_shared checks accounting, compatible policy and quotas only; caller must validate teacher, subject, room, distinct classes, term, group membership and scope as groups954.specs currently does. No change to production group logic. Class activities are occupancy, not teaching units.

## Integration deferred
Solver must choose nonoverlapping block alternatives, enforce exact period totals and all resource constraints, fixed/locked lessons and double rules. Preserve old C1–C3 behavior until explicit conversion. Historical block3 results retain original semantics. Plan/assignment UI, reports, exports and preflight must share the new accounting contract before activation. No production API, schema, solver or UI change here.

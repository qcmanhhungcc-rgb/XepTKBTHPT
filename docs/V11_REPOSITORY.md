# Alpha.2 Step 2
Offline read-only repository: `python backend/flexible_repository11.py read V2 1`.
`verify V1 V2` compares legacy schema and all legacy table rows (including slots and history), not SQLite file bytes or internal sequence tables.
`recover V1 V2 NEW_V1` snapshots the original V1, verifies it against V2 and publishes a new file without overwriting. This is recovery of the original snapshot, not reverse conversion of flexible edits. Stop applications before use. Do not launch the legacy application on V2. No live migration, write API or solver integration. Validation checks conservation and basic membership; it does not prove full solver feasibility or all semantic constraints.

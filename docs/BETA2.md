# Beta.2 – Operational audit workspace

The existing readiness page now includes a separate read-only operational audit. The selected project determines the term and activities; catalog counts remain database-wide. The API uses the same read-only transaction as the Beta.1 CLI and returns 404 for a missing project or 503 for a database read failure. No database migration or solver changes. Results are cleared when the selected project changes; rerun after edits. Search and severity filters operate on the displayed report, not the database. Plan names are resolved from the loaded catalog, with ID fallback. This report does not prove solver feasibility.

Regression: five new HTTP integration tests; 214 backend tests passed in Linux. Frontend build and packaged Windows/macOS verification remain required. Other proposed Beta.2 UX improvements remain separate work.

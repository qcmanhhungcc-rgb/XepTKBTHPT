# Flexible development CI

Baseline: Alpha.2 Final (520d490). Development pushes on develop-flexible run
Ubuntu regression and production frontend build, without packaging. The existing
windows-alpha1.yml retains develop-v1 push and manual dispatch triggers and all
four platform jobs, smoke tests and checksums unchanged.

Development: `gh run list --workflow flexible-development.yml --branch develop-flexible`.
Milestone: `gh workflow run windows-alpha1.yml --ref develop-flexible`.
Verify the run head SHA matches the intended milestone commit and all four jobs
succeed before tagging. Manual dispatch requires the workflow on the repository's
default branch; if unavailable, inspect the default branch before changing it.
Do not merge into the official branch just to enable dispatch.

Development success is not release certification. Existing queued runs are not
changed by this patch. Keep Alpha.2 pending tag until its own full CI succeeds.
No application version, schema, solver, test thresholds or packaging changes.

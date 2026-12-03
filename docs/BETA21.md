# Beta.2.1 – Search and matrix draft safety

Shared accent-insensitive token search across names, codes and abbreviations in selected workspaces. Advanced matrix asks before discarding drafts when changing context or cancelling. Text filters retain drafts. Existing sticky matrix headers are retained. No database or solver changes.

Run `node --test frontend/search.test.mjs`, backend unittest discovery and `npm run build` in frontend. Verify search, selection, filtered drafts and cancellation in the UI. Navigation-away protection and broader keyboard/scroll improvements remain future work.

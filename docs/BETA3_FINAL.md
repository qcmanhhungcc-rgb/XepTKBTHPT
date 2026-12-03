# Beta.3 Final

- Keep the verified macos-15-intel, ubuntu-24.04 and windows-2022 runners.
- Update checkout, setup-python, setup-node and upload-artifact to Node 24-based action majors; application Node remains 22. CI must verify the new actions.
- Add isolated workbook round-trip tests for class/teacher previews, bundle positions, vnEdu subject names and class mapping.
- No database schema, solver, export production logic or installer identity changes.
- Before RC: verify CI on all three runners, actual Windows installation, macOS launcher, and representative real-school exports. ARM64, large-school performance and outstanding UI refinements remain unverified.

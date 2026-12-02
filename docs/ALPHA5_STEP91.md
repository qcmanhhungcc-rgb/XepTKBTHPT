# Alpha.5 Step 9.1 — hTKB

- Stop with keep_result=true only after a feasible solution callback. Default stop remains cancellation; shutdown overrides keep before publication. Existing validation, snapshot version and publish lock remain in place.
- Early publication records performance.ended_early. Three new snapshot tests cover keep, no solution and stale data.
- User-supplied PNG converted to ICNS, ICO and web PNG. Visible branding updated; Windows executable/install directory and internal service identifiers retained for upgrade compatibility.
- Recreate macOS apps using TaoUngDungMac.command and existing database configuration. Old app bundles are not removed automatically.
- Linux regression: 190 tests passed; real CP-SAT, frontend build and desktop packaging require acceptance on target systems.

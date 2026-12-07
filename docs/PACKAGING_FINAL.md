# Packaging Final

The CI matrix builds Intel on macos-15-intel and Apple Silicon on macos-15.
Each build checks the Python architecture, Mach-O payloads and ad-hoc signature,
then mounts and smoke-tests its own DMG with isolated HOME and SQLite data.
Windows and Linux jobs are retained. Existing bundle ID and database paths remain unchanged.

Local Apple Silicon build (native Python and Node required):

    python desktop/macos/build_macos.py --arch arm64
    python desktop/macos/smoke_package.py --arch arm64
    python scripts/release_checksums.py release_macos/hTKB-1.0.0-macOS-AppleSilicon.dmg

The builder installs PyInstaller >=6.12,<7 in a temporary venv, not the development venv.
Ad-hoc signing is not Developer ID signing or notarization. The smoke test checks
replacement of the same version, not migration from older releases; test actual
upgrades separately with a backup. Do not use production data for destructive tests.

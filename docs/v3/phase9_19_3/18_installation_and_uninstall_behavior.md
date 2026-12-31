# Installation & Uninstall Behavior

- Install scope: Per-user (`HKCU`), zero UAC prompt required.
- Upgrade: Installs into same `$LOCALAPPDATA\Programs\TRINETRA` while leaving `$LOCALAPPDATA\TRINETRA\` user data untouched.
- Uninstall: Removes shortcuts, install dir binaries, and HKCU uninstall key; explicitly preserves user databases, models, reports, and exports.
- Clean-machine verification: **`GUEST_UNAVAILABLE`** (no clean Windows guest VM provisioned).

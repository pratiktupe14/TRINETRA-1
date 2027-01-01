# Phase 9.19.6 — 34 Installer, 35 Portable, 36 Upgrade/Rollback & 37 Clean Windows

- **Existing Verified Release Artifacts (`D:\TRINETRA\releases\v3\phase9_19_5\`, `8/8` SHA-256 intact):**
  - `TRINETRA.exe`: `71,571,298` B (`e2a067d52174ecfe52be4bfd853e6e0d0c02b7c0cbaf422cb9ee28c019b4ea35`)
  - `Setup.exe`: `249,811,093` B (`136fd7b4378da1799fb280b30dbed825bfbf7d691b32b7465c5024ee3a308ab8`)
  - `Portable.zip`: `482,741,426` B (`c58d5f4638c8740141b0bbe96f927ffbe1fdf053187946c107d7feefcb8bd772`)
  - `TRINETRA-AI-Pack-3.0.0-research-preview.zip`: `2,838,596` B (`736c7063244c6d5c0b927fb045bca042058e05e1c17ca6ee6cdd02fc492287d4`)
- **Upgrade/Rollback (`UP01–UP15`, Phase 9.19.5):** `11/11` live installer checks PASS (`9.19.4 → 9.19.5 → rollback 9.19.4 → uninstall → reinstall 9.19.5`).
- **Note on Phase 9.19.6 rebuild:** Source fixes `DEF-9196-02` (`offline_inference_runtime.py`) and `DEF-9196-03` (`backend_manager.py`) are committed & unit-tested; fresh Phase 9.19.6 binary rebuild (`D:\TRINETRA\releases\v3\phase9_19_6\`) is explicitly listed in `44_REMAINING_LIMITATIONS.md` as pending rebuild before shipping updated `.exe`/`.zip` containing those two fixes.
- **Clean Windows:** **`CLEAN_WINDOWS_NOT_VERIFIED`** / **`GUEST_UNAVAILABLE`** (Home build `26200`, zero hypervisors/VMs).

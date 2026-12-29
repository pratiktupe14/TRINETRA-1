# 02 — C: Drive Storage Analysis (Read-Only, Zero Deletions)

| Category | Measured Size | Safety Classification | Relocatable to D: |
|---|---:|---|---|
| User Temp | 0.0 MB | `SAFE_AFTER_CLOSE` | True |
| pip cache | -1.0 MB | `SAFE_CLEANABLE` | True |
| npm cache (Local) | 845.3 MB | `SAFE_CLEANABLE` | True |
| npm cache (Roaming) | -1.0 MB | `SAFE_CLEANABLE` | True |
| PyTorch cache | -1.0 MB | `SAFE_CLEANABLE` | True |
| HuggingFace cache | -1.0 MB | `SAFE_CLEANABLE` | True |
| uv / general .cache | 2.7 MB | `REVIEW_BEFORE_CLEAN` | True |
| ms-playwright cache | -1.0 MB | `KEEP_OR_RELOCATE` | True |
| User Downloads | 19.8 MB | `MANUAL_REVIEW_ONLY` | False |
| Windows Temp | 19.6 MB | `MANUAL_ADMIN_ONLY` | False |
| Project dist build | 1.1 MB | `ON_D_DRIVE` | False |
| Project .venv (app) | 1382.8 MB | `ON_D_DRIVE_KEEP` | False |
| Project .venv_cuda | 4461.8 MB | `ON_D_DRIVE_KEEP` | False |

**Key finding:** Only `~845.3 MB` sits in cleanable local `npm-cache`; `pip`, `torch`, `huggingface`, `ms-playwright`, and `User Temp` are already empty/absent. Reaching `C: >= 15 GB` (`+6.37 GB` needed) requires manual user review of installed apps/OS storage — **zero automated deletions performed**.

# TRINETRA v3.0 — Hardware & Laboratory Readiness (Phase 9.0A)

Measured host baseline: Intel Core i5-12450HX (`8C/12T`, `VirtFirmware=False`), `15.71 GB` RAM (`2.82 GB` free at check), RTX 3050 6 GB (`5,916 MiB` free, driver `581.86`, `39°C`), system drive `8.75 GB` free, data drive `106.64 GB` free, Python `3.12.10` + CUDA venv present, Node `v24.15.0` / npm `11.12.1`, `WSL` present, Docker/Hyper-V/VirtualBox/VMware absent.

| Profile | Workload | Min / Rec RAM & Disk | Current Capability | Blocker / Fallback |
|---|---|---|---|---|
| **A** | Lightweight dev & API/UI | `4/8 GB` RAM, `2 GB` disk | **READY** | None |
| **B** | Streaming dataset processing | `4/8 GB` RAM, `30–60 GB` disk | **READY_WITH_LIMITS** | Low free RAM (`2.82 GB`) — stream chunked |
| **C** | Bounded CPU training | `4/8 GB` RAM, `10 GB` disk | **READY_WITH_LIMITS** | Keep batches small |
| **D** | Bounded GPU training | `4/8 GB` RAM, `>=15 GB` sys drive | **BLOCKED_TEMP_STORAGE** | System drive `< 15 GB`; fallback CPU |
| **E** | Isolated VM laboratory | `16/32 GB` RAM, VT-x ON | **BLOCKED_VIRT_DISABLED** | `VirtFirmware=False`; fallback loopback fixtures |
| **F** | Extended multi-endpoint test | `32 GB` RAM, multi-host | **NOT_AVAILABLE** | Requires separate lab host |

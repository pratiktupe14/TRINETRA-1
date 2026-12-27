# TRINETRA — Phase 6.6 Limitations Report

**Final Classification:** **`IMPLEMENTED — LIVE VALIDATION PENDING`**

---

## 1. Environmental & OS Blockers Encountered

1. **Missing Npcap Driver & Non-Admin Process:**
   - Windows host lacks Npcap/WinPcap (`System32\Npcap\wpcap.dll = False`, `npcap`/`npf` services absent) and runs under a standard user token (`IsUserAnAdmin = False`).
   - Consequently, Scapy L2 sniffing raises `RuntimeError` (`wpcap.dll missing`) and native Windows L3 raw socket raises `OSError` (`Windows native L3 Raw sockets are only usable as administrator`).
   - Per strict project rules, TRINETRA did **not** install kernel drivers or elevate privileges. Therefore, **Stage B (5-minute live observation)** and **Stage C (30-minute extended live observation)** were not executed on live NIC hardware.
2. **Host RAM Margin During Heavy Concurrent Runs:**
   - Available physical RAM measured `0.62 GB` during script execution when `.venv` PyTorch + OS background processes were active (`< 1.00 GB` startup minimum threshold), proving the necessity of separating Startup (`1.00 GB`) vs Runtime (`0.40 GB`) resource gates.

---

## 2. Scientific & Predictive Boundaries Retained

1. **Live `live_280d` Wall-Clock Hazard Unavailability:** No TRINETRA model was trained with continuous `T=20` packet-window wall-clock onset labels. Supplying real POSIX timestamps on live traffic **does not** make `E1`/`D1` wall-clock hazard predictors (`hazard_30s..300s` remain explicitly `None` / UI `N/A`).
2. **Absent Live Attack Ground Truth:** Offline replay vs live fixture encoding achieves exact `280-D` mathematical parity (`max_abs_diff = 0.0`), but attack classification accuracy, recall, and false-alarm rates under benign real-world WAN/LAN background traffic remain **UNAVAILABLE** until authorized Stage B/C observation with Npcap installed.
3. **Unpromoted Candidates:** All Phase 6.2–6.4 candidates (`C, D1–D4, E1–E3, F1–F3`) remain `UNPROMOTED_RESEARCH`, and `SAFE_MODE=True` remains permanently enforced.

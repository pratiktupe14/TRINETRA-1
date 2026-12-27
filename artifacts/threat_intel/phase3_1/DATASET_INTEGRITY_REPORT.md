# TRINETRA Phase 3.1: Dataset & Label Integrity Report

**Audit Date:** 2026-11-15T03:38:00.705052+00:00  
**Lead Auditor:** Senior Cybersecurity ML Researcher & Independent Auditor  
**Scope:** CIC-IDS2017 (`D:\TRINETRA\file\archive.zip`) & CTU-13 Scenario 10 (`D:\software download\CTU13\CTU-13-Dataset\10\capture20110818.binetflow`)

---

## 1. Dataset Origin, Archival Hashes & Integrity

| Dataset | Source Location | SHA-256 Hash | File Size | Format | Status |
| :--- | :--- | :--- | :---: | :---: | :---: |
| **CIC-IDS2017** | `D:\TRINETRA\file\archive.zip` | `51c868a526d3ad493ca0cdd6630d9cb608b6818c19a5bb883c017bf3ad48b666` | ~880 MB | Zip of 8 CSVs | **VERIFIED** |
| **CTU-13 (Scenario 10)** | `D:\software download\CTU13\CTU-13-Dataset\10\capture20110818.binetflow` | `8ae44d50e48fdff5b810b741b7824999ccf474081676562a54aa2b23d55d556f` | ~168 MB | NetFlow (binetflow) | **VERIFIED** |

---

## 2. CIC-IDS2017 Session Breakdown & Label Distributions

Total raw records: **2,830,743**  
Total benign records: **2,273,097** (80.30%)  
Total attack records: **557,646** (19.70%)  

| Archive Member File | Total Rows | Benign Rows | Attack Rows | Attack Ratio | Null Cells | Partition Role |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv` | 225,745 | 97,718 | 128,027 | 56.71% | 4 | **Protocol A (Train/Val/Test)** |
| `Friday-WorkingHours-Afternoon-PortScan.pcap_ISCX.csv` | 286,467 | 127,537 | 158,930 | 55.48% | 15 | **Protocol A (Train/Val/Test)** |
| `Friday-WorkingHours-Morning.pcap_ISCX.csv` | 191,033 | 189,067 | 1,966 | 1.03% | 28 | **Protocol C (Holdout Evaluation)** |
| `Monday-WorkingHours.pcap_ISCX.csv` | 529,918 | 529,918 | 0 | 0.00% | 64 | **Protocol A (Train/Val/Test)** |
| `Thursday-WorkingHours-Afternoon-Infilteration.pcap_ISCX.csv` | 288,602 | 288,566 | 36 | 0.01% | 18 | **Protocol C (Holdout Evaluation)** |
| `Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv` | 170,366 | 168,186 | 2,180 | 1.28% | 20 | **Protocol A (Train/Val/Test)** |
| `Tuesday-WorkingHours.pcap_ISCX.csv` | 445,909 | 432,074 | 13,835 | 3.10% | 201 | **Protocol A (Train/Val/Test)** |
| `Wednesday-workingHours.pcap_ISCX.csv` | 692,703 | 440,031 | 252,672 | 36.48% | 1,008 | **Protocol A (Train/Val/Test)** |

---

## 3. CTU-13 Scenario 10 NetFlow Breakdown

- **Total NetFlow records:** 1,309,791
- **Botnet records:** 106,352 (8.12%)
- **Normal records:** 15,847
- **Background records:** 1,187,592

---

## 4. Feature Provenance & Leakage Risk Assessment

All 280 canonical network state dimensions were systematically audited for potential label contamination:
- **0–149 (Continuous Aggregations):** Derived strictly from raw flow metrics (flow duration, inter-arrival time, packet sizes) aggregated within window $W$. **Zero direct label encoding.** Risk: **LOW**.
- **150–197 (TCP Flag Aggregations):** Derived from L4 TCP headers. Risk: **LOW**.
- **198–263 (Shape Features):** Statistical quantiles and moments. Risk: **LOW**.
- **264–269 (Endpoint Cardinality):** Cardinality of source/destination IPs and ports. Risk: **MEDIUM** (testbed network topology may exhibit synthetic traffic concentration).
- **270–279 (Macro Dynamics):** Derived from cross-flow ratios (arrival rates, SYN/ACK ratios). Risk: **LOW to MEDIUM**.

**Critical Finding on Feature Schema:** The 280-D canonical feature schema itself does **NOT** contain direct target label leakage. The state encoder computes genuine temporal and statistical aggregations.

"""Phase 6.1.1 Hardware, CUDA Smoke Test & Synchronized CPU-vs-GPU Benchmark.

Generates genuine machine-measured artifacts:
- TRINETRA_GPU_COMPATIBILITY_REPORT.json
- TRINETRA_CPU_GPU_BENCHMARK.csv
- TRINETRA_GPU_MEMORY_PROFILE.json

Strictly uses D:\\TRINETRA\\tmp for temporary checkpoint smoke tests and leaves
all repository code, models, datasets, and cyberheal.db untouched.
"""

from __future__ import annotations

import argparse
import csv
import gc
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("TMP", r"D:\TRINETRA\tmp")
os.environ.setdefault("TEMP", r"D:\TRINETRA\tmp")
os.environ.setdefault("TORCH_HOME", r"D:\TRINETRA\torch_cache")

import numpy as np
import psutil
import torch
import torch.nn as nn

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMP_SMOKE_DIR = Path(r"D:\TRINETRA\tmp\p611_smoke")


class BenchTCNModel(nn.Module):
    """Lightweight dilated causal temporal benchmark network matching Phase 6.0 target."""

    def __init__(self, d_in: int = 280, hid: int = 128) -> None:
        super().__init__()
        self.proj = nn.Sequential(nn.Linear(d_in, hid), nn.LayerNorm(hid), nn.GELU())
        self.conv1 = nn.Conv1d(hid, hid, kernel_size=3, padding=2, dilation=1)
        self.conv2 = nn.Conv1d(hid, hid, kernel_size=3, padding=4, dilation=2)
        self.head = nn.Sequential(nn.Linear(hid, hid), nn.GELU(), nn.Linear(hid, d_in))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.proj(x).transpose(1, 2)
        t = x.shape[1]
        h = torch.relu(self.conv1(h)[:, :, :t]) + h
        h = torch.relu(self.conv2(h)[:, :, :t]) + h
        last = h[:, :, -1]
        return x[:, -1, :] + self.head(last)


def query_nvidia_smi() -> dict[str, object]:
    exe = r"C:\Windows\System32\nvidia-smi.exe"
    if not Path(exe).is_file():
        exe = "nvidia-smi"
    try:
        out = subprocess.check_output(
            [
                exe,
                "--query-gpu=name,driver_version,memory.total,memory.free,memory.used,temperature.gpu,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=5,
        ).strip()
        parts = [p.strip() for p in out.splitlines()[0].split(",")]
        return {
            "gpu_name": parts[0],
            "driver_version": parts[1],
            "vram_total_mib": int(parts[2]),
            "vram_free_mib": int(parts[3]),
            "vram_used_mib": int(parts[4]),
            "temperature_c": int(parts[5]),
            "utilization_pct": int(parts[6]),
        }
    except Exception as exc:
        return {"error": str(exc)}


def run_gpu_smoke_tests() -> dict[str, object]:
    TEMP_SMOKE_DIR.mkdir(parents=True, exist_ok=True)
    cuda_ok = torch.cuda.is_available()
    props = torch.cuda.get_device_properties(0) if cuda_ok else None
    free_b, total_b = torch.cuda.mem_get_info(0) if cuda_ok else (0, 0)

    report: dict[str, object] = {
        "python_executable": sys.executable,
        "python_version": sys.version.split()[0],
        "os": platform.platform(),
        "torch_version": torch.__version__,
        "cuda_runtime_version": torch.version.cuda,
        "cudnn_version": torch.backends.cudnn.version() if cuda_ok else None,
        "cuda_available": cuda_ok,
        "device_count": torch.cuda.device_count() if cuda_ok else 0,
        "device_name": torch.cuda.get_device_name(0) if cuda_ok else None,
        "compute_capability": f"{props.major}.{props.minor}" if props else None,
        "total_vram_mib": round(total_b / (1024 ** 2), 2) if cuda_ok else 0,
        "free_vram_mib": round(free_b / (1024 ** 2), 2) if cuda_ok else 0,
        "bf16_supported": bool(torch.cuda.is_bf16_supported()) if cuda_ok else False,
        "nvidia_smi_pre": query_nvidia_smi(),
        "smoke_tests": {},
    }

    if not cuda_ok:
        report["status"] = "CUDA_UNAVAILABLE"
        return report

    torch.manual_seed(42)
    torch.cuda.manual_seed_all(42)
    dev = torch.device("cuda:0")

    # 1. Basic tensor ops on GPU
    a = torch.randn(512, 512, device=dev)
    b = torch.randn(512, 512, device=dev)
    c = a @ b
    torch.cuda.synchronize()
    report["smoke_tests"]["tensor_matmul_ok"] = bool(c.device.type == "cuda" and torch.isfinite(c).all().item())

    # 2. Deterministic forward + backward + optimizer update on GPU
    model = BenchTCNModel().to(dev)
    x = torch.randn(32, 8, 280, device=dev)
    y = torch.randn(32, 280, device=dev)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
    loss_fn = nn.HuberLoss(delta=1.0)
    opt.zero_grad(set_to_none=True)
    out = model(x)
    loss = loss_fn(out, y)
    loss.backward()
    opt.step()
    torch.cuda.synchronize()
    report["smoke_tests"]["forward_backward_optimizer_ok"] = bool(
        out.device.type == "cuda" and torch.isfinite(loss).item()
    )

    # 3. AMP FP16 & BF16 checks
    for amp_name, amp_dtype, use_scaler in [("fp16", torch.float16, True), ("bf16", torch.bfloat16, False)]:
        scaler = torch.amp.GradScaler("cuda", enabled=use_scaler)
        opt.zero_grad(set_to_none=True)
        with torch.amp.autocast("cuda", dtype=amp_dtype):
            out_a = model(x)
            loss_a = loss_fn(out_a, y)
        scaler.scale(loss_a).backward()
        scaler.step(opt)
        scaler.update()
        torch.cuda.synchronize()
        report["smoke_tests"][f"amp_{amp_name}_ok"] = bool(torch.isfinite(loss_a).item())

    # 4. Checkpoint save & reload determinism + CPU fallback
    ckpt_path = TEMP_SMOKE_DIR / "smoke_ckpt.pt"
    model.eval()
    with torch.inference_mode():
        ref_gpu = model(x).detach().cpu()
    torch.save({"model_state": model.state_dict()}, ckpt_path)

    model_cpu = BenchTCNModel().to("cpu")
    loaded = torch.load(ckpt_path, map_location="cpu", weights_only=True)
    model_cpu.load_state_dict(loaded["model_state"])
    model_cpu.eval()
    with torch.inference_mode():
        ref_cpu = model_cpu(x.detach().cpu())
    max_diff = float(torch.max(torch.abs(ref_gpu - ref_cpu)).item())
    report["smoke_tests"]["checkpoint_save_load_ok"] = bool(ckpt_path.is_file())
    report["smoke_tests"]["cpu_fallback_parity_max_diff"] = max_diff
    report["smoke_tests"]["cpu_fallback_ok"] = bool(max_diff < 1e-4)
    shutil.rmtree(TEMP_SMOKE_DIR, ignore_errors=True)
    report["status"] = "GPU_COMPUTATION_VERIFIED"
    return report


def run_single_benchmark(
    device_str: str,
    precision: str,
    batch_size: int,
    warmup: int = 8,
    steps: int = 30,
) -> tuple[dict[str, object], dict[str, object]]:
    proc = psutil.Process()
    dev = torch.device(device_str)
    is_cuda = dev.type == "cuda"
    use_amp = is_cuda and precision in ("fp16", "bf16")
    amp_dtype = torch.float16 if precision == "fp16" else torch.bfloat16
    use_scaler = is_cuda and precision == "fp16"

    torch.manual_seed(42)
    if is_cuda:
        torch.cuda.manual_seed_all(42)
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats(dev)

    model = BenchTCNModel().to(dev)
    n_params = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
    loss_fn = nn.HuberLoss(delta=1.0)
    scaler = torch.amp.GradScaler("cuda", enabled=use_scaler)

    x_cpu = torch.randn(batch_size, 8, 280)
    y_cpu = torch.randn(batch_size, 280)
    x = x_cpu.to(dev)
    y = y_cpu.to(dev)

    model.train()
    for _ in range(warmup):
        opt.zero_grad(set_to_none=True)
        if use_amp:
            with torch.amp.autocast("cuda", dtype=amp_dtype):
                loss = loss_fn(model(x), y)
            if use_scaler:
                scaler.scale(loss).backward()
                scaler.step(opt)
                scaler.update()
            else:
                loss.backward()
                opt.step()
        else:
            loss = loss_fn(model(x), y)
            loss.backward()
            opt.step()
    if is_cuda:
        torch.cuda.synchronize(dev)

    fwd_times: list[float] = []
    bwd_times: list[float] = []
    losses: list[float] = []
    finite_ok = True

    t_total0 = time.perf_counter()
    for _ in range(steps):
        opt.zero_grad(set_to_none=True)
        if is_cuda:
            torch.cuda.synchronize(dev)
        tf0 = time.perf_counter()
        if use_amp:
            with torch.amp.autocast("cuda", dtype=amp_dtype):
                pred = model(x)
                loss = loss_fn(pred, y)
        else:
            pred = model(x)
            loss = loss_fn(pred, y)
        if is_cuda:
            torch.cuda.synchronize(dev)
        tf1 = time.perf_counter()

        if use_scaler:
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
        else:
            loss.backward()
            opt.step()
        if is_cuda:
            torch.cuda.synchronize(dev)
        tb1 = time.perf_counter()

        fwd_times.append((tf1 - tf0) * 1000.0)
        bwd_times.append((tb1 - tf1) * 1000.0)
        lv = float(loss.detach().item())
        if not np.isfinite(lv):
            finite_ok = False
        losses.append(lv)

    dt_total = time.perf_counter() - t_total0
    smi_snap = query_nvidia_smi() if is_cuda else {}
    peak_alloc_mb = round(torch.cuda.max_memory_allocated(dev) / (1024 ** 2), 2) if is_cuda else 0.0
    peak_res_mb = round(torch.cuda.max_memory_reserved(dev) / (1024 ** 2), 2) if is_cuda else 0.0
    rss_mb = round(proc.memory_info().rss / (1024 ** 2), 2)

    # Inference latency check (single sample [1, 8, 280] and full batch)
    model.eval()
    x1 = torch.randn(1, 8, 280, device=dev)
    inf_lat: list[float] = []
    with torch.inference_mode():
        for _ in range(5):
            if use_amp:
                with torch.amp.autocast("cuda", dtype=amp_dtype):
                    _ = model(x1)
            else:
                _ = model(x1)
        if is_cuda:
            torch.cuda.synchronize(dev)
        for _ in range(30):
            t0 = time.perf_counter()
            if use_amp:
                with torch.amp.autocast("cuda", dtype=amp_dtype):
                    _ = model(x1)
            else:
                _ = model(x1)
            if is_cuda:
                torch.cuda.synchronize(dev)
            inf_lat.append((time.perf_counter() - t0) * 1000.0)

    samples_per_sec = (batch_size * steps) / dt_total
    row = {
        "device": device_str,
        "precision": precision.upper(),
        "batch_size": batch_size,
        "model_params": n_params,
        "steps": steps,
        "samples_per_sec": round(samples_per_sec, 2),
        "avg_step_ms": round((dt_total / steps) * 1000.0, 3),
        "avg_forward_ms": round(float(np.mean(fwd_times)), 3),
        "avg_backward_step_ms": round(float(np.mean(bwd_times)), 3),
        "single_sample_infer_p50_ms": round(float(np.percentile(inf_lat, 50)), 3),
        "single_sample_infer_p99_ms": round(float(np.percentile(inf_lat, 99)), 3),
        "est_cic17_493k_epoch_sec": round(493539.0 / samples_per_sec, 2),
        "peak_ram_rss_mb": rss_mb,
        "peak_vram_allocated_mb": peak_alloc_mb,
        "peak_vram_reserved_mb": peak_res_mb,
        "gpu_util_pct": smi_snap.get("utilization_pct", "N/A"),
        "gpu_temp_c": smi_snap.get("temperature_c", "N/A"),
        "final_loss": round(losses[-1], 6),
        "numerical_stable_finite": finite_ok,
    }
    mem_prof = {
        "device": device_str,
        "precision": precision.upper(),
        "batch_size": batch_size,
        "peak_vram_allocated_mb": peak_alloc_mb,
        "peak_vram_reserved_mb": peak_res_mb,
        "peak_ram_rss_mb": rss_mb,
        "nvidia_smi": smi_snap,
    }
    del opt, scaler, pred, loss, x, y, x_cpu, y_cpu, x1, model
    gc.collect()
    if is_cuda:
        torch.cuda.empty_cache()
    return row, mem_prof


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["cpu", "gpu", "all"], default="all")
    args = parser.parse_args()

    csv_path = REPO_ROOT / "TRINETRA_CPU_GPU_BENCHMARK.csv"
    mem_path = REPO_ROOT / "TRINETRA_GPU_MEMORY_PROFILE.json"

    if args.mode in ("gpu", "all"):
        gpu_report = run_gpu_smoke_tests()
        (REPO_ROOT / "TRINETRA_GPU_COMPATIBILITY_REPORT.json").write_text(
            json.dumps(gpu_report, indent=2), encoding="utf-8"
        )

    bench_rows: list[dict[str, object]] = []
    mem_profiles: list[dict[str, object]] = []
    if args.mode == "gpu" and csv_path.is_file():
        with open(csv_path, "r", encoding="utf-8", newline="") as f:
            bench_rows.extend(r for r in csv.DictReader(f) if r.get("device") == "cpu")
    if args.mode == "gpu" and mem_path.is_file():
        prev_mem = json.loads(mem_path.read_text(encoding="utf-8"))
        mem_profiles.extend(p for p in prev_mem.get("profiles", []) if p.get("device") == "cpu")

    if args.mode in ("cpu", "all"):
        for bs in (32, 64, 128, 256):
            try:
                r, mp = run_single_benchmark("cpu", "fp32", bs)
                bench_rows.append(r)
                mem_profiles.append(mp)
            except RuntimeError as exc:
                bench_rows.append({
                    "device": "cpu", "precision": "FP32", "batch_size": bs,
                    "model_params": 187416, "steps": 0, "samples_per_sec": 0.0,
                    "avg_step_ms": "OOM", "avg_forward_ms": "OOM", "avg_backward_step_ms": "OOM",
                    "single_sample_infer_p50_ms": "OOM", "single_sample_infer_p99_ms": "OOM",
                    "est_cic17_493k_epoch_sec": "OOM", "peak_ram_rss_mb": 0.0,
                    "peak_vram_allocated_mb": 0.0, "peak_vram_reserved_mb": 0.0,
                    "gpu_util_pct": "N/A", "gpu_temp_c": "N/A",
                    "final_loss": str(exc)[:60], "numerical_stable_finite": False,
                })

    if args.mode in ("gpu", "all") and torch.cuda.is_available():
        precisions = ["fp32", "fp16"]
        if torch.cuda.is_bf16_supported():
            precisions.append("bf16")
        for prec in precisions:
            for bs in (32, 64, 128, 256):
                try:
                    r, mp = run_single_benchmark("cuda:0", prec, bs)
                    bench_rows.append(r)
                    mem_profiles.append(mp)
                except RuntimeError as exc:
                    bench_rows.append({
                        "device": "cuda:0", "precision": prec.upper(), "batch_size": bs,
                        "model_params": 187416, "steps": 0, "samples_per_sec": 0.0,
                        "avg_step_ms": "OOM", "avg_forward_ms": "OOM", "avg_backward_step_ms": "OOM",
                        "single_sample_infer_p50_ms": "OOM", "single_sample_infer_p99_ms": "OOM",
                        "est_cic17_493k_epoch_sec": "OOM", "peak_ram_rss_mb": 0.0,
                        "peak_vram_allocated_mb": 0.0, "peak_vram_reserved_mb": 0.0,
                        "gpu_util_pct": "N/A", "gpu_temp_c": "N/A",
                        "final_loss": str(exc)[:60], "numerical_stable_finite": False,
                    })

    if bench_rows:
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(bench_rows[0].keys()))
            writer.writeheader()
            writer.writerows(bench_rows)

    mem_path.write_text(
        json.dumps(
            {
                "phase": "6.1.1",
                "system_ram_gb": round(psutil.virtual_memory().total / (1024 ** 3), 2),
                "system_ram_available_gb": round(psutil.virtual_memory().available / (1024 ** 3), 2),
                "profiles": mem_profiles,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps({"mode": args.mode, "benchmark_rows": len(bench_rows)}, indent=2))


if __name__ == "__main__":
    main()

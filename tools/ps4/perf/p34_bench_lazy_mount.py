#!/usr/bin/env python3
"""p34_bench_lazy_mount.py - compile and run the p34 lazy-pack mount benchmark.

Compiles tools/ps4/perf/p34_lazy_mount_bench.cpp twice:
  * baseline binary: include tree + libdgpack.a from the pre-change build;
  * optimized binary: include tree + libdgpack.a from the optimized build with
    -DDG_HAS_LAZY_PACKS=1.
Then runs a matrix of mount modes against a synthetic shape-faithful bundle
(see p34_synthetic_bundle.py), records every run as JSON and writes a summary
with medians / min / max plus content-parity checks.

All timings and memory numbers are host Windows measurements (MEASURED-HOST),
not PS4 hardware numbers.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH_SRC = HERE / "p34_lazy_mount_bench.cpp"


def run(cmd: list[str], timeout: float = 600.0) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def compile_binaries(args: argparse.Namespace) -> tuple[Path, Path]:
    out_dir = Path(args.bindir)
    out_dir.mkdir(parents=True, exist_ok=True)
    base_bin = out_dir / "bench_base.exe"
    opt_bin = out_dir / "bench_opt.exe"
    cxx = args.cxx
    base_cmd = [
        cxx, "-O2", "-std=c++17", "-I", args.base_src, str(BENCH_SRC),
        args.base_lib, "-lpsapi", "-o", str(base_bin),
    ]
    opt_cmd = [
        cxx, "-O2", "-std=c++17", "-DDG_HAS_LAZY_PACKS=1", "-I", args.opt_src,
        str(BENCH_SRC), args.opt_lib, "-lpsapi", "-o", str(opt_bin),
    ]
    for label, cmd in (("baseline", base_cmd), ("optimized", opt_cmd)):
        cp = run(cmd, timeout=180.0)
        if cp.returncode != 0:
            raise SystemExit(
                f"compile {label} failed rc={cp.returncode}\n{cp.stdout}\n{cp.stderr}")
    return base_bin, opt_bin


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", required=True)
    ap.add_argument("--bindir", required=True)
    ap.add_argument("--base-src", required=True)
    ap.add_argument("--base-lib", required=True)
    ap.add_argument("--opt-src", required=True)
    ap.add_argument("--opt-lib", required=True)
    ap.add_argument("--cxx", default="C:/mingw64/bin/g++.exe")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--out", required=True)
    ap.add_argument("--markdown", default="")
    ap.add_argument("--skip-compile", action="store_true")
    args = ap.parse_args()

    if args.skip_compile:
        base_bin = Path(args.bindir) / "bench_base.exe"
        opt_bin = Path(args.bindir) / "bench_opt.exe"
    else:
        base_bin, opt_bin = compile_binaries(args)

    modes = [
        ("base_eager_verify", base_bin, 0, 1),
        ("base_eager_noverify", base_bin, 0, 0),
        ("opt_eager_noverify", opt_bin, 0, 0),
        ("opt_lazy_verify", opt_bin, 1, 1),
        ("opt_lazy_noverify", opt_bin, 1, 0),
    ]
    runs: list[dict] = []
    for name, binary, lazy, verify in modes:
        for i in range(args.runs):
            cmd = [
                str(binary), "--assets", args.assets, "--lazy", str(lazy),
                "--verify", str(verify), "--label", f"{name}_r{i + 1}",
            ]
            cp = run(cmd, timeout=600.0)
            if cp.returncode != 0:
                raise SystemExit(
                    f"{name} run {i + 1} failed rc={cp.returncode}\n"
                    f"stdout={cp.stdout}\nstderr={cp.stderr}")
            line = cp.stdout.strip().splitlines()[-1]
            rec = json.loads(line)
            rec["mode_name"] = name
            rec["run"] = i + 1
            runs.append(rec)
            print(
                f"{name} run {i + 1}: mount={rec['mount_ms']:.3f} ms "
                f"ws_mount={rec['ws_after_mount_mib']:.2f} MiB "
                f"peak={rec['peak_ws_mib']:.2f} MiB "
                f"load={rec['load_ms']:.3f} ms stream={rec['stream_ms']:.3f} ms",
                flush=True,
            )

    summary: dict[str, dict] = {}
    for name, _, _, _ in modes:
        recs = [r for r in runs if r["mode_name"] == name]
        entry = {
            "runs": len(recs),
            "mode": recs[0]["mode"],
            "lazy": recs[0]["lazy"],
            "verify": recs[0]["verify"],
            "median_mount_ms": round(statistics.median(r["mount_ms"] for r in recs), 3),
            "min_mount_ms": round(min(r["mount_ms"] for r in recs), 3),
            "max_mount_ms": round(max(r["mount_ms"] for r in recs), 3),
            "median_ws_after_mount_mib": round(
                statistics.median(r["ws_after_mount_mib"] for r in recs), 2),
            "median_peak_ws_mib": round(
                statistics.median(r["peak_ws_mib"] for r in recs), 2),
            "median_private_after_mount_mib": round(
                statistics.median(r["private_after_mount_mib"] for r in recs), 2),
            "median_private_final_mib": round(
                statistics.median(r["private_final_mib"] for r in recs), 2),
            "median_load_ms": round(
                statistics.median(r["load_ms"] for r in recs), 3),
            "median_stream_ms": round(
                statistics.median(r["stream_ms"] for r in recs), 3),
            "mount_code_values": sorted({r["mount_code"] for r in recs}),
            "load_failures": sorted({r["load_failures"] for r in recs}),
            "stream_failures": sorted({r["stream_failures"] for r in recs}),
            "load_hash": sorted({r["load_hash"] for r in recs}),
            "stream_hash": sorted({r["stream_hash"] for r in recs}),
            "stat_loads": sorted({r["stat_loads"] for r in recs}),
            "stat_bytes_read": sorted({r["stat_bytes_read"] for r in recs}),
            "stat_stream_reads": sorted({r["stat_stream_reads"] for r in recs}),
            "stat_stream_bytes": sorted({r["stat_stream_bytes"] for r in recs}),
            "stat_cache_bytes": sorted({r["stat_cache_bytes"] for r in recs}),
        }
        summary[name] = entry

    # Cross-mode parity: same workload content + stats across all modes.
    all_ok = all(
        v["mount_code_values"] == [0]
        and v["load_failures"] == [0]
        and v["stream_failures"] == [0]
        for v in summary.values())
    load_hashes = {h for v in summary.values() for h in v["load_hash"]}
    stream_hashes = {h for v in summary.values() for h in v["stream_hash"]}
    stats_keys = ("stat_loads", "stat_bytes_read", "stat_stream_reads",
                  "stat_stream_bytes", "stat_cache_bytes")
    stats_parity = all(
        len({tuple(v[k]) for v in summary.values()}) == 1 for k in stats_keys)
    parity = {
        "all_runs_mount_ok": all_ok,
        "load_hash_identical": len(load_hashes) == 1,
        "stream_hash_identical": len(stream_hashes) == 1,
        "stats_identical": stats_parity,
        "load_hashes": sorted(load_hashes),
        "stream_hashes": sorted(stream_hashes),
    }

    base = summary["base_eager_verify"]
    opt = summary["opt_lazy_verify"]
    base_nv = summary["base_eager_noverify"]
    opt_nv = summary["opt_lazy_noverify"]

    # Exact bytes a lazy mount must read: 64-byte header + index section per
    # pack, plus the resident entries load_resident=true loads at mount.
    manifest = json.loads((Path(args.assets) / "manifest.json").read_text())
    pack_entry_counts: dict[str, int] = {}
    pack_entry_path_bytes: dict[str, int] = {}
    for e in manifest["entries"]:
        if e.get("storage") == "pack":
            pid = e["pack"]
            pack_entry_counts[pid] = pack_entry_counts.get(pid, 0) + 1
            pack_entry_path_bytes[pid] = (
                pack_entry_path_bytes.get(pid, 0) + len(e["path"].encode("ascii")))
    index_bytes = 0
    for p in manifest["packs"]:
        pid = p["id"]
        index_bytes += 64 + 16 + 48 * pack_entry_counts.get(pid, 0) + \
            pack_entry_path_bytes.get(pid, 0)
    resident_raw_bytes = sum(
        int(e["raw_size"]) for e in manifest["entries"]
        if e.get("storage") == "pack" and e.get("residency") == "resident")
    real_bundle_bytes = sum(int(p["bytes"]) for p in manifest["packs"])
    boot_read_bytes = index_bytes + resident_raw_bytes
    hdd_bps = 20.0 * 1024 * 1024
    derived = {
        "verify_keep_mount_ms_speedup": round(
            base["median_mount_ms"] / opt["median_mount_ms"], 3),
        "verify_keep_ws_mount_mib_reduction": round(
            base["median_ws_after_mount_mib"] -
            opt["median_ws_after_mount_mib"], 2),
        "verify_keep_peak_mib_reduction": round(
            base["median_peak_ws_mib"] - opt["median_peak_ws_mib"], 2),
        "default_noverify_mount_ms_speedup_vs_base_verify": round(
            base["median_mount_ms"] / opt_nv["median_mount_ms"], 3),
        "default_noverify_ws_mount_mib_reduction_vs_base_verify": round(
            base["median_ws_after_mount_mib"] -
            opt_nv["median_ws_after_mount_mib"], 2),
        "default_noverify_vs_base_noverify_mount_ms_speedup": round(
            base_nv["median_mount_ms"] / opt_nv["median_mount_ms"], 3),
        "ps4_hdd_20mbs_projection_sec": {
            "synthetic_manifest_total_bytes": real_bundle_bytes,
            "eager_full_read_sec": round(real_bundle_bytes / hdd_bps, 2),
            "lazy_header_index_bytes": index_bytes,
            "lazy_header_index_sec": round(index_bytes / hdd_bps, 4),
            "resident_raw_bytes_loaded_at_mount": resident_raw_bytes,
            "lazy_boot_read_bytes": boot_read_bytes,
            "lazy_boot_read_sec": round(boot_read_bytes / hdd_bps, 4),
            "note": ("PENDING-HARDWARE projection at runtime_constraints.md "
                     "20 MB/s HDD sequential read; ignores seeks, decompression, "
                     "catalog validation and CPU time; bundle is the synthetic "
                     "manifest whose total bytes are 95.19% of the real bundle "
                     "and whose index section is byte-identical in size"),
        },
    }

    out = {
        "schema": "p34.lazy-mount-bench/1",
        "evidence_class": "MEASURED-HOST (Windows VM, synthetic sparse bundle)",
        "assets": str(args.assets),
        "runs": runs,
        "summary": summary,
        "parity": parity,
        "derived": derived,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    if args.markdown:
        lines = [
            "| mode | runs | median mount ms | min..max ms | WS after mount MiB | peak WS MiB | private after mount MiB |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for name, _, _, _ in modes:
            s = summary[name]
            lines.append(
                f"| {name} | {s['runs']} | {s['median_mount_ms']:.3f} | "
                f"{s['min_mount_ms']:.3f}..{s['max_mount_ms']:.3f} | "
                f"{s['median_ws_after_mount_mib']:.2f} | "
                f"{s['median_peak_ws_mib']:.2f} | "
                f"{s['median_private_after_mount_mib']:.2f} |")
        lines.append("")
        lines.append(f"Parity: `{json.dumps(parity, sort_keys=True)}`")
        lines.append("")
        lines.append(f"Derived: `{json.dumps(derived, sort_keys=True)}`")
        Path(args.markdown).parent.mkdir(parents=True, exist_ok=True)
        Path(args.markdown).write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"parity: {json.dumps(parity, sort_keys=True)}")
    print(f"derived: {json.dumps(derived, sort_keys=True)}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())

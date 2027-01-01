#!/usr/bin/env python3
"""p95 helper (agent-23): crash-fix closure matrix + ELF host-token scan + local artifact facts.

Re-runs the host boot-slice crash-chain matrix with the freshly built
``dg_boot_slice_cli.exe`` from the p95 candidate tree (393df311) against the
extracted final /app0 payload (``crash_ctrl/full``) and the interim-shape
control clones missing 3 boot pins, singly and together. Also scans the
interim ELF (be81fbd2, MSYS-mangled shader path) and the canonical final ELF
(a1b86d9f, clean NUL-terminated path) for host-path tokens, and records the
local artifact facts (PKG/extract/ELF/eboot hashes).

Read-only over the payload clones except for the boot-slice output dirs.

Usage:
  python crash_closure_agent23.py --work-dir C:/dgps4-a23/work \
      --cli C:/dgps4-a23/work/build-a23-p95/bin/dg_boot_slice_cli.exe \
      --out <json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys

BOOT_FILES = [
    "analysis/gameplay/blueprint_probe.json",
    "analysis/gameplay/extracted/event_scripts/title.json",
    "analysis/video/video_inventory.json",
]
BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    "analysis/gameplay/extracted/event_scripts/title.json": "f393fbe3eca5bf17",
    "analysis/video/video_inventory.json": "a706f8b9012a70c7",
    "analysis/video/prepared_movies_manifest.json": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
}

CASES = [
    ("full_uroot", "full"),
    ("minus_3_boot_files", "minus3"),
    ("plus_blueprint_probe", "plus_blueprint"),
    ("plus_title_json", "plus_blueprint_title"),
    ("restored_all_3_boot_files", "plus_all3"),
]


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_elf(path: str) -> dict:
    if not os.path.isfile(path):
        return {"path": path, "present": False}
    data = open(path, "rb").read()
    out = {
        "path": path,
        "present": True,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "count_C_slash": data.count(b"C:/"),
        "count_program_files_git": data.count(b"Program Files/Git"),
        "count_app0_shaders": data.count(b"/app0/assets/shaders"),
        "count_nul_app0_shaders": data.count(b"\x00/app0/assets/shaders"),
        "count_C_drive_any": data.count(b"C:\\"),
    }
    needle = b"/app0/assets/shaders"
    idx = data.find(needle)
    out["first_app0_shaders_offset"] = idx
    if idx > 0:
        out["byte_before_app0_shaders"] = data[idx - 1]
        out["window_before_app0_shaders"] = data[max(0, idx - 48):idx + len(needle)].decode(
            "latin-1", "replace")
    out["msys_mangled_host_path_present"] = (
        out["count_program_files_git"] > 0
        and out["count_nul_app0_shaders"] == 0
    )
    return out


def run_case(cli: str, name: str, root: str, out_root: str) -> dict:
    od = os.path.join(out_root, name)
    if os.path.exists(od):
        shutil.rmtree(od)
    p = subprocess.run([cli, "--repo-root", root, "--output-dir", od, "--fresh"],
                       capture_output=True, text=True)
    sp = os.path.join(od, "summary.json")
    s = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    tr = os.path.join(od, "trace.txt")
    th = sha256_file(tr) if os.path.exists(tr) else None
    return {
        "case": name,
        "root": root,
        "exit": p.returncode,
        "ok": s.get("ok"),
        "reached_title": s.get("reached_title"),
        "final_phase": s.get("final_phase"),
        "ticks": s.get("ticks"),
        "error_code": s.get("error_code"),
        "error": s.get("error"),
        "error_detail": s.get("error_detail"),
        "trace_hash": (s.get("trace") or {}).get("hash"),
        "trace_lines": (s.get("trace") or {}).get("lines"),
        "assets_loaded": sum(1 for a in s.get("assets", []) if a.get("loaded")),
        "assets_total": len(s.get("assets", [])),
        "entered_states": s.get("entered_states"),
        "trace_file_sha256": th,
        "stdout_tail": p.stdout.strip().splitlines()[-8:],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work-dir", default=r"C:\dgps4-a23\work")
    ap.add_argument("--cli", default=r"C:\dgps4-a23\work\build-a23-p95\bin\dg_boot_slice_cli.exe")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pkg", default=r"C:\dgps4-a23\work\final_build\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg")
    ap.add_argument("--skip-pkg-hash", action="store_true")
    args = ap.parse_args()

    W = args.work_dir
    ctrl = os.path.join(W, "crash_ctrl")
    out_root = os.path.join(W, "p95_crash_out")
    os.makedirs(out_root, exist_ok=True)

    if not os.path.isfile(args.cli):
        print(f"ERROR: boot-slice cli missing: {args.cli}", file=sys.stderr)
        return 2
    cli_facts = {"path": args.cli, "bytes": os.path.getsize(args.cli),
                 "sha256": sha256_file(args.cli)}

    full = os.path.join(ctrl, "full")
    pins_full = {}
    for rel in BOOT_FILES + ["analysis/video/prepared_movies_manifest.json"]:
        fp = os.path.join(full, rel.replace("/", os.sep))
        if os.path.isfile(fp):
            h = sha256_file(fp)
            pins_full[rel] = {"present": True, "bytes": os.path.getsize(fp), "sha256": h,
                              "matches_pin": h.startswith(BOOT_PINS[rel])}
        else:
            pins_full[rel] = {"present": False}
    minus3 = os.path.join(ctrl, "minus3")
    pins_minus3 = {rel: os.path.isfile(os.path.join(minus3, rel.replace("/", os.sep)))
                   for rel in BOOT_FILES}

    cases = []
    for name, sub in CASES:
        root = os.path.join(ctrl, sub)
        if not os.path.isdir(root):
            cases.append({"case": name, "root": root, "error": "control clone missing"})
            continue
        cases.append(run_case(args.cli, name, root, out_root))

    uroot = os.path.join(W, "final_build", "work", "package-work", "extract", "uroot")
    n_files = n_bytes = 0
    for dp, _dn, fn in os.walk(uroot):
        for f in fn:
            n_files += 1
            n_bytes += os.path.getsize(os.path.join(dp, f))
    extract_pins = {}
    for rel in BOOT_FILES + ["analysis/video/prepared_movies_manifest.json", "eboot.bin"]:
        fp = os.path.join(uroot, rel.replace("/", os.sep))
        if os.path.isfile(fp):
            extract_pins[rel] = {"bytes": os.path.getsize(fp), "sha256": sha256_file(fp)}
        else:
            extract_pins[rel] = {"present": False}

    artifacts = {
        "local_extract": {"path": uroot, "files": n_files, "bytes": n_bytes,
                          "pins": extract_pins},
        "final_build_out": {},
        "pkg": {"path": args.pkg},
        "elf_scan": {},
    }
    for rel in ("drunken_goddess.elf", "drunken_goddess.eboot.bin",
                "drunken_goddess.oelf", "package-report.json", "build-info.txt"):
        fp = os.path.join(W, "final_build", "out", rel)
        if os.path.isfile(fp):
            artifacts["final_build_out"][rel] = {
                "bytes": os.path.getsize(fp),
                "sha256": sha256_file(fp) if os.path.getsize(fp) < 30_000_000 else None,
            }
            if artifacts["final_build_out"][rel]["sha256"] is None:
                artifacts["final_build_out"][rel]["sha256"] = sha256_file(fp)
    agent12_eboot = os.path.join(W, "agent12_verify_work", "extract", "uroot", "eboot.bin")
    if os.path.isfile(agent12_eboot):
        artifacts["agent12_extract_eboot"] = {
            "bytes": os.path.getsize(agent12_eboot),
            "sha256": sha256_file(agent12_eboot),
        }
    if os.path.isfile(args.pkg) and not args.skip_pkg_hash:
        artifacts["pkg"]["bytes"] = os.path.getsize(args.pkg)
        artifacts["pkg"]["sha256"] = sha256_file(args.pkg)
    artifacts["elf_scan"] = {
        "interim_be81fbd2": scan_elf(os.path.join(W, "a30xfer", "drunken_goddess.elf")),
        "canonical_a1b86d9f": scan_elf(os.path.join(W, "elfs", "fixed_a1b86d9f.elf")),
        "local_final_build": scan_elf(os.path.join(W, "final_build", "out", "drunken_goddess.elf")),
        "p95_950c7ed0": scan_elf(os.path.join(W, "elfs", "p95_950c7ed0.elf")),
        "fallback_f5f288ed": scan_elf(os.path.join(W, "elfs", "fixed_f5f288ed.elf")),
    }

    result = {
        "schema": "dgps4.p95.agent23.crash-closure.v1",
        "tool": "tools/ps4/p95/agent23/crash_closure_agent23.py",
        "cli": cli_facts,
        "control_full_boot_pins": pins_full,
        "control_minus3_presence": pins_minus3,
        "cases": cases,
        "artifacts": artifacts,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    json.dump(result, open(args.out, "w", encoding="utf-8"), indent=2)
    for c in cases:
        print(f"{c.get('case'):28s} exit={c.get('exit')} ok={c.get('ok')} "
              f"phase={c.get('final_phase')} ticks={c.get('ticks')} "
              f"err={c.get('error_code')} trace={c.get('trace_hash')} "
              f"assets={c.get('assets_loaded')}/{c.get('assets_total')}")
    for label, e in artifacts["elf_scan"].items():
        print(f"elf {label:22s} present={e.get('present')} sha={str(e.get('sha256'))[:16]} "
              f"C:/={e.get('count_C_slash')} ProgFiles={e.get('count_program_files_git')} "
              f"nul_app0={e.get('count_nul_app0_shaders')} mangled={e.get('msys_mangled_host_path_present')}")
    print("pkg", artifacts["pkg"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

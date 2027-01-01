#!/usr/bin/env python3
"""agent-57 p93 helper: boot-slice negative controls on an extracted uroot.

Temporarily renames each boot-required file, runs dg_boot_slice_cli --fresh
into a per-case output dir, restores the file unconditionally, and records the
summary + trace hash. Fail-closed if any file cannot be restored.

Usage:
  python boot_slice_negatives_a57.py \
    --uroot extract/uroot --cli build/bin/dg_boot_slice_cli.exe \
    --out-dir evidence/neg --json-out evidence/negatives_summary.json
"""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

CASES = [
    ("no_blueprint_probe", "analysis/gameplay/blueprint_probe.json"),
    ("no_title_json", "analysis/gameplay/extracted/event_scripts/title.json"),
    ("no_video_inventory", "analysis/video/video_inventory.json"),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uroot", required=True, help="extracted uroot directory")
    ap.add_argument("--cli", required=True, help="dg_boot_slice_cli executable")
    ap.add_argument("--out-dir", required=True, help="per-case output root")
    ap.add_argument("--json-out", required=True, help="summary JSON output")
    a = ap.parse_args()

    root = Path(a.uroot).resolve()
    cli = str(Path(a.cli).resolve())
    out_base = Path(a.out_dir).resolve()
    out_base.mkdir(parents=True, exist_ok=True)
    stash = out_base / "_stash"
    stash.mkdir(exist_ok=True)

    results = {}
    for name, rel in CASES:
        src = root / rel
        bak = stash / f"{name}__{src.name}"
        if not src.is_file():
            raise SystemExit(f"missing {src}")
        src.rename(bak)
        try:
            od = out_base / name
            if od.exists():
                shutil.rmtree(od)
            p = subprocess.run(
                [cli, "--repo-root", str(root), "--output-dir", str(od), "--fresh"],
                capture_output=True, text=True, timeout=300,
            )
            s = json.loads((od / "summary.json").read_text(encoding="utf-8"))
            tr = (od / "trace.txt").read_text(encoding="utf-8")
            results[name] = {
                "removed": rel,
                "rc": p.returncode,
                "ok": s.get("ok"),
                "reached_title": s.get("reached_title"),
                "final_phase": s.get("final_phase"),
                "ticks": s.get("ticks"),
                "error_code": s.get("error_code"),
                "error": s.get("error"),
                "error_detail": s.get("error_detail"),
                "trace": s.get("trace"),
                "trace_lines": len(tr.splitlines()),
            }
            print(name, json.dumps(results[name]))
        finally:
            if not src.exists() and bak.exists():
                bak.rename(src)
            if not src.exists():
                raise SystemExit(f"RESTORE FAILED {rel}")

    doc = {
        "schema": "dgps4.p93.agent57.boot-slice-negatives/1",
        "tool": "tools/ps4/p93/agent57/boot_slice_negatives_a57.py",
        "results": results,
    }
    Path(a.json_out).write_text(json.dumps(doc, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

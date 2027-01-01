#!/usr/bin/env python3
"""Copy Mac simulator run screenshots/summary into the phone 'goddess' folder.

Usage: sync-sim-to-goddess.py <run_id> [--label LABEL] [--sim-root DIR] [--dst DIR]

Sources screenshots from <sim-root>/<run_id>/screenshots (default sim-root
/var/jb/tmp/opencode/sim). Copies:
  - full set into <dst>/sim_<label>_<run_id>/ (screenshots/, summary.txt, summary.json, logs/)
  - flat prefixed copies into <dst>/  as sim_<label>_<scenario>.png
  - INDEX.md inside the run folder with per-scenario PASS/FAIL + notes
Idempotent; skips files already identical.
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

DEFAULT_SIM_ROOT = Path("/var/jb/tmp/opencode/sim")
DEFAULT_DST = Path("/var/jb/tmp/goddess")


def copy_if_changed(src: Path, dst: Path):
    if dst.exists() and dst.stat().st_size == src.stat().st_size:
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_id")
    ap.add_argument("--label", default="")
    ap.add_argument("--sim-root", default=str(DEFAULT_SIM_ROOT))
    ap.add_argument("--dst", default=str(DEFAULT_DST))
    args = ap.parse_args()

    run_id = args.run_id
    label = args.label or run_id
    src = Path(args.sim_root) / run_id
    dst = Path(args.dst)
    if not (src / "screenshots").is_dir():
        print(f"ERROR: missing {src / 'screenshots'}", file=sys.stderr)
        return 2
    run_dir = dst / f"sim_{label}_{run_id}"
    run_dir.mkdir(parents=True, exist_ok=True)

    shots = sorted((src / "screenshots").glob("*.png"))
    copied_sub = 0
    copied_flat = 0
    for s in shots:
        if copy_if_changed(s, run_dir / "screenshots" / s.name):
            copied_sub += 1
        if copy_if_changed(s, dst / f"sim_{label}_{s.stem}.png"):
            copied_flat += 1
    for extra_dir in ("logs",):
        d = src / extra_dir
        if d.is_dir():
            for f in sorted(d.iterdir()):
                if f.is_file():
                    copy_if_changed(f, run_dir / extra_dir / f.name)
    for extra_file in ("summary.txt", "summary.json"):
        f = src / extra_file
        if f.is_file():
            copy_if_changed(f, run_dir / extra_file)

    summary = {}
    sj = src / "summary.json"
    if sj.is_file():
        try:
            summary = json.loads(sj.read_text())
        except Exception:
            summary = {}
    lines = [f"# Simulator run {run_id} ({label})", ""]
    lines.append(f"- passed: {summary.get('passed')} · failed: {summary.get('failed')} · warnings: {summary.get('warnings')}")
    sim = summary.get("simulator") or {}
    if sim:
        lines.append(f"- simulator: {sim.get('name')} · {sim.get('runtime')}")
    lines.append(f"- flat copies in `{dst}`: `sim_{label}_<scenario>.png`")
    lines.append("")
    lines.append("| scenario | status | screenshot | notes |")
    lines.append("|---|---|---|---|")
    for rec in summary.get("scenarios", []):
        nm = rec.get("name", "")
        st = rec.get("status", "")
        notes = "; ".join(rec.get("notes") or [])
        shot = f"sim_{label}_{nm}.png"
        lines.append(f"| {nm} | {st} | [{shot}](screenshots/{nm}.png) | {notes} |")
    (run_dir / "INDEX.md").write_text("\n".join(lines) + "\n")
    copy_if_changed(run_dir / "INDEX.md", dst / f"sim_{label}_INDEX.md")
    print(f"synced {len(shots)} screenshots ({copied_sub} new in subfolder, {copied_flat} new flat) -> {run_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

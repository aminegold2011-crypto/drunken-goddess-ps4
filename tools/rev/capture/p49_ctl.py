#!/usr/bin/env python3
"""Control client for p49_capture.py --mode interactive.

Usage:
  python p49_ctl.py --ctl DIR '[{"op":"shot","tag":"probe"}]'
  python p49_ctl.py --ctl DIR --file steps.json
  python p49_ctl.py --ctl DIR --batches scenarios/late_flow_seeded_steps.json

--batches takes a JSON object mapping batch id -> list of steps (the format of
search_a37_steps_by_id.json) and submits each batch in numeric order, waiting
for its result_<id>.json before publishing the next one.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path


def _next_id(ctl: Path, state: Path) -> int:
    done_ids = []
    for p in ctl.glob("result_*.json"):
        try:
            done_ids.append(int(p.stem.split("_", 1)[1]))
        except ValueError:
            pass
    return (max(done_ids) if done_ids else
            (int(state.read_text(encoding="utf-8").strip()) if state.exists() else 0)) + 1


def submit(ctl: Path, steps, timeout: float) -> tuple[int, dict | None]:
    state = ctl / "_id.txt"
    cid = _next_id(ctl, state)
    tmp = ctl / "command.json.tmp"
    tmp.write_text(json.dumps({"id": cid, "steps": steps}), encoding="utf-8")
    for _ in range(20):
        try:
            os.replace(tmp, ctl / "command.json")
            break
        except PermissionError:
            time.sleep(0.2)
    else:
        print("could not publish command.json", file=sys.stderr)
        return 2, None
    res = ctl / f"result_{cid}.json"
    t0 = time.time()
    while time.time() - t0 < timeout:
        if res.exists():
            d = json.loads(res.read_text(encoding="utf-8"))
            state.write_text(str(cid), encoding="utf-8")
            out = {k: d.get(k) for k in ("id", "status", "error", "elapsed_ms", "shots", "records", "proc_alive", "info")}
            print(json.dumps(out, ensure_ascii=False), flush=True)
            return (0 if d.get("status") in ("ok", "exit") else 1), d
        time.sleep(0.2)
    print(f"TIMEOUT waiting for {res}", file=sys.stderr)
    return 2, None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ctl", required=True)
    ap.add_argument("--timeout", type=float, default=300.0)
    ap.add_argument("--file")
    ap.add_argument("--batches", help="JSON object {batch_id: [steps...]} submitted in numeric order")
    ap.add_argument("steps", nargs="?")
    a = ap.parse_args(argv)
    ctl = Path(a.ctl)
    if not ctl.is_dir():
        print(f"control dir missing: {ctl}", file=sys.stderr)
        return 2
    if a.batches:
        data = json.loads(Path(a.batches).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            print("--batches expects a JSON object", file=sys.stderr)
            return 2
        keys = sorted(data, key=lambda k: (0, int(k)) if str(k).isdigit() else (1, str(k)))
        for k in keys:
            rc, d = submit(ctl, data[k], a.timeout)
            if rc != 0:
                return rc
            if d.get("status") == "exit":
                break
        return 0
    raw = Path(a.file).read_text(encoding="utf-8") if a.file else a.steps
    if not raw:
        print("no steps given", file=sys.stderr)
        return 2
    steps = json.loads(raw)
    rc, _ = submit(ctl, steps, a.timeout)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())

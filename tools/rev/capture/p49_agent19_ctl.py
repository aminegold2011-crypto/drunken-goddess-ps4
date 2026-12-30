#!/usr/bin/env python3
"""Control client for p49_agent19_capture.py --mode interactive.

Usage:
  python p49_agent19_ctl.py --ctl DIR '[{"op":"shot","tag":"probe"}]'
  python p49_agent19_ctl.py --ctl DIR --file steps.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ctl", required=True)
    ap.add_argument("--timeout", type=float, default=300.0)
    ap.add_argument("--file")
    ap.add_argument("steps", nargs="?")
    a = ap.parse_args(argv)
    ctl = Path(a.ctl)
    if not ctl.is_dir():
        print(f"control dir missing: {ctl}", file=sys.stderr)
        return 2
    raw = Path(a.file).read_text(encoding="utf-8") if a.file else a.steps
    if not raw:
        print("no steps given", file=sys.stderr)
        return 2
    steps = json.loads(raw)
    state = ctl / "_id.txt"
    done_ids = []
    for p in ctl.glob("result_*.json"):
        try:
            done_ids.append(int(p.stem.split("_", 1)[1]))
        except ValueError:
            pass
    prev = max(done_ids) if done_ids else (int(state.read_text(encoding="utf-8").strip()) if state.exists() else 0)
    cid = prev + 1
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
        return 2
    res = ctl / f"result_{cid}.json"
    t0 = time.time()
    while time.time() - t0 < a.timeout:
        if res.exists():
            d = json.loads(res.read_text(encoding="utf-8"))
            state.write_text(str(cid), encoding="utf-8")
            out = {k: d.get(k) for k in ("id", "status", "error", "elapsed_ms", "shots", "records", "proc_alive", "info")}
            print(json.dumps(out, ensure_ascii=False))
            return 0 if d.get("status") in ("ok", "exit") else 1
        time.sleep(0.2)
    print(f"TIMEOUT waiting for {res}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

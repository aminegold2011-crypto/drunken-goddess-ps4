#!/usr/bin/env python3
"""Control client for dg_capture_interactive.py (task p02).

Sends a JSON command batch to the interactive capture agent running inside the
interactive desktop session (see run_in_session.ps1) and waits for the matching
result_<id>.json.

Usage:
  python tools/rev/capture/dg_capture_ctl.py --ctl C:\\dgps4-a6\\work\\p02\\ctl ^
      '[{"op":"click","x":479,"y":322,"button":"left","wait_ms":1500},{"op":"shot","tag":"newgame"}]'

  python tools/rev/capture/dg_capture_ctl.py --ctl DIR --file steps.json

Each element of the JSON array is a step object understood by
dg_capture_agent.py (key, keys, click, move, sleep, shot, shot_full, marker,
wait_change, wait_stable, focus, position, window_info, save_sig, wait_exit,
kill) plus the interactive-only ops:
  {"op":"hold","key":"W","ms":1500}   key down, wait, key up
  {"op":"exit"}                        terminate the game and the agent
Command delivery is atomic (command.json.tmp -> command.json); the agent
answers with result_<id>.json containing status, error, window, shots, records.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Send steps to dg_capture_interactive.py")
    ap.add_argument("--ctl", required=True, help="control directory shared with the agent")
    ap.add_argument("--timeout", type=float, default=300.0, help="seconds to wait for result_<id>.json")
    ap.add_argument("--file", help="read the JSON step array from this file instead of the positional arg")
    ap.add_argument("steps", nargs="?", help="JSON array of step objects")
    a = ap.parse_args(argv)

    ctl = Path(a.ctl)
    if not ctl.is_dir():
        print(f"control dir does not exist: {ctl}", file=sys.stderr)
        return 2
    raw = Path(a.file).read_text(encoding="utf-8") if a.file else a.steps
    if not raw:
        print("no steps given (positional JSON array or --file required)", file=sys.stderr)
        return 2
    steps = json.loads(raw)
    if not isinstance(steps, list):
        print("steps must be a JSON array", file=sys.stderr)
        return 2

    state = ctl / "_id.txt"
    cid = int(state.read_text(encoding="utf-8").strip()) + 1 if state.exists() else 1
    cmd = {"id": cid, "steps": steps}
    tmp = ctl / "command.json.tmp"
    tmp.write_text(json.dumps(cmd), encoding="utf-8")
    for attempt in range(20):
        try:
            os.replace(tmp, ctl / "command.json")
            break
        except PermissionError:
            time.sleep(0.2)
    else:
        print("could not publish command.json (agent still reading?)", file=sys.stderr)
        return 2

    res = ctl / f"result_{cid}.json"
    t0 = time.time()
    while time.time() - t0 < a.timeout:
        if res.exists():
            d = json.loads(res.read_text(encoding="utf-8"))
            state.write_text(str(cid), encoding="utf-8")
            out = {k: d.get(k) for k in
                   ("id", "status", "error", "elapsed_ms", "window", "shots", "records", "proc_alive")}
            print(json.dumps(out, ensure_ascii=False))
            return 0 if d.get("status") in ("ok", "exit") else 1
        time.sleep(0.2)
    print(f"TIMEOUT waiting for {res}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

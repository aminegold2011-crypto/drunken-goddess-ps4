#!/usr/bin/env python3
"""fix10 helper agent-51: materialize the four live original captures.

Source evidence JSON: reports/evidence/fix10/agent43/original_live_captures.json
(on branch agent-43/help-fix10; the four files are base64 dumps of live runs
of the shipping original exe, sha256-pinned).  This script writes them to a
work directory, verifying size and sha256 on write, so the agent-51 probe and
differential tools can run without committing any original save bytes.

Usage:
  python tools/rev/fix10_agent51_extract_live.py \
      --captures-json work/fix10_agent51/original_live_captures.json \
      --out-dir work/fix10_agent51/live
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import pathlib

REPO = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_CAPTURES = REPO.parent / "work" / "fix10_agent51" / "original_live_captures.json"
DEFAULT_OUT = REPO.parent / "work" / "fix10_agent51" / "live"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--captures-json", default=str(DEFAULT_CAPTURES))
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    args = ap.parse_args()

    src = pathlib.Path(args.captures_json)
    out = pathlib.Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    payload = json.loads(src.read_text(encoding="utf-8"))
    ok = True
    for entry in payload.get("files", []):
        raw = base64.b64decode(entry["base64"])
        digest = hashlib.sha256(raw).hexdigest()
        good = digest == entry["sha256"] and len(raw) == int(entry.get("size", len(raw)))
        (out / entry["name"]).write_bytes(raw)
        print(f"{entry['name']} role={entry.get('role', '')} size={len(raw)} sha256={digest} "
              f"{'OK' if good else 'HASH-MISMATCH'}")
        ok = ok and good
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

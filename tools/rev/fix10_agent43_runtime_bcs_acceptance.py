#!/usr/bin/env python3
"""fix10 helper (agent-43): original-vs-port RuntimeEngine BCS persistence
acceptance driver.

Materializes the byte-exact live original captures from
reports/evidence/fix10/agent43/original_live_captures.json (base64 payloads of
the four live files recorded from the original shipping exe by agent-39 par06),
verifies their sha256, runs the C++ black-box harness
(dg_fix10_agent43_runtime_bcs) and records the ROW/OBS evidence JSON.

Usage:
  python -X utf8 tools/rev/fix10_agent43_runtime_bcs_acceptance.py \
      --work work/fix10_agent43/acceptance \
      --probe-exe work/fix10_agent43/build/bin/dg_fix10_agent43_runtime_bcs.exe \
      [--emit reports/evidence/fix10/agent43/runtime_bcs_acceptance_baseline.json] \
      [--check] [--gate] [--label baseline|fixed]

--gate makes the script exit 1 when any ROW is MISMATCH (use on the fixed
tree).  --check re-runs and compares the emitted JSON against the existing
--emit file byte-for-byte (determinism pin).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import pathlib
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
CAPTURES_JSON = REPO_ROOT / "reports/evidence/fix10/agent43/original_live_captures.json"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def materialize_captures(live_dir: pathlib.Path) -> list[dict]:
    doc = json.loads(CAPTURES_JSON.read_text(encoding="utf-8"))
    live_dir.mkdir(parents=True, exist_ok=True)
    out = []
    for entry in doc["files"]:
        data = base64.b64decode(entry["base64"].encode("ascii"))
        got = sha256_bytes(data)
        if got != entry["sha256"] or len(data) != entry["size"]:
            raise SystemExit(
                f"capture {entry['name']} mismatch: bytes={len(data)} sha256={got}"
            )
        (live_dir / entry["name"]).write_bytes(data)
        out.append(
            {"name": entry["name"], "size": entry["size"], "sha256": entry["sha256"]}
        )
    return out


def parse_output(text: str, work_dir: pathlib.Path) -> tuple[list[dict], list[dict]]:
    rows: list[dict] = []
    observations: list[dict] = []
    work_str = str(work_dir)
    for raw in text.splitlines():
        line = raw.rstrip("\r\n")
        if not line:
            continue
        parts = line.split("\t")
        if parts[0] == "ROW" and len(parts) >= 4:
            detail = "\t".join(parts[3:]).replace(work_str, "<work>")
            rows.append(
                {"id": parts[1], "verdict": parts[2], "detail": detail}
            )
        elif parts[0] == "OBS" and len(parts) >= 3:
            detail = "\t".join(parts[2:]).replace(work_str, "<work>")
            observations.append({"id": parts[1], "detail": detail})
    return rows, observations


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--probe-exe", required=True)
    ap.add_argument("--emit", default="")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--label", default="")
    args = ap.parse_args()

    work = pathlib.Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    live_dir = work / "live_input"
    captures = materialize_captures(live_dir)

    exe = pathlib.Path(args.probe_exe).resolve()
    if not exe.exists():
        raise SystemExit(f"probe exe not found: {exe}")

    work_scratch = work / "scratch"
    if work_scratch.exists():
        import shutil

        shutil.rmtree(work_scratch)
    work_scratch.mkdir(parents=True)

    cmd = [str(exe), str(work_scratch), str(live_dir)]
    if args.gate:
        cmd.append("--gate")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if proc.stderr.strip():
        sys.stderr.write(proc.stderr)
    rows, observations = parse_output(proc.stdout, work_scratch)
    if not rows:
        raise SystemExit(
            f"probe produced no ROW lines (rc={proc.returncode})\nstdout:\n{proc.stdout}"
        )

    mismatches = [r["id"] for r in rows if r["verdict"] != "PASS"]
    doc = {
        "tool": "tools/rev/fix10_agent43_runtime_bcs_acceptance.py",
        "label": args.label,
        "captures": captures,
        "probe_exe_sha256": sha256_bytes(exe.read_bytes()),
        "summary": {
            "rows": len(rows),
            "pass": len(rows) - len(mismatches),
            "mismatch": len(mismatches),
            "mismatched_ids": mismatches,
        },
        "rows": rows,
        "observations": observations,
    }
    # Strip the executable hash from the deterministic evidence body: the
    # probe binary is rebuilt per tree and its hash is recorded out-of-band in
    # the helper report.
    deterministic = dict(doc)
    deterministic.pop("probe_exe_sha256")
    body = json.dumps(deterministic, indent=1, ensure_ascii=False) + "\n"

    if args.emit:
        emit_path = pathlib.Path(args.emit)
        if not emit_path.is_absolute():
            emit_path = REPO_ROOT / emit_path
        emit_path.parent.mkdir(parents=True, exist_ok=True)
        if args.check:
            if not emit_path.exists():
                raise SystemExit(f"--check: evidence file missing: {emit_path}")
            if emit_path.read_bytes() != body.encode("utf-8"):
                raise SystemExit(f"--check: evidence differs from {emit_path}")
            print(f"evidence check OK: deterministic re-run matches {emit_path}")
        else:
            emit_path.write_bytes(body.encode("utf-8"))
            digest = sha256_bytes(body.encode("utf-8"))
            print(
                f"wrote {emit_path} bytes={len(body.encode('utf-8'))} sha256={digest}"
            )
    else:
        sys.stdout.write(body)

    print(
        f"fix10 agent43 runtime acceptance: rows={len(rows)} "
        f"PASS={len(rows) - len(mismatches)} MISMATCH={len(mismatches)}"
    )
    if mismatches:
        print("mismatched rows: " + ",".join(mismatches))

    if args.gate and (mismatches or proc.returncode != 0):
        return 1
    return 0 if proc.returncode == 0 else proc.returncode


if __name__ == "__main__":
    sys.exit(main())

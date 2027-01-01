#!/usr/bin/env python3
"""p95 helper (agent-23): parse the clean host build/CTest log and the
gameplay-data unittest log on candidate 393df311 into a small JSON summary.

Usage:
  python collect_build_summary_agent23.py \
      --build-log C:/dgps4-a23/work/build-a23-p95.log --build-exit 1 \
      --unittest-log C:/dgps4-a23/work/p95_a23_rerun/test_compile_gameplay_data_393df311.log \
      --unittest-exit 1 --out <json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

WATCH_TESTS = [
    "dg_ps4_runtime_engine_tests",
    "dg_ps4_entry_real_flow_tests",
    "dg_ps4_runtime_entry_flow_tests",
    "dg_ps4_runtime_real_flow_tests",
    "dg_ps4_state_telemetry_tests",
    "dg_save_bcs_tests",
    "dg_save_bcs_tests_ps4sim",
    "dg_scene3d_cli",
    "dg_playthrough_tests",
    "dg_playthrough_cli",
    "dg_bar_runtime_tests",
    "dg_fam_runtime_tests",
    "dg_p16_agent12_fam_session_test",
    "dg_ps4_app_tests",
]


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build-log", required=True)
    ap.add_argument("--build-exit", type=int, required=True)
    ap.add_argument("--unittest-log")
    ap.add_argument("--unittest-exit", type=int)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    txt = open(args.build_log, encoding="utf-8", errors="replace").read()
    lines = txt.splitlines()
    summary_line = None
    failed_tests = []
    named = {}
    for i, line in enumerate(lines):
        m = re.search(r"(\d+)% tests passed, (\d+) tests failed out of (\d+)", line)
        if m:
            summary_line = line.strip()
        mt = re.search(r"Test\s+#(\d+):\s+(\S+)\s+\.+\s*(\*\*\*Failed|Passed|Skipped|Not Run)", line)
        if mt:
            num, name, res = int(mt.group(1)), mt.group(2), mt.group(3)
            if res == "***Failed":
                detail = []
                for j in range(i + 1, min(i + 12, len(lines))):
                    s = lines[j].strip()
                    if not s or s.startswith("Start ") or re.match(r"^\d+/\d+ Test", s):
                        break
                    detail.append(s)
                failed_tests.append({"num": num, "name": name, "status": res, "detail": detail})
            if name in WATCH_TESTS:
                named[name] = {"num": num, "status": res}
    build_steps = None
    ms = re.findall(r"^\[(\d+)/(\d+)\]", txt, re.M)
    if ms:
        build_steps = {"last": int(ms[-1][0]), "total": int(ms[-1][1])}

    result = {
        "schema": "dgps4.p95.agent23.build-summary.v1",
        "tool": "tools/ps4/p95/agent23/collect_build_summary_agent23.py",
        "host_build": {
            "command": "pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/build_host.ps1 "
                       "-Clean -Config Release -CxxStandard 20 -Generator Ninja "
                       "-BuildDir C:\\dgps4-a23\\work\\build-a23-p95",
            "exit_code": args.build_exit,
            "log_path": args.build_log,
            "log_bytes": os.path.getsize(args.build_log),
            "log_sha256": sha256_file(args.build_log),
            "build_steps": build_steps,
            "ctest_summary_line": summary_line,
            "passed_out_of": (re.search(r"out of (\d+)", summary_line).group(1) if summary_line else None),
            "failed_count": (int(re.search(r"(\d+) tests failed", summary_line).group(1)) if summary_line else None),
            "failed_tests": failed_tests,
            "watched_tests": named,
        },
        "gameplay_data_unittest": None,
    }
    if args.unittest_log:
        utxt = open(args.unittest_log, encoding="utf-8", errors="replace").read()
        fails = []
        cur = None
        for line in utxt.splitlines():
            m = re.match(r"^FAIL: (\S+) \(([^)]+)\)", line)
            if m:
                cur = {"test": m.group(1), "qualname": m.group(2), "assertion": ""}
                fails.append(cur)
                continue
            if cur is not None and line.startswith("AssertionError:") and not cur["assertion"]:
                cur["assertion"] = line.strip()[:300]
        ran = re.search(r"^Ran (\d+) tests? in ([\d.]+)s", utxt, re.M)
        failed_line = re.search(r"^FAILED \((.*)\)", utxt, re.M)
        ok_line = re.search(r"^OK\s*$", utxt, re.M)
        result["gameplay_data_unittest"] = {
            "command": 'python -m unittest discover -s tests/assets -p "test_compile_gameplay_data.py" -v',
            "exit_code": args.unittest_exit,
            "log_path": args.unittest_log,
            "log_bytes": os.path.getsize(args.unittest_log),
            "log_sha256": sha256_file(args.unittest_log),
            "ran": int(ran.group(1)) if ran else None,
            "ok": bool(ok_line) and not failed_line,
            "failed_line": failed_line.group(0) if failed_line else None,
            "failures": fails,
        }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    json.dump(result, open(args.out, "w", encoding="utf-8"), indent=2)
    print(json.dumps({
        "build_exit": args.build_exit,
        "ctest": summary_line,
        "failed_tests": [(f["name"], f["num"]) for f in failed_tests],
        "watched": named,
        "unittest": result["gameplay_data_unittest"] and {
            "ran": result["gameplay_data_unittest"]["ran"],
            "failed_line": result["gameplay_data_unittest"]["failed_line"],
            "failures": [f["test"] for f in result["gameplay_data_unittest"]["failures"]],
        },
    }, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

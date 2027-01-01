#!/usr/bin/env python3
"""agent-4: adapt a24's 26-case p16 gate table to the a44c4bd2 (a36) host API.

a24's own test does not compile against a44c4bd2 because the host lacks the
r2 gate fields (ChallengeRecord::has_skip_options, pointer ChallengeData*).
This probe keeps the exact 26 CASES and p06 oracle, only adapting harness
syntax to the old API, and reports every mismatch.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(r"C:\dgps4-a4\work\verify-a4\a44-p16")
A24 = Path(r"C:\dgps4-a4\work\verify-a4\a24_gate_test\test_p16_agent38_gates.py")

src = A24.read_text(encoding="utf-8")
# Extract HARNESS, CASES, load_oracle, oracle_row from a24's test.
ns = {}
start = src.index("HARNESS = r'''")
end = src.index("class TestChallengeGateTable")
exec("import importlib.util\nfrom pathlib import Path\n" + src[start:end], ns)
harness = ns["HARNESS"]
cases = ns["CASES"]
oracle_row = ns["oracle_row"]

# Adapt harness syntax to the old a36/a44 host API.
old_block = """      if (c.variant == 12) {
        rec.has_skip_options = false;  // key absent -> p06 default table
      } else {
        rec.has_skip_options = true;
        if (c.variant == 10) {
          rec.skip_options = {{5, -1}};
        } else if (c.variant == 11) {
          rec.skip_options = {{0, 400}, {5, 400}};
        } else if (c.variant != 9) {  // 9 = present but empty map
          rec.skip_options = {{5, 400}, {10, 800}};
        }
      }"""
new_block = """      if (c.variant == 10) {
        rec.skip_options = {{5, -1}};
      } else if (c.variant == 11) {
        rec.skip_options = {{0, 400}, {5, 400}};
      } else if (c.variant != 9 && c.variant != 12) {
        rec.skip_options = {{5, 400}, {10, 800}};
      }
      // variant 9 (present-empty) and 12 (key absent) are indistinguishable
      // in the a44 host: both leave skip_options empty and use the default table."""
assert old_block in harness, "old skip_options block not found"
harness = harness.replace(old_block, new_block)
old_call = "p, c.variant == 3 ? nullptr : &data, c.N, c.cost);"
new_call = "p, data, c.N, c.cost);"
assert old_call in harness, "old call not found"
harness = harness.replace(old_call, new_call)

# Patch oracle path in load_oracle to this tree.
oracle_path = ROOT / "tools" / "gameplay" / "p06_search_rules_oracle.py"
spec = importlib.util.spec_from_file_location("p16_gate_p06_oracle", oracle_path)
oracle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oracle)

runtime_sources = [
    ROOT / "src" / "gameplay" / "search_collection.cpp",
    ROOT / "src" / "gameplay" / "scoring_recovered.cpp",
    ROOT / "src" / "gameplay" / "fam_skill_runtime.cpp",
    ROOT / "src" / "gameplay" / "data" / "json.cpp",
]
with tempfile.TemporaryDirectory(prefix="a44_gate_") as td:
    tmp = Path(td)
    (tmp / "gate_harness.cpp").write_text(harness, encoding="utf-8")
    exe = tmp / "gate_harness.exe"
    argv = [
        "g++", "-std=c++17", "-O0",
        f"-I{ROOT / 'tools' / 'parity'}", f"-I{ROOT / 'src'}",
        str(tmp / "gate_harness.cpp"), *[str(s) for s in runtime_sources],
        "-o", str(exe),
    ]
    proc = subprocess.run(argv, cwd=str(ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        print("COMPILE_FAILED")
        print(proc.stderr[:3000])
        sys.exit(2)
    run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
    if run.returncode != 0:
        print("RUN_FAILED", run.returncode)
        print(run.stderr[:2000])
        sys.exit(2)
    host_rows = [json.loads(l) for l in run.stdout.splitlines() if l.strip()]
    expected = [oracle_row(oracle, c) for c in cases]
    mismatches = []
    for exp, got in zip(expected, host_rows):
        if got != exp:
            mismatches.append({"case": exp["name"], "oracle": exp, "a44_host": got})
    print(f"cases={len(expected)} host_rows={len(host_rows)} "
          f"matched={len(expected) - len(mismatches)} mismatches={len(mismatches)}")
    for m in mismatches:
        print(f"MISMATCH {m['case']}")
        print(f"  oracle : ok={m['oracle']['ok']} reason={m['oracle']['reason']!r} "
              f"coins={m['oracle']['coins']} win={m['oracle']['win_count']}")
        print(f"  a44host: ok={m['a44_host']['ok']} reason={m['a44_host']['reason']!r} "
              f"coins={m['a44_host']['coins']} win={m['a44_host']['win_count']}")
    out = Path(r"C:\dgps4-a4\work\verify-a4\a44_p16_gate_probe.json")
    out.write_text(json.dumps({"cases": len(expected), "matched": len(expected) - len(mismatches),
                               "mismatches": mismatches}, indent=2), encoding="utf-8")
    sys.exit(0 if not mismatches else 1)

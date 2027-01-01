#!/usr/bin/env python3
"""Independent exact-semantics comparison of raw C++ harness JSONL output vs stored expected.

JSON has one number type: 1 and 1.0 are the same JSON number (C++ may serialize
float 1.0 as `1`). Comparison is structural with JSON-number semantics:
bool != number, ints/floats compared by exact numeric value, dict key order
ignored, list order preserved, strings exact.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVID = Path(__file__).resolve().parent
expected = {}
for rel in ("analysis/gameplay/scoring_vectors.json", "analysis/gameplay/p16_agent5_extra_vectors.json"):
    doc = json.loads((ROOT / rel).read_text(encoding="utf-8"))
    for v in doc["vectors"]:
        expected[v["id"]] = (rel, v["expected"], v["runner"])

actual = {}
errors = []
lines = (EVID / "harness_raw_486.jsonl").read_text(encoding="utf-8").splitlines()
for ln in lines:
    if not ln.strip():
        continue
    rec = json.loads(ln)
    if "error" in rec or "output" not in rec:
        errors.append({"id": rec.get("id"), "error": rec.get("error")})
        continue
    actual[rec["id"]] = (rec["output"], rec["runner"])


def jeq(a, b, path="$"):
    if isinstance(a, bool) or isinstance(b, bool):
        return (type(a) is type(b) and a == b), path
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if math.isnan(float(a)) or math.isnan(float(b)):
            return False, path
        if float(a) != float(b):
            return False, f"{path}: {a!r} != {b!r}"
        return True, path
    if type(a) is not type(b):
        return False, f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        if set(a) != set(b):
            return False, f"{path}: keys {sorted(set(a) ^ set(b))}"
        for k in a:
            ok, why = jeq(a[k], b[k], f"{path}.{k}")
            if not ok:
                return False, why
        return True, path
    if isinstance(a, list):
        if len(a) != len(b):
            return False, f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            ok, why = jeq(x, y, f"{path}[{i}]")
            if not ok:
                return False, why
        return True, path
    if a != b:
        return False, f"{path}: {a!r} != {b!r}"
    return True, path


mismatch = []
for cid, (rel, exp, runner) in expected.items():
    if cid not in actual:
        mismatch.append({"id": cid, "kind": "missing", "file": rel})
        continue
    out, act_runner = actual[cid]
    ok, why = jeq(exp, out)
    if not ok or act_runner != runner:
        mismatch.append({"id": cid, "kind": "diff", "file": rel, "runner": runner, "detail": why})
extra = sorted(set(actual) - set(expected))
report = {
    "expected_total": len(expected), "emitted_lines": len(lines), "actual_total": len(actual),
    "errors": errors, "mismatch_count": len(mismatch), "mismatches": mismatch[:50],
    "extra_ids": extra[:20], "matched": len(expected) - len(mismatch),
    "exact_json_semantic_equal": len(mismatch) == 0 and not errors and not extra,
    "numeric_note": "JSON number type unified: 1 == 1.0; bool distinct from number",
}
(EVID / "harness_raw_compare.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(f"[raw-compare] expected={len(expected)} emitted={len(lines)} parse_errors={len(errors)} extra={len(extra)}")
print(f"[raw-compare] matched={report['matched']}/{len(expected)} mismatches={len(mismatch)}")
for m in mismatch[:20]:
    print("  MISMATCH", m)
print("RAW COMPARE", "PASS" if report["exact_json_semantic_equal"] else "FAIL")
sys.exit(0 if report["exact_json_semantic_equal"] else 1)

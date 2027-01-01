#!/usr/bin/env python3
"""Agent-13 round 3: cross-check the fuzz vector corpus through the recovered
C++ vector runner (dg_p16_agent5_scoring_conformance.exe) and compare each
returned JSON object with the committed Python runner (tools/gameplay/p07_vectors.py).

Usage:
  python compare_cpp_fuzz.py --candidate <repo> \
      --vectors <fuzz_vectors.json> --cpp-outputs <cpp_outputs.jsonl> \
      --fuzz-results <fuzz_results.json> --out <summary.json>
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", default="")
    ap.add_argument("--vectors", required=True)
    ap.add_argument("--cpp-outputs", required=True)
    ap.add_argument("--fuzz-results", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    here = Path(__file__).resolve().parent
    cand = Path(args.candidate).resolve() if args.candidate else here
    for p in [cand, *cand.parents]:
        if (p / "tools" / "gameplay" / "p07_vectors.py").exists():
            cand = p
            break
    sys.path.insert(0, str(cand / "tools" / "gameplay"))
    import p07_vectors as pv

    vectors = json.loads(Path(args.vectors).read_text(encoding="utf-8"))["vectors"]
    cpp = {}
    for line in Path(args.cpp_outputs).read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            cpp[o["id"]] = o
    fuzz = {r["id"]: r for r in json.loads(
        Path(args.fuzz_results).read_text(encoding="utf-8"))["results"]}

    exact = 0
    double_equiv = 0
    errors = []
    mismatches = []
    differences = []
    for v in vectors:
        rid, runner = v["id"], v["runner"]
        py_out = pv.RUNNERS[runner](copy.deepcopy(v["inputs"]))
        py_out = json.loads(json.dumps(py_out))
        c = cpp.get(rid)
        if c is None or "output" not in c:
            errors.append({"id": rid, "runner": runner, "cpp": c})
            continue
        c_out = c["output"]
        if c_out == py_out:
            exact += 1
            continue
        # JsonValue stores all numbers as double; for int64 values above 2^53
        # compare through double when keys/shapes are otherwise identical.
        def coerce_double(x):
            if isinstance(x, dict):
                return {k: coerce_double(val) for k, val in x.items()}
            if isinstance(x, list):
                return [coerce_double(val) for val in x]
            if isinstance(x, int) and not isinstance(x, bool):
                return float(x)
            return x
        if coerce_double(py_out) == coerce_double(c_out):
            double_equiv += 1
            differences.append({
                "id": rid, "runner": runner,
                "kind": "int64_json_double_rounding_only",
                "python": py_out, "cpp": c_out,
                "fuzz_exe": fuzz.get(rid, {}).get("exe"),
            })
        else:
            mismatches.append({
                "id": rid, "runner": runner,
                "python": py_out, "cpp": c_out,
            })

    summary = {
        "agent": "agent-13",
        "task": "fix03 round-3 C++ recovered runtime cross-check on fuzz vectors",
        "vectors": len(vectors),
        "cpp_lines": len(cpp),
        "exact_json_matches": exact,
        "double_equivalent_matches": double_equiv,
        "cpp_runner_errors": len(errors),
        "real_mismatches": len(mismatches),
        "errors": errors,
        "mismatches": mismatches,
        "differences": differences,
    }
    outp = Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in (
        "vectors", "cpp_lines", "exact_json_matches",
        "double_equivalent_matches", "cpp_runner_errors", "real_mismatches")}, indent=1))
    return 1 if (errors or mismatches) else 0


if __name__ == "__main__":
    raise SystemExit(main())

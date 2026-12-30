#!/usr/bin/env python3
"""Deterministic parity check for the p16 agent-15 FAM runtime slice.

Verifies:
  1. The p08 dossier/model/probe artifacts match their pinned SHA-256 hashes.
  2. The committed generated catalog (`src/gameplay/fam_skill_runtime_data.inc`)
     and vector file (`tests/vectors/p16_agent15_fam_vectors.json`) are
     byte-identical to `tools/gameplay/p16_agent15_fam_catalog.py` output.
  3. All 136 p08 test vectors pass through the p08 Python reference model
     (`tools/gameplay/fam_runtime_model.py`), executed with the canonical
     vector runner in `tools/gameplay/fam_recovery_probe.py`.
  4. With `--cpp-exe <path>`, the compiled C++ FAM runtime test executable
     passes and reports `p08 vectors total=136 passed=136 groups=14`.

Stdlib only; exits non-zero on any mismatch.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

SCHEMA = "dgps4.fam-runtime-recovered.v1"
DOSSIER_REL = Path("analysis/gameplay/fam_runtime_recovered.json")
MODEL_REL = Path("tools/gameplay/fam_runtime_model.py")
PROBE_REL = Path("tools/gameplay/fam_recovery_probe.py")
CATALOG_TOOL_REL = Path("tools/gameplay/p16_agent15_fam_catalog.py")
VECTORS_REL = Path("tests/vectors/p16_agent15_fam_vectors.json")
DATA_INC_REL = Path("src/gameplay/fam_skill_runtime_data.inc")

PINNED = {
    DOSSIER_REL: (
        136636,
        "eeeb9a50d289a86eb28467c1acb44d281eb4408c0d12c4510178395845afe8da",
    ),
    MODEL_REL: (
        21087,
        "be985f23071a3879119b6982264244a1595c03b8be3ff11c04a39a1a4cfffaef",
    ),
    PROBE_REL: (
        94044,
        "88acfc75a5628a276e6249e69a14ee17280651184ffe32fdcc005c7cc171a323",
    ),
    VECTORS_REL: (
        28631,
        "1f54e6cd7da042034db0c0a34021cd24f2919a8e91e212807eb9d13f8088c7e8",
    ),
    DATA_INC_REL: (
        23692,
        "c0923c7dde1913fda684481033d6b5114c4d380e53068bc11559a622f961c5b3",
    ),
}

EXPECTED_GROUPS = [
    "eligibility",
    "weight_scaling",
    "combine_categories",
    "compare_op",
    "cutin_evaluate",
    "table_level_evaluate",
    "weighted_pick",
    "gauge",
    "blessing",
    "blessed_alcohol",
    "cost_scaler",
    "change_cost",
    "reroll_cost",
    "selector",
]
EXPECTED_GROUP_COUNTS = {
    "eligibility": 13,
    "weight_scaling": 10,
    "combine_categories": 23,
    "compare_op": 28,
    "cutin_evaluate": 5,
    "table_level_evaluate": 5,
    "weighted_pick": 7,
    "gauge": 6,
    "blessing": 8,
    "blessed_alcohol": 4,
    "cost_scaler": 9,
    "change_cost": 5,
    "reroll_cost": 6,
    "selector": 7,
}
EXPECTED_TOTAL = 136


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load module {name} from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="repository root (default: script's repo)",
    )
    parser.add_argument(
        "--cpp-exe",
        type=Path,
        default=None,
        help="optional compiled dg_fam_runtime_tests executable to run",
    )
    args = parser.parse_args()

    repo = args.repo.resolve()
    failures: list[str] = []

    # 1. Pinned input/generated artifact hashes.
    for rel, (expected_bytes, expected_sha) in PINNED.items():
        path = repo / rel
        if not path.is_file():
            failures.append(f"missing {rel.as_posix()}")
            continue
        data = path.read_bytes()
        actual_sha = sha256_hex(data)
        if len(data) != expected_bytes or actual_sha != expected_sha:
            failures.append(
                f"{rel.as_posix()}: bytes={len(data)} sha256={actual_sha} "
                f"expected bytes={expected_bytes} sha256={expected_sha}"
            )
    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        return 1

    # 2. Generated catalog/vector outputs must match the deterministic tool.
    catalog = subprocess.run(
        [sys.executable, str(repo / CATALOG_TOOL_REL)],
        cwd=str(repo),
        capture_output=True,
        text=True,
    )
    if catalog.returncode != 0:
        failures.append(
            "p16_agent15_fam_catalog.py check failed: "
            + (catalog.stderr.strip() or catalog.stdout.strip())
        )
    else:
        for line in catalog.stdout.splitlines():
            if line.startswith("ok ") or line.startswith("catalog:"):
                print(line)

    # 3. Execute all vectors through the p08 reference model via the canonical
    #    probe vector runner.
    recovered = json.loads(
        (repo / DOSSIER_REL).read_text(encoding="utf-8")
    )
    if recovered.get("schema") != SCHEMA:
        failures.append(
            f"dossier schema {recovered.get('schema')!r} != {SCHEMA!r}"
        )
    vectors_doc = json.loads(
        (repo / VECTORS_REL).read_text(encoding="utf-8")
    )
    test_vectors = recovered.get("test_vectors", {})
    if vectors_doc.get("test_vectors") != test_vectors:
        failures.append("committed vector payload differs from dossier")
    if list(test_vectors.keys()) != EXPECTED_GROUPS:
        failures.append(
            f"vector groups {list(test_vectors.keys())} != {EXPECTED_GROUPS}"
        )
    for group in EXPECTED_GROUPS:
        count = len(test_vectors.get(group, []))
        if count != EXPECTED_GROUP_COUNTS[group]:
            failures.append(
                f"group {group} count {count} != {EXPECTED_GROUP_COUNTS[group]}"
            )
    total = sum(len(test_vectors.get(g, [])) for g in EXPECTED_GROUPS)
    if total != EXPECTED_TOTAL:
        failures.append(f"vector total {total} != {EXPECTED_TOTAL}")

    model = load_module("p16_fam_runtime_model", repo / MODEL_REL)
    probe = load_module("p16_fam_recovery_probe", repo / PROBE_REL)
    probe.CHECKS.clear()
    summary = probe.verify_test_vectors(recovered, model)
    probe_failures = [c for c in probe.CHECKS if not c["ok"]]
    for check in probe_failures:
        failures.append(
            f"python model {check['id']}: actual={check['actual']!r} "
            f"expected={check['expected']!r}"
        )
    if (
        summary["total"] != EXPECTED_TOTAL
        or summary["passed"] != EXPECTED_TOTAL
        or summary["groups"] != len(EXPECTED_GROUPS)
    ):
        failures.append(f"python model summary mismatch: {summary}")
    else:
        print(
            f"ok python-model vectors={summary['passed']}/{summary['total']} "
            f"groups={summary['groups']} failed={summary['failed']}"
        )

    # 4. Optional compiled C++ test binary (same vectors through the C++ port).
    if args.cpp_exe is not None:
        cpp_exe = args.cpp_exe
        if not cpp_exe.is_file():
            failures.append(f"missing cpp test executable: {cpp_exe}")
        else:
            proc = subprocess.run(
                [str(cpp_exe), "--filter=fam.skill_runtime"],
                cwd=str(repo),
                capture_output=True,
                text=True,
            )
            output = proc.stdout + proc.stderr
            marker = "p08 vectors total=136 passed=136 groups=14"
            if proc.returncode != 0 or marker not in output:
                failures.append(
                    f"cpp test failed exit={proc.returncode}: "
                    + " | ".join(output.splitlines()[-8:])
                )
            else:
                match = re.search(
                    r"\[==========\] (\d+) test\(s\) run, (\d+) failed",
                    output,
                )
                if match is None or match.group(2) != "0":
                    failures.append("cpp test summary missing or reported failures")
                else:
                    print(
                        f"ok cpp-runtime vectors=136/136 groups=14 "
                        f"tests={match.group(1)} failed=0 "
                        f"exe={cpp_exe.as_posix()}"
                    )

    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        return 1
    print(
        "parity ok: p16 agent-15 FAM runtime matches p08 reference model "
        f"({EXPECTED_TOTAL}/{EXPECTED_TOTAL} vectors, "
        f"{len(EXPECTED_GROUPS)} groups)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

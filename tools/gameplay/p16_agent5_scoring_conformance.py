#!/usr/bin/env python3
"""p16 agent-5: independent conformance driver for the recovered scoring runtime.

This tool is verification-only (owner p16 slice 5).  It does not modify or
import the C++ scoring runtime.  It:

  1. audits the committed p07 vector corpus (`analysis/gameplay/scoring_vectors.json`)
     for schema, coverage, canonical hash, runner/unit counts and strict JSON;
  2. optionally re-derives every expected output through the committed Python
     reference model (`--self-reference`, imports tools/gameplay/p07_vectors.py);
  3. executes an external C++ conformance harness (built from
     `tests/gameplay/p16_agent5_scoring_conformance.cpp`, which links dg_scoring
     and calls `dg::gameplay::scoring::run_scoring_vector`) or replays a
     previously captured JSONL transcript, then compares every actual output to
     the expected output with strict JSON semantics (bool != int, exact dict
     keys/list order, numeric compare with documented float tolerance);
  4. optionally evaluates supplemental edge-case vectors produced by the
     independent oracle (`--extra-vectors`) through the same harness;
  5. reports per-unit and per-runner pass counts and exact JSON-path diffs for
     every mismatch.

Usage:
  python tools/gameplay/p16_agent5_scoring_conformance.py --audit-corpus
  python tools/gameplay/p16_agent5_scoring_conformance.py --self-reference
  python tools/gameplay/p16_agent5_scoring_conformance.py --harness <exe>
  python tools/gameplay/p16_agent5_scoring_conformance.py --input-jsonl <file>
  python tools/gameplay/p16_agent5_scoring_conformance.py --harness <exe> \
      --extra-vectors analysis/gameplay/p16_agent5_extra_vectors.json

Exit codes: 0 = all checks pass, 1 = mismatch/audit failure, 2 = usage/IO error.
Pure stdlib; no network calls.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_VECTORS = REPO_ROOT / "analysis" / "gameplay" / "scoring_vectors.json"
DEFAULT_EXTRA = REPO_ROOT / "analysis" / "gameplay" / "p16_agent5_extra_vectors.json"
DEFAULT_MODEL = REPO_ROOT / "tools" / "gameplay" / "p07_scoring_model.py"

EXPECTED_SCHEMA = "dgps4.p07.scoring-vectors.v1"
EXPECTED_TASK = "p07"
EXPECTED_TOTAL = 414
EXPECTED_RUNNERS = 60
EXPECTED_UNITS = [f"H{i}" for i in range(1, 11)] + [f"U{i:02d}" for i in range(1, 21)]
EXPECTED_BY_UNIT = {
    "H1": 8, "H2": 26, "H3": 28, "H4": 7, "H5": 5, "H6": 13, "H7": 21,
    "H8": 14, "H9": 32, "H10": 14, "U01": 8, "U02": 26, "U03": 28, "U04": 8,
    "U05": 5, "U06": 18, "U07": 2, "U08": 21, "U09": 13, "U10": 32, "U11": 3,
    "U12": 10, "U13": 1, "U14": 14, "U15": 109, "U16": 39, "U17": 8, "U18": 10,
    "U19": 70, "U20": 1,
}
# SHA-256 over the canonical JSON encoding produced by _canonical_bytes().
# p86 refresh: analysis/gameplay/scoring_vectors.json at b6fd9a2/p86 carries the
# agent-10 B_LP_START resolution (H5/U05 resolved) and is still 414 vectors / 60
# runners / 30 units; only the canonical bytes/sha pins changed.
EXPECTED_CANONICAL_SHA256 = "41d5367e1d377d84856471f3e3e852f343ca1a84544c23cb2328dba36b3bdd36"
EXPECTED_CANONICAL_BYTES = 164377
ID_RE = re.compile(r"^[A-Za-z0-9_]+$")


class StrictJsonError(ValueError):
    pass


def canonical_bytes(obj: Any) -> bytes:
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def _reject_constant(token: str) -> Any:
    raise StrictJsonError(f"non-standard JSON constant {token!r}")


def strict_loads(text: str) -> Any:
    return json.loads(text, parse_constant=_reject_constant)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Corpus audit
# ---------------------------------------------------------------------------

def audit_corpus(path: Path, verbose: bool = True) -> Tuple[List[str], Dict[str, Any]]:
    errors: List[str] = []
    info: Dict[str, Any] = {"path": str(path.relative_to(REPO_ROOT)) if path.is_relative_to(REPO_ROOT) else str(path)}
    if not path.exists():
        return [f"vectors file missing: {path}"], info
    raw_bytes = path.read_bytes()
    info["disk_bytes"] = len(raw_bytes)
    info["disk_sha256"] = hashlib.sha256(raw_bytes).hexdigest()
    try:
        doc = strict_loads(raw_bytes.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return [f"vectors JSON invalid: {type(exc).__name__}: {exc}"], info
    if not isinstance(doc, dict):
        return ["vectors root is not an object"], info
    if doc.get("schema") != EXPECTED_SCHEMA:
        errors.append(f"schema mismatch: {doc.get('schema')!r}")
    if doc.get("task") != EXPECTED_TASK:
        errors.append(f"task mismatch: {doc.get('task')!r}")
    model_sha_actual = sha256_file(DEFAULT_MODEL) if DEFAULT_MODEL.exists() else ""
    info["model_sha256"] = doc.get("model_sha256")
    info["model_sha256_actual"] = model_sha_actual
    if doc.get("model_sha256") != model_sha_actual:
        errors.append("model_sha256 does not match tools/gameplay/p07_scoring_model.py")
    canon = canonical_bytes(doc)
    info["canonical_bytes"] = len(canon)
    info["canonical_sha256"] = hashlib.sha256(canon).hexdigest()
    if len(canon) != EXPECTED_CANONICAL_BYTES:
        errors.append(f"canonical byte count {len(canon)} != {EXPECTED_CANONICAL_BYTES}")
    if info["canonical_sha256"] != EXPECTED_CANONICAL_SHA256:
        errors.append(
            f"canonical sha256 {info['canonical_sha256']} != {EXPECTED_CANONICAL_SHA256}"
        )
    vectors = doc.get("vectors")
    if not isinstance(vectors, list):
        return errors + ["vectors not a list"], info
    info["total"] = len(vectors)
    if len(vectors) != EXPECTED_TOTAL:
        errors.append(f"vector count {len(vectors)} != {EXPECTED_TOTAL}")

    seen: Dict[str, Dict[str, Any]] = {}
    by_unit: Dict[str, int] = {}
    by_runner: Dict[str, int] = {}
    schema_errors = 0
    for index, vec in enumerate(vectors):
        if not isinstance(vec, dict):
            errors.append(f"vector[{index}] is not an object")
            continue
        cid = vec.get("id")
        if not isinstance(cid, str) or not ID_RE.match(cid or ""):
            errors.append(f"vector[{index}] invalid id {cid!r}")
            schema_errors += 1
            continue
        if cid in seen:
            errors.append(f"duplicate vector id {cid}")
        seen[cid] = vec
        units = vec.get("units")
        if not isinstance(units, list) or not units or not all(isinstance(u, str) for u in units):
            errors.append(f"{cid}: invalid units {units!r}")
            schema_errors += 1
            units = []
        for unit in units:
            if unit not in EXPECTED_UNITS:
                errors.append(f"{cid}: unknown unit {unit!r}")
            by_unit[unit] = by_unit.get(unit, 0) + 1
        runner = vec.get("runner")
        if not isinstance(runner, str) or not runner:
            errors.append(f"{cid}: invalid runner {runner!r}")
            schema_errors += 1
        else:
            by_runner[runner] = by_runner.get(runner, 0) + 1
        if not isinstance(vec.get("inputs"), dict):
            errors.append(f"{cid}: inputs is not an object")
            schema_errors += 1
        if "expected" not in vec:
            errors.append(f"{cid}: missing expected")
            schema_errors += 1
        # strict canonical JSON round-trip for expected values
        try:
            canonical_bytes(vec.get("expected"))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{cid}: expected not strict JSON: {exc}")
            schema_errors += 1

    info["unique_ids"] = len(seen)
    info["runners"] = len(by_runner)
    info["units"] = len(by_unit)
    info["schema_errors"] = schema_errors
    if len(by_runner) != EXPECTED_RUNNERS:
        errors.append(f"distinct runner count {len(by_runner)} != {EXPECTED_RUNNERS}")
    missing_units = [u for u in EXPECTED_UNITS if by_unit.get(u, 0) == 0]
    if missing_units:
        errors.append(f"units without vectors: {missing_units}")
    for unit, count in EXPECTED_BY_UNIT.items():
        if by_unit.get(unit, 0) != count:
            errors.append(f"unit {unit} count {by_unit.get(unit, 0)} != {count}")
    summary = doc.get("summary") or {}
    if summary.get("total") != len(vectors):
        errors.append(f"summary.total {summary.get('total')!r} != {len(vectors)}")
    expected_by_unit = dict(sorted(by_unit.items()))
    if summary.get("by_unit") != expected_by_unit:
        errors.append("summary.by_unit mismatch")
    info["by_runner"] = dict(sorted(by_runner.items()))
    info["by_unit"] = expected_by_unit
    info["ok"] = not errors
    if verbose:
        print(f"[audit] {info['path']} bytes={info['disk_bytes']} canonical_bytes={info['canonical_bytes']}")
        print(f"[audit] canonical_sha256={info['canonical_sha256']}")
        print(f"[audit] vectors={len(vectors)} unique_ids={len(seen)} runners={len(by_runner)} units={len(by_unit)}")
        print(f"[audit] model_sha256={model_sha_actual}")
        if errors:
            for err in errors[:40]:
                print(f"[audit][FAIL] {err}")
            if len(errors) > 40:
                print(f"[audit][FAIL] ... +{len(errors) - 40} more")
        else:
            print("[audit] PASS schema/counts/coverage/canonical-hash/model-sha")
    return errors, info


# ---------------------------------------------------------------------------
# Reference self-check (optional; recomputes expected through p07_vectors)
# ---------------------------------------------------------------------------

def self_reference(vectors_path: Path, verbose: bool = True) -> Tuple[List[str], Dict[str, Any]]:
    errors: List[str] = []
    info: Dict[str, Any] = {"checked": 0, "passed": 0, "failed": 0}
    try:
        tools_dir = str(REPO_ROOT / "tools" / "gameplay")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        import p07_vectors as pv  # type: ignore  # noqa: PLC0415
    except Exception as exc:  # noqa: BLE001
        return [f"cannot import p07_vectors: {type(exc).__name__}: {exc}"], info
    doc = strict_loads(vectors_path.read_text(encoding="utf-8"))
    stored = {v["id"]: v for v in doc["vectors"]}
    for case in pv.CASES:
        cid = case["id"]
        info["checked"] += 1
        vec = stored.get(cid)
        if vec is None:
            errors.append(f"{cid}: missing from vectors file")
            info["failed"] += 1
            continue
        runner = pv.RUNNERS.get(case["runner"])
        if runner is None:
            errors.append(f"{cid}: no Python runner {case['runner']}")
            info["failed"] += 1
            continue
        try:
            actual = strict_loads(json.dumps(runner(case["inputs"]), ensure_ascii=False, sort_keys=True))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{cid}: Python reference raised {type(exc).__name__}: {exc}")
            info["failed"] += 1
            continue
        diffs: List[str] = []
        compare_json(vec.get("expected"), actual, "$", diffs, float_rel_tol=0.0)
        if diffs:
            errors.append(f"{cid}: reference mismatch: {diffs[0]}")
            info["failed"] += 1
        else:
            info["passed"] += 1
    info["ok"] = not errors
    if verbose:
        print(f"[reference] checked={info['checked']} passed={info['passed']} failed={info['failed']}")
        for err in errors[:20]:
            print(f"[reference][FAIL] {err}")
        if info["ok"]:
            print("[reference] PASS p07 model reproduces all stored expected outputs")
    return errors, info


# ---------------------------------------------------------------------------
# Strict semantic JSON comparison
# ---------------------------------------------------------------------------

def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _type_name(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        return "str"
    if isinstance(value, list):
        return "list"
    if isinstance(value, dict):
        return "dict"
    return type(value).__name__


def compare_json(
    expected: Any,
    actual: Any,
    path: str,
    diffs: List[str],
    float_rel_tol: float = 0.0,
    float_abs_tol: float = 0.0,
    limit: int = 12,
) -> None:
    if len(diffs) >= limit:
        return
    if isinstance(expected, bool) or isinstance(actual, bool):
        if type(expected) is not type(actual) or expected != actual:
            diffs.append(f"{path}: expected {expected!r} ({_type_name(expected)}) got {actual!r} ({_type_name(actual)})")
        return
    if expected is None or actual is None:
        if expected is not actual:
            diffs.append(f"{path}: expected {expected!r} got {actual!r}")
        return
    if _is_number(expected) and _is_number(actual):
        exp_f = float(expected)
        act_f = float(actual)
        if exp_f == act_f:
            return
        if float_rel_tol > 0.0 or float_abs_tol > 0.0:
            delta = abs(exp_f - act_f)
            tol = max(float_abs_tol, float_rel_tol * max(abs(exp_f), abs(act_f)))
            if delta <= tol:
                return
        diffs.append(f"{path}: expected {expected!r} got {actual!r}")
        return
    if _is_number(expected) != _is_number(actual):
        diffs.append(
            f"{path}: type expected {_type_name(expected)} ({expected!r}) got {_type_name(actual)} ({actual!r})"
        )
        return
    if isinstance(expected, str):
        if not isinstance(actual, str) or expected != actual:
            diffs.append(f"{path}: expected {expected!r} got {actual!r}")
        return
    if isinstance(expected, list):
        if not isinstance(actual, list):
            diffs.append(f"{path}: expected list got {_type_name(actual)}")
            return
        if len(expected) != len(actual):
            diffs.append(f"{path}: list length expected {len(expected)} got {len(actual)}")
        for i in range(min(len(expected), len(actual))):
            compare_json(expected[i], actual[i], f"{path}[{i}]", diffs, float_rel_tol, float_abs_tol, limit)
        return
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            diffs.append(f"{path}: expected dict got {_type_name(actual)}")
            return
        exp_keys = set(expected)
        act_keys = set(actual)
        missing = sorted(exp_keys - act_keys)
        extra = sorted(act_keys - exp_keys)
        if missing:
            diffs.append(f"{path}: missing keys {missing}")
        if extra:
            diffs.append(f"{path}: unexpected keys {extra}")
        for key in sorted(exp_keys & act_keys):
            compare_json(expected[key], actual[key], f"{path}.{key}", diffs, float_rel_tol, float_abs_tol, limit)
        return
    if expected != actual:
        diffs.append(f"{path}: expected {expected!r} got {actual!r}")


# ---------------------------------------------------------------------------
# Harness execution / replay
# ---------------------------------------------------------------------------

def run_harness(
    harness: Path,
    vectors_path: Path,
    extra_vectors: Optional[Path],
    timeout_s: int,
    verbose: bool = True,
) -> Tuple[Optional[List[Dict[str, Any]]], List[str], str]:
    errors: List[str] = []
    if not harness.exists():
        return None, [f"harness executable missing: {harness}"], ""
    cmd = [str(harness), "--vectors", str(vectors_path)]
    if extra_vectors is not None and extra_vectors.exists():
        cmd += ["--extra-vectors", str(extra_vectors)]
    if verbose:
        print(f"[harness] exec: {' '.join(cmd)}")
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", timeout=timeout_s, check=False
        )
    except subprocess.TimeoutExpired:
        return None, [f"harness timed out after {timeout_s}s"], ""
    stderr = proc.stderr or ""
    stdout = proc.stdout or ""
    if verbose and stderr.strip():
        print("[harness][stderr] " + stderr.strip()[:2000])
    records: List[Dict[str, Any]] = []
    parse_errors = 0
    for lineno, line in enumerate(stdout.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        if not line.startswith("{"):
            parse_errors += 1
            if parse_errors <= 5:
                errors.append(f"harness stdout line {lineno} not JSON: {line[:120]!r}")
            continue
        try:
            rec = strict_loads(line)
        except Exception as exc:  # noqa: BLE001
            parse_errors += 1
            if parse_errors <= 5:
                errors.append(f"harness stdout line {lineno} invalid JSON: {exc}")
            continue
        if not isinstance(rec, dict) or "id" not in rec:
            parse_errors += 1
            if parse_errors <= 5:
                errors.append(f"harness stdout line {lineno} missing id")
            continue
        records.append(rec)
    if verbose:
        print(f"[harness] exit={proc.returncode} records={len(records)} parse_errors={parse_errors}")
    if proc.returncode != 0:
        errors.append(f"harness exited with code {proc.returncode}")
    return records, errors, stdout


def load_jsonl(path: Path) -> Tuple[List[Dict[str, Any]], List[str]]:
    errors: List[str] = []
    records: List[Dict[str, Any]] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = strict_loads(line)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{path.name}:{lineno} invalid JSON: {exc}")
            continue
        if not isinstance(rec, dict) or "id" not in rec:
            errors.append(f"{path.name}:{lineno} missing id")
            continue
        records.append(rec)
    return records, errors


def evaluate(
    expected_vectors: List[Dict[str, Any]],
    records: List[Dict[str, Any]],
    units_of: Dict[str, List[str]],
    float_rel_tol: float,
    float_abs_tol: float,
    max_report: int,
    label: str,
    verbose: bool = True,
) -> Tuple[List[str], Dict[str, Any]]:
    errors: List[str] = []
    by_id: Dict[str, Dict[str, Any]] = {}
    dupes = 0
    for rec in records:
        rid = rec.get("id")
        if rid in by_id:
            dupes += 1
        by_id[str(rid)] = rec
    expected_ids = {v["id"] for v in expected_vectors}
    missing_ids = sorted(expected_ids - set(by_id))
    extra_ids = sorted(set(by_id) - expected_ids)
    if dupes:
        errors.append(f"{label}: duplicate output records {dupes}")
    if missing_ids:
        errors.append(f"{label}: missing outputs for {len(missing_ids)} vectors: {missing_ids[:8]}")
    if extra_ids:
        errors.append(f"{label}: unexpected output ids: {extra_ids[:8]}")
    passed = 0
    failed = 0
    exact_numeric_near = 0
    runner_stats: Dict[str, Dict[str, int]] = {}
    unit_stats: Dict[str, Dict[str, int]] = {u: {"passed": 0, "failed": 0} for u in EXPECTED_UNITS}
    mismatches: List[Dict[str, Any]] = []
    for vec in expected_vectors:
        cid = vec["id"]
        runner = vec.get("runner", "?")
        stats = runner_stats.setdefault(runner, {"passed": 0, "failed": 0})
        rec = by_id.get(cid)
        if rec is None:
            failed += 1
            stats["failed"] += 1
            for unit in units_of.get(cid, []):
                unit_stats.setdefault(unit, {"passed": 0, "failed": 0})["failed"] += 1
            continue
        if "error" in rec:
            failed += 1
            stats["failed"] += 1
            for unit in units_of.get(cid, []):
                unit_stats.setdefault(unit, {"passed": 0, "failed": 0})["failed"] += 1
            if len(mismatches) < max_report:
                mismatches.append({"id": cid, "runner": runner, "error": rec.get("error")})
            continue
        if "output" not in rec:
            failed += 1
            stats["failed"] += 1
            for unit in units_of.get(cid, []):
                unit_stats.setdefault(unit, {"passed": 0, "failed": 0})["failed"] += 1
            if len(mismatches) < max_report:
                mismatches.append({"id": cid, "runner": runner, "error": "record has no output"})
            continue
        actual = rec["output"]
        diffs: List[str] = []
        compare_json(vec["expected"], actual, "$", diffs, float_rel_tol, float_abs_tol)
        # detect exact-float near misses (within float32 rounding) for reporting
        if diffs:
            near: List[str] = []
            compare_json(vec["expected"], actual, "$", near, 1e-6, 1e-9, limit=4)
            if not near:
                exact_numeric_near += 1
        if diffs:
            failed += 1
            stats["failed"] += 1
            for unit in units_of.get(cid, []):
                unit_stats.setdefault(unit, {"passed": 0, "failed": 0})["failed"] += 1
            if len(mismatches) < max_report:
                mismatches.append({
                    "id": cid, "runner": runner,
                    "units": units_of.get(cid, []),
                    "diffs": diffs[:8],
                    "expected_preview": json.dumps(vec["expected"], ensure_ascii=False, sort_keys=True)[:400],
                    "actual_preview": json.dumps(actual, ensure_ascii=False, sort_keys=True)[:400],
                })
        else:
            passed += 1
            stats["passed"] += 1
            for unit in units_of.get(cid, []):
                unit_stats.setdefault(unit, {"passed": 0, "failed": 0})["passed"] += 1
    total = len(expected_vectors)
    info = {
        "label": label,
        "total": total,
        "passed": passed,
        "failed": failed,
        "missing": len(missing_ids),
        "extra": len(extra_ids),
        "float_near_miss_within_1e-6": exact_numeric_near,
        "runners": dict(sorted(runner_stats.items())),
        "units": dict(sorted(unit_stats.items())),
        "mismatches": mismatches,
        "ok": failed == 0 and not missing_ids and not extra_ids and dupes == 0,
    }
    if not info["ok"] and not errors:
        errors.append(f"{label}: {failed}/{total} vectors failed conformance")
    if verbose:
        print(f"[compare:{label}] total={total} passed={passed} failed={failed} "
              f"missing={len(missing_ids)} extra={len(extra_ids)} "
              f"float_near_miss={exact_numeric_near}")
        if mismatches:
            print(f"[compare:{label}] mismatches (first {len(mismatches)}):")
            for mm in mismatches:
                if "error" in mm:
                    print(f"  - {mm['id']} [{mm['runner']}] ERROR: {mm['error']}")
                else:
                    print(f"  - {mm['id']} [{mm['runner']}] {mm['units']}")
                    for diff in mm["diffs"]:
                        print(f"      {diff}")
        # print units with failures
        failed_units = [u for u, st in info["units"].items() if st["failed"]]
        if failed_units:
            print(f"[compare:{label}] failed units: " +
                  ", ".join(f"{u}={info['units'][u]['failed']}" for u in failed_units))
        failed_runners = [r for r, st in info["runners"].items() if st["failed"]]
        if failed_runners:
            print(f"[compare:{label}] failed runners: " +
                  ", ".join(f"{r}={info['runners'][r]['failed']}" for r in failed_runners[:30]))
        if info["ok"]:
            print(f"[compare:{label}] PASS {passed}/{total} exact expected conformance")
    return errors, info


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--vectors", type=Path, default=DEFAULT_VECTORS)
    parser.add_argument("--extra-vectors", type=Path, default=None)
    parser.add_argument("--harness", type=Path, default=None,
                        help="path to dg_p16_agent5_scoring_conformance executable")
    parser.add_argument("--input-jsonl", type=Path, default=None,
                        help="replay captured harness JSONL instead of executing")
    parser.add_argument("--audit-corpus", action="store_true")
    parser.add_argument("--self-reference", action="store_true")
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--jsonl-out", type=Path, default=None)
    parser.add_argument("--max-report", type=int, default=25)
    parser.add_argument("--float-rel-tol", type=float, default=0.0)
    parser.add_argument("--float-abs-tol", type=float, default=0.0)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    verbose = not args.quiet
    report: Dict[str, Any] = {"tool": "p16_agent5_scoring_conformance"}
    all_errors: List[str] = []
    exit_code = 0

    do_audit = args.audit_corpus or not (args.self_reference or args.harness or args.input_jsonl)
    if do_audit:
        errs, info = audit_corpus(args.vectors, verbose)
        report["audit"] = info
        all_errors += errs
    if args.self_reference:
        errs, info = self_reference(args.vectors, verbose)
        report["self_reference"] = info
        all_errors += errs

    run_records: Optional[List[Dict[str, Any]]] = None
    raw_stdout = ""
    if args.input_jsonl is not None:
        run_records, read_errors = load_jsonl(args.input_jsonl)
        all_errors += read_errors
        if verbose:
            print(f"[replay] {args.input_jsonl}: records={len(run_records)}")
    elif args.harness is not None:
        run_records, run_errors, raw_stdout = run_harness(
            args.harness, args.vectors, args.extra_vectors, args.timeout, verbose
        )
        all_errors += run_errors
        if args.jsonl_out is not None and raw_stdout:
            args.jsonl_out.parent.mkdir(parents=True, exist_ok=True)
            args.jsonl_out.write_text(raw_stdout, encoding="utf-8")
            if verbose:
                print(f"[harness] saved JSONL transcript {args.jsonl_out} bytes={len(raw_stdout.encode('utf-8'))}")

    if run_records is not None:
        doc = strict_loads(args.vectors.read_text(encoding="utf-8"))
        vectors = doc["vectors"]
        units_of = {v["id"]: v["units"] for v in vectors}
        extra_ids: set = set()
        extra_vectors: List[Dict[str, Any]] = []
        if args.extra_vectors is not None and args.extra_vectors.exists():
            extra_doc = strict_loads(args.extra_vectors.read_text(encoding="utf-8"))
            extra_vectors = extra_doc.get("vectors", extra_doc if isinstance(extra_doc, list) else [])
            extra_units: Dict[str, List[str]] = {}
            for vec in extra_vectors:
                extra_ids.add(vec["id"])
                extra_units[vec["id"]] = vec.get("units", ["EXTRA"])
            main_records = [r for r in run_records if str(r.get("id")) not in extra_ids]
            extra_records = [r for r in run_records if str(r.get("id")) in extra_ids]
        else:
            main_records = run_records
            extra_records = []
        errs, info = evaluate(
            vectors, main_records, units_of,
            args.float_rel_tol, args.float_abs_tol, args.max_report, "p07_414", verbose
        )
        report["conformance"] = info
        all_errors += errs
        if extra_vectors:
            meta = strict_loads(args.extra_vectors.read_text(encoding="utf-8"))
            units_meta: Dict[str, List[str]] = {}
            for vec in extra_vectors:
                units_meta[vec["id"]] = vec.get("units", ["EXTRA"])
            errs, info_x = evaluate(
                extra_vectors, extra_records, units_meta,
                args.float_rel_tol, args.float_abs_tol, args.max_report, "extra", verbose
            )
            info_x["meta"] = meta.get("meta", {})
            report["extra"] = info_x
            all_errors += errs

    report["errors"] = all_errors
    report["ok"] = not all_errors
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        if verbose:
            print(f"[report] wrote {args.json_out}")
    if not report["ok"]:
        exit_code = 1
        if verbose:
            print(f"[result] FAIL errors={len(all_errors)}")
            for err in all_errors[:10]:
                print(f"[result][FAIL] {err}")
            if len(all_errors) > 10:
                print(f"[result][FAIL] ... +{len(all_errors) - 10} more")
    elif verbose:
        print("[result] PASS")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

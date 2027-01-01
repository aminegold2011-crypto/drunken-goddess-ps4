#!/usr/bin/env python3
"""p16 agent-53: standalone runtime conformance for CountUnlockedSpecialDrinks.

Closes the 15 ``count_unlocked_special_drinks`` vectors that
``tools/gameplay/p16_agent29_search_conformance.py`` reports as
``skipped_no_api``. Those vectors were captured by full-body Unicorn emulation
of the shipping executable's ``CountUnlockedSpecialDrinks`` (``0x144dcdac0``)
in ``analysis/rev/p16_agent29_search_vectors.json``. This driver translates
them into the thin JSONL wire format read by
``tests/gameplay/p16_agent53_count_drinks_conformance.cpp``, calls the
recovered ``native_count_unique_special_drinks`` function in
``src/gameplay/search_collection.h`` and performs a strict 15/15 differential
compare against the observed exe results.

Translation notes (mirroring the native object layout exercised by agent-29's
probe):
  * a null entry pointer is sent as a null wire entry (``present=false``);
  * byte ``[obj+0x30]`` bIsEnabled (default 1) -> ``enabled`` (nonzero true);
  * dword ``[obj+0x34]`` DrinkID low half -> ``drink_id``;
  * dword ``[obj+0x38]`` id_hi is intentionally omitted: the native TSet key is
    a copy of the low dword at ``[obj+0x34]`` only, and NativeDrinkElement
    exposes that 32-bit key as ``drink_id``;
  * byte ``[obj+0x48]`` bIsSpecial (default 1) -> ``is_special``;
  * byte ``[obj+0x49]`` bDrawOnlyByTransform (default 0) -> ``draw_only_by_transform``.

No other agent-29 files are modified; this is a new ``p16_agent53_*`` slice.

Examples:
  python tools/gameplay/p16_agent53_count_drinks_conformance.py --audit-only
  python tools/gameplay/p16_agent53_count_drinks_conformance.py \\
      --harness build/p16_agent53/p16_agent53_count_drinks_conformance.exe
  python tools/gameplay/p16_agent53_count_drinks_conformance.py --compile \\
      --src-root <worktree> --build-dir <out-dir> --json-out <result.json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_REL = Path("analysis/rev/p16_agent29_search_vectors.json")
PROBE_REL = Path("tools/rev/p16_agent29_search_probe.py")
HARNESS_CPP_REL = Path("tests/gameplay/p16_agent53_count_drinks_conformance.cpp")

# Pins from the agent-29 real-exe artifacts (unchanged on owner head).
VECTORS_SHA256 = "695b97e92e0dc97d9ec84b71c35cbe2a1a11a29163f7aa6a90ac37abb3807b0a"
PROBE_SHA256 = "fdf0ca2b2a7fe5c50d7d6e900e4e0c913128d62a198a6ccbd18b2077dfceb589"

TARGET_GROUP = "count_unlocked_special_drinks"
TARGET_FUNCTION_VA = "0x144dcdac0"
EXPECTED_VECTOR_COUNT = 15
EXPECTED_SOURCE_TOTAL = 88
EXPECTED_IDS = (
    "count_01_empty_array",
    "count_02_all_null_entries",
    "count_03_single_special",
    "count_04_duplicate_same_key",
    "count_05_distinct_three",
    "count_06_duplicate_mixed_order",
    "count_07_disabled_excluded",
    "count_08_non_special_excluded",
    "count_09_draw_only_excluded",
    "count_10_nonzero_byte_values",
    "count_11_key_uses_low_dword_only",
    "count_12_null_interleaved",
    "count_13_zero_and_max_dword_keys",
    "count_14_four_special_drinks",
    "count_15_draw_only_zero_and_hi_bits",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _int(value) -> int:
    if value is None:
        return 0
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        return int(value, 0)
    raise TypeError(f"unsupported int value: {value!r}")


def _byte_nonzero(entry: dict, key: str, default: int) -> bool:
    return (_int(entry.get(key, default)) & 0xFF) != 0


def load_vectors(repo_root: Path = REPO_ROOT) -> dict:
    return json.loads((repo_root / VECTORS_REL).read_text(encoding="utf-8"))


def audit_provenance(repo_root: Path = REPO_ROOT) -> dict:
    failures: list[str] = []
    vectors_path = repo_root / VECTORS_REL
    probe_path = repo_root / PROBE_REL
    if not vectors_path.exists():
        return {"ok": False, "failures": ["missing vector file: " + str(vectors_path)]}
    if not probe_path.exists():
        failures.append("missing probe script: " + str(probe_path))
    vec_sha = sha256_file(vectors_path)
    probe_sha = sha256_file(probe_path) if probe_path.exists() else None
    if vec_sha != VECTORS_SHA256:
        failures.append(f"vector sha256 {vec_sha} != pinned {VECTORS_SHA256}")
    if probe_path.exists() and probe_sha != PROBE_SHA256:
        failures.append(f"probe sha256 {probe_sha} != pinned {PROBE_SHA256}")
    doc = load_vectors(repo_root)
    if doc.get("schema") != "p16_agent29_search_vectors_v1":
        failures.append(f"unexpected schema {doc.get('schema')!r}")
    if doc.get("task") != "p16" or doc.get("agent") != 29:
        failures.append("task/agent mismatch")
    summary = doc.get("summary", {})
    if summary.get("total_vectors") != EXPECTED_SOURCE_TOTAL:
        failures.append(
            f"total_vectors {summary.get('total_vectors')} != {EXPECTED_SOURCE_TOTAL}")
    if summary.get("vectors_passed") != EXPECTED_SOURCE_TOTAL or \
            summary.get("all_vectors_passed") is not True:
        failures.append("not all agent-29 probe vectors passed")
    counts = summary.get("vector_counts", {})
    if counts.get(TARGET_GROUP) != EXPECTED_VECTOR_COUNT:
        failures.append(
            f"{TARGET_GROUP} count {counts.get(TARGET_GROUP)} != {EXPECTED_VECTOR_COUNT}")
    vectors = doc.get("vectors", [])
    if len(vectors) != EXPECTED_SOURCE_TOTAL:
        failures.append(f"len(vectors) {len(vectors)} != {EXPECTED_SOURCE_TOTAL}")
    target = [v for v in vectors if v.get("group") == TARGET_GROUP]
    if len(target) != EXPECTED_VECTOR_COUNT:
        failures.append(f"selected target vectors {len(target)} != {EXPECTED_VECTOR_COUNT}")
    ids = tuple(v.get("id") for v in target)
    if ids != EXPECTED_IDS:
        failures.append("target vector ids/order differ from the pinned 15-vector set")
    for v in target:
        vid = v.get("id")
        if v.get("passed") is not True:
            failures.append(f"vector {vid} passed={v.get('passed')}")
        if v.get("function_va") != TARGET_FUNCTION_VA:
            failures.append(f"vector {vid} function_va={v.get('function_va')!r}")
        obs = v.get("observed", {})
        if obs.get("emulation_ok") is not True:
            failures.append(f"vector {vid} emulation_ok={obs.get('emulation_ok')}")
        expected = v.get("expected", {})
        if "return_eax" not in expected:
            failures.append(f"vector {vid} missing expected.return_eax")
        inputs = v.get("inputs", {})
        entries = inputs.get("entries")
        if not isinstance(entries, list):
            failures.append(f"vector {vid} inputs.entries is not a list")
        elif "array_count" in inputs and _int(inputs["array_count"]) != len(entries):
            failures.append(f"vector {vid} array_count != len(entries)")
    return {
        "ok": not failures,
        "failures": failures,
        "vectors_sha256": vec_sha,
        "probe_sha256": probe_sha,
        "stats": {
            "source_total_vectors": summary.get("total_vectors"),
            "source_vectors_passed": summary.get("vectors_passed"),
            "target_vectors": len(target),
            "non_target_vectors": len(vectors) - len(target),
        },
    }


def selected_count_vectors(document: dict) -> list[dict]:
    return [v for v in document.get("vectors", []) if v.get("group") == TARGET_GROUP]


def translate_vector(vector: dict) -> tuple[dict, dict]:
    """Translate one agent-29 count vector into a harness wire request."""
    vid = vector["id"]
    group = vector["group"]
    if group != TARGET_GROUP:
        raise ValueError(f"unexpected vector group: {group}")
    inputs = vector["inputs"]
    raw_entries = inputs.get("entries", [])
    wire_entries: list[dict | None] = []
    has_id_hi = False
    for entry in raw_entries:
        if entry is None:
            wire_entries.append(None)
            continue
        if not isinstance(entry, dict):
            raise ValueError(f"{vid}: entry must be null or object")
        if _int(entry.get("id_hi", 0)) != 0:
            has_id_hi = True
        id_lo = _int(entry.get("id_lo", 0)) & 0xFFFFFFFF
        wire_entries.append({
            "present": True,
            "drink_id": id_lo,
            "enabled": _byte_nonzero(entry, "enabled", 1),
            "is_special": _byte_nonzero(entry, "special", 1),
            "draw_only_by_transform": _byte_nonzero(entry, "draw_only", 0),
        })
    array_count = _int(inputs.get("array_count", len(wire_entries)))
    request = {
        "id": vid,
        "group": TARGET_GROUP,
        "inputs": {
            "array_count": array_count,
            "entries": wire_entries,
        },
    }
    expected = _int(vector["expected"]["return_eax"])
    meta = {
        "id": vid,
        "group": group,
        "expected_key": "return_eax",
        "expected": expected,
        "description": vector.get("description", ""),
        "array_count": array_count,
        "has_id_hi": has_id_hi,
        "null_entries": sum(1 for entry in wire_entries if entry is None),
    }
    return request, meta


def build_requests(document: dict) -> tuple[list[dict], list[dict], int]:
    vectors = document.get("vectors", [])
    requests: list[dict] = []
    metas: list[dict] = []
    for vector in vectors:
        if vector.get("group") != TARGET_GROUP:
            continue
        req, meta = translate_vector(vector)
        requests.append(req)
        metas.append(meta)
    non_target = len(vectors) - len(requests)
    return requests, metas, non_target


def evaluate_transcript(lines: list[str], metas: list[dict]) -> dict:
    outputs: dict[str, dict] = {}
    parse_errors: list[str] = []
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except Exception as exc:  # noqa: BLE001
            parse_errors.append(f"line {index}: {exc}")
            continue
        rid = record.get("id")
        if not isinstance(rid, str):
            parse_errors.append(f"line {index}: missing id")
            continue
        if rid in outputs:
            parse_errors.append(f"line {index}: duplicate id {rid}")
            continue
        outputs[rid] = record
    results: list[dict] = []
    matched = 0
    unexpected = 0
    known_request_ids = {m["id"] for m in metas}
    for meta in metas:
        rid = meta["id"]
        record = outputs.get(rid)
        if record is None:
            results.append({**meta, "status": "unexpected", "reason": "missing_output"})
            unexpected += 1
            continue
        if "error" in record:
            results.append({**meta, "status": "unexpected",
                            "reason": f"harness_error: {record['error']}"})
            unexpected += 1
            continue
        output = record.get("output")
        if not isinstance(output, dict) or meta["expected_key"] not in output:
            results.append({**meta, "status": "unexpected", "reason": "missing_return_field"})
            unexpected += 1
            continue
        actual = _int(output[meta["expected_key"]])
        if actual == meta["expected"]:
            matched += 1
            results.append({**meta, "status": "matched", "actual": actual})
        else:
            unexpected += 1
            results.append({**meta, "status": "unexpected", "actual": actual,
                            "reason": "return_value_mismatch"})
    for rid in sorted(set(outputs) - known_request_ids):
        parse_errors.append(f"unexpected output id: {rid}")
    return {
        "compared": len(metas),
        "matched": matched,
        "unexpected": unexpected,
        "parse_errors": parse_errors,
        "results": results,
        "ok": unexpected == 0 and not parse_errors and matched == len(metas),
    }


def run_harness(harness: Path, requests: list[dict]) -> list[str]:
    payload = "".join(json.dumps(req, ensure_ascii=False, separators=(",", ":")) + "\n"
                      for req in requests)
    proc = subprocess.run([str(harness)], input=payload, capture_output=True, text=True,
                          encoding="utf-8")
    if proc.returncode != 0:
        raise RuntimeError(f"harness exited {proc.returncode}: {proc.stderr.strip()}")
    return proc.stdout.splitlines()


def compile_harness(src_root: Path, out_dir: Path, cxx: str | None = None) -> Path:
    src_root = src_root.resolve()
    header = src_root / "src" / "gameplay" / "search_collection.h"
    if not header.exists() or "native_count_unique_special_drinks" not in header.read_text(
            encoding="utf-8", errors="replace"):
        raise RuntimeError(
            f"native_count_unique_special_drinks API absent in {header}; compile against "
            "a worktree that contains the recovered count helper (owner head / agent-46)")
    harness_cpp = REPO_ROOT / HARNESS_CPP_REL
    if not harness_cpp.exists():
        raise RuntimeError(f"missing harness source: {harness_cpp}")
    compiler = cxx or os.environ.get("CXX") or shutil.which("g++") or shutil.which("clang++")
    if not compiler:
        raise RuntimeError("no C++ compiler found (set CXX or install g++/clang++)")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / ("p16_agent53_count_drinks_conformance" +
                          (".exe" if os.name == "nt" else ""))
    cmd = [
        compiler, "-std=c++17", "-O2", "-I", str(src_root / "src"),
        str(harness_cpp),
        str(src_root / "src" / "gameplay" / "search_collection.cpp"),
        str(src_root / "src" / "gameplay" / "data" / "json.cpp"),
        "-o", str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    if proc.returncode != 0:
        raise RuntimeError("compile failed:\n" + " ".join(cmd) + "\n" + proc.stderr)
    return out_path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vectors", default=str(REPO_ROOT / VECTORS_REL))
    ap.add_argument("--harness", default=None)
    ap.add_argument("--compile", action="store_true")
    ap.add_argument("--src-root", default=str(REPO_ROOT))
    ap.add_argument("--build-dir", default=None)
    ap.add_argument("--cxx", default=None)
    ap.add_argument("--audit-only", action="store_true")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    repo_root = REPO_ROOT
    audit = audit_provenance(repo_root)
    print(f"[provenance] ok={audit['ok']} vectors_sha256={audit.get('vectors_sha256')} "
          f"probe_sha256={audit.get('probe_sha256')}")
    if audit["stats"]:
        st = audit["stats"]
        print(f"[provenance] source_vectors={st['source_total_vectors']} "
              f"passed={st['source_vectors_passed']} target={TARGET_GROUP} "
              f"selected={st['target_vectors']} non_target={st['non_target_vectors']}")
    for failure in audit["failures"]:
        print(f"[provenance][FAIL] {failure}")
    if not audit["ok"]:
        return 1
    if args.audit_only:
        return 0

    document = json.loads(Path(args.vectors).read_text(encoding="utf-8"))
    requests, metas, non_target = build_requests(document)
    print(f"[translate] selected={len(requests)} non_target_skipped={non_target}")
    harness_path = Path(args.harness) if args.harness else None
    if args.compile:
        build_dir = Path(args.build_dir) if args.build_dir else Path(
            tempfile.mkdtemp(prefix="p16_agent53_"))
        try:
            harness_path = compile_harness(Path(args.src_root), build_dir, args.cxx)
        except RuntimeError as exc:
            print(f"[compile][FAIL] {exc}")
            return 2
        print(f"[compile] {harness_path}")
    if harness_path is None:
        print("[compare][FAIL] --harness or --compile is required")
        return 2
    if not harness_path.exists():
        print(f"[compare][FAIL] harness not found: {harness_path}")
        return 2
    lines = run_harness(harness_path, requests)
    evaluation = evaluate_transcript(lines, metas)
    summary = {
        "source_total_vectors": len(document.get("vectors", [])),
        "selected_vectors": len(metas),
        "compared": evaluation["compared"],
        "matched": evaluation["matched"],
        "unexpected": evaluation["unexpected"],
        "parse_errors": evaluation["parse_errors"],
        "ok": evaluation["ok"],
    }
    if not args.quiet:
        print(f"[compare] compared={summary['compared']} matched={summary['matched']} "
              f"unexpected={summary['unexpected']} "
              f"parse_errors={len(summary['parse_errors'])}")
        for result in evaluation["results"]:
            if result["status"] == "unexpected":
                print(f"  [unexpected] {result['id']}: expected={result['expected']} "
                      f"actual={result.get('actual')} reason={result['reason']}")
        for err in summary["parse_errors"]:
            print(f"  [parse-error] {err}")
    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps({
            "provenance": audit,
            "summary": summary,
            "results": evaluation["results"],
        }, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        if not args.quiet:
            print(f"[json] {out_path}")
    if not evaluation["ok"]:
        print("[result] FAIL")
        return 1
    print(f"[result] PASS ({evaluation['matched']}/{len(metas)} count vectors exact)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

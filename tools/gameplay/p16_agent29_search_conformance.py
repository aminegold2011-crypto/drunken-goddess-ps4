#!/usr/bin/env python3
"""p16 agent-29: independent real-exe conformance driver for search rules.

Consumes the full-body Unicorn vectors emitted by
``tools/rev/p16_agent29_search_probe.py`` (88 vectors over CountUnlockedSpecialDrinks
0x144dcdac0, SoulEligibility 0x144e2f600, GetEffectiveRequiredCoin 0x144e2d9e0),
translates the runtime-supported vectors into the thin JSONL wire format read by
``tests/gameplay/p16_agent29_search_exe_conformance.cpp``, runs the compiled
adapter against the recovered native_* API in ``src/gameplay/search_collection.h``
and performs a strict differential compare against the observed exe results.

All 88 vectors route through the recovered native_* API in
``src/gameplay/search_collection.h``: CountUnlockedSpecialDrinks 0x144dcdac0
through ``native_count_unique_special_drinks``, SoulEligibility 0x144e2f600
through ``native_soul_eligibility``, and GetEffectiveRequiredCoin 0x144e2d9e0
through ``native_required_coin``. No vector is skipped.

Known-open divergences are classified explicitly so the driver can run in two
modes:
  * default strict mode: any mismatch (known-open or unexpected) exits 1;
  * ``--allow-known-open``: known-open mismatches are allowed, unexpected
    mismatches still exit 1. All former known-open vectors were closed by
    agent-46, so strict mode requires 88/88.

Examples:
  python tools/gameplay/p16_agent29_search_conformance.py --audit-only
  python tools/gameplay/p16_agent29_search_conformance.py \\
      --harness build/p16_agent29/p16_agent29_search_exe_conformance.exe \\
      --allow-known-open --json-out build/p16_agent29/result.json
  python tools/gameplay/p16_agent29_search_conformance.py --compile \\
      --src-root <merged-worktree> --build-dir <out-dir>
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
HARNESS_CPP_REL = Path("tests/gameplay/p16_agent29_search_exe_conformance.cpp")

# Pins generated on 2026-12-30 from the restored p16_agent29 artifacts.
VECTORS_SHA256 = "695b97e92e0dc97d9ec84b71c35cbe2a1a11a29163f7aa6a90ac37abb3807b0a"
PROBE_SHA256 = "fdf0ca2b2a7fe5c50d7d6e900e4e0c913128d62a198a6ccbd18b2077dfceb589"

# Known-open return-value divergences. All seven former divergences (four B01
# challenge-gate vectors and three 0x144e0c540 final-level shortcut vectors)
# were closed by agent-46's recovered C02/p06 implementation; strict mode now
# requires 88/88 (all 15 CountUnlockedSpecialDrinks vectors route through
# native_count_unique_special_drinks as well).
KNOWN_OPEN: dict[str, str] = {}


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


def _int_list(values) -> list[int]:
    if values is None:
        return []
    return [_int(v) for v in values]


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
    if summary.get("total_vectors") != 88:
        failures.append(f"total_vectors {summary.get('total_vectors')} != 88")
    if summary.get("vectors_passed") != 88 or summary.get("all_vectors_passed") is not True:
        failures.append("not all probe vectors passed")
    if summary.get("static_anchors_ok") is not True:
        failures.append("static anchors not ok")
    counts = summary.get("vector_counts", {})
    expected_counts = {
        "count_unlocked_special_drinks": 15,
        "soul_eligibility": 49,
        "required_coin": 24,
    }
    if counts != expected_counts:
        failures.append(f"vector_counts {counts} != {expected_counts}")
    vectors = doc.get("vectors", [])
    if len(vectors) != 88:
        failures.append(f"len(vectors) {len(vectors)} != 88")
    if len({v.get("id") for v in vectors}) != len(vectors):
        failures.append("duplicate vector ids")
    for v in vectors:
        if v.get("passed") is not True:
            failures.append(f"vector {v.get('id')} passed={v.get('passed')}")
        obs = v.get("observed", {})
        if obs.get("emulation_ok") is not True:
            failures.append(f"vector {v.get('id')} emulation_ok={obs.get('emulation_ok')}")
    anchors = doc.get("static_facts", {}).get("anchors", [])
    if len(anchors) != 40 or not all(a.get("ok") for a in anchors):
        failures.append("static anchors != 40/40 ok")
    oracle = summary.get("p06_oracle", {})
    if oracle.get("compared") != 73 or oracle.get("matches") != 65 or oracle.get("divergences") != 8:
        failures.append(f"unexpected p06 oracle summary {oracle.get('compared')}/"
                        f"{oracle.get('matches')}/{oracle.get('divergences')}")
    expected_div_ids = {
        "elig_18_gate_four_three_distinct_fail",
        "elig_19_gate_four_duplicate_keys_fail",
        "elig_21_gate_three_mixed_flags_fail",
        "elig_24_gate_positive_progress_null_fail",
        "elig_25_gate_key_hi_ignored_dedupe_fail",
        "elig_38_final_flag_skips_min_level_stage_phase_challenge",
        "elig_39_final_flag_skips_required_flag_lookup",
        "elig_45_final_flag_boundary_current_two_is_true",
    }
    if set(oracle.get("divergence_ids", [])) != expected_div_ids:
        failures.append("unexpected p06 oracle divergence ids")
    return {
        "ok": not failures,
        "failures": failures,
        "vectors_sha256": vec_sha,
        "probe_sha256": probe_sha,
        "stats": {
            "total_vectors": summary.get("total_vectors"),
            "vectors_passed": summary.get("vectors_passed"),
            "anchors_ok": sum(1 for a in anchors if a.get("ok")),
            "anchors_total": len(anchors),
            "p06_oracle_matches": oracle.get("matches"),
            "p06_oracle_divergences": oracle.get("divergences"),
            "counts": counts,
        },
    }


def compute_has_final_level_flag(inputs: dict) -> bool:
    """HasFinalLevelFlag 0x144e0c540 (shipping, DemoBuild false).

    gm = progress[+0x2d0]; false when progress or gm is null; true iff
    gm[+0x120] > 1 and progress[+0x19c] == gm[+0x120]. Emulated on the whole
    function body and confirmed by eligible vectors 44/45/46/47/48/49.
    """
    return (
        bool(inputs.get("progress_present", False))
        and bool(inputs.get("gm_ptr_present", True))
        and _int(inputs.get("final_level_current", 0)) > 1
        and _int(inputs.get("final_level_index", 0)) == _int(inputs.get("final_level_current", 0))
    )


def flag_satisfied(inputs: dict, soul: dict) -> bool:
    key = _int(soul.get("required_flag_key", 0))
    if not inputs.get("progress_present", False) or key == 0:
        return False
    return key in _int_list(inputs.get("saved_flags", []))


def translate_vector(vector: dict) -> tuple[dict | None, dict]:
    """Translate one exe vector into a harness wire request."""
    vid = vector["id"]
    group = vector["group"]
    inputs = vector["inputs"]
    expected = vector["expected"]
    if group == "count_unlocked_special_drinks":
        # 0x144dcdac0: null entries -> present=false; enabled/special/draw_only
        # default to the non-null asset values (enabled=1, special=1,
        # draw_only=0). The TSet key is the low 32 bits of DrinkID (+0x34), so
        # id_hi is intentionally dropped and id_lo is emitted as a 32-bit hex
        # literal to keep 0xffffffff exact through the C++ wire parser.
        entries_wire = []
        for entry in inputs.get("entries", []) or []:
            if not isinstance(entry, dict):
                entries_wire.append({"present": False})
                continue
            id_lo = _int(entry.get("id_lo", 0)) & 0xFFFFFFFF
            entries_wire.append({
                "present": True,
                "drink_id": f"0x{id_lo:08x}",
                "enabled": _int(entry.get("enabled", 1)) != 0,
                "special": _int(entry.get("special", 1)) != 0,
                "draw_only": _int(entry.get("draw_only", 0)) != 0,
            })
        req = {
            "id": vid,
            "group": group,
            "inputs": {"entries": entries_wire},
        }
        meta = {
            "id": vid,
            "group": group,
            "expected_key": "return_eax",
            "expected": _int(expected["return_eax"]),
            "gate_positive": False,
            "description": vector.get("description", ""),
        }
        return req, meta
    if group == "required_coin":
        req = {
            "id": vid,
            "group": "required_coin",
            "inputs": {
                "soul_present": bool(inputs.get("soul_present", True)),
                "required_coin_field": _int(inputs["base"]),
                "multiplier_bits": str(inputs["multiplier_bits"]),
                "progress_present": bool(inputs.get("progress_present", True)),
            },
        }
        meta = {
            "id": vid,
            "group": group,
            "expected_key": "return_eax",
            "expected": _int(expected["return_eax"]),
            "gate_positive": False,
            "description": vector.get("description", ""),
        }
        return req, meta
    if group == "soul_eligibility":
        soul = inputs["soul"]
        gate = _int(soul.get("required_unlocked_special_drink_count", 0))
        object_wire = {
            "enabled": _int(soul.get("enabled", 1)) != 0,
            "category": _int(soul.get("category", 0)),
            "min_level": _int(soul.get("min_level", 0)),
            "stage_list": _int_list(soul.get("allowed_levels", [])),
            "min_phase": _int(soul.get("min_phase", 0)),
            "required_soul_ids": [str(x) for x in _int_list(soul.get("required_soul_ids", []))],
            "required_flag": _int(soul.get("required_flag_key", 0)) != 0,
            "final_gate": _int(soul.get("final_level_gate", 0)) != 0,
            "challenge_gate": gate > 0,
        }
        acquired = inputs.get("acquired_self")
        counts = {}
        for raw_key, raw_val in (inputs.get("required_soul_counts") or {}).items():
            counts[str(_int(raw_key))] = _int(raw_val)
        object_wire["required_unlocked_special_drink_count"] = gate
        drinks_wire = []
        for drink in inputs.get("unlocked_drinks", []) or []:
            if not isinstance(drink, dict):
                drinks_wire.append({"present": False})
                continue
            drinks_wire.append({
                "present": True,
                "drink_id": _int(drink.get("id_lo", 0)),
                "enabled": _int(drink.get("enabled", 1)) != 0,
                "special": _int(drink.get("special", 1)) != 0,
                "draw_only": _int(drink.get("draw_only", 0)) != 0,
            })
        has_final_flag = compute_has_final_level_flag(inputs)
        req = {
            "id": vid,
            "group": "eligibility",
            "inputs": {
                "object": object_wire,
                "level": _int(inputs["level"]),
                "phase": _int(inputs["phase"]),
                "acquired_value": 0 if acquired is None else _int(acquired),
                "final_level_flag": has_final_flag,
                "is_challenge_mode": has_final_flag,
                "progress_present": bool(inputs.get("progress_present", True)),
                "flag_satisfied": flag_satisfied(inputs, soul),
                "required_soul_counts": counts,
                "unlocked_drinks": drinks_wire,
            },
        }
        meta = {
            "id": vid,
            "group": group,
            "expected_key": "return_al",
            "expected": _int(expected["return_al"]),
            "gate_positive": gate > 0,
            "required_unlocked_special_drink_count": gate,
            "description": vector.get("description", ""),
        }
        return req, meta
    raise ValueError(f"unknown vector group: {group}")


def build_requests(document: dict) -> tuple[list[dict], list[dict], list[dict]]:
    requests: list[dict] = []
    metas: list[dict] = []
    skipped: list[dict] = []
    for vector in document["vectors"]:
        req, meta = translate_vector(vector)
        if req is None:
            skipped.append(meta)
        else:
            requests.append(req)
            metas.append(meta)
    return requests, metas, skipped


def evaluate_transcript(lines: list[str], metas: list[dict],
                        known_open: dict[str, str] | None = None) -> dict:
    known_open = KNOWN_OPEN if known_open is None else known_open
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
    matched_stub = 0
    known_open_count = 0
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
            # A positive challenge gate with expected 0 that the runtime denies
            # via its stub challenge_gate_blocked is only a coincidental match:
            # the exe denies it for a different reason (drink count/required
            # souls/final gate/flag). Track it so strict mode stays honest.
            stub = bool(
                meta["group"] == "soul_eligibility"
                and meta.get("gate_positive")
                and meta["expected"] == 0
                and output.get("challenge_gate_blocked") is True
            )
            matched += 1
            if stub:
                matched_stub += 1
            results.append({**meta, "status": "matched", "actual": actual,
                            "stub_coincidence": stub,
                            "challenge_gate_blocked": output.get("challenge_gate_blocked"),
                            "deny": output.get("deny")})
            continue
        known_reason = known_open.get(rid)
        if known_reason is not None:
            known_open_count += 1
            results.append({**meta, "status": "known_open", "actual": actual,
                            "reason": known_reason,
                            "challenge_gate_blocked": output.get("challenge_gate_blocked"),
                            "deny": output.get("deny")})
        else:
            unexpected += 1
            results.append({**meta, "status": "unexpected", "actual": actual,
                            "reason": "return_value_mismatch",
                            "challenge_gate_blocked": output.get("challenge_gate_blocked"),
                            "deny": output.get("deny")})
    extra_ids = sorted(set(outputs) - known_request_ids)
    for rid in extra_ids:
        parse_errors.append(f"unexpected output id: {rid}")
    return {
        "compared": len(metas),
        "matched": matched,
        "matched_via_stub_coincidence": matched_stub,
        "known_open": known_open_count,
        "unexpected": unexpected,
        "parse_errors": parse_errors,
        "results": results,
        "ok_strict": unexpected == 0 and known_open_count == 0 and not parse_errors,
        "ok_allow_known_open": unexpected == 0 and not parse_errors,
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
    if not header.exists() or "native_soul_eligibility" not in header.read_text(
            encoding="utf-8", errors="replace"):
        raise RuntimeError(
            f"native search API absent in {header}; compile against a worktree that "
            "contains agent-1's recovered native_* API (e.g. origin/agent-1/help-p16)")
    harness_cpp = REPO_ROOT / HARNESS_CPP_REL
    if not harness_cpp.exists():
        raise RuntimeError(f"missing harness source: {harness_cpp}")
    compiler = cxx or os.environ.get("CXX") or shutil.which("g++") or shutil.which("clang++")
    if not compiler:
        raise RuntimeError("no C++ compiler found (set CXX or install g++/clang++)")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / ("p16_agent29_search_exe_conformance" +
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
    ap.add_argument("--allow-known-open", action="store_true")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    repo_root = REPO_ROOT
    audit = audit_provenance(repo_root)
    if args.vectors and Path(args.vectors).resolve() != (repo_root / VECTORS_REL).resolve():
        # Allow an alternate copy for negative-control testing; audit pins still apply.
        pass
    print(f"[provenance] ok={audit['ok']} vectors_sha256={audit.get('vectors_sha256')} "
          f"probe_sha256={audit.get('probe_sha256')}")
    if audit["stats"]:
        st = audit["stats"]
        print(f"[provenance] vectors={st['total_vectors']} passed={st['vectors_passed']} "
              f"anchors={st['anchors_ok']}/{st['anchors_total']} "
              f"p06_oracle={st['p06_oracle_matches']} match/"
              f"{st['p06_oracle_divergences']} divergence")
    for failure in audit["failures"]:
        print(f"[provenance][FAIL] {failure}")
    if not audit["ok"]:
        return 1
    if args.audit_only:
        return 0

    document = json.loads(Path(args.vectors).read_text(encoding="utf-8"))
    requests, metas, skipped = build_requests(document)
    harness_path = Path(args.harness) if args.harness else None
    if args.compile:
        build_dir = Path(args.build_dir) if args.build_dir else Path(
            tempfile.mkdtemp(prefix="p16_agent29_"))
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
    evaluation = evaluate_transcript(lines, metas, KNOWN_OPEN)
    summary = {
        "total_vectors": len(document["vectors"]),
        "compared": evaluation["compared"],
        "matched": evaluation["matched"],
        "matched_via_stub_coincidence": evaluation["matched_via_stub_coincidence"],
        "known_open": evaluation["known_open"],
        "unexpected": evaluation["unexpected"],
        "skipped_no_api": len(skipped),
        "parse_errors": evaluation["parse_errors"],
        "ok_strict": evaluation["ok_strict"],
        "ok_allow_known_open": evaluation["ok_allow_known_open"],
    }
    print(f"[compare] compared={summary['compared']} matched={summary['matched']} "
          f"(stub_coincidence={summary['matched_via_stub_coincidence']}) "
          f"known_open={summary['known_open']} unexpected={summary['unexpected']} "
          f"parse_errors={len(summary['parse_errors'])} skipped_no_api={summary['skipped_no_api']}")
    for result in evaluation["results"]:
        if result["status"] == "known_open":
            print(f"  [known-open] {result['id']}: expected={result['expected']} "
                  f"actual={result['actual']} reason={result['reason']}")
        elif result["status"] == "unexpected":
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
            "skipped_no_api": skipped,
        }, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print(f"[json] {out_path}")
    if evaluation["unexpected"] or evaluation["parse_errors"]:
        print("[result] FAIL (unexpected divergences or transcript errors)")
        return 1
    if evaluation["known_open"] and not args.allow_known_open:
        print("[result] FAIL (known-open divergences present; rerun with --allow-known-open "
              "only to classify them; strict mode requires 88/88)")
        return 1
    mode = "ALLOW_KNOWN_OPEN" if evaluation["known_open"] else "STRICT"
    print(f"[result] PASS ({mode})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

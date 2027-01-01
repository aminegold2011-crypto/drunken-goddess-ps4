#!/usr/bin/env python3
"""fix12 helper agent-43: direct C++ scoring conformance against the original exe.

Context (P93-48 / P95-19, par03/p86 scoring conformance re-check):
  * ``reports/evidence/fix03/par03_probe43_fix03b.py`` emulates the original
    Shipping exe functions in Unicorn and compares them with the Python model
    ``tools/gameplay/p07_scoring_model.py`` (197/197 MATCH after fix03).
  * ``tools/gameplay/p16_agent5_scoring_conformance.py`` compares the shipped
    C++ scoring adapter (``gameplay/scoring_vector_runner``) with the Python
    model on the 476 committed vectors.
  * The missing link was a *direct* comparison of the shipped C++ adapter
    with the original exe bytes.  This tool closes that gap: it takes the
    Unicorn probe results produced by ``cpp_probe43.py`` (a copy of the
    fix03b probe that additionally records C++-runner-schema inputs for every
    dynamic case), runs every case through the C++ JSONL harness
    (``dg_p16_agent5_scoring_conformance``), normalizes the C++ outputs to the
    probe's exe-output shapes and compares case-by-case.  No exe bytes are
    stored or copied; only derived values/hashes are reported.

Usage:
  python tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py \
      --probe-results reports/evidence/fix12/agent43/cpp_probe43_results.json \
      --harness build/tests/gameplay/dg_p16_agent5_scoring_conformance.exe \
      --exe C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe \
      --out reports/evidence/fix12/agent43/cpp_vs_exe_conformance.json \
      --vectors-out reports/evidence/fix12/agent43/cpp_vs_exe_vectors.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

PINNED_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
PINNED_EXE_SIZE = 151393064

# Probe group -> C++ runner used for direct comparison (informational; the
# actual runner per case is recorded in the probe results).
GROUP_RUNNERS = {
    "effective_total_xp": "effective_total_xp",
    "effective_total_xp_thunk_0x144e0ad70": "thunk(get_difficulty,effective_total_xp)",
    "get_difficulty": "get_difficulty",
    "calc_level_for_xp": "calc_level_for_xp",
    "get_cumulative_xp_table": "cumulative_xp_table",
    "get_difficulty_preview": "get_difficulty_preview",
    "apply_level_row": "apply_level_row",
    "add_battle_xp": "add_battle_xp",
    "apply_coin_gained_multiplier": "apply_coin_gained_multiplier",
    "get_excess_alcohol": "get_excess_alcohol",
    "is_fam_overkill": "is_fam_overkill",
    "calc_victory_coin_reward": "calc_victory_coin_reward",
    "add_coin_helper": "add_coin",
    "set_coin_wrapper": "set_coin",
    "calc_drink_deck_bonus": "calc_drink_deck_bonus",
}

# Probe-side runner labels that differ from the C++ adapter's dispatch names.
RUNNER_ALIASES = {
    "get_cumulative_xp_table": "cumulative_xp_table",
}

XP_EVENT_CODES = {
    "effective_xp_changed": "0x158",
    "alcohol_max_changed": "(port:synthetic_alc_event)",
    "cached_alcohol_changed": "0xa0",
    "lp_changed": "0xc0",
    "level_changed": "0x148",
    "one_shot_flag_broadcast": "0xb0",
    "coin_changed_0x40": "0x40",
}

LEVEL_FIELD_MAP = [
    ("alcohol_max", "alcohol_max"),
    ("lp", "lp"),
    ("max_lp", "max_lp"),
    ("trick_count", "trick_count"),
    ("hand_limit", "hand_limit"),
    ("soul_capacity", "soul_capacity"),
    ("soul_variety", "soul_variety"),
    ("broadcast_flag", "broadcast_flag"),
    ("cached_1e8", "cached_alcohol"),
]

XP_STATE_FIELD_MAP = [
    ("total_xp", "total_xp"),
    ("level", "level"),
    ("lp", "lp"),
    ("max_lp", "max_lp"),
    ("alcohol_max", "alcohol_max"),
    ("trick_count", "trick_count"),
    ("hand_limit", "hand_limit"),
    ("soul_capacity", "soul_capacity"),
    ("soul_variety", "soul_variety"),
    ("run_alcohol_consumed", "run_alcohol_consumed"),
    ("broadcast_flag", "broadcast_flag"),
    ("cached_1e8", "cached_alcohol"),
]


class ConformanceError(RuntimeError):
    pass


def sanitize_json(value):
    """Encode non-finite floats as the strict-JSON strings the C++ runner reads."""
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isnan(value):
            return "nan"
        if math.isinf(value):
            return "inf" if value > 0 else "-inf"
        return value
    if isinstance(value, list):
        return [sanitize_json(v) for v in value]
    if isinstance(value, tuple):
        return [sanitize_json(v) for v in value]
    if isinstance(value, dict):
        return {str(k): sanitize_json(v) for k, v in value.items()}
    raise TypeError(f"unsupported JSON value type: {type(value).__name__}")


def strict_equal(a, b):
    """JSON equality that keeps bool distinct from int."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(strict_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return set(a) == set(b) and all(strict_equal(a[k], b[k]) for k in a)
    return a == b


def coin_sequence_from_events(events):
    out = []
    for ev in events:
        name, payload = ev[0], ev[1]
        if name == "coin_changed_0x40":
            out.append(["broadcast", "0x40", [int(payload[0]), int(payload[1])]])
        elif name == "one_shot_flag_broadcast":
            out.append(["broadcast", "0xb0", 1 if payload else 0])
        elif name == "COIN_ZERO":
            out.append(["stat", "COIN_ZERO", payload["value"]])
        elif name == "COIN_EARNED":
            out.append(["stat", "COIN_EARNED", payload["amount"]])
        else:
            out.append(["other", name, payload])
    return out


def level_canon_from_events(events):
    out = []
    for ev in events:
        name, payload = ev[0], ev[1]
        if name == "one_shot_flag_broadcast":
            out.append(["0xb0", 1 if payload else 0])
        elif name == "cached_alcohol_changed":
            out.append(["0xa0", payload[0], payload[1]])
        else:
            out.append([name, payload])
    return out


def xp_sequence_from_events(events):
    codes = [XP_EVENT_CODES.get(ev[0], ev[0]) for ev in events]
    return [c for c in codes if c != "(port:synthetic_alc_event)"]


def cpp_coin_canonical(out):
    state = out["state"]
    return {
        "coin": state["coin"],
        "flag": state["broadcast_flag"],
        "sequence": coin_sequence_from_events(out["events"]),
        "return": out["return"],
    }


def compare_group(group, exe, cpp):
    """Compare exe-emulated output with C++ output. Returns (ok, detail)."""
    if group in (
        "effective_total_xp",
        "get_difficulty",
        "calc_level_for_xp",
        "get_cumulative_xp_table",
        "get_difficulty_preview",
        "apply_coin_gained_multiplier",
        "get_excess_alcohol",
        "is_fam_overkill",
        "thunk_effective_total_xp",
    ):
        return strict_equal(exe, cpp), ""

    if group == "calc_victory_coin_reward":
        if not isinstance(cpp, dict) or "reward" not in cpp:
            return False, f"C++ output missing reward: {cpp!r}"
        return strict_equal(exe, cpp["reward"]), f"cpp_full={cpp!r}"

    if group == "calc_drink_deck_bonus":
        keys = ("sum_alcohol", "special_count", "same_alcohol_count", "bonus")
        if not isinstance(cpp, dict) or any(k not in cpp for k in keys):
            return False, f"C++ output missing deck keys: {cpp!r}"
        canon = [cpp[k] for k in keys]
        return strict_equal(exe, canon), ""

    if group == "apply_level_row":
        state = cpp["state"]
        diffs = []
        for exe_key, cpp_key in LEVEL_FIELD_MAP:
            # Older candidate adapters (pre-fix03) omit newer state fields such
            # as cached_alcohol; report that as a concrete mismatch instead of
            # crashing the whole comparison.
            cpp_val = state.get(cpp_key, "<missing>")
            if cpp_val == "<missing>" or not strict_equal(exe[exe_key], cpp_val):
                diffs.append(f"{exe_key}: exe={exe[exe_key]!r} cpp={cpp_val!r}")
        cpp_bcasts = level_canon_from_events(cpp["events"])
        if not strict_equal(exe["broadcast_canon"], cpp_bcasts):
            diffs.append(
                f"broadcast_canon: exe={exe['broadcast_canon']!r} cpp={cpp_bcasts!r}"
            )
        return not diffs, "; ".join(diffs)

    if group == "add_battle_xp":
        state = cpp["state"]
        result = cpp.get("result") or {}
        diffs = []
        for exe_key, cpp_key in XP_STATE_FIELD_MAP:
            cpp_val = state.get(cpp_key, "<missing>")
            if cpp_val == "<missing>" or not strict_equal(exe[exe_key], cpp_val):
                diffs.append(f"{exe_key}: exe={exe[exe_key]!r} cpp={cpp_val!r}")
        cpp_eff = result.get("effective_xp", "<missing>")
        if not strict_equal(exe["effective_xp"], cpp_eff):
            diffs.append(f"effective_xp: exe={exe['effective_xp']!r} cpp={cpp_eff!r}")
        cpp_seq = xp_sequence_from_events(cpp.get("events", []))
        if not strict_equal(exe["broadcast_seq"], cpp_seq):
            diffs.append(
                f"broadcast_seq: exe={exe['broadcast_seq']!r} cpp={cpp_seq!r}"
            )
        cpp_total = result.get("total_xp", "<missing>")
        if not strict_equal(exe["total_xp"], cpp_total):
            diffs.append(
                f"result.total_xp: exe={exe['total_xp']!r} cpp={cpp_total!r}"
            )
        cpp_level = result.get("level", "<missing>")
        if not strict_equal(exe["level"], cpp_level):
            diffs.append(
                f"result.level: exe={exe['level']!r} cpp={cpp_level!r}"
            )
        return not diffs, "; ".join(diffs)

    if group in ("add_coin_helper", "set_coin_wrapper"):
        canon = cpp_coin_canonical(cpp)
        diffs = []
        notes = []
        for key in ("coin", "flag", "sequence"):
            if not strict_equal(exe[key], canon[key]):
                diffs.append(f"{key}: exe={exe[key]!r} cpp={canon[key]!r}")
        if group == "add_coin_helper" and exe.get("early_return") is not None:
            if not strict_equal(exe["early_return"], canon["return"]):
                # Non-contractual rax value on the early-out path: the exe
                # leaves rax=min(cap, edx) before the non-negative clamp
                # (documented in the probe's return_value_mismatches).  The
                # coin/flag/sequence state contract is still compared strictly.
                notes.append(
                    f"register_residual: exe rax={exe['early_return']!r} "
                    f"cpp return={canon['return']!r}"
                )
        detail = "; ".join(diffs)
        if notes:
            detail = (detail + "; " if detail else "") + "; ".join(notes)
        return not diffs, detail

    raise ConformanceError(f"unknown probe group: {group}")


def build_direct_vectors(results):
    vectors = []
    meta = {}
    for idx, res in enumerate(results):
        runner = res.get("runner")
        if not runner or res.get("cin") is None:
            continue
        cid = f"{idx:03d}:{res['group']}:{res['name']}"
        runner = RUNNER_ALIASES.get(runner, runner)
        if runner == "thunk_effective_total_xp":
            cin = res["cin"]
            vec = {
                "id": cid + ":get_difficulty",
                "runner": "get_difficulty",
                "inputs": sanitize_json(
                    {
                        "state": {
                            "current_game_level": cin["current"],
                            "difficulty": cin["saved_byte"],
                        },
                        "rule": cin["rule"],
                    }
                ),
            }
            vectors.append(vec)
            meta[cid] = {
                "kind": "thunk",
                "stage1_id": vec["id"],
                "stage2_id": cid + ":effective_total_xp",
                "total": cin["total"],
                "rule": cin["rule"],
                "group": res["group"],
                "name": res["name"],
                "idx": idx,
            }
        else:
            vectors.append(
                {
                    "id": cid,
                    "runner": runner,
                    "inputs": sanitize_json(res["cin"]),
                }
            )
            meta[cid] = {"kind": "direct", "id": cid}
    return vectors, meta


def run_harness(harness_path, vectors):
    if not vectors:
        return {}
    with tempfile.TemporaryDirectory(prefix="dg43_cpp_exe_") as td:
        vec_path = Path(td) / "vectors.json"
        vec_path.write_text(
            json.dumps({"vectors": vectors}, ensure_ascii=True), encoding="utf-8"
        )
        proc = subprocess.run(
            [str(harness_path), "--vectors", str(vec_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    if proc.returncode != 0:
        raise ConformanceError(
            f"harness failed rc={proc.returncode}: {proc.stderr[:2000]}"
        )
    outputs = {}
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        cid = rec.get("id")
        if "error" in rec:
            outputs[cid] = {"__error__": rec["error"]}
        else:
            outputs[cid] = rec.get("output")
    return outputs


def evaluate(probe_doc, harness_path):
    results = probe_doc["results"]
    vectors, meta = build_direct_vectors(results)
    outputs = run_harness(harness_path, vectors)

    # Second pass for the composed effective-total-xp thunk cases.
    stage2_vectors = []
    for cid, m in meta.items():
        if m["kind"] != "thunk":
            continue
        d = outputs.get(m["stage1_id"])
        if isinstance(d, dict) and "__error__" in d:
            continue
        stage2_vectors.append(
            {
                "id": m["stage2_id"],
                "runner": "effective_total_xp",
                "inputs": sanitize_json(
                    {"total_xp": m["total"], "difficulty": d, "rule": m["rule"]}
                ),
            }
        )
    if stage2_vectors:
        outputs.update(run_harness(harness_path, stage2_vectors))

    rows = []
    reasons = Counter()
    register_residuals = []
    by_group = {}
    for idx, res in enumerate(results):
        group = res["group"]
        name = res["name"]
        runner = res.get("runner")
        if not runner or res.get("cin") is None:
            reasons["probe_static_not_cpp_runner"] += 1
            continue
        cid = f"{idx:03d}:{group}:{name}"
        m = meta[cid]
        if m["kind"] == "thunk":
            d = outputs.get(m["stage1_id"])
            cpp = outputs.get(m["stage2_id"])
            if isinstance(d, dict) and "__error__" in d:
                cpp = {"__stage1_error__": d}
            elif cpp is None:
                cpp = {"__stage2_missing__": True}
            ok, detail = compare_group("thunk_effective_total_xp", res["exe_emulated"], cpp)
            case_runner = "thunk(get_difficulty,effective_total_xp)"
            shown_cpp = {"difficulty": d, "effective_total_xp": cpp}
        else:
            cpp = outputs.get(cid)
            if isinstance(cpp, dict) and "__error__" in cpp:
                ok, detail = False, f"harness error: {cpp['__error__']}"
            else:
                ok, detail = compare_group(group, res["exe_emulated"], cpp)
            case_runner = runner
            shown_cpp = cpp
        status = "MATCH" if ok else "MISMATCH"
        register_residual = "register_residual:" in detail
        if register_residual:
            register_residuals.append(
                {"group": group, "name": name, "detail": detail}
            )
        if not ok:
            reasons[group] += 1
        g = by_group.setdefault(group, Counter())
        g[status] += 1
        rows.append(
            {
                "group": group,
                "name": name,
                "runner": case_runner,
                "vector_id": cid,
                "exe_emulated": res["exe_emulated"],
                "cpp_output": shown_cpp,
                "status": status,
                "detail": detail,
            }
        )
    summary = Counter(r["status"] for r in rows)
    return {
        "rows": rows,
        "summary": dict(summary),
        "by_group": {k: dict(v) for k, v in by_group.items()},
        "mismatch_reasons": dict(reasons),
        "register_residuals": register_residuals,
        "vector_count": len(vectors) + len(stage2_vectors),
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--probe-results", required=True)
    ap.add_argument("--harness", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--vectors-out", default="")
    ap.add_argument("--exe", default="")
    args = ap.parse_args(argv)

    probe_path = Path(args.probe_results)
    probe_doc = json.loads(probe_path.read_text(encoding="utf-8"))
    exe_sha = probe_doc.get("exe_sha256", "")
    if exe_sha != PINNED_EXE_SHA256:
        print(f"error: probe exe_sha256 mismatch: {exe_sha}", file=sys.stderr)
        return 2

    exe_check = {"sha256_from_probe": exe_sha}
    if args.exe:
        exe_path = Path(args.exe)
        if not exe_path.exists():
            print(f"error: exe not found: {exe_path}", file=sys.stderr)
            return 2
        actual_sha = sha256_file(exe_path)
        actual_size = exe_path.stat().st_size
        exe_check.update(
            {"path": str(exe_path), "sha256": actual_sha, "size": actual_size}
        )
        if actual_sha != PINNED_EXE_SHA256 or actual_size != PINNED_EXE_SIZE:
            print("error: original exe identity mismatch", file=sys.stderr)
            return 2

    harness_path = Path(args.harness)
    if not harness_path.exists():
        print(f"error: harness not found: {harness_path}", file=sys.stderr)
        return 2

    evaluation = evaluate(probe_doc, harness_path)
    if args.vectors_out:
        # Emit the exact stage-1 vector file fed to the harness (the composed
        # thunk stage-2 vectors depend on stage-1 C++ outputs; they are listed
        # in the results document, not pre-materialized here).
        vectors, _meta = build_direct_vectors(probe_doc["results"])
        Path(args.vectors_out).write_text(
            json.dumps({"vectors": vectors}, ensure_ascii=True, indent=1),
            encoding="utf-8",
        )

    doc = {
        "tool": "fix12_agent43_cpp_exe_scoring_conformance.py",
        "purpose": "direct shipped-C++ scoring adapter vs Unicorn-emulated original exe",
        "exe_check": exe_check,
        "probe_results_path": str(probe_path),
        "probe_results_sha256": sha256_file(probe_path),
        "harness_path": str(harness_path),
        "harness_sha256": sha256_file(harness_path),
        "probe_summary": probe_doc.get("summary"),
        "probe_groups": probe_doc.get("groups"),
        "summary": evaluation["summary"],
        "by_group": evaluation["by_group"],
        "mismatch_reasons": evaluation["mismatch_reasons"],
        "register_residuals": evaluation["register_residuals"],
        "vector_count": evaluation["vector_count"],
        "rows": evaluation["rows"],
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(doc, indent=1), encoding="utf-8")

    print("exe_check", json.dumps(exe_check))
    print("probe_summary", probe_doc.get("summary"))
    print("cpp_vs_exe_summary", evaluation["summary"],
          "vectors", evaluation["vector_count"])
    for g, c in evaluation["by_group"].items():
        print(" ", g, c)
    print("register_residuals", len(evaluation["register_residuals"]))
    for rr in evaluation["register_residuals"]:
        print("  ", rr["group"], "|", rr["name"], "|", rr["detail"])
    if evaluation["mismatch_reasons"]:
        print("MISMATCHES:")
        for r in evaluation["rows"]:
            if r["status"] != "MATCH":
                print(" ", r["group"], "|", r["name"])
                print("    exe:", json.dumps(r["exe_emulated"])[:300])
                print("    cpp:", json.dumps(r["cpp_output"])[:300])
                print("    detail:", r["detail"][:500])
    total = sum(evaluation["summary"].values())
    return 0 if evaluation["summary"].get("MISMATCH", 0) == 0 and total > 0 else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""fix03 / agent-27 H3: cross-check compiled C++ libdg_scoring against exe emulation.

Drives the fixed candidate's C++ JSON scoring vector runner (via the tiny driver
tools/rev/fix03_agent27_cpp_runner_driver.cpp linked against libdg_scoring.a and
libdg_gameplay_data.a) with:

  * every case from agent-27's extended exe-emulation differential
    (reports/evidence/fix03/agent27/extended_differential_*.json), comparing the
    C++ output against the ORIGINAL SHIPPING EXE's Unicorn-emulated result; and
  * every vector in the fixed candidate's analysis/gameplay/scoring_vectors.json
    (474 vectors), comparing the C++ output against committed expected values.

The comparison never edits expected values: exe-emulated values come from the
original executable at C:\\dgps4-cache\\original.  Results contain only derived
integers, sequences and delegate offsets (no original game bytes).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

MATCH = "MATCH"
MISMATCH = "MISMATCH"

MULT_LABEL_TO_JSON = {
    "posinf": "inf",
    "neginf": "-inf",
    "nan": "nan",
    "negzero": -0.0,
    "zero": 0.0,
    "neg2": -2.0,
    "neg_subnormal": -1e-45,
    "subnormal": 1e-45,
    "1.5": 1.5,
    "2": 2.0,
    "max_float": 3.4028234663852886e38,
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _rule_or_null(rule):
    return "null" if rule is None else rule


def _norm_delegate(name: str) -> str:
    low = name.lower()
    if "alcohol_max_changed" in low or "0x23c" in low:
        return "synthetic_0x23c"
    if "0xa0" in low or "cached" in low or "cache" in low or "1ec" in low:
        return "0xa0"
    if "0xb0" in low or "one_shot" in low or ("flag" in low):
        return "0xb0"
    if "0xc0" in low or "lp_changed" in low:
        return "0xc0"
    if "0x148" in low or "level_changed" in low:
        return "0x148"
    if "0x158" in low or "effective" in low:
        return "0x158"
    return name


def _norm_payload(delegate: str, payload):
    if delegate == "0xb0":
        if isinstance(payload, bool):
            return int(payload) & 0xFF
        if isinstance(payload, int):
            return payload & 0xFF
        if isinstance(payload, (tuple, list)) and payload:
            return int(payload[0]) & 0xFF
        if isinstance(payload, dict):
            for k in ("byte0", "value", "new", "flag"):
                if k in payload:
                    return int(payload[k]) & 0xFF
        return payload
    if delegate in ("0xa0", "0xc0", "0x148"):
        if isinstance(payload, (tuple, list)) and len(payload) >= 2:
            return [int(payload[0]), int(payload[1])]
        if isinstance(payload, dict):
            if "old" in payload and "new" in payload:
                return [int(payload["old"]), int(payload["new"])]
            if "dwords" in payload:
                return [int(x) for x in payload["dwords"][:2]]
        return payload
    if delegate == "0x158":
        if isinstance(payload, int):
            return [payload]
        if isinstance(payload, (tuple, list)) and payload:
            return [int(payload[0])]
        if isinstance(payload, dict) and "dwords" in payload:
            return [int(payload["dwords"][0])]
        return payload
    return payload


def norm_cpp_events(events):
    out = []
    for ev in events or []:
        if isinstance(ev, (list, tuple)) and len(ev) >= 2:
            name, payload = str(ev[0]), ev[1]
        elif isinstance(ev, (list, tuple)) and len(ev) == 1:
            name, payload = str(ev[0]), None
        elif isinstance(ev, dict):
            name = str(ev.get("name") or ev.get("event") or ev.get("type") or "")
            payload = ev.get("payload")
        else:
            name, payload = str(ev), None
        d = _norm_delegate(name)
        out.append({"delegate": d, "payload": _norm_payload(d, payload)})
    return out


def build_cases(ext_doc):
    cases = []
    for r in ext_doc["results"]:
        g, name, inp = r["group"], r["name"], r["inputs"]
        exp = r["exe_emulated"]
        if g == "effective_total_xp_ext":
            if "XPMultiplier" in inp:
                mult = MULT_LABEL_TO_JSON[inp["XPMultiplier"]]
                rule = {"modifiers": {"XPMultiplier": mult}}
            elif "rule_mult" in inp:
                mult = {"inf": "inf", "nan": "nan", "neginf": "-inf"}[inp["rule_mult"]]
                rule = {"modifiers": {"XPMultiplier": mult}}
            else:
                rule = "null"
            runner = "effective_total_xp"
            inputs = {"total_xp": inp["total_xp"], "difficulty": inp["difficulty"],
                      "rule": rule}
        elif g == "calc_level_for_xp_ext":
            runner = "calc_level_for_xp"
            inputs = {"xp": inp["xp"], "difficulty": inp["difficulty"],
                      "rule": _rule_or_null(inp["rule"])}
        elif g == "cumulative_ext":
            runner = "cumulative_xp_table"
            inputs = {"difficulty": inp["difficulty"],
                      "rule": _rule_or_null(inp["rule"])}
        elif g == "preview_ext":
            runner = "get_difficulty_preview"
            inputs = {"difficulty": inp["difficulty"], "state": inp["state"],
                      "rule": _rule_or_null(inp["rule"])}
        elif g == "get_difficulty_byte":
            runner = "get_difficulty"
            inputs = {"state": {"current_game_level": inp["cur"],
                                "difficulty": inp["saved"]},
                      "rule": {"0x120": inp["count"]}}
        elif g in ("apply_level_row_matrix", "apply_level_row_realcalc"):
            state = {
                "total_xp": 0, "level": 1, "coin": 300, "lp": 0, "max_lp": 0,
                "alcohol_max": inp["alcohol_in"], "trick_count": 0,
                "hand_limit": 0, "soul_capacity": 0, "soul_variety": 0,
                "difficulty": 0, "current_game_level": 1,
                "run_alcohol_consumed": 0, "broadcast_flag": inp["flag"],
                "cached_alcohol_flag": inp["f1ec"],
                "cached_alcohol": inp["cached_in"],
                "alcohol_max_base": inp["f240"],
            }
            runner = "apply_level_row"
            inputs = {"state": state, "row_index": inp["row"],
                      "rule": _rule_or_null(inp["rule"])}
        elif g == "calc_cached_alcohol_exe_truth":
            prog = inp.get("progress")
            runner = "calc_cached_alcohol"
            if inp["rule"] is None:
                # None means the default Rule (cap 99) except for the explicit
                # null-rule case; JSON null -> C++ default Rule, "null" -> null.
                rule_val = "null" if name == "rule_null" else None
            else:
                rule_val = inp["rule"]
            inputs = {
                "state": {"alcohol_max_base": inp["f240"],
                          "alcohol_max": inp["alcohol"]},
                "rule": rule_val,
                "progress_2b0": (prog or {}).get("f2b0", 0),
                "progress_248": (prog or {}).get("f248", 0),
            }
        elif g == "add_battle_xp_order":
            state = {
                "total_xp": inp["total"], "level": inp["level"],
                "coin": inp["coin"], "lp": inp["lp"], "max_lp": inp["max_lp"],
                "alcohol_max": inp["alc"], "trick_count": 0, "hand_limit": 0,
                "soul_capacity": 0, "soul_variety": 0,
                "difficulty": inp["saved_diff"],
                "current_game_level": inp["cur"],
                "run_alcohol_consumed": inp["run"],
                "broadcast_flag": inp["flag"],
                "cached_alcohol_flag": inp["f1ec"],
                "cached_alcohol": inp["f1e8"],
                "alcohol_max_base": inp["f240"],
            }
            runner = "add_battle_xp"
            inputs = {"state": state, "amount": inp["amount"],
                      "rule": _rule_or_null(inp["rule"])}
            if not inp.get("table", True):
                inputs["rows"] = "null"
        else:
            continue
        cases.append({"group": g, "name": name, "runner": runner,
                      "inputs": inputs, "expected": exp})
    return cases


def map_cpp_output(case, out):
    g = case["group"]
    if g in ("apply_level_row_matrix", "apply_level_row_realcalc"):
        st = out["state"]
        fields = {k: st.get(k) for k in (
            "alcohol_max", "lp", "max_lp", "trick_count", "hand_limit",
            "soul_capacity", "soul_variety", "broadcast_flag")}
        fields["flag_1ec"] = st.get("cached_alcohol_flag")
        fields["cached_1e8"] = st.get("cached_alcohol")
        return {"fields": fields,
                "broadcasts": norm_cpp_events(out.get("events"))}
    if g == "add_battle_xp_order":
        st = out["state"]
        state = {k: st.get(k) for k in (
            "total_xp", "level", "lp", "max_lp", "alcohol_max", "trick_count",
            "hand_limit", "soul_capacity", "soul_variety",
            "run_alcohol_consumed", "broadcast_flag")}
        state["cached_1e8"] = st.get("cached_alcohol")
        res = out.get("result", {})
        return {
            "state": state,
            "effective_xp": res.get("effective_xp"),
            "broadcasts": norm_cpp_events(out.get("events")),
            "param_diff_calls": 1 if res.get("level_up_params") else 0,
        }
    return out


def run_driver(driver: Path, requests):
    lines = []
    for runner, inputs in requests:
        lines.append(runner + "\t" + json.dumps(inputs, separators=(",", ":")))
    proc = subprocess.run([str(driver)], input="\n".join(lines) + "\n",
                          capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise RuntimeError(f"driver exited {proc.returncode}: {proc.stderr[:500]}")
    outs = proc.stdout.splitlines()
    if len(outs) != len(requests):
        raise RuntimeError(f"driver produced {len(outs)} lines for {len(requests)} requests")
    return [json.loads(x) for x in outs]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--driver", required=True, type=Path)
    ap.add_argument("--ext-results", required=True, type=Path)
    ap.add_argument("--vectors", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)

    ext_doc = json.loads(args.ext_results.read_text(encoding="utf-8"))
    cases = build_cases(ext_doc)
    outs = run_driver(args.driver, [(c["runner"], c["inputs"]) for c in cases])
    results = []
    by_group = {}
    for c, out in zip(cases, outs):
        got = map_cpp_output(c, out)
        ok = got == c["expected"]
        results.append({
            "group": c["group"], "name": c["name"], "runner": c["runner"],
            "inputs": c["inputs"], "exe_emulated": c["expected"],
            "cpp_libdg_scoring": got, "equal": ok,
            "status": MATCH if ok else MISMATCH,
        })
        g = by_group.setdefault(c["group"], {"total": 0, "match": 0, "mismatch": 0})
        g["total"] += 1
        g["match" if ok else "mismatch"] += 1

    vec_doc = json.loads(args.vectors.read_text(encoding="utf-8"))
    vectors = vec_doc["vectors"] if isinstance(vec_doc, dict) else vec_doc
    v_outs = run_driver(args.driver, [(v["runner"], v["inputs"]) for v in vectors])
    v_bad = []
    for v, out in zip(vectors, v_outs):
        if out != v["expected"]:
            v_bad.append({"id": v.get("id"), "runner": v["runner"],
                          "expected": v["expected"], "got": out})

    summary = {
        "total": len(results),
        "match": sum(1 for r in results if r["equal"]),
        "mismatch": sum(1 for r in results if not r["equal"]),
    }
    doc = {
        "schema": "dgps4.fix03.agent27.h3_cpp_crosscheck.v1",
        "driver": str(args.driver),
        "driver_sha256": _sha256(args.driver),
        "ext_results": str(args.ext_results),
        "ext_results_sha256": _sha256(args.ext_results),
        "vectors": str(args.vectors),
        "vectors_sha256": _sha256(args.vectors),
        "summary": summary,
        "by_group": by_group,
        "vectors_summary": {
            "total": len(vectors), "match": len(vectors) - len(v_bad),
            "mismatch": len(v_bad), "mismatches": v_bad[:20],
        },
        "results": results,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"summary": summary, "by_group": by_group,
                      "vectors_summary": doc["vectors_summary"]}, indent=1))
    return 0 if summary["mismatch"] == 0 and not v_bad else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate analysis/gameplay/bar_state_machine_recovered.json (p05).

Offline (CI default): schema/coverage/b16-alignment/event-script/vector-simulator checks.
Optional: --probe <p05_state_probe.json> re-derives all 153 Kismet citations.
Optional: --exe <shipping exe> verifies exe hash and 30 native prefix32 anchors (needs pefile).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

HERE = Path(__file__).resolve().parent
REPO_DEFAULT = HERE.parents[2]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from bar_state_machine_model import RecoveredMachine  # noqa: E402

SCHEMA = "dgps4.gameplay.bar_state_machine_recovered/1"
T_IDS = ["T%02d" % i for i in range(1, 30)]
G_IDS = ["G%02d" % i for i in range(1, 14)]
ALL_IDS = T_IDS + G_IDS
Q_IDS = ["Q%d" % i for i in range(1, 9)]
STATUSES = {
    "confirmed",
    "confirmed_call_partial_guard",
    "confirmed_dev_path",
    "blocked_reclassified",
}


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _normalize_expr(expr: str) -> str:
    return re.sub(r"\s+", " ", expr.strip())


def verify_probe_citations(recovered: Dict[str, Any], probe_path: str | Path) -> Dict[str, Any]:
    with open(probe_path, encoding="utf-8") as f:
        probe = json.load(f)
    assets: Dict[str, Any] = {}
    for a in probe.get("assets", []):
        ap = a.get("asset_path")
        if ap:
            assets[ap.split("/")[-1]] = a
    checked = ok = 0
    failures: List[str] = []
    for t in recovered["transitions"]:
        for c in t["evidence"].get("kismet_cites", []):
            parts = [p.strip() for p in c.split("|", 3)]
            checked += 1
            if len(parts) != 4:
                failures.append(f"{t['id']}: malformed citation {c[:80]!r}")
                continue
            asset, fn, off, expr = parts
            a = assets.get(asset)
            if a is None:
                failures.append(f"{t['id']}: asset not in probe: {asset}")
                continue
            ex = [e for e in a.get("exports", []) if e.get("name") == fn and e.get("kismet")]
            if not ex:
                failures.append(f"{t['id']}: function not in probe: {asset}|{fn}")
                continue
            matched = False
            for line in ex[0]["kismet"]:
                m = re.match(r"([^@]+)@(\d+)\s+(.*)$", line)
                if not m or m.group(2) != off.lstrip("@"):
                    continue
                actual = _normalize_expr(m.group(3))
                prefix = _normalize_expr(expr)
                n = min(len(actual), len(prefix), 60)
                matched = actual[:n] == prefix[:n]
                break
            if matched:
                ok += 1
            else:
                failures.append(f"{t['id']}: citation mismatch {asset}|{fn}|{off}")
    return {"checked": checked, "ok": ok, "failures": failures,
            "probe_loaded": probe.get("loaded_count"), "probe_failed": probe.get("failed_count")}


def verify_exe_anchors(recovered: Dict[str, Any], exe_path: str | Path) -> Dict[str, Any]:
    failures: List[str] = []
    prov = recovered["provenance"]["shipping_exe"]
    size = os.path.getsize(exe_path)
    sha = sha256_file(exe_path)
    if size != prov["size"]:
        failures.append(f"exe size {size} != {prov['size']}")
    if sha != prov["sha256"]:
        failures.append(f"exe sha256 {sha} != {prov['sha256']}")
    checked = 0
    if not failures:
        try:
            import pefile
        except ImportError:
            failures.append("pefile not installed; cannot verify native anchors")
            return {"checked": 0, "ok": 0, "failures": failures}
        pe = pefile.PE(str(exe_path), fast_load=True)
        ib = pe.OPTIONAL_HEADER.ImageBase
        for fn in recovered.get("native_functions", []):
            checked += 1
            va = int(fn["va"], 16)
            code = pe.get_data(va - ib, 32)
            if hashlib.sha256(code).hexdigest() != fn["prefix32_sha256"]:
                failures.append(f"anchor sha mismatch {fn['va']} {fn['symbol']}")
            if code[:16].hex() != fn["first16_hex"]:
                failures.append(f"anchor first16 mismatch {fn['va']} {fn['symbol']}")
    return {"checked": checked, "ok": checked - len([f for f in failures if "anchor" in f]),
            "failures": failures}


def validate(repo: str | Path, probe: Optional[str | Path] = None,
             exe: Optional[str | Path] = None) -> Dict[str, Any]:
    repo = Path(repo)
    failures: List[str] = []
    checks = 0

    def check(cond: bool, msg: str) -> bool:
        nonlocal checks
        checks += 1
        if not cond:
            failures.append(msg)
        return bool(cond)

    rec_path = repo / "analysis" / "gameplay" / "bar_state_machine_recovered.json"
    b16_path = repo / "analysis" / "gameplay" / "state_machine.json"
    scripts_path = repo / "analysis" / "gameplay" / "event_scripts_decoded.json"
    if not check(rec_path.is_file(), f"missing {rec_path}"):
        return {"checks": checks, "failures": failures}
    with open(rec_path, encoding="utf-8") as f:
        rec = json.load(f)
    with open(b16_path, encoding="utf-8") as f:
        b16 = json.load(f)
    with open(scripts_path, encoding="utf-8") as f:
        scripts = json.load(f)

    check(rec.get("schema") == SCHEMA, "schema mismatch")
    check(rec.get("task") == "p05", "task must be p05")
    prov = rec.get("provenance", {})
    check(prov.get("ios_port_used") is False, "ios_port_used must be false")
    check(prov.get("original_game_files_committed") is False, "original_game_files_committed must be false")
    check(prov.get("shipping_exe", {}).get("size") == 151393064, "shipping exe size mismatch")
    check(prov.get("shipping_exe", {}).get("sha256", "").startswith("9c657b78"), "shipping exe sha mismatch")
    check(prov.get("b16_state_machine", {}).get("sha256") == sha256_file(b16_path),
          "b16 state_machine sha256 mismatch")
    check(prov.get("event_scripts_decoded", {}).get("sha256") == sha256_file(scripts_path),
          "event_scripts_decoded sha256 mismatch")
    check(prov.get("event_scripts_decoded", {}).get("assets") == len(scripts["assets"]),
          "event script asset count mismatch")
    total_exports = sum(len(a["exports"]) for a in scripts["assets"])
    check(prov.get("event_scripts_decoded", {}).get("exports") == total_exports,
          "event script export count mismatch")

    # States / transitions match b16 exactly.
    check(len(rec.get("states", [])) == 22, "states != 22")
    check([s["id"] for s in rec["states"]] == [s["id"] for s in b16["states"]],
          "state ids/order differ from b16")
    b16_states = {s["id"]: s for s in b16["states"]}
    for s in rec["states"]:
        check(s == b16_states.get(s["id"]), f"state {s['id']} differs from b16")
    check(len(rec.get("transitions", [])) == 42, "transitions != 42")
    check([t["id"] for t in rec["transitions"]] == ALL_IDS, "transition ids/order != T01..T29,G01..G13")
    b16_by_id = {t["id"]: t for t in b16["transitions"]}
    check([t["id"] for t in b16["transitions"]] == ALL_IDS, "b16 transition ids/order changed")
    rec_by_id = {t["id"]: t for t in rec["transitions"]}
    for tid in ALL_IDS:
        t = rec_by_id[tid]
        b = b16_by_id[tid]
        check(t["from"] == b["from"] and t["to"] == b["to"] and t["scope"] == b["scope"],
              f"{tid} from/to/scope differs from b16")
        check(t["legacy_confidence"] == b["confidence"], f"{tid} legacy_confidence differs from b16")
        check(t["status"] in STATUSES, f"{tid} invalid status {t['status']!r}")
        check(bool(t.get("guard", {}).get("predicate")), f"{tid} missing guard.predicate")
        check(bool(t.get("actions")), f"{tid} missing actions")
        check(bool(t.get("evidence", {}).get("kismet_cites")), f"{tid} missing kismet citations")
        check(bool(t.get("evidence", {}).get("native_refs")), f"{tid} missing native refs")
        check(bool(t.get("vectors")), f"{tid} missing vectors")
        for c in t["evidence"]["kismet_cites"]:
            parts = [p.strip() for p in c.split("|", 3)]
            check(len(parts) == 4 and parts[2].startswith("@") and parts[3],
                  f"{tid} malformed citation {c[:60]!r}")
        if tid == "T29":
            check(bool(t.get("blocker", {}).get("id")), "T29 must carry explicit blocker")
            check(t["status"] == "blocked_reclassified", "T29 must be reclassified blocked")
    check(rec_by_id["T29"]["blocker"]["id"] == "B-T29-BLUEPRINT-ENDING-TRIGGER",
          "T29 blocker id mismatch")

    # Legacy b16 confidence distribution preserved.
    conf = {"confirmed": 0, "mixed": 0, "hypothesized": 0}
    for t in b16["transitions"]:
        c = t.get("confidence", "")
        if c == "confirmed":
            conf["confirmed"] += 1
        elif c == "hypothesized":
            conf["hypothesized"] += 1
        elif "confirmed" in c and "hypothesized" in c:
            conf["mixed"] += 1
    check(conf == {"confirmed": 31, "mixed": 5, "hypothesized": 6},
          f"b16 legacy confidence distribution changed: {conf}")
    check(b16.get("clean_room", {}).get("ios_port_used") is False, "b16 ios_port_used must be false")

    # Vectors and simulator.
    vectors = rec.get("trace_vectors", [])
    vec_ids = [v["id"] for v in vectors]
    check(len(vec_ids) == len(set(vec_ids)), "duplicate vector ids")
    check(len(vectors) == 46, "expected 46 trace vectors")
    covered = set()
    for v in vectors:
        check(bool(v.get("trace")), f"{v['id']} missing trace")
        for tid in v.get("transition_ids", []):
            check(tid in rec_by_id, f"{v['id']} references unknown transition {tid}")
            covered.add(tid)
            t = rec_by_id.get(tid)
            if t is not None:
                if tid != "T29":
                    check(v["expected_next"] == t["to"],
                          f"{v['id']} expected_next {v['expected_next']!r} != {t['to']!r}")
                check(v.get("trace") == t["actions"],
                      f"{v['id']} trace differs from {tid} actions")
    for tid in ALL_IDS:
        check(tid in covered, f"no trace vector covers {tid}")
    machine = RecoveredMachine(rec)
    n_vec, vec_failures = machine.run_all_vectors()
    check(n_vec == len(vectors), "simulator ran wrong number of vectors")
    for f in vec_failures:
        failures.append("simulator " + f)

    # Questions / blockers / alignment.
    qs = rec.get("questions", {})
    check(list(qs.keys()) == Q_IDS, "questions keys/order != Q1..Q8")
    for qid in Q_IDS:
        q = qs[qid]
        check(bool(q.get("answer")) and len(q["answer"]) > 200, f"{qid} answer missing/short")
        check(bool(q.get("evidence")), f"{qid} evidence missing")
        check(bool(q.get("native_refs")), f"{qid} native_refs missing")
        check(bool(q.get("status")), f"{qid} status missing")
    check("%d" not in qs["Q8"]["answer"], "Q8 answer still contains %d placeholder")
    check("774 commands" in qs["Q8"]["answer"], "Q8 answer lacks 774 commands total")
    check("DA_LevelLook_L4" in qs["Q3"]["answer"], "Q3 answer lacks DA_LevelLook_L4 finding")
    check("NOT on the normal title path" in qs["Q7"]["answer"], "Q7 answer lacks p05 Boot correction")
    check(len(rec.get("blockers", [])) == 4, "expected 4 blockers")
    for b in rec.get("blockers", []):
        check(bool(b.get("id")) and bool(b.get("next_probe")), "blocker missing id/next_probe")
    align = rec.get("b16_alignment", {})
    check(align.get("transition_ids_match_b16_order") is True, "b16 transition order mismatch")
    check(align.get("transition_from_to_match_b16") is True, "b16 transition from/to mismatch")
    check(len(align.get("resolutions", [])) == 11, "expected 11 b16 resolutions")
    check(len(align.get("p05_corrections_to_prior_work", [])) == 2, "expected 2 p05 corrections")
    corr_topics = " ".join(c.get("topic", "") for c in align.get("p05_corrections_to_prior_work", []))
    check("Boot.umap" in corr_topics and "1stCheers" in corr_topics, "correction topics missing")
    check(align.get("p05_corrections_to_prior_work", [{}])[1].get("p05_finding", "").find("DA_LevelLook_L4") >= 0,
          "DA_LevelLook_L4 correction missing")
    da = prov.get("level_look_probe", {}).get("mosaic_off_states", {})
    check(da.get("count") == 5 and any("1stCheers" in x for x in da.get("items", [])),
          "MosaicOffStates probe evidence missing")
    scan = prov.get("scan_refs", {})
    check(scan.get("packages_scanned") == 3672 and scan.get("packages_failed") == 0,
          "scan_refs evidence mismatch")
    check(scan.get("matching_packages") == 8, "scan_refs matching packages != 8")

    # Event script summary against decoded scripts.
    sm = rec.get("event_script_summary", {})
    by_path = {a["event_script_relative_path"]: a for a in scripts["assets"]}
    total_cmds = 0
    for entry in sm.get("digest", []):
        a = by_path.get(entry.get("script"))
        if not check(a is not None, f"script not in decoded json: {entry.get('script')}"):
            continue
        exp_by_idx = {e["export_index"]: e for e in a["exports"]}
        cmds = 0
        for idx in a["execution_order_export_indices"]:
            e = exp_by_idx.get(idx)
            if e is not None and e["class_name"] != "CBS_Command_Comment":
                cmds += 1
        check(entry["command_count"] == cmds,
              f"script {entry['script']} command_count {entry['command_count']} != {cmds}")
        total_cmds += cmds
    check(sm.get("script_count") == 29 and len(sm.get("digest", [])) == 29, "script digest count != 29")
    check(sm.get("command_count") == 774 and total_cmds == 774, f"command_count != 774 ({total_cmds})")
    conf_sum = rec.get("confidence_summary", {})
    check(conf_sum.get("transitions_total") == 42, "confidence_summary transitions != 42")
    check(conf_sum.get("blocked_or_unobserved") == ["T29"], "confidence_summary blocked list mismatch")
    check(conf_sum.get("trace_vectors") == 46, "confidence_summary vectors != 46")
    check(conf_sum.get("native_functions") == 30, "confidence_summary native_functions != 30")
    check(len(rec.get("native_functions", [])) == 30, "native_functions len != 30")

    external: Dict[str, Any] = {}
    if probe:
        ext = verify_probe_citations(rec, probe)
        external["probe"] = ext
        failures.extend(ext["failures"])
    if exe:
        ext = verify_exe_anchors(rec, exe)
        external["exe"] = ext
        failures.extend(ext["failures"])

    return {
        "checks": checks,
        "failures": failures,
        "transitions": len(rec["transitions"]),
        "vectors": len(vectors),
        "vectors_ok": n_vec - len(vec_failures),
        "citations": sum(len(t["evidence"]["kismet_cites"]) for t in rec["transitions"]),
        "native_anchors": len(rec.get("native_functions", [])),
        "event_scripts": sm.get("script_count"),
        "event_commands": sm.get("command_count"),
        "external": external,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", default=str(REPO_DEFAULT))
    ap.add_argument("--probe", default=None, help="optional fresh p05_state_probe.json")
    ap.add_argument("--exe", default=None, help="optional shipping exe for anchor verification")
    args = ap.parse_args(argv)
    res = validate(args.repo, probe=args.probe, exe=args.exe)
    print("bar-state-machine validate: checks=%d failures=%d transitions=%d vectors=%d/%d cites=%d anchors=%d scripts=%s commands=%s" % (
        res["checks"], len(res["failures"]), res.get("transitions", 0), res.get("vectors_ok", 0),
        res.get("vectors", 0), res.get("citations", 0), res.get("native_anchors", 0),
        res.get("event_scripts"), res.get("event_commands")))
    for key, ext in res.get("external", {}).items():
        print(f"external[{key}]: checked={ext.get('checked')} ok={ext.get('ok')} failures={len(ext.get('failures', []))}")
    for f in res["failures"]:
        print("FAIL", f)
    if not res["failures"]:
        print("PASS")
    return 1 if res["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

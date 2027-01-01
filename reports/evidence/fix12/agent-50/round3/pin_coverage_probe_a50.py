#!/usr/bin/env python3
"""agent-50 round-3 probe: which trace-derived literals are NOT covered by
tools/parity/fix12_pin_consistency_audit.py refresh_pins/artifacts?

Read-only. Imports the pin audit module (no main) to reuse PINS and
REFERENCE_FLOW_PINS verbatim, then checks concrete literal sites in the final
integration tree.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

REPO = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:\dgps4-a50\work\v-fix12a")
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(r"C:\dgps4-a50\work\a50-r3-evidence\pin_coverage_probe_a50.json")
TOOL = REPO / "tools" / "parity" / "fix12_pin_consistency_audit.py"

spec = importlib.util.spec_from_file_location("pin_audit_a50", TOOL)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

PINS = list(mod.PINS)
REF_PINS = list(mod.REFERENCE_FLOW_PINS)

def pin_file_set(pins):
    return sorted({p[0] for p in pins})

def line_matches_pins(rel: str, line_text: str, pins=PINS) -> list[dict]:
    hits = []
    for entry in pins:
        if len(entry) == 4:
            pref, pattern, keys, flags = entry
            keys = list(keys)
        else:
            pref, pattern, key = entry
            keys, flags = [key], 0
        if pref != rel:
            continue
        rx = re.compile(pattern, flags)
        if rx.search(line_text):
            hits.append({"pattern": pattern, "keys": keys})
    return hits

def scan_literal(rel: str, line_no: int, needle: str, label: str) -> dict:
    path = REPO / rel
    lines = path.read_text(encoding="utf-8").splitlines()
    text = lines[line_no - 1]
    hits = line_matches_pins(rel, text)
    file_in_pins = rel in {p[0] for p in PINS}
    return {
        "label": label,
        "file": rel,
        "line": line_no,
        "needle": needle,
        "file_listed_in_PINS": file_in_pins,
        "matched_by_PINS_pattern": bool(hits),
        "hits": hits,
        "covered_by_refresh_pins": bool(hits),
        "covered_by_REFRESH_artifacts": False,
        "line_preview": text.strip()[:160],
    }

sites = []
# 1. bridge test trace-derived pins (file is not listed in PINS at all)
bridge = "tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp"
for ln, needle, label in [
    (397, "598", "bridge.fresh_entries"),
    (398, "84d8b725fc947348", "bridge.fresh_hash"),
    (399, "56", "bridge.fresh_executions"),
    (411, "974LL", "bridge.fresh_commands"),
    (435, "597", "bridge.seeded_entries"),
    (437, "56", "bridge.seeded_executions"),
    (503, "56", "bridge.status_executions"),
    (504, "974LL", "bridge.status_commands"),
    (565, "84d8b725fc947348", "bridge.status_hash_1"),
    (600, "84d8b725fc947348", "bridge.status_hash_2"),
    (646, "84d8b725fc947348", "bridge.status_hash_3"),
    (668, "84d8b725fc947348", "bridge.status_hash_4"),
]:
    sites.append(scan_literal(bridge, ln, needle, label))

# also scan every occurrence of the final hash in the bridge file
btext = (REPO / bridge).read_text(encoding="utf-8").splitlines()
hash_lines = [i + 1 for i, l in enumerate(btext) if "84d8b725fc947348" in l]
sites.append({
    "label": "bridge.all_final_hash_lines",
    "file": bridge,
    "lines": hash_lines,
    "file_listed_in_PINS": bridge in {p[0] for p in PINS},
    "covered_by_refresh_pins": False,
})

# 2. test_playthrough session_ticks 153.0 (file listed, but no PINS pattern for it)
pt = "tests/playthrough/test_playthrough.cpp"
for i, l in enumerate((REPO / pt).read_text(encoding="utf-8").splitlines(), 1):
    if '"session_ticks"' in l:
        m = re.search(r'(\d+)\.0', l)
        sites.append(scan_literal(pt, i, m.group(1) if m else "?", "playthrough.session_ticks"))

# 3. fix12_agent9_save_load_f2_f7_audit.py constants + output assertions
a9 = "tools/parity/fix12_agent9_save_load_f2_f7_audit.py"
for ln, needle, label in [
    (66, "84d8b725fc947348", "a9_audit.FRESH_TRACE_HASH"),
    (67, "e8295db5d337a882", "a9_audit.ALT_TRACE_HASH"),
    (68, "a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77", "a9_audit.PLAYTHROUGH_SHA"),
    (568, "records=770", "a9_audit.records_assert"),
    (569, "body_records=768", "a9_audit.body_records_assert"),
    (477, "84d8b725fc947348", "a9_audit.bridge_grep"),
]:
    sites.append(scan_literal(a9, ln, needle, label))

# 4. a19 postfix evidence + test assertion
a19_ev = "reports/evidence/fix12a/agent-19/result_command_audit_postfix.json"
ev = json.loads((REPO / a19_ev).read_text(encoding="utf-8"))
sites.append({
    "label": "a19_postfix_evidence.hash",
    "file": a19_ev,
    "value": ev["trace_summary"]["hash"],
    "trace_sha256": ev["source"]["trace_sha256"],
    "file_listed_in_PINS": a19_ev in {p[0] for p in PINS},
    "covered_by_refresh_pins": False,
})
a19_test = "tests/parity/test_fix12a_agent19_result_command_audit.py"
for i, l in enumerate((REPO / a19_test).read_text(encoding="utf-8").splitlines(), 1):
    if 'postfix["trace_summary"]["hash"]' in l:
        sites.append(scan_literal(a19_test, i, "84d8b725fc947348", "a19_test.postfix_hash_assert"))

# 5. reference-flow pins + local save/load tick offsets
rf_test = "tests/parity/test_p20_agent21_reference_flow.py"
for i, l in enumerate((REPO / rf_test).read_text(encoding="utf-8").splitlines(), 1):
    if "saves[0][\"tick\"]" in l or "loads[0][\"tick\"]" in l:
        hits = line_matches_pins(rf_test, l, REF_PINS)
        sites.append({
            "label": "ref_flow.local_tick_offset",
            "file": rf_test,
            "line": i,
            "matched_by_REFERENCE_FLOW_PINS": bool(hits),
            "covered_by_refresh_pins": bool(hits),
            "line_preview": l.strip()[:160],
        })

# 6. other evidence files referencing final hash that refresh does not own
other = []
for rel in [
    "reports/evidence/fix12a/agent-53/f2_markfamwon_polarity_audit.json",
    "reports/evidence/fix12a/agent-52/fix12a_agent52_polarity_bridge_audit.json",
    "reports/evidence/fix12/agent-53/f2_markfamwon_polarity_audit.json",
]:
    p = REPO / rel
    if p.is_file():
        txt = p.read_text(encoding="utf-8", errors="replace")
        other.append({
            "file": rel,
            "file_listed_in_PINS": rel in {q[0] for q in PINS},
            "contains_final_hash": "84d8b725fc947348" in txt,
            "contains_old_hash_a6ce": "a6ce4727d645f155" in txt,
        })

# summary of what refresh_pins() actually iterates
summary = {
    "head": __import__("subprocess").check_output(["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True).strip(),
    "PINS_file_count": len(pin_file_set(PINS)),
    "PINS_files": pin_file_set(PINS),
    "REFERENCE_FLOW_PINS_files": pin_file_set(REF_PINS),
    "refresh_pins_iterates_only_PINS": True,
    "refresh_artifacts_only": [
        "analysis/gameplay/r15_full_round_trace.txt",
        "analysis/parity/p20_full_playthrough.trace.jsonl",
        "analysis/parity/p20_trace_golden.json",
    ],
    "sites": sites,
    "other_evidence": other,
    "uncovered_trace_derived_sites": [
        {"label": s.get("label"), "file": s.get("file"), "line": s.get("line", s.get("lines"))}
        for s in sites if not s.get("covered_by_refresh_pins")
    ],
}

OUT.write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
print(f"head={summary['head'][:12]} PINS_files={summary['PINS_file_count']} sites={len(sites)} uncovered={len(summary['uncovered_trace_derived_sites'])}")
for s in summary["uncovered_trace_derived_sites"]:
    print("  UNCOVERED", s["label"], f"{s['file']}:{s['line']}")

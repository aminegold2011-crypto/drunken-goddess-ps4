#!/usr/bin/env python3
"""P06-B/P06-C state-sequence comparison: original captures vs port traces."""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(r"C:\dgps4-a11\work\par06\cand520")
OUT = Path(r"C:\dgps4-a11\work\par06\v_ev\state_sequence_compare.json")
FRESH_TRACE = Path(r"C:\dgps4-a11\work\par06\v_run1\trace.jsonl")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_jsonl(p: Path):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def extract(records):
    states = []
    inputs = []
    for r in records:
        t = r.get("type")
        if t == "state":
            states.append({
                "tick": r.get("tick"),
                "screen": r.get("screen"),
                "phase": r.get("phase"),
                "raw": r.get("raw"),
                "from": r.get("from"),
            })
        elif t == "input":
            key = r.get("key")
            if key is None and isinstance(r.get("data"), dict):
                key = r["data"].get("key")
            inputs.append(key)
    return states, inputs


manifest = json.loads((ROOT / "tools/parity/goldens/manifest.json").read_text(encoding="utf-8"))
originals = []
for e in manifest["entries"]:
    if e.get("source") == "original":
        p = ROOT / "tools/parity/goldens" / e["path"]
        recs = load_jsonl(p)
        states, inputs = extract(recs)
        originals.append({
            "id": e["id"],
            "path": e["path"],
            "sha256": sha(p),
            "manifest_sha256": e["sha256"],
            "sha_matches_manifest": sha(p) == e["sha256"],
            "records": len(recs),
            "state_count": len(states),
            "state_sequence": [s["screen"] for s in states],
            "states": states,
            "input_keys": inputs,
            "gate": e.get("gate"),
            "source": e.get("source"),
        })

port_replays = []
for name in ("p89.port.p49_boot_title.jsonl", "p89.port.p02_full_flow.jsonl"):
    p = ROOT / "analysis/parity/p89_port_traces" / name
    recs = load_jsonl(p)
    states, inputs = extract(recs)
    port_replays.append({
        "id": name.replace(".jsonl", ""),
        "path": f"analysis/parity/p89_port_traces/{name}",
        "sha256": sha(p),
        "records": len(recs),
        "state_count": len(states),
        "state_sequence": [s["screen"] for s in states],
        "states": states,
        "input_keys": inputs,
        "screenshot_records": sum(1 for r in recs if r.get("type") == "screenshot"),
    })

fresh_recs = load_jsonl(FRESH_TRACE)
fresh_states, fresh_inputs = extract(fresh_recs)
compressed = []
last = None
for s in fresh_states:
    key = (s["screen"], s["from"], s["raw"])
    if key != last:
        compressed.append(s)
        last = key

pairings = []
orig_by_id = {o["id"]: o for o in originals}
for rep in port_replays:
    for o in originals:
        common = 0
        for a, b in zip(o["state_sequence"], rep["state_sequence"]):
            if a == b:
                common += 1
            else:
                break
        pairings.append({
            "original_id": o["id"],
            "port_replay_id": rep["id"],
            "state_sequence_equal": o["state_sequence"] == rep["state_sequence"],
            "common_prefix_states": common,
            "original_state_count": o["state_count"],
            "port_state_count": rep["state_count"],
            "original_state_sequence": o["state_sequence"],
            "port_state_sequence": rep["state_sequence"],
            "input_key_sequence_equal": o["input_keys"] == rep["input_keys"],
            "missing_original_screens": sorted(set(o["state_sequence"]) - set(rep["state_sequence"])),
        })

orig_screens_union = sorted({s for o in originals for s in o["state_sequence"]})
fresh_screens_set = sorted({s["screen"] for s in fresh_states})
result = {
    "schema": "par06-state-sequence-compare/1",
    "candidate": "a520f1f10b4615923f5560f90e2937974afea171 (worktree cand520; fresh clone tree = ee2d4d54 identical except 2 docs)",
    "original_goldens": originals,
    "port_replays": port_replays,
    "pairings": pairings,
    "p20_fresh_trace": {
        "path": str(FRESH_TRACE),
        "sha256": sha(FRESH_TRACE),
        "records": len(fresh_recs),
        "state_count": len(fresh_states),
        "state_sequence": [s["screen"] for s in fresh_states],
        "state_transitions_compressed": compressed,
        "screens": fresh_screens_set,
        "input_keys": fresh_inputs,
    },
    "p20_vs_original_summary": {
        "original_screens_union": orig_screens_union,
        "p20_screens": fresh_screens_set,
        "original_screens_missing_from_p20": sorted(set(orig_screens_union) - set(fresh_screens_set)),
        "p20_only_screens": sorted(set(fresh_screens_set) - set(orig_screens_union)),
        "p20_state_count": len(fresh_states),
        "original_state_counts": {o["id"]: o["state_count"] for o in originals},
        "original_ticks_are_ms_at_1000hz": True,
        "p20_tick_rate": 60,
    },
    "verdict": "MISMATCH: every port replay state sequence (boot x4, title, gameplay) differs from all 3 original sequences; 0/6 ordered screen sequences equal; original cutscene/bar_round/search/result/pause/settings/menu/load flows absent from the 60-record dg_runtime replays.",
}
OUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
print("wrote", OUT, "sha256", sha(OUT))
print("originals:", [(o["id"], o["records"], o["state_count"], o["sha_matches_manifest"]) for o in originals])
print("port replays:", [(r["id"], r["records"], r["state_count"], r["state_sequence"]) for r in port_replays])
print("pairings equal:", [(p["original_id"], p["port_replay_id"], p["state_sequence_equal"], p["common_prefix_states"]) for p in pairings])
print("p20 fresh screens:", fresh_screens_set)
print("original missing from p20:", result["p20_vs_original_summary"]["original_screens_missing_from_p20"])
print("p20 only:", result["p20_vs_original_summary"]["p20_only_screens"])
print("p20 compressed transitions count:", len(compressed))
for s in compressed:
    print("  ", s["tick"], s["from"], "->", s["screen"], s["raw"], s["phase"])

#!/usr/bin/env python3
"""Analyze Cpp2IL IL-loss markers in tam18 target files (canonical baseline tree)."""
import collections, hashlib, json, pathlib, re, sys

sys.stdout.reconfigure(encoding="utf-8")
BASE = pathlib.Path(r"C:\dgps4-a6\work\tam18\baseline")
TRIAL3 = pathlib.Path(r"C:\dgps4-a6\work\tam18\trial3")
BASE_JSON = pathlib.Path(r"C:\dgps4-a6\work\tam18\baseline_check_out\compile_after.json")
TRIAL3_JSON = pathlib.Path(r"C:\dgps4-a6\work\tam18\trial3.json")
OUT = pathlib.Path(r"C:\dgps4-a6\work\tam18\blocker_analysis.json")
FILES = [
    "WRMY/Legal/BuyFullVersionMenu.cs",
    "SleepCutController.cs",
    "TooltipPanel.cs",
    "VoiceReferenceReel.cs",
    "LockerMiniGame/LockerGameManager.cs",
]
NOTE_RX = re.compile(r'NoteDecompilerIssue\("([^"]*)"\)')
METHOD_RX = re.compile(r'^(\t+)(?:\[[^\]]*\]\s*)?(?:public|private|internal|protected|static|unsafe|override|virtual|sealed|extern|partial|new)\b[^=;{}]*\([^;{}]*$')
ADDR_RX = re.compile(r'@([0-9A-Fa-f]{6,})')

def method_name_at(lines, idx):
    # search backwards for a method signature line; stop at a closing brace at same/lower depth? simple heuristic
    for j in range(idx - 1, max(-1, idx - 120), -1):
        m = METHOD_RX.match(lines[j])
        if m:
            s = lines[j].strip()
            return s.split("(")[0].strip().split()[-1], j + 1
    return "?", 0

def classify(note):
    if note.startswith("Method not found"):
        return "unresolved_call"
    if note.startswith("Indirect call"):
        return "indirect_call"
    if note.startswith("Indirect jump"):
        return "indirect_jump"
    if note.startswith("Not implemented instruction"):
        return "unimplemented_instruction"
    if note.startswith("Unknown call target"):
        return "unknown_call_target"
    if note.startswith("Unmanaged memory load") or note.startswith("Unmanaged memory store"):
        return "unmanaged_memory_access"
    return "other"

def analyze(rel, base_json, t3_json):
    p = BASE / rel
    raw = p.read_bytes()
    text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    notes = []
    method_notes = collections.defaultdict(lambda: {"count": 0, "hard": 0, "categories": collections.Counter(), "examples": []})
    addrs = collections.defaultdict(lambda: {"count": 0, "lines": [], "methods": collections.Counter()})
    for i, l in enumerate(lines, 1):
        for m in NOTE_RX.finditer(l):
            note = m.group(1)
            cat = classify(note)
            hard = cat in ("unresolved_call", "indirect_call", "indirect_jump", "unimplemented_instruction", "unknown_call_target")
            meth, mline = method_name_at(lines, i)
            notes.append({"line": i, "method": meth, "method_line": mline, "category": cat, "hard": hard, "note": note})
            mn = method_notes[f"{meth} (L{mline})"]
            mn["count"] += 1
            mn["hard"] += int(hard)
            mn["categories"][cat] += 1
            if len(mn["examples"]) < 4:
                mn["examples"].append(note)
            for a in ADDR_RX.findall(note):
                ad = addrs[a]
                ad["count"] += 1
                if len(ad["lines"]) < 8 and i not in ad["lines"]:
                    ad["lines"].append(i)
                ad["methods"][meth] += 1
    cats = collections.Counter(n["category"] for n in notes)
    hard_notes = [n for n in notes if n["hard"]]
    marker_count = text.count("//IL_") + text.count("NoteDecompilerIssue") + text.count("Method not found @")
    before_errors = base_json["per_file_errors"].get(rel, 0)
    before_markers = base_json["per_file_markers"].get(rel, 0)
    t3err = t3_json["per_file_errors"].get("work\\tam18\\trial3\\" + rel.replace("/", "\\"), None)
    t3mk = t3_json["per_file_markers"].get(rel, None)
    return {
        "path": rel,
        "sha256_baseline": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "lines": len(lines),
        "before_errors": before_errors,
        "before_markers": before_markers,
        "marker_breakdown": {
            "il_comments": text.count("//IL_"),
            "note_calls": text.count("NoteDecompilerIssue"),
            "method_not_found_text": text.count("Method not found @"),
        },
        "note_categories": dict(cats),
        "hard_note_count": len(hard_notes),
        "hard_loss_signatures": sorted(addrs),
        "unresolved_addresses": {k: {"count": v["count"], "example_lines": v["lines"], "methods": dict(v["methods"])} for k, v in sorted(addrs.items())},
        "hard_notes": [{"line": n["line"], "method": n["method"], "method_line": n["method_line"], "category": n["category"], "note": n["note"]} for n in hard_notes],
        "methods_with_loss_notes": {k: {"count": v["count"], "hard": v["hard"], "categories": dict(v["categories"]), "examples": v["examples"]} for k, v in sorted(method_notes.items())},
        "best_effort_normalized": {
            "description": "work/tam18/trial3: ilspy_all decompile + norm_ilspy.py (strips //IL_, rewrites (Type)(ref x), backing fields, Object alias); 0 non-target regressions vs baseline",
            "errors": t3err,
            "markers": t3mk,
        },
    }

def main():
    bj = json.loads(BASE_JSON.read_text(encoding="utf-8"))
    tj = json.loads(TRIAL3_JSON.read_text(encoding="utf-8"))
    out = {}
    for rel in FILES:
        out[rel] = analyze(rel, bj, tj)
        a = out[rel]
        print(f"\n{rel}: baseline {a['before_errors']} err / {a['before_markers']} mk; notes={a['note_categories']}; hard={a['hard_note_count']}; addrs={len(a['unresolved_addresses'])}; trial3={a['best_effort_normalized']['errors']} err / {a['best_effort_normalized']['markers']} mk")
        for k, v in a["unresolved_addresses"].items():
            print(f"   @{k}: {v['count']}x methods={list(v['methods'])[:4]}")
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("\nwrote", OUT)

if __name__ == "__main__":
    main()

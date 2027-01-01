#!/usr/bin/env python3
"""Independent IL-loss audit for MassageTutorial.cs (tam16 helper agent-60).

Reads the fresh ILSpy 11 IL dump of Assembly-CSharp.dll (mt_il.il, extracted from
mt_il_full.il produced by ilspycmd -il), the baseline wave-3 tree source, the raw388
source, the ILSpy decompile and optionally a candidate reconstruction; emits a
machine-readable JSON audit + compact markdown summary.
"""
import hashlib, json, pathlib, re, sys, collections, argparse

W = pathlib.Path(r"C:\dgps4-a60\work\tam16")
TAM = pathlib.Path(r"C:\taming")


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def parse_il(path):
    lines = pathlib.Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    classes = []
    stack = []
    cur_meth = None
    for i, l in enumerate(lines, 1):
        s = l.strip()
        if s.startswith(".class "):
            toks = s.split()
            cname = toks[-1].strip("'")
            c = {
                "name": cname,
                "line": i,
                "nested": "nested" in toks,
                "extends": "",
                "methods": [],
                "notes": [],
                "note_calls": 0,
            }
            classes.append(c)
            stack.append(c)
            cur_meth = None
            continue
        if s.startswith("} // end of class"):
            if stack:
                stack.pop()
            cur_meth = None
            continue
        if not stack:
            continue
        cur_cls = stack[-1]
        if s.startswith(".method"):
            # signature may span up to 2 lines
            sig = s
            if i < len(lines) and "cil managed" not in sig:
                sig += " " + lines[i].strip()
            mname = "?"
            ms = re.search(r"([A-Za-z0-9_'.<>$`]+)\s*\(", sig)
            if ms:
                mname = ms.group(1)
            cur_meth = {"name": mname, "sig": sig[:240], "start": i, "end": i, "notes": [], "note_calls": 0}
            cur_cls["methods"].append(cur_meth)
            continue
        if s.startswith("} // end of method") or s.startswith(".end method"):
            if cur_meth:
                cur_meth["end"] = i
            cur_meth = None
            continue
        if s.startswith("IL_") and "call " in s and ("NoteDecompilerIssue" in s or "NoteMethodNotFound" in s):
            msg = ""
            for back in range(i - 1, max(i - 6, 0), -1):
                prev = lines[back - 1].strip()
                lm = re.search(r'ldstr\s+"([^"]*)"', prev)
                if lm:
                    msg = lm.group(1)
                    break
            cur_cls["note_calls"] += 1
            cur_cls["notes"].append({"line": i, "msg": msg or "(no ldstr found)", "method": cur_meth["name"] if cur_meth else None})
            if cur_meth:
                cur_meth["note_calls"] += 1
                cur_meth["notes"].append(msg or "(no ldstr found)")
    return classes


def parse_cs_markers(path):
    t = pathlib.Path(path).read_text(encoding="utf-8", errors="replace")
    L = t.splitlines()
    nd = []
    for i, l in enumerate(L, 1):
        if "NoteDecompilerIssue(" in l and not l.strip().startswith("//"):
            m = re.search(r'NoteDecompilerIssue\("([^"]*)"\)', l)
            nd.append({"line": i, "msg": m.group(1) if m else l.strip()[:160]})
    return {
        "lines": len(L),
        "bytes": len(t.encode("utf-8")),
        "sha256": sha(path),
        "il_comment": t.count("//IL_"),
        "note_decompiler_issue": len(nd),
        "method_not_found": t.count("Method not found @"),
        "markers_total": t.count("//IL_") + t.count("NoteDecompilerIssue") + t.count("Method not found @"),
        "nd_sites": nd,
        "hypothesis_labels": len(re.findall(r"HYPOTHESIS", t)),
        "forbidden": {tok: t.count(tok) for tok in ("ILSpy could not decompile", "Error decompiling", "NotImplementedException")},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", default="")
    ap.add_argument("--json", default=str(W / "mt_audit.json"))
    ap.add_argument("--md", default=str(W / "mt_audit.md"))
    a = ap.parse_args()

    dll = TAM / "GameAssemblies" / "Assembly-CSharp.dll"
    classes = parse_il(W / "mt_il.il")
    main_cls = next((c for c in classes if c["name"].rstrip("'") == "MassageTutorial" or c["name"] == "MassageTutorial"), None)
    nested = [c for c in classes if c is not main_cls]
    all_notes = []
    for c in classes:
        for n in c["notes"]:
            n2 = dict(n); n2["class"] = c["name"]; n2["generated"] = bool(re.search(r"<|>|_003C", c["name"]))
            all_notes.append(n2)
    msg_hist = collections.Counter(n["msg"] for n in all_notes)
    addr_hist = collections.Counter(re.findall(r"@([0-9A-Fa-f]+)", " ".join(n["msg"] for n in all_notes)))
    addr_hist.update(re.findall(r"\[([0-9A-Fa-f]{8,})\]", " ".join(n["msg"] for n in all_notes)))
    gen_classes = [c for c in classes if re.search(r"<|>|_003C", c["name"])]
    game_methods_with_notes = []
    for c in classes:
        isgen = bool(re.search(r"<|>|_003C", c["name"]))
        for m in c["methods"]:
            if m["note_calls"] and not isgen:
                game_methods_with_notes.append({"class": c["name"], "method": m["name"], "notes": m["note_calls"], "start": m["start"], "end": m["end"], "msgs": m["notes"]})
    audit = {
        "inputs": {
            "dll": {"path": str(dll), "bytes": dll.stat().st_size, "sha256": sha(dll)},
            "il_dump": {"path": str(W / "mt_il.il"), "lines": len((W / "mt_il.il").read_text(encoding="utf-8", errors="replace").splitlines()), "sha256": sha(W / "mt_il.il")},
            "baseline_wave3": parse_cs_markers(TAM / "baseline_wave3" / "MassageTutorial.cs"),
            "raw388": parse_cs_markers(TAM / "raw388" / "MassageTutorial.cs"),
            "ilspy_all": parse_cs_markers(TAM / "ilspy_all" / "MassageTutorial.cs"),
        },
        "il": {
            "classes_total": len(classes),
            "classes_generated": len(gen_classes),
            "classes_game": len(classes) - len(gen_classes),
            "methods_total": sum(len(c["methods"]) for c in classes),
            "note_calls_total": sum(c["note_calls"] for c in classes),
            "note_calls_game_classes": sum(c["note_calls"] for c in classes if not re.search(r"<|>|_003C", c["name"])),
            "note_calls_generated_classes": sum(c["note_calls"] for c in classes if re.search(r"<|>|_003C", c["name"])),
            "methods_with_notes": sum(1 for c in classes for m in c["methods"] if m["note_calls"]),
            "distinct_messages": len(msg_hist),
            "message_histogram": dict(msg_hist.most_common()),
            "address_histogram": dict(addr_hist.most_common()),
            "game_methods_with_notes": sorted(game_methods_with_notes, key=lambda x: -x["notes"]),
            "classes": [{"name": c["name"], "line": c["line"], "nested": c["nested"], "extends": c["extends"], "methods": len(c["methods"]), "note_calls": c["note_calls"], "generated": bool(re.search(r"<|>|_003C", c["name"]))} for c in classes],
        },
    }
    # baseline ND-vs-IL drift: IL note calls whose message is not present in baseline C#
    base_msgs = collections.Counter(s["msg"] for s in audit["inputs"]["baseline_wave3"]["nd_sites"])
    il_msgs = msg_hist
    audit["drift"] = {
        "il_not_in_baseline": dict((il_msgs - base_msgs).most_common()),
        "baseline_not_in_il": dict((base_msgs - il_msgs).most_common()),
    }
    if a.candidate:
        audit["candidate"] = parse_cs_markers(a.candidate)
    pathlib.Path(a.json).write_text(json.dumps(audit, indent=1), encoding="utf-8")

    # markdown
    md = []
    md.append("# MassageTutorial.cs independent IL-loss audit (helper agent-60)\n")
    md.append(f"- DLL: `{dll}` {dll.stat().st_size} B sha256 `{audit['inputs']['dll']['sha256']}`")
    md.append(f"- IL dump `mt_il.il`: {audit['inputs']['il_dump']['lines']} lines sha256 `{audit['inputs']['il_dump']['sha256']}` (ilspycmd 11.3.0.10298 -il)")
    for k in ("baseline_wave3", "raw388", "ilspy_all", "candidate"):
        if k in audit.get("inputs", {}) or k in audit:
            s = audit["inputs"].get(k) or audit[k]
            md.append(f"- {k}: {s['bytes']} B / {s['lines']} lines sha256 `{s['sha256']}` markers={s['markers_total']} (//IL_={s['il_comment']}, ND={s['note_decompiler_issue']}, MNF={s['method_not_found']})")
    md.append("")
    md.append("## IL inventory\n")
    md.append(f"- classes: {audit['il']['classes_total']} (generated {audit['il']['classes_generated']}, game {audit['il']['classes_game']})")
    md.append(f"- methods: {audit['il']['methods_total']}, with notes: {audit['il']['methods_with_notes']}")
    md.append(f"- NoteDecompilerIssue call sites: {audit['il']['note_calls_total']} (game classes {audit['il']['note_calls_game_classes']}, generated classes {audit['il']['note_calls_generated_classes']})")
    md.append(f"- distinct note messages: {audit['il']['distinct_messages']}, distinct addresses: {len(audit['il']['address_histogram'])}")
    md.append("")
    md.append("## Note message histogram\n")
    md.append("| count | message |")
    md.append("|---:|---|")
    for k, v in list(audit["il"]["message_histogram"].items())[:40]:
        md.append(f"| {v} | `{k[:160].replace('|', '/')}` |")
    md.append("")
    md.append("## Address histogram\n")
    md.append("| count | address |")
    md.append("|---:|---|")
    for k, v in list(audit["il"]["address_histogram"].items()):
        md.append(f"| {v} | `{k}` |")
    md.append("")
    md.append("## Note drift: IL calls missing from baseline C#\n")
    md.append("```json")
    md.append(json.dumps(audit["drift"], indent=1))
    md.append("```")
    md.append("")
    md.append("## Non-generated IL methods with NoteDecompilerIssue sites\n")
    md.append("| class | method | notes | IL lines |")
    md.append("|---|---|---:|---|")
    for g in audit["il"]["game_methods_with_notes"]:
        md.append(f"| {g['class']} | `{g['method']}` | {g['notes']} | {g['start']}-{g['end']} |")
    md.append("")
    pathlib.Path(a.md).write_text("\n".join(md) + "\n", encoding="utf-8")
    print("classes", audit["il"]["classes_total"], "methods", audit["il"]["methods_total"], "note_calls", audit["il"]["note_calls_total"], "distinct", audit["il"]["distinct_messages"], "addrs", len(audit["il"]["address_histogram"]))
    print("wrote", a.json, a.md)


if __name__ == "__main__":
    main()

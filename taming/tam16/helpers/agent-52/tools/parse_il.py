#!/usr/bin/env python3
"""Parse an ILSpy `-il` dump of one type into per-method records.

For every method (keyed by the ILSpy `// end of method <key>` full name) we record
the IL instruction count, every Cpp2ILHelpers::NoteDecompilerIssue(string) call with
its nearest-preceding ldstr message, a normalized category, and unresolved native
addresses referenced by the note message.
"""
import collections
import json
import re
import sys
from pathlib import Path

LDSTR_RE = re.compile(r'^IL_[0-9A-Fa-f]+:\s*ldstr\s+"(.*)"\s*$')
END_RE = re.compile(r'^\s*\}\s*// end of method (.+?)\s*$')
NOTE_TOKEN = "Cpp2ILHelpers::NoteDecompilerIssue(string)"
ADDR_RE = re.compile(r'\b([0-9A-Fa-f]{8,16})\b')


def unescape_il_string(s):
    """Unescape C#-style escapes inside an IL ldstr literal."""
    return s.replace('\\"', '"').replace("\\'", "'").replace('\\\\', '\\')


def categorize(msg):
    """Normalize a NoteDecompilerIssue message into the Cpp2IL category families."""
    if msg is None:
        return "(no-message)"
    s = msg.strip()
    if s.startswith("Method not found @"):
        return "Method not found @"
    if s.startswith("Unmanaged memory load"):
        return "Unmanaged memory load"
    if s.startswith("Warning"):
        return "Warning"
    if s.startswith("Indirect call"):
        return "Indirect call"
    if s.startswith("Indirect jump"):
        return "Indirect jump"
    if s.startswith("Unknown call target"):
        return "Unknown call target"
    if s.startswith("Not implemented instruction"):
        return "Not implemented instruction"
    if s.startswith("Invalid instruction"):
        return "Invalid instruction"
    return "other: " + s[:80]


def extract_address(msg):
    """Return the native address referenced by a note message, if any."""
    if not msg:
        return None
    m = re.search(r'@([0-9A-Fa-f]{6,16})\b', msg)
    if m:
        return m.group(1).upper()
    m = re.search(r'\[([0-9A-Fa-f]{6,16})\]', msg)
    if m:
        return m.group(1).upper()
    return None


def parse_il(path):
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    methods = []
    cur = None
    cur_header = []
    in_header = False
    for raw in lines:
        s = raw.strip()
        if not in_header and cur is None and s.startswith(".method"):
            in_header = True
            cur_header = [s]
            continue
        if in_header:
            cur_header.append(s)
            if " cil managed" in s:
                in_header = False
                # method is open; collect body until end-of-method marker
                cur = {"header": " ".join(cur_header), "lines": []}
            continue
        if cur is not None:
            m = END_RE.match(raw)
            if m:
                key = m.group(1).strip()
                body = cur["lines"]
                notes = []
                for idx, ln in enumerate(body):
                    if NOTE_TOKEN in ln:
                        msg = None
                        for j in range(idx - 1, -1, -1):
                            lm = LDSTR_RE.match(body[j].strip())
                            if lm:
                                msg = unescape_il_string(lm.group(1))
                                break
                        notes.append({"msg": msg, "cat": categorize(msg),
                                      "addr": extract_address(msg),
                                      "il_offset": ln.strip().split(":")[0]})
                insns = sum(1 for ln in body if re.match(r'^\s*IL_[0-9A-Fa-f]+:', ln))
                methods.append({
                    "key": key,
                    "il_instructions": insns,
                    "notes": notes,
                    "note_count": len(notes),
                    "header": cur["header"],
                })
                cur = None
                cur_header = []
                continue
            cur["lines"].append(raw)
    # handle unclosed (should not happen)
    if cur is not None:
        methods.append({"key": "(unclosed)", "il_instructions": 0, "notes": [],
                        "note_count": 0, "header": cur["header"]})
    return methods


def summarize(methods):
    cats = collections.Counter()
    addr_cat = {}
    addr_counts = collections.Counter()
    with_notes = 0
    warn_msgs = collections.Counter()
    for m in methods:
        if m["note_count"]:
            with_notes += 1
        for n in m["notes"]:
            cats[n["cat"]] += 1
            if n["cat"] == "Warning":
                warn_msgs[n["msg"]] += 1
            if n["addr"]:
                addr_counts[n["addr"]] += 1
                addr_cat.setdefault(n["addr"], collections.Counter())[n["cat"]] += 1
    worst = sorted(methods, key=lambda m: (-m["note_count"], m["key"]))[:15]
    return {
        "methods_total": len(methods),
        "methods_with_note": with_notes,
        "methods_without_note": len(methods) - with_notes,
        "note_calls": sum(cats.values()),
        "note_categories": dict(cats.most_common()),
        "unresolved_addresses": {
            a: {"uses": addr_counts[a],
                "categories": dict(addr_cat[a].most_common())}
            for a in sorted(addr_counts)
        },
        "unresolved_address_count": len(addr_counts),
        "worst_methods": [
            {"key": m["key"], "notes": m["note_count"],
             "categories": dict(collections.Counter(n["cat"] for n in m["notes"]).most_common()),
             "il_instructions": m["il_instructions"]}
            for m in worst if m["note_count"]
        ],
        "top_warning_messages": dict(warn_msgs.most_common(8)),
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: parse_il.py <dump.il.txt> [--json]")
    ms = parse_il(sys.argv[1])
    sm = summarize(ms)
    if "--json" in sys.argv:
        print(json.dumps({"summary": sm, "methods": ms}, indent=1))
    else:
        print(json.dumps({k: v for k, v in sm.items() if k != "worst_methods"}, indent=1))
        print("worst:", [(w["key"], w["notes"]) for w in sm["worst_methods"][:10]])

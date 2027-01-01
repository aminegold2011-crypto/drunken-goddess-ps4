#!/usr/bin/env python3
"""Self-contained independent IL-loss spotcheck for the three tam16 targets.

Regenerates ILSpy-IL dumps from the recovered Assembly-CSharp.dll and counts
Cpp2ILHelpers::NoteDecompilerIssue calls per method, categories, and unresolved
native addresses. Used by agent-58 to independently validate the owner's
tam16/helpers/agent-52/il_loss_audit.json counts (not committed; counts are
saved in evidence/review/il_loss_spotcheck.json).
"""
import argparse
import collections
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

TARGETS = [
    ("Reception.Controllers.CommandExecutor", "CommandExecutor"),
    ("MassageTutorial", "MassageTutorial"),
    ("WRMY.Lobby.MeasureDetailPage", "MeasureDetailPage"),
]
LDSTR_RE = re.compile(r'^IL_[0-9A-Fa-f]+:\s*ldstr\s+"(.*)"\s*$')
END_RE = re.compile(r'^\s*\}\s*// end of method (.+?)\s*$')
NOTE_TOKEN = "Cpp2ILHelpers::NoteDecompilerIssue(string)"
ADDR_RE = re.compile(r'\b([0-9A-Fa-f]{8,16})\b')


def unescape(s):
    return s.replace('\\"', '"').replace("\\'", "'").replace('\\\\', '\\')


def categorize(msg):
    if msg is None:
        return "(no-message)"
    s = msg.strip()
    for prefix, cat in [
        ("Method not found @", "Method not found @"),
        ("Unmanaged memory load", "Unmanaged memory load"),
        ("Warning", "Warning"),
        ("Indirect call", "Indirect call"),
        ("Indirect jump", "Indirect jump"),
        ("Unknown call target", "Unknown call target"),
        ("Not implemented instruction", "Not implemented instruction"),
        ("Invalid instruction", "Invalid instruction"),
    ]:
        if s.startswith(prefix):
            return cat
    return "other: " + s[:80]


def extract_addr(msg):
    if not msg:
        return None
    m = re.search(r'@([0-9A-Fa-f]{6,16})\b', msg)
    if m:
        return m.group(1).upper()
    m = re.search(r'\[([0-9A-Fa-f]{6,16})\]', msg)
    return m.group(1).upper() if m else None


def parse_il_text(text):
    methods = []
    cur = None
    header = []
    in_header = False
    for raw in text.splitlines():
        s = raw.strip()
        if not in_header and cur is None and s.startswith(".method"):
            in_header = True
            header = [s]
            continue
        if in_header:
            header.append(s)
            if " cil managed" in s:
                in_header = False
                cur = []
            continue
        if cur is not None:
            m = END_RE.match(raw)
            if m:
                notes = []
                for idx, ln in enumerate(cur):
                    if NOTE_TOKEN in ln:
                        msg = None
                        for j in range(idx - 1, -1, -1):
                            lm = LDSTR_RE.match(cur[j].strip())
                            if lm:
                                msg = unescape(lm.group(1))
                                break
                        notes.append({"msg": msg, "cat": categorize(msg), "addr": extract_addr(msg)})
                methods.append({"key": m.group(1).strip(), "notes": notes})
                cur = None
                header = []
                continue
            cur.append(raw)
    return methods


def summarize(methods):
    cats = collections.Counter()
    addrs = collections.Counter()
    with_notes = 0
    per_method = []
    for m in methods:
        if m["notes"]:
            with_notes += 1
        for n in m["notes"]:
            cats[n["cat"]] += 1
            if n["addr"]:
                addrs[n["addr"]] += 1
        per_method.append((m["key"], len(m["notes"])))
    worst = sorted(per_method, key=lambda kv: (-kv[1], kv[0]))[:8]
    return {
        "methods_total": len(methods),
        "methods_with_note": with_notes,
        "notes_total": sum(cats.values()),
        "categories": dict(cats.most_common()),
        "unresolved_address_count": len(addrs),
        "worst_methods": worst,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dll", default=r"C:\taming\GameAssemblies\Assembly-CSharp.dll")
    ap.add_argument("--ilspycmd", default=r"C:\taming\ilspycmd\ilspycmd.cmd")
    ap.add_argument("--out", default="il_loss_spotcheck_counts.json")
    args = ap.parse_args()
    dll = Path(args.dll)
    dll_sha = hashlib.sha256(dll.read_bytes()).hexdigest()
    out = {"assembly_csharp_dll": {"bytes": dll.stat().st_size, "sha256": dll_sha}, "targets": {}}
    with tempfile.TemporaryDirectory() as td:
        for typename, short in TARGETS:
            dump = Path(td) / (short + ".il.txt")
            with open(dump, "wb") as f:
                r = subprocess.run([args.ilspycmd, "-il", "-t", typename, str(dll)],
                                   stdout=f, stderr=subprocess.PIPE)
            if r.returncode != 0:
                raise SystemExit("ilspycmd failed for %s: %s" % (typename, r.stderr[-500:]))
            methods = parse_il_text(dump.read_text(encoding="utf-8", errors="replace"))
            out["targets"][short] = {
                "il_dump_bytes": dump.stat().st_size,
                "il_dump_sha256": hashlib.sha256(dump.read_bytes()).hexdigest(),
                "summary": summarize(methods),
            }
    Path(args.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

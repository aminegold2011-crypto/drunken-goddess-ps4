#!/usr/bin/env python3
"""Per-method IL inventory for DemoShowcase (recovered Assembly-CSharp.dll IL dump).

Input: filtered class IL extracted from ilspycmd 11.3.0.10298 `-il` dump of
GameAssemblies/Assembly-CSharp.dll (3,726,848 B, sha256 7ab81697...).
Line numbers emitted are relative to the filtered class IL (same convention as
agent-18 evidence: Build = lines 6493-10498) plus full-dump lines (+42704 offset).
"""
import json, re, sys, hashlib
from pathlib import Path

IL = Path(r"C:\taming\_xfer\DemoShowcase.class.il.txt")
FULL_OFFSET = 42704  # full-dump line = filtered line + offset (class starts full 42705 = filtered 1)

RE_NOTE = re.compile(r'Not[A-Za-z]*Note|Cpp2ILHelpers::NoteDecompilerIssue')
RE_METHOD_NAME = re.compile(r'\} // end of method (.+)$')
RE_RVA = re.compile(r'// Method begins at RVA (0x[0-9a-fA-F]+)')
RE_CODESIZE = re.compile(r'// Code size: (\d+) \(0x([0-9a-fA-F]+)\)')
RE_HDR = re.compile(r'// Header size: (\d+)')
RE_IL = re.compile(r'^\s+IL_[0-9A-Fa-f]{4}: (.*)$')
RE_LDSTR = re.compile(r'ldstr "((?:[^"\\]|\\.)*)"')
RE_CALL = re.compile(r'\bcall(virt)?\s+(.+)$')
RE_SWITCH = re.compile(r'^\s*switch \(')


def classify_note(s: str) -> str:
    if s.startswith("Method not found @"):
        return "unresolved_call"
    if s.startswith("Unmanaged memory load"):
        return "unmanaged_load"
    if s.startswith("Indirect jump"):
        return "indirect_jump"
    if s.startswith("Invalid instruction"):
        return "invalid_instruction"
    return "other_note"


def main():
    lines = IL.read_text(encoding="utf-8", errors="replace").splitlines()
    methods = []
    cur = None
    in_locals = False
    local_count = 0
    for idx, line in enumerate(lines, start=1):
        m = re.match(r'^\s*\.method\b(.*)$', line)
        if m and cur is None:
            cur = {
                "start_line": idx,
                "full_start_line": idx + FULL_OFFSET,
                "header_lines": [line.strip()],
                "rva": None,
                "header_size": None,
                "code_size": None,
                "il_lines": 0,
                "calls": [],
                "ldstr_normal": [],
                "notes": {"unresolved_call": 0, "unmanaged_load": 0, "indirect_jump": 0, "invalid_instruction": 0, "other_note": 0},
                "note_strings": [],
                "switches": 0,
                "branches": 0,
            }
            in_locals = False
            continue
        if cur is not None and cur["code_size"] is None and "{" not in line:
            cur["header_lines"].append(line.strip())
        if cur is not None:
            if line.strip() == ".locals init (":
                in_locals = True
                local_count = 0
            elif in_locals:
                if line.strip() == ")":
                    in_locals = False
                    cur["locals"] = local_count
                elif re.match(r'^\s*\[\d+\]', line):
                    local_count += 1
            mr = RE_RVA.search(line)
            if mr:
                cur["rva"] = mr.group(1)
            mc = RE_CODESIZE.search(line)
            if mc:
                cur["code_size"] = int(mc.group(1))
            mh = RE_HDR.search(line)
            if mh:
                cur["header_size"] = int(mh.group(1))
            mi = RE_IL.match(line)
            if mi:
                cur["il_lines"] += 1
                ins = mi.group(1).strip()
                if ins.startswith("ldstr "):
                    ms = RE_LDSTR.search(ins)
                    if ms:
                        s = ms.group(1)
                        cat = classify_note(s)
                        if cat != "other_note" or "Note" in s or s.startswith("Unres") or s.startswith("Invalid"):
                            # note payloads are ldstr immediately followed by NoteDecompilerIssue call;
                            # classify by known prefixes
                            k = classify_note(s)
                            if s.startswith("Unmanaged") or s.startswith("Indirect") or s.startswith("Invalid") or s.startswith("Method not found"):
                                cur["notes"][k] += 1
                                cur["note_strings"].append(s)
                            else:
                                cur["ldstr_normal"].append(s)
                        else:
                            cur["ldstr_normal"].append(s)
                elif ins.startswith("call ") or ins.startswith("callvirt "):
                    mc2 = RE_CALL.search(ins)
                    if mc2:
                        tgt = mc2.group(2).strip()
                        if "NoteDecompilerIssue" not in tgt:
                            cur["calls"].append(tgt)
                elif ins.startswith("switch"):
                    cur["switches"] += 1
                elif ins.startswith("br") or ins.startswith("leave"):
                    cur["branches"] += 1
            me = RE_METHOD_NAME.search(line)
            if me:
                cur["name"] = me.group(1)
                cur["end_line"] = idx
                cur["full_end_line"] = idx + FULL_OFFSET
                # signature normalized
                sig = " ".join(cur["header_lines"])
                cur["signature"] = re.sub(r'\s+', ' ', sig).strip()
                cur["display_name"] = cur["name"]
                del cur["header_lines"]
                methods.append(cur)
                cur = None
    # If a .method header never closed (shouldn't), drop
    out = {
        "source_il": str(IL),
        "il_sha256": hashlib.sha256(IL.read_bytes()).hexdigest(),
        "line_count": len(lines),
        "method_count": len(methods),
        "methods": methods,
        "totals": {
            "il_lines": sum(m["il_lines"] for m in methods),
            "unresolved_call": sum(m["notes"]["unresolved_call"] for m in methods),
            "unmanaged_load": sum(m["notes"]["unmanaged_load"] for m in methods),
            "indirect_jump": sum(m["notes"]["indirect_jump"] for m in methods),
            "invalid_instruction": sum(m["notes"]["invalid_instruction"] for m in methods),
            "other_note": sum(m["notes"]["other_note"] for m in methods),
        },
    }
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("demoshowcase_il_inventory.json")
    dest.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out["totals"]))
    print(f"methods={len(methods)} -> {dest}")
    for m in methods:
        n = sum(m["notes"].values())
        print(f"{m['name']:<70} RVA {m['rva'] or '-':<10} code {m['code_size']!s:>6} il {m['il_lines']:>5} notes {n:>3} "
              f"(unres {m['notes']['unresolved_call']}, unm {m['notes']['unmanaged_load']}, ind {m['notes']['indirect_jump']}) lines {m['start_line']}-{m['end_line']}")


if __name__ == "__main__":
    main()

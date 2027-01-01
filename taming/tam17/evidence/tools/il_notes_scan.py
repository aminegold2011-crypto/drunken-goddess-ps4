#!/usr/bin/env python3
import collections, json, os, re, sys

def scan(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    note_calls = 0
    cats = collections.Counter()
    raw_strings = collections.Counter()
    methods = 0
    for i, l in enumerate(lines):
        if re.match(r"^\s*\.method\b", l):
            methods += 1
        if "NoteDecompilerIssue" in l and "call" in l:
            note_calls += 1
            s = "<none>"
            for j in range(i - 1, max(-1, i - 8), -1):
                m = re.search(r'ldstr "(.*)"', lines[j])
                if m:
                    s = m.group(1)
                    break
            raw_strings[s.split(":")[0][:60]] += 1
            if s.startswith("Unmanaged memory load"):
                cats["unmanaged_memory_load"] += 1
            elif s.startswith("Method not found @"):
                cats["method_not_found_address"] += 1
            elif s.startswith("Not implemented instruction"):
                cats["not_implemented_instruction"] += 1
            elif "non empty stack" in s or "non-empty stack" in s:
                cats["warning_non_empty_stack_at_method_end"] += 1
            elif "warning" in s.lower():
                cats["warning_other"] += 1
            elif "Indirect" in s or "indirect" in s:
                cats["indirect_" + ("jump" if "jump" in s.lower() else "call")] += 1
            elif "unknown" in s.lower() or "Unknown" in s:
                cats["unknown_call_target_operand"] += 1
            else:
                cats["OTHER:" + s[:60]] += 1
    return {"methods": methods, "note_calls": note_calls, "categories": dict(cats),
            "raw_prefixes": dict(raw_strings)}

if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(p)
        print(json.dumps(scan(p), indent=1))

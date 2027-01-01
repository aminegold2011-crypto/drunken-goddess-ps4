import re, json, sys
il_path = sys.argv[1] if len(sys.argv)>1 else r"C:\dgps4-a51\work\tam15\refs_il_FacePartTransitions.il.u8.txt"
src_path = sys.argv[2] if len(sys.argv)>2 else r"C:\dgps4-a51\work\tam15\final\FacePartTransitions.cs"
out_path = sys.argv[3] if len(sys.argv)>3 else ""
raw = open(il_path, "rb").read()
if b"\x00" in raw[:200]:
    txt = raw.decode("utf-16-le", errors="replace")
else:
    txt = raw.decode("utf-8", errors="replace")
lines = txt.splitlines()
methods = []
i = 0
while i < len(lines):
    s = lines[i].strip()
    if s.startswith(".method "):
        sig_lines = [s]
        j = i + 1
        while j < len(lines) and not lines[j].strip().startswith("{"):
            sig_lines.append(lines[j].strip()); j += 1
        sig = " ".join(sig_lines)
        m = re.search(r"'?([A-Za-z_<][\w<>`\.]*)'?\s*\(", sig)
        name = m.group(1) if m else "?"
        depth = 0; k = j; notes = []; il_count = 0
        while k < len(lines):
            l = lines[k]
            depth += l.count("{") - l.count("}")
            if re.search(r"IL_[0-9a-f]+:", l): il_count += 1
            nm = re.search(r'ldstr "([^"]*(?:Unmanaged memory load|Method not found|Warning|Not implemented)[^"]*)"', l)
            if nm:
                msg = nm.group(1)
                if msg.startswith("Method not found"): cat = "unresolved_call"
                elif msg.startswith("Unmanaged memory load"): cat = "unmanaged_load"
                elif msg.startswith("Warning"): cat = "stack_warning"
                elif msg.startswith("Not implemented"): cat = "not_implemented"
                else: cat = "other"
                notes.append({"il_line": k+1, "category": cat, "message": msg})
            if l.strip().startswith("}") and depth == 0 and k > j:
                break
            k += 1
        methods.append({"method": name, "il_lines": il_count, "note_sites": len(notes), "notes": notes})
        i = k + 1
    else:
        i += 1
src = open(src_path, encoding="utf-8").read() if src_path else ""
summary = {
  "il_file": il_path, "source_file": src_path,
  "method_count": len(methods), "il_instructions_total": sum(m["il_lines"] for m in methods),
  "note_sites_total": sum(m["note_sites"] for m in methods),
  "categories_total": {c: sum(1 for m in methods for n in m["notes"] if n["category"]==c) for c in ("unmanaged_load","unresolved_call","stack_warning","not_implemented","other")},
  "source_hypothesis_labels": src.count("HYPOTHESIS:"), "source_il_confirmed_labels": src.count("IL-confirmed"),
  "methods": methods,
}
print(json.dumps({k:v for k,v in summary.items() if k!="methods"}, indent=1))
for m in methods: print(f'{m["method"]:28s} il={m["il_lines"]:4d} notes={m["note_sites"]:2d}')
if out_path:
    json.dump(summary, open(out_path,"w",encoding="utf-8"), indent=1)


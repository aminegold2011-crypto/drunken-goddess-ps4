#!/usr/bin/env python3
"""agent-43 tam24 semantic / fake-clean audit of wave-3 overrides.

Compares each wave-3 override against:
  - baseline_wave3 (wave-3 clean merged baseline after tam13)
  - raw388 (Cpp2IL baseline)
  - ilspy_all (ILSpy 11.x full decompile of recovered Assembly-CSharp.dll)
Flags: dropped members (methods/properties/fields/nested types), dropped
[SerializeField]/public fields, trivialized bodies (empty / constant-return /
NotImplemented where ILSpy has real logic), suspicious placeholder tokens,
missing HYPOTHESIS labels on inferred-looking code, class base-list changes.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(r"C:\dgps4-a43\work\tam24_a43")
BASE = Path(r"C:\taming\baseline_wave3")
RAW = Path(r"C:\taming\raw388")
ILSPY = Path(r"C:\taming\ilspy_all")

MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
SUSPICIOUS = [
    "NotImplementedException", "NotSupportedException", "TODO", "FIXME", "XXX",
    "placeholder", "Placeholder", "PLACEHOLDER", "stub", "Stub", "STUB",
    "throw new Exception", "#pragma warning", "#if false", "#if FALSE",
    "do not use", "DO NOT USE", "unimplemented", "Unimplemented",
]


def strip_comments_strings(text):
    """Return code with comments and string/char literal contents blanked (newlines kept)."""
    out = []
    i, n = 0, len(text)
    mode = None  # None, 'line', 'block', 'str', 'char', 'vstr', 'raw'
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if mode is None:
            if c == "/" and nxt == "/":
                mode = "line"; out.append("  "); i += 2; continue
            if c == "/" and nxt == "*":
                mode = "block"; out.append("  "); i += 2; continue
            if c == '"':
                # verbatim / raw prefix handled by caller heuristic
                if i > 0 and text[i - 1] == "@":
                    mode = "vstr"
                elif i > 0 and text[i - 1] == "$" and text[i - 2:i] == '"""':
                    mode = "raw"
                else:
                    mode = "str"
                out.append('"'); i += 1; continue
            if c == "'":
                mode = "char"; out.append("'"); i += 1; continue
            out.append(c); i += 1
        elif mode == "line":
            if c == "\n":
                mode = None; out.append("\n")
            else:
                out.append(" ")
            i += 1
        elif mode == "block":
            if c == "*" and nxt == "/":
                mode = None; out.append("  "); i += 2; continue
            out.append("\n" if c == "\n" else " "); i += 1
        elif mode in ("str", "char"):
            q = '"' if mode == "str" else "'"
            if c == "\\":
                out.append("  "); i += 2; continue
            if c == q:
                mode = None; out.append(q)
            else:
                out.append("\n" if c == "\n" else " ")
            i += 1
        elif mode == "vstr":
            if c == '"':
                if nxt == '"':
                    out.append("  "); i += 2; continue
                mode = None; out.append('"')
            else:
                out.append("\n" if c == "\n" else " ")
            i += 1
        elif mode == "raw":
            out.append("\n" if c == "\n" else " ")
            i += 1
    return "".join(out)


def match_brace(code, start):
    """start at index of '{', return index of matching '}' or len-1."""
    depth = 0
    for i in range(start, len(code)):
        ch = code[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
    return len(code) - 1


def find_types(code):
    """Return list of dict(name, kind, bases, header, body_start, body_end)."""
    types = []
    for m in re.finditer(r"\b(class|struct|interface|enum)\s+(\w+)", code):
        kind, name = m.group(1), m.group(2)
        # find the opening brace after header (skip generics/constraints/base list)
        j = m.end()
        # skip anything until '{' or ';'
        k = j
        while k < len(code) and code[k] not in "{;":
            k += 1
        if k >= len(code) or code[k] == ";":
            continue
        end = match_brace(code, k)
        header = " ".join(code[m.start():k].split())
        types.append({"kind": kind, "name": name, "header": header, "body_start": k + 1, "body_end": end, "decl_pos": m.start()})
    return types


def split_members(code, t):
    """Split a type body into top-level member segments."""
    members = []
    i = t["body_start"]
    end = t["body_end"]
    n = len(code)

    def skip_ws_comments(j):
        while j < end:
            if code[j] in " \t\r\n":
                j += 1
            elif code[j] == ";":
                j += 1
            else:
                break
        return j

    i = skip_ws_comments(i)
    while i < end:
        # find next top-level terminator: '{', '=>', or ';' at depth 0
        # but need balancing for parens/brackets and angle generics roughly
        j = i
        paren = bracket = 0
        seg_end = None
        term = None
        while j < end:
            ch = code[j]
            if ch == "(":
                paren += 1
            elif ch == ")":
                paren = max(0, paren - 1)
            elif ch == "[":
                bracket += 1
            elif ch == "]":
                bracket = max(0, bracket - 1)
            elif paren == 0 and bracket == 0:
                if ch == "{":
                    # could be property/method/type/initializer
                    b_end = match_brace(code, j)
                    # check for `= { ... }` array initializer or `{ get; set; } = x;`
                    # find what follows
                    after = b_end + 1
                    while after < end and code[after] in " \t\r\n":
                        after += 1
                    head = code[i:j].strip()
                    if "=" in head and "(" not in head.split("=")[-1] and not re.search(r"(=>|\bget\b|\bset\b|\badd\b|\bremove\b|\binit\b)", head):
                        # field initializer with braces: continue until ';'
                        j = after
                        continue
                    term = "block"
                    seg_end = j
                    body_start, body_end = j + 1, b_end
                    # fields like auto-props/properties with initializer: consume trailing = ... ;
                    k = after
                    if k < end and code[k] == "=":
                        while k < end and code[k] != ";":
                            if code[k] == "{":
                                k = match_brace(code, k) + 1
                            else:
                                k += 1
                        k += 1
                    elif k < end and code[k] == ";":
                        k += 1
                    members.append({"header": code[i:seg_end].strip(), "body": code[body_start:body_end], "body_kind": "block"})
                    i = skip_ws_comments(k)
                    break
                if ch == "=" and not (j + 1 < end and code[j + 1] == ">"):
                    # could be field initializer containing parens/braces; scan to ';'
                    k = j
                    while k < end and code[k] != ";":
                        if code[k] == "{":
                            k = match_brace(code, k) + 1
                        elif code[k] == "(":
                            # skip parens
                            k += 1
                        else:
                            k += 1
                    members.append({"header": code[i:k].strip(), "body": "", "body_kind": "field"})
                    i = skip_ws_comments(k + 1)
                    break
                if ch == ";":
                    h = code[i:j].strip()
                    if h:
                        members.append({"header": h, "body": "", "body_kind": "semi"})
                    i = skip_ws_comments(j + 1)
                    break
            j += 1
        else:
            h = code[i:end].strip()
            if h:
                members.append({"header": h, "body": "", "body_kind": "tail"})
            break
    return members


MODS = r"(?:public|private|protected|internal|static|readonly|const|virtual|override|sealed|abstract|extern|unsafe|async|new|partial|volatile|ref|event|delegate)"


def parse_member(m, type_name):
    h = m["header"]
    h_clean = re.sub(r"\[[^\]]*\]", " ", h)  # drop attributes
    h_clean = " ".join(h_clean.split())
    info = {"header": h, "body": m["body"], "body_kind": m["body_kind"], "name": None, "kind": None}
    if not h_clean:
        return None
    if "delegate " in h_clean:
        info["kind"] = "delegate"; info["name"] = h_clean.split("(")[0].split()[-1]; return info
    if re.search(r"\b(class|struct|enum|interface)\b", h_clean):
        info["kind"] = "nested_type"; info["name"] = h_clean.split("(")[0].split()[-1]; return info
    # method / constructor?  Find a '(' not preceded by '=' etc.
    # ignore attributes already removed
    pidx = h_clean.find("(")
    if "operator" in h_clean and pidx > 0:
        info["kind"] = "method"; info["name"] = "operator " + h_clean[h_clean.find("operator"):pidx].strip(); return info
    if pidx > 0:
        # Heuristic: method if what precedes '(' ends with an identifier and doesn't contain '=' after it
        # or ends with '>' generics.  Property indexers: "this[" not '('
        pre = h_clean[:pidx].strip()
        # field initializer with method call: "int x = Foo(" -> pre contains '='
        if "=" not in pre and not re.search(r"\bnew\b", pre):
            ident = re.findall(r"[A-Za-z_]\w*", pre)
            # remove modifiers
            while ident and ident[-1] in MODS.split("|"):
                ident.pop()
            # handle explicit interface "IFoo.Bar" -> last ident is name
            if ident:
                info["kind"] = "method"
                info["name"] = ident[-1]
                # params
                d = 0; q = pidx
                while q < len(h_clean):
                    if h_clean[q] == "(": d += 1
                    elif h_clean[q] == ")":
                        d -= 1
                        if d == 0: break
                    q += 1
                info["params"] = h_clean[pidx + 1:q]
                info["is_ctor"] = (info["name"] == type_name)
                info["is_static"] = bool(re.search(r"\bstatic\b", pre))
                info["is_public"] = bool(re.search(r"\bpublic\b", pre))
                info["is_private"] = bool(re.search(r"\bprivate\b", pre))
                info["return_type"] = " ".join([w for w in pre.split() if w not in MODS.split("|") and not w.startswith("[")][:-1])
                return info
    # property with block body: header ends with identifier (possibly "") and body has get/set
    if m["body_kind"] == "block":
        # property or event with accessors?
        if re.search(r"\b(get|set|init|add|remove)\b", m["body"]):
            toks = re.findall(r"[A-Za-z_]\w*", h_clean)
            while toks and toks[-1] in MODS.split("|"):
                toks.pop()
            if toks:
                info["kind"] = "property"; info["name"] = toks[-1]
                info["is_static"] = bool(re.search(r"\bstatic\b", h_clean))
                info["is_public"] = bool(re.search(r"\bpublic\b", h_clean))
                info["is_private"] = bool(re.search(r"\bprivate\b", h_clean))
                return info
        info["kind"] = "other_block"; return info
    # field or expression-bodied property (body_kind semi/tail or expression)
    # expression-bodied method was caught? header "public int Foo()" then '=>' not handled in splitter (we only terminate at ';')
    # check '=>' in header: expression-bodied method/property
    if "=>" in h_clean:
        left = h_clean.split("=>", 1)[0].strip()
        if "(" in left and "=" in left:
            pass
        # expression body is stored in body? splitter treats '=> x;' as semi with header including =>
        base = h_clean
        if "(" in base.split("=>")[0]:
            pre = base[:base.find("(")].strip()
            ident = re.findall(r"[A-Za-z_]\w*", pre)
            while ident and ident[-1] in MODS.split("|"):
                ident.pop()
            if ident:
                info["kind"] = "method"; info["name"] = ident[-1]; info["expression_bodied"] = True
                info["is_static"] = bool(re.search(r"\bstatic\b", pre))
                info["is_public"] = bool(re.search(r"\bpublic\b", pre))
                info["is_private"] = bool(re.search(r"\bprivate\b", pre))
                info["body"] = base.split("=>", 1)[1]
                return info
        toks = re.findall(r"[A-Za-z_]\w*", base.split("=")[0])
        while toks and toks[-1] in MODS.split("|"):
            toks.pop()
        if toks:
            info["kind"] = "property"; info["name"] = toks[-1]; info["expression_bodied"] = True
            info["is_static"] = bool(re.search(r"\bstatic\b", base))
            info["is_public"] = bool(re.search(r"\bpublic\b", base))
            info["is_private"] = bool(re.search(r"\bprivate\b", base))
            info["body"] = base.split("=>", 1)[1]
            return info
    # field
    left = h_clean.split("=", 1)[0].strip()
    toks = re.findall(r"[A-Za-z_]\w*", left)
    while toks and toks[-1] in MODS.split("|"):
        toks.pop()
    if len(toks) >= 2:
        info["kind"] = "field"; info["name"] = toks[-1]
        info["type"] = toks[-2]
        info["is_public"] = bool(re.search(r"\bpublic\b", h_clean))
        info["is_static"] = bool(re.search(r"\bstatic\b", h_clean))
        info["serialized"] = bool(re.search(r"\[SerializeField\]", h)) or info["is_public"]
        info["attrs"] = re.findall(r"\[[^\]]*\]", h)
        return info
    if len(toks) == 1:
        info["kind"] = "field"; info["name"] = toks[0]; info["is_public"] = bool(re.search(r"\bpublic\b", h_clean)); info["serialized"] = info["is_public"] or bool(re.search(r"\[SerializeField\]", h))
        return info
    info["kind"] = "unknown"
    return info


def strip_body_noise(b):
    return text_norm(b)


def text_norm(s):
    return re.sub(r"\s+", " ", s).strip()


def classify_body(body, info):
    b = text_norm(body)
    if info.get("expression_bodied"):
        b = text_norm(info["body"])
    if b in ("", "{}", "{ }"):
        return "empty"
    b2 = b.strip("{} ").strip()
    if b2 == "":
        return "empty"
    if re.fullmatch(r"return\s+(null|default(\([^)]*\))?|0[fFdDmM]?|0|false|true|-1|1|\"\"|string\.Empty)\s*;", b2):
        return "return_const:" + b2
    if re.fullmatch(r"throw\s+new\s+(NotImplementedException|NotSupportedException|Exception)\s*\([^)]*\)\s*;", b2):
        return "throw_stub:" + b2
    if re.fullmatch(r"return\s*;", b2):
        return "return_void"
    if re.fullmatch(r"(base\.\w+\([^)]*\)\s*;|/\*\*/)", b2):
        return "base_call"
    # expression-bodied single constant
    if info.get("expression_bodied") and re.fullmatch(r"(null|default|0|false|true|\"\"|string\.Empty)", b.strip()):
        return "return_const:" + b.strip()
    return "normal"


def analyze(text):
    code = strip_comments_strings(text)
    types = find_types(code)
    result = {"types": [], "methods": {}, "fields": {}, "properties": {}, "classes": [], "member_counts": {}}
    seen_ctor = {}
    for t in types:
        if t["kind"] == "enum":
            continue
        result["classes"].append({"name": t["name"], "header": t["header"]})
        members = split_members(code, t)
        for m in members:
            info = parse_member(m, t["name"])
            if not info:
                continue
            k = info["kind"]
            result["member_counts"][k] = result["member_counts"].get(k, 0) + 1
            if k in ("method",):
                key = f"{t['name']}.{info['name']}"
                if info.get("is_ctor"):
                    key = f"{t['name']}..ctor"
                seen_ctor[key] = seen_ctor.get(key, 0) + 1
                if seen_ctor[key] > 1:
                    key += f"#{seen_ctor[key]}"
                info["owner"] = t["name"]
                info["trivial"] = classify_body(info["body"], info)
                info["body_len"] = len(text_norm(info["body"]))
                info["plain_body"] = text_norm(info["body"]) if not info.get("is_ctor") else ""
                info["stub_body"] = info["plain_body"]
                result["methods"][key] = info
            elif k == "field":
                key = f"{t['name']}.{info['name']}"
                result["fields"][key] = info
            elif k == "property":
                key = f"{t['name']}.{info['name']}"
                info["owner"] = t["name"]
                info["trivial"] = classify_body(info["body"], info)
                info["body_len"] = len(text_norm(info["body"]))
                result["properties"][key] = info
    # enum member extraction (names only) for const checks
    result["enum_names"] = re.findall(r"\benum\s+(\w+)", code)
    return result


def find_ilspy(rel):
    cand = ILSPY / rel
    if cand.exists():
        return cand
    name = Path(rel).name
    dirp = Path(rel).parent
    # ilspy_all flattens dirs with dots: e.g. Lobby/DateSkip -> Lobby.DateSkip, WRMY/Opening -> WRMY.Opening
    if str(dirp) != ".":
        dotdir = ILSPY / ".".join(dirp.parts) / name
        if dotdir.exists():
            return dotdir
    hits = list(ILSPY.rglob(name))
    if len(hits) == 1:
        return hits[0]
    if hits:
        # prefer same suffix
        for h in hits:
            if h.as_posix().endswith("/".join(dirp.parts) + "/" + name):
                return h
        return hits[0]
    return None


COMPILER_GEN = re.compile(r"<|>|d__|DisplayClass|BackingField|^__")


def main():
    idx = json.loads((ROOT / "override_index.json").read_text())
    out = {}
    for rel, tasks in sorted(idx.items()):
        task = tasks[0]
        op = ROOT / "overrides" / task / rel
        ov = op.read_text(encoding="utf-8", errors="replace")
        bt = (BASE / rel).read_text(encoding="utf-8", errors="replace")
        rt = (RAW / rel).read_text(encoding="utf-8", errors="replace")
        ip = find_ilspy(rel)
        it = ip.read_text(encoding="utf-8", errors="replace") if ip else ""
        ao, ab, ar, ai = analyze(ov), analyze(bt), analyze(rt), (analyze(it) if it else None)
        st = {
            "task": task,
            "sha256": __import__("hashlib").sha256(op.read_bytes()).hexdigest(),
            "bytes": op.stat().st_size,
            "lines": ov.count("\n") + 1,
            "base_bytes": (BASE / rel).stat().st_size,
            "base_lines": bt.count("\n") + 1,
            "raw_lines": rt.count("\n") + 1,
            "ilspy_path": str(ip) if ip else None,
            "ilspy_lines": (it.count("\n") + 1) if it else None,
            "markers": {m: ov.count(m) for m in MARKERS},
            "markers_total": sum(ov.count(m) for m in MARKERS),
            "hard_markers": sum(ov.count(m) for m in HARD_MARKERS),
            "hypothesis_lines": len(re.findall(r"(?im)^.*HYPOTHESIS.*$", ov)),
            "hypothesis_any": len(re.findall(r"HYPOTHESIS", ov, re.I)),
            "has_recovered_header": ("Assembly-CSharp" in ov) or ("Recovered" in ov[:4000]) or ("recovered" in ov[:4000]),
            "rva_refs": len(re.findall(r"\b0x[0-9a-fA-F]{4,}\b", ov)),
            "suspicious": {s: ov.count(s) for s in SUSPICIOUS if ov.count(s)},
            "classes_override": [c["name"] for c in ao["classes"]],
            "classes_base": [c["name"] for c in ab["classes"]],
            "classes_ilspy": [c["name"] for c in ai["classes"]] if ai else None,
            "class_header_diff": [],
            "methods_override": len(ao["methods"]),
            "methods_base": len(ab["methods"]),
            "methods_ilspy": len(ai["methods"]) if ai else None,
            "fields_override": len(ao["fields"]),
            "fields_base": len(ab["fields"]),
            "fields_ilspy": len(ai["fields"]) if ai else None,
            "missing_methods_vs_base": [],
            "missing_methods_vs_ilspy": [],
            "missing_fields_vs_base": [],
            "missing_fields_vs_ilspy": [],
            "missing_serialized_vs_base": [],
            "missing_serialized_vs_ilspy": [],
            "trivial_stubs": [],
            "missing_properties_vs_ilspy": [],
            "missing_properties_vs_base": [],
            "notes": [],
        }
        # class header diffs
        bmap = {c["name"]: c["header"] for c in ab["classes"]}
        imap = {c["name"]: c["header"] for c in ai["classes"]} if ai else {}
        for c in ao["classes"]:
            n = c["name"]
            if n in bmap and text_norm(bmap[n]) != text_norm(c["header"]):
                st["class_header_diff"].append({"type": n, "base": bmap[n], "override": c["header"]})
            if n in imap and text_norm(imap[n]) != text_norm(c["header"]):
                # ignore generic constraint formatting differences
                if text_norm(imap[n]).replace(" ", "") != text_norm(c["header"]).replace(" ", ""):
                    st["class_header_diff"].append({"type": n, "ilspy": imap[n], "override": c["header"]})
        # missing classes (non compiler generated)
        for n in bmap:
            if COMPILER_GEN.search(n):
                continue
            if n not in st["classes_override"]:
                st["notes"].append(f"class_missing_vs_base:{n}")
        for n in imap:
            if COMPILER_GEN.search(n):
                continue
            if n not in st["classes_override"]:
                st["notes"].append(f"class_missing_vs_ilspy:{n}")
        # methods
        for key, m in ab["methods"].items():
            if COMPILER_GEN.search(key):
                continue
            if key not in ao["methods"]:
                st["missing_methods_vs_base"].append(key)
        if ai:
            for key, m in ai["methods"].items():
                if COMPILER_GEN.search(key):
                    continue
                if key not in ao["methods"]:
                    st["missing_methods_vs_ilspy"].append(key)
        # fields
        for key, f in ab["fields"].items():
            if COMPILER_GEN.search(key):
                continue
            if key not in ao["fields"]:
                st["missing_fields_vs_base"].append(key)
                if f.get("serialized") and not f.get("is_static"):
                    st["missing_serialized_vs_base"].append(key)
        if ai:
            for key, f in ai["fields"].items():
                if COMPILER_GEN.search(key):
                    continue
                if key not in ao["fields"]:
                    st["missing_fields_vs_ilspy"].append(key)
                    if f.get("serialized") and not f.get("is_static"):
                        st["missing_serialized_vs_ilspy"].append(key)
        # properties
        for key in ab["properties"]:
            if COMPILER_GEN.search(key):
                continue
            if key not in ao["properties"]:
                st["missing_properties_vs_base"].append(key)
        if ai:
            for key in ai["properties"]:
                if COMPILER_GEN.search(key):
                    continue
                if key not in ao["properties"]:
                    st["missing_properties_vs_ilspy"].append(key)
        # trivial stubs compared to ilspy/base
        for key, m in ao["methods"].items():
            tr = m.get("trivial", "normal")
            if tr == "normal":
                continue
            ref_il = ai["methods"].get(key) if ai else None
            ref_b = ab["methods"].get(key)
            ref = ref_il or ref_b
            ref_body = text_norm(ref["body"]) if ref else ""
            ref_trivial = ref.get("trivial") if ref else None
            il_len = len(text_norm(ref_il["body"])) if ref_il else 0
            b_len = len(text_norm(ref_b["body"])) if ref_b else 0
            # computed property getters/setters in ilspy are trimmed when used by base? keep threshold
            if (ref_il and ref_il.get("trivial", "normal") == "normal" and il_len > 25) or (not ref_il and ref_b and ref_b.get("trivial", "normal") == "normal" and b_len > 25):
                st["trivial_stubs"].append({
                    "key": key, "override_trivial": tr,
                    "override_body": text_norm(m.get("body"))[:160],
                    "ilspy_body": (text_norm(ref_il["body"])[:300] if ref_il else None),
                    "ilspy_trivial": ref_il.get("trivial") if ref_il else None,
                    "base_trivial": ref_b.get("trivial") if ref_b else None,
                    "base_body": text_norm(ref_b["body"])[:200] if ref_b else None,
                })
        # properties trivialized
        for key, p in ao["properties"].items():
            if p.get("trivial", "normal") == "normal":
                continue
            ref_il = ai["properties"].get(key) if ai else None
            if ref_il and ref_il.get("trivial", "normal") == "normal" and len(text_norm(ref_il["body"])) > 25:
                st["trivial_stubs"].append({"key": key + " (property)", "override_trivial": p["trivial"], "override_body": text_norm(p["body"])[:160], "ilspy_body": text_norm(ref_il["body"])[:300], "ilspy_trivial": ref_il.get("trivial")})
        out[rel] = st
    (ROOT / "semantic_audit.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    # summary
    nf = 0
    print(f"audited {len(out)} overrides")
    for rel, s in out.items():
        flags = []
        if s["missing_methods_vs_ilspy"]: flags.append(f"missM={len(s['missing_methods_vs_ilspy'])}")
        if s["missing_methods_vs_base"]: flags.append(f"missMb={len(s['missing_methods_vs_base'])}")
        if s["missing_serialized_vs_ilspy"] or s["missing_serialized_vs_base"]: flags.append(f"missSer={len(s['missing_serialized_vs_ilspy'])}/{len(s['missing_serialized_vs_base'])}")
        if s["missing_fields_vs_ilspy"]: flags.append(f"missF={len(s['missing_fields_vs_ilspy'])}")
        if s["trivial_stubs"]: flags.append(f"trivial={len(s['trivial_stubs'])}")
        if s["suspicious"]: flags.append("SUSP=" + ",".join(s["suspicious"]))
        if s["markers_total"] or s["hard_markers"]: flags.append(f"mk={s['markers_total']}/hard={s['hard_markers']}")
        if s["class_header_diff"]: flags.append(f"hdr_diff={len(s['class_header_diff'])}")
        if s["notes"]: flags.append("notes=" + ",".join(s["notes"][:3]))
        if flags:
            nf += 1
            print(f"{s['task']} {rel}: " + " ".join(flags))
    print("files with flags:", nf, "/", len(out))


if __name__ == "__main__":
    main()

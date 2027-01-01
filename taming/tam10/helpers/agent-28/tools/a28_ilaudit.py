#!/usr/bin/env python3
"""agent-28 tam10: automated IL-vs-C# fact audit.

For every method in a Cpp2IL-recovered IL dump, compares the surviving IL facts
(ldstr literals, floating-point constants, field references, call targets,
integer constants) against the corresponding reconstructed override method body.
Flags IL facts that are absent from the override (possible dropped logic) and
literals/constants in the override that have no IL backing.
"""
import re, sys, json, os
from collections import OrderedDict
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

IL_DIR = r"C:\taming\il"
OVR_DIR = r"C:\Users\RDP\AppData\Local\Temp\opencode\tam10\taming\overrides\Assets\Scripts\Assembly-CSharp"

def parse_il(path):
    txt = open(path, encoding="utf-8", errors="replace").read()
    methods = OrderedDict()
    # split on '} // end of method '
    blocks = txt.split("} // end of method ")
    for i in range(len(blocks) - 1):
        head = blocks[i]
        # full name is at start of next block up to newline
        nxt = blocks[i + 1]
        fullname = nxt.split("\n", 1)[0].strip()
        start = head.rfind(".method ")
        if start < 0:
            continue
        blk = head[start:]
        if fullname in methods:
            fullname = fullname + "#dup"
        methods[fullname] = blk
    return methods

def il_facts(blk):
    strings = []
    lines = blk.splitlines()
    for li, ln in enumerate(lines):
        m = re.search(r'ldstr\s+"((?:[^"\\]|\\.)*)"', ln)
        if not m: continue
        nxt = lines[li+1] if li+1 < len(lines) else ""
        if "NoteDecompilerIssue" in nxt: continue
        strings.append(m.group(1))
    floats = []
    for m in re.finditer(r'ldc\.r4\s+(\S+)', blk):
        try: floats.append(float(m.group(1).rstrip("fF")))
        except: pass
    for m in re.finditer(r'ldc\.r8\s+(\S+)', blk):
        try: floats.append(float(m.group(1)))
        except: pass
    ints = []
    for m in re.finditer(r'ldc\.i4(?:\.s)?\s+(-?\d+)', blk):
        ints.append(int(m.group(1)))
    for m in re.finditer(r'ldc\.i4\.(m1|\d)', blk):
        v = m.group(1)
        ints.append(-1 if v == "m1" else int(v))
    calls = []
    for m in re.finditer(r'\b(call|callvirt|newobj)\s+.*?([A-Za-z0-9_.`\'<>\[\]]+)::([^\s(]+)', blk):
        calls.append(m.group(2).strip("'\"") + "::" + m.group(3).strip("'\""))
    fields = []
    for m in re.finditer(r'\b(ldfld|stfld|ldsfld|stsfld)\s+.*?([A-Za-z0-9_.`\'<>\[\]]+)::([^\s(]+)', blk):
        fields.append(m.group(2).strip("'\"") + "::" + m.group(3).strip("'\""))
    return strings, floats, ints, calls, fields

def norm_il_string(s):
    # format placeholders {0} / {0:...} -> {}
    s2 = re.sub(r'\{[^{}]*\}', '{}', s)
    return s2

def parse_cs_methods(txt):
    """Lightweight brace-aware parser: returns list of (class, name, params, body)."""
    out = []
    n = len(txt)
    stack = []  # (kind, name)
    i = 0
    decl_start = 0
    line_start = 0
    while i < n:
        c = txt[i]
        if c == '/' and i + 1 < n and txt[i + 1] == '/':
            j = txt.find("\n", i)
            i = n if j < 0 else j + 1
            continue
        if c == '/' and i + 1 < n and txt[i + 1] == '*':
            j = txt.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c == '"':
            # skip string literal (incl verbatim/interpolated)
            j = i - 1
            verbatim = False
            if j >= 0 and txt[j] == '@':
                verbatim = True; j -= 1
            if j >= 0 and txt[j] == '$':
                if j - 1 >= 0 and txt[j - 1] == '@':
                    verbatim = True; j -= 1
            i += 1
            while i < n:
                if txt[i] == '\\' and not verbatim:
                    i += 2; continue
                if txt[i] == '"':
                    if verbatim and i + 1 < n and txt[i + 1] == '"':
                        i += 2; continue
                    i += 1; break
                i += 1
            continue
        if c == "'":
            i += 1
            while i < n:
                if txt[i] == '\\': i += 2; continue
                if txt[i] == "'": i += 1; break
                i += 1
            continue
        if c == '{':
            decl = txt[decl_start:i]
            # trim leading whitespace/comments
            d = re.sub(r'/\*.*?\*/', '', decl, flags=re.S)
            d = re.sub(r'//[^\n]*', '', d).strip()
            kind = "block"; name = ""
            m = re.search(r'\b(class|struct|interface|enum)\s+([A-Za-z0-9_<>]+)', d)
            if m and '(' not in d.split(m.group(0))[0]:
                kind = m.group(1); name = m.group(2)
            else:
                # method? last parenthesized segment
                mm = re.search(r'([A-Za-z_][A-Za-z0-9_]*)\s*\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*$', d)
                if mm and not d.startswith(("if", "for", "foreach", "while", "switch", "catch", "lock", "using", "else", "try", "get", "set")):
                    kind = "method"; name = mm.group(1)
                    # filter out control statements
                    if name in ("if","for","foreach","while","switch","catch","lock","using"):
                        kind = "block"
                elif re.search(r'\b(get|set|add|remove)\s*$', d) and ('(' not in d or re.search(r'\)\s*(where.*)?$', d)):
                    kind = "prop"
                elif d.endswith("=") or " new " in d or d.startswith("new "):
                    kind = "block"
            stack.append((kind, name, i, decl_start))
            decl_start = i + 1
            i += 1
            continue
        if c == '}':
            if stack:
                kind, name, brace_pos, dstart = stack.pop()
                if kind == "method":
                    # find class context: nearest enclosing class on stack
                    cls = ""
                    for k2, n2, _, _ in reversed(stack):
                        if k2 == "class":
                            cls = n2; break
                    out.append((cls, name, txt[dstart:brace_pos], txt[brace_pos + 1:i]))
            decl_start = i + 1
            i += 1
            continue
        if c == ';':
            decl_start = i + 1
            i += 1
            continue
        i += 1
    return out

def cs_facts(body):
    # strings: normal + verbatim + interpolated
    strings = []
    for m in re.finditer(r'(?<!\$)(?<!@)(?<!\$)@"((?:[^"]|"")*)"', body):
        strings.append(m.group(1).replace('""', '"'))
    for m in re.finditer(r'\$@"((?:[^"]|"")*)"|@\$"((?:[^"]|"")*)"', body):
        s = (m.group(1) or m.group(2) or "").replace('""', '"')
        strings.append(re.sub(r'\{[^{}]*\}', '{}', s))
    # normal & interpolated: scan manually to avoid escaped quotes
    i = 0; n = len(body)
    while i < n:
        if body[i] == '"':
            interp = i > 0 and body[i-1] == '$'
            j = i + 1; buf = []
            depth = 0
            while j < n:
                if body[j] == '\\' and depth == 0:
                    buf.append(body[j:j+2]); j += 2; continue
                if interp and body[j] == '{':
                    depth += 1
                elif interp and body[j] == '}' and depth > 0:
                    depth -= 1
                if body[j] == '"' and depth == 0:
                    break
                if body[j] == '"' and depth > 0:
                    k = j + 1
                    while k < n:
                        if body[k] == '\\': k += 2; continue
                        if body[k] == '"': break
                        k += 1
                    buf.append(body[j:k+1]); j = k + 1; continue
                buf.append(body[j]); j += 1
            s = "".join(buf)
            if interp:
                s = re.sub(r'\{[^{}]*\}', '{}', s)
            strings.append(s)
            i = j + 1
            continue
        i += 1
    # unescape simple escapes
    strings2 = []
    for s in strings:
        s = s.replace('\\"', '"').replace('\\\\', '\\').replace('\\n', '\n').replace('\\t', '\t')
        strings2.append(s)
    floats = []
    for m in re.finditer(r'(?<![\w.])(\d+\.\d*|\.\d+|\d+)([fFdD])(?!\w)', body):
        try: floats.append(float(m.group(1)))
        except: pass
    ints = [int(m.group(1)) for m in re.finditer(r'(?<![\w."])(-?\d+)(?![\w."])', body)]
    return strings2, floats, ints

def ident_tokens(body):
    return set(re.findall(r'[A-Za-z_][A-Za-z0-9_]*', body))

def norm_name(n):
    return n.strip("'\"")

def match_cs(cs_methods, il_fullname):
    typ, _, meth = il_fullname.rpartition("::")
    typ = typ.strip("'\"")
    # compiler-generated nested type <Foo>d__NN -> _003CFoo_003Ed__NN
    m = re.match(r'^<(\w+)>([a-z]__\d+|c.*)$', typ)
    if m:
        ctyp = "_003C%s_003E%s" % (m.group(1), m.group(2))
        cands = [x for x in cs_methods if x[0] == ctyp]
    else:
        if typ == "DanaController": ctyp = "DanaController"
        else: ctyp = typ
        cands = [x for x in cs_methods if x[0] == typ]
        if not cands:
            # try any class with matching simple name
            cands = [x for x in cs_methods if x[0].endswith(typ)]
    if meth in (".ctor",):
        c = [x for x in cands if x[1] in ("DanaController", ctyp, "_003C%s_003E%s" % (m.group(1) if m else "", "")) or x[0] == x[1]]
        # constructor: name equals class
        c = [x for x in cands if x[1] == x[0]]
        if c: return c
    if meth.startswith("get_") or meth.startswith("set_"):
        pn = meth[4:]
        return [x for x in cands if x[1] == pn or x[1] == meth]
    c = [x for x in cands if x[1] == meth]
    if c: return c
    base = meth.split(".")[-1]
    c = [x for x in cands if x[1].split(".")[-1] == base]
    return c

def audit(il_path, cs_path, only=None):
    ils = parse_il(il_path)
    cstxt = open(cs_path, encoding="utf-8", errors="replace").read()
    csm = parse_cs_methods(cstxt)
    res = []
    for full, blk in ils.items():
        typ, _, meth = full.rpartition("::")
        if meth in ("Reset", "Dispose") or meth.endswith(".get_Current"):
            continue
        if only and meth not in only and full not in only:
            continue
        cands = match_cs(csm, full)
        if not cands:
            res.append((full, "NO_CS_METHOD", {}))
            continue
        cbody = "\n".join(x[3] for x in cands)
        cdecl = "\n".join(x[2] for x in cands)
        # if property accessor, combine prop body? skip
        strings, floats, ints, calls, fields = il_facts(blk)
        cs_strings, cs_floats, cs_ints = cs_facts(cbody)
        toks = ident_tokens(cbody)
        cs_norm_strings = set(cs_strings)
        missing_strings = []
        for s in strings:
            ns = norm_il_string(s)
            if ns == "": continue
            # split on {} and check each non-empty segment occurs in some C# string
            segs = [x for x in ns.split("{}") if x]
            ok = False
            for cs in cs_strings:
                if ns == cs or all(seg in cs for seg in segs):
                    ok = True; break
            if not ok:
                # try raw in body (concatenation)
                if segs and all(seg in cbody for seg in segs):
                    ok = True
            if not ok:
                missing_strings.append(s)
        extra_strings = []
        il_norm = set(norm_il_string(s) for s in strings)
        for cs in cs_strings:
            if cs == "": continue
            segs = [x for x in cs.split("{}") if x]
            ok = False
            for s in il_norm:
                if cs == s or (segs and all(seg in s for seg in segs)):
                    ok = True; break
            if not ok and any(seg in cbody for seg in segs) and segs:
                # check whether the literal chars appear in any IL string
                if any(all(seg in s for seg in segs) for s in strings):
                    ok = True
            if not ok:
                extra_strings.append(cs)
        missing_floats = []
        for f in sorted(set(floats)):
            if not any(abs(f - g) < 1e-6 for g in cs_floats):
                if f == int(f) and int(f) in cs_ints:
                    continue
                missing_floats.append(f)
        extra_floats = []
        for f in sorted(set(cs_floats)):
            if not any(abs(f - g) < 1e-6 for g in floats):
                if f == int(f) and int(f) in ints:
                    continue
                extra_floats.append(f)
        missing_fields = []
        for fl in fields:
            fname = fl.split("::")[-1].strip("'\"<>")
            if fname.startswith("<") and fname.endswith(">k__BackingField"):
                fname = fname[1:-len(">k__BackingField")]
            if fname.startswith("'<"):
                fname = fname[1:].rstrip("'")
            if fname.endswith(">k__BackingField"):
                fname = fname[1:-len(">k__BackingField")]
            base = fl.split("::")[-1].strip("'")
            if base.endswith("k__BackingField"):
                pass
            if base in toks: continue
            # backing field: <Prop>k__BackingField
            mm = re.search(r'<(\w+)>k__BackingField', base)
            if mm and mm.group(1) in toks: continue
            if "<" in base:
                mm2 = re.search(r'<(\w+)>', base)
                if mm2 and mm2.group(1) in toks: continue
                if "DisplayClass" in fl or "d__" in fl:
                    continue
            missing_fields.append(fl)
        missing_calls = []
        for c in calls:
            mname = c.split("::")[-1].strip("'")
            if mname in (".ctor",): continue
            if mname in toks: continue
            if mname.startswith("get_") and mname[4:] in toks: continue
            if mname.startswith("set_") and mname[4:] in toks: continue
            if mname.startswith("."): continue
            if "Cpp2ILHelpers" in c: continue
            if mname in ("op_Inequality","op_Equality","GetEnumerator","MoveNext","get_Current","Dispose","GetHashCode","Equals"): continue
            missing_calls.append(c)
        # dedupe preserve order
        def dd(x):
            seen=set(); o=[]
            for v in x:
                if v not in seen: seen.add(v); o.append(v)
            return o
        facts = dict(
            missing_strings=dd(missing_strings), extra_strings=dd(extra_strings),
            missing_floats=dd(missing_floats), extra_floats=dd(extra_floats),
            missing_fields=dd(missing_fields), missing_calls=dd(missing_calls),
        )
        res.append((full, "CS_MATCH:%d" % len(cands), facts))
    return res

if __name__ == "__main__":
    files = sys.argv[1:] or ["ActionOrderManager", "CommandBox", "CommandRegistry", "DanaController", "MTimingBar", "OrderMenuBuilder", "WomenRoomGate"]
    total_flags = 0
    for f in files:
        ilp = os.path.join(IL_DIR, f + ".il.txt")
        # find cs override
        csp = None
        for root, _, fs in os.walk(OVR_DIR):
            for fn in fs:
                if fn == f + ".cs":
                    csp = os.path.join(root, fn)
        if not csp:
            print("NO CS", f); continue
        r = audit(ilp, csp)
        print("\n########", f, "methods:", len(r))
        for full, status, facts in r:
            flags = {k: v for k, v in facts.items() if v} if isinstance(facts, dict) else {}
            if status == "NO_CS_METHOD":
                print("  [NO_CS] %s" % full); total_flags += 1; continue
            if flags:
                total_flags += 1
                print("  [%s] %s" % (full, status))
                for k, v in flags.items():
                    print("      %s: %s" % (k, v))
    print("\nmethods flagged:", total_flags)

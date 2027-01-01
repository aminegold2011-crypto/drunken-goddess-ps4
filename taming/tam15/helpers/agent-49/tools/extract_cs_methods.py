#!/usr/bin/env python3
"""Extract types/methods (with brace-matched bodies) from the DemoShowcase C# variants
for per-method comparison against the recovered IL inventory."""
import json, re, sys, hashlib
from pathlib import Path

MODS = r'(?:public|private|internal|protected|static|unsafe|extern|sealed|override|virtual|abstract|new|partial|async|readonly)'
SIG_RE = re.compile(r'^\s*(' + MODS + r'(?:\s+' + MODS + r')*)\s+(.+?)\s*$')
TYPE_RE = re.compile(r'^\s*(?:\[[^\]]*\]\s*)*(?:' + MODS + r'\s+)*(?:class|struct|enum|interface)\s+([A-Za-z_][\w<>,\.]*)\b')
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
UNRES_RE = re.compile(r'Method not found @[0-9A-Fa-f]+')


def strip_strings_comments(s: str) -> str:
    s = re.sub(r'//.*', '', s)
    s = re.sub(r'/\*.*?\*/', '', s, flags=re.S)
    s = re.sub(r'"(?:\\.|[^"\\])*"', '""', s)
    s = re.sub(r"'(?:\\.|[^'\\])*'", "''", s)
    return s


def parse_cs(path: Path):
    text = path.read_text(encoding='utf-8-sig', errors='replace')
    lines = text.splitlines()
    # first pass: compute brace depth per line and type stack per line
    depth = 0
    type_stack = []  # list of (name, depth_inside)
    pending_type = None
    line_type = []   # active type full name for each line
    line_depth = []
    for i, raw in enumerate(lines):
        code = strip_strings_comments(raw)
        # detect pending type declaration (before its opening brace)
        m = TYPE_RE.match(raw)
        if m:
            pending_type = m.group(1)
        line_type.append("/".join(t[0] for t in type_stack))
        line_depth.append(depth)
        opens = code.count('{')
        closes = code.count('}')
        if pending_type and opens > 0:
            type_stack.append((pending_type, depth))
            pending_type = None
        depth += opens - closes
        while type_stack and depth <= type_stack[-1][1]:
            type_stack.pop()
    # second pass: find methods at class-body level
    methods = []
    i = 0
    n = len(lines)
    while i < n:
        raw = lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith('//') or stripped.startswith('[') or stripped.startswith('#'):
            i += 1
            continue
        # candidate signature: must start with modifier at exactly class body depth (depth == type depth+1)
        if line_type[i] and line_depth[i] == type_depth_at(type_stack, line_type[i]):
            pass
        # simpler: use recorded depth; a member signature line is at depth equal to depth of type's body (1 for top-level class)
        tname = line_type[i]
        if tname and SIG_RE.match(raw):
            # look ahead to see if declaration ends and is followed by { or ; (not = or field)
            j = i
            decl = []
            ok = False
            while j < n and j - i < 8:
                s = lines[j].strip()
                decl.append(s)
                if s.endswith('{'):
                    ok = True
                    break
                if s.endswith(';'):
                    ok = False
                    break
                if '=>' in s:
                    ok = False
                    break
                j += 1
            sig = ' '.join(decl)
            looks_method = ok and '(' in sig and ')' in sig and not re.search(r'\b(class|struct|enum|interface|delegate)\b', sig)
            # ensure it's a member (depth == 1 relative to its type) and not a statement
            if looks_method and decl[-1] == '{' and re.match(r'^\s*(' + MODS + r')\b', raw):
                # brace match body from line i (opening brace may be at i or later lines)
                body_start = i
                d = 0
                seen_open = False
                k = i
                body_lines = []
                while k < n:
                    code = strip_strings_comments(lines[k])
                    if '{' in code:
                        seen_open = True
                    d += code.count('{') - code.count('}')
                    body_lines.append(lines[k])
                    if seen_open and d == 0:
                        break
                    k += 1
                body = "\n".join(body_lines)
                name = extract_name(sig)
                methods.append({
                    "type": tname,
                    "name": name,
                    "sig": re.sub(r'\s+', ' ', sig).rstrip('{').strip(),
                    "start_line": i + 1,
                    "end_line": k + 1,
                    "lines": k - i + 1,
                    "sha1_norm": hashlib.sha1(norm_body(body).encode()).hexdigest(),
                    "markers": sum(body.count(mm) for mm in MARKERS),
                    "hypothesis": body.count("HYPOTHESIS"),
                    "unresolved_addrs": sorted(set(UNRES_RE.findall(body))),
                    "ldstr": sorted(set(re.findall(r'"((?:\\.|[^"\\])*)"', body))),
                })
                i = k + 1
                continue
        i += 1
    return {
        "path": str(path),
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "lines": n,
        "markers_total": sum(text.count(mm) for mm in MARKERS),
        "hypothesis_total": text.count("HYPOTHESIS"),
        "methods": methods,
    }


def type_depth_at(stack, tname):
    return None


def extract_name(sig):
    m = re.search(r'([A-Za-z_][\w]*)\s*(?:<[^>]*>)?\s*\(', sig)
    return m.group(1) if m else sig[:40]


def norm_body(body):
    # strip comments, collapse whitespace, drop braces-only differences
    s = re.sub(r'//.*', '', body)
    s = re.sub(r'/\*.*?\*/', '', s, flags=re.S)
    s = re.sub(r'\s+', ' ', s).strip()
    return s


if __name__ == '__main__':
    out = {}
    for p in sys.argv[2:]:
        pp = Path(p)
        out[p] = parse_cs(pp)
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1), encoding='utf-8')
    for k, v in out.items():
        print(f"{k}: lines={v['lines']} methods={len(v['methods'])} markers={v['markers_total']} hyp={v['hypothesis_total']}")

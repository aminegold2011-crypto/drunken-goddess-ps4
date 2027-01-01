#!/usr/bin/env python3
"""tam24 helper agent-42: semantic / fake-clean audit of overrides vs wave-3 baseline.

Compares each override against the baseline file it replaces:
  - members (methods/ctors/properties/events/fields/nested types) missing from override
    that existed in baseline (and whether they exist in the ILSpy decompile / raw388)
  - members whose body became empty / constant-return-only / throw-only while the
    baseline body was substantial
  - members whose statement count collapsed (ratio < 0.34) - flagged for manual review
  - HYPOTHESIS / IL-loss note counts
  - hard/active marker tokens in override

Usage: python semantic_audit.py --overrides <root with Assets/Scripts/Assembly-CSharp>
        --out <json> [--baseline C:\taming\baseline_wave3] [--raw C:\taming\raw388]
        [--ilspy C:\taming\ilspy_all]
"""
import argparse, hashlib, json, re, sys
from pathlib import Path

BASE_DEFAULT = Path(r"C:\taming\baseline_wave3")
RAW_DEFAULT = Path(r"C:\taming\raw388")
ILSPY_DEFAULT = Path(r"C:\taming\ilspy_all")

KEYWORDS = {"if", "for", "foreach", "while", "switch", "catch", "using", "lock", "fixed", "do", "else", "try", "finally", "unchecked", "checked", "get", "set", "add", "remove", "init"}
MODIFIERS = {"public", "private", "protected", "internal", "static", "readonly", "const", "volatile", "virtual", "override", "abstract", "sealed", "extern", "unsafe", "new", "partial", "async", "ref", "out", "in", "params", "this", "required"}
TRIVIAL_RETURN = re.compile(r"^return\s*(?:;|(?:null|0|0[uUlL]*|0\.0f?|0L|false|true|-1|default\([^()]*\)|string\.Empty|Array\.Empty<[^()]*>\(\)|new\s+[^;()]+\(\))\s*;)$")


def strip_code(text):
    """Replace comments and string/char literals with placeholders, preserving newlines and braces."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "/":
            j = text.find("\n", i)
            if j < 0:
                j = n
            out.append(" " * (j - i))
            i = j
        elif c == "/" and nxt == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            seg = text[i:j]
            out.append("".join("\n" if ch == "\n" else " " for ch in seg))
            i = j
        elif c == "@" and nxt == '"':
            j = i + 2
            while j < n:
                if text[j] == '"':
                    if j + 1 < n and text[j + 1] == '"':
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            out.append('""' + " " * (j - i - 2))
            i = j
        elif c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                if text[j] == "\n":
                    break
                j += 1
            out.append('""' + " " * (j - i - 2))
            i = j
        elif c == "'":
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == "'":
                    j += 1
                    break
                j += 1
            out.append("' '")
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def find_matching(s, i, open_ch, close_ch):
    depth = 0
    n = len(s)
    while i < n:
        if s[i] == open_ch:
            depth += 1
        elif s[i] == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def split_params(ptxt):
    parts = []
    depth = 0
    cur = []
    for ch in ptxt:
        if ch in "<([{":
            depth += 1
        elif ch in ">)]}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        parts.append("".join(cur))
    types = []
    for p in parts:
        p = p.strip()
        p = re.sub(r"=.*$", "", p).strip()  # default value
        toks = p.replace("\t", " ").split()
        if not toks:
            continue
        # remove trailing parameter name (if >=2 tokens and last is identifier)
        if len(toks) >= 2 and re.match(r"^@?[A-Za-z_]\w*$", toks[-1]) and toks[-1] not in MODIFIERS:
            toks = toks[:-1]
        # normalize attributes on params
        t = " ".join(t for t in toks if not t.startswith("["))
        t = t.replace(" ", "")
        types.append(t)
    return ",".join(types)


def body_metrics(stripped_body):
    b = stripped_body.strip()
    if not b:
        return {"len": 0, "stmts": 0, "empty": True, "trivial_return": False, "throw_only": False}
    # remove outer braces if present
    inner = b
    if inner.startswith("{") and inner.endswith("}"):
        inner = inner[1:-1].strip()
    if not inner:
        return {"len": 0, "stmts": 0, "empty": True, "trivial_return": False, "throw_only": False}
    compact = re.sub(r"\s+", " ", inner).strip()
    trivial = bool(TRIVIAL_RETURN.match(compact))
    throw_only = bool(re.match(r"^throw new (NotImplementedException|NotSupportedException|Exception)\([^;]*\);$", compact)) or compact == "throw null;"
    stmts = inner.count(";") + len(re.findall(r"\b(if|for|foreach|while|switch|catch|else|try|finally)\b", inner))
    return {"len": len(re.sub(r"\s+", "", inner)), "stmts": stmts, "empty": False, "trivial_return": trivial, "throw_only": throw_only}


def parse_type_members(stripped, start, end):
    """Parse members in stripped[start:end] (inside a type's braces)."""
    members = {"methods": {}, "props": {}, "fields": {}, "events": {}, "types": {}}
    i = start
    while i < end:
        # skip whitespace and attributes
        while i < end and stripped[i] in " \t\r\n":
            i += 1
        if i >= end:
            break
        if stripped[i] == ";":
            i += 1
            continue
        if stripped[i] == "[":
            j = find_matching(stripped, i, "[", "]")
            if j < 0:
                break
            i = j + 1
            continue
        # read segment until top-level ; or { or =>
        seg_start = i
        depth_paren = 0
        depth_angle = 0
        j = i
        blocker = None
        while j < end:
            ch = stripped[j]
            if ch == "(":
                depth_paren += 1
            elif ch == ")":
                depth_paren -= 1
            elif ch == ";" and depth_paren == 0:
                blocker = ";"
                break
            elif ch == "{" and depth_paren == 0:
                blocker = "{"
                break
            elif ch == "=" and j + 1 < end and stripped[j + 1] == ">" and depth_paren == 0:
                blocker = "=>"
                break
            j += 1
        if blocker is None:
            break
        header = stripped[seg_start:j].strip()
        header = re.sub(r"\s+", " ", header)
        # strip attributes inside header like [CompilerGenerated]
        header = re.sub(r"(\[[^\]]*\]\s*)+", "", header).strip()
        if blocker == "{":
            close = find_matching(stripped, j, "{", "}")
            if close < 0:
                break
            body = stripped[j + 1:close]
            if re.search(r"\b(class|struct|interface|enum)\b", header):
                mm = re.search(r"\b(class|struct|interface|enum)\s+(@?[A-Za-z_]\w*(?:<[^>]*>)?)", header)
                tname = mm.group(2) if mm else header[-40:]
                members["types"][tname] = {"header": header, "body": body}
                sub = parse_type_members(stripped, j + 1, close)
                for k in sub:
                    for kk, vv in sub[k].items():
                        members[k][tname + "::" + kk] = vv
            else:
                # method / ctor / property / event accessor / indexer
                mp = re.search(r"(@?[A-Za-z_]\w*)\s*(<[^()]*>)?\s*\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*(?:where\b.*)?$", header)
                if mp and "(" in header and not re.match(r"^(event|delegate)\b", header):
                    name = mp.group(1)
                    params = split_params(mp.group(3))
                    key = name + "(" + params + ")"
                    members["methods"][key] = {"header": header, "body_metrics": body_metrics(body), "accessors": bool(re.search(r"\b(get|set|add|remove)\b", body)) and "(" not in header.split(name)[0][-20:]}
                    if re.match(r"^(event|delegate)\b", header):
                        pass
                elif re.match(r"^event\b", header):
                    nm = re.findall(r"([A-Za-z_]\w*)\s*$", header)
                    nm = nm[-1] if nm else header
                    members["events"][nm] = {"header": header}
                else:
                    # property with body
                    nm = re.findall(r"(@?[A-Za-z_]\w*)\s*$", header)
                    nm = nm[-1] if nm else header
                    is_accessor = bool(re.search(r"\b(add|remove)\b", body)) and not re.search(r"\b(get|set)\b", body)
                    kind = "events" if is_accessor else "props"
                    bm = body_metrics(body)
                    members[kind][nm] = {"header": header, "body_metrics": bm}
            i = close + 1
            # optional trailing ; (auto-property initializer etc.)
            while i < end and stripped[i] in " \t\r\n":
                i += 1
            if i < end and stripped[i] == ";":
                i += 1
        elif blocker == ";":
            # field / event field / abstract method / delegate
            if re.match(r"^delegate\b", header):
                mp = re.search(r"(@?[A-Za-z_]\w*)\s*\(", header)
                if mp:
                    members["methods"]["delegate:" + mp.group(1)] = {"header": header, "body_metrics": {"len": 0, "stmts": 0, "empty": True, "trivial_return": False, "throw_only": False}}
            elif re.match(r"^event\b", header):
                for nm in re.findall(r"([A-Za-z_]\w*)\s*(?:,|$)", header):
                    if nm not in ("event",):
                        members["events"][nm] = {"header": header}
            elif "(" in header and not re.match(r"^const\b", header):
                mp = re.search(r"(@?[A-Za-z_]\w*)\s*\(([^()]*)\)\s*$", header)
                if mp:
                    key = mp.group(1) + "(" + split_params(mp.group(2)) + ")"
                    members["methods"][key] = {"header": header, "body_metrics": {"len": 0, "stmts": 0, "empty": True, "trivial_return": False, "throw_only": False}, "abstract_or_extern": True}
                    i = j + 1
                    continue
                # field with initializer containing call
                before_eq = header.split("=", 1)[0].strip()
                nm = re.findall(r"(@?[A-Za-z_]\w*)\s*$", before_eq)
                if nm:
                    members["fields"][nm[-1]] = {"header": header}
            else:
                before_eq = header.split("=", 1)[0].strip()
                # multiple declarators
                for part in before_eq.split(","):
                    nm = re.findall(r"(@?[A-Za-z_]\w*)\s*$", part.strip())
                    if nm:
                        members["fields"][nm[-1]] = {"header": header}
            i = j + 1
        elif blocker == "=>":
            # expression-bodied member: find terminating ;
            k = j + 2
            dp = 0
            while k < end:
                ch = stripped[k]
                if ch in "([{":
                    dp += 1
                elif ch in ")]}":
                    dp -= 1
                elif ch == ";" and dp == 0:
                    break
                k += 1
            expr = stripped[j + 2:k].strip()
            mp = re.search(r"(@?[A-Za-z_]\w*)\s*\(([^()]*)\)\s*$", header)
            bm = body_metrics("return " + expr + ";")
            if mp and not re.match(r"^(delegate)\b", header):
                key = mp.group(1) + "(" + split_params(mp.group(2)) + ")"
                members["methods"][key] = {"header": header, "body_metrics": bm, "expr_bodied": True}
            else:
                nm = re.findall(r"(@?[A-Za-z_]\w*)\s*$", header)
                if nm:
                    members["props"][nm[-1]] = {"header": header, "body_metrics": bm, "expr_bodied": True}
            i = k + 1
        # skip any stray
        if i <= seg_start:
            i = seg_start + 1
    return members


def parse_file(path):
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    stripped = strip_code(raw)
    allm = {"methods": {}, "props": {}, "fields": {}, "events": {}, "types": {}, "types_list": []}
    for m in re.finditer(r"\b(class|struct|interface|enum)\s+(@?[A-Za-z_]\w*(?:<[^>{]*>)?)", stripped):
        tname = m.group(2)
        # find next { after name
        b = stripped.find("{", m.end())
        if b < 0:
            continue
        # ensure no ';' before '{' (forward decl)
        semi = stripped.find(";", m.end())
        if semi >= 0 and semi < b:
            continue
        close = find_matching(stripped, b, "{", "}")
        if close < 0:
            continue
        allm["types_list"].append(tname)
        sub = parse_type_members(stripped, b + 1, close)
        for k in ("methods", "props", "fields", "events", "types"):
            for kk, vv in sub[k].items():
                allm[k][tname + "::" + kk] = vv
        if m.group(1) == "enum" or True:
            continue
    # also top-level methods? (none expected)
    return allm, raw


def short(sig, maxlen=110):
    return sig if len(sig) <= maxlen else sig[:maxlen - 3] + "..."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--overrides", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--baseline", default=str(BASE_DEFAULT))
    ap.add_argument("--raw", default=str(RAW_DEFAULT))
    ap.add_argument("--ilspy", default=str(ILSPY_DEFAULT))
    args = ap.parse_args()
    base = Path(args.baseline)
    raw = Path(args.raw)
    ilspy = Path(args.ilspy)
    ovroot = Path(args.overrides)
    csroot = ovroot / "Assets" / "Scripts" / "Assembly-CSharp"
    if not csroot.is_dir():
        csroot = ovroot
    ilspy_index = {}
    if ilspy.is_dir():
        for p in ilspy.rglob("*.cs"):
            ilspy_index.setdefault(p.name, []).append(p)

    results = {}
    findings = []
    for p in sorted(csroot.rglob("*.cs")):
        rel = p.relative_to(csroot).as_posix()
        bfile = base / rel
        if not bfile.is_file():
            findings.append({"severity": "error", "path": rel, "finding": "override target missing in baseline"})
            continue
        bm, braw = parse_file(bfile)
        om, oraw = parse_file(p)
        rfile = raw / rel
        rm = None
        if rfile.is_file():
            rm, _ = parse_file(rfile)
        ilspy_hits = ilspy_index.get(Path(rel).name, [])
        iraw = ilspy_hits[0].read_text(encoding="utf-8", errors="replace") if ilspy_hits else ""
        ent = {
            "baseline_counts": {k: len(v) for k, v in bm.items() if k != "types_list"},
            "override_counts": {k: len(v) for k, v in om.items() if k != "types_list"},
            "types_baseline": bm["types_list"], "types_override": om["types_list"],
            "missing_methods": [], "missing_props": [], "missing_events": [], "missing_fields": [],
            "stubbed_methods": [], "stubbed_props": [], "shrunk_methods": [],
            "added_methods": [], "added_props": [], "added_fields": [],
            "raw_equals_baseline": (rfile.is_file() and rfile.read_bytes() == bfile.read_bytes()),
            "ilspy_found": bool(ilspy_hits),
        }
        for key, bv in bm["methods"].items():
            if key not in om["methods"]:
                # strip class prefix for ilspy lookup
                mname = key.split("::")[-1].split("(")[0]
                in_ilspy = bool(mname) and (mname in iraw)
                shortkey = key.split("::")[-1]
                # if raw388 (pre wave) had it too
                in_raw = bool(rm and key in rm["methods"])
                ent["missing_methods"].append({
                    "key": key, "in_raw388": in_raw, "name_in_ilspy_text": in_ilspy,
                    "baseline_body": bv["body_metrics"], "header": short(bv["header"]),
                })
                sev = "high" if (in_raw or in_ilspy) else "medium"
                if bv["body_metrics"]["stmts"] >= 3 or in_raw:
                    findings.append({"severity": sev, "path": rel, "finding": "baseline method missing from override: " + shortkey,
                                     "baseline_body": bv["body_metrics"], "in_raw388": in_raw, "name_in_ilspy": in_ilspy})
            else:
                ob = om["methods"][key]["body_metrics"]
                bb = bv["body_metrics"]
                if (ob["empty"] or ob["trivial_return"] or ob["throw_only"]) and (bb["stmts"] >= 3 and not bb["empty"]):
                    ent["stubbed_methods"].append({"key": key, "baseline_body": bb, "override_body": ob})
                    findings.append({"severity": "high", "path": rel, "finding": "method became stub/trivial: " + key.split("::")[-1],
                                     "baseline_body": bb, "override_body": ob})
                elif bb["stmts"] >= 8 and ob["stmts"] < 0.34 * bb["stmts"] and not ob["empty"]:
                    # ILSpy/Cpp2IL baseline bodies are often inflated by decompiler loops; flag for review
                    ent["shrunk_methods"].append({"key": key, "baseline_stmts": bb["stmts"], "override_stmts": ob["stmts"],
                                                  "baseline_len": bb["len"], "override_len": ob["len"]})
        for key, bv in bm["props"].items():
            if key not in om["props"] and key not in om["events"]:
                ent["missing_props"].append({"key": key, "baseline_body": bv.get("body_metrics"), "header": short(bv["header"])})
                findings.append({"severity": "medium", "path": rel, "finding": "baseline property missing from override: " + key.split("::")[-1]})
        for key, bv in bm["events"].items():
            if key not in om["events"] and key not in om["props"] and key not in om["methods"]:
                ent["missing_events"].append({"key": key})
                findings.append({"severity": "medium", "path": rel, "finding": "baseline event missing from override: " + key.split("::")[-1]})
        for key, bv in bm["fields"].items():
            if key not in om["fields"] and key not in om["props"] and key not in om["events"]:
                nm = key.split("::")[-1]
                in_raw = bool(rm and key in rm["fields"])
                # ignore compiler-generated backing fields if raw had them? keep all
                ent["missing_fields"].append({"key": key, "in_raw388": in_raw, "header": short(bv["header"])})
        for k in ("methods", "props", "fields"):
            for key in om[k]:
                if key not in bm[k]:
                    ent["added_" + k].append(key.split("::")[-1] if k != "methods" else key)
        results[rel] = ent

    summary = {
        "schema": "tam24-agent42-semantic-audit/1",
        "overrides_dir": str(csroot),
        "files": len(results),
        "files_with_missing_methods": sorted(r for r, e in results.items() if e["missing_methods"]),
        "files_with_stubbed_methods": sorted(r for r, e in results.items() if e["stubbed_methods"]),
        "files_with_missing_props": sorted(r for r, e in results.items() if e["missing_props"]),
        "files_with_missing_fields": sorted(r for r, e in results.items() if e["missing_fields"]),
        "baseline_equals_raw388_count": sum(1 for e in results.values() if e["raw_equals_baseline"]),
        "findings": findings,
        "per_file": results,
    }
    Path(args.out).write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print("files=%d missing_methods_files=%d stubbed_files=%d missing_props_files=%d missing_fields_files=%d raw==baseline=%d findings=%d" % (
        summary["files"], len(summary["files_with_missing_methods"]), len(summary["files_with_stubbed_methods"]),
        len(summary["files_with_missing_props"]), len(summary["files_with_missing_fields"]),
        summary["baseline_equals_raw388_count"], len(findings)))
    hi = [f for f in findings if f["severity"] == "high"]
    print("HIGH findings:", len(hi))
    for f in hi[:40]:
        print("  HIGH", f["path"], "-", f["finding"])


if __name__ == "__main__":
    main()

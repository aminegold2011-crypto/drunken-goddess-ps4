#!/usr/bin/env python3
"""Heuristic API-surface check: every recovered Assembly-CSharp type whose source
is overridden should keep the original type's declared member names.

Reads original recovered Assembly-CSharp.dll metadata with dnfile and compares
against the override C# source. Reports missing member names (public/protected
high-signal vs non-public), skipping compiler-generated / accessor names.
"""
from __future__ import annotations
import argparse, json, re, sys
from collections import defaultdict
from pathlib import Path

import dnfile

DLL = Path(r"C:\taming\new-export\extracted\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp.dll")
DEFAULT_OVR = Path(r"C:\taming\verify_agent7\combined")

def access_of(flags) -> str:
    try:
        pairs = list(flags._flags[1]) if False else list(flags)
    except Exception:
        pairs = []
    set_names = {name for name, val in pairs if val}
    if "fdPublic" in set_names or "mdPublic" in set_names:
        return "public"
    if "fdFamily" in set_names or "mdFamily" in set_names:
        return "family"
    if "fdFamORAssem" in set_names or "mdFamORAssem" in set_names:
        return "famorassem"
    if "fdAssembly" in set_names or "mdAssembly" in set_names:
        return "assembly"
    return "private"


def skip_name(name: str) -> bool:
    if not name:
        return True
    if name in (".ctor", ".cctor", "value__"):
        return True
    if any(ch in name for ch in "<>$@"):
        return True
    if name.startswith(("get_", "set_", "add_", "remove_", "op_", "_003C")):
        return True
    return False


def load_dll():
    pe = dnfile.dnPE(str(DLL))
    types = []
    for row in pe.net.mdtables.TypeDef.rows:
        ns = str(row.TypeNamespace or "")
        name = str(row.TypeName or "")
        fields = [str(f.row.Name) for f in row.FieldList]
        methods = [str(m.row.Name) for m in row.MethodList]
        types.append({"ns": ns, "name": name, "fields": fields, "methods": methods,
                      "f_row": row})
    return pe, types


TYPE_RX = re.compile(
    r"^\s*(?:(?:public|private|protected|internal|static|sealed|abstract|partial|unsafe|readonly|ref|new)\s+)*"
    r"(?:class|struct|interface|enum)\s+([A-Za-z_]\w*)", re.M)
NS_RX = re.compile(r"^\s*namespace\s+([\w.]+)", re.M)


def ident_present(text: str, word: str) -> bool:
    return re.search(r"(?<![\w])" + re.escape(word) + r"(?![\w])", text) is not None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--overrides", default=str(DEFAULT_OVR))
    ap.add_argument("--out", default=r"C:\taming\verify_agent7\api_surface.json")
    ap.add_argument("--evidence", default=r"C:\taming\verify_agent7\evidence.json",
                    help="restrict to applied_overrides listed in verification evidence JSON")
    args = ap.parse_args()
    ovr_root = Path(args.overrides)
    pe, types = load_dll()
    by_name = defaultdict(list)
    for t in types:
        by_name[t["name"]].append(t)

    allowed = None
    if args.evidence and Path(args.evidence).exists():
        ev = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
        allowed = {r["rel"].replace("\\", "/") for r in ev["per_file_results"]}

    results = []
    for p in sorted(ovr_root.rglob("*.cs")):
        if allowed is not None and str(p.relative_to(ovr_root)).replace("\\", "/") not in allowed:
            continue
        rel = str(p.relative_to(ovr_root))
        text = p.read_text(encoding="utf-8", errors="replace")
        decl = TYPE_RX.findall(text)
        ns_m = NS_RX.search(text)
        ns = ns_m.group(1) if ns_m else ""
        cands = []
        for name in decl:
            cands.extend(by_name.get(name, []))
        # prefer matching namespace if any candidates carry it (incl. global ns)
        if any(c["ns"] == ns for c in cands):
            cands = [c for c in cands if c["ns"] == ns]
        # de-dupe; when two different original types share a name (e.g. nested
        # enums with identical short names in different outer classes), keep the
        # candidate whose member names best match the override text.
        def score(c):
            names = [str(f.row.Name) for f in c["f_row"].FieldList] + \
                    [str(m.row.Name) for m in c["f_row"].MethodList]
            names = [n for n in names if not skip_name(n)]
            if not names:
                return 1.0
            return sum(1 for n in names if ident_present(text, n)) / len(names)
        seen = set()
        buckets = defaultdict(list)
        for c in cands:
            key = (c["ns"], c["name"])
            seen.add(key)
            buckets[key].append(c)
        uniq = []
        for key, group in buckets.items():
            best = max(group, key=score)
            uniq.append(best)
        per_type = []
        for c in uniq:
            missing_pub = []
            missing_nonpub = []
            for kind, names in (("field", c["fields"]), ("method", c["methods"])):
                for nm in names:
                    if skip_name(nm):
                        continue
                    # need flag access; fields/methods accessed below via rows
                    pass
            # access-aware pass
            row = c["f_row"]
            for f in row.FieldList:
                nm = str(f.row.Name)
                if skip_name(nm):
                    continue
                if not ident_present(text, nm):
                    (missing_pub if access_of(f.row.Flags) in ("public", "family", "famorassem") else missing_nonpub).append("field:" + nm)
            for m in row.MethodList:
                nm = str(m.row.Name)
                if skip_name(nm):
                    continue
                if not ident_present(text, nm):
                    (missing_pub if access_of(m.row.Flags) in ("public", "family", "famorassem") else missing_nonpub).append("method:" + nm)
            per_type.append({"ns": c["ns"], "name": c["name"], "missing_public": missing_pub,
                             "missing_nonpublic": missing_nonpub})
        results.append({
            "file": rel,
            "declared_types": decl,
            "namespace": ns,
            "matched_original_types": len(uniq),
            "types": per_type,
            "missing_public_total": sum(len(t["missing_public"]) for t in per_type),
            "missing_nonpublic_total": sum(len(t["missing_nonpublic"]) for t in per_type),
        })
    summary = {
        "dll": str(DLL),
        "overrides_checked": len(results),
        "matched_all": sum(1 for r in results if r["matched_original_types"] > 0),
        "with_missing_public": sum(1 for r in results if r["missing_public_total"] > 0),
        "with_missing_nonpublic": sum(1 for r in results if r["missing_nonpublic_total"] > 0),
        "results": results,
    }
    Path(args.out).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"checked={len(results)} matched={summary['matched_all']} missing_public={summary['with_missing_public']} "
          f"missing_nonpublic={summary['with_missing_nonpublic']}")
    for r in results:
        if r["matched_original_types"] == 0:
            print(f"  UNMATCHED {r['file']} decl={r['declared_types'][:4]} ns={r['namespace']!r}")
        elif r["missing_public_total"]:
            for t in r["types"]:
                if t["missing_public"]:
                    print(f"  MISSING-PUBLIC {r['file']} [{t['ns']}.{t['name']}]: {t['missing_public'][:10]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

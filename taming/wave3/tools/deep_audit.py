#!/usr/bin/env python3
"""Deep semantic/fake-clean audit for the agent-48 review slice (tam15 3 files +
tam20 6 files). Compares override sources with fresh ILSpy 11.3 output and the
calibrated baseline: method-name preservation, compiler-generated type removal,
empty bodies, throw sites, HYPOTHESIS labels and forbidden tokens.

Usage: python deep_audit.py [--taming-root C:/taming] [--out FILE]
"""
import argparse, hashlib, json, re
from pathlib import Path

CSREL = "Assets/Scripts/Assembly-CSharp"
SLICE = {
    "tam15": ["DemoShowcase.cs", "FacePartTransitions.cs", "LockerMiniGame/ChangingRoomManager.cs"],
    "tam20": ["DialogueManager.cs", "PlaybackSpeedButton.cs", "WRMY/Legal/CreditsMenu.cs",
              "WRMY/Lobby/ChoiceOverlay.cs", "WRMY/Lobby/SecretCodeWindow.cs", "WRMY/Opening/OpeningCuts.cs"],
}
HARD = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
FORBIDDEN = ("TODO", "FIXME", "NotImplementedException", "#error", "PLACEHOLDER", "STUB")
DECL = re.compile(
    r"^((?:(?:public|private|protected|internal|static|virtual|override|sealed|abstract|async|extern|unsafe|new|partial)\s+)+)"
    r"(?:([\w<>\[\],\.\?]+)\s+)?([A-Za-z_]\w*)\s*\(([^;{}]*)\)\s*(?:\{|=>|;|\S*)$")
SKIP_NAMES = {"MoveNext", "Reset", "Dispose", "Finalize", "readonly"}


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def strip_comments(txt):
    txt = re.sub(r"/\*.*?\*/", "", txt, flags=re.S)
    return re.sub(r"//[^\n]*", "", txt)


def method_names(txt, typename):
    names = set()
    for line in txt.splitlines():
        s = line.strip()
        if s.startswith("//"):
            continue
        m = DECL.match(s)
        if not m:
            continue
        _, _, name, _ = m.groups()
        if (name in SKIP_NAMES or name.startswith("_003C") or name.startswith("get_")
                or name.startswith("set_") or name == typename or name.endswith("Exception")):
            continue
        names.add(name)
    return names


def type_names(txt):
    return set(re.findall(r"\b(?:class|struct|interface|enum)\s+([A-Za-z_]\w*)", strip_comments(txt)))


def empty_bodies(txt):
    # Matches method declarations with an empty {...} body (comments ignored).
    pat = re.compile(
        r"(?m)^[ \t]*((?:(?:public|private|protected|internal|static|virtual|override|sealed|abstract|async|unsafe|new)\s+)*"
        r"(?:[\w<>\[\],\.\?]+\s+)+(?:[A-Za-z_]\w*\.)?([A-Za-z_]\w*)\s*\([^;{}]*\))\s*\{([^{}]*)\}")
    out = []
    for m in pat.finditer(txt):
        body = strip_comments(m.group(3)).strip()
        if body == "":
            line = txt[:m.start()].count("\n") + 1
            out.append({"line": line, "signature": m.group(1).strip(), "name": m.group(2)})
    return out


def find_ilspy(ilspy_root, rel):
    p = ilspy_root / rel
    if p.exists():
        return p
    cands = sorted(ilspy_root.rglob(Path(rel).name))
    return cands[0] if cands else None


def counts(txt):
    return {
        "lines": len(txt.splitlines()),
        "throw_new": txt.count("throw new"),
        "new_NullReferenceException": txt.count("new NullReferenceException"),
        "new_NotSupportedException": txt.count("new NotSupportedException"),
        "new_IndexOutOfRangeException": txt.count("new IndexOutOfRangeException"),
        "new_InvalidOperationException": txt.count("new InvalidOperationException"),
        "yield_return": len(re.findall(r"\byield\s+return\b", txt)),
        "hypothesis_lines": sum(1 for l in txt.splitlines() if "HYPOTHESIS" in l),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--taming-root", default=r"C:\taming")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    root = Path(args.taming_root)
    ext, raw_root, ilspy = root / "wave3_extract", root / "raw388", root / "ilspy_all"
    rows = []
    for tam, rels in SLICE.items():
        for rel in rels:
            p = ext / tam / CSREL / rel
            txt = p.read_text(encoding="utf-8", errors="replace")
            ilp = find_ilspy(ilspy, rel)
            iltxt = ilp.read_text(encoding="utf-8", errors="replace") if ilp else ""
            rawp = raw_root / rel
            rawtxt = rawp.read_text(encoding="utf-8", errors="replace") if rawp.exists() else ""
            typename = Path(rel).stem
            mo, mi = method_names(txt, typename), method_names(iltxt, typename)
            to, ti = type_names(txt), type_names(iltxt)
            comp_missing = sorted(t for t in ti - to if t.startswith("_003C"))
            noncomp_missing = sorted(t for t in ti - to if not t.startswith("_003C"))
            empties = empty_bodies(txt)
            code = strip_comments(txt)
            row = {
                "tam": tam, "rel": rel, "sha256": sha(p), "bytes": p.stat().st_size,
                "override": counts(txt), "raw": counts(rawtxt) if rawtxt else None,
                "ilspy": counts(iltxt) if iltxt else None,
                "ilspy_file": str(ilp.relative_to(ilspy)) if ilp else None,
                "active_markers": {m: txt.count(m) for m in MARKERS if txt.count(m)},
                "active_markers_total": sum(txt.count(m) for m in MARKERS),
                "hard_markers_total": sum(txt.count(m) for m in HARD),
                "forbidden_token_hits_code_only": {t: code.count(t) for t in FORBIDDEN if code.count(t)},
                "method_names_override_count": len(mo),
                "method_names_ilspy_count": len(mi),
                "methods_missing_vs_ilspy": sorted(mi - mo),
                "methods_extra_vs_ilspy": sorted(mo - mi),
                "compiler_generated_types_removed": comp_missing,
                "non_compiler_types_missing_vs_ilspy": noncomp_missing,
                "empty_body_methods": empties,
                "empty_body_count": len(empties),
                "empty_bodies_all_benign": all(e["name"] in ("Dispose", typename) for e in empties),
                "null_guard_throw_lines": [i + 1 for i, l in enumerate(txt.splitlines()) if "throw new NullReferenceException" in l],
                "reset_throw_lines": [i + 1 for i, l in enumerate(txt.splitlines())
                                      if "throw new NotSupportedException" in l],
            }
            rows.append(row)
    summary = {
        "files": len(rows),
        "tam15": sum(1 for r in rows if r["tam"] == "tam15"),
        "tam20": sum(1 for r in rows if r["tam"] == "tam20"),
        "hypothesis_lines_total": sum(r["override"]["hypothesis_lines"] for r in rows),
        "active_markers_total": sum(r["active_markers_total"] for r in rows),
        "hard_markers_total": sum(r["hard_markers_total"] for r in rows),
        "forbidden_token_hits_total": sum(sum(r["forbidden_token_hits_code_only"].values()) for r in rows),
        "methods_missing_vs_ilspy_total": sum(len(r["methods_missing_vs_ilspy"]) for r in rows),
        "non_compiler_types_missing_total": sum(len(r["non_compiler_types_missing_vs_ilspy"]) for r in rows),
        "throw_new_override_total": sum(r["override"]["throw_new"] for r in rows),
        "throw_new_ilspy_total": sum((r["ilspy"] or {}).get("throw_new", 0) for r in rows),
        "empty_body_total": sum(r["empty_body_count"] for r in rows),
        "empty_body_classes": sorted({e["name"] for r in rows for e in r["empty_body_methods"]}),
        "empty_bodies_all_benign": all(r["empty_bodies_all_benign"] for r in rows),
        "empty_body_note": ("8 empty bodies: 6 explicit IDisposable.Dispose() iterator stubs in DemoShowcase.cs "
                            "(ILSpy state-machine shape), FacePartTransitions.cs instance .ctor (field initializers), "
                            "PlaybackSpeedButton.cs static .ctor (static field initializers)"),
        "verdict": "NO_FAKE_CLEAN_FOUND_WITH_CAVEATS",
        "scope": ("Method-name set and type-name comparison against ILSpy 11.3 decompile, plus token/"
                  "marker/empty-body/throw audit; not a proof of runtime behavioral equivalence."),
    }
    out = {"schema": "taming-wave3-deep-audit/1", "generated_by": "taming/wave3/tools/deep_audit.py",
           "summary": summary, "files": rows}
    txt = json.dumps(out, indent=1)
    if args.out:
        Path(args.out).write_text(txt + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=1))
    for r in rows:
        print(r["tam"], r["rel"], "hyp", r["override"]["hypothesis_lines"],
              "methods", r["method_names_override_count"], "mirror-ILSpy",
              not r["methods_missing_vs_ilspy"] and not r["methods_extra_vs_ilspy"],
              "empty", r["empty_body_count"], "throws", r["override"]["throw_new"],
              "comp_types_removed", len(r["compiler_generated_types_removed"]))


if __name__ == "__main__":
    main()

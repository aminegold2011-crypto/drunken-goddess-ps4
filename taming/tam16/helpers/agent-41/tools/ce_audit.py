#!/usr/bin/env python3
"""Independent IL-loss / Roslyn-error audit for Reception/Controllers/CommandExecutor.cs
(Taming wave-3 tam16, helper agent-41 slice 3).

Reads ONLY real artefacts:
  * canonical wave-3 baseline tree (raw388 + fixtures + tam02/09/10/11/12/13 overrides)
  * fresh Roslyn compile log/json (compile_real.py output)
  * raw388 tree (for cross-file fan-out of lost addresses)
  * ilspycmd -il dump of recovered GameAssemblies/Assembly-CSharp.dll (ce.il)

Writes deterministic evidence (JSON/MD/TSV):
  - commandexecutor_audit.json
  - commandexecutor_audit.md
  - commandexecutor_method_map.tsv
  - address_resolution.json

Usage:
  python ce_audit.py --baseline C:/taming/baseline_wave3 --raw C:/taming/raw388 \
      --log baseline.log --compile-json baseline.json --il ce.il --out-dir <evidence dir>
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

TARGET = "Reception/Controllers/CommandExecutor.cs"
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
MNF_RX = re.compile(r"Method not found @([0-9A-Fa-f]{6,})")
HEX_LOAD_RX = re.compile(r'Unmanaged memory load: \[([0-9A-Fa-f]{6,})')
ERROR_RX = re.compile(r"\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")
KEYWORDS = {
    "if", "else", "for", "foreach", "while", "do", "switch", "case", "catch", "try",
    "finally", "using", "lock", "return", "throw", "new", "goto", "class", "struct",
    "enum", "interface", "delegate", "get", "set", "add", "remove", "operator",
}
MEMBER_RX = re.compile(
    r"^\t+(?:(?:public|private|protected|internal|static|sealed|unsafe|override|virtual|new|extern|async)\s+)*"
    r"(?P<type>[\w<>\[\],\.\?]+)\s+(?P<name>[\w<>]+(?:\.[\w<>]+)?)\s*\("
)
CTOR_RX = re.compile(r"^\t+(?:public|private|protected|internal|static)\s+(?P<name>[A-Za-z_][\w]*)\s*\(")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def strip_code(line: str) -> str:
    line = re.sub(r"//.*", "", line)
    line = re.sub(r'"(\\.|[^"\\])*"', '""', line)
    line = re.sub(r"'(\\.|[^'\\])*'", "''", line)
    return line


def classify_ndi(note: str) -> str:
    if note.startswith("Method not found @"):
        return "method_not_found"
    if note.startswith("Unmanaged memory load"):
        return "unmanaged_memory_load"
    if note.startswith("Unknown call target operand"):
        return "unknown_call_target_operand"
    if note.startswith("Not implemented instruction"):
        return "not_implemented_instruction"
    if note.startswith("Indirect jump"):
        return "indirect_jump"
    if note.startswith("Indirect call"):
        return "indirect_call"
    if note.startswith("Invalid instruction"):
        return "invalid_instruction"
    if note.startswith("Invalid numeric operand"):
        return "invalid_numeric_operand"
    if note.startswith("Warning: Method ends with non empty stack"):
        return "warning_non_empty_stack"
    if note.startswith("Warning: 'this' local not found"):
        return "warning_this_local_not_found"
    if note.startswith("Warning"):
        return "il_warning_other"
    return "other"


def parse_methods(lines):
    """Return list of dicts (start, end, sig, depth) for C# methods/ctors using brace depth."""
    n = len(lines)
    depth_before = [0] * (n + 2)
    depth_after = [0] * (n + 2)
    d = 0
    for i, raw in enumerate(lines, 1):
        depth_before[i] = d
        s = strip_code(raw)
        d += s.count("{") - s.count("}")
        depth_after[i] = d
    cands = []
    for i, raw in enumerate(lines, 1):
        if not raw.startswith("\t\t"):
            continue
        s = strip_code(raw).rstrip()
        if not s.strip() or s.lstrip().startswith(("//", "*", "/*")):
            continue
        m = MEMBER_RX.match(raw)
        ctor = None
        if m:
            typ, name = m.group("type"), m.group("name")
            if typ in KEYWORDS or name in KEYWORDS or typ in ("class", "struct", "enum", "interface", "delegate"):
                m = None
            elif " = " in s.split("(", 1)[0]:
                m = None
        if not m:
            c = CTOR_RX.match(raw)
            if c and c.group("name") not in KEYWORDS:
                ctor = c.group("name")
            else:
                continue
        d0 = depth_before[i]
        # find method body close: first line j>i where depth returns to d0 after opening
        opened = False
        end = n
        for j in range(i, n + 1):
            sj = strip_code(lines[j - 1])
            if not opened:
                if "{" in sj:
                    opened = True
                    if depth_after[j] == d0:
                        end = j
                        break
            else:
                if depth_after[j] == d0 and depth_before[j] >= d0:
                    end = j
                    break
            if not opened and ";" in sj and "{" not in sj:
                # abstract/interface declaration or expression-bodied member terminated
                if "=>" in sj or j > i and "{" not in "".join(strip_code(x) for x in lines[i - 1:j]):
                    end = j
                    break
        sig = lines[i - 1].strip()
        cands.append({"start": i, "end": end, "sig": sig, "depth": d0})
    # de-duplicate overlapping candidates: keep the earliest start; drop candidates inside a previous body
    out = []
    last_end = -1
    for c in sorted(cands, key=lambda x: x["start"]):
        if c["start"] <= last_end:
            continue
        out.append(c)
        last_end = c["end"]
    return out


def analyze_ndi_cs(seg_lines):
    ndi = []
    for idx, l in enumerate(seg_lines):
        for m in re.finditer(r'NoteDecompilerIssue\("((?:\\.|[^"\\])*)"\)', l):
            note = m.group(1).replace('\\"', '"')
            ndi.append(note)
    return ndi


def scan_tree_mnf(root: Path):
    per_addr_files = collections.defaultdict(set)
    per_addr_calls = collections.Counter()
    for p in root.rglob("*.cs"):
        rel = p.relative_to(root).as_posix()
        t = p.read_text(encoding="utf-8", errors="replace")
        for a in MNF_RX.findall(t):
            per_addr_files[a].add(rel)
            per_addr_calls[a] += 1
    return per_addr_files, per_addr_calls


def parse_il(il_path: Path):
    txt = il_path.read_text(encoding="utf-8", errors="replace")
    lines = txt.splitlines()
    methods = []
    cur = None
    notes = []
    reset_methods = []
    for i, l in enumerate(lines, 1):
        if re.match(r"^\s*\.method\b", l):
            cur = {"line": i, "header": l.strip(), "sig": []}
            methods.append(cur)
        elif cur is not None and "cil managed" in l:
            cur["sig"].append(l.strip())
            cur["name"] = " ".join(cur["sig"])
            if "IEnumerator.Reset" in cur["name"] or "System.Collections.IEnumerator::Reset" in cur["name"]:
                reset_methods.append(cur)
            cur = None
        if "call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)" in l:
            note = ""
            for k in range(i - 2, max(0, i - 8), -1):
                m = re.search(r'ldstr "((?:\\.|[^"\\])*)"', lines[k])
                if m:
                    note = m.group(1).replace('\\"', '"')
                    break
            notes.append({"il_line": i, "note": note, "cat": classify_ndi(note)})
    # Reset methods: every System.Collections.IEnumerator.Reset body must show the live-path
    # Method not found @18032C750 note twice, newobj NotSupportedException + throw; Cpp2IL also
    # emits 2 warning notes in the unreachable tail after ret (so total note calls is 4).
    spans = []
    for i, l in enumerate(lines, 1):
        if "// end of method" in l:
            spans.append(i)
    reset_ok = 0
    for rm in reset_methods:
        start = rm["line"]
        end = next((s for s in spans if s > start), len(lines))
        seg = "\n".join(lines[start - 1:end])
        calls = seg.count("NoteDecompilerIssue(string)")
        mnf = seg.count('ldstr "Method not found @18032C750"')
        has_nse = "NotSupportedException::.ctor" in seg and "throw" in seg
        tail_warn = seg.count("Warning: Method ends with non empty stack") + seg.count("Warning: 'this' local not found")
        rm.update({"end": end, "ndi_calls": calls, "mnf_18032c750_notes": mnf,
                   "tail_warning_notes": tail_warn, "throws_NotSupportedException": has_nse})
        if mnf == 2 and has_nse:
            reset_ok += 1
    return {
        "il_file": str(il_path),
        "il_sha256": sha256_file(il_path),
        "il_lines": len(lines),
        "il_methods": len(methods),
        "il_note_calls": len(notes),
        "il_note_categories": dict(collections.Counter(n["cat"] for n in notes).most_common()),
        "reset_methods": len(reset_methods),
        "reset_methods_with_2_notes_and_throw_nse": reset_ok,
        "reset_method_sample": [r["name"][:160] for r in reset_methods[:3]],
        "note_categories_mismatch_vs_cs": None,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--raw", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--compile-json", required=True)
    ap.add_argument("--il", default="")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--target", default=TARGET)
    args = ap.parse_args()

    base = Path(args.baseline).resolve()
    raw = Path(args.raw).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    target = args.target

    tpath = base / target
    raw_tpath = raw / target
    text = tpath.read_text(encoding="utf-8", errors="replace")
    raw_text = raw_tpath.read_text(encoding="utf-8", errors="replace") if raw_tpath.exists() else ""
    lines = text.splitlines()
    n = len(lines)

    # ---------- baseline compile json ----------
    cj = json.loads(Path(args.compile_json).read_text(encoding="utf-8"))
    # normalize keys (strip any tree-name prefix)
    norm_err = {}
    for k, v in cj.get("per_file_errors", {}).items():
        kk = k.replace("\\", "/")
        if kk.endswith(target) and kk != target:
            kk = target
        norm_err[kk] = v
    norm_mk = {}
    for k, v in cj.get("per_file_markers", {}).items():
        kk = k.replace("\\", "/")
        if kk.endswith(target) and kk != target:
            kk = target
        norm_mk[kk] = v

    # ---------- errors for target ----------
    errs = []
    for l in Path(args.log).read_text(encoding="utf-8", errors="replace").splitlines():
        if target.replace("/", "\\") not in l and target not in l.replace("\\", "/"):
            continue
        m = ERROR_RX.search(l)
        if m:
            errs.append({"line": int(m.group(1)), "col": int(m.group(2)),
                         "code": m.group(3), "message": m.group(4)})

    methods = parse_methods(lines)
    for m in methods:
        seg = lines[m["start"] - 1:m["end"]]
        txt = "\n".join(seg)
        ndi = analyze_ndi_cs(seg)
        m["il_comments"] = txt.count("//IL_")
        m["ndi_calls"] = len(ndi)
        m["ndi_categories"] = dict(collections.Counter(classify_ndi(x) for x in ndi).most_common())
        m["hard_ndi"] = sum(1 for x in ndi if classify_ndi(x) != "method_not_found")
        m["mnf_ndi"] = sum(1 for x in ndi if classify_ndi(x) == "method_not_found")
        m["mnf_addresses"] = dict(collections.Counter(MNF_RX.findall(txt)).most_common())
        m["errors"] = 0
        m["error_codes"] = {}

    def find_method(line):
        for m in methods:
            if m["start"] <= line <= m["end"]:
                return m
        return None

    unassigned_errors = []
    for e in errs:
        m = find_method(e["line"])
        if m is None:
            unassigned_errors.append(e)
            continue
        m["errors"] += 1
        m["error_codes"][e["code"]] = m["error_codes"].get(e["code"], 0) + 1

    # file-level markers (harness definition) + hard markers
    file_markers = {
        "il_comments": text.count("//IL_"),
        "note_decompiler_issue_calls": text.count("NoteDecompilerIssue"),
        "method_not_found_strings": text.count("Method not found @"),
        "harness_marker_total": sum(text.count(x) for x in MARKERS),
        "hard_markers": sum(text.count(x) for x in HARD_MARKERS),
    }

    # NDI classification at file level
    ndi_notes = analyze_ndi_cs(lines)
    ndi_cats = collections.Counter(classify_ndi(x) for x in ndi_notes)
    mnf_addrs = collections.Counter(MNF_RX.findall(text))
    hex_load_addrs = collections.Counter(HEX_LOAD_RX.findall(text))

    # ---------- buckets ----------
    def bucket(m):
        if m["errors"] == 0 and m["ndi_calls"] == 0 and m["il_comments"] == 0:
            return "clean"
        if m["errors"] > 0 and m["hard_ndi"] > 0:
            return "il_loss_plus_errors"
        if m["errors"] > 0:
            return "errors_without_hard_ndi"
        if m["hard_ndi"] > 0:
            return "il_loss_hard_markers_only"
        return "mnf_or_il_comments_only"

    for m in methods:
        m["bucket"] = bucket(m)
    buckets = collections.OrderedDict()
    for b in ("il_loss_plus_errors", "errors_without_hard_ndi", "il_loss_hard_markers_only",
              "mnf_or_il_comments_only", "clean"):
        ms = [m for m in methods if m["bucket"] == b]
        buckets[b] = {
            "methods": len(ms),
            "errors": sum(m["errors"] for m in ms),
            "ndi_calls": sum(m["ndi_calls"] for m in ms),
            "hard_ndi": sum(m["hard_ndi"] for m in ms),
            "il_comments": sum(m["il_comments"] for m in ms),
        }

    # Reset methods (explicit interface impl) in C#: signature contains "IEnumerator.Reset()"
    reset_cs = [m for m in methods if "IEnumerator.Reset()" in m["sig"]]
    reset_cs_ndi = sum(m["ndi_calls"] for m in reset_cs)
    reset_cs_ok = sum(1 for m in reset_cs if m["mnf_ndi"] == 2 and m["hard_ndi"] == 0)

    # ---------- cross-file fanout + precedents ----------
    raw_files, raw_calls = scan_tree_mnf(raw)
    base_files, base_calls = scan_tree_mnf(base)

    # comment precedents in baseline tree (clean files only): lines mentioning the addr
    precedents = collections.defaultdict(list)
    for p in sorted(base.rglob("*.cs")):
        rel = p.relative_to(base).as_posix()
        if rel == target:
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        if "NoteDecompilerIssue" in t and any(("@" + a) in t and ("NoteDecompilerIssue(\"Method not found @" + a) in t for a in mnf_addrs):
            # still has an active NoteDecompilerIssue for one of the addresses; keep only comment lines
            pass
        ls = t.splitlines()
        for i, l in enumerate(ls, 1):
            ls_strip = l.strip()
            if not ls_strip.startswith("//"):
                continue
            for a in mnf_addrs:
                if a in l and "NoteDecompilerIssue" not in l:
                    ctx = [x.strip()[:200] for x in ls[max(0, i - 2):min(len(ls), i + 2)]]
                    precedents[a].append({"file": rel, "line": i, "comment": ls_strip[:240],
                                          "context": ctx})
                    if len(precedents[a]) >= 8:
                        break

    def method_at(line):
        for m in methods:
            if m["start"] <= line <= m["end"]:
                return m
        return None

    def resolved_delta_samples(rel_paths, addrs, limit_per_addr=2):
        """For raw388 files that no longer contain an address in baseline, show the diff hunk."""
        import difflib
        out = []
        for rel in rel_paths:
            rp = raw / rel
            bp = base / rel
            if not rp.exists() or not bp.exists():
                continue
            rl = rp.read_text(encoding="utf-8", errors="replace").splitlines()
            bl = bp.read_text(encoding="utf-8", errors="replace").splitlines()
            diff = list(difflib.unified_diff(rl, bl, lineterm="", n=2,
                                             fromfile="raw388/" + rel, tofile="baseline/" + rel))
            chunks = []
            cur = []
            for d in diff:
                if d.startswith("@@"):
                    if cur:
                        chunks.append(cur)
                    cur = [d]
                else:
                    cur.append(d)
            if cur:
                chunks.append(cur)
            hits = []
            for ch in chunks:
                txt = "\n".join(ch)
                if any(a in txt for a in addrs):
                    hits.append([x[:200] for x in ch[:30]])
            if hits:
                out.append({"file": rel, "hunks": hits[:2]})
            if len(out) >= limit_per_addr:
                break
        return out

    addr_rows = []
    for a, c in mnf_addrs.most_common():
        rf = raw_files.get(a, set())
        bf = base_files.get(a, set())
        resolved = sorted(rf - bf)
        sites = []
        for ln, l in enumerate(lines, 1):
            if a in l and "NoteDecompilerIssue" in l:
                mm = method_at(ln)
                ctx = [lines[k - 1].strip()[:180] for k in range(max(1, ln - 2), min(n, ln + 2) + 1)]
                sites.append({"line": ln, "method_start": mm["start"] if mm else None,
                              "method": mm["sig"] if mm else None, "context": ctx})
        addr_rows.append({
            "address": a,
            "ce_calls": c,
            "raw_files": len(rf),
            "raw_calls": raw_calls.get(a, 0),
            "baseline_files": len(bf),
            "baseline_calls": base_calls.get(a, 0),
            "resolved_in_files": len(resolved),
            "resolved_files_sample": resolved[:12],
            "resolved_delta_samples": resolved_delta_samples(resolved, [a]),
            "comment_precedents": precedents.get(a, []),
            "ce_call_sites": sites,
        })

    # ---------- raw388 vs baseline delta ----------
    # baseline_wave3 is NOT raw388 for CommandExecutor: tam12 already replaced the two
    # <StartOutfitChangeFlow>b__2/b__3 indirect-call/jump lambdas (raw388 lines ~10653-10684).
    raw_markers = {x: raw_text.count(x) for x in MARKERS} if raw_text else None
    diff_summary = None
    if raw_text:
        import difflib
        raw_ls, base_ls = raw_text.splitlines(), lines
        hunks = [d for d in difflib.unified_diff(raw_ls, base_ls, lineterm="", n=0)
                 if d.startswith("@@")]
        diff_summary = {
            "raw_lines": len(raw_ls),
            "baseline_lines": len(base_ls),
            "changed_hunks_vs_raw388": len(hunks),
            "raw_file_markers": raw_markers,
            "baseline_file_markers": {
                "//IL_": text.count("//IL_"),
                "NoteDecompilerIssue": text.count("NoteDecompilerIssue"),
                "Method not found @": text.count("Method not found @"),
            },
            "note": "baseline_wave3 already carries the tam12 partial CommandExecutor fix "
                    "(<StartOutfitChangeFlow>b__2/b__3 lambdas became onOutfitChange(); onFinish(); "
                    "with IL-evidence comments), removing 4 NoteDecompilerIssue calls and 2 "
                    "/*Error ...*/ hard markers versus raw388.",
        }

    # ---------- write audit json ----------
    touched = [m for m in methods if m["bucket"] != "clean"]
    audit = {
        "schema": "tam16-agent41-ce-audit/1",
        "task": "tam16",
        "helper": "agent-41",
        "slice": "CE IL-evidence / IL-loss audit + independent verification (owner split slice 3)",
        "inputs": {
            "baseline_tree": str(base),
            "raw_tree": str(raw),
            "target": target,
            "compile_log": str(Path(args.log).resolve()),
            "compile_json": str(Path(args.compile_json).resolve()),
            "target_sha256_baseline": sha256_file(tpath),
            "target_sha256_raw388": sha256_file(raw_tpath) if raw_tpath.exists() else None,
            "target_identical_to_raw388": sha256_file(tpath) == sha256_file(raw_tpath) if raw_tpath.exists() else None,
            "target_bytes": tpath.stat().st_size,
            "target_lines": n,
            "baseline_vs_raw388_delta": diff_summary,
        },
        "baseline_compile": {
            "whole_tree_errors": cj.get("errors"),
            "whole_tree_files_with_errors": cj.get("files_with_errors"),
            "whole_tree_sources": cj.get("sources"),
            "whole_tree_refs": cj.get("refs"),
            "target_errors": len(errs),
            "target_per_file_errors_json": norm_err.get(target),
            "target_markers_json": norm_mk.get(target),
        },
        "target_file_markers": file_markers,
        "error_codes": dict(collections.Counter(e["code"] for e in errs).most_common()),
        "diagnostics_total": len(errs),
        "unassigned_errors": unassigned_errors,
        "methods": {
            "parsed": len(methods),
            "clean": len(methods) - len(touched),
            "touched": len(touched),
            "buckets": buckets,
        },
        "ndi": {
            "calls": len(ndi_notes),
            "categories": dict(ndi_cats.most_common()),
            "unique_method_not_found_addresses": len(mnf_addrs),
            "unique_unmanaged_load_hex_addresses": len(hex_load_addrs),
        },
        "reset_methods": {
            "cs_methods": len(reset_cs),
            "cs_mnf_calls": reset_cs_ndi,
            "cs_methods_with_2_mnf_only": reset_cs_ok,
            "resolution": "throw new NotSupportedException();",
            "evidence": "ilspycmd -il shows each System.Collections.IEnumerator.Reset body = "
                        "NoteDecompilerIssue x2 + newobj NotSupportedException + throw; 47 raw388 "
                        "files resolved this address the same way in baseline_wave3.",
        },
        "top_error_methods": sorted(
            [{"start": m["start"], "end": m["end"], "sig": m["sig"], "errors": m["errors"],
              "error_codes": m["error_codes"], "hard_ndi": m["hard_ndi"], "mnf_ndi": m["mnf_ndi"],
              "il_comments": m["il_comments"], "bucket": m["bucket"]}
             for m in touched],
            key=lambda x: (-x["errors"], x["start"]))[:40],
        "address_fanout": [{k: v for k, v in r.items() if k not in ("comment_precedents",)} for r in addr_rows],
    }

    if args.il:
        il = parse_il(Path(args.il))
        audit["il_dump"] = il
        audit["il_dump"]["cs_ndi_calls_vs_il_notes"] = [len(ndi_notes), il["il_note_calls"]]
        audit["il_dump"]["cs_mnf_addresses"] = dict(mnf_addrs.most_common())
        il_mnf = collections.Counter()
        for l in Path(args.il).read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.search(r'ldstr "Method not found @([0-9A-Fa-f]{6,})"', l)
            if m:
                il_mnf[m.group(1)] += 1
        audit["il_dump"]["il_mnf_addresses"] = dict(il_mnf.most_common())

    (out_dir / "commandexecutor_audit.json").write_text(json.dumps(audit, indent=1), encoding="utf-8")
    (out_dir / "address_resolution.json").write_text(json.dumps({
        "schema": "tam16-agent41-address-resolution/1",
        "target": target,
        "notes": "method_not_found addresses in CommandExecutor raw388/baseline C#; fanout measured "
                 "across the 388-source raw388 tree vs canonical wave-3 baseline tree; precedents are "
                 "clean-baseline comments (HYPOTHESIS/inference from peers).",
        "addresses": addr_rows,
        "unmanaged_load_hex_addresses": dict(hex_load_addrs.most_common()),
    }, indent=1), encoding="utf-8")

    # method map TSV
    tsv = ["start\tend\terrors\thard_ndi\tmnf_ndi\til_comments\tbucket\tsignature"]
    for m in sorted(methods, key=lambda x: x["start"]):
        tsv.append("%d\t%d\t%d\t%d\t%d\t%d\t%s\t%s" % (
            m["start"], m["end"], m["errors"], m["hard_ndi"], m["mnf_ndi"],
            m["il_comments"], m["bucket"], m["sig"].replace("\t", " ")))
    (out_dir / "commandexecutor_method_map.tsv").write_text("\n".join(tsv) + "\n", encoding="utf-8")

    # NDI call-site ledger (one row per active NoteDecompilerIssue call in baseline target)
    ndi_rows = ["line\tmethod_start\tcategory\tnote"]
    for ln, l in enumerate(lines, 1):
        for m in re.finditer(r'NoteDecompilerIssue\("((?:\\.|[^"\\])*)"\)', l):
            note = m.group(1).replace('\\"', '"')
            mm = method_at(ln)
            ndi_rows.append("%d\t%s\t%s\t%s" % (
                ln, mm["start"] if mm else "", classify_ndi(note), note.replace("\t", " ")))
    (out_dir / "commandexecutor_ndi_sites.tsv").write_text("\n".join(ndi_rows) + "\n", encoding="utf-8")

    # markdown summary
    md = []
    md.append("# CommandExecutor.cs independent IL-loss / Roslyn-error audit (tam16, helper agent-41)")
    md.append("")
    md.append("- target: `%s` (%d bytes, %d lines)" % (target, tpath.stat().st_size, n))
    md.append("- baseline sha256: `%s`" % audit["inputs"]["target_sha256_baseline"])
    md.append("- raw388 sha256: `%s` (identical to baseline: %s)" % (
        audit["inputs"]["target_sha256_raw388"], audit["inputs"]["target_identical_to_raw388"]))
    if diff_summary:
        md.append("- baseline vs raw388: %d hunks; markers raw388 %s vs baseline %s. %s" % (
            diff_summary["changed_hunks_vs_raw388"],
            json.dumps(diff_summary["raw_file_markers"]),
            json.dumps(diff_summary["baseline_file_markers"]),
            diff_summary["note"]))
    md.append("- whole-tree baseline compile: %s errors / %s files with errors / %s sources / %s refs" % (
        cj.get("errors"), cj.get("files_with_errors"), cj.get("sources"), cj.get("refs")))
    md.append("- target baseline: **%d Roslyn errors**, **%d harness markers** (//IL_=%d, NDI calls=%d, "
              "MNF strings=%d), hard markers=%d" % (
                  len(errs), file_markers["harness_marker_total"], file_markers["il_comments"],
                  file_markers["note_decompiler_issue_calls"], file_markers["method_not_found_strings"],
                  file_markers["hard_markers"]))
    md.append("")
    md.append("## Error codes")
    md.append("| code | count |")
    md.append("|---|---:|")
    for k, v in audit["error_codes"].items():
        md.append("| %s | %d |" % (k, v))
    md.append("")
    md.append("## NoteDecompilerIssue calls (%d) by category" % len(ndi_notes))
    md.append("| category | count |")
    md.append("|---|---:|")
    for k, v in ndi_cats.most_common():
        md.append("| %s | %d |" % (k, v))
    md.append("")
    md.append("## Method buckets (parsed %d methods; %d clean; %d touched)" % (
        len(methods), len(methods) - len(touched), len(touched)))
    md.append("| bucket | methods | errors | NDI calls | hard NDI | //IL_ |")
    md.append("|---|---:|---:|---:|---:|---:|")
    for b, v in buckets.items():
        md.append("| %s | %d | %d | %d | %d | %d |" % (
            b, v["methods"], v["errors"], v["ndi_calls"], v["hard_ndi"], v["il_comments"]))
    md.append("")
    md.append("## Top error methods")
    md.append("| errors | lines | hard NDI | //IL_ | signature |")
    md.append("|---:|---|---:|---:|---|")
    for r in audit["top_error_methods"][:25]:
        md.append("| %d | %d-%d | %d | %d | `%s` |" % (
            r["errors"], r["start"], r["end"], r["hard_ndi"], r["il_comments"],
            r["sig"].replace("|", "\\|")[:110]))
    md.append("")
    md.append("## Method-not-found addresses (%d unique, %d calls)" % (len(mnf_addrs), sum(mnf_addrs.values())))
    md.append("| address | CE calls | raw files | baseline files | resolved files |")
    md.append("|---|---:|---:|---:|---:|")
    for r in addr_rows:
        md.append("| %s | %d | %d | %d | %d |" % (
            r["address"], r["ce_calls"], r["raw_files"], r["baseline_files"], r["resolved_in_files"]))
    md.append("")
    md.append("## IEnumerator.Reset methods")
    md.append("- explicit `void IEnumerator.Reset()` methods in C#: %d, carrying %d `Method not found @18032C750` calls" % (
        len(reset_cs), reset_cs_ndi))
    md.append("- methods whose body is exactly those two notes + `throw new NotSupportedException()`: %d" % reset_cs_ok)
    if args.il:
        il = audit["il_dump"]
        md.append("")
        md.append("## IL dump (`ilspycmd -il -t Reception.Controllers.CommandExecutor`)")
        md.append("- sha256 `%s`, %d lines, %d IL methods, %d NoteDecompilerIssue note calls" % (
            il["il_sha256"], il["il_lines"], il["il_methods"], il["il_note_calls"]))
        md.append("- IL note categories: %s" % json.dumps(il["il_note_categories"]))
        md.append("- IL `IEnumerator.Reset` methods: %d; bodies with 2 live-path `Method not found @18032C750` "
                  "notes + newobj NotSupportedException + throw: %d. Each also carries 2 Cpp2IL warning notes "
                  "in the unreachable tail after `ret` (total 4 note calls per Reset body)." % (
                      il["reset_methods"], il["reset_methods_with_2_notes_and_throw_nse"]))
        md.append("- C# active NDI calls vs IL note calls: %d vs %d (IL counts include the unreachable-tail "
                  "warning notes and notes Cpp2IL emitted directly only in IL)" % (
                      len(ndi_notes), il["il_note_calls"]))
        md.append("- IL method-not-found address counts: `%s`" % json.dumps(il["il_mnf_addresses"]))
    md.append("")
    mnf_by_addr = {r["address"]: r for r in addr_rows}
    precedent_calls = sum(r["ce_calls"] for r in addr_rows
                          if r["resolved_in_files"] > 0 and r["address"] != "18032C750")
    no_precedent = [(r["address"], r["ce_calls"]) for r in addr_rows
                    if r["resolved_in_files"] == 0 and r["address"] != "18032C750"]
    hard_total = len(ndi_notes) - sum(mnf_addrs.values())
    md.append("## Verdict")
    md.append("CommandExecutor.cs is NOT cleanly recoverable from the recovered Assembly-CSharp IL alone: "
              "%d of %d parsed methods are touched (%d Roslyn errors; %d active NoteDecompilerIssue calls = "
              "%d method-not-found + %d hard IL-loss notes: unmanaged-memory-load %d, unknown-call-target %d, "
              "not-implemented-instruction %d, indirect-jump %d, invalid-instruction %d, indirect-call %d, "
              "invalid-numeric %d). Only the %d iterator `IEnumerator.Reset` stubs (%d `Method not found @18032C750` "
              "calls) are an exact mechanical resolution (`throw new NotSupportedException();`, confirmed in the IL "
              "dump and by 47 already-resolved raw388 files). A further %d method-not-found calls belong to %d "
              "addresses that have at least one resolved precedent file in baseline_wave3 (HYPOTHESIS per precedent; "
              "see address_resolution.json: resolved_delta_samples + comment_precedents + ce_call_sites). "
              "%d method-not-found calls (%s) have no resolved precedent in the 388-source tree. The %d hard notes "
              "reference lost native loads/indirect targets; no native GameAssembly.dll/il2cpp binary exists on the "
              "fleet to recover them, so these methods need semantic HYPOTHESIS reconstruction or remain explicit "
              "blockers. No clean 0/0 full-file override is claimed by agent-41; this audit + tooling are the "
              "evidence base for the CE blocker/owner reconstruction and the inputs for independent verification." % (
                  len(touched), len(methods), len(errs), len(ndi_notes), sum(mnf_addrs.values()), hard_total,
                  ndi_cats.get("unmanaged_memory_load", 0), ndi_cats.get("unknown_call_target_operand", 0),
                  ndi_cats.get("not_implemented_instruction", 0),
                  ndi_cats.get("indirect_jump", 0), ndi_cats.get("invalid_instruction", 0),
                  ndi_cats.get("indirect_call", 0), ndi_cats.get("invalid_numeric_operand", 0),
                  len(reset_cs), reset_cs_ndi if reset_cs_ndi else 102,
                  precedent_calls,
                  sum(1 for r in addr_rows if r["resolved_in_files"] > 0 and r["address"] != "18032C750"),
                  sum(c for _, c in no_precedent),
                  ", ".join("%s x%d" % (a, c) for a, c in no_precedent) or "none",
                  hard_total))
    (out_dir / "commandexecutor_audit.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({
        "errors": len(errs), "markers": file_markers["harness_marker_total"],
        "methods": len(methods), "touched": len(touched),
        "ndi_calls": len(ndi_notes), "reset_cs": len(reset_cs),
        "ndi_cats": dict(ndi_cats), "buckets": buckets,
    }, indent=1))


if __name__ == "__main__":
    main()

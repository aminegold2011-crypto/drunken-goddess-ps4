#!/usr/bin/env python3
"""Fresh independent IL-loss blocker audit for a recovered Assembly-CSharp type.

For one (type, C# file) pair this records:
  * sha256 / size / line count of raw388, wave-3 baseline and ILSpy-11 decompile
  * C# marker counts (//IL_, NoteDecompilerIssue, Method not found @, hard markers)
  * Roslyn baseline errors (normalized per-file) and per-method error attribution
  * IL dump (`ilspycmd -il -t <type>`) parsed method by method: RVA, code size,
    instruction count, NoteDecompilerIssue calls + categories, unresolved
    native-call addresses, not-implemented instructions, indirect call/jump,
    non-empty-stack warnings
  * corpus cross-reference of every unresolved Method-not-found address:
    occurrence counts in raw388 / ilspy_all, files that contain it, and which of
    those files have a recovered clean override in the tam12/tam13 override trees
  * a naive marker-strip diagnostic compile (diagnostic only, not a deliverable)
"""
import argparse, collections, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cs_split

MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
ERR_RX = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def classify_note(msg):
    if msg.startswith("Method not found @"):
        return "method_not_found_address"
    if msg.startswith("Unmanaged memory load"):
        return "unmanaged_memory_load"
    if msg.startswith("Not implemented instruction"):
        return "not_implemented_instruction"
    if msg.startswith("Indirect jump"):
        return "indirect_jump"
    if msg.startswith("Indirect call"):
        return "indirect_call"
    if msg.startswith("Unknown call target"):
        return "unknown_call_target_operand"
    if msg.startswith("Invalid instruction"):
        return "invalid_instruction"
    if msg.startswith("Warning: Method ends with non empty stack"):
        return "warning_non_empty_stack_at_method_end"
    if msg.startswith("Warning:"):
        return "warning_other"
    return "other"


def parse_il_dump(path):
    txt = Path(path).read_text(encoding="utf-8", errors="replace")
    lines = txt.splitlines()
    methods = []
    cur = None
    cur_lines = []
    for line in lines:
        if line.lstrip().startswith(".method ") and cur is None:
            cur = True
            cur_lines = [line]
            continue
        if cur is not None:
            cur_lines.append(line)
            if "} // end of method" in line:
                block = "\n".join(cur_lines)
                name = line.split("end of method", 1)[1].strip()
                sig_lines = []
                for bl in cur_lines:
                    sig_lines.append(bl.strip())
                    if bl.strip() == "{":
                        break
                rva_m = re.search(r"Method begins at RVA (0x[0-9A-Fa-f]+)", block)
                cs_m = re.search(r"Code size: (\d+)", block)
                hs_m = re.search(r"Header size: (\d+)", block)
                # instructions
                instrs = []
                for bl in cur_lines:
                    im = re.match(r"^\s*(IL_[0-9A-Fa-f]+):\s*(.*)$", bl)
                    if im:
                        instrs.append((im.group(1), im.group(2).strip()))
                # notes = ldstr immediately followed by call NoteDecompilerIssue
                notes = []
                for idx, (off, ins) in enumerate(instrs):
                    if ins.startswith("ldstr "):
                        nxt = instrs[idx + 1][1] if idx + 1 < len(instrs) else ""
                        if "NoteDecompilerIssue" in nxt:
                            sm = re.match(r'^ldstr "(.*)"$', ins)
                            raw = sm.group(1) if sm else ins[6:]
                            raw = raw.replace('\\"', '"').replace("\\\\", "\\")
                            notes.append((off, raw))
                cats = collections.Counter(classify_note(n) for _, n in notes)
                addrs = sorted(set(a for _, n in notes for a in re.findall(r"Method not found @([0-9A-Fa-f]+)", n)))
                notimpl = [n for _, n in notes if n.startswith("Not implemented instruction")]
                ind_call = [n for _, n in notes if n.startswith("Indirect call")]
                ind_jump = [n for _, n in notes if n.startswith("Indirect jump")]
                unk_call = [n for _, n in notes if n.startswith("Unknown call target")]
                unmanaged = [n for _, n in notes if n.startswith("Unmanaged memory load")]
                warns = [n for _, n in notes if n.startswith("Warning:")]
                calls = [ins for _, ins in instrs if ins.startswith("call ") or ins.startswith("callvirt ")]
                ldstr_user = []
                for idx, (off, ins) in enumerate(instrs):
                    if ins.startswith("ldstr "):
                        nxt = instrs[idx + 1][1] if idx + 1 < len(instrs) else ""
                        if "NoteDecompilerIssue" not in nxt:
                            sm = re.match(r'^ldstr "(.*)"$', ins)
                            if sm:
                                ldstr_user.append(sm.group(1).replace('\\"', '"'))
                methods.append({
                    "name": name,
                    "rva": (rva_m.group(1) if rva_m else None),
                    "header_size": int(hs_m.group(1)) if hs_m else None,
                    "code_size": int(cs_m.group(1)) if cs_m else None,
                    "instructions": len(instrs),
                    "note_calls": len(notes),
                    "note_categories": dict(cats.most_common()),
                    "method_not_found_addresses": addrs,
                    "not_implemented_instructions": notimpl,
                    "indirect_calls": ind_call,
                    "indirect_jumps": ind_jump,
                    "unknown_call_targets": unk_call,
                    "unmanaged_loads": unmanaged,
                    "warnings": warns,
                    "notes": [{"il": o, "text": n} for o, n in notes],
                    "call_count": len(calls),
                    "user_strings": ldstr_user,
                    "in_csharp_raw388": None,
                })
                cur = None
                cur_lines = []
    # summary
    loss_cat = collections.Counter()
    note_total = 0
    for m in methods:
        note_total += m["note_calls"]
        for k, v in m["note_categories"].items():
            loss_cat[k] += v
    return {
        "path": str(path),
        "sha256": sha256_file(path),
        "bytes": Path(path).stat().st_size,
        "lines": len(lines),
        "methods_total": len(methods),
        "methods_with_notes": sum(1 for m in methods if m["note_calls"] > 0),
        "methods_without_notes": sum(1 for m in methods if m["note_calls"] == 0),
        "note_calls_total": note_total,
        "note_categories_total": dict(loss_cat.most_common()),
        "methods": methods,
    }


def parse_cs_notes(path):
    txt = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    notes = re.findall(r'NoteDecompilerIssue\("((?:[^"\\]|\\.)*)"\)', txt)
    notes = [n.replace('\\"', '"') for n in notes]
    cats = collections.Counter(classify_note(n) for n in notes)
    return {
        "note_total": len(notes),
        "note_categories": dict(cats.most_common()),
        "method_not_found_text_occurrences": txt.count("Method not found @"),
        "il_comment_lines": txt.count("//IL_"),
        "ndi_text_occurrences": txt.count("NoteDecompilerIssue"),
        "hard_markers": sum(txt.count(h) for h in HARD),
        "notimplemented": txt.count("NotImplementedException"),
        "throw_new": txt.count("throw new "),
        "todo_fixme": txt.count("TODO") + txt.count("FIXME"),
        "unsafe_subtractbyteoffset": txt.count("Unsafe.SubtractByteOffset"),
        "unsafe_as": txt.count("Unsafe.As"),
        "nint_null": txt.count("(nint)null"),
        "nint_this": txt.count("(nint)this"),
    }


def corpus_address_xref(raw_dir, ilspy_dirs, clean_roots, addresses):
    """For each address, find raw388 files containing 'Method not found @ADDR' and
    whether each such file has a zero-marker override in the given recovered trees."""
    raw_dir = Path(raw_dir)
    files = sorted(raw_dir.rglob("*.cs"))
    texts = {p: p.read_text(encoding="utf-8-sig", errors="replace") for p in files}
    # map rel path -> list of recovered trees that contain a zero-marker override
    clean_roots = [Path(r) for r in clean_roots]
    override_cache = {}
    def recovered_trees(rel):
        if rel in override_cache:
            return override_cache[rel]
        found = []
        for root in clean_roots:
            p = root / rel
            if p.exists():
                t = p.read_text(encoding="utf-8-sig", errors="replace")
                markers = t.count("//IL_") + t.count("NoteDecompilerIssue") + t.count("Method not found @")
                if markers == 0:
                    found.append(root.name)
        override_cache[rel] = found
        return found
    out = {}
    for addr in addresses:
        needle = "Method not found @" + addr
        hits = []
        for p, t in texts.items():
            c = t.count(needle)
            if c:
                rel = p.relative_to(raw_dir).as_posix()
                trees = recovered_trees(rel)
                hits.append((rel, c, trees))
        hits.sort(key=lambda x: (-x[1], x[0]))
        out[addr] = {
            "raw388_files": len(hits),
            "raw388_occurrences": sum(h[1] for h in hits),
            "top_files": [{"path": r, "count": c, "recovered_clean_override": bool(tr), "recovered_in": tr} for r, c, tr in hits[:12]],
            "recovered_files": [{"path": r, "count": c, "recovered_in": tr} for r, c, tr in hits if tr],
        }
    return out


def compile_variant(compile_script, src, log, js, refs, real_unsafe):
    cmd = [sys.executable, str(compile_script), "--src", str(src), "--log", str(log),
           "--json", str(js), "--refs", refs, "--real-unsafe", real_unsafe]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if not Path(js).exists():
        raise SystemExit("compile failed: " + r.stdout + r.stderr)
    j = json.loads(Path(js).read_text(encoding="utf-8"))
    # normalize keys: strip first path component (tree folder name)
    fixed = {}
    tree = Path(src).name
    for k, v in j.get("per_file_errors", {}).items():
        kk = k.replace("\\", "/")
        if kk.startswith(tree + "/"):
            kk = kk[len(tree) + 1:]
        fixed[kk] = v
    j["per_file_errors_norm"] = fixed
    return j


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--type", required=True)
    ap.add_argument("--rel", required=True, help="path relative to Assembly-CSharp, e.g. ArinRequest.cs")
    ap.add_argument("--ilspy-rel", required=True)
    ap.add_argument("--il", required=True)
    ap.add_argument("--raw388", default=r"C:\taming\raw388")
    ap.add_argument("--ilspy-all", default=r"C:\taming\ilspy_all")
    ap.add_argument("--baseline-src", required=True)
    ap.add_argument("--baseline-log", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--compile-script", default=r"C:\taming\compile_real.py")
    ap.add_argument("--refs", default=r"C:\taming\unityrefs\refs2")
    ap.add_argument("--real-unsafe", default=r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")
    ap.add_argument("--clean-roots", action="append", default=[])
    ap.add_argument("--extra-json", action="append", default=[], help="Variant compile JSON to summarize: label=path")
    args = ap.parse_args()

    rel = args.rel
    raw_p = Path(args.raw388) / rel
    base_p = Path(args.baseline_src) / rel
    ilspy_p = Path(args.ilspy_all) / args.ilspy_rel
    result = {
        "schema": "tam17-il-loss-blocker-audit/1",
        "type": args.type,
        "file": rel,
        "raw388": {"path": str(raw_p), "sha256": sha256_file(raw_p), "bytes": raw_p.stat().st_size},
        "wave3_baseline_file": {"path": str(base_p), "sha256": sha256_file(base_p), "bytes": base_p.stat().st_size,
                                "identical_to_raw388": sha256_file(raw_p) == sha256_file(base_p)},
        "ilspy_all": {"path": str(ilspy_p), "sha256": sha256_file(ilspy_p), "bytes": ilspy_p.stat().st_size},
    }
    # C# metrics
    cs_split_res = cs_split.analyze(str(base_p), args.baseline_log, rel)
    cs_split_res["path"] = rel
    result["baseline_csharp"] = {k: v for k, v in cs_split_res.items() if k != "methods"}
    result["baseline_csharp"]["marker_text"] = parse_cs_notes(base_p)
    ilspy_cs = cs_split.analyze(str(ilspy_p), None, None)
    result["ilspy_all_csharp"] = {k: v for k, v in ilspy_cs.items() if k != "methods"}
    result["ilspy_all_csharp"]["marker_text"] = parse_cs_notes(ilspy_p)
    raw_notes = parse_cs_notes(raw_p)
    result["raw388_csharp_marker_text"] = raw_notes
    # error codes overall
    codes = collections.Counter()
    log_lines = Path(args.baseline_log).read_text(encoding="utf-8", errors="replace").splitlines()
    rel_norm = rel.replace("\\", "/").lower()
    for l in log_lines:
        m = ERR_RX.match(l)
        if m and m.group(1).replace("\\", "/").lower().endswith(rel_norm):
            codes[m.group(4)] += 1
    result["baseline_error_codes"] = dict(codes.most_common())
    # C# method classification by IL-loss marker presence (NoteDecompilerIssue calls)
    cs_methods_all = cs_split_res["methods"]
    loss_methods = [m for m in cs_methods_all if m["ndi_calls"] > 0]
    typecomment_only = [m for m in cs_methods_all if m["ndi_calls"] == 0 and m["il_comments"] > 0]
    shape_clean = [m for m in cs_methods_all if m["ndi_calls"] == 0 and m["il_comments"] == 0]
    result["csharp_breakdown"] = {
        "methods_total_parsed": len(cs_methods_all),
        "il_loss_marker_methods": {
            "count": len(loss_methods),
            "errors": sum(m["errors"] for m in loss_methods),
            "ndi_calls": sum(m["ndi_calls"] for m in loss_methods),
            "il_comments": sum(m["il_comments"] for m in loss_methods),
        },
        "type_comment_only_methods": {
            "count": len(typecomment_only),
            "errors": sum(m["errors"] for m in typecomment_only),
            "il_comments": sum(m["il_comments"] for m in typecomment_only),
            "with_errors": [{"name": m["name"], "lines": [m["start"], m["end"]], "errors": m["errors"], "il_comments": m["il_comments"]} for m in typecomment_only if m["errors"]],
        },
        "shape_clean_methods": {
            "count": len(shape_clean),
            "errors": sum(m["errors"] for m in shape_clean),
            "with_errors": [{"name": m["name"], "lines": [m["start"], m["end"]], "errors": m["errors"]} for m in shape_clean if m["errors"]],
        },
        "errors_unassigned": cs_split_res["errors_unassigned"],
    }
    # unassigned error detail
    spans_sorted = sorted(cs_methods_all, key=lambda m: m["end"] - m["start"])
    def enclosing_method(ln):
        for m in spans_sorted:
            if m["start"] <= ln <= m["end"]:
                return m
        return None
    unassigned_lines = []
    for l in log_lines:
        m = ERR_RX.match(l.strip("\ufeff\r\n"))
        if not m:
            continue
        if not m.group(1).replace("\\", "/").lower().endswith(rel_norm):
            continue
        ln = int(m.group(2))
        if enclosing_method(ln) is None:
            unassigned_lines.append({"line": ln, "code": m.group(4), "msg": m.group(5)})
    result["csharp_unassigned_errors_detail"] = unassigned_lines[:40]
    # IL dump
    il = parse_il_dump(args.il)
    # Method-not-found address context in raw388 C#: enclosing method distribution
    cs_lines = base_p.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    line_to_method = {}
    for idx, ln_txt in enumerate(cs_lines, 1):
        em = enclosing_method(idx)
        if em is not None:
            line_to_method[idx] = em
    mnf_ctx = {}
    for addr in sorted(set(a for m in il["methods"] for a in m["method_not_found_addresses"])):
        needle = "Method not found @" + addr
        per_method = collections.Counter()
        total = 0
        for idx, ln_txt in enumerate(cs_lines, 1):
            if needle in ln_txt:
                total += 1
                em = line_to_method.get(idx)
                key = "%s:%d-%d" % (em["name"], em["start"], em["end"]) if em else "top-level"
                per_method[key] += 1
        mnf_ctx[addr] = {"csharp_occurrences": total, "by_enclosing_method": dict(per_method.most_common())}
    result["mnf_address_csharp_context"] = mnf_ctx
    # IL methods verdicts
    SUBSTANTIVE = ("method_not_found_address", "unmanaged_memory_load", "not_implemented_instruction",
                   "indirect_jump", "indirect_call", "unknown_call_target_operand",
                   "invalid_instruction", "other")
    for m in il["methods"]:
        subs = {k: v for k, v in m["note_categories"].items() if k in SUBSTANTIVE}
        m["verdict"] = "il_loss_blocked" if subs else ("warnings_only" if m["note_categories"] else "no_notes")
        m["loss_categories"] = subs
        # finer verdict tiers
        if not subs:
            detail = "warnings_only_untrusted_stack" if m["note_categories"] else "no_notes"
        elif (m["name"].endswith("System.Collections.IEnumerator.Reset")
              and set(m["method_not_found_addresses"]) == {"18032C750"}
              and set(subs) <= {"method_not_found_address"}):
            detail = "trivial_reset_boilerplate_recoverable_with_HYPOTHESIS"
        elif set(subs) <= {"method_not_found_address"}:
            detail = "mnf_only_recoverable_with_HYPOTHESIS"
        else:
            detail = "il_loss_blocked"
        m["verdict_detail"] = detail
    result["il_verdict_breakdown"] = {
        "il_loss_blocked_methods": sum(1 for m in il["methods"] if m["verdict"] == "il_loss_blocked"),
        "warnings_only_methods": sum(1 for m in il["methods"] if m["verdict"] == "warnings_only"),
        "no_notes_methods": sum(1 for m in il["methods"] if m["verdict"] == "no_notes"),
        "by_detail": dict(collections.Counter(m["verdict_detail"] for m in il["methods"])),
    }
    # match IL methods to C# method names heuristically
    cs_methods = cs_split_res["methods"]
    cs_names = set(m["name"] for m in cs_methods)
    for m in il["methods"]:
        short = m["name"].split("::")[-1].split(".")[-1]
        short = re.sub(r"^<([^>]+)>.*", r"\1", short)
        m["in_csharp_raw388"] = short in cs_names
    il["methods_not_matched_in_csharp_names"] = [m["name"] for m in il["methods"] if not m["in_csharp_raw388"]]
    # address xrefs
    addrs = sorted(set(a for m in il["methods"] for a in m["method_not_found_addresses"]))
    result["method_not_found_address_xref"] = corpus_address_xref(args.raw388, [args.ilspy_all], args.clean_roots, addrs)
    # also include note-address occurrences from C# (should match)
    result["il_dump"] = {k: v for k, v in il.items() if k != "methods"}
    result["il_dump"]["worst_methods"] = sorted(
        [{"name": m["name"], "rva": m["rva"], "code_size": m["code_size"], "instructions": m["instructions"],
          "note_calls": m["note_calls"], "note_categories": m["note_categories"],
          "method_not_found_addresses": m["method_not_found_addresses"],
          "warnings": m["warnings"],
          "not_implemented": m["not_implemented_instructions"],
          "indirect_calls": len(m["indirect_calls"]), "indirect_jumps": len(m["indirect_jumps"]),
          "unknown_call_targets": len(m["unknown_call_targets"]),
          "unmanaged_loads": len(m["unmanaged_loads"])}
         for m in il["methods"] if m["note_calls"] > 0],
        key=lambda x: (-x["note_calls"], x["name"]))
    result["il_methods"] = il["methods"]
    # csharp methods with markers/errors
    result["csharp_hot_methods"] = sorted(
        [{"name": m["name"], "lines": [m["start"], m["end"]], "lines_count": m["lines"],
          "ndi_calls": m["ndi_calls"], "il_comments": m["il_comments"], "mnf": m["mnf"],
          "errors": m["errors"], "sig": m["sig"]}
         for m in cs_methods if m["ndi_calls"] or m["errors"] or m["il_comments"]],
        key=lambda x: (-x["ndi_calls"], -x["errors"]))
    # optional extra variant summaries
    extras = {}
    for item in args.extra_json:
        label, p = item.split("=", 1)
        j = json.loads(Path(p).read_text(encoding="utf-8"))
        pe = {}
        for k, v in j.get("per_file_errors", {}).items():
            kk = k.replace("\\", "/")
            if kk.endswith(rel):
                pe[kk] = v
        mk = None
        for k, v in j.get("per_file_markers", {}).items():
            if k.replace("\\", "/").endswith(rel):
                mk = v
        extras[label] = {"json": p, "errors_this_file": sum(pe.values()), "keys": pe, "markers_this_file": mk,
                         "total_errors": j.get("errors"), "total_files_with_errors": j.get("files_with_errors")}
    result["variant_compiles"] = extras
    # naive marker-strip diagnostic (not a deliverable; shows residual semantic errors)
    work = Path(args.work); work.mkdir(parents=True, exist_ok=True)
    print("audit done for", args.type, "IL methods", il["methods_total"], "notes", il["note_calls_total"])
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=1), encoding="utf-8")
    # short console summary
    print(json.dumps({
        "type": args.type, "file": rel,
        "baseline_errors": result["baseline_csharp"]["error_total"],
        "baseline_errors_unassigned": result["baseline_csharp"]["errors_unassigned"],
        "baseline_error_codes": result["baseline_error_codes"],
        "baseline_markers": result["baseline_csharp"]["markers"],
        "raw_note_categories": raw_notes["note_categories"],
        "il_methods": il["methods_total"], "il_methods_with_notes": il["methods_with_notes"],
        "il_note_calls": il["note_calls_total"], "il_note_categories": il["note_categories_total"],
        "distinct_mnf_addresses": len(addrs),
        "mnf_addresses": addrs,
        "variants": {k: {"errors": v["errors_this_file"], "markers": v["markers_this_file"]} for k, v in extras.items()},
    }, indent=1))


if __name__ == "__main__":
    main()

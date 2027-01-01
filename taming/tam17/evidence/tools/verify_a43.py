#!/usr/bin/env python3
"""Independent owner (agent-58) verification of agent-43's AR/ER IL-loss audit.

Recomputes baseline C# counts/hashes, scans owner's own ilspycmd -il dumps of
the recovered Assembly-CSharp.dll, compares method/note/verdict counts against
agent-43's JSON + CSV evidence, and checks the baseline_compile path-prefix
artifact in agent-43's harness output.
"""
import collections, csv, hashlib, io, json, os, re, sys

REPO = r"C:\dgps4-a58\repo"
EVID = os.path.join(REPO, "taming", "tam17", "evidence")
A43 = os.path.join(EVID, "blockers", "agent-43")
BASE_SRC = r"C:\taming\baseline_wave3"
IL_DIR = r"C:\dgps4-a58\work\tam17\il"
DLL = r"C:\taming\GameAssemblies\Assembly-CSharp.dll"

TARGETS = [
    ("ArinRequest", "ArinRequest.cs", ["ArinRequest.il.txt", "ArinRequest.il"]),
    ("ExpressionResolver", "Reception/Controllers/ExpressionResolver.cs",
     ["ExpressionResolver.il.txt", "ExpressionResolver.il"]),
]


def sha256_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def scan_il(path):
    raw = open(path, "rb").read()
    lines = raw.decode("utf-8", errors="replace").splitlines()
    methods = []
    cur = None
    note_calls = 0
    cats = collections.Counter()
    mnf_addrs = set()
    for i, l in enumerate(lines):
        if re.match(r"^\s*\.method\b", l):
            cur = {"methods": 0, "note_calls": 0}
            methods.append(cur)
            continue
        if re.match(r"^\s*\}\s*//\s*end of method\b", l):
            cur = None
            continue
        if "NoteDecompilerIssue" in l and "call" in l:
            note_calls += 1
            if cur is not None:
                cur["note_calls"] += 1
            s = "<none>"
            for j in range(i - 1, max(-1, i - 8), -1):
                m = re.search(r'ldstr "(.*)"', lines[j])
                if m:
                    s = m.group(1)
                    break
            if s.startswith("Unmanaged memory load"):
                cats["unmanaged_memory_load"] += 1
            elif s.startswith("Method not found @"):
                cats["method_not_found_address"] += 1
                mnf_addrs.add(s.split("@", 1)[1].split()[0])
            elif s.startswith("Not implemented instruction"):
                cats["not_implemented_instruction"] += 1
            elif s.startswith("Indirect jump"):
                cats["indirect_jump"] += 1
            elif s.startswith("Indirect call"):
                cats["indirect_call"] += 1
            elif s.lower().startswith("unknown call target"):
                cats["unknown_call_target_operand"] += 1
            elif s.startswith("Warning") and ("non empty stack" in s or "non-empty stack" in s):
                cats["warning_non_empty_stack_at_method_end"] += 1
            elif s.startswith("Warning"):
                cats["warning_other"] += 1
            else:
                cats["other:" + s[:50]] += 1
    with_notes = sum(1 for m in methods if m["note_calls"] > 0)
    return {
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "lines": len(lines),
        "methods_total": len(methods),
        "methods_with_notes": with_notes,
        "methods_without_notes": len(methods) - with_notes,
        "note_calls_total": note_calls,
        "note_categories_total": dict(cats),
        "methods_note_counts_sum": sum(m["note_calls"] for m in methods),
        "distinct_mnf_addresses": sorted(mnf_addrs),
    }


def main():
    out = {"schema": "tam17-owner-a43-verification/1", "targets": {}, "checks": {}, "notes": []}
    ok = True
    base = json.load(open(os.path.join(EVID, "baseline_compile.json"), encoding="utf-8"))
    r = base["per_file_markers"]
    out["checks"]["dll_sha256"] = sha256_file(DLL)
    out["checks"]["dll_expected"] = "7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9"
    out["checks"]["dll_hash_match"] = out["checks"]["dll_sha256"] == out["checks"]["dll_expected"]

    for name, rel, ilnames in TARGETS:
        src = os.path.join(BASE_SRC, rel.replace("/", os.sep))
        text = open(src, encoding="utf-8", errors="replace").read()
        marker_parts = {
            "il_comments": text.count("//IL_"),
            "ndi": text.count("NoteDecompilerIssue"),
            "mnf": text.count("Method not found @"),
        }
        marker_total = sum(marker_parts.values())
        a43 = json.load(open(os.path.join(A43, name + ".json"), encoding="utf-8"))
        ilpath = None
        for cand in ilnames:
            p = os.path.join(IL_DIR, cand)
            if os.path.exists(p):
                ilpath = p
                break
        il = scan_il(ilpath)
        # CSV checks
        rows = list(csv.DictReader(open(os.path.join(A43, name + ".methods.csv"), encoding="utf-8")))
        csv_note_sum = sum(int(x["note_calls"]) for x in rows)
        detail = collections.Counter(x["verdict_detail"] for x in rows)
        top_verdict = collections.Counter(x["verdict"] for x in rows)
        # JSON method checks
        jm = a43["il_methods"]
        jm_detail = collections.Counter(x.get("verdict_detail") for x in jm)
        jm_top = collections.Counter(x.get("verdict") for x in jm)
        raw388 = a43.get("raw388", {})
        wave3 = a43.get("wave3_baseline_file", {})
        a43_il = a43["il_dump"]
        base_errors = base["per_file_errors"].get(rel)
        t = {
            "rel": rel,
            "baseline_errors_owner_json": base_errors,
            "baseline_markers_owner_json": r.get(rel),
            "baseline_marker_parts_owner": marker_parts,
            "baseline_marker_total_owner": marker_total,
            "baseline_errors_a43_json": a43.get("baseline_csharp", {}).get("error_total"),
            "baseline_marker_a43_raw388_text": a43.get("raw388_csharp_marker_text"),
            "file_sha256_owner": sha256_file(src),
            "file_sha256_a43_raw388": raw388.get("sha256"),
            "file_sha256_a43_wave3": wave3.get("sha256"),
            "file_bytes_owner": os.path.getsize(src),
            "il_dump_path": ilpath,
            "il_scan_owner": il,
            "il_dump_a43": {k: a43_il.get(k) for k in (
                "sha256", "bytes", "lines", "methods_total", "methods_with_notes",
                "methods_without_notes", "note_calls_total", "note_categories_total")},
            "a43_json_methods_count": len(jm),
            "a43_json_note_calls_sum": sum(int(x.get("note_calls", 0)) for x in jm),
            "a43_json_verdict_top": dict(jm_top),
            "a43_json_verdict_detail": dict(jm_detail),
            "a43_csv_rows": len(rows),
            "a43_csv_note_calls_sum": csv_note_sum,
            "a43_csv_verdict_detail": dict(detail),
            "a43_csv_verdict_top": dict(top_verdict),
            "a43_verdict_breakdown": a43.get("il_verdict_breakdown"),
            "a43_distinct_mnf_count": len(a43.get("method_not_found_address_xref", {})),
            "owner_distinct_mnf_count": len(il["distinct_mnf_addresses"]),
        }
        # boolean checks
        checks = {
            "errors_match_a43": base_errors == t["baseline_errors_a43_json"],
            "markers_match_a43": r.get(rel) == marker_total,
            "raw388_sha_match": t["file_sha256_owner"] == raw388.get("sha256") == wave3.get("sha256"),
            "il_sha_match": il["sha256"] == a43_il.get("sha256"),
            "il_bytes_match": il["bytes"] == a43_il.get("bytes"),
            "il_lines_match": il["lines"] == a43_il.get("lines"),
            "il_methods_match": il["methods_total"] == a43_il.get("methods_total") == len(jm) == len(rows),
            "il_with_notes_match": il["methods_with_notes"] == a43_il.get("methods_with_notes"),
            "il_note_calls_match": il["note_calls_total"] == a43_il.get("note_calls_total") == sum(int(x.get("note_calls", 0)) for x in jm) == csv_note_sum,
            "il_categories_match": il["note_categories_total"] == a43_il.get("note_categories_total"),
            "verdict_detail_match": dict(jm_detail) == dict(detail) == a43.get("il_verdict_breakdown", {}).get("by_detail"),
            "mnf_distinct_match": len(il["distinct_mnf_addresses"]) == len(a43.get("method_not_found_address_xref", {})),
        }
        t["checks"] = checks
        if not all(checks.values()):
            ok = False
        out["targets"][name] = t

    # baseline_compile (a43) path-prefix quirk check
    a43b = json.load(open(os.path.join(A43, "baseline_compile.json"), encoding="utf-8"))
    marker_keys = list(a43b["per_file_markers"].keys())
    mset = set(marker_keys)
    norm = {}
    unmapped = 0
    for k, v in a43b["per_file_errors"].items():
        kk = k.replace("\\", "/")
        cands = [m for m in mset if kk == m or kk.endswith("/" + m)]
        if cands:
            m = sorted(cands, key=len)[-1]
            norm[m] = norm.get(m, 0) + v
        else:
            unmapped += 1
    strict = sum(1 for f, mv in a43b["per_file_markers"].items()
                 if mv == 0 and norm.get(f, 0) == 0)
    out["checks"]["a43_baseline_compile"] = {
        "error_keys_sample": list(a43b["per_file_errors"].keys())[:3],
        "error_keys_prefixed": all(k.startswith("baseline_src\\") for k in a43b["per_file_errors"]),
        "errors_match_owner": a43b["errors"] == base["errors"],
        "markers_match_owner": sum(a43b["per_file_markers"].values()) == sum(r.values()),
        "ar_errors_normalized": norm.get("ArinRequest.cs"),
        "er_errors_normalized": norm.get("Reception/Controllers/ExpressionResolver.cs"),
        "reported_files_zero_error_zero_markers": a43b["files_zero_error_zero_markers"],
        "normalized_files_zero_error_zero_markers": strict,
        "owner_canonical_strict": base["files_zero_error_zero_markers"],
        "quirk_note": "a43 baseline error keys carry cwd prefix 'baseline_src\\'; compile_real.py's strict count then misses per_file matches and reports 275 (count of marker-free files) instead of canonical 271. Totals (12849 / 23496 / AR 387 / ER 288) are unaffected.",
    }

    # verify no AR/ER override was shipped in our branch or a43 evidence
    shipped = []
    for root, _, files in os.walk(os.path.join(REPO, "taming", "tam17")):
        for f in files:
            if f in ("ArinRequest.cs", "ExpressionResolver.cs"):
                shipped.append(os.path.join(root, f))
    out["checks"]["ar_er_override_files_in_owner_tree"] = shipped
    out["checks"]["ar_er_no_override_shipped"] = len(shipped) == 0
    if not out["checks"]["ar_er_no_override_shipped"]:
        ok = False
    out["all_checks_pass"] = ok and out["checks"]["dll_hash_match"]

    outp = os.path.join(A43, "owner_verification.json")
    open(outp, "w", encoding="utf-8").write(json.dumps(out, indent=1))
    print("wrote", outp)
    print("all_checks_pass:", out["all_checks_pass"])
    for n, t in out["targets"].items():
        print("==", n)
        print("  baseline errors/markers:", t["baseline_errors_owner_json"], t["baseline_markers_owner_json"],
              "parts", t["baseline_marker_parts_owner"])
        print("  il:", {k: t["il_scan_owner"][k] for k in ("methods_total", "methods_with_notes", "note_calls_total")},
              "categories", t["il_scan_owner"]["note_categories_total"])
        print("  a43 verdict_detail:", t["a43_json_verdict_detail"])
        print("  checks:", t["checks"])
    print("baseline quirk:", json.dumps(out["checks"]["a43_baseline_compile"], indent=1))
    sys.exit(0 if out["all_checks_pass"] else 1)


if __name__ == "__main__":
    main()

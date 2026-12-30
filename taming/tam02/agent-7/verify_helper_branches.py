#!/usr/bin/env python3
"""Independent verification of all pushed agent-*/help-tam02 override branches.

Builds a combined tree = newpass7 baseline + every override under
taming/overrides/Assets/Scripts/Assembly-CSharp/ from each origin/agent-N/help-tam02
branch, runs the real Roslyn/Unity-6000.0.85f1 compile harness twice (determinism),
audits recovery markers (strict), detects cross-branch conflicts, regressions and
per-override residual errors, and emits JSON evidence + Markdown summary.
"""
from __future__ import annotations
import argparse, hashlib, json, re, shutil, subprocess, sys, time
from pathlib import Path

REPO = Path(r"C:\dgps4-a7\repo")
BASE = Path(r"C:\taming\newpass7")
WORK = Path(r"C:\taming\verify_agent7")
COMBINED = WORK / "combined"
OVR_PREFIX = "taming/overrides/Assets/Scripts/Assembly-CSharp/"
COMPILE = Path(r"C:\taming\tools\compile_acs.py")
BASELINE_JSON = Path(r"C:\taming\baseline_repro.json")

RX_ILC = re.compile(r"//\s*IL_")
RX_ND = re.compile(r"NoteDecompilerIssue")
RX_NOTFOUND = re.compile(r"Method not found @")
RX_ILSPY = re.compile(r"ILSpy")
RX_OTHER = [re.compile(r"\bDummy\b\s*class", re.I), re.compile(r"NotImplementedException"), re.compile(r"\bTODO\b")]


def git(*args: str):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True,
                          encoding="utf-8", errors="replace").stdout


def branches() -> list[tuple[str, str, str]]:
    out = git("for-each-ref", "--format=%(refname:short)\t%(objectname)\t%(committerdate:iso8601)",
              "refs/remotes/origin")
    rows = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[0].startswith("origin/agent-") and parts[0].endswith("/help-tam02"):
            rows.append((parts[0], parts[1], parts[2]))
    rows.sort(key=lambda r: r[2])
    return rows


def marker_stats(text: str) -> dict:
    return {
        "il_comment_lines": len(RX_ILC.findall(text)),
        "note_decompiler_issue_calls": len(RX_ND.findall(text)),
        "method_not_found": len(RX_NOTFOUND.findall(text)),
        "ilspy_mentions": len(RX_ILSPY.findall(text)),
        "other_stub_markers": sum(len(rx.findall(text)) for rx in RX_OTHER),
    }


def strict_markers(s: dict) -> int:
    return s["il_comment_lines"] + s["note_decompiler_issue_calls"] + s["method_not_found"] + s["other_stub_markers"]


def compile_tree(src: Path, out_json: Path, log: Path) -> dict:
    proc = subprocess.run([sys.executable, str(COMPILE), "--src", str(src), "--out", str(out_json),
                           "--log", str(log)], capture_output=True, text=True, timeout=600)
    if proc.returncode != 0:
        raise RuntimeError(proc.stdout + proc.stderr)
    return json.loads(out_json.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(WORK))
    ap.add_argument("--skip-compile", action="store_true")
    ap.add_argument("--exclude-rel", action="append", default=[],
                    help="override relative path(s) to exclude from the combined tree")
    ap.add_argument("--exclude-branch-rel", action="append", default=[],
                    help="BRANCH_SUBSTR:relative/path entries to exclude from one branch only")
    args = ap.parse_args()
    excluded_rels = set(args.exclude_rel)
    excluded_branch_rels = []
    for spec in args.exclude_branch_rel:
        bsub, _, rrel = spec.partition(":")
        excluded_branch_rels.append((bsub, rrel))
    work = Path(args.out_dir)
    combined = work / "combined"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    shutil.copytree(BASE, combined)

    if not BASELINE_JSON.exists():
        work.mkdir(parents=True, exist_ok=True)
        compile_tree(BASE, BASELINE_JSON, BASELINE_JSON.parent / "baseline_repro.log")
    base = json.loads(BASELINE_JSON.read_text(encoding="utf-8"))
    base_pf = {k.replace("\\", "/"): v["total"] for k, v in base["per_file"].items()}

    applied: dict[str, dict] = {}
    conflicts = []
    identical_dupes = []
    branch_info = []
    for ref, sha, date in branches():
        files = [f for f in git("ls-tree", "-r", "--name-only", ref, "--", OVR_PREFIX.rstrip("/")).splitlines()
                 if f.endswith(".cs")]
        entries = []
        for path in files:
            rel = path[len(OVR_PREFIX):]
            raw = git("show", f"{sha}:{path}")
            blob = raw.encode("utf-8")
            text = raw
            target = combined / rel
            base_path = BASE / rel
            base_text = base_path.read_text(encoding="utf-8", errors="replace") if base_path.exists() else ""
            ms_new = marker_stats(text)
            ms_base = marker_stats(base_text)
            sha256 = hashlib.sha256(blob).hexdigest()
            entry = {"rel": rel, "sha256": sha256, "bytes": len(blob),
                     "lines": text.count("\n") + (1 if text and not text.endswith("\n") else 0),
                     "in_base": base_path.exists(), "applied": True,
                     "strict_markers": strict_markers(ms_new), "markers": ms_new,
                     "baseline_markers": ms_base,
                     "baseline_strict_markers": strict_markers(ms_base)}
            same_as_baseline = base_path.exists() and hashlib.sha256(base_text.encode("utf-8")).hexdigest() == sha256
            entry["identical_to_baseline"] = same_as_baseline
            if same_as_baseline:
                # Pure copy of the baseline file: not a repair. Skip it so stale copies
                # can neither shadow another helper's fix nor revert owner fixes.
                entry["applied"] = False
                entry["skip_reason"] = "identical_to_baseline"
                entries.append(entry)
                continue
            if rel in excluded_rels or any(bsub in ref and rrel == rel for bsub, rrel in excluded_branch_rels):
                entry["applied"] = False
                entry["skip_reason"] = "excluded_by_recommended_list"
                entries.append(entry)
                continue
            prev = applied.get(rel)
            if prev:
                if prev["sha256"] == sha256:
                    entry["identical_to"] = prev["ref"]
                    identical_dupes.append({"rel": rel, "first": prev["ref"], "also": ref,
                                            "sha256": sha256})
                else:
                    conflicts.append({"rel": rel, "kept": prev["ref"], "dropped": ref,
                                      "kept_sha": prev["sha"], "dropped_sha": sha256})
                    entry["applied"] = False
                    entry["conflict_with"] = prev["ref"]
            if entry["applied"]:
                if not prev or prev["sha256"] != sha256:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(blob)
                applied[rel] = {"ref": ref, "sha": sha, "sha256": sha256,
                                "strict_markers": strict_markers(ms_new)}
            entries.append(entry)
        branch_info.append({"ref": ref, "sha": sha, "date": date, "overrides": len(entries),
                            "applied": sum(1 for e in entries if e["applied"]),
                            "baseline_copies_skipped": sum(1 for e in entries if e.get("skip_reason") == "identical_to_baseline"),
                            "conflicts_dropped": sum(1 for e in entries if e.get("conflict_with")),
                            "files": entries})

    tree_files = sorted(p for p in combined.rglob("*.cs"))
    tree_digest = hashlib.sha256()
    for p in tree_files:
        tree_digest.update(str(p.relative_to(combined)).replace("\\", "/").encode())
        tree_digest.update(hashlib.sha256(p.read_bytes()).hexdigest().encode())

    if args.skip_compile:
        combined_rep = json.loads((work / "combined_report.json").read_text(encoding="utf-8"))
        det = None
    else:
        combined_rep = compile_tree(combined, work / "combined_report.json", work / "combined.csc.log")
        combined2 = compile_tree(combined, work / "combined_report_run2.json", work / "combined.csc.run2.log")
        det = (combined_rep["errors"] == combined2["errors"] and
               combined_rep["files_with_errors"] == combined2["files_with_errors"] and
               combined_rep["per_file"] == combined2["per_file"])
    combined = combined_rep
    comb_pf = {k.replace("\\", "/"): v["total"] for k, v in combined["per_file"].items()}
    comb_codes = {k.replace("\\", "/"): v.get("codes", {}) for k, v in combined["per_file"].items()}

    per_file_results = []
    for rel, meta in sorted(applied.items()):
        b = base_pf.get(rel, 0)
        c = comb_pf.get(rel, 0)
        entry = next(e for bi in branch_info if bi["ref"] == meta["ref"] for e in bi["files"] if e["rel"] == rel)
        per_file_results.append({
            "rel": rel, "branch": meta["ref"], "sha256": meta["sha256"],
            "baseline_errors": b, "combined_errors": c, "errors_fixed": b - c,
            "strict_markers": entry["strict_markers"], "markers": entry["markers"],
            "baseline_strict_markers": entry["baseline_strict_markers"],
            "markers_reduced": entry["strict_markers"] < entry["baseline_strict_markers"],
            "clean": entry["strict_markers"] == 0 and c == 0,
        })

    regressions = []
    for rel in sorted(set(base_pf) | set(comb_pf)):
        b, c = base_pf.get(rel, 0), comb_pf.get(rel, 0)
        if c > b:
            regressions.append({"rel": rel, "baseline": b, "combined": c,
                                "codes": comb_codes.get(rel, {})})

    zero_error_files_combined = len(tree_files) - combined["files_with_errors"]
    base_zero_error = base["file_count"] - base["files_with_errors"]
    remaining = sorted(((v["total"], k.replace("\\", "/"), v["codes"]) for k, v in combined["per_file"].items()), reverse=True)

    evidence = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tool_versions": {
            "compile_harness": "taming/tools/compile_acs.py (dotnet 10.0.405 Roslyn csc, -langversion:9.0, real Unity 6000.0.85f1 Managed refs + real System.Runtime.CompilerServices.Unsafe)",
        },
        "baseline": {"src": str(BASE), "errors": base["errors"], "files_with_errors": base["files_with_errors"],
                     "file_count": base["file_count"], "zero_error_files": base_zero_error},
        "combined": {"errors": combined["errors"], "files_with_errors": combined["files_with_errors"],
                     "file_count": combined["file_count"], "zero_error_files": zero_error_files_combined,
                     "ref_count": combined["ref_count"], "top_codes": combined["error_codes"],
                     "source_tree_sha256": tree_digest.hexdigest()},
        "delta_errors": combined["errors"] - base["errors"],
        "delta_error_files": combined["files_with_errors"] - base["files_with_errors"],
        "determinism_two_runs_identical": det,
        "branches": branch_info,
        "applied_overrides": len(applied),
        "conflicts": conflicts,
        "identical_duplicates": identical_dupes,
        "per_file_results": per_file_results,
        "regressions": regressions,
        "overrides_with_residual_errors": [r for r in per_file_results if r["combined_errors"] > 0],
        "overrides_with_strict_markers": [r for r in per_file_results if r["strict_markers"] > 0],
        "overrides_markers_not_reduced": [r for r in per_file_results if not r["markers_reduced"]],
        "overrides_without_effect": [r for r in per_file_results if r["errors_fixed"] == 0 and r["baseline_strict_markers"] == 0],
        "remaining_top_files": [{"rel": k, "errors": n, "codes": c} for n, k, c in remaining[:50]],
    }
    (work / "evidence.json").write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")

    # Markdown summary
    md = []
    md.append("# Independent verification of pushed agent-*/help-tam02 override branches\n")
    md.append(f"Generated: {evidence['generated_at']}  ")
    md.append(f"Baseline: `newpass7` = {base['errors']} errors / {base['files_with_errors']} files / {base_zero_error} zero-error of {base['file_count']}  ")
    md.append(f"Combined: {len(branch_info)} branches, {len(applied)} overrides -> {combined['errors']} errors / "
              f"{combined['files_with_errors']} files / {zero_error_files_combined} zero-error  ")
    md.append(f"Delta: {evidence['delta_errors']:+d} errors, {evidence['delta_error_files']:+d} error files; "
              f"regressions: {len(regressions)}; cross-branch conflicts: {len(conflicts)}; "
              f"deterministic: {evidence['determinism_two_runs_identical']}\n")
    md.append("## Branches\n")
    md.append("| branch | sha | overrides |")
    md.append("|---|---|---|")
    for b in branch_info:
        md.append(f"| {b['ref']} | `{b['sha'][:12]}` | {b['overrides']} |")
    md.append("\n## Overrides needing attention\n")
    md.append("| file | branch | errors base->merged | strict markers base->merged | note |")
    md.append("|---|---|---|---|---|")
    seen = set()
    for r in evidence["overrides_with_strict_markers"] + evidence["overrides_with_residual_errors"] + evidence["regressions"]:
        rel = r.get("rel", r.get("rel"))
        if rel in seen:
            continue
        seen.add(rel)
        pr = next((x for x in per_file_results if x["rel"] == rel), None)
        if pr:
            note = []
            if pr["strict_markers"] > 0:
                note.append("markers remain" if pr["markers_reduced"] else "markers unchanged")
            if pr["combined_errors"] > 0:
                note.append("compile errors remain")
            md.append(f"| {rel} | {pr['branch']} | {pr['baseline_errors']} -> {pr['combined_errors']} | "
                      f"{pr['baseline_strict_markers']} -> {pr['strict_markers']} | {'; '.join(note)} |")
        else:
            md.append(f"| {rel} | (regression) | {r['baseline']} -> {r['combined']} | - | other file regressed |")
    md.append("\nAll other overrides compiled to 0 errors in the combined tree and have 0 strict recovery markers.\n")
    (work / "SUMMARY.md").write_text("\n".join(md), encoding="utf-8")

    print(f"branches={len(branch_info)} overrides={len(applied)} conflicts={len(conflicts)} dupes={len(identical_dupes)}")
    print(f"{base['errors']} err/{base['files_with_errors']} files -> {combined['errors']} err/{combined['files_with_errors']} files "
          f"(delta {evidence['delta_errors']:+d}/{evidence['delta_error_files']:+d}); deterministic={evidence['determinism_two_runs_identical']}")
    for r in evidence["overrides_with_strict_markers"]:
        print(f"  MARKERS {r['rel']} [{r['branch']}] {r['baseline_strict_markers']}->{r['strict_markers']} "
              f"err {r['baseline_errors']}->{r['combined_errors']}")
    for r in evidence["overrides_with_residual_errors"]:
        print(f"  ERRORS {r['rel']} [{r['branch']}] {r['combined_errors']}")
    for r in regressions[:10]:
        print(f"  REGRESSION {r['rel']} {r['baseline']}->{r['combined']} {r['codes']}")
    for c in conflicts:
        print(f"  CONFLICT {c}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

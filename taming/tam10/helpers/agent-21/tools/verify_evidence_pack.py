#!/usr/bin/env python3
"""Independent integrity check of the tam10 owner evidence pack.

Reads the tam10 evidence pack either from a git ref (pre-merge) or from a
checked-out tree (post-merge) and verifies it against itself and against the
owner's claimed totals. This is the durable, rerunnable checker delivered by
helper agent-21; the independent cold compile it backs is recorded in
../evidence/audit.json and ../NOTES.md.

Checks:
  1. MANIFEST.json override entries (12): sha256 / bytes / lines match the
     committed override blobs and evidence/verify.json.
  2. MANIFEST.json evidence_files (28) and supporting_docs (4): sha256 / bytes
     match committed blobs (MANIFEST.json itself is excluded, as documented).
  3. evidence/compile_before.json and compile_after.json: summary totals equal
     verify.json baseline/after, target before/after rows equal per-file maps,
     marker maps sum to the claimed totals.
  4. verify.json: 12/12 targets at 0 errors / 0 markers, before totals
     841 errors / 1418 markers, exact conservation, 376 other files compared
     with 0 diffs; recomputed from the raw maps (not just trusted).
  5. evidence/per_file_logs/*.before.txt: ": error " line count equals the
     per-file before count; *.after.txt contains zero error lines.
  6. Re-scan every override for active decompiler markers (//IL_,
     NoteDecompilerIssue, "Method not found @", _size) and placeholder tokens
     (TODO, FIXME, NotImplemented, placeholder); NotSupported is reported
     separately because it is standard C# iterator Reset() boilerplate.

Usage:
  python verify_evidence_pack.py --ref origin/agent-9/tam10
  python verify_evidence_pack.py --tree <repo-root-with-taming-tam10-and-overrides>
  python verify_evidence_pack.py --ref origin/agent-9/tam10 --json-out report.json

Exit code 0 = all checks passed, 1 = at least one check failed.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys

TAM = "taming/tam10"
MARKERS = ["//IL_", "NoteDecompilerIssue", "Method not found @", "_size"]
PLACEHOLDERS = ["TODO", "FIXME", "NotImplemented", "placeholder"]


def count_lines(text):
    if text.endswith("\n"):
        return text.count("\n")
    return text.count("\n") + 1


class Source:
    def __init__(self, repo, ref, tree):
        self.repo = repo
        self.ref = ref
        self.tree = tree

    def read(self, path):
        path = path.replace("\\", "/")
        if self.tree:
            with open(os.path.join(self.tree, path.replace("/", os.sep)), "rb") as fh:
                return fh.read()
        out = subprocess.check_output(
            ["git", "-C", self.repo, "show", "%s:%s" % (self.ref, path)]
        )
        return out

    def json(self, path):
        return json.loads(self.read(path).decode("utf-8-sig"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=r"C:\dgps4-a21\repo")
    ap.add_argument("--ref", default="origin/agent-9/tam10")
    ap.add_argument("--tree", default="")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    src = Source(args.repo, args.ref, args.tree)
    failures = []

    def check(cond, msg):
        if not cond:
            failures.append(msg)

    manifest = src.json(TAM + "/MANIFEST.json")
    verify = src.json(TAM + "/evidence/verify.json")
    before = src.json(TAM + "/evidence/compile_before.json")
    after = src.json(TAM + "/evidence/compile_after.json")

    # 1. Overrides vs manifest + verify rows + git blobs
    check(manifest.get("task") == "tam10", "manifest task != tam10")
    check(len(manifest.get("overrides", [])) == 12, "manifest override count != 12")
    check(len(verify.get("targets", [])) == 12, "verify target count != 12")
    vtargets = {t["file"]: t for t in verify["targets"]}
    override_scan = {}
    for e in manifest["overrides"]:
        data = src.read(e["path"])
        h = hashlib.sha256(data).hexdigest()
        text = data.decode("utf-8-sig")
        check(h == e["sha256"], "override sha256 mismatch: %s" % e["source_path"])
        check(len(data) == e["bytes"], "override bytes mismatch: %s" % e["source_path"])
        check(count_lines(text) == e["lines"], "override lines mismatch: %s" % e["source_path"])
        t = vtargets.get(e["source_path"])
        check(t is not None, "target missing in verify.json: %s" % e["source_path"])
        if t:
            check(t["override"]["sha256"] == h, "verify sha mismatch: %s" % e["source_path"])
            check(t["override"]["bytes"] == len(data), "verify bytes mismatch: %s" % e["source_path"])
            check(t["override"]["lines"] == count_lines(text), "verify lines mismatch: %s" % e["source_path"])
            check(t["before"] == e["before"], "before row mismatch: %s" % e["source_path"])
            check(t["after"] == e["after"], "after row mismatch: %s" % e["source_path"])
        scan = {
            "markers": {k: text.count(k) for k in MARKERS},
            "placeholders": {k: text.count(k) for k in PLACEHOLDERS},
            "not_supported_exception": text.count("NotSupported"),
            "hypothesis_comments": text.count("HYPOTHESIS"),
        }
        scan["markers_total"] = sum(scan["markers"].values())
        scan["placeholders_total"] = sum(scan["placeholders"].values())
        override_scan[e["source_path"]] = scan
        check(scan["markers_total"] == 0, "active marker residue: %s" % e["source_path"])
        check(scan["placeholders_total"] == 0, "placeholder token: %s" % e["source_path"])
        if t:
            check(t["source_marker_scan"]["markers_total"] == scan["markers_total"],
                  "marker scan mismatch: %s" % e["source_path"])
            check(t["source_marker_scan"]["hypothesis_comments"] == scan["hypothesis_comments"],
                  "hypothesis scan mismatch: %s" % e["source_path"])

    # 2. Evidence + supporting docs hashes
    ev_checked = 0
    for e in manifest.get("evidence_files", []):
        data = src.read(TAM + "/" + e["path"])
        check(hashlib.sha256(data).hexdigest() == e["sha256"], "evidence hash mismatch: %s" % e["path"])
        check(len(data) == e["bytes"], "evidence bytes mismatch: %s" % e["path"])
        ev_checked += 1
    docs_checked = 0
    for e in manifest.get("supporting_docs", []):
        data = src.read(e["path"])
        check(hashlib.sha256(data).hexdigest() == e["sha256"], "doc hash mismatch: %s" % e["path"])
        check(len(data) == e["bytes"], "doc bytes mismatch: %s" % e["path"])
        docs_checked += 1
    check(ev_checked == 28, "evidence_files count != 28 (got %d)" % ev_checked)
    check(docs_checked == 4, "supporting_docs count != 4 (got %d)" % docs_checked)

    # 3. Compile JSONs vs verify.json
    def summary_of(js):
        return {
            "errors": js["errors"],
            "files_with_errors": js["files_with_errors"],
            "files_zero_error": js["files_zero_error"],
            "files_zero_error_zero_markers": js["files_zero_error_zero_markers"],
            "markers_total": sum(js["per_file_markers"].values()),
        }

    for label, js, vrow in (("before", before, verify["baseline"]), ("after", after, verify["after"])):
        got = summary_of(js)
        for k, v in got.items():
            check(vrow.get(k) == v, "%s %s: verify.json %r != compile json %r" % (label, k, vrow.get(k), v))
    check(manifest["summary"]["before"] == verify["baseline"], "manifest before summary mismatch")
    check(manifest["summary"]["after"] == verify["after"], "manifest after summary mismatch")

    # target rows vs compile json maps
    target_files = sorted(vtargets)
    for rel in target_files:
        t = vtargets[rel]
        check(before["per_file_errors"].get(rel, 0) == t["before"]["errors"], "before errors map: %s" % rel)
        check(before["per_file_markers"].get(rel, 0) == t["before"]["markers"], "before markers map: %s" % rel)
        check(after["per_file_errors"].get(rel, 0) == t["after"]["errors"], "after errors map: %s" % rel)
        check(after["per_file_markers"].get(rel, 0) == t["after"]["markers"], "after markers map: %s" % rel)

    # 4. Recompute deltas / conservation / regressions from raw maps
    all_files = (set(before["per_file_errors"]) | set(after["per_file_errors"])
                 | set(before["per_file_markers"]) | set(after["per_file_markers"]))
    changed = []
    regressions = []
    for rel in sorted(all_files):
        b = (before["per_file_errors"].get(rel, 0), before["per_file_markers"].get(rel, 0))
        a = (after["per_file_errors"].get(rel, 0), after["per_file_markers"].get(rel, 0))
        if b != a:
            changed.append(rel)
        if a[0] > b[0] or a[1] > b[1]:
            regressions.append(rel)
    check(changed == target_files, "changed files != 12 targets: %r" % (changed,))
    check(not regressions, "regressions detected: %r" % (regressions,))
    tb_e = sum(vtargets[r]["before"]["errors"] for r in target_files)
    ta_e = sum(vtargets[r]["after"]["errors"] for r in target_files)
    tb_m = sum(vtargets[r]["before"]["markers"] for r in target_files)
    ta_m = sum(vtargets[r]["after"]["markers"] for r in target_files)
    check(tb_e == 841 and tb_m == 1418, "target before totals != 841/1418 (got %d/%d)" % (tb_e, tb_m))
    check(ta_e == 0 and ta_m == 0, "target after totals != 0/0 (got %d/%d)" % (ta_e, ta_m))
    delta_e = verify["baseline"]["errors"] - verify["after"]["errors"]
    delta_m = verify["baseline"]["markers_total"] - verify["after"]["markers_total"]
    check(delta_e == 841, "error delta != 841 (got %d)" % delta_e)
    check(delta_m == 1418, "marker delta != 1418 (got %d)" % delta_m)
    check(delta_e == tb_e - ta_e, "error conservation failed")
    check(delta_m == tb_m - ta_m, "marker conservation failed")
    check(all(vtargets[r]["after"] == {"errors": 0, "markers": 0} for r in target_files),
          "not all targets are 0/0")
    check(verify["totals"]["error_conservation_ok"] is True, "verify error_conservation_ok not true")
    check(verify["totals"]["marker_conservation_ok"] is True, "verify marker_conservation_ok not true")
    check(verify["regression_check"]["other_files_compared"] == 376,
          "other_files_compared != 376")
    check(verify["regression_check"]["other_file_error_or_marker_diffs"] == [],
          "verify regression diff list not empty")
    check(verify["regression_check"]["passed"] is True, "verify regression passed not true")

    # 5. per-file logs
    log_summary = {}
    for rel in target_files:
        safe = rel.replace("/", "__")
        t = vtargets[rel]
        bl = src.read(TAM + "/" + t["per_file_logs"]["before"]).decode("utf-8").splitlines()
        al = src.read(TAM + "/" + t["per_file_logs"]["after"]).decode("utf-8").splitlines()
        b_err = sum(1 for l in bl if ": error " in l)
        a_err = sum(1 for l in al if ": error " in l)
        check(b_err == t["before"]["errors"],
              "before log error lines %d != %d for %s" % (b_err, t["before"]["errors"], rel))
        check(a_err == t["after"]["errors"] and a_err == 0,
              "after log error lines %d != 0 for %s" % (a_err, rel))
        log_summary[rel] = {"before_error_lines": b_err, "after_error_lines": a_err}

    # 6. Toolchain / method facts recorded in the pack
    facts = {
        "manifest_toolchain": manifest.get("toolchain"),
        "compile_sources": before.get("sources"),
        "compile_refs": before.get("refs"),
        "before_summary": verify["baseline"],
        "after_summary": verify["after"],
        "target_before_totals": {"errors": tb_e, "markers": tb_m},
        "target_after_totals": {"errors": ta_e, "markers": ta_m},
        "deltas": {"errors": delta_e, "markers": delta_m},
        "changed_files": changed,
        "regressions": regressions,
        "evidence_files_checked": ev_checked,
        "supporting_docs_checked": docs_checked,
        "override_count": len(manifest["overrides"]),
        "override_scan": override_scan,
        "per_file_logs": log_summary,
    }
    result = {"checks_failed": len(failures), "failures": failures, "result": facts,
              "pass": len(failures) == 0}
    text = json.dumps(result, indent=2)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text + "\n")
    print(json.dumps({
        "pass": len(failures) == 0,
        "checks_failed": len(failures),
        "overrides": len(manifest["overrides"]),
        "evidence_files": ev_checked,
        "supporting_docs": docs_checked,
        "changed_files": len(changed),
        "target_before": [tb_e, tb_m],
        "target_after": [ta_e, ta_m],
        "deltas": [delta_e, delta_m],
        "not_supported_exception_total": sum(v["not_supported_exception"] for v in override_scan.values()),
        "hypothesis_comments_total": sum(v["hypothesis_comments"] for v in override_scan.values()),
    }, indent=1))
    if failures:
        for f in failures:
            print("FAIL:", f, file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

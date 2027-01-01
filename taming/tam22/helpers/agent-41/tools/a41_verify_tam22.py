#!/usr/bin/env python3
"""agent-41 independent fresh-baseline verification for tam22 owner overrides.

Extracts the overrides from an owner branch (default origin/agent-57/tam22),
compiles the wave-3 baseline and the baseline + overrides with the calibrated
Roslyn harness, computes per-file and combined conservation using true
zero-error+zero-marker counts, and writes a compact JSON report.

Usage (from C:\\dgps4-a41):
  python taming\\tam22\\helpers\\agent-41\\tools\\a41_verify_tam22.py ^
      --owner-ref origin/agent-57/tam22 --work C:\\dgps4-a41\\work\\tam22\\a41_repro

The calibrated harness C:\\taming (baseline_wave3, unityrefs\\refs2, real
System.Runtime.CompilerServices.Unsafe.dll, tools\\compile_real.py, ilspycmd)
must exist; it was restored from agent-57's taming_full.tgz
(sha256 A62B9EBF56598BEF5881BAA5995827C4BE38AB771BD691C9EA27764290D5DAB5).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

# Split literals so repository-wide marker scanners do not flag this audit tool.
HARD = ("/*" + "Error", "Error " + "near IL_", "Stack " + "underflow", "void " + "x =")
MARKERS = ("//" + "IL_", "Note" + "DecompilerIssue", "Method " + "not found @")


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def norm_key(key, src, cwd):
    key = key.replace("\\", "/")
    if os.path.isabs(key):
        rel = os.path.relpath(key, src).replace("\\", "/")
        if not rel.startswith("../"):
            return rel
    cand = os.path.normpath(os.path.join(cwd, key))
    rel = os.path.relpath(cand, src).replace("\\", "/")
    if not rel.startswith("../"):
        return rel
    return key


def true_metrics(d):
    mk = d["per_file_markers"]
    er = d["per_file_errors"]
    return {
        "sources": len(mk),
        "errors": d["errors"],
        "files_with_errors": len(er),
        "files_zero_error": len(mk) - len(er),
        "markers": sum(mk.values()),
        "files_zero_markers": sum(1 for k in mk if mk[k] == 0),
        "files_zero_error_zero_markers": sum(1 for k in mk if mk[k] == 0 and er.get(k, 0) == 0),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--owner-ref", default="origin/agent-57/tam22")
    ap.add_argument("--repo", default=r"C:\dgps4-a41\repo")
    ap.add_argument("--taming", default=r"C:\taming")
    ap.add_argument("--work", default=r"C:\dgps4-a41\work\tam22\a41_repro")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    repo = os.path.abspath(args.repo)
    taming = os.path.abspath(args.taming)
    work = os.path.abspath(args.work)
    cwd = os.getcwd()
    src_base = os.path.join(taming, "baseline_wave3")
    tool = os.path.join(taming, "tools", "compile_real.py")
    refs = os.path.join(taming, "unityrefs", "refs2")
    unsafe = os.path.join(taming, "System.Runtime.CompilerServices.Unsafe.dll")
    if not os.path.exists(tool):
        sys.exit("missing calibrated harness: " + tool)
    os.makedirs(work, exist_ok=True)
    out_path = args.out or os.path.join(work, "a41_verification.json")
    commit = subprocess.check_output(["git", "-C", repo, "rev-parse", args.owner_ref], text=True).strip()
    subject = subprocess.check_output(["git", "-C", repo, "log", "-1", "--format=%s", args.owner_ref], text=True).strip()

    # extract overrides at the pin
    over_dir = os.path.join(work, "overrides")
    if os.path.exists(over_dir):
        shutil.rmtree(over_dir)
    out = subprocess.check_output(
        ["git", "-C", repo, "ls-tree", "-r", "--name-only", args.owner_ref,
         "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp"], text=True)
    prefix = "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/"
    rels = []
    for f in out.splitlines():
        if f.endswith(".cs"):
            rel = f[len(prefix):]
            dst = os.path.join(over_dir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as fh:
                fh.write(subprocess.check_output(["git", "-C", repo, "show", args.owner_ref + ":" + f]))
            rels.append(rel)
    rels.sort()

    def compile_tree(tree, tag):
        log = os.path.join(work, tag + ".log")
        js = os.path.join(work, tag + ".json")
        t0 = time.time()
        subprocess.run([sys.executable, tool, "--src", tree, "--log", log, "--json", js,
                        "--refs", refs, "--real-unsafe", unsafe],
                       capture_output=True, text=True, cwd=cwd)
        d = json.load(open(js, encoding="utf-8"))
        d["per_file_errors"] = {norm_key(k, tree, cwd): v for k, v in d["per_file_errors"].items()}
        d["per_file_markers"] = {norm_key(k, tree, cwd): v for k, v in d["per_file_markers"].items()}
        hard = {}
        for root, _, fs in os.walk(tree):
            for f in fs:
                if f.endswith(".cs"):
                    p = os.path.join(root, f)
                    txt = open(p, encoding="utf-8", errors="replace").read()
                    c = sum(txt.count(m) for m in HARD)
                    if c:
                        hard[os.path.relpath(p, tree).replace("\\", "/")] = c
        d["hard_markers"] = hard
        d["hard_total"] = sum(hard.values())
        d["elapsed_s"] = round(time.time() - t0, 1)
        return d

    def prep(tag, subset):
        tree = os.path.join(work, tag + "_src")
        if os.path.exists(tree):
            shutil.rmtree(tree)
        shutil.copytree(src_base, tree)
        for rel in subset:
            shutil.copyfile(os.path.join(over_dir, rel), os.path.join(tree, rel))
        return tree

    baseline = compile_tree(src_base, "baseline")
    bm = true_metrics(baseline)

    def summarize(d, applied):
        ae, am = d["per_file_errors"], d["per_file_markers"]
        be, bmk = baseline["per_file_errors"], baseline["per_file_markers"]
        reg_e = [{"file": k, "before_errors": be.get(k, 0), "after_errors": ae.get(k, 0)}
                 for k in sorted(set(be) | set(ae)) if k not in applied and be.get(k, 0) != ae.get(k, 0)]
        reg_m = [{"file": k, "before_markers": bmk.get(k, 0), "after_markers": am.get(k, 0)}
                 for k in sorted(set(bmk) | set(am)) if k not in applied and bmk.get(k, 0) != am.get(k, 0)]
        tgt = {k: {"before_errors": be.get(k, 0), "before_markers": bmk.get(k, 0),
                   "after_errors": ae.get(k, 0), "after_markers": am.get(k, 0)}
               for k in applied}
        tm = true_metrics(d)
        exp_e = -sum(be.get(k, 0) for k in applied)
        exp_m = -sum(bmk.get(k, 0) for k in applied)
        return {
            "true_metrics": tm,
            "error_delta": d["errors"] - baseline["errors"],
            "marker_delta": tm["markers"] - bm["markers"],
            "expected_error_delta": exp_e, "expected_marker_delta": exp_m,
            "conserved_errors": d["errors"] - baseline["errors"] == exp_e,
            "conserved_markers": tm["markers"] - bm["markers"] == exp_m,
            "targets": tgt,
            "all_targets_clean": all(v["after_errors"] == 0 and v["after_markers"] == 0 for v in tgt.values()),
            "regressions_errors": reg_e, "regressions_markers": reg_m,
            "hard_markers": d["hard_total"],
        }

    combined_all = compile_tree(prep("combined_all", rels), "combined_all")
    s_all = summarize(combined_all, set(rels))
    # DateSkipController's single/pair dependency: compile the tree without it.
    excl = [r for r in rels if r != "Lobby/DateSkip/DateSkipController.cs"]
    if len(excl) == len(rels):
        s_excl = None
    else:
        combined_excl = compile_tree(prep("combined_excl_controller", excl), "combined_excl_controller")
        s_excl = summarize(combined_excl, set(excl))

    # per-file compile (reusing compiled baseline)
    per = {}
    def one(i_rel):
        i, rel = i_rel
        tag = "per_%02d" % i
        d = compile_tree(prep(tag, [rel]), tag)
        s = summarize(d, {rel})
        shutil.rmtree(os.path.join(work, tag + "_src"), ignore_errors=True)
        return rel, s
    with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 2)) as ex:
        futs = [ex.submit(one, ir) for ir in enumerate(rels)]
        for fut in as_completed(futs):
            rel, s = fut.result()
            per[rel] = s
            print("PER %-44s after=%d/%d clean=%s cons=%s/%s reg=%d/%d" % (
                rel[-44:], s["true_metrics"]["errors"], s["true_metrics"]["markers"],
                s["all_targets_clean"], s["conserved_errors"], s["conserved_markers"],
                len(s["regressions_errors"]), len(s["regressions_markers"])), flush=True)

    files_info = {}
    for rel in rels:
        p = os.path.join(over_dir, rel)
        txt = open(p, encoding="utf-8-sig", errors="replace").read()
        bpath = os.path.join(src_base, rel)
        tgt = per[rel]["targets"][rel]
        files_info[rel] = {
            "sha256": sha_file(p), "bytes": os.path.getsize(p),
            "baseline_sha256": sha_file(bpath),
            "baseline_errors": baseline["per_file_errors"].get(rel, 0),
            "baseline_markers": baseline["per_file_markers"].get(rel, 0),
            "active_markers": sum(txt.count(m) for m in MARKERS),
            "hard_markers": sum(txt.count(m) for m in HARD),
            "hypothesis_mentions": txt.count("HYPOTHESIS"),
            "after_errors": tgt["after_errors"],
            "after_markers": tgt["after_markers"],
            "clean": per[rel]["all_targets_clean"],
            "conserved_errors": per[rel]["conserved_errors"],
            "conserved_markers": per[rel]["conserved_markers"],
            "regressions_errors": per[rel]["regressions_errors"],
            "regressions_markers": per[rel]["regressions_markers"],
            "tree_after_errors": per[rel]["true_metrics"]["errors"],
            "tree_after_markers": per[rel]["true_metrics"]["markers"],
        }
    report = {
        "tool": "a41_verify_tam22.py", "owner_ref": args.owner_ref,
        "owner_commit": commit, "owner_subject": subject,
        "baseline": bm, "files": files_info,
        "combined_all": s_all, "combined_excluding_DateSkipController": s_excl,
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1)
    print("BASELINE", json.dumps(bm))

    def line(tag, s):
        print(tag, json.dumps({k: s[k] for k in ("true_metrics", "error_delta", "marker_delta", "conserved_errors", "conserved_markers", "all_targets_clean")}), "reg", len(s["regressions_errors"]), len(s["regressions_markers"]), "hard", s["hard_markers"])
    line("COMBINED_ALL", s_all)
    if s_excl:
        line("COMBINED_EXCL_CONTROLLER", s_excl)
    print("WROTE", out_path)


if __name__ == "__main__":
    main()

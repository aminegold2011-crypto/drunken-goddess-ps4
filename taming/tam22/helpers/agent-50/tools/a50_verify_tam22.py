#!/usr/bin/env python3
"""agent-50 independent fresh-baseline verification of tam22 owner overrides.

Extracts overrides from an owner git ref (binary-safe), verifies their SHA-256
against the owner's own evidence JSON, compiles the wave-3 baseline and the
baseline + overrides with the calibrated Roslyn harness, and computes per-file
before/after errors+markers, conservation, regressions, hard markers and true
zero-error+zero-marker counts (normalising compile_real.py's relative keys).

Usage:
  python a50_verify_tam22.py --owner-ref origin/agent-57/tam22 ^
      --work C:\\dgps4-a50\\work\\tam22\\a50_verify --out evidence\\a50_verification.json
"""
import argparse, collections, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

HARD = ("/*" + "Error", "Error " + "near IL_", "Stack " + "underflow", "void " + "x =")
MARKERS = ("//" + "IL_", "Note" + "DecompilerIssue", "Method " + "not found @")
OV_PREFIX = "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/"


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def git_bytes(repo, args):
    p = subprocess.run(["git", "-C", str(repo)] + args, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError("git failed: %s\n%s" % (args, p.stderr.decode("utf-8", "replace")))
    return p.stdout


def norm_key(key, src, cwd):
    key = key.replace("\\", "/")
    if os.path.isabs(key):
        rel = os.path.relpath(key, src).replace("\\", "/")
        if not rel.startswith("../"):
            return rel
    cand = os.path.normpath(os.path.join(cwd, key))
    rel = os.path.relpath(cand, src).replace("\\", "/")
    return rel


def compile_tree(compile_py, src, log, js, refs, unsafe):
    cmd = [sys.executable, str(compile_py), "--src", str(src), "--log", str(log),
           "--json", str(js), "--refs", str(refs), "--real-unsafe", str(unsafe)]
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=str(Path(src).parent))
    if p.returncode != 0:
        raise RuntimeError("compile_real failed rc=%s\n%s\n%s" % (p.returncode, p.stdout, p.stderr))
    data = json.loads(Path(js).read_text(encoding="utf-8"))
    cwd = str(Path(src).parent)

    def needs_norm(k):
        if os.path.isabs(k):
            return True
        if os.path.exists(os.path.join(str(src), k)):
            return False
        if os.path.exists(os.path.join(cwd, k)):
            return True
        return False

    prefixed = any(needs_norm(k) for k in data["per_file_errors"])
    if prefixed:
        data["per_file_errors"] = {norm_key(k, str(src), cwd): v for k, v in data["per_file_errors"].items()}
    else:
        data["per_file_errors"] = {k.replace("\\", "/"): v for k, v in data["per_file_errors"].items()}
    # compile_real already emits marker keys relative to src
    data["per_file_markers"] = {k.replace("\\", "/"): v for k, v in data["per_file_markers"].items()}
    return data


def markers_of(path):
    t = Path(path).read_text(encoding="utf-8", errors="replace")
    mk = sum(t.count(x) for x in MARKERS)
    hard = sum(t.count(x) for x in HARD)
    return mk, hard


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=r"C:\dgps4-a50\repo")
    ap.add_argument("--owner-ref", default="origin/agent-57/tam22")
    ap.add_argument("--evidence-json", default="taming/tam22/evidence/verifications/owner_final24.json")
    ap.add_argument("--work", default=r"C:\dgps4-a50\work\tam22\a50_verify")
    ap.add_argument("--out", default="")
    ap.add_argument("--taming", default=r"C:\taming")
    ap.add_argument("--baseline-json", default="", help="reuse an existing baseline compile JSON (same harness)")
    ap.add_argument("--skip-baseline-compile", action="store_true")
    ap.add_argument("--keep-run", action="store_true")
    args = ap.parse_args()

    repo = Path(args.repo)
    work = Path(args.work)
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    taming = Path(args.taming)
    compile_py = taming / "compile_real.py"
    refs = taming / "unityrefs" / "refs2"
    unsafe = taming / "System.Runtime.CompilerServices.Unsafe.dll"
    base_src = taming / "baseline_wave3"
    assert compile_py.is_file() and base_src.is_dir(), "restore C:\\taming harness first"

    # 1. extract overrides binary-safe from git ref
    ov_dir = work / "overrides"
    listing = git_bytes(repo, ["ls-tree", "-r", "--name-only", args.owner_ref, "--", OV_PREFIX.rstrip("/")]).decode()
    files = sorted(f for f in listing.splitlines() if f.endswith(".cs"))
    overrides = {}
    for f in files:
        rel = f[len(OV_PREFIX):]
        blob = git_bytes(repo, ["show", f"{args.owner_ref}:{f}"])
        dst = ov_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(blob)
        overrides[rel] = {"blob": blob, "sha256": sha_bytes(blob), "bytes": len(blob)}

    # 2. verify against owner's evidence JSON
    evidence = json.loads(git_bytes(repo, ["show", f"{args.owner_ref}:{args.evidence_json}"]).decode("utf-8"))
    ev_targets = {t["path"]: t for t in evidence["targets"]}
    hash_mismatches = []
    owner_compare = []
    for rel in sorted(set(overrides) | set(ev_targets)):
        ov = overrides.get(rel)
        ev = ev_targets.get(rel)
        osha = ev["override_sha256"] if ev else None
        if not ov or not ev or ov["sha256"] != osha:
            hash_mismatches.append({"path": rel, "override_sha256": ov["sha256"] if ov else None, "evidence_sha256": osha})
        owner_compare.append({"path": rel, "sha256": ov["sha256"] if ov else None,
                              "evidence_sha256": osha, "bytes": ov["bytes"] if ov else None,
                              "owner_before_errors": ev.get("before_errors") if ev else None,
                              "owner_after_errors": ev.get("after_errors") if ev else None,
                              "owner_before_markers": ev.get("before_markers") if ev else None,
                              "owner_after_markers": ev.get("after_markers") if ev else None})

    # 3. compile baseline and baseline+overrides
    base_json_path = Path(args.baseline_json) if args.baseline_json else work / "baseline.json"
    if args.skip_baseline_compile and base_json_path.is_file():
        base_raw = json.loads(base_json_path.read_text(encoding="utf-8"))
        # normalise only cwd-relative error keys; marker keys are already src-relative
        base = dict(base_raw)
        base["per_file_errors"] = {norm_key(k, str(base_src), str(base_src.parent)): v for k, v in base_raw["per_file_errors"].items()}
        base["per_file_markers"] = {k.replace("\\", "/"): v for k, v in base_raw["per_file_markers"].items()}
    else:
        base = compile_tree(compile_py, base_src, work / "baseline.log", work / "baseline.json", refs, unsafe)

    run = work / "run"
    shutil.copytree(base_src, run)
    target_meta = []
    for rel, ov in sorted(overrides.items()):
        dst = run / rel
        assert dst.is_file(), "override target missing from baseline: " + rel
        before_sha = sha_bytes(dst.read_bytes())
        before_mk, before_hard = markers_of(dst)
        dst.write_bytes(ov["blob"])
        after_mk, after_hard = markers_of(dst)
        target_meta.append({"path": rel, "override_sha256": ov["sha256"], "bytes": ov["bytes"],
                            "baseline_file_sha256": before_sha, "baseline_file_markers": before_mk,
                            "override_file_markers": after_mk, "override_hard_markers": after_hard})
    after = compile_tree(compile_py, run, work / "after.log", work / "after.json", refs, unsafe)

    # 4. per-target and full-tree accounting
    b_err, b_mk = base["per_file_errors"], base["per_file_markers"]
    a_err, a_mk = after["per_file_errors"], after["per_file_markers"]
    tset = set(overrides)
    targets = []
    for t in target_meta:
        p = t["path"]
        te = dict(t)
        te["before_errors"] = b_err.get(p, 0)
        te["after_errors"] = a_err.get(p, 0)
        te["before_markers"] = b_mk.get(p, 0)
        te["after_markers"] = a_mk.get(p, 0)
        te["errors_delta"] = te["after_errors"] - te["before_errors"]
        te["markers_delta"] = te["after_markers"] - te["before_markers"]
        te["clean"] = te["after_errors"] == 0 and te["after_markers"] == 0 and te["override_file_markers"] == 0 and te["override_hard_markers"] == 0
        ev = ev_targets.get(p, {})
        te["evidence_before_matches"] = (ev.get("before_errors") == te["before_errors"] and ev.get("before_markers") == te["before_markers"]
                                         and ev.get("override_sha256") == t["override_sha256"])
        te["evidence_after_matches"] = (ev.get("after_errors") == te["after_errors"] and ev.get("after_markers") == te["after_markers"])
        targets.append(te)

    regressions = []; improvements = []
    all_files = sorted(set(b_err) | set(a_err) | set(b_mk) | set(a_mk))
    for f in all_files:
        if f in tset:
            continue
        be, ae = b_err.get(f, 0), a_err.get(f, 0)
        bm, am = b_mk.get(f, 0), a_mk.get(f, 0)
        if ae > be or am > bm:
            regressions.append({"path": f, "before_errors": be, "after_errors": ae, "before_markers": bm, "after_markers": am})
        elif ae < be or am < bm:
            improvements.append({"path": f, "before_errors": be, "after_errors": ae, "before_markers": bm, "after_markers": am})

    hard_by_file = {}
    for f in run.rglob("*.cs"):
        rel = f.relative_to(run).as_posix()
        t = f.read_text(encoding="utf-8", errors="replace")
        h = sum(t.count(x) for x in HARD)
        if h:
            hard_by_file[rel] = h

    delta_err = sum(t["errors_delta"] for t in targets)
    delta_mk = sum(t["markers_delta"] for t in targets)
    totals = {
        "baseline": {"errors": base["errors"], "files_with_errors": base["files_with_errors"],
                     "markers_total": sum(b_mk.values()),
                     "files_zero_error": len(b_mk) - len([1 for p in b_mk if b_err.get(p, 0) > 0]),
                     "files_zero_error_zero_markers": sum(1 for p in b_mk if b_err.get(p, 0) == 0 and b_mk[p] == 0)},
        "after": {"errors": after["errors"], "files_with_errors": after["files_with_errors"],
                  "markers_total": sum(a_mk.values()),
                  "files_zero_error": len(a_mk) - len([1 for p in a_mk if a_err.get(p, 0) > 0]),
                  "files_zero_error_zero_markers": sum(1 for p in a_mk if a_err.get(p, 0) == 0 and a_mk[p] == 0)},
        "conservation": {"errors_delta": after["errors"] - base["errors"], "sum_target_errors_delta": delta_err,
                         "markers_delta": sum(a_mk.values()) - sum(b_mk.values()), "sum_target_markers_delta": delta_mk,
                         "non_target_error_delta": (after["errors"] - base["errors"]) - delta_err,
                         "non_target_marker_delta": (sum(a_mk.values()) - sum(b_mk.values())) - delta_mk,
                         "exact_conservation": ((after["errors"] - base["errors"]) == delta_err and
                                                (sum(a_mk.values()) - sum(b_mk.values())) == delta_mk)},
        "after_hard_markers_total": sum(hard_by_file.values()),
    }
    out = {
        "tool": "a50_verify_tam22.py",
        "owner_ref": args.owner_ref,
        "owner_tip": git_bytes(repo, ["rev-parse", args.owner_ref]).decode().strip(),
        "baseline_sources": base["sources"], "after_sources": after["sources"],
        "override_count": len(overrides), "owner_evidence_targets": len(ev_targets),
        "hash_mismatches": hash_mismatches, "hash_matches": len(overrides) - len(hash_mismatches),
        "targets": targets, "totals": totals, "regressions": regressions, "non_target_improvements": improvements,
        "hard_markers_by_file": hard_by_file,
        "owner_evidence_totals": evidence.get("totals", {}),
        "owner_compare": owner_compare,
        "all_targets_clean": all(t["clean"] for t in targets),
        "all_evidence_matches": all(t["evidence_before_matches"] and t["evidence_after_matches"] for t in targets),
    }
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({"owner_tip": out["owner_tip"][:10], "overrides": out["override_count"],
                      "hash_matches": out["hash_matches"], "hash_mismatches": len(hash_mismatches),
                      "targets_clean": sum(1 for t in targets if t["clean"]),
                      "all_targets_clean": out["all_targets_clean"],
                      "all_evidence_matches": out["all_evidence_matches"],
                      "totals": totals, "regressions": len(regressions),
                      "non_target_improvements": len(improvements)}, indent=1))
    if not args.keep_run:
        shutil.rmtree(run)
    return 0


if __name__ == "__main__":
    sys.exit(main())

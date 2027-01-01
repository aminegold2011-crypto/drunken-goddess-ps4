#!/usr/bin/env python3
"""agent-50 independent verification of an owner tree + one extra helper override.

Compiles the wave-3 baseline and baseline + all owner overrides + one extra
helper override from a helper git ref using the calibrated Roslyn harness,
normalises compile_real.py's cwd-relative error keys, and reports per-target
before/after errors+markers, conservation, regressions, hard markers and
zero-error/zero-marker counts.

Usage:
  python a50_verify_extra_override.py ^
    --owner-ref origin/agent-57/tam22 ^
    --helper-ref origin/agent-55/help-tam22 ^
    --path WRMY/Opening/OpeningIntro.cs ^
    --helper-evidence-json taming/tam22/evidence/agent-55/OpeningIntro/verification.json ^
    --out evidence\\a50_openingintro_verification.json
"""
import argparse, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path

OV_PREFIX = "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/"
HARD = ("/*" + "Error", "Error " + "near IL_", "Stack " + "underflow", "void " + "x =")
MARKERS = ("//" + "IL_", "Note" + "DecompilerIssue", "Method " + "not found @")


def git_bytes(repo, args):
    p = subprocess.run(["git", "-C", str(repo)] + args, capture_output=True)
    if p.returncode:
        raise RuntimeError("git failed: %s\n%s" % (args, p.stderr.decode("utf-8", "replace")))
    return p.stdout


def norm(raw, src, cwd):
    out = {}
    for k, v in raw.items():
        if os.path.isabs(k):
            p = k
        elif os.path.exists(os.path.join(src, k)):
            p = os.path.join(src, k)
        elif os.path.exists(os.path.join(cwd, k)):
            p = os.path.join(cwd, k)
        else:
            p = os.path.join(src, k)
        out[os.path.relpath(p, src).replace("\\", "/")] = v
    return out


def compile_tree(compile_py, src, log, js, refs, unsafe, cwd):
    cmd = [sys.executable, str(compile_py), "--src", str(src), "--log", str(log), "--json", str(js),
           "--refs", str(refs), "--real-unsafe", str(unsafe)]
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=str(cwd))
    if p.returncode:
        raise RuntimeError("compile failed rc=%s\n%s\n%s" % (p.returncode, p.stdout, p.stderr))
    data = json.loads(Path(js).read_text(encoding="utf-8"))
    data["per_file_errors"] = norm(data["per_file_errors"], str(src), str(cwd))
    data["per_file_markers"] = norm(data["per_file_markers"], str(src), str(cwd))
    return data, p.stdout


def scan_markers(path):
    t = Path(path).read_text(encoding="utf-8", errors="replace")
    return sum(t.count(x) for x in MARKERS), sum(t.count(x) for x in HARD)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=r"C:\dgps4-a50\repo")
    ap.add_argument("--owner-ref", default="origin/agent-57/tam22")
    ap.add_argument("--helper-ref", default="origin/agent-55/help-tam22")
    ap.add_argument("--path", default="WRMY/Opening/OpeningIntro.cs")
    ap.add_argument("--helper-evidence-json", default="")
    ap.add_argument("--work", default=r"C:\dgps4-a50\work\tam22\a50_openingintro_verify")
    ap.add_argument("--out", default="")
    ap.add_argument("--taming", default=r"C:\taming")
    ap.add_argument("--keep-run", action="store_true")
    args = ap.parse_args()

    repo = Path(args.repo)
    work = Path(args.work)
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    taming = Path(args.taming)
    compile_py = taming / "compile_real.py"
    refs = taming / "unityrefs" / "refs2"
    unsafe = taming / "System.Runtime.CompilerServices.Unsafe.dll"
    base_src = taming / "baseline_wave3"
    assert compile_py.is_file() and base_src.is_dir(), "restore C:\\taming harness first"
    assert (refs).is_dir() and unsafe.is_file(), "harness refs/Unsafe missing"

    # 1. extract owner overrides + extra helper override binary-safe
    listing = git_bytes(repo, ["ls-tree", "-r", "--name-only", args.owner_ref, "--", OV_PREFIX.rstrip("/")]).decode()
    owner_files = sorted(f for f in listing.splitlines() if f.endswith(".cs"))
    overrides = {}
    for f in owner_files:
        rel = f[len(OV_PREFIX):]
        overrides[rel] = {"blob": git_bytes(repo, ["show", "%s:%s" % (args.owner_ref, f)]), "source": "owner"}
    extra_blob = git_bytes(repo, ["show", "%s:%s%s" % (args.helper_ref, OV_PREFIX, args.path)])
    overrides[args.path] = {"blob": extra_blob, "source": "extra"}

    helper_evidence_match = None
    if args.helper_evidence_json:
        try:
            ev = json.loads(git_bytes(repo, ["show", "%s:%s" % (args.helper_ref, args.helper_evidence_json)]).decode("utf-8"))
            helper_evidence_match = {
                "helper_evidence_sha256": ev.get("override", {}).get("sha256"),
                "computed_sha256": hashlib.sha256(extra_blob).hexdigest(),
                "matches": ev.get("override", {}).get("sha256") == hashlib.sha256(extra_blob).hexdigest(),
            }
        except Exception as e:
            helper_evidence_match = {"error": str(e)}

    # 2. compile baseline and baseline + overrides
    base, base_out = compile_tree(compile_py, base_src, work / "baseline.log", work / "baseline.json", refs, unsafe, work)
    run = work / "run"
    shutil.copytree(base_src, run)
    for rel, ov in sorted(overrides.items()):
        dst = run / rel
        assert dst.is_file(), "override target missing from baseline: " + rel
        dst.write_bytes(ov["blob"])
    after, after_out = compile_tree(compile_py, run, work / "after.log", work / "after.json", refs, unsafe, work)

    b_err, b_mk = base["per_file_errors"], base["per_file_markers"]
    a_err, a_mk = after["per_file_errors"], after["per_file_markers"]
    tset = set(overrides)
    targets = []
    for rel in sorted(tset):
        fm, fh = scan_markers(run / rel)
        te = {"path": rel, "source": overrides[rel]["source"], "bytes": len(overrides[rel]["blob"]),
              "override_sha256": hashlib.sha256(overrides[rel]["blob"]).hexdigest(),
              "before_errors": b_err.get(rel, 0), "after_errors": a_err.get(rel, 0),
              "before_markers": b_mk.get(rel, 0), "after_markers": a_mk.get(rel, 0),
              "override_file_markers": fm, "override_hard_markers": fh,
              "clean": a_err.get(rel, 0) == 0 and a_mk.get(rel, 0) == 0 and fm == 0 and fh == 0}
        targets.append(te)

    regressions = []
    for f in sorted(set(b_err) | set(a_err) | set(b_mk) | set(a_mk)):
        if f in tset:
            continue
        be, ae = b_err.get(f, 0), a_err.get(f, 0)
        bm, am = b_mk.get(f, 0), a_mk.get(f, 0)
        if ae > be or am > bm:
            regressions.append({"path": f, "before_errors": be, "after_errors": ae,
                                "before_markers": bm, "after_markers": am})
    hard = {}
    for f in run.rglob("*.cs"):
        rel = f.relative_to(run).as_posix()
        t = f.read_text(encoding="utf-8", errors="replace")
        h = sum(t.count(x) for x in HARD)
        if h:
            hard[rel] = h

    b_mk_total, a_mk_total = sum(b_mk.values()), sum(a_mk.values())
    terr = sum(t["after_errors"] - t["before_errors"] for t in targets)
    tmk = sum(t["after_markers"] - t["before_markers"] for t in targets)
    zero_b = sum(1 for p in b_mk if b_err.get(p, 0) == 0)
    zero_a = sum(1 for p in a_mk if a_err.get(p, 0) == 0)
    strict_b = sum(1 for p in b_mk if b_err.get(p, 0) == 0 and b_mk[p] == 0)
    strict_a = sum(1 for p in a_mk if a_err.get(p, 0) == 0 and a_mk[p] == 0)
    out = {
        "tool": "a50_verify_extra_override.py",
        "owner_ref": args.owner_ref,
        "owner_tip": git_bytes(repo, ["rev-parse", args.owner_ref]).decode().strip(),
        "helper_ref": args.helper_ref,
        "helper_tip": git_bytes(repo, ["rev-parse", args.helper_ref]).decode().strip(),
        "extra_path": args.path,
        "owner_override_count": len(owner_files),
        "total_target_count": len(targets),
        "helper_evidence_match": helper_evidence_match,
        "baseline": {"sources": base["sources"], "refs": base["refs"], "errors": base["errors"],
                     "files_with_errors": base["files_with_errors"], "markers_total": b_mk_total,
                     "files_zero_error": zero_b, "files_zero_error_zero_markers_strict": strict_b},
        "after": {"sources": after["sources"], "refs": after["refs"], "errors": after["errors"],
                  "files_with_errors": after["files_with_errors"], "markers_total": a_mk_total,
                  "files_zero_error": zero_a, "files_zero_error_zero_markers_strict": strict_a},
        "conservation": {
            "errors_delta": after["errors"] - base["errors"], "sum_target_errors_delta": terr,
            "markers_delta": a_mk_total - b_mk_total, "sum_target_markers_delta": tmk,
            "non_target_error_delta": (after["errors"] - base["errors"]) - terr,
            "non_target_marker_delta": (a_mk_total - b_mk_total) - tmk,
            "exact": ((after["errors"] - base["errors"]) == terr and (a_mk_total - b_mk_total) == tmk),
        },
        "regressions": regressions,
        "hard_markers_total": sum(hard.values()),
        "hard_markers_by_file": hard,
        "all_targets_clean": all(t["clean"] for t in targets),
        "targets": targets,
        "commands": {
            "baseline": ["compile_real.py", "--src", str(base_src), "--refs", str(refs), "--real-unsafe", str(unsafe)],
            "after": ["compile_real.py", "--src", str(run), "--refs", str(refs), "--real-unsafe", str(unsafe)],
        },
        "compile_stdout_tail": {"baseline": base_out.strip().splitlines()[-4:], "after": after_out.strip().splitlines()[-4:]},
    }
    if args.out:
        op = Path(args.out)
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("owner_tip", "helper_tip", "owner_override_count", "total_target_count",
                                          "helper_evidence_match", "baseline", "after", "conservation",
                                          "hard_markers_total", "all_targets_clean")}, indent=1))
    print("extra target:", json.dumps([t for t in targets if t["path"] == args.path], indent=1))
    print("regressions:", len(regressions))
    if not args.keep_run:
        shutil.rmtree(run, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

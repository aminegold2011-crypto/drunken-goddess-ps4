#!/usr/bin/env python3
"""Owner evidence builder for tam20 (wave-3 cluster F).

Builds the combined candidate tree (baseline_wave3 + every override under
taming/tam20/overrides/Assets/Scripts/Assembly-CSharp), compiles baseline and
combined with Roslyn via C:\taming\tools\compile_real.py, and writes:
  evidence/baseline_compile.json   (fresh baseline full-tree compile)
  evidence/final_compile.json      (fresh combined full-tree compile)
  evidence/final_vs_baseline.json  (normalized diff, conservation, regressions)
  evidence/verification.json       (per-override clean scans + conservation)
  evidence/manifest.json           (hashes, sizes, counts, toolchain)

Usage (from C:\dgps4-a59):
  python repo\taming\tam20\tools\build_evidence.py [--skip-baseline]
"""
import argparse, datetime, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

WS = Path(r"C:\dgps4-a59")
REPO = WS / "repo"
TAM = REPO / "taming" / "tam20"
OVER = TAM / "overrides" / "Assets" / "Scripts" / "Assembly-CSharp"
EVID = TAM / "evidence"
BASE = Path(r"C:\taming\baseline_wave3")
WORK = WS / "work" / "tam20"
TREES = WORK / "trees"
OUT = WORK / "out"
COMPILE = Path(r"C:\taming\tools\compile_real.py")
CSC = r"C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll"

MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
FORBIDDEN = ("TODO", "FIXME", "NotImplementedException", "NotSupportedException", "throw new")


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def norm_errors(raw, marker_keys):
    mset = set(marker_keys)
    out, unmapped = {}, []
    for k, v in raw.items():
        kk = k.replace("\\", "/")
        if kk in mset:
            m = kk
        else:
            cands = [mk for mk in mset if kk.endswith("/" + mk)]
            if len(cands) == 1:
                m = cands[0]
            elif len(cands) > 1:
                m = sorted(cands, key=len)[-1]
            else:
                unmapped.append((k, v))
                continue
        out[m] = out.get(m, 0) + v
    return out, unmapped


def load_norm(p):
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    errs, unm = norm_errors(d["per_file_errors"], d["per_file_markers"])
    mk = {k.replace("\\", "/"): v for k, v in d["per_file_markers"].items()}
    strict = sum(1 for f, mc in mk.items() if mc == 0 and errs.get(f, 0) == 0)
    s = {
        "rc": d.get("rc"), "sources": d.get("sources"), "refs": d.get("refs"),
        "errors": sum(errs.values()), "files_with_errors": len(errs),
        "files_zero_error": len(mk) - len(errs),
        "files_zero_marker": sum(1 for v in mk.values() if v == 0),
        "files_zero_error_zero_markers": strict,
        "markers_total": sum(mk.values()),
        "per_code": d.get("per_code", {}),
    }
    return d, errs, mk, s, unm


def compile_tree(src, log, js):
    p = subprocess.run([sys.executable, str(COMPILE), "--src", str(src), "--log", str(log), "--json", str(js)],
                       capture_output=True, text=True)
    return p.stdout.strip()


def build_combined(overrides):
    tree = TREES / "combined"
    if tree.exists():
        shutil.rmtree(tree)
    shutil.copytree(BASE, tree)
    applied = []
    for rel, src in sorted(overrides.items()):
        dst = tree / rel
        if not dst.exists():
            raise SystemExit(f"override target not in baseline: {rel}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        applied.append(rel)
    return tree, applied


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-baseline", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    TREES.mkdir(parents=True, exist_ok=True)
    EVID.mkdir(parents=True, exist_ok=True)

    overrides = {}
    for p in sorted(OVER.rglob("*.cs")):
        rel = p.relative_to(OVER).as_posix()
        overrides[rel] = p

    # 1. baseline compile
    base_js = EVID / "baseline_compile.json"
    base_log = OUT / "baseline_final.log"
    if not (args.skip_baseline and base_js.exists()):
        print("compile baseline:", compile_tree(BASE, base_log, base_js))
    # 2. combined compile
    tree, applied = build_combined(overrides)
    final_js = EVID / "final_compile.json"
    final_log = OUT / "final.log"
    print("compile combined:", compile_tree(tree, final_log, final_js))

    _, b_err, b_mk, b_s, b_unm = load_norm(base_js)
    _, f_err, f_mk, f_s, f_unm = load_norm(final_js)

    changed, regress_err, regress_mk = [], [], []
    all_files = sorted(set(b_mk) | set(f_mk))
    file_deltas = {}
    for f in all_files:
        be, fe = b_err.get(f, 0), f_err.get(f, 0)
        bm, fm = b_mk.get(f, 0), f_mk.get(f, 0)
        if be != fe or bm != fm:
            file_deltas[f] = {"before_errors": be, "after_errors": fe, "before_markers": bm, "after_markers": fm}
            changed.append(f)
        if f not in overrides:
            if fe > be:
                regress_err.append({"file": f, "before": be, "after": fe})
            if fm > bm:
                regress_mk.append({"file": f, "before": bm, "after": fm})

    delta = {
        "errors": b_s["errors"] - f_s["errors"],
        "markers": b_s["markers_total"] - f_s["markers_total"],
        "files_with_errors": b_s["files_with_errors"] - f_s["files_with_errors"],
        "files_zero_error": f_s["files_zero_error"] - b_s["files_zero_error"],
        "files_zero_error_zero_markers": f_s["files_zero_error_zero_markers"] - b_s["files_zero_error_zero_markers"],
    }
    target_before_err = sum(b_err.get(r, 0) for r in overrides)
    target_before_mk = sum(b_mk.get(r, 0) for r in overrides)
    target_after_err = sum(f_err.get(r, 0) for r in overrides)
    target_after_mk = sum(f_mk.get(r, 0) for r in overrides)
    conservation = {
        "errors_delta_equals_target_before": delta["errors"] == target_before_err and target_after_err == 0,
        "markers_delta_equals_target_before": delta["markers"] == target_before_mk and target_after_mk == 0,
        "only_overrides_changed": sorted(changed) == sorted(overrides),
        "zero_regressions": not regress_err and not regress_mk,
        "target_before_errors": target_before_err,
        "target_before_markers": target_before_mk,
        "target_after_errors": target_after_err,
        "target_after_markers": target_after_mk,
    }
    cmp_doc = {
        "schema": "tam20-owner-compare/1",
        "baseline": b_s, "final": f_s, "delta": delta,
        "conservation": conservation,
        "targets": sorted(overrides),
        "changed_files": changed,
        "file_deltas": file_deltas,
        "regressions_errors": regress_err,
        "regressions_markers": regress_mk,
        "unmapped_baseline": b_unm, "unmapped_final": f_unm,
    }
    (EVID / "final_vs_baseline.json").write_text(json.dumps(cmp_doc, indent=1), encoding="utf-8")

    # 3. per-override scan + verification
    per_override = {}
    all_clean = True
    for rel, p in overrides.items():
        txt = p.read_text(encoding="utf-8", errors="replace")
        mk = {k: txt.count(k) for k in MARKERS}
        forb = [w for w in FORBIDDEN if w in txt]
        base_p = BASE / rel
        clean = (f_err.get(rel, 0) == 0 and f_mk.get(rel, 0) == 0 and not forb
                 and sum(mk.values()) == 0 and rel not in ["x"])
        all_clean = all_clean and clean
        per_override[rel] = {
            "status": "clean" if clean else "NOT_CLEAN",
            "override": {"path": rel, "bytes": p.stat().st_size, "lines": txt.count("\n") + 1,
                         "sha256": sha256(p)},
            "baseline": {"path": rel, "bytes": base_p.stat().st_size if base_p.exists() else None,
                         "sha256": sha256(base_p) if base_p.exists() else None},
            "before_errors": b_err.get(rel, 0), "before_markers": b_mk.get(rel, 0),
            "after_errors": f_err.get(rel, 0), "after_markers": f_mk.get(rel, 0),
            "after_marker_breakdown": mk,
            "forbidden_tokens": forb,
            "hypothesis_occurrences": txt.count("HYPOTHESIS"),
        }
    verification = {
        "schema": "tam20-owner-verification/1",
        "ok": all_clean and all(conservation[k] for k in (
            "errors_delta_equals_target_before", "markers_delta_equals_target_before",
            "only_overrides_changed", "zero_regressions")),
        "overrides_count": len(overrides),
        "all_overrides_clean": all_clean,
        "conservation": conservation,
        "per_override": per_override,
    }
    (EVID / "verification.json").write_text(json.dumps(verification, indent=1), encoding="utf-8")

    # 4. manifest
    files = []
    for root in (TAM,):
        for dp, _, names in os.walk(root):
            for n in sorted(names):
                fp = Path(dp) / n
                files.append({"path": fp.relative_to(REPO).as_posix(), "bytes": fp.stat().st_size, "sha256": sha256(fp)})
    files.sort(key=lambda x: x["path"])
    manifest = {
        "schema": "tam20-owner-manifest/1",
        "task": "tam20",
        "owner_agent": 59,
        "branch": "agent-59/tam20",
        "base_main": "613896ee",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "toolchain": {
            "dotnet": subprocess.run(["dotnet", "--version"], capture_output=True, text=True).stdout.strip(),
            "csc": CSC,
            "compile_driver": str(COMPILE),
            "ilspycmd": "11.3.0.10298",
            "python": sys.version.split()[0],
            "recovered_dll": {"path": r"C:\taming\GameAssemblies\Assembly-CSharp.dll",
                              "bytes": Path(r"C:\taming\GameAssemblies\Assembly-CSharp.dll").stat().st_size,
                              "sha256": sha256(r"C:\taming\GameAssemblies\Assembly-CSharp.dll")},
        },
        "baseline": b_s, "final": f_s, "delta": delta,
        "conservation": conservation,
        "overrides": per_override,
        "verification_ok": verification["ok"],
        "files": files,
    }
    (EVID / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(json.dumps({"ok": verification["ok"], "overrides": len(overrides), "baseline": b_s, "final": f_s,
                      "delta": delta, "conservation": conservation}, indent=1))


if __name__ == "__main__":
    main()

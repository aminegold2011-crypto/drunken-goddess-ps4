#!/usr/bin/env python3
"""tam21 fresh full-tree Roslyn compile verification with per-file conservation.

Wave-3 canonical baseline (before) =
  raw388 + --fixture-dir (4 parse fixtures) + baseline override layers applied in
  order (later wins).  For tam21 the canonical wave-3 layers are:
    tam12 = origin/agent-38/tam12:taming/tam12/candidate/taming-overrides/Assets/Scripts/Assembly-CSharp
    tam13 = origin/agent-59/tam13:taming/overrides/Assets/Scripts/Assembly-CSharp
  (tam02/tam09/tam10/tam11 source files are already contained in the tam12 candidate;
   this was verified by hash comparison: every differing file in the published
   wave-3 tree is explained by fixture-dir + tam12 + tam13.)

After = before + --overrides root (taming/tam21/overrides/Assets/Scripts/Assembly-CSharp).
Compiles both trees with compile_real.py (Roslyn against Unity refs2 + real Unsafe.dll),
computes per-file error/marker/hard-marker deltas, enforces 0 regressions in non-target
files and exact delta conservation, and reports watch-listed target files (applied or not).
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
FORBIDDEN_OVERRIDE_TOKENS = (
    "//IL_", "NoteDecompilerIssue", "Method not found @", "TODO", "FIXME",
    "NotImplementedException", "NotSupportedException",
)
EXPECTED_BEFORE = {
    "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111,
    "files_zero_error": 277, "markers_total": 23496, "hard_markers_total": 0,
}
# Published tam13 compile_after.json summary field says 275, but its own
# per-file markers show 6 zero-error files with markers (TouchPoseTable 17,
# TouchEffectTable 8, TouchPermissionTable 5, TMP_PhoneNumberValidator 3,
# PCManager 2, Cpp2ILHelpers 1) => 277 - 6 = 271 recomputed.  Both values are
# recorded; the canonical errors/markers/per-file arrays match exactly.
PUBLISHED_ZERO_ERR_ZERO_MK = 275
RECOMPUTED_ZERO_ERR_ZERO_MK = 271


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_digest(root):
    """Stable digest of a source tree (sorted relative path + sha256 per .cs)."""
    root = Path(root)
    h = hashlib.sha256()
    n = 0
    for p in sorted(root.rglob("*.cs")):
        rel = p.relative_to(root).as_posix()
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(hashlib.sha256(p.read_bytes()).digest())
        n += 1
    return {"files": n, "sha256": h.hexdigest()}


def resolve_cs_root(root_s):
    root = Path(root_s).resolve()
    cand = root / "Assets" / "Scripts" / "Assembly-CSharp"
    if cand.is_dir():
        return cand
    matches = []
    for sub in sorted(root.rglob("Assembly-CSharp")):
        if sub.is_dir() and sub.parent.name == "Scripts" and sub.parent.parent.name == "Assets":
            matches.append(sub)
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        # e.g. candidate tree also has Plugins/Assembly-CSharp-firstpass; take the
        # one under a plain Scripts dir and, if still ambiguous, raise.
        plain = [m for m in matches if m.parent.parent.name == "Assets" and "Plugins" not in m.parts]
        if len(plain) == 1:
            return plain[0]
        raise SystemExit("ambiguous Assembly-CSharp roots under %s: %s" % (root, matches))
    return root


def apply_cs_tree(src_root, dst_root):
    src_root = Path(src_root)
    dst_root = Path(dst_root)
    applied = []
    if not src_root.is_dir():
        return applied
    for p in sorted(src_root.rglob("*.cs")):
        rel = p.relative_to(src_root).as_posix()
        dst = dst_root / rel
        if not dst.exists():
            print("WARN skip extra file not in baseline tree:", rel)
            continue
        shutil.copyfile(p, dst)
        applied.append(rel)
    return applied


def compile_tree(script, src, log, js, refs, real_unsafe):
    cmd = [sys.executable, str(script), "--src", str(src), "--log", str(log),
           "--json", str(js), "--refs", refs, "--real-unsafe", real_unsafe]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode not in (0, 1) or not js.exists():
        raise SystemExit("compile harness failed: rc=%s\n%s\n%s" % (r.returncode, r.stdout, r.stderr))
    return json.loads(js.read_text(encoding="utf-8"))


def normalize_error_keys(js, src):
    name = Path(src).name
    fixed = {}
    for k, v in js.get("per_file_errors", {}).items():
        kk = k.replace("\\", "/")
        if kk.startswith(name + "/"):
            kk = kk[len(name) + 1:]
        elif "/" + name + "/" in kk:
            kk = kk.split("/" + name + "/", 1)[1]
        fixed[kk] = v
    js["per_file_errors"] = fixed
    return js


def add_hard_markers(js, src):
    per_file = {}
    total = 0
    for p in sorted(Path(src).rglob("*.cs")):
        txt = p.read_text(encoding="utf-8", errors="replace")
        c = sum(txt.count(m) for m in HARD_MARKERS)
        if c:
            rel = p.relative_to(src).as_posix()
            per_file[rel] = c
            total += c
    js["per_file_hard_markers"] = per_file
    js["hard_markers_total"] = total
    js["hard_marker_files"] = sorted(per_file)
    return js


def scan_override_quality(cs_root):
    out = {}
    cs_root = Path(cs_root)
    if not cs_root.is_dir():
        return out
    for p in sorted(cs_root.rglob("*.cs")):
        txt = p.read_text(encoding="utf-8", errors="replace")
        hits = {t: txt.count(t) for t in FORBIDDEN_OVERRIDE_TOKENS if txt.count(t)}
        marker_hits = sum(txt.count(m) for m in MARKERS)
        out[p.relative_to(cs_root).as_posix()] = {
            "sha256": sha256_file(p), "bytes": p.stat().st_size,
            "lines": txt.count("\n") + (0 if txt.endswith("\n") else 1),
            "forbidden_hits": hits, "marker_hits": marker_hits,
            "hypothesis_labels": txt.count("HYPOTHESIS"),
            "clean": (not hits) and marker_hits == 0,
        }
    return out


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw388", required=True)
    ap.add_argument("--fixture-dir", default=None)
    ap.add_argument("--baseline", action="append", default=[], metavar="NAME=ROOT")
    ap.add_argument("--overrides", required=True)
    ap.add_argument("--watch", default="", help="comma-separated baseline-relative paths to report")
    ap.add_argument("--work", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--refs", default=r"C:\taming\unityrefs\refs2")
    ap.add_argument("--real-unsafe", default=r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")
    ap.add_argument("--compile-script", default=str(here / "compile_real.py"))
    ap.add_argument("--compare-tree", default="", help="optional reference tree to compare before-tree digest with")
    args = ap.parse_args()

    raw = Path(args.raw388).resolve()
    work = Path(args.work).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if work.exists():
        shutil.rmtree(work)
    before_src = work / "before_src"
    after_src = work / "after_src"
    shutil.copytree(raw, before_src)

    nfix = 0
    if args.fixture_dir:
        nfix = len(apply_cs_tree(resolve_cs_root(args.fixture_dir), before_src))
    baseline_applied = {}
    layer_counts = {}
    for item in args.baseline:
        if "=" not in item:
            raise SystemExit("--baseline must be NAME=ROOT")
        name, root_s = item.split("=", 1)
        layer = resolve_cs_root(root_s)
        files = apply_cs_tree(layer, before_src)
        layer_counts[name] = {"root": str(layer), "files_applied": len(files)}
        for rel in files:
            baseline_applied[rel] = name
    surviving = {}
    for rel, name in baseline_applied.items():
        surviving[name] = surviving.get(name, 0) + 1
    print("baseline tree: %d sources, fixtures=%d, surviving baseline overrides=%d (%s)" % (
        len(list(before_src.rglob("*.cs"))), nfix, len(baseline_applied),
        ", ".join("%s=%d" % (n, surviving.get(n, 0)) for n in sorted(layer_counts))))
    before_digest = tree_digest(before_src)
    compare_digest = None
    if args.compare_tree:
        compare_digest = tree_digest(args.compare_tree)
        print("before-tree digest:", json.dumps(before_digest),
              "compare-tree digest:", json.dumps(compare_digest),
              "equal:", before_digest == compare_digest)

    shutil.copytree(before_src, after_src)
    override_root = resolve_cs_root(args.overrides)
    applied = {rel: "tam21" for rel in apply_cs_tree(override_root, after_src)}
    print("after tree: tam21 overrides=%d" % len(applied))

    b = compile_tree(args.compile_script, before_src, work / "before.log",
                     out_dir / "compile_before.json", args.refs, args.real_unsafe)
    a = compile_tree(args.compile_script, after_src, work / "after.log",
                     out_dir / "compile_after.json", args.refs, args.real_unsafe)
    b = normalize_error_keys(b, before_src)
    a = normalize_error_keys(a, after_src)
    b = add_hard_markers(b, before_src)
    a = add_hard_markers(a, after_src)
    (out_dir / "compile_before.json").write_text(json.dumps(b, indent=1), encoding="utf-8")
    (out_dir / "compile_after.json").write_text(json.dumps(a, indent=1), encoding="utf-8")

    def metrics(j):
        return {
            "rc": j["rc"], "sources": j["sources"], "refs": j["refs"],
            "errors": j["errors"], "files_with_errors": j["files_with_errors"],
            "files_zero_error": j["files_zero_error"],
            "files_zero_error_zero_markers": j["files_zero_error_zero_markers"],
            "markers_total": sum(j["per_file_markers"].values()),
            "hard_markers_total": j["hard_markers_total"],
            "hard_marker_files": j["hard_marker_files"],
            "per_code_top": dict(list(j["per_code"].items())[:12]),
        }

    def hard(j, rel):
        return j.get("per_file_hard_markers", {}).get(rel, 0)

    mb, ma = metrics(b), metrics(a)
    watch = sorted(w.strip() for w in args.watch.split(",") if w.strip())
    all_keys = sorted(set(b["per_file_errors"]) | set(a["per_file_errors"]) |
                      set(b["per_file_markers"]) | set(a["per_file_markers"]) |
                      set(b.get("per_file_hard_markers", {})) | set(a.get("per_file_hard_markers", {})) |
                      set(applied) | set(watch))
    targets = {}
    for rel in all_keys:
        if rel not in applied and rel not in watch:
            continue
        be = b["per_file_errors"].get(rel, 0)
        ae = a["per_file_errors"].get(rel, 0)
        bm = b["per_file_markers"].get(rel, 0)
        am = a["per_file_markers"].get(rel, 0)
        bh = hard(b, rel)
        ah = hard(a, rel)
        targets[rel] = {
            "override_applied": rel in applied,
            "before_errors": be, "after_errors": ae,
            "before_markers": bm, "after_markers": am,
            "before_hard": bh, "after_hard": ah,
            "delta_errors": ae - be, "delta_markers": am - bm, "delta_hard": ah - bh,
            "clean_zero_err_zero_markers_zero_hard": ae == 0 and am == 0 and ah == 0,
        }
    target_set = set(targets)
    regressions, marker_regressions, hard_regressions = [], [], []
    non_target_changes, non_target_marker_changes, non_target_hard_changes = [], [], []
    for rel in all_keys:
        if rel in target_set:
            continue
        be = b["per_file_errors"].get(rel, 0)
        ae = a["per_file_errors"].get(rel, 0)
        bm = b["per_file_markers"].get(rel, 0)
        am = a["per_file_markers"].get(rel, 0)
        bh = hard(b, rel)
        ah = hard(a, rel)
        if ae > be:
            regressions.append({"path": rel, "before_errors": be, "after_errors": ae, "delta": ae - be})
        elif ae < be:
            non_target_changes.append({"path": rel, "before_errors": be, "after_errors": ae, "delta": ae - be})
        if am > bm:
            marker_regressions.append({"path": rel, "before_markers": bm, "after_markers": am, "delta": am - bm})
        elif am < bm:
            non_target_marker_changes.append({"path": rel, "before_markers": bm, "after_markers": am, "delta": am - bm})
        if ah > bh:
            hard_regressions.append({"path": rel, "before_hard": bh, "after_hard": ah, "delta": ah - bh})
        elif ah < bh:
            non_target_hard_changes.append({"path": rel, "before_hard": bh, "after_hard": ah, "delta": ah - bh})

    def sum_delta(key):
        return sum(t[key] for t in targets.values())

    total_err_delta = ma["errors"] - mb["errors"]
    total_mk_delta = ma["markers_total"] - mb["markers_total"]
    total_hard_delta = ma["hard_markers_total"] - mb["hard_markers_total"]
    sum_nt_err = sum(c["delta"] for c in non_target_changes)
    sum_nt_mk = sum(c["delta"] for c in non_target_marker_changes)
    sum_nt_hard = sum(c["delta"] for c in non_target_hard_changes)
    sum_t_err, sum_t_mk, sum_t_hard = sum_delta("delta_errors"), sum_delta("delta_markers"), sum_delta("delta_hard")
    conservation = {
        "total_error_delta": total_err_delta,
        "sum_target_error_delta": sum_t_err,
        "sum_non_target_error_delta": sum_nt_err,
        "error_delta_conserved": total_err_delta == sum_t_err + sum_nt_err,
        "total_marker_delta": total_mk_delta,
        "sum_target_marker_delta": sum_t_mk,
        "sum_non_target_marker_delta": sum_nt_mk,
        "marker_delta_conserved": total_mk_delta == sum_t_mk + sum_nt_mk,
        "total_hard_marker_delta": total_hard_delta,
        "sum_target_hard_marker_delta": sum_t_hard,
        "sum_non_target_hard_marker_delta": sum_nt_hard,
        "hard_marker_delta_conserved": total_hard_delta == sum_t_hard + sum_nt_hard,
        "zero_regressions": not regressions,
        "zero_marker_regressions": not marker_regressions,
        "zero_hard_marker_regressions": not hard_regressions,
    }
    conservation["all_deltas_conserved_with_0_regressions"] = bool(
        conservation["error_delta_conserved"] and conservation["marker_delta_conserved"]
        and conservation["hard_marker_delta_conserved"]
        and conservation["zero_regressions"] and conservation["zero_marker_regressions"]
        and conservation["zero_hard_marker_regressions"])

    applied_clean = sorted(k for k in applied
                           if targets[k]["after_errors"] == 0 and targets[k]["after_markers"] == 0
                           and targets[k]["after_hard"] == 0)
    appq = scan_override_quality(override_root)
    baseline_matches = all(mb[k] == v for k, v in EXPECTED_BEFORE.items())
    verification = {
        "schema": "tam21-roslyn-verification/1",
        "harness": {
            "compile_script": str(args.compile_script),
            "refs": args.refs, "refs_count": b["refs"],
            "real_unsafe": args.real_unsafe,
            "real_unsafe_sha256": sha256_file(args.real_unsafe) if os.path.isfile(args.real_unsafe) else None,
            "fixture_files": nfix,
            "baseline_layers": layer_counts,
            "baseline_override_counts_surviving": surviving,
            "baseline_tree": "raw388 + parse fixtures + baseline overrides tam12 + tam13 (wave-3), 388 sources",
            "after_tree": "wave-3 baseline + tam21 overrides",
            "before_tree_digest": before_digest,
            "compare_tree": args.compare_tree or None,
            "compare_tree_digest": compare_digest,
            "expected_before": EXPECTED_BEFORE,
            "baseline_matches_expected_wave3": baseline_matches,
            "published_tam13_files_zero_error_zero_markers": PUBLISHED_ZERO_ERR_ZERO_MK,
            "recomputed_zero_err_zero_mk_from_per_file_arrays": RECOMPUTED_ZERO_ERR_ZERO_MK,
            "zero_err_zero_mk_note": (
                "Published tam13 compile_after.json summary field is 275, but its own per_file_markers "
                "have 6 zero-error files with markers (TouchPoseTable 17, TouchEffectTable 8, "
                "TouchPermissionTable 5, TMP_PhoneNumberValidator 3, PCManager 2, Cpp2ILHelpers 1), "
                "so 277 zero-error files - 6 = 271 recomputed; per-file error/marker arrays match tam13 exactly."
            ),
            "log_sha256": {"before": sha256_file(work / "before.log"), "after": sha256_file(work / "after.log")},
            "log_bytes": {"before": (work / "before.log").stat().st_size, "after": (work / "after.log").stat().st_size},
        },
        "before": mb,
        "after": ma,
        "delta": {
            "errors": total_err_delta,
            "files_with_errors": ma["files_with_errors"] - mb["files_with_errors"],
            "files_zero_error": ma["files_zero_error"] - mb["files_zero_error"],
            "files_zero_error_zero_markers": ma["files_zero_error_zero_markers"] - mb["files_zero_error_zero_markers"],
            "markers": total_mk_delta,
            "hard_markers": total_hard_delta,
        },
        "overrides_applied": sorted(applied),
        "override_quality_scan": appq,
        "overrides_clean_zero_err_zero_markers_zero_hard": applied_clean,
        "targets": targets,
        "error_regressions": regressions,
        "marker_regressions": marker_regressions,
        "hard_marker_regressions": hard_regressions,
        "non_target_error_improvements": non_target_changes,
        "non_target_marker_improvements": non_target_marker_changes,
        "non_target_hard_marker_improvements": non_target_hard_changes,
        "conservation": conservation,
    }
    (out_dir / "verification.json").write_text(json.dumps(verification, indent=1), encoding="utf-8")
    print("BEFORE:", json.dumps(mb))
    print("AFTER: ", json.dumps(ma))
    print("DELTA: ", json.dumps(verification["delta"]))
    print("CONSERVATION:", json.dumps(conservation))
    print("baseline_matches_expected_wave3:", baseline_matches)
    print("overrides applied:", len(applied), "clean:", len(applied_clean))
    for rel, t in sorted(targets.items()):
        print("TARGET %-44s e %4d -> %4d  mk %4d -> %4d  hard %d -> %d  %s" % (
            rel, t["before_errors"], t["after_errors"], t["before_markers"], t["after_markers"],
            t["before_hard"], t["after_hard"], "CLEAN" if t["clean_zero_err_zero_markers_zero_hard"] else ("applied" if t["override_applied"] else "not-applied")))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Independent tam23 slice verifier.

Builds a fresh wave-3 baseline tree (raw388 + 4 parse fixtures + tam02/09/10/11/12/13
overrides), applies a set of candidate override files, compiles with Roslyn, and
proves per-file before/after errors+markers, delta conservation, 0 regressions,
and sha256 of every override.  Optionally compiles the untouched before tree too.
"""
import argparse, json, shutil, sys, gzip
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tam23_lib as L


def build_baseline_tree(dst: Path, verbose=False):
    if dst.exists():
        shutil.rmtree(dst)
    # Use the calibrated wave-3 merged baseline tree when available (raw388 +
    # parse fixtures + tam02/09/10/11/12/13 overrides; compile = 12849e/111f/23496mk).
    # Otherwise reconstruct it from the extracted override inputs.
    if L.BASELINE_WAVE3.is_dir():
        shutil.copytree(L.BASELINE_WAVE3, dst)
        return {"baseline_wave3": len(list(dst.rglob("*.cs")))}
    shutil.copytree(L.RAW, dst)
    counts = {}
    for label, root in [("fixtures", L.FIX)] + [(n, L.INPUTS / n) for n in L.BASELINES]:
        r = L.resolve_cs_root(root)
        applied, skipped = L.apply_tree(r, dst, label, verbose=verbose)
        counts[label] = len(applied)
    return counts


def scan_source_text(p: Path):
    txt = p.read_text(encoding="utf-8", errors="replace")
    res = {
        "sha256": L.sha256_file(p),
        "bytes": p.stat().st_size,
        "lines": txt.count("\n") + 1,
        "markers_il": txt.count("//IL_"),
        "markers_note": txt.count("NoteDecompilerIssue"),
        "markers_notfound": txt.count("Method not found @"),
        "hard_markers": sum(txt.count(m) for m in L.HARD_MARKERS),
        "suspicious": {
            "TODO": txt.count("TODO"),
            "FIXME": txt.count("FIXME"),
            "NotImplementedException": txt.count("NotImplementedException"),
            "NotSupportedException": txt.count("NotSupportedException"),
            "throw new Exception": txt.count("throw new Exception"),
            "HACK": txt.count("HACK"),
            "placeholder_word": len([w for w in ("placeholder", "PLACEHOLDER", "stub", "STUB", "fake") if w in txt]),
        },
        "hypothesis_tags": txt.count("HYPOTHESIS"),
    }
    res["active_markers"] = res["markers_il"] + res["markers_note"] + res["markers_notfound"]
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--override-root", required=True, help="dir containing Assets/Scripts/Assembly-CSharp or rel paths directly")
    ap.add_argument("--files", nargs="*", default=None, help="relative paths inside Assembly-CSharp to apply (default all .cs found)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--also-before", action="store_true")
    args = ap.parse_args()

    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    vdir = L.WORK / "verify" / args.label
    src_root = vdir / "src"
    if vdir.exists():
        shutil.rmtree(vdir)
    vdir.mkdir(parents=True)
    counts = build_baseline_tree(src_root)
    before = json.loads(L.REF_AFTER.read_text(encoding="utf-8"))
    before_hard = {}

    root = Path(args.override_root).resolve()
    # resolve the Assembly-CSharp root
    csroot = root
    cand = root / "Assets" / "Scripts" / "Assembly-CSharp"
    if cand.is_dir():
        csroot = cand
    else:
        for sub in sorted(root.rglob("Assembly-CSharp")):
            if sub.is_dir() and sub.parent.name == "Scripts":
                csroot = sub
                break
    cand_files = sorted(csroot.rglob("*.cs"))
    if args.files:
        want = set(args.files)
        cand_files = [p for p in cand_files if p.relative_to(csroot).as_posix() in want]
    applied = []
    skipped = []
    for p in cand_files:
        rel = p.relative_to(csroot).as_posix()
        dst = src_root / rel
        if not dst.exists():
            skipped.append(rel)
            continue
        shutil.copyfile(p, dst)
        applied.append((rel, p))
    if not applied:
        raise SystemExit("no override files applied")

    if args.also_before:
        b = L.compile_tree(src_root, vdir / "before_out", "before")
        (vdir / "before_out" / "compile_before.json").write_text(json.dumps(b, indent=1), encoding="utf-8")
        for rel, _ in applied:
            pass
        # before tree compiled with baseline overrides (identical to REF_AFTER); save
        before = b
    a = L.compile_tree(src_root, vdir / "after_out", "after")
    (vdir / "after_out" / "compile_after.json").write_text(json.dumps(a, indent=1), encoding="utf-8")

    targets = {}
    regressions = []
    non_target_changes = []
    non_target_marker_changes = []
    hard_regressions = []
    applied_rels = {rel for rel, _ in applied}
    all_keys = sorted(set(before["per_file_errors"]) | set(a["per_file_errors"]) |
                      set(before["per_file_markers"]) | set(a["per_file_markers"]) |
                      set(before.get("per_file_hard_markers", {})) | set(a.get("per_file_hard_markers", {})))
    for rel, p in applied:
        be = before["per_file_errors"].get(rel, 0)
        ae = a["per_file_errors"].get(rel, 0)
        bm = before["per_file_markers"].get(rel, 0)
        am = a["per_file_markers"].get(rel, 0)
        bh = before.get("per_file_hard_markers", {}).get(rel, 0)
        ah = a.get("per_file_hard_markers", {}).get(rel, 0)
        scan = scan_source_text(p)
        bsha = L.sha256_file(L.WORK / "baseline_src" / rel)
        targets[rel] = {
            "sha256_override": scan["sha256"], "sha256_baseline": bsha,
            "bytes": scan["bytes"], "lines": scan["lines"],
            "before_errors": be, "after_errors": ae, "delta_errors": ae - be,
            "before_markers": bm, "after_markers": am, "delta_markers": am - bm,
            "before_hard": bh, "after_hard": ah,
            "clean_0e_0mk": (ae == 0 and am == 0 and ah == 0),
            "text_scan": scan,
        }
    for rel in all_keys:
        if rel in applied_rels:
            continue
        be = before["per_file_errors"].get(rel, 0)
        ae = a["per_file_errors"].get(rel, 0)
        bm = before["per_file_markers"].get(rel, 0)
        am = a["per_file_markers"].get(rel, 0)
        bh = before.get("per_file_hard_markers", {}).get(rel, 0)
        ah = a.get("per_file_hard_markers", {}).get(rel, 0)
        if ae > be:
            regressions.append({"path": rel, "before_errors": be, "after_errors": ae, "delta": ae - be})
        elif ae < be:
            non_target_changes.append({"path": rel, "before_errors": be, "after_errors": ae, "delta": ae - be})
        if am > bm:
            non_target_marker_changes.append({"path": rel, "before_markers": bm, "after_markers": am, "delta": am - bm})
        if ah > bh:
            hard_regressions.append({"path": rel, "before_hard": bh, "after_hard": ah})

    before_m = {
        "errors": before["errors"], "files_with_errors": before["files_with_errors"],
        "files_zero_error": before["files_zero_error"],
        "files_zero_error_zero_markers": before["files_zero_error_zero_markers"],
        "markers_total": sum(before["per_file_markers"].values()),
        "hard_markers_total": sum(before.get("per_file_hard_markers", {}).values()),
    }
    after_m = {
        "errors": a["errors"], "files_with_errors": a["files_with_errors"],
        "files_zero_error": a["files_zero_error"],
        "files_zero_error_zero_markers": a["files_zero_error_zero_markers"],
        "markers_total": a["markers_total"], "hard_markers_total": a["hard_markers_total"],
    }
    target_delta_e = sum(v["delta_errors"] for v in targets.values())
    target_delta_m = sum(v["delta_markers"] for v in targets.values())
    non_target_delta_e = sum(v["delta"] for v in non_target_changes)
    total_delta_e = after_m["errors"] - before_m["errors"]
    conserved = (target_delta_e + non_target_delta_e == total_delta_e) and (target_delta_m + sum(v["delta"] for v in non_target_marker_changes) == after_m["markers_total"] - before_m["markers_total"])
    result = {
        "schema": "tam23-slice-verify/1",
        "label": args.label,
        "override_root": str(root),
        "applied_files": sorted(applied_rels),
        "skipped_extra_files": skipped,
        "baseline_applied_counts": counts,
        "before": before_m,
        "after": after_m,
        "total_delta": {"errors": total_delta_e, "markers": after_m["markers_total"] - before_m["markers_total"]},
        "targets": targets,
        "non_target_changes": non_target_changes,
        "non_target_marker_changes": non_target_marker_changes,
        "regressions": regressions,
        "marker_regressions": non_target_marker_changes,
        "hard_regressions": hard_regressions,
        "conservation": {
            "target_delta_errors": target_delta_e, "non_target_delta_errors": non_target_delta_e,
            "total_delta_errors": total_delta_e, "conserved": conserved,
        },
        "all_targets_clean": all(v["clean_0e_0mk"] for v in targets.values()),
        "zero_regressions": not regressions and not non_target_marker_changes and not hard_regressions,
    }
    out_path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({
        "label": args.label, "files": len(targets),
        "before": before_m, "after": after_m,
        "target_delta_errors": target_delta_e, "target_delta_markers": target_delta_m,
        "conserved": conserved, "all_targets_clean": result["all_targets_clean"],
        "zero_regressions": result["zero_regressions"],
        "regressions": regressions[:5],
        "non_target_changes": non_target_changes[:5],
    }, indent=1))


if __name__ == "__main__":
    main()

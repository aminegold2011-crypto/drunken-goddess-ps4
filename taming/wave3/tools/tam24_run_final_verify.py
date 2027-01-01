"""tam24 final verification: 74-file canonical wave-3 set.

1) single-file compile over baseline_wave3 for the 4 post-owner fixed overrides
   (the other 69 were already verified single-file in verify_lib.py)
2) merged compile of all 74 canonical overrides over baseline_wave3 with
   delta conservation, 0 regressions, hard-marker scan, tree diff proof
3) baseline + after error rankings
"""
import json, re, shutil, subprocess, sys, hashlib, time
from pathlib import Path

WORK = Path(r"C:\dgps4-a41\work\tam24")
BASE_SRC = Path(r"C:\taming\baseline_wave3")
COMPILE = Path(r"C:\taming\tools\compile_real.py")
OUT = WORK / "final_verify"
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")

def sha(b):
    return hashlib.sha256(b).hexdigest()

def normalize(js, src_name):
    fixed = {}
    for k, v in js.get("per_file_errors", {}).items():
        kk = k.replace("\\", "/")
        if kk.startswith(src_name + "/"):
            kk = kk[len(src_name) + 1:]
        elif "/" + src_name + "/" in kk:
            kk = kk.split("/" + src_name + "/", 1)[1]
        fixed[kk] = v
    js["per_file_errors"] = fixed
    fm = {}
    for k, v in js.get("per_file_markers", {}).items():
        kk = k.replace("\\", "/")
        if kk.startswith(src_name + "/"):
            kk = kk[len(src_name) + 1:]
        elif "/" + src_name + "/" in kk:
            kk = kk.split("/" + src_name + "/", 1)[1]
        fm[kk] = v
    js["per_file_markers"] = fm
    return js

def hard_scan(src):
    per = {}
    for p in sorted(Path(src).rglob("*.cs")):
        txt = p.read_text(encoding="utf-8", errors="replace")
        c = sum(txt.count(m) for m in HARD_MARKERS)
        if c:
            per[p.relative_to(src).as_posix()] = c
    return per

def compile_tree(src, log, js):
    cmd = [sys.executable, str(COMPILE), "--src", str(src), "--log", str(log), "--json", str(js)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if not Path(js).exists():
        raise RuntimeError("compile failed: %s %s" % (r.stdout, r.stderr))
    return normalize(json.loads(Path(js).read_text(encoding="utf-8")), Path(src).name)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    final = json.loads((WORK / "final_overrides.json").read_text(encoding="utf-8"))
    base = normalize(json.loads((WORK / "baseline_check.json").read_text(encoding="utf-8")), "baseline_check")
    be, bm = base["per_file_errors"], base["per_file_markers"]
    srcs = sorted(p.relative_to(BASE_SRC).as_posix() for p in BASE_SRC.rglob("*.cs"))
    assert len(srcs) == 388, len(srcs)
    assert all(k in srcs for k in be) and all(k in srcs for k in bm), "key outside 388"
    base_hard = hard_scan(BASE_SRC)
    assert sum(base_hard.values()) == 0
    base_true = sum(1 for k in srcs if be.get(k, 0) == 0 and bm.get(k, 0) == 0)

    # --- 1) single-file compile for the 4 post-owner fixed overrides
    single_fix = {}
    fixtree = OUT / "fix_single_tree"
    for rec in final:
        if not rec.get("post_owner_fix"):
            continue
        rel = rec["rel"]
        if fixtree.exists():
            shutil.rmtree(fixtree)
        shutil.copytree(BASE_SRC, fixtree)
        (fixtree / rel).write_bytes(Path(rec["canonical_path"]).read_bytes())
        tag = rel.replace("/", "__")
        d = compile_tree(fixtree, OUT / ("fix_single_%s.log" % tag), OUT / ("fix_single_%s.json" % tag))
        hd = hard_scan(fixtree)
        ae, am, ah = d["per_file_errors"].get(rel, 0), d["per_file_markers"].get(rel, 0), hd.get(rel, 0)
        reg_e = [k for k in srcs if k != rel and d["per_file_errors"].get(k, 0) > be.get(k, 0)]
        reg_m = [k for k in srcs if k != rel and d["per_file_markers"].get(k, 0) > bm.get(k, 0)]
        res = {
            "rel": rel, "task": rec["task"], "sha256": rec["sha256"], "bytes": rec["bytes"],
            "owner_override_sha256": rec["owner_override_sha256"],
            "before": {"errors": be.get(rel, 0), "markers": bm.get(rel, 0), "hard": 0},
            "after": {"errors": ae, "markers": am, "hard": ah},
            "delta": {"errors": ae - be.get(rel, 0), "markers": am - bm.get(rel, 0), "hard": ah},
            "tree_after": {"errors": d["errors"], "files_with_errors": d["files_with_errors"],
                           "markers_total": sum(d["per_file_markers"].values()), "hard_total": sum(hd.values())},
            "non_target_error_regressions": reg_e, "non_target_marker_regressions": reg_m,
            "clean_single": ae == 0 and am == 0 and ah == 0 and not reg_e and not reg_m and sum(hd.values()) == 0,
        }
        single_fix[rel] = res
        (OUT / ("fix_single_%s.result.json" % tag)).write_text(json.dumps(res, indent=1), encoding="utf-8")
        print("FIX SINGLE", rel, res["before"], "->", res["after"], "clean=", res["clean_single"], "reg=", reg_e, reg_m)
    (OUT / "fix_single_results.json").write_text(json.dumps(single_fix, indent=1), encoding="utf-8")

    # --- 2) merged tree compile
    mtree = OUT / "merged_tree"
    if mtree.exists():
        shutil.rmtree(mtree)
    shutil.copytree(BASE_SRC, mtree)
    for rec in final:
        dst = mtree / rec["rel"]
        assert dst.exists(), rec["rel"]
        data = Path(rec["canonical_path"]).read_bytes()
        assert sha(data) == rec["sha256"]
        dst.write_bytes(data)
    t0 = time.time()
    mjs = compile_tree(mtree, OUT / "merged.log", OUT / "compile_after_raw.json")
    msec = time.time() - t0
    mhard = hard_scan(mtree)
    (OUT / "compile_after.json").write_text(json.dumps(mjs, indent=1), encoding="utf-8")
    (OUT / "hard_markers.json").write_text(json.dumps(mhard, indent=1), encoding="utf-8")

    ae_map, am_map = mjs["per_file_errors"], mjs["per_file_markers"]
    assert all(k in srcs for k in ae_map) and all(k in srcs for k in am_map)
    # tree diff proof: exactly the 74 targets differ vs baseline_wave3
    changed = []
    for rel in srcs:
        a = (BASE_SRC / rel).read_bytes()
        b = (mtree / rel).read_bytes()
        if a != b:
            changed.append(rel)
    target_set = {r["rel"] for r in final}
    diff_ok = set(changed) == target_set and len(changed) == 74

    targets = {}
    reg_e, reg_m, reg_h, nt_imp = [], [], [], []
    for k in srcs:
        b_e, a_e = be.get(k, 0), ae_map.get(k, 0)
        b_m, a_m = bm.get(k, 0), am_map.get(k, 0)
        a_h = mhard.get(k, 0)
        if k in target_set:
            continue
        if a_e > b_e:
            reg_e.append({"path": k, "before": b_e, "after": a_e})
        elif a_e < b_e:
            nt_imp.append({"path": k, "kind": "errors", "before": b_e, "after": a_e})
        if a_m > b_m:
            reg_m.append({"path": k, "before": b_m, "after": a_m})
        elif a_m < b_m:
            nt_imp.append({"path": k, "kind": "markers", "before": b_m, "after": a_m})
        if a_h > 0:
            reg_h.append({"path": k, "before": 0, "after": a_h})

    for rec in final:
        k = rec["rel"]
        txt = (mtree / k).read_text(encoding="utf-8", errors="replace")
        hyps = sum(1 for ln in txt.splitlines() if "HYPOTHESIS" in ln)
        active = txt.count("//IL_") + txt.count("NoteDecompilerIssue") + txt.count("Method not found @")
        t = {
            "rel": k, "task": rec["task"], "canonical_source": rec["canonical_source"],
            "branch": rec["provenance"], "commit": rec["provenance_commit"], "path": rec["provenance_path"],
            "sha256": rec["sha256"], "bytes": rec["bytes"], "lines": len(txt.splitlines()),
            "before_errors": be.get(k, 0), "before_markers": bm.get(k, 0), "before_hard": 0,
            "after_errors": ae_map.get(k, 0), "after_markers": am_map.get(k, 0), "after_hard": mhard.get(k, 0),
            "delta_errors": ae_map.get(k, 0) - be.get(k, 0),
            "delta_markers": am_map.get(k, 0) - bm.get(k, 0),
            "delta_hard": mhard.get(k, 0),
            "hypothesis_lines": hyps, "active_markers_in_override": active,
            "post_owner_fix": rec.get("post_owner_fix"),
            "owner_override_sha256": rec.get("owner_override_sha256"),
            "clean": ae_map.get(k, 0) == 0 and am_map.get(k, 0) == 0 and mhard.get(k, 0) == 0 and active == 0,
        }
        targets[k] = t
    tlist = [targets[k] for k in sorted(targets)]
    sum_t_e = sum(t["delta_errors"] for t in tlist)
    sum_t_m = sum(t["delta_markers"] for t in tlist)
    nt_e = sum(x["before"] - x["after"] for x in nt_imp if x["kind"] == "errors")
    nt_m = sum(x["before"] - x["after"] for x in nt_imp if x["kind"] == "markers")
    total_e = mjs["errors"] - base["errors"]
    markers_total = sum(am_map.values())
    base_markers_total = sum(bm.values())
    total_m = markers_total - base_markers_total
    zero_err = sum(1 for k in srcs if ae_map.get(k, 0) == 0)
    zero_err_0mk = sum(1 for k in srcs if ae_map.get(k, 0) == 0 and am_map.get(k, 0) == 0)
    hard_total = sum(mhard.values())
    remaining = []
    for k in srcs:
        e, m = ae_map.get(k, 0), am_map.get(k, 0)
        if e > 0 or m > 0:
            remaining.append({
                "file": k, "errors": e, "markers": m,
                "baseline_errors": be.get(k, 0), "baseline_markers": bm.get(k, 0),
                "change_errors": e - be.get(k, 0), "change_markers": m - bm.get(k, 0),
                "marker_only_zero_error": e == 0 and m > 0,
            })
    remaining.sort(key=lambda r: (-r["errors"], -r["markers"], r["file"]))
    cons = {
        "total_error_delta": total_e, "sum_target_error_delta": sum_t_e,
        "non_target_error_improvement": nt_e, "error_delta_conserved": total_e == sum_t_e - nt_e,
        "total_marker_delta": total_m, "sum_target_marker_delta": sum_t_m,
        "non_target_marker_improvement": nt_m, "marker_delta_conserved": total_m == sum_t_m - nt_m,
        "zero_error_regressions": not reg_e, "zero_marker_regressions": not reg_m,
        "zero_hard_marker_regressions": not reg_h,
        "exactly_74_targets_changed": diff_ok,
    }
    cons["all_checks_pass"] = bool(
        cons["error_delta_conserved"] and cons["marker_delta_conserved"] and cons["zero_error_regressions"]
        and cons["zero_marker_regressions"] and cons["zero_hard_marker_regressions"]
        and cons["exactly_74_targets_changed"] and len(tlist) == 74
        and all(t["clean"] for t in tlist) and hard_total == 0
        and len(single_fix) == 5 and all(v["clean_single"] for v in single_fix.values()))
    ver = {
        "schema": "taming-wave3-verification/1",
        "task": "tam24",
        "tool": {"compile_real.py": str(COMPILE), "compile_real_sha256": sha(COMPILE.read_bytes())},
        "baseline_tree": {"path": str(BASE_SRC), "sources": 388, "refs": base["refs"]},
        "before": {
            "errors": base["errors"], "files_with_errors": base["files_with_errors"],
            "files_zero_error": len(srcs) - len(be), "files_zero_error_zero_markers_true": base_true,
            "files_zero_error_zero_markers_raw_metric": base["files_zero_error_zero_markers"],
            "files_with_markers": sum(1 for k in srcs if bm.get(k, 0) > 0),
            "markers_total": base_markers_total, "hard_markers_total": 0, "per_code": base["per_code"],
            "marker_only_zero_error_files": {k: bm.get(k, 0) for k in sorted(srcs) if be.get(k, 0) == 0 and bm.get(k, 0) > 0},
        },
        "after": {
            "errors": mjs["errors"], "files_with_errors": mjs["files_with_errors"],
            "files_zero_error": zero_err, "files_zero_error_zero_markers": zero_err_0mk,
            "files_zero_error_zero_markers_raw_metric": mjs["files_zero_error_zero_markers"],
            "files_with_markers": sum(1 for k in srcs if am_map.get(k, 0) > 0),
            "markers_total": markers_total, "hard_markers_total": hard_total, "per_code": mjs["per_code"],
            "marker_only_zero_error_files": {k: am_map.get(k, 0) for k in sorted(srcs) if ae_map.get(k, 0) == 0 and am_map.get(k, 0) > 0},
        },
        "delta": {
            "errors": total_e, "files_with_errors": mjs["files_with_errors"] - base["files_with_errors"],
            "files_zero_error": zero_err - (len(srcs) - len(be)),
            "files_zero_error_zero_markers": zero_err_0mk - base_true,
            "markers": total_m, "hard_markers": hard_total,
        },
        "overrides": {"count": 74, "clean": sum(1 for t in tlist if t["clean"]), "files": tlist,
                      "by_task": {t: sum(1 for x in tlist if x["task"] == t) for t in sorted({x["task"] for x in tlist})},
                      "helper_only": [x["rel"] for x in tlist if x["canonical_source"] == "helper"],
                      "post_owner_fixes": [x["rel"] for x in tlist if x["post_owner_fix"]],
                      "hypothesis_lines_total": sum(t["hypothesis_lines"] for t in tlist)},
        "single_file_fixed_checks": single_fix,
        "conservation": cons,
        "non_target_error_regressions": reg_e, "non_target_marker_regressions": reg_m,
        "non_target_hard_regressions": reg_h, "non_target_improvements": nt_imp,
        "remaining_count": len(remaining), "remaining": remaining,
        "compile_seconds": round(msec, 1),
    }
    (OUT / "verification.json").write_text(json.dumps(ver, indent=1), encoding="utf-8")

    # --- 3) rankings
    bl = [{"file": k, "errors": be.get(k, 0), "markers": bm.get(k, 0),
           "marker_only_zero_error": be.get(k, 0) == 0 and bm.get(k, 0) > 0} for k in srcs]
    bl.sort(key=lambda r: (-r["errors"], -r["markers"], r["file"]))
    (OUT / "baseline_ranking.json").write_text(json.dumps({
        "schema": "tam24-error-ranking/1", "tree": "baseline_wave3 (post-tam13)",
        "errors": base["errors"], "markers_total": base_markers_total, "files": bl,
        "top20": bl[:20],
    }, indent=1), encoding="utf-8")
    (OUT / "error_ranking.json").write_text(json.dumps({
        "schema": "tam24-error-ranking/1", "tree": "baseline_wave3 + 74 wave-3 overrides (canonical fixes)",
        "errors": mjs["errors"], "files_with_errors": mjs["files_with_errors"],
        "markers_total": markers_total, "remaining_files": len(remaining),
        "remaining": remaining, "top20": remaining[:20],
        "per_code_before": base["per_code"], "per_code_after": mjs["per_code"],
        "per_code_delta": {c: mjs["per_code"].get(c, 0) - base["per_code"].get(c, 0)
                           for c in sorted(set(mjs["per_code"]) | set(base["per_code"]))},
    }, indent=1), encoding="utf-8")

    print("MERGED AFTER:", mjs["errors"], "errors /", mjs["files_with_errors"], "files /",
          zero_err, "zero-err /", zero_err_0mk, "true zero+0 /", markers_total, "markers /", hard_total, "hard")
    print("DELTA:", total_e, "errors /", total_m, "markers")
    print("CONSERVATION:", json.dumps(cons, indent=1))
    print("CHANGED FILES == 74 targets:", diff_ok, "targets clean:", sum(1 for t in tlist if t["clean"]), "/ 74")
    print("NON-TARGET improvements:", nt_imp)
    print("REGRESSIONS:", reg_e, reg_m, reg_h)
    print("TOP REMAINING:")
    for r in remaining[:25]:
        print("  %-55s %4de %5dm %s" % (r["file"], r["errors"], r["markers"], "(marker-only)" if r["marker_only_zero_error"] else ""))
    print("REMAINING COUNT:", len(remaining))

if __name__ == "__main__":
    main()

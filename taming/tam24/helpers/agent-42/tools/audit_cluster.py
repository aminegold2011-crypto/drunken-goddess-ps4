#!/usr/bin/env python3
"""tam24 helper agent-42: independent cluster verification against wave-3 baseline.

Builds fresh before/after trees from C:\\taming\\baseline_wave3 (no owner baseline
JSON is trusted), compiles with the calibrated tam13 compile_real.py against
C:\\taming\\unityrefs\\refs2 + real Unsafe.dll, and reports per-target
before/after errors + active markers + hard markers, delta conservation,
non-target regressions, per-override sha256, isolation (single-file) compile,
and combined compile.

Usage:
  python audit_cluster.py --overrides <dir with Assets/Scripts/Assembly-CSharp> \
      --tag <name> --work <dir> --out <out.json> [--extra rel=file ...] [--skip-isolation]
"""
import argparse, collections, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

BASE = Path(r"C:\taming\baseline_wave3")
COMPILE = Path(r"C:\taming\compile_real.py")
HARD = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
ACTIVE = ("//IL_", "NoteDecompilerIssue", "Method not found @")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def norm(d, src_name):
    out = {}
    for k, v in d.items():
        k = k.replace("\\", "/")
        if k.startswith(src_name + "/"):
            k = k[len(src_name) + 1:]
        elif "/" + src_name + "/" in k:
            k = k.split("/" + src_name + "/", 1)[1]
        out[k] = v
    return out


def scan_markers(p):
    t = Path(p).read_text(encoding="utf-8", errors="replace")
    return (sum(t.count(m) for m in ACTIVE), sum(t.count(h) for h in HARD))


def compile_tree(src, tag, work):
    log = work / (tag + ".log")
    js = work / (tag + ".json")
    rsp = Path(str(log).replace(".log", ".rsp"))
    if js.exists():
        js.unlink()
    r = subprocess.run([sys.executable, str(COMPILE), "--src", str(src), "--log", str(log), "--json", str(js)],
                       capture_output=True, text=True)
    if not js.exists():
        raise SystemExit("compile failed for %s: rc=%s\n%s\n%s" % (tag, r.returncode, r.stdout, r.stderr))
    j = json.loads(js.read_text(encoding="utf-8"))
    sn = src.name
    j["per_file_errors"] = norm(j["per_file_errors"], sn)
    j["per_file_markers"] = norm(j["per_file_markers"], sn)
    # hard markers scan on the compiled tree
    hard = {}
    for p in sorted(src.rglob("*.cs")):
        c = sum(p.read_text(encoding="utf-8", errors="replace").count(h) for h in HARD)
        if c:
            hard[p.relative_to(src).as_posix()] = c
    j["per_file_hard_markers"] = hard
    j["hard_markers_total"] = sum(hard.values())
    # recompute intersection from normalized per-file maps
    fe, fm = j["per_file_errors"], j["per_file_markers"]
    j["zero_error_norm"] = sum(1 for k in fm if fe.get(k, 0) == 0)
    j["zero_err_zero_mk_norm"] = sum(1 for k in fm if fe.get(k, 0) == 0 and fm[k] == 0)
    j["markers_total_norm"] = sum(fm.values())
    j["_tag"] = tag
    return j


def metrics(j):
    return {
        "rc": j["rc"], "sources": j["sources"], "refs": j["refs"],
        "errors": j["errors"], "files_with_errors": j["files_with_errors"],
        "files_zero_error": j["files_zero_error"],
        "files_zero_error_zero_markers_reported": j["files_zero_error_zero_markers"],
        "files_zero_error_zero_markers_norm": j["zero_err_zero_mk_norm"],
        "zero_error_norm": j["zero_error_norm"],
        "markers_total": j["markers_total_norm"],
        "hard_markers_total": j["hard_markers_total"],
        "hard_marker_files": sorted(j["per_file_hard_markers"]),
    }


def make_tree(work, name, apply_list):
    """apply_list: list of (rel, src_file)"""
    dst = work / name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(BASE, dst)
    for rel, srcf in apply_list:
        d = dst / rel
        if not d.is_file():
            raise SystemExit("override target not in baseline: " + rel)
        shutil.copyfile(srcf, d)
    return dst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--overrides", required=True, help="root containing Assets/Scripts/Assembly-CSharp")
    ap.add_argument("--extra", action="append", default=[], help="rel=file additional override(s)")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--skip-isolation", action="store_true")
    ap.add_argument("--branch", default="")
    ap.add_argument("--commit", default="")
    args = ap.parse_args()
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    root = Path(args.overrides).resolve()
    csroot = root / "Assets" / "Scripts" / "Assembly-CSharp"
    if not csroot.is_dir():
        # maybe root already is Assembly-CSharp
        csroot = root if list(root.rglob("*.cs")) and (root / "Assets").exists() is False and root.name == "Assembly-CSharp" else root
    overrides = {}
    for p in sorted(csroot.rglob("*.cs")):
        rel = p.relative_to(csroot).as_posix()
        overrides[rel] = p
    for spec in args.extra:
        rel, f = spec.split("=", 1)
        rel = rel.replace("\\", "/")
        if rel in overrides:
            raise SystemExit("duplicate override rel: " + rel)
        overrides[rel] = Path(f).resolve()
    print("overrides:", len(overrides))

    # 1) fresh before compile
    t0 = time.time()
    btree = make_tree(work, "before_src", [])
    before = compile_tree(btree, "before", work)
    mb = metrics(before)
    print("BEFORE", json.dumps({k: mb[k] for k in ("sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers_norm", "markers_total", "hard_markers_total")}))

    be, bm, bh = before["per_file_errors"], before["per_file_markers"], before["per_file_hard_markers"]

    targets = {}
    for rel, srcf in overrides.items():
        bfile = BASE / rel
        if not bfile.is_file():
            raise SystemExit("target not in baseline: " + rel)
        act, hard = scan_markers(srcf)
        txt = srcf.read_text(encoding="utf-8", errors="replace")
        targets[rel] = {
            "path": rel,
            "override_file": str(srcf),
            "override_sha256": sha256(srcf),
            "override_bytes": srcf.stat().st_size,
            "override_lines": txt.count("\n") + 1,
            "baseline_file_sha256": sha256(bfile),
            "baseline_file_bytes": bfile.stat().st_size,
            "override_active_markers": act,
            "override_hard_markers": hard,
            "hypothesis_lines": sum(1 for ln in txt.splitlines() if "HYPOTHESIS" in ln),
            "il_loss_note_lines": sum(1 for ln in txt.splitlines() if ("IL-LOSS" in ln or "IL loss" in ln or "IL-loss" in ln)),
            "before_errors": be.get(rel, 0),
            "before_markers": bm.get(rel, 0),
            "before_hard": bh.get(rel, 0),
        }

    # 2) combined after compile (all overrides)
    atree = make_tree(work, "after_src", [(rel, p) for rel, p in overrides.items()])
    after = compile_tree(atree, "after", work)
    ma = metrics(after)
    print("AFTER ", json.dumps({k: ma[k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers_norm", "markers_total", "hard_markers_total")}))
    ae, am, ah = after["per_file_errors"], after["per_file_markers"], after["per_file_hard_markers"]

    tset = set(overrides)
    for rel, t in targets.items():
        t["after_errors"] = ae.get(rel, 0)
        t["after_markers"] = am.get(rel, 0)
        t["after_hard"] = ah.get(rel, 0)
        t["delta_errors"] = t["after_errors"] - t["before_errors"]
        t["delta_markers"] = t["after_markers"] - t["before_markers"]
        t["delta_hard"] = t["after_hard"] - t["before_hard"]
        t["clean"] = (t["after_errors"] == 0 and t["after_markers"] == 0 and t["after_hard"] == 0)
        t["clean_without_override_markers"] = t["clean"] and t["override_active_markers"] == 0 and t["override_hard_markers"] == 0

    keys = sorted(set(be) | set(ae) | set(bm) | set(am) | set(bh) | set(ah))
    reg_err, reg_mk, reg_hard, nt_imp_err, nt_imp_mk = [], [], [], [], []
    for k in keys:
        if k in tset:
            continue
        e0, e1 = be.get(k, 0), ae.get(k, 0)
        m0, m1 = bm.get(k, 0), am.get(k, 0)
        h0, h1 = bh.get(k, 0), ah.get(k, 0)
        if e1 > e0:
            reg_err.append({"path": k, "before": e0, "after": e1, "delta": e1 - e0})
        elif e1 < e0:
            nt_imp_err.append({"path": k, "before": e0, "after": e1, "delta": e1 - e0})
        if m1 > m0:
            reg_mk.append({"path": k, "before": m0, "after": m1, "delta": m1 - m0})
        elif m1 < m0:
            nt_imp_mk.append({"path": k, "before": m0, "after": m1, "delta": m1 - m0})
        if h1 > h0:
            reg_hard.append({"path": k, "before": h0, "after": h1, "delta": h1 - h0})

    sum_t_err = sum(t["delta_errors"] for t in targets.values())
    sum_t_mk = sum(t["delta_markers"] for t in targets.values())
    sum_t_hard = sum(t["delta_hard"] for t in targets.values())
    tot_err = ma["errors"] - mb["errors"]
    tot_mk = ma["markers_total"] - mb["markers_total"]
    tot_hard = ma["hard_markers_total"] - mb["hard_markers_total"]
    conservation = {
        "total_error_delta": tot_err, "sum_target_error_delta": sum_t_err,
        "sum_non_target_error_delta": sum(x["delta"] for x in nt_imp_err) + sum(x["delta"] for x in reg_err),
        "error_delta_conserved": tot_err == sum_t_err + sum(x["delta"] for x in nt_imp_err) + sum(x["delta"] for x in reg_err),
        "total_marker_delta": tot_mk, "sum_target_marker_delta": sum_t_mk,
        "marker_delta_conserved": tot_mk == sum_t_mk + sum(x["delta"] for x in nt_imp_mk) + sum(x["delta"] for x in reg_mk),
        "total_hard_marker_delta": tot_hard, "sum_target_hard_marker_delta": sum_t_hard,
        "hard_marker_delta_conserved": tot_hard == sum_t_hard + sum(x["delta"] for x in reg_hard),
        "zero_error_regressions_in_other_files": len(reg_err) == 0,
        "zero_marker_regressions_in_other_files": len(reg_mk) == 0,
        "zero_hard_marker_regressions": len(reg_hard) == 0,
    }
    conservation["all_conserved_with_zero_regressions"] = bool(
        conservation["error_delta_conserved"] and conservation["marker_delta_conserved"]
        and conservation["hard_marker_delta_conserved"]
        and conservation["zero_error_regressions_in_other_files"]
        and conservation["zero_marker_regressions_in_other_files"]
        and conservation["zero_hard_marker_regressions"])

    # 3) isolation compiles (baseline + single override)
    isolation = {}
    if not args.skip_isolation:
        for i, (rel, srcf) in enumerate(sorted(overrides.items()), 1):
            itree = make_tree(work, "iso_src", [(rel, srcf)])
            tag = "iso_" + re.sub(r"[^A-Za-z0-9]+", "_", rel)[-60:]
            ij = compile_tree(itree, tag, work)
            isolation[rel] = {
                "errors": ij["per_file_errors"].get(rel, 0),
                "markers": ij["per_file_markers"].get(rel, 0),
                "hard": ij["per_file_hard_markers"].get(rel, 0),
                "tree_errors": ij["errors"],
                "tree_marker_regressions_other_files": [
                    k for k in set(ij["per_file_errors"]) | set(ij["per_file_markers"])
                    if k != rel and (ij["per_file_errors"].get(k, 0) > be.get(k, 0) or ij["per_file_markers"].get(k, 0) > bm.get(k, 0))
                ],
            }
            isolation[rel]["isolated_clean"] = (isolation[rel]["errors"] == 0 and isolation[rel]["markers"] == 0 and isolation[rel]["hard"] == 0)
            print("ISO %-58s e=%3d mk=%3d hard=%d clean=%s" % (rel, isolation[rel]["errors"], isolation[rel]["markers"], isolation[rel]["hard"], isolation[rel]["isolated_clean"]))

    clean = sorted(k for k, t in targets.items() if t["clean"])
    not_clean = {k: {kk: t[kk] for kk in ("before_errors", "after_errors", "before_markers", "after_markers")} for k, t in targets.items() if not t["clean"]}
    iso_clean = sorted(k for k, v in isolation.items() if v["isolated_clean"])
    iso_not_clean = {k: {kk: v[kk] for kk in ("errors", "markers", "hard", "tree_errors")} for k, v in isolation.items() if not v["isolated_clean"]}
    out = {
        "schema": "tam24-agent42-cluster-audit/1",
        "tag": args.tag,
        "branch": args.branch,
        "commit": args.commit,
        "audited_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "harness": {
            "baseline": str(BASE), "baseline_sources": mb["sources"],
            "compile_script": str(COMPILE), "compile_script_sha256": sha256(COMPILE),
            "refs": "C:\\taming\\unityrefs\\refs2", "refs_count": mb["refs"],
            "real_unsafe_sha256": sha256(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll"),
            "active_marker_tokens": list(ACTIVE), "hard_marker_tokens": list(HARD),
        },
        "baseline_metrics": mb,
        "after_metrics": ma,
        "delta": {
            "errors": tot_err,
            "files_with_errors": ma["files_with_errors"] - mb["files_with_errors"],
            "files_zero_error": ma["files_zero_error"] - mb["files_zero_error"],
            "files_zero_error_zero_markers_norm": ma["files_zero_error_zero_markers_norm"] - mb["files_zero_error_zero_markers_norm"],
            "markers": tot_mk, "hard_markers": tot_hard,
        },
        "override_count": len(targets),
        "clean_targets": len(clean),
        "clean_target_list": clean,
        "not_clean_targets": not_clean,
        "all_overrides_have_zero_markers_and_hard": all(t["override_active_markers"] == 0 and t["override_hard_markers"] == 0 for t in targets.values()),
        "all_overrides_have_zero_own_markers": all(t["override_active_markers"] == 0 for t in targets.values()),
        "targets": targets,
        "error_regressions_in_other_files": reg_err,
        "marker_regressions_in_other_files": reg_mk,
        "hard_marker_regressions_in_other_files": reg_hard,
        "non_target_error_improvements": nt_imp_err,
        "non_target_marker_improvements": nt_imp_mk,
        "conservation": conservation,
        "isolation": isolation,
        "isolation_summary": {
            "checked": len(isolation),
            "isolated_clean": len(iso_clean),
            "isolated_not_clean": iso_not_clean,
        },
    }
    outp = Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("CLEAN %d/%d | iso clean %d/%d | conservation=%s | regressions e=%d mk=%d hard=%d | %.1fs" % (
        len(clean), len(targets), len(iso_clean), len(isolation),
        conservation["all_conserved_with_zero_regressions"],
        len(reg_err), len(reg_mk), len(reg_hard), time.time() - t0))
    if not_clean:
        print("NOT CLEAN:", json.dumps(not_clean))
    if iso_not_clean:
        print("ISO NOT CLEAN:", json.dumps(iso_not_clean))


if __name__ == "__main__":
    main()

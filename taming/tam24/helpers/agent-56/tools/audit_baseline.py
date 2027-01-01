#!/usr/bin/env python3
"""agent-56 tam24 helper: independent audit of the wave-3 BASELINE layers.

Audits:
  A. Fresh reconstruction (from canonical git branches) vs committed tam13 evidence:
     raw388 + parse_fixtures + tam02 + tam09 + tam10 + tam11 + tam12 candidate + tam13 overrides.
  B. tam13 26-override manifest (sha256/bytes/before-after/conservation/HYPOTHESIS/no-op).
  C. tam13 blockers.json counts vs fresh per-file maps.
  D. tam12 candidate manifest (447 payload + 6 deletions, 452 bundle entries).
  E. Layer composition: every one of the 388 baseline .cs files equals raw388 or the
     last override layer that supplies it.
  F. Summary-field bug reproduction: compile_real.py files_zero_error_zero_markers is
     cwd-dependent (249/275 claimed vs true 245/271).
"""
import hashlib, json, os, re, sys
from pathlib import Path

WORK = Path(r"C:\dgps4-a56\work\tam24_agent56")
T = Path(r"C:\taming")
TAM13_EV = Path(r"C:\dgps4-a56\work\wt_tam13\taming\tam13\evidence\roslyn")
RECON = WORK / "recon_evidence"
RW = WORK / "recon_work"
INP = WORK / "inputs"
OUT = WORK / "baseline_audit.json"

MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk_cs(root):
    return {p.relative_to(root).as_posix(): sha256_file(p) for p in sorted(Path(root).rglob("*.cs"))}


def hard_count(p):
    txt = Path(p).read_text(encoding="utf-8", errors="replace")
    return sum(txt.count(m) for m in HARD_MARKERS)


def acc(rel):
    return INP / rel / "taming" / "overrides" / "Assets" / "Scripts" / "Assembly-CSharp"


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def main():
    res = {"schema": "tam24-agent56-baseline-audit/1"}
    findings = []
    fb = load(RECON / "compile_before.json")
    fa = load(RECON / "compile_after.json")
    cb = load(TAM13_EV / "compile_before.json")
    ca = load(TAM13_EV / "compile_after.json")
    fv = load(RECON / "verification.json")
    cv = load(TAM13_EV / "verification.json")

    def truem(j):
        mk, pe = j["per_file_markers"], j["per_file_errors"]
        return {
            "errors": j["errors"], "files_with_errors": j["files_with_errors"],
            "files_zero_error": j["files_zero_error"],
            "files_zero_error_zero_markers_field": j["files_zero_error_zero_markers"],
            "files_zero_error_zero_markers_true": sum(1 for k in mk if pe.get(k, 0) == 0 and mk[k] == 0),
            "files_markers_zero": sum(1 for k in mk if mk[k] == 0),
            "markers_total": sum(mk.values()),
            "hard_markers_total": j.get("hard_markers_total", 0),
            "hard_marker_files": j.get("hard_marker_files", []),
            "rc": j["rc"], "sources": j["sources"], "refs": j["refs"],
        }

    mb, ma = truem(fb), truem(fa)
    cb_s, ca_s = truem(cb), truem(ca)
    res["summary"] = {"fresh_before": mb, "fresh_after": ma, "committed_before": cb_s, "committed_after": ca_s}
    res["per_file_maps_equal_committed"] = {
        "before_errors": fb["per_file_errors"] == cb["per_file_errors"],
        "before_markers": fb["per_file_markers"] == cb["per_file_markers"],
        "after_errors": fa["per_file_errors"] == ca["per_file_errors"],
        "after_markers": fa["per_file_markers"] == ca["per_file_markers"],
        "after_hard": fa["per_file_hard_markers"] == ca["per_file_hard_markers"],
        "before_hard": fb["per_file_hard_markers"] == cb["per_file_hard_markers"],
    }
    # files with errors>0 and markers==0 (why field != true)
    def errpos_mk0(j):
        pe, mk = j["per_file_errors"], j["per_file_markers"]
        return sorted(k for k in mk if mk[k] == 0 and pe.get(k, 0) > 0)
    res["errpos_markers0"] = {"before": errpos_mk0(fb), "after": errpos_mk0(fa)}
    res["zero_err_with_markers"] = {
        "before": {k: fb["per_file_markers"][k] for k in fb["per_file_markers"]
                   if fb["per_file_errors"].get(k, 0) == 0 and fb["per_file_markers"][k] > 0},
        "after": {k: fa["per_file_markers"][k] for k in fa["per_file_markers"]
                  if fa["per_file_errors"].get(k, 0) == 0 and fa["per_file_markers"][k] > 0},
    }
    if ca_s["files_zero_error_zero_markers_field"] != ca_s["files_zero_error_zero_markers_true"]:
        findings.append({
            "id": "F-BASE-01", "severity": "evidence-defect",
            "file": "taming/tam13/evidence/roslyn/compile_before.json + compile_after.json (and verification.json before/after/delta fields)",
            "claimed": {"before": cb_s["files_zero_error_zero_markers_field"], "after": ca_s["files_zero_error_zero_markers_field"]},
            "true": {"before": mb["files_zero_error_zero_markers_true"], "after": ma["files_zero_error_zero_markers_true"]},
            "root_cause": "taming/tam13/tools/compile_real.py computes files_zero_error_zero_markers from per_file_errors keys BEFORE normalization; when csc is invoked with --src inside the cwd it emits cwd-relative paths ('verify_work\\after_src\\...') while per_file_markers keys are src-relative posix, so per_file.get(k,0) is always 0 and the field degenerates to counting markers==0 files (275/249 instead of 271/245).",
            "impact": "delta (+26) unchanged; errors/files_with_errors/files_zero_error/markers unchanged; only the absolute zero-error+0-marker headline is +4 in both before/after committed JSONs.",
            "fix": "normalize per-file error keys (absolute or cwd-relative -> src-relative posix) before computing files_zero_error_zero_markers, or recompute the field from the normalized maps after compile_tree().",
        })

    # ---- B. after tree hash equality vs baseline_wave3
    after_hashes = walk_cs(RW / "after_src")
    base_hashes = walk_cs(T / "baseline_wave3")
    before_hashes = walk_cs(RW / "before_src")
    raw_hashes = walk_cs(T / "raw388")
    res["tree_hashes"] = {
        "after_sources": len(after_hashes), "baseline_wave3_sources": len(base_hashes),
        "same_rel_set": sorted(after_hashes) == sorted(base_hashes),
        "after_equals_baseline_wave3": after_hashes == base_hashes,
        "diff_files": sorted(k for k in set(after_hashes) | set(base_hashes) if after_hashes.get(k) != base_hashes.get(k)),
    }
    if after_hashes != base_hashes:
        findings.append({"id": "F-BASE-02", "severity": "mismatch",
                         "detail": "reconstructed tam13 after-tree differs from C:\\taming\\baseline_wave3",
                         "diff_files": res["tree_hashes"]["diff_files"][:20]})

    # ---- E. layer composition
    layers = [
        ("fixtures", T / "parse_fixtures"),
        ("tam02", acc("tam02")),
        ("tam09", acc("tam09")),
        ("tam10", acc("tam10")),
        ("tam11", acc("tam11")),
        ("tam12", INP / "tam12" / "taming" / "tam12" / "candidate" / "Assets" / "Scripts" / "Assembly-CSharp"),
        ("tam13", acc("tam13")),
    ]
    # tam12 candidate has taming-overrides/Assets/... layout
    if not (INP / "tam12" / "taming" / "tam12" / "candidate" / "Assets").exists():
        layers[5] = ("tam12", INP / "tam12" / "taming" / "tam12" / "candidate" / "taming-overrides" / "Assets" / "Scripts" / "Assembly-CSharp")
    def cs_root(root):
        for sub in (Path("Assets") / "Scripts" / "Assembly-CSharp",
                    Path("taming-overrides") / "Assets" / "Scripts" / "Assembly-CSharp",
                    Path("taming") / "overrides" / "Assets" / "Scripts" / "Assembly-CSharp"):
            if (root / sub).is_dir():
                return root / sub
        return root

    # verify_compile.py resolve_cs_root semantics: fixtures/extracted trees may nest under Assets/...
    layers = [(name, cs_root(root) if root.is_dir() else root) for name, root in layers]
    layer_maps = {}
    layer_stats = {}
    for name, root in layers:
        m = walk_cs(root) if root.is_dir() else {}
        layer_maps[name] = m
        extra = sorted(k for k in m if k not in raw_hashes)
        noop = sorted(k for k in m if k in raw_hashes and m[k] == raw_hashes[k])
        layer_stats[name] = {"root": str(root), "cs_files": len(m), "extra_not_in_raw388": extra,
                             "byte_identical_to_raw388": len(noop)}
    res["layers"] = layer_stats
    expected = {}
    last_writer = {}
    mismatches = []
    for rel, rh in raw_hashes.items():
        exp = rh
        writer = "raw388"
        for name, _ in layers:
            m = layer_maps[name]
            if rel in m:
                exp = m[rel]
                writer = name
        expected[rel] = exp
        last_writer[rel] = writer
        if after_hashes.get(rel) != exp:
            mismatches.append({"path": rel, "expected_writer": writer, "expected": exp, "actual": after_hashes.get(rel)})
    from collections import Counter
    res["composition"] = {
        "last_writer_counts": dict(Counter(last_writer.values())),
        "mismatches": mismatches,
        "expected_equals_before_tree": expected == before_hashes,
    }
    # collisions across layers (who overwrote whom)
    coll = {}
    seen = {}
    for name, _ in layers:
        for rel in layer_maps[name]:
            if rel in seen:
                coll.setdefault(rel, [seen[rel]]).append(name)
            seen[rel] = name
    res["composition"]["overridden_paths"] = {k: v for k, v in coll.items() if k in after_hashes}
    res["composition"]["collision_count"] = len(coll)

    # ---- B. tam13 manifest audit
    man = load(TAM13_EV / "manifest.json")
    ver = cv
    tam13_root = acc("tam13")
    tam13_audit = []
    all_ok = True
    for rec in man["overrides"]:
        rel = rec["path"]
        p = tam13_root / rel
        exists = p.is_file()
        sha = sha256_file(p) if exists else None
        bytes_ = p.stat().st_size if exists else None
        txt = p.read_text(encoding="utf-8", errors="replace") if exists else ""
        hyp = len(re.findall(r"HYPOTHESIS", txt))
        be, ae = fb["per_file_errors"].get(rel, 0), fa["per_file_errors"].get(rel, 0)
        bm, am = fb["per_file_markers"].get(rel, 0), fa["per_file_markers"].get(rel, 0)
        bh, ah = fb["per_file_hard_markers"].get(rel, 0), fa["per_file_hard_markers"].get(rel, 0)
        t = ver["targets"].get(rel)
        ok = {
            "exists": exists,
            "sha_matches_manifest": sha == rec.get("sha256"),
            "bytes_matches_manifest": bytes_ == rec.get("bytes"),
            "before_errors_match": be == rec.get("before_errors") and be == (t or {}).get("before_errors"),
            "after_errors_match": ae == rec.get("after_errors") and ae == (t or {}).get("after_errors"),
            "before_markers_match": bm == rec.get("before_markers") and bm == (t or {}).get("before_markers"),
            "after_markers_match": am == rec.get("after_markers") and am == (t or {}).get("after_markers"),
            "after_zero": ae == 0 and am == 0 and ah == 0,
            "differs_from_raw388": sha != raw_hashes.get(rel),
        }
        if not all(ok.values()):
            all_ok = False
            findings.append({"id": "F-TAM13-" + rel, "severity": "mismatch", "checks": ok, "manifest": rec})
        tam13_audit.append({
            "path": rel, "sha256": sha, "bytes": bytes_, "hypothesis_labels": hyp,
            "status": rec.get("status"), "contributor": rec.get("contributor"),
            "before_errors": be, "after_errors": ae, "before_markers": bm, "after_markers": am,
            "before_hard": bh, "after_hard": ah, "checks": ok,
        })
    res["tam13_overrides"] = {"count": len(man["overrides"]), "all_checks_pass": all_ok, "files": tam13_audit}

    # recompute delta conservation from fresh maps
    tam13_set = {r["path"] for r in man["overrides"]}
    t_be = sum(fb["per_file_errors"].get(k, 0) for k in tam13_set)
    t_ae = sum(fa["per_file_errors"].get(k, 0) for k in tam13_set)
    t_bm = sum(fb["per_file_markers"].get(k, 0) for k in tam13_set)
    t_am = sum(fa["per_file_markers"].get(k, 0) for k in tam13_set)
    t_bh = sum(fb["per_file_hard_markers"].get(k, 0) for k in tam13_set)
    t_ah = sum(fa["per_file_hard_markers"].get(k, 0) for k in tam13_set)
    nt_files = sorted((set(fb["per_file_errors"]) | set(fa["per_file_errors"]) | set(fb["per_file_markers"]) | set(fa["per_file_markers"])) - tam13_set)
    nt_e = sum(fa["per_file_errors"].get(k, 0) - fb["per_file_errors"].get(k, 0) for k in nt_files)
    nt_m = sum(fa["per_file_markers"].get(k, 0) - fb["per_file_markers"].get(k, 0) for k in nt_files)
    nt_h = sum(fa["per_file_hard_markers"].get(k, 0) - fb["per_file_hard_markers"].get(k, 0) for k in nt_files)
    reg = {"errors": [], "markers": [], "hard": []}
    for k in nt_files:
        if fa["per_file_errors"].get(k, 0) > fb["per_file_errors"].get(k, 0):
            reg["errors"].append(k)
        if fa["per_file_markers"].get(k, 0) > fb["per_file_markers"].get(k, 0):
            reg["markers"].append(k)
        if fa["per_file_hard_markers"].get(k, 0) > fb["per_file_hard_markers"].get(k, 0):
            reg["hard"].append(k)
    tot_e = fa["errors"] - fb["errors"]
    tot_m = ma["markers_total"] - mb["markers_total"]
    tot_h = ma["hard_markers_total"] - mb["hard_markers_total"]
    cons = {
        "total_error_delta": tot_e, "target_error_delta": t_ae - t_be, "non_target_error_delta": nt_e,
        "error_conserved": tot_e == (t_ae - t_be) + nt_e,
        "total_marker_delta": tot_m, "target_marker_delta": t_am - t_bm, "non_target_marker_delta": nt_m,
        "marker_conserved": tot_m == (t_am - t_bm) + nt_m,
        "total_hard_delta": tot_h, "target_hard_delta": t_ah - t_bh, "non_target_hard_delta": nt_h,
        "hard_conserved": tot_h == (t_ah - t_bh) + nt_h,
        "regressions": reg,
        "non_target_error_changes": {k: [fb["per_file_errors"].get(k, 0), fa["per_file_errors"].get(k, 0)] for k in nt_files
                                     if fa["per_file_errors"].get(k, 0) != fb["per_file_errors"].get(k, 0)},
        "non_target_marker_changes": {k: [fb["per_file_markers"].get(k, 0), fa["per_file_markers"].get(k, 0)] for k in nt_files
                                      if fa["per_file_markers"].get(k, 0) != fb["per_file_markers"].get(k, 0)},
    }
    cons["all_conserved_zero_regressions"] = bool(cons["error_conserved"] and cons["marker_conserved"] and cons["hard_conserved"]
                                                  and not reg["errors"] and not reg["markers"] and not reg["hard"])
    res["tam13_conservation_recomputed"] = cons

    # ---- C. blockers
    blk = load(TAM13_EV / "blockers.json")
    blk_checks = []
    for c in blk.get("priority_clusters", []):
        rel = c["path"]
        be, ae = fb["per_file_errors"].get(rel, 0), fa["per_file_errors"].get(rel, 0)
        bm, am = fb["per_file_markers"].get(rel, 0), fa["per_file_markers"].get(rel, 0)
        blk_checks.append({"path": rel, "claimed": [c["before_errors"], c["after_errors"], c["before_markers"], c["after_markers"]],
                           "fresh": [be, ae, bm, am],
                           "match": [be, ae, bm, am] == [c["before_errors"], c["after_errors"], c["before_markers"], c["after_markers"]],
                           "in_tam13_overrides": rel in tam13_set})
    res["tam13_blockers"] = {"keys": list(blk.keys()), "priority": blk_checks,
                             "all_match": all(x["match"] and not x["in_tam13_overrides"] for x in blk_checks)}
    if not res["tam13_blockers"]["all_match"]:
        findings.append({"id": "F-TAM13-BLK", "severity": "mismatch", "detail": blk_checks})

    # ---- D. tam12 candidate manifest audit
    cand = INP / "tam12" / "taming" / "tam12" / "candidate"
    cm = load(cand / "taming-overrides" / "manifest.json")
    bad = []
    by_action = {}
    for rec in cm["files"]:
        p = cand / "taming-overrides" / rec["path"]
        ok = p.is_file() and sha256_file(p) == rec["sha256"] and p.stat().st_size == rec["bytes"]
        if not ok:
            bad.append({"path": rec["path"], "exists": p.is_file()})
        by_action[rec.get("action")] = by_action.get(rec.get("action"), 0) + 1
    del_ok = []
    for d in cm.get("deletions", []):
        # deletions are paths of TMP stub shaders removed from the pristine project; must not be in candidate payload
        del_ok.append({"path": d, "present_in_payload": (cand / "taming-overrides" / d).exists()})
    bundle_entries = load(cand / "taming-overrides" / "manifest.json")  # same
    # verify full bundle manifest from tam12 evidence if present in git-extracted inputs? not extracted; skip
    res["tam12_candidate"] = {
        "manifest_schema": cm.get("schema"), "overlay_revision": cm.get("overlay_revision"),
        "export_run_id": cm.get("export_run_id"), "mdrg_base_commit": cm.get("mdrg_base_commit"),
        "payload_files": len(cm["files"]), "by_action": by_action,
        "summary_declared": cm.get("summary"), "mismatches": bad,
        "deletions": del_ok,
        "candidate_cs_in_assembly_csharp": len(layer_maps["tam12"]),
    }
    if bad:
        findings.append({"id": "F-TAM12-MAN", "severity": "mismatch", "mismatches": bad[:20]})

    res["findings"] = findings
    OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("wrote", OUT)
    print("summary fresh before:", mb)
    print("summary fresh after :", ma)
    print("committed field before/after:", cb_s["files_zero_error_zero_markers_field"], ca_s["files_zero_error_zero_markers_field"])
    print("per-file maps equal committed:", res["per_file_maps_equal_committed"])
    print("after == baseline_wave3:", res["tree_hashes"]["after_equals_baseline_wave3"], "diff", len(res["tree_hashes"]["diff_files"]))
    print("layers:", {k: (v["cs_files"], v["byte_identical_to_raw388"], len(v["extra_not_in_raw388"])) for k, v in layer_stats.items()})
    print("last_writer_counts:", res["composition"]["last_writer_counts"], "mismatches:", len(mismatches), "collisions:", len(coll))
    print("tam13 overrides all_checks_pass:", all_ok, "count", len(tam13_audit))
    print("tam13 conservation:", json.dumps(cons)[:600])
    print("tam13 blockers match:", res["tam13_blockers"]["all_match"], [(x["path"], x["match"]) for x in blk_checks])
    print("tam12 candidate:", res["tam12_candidate"]["payload_files"], by_action, "bad", len(bad), "summary", cm.get("summary"))
    print("findings:", [(f["id"], f.get("severity")) for f in findings])


if __name__ == "__main__":
    main()

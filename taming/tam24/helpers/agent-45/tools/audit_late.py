#!/usr/bin/env python3
"""tam24 helper agent-45: independent audit of late/helper-only wave-3 overrides
(RageReaction a42, OpeningIntro a55, OptionButtons a53), the M1Massage ctor fix
(a49/a42), and all-71 / all-73 / all-74 patched candidate compiles.

Usage: python audit_late.py [--only name1,name2]
Outputs evidence JSONs under work/tam24_m45/evidence.
"""
import argparse, collections, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

REPO = Path(r"C:\dgps4-a45\repo")
BASE = Path(r"C:\taming\baseline_wave3")
WORK = Path(r"C:\dgps4-a45\work\tam24_m45")
OUT = WORK / "evidence"
COMPILE = Path(r"C:\taming\tools\compile_real.py")
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")

OWNER_BRANCHES = [
    ("tam15", "origin/agent-49/tam15"),
    ("tam16", "origin/agent-52/tam16"),
    ("tam17", "origin/agent-58/tam17"),
    ("tam20", "origin/agent-59/tam20"),
    ("tam21", "origin/agent-60/tam21"),
    ("tam22", "origin/agent-57/tam22"),
    ("tam23", "origin/agent-56/tam23"),
]
LATE = {
    "RageReaction.cs": ("agent-42/help-tam20", "taming/tam20/overrides/Assets/Scripts/Assembly-CSharp/RageReaction.cs"),
    "WRMY/Opening/OpeningIntro.cs": ("agent-55/help-tam22", "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Opening/OpeningIntro.cs"),
    "OptionButtons.cs": ("agent-53/help-tam22", "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/OptionButtons.cs"),
}
M1_FIX = ("agent-49/help-tam24", "taming/tam24/helpers/agent-49/fixes/M1Massage.cs")
A43_REV = "origin/agent-43/help-tam24"
A43_CS_PREFIX = "taming/wave3/candidate/taming-overrides/Assets/Scripts/Assembly-CSharp/"


def git(args):
    r = subprocess.run(["git", "-C", str(REPO)] + args, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("git %s -> %s\n%s" % (" ".join(args), r.returncode, r.stderr.decode("utf-8", "replace")))
    return r.stdout


def blob(rev, path):
    return git(["cat-file", "blob", "%s:%s" % (rev, path)])


def sha256b(b):
    return hashlib.sha256(b).hexdigest()


def ls_cs(rev, prefix):
    out = git(["ls-tree", "-r", "--name-only", rev, "--", prefix]).decode("utf-8")
    return [l for l in out.splitlines() if l.endswith(".cs")]


def collect():
    owner = {}
    for name, rev in OWNER_BRANCHES:
        prefix = "taming/%s/overrides/Assets/Scripts/Assembly-CSharp/" % name
        for full in ls_cs(rev, prefix):
            rel = full[len(prefix):]
            owner[rel] = (rev, full)
    late = {}
    for rel, (rev, full) in LATE.items():
        late[rel] = ("origin/" + rev, full)
    return owner, late


def apply_files(dst, items):
    """items: list of (rel, bytes). Returns list of applied rels; warns on extra files."""
    applied, extra = [], []
    for rel, data in items:
        p = dst / rel
        if not p.exists():
            extra.append(rel)
            continue
        p.write_bytes(data)
        applied.append(rel)
    return applied, extra


def hard_markers(src):
    per_file, total = {}, 0
    for p in sorted(Path(src).rglob("*.cs")):
        txt = p.read_text(encoding="utf-8", errors="replace")
        c = sum(txt.count(m) for m in HARD_MARKERS)
        if c:
            per_file[p.relative_to(src).as_posix()] = c
            total += c
    return per_file, total


def compile_tree(name, src, rescan_hard=True):
    log = OUT / ("%s.log" % name)
    js = OUT / ("%s.json" % name)
    t0 = time.time()
    r = subprocess.run([sys.executable, str(COMPILE), "--src", str(src), "--log", str(log), "--json", str(js)],
                       capture_output=True, text=True, timeout=900)
    dt = time.time() - t0
    print("[%s] rc=%s %.1fs %s" % (name, r.returncode, dt, r.stdout.strip().splitlines()[0] if r.stdout.strip() else ""))
    if not js.exists():
        raise SystemExit("compile failed %s: %s\n%s" % (name, r.stdout, r.stderr))
    j = json.loads(js.read_text(encoding="utf-8"))
    if rescan_hard:
        pf, tot = hard_markers(src)
        j["per_file_hard_markers"] = pf
        j["hard_markers_total"] = tot
        js.write_text(json.dumps(j, indent=1), encoding="utf-8")
    j["compile_seconds"] = round(dt, 1)
    return j


def metrics(j):
    return {
        "rc": j["rc"], "sources": j["sources"], "refs": j["refs"],
        "errors": j["errors"], "files_with_errors": j["files_with_errors"],
        "files_zero_error": j["files_zero_error"],
        "files_zero_error_zero_markers": j["files_zero_error_zero_markers"],
        "markers_total": sum(j["per_file_markers"].values()),
        "hard_markers_total": j.get("hard_markers_total", 0),
        "per_code_top": dict(list(j["per_code"].items())[:12]),
    }


def compare(before, after, target_rels, source_of):
    mb, ma = metrics(before), metrics(after)
    all_keys = sorted(set(before["per_file_errors"]) | set(after["per_file_errors"]) |
                      set(before["per_file_markers"]) | set(after["per_file_markers"]) |
                      set(before.get("per_file_hard_markers", {})) | set(after.get("per_file_hard_markers", {})))
    targets, reg, mreg, hreg, nt, nmt, nht = {}, [], [], [], [], [], []
    for rel in all_keys:
        be, ae = before["per_file_errors"].get(rel, 0), after["per_file_errors"].get(rel, 0)
        bm, am = before["per_file_markers"].get(rel, 0), after["per_file_markers"].get(rel, 0)
        bh = before.get("per_file_hard_markers", {}).get(rel, 0)
        ah = after.get("per_file_hard_markers", {}).get(rel, 0)
        if rel in target_rels:
            targets[rel] = {"source": source_of.get(rel, ""), "before_errors": be, "after_errors": ae,
                            "before_markers": bm, "after_markers": am, "before_hard": bh, "after_hard": ah,
                            "delta_errors": ae - be, "delta_markers": am - bm, "delta_hard": ah - bh}
        else:
            if ae > be: reg.append({"path": rel, "before_errors": be, "after_errors": ae, "delta": ae - be})
            elif ae < be: nt.append({"path": rel, "before_errors": be, "after_errors": ae, "delta": ae - be})
            if am > bm: mreg.append({"path": rel, "before_markers": bm, "after_markers": am, "delta": am - bm})
            elif am < bm: nmt.append({"path": rel, "before_markers": bm, "after_markers": am, "delta": am - bm})
            if ah > bh: hreg.append({"path": rel, "before_hard": bh, "after_hard": ah, "delta": ah - bh})
            elif ah < bh: nht.append({"path": rel, "before_hard": bh, "after_hard": ah, "delta": ah - bh})
    te = sum(t["delta_errors"] for t in targets.values())
    tm = sum(t["delta_markers"] for t in targets.values())
    th = sum(t["delta_hard"] for t in targets.values())
    nte = sum(c["delta"] for c in nt); ntm = sum(c["delta"] for c in nmt); nth = sum(c["delta"] for c in nht)
    tot_e = ma["errors"] - mb["errors"]; tot_m = ma["markers_total"] - mb["markers_total"]
    tot_h = ma["hard_markers_total"] - mb["hard_markers_total"]
    cons = {
        "total_error_delta": tot_e, "sum_target_error_delta": te, "sum_non_target_error_delta": nte,
        "error_delta_conserved": tot_e == te + nte,
        "total_marker_delta": tot_m, "sum_target_marker_delta": tm, "sum_non_target_marker_delta": ntm,
        "marker_delta_conserved": tot_m == tm + ntm,
        "total_hard_marker_delta": tot_h, "sum_target_hard_marker_delta": th, "sum_non_target_hard_marker_delta": nth,
        "hard_marker_delta_conserved": tot_h == th + nth,
        "zero_regressions": not reg, "zero_marker_regressions": not mreg, "zero_hard_marker_regressions": not hreg,
    }
    cons["all_deltas_conserved_with_0_regressions"] = bool(
        cons["error_delta_conserved"] and cons["marker_delta_conserved"] and cons["hard_marker_delta_conserved"]
        and cons["zero_regressions"] and cons["zero_marker_regressions"] and cons["zero_hard_marker_regressions"])
    clean = sorted(k for k, t in targets.items() if t["after_errors"] == 0 and t["after_markers"] == 0 and t["after_hard"] == 0)
    return {
        "before": mb, "after": ma,
        "delta": {"errors": tot_e, "files_with_errors": ma["files_with_errors"] - mb["files_with_errors"],
                  "files_zero_error": ma["files_zero_error"] - mb["files_zero_error"],
                  "files_zero_error_zero_markers": ma["files_zero_error_zero_markers"] - mb["files_zero_error_zero_markers"],
                  "markers": tot_m, "hard_markers": tot_h},
        "applied_overrides": len(targets),
        "targets": targets,
        "targets_clean_zero_err_zero_markers_zero_hard": len(clean),
        "targets_clean_list": clean,
        "targets_with_remaining": {k: t for k, t in targets.items() if k not in clean},
        "error_regressions": reg, "marker_regressions": mreg, "hard_marker_regressions": hreg,
        "non_target_error_improvements": nt, "non_target_marker_improvements": nmt,
        "non_target_hard_marker_improvements": nht,
        "conservation": cons,
    }


def file_stats(blob_bytes, rel, ilspy_root=Path(r"C:\taming\ilspy_all")):
    txt = blob_bytes.decode("utf-8-sig", errors="replace")
    markers = sum(txt.count(m) for m in MARKERS)
    hard = sum(txt.count(m) for m in HARD_MARKERS)
    ip = ilspy_root / rel
    ilspy = {}
    if ip.exists():
        it = ip.read_text(encoding="utf-8", errors="replace")
        ilspy = {"exists": True, "lines": it.count("\n") + 1, "bytes": ip.stat().st_size,
                 "ilspy_method_sig_approx": len(re.findall(r"^\s*(?:public|private|protected|internal|static|virtual|override|sealed|async|new)[^;=]*\([^;]*\)\s*$", it, re.M))}
    else:
        ilspy = {"exists": False}
    return {
        "path": rel, "bytes": len(blob_bytes), "lines": len(txt.splitlines()),
        "sha256": sha256b(blob_bytes),
        "sha256_lf_normalized": sha256b(txt.replace("\r\n", "\n").encode("utf-8")),
        "crlf": b"\r\n" in blob_bytes, "markers": markers, "hard_markers": hard,
        "hypothesis_label_lines": sum(1 for l in txt.splitlines() if "HYPOTHESIS" in l),
        "not_supported_exceptions": txt.count("NotSupportedException"),
        "todo_fixme": len(re.findall(r"\b(TODO|FIXME|PLACEHOLDER)\b", txt)),
        "ilspy": ilspy,
        "has_throw_null": bool(re.search(r"throw\s+null", txt)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--skip-prep", action="store_true")
    args = ap.parse_args()
    only = set(x for x in args.only.split(",") if x)
    OUT.mkdir(parents=True, exist_ok=True)

    owner, late = collect()
    print("owner overrides:", len(owner), "late overrides:", len(late))
    owner_items = {rel: blob(rev, full) for rel, (rev, full) in owner.items()}
    late_items = {rel: blob(rev, full) for rel, (rev, full) in late.items()}
    m1_rev, m1_path = M1_FIX
    m1_fix = blob("origin/" + m1_rev, m1_path)
    m1_owner = owner_items["M1Massage.cs"]

    # a43 candidate Assembly-CSharp files
    a43_files = ls_cs(A43_REV, A43_CS_PREFIX.rstrip("/"))
    a43_items = {}
    for full in a43_files:
        rel = full[len(A43_CS_PREFIX):]
        a43_items[rel] = blob(A43_REV, full)
    print("a43 candidate Assembly-CSharp cs:", len(a43_items))

    # ---------- audit manifest (hashes/stats) ----------
    audit = {"owner_overrides": {}, "late_overrides": {}, "m1massage": {}}
    for rel, data in sorted(owner_items.items()):
        audit["owner_overrides"][rel] = file_stats(data, rel)
    for rel, data in sorted(late_items.items()):
        audit["late_overrides"][rel] = file_stats(data, rel)
    audit["m1massage"] = {
        "owner_blob": file_stats(m1_owner, "M1Massage.cs"),
        "a49_fix_blob": file_stats(m1_fix, "M1Massage.cs"),
        "digest": {
            "owner_sha256": sha256b(m1_owner), "fix_sha256": sha256b(m1_fix),
            "owner_has_ctor": b"public M1Massage()" in m1_owner,
            "owner_has_field_initializer": b"actions = new List<M1Action>()" in m1_owner or b"actions = new" in m1_owner,
            "fix_has_field_initializer": b"private readonly List<M1Action> actions = new List<M1Action>();" in m1_fix and b"private readonly bool[] undressPushed = new bool[2];" in m1_fix,
            "raw388_ctor_lines": [l.strip() for l in (Path(r"C:\taming\raw388\M1Massage.cs").read_text(encoding="utf-8", errors="replace").splitlines()[1945:1954])],
        },
    }
    (OUT / "late_audit_manifest.json").write_text(json.dumps(audit, indent=1), encoding="utf-8")
    lm = audit["late_overrides"]
    print("late files:", {k: (v["bytes"], v["errors_baseline"] if "errors_baseline" in v else v["sha256"][:12], "mk=%d" % v["markers"], "hyp=%d" % v["hypothesis_label_lines"], "crlf=%s" % v["crlf"]) for k, v in lm.items()})
    print("M1Massage owner ctor=%s fix_init=%s owner_sha=%s fix_sha=%s" % (
        audit["m1massage"]["digest"]["owner_has_ctor"], audit["m1massage"]["digest"]["fix_has_field_initializer"],
        audit["m1massage"]["digest"]["owner_sha256"][:16], audit["m1massage"]["digest"]["fix_sha256"][:16]))

    if args.skip_prep:
        return

    # ---------- build trees ----------
    def fresh(name, items):
        dst = WORK / "trees" / name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(BASE, dst)
        applied, extra = apply_files(dst, items)
        if extra:
            print("WARN extra (not in 388):", extra)
        return dst, applied

    all_late = list(late_items.items())
    m1_item = [("M1Massage.cs", m1_fix)]
    owner_list = list(owner_items.items())

    # sanity: paths exist in baseline
    missing = [rel for rel, _ in owner_list + all_late if not (BASE / rel).exists()]
    print("override rels missing from baseline_wave3:", missing)

    def run(name, items, target_rels, source_of):
        if only and name not in only:
            return None
        dst, applied = fresh(name, items)
        j = compile_tree(name, dst)
        res = compare(json.loads((OUT / "compile_before.json").read_text(encoding="utf-8")), j, set(target_rels), source_of)
        res["tree"] = str(dst)
        (OUT / ("verification_%s.json" % name)).write_text(json.dumps(res, indent=1), encoding="utf-8")
        c = res["conservation"]
        print("  -> %s: err %d->%d (delta %d), files %d->%d, zero+0mk %d->%d, mk %d->%d, hard %d, targets clean %d/%d, conserved=%s, regressions=%d" % (
            name, res["before"]["errors"], res["after"]["errors"], res["delta"]["errors"],
            res["before"]["files_with_errors"], res["after"]["files_with_errors"],
            res["before"]["files_zero_error_zero_markers"], res["after"]["files_zero_error_zero_markers"],
            res["before"]["markers_total"], res["after"]["markers_total"], res["after"]["hard_markers_total"],
            res["targets_clean_zero_err_zero_markers_zero_hard"], res["applied_overrides"],
            c["all_deltas_conserved_with_0_regressions"], len(res["error_regressions"]) + len(res["marker_regressions"])))
        return res

    # baseline compile
    if not only or "before" in only:
        bsrc, _ = fresh("before", [])
        jb = compile_tree("compile_before", bsrc)
        print("  -> before:", json.dumps(metrics(jb)))

    # solos
    src_map = {rel: "late:" + rev for rel, (rev, full) in [(r, ("origin/" + LATE[r][0], LATE[r][1])) for r in LATE]}
    src_map["RageReaction.cs"] = "agent-42/help-tam20"
    src_map["WRMY/Opening/OpeningIntro.cs"] = "agent-55/help-tam22"
    src_map["OptionButtons.cs"] = "agent-53/help-tam22"
    for rel, data in late_items.items():
        nm = "solo_" + rel.replace("/", "_").replace(".cs", "")
        run(nm, [(rel, data)], [rel], {rel: src_map[rel]})
    run("solo_M1Massage_fix", m1_item, ["M1Massage.cs"], {"M1Massage.cs": "agent-49/help-tam24 fix"})

    # all71 owner only
    src_owner = {rel: rev for rel, (rev, full) in owner.items()}
    run("all71_owner", owner_list, set(owner_items), src_owner)

    # all73 = owner71 + RageReaction + OpeningIntro + M1 fix (a49 cross-check)
    late2 = [(r, d) for r, d in all_late if r != "OptionButtons.cs"]
    all73 = owner_list + late2 + m1_item
    src73 = dict(src_owner); src73.update({r: src_map[r] for r in ("RageReaction.cs", "WRMY/Opening/OpeningIntro.cs")}); src73["M1Massage.cs"] = "agent-49/help-tam24 fix"
    run("all73_fixed", all73, set(owner_items) | set(r for r, _ in late2) | {"M1Massage.cs"}, src73)

    # all74 = owner71 + late3 + M1 fix
    all74 = owner_list + all_late + m1_item
    src74 = dict(src_owner); src74.update({r: src_map[r] for r in late_items}); src74["M1Massage.cs"] = "agent-49/help-tam24 fix"
    run("all74_fixed", all74, set(owner_items) | set(late_items) | {"M1Massage.cs"}, src74)

    # a43 candidate as-is + patched
    a43_list = list(a43_items.items())
    run("cand_a43_asis", a43_list, set(a43_items), {r: "agent-43/help-tam24 candidate" for r in a43_items})
    patched = [(r, (m1_fix if r == "M1Massage.cs" else d)) for r, d in a43_list]
    patched += [(r, d) for r, d in all_late if r not in a43_items]
    srcp = {r: "agent-43/help-tam24 candidate" for r in a43_items}
    srcp.update({r: src_map[r] for r in late_items}); srcp["M1Massage.cs"] = "agent-49/help-tam24 fix"
    run("cand_a43_patched", patched, set(a43_items) | set(late_items), srcp)


if __name__ == "__main__":
    main()

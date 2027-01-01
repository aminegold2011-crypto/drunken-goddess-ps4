#!/usr/bin/env python3
"""par01 / agent-5: static /app0 runtime input closure audit.

Compares the canonical PS4 PKG staging inventory (p93 package-report.json,
PKG c1d9a22a...) against the /app0 paths that the p95 candidate RuntimeEngine /
PS4 entry actually read, and against the repo source at the build pin
(5ad3c14a), p93 head (d8d0a25f) and p95 head (2c594d42).

Read-only. No original game payloads are copied; only hashes/counts are emitted.
Usage:
  python audit_input_closure.py --package-report <json> --bundle-v2 <dir> \
      --p95-worktree <dir> --p93-worktree <dir> --out <json>
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

STAGED_REPO_PREFIXES = ("analysis/", "data/")
STAGED_REPO_FILES = {
    "assets/manifest.json",
    "assets/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
}


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def git_out(repo, args):
    return subprocess.run(["git", "-C", repo] + args, capture_output=True, check=True).stdout


def tree_hashes(repo, rev):
    """Map path -> sha256(blob) plus raw blob for text-variant classification."""
    raw = git_out(repo, ["ls-tree", "-r", "-z", rev])
    path_oid = {}
    for ent in raw.split(b"\0"):
        if not ent:
            continue
        meta, path = ent.split(b"\t", 1)
        parts = meta.split()
        if parts[1] != b"blob":
            continue
        path_oid[path.decode("utf-8", "replace")] = parts[2].decode()
    oids = sorted(set(path_oid.values()))
    oid_blob = {}
    if oids:
        proc = subprocess.run(["git", "-C", repo, "cat-file", "--batch"],
                              input=("\n".join(oids) + "\n").encode(),
                              capture_output=True, check=True)
        data = proc.stdout
        pos = 0
        for oid in oids:
            nl = data.index(b"\n", pos)
            hdr = data[pos:nl].split()
            size = int(hdr[2])
            start = nl + 1
            oid_blob[oid] = data[start:start + size]
            pos = start + size + 1
    out = {}
    for p, oid in path_oid.items():
        out[p] = {"sha256": sha256_bytes(oid_blob[oid]), "blob": oid_blob[oid]}
    return out


def text_variants(blob):
    """Return dict of normalized sha256 variants for line-ending/BOM drift."""
    v = {"raw": sha256_bytes(blob)}
    if b"\r\n" in blob:
        v["crlf->lf"] = sha256_bytes(blob.replace(b"\r\n", b"\n"))
    else:
        v["lf->crlf"] = sha256_bytes(blob.replace(b"\n", b"\r\n"))
    if not blob.startswith(b"\xef\xbb\xbf"):
        v["add-bom"] = sha256_bytes(b"\xef\xbb\xbf" + blob)
    else:
        v["strip-bom"] = sha256_bytes(blob[3:])
        v["crlf->lf"] = sha256_bytes(blob.replace(b"\r\n", b"\n"))
    return v


def classify(staged_sha, entry):
    if entry is None:
        return "absent"
    if staged_sha == entry["sha256"]:
        return "match"
    for name, h in text_variants(entry["blob"]).items():
        if h == staged_sha and name != "raw":
            return "match:" + name
    return "diff"


def src_literal_scan(p95):
    """Collect string literals under analysis/ data/ assets/ movies/ in runtime src."""
    pat = re.compile(r'"((?:analysis|data|assets|movies)/[A-Za-z0-9_./-]+)"')
    roots = ["src/ps4_app", "src/bootslice", "src/gameplay", "src/ui", "src/runtime",
             "src/persistence", "src/input", "src/loc_ui", "src/story", "src/event_runtime",
             "src/audio", "src/assets", "src/render", "src/video", "src/save", "src/text"]
    hits = {}
    for root in roots:
        base = os.path.join(p95, root)
        for dp, _dn, fn in os.walk(base):
            for f in fn:
                if not f.endswith((".cpp", ".h", ".hpp")):
                    continue
                full = os.path.join(dp, f)
                rel = os.path.relpath(full, p95).replace("\\", "/")
                txt = open(full, encoding="utf-8", errors="ignore").read()
                for m in pat.finditer(txt):
                    hits.setdefault(m.group(1), set()).add(rel)
    return {k: sorted(v) for k, v in sorted(hits.items())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--package-report", required=True)
    ap.add_argument("--bundle-v2", required=True)
    ap.add_argument("--p95-worktree", required=True)
    ap.add_argument("--p93-worktree", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--build-source", default="5ad3c14a")
    ap.add_argument("--p95-head", default="2c594d42")
    ap.add_argument("--p93-head", default="d8d0a25f")
    ap.add_argument("--main-ref", default="eb38eb2")
    a = ap.parse_args()

    report = json.load(open(a.package_report, encoding="utf-8"))
    staging = report["staging"]
    files = staging["files"]
    by_path = {}
    for f in files:
        assert f["path"] not in by_path, "duplicate staged path " + f["path"]
        by_path[f["path"]] = f
    result = {"schema": "dgps4.par01.agent5.input-closure/1",
              "inputs": {"package_report": os.path.abspath(a.package_report),
                         "build_source": a.build_source, "p95_head": a.p95_head,
                         "p93_head": a.p93_head, "main_ref": a.main_ref}}
    # ---- 1. staging summary -------------------------------------------------
    kinds = {}
    topdirs = {}
    for f in files:
        kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
        d = f["path"].split("/")[0]
        topdirs[d] = topdirs.get(d, 0) + 1
    result["staging_summary"] = {
        "file_count": staging["file_count"], "records": len(files),
        "total_bytes": staging["total_bytes"], "kinds": kinds, "top_dirs": topdirs,
        "asset_file_count": staging["asset_file_count"],
        "asset_total_bytes": staging["asset_total_bytes"],
        "extra_asset_file_count": staging["extra_asset_file_count"],
        "extra_asset_total_bytes": staging["extra_asset_total_bytes"],
        "extra_file_count_expected": staging["extra_asset_file_count"] + staging["asset_file_count"] - 96,
        "metadata": report.get("metadata"),
        "app": report.get("app"),
    }

    # ---- 2. bundle_v2 manifest/lock cross-check ----------------------------
    bv2 = a.bundle_v2
    lock = json.load(open(os.path.join(bv2, "bundle_lock.json"), encoding="utf-8"))
    manifest_path = os.path.join(bv2, "manifest.json")
    manifest_bytes = open(manifest_path, "rb").read()
    manifest_sha = sha256_bytes(manifest_bytes)
    manifest = json.loads(manifest_bytes.decode("utf-8-sig"))
    staged_manifest = by_path.get("assets/manifest.json")
    result["bundle_v2"] = {
        "build_id": lock.get("build_id"), "complete": lock.get("complete"),
        "manifest_sha256_local": manifest_sha,
        "manifest_sha256_staged": staged_manifest["sha256"] if staged_manifest else None,
        "manifest_matches_staged": bool(staged_manifest and staged_manifest["sha256"] == manifest_sha),
        "manifest_asset_root": manifest.get("asset_root"),
        "manifest_packs": len(manifest.get("packs", [])),
        "manifest_entries": len(manifest.get("entries", [])),
        "lock_packs": len(lock.get("packs", [])), "lock_loose": len(lock.get("loose", [])),
    }
    pack_checks = []
    for p in lock["packs"]:
        sp = "assets/" + p["path"]
        st = by_path.get(sp)
        pack_checks.append({"path": sp, "expected_bytes": p["bytes"],
                            "expected_sha256": p["sha256"],
                            "staged": bool(st), "match": bool(
                                st and st["bytes"] == p["bytes"] and st["sha256"] == p["sha256"])})
    loose_checks = []
    for l in lock["loose"]:
        sp = "assets/" + l["path"]
        st = by_path.get(sp)
        loose_checks.append({"path": sp, "expected_bytes": l["bytes"],
                             "expected_sha256": l["sha256"],
                             "staged": bool(st), "match": bool(
                                 st and st["bytes"] == l["bytes"] and st["sha256"] == l["sha256"])})
    result["bundle_v2"]["pack_checks_total"] = len(pack_checks)
    result["bundle_v2"]["pack_checks_match"] = sum(1 for c in pack_checks if c["match"])
    result["bundle_v2"]["loose_checks_total"] = len(loose_checks)
    result["bundle_v2"]["loose_checks_match"] = sum(1 for c in loose_checks if c["match"])
    result["bundle_v2"]["pack_mismatches"] = [c for c in pack_checks if not c["match"]]
    result["bundle_v2"]["loose_mismatches"] = [c for c in loose_checks if not c["match"]]

    # ---- 3. runtime input closure -----------------------------------------
    p95 = a.p95_worktree
    expected = []  # (path, role, source_ref, extra_check)

    def add(path, role, ref):
        expected.append({"path": path, "role": role, "source": ref})

    # root /app0 reads in RuntimeEngine / boot slice / loc_ui / UI / audio / video
    root_reads = [
        ("analysis/fonts/font_atlas_manifest.json", "font atlas manifest (RuntimeEngine+LocUi)", "runtime_engine.cpp:345;loc_ui_runtime.h:140"),
        ("data/ui/font_manifest.json", "font stacks (RuntimeEngine+LocUi)", "runtime_engine.cpp:347;loc_ui_runtime.h:139"),
        ("data/ui/font_cmap_ranges.json", "font cmap ranges (LocUi boot slice)", "loc_ui_runtime.h:139"),
        ("analysis/fonts/font_atlas_coverage.json", "optional font coverage cross-check (LocUi boot slice)", "loc_ui_runtime.h:142,1042"),
        ("data/localization/index.json", "loc_ui language index (boot slice LocUiRuntime)", "loc_ui_runtime.h:136"),
        ("data/localization/localization.json", "loc_ui combined table + WidgetCatalog combined", "loc_ui_runtime.h:137;ui_catalog.cpp:286"),
        ("analysis/ui/runtime/ui_texture_index.json", "UI texture index (DgTextureLibrary)", "runtime_engine.cpp:366"),
        ("analysis/ui/runtime/p18_flow_bindings.json", "UI flow bindings", "runtime_engine.cpp:388"),
        ("analysis/ui/inputs/p44/ui_nav_rules.json", "UI navigation rules", "ui_flow_runtime.cpp:716-720"),
        ("analysis/ui/widget_inventory.json", "widget inventory (WidgetCatalog, warning-only)", "ui_catalog.cpp:277"),
        ("analysis/ui/layouts/index.json", "UI layout package index", "ui_catalog.cpp:320"),
        ("analysis/ui/layouts/screens.json", "UI layout screens map", "ui_catalog.cpp:352"),
        ("analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json", "UI text table for WidgetCatalog", "ui_catalog.cpp:281,431"),
        ("analysis/gameplay/extracted/text/DA_LocalizeTextData_System.json", "System text table for WidgetCatalog", "ui_catalog.cpp:281,431"),
        ("analysis/gameplay/story_bundle.json", "recovered story library", "runtime_engine.cpp:422"),
        ("data/audio/audio_cue_manifest.json", "audio cue manifest", "runtime_engine.cpp:491"),
        ("data/config/boot_config.json", "boot config (boot slice)", "boot_slice.cpp:58"),
        ("analysis/gameplay/blueprint_probe.json", "converted boot map/blueprint source", "boot_slice.cpp:59,264"),
        ("analysis/gameplay/extracted/event_scripts/title.json", "converted boot title event scripts", "boot_slice.cpp:60"),
        ("analysis/video/video_inventory.json", "boot logo media + title media metadata", "boot_slice.cpp:61"),
    ]
    for p, role, ref in root_reads:
        add(p, role, ref)
    boot_layouts = [
        "widgets/Bacchus/Art/UI/Boot/WB_Boot.json",
        "widgets/Bacchus/Art/UI/Boot/WB_LanguageSelect.json",
        "widgets/Bacchus/Art/UI/Title/WB_Title.json",
        "widgets/Bacchus/Art/UI/Logo/WB_Title_Logo.json",
        "widgets/Bacchus/Art/UI/Setting/WB_Setting.json",
    ]
    for rel in boot_layouts:
        add("analysis/ui/layouts/" + rel, "boot slice converted widget layout", "boot_slice.cpp:256-272")
    # movies manifests (first candidate wins in ps4_entry resolve_movies_manifest)
    add("movies/prepared_movies_manifest.json", "prepared movie manifest (candidate 1, selected)", "ps4_entry.cpp:179")
    add("assets/prepared_movies_manifest.json", "prepared movie manifest (candidate 2, redundant)", "ps4_entry.cpp:180")
    add("analysis/video/prepared_movies_manifest.json", "prepared movie manifest (candidate 4, redundant)", "ps4_entry.cpp:182")
    # shaders (kDefaultPs4ShaderDir)
    for sh in ["clear.frag.sb", "dg_2d.vert.sb", "dg_2d.frag.sb", "dg_scene3d.vert.sb",
               "dg_scene3d.frag.sb", "tri_static.vert.sb", "tri_static.frag.sb"]:
        add("assets/shaders/" + sh, "GNM shader stage", "ps4_gnm_device.h:30;ps4_gnm_backend.cpp:281-283")
    add("assets/manifest.json", "asset manifest (AssetRegistry::mount)", "runtime_engine.cpp:304-310;asset_registry.h:42")

    # layout widget_outputs from p95 index (if staged index sha == p95 index sha)
    idx_rel = "analysis/ui/layouts/index.json"
    idx_local = open(os.path.join(p95, idx_rel), "rb").read()
    idx_sha = sha256_bytes(idx_local)
    idx_doc = json.loads(idx_local.decode("utf-8-sig"))
    layout_files = []
    for pkg in idx_doc.get("packages", []):
        wo = pkg.get("widget_output")
        if wo:
            layout_files.append("analysis/ui/layouts/" + wo.lstrip("/"))
    result["layout_index"] = {
        "p95_index_sha256": idx_sha,
        "staged_index_sha256": by_path.get(idx_rel, {}).get("sha256"),
        "index_matches_staged": bool(by_path.get(idx_rel) and by_path[idx_rel]["sha256"] == idx_sha),
        "widget_outputs": len(layout_files),
        "staged_layout_jsons": sum(1 for p in by_path if p.startswith("analysis/ui/layouts/") and p.endswith(".json")),
    }
    for lf in layout_files:
        add(lf, "widget layout document (on-demand by screen; catalog index package)", "ui_catalog.cpp:330-350")

    # font atlas pages from p95 manifest
    am_local = open(os.path.join(p95, "analysis/fonts/font_atlas_manifest.json"), "rb").read()
    am_sha = sha256_bytes(am_local)
    am = json.loads(am_local.decode("utf-8-sig"))
    pages = am.get("pages", [])
    result["font_atlas"] = {
        "p95_manifest_sha256": am_sha,
        "staged_manifest_sha256": by_path.get("analysis/fonts/font_atlas_manifest.json", {}).get("sha256"),
        "manifest_matches_staged": bool(by_path.get("analysis/fonts/font_atlas_manifest.json") and
                                        by_path["analysis/fonts/font_atlas_manifest.json"]["sha256"] == am_sha),
        "page_count": am.get("page_count"), "pages_listed": len(pages),
    }
    page_ok = 0
    page_bad = []
    for pg in pages:
        p = "analysis/fonts/atlas/" + pg["file"]
        st = by_path.get(p)
        if st and st["bytes"] == pg["bytes"] and st["sha256"] == pg["sha256"]:
            page_ok += 1
        else:
            page_bad.append({"path": p, "expected_bytes": pg.get("bytes"),
                             "expected_sha256": pg.get("sha256"),
                             "staged": (st["bytes"], st["sha256"]) if st else None})
        add(p, "font atlas page .r8 (FontAtlasRuntime pages_dir)", "runtime_engine.cpp:350;font_atlas_runtime.cpp:239")
    result["font_atlas"]["pages_match_manifest"] = page_ok
    result["font_atlas"]["page_mismatches"] = page_bad

    # asset packs + loose payloads from lock (already verified against staged in section 2)
    for p in lock["packs"]:
        add("assets/" + p["path"], "dgpack asset pack (manifest) ", "bundle_v2/bundle_lock.json")
    for l in lock["loose"]:
        add("assets/" + l["path"], "loose asset payload (manifest entry)", "bundle_v2/bundle_lock.json")
    # runtime movie payloads resolved from prepared manifest output_relpath
    for i in range(85):
        add("movies/movie_%02d.mp4" % i, "runtime video payload (VideoService resolvePreparedMoviePath)", "video_catalog.cpp:377+;ps4_runtime_ports.cpp:420")
    # duplicate loose video in assets/video already added via lock.loose

    staged_set = set(by_path)
    missing = []
    expected_ok = 0
    closure_rows = []
    for e in expected:
        st = by_path.get(e["path"])
        if st is None:
            missing.append(e)
        else:
            expected_ok += 1
        closure_rows.append({"path": e["path"], "role": e["role"], "source": e["source"],
                             "staged": bool(st), "bytes": st["bytes"] if st else None,
                             "sha256": st["sha256"] if st else None})
    result["runtime_closure"] = {
        "expected_count": len(expected), "present_count": expected_ok,
        "missing_count": len(missing), "missing": missing,
        "unique_expected_paths": len({e["path"] for e in expected}),
        "rows": closure_rows,
    }
    expected_set = {e["path"] for e in expected}
    extras = sorted(staged_set - expected_set)
    extras_rows = []
    for p in extras:
        f = by_path[p]
        extras_rows.append({"path": p, "kind": f["kind"], "bytes": f["bytes"],
                            "sha256": f["sha256"]})
    result["unreferenced_staged"] = {
        "count": len(extras), "bytes": sum(r["bytes"] for r in extras_rows),
        "by_top_dir": {},
        "files": extras_rows,
    }
    for r in extras_rows:
        d = "/".join(r["path"].split("/")[:2]) if r["path"].startswith("analysis/ui/layouts/") else r["path"].split("/")[0]
        b = result["unreferenced_staged"]["by_top_dir"]
        b[d] = b.get(d, 0) + 1

    # ---- 4. duplicates by content hash ------------------------------------
    by_hash = {}
    for f in files:
        by_hash.setdefault(f["sha256"], []).append(f)
    dup_groups = []
    for sha, fl in by_hash.items():
        if len(fl) > 1:
            dup_groups.append({"sha256": sha, "count": len(fl), "bytes_each": fl[0]["bytes"],
                               "wasted_bytes": fl[0]["bytes"] * (len(fl) - 1),
                               "paths": sorted(x["path"] for x in fl)})
    dup_groups.sort(key=lambda g: -g["wasted_bytes"])
    result["duplicate_content_groups"] = {
        "group_count": len(dup_groups),
        "wasted_bytes": sum(g["wasted_bytes"] for g in dup_groups),
        "groups": dup_groups[:40],
    }

    # ---- 5. staged repo files vs git commits ------------------------------
    revs = {"build_source": a.build_source, "p95_head": a.p95_head,
            "p93_head": a.p93_head, "main_ref": a.main_ref}
    trees = {}
    for name, rev in revs.items():
        try:
            trees[name] = tree_hashes(a.p95_worktree, rev)
        except Exception as exc:  # rev missing in this clone
            trees[name] = None
            result.setdefault("rev_errors", {})[name] = str(exc)
    repo_staged = []
    for f in files:
        p = f["path"]
        if p.startswith(STAGED_REPO_PREFIXES) or p in STAGED_REPO_FILES:
            repo_staged.append(f)
    drift = []
    counts = {}
    for f in repo_staged:
        p = f["path"]
        row = {"path": p, "staged_bytes": f["bytes"], "staged_sha256": f["sha256"]}
        for name in revs:
            tree = trees.get(name)
            ent = tree.get(p) if tree is not None else None
            row[name] = classify(f["sha256"], ent)
        drift.append(row)
        for name in revs:
            key = name + ":" + row[name].split(":")[0]
            counts[key] = counts.get(key, 0) + 1
    result["repo_file_drift"] = {
        "staged_repo_file_count": len(repo_staged),
        "classification_counts": counts,
        "diff_vs_p95_head": [r["path"] for r in drift if r["p95_head"] == "diff"],
        "diff_vs_build_source": [r["path"] for r in drift if r["build_source"] == "diff"],
        "absent_vs_p95_head": [r["path"] for r in drift if r["p95_head"] == "absent"],
        "line_ending_only_vs_p95_head": [
            {"path": r["path"], "kind": r["p95_head"]} for r in drift
            if r["p95_head"].startswith("match:")],
        "rows": drift,
    }

    # ---- 6. src literal scan ----------------------------------------------
    result["src_literal_scan"] = src_literal_scan(p95)

    # ---- 7. staged loose data/** vs bundle_v2 manifest entries ------------
    man_entries = manifest.get("entries", [])
    man_by_path = {e["path"]: e for e in man_entries}
    data_rows = []
    data_mapped = data_match = 0
    for f in files:
        p = f["path"]
        if not p.startswith("data/"):
            continue
        rel = p[len("data/"):]
        stem = rel[:-5] if rel.endswith(".json") else rel
        cand = None
        for c in ["data/" + rel, "data/" + stem, rel, stem,
                  "gameplay/" + stem, "config/" + stem]:
            if c in man_by_path:
                cand = c
                break
        me = man_by_path.get(cand) if cand else None
        ok = bool(me and me.get("sha256") == f["sha256"] and
                  me.get("raw_size") == f["bytes"])
        data_mapped += 1 if me else 0
        data_match += 1 if ok else 0
        data_rows.append({"staged": p, "manifest_entry": cand,
                          "pack": me.get("pack") if me else None,
                          "storage": me.get("storage") if me else None,
                          "sha256_match": ok})
    result["data_loose_vs_manifest"] = {
        "staged_data_files": len(data_rows), "mapped": data_mapped,
        "sha256_match": data_match,
        "filesystem_only": [r["staged"] for r in data_rows if not r["sha256_match"]],
        "rows": data_rows,
    }

    # ---- 8. UI texture index entries vs bundle_v2 manifest ----------------
    ti_local = open(os.path.join(p95, "analysis/ui/runtime/ui_texture_index.json"), "rb").read()
    ti = json.loads(ti_local.decode("utf-8-sig"))
    by_pack_path = {(e.get("pack"), e["path"]): e for e in man_entries}
    ti_ok = 0
    ti_bad = []
    for k, e in ti.get("entries", {}).items():
        me = by_pack_path.get((e.get("pack"), e.get("pack_path")))
        if (me and me.get("sha256") == e.get("sha256") and
                me.get("raw_size", me.get("size")) == e.get("raw_size")):
            ti_ok += 1
        else:
            ti_bad.append({"key": k, "pack": e.get("pack"),
                           "pack_path": e.get("pack_path")})
    result["ui_texture_index_binding"] = {
        "staged_sha256": by_path.get("analysis/ui/runtime/ui_texture_index.json", {}).get("sha256"),
        "p95_sha256": sha256_bytes(ti_local),
        "entries": len(ti.get("entries", {})),
        "matched_in_bundle_v2_manifest": ti_ok,
        "mismatches": ti_bad,
        "summary": ti.get("summary"),
        "sources_recorded": ti.get("sources"),
    }

    # ---- 9. staged movies vs tracked prepared manifest --------------------
    man_path = os.path.join(p95, "analysis/video/prepared_movies_manifest.json")
    tracked_bytes = open(man_path, "rb").read()
    tracked = json.loads(tracked_bytes.decode("utf-8-sig"))
    v_mismatch = []
    v_match = 0
    v_sum_tracked = 0
    v_sum_staged = 0
    for v in tracked.get("videos", []):
        sp = "movies/" + v["output_relpath"].split("/")[-1]
        st = by_path.get(sp)
        v_sum_tracked += v["output"]["bytes"]
        if st:
            v_sum_staged += st["bytes"]
        if st and st["sha256"] == v["output"]["sha256"] and st["bytes"] == v["output"]["bytes"]:
            v_match += 1
        else:
            v_mismatch.append({"filename": v["filename"], "index": v["index"],
                               "tracked_action": v.get("action"),
                               "tracked_output_bytes": v["output"]["bytes"],
                               "tracked_output_sha256": v["output"]["sha256"],
                               "staged": sp,
                               "staged_bytes": st["bytes"] if st else None,
                               "staged_sha256": st["sha256"] if st else None})
    staged_manifest_sha = by_path.get("movies/prepared_movies_manifest.json", {}).get("sha256")
    result["movies_consistency"] = {
        "tracked_manifest_sha256": sha256_bytes(tracked_bytes),
        "tracked_manifest_bytes": len(tracked_bytes),
        "tracked_policy": tracked.get("policy"),
        "tracked_summary": tracked.get("summary"),
        "staged_manifest_sha256": staged_manifest_sha,
        "staged_manifest_bytes": by_path.get("movies/prepared_movies_manifest.json", {}).get("bytes"),
        "staged_manifest_copies": {
            p: by_path[p]["sha256"] for p in
            ("movies/prepared_movies_manifest.json", "assets/prepared_movies_manifest.json",
             "analysis/video/prepared_movies_manifest.json") if p in by_path},
        "staged_vs_tracked_match": v_match,
        "staged_vs_tracked_mismatch": len(v_mismatch),
        "mismatch_actions": {},
        "mismatch_includes_boot_critical": sorted(
            x["filename"] for x in v_mismatch if x["filename"] in
            ("T_PRERENDER_OP_EN.mp4", "T_PRERENDER_OP_JP.mp4",
             "T_PRERENDER_OP_SC.mp4", "T_PRERENDER_TITLE.mp4")),
        "tracked_output_bytes_sum": v_sum_tracked,
        "staged_movies_bytes_sum": v_sum_staged,
        "mismatches": v_mismatch,
    }
    for x in v_mismatch:
        act = x["tracked_action"]
        ma = result["movies_consistency"]["mismatch_actions"]
        ma[act] = ma.get(act, 0) + 1

    json.dump(result, open(a.out, "w", encoding="utf-8"), indent=1)
    # console summary
    print("staged files:", len(files), "kinds:", kinds)
    print("bundle_v2 manifest match:", result["bundle_v2"]["manifest_matches_staged"],
          "packs:", result["bundle_v2"]["pack_checks_match"], "/", result["bundle_v2"]["pack_checks_total"],
          "loose:", result["bundle_v2"]["loose_checks_match"], "/", result["bundle_v2"]["loose_checks_total"])
    print("runtime closure expected:", len(expected), "present:", expected_ok,
          "missing:", len(missing), "unique paths:", result["runtime_closure"]["unique_expected_paths"])
    print("unreferenced staged:", len(extras), "files", result["unreferenced_staged"]["bytes"], "bytes")
    print("font atlas pages match:", page_ok, "/", len(pages), "manifest_match:", result["font_atlas"]["manifest_matches_staged"])
    print("layout index match:", result["layout_index"]["index_matches_staged"],
          "widget_outputs:", len(layout_files), "staged_layout_jsons:", result["layout_index"]["staged_layout_jsons"])
    print("duplicate content groups:", len(dup_groups), "wasted bytes:", sum(g["wasted_bytes"] for g in dup_groups))
    print("repo staged files:", len(repo_staged), "drift counts:", {k: v for k, v in counts.items() if not k.endswith(":match")})
    print("data loose mapped:", data_mapped, "sha match:", data_match, "filesystem_only:", len(result["data_loose_vs_manifest"]["filesystem_only"]))
    print("ui_texture_index entries matched in bundle_v2 manifest:", ti_ok, "/", len(ti.get("entries", {})))
    print("staged movies vs tracked prepared manifest: match", v_match, "mismatch", len(v_mismatch),
          "actions", result["movies_consistency"]["mismatch_actions"],
          "staged manifest sha", str(staged_manifest_sha)[:16])
    for name in revs:
        if trees.get(name) is None:
            print("  rev missing:", name)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Build the canonical merged wave-3 candidate bundle + evidence in repo/taming/wave3/.

Base: tam12 candidate taming-overrides (agent-38/tam12 @ 83a54ad0, overlay rev 3)
+ tam13 26 clean overrides (agent-59/tam13 @ d25b476c)
+ 74 canonical wave-3 overrides (71 owner + 3 helper-only, with 5 post-owner fixes).
"""
import json, subprocess, hashlib, shutil, collections
from pathlib import Path

REPO = r"C:\dgps4-a41\repo"
WORK = Path(r"C:\dgps4-a41\work\tam24")
FV = WORK / "final_verify"
WAVE3 = Path(REPO) / "taming" / "wave3"
CAND = WAVE3 / "candidate"
OVL = CAND / "taming-overrides"
EV = WAVE3 / "evidence"
TOOLS = WAVE3 / "tools"

T12_REF = "origin/agent-38/tam12"
T12_TREE = "taming/tam12/candidate"
T13_REF = "origin/agent-59/tam13"
T13_TREE = "taming/overrides"

def git(*args, binary=False):
    p = subprocess.run(["git", "-C", REPO] + list(args), capture_output=True)
    if p.returncode != 0:
        raise SystemExit("git failed: %s\n%s" % (args, p.stderr.decode("utf-8", "replace")))
    return p.stdout if binary else p.stdout.decode("utf-8", "replace")

def sha(b):
    return hashlib.sha256(b).hexdigest()

def ls_files(ref, tree):
    out = git("ls-tree", "-r", "--name-only", ref, tree).splitlines()
    return [f for f in out if f]

def main():
    for d in (CAND, EV, TOOLS):
        if d.exists():
            shutil.rmtree(d)
    (OVL / "Assets").mkdir(parents=True)
    EV.mkdir(parents=True)
    TOOLS.mkdir(parents=True)

    # 1) tam12 candidate base payload (all 452 files: 450 taming-overrides + workflow + apply script)
    t12_files = ls_files(T12_REF, T12_TREE)
    t12_blobs = {}
    for f in t12_files:
        rel = f[len(T12_TREE) + 1:]
        data = git("show", "%s:%s" % (T12_REF, f), binary=True)
        t12_blobs[rel] = data
        dst = CAND / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
    # base overlay manifest / payload paths (Assets/, Packages/, ProjectSettings/)
    t12_manifest = json.loads(t12_blobs["taming-overrides/manifest.json"].decode("utf-8"))
    t12_payload = {f["path"]: f for f in t12_manifest["files"]}
    # verify manifest files match actual tam12 payload (excluding root README/manifest/deletions)
    t12_actual = {rel[len("taming-overrides/"):] for rel in t12_blobs
                  if rel.startswith("taming-overrides/") and rel.split("/")[1] in ("Assets", "Packages", "ProjectSettings")}
    assert t12_actual == set(t12_payload), (len(t12_actual), len(t12_payload))

    # 2) tam13 26 overrides
    t13_files = [f for f in ls_files(T13_REF, T13_TREE) if f.endswith(".cs")]
    assert len(t13_files) == 26, len(t13_files)
    t13_rel = {}
    for f in t13_files:
        rel = f[len(T13_TREE) + 1:]
        assert rel.startswith("Assets/Scripts/Assembly-CSharp/"), rel
        data = git("show", "%s:%s" % (T13_REF, f), binary=True)
        t13_rel[rel] = data
        dst = OVL / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)

    # 3) 74 final wave-3 overrides
    final = json.loads((WORK / "final_overrides.json").read_text(encoding="utf-8"))
    w3_rel = {}
    for rec in final:
        rel = "Assets/Scripts/Assembly-CSharp/" + rec["rel"]
        data = Path(rec["canonical_path"]).read_bytes()
        assert sha(data) == rec["sha256"]
        w3_rel[rel] = (data, rec)
        dst = OVL / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)

    # 4) rebuild manifest.json (overlay_revision 5)
    files = {}
    for p, e in t12_payload.items():
        files[p] = dict(e)
    for rel, data in t13_rel.items():
        old = files.get(rel)
        files[rel] = {"path": rel, "action": "replace", "bytes": len(data), "sha256": sha(data), "source": "tam13"}
    for rel, (data, rec) in w3_rel.items():
        files[rel] = {"path": rel, "action": "replace", "bytes": len(data), "sha256": sha(data), "source": rec["task"]}
    flist = [files[p] for p in sorted(files)]
    by_source = dict(sorted(collections.Counter(f["source"] for f in flist).items()))
    total_bytes = sum(f["bytes"] for f in flist)
    labels = dict(t12_manifest.get("labels", {}))
    for rel, (data, rec) in w3_rel.items():
        if t12_manifest.get("labels", {}).get(rel):
            labels[rel] = "tam12 label superseded by wave-3 %s clean override (sha256 %s)" % (rec["task"], sha(data))
    w3_branches = {}
    for rec in final:
        w3_branches.setdefault(rec["task"], []).append(rec)
    sources = dict(t12_manifest.get("sources", {}))
    sources["tam13"] = "agent-59/tam13 @ d25b476c (26 clean Assembly-CSharp overrides; integrated as overlay revision 4 on MDRG tam12/candidate @ 92e9bda107)"
    for task, recs in sorted(w3_branches.items()):
        brs = sorted({r["provenance"] for r in recs})
        sources[task] = "%s (%d overrides: %s)" % (", ".join(br.replace("origin/", "") for br in brs), len(recs),
                                                  ", ".join(r["rel"] for r in recs if r["canonical_source"] == "helper" or r.get("post_owner_fix")) or "owner branch blobs")
    sources["tam24-post-owner-fixes"] = (
        "5 helper fidelity fixes applied on top of owner branches: M1Massage.cs (agent-49 @ 3e88496d, restore .ctor field initializers), "
        "LockerLobbyReturn.cs + ArinStandingLook.cs + BraPeekSlider.cs (agent-46 @ 8a9ca5df round3 saved-local/Child fixes), "
        "WRMY/Lobby/OpeningStageScript.cs (agent-50/help-tam17 @ a8ded440, 5 raw-IL-confirmed defects, confirmed by agent-55 + agent-46)")
    sources["wave3-helper-only"] = (
        "RageReaction.cs (agent-42/help-tam20 @ 825f78e8), WRMY/Opening/OpeningIntro.cs (agent-55/help-tam22 @ acbc15d7), "
        "OptionButtons.cs (agent-53/help-tam22 @ e1f74b7a)")
    new_manifest = {
        "schema": "taming-override-manifest/1",
        "task": "tam24-wave3",
        "export_run_id": t12_manifest.get("export_run_id", 52770793666),
        "mdrg_base_commit": t12_manifest.get("mdrg_base_commit", "4fcdb108046176bd626e7ed0981ce727f546e13f"),
        "overlay_revision": 5,
        "generated_by": "taming/wave3/tools/build_candidate.py (tam24 owner agent-41)",
        "sources": sources,
        "summary": {
            "files": len(flist), "bytes": total_bytes,
            "add": sum(1 for f in flist if f["action"] == "add"),
            "replace": sum(1 for f in flist if f["action"] == "replace"),
            "deletions": len(t12_manifest.get("deletions", [])),
            "by_source": by_source,
        },
        "deletions": t12_manifest.get("deletions", []),
        "files": flist,
        "replacements": t12_manifest.get("replacements", []),
        "labels": labels,
    }
    (OVL / "manifest.json").write_text(json.dumps(new_manifest, indent=1) + "\n", encoding="utf-8")
    (OVL / "deletions.json").write_text(json.dumps({"delete": t12_manifest.get("deletions", [])}, indent=1) + "\n", encoding="utf-8")
    (OVL / "README.md").write_text(
        "# Taming wave-3 merged repair overlay (overlay revision 5)\n\n"
        "Text-only merged overlay for export run `52770793666` (MDRG base `4fcdb10`),\n"
        "built by tam24 owner agent-41 from independently verified wave-3 deliverables.\n\n"
        "## Contents (%d files, %d bytes)\n\n"
        "- Base: tam12 candidate overlay (447 files, overlay rev 3; `agent-38/tam12 @ 83a54ad0`) minus 1 superseded label,\n"
        "  plus root `deletions.json` (6 TMP stub shader paths).\n"
        "- tam13 26 clean Assembly-CSharp overrides (`agent-59/tam13 @ d25b476c`).\n"
        "- 74 wave-3 clean Assembly-CSharp overrides: tam15 (3), tam16 (1), tam17 (2), tam20 (7 incl. helper RageReaction.cs),\n"
        "  tam21 (2), tam22 (26 incl. helpers OpeningIntro.cs + OptionButtons.cs), tam23 (33). Every wave-3 file compiles 0 errors / 0 active\n"
        "  markers / 0 hard markers; all 74 are clean in the merged 388-source Roslyn tree.\n"
        "- 5 post-owner helper fidelity fixes are included on top of owner branches (see manifest sources and\n"
        "  `../evidence/verification.json`): M1Massage.cs ctor initializers, LockerLobbyReturn.cs saved locals,\n"
        "  ArinStandingLook.cs Child deref/ref cache, BraPeekSlider.cs annotation fixes, OpeningStageScript.cs 5 raw-IL fixes.\n"
        "- No MDRG main push; apply via `candidate/scripts/taming/apply_taming_overlay.py taming-overrides <UnityProject>`.\n"
        "- README.md / manifest.json / deletions.json are ignored by the runner (root metadata).\n\n"
        "## Full evidence\n\n"
        "See `../evidence/README.md`, `../evidence/verification.json` and `reports/taming/tam24.md`.\n"
        % (len(flist), total_bytes), encoding="utf-8")

    # 5) evidence JSONs
    base_raw = json.loads((WORK / "baseline_check.json").read_text(encoding="utf-8"))
    base_norm = json.loads((FV / "compile_before.json").read_text(encoding="utf-8")) if (FV / "compile_before.json").exists() else None
    # normalized baseline compile JSON
    def normalize(js, src_name):
        fixed = {}
        for k, v in js.get("per_file_errors", {}).items():
            kk = k.replace("\\", "/")
            if kk.startswith(src_name + "/"): kk = kk[len(src_name) + 1:]
            elif "/" + src_name + "/" in kk: kk = kk.split("/" + src_name + "/", 1)[1]
            fixed[kk] = v
        js["per_file_errors"] = fixed
        fm = {}
        for k, v in js.get("per_file_markers", {}).items():
            kk = k.replace("\\", "/")
            if kk.startswith(src_name + "/"): kk = kk[len(src_name) + 1:]
            elif "/" + src_name + "/" in kk: kk = kk.split("/" + src_name + "/", 1)[1]
            fm[kk] = v
        js["per_file_markers"] = fm
        return js
    before = normalize(base_raw, "baseline_check")
    after = json.loads((FV / "compile_after.json").read_text(encoding="utf-8"))
    (EV / "compile_before.json").write_text(json.dumps(before, indent=1), encoding="utf-8")
    (EV / "compile_after.json").write_text(json.dumps(after, indent=1), encoding="utf-8")
    ver = json.loads((FV / "verification.json").read_text(encoding="utf-8"))
    (EV / "verification.json").write_text(json.dumps(ver, indent=1), encoding="utf-8")
    (EV / "override_audit.json").write_text(json.dumps({
        "schema": "tam24-override-audit/1", "count": 74,
        "source": "baseline_wave3 + single canonical wave-3 override each (merged-tree audit)",
        "overrides": ver["overrides"]["files"],
    }, indent=1), encoding="utf-8")
    (EV / "baseline_ranking.json").write_text((FV / "baseline_ranking.json").read_text(encoding="utf-8"), encoding="utf-8")
    (EV / "error_ranking.json").write_text((FV / "error_ranking.json").read_text(encoding="utf-8"), encoding="utf-8")

    # candidate file manifest (all committed candidate files)
    cm = []
    for p in sorted(CAND.rglob("*")):
        if p.is_file():
            b = p.read_bytes()
            cm.append({"path": p.relative_to(CAND).as_posix(), "bytes": len(b), "sha256": sha(b)})
    (EV / "candidate_manifest.json").write_text(json.dumps({
        "schema": "tam24-candidate-manifest/1",
        "candidate_root": "taming/wave3/candidate",
        "total_files": len(cm), "total_bytes": sum(x["bytes"] for x in cm),
        "overlay_revision": 5,
        "overlay_payload": {
            "files": len(flist), "bytes": total_bytes,
            "add": new_manifest["summary"]["add"], "replace": new_manifest["summary"]["replace"],
            "deletions": new_manifest["summary"]["deletions"],
            "by_source": by_source,
            "sha256_of_manifest": sha((OVL / "manifest.json").read_bytes()),
        },
        "files": cm,
    }, indent=1), encoding="utf-8")

    # pushlist vs tam12 candidate base (83a54ad0) AND vs MDRG tam12/candidate @ 92e9bda107 (rev4 = tam12 + tam13)
    base_t12_manifest = {f["path"]: f for f in t12_payload.values()}
    changed_vs_t12 = []
    all_payload_paths = sorted(set(base_t12_manifest) | set(files))
    for p in all_payload_paths:
        old = base_t12_manifest.get(p)
        new = files.get(p)
        if old is None:
            changed_vs_t12.append({"path": p, "action": "added", "old_sha256": None, "new_sha256": new["sha256"],
                                   "bytes": new["bytes"], "source_task": new["source"]})
        elif new is None:
            changed_vs_t12.append({"path": p, "action": "removed", "old_sha256": old["sha256"], "new_sha256": None,
                                   "bytes": 0, "source_task": None})
        elif old["sha256"] != new["sha256"]:
            changed_vs_t12.append({"path": p, "action": "modified", "old_sha256": old["sha256"], "new_sha256": new["sha256"],
                                   "bytes": new["bytes"], "source_task": new["source"]})
    # vs MDRG rev4: tam12 payload + tam13 26 overrides (two tam13 paths overlap tam12 payload -> replaced)
    rev4 = {p: e["sha256"] for p, e in base_t12_manifest.items()}
    for rel, data in t13_rel.items():
        rev4[rel] = sha(data)
    changed_vs_rev4 = []
    for p in sorted(set(rev4) | set(files)):
        oldh = rev4.get(p)
        new = files.get(p)
        if oldh is None and new is not None:
            changed_vs_rev4.append({"path": p, "action": "added", "old_sha256": None, "new_sha256": new["sha256"], "bytes": new["bytes"], "source_task": new["source"]})
        elif oldh is not None and new is None:
            changed_vs_rev4.append({"path": p, "action": "removed", "old_sha256": oldh, "new_sha256": None, "bytes": 0, "source_task": None})
        elif new is not None and oldh != new["sha256"]:
            changed_vs_rev4.append({"path": p, "action": "modified", "old_sha256": oldh, "new_sha256": new["sha256"], "bytes": new["bytes"], "source_task": new["source"]})
    pushlist = {
        "schema": "tam24-pushlist/1",
        "mdrg_repo": "aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS",
        "mdrg_branch": "tam12/candidate",
        "mdrg_current_commit": "92e9bda107fe740ba9b27ee81cfd00bd13640d3f",
        "mdrg_current_overlay_revision": 4,
        "candidate_overlay_revision": 5,
        "base_tam12_candidate": {"branch": "agent-38/tam12", "commit": git("rev-parse", T12_REF).strip(),
                                 "overlay_revision": 3, "payload_files": len(base_t12_manifest)},
        "vs_tam12_base": {
            "summary": {"changed": len(changed_vs_t12),
                        "added": sum(1 for x in changed_vs_t12 if x["action"] == "added"),
                        "modified": sum(1 for x in changed_vs_t12 if x["action"] == "modified"),
                        "removed": sum(1 for x in changed_vs_t12 if x["action"] == "removed"),
                        "by_source_task": dict(sorted(collections.Counter(x["source_task"] for x in changed_vs_t12).items()))},
            "files": changed_vs_t12,
        },
        "vs_mdgr_rev4_92e9bda107": {
            "note": "MDRG tam12/candidate @ 92e9bda107 already contains tam12 rev3 payload + 26 tam13 overrides (overlay rev 4). Wave-3 adds the 74 clean overrides (all replace existing Assembly-CSharp .cs). The tam14 movedfrom patch is a separate pending patch to scripts/taming/prepare_project.py + workflow.",
            "summary": {"changed": len(changed_vs_rev4),
                        "added": sum(1 for x in changed_vs_rev4 if x["action"] == "added"),
                        "modified": sum(1 for x in changed_vs_rev4 if x["action"] == "modified"),
                        "removed": sum(1 for x in changed_vs_rev4 if x["action"] == "removed"),
                        "by_source_task": dict(sorted(collections.Counter(x["source_task"] for x in changed_vs_rev4).items()))},
            "files": changed_vs_rev4,
        },
        "integrator_instructions": [
            "MDRG repo aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS branch tam12/candidate @ 92e9bda107fe740ba9b27ee81cfd00bd13640d3f (overlay rev 4) already has tam12 payload + 26 tam13 overrides + workflow/fix state.",
            "Combine the wave-3 overlay with tam14's pending patch (taming/tam14/fix/mdgr_92e9bda107_movedfrom.patch from origin/agent-5/tam14) in ONE MDRG commit at overlay_revision 5: tam14 patch adds the MovedFrom repair to scripts/taming/prepare_project.py and bumps workflow default/fallback 4 -> 5 with -disable-assembly-updater intact.",
            "Copy ONLY the 74 entries in vs_mdgr_rev4_92e9bda107.files (69 new overlay files + 5 replaced overlay entries) into taming-overrides/ (paths relative to taming-overrides/), refresh taming-overrides/manifest.json + README.md from this candidate, and keep the MDRG workflow from tam14's patch (do NOT overwrite it with candidate/.github/workflows/taming-ios.yml, which is the tam12 rev3 layout reference).",
            "Apply candidate/taming-overrides/deletions.json (6 TMP stub shader deletions) or keep MDRG already-deleted state; apply_taming_overlay.py reports already_missing=6.",
            "Do not push MDRG main; push tam12/candidate and dispatch taming-ios.yml (export_run_id 52770793666, overlay_revision 5).",
        ],
        "overlay_metadata_also_refresh": ["taming-overrides/manifest.json (wave3, rev 5, %d entries)" % len(flist),
                                          "taming-overrides/README.md",
                                          "workflow: tam14 patch sets default OVERLAY_REVISION=5 (keep -disable-assembly-updater and movedfrom repair)"],
    }
    (EV / "pushlist.json").write_text(json.dumps(pushlist, indent=1), encoding="utf-8")

    # tools copy
    for name in ("compile_real.py", "verify_compile.py", "build_manifest.py"):
        src = Path(r"C:\taming\tools") / name
        if src.exists():
            shutil.copyfile(src, TOOLS / name)
    for name in ("build_final.py", "run_final_verify.py", "build_candidate.py", "redflag_scan.py", "build_evidence.py", "verify_candidate.py", "solo_optionbuttons.py"):
        shutil.copyfile(WORK / name, TOOLS / ("tam24_" + name if not name.startswith("build_candidate") else "build_candidate.py"))

    print("source entries processed:", len(t12_files) + len(t13_rel) + len(w3_rel))
    print("overlay payload:", len(flist), "files,", total_bytes, "bytes; add", new_manifest["summary"]["add"], "replace", new_manifest["summary"]["replace"])
    print("by_source:", by_source)
    print("pushlist vs tam12 base:", pushlist["vs_tam12_base"]["summary"])
    print("pushlist vs MDRG rev4:", pushlist["vs_mdgr_rev4_92e9bda107"]["summary"])
    print("candidate manifest files:", len(cm), "bytes:", sum(x["bytes"] for x in cm))

if __name__ == "__main__":
    main()

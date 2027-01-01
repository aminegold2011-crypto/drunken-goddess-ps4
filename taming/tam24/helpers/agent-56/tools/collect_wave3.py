#!/usr/bin/env python3
"""agent-56 tam24: collect wave-3 overrides from canonical task branches + 2 helper-only
canonical overrides, verify hashes, build merged tree, diff vs tam12 candidate rev3 and
vs assumed MDRG rev4 (rev3 + tam13 26). Writes wave3_inventory.json / pushlist_agent56.json.
"""
import hashlib, json, pathlib, subprocess, shutil, sys

REPO = pathlib.Path(r"C:\dgps4-a56\repo")
WORK = pathlib.Path(r"C:\dgps4-a56\work\tam24_agent56")
TAM = pathlib.Path(r"C:\taming")
OUT = WORK / "wave3_overrides"
BASE = TAM / "baseline_wave3"
T12 = WORK / "inputs" / "tam12" / "taming" / "tam12" / "candidate"
T13 = WORK / "inputs" / "tam13" / "taming" / "overrides" / "Assets" / "Scripts" / "Assembly-CSharp"
A43 = WORK / "a43_extract" / "taming" / "wave3" / "candidate"

TASKS = [
    ("tam15", "origin/agent-49/tam15", "c296697752fa0c44b533b5dbe23e62fa177b8a58"),
    ("tam16", "origin/agent-52/tam16", "c70f7b998ae2b858ad5861954dd2585d19db74ad"),
    ("tam17", "origin/agent-58/tam17", "34908707c27f8bb94677ac30c1942169d8bb3240"),
    ("tam20", "origin/agent-59/tam20", "24e86cee23a16540ce8208a9640dacefc0a21f6c"),
    ("tam21", "origin/agent-60/tam21", "dd894f7bac6948c246bce8cbfb92497aa45971b1"),
    ("tam22", "origin/agent-57/tam22", "f2b6914208c381eebcae4059816f64ef065d1cd6"),
    ("tam23", "origin/agent-56/tam23", "6e3d23c65d1869bf5ccc1403ac9dbb2caadb572b"),
]
HELPER_ONLY = [
    ("tam20-helper", "origin/agent-42/help-tam20",
     "taming/tam20/overrides/Assets/Scripts/Assembly-CSharp/RageReaction.cs"),
    ("tam22-helper", "origin/agent-55/help-tam22",
     "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Opening/OpeningIntro.cs"),
]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(*args, binary=True):
    r = subprocess.run(["git", "-C", str(REPO)] + list(args), capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("git %r failed: %s" % (args, r.stderr.decode("utf-8", "replace")))
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")


def tree_files(ref, prefix):
    out = git("ls-tree", "-r", "--name-only", ref, "--", prefix, binary=False)
    return [l for l in out.splitlines() if l.strip()]


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    records = []
    for task, ref, expect_tip in TASKS:
        tip = git("rev-parse", ref, binary=False).strip()
        if not tip.startswith(expect_tip[:7]):
            print("WARN tip moved", task, tip, "expected", expect_tip)
        prefix = "taming/%s/overrides/" % task
        files = [p for p in tree_files(ref, prefix) if p.endswith(".cs")]
        for p in files:
            rel = p[len(prefix):]
            assert rel.startswith("Assets/Scripts/Assembly-CSharp/"), p
            csrel = rel[len("Assets/Scripts/Assembly-CSharp/"):]
            data = git("show", "%s:%s" % (ref, p))
            dst = OUT / task / csrel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            records.append({
                "task": task, "branch": ref, "branch_tip": tip, "branch_file": p,
                "rel": csrel, "sha256": sha(data), "bytes": len(data),
                "hypothesis": data.decode("utf-8", "replace").count("HYPOTHESIS"),
                "canonical": True,
            })
    for task, ref, p in HELPER_ONLY:
        tip = git("rev-parse", ref, binary=False).strip()
        csrel = p.split("Assets/Scripts/Assembly-CSharp/")[1]
        data = git("show", "%s:%s" % (ref, p))
        dst = OUT / "helper_only" / csrel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        records.append({
            "task": task, "branch": ref, "branch_tip": tip, "branch_file": p,
            "rel": csrel, "sha256": sha(data), "bytes": len(data),
            "hypothesis": data.decode("utf-8", "replace").count("HYPOTHESIS"),
            "canonical": False,
        })

    # duplicate rel check
    from collections import Counter, defaultdict
    rels = [r["rel"] for r in records if r["canonical"]]
    dups = {k: v for k, v in Counter(rels).items() if v > 1}
    print("collected", len(records), "canonical", len([r for r in records if r["canonical"]]),
          "helper_only", len([r for r in records if not r["canonical"]]), "dups", dups)

    # compare to baseline_wave3 and a43 candidate
    base_hashes = {p.relative_to(BASE).as_posix(): sha(p.read_bytes()) for p in BASE.rglob("*.cs")}
    rev3_man = json.loads((T12 / "taming-overrides" / "manifest.json").read_text(encoding="utf-8"))
    rev3 = {r["path"]: r for r in rev3_man["files"]}
    rev3_files = {p.relative_to(T12 / "taming-overrides").as_posix(): sha(p.read_bytes())
                  for p in (T12 / "taming-overrides").rglob("*") if p.is_file()}
    t13_hashes = {p.relative_to(T13).as_posix(): sha(p.read_bytes()) for p in T13.rglob("*.cs")}
    a43_manifest = json.loads((WORK / "a43_extract" / "taming" / "wave3" / "evidence" /
                               "candidate_manifest.json").read_text(encoding="utf-8"))
    a43_hashes = {r["path"]: r["sha256"] for r in a43_manifest["files"]}
    a43_push = json.loads((WORK / "a43_extract" / "taming" / "wave3" / "evidence" /
                           "pushlist.json").read_text(encoding="utf-8"))
    a43_push_map = {r["path"]: r for r in a43_push["files"]}

    for r in records:
        r["baseline_sha256"] = base_hashes.get(r["rel"])
        r["differs_from_baseline"] = r["sha256"] != r["baseline_sha256"]
        ov = "Assets/Scripts/Assembly-CSharp/" + r["rel"]
        r["overlay_path"] = ov
        r["mdrg_path"] = "taming-overrides/" + ov
        r["in_tam12_rev3_overlay"] = ov in rev3
        r["tam12_rev3_sha256"] = rev3_files.get(ov)
        r["in_tam13"] = r["rel"] in t13_hashes
        r["a43_candidate_sha256"] = a43_hashes.get("taming-overrides/" + ov)
        r["a43_pushlist"] = a43_push_map.get(ov)
        r["matches_a43_candidate"] = (r["a43_candidate_sha256"] == r["sha256"])
        r["flags"] = []
        if r["rel"] == "M1Massage.cs":
            r["flags"].append("HOLD_M1MASSAGE_MISSING_CTOR_RUNTIME_NRE_SEE_A42_A49")
    # collisions with tam13 (should be none)
    coll_t13 = [r["rel"] for r in records if r["in_tam13"]]
    print("collisions with tam13:", coll_t13)
    print("differs from baseline:", sum(1 for r in records if not r["differs_from_baseline"]), "identical")
    print("a43 candidate match:", sum(1 for r in records if r["matches_a43_candidate"]), "/", len(records))
    print("a43 pushlist entries:", len(a43_push_map), "missing from a43 pushlist:",
          [r["rel"] for r in records if r["canonical"] and not r["a43_pushlist"]])

    # --- diff vs rev3 and assumed rev4 (rev3 + tam13 26 overrides; root docs assumed at rev3 state for base comparison)
    def overlay_map_from(root):  # root = candidate root containing taming-overrides
        return {p.relative_to(root / "taming-overrides").as_posix(): sha(p.read_bytes())
                for p in (root / "taming-overrides").rglob("*") if p.is_file()}

    rev3_overlay = overlay_map_from(T12)
    rev4_assumed = dict(rev3_overlay)
    for rel, h in t13_hashes.items():
        rev4_assumed["Assets/Scripts/Assembly-CSharp/" + rel] = h

    # merged QUAD map: rev3 + tam13 + wave3 71 (exclude helper_only)
    merged = dict(rev3_overlay)
    for rel, h in t13_hashes.items():
        merged["Assets/Scripts/Assembly-CSharp/" + rel] = h
    for r in records:
        if r["canonical"]:
            merged[r["overlay_path"]] = r["sha256"]
    merged_states = {"rev3": rev3_overlay, "rev4_assumed": rev4_assumed, "wave3_71": merged}
    diffs = {}
    for name, base_map in (("vs_rev3", rev3_overlay), ("vs_rev4_assumed", rev4_assumed)):
        changed = []
        for ov in sorted(set(merged) | set(base_map)):
            if merged.get(ov) != base_map.get(ov):
                old = base_map.get(ov)
                new = merged.get(ov)
                changed.append({
                    "overlay_path": ov,
                    "mdrg_path": "taming-overrides/" + ov,
                    "action": "add" if old is None else ("delete" if new is None else "modify"),
                    "old_sha256": old, "new_sha256": new,
                    "bytes": (merged_path_bytes(ov, new, records, T13, T12)) if new else None,
                })
        diffs[name] = changed

    # helper-only adds on top of 71: RageReaction + OpeningIntro
    helper_adds = []
    for r in records:
        if not r["canonical"]:
            old = rev4_assumed.get(r["overlay_path"])
            helper_adds.append({
                "overlay_path": r["overlay_path"], "mdrg_path": r["mdrg_path"],
                "action": "add" if old is None else "modify",
                "old_sha256": old, "new_sha256": r["sha256"], "bytes": r["bytes"],
                "source": r["task"], "branch": r["branch"], "branch_tip": r["branch_tip"],
            })

    # a43 pushlist cross-check
    a43_changed_rel = sorted(a43_push_map)
    my_rev3_rel = sorted(c["overlay_path"] for c in diffs["vs_rev3"])
    print("rev3 diff count:", len(my_rev3_rel), "a43 pushlist:", len(a43_changed_rel),
          "same set:", my_rev3_rel == a43_changed_rel)
    hash_mismatch = []
    for c in diffs["vs_rev3"]:
        ap = a43_push_map.get(c["overlay_path"])
        if not ap or ap.get("new_sha256") != c["new_sha256"] or ap.get("old_sha256") != c["old_sha256"]:
            hash_mismatch.append(c["overlay_path"])
    print("a43 pushlist hash/action mismatches:", hash_mismatch)
    # action expectation in a43 pushlist uses "added"/"modified"
    act_map = {"add": "added", "modify": "modified", "delete": "deleted"}
    act_mismatch = [c["overlay_path"] for c in diffs["vs_rev3"]
                    if a43_push_map.get(c["overlay_path"], {}).get("action") != act_map[c["action"]]]
    print("a43 pushlist action mismatches:", act_mismatch)

    # root files diff: a43 candidate vs rev3 (full repo root files)
    def all_files(root):
        return {p.relative_to(root).as_posix(): sha(p.read_bytes())
                for p in root.rglob("*") if p.is_file()}
    af, rf = all_files(A43), all_files(T12)
    root_changed = sorted(k for k in set(af) | set(rf) if af.get(k) != rf.get(k)
                          and not k.startswith("taming-overrides/Assets/"))
    print("root/doc changed a43 vs rev3:", root_changed)
    # workflow revision check
    wf = (A43 / ".github" / "workflows" / "taming-ios.yml").read_text(encoding="utf-8")
    m_manifest = json.loads((A43 / "taming-overrides" / "manifest.json").read_text(encoding="utf-8"))
    audit = {
        "schema": "tam24-agent56-wave3-inventory/1",
        "tasks": [{"task": t, "branch": r, "expected_tip": e} for t, r, e in TASKS],
        "helper_only": [{"task": t, "branch": r, "path": p} for t, r, p in HELPER_ONLY],
        "counts": {
            "canonical_71": sum(1 for r in records if r["canonical"]),
            "helper_only_2": sum(1 for r in records if not r["canonical"]),
            "total_73": len(records),
            "duplicate_canonical_paths": dups,
            "collisions_with_tam13": coll_t13,
            "identical_to_baseline": [r["rel"] for r in records if not r["differs_from_baseline"]],
            "a43_candidate_matches": sum(1 for r in records if r["matches_a43_candidate"]),
            "a43_pushlist_matches_set": my_rev3_rel == a43_changed_rel,
            "a43_pushlist_hash_mismatches": hash_mismatch,
            "a43_pushlist_action_mismatches": act_mismatch,
        },
        "mdrg_status": {
            "repo": "aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS",
            "commit_ref": "92e9bda107",
            "github_http_no_token": {"repo_page": 404, "api_repo": 404, "api_branch": 404},
            "commit_in_dg_repo": False,
            "note": "MDRG account aminegold1970-bot suspended per fleet-talk 13:50Z; repo/API/branch return 404; commit 92e9bda107 not present in DG repo. Exact diff vs MDRG commit UNVERIFIED; counts below are derived vs tam12 candidate rev3 (agent-38/tam12 @83a54ad0) and vs assumed rev4 = rev3 + 26 tam13 overrides.",
        },
        "diffs": {
            "vs_rev3": {"count": len(diffs["vs_rev3"]), "files": diffs["vs_rev3"]},
            "vs_rev4_assumed": {"count": len(diffs["vs_rev4_assumed"]), "files": diffs["vs_rev4_assumed"]},
            "root_docs_changed_rev3_to_a43_candidate": root_changed,
            "needed_root_doc_updates_vs_rev4": [
                "taming-overrides/manifest.json", "taming-overrides/README.md",
                ".github/workflows/taming-ios.yml (overlay_revision default/env '3' -> '5' missing in a43 candidate)"],
            "helper_only_adds_on_top_of_71": helper_adds,
        },
        "a43_candidate_audit": {
            "manifest_files": a43_manifest["files_count"],
            "manifest_bytes": a43_manifest["bytes"],
            "manifest_overlay_revision": m_manifest.get("overlay_revision"),
            "workflow_default_has_3": 'default: "3"' in wf,
            "workflow_env_fallback_3": "inputs.overlay_revision || '3'" in wf,
            "workflow_matches_rev3": sha((A43 / ".github/workflows/taming-ios.yml").read_bytes()) == sha((T12 / ".github/workflows/taming-ios.yml").read_bytes()),
            "fixtures_present_in_candidate": {
                rel: (A43 / "taming-overrides/Assets/Scripts/Assembly-CSharp" / rel).exists()
                for rel in ["BodyPoseController.cs", "FacePartTransitions.cs", "SelfActions.cs", "WRMY/Lobby/FertilityCycle.cs"]},
            "m1massage_sha256": sha((A43 / "taming-overrides/Assets/Scripts/Assembly-CSharp/M1Massage.cs").read_bytes()),
        },
        "records": records,
    }
    (WORK / "wave3_inventory.json").write_text(json.dumps(audit, indent=1), encoding="utf-8")
    (WORK / "pushlist_agent56.json").write_text(json.dumps({
        "schema": "tam24-agent56-pushlist/1",
        "base_rev3": "agent-38/tam12 taming/tam12/candidate @ 83a54ad0",
        "mdrg_target_commit": "tam12/candidate @ 92e9bda107 (UNVERIFIED: MDRG repo 404/suspended; commit not in DG repo)",
        "assumed_rev4_content": "tam12 candidate rev3 payload + 26 tam13 overrides; workflow bumped to overlay_revision 4 by phone integrator (per tam24 brief)",
        "diff_vs_rev4_assumed": diffs["vs_rev4_assumed"],
        "diff_vs_rev3": diffs["vs_rev3"],
        "metadata_files_to_update": [
            {"path": "taming-overrides/manifest.json", "note": "regenerate with 537 payload entries, overlay_revision 5, wave-3 sources"},
            {"path": "taming-overrides/README.md", "note": "update contents/labels/revision 5"},
            {"path": ".github/workflows/taming-ios.yml", "note": "bump overlay_revision default and env fallback 3 (or 4) -> 5; missing in agent-43 candidate"},
        ],
        "missing_from_merged_candidate_but_in_roslyn_tree": [
            {"mdrg_path": "taming-overrides/Assets/Scripts/Assembly-CSharp/BodyPoseController.cs",
             "source": "agent-59/tam02:taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/BodyPoseController.cs (parse fixture)",
             "sha256": sha((TAM / "parse_fixtures/Assets/Scripts/Assembly-CSharp/BodyPoseController.cs").read_bytes()),
             "bytes": (TAM / "parse_fixtures/Assets/Scripts/Assembly-CSharp/BodyPoseController.cs").stat().st_size},
            {"mdrg_path": "taming-overrides/Assets/Scripts/Assembly-CSharp/SelfActions.cs",
             "source": "agent-59/tam02:taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/SelfActions.cs (parse fixture)",
             "sha256": sha((TAM / "parse_fixtures/Assets/Scripts/Assembly-CSharp/SelfActions.cs").read_bytes()),
             "bytes": (TAM / "parse_fixtures/Assets/Scripts/Assembly-CSharp/SelfActions.cs").stat().st_size},
            {"mdrg_path": "taming-overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/FertilityCycle.cs",
             "source": "agent-59/tam02:taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/FertilityCycle.cs (parse fixture)",
             "sha256": sha((TAM / "parse_fixtures/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/FertilityCycle.cs").read_bytes()),
             "bytes": (TAM / "parse_fixtures/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/FertilityCycle.cs").stat().st_size},
        ],
        "hold_items": [r for r in records if r["flags"]],
        "helper_only_adds": helper_adds,
    }, indent=1), encoding="utf-8")
    print("wrote", WORK / "wave3_inventory.json", "and pushlist_agent56.json")


def merged_path_bytes(ov, new_sha, records, t13, t12):
    # find bytes from records / tam13 / t12
    for r in records:
        if r["overlay_path"] == ov and r["sha256"] == new_sha:
            return r["bytes"]
    p = t13 / ov.split("Assets/Scripts/Assembly-CSharp/", 1)[1]
    if p.exists():
        return p.stat().st_size
    p = t12 / "taming-overrides" / ov
    if p.exists():
        return p.stat().st_size
    return None


if __name__ == "__main__":
    main()

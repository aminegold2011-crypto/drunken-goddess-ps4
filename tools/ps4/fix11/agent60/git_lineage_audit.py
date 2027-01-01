#!/usr/bin/env python3
"""fix11 helper agent-60 (H3): main/tag integration + merge-readiness audit.

Read-only git topological audit for the release-source provenance fix:
  * per-ref: commit, subject, merge-base with origin/main, ahead/behind,
    file count, RuntimeEngine sources/CMake/test presence, package_full.py
    blob sha256/size and --extra-file-list support;
  * ancestry matrix between refs;
  * merge-tree dry run for main+ref pairs (conflict file list) and candidate
    pairs that must be reconciled;
  * for origin/main merged with the candidate: changed-file overlap on each
    side since merge-base, files deleted by the merge, and key release files
    present in the merged tree.

No repo mutation (git merge-tree --write-tree writes only loose objects).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys


def git(repo, *args, binary=False):
    p = subprocess.run(["git", *args], cwd=repo, capture_output=True)
    out = p.stdout if binary else p.stdout.decode("utf-8", "replace")
    return p.returncode, out, p.stderr.decode("utf-8", "replace")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--main", default="origin/main")
    ap.add_argument("--refs", nargs="+", required=True,
                    help="ref=label pairs or plain refs")
    ap.add_argument("--out", required=True)
    ap.add_argument("--target", default=None,
                    help="ref used for the detailed main-merge analysis (default: last ref)")
    args = ap.parse_args()
    repo = args.repo
    main_ref = args.main
    refs = []
    for item in args.refs:
        if "=" in item:
            ref, label = item.split("=", 1)
        else:
            ref, label = item, item
        refs.append((ref, label))

    rc, main_sha, _ = git(repo, "rev-parse", main_ref + "^{commit}")
    if rc != 0:
        print("cannot resolve", main_ref)
        return 2
    main_sha = main_sha.strip()
    res = {"schema": "dgps4.fix11.agent60.git_lineage.v1",
           "main_ref": main_ref, "main_sha": main_sha, "refs": {}, "ancestry": {},
           "merge_tree": {}, "main_merge": {}}

    def ls_tree(ref):
        rc, out, _ = git(repo, "ls-tree", "-r", "--name-only", ref)
        return set(out.splitlines()) if rc == 0 else set()

    shas = {}
    for ref, label in refs:
        rc, out, err = git(repo, "rev-parse", ref + "^{commit}")
        if rc != 0:
            res["refs"][ref] = {"label": label, "missing": True, "error": err.strip()}
            continue
        sha = out.strip()
        shas[ref] = sha
        _, subj, _ = git(repo, "log", "-1", "--format=%ci %s", sha)
        _, mb, _ = git(repo, "merge-base", main_sha, sha)
        _, counts, _ = git(repo, "rev-list", "--left-right", "--count", f"{main_sha}...{sha}")
        files = ls_tree(sha)
        rt_files = sorted(f for f in files if "runtime_engine" in f.lower())
        cmake = []
        for cpath in ("src/ps4_app/CMakeLists.txt", "tests/ps4_app/CMakeLists.txt"):
            rc2, content, _ = git(repo, "show", f"{sha}:{cpath}")
            if rc2 == 0:
                for lineno, line in enumerate(content.splitlines(), 1):
                    if "runtime_engine" in line:
                        cmake.append(f"{cpath}:{lineno}:{line.strip()}")
        rc2, pf, _ = git(repo, "show", f"{sha}:scripts/ps4/package_full.py", binary=True)
        pf_info = {"present": rc2 == 0}
        if rc2 == 0:
            pf_info.update({
                "blob_bytes": len(pf),
                "blob_sha256": hashlib.sha256(pf).hexdigest(),
                "has_extra_file_list": b"--extra-file-list" in pf,
                "allowed_prefixes_comment": b'analysis/", "data/' in pf or b"analysis/" in pf and b"data/" in pf,
            })
        res["refs"][ref] = {
            "label": label, "sha": sha, "subject": subj.strip(),
            "merge_base_with_main": mb.strip() if mb.strip() else None,
            "ahead_main_behind_ref": counts.strip(),
            "files": len(files),
            "runtime_engine_files": rt_files,
            "runtime_engine_cmake_refs": cmake,
            "package_full_py": pf_info,
        }

    # ancestry matrix
    keys = [k for k in [main_ref] + [r for r, _ in refs] if k in shas or k == main_ref]
    for a in keys:
        for b in keys:
            rc, _, _ = git(repo, "merge-base", "--is-ancestor", a, b)
            res["ancestry"][f"{a} -> {b}"] = bool(rc == 0)

    # merge-tree dry runs
    pairs = [(main_ref, r) for r, _ in refs if r in shas and r != main_ref]
    pair_names = [f"{a} + {b}" for a, b in pairs]
    for a, b in pairs:
        rc, out, err = git(repo, "merge-tree", "--write-tree", "--name-only", a, b)
        lines = out.splitlines()
        tree = lines[0] if lines else ""
        conflicts = []
        for l in lines[1:]:
            if not l:
                break
            conflicts.append(l)
        res["merge_tree"][f"{a} + {b}"] = {
            "exit": rc, "tree": tree if rc == 0 or tree else "",
            "conflict_files": conflicts, "stderr": err.strip()[:400],
        }
    # extra candidate pairs passed as CANDIDATE_PAIRS via --refs order? do common ones
    extra_pairs = []
    names = [r for r, _ in refs if r in shas]
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            if a == main_ref:
                continue
            # only test pairs neither ancestor of the other
            if res["ancestry"].get(f"{a} -> {b}") or res["ancestry"].get(f"{b} -> {a}"):
                continue
            extra_pairs.append((a, b))
    for a, b in extra_pairs:
        rc, out, err = git(repo, "merge-tree", "--write-tree", "--name-only", a, b)
        lines = out.splitlines()
        tree = lines[0] if lines else ""
        conflicts = []
        for l in lines[1:]:
            if not l:
                break
            conflicts.append(l)
        res["merge_tree"][f"{a} + {b}"] = {
            "exit": rc, "tree": tree if rc == 0 or tree else "",
            "conflict_files": conflicts, "stderr": err.strip()[:400],
        }

    # detailed main-merge analysis against the first non-missing non-main ref
    target = args.target
    if target is None:
        for ref, _ in refs:
            if ref in shas and ref != main_ref:
                target = ref
        if target in shas and any(r in shas and r != main_ref for r, _ in refs):
            # default: last resolvable non-main ref
            target = [r for r, _ in refs if r in shas and r != main_ref][-1]
    if target not in shas:
        target = None
    if target:
        sha = shas[target]
        _, mb, _ = git(repo, "merge-base", main_sha, sha)
        mb = mb.strip()
        _, a, _ = git(repo, "diff", "--name-only", mb, main_sha)
        _, b, _ = git(repo, "diff", "--name-only", mb, sha)
        main_changed = set(a.splitlines())
        cand_changed = set(b.splitlines())
        mt = res["merge_tree"].get(f"{main_ref} + {target}", {})
        tree = mt.get("tree", "")
        main_tree = ls_tree(main_sha)
        cand_tree = ls_tree(sha)
        merged_tree = ls_tree(tree) if tree else set()
        # files present on main, absent on candidate: classify by merge-base
        mb_tree = ls_tree(mb)
        only_main = sorted(main_tree - cand_tree)
        detail = {}
        if tree:
            for f in ("src/ps4_app/runtime_engine.cpp", "src/ps4_app/runtime_engine.h",
                      "tests/ps4_app/test_runtime_engine.cpp",
                      "src/ps4_app/CMakeLists.txt", "tests/ps4_app/CMakeLists.txt",
                      "scripts/ps4/package_full.py", "scripts/ps4/ci/build-ps4-full-package.sh",
                      "reports/tasks/p93.md", "reports/tasks/p95.md",
                      "docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md", "board/tasks.json",
                      "src/ui/bitmap_fallback_font.cpp",
                      "tests/replay/golden/placeholder_demo.replay.json"):
                def tree_sha(tref, tset, path):
                    if path not in tset:
                        return None
                    rc2, o, _ = git(repo, "rev-parse", f"{tref}:{path}")
                    return o.strip()[:12] if rc2 == 0 else None
                detail[f] = {
                    "main": tree_sha(main_sha, main_tree, f),
                    "cand": tree_sha(sha, cand_tree, f),
                    "merged": tree_sha(tree, merged_tree, f),
                }
        res["main_merge"] = {
            "target": target, "target_sha": sha, "merge_base": mb,
            "main_only_changed_files": len(main_changed),
            "cand_only_changed_files": len(cand_changed),
            "changed_on_both_sides": sorted(main_changed & cand_changed),
            "files_in_main_absent_in_cand": len(only_main),
            "main_absent_from_cand_added_after_merge_base":
                sorted(f for f in only_main if f not in mb_tree),
            "main_absent_from_cand_present_at_merge_base_deleted":
                sorted(f for f in only_main if f in mb_tree),
            "files_added_by_cand": len(cand_tree - main_tree),
            "merged_tree_file_count": len(merged_tree),
            "merged_contains_key_files": {f: (f in merged_tree) for f in
                                          ("src/ps4_app/runtime_engine.cpp",
                                           "tests/ps4_app/test_runtime_engine.cpp",
                                           "reports/tasks/p93.md", "reports/tasks/p95.md")},
            "key_file_sources": detail,
        }
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=2, sort_keys=True)
    print("wrote", args.out)
    for ref in [r for r, _ in refs]:
        info = res["refs"].get(ref, {})
        if info.get("missing"):
            print(ref, "MISSING")
            continue
        print(f"{ref:42s} {info['sha'][:12]} mb={str(info['merge_base_with_main'])[:12]} "
              f"ahead/behind={info['ahead_main_behind_ref']} rt_files={len(info['runtime_engine_files'])} "
              f"cmake_rt={len(info['runtime_engine_cmake_refs'])} pkgfull={info['package_full_py'].get('blob_sha256','-')[:8]} "
              f"extra_list={info['package_full_py'].get('has_extra_file_list')}")
    for k, v in res["merge_tree"].items():
        print("merge-tree", k, "exit", v["exit"], "conflicts", v["conflict_files"])
    if res["main_merge"]:
        mm = res["main_merge"]
        print("main_merge overlap:", len(mm["changed_on_both_sides"]),
              "deleted4:", len(mm["main_absent_from_cand_present_at_merge_base_deleted"]),
              "preserved88:", len(mm["main_absent_from_cand_added_after_merge_base"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

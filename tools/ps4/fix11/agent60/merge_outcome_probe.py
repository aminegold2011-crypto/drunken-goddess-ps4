#!/usr/bin/env python3
"""fix11 helper agent-60 (H3): what each candidate merge would ship.

For each ref pair (e.g. a520f1f1 + c3630011, origin/main + c3630011) this tool
runs `git merge-tree --write-tree`, then compares the merged tree's tracked
analysis/ + data/ files against the staged analysis/ + data/ inputs of the
extracted canonical PKG (--extract-root), and reports:
  * how many of the staged input files the merge would reproduce vs stale;
  * the merged prepared_movies_manifest.json hash/policy;
  * the merged pin-test blobs and whether they still pin the old 1df0c144
    165,744-byte action manifest;
  * host paths embedded in extracted PKG text payloads and eboot.

Read-only (merge-tree writes loose objects only). Output JSON + summary.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys


def git(repo, *args, binary=False):
    p = subprocess.run(["git", *args], cwd=repo, capture_output=True)
    out = p.stdout if binary else p.stdout.decode("utf-8", "replace")
    return p.returncode, out


def blob(repo, tree, path):
    rc, out = git(repo, "show", f"{tree}:{path}", binary=True)
    return out if rc == 0 else None


def sha(b):
    return None if b is None else hashlib.sha256(b).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--extract-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pairs", nargs="+", required=True,
                    help="A+B pairs (git refs)")
    args = ap.parse_args()
    repo, ext = os.path.abspath(args.repo), os.path.abspath(args.extract_root)
    staged = {}
    for top in ("analysis", "data"):
        for dp, _dn, fn in os.walk(os.path.join(ext, top)):
            for f in fn:
                p = os.path.join(dp, f)
                rel = os.path.relpath(p, ext).replace("\\", "/")
                if rel.startswith("analysis/fonts/atlas/") and rel.endswith(".r8"):
                    continue  # generated pages, not tracked
                staged[rel] = sha(open(p, "rb").read())
    res = {"schema": "dgps4.fix11.agent60.merge_outcome.v1",
           "staged_tracked_inputs": len(staged), "pairs": {},
           "pkg_text_host_paths": {}, "pkg_eboot_host_paths": []}
    for pair in args.pairs:
        a, b = pair.split("+", 1)
        rc, out = git(repo, "merge-tree", "--write-tree", a, b)
        tree = out.splitlines()[0].strip() if out.strip() else ""
        conflicts = []
        if rc != 0:
            for l in out.splitlines()[1:]:
                if not l:
                    break
                conflicts.append(l)
        match, stale = [], []
        for rel, want in sorted(staged.items()):
            got = sha(blob(repo, tree, rel))
            (match if got == want else stale).append(rel)
        man = blob(repo, tree, "analysis/video/prepared_movies_manifest.json")
        man_info = {"sha256": sha(man), "bytes": len(man) if man is not None else None}
        if man:
            try:
                mj = json.loads(man)
                man_info["policy"] = mj.get("policy")
            except Exception:
                pass
        tests = {}
        for tp in ("tests/assets/test_build_movie_pack.py",
                   "tests/runtime/runtime_tests.cpp"):
            tb = blob(repo, tree, tp)
            tests[tp] = {
                "sha256": sha(tb),
                "pins_old_manifest_1df0c144": (b"1df0c144" in tb) if tb else None,
                "pins_canonical_370f53cf": (b"370f53cf" in tb) if tb else None,
            }
        pkgfull = blob(repo, tree, "scripts/ps4/package_full.py") or b""
        buildsh = blob(repo, tree, "scripts/ps4/ci/build-ps4-full-package.sh") or b""
        res["pairs"][pair] = {
            "merge_tree_exit": rc, "tree": tree, "conflict_files": conflicts,
            "staged_inputs_reproduced": len(match),
            "staged_inputs_stale": len(stale),
            "stale_files": stale,
            "prepared_manifest": man_info,
            "pin_tests": tests,
            "package_full_has_extra_file_list": b"--extra-file-list" in pkgfull,
            "build_sh_emits_pkg_report_sha256_from": (
                "package.sha256" if b'emit("pkg_report_sha256", package.get("sha256"))' in buildsh
                else "other"),
            "build_sh_create_fself_in_line": next(
                (l.decode("utf-8", "replace").strip() for l in buildsh.splitlines()
                 if b'"-in=' in l), None),
        }
    # PKG text payload host paths
    # real Windows drive-letter paths only (reject JSON escapes like "s:\nuna")
    rx = re.compile(r"(?<![A-Za-z0-9])[A-Z]:(?:\\\\|\\|/)[A-Za-z0-9_.][ -~]{1,140}")
    for dp, _dn, fn in os.walk(ext):
        for f in fn:
            if not f.lower().endswith((".json", ".txt", ".md", ".sh", ".cfg", ".ini")):
                continue
            p = os.path.join(dp, f)
            if os.path.getsize(p) > 4_000_000:
                continue
            t = open(p, encoding="utf-8", errors="ignore").read()
            ms = rx.findall(t)
            if ms:
                rel = os.path.relpath(p, ext).replace("\\", "/")
                res["pkg_text_host_paths"][rel] = {
                    "sha256": sha(open(p, "rb").read()),
                    "occurrences": len(ms),
                    "distinct": sorted(set(ms))[:6],
                }
    eb = os.path.join(ext, "eboot.bin")
    if os.path.isfile(eb):
        bb = open(eb, "rb").read()
        res["pkg_eboot"] = {"bytes": len(bb), "sha256": sha(bb)}
        for m in rx.finditer(bb.decode("latin-1")):
            s = m.group(0)
            if s not in res["pkg_eboot_host_paths"]:
                res["pkg_eboot_host_paths"].append(s)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=2, sort_keys=True)
    print("staged tracked inputs:", len(staged))
    for pair, v in res["pairs"].items():
        print(f"{pair:32s} exit={v['merge_tree_exit']} tree={v['tree'][:12]} "
              f"reproduced={v['staged_inputs_reproduced']}/{len(staged)} "
              f"manifest={v['prepared_manifest']['sha256'][:8] if v['prepared_manifest']['sha256'] else '-'} "
              f"({v['prepared_manifest'].get('policy')}) "
              f"build_pkg_report={v['build_sh_emits_pkg_report_sha256_from']} "
              f"pin_test_old={list(v['pin_tests'].values())[0]['pins_old_manifest_1df0c144']}")
    print("PKG text payloads with host paths:", len(res["pkg_text_host_paths"]))
    for k, v in res["pkg_text_host_paths"].items():
        print("  ", k, v["occurrences"], v["distinct"][0][:80])
    print("PKG eboot host paths:", res["pkg_eboot_host_paths"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

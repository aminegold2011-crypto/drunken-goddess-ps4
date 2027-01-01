#!/usr/bin/env python3
"""Quantify p93 final tag tree (35e15dee) vs canonical build source tree (5ad3c14a)
and the p95 candidate tips (393df311 / 4bf6eace).

Agent-13 p95 helper provenance evidence generator (local git objects only).
Writes JSON and a short text summary to --out-prefix.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys


def git(repo: str, *args: str) -> bytes:
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    return r.stdout


def git_text(repo: str, *args: str) -> str:
    return git(repo, *args).decode("utf-8", "replace")


def tree_names(repo: str, rev: str, path: str = "") -> set[str]:
    args = ["ls-tree", "-r", "--name-only", rev]
    if path:
        args += ["--", path]
    return set(x for x in git_text(repo, *args).splitlines() if x)


def diff_stat(repo: str, a: str, b: str, path: str = "") -> dict:
    args = ["diff", "--shortstat", a, b]
    if path:
        args += ["--", path]
    short = git_text(repo, *args).strip()
    return {"shortstat": short}


def blob_sha(repo: str, rev: str, path: str) -> str | None:
    r = subprocess.run(["git", "-C", repo, "rev-parse", f"{rev}:{path}"], capture_output=True)
    return r.stdout.decode().strip() if r.returncode == 0 else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--tag-rev", default="35e15dee")
    ap.add_argument("--build-source-rev", default="5ad3c14a")
    ap.add_argument("--out-prefix", required=True)
    args = ap.parse_args(argv)
    repo = args.repo
    a = args.tag_rev
    b = args.build_source_rev

    names_a = tree_names(repo, a)
    names_b = tree_names(repo, b)
    only_a = sorted(names_a - names_b)
    only_b = sorted(names_b - names_a)
    common = names_a & names_b
    changed_common = []
    for p in sorted(common):
        ra = blob_sha(repo, a, p)
        rb = blob_sha(repo, b, p)
        if ra != rb:
            changed_common.append(p)

    def by_top(names):
        out = {}
        for p in names:
            top = p.split("/", 1)[0]
            out[top] = out.get(top, 0) + 1
        return dict(sorted(out.items()))

    src_only_b = [p for p in only_b if p.startswith("src/")]
    tests_only_b = [p for p in only_b if p.startswith("tests/")]
    tools_only_b = [p for p in only_b if p.startswith("tools/")]
    src_changed = [p for p in changed_common if p.startswith("src/")]

    # Selected key runtime files and whether they exist / differ across trees.
    key_files = [
        "src/playthrough/playthrough.cpp",
        "src/playthrough/CMakeLists.txt",
        "src/gameplay/search_collection.cpp",
        "src/gameplay/search_native_rules.h",
        "src/gameplay/search_native_rules.cpp",
        "src/gameplay/fam_runtime.cpp",
        "src/gameplay/fam_skill_runtime.cpp",
        "src/gameplay/p87_agent43_level_cost.cpp",
        "src/gameplay/p87_agent43_level_cost.h",
        "src/ui/font_atlas.cpp",
        "src/render/renderer_gnm.cpp",
        "src/ps4_app/ps4_entry.cpp",
        "src/boot_harness/boot_harness.cpp",
        "tools/ps4/release_gate/release_gate.py",
        "tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py",
        "tools/ps4/release_gate/verify_p30_release.py",
        "tools/ci/release_truth_gate.py",
        "tools/ci/check_wave5_no_placeholders.py",
        "analysis/release_gate/final/components.json",
        "analysis/release_gate/final/final_verdict.json",
        "analysis/video/prepared_movies_manifest.json",
        "reports/tasks/p93.md",
        "reports/tasks/p95.md",
    ]
    key = {}
    for p in key_files:
        ina = p in names_a
        inb = p in names_b
        sa = blob_sha(repo, a, p) if ina else None
        sb = blob_sha(repo, b, p) if inb else None
        key[p] = {
            "in_tag_tree": ina,
            "in_build_source_tree": inb,
            "tag_blob": sa,
            "build_source_blob": sb,
            "same_blob": (sa == sb) if ina and inb else None,
        }

    out = {
        "schema": "dgps4.p95.agent13.tag-tree-provenance/1",
        "tool": "tools/ps4/p95/agent13/audit_tag_tree_provenance_agent13.py",
        "tag_rev": a,
        "tag_sha": git_text(repo, "rev-parse", a).strip(),
        "build_source_rev": b,
        "build_source_sha": git_text(repo, "rev-parse", b).strip(),
        "file_counts": {
            "tag_tree_total": len(names_a),
            "build_source_total": len(names_b),
            "only_in_tag": len(only_a),
            "only_in_build_source": len(only_b),
            "changed_in_both": len(changed_common),
        },
        "by_top_only_in_build_source": by_top(only_b),
        "by_top_only_in_tag": by_top(only_a),
        "src_counts": {
            "tag": len([p for p in names_a if p.startswith("src/")]),
            "build_source": len([p for p in names_b if p.startswith("src/")]),
            "only_in_build_source": len(src_only_b),
            "changed_in_both": len(src_changed),
        },
        "tests_only_in_build_source": len(tests_only_b),
        "tools_only_in_build_source": len(tools_only_b),
        "shortstats": {
            "tag_to_build_source": diff_stat(repo, a, b),
            "tag_to_build_source_src": diff_stat(repo, a, b, "src"),
        },
        "key_files": key,
        "only_in_build_source_sample_src": src_only_b[:80],
        "only_in_tag_sample": only_a[:40],
        "changed_common_sample": changed_common[:60],
    }
    json_path = args.out_prefix + ".json"
    with open(json_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(out, indent=1, sort_keys=True) + "\n")
    lines = [
        f"tag {a} ({out['tag_sha'][:12]}) vs build source {b} ({out['build_source_sha'][:12]})",
        f"files: tag={len(names_a)} build_source={len(names_b)} "
        f"only_tag={len(only_a)} only_build_source={len(only_b)} changed_common={len(changed_common)}",
        f"src: tag={out['src_counts']['tag']} build_source={out['src_counts']['build_source']} "
        f"only_build_source={len(src_only_b)} changed={len(src_changed)}",
        f"shortstat tag->build_source: {out['shortstats']['tag_to_build_source']['shortstat']}",
        "key files:",
    ]
    for p, v in key.items():
        lines.append(
            f"  {p}: tag={'Y' if v['in_tag_tree'] else '-'} build={'Y' if v['in_build_source_tree'] else '-'} "
            f"same={v['same_blob']}"
        )
    lines.append("only-in-build-source src sample: " + ", ".join(src_only_b[:40]))
    with open(args.out_prefix + ".txt", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines[:8]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

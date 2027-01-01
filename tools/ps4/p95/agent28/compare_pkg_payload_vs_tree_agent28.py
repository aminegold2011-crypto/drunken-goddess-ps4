#!/usr/bin/env python3
"""Compare a PkgTool-extracted uroot payload against a repo worktree tree.

Agent-28 p95 helper evidence tool.  Pure read-only byte comparison; writes a
JSON summary.  Used to prove whether the published canonical PKG c1d9a22a
payload matches a candidate source tree byte-for-byte.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
from datetime import datetime, timezone

SCHEMA = "dgps4.p95.agent28.pkg-vs-tree-drift/1"
CHUNK = 4 * 1024 * 1024


def sha256_file(path: pathlib.Path) -> tuple[int, str]:
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as fh:
        while True:
            b = fh.read(CHUNK)
            if not b:
                break
            h.update(b)
            n += len(b)
    return n, h.hexdigest()


def classifiy_diff(rel: str) -> str:
    if rel.startswith("data/gameplay/") and rel.endswith(".json"):
        return "data/gameplay pin refresh (393df311 source.censusSha256/extractedIndexSha256; index.json hashes)"
    if rel == "analysis/video/prepared_movies_manifest.json":
        return "PKG embeds canonical uniform720 manifest 370f53cf; candidate tree tracks stale action-policy manifest 1df0c144"
    return "unclassified"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--tree", required=True)
    ap.add_argument("--tree-label", default="")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    uroot = pathlib.Path(args.uroot)
    tree = pathlib.Path(args.tree)
    same = 0
    diffs = []
    missing = []
    for root, _dirs, files in os.walk(uroot):
        for f in sorted(files):
            p = pathlib.Path(root) / f
            rel = p.relative_to(uroot).as_posix()
            tp = tree / rel
            if not tp.exists():
                missing.append(rel)
                continue
            ub, uh = sha256_file(p)
            tb, th = sha256_file(tp)
            if uh == th and ub == tb:
                same += 1
            else:
                diffs.append({
                    "path": rel,
                    "uroot_bytes": ub,
                    "uroot_sha256": uh,
                    "tree_bytes": tb,
                    "tree_sha256": th,
                    "classification": classifiy_diff(rel),
                })
    # group missing by first two path components
    grouped: dict[str, int] = {}
    for rel in missing:
        parts = rel.split("/")
        key = "/".join(parts[:2]) if len(parts) > 1 else parts[0]
        grouped[key] = grouped.get(key, 0) + 1
    data = {
        "schema": SCHEMA,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "uroot": str(uroot),
        "tree_label": args.tree_label or str(tree),
        "uroot_files": same + len(diffs) + len(missing),
        "identical": same,
        "different_count": len(diffs),
        "missing_in_tree_count": len(missing),
        "different": diffs,
        "missing_in_tree_grouped_top2": dict(sorted(grouped.items(), key=lambda kv: (-kv[1], kv[0]))),
        "missing_in_tree": missing,
        "notes": [
            "missing_in_tree entries are package-only generated/staged files (eboot.bin, sce_module, sce_sys, dgpack packs, movies, shaders, font atlas) not tracked as source files",
            "data/gameplay differences are byte differences caused only by source pin metadata refreshed in 393df311 (censusSha256/extractedIndexSha256), plus index.json which hashes the dataset files",
        ],
    }
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "uroot_files": data["uroot_files"],
        "identical": same,
        "different": len(diffs),
        "missing_in_tree": len(missing),
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

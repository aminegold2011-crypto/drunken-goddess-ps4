#!/usr/bin/env python3
"""Audit downloaded GitHub release ps4-fake-pkg-v2.1 assets against the tag tree.

Agent-13 p95 helper evidence tool. Inputs:
  --release-dir  directory containing release.json (GitHub API JSON) and all
                 attached assets downloaded from browser_download_url
  --repo         git repo
  --tag-rev      commit the tag points to (default 35e15dee)

Checks every asset's size/sha256, compares bytes (and JSON semantics for the
three evidence JSON files) with the tag-tree blob, verifies SHA256SUMS.txt
against downloaded assets, and reports which tree paths are referenced.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys

TREE_PATHS = {
    "build-info.txt": "reports/evidence/p93/release_metadata/build-info.txt",
    "package-report.json": "reports/evidence/p93/release_metadata/package-report.json",
    "release-manifest.json": "reports/evidence/p93/release_metadata/release-manifest.json",
    "SHA256SUMS.txt": "reports/evidence/p93/release_metadata/SHA256SUMS.txt",
    "reproduce.sh": "reports/evidence/p93/release_metadata/reproduce.sh",
    "final_delivery.json": "reports/evidence/p93/final_delivery.json",
    "live_release_verification_v21.json": "reports/evidence/p93/live_release_verification_v21.json",
    "verify_p30_release_v21_artifact.json": "reports/evidence/p93/verify_p30_release_v21_artifact.json",
}


def blob(repo: str, rev: str, path: str) -> bytes | None:
    r = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{rev}:{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--release-dir", required=True)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--tag-rev", default="35e15dee")
    ap.add_argument("--json-out", required=True)
    args = ap.parse_args(argv)
    rd = args.release_dir
    rel = json.load(open(os.path.join(rd, "release.json"), encoding="utf-8"))
    out = {
        "schema": "dgps4.p95.agent13.release-assets-audit/1",
        "tool": "tools/ps4/p95/agent13/audit_release_assets_agent13.py",
        "tag_rev": args.tag_rev,
        "release": {
            "tag_name": rel.get("tag_name"),
            "target_commitish": rel.get("target_commitish"),
            "draft": rel.get("draft"),
            "prerelease": rel.get("prerelease"),
            "published_at": rel.get("published_at"),
            "html_url": rel.get("html_url"),
            "body_head": (rel.get("body") or "")[:400],
            "body_tail": (rel.get("body") or "")[-400:],
            "asset_count": len(rel.get("assets") or []),
        },
        "assets": {},
        "sha256sums": {"declared": {}, "downloaded_check": {}, "missing_pkg_expected": None},
        "tag_tree_metadata": {},
    }
    api_digest = {a["name"]: a for a in rel.get("assets") or []}
    for name, meta in sorted(api_digest.items()):
        p = os.path.join(rd, name)
        if not os.path.isfile(p):
            out["assets"][name] = {"downloaded": False, "api": meta}
            continue
        data = open(p, "rb").read()
        h = hashlib.sha256(data).hexdigest()
        tpath = TREE_PATHS.get(name)
        tb = blob(args.repo, args.tag_rev, tpath) if tpath else None
        entry = {
            "downloaded": True,
            "bytes": len(data),
            "sha256": h,
            "api_size": meta.get("size"),
            "api_digest": meta.get("digest"),
            "api_size_digest_match": (
                len(data) == meta.get("size")
                and meta.get("digest") == f"sha256:{h}"
            ),
            "tag_tree_path": tpath,
            "tag_tree_present": tb is not None,
            "tag_tree_bytes_equal": (tb == data) if tb is not None else None,
        }
        if tb is not None and tb != data and name.endswith(".json"):
            try:
                entry["json_semantically_equal"] = (
                    json.loads(tb.decode("utf-8")) == json.loads(data.decode("utf-8"))
                )
            except Exception as exc:  # pragma: no cover - evidence note
                entry["json_semantically_equal"] = f"parse-error: {exc}"
        out["assets"][name] = entry

    sums = os.path.join(rd, "SHA256SUMS.txt")
    if os.path.isfile(sums):
        for line in open(sums, encoding="utf-8").read().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            h, fn = parts[0], parts[-1]
            out["sha256sums"]["declared"][fn] = h
            fp = os.path.join(rd, fn)
            if os.path.isfile(fp):
                ah = hashlib.sha256(open(fp, "rb").read()).hexdigest()
                out["sha256sums"]["downloaded_check"][fn] = {
                    "present": True,
                    "match": ah == h,
                    "sha256": ah,
                }
            else:
                out["sha256sums"]["downloaded_check"][fn] = {
                    "present": False,
                    "match": None,
                    "expected_sha256": h,
                }
    for path in TREE_PATHS.values():
        tb = blob(args.repo, args.tag_rev, path)
        out["tag_tree_metadata"][path] = (
            None if tb is None else {"bytes": len(tb), "sha256": hashlib.sha256(tb).hexdigest()}
        )
    with open(args.json_out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(f"wrote {args.json_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

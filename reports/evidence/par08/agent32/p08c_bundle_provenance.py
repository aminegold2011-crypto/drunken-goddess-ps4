#!/usr/bin/env python3
"""Provenance check for P08-C datasets against analysis/bundle_v2/manifest.json.

For each dataset entry used by P08-C, records the manifest sha256/raw_size, the
current worktree file sha256, finds the commit whose committed blob matches the
manifest sha256, and lists the semantic JSON differences between that commit
and HEAD. Read-only.

Usage: python p08c_bundle_provenance.py --repo <worktree> --out <json>
"""
import argparse
import hashlib
import json
import pathlib
import subprocess


def git(repo, *args, binary=False):
    out = subprocess.check_output(["git", "-C", str(repo), *args])
    return out if binary else out.decode("utf-8")


def walk(a, b, path=""):
    diffs = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                diffs.append({"path": f"{path}.{k}", "old": "<absent>", "new": b[k]})
            elif k not in b:
                diffs.append({"path": f"{path}.{k}", "old": a[k], "new": "<absent>"})
            else:
                diffs.extend(walk(a[k], b[k], f"{path}.{k}"))
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            diffs.append({"path": path + ".length", "old": len(a), "new": len(b)})
        for i, (x, y) in enumerate(zip(a, b)):
            diffs.extend(walk(x, y, f"{path}[{i}]"))
    elif a != b:
        diffs.append({"path": path, "old": a, "new": b})
    return diffs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    repo = pathlib.Path(args.repo).resolve()
    manifest = json.loads((repo / "analysis/bundle_v2/manifest.json").read_text(encoding="utf-8"))
    entries = {e["path"]: e for e in manifest["entries"]}
    targets = {
        "gameplay/ui_metadata": "data/gameplay/ui_metadata.json",
        "gameplay/tips": "data/gameplay/tips.json",
        "gameplay/text": "data/gameplay/text.json",
        "data/localization/strings": "data/localization/localization.json",
        "data/ui/layouts": "analysis/ui/runtime/ui_layouts_bundle.json",
    }
    res = {"manifest": {"path": "analysis/bundle_v2/manifest.json",
                        "bytes": (repo / "analysis/bundle_v2/manifest.json").stat().st_size,
                        "sha256": hashlib.sha256((repo / "analysis/bundle_v2/manifest.json").read_bytes()).hexdigest(),
                        "head": git(repo, "rev-parse", "HEAD").strip()},
           "datasets": {}}
    for ep, rel in targets.items():
        e = entries[ep]
        raw = (repo / rel).read_bytes()
        head_sha = hashlib.sha256(raw).hexdigest()
        item = {
            "source_file": rel,
            "manifest_sha256": e["sha256"],
            "manifest_raw_size": e["raw_size"],
            "head_sha256": head_sha,
            "head_bytes": len(raw),
            "byte_match": head_sha == e["sha256"],
            "matching_commit": None,
            "semantic_diffs_vs_matching_commit": None,
            "semantic_diff_fields": [],
        }
        if item["byte_match"]:
            item["matching_commit"] = "HEAD"
        else:
            commits = git(repo, "log", "--format=%H", "--", rel).split()
            for c in commits[:50]:
                try:
                    data = git(repo, "show", f"{c}:{rel}", binary=True)
                except subprocess.CalledProcessError:
                    continue
                if hashlib.sha256(data).hexdigest() == e["sha256"]:
                    item["matching_commit"] = c
                    old_obj = json.loads(data.decode("utf-8"))
                    new_obj = json.loads(raw.decode("utf-8"))
                    diffs = walk(old_obj, new_obj)
                    item["semantic_diffs_vs_matching_commit"] = len(diffs)
                    item["semantic_diff_fields"] = diffs[:20]
                    break
        res["datasets"][ep] = item
    out = pathlib.Path(args.out)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for ep, item in res["datasets"].items():
        print(ep, "match=", item["byte_match"], "commit=", (item["matching_commit"] or "?")[:12],
              "semantic_diffs=", item["semantic_diffs_vs_matching_commit"])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Generate reports/evidence/p93/v21_expectation.json from measured v2.1 artifacts.

All hashes/bytes are computed from the actual release directory, package
report, build-info and reproduce.sh so the live verifier pins exactly what was
built and uploaded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--release-dir", required=True)
    ap.add_argument("--release-id", type=int, required=True)
    ap.add_argument("--target-commit", required=True)
    ap.add_argument("--tag", default="ps4-fake-pkg-v2.1")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rel = Path(a.release_dir).resolve()
    rep = json.loads((rel / "package-report.json").read_text(encoding="utf-8"))
    man = json.loads((rel / "release-manifest.json").read_text(encoding="utf-8"))
    bi: dict[str, str] = {}
    for line in (rel / "build-info.txt").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            bi[k.strip()] = v.strip()
    rep_text = (rel / "reproduce.sh").read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^#\s*repo_commit_at_build='([0-9a-f]{40})'$", rep_text, re.M)
    if not m:
        raise SystemExit("repo_commit_at_build not found in reproduce.sh")
    repo_commit = m.group(1)

    pkg = rep["package"]
    elf = rep["app"]["elf"]
    eboot = rep["app"]["eboot"]
    assets: dict[str, dict] = {}
    for f in sorted(man["files"], key=lambda x: x["name"]):
        p = rel / f["name"]
        assets[f["name"]] = {"bytes": p.stat().st_size, "sha256": sha(p)}
    for p in man["parts"]:
        f = rel / p["name"]
        assets[p["name"]] = {"bytes": f.stat().st_size, "sha256": sha(f)}
    for n in ("release-manifest.json", "SHA256SUMS.txt"):
        f = rel / n
        assets[n] = {"bytes": f.stat().st_size, "sha256": sha(f)}
    # Verify the measured files match what the manifest claims.
    for x in man.get("files", []) + man.get("parts", []):
        name = x["name"]
        assert assets.get(name) == {"bytes": x["bytes"], "sha256": x["sha256"]}, name

    extras = []
    for e in rep["staging"]["extras"]:
        extras.append({"kind": e["kind"], "path": e["path"], "bytes": e["bytes"], "sha256": e["sha256"]})
    extras.sort(key=lambda x: x["path"])

    exp = {
        "schema": "dgps4.p93.v21-expectation/1",
        "tag": a.tag,
        "release_id": a.release_id,
        "target_commit": a.target_commit,
        "draft": False,
        "prerelease": True,
        "supersedes_tag": "ps4-fake-pkg-v2.0",
        "elf_under_test": elf["sha256"],
        "asset_count": len(assets),
        "total_bytes": sum(r["bytes"] for r in assets.values()),
        "assets": {k: assets[k] for k in sorted(assets)},
        "pkg": {"name": pkg["name"], "bytes": pkg["bytes"], "sha256": pkg["sha256"], "magic": pkg["magic"]},
        "app": {
            "elf": {"bytes": elf["bytes"], "sha256": elf["sha256"], "magic": elf["magic"]},
            "eboot": {"bytes": eboot["bytes"], "sha256": eboot["sha256"], "magic": eboot["magic"]},
        },
        "parts": [{"name": p["name"], "sha256": p["sha256"], "bytes": p["bytes"]} for p in man["parts"]],
        "pkg_files": {
            n: assets[n] for n in ("release-manifest.json", "SHA256SUMS.txt", "package-report.json", "build-info.txt", "reproduce.sh")
        },
        "chunk_bytes": man["split"]["chunk_bytes"],
        "extras": extras,
        "staging": {
            "file_count": rep["staging"]["file_count"],
            "asset_file_count": rep["staging"]["asset_file_count"],
            "extra_asset_file_count": rep["staging"]["extra_asset_file_count"],
        },
        "validation": {
            "pkg_validate_ok": pkg["pkg_validate"]["ok_checks"],
            "pkg_validate_fail": pkg["pkg_validate"]["fail_checks"],
            "pkg_extract_checked": rep["validation"]["pkg_extract"]["checked_files"],
            "pkg_extract_matched": rep["validation"]["pkg_extract"]["matched_files"],
        },
        "repo_commit_at_build": repo_commit,
        "shader_dir": bi["shader_dir"],
        "prepared_movies_manifest": bi["prepared_movies_manifest"],
    }
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(exp, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {out} assets={exp['asset_count']} total_bytes={exp['total_bytes']} pkg={exp['pkg']['sha256']} elf={exp['elf_under_test']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

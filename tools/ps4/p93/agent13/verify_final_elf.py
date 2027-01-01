#!/usr/bin/env python3
"""Verify the p93 pre-fix PS4 GNM-ON ELF build and its 5 p28 GNM source blobs.

HISTORICAL / DO NOT USE AS A RELEASE APPROVAL (superseded 2027-01-01):
be81fbd2 is the pre-fix ELF built through Git Bash without MSYS_NO_PATHCONV=1;
it embeds the host-mangled shader directory
``C:/Program Files/Git/app0/assets/shaders`` at 0x531030 and was REJECTED after
the PS4 crash investigation.  The canonical final ELF is a1b86d9f
(p95+p87 on 5ad3c14a, 8,561,560 B) and the current extracted-tree audit tool
is ``verify_final_pkg_agent13.py`` in this directory.  This script is kept only
to reproduce the pre-fix build evidence (8424520 B, sha256 be81fbd2...).

Agent-13 (helper for p93) independent reproduction: building the tree at
origin/agent-51/help-p92 ef7b95f4 with the five GNM files from
origin/agent-13/p28 (5b7ab1b0) using OpenOrbis v0.5.4 + OpenGNM libopengnm.a
(sha256 fd82adff...) + clang/lld 20.1.8 + cmake 3.31.6 + ninja 1.13.2 produces
the exact pre-fix ELF byte-for-byte.

Usage:
  python verify_final_elf.py --elf <drunken_goddess.elf> \
      [--source-dir <tree with the 5 GNM files>] [--json-out <path>]

Exit code 0 = all supplied checks PASS, 1 = mismatch / missing file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

EXPECTED_ELF_SHA256 = (
    "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
)
EXPECTED_ELF_BYTES = 8424520

# The five GNM files supplied by origin/agent-13/p28 @ 5b7ab1b0 (identical to
# origin/agent-48/p92 @ 078516f5). On origin/agent-51/help-p92 @ ef7b95f4 and
# origin/agent-51/p93 @ a8fc9f2a, three of them are absent (gnm_prepare.sh,
# dg_scene3d.vert.glsl, dg_scene3d.frag.glsl) and two differ from the p28
# versions (build-ps4-runtime.sh a51 blob 0ac43cca vs p28 bca894ae;
# compile_shaders.py a51 blob fedfdec2 vs p28 dbac0690). Building ef7b95f4
# with these five p28 files reproduces be81fbd2 byte-for-byte.
GNM_SOURCE_BLOBS = {
    "scripts/ps4/ci/gnm_prepare.sh": {
        "sha256": "8958e4b729334513762e3b138bbcd74d949343e290b3eedf603268705293d1d2",
        "bytes": 6377,
        "git_blob": "645e001856d4d1c3e44692737bdc074a60a58b1c",
        "origin": "origin/agent-13/p28",
    },
    "scripts/ps4/ci/build-ps4-runtime.sh": {
        "sha256": "36b3823cbbf6db5dec263de942818ed0f61dd57588000c6d7672184162c665d3",
        "bytes": 22426,
        "git_blob": "36b3823cbbf6db5dec263de942818ed0f61dd57588000c6d7672184162c665d3",
        "origin": "origin/agent-13/p28",
    },
    "src/render/ps4/scripts/compile_shaders.py": {
        "sha256": "81b016a38cc20746ae2e746110fea2e7811e3c057de9d5e752b5b5119ce786cc",
        "bytes": 6778,
        "git_blob": "dbac06906bdf0a45ddf0418c11ab3b5e45a60521",
        "origin": "origin/agent-13/p28",
    },
    "src/render/ps4/shaders/dg_scene3d.vert.glsl": {
        "sha256": "7c6532a6d5a034496b8df61abc2ded567a318a121ead64db935f4f53d4c6b50c",
        "bytes": 2478,
        "git_blob": "6a29538dd82327db1f8d8782e35b33e6b90d7565",
        "origin": "origin/agent-13/p28",
    },
    "src/render/ps4/shaders/dg_scene3d.frag.glsl": {
        "sha256": "92c9523e377cfe80bdd9f2fb7ff6ba9f581abf0c98308157e276354bf95c9b8e",
        "bytes": 1496,
        "git_blob": "316c4a45c11239f3c5762499cfd4258f9e05c0eb",
        "origin": "origin/agent-13/p28",
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_elf(path: Path) -> dict:
    out = {"path": str(path), "exists": path.is_file()}
    if not path.is_file():
        out.update({"pass": False, "error": "file not found"})
        return out
    out["bytes"] = path.stat().st_size
    out["sha256"] = sha256_file(path)
    out["expected_bytes"] = EXPECTED_ELF_BYTES
    out["expected_sha256"] = EXPECTED_ELF_SHA256
    out["pass"] = (
        out["bytes"] == EXPECTED_ELF_BYTES and out["sha256"] == EXPECTED_ELF_SHA256
    )
    return out


def verify_gmn_sources(tree: Path) -> dict:
    entries = {}
    ok = True
    for rel, exp in GNM_SOURCE_BLOBS.items():
        p = tree / rel
        item = {"exists": p.is_file(), "expected_sha256": exp["sha256"],
                "expected_bytes": exp["bytes"], "origin": exp["origin"]}
        if p.is_file():
            item["sha256"] = sha256_file(p)
            item["bytes"] = p.stat().st_size
            item["pass"] = (
                item["sha256"] == exp["sha256"] and item["bytes"] == exp["bytes"]
            )
        else:
            item["pass"] = False
        ok = ok and item["pass"]
        entries[rel] = item
    return {"tree": str(tree), "files": entries, "pass": ok}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--elf", help="built drunken_goddess.elf to verify")
    ap.add_argument("--source-dir", help="source tree containing the 5 GNM blobs")
    ap.add_argument("--json-out", help="write JSON summary to this path")
    args = ap.parse_args(argv)
    if not args.elf and not args.source_dir:
        ap.error("at least one of --elf or --source-dir is required")

    report = {
        "schema": "dgps4.p93.agent13.final_elf_check/1",
        "elf": verify_elf(Path(args.elf)) if args.elf else None,
        "gmn_sources": verify_gmn_sources(Path(args.source_dir))
        if args.source_dir
        else None,
    }
    checks = []
    if report["elf"] is not None:
        checks.append(report["elf"]["pass"])
    if report["gmn_sources"] is not None:
        checks.append(report["gmn_sources"]["pass"])
    report["pass"] = bool(checks) and all(checks)
    text = json.dumps(report, indent=2, sort_keys=True)
    print(text)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

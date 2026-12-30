#!/usr/bin/env python3
"""Append the 3 missing /app0 runtime inputs to a p93 runtime extras TSV.

a30's interim runtime staging (318 extras, manifest schema
dgps4.p93.agent30-runtime-staging/1) omits three JSON files that the final
source tree loads during boot:

  analysis/gameplay/blueprint_probe.json   (boot_slice.cpp:59)
  analysis/gameplay/extracted/event_scripts/title.json (boot_slice.cpp:60)
  analysis/video/video_inventory.json      (boot_slice.cpp:61)

Host-side dg_boot_slice_cli built from the final tree fails at each omission;
all three added reaches title (ok=true). This tool verifies those three files
against the final tree (pinned sha256/size from origin/agent-51/help-p92 @
ef7b95f4) and writes a combined TSV for PS4_EXTRA_FILE_LIST (see
origin/agent-30/help-p93 staging patch).

Modes:
  base-only (no --shader-dir/--prepared-movies-manifest):
    310-line TSV + 3 = 313 lines, intended to be passed alongside the existing
    PS4_SHADER_DIR (7 .sb) and PS4_PREPARED_MOVIES_MANIFEST (1 file) env vars
    (310 + 7 + 1 = a30's 318 extras, + 3 = 321).
  standalone (--shader-dir + --prepared-movies-manifest supplied):
    appends the 7 staged assets/shaders/*.sb + assets/prepared_movies_manifest.json
    and the 3 addendum files -> 321-line standalone TSV.

Usage:
  python make_runtime_extras_addendum.py --source-repo <final_tree> \
      --base-tsv <310-line TSV> --out-tsv <out.tsv> [--json-out <path>] \
      [--shader-dir <dir with 7 .sb>] [--prepared-movies-manifest <file>]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SHADER_NAMES = [
    "clear.frag.sb",
    "dg_2d.frag.sb",
    "dg_2d.vert.sb",
    "dg_scene3d.frag.sb",
    "dg_scene3d.vert.sb",
    "tri_static.frag.sb",
    "tri_static.vert.sb",
]

ADDENDUM = {
    "analysis/gameplay/blueprint_probe.json": {
        "sha256": "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
        "bytes": 119926,
    },
    "analysis/gameplay/extracted/event_scripts/title.json": {
        "sha256": "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
        "bytes": 8457,
    },
    "analysis/video/video_inventory.json": {
        "sha256": "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
        "bytes": 491557,
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-repo", required=True)
    ap.add_argument("--base-tsv", required=True)
    ap.add_argument("--out-tsv", required=True)
    ap.add_argument("--json-out")
    ap.add_argument("--shader-dir", help="dir with the 7 compiled .sb shaders")
    ap.add_argument("--prepared-movies-manifest",
                    help="prepared_movies_manifest.json staged at assets/")
    args = ap.parse_args(argv)
    if bool(args.shader_dir) != bool(args.prepared_movies_manifest):
        ap.error("--shader-dir and --prepared-movies-manifest must be used together")

    repo = Path(args.source_repo).resolve()
    base_lines = []
    seen = set()
    for lineno, raw in enumerate(
        Path(args.base_tsv).read_text(encoding="utf-8").splitlines(), 1
    ):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        parts = raw.split("\t")
        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise SystemExit(f"{args.base_tsv}:{lineno}: expected HOST<TAB>STAGE")
        stage = parts[1].strip().replace("\\", "/")
        if stage in seen:
            raise SystemExit(f"{args.base_tsv}:{lineno}: duplicate stage {stage}")
        seen.add(stage)
        base_lines.append((parts[0].strip(), stage))

    addendum = []
    for stage_rel, exp in ADDENDUM.items():
        if stage_rel in seen:
            raise SystemExit(f"base TSV already contains {stage_rel}")
        host = (repo / stage_rel).resolve()
        if not host.is_file():
            raise SystemExit(f"source file missing: {host}")
        got_sha = sha256_file(host)
        got_bytes = host.stat().st_size
        if got_sha != exp["sha256"] or got_bytes != exp["bytes"]:
            raise SystemExit(
                f"source mismatch for {stage_rel}: {got_sha} {got_bytes} "
                f"(expected {exp['sha256']} {exp['bytes']})"
            )
        addendum.append({"host": host.as_posix(), "stage": stage_rel,
                         "bytes": got_bytes, "sha256": got_sha})

    auto_appended = []
    if args.shader_dir:
        shader_dir = Path(args.shader_dir).resolve()
        for name in SHADER_NAMES:
            host = (shader_dir / name).resolve()
            if not host.is_file():
                raise SystemExit(f"shader missing: {host}")
            stage = f"assets/shaders/{name}"
            if stage in seen:
                raise SystemExit(f"base TSV already contains {stage}")
            seen.add(stage)
            auto_appended.append({
                "host": host.as_posix(), "stage": stage,
                "bytes": host.stat().st_size, "sha256": sha256_file(host),
            })
        pm = Path(args.prepared_movies_manifest).resolve()
        if not pm.is_file():
            raise SystemExit(f"prepared manifest missing: {pm}")
        stage = "assets/prepared_movies_manifest.json"
        if stage in seen:
            raise SystemExit(f"base TSV already contains {stage}")
        seen.add(stage)
        auto_appended.append({
            "host": pm.as_posix(), "stage": stage,
            "bytes": pm.stat().st_size, "sha256": sha256_file(pm),
        })

    out_path = Path(args.out_tsv)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{h}\t{s}" for h, s in base_lines]
    lines += [f"{a['host']}\t{a['stage']}" for a in auto_appended]
    lines += [f"{a['host']}\t{a['stage']}" for a in addendum]
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    summary = {
        "schema": "dgps4.p93.agent13.runtime_extras_addendum/1",
        "base_tsv": str(Path(args.base_tsv).name),
        "base_count": len(base_lines),
        "auto_appended": auto_appended,
        "auto_appended_count": len(auto_appended),
        "addendum": addendum,
        "addendum_count": len(addendum),
        "combined_count": len(lines),
        "out_tsv": out_path.as_posix(),
    }
    text = json.dumps(summary, indent=2, sort_keys=True)
    print(text)
    if args.json_out:
        jp = Path(args.json_out)
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

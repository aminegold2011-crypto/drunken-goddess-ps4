#!/usr/bin/env python3
"""Audit /app0 runtime input staging for the p93 final (be81fbd2) PS4 runtime.

Source-grounded: every required entry below is loaded by the final tree
(origin/agent-51/help-p92 @ ef7b95f4 + 5 GNM blobs from origin/agent-13/p28)
with `allow_missing_assets = false` (ps4_entry.cpp:382), so a missing file
fails startup or boot-to-title. Derived inputs (widget layouts, font atlas
pages, prepared movie outputs) are read from the final source tree when
--source-repo is supplied.

Usage:
  python audit_runtime_staging.py (--staging-manifest JSON | --extra-tsv TSV | --stage-dir DIR)
      [--source-repo <final tree>] [--json-out <path>]

Exit code 0 = COMPLETE, 1 = INCOMPLETE (missing required inputs or hash drift).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

# Direct loaders in the final tree. Anchor = file:line in ef7b95f4 (+p28 blobs).
REQUIRED_FATAL = [
    ("data/config/boot_config.json", "src/bootslice/boot_slice.cpp:58"),
    ("analysis/gameplay/blueprint_probe.json", "src/bootslice/boot_slice.cpp:59"),
    ("analysis/gameplay/extracted/event_scripts/title.json", "src/bootslice/boot_slice.cpp:60"),
    ("analysis/video/video_inventory.json", "src/bootslice/boot_slice.cpp:61"),
    ("analysis/fonts/font_atlas_manifest.json", "src/ps4_app/runtime_engine.cpp:346"),
    ("data/ui/font_manifest.json", "src/ps4_app/runtime_engine.cpp:348"),
    ("data/ui/font_cmap_ranges.json", "src/loc_ui/loc_ui_runtime.cpp:709"),
    ("analysis/ui/runtime/ui_texture_index.json", "src/ps4_app/runtime_engine.cpp:366"),
    ("analysis/ui/runtime/p18_flow_bindings.json", "src/ps4_app/runtime_engine.cpp:388"),
    ("analysis/ui/layouts/index.json", "src/ui/runtime/ui_catalog.cpp:270 load_repo"),
    ("analysis/gameplay/story_bundle.json", "src/ps4_app/runtime_engine.cpp:422"),
    ("data/audio/audio_cue_manifest.json", "src/ps4_app/runtime_engine.cpp:491"),
    ("analysis/video/prepared_movies_manifest.json", "src/ps4_app/runtime_engine.cpp:515"),
    ("data/localization/index.json", "src/loc_ui/loc_ui_runtime.cpp:707"),
    ("data/localization/localization.json", "src/loc_ui/loc_ui_runtime.cpp:724"),
]

# 7 GNM shaders staged under /app0/assets/shaders (PS4_SHADER_DIR).
REQUIRED_SHADERS = [
    "assets/shaders/clear.frag.sb",
    "assets/shaders/dg_2d.frag.sb",
    "assets/shaders/dg_2d.vert.sb",
    "assets/shaders/dg_scene3d.frag.sb",
    "assets/shaders/dg_scene3d.vert.sb",
    "assets/shaders/tri_static.frag.sb",
    "assets/shaders/tri_static.vert.sb",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(path: Path) -> dict[str, dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for item in data.get("files", []):
        if isinstance(item, dict) and item.get("stage_path"):
            out[item["stage_path"]] = {
                "sha256": item.get("sha256"),
                "bytes": item.get("bytes"),
            }
    return out


def load_tsv(path: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        parts = raw.split("\t")
        if len(parts) != 2 or not parts[1]:
            raise SystemExit(f"{path}:{lineno}: expected HOST<TAB>STAGE")
        out[parts[1].strip().replace("\\", "/")] = {}
    return out


def load_dir(root: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            out[rel] = {"sha256": sha256_file(path), "bytes": path.stat().st_size}
    return out


def derived_requirements(source: Path) -> tuple[list[tuple[str, str]], dict[str, dict]]:
    """Return derived (stage_path, anchor) pairs and expected source hashes."""
    derived: list[tuple[str, str]] = []
    hashes: dict[str, dict] = {}

    idx_path = source / "analysis/ui/layouts/index.json"
    if idx_path.is_file():
        idx = json.loads(idx_path.read_text(encoding="utf-8"))
        for pkg in idx.get("packages", []):
            wo = pkg.get("widget_output")
            if isinstance(wo, str) and wo:
                rel = "analysis/ui/layouts/" + wo
                derived.append((rel, "analysis/ui/layouts/index.json widget_output"))
                src = source / rel
                if src.is_file():
                    hashes[rel] = {"sha256": sha256_file(src), "bytes": src.stat().st_size}

    atlas_path = source / "analysis/fonts/font_atlas_manifest.json"
    if atlas_path.is_file():
        atlas = json.loads(atlas_path.read_text(encoding="utf-8"))
        for page in atlas.get("pages", []):
            f = page.get("file")
            if isinstance(f, str) and f:
                rel = "analysis/fonts/atlas/" + f
                derived.append((rel, "analysis/fonts/font_atlas_manifest.json pages[].file"))
                hashes[rel] = {
                    "sha256": page.get("sha256"),
                    "bytes": page.get("bytes"),
                }

    movies_path = source / "analysis/video/prepared_movies_manifest.json"
    if movies_path.is_file():
        movies = json.loads(movies_path.read_text(encoding="utf-8"))
        for video in movies.get("videos", []):
            rel = video.get("output_relpath")
            if isinstance(rel, str) and rel:
                derived.append((rel, "analysis/video/prepared_movies_manifest.json output_relpath"))
                src = source / rel
                if src.is_file():
                    hashes[rel] = {"sha256": sha256_file(src), "bytes": src.stat().st_size}
    return derived, hashes


def expected_hash_for(source: Path, rel: str) -> dict | None:
    p = source / rel
    if p.is_file():
        return {"sha256": sha256_file(p), "bytes": p.stat().st_size}
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--staging-manifest")
    src.add_argument("--extra-tsv")
    src.add_argument("--stage-dir")
    ap.add_argument("--source-repo")
    ap.add_argument("--label", default="")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)

    if args.staging_manifest:
        staged = load_manifest(Path(args.staging_manifest))
        input_kind, input_ref = "staging-manifest", Path(args.staging_manifest).name
    elif args.extra_tsv:
        staged = load_tsv(Path(args.extra_tsv))
        input_kind, input_ref = "extra-tsv", Path(args.extra_tsv).name
    else:
        staged = load_dir(Path(args.stage_dir))
        input_kind, input_ref = "stage-dir", str(Path(args.stage_dir))

    source = Path(args.source_repo).resolve() if args.source_repo else None
    derived: list[tuple[str, str]] = []
    hashes: dict[str, dict] = {}
    if source is not None:
        derived, hashes = derived_requirements(source)

    required_fatal = list(REQUIRED_FATAL)
    missing_fatal = [
        {"path": rel, "anchor": anchor}
        for rel, anchor in required_fatal
        if rel not in staged
    ]
    missing_derived = [
        {"path": rel, "anchor": anchor}
        for rel, anchor in derived
        if rel not in staged
    ]
    missing_shaders = [
        {"path": rel, "anchor": "7 GNM shaders from compile_shaders.py"}
        for rel in REQUIRED_SHADERS
        if rel not in staged
    ]

    # Hash cross-check against the final source tree / manifest records.
    mismatches = []
    checked = 0
    for rel, entry in sorted(staged.items()):
        exp = None
        if source is not None and (source / rel).is_file():
            exp = expected_hash_for(source, rel)
        elif rel in hashes:
            exp = hashes[rel]
        if not exp or not exp.get("sha256"):
            continue
        got = entry.get("sha256")
        if got:
            checked += 1
            if got != exp["sha256"]:
                mismatches.append({"path": rel, "expected": exp["sha256"], "got": got})
        if entry.get("bytes") is not None and exp.get("bytes") is not None:
            if entry["bytes"] != exp["bytes"]:
                mismatches.append(
                    {"path": rel, "expected_bytes": exp["bytes"], "got_bytes": entry["bytes"]}
                )

    required_total = len(required_fatal) + len(derived) + len(REQUIRED_SHADERS)
    missing_total = len(missing_fatal) + len(missing_derived) + len(missing_shaders)
    report = {
        "schema": "dgps4.p93.agent13.runtime_staging_audit/1",
        "label": args.label,
        "input_kind": input_kind,
        "input_ref": input_ref,
        "staged_count": len(staged),
        "required_fatal_count": len(required_fatal),
        "required_derived_count": len(derived),
        "required_shader_count": len(REQUIRED_SHADERS),
        "required_total": required_total,
        "missing_required_fatal": missing_fatal,
        "missing_derived": missing_derived,
        "missing_shaders": missing_shaders,
        "missing_total": missing_total,
        "hash_checked": checked,
        "hash_mismatches": mismatches,
        "verdict": "COMPLETE" if missing_total == 0 and not mismatches else "INCOMPLETE",
    }
    text = json.dumps(report, indent=2, sort_keys=True)
    print(text)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    return 0 if report["verdict"] == "COMPLETE" else 1


if __name__ == "__main__":
    sys.exit(main())

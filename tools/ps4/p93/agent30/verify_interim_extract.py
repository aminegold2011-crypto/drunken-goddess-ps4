#!/usr/bin/env python3
"""Independent hash audit of an extracted agent-30 interim FPKG.

Given package-report.json from a package_full.py full build and the
PkgTool pkg_extract output directory (containing uroot/), recompute
size + SHA-256 for every staged non-header file and audit the runtime
staging required by the PS4 entry (ef7b95f4 / p92 source):

  - /app0/analysis/fonts/font_atlas_manifest.json
  - /app0/analysis/fonts/atlas/font_atlas_000.r8 .. 046.r8 (47 pages)
  - /app0/data/ui/font_manifest.json
  - /app0/analysis/ui/runtime/ui_texture_index.json
  - /app0/analysis/ui/runtime/p18_flow_bindings.json
  - /app0/analysis/ui/inputs/p44/ui_nav_rules.json (optional fidelity file)
  - /app0/analysis/ui/layouts/{index,screens}.json + referenced layout files
  - /app0/analysis/ui/widget_inventory.json
  - /app0/analysis/gameplay/story_bundle.json
  - /app0/analysis/gameplay/extracted/text/ (17 tables + index.json)
  - /app0/analysis/video/prepared_movies_manifest.json
  - /app0/data/audio/audio_cue_manifest.json
  - /app0/data/localization/localization.json
  - /app0/movies/prepared_movies_manifest.json + movie_00..84.mp4
  - /app0/assets/manifest.json + 10 packs + 85 loose videos + 7 shaders +
    prepared_movies_manifest.json

Usage:
  python verify_interim_extract.py --report <package-report.json>
      --extract <pkg_extract-out-dir> [--json <out.json>]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", required=True)
    ap.add_argument("--extract", required=True)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    staging = report["staging"]
    root = Path(args.extract) / "uroot"
    checks: list[dict] = []

    def chk(cid: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    chk("extract.uroot", root.is_dir(), str(root))

    staged = [
        rec
        for rec in staging["files"]
        if rec.get("kind") != "icon" and rec.get("header_entry") is not True
    ]
    extracted = {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()}
    expected = {rec["path"]: rec for rec in staged}
    missing = sorted(set(expected) - set(extracted))
    extra = sorted(set(extracted) - set(expected))
    chk("extract.all_staged_present", not missing,
        f"staged={len(staged)} extracted={len(extracted)} missing={missing[:5]}")
    chk("extract.extra_files", extra == ["sce_sys/keystone"],
        f"extra={extra}")

    bad: list[str] = []
    for rel, rec in expected.items():
        p = extracted.get(rel)
        if p is None:
            continue
        if p.stat().st_size != rec["bytes"] or sha256_file(p) != rec["sha256"]:
            bad.append(rel)
    chk("extract.staged_hashes", not bad,
        f"checked={len(expected)} mismatched={len(bad)} sample={bad[:5]}")

    # kind/path audit for the interim layout
    by_top = Counter(rec["path"].split("/")[0] for rec in staged)
    by_kind = Counter(rec["kind"] for rec in staged)
    chk("staging.top_level",
        by_top == Counter({"analysis": 181, "assets": 104, "movies": 86, "data": 43,
                           "sce_module": 2, "eboot.bin": 1, "sce_sys": 1}),
        json.dumps(dict(by_top), sort_keys=True))
    chk("staging.kinds",
        by_kind == Counter({"extra": 311, "loose": 85, "pack": 10, "shader": 7,
                            "toolchain-sample": 3, "app": 1, "manifest": 1}),
        json.dumps(dict(by_kind), sort_keys=True))

    # runtime file audit
    required = [
        "analysis/fonts/font_atlas_manifest.json",
        "analysis/ui/runtime/ui_texture_index.json",
        "analysis/ui/runtime/p18_flow_bindings.json",
        "analysis/ui/inputs/p44/ui_nav_rules.json",
        "analysis/ui/layouts/index.json",
        "analysis/ui/layouts/screens.json",
        "analysis/ui/widget_inventory.json",
        "analysis/gameplay/story_bundle.json",
        "analysis/gameplay/extracted/text/index.json",
        "analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json",
        "analysis/gameplay/extracted/text/DA_LocalizeTextData_System.json",
        "analysis/gameplay/extracted/text/DA_LocalizeTextData_Trick.json",
        "analysis/video/prepared_movies_manifest.json",
        "data/ui/font_manifest.json",
        "data/audio/audio_cue_manifest.json",
        "data/localization/localization.json",
        "data/config/input_map.json",
        "movies/prepared_movies_manifest.json",
        "assets/manifest.json",
        "assets/prepared_movies_manifest.json",
        "assets/packs/ui.dgpack",
        "assets/packs/data.dgpack",
        "assets/packs/core.dgpack",
        "assets/video/movie_00.mp4",
        "assets/video/movie_84.mp4",
    ]
    for f in sorted((root / "assets" / "shaders").glob("*.sb")):
        if f.name not in required:
            required.append("assets/shaders/" + f.name)
    missing_req = [r for r in required if not (root / r).is_file()]
    chk("runtime.required_files", not missing_req,
        f"required={len(required)} missing={missing_req[:5]}")

    # font atlas manifest covers all pages, pages present on disk
    atlas_p = root / "analysis/fonts/font_atlas_manifest.json"
    if atlas_p.is_file():
        atlas = json.loads(atlas_p.read_text(encoding="utf-8"))
        pages = atlas.get("pages", [])
        page_bad = []
        for pg in pages:
            fp = root / "analysis/fonts/atlas" / pg["file"]
            if not fp.is_file() or fp.stat().st_size != pg["bytes"] \
                    or sha256_file(fp) != pg["sha256"]:
                page_bad.append(pg["file"])
        chk("runtime.font_atlas_pages", len(pages) == 47 and not page_bad,
            f"pages={len(pages)} bad={page_bad[:5]} atlas_bytes={sum(int(p.get('bytes', 0)) for p in pages)}")
    else:
        chk("runtime.font_atlas_pages", False, "manifest missing")

    # UI layouts: every package file referenced by index.json exists.
    idx_p = root / "analysis/ui/layouts/index.json"
    if idx_p.is_file():
        idx = json.loads(idx_p.read_text(encoding="utf-8"))
        pkgs = idx.get("packages", [])
        missing_layouts = []
        for pkg in pkgs:
            # WidgetCatalog::load_layouts opens join_path(layouts_dir, widget_output)
            rel = pkg.get("widget_output")
            if not rel or not (root / "analysis/ui/layouts" / rel).is_file():
                missing_layouts.append(rel or pkg.get("file"))
        chk("runtime.ui_layouts", len(pkgs) > 0 and not missing_layouts,
            f"packages={len(pkgs)} missing={missing_layouts[:5]}")
    else:
        chk("runtime.ui_layouts", False, "index missing")

    # movies: 85 payloads at both /app0/movies and /app0/assets/video
    movie_bad = []
    movie_files = sorted((root / "movies").glob("*.mp4"))
    for mp in movie_files:
        vp = root / "assets" / "video" / mp.name
        if not vp.is_file() or vp.stat().st_size != mp.stat().st_size \
                or sha256_file(vp) != sha256_file(mp):
            movie_bad.append(mp.name)
    chk("runtime.movies", len(movie_files) == 85 and not movie_bad,
        f"movies={len(movie_files)} bad={movie_bad[:5]}")

    out = {
        "schema": "dgps4.p93.agent30-interim-extract-audit/1",
        "extract": str(root),
        "report": str(Path(args.report).resolve()),
        "checks": checks,
        "summary": {
            "total": len(checks),
            "passed": sum(1 for c in checks if c["ok"]),
            "failed": sum(1 for c in checks if not c["ok"]),
        },
    }
    if args.json:
        Path(args.json).write_text(json.dumps(out, indent=1), encoding="utf-8")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["id"] + " :: " + c["detail"])
    print("SUMMARY", out["summary"])
    return 0 if out["summary"]["failed"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())

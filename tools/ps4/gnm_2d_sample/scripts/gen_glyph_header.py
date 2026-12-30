#!/usr/bin/env python3
"""Generate the p60 PS4 GNM 2D sample glyph/asset header.

Reads the committed runtime font atlas metrics manifest
(``analysis/fonts/font_atlas_manifest.json``, schema ``dg.font-atlas/1``) plus
``tools/ps4/gnm_2d_sample/assets.lock.json`` and emits a self-contained C++
header (``sample_glyphs.h``) with:

* the glyph metrics (atlas rect, bearings, advance with GPOS kerning applied)
  for every character of the three sample text runs, all on atlas page 39
  (``font_atlas_039.r8``, ``oswald_medium`` at size_q4 192 = 48 px and 96 =
  24 px);
* the line metrics (ascent/descent/line_gap/line_height in 1/64 px) for those
  face/size records;
* the staged-asset lock table (relative path, byte length, FNV-1a 64) that
  the on-console sample checks after loading each real asset from
  ``/app0/assets``.

No glyph bitmaps are embedded: the real 1024x1024 R8 atlas page baked by
``tools/assets/bake_font_atlas.py`` is staged as a payload and uploaded to GNM
as ``GNM_FMT_R8_UNORM``.

Exit codes: 0 success, 1 validation error, 2 usage/IO error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SAMPLE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SAMPLE_DIR.parent.parent.parent

DEFAULT_MANIFEST = REPO_ROOT / "analysis" / "fonts" / "font_atlas_manifest.json"
DEFAULT_ASSETS_LOCK = SAMPLE_DIR / "assets.lock.json"

# Sample text runs in a 1280x720 frame (top-left pixel origin, baseline y).
# One face (oswald_medium) at two baked sizes; all glyphs live on page 39.
TEXT_RUNS = [
    {
        "label": "title",
        "face": "oswald_medium",
        "size_q4": 192,  # 48 px
        "text": "DRUNKEN GODDESS",
        "origin_x": 500.0,
        "baseline_y": 320.0,
        "color": (1.0, 1.0, 1.0, 1.0),
    },
    {
        "label": "subtitle",
        "face": "oswald_medium",
        "size_q4": 96,  # 24 px
        "text": "PS4 GNM 2D SAMPLE",
        "origin_x": 500.0,
        "baseline_y": 392.0,
        "color": (1.0, 0.85, 0.55, 1.0),
    },
    {
        "label": "detail",
        "face": "oswald_medium",
        "size_q4": 96,  # 24 px
        "text": "real BC7 + BC3 + R8 atlas",
        "origin_x": 500.0,
        "baseline_y": 444.0,
        "color": (0.65, 0.80, 1.0, 1.0),
    },
]

EXPECTED_PAGE = 39
EXPECTED_ATLAS_SIZE = 1024
EXPECTED_PAGE_SHA256 = "e9d262b4486e6fd0ce002a8c633b7aff3b96b89ef40511824af00aa287cb270e"


def round_half_away(num: int, den: int) -> int:
    """Deterministic round-half-away-from-zero for num/den (den > 0)."""
    if den <= 0:
        raise ValueError("denominator must be positive")
    if num >= 0:
        return (2 * num + den) // (2 * den)
    return -((-2 * num + den) // (2 * den))


def c_float(value: float) -> str:
    text = f"{float(value):.6f}".rstrip("0").rstrip(".")
    if text in ("", "-0", "-"):
        text = "0"
    if "." not in text:
        text += ".0"
    return text + "f"


def c_hex64(value: str) -> str:
    text = value.lower()
    if not text.startswith("0x"):
        text = "0x" + text
    int(text, 16)  # validate
    return text + "ull"


def load_json(path: Path) -> tuple[dict, bytes]:
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8")), raw


def build_header(manifest_path: Path, lock_path: Path) -> tuple[str, dict]:
    manifest, manifest_raw = load_json(manifest_path)
    lock, lock_raw = load_json(lock_path)

    manifest_sha = hashlib.sha256(manifest_raw).hexdigest()
    atlas_lock = lock["font_atlas"]
    if manifest_sha != atlas_lock["manifest_sha256"]:
        raise ValueError(
            f"font atlas manifest sha256 mismatch: {manifest_sha} != "
            f"{atlas_lock['manifest_sha256']}"
        )
    if len(manifest_raw) != atlas_lock["manifest_bytes"]:
        raise ValueError("font atlas manifest byte length does not match assets.lock.json")
    if manifest.get("schema") != "dg.font-atlas/1":
        raise ValueError("unexpected font atlas manifest schema")
    if manifest.get("pixel_format") != "r8" or manifest.get("srgb") is not False:
        raise ValueError("expected an r8 (non-sRGB) font atlas manifest")
    page = manifest["pages"][EXPECTED_PAGE]
    if page["index"] != EXPECTED_PAGE or page["file"] != "font_atlas_039.r8":
        raise ValueError("atlas page 39 entry is not font_atlas_039.r8")
    if page["width"] != EXPECTED_ATLAS_SIZE or page["height"] != EXPECTED_ATLAS_SIZE:
        raise ValueError("atlas page 39 is not 1024x1024")
    if page["sha256"] != EXPECTED_PAGE_SHA256:
        raise ValueError(f"atlas page 39 sha256 mismatch: {page['sha256']}")

    staged = {entry["rel_path"]: entry for entry in lock["staged_assets"]}
    if set(staged) != {
        "textures/base_button_normal_.bc7",
        "textures/help_icon.bc3",
        "fonts/font_atlas_039.r8",
    }:
        raise ValueError("unexpected staged_assets set in assets.lock.json")
    atlas_entry = staged["fonts/font_atlas_039.r8"]
    if atlas_entry["sha256"] != EXPECTED_PAGE_SHA256:
        raise ValueError("assets.lock.json atlas page sha256 does not match manifest page 39")
    if atlas_entry["bytes"] != page["bytes"]:
        raise ValueError("assets.lock.json atlas page byte length does not match manifest")

    rendered_runs = []
    total_glyphs = 0
    summary_runs = []
    for run in TEXT_RUNS:
        face = manifest["faces"].get(run["face"])
        if face is None:
            raise ValueError(f"face {run['face']} missing from font atlas manifest")
        size_key = str(run["size_q4"])
        size_rec = face["sizes"].get(size_key)
        if size_rec is None:
            raise ValueError(f"face {run['face']} has no baked size_q4 {size_key}")
        glyphs_by_cp = {int(g[0]): g for g in size_rec["glyphs"]}
        kern = {(int(k[0]), int(k[1])): int(k[2]) for k in face.get("kerning", [])}
        ascent = int(face["hhea"]["ascent"])
        descent = int(face["hhea"]["descent"])
        denom = ascent - descent
        if denom <= 0:
            raise ValueError(f"invalid hhea ascent/descent for {run['face']}")

        glyphs = []
        for ch in run["text"]:
            cp = ord(ch)
            if cp not in glyphs_by_cp:
                raise ValueError(
                    f"codepoint U+{cp:04X} ({ch!r}) missing from {run['face']} size {size_key}"
                )
            g = glyphs_by_cp[cp]
            # [codepoint, glyph_index, page, x, y, w, h, advance_q6, lsb_q6,
            #  bearing_x, bearing_y]
            g_cp, gid, g_page, gx, gy, gw, gh, adv_q6, lsb_q6, bx, by_ = (int(v) for v in g)
            if g_page not in (-1, EXPECTED_PAGE):
                raise ValueError(
                    f"glyph U+{cp:04X} for {run['face']} size {size_key} is on page "
                    f"{g_page}, expected page {EXPECTED_PAGE} (or -1 for whitespace)"
                )
            if g_page == -1 and (gw != 0 or gh != 0):
                raise ValueError(f"empty glyph U+{cp:04X} carries a non-empty bitmap")
            glyphs.append(
                {
                    "cp": cp,
                    "gid": gid,
                    "page": g_page,
                    "x": gx,
                    "y": gy,
                    "w": gw,
                    "h": gh,
                    "advance_q6": adv_q6,
                    "lsb_q6": lsb_q6,
                    "bearing_x": bx,
                    "bearing_y": by_,
                    "kern_q6": 0,
                }
            )

        kern_applied = 0
        for i in range(len(glyphs) - 1):
            pair = (glyphs[i]["gid"], glyphs[i + 1]["gid"])
            delta_units = kern.get(pair, 0)
            if delta_units:
                # Manifest convention: delta_q6 = round_half_away(
                #   delta * size_q4 * 16 / (hhea.ascent - hhea.descent))
                delta_q6 = round_half_away(delta_units * run["size_q4"] * 16, denom)
                glyphs[i]["advance_q6"] += delta_q6
                glyphs[i]["kern_q6"] = delta_q6
                kern_applied += 1

        line = [int(v) for v in size_rec["line"]]
        if len(line) != 4:
            raise ValueError("line tuple must have 4 entries")
        advance_px = sum(g["advance_q6"] for g in glyphs) / 64.0
        rendered_runs.append(
            {
                "run": run,
                "line": line,
                "glyphs": glyphs,
            }
        )
        total_glyphs += len(glyphs)
        summary_runs.append(
            {
                "label": run["label"],
                "face": run["face"],
                "size_q4": run["size_q4"],
                "size_px": run["size_q4"] / 4.0,
                "text": run["text"],
                "glyph_count": len(glyphs),
                "nonempty_glyphs": sum(1 for g in glyphs if g["page"] == EXPECTED_PAGE),
                "kern_pairs_applied": kern_applied,
                "advance_px": round(advance_px, 4),
                "origin_x": run["origin_x"],
                "baseline_y": run["baseline_y"],
                "line_q6": line,
            }
        )

    out = []
    out.append("// Generated by tools/ps4/gnm_2d_sample/scripts/gen_glyph_header.py -- do not edit.")
    out.append(f"// Source manifest: {atlas_lock['manifest_path']} ({manifest_sha})")
    out.append(
        f"// Atlas page {EXPECTED_PAGE}: {page['file']} {page['width']}x{page['height']} "
        f"R8 sha256={page['sha256']}"
    )
    out.append(f"// assets.lock.json sha256={hashlib.sha256(lock_raw).hexdigest()}")
    out.append("#pragma once")
    out.append("")
    out.append("#include <cstdint>")
    out.append("")
    out.append("namespace sample_glyphs {")
    out.append("")
    out.append(f"inline constexpr int kAtlasPage = {EXPECTED_PAGE};")
    out.append(f"inline constexpr int kAtlasWidth = {EXPECTED_ATLAS_SIZE};")
    out.append(f"inline constexpr int kAtlasHeight = {EXPECTED_ATLAS_SIZE};")
    out.append("")
    out.append("struct Glyph {")
    out.append("  std::uint32_t codepoint;")
    out.append("  int page;         // atlas page index, -1 = whitespace (no bitmap)")
    out.append("  int x, y, w, h;   // atlas pixel rect, top-left origin")
    out.append("  int bearing_x;    // FreeType bitmap_left (pixels)")
    out.append("  int bearing_y;    // FreeType bitmap_top (pixels, y up)")
    out.append("  int advance_q6;   // advance + kerning to next glyph, 1/64 px")
    out.append("  int lsb_q6;       // left side bearing, 1/64 px")
    out.append("  int kern_q6;      // kerning delta folded into advance_q6, 1/64 px")
    out.append("};")
    out.append("")
    out.append("struct TextRun {")
    out.append("  const char* label;")
    out.append("  const char* face;")
    out.append("  int size_q4;")
    out.append("  int line_ascent_q6;")
    out.append("  int line_descent_q6;")
    out.append("  int line_gap_q6;")
    out.append("  int line_height_q6;")
    out.append("  float origin_x;     // pixels, 1280x720 frame, top-left origin")
    out.append("  float baseline_y;   // pixels, first baseline")
    out.append("  float color_r, color_g, color_b, color_a;")
    out.append("  const Glyph* glyphs;")
    out.append("  int glyph_count;")
    out.append("};")
    out.append("")
    out.append("struct AssetLock {")
    out.append("  const char* rel_path;  // relative to the sample asset dir (/app0/assets)")
    out.append("  std::uint32_t bytes;")
    out.append("  std::uint64_t fnv1a64;")
    out.append("  std::uint32_t width;")
    out.append("  std::uint32_t height;")
    out.append("  const char* gnm_format;")
    out.append("};")
    out.append("")

    for item in rendered_runs:
        run = item["run"]
        out.append(f"inline constexpr Glyph kGlyphs_{run['label']}[] = {{")
        for g in item["glyphs"]:
            if g["page"] == -1:
                rect = "0, 0, 0, 0"
            else:
                rect = f"{g['x']}, {g['y']}, {g['w']}, {g['h']}"
            out.append(
                "    {0x%X, %d, %s, %d, %d, %d, %d, %d},"
                % (
                    g["cp"],
                    g["page"],
                    rect,
                    g["bearing_x"],
                    g["bearing_y"],
                    g["advance_q6"],
                    g["lsb_q6"],
                    g["kern_q6"],
                )
            )
        out.append("};")
        out.append("")

    out.append("inline constexpr TextRun kTextRuns[] = {")
    for item in rendered_runs:
        run = item["run"]
        line = item["line"]
        out.append("    {")
        out.append(f'        "{run["label"]}", "{run["face"]}", {run["size_q4"]},')
        out.append(
            f"        {line[0]}, {line[1]}, {line[2]}, {line[3]},"
        )
        out.append(f"        {c_float(run['origin_x'])}, {c_float(run['baseline_y'])},")
        out.append(
            "        "
            + ", ".join(c_float(c) for c in run["color"])
            + ","
        )
        out.append(
            f"        kGlyphs_{run['label']}, "
            f"static_cast<int>(sizeof(kGlyphs_{run['label']}) / sizeof(Glyph))"
        )
        out.append("    },")
    out.append("};")
    out.append(f"inline constexpr int kTextRunCount = {len(rendered_runs)};")
    out.append("")

    out.append("inline constexpr AssetLock kAssetLocks[] = {")
    for entry in lock["staged_assets"]:
        src = entry["source"]
        out.append(
            "    {"
            f'"{entry["rel_path"]}", {entry["bytes"]}u, {c_hex64(entry["fnv1a64"])}, '
            f'{src["width"]}u, {src["height"]}u, "{entry["gnm_format"]}"'
            "},"
        )
    out.append("};")
    out.append(
        "inline constexpr int kAssetLockCount = "
        "static_cast<int>(sizeof(kAssetLocks) / sizeof(AssetLock));"
    )
    out.append("")
    out.append("}  // namespace sample_glyphs")
    out.append("")

    header = "\n".join(out)
    summary = {
        "manifest_sha256": manifest_sha,
        "assets_lock_sha256": hashlib.sha256(lock_raw).hexdigest(),
        "atlas_page": EXPECTED_PAGE,
        "atlas_page_file": page["file"],
        "atlas_page_sha256": page["sha256"],
        "text_runs": summary_runs,
        "total_glyph_records": total_glyphs,
        "header_bytes": len(header.encode("utf-8")),
        "header_sha256": hashlib.sha256(header.encode("utf-8")).hexdigest(),
    }
    return header, summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--assets-lock", default=str(DEFAULT_ASSETS_LOCK))
    parser.add_argument("--out", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    try:
        header, summary = build_header(Path(args.manifest), Path(args.assets_lock))
    except (OSError, ValueError, KeyError) as exc:
        print(f"gen_glyph_header: error: {exc}", file=sys.stderr)
        return 1

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(header.encode("utf-8"))
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(f"wrote {out_path} ({summary['header_bytes']} bytes, {summary['total_glyph_records']} glyph records)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

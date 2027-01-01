#!/usr/bin/env python3
"""Real PaperSprite brush rendering evidence for task p18 (helper agent-48).

The wave-5 real-asset UI renderer (``dg_ui_real_demo`` / RealScreenRenderer)
resolves ``PaperSprite`` brush resources (``<asset>_Sprite``) to the linked
Texture2D registered by the asset converter as role ``paper_sprite_texture``
(``T_GLASS_A_TYPEA_LOOP_0001_Sprite`` -> ``T_GLASS_A_TYPEA_LOOP_0001``, the
1200x1200 BC3 glass texture in textures.dgpack) and draws them through the real
textured-quad path instead of leaving them undrawn.

Subcommands (stdlib only):

  selftest   Check the sprite -> linked-texture link against the committed
             ui_texture_index.json and widget_assets_map.json and validate a
             committed evidence JSON if present.
  render     Run dg_ui_real_demo over the evidence frames (game_menu, game_over,
             WB_GameOver_Gauge, boot, title, settings, WB_LanguageSelect), write
             compact evidence JSON (no images) plus optional frame PNGs in an
             external scratch directory.  With ``--before-dir`` (PNGs + JSON of
             the same frames captured from the unpatched build) it also records
             exact changed-pixel counts and bounding boxes per frame.
  check      Re-run render into a scratch directory and compare the frames,
             sprite link and invariants against the committed evidence JSON.

Example (Windows workspace):

  python tools/ui/p18_agent48_sprite_render.py selftest
  python tools/ui/p18_agent48_sprite_render.py render ^
      --demo build/bin/dg_ui_real_demo.exe ^
      --frames-dir C:/dgps4-a48/scratch/agent48_frames ^
      --before-dir C:/dgps4-a48/scratch/agent48_before
  python tools/ui/p18_agent48_sprite_render.py check ^
      --demo build/bin/dg_ui_real_demo.exe ^
      --frames-dir C:/dgps4-a48/scratch/agent48_check

PNG frames and raw bundles stay outside the repository; only this compact JSON
evidence is committed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

SCHEMA = "dgps4.p18_agent48_sprite_render/1"
EVIDENCE_REL = "analysis/ui/runtime/p18_agent48_sprite_render.json"
INDEX_REL = "analysis/ui/runtime/ui_texture_index.json"
ASSET_MAP_REL = "analysis/ui/widget_assets_map.json"
SPRITE_KEY = "t_glass_a_typea_loop_0001"
SPRITE_RESOURCE = "T_GLASS_A_TYPEA_LOOP_0001_Sprite"
SPRITE_ASSET = "T_GLASS_A_TYPEA_LOOP_0001"
GLASS_RUNTIME_PATH = (
    "textures/ui/art/prop/glass/texture/t_glass_a_typea_loop/"
    "t_glass_a_typea_loop_0001"
)
GLASS_PACK_PATH = (
    "textures/art/prop/glass/texture/t_glass_a_typea_loop/"
    "t_glass_a_typea_loop_0001"
)
SPRITE_SITES = [
    "widget:Root/PanelOverlay/Content/GlassIcon.Brush.ResourceObject",
    "widget:Overlay_3/Overlay_Icon/Icon.Brush.ResourceObject",
    "widget:Overlay_3/Overlay_Icon/Icon_Outline.Brush.ResourceObject",
]

# Evidence frames.  Expected sprite quads are the number of visible
# PaperSprite Image widgets in the extracted widget tree:
#   game_menu         : WB_GameMenu GlassIcon (220x220)
#   game_over         : WB_GameOver embeds WB_GameOver_Gauge Icon/Icon_Outline
#   game_over_gauge   : standalone WB_GameOver_Gauge Icon + Icon_Outline
#   boot/title/settings/language_select : no PaperSprite brushes (regression)
FRAMES = [
    {"key": "game_menu", "args": ["--screen", "game_menu"], "sprite_quads": 1},
    {"key": "game_over", "args": ["--screen", "game_over"], "sprite_quads": 2},
    {"key": "game_over_gauge", "args": ["--screen", "WB_GameOver_Gauge"], "sprite_quads": 2},
    {"key": "boot", "args": ["--screen", "boot"], "sprite_quads": 0},
    {"key": "title", "args": ["--screen", "title"], "sprite_quads": 0},
    {"key": "settings", "args": ["--screen", "settings"], "sprite_quads": 0},
    {"key": "language_select", "args": ["--screen", "WB_LanguageSelect"], "sprite_quads": 0},
]

STAT_KEYS = [
    "visited",
    "texture_quads",
    "solid_quads",
    "glyph_quads",
    "text_blocks",
    "placeholders",
    "unresolved",
    "video_brushes",
    "material_brushes",
    "sprite_brushes",
    "sprite_quads",
    "unresolved_sprite_brushes",
    "upload_failures",
    "glyph_page_failures",
    "text_missing_glyphs",
    "transformed_nodes",
    "transformed_quads",
    "texture_paths",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sprite_texture_key(resource_name: str) -> str | None:
    """Pipeline rule (docs/formats/ui_runtime_bundle.md): a PaperSprite package
    `<name>_Sprite` renders the underlying Texture2D `<name>`."""
    lower = resource_name.strip().lower()
    if not lower.endswith("_sprite") or len(lower) <= len("_sprite"):
        return None
    return lower[: -len("_sprite")]


# ---------------------------------------------------------------------------
# Minimal PNG reader (8-bit RGB/RGBA, non-interlaced) for before/after diffs.
# ---------------------------------------------------------------------------
def read_png(path: Path):
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: not a PNG")
    pos = 8
    width = height = color_type = None
    idat = bytearray()
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(
                ">IIBBBBB", chunk
            )
            if bit_depth != 8 or interlace != 0 or color_type not in (2, 6):
                raise ValueError(
                    f"{path}: unsupported PNG (bit_depth={bit_depth} "
                    f"color_type={color_type} interlace={interlace})"
                )
        elif ctype == b"IDAT":
            idat += chunk
        elif ctype == b"IEND":
            break
    channels = 3 if color_type == 2 else 4
    raw = zlib.decompress(bytes(idat))
    stride = width * channels
    out = bytearray()
    prev = bytearray(stride)
    p = 0
    for _ in range(height):
        ftype = raw[p]
        p += 1
        line = bytearray(raw[p : p + stride])
        p += stride
        if ftype == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                b = prev[i]
                c = prev[i - channels] if i >= channels else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 0xFF
        elif ftype != 0:
            raise ValueError(f"{path}: unsupported PNG filter {ftype}")
        out += line
        prev = line
    return width, height, channels, bytes(out)


def diff_png(before: Path, after: Path) -> dict:
    w0, h0, c0, a = read_png(before)
    w1, h1, c1, b = read_png(after)
    if (w0, h0) != (w1, h1):
        raise ValueError(f"size mismatch: {before} {(w0, h0)} vs {after} {(w1, h1)}")
    changed = 0
    x0, y0, x1, y1 = w0, h0, -1, -1
    rows = []
    for y in range(h0):
        row_changed = 0
        base = y * w0
        for x in range(w0):
            i = (base + x) * c0
            j = (base + x) * c1
            if a[i : i + 3] != b[j : j + 3] or (
                c0 == 4 and c1 == 4 and a[i + 3] != b[j + 3]
            ):
                changed += 1
                row_changed += 1
                if x < x0:
                    x0 = x
                if x > x1:
                    x1 = x
                if y < y0:
                    y0 = y
                if y > y1:
                    y1 = y
        if row_changed:
            rows.append((y, row_changed))
    ranges = []
    if rows:
        start = prev_y = rows[0][0]
        for y, _ in rows[1:]:
            if y == prev_y + 1:
                prev_y = y
            else:
                ranges.append([start, prev_y])
                start = prev_y = y
        ranges.append([start, prev_y])
    return {
        "width": w0,
        "height": h0,
        "changed_pixels": changed,
        "changed_bbox": [x0, y0, x1, y1] if changed else None,
        "changed_y_ranges": ranges,
        "changed_rows": len(rows),
    }


# ---------------------------------------------------------------------------
# Evidence collection
# ---------------------------------------------------------------------------
def describe_sprite_link(repo: Path) -> dict:
    index_path = repo / INDEX_REL
    asset_map_path = repo / ASSET_MAP_REL
    index = load_json(index_path)
    entry = index["entries"][SPRITE_KEY]
    key_from_rule = sprite_texture_key(SPRITE_RESOURCE)
    asset_map = load_json(asset_map_path)
    sprite_asset = None
    for asset in asset_map["assets"]:
        if asset.get("asset_name") == SPRITE_RESOURCE:
            sprite_asset = asset
            break
    if sprite_asset is None:
        raise SystemExit(f"{ASSET_MAP_REL}: {SPRITE_RESOURCE} not found")
    return {
        "resource_name": SPRITE_RESOURCE,
        "resource_path": (
            "/Game/Bacchus/Art/Prop/Glass/Texture/T_GLASS_A_TYPEA_LOOP/"
            f"{SPRITE_RESOURCE}.{SPRITE_RESOURCE}"
        ),
        "resource_class": sprite_asset["classes"][0],
        "rule": "strip trailing _sprite (case-insensitive) -> texture asset key",
        "stripped_key": key_from_rule,
        "index_file": INDEX_REL,
        "index_sha256": sha256_file(index_path),
        "index_entry_key": SPRITE_KEY,
        "linked_texture_name": entry["name"],
        "linked_runtime_path": entry["runtime_path"],
        "linked_pack": entry["pack"],
        "linked_pack_path": entry["pack_path"],
        "linked_format": entry["format"],
        "linked_width": entry["width"],
        "linked_height": entry["height"],
        "linked_stored_size": entry["stored_size"],
        "linked_sha256": entry["sha256"],
        "resolved_by": entry["resolved_by"],
        "asset_map_file": ASSET_MAP_REL,
        "asset_map_sha256": sha256_file(asset_map_path),
        "asset_map_package_sha256": sprite_asset["hash"]["sha256"],
        "asset_map_package_size": sprite_asset["hash"]["size"],
        "artifact_kind": sprite_asset["artifact"]["kind"],
        "artifact_note": sprite_asset["artifact"]["note"],
        "layout_sites": sprite_asset["layout_sites"],
        "layout_ref_packages": sprite_asset["layout_ref_packages"],
    }


def run_demo_frame(demo: Path, repo: Path, pack_dir: str, pages_dir: str,
                   out_dir: Path, frame: dict, width: int, height: int) -> dict:
    key = frame["key"]
    png_path = out_dir / f"{key}.png"
    json_path = out_dir / f"{key}.json"
    cmd = [
        str(demo),
        "--repo", str(repo),
        "--pack-dir", pack_dir,
        "--pages-dir", pages_dir,
        "--width", str(width),
        "--height", str(height),
        "--out", str(png_path),
        "--json", str(json_path),
    ] + frame["args"]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if proc.returncode != 0:
        raise SystemExit(
            f"demo failed for {key} (exit {proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
        )
    raw = load_json(json_path)
    stats = raw["stats"]
    if "sprite_quads" not in stats:
        raise SystemExit(
            f"{key}: demo JSON has no sprite_quads (stale dg_ui_real_demo binary?)"
        )
    subset = {name: stats.get(name) for name in STAT_KEYS}
    paths = raw.get("texture_paths_used", [])
    frame_out = {
        "key": key,
        "args": frame["args"],
        "screen": raw["screen"],
        "asset": raw["asset"],
        "viewport": raw["viewport"],
        "nodes": raw["nodes"],
        "drawn": raw["drawn"],
        "fnv1a64": raw["fnv1a64"],
        "png_sha256": sha256_file(png_path),
        "png_bytes": png_path.stat().st_size,
        "stats": subset,
        "texture_paths": paths,
        "sprite_brush_resources": raw.get("sprite_brush_resources", []),
        "glass_texture_used": GLASS_RUNTIME_PATH in paths,
        "library": raw.get("library", {}),
        "fonts": raw.get("fonts", {}),
    }
    expect = frame["sprite_quads"]
    frame_out["sprite_quads_expected"] = expect
    frame_out["checks"] = {
        "sprite_quads_match": subset["sprite_quads"] == expect,
        "sprite_brushes_match": subset["sprite_brushes"] == expect,
        "unresolved_sprite_brushes_zero": subset["unresolved_sprite_brushes"] == 0,
        "unresolved_texture_brushes_zero": subset["unresolved"] == 0,
        "placeholders_zero": subset["placeholders"] == 0,
        "glass_texture_used_iff_sprites": frame_out["glass_texture_used"] == (expect > 0),
    }
    return frame_out


def collect_frames(args) -> dict:
    repo = Path(args.repo).resolve()
    demo = Path(args.demo).resolve()
    if not demo.exists():
        raise SystemExit(f"demo binary not found: {demo}")
    frames_dir = Path(args.frames_dir).resolve()
    frames_dir.mkdir(parents=True, exist_ok=True)
    link = describe_sprite_link(repo)
    frames = []
    for frame in FRAMES:
        frames.append(
            run_demo_frame(
                demo, repo, args.pack_dir, args.pages_dir, frames_dir, frame,
                args.width, args.height,
            )
        )
    invariants = {
        "all_frame_checks_pass": all(
            all(f["checks"].values()) for f in frames
        ),
        "frames_total": len(frames),
        "frames_with_sprites": sum(1 for f in frames if f["stats"]["sprite_quads"] > 0),
        "sprite_quads_total": sum(f["stats"]["sprite_quads"] for f in frames),
        "link_rule_resolves": link["stripped_key"] == link["index_entry_key"],
        "linked_texture_is_glass": link["linked_texture_name"] == SPRITE_ASSET,
        "linked_texture_is_bc3_1200": (
            link["linked_format"] == "bc3"
            and link["linked_width"] == 1200
            and link["linked_height"] == 1200
        ),
        "resource_is_paper_sprite": link["resource_class"] == "PaperSprite",
        "artifact_kind_paper_sprite": link["artifact_kind"] == "paper_sprite",
        "layout_sites_match": sorted(link["layout_sites"]) == sorted(SPRITE_SITES),
    }
    evidence = {
        "schema": SCHEMA,
        "generator": "tools/ui/p18_agent48_sprite_render.py",
        "renderer": "src/ui/real/real_screen_renderer.cpp",
        "sprite_link": link,
        "invariants": invariants,
        "frames": frames,
    }
    if getattr(args, "before_dir", ""):
        before_dir = Path(args.before_dir).resolve()
        diffs = []
        for frame in FRAMES:
            key = frame["key"]
            before_png = before_dir / f"{key}.png"
            after_png = frames_dir / f"{key}.png"
            if not before_png.exists():
                continue
            entry = {
                "key": key,
                "before_png": before_png.name,
                "after_png": after_png.name,
                "after_fnv1a64": next(f["fnv1a64"] for f in frames if f["key"] == key),
            }
            before_json = before_dir / f"{key}.json"
            if before_json.exists():
                bj = load_json(before_json)
                entry["before_fnv1a64"] = bj.get("fnv1a64")
                entry["before_stats"] = {
                    name: bj.get("stats", {}).get(name) for name in STAT_KEYS
                }
            entry.update(diff_png(before_png, after_png))
            diffs.append(entry)
        evidence["before_after"] = diffs
    return evidence


def render_command(args) -> int:
    evidence = collect_frames(args)
    out_path = Path(args.out).resolve() if args.out else Path(args.repo).resolve() / EVIDENCE_REL
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(evidence, indent=2, sort_keys=False) + "\n"
    out_path.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {out_path} ({len(text.encode('utf-8'))} bytes sha256 {sha256_bytes(text.encode('utf-8'))})")
    for frame in evidence["frames"]:
        print(
            f"  {frame['key']}: fnv={frame['fnv1a64']} sprite_quads={frame['stats']['sprite_quads']} "
            f"sprite_brushes={frame['stats']['sprite_brushes']} "
            f"unresolved_sprite={frame['stats']['unresolved_sprite_brushes']} "
            f"texture_quads={frame['stats']['texture_quads']} glass={frame['glass_texture_used']} "
            f"checks={'OK' if all(frame['checks'].values()) else 'FAIL'}"
        )
    if "before_after" in evidence:
        for d in evidence["before_after"]:
            print(
                f"  diff {d['key']}: changed={d['changed_pixels']} bbox={d['changed_bbox']} "
                f"y_ranges={d['changed_y_ranges']} before={d.get('before_fnv1a64')} "
                f"after={d['after_fnv1a64']}"
            )
    ok = evidence["invariants"]["all_frame_checks_pass"] and all(
        v for k, v in evidence["invariants"].items() if isinstance(v, bool)
    )
    print(f"invariants: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def comparable(evidence: dict) -> dict:
    return {
        "sprite_link": evidence["sprite_link"],
        "invariants": evidence["invariants"],
        "frames": evidence["frames"],
    }


def check_command(args) -> int:
    repo = Path(args.repo).resolve()
    committed_path = Path(args.evidence).resolve() if args.evidence else repo / EVIDENCE_REL
    if not committed_path.exists():
        raise SystemExit(f"committed evidence not found: {committed_path}")
    committed = load_json(committed_path)
    tmp_dir = Path(args.frames_dir).resolve() if args.frames_dir else Path(
        tempfile.mkdtemp(prefix="p18_agent48_check_")
    )
    args.frames_dir = str(tmp_dir)
    fresh = collect_frames(args)
    ok = True
    if comparable(committed) == comparable(fresh):
        print(f"CHECK OK: {len(fresh['frames'])} frames, sprite link and invariants identical to {committed_path.name}")
    else:
        ok = False
        print(f"CHECK FAILED: fresh render differs from {committed_path}")
        c_frames = {f["key"]: f for f in committed.get("frames", [])}
        for f in fresh["frames"]:
            cf = c_frames.get(f["key"])
            if cf != f:
                for key in sorted(set(f) | set(cf or {})):
                    if (cf or {}).get(key) != f.get(key):
                        print(f"  {f['key']}.{key}: committed={str((cf or {}).get(key))[:160]} fresh={str(f.get(key))[:160]}")
        if committed.get("sprite_link") != fresh["sprite_link"]:
            print("  sprite_link differs")
        if committed.get("invariants") != fresh["invariants"]:
            print("  invariants differ")
    if args.frames_dir is None and tmp_dir.exists():
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return 0 if ok else 1


def selftest_command(args) -> int:
    repo = Path(args.repo).resolve()
    link = describe_sprite_link(repo)
    problems = []
    if link["stripped_key"] != SPRITE_KEY:
        problems.append(f"rule produced {link['stripped_key']!r}, expected {SPRITE_KEY!r}")
    if link["linked_runtime_path"] != GLASS_RUNTIME_PATH:
        problems.append(f"runtime path {link['linked_runtime_path']!r}")
    if link["linked_pack_path"] != GLASS_PACK_PATH:
        problems.append(f"pack path {link['linked_pack_path']!r}")
    if link["linked_format"] != "bc3" or (link["linked_width"], link["linked_height"]) != (1200, 1200):
        problems.append("linked texture metadata mismatch")
    if link["linked_stored_size"] != 1440000:
        problems.append("linked texture stored size mismatch")
    if link["resource_class"] != "PaperSprite" or link["artifact_kind"] != "paper_sprite":
        problems.append("sprite asset classification mismatch")
    if sorted(link["layout_sites"]) != sorted(SPRITE_SITES):
        problems.append("layout sites mismatch")
    for bad in ("T_GLASS_A_TYPEA_LOOP_0001", "_Sprite", "T_X_sprite_extra"):
        if sprite_texture_key(bad) is not None:
            problems.append(f"non-sprite name {bad!r} must not resolve")
    if sprite_texture_key("T_X_Sprite") != "t_x":
        problems.append("T_X_Sprite did not strip to t_x")

    evidence_path = Path(args.evidence).resolve() if args.evidence else repo / EVIDENCE_REL
    evidence_frames = 0
    if evidence_path.exists():
        ev = load_json(evidence_path)
        if ev.get("schema") != SCHEMA:
            problems.append("evidence schema mismatch")
        if ev.get("sprite_link") != link:
            problems.append("evidence sprite_link does not match committed index/asset map (stale evidence?)")
        inv = ev.get("invariants", {})
        for name, value in inv.items():
            if isinstance(value, bool) and not value:
                problems.append(f"invariant false: {name}")
        for frame in ev.get("frames", []):
            evidence_frames += 1
            for name, value in frame.get("checks", {}).items():
                if not value:
                    problems.append(f"{frame.get('key')}: check {name} false")
            if not (isinstance(frame.get("fnv1a64"), str) and len(frame["fnv1a64"]) == 18
                    and frame["fnv1a64"].startswith("0x")):
                problems.append(f"{frame.get('key')}: bad fnv1a64")
            if frame.get("glass_texture_used") != (frame.get("stats", {}).get("sprite_quads", 0) > 0):
                problems.append(f"{frame.get('key')}: glass texture flag mismatch")
    elif not args.evidence:
        print(f"note: {EVIDENCE_REL} not present yet (run render first)")
    else:
        problems.append(f"evidence file not found: {evidence_path}")

    if problems:
        for problem in problems:
            print(f"SELFTEST FAIL: {problem}")
        return 1
    print(
        "SELFTEST OK: T_GLASS_A_TYPEA_LOOP_0001_Sprite -> T_GLASS_A_TYPEA_LOOP_0001 "
        f"({link['linked_format']} {link['linked_width']}x{link['linked_height']}, "
        f"{link['linked_stored_size']} B, sha256 {link['linked_sha256'][:12]}..., "
        f"{len(link['layout_sites'])} layout sites); evidence frames={evidence_frames}"
    )
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parents[2]))
    parser.add_argument("--evidence", default="")
    sub = parser.add_subparsers(dest="command", required=True)

    p_self = sub.add_parser("selftest")
    p_self.add_argument("--repo", default=argparse.SUPPRESS)
    p_self.add_argument("--evidence", default=argparse.SUPPRESS)

    for name in ("render", "check"):
        p = sub.add_parser(name)
        p.add_argument("--repo", default=argparse.SUPPRESS)
        p.add_argument("--evidence", default=argparse.SUPPRESS)
        p.add_argument("--demo", default="build/bin/dg_ui_real_demo.exe")
        p.add_argument("--frames-dir", required=True)
        p.add_argument("--pack-dir", default="C:/dgps4-cache/bundle")
        p.add_argument("--pages-dir", default="C:/dgps4-cache/analysis/fonts/atlas")
        p.add_argument("--width", type=int, default=1920)
        p.add_argument("--height", type=int, default=1080)
        p.add_argument("--out", default="")
        p.add_argument("--before-dir", default="")

    args = parser.parse_args(argv)
    if args.command == "selftest":
        return selftest_command(args)
    if args.command == "render":
        return render_command(args)
    if args.command == "check":
        return check_command(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())

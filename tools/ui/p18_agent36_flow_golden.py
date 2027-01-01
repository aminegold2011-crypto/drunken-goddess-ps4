#!/usr/bin/env python3
"""p18 helper (agent-36): independent flow-scenario golden capture, 15-locale
render sweep and p02 UI-only parity.

This tool is additive and helper-prefixed: it does not modify any p18 owner or
other helper source/evidence file. It exercises the owner's real-asset flow
renderer (``dg_ui_real_flow_demo``, real dgpack textures + prebaked font atlas)
over every scenario declared in ``analysis/ui/runtime/p18_flow_bindings.json``:

1. Golden capture at 960x540 (the p02 reference viewport): every scenario is
   rendered twice with the default clear colour and the PNG/FNV-1a64/JSON
   outputs are required to be byte/hash-identical. Per-scenario stats, real
   resource lists, layer stack and font/texture library counters are recorded.
   Invariants require zero placeholders, unresolved brushes, upload failures,
   glyph page failures, missing/replacement glyphs and missing boxes.
2. Locale sweep: every scenario x all 15 locales from
   ``data/ui/font_manifest.json`` is rendered with the locale table code, again
   asserting zero missing/replacement glyphs, missing boxes, upload failures
   and glyph page failures; per-locale glyph totals and per-scenario FNV-1a64
   hashes are recorded. The English sweep must match the golden hashes.
3. p02 UI-only parity: for each scenario declaring ``p02_shot``, black and
   white clear-colour frames are rendered at 960x540. Because source-over
   compositing is affine in the clear colour, ``white - black = 255 * (1 -
   alpha)`` yields an exact per-pixel UI coverage alpha for the real UI layer
   without touching renderer internals. Pixels are classified transparent /
   translucent / opaque; only opaque UI pixels are compared against the p02
   reference (the absent 3D/movie background makes translucent pixels
   background-dependent). The metrics are diagnostic: every bindings scenario
   declares ``p02_parity_expected: false``.

No original game files are committed or required by ``check`` / the unit tests;
they read only committed repository files and the committed evidence JSON.
Live ``capture`` requires a built ``dg_ui_real_flow_demo`` binary, the converted
bundle directory and prebaked font atlas pages (see ``docs/ui/p18_agent36_flow_golden.md``).

Usage (from the repository root)::

  python tools/ui/p18_agent36_flow_golden.py capture ^
      --demo build/bin/dg_ui_real_flow_demo.exe ^
      --bundle C:/dgps4-cache/bundle ^
      --pages-dir C:/dgps4-cache/analysis/fonts/atlas ^
      --p02-shots C:/dgps4-cache/p02_shots ^
      --out analysis/ui/runtime/p18_agent36_flow_golden.json

  python tools/ui/p18_agent36_flow_golden.py check ^
      --evidence analysis/ui/runtime/p18_agent36_flow_golden.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(SCRIPT_DIR.parent / "parity"))
import dgimage  # noqa: E402

SCHEMA = "dgps4.p18_agent36_flow_golden/1"
GENERATOR = "tools/ui/p18_agent36_flow_golden.py/1.0"
DEFAULT_BINDINGS = Path("analysis/ui/runtime/p18_flow_bindings.json")
DEFAULT_FONT_MANIFEST = Path("data/ui/font_manifest.json")
DEFAULT_ATLAS_MANIFEST = Path("analysis/fonts/font_atlas_manifest.json")
DEFAULT_TEXTURE_INDEX = Path("analysis/ui/runtime/ui_texture_index.json")
DEFAULT_LOCALIZATION = Path("data/localization/localization.json")
DEFAULT_EVIDENCE = Path("analysis/ui/runtime/p18_agent36_flow_golden.json")

FRAME_W = 960
FRAME_H = 540
CLEAR_DEFAULT = "0x101018FF"
CLEAR_BLACK = "0x000000FF"
CLEAR_WHITE = "0xFFFFFFFF"
BACKEND = "quad"
EXPECTED_LOCALES = 15

# Matte classification thresholds (8-bit alpha). They intentionally tolerate
# +/-1 channel rounding from integer alpha blending in the software sink.
ALPHA_NONE_MAX = 2
ALPHA_OPAQUE_MIN = 253
# Opaque pixel comparison thresholds on the per-pixel max channel difference.
EXACT_MAX_CHANNEL_DIFF = 2
NEAR_MAX_CHANNEL_DIFF = 16

# Human-audited alignment notes for the p02 pairs declared by the bindings.
# These are provenance/context only; metrics are always computed uniformly.
P02_ALIGNMENT_NOTES: Dict[str, Dict[str, str]] = {
    "language_select": {
        "mapping": "aligned",
        "note": ("First-run language select (002_probe_02.png): 15 language buttons + "
                 "Confirm over black. Corrected pairing (p22 baseline had paired this "
                 "reference with WB_LanguageSelect screen id mismatch; flow bindings pair "
                 "002 with language_select and 012 with settings_language)."),
    },
    "title_default": {
        "mapping": "aligned",
        "note": ("Title screen default state (no save, Continue/Delete Save Data "
                 "disabled) over a candle-lit background absent from the standalone "
                 "flow render; opaque candidate pixels are compared."),
    },
    "title_has_save": {
        "mapping": "aligned",
        "note": ("Title after autosave (Continue magenta/enabled, Delete Save Data "
                 "enabled, Ver.1.0.2) over the absent candle-lit background. See "
                 "findings.title_has_save_visual_change for whether the candidate "
                 "has_save state currently changes the rendered frame."),
    },
    "difficulty_select": {
        "mapping": "aligned_partial",
        "note": ("New Game -> difficulty select (014_after_newgame_click.png): "
                 "reference is a full composite including starting stats/LEVEL panel; "
                 "candidate renders WB_DifficultySelect layers only."),
    },
    "settings_basic": {
        "mapping": "aligned",
        "note": ("Title Settings -> General Settings tab (010_settings_from_title.png). "
                 "Candidate stack is title + settings; reference also includes the 3D/"
                 "title backdrop behind the modal."),
    },
    "settings_language": {
        "mapping": "aligned",
        "note": ("Title Settings -> Language Settings tab (012_settings_language.png), "
                 "specifically the Settings Language tab (not the first-run language "
                 "select modal, fixing the p22 pairing mismatch)."),
    },
    "game_menu": {
        "mapping": "aligned_partial",
        "note": ("In-game pause menu (127_ingame_pause4.png) with live round stats "
                 "(84, 6/30, Level 1 Round 2) and a blurred bar scene absent from the "
                 "candidate main_hud + game_menu stack."),
    },
    "game_menu_title_confirm": {
        "mapping": "aligned_partial",
        "note": ("Return-to-title confirmation (137_to_title_dlg_b.png) over the "
                 "pause menu; candidate stack is main_hud + game_menu + settings_confirm "
                 "without the 3D bar scene."),
    },
    "search_mode": {
        "mapping": "aligned_partial",
        "note": ("Search-mode Fam talk dialogue (152_search_talk_d1.png): reference is "
                 "dominated by character CG and dialogue; candidate renders the "
                 "main_hud + WB_SearchMode widget overlay only."),
    },
    "search_level_round_banner": {
        "mapping": "aligned_partial",
        "note": ("Continue -> loaded save banner (142_continue_load3.png): candidate is "
                 "the WB_SearchLevelRoundBanner layer alone over the transparent "
                 "clear; reference includes the full 3D bar scene and HUD."),
    },
}


class ToolError(RuntimeError):
    """Raised when a live render or evidence validation step fails."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def _tree_digest(root: Path, pattern: str) -> Dict[str, Any]:
    files = sorted(p for p in root.glob(pattern) if p.is_file())
    h = hashlib.sha256()
    total_bytes = 0
    for path in files:
        rel = path.relative_to(root).as_posix()
        data = path.read_bytes()
        total_bytes += len(data)
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(hashlib.sha256(data).digest())
    return {"glob": pattern, "files": len(files), "bytes": total_bytes,
            "sha256": h.hexdigest()}


def compute_inputs(repo_root: Path) -> Dict[str, Any]:
    """Deterministic digests of every committed input that affects the frames."""
    singles = {
        "bindings": DEFAULT_BINDINGS,
        "font_manifest": DEFAULT_FONT_MANIFEST,
        "font_atlas_manifest": DEFAULT_ATLAS_MANIFEST,
        "ui_texture_index": DEFAULT_TEXTURE_INDEX,
        "localization": DEFAULT_LOCALIZATION,
    }
    inputs: Dict[str, Any] = {}
    for key, rel in singles.items():
        path = repo_root / rel
        if not path.is_file():
            raise ToolError(f"missing committed input {rel}")
        inputs[key] = {
            "path": rel.as_posix(),
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }
    inputs["widget_layouts"] = _tree_digest(repo_root, "analysis/ui/layouts/widgets/**/*.json")
    inputs["text_tables"] = _tree_digest(repo_root, "analysis/gameplay/extracted/text/*.json")
    return inputs


def resolve_p02_reference(p02_dir: Path, shot_rel: str) -> Path:
    """Accept either the p02 repo root or the shots directory as --p02-shots."""
    candidates = [p02_dir / shot_rel, p02_dir / Path(shot_rel).name]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise ToolError(
        f"p02 reference not found for {shot_rel!r}; tried "
        + ", ".join(str(c) for c in candidates)
    )


def _run_demo(
    demo: Path,
    repo_root: Path,
    scenario: str,
    *,
    width: int = FRAME_W,
    height: int = FRAME_H,
    language: Optional[str] = None,
    clear: Optional[str] = None,
    backend: Optional[str] = None,
    out_png: Optional[Path] = None,
    json_path: Optional[Path] = None,
    bundle: Optional[Path] = None,
    pages_dir: Optional[Path] = None,
    bindings: Optional[Path] = None,
) -> str:
    cmd: List[str] = [
        str(demo),
        "--scenario", scenario,
        "--repo", str(repo_root),
        "--width", str(width),
        "--height", str(height),
    ]
    if bundle is not None:
        cmd += ["--pack-dir", str(bundle)]
    if pages_dir is not None:
        cmd += ["--pages-dir", str(pages_dir)]
    if bindings is not None:
        cmd += ["--bindings", str(bindings)]
    if language is not None:
        cmd += ["--lang", language]
    if clear is not None:
        cmd += ["--clear", clear]
    if backend is not None:
        cmd += ["--backend", backend]
    if out_png is not None:
        cmd += ["--out", str(out_png)]
    if json_path is not None:
        cmd += ["--json", str(json_path)]
    proc = subprocess.run(cmd, cwd=str(repo_root), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise ToolError(
            f"demo failed ({proc.returncode}) scenario={scenario} lang={language} "
            f"clear={clear} backend={backend}: {proc.stderr.strip()[:500]}"
        )
    return proc.stdout


def _run_json_demo(demo: Path, repo_root: Path, scenario: str, json_path: Path,
                   **kwargs: Any) -> Dict[str, Any]:
    _run_demo(demo, repo_root, scenario, json_path=json_path, **kwargs)
    if not json_path.is_file():
        raise ToolError(f"demo did not write JSON {json_path}")
    return load_json(json_path)


def _capture_golden_one(demo: Path, repo_root: Path, bindings_path: Path,
                        scenario: Dict[str, Any], work: Path, bundle: Path,
                        pages_dir: Path) -> Dict[str, Any]:
    sid = scenario["id"]
    runs: List[Tuple[Dict[str, Any], str, int]] = []
    for run_index in (1, 2):
        suffix = f"golden_{sid}_{run_index}"
        png_path = work / f"{suffix}.png"
        json_path = work / f"{suffix}.json"
        data = _run_json_demo(
            demo, repo_root, sid, json_path,
            out_png=png_path, bundle=bundle, pages_dir=pages_dir,
            bindings=bindings_path,
        )
        if not png_path.is_file():
            raise ToolError(f"demo did not write PNG for {sid} run {run_index}")
        png_bytes = png_path.read_bytes()
        runs.append((data, sha256_bytes(png_bytes), len(png_bytes)))
    first, sha1, bytes1 = runs[0]
    second, sha2, bytes2 = runs[1]
    same_fnv = first["fnv1a64"] == second["fnv1a64"]
    same_png = sha1 == sha2
    same_stats = first["stats"] == second["stats"]
    if not (same_fnv and same_png and same_stats and bytes1 == bytes2):
        raise ToolError(
            f"non-deterministic render for {sid}: fnv {first['fnv1a64']} vs "
            f"{second['fnv1a64']}, png {sha1} vs {sha2}"
        )
    stats = first["stats"]
    layers = [
        {
            "screen": layer.get("screen", ""),
            "asset": layer.get("asset", ""),
            "nodes": layer.get("nodes", 0),
            "drawn": layer.get("drawn", 0),
            "animations": layer.get("animations", 0),
            "focused": layer.get("focused", -1),
            "focus_path": layer.get("focus_path", ""),
        }
        for layer in first.get("screens", [])
    ]
    record: Dict[str, Any] = {
        "id": sid,
        "description": scenario.get("description", ""),
        "stack_screens": first.get("stack_screens", []),
        "stack_assets": first.get("stack_assets", []),
        "screens": layers,
        "focus_path": first.get("focus_path", ""),
        "fnv1a64": first["fnv1a64"],
        "png_sha256": sha1,
        "png_bytes": bytes1,
        "draw_calls": first.get("draw_calls", 0),
        "live_textures": first.get("live_textures", 0),
        "stats": stats,
        "texture_paths_used": first.get("texture_paths_used", []),
        "unresolved_resources": first.get("unresolved_resources", []),
        "video_brush_resources": first.get("video_brush_resources", []),
        "material_brush_resources": first.get("material_brush_resources", []),
        "sprite_brush_resources": first.get("sprite_brush_resources", []),
        "library": first.get("library", {}),
        "fonts": first.get("fonts", {}),
        "last_errors": first.get("last_errors", []),
        "quit_requested": first.get("quit_requested", False),
        "determinism": {
            "runs": 2,
            "identical_fnv1a64": True,
            "identical_png_sha256": True,
            "identical_stats": True,
        },
    }
    if scenario.get("p02_shot"):
        record["p02_shot"] = scenario["p02_shot"]
    return record


def _locale_worker(demo: Path, repo_root: Path, bindings_path: Path,
                   locale: Dict[str, Any], scenario_ids: Sequence[str],
                   work: Path, bundle: Path, pages_dir: Path) -> Dict[str, Any]:
    lid = locale["id"]
    lang_arg = locale["lang_arg"]
    hashes: Dict[str, str] = {}
    totals = {
        "glyph_quads": 0,
        "shadow_glyph_quads": 0,
        "text_blocks": 0,
        "text_missing_glyphs": 0,
        "text_replacement_glyphs": 0,
        "text_missing_boxes": 0,
        "glyph_page_failures": 0,
        "texture_upload_failures": 0,
        "unresolved": 0,
        "placeholders": 0,
    }
    errors: List[Dict[str, Any]] = []
    for sid in scenario_ids:
        json_path = work / f"lang_{lid}_{sid}.json"
        data = _run_json_demo(
            demo, repo_root, sid, json_path,
            language=lang_arg, bundle=bundle, pages_dir=pages_dir,
            bindings=bindings_path,
        )
        st = data["stats"]
        hashes[sid] = data["fnv1a64"]
        for key in totals:
            totals[key] += int(st.get(key, 0))
        if data.get("last_errors"):
            errors.append({"scenario": sid, "last_errors": data["last_errors"]})
        if data.get("language") != lang_arg:
            raise ToolError(
                f"locale mismatch for {lid}: requested {lang_arg}, got {data.get('language')}"
            )
    return {
        "id": lid,
        "lang_arg": lang_arg,
        "table_code": locale.get("table_code", ""),
        "stack_key": locale.get("stack_key", ""),
        "order": locale.get("order", 0),
        "scenarios_rendered": len(scenario_ids),
        "scenario_fnv1a64": hashes,
        "totals": totals,
        "errors": errors,
    }


def _p02_worker(demo: Path, repo_root: Path, bindings_path: Path,
                bindings_path_display: str, scenario: Dict[str, Any],
                p02_dir: Path, work: Path, bundle: Path, pages_dir: Path) -> Dict[str, Any]:
    sid = scenario["id"]
    shot_rel = scenario["p02_shot"]
    ref_path = resolve_p02_reference(p02_dir, shot_rel)
    ref_bytes = ref_path.read_bytes()
    ref_w, ref_h, ref_rgb, _ = dgimage.decode_png(ref_bytes)
    if (ref_w, ref_h) != (FRAME_W, FRAME_H):
        raise ToolError(
            f"p02 reference {shot_rel} is {ref_w}x{ref_h}, expected {FRAME_W}x{FRAME_H}"
        )

    frames: Dict[str, Dict[str, Any]] = {}
    for label, clear in (("black", CLEAR_BLACK), ("white", CLEAR_WHITE)):
        png_path = work / f"p02_{sid}_{label}.png"
        json_path = work / f"p02_{sid}_{label}.json"
        data = _run_json_demo(
            demo, repo_root, sid, json_path,
            out_png=png_path, clear=clear, bundle=bundle, pages_dir=pages_dir,
            bindings=bindings_path,
        )
        png = png_path.read_bytes()
        w, h, rgb, _ = dgimage.decode_png(png)
        if (w, h) != (FRAME_W, FRAME_H):
            raise ToolError(f"candidate frame {sid}/{label} has size {w}x{h}")
        frames[label] = {
            "rgb": rgb,
            "fnv1a64": data["fnv1a64"],
            "png_sha256": sha256_bytes(png),
        }
    clear_identical = frames["black"]["fnv1a64"] == frames["white"]["fnv1a64"]
    metrics = compute_matte_metrics(
        frames["black"]["rgb"], frames["white"]["rgb"], ref_rgb, FRAME_W, FRAME_H
    )
    note = P02_ALIGNMENT_NOTES.get(sid, {"mapping": "unclassified", "note": ""})
    return {
        "scenario": sid,
        "reference": shot_rel,
        "reference_sha256": sha256_bytes(ref_bytes),
        "reference_width": ref_w,
        "reference_height": ref_h,
        "p02_segment": scenario.get("p02_segment"),
        "p02_parity_expected": scenario.get("p02_parity_expected", False),
        "p02_description": scenario.get("p02_description", ""),
        "candidate_stack_screens": [],
        "mapping": note["mapping"],
        "alignment_note": note["note"],
        "black_fnv1a64": frames["black"]["fnv1a64"],
        "white_fnv1a64": frames["white"]["fnv1a64"],
        "black_png_sha256": frames["black"]["png_sha256"],
        "white_png_sha256": frames["white"]["png_sha256"],
        # True when opaque UI covers the whole 960x540 frame, so the clear
        # colour is never visible and black/white frames are identical
        # (all pixels opaque by construction).
        "clear_frames_identical": clear_identical,
        **metrics,
    }


def compute_matte_metrics(black_rgb: bytes, white_rgb: bytes, ref_rgb: bytes,
                          width: int, height: int) -> Dict[str, Any]:
    """Classify UI coverage and compare opaque UI pixels with a p02 reference.

    ``black_rgb``/``white_rgb``/``ref_rgb`` are packed RGB8 buffers of
    ``width*height`` pixels. ``black_rgb`` must come from a ``0x000000FF``
    clear render and ``white_rgb`` from ``0xFFFFFFFF``. For source-over
    compositing, ``white - black = 255 * (1 - alpha)`` per pixel; integer
    blending leaves at most +/-1 rounding per channel, so the mean channel
    difference is used. Only opaque pixels (8-bit alpha >= 253) are scored;
    translucent pixels are background-dependent and reported as a fraction.
    """
    n = width * height
    expected = n * 3
    for name, buf in (("black", black_rgb), ("white", white_rgb), ("ref", ref_rgb)):
        if len(buf) != expected:
            raise ToolError(f"{name} buffer length {len(buf)} != {expected}")
    transparent = translucent = opaque = 0
    exact = near = 0
    abs_sum = 0
    non_monotonic = 0
    b = black_rgb
    w = white_rgb
    r = ref_rgb
    for i in range(0, expected, 3):
        d0 = w[i] - b[i]
        d1 = w[i + 1] - b[i + 1]
        d2 = w[i + 2] - b[i + 2]
        if d0 < 0 or d1 < 0 or d2 < 0 or d0 > 255 or d1 > 255 or d2 > 255:
            non_monotonic += 1
        d = d0 + d1 + d2
        if d < 0:
            d = 0
        elif d > 765:
            d = 765
        alpha_byte = 255 - (d + 1) // 3
        if alpha_byte <= ALPHA_NONE_MAX:
            transparent += 1
            continue
        if alpha_byte < ALPHA_OPAQUE_MIN:
            translucent += 1
            continue
        opaque += 1
        c0 = b[i] - r[i]
        if c0 < 0:
            c0 = -c0
        c1 = b[i + 1] - r[i + 1]
        if c1 < 0:
            c1 = -c1
        c2 = b[i + 2] - r[i + 2]
        if c2 < 0:
            c2 = -c2
        abs_sum += c0 + c1 + c2
        m = c0 if c0 >= c1 else c1
        if c2 > m:
            m = c2
        if m <= EXACT_MAX_CHANNEL_DIFF:
            exact += 1
        if m <= NEAR_MAX_CHANNEL_DIFF:
            near += 1
    changed = opaque - near
    ui = opaque + translucent

    def frac(value: int, denom: int) -> float:
        return round(value / denom, 6) if denom else 0.0

    return {
        "pixels_total": n,
        "transparent_pixels": transparent,
        "translucent_pixels": translucent,
        "opaque_pixels": opaque,
        "ui_pixels": ui,
        "transparent_fraction": frac(transparent, n),
        "translucent_fraction": frac(translucent, n),
        "opaque_fraction": frac(opaque, n),
        "ui_fraction": frac(ui, n),
        "non_monotonic_pixels": non_monotonic,
        "opaque_exact_pixels": exact,
        "opaque_near_pixels": near,
        "opaque_changed_pixels": changed,
        "opaque_exact_fraction": frac(exact, opaque),
        "opaque_near_fraction": frac(near, opaque),
        "opaque_changed_fraction": frac(changed, opaque),
        "opaque_mae": round(abs_sum / (3 * opaque), 4) if opaque else 0.0,
    }


def _aggregate_stats(scenarios: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    keys = [
        "visited", "texture_quads", "solid_quads", "glyph_quads",
        "shadow_glyph_quads", "text_blocks", "default_texts_skipped",
        "focus_outlines", "placeholders", "unresolved", "video_brushes",
        "material_brushes", "sprite_brushes", "upload_failures",
        "texture_lookups", "glyph_page_failures", "glyph_quads_skipped",
        "text_missing_glyphs", "text_replacement_glyphs", "text_missing_boxes",
        "transformed_nodes", "transformed_quads", "rotated_quads",
        "fit_text_shrinks",
    ]
    out = {key: 0 for key in keys}
    for record in scenarios:
        st = record["stats"]
        for key in keys:
            out[key] += int(st.get(key, 0))
    return out


def _findings(scenarios: Sequence[Dict[str, Any]],
              locales: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    by_fnv: Dict[str, List[str]] = {}
    by_png: Dict[str, List[str]] = {}
    for record in scenarios:
        by_fnv.setdefault(record["fnv1a64"], []).append(record["id"])
        by_png.setdefault(record["png_sha256"], []).append(record["id"])
    identical_groups = [
        {"fnv1a64": fnv, "scenarios": ids}
        for fnv, ids in sorted(by_fnv.items(), key=lambda kv: kv[1][0])
        if len(ids) > 1
    ]
    png_groups = [
        {"png_sha256": sha, "scenarios": ids}
        for sha, ids in sorted(by_png.items(), key=lambda kv: kv[1][0])
        if len(ids) > 1
    ]

    material_scenarios: Dict[str, List[str]] = {}
    video_scenarios: Dict[str, List[str]] = {}
    sprite_scenarios: Dict[str, List[str]] = {}
    for record in scenarios:
        sid = record["id"]
        if record["material_brush_resources"]:
            material_scenarios[sid] = record["material_brush_resources"]
        if record["video_brush_resources"]:
            video_scenarios[sid] = record["video_brush_resources"]
        if record["sprite_brush_resources"]:
            sprite_scenarios[sid] = record["sprite_brush_resources"]

    distinct_locale_hashes: Dict[str, int] = {}
    duplicate_locale_groups: Dict[str, List[List[str]]] = {}
    if locales:
        scenario_ids = [r["id"] for r in scenarios]
        for sid in scenario_ids:
            groups: Dict[str, List[str]] = {}
            for loc in locales:
                groups.setdefault(loc["scenario_fnv1a64"][sid], []).append(loc["id"])
            distinct_locale_hashes[sid] = len(groups)
            dupes = [ids for ids in groups.values() if len(ids) > 1]
            if dupes:
                duplicate_locale_groups[sid] = sorted(dupes)

    title_default = next((r for r in scenarios if r["id"] == "title_default"), None)
    title_save = next((r for r in scenarios if r["id"] == "title_has_save"), None)
    title_has_save_visual_change = None
    if title_default is not None and title_save is not None:
        title_has_save_visual_change = title_default["fnv1a64"] != title_save["fnv1a64"]

    return {
        "unique_golden_frames": len(by_fnv),
        "identical_golden_frame_groups": identical_groups,
        "identical_golden_png_groups": png_groups,
        "title_has_save_visual_change": title_has_save_visual_change,
        "material_brush_scenarios": material_scenarios,
        "video_brush_scenarios": video_scenarios,
        "sprite_brush_scenarios": sprite_scenarios,
        "scenario_distinct_locale_hashes": distinct_locale_hashes,
        "duplicate_locale_hash_groups": duplicate_locale_groups,
    }


def _build_invariants(evidence: Dict[str, Any], bindings: Dict[str, Any],
                      font_manifest: Dict[str, Any]) -> List[Dict[str, Any]]:
    scenarios = evidence.get("scenarios", [])
    locales = evidence.get("locales", [])
    p02 = evidence.get("p02_parity", {}) or {}
    pairs = p02.get("pairs", [])
    expected_ids = [s["id"] for s in bindings.get("scenarios", [])]
    actual_ids = [s["id"] for s in scenarios]
    manifest_langs = font_manifest.get("languages", [])
    expected_p02 = sorted(
        s["id"] for s in bindings.get("scenarios", []) if s.get("p02_shot")
    )
    actual_p02 = sorted(p["scenario"] for p in pairs)
    agg = _aggregate_stats(scenarios) if scenarios else {}
    locale_totals = {key: 0 for key in (
        "text_missing_glyphs", "text_replacement_glyphs", "text_missing_boxes",
        "glyph_page_failures", "texture_upload_failures", "unresolved",
        "placeholders", "glyph_quads", "text_blocks",
    )}
    for loc in locales:
        totals = loc.get("totals", {})
        for key in locale_totals:
            locale_totals[key] += int(totals.get(key, 0))
    en_locale = next((l for l in locales if l["id"] == "en"), None)
    en_matches = bool(en_locale) and all(
        en_locale["scenario_fnv1a64"].get(r["id"]) == r["fnv1a64"]
        for r in scenarios
    )
    locale_render_total = sum(int(l.get("scenarios_rendered", 0)) for l in locales)
    backend_smoke = evidence.get("backend_smoke", {}) or {}
    smoke_stats = backend_smoke.get("stats", {}) or {}
    smoke_clean = bool(backend_smoke) and all(
        int(smoke_stats.get(k, 0)) == 0 for k in (
            "placeholders", "unresolved", "upload_failures", "glyph_page_failures",
            "text_missing_glyphs", "text_replacement_glyphs", "text_missing_boxes",
        )
    )

    invariants: List[Dict[str, Any]] = []

    def add(check_id: str, ok: bool, expected: Any, actual: Any, detail: str = "") -> None:
        item: Dict[str, Any] = {
            "id": check_id,
            "ok": bool(ok),
            "expected": expected,
            "actual": actual,
        }
        if detail:
            item["detail"] = detail
        invariants.append(item)

    add("scenario_count_matches_bindings", actual_ids == expected_ids,
        len(expected_ids), len(actual_ids), "scenario ids and order must match bindings")
    add("golden_determinism", all(
        s.get("determinism", {}).get("runs") == 2
        and s.get("determinism", {}).get("identical_fnv1a64") is True
        and s.get("determinism", {}).get("identical_png_sha256") is True
        for s in scenarios) and bool(scenarios),
        "28 scenarios x 2 identical renders",
        f"{sum(1 for s in scenarios if s.get('determinism', {}).get('identical_png_sha256'))}/"
        f"{len(scenarios)}")
    add("golden_placeholders_zero", agg.get("placeholders", -1) == 0, 0,
        agg.get("placeholders"))
    add("golden_unresolved_zero", agg.get("unresolved", -1) == 0, 0,
        agg.get("unresolved"))
    add("golden_upload_failures_zero", agg.get("upload_failures", -1) == 0, 0,
        agg.get("upload_failures"))
    add("golden_glyph_page_failures_zero", agg.get("glyph_page_failures", -1) == 0, 0,
        agg.get("glyph_page_failures"))
    add("golden_missing_glyphs_zero", agg.get("text_missing_glyphs", -1) == 0, 0,
        agg.get("text_missing_glyphs"))
    add("golden_replacement_glyphs_zero", agg.get("text_replacement_glyphs", -1) == 0, 0,
        agg.get("text_replacement_glyphs"))
    add("golden_missing_boxes_zero", agg.get("text_missing_boxes", -1) == 0, 0,
        agg.get("text_missing_boxes"))
    add("golden_last_errors_empty", all(not s.get("last_errors") for s in scenarios),
        [], [s["id"] for s in scenarios if s.get("last_errors")])
    add("golden_quit_not_requested", all(not s.get("quit_requested") for s in scenarios),
        "all false", [s["id"] for s in scenarios if s.get("quit_requested")])
    add("locale_count_15", len(locales) == len(manifest_langs) == EXPECTED_LOCALES,
        EXPECTED_LOCALES, len(locales))
    add("locale_ids_match_font_manifest",
        [l["id"] for l in locales] == [l["id"] for l in manifest_langs],
        [l["id"] for l in manifest_langs], [l["id"] for l in locales])
    add("locale_render_count",
        locale_render_total == EXPECTED_LOCALES * len(expected_ids)
        and all(l.get("scenarios_rendered") == len(expected_ids) for l in locales),
        EXPECTED_LOCALES * len(expected_ids), locale_render_total)
    add("locale_en_matches_golden", en_matches,
        "en locale render hashes equal golden hashes", en_matches)
    add("locale_missing_glyphs_zero", locale_totals["text_missing_glyphs"] == 0, 0,
        locale_totals["text_missing_glyphs"])
    add("locale_replacement_glyphs_zero", locale_totals["text_replacement_glyphs"] == 0, 0,
        locale_totals["text_replacement_glyphs"])
    add("locale_missing_boxes_zero", locale_totals["text_missing_boxes"] == 0, 0,
        locale_totals["text_missing_boxes"])
    add("locale_glyph_page_failures_zero", locale_totals["glyph_page_failures"] == 0, 0,
        locale_totals["glyph_page_failures"])
    add("locale_upload_failures_zero", locale_totals["texture_upload_failures"] == 0, 0,
        locale_totals["texture_upload_failures"])
    add("locale_unresolved_zero", locale_totals["unresolved"] == 0, 0,
        locale_totals["unresolved"])
    add("locale_placeholders_zero", locale_totals["placeholders"] == 0, 0,
        locale_totals["placeholders"])
    add("locale_errors_empty", all(not l.get("errors") for l in locales), [],
        [l["id"] for l in locales if l.get("errors")])
    add("p02_pair_scenarios_match_bindings", actual_p02 == expected_p02,
        expected_p02, actual_p02)
    add("p02_all_have_opaque_pixels",
        bool(pairs) and all(int(p.get("opaque_pixels", 0)) > 0 for p in pairs),
        "> 0 opaque pixels per pair", [p["scenario"] for p in pairs if int(p.get("opaque_pixels", 0)) <= 0])
    add("p02_counts_partition_frame", bool(pairs) and all(
        int(p["transparent_pixels"]) + int(p["translucent_pixels"])
        + int(p["opaque_pixels"]) == FRAME_W * FRAME_H for p in pairs),
        FRAME_W * FRAME_H, [p["scenario"] for p in pairs if
                            int(p["transparent_pixels"]) + int(p["translucent_pixels"])
                            + int(p["opaque_pixels"]) != FRAME_W * FRAME_H])
    add("p02_reference_dimensions", bool(pairs) and all(
        (p.get("reference_width"), p.get("reference_height")) == (FRAME_W, FRAME_H)
        for p in pairs), [FRAME_W, FRAME_H],
        sorted({(p.get("reference_width"), p.get("reference_height")) for p in pairs}))
    add("p02_non_monotonic_zero", bool(pairs) and all(
        int(p.get("non_monotonic_pixels", 0)) == 0 for p in pairs), 0,
        sum(int(p.get("non_monotonic_pixels", 0)) for p in pairs))
    add("backend_smoke_clean", smoke_clean, "zero resource/text failures on d04 smoke",
        {k: smoke_stats.get(k) for k in (
            "placeholders", "unresolved", "upload_failures", "glyph_page_failures",
            "text_missing_glyphs", "text_replacement_glyphs", "text_missing_boxes")})
    return invariants


def check_evidence(evidence: Dict[str, Any], repo_root: Path) -> Tuple[bool, List[str], List[Dict[str, Any]]]:
    """Validate evidence schema, provenance inputs, invariants and p02 arithmetic."""
    errors: List[str] = []
    if evidence.get("schema") != SCHEMA:
        errors.append(f"schema mismatch: {evidence.get('schema')!r} != {SCHEMA!r}")
    if evidence.get("generator") != GENERATOR:
        errors.append(f"generator mismatch: {evidence.get('generator')!r} != {GENERATOR!r}")
    bindings_path = repo_root / DEFAULT_BINDINGS
    font_manifest_path = repo_root / DEFAULT_FONT_MANIFEST
    if not bindings_path.is_file() or not font_manifest_path.is_file():
        return False, errors + [f"missing committed inputs under {repo_root}"], []
    bindings = load_json(bindings_path)
    font_manifest = load_json(font_manifest_path)

    try:
        expected_inputs = compute_inputs(repo_root)
    except ToolError as exc:
        errors.append(str(exc))
        expected_inputs = {}
    actual_inputs = evidence.get("inputs", {})
    for key, expected in expected_inputs.items():
        actual = actual_inputs.get(key, {})
        if actual.get("sha256") != expected["sha256"]:
            errors.append(
                f"input digest mismatch for {key}: evidence {actual.get('sha256')} "
                f"!= current {expected['sha256']}"
            )
    if actual_inputs != expected_inputs:
        for key in expected_inputs:
            if actual_inputs.get(key) != expected_inputs[key]:
                if not any(key in e for e in errors):
                    errors.append(f"input record mismatch for {key}")

    scenarios = evidence.get("scenarios", [])
    pairs = (evidence.get("p02_parity", {}) or {}).get("pairs", [])
    locale_ids = [l.get("id") for l in evidence.get("locales", [])]
    if scenarios:
        fnv_re = re.compile(r"^0x[0-9A-F]{16}$")
        sha_re = re.compile(r"^[0-9a-f]{64}$")
        seen_ids = set()
        for record in scenarios:
            sid = record.get("id")
            if sid in seen_ids:
                errors.append(f"duplicate scenario id {sid}")
            seen_ids.add(sid)
            if not fnv_re.match(str(record.get("fnv1a64", ""))):
                errors.append(f"bad fnv1a64 for {sid}: {record.get('fnv1a64')!r}")
            if not sha_re.match(str(record.get("png_sha256", ""))):
                errors.append(f"bad png_sha256 for {sid}")
            if not record.get("stack_screens"):
                errors.append(f"scenario {sid} has empty stack_screens")
    for pair in pairs:
        sid = pair.get("scenario")
        n = FRAME_W * FRAME_H
        if pair.get("pixels_total") != n:
            errors.append(f"p02 {sid}: pixels_total {pair.get('pixels_total')} != {n}")
        t = int(pair.get("transparent_pixels", 0))
        tr = int(pair.get("translucent_pixels", 0))
        op = int(pair.get("opaque_pixels", 0))
        if t + tr + op != n:
            errors.append(f"p02 {sid}: classification {t}+{tr}+{op} != {n}")
        ex = int(pair.get("opaque_exact_pixels", -1))
        ne = int(pair.get("opaque_near_pixels", -1))
        ch = int(pair.get("opaque_changed_pixels", -1))
        if not (0 <= ex <= ne <= op) or ne + ch != op:
            errors.append(f"p02 {sid}: inconsistent exact/near/changed counts")
        if int(pair.get("ui_pixels", -1)) != op + tr:
            errors.append(f"p02 {sid}: ui_pixels != opaque + translucent")
        if not (0.0 <= float(pair.get("opaque_mae", -1.0)) <= 255.0):
            errors.append(f"p02 {sid}: opaque_mae out of range")
        for frac_key, count_key, denom in (
            ("opaque_exact_fraction", "opaque_exact_pixels", op),
            ("opaque_near_fraction", "opaque_near_pixels", op),
            ("opaque_changed_fraction", "opaque_changed_pixels", op),
            ("transparent_fraction", "transparent_pixels", n),
            ("translucent_fraction", "translucent_pixels", n),
            ("opaque_fraction", "opaque_pixels", n),
        ):
            want = round(int(pair.get(count_key, 0)) / denom, 6) if denom else 0.0
            got = float(pair.get(frac_key, -1.0))
            if abs(got - want) > 2e-6:
                errors.append(f"p02 {sid}: {frac_key} {got} != {want}")

    invariants = _build_invariants(evidence, bindings, font_manifest)
    for item in invariants:
        if not item["ok"]:
            errors.append(f"invariant failed: {item['id']} (actual={item['actual']!r})")
    stored_summary = evidence.get("summary", {})
    if stored_summary.get("all_invariants_ok") is not True:
        errors.append("summary.all_invariants_ok is not true")
    if stored_summary.get("scenario_count") != len(bindings.get("scenarios", [])):
        errors.append("summary.scenario_count does not match bindings")
    if stored_summary.get("locale_count") != EXPECTED_LOCALES:
        errors.append("summary.locale_count != 15")
    if sorted(locale_ids) != sorted(l["id"] for l in font_manifest.get("languages", [])):
        errors.append("locale ids do not match font manifest")
    return (len(errors) == 0), errors, invariants


def capture(demo: Path, repo_root: Path, bundle: Path, pages_dir: Path,
            p02_dir: Path, bindings_path: Path, out_path: Path,
            jobs: int = 2) -> Dict[str, Any]:
    """Run golden capture, 15-locale sweep and p02 parity, write evidence JSON."""
    start = time.time()
    if not demo.is_file():
        raise ToolError(f"demo binary not found: {demo}")
    if not bundle.is_dir():
        raise ToolError(f"bundle directory not found: {bundle}")
    if not pages_dir.is_dir():
        raise ToolError(f"font atlas pages directory not found: {pages_dir}")
    if not bindings_path.is_file():
        raise ToolError(f"bindings not found: {bindings_path}")
    bindings = load_json(bindings_path)
    font_manifest = load_json(repo_root / DEFAULT_FONT_MANIFEST)
    scenario_defs = bindings.get("scenarios", [])
    scenario_ids = [s["id"] for s in scenario_defs]
    languages = sorted(font_manifest.get("languages", []), key=lambda l: int(l.get("order", 0)))
    if len(languages) != EXPECTED_LOCALES:
        raise ToolError(
            f"font manifest has {len(languages)} locales, expected {EXPECTED_LOCALES}"
        )
    locale_defs = [
        {
            "id": loc["id"],
            "lang_arg": loc.get("table_code") or loc["id"],
            "table_code": loc.get("table_code", ""),
            "stack_key": loc.get("stack_key", ""),
            "order": loc.get("order", 0),
        }
        for loc in languages
    ]

    inputs = compute_inputs(repo_root)
    demo_bytes = demo.read_bytes()

    with tempfile.TemporaryDirectory(prefix="p18_agent36_") as tmp:
        work = Path(tmp)

        # 1. Golden capture (each scenario rendered twice).
        print(f"[golden] capturing {len(scenario_defs)} scenarios x2 at {FRAME_W}x{FRAME_H}",
              flush=True)
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
            futures = [
                pool.submit(_capture_golden_one, demo, repo_root, bindings_path,
                            scenario, work, bundle, pages_dir)
                for scenario in scenario_defs
            ]
            golden = [f.result() for f in futures]
        print(f"[golden] done in {time.time() - t0:.1f}s", flush=True)

        # 2. Locale sweep (all scenarios x 15 locales).
        print(f"[locales] rendering {len(locale_defs)} locales x {len(scenario_ids)} scenarios",
              flush=True)
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
            futures = [
                pool.submit(_locale_worker, demo, repo_root, bindings_path, loc,
                            scenario_ids, work, bundle, pages_dir)
                for loc in locale_defs
            ]
            locales = [f.result() for f in futures]
        for loc in locales:
            loc["scenarios_changed_from_en"] = sum(
                1 for sid in scenario_ids
                if loc["scenario_fnv1a64"][sid] != next(
                    r["fnv1a64"] for r in golden if r["id"] == sid)
            )
        print(f"[locales] done in {time.time() - t0:.1f}s", flush=True)

        # 3. p02 UI-only parity for every scenario declaring p02_shot.
        p02_defs = [s for s in scenario_defs if s.get("p02_shot")]
        print(f"[p02] rendering black/white matte pairs for {len(p02_defs)} scenarios",
              flush=True)
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
            futures = [
                pool.submit(_p02_worker, demo, repo_root, bindings_path,
                            DEFAULT_BINDINGS.as_posix(), scenario, p02_dir,
                            work, bundle, pages_dir)
                for scenario in p02_defs
            ]
            pairs = [f.result() for f in futures]
        golden_by_id = {r["id"]: r for r in golden}
        for pair in pairs:
            gold = golden_by_id[pair["scenario"]]
            pair["candidate_stack_screens"] = gold["stack_screens"]
        print(f"[p02] done in {time.time() - t0:.1f}s", flush=True)

    # 4. Backend smoke (d04 sink) on a representative multi-resource scenario.
    smoke_scenario = "language_select"
    smoke_json = Path(tempfile.mkdtemp(prefix="p18_agent36_smoke_")) / "smoke.json"
    try:
        smoke_data = _run_json_demo(
            demo, repo_root, smoke_scenario, smoke_json,
            backend="d04", bundle=bundle, pages_dir=pages_dir, bindings=bindings_path,
        )
    finally:
        try:
            smoke_json.unlink()
            smoke_json.parent.rmdir()
        except OSError:
            pass
    smoke_stats = smoke_data["stats"]
    smoke_keys = [
        "visited", "texture_quads", "solid_quads", "glyph_quads", "text_blocks",
        "placeholders", "unresolved", "video_brushes", "material_brushes",
        "sprite_brushes", "upload_failures", "glyph_page_failures",
        "glyph_quads_skipped", "text_missing_glyphs", "text_replacement_glyphs",
        "text_missing_boxes",
    ]
    backend_smoke = {
        "scenario": smoke_scenario,
        "backend": "d04",
        "fnv1a64": smoke_data["fnv1a64"],
        "quad_golden_fnv1a64": golden_by_id[smoke_scenario]["fnv1a64"],
        "same_fn_as_quad": smoke_data["fnv1a64"] == golden_by_id[smoke_scenario]["fnv1a64"],
        "draw_calls": smoke_data.get("draw_calls", 0),
        "live_textures": smoke_data.get("live_textures", 0),
        "stats": {key: smoke_stats.get(key, 0) for key in smoke_keys},
        "note": ("d04 sink smoke only: different sink implementation from the quad "
                 "golden backend, so its FNV-1a64 is not expected to equal the quad hash."),
    }

    aggregate = _aggregate_stats(golden)
    findings = _findings(golden, locales)
    p02_values = [p["opaque_mae"] for p in pairs]
    p02_near = [p["opaque_near_fraction"] for p in pairs]

    evidence: Dict[str, Any] = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "viewport": [FRAME_W, FRAME_H],
        "backend": BACKEND,
        "clear_colors": {
            "golden": CLEAR_DEFAULT,
            "matte_black": CLEAR_BLACK,
            "matte_white": CLEAR_WHITE,
        },
        "inputs": inputs,
        "renderer": {
            "tool": "dg_ui_real_flow_demo",
            "file": "dg_ui_real_flow_demo.exe",
            "sha256": sha256_bytes(demo_bytes),
            "bytes": len(demo_bytes),
            "invocation": ("dg_ui_real_flow_demo --scenario <id> --repo <repo> "
                           "--width 960 --height 540 --pack-dir <bundle> "
                           "--pages-dir <atlas-pages> --bindings <bindings> "
                           "--clear <clear> [--lang <table_code>] --out <png> --json <json>"),
        },
        "method": {
            "golden": ("Every bindings scenario rendered twice with the default clear; "
                       "FNV-1a64, PNG SHA-256, byte size and stats must match."),
            "locales": ("Every scenario rendered for all 15 font_manifest locales using "
                        "each locale table_code; en hashes must equal golden hashes."),
            "p02_matte": ("Black (0x000000FF) and white (0xFFFFFFFF) clear renders: "
                          "alpha_byte = 255 - round(sum_channel(white - black) / 3); "
                          f"transparent <= {ALPHA_NONE_MAX}, opaque >= {ALPHA_OPAQUE_MIN}, "
                          "otherwise translucent. Only opaque pixels are compared "
                          "against the 960x540 p02 reference; translucent pixels are "
                          "background-dependent and reported unscored."),
            "thresholds": {
                "alpha_none_max": ALPHA_NONE_MAX,
                "alpha_opaque_min": ALPHA_OPAQUE_MIN,
                "exact_max_channel_diff": EXACT_MAX_CHANNEL_DIFF,
                "near_max_channel_diff": NEAR_MAX_CHANNEL_DIFF,
            },
        },
        "summary": {
            "scenario_count": len(golden),
            "golden_deterministic_scenarios": len(golden),
            "locale_count": len(locales),
            "locale_render_count": len(locales) * len(scenario_ids),
            "p02_pair_count": len(pairs),
            "unique_golden_frames": findings["unique_golden_frames"],
            "aggregate_stats": aggregate,
            "locale_totals": {
                key: sum(int(loc["totals"][key]) for l in locales)
                for key in (
                    "glyph_quads", "shadow_glyph_quads", "text_blocks",
                    "text_missing_glyphs", "text_replacement_glyphs",
                    "text_missing_boxes", "glyph_page_failures",
                    "texture_upload_failures", "unresolved", "placeholders",
                )
            },
            "p02_opaque_mae_mean": round(sum(p02_values) / len(p02_values), 4) if p02_values else 0.0,
            "p02_opaque_near_fraction_mean": (
                round(sum(p02_near) / len(p02_near), 6) if p02_near else 0.0),
        },
        "scenarios": golden,
        "locales": locales,
        "p02_parity": {
            "method": ("Dual-clear UI coverage matte; opaque pixels scored against the "
                       "p02 reference, translucent pixels reported only; all bindings "
                       "scenarios declare p02_parity_expected=false."),
            "thresholds": {
                "alpha_none_max": ALPHA_NONE_MAX,
                "alpha_opaque_min": ALPHA_OPAQUE_MIN,
                "exact_max_channel_diff": EXACT_MAX_CHANNEL_DIFF,
                "near_max_channel_diff": NEAR_MAX_CHANNEL_DIFF,
            },
            "summary": {
                "pair_count": len(pairs),
                "pixels_per_frame": FRAME_W * FRAME_H,
                "total_opaque_pixels": sum(int(p["opaque_pixels"]) for p in pairs),
                "total_translucent_pixels": sum(int(p["translucent_pixels"]) for p in pairs),
                "opaque_mae_mean": (
                    round(sum(p02_values) / len(p02_values), 4) if p02_values else 0.0),
                "opaque_near_fraction_mean": (
                    round(sum(p02_near) / len(p02_near), 6) if p02_near else 0.0),
            },
            "pairs": pairs,
        },
        "backend_smoke": backend_smoke,
        "findings": findings,
    }

    invariants = _build_invariants(evidence, bindings, font_manifest)
    evidence["invariants"] = invariants
    evidence["summary"]["invariant_count"] = len(invariants)
    evidence["summary"]["invariants_failed"] = sum(1 for i in invariants if not i["ok"])
    evidence["summary"]["all_invariants_ok"] = all(i["ok"] for i in invariants)

    write_json(out_path, evidence)
    failed = [i["id"] for i in invariants if not i["ok"]]
    print(f"[capture] wrote {out_path} ({out_path.stat().st_size} bytes) in "
          f"{time.time() - start:.1f}s; invariants={len(invariants) - len(failed)}/"
          f"{len(invariants)} failed={failed}", flush=True)
    return evidence


def cmd_capture(args: argparse.Namespace) -> int:
    repo_root = args.repo.resolve()
    bindings_path = args.bindings if args.bindings is not None else repo_root / DEFAULT_BINDINGS
    out_path = args.out if args.out is not None else repo_root / DEFAULT_EVIDENCE
    try:
        evidence = capture(
            demo=args.demo.resolve(),
            repo_root=repo_root,
            bundle=args.bundle.resolve(),
            pages_dir=args.pages_dir.resolve(),
            p02_dir=args.p02_shots.resolve(),
            bindings_path=bindings_path.resolve(),
            out_path=out_path.resolve(),
            jobs=max(1, int(args.jobs)),
        )
    except ToolError as exc:
        print(f"capture failed: {exc}", file=sys.stderr)
        return 1
    return 0 if evidence["summary"]["all_invariants_ok"] else 1


def cmd_check(args: argparse.Namespace) -> int:
    repo_root = args.repo.resolve()
    evidence_path = args.evidence if args.evidence is not None else repo_root / DEFAULT_EVIDENCE
    try:
        evidence = load_json(evidence_path)
    except (OSError, ValueError) as exc:
        print(f"cannot read evidence {evidence_path}: {exc}", file=sys.stderr)
        return 1
    ok, errors, invariants = check_evidence(evidence, repo_root)
    passed = sum(1 for i in invariants if i["ok"])
    print(f"[check] {evidence_path}: {passed}/{len(invariants)} invariants passed; "
          f"scenarios={len(evidence.get('scenarios', []))}; "
          f"locales={len(evidence.get('locales', []))}; "
          f"p02_pairs={len((evidence.get('p02_parity', {}) or {}).get('pairs', []))}")
    if errors:
        for err in errors:
            print(f"  ERROR: {err}", file=sys.stderr)
        return 1
    print("[check] OK")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    cap = sub.add_parser("capture", help="run live golden/locale/p02 capture")
    cap.add_argument("--repo", type=Path, default=REPO_ROOT)
    cap.add_argument("--demo", type=Path, required=True,
                     help="path to dg_ui_real_flow_demo.exe")
    cap.add_argument("--bundle", type=Path, required=True,
                     help="converted bundle directory containing manifest.json and packs/")
    cap.add_argument("--pages-dir", type=Path, required=True,
                     help="prebaked font atlas pages directory (*.r8)")
    cap.add_argument("--p02-shots", type=Path, required=True,
                     help="p02 checkout root or shots directory containing the reference PNGs")
    cap.add_argument("--bindings", type=Path, default=None,
                     help="override flow bindings JSON (default analysis/ui/runtime/p18_flow_bindings.json)")
    cap.add_argument("--out", type=Path, default=None,
                     help="output evidence JSON (default analysis/ui/runtime/p18_agent36_flow_golden.json)")
    cap.add_argument("--jobs", type=int, default=2,
                     help="parallel render workers (default 2; this host has 2 cores / 4 threads)")
    cap.set_defaults(func=cmd_capture)

    chk = sub.add_parser("check", help="validate committed evidence (offline)")
    chk.add_argument("--repo", type=Path, default=REPO_ROOT)
    chk.add_argument("--evidence", type=Path, default=None)
    chk.set_defaults(func=cmd_check)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

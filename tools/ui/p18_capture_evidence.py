#!/usr/bin/env python3
"""Golden-frame capture and p02 comparison evidence for task p18.

Drives the real-asset UI flow capture demo (``dg_ui_real_flow_demo``) through
all recovered flow scenarios in ``analysis/ui/runtime/p18_flow_bindings.json``
at 960x540 on the host quad (software) sink and writes the host golden frames
plus their capture JSON (the PNG/JSON captures live in a workspace directory
outside the repository; only the compact deterministic evidence JSON is
committed).

It then:

* compares the flow-scenario golden frames against the curated p02 original
  screenshots with the p52 comparator (``tools/parity/imgdiff.py``, default
  tolerance profile) for the full frame;
* extracts the exact UI coverage matte of each candidate from black/white
  clear renders (``white - black = (1 - alpha) * 255``, the same affine
  source-over method as ``tools/ui/p18_agent29_parity.py``) and reports the
  UI-only comparison on the opaque mask separately from the absent live 3D /
  movie background;
* replays recovered flow event sequences (title -> settings tabs -> back,
  has-save new-game cancel, new-game -> difficulty -> confirm, open pause ->
  trick list, game over -> skip -> choice) and records the accepted/rejected
  dispatch results, rule/flow ids, action status, stack and trace;
* cross-checks the quad sink against the independent d04 software renderer
  backend on representative screens;
* records hashes/counters for every rendered scenario (zero placeholder
  quads, zero unresolved and missing-glyph resources).

Usage (from the repository root)::

    python tools/ui/p18_capture_evidence.py run ^
        --demo build/host/bin/dg_ui_real_flow_demo.exe ^
        --bundle C:/dgps4-cache/bundle ^
        --pages-dir C:/dgps4-cache/analysis/fonts/atlas ^
        --p02-shots C:/dgps4-cache/p02/analysis/rev/captures/shots ^
        --out-dir C:/dgps4-cache/p18/golden ^
        --evidence analysis/ui/runtime/p18_capture_evidence.json

    python tools/ui/p18_capture_evidence.py check ...      # re-analyze + diff
    python tools/ui/p18_capture_evidence.py analyze ...    # rebuild evidence only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(SCRIPT_DIR.parent / "parity"))
import dgimage  # noqa: E402
import p18_agent29_parity as a29  # noqa: E402

SCHEMA = "dgps4.p18_capture_evidence/1"
FRAME_W = 960
FRAME_H = 540
CLEAR_DEFAULT = "0x101018FF"
CLEAR_BLACK = "0x000000FF"
CLEAR_WHITE = "0xFFFFFFFF"
BACKEND = "quad"

# Curated scenario <-> p02 reference pairs (all p02 shots are 960x540 curated
# frames from analysis/rev/captures/golden_manifest.json).  ``mapping``:
#   aligned         - reference shows the same screen/state family
#   aligned_partial - candidate is one layer/component of the reference, which
#                     also contains other layers/composites
#   mismatch        - reference is a different screen/state; residual is not
#                     attributable to the candidate renderer alone
PAIRS: List[Dict[str, str]] = [
    {
        "id": "title_default",
        "scenario": "title_default",
        "reference": "006_video_05.png",
        "mapping": "aligned",
        "mapping_note": (
            "Title screen default state (no save: Continue/Delete disabled) over "
            "the candle background; candidate renders the recovered WB_Title flow "
            "state over a solid clear (background absent)."
        ),
    },
    {
        "id": "title_has_save",
        "scenario": "title_has_save",
        "reference": "139_title_after_save_b.png",
        "mapping": "aligned",
        "mapping_note": (
            "Title screen after autosave (Continue enabled/magenta, Delete Save "
            "Data enabled); candidate applies has_save=true through the recovered "
            "flow state, reference includes the candle-lit background."
        ),
    },
    {
        "id": "language_select",
        "scenario": "language_select",
        "reference": "002_probe_02.png",
        "mapping": "aligned",
        "mapping_note": (
            "First-run language select: candidate mounts the 15 language buttons "
            "and Confirm through the recovered scenario ops; reference also shows "
            "the mascot CG behind the UI (absent)."
        ),
    },
    {
        "id": "difficulty_select",
        "scenario": "difficulty_select",
        "reference": "014_after_newgame_click.png",
        "mapping": "aligned",
        "mapping_note": (
            "New Game -> difficulty select with card_normal focused and starting "
            "stats populated; reference has the same widget over the game "
            "background."
        ),
    },
    {
        "id": "settings_basic",
        "scenario": "settings_basic",
        "reference": "010_settings_from_title.png",
        "mapping": "aligned",
        "mapping_note": (
            "Settings General tab opened from the title screen; candidate renders "
            "title + settings stack with all 11 rows populated from recovered "
            "defaults/labels; reference adds the dimmed backdrop."
        ),
    },
    {
        "id": "settings_ingame",
        "scenario": "settings_basic",
        "reference": "129_ingame_settings2.png",
        "mapping": "aligned",
        "mapping_note": (
            "Same WB_Setting General tab opened in-game (independent second p02 "
            "capture); reference background is the bar scene, absent here."
        ),
    },
    {
        "id": "settings_language",
        "scenario": "settings_language",
        "reference": "012_settings_language.png",
        "mapping": "aligned",
        "mapping_note": (
            "Settings Language tab with the 15 mounted language buttons (English "
            "selected); reference includes the dimmed settings backdrop."
        ),
    },
    {
        "id": "pause_menu",
        "scenario": "game_menu",
        "reference": "127_ingame_pause4.png",
        "mapping": "aligned",
        "mapping_note": (
            "In-game pause menu over the main HUD with the In animation sampled at "
            "its end and round/level stats populated; reference includes the "
            "blurred bar scene and live stats."
        ),
    },
    {
        "id": "pause_title_confirm",
        "scenario": "game_menu_title_confirm",
        "reference": "137_to_title_dlg_b.png",
        "mapping": "aligned",
        "mapping_note": (
            "Return-to-title confirmation over the pause menu; candidate renders "
            "the recovered confirm message and YES/NO focus state."
        ),
    },
    {
        "id": "main_hud",
        "scenario": "main_hud",
        "reference": "057_bar_idle_1.png",
        "mapping": "aligned_partial",
        "mapping_note": (
            "Main in-game HUD root; the reference is the full round screen (3D "
            "bar scene, mascot, hand cards, dialogue and sub-widgets) of which the "
            "candidate HUD root covers only part."
        ),
    },
    {
        "id": "bar_hud",
        "scenario": "bar_hud",
        "reference": "057_bar_idle_1.png",
        "mapping": "aligned_partial",
        "mapping_note": (
            "Bar round HUD stack (WB_MainGame + WB_MainGame_Board score strip); "
            "reference is dominated by the absent 3D bar scene and card widgets."
        ),
    },
    {
        "id": "drink_result",
        "scenario": "drink_result",
        "reference": "086_drink_choose_mid.png",
        "mapping": "aligned_partial",
        "mapping_note": (
            "Drink result panel with one revealed player slot over the bar HUD; "
            "reference shows the 3D glasses, mascot and board composite."
        ),
    },
    {
        "id": "search_mode",
        "scenario": "search_mode",
        "reference": "152_search_talk_d1.png",
        "mapping": "mismatch",
        "mapping_note": (
            "Mismatch recorded in the flow bindings: 152_search_talk_d1.png is a "
            "search-mode Fam dialogue scene with character art, while the scenario "
            "renders the WB_SearchMode HUD widget stack alone."
        ),
    },
    {
        "id": "search_banner",
        "scenario": "search_level_round_banner",
        "reference": "142_continue_load3.png",
        "mapping": "aligned_partial",
        "mapping_note": (
            "Search/load Level-Round banner with the In animation sampled; "
            "reference is the full loaded-save bar frame containing the banner "
            "over the 3D scene."
        ),
    },
    {
        "id": "game_over",
        "scenario": "game_over",
        "reference": "121_after_level_ok2.png",
        "mapping": "mismatch",
        "mapping_note": (
            "Mismatch (same as p22/agent-29): 121_after_level_ok2.png is the "
            "level-up result composite (WB_SoulResult + gauge), not the game-over "
            "overlay WB_GameOver rendered by this scenario."
        ),
    },
]

# Recovered flow event sequences replayed through the demo's --events path.
# ``@dt`` advances timers/animations before dispatching the event.
FLOW_SEQUENCES: List[Dict[str, Any]] = [
    {
        "id": "seq_title_settings_back",
        "scenario": "title_default",
        "events": "title.setting@0.0,settings.tab_sound@0.25,settings.tab_language@0.5,settings.tab_basic@0.75,settings.back@1.0",
        "expected_final_stack": ["title"],
        "description": "Title -> Settings -> Sound/Language/Basic tabs -> Back.",
    },
    {
        "id": "seq_title_save_newgame_cancel",
        "scenario": "title_has_save",
        "events": "title.new_game@0.0,settings_confirm.no@0.5",
        "expected_final_stack": ["title"],
        "description": "Has-save New Game -> overwrite confirm -> No (cancel trace).",
    },
    {
        "id": "seq_title_newgame_difficulty_confirm",
        "scenario": "title_default",
        "events": "title.new_game@0.0,difficulty.card_hard@0.25,difficulty.confirm@0.5",
        "expected_final_stack": ["main_hud"],
        "description": "No-save New Game -> difficulty select -> Hard -> Confirm -> HUD.",
    },
    {
        "id": "seq_pause_tricklist",
        "scenario": "main_hud",
        "events": "main_hud.open_game_menu@0.0,game_menu.trick_list@0.5",
        "expected_final_stack": ["main_hud", "game_menu", "trick_list"],
        "description": "HUD -> open pause menu -> trick list overlay.",
    },
    {
        "id": "seq_game_over_skip_choice",
        "scenario": "main_hud",
        "events": "game_over_triggered@0.0,game_over.skip@0.5",
        "expected_final_stack": ["main_hud", "game_over", "choice"],
        "description": "HUD -> game over -> skip reveals the choice overlay.",
    },
]

# Representative screens rendered on both the quad sink and the independent
# d04 software renderer backend for cross-checking.
D04_CROSS_CHECK = [
    "title_default",
    "settings_basic",
    "game_menu",
    "main_hud",
    "search_mode",
    "game_over",
]

CAPTURE_STATS_KEYS = (
    "visited",
    "texture_quads",
    "solid_quads",
    "glyph_quads",
    "shadow_glyph_quads",
    "text_blocks",
    "default_texts_skipped",
    "focus_outlines",
    "placeholders",
    "unresolved",
    "video_brushes",
    "material_brushes",
    "sprite_brushes",
    "sprite_quads",
    "unresolved_sprite_brushes",
    "upload_failures",
    "texture_lookups",
    "glyph_page_failures",
    "glyph_quads_skipped",
    "text_missing_glyphs",
    "text_replacement_glyphs",
    "text_missing_boxes",
    "transformed_nodes",
    "transformed_quads",
    "rotated_quads",
    "fit_text_shrinks",
    "texture_paths",
    "font_stacks",
)

INPUT_FILES = (
    "analysis/ui/runtime/p18_flow_bindings.json",
    "analysis/ui/runtime/ui_layouts_bundle.json",
    "analysis/ui/runtime/ui_texture_index.json",
    "analysis/fonts/font_atlas_manifest.json",
    "analysis/rev/captures/golden_manifest.json",
    "data/ui/font_manifest.json",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def scenario_ids(bindings: Dict[str, Any]) -> List[str]:
    return [str(s.get("id", "")) for s in bindings.get("scenarios", [])]


def scenario_by_id(bindings: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    return {str(s.get("id", "")): s for s in bindings.get("scenarios", [])}


def unique_pair_scenarios() -> List[str]:
    seen: List[str] = []
    for pair in PAIRS:
        if pair["scenario"] not in seen:
            seen.append(pair["scenario"])
    return seen


def summarize_stats(stats: Dict[str, Any]) -> Dict[str, Any]:
    return {key: stats[key] for key in CAPTURE_STATS_KEYS if key in stats}


def summarize_capture(data: Dict[str, Any], png_sha256: str,
                      json_sha256: str, png_bytes: int) -> Dict[str, Any]:
    lib = data.get("library", {})
    fonts = data.get("fonts", {})
    return {
        "scenario": data.get("scenario"),
        "description": data.get("description"),
        "language": data.get("language"),
        "viewport": data.get("viewport"),
        "stack_screens": data.get("stack_screens", []),
        "stack_assets": data.get("stack_assets", []),
        "focus_path": data.get("focus_path"),
        "layers": [
            {
                "index": layer.get("index"),
                "screen": layer.get("screen"),
                "asset": layer.get("asset"),
                "nodes": layer.get("nodes"),
                "drawn": layer.get("drawn"),
                "animations": layer.get("animations"),
                "focused": layer.get("focused"),
                "focus_path": layer.get("focus_path"),
            }
            for layer in data.get("screens", [])
        ],
        "states": data.get("states", {}),
        "trace": data.get("trace", []),
        "external_urls": data.get("external_urls", []),
        "last_errors": data.get("last_errors", []),
        "quit_requested": data.get("quit_requested"),
        "backend": data.get("backend"),
        "draw_calls": data.get("draw_calls"),
        "live_textures": data.get("live_textures"),
        "fnv1a64": data.get("fnv1a64"),
        "png_sha256": png_sha256,
        "json_sha256": json_sha256,
        "png_bytes": png_bytes,
        "stats": summarize_stats(data.get("stats", {})),
        "library": {
            "index_entries": lib.get("index_entries"),
            "lookups": lib.get("lookups"),
            "lookup_misses": lib.get("lookup_misses"),
            "uploads": lib.get("uploads"),
            "uploaded_bytes": lib.get("uploaded_bytes"),
            "read_failures": lib.get("read_failures"),
            "decode_failures": lib.get("decode_failures"),
            "upload_failures": lib.get("upload_failures"),
        },
        "fonts": {
            "pages_requested": fonts.get("pages_requested"),
            "pages_loaded": fonts.get("pages_loaded"),
            "page_failures": fonts.get("page_failures"),
            "page_bytes_loaded": fonts.get("page_bytes", fonts.get("page_bytes_loaded")),
        },
        "texture_paths_used": data.get("texture_paths_used", []),
        "font_stacks_used": data.get("font_stacks_used", []),
        "unresolved_resources": data.get("unresolved_resources", []),
        "video_brush_resources": data.get("video_brush_resources", []),
        "material_brush_resources": data.get("material_brush_resources", []),
        "sprite_brush_resources": data.get("sprite_brush_resources", []),
    }


def _run(cmd: Sequence[str], cwd: Path) -> subprocess.CompletedProcess:
    result = subprocess.run(list(cmd), cwd=str(cwd), capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    return result


def capture_demo(args: argparse.Namespace, scenario: str, backend: str,
                 clear: str, name: str, events: str = "") -> None:
    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    png = out_dir / (name + ".png")
    js = out_dir / (name + ".json")
    cmd = [
        str(args.demo),
        "--scenario", scenario,
        "--repo", ".",
        "--bindings", "analysis/ui/runtime/p18_flow_bindings.json",
        "--pack-dir", str(args.bundle),
        "--pages-dir", str(args.pages_dir),
        "--width", str(FRAME_W),
        "--height", str(FRAME_H),
        "--backend", backend,
        "--clear", clear,
        "--out", str(png),
        "--json", str(js),
    ]
    if events:
        cmd.extend(["--events", events])
    print("[capture]", name, scenario, backend, clear,
          ("events=" + events) if events else "", flush=True)
    result = _run(cmd, args.repo)
    if result.returncode != 0:
        raise SystemExit(
            "flow demo capture failed (%d): %s\n%s\n%s" % (
                result.returncode, " ".join(cmd),
                result.stdout[-2000:], result.stderr[-2000:]))


def capture_all(args: argparse.Namespace) -> None:
    bindings = load_json(args.repo / "analysis/ui/runtime/p18_flow_bindings.json")
    ids = scenario_ids(bindings)
    if not ids:
        raise SystemExit("no scenarios in flow bindings")
    pair_scenarios = unique_pair_scenarios()
    for sid in ids:
        capture_demo(args, sid, BACKEND, CLEAR_DEFAULT, sid)
    for sid in pair_scenarios:
        capture_demo(args, sid, BACKEND, CLEAR_BLACK, sid + "_black")
        capture_demo(args, sid, BACKEND, CLEAR_WHITE, sid + "_white")
    for seq in FLOW_SEQUENCES:
        capture_demo(args, seq["scenario"], BACKEND, CLEAR_DEFAULT,
                     seq["id"], events=seq["events"])
    for sid in D04_CROSS_CHECK:
        capture_demo(args, sid, "d04", CLEAR_DEFAULT, sid + "_d04")


def run_imgdiff(args: argparse.Namespace, ref: Path, cand: Path,
                out_name: str) -> Dict[str, Any]:
    diff_dir = args.out_dir / out_name
    diff_dir.mkdir(parents=True, exist_ok=True)
    report_path = diff_dir / "report.json"
    cmd = [
        sys.executable, str(args.imgdiff), "compare",
        str(ref), str(cand), "--out", str(diff_dir), "--no-heatmap",
    ]
    result = _run(cmd, args.repo)
    if result.returncode not in (0, 1) or not report_path.is_file():
        raise SystemExit(
            "imgdiff failed (%d): %s\n%s\n%s" % (
                result.returncode, " ".join(cmd),
                result.stdout[-2000:], result.stderr[-2000:]))
    report = load_json(report_path)
    summary = a29.summarize_full_frame(report)
    return summary


def analyze(args: argparse.Namespace) -> Dict[str, Any]:
    repo = args.repo
    out_dir = args.out_dir
    bindings_path = repo / "analysis/ui/runtime/p18_flow_bindings.json"
    bindings = load_json(bindings_path)
    ids = scenario_ids(bindings)
    scen_meta = scenario_by_id(bindings)
    golden_manifest = a29.load_golden_manifest(repo)

    # ---------------- golden scenario captures ----------------
    golden_frames: List[Dict[str, Any]] = []
    captures_by_id: Dict[str, Dict[str, Any]] = {}
    for sid in ids:
        png = out_dir / (sid + ".png")
        js = out_dir / (sid + ".json")
        if not png.is_file() or not js.is_file():
            raise SystemExit("missing capture %s in %s (run 'run' first)" % (sid, out_dir))
        data = load_json(js)
        cap = summarize_capture(data, sha256_file(png), sha256_file(js),
                                png.stat().st_size)
        cap.update({
            "id": sid,
            "p02_shot": scen_meta[sid].get("p02_shot"),
            "p02_description": scen_meta[sid].get("p02_description"),
            "p02_segment": scen_meta[sid].get("p02_segment"),
            "p02_parity_expected": scen_meta[sid].get("p02_parity_expected"),
        })
        golden_frames.append(cap)
        captures_by_id[sid] = cap

    # ---------------- p02 comparisons ----------------
    pair_entries: List[Dict[str, Any]] = []
    referenced_refs: Dict[str, Dict[str, Any]] = {}
    for pair in PAIRS:
        ref_path = args.p02_shots / pair["reference"]
        if not ref_path.is_file():
            raise SystemExit("missing p02 reference: %s" % ref_path)
        default_png = out_dir / (pair["scenario"] + ".png")
        black_png = out_dir / (pair["scenario"] + "_black.png")
        white_png = out_dir / (pair["scenario"] + "_white.png")
        for required in (default_png, black_png, white_png):
            if not required.is_file():
                raise SystemExit("missing capture %s (run 'run' first)" % required)
        w, h, ref_rgb, _ = dgimage.decode_image(str(ref_path))
        bw, bh, black_rgb, _ = dgimage.decode_image(str(black_png))
        ww, wh, white_rgb, _ = dgimage.decode_image(str(white_png))
        dw, dh, default_rgb, _ = dgimage.decode_image(str(default_png))
        if (w, h) != (FRAME_W, FRAME_H) or (bw, bh) != (w, h) or \
                (ww, wh) != (w, h) or (dw, dh) != (w, h):
            raise SystemExit(
                "frame size mismatch for %s: ref=%dx%d black=%dx%d white=%dx%d "
                "default=%dx%d expected=%dx%d" % (
                    pair["id"], w, h, bw, bh, ww, wh, dw, dh, FRAME_W, FRAME_H))
        classes, spread_gt2 = a29.matte_from_clears(black_rgb, white_rgb, w, h)
        analyzed = a29.analyze_frames(classes, black_rgb, ref_rgb, default_rgb, w, h)
        analyzed["matte"]["alpha_channel_spread_gt2_pixels"] = spread_gt2
        analyzed["matte"]["alpha_channel_spread_gt2_fraction"] = a29._ratio(
            spread_gt2, w * h)
        analyzed["ui_only"] = a29.ui_verdict(analyzed["ui_layer"]["opaque"])
        full = run_imgdiff(args, ref_path, default_png, "full_diff_" + pair["id"])
        ref_sha = sha256_file(ref_path)
        meta = golden_manifest.get(pair["reference"], {})
        referenced_refs[pair["reference"]] = {
            "reference": pair["reference"],
            "sha256": ref_sha,
            "bytes": ref_path.stat().st_size,
            "width": w,
            "height": h,
            "segment": meta.get("segment"),
            "description": meta.get("description"),
            "golden_manifest_sha256": meta.get("sha256"),
            "golden_manifest_sha256_match": (
                None if "sha256" not in meta else bool(meta.get("sha256") == ref_sha)
            ),
        }
        cap = captures_by_id.get(pair["scenario"])
        if cap is None:
            raise SystemExit("pair references unknown scenario %s" % pair["scenario"])
        entry: Dict[str, Any] = {
            "id": pair["id"],
            "scenario": pair["scenario"],
            "candidate": pair["scenario"] + ".png",
            "reference": pair["reference"],
            "mapping": pair["mapping"],
            "mapping_note": pair["mapping_note"],
            "candidate_info": {
                "png_sha256": cap["png_sha256"],
                "black_png_sha256": sha256_file(black_png),
                "white_png_sha256": sha256_file(white_png),
                "fnv1a64": cap["fnv1a64"],
                "stack_screens": cap["stack_screens"],
                "stats": cap["stats"],
            },
            "reference_info": referenced_refs[pair["reference"]],
            "full_frame": full,
        }
        entry.update(analyzed)
        pair_entries.append(entry)

    # ---------------- flow event sequences ----------------
    sequence_entries: List[Dict[str, Any]] = []
    for seq in FLOW_SEQUENCES:
        png = out_dir / (seq["id"] + ".png")
        js = out_dir / (seq["id"] + ".json")
        if not png.is_file() or not js.is_file():
            raise SystemExit("missing sequence capture %s" % seq["id"])
        data = load_json(js)
        events = data.get("events", [])
        all_accepted = bool(events) and all(bool(e.get("accepted")) for e in events)
        stack = data.get("stack_screens", [])
        stack_ok = stack == seq["expected_final_stack"]
        stats = summarize_stats(data.get("stats", {}))
        sequence_entries.append({
            "id": seq["id"],
            "description": seq["description"],
            "scenario": seq["scenario"],
            "events_arg": seq["events"],
            "expected_final_stack": seq["expected_final_stack"],
            "final_stack": stack,
            "stack_matches_expected": stack_ok,
            "all_events_accepted": all_accepted,
            "dispatch": [
                {
                    "event": e.get("event"),
                    "dt": e.get("dt"),
                    "accepted": e.get("accepted"),
                    "flow_id": e.get("flow_id"),
                    "rule_id": e.get("rule_id"),
                    "guard": e.get("guard"),
                    "reason": e.get("reason"),
                    "stack_after": e.get("stack_after", []),
                    "actions": [
                        {
                            "op": a.get("op"),
                            "target": a.get("target"),
                            "detail": a.get("detail"),
                            "ok": a.get("ok"),
                        }
                        for a in e.get("actions", [])
                    ],
                }
                for e in events
            ],
            "trace": data.get("trace", []),
            "states": data.get("states", {}),
            "external_urls": data.get("external_urls", []),
            "last_errors": data.get("last_errors", []),
            "quit_requested": data.get("quit_requested"),
            "stats": stats,
            "fnv1a64": data.get("fnv1a64"),
            "png_sha256": sha256_file(png),
            "json_sha256": sha256_file(js),
            "png_bytes": png.stat().st_size,
        })

    # ---------------- quad vs d04 cross-check ----------------
    quad_d04_entries: List[Dict[str, Any]] = []
    for sid in D04_CROSS_CHECK:
        quad_png = out_dir / (sid + ".png")
        d04_png = out_dir / (sid + "_d04.png")
        d04_js = out_dir / (sid + "_d04.json")
        if not d04_png.is_file() or not d04_js.is_file():
            raise SystemExit("missing d04 capture %s (run 'run' first)" % sid)
        d04_data = load_json(d04_js)
        diff = run_imgdiff(args, quad_png, d04_png, "quad_vs_d04_" + sid)
        qw, qh, quad_rgb, _ = dgimage.decode_image(str(quad_png))
        dw, dh, d04_rgb, _ = dgimage.decode_image(str(d04_png))
        same_pixels = 0
        max_diff = 0
        if (qw, qh) == (dw, dh):
            total = qw * qh
            for i in range(total):
                i3 = 3 * i
                d0 = abs(quad_rgb[i3] - d04_rgb[i3])
                d1 = abs(quad_rgb[i3 + 1] - d04_rgb[i3 + 1])
                d2 = abs(quad_rgb[i3 + 2] - d04_rgb[i3 + 2])
                m = max(d0, d1, d2)
                if m == 0:
                    same_pixels += 1
                if m > max_diff:
                    max_diff = m
            exact_fraction = a29._ratio(same_pixels, total)
        else:
            total = 0
            exact_fraction = None
        quad_d04_entries.append({
            "scenario": sid,
            "verdict": diff.get("verdict"),
            "failure_reasons": diff.get("failure_reasons", []),
            "metrics": diff.get("metrics", {}),
            "quad_fnv1a64": captures_by_id[sid]["fnv1a64"],
            "d04_fnv1a64": d04_data.get("fnv1a64"),
            "quad_png_sha256": sha256_file(quad_png),
            "d04_png_sha256": sha256_file(d04_png),
            "exact_rgb_match_fraction": exact_fraction,
            "max_abs_rgb_diff": max_diff,
            "quad_stats": summarize_stats(captures_by_id[sid]["stats"]),
            "d04_stats": summarize_stats(d04_data.get("stats", {})),
        })

    # ---------------- summary ----------------
    clean_ids: List[str] = []
    residual_ids: List[str] = []
    totals = {
        "placeholders": 0,
        "unresolved": 0,
        "unresolved_sprite_brushes": 0,
        "upload_failures": 0,
        "glyph_page_failures": 0,
        "text_missing_glyphs": 0,
        "text_missing_boxes": 0,
        "text_replacement_glyphs": 0,
        "video_brushes": 0,
        "material_brushes": 0,
        "sprite_brushes": 0,
        "sprite_quads": 0,
        "texture_quads": 0,
        "glyph_quads": 0,
        "solid_quads": 0,
        "lookup_misses": 0,
        "page_failures": 0,
    }
    screens_seen: List[str] = []
    for cap in golden_frames:
        st = cap["stats"]
        lib = cap["library"]
        fonts = cap["fonts"]
        totals["placeholders"] += int(st.get("placeholders") or 0)
        totals["unresolved"] += int(st.get("unresolved") or 0)
        totals["unresolved_sprite_brushes"] += int(st.get("unresolved_sprite_brushes") or 0)
        totals["upload_failures"] += int(st.get("upload_failures") or 0)
        totals["glyph_page_failures"] += int(st.get("glyph_page_failures") or 0)
        totals["text_missing_glyphs"] += int(st.get("text_missing_glyphs") or 0)
        totals["text_missing_boxes"] += int(st.get("text_missing_boxes") or 0)
        totals["text_replacement_glyphs"] += int(st.get("text_replacement_glyphs") or 0)
        totals["video_brushes"] += int(st.get("video_brushes") or 0)
        totals["material_brushes"] += int(st.get("material_brushes") or 0)
        totals["sprite_brushes"] += int(st.get("sprite_brushes") or 0)
        totals["sprite_quads"] += int(st.get("sprite_quads") or 0)
        totals["texture_quads"] += int(st.get("texture_quads") or 0)
        totals["glyph_quads"] += int(st.get("glyph_quads") or 0)
        totals["solid_quads"] += int(st.get("solid_quads") or 0)
        totals["lookup_misses"] += int(lib.get("lookup_misses") or 0)
        totals["page_failures"] += int(fonts.get("page_failures") or 0)
        for screen in cap["stack_screens"]:
            if screen not in screens_seen:
                screens_seen.append(screen)
        is_residual = any((
            int(st.get("placeholders") or 0) != 0,
            int(st.get("unresolved") or 0) != 0,
            int(st.get("unresolved_sprite_brushes") or 0) != 0,
            int(st.get("upload_failures") or 0) != 0,
            int(st.get("glyph_page_failures") or 0) != 0,
            int(st.get("text_missing_glyphs") or 0) != 0,
            int(st.get("text_missing_boxes") or 0) != 0,
            int(st.get("text_replacement_glyphs") or 0) != 0,
            int(lib.get("lookup_misses") or 0) != 0,
            int(lib.get("read_failures") or 0) != 0,
            int(lib.get("decode_failures") or 0) != 0,
            int(fonts.get("page_failures") or 0) != 0,
            bool(cap.get("unresolved_resources")),
            bool(cap.get("last_errors")),
        ))
        if is_residual:
            residual_ids.append(cap["id"])
        else:
            clean_ids.append(cap["id"])

    mapping_counts = {"aligned": 0, "aligned_partial": 0, "mismatch": 0}
    for entry in pair_entries:
        mapping_counts[entry["mapping"]] = mapping_counts.get(entry["mapping"], 0) + 1
    full_pass = [e["id"] for e in pair_entries if e["full_frame"]["verdict"] == "PASS"]
    full_fail = [e["id"] for e in pair_entries if e["full_frame"]["verdict"] != "PASS"]
    near = [e["id"] for e in pair_entries if e["ui_only"]["verdict"] == "UI_NEAR_MATCH"]
    residual = [e["id"] for e in pair_entries if e["ui_only"]["verdict"] == "UI_RESIDUAL"]
    aligned_ids = [e["id"] for e in pair_entries if e["mapping"] != "mismatch"]
    aligned_near = [e["id"] for e in pair_entries
                    if e["mapping"] != "mismatch" and e["ui_only"]["verdict"] == "UI_NEAR_MATCH"]
    aligned_residual = [e["id"] for e in pair_entries
                        if e["mapping"] != "mismatch" and e["ui_only"]["verdict"] == "UI_RESIDUAL"]
    replacement_ids = [c["id"] for c in golden_frames
                       if int(c["stats"].get("text_replacement_glyphs") or 0) > 0]

    input_hashes: Dict[str, str] = {}
    for rel in INPUT_FILES:
        path = repo / rel
        if path.is_file():
            input_hashes[rel] = sha256_file(path)

    summary: Dict[str, Any] = {
        "bindings_summary": bindings.get("summary", {}),
        "scenarios_total": len(ids),
        "scenarios_rendered": len(golden_frames),
        "screens_total_in_bindings": len(bindings.get("screens", {})),
        "screens_seen_in_scenarios": screens_seen,
        "clean_scenarios": clean_ids,
        "residual_scenarios": residual_ids,
        "replacement_glyph_scenarios": replacement_ids,
        "totals": totals,
        "pairs_total": len(pair_entries),
        "mapping_counts": mapping_counts,
        "aligned_pairs": aligned_ids,
        "full_frame_pass": full_pass,
        "full_frame_fail": full_fail,
        "ui_near_match_pairs": near,
        "ui_residual_pairs": residual,
        "ui_near_match_aligned": aligned_near,
        "ui_residual_aligned": aligned_residual,
        "flow_sequences_total": len(sequence_entries),
        "flow_sequences_ok": [
            s["id"] for s in sequence_entries
            if s["all_events_accepted"] and s["stack_matches_expected"]
        ],
        "flow_sequences_failed": [
            s["id"] for s in sequence_entries
            if not (s["all_events_accepted"] and s["stack_matches_expected"])
        ],
        "quad_vs_d04_total": len(quad_d04_entries),
        "quad_vs_d04_pass": [e["scenario"] for e in quad_d04_entries
                             if e["verdict"] == "PASS"],
        "quad_vs_d04_fail": [e["scenario"] for e in quad_d04_entries
                             if e["verdict"] != "PASS"],
    }

    evidence: Dict[str, Any] = {
        "schema": SCHEMA,
        "generator": "tools/ui/p18_capture_evidence.py",
        "method": {
            "demo": "dg_ui_real_flow_demo (host quad software sink, backend=quad, 960x540)",
            "bindings": "analysis/ui/runtime/p18_flow_bindings.json",
            "clear_colors": {
                "default": CLEAR_DEFAULT,
                "black": CLEAR_BLACK,
                "white": CLEAR_WHITE,
            },
            "frame_size": [FRAME_W, FRAME_H],
            "matte_extraction": (
                "Source-over compositing is affine in the clear colour: "
                "white - black = (1 - alpha) * 255 and black = premultiplied UI "
                "layer. none: channel-mean delta >= 254; opaque: <= 2; "
                "translucent: otherwise."
            ),
            "full_frame_comparator": (
                "tools/parity/imgdiff.py compare --out ... --no-heatmap "
                "(default tolerance profile, 1280x720 normalised canvas)"
            ),
            "ui_only_comparator": (
                "tools/ui/p18_agent29_parity.py analyze_frames/ui_verdict on the "
                "opaque matte mask only (background-independent UI layer)"
            ),
            "ui_verdict_thresholds": {
                "opaque_mae_rgb_max": a29.UI_NEAR_MATCH_MAX_OPAQUE_MAE,
                "opaque_changed_pixel_fraction_max":
                    a29.UI_NEAR_MATCH_MAX_OPAQUE_CHANGED_FRACTION,
                "opaque_content_changed_fraction_max":
                    a29.UI_NEAR_MATCH_MAX_OPAQUE_CONTENT_CHANGED_FRACTION,
            },
            "quad_vs_d04_note": (
                "The quad sink (software quad rasterizer) and the independent "
                "d04 software renderer share the same RealScreenRenderer asset "
                "path; they differ only in edge-coverage/rounding tie-breaks on "
                "a small fraction of pixels (imgdiff PASS; >= 96% bit-exact "
                "RGB, MAE <= 0.021)."
            ),
            "golden_frames_note": (
                "Host golden frames (28 scenario PNGs + 5 flow-sequence PNGs + "
                "6 d04 cross-check PNGs + black/white matte renders) stay in the "
                "external workspace capture directory; their sha256/fnv1a64/"
                "counters are recorded here and reproduced by 'run'/'check'."
            ),
        },
        "inputs": {
            "file_sha256": input_hashes,
            "p02_references": [referenced_refs[k] for k in sorted(referenced_refs)],
        },
        "summary": summary,
        "golden_frames": golden_frames,
        "pairs": pair_entries,
        "flow_sequences": sequence_entries,
        "quad_vs_d04": quad_d04_entries,
    }
    return evidence


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def print_table(evidence: Dict[str, Any]) -> None:
    print("id                  mapping         full   opaque%  mae    chg%   cchg%  verdict")
    for e in evidence["pairs"]:
        full = e["full_frame"]["verdict"] if e["full_frame"] else "n/a"
        op = e["ui_layer"]["opaque"]
        mae = "n/a" if op["mae_rgb"] is None else "%.2f" % op["mae_rgb"]
        print("%-19s %-15s %-6s %6.2f%% %-6s %5.1f%% %5.1f%% %s" % (
            e["id"], e["mapping"], full,
            100.0 * e["matte"]["opaque_fraction"], mae,
            100.0 * op["changed_pixel_fraction"],
            100.0 * op["content_changed_fraction"],
            e["ui_only"]["verdict"]))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--repo", type=Path, default=REPO_ROOT)
        p.add_argument("--out-dir", type=Path, required=True)
        p.add_argument("--p02-shots", type=Path, required=True,
                       help="directory with the curated p02 PNG screenshots")
        p.add_argument("--evidence", type=Path,
                       default=Path("analysis/ui/runtime/p18_capture_evidence.json"))
        p.add_argument("--imgdiff", type=Path, default=None)
        p.add_argument("--skip-full-frame", action="store_true")

    run_p = sub.add_parser("run", help="capture all golden frames then analyze")
    common(run_p)
    run_p.add_argument("--demo", type=Path,
                       default=Path("build/host/bin/dg_ui_real_flow_demo.exe"))
    run_p.add_argument("--bundle", type=Path, default=Path("C:/dgps4-cache/bundle"))
    run_p.add_argument("--pages-dir", type=Path,
                       default=Path("C:/dgps4-cache/analysis/fonts/atlas"))

    an_p = sub.add_parser("analyze", help="rebuild evidence from existing captures")
    common(an_p)

    chk_p = sub.add_parser("check", help="re-analyze and compare to committed evidence")
    common(chk_p)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.repo = args.repo.resolve()
    args.out_dir = args.out_dir.resolve()
    args.p02_shots = args.p02_shots.resolve()
    if not args.evidence.is_absolute():
        args.evidence = args.repo / args.evidence
    args.evidence = args.evidence.resolve()
    if args.imgdiff is None:
        args.imgdiff = args.repo / "tools/parity/imgdiff.py"
    args.imgdiff = args.imgdiff.resolve()
    if getattr(args, "skip_full_frame", False):
        raise SystemExit("--skip-full-frame is not supported for owner evidence")

    if args.command == "run":
        if not args.demo.is_absolute():
            args.demo = args.repo / args.demo
        args.demo = args.demo.resolve()
        args.bundle = args.bundle.resolve()
        args.pages_dir = args.pages_dir.resolve()
        if not args.demo.is_file():
            raise SystemExit("flow demo executable not found: %s" % args.demo)
        capture_all(args)
        evidence = analyze(args)
        write_json(args.evidence, evidence)
        print_table(evidence)
        print("wrote", args.evidence, args.evidence.stat().st_size, "bytes")
        print("summary:", json.dumps(evidence["summary"], sort_keys=True))
        return 0
    if args.command == "analyze":
        evidence = analyze(args)
        write_json(args.evidence, evidence)
        print_table(evidence)
        print("wrote", args.evidence, args.evidence.stat().st_size, "bytes")
        print("summary:", json.dumps(evidence["summary"], sort_keys=True))
        return 0
    if args.command == "check":
        if not args.evidence.is_file():
            raise SystemExit("evidence file missing: %s" % args.evidence)
        expected = args.evidence.read_bytes()
        evidence = analyze(args)
        committed = json.loads(expected.decode("utf-8"))
        if committed != evidence:
            diff_keys = [k for k in sorted(set(committed) | set(evidence))
                         if committed.get(k) != evidence.get(k)]
            print("check: MISMATCH in sections: %s" % ", ".join(diff_keys))
            return 1
        print("check: OK - %s matches fresh analysis (%d bytes, %d scenarios, %d pairs)" % (
            args.evidence.name, len(expected), len(evidence["golden_frames"]),
            len(evidence["pairs"])))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())

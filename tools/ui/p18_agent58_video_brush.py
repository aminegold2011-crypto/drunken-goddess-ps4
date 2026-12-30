#!/usr/bin/env python3
"""Helper p18/agent-58: real movie/video brush evidence tool.

Re-derives the movie-brush mapping facts from the committed extractions and
original-shipping-data evidence:

  * WB_Title Root/Movie (Image, full-screen, Visible, z 0)
      -> /Game/Bacchus/Movie/Event/M_EventScript.M_EventScript
      -> MP_EventScript -> FileMediaSource'T_PRERENDER_TITLE' (Loop media,
         PlayOnOpen) in ExecuteUbergraph_WB_Title, and
         FileMediaSource'T_PRERENDER_DOOR_OPEN' for Play Movie OpenDoor.
  * WB_Boot Root/AA_logo (Image, full-screen, Collapsed by default, order 1)
      -> /Game/Bacchus/Movie/Logo/MP_Logo_Video_Mat.MP_Logo_Video_Mat
      -> MP_Logo -> GetLocalizedLogoMovie (0x144e488c0) -> LogoMovieEN/JP/SC
         (T_PRERENDER_OP_EN/JP/SC); ExecuteUbergraph_WB_Boot L15
         AA_logo.SetVisibility(3), L45 OpenSourceLatent.

Then (unless --facts-only) it decodes single frames from the original mp4
movies with ffmpeg into raw RGBA8, renders the real WB_Title / WB_Boot layouts
through the host UI flow demo with and without registered video frames (quad
and d04 sinks), checks owner-demo baseline equality, and compares the rendered
PNGs against the p02 original-game captures with tools/parity/imgdiff.py.
The evidence JSON is written to analysis/ui/runtime/ and never contains raw
frames or original media; PNG/RGBA captures remain in --out-dir.

Exit codes: 0 success, 1 verification failure / missing input, 2 usage.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCHEMA = "dg.ui.p18-agent58-video-brush-evidence/1"
FFMPEG_FALLBACK = r"C:\tools\ffmpeg58\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe"
MINGW_FALLBACK = r"C:\mingw64\bin"

TITLE_LAYOUT = "analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Title.json"
BOOT_LAYOUT = "analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_Boot.json"
BYTECODE_LIFT = "analysis/ui/umg_bytecode_lift.json"
BLUEPRINT_BEHAVIOR = "analysis/ui/inputs/p44/ui_blueprint_behavior.json"
UI_FUNCTIONS = "analysis/ui/inputs/p44/ui_functions.json"
VIDEO_INVENTORY = "analysis/video/video_inventory.json"
IMPDIFF_TOOL = "tools/parity/imgdiff.py"

MOVIE_EXPECTATIONS = {
    "T_PRERENDER_TITLE": {
        "category": "Event",
        "relative_path": "Event/T_PRERENDER_TITLE.mp4",
        "sha256": "779cd44b41ca62ec63381e3955d6cfa5fc73f383bae8bc637a38bd6cfac630fc",
        "codec_name": "h264",
        "width": 1920,
        "height": 1080,
        "pix_fmt": "yuv420p",
        "r_frame_rate": "30/1",
        "nb_frames": 113,
        "duration_seconds": 3.766667,
        "audio_codec": "aac",
    },
    "T_PRERENDER_OP_EN": {
        "category": "Logo",
        "relative_path": "Logo/T_PRERENDER_OP_EN.mp4",
        "sha256": "3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423",
        "codec_name": "h264",
        "width": 1920,
        "height": 1080,
        "pix_fmt": "yuv420p",
        "r_frame_rate": "24/1",
        "nb_frames": 973,
        "duration_seconds": 40.541667,
        "audio_codec": "aac",
    },
    "T_PRERENDER_DOOR_OPEN": {
        "category": "Event",
        "relative_path": "Event/T_PRERENDER_DOOR_OPEN.mp4",
        "sha256": "a5c596a9afea5a39257bd16f2add8b0bfb05121419f7ce87eedd17e761d73bcc",
        "codec_name": "h264",
        "width": 1920,
        "height": 1080,
        "pix_fmt": "yuv420p",
        "r_frame_rate": "30/1",
        "nb_frames": 90,
        "duration_seconds": 3.0,
        "audio_codec": "aac",
    },
}

EXE_FUNCTION_EXPECTATIONS = {
    "BeginLogoMovie": "0x144e48530",
    "GetLocalizedLogoMovie": "0x144e488c0",
    "HandleLogoMovieEndReached": "0x144e48af0",
}

LIMITATIONS = [
    "HOST-VERIFIED only: PS4 console is PENDING (no Orbis MediaPlayer / H.264 / AAC decode run on hardware).",
    "The host register_video_frame() API takes one static decoded RGBA8 frame per render; it does not implement MediaPlayer OpenSourceLatent timing, looping, seeking, pause, playback clock or audio (movies carry AAC-LC 48 kHz stereo).",
    "Frames are decoded on the host with ffmpeg (swscale yuv420p -> rgba8) as a proxy for the Orbis hardware decoder / UE MediaPlayer output; colour-matrix and gamma handling are not proven identical.",
    "The movie brush material graphs (M_EventScript, MP_Logo_Video_Mat) are not executed; the decoded frame is sampled directly as a full-slot quad with the brush tint/opacity applied by draw_brush.",
    "WB_Boot Root/Fam (MaterialInstanceConstant MI_Boot_Fam_ChromaKey / MediaPlayer MP_Boot_Fam) is still counted as material_brushes and skipped; it is outside this helper slice.",
    "The p02 reference frame indices (T_PRERENDER_TITLE frames 30 and 44, T_PRENDER_OP_EN frame 864) were selected by an offline MAE sweep, not by a recovered playback clock; they show the real movie pixels reduce residual vs p02 but are not exact playback timestamps.",
    "WB_Title title_default has has_save=false (owner scenario wiring), while p02 139_title_after_save_b.png shows Continue enabled; that UI-state difference remains part of the residual.",
    "T_PRERENDER_DOOR_OPEN is extracted and inventory-verified here but no p02 capture of the door-open transition is paired, so it is not rendered in this pass.",
    "WB_Boot Root/SkipButton (WB_Common_SkipButton_C) renders 4 glyphs in the host 'en' run; the p02 005 logo splash shows an English 'Skip' label. Skip-button localisation is outside this movie-brush slice.",
]


class ToolError(RuntimeError):
    pass


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def find_widget(layout, path):
    for w in layout.get("widgets", []):
        if w.get("path") == path:
            return w
    return None


def find_asset_ref(layout, name):
    for a in layout.get("asset_refs", []):
        if a.get("name") == name:
            return a
    return None


def lift_ref(pc, idx):
    text = pc[idx] if 0 <= idx < len(pc) else ""
    label = None
    if idx + 1 < len(pc):
        m = re.match(r"^(L\d+):$", pc[idx + 1].strip())
        if m:
            label = m.group(1)
    if label is None and idx - 1 >= 0:
        m = re.match(r"^(L\d+):$", pc[idx - 1].strip())
        if m:
            label = m.group(1)
    return {"index": idx, "label": label, "text": text}


def find_lift_function(lift, package, name):
    pkg = lift.get("packages", {}).get(package, {})
    for fn in pkg.get("functions", []):
        if fn.get("name") == name:
            return fn
    return None


def find_pc_line(pc, needle, start=0):
    for i in range(start, len(pc)):
        if needle in pc[i]:
            return i
    return -1


def walk_ui_functions(obj, wanted, found):
    if isinstance(obj, dict):
        name = obj.get("name")
        if name in wanted and "analyzed_va" in obj and name not in found:
            found[name] = obj
        for v in obj.values():
            walk_ui_functions(v, wanted, found)
    elif isinstance(obj, list):
        for v in obj:
            walk_ui_functions(v, wanted, found)


def check(errors, cond, message):
    if not cond:
        errors.append(message)
    return bool(cond)


def build_mapping_facts(repo):
    """Re-derive the movie-brush facts from committed extractions."""
    errors = []
    facts = {}

    # ---------------- WB_Title ----------------
    title_layout = load_json(repo / TITLE_LAYOUT)
    movie = find_widget(title_layout, "Root/Movie") or {}
    slot = movie.get("slot") or {}
    ld = slot.get("layout_data") or {}
    brush = (movie.get("properties") or {}).get("Brush") or {}
    ro = brush.get("ResourceObject") or {}
    anchors = ld.get("anchors") or {}
    offsets = ld.get("offsets") or {}
    check(errors, movie.get("class") == "Image", "WB_Title Root/Movie class is Image")
    check(errors, movie.get("visibility") == "ESlateVisibility::Visible",
          "WB_Title Root/Movie visibility is Visible")
    check(errors, anchors.get("min") == {"x": 0.0, "y": 0.0} and
          anchors.get("max") == {"x": 1.0, "y": 1.0},
          "WB_Title Root/Movie anchors span 0..1")
    check(errors, all(float(offsets.get(k, 1.0)) == 0.0
                      for k in ("left", "top", "right", "bottom")),
          "WB_Title Root/Movie offsets are zero")
    check(errors, slot.get("z_order") == 0, "WB_Title Root/Movie z_order is 0")
    check(errors, float(movie.get("render_opacity", 0.0)) == 1.0,
          "WB_Title Root/Movie render_opacity is 1.0")
    check(errors, brush.get("ImageType") == "ESlateBrushImageType::FullColor",
          "WB_Title Root/Movie brush is FullColor")
    check(errors, brush.get("ImageSize") == {"x": 1920.0, "y": 1080.0},
          "WB_Title Root/Movie brush ImageSize is 1920x1080")
    check(errors, ro.get("name") == "M_EventScript" and ro.get("class") == "Material" and
          ro.get("path") == "/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript",
          "WB_Title Root/Movie brush resource is Material M_EventScript")

    mp = find_asset_ref(title_layout, "MP_EventScript") or {}
    check(errors, mp.get("class") == "MediaPlayer" and
          mp.get("path") == "/Game/Bacchus/Movie/Event/MP_EventScript.MP_EventScript",
          "WB_Title asset_ref MP_EventScript is MediaPlayer /Game/Bacchus/Movie/Event/MP_EventScript")
    check(errors, "default:Default__WB_Title_C.MediaPlayer" in (mp.get("referenced_by") or []),
          "WB_Title MP_EventScript referenced by default MediaPlayer")
    m_eventscript_ref = find_asset_ref(title_layout, "M_EventScript") or {}
    check(errors, "widget:Root/Movie.Brush.ResourceObject" in
          (m_eventscript_ref.get("referenced_by") or []),
          "WB_Title M_EventScript referenced by Root/Movie brush")

    title_behavior = (load_json(repo / BLUEPRINT_BEHAVIOR).get("packages", {}).get("WB_Title") or {})
    title_fn_names = [f.get("name") for f in title_behavior.get("functions", [])]
    title_call_tags = title_behavior.get("call_tags") or []
    check(errors, "OpenSourceLatent" in title_call_tags,
          "WB_Title ui_blueprint_behavior call_tags includes OpenSourceLatent")
    check(errors, "Play Movie OpenDoor" in title_fn_names,
          "WB_Title ui_blueprint_behavior has function 'Play Movie OpenDoor'")

    lift = load_json(repo / BYTECODE_LIFT)
    title_uber = find_lift_function(lift, "WB_Title", "ExecuteUbergraph_WB_Title") or {}
    title_pc = title_uber.get("pseudocode") or []
    title_opens = []
    for idx, line in enumerate(title_pc):
        if "OpenSourceLatent(" not in line:
            continue
        m = re.search(r"FileMediaSource'([^']+)'", line)
        source = m.group(1) if m else None
        play_on_open = None
        loop = None
        for j in range(idx - 1, max(-1, idx - 24), -1):
            pm = re.search(r"\.PlayOnOpen\s*=\s*(\d+)", title_pc[j])
            if pm and play_on_open is None:
                play_on_open = {"value": int(pm.group(1)), **lift_ref(title_pc, j)}
            lm = re.search(r"\.Loop\s*=\s*(\d+)", title_pc[j])
            if lm and loop is None:
                loop = {"value": int(lm.group(1)), **lift_ref(title_pc, j)}
        title_opens.append({
            "function": "ExecuteUbergraph_WB_Title",
            "media_source": source,
            "open_source_latent": lift_ref(title_pc, idx),
            "play_on_open": play_on_open,
            "loop": loop,
        })
    check(errors, len(title_opens) == 2, "WB_Title ExecuteUbergraph has 2 OpenSourceLatent calls")
    title_sources = {o["media_source"]: o for o in title_opens}
    title_open = title_sources.get("T_PRERENDER_TITLE") or {}
    check(errors, bool(title_open), "WB_Title opens FileMediaSource'T_PRERENDER_TITLE'")
    check(errors, (title_open.get("play_on_open") or {}).get("value") == 1,
          "WB_Title T_PRERENDER_TITLE PlayOnOpen=1")
    check(errors, (title_open.get("loop") or {}).get("value") == 1,
          "WB_Title T_PRERENDER_TITLE Loop=1")
    door_open = title_sources.get("T_PRERENDER_DOOR_OPEN") or {}
    check(errors, bool(door_open), "WB_Title opens FileMediaSource'T_PRERENDER_DOOR_OPEN'")
    check(errors, (door_open.get("play_on_open") or {}).get("value") == 1,
          "WB_Title T_PRERENDER_DOOR_OPEN PlayOnOpen=1")
    check(errors, (door_open.get("loop") or {}).get("value") == 2,
          "WB_Title T_PRERENDER_DOOR_OPEN raw Loop=2")

    facts["wb_title"] = {
        "layout_file": TITLE_LAYOUT,
        "widget": "Root/Movie",
        "widget_class": movie.get("class"),
        "visibility": movie.get("visibility"),
        "render_opacity": movie.get("render_opacity"),
        "anchors": anchors,
        "offsets": offsets,
        "z_order": slot.get("z_order"),
        "brush_image_type": brush.get("ImageType"),
        "brush_image_size": brush.get("ImageSize"),
        "movie_material": {
            "name": ro.get("name"), "class": ro.get("class"), "path": ro.get("path"),
            "referenced_by": m_eventscript_ref.get("referenced_by"),
        },
        "media_player": {
            "name": mp.get("name"), "class": mp.get("class"), "path": mp.get("path"),
            "referenced_by": mp.get("referenced_by"),
        },
        "renderer_asset_key": (ro.get("name") or "").lower(),
        "bytecode_opens": title_opens,
        "blueprint_behavior": {
            "call_tags_include": [t for t in ("OpenSourceLatent", "Play Movie OpenDoor",
                                              "SetVisibility") if t in title_call_tags],
            "functions": [n for n in ("ExecuteUbergraph_WB_Title", "Play Movie OpenDoor")
                          if n in title_fn_names],
        },
    }

    # ---------------- WB_Boot ----------------
    boot_layout = load_json(repo / BOOT_LAYOUT)
    aa = find_widget(boot_layout, "Root/AA_logo") or {}
    aa_slot = aa.get("slot") or {}
    aa_ld = aa_slot.get("layout_data") or {}
    aa_brush = (aa.get("properties") or {}).get("Brush") or {}
    aa_ro = aa_brush.get("ResourceObject") or {}
    aa_anchors = aa_ld.get("anchors") or {}
    aa_offsets = aa_ld.get("offsets") or {}
    check(errors, aa.get("class") == "Image", "WB_Boot Root/AA_logo class is Image")
    check(errors, aa.get("visibility") == "ESlateVisibility::Collapsed",
          "WB_Boot Root/AA_logo default visibility is Collapsed")
    check(errors, aa_anchors.get("min") == {"x": 0.0, "y": 0.0} and
          aa_anchors.get("max") == {"x": 1.0, "y": 1.0},
          "WB_Boot Root/AA_logo anchors span 0..1")
    check(errors, all(float(aa_offsets.get(k, 1.0)) == 0.0
                      for k in ("left", "top", "right", "bottom")),
          "WB_Boot Root/AA_logo offsets are zero")
    check(errors, aa_slot.get("order") == 1, "WB_Boot Root/AA_logo slot order is 1")
    check(errors, aa_slot.get("z_order") == 0, "WB_Boot Root/AA_logo z_order is 0")
    check(errors, aa_brush.get("ImageType") == "ESlateBrushImageType::FullColor",
          "WB_Boot Root/AA_logo brush is FullColor")
    check(errors, aa_brush.get("ImageSize") == {"x": 1920.0, "y": 1080.0},
          "WB_Boot Root/AA_logo brush ImageSize is 1920x1080")
    check(errors, aa_ro.get("name") == "MP_Logo_Video_Mat" and aa_ro.get("class") == "Material" and
          aa_ro.get("path") == "/Game/Bacchus/Movie/Logo/MP_Logo_Video_Mat.MP_Logo_Video_Mat",
          "WB_Boot Root/AA_logo brush resource is Material MP_Logo_Video_Mat")

    boot_refs = {}
    for name, cls, path, ref_by in (
        ("MP_Logo", "MediaPlayer", "/Game/Bacchus/Movie/Logo/MP_Logo.MP_Logo",
         "default:Default__WB_Boot_C.MediaPlayer"),
        ("MP_Logo_Video_Mat", "Material",
         "/Game/Bacchus/Movie/Logo/MP_Logo_Video_Mat.MP_Logo_Video_Mat",
         "widget:Root/AA_logo.Brush.ResourceObject"),
        ("T_PRERENDER_OP_EN", "FileMediaSource",
         "/Game/Bacchus/Movie/Logo/T_PRERENDER_OP_EN.T_PRERENDER_OP_EN",
         "default:Default__WB_Boot_C.LogoMovieEN"),
        ("T_PRERENDER_OP_JP", "FileMediaSource",
         "/Game/Bacchus/Movie/Logo/T_PRERENDER_OP_JP.T_PRERENDER_OP_JP",
         "default:Default__WB_Boot_C.LogoMovieJP"),
        ("T_PRERENDER_OP_SC", "FileMediaSource",
         "/Game/Bacchus/Movie/Logo/T_PRERENDER_OP_SC.T_PRERENDER_OP_SC",
         "default:Default__WB_Boot_C.LogoMovieSC"),
        ("MP_Boot_Fam", "MediaPlayer", "/Game/Bacchus/Art/UI/Boot/MP_Boot_Fam.MP_Boot_Fam",
         "default:Default__WB_Boot_C.FamMediaPlayer"),
        ("MI_Boot_Fam_ChromaKey", "MaterialInstanceConstant",
         "/Game/Bacchus/Art/UI/Boot/MI_Boot_Fam_ChromaKey.MI_Boot_Fam_ChromaKey",
         "widget:Root/Fam.Brush.ResourceObject"),
    ):
        ref = find_asset_ref(boot_layout, name) or {}
        check(errors, ref.get("class") == cls and ref.get("path") == path and
              ref_by in (ref.get("referenced_by") or []),
              "WB_Boot asset_ref %s is %s %s (%s)" % (name, cls, path, ref_by))
        boot_refs[name] = {
            "class": ref.get("class"), "path": ref.get("path"),
            "referenced_by": ref.get("referenced_by"),
        }

    boot_behavior = (load_json(repo / BLUEPRINT_BEHAVIOR).get("packages", {}).get("WB_Boot") or {})
    boot_call_tags = boot_behavior.get("call_tags") or []
    boot_fn_names = [f.get("name") for f in boot_behavior.get("functions", [])]
    for tag in ("BeginLogoMovie", "GetLocalizedLogoMovie", "OpenSourceLatent",
                "Play LogoMovie", "SetVisibility"):
        check(errors, tag in boot_call_tags,
              "WB_Boot ui_blueprint_behavior call_tags includes %s" % tag)
    for fn in ("Play LogoMovie", "OnLogoMovieFinished", "ExecuteUbergraph_WB_Boot"):
        check(errors, fn in boot_fn_names,
              "WB_Boot ui_blueprint_behavior has function %s" % fn)

    boot_uber = find_lift_function(lift, "WB_Boot", "ExecuteUbergraph_WB_Boot") or {}
    boot_pc = boot_uber.get("pseudocode") or []

    def boot_line(needle):
        idx = find_pc_line(boot_pc, needle)
        return lift_ref(boot_pc, idx) if idx >= 0 else None

    aa_vis = boot_line("AA_logo.SetVisibility(3)")
    begin_logo = boot_line("BeginLogoMovie(MediaPlayer)")
    localized = boot_line("GetLocalizedLogoMovie()")
    boot_open_idx = find_pc_line(boot_pc, "OpenSourceLatent(")
    boot_open = lift_ref(boot_pc, boot_open_idx) if boot_open_idx >= 0 else None
    boot_play_on_open = None
    boot_loop = None
    if boot_open_idx >= 0:
        for j in range(boot_open_idx - 1, max(-1, boot_open_idx - 24), -1):
            pm = re.search(r"\.PlayOnOpen\s*=\s*(\d+)", boot_pc[j])
            if pm and boot_play_on_open is None:
                boot_play_on_open = {"value": int(pm.group(1)), **lift_ref(boot_pc, j)}
            lm = re.search(r"\.Loop\s*=\s*(\d+)", boot_pc[j])
            if lm and boot_loop is None:
                boot_loop = {"value": int(lm.group(1)), **lift_ref(boot_pc, j)}
    check(errors, aa_vis is not None, "WB_Boot ExecuteUbergraph has AA_logo.SetVisibility(3)")
    check(errors, begin_logo is not None, "WB_Boot ExecuteUbergraph calls BeginLogoMovie")
    check(errors, localized is not None, "WB_Boot ExecuteUbergraph calls GetLocalizedLogoMovie")
    check(errors, boot_open is not None and
          "CallFunc_GetLocalizedLogoMovie_ReturnValue" in (boot_open or {}).get("text", ""),
          "WB_Boot OpenSourceLatent uses GetLocalizedLogoMovie return value")
    check(errors, (boot_play_on_open or {}).get("value") == 0,
          "WB_Boot OpenSourceLatent PlayOnOpen=0")
    check(errors, (boot_loop or {}).get("value") == 0, "WB_Boot OpenSourceLatent Loop=0")

    facts["wb_boot"] = {
        "layout_file": BOOT_LAYOUT,
        "widget": "Root/AA_logo",
        "widget_class": aa.get("class"),
        "default_visibility": aa.get("visibility"),
        "slot_order": aa_slot.get("order"),
        "slot_z_order": aa_slot.get("z_order"),
        "anchors": aa_anchors,
        "offsets": aa_offsets,
        "brush_image_type": aa_brush.get("ImageType"),
        "brush_image_size": aa_brush.get("ImageSize"),
        "movie_material": {
            "name": aa_ro.get("name"), "class": aa_ro.get("class"), "path": aa_ro.get("path"),
        },
        "renderer_asset_key": (aa_ro.get("name") or "").lower(),
        "asset_refs": boot_refs,
        "bytecode": {
            "function": "ExecuteUbergraph_WB_Boot",
            "aa_logo_set_visibility_3": aa_vis,
            "begin_logo_movie": begin_logo,
            "get_localized_logo_movie": localized,
            "open_source_latent": boot_open,
            "play_on_open": boot_play_on_open,
            "loop": boot_loop,
        },
        "blueprint_behavior": {
            "call_tags_include": [t for t in ("BeginLogoMovie", "GetLocalizedLogoMovie",
                                              "OpenSourceLatent", "Play LogoMovie",
                                              "SetVisibility") if t in boot_call_tags],
            "functions": [n for n in ("ExecuteUbergraph_WB_Boot", "Play LogoMovie",
                                      "OnLogoMovieFinished") if n in boot_fn_names],
        },
        "localized_logo_note": (
            "Confirmed: three FileMediaSource defaults LogoMovieEN/JP/SC point at "
            "T_PRERENDER_OP_EN/JP/SC; GetLocalizedLogoMovie (0x144e488c0) is resolved in the "
            "shipping exe with zh-Hans/zh-CN/zh-SG strings. The exact branch mapping for every "
            "locale is not claimed here; the host 'en' run pairs the LogoMovieEN default with "
            "T_PRERENDER_OP_EN."),
    }

    # ---------------- resolved exe UI functions ----------------
    ui_functions = load_json(repo / UI_FUNCTIONS)
    found = {}
    walk_ui_functions(ui_functions, set(EXE_FUNCTION_EXPECTATIONS), found)
    fn_facts = {}
    for name, expected_va in EXE_FUNCTION_EXPECTATIONS.items():
        rec = found.get(name)
        check(errors, rec is not None, "ui_functions.json has %s" % name)
        if rec is None:
            continue
        va = rec.get("analyzed_va")
        check(errors, va == expected_va, "%s analyzed_va %s == %s" % (name, va, expected_va))
        summary = rec.get("summary") or {}
        fn_facts[name] = {
            "analyzed_va": va,
            "impl_va": rec.get("impl_va"),
            "analyzed_via": rec.get("analyzed_via"),
            "instruction_count": summary.get("instruction_count"),
            "analyzed_size": rec.get("analyzed_size"),
            "strings": summary.get("strings"),
            "string_encodings": summary.get("string_encodings"),
            "named_calls": summary.get("named_calls"),
            "direct_call_targets": len(summary.get("direct_call_targets") or []),
        }
    facts["resolved_exe_functions"] = fn_facts

    # ---------------- movie inventory ----------------
    inventory = load_json(repo / VIDEO_INVENTORY)
    inv_summary = inventory.get("summary") or {}
    check(errors, inv_summary.get("movie_count") == 85,
          "video_inventory movie_count == 85")
    check(errors, inv_summary.get("total_bytes") == 484012981,
          "video_inventory total_bytes == 484012981")
    check(errors, inv_summary.get("total_video_frames") == 8811,
          "video_inventory total_video_frames == 8811")
    inv_by_name = {m.get("name"): m for m in inventory.get("movies", [])}
    movie_facts = {}
    for name, exp in MOVIE_EXPECTATIONS.items():
        m = inv_by_name.get(name)
        check(errors, m is not None, "video_inventory has %s" % name)
        if m is None:
            continue
        v = m.get("video") or {}
        a = m.get("audio") or {}
        check(errors, m.get("sha256") == exp["sha256"],
              "%s sha256 matches expected" % name)
        check(errors, m.get("category") == exp["category"] and
              m.get("relative_path") == exp["relative_path"],
              "%s relative path %s" % (name, exp["relative_path"]))
        check(errors, v.get("codec_name") == exp["codec_name"] and
              v.get("width") == exp["width"] and v.get("height") == exp["height"] and
              v.get("pix_fmt") == exp["pix_fmt"],
              "%s video codec/dims/pix_fmt" % name)
        check(errors, v.get("r_frame_rate") == exp["r_frame_rate"] and
              v.get("nb_frames") == exp["nb_frames"],
              "%s frame rate / nb_frames" % name)
        check(errors, abs(float(v.get("duration_seconds", 0.0)) -
                          exp["duration_seconds"]) < 1e-6,
              "%s duration" % name)
        check(errors, a.get("codec_name") == exp["audio_codec"],
              "%s audio codec aac" % name)
        movie_facts[name] = {
            "category": m.get("category"),
            "relative_path": m.get("relative_path"),
            "sha256": m.get("sha256"),
            "data_size": m.get("data_size"),
            "pak_path_relative_to_mount": m.get("pak_path_relative_to_mount"),
            "movie_package_path": m.get("movie_package_path"),
            "video": {k: v.get(k) for k in ("codec_name", "profile", "width", "height",
                                            "pix_fmt", "bit_depth", "r_frame_rate",
                                            "nb_frames", "duration_seconds",
                                            "bit_rate_bps")},
            "audio": {k: a.get(k) for k in ("present", "codec_name", "profile",
                                            "sample_rate_hz", "channels",
                                            "duration_seconds")},
            "companion_asset": {
                k: (m.get("companion_asset") or {}).get(k)
                for k in ("file", "package_path", "media_path_string",
                          "name_matches_file_stem")
            },
            "referenced_by": m.get("referenced_by"),
            "association_system": (m.get("association") or {}).get("system"),
            "ps4_playback_action": (m.get("ps4_playback") or {}).get("action"),
        }
    facts["video_inventory"] = {
        "source": VIDEO_INVENTORY,
        "summary": {k: inv_summary.get(k) for k in ("movie_count", "total_bytes",
                                                   "total_video_frames")},
        "movies": movie_facts,
    }

    if errors:
        raise ToolError("committed mapping fact verification failed:\n  - " +
                        "\n  - ".join(errors))
    return facts


def resolve_ffmpeg(explicit, repo):
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    env = os.environ.get("DG_FFMPEG")
    if env:
        candidates.append(Path(env))
    candidates.append(Path(FFMPEG_FALLBACK))
    on_path = shutil.which("ffmpeg")
    if on_path:
        candidates.append(Path(on_path))
    for c in candidates:
        if c.is_file():
            return c.resolve()
    raise ToolError("ffmpeg not found; pass --ffmpeg <path> or set DG_FFMPEG "
                    "(tried: %s)" % ", ".join(str(c) for c in candidates))


def toolchain_info(ffmpeg):
    info = {"python": platform.python_version()}
    for pkg in ("Pillow", "numpy"):
        try:
            info[pkg.lower()] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            info[pkg.lower()] = None
    try:
        proc = subprocess.run([str(ffmpeg), "-version"], capture_output=True, text=True,
                              timeout=30)
        first = (proc.stdout or "").splitlines()[0] if proc.stdout else ""
        info["ffmpeg"] = {"version_line": first.strip(), "sha256": sha256_file(ffmpeg)}
    except Exception as exc:  # noqa: BLE001
        raise ToolError("failed to query ffmpeg version: %s" % exc)
    return info


def runtime_env():
    env = os.environ.copy()
    if os.path.isdir(MINGW_FALLBACK):
        path = env.get("PATH", "")
        if MINGW_FALLBACK.lower() not in path.lower():
            env["PATH"] = MINGW_FALLBACK + os.pathsep + path
    return env


def extract_frame(ffmpeg, movie_path, frame, width, height, out_path, env):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    vf = "select=eq(n\\,%d)" % frame
    cmd = [str(ffmpeg), "-y", "-v", "error", "-i", str(movie_path), "-vf", vf,
           "-an", "-frames:v", "1", "-pix_fmt", "rgba", "-f", "rawvideo", str(out_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=300)
    if proc.returncode != 0:
        raise ToolError("ffmpeg extract failed for %s frame %d: %s" %
                        (movie_path, frame, proc.stderr.strip()[-800:]))
    expected = width * height * 4
    size = out_path.stat().st_size if out_path.exists() else -1
    if size != expected:
        raise ToolError("extracted frame %s is %d bytes, expected %d (%dx%d RGBA8)" %
                        (out_path, size, expected, width, height))
    return sha256_file(out_path)


def run_demo(exe, scenario, backend, width, height, repo, pack_dir, pages_dir,
             png_path, json_path, frame_args, override_args, env, video_size=None):
    png_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(exe), "--scenario", scenario, "--repo", str(repo),
           "--pack-dir", str(pack_dir), "--pages-dir", str(pages_dir),
           "--width", str(width), "--height", str(height), "--backend", backend,
           "--out", str(png_path), "--json", str(json_path)]
    if video_size is not None:
        cmd += ["--video-size", "%dx%d" % video_size]
    for a in frame_args:
        cmd += ["--video-frame", a]
    for a in override_args:
        cmd += ["--node-visibility", a]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=600)
    if proc.returncode != 0:
        raise ToolError("demo failed (%s, exit %d):\n%s\n%s" %
                        (exe.name, proc.returncode, proc.stdout[-1500:],
                         proc.stderr[-1500:]))
    if not png_path.is_file() or not json_path.is_file():
        raise ToolError("demo did not produce %s / %s" % (png_path, json_path))
    return load_json(json_path)


STAT_KEYS = (
    "visited", "texture_quads", "solid_quads", "glyph_quads", "shadow_glyph_quads",
    "text_blocks", "focus_outlines", "placeholders", "unresolved", "video_brushes",
    "video_quads", "material_brushes", "sprite_brushes", "sprite_quads",
    "unresolved_sprite_brushes", "upload_failures",
    "glyph_page_failures", "glyph_quads_skipped", "text_missing_glyphs",
    "transformed_nodes", "transformed_quads",
)


def summarize_render(spec, raw, png_path, is_helper):
    st = raw.get("stats") or {}
    stats = {k: st[k] for k in STAT_KEYS if k in st}
    out = {
        "runner": "dg_ui_p18_agent58_video_demo" if is_helper else "dg_ui_real_flow_demo",
        "scenario": raw.get("scenario"),
        "language": raw.get("language"),
        "viewport": raw.get("viewport"),
        "backend": raw.get("backend"),
        "focus_path": raw.get("focus_path"),
        "draw_calls": raw.get("draw_calls"),
        "live_textures": raw.get("live_textures"),
        "fnv1a64": raw.get("fnv1a64"),
        "png": "renders/%s" % png_path.name,
        "png_sha256": sha256_file(png_path),
        "stack_screens": raw.get("stack_screens"),
        "stats": stats,
        "texture_paths_used": raw.get("texture_paths_used", []),
        "unresolved_resources": raw.get("unresolved_resources", []),
        "video_brush_resources": raw.get("video_brush_resources", []),
        "material_brush_resources": raw.get("material_brush_resources", []),
        "sprite_brush_resources": raw.get("sprite_brush_resources", []),
        "library": raw.get("library", {}),
        "fonts": raw.get("fonts", {}),
    }
    if is_helper:
        out["video_frames_registered"] = [
            {"key": f.get("key"), "width": f.get("width"), "height": f.get("height"),
             "rgba_bytes": f.get("rgba_bytes")}
            for f in raw.get("video_frames", [])
        ]
        out["node_visibility_overrides"] = raw.get("node_visibility_overrides", [])
        out["video_frames_used"] = raw.get("video_frames_used", [])
    else:
        out["video_frames_registered"] = []
        out["node_visibility_overrides"] = []
        out["video_frames_used"] = None
    return out


def compare_imgdiff(repo, report_path, ref_path, cand_path):
    report_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(repo / IMPDIFF_TOOL), "compare", str(ref_path),
           str(cand_path), "--no-heatmap", "--report", str(report_path)]
    proc = subprocess.run(cmd, cwd=str(repo), capture_output=True, text=True, timeout=300)
    if not report_path.is_file():
        raise ToolError("imgdiff did not write %s (exit %d):\n%s\n%s" %
                        (report_path, proc.returncode, proc.stdout[-1000:],
                         proc.stderr[-1000:]))
    if proc.returncode not in (0, 1):
        raise ToolError("imgdiff failed (exit %d): %s" %
                        (proc.returncode, proc.stderr.strip()[-800:]))
    report = load_json(report_path)
    m = report.get("metrics") or {}
    metric_keys = ("changed_pixel_fraction", "edge_cand_mean", "edge_ratio",
                   "edge_ref_mean", "failing_tile_fraction", "failing_tiles",
                   "hard_fail_tiles", "mae_rgb", "max_abs_diff", "psnr_db",
                   "ssim_luma", "ssim_luma_min", "ssim_luma_p01", "ssim_luma_p05",
                   "tile_grid")
    metrics = {k: m[k] for k in metric_keys if k in m}
    if "tile_reason_counts" in m:
        metrics["tile_reason_counts"] = m["tile_reason_counts"]
    inputs = report.get("inputs") or {}
    norm = report.get("normalization") or {}
    return {
        "verdict": report.get("verdict"),
        "failure_reasons": report.get("failure_reasons", []),
        "profile": report.get("profile"),
        "imgdiff_exit_code": proc.returncode,
        "reference_sha256": (inputs.get("reference") or {}).get("sha256"),
        "candidate_sha256": (inputs.get("candidate") or {}).get("sha256"),
        "reference_size": [(inputs.get("reference") or {}).get("width"),
                           (inputs.get("reference") or {}).get("height")],
        "candidate_size": [(inputs.get("candidate") or {}).get("width"),
                           (inputs.get("candidate") or {}).get("height")],
        "normalization": {k: norm.get(k) for k in ("analysis_width", "analysis_height",
                                                     "analysis_tile_size",
                                                     "aspect_mismatch")},
        "metrics": metrics,
    }


def metric_pair(cmp_base, cmp_video):
    out = {}
    for key in ("mae_rgb", "ssim_luma", "changed_pixel_fraction", "failing_tile_fraction"):
        b = (cmp_base.get("metrics") or {}).get(key)
        v = (cmp_video.get("metrics") or {}).get(key)
        if isinstance(b, (int, float)) and isinstance(v, (int, float)):
            out[key] = {"baseline": b, "with_video": v, "delta": round(v - b, 6)}
    return out


def run_full(args, repo, out_dir, facts):
    errors = []
    ffmpeg = resolve_ffmpeg(args.ffmpeg, repo)
    env = runtime_env()
    demo = args.bin_dir / "dg_ui_p18_agent58_video_demo.exe"
    owner = args.bin_dir / "dg_ui_real_flow_demo.exe"
    for exe, label in ((demo, "helper demo"), (owner, "owner demo")):
        if not exe.is_file():
            raise ToolError("%s binary not found: %s (build with: cmake -S src/ui -B "
                            "build/ui-host -G Ninja -DCMAKE_BUILD_TYPE=Release "
                            "-DCMAKE_CXX_COMPILER=g++ && cmake --build build/ui-host)"
                            % (label, exe))
    if not (repo / IMPDIFF_TOOL).is_file():
        raise ToolError("missing %s" % IMPDIFF_TOOL)
    video_dir = args.video_dir
    for name in ("T_PRERENDER_TITLE", "T_PRERENDER_OP_EN"):
        rel = facts["video_inventory"]["movies"][name]["relative_path"]
        if not (video_dir / rel).is_file():
            raise ToolError("movie not found: %s (run: python tools/video/extract_video.py "
                            "--out %s)" % (video_dir / rel, video_dir))

    # ---- 1. Extract real frames from the original movies ----
    frame_plan = [
        {"name": "title_f030", "movie": "T_PRERENDER_TITLE", "frame": 30,
         "asset_key": "M_EventScript"},
        {"name": "title_f044", "movie": "T_PRERENDER_TITLE", "frame": 44,
         "asset_key": "M_EventScript"},
        {"name": "op_en_f864", "movie": "T_PRERENDER_OP_EN", "frame": 864,
         "asset_key": "MP_Logo_Video_Mat"},
    ]
    frames = {}
    frame_paths = {}
    for fp in frame_plan:
        mf = facts["video_inventory"]["movies"][fp["movie"]]
        movie_path = video_dir / mf["relative_path"]
        movie_sha = sha256_file(movie_path)
        if movie_sha != mf["sha256"]:
            raise ToolError("%s sha256 %s != inventory %s" %
                            (movie_path, movie_sha, mf["sha256"]))
        width = mf["video"]["width"]
        height = mf["video"]["height"]
        if not (0 <= fp["frame"] < mf["video"]["nb_frames"]):
            raise ToolError("%s frame %d out of range (nb_frames=%d)" %
                            (fp["movie"], fp["frame"], mf["video"]["nb_frames"]))
        out_rel = "frames/%s_f%03d_%dx%d.rgba" % (fp["movie"], fp["frame"], width, height)
        out_path = out_dir / out_rel
        raw_sha = extract_frame(ffmpeg, movie_path, fp["frame"], width, height, out_path, env)
        frame_paths[fp["name"]] = out_path
        frames[fp["name"]] = {
            "asset_key": fp["asset_key"],
            "movie": fp["movie"],
            "movie_relative_path": mf["relative_path"],
            "inventory_sha256": mf["sha256"],
            "extracted_movie_sha256": movie_sha,
            "frame": fp["frame"],
            "width": width,
            "height": height,
            "rgba_bytes": out_path.stat().st_size,
            "rgba_sha256": raw_sha,
            "file": out_rel,
        }
    print("extracted %d real movie frames" % len(frames))

    # ---- 2. Render baseline / video-frame scenes (quad + d04) ----
    render_plan = [
        {"name": "title_default_base", "exe": "helper", "scenario": "title_default",
         "backend": "quad", "frames": [], "overrides": []},
        {"name": "title_default_owner_base", "exe": "owner", "scenario": "title_default",
         "backend": "quad", "frames": [], "overrides": []},
        {"name": "title_default_frame030", "exe": "helper", "scenario": "title_default",
         "backend": "quad", "frames": [("M_EventScript", "title_f030")], "overrides": []},
        {"name": "title_default_frame044", "exe": "helper", "scenario": "title_default",
         "backend": "quad", "frames": [("M_EventScript", "title_f044")], "overrides": []},
        {"name": "title_default_frame030_d04", "exe": "helper", "scenario": "title_default",
         "backend": "d04", "frames": [("M_EventScript", "title_f030")], "overrides": []},
        {"name": "boot_base", "exe": "helper", "scenario": "boot",
         "backend": "quad", "frames": [], "overrides": []},
        {"name": "boot_owner_base", "exe": "owner", "scenario": "boot",
         "backend": "quad", "frames": [], "overrides": []},
        {"name": "boot_frame864_collapsed", "exe": "helper", "scenario": "boot",
         "backend": "quad", "frames": [("MP_Logo_Video_Mat", "op_en_f864")],
         "overrides": []},
        {"name": "boot_logo_frame864", "exe": "helper", "scenario": "boot",
         "backend": "quad", "frames": [("MP_Logo_Video_Mat", "op_en_f864")],
         "overrides": ["Root/AA_logo=hit_test_invisible", "Root/Attention=collapsed"]},
        {"name": "boot_logo_frame864_d04", "exe": "helper", "scenario": "boot",
         "backend": "d04", "frames": [("MP_Logo_Video_Mat", "op_en_f864")],
         "overrides": ["Root/AA_logo=hit_test_invisible", "Root/Attention=collapsed"]},
    ]
    frames_meta = {
        fp["name"]: (fp, facts["video_inventory"]["movies"][fp["movie"]])
        for fp in frame_plan
    }
    renders = {}
    for spec in render_plan:
        is_helper = spec["exe"] == "helper"
        exe = demo if is_helper else owner
        frame_args = []
        for key, fname in spec["frames"]:
            fp, mf = frames_meta[fname]
            frame_args.append("%s=%s" % (key, frame_paths[fname]))
        png = out_dir / "renders" / ("%s.png" % spec["name"])
        js = out_dir / "renders" / ("%s.json" % spec["name"])
        raw = run_demo(exe, spec["scenario"], spec["backend"], args.width, args.height,
                       repo, args.pack_dir, args.pages_dir, png, js,
                       frame_args if is_helper else [],
                       spec["overrides"] if is_helper else [],
                       env, video_size=(1920, 1080) if (is_helper and frame_args) else None)
        renders[spec["name"]] = summarize_render(spec, raw, png, is_helper)
    print("rendered %d scenes" % len(renders))

    # ---- 3. Regression checks (no-frame behaviour and owner equality) ----
    tb = renders["title_default_base"]
    to = renders["title_default_owner_base"]
    bb = renders["boot_base"]
    bo = renders["boot_owner_base"]
    bc = renders["boot_frame864_collapsed"]
    tf = renders["title_default_frame030"]
    bl = renders["boot_logo_frame864"]

    common_title_keys = [k for k in to["stats"] if k in tb["stats"]]
    common_boot_keys = [k for k in bo["stats"] if k in bb["stats"]]
    regression_checks = {
        "owner_helper_title_default_png_identical":
            to["png_sha256"] == tb["png_sha256"],
        "owner_helper_title_default_hash_equal":
            to["fnv1a64"] == tb["fnv1a64"],
        "owner_helper_title_default_common_stats_equal":
            all(to["stats"][k] == tb["stats"][k] for k in common_title_keys),
        "owner_helper_boot_base_png_identical":
            bo["png_sha256"] == bb["png_sha256"],
        "owner_helper_boot_base_hash_equal":
            bo["fnv1a64"] == bb["fnv1a64"],
        "owner_helper_boot_base_common_stats_equal":
            all(bo["stats"][k] == bb["stats"][k] for k in common_boot_keys),
        "helper_title_baseline_video_brush_counted_not_drawn":
            tb["stats"].get("video_brushes") == 1 and tb["stats"].get("video_quads") == 0
            and tb["video_frames_used"] == []
            and tb["video_brush_resources"] ==
            ["/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript"],
        "helper_boot_baseline_material_brush_counted":
            bb["stats"].get("material_brushes") == 1
            and bb["stats"].get("video_brushes") == 0
            and bb["stats"].get("video_quads") == 0
            and bb["video_brush_resources"] == [],
        "boot_registered_frame_stays_undrawn_while_aa_logo_collapsed":
            bc["stats"].get("video_brushes") == 0 and bc["stats"].get("video_quads") == 0
            and bc["video_frames_used"] == []
            and bc["fnv1a64"] == bb["fnv1a64"]
            and bc["png_sha256"] == bb["png_sha256"]
            and bc["stats"].get("material_brushes") == 1,
        "title_frame030_draws_registered_frame":
            tf["stats"].get("video_brushes") == 1 and tf["stats"].get("video_quads") == 1
            and tf["video_frames_used"] == ["m_eventscript"]
            and tf["fnv1a64"] != tb["fnv1a64"]
            and tf["unresolved_resources"] == []
            and tf["stats"].get("unresolved") == 0
            and tf["stats"].get("placeholders") == 0,
        "title_frame030_preserves_video_brush_resource_and_brush_count":
            tf["video_brush_resources"] == tb["video_brush_resources"]
            and tf["stats"].get("texture_quads") == tb["stats"].get("texture_quads")
            and tf["stats"].get("glyph_quads") == tb["stats"].get("glyph_quads"),
        "boot_logo_frame864_draws_registered_frame":
            bl["stats"].get("video_brushes") == 1 and bl["stats"].get("video_quads") == 1
            and bl["video_frames_used"] == ["mp_logo_video_mat"]
            and bl["fnv1a64"] != bb["fnv1a64"]
            and bl["unresolved_resources"] == []
            and bl["stats"].get("placeholders") == 0,
        "boot_logo_frame864_material_brush_still_counted":
            bl["stats"].get("material_brushes") == 1
            and bl["material_brush_resources"] ==
            ["/Game/Bacchus/Art/UI/Boot/MI_Boot_Fam_ChromaKey.MI_Boot_Fam_ChromaKey"],
        "boot_logo_frame864_aa_logo_override_matches_exec_ubergraph_visibility":
            bl["node_visibility_overrides"] ==
            [{"path": "Root/AA_logo", "visibility": "hit_test_invisible"},
             {"path": "Root/Attention", "visibility": "collapsed"}],
    }
    regression = {
        "checks": regression_checks,
        "all_pass": all(regression_checks.values()),
        "title_default_baseline_fnv1a64": tb["fnv1a64"],
        "boot_base_fnv1a64": bb["fnv1a64"],
    }
    if not regression["all_pass"]:
        failed = [k for k, v in regression_checks.items() if not v]
        errors.append("regression checks failed: " + ", ".join(failed))

    # ---- 4. Quad vs d04 sink cross-check ----
    quad_specs = [
        ("title_frame030_quad_vs_d04", "title_default_frame030",
         "title_default_frame030_d04"),
        ("boot_logo_frame864_quad_vs_d04", "boot_logo_frame864",
         "boot_logo_frame864_d04"),
    ]
    quad_vs_d04 = {}
    for name, qname, dname in quad_specs:
        q = renders[qname]
        d = renders[dname]
        cmp = compare_imgdiff(repo, out_dir / "diffs" / (name + ".json"),
                              out_dir / q["png"], out_dir / d["png"])
        cmp = {"reference": "renders/%s.png" % qname,
               "candidate": "renders/%s.png" % dname, **cmp}
        quad_vs_d04[name] = cmp
        if cmp["verdict"] != "PASS":
            errors.append("quad vs d04 failed: %s (%s)" % (name, cmp["failure_reasons"]))
    print("quad vs d04: %s" % {k: v["verdict"] for k, v in quad_vs_d04.items()})

    # ---- 5. p02 original-game capture parity ----
    shots = args.shots_dir
    p02_specs = [
        ("title_base_vs_139", "139_title_after_save_b.png", "title_default_base",
         "title_default without video frame (quad 960x540)"),
        ("title_frame030_vs_139", "139_title_after_save_b.png", "title_default_frame030",
         "title_default + M_EventScript=T_PRERENDER_TITLE frame 30 (quad 960x540)"),
        ("title_base_vs_006", "006_video_05.png", "title_default_base",
         "title_default without video frame (quad 960x540)"),
        ("title_frame044_vs_006", "006_video_05.png", "title_default_frame044",
         "title_default + M_EventScript=T_PRERENDER_TITLE frame 44 (quad 960x540)"),
        ("boot_base_vs_005", "005_after_splash_wait2.png", "boot_base",
         "boot without video frame/overrides (quad 960x540)"),
        ("boot_logo_frame864_vs_005", "005_after_splash_wait2.png", "boot_logo_frame864",
         "boot + AA_logo shown, Attention collapsed + MP_Logo_Video_Mat="
         "T_PRERENDER_OP_EN frame 864 (quad 960x540)"),
    ]
    p02 = {}
    for name, ref_name, render_name, cand_desc in p02_specs:
        ref = shots / ref_name
        cand = renders[render_name]
        if not ref.is_file():
            p02[name] = {"skipped": "reference not present: %s" % ref_name}
            continue
        cmp = compare_imgdiff(repo, out_dir / "diffs" / (name + ".json"),
                              ref, out_dir / cand["png"])
        cmp = {"reference": "p02:%s" % ref_name,
               "candidate": "renders/%s.png" % render_name,
               "candidate_description": cand_desc, **cmp}
        cmp["reference_sha256"] = sha256_file(ref)
        cmp["candidate_sha256"] = sha256_file(out_dir / cand["png"])
        p02[name] = cmp

    deltas = {}
    pairings = [
        ("title_vs_139", "title_base_vs_139", "title_frame030_vs_139"),
        ("title_vs_006", "title_base_vs_006", "title_frame044_vs_006"),
        ("boot_vs_005", "boot_base_vs_005", "boot_logo_frame864_vs_005"),
    ]
    improvement_checks = {}
    for label, base_name, video_name in pairings:
        base_cmp = p02.get(base_name) or {}
        video_cmp = p02.get(video_name) or {}
        if "metrics" not in base_cmp or "metrics" not in video_cmp:
            deltas[label] = {"skipped": "reference capture not present"}
            continue
        deltas[label] = metric_pair(base_cmp, video_cmp)
        bm = base_cmp["metrics"]
        vm = video_cmp["metrics"]
        checks = {
            "mae_rgb_decreased": vm["mae_rgb"] < bm["mae_rgb"],
            "ssim_luma_increased": vm["ssim_luma"] > bm["ssim_luma"],
            "changed_pixel_fraction_decreased":
                vm["changed_pixel_fraction"] < bm["changed_pixel_fraction"],
        }
        improvement_checks[label] = checks
        if not all(checks.values()):
            errors.append("p02 parity did not improve for %s: %s" % (label, checks))
    # Record which p02 references were found.
    p02_refs_present = {
        ref: (shots / ref).is_file() for ref in
        ("139_title_after_save_b.png", "006_video_05.png", "005_after_splash_wait2.png")
    }
    parity = {
        "reference_resolution": "960x540 PNG captures from p02 (original game)",
        "profile": "default imgdiff normalisation profile; full-frame tolerances are NOT "
                   "relaxed. Captures are expected to remain FAIL on strict UI tolerances; "
                   "the deltas measure real movie content being restored.",
        "references_present": p02_refs_present,
        "comparisons": p02,
        "deltas": deltas,
        "improvement_checks": improvement_checks,
    }
    for name in ("title_vs_139", "title_vs_006", "boot_vs_005"):
        if name in improvement_checks:
            print("p02 %s: %s" % (name, improvement_checks[name]))
    print("p02 MAE baseline->with video: %s" %
          {k: (round(v["mae_rgb"]["baseline"], 3), round(v["mae_rgb"]["with_video"], 3))
           for k, v in deltas.items() if "mae_rgb" in v})

    if errors:
        raise ToolError("verification failed:\n  - " + "\n  - ".join(errors))

    return {
        "schema": SCHEMA,
        "task": "p18",
        "helper": "agent-58",
        "slice": "real movie/video brush frame drawing: WB_Title Root/Movie -> "
                 "M_EventScript (T_PRERENDER_TITLE) and WB_Boot Root/AA_logo -> "
                 "MP_Logo_Video_Mat (T_PRERENDER_OP_EN)",
        "generated_by": "tools/ui/p18_agent58_video_brush.py",
        "status": {
            "host": "VERIFIED",
            "ps4_console": "PENDING",
            "ps4_console_note": "No PS4 hardware / Orbis MediaPlayer H.264+AAC decode run; "
                                "this evidence is host-side (Windows, ffmpeg-decoded RGBA8 "
                                "frames uploaded through RealScreenRenderer::register_video_frame).",
        },
        "mapping_facts": facts,
        "toolchain": toolchain_info(ffmpeg),
        "frames": frames,
        "renders": renders,
        "regression": regression,
        "quad_vs_d04": quad_vs_d04,
        "parity_p02": parity,
        "limitations": LIMITATIONS,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    default_repo = Path(__file__).resolve().parents[2]
    parser.add_argument("--repo", type=Path, default=default_repo)
    parser.add_argument("--out-dir", type=Path, default=None,
                        help="workspace capture directory (default: <repo>/../out58/"
                             "p18_agent58_tool)")
    parser.add_argument("--evidence", type=Path, default=None,
                        help="evidence JSON path (default: <repo>/analysis/ui/runtime/"
                             "p18_agent58_video_brush_evidence.json)")
    parser.add_argument("--bin-dir", type=Path, default=None,
                        help="directory with dg_ui_p18_agent58_video_demo.exe and "
                             "dg_ui_real_flow_demo.exe (default: <repo>/build/ui-host/bin)")
    parser.add_argument("--ffmpeg", default=None)
    parser.add_argument("--video-dir", type=Path, default=Path("C:/dgps4-cache/analysis/video"))
    parser.add_argument("--shots-dir", type=Path,
                        default=Path("C:/dgps4-cache/p02_shots/analysis/rev/captures/shots"))
    parser.add_argument("--pack-dir", type=Path, default=Path("C:/dgps4-cache/bundle"))
    parser.add_argument("--pages-dir", type=Path,
                        default=Path("C:/dgps4-cache/analysis/fonts/atlas"))
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--height", type=int, default=540)
    parser.add_argument("--facts-only", action="store_true",
                        help="verify committed mapping facts only; do not render")
    parser.add_argument("--no-write-evidence", action="store_true")
    args = parser.parse_args(argv)

    repo = args.repo.resolve()
    out_dir = args.out_dir or (repo.parent / "out58" / "p18_agent58_tool")
    evidence_path = args.evidence or (
        repo / "analysis/ui/runtime/p18_agent58_video_brush_evidence.json")
    args.bin_dir = (args.bin_dir or (repo / "build/ui-host/bin")).resolve()

    try:
        facts = build_mapping_facts(repo)
        print("mapping facts verified: WB_Title Root/Movie -> M_EventScript "
              "-> T_PRERENDER_TITLE; WB_Boot Root/AA_logo -> MP_Logo_Video_Mat "
              "-> T_PRERENDER_OP_EN")
        if args.facts_only:
            evidence = {
                "schema": SCHEMA,
                "task": "p18",
                "helper": "agent-58",
                "slice": "real movie/video brush mapping facts (facts-only run)",
                "generated_by": "tools/ui/p18_agent58_video_brush.py --facts-only",
                "status": {"host": "FACTS_ONLY", "ps4_console": "PENDING"},
                "mapping_facts": facts,
                "limitations": LIMITATIONS,
            }
        else:
            out_dir.mkdir(parents=True, exist_ok=True)
            evidence = run_full(args, repo, out_dir, facts)
        if not args.no_write_evidence:
            evidence_path.parent.mkdir(parents=True, exist_ok=True)
            with open(evidence_path, "w", encoding="utf-8", newline="\n") as f:
                json.dump(evidence, f, indent=2, ensure_ascii=True)
                f.write("\n")
            print("wrote %s (%d bytes)" % (evidence_path, evidence_path.stat().st_size))
        print("OK")
        return 0
    except ToolError as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

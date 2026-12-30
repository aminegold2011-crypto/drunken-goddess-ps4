#!/usr/bin/env python3
"""Build the compact Fam runtime manifest used by the g04 runtime.

Source (never modified): analysis/gameplay/fam_animations.json (task b11).
Output:                  analysis/gameplay/fam_runtime_manifest.json

The derived manifest keeps only runtime-facing fields for the 72 animation
DataAssets, 54 movie/media sources, 30 PaperFlipbooks (frame runs), the trick
cut-in flow + 9 cut-in entries + 19 skill items, and the chooser phase result
table. Full extraction evidence remains in fam_animations.json.

Usage (from repo root):
    python tools/gameplay/build_fam_runtime_manifest.py
    python tools/gameplay/build_fam_runtime_manifest.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "dgps4.fam-runtime.v1"
GENERATOR = "tools/gameplay/build_fam_runtime_manifest.py"
GENERATOR_VERSION = "1.0.0"

RUNTIME_GAPS = [
    "Blueprint function bodies/bytecode are not decompiled; animation playback and cut-in flow are inferred from serialized properties and the CS_Battle_FamRule_CutIn command tree, not executed from cooked Blueprints.",
    "BCS_ChobiCondition_FamTrickCutIn on the CS_Battle_FamRule_CutIn entry If serializes no properties; b17 native ctor/evaluator analysis confirmed defaults Op=Equal, Value=None -> predicate computed_trick == None, so ThenCommands (fullscreen movie) is the no-trick branch and ElseCommands (in-scene DA_FamTrickCutIn flipbook) is the non-None-trick branch. p72 runtime computes the trick from selected skill categories via native combiner 0x144dce340 and evaluates the condition natively (src/gameplay/fam_trick_rules.cpp); gameplay callers that supply the two selected categories are not decompiled, so FamTrickCutInRequest only carries selected_categories and table_level.",
    "The trailing CS_Battle_FamRule_CutIn root If stores BCS_ChobiCondition_FamTableLevel Value=4 with no Op; b17 native ctor/evaluator analysis confirmed the default Op=Equal, so the predicate is current table level == 4. p72 evaluates it natively via eval_fam_table_level_condition(table_level, {Equal, 4}); the runtime no longer accepts a caller-supplied predicate, only the caller-provided table_level.",
    "23 of 62 media-backed animation DAs use Loop=UseMediaPlayerSetting and MP_MainGame_Fam_00/01 serialize no Loop property; the runtime default for those assets is loop=false with loop_source=media_player_setting_unresolved, overridable per play.",
    "Curve keyframes are decoded in fam_animations.json playback.curve_vectors (6 curve assets, 13 FRichCurveKey records) but are not yet evaluated by the runtime; BP_FamAnim_Timeline_C and DisplayTransform values are carried as data modifiers only.",
    "PaperFlipbook sprite/texture pixel payloads are not embedded here; flipbook frame timing/run mapping is data-driven and pixels are resolved by texture name through FamFlipbookTimeline::texture_at() (decoded game textures are assembled later).",
    "Fullscreen cut-in movie T_FAM_RULE_CUTIN is emitted as a FullscreenMovie request (chroma_key=true, wait=false); the sequence runtime does not own a separate fullscreen movie layer, though the movie is playable through d11 via FamCharacterRuntime::open_media_player().",
    "Audio payloads are not extracted; trick cut-in sound selection emits SoundCue names only (FemmeTrick_Bottle/Rule/Card/Combo1/Combo2).",
    "Chooser row evaluation is implemented and self-tested in tools/gameplay/fam_chooser_eval.py (143 vectors), but the PS4 sequence runtime carries ordered phase DA lists from CT_MovieSource_Fam_V3 and does not execute the evaluator itself.",
    "DA_FamSkillItem_Deck has 20 empty slots in the cooked asset; runtime deck composition is absent.",
    "Character rig BP_BT0000 component transforms, mouth-table clip names and DrinkerStatus thresholds (AlcoholMax=15, LevelUpThreshold=5, offset max=2) are carried as serialized defaults; Blueprint construction scripts, lip-sync sampling and DrinkerStatus transitions are not decoded.",
    "PlayFamAnimNoVoice, PlayFamAnimKeepCamera and PreloadFamAnim command parameter semantics are not decoded; requests carry them as metadata flags (`no_voice`, `keep_camera`, `tag`) without inventing behaviour.",
    "Blocking in-scene cut-in playback (42 frames at 24 fps = 1.75 s) before the trailing FamTableLevel check and idle loop is a deterministic reconstruction: the command tree does not serialize a wait flag on PlayFamTrickCutIn and Blueprint execution order is not decoded.",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_fraction(text: str, default: float = 24.0) -> float:
    try:
        num, den = text.split("/", 1)
        den_f = float(den)
        if den_f == 0:
            return default
        return float(num) / den_f
    except Exception:
        return default


def normalize_modifier(obj: dict) -> dict:
    cls = obj.get("class", "")
    props = obj.get("properties") or {}
    out = {"class": cls}
    if cls == "BP_FamAnim_Offset_C":
        off = props.get("Offset") or {}
        out.update({
            "offset_x": off.get("X", 0.0),
            "offset_y": off.get("Y", 0.0),
            "offset_z": off.get("Z", 0.0),
        })
    elif cls == "BP_FamAnim_Timeline_C":
        out.update({
            "curve_vector": props.get("CurveVector"),
            "loop": bool(props.get("bLoop", False)),
            "keep_alive": bool(props.get("bKeepAliveUntilNextPlayback", False)),
        })
    elif cls == "BCS_FamAnimationObject_DisplayTransform":
        loc = props.get("LocationOffset") or {}
        out.update({
            "start_time": props.get("StartTime", 0.0),
            "blend_in_time": props.get("BlendInTime", 0.0),
            "scale_multiplier": props.get("ScaleMultiplier", 1.0),
            "offset_x": loc.get("X", 0.0),
            "offset_y": loc.get("Y", 0.0),
            "offset_z": loc.get("Z", 0.0),
            "bring_to_front": bool(props.get("bBringToFront", False)),
            "keep_alive": bool(props.get("bKeepAliveUntilNextPlayback", False)),
        })
    elif cls == "BP_FamAnim_RunEventScript_C":
        out["event_script"] = props.get("EventScript")
    return out


def build_animation(anim: dict) -> dict:
    backend = anim["backend"]
    script = anim.get("script")
    script_entry = None
    if isinstance(script, dict):
        script_entry = {
            "name": script.get("name"),
            "package_path": script.get("package_path"),
        }
    elif isinstance(script, str):
        script_entry = {"name": script, "package_path": None}

    entry = {
        "name": anim["name"],
        "package_path": anim.get("package_path"),
        "phase": anim.get("phase"),
        "phase_key": anim.get("phase_key"),
        "variant": anim.get("variant"),
        "character_type": anim.get("character_type"),
        "sequence_index": anim.get("sequence_index", 0),
        "suffix": anim.get("suffix"),
        "backend": backend,
        "media_source": None,
        "flipbook": None,
        "loop": False,
        "loop_source": "",
        "loop_raw": None,
        "reopen_on_replay": anim.get("reopen_on_replay"),
        "duration_seconds": anim.get("duration_seconds", 0.0),
        "script": script_entry,
        "referenced_by_script_path": bool(anim.get("referenced_by_script_path", False)),
        "modifiers": [normalize_modifier(o) for o in anim.get("animation_objects") or []],
    }

    if backend == "media":
        media = anim.get("media") or {}
        opts = anim.get("media_player_options") or {}
        raw = opts.get("loop_effective")
        if raw is True:
            loop, raw_norm, source = True, "Enabled", "media_da_enabled"
        elif raw is False:
            loop, raw_norm, source = False, "Disabled", "media_da_disabled"
        else:
            loop, raw_norm, source = False, "UseMediaPlayerSetting", "media_player_setting_unresolved"
        entry.update({
            "media_source": media.get("source_name"),
            "loop": loop,
            "loop_source": source,
            "loop_raw": raw_norm,
        })
    elif backend == "flipbook":
        fb = anim.get("flipbook") or {}
        entry.update({
            "flipbook": {
                "front": fb.get("front"),
                "back": fb.get("back"),
                "loop": bool(fb.get("loop", False)),
                "keep_loaded": bool(fb.get("keep_loaded", False)),
                "front_frames": fb.get("front_frames", 0),
                "back_frames": fb.get("back_frames", 0),
                "front_duration_seconds": fb.get("front_duration_seconds", 0.0),
                "back_duration_seconds": fb.get("back_duration_seconds", 0.0),
            },
            "loop": bool(fb.get("loop", False)),
            "loop_source": "flipbook_b_looping",
            "loop_raw": bool(fb.get("loop", False)),
        })
    else:
        raise ValueError(f"unknown backend {backend!r} for {anim.get('name')}")
    return entry


def build_media_sources(movies: dict) -> list:
    by_source = {}
    for movie in movies.get("movies", []):
        by_source[movie.get("media_source")] = movie
    mismatches = {m.get("media_source") for m in movies.get("mismatches", [])}
    out = []
    for ms in movies.get("media_sources", []):
        name = ms["name"]
        movie = by_source.get(name, {})
        video = movie.get("video") or {}
        fps_text = video.get("avg_frame_rate", "")
        audio = movie.get("audio") or []
        out.append({
            "name": name,
            "file_path": movie.get("file_path") or ms.get("file_path"),
            "mp4_filename": movie.get("filename") or Path(ms.get("file_path", name)).name,
            "width": int(video.get("width", 0)),
            "height": int(video.get("height", 0)),
            "fps": parse_fraction(fps_text),
            "fps_fraction": fps_text,
            "frame_count": int(video.get("nb_frames", 0)),
            "duration_seconds": video.get("duration_seconds", movie.get("duration_seconds", 0.0)),
            "profile_level": video.get("profile_level", ""),
            "pixel_format": video.get("pix_fmt", ""),
            "bytes": int(movie.get("bytes", 0)),
            "sha256": movie.get("sha256", ""),
            "has_audio": bool(audio),
            "audio_streams": len(audio),
            "faststart": bool((movie.get("mp4") or {}).get("faststart", False)),
            "ps4_action": (movie.get("ps4") or {}).get("action", ""),
            "filename_mismatch": name in mismatches,
        })
    return out


def build_flipbooks(flipbooks: dict) -> list:
    out = []
    for fb in flipbooks.get("flipbooks", []):
        runs = [
            {
                "sprite": r["sprite"],
                "texture": r["texture"],
                "frames": int(r["frames"]),
            }
            for r in fb.get("runs", [])
        ]
        out.append({
            "name": fb["name"],
            "area": fb.get("area"),
            "fps": float(fb.get("fps", 15.0)),
            "fps_serialized": bool(fb.get("fps_serialized", False)),
            "fps_default_used": bool(fb.get("fps_default_used", not fb.get("fps_serialized", False))),
            "num_frames": int(fb.get("num_frames", 0)),
            "duration_seconds": float(fb.get("duration_seconds", 0.0)),
            "unique_sprite_count": int(fb.get("unique_sprite_count", 0)),
            "runs": runs,
        })
    return out


def build_trick(trick: dict) -> dict:
    flow = trick.get("cutin_flow") or {}
    summary = trick.get("summary") or {}
    combo = flow.get("combo") or {}
    conditions = combo.get("condition") or []
    cond_props = conditions[0].get("properties", {}) if conditions else {}
    trailing = flow.get("trailing_fam_table_level_if") or {}
    tcond = (trailing.get("conditions") or [{}])[0]
    tprops = tcond.get("properties", {}) if isinstance(tcond, dict) else {}
    then_actions = trailing.get("then_actions") or []
    idle_anim = None
    for action in then_actions:
        if action.get("kind") == "play_fam_anim":
            idle_anim = action.get("anim_da")
            break

    cutins = []
    for entry in trick.get("cutin_table", []):
        cutins.append({
            "enum_key": entry["enum_key"],
            "enum_key_raw": entry.get("enum_key_raw", ""),
            "flipbook": entry["flipbook"],
            "flipbook_path": entry.get("flipbook_path"),
            "is_double": bool(entry.get("is_double", False)),
            "num_frames": int(entry.get("num_frames", 0)),
            "fps": float(entry.get("fps", 24.0)),
            "duration_seconds": float(entry.get("duration_seconds", 0.0)),
            "unique_sprite_count": int(entry.get("unique_sprite_count", 0)),
            "resolves": bool(entry.get("resolves", True)),
        })

    skill_items = []
    for item in trick.get("skill_items", []):
        effects = []
        for skill in item.get("skills", []):
            for rank in skill.get("ranks", []):
                for eff in rank.get("effects", []):
                    effects.append({
                        "ability_class": eff.get("fam_ability_class"),
                        "magnitude": eff.get("event_magnitude"),
                        "resolves": bool(eff.get("resolves", True)),
                    })
        skill_items.append({
            "id": int(item.get("skill_item_id", 0)),
            "name": item.get("name"),
            # Absent CutInCategory in the cooked asset means enum default None.
            "cutin_category": item.get("cutin_category") or "None",
            "cutin_category_raw": item.get("cutin_category_raw"),
            "effects": effects,
        })

    deck = trick.get("deck") or {}
    flow_then_movie = (flow.get("then_branch_fullscreen_movie") or [{}])[0]
    movie_ref = flow_then_movie.get("movie") or {}
    branch_note = flow.get("branch_note", "")
    trailing_note = summary.get("flow_summary", {}).get("post_cutin_condition_note", "")

    return {
        "flow_script": flow.get("script", "CS_Battle_FamRule_CutIn"),
        "cutin_da": "DA_FamTrickCutIn",
        "entry_wait_seconds": float(flow.get("entry_wait_seconds", 0.33)),
        "fullscreen_movie": movie_ref.get("name", "T_FAM_RULE_CUTIN"),
        "fullscreen_chroma_key": bool(flow_then_movie.get("chroma_key", True)),
        "fullscreen_wait": bool(flow_then_movie.get("wait", False)),
        "single_sounds": dict(flow.get("single_sounds") or {}),
        "combo_threshold": int(cond_props.get("Value", 4)),
        "combo_threshold_op": cond_props.get("Op", "ECBS_CompareOp::GreaterOrEqual"),
        "combo_then_sound": combo.get("then_sound", "FemmeTrick_Combo2"),
        "combo_else_sound": combo.get("else_sound", "FemmeTrick_Combo1"),
        "trailing_level_value": int(tprops.get("Value", 4)),
        "trailing_op_present": "Op" in tprops,
        "trailing_animation": idle_anim or "DA_FamAnim_Idle_C_06_Loop",
        "cutins": cutins,
        "skill_items": skill_items,
        "deck": {
            "name": deck.get("name"),
            "slot_count": int(deck.get("slot_count", 0)),
            "populated_slot_count": int(deck.get("populated_slot_count", 0)),
        },
        "branch_note": branch_note,
        "trailing_condition_note": trailing_note,
    }


def build_characters(source: dict) -> dict:
    bp = ((source.get("playback") or {}).get("bp_bt0000")) or {}
    comps = bp.get("components") or {}
    root = comps.get("root") or {}
    root_loc = root.get("relative_location") or {}
    root_scale = root.get("relative_scale") or {}
    front = comps.get("flipbook_front") or {}
    back = comps.get("flipbook_back") or {}
    plane = comps.get("movie_plane") or {}
    plane_loc = plane.get("relative_location") or {}
    plane_rot = plane.get("relative_rotation") or {}
    plane_scale = plane.get("relative_scale") or {}
    lip = comps.get("lip_sync") or {}
    drinker = (comps.get("drinker_status") or {}).get("properties") or {}
    handlers = []
    for h in comps.get("media_handlers") or []:
        player = (h.get("properties") or {}).get("Player")
        if player and player not in handlers:
            handlers.append(player)
    mouth = ((source.get("mouth") or {}).get("summary")) or {}
    types = sorted({a.get("character_type") for a in (source.get("animations") or {}).get("animations", []) if a.get("character_type")})
    return {
        "rig_asset": bp.get("asset"),
        "character_types": types,
        "root_relative_location": {
            "x": float(root_loc.get("X", 0.0)),
            "y": float(root_loc.get("Y", 0.0)),
            "z": float(root_loc.get("Z", 0.0)),
        },
        "root_relative_scale": {
            "x": float(root_scale.get("X", 0.0)),
            "y": float(root_scale.get("Y", 0.0)),
            "z": float(root_scale.get("Z", 0.0)),
        },
        "flipbook_front_rotation_yaw": float((front.get("relative_rotation") or {}).get("Yaw", 0.0)),
        "flipbook_back_rotation_yaw": float((back.get("relative_rotation") or {}).get("Yaw", 0.0)),
        "movie_plane_relative_location": {
            "x": float(plane_loc.get("X", 0.0)),
            "y": float(plane_loc.get("Y", 0.0)),
            "z": float(plane_loc.get("Z", 0.0)),
        },
        "movie_plane_relative_rotation": {
            "pitch": float(plane_rot.get("Pitch", 0.0)),
            "yaw": float(plane_rot.get("Yaw", 0.0)),
            "roll": float(plane_rot.get("Roll", 0.0)),
        },
        "movie_plane_relative_scale": {
            "x": float(plane_scale.get("X", 0.0)),
            "y": float(plane_scale.get("Y", 0.0)),
            "z": float(plane_scale.get("Z", 0.0)),
        },
        "lip_sync_mouth_table": lip.get("mouth_table"),
        "mouth_clip_count": int(mouth.get("clip_count", 0)),
        "mouth_clip_names": list(mouth.get("clip_names") or []),
        "alcohol_max": int(drinker.get("AlcoholMax", 0)),
        "level_up_threshold": int(drinker.get("LevelUpThreshold", 0)),
        "level_up_threshold_offset_max": int((drinker.get("LevelUpThresholdOffset") or {}).get("Max", 0)),
        "media_players": handlers,
    }


def build_chooser(choosers: dict) -> dict:
    tables = choosers.get("tables") or {}
    root = (tables.get("CT_MovieSource_Fam_V3") or {}).get("root") or {}
    fallback = root.get("fallback_result") or {}
    phase_mapping = {}
    for key, value in (choosers.get("phase_mapping") or {}).items():
        if not isinstance(value, dict) or "results" not in value:
            continue
        phase_mapping[key] = {
            "row_count": int(value.get("row_count", len(value.get("results", [])))),
            "results": list(value.get("results", [])),
            "result_type_sequence": list(value.get("result_type_sequence", [])),
        }
    return {
        "table": "CT_MovieSource_Fam_V3",
        "fallback_animation": fallback.get("name"),
        "phase_mapping": phase_mapping,
    }


def build_manifest(source: dict) -> dict:
    animations = [build_animation(a) for a in (source.get("animations") or {}).get("animations", [])]
    media_sources = build_media_sources(source.get("movies") or {})
    flipbooks = build_flipbooks(source.get("flipbooks") or {})
    trick = build_trick(source.get("trick_sequence") or {})
    characters = build_characters(source)
    chooser = build_chooser(source.get("choosers") or {})
    limitations = list((source.get("playback") or {}).get("limitations") or [])
    gaps = limitations + [g for g in RUNTIME_GAPS if g not in limitations]
    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "generator_version": GENERATOR_VERSION,
        "source_schema": source.get("schema"),
        "headline": source.get("headline"),
        "characters": characters,
        "animations": animations,
        "media_sources": media_sources,
        "flipbooks": flipbooks,
        "trick": trick,
        "chooser": chooser,
        "gaps": gaps,
    }


def dump_json(doc: dict) -> str:
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    root = Path(__file__).resolve().parents[2]
    parser.add_argument("--input", default=str(root / "analysis/gameplay/fam_animations.json"))
    parser.add_argument("--output", default=str(root / "analysis/gameplay/fam_runtime_manifest.json"))
    parser.add_argument("--check", action="store_true", help="verify output is up to date without writing")
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    output_path = Path(args.output)
    raw = input_path.read_bytes()
    source = json.loads(raw.decode("utf-8"))
    manifest = build_manifest(source)

    source_sha = sha256_bytes(raw)
    manifest["source"] = {
        "path": input_path.name,
        "bytes": len(raw),
        "sha256": source_sha,
    }
    # Deterministic key order: put source near the top before headline.
    ordered = {}
    for key in ("schema", "generator", "generator_version", "source_schema", "source", "headline",
                "characters", "animations", "media_sources", "flipbooks", "trick", "chooser", "gaps"):
        ordered[key] = manifest[key]

    text = dump_json(ordered)
    data = text.encode("utf-8")
    if args.check:
        if not output_path.exists():
            print(f"missing {output_path}", file=sys.stderr)
            return 1
        if output_path.read_bytes() != data:
            print(f"out of date: {output_path}", file=sys.stderr)
            return 1
        print(f"up to date: {output_path} ({len(data)} bytes, sha256={sha256_bytes(data)})")
        return 0

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(data)
    print(
        f"wrote {output_path} ({len(data)} bytes, sha256={sha256_bytes(data)})\n"
        f"source {input_path.name} ({len(raw)} bytes, sha256={source_sha})\n"
        f"animations={len(ordered['animations'])} media_sources={len(ordered['media_sources'])} "
        f"flipbooks={len(ordered['flipbooks'])} cutins={len(ordered['trick']['cutins'])} "
        f"skill_items={len(ordered['trick']['skill_items'])} gaps={len(ordered['gaps'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Build the deterministic audio/video asset inventory and cue map (task p56).

Reads only committed derived manifests / decoded artifacts in the repo (never
original game payloads), writes:

  analysis/audio/av_asset_inventory.json
  analysis/av/cue_map.json
  docs/audio/av_inventory.md

No timestamps or machine-specific absolute paths are written.  Use
``--out-dir`` to write the same three relative paths under another root
(used by tools/av/validate_av_inventory.py for reproducibility checks).
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

INV_SCHEMA = "dgps4.av-asset-inventory/v1"
CUE_SCHEMA = "dgps4.av-cue-map/v1"
TASK = "p56"
GENERATOR = "tools/av/build_av_inventory.py"

SOURCE_SPECS = [
    ("analysis/audio/extracted_manifest.json", "e03_decoded_wav_manifest"),
    ("analysis/audio/audio_fragment.json", "x02_raw_audio_fragment"),
    ("analysis/bundle/manifest.json", "game_bundle_manifest"),
    ("analysis/video/video_fragment_uniform720.json", "x10_uniform720_video_fragment"),
    ("analysis/video/prepared_movies_manifest.json", "e10_action_policy_prepared_movies"),
    ("analysis/video/video_inventory.json", "a11_original_video_inventory"),
    ("data/gameplay/audio_metadata.json", "x05_original_soundwave_cues_metadata"),
    ("data/audio/audio_cue_manifest.json", "g05_compact_audio_cue_manifest"),
    ("analysis/audio/audio_cues.json", "b12_audio_cue_system_manifest"),
    ("analysis/gameplay/event_scripts_decoded.json", "decoded_event_scripts"),
    ("analysis/gameplay/fam_animations.json", "fam_animations_choosers_inventory"),
    ("analysis/gameplay/search_mode.json", "search_mode_asset_references"),
    ("analysis/flipbooks/flipbook_manifest.json", "flipbook_manifest"),
    ("data/gameplay/text.json", "localization_text_tables"),
    ("analysis/gameplay/extracted/data/game_levels.json", "data_game_levels"),
    ("analysis/gameplay/extracted/data/skill_items.json", "data_skill_items"),
    ("analysis/gameplay/extracted/data/fam_mouth_table.json", "data_fam_mouth_table"),
    ("analysis/gameplay/extracted/data/fam_trick_cutin.json", "data_fam_trick_cutin"),
    ("analysis/gameplay/extracted/data/nega_pulse.json", "data_nega_pulse"),
    ("analysis/gameplay/extracted/data/chobi_asset_table.json", "data_chobi_asset_table"),
    ("analysis/gameplay/extracted/data/souls.json", "data_souls"),
    ("analysis/gameplay/extracted/ui/comic_movies.json", "data_comic_movies"),
]

CATEGORY_ORDER = {"bgm": 0, "me": 1, "se": 2, "voice": 3, "editor_ui": 4}
AUDIO_CATEGORY_TO_KEY = {"BGM": "bgm", "ME": "me", "SE": "se", "Voice": "voice", "EditorUI": "editor_ui"}

# Commands resolved as script AV cues (including transport/mix controls).
SCRIPT_AV_COMMANDS = [
    "PlaySE", "PlayBGM", "StopSE", "StopBGM", "SetBGMVolume", "SetChallengeBGMLevel",
    "ClearVoiceEffect", "SetVoiceEffect",
    "PlayMovie", "PreloadMovie", "PlayFullscreenMovie", "PlaySkillMovie",
    "WaitMovieTime", "WaitFullscreenMovie", "HideFullscreenMovie", "PauseMovie", "StopMovie",
    "PlayFullscreenFlipbook", "StopFullscreenFlipbook", "ShowComicFlipbook",
    "PlayFamTrickCutIn", "PlayFamAnim", "PlaySearchFamAnim", "PlayFamAnimNoVoice",
    "PlayFamAnimKeepCamera", "PreloadFamAnim",
    "Dialogue", "VoiceSyncDialogue", "ShowEnding", "AcceptDialogue", "ChoiceDialogue",
]

# Script commands that look AV/comic/UI-adjacent but target non-AV assets or have no AV asset.
OUT_OF_SCOPE_SPECS = {
    "PlayStaffRoll": ("non_av_asset", "Targets DA_StaffRoll_* data assets; not one of the 898 WAV / 85 MP4 / 74 flipbook AV assets.", "Inspect DA_StaffRoll asset schema and staff-roll renderer separately (p56 AV scope excludes credits data assets)."),
    "PlaySequence": ("non_av_asset", "Targets a LevelSequence asset (LS_PukePlayer); not an AV inventory asset.", "Assign LevelSequence evaluation to the rendering/level task; keep this reference as evidence."),
    "PlayPlayerAnim": ("non_av_asset", "Targets T2DArray_Player_* animation textures/arrays; 2D player animation is outside the AV inventory.", "Route to player/UI animation implementation; verify T2DArray player frames there."),
    "ChangeComicImage": ("non_av_asset", "Targets comic texture assets; still images, not AV assets in this inventory.", "Route comic still-image layout/texture mapping to the UI/comic task."),
    "ShowComicImageOverlay": ("non_av_asset", "Targets a UI texture overlay (e.g. Bacchus_GUI_28_MessageObi), not an AV asset.", "Route overlay texture mapping to the UI/comic task."),
    "StartComic": ("ui_timing", "Starts comic UI state; no direct audio/video asset property. Embedded PlayMovie/PlayFullscreenMovie/SE commands are mapped individually.", "No AV probe needed; keep as comic-flow timing evidence."),
    "StartComicNoSkip": ("ui_timing", "Starts non-skippable comic UI state; no direct AV asset property.", "No AV probe needed; keep as comic-flow timing evidence."),
    "WaitNext": ("ui_timing", "Waits for narrative advance input; audio/video is triggered by adjacent commands.", "No AV probe needed."),
    "DialogueNoVoice": ("silent_dialogue", "Dialogue command variant with no voice asset by design; no AV target.", "Confirm silent-dialogue UI behaviour in the dialogue/UI task; no audio probe needed."),
    "HideEnding": ("ui_timing", "Hides ending UI state; no direct AV asset property.", "No AV probe needed."),
    "EndComic": ("ui_timing", "Ends comic UI state; no direct AV asset property.", "No AV probe needed."),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def jload(root: Path, rel: str):
    with (root / rel).open("r", encoding="utf-8") as fh:
        return json.load(fh)


def r(x, nd=6):
    if x is None:
        return None
    return round(float(x), nd)


def dump_json_file(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    path.write_bytes(text.encode("utf-8"))


def dump_text_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not text.endswith("\n"):
        text += "\n"
    path.write_bytes(text.encode("utf-8"))


_ABS_CACHE_RE = re.compile(r"(?i)[A-Za-z]:[\\/]dgps4-cache[\\/]")
_ABS_DRIVE_RE = re.compile(r"(?i)\b[A-Za-z]:[\\/]")
_CACHE_DIR_RE = re.compile(r"(?i)\bdgps4-cache[\\/]")


def sanitize_machine_paths(text):
    """Replace host-specific absolute cache paths with the logical ``cache/`` prefix.

    Outputs must not embed machine-specific workspace or cache absolute paths.
    Only strings that actually contain such a path are rewritten.
    """
    if not isinstance(text, str):
        return text
    if not (_ABS_DRIVE_RE.search(text) or _CACHE_DIR_RE.search(text)):
        return text
    out = _ABS_CACHE_RE.sub("cache/", text)
    out = _CACHE_DIR_RE.sub("cache/", out)
    out = _ABS_DRIVE_RE.sub("cache/", out)
    return out.replace("\\", "/")


def sanitize_obj_paths(obj):
    if isinstance(obj, dict):
        return {k: sanitize_obj_paths(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_obj_paths(v) for v in obj]
    if isinstance(obj, str):
        return sanitize_machine_paths(obj)
    return obj


# ---------------------------------------------------------------------------
# Normalization helpers for decoded EventScript property structs
# ---------------------------------------------------------------------------

def norm_value(v):
    """Strip localized strings and instanced-struct wrappers for compact cue props."""
    if isinstance(v, dict):
        if "instanced_struct" in v and isinstance(v["instanced_struct"], dict):
            return norm_value(v["instanced_struct"].get("properties", {}))
        if "history_type" in v or "table_id" in v:
            out = {"history_type": v.get("history_type"), "table_id": v.get("table_id"), "key": v.get("key")}
            return out
        if "Path" in v and isinstance(v["Path"], str):
            out = {"path": v["Path"]}
            for k, val in v.items():
                if k != "Path" and k not in ("localized_string", "source_string"):
                    out[k] = norm_value(val)
            return out
        if "TagName" in v and isinstance(v["TagName"], str) and len(v) == 1:
            return {"tag": v["TagName"]}
        return {k: norm_value(val) for k, val in v.items() if k not in ("localized_string", "source_string")}
    if isinstance(v, list):
        return [norm_value(x) for x in v]
    return v


def props_of(export) -> dict:
    return {p["name"]: p["value"] for p in export.get("properties", [])}


def norm_props(export) -> dict:
    return {p["name"]: norm_value(p["value"]) for p in export.get("properties", [])}


def extract_path(v):
    if isinstance(v, dict):
        if "Path" in v and isinstance(v["Path"], str):
            return v["Path"]
        if "instanced_struct" in v and isinstance(v["instanced_struct"], dict):
            return extract_path(v["instanced_struct"].get("properties", {}))
        for key in ("asset",):
            if isinstance(v.get(key), str):
                return v[key]
        for val in v.values():
            got = extract_path(val)
            if got:
                return got
    elif isinstance(v, list):
        for val in v:
            got = extract_path(val)
            if got:
                return got
    elif isinstance(v, str) and v.startswith("/Game/"):
        return v
    return None


def extract_tag(v):
    if isinstance(v, dict):
        if "TagName" in v and isinstance(v["TagName"], str):
            return v["TagName"]
        for val in v.values():
            got = extract_tag(val)
            if got:
                return got
    elif isinstance(v, list):
        for val in v:
            got = extract_tag(val)
            if got:
                return got
    return None


def collect_asset_paths(v, out):
    if isinstance(v, dict):
        if "Path" in v and isinstance(v["Path"], str):
            out.add(v["Path"])
        for val in v.values():
            collect_asset_paths(val, out)
    elif isinstance(v, list):
        for val in v:
            collect_asset_paths(val, out)
    elif isinstance(v, str) and v.startswith("/Game/"):
        out.add(v)


def strip_package_suffix(path: str) -> str:
    """`/Game/Foo/Bar.Bar` -> `/Game/Foo/Bar` (no dotted folder names in this game)."""
    if not path:
        return path
    head = path.split(".")
    return head[0]


def short_class(cls: str) -> str:
    return cls.replace("BCS_ChobiCommand_", "")


# ---------------------------------------------------------------------------
# Sources / common
# ---------------------------------------------------------------------------

def load_sources(root: Path):
    data = {}
    sources = []
    for rel, role in SOURCE_SPECS:
        p = root / rel
        if not p.is_file():
            raise FileNotFoundError(f"required source missing: {rel}")
        data[rel] = jload(root, rel)
        sources.append({
            "path": rel,
            "role": role,
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
        })
    sources.sort(key=lambda x: x["path"])
    return data, sources


def build_audio(data):
    e03 = data["analysis/audio/extracted_manifest.json"]
    af_doc = data["analysis/audio/audio_fragment.json"]
    bm = data["analysis/bundle/manifest.json"]
    am_doc = data["data/gameplay/audio_metadata.json"]
    g05 = data["data/audio/audio_cue_manifest.json"]
    b12 = data["analysis/audio/audio_cues.json"]

    af_by_g05 = {}
    for ent in af_doc["entries"]:
        note = ent.get("note", "")
        if "asset_id=" not in note:
            raise ValueError(f"AF entry lacks asset_id note: {ent.get('path')}")
        aid = note.split("asset_id=", 1)[1].strip()
        if aid in af_by_g05:
            raise ValueError(f"duplicate AF asset_id: {aid}")
        af_by_g05[aid] = ent

    bm_audio_by_path = {e["path"]: e for e in bm["entries"] if e["type"] == "audio"}
    am_by_g05 = {}
    for cue in am_doc["data"]["cues"]:
        gid = f"{cue['audioCategory'].lower()}/{cue['id']}"
        if gid in am_by_g05:
            raise ValueError(f"duplicate original audio metadata cue: {gid}")
        am_by_g05[gid] = cue

    b12_assets_by_path = {a["path"]: a for a in b12["assets"]}
    sound_system_by_asset = {x["asset"]: x for x in am_doc["data"]["soundSystem"]}
    sound_cue_props_by_name = {x["name"]: x for x in am_doc["data"]["soundCues"]}

    audio_assets = []
    raw_durations = {}
    for a in e03["assets"]:
        orig_cat = a["category"]
        cat = AUDIO_CATEGORY_TO_KEY[orig_cat]
        name = a["output_name"][:-4] if a["output_name"].lower().endswith(".wav") else a["output_name"]
        is_game = a["scope"] == "game"
        gid = f"{cat}/{name}" if is_game else None
        cid = gid if is_game else f"{cat}/{name}"
        af = af_by_g05.get(gid) if is_game else None
        bm_ent = bm_audio_by_path.get(af["path"]) if af else None
        cue = am_by_g05.get(gid) if is_game else None
        if is_game and (af is None or bm_ent is None or cue is None):
            raise ValueError(f"game audio not fully mapped: {cid} af={bool(af)} bm={bool(bm_ent)} am={bool(cue)}")

        decoded = {
            "format": a["format"],
            "container": "wav",
            "codec": "pcm_s16le",
            "bytes": a["bytes"],
            "sha256": a["sha256"],
            "duration_seconds": r(a["duration"], 6),
            "duration_samples": a["duration_samples"],
            "frames": a["frames"],
            "sample_rate": a["sample_rate"],
            "channels": a["channels"],
            "bits_per_sample": a["bits_per_sample"],
        }
        source = {
            "asset_path": a["source_asset"],
            "uasset": a["source_uasset"],
            "uasset_bytes": a["source_uasset_bytes"],
            "ubulk": a["source_ubulk"],
            "ubulk_bytes": a["source_ubulk_bytes"],
            "e03_path": a["path"],
            "binka": a.get("binka"),
        }
        original = None
        fragment = None
        bundle = None
        loop = {
            "authoritative": None,
            "authoritative_source": None,
            "bundle_hint": None,
            "bundle_hint_source": None,
            "fragment_meta_loop": None,
            "bundle_meta_loop": None,
            "discrepancy": False,
        }
        cue_manifest = None
        if is_game:
            original = {
                "asset": cue.get("asset"),
                "class_name": cue.get("className"),
                "export_index": cue.get("exportIndex"),
                "audio_category": cue.get("audioCategory"),
                "envelope_point_count": cue.get("envelopePointCount"),
                "properties": cue.get("properties", {}),
                "stream": cue.get("stream"),
            }
            fragment = {
                "path": af["path"],
                "format": af["format"],
                "source": af["source"],
                "residency": af["residency"],
                "priority": af["priority"],
                "chunk_size": af.get("chunk_size"),
                "codec": af["codec"],
                "sha256": af["sha256"],
                "raw_size": af["raw_size"],
                "meta": af["meta"],
            }
            bundle = dict(bm_ent)
            bundle["runtime_path"] = "/app0/assets/" + bm_ent["path"]
            hint = "loop" in g05["assets"][gid].get("flags", [])
            orig_loop = bool(cue["properties"].get("looping"))
            loop = {
                "authoritative": orig_loop,
                "authoritative_source": "data/gameplay/audio_metadata.json data.cues[].properties.looping (original SoundWave)",
                "bundle_hint": hint,
                "bundle_hint_source": "g05 assets[].flags contains 'loop' (x02/g05 heuristic: category BGM or name ends with _Loop)",
                "fragment_meta_loop": bool(af["meta"].get("loop")),
                "bundle_meta_loop": bool(bm_ent["meta"].get("loop")),
                "discrepancy": bool(orig_loop != hint or orig_loop != af["meta"].get("loop") or orig_loop != bm_ent["meta"].get("loop")),
            }
            cue_manifest = dict(g05["assets"][gid])

        sound_class_path = original["properties"].get("soundClass") if original else None
        sound_class = sound_class_path.rsplit("/", 1)[-1] if sound_class_path else None
        sound_class_info = g05["sound_classes"].get(sound_class) if sound_class else None
        bus = sound_class_info.get("bus") if sound_class_info else None
        bus_gain = g05["mix"]["buses"].get(bus) if bus else None

        hashes = {
            "decoded_wav_sha256": a["sha256"],
            "raw_pcm_sha256": af["sha256"] if af else None,
            "bundle_sha256": bm_ent["sha256"] if bm_ent else None,
        }
        rec = {
            "id": cid,
            "kind": "audio",
            "asset_id": gid,
            "name": name,
            "category": cat,
            "original_category": orig_cat,
            "scope": a["scope"],
            "in_game_audio": bool(a["in_game_audio"]),
            "source": source,
            "format": {
                "decoded_container": "wav",
                "decoded_codec": "pcm_s16le",
                "playback_format": "pcm_s16le" if is_game else "wav_pcm_s16le",
                "bundle_format": "pcm_s16le" if is_game else None,
                "sample_rate": a["sample_rate"],
                "channels": a["channels"],
                "bits_per_sample": a["bits_per_sample"],
            },
            "duration_ms": r(a["duration"] * 1000.0, 3),
            "duration_seconds": r(a["duration"], 6),
            "bytes": a["bytes"],
            "raw_bytes": af["raw_size"] if af else None,
            "decoded": decoded,
            "fragment": fragment,
            "bundle": bundle,
            "original": original,
            "loop": loop,
            "hashes": hashes,
            "sound_class": sound_class,
            "bus": bus,
            "bus_gain": bus_gain,
            "cue_manifest": cue_manifest,
        }
        raw_durations[cid] = a["frames"] / a["sample_rate"]
        audio_assets.append(rec)

    audio_assets.sort(key=lambda x: (CATEGORY_ORDER.get(x["category"], 99), x["name"].lower(), x["name"], x["id"]))

    # Audio controls: SoundClass / SoundMix / attenuation / voice-effect presets.
    controls = []
    for cid, ctrl in sorted(g05["controls"].items()):
        name = cid.split("/", 1)[1]
        b12a = b12_assets_by_path.get(f"/Game/Bacchus/Audio/{'VoiceEffect' if ctrl['cat']=='voiceeffect' else ''}", None)
        # find by kind + name (robust against category folder differences)
        matches = [x for x in b12["assets"] if x["name"] == name and x["kind"] == ctrl["kind"]]
        if len(matches) != 1:
            # fallback to path conventions
            cand_path = {
                "attenuation": f"/Game/Bacchus/Audio/Attenuation/{name}",
                "sound_class": f"/Game/Bacchus/Audio/{name}",
                "sound_mix": f"/Game/Bacchus/Audio/{name}",
                "voice_effect_preset": f"/Game/Bacchus/Audio/VoiceEffect/{name}",
            }.get(ctrl["kind"])
            b12a = b12_assets_by_path.get(cand_path)
        else:
            b12a = matches[0]
        if b12a is None:
            raise ValueError(f"control not found in b12 assets: {cid}")
        orig = sound_system_by_asset.get(b12a["path"])
        orig_compact = None
        if orig:
            orig_compact = {
                "asset": orig.get("asset"),
                "class_name": orig.get("className"),
                "export_index": orig.get("exportIndex"),
                "properties": orig.get("properties", {}),
            }
        runtime = {}
        if ctrl["kind"] == "sound_class":
            runtime = dict(g05["sound_classes"].get(name, {}))
        elif ctrl["kind"] == "sound_mix":
            runtime = {"mix": g05["mix"]}
        elif ctrl["kind"] == "attenuation":
            att = ((orig or {}).get("properties") or {}).get("Attenuation", {})
            runtime = {"attenuation": att, "used_by": b12a.get("used_by", [])}
        elif ctrl["kind"] == "voice_effect_preset":
            runtime = {"b12_voice_effect": b12.get("voice_effects", {}).get(name)}
        ctrl_rec = {
            "id": cid,
            "kind": ctrl["kind"],
            "name": name,
            "category": ctrl["cat"],
            "source_asset": b12a["path"],
            "source_rel": b12a["rel"],
            "asset_kind": b12a["kind"],
            "family": b12a["family"],
            "b12": {
                "uasset": b12a.get("uasset"),
                "internal_refs_exact": b12a.get("internal_refs_exact"),
                "used_by": b12a.get("used_by", []),
                "guessed_trigger": b12a.get("guessed_trigger"),
                "trigger_confidence": b12a.get("trigger_confidence"),
                "extraction_priority": b12a.get("extraction_priority"),
            },
            "original": orig_compact,
            "runtime": runtime,
        }
        controls.append(ctrl_rec)

    loop_discrepancies = []
    for rec in audio_assets:
        if rec["loop"]["discrepancy"]:
            loop_discrepancies.append({
                "asset_id": rec["id"],
                "name": rec["name"],
                "original_looping": rec["loop"]["authoritative"],
                "bundle_hint": rec["loop"]["bundle_hint"],
                "fragment_meta_loop": rec["loop"]["fragment_meta_loop"],
                "bundle_meta_loop": rec["loop"]["bundle_meta_loop"],
                "rationale": (
                    "Original SoundWave properties.looping=true, but x02 fragment / bundle meta.loop is false: "
                    "the g05/x02 heuristic sets loop only for BGM or names ending in _Loop, and these four are SE names."
                ),
                "next_probe": (
                    "Treat original SoundWave looping=true as authoritative; confirm runtime loop behaviour by capturing "
                    "PlaySE/StopSE for these named cues (EVENT_200, EVENT_END02, EVENT_END09) and TextType_SOUL during "
                    "AcceptDialogue/ChoiceDialogue. Optionally regenerate x02 audio_fragment.json from original looping metadata."
                ),
            })
    loop_discrepancies.sort(key=lambda x: x["asset_id"])

    # Summary aggregates
    def cat_stats(recs):
        out = {}
        for rec in recs:
            c = rec["category"]
            st = out.setdefault(c, {"count": 0, "decoded_bytes": 0, "raw_bytes": 0, "duration_seconds": 0.0, "frames": 0, "decoded_hashes": [], "sample_rates": {}, "channels": {}})
            st["count"] += 1
            st["decoded_bytes"] += rec["decoded"]["bytes"]
            st["raw_bytes"] += rec["raw_bytes"] or 0
            st["duration_seconds"] += raw_durations[rec["id"]]
            st["frames"] += rec["decoded"]["frames"]
            sr = str(rec["format"]["sample_rate"])
            ch = str(rec["format"]["channels"])
            st["sample_rates"][sr] = st["sample_rates"].get(sr, 0) + 1
            st["channels"][ch] = st["channels"].get(ch, 0) + 1
        for st in out.values():
            st["duration_seconds"] = r(st["duration_seconds"], 6)
            st.pop("decoded_hashes", None)
        return {k: out[k] for k in sorted(out, key=lambda x: CATEGORY_ORDER.get(x, 99))}

    game_recs = [x for x in audio_assets if x["in_game_audio"]]
    editor_recs = [x for x in audio_assets if not x["in_game_audio"]]

    sr_hist = collections.Counter(str(x["format"]["sample_rate"]) for x in audio_assets)
    ch_hist = collections.Counter(str(x["format"]["channels"]) for x in audio_assets)
    bits_hist = collections.Counter(str(x["format"]["bits_per_sample"]) for x in audio_assets)
    pack_hist = collections.Counter((x["bundle"]["pack"] if x["bundle"] else None) for x in game_recs)
    storage_hist = collections.Counter((x["bundle"]["storage"] if x["bundle"] else None) for x in game_recs)
    residency_hist = collections.Counter(x["fragment"]["residency"] for x in game_recs)
    stream_hist = collections.Counter("stream" if x["fragment"]["chunk_size"] else "ondemand" for x in game_recs)

    summary = {
        "total_assets": len(audio_assets),
        "game_assets": len(game_recs),
        "editor_only_assets": len(editor_recs),
        "wav_total_bytes": sum(x["decoded"]["bytes"] for x in audio_assets),
        "game_wav_bytes": sum(x["decoded"]["bytes"] for x in game_recs),
        "editor_wav_bytes": sum(x["decoded"]["bytes"] for x in editor_recs),
        "raw_pcm_game_bytes": sum(x["raw_bytes"] for x in game_recs),
        "duration_seconds_total": r(sum(raw_durations[x["id"]] for x in audio_assets), 6),
        "duration_seconds_game": r(sum(raw_durations[x["id"]] for x in game_recs), 6),
        "duration_seconds_editor": r(sum(raw_durations[x["id"]] for x in editor_recs), 6),
        "frames_total": sum(x["decoded"]["frames"] for x in audio_assets),
        "frames_game": sum(x["decoded"]["frames"] for x in game_recs),
        "by_category": cat_stats(audio_assets),
        "sample_rates": dict(sorted(sr_hist.items())),
        "channels": dict(sorted(ch_hist.items())),
        "bits_per_sample": dict(sorted(bits_hist.items())),
        "loop_original_true": sum(1 for x in game_recs if x["loop"]["authoritative"]),
        "loop_bundle_hint_true": sum(1 for x in game_recs if x["loop"]["bundle_hint"]),
        "loop_discrepancy_count": len(loop_discrepancies),
        "bundle_audio_entries": len(bm_audio_by_path),
        "bundle_audio_pack_counts": {str(k): v for k, v in sorted(pack_hist.items(), key=lambda kv: str(kv[0]))},
        "bundle_storage_counts": dict(sorted(storage_hist.items())),
        "fragment_residency_counts": dict(sorted(residency_hist.items())),
        "streaming_mode_counts": dict(sorted(stream_hist.items())),
        "controls_count": len(controls),
        "audio_cue_graphs_count": len(b12["sound_cues"]),
        "original_audio_metadata_cues": len(am_doc["data"]["cues"]),
        "original_audio_metadata_distinct_ids": len({cue["id"] for cue in am_doc["data"]["cues"]}),
        "g05_asset_entries": len(g05["assets"]),
        "e03_metadata_only_assets": len(e03.get("metadata_only_assets", [])),
    }

    # Metadata gaps: 4 footstep waves have no embedded soundClass in original metadata,
    # but are variants of SC_MainGame_Serach_FootStep.
    footstep_sc = g05["cues"].get("SC_MainGame_Serach_FootStep", {})
    audio_metadata_gaps = {
        "unresolved_sound_class_in_g05": list(g05["unresolved"].get("unresolved_sound_class", [])),
        "note": g05["unresolved"].get("unresolved_sound_class_note"),
        "resolution": "These four waves are variants of SoundCue SC_MainGame_Serach_FootStep; the SoundCue routes them through SC_SE/SFX.",
        "sound_cue": "soundcue/SC_MainGame_Serach_FootStep",
        "sound_cue_variants": footstep_sc.get("variants", []),
        "sound_cue_nodes": footstep_sc.get("nodes", []),
        "sound_cue_switch": footstep_sc.get("switch", []),
        "source": "data/audio/audio_cue_manifest.json cues.SC_MainGame_Serach_FootStep + data/gameplay/audio_metadata.json",
    }

    original_metadata_passthrough = {
        "sound_cue_original_properties": {
            name: {
                "asset": x.get("asset"),
                "class_name": x.get("className"),
                "properties": x.get("properties", {}),
                "object_count": len(x.get("objects", [])),
            }
            for name, x in sorted(sound_cue_props_by_name.items())
        },
        "metadata_only_assets": e03.get("metadata_only_assets", []),
        "sound_classes": g05["sound_classes"],
        "runtime_mix": g05["mix"],
        "bgm_families": g05["bgm_families"],
        "se_numbered_groups": g05["se_numbered_groups"],
        "name_collisions": g05["name_collisions"],
    }

    audio = {
        "assets": audio_assets,
        "controls": controls,
        "loop_discrepancies": loop_discrepancies,
        "summary": summary,
        "metadata_gaps": audio_metadata_gaps,
        "system": original_metadata_passthrough,
    }
    return audio


def build_video(data):
    vi_doc = data["analysis/video/video_inventory.json"]
    vi_list = vi_doc["movies"]
    vi_by_name = {m["name"]: m for m in vi_list}
    if len(vi_by_name) != len(vi_list):
        raise ValueError("video_inventory contains duplicate movie names")
    u7 = data["analysis/video/video_fragment_uniform720.json"]["entries"]
    pm = data["analysis/video/prepared_movies_manifest.json"]["videos"]
    bm = data["analysis/bundle/manifest.json"]["entries"]
    bm_video = {e["path"]: e for e in bm if e["type"] == "video"}
    if len(u7) != 85 or len(pm) != 85 or len(bm_video) != 85 or len(vi_list) != 85:
        raise ValueError("unexpected video count in source manifests")

    assets = []
    divergences = []
    checks = {
        "bundle_video_entries": len(bm_video),
        "u7_entries": len(u7),
        "e10_entries": len(pm),
        "vi_movies": len(vi_list),
        "u7_bundle_path_hash_size_equal": 0,
        "u7_pm_index_alignment": 0,
        "u7_note_index_filename_action_exact": 0,
        "u7_note_relpath_vs_vi_relative_path_mismatch": 0,
        "u7_note_relpath_basename_matches_vi": 0,
        "vi_unique_name_mapping": 0,
        "pm_source_relpath_matches_vi_pak": 0,
        "pm_input_hash_bytes_matches_vi": 0,
        "pm_filename_matches_vi_name": 0,
        "pm_output_hash_matches_u7": 0,
        "pm_output_hash_differs_from_u7": 0,
        "u7_all_uniform_1280x720": True,
        "u7_dimension_mismatch_indices": [],
        "original_total_bytes": sum(m["data_size"] for m in vi_list),
        "bundle_total_bytes": sum(e["raw_size"] for e in u7),
        "e10_output_total_bytes": sum(p["output"]["bytes"] for p in pm),
    }
    note_path_mismatches = []
    used_vi = set()
    for i, (u, p) in enumerate(zip(u7, pm)):
        name = p["filename"][:-4] if p["filename"].lower().endswith(".mp4") else p["filename"]
        v = vi_by_name.get(name)
        if v is None:
            raise ValueError(f"video {name} missing from video_inventory")
        used_vi.add(name)
        checks["vi_unique_name_mapping"] += 1
        if p.get("index") == i:
            checks["u7_pm_index_alignment"] += 1
        expected_note = f"index {i:02d} {p['category']}/{p['filename']} action=transcode"
        if u.get("note") == expected_note:
            checks["u7_note_index_filename_action_exact"] += 1
        if p["filename"] == v["name"] + ".mp4":
            checks["pm_filename_matches_vi_name"] += 1
        if p["source_relpath"] == v["pak_path_relative_to_mount"]:
            checks["pm_source_relpath_matches_vi_pak"] += 1
        if p["input"]["sha256"] == v["sha256"] and p["input"]["bytes"] == v["data_size"]:
            checks["pm_input_hash_bytes_matches_vi"] += 1
        be = bm_video.get(u["path"])
        if be and be["sha256"] == u["sha256"] and be["raw_size"] == u["raw_size"]:
            checks["u7_bundle_path_hash_size_equal"] += 1
        if (u["meta"]["width"], u["meta"]["height"]) != (1280, 720):
            checks["u7_all_uniform_1280x720"] = False
            checks["u7_dimension_mismatch_indices"].append(i)
        # U7 note relpath is "<Category>/<basename>" flattened vs vi nested relative_path.
        note_parts = u["note"].split()
        note_rel = None
        for part in note_parts:
            if part.endswith(".mp4"):
                note_rel = part
        if note_rel:
            if note_rel == v["relative_path"]:
                pass
            else:
                checks["u7_note_relpath_vs_vi_relative_path_mismatch"] += 1
                note_path_mismatches.append({"index": i, "name": v["name"], "note_relpath": note_rel, "vi_relative_path": v["relative_path"]})
            if note_rel.rsplit("/", 1)[-1] == v["relative_path"].rsplit("/", 1)[-1]:
                checks["u7_note_relpath_basename_matches_vi"] += 1
        same_hash = u["sha256"] == p["output"]["sha256"]
        if same_hash:
            checks["pm_output_hash_matches_u7"] += 1
        else:
            checks["pm_output_hash_differs_from_u7"] += 1
        if u["raw_size"] != (p["output"]["bytes"] if same_hash else -1):
            if same_hash:
                raise ValueError(f"U7/PM matched hash but bytes differ at {i}")
        comp = {
            "container": v["container"].get("format_name"),
            "duration_seconds": v["container"].get("duration_seconds"),
            "bit_rate_bps": v["container"].get("bit_rate_bps"),
            "faststart": v["container"].get("faststart"),
            "major_brand": v["ftyp_box"].get("major_brand"),
            "compatible_brands": v["ftyp_box"].get("compatible_brands"),
        }
        video_stream = {k: v["video"].get(k) for k in (
            "codec_name", "codec_tag", "profile", "level", "level_name", "width", "height", "pix_fmt",
            "bit_depth", "r_frame_rate", "avg_frame_rate", "duration_seconds", "nb_frames", "bit_rate_bps",
            "has_b_frames", "refs", "field_order", "color_range", "color_space", "color_transfer",
            "color_primaries", "chroma_location", "is_avc", "nal_length_size", "encoder_tag")}
        audio_stream = dict(v["audio"])
        rec = {
            "id": u["path"],
            "kind": "video",
            "index": i,
            "name": name,
            "category": v["category"],
            "paths": {
                "bundle_path": u["path"],
                "runtime_path": "/app0/assets/" + u["path"],
                "u7_source_path": u["source"],
                "original_relative_path": v["relative_path"],
                "original_pak_path_relative_to_mount": v["pak_path_relative_to_mount"],
                "original_extracted_cache_relpath": sanitize_machine_paths(v.get("extracted_path")),
                "package_path": v["movie_package_path"],
                "e10_prepared_output_path": p.get("output_relpath"),
                "e10_prepared_app0_path_secondary_only": p.get("app0_path"),
            },
            "source": {
                "companion_uasset": v.get("companion_asset"),
                "ftyp_box": v.get("ftyp_box"),
                "pak_entry": {
                    "encoded_entry_offset_in_index": v.get("encoded_entry_offset_in_index"),
                    "encoded_entry_offset_in_file": v.get("encoded_entry_offset_in_file"),
                    "encoded_entry_bits": v.get("encoded_entry_bits"),
                    "entry_header_offset": v.get("entry_header_offset"),
                    "entry_header_size": v.get("entry_header_size"),
                    "data_offset": v.get("data_offset"),
                    "data_size": v.get("data_size"),
                    "compression": v.get("compression"),
                    "encrypted": v.get("encrypted"),
                    "local_header_verified": v.get("local_header_verified"),
                },
            },
            "bundle": {
                "path": u["path"],
                "type": u["type"],
                "format": u["format"],
                "source": u["source"],
                "storage": u["storage"],
                "residency": u["residency"],
                "priority": u["priority"],
                "align": u["align"],
                "codec": u["codec"],
                "meta": u["meta"],
                "sha256": u["sha256"],
                "raw_size": u["raw_size"],
                "note": u["note"],
                "runtime_path": "/app0/assets/" + u["path"],
            },
            "original": {
                "sha256": v["sha256"],
                "bytes": v["data_size"],
                "container": comp,
                "video": video_stream,
                "audio": audio_stream,
            },
            "e10_secondary_policy": {
                "action": p["action"],
                "e04_action": p.get("e04_action"),
                "e04_reasons": p.get("e04_reasons"),
                "output": p["output"],
                "verify": p.get("verify"),
                "output_hash_equals_bundle": same_hash,
                "dimensions_differ_from_bundle": (
                    (p["output"].get("width"), p["output"].get("height")) != (u["meta"]["width"], u["meta"]["height"])
                ),
            },
            "hash_matches_bundle": True,
            "association": v.get("association"),
            "references": {
                "referenced_by": v.get("referenced_by", []),
                "reference_details": v.get("reference_details", []),
            },
            "ps4_playback": v.get("ps4_playback"),
        }
        assets.append(rec)
        if not same_hash:
            div = {
                "index": i,
                "video_id": u["path"],
                "name": name,
                "category": v["category"],
                "u7_bundle_sha256": u["sha256"],
                "u7_bundle_bytes": u["raw_size"],
                "u7_dims": [u["meta"]["width"], u["meta"]["height"]],
                "e10_action": p["action"],
                "e10_output_sha256": p["output"]["sha256"],
                "e10_output_bytes": p["output"]["bytes"],
                "e10_output_dims": [p["output"].get("width"), p["output"].get("height")],
                "e10_output_equals_original_input": bool(
                    p["output"]["sha256"] == p["input"]["sha256"] and p["output"]["bytes"] == p["input"]["bytes"]
                ),
                "reason": (
                    "e10 secondary action is copy/remux_faststart rather than transcode; it retains or remuxes "
                    "the original-dimension stream, whereas x10 uniform720/bundle is a 1280x720 H.264/AAC transcode. "
                    "Bundle/U7 is authoritative for the PS4 runtime asset; e10 hashes are retained only as secondary evidence."
                ),
            }
            divergences.append(div)
    if len(used_vi) != 85:
        raise ValueError(f"not all vi movies mapped: {85 - len(used_vi)}")

    by_cat = {}
    for rec in assets:
        c = rec["category"]
        st = by_cat.setdefault(c, {"count": 0, "original_bytes": 0, "bundle_bytes": 0, "duration_seconds": 0.0})
        st["count"] += 1
        st["original_bytes"] += rec["original"]["bytes"]
        st["bundle_bytes"] += rec["bundle"]["raw_size"]
        st["duration_seconds"] += rec["original"]["container"]["duration_seconds"] or 0.0
    for st in by_cat.values():
        st["duration_seconds"] = r(st["duration_seconds"], 6)
    dims_orig = collections.Counter(f"{rec['original']['video']['width']}x{rec['original']['video']['height']}" for rec in assets)
    dims_bundle = collections.Counter(f"{rec['bundle']['meta']['width']}x{rec['bundle']['meta']['height']}" for rec in assets)
    fps_orig = collections.Counter(rec["original"]["video"]["avg_frame_rate"] for rec in assets)
    fps_bundle = collections.Counter(str(rec["bundle"]["meta"]["fps"]) for rec in assets)
    profiles = collections.Counter(
        f"{rec['original']['video']['codec_name']}/{rec['original']['video']['profile']}/{rec['original']['video']['pix_fmt']}"
        for rec in assets
    )
    audio_hist = collections.Counter(
        (f"{rec['original']['audio'].get('codec_name')}/{rec['original']['audio'].get('profile')} "
         f"{rec['original']['audio'].get('sample_rate_hz')}Hz {rec['original']['audio'].get('channels')}ch")
        if rec["original"]["audio"].get("present") else "none"
        for rec in assets
    )
    e10_actions = collections.Counter(p["action"] for p in pm)
    summary = {
        "movie_count": len(assets),
        "original_bytes": sum(rec["original"]["bytes"] for rec in assets),
        "bundle_bytes": sum(rec["bundle"]["raw_size"] for rec in assets),
        "e10_secondary_output_bytes": sum(p["output"]["bytes"] for p in pm),
        "original_duration_seconds": r(sum(rec["original"]["container"]["duration_seconds"] for rec in assets), 6),
        "original_video_frames": sum(rec["original"]["video"]["nb_frames"] for rec in assets),
        "by_category": {k: by_cat[k] for k in sorted(by_cat)},
        "original_resolutions": dict(sorted(dims_orig.items())),
        "bundle_resolutions": dict(sorted(dims_bundle.items())),
        "original_fps": dict(sorted(fps_orig.items())),
        "bundle_fps": dict(sorted(fps_bundle.items())),
        "original_video_profiles": dict(sorted(profiles.items())),
        "original_audio_tracks": {str(k): v for k, v in sorted(audio_hist.items(), key=lambda kv: str(kv[0]))},
        "audio_present": sum(1 for rec in assets if rec["original"]["audio"].get("present")),
        "audio_absent": sum(1 for rec in assets if not rec["original"]["audio"].get("present")),
        "e10_secondary_actions": dict(sorted(e10_actions.items())),
        "policy_divergence_count": len(divergences),
        "reference_edges": vi_doc["reference_scan"]["total_reference_edges_movie_to_package"],
        "movies_with_reference": vi_doc["reference_scan"]["movies_with_at_least_one_reference"],
    }
    checks["u7_pm_index_alignment"] = sum(1 for i, p in enumerate(pm) if p.get("index") == i)
    mapping_validation = {
        "checks": checks,
        "note_path_mismatch_count": len(note_path_mismatches),
        "note_path_mismatches": note_path_mismatches,
        "all_checks_expected": {
            "u7_bundle_path_hash_size_equal": 85,
            "u7_pm_index_alignment": 85,
            "u7_note_index_filename_action_exact": 85,
            "u7_note_relpath_vs_vi_relative_path_mismatch": 17,
            "u7_note_relpath_basename_matches_vi": 85,
            "vi_unique_name_mapping": 85,
            "pm_source_relpath_matches_vi_pak": 85,
            "pm_input_hash_bytes_matches_vi": 85,
            "pm_filename_matches_vi_name": 85,
            "pm_output_hash_matches_u7": 66,
            "pm_output_hash_differs_from_u7": 19,
        },
    }
    return {
        "assets": assets,
        "summary": summary,
        "mapping_validation": mapping_validation,
        "policy_divergences": divergences,
        "bundle_fragment": {
            "schema": data["analysis/video/video_fragment_uniform720.json"].get("schema"),
            "producer": data["analysis/video/video_fragment_uniform720.json"].get("producer"),
            "notes": data["analysis/video/video_fragment_uniform720.json"].get("notes"),
            "entry_count": len(u7),
            "total_bytes": sum(u["raw_size"] for u in u7),
        },
        "sources_summary": {
            "vi_schema": vi_doc.get("schema"),
            "vi_playback": vi_doc.get("playback"),
            "vi_summary": vi_doc.get("summary"),
            "e10_policy": data["analysis/video/prepared_movies_manifest.json"].get("policy"),
            "e10_summary": data["analysis/video/prepared_movies_manifest.json"].get("summary"),
        },
    }


def build_flipbooks(data):
    fb = data["analysis/flipbooks/flipbook_manifest.json"]
    recs = []
    for src in fb["flipbooks"]:
        rec = dict(src)
        asset_name = src["asset_name"]
        rec["manifest_id"] = src.get("id")
        rec["id"] = f"flipbook/{asset_name}"
        rec["kind"] = "flipbook"
        rec["canonical_asset_path"] = src["asset_path"]
        rec["duration_seconds_float"] = r(src["duration_seconds"]["num"] / src["duration_seconds"]["den"], 6)
        rec["source_webp_sha256"] = src["source"]["webp_sha256"]
        rec["source_webp_bytes"] = src["source"]["webp_bytes"]
        rec["atlas_page_count"] = src["atlas"]["page_count"]
        recs.append(rec)
    recs.sort(key=lambda x: (x["group"], x["category"], x["asset_name"]))
    if len(recs) != 74 or len({x["asset_name"] for x in recs}) != 74:
        raise ValueError("unexpected flipbook count or duplicate asset_name")
    by_cat = collections.Counter(x["category"] for x in recs)
    by_group = collections.Counter(x["group"] for x in recs)
    summary = {
        "flipbook_count": len(recs),
        "playback_frames": sum(x["frame_count"] for x in recs),
        "unique_frames_manifest": fb["summary"].get("unique_frames"),
        "atlas_pages": sum(x["atlas"]["page_count"] for x in recs),
        "source_webp_bytes": sum(x["source"]["webp_bytes"] for x in recs),
        "atlas_raw_bytes": sum(p["bytes"] for x in recs for p in x["atlas"]["pages"]),
        "by_group": dict(sorted(by_group.items())),
        "by_category": dict(sorted(by_cat.items())),
        "groups": fb["summary"].get("groups"),
        "categories": fb["summary"].get("categories"),
        "fps_values": fb["summary"].get("fps_values"),
        "fps_histogram": fb["summary"].get("fps_histogram"),
        "loop_true": sum(1 for x in recs if x["loop"]),
        "loop_false": sum(1 for x in recs if not x["loop"]),
        "loop_source_histogram": dict(sorted(collections.Counter(x["loop_source"] for x in recs).items())),
        "fam_bound_flipbooks": sum(1 for x in recs if x.get("fam_bindings")),
        "default_material_histogram": {
            str(k): v for k, v in sorted(collections.Counter(x.get("default_material") for x in recs).items(), key=lambda kv: str(kv[0]))
        },
        "zlib_pages": sum(1 for x in recs for p in x["atlas"]["pages"] if p.get("codec") == "zlib"),
        "stored_pages": sum(1 for x in recs for p in x["atlas"]["pages"] if p.get("codec") != "zlib"),
        "duration_seconds_total": r(sum(x["duration_seconds_float"] for x in recs), 6),
    }
    return {
        "assets": recs,
        "summary": summary,
        "manifest_meta": {
            "schema": fb.get("schema"),
            "generator": fb.get("generator"),
            "pillow": fb.get("pillow"),
            "fragment": fb.get("fragment"),
        },
    }


def audio_descriptor(rec):
    bundle = rec.get("bundle")
    frag = rec.get("fragment")
    fmt = rec["format"]
    fmt_desc = f"wav/{fmt['decoded_codec']} {fmt['sample_rate']}Hz {fmt['channels']}ch {fmt['bits_per_sample']}-bit"
    return {
        "id": rec["id"],
        "kind": "audio",
        "category": rec["category"],
        "name": rec["name"],
        "asset_id": rec["asset_id"],
        "scope": rec["scope"],
        "in_game_audio": rec["in_game_audio"],
        "path": bundle["path"] if bundle else rec["source"]["e03_path"],
        "runtime_path": bundle.get("runtime_path") if bundle else None,
        "decoded_output_path": rec["source"]["e03_path"],
        "source_asset_path": rec["source"]["asset_path"],
        "sha256": rec["hashes"]["decoded_wav_sha256"],
        "hashes": rec["hashes"],
        "bytes": rec["bytes"],
        "raw_bytes": rec["raw_bytes"],
        "duration_seconds": rec["duration_seconds"],
        "duration_ms": rec["duration_ms"],
        "format": fmt_desc,
        "sample_rate": fmt["sample_rate"],
        "channels": fmt["channels"],
        "bits_per_sample": fmt["bits_per_sample"],
        "loop": rec["loop"]["authoritative"],
        "loop_bundle_hint": rec["loop"]["bundle_hint"],
        "loop_discrepancy": rec["loop"]["discrepancy"],
        "sound_class": rec["sound_class"],
        "bus": rec["bus"],
        "bus_gain": rec["bus_gain"],
        "bundle_storage": bundle.get("storage") if bundle else None,
        "bundle_pack": bundle.get("pack") if bundle else None,
        "residency": frag.get("residency") if frag else None,
        "streaming_chunks": bool(frag.get("chunk_size")) if frag else False,
    }


def video_descriptor(rec):
    v = rec["original"]["video"]
    a = rec["original"]["audio"]
    return {
        "id": rec["id"],
        "kind": "video",
        "index": rec["index"],
        "name": rec["name"],
        "category": rec["category"],
        "path": rec["paths"]["bundle_path"],
        "runtime_path": rec["paths"]["runtime_path"],
        "original_pak_path": rec["paths"]["original_pak_path_relative_to_mount"],
        "package_path": rec["paths"]["package_path"],
        "sha256": rec["bundle"]["sha256"],
        "input_sha256": rec["original"]["sha256"],
        "bytes": rec["bundle"]["raw_size"],
        "original_bytes": rec["original"]["bytes"],
        "duration_seconds": rec["original"]["container"]["duration_seconds"],
        "format": (
            f"mp4/{rec['bundle']['format']} {rec['bundle']['meta']['width']}x{rec['bundle']['meta']['height']} "
            f"{rec['bundle']['meta']['fps']}fps {rec['bundle']['meta']['video_codec']}"
            + (f"+{rec['bundle']['meta'].get('audio_codec')}" if rec["bundle"]["meta"].get("has_audio") else " no-audio")
        ),
        "width": rec["bundle"]["meta"]["width"],
        "height": rec["bundle"]["meta"]["height"],
        "fps": rec["bundle"]["meta"]["fps"],
        "original_width": v["width"],
        "original_height": v["height"],
        "original_fps": v["avg_frame_rate"],
        "audio": {
            "present": a.get("present"),
            "codec": a.get("codec_name"),
            "profile": a.get("profile"),
            "sample_rate_hz": a.get("sample_rate_hz"),
            "channels": a.get("channels"),
        },
        "loop": None,
        "loop_policy": "caller/media-player options (MediaPlayerOptions.Loop or PlayFullscreenFlipbook.Loop); video asset itself has no loop flag",
        "e10_action": rec["e10_secondary_policy"]["action"],
        "e10_hash_equals_bundle": rec["e10_secondary_policy"]["output_hash_equals_bundle"],
    }


def flipbook_descriptor(rec):
    return {
        "id": rec["id"],
        "kind": "flipbook",
        "name": rec["asset_name"],
        "category": rec["category"],
        "group": rec["group"],
        "path": rec["asset_path"],
        "sha256": rec["source"]["webp_sha256"],
        "bytes": rec["source"]["webp_bytes"],
        "duration_seconds": rec["duration_seconds_float"],
        "fps": rec["fps"]["num"] / rec["fps"]["den"],
        "frame_count": rec["frame_count"],
        "format": (
            f"webp-vp8x-anim {rec['canvas']['width']}x{rec['canvas']['height']} -> "
            f"{rec['pixel_format']} zlib atlas {rec['atlas']['page_count']} page(s)"
        ),
        "loop": rec["loop"],
        "loop_source": rec["loop_source"],
        "default_material": rec.get("default_material"),
        "fam_binding_count": len(rec.get("fam_bindings", [])),
        "atlas_pages": [
            {"page": p["page"], "width": p["width"], "height": p["height"], "bytes": p["bytes"],
             "sha256": p["sha256"], "codec": p["codec"]}
            for p in rec["atlas"]["pages"]
        ],
    }


def build_catalog(data, audio, video, flipbooks):
    catalog = {}
    for rec in audio["assets"]:
        if rec["id"] in catalog:
            raise ValueError(f"duplicate catalog id {rec['id']}")
        catalog[rec["id"]] = audio_descriptor(rec)
    for rec in video["assets"]:
        if rec["id"] in catalog:
            raise ValueError(f"duplicate catalog id {rec['id']}")
        catalog[rec["id"]] = video_descriptor(rec)
    for rec in flipbooks["assets"]:
        if rec["id"] in catalog:
            raise ValueError(f"duplicate catalog id {rec['id']}")
        catalog[rec["id"]] = flipbook_descriptor(rec)

    b12 = data["analysis/audio/audio_cues.json"]
    g05 = data["data/audio/audio_cue_manifest.json"]
    for sc in b12["sound_cues"]:
        name = sc["cue"]
        cid = f"soundcue/{name}"
        gcue = g05["cues"].get(name, {})
        variants = list(gcue.get("variants", []))
        for vid in variants:
            if vid not in catalog or catalog[vid]["kind"] != "audio":
                raise ValueError(f"sound cue {name} variant missing in catalog: {vid}")
        catalog[cid] = {
            "id": cid,
            "kind": "sound_cue",
            "name": name,
            "path": sc["path"],
            "sha256": None,
            "bytes": None,
            "duration_seconds": None,
            "format": "soundcue_graph (expands to SoundWave variants)",
            "loop": None,
            "mode": gcue.get("mode"),
            "bus": gcue.get("bus"),
            "category": gcue.get("cat"),
            "variants": variants,
            "variant_asset_ids": variants,
            "nodes": gcue.get("nodes", []),
            "switch_params": gcue.get("switch", []),
            "cs_refs": gcue.get("cs_refs", []),
        }
    return catalog


class RefIndex:
    def __init__(self, catalog):
        self.catalog = catalog
        self.refs = {cid: [] for cid in catalog}

    def add(self, cid, ref):
        if cid not in self.refs:
            raise ValueError(f"reference to unknown catalog id {cid}: {ref}")
        self.refs[cid].append(ref)

    def finish(self):
        out = {}
        used = 0
        for cid in sorted(self.refs):
            seen = {}
            for ref in self.refs[cid]:
                key = json.dumps(ref, ensure_ascii=False, sort_keys=True)
                seen[key] = ref
            ordered = [seen[k] for k in sorted(seen)]
            if ordered:
                used += 1
            d = self.catalog[cid]
            out[cid] = {
                "kind": d["kind"],
                "name": d["name"],
                "ref_count": len(ordered),
                "references": ordered,
            }
        return out, used


class Resolver:
    def __init__(self, data, audio, video, flipbooks, catalog):
        self.data = data
        self.audio = audio
        self.video = video
        self.flipbooks = flipbooks
        self.catalog = catalog
        self.audio_by_source = {}
        for rec in audio["assets"]:
            if rec["in_game_audio"]:
                self.audio_by_source[rec["source"]["asset_path"]] = rec["id"]
        self.audio_by_name = {}
        for rec in audio["assets"]:
            if rec["in_game_audio"]:
                self.audio_by_name.setdefault(rec["name"], []).append(rec["id"])
        self.soundcue_by_path = {}
        self.soundcue_by_name = {}
        for cid, d in catalog.items():
            if d["kind"] == "sound_cue":
                self.soundcue_by_path[d["path"]] = cid
                self.soundcue_by_name[d["name"]] = cid
        self.video_by_package = {rec["paths"]["package_path"]: rec["id"] for rec in video["assets"]}
        self.video_by_name = {rec["name"]: rec["id"] for rec in video["assets"]}
        self.flip_by_path = {rec["asset_path"]: rec["id"] for rec in flipbooks["assets"]}
        self.flip_by_name = {rec["asset_name"]: rec["id"] for rec in flipbooks["assets"]}
        self.comic_by_asset = {}
        for a in data["analysis/gameplay/extracted/ui/comic_movies.json"]["assets"]:
            self.comic_by_asset[strip_package_suffix(a["asset"])] = a
        fam = data["analysis/gameplay/fam_animations.json"]
        self.fam = fam
        self.fam_by_pkg = {a["package_path"]: a for a in fam["animations"]["animations"]}
        self.fam_by_name = {a["name"]: a for a in fam["animations"]["animations"]}
        self.chooser_table = fam["choosers"]["tables"]["CT_MovieSource_Fam_V3"]
        self.tag_candidates = self._build_tag_candidates(self.chooser_table)
        self.anim_target_cache = {}
        # Validate all 72 animation data assets resolve to at least one AV asset.
        for a in fam["animations"]["animations"]:
            ids = self.anim_target_ids(a)
            if not ids:
                raise ValueError(f"fam animation has no AV targets: {a['name']}")
        # Validate chooser candidate DAs exist in the animation inventory.
        for tag, paths in self.tag_candidates.items():
            for p in paths:
                if p not in self.fam_by_pkg:
                    raise ValueError(f"chooser tag {tag} candidate animation missing: {p}")

    def _build_tag_candidates(self, table):
        root = table["root"]
        out = {}
        subtables = table["subtables"]
        for row in root["rows"]:
            tags = ((row.get("cells") or {}).get("tags") or {}).get("tags") or []
            if row.get("result_kind") == "asset":
                paths = [row["result_path"]]
            elif row.get("result_kind") == "chooser":
                sub_name = row["result"].split(":", 1)[1] if ":" in row["result"] else row["result"]
                sub = subtables.get(sub_name)
                if sub is None:
                    raise ValueError(f"chooser subtable missing: {sub_name}")
                paths = sorted({r["result_path"] for r in sub["rows"] if r.get("result_kind") == "asset"})
            else:
                raise ValueError(f"unexpected chooser result kind: {row.get('result_kind')}")
            for tag in tags:
                out.setdefault(tag, set()).update(paths)
        return {tag: sorted(paths) for tag, paths in sorted(out.items())}

    def anim_target_ids(self, anim):
        name = anim["name"]
        if name in self.anim_target_cache:
            return self.anim_target_cache[name]
        ids = set()
        if anim["backend"] == "media":
            fn = (anim.get("media") or {}).get("mp4_filename")
            if not fn:
                raise ValueError(f"media fam animation missing mp4_filename: {name}")
            vname = fn[:-4] if fn.lower().endswith(".mp4") else fn
            vid = self.video_by_name.get(vname)
            if not vid:
                raise ValueError(f"fam animation media mp4 not in video inventory: {name} -> {fn}")
            ids.add(vid)
        elif anim["backend"] == "flipbook":
            fb = anim.get("flipbook") or {}
            for side in ("front", "back"):
                p = fb.get(f"{side}_path")
                if p:
                    fid = self.flipbook_target(p)
                    if not fid:
                        raise ValueError(f"fam animation flipbook unresolved: {name} {side} {p}")
                    ids.add(fid)
        else:
            raise ValueError(f"unknown fam animation backend: {anim['backend']}")
        out = sorted(ids)
        self.anim_target_cache[name] = out
        return out

    def audio_target(self, path):
        """Resolve a Sound asset path or SoundCue path to catalog id (or None)."""
        if not path:
            return None
        s = strip_package_suffix(path)
        if s in self.soundcue_by_path:
            return self.soundcue_by_path[s]
        if s in self.audio_by_source:
            return self.audio_by_source[s]
        bn = s.rsplit("/", 1)[-1]
        if bn in self.soundcue_by_name:
            return self.soundcue_by_name[bn]
        if s in self.catalog:
            return s
        name = bn
        hits = self.audio_by_name.get(name, [])
        if len(hits) == 1:
            return hits[0]
        return None

    def expand_ids(self, target_id):
        if not target_id:
            return []
        d = self.catalog.get(target_id)
        if d and d["kind"] == "sound_cue":
            return [target_id] + list(d["variant_asset_ids"])
        return [target_id]

    def video_target(self, path):
        if not path:
            return None
        s = strip_package_suffix(path)
        if s in self.video_by_package:
            return self.video_by_package[s]
        bn = s.rsplit("/", 1)[-1]
        if bn in self.video_by_name:
            return self.video_by_name[bn]
        while bn.endswith("_"):
            bn = bn[:-1]
            if bn in self.video_by_name:
                return self.video_by_name[bn]
        return None

    def flipbook_target(self, path):
        if not path:
            return None
        s = strip_package_suffix(path)
        if s in self.flip_by_path:
            return self.flip_by_path[s]
        bn = s.rsplit("/", 1)[-1]
        return self.flip_by_name.get(bn)

    def fam_target(self, path):
        return self.fam_by_pkg.get(strip_package_suffix(path))

    def comic_record(self, path):
        return self.comic_by_asset.get(strip_package_suffix(path))

    def comic_video_id(self, record):
        ms = (((record.get("properties") or {}).get("FamAnimationData") or {}).get("MediaSource") or {}).get("asset")
        return self.video_target(ms), ms

    def comic_options(self, record):
        fam = (record.get("properties") or {}).get("FamAnimationData") or {}
        mpo = fam.get("MediaPlayerOptions") or {}
        return {
            "loop_mode": mpo.get("Loop"),
            "play_on_open": mpo.get("PlayOnOpen"),
            "track_selection": mpo.get("TrackSelection"),
            "seek_time": mpo.get("SeekTime"),
            "seek_time_type": mpo.get("SeekTimeType"),
            "tracks": mpo.get("Tracks"),
            "tracks_by_language": mpo.get("TracksByLanguage"),
            "reopen_on_replay": fam.get("bReopenOnReplay"),
        }


def norm_compact_paths(v):
    """Collect sorted /Game paths from a raw decoded property tree."""
    out = set()
    collect_asset_paths(v, out)
    return sorted(out)


def extract_text_ref(v):
    """Extract (table_id, key) from a localized string / StringTableEntry property."""
    if not isinstance(v, dict):
        return None
    if isinstance(v.get("key"), str) and isinstance(v.get("table_id"), str):
        return v["table_id"], v["key"]
    if isinstance(v.get("instanced_struct"), dict):
        return extract_text_ref(v["instanced_struct"].get("properties", {}))
    for val in v.values():
        got = extract_text_ref(val)
        if got:
            return got
    return None


def build_text_voice_links(data, catalog, refs):
    tx = data["data/gameplay/text.json"]["data"]["tables"]
    voice_ids = {cid for cid, d in catalog.items() if d["kind"] == "audio" and d.get("category") == "voice"}
    voice_names = {cid.split("/", 1)[1]: cid for cid in voice_ids}
    links = []
    lookup = {}
    tables_summary = {}
    all_keys = set()
    for t in tx:
        table_name = t["name"]
        linked = 0
        for ent in t["entries"]:
            key = ent["key"]
            all_keys.add(key)
            if key in voice_names:
                vid = voice_names[key]
                rec = {
                    "table": table_name,
                    "key": key,
                    "voice_id": vid,
                    "text_languages": sorted((ent.get("texts") or {}).keys()),
                    "target_ids": [vid],
                    "resolution": "exact_text_key_equals_voice_asset_name",
                }
                links.append(rec)
                lookup[(table_name, key)] = vid
                refs.add(vid, {"source": "text", "table": table_name, "key": key, "role": "voice_line"})
                linked += 1
        tables_summary[table_name] = {
            "entry_count": len(t["entries"]),
            "voice_links": linked,
        }
    links.sort(key=lambda x: (x["table"], x["key"]))
    if len(links) != 698 or len(lookup) != 698:
        raise ValueError(f"unexpected text voice link count: {len(links)}/{len(lookup)}")
    return {
        "link_count": len(links),
        "distinct_voice_assets": len({x["voice_id"] for x in links}),
        "by_table": {k: tables_summary[k] for k in sorted(tables_summary)},
        "links": links,
        "unmatched_voice_assets": sorted(vid for vid in voice_ids if vid.split("/", 1)[1] not in all_keys),
    }, lookup


SCRIPT_CUE_COMMANDS = list(SCRIPT_AV_COMMANDS) + [
    "PreloadFamTrickCutIn", "CountUpFamAlcoholMax", "ShowBoardPlayerAlcoholMaxPreview",
    "WaitPickKeyItems", "ShowDeathCall", "VanishActor", "BreakAllGlasses",
]


def _resolve_script_cue(short, raw, norm, asset, exp, res, text_lookup, text_keys, labels, ctx):
    """Resolve one EventScript AV command to catalog target ids and metadata."""
    def pth(name):
        return extract_path(raw.get(name))

    targets = []
    metadata = {}
    status = "resolved"
    method = ""
    notes = None

    if short == "PlaySE":
        path = pth("Sound")
        tid = res.audio_target(path)
        targets = res.expand_ids(tid)
        status = "resolved" if tid else "unresolved_target"
        method = "SoundWave asset path -> audio id"
        metadata = {
            "sound_path": path,
            "name_label": raw.get("Name"),
            "loop_override": raw.get("Loop"),
            "target_loop": {t: res.catalog[t].get("loop") for t in targets},
            "volume": "no Volume property serialized in EventScript exports; runtime SoundClass bus gain",
            "transition": "no fade property serialized in EventScript exports",
        }
    elif short == "PlayBGM":
        path = pth("Sound")
        tid = res.audio_target(path)
        targets = res.expand_ids(tid)
        status = "resolved_sound_cue_expanded" if (tid and res.catalog[tid]["kind"] == "sound_cue") else ("resolved" if tid else "unresolved_target")
        method = "Sound property -> SoundWave or SoundCue variant expansion"
        metadata = {
            "sound_path": path,
            "sound_cue_id": tid if (tid and res.catalog[tid]["kind"] == "sound_cue") else None,
            "expanded_asset_ids": [t for t in targets if res.catalog[t]["kind"] == "audio"],
            "fade_in_seconds": raw.get("FadeInTime"),
            "fade_out_seconds": raw.get("FadeOutTime"),
            "keep_after_script_end": raw.get("bKeepAfterScriptEnd"),
            "target_loop": {t: res.catalog[t].get("loop") for t in targets},
            "volume": "runtime BGM bus gain (runtime_mix.buses.BGM) and fade envelope; no Volume property serialized in EventScript exports",
            "transition": "fade_in_seconds / fade_out_seconds when present; omitted values use runtime defaults (not serialized)",
        }
    elif short == "StopSE":
        label = raw.get("Name")
        targets = sorted(labels.get(label, []))
        status = "resolved" if targets else "unresolved_name"
        method = "Name label matched against PlaySE Name labels in EventScripts"
        metadata = {
            "name_label": label,
            "label_targets": targets,
            "fade_out_seconds": raw.get("FadeOutTime"),
            "transition": "fade_out_seconds (StopSE exposes fade-out)",
        }
    elif short == "StopBGM":
        metadata = {
            "fade_out_seconds": raw.get("FadeOutTime"),
            "transition": "fade_out_seconds when present; omitted value uses runtime default (not serialized)",
            "volume": "runtime BGM bus gain",
        }
        method = "BGM transport control; stops current BGM slot, no asset property"
        status = "resolved_control"
    elif short == "SetBGMVolume":
        metadata = {
            "volume": raw.get("Volume"),
            "duration_seconds": raw.get("Duration"),
            "transition": "linear/fade duration when Duration is present; omitted duration uses runtime default (not serialized)",
            "volume_effect": "sets BGM bus gain (normalized 0..1 scale serialized as FloatProperty where present)",
        }
        method = "BGM volume control; no asset target"
        status = "resolved_control"
    elif short == "SetChallengeBGMLevel":
        metadata = {
            "level": raw.get("Level"),
            "volume": "runtime challenge BGM level mapping (not serialized in this manifest)",
            "transition": "runtime challenge layering/crossfade policy",
        }
        method = "challenge BGM intensity control; no asset target"
        status = "resolved_control"
    elif short == "ClearVoiceEffect":
        metadata = {
            "volume": "runtime Voice bus gain restored to mix value",
            "transition": "clears active voice effect profile",
        }
        method = "voice-effect control; no asset target"
        status = "resolved_control"
    elif short == "SetVoiceEffect":
        profile = raw.get("Profile")
        metadata = {
            "profile": profile,
            "candidate_control_ids": ["voiceeffect/SMX_VoiceAbyss_Reflections", "voiceeffect/SMX_VoiceAbyss_Reverb"],
            "candidate_preset_ids": ["voiceeffect/SEP_VoiceAbyss_Reflections", "voiceeffect/SEP_VoiceAbyss_Reverb", "voiceeffect/SEP_VoiceAbyss_ReverbBand"],
            "transition": "voice effect applied/cleared by ClearVoiceEffect",
        }
        status = "unresolved_profile_mapping"
        method = "Profile string has no exact serialized SoundMix/preset mapping in decoded scripts; SoundMix assets are the likely targets"
        notes = "Profile 'Abyss' likely selects one of the SMX_VoiceAbyss_* SoundMix assets, but exact asset mapping requires Blueprint/runtime trace."
        ctx["set_voice_effect"].append({
            "script": asset["event_script_relative_path"],
            "export_index": exp["export_index"],
            "profile": profile,
        })
    elif short in ("WaitMovieTime",):
        metadata = {"seconds": raw.get("Seconds"), "transition": "waits playback clock"}
        method = "movie transport timing control; no asset target"
        status = "resolved_control"
    elif short in ("WaitFullscreenMovie", "HideFullscreenMovie", "PauseMovie", "StopMovie"):
        metadata = {"transport": short}
        method = "movie transport control; no asset property"
        status = "resolved_control"
    elif short == "StopFullscreenFlipbook":
        metadata = {"transport": "stop fullscreen flipbook", "transition": "none"}
        method = "flipbook transport control; no asset property"
        status = "resolved_control"
    elif short in ("PlayMovie", "PreloadMovie"):
        path = pth("Movie")
        rec = res.comic_record(path)
        if rec:
            vid, ms = res.comic_video_id(rec)
            targets = [vid] if vid else []
            opts = res.comic_options(rec)
            metadata = {
                "data_asset_path": strip_package_suffix(path),
                "media_source_asset_path": ms,
                "media_player_options": opts,
                "loop_control": opts.get("loop_mode"),
                "transition": "comic media-player transition/reopen governed by MediaPlayerOptions and bReopenOnReplay",
                "volume": "embedded AAC track through runtime media player volume; no command volume property",
                "preload_only": short == "PreloadMovie",
            }
            method = "Movie -> DA_ComicMovie_* -> FamAnimationData.MediaSource -> video"
            status = "resolved_comic_data_asset" if vid else "unresolved_target"
        else:
            vid = res.video_target(path)
            targets = [vid] if vid else []
            metadata = {"media_source_asset_path": path, "preload_only": short == "PreloadMovie",
                        "transition": "direct movie reference; no serialized options on command"}
            method = "Movie -> direct video package"
            status = "resolved" if vid else "unresolved_target"
    elif short == "PlayFullscreenMovie":
        path = pth("Movie")
        vid = res.video_target(path)
        targets = [vid] if vid else []
        metadata = {
            "movie_path": path,
            "wait": raw.get("Wait"),
            "chroma_key": raw.get("ChromaKey"),
            "keep_on_end": raw.get("KeepOnEnd"),
            "transition": "fullscreen playback; Wait/KeepOnEnd control handoff; ChromaKey composites over scene",
            "volume": "embedded AAC track; no command volume property",
        }
        method = "Movie -> direct video package"
        status = "resolved" if vid else "unresolved_target"
    elif short == "PlaySkillMovie":
        path = pth("Movie")
        vid = res.video_target(path)
        targets = [vid] if vid else []
        metadata = {
            "movie_path": path,
            "script_path": pth("Script"),
            "transition": "skill movie playback; optional follow-up script",
            "volume": "embedded AAC track; no command volume property",
        }
        method = "Movie -> direct video package (skill item SkillVideo naming alias handled by resolver)"
        status = "resolved" if vid else "unresolved_target"
    elif short in ("PlayFamTrickCutIn", "PreloadFamTrickCutIn"):
        table_path = pth("Table")
        ent = data = ctx["fam_trick_cutin"]
        table_entries = data["entries"]
        table_ids = []
        key_map = {}
        for item in table_entries:
            fid = res.flipbook_target(item["asset_path"])
            key_map[item["key"]] = fid
            if fid:
                table_ids.append(fid)
        targets = sorted(set(x for x in table_ids if x))
        metadata = {
            "table_asset_path": strip_package_suffix(table_path) if table_path else None,
            "table_entries": key_map,
            "transition": "trick cut-in flipbook selected by runtime trick key; full table candidate set listed",
            "preload_only": short == "PreloadFamTrickCutIn",
        }
        method = "Table -> DA_FamTrickCutIn -> 9 flipbook assets"
        status = "resolved_table_candidates" if targets else "unresolved_target"
    elif short in ("PlayFullscreenFlipbook",):
        path = pth("Flipbook")
        fid = res.flipbook_target(path)
        targets = [fid] if fid else []
        metadata = {
            "flipbook_path": path,
            "requested_loop": raw.get("Loop"),
            "opacity": raw.get("Opacity"),
            "fade_in_seconds": raw.get("FadeIn"),
            "fade_out_seconds": raw.get("FadeOut"),
            "height": raw.get("Height"),
            "transition": "fade in/out and opacity overrides on fullscreen flipbook",
        }
        method = "Flipbook -> flipbook manifest asset path"
        status = "resolved" if fid else "unresolved_target"
    elif short == "ShowComicFlipbook":
        path = pth("Flipbook")
        fid = res.flipbook_target(path)
        targets = [fid] if fid else []
        metadata = {
            "flipbook_path": path,
            "fade_seconds": raw.get("FadeSeconds"),
            "center": raw.get("Center"),
            "height": raw.get("Height"),
            "transition": "comic flipbook fade/placement (FadeSeconds omitted means immediate or runtime default)",
        }
        method = "Flipbook -> flipbook manifest asset path"
        status = "resolved" if fid else "unresolved_target"
    elif short in ("PlayFamAnim", "PlaySearchFamAnim", "PlayFamAnimNoVoice", "PlayFamAnimKeepCamera", "PreloadFamAnim"):
        anim_val = raw.get("Anim")
        path = extract_path(anim_val)
        tag = extract_tag(anim_val)
        candidates = []
        if path:
            anim = res.fam_target(path)
            if anim:
                candidates = [anim]
                metadata["resolution_mode"] = "direct_animation_asset"
                metadata["animation_asset_path"] = strip_package_suffix(path)
        if not candidates and tag:
            paths = res.tag_candidates.get(tag, [])
            candidates = [res.fam_by_pkg[p] for p in paths]
            metadata["resolution_mode"] = "chooser_tag_candidates"
            metadata["chooser_tag"] = tag
        names = []
        target_set = set()
        candidate_summaries = []
        for anim in candidates:
            aids = res.anim_target_ids(anim)
            target_set.update(aids)
            names.append(anim["name"])
            candidate_summaries.append({
                "name": anim["name"], "package_path": anim["package_path"],
                "backend": anim["backend"], "target_ids": aids,
            })
        targets = sorted(target_set)
        metadata.update({
            "wait": raw.get("Wait"),
            "candidate_animation_count": len(candidates),
            "candidate_animation_names": names,
            "candidate_animations": candidate_summaries if len(candidates) <= 3 else None,
            "transition": "animation playback/transition; Wait controls script blocking; loop/reopen governed by animation media/flipbook source",
            "volume": "voice audio is separately triggered by surrounding Dialogue commands; animation cue itself carries visual/transition control",
        })
        if len(candidates) == 1:
            a = candidates[0]
            if a["backend"] == "media":
                metadata["loop_controls"] = {
                    "backend": "media",
                    "media_player_options": a.get("media_player_options"),
                    "reopen_on_replay": a.get("reopen_on_replay"),
                }
            else:
                fb = a.get("flipbook") or {}
                metadata["loop_controls"] = {
                    "backend": "flipbook",
                    "loop": fb.get("loop"),
                    "keep_loaded": fb.get("keep_loaded"),
                    "front": fb.get("front"),
                    "back": fb.get("back"),
                }
        else:
            metadata["loop_controls"] = "per-candidate; see data_cues.fam_animations and flipbook inventory fam_bindings"
        method = "Anim asset path -> DA_FamAnim_*; Anim tag -> CT_MovieSource_Fam_V3 chooser candidate DAs"
        status = "resolved" if len(candidates) == 1 else ("resolved_chooser_tag_candidates" if candidates else "unresolved_target")
    elif short in ("Dialogue", "VoiceSyncDialogue"):
        tref = extract_text_ref(raw.get("Text"))
        vpath = extract_path(raw.get("Voice"))
        metadata = {
            "auto": raw.get("Auto"),
            "text_speed": raw.get("TextSpeed"),
        }
        if not tref:
            targets = []
            status = "no_text_property"
            method = "Dialogue command without Text property; no text key to link to voice"
            ctx["dialogue_no_text"].append({
                "script": asset["event_script_relative_path"],
                "export_index": exp["export_index"],
                "class_name": exp["class_name"],
                "properties": norm,
            })
        else:
            table, key = tref
            metadata["text_table"] = table
            metadata["text_key"] = key
            metadata["text_key_exists"] = (table, key) in text_keys
            text_vid = text_lookup.get((table, key))
            metadata["text_voice_id"] = text_vid
            if vpath:
                tid = res.audio_target(vpath)
                targets = res.expand_ids(tid)
                metadata["explicit_voice_path"] = vpath
                method = "explicit Voice property path overrides text-key voice lookup"
                status = "resolved_explicit_voice" if tid else "unresolved_target"
                if not text_vid:
                    ctx["dialogue_missing_voice"].append({
                        "script": asset["event_script_relative_path"], "export_index": exp["export_index"],
                        "table": table, "key": key, "text_key_exists": (table, key) in text_keys,
                        "explicit_voice_path": vpath, "explicit_target_ids": targets,
                    })
            elif text_vid:
                targets = [text_vid]
                method = "Text key exact-match to voice asset name"
                status = "resolved_text_voice"
            else:
                targets = []
                method = "Text key has no matching voice asset and no explicit Voice property"
                status = "missing_text_voice"
                ctx["dialogue_missing_voice"].append({
                    "script": asset["event_script_relative_path"], "export_index": exp["export_index"],
                    "table": table, "key": key, "text_key_exists": (table, key) in text_keys,
                    "explicit_voice_path": None, "explicit_target_ids": [],
                })
    elif short == "ShowEnding":
        tref = extract_text_ref(raw.get("Voice"))
        vpath = extract_path(raw.get("Voice"))
        targets = []
        metadata = {
            "fade_seconds": raw.get("FadeSeconds"),
            "heading_key": (extract_text_ref(raw.get("Heading")) or (None, None))[1],
            "name_key": (extract_text_ref(raw.get("Name")) or (None, None))[1],
            "image_asset_path": strip_package_suffix(pth("Image")) if pth("Image") else None,
            "non_av_context": "Image texture/UI layout are outside AV inventory; voice is AV target",
            "transition": "ending card fade (FadeSeconds); HideEnding controls exit",
        }
        if tref:
            table, key = tref
            metadata["voice_table"] = table
            metadata["voice_key"] = key
            vid = text_lookup.get((table, key))
            targets = [vid] if vid else []
            status = "resolved_text_voice" if vid else "missing_text_voice"
            method = "Voice text key exact-match to voice asset name"
            if not vid:
                ctx["dialogue_missing_voice"].append({
                    "script": asset["event_script_relative_path"], "export_index": exp["export_index"],
                    "table": table, "key": key, "text_key_exists": (table, key) in text_keys,
                    "explicit_voice_path": None, "explicit_target_ids": [],
                })
        elif vpath:
            tid = res.audio_target(vpath)
            targets = res.expand_ids(tid)
            status = "resolved_voice_path" if tid else "unresolved_target"
            method = "explicit Voice path"
        else:
            status = "unresolved_target"
            method = "ShowEnding without recognized Voice property"
    elif short in ("AcceptDialogue", "ChoiceDialogue"):
        path = pth("Voice")
        tid = res.audio_target(path)
        targets = res.expand_ids(tid)
        metadata = {
            "voice_path": path,
            "transition": "UI dialogue advance/choice confirm SFX",
            "volume": "runtime SFX bus gain",
        }
        method = "Voice property -> SE SoundWave path"
        status = "resolved" if tid else "unresolved_target"
    elif short in ("CountUpFamAlcoholMax", "ShowBoardPlayerAlcoholMaxPreview"):
        path = pth("StepSound")
        tid = res.audio_target(path)
        targets = res.expand_ids(tid)
        metadata = {
            "step_sound_path": path,
            "sound_cue_id": tid if (tid and res.catalog[tid]["kind"] == "sound_cue") else None,
            "expanded_asset_ids": [t for t in targets if res.catalog[t]["kind"] == "audio"],
            "transition": "per-step sound cue increment; no volume property",
        }
        method = "StepSound property -> SoundCue graph -> variant SoundWaves"
        status = "resolved" if tid else "unresolved_target"
    elif short == "WaitPickKeyItems":
        paths = {}
        tset = []
        for prop in ("DropSE", "PickSE"):
            p = pth(prop)
            if p:
                paths[prop] = p
                tid = res.audio_target(p)
                exp_ids = res.expand_ids(tid)
                paths[prop + "_target_ids"] = exp_ids
                tset.extend(exp_ids)
        targets = sorted(set(tset))
        metadata = {
            "sound_paths": paths,
            "appear_interval": raw.get("AppearInterval"),
            "appear_style": raw.get("AppearStyle"),
            "drop_height": raw.get("DropHeight"),
            "drop_time": raw.get("DropTime"),
            "move_time": raw.get("MoveTime"),
            "transition": "item drop/pick SFX timing controlled by DropTime/MoveTime/AppearInterval",
        }
        method = "DropSE/PickSE properties -> SE SoundWave assets"
        status = "resolved" if len(targets) == 2 else "unresolved_target"
    elif short == "ShowDeathCall":
        path = pth("Sound")
        tid = res.audio_target(path)
        targets = res.expand_ids(tid)
        tref = extract_text_ref(raw.get("Text"))
        metadata = {
            "sound_path": path,
            "text_table": tref[0] if tref else None,
            "text_key": tref[1] if tref else None,
            "font_asset_path": strip_package_suffix(pth("Font")) if pth("Font") else None,
            "band": raw.get("Band"),
            "transition": "death-call card; sound is AV target, font is non-AV context",
        }
        method = "Sound property -> SE SoundWave asset"
        status = "resolved" if tid else "unresolved_target"
    elif short == "VanishActor":
        path = pth("SE")
        tid = res.audio_target(path)
        targets = res.expand_ids(tid)
        metadata = {"actor_name": raw.get("Name"), "se_path": path, "transition": "vanish SFX"}
        method = "SE property -> SE SoundWave asset"
        status = "resolved" if tid else "unresolved_target"
    elif short == "BreakAllGlasses":
        path = pth("Effect")
        fid = res.flipbook_target(path)
        targets = [fid] if fid else []
        metadata = {"effect_path": path, "transition": "glass break effect flipbook", "volume": "no audio property on command"}
        method = "Effect property -> flipbook manifest asset"
        status = "resolved" if fid else "unresolved_target"
    else:
        status = "unresolved_unknown_command"
        method = "no resolver implemented"
        notes = f"unhandled script AV command {short}"

    return targets, {"status": status, "method": method, "notes": notes}, metadata


SCRIPT_ROLES = {
    "PlaySE": "play_sfx_or_me_or_voice", "PlayBGM": "play_bgm", "StopSE": "stop_sfx_by_label",
    "StopBGM": "stop_bgm", "SetBGMVolume": "bgm_volume_envelope", "SetChallengeBGMLevel": "challenge_bgm_intensity",
    "ClearVoiceEffect": "clear_voice_effect", "SetVoiceEffect": "set_voice_effect_profile",
    "PlayMovie": "play_comic_movie_via_data_asset", "PreloadMovie": "preload_comic_movie_via_data_asset",
    "PlayFullscreenMovie": "play_fullscreen_movie", "PlaySkillMovie": "play_skill_movie",
    "WaitMovieTime": "movie_transport_wait", "WaitFullscreenMovie": "movie_transport_wait",
    "HideFullscreenMovie": "movie_transport_hide", "PauseMovie": "movie_transport_pause", "StopMovie": "movie_transport_stop",
    "PlayFullscreenFlipbook": "play_fullscreen_flipbook", "StopFullscreenFlipbook": "stop_fullscreen_flipbook",
    "ShowComicFlipbook": "show_comic_flipbook", "PlayFamTrickCutIn": "play_trick_cutin_flipbooks",
    "PreloadFamTrickCutIn": "preload_trick_cutin_flipbooks", "PlayFamAnim": "play_fam_animation",
    "PlaySearchFamAnim": "play_search_fam_animation", "PlayFamAnimNoVoice": "play_fam_animation_no_voice",
    "PlayFamAnimKeepCamera": "play_fam_animation_keep_camera", "PreloadFamAnim": "preload_fam_animation",
    "Dialogue": "dialogue_voice", "VoiceSyncDialogue": "dialogue_voice_sync", "ShowEnding": "ending_voice",
    "AcceptDialogue": "dialogue_accept_sfx", "ChoiceDialogue": "dialogue_choice_sfx",
    "CountUpFamAlcoholMax": "count_up_step_soundcue", "ShowBoardPlayerAlcoholMaxPreview": "board_preview_step_soundcue",
    "WaitPickKeyItems": "key_item_drop_pick_sfx", "ShowDeathCall": "death_call_voice", "VanishActor": "vanish_sfx",
    "BreakAllGlasses": "break_glasses_effect_flipbook",
}


def build_script_cues(data, res, refs, text_lookup, text_keys):
    ec = data["analysis/gameplay/event_scripts_decoded.json"]
    trick = data["analysis/gameplay/extracted/data/fam_trick_cutin.json"]["assets"][0]
    fam_trick_entries = []
    for it in trick["properties"]["Flipbooks"]:
        fam_trick_entries.append({"key": it["Key"], "asset_path": strip_package_suffix(extract_path(it["Value"]))})
    ctx = {
        "dialogue_missing_voice": [], "dialogue_no_text": [], "set_voice_effect": [],
        "fam_trick_cutin": {"entries": fam_trick_entries},
        "unexpected": [],
    }
    rows = []
    for asset in sorted(ec["assets"], key=lambda a: a["event_script_relative_path"]):
        for exp in sorted(asset["exports"], key=lambda e: e["export_index"]):
            short = short_class(exp["class_name"])
            if short not in SCRIPT_CUE_COMMANDS:
                continue
            raw = props_of(exp)
            norm = norm_props(exp)
            rows.append((asset, exp, short, raw, norm))

    labels = {}
    for asset, exp, short, raw, norm in rows:
        if short != "PlaySE":
            continue
        label = raw.get("Name")
        if not label:
            continue
        tid = res.audio_target(extract_path(raw.get("Sound")))
        labels.setdefault(label, set()).update(res.expand_ids(tid))

    cues = []
    for asset, exp, short, raw, norm in rows:
        targets, resolution, metadata = _resolve_script_cue(
            short, raw, norm, asset, exp, res, text_lookup, text_keys, labels, ctx)
        targets = sorted(set(targets))
        script = asset["event_script_relative_path"]
        rec = {
            "id": f"script:{script}:{exp['export_index']:04d}:{short}",
            "source": "script",
            "script": script,
            "script_name": asset["event_script_relative_path"].rsplit("/", 1)[-1],
            "package_path": asset["asset_path"],
            "category": asset["event_script_category"],
            "export_index": exp["export_index"],
            "export_name": exp.get("name"),
            "command": short,
            "class_name": exp["class_name"],
            "role": SCRIPT_ROLES.get(short, "av_script_cue"),
            "properties": norm,
            "target_ids": targets,
            "resolution": resolution,
            "metadata": metadata,
        }
        cues.append(rec)
        for tid in targets:
            refs.add(tid, {
                "source": "script", "script": script, "export_index": exp["export_index"],
                "command": short, "role": rec["role"],
            })
        if resolution["status"].startswith("unresolved") and resolution["status"] != "unresolved_profile_mapping":
            ctx["unexpected"].append({
                "script": script, "export_index": exp["export_index"], "command": short,
                "status": resolution["status"], "properties": norm,
            })
    if ctx["unexpected"]:
        raise ValueError(f"unexpected unresolved script cue targets ({len(ctx['unexpected'])}): {ctx['unexpected'][:5]}")
    if len(cues) != 1726:
        raise ValueError(f"unexpected script AV cue count {len(cues)} (expected 1726)")
    ctx["labels"] = {k: sorted(v) for k, v in sorted(labels.items())}
    return cues, ctx


def build_data_cues(data, res, refs):
    # --- Game levels: 5 level data assets, 20 BGM cues (15 battle + 5 search).
    gl_assets = sorted(data["analysis/gameplay/extracted/data/game_levels.json"]["assets"], key=lambda a: a["name"])
    level_bgm_cues = []
    level_summaries = []
    for a in gl_assets:
        props = a["properties"]
        for i, item in enumerate(props.get("BattleBGMByAlcohol", [])):
            p = extract_path(item.get("Sound"))
            tid = res.audio_target(p)
            tids = res.expand_ids(tid)
            rec = {
                "id": f"data:game_level:{a['name']}:battle:{i}",
                "level_asset": a["name"], "role": "battle_bgm",
                "index": i, "min_alcohol": item.get("MinAlcohol"),
                "sound_asset_path": strip_package_suffix(p) if p else None,
                "target_ids": tids, "loop": {t: res.catalog[t].get("loop") for t in tids},
                "transition": "battle BGM selected by threshold MinAlcohol; runtime crossfade policy in runtime_mix",
            }
            level_bgm_cues.append(rec)
            for t in tids:
                refs.add(t, {"source": "data:game_levels", "table": a["name"], "field": f"BattleBGMByAlcohol[{i}]", "role": "battle_bgm"})
            if not tid:
                raise ValueError(f"unresolved game level battle BGM {a['name']} {i}")
        p = extract_path(props.get("SearchBGM"))
        tid = res.audio_target(p)
        tids = res.expand_ids(tid)
        rec = {
            "id": f"data:game_level:{a['name']}:search",
            "level_asset": a["name"], "role": "search_bgm", "index": None, "min_alcohol": None,
            "sound_asset_path": strip_package_suffix(p) if p else None,
            "target_ids": tids, "loop": {t: res.catalog[t].get("loop") for t in tids},
            "transition": "search exploration BGM; runtime crossfade policy in runtime_mix",
        }
        level_bgm_cues.append(rec)
        for t in tids:
            refs.add(t, {"source": "data:game_levels", "table": a["name"], "field": "SearchBGM", "role": "search_bgm"})
        if not tid:
            raise ValueError(f"unresolved game level search BGM {a['name']}")
        level_summaries.append({
            "name": a["name"], "asset_path": a["asset"],
            "rounds": props.get("Rounds"),
            "battle_bgm_count": len(props.get("BattleBGMByAlcohol", [])),
            "search_bgm_ids": tids,
            "target_ids": sorted({t for c in level_bgm_cues if c["level_asset"] == a["name"] for t in c["target_ids"]}),
        })
    if len(level_bgm_cues) != 20 or len(gl_assets) != 5:
        raise ValueError(f"unexpected game level BGM counts {len(gl_assets)}/{len(level_bgm_cues)}")

    # --- Skill videos: 21 skill assets, 9 with SkillDataMap.SkillVideo.
    skill_videos = []
    skill_assets = sorted(data["analysis/gameplay/extracted/data/skill_items.json"]["assets"], key=lambda a: a["name"])
    for a in skill_assets:
        for it in a["properties"].get("SkillDataMap") or []:
            v = it.get("Value")
            if not isinstance(v, dict) or not v.get("SkillVideo"):
                continue
            sv = v["SkillVideo"]
            p = extract_path(sv) if not isinstance(sv, dict) or "asset" not in sv else sv["asset"]
            vid = res.video_target(p)
            tids = [vid] if vid else []
            rec = {
                "id": f"data:skill_item:{a['name']}:{it.get('Key')}",
                "skill_item_asset": a["name"], "asset_path": a["asset"],
                "skill_item_id": a["properties"].get("SkillItemID"),
                "skill_data_key": it.get("Key"),
                "skill_video_asset_path": strip_package_suffix(p) if p else None,
                "target_ids": tids,
                "transition": "skill activation movie; loop policy follows video/player defaults (no per-skill loop field)",
                "note": "Some skill video asset paths carry a trailing underscore alias (resolved by basename without underscore).",
            }
            skill_videos.append(rec)
            for t in tids:
                refs.add(t, {"source": "data:skill_items", "table": a["name"], "field": f"SkillDataMap[{it.get('Key')}].SkillVideo", "role": "skill_video"})
            if not vid:
                raise ValueError(f"unresolved skill video {a['name']} {p}")
    if len(skill_videos) != 9:
        raise ValueError(f"unexpected skill video count {len(skill_videos)}")

    # --- Fam mouth table: 11 clips linked to Fam MP4s + mouth textures.
    mt = data["analysis/gameplay/extracted/data/fam_mouth_table.json"]["assets"][0]
    mouth_clips = []
    for clip in mt["properties"].get("Clips", []):
        ms = clip.get("MediaSourcePath")
        vid = res.video_target(ms)
        tex_paths = []
        raw_paths = norm_compact_paths(clip)
        for p in raw_paths:
            if p.startswith("/Game/Bacchus/Art/"):
                tex_paths.append(p)
        tids = [vid] if vid else []
        rec_clip = {
            "id": f"data:fam_mouth:{clip.get('ClipName')}",
            "clip_name": clip.get("ClipName"),
            "media_source_path": ms,
            "target_ids": tids,
            "metadata": {
                "frame_count": clip.get("FrameCount"),
                "frame_rate": clip.get("FrameRate"),
                "source_image_size": clip.get("SourceImageSize"),
                "texture_asset_paths": sorted(set(tex_paths)),
                "texture_count": len(set(tex_paths)),
            },
            "transition": "mouth overlay timed to Fam video frames (FrameCount/FrameRate); textures are non-AV context",
        }
        mouth_clips.append(rec_clip)
        if not vid:
            raise ValueError(f"unresolved mouth clip video: {clip.get('ClipName')} {ms}")
        for t in tids:
            refs.add(t, {"source": "data:fam_mouth_table", "table": mt["name"], "field": f"Clips[{clip.get('ClipName')}].MediaSourcePath", "role": "mouth_video"})
    mouth_clips.sort(key=lambda x: x["clip_name"])
    if len(mouth_clips) != 11:
        raise ValueError(f"unexpected mouth clip count {len(mouth_clips)}")

    # --- Fam trick cut-in table: 9 flipbook refs.
    trick = data["analysis/gameplay/extracted/data/fam_trick_cutin.json"]["assets"][0]
    trick_entries = []
    for it in trick["properties"].get("Flipbooks", []):
        key = it["Key"]
        p = strip_package_suffix(extract_path(it["Value"]))
        fid = res.flipbook_target(p)
        tids = [fid] if fid else []
        inst_name = key.split("::")[-1] if key else None
        rec_t = {
            "id": f"data:fam_trick_cutin:{inst_name}",
            "key": key, "short_key": inst_name, "asset_path": p, "target_ids": tids,
            "transition": "trick cut-in flipbook; played via PlayFamTrickCutIn table lookup",
        }
        trick_entries.append(rec_t)
        if not fid:
            raise ValueError(f"unresolved trick cut-in flipbook {key} {p}")
        for t in tids:
            refs.add(t, {"source": "data:fam_trick_cutin", "table": trick["name"], "field": f"Flipbooks[{inst_name}]", "role": "trick_cutin_flipbook"})
    trick_entries.sort(key=lambda x: x["key"])
    if len(trick_entries) != 9:
        raise ValueError(f"unexpected fam trick cutin count {len(trick_entries)}")

    # --- Chobi asset table: flipbook entries (expected one test binding).
    chobi = data["analysis/gameplay/extracted/data/chobi_asset_table.json"]["assets"][0]
    chobi_fb = []
    for it in chobi["properties"].get("Assets", []):
        p = extract_path(it.get("Value"))
        fid = res.flipbook_target(p)
        if fid:
            rec_c = {"id": f"data:chobi_asset_table:{it['Key']}", "key": it["Key"],
                     "asset_path": strip_package_suffix(p), "target_ids": [fid],
                     "transition": "Chobi asset table flipbook binding"}
            chobi_fb.append(rec_c)
            refs.add(fid, {"source": "data:chobi_asset_table", "table": chobi["name"], "field": it["Key"], "role": "chobi_flipbook"})
    if len(chobi_fb) != 1:
        raise ValueError(f"unexpected chobi flipbook refs {len(chobi_fb)}")

    # --- Souls: 54 soul assets, 2 flipbook refs each (108 refs, 26 distinct).
    souls_assets = sorted(data["analysis/gameplay/extracted/data/souls.json"]["assets"], key=lambda a: a["name"])
    souls = []
    soul_fb_ids = set()
    for a in souls_assets:
        rec_s = {"name": a["name"], "asset_path": a["asset"], "soul_id": a["properties"].get("SoulID"), "target_ids": []}
        for prop, role in (("IconFlipbook", "soul_icon_flipbook"), ("MenuIconFlipbook", "soul_menu_icon_flipbook")):
            p = extract_path(a["properties"].get(prop))
            fid = res.flipbook_target(p)
            if not fid:
                raise ValueError(f"unresolved soul flipbook {a['name']} {prop} {p}")
            rec_s[f"{prop}_asset_path"] = strip_package_suffix(p)
            rec_s[f"{prop}_id"] = fid
            rec_s["target_ids"].append(fid)
            soul_fb_ids.add(fid)
            refs.add(fid, {"source": "data:souls", "table": a["name"], "field": prop, "role": role})
        rec_s["target_ids"] = sorted(set(rec_s["target_ids"]))
        souls.append(rec_s)
    if len(souls) != 54 or len(soul_fb_ids) != 26:
        raise ValueError(f"unexpected souls counts {len(souls)}/{len(soul_fb_ids)}")

    # --- Nega pulse beat sound.
    np = data["analysis/gameplay/extracted/data/nega_pulse.json"]["assets"][0]
    npp = np["properties"]
    p = extract_path(npp.get("BeatSound"))
    tid = res.audio_target(p)
    tids = res.expand_ids(tid)
    nega = {
        "id": "data:nega_pulse",
        "table": np["name"], "asset_path": np["asset"],
        "beat_sound_asset_path": strip_package_suffix(p) if p else None,
        "target_ids": tids,
        "metadata": {
            "min_alcohol": npp.get("MinAlcohol"),
            "trigger_anchor": npp.get("TriggerAnchor"),
            "start_time_from_player_drink": npp.get("StartTimeFromPlayerDrink"),
            "beat_sound_volume": npp.get("BeatSoundVolume"),
            "nega_in_time": (npp.get("Nega") or {}).get("InTime"),
            "nega_hold_time": (npp.get("Nega") or {}).get("HoldTime"),
            "nega_out_time": (npp.get("Nega") or {}).get("OutTime"),
        },
        "transition": "negative-pulse beat triggered at StartTimeFromPlayerDrink; volume=BeatSoundVolume",
    }
    if not tid:
        raise ValueError("unresolved nega pulse BeatSound")
    for t in tids:
        refs.add(t, {"source": "data:nega_pulse", "table": np["name"], "field": "BeatSound", "role": "beat_sound"})

    # --- Comic movies: 11 DA_ComicMovie_* data assets.
    comic_assets = sorted(data["analysis/gameplay/extracted/ui/comic_movies.json"]["assets"], key=lambda a: a["name"])
    comics = []
    for a in comic_assets:
        vid, ms = res.comic_video_id(a)
        if not vid:
            raise ValueError(f"unresolved comic movie {a['name']} {ms}")
        opts = res.comic_options(a)
        rec_cm = {
            "id": f"data:comic_movie:{a['name']}",
            "name": a["name"], "asset_path": a["asset"],
            "media_source_asset_path": ms,
            "target_ids": [vid],
            "metadata": opts | {"transition": "comic player uses MediaPlayerOptions; Loop/PlayOnOpen/reopen_on_replay control playback entry"},
        }
        comics.append(rec_cm)
        refs.add(vid, {"source": "data:comic_movies", "table": a["name"], "field": "FamAnimationData.MediaSource", "role": "comic_movie"})
    if len(comics) != 11:
        raise ValueError(f"unexpected comic movie count {len(comics)}")

    # --- Fam animations: 72 DAs, media-backed 62 (53 distinct videos) and flipbook-backed 10.
    fam = data["analysis/gameplay/fam_animations.json"]
    fam_anims = []
    backend_counts = collections.Counter()
    for a in sorted(fam["animations"]["animations"], key=lambda x: x["name"]):
        tids = res.anim_target_ids(a)
        backend_counts[a["backend"]] += 1
        rec_f = {
            "id": f"data:fam_animation:{a['name']}",
            "name": a["name"], "package_path": a["package_path"], "source_file": a.get("source_file"),
            "phase": a.get("phase"), "phase_key": a.get("phase_key"), "variant": a.get("variant"),
            "character_type": a.get("character_type"),
            "character_type_inferred": a.get("character_type_inferred"),
            "sequence_index": a.get("sequence_index"), "suffix": a.get("suffix"), "slug": a.get("slug"),
            "backend": a["backend"], "duration_seconds": a.get("duration_seconds"),
            "target_ids": tids,
        }
        if a["backend"] == "media":
            media = a.get("media") or {}
            rec_f["media"] = media
            rec_f["media_player_options"] = a.get("media_player_options")
            rec_f["reopen_on_replay"] = a.get("reopen_on_replay")
            rec_f["loop_controls"] = {
                "loop_mode": (a.get("media_player_options") or {}).get("loop"),
                "loop_effective": (a.get("media_player_options") or {}).get("loop_effective"),
                "reopen_on_replay": a.get("reopen_on_replay"),
                "transition": "media player loop/reopen options; track selection from MediaPlayerOptions",
            }
            role = "fam_animation_media"
        else:
            fb = a.get("flipbook") or {}
            rec_f["flipbook"] = fb
            rec_f["loop_controls"] = {
                "loop": fb.get("loop"), "keep_loaded": fb.get("keep_loaded"),
                "front": fb.get("front"), "back": fb.get("back"),
                "front_frames": fb.get("front_frames"), "back_frames": fb.get("back_frames"),
                "front_duration_seconds": fb.get("front_duration_seconds"),
                "back_duration_seconds": fb.get("back_duration_seconds"),
                "transition": "flipbook front/back sequence; loop/keep_loaded stored on DA_FamAnim binding",
            }
            role = "fam_animation_flipbook"
        rec_f["transition"] = "FamAnimationData playback/loop/reopen behavior; candidate video or flipbook targets linked by target_ids"
        fam_anims.append(rec_f)
        for t in tids:
            refs.add(t, {"source": "data:fam_animations", "table": a["name"], "field": a["backend"], "role": role})
    if len(fam_anims) != 72 or backend_counts != {"media": 62, "flipbook": 10}:
        raise ValueError(f"unexpected fam animation counts {len(fam_anims)} {dict(backend_counts)}")

    # --- Chooser tables (shipping + demo), tag -> candidate DAs mapping and refs.
    choosers_src = fam["choosers"]
    tables_out = {}
    for tname, table in sorted(choosers_src["tables"].items()):
        root = table["root"]
        subs = {}
        for sname, st in sorted(table["subtables"].items()):
            subs[sname] = {
                "name": sname, "export_index": st.get("export_index"), "is_root": st.get("is_root"),
                "result_count": st.get("result_count"), "results": st.get("results"),
                "columns": st.get("columns"), "rows": st.get("rows"),
            }
        tables_out[tname] = {
            "name": tname, "package_path": table.get("package_path"), "source_file": table.get("source_file"),
            "export_count": table.get("export_count"),
            "root": {
                "name": root.get("name"), "export_index": root.get("export_index"), "is_root": root.get("is_root"),
                "result_count": root.get("result_count"), "results": root.get("results"),
                "columns": root.get("columns"), "rows": root.get("rows"),
                "fallback_result": root.get("fallback_result"),
                "output_object_type": root.get("output_object_type"), "context_data": root.get("context_data"),
            },
            "subtables": subs,
        }
    ship = choosers_src["tables"]["CT_MovieSource_Fam_V3"]
    tag_candidates = {}
    for tag, paths in sorted(res.tag_candidates.items()):
        cands = []
        union = set()
        for p in paths:
            anim = res.fam_by_pkg[p]
            aids = res.anim_target_ids(anim)
            union.update(aids)
            cands.append({"name": anim["name"], "package_path": p, "backend": anim["backend"], "target_ids": aids})
            for t in aids:
                refs.add(t, {"source": "data:chooser_table", "table": "CT_MovieSource_Fam_V3",
                             "chooser_tag": tag, "animation": anim["name"], "role": "chooser_candidate"})
        tag_candidates[tag] = {
            "candidate_count": len(cands),
            "candidate_animation_names": [c["name"] for c in cands],
            "candidate_animations": cands,
            "target_ids": sorted(union),
        }
    chooser_tables = {
        "summary": choosers_src["summary"],
        "phase_mapping": choosers_src.get("phase_mapping"),
        "tables": tables_out,
        "shipping_table": "CT_MovieSource_Fam_V3",
        "shipping_tag_count": choosers_src["summary"]["tag_count"],
        "tag_candidates": tag_candidates,
        "resolution_policy": (
            "A root row tag resolves either to one asset result or, for a chooser result, to the distinct asset results of "
            "its subtable. Subtable numeric/bool/phase cells are runtime conditions and are preserved in tables.*.subtables.*.rows; "
            "a tag therefore resolves to a candidate set, not a single animation, until runtime context is known."
        ),
    }

    data_cues = {
        "game_level_bgm": {
            "source": "analysis/gameplay/extracted/data/game_levels.json",
            "counts": {"levels": len(level_summaries), "cues": len(level_bgm_cues),
                       "battle_cues": sum(1 for c in level_bgm_cues if c["role"] == "battle_bgm"),
                       "search_cues": sum(1 for c in level_bgm_cues if c["role"] == "search_bgm")},
            "levels": level_summaries, "cues": level_bgm_cues,
        },
        "skill_videos": {
            "source": "analysis/gameplay/extracted/data/skill_items.json",
            "counts": {"skill_assets_total": len(skill_assets), "skill_video_cues": len(skill_videos)},
            "cues": skill_videos,
        },
        "fam_mouth_clips": {
            "source": "analysis/gameplay/extracted/data/fam_mouth_table.json",
            "counts": {"clips": len(mouth_clips)}, "clips": mouth_clips,
        },
        "fam_trick_cutin": {
            "source": "analysis/gameplay/extracted/data/fam_trick_cutin.json",
            "counts": {"entries": len(trick_entries)}, "entries": trick_entries,
        },
        "chobi_flipbook_refs": {
            "source": "analysis/gameplay/extracted/data/chobi_asset_table.json",
            "counts": {"flipbook_refs": len(chobi_fb)}, "refs": chobi_fb,
        },
        "souls_flipbooks": {
            "source": "analysis/gameplay/extracted/data/souls.json",
            "counts": {"souls": len(souls), "flipbook_refs": len(souls) * 2, "distinct_flipbooks": len(soul_fb_ids)},
            "souls": souls,
        },
        "nega_pulse": {
            "source": "analysis/gameplay/extracted/data/nega_pulse.json", "cue": nega,
        },
        "comic_movies": {
            "source": "analysis/gameplay/extracted/ui/comic_movies.json",
            "counts": {"comic_data_assets": len(comics)}, "cues": comics,
        },
        "fam_animations": {
            "source": "analysis/gameplay/fam_animations.json",
            "counts": {"animations": len(fam_anims), "by_backend": dict(sorted(backend_counts.items()))},
            "animations": fam_anims,
        },
        "chooser_tables": chooser_tables,
    }
    return data_cues, {"fam_anims_by_name": {a["name"]: a for a in fam_anims}}


def build_sound_cue_assets(data, res, refs):
    g05 = data["data/audio/audio_cue_manifest.json"]
    b12 = data["analysis/audio/audio_cues.json"]
    path_by_name = {sc["cue"]: sc["path"] for sc in b12["sound_cues"]}
    out = []
    for name, cue in sorted(g05["cues"].items()):
        if cue.get("src") != "SC":
            continue
        cid = f"soundcue/{name}"
        variants = list(cue.get("variants", []))
        for vid in variants:
            if vid not in res.catalog or res.catalog[vid]["kind"] != "audio":
                raise ValueError(f"sound cue variant not in audio catalog: {name} -> {vid}")
            refs.add(vid, {"source": "sound_cue", "cue": cid, "mode": cue.get("mode"), "role": "variant"})
        out.append({
            "id": cid, "name": name, "source_asset_path": path_by_name.get(name),
            "category": cue.get("cat"), "bus": cue.get("bus"), "mode": cue.get("mode"),
            "variants": variants, "target_ids": variants,
            "nodes": cue.get("nodes", []), "switch_params": cue.get("switch", []),
            "cs_refs": cue.get("cs_refs", []),
            "volume": "runtime SoundClass bus gain; SoundCue nodes carry no serialized volume property in compact manifest",
        })
    if len(out) != 5:
        raise ValueError(f"unexpected sound cue count {len(out)}")
    return out


def build_audio_package_scan(data, res, refs):
    g05 = data["data/audio/audio_cue_manifest.json"]
    entries = []
    cats = ("bgm", "se", "me", "voice")
    for name, cue in sorted(g05["cues"].items()):
        if cue.get("src") != "CS":
            continue
        ref_lists = {k: list((cue.get("refs") or {}).get(k, [])) for k in cats}
        targets = sorted({vid for k in cats for vid in ref_lists[k]})
        for vid in targets:
            if vid not in res.catalog or res.catalog[vid]["kind"] != "audio":
                raise ValueError(f"audio package scan ref missing from catalog: {name} -> {vid}")
            cat = vid.split("/", 1)[0]
            refs.add(vid, {"source": "audio_package_scan", "package": name, "pkg": cue.get("pkg"), "ref_category": cat})
        rec = {
            "id": f"package:{name}", "name": name, "package": cue.get("pkg"),
            "category": cue.get("cat"), "categories": cue.get("cats"),
            "refs": ref_lists, "target_ids": targets,
            "ref_counts": {k: len(v) for k, v in ref_lists.items()},
        }
        if "cues" in cue:
            rec["cues"] = cue["cues"]
        entries.append(rec)
    if len(entries) != 95:
        raise ValueError(f"unexpected audio package scan entries {len(entries)}")
    return {
        "source": "data/audio/audio_cue_manifest.json cues[src=CS]",
        "description": "Static package-level audio reference scan from original uasset packages. Lists all audio assets referenced per EventScript package; complement to decoded per-command script cues.",
        "entry_count": len(entries),
        "entries": entries,
        "summary": {
            "entries": len(entries),
            "entries_with_refs": sum(1 for e in entries if e["target_ids"]),
            "distinct_target_assets": len({t for e in entries for t in e["target_ids"]}),
            "target_ref_instances": sum(len(e["target_ids"]) for e in entries),
        },
    }


def build_package_reference_cues(data, res, refs):
    """Static package-level references (b12 used_by) for otherwise unreferenced audio.

    Only assets with no reference from script/data/text/SoundCue/EventScript-package
    scans are included.  These are package references in original Blueprints/UI/
    LevelSequences, not decoded trigger events.
    """
    b12 = data["analysis/audio/audio_cues.json"]
    by_key = {}
    for a in b12["assets"]:
        if a["kind"] == "sound_wave":
            by_key[f"{a['category']}/{a['name']}"] = a
    entries = []
    for aid in sorted(refs.refs):
        if refs.refs[aid]:
            continue
        d = res.catalog[aid]
        if d["kind"] != "audio" or d.get("scope") != "game":
            continue
        a = by_key.get(aid)
        if not a or not a.get("used_by"):
            continue
        used = sorted(
            a["used_by"],
            key=lambda u: (u.get("package", ""), u.get("kind", ""), u.get("strength", ""), str(u.get("alias", ""))),
        )
        out_refs = []
        for u in used:
            ref = {"package": u.get("package"), "kind": u.get("kind"), "strength": u.get("strength")}
            if u.get("alias") is not None:
                ref["alias"] = u["alias"]
            out_refs.append(ref)
            refs.add(aid, {
                "source": "package_reference",
                "package": u.get("package"),
                "kind": u.get("kind"),
                "strength": u.get("strength"),
            })
        entries.append({
            "id": f"package_ref:{aid}",
            "source": "package_reference",
            "asset_id": aid,
            "target_ids": [aid],
            "name": d["name"],
            "category": d["category"],
            "references": out_refs,
            "reference_count": len(out_refs),
            "trigger_context": "Static package reference in original Blueprint/UI/LevelSequence/data asset; property-level trigger event is not decoded in this evidence.",
            "evidence_source": "analysis/audio/audio_cues.json assets[].used_by (b12 static package path/name scan)",
        })
    return {
        "source": "analysis/audio/audio_cues.json assets[].used_by",
        "description": "Static package-level references for game audio assets with no script/data/text/SoundCue/EventScript-package reference in the cue map. Packages are original Blueprints, UMG widgets or LevelSequences; package references confirm asset dependency but do not decode the exact runtime trigger event.",
        "entry_count": len(entries),
        "entries": entries,
        "summary": {
            "entries": len(entries),
            "distinct_assets": len({e["asset_id"] for e in entries}),
            "reference_instances": sum(e["reference_count"] for e in entries),
        },
    }


def build_ui_media_reference_cues(video, res, refs):
    """UI/Blueprint package references (vi reference_details) for unreferenced videos."""
    entries = []
    for rec in video["assets"]:
        vid = rec["id"]
        if refs.refs.get(vid):
            continue
        details = rec["references"].get("reference_details") or []
        if not details:
            continue
        out_refs = []
        for d in sorted(details, key=lambda x: x.get("package", "")):
            matched = list(d.get("matched_paths", []))
            out_refs.append({"package": d.get("package"), "count": d.get("count"), "matched_paths": matched})
            refs.add(vid, {
                "source": "ui_media_reference",
                "package": d.get("package"),
                "matched_paths": matched,
            })
        entries.append({
            "id": f"ui_media_ref:{vid}",
            "source": "ui_media_reference",
            "asset_id": vid,
            "target_ids": [vid],
            "name": rec["name"],
            "category": rec["category"],
            "references": out_refs,
            "association": rec.get("association"),
            "trigger_context": "Original UI/Blueprint MediaPlayer/FileMediaSource reference; the widget opens the media source and controls playback/looping (see association and the video record).",
            "evidence_source": "analysis/video/video_inventory.json movies[].referenced_by/reference_details/association",
        })
    return {
        "source": "analysis/video/video_inventory.json movies[].reference_details",
        "description": "Original UI/Blueprint package references for videos with no script/data cue target. Package-level evidence only; the UI widget playback state machine selects these movies at runtime.",
        "entry_count": len(entries),
        "entries": entries,
        "summary": {
            "entries": len(entries),
            "distinct_assets": len({e["asset_id"] for e in entries}),
            "reference_instances": sum(len(e["references"]) for e in entries),
        },
    }


def build_gameplay_reference_cues(data, res, refs):
    """Original gameplay Blueprint component/default-property refs to AV assets.

    Only assets that still have no reference from any earlier scan are emitted.
    """
    sm = data["analysis/gameplay/search_mode.json"]
    collected = {}
    for bp in sm.get("search_blueprints", []):
        pkg = bp.get("package")
        if not pkg:
            continue
        candidates = []
        for prop, val in sorted((bp.get("class_default_properties") or {}).items()):
            if isinstance(val, str) and val.startswith("@ref:/Game/"):
                candidates.append((f"class_default_properties.{prop}", val))
        for comp in bp.get("components") or []:
            cname = comp.get("name")
            cclass = comp.get("class")
            for prop, val in sorted((comp.get("properties") or {}).items()):
                if isinstance(val, str) and val.startswith("@ref:/Game/"):
                    candidates.append((f"components[{cname}:{cclass}].{prop}", val))
        for prop_path, val in candidates:
            ap = val[len("@ref:"):].strip()
            s = strip_package_suffix(ap)
            cid = None
            if s in res.flip_by_path:
                cid = res.flip_by_path[s]
            elif s in res.video_by_package:
                cid = res.video_by_package[s]
            else:
                for cand in (s, s + "." + s.rsplit("/", 1)[-1]):
                    if cand in res.audio_by_source:
                        cid = res.audio_by_source[cand]
                        break
            if not cid:
                continue
            collected.setdefault(cid, []).append({
                "package": pkg,
                "property_path": prop_path,
                "asset_path": ap,
            })
    entries = []
    for cid in sorted(collected):
        if refs.refs.get(cid):
            continue
        d = res.catalog[cid]
        recs = sorted(collected[cid], key=lambda r: (r["package"], r["property_path"], r["asset_path"]))
        for r in recs:
            refs.add(cid, {
                "source": "gameplay_asset_reference",
                "package": r["package"],
                "property_path": r["property_path"],
                "asset_path": r["asset_path"],
            })
        entries.append({
            "id": f"gameplay_ref:{cid}",
            "source": "gameplay_asset_reference",
            "asset_id": cid,
            "target_ids": [cid],
            "name": d["name"],
            "category": d["category"],
            "references": recs,
            "reference_count": len(recs),
            "trigger_context": "Original gameplay Blueprint component/default-property reference. Confirms the asset is wired to this Blueprint component; the runtime visibility/play condition is gameplay logic not decoded by this cue map.",
            "evidence_source": "analysis/gameplay/search_mode.json search_blueprints[].class_default_properties/components[].properties @ref:/Game paths",
        })
    return {
        "source": "analysis/gameplay/search_mode.json search_blueprints",
        "description": "Gameplay Blueprint component/default-property references to AV assets with no script/data/text/package/UI reference in this cue map. Package/component-level evidence only; runtime trigger logic is not decoded here.",
        "entry_count": len(entries),
        "entries": entries,
        "summary": {
            "entries": len(entries),
            "distinct_assets": len({e["asset_id"] for e in entries}),
            "reference_instances": sum(e["reference_count"] for e in entries),
        },
    }


def build_out_of_scope(data):
    ec = data["analysis/gameplay/event_scripts_decoded.json"]
    occurrences = {cmd: [] for cmd in OUT_OF_SCOPE_SPECS}
    for asset in sorted(ec["assets"], key=lambda a: a["event_script_relative_path"]):
        for exp in sorted(asset["exports"], key=lambda e: e["export_index"]):
            short = short_class(exp["class_name"])
            if short not in occurrences:
                continue
            occurrences[short].append({
                "script": asset["event_script_relative_path"],
                "export_index": exp["export_index"],
                "export_name": exp.get("name"),
                "properties": norm_props(exp),
            })
    commands = {}
    for cmd in sorted(OUT_OF_SCOPE_SPECS):
        reason_code, reason, next_probe = OUT_OF_SCOPE_SPECS[cmd]
        occ = sorted(occurrences[cmd], key=lambda x: (x["script"], x["export_index"]))
        commands[cmd] = {
            "reason_code": reason_code,
            "reason": reason,
            "next_probe": next_probe,
            "count": len(occ),
            "occurrences": occ,
        }
    return {
        "policy": "AV-adjacent script commands whose targets are non-AV assets (textures, fonts, staff-roll data, level sequences, 2D player animation) or UI timing with no AV asset property. All actual AV asset targets are in script_cues.",
        "commands": commands,
        "counts": {cmd: commands[cmd]["count"] for cmd in sorted(commands)},
        "total_occurrences": sum(commands[cmd]["count"] for cmd in commands),
    }


def build_unresolved(data, audio, video, catalog, script_cues, script_ctx, av_unref=None):
    entries = []
    # 1) Decoded payload cache unavailable on this host.
    entries.append({
        "id": "payload_cache_absent",
        "kind": "payload_cache_absent",
        "blocking_for_runtime_probe": True,
        "summary": "Decoded WAV/MP4 payload caches are absent in this workspace; the original UE5 core cache contains game archives (pak/ucas/utoc) but no decoded media payloads. Verification is manifest-level (hashes/sizes/formats from committed original-derived manifests), not a fresh re-hash of decoded media bytes.",
        "evidence": {
            "present_sources": [
                "analysis/audio/extracted_manifest.json (e03 898 decoded WAV metadata/hashes)",
                "analysis/audio/audio_fragment.json (x02 890 raw PCM hashes/sizes)",
                "analysis/bundle/manifest.json (BM 890 audio + 85 video raw bundle hashes/sizes)",
                "analysis/video/video_fragment_uniform720.json (U7 85 bundle 720p hashes/sizes)",
                "analysis/video/video_inventory.json (vi 85 original movie metadata/hashes)",
            ],
            "absent_cache_paths": [
                "original decoded WAV cache (e03 input; path not stored in manifest)",
                "prepared e10 movie output directory (not committed; output hashes in e10 manifest)",
                "decoded WAV/MP4 payload files in the local original cache",
            ],
        },
        "next_probe": "Restore or extract the decoded WAV/MP4 payload caches (from the original game archives), rerun tools/audio/extract_audio.py and the movie probes, then compare regenerated WAV/MP4 SHA-256 and sizes against this inventory; do not treat manifest-level validation as a fresh payload hash.",
    })
    # 2) Dialogue/VoiceSync/ShowEnding text keys missing a voice asset.
    miss = sorted(script_ctx["dialogue_missing_voice"], key=lambda x: (x["script"], x["export_index"], x["table"], x["key"]))
    for x in miss:
        explicit = bool(x.get("explicit_target_ids"))
        entries.append({
            "id": f"dialogue_missing_voice:{x['table']}:{x['key']}:{x['script']}:{x['export_index']}",
            "kind": "dialogue_text_key_missing_voice",
            "script": x["script"], "export_index": x["export_index"],
            "text_table": x["table"], "text_key": x["key"], "text_key_exists": x.get("text_key_exists"),
            "explicit_voice_path": x.get("explicit_voice_path"),
            "explicit_target_ids": x.get("explicit_target_ids", []),
            "summary": (
                "Dialogue text key has no matching voice/<key> asset; cue falls back to explicit Voice property target(s)."
                if explicit else
                "Dialogue text key exists in localization table but no matching voice/<key> asset exists and no explicit Voice property is serialized."
            ),
            "next_probe": "Inspect original localization/script assets or runtime dialogue trace to confirm intentional silence vs missing VO; for explicit fallback verify SE TextType_SOUL is the intended substitute.",
        })
    # 3) Dialogue commands with no Text property (107: 106 empty props + 1 Auto-only).
    no_text = sorted(script_ctx["dialogue_no_text"], key=lambda x: (x["script"], x["export_index"]))
    entries.append({
        "id": "dialogue_without_text_property",
        "kind": "dialogue_without_text_property",
        "count": len(no_text),
        "summary": f"{len(no_text)} Dialogue commands serialize no Text property (106 have empty property sets and 1 has only Auto=true), so no text key/voice target can be linked statically.",
        "occurrences": no_text,
        "next_probe": "Disassemble/Blueprint-inspect BCS_ChobiCommand_Dialogue execution or capture runtime dialogue table state for these exports; likely text is supplied by surrounding comic/UI state, but this is unconfirmed.",
    })
    # 4) SetVoiceEffect Profile='Abyss' mapping unresolved.
    ve = sorted(script_ctx["set_voice_effect"], key=lambda x: (x["script"], x["export_index"]))
    entries.append({
        "id": "voice_effect_profile_abyss_mapping",
        "kind": "voice_effect_profile_mapping_unresolved",
        "count": len(ve),
        "occurrences": ve,
        "candidate_control_ids": ["voiceeffect/SMX_VoiceAbyss_Reflections", "voiceeffect/SMX_VoiceAbyss_Reverb"],
        "candidate_preset_ids": ["voiceeffect/SEP_VoiceAbyss_Reflections", "voiceeffect/SEP_VoiceAbyss_Reverb", "voiceeffect/SEP_VoiceAbyss_ReverbBand"],
        "summary": "SetVoiceEffect serializes Profile='Abyss' only. The original audio metadata has two candidate SoundMix assets (SMX_VoiceAbyss_Reflections/Reverb) and three preset assets, but no serialized mapping from the profile string to one asset was recovered.",
        "next_probe": "Disassemble/inspect the SetVoiceEffect Blueprint/function or trace SoundMix activation at runtime in CS_EVENT_END07_00, CS_Search_Painting_Bar and CS_Search_Painting_FamRoom; do not guess which SMX asset is active.",
    })
    # 5) Unreferenced assets reported by g05 static scan + text scan.
    audio_ids = {a["id"] for a in audio["assets"]}
    g05 = data["data/audio/audio_cue_manifest.json"]
    unref = sorted(set(g05["unresolved"].get("unreferenced_assets", [])))
    for aid in unref:
        entries.append({
            "id": f"unreferenced_asset:{aid}",
            "kind": "unreferenced_audio_or_control_asset",
            "asset_id": aid,
            "in_audio_inventory": aid in audio_ids,
            "category": aid.split("/", 1)[0],
            "summary": (
                "No static script/text reference found in g05 static scan or our text-key scan."
                if aid in audio_ids else
                "Audio control/preset asset reported unreferenced by g05 static scan; it is not one of the 898 WAV assets."
            ),
            "next_probe": "Check runtime dynamic cue selection, debug/test-only paths, and SoundMix/voice-effect bindings; keep the asset in the inventory regardless. For voices, compare against event 020/270 scripts and PukeyKiss trick flow at runtime.",
        })
    # 6) SE loop metadata discrepancies (authoritative SoundWave vs derived bundle hint).
    for d in audio["loop_discrepancies"]:
        entries.append({
            "id": f"se_loop_discrepancy:{d['asset_id']}",
            "kind": "se_loop_metadata_discrepancy",
            "asset_id": d["asset_id"],
            "original_looping": d["original_looping"],
            "bundle_hint": d["bundle_hint"],
            "fragment_meta_loop": d["fragment_meta_loop"],
            "bundle_meta_loop": d["bundle_meta_loop"],
            "summary": "Original SoundWave properties.looping=true but x02/AF/BM/g05 loop hint is false (derived heuristic only marks BGM or names ending _Loop).",
            "next_probe": d["next_probe"],
        })
    # 7) Video U7/bundle vs e10 prepared-movie policy divergences.
    for d in video["policy_divergences"]:
        entries.append({
            "id": f"video_policy_divergence:{d['video_id']}",
            "kind": "video_u7_e10_policy_divergence",
            **d,
            "summary": "Bundle/U7 uniform720 video entry differs in hash/bytes from the secondary e10 prepared-movie output because e10 used copy/remux_faststart rather than 1280x720 transcode; bundle/U7 is authoritative.",
            "next_probe": "Use U7/bundle 720p entry as runtime authority; if e10 outputs are still consumed anywhere, regenerate them with the x10 uniform720 transcode policy or commit the x10 report so the policy mismatch is documented in that pipeline.",
        })
    # 8) g05 static scan unmapped waves.
    unmapped = sorted(g05["unresolved"].get("unmapped_waves", []))
    entries.append({
        "id": "g05_static_scan_unmapped_waves",
        "kind": "static_scan_unmapped_waves",
        "count": len(unmapped),
        "waves": unmapped,
        "summary": f"{len(unmapped)} of 890 game waves were not referenced by the g05 static package scan; this is a static coverage gap, not evidence the assets are unused (many are referenced by data tables or runtime/dynamic code).",
        "next_probe": "Add a runtime audio-provider audit hook or disassemble dynamic cue lookup (SoundCue/data-table paths) to record actual wave usage; compare with data_cues and by_asset references here.",
    })
    # 9) Omitted control defaults (not serialized in command properties).
    setvol = [c for c in script_cues if c["command"] == "SetBGMVolume"]
    stopbgm = [c for c in script_cues if c["command"] == "StopBGM"]
    playbgm = [c for c in script_cues if c["command"] == "PlayBGM"]
    param_gaps = {
        "SetBGMVolume": {
            "total": len(setvol),
            "missing_volume": sum(1 for c in setvol if "Volume" not in c["properties"]),
            "missing_duration": sum(1 for c in setvol if "Duration" not in c["properties"]),
        },
        "StopBGM": {
            "total": len(stopbgm),
            "missing_fade_out_time": sum(1 for c in stopbgm if "FadeOutTime" not in c["properties"]),
        },
        "PlayBGM": {
            "total": len(playbgm),
            "missing_fade_in_time": sum(1 for c in playbgm if "FadeInTime" not in c["properties"]),
            "missing_fade_out_time": sum(1 for c in playbgm if "FadeOutTime" not in c["properties"]),
            "missing_keep_after_script_end": sum(1 for c in playbgm if "bKeepAfterScriptEnd" not in c["properties"]),
        },
    }
    entries.append({
        "id": "bgm_control_omitted_defaults",
        "kind": "control_default_parameters_not_serialized",
        "parameter_gaps": param_gaps,
        "summary": "Some BGM control commands omit optional float/bool properties. The manifest records them as null; exact runtime defaults are not serialized in the script command and must not be guessed.",
        "next_probe": "Inspect the Blueprint/default handler for these control commands or trace actual BGM fades/volumes at runtime to pin default values.",
    })
    # 10) Static reference coverage gaps for AV assets with no cue/reference at all.
    if av_unref is not None:
        unref_ids = sorted(av_unref)
        unref_counts = collections.Counter(x.split("/", 1)[0] for x in unref_ids)
        unref_fb = [x for x in unref_ids if x.startswith("flipbook/")]
        entries.append({
            "id": "flipbooks_without_static_cue_reference",
            "kind": "flipbooks_without_static_cue_reference",
            "count": len(unref_fb),
            "flipbook_ids": unref_fb,
            "summary": (
                f"{len(unref_fb)} of 74 flipbooks have no script/data/text/package/UI/gameplay-Blueprint static reference in the current cue map. "
                "The effect/coin/glass flipbooks are likely spawned from gameplay Blueprint/particle logic not covered by the committed derived scans. "
                "This is a static coverage gap, not proof these flipbooks are unused."
            ),
            "next_probe": f"Scan original Blueprint/CDO/particle/UMG asset properties for these {len(unref_fb)} flipbook paths or trace runtime PaperFlipbookComponent SetFlipbook calls to recover trigger conditions.",
        })
        in_game = [x for x in unref_ids if not x.startswith("editor_ui/")]
        entries.append({
            "id": "av_assets_without_any_static_reference",
            "kind": "av_assets_without_static_cue_reference",
            "count": len(unref_ids),
            "in_game_count": len(in_game),
            "by_category": {k: unref_counts[k] for k in sorted(unref_counts)},
            "asset_ids": unref_ids,
            "editor_only_excluded_ids": [x for x in unref_ids if x.startswith("editor_ui/")],
            "summary": (
                f"{len(unref_ids)} AV assets have no reference in script/data/text/EventScript-package/package-reference/UI-media/gameplay-Blueprint scans: "
                + ", ".join(f"{k}={v}" for k, v in sorted(unref_counts.items()))
                + f". {len(unref_ids) - len(in_game)} editor_ui assets are engine_vreditor-only and excluded from game mapping. Remaining in-game gaps: "
                + f"{unref_counts.get('flipbook', 0)} flipbooks (see flipbooks_without_static_cue_reference), {unref_counts.get('voice', 0)} voice assets (listed unreferenced by g05), and {unref_counts.get('se', 0)} SE asset (se/TextNext). Static absence is a coverage gap, not proof of non-use."
            ),
            "next_probe": "Instrument runtime audio/anim loaders and scan original Blueprint/particle/UMG assets beyond derived manifests; confirm dynamic voice usage (EVENT_020, EVENT_270, PukeyKiss trick) and TextNext caller.",
        })
    entries.sort(key=lambda e: (e["kind"], e["id"]))
    return entries


def build_policy():
    return {
        "scope": {
            "audio": "898 WAV assets from e03 extracted_manifest: 890 game-scope playable waves (BGM/ME/SE/Voice) + 8 EditorUI engine_vreditor-only WAVs flagged in_game_audio=false and excluded from bundle/cue resolution.",
            "video": "85 original MP4 movies. The authoritative PS4/bundle mapping is U7 uniform720 (x10 style) 85 entries, also matching bundle/manifest.json video entries; vi supplies original source metadata/hashes/associations; e10 prepared_movies_manifest is secondary evidence and has 19 policy divergences.",
            "flipbooks": "74 PaperFlipbook assets from flipbook_manifest (61 fam, 13 ui), with source WebP hashes and converted zlib atlas page hashes.",
            "out_of_scope": "Non-AV targets referenced by scripts (textures, fonts, staff-roll data assets, level sequence, 2D player animation textures) and UI timing commands are listed in out_of_scope, not counted as AV assets.",
        },
        "audio_policy": {
            "id_format": "g05/bundle canonical IDs: <cat>/<name> with original case preserved for game assets (bgm, me, se, voice); editor assets use editor_ui/<name>. Bundle/AF paths are lower-case audio/<catlower>/<name>; mapping key is canonical ID exact-case.",
            "identity_authority": "Bundle/manifest.json has 890 audio entries whose hashes/sizes equal x02 raw fragment entries; e03 game WAV container bytes = raw_size + 44-byte WAV header; decoded WAV sha256 in e03 is distinct from raw PCM sha256 in x02/BM.",
            "loop_authority": "Original data/gameplay/audio_metadata.json SoundWave properties.looping is authoritative. x02/AF/BM meta.loop and g05 flags 'loop' are a derived heuristic (BGM category or name ending _Loop via tools/assets/convert_audio.py) and differ on 4 SE assets; those are listed in loop_discrepancies and unresolved.",
            "source_format": "All 898 decoded WAVs are 16-bit PCM; 890 game waves are 48 kHz x889 and 44.1 kHz x1; pocket/stream residency from x02/BM compact bundle metadata.",
            "sound_controls": "g05/b12 audio controls: 4 SoundClasses, 1 SoundMix, 1 SoundAttenuation, 5 VoiceEffect preset/mix assets; runtime mix/fade/ducking parameters come from g05 mix and are copied to cue_map.runtime_mix.",
        },
        "video_policy": {
            "runtime_asset": "x10/U7 bundle entries video/movie_00.mp4..movie_84.mp4 map one-to-one in index order to e10 filename order (same unique movie basename). Runtime path is /app0/assets/video/movie_XX.mp4; bundle storage=loose, resident=ondemand, align=4096, 1280x720 H.264/AAC (84 audio, 1 silent T_FAM_RULE_CUTIN).",
            "mapping": "U7 index 00..84 == e10 filename order; basename matches vi name uniquely (vi order differs). e10 source_relpath == vi pak_path_relative_to_mount and e10 input hash/bytes == vi original hash/bytes for 85/85. U7 note relative paths flatten 17 standby nested paths but basename remains unique.",
            "authority_vs_e10": "U7/bundle hash/size is authoritative. e10 actions: 66 transcode match U7 hash, 18 copy + 1 remux_faststart differ (19 divergences) and preserve/remux original dimensions instead of 1280x720. e10 output paths (/app0/movies/movie_XX.mp4) are secondary and not the shipped runtime path.",
            "loop_and_transition": "Video files carry no loop flag; looping/transition/reopen is caller-held via DA_ComicMovie MediaPlayerOptions, PlayFullscreenMovie properties, PlaySkillMovie/SkillData asset context. e10 uses output metadata only for pretranscoded comparison; use U7 hashes for runtime assets.",
            "playback": "H.264 yuv420p with AAC LC 48 kHz stereo for 84/85; T_FAM_RULE_CUTIN has no audio. Original dimensions 2560x1440 x66, 1920x1080 x18, 1320x600 x1 are compressed to uniform 1280x720 in U7.",
        },
        "flipbook_policy": {
            "inventory": "74 flipbook assets (61 fam, 13 ui), 1762 playback frames, 624 unique frames, 77 zlib atlas pages from flipbook_manifest; source WebP sha256/bytes and atlas page sha256 are recorded per asset.",
            "loop": "loop is true 37 / false 37; loop_source is default_policy 54 or fam_animation_data_asset 20 (DA_FamAnim binding overrides). fam_bindings on each flipbook record states front/back/looping/keep_loaded.",
            "runtime": "Source WebP/VP8X animation -> RGBA8 atlas pages; PS4 renderer must upload zlib-decoded atlas pages and respect fam_bindings/loop/keep_loaded plus cue_map script/data overrides (PlayFullscreenFlipbook Loop/Opacity/Fade, ShowComicFlipbook fade/placement).",
        },
        "cue_resolution_policy": {
            "script_cues": "Decoded EventScripts (126 assets, 6,547 exports) scanned for AV commands. Paths resolve exactly via stem matching against original SoundWave asset paths, SoundCue paths, video package/name, flipbook asset/name, or DA_FamAnim package path; SoundCue targets expand to variant SoundWaves.",
            "dialogue_voice": "Dialogue/VoiceSyncDialogue/ShowEnding text key -> voice/<key> with exact key==asset name (698 links across 7 text tables). 6 dialogue text keys lack a voice asset; 107 Dialogue commands have no Text property; all are listed in unresolved.",
            "fam_animation": "PlayFamAnim/PlaySearchFamAnim/PlayFamAnimNoVoice/PlayFamAnimKeepCamera/PreloadFamAnim resolve direct DA_FamAnim paths exactly; tag values resolve through CT_MovieSource_Fam_V3 root/subtable rules to candidate DAs and their backing media/flipbook assets. Dynamic context (alcohol/level/phase) remains runtime.",
            "chooser_dynamic": "Tags that point to a chooser result map to the full set of distinct asset results of that subtable (e.g. Idle tag -> 22 candidate DAs); cue_map records candidate sets, not false single targets. The demo chooser table is preserved but scripts use shipping CT_MovieSource_Fam_V3.",
            "skill_trailing_underscore": "Nine skill item SkillVideo paths end with '_' before the movie basename (e.g. T_PLAYER_LIGHTER_A_); resolver strips trailing underscore alias to map to the 85 original movie names. This is confirmed by unique basename match.",
            "stopse_labels": "StopSE resolves named loops via PlaySE Name labels within the decoded script set (Painful, END02_Footstep, EndNoise); all 4 StopSE commands resolve to real SE waves.",
            "set_voice_effect": "SetVoiceEffect Profile='Abyss' has no serialized asset pointer; unresolved entry lists candidate SoundMix/preset controls and next probe, target_ids empty.",
            "package_reference_fallback": "Audio assets with no script/data/text/SoundCue/EventScript-package reference are matched against original package-level used_by references in b12 (mostly UMG widgets, Blueprints, LevelSequences). UI videos with no script/data cue are matched via vi original WB_* package reference_details. Flipbook assets with no reference are matched against original gameplay Blueprint component properties in search_mode.json (BP_InteractObject_Rabbit.SmokeFlipbook -> PF_RabbitSmoke_Temp). These are package/component-level references, not decoded trigger events; dynamic runtime trigger logic remains runtime work.",
            "unknown_policy": "No guessed targets: a cue with no verified asset link has unresolved status and is listed in cue_map.unresolved; all script cue target_ids must exist in target_catalog. Data cue target links resolve via original data asset fields.",
        },
    }


def build_cue_map(data, sources, audio, video, flipbooks, catalog):
    refs = RefIndex(catalog)
    res = Resolver(data, audio, video, flipbooks, catalog)
    text_links, text_lookup = build_text_voice_links(data, catalog, refs)
    text_keys = {
        (t["name"], e["key"])
        for t in data["data/gameplay/text.json"]["data"]["tables"]
        for e in t["entries"]
    }
    script_cues, script_ctx = build_script_cues(data, res, refs, text_lookup, text_keys)
    data_cues, _ = build_data_cues(data, res, refs)
    sound_cues = build_sound_cue_assets(data, res, refs)
    pkg_scan = build_audio_package_scan(data, res, refs)
    package_refs = build_package_reference_cues(data, res, refs)
    ui_media_refs = build_ui_media_reference_cues(video, res, refs)
    gameplay_refs = build_gameplay_reference_cues(data, res, refs)
    out_of_scope = build_out_of_scope(data)
    by_asset, referenced_count = refs.finish()
    av_ids = {a["id"] for a in audio["assets"]} | {v["id"] for v in video["assets"]} | {f["id"] for f in flipbooks["assets"]}
    av_ref = {cid for cid in av_ids if by_asset[cid]["ref_count"] > 0}
    av_unref = sorted(av_ids - av_ref)
    unresolved = build_unresolved(data, audio, video, catalog, script_cues, script_ctx, av_unref=av_unref)

    cmd_counts = collections.Counter(c["command"] for c in script_cues)
    status_counts = collections.Counter(c["resolution"]["status"] for c in script_cues)
    unref_kinds = collections.Counter(e["kind"] for e in unresolved)
    g05 = data["data/audio/audio_cue_manifest.json"]
    summary = {
        "audio_assets": len(audio["assets"]),
        "video_assets": len(video["assets"]),
        "flipbook_assets": len(flipbooks["assets"]),
        "av_assets_total": len(av_ids),
        "target_catalog_entries": len(catalog),
        "target_catalog_audio": sum(1 for d in catalog.values() if d["kind"] == "audio"),
        "target_catalog_video": sum(1 for d in catalog.values() if d["kind"] == "video"),
        "target_catalog_flipbook": sum(1 for d in catalog.values() if d["kind"] == "flipbook"),
        "target_catalog_sound_cue": sum(1 for d in catalog.values() if d["kind"] == "sound_cue"),
        "script_cues": len(script_cues),
        "script_cues_by_command": {k: cmd_counts[k] for k in sorted(cmd_counts)},
        "script_cues_by_status": {k: status_counts[k] for k in sorted(status_counts)},
        "script_cue_distinct_target_assets": len({t for c in script_cues for t in c["target_ids"]}),
        "audio_controls": len(audio["controls"]),
        "sound_cue_assets": len(sound_cues),
        "text_voice_links": text_links["link_count"],
        "audio_package_scan_entries": pkg_scan["entry_count"],
        "package_reference_cues": package_refs["entry_count"],
        "ui_media_reference_cues": ui_media_refs["entry_count"],
        "gameplay_reference_cues": gameplay_refs["entry_count"],
        "data_cue_counts": {
            "game_levels": data_cues["game_level_bgm"]["counts"]["levels"],
            "game_level_bgm_cues": data_cues["game_level_bgm"]["counts"]["cues"],
            "game_level_battle_bgm": data_cues["game_level_bgm"]["counts"]["battle_cues"],
            "game_level_search_bgm": data_cues["game_level_bgm"]["counts"]["search_cues"],
            "skill_video_cues": data_cues["skill_videos"]["counts"]["skill_video_cues"],
            "fam_mouth_clips": data_cues["fam_mouth_clips"]["counts"]["clips"],
            "fam_trick_cutin_entries": data_cues["fam_trick_cutin"]["counts"]["entries"],
            "chobi_flipbook_refs": data_cues["chobi_flipbook_refs"]["counts"]["flipbook_refs"],
            "souls": data_cues["souls_flipbooks"]["counts"]["souls"],
            "souls_flipbook_refs": data_cues["souls_flipbooks"]["counts"]["flipbook_refs"],
            "souls_distinct_flipbooks": data_cues["souls_flipbooks"]["counts"]["distinct_flipbooks"],
            "nega_pulse": 1,
            "comic_movie_data_assets": data_cues["comic_movies"]["counts"]["comic_data_assets"],
            "fam_animations": data_cues["fam_animations"]["counts"]["animations"],
            "fam_animations_media": data_cues["fam_animations"]["counts"]["by_backend"].get("media", 0),
            "fam_animations_flipbook": data_cues["fam_animations"]["counts"]["by_backend"].get("flipbook", 0),
            "chooser_tables": len(data_cues["chooser_tables"]["tables"]),
            "chooser_shipping_tags": data_cues["chooser_tables"]["shipping_tag_count"],
            "chooser_tag_candidate_sets": len(data_cues["chooser_tables"]["tag_candidates"]),
        },
        "by_asset": {
            "catalog_entries": len(by_asset),
            "referenced_entries": referenced_count,
            "av_assets_referenced": len(av_ref),
            "av_assets_without_static_cue_reference": len(av_unref),
            "av_assets_without_static_cue_reference_ids": av_unref,
        },
        "unresolved_entries": len(unresolved),
        "unresolved_by_kind": {k: unref_kinds[k] for k in sorted(unref_kinds)},
        "out_of_scope_commands": len(out_of_scope["commands"]),
        "out_of_scope_occurrences": out_of_scope["total_occurrences"],
        "g05_unresolved_refs": {
            "unreferenced_assets": len(g05["unresolved"].get("unreferenced_assets", [])),
            "unmapped_waves": len(g05["unresolved"].get("unmapped_waves", [])),
            "unresolved_sound_class": len(g05["unresolved"].get("unresolved_sound_class", [])),
            "ambiguous_name_refs": len(g05["unresolved"].get("ambiguous_name_refs", [])),
            "unresolved_refs": len(g05["unresolved"].get("unresolved_refs", [])),
        },
    }
    cue_map = {
        "schema": CUE_SCHEMA,
        "task": TASK,
        "description": "Authoritative cue map linking original EventScripts, data assets and text tables to the 898 WAV / 85 MP4 / 74 flipbook assets.",
        "generator": {"path": GENERATOR, "deterministic": True, "timestamps": False},
        "sources": sources,
        "policy": build_policy(),
        "summary": summary,
        "target_catalog": catalog,
        "audio_controls": audio["controls"],
        "runtime_mix": {
            "mix": g05["mix"],
            "sound_classes": g05["sound_classes"],
            "bgm_families": g05["bgm_families"],
            "se_numbered_groups": g05["se_numbered_groups"],
            "sound_cue_runtime_policy": "Runtime mix model from g05: BGM two-slot crossfade, SFX pool, Voice 2 slots with BGM ducking; volumes are normalized bus gains from g05 mix. Controls list links SoundMix/SoundClass/Attenuation/VoiceEffect source assets.",
        },
        "sound_cue_assets": sound_cues,
        "script_cues": script_cues,
        "script_cue_playse_labels": script_ctx["labels"],
        "data_cues": data_cues,
        "script_audio_package_refs": pkg_scan,
        "package_reference_cues": package_refs,
        "ui_media_reference_cues": ui_media_refs,
        "gameplay_reference_cues": gameplay_refs,
        "text_voice_links": text_links,
        "by_asset": by_asset,
        "unresolved": unresolved,
        "out_of_scope": out_of_scope,
    }
    return cue_map


def build_inventory(sources, audio, video, flipbooks):
    game = [r for r in audio["assets"] if r["in_game_audio"]]
    audio_ids = [r["id"] for r in audio["assets"]]
    video_ids = [v["id"] for v in video["assets"]]
    fb_ids = [f["id"] for f in flipbooks["assets"]]
    wav_math_ok = sum(
        1 for r in audio["assets"]
        if 44 + r["decoded"]["frames"] * r["format"]["channels"] * (r["format"]["bits_per_sample"] // 8) == r["decoded"]["bytes"]
        and r["decoded"]["duration_samples"] == r["decoded"]["frames"]
    )
    raw_ok = sum(
        1 for r in game
        if r["raw_bytes"] == r["decoded"]["bytes"] - 44
        and r["fragment"]["sha256"] == r["bundle"]["sha256"]
        and r["fragment"]["raw_size"] == r["bundle"]["raw_size"]
    )
    sample_math_ok = sum(
        1 for r in game
        if abs(r["raw_bytes"] / (r["format"]["sample_rate"] * r["format"]["channels"] * 2) - r["duration_seconds"]) <= 1e-6
    )
    cross_checks = {
        "audio_ids_unique": len(audio_ids) == len(set(audio_ids)),
        "audio_total_898_game_890_editor_8": len(audio["assets"]) == 898 and len(game) == 890 and len(audio["assets"]) - len(game) == 8,
        "audio_wav_header_sample_math_ok": {"ok": wav_math_ok, "expected": 898},
        "audio_raw_pcm_bundle_equal_and_header_math": {"ok": raw_ok, "expected": 890},
        "audio_duration_from_raw_pcm_ok": {"ok": sample_math_ok, "expected": 890},
        "video_ids_unique": len(video_ids) == len(set(video_ids)),
        "video_total_85_mapping_checks": video["mapping_validation"]["checks"],
        "flipbook_ids_unique": len(fb_ids) == len(set(fb_ids)),
        "flipbook_total_74": len(fb_ids) == 74,
        "av_ids_unique_across_kinds": len(set(audio_ids) | set(video_ids) | set(fb_ids)) == len(audio_ids) + len(video_ids) + len(fb_ids),
    }
    summary = {
        "av_asset_totals": {
            "audio_assets": len(audio["assets"]),
            "audio_game_playable": len(game),
            "audio_editor_only": len(audio["assets"]) - len(game),
            "video_assets": len(video["assets"]),
            "flipbook_assets": len(flipbooks["assets"]),
            "total_inventory_assets": len(audio["assets"]) + len(video["assets"]) + len(flipbooks["assets"]),
        },
        "audio": audio["summary"],
        "video": video["summary"],
        "flipbooks": flipbooks["summary"],
        "bundle_authority": {
            "audio_bundle_entries_game": 890,
            "video_bundle_entries": 85,
            "video_bundle_fragment": video["bundle_fragment"],
            "e10_secondary_policy": "secondary only; 66 hashes match U7, 19 policy divergences listed in video.policy_divergences and cue_map.unresolved",
        },
        "cue_map_file": "analysis/av/cue_map.json",
        "docs_file": "docs/audio/av_inventory.md",
    }
    return {
        "schema": INV_SCHEMA,
        "task": TASK,
        "description": "Authoritative inventory of original audio (898 WAV), video (85 MP4) and flipbook (74) assets with format/size/hash/source metadata and cross-manifest checks.",
        "generator": {"path": GENERATOR, "deterministic": True, "timestamps": False, "source_count": len(sources)},
        "sources": sources,
        "policy": build_policy(),
        "summary": summary,
        "cross_checks": cross_checks,
        "audio": audio,
        "video": video,
        "flipbooks": flipbooks,
    }


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        cells = []
        for c in row:
            cells.append(str(c).replace("|", "\\|").replace("\n", " "))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def render_markdown(inv, cue):
    s = inv["summary"]
    aud = s["audio"]
    vid = s["video"]
    fb = s["flipbooks"]
    cs = cue["summary"]
    lines = []
    lines.append("# Audio/Video Asset Inventory and Cue Map (p56)")
    lines.append("")
    lines.append("Generated deterministically by `tools/av/build_av_inventory.py`. Do not edit by hand; rerun the generator and validator. "
                 "No timestamps or machine-specific workspace paths are embedded. The JSON artifacts are authoritative; this document is the human-readable summary.")
    lines.append("")
    lines.append("## Authority and scope")
    lines.append("")
    lines.append("- **Audio:** 898 original WAVs from `analysis/audio/extracted_manifest.json` (e03): **890 in-game playable** waves (BGM 31, ME 6, SE 144, Voice 709) plus **8 EditorUI engine_vreditor-only** WAVs flagged `in_game_audio=false` and excluded from the game bundle/cue mapping.")
    lines.append("- **Video:** **85 original MP4s**. The authoritative PS4 bundle mapping is `analysis/video/video_fragment_uniform720.json` (U7) and `analysis/bundle/manifest.json` (85 video entries): `video/movie_00.mp4`..`movie_84.mp4`, all 1280x720, loose/ondemand, align 4096. `analysis/video/video_inventory.json` (vi) supplies original source metadata/associations; `analysis/video/prepared_movies_manifest.json` (e10) is **secondary evidence only** and has 19 action-policy divergences.")
    lines.append("- **Flipbooks:** **74 PaperFlipbook assets** (61 fam, 13 ui) from `analysis/flipbooks/flipbook_manifest.json`, with source WebP hashes/sizes and 77 converted zlib atlas pages.")
    lines.append("- **Source of truth:** original shipping bundle/manifests, original SoundWave metadata, decoded EventScripts, original data assets and localization tables. No clean-room placeholders. Console GNM/audio/video runtime behaviour is **PS4-PENDING**; this task provides host asset evidence and deterministic cue metadata only.")
    lines.append("")
    lines.append("## Asset totals")
    lines.append("")
    lines.append(md_table(["Kind", "Assets", "Bytes (canonical)", "Duration / frames", "Notes"], [
        ["WAV total (898)", aud["total_assets"], f"{aud['wav_total_bytes']:,}", f"{aud['duration_seconds_total']:.6f} s / {aud['frames_total']:,} frames", "e03 decoded WAV; 16-bit PCM"],
        ["  game playable", aud["game_assets"], f"{aud['game_wav_bytes']:,}", f"{aud['duration_seconds_game']:.6f} s", f"raw PCM {aud['raw_pcm_game_bytes']:,} B = WAV - 44 B header"],
        ["  editor-only", aud["editor_only_assets"], f"{aud['editor_wav_bytes']:,}", f"{aud['duration_seconds_editor']:.6f} s", "engine_vreditor UI sounds; not in bundle"],
        ["Video original", vid["movie_count"], f"{vid['original_bytes']:,}", f"{vid['original_duration_seconds']:.6f} s / {vid['original_video_frames']:,} frames", "vi original MP4 metadata"],
        ["Video PS4 bundle (U7)", vid["movie_count"], f"{vid['bundle_bytes']:,}", "1280x720 uniform720 transcode", "authoritative bundle entries"],
        ["Video e10 secondary", vid["movie_count"], f"{vid['e10_secondary_output_bytes']:,}", "66 U7-match; 19 divergences", "NOT the runtime authority"],
        ["Flipbooks", fb["flipbook_count"], f"{fb['source_webp_bytes']:,} WebP source", f"{fb['playback_frames']} playback frames / {fb['unique_frames_manifest']} unique", f"atlas raw {fb['atlas_raw_bytes']:,} B across {fb['atlas_pages']} zlib pages"],
    ]))
    lines.append("")
    lines.append("## Audio inventory")
    lines.append("")
    lines.append("Canonical IDs preserve original case: `bgm/<name>`, `me/<name>`, `se/<name>`, `voice/<name>`; editor assets use `editor_ui/<name>`. Bundle/AF paths are lower-case `audio/<catlower>/<name>` paired by canonical ID.")
    lines.append("")
    cat_rows = []
    for cat, st in aud["by_category"].items():
        cat_rows.append([cat, st["count"], f"{st['decoded_bytes']:,}", f"{st['raw_bytes']:,}", f"{st['duration_seconds']:.6f}", json.dumps(st["sample_rates"], sort_keys=True), json.dumps(st["channels"], sort_keys=True)])
    lines.append(md_table(["Category", "Count", "Decoded WAV bytes", "Raw PCM bytes", "Duration (s)", "Sample rates", "Channels"], cat_rows))
    lines.append("")
    lines.append(f"- **Format:** sample rates `{json.dumps(aud['sample_rates'], sort_keys=True)}`, channels `{json.dumps(aud['channels'], sort_keys=True)}`, bits `{json.dumps(aud['bits_per_sample'], sort_keys=True)}` (all 16-bit PCM WAV; game 48 kHz x889 + 44.1 kHz x1).")
    lines.append(f"- **Bundle packs (game audio):** `{json.dumps(aud['bundle_audio_pack_counts'], sort_keys=True)}`; storage `{json.dumps(aud['bundle_storage_counts'], sort_keys=True)}`; x02 residency `{json.dumps(aud['fragment_residency_counts'], sort_keys=True)}`; streaming mode `{json.dumps(aud['streaming_mode_counts'], sort_keys=True)}`.")
    lines.append(f"- **Loop metadata:** original SoundWave `properties.looping=true` on **{aud['loop_original_true']}** game assets (31 BGM + 6 SE); derived bundle/x02 hint true on **{aud['loop_bundle_hint_true']}**; **{aud['loop_discrepancy_count']}** discrepancies, all SE assets listed below. **Original SoundWave metadata is authoritative**; bundle/x02 `meta.loop` is a heuristic (BGM category or name ending `_Loop`).")
    sc_ref_status = {cid.split("/", 1)[1]: cue["by_asset"][cid]["ref_count"] for cid in sorted(cue["by_asset"]) if cid.startswith("soundcue/")}
    sc_used = ", ".join(f"`{n}` x{c}" for n, c in sc_ref_status.items() if c)
    sc_unused = ", ".join(f"`{n}`" for n, c in sc_ref_status.items() if not c)
    lines.append(f"- **Sound system:** {aud['controls_count']} controls (1 SoundAttenuation, 4 SoundClass, 1 SoundMix, 5 VoiceEffect assets), {aud['audio_cue_graphs_count']} SoundCue graphs, {aud['original_audio_metadata_cues']} original SoundWave metadata cues, {aud['original_audio_metadata_distinct_ids']} distinct raw cue IDs expanded to {aud['game_assets']} unique `<cat>/<id>` IDs. Of the 5 SoundCue graphs, {sum(1 for c in sc_ref_status.values() if c)} are referenced by decoded script cues ({sc_used}); {sc_unused} have no static script/data reference in the current cue map and remain unreferenced in `by_asset` (they are SoundCue assets, not counted in the 1,057 WAV/MP4/flipbook assets). See `cue_map.runtime_mix` for volumes/fades/ducking/pooling and `cue_map.audio_controls`.")
    lines.append("")
    lines.append("### Loop discrepancies (SE metadata)")
    lines.append("")
    lines.append(md_table(["Asset ID", "Original looping", "Bundle/x02 hint", "Signed/comment"], [
        [d["asset_id"], d["original_looping"], d["bundle_hint"], "authoritative original vs heuristic bundle hint"]
        for d in inv["audio"]["loop_discrepancies"]
    ]))
    lines.append("")
    lines.append("### Audio controls")
    lines.append("")
    lines.append(md_table(["Control ID", "Kind", "Source asset", "Runtime meaning"], [
        [c["id"], c["kind"], c["source_asset"], json.dumps(c["runtime"], ensure_ascii=False)[:180] + ("..." if len(json.dumps(c["runtime"], ensure_ascii=False)) > 180 else "")]
        for c in cue["audio_controls"]
    ]))
    lines.append("")
    lines.append("Runtime mix defaults from g05: BGM A/B slots with 100 ms fade-in / 400 ms crossfade, SFX pool 16/24 with max 4 per cue, Voice 2 slots, voice-active ducking of BGM gain 0.398 (50 ms attack / 250 ms release), bus gains Master/BGM/SFX/Voice/UI = 1.0. These are original compact manifest runtime model values, not a PS4 hardware claim.")
    lines.append("")
    lines.append("## Video inventory")
    lines.append("")
    lines.append(f"- **Original source:** {vid['movie_count']} MP4s, {vid['original_bytes']:,} B, {vid['original_duration_seconds']:.6f} s, {vid['original_video_frames']:,} frames; H.264 yuv420p, AAC LC 48 kHz stereo on {vid['audio_present']}/85 (silent: `T_FAM_RULE_CUTIN`).")
    lines.append(f"- **Original resolution/fps:** `{json.dumps(vid['original_resolutions'], sort_keys=True)}`, `{json.dumps(vid['original_fps'], sort_keys=True)}`; **PS4 bundle (U7):** `{json.dumps(vid['bundle_resolutions'], sort_keys=True)}`, fps `{json.dumps(vid['bundle_fps'], sort_keys=True)}`.")
    lines.append(f"- **Category breakdown:** " + "; ".join(f"{k}: {v['count']} movies / {v['original_bytes']:,} B orig / {v['bundle_bytes']:,} B bundle" for k, v in vid["by_category"].items()) + ".")
    lines.append(f"- **Mapping validation:** U7=85 bundle entries, e10 filename order=U7 index order, unique basename mapping to vi=85; e10 input/source match vi=85; U7 hash equals e10 output hash on **{vid['movie_count'] - vid['policy_divergence_count']}/85** and differs on **{vid['policy_divergence_count']}** (18 copy + 1 remux_faststart). The 17 U7 note flattened standby paths still match vi by unique basename.")
    lines.append(f"- **Reference graph (vi):** {vid['reference_edges']} movie-to-package edges, {vid['movies_with_reference']} movies referenced; all 85 movies referenced by at least one original package.")
    lines.append("")
    lines.append("### Video policy divergences (U7/bundle authoritative vs e10 secondary)")
    lines.append("")
    lines.append(md_table(["#", "Movie", "e10 action", "e10 dims", "U7 dims", "U7 bundle sha256 (prefix)", "e10 output sha256 (prefix)"], [
        [d["index"], d["name"], d["e10_action"], f"{d['e10_output_dims'][0]}x{d['e10_output_dims'][1]}", f"{d['u7_dims'][0]}x{d['u7_dims'][1]}",
         d["u7_bundle_sha256"][:16], d["e10_output_sha256"][:16]]
        for d in inv["video"]["policy_divergences"]
    ]))
    lines.append("")
    lines.append("For all 85 videos the bundle/U7 entry (`sha256`, `raw_size`) is the runtime asset authority; e10 output hashes/sizes/dimensions are preserved only as secondary pipeline evidence. `PlayMovie`/`PlaySkillMovie`/`PlayFullscreenMovie` targets in the cue map resolve to U7 bundle video IDs.")
    lines.append("")
    lines.append("## Flipbook inventory")
    lines.append("")
    lines.append(md_table(["Category", "Count"], [[k, v] for k, v in fb["by_category"].items()]))
    lines.append("")
    lines.append(f"- **Totals:** {fb['flipbook_count']} flipbooks; {fb['playback_frames']} playback frames ({fb['unique_frames_manifest']} unique); {fb['atlas_pages']} zlib atlas pages; source WebP {fb['source_webp_bytes']:,} B; atlas raw {fb['atlas_raw_bytes']:,} B.")
    lines.append(f"- **Groups:** `{json.dumps(fb['by_group'], sort_keys=True)}`; fps `{json.dumps(fb['fps_histogram'], sort_keys=True)}`; loop true/false = {fb['loop_true']}/{fb['loop_false']}; loop source `{json.dumps(fb['loop_source_histogram'], sort_keys=True)}`; fam-bound flipbooks {fb['fam_bound_flipbooks']}.")
    lines.append(f"- **Materials:** `{json.dumps(fb['default_material_histogram'], sort_keys=True)}`. Every flipbook record in the JSON inventory keeps canvas/content rect, pixel format, fps, frames, atlas pages with hashes, keyframes, source WebP hash/size and DA_FamAnim bindings.")
    lines.append("")
    lines.append("## Cue map")
    lines.append("")
    lines.append(f"The cue map has **{cs['target_catalog_entries']:,}** target catalog entries ({cs['target_catalog_audio']} audio + {cs['target_catalog_video']} video + {cs['target_catalog_flipbook']} flipbook + {cs['target_catalog_sound_cue']} SoundCue graph nodes), **{cs['script_cues']:,}** decoded script AV cue rows, data cue tables, {cs['audio_package_scan_entries']} script-package audio scan records, {cs['text_voice_links']} text→voice links, {cs['package_reference_cues']} package-reference cues, {cs['ui_media_reference_cues']} UI media-reference cues, {cs['gameplay_reference_cues']} gameplay Blueprint-reference cue entries, per-asset references (`by_asset`) and explicit unresolved/out-of-scope lists.")
    lines.append("")
    lines.append("### Script AV cues by command")
    lines.append("")
    sc_rows = [[k, v] for k, v in cs["script_cues_by_command"].items()]
    sc_rows.append(["**Total**", f"**{cs['script_cues']:,}**"])
    lines.append(md_table(["Command", "Cue rows"], sc_rows))
    lines.append("")
    lines.append("Resolution status counts: `" + json.dumps(cs["script_cues_by_status"], sort_keys=True) + "`. Every script cue's `target_ids` resolves to `target_catalog`; `metadata` carries transition/fade/loop/volume notes per command, while `runtime_mix` holds global bus gains, fades, ducking and pooling. `ScriptCue` path-typed properties are normalized in `properties`; raw decoded script evidence remains in `analysis/gameplay/event_scripts_decoded.json` (source hash pinned).")
    lines.append("")
    lines.append("### Data cues")
    lines.append("")
    dc = cs["data_cue_counts"]
    lines.append(md_table(["Data cue table", "Count"], [
        ["game_levels", dc["game_levels"]], ["game_level_bgm cues", dc["game_level_bgm_cues"]],
        ["  battle BGM", dc["game_level_battle_bgm"]], ["  search BGM", dc["game_level_search_bgm"]],
        ["skill_videos", dc["skill_video_cues"]], ["fam_mouth_clips", dc["fam_mouth_clips"]],
        ["fam_trick_cutin entries", dc["fam_trick_cutin_entries"]], ["chobi flipbook refs", dc["chobi_flipbook_refs"]],
        ["souls", dc["souls"]], ["souls flipbook refs", dc["souls_flipbook_refs"]], ["souls distinct flipbooks", dc["souls_distinct_flipbooks"]],
        ["nega_pulse cues", dc["nega_pulse"]], ["comic movie data assets", dc["comic_movie_data_assets"]],
        ["fam_animations", dc["fam_animations"]], ["  media-backed", dc["fam_animations_media"]], ["  flipbook-backed", dc["fam_animations_flipbook"]],
        ["chooser tables", dc["chooser_tables"]], ["shipping chooser tags", dc["chooser_shipping_tags"]], ["tag candidate sets", dc["chooser_tag_candidate_sets"]],
    ]))
    lines.append("")
    used_chooser_tags = {c["metadata"].get("chooser_tag") for c in cue["script_cues"] if c["metadata"].get("chooser_tag")}
    chooser_candidate_tags = {c["metadata"].get("chooser_tag") for c in cue["script_cues"] if c["resolution"]["status"] == "resolved_chooser_tag_candidates"}
    chooser_direct_tags = sorted(used_chooser_tags - chooser_candidate_tags)
    fam_video_targets = {t for a in cue["data_cues"]["fam_animations"]["animations"] for t in a.get("target_ids", []) if t.startswith("video/")}
    lines.append(f"All 72 FamAnimationData assets are resolved ({dc['fam_animations_media']} media-backed -> {len(fam_video_targets)} distinct videos, {dc['fam_animations_flipbook']} flipbook-backed). Of the {dc['chooser_shipping_tags']} shipping chooser tags, {len(used_chooser_tags)} are referenced by script cues ({len(chooser_candidate_tags)} multi-candidate subtable tags resolved to their full candidate sets, never falsely single-resolved; {len(chooser_direct_tags)} directly resolved tags: " + ", ".join(f"`{t.split('.MainGame.', 1)[-1]}`" for t in chooser_direct_tags) + f"); {dc['chooser_shipping_tags'] - len(used_chooser_tags)} of {dc['chooser_shipping_tags']} tags have no script references in the source scan. `PlayMovie`/`PreloadMovie` resolve DA_ComicMovie_* -> MediaSource -> video. Skill videos resolve via unique basename after trailing-underscore alias normalization. `StopSE` names resolve via `PlaySE` Name labels. `PlayFamTrickCutIn` lists the 9 flipbook candidates from `DA_FamTrickCutIn`.")
    lines.append("")
    lines.append("### Text → voice links")
    lines.append("")
    lines.append(md_table(["Localization table", "Entries", "Voice links"], [
        [t, v["entry_count"], v["voice_links"]] for t, v in cue["text_voice_links"]["by_table"].items()
    ]))
    lines.append("")
    lines.append(f"Total **{cue['text_voice_links']['link_count']}** links to **{cue['text_voice_links']['distinct_voice_assets']}** distinct voice assets (exact text key == voice asset name). The 11 voice assets with no text-table key are listed under unresolved; 6 dialogue text keys have no voice asset (one has an explicit `TextType_SOUL` fallback).")
    lines.append("")
    lines.append("### Script audio package scan (static coverage)")
    lines.append("")
    ps = cue["script_audio_package_refs"]["summary"]
    lines.append(f"{ps['entries']} EventScript package entries resolve to **{ps['distinct_target_assets']}** distinct audio assets ({ps['entries_with_refs']} entries with refs). This static scan is complementary to the {cs['script_cues']:,} decoded per-command script cues; g05's {cs['g05_unresolved_refs']['unmapped_waves']} statically unmapped waves are a coverage note, not proof those waves are unused.")
    lines.append("")
    lines.append("### Package/UI reference cues (non-script static evidence)")
    lines.append("")
    pr = cue["package_reference_cues"]
    ur = cue["ui_media_reference_cues"]
    lines.append(f"- **Package reference cues (b12 `used_by`):** {pr['entry_count']} game audio assets without script/data/text/EventScript-package references have static references from original non-EventScript packages (UMG widgets, Blueprints, LevelSequences): {pr['summary']['reference_instances']} package reference instances. These confirm package-level dependency, not the exact runtime trigger event.")
    ui_parts = []
    for e in ur["entries"]:
        pkgs = ", ".join(f"`{r['package']}`" for r in e["references"])
        ui_parts.append(f"`{e['name']}` ({e['asset_id']}; {pkgs})")
    lines.append(f"- **UI media reference cues (vi `reference_details`):** {ur['entry_count']} videos without script/data cues are referenced by original UI widgets: " + "; ".join(ui_parts) + ". Playback/loop selection is controlled by the widget's MediaPlayer/FileMediaSource logic (see `association` in each entry).")
    gr = cue["gameplay_reference_cues"]
    gp_parts = []
    for e in gr["entries"]:
        r = e["references"][0]
        gp_parts.append(f"`{e['name']}` ({e['asset_id']}; `{r['package']}` {r['property_path']} -> `{r['asset_path']}`)")
    if gp_parts:
        gp_verb = "is" if gr["entry_count"] == 1 else "are"
        gp_noun = "asset" if gr["entry_count"] == 1 else "assets"
        lines.append(f"- **Gameplay Blueprint reference cues (search_mode.json):** {gr['entry_count']} otherwise unreferenced AV {gp_noun} {gp_verb} wired into original gameplay Blueprint components: " + "; ".join(gp_parts) + ". Component-level evidence only; the runtime play/visibility condition is not decoded here.")
    lines.append("")
    lines.append("### Unresolved / coverage limitations")
    lines.append("")
    lines.append(md_table(["Unresolved kind", "Entries"], [[k, v] for k, v in cs["unresolved_by_kind"].items()]))
    lines.append("")
    miss_keys = [e for e in cue["unresolved"] if e["kind"] == "dialogue_text_key_missing_voice"]
    lines.append("- **Missing dialogue voice keys (6):** " + ", ".join(f"`{e['text_table']}:{e['text_key']}` ({e['script']} export {e['export_index']})" for e in miss_keys) + ".")
    unreff = [e for e in cue["unresolved"] if e["kind"] == "unreferenced_audio_or_control_asset"]
    lines.append(f"- **Unreferenced by static scans ({len(unreff)}):** 11 voice assets (`BATTLE_TRICK_PUKEYKISS_000_`, `EVE_020_000..060`, `EVE_270_000..020`), `se/TextNext`, and two VoiceEffect SoundMix controls. Kept in inventory; dynamic/runtime use remains unconfirmed.")
    lines.append("- **Dialogue without Text property:** 107 commands (106 empty properties + 1 only `Auto=true`); all occurrences in `cue_map.unresolved`. No static text key/voice link exists.")
    lines.append("- **Voice effect profile:** 4 `SetVoiceEffect Profile=\"Abyss\"` occurrences have no serialized pointer; candidate SoundMix/preset controls are recorded but the exact active asset is unresolved.")
    unref_av = next(e for e in cue["unresolved"] if e["kind"] == "av_assets_without_static_cue_reference")
    unref_fb = next(e for e in cue["unresolved"] if e["kind"] == "flipbooks_without_static_cue_reference")
    unref_breakdown = ", ".join(f"{k}={v}" for k, v in unref_av["by_category"].items())
    lines.append(f"- **Static reference coverage gap:** {unref_av['count']} AV assets have no static reference in our scans ({unref_breakdown}); {len(unref_av['editor_only_excluded_ids'])} are engine_vreditor-only. Remaining in-game gaps: {unref_fb['count']} flipbooks, {unref_av['by_category'].get('voice', 0)} voice assets and {unref_av['by_category'].get('se', 0)} SE asset (`se/TextNext`); see `flipbooks_without_static_cue_reference` and `unreferenced_audio_or_control_asset` unresolved entries for next probes.")
    lines.append(f"- **Video policy divergence:** {vid['policy_divergence_count']} e10 copy/remux_faststart outputs differ from U7/bundle 720p assets; U7/bundle is authoritative.")
    lines.append("- **Payload hash limitation (blocker for byte re-extraction):** decoded WAV/MP4 payload caches are absent in this workspace (the original UE5 core cache contains game archives but no decoded media files); hashes/sizes are verified against committed original-derived manifests, not recomputed from raw media bytes. Next probe: restore or extract the decoded payload caches and re-run extraction probes, then compare SHA-256/sizes.")
    lines.append("")
    lines.append("### Out-of-scope AV-adjacent script commands")
    lines.append("")
    oos = cue["out_of_scope"]
    lines.append(md_table(["Command", "Occurrences", "Reason code"], [[k, v["count"], v["reason_code"]] for k, v in oos["commands"].items()]))
    lines.append("")
    lines.append(f"Total {oos['total_occurrences']} out-of-scope occurrences across {len(oos['commands'])} commands. They target non-AV textures/fonts/staff-roll data/level sequences/2D player animation textures or UI timing; their occurrences and next probes are in `cue_map.out_of_scope`.")
    lines.append("")
    lines.append("## Sources")
    lines.append("")
    lines.append(md_table(["Source path", "Role", "Bytes", "SHA-256 (prefix)"], [
        [x["path"], x["role"], f"{x['bytes']:,}", x["sha256"][:16]] for x in inv["sources"]
    ]))
    lines.append("")
    lines.append("Full 64-hex source SHA-256 values are recorded in `analysis/audio/av_asset_inventory.json` and `analysis/av/cue_map.json` under `sources`.")
    lines.append("")
    lines.append("## Reproduce and validate")
    lines.append("")
    lines.append("```powershell")
    lines.append("python tools/av/build_av_inventory.py")
    lines.append("python tools/av/validate_av_inventory.py")
    lines.append("```")
    lines.append("")
    lines.append("The validator checks asset counts/uniqueness, WAV math, AF/BM/U7 hash-size equality, cue target resolution, required data-row counts, source hash pins, schema shape, and byte-for-byte determinism by rerunning the generator twice into temporary directories. It does not claim fresh decoded-media hashing while payload caches are absent, and it does not claim PS4 console runtime PASS.")
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build p56 AV inventory, cue map and docs deterministically.")
    ap.add_argument("--out-dir", default=None, help="Write the three relative outputs under this directory instead of repo root.")
    args = ap.parse_args(argv)
    out_root = Path(args.out_dir).resolve() if args.out_dir else ROOT
    data, sources = load_sources(ROOT)
    audio = build_audio(data)
    video = build_video(data)
    flipbooks = build_flipbooks(data)
    catalog = build_catalog(data, audio, video, flipbooks)
    inv = build_inventory(sources, audio, video, flipbooks)
    cue = build_cue_map(data, sources, audio, video, flipbooks, catalog)
    inv = sanitize_obj_paths(inv)
    cue = sanitize_obj_paths(cue)
    md = sanitize_machine_paths(render_markdown(inv, cue))
    dump_json_file(out_root / "analysis/audio/av_asset_inventory.json", inv)
    dump_json_file(out_root / "analysis/av/cue_map.json", cue)
    dump_text_file(out_root / "docs/audio/av_inventory.md", md)
    print(f"wrote {out_root / 'analysis/audio/av_asset_inventory.json'}")
    print(f"wrote {out_root / 'analysis/av/cue_map.json'}")
    print(f"wrote {out_root / 'docs/audio/av_inventory.md'}")
    print(f"summary: audio={len(audio['assets'])} video={len(video['assets'])} flipbooks={len(flipbooks['assets'])} "
          f"script_cues={len(cue['script_cues'])} text_voice_links={cue['summary']['text_voice_links']} "
          f"unresolved={len(cue['unresolved'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())


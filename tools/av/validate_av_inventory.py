#!/usr/bin/env python3
"""Validate the p56 AV asset inventory, cue map and generated docs.

Checks:
  * source pins (path, bytes, sha256) for all 22 committed derived inputs
  * inventory shape/counts/hashes/formats and WAV math (898 assets)
  * AF/BM/U7 hash-size equality and U7 mapping checks (85 videos)
  * flipbook manifest equality (74 assets, frames, pages, loop metadata)
  * cue map target resolution, counts, package/UI references, unresolved sets
  * absence of machine-specific absolute paths and timestamps in outputs
  * byte-for-byte deterministic rerun of the generator twice into temp dirs

This validates committed derived manifests and hashes; it cannot re-hash
original/decoded media payloads while those caches are absent, and it makes no
PS4 console runtime claim.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INV_REL = "analysis/audio/av_asset_inventory.json"
CUE_REL = "analysis/av/cue_map.json"
DOC_REL = "docs/audio/av_inventory.md"
GEN_REL = "tools/av/build_av_inventory.py"

SOURCE_PINS = [
    ("analysis/audio/audio_cues.json", 1830326, "33fe93edb902ff91a24e10769ab98b7c3647f544fbba6da206bdd681e9e226aa"),
    ("analysis/audio/audio_fragment.json", 509104, "aa328659d8e1ac15a6a9f4680ef2da583080b86c3c8ad52bcb6b4e8c870b9c85"),
    ("analysis/audio/extracted_manifest.json", 1339186, "3405774243b7f710d3a3422bc79e74a9ed5ad9f09a00537a8181a75a3eb905ab"),
    ("analysis/bundle/manifest.json", 1111625, "2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8"),
    ("analysis/flipbooks/flipbook_manifest.json", 449221, "1de77a3d2be7b824ca9566c40a08dc41fc94ce1c4f2af926c177ad84c298e243"),
    ("analysis/gameplay/event_scripts_decoded.json", 3447156, "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c"),
    ("analysis/gameplay/extracted/data/chobi_asset_table.json", 1330, "3ba0587999e5fbf21f48bc9d5c7f961c66322b68281de9437abcb0b6d4c982da"),
    ("analysis/gameplay/extracted/data/fam_mouth_table.json", 13746, "2b4990f9105301c43155030ec5ab3f150289bea5070ec2d9709aba90ffd3e19a"),
    ("analysis/gameplay/extracted/data/fam_trick_cutin.json", 1553, "414a2244833bf89dc05ed33bfcd5c37dea5174b7642fa507adb14daf3db85dc2"),
    ("analysis/gameplay/extracted/data/game_levels.json", 31339, "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"),
    ("analysis/gameplay/extracted/data/nega_pulse.json", 763, "b518ee942c82a228c7d51c25499a21235b638035d3b1ae53af0eba958b277060"),
    ("analysis/gameplay/extracted/data/skill_items.json", 68653, "c5107e1aa0ab4209206c42e9517da2bd078b87597988dbb89df54f6c33e1f215"),
    ("analysis/gameplay/extracted/data/souls.json", 56694, "2def7b5edf0fa03bafd4a7f20f8527a10cc2db496df7e483d0405d596d79ab25"),
    ("analysis/gameplay/extracted/ui/comic_movies.json", 8597, "0f487b3c9ab79b87b5c2295e1cabb87e3c93c34e041f59b46a049b7b09242ed6"),
    ("analysis/gameplay/fam_animations.json", 3088333, "08ccdad2772c1af42df1886e4bf0f14226be2003a6ed883b9a8e5c3353ed3e7c"),
    ("analysis/gameplay/search_mode.json", 1358834, "c01d12ea01316188477fbea66c5810819da440b4541fcd19596ee76ff21af7a6"),
    ("analysis/video/prepared_movies_manifest.json", 165744, "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"),
    ("analysis/video/video_fragment_uniform720.json", 58122, "326d39c7ac0981c70796d58eaac8172d4ac6044018c3a246dbee39a222308972"),
    ("analysis/video/video_inventory.json", 491557, "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"),
    ("data/audio/audio_cue_manifest.json", 125487, "2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3"),
    ("data/gameplay/audio_metadata.json", 578734, "c2f3c9e6a9a647e5638ac1735ddf2a022c8f66657a8ee69853f519ef51ba38a2"),
    ("data/gameplay/text.json", 1500726, "10ef04679e05efc51d7cfcd814fd539b1264a37bc20f264367833fcb8cbdbd5f"),
]

AUDIO_CATEGORY_EXPECTED = {
    "bgm": {"count": 31, "decoded_bytes": 566939564, "raw_bytes": 566938200, "duration_seconds": 2952.803125,
            "sample_rates": {"48000": 31}, "channels": {"2": 31}},
    "me": {"count": 6, "decoded_bytes": 5059292, "raw_bytes": 5059028, "duration_seconds": 26.349104,
           "sample_rates": {"48000": 6}, "channels": {"2": 6}},
    "se": {"count": 144, "decoded_bytes": 59419452, "raw_bytes": 59413116, "duration_seconds": 309.487162,
           "sample_rates": {"44100": 1, "48000": 143}, "channels": {"2": 144}},
    "voice": {"count": 709, "decoded_bytes": 357441088, "raw_bytes": 357409892, "duration_seconds": 3640.497396,
              "sample_rates": {"48000": 709}, "channels": {"1": 699, "2": 10}},
    "editor_ui": {"count": 8, "decoded_bytes": 1521924, "raw_bytes": 0, "duration_seconds": 7.924854,
                  "sample_rates": {"48000": 8}, "channels": {"2": 8}},
}

LOOP_DISCREPANCY_IDS = {
    "se/EVE_END09_SE_NOISE", "se/Footstep_Outside", "se/T_PRERENDER_PAINFUL", "se/TextType_SOUL",
}

VIDEO_DIVERGENT_NAMES = {
    "T_EVENT_010_090", "T_PRERENDER_CORRIDO", "T_PRERENDER_DOOR_OPEN", "T_PRERENDER_PAINFUL",
    "T_PRERENDER_PUKEY", "T_PRERENDER_PUKEY_CORRIDO", "T_PRERENDER_TITLE", "T_PRERENDER_TOILET_STAIRS",
    "T_PRERENDER_TOILET_STAIRS_DEATH", "T_SPECIALART_000", "T_SPECIALART_010", "T_SPECIALART_020",
    "T_SPECIALART_030", "T_FAM_RULE_CUTIN", "T_PRERENDER_OP_EN", "T_PRERENDER_OP_JP",
    "T_PRERENDER_OP_SC", "T_PRERENDER_CRIME", "T_PRERENDER_PUNISHMENT",
}

SCRIPT_COMMAND_COUNTS = {
    "AcceptDialogue": 3, "BreakAllGlasses": 1, "ChoiceDialogue": 1, "ClearVoiceEffect": 4,
    "CountUpFamAlcoholMax": 3, "Dialogue": 978, "HideFullscreenMovie": 3, "PauseMovie": 1,
    "PlayBGM": 38, "PlayFamAnim": 95, "PlayFamAnimKeepCamera": 2, "PlayFamAnimNoVoice": 6,
    "PlayFamTrickCutIn": 1, "PlayFullscreenFlipbook": 1, "PlayFullscreenMovie": 9, "PlayMovie": 13,
    "PlaySE": 116, "PlaySearchFamAnim": 309, "PlaySkillMovie": 2, "PreloadFamAnim": 2,
    "PreloadFamTrickCutIn": 1, "PreloadMovie": 2, "SetBGMVolume": 59, "SetChallengeBGMLevel": 5,
    "SetVoiceEffect": 4, "ShowBoardPlayerAlcoholMaxPreview": 1, "ShowComicFlipbook": 3,
    "ShowDeathCall": 1, "ShowEnding": 11, "StopBGM": 24, "StopFullscreenFlipbook": 1,
    "StopMovie": 1, "StopSE": 4, "VanishActor": 1, "VoiceSyncDialogue": 12,
    "WaitFullscreenMovie": 4, "WaitMovieTime": 2, "WaitPickKeyItems": 2,
}

SCRIPT_STATUS_COUNTS = {
    "missing_text_voice": 5, "no_text_property": 107, "resolved": 578,
    "resolved_chooser_tag_candidates": 20, "resolved_comic_data_asset": 15,
    "resolved_control": 104, "resolved_explicit_voice": 1,
    "resolved_sound_cue_expanded": 2, "resolved_table_candidates": 2,
    "resolved_text_voice": 888, "unresolved_profile_mapping": 4,
}

DATA_CUE_COUNTS = {
    "game_levels": 5, "game_level_bgm_cues": 20, "game_level_battle_bgm": 15,
    "game_level_search_bgm": 5, "skill_video_cues": 9, "fam_mouth_clips": 11,
    "fam_trick_cutin_entries": 9, "chobi_flipbook_refs": 1, "souls": 54,
    "souls_flipbook_refs": 108, "souls_distinct_flipbooks": 26, "nega_pulse": 1,
    "comic_movie_data_assets": 11, "fam_animations": 72, "fam_animations_media": 62,
    "fam_animations_flipbook": 10, "chooser_tables": 2, "chooser_shipping_tags": 33,
    "chooser_tag_candidate_sets": 33,
}

TEXT_TABLE_EXPECTED = {
    "DA_LocalizeTextData_BarTalk": {"entry_count": 200, "voice_links": 200},
    "DA_LocalizeTextData_Bar_Femme": {"entry_count": 36, "voice_links": 33},
    "DA_LocalizeTextData_Bar_Souls": {"entry_count": 162, "voice_links": 0},
    "DA_LocalizeTextData_Battle": {"entry_count": 235, "voice_links": 235},
    "DA_LocalizeTextData_DEMO": {"entry_count": 5, "voice_links": 0},
    "DA_LocalizeTextData_Drink": {"entry_count": 12, "voice_links": 0},
    "DA_LocalizeTextData_EndingCall": {"entry_count": 26, "voice_links": 11},
    "DA_LocalizeTextData_Event": {"entry_count": 200, "voice_links": 168},
    "DA_LocalizeTextData_FamRule": {"entry_count": 38, "voice_links": 0},
    "DA_LocalizeTextData_Help": {"entry_count": 14, "voice_links": 0},
    "DA_LocalizeTextData_Item": {"entry_count": 38, "voice_links": 0},
    "DA_LocalizeTextData_Past": {"entry_count": 26, "voice_links": 26},
    "DA_LocalizeTextData_SoulsSkill": {"entry_count": 108, "voice_links": 0},
    "DA_LocalizeTextData_System": {"entry_count": 33, "voice_links": 25},
    "DA_LocalizeTextData_Trick": {"entry_count": 72, "voice_links": 0},
    "DA_LocalizeTextData_Trophy": {"entry_count": 70, "voice_links": 0},
    "DA_LocalizeTextData_UI": {"entry_count": 172, "voice_links": 0},
}

UNMATCHED_VOICES = [
    "voice/BATTLE_TRICK_PUKEYKISS_000_", "voice/EVE_020_000", "voice/EVE_020_010",
    "voice/EVE_020_020", "voice/EVE_020_030", "voice/EVE_020_040", "voice/EVE_020_050",
    "voice/EVE_020_060", "voice/EVE_270_000", "voice/EVE_270_010", "voice/EVE_270_020",
]

UNREFERENCED_G05_IDS = [
    "se/TextNext", "voice/BATTLE_TRICK_PUKEYKISS_000_", "voice/EVE_020_000",
    "voice/EVE_020_010", "voice/EVE_020_020", "voice/EVE_020_030", "voice/EVE_020_040",
    "voice/EVE_020_050", "voice/EVE_020_060", "voice/EVE_270_000", "voice/EVE_270_010",
    "voice/EVE_270_020", "voiceeffect/SMX_VoiceAbyss_Reflections",
    "voiceeffect/SMX_VoiceAbyss_Reverb",
]

MISSING_VOICE_KEYS = {
    "EVE_090_035", "EVE_220_000_00", "EVE_220_000_01", "EVE_220_000_02",
    "EVE_END02_045", "EVE_END03_020",
}

OUT_OF_SCOPE_COUNTS = {
    "ChangeComicImage": 58, "DialogueNoVoice": 42, "EndComic": 4, "HideEnding": 11,
    "PlayPlayerAnim": 11, "PlaySequence": 1, "PlayStaffRoll": 2, "ShowComicImageOverlay": 2,
    "StartComic": 16, "StartComicNoSkip": 2, "WaitNext": 34,
}

EXPECTED_MIX = {
    "sample_rate": 48000, "channels": 2,
    "buses": {"Master": 1.0, "BGM": 1.0, "SFX": 1.0, "Voice": 1.0, "UI": 1.0},
    "bgm_slots": ["A", "B"], "bgm_fade_in_ms": 100.0, "bgm_crossfade_ms": 400.0,
    "fade_quantum_frames": 64, "se_pool_size": 16, "se_pool_max_size": 24,
    "se_pool_max_per_cue": 4, "voice_slots": 2,
    "ducking": [{"id": "voice_active", "trigger": "voice_active", "target": "BGM", "gain": 0.398,
                 "attack_ms": 50.0, "release_ms": 250.0, "priority": 30}],
    "priority_by_extraction": {"P0": 3, "P1": 2, "P2": 1, "P3": 0},
}


class Report:
    def __init__(self):
        self.count = 0
        self.failures = []
        self.section = "general"

    def start(self, name):
        self.section = name
        print(f"[section] {name}")

    def check(self, cond, msg):
        self.count += 1
        if not cond:
            self.failures.append(f"{self.section}: {msg}")

    def eq(self, actual, expected, msg):
        self.check(actual == expected, f"{msg}: got {actual!r}, expected {expected!r}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_hex64(s):
    return isinstance(s, str) and len(s) == 64 and all(c in "0123456789abcdef" for c in s)


def validate(rep: Report, skip_rerun: bool):
    rep.start("files_and_sources")
    inv_path = ROOT / INV_REL
    cue_path = ROOT / CUE_REL
    doc_path = ROOT / DOC_REL
    for p in (inv_path, cue_path, doc_path, ROOT / GEN_REL):
        rep.check(p.is_file(), f"missing required file {p.relative_to(ROOT)}")
    if rep.failures:
        return
    inv = json.loads(inv_path.read_text(encoding="utf-8"))
    cue = json.loads(cue_path.read_text(encoding="utf-8"))
    md = doc_path.read_text(encoding="utf-8")

    rep.eq(inv.get("schema"), "dgps4.av-asset-inventory/v1", "inventory schema")
    rep.eq(cue.get("schema"), "dgps4.av-cue-map/v1", "cue schema")
    rep.eq(inv.get("task"), "p56", "inventory task")
    rep.eq(cue.get("task"), "p56", "cue task")
    rep.eq(inv.get("generator"), {"path": GEN_REL, "deterministic": True, "timestamps": False, "source_count": 22}, "inventory generator block")
    rep.eq(cue.get("generator"), {"path": GEN_REL, "deterministic": True, "timestamps": False}, "cue generator block")

    pinned = {p: (b, h) for p, b, h in SOURCE_PINS}
    rep.eq(len(SOURCE_PINS), 22, "source pin count")
    rep.eq(len(set(pinned)), 22, "source pins unique")
    for doc_name, doc in (("inventory", inv), ("cue_map", cue)):
        srcs = doc.get("sources", [])
        rep.eq(len(srcs), 22, f"{doc_name} sources count")
        rep.eq({s["path"] for s in srcs}, set(pinned), f"{doc_name} source path set")
        for s in srcs:
            exp = pinned.get(s["path"])
            if exp is None:
                continue
            rep.eq((s["bytes"], s["sha256"]), exp, f"{doc_name} source pin {s['path']}")
            p = ROOT / s["path"]
            rep.check(p.is_file(), f"source missing on disk {s['path']}")
            if p.is_file():
                rep.eq(p.stat().st_size, exp[0], f"disk source size {s['path']}")
                rep.eq(sha256_file(p), exp[1], f"disk source sha256 {s['path']}")
    rep.eq(inv.get("sources"), cue.get("sources"), "inventory/cue sources identical")

    # Scan decoded JSON strings, not raw escaped JSON text: escape sequences such as
    # "\t" in recipe strings must not be mistaken for UNC/Windows paths.
    def iter_strings(obj):
        if isinstance(obj, str):
            yield obj
        elif isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(k, str):
                    yield k
                yield from iter_strings(v)
        elif isinstance(obj, list):
            for v in obj:
                yield from iter_strings(v)

    def first_match(strings, pattern):
        for s in strings:
            m = pattern.search(s)
            if m:
                return m
        return None

    abs_res = [
        re.compile(r"(?i)\b[A-Za-z]:[\\/]"),
        re.compile(r"\\\\[A-Za-z0-9_.-]+\\"),
        re.compile(r"(?i)dgps4-cache"),
        re.compile(r"(?i)AppData"),
        re.compile(r"/Users/"),
    ]
    ts_re = re.compile(r"\b20\d\d-\d\d-\d\dT\d\d:\d\d")
    for label, obj in (("inventory", inv), ("cue_map", cue)):
        for pat in abs_res:
            m = first_match(iter_strings(obj), pat)
            rep.check(m is None, f"{label} contains absolute/machine path pattern {pat.pattern!r}: {m.group(0) if m else ''}")
        m = first_match(iter_strings(obj), ts_re)
        rep.check(m is None, f"{label} contains timestamp-like string: {m.group(0) if m else ''}")
    for pat in abs_res:
        m = pat.search(md)
        rep.check(m is None, f"docs contains absolute/machine path pattern {pat.pattern!r}: {m.group(0) if m else ''}")
    m = ts_re.search(md)
    rep.check(m is None, f"docs contains timestamp-like string: {m.group(0) if m else ''}")

    def has_key(obj, key):
        if isinstance(obj, dict):
            return key in obj or any(has_key(v, key) for v in obj.values())
        if isinstance(obj, list):
            return any(has_key(v, key) for v in obj)
        return False

    rep.check(not has_key(inv, "generated_utc"), "inventory must not embed generated_utc")
    rep.check(not has_key(cue, "generated_utc"), "cue_map must not embed generated_utc")

    # ------------------------------------------------------------------ audio
    rep.start("audio_inventory")
    audio = inv["audio"]
    aud_assets = audio["assets"]
    aud_sum = audio["summary"]
    aud_ids = [a["id"] for a in aud_assets]
    rep.eq(len(aud_assets), 898, "audio asset count")
    rep.eq(len(set(aud_ids)), 898, "audio ids unique")
    game = [a for a in aud_assets if a["in_game_audio"]]
    editor = [a for a in aud_assets if not a["in_game_audio"]]
    rep.eq(len(game), 890, "game audio count")
    rep.eq(len(editor), 8, "editor audio count")
    rep.eq(collections.Counter(a["category"] for a in aud_assets),
           {"bgm": 31, "me": 6, "se": 144, "voice": 709, "editor_ui": 8}, "audio category counts")
    rep.check(all(a["scope"] == "engine_vreditor" for a in editor), "editor assets scope engine_vreditor")
    rep.check(all(a["scope"] == "game" for a in game), "game assets scope game")
    rep.eq(aud_sum["total_assets"], 898, "summary total_assets")
    rep.eq(aud_sum["game_assets"], 890, "summary game_assets")
    rep.eq(aud_sum["editor_only_assets"], 8, "summary editor_only_assets")
    rep.eq(aud_sum["wav_total_bytes"], 990381320, "summary wav_total_bytes")
    rep.eq(aud_sum["game_wav_bytes"], 988859396, "summary game_wav_bytes")
    rep.eq(aud_sum["editor_wav_bytes"], 1521924, "summary editor_wav_bytes")
    rep.eq(aud_sum["raw_pcm_game_bytes"], 988820236, "summary raw_pcm_game_bytes")
    rep.eq(aud_sum["duration_seconds_total"], 6937.061641, "summary duration_seconds_total")
    rep.eq(aud_sum["duration_seconds_game"], 6929.136787, "summary duration_seconds_game")
    rep.eq(aud_sum["duration_seconds_editor"], 7.924854, "summary duration_seconds_editor")
    rep.eq(aud_sum["frames_total"], 332976854, "summary frames_total")
    rep.eq(aud_sum["sample_rates"], {"44100": 1, "48000": 897}, "summary sample_rates")
    rep.eq(aud_sum["channels"], {"1": 699, "2": 199}, "summary channels")
    rep.eq(aud_sum["bits_per_sample"], {"16": 898}, "summary bits_per_sample")
    rep.eq(aud_sum["loop_original_true"], 37, "summary loop_original_true")
    rep.eq(aud_sum["loop_bundle_hint_true"], 33, "summary loop_bundle_hint_true")
    rep.eq(aud_sum["loop_discrepancy_count"], 4, "summary loop_discrepancy_count")
    rep.eq(aud_sum["bundle_audio_entries"], 890, "summary bundle_audio_entries")
    rep.eq(aud_sum["bundle_audio_pack_counts"], {"audio": 6, "audio_bgm": 31, "audio_se": 144, "audio_voice": 709}, "summary bundle pack counts")
    rep.eq(aud_sum["bundle_storage_counts"], {"pack": 890}, "summary bundle storage counts")
    rep.eq(aud_sum["fragment_residency_counts"], {"ondemand": 817, "stream": 73}, "summary residency counts")
    rep.eq(aud_sum["streaming_mode_counts"], {"ondemand": 817, "stream": 73}, "summary streaming mode counts")
    rep.eq(aud_sum["controls_count"], 11, "summary controls_count")
    rep.eq(aud_sum["audio_cue_graphs_count"], 5, "summary audio_cue_graphs_count")
    rep.eq(aud_sum["original_audio_metadata_cues"], 890, "summary original_audio_metadata_cues")
    rep.eq(aud_sum["original_audio_metadata_distinct_ids"], 886, "summary original_audio_metadata_distinct_ids")
    rep.eq(aud_sum["g05_asset_entries"], 890, "summary g05_asset_entries")
    rep.eq(aud_sum["e03_metadata_only_assets"], 16, "summary e03_metadata_only_assets")
    rep.eq(set(aud_sum["by_category"]), set(AUDIO_CATEGORY_EXPECTED), "by_category keys")
    for cat, exp in AUDIO_CATEGORY_EXPECTED.items():
        got = aud_sum["by_category"][cat]
        for k, v in exp.items():
            rep.eq(got.get(k), v, f"by_category.{cat}.{k}")

    wav_math_ok = raw_ok = sample_math_ok = 0
    for a in aud_assets:
        aid = a["id"]
        dec = a["decoded"]
        fmt = a["format"]
        rep.check(a["kind"] == "audio", f"{aid} kind audio")
        rep.check(is_hex64(a["hashes"]["decoded_wav_sha256"]), f"{aid} decoded sha256 hex")
        rep.eq(a["hashes"]["decoded_wav_sha256"], dec["sha256"], f"{aid} decoded sha field")
        rep.eq((fmt["bits_per_sample"], fmt["decoded_codec"], fmt["decoded_container"]), (16, "pcm_s16le", "wav"), f"{aid} format")
        rep.check(dec["duration_samples"] == dec["frames"], f"{aid} duration_samples==frames")
        if 44 + dec["frames"] * fmt["channels"] * (fmt["bits_per_sample"] // 8) == dec["bytes"]:
            wav_math_ok += 1
        if a["in_game_audio"]:
            bundle = a["bundle"]
            frag = a["fragment"]
            rep.check(bundle is not None and frag is not None and a["original"] is not None, f"{aid} game bundle/fragment/original")
            if bundle is None or frag is None:
                continue
            cat = a["category"]
            rep.eq(bundle["path"], f"audio/{cat}/{a['name']}".lower(), f"{aid} bundle path")
            rep.eq(frag["path"], bundle["path"], f"{aid} fragment path == bundle path")
            rep.eq(bundle["runtime_path"], "/app0/assets/" + bundle["path"], f"{aid} runtime path")
            rep.eq(a["raw_bytes"], bundle["raw_size"], f"{aid} raw_bytes == bundle raw_size")
            rep.eq(frag["raw_size"], bundle["raw_size"], f"{aid} fragment raw_size == bundle raw_size")
            rep.eq(frag["sha256"], bundle["sha256"], f"{aid} fragment sha == bundle sha")
            rep.eq(a["hashes"]["raw_pcm_sha256"], bundle["sha256"], f"{aid} hashes.raw_pcm == bundle sha")
            rep.eq(a["hashes"]["bundle_sha256"], bundle["sha256"], f"{aid} hashes.bundle == bundle sha")
            rep.eq(a["raw_bytes"], dec["bytes"] - 44, f"{aid} raw == decoded - 44")
            rep.eq(bundle["storage"], "pack", f"{aid} bundle storage pack")
            rep.check(bundle["pack"] in {"audio", "audio_bgm", "audio_se", "audio_voice"}, f"{aid} bundle pack name")
            rep.check(frag["residency"] in {"ondemand", "stream"}, f"{aid} residency")
            orig_loop = bool(a["original"]["properties"].get("looping"))
            rep.eq(a["loop"]["authoritative"], orig_loop, f"{aid} original loop authority")
            rep.eq(a["loop"]["discrepancy"],
                   bool(orig_loop != a["loop"]["bundle_hint"] or orig_loop != a["loop"]["fragment_meta_loop"] or orig_loop != a["loop"]["bundle_meta_loop"]),
                   f"{aid} loop discrepancy formula")
            if a["raw_bytes"] == bundle["raw_size"] and frag["sha256"] == bundle["sha256"] and a["raw_bytes"] == dec["bytes"] - 44:
                raw_ok += 1
            if abs(a["raw_bytes"] / (fmt["sample_rate"] * fmt["channels"] * 2) - a["duration_seconds"]) <= 1e-6:
                sample_math_ok += 1
        else:
            rep.check(a["bundle"] is None and a["fragment"] is None and a["original"] is None, f"{aid} editor has no bundle/fragment/original")
            rep.check(a["raw_bytes"] is None, f"{aid} editor raw_bytes None")
            rep.eq(fmt["playback_format"], "wav_pcm_s16le", f"{aid} editor playback format")
    rep.eq(wav_math_ok, 898, "WAV header/frame math OK count")
    rep.eq(raw_ok, 890, "game raw PCM bundle equality count")
    rep.eq(sample_math_ok, 890, "game raw duration math OK count")
    rep.eq(sum(a["decoded"]["bytes"] for a in game), 988859396, "sum game decoded bytes")
    rep.eq(sum(a["raw_bytes"] for a in game), 988820236, "sum game raw bytes")
    rep.eq(sum(a["decoded"]["frames"] for a in aud_assets), 332976854, "sum frames")

    loop_disc = audio["loop_discrepancies"]
    rep.eq({d["asset_id"] for d in loop_disc}, LOOP_DISCREPANCY_IDS, "loop discrepancy id set")
    rep.eq(len(loop_disc), 4, "loop discrepancy count")
    for d in loop_disc:
        rep.check(d["original_looping"] is True and d["bundle_hint"] is False, f"{d['asset_id']} loop original true/hint false")
    loop_assets = {a["id"] for a in game if a["loop"]["discrepancy"]}
    rep.eq(loop_assets, LOOP_DISCREPANCY_IDS, "asset loop discrepancy set matches list")
    rep.check(all(a["loop"]["authoritative"] is True for a in game if a["id"] in LOOP_DISCREPANCY_IDS), "loop discrepancy assets authoritative true")

    controls = audio["controls"]
    rep.eq(len(controls), 11, "audio controls count")
    rep.eq({c["id"] for c in controls}, {
        "attenuation/SA_Seach_Soul", "master/SC_BGM", "master/SC_Master", "master/SC_SE",
        "master/SC_Voice", "master/SMix_UserSettings", "voiceeffect/SEP_VoiceAbyss_Reflections",
        "voiceeffect/SEP_VoiceAbyss_Reverb", "voiceeffect/SEP_VoiceAbyss_ReverbBand",
        "voiceeffect/SMX_VoiceAbyss_Reflections", "voiceeffect/SMX_VoiceAbyss_Reverb",
    }, "audio control ids")
    rep.eq(collections.Counter(c["kind"] for c in controls),
           {"attenuation": 1, "sound_class": 4, "sound_mix": 1, "voice_effect_preset": 5}, "audio control kinds")
    rep.eq(len(audio["metadata_gaps"]["unresolved_sound_class_in_g05"]), 4, "unresolved sound class count")
    rep.eq(audio["metadata_gaps"]["sound_cue"], "soundcue/SC_MainGame_Serach_FootStep", "footstep sound cue")
    rep.check(len(audio["system"]["sound_cue_original_properties"]) == 5, "original SoundCue properties count 5")

    cc = inv["cross_checks"]
    for k in ("audio_ids_unique", "audio_total_898_game_890_editor_8", "video_ids_unique", "flipbook_ids_unique",
              "flipbook_total_74", "av_ids_unique_across_kinds"):
        rep.eq(cc.get(k), True, f"cross_checks.{k}")
    rep.eq(cc.get("audio_wav_header_sample_math_ok"), {"ok": 898, "expected": 898}, "cross_checks wav math")
    rep.eq(cc.get("audio_raw_pcm_bundle_equal_and_header_math"), {"ok": 890, "expected": 890}, "cross_checks raw pcm")
    rep.eq(cc.get("audio_duration_from_raw_pcm_ok"), {"ok": 890, "expected": 890}, "cross_checks raw duration")

    # ------------------------------------------------------------------ video
    rep.start("video_inventory")
    video = inv["video"]
    vids = video["assets"]
    vsum = video["summary"]
    rep.eq(len(vids), 85, "video count")
    rep.eq([v["id"] for v in vids], [f"video/movie_{i:02d}.mp4" for i in range(85)], "video ids/index order")
    rep.eq(len({v["name"] for v in vids}), 85, "video names unique")
    rep.eq(vsum["movie_count"], 85, "video movie_count")
    rep.eq(vsum["original_bytes"], 484012981, "video original_bytes")
    rep.eq(vsum["bundle_bytes"], 118386369, "video bundle_bytes")
    rep.eq(vsum["e10_secondary_output_bytes"], 376766973, "video e10 output bytes")
    rep.eq(vsum["original_duration_seconds"], 354.18329, "video original_duration_seconds")
    rep.eq(vsum["original_video_frames"], 8811, "video original_video_frames")
    rep.eq(vsum["original_resolutions"], {"1320x600": 1, "1920x1080": 18, "2560x1440": 66}, "video original_resolutions")
    rep.eq(vsum["bundle_resolutions"], {"1280x720": 85}, "video bundle_resolutions")
    rep.eq(vsum["original_fps"], {"24/1": 75, "30/1": 10}, "video original_fps")
    rep.eq(vsum["bundle_fps"], {"24.0": 75, "30.0": 10}, "video bundle_fps")
    rep.eq(vsum["original_video_profiles"], {"h264/High/yuv420p": 17, "h264/Main/yuv420p": 68}, "video original profiles")
    rep.eq(vsum["original_audio_tracks"], {"aac/LC 48000Hz 2ch": 84, "none": 1}, "video audio tracks")
    rep.eq((vsum["audio_present"], vsum["audio_absent"]), (84, 1), "video audio present/absent")
    rep.eq(vsum["e10_secondary_actions"], {"copy": 18, "remux_faststart": 1, "transcode": 66}, "video e10 actions")
    rep.eq(vsum["policy_divergence_count"], 19, "video divergence count")
    rep.eq(vsum["reference_edges"], 111, "video reference_edges")
    rep.eq(vsum["movies_with_reference"], 85, "video movies_with_reference")
    video_cat_expected = {
        "Event": (14, 114515253, 32590185, 74.566666),
        "Fam": (54, 70432027, 12659846, 91.08329),
        "Logo": (3, 221319230, 61433381, 121.625001),
        "Player": (14, 77746471, 11702957, 66.908333),
    }
    for cat, (cnt, ob, bb, dur) in video_cat_expected.items():
        got = vsum["by_category"][cat]
        rep.eq((got["count"], got["original_bytes"], got["bundle_bytes"], got["duration_seconds"]), (cnt, ob, bb, dur), f"video by_category {cat}")
    rep.eq(sum(v["bundle"]["raw_size"] for v in vids), 118386369, "video bundle sum")
    rep.eq(sum(v["original"]["bytes"] for v in vids), 484012981, "video original sum")
    rep.eq(sum(v["original"]["container"]["duration_seconds"] for v in vids), 354.18329, "video duration sum approx")
    rep.eq(sum(v["bundle"]["meta"]["width"] == 1280 and v["bundle"]["meta"]["height"] == 720 for v in vids), 85, "all bundle video 1280x720")
    rep.eq(vsum["original_video_frames"], sum(v["original"]["video"]["nb_frames"] for v in vids), "video frames sum")

    divergent = []
    for i, v in enumerate(vids):
        vid = v["id"]
        rep.eq(v["index"], i, f"{vid} index")
        rep.check(v["kind"] == "video", f"{vid} kind")
        rep.eq(v["bundle"]["path"], vid, f"{vid} bundle path")
        rep.eq(v["bundle"]["runtime_path"], "/app0/assets/" + vid, f"{vid} bundle runtime path")
        rep.eq(v["paths"]["runtime_path"], "/app0/assets/" + vid, f"{vid} paths runtime path")
        rep.eq(v["paths"]["bundle_path"], vid, f"{vid} paths bundle path")
        rep.check(is_hex64(v["bundle"]["sha256"]), f"{vid} bundle sha hex")
        rep.check(is_hex64(v["original"]["sha256"]), f"{vid} original sha hex")
        rep.eq(v["original"]["bytes"], v["source"]["pak_entry"]["data_size"], f"{vid} original bytes == pak data_size")
        rep.eq((v["bundle"]["meta"]["width"], v["bundle"]["meta"]["height"]), (1280, 720), f"{vid} bundle dims")
        rep.check(v["bundle"]["sha256"] != v["original"]["sha256"], f"{vid} bundle != original sha")
        rep.check(v["hash_matches_bundle"] is True, f"{vid} hash_matches_bundle")
        rep.check(v["bundle"]["storage"] == "loose" and v["bundle"]["residency"] == "ondemand", f"{vid} bundle loose/ondemand")
        rep.eq(v["bundle"]["align"], 4096, f"{vid} align 4096")
        same = v["bundle"]["sha256"] == v["e10_secondary_policy"]["output"]["sha256"]
        rep.eq(v["e10_secondary_policy"]["output_hash_equals_bundle"], same, f"{vid} e10 output hash equality flag")
        if not same:
            divergent.append(v["name"])
            rep.check(v["e10_secondary_policy"]["action"] in {"copy", "remux_faststart"}, f"{vid} divergent e10 action")
            rep.check(v["original"]["video"]["width"] != 1280 or v["original"]["video"]["height"] != 720, f"{vid} divergent preserves non-720 dims")
    rep.eq(set(divergent), VIDEO_DIVERGENT_NAMES, "divergent video names set")
    rep.eq(len(divergent), 19, "divergent video count")
    rep.eq({d["name"] for d in video["policy_divergences"]}, VIDEO_DIVERGENT_NAMES, "policy_divergences names")
    rep.eq({d["video_id"] for d in video["policy_divergences"]}, {f"video/movie_{i:02d}.mp4" for i, v in enumerate(vids) if v["name"] in VIDEO_DIVERGENT_NAMES}, "policy_divergences ids")

    expected_mapping = {
        "u7_bundle_path_hash_size_equal": 85, "u7_pm_index_alignment": 85,
        "u7_note_index_filename_action_exact": 85,
        "u7_note_relpath_vs_vi_relative_path_mismatch": 17,
        "u7_note_relpath_basename_matches_vi": 85, "vi_unique_name_mapping": 85,
        "pm_source_relpath_matches_vi_pak": 85, "pm_input_hash_bytes_matches_vi": 85,
        "pm_filename_matches_vi_name": 85, "pm_output_hash_matches_u7": 66,
        "pm_output_hash_differs_from_u7": 19,
    }
    mapping = video["mapping_validation"]
    rep.eq(mapping["checks"]["u7_all_uniform_1280x720"], True, "u7_all_uniform_1280x720")
    rep.eq(mapping["checks"]["u7_dimension_mismatch_indices"], [], "u7 dimension mismatch indices empty")
    for k, exp in expected_mapping.items():
        rep.eq(mapping["checks"].get(k), exp, f"video mapping check {k}")
    rep.eq(mapping["all_checks_expected"], expected_mapping, "video mapping all_checks_expected")
    rep.eq(mapping["note_path_mismatch_count"], 17, "video note path mismatch count")
    rep.eq(len(mapping["note_path_mismatches"]), 17, "video note path mismatch list len")
    rep.eq(video["bundle_fragment"]["entry_count"], 85, "bundle fragment entry count")
    rep.eq(video["bundle_fragment"]["total_bytes"], 118386369, "bundle fragment total bytes")
    rep.eq(video["bundle_fragment"]["producer"], "x10-video/1.0", "bundle fragment producer")

    # --------------------------------------------------------------- flipbooks
    rep.start("flipbook_inventory")
    fb = inv["flipbooks"]
    fbs = fb["assets"]
    fsum = fb["summary"]
    rep.eq(len(fbs), 74, "flipbook count")
    rep.eq(len({f["id"] for f in fbs}), 74, "flipbook ids unique")
    rep.eq(len({f["asset_name"] for f in fbs}), 74, "flipbook names unique")
    rep.eq(fsum["flipbook_count"], 74, "flipbook summary count")
    rep.eq(fsum["playback_frames"], 1762, "flipbook playback_frames")
    rep.eq(fsum["unique_frames_manifest"], 624, "flipbook unique_frames_manifest")
    rep.eq(fsum["atlas_pages"], 77, "flipbook atlas_pages")
    rep.eq(fsum["source_webp_bytes"], 138630354, "flipbook source_webp_bytes")
    rep.eq(fsum["atlas_raw_bytes"], 1495966620, "flipbook atlas_raw_bytes")
    rep.eq(fsum["by_group"], {"fam": 61, "ui": 13}, "flipbook by_group")
    rep.eq(fsum["by_category"], {
        "effect_fire": 3, "effect_trick": 5, "fam_character": 15, "fam_event_010": 6, "fam_trick": 9,
        "ghost": 13, "ghost_menu": 13, "prop_coinflip": 5, "prop_glass": 4, "rabbit": 1,
    }, "flipbook by_category")
    rep.eq(fsum["fps_histogram"], {"12.0": 2, "15.0": 9, "24.0": 61, "40.0": 1, "60.0": 1}, "flipbook fps histogram")
    rep.eq((fsum["loop_true"], fsum["loop_false"]), (37, 37), "flipbook loop counts")
    rep.eq(fsum["loop_source_histogram"], {"default_policy": 54, "fam_animation_data_asset": 20}, "flipbook loop_source histogram")
    rep.eq(fsum["fam_bound_flipbooks"], 20, "flipbook fam_bound count")
    rep.eq((fsum["zlib_pages"], fsum["stored_pages"]), (77, 0), "flipbook zlib/stored page counts")
    rep.eq(fsum["duration_seconds_total"], 77.241667, "flipbook duration total")
    rep.eq(sum(f["frame_count"] for f in fbs), 1762, "sum frame_count")
    rep.eq(sum(len(f["frames"]) for f in fbs), 624, "sum frames list")
    rep.eq(sum(len(f["keyframes"]) for f in fbs), 1762, "sum keyframes list")
    rep.eq(sum(f["source"]["webp_bytes"] for f in fbs), 138630354, "sum source webp bytes")
    rep.eq(sum(p["bytes"] for f in fbs for p in f["atlas"]["pages"]), 1495966620, "sum atlas page bytes")
    rep.eq(sum(1 for f in fbs for p in f["atlas"]["pages"] if p.get("codec") == "zlib"), 77, "sum zlib pages")
    rep.eq(sum(len(f.get("fam_bindings", [])) > 0 for f in fbs), 20, "fam-bound records count")
    for f in fbs:
        fid = f["id"]
        rep.eq(fid, "flipbook/" + f["asset_name"], f"{fid} id format")
        rep.check(f["asset_path"].startswith("/Game/"), f"{fid} asset path /Game/")
        rep.check(is_hex64(f["source"]["webp_sha256"]), f"{fid} source webp sha")
        rep.eq(f["source_webp_sha256"], f["source"]["webp_sha256"], f"{fid} source sha alias")
        rep.eq(f["source_webp_bytes"], f["source"]["webp_bytes"], f"{fid} source bytes alias")
        rep.check(f["pixel_format"] == "rgba8", f"{fid} pixel_format rgba8")
        fps = f["fps"]["num"] / f["fps"]["den"]
        rep.eq(len(f["keyframes"]), f["frame_count"], f"{fid} keyframes == frame_count")
        rep.check(abs(f["duration_seconds_float"] - f["frame_count"] / fps) <= 1e-6, f"{fid} duration seconds math")
        rep.eq(f["duration_ms"], round(f["frame_count"] / fps * 1000), f"{fid} duration_ms")
        rep.eq(f["atlas_page_count"], len(f["atlas"]["pages"]), f"{fid} atlas page count")
        rep.eq(f["atlas"]["page_count"], len(f["atlas"]["pages"]), f"{fid} atlas.page_count matches pages")
        for p in f["atlas"]["pages"]:
            rep.check(is_hex64(p["sha256"]), f"{fid} atlas page sha")
            rep.eq(p["codec"], "zlib", f"{fid} atlas page codec")
        rep.check(isinstance(f["loop"], bool), f"{fid} loop bool")
        rep.check(f["loop_source"] in {"default_policy", "fam_animation_data_asset"}, f"{fid} loop_source")

    # ------------------------------------------------------------- cue map core
    rep.start("cue_map_catalog")
    catalog = cue["target_catalog"]
    csum = cue["summary"]
    rep.eq(len(catalog), 1062, "catalog entries")
    rep.eq(collections.Counter(d["kind"] for d in catalog.values()),
           {"audio": 898, "video": 85, "flipbook": 74, "sound_cue": 5}, "catalog kinds")
    rep.check(all(cid == d["id"] for cid, d in catalog.items()), "catalog key == descriptor id")
    rep.eq({cid for cid, d in catalog.items() if d["kind"] == "audio"}, {a["id"] for a in aud_assets}, "catalog audio ids == inventory")
    rep.eq({cid for cid, d in catalog.items() if d["kind"] == "video"}, {v["id"] for v in vids}, "catalog video ids == inventory")
    rep.eq({cid for cid, d in catalog.items() if d["kind"] == "flipbook"}, {f["id"] for f in fbs}, "catalog flipbook ids == inventory")
    soundcue_ids = {"soundcue/SC_MainGame_Board_Count_Down", "soundcue/SC_MainGame_Board_Count_Up",
                    "soundcue/SC_MainGame_Serach_FootStep", "soundcue/SC_bgm010_Once", "soundcue/SC_bgm210_Once"}
    rep.eq({cid for cid, d in catalog.items() if d["kind"] == "sound_cue"}, soundcue_ids, "soundcue ids")
    for cid in soundcue_ids:
        d = catalog[cid]
        rep.check(d["variants"] and all(v in catalog and catalog[v]["kind"] == "audio" for v in d["variants"]), f"{cid} variants exist in catalog")
        rep.eq(d["variant_asset_ids"], d["variants"], f"{cid} variant_asset_ids alias")
    rep.eq(catalog["soundcue/SC_bgm010_Once"]["variants"], ["bgm/bgm010"], "SC_bgm010_Once variants")
    rep.eq(catalog["soundcue/SC_bgm210_Once"]["variants"], ["bgm/bgm210"], "SC_bgm210_Once variants")
    rep.eq(len(catalog["soundcue/SC_MainGame_Serach_FootStep"]["variants"]), 4, "footstep cue variants count")
    for cid, d in catalog.items():
        if d["kind"] == "audio":
            rep.check(is_hex64(d["sha256"]), f"catalog {cid} sha")
            rep.check(d["bytes"] > 0 and d["duration_seconds"] > 0, f"catalog {cid} bytes/duration")
            rep.check(isinstance(d["format"], str) and d["format"].startswith("wav/pcm_s16le"), f"catalog {cid} format")
        elif d["kind"] == "video":
            rep.check(is_hex64(d["sha256"]), f"catalog {cid} sha")
            rep.eq((d["width"], d["height"]), (1280, 720), f"catalog {cid} dims 1280x720")
            rep.check(d["bytes"] == d["bytes"] and d["bytes"] > 0, f"catalog {cid} bytes")
        elif d["kind"] == "flipbook":
            rep.check(is_hex64(d["sha256"]), f"catalog {cid} sha")
            rep.check(d["bytes"] > 0 and d["duration_seconds"] > 0, f"catalog {cid} bytes/duration")
            rep.check(len(d["atlas_pages"]) > 0, f"catalog {cid} atlas pages")

    rep.start("script_cues")
    regs = cue["audio_controls"]
    rep.eq(len(regs), 11, "cue audio_controls count")
    rep.eq({r["id"] for r in regs}, {c["id"] for c in controls}, "cue audio_controls ids match inventory")
    snd_cues = cue["sound_cue_assets"]
    rep.eq(len(snd_cues), 5, "sound_cue_assets count")
    rep.eq({s["id"] for s in snd_cues}, soundcue_ids, "sound_cue_assets ids")
    for s in snd_cues:
        rep.check(set(s["variants"]) <= set(catalog) and all(catalog[v]["kind"] == "audio" for v in s["variants"]), f"{s['id']} variants valid")

    scues = cue["script_cues"]
    rep.eq(len(scues), 1726, "script cue rows")
    rep.eq(len({c["id"] for c in scues}), 1726, "script cue ids unique")
    rep.eq(collections.Counter(c["command"] for c in scues), SCRIPT_COMMAND_COUNTS, "script command counts")
    rep.eq(collections.Counter(c["resolution"]["status"] for c in scues), SCRIPT_STATUS_COUNTS, "script status counts")
    rep.eq(len({t for c in scues for t in c["target_ids"]}), 849, "script distinct target assets")
    targetless_allowed = {"no_text_property", "resolved_control", "missing_text_voice", "unresolved_profile_mapping"}
    allowed_statuses = set(SCRIPT_STATUS_COUNTS)
    for c in scues:
        cid = c["id"]
        rep.check(c["source"] == "script", f"{cid} source script")
        for k in ("script", "script_name", "package_path", "export_index", "export_name", "command", "class_name",
                  "role", "properties", "target_ids", "resolution", "metadata"):
            rep.check(k in c, f"{cid} missing field {k}")
        rep.check(all(t in catalog for t in c["target_ids"]), f"{cid} target exists in catalog")
        status = c["resolution"]["status"]
        rep.check(status in allowed_statuses, f"{cid} known status {status}")
        if status in targetless_allowed:
            rep.check(not c["target_ids"], f"{cid} status {status} must have no targets")
        else:
            rep.check(bool(c["target_ids"]), f"{cid} status {status} must have targets")
    rep.check(csum["script_cues"] == 1726, "summary script_cues")
    rep.eq(csum["script_cues_by_command"], SCRIPT_COMMAND_COUNTS, "summary script_cues_by_command")
    rep.eq(csum["script_cues_by_status"], SCRIPT_STATUS_COUNTS, "summary script_cues_by_status")

    by_asset = cue["by_asset"]
    rep.eq(len(by_asset), 1062, "by_asset entries")
    rep.eq(set(by_asset), set(catalog), "by_asset keys == catalog keys")
    for cid, entry in by_asset.items():
        rep.eq(entry["kind"], catalog[cid]["kind"], f"by_asset {cid} kind")
        rep.eq(entry["name"], catalog[cid]["name"], f"by_asset {cid} name")
        rep.eq(entry["ref_count"], len(entry["references"]), f"by_asset {cid} ref_count == len")
        rep.check(all(r.get("source") for r in entry["references"]), f"by_asset {cid} refs have source")
    # Every script cue target has a matching script reference in by_asset.
    script_ref_keys = collections.defaultdict(set)
    for cid, entry in by_asset.items():
        for r in entry["references"]:
            if r.get("source") == "script":
                script_ref_keys[cid].add((r.get("script"), r.get("export_index"), r.get("command"), r.get("role")))
    for c in scues:
        key = (c["script"], c["export_index"], c["command"], c["role"])
        for t in c["target_ids"]:
            rep.check(key in script_ref_keys[t], f"missing script ref in by_asset {t} for {c['id']}")

    playse = [c for c in scues if c["command"] == "PlaySE"]
    playse_targets = {t for c in playse for t in c["target_ids"]}
    rep.check(all(c["resolution"]["status"] == "resolved" for c in playse), "all PlaySE resolved")
    rep.eq(len(playse_targets), 74, "PlaySE distinct target assets")
    labels = cue["script_cue_playse_labels"]
    expected_labels = {
        "END02_Footstep": ["se/Footstep_Outside"], "EndNoise": ["se/EVE_END09_SE_NOISE"],
        "OverkillVoice": ["se/LEVEL4_OVERKILL_PUKE_SE", "voice/BATTLE_WIN_PHASE010_010", "voice/BATTLE_WIN_PHASE010_030"],
        "Painful": ["se/T_PRERENDER_PAINFUL"], "WinJingle": ["me/me002"],
    }
    rep.eq(labels, expected_labels, "PlaySE labels map")
    stopse = [c for c in scues if c["command"] == "StopSE"]
    rep.eq(len(stopse), 4, "StopSE rows")
    rep.check(all(c["resolution"]["status"] == "resolved" and c["target_ids"] for c in stopse), "all StopSE resolved")
    label_targets = {t for ts in labels.values() for t in ts}
    rep.check(all(set(c["target_ids"]) <= label_targets for c in stopse), "StopSE targets from PlaySE labels")

    playbgm = [c for c in scues if c["command"] == "PlayBGM"]
    bgm_scues = [c for c in playbgm if c["resolution"]["status"] == "resolved_sound_cue_expanded"]
    rep.eq(len(bgm_scues), 2, "PlayBGM SoundCue cues")
    rep.eq({c["metadata"]["sound_cue_id"] for c in bgm_scues}, {"soundcue/SC_bgm010_Once", "soundcue/SC_bgm210_Once"}, "PlayBGM SoundCue ids")
    for c in bgm_scues:
        scid = c["metadata"]["sound_cue_id"]
        variant = catalog[scid]["variants"][0]
        rep.check(scid in c["target_ids"] and variant in c["target_ids"], f"PlayBGM {scid} expands cue+variant")
    rep.check(all(c["resolution"]["status"] in {"resolved", "resolved_sound_cue_expanded"} for c in playbgm), "PlayBGM statuses")
    rep.eq(sum(1 for c in bgm_scues if c["metadata"]["sound_cue_id"] == "soundcue/SC_bgm010_Once"), 1, "SC_bgm010_Once used once in script")
    rep.eq(sum(1 for c in bgm_scues if c["metadata"]["sound_cue_id"] == "soundcue/SC_bgm210_Once"), 1, "SC_bgm210_Once used once in script")

    for cmd, expected_n in (("PlayMovie", 13), ("PreloadMovie", 2)):
        rows = [c for c in scues if c["command"] == cmd]
        rep.eq(len(rows), expected_n, f"{cmd} count")
        rep.check(all(c["resolution"]["status"] == "resolved_comic_data_asset" and c["target_ids"] for c in rows), f"{cmd} status resolved_comic_data_asset")
        rep.check(all(t.startswith("video/") for c in rows for t in c["target_ids"]), f"{cmd} targets videos")
    for cmd, expected_n in (("PlayFullscreenMovie", 9), ("PlaySkillMovie", 2)):
        rows = [c for c in scues if c["command"] == cmd]
        rep.eq(len(rows), expected_n, f"{cmd} count")
        rep.check(all(c["resolution"]["status"] == "resolved" and len(c["target_ids"]) == 1 and c["target_ids"][0].startswith("video/") for c in rows), f"{cmd} targets single video")
    ftc = [c for c in scues if c["command"] == "PlayFamTrickCutIn"]
    rep.eq(len(ftc), 1, "PlayFamTrickCutIn count")
    rep.eq(ftc[0]["resolution"]["status"], "resolved_table_candidates", "PlayFamTrickCutIn status")
    rep.eq(len(ftc[0]["target_ids"]), 9, "PlayFamTrickCutIn 9 flipbook candidates")
    chooser_all = {c["metadata"]["chooser_tag"] for c in scues if c["metadata"].get("chooser_tag")}
    chooser_candidates = {c["metadata"]["chooser_tag"] for c in scues if c["resolution"]["status"] == "resolved_chooser_tag_candidates"}
    chooser_single = chooser_all - chooser_candidates
    rep.eq(len(chooser_all), 16, "chooser tags used by scripts")
    rep.eq(len(chooser_candidates), 13, "multi-candidate chooser tags used by scripts")
    rep.eq(chooser_single, {"Bacchus.Anim.Fam.MainGame.Win.A", "Bacchus.Anim.Fam.MainGame.Win.B", "Bacchus.Anim.Fam.MainGame.Cheers.1frame"}, "directly resolved chooser tags")
    chooser_direct_targets = {
        "Bacchus.Anim.Fam.MainGame.Win.A": ["flipbook/PF_FAM_WIN_A_TYPEA_BACK", "flipbook/PF_FAM_WIN_A_TYPEA_FRONT"],
        "Bacchus.Anim.Fam.MainGame.Win.B": ["video/movie_64.mp4"],
        "Bacchus.Anim.Fam.MainGame.Cheers.1frame": ["video/movie_33.mp4"],
    }
    for c in scues:
        tag = c["metadata"].get("chooser_tag")
        if tag in chooser_direct_targets:
            rep.eq(c["resolution"]["status"], "resolved", f"direct chooser tag {c['id']} status")
            rep.eq(sorted(c["target_ids"]), sorted(chooser_direct_targets[tag]), f"direct chooser tag {c['id']} targets")

    rep.start("data_cues_and_text")
    dc = cue["data_cues"]
    rep.eq(csum["data_cue_counts"], DATA_CUE_COUNTS, "summary data_cue_counts")
    rep.eq(dc["game_level_bgm"]["counts"], {"levels": 5, "cues": 20, "battle_cues": 15, "search_cues": 5}, "data game_level_bgm counts")
    rep.eq(len(dc["game_level_bgm"]["levels"]), 5, "game level list")
    rep.eq(len(dc["game_level_bgm"]["cues"]), 20, "game level cue list")
    rep.eq(dc["skill_videos"]["counts"], {"skill_assets_total": 21, "skill_video_cues": 9}, "skill_videos counts")
    rep.eq(len(dc["skill_videos"]["cues"]), 9, "skill videos cues len")
    rep.eq(dc["fam_mouth_clips"]["counts"], {"clips": 11}, "fam_mouth counts")
    rep.eq(len(dc["fam_mouth_clips"]["clips"]), 11, "fam_mouth clips len")
    rep.eq(dc["fam_trick_cutin"]["counts"], {"entries": 9}, "fam_trick_cutin counts")
    rep.eq(len(dc["fam_trick_cutin"]["entries"]), 9, "fam_trick_cutin entries len")
    rep.eq(dc["chobi_flipbook_refs"]["counts"], {"flipbook_refs": 1}, "chobi counts")
    rep.eq(dc["souls_flipbooks"]["counts"], {"souls": 54, "flipbook_refs": 108, "distinct_flipbooks": 26}, "souls counts")
    rep.eq(len(dc["souls_flipbooks"]["souls"]), 54, "souls list len")
    rep.eq(dc["nega_pulse"]["cue"]["target_ids"], ["se/DrinkingReaction"], "nega_pulse target")
    rep.eq(dc["comic_movies"]["counts"], {"comic_data_assets": 11}, "comic_movies counts")
    rep.eq(len(dc["comic_movies"]["cues"]), 11, "comic_movies cues len")
    rep.eq(dc["fam_animations"]["counts"], {"animations": 72, "by_backend": {"flipbook": 10, "media": 62}}, "fam_animations counts")
    rep.eq(len(dc["fam_animations"]["animations"]), 72, "fam_animations len")
    rep.eq(dc["fam_animations"]["counts"]["by_backend"], {"media": 62, "flipbook": 10}, "fam backend counts")
    rep.eq(len(dc["chooser_tables"]["tables"]), 2, "chooser tables len")
    rep.eq(dc["chooser_tables"]["shipping_tag_count"], 33, "chooser shipping tag count")
    rep.eq(len(dc["chooser_tables"]["tag_candidates"]), 33, "chooser tag candidates len")
    rep.eq(set(dc["chooser_tables"]["tables"]), {"CT_MovieSource_Fam_V3", "CT_MovieSource_Fam_V3_Demo"}, "chooser table names")
    rep.eq(dc["chooser_tables"]["shipping_table"], "CT_MovieSource_Fam_V3", "shipping chooser table")
    data_ids = set()

    def walk_ids(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k == "target_ids" and isinstance(v, list):
                    data_ids.update(v)
                walk_ids(v)
        elif isinstance(obj, list):
            for v in obj:
                walk_ids(v)

    walk_ids(dc)
    rep.check(len(data_ids) == 150, f"data cue distinct target ids {len(data_ids)}")
    rep.check(all(t in catalog for t in data_ids), "all data cue target ids exist in catalog")

    tv = cue["text_voice_links"]
    rep.eq(tv["link_count"], 698, "text voice link_count")
    rep.eq(len(tv["links"]), 698, "text voice links len")
    rep.eq(tv["distinct_voice_assets"], 698, "text distinct voice assets")
    rep.eq(tv["by_table"], TEXT_TABLE_EXPECTED, "text by_table")
    rep.eq(tv["unmatched_voice_assets"], UNMATCHED_VOICES, "text unmatched voices")
    rep.eq(len({(l["table"], l["key"]) for l in tv["links"]}), 698, "text links unique (table,key)")
    for l in tv["links"]:
        rep.check(l["voice_id"] in catalog and catalog[l["voice_id"]]["kind"] == "audio", f"text link voice exists {l['table']}:{l['key']}")
        rep.eq(l["target_ids"], [l["voice_id"]], f"text link target_ids {l['table']}:{l['key']}")
        rep.eq(l["resolution"], "exact_text_key_equals_voice_asset_name", f"text link resolution {l['table']}:{l['key']}")
    voice_unref = [cid for cid in UNMATCHED_VOICES if by_asset[cid]["ref_count"] == 0]
    rep.eq(sorted(voice_unref), UNMATCHED_VOICES, "all unmatched voices remain unreferenced")

    rep.start("package_ui_refs")
    pr = cue["package_reference_cues"]
    rep.eq(pr["entry_count"], 51, "package reference entries")
    rep.eq(pr["summary"], {"entries": 51, "distinct_assets": 51, "reference_instances": 100}, "package reference summary")
    pr_ids = []
    for e in pr["entries"]:
        aid = e["asset_id"]
        pr_ids.append(aid)
        rep.check(aid in catalog and catalog[aid]["kind"] == "audio" and catalog[aid]["category"] == "se", f"package ref {aid} is SE audio")
        rep.eq(e["target_ids"], [aid], f"package ref {aid} target_ids")
        rep.check(e["references"] and all(r.get("package") and r.get("kind") and r.get("strength") for r in e["references"]), f"package ref {aid} reference fields")
        rep.eq(e["reference_count"], len(e["references"]), f"package ref {aid} count")
        refs_here = by_asset[aid]["references"]
        rep.check(refs_here and all(r["source"] == "package_reference" for r in refs_here), f"package ref {aid} only package_reference refs in by_asset")
        rep.eq(sorted((r["package"], r["kind"], r["strength"]) for r in refs_here), sorted((r["package"], r["kind"], r["strength"]) for r in e["references"]), f"package ref {aid} by_asset matches entries")
    rep.eq(len(set(pr_ids)), 51, "package ref assets unique")
    rep.check(all(a in by_asset and by_asset[a]["ref_count"] > 0 for a in pr_ids), "package refs marked referenced")
    bodyfall = next(e for e in pr["entries"] if e["asset_id"] == "se/Bodyfall")
    rep.eq(bodyfall["references"][0]["package"], "Bacchus/Gameplay/MainGame/ScoreBoard/BP_Board.uasset", "Bodyfall package ref")
    click = next(e for e in pr["entries"] if e["asset_id"] == "se/ClickButton")
    rep.eq(click["reference_count"], 19, "ClickButton package ref count")

    ur = cue["ui_media_reference_cues"]
    rep.eq(ur["entry_count"], 4, "ui media reference entries")
    rep.eq(ur["summary"], {"entries": 4, "distinct_assets": 4, "reference_instances": 4}, "ui media reference summary")
    ui_expected = {
        "video/movie_03.mp4": ("T_PRERENDER_DOOR_OPEN", "Bacchus/Art/UI/Title/WB_Title.uasset"),
        "video/movie_68.mp4": ("T_PRERENDER_OP_EN", "Bacchus/Art/UI/Boot/WB_Boot.uasset"),
        "video/movie_69.mp4": ("T_PRERENDER_OP_JP", "Bacchus/Art/UI/Boot/WB_Boot.uasset"),
        "video/movie_70.mp4": ("T_PRERENDER_OP_SC", "Bacchus/Art/UI/Boot/WB_Boot.uasset"),
    }
    rep.eq({e["asset_id"] for e in ur["entries"]}, set(ui_expected), "ui media reference asset ids")
    for e in ur["entries"]:
        vid = e["asset_id"]
        nm, pkg = ui_expected[vid]
        rep.eq(e["name"], nm, f"ui ref {vid} name")
        rep.eq(e["target_ids"], [vid], f"ui ref {vid} target")
        rep.eq([r["package"] for r in e["references"]], [pkg], f"ui ref {vid} package")
        rep.check(isinstance(e.get("association"), dict) and e["association"].get("system"), f"ui ref {vid} association")
        refs_here = by_asset[vid]["references"]
        rep.check(refs_here and all(r["source"] == "ui_media_reference" for r in refs_here), f"ui ref {vid} by_asset refs")

    gr = cue["gameplay_reference_cues"]
    rep.eq(gr["entry_count"], 1, "gameplay reference entries")
    rep.eq(gr["summary"], {"entries": 1, "distinct_assets": 1, "reference_instances": 1}, "gameplay reference summary")
    rep.eq([e["asset_id"] for e in gr["entries"]], ["flipbook/PF_RabbitSmoke_Temp"], "gameplay reference asset")
    ge = gr["entries"][0]
    rep.eq(ge["target_ids"], ["flipbook/PF_RabbitSmoke_Temp"], "gameplay reference target")
    ge_ref = {
        "package": "/Game/Bacchus/Gameplay/Search/Rabbit/BP_InteractObject_Rabbit",
        "property_path": "components[SmokeFlipbook:PaperFlipbookComponent].SourceFlipbook",
        "asset_path": "/Game/Bacchus/Gameplay/Search/Rabbit/PF_RabbitSmoke_Temp",
    }
    rep.eq(ge["references"], [ge_ref], "gameplay reference detail")
    rep.eq(by_asset["flipbook/PF_RabbitSmoke_Temp"]["references"],
           [{"source": "gameplay_asset_reference", **ge_ref}], "gameplay reference by_asset")

    rep.start("package_scan_mix_and_by_asset")
    ps = cue["script_audio_package_refs"]
    rep.eq(ps["entry_count"], 95, "package scan entries")
    rep.eq(len(ps["entries"]), 95, "package scan entries len")
    rep.eq(ps["summary"], {"entries": 95, "entries_with_refs": 95, "distinct_target_assets": 768, "target_ref_instances": 865}, "package scan summary")
    pkg_target_ids = set()
    for e in ps["entries"]:
        union = set()
        for k in ("bgm", "se", "me", "voice"):
            for tid in e["refs"].get(k, []):
                rep.check(tid in catalog and catalog[tid]["kind"] == "audio", f"package scan {e['name']} target exists {tid}")
                union.add(tid)
        rep.eq(sorted(e["target_ids"]), sorted(union), f"package scan {e['name']} target union")
        rep.eq(e["ref_counts"], {k: len(e["refs"].get(k, [])) for k in ("bgm", "se", "me", "voice")}, f"package scan {e['name']} ref_counts")
        pkg_target_ids.update(union)
        for tid in union:
            ok = any(r["source"] == "audio_package_scan" and r.get("package") == e["name"] for r in by_asset[tid]["references"])
            rep.check(ok, f"package scan {e['name']} ref registered in by_asset {tid}")
    rep.eq(len(pkg_target_ids), 768, "package scan distinct target ids")

    rtm = cue["runtime_mix"]
    rep.eq(rtm["mix"], EXPECTED_MIX, "runtime mix exact")
    rep.eq(rtm["sound_classes"], {
        "SC_BGM": {"bus": "BGM", "parent": "SC_Master", "children": []},
        "SC_Master": {"bus": "Master", "parent": None, "children": ["SC_BGM", "SC_SE", "SC_Voice"]},
        "SC_SE": {"bus": "SFX", "parent": "SC_Master", "children": []},
        "SC_Voice": {"bus": "Voice", "parent": "SC_Master", "children": []},
    }, "runtime sound_classes")
    rep.eq(len(rtm["bgm_families"]), 21, "bgm_families count")
    rep.eq(set(rtm["se_numbered_groups"]), {"Baccuhs_NumberDown", "Baccuhs_NumberUp"}, "se numbered groups")
    rep.eq(len(rtm["se_numbered_groups"]["Baccuhs_NumberDown"]), 9, "se numbered group size")
    rep.check(all(t in catalog and catalog[t]["kind"] == "audio" for ts in rtm["bgm_families"].values() for t in ts), "bgm family targets exist")

    av_ids = {a["id"] for a in aud_assets} | {v["id"] for v in vids} | {f["id"] for f in fbs}
    unref = sorted(cid for cid in av_ids if by_asset[cid]["ref_count"] == 0)
    unref_catalog = sorted(cid for cid, e in by_asset.items() if e["ref_count"] == 0)
    ref_entries = sum(1 for e in by_asset.values() if e["ref_count"] > 0)
    av_ref = {cid for cid in av_ids if by_asset[cid]["ref_count"] > 0}
    sc_ref = sorted(cid for cid in catalog if catalog[cid]["kind"] == "sound_cue" and by_asset[cid]["ref_count"] > 0)
    sc_unref = sorted(cid for cid in catalog if catalog[cid]["kind"] == "sound_cue" and by_asset[cid]["ref_count"] == 0)
    rep.eq(sc_ref, ["soundcue/SC_MainGame_Board_Count_Up", "soundcue/SC_bgm010_Once", "soundcue/SC_bgm210_Once"], "referenced SoundCue graphs")
    rep.eq(sc_unref, ["soundcue/SC_MainGame_Board_Count_Down", "soundcue/SC_MainGame_Serach_FootStep"], "unreferenced SoundCue graphs")
    rep.eq(ref_entries, 1025, "by_asset referenced_entries")
    rep.eq(len(av_ref), 1022, "by_asset av_assets_referenced")
    rep.eq(len(unref), 35, "by_asset av_assets_without_static_cue_reference")
    rep.eq(ref_entries, len(av_ref) + len(sc_ref), "by_asset referenced_entries == referenced AV + referenced SoundCues")
    rep.eq(unref_catalog, sorted(unref + sc_unref), "unreferenced catalog entries == unreferenced AV + unreferenced SoundCues")
    rep.eq(csum["by_asset"]["catalog_entries"], 1062, "summary by_asset catalog_entries")
    rep.eq(csum["by_asset"]["referenced_entries"], 1025, "summary by_asset referenced_entries")
    rep.eq(csum["by_asset"]["av_assets_referenced"], 1022, "summary by_asset av_assets_referenced")
    rep.eq(csum["by_asset"]["av_assets_without_static_cue_reference"], 35, "summary by_asset av unref count")
    rep.eq(csum["by_asset"]["av_assets_without_static_cue_reference_ids"], unref, "summary by_asset unref ids")
    unref_counts = collections.Counter(x.split("/", 1)[0] for x in unref)
    rep.eq(dict(unref_counts), {"editor_ui": 8, "flipbook": 15, "se": 1, "voice": 11}, "unref AV category counts")
    rep.check("se/TextNext" in unref, "se/TextNext unref")
    rep.check(set(UNMATCHED_VOICES) <= set(unref), "all unmatched voices unref")
    rep.eq(csum["text_voice_links"], 698, "summary text_voice_links")
    rep.eq(csum["audio_package_scan_entries"], 95, "summary audio_package_scan_entries")
    rep.eq(csum["package_reference_cues"], 51, "summary package_reference_cues")
    rep.eq(csum["ui_media_reference_cues"], 4, "summary ui_media_reference_cues")
    rep.eq(csum["gameplay_reference_cues"], 1, "summary gameplay_reference_cues")
    rep.eq(csum["audio_assets"], 898, "summary audio_assets")
    rep.eq(csum["video_assets"], 85, "summary video_assets")
    rep.eq(csum["flipbook_assets"], 74, "summary flipbook_assets")
    rep.eq(csum["av_assets_total"], 1057, "summary av_assets_total")
    rep.eq(csum["target_catalog_entries"], 1062, "summary target_catalog_entries")
    rep.eq(csum["script_cues"], 1726, "summary script_cues")
    rep.eq(csum["audio_controls"], 11, "summary audio_controls")
    rep.eq(csum["sound_cue_assets"], 5, "summary sound_cue_assets")

    # ------------------------------------------------------------- unresolved
    rep.start("unresolved_and_oos")
    unres = cue["unresolved"]
    rep.eq(len(unres), 50, "unresolved entry count")
    kinds = collections.Counter(e["kind"] for e in unres)
    expected_kinds = {
        "av_assets_without_static_cue_reference": 1, "control_default_parameters_not_serialized": 1,
        "dialogue_text_key_missing_voice": 6, "dialogue_without_text_property": 1,
        "flipbooks_without_static_cue_reference": 1, "payload_cache_absent": 1,
        "se_loop_metadata_discrepancy": 4, "static_scan_unmapped_waves": 1,
        "unreferenced_audio_or_control_asset": 14, "video_u7_e10_policy_divergence": 19,
        "voice_effect_profile_mapping_unresolved": 1,
    }
    rep.eq(dict(kinds), expected_kinds, "unresolved kind counts")
    rep.eq(csum["unresolved_entries"], 50, "summary unresolved_entries")
    rep.eq(csum["unresolved_by_kind"], expected_kinds, "summary unresolved_by_kind")
    rep.eq(len({e["id"] for e in unres}), 50, "unresolved ids unique")

    def one(kind):
        return [e for e in unres if e["kind"] == kind]

    div_unres = one("video_u7_e10_policy_divergence")
    rep.eq({e["name"] for e in div_unres}, VIDEO_DIVERGENT_NAMES, "unresolved video divergence names")
    rep.eq(len(div_unres), 19, "unresolved video divergence count")
    unref_g05 = one("unreferenced_audio_or_control_asset")
    rep.eq(sorted(e["asset_id"] for e in unref_g05), sorted(UNREFERENCED_G05_IDS), "unresolved g05 unreferenced ids")
    rep.check(all(e["next_probe"] for e in unref_g05), "g05 unref entries have next_probe")
    miss = one("dialogue_text_key_missing_voice")
    rep.eq({e["text_key"] for e in miss}, MISSING_VOICE_KEYS, "unresolved missing voice keys")
    rep.check(all(e["text_key_exists"] is True for e in miss), "missing voice text keys exist in text table")
    explicit = [e for e in miss if e["explicit_target_ids"]]
    rep.eq(len(explicit), 1, "exactly one missing voice has explicit fallback")
    rep.eq(explicit[0]["text_key"], "EVE_END03_020", "explicit fallback key")
    rep.eq(explicit[0]["explicit_target_ids"], ["se/TextType_SOUL"], "explicit fallback target")
    rep.eq(explicit[0]["explicit_voice_path"], "/Game/Bacchus/Audio/SE/TextType_SOUL.TextType_SOUL", "explicit fallback path")
    loop_unres = one("se_loop_metadata_discrepancy")
    rep.eq({e["asset_id"] for e in loop_unres}, LOOP_DISCREPANCY_IDS, "unresolved loop discrepancy ids")
    rep.check(all(e["original_looping"] is True and e["bundle_hint"] is False for e in loop_unres), "unresolved loop values")
    av_unres = one("av_assets_without_static_cue_reference")[0]
    rep.eq(av_unres["count"], 35, "unresolved av unref count")
    rep.eq(av_unres["in_game_count"], 27, "unresolved av unref in_game_count")
    rep.eq(av_unres["by_category"], {"editor_ui": 8, "flipbook": 15, "se": 1, "voice": 11}, "unresolved av unref by_category")
    rep.eq(av_unres["asset_ids"], unref, "unresolved av unref ids match by_asset")
    rep.eq(len(av_unres["editor_only_excluded_ids"]), 8, "unresolved av unref editor excluded count")
    fb_unres = one("flipbooks_without_static_cue_reference")[0]
    fb_unres_ids = sorted(x for x in unref if x.startswith("flipbook/"))
    rep.eq(fb_unres["count"], 15, "unresolved flipbook unref count")
    rep.eq(fb_unres["flipbook_ids"], fb_unres_ids, "unresolved flipbook unref ids match by_asset")
    dnt = one("dialogue_without_text_property")[0]
    rep.eq(dnt["count"], 107, "dialogue without text count")
    rep.eq(len(dnt["occurrences"]), 107, "dialogue without text occurrences len")
    ve = one("voice_effect_profile_mapping_unresolved")[0]
    rep.eq(ve["count"], 4, "voice effect unresolved count")
    rep.eq(len(ve["occurrences"]), 4, "voice effect occurrences len")
    rep.eq(ve["candidate_control_ids"], ["voiceeffect/SMX_VoiceAbyss_Reflections", "voiceeffect/SMX_VoiceAbyss_Reverb"], "voice effect candidate controls")
    rep.eq(ve["candidate_preset_ids"], ["voiceeffect/SEP_VoiceAbyss_Reflections", "voiceeffect/SEP_VoiceAbyss_Reverb", "voiceeffect/SEP_VoiceAbyss_ReverbBand"], "voice effect candidate presets")
    unm = one("static_scan_unmapped_waves")[0]
    rep.eq(unm["count"], 100, "unmapped waves count")
    rep.eq(len(unm["waves"]), 100, "unmapped waves list len")
    gaps = one("control_default_parameters_not_serialized")[0]["parameter_gaps"]
    rep.eq(gaps, {
        "SetBGMVolume": {"total": 59, "missing_volume": 24, "missing_duration": 8},
        "StopBGM": {"total": 24, "missing_fade_out_time": 21},
        "PlayBGM": {"total": 38, "missing_fade_in_time": 22, "missing_fade_out_time": 27, "missing_keep_after_script_end": 21},
    }, "control parameter gaps")
    payload = one("payload_cache_absent")[0]
    rep.check(payload.get("blocking_for_runtime_probe") is True and payload.get("next_probe"), "payload cache blocker documented")

    oos = cue["out_of_scope"]
    rep.eq(oos["counts"], OUT_OF_SCOPE_COUNTS, "out_of_scope counts")
    rep.eq(len(oos["commands"]), 11, "out_of_scope command count")
    rep.eq(oos["total_occurrences"], 183, "out_of_scope total occurrences")
    rep.eq(sum(oos["counts"].values()), 183, "out_of_scope counts sum")
    for cmd, c in oos["commands"].items():
        rep.eq(c["count"], OUT_OF_SCOPE_COUNTS[cmd], f"oos {cmd} count")
        rep.eq(len(c["occurrences"]), c["count"], f"oos {cmd} occurrences len")
        rep.check(c.get("reason_code") and c.get("reason") and c.get("next_probe"), f"oos {cmd} reason/next_probe")
    rep.eq(csum["out_of_scope_commands"], 11, "summary out_of_scope_commands")
    rep.eq(csum["out_of_scope_occurrences"], 183, "summary out_of_scope_occurrences")

    policy = cue["policy"]
    for k in ("scope", "audio_policy", "video_policy", "flipbook_policy", "cue_resolution_policy"):
        rep.check(isinstance(policy.get(k), dict), f"policy section {k}")
    rep.check("package_reference_fallback" in policy["cue_resolution_policy"], "policy package_reference_fallback documented")

    # --------------------------------------------------------------- markdown
    rep.start("docs_and_determinism")
    for needle in (
        "# Audio/Video Asset Inventory and Cue Map (p56)", "## Authority and scope", "## Asset totals",
        "## Audio inventory", "## Video inventory", "## Flipbook inventory", "## Cue map",
        "### Package/UI reference cues (non-script static evidence)", "## Sources", "## Reproduce and validate",
        "python tools/av/build_av_inventory.py", "python tools/av/validate_av_inventory.py",
    ):
        rep.check(needle in md, f"docs missing required text {needle!r}")
    rep.check("- [ ]" not in md, "docs must not contain unchecked checklist items")
    rep.check(len(md.encode("utf-8")) >= 15000, f"docs too small: {len(md.encode('utf-8'))}")
    for token in ("6937.061641", "898", "85", "74", "1,726", "698", "1,062", "51"):
        rep.check(token in md, f"docs missing expected value {token}")

    if skip_rerun:
        print("[section] determinism skipped (--skip-rerun)")
    else:
        gen = ROOT / GEN_REL
        with tempfile.TemporaryDirectory(prefix="p56_validate_") as td:
            d1 = Path(td) / "run1"
            d2 = Path(td) / "run2"
            procs = []
            for d in (d1, d2):
                r = subprocess.run([sys.executable, str(gen), "--out-dir", str(d)],
                                   cwd=str(ROOT), capture_output=True, text=True)
                procs.append(r)
                rep.eq(r.returncode, 0, f"generator rerun exit code (stderr={r.stderr[-400:]!r})")
            for rel in (INV_REL, CUE_REL, DOC_REL):
                f1, f2, f0 = d1 / rel, d2 / rel, ROOT / rel
                b1 = f1.read_bytes() if f1.is_file() else b""
                b2 = f2.read_bytes() if f2.is_file() else b""
                b0 = f0.read_bytes()
                rep.check(b1 == b2, f"determinism byte mismatch between reruns for {rel}")
                rep.check(b1 == b0, f"committed/working output differs from fresh generator run for {rel}")
                print(f"  {rel}: {len(b0)} bytes sha256={sha256_file(f0)}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate p56 AV inventory, cue map and docs.")
    ap.add_argument("--skip-rerun", action="store_true", help="Skip the two fresh generator reruns (determinism check).")
    args = ap.parse_args(argv)
    rep = Report()
    validate(rep, args.skip_rerun)
    if rep.failures:
        print(f"\nFAILED: {len(rep.failures)} of {rep.count} checks failed")
        for msg in rep.failures[:80]:
            print("  -", msg)
        if len(rep.failures) > 80:
            print(f"  ... and {len(rep.failures) - 80} more")
        return 1
    print(f"\nPASS: {rep.count} checks passed (p56 audio/video/flipbook inventory + cue map + docs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

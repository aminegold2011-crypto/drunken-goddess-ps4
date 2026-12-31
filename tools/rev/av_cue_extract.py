#!/usr/bin/env python3
"""Shared deterministic extraction/resolution logic for the p47 A/V cue dossier.

Scope (23 commands owned by p47):
  audio (8): PlayBGM, PlaySE, StopBGM, StopSE, SetBGMVolume,
             SetChallengeBGMLevel, SetVoiceEffect, ClearVoiceEffect
  video (10): PlayMovie, PlayFullscreenMovie, PlaySkillMovie, PreloadMovie,
              PauseMovie, StopMovie, HideFullscreenMovie, WaitFullscreenMovie,
              WaitMovieTime, PlaySequence
  dialogue (5): Dialogue, DialogueNoVoice, VoiceSyncDialogue, AcceptDialogue,
                ChoiceDialogue

Everything here is derived from committed manifests + original exe evidence
(analysis/rev/av_cue_exe_verification.json). No original binaries or media are
read or written; only paths/hashes/metadata in committed manifests are used.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import av_cue_semantics as S  # noqa: E402

COMMANDS = list(S.COMMANDS)
DIALOGUE_COMMANDS = list(S.DIALOGUE_COMMANDS)
AUDIO_COMMANDS = list(S.AUDIO_COMMANDS)
VIDEO_COMMANDS = list(S.VIDEO_COMMANDS)

VOICE_SUPPRESSED_COMMANDS = ("DialogueNoVoice", "VoiceSyncDialogue")
VOICE_SYNC_FLAG_COMMANDS = ("VoiceSyncDialogue",)

# Files read by the extractor/builder (all repo-relative).
INPUT_REL = {
    "exe_verification": "analysis/rev/av_cue_exe_verification.json",
    "pseudocode": "analysis/rev/av_cue_pseudocode.json",
    "p13_crosscheck": "analysis/rev/av_cue_p13_crosscheck.json",
    "event_scripts": "analysis/gameplay/event_scripts_decoded.json",
    "story_bundle": "analysis/gameplay/story_bundle.json",
    "classes": "analysis/gameplay/classes.json",
    "data_assets": "analysis/gameplay/data_assets.json",
    "comic_movies": "analysis/gameplay/extracted/ui/comic_movies.json",
    "audio_cues": "analysis/audio/audio_cues.json",
    "audio_fragment": "analysis/audio/audio_fragment.json",
    "audio_extracted_manifest": "analysis/audio/extracted_manifest.json",
    "video_inventory": "analysis/video/video_inventory.json",
    "prepared_movies": "analysis/video/prepared_movies_manifest.json",
    "video_uniform720": "analysis/video/video_fragment_uniform720.json",
}

AUDIO_RESOLUTION = (
    "audio_cues.assets + audio_fragment entry (audio/<category>/<lower name>) "
    "+ extracted_manifest decoded WAV"
)
VIDEO_RESOLUTION_DIRECT = "video_inventory.movie_package_path + prepared_movies + uniform720"
VIDEO_RESOLUTION_COMIC = (
    "comic_movies DA_ComicMovie MediaSource.asset -> video_inventory.movie_package_path "
    "+ prepared_movies + uniform720"
)

VOICE_LINK_NOTE = (
    "Exact StringTableEntry key matches /Game/Bacchus/Audio/Voice/<key> by name "
    "across the corpus; the automatic key->Voice lookup inside Dialogue Execute "
    "0x144d7c790 was not proven instruction-by-instruction, so this is labelled "
    "a name-convention hypothesis (while the +0xc0 voice gate itself is confirmed "
    "from the exe)."
)
AUTO_VOICE_BLOCKER_TEMPLATE = (
    "No /Game/Bacchus/Audio/Voice/{key} asset exists for text key "
    "{table}.{key}."
)
VOICE_EFFECT_BLOCKER = (
    "Exe resolves Profile FName via 0x142f072e0; exact mapping of profile "
    "'Abyss' to the 5 SEP_/SMX_VoiceAbyss_* presets is not proven (no content "
    "hashes in audio_cues for these preset assets)."
)
SEQUENCE_BLOCKER = (
    "LevelSequence package /Game/Bacchus/Art/LevelSequence/LS_PukePlayer.uasset "
    "appears only in data_assets.directory_index_sorted_paths; it is absent from "
    "data_assets.inventory and committed manifests contain neither its package "
    "hash nor its LevelSequence track/audio bindings."
)


def repo_path(rel: str) -> Path:
    return REPO / Path(rel)


def read_json_rel(rel: str):
    return json.loads(repo_path(rel).read_text(encoding="utf-8"))


def file_sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha256_path(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def input_record(rel: str) -> dict:
    p = repo_path(rel)
    data = p.read_bytes()
    return {
        "path": rel,
        "bytes": len(data),
        "sha256": file_sha256_bytes(data),
    }


def canonical_json_text(obj) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def write_text_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def bytes_lf(text: str) -> bytes:
    return text.replace("\r\n", "\n").encode("utf-8")


def _norm_asset_path(value: str) -> str:
    """Strip the UE object sub-path suffix used by InstancedStruct properties.

    '/Game/Bacchus/Audio/BGM/bgm150_2.bgm150_2' -> '/Game/Bacchus/Audio/BGM/bgm150_2'
    """
    if not isinstance(value, str):
        return value
    v = value.strip()
    if "." in v:
        head, tail = v.rsplit(".", 1)
        if "/" not in tail and tail == head.rsplit("/", 1)[-1]:
            return head
    return v


def normalize_property_value(prop: dict):
    ptype = prop.get("type")
    value = prop.get("value")
    if ptype == "StructProperty" and isinstance(value, dict):
        inst = value.get("instanced_struct")
        if isinstance(inst, dict):
            props = inst.get("properties") or {}
            if isinstance(props, dict):
                if "Path" in props:
                    return _norm_asset_path(props["Path"])
        return value
    if ptype == "TextProperty" and isinstance(value, dict):
        return {
            "history_type": value.get("history_type"),
            "key": value.get("key"),
            "table_id": value.get("table_id"),
        }
    if ptype == "EnumProperty" or ptype == "ByteProperty":
        return value
    return value


def _compact_uasset(asset: dict) -> dict | None:
    ua = asset.get("uasset")
    if not isinstance(ua, dict):
        return None
    return {
        "chunk": ua.get("chunk"),
        "offset": ua.get("offset"),
        "length": ua.get("length"),
        "stored_bytes": ua.get("stored_bytes"),
    }


def _compact_ubulk(asset: dict) -> dict | None:
    ub = asset.get("ubulk")
    if not isinstance(ub, dict):
        return None
    return {
        "chunk": ub.get("chunk"),
        "offset": ub.get("offset"),
        "length": ub.get("length"),
        "stored_bytes": ub.get("stored_bytes"),
        "block_count": ub.get("block_count"),
    }


def _wave_fragment_id(category: str, name: str) -> str:
    return "audio/%s/%s" % (category.lower(), name.lower())


class AssetResolver:
    """Deterministic logical-path -> committed-manifest real asset resolver."""

    def __init__(self):
        self.audio_cues = read_json_rel(INPUT_REL["audio_cues"])
        self.audio_fragment = read_json_rel(INPUT_REL["audio_fragment"])
        self.audio_extracted = read_json_rel(INPUT_REL["audio_extracted_manifest"])
        self.comic_raw = read_json_rel(INPUT_REL["comic_movies"])
        self.data_assets = read_json_rel(INPUT_REL["data_assets"])
        self.video_inventory = read_json_rel(INPUT_REL["video_inventory"])
        self.prepared_movies = read_json_rel(INPUT_REL["prepared_movies"])
        self.video_uniform720 = read_json_rel(INPUT_REL["video_uniform720"])
        self.story_bundle = read_json_rel(INPUT_REL["story_bundle"])
        self.event_scripts = read_json_rel(INPUT_REL["event_scripts"])
        self.classes = read_json_rel(INPUT_REL["classes"])

        self.audio_assets = self.audio_cues["assets"]
        self.audio_by_path = {a["path"]: a for a in self.audio_assets}
        self.fragment_by_path = {e["path"]: e for e in self.audio_fragment["entries"]}
        self.extracted_by_source = {
            a["source_asset"]: a
            for a in self.audio_extracted["assets"]
            if a.get("in_game_audio") and a.get("scope") == "game"
        }
        self.sound_cue_by_path = {
            sc["path"]: sc for sc in self.audio_cues.get("sound_cues", [])
        }
        self.voice_effect_preset_refs = self.audio_cues.get("voice_effects", {})
        self.voice_effect_presets = sorted(
            (a for a in self.audio_assets if a.get("kind") == "voice_effect_preset"),
            key=lambda a: a["path"],
        )
        self.sound_classes = {
            a["path"]: {
                "name": a["name"],
                "logical_path": a["path"],
                "parent": a.get("parent"),
                "bus": a.get("bus"),
                "children": a.get("children", []),
                "rel": a.get("rel"),
            }
            for a in self.audio_assets
            if a.get("kind") == "sound_class"
        }
        self.sound_mixes = {
            a["path"]: {
                "name": a["name"],
                "logical_path": a["path"],
                "classes": a.get("classes", []),
                "rel": a.get("rel"),
            }
            for a in self.audio_assets
            if a.get("kind") == "sound_mix"
        }
        self.attenuation_assets = {
            a["path"]: {
                "name": a["name"],
                "logical_path": a["path"],
                "rel": a.get("rel"),
                "used_by": a.get("used_by", []),
            }
            for a in self.audio_assets
            if a.get("kind") == "attenuation"
        }

        self.data_assets_by_path = {}
        for item in self.data_assets.get("inventory", []):
            self.data_assets_by_path[item["package_name"]] = item
            ap = item.get("asset_path", "")
            if ap.endswith(".uasset"):
                self.data_assets_by_path[ap[: -len(".uasset")]] = item
        self.directory_index = set(self.data_assets.get("directory_index_sorted_paths", []))

        self.comic_by_asset = {
            a["asset"]: a for a in self.comic_raw.get("assets", [])
        }

        self.video_by_pkg = {
            m["movie_package_path"]: m for m in self.video_inventory.get("movies", [])
        }
        self.prepared_by_source = {
            p["source_relpath"]: p for p in self.prepared_movies.get("videos", [])
        }
        self.prepared_by_key = {
            (p["category"], p["filename"]): p for p in self.prepared_movies.get("videos", [])
        }
        self.uniform_by_source = {
            e["source"]: e for e in self.video_uniform720.get("entries", [])
        }
        self.uniform_by_path = {
            e["path"]: e for e in self.video_uniform720.get("entries", [])
        }

        self.scripts_by_asset = {
            a["asset_path"]: a for a in self.story_bundle.get("assets", [])
        }
        self.scripts_by_id = {
            a["script_id"]: a for a in self.story_bundle.get("assets", [])
        }
        self.scripts_by_basename = {
            a["basename"]: a for a in self.story_bundle.get("assets", [])
        }
        self.decoded_scripts_by_asset = {
            a["asset_path"]: a for a in self.event_scripts.get("assets", [])
        }

        self.class_hierarchy = self._load_class_hierarchy()

    def _load_class_hierarchy(self):
        wanted = {
            "BCS_ChobiCommand_Dialogue",
            "BCS_ChobiCommand_DialogueNoVoice",
            "BCS_ChobiCommand_VoiceSyncDialogue",
            "BCS_ChobiCommand_AcceptDialogue",
            "BCS_ChobiCommand_ChoiceDialogue",
        }
        out = {}
        for sec in ("native_classes", "chobiscript_classes"):
            classes = self.classes.get(sec, {}).get("classes", [])
            if isinstance(classes, dict):
                classes = list(classes.values())
            for item in classes:
                name = item.get("name") or item.get("class_name")
                if name in wanted and name not in out:
                    out[name] = {
                        "name": name,
                        "parent": item.get("parent"),
                        "inheritance_chain": item.get("inheritance_chain", []),
                        "registration_func_va": (
                            item.get("reflection") or {}
                        ).get("registration_func_va"),
                        "class_slot_va": (item.get("reflection") or {}).get("class_slot_va"),
                        "native_subclasses": item.get("native_subclasses", []),
                    }
        return out

    # ---------------- audio waves / sound cues ----------------

    def wave_record(self, asset: dict) -> dict:
        name = asset["name"]
        path = asset["path"]
        category = asset.get("category", "")
        frag_id = _wave_fragment_id(category, name)
        frag = self.fragment_by_path.get(frag_id)
        ext = self.extracted_by_source.get(path)
        ua = _compact_uasset(asset)
        ub = _compact_ubulk(asset)
        meta = (frag or {}).get("meta") or {}
        wav = None
        if ext:
            wav = {
                "relpath": ext.get("path"),
                "sha256": ext.get("sha256"),
                "bytes": ext.get("bytes"),
                "format": ext.get("format"),
                "duration_seconds": ext.get("duration"),
                "duration_samples": ext.get("duration_samples"),
                "frames": ext.get("frames"),
                "sample_rate": ext.get("sample_rate"),
                "channels": ext.get("channels"),
                "bits_per_sample": ext.get("bits_per_sample"),
                "source_asset": ext.get("source_asset"),
                "manifest": INPUT_REL["audio_extracted_manifest"],
            }
        status = "resolved" if (frag and ext and frag.get("sha256")) else "unresolved"
        blocker = None
        if status != "resolved":
            blocker = (
                "audio_fragment/extracted_manifest mapping missing for %s "
                "(fragment_id=%s)" % (path, frag_id)
            )
        rec = {
            "asset_name": name,
            "category": category,
            "kind": "audio_wave",
            "source_kind": asset.get("kind"),
            "logical_path": path,
            "sound_class": asset.get("sound_class"),
            "uasset_rel": asset.get("rel"),
            "uasset_chunk": (ua or {}).get("chunk"),
            "uasset_offset": (ua or {}).get("offset"),
            "uasset_length": (ua or {}).get("length"),
            "uasset_stored_bytes": (ua or {}).get("stored_bytes"),
            "ubulk": ub,
            "fragment_path": frag_id if frag else None,
            "fragment_source": (frag or {}).get("source"),
            "raw_size": (frag or {}).get("raw_size"),
            "format": "pcm_s16le" if frag else None,
            "hash_kind": "pcm_s16le",
            "sha256": (frag or {}).get("sha256"),
            "duration_ms": meta.get("duration_ms"),
            "sample_rate": meta.get("sample_rate"),
            "channels": meta.get("channels"),
            "loop": meta.get("loop"),
            "wav": wav,
            "status": status,
            "confidence": "confirmed_asset" if status == "resolved" else "blocker",
            "resolution": AUDIO_RESOLUTION,
            "blockers": [blocker] if blocker else [],
        }
        return rec

    def resolve_audio_wave(self, path: str, role: str, *,
                           confidence: str = "confirmed_asset",
                           explicit_voice: bool = False,
                           voice_link: dict | None = None) -> dict:
        asset = self.audio_by_path.get(path)
        if not asset or asset.get("kind") != "sound_wave":
            blocker = "No sound_wave asset at %s in analysis/audio/audio_cues.json" % path
            return {
                "role": role,
                "logical_path": path,
                "kind": "audio_wave",
                "status": "unresolved",
                "confidence": "blocker",
                "resolution": "audio_cues.assets path lookup",
                "blockers": [blocker],
            }
        rec = self.wave_record(asset)
        ref = {
            "role": role,
            "asset_name": rec["asset_name"],
            "category": rec["category"],
            "kind": "audio_wave",
            "logical_path": rec["logical_path"],
            "status": rec["status"],
            "confidence": confidence if rec["status"] == "resolved" else "blocker",
            "hash_kind": "pcm_s16le",
            "sha256": rec["sha256"],
            "fragment_path": rec["fragment_path"],
            "fragment_source": rec["fragment_source"],
            "raw_size": rec["raw_size"],
            "format": rec["format"],
            "sample_rate": rec["sample_rate"],
            "channels": rec["channels"],
            "duration_ms": rec["duration_ms"],
            "loop": rec["loop"],
            "wav_path": (rec["wav"] or {}).get("relpath"),
            "wav_sha256": (rec["wav"] or {}).get("sha256"),
            "wav_bytes": (rec["wav"] or {}).get("bytes"),
            "uasset_rel": rec["uasset_rel"],
            "uasset_chunk": rec["uasset_chunk"],
            "uasset_length": rec["uasset_length"],
            "uasset_offset": rec["uasset_offset"],
            "ubulk": rec["ubulk"],
            "sound_class": rec["sound_class"],
            "resolution": rec["resolution"],
            "blockers": list(rec["blockers"]),
        }
        if explicit_voice:
            ref["explicit_voice"] = True
        if voice_link is not None:
            ref["voice_link"] = voice_link
        return ref

    def resolve_audio_sound_cue(self, sc: dict, role: str = "Sound") -> dict:
        cue = sc.get("cue", {})
        member_paths = list(cue.get("all_waves", []))
        members = []
        for mp in member_paths:
            m = self.resolve_audio_wave(mp, "cue_member")
            members.append({
                "asset_name": m.get("asset_name"),
                "category": m.get("category"),
                "logical_path": mp,
                "status": m.get("status"),
                "sha256": m.get("sha256"),
                "fragment_path": m.get("fragment_path"),
                "duration_ms": m.get("duration_ms"),
                "channels": m.get("channels"),
                "sample_rate": m.get("sample_rate"),
                "format": m.get("format"),
                "loop": m.get("loop"),
                "wav_path": m.get("wav_path"),
                "wav_sha256": m.get("wav_sha256"),
                "wav_bytes": m.get("wav_bytes"),
                "blockers": m.get("blockers", []),
            })
        member_shas = [m["sha256"] for m in members if m.get("sha256")]
        resolved_members = sum(1 for m in members if m.get("status") == "resolved")
        status = "resolved" if member_paths and resolved_members == len(members) else "unresolved"
        blockers = []
        if status != "resolved":
            blockers.append(
                "SoundCue %s has %d/%d member waves resolved"
                % (sc["path"], resolved_members, len(members))
            )
        switch_params = list(cue.get("switch_params", []))
        if switch_params:
            selection = {
                "confidence": "context_dependent",
                "rule": (
                    "SoundNodeSwitch parameter(s) %s select a member wave at runtime; "
                    "all %d member waves are enumerated and resolved."
                    % (", ".join(switch_params), len(members))
                ),
                "switch_params": switch_params,
            }
            if not blockers:
                blockers.append(
                    "Runtime SoundNodeSwitch parameter selection (%s) is caller-context "
                    "dependent; script only stores the SoundCue asset." % ", ".join(switch_params)
                )
            confidence = "context_dependent"
        else:
            selection = {
                "confidence": "confirmed_asset",
                "rule": "SoundCue exact wave references (no switch params).",
            }
            confidence = "confirmed_asset"
        return {
            "role": role,
            "asset_name": sc.get("name"),
            "category": sc.get("category"),
            "kind": "audio_sound_cue",
            "logical_path": sc.get("path"),
            "status": status,
            "confidence": confidence if status == "resolved" else "blocker",
            "hash_kind": "members",
            "sha256": None,
            "member_sha256s": member_shas,
            "members": members,
            "cue": {
                "nodes": cue.get("nodes", []),
                "switch_params": switch_params,
                "exact_wave_refs": cue.get("exact_wave_refs", []),
                "inferred_numbered_groups": cue.get("inferred_numbered_groups", []),
                "all_waves": member_paths,
            },
            "selection": selection,
            "sound_class": sc.get("sound_class"),
            "uasset_rel": sc.get("rel"),
            "uasset_chunk": (sc.get("uasset") or {}).get("chunk"),
            "uasset_length": (sc.get("uasset") or {}).get("length"),
            "uasset_offset": (sc.get("uasset") or {}).get("offset"),
            "resolution": "audio_cues sound_cue -> cue graph member waves -> "
                          "audio_fragment + extracted_manifest WAV",
            "blockers": blockers,
        }

    def resolve_audio_ref(self, path: str, role: str) -> dict:
        asset = self.audio_by_path.get(path)
        if not asset:
            return {
                "role": role,
                "logical_path": path,
                "kind": "audio_asset",
                "status": "unresolved",
                "confidence": "blocker",
                "resolution": "audio_cues.assets path lookup",
                "blockers": ["No audio asset at %s in analysis/audio/audio_cues.json" % path],
            }
        if asset.get("kind") == "sound_cue":
            return self.resolve_audio_sound_cue(asset, role=role)
        if asset.get("kind") == "sound_wave":
            return self.resolve_audio_wave(path, role)
        return {
            "role": role,
            "logical_path": path,
            "kind": asset.get("kind"),
            "status": "unresolved",
            "confidence": "blocker",
            "resolution": "audio_cues.assets path lookup",
            "blockers": ["Unsupported audio asset kind %s for %s" % (asset.get("kind"), path)],
        }

    def resolve_voice_effect_ref(self, profile: str) -> dict:
        needle = (profile or "").lower()
        candidates = []
        for a in self.voice_effect_presets:
            if needle and needle in a["name"].lower():
                ua = _compact_uasset(a) or {}
                candidates.append({
                    "asset_name": a["name"],
                    "category": "voiceeffect",
                    "kind": "voice_effect_preset",
                    "logical_path": a["path"],
                    "sha256": None,
                    "preset_refs": self.voice_effect_preset_refs.get(a["name"], {}).get(
                        "preset_refs", []
                    ),
                    "uasset_rel": a.get("rel"),
                    "uasset_chunk": ua.get("chunk"),
                    "uasset_length": ua.get("length"),
                    "uasset_offset": ua.get("offset"),
                })
        blockers = []
        if profile:
            blockers.append(VOICE_EFFECT_BLOCKER)
        return {
            "role": "Profile",
            "logical_path": profile,
            "kind": "voice_effect_preset_candidates",
            "status": "candidates" if candidates else "unresolved",
            "confidence": "context_dependent" if candidates else "blocker",
            "candidate_count": len(candidates),
            "candidates": candidates,
            "resolution": "name_contains_profile_in_voiceeffect_assets",
            "blockers": blockers,
        }

    # ---------------- video ----------------

    def _prepared_compact(self, p: dict) -> dict:
        out = {
            "index": p.get("index"),
            "filename": p.get("filename"),
            "category": p.get("category"),
            "source_relpath": p.get("source_relpath"),
            "output_relpath": p.get("output_relpath"),
            "app0_path": p.get("app0_path"),
            "action": p.get("action"),
            "e04_action": p.get("e04_action"),
            "ok": p.get("ok"),
            "errors": p.get("errors", []),
        }
        inp = p.get("input") or {}
        out["input"] = {
            "bytes": inp.get("bytes"),
            "sha256": inp.get("sha256"),
            "width": inp.get("width"),
            "height": inp.get("height"),
            "video_codec": inp.get("video_codec"),
            "profile": inp.get("profile"),
            "level": inp.get("level"),
            "pix_fmt": inp.get("pix_fmt"),
            "fps": inp.get("fps"),
            "nb_frames": inp.get("nb_frames"),
            "duration": inp.get("duration"),
            "video_bit_rate": inp.get("video_bit_rate"),
            "faststart": inp.get("faststart"),
            "has_audio": inp.get("has_audio"),
            "audio_codec": inp.get("audio_codec"),
            "audio_profile": inp.get("audio_profile"),
            "audio_sample_rate": inp.get("audio_sample_rate"),
            "audio_channels": inp.get("audio_channels"),
            "audio_duration": inp.get("audio_duration"),
        }
        outp = p.get("output") or {}
        out["output"] = {
            "bytes": outp.get("bytes"),
            "sha256": outp.get("sha256"),
            "width": outp.get("width"),
            "height": outp.get("height"),
            "video_codec": outp.get("video_codec"),
            "profile": outp.get("profile"),
            "level": outp.get("level"),
            "pix_fmt": outp.get("pix_fmt"),
            "fps": outp.get("fps"),
            "nb_frames": outp.get("nb_frames"),
            "duration": outp.get("duration"),
            "video_bit_rate": outp.get("video_bit_rate"),
            "faststart": outp.get("faststart"),
            "has_audio": outp.get("has_audio"),
            "audio_codec": outp.get("audio_codec"),
            "audio_sample_rate": outp.get("audio_sample_rate"),
            "audio_channels": outp.get("audio_channels"),
            "audio_duration": outp.get("audio_duration"),
        }
        verify = p.get("verify") or {}
        out["verify"] = {
            "probe": verify.get("probe"),
            "decode": verify.get("decode"),
            "faststart": verify.get("faststart"),
            "frames": verify.get("frames"),
            "fps": verify.get("fps"),
            "duration": verify.get("duration"),
            "audio": verify.get("audio"),
            "duration_delta_ms": verify.get("duration_delta_ms"),
        }
        return out

    def _uniform_compact(self, e: dict) -> dict:
        out = {
            "path": e.get("path"),
            "source": e.get("source"),
            "app0_path": e.get("app0_path"),
            "sha256": e.get("sha256"),
            "raw_size": e.get("raw_size"),
            "storage": e.get("storage"),
            "residency": e.get("residency"),
            "codec": e.get("codec"),
            "format": e.get("format"),
            "meta": e.get("meta"),
            "note": e.get("note"),
        }
        return out

    def _video_ref_for_package(self, pkg: str, role: str, *,
                               logical_path: str | None = None,
                               resolution: str = VIDEO_RESOLUTION_DIRECT,
                               da_comic_movie: dict | None = None,
                               da_comic_data_asset: dict | None = None) -> dict:
        inv = self.video_by_pkg.get(pkg)
        if not inv:
            return {
                "role": role,
                "logical_path": logical_path or pkg,
                "movie_package_path": pkg,
                "kind": "video_movie",
                "status": "unresolved",
                "confidence": "blocker",
                "resolution": resolution,
                "blockers": ["No movie package %s in analysis/video/video_inventory.json" % pkg],
            }
        source_rel = inv.get("pak_path_relative_to_mount")
        prepared = self.prepared_by_source.get(source_rel)
        if not prepared:
            prepared = self.prepared_by_key.get(
                (inv.get("category"), inv.get("relative_path", "").rsplit("/", 1)[-1])
            )
        uniform = None
        if prepared:
            uniform = self.uniform_by_source.get(prepared.get("output_relpath"))
        blockers = []
        if inv.get("sha256") != (prepared or {}).get("input", {}).get("sha256"):
            blockers.append("video_inventory sha256 != prepared_movies input.sha256 for %s" % pkg)
        if not prepared:
            blockers.append("No prepared_movies entry for %s" % pkg)
        if not uniform:
            blockers.append("No video_fragment_uniform720 entry for %s" % pkg)
        if prepared and not prepared.get("ok"):
            blockers.append("prepared_movies ok=false for %s: %s" % (pkg, prepared.get("errors")))
        status = "resolved" if (prepared and uniform and not blockers) else "unresolved"
        vin = inv.get("video") or {}
        ain = inv.get("audio") or {}
        video_meta = {
            "codec_name": vin.get("codec_name"),
            "profile": vin.get("profile"),
            "level": vin.get("level"),
            "width": vin.get("width"),
            "height": vin.get("height"),
            "pix_fmt": vin.get("pix_fmt"),
            "r_frame_rate": vin.get("r_frame_rate"),
            "avg_frame_rate": vin.get("avg_frame_rate"),
            "duration_seconds": vin.get("duration_seconds"),
            "nb_frames": vin.get("nb_frames"),
            "bit_rate_bps": vin.get("bit_rate_bps"),
            "has_b_frames": vin.get("has_b_frames"),
        }
        audio_meta = {
            "present": ain.get("present"),
            "codec_name": ain.get("codec_name"),
            "profile": ain.get("profile"),
            "sample_rate_hz": ain.get("sample_rate_hz"),
            "channels": ain.get("channels"),
            "bit_rate_bps": ain.get("bit_rate_bps"),
            "duration_seconds": ain.get("duration_seconds"),
        }
        ref = {
            "role": role,
            "asset_name": inv.get("name"),
            "category": inv.get("category"),
            "kind": "video_movie",
            "logical_path": logical_path or pkg,
            "movie_name": inv.get("name"),
            "movie_package_path": pkg,
            "relative_path": inv.get("relative_path"),
            "status": status,
            "confidence": "confirmed_asset" if status == "resolved" else "blocker",
            "hash_kind": "source_mp4_ftyp_sha256",
            "sha256": inv.get("sha256"),
            "resolution": resolution,
            "video_meta": video_meta,
            "audio_meta": audio_meta,
            "prepared": self._prepared_compact(prepared) if prepared else None,
            "uniform720": self._uniform_compact(uniform) if uniform else None,
            "blockers": blockers,
        }
        if da_comic_movie is not None:
            ref["da_comic_movie"] = da_comic_movie
        if da_comic_data_asset is not None:
            ref["da_comic_data_asset"] = da_comic_data_asset
        return ref

    def resolve_video_ref(self, logical_path: str, role: str = "Movie") -> dict:
        path = _norm_asset_path(logical_path)
        if path in self.comic_by_asset:
            comic = self.comic_by_asset[path]
            fad = comic.get("properties", {}).get("FamAnimationData", {})
            media_source = (fad.get("MediaSource") or {}).get("asset")
            mpo = fad.get("MediaPlayerOptions") or {}
            tracks = mpo.get("Tracks") or {}
            da_meta = self.data_assets_by_path.get(path)
            da_comic_data = None
            if da_meta:
                da_comic_data = {
                    "asset_name": da_meta.get("asset_name"),
                    "chunk_bytes": da_meta.get("chunk_bytes"),
                    "cooked_class": da_meta.get("cooked_class"),
                    "logical_path": da_meta.get("package_name"),
                    "main_export_public_hash": da_meta.get("main_export_public_hash"),
                    "package_path": da_meta.get("asset_path"),
                    "status": "resolved",
                }
            else:
                da_comic_data = {
                    "asset_name": path.rsplit("/", 1)[-1],
                    "logical_path": path,
                    "package_path": path + ".uasset",
                    "status": "unresolved",
                }
            da_movie = {
                "asset": path,
                "class_name": comic.get("className"),
                "media_source": media_source,
                "tracks": dict(tracks),
                "media_player_options_keys": sorted(mpo.keys()),
            }
            if media_source is None:
                return {
                    "role": role,
                    "logical_path": path,
                    "kind": "video_movie",
                    "status": "unresolved",
                    "confidence": "blocker",
                    "resolution": VIDEO_RESOLUTION_COMIC,
                    "da_comic_movie": da_movie,
                    "da_comic_data_asset": da_comic_data,
                    "blockers": ["DA_ComicMovie %s has no MediaSource.asset" % path],
                }
            return self._video_ref_for_package(
                media_source, role, logical_path=path,
                resolution=VIDEO_RESOLUTION_COMIC,
                da_comic_movie=da_movie,
                da_comic_data_asset=da_comic_data,
            )
        if path in self.video_by_pkg:
            return self._video_ref_for_package(path, role, resolution=VIDEO_RESOLUTION_DIRECT)
        if path.startswith("/Game/Bacchus/Movie/") or path.startswith("/Game/"):
            # Direct movie package path that is absent from the inventory.
            return {
                "role": role,
                "logical_path": path,
                "kind": "video_movie",
                "status": "unresolved",
                "confidence": "blocker",
                "resolution": "video_inventory.movie_package_path",
                "blockers": ["No movie package %s in analysis/video/video_inventory.json" % path],
            }
        return {
            "role": role,
            "logical_path": path,
            "kind": "video_movie",
            "status": "unresolved",
            "confidence": "blocker",
            "resolution": "comic_movies.json DA_ComicMovie lookup",
            "blockers": ["No DA_ComicMovie or movie package for %s" % path],
        }

    def resolve_script_ref(self, logical_path: str, role: str = "Script") -> dict:
        path = _norm_asset_path(logical_path)
        script = self.scripts_by_asset.get(path)
        if not script:
            base = path.rsplit("/", 1)[-1]
            script = self.scripts_by_basename.get(base)
        if not script:
            return {
                "role": role,
                "logical_path": path,
                "kind": "event_script",
                "status": "unresolved",
                "confidence": "blocker",
                "resolution": "story_bundle.assets asset_path/basename",
                "blockers": ["No event script %s in story_bundle.assets" % path],
            }
        return {
            "role": role,
            "logical_path": script["asset_path"],
            "basename": script["basename"],
            "category": script["category"],
            "relative_path": script["relative_path"],
            "script_id": script["script_id"],
            "sha256": script["sha256"],
            "kind": "event_script",
            "status": "resolved",
            "confidence": "confirmed_asset",
            "hash_kind": "uasset_sha256",
            "resolution": "story_bundle.assets asset_path/basename",
            "blockers": [],
        }

    def resolve_sequence_ref(self, logical_path: str, role: str = "Sequence") -> dict:
        path = _norm_asset_path(logical_path)
        pkg = path + ".uasset"
        in_dir_index = pkg in self.directory_index
        data_meta = self.data_assets_by_path.get(path)
        if data_meta:
            return {
                "role": role,
                "logical_path": path,
                "package_path": pkg,
                "kind": "level_sequence",
                "status": "resolved",
                "confidence": "confirmed_asset",
                "sha256": None,
                "chunk_bytes": data_meta.get("chunk_bytes"),
                "resolution": "data_assets.inventory",
                "blockers": [],
            }
        blockers = []
        if in_dir_index:
            blockers.append(SEQUENCE_BLOCKER)
        else:
            blockers.append(
                "LevelSequence package %s is absent from data_assets manifests." % pkg
            )
        return {
            "role": role,
            "logical_path": path,
            "package_path": pkg,
            "kind": "asset_other",
            "status": "path_only_unresolved_hash" if in_dir_index else "unresolved",
            "confidence": "blocker",
            "resolution": (
                "data_assets.directory_index_sorted_paths"
                if in_dir_index else "data_assets manifests"
            ),
            "blockers": blockers,
        }

    # ---------------- catalogs ----------------

    def build_audio_catalog(self) -> dict:
        waves = []
        for a in sorted(
            (x for x in self.audio_assets if x.get("kind") == "sound_wave"),
            key=lambda x: x["path"],
        ):
            rec = self.wave_record(a)
            waves.append({
                "logical_path": rec["logical_path"],
                "asset_name": rec["asset_name"],
                "category": rec["category"],
                "kind": "audio_wave",
                "status": rec["status"],
                "sound_class": rec["sound_class"],
                "uasset_rel": rec["uasset_rel"],
                "uasset_chunk": rec["uasset_chunk"],
                "uasset_offset": rec["uasset_offset"],
                "uasset_length": rec["uasset_length"],
                "uasset_stored_bytes": rec["uasset_stored_bytes"],
                "ubulk": rec["ubulk"],
                "fragment_path": rec["fragment_path"],
                "fragment_source": rec["fragment_source"],
                "pcm_sha256": rec["sha256"],
                "raw_size": rec["raw_size"],
                "format": rec["format"],
                "duration_ms": rec["duration_ms"],
                "sample_rate": rec["sample_rate"],
                "channels": rec["channels"],
                "loop": rec["loop"],
                "wav": rec["wav"],
                "resolution": rec["resolution"],
                "blockers": rec["blockers"],
            })
        sound_cues = [
            self.resolve_audio_sound_cue(sc)
            for sc in sorted(self.sound_cue_by_path.values(), key=lambda sc: sc["path"])
        ]
        voice_effects = []
        for a in self.voice_effect_presets:
            ua = _compact_uasset(a) or {}
            ref_info = self.voice_effect_preset_refs.get(a["name"], {})
            voice_effects.append({
                "logical_path": a["path"],
                "asset_name": a["name"],
                "category": "voiceeffect",
                "kind": "voice_effect_preset",
                "status": "resolved_metadata_only",
                "sha256": None,
                "preset_refs": ref_info.get("preset_refs", []),
                "uasset_rel": a.get("rel"),
                "uasset_chunk": ua.get("chunk"),
                "uasset_offset": ua.get("offset"),
                "uasset_length": ua.get("length"),
                "blockers": [
                    "audio_cues.json records uasset metadata only for voice-effect presets "
                    "(no PCM/WAV and no content sha256); runtime profile->preset binding is unproven."
                ],
            })
        return {
            "schema": "dgps4.av-cue-audio-catalog/1",
            "resolution_chain": AUDIO_RESOLUTION,
            "summary": {
                "sound_waves": len(waves),
                "sound_waves_with_fragment": sum(1 for w in waves if w["fragment_path"]),
                "sound_waves_with_decoded_wav": sum(1 for w in waves if w["wav"]),
                "sound_waves_with_pcm_sha256": sum(1 for w in waves if w["pcm_sha256"]),
                "sound_cues": len(sound_cues),
                "sound_cues_resolved": sum(1 for c in sound_cues if c["status"] == "resolved"),
                "voice_effect_presets": len(voice_effects),
                "sound_classes": len(self.sound_classes),
                "sound_mixes": len(self.sound_mixes),
                "attenuation_assets": len(self.attenuation_assets),
                "source_manifest_counts": {
                    "audio_cues_assets": len(self.audio_assets),
                    "audio_fragment_entries": len(self.fragment_by_path),
                    "extracted_manifest_assets": len(self.audio_extracted.get("assets", [])),
                    "extracted_game_wavs": len(self.extracted_by_source),
                },
            },
            "sound_waves": waves,
            "sound_cues": sound_cues,
            "voice_effect_presets": voice_effects,
            "sound_classes": [self.sound_classes[k] for k in sorted(self.sound_classes)],
            "sound_mixes": [self.sound_mixes[k] for k in sorted(self.sound_mixes)],
            "attenuation_assets": [
                self.attenuation_assets[k] for k in sorted(self.attenuation_assets)
            ],
        }

    def build_video_catalog(self) -> dict:
        movies = []
        for pkg in sorted(self.video_by_pkg):
            rec = self._video_ref_for_package(pkg, "movie_catalog")
            rec.pop("role", None)
            movies.append(rec)
        comic_movies = []
        for path in sorted(self.comic_by_asset):
            ref = self.resolve_video_ref(path, role="Movie")
            comic_movies.append(ref)
        return {
            "schema": "dgps4.av-cue-video-catalog/1",
            "resolution_chain": {
                "comic": VIDEO_RESOLUTION_COMIC,
                "direct": VIDEO_RESOLUTION_DIRECT,
                "uniform720_pack": (
                    "prepared_movies output_relpath 'movies/movie_NN.mp4' -> "
                    "video_fragment_uniform720 source -> path/app0_path "
                    "video/movie_NN.mp4 | /app0/assets/video/movie_NN.mp4"
                ),
            },
            "summary": {
                "movies": len(movies),
                "movies_resolved": sum(1 for m in movies if m["status"] == "resolved"),
                "comic_movie_data_assets": len(comic_movies),
                "comic_movies_resolved": sum(
                    1 for m in comic_movies if m["status"] == "resolved"
                ),
                "uniform720_entries": len(self.video_uniform720.get("entries", [])),
                "prepared_movies": len(self.prepared_movies.get("videos", [])),
            },
            "movies": movies,
            "comic_movies": comic_movies,
        }


# ---------------- extraction ----------------


def _export_command(export: dict) -> str | None:
    cls = export.get("class_name") or ""
    prefix = "BCS_ChobiCommand_"
    if cls.startswith(prefix):
        cmd = cls[len(prefix):]
        if cmd in COMMANDS:
            return cmd
    return None


def _voice_link(text_key: str, text_table: str) -> dict:
    path = "/Game/Bacchus/Audio/Voice/%s" % text_key
    return {
        "confidence": "hypothesis_name_convention",
        "exe_lookup_proven": False,
        "lookup_path": path,
        "method": "text_key_name_convention",
        "note": VOICE_LINK_NOTE,
        "text_key": text_key,
        "text_table": text_table,
    }


def auto_voice_ref(resolver: AssetResolver, text: dict) -> dict | None:
    if not isinstance(text, dict):
        return None
    key = text.get("key")
    table = text.get("table_id")
    if not key:
        return None
    path = "/Game/Bacchus/Audio/Voice/%s" % key
    link = _voice_link(key, table)
    asset = resolver.audio_by_path.get(path)
    if asset and asset.get("kind") == "sound_wave":
        return resolver.resolve_audio_wave(
            path, "voice_auto_text_key",
            confidence="hypothesis_name_convention",
            voice_link=link,
        )
    return {
        "role": "voice_auto_text_key",
        "logical_path": path,
        "kind": "voice_key_candidate",
        "status": "unresolved",
        "confidence": "blocker",
        "resolution": "text_key_name_convention_not_found",
        "voice_link": link,
        "blockers": [AUTO_VOICE_BLOCKER_TEMPLATE.format(key=key, table=table)],
    }


def resolve_event_refs(resolver: AssetResolver, command: str, effective: dict) -> list[dict]:
    refs = []
    if command in ("PlayBGM", "PlaySE"):
        sound = effective.get("Sound")
        if sound:
            refs.append(resolver.resolve_audio_ref(sound, role="Sound"))
    if command in ("PlayMovie", "PreloadMovie"):
        movie = effective.get("Movie")
        if movie:
            refs.append(resolver.resolve_video_ref(movie, role="Movie"))
    if command in ("PlayFullscreenMovie", "PlaySkillMovie"):
        movie = effective.get("Movie")
        if movie:
            refs.append(resolver.resolve_video_ref(movie, role="Movie"))
        if command == "PlaySkillMovie":
            script = effective.get("Script")
            if script:
                refs.append(resolver.resolve_script_ref(script, role="Script"))
    if command == "PlaySequence":
        seq = effective.get("Sequence")
        if seq:
            refs.append(resolver.resolve_sequence_ref(seq, role="Sequence"))
    if command == "SetVoiceEffect":
        profile = effective.get("Profile")
        if profile:
            refs.append(resolver.resolve_voice_effect_ref(profile))
    if command in DIALOGUE_COMMANDS:
        explicit_voice = effective.get("Voice")
        if command in VOICE_SUPPRESSED_COMMANDS:
            # The exe gates the entire voice branch off via +0xc0=1; never
            # resolve/emit voice playback refs for these classes.
            explicit_voice = None
        if explicit_voice:
            refs.append(resolver.resolve_audio_wave(
                explicit_voice, "Voice", confidence="confirmed_asset",
                explicit_voice=True,
            ))
        if command == "Dialogue":
            text = effective.get("Text")
            auto = auto_voice_ref(resolver, text) if text else None
            if auto is not None:
                refs.append(auto)
    return refs


def _ref_counts(refs: list[dict]) -> dict:
    resolved = unresolved = context = 0
    for r in refs:
        st = r.get("status")
        if st == "resolved":
            resolved += 1
        elif st in ("candidates", "context_dependent"):
            context += 1
        else:
            unresolved += 1
    return {
        "total": len(refs),
        "resolved": resolved,
        "unresolved": unresolved,
        "context_dependent": context,
    }


def extract_events(resolver: AssetResolver) -> list[dict]:
    events = []
    for decoded in resolver.event_scripts.get("assets", []):
        asset_path = decoded["asset_path"]
        script = resolver.scripts_by_asset.get(asset_path)
        if not script:
            raise ValueError("script %s absent from story_bundle.assets" % asset_path)
        entry_indices = set(decoded.get("execution_order_export_indices", []))
        for export in decoded.get("exports", []):
            command = _export_command(export)
            if not command:
                continue
            defaults = S.COMMAND_DEFAULTS[command]
            observed = {}
            for prop in export.get("properties", []):
                observed[prop["name"]] = normalize_property_value(prop)
            effective = copy.deepcopy(defaults)
            effective.update(observed)
            defaulted = sorted(k for k in defaults if k not in observed)
            refs = resolve_event_refs(resolver, command, effective)
            sem = S.COMMAND_SEMANTICS[command]
            blockers = []
            for r in refs:
                for b in r.get("blockers", []):
                    if b not in blockers:
                        blockers.append(b)
            event = {
                "node_id": "%s#%d" % (script["script_id"], export["export_index"]),
                "script_id": script["script_id"],
                "script_basename": script["basename"],
                "asset_path": script["asset_path"],
                "relative_path": script["relative_path"],
                "category": script["category"],
                "export_index": export["export_index"],
                "name": export.get("name"),
                "class_name": export.get("class_name"),
                "command": command,
                "action": sem["action"],
                "av_kind": sem["av_kind"],
                "channels": list(sem["channels"]),
                "observed_properties": observed,
                "effective_properties": effective,
                "defaulted_properties": defaulted,
                "asset_refs": refs,
                "ref_counts": _ref_counts(refs),
                "blockers": blockers,
                "handler_confidence": sem["confidence"],
                "exe_handler": {
                    "ctor": sem["ctor"],
                    "execute": sem["execute"],
                    "vtable": sem["vtable"],
                },
                "outer_export_index": export.get("outer_export_index"),
                "top_level_order": export.get("top_level_order"),
                "is_root": export.get("is_root"),
                "execution_entry": export["export_index"] in entry_indices,
            }
            if command in DIALOGUE_COMMANDS:
                event["voice_playback_suppressed"] = command in VOICE_SUPPRESSED_COMMANDS
                event["voice_sync_flag"] = command in VOICE_SYNC_FLAG_COMMANDS
                if command in VOICE_SUPPRESSED_COMMANDS:
                    event["suppressed_properties"] = ["Voice"]
            events.append(event)
    events.sort(key=lambda e: (e["relative_path"], e["export_index"]))
    return events


def build_voice_links(resolver: AssetResolver, events: list[dict]) -> dict:
    by_key = {}
    explicit = {}
    for ev in events:
        cmd = ev["command"]
        if cmd in ("Dialogue", "DialogueNoVoice", "VoiceSyncDialogue"):
            text = ev["effective_properties"].get("Text")
            if isinstance(text, dict) and text.get("key"):
                table = text.get("table_id")
                key = text.get("key")
                kk = (table, key)
                rec = by_key.setdefault(kk, {
                    "table_id": table,
                    "key": key,
                    "commands": set(),
                    "event_count": 0,
                })
                rec["commands"].add(cmd)
                rec["event_count"] += 1
        for ref in ev["asset_refs"]:
            if ref.get("explicit_voice"):
                path = ref.get("logical_path")
                rec = explicit.setdefault(path, {
                    "asset_name": ref.get("asset_name"),
                    "logical_path": path,
                    "sha256": ref.get("sha256"),
                    "wav_path": ref.get("wav_path"),
                    "wav_sha256": ref.get("wav_sha256"),
                    "duration_ms": ref.get("duration_ms"),
                    "fragment_path": ref.get("fragment_path"),
                    "hash_kind": ref.get("hash_kind"),
                    "status": ref.get("status"),
                    "occurrences": [],
                })
                rec["occurrences"].append({
                    "node_id": ev["node_id"],
                    "script_id": ev["script_id"],
                    "script": ev["script_basename"],
                    "command": cmd,
                    "export_index": ev["export_index"],
                    "role": ref.get("role"),
                })

    keys = []
    by_table = defaultdict(lambda: {
        "total_keys": 0,
        "matched_keys": 0,
        "with_pcm_sha256": 0,
        "missing_keys": 0,
        "missing_key_list": [],
    })
    for (table, key) in sorted(by_key, key=lambda x: (str(x[0]), str(x[1]))):
        rec = by_key[(table, key)]
        path = "/Game/Bacchus/Audio/Voice/%s" % key
        asset = resolver.audio_by_path.get(path)
        if asset and asset.get("kind") == "sound_wave":
            w = resolver.wave_record(asset)
            matched = w["status"] == "resolved"
        else:
            w = None
            matched = False
        commands = sorted(rec["commands"])
        entry = {
            "table_id": table,
            "key": key,
            "logical_path": path,
            "voice_status": "resolved" if matched else "unresolved",
            "matched": matched,
            "pcm_sha256": (w or {}).get("sha256") if matched else None,
            "fragment_path": (w or {}).get("fragment_path") if matched else None,
            "wav_path": ((w or {}).get("wav") or {}).get("relpath") if matched else None,
            "wav_sha256": ((w or {}).get("wav") or {}).get("sha256") if matched else None,
            "duration_ms": (w or {}).get("duration_ms") if matched else None,
            "channels": (w or {}).get("channels") if matched else None,
            "commands": commands,
            "event_count": rec["event_count"],
            "auto_voice_playback_active": "Dialogue" in rec["commands"],
            "confidence": "hypothesis_name_convention",
            "exe_lookup_proven": False,
            "blockers": [] if matched else [
                AUTO_VOICE_BLOCKER_TEMPLATE.format(key=key, table=table)
            ],
        }
        keys.append(entry)
        bt = by_table[str(table)]
        bt["total_keys"] += 1
        if matched:
            bt["matched_keys"] += 1
            if entry["pcm_sha256"]:
                bt["with_pcm_sha256"] += 1
        else:
            bt["missing_keys"] += 1
            bt["missing_key_list"].append(key)
    for bt in by_table.values():
        bt["missing_key_list"].sort()

    active_key_count = sum(
        1 for k in keys if k["auto_voice_playback_active"] and k["matched"]
    )
    active_ref_count = sum(
        1 for e in events if e["command"] == "Dialogue" for r in e["asset_refs"]
        if r.get("role") == "voice_auto_text_key" and r.get("status") == "resolved"
    )
    missing_keys = sorted(
        [
            {"table_id": k["table_id"], "key": k["key"],
             "logical_path": k["logical_path"],
             "commands": k["commands"], "event_count": k["event_count"],
             "blockers": k["blockers"]}
            for k in keys if not k["matched"]
        ],
        key=lambda x: (str(x["table_id"]), x["key"]),
    )
    explicit_assets = [explicit[k] for k in sorted(explicit)]
    return {
        "method": "text_key_name_convention",
        "confidence": "hypothesis_name_convention",
        "exe_lookup_proven": False,
        "note": VOICE_LINK_NOTE,
        "summary": {
            "distinct_text_keys": len(keys),
            "distinct_tables": len(by_table),
            "matched_text_keys": sum(1 for k in keys if k["matched"]),
            "matched_with_pcm_sha256": sum(
                1 for k in keys if k["matched"] and k["pcm_sha256"]
            ),
            "missing_text_keys": len(missing_keys),
            "active_dialogue_distinct_keys": sum(
                1 for k in keys if k["auto_voice_playback_active"]
            ),
            "active_dialogue_matched_keys": active_key_count,
            "active_dialogue_resolved_event_refs": active_ref_count,
            "suppressed_command_keys": sum(
                1 for k in keys if not k["auto_voice_playback_active"]
            ),
            "explicit_voice_distinct_assets": len(explicit_assets),
            "explicit_voice_occurrences": sum(
                len(a["occurrences"]) for a in explicit_assets
            ),
        },
        "by_table": {k: by_table[k] for k in sorted(by_table)},
        "missing_keys": missing_keys,
        "keys": keys,
        "explicit_voice_assets": explicit_assets,
    }


def summarize_events(resolver: AssetResolver, events: list[dict]) -> dict:
    by_command = {c: 0 for c in COMMANDS}
    by_kind = Counter()
    by_channel = Counter()
    status_counts = Counter()
    refs_total = 0
    for ev in events:
        by_command[ev["command"]] += 1
        by_kind[ev["av_kind"]] += 1
        for ch in ev["channels"]:
            by_channel[ch] += 1
        for r in ev["asset_refs"]:
            refs_total += 1
            status_counts[r.get("status", "unknown")] += 1
    scripts_with = {}
    for ev in events:
        rec = scripts_with.setdefault(ev["script_id"], {
            "script_id": ev["script_id"],
            "script_basename": ev["script_basename"],
            "asset_path": ev["asset_path"],
            "relative_path": ev["relative_path"],
            "category": ev["category"],
            "sha256": resolver.scripts_by_id[ev["script_id"]]["sha256"],
            "cue_event_count": 0,
            "counts_by_command": Counter(),
            "channels": set(),
            "ref_status_counts": Counter(),
        })
        rec["cue_event_count"] += 1
        rec["counts_by_command"][ev["command"]] += 1
        rec["channels"].update(ev["channels"])
        for r in ev["asset_refs"]:
            rec["ref_status_counts"][r.get("status", "unknown")] += 1
    scripts = []
    for sid in sorted(scripts_with, key=lambda s: (scripts_with[s]["relative_path"], s)):
        rec = scripts_with[sid]
        scripts.append({
            "script_id": rec["script_id"],
            "script_basename": rec["script_basename"],
            "asset_path": rec["asset_path"],
            "relative_path": rec["relative_path"],
            "category": rec["category"],
            "sha256": rec["sha256"],
            "cue_event_count": rec["cue_event_count"],
            "counts_by_command": dict(sorted(rec["counts_by_command"].items())),
            "channels": sorted(rec["channels"]),
            "ref_status_counts": dict(sorted(rec["ref_status_counts"].items())),
        })
    defaulted_props = defaultdict(Counter)
    observed_props = defaultdict(Counter)
    for ev in events:
        for p in ev["defaulted_properties"]:
            defaulted_props[ev["command"]][p] += 1
        for p in ev["observed_properties"]:
            observed_props[ev["command"]][p] += 1
    return {
        "events": len(events),
        "unique_node_ids": len({e["node_id"] for e in events}),
        "scripts_total": len(resolver.event_scripts.get("assets", [])),
        "scripts_with_cue_events": len(scripts),
        "events_by_command": by_command,
        "events_by_av_kind": dict(sorted(by_kind.items())),
        "channel_occurrences": dict(sorted(by_channel.items())),
        "asset_refs_total": refs_total,
        "asset_ref_status_counts": dict(sorted(status_counts.items())),
        "events_with_asset_refs": sum(1 for e in events if e["asset_refs"]),
        "events_without_asset_refs": sum(1 for e in events if not e["asset_refs"]),
        "events_with_unresolved_refs": sum(
            1 for e in events
            if any(r.get("status") != "resolved" for r in e["asset_refs"])
        ),
        "events_with_blockers": sum(1 for e in events if e["blockers"]),
        "scripts": scripts,
        "observed_properties": {
            c: dict(sorted(observed_props[c].items())) for c in COMMANDS
        },
        "defaulted_properties": {
            c: dict(sorted(defaulted_props[c].items())) for c in COMMANDS
        },
    }


def collect_referenced_assets(events: list[dict], scope: str) -> list[dict]:
    """Aggregate unique resolved/unresolved event refs for one kind group."""
    agg = {}
    for ev in events:
        for ref in ev["asset_refs"]:
            kind = ref.get("kind")
            if scope == "audio":
                if kind not in ("audio_wave", "audio_sound_cue"):
                    continue
            elif scope == "video":
                if kind != "video_movie":
                    continue
            elif scope == "other":
                if kind in ("audio_wave", "audio_sound_cue", "video_movie"):
                    continue
            lp = ref.get("logical_path")
            rec = agg.setdefault(lp, {
                "logical_path": lp,
                "asset_name": ref.get("asset_name"),
                "category": ref.get("category"),
                "kind": kind,
                "status": ref.get("status"),
                "confidence": ref.get("confidence"),
                "sha256": ref.get("sha256"),
                "fragment_path": ref.get("fragment_path"),
                "wav_path": ref.get("wav_path"),
                "wav_sha256": ref.get("wav_sha256"),
                "duration_ms": ref.get("duration_ms"),
                "channels": ref.get("channels"),
                "sample_rate": ref.get("sample_rate"),
                "member_sha256s": ref.get("member_sha256s"),
                "movie_package_path": ref.get("movie_package_path"),
                "uniform720_path": (ref.get("uniform720") or {}).get("path"),
                "uniform720_sha256": (ref.get("uniform720") or {}).get("sha256"),
                "occurrence_count": 0,
                "commands": set(),
                "roles": set(),
                "node_ids": [],
                "blockers": ref.get("blockers", []),
            })
            rec["occurrence_count"] += 1
            rec["commands"].add(ev["command"])
            rec["roles"].add(ref.get("role"))
            if len(rec["node_ids"]) < 5:
                rec["node_ids"].append(ev["node_id"])
    out = []
    for lp in sorted(agg, key=lambda x: (str(x))):
        rec = agg[lp]
        rec["commands"] = sorted(rec["commands"])
        rec["roles"] = sorted(r for r in rec["roles"] if r)
        out.append(rec)
    return out


def collect_inputs(include_crosscheck: bool = True) -> list[dict]:
    keys = [
        "exe_verification", "pseudocode", "event_scripts", "story_bundle",
        "classes", "data_assets", "comic_movies", "audio_cues", "audio_fragment",
        "audio_extracted_manifest", "video_inventory", "prepared_movies",
        "video_uniform720",
    ]
    if include_crosscheck:
        keys.insert(2, "p13_crosscheck")
    out = [input_record(INPUT_REL[k]) for k in keys]
    out.sort(key=lambda x: x["path"])
    return out


if __name__ == "__main__":
    # Small diagnostic CLI: print extraction counts.
    r = AssetResolver()
    ev = extract_events(r)
    s = summarize_events(r, ev)
    print("events", s["events"], "scripts_with_cues", s["scripts_with_cue_events"])
    print("by_command", s["events_by_command"])
    print("refs", s["asset_refs_total"], s["asset_ref_status_counts"])
    vl = build_voice_links(r, ev)
    print("voice_summary", vl["summary"])

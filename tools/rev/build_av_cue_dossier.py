#!/usr/bin/env python3
"""Deterministic builder for the p47 original A/V cue function dossier.

Outputs (both LF normalized, sorted keys, no timestamps):
  analysis/rev/av_cue_functions.json   schema dgps4.av-cue-functions/1
  docs/rev/av_cue_dossier.md           human-readable rendered dossier

Inputs are committed derived artifacts and manifests only (never the original
executable or original media):
  analysis/rev/av_cue_exe_verification.json
  analysis/rev/av_cue_pseudocode.json
  analysis/rev/av_cue_p13_crosscheck.json
  event_scripts_decoded / story_bundle / classes / data_assets / comic_movies /
  audio_cues / audio_fragment / extracted_manifest / video_inventory /
  prepared_movies_manifest / video_fragment_uniform720

Usage:
  python tools/rev/build_av_cue_dossier.py
  python tools/rev/build_av_cue_dossier.py --check
  python tools/rev/build_av_cue_dossier.py --json-out X --md-out Y
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import av_cue_extract as E  # noqa: E402
import av_cue_semantics as S  # noqa: E402
import av_cue_vectors as V  # noqa: E402

JSON_REL = "analysis/rev/av_cue_functions.json"
MD_REL = "docs/rev/av_cue_dossier.md"

KIND_ORDER = {
    "audio_wave": 0,
    "audio_sound_cue": 1,
    "video_movie": 2,
    "event_script": 3,
    "voice_effect_preset_candidates": 4,
    "asset_other": 5,
}

# Curated pseudocode excerpts rendered into the markdown dossier. The complete
# text of all 147 unique functions is embedded in av_cue_functions.json
# functions[].pseudocode_text and in analysis/rev/av_cue_pseudocode.json.
EXCERPT_VAS = [
    ("0x144d56750", "skip/fast-forward flag helper read by audio executors"),
    ("0x143c2dd20", "media player IsPlaying predicate"),
    ("0x143c2dd10", "media player IsPaused predicate"),
    ("0x143c2cbd0", "media clock read (100 ns ticks) used by WaitMovieTime"),
    ("0x143c2ef70", "media player Pause implementation called by PauseMovie"),
    ("0x144d7e720", "DialogueNoVoice ctor: calls Dialogue ctor, sets +0xc0=1"),
    ("0x144d8c660", "VoiceSyncDialogue ctor: calls DialogueNoVoice ctor, sets +0xc1=1"),
    ("0x144d64890", "PlayBGM Execute"),
    ("0x144d64e40", "PlaySE Execute"),
    ("0x144d653e0", "SetBGMVolume Execute"),
    ("0x144d812a0", "PlayFullscreenMovie Execute"),
    ("0x144d800b0", "PauseMovie Execute"),
    ("0x144d81860", "PlayMovie Execute"),
    ("0x144d8e9c0", "WaitMovieTime Execute"),
    ("0x144d7c790", "shared Dialogue / DialogueNoVoice / VoiceSyncDialogue Execute"),
    ("0x144d7b470", "shared AcceptDialogue / ChoiceDialogue Execute"),
]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _jcompact(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _va_int(va: str) -> int:
    return int(str(va), 16)


def _va_norm(va: str) -> str:
    return hex(_va_int(va))


def _cell(value) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        s = "true" if value else "false"
    elif isinstance(value, (dict, list)):
        s = _jcompact(value)
    else:
        s = str(value)
    s = s.replace("\\", "\\\\").replace("|", "\\|")
    s = s.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")
    return s


def md_table(headers, rows) -> str:
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        out.append("| " + " | ".join(_cell(x) for x in row) + " |")
    return "\n".join(out) + "\n"


def _compact_event_ref(rf: dict) -> dict:
    out = {
        "role": rf.get("role"),
        "logical_path": rf.get("logical_path"),
        "status": rf.get("status"),
    }
    if rf.get("kind"):
        out["kind"] = rf["kind"]
    if rf.get("confidence") and rf.get("confidence") != "confirmed_asset":
        out["confidence"] = rf["confidence"]
    if rf.get("asset_name"):
        out["asset_name"] = rf["asset_name"]
    if rf.get("hash_kind"):
        out["hash_kind"] = rf["hash_kind"]
    if rf.get("sha256"):
        out["sha256"] = rf["sha256"]
    if rf.get("wav_path"):
        out["wav_path"] = rf["wav_path"]
    if rf.get("wav_sha256"):
        out["wav_sha256"] = rf["wav_sha256"]
    if rf.get("movie_package_path"):
        out["movie_package_path"] = rf["movie_package_path"]
    if rf.get("relative_path"):
        out["relative_path"] = rf["relative_path"]
    u720 = rf.get("uniform720")
    if isinstance(u720, dict):
        out["uniform720_path"] = u720.get("path")
        out["uniform720_sha256"] = u720.get("sha256")
    if rf.get("candidate_count"):
        out["candidate_count"] = rf["candidate_count"]
    if rf.get("candidates"):
        out["candidates"] = [
            {"asset_name": c.get("asset_name"), "logical_path": c.get("logical_path")}
            for c in rf["candidates"]
        ]
    if rf.get("explicit_voice"):
        out["explicit_voice"] = True
    if rf.get("blockers"):
        out["blockers"] = list(rf["blockers"])
    return out


def _compact_event(ev: dict) -> dict:
    out = {
        "node_id": ev["node_id"],
        "script_id": ev["script_id"],
        "export_index": ev["export_index"],
        "command": ev["command"],
        "effective_properties": ev["effective_properties"],
        "defaulted_properties": ev["defaulted_properties"],
        "asset_refs": [_compact_event_ref(rf) for rf in ev["asset_refs"]],
    }
    if ev.get("blockers"):
        out["blockers"] = list(ev["blockers"])
    if "voice_playback_suppressed" in ev:
        out["voice_playback_suppressed"] = ev["voice_playback_suppressed"]
    if "voice_sync_flag" in ev:
        out["voice_sync_flag"] = ev["voice_sync_flag"]
    if ev.get("suppressed_properties"):
        out["suppressed_properties"] = list(ev["suppressed_properties"])
    return out


def build_assets(events: list[dict]) -> list[dict]:
    """Unique logical assets with full first-ref provenance + event aggregates."""
    agg: dict[tuple, dict] = {}
    for ev in events:
        for rf in ev["asset_refs"]:
            key = (rf.get("kind"), rf.get("logical_path"))
            rec = agg.get(key)
            if rec is None:
                rec = {k: v for k, v in rf.items() if k != "voice_link"}
                rec["occurrence_count"] = 0
                rec["commands"] = set()
                rec["roles"] = set()
                rec["node_ids"] = []
                rec["blockers"] = list(rf.get("blockers", []))
                agg[key] = rec
            rec["occurrence_count"] += 1
            rec["commands"].add(ev["command"])
            if rf.get("role"):
                rec["roles"].add(rf["role"])
            if len(rec["node_ids"]) < 5:
                rec["node_ids"].append(ev["node_id"])
            for b in rf.get("blockers", []):
                if b not in rec["blockers"]:
                    rec["blockers"].append(b)
    out = []
    for key in sorted(agg, key=lambda k: (
            KIND_ORDER.get(k[0], 99), str(k[1]))):
        rec = agg[key]
        rec["commands"] = sorted(rec["commands"])
        rec["roles"] = sorted(rec["roles"])
        rec["blockers"] = list(rec.get("blockers", []))
        out.append(rec)
    return out


def _command_stats(events: list[dict]) -> dict:
    stats = {}
    for cmd in S.COMMANDS:
        evs = [e for e in events if e["command"] == cmd]
        status_counts = Counter()
        refs = 0
        for ev in evs:
            for rf in ev["asset_refs"]:
                status_counts[rf.get("status", "unknown")] += 1
                refs += 1
        paths = sorted({rf["logical_path"] for ev in evs
                        for rf in ev["asset_refs"]})
        stats[cmd] = {
            "events": len(evs),
            "scripts": sorted({ev["script_id"] for ev in evs}),
            "asset_refs": refs,
            "ref_status_counts": dict(sorted(status_counts.items())),
            "unique_asset_paths": paths,
        }
    return stats


def _build_commands(sem_stats, pc, verification, fn_labels, summary) -> dict:
    ctor_detail = {d["command"]: d for d in verification["checks"]["constructors"]["detail"]}
    exec_detail = {d["command"]: d for d in verification["checks"]["executor_calls"]["detail"]}
    vt_by_va = defaultdict(list)
    for vt in pc["vtables"]:
        vt_by_va[vt["vtable_va"].lower()].append(vt)
    literal_by_va = {}
    for lit in verification["checks"]["literals"]["detail"]:
        literal_by_va[lit["va"].lower()] = lit
    helper_label = {int(k): v for k, v in S.HELPER_LABELS.items()}

    def label_for(va: str):
        low = va.lower()
        if low in fn_labels:
            return fn_labels[low]
        n = _va_int(va)
        if n in helper_label:
            return helper_label[n]
        if low in literal_by_va:
            return "literal:%s" % literal_by_va[low]["text"]
        return None

    commands = {}
    for cmd in S.COMMANDS:
        sem = S.COMMAND_SEMANTICS[cmd]
        helpers = {}
        for name in sorted(sem["helpers"]):
            va = sem["helpers"][name]
            low = va.lower()
            helpers[name] = {
                "va": va,
                "label": label_for(va),
                "in_pseudocode": low in fn_labels,
            }
        vt_records = vt_by_va.get(sem["vtable"].lower(), [])
        vtable_slots = {}
        vtable_labels = []
        if vt_records:
            vtable_labels = sorted(v["label"] for v in vt_records)
            for slot in sorted(vt_records[0]["slots"],
                               key=lambda s: int(s, 16)):
                target = vt_records[0]["slots"][slot]
                vtable_slots[slot] = {
                    "target": target,
                    "label": fn_labels.get(target.lower()),
                }
        st = sem_stats[cmd]
        rec = dict(sem)
        rec["helpers"] = helpers
        rec["vtable_labels"] = vtable_labels
        rec["vtable_slots"] = vtable_slots
        rec["script_usage"] = {
            "events": st["events"],
            "scripts": st["scripts"],
            "asset_refs": st["asset_refs"],
            "ref_status_counts": st["ref_status_counts"],
            "unique_asset_paths": st["unique_asset_paths"],
            "observed_properties": summary["observed_properties"][cmd],
            "defaulted_properties": summary["defaulted_properties"][cmd],
        }
        rec["ctor_verification"] = ctor_detail.get(cmd)
        rec["executor_verification"] = exec_detail.get(cmd)
        commands[cmd] = rec
    return commands


def _build_functions(pc):
    fn_by_va = {f["entry_va"].lower(): f for f in pc["functions"]}
    fn_labels = {va: f["label"] for va, f in fn_by_va.items()}
    non_pdata = {v.lower(): k for k, v in S.NON_PDATA_FUNCTIONS.items()}
    # vtable slot references per target
    slot_refs = defaultdict(list)
    for vt in pc["vtables"]:
        for slot, target in vt["slots"].items():
            slot_refs[target.lower()].append(
                {"vtable_label": vt["label"], "vtable_va": vt["vtable_va"],
                 "slot": slot})

    functions = []
    for f in sorted(pc["functions"], key=lambda x: _va_int(x["entry_va"])):
        va = f["entry_va"].lower()
        rec = dict(f)
        rec["is_non_pdata_whitelisted"] = va in non_pdata
        if va in non_pdata:
            rec["non_pdata_identity"] = non_pdata[va]
        roles = []
        helper_for = []
        for cmd in S.COMMANDS:
            sem = S.COMMAND_SEMANTICS[cmd]
            if sem["ctor"].lower() == va:
                roles.append({"command": cmd, "role": "ctor"})
            if sem["execute"].lower() == va:
                roles.append({"command": cmd, "role": "execute"})
            for hname, hva in sorted(sem["helpers"].items()):
                if hva.lower() == va:
                    helper_for.append({"command": cmd, "helper": hname})
        rec["command_roles"] = roles
        rec["helper_for"] = helper_for
        rec["vtable_slot_refs"] = slot_refs.get(va, [])
        functions.append(rec)
    return functions, fn_labels


def _build_vtables(pc, fn_labels):
    vtables = []
    for vt in sorted(pc["vtables"], key=lambda v: (v["label"], v["vtable_va"])):
        rec = {
            "label": vt["label"],
            "file": vt["file"],
            "vtable_va": vt["vtable_va"],
            "slots": dict(vt["slots"]),
            "slot_labels": {
                slot: fn_labels.get(target.lower())
                for slot, target in vt["slots"].items()
            },
            "commands": [
                c for c in S.COMMANDS
                if S.COMMAND_SEMANTICS[c]["vtable"].lower() == vt["vtable_va"].lower()
            ],
        }
        vtables.append(rec)
    return vtables


def _build_blockers(summary, voice_links, assets, events) -> list[dict]:
    missing = voice_links["missing_keys"]
    active_missing = sorted(
        m["key"] for m in missing if "Dialogue" in m["commands"])
    suppressed_missing = sorted(
        m["key"] for m in missing if "Dialogue" not in m["commands"])
    voice_eff = [a for a in assets if a.get("kind") == "voice_effect_preset_candidates"]
    seq = [a for a in assets if a.get("kind") == "asset_other"]
    return [
        {
            "id": "BLK-AV-01",
            "topic": "dialogue_auto_voice_lookup",
            "status": "hypothesis_name_convention",
            "affected_commands": ["Dialogue"],
            "detail": (
                "Automatic StringTableEntry key -> /Game/Bacchus/Audio/Voice/<key> "
                "mapping matches %d/%d distinct p47 text keys with PCM SHA-256, "
                "but the exe contains no '/Game/Bacchus/Audio/Voice' literal and the "
                "lookup inside dialogue_exec 0x144d7c790 was not proven "
                "instruction-by-instruction. The confirmed part is the +0xc0 voice "
                "gate (DialogueNoVoice/VoiceSyncDialogue skip the voice branch)."
                % (voice_links["summary"]["matched_text_keys"],
                   voice_links["summary"]["distinct_text_keys"])
            ),
            "next_probe": (
                "Trace the auto-voice branch in dialogue_exec 0x144d7c790 after the "
                "0x144484390 InstancedStruct resolution; locate any StringTable/"
                "package-name -> voice lookup table in the cooked data or dump the "
                "register/string state feeding the voice asset request."
            ),
        },
        {
            "id": "BLK-AV-02",
            "topic": "voice_effect_profile_mapping",
            "status": "blocker",
            "affected_commands": ["SetVoiceEffect"],
            "detail": (
                "dialogue/audio execute 0x144d655b0 resolves Profile FName via "
                "0x142f072e0 and passes it with Fade to 0x144d528c0. Mapping of the "
                "only script profile 'Abyss' to the %d /Game/Bacchus/Audio/"
                "VoiceEffect/SEP_/SMX_VoiceAbyss_* preset assets is name-match "
                "only; audio_cues carries no content hashes for these presets."
                % (len(voice_eff[0].get("candidates", [])) if voice_eff else 0)
            ),
            "next_probe": (
                "Break on 0x144d528c0 / 0x142f072e0 during CS_EVENT_END07_00#17 or "
                "CS_SEARCH_PAINTING_* and record the resolved package path; dump "
                "the 5 VoiceEffect uasset payloads from the original cache."
            ),
        },
        {
            "id": "BLK-AV-03",
            "topic": "play_sequence_level_sequence_missing",
            "status": "blocker",
            "affected_commands": ["PlaySequence"],
            "detail": (
                "CS_SEARCH_STARTFROMLOSE#4 references /Game/Bacchus/Art/LevelSequence/"
                "LS_PukePlayer, which appears only in data_assets."
                "directory_index_sorted_paths (%d matching asset record). It is "
                "absent from data_assets.inventory and committed manifests contain "
                "neither its package hash nor its track/audio bindings."
                % (len(seq))
            ),
            "next_probe": (
                "Search the original cache/IoStore chunks for LS_PukePlayer.uasset; "
                "if present extract the LevelSequence tracks and audio sections and "
                "register its hash in the asset manifests."
            ),
        },
        {
            "id": "BLK-AV-04",
            "topic": "voicesyncdialogue_c1_ui_semantics",
            "status": "blocker",
            "affected_commands": ["VoiceSyncDialogue"],
            "detail": (
                "Confirmed from exe: VoiceSyncDialogue ctor 0x144d8c660 calls "
                "DialogueNoVoice ctor 0x144d7e720 (+0xc0=1 suppresses voice) and "
                "sets +0xc1=1; dialogue_exec 0x144d7c790 copies +0xc1 into the UI "
                "parameter passed to 0x144de2ce0 / 0x144de29b0. The downstream UI "
                "behaviour of +0xc1 is not traced beyond those calls."
            ),
            "next_probe": (
                "Trace FUN_144de29b0 / FUN_144de2ce0 consumers of the +0xc1 flag "
                "and recover how the text reveal is synchronized to a pre-played "
                "voice clip."
            ),
        },
        {
            "id": "BLK-AV-05",
            "topic": "missing_voice_keys",
            "status": "blocker",
            "affected_commands": ["Dialogue", "DialogueNoVoice"],
            "detail": (
                "%d distinct text keys have no /Game/Bacchus/Audio/Voice/<key> "
                "asset: %d active Dialogue keys %s (EVE_END03_020 also has an "
                "explicit resolved TextType_SOUL Voice ref) and %d suppressed "
                "DialogueNoVoice keys %s (voice gate +0xc0=1, no playback expected)."
                % (len(missing), len(active_missing), active_missing,
                   len(suppressed_missing), suppressed_missing)
            ),
            "next_probe": (
                "Inspect DA_LocalizeTextData_Event entries for the 6 active missing "
                "keys for alternate voice asset names; confirm whether the engine "
                "intentionally ships dialogue lines without recorded voice."
            ),
        },
        {
            "id": "BLK-AV-06",
            "topic": "voice_effect_candidate_content_hashes",
            "status": "blocker",
            "affected_commands": ["SetVoiceEffect"],
            "detail": (
                "The 5 VoiceAbyss preset candidates are catalogued by logical path "
                "and uasset chunk/offset/length only; sha256 is null and "
                "preset_refs are empty in audio_cues, so no byte-level identity is "
                "available for them yet."
            ),
            "next_probe": (
                "Extract the 5 SEP_/SMX_VoiceAbyss_* uassets from the original "
                "cache and hash them; tie the hash into the asset catalog after "
                "BLK-AV-02 resolves the profile mapping."
            ),
        },
    ]


def build_document() -> dict:
    verification = E.read_json_rel(E.INPUT_REL["exe_verification"])
    pseudocode = E.read_json_rel(E.INPUT_REL["pseudocode"])
    crosscheck = E.read_json_rel(E.INPUT_REL["p13_crosscheck"])

    resolver = E.AssetResolver()
    events = E.extract_events(resolver)
    summary = E.summarize_events(resolver, events)
    voice_links = E.build_voice_links(resolver, events)
    assets = build_assets(events)
    sem_stats = _command_stats(events)

    functions, fn_labels = _build_functions(pseudocode)
    commands = _build_commands(sem_stats, pseudocode, verification, fn_labels, summary)
    vtables = _build_vtables(pseudocode, fn_labels)
    vectors = V.build_vector_document()

    # Scripts without any p47 cue event.
    with_cues = {s["script_id"] for s in summary["scripts"]}
    scripts_without = []
    for decoded in resolver.event_scripts.get("assets", []):
        script = resolver.scripts_by_asset[decoded["asset_path"]]
        if script["script_id"] in with_cues:
            continue
        scripts_without.append({
            "script_id": script["script_id"],
            "asset_path": script["asset_path"],
            "relative_path": script["relative_path"],
            "category": script["category"],
            "sha256": script["sha256"],
        })
    scripts_without.sort(key=lambda s: (s["relative_path"], s["script_id"]))

    compact_events = [_compact_event(ev) for ev in events]

    asset_kind_counts = Counter(a.get("kind") for a in assets)
    asset_status_counts = Counter(a.get("status") for a in assets)
    asset_conf_counts = Counter(str(a.get("confidence")) for a in assets)
    audio_assets = [a for a in assets if a.get("kind") in ("audio_wave", "audio_sound_cue")]
    video_assets = [a for a in assets if a.get("kind") == "video_movie"]
    other_assets = [a for a in assets if a not in audio_assets and a not in video_assets]

    blockers = _build_blockers(summary, voice_links, assets, events)

    literal_detail = verification["checks"]["literals"]["detail"]
    tooling = {
        "builder": {
            "name": S.GENERATOR,
            "version": S.GENERATOR_VERSION,
            "language": "Python 3 stdlib only",
            "determinism": "json.dumps(sort_keys=True, indent=2), LF, no timestamps",
        },
        "exe_verifier": verification["tool"],
        "verified_with": verification["tooling"],
        "decompiler": pseudocode["tooling"]["decompiler"],
        "address_convention": pseudocode["tooling"]["address_convention"],
    }

    inputs = E.collect_inputs(include_crosscheck=True)

    summary_counts = {
        "commands": len(S.COMMANDS),
        "commands_by_kind": {
            "audio": len(S.AUDIO_COMMANDS),
            "video": len(S.VIDEO_COMMANDS),
            "dialogue": len(S.DIALOGUE_COMMANDS),
        },
        "functions": len(functions),
        "function_categories": dict(sorted(Counter(
            f["category"] for f in functions).items())),
        "vtables": len(vtables),
        "rule_matrix": len(S.RULE_MATRIX),
        "literal_checks": len(literal_detail),
        "ctor_checks": 23,
        "pseudocode_bytes": pseudocode["counts"]["total_pseudocode_bytes"],
        "pseudocode_lines": pseudocode["counts"]["total_pseudocode_lines"],
        "cue_events": summary["events"],
        "unique_node_ids": summary["unique_node_ids"],
        "scripts_total": summary["scripts_total"],
        "scripts_with_cue_events": summary["scripts_with_cue_events"],
        "events_by_command": summary["events_by_command"],
        "events_by_av_kind": summary["events_by_av_kind"],
        "channel_occurrences": summary["channel_occurrences"],
        "asset_refs_total": summary["asset_refs_total"],
        "asset_ref_status_counts": summary["asset_ref_status_counts"],
        "events_with_asset_refs": summary["events_with_asset_refs"],
        "events_without_asset_refs": summary["events_without_asset_refs"],
        "events_with_unresolved_refs": summary["events_with_unresolved_refs"],
        "events_with_blockers": summary["events_with_blockers"],
        "unique_assets_total": len(assets),
        "unique_assets_by_kind": dict(sorted(asset_kind_counts.items())),
        "unique_assets_by_status": dict(sorted(asset_status_counts.items())),
        "unique_assets_by_confidence": dict(sorted(asset_conf_counts.items())),
        "voice": voice_links["summary"],
        "vectors": vectors["counts"],
        "exe_verification": verification["summary"],
        "blockers": len(blockers),
    }

    handoff = {
        "p56_audio": [
            "Use commands.PlayBGM/PlaySE/StopBGM/StopSE/SetBGMVolume/SetChallengeBGMLevel/SetVoiceEffect/ClearVoiceEffect rules and cue_tables.assets for the 726 audio targets.",
            "Skip/fast-forward flag helper 0x144d56750 zeroes PlayBGM fades, forces PlaySE FadeInTime=0 (but dropped simple one-shot SEs stay dropped), and zeroes SetBGMVolume Duration / ClearVoiceEffect Fade.",
            "SoundCues SC_bgm010_Once and SC_bgm210_Once resolve to exact member waves in cue_tables.assets; member PCM and WAV SHA-256 are included.",
        ],
        "p63_video": [
            "Use commands.PlayFullscreenMovie/WaitFullscreenMovie/HideFullscreenMovie/PauseMovie/StopMovie/PreloadMovie/WaitMovieTime/PlayMovie/PlaySkillMovie rules; there is no ResumeMovie class in the shipped exe.",
            "All 20 video_movie assets carry source MP4 SHA-256, prepared movie path and uniform720 path/SHA-256 plus 1280x720 metadata; PlaySkillMovie also carries script CS_Trick_PukeyKiss.",
            "WaitMovieTime syncs to media ticks (0x143c2cbd0 * 1e-7), not wall clock; HideFullscreenMovie leaves the entry active so WaitFullscreenMovie still blocks.",
        ],
        "p64_dialogue": [
            "Use commands.Dialogue/DialogueNoVoice/VoiceSyncDialogue/AcceptDialogue/ChoiceDialogue and cue_tables.voice_links; VoiceSyncDialogue emits text only (+0xc0=1 suppresses voice), correcting p13's 12 auto-voice refs.",
            "684 distinct text keys -> 674 matched Voice WAVs with PCM/WAV SHA-256 (637 active Dialogue keys + 37 voice-suppressed keys); explicit Voice only appears as TextType_SOUL (5 occurrences). Auto text-key lookup remains a labelled name-convention hypothesis (BLK-AV-01).",
            "Wait/abort/timeout rules: MaxWaitSeconds=30.0 default, skip/abort cancel delegates, text speed clamped, and +0xc1 voice-sync UI flag semantics remain BLK-AV-04.",
        ],
        "p13_reconciliation": list(
            crosscheck.get("differences_to_carry_into_dossier", [])),
    }

    doc = {
        "schema": S.SCHEMA,
        "task": S.TASK,
        "generator": S.GENERATOR,
        "generator_version": S.GENERATOR_VERSION,
        "scope": {
            "audio_commands": list(S.AUDIO_COMMANDS),
            "video_commands": list(S.VIDEO_COMMANDS),
            "dialogue_commands": list(S.DIALOGUE_COMMANDS),
            "commands": list(S.COMMANDS),
            "excluded": "all other EventScript commands (p13 owns the wider 42-command cue catalog)",
        },
        "evidence_labels": {
            "confirmed_exe": "control flow/defaults/addresses observed in the original shipping exe and re-verified",
            "confirmed_asset": "asset path/hash observed in committed cooked manifests",
            "hypothesis_name_convention": "plausible naming convention; exe lookup path not instruction-proven",
            "context_dependent": "candidate/selection depends on runtime context",
            "blocker": "missing data or unresolved link; see blockers[]",
        },
        "source_exe": {
            "relative_path": S.EXE_RELATIVE,
            "sha256": S.EXE_SHA256,
            "size_bytes": S.EXE_SIZE_BYTES,
            "image_base": hex(S.IMAGE_BASE),
            "verification": verification["source_exe"],
            "verification_summary": verification["summary"],
            "committed": False,
        },
        "tooling": tooling,
        "inputs": inputs,
        "summary": summary_counts,
        "commands": commands,
        "rule_matrix": [dict(r) for r in S.RULE_MATRIX],
        "literal_checks": literal_detail,
        "non_pdata_functions": dict(sorted(S.NON_PDATA_FUNCTIONS.items())),
        "helper_labels": [
            {"va": hex(va), "label": label}
            for va, label in sorted(S.HELPER_LABELS.items())
        ],
        "vtables": vtables,
        "functions": functions,
        "cue_tables": {
            "note": (
                "Events are the 1328 p47-scope AV command exports decoded from "
                "analysis/gameplay/event_scripts_decoded.json. effective_properties "
                "= command constructor defaults overlaid with serialized export "
                "properties; defaulted_properties lists keys filled from ctor "
                "defaults. asset_refs are compact references into assets[] keyed by "
                "logical_path; assets[] carries the full first-ref provenance and "
                "converted WAV/MP4 paths + SHA-256. Dialogue auto-voice refs carry "
                "confidence=hypothesis_name_convention (see voice_links.note)."
            ),
            "scripts": summary["scripts"],
            "scripts_without_cue_events": scripts_without,
            "events": compact_events,
            "assets": assets,
            "asset_scopes": {
                "audio": len(audio_assets),
                "video": len(video_assets),
                "other": len(other_assets),
            },
            "voice_links": voice_links,
        },
        "p13_crosscheck": crosscheck,
        "vectors": vectors,
        "blockers": blockers,
        "handoff": handoff,
        "reproduction": {
            "build": "python tools/rev/build_av_cue_dossier.py",
            "check": "python tools/rev/build_av_cue_dossier.py --check",
            "exe_verify": (
                "python tools/rev/verify_av_cue_exe.py "
                "--exe C:\\dgps4-cache\\original\\" + S.EXE_RELATIVE.replace("/", "\\") +
                " --out analysis/rev/av_cue_exe_verification.json"
            ),
            "vectors": "python tools/rev/av_cue_vectors.py --out <vectors.json>",
            "p13_crosscheck": (
                "python tools/rev/crosscheck_p13.py "
                "--p13 <checkout>/analysis/gameplay/av_cues_recovered.json "
                "--out analysis/rev/av_cue_p13_crosscheck.json"
            ),
            "tests": "python -X utf8 -m unittest tests.rev.test_av_cue_dossier -v",
        },
    }
    return doc


# ---------------------------------------------------------------------------
# Markdown rendering
# ---------------------------------------------------------------------------

def _fmt_props(props: dict) -> str:
    return _jcompact(props)


def _ref_target_text(rf: dict) -> str:
    lp = rf.get("logical_path")
    status = rf.get("status")
    parts = []
    if rf.get("wav_path"):
        parts.append("WAV=" + str(rf["wav_path"]))
    if rf.get("movie_package_path"):
        parts.append("pkg=" + str(rf["movie_package_path"]))
    if rf.get("uniform720_path"):
        parts.append("u720=" + str(rf["uniform720_path"]))
    if rf.get("relative_path") and not rf.get("movie_package_path"):
        parts.append("rel=" + str(rf["relative_path"]))
    if rf.get("candidates"):
        parts.append("candidates=" + ",".join(
            str(c.get("asset_name")) for c in rf["candidates"]))
    if rf.get("sha256"):
        parts.append("sha256=" + str(rf["sha256"])[:16] + "…")
    if rf.get("confidence") and rf.get("confidence") != "confirmed_asset":
        parts.append("conf=" + str(rf["confidence"]))
    if rf.get("blockers"):
        parts.append("blockers=" + str(len(rf["blockers"])))
    s = "%s -> %s [%s]" % (
        lp, "; ".join(parts) if parts else "(no target)", status)
    if rf.get("voice_link") and isinstance(rf["voice_link"], dict):
        vl = rf["voice_link"]
        s += " text=%s.%s" % (vl.get("text_table"), vl.get("text_key"))
    if rf.get("role"):
        s = "[%s] %s" % (rf["role"], s)
    return s


def render_markdown(doc: dict, json_bytes: bytes) -> str:
    summary = doc["summary"]
    commands = doc["commands"]
    cue = doc["cue_tables"]
    cross = doc["p13_crosscheck"]
    vectors = doc["vectors"]
    verification = doc["source_exe"]
    fn_by_va = {f["entry_va"].lower(): f for f in doc["functions"]}
    fn_label = {va: f["label"] for va, f in fn_by_va.items()}
    vt_by_label = {v["label"]: v for v in doc["vtables"]}
    L = []
    add = L.append

    add("# p47 — Original A/V cue dispatch and playback function dossier")
    add("")
    add("Task **p47** (OWNER agent-36, branch `agent-36/p47`). Recovered from the "
        "original Windows UE 5.8 shipping executable and committed cooked "
        "manifests; no original binaries or media are committed and no "
        "clean-room code or iOS-port artifact was used.")
    add("")
    add("- Canonical machine-readable artifact: `analysis/rev/av_cue_functions.json` "
        "(schema `%s`, %d bytes, SHA-256 `%s`)." % (
            doc["schema"], len(json_bytes), _sha256_bytes(json_bytes)))
    add("- This dossier is rendered deterministically by `%s` v%s; "
        "`--check` verifies both outputs byte-for-byte." % (
            doc["generator"], doc["generator_version"]))
    add("- Scope: **%d commands** — %d audio, %d video, %d dialogue — with "
        "addresses, ctor/vtable evidence, pseudocode, skip/pause/loop/sync rules, "
        "%d cue events mapped to real converted assets, %d deterministic vectors." % (
            summary["commands"], summary["commands_by_kind"]["audio"],
            summary["commands_by_kind"]["video"],
            summary["commands_by_kind"]["dialogue"], summary["cue_events"],
            summary["vectors"]["vectors"]))
    add("")
    add("## 1. Source identity, tooling and inputs")
    add("")
    add("### Original executable (never committed)")
    add("")
    add(md_table(["Field", "Value"], [
        ["Relative path", verification["relative_path"]],
        ["Size (bytes)", verification["size_bytes"]],
        ["SHA-256", verification["sha256"]],
        ["Image base", verification["image_base"]],
        ["Identity check ok", verification["verification"]["identity_ok"]],
        ["Independent verifier", "tools/rev/verify_av_cue_exe.py v%s (python %s, pefile %s, capstone %s)" % (
            doc["tooling"]["exe_verifier"]["version"],
            doc["tooling"]["verified_with"].get("python"),
            doc["tooling"]["verified_with"].get("pefile"),
            doc["tooling"]["verified_with"].get("capstone"))],
        ["Verification result", "%d/%d checks passed, %d failed" % (
            verification["verification_summary"]["passed_checks"],
            verification["verification_summary"]["total_checks"],
            verification["verification_summary"]["failed_checks"])],
    ]))
    add("### Tooling")
    add("")
    add(md_table(["Component", "Version / description"], [
        ["Decompiler", doc["tooling"]["decompiler"]],
        ["Address convention", doc["tooling"]["address_convention"]],
        ["Exe verifier", "%s v%s (python %s, pefile %s, capstone %s)" % (
            doc["tooling"]["exe_verifier"]["name"],
            doc["tooling"]["exe_verifier"]["version"],
            doc["tooling"]["verified_with"].get("python"),
            doc["tooling"]["verified_with"].get("pefile"),
            doc["tooling"]["verified_with"].get("capstone"))],
        ["Dossier builder", "%s v%s (%s; %s)" % (
            doc["tooling"]["builder"]["name"],
            doc["tooling"]["builder"]["version"],
            doc["tooling"]["builder"]["language"],
            doc["tooling"]["builder"]["determinism"])],
    ]))
    add("### Inputs (committed derived artifacts and manifests)")
    add("")
    add(md_table(["Path", "Bytes", "SHA-256"], [
        [i["path"], i["bytes"], i["sha256"]] for i in doc["inputs"]]))
    add("## 2. Evidence labels")
    add("")
    add(md_table(["Label", "Meaning"], [
        [k, v] for k, v in doc["evidence_labels"].items()]))
    add("## 3. Headline counts")
    add("")
    add(md_table(["Metric", "Value"], [
        ["Commands", "%d (audio %d, video %d, dialogue %d)" % (
            summary["commands"], summary["commands_by_kind"]["audio"],
            summary["commands_by_kind"]["video"],
            summary["commands_by_kind"]["dialogue"])],
        ["Unique decompiled functions", "%d across %d vtables; %d lines / %d bytes" % (
            summary["functions"], summary["vtables"],
            summary["pseudocode_lines"], summary["pseudocode_bytes"])],
        ["Function categories", summary["function_categories"]],
        ["Rule matrix entries", summary["rule_matrix"]],
        ["Literal checks passed", "%d/%d" % (
            sum(1 for x in doc["literal_checks"] if x.get("ok")),
            len(doc["literal_checks"]))],
        ["Cue events", "%d cue events (%d unique node ids) in %d scripts; %d scripts have no p47 cue events" % (
            summary["cue_events"], summary["unique_node_ids"],
            summary["scripts_with_cue_events"],
            summary["scripts_total"] - summary["scripts_with_cue_events"])],
        ["Events by A/V kind", summary["events_by_av_kind"]],
        ["Channel occurrences", summary["channel_occurrences"]],
        ["Asset refs", "%d (%s)" % (
            summary["asset_refs_total"], summary["asset_ref_status_counts"])],
        ["Events with / without asset refs", "%d / %d" % (
            summary["events_with_asset_refs"], summary["events_without_asset_refs"])],
        ["Events with unresolved refs / blockers", "%d / %d" % (
            summary["events_with_unresolved_refs"], summary["events_with_blockers"])],
        ["Unique assets", "%d (audio %d, video %d, other %d)" % (
            summary["unique_assets_total"],
            summary["unique_assets_by_kind"].get("audio_wave", 0) +
            summary["unique_assets_by_kind"].get("audio_sound_cue", 0),
            summary["unique_assets_by_kind"].get("video_movie", 0),
            summary["unique_assets_total"] -
            summary["unique_assets_by_kind"].get("audio_wave", 0) -
            summary["unique_assets_by_kind"].get("audio_sound_cue", 0) -
            summary["unique_assets_by_kind"].get("video_movie", 0))],
        ["Unique assets by kind", summary["unique_assets_by_kind"]],
        ["Unique assets by status", summary["unique_assets_by_status"]],
        ["Unique assets by confidence", summary["unique_assets_by_confidence"]],
        ["Dialogue voice links", summary["voice"]],
        ["Deterministic vectors", "%d covering %d/%d commands" % (
            summary["vectors"]["vectors"], summary["vectors"]["commands_covered"],
            summary["commands"])],
        ["Exe verification", "%d/%d checks passed" % (
            summary["exe_verification"]["passed_checks"],
            summary["exe_verification"]["total_checks"])],
        ["Documented blockers", summary["blockers"]],
    ]))
    add("## 4. Command index")
    add("")
    add(md_table(
        ["Command", "Kind", "Action", "Channels", "Confidence", "Ctor",
         "Execute", "Vtable", "Events", "Scripts", "Unique assets"],
        [[c, commands[c]["av_kind"], commands[c]["action"],
          commands[c]["channels"], commands[c]["confidence"],
          commands[c]["ctor"], commands[c]["execute"],
          commands[c]["vtable"], commands[c]["script_usage"]["events"],
          len(commands[c]["script_usage"]["scripts"]),
          len(commands[c]["script_usage"]["unique_asset_paths"])]
         for c in doc["scope"]["commands"]]))
    add("## 5. Command functions in detail")
    add("")
    group_titles = [
        ("audio", "Audio commands (8)", doc["scope"]["audio_commands"]),
        ("video", "Video commands (10)", doc["scope"]["video_commands"]),
        ("dialogue", "Dialogue commands (5)", doc["scope"]["dialogue_commands"]),
    ]
    for kind, title, cmds in group_titles:
        add("### 5.%d %s" % (["audio", "video", "dialogue"].index(kind) + 1, title))
        add("")
        for cmd in cmds:
            c = commands[cmd]
            add("#### %s" % cmd)
            add("")
            add("- **Kind/action/channels:** `%s` / `%s` / %s" % (
                c["av_kind"], c["action"], ", ".join("`%s`" % x for x in c["channels"])))
            add("- **Confidence:** `%s`" % c["confidence"])
            add("- **Addresses:** ctor `%s`, execute `%s`, vtable `%s` (%s)" % (
                c["ctor"], c["execute"], c["vtable"],
                ", ".join(c["vtable_labels"]) or "not in vtable table"))
            add("- **Script usage:** %d events in %d scripts; %d asset refs %s; "
                "%d unique assets" % (
                    c["script_usage"]["events"], len(c["script_usage"]["scripts"]),
                    c["script_usage"]["asset_refs"],
                    c["script_usage"]["ref_status_counts"],
                    len(c["script_usage"]["unique_asset_paths"])))
            add("")
            add("**Constructor defaults**")
            add("")
            add(md_table(["Property", "Default"], [
                [k, c["defaults"][k]] for k in sorted(c["defaults"])]))
            if c["property_offsets"]:
                add("**Property offsets**")
                add("")
                add(md_table(["Property", "Offset / layout"], [
                    [k, c["property_offsets"][k]]
                    for k in sorted(c["property_offsets"])]))
            if c["vtable_slots"]:
                add("**Vtable slots**")
                add("")
                add(md_table(["Slot", "Target VA", "Target label"], [
                    [slot, c["vtable_slots"][slot]["target"],
                     c["vtable_slots"][slot]["label"]]
                    for slot in sorted(c["vtable_slots"], key=lambda s: int(s, 16))]))
            if c["helpers"]:
                add("**Helpers and referenced addresses**")
                add("")
                add(md_table(["Helper name", "VA", "Resolved label", "In pseudocode"], [
                    [name, c["helpers"][name]["va"],
                     c["helpers"][name]["label"],
                     c["helpers"][name]["in_pseudocode"]]
                    for name in sorted(c["helpers"])]))
            add("**Recovered rules**")
            add("")
            for i, rule in enumerate(c["rules"], 1):
                add("%d. %s" % (i, rule))
            add("")
            add("**Exe evidence**")
            add("")
            for ev in c["evidence"]:
                add("- %s" % ev)
            add("")
            if c.get("blockers"):
                add("**Command blockers**")
                add("")
                for b in c["blockers"]:
                    add("- %s" % b)
                add("")
            cv = c.get("ctor_verification")
            if cv:
                add("**Constructor verification:** ctor `%s`, %d instructions, "
                    "direct calls %s, vtable store ok=%s, store checks=%s" % (
                        cv["ctor_va"], cv["instruction_count"],
                        cv.get("direct_calls", []), cv["vtable_stored_ok"],
                        [(s["width"], s["offset"], s["value"], s["ok"])
                         for s in cv.get("store_checks", [])]))
            evv = c.get("executor_verification")
            if evv:
                add("**Execute verification:** execute `%s`, ok=%s, %d direct calls, "
                    "required calls %s, missing %s" % (
                        evv["execute_va"], evv["ok"], evv["direct_call_count"],
                        evv["required_calls"], evv["missing"]))
            add("")
            add("**Script usage details**")
            add("")
            add("- Scripts: %s" % ", ".join(
                "`%s`" % s for s in c["script_usage"]["scripts"]))
            add("- Effective observed property counts: %s" % _jcompact(
                c["script_usage"]["observed_properties"]))
            add("- Properties supplied only by constructor defaults: %s" % _jcompact(
                c["script_usage"]["defaulted_properties"]))
            add("")
    add("## 6. Skip / pause / loop / sync / transition rule matrix")
    add("")
    add(md_table(
        ["Rule id", "Topic", "Status", "Commands", "Summary"],
        [[r["rule_id"], r["topic"], r["status"], ", ".join(r["commands"]),
          r["summary"]] for r in doc["rule_matrix"]]))
    add("**Rule evidence**")
    add("")
    for r in doc["rule_matrix"]:
        add("- `%s` (%s): %s" % (
            r["rule_id"], ", ".join(r["evidence"]), r["status"]))
    add("")
    add("## 7. Vtables (24 records)")
    add("")
    add(md_table(
        ["Label", "Vtable VA", "Commands", "0x2a0", "0x2a8", "0x2b0",
         "0x2b8", "0x2c0", "0x2c8"],
        [[v["label"], v["vtable_va"], ", ".join(v["commands"]) or "—"] +
         ["%s (%s)" % (v["slots"].get(slot, "—"),
                       v["slot_labels"].get(slot) or "unknown")
          for slot in ["0x2a0", "0x2a8", "0x2b0", "0x2b8", "0x2c0", "0x2c8"]]
         for v in doc["vtables"]]))
    add("All 24 vtable records (144 slot entries) passed independent exe "
        "verification in `av_cue_exe_verification.json`. `dialogue_ctor` and "
        "`dialoguenovoice_ctor` share vtable VA `0x147860f98`; `cmd_base_ctor` "
        "is the shared command base vtable.")
    add("")
    add("## 8. Literal checks")
    add("")
    add(md_table(["VA", "Encoding", "Text", "Byte length", "OK"], [
        [x["va"], x["encoding"], x["text"], x["byte_length"], x["ok"]]
        for x in doc["literal_checks"]]))
    add("## 9. Function index (147 unique entry addresses) and pseudocode")
    add("")
    add("Deduplicated index of the 147 unique function entry virtual addresses "
        "decompiled with Ghidra (157 source files / 148 labels collapsed by "
        "entry VA). Full pseudocode text for every function is embedded in "
        "`analysis/rev/av_cue_functions.json` `functions[].pseudocode_text` and "
        "in `analysis/rev/av_cue_pseudocode.json`.")
    add("")
    role_text = {}
    for f in doc["functions"]:
        parts = []
        for r in f["command_roles"]:
            parts.append("%s:%s" % (r["command"], r["role"]))
        for r in f["helper_for"]:
            parts.append("%s:helper(%s)" % (r["command"], r["helper"]))
        for r in f["vtable_slot_refs"]:
            parts.append("%s:%s" % (r["vtable_label"], r["slot"]))
        role_text[f["entry_va"].lower()] = ", ".join(parts) if parts else "—"
    add(md_table(
        ["Entry VA", "Label", "Category", "Lines", "Bytes", "Pseudocode SHA-256",
         "Non-.pdata", "Command roles / helper / vtable refs"],
        [[f["entry_va"], f["label"], f["category"], f["pseudocode_lines"],
          f["pseudocode_bytes"], f["pseudocode_sha256"],
          f.get("is_non_pdata_whitelisted", False),
          role_text[f["entry_va"].lower()]]
         for f in doc["functions"]]))
    add("### Selected pseudocode evidence excerpts")
    add("")
    add("The full 147-function corpus is preserved in JSON. The following "
        "excerpts show the core skip, media clock/pause, dialogue gate and "
        "representative command Execute functions; addresses in comments are "
        "entry VAs.")
    add("")
    for va, why in EXCERPT_VAS:
        f = fn_by_va.get(va.lower())
        if not f:
            continue
        add("#### `%s` — %s (%s, %d lines, SHA-256 `%s`)" % (
            va, f["label"], why, f["pseudocode_lines"],
            f["pseudocode_sha256"]))
        add("")
        add("```c")
        add(f["pseudocode_text"].rstrip("\n"))
        add("```")
        add("")
    add("## 10. Cue tables — events mapped to real assets")
    add("")
    add(cue["note"])
    add("")
    add("### 10.1 Events per command")
    add("")
    add(md_table(
        ["Command", "Kind", "Events", "Scripts", "Asset refs", "Ref statuses"],
        [[cmd, commands[cmd]["av_kind"],
          commands[cmd]["script_usage"]["events"],
          len(commands[cmd]["script_usage"]["scripts"]),
          commands[cmd]["script_usage"]["asset_refs"],
          commands[cmd]["script_usage"]["ref_status_counts"]]
         for cmd in doc["scope"]["commands"]]))
    add("### 10.2 Scripts with cue events (%d)" % len(cue["scripts"]))
    add("")
    add(md_table(
        ["Script id", "Relative path", "Category", "Events", "Commands",
         "Channels", "Ref statuses"],
        [[s["script_id"], s["relative_path"], s["category"],
          s["cue_event_count"], s["counts_by_command"], s["channels"],
          s["ref_status_counts"]] for s in cue["scripts"]]))
    add("### 10.3 Scripts without p47 cue events (%d)" % len(
        cue["scripts_without_cue_events"]))
    add("")
    add(md_table(
        ["Script id", "Relative path", "Category", "SHA-256"],
        [[s["script_id"], s["relative_path"], s["category"], s["sha256"]]
         for s in cue["scripts_without_cue_events"]]))
    add("### 10.4 Full event cue table (%d events)" % len(cue["events"]))
    add("")
    add("Events are grouped by command in p47 command order, then by script "
        "relative path / export order as extracted. Effective properties are "
        "compact sorted JSON; refs show role, logical path, converted target "
        "and status. Full SHA-256 values are in §10.5.")
    add("")
    script_rel = {s["script_id"]: s["relative_path"] for s in cue["scripts"]}
    by_cmd_events = defaultdict(list)
    for ev in cue["events"]:
        by_cmd_events[ev["command"]].append(ev)
    for cmd in doc["scope"]["commands"]:
        evs = by_cmd_events.get(cmd, [])
        if not evs:
            continue
        evs = sorted(evs, key=lambda e: (
            script_rel.get(e["script_id"], e["script_id"]), e["export_index"]))
        add("#### %s (%d events)" % (cmd, len(evs)))
        add("")
        rows = []
        for ev in evs:
            flags = []
            if ev.get("voice_playback_suppressed"):
                flags.append("voice_suppressed")
            if ev.get("voice_sync_flag"):
                flags.append("voice_sync_flag")
            if ev.get("suppressed_properties"):
                flags.append("suppressed=" + ",".join(ev["suppressed_properties"]))
            rows.append([
                ev["node_id"], script_rel.get(ev["script_id"], ev["script_id"]),
                ev["command"], _jcompact(ev["effective_properties"]),
                "; ".join(_ref_target_text(rf) for rf in ev["asset_refs"]) or "—",
                ", ".join(flags) or "—",
                "; ".join(ev.get("blockers", [])) or "—",
            ])
        add(md_table(["Node id", "Script", "Command", "Effective properties",
                      "Asset refs", "Flags", "Blockers"], rows))
    add("### 10.5 Asset tables")
    add("")
    add("#### 10.5.1 Audio assets (%d unique: waves + SoundCues)" % len(
        [a for a in cue["assets"]
         if a["kind"] in ("audio_wave", "audio_sound_cue")]))
    add("")
    audio_rows = []
    for a in cue["assets"]:
        if a["kind"] not in ("audio_wave", "audio_sound_cue"):
            continue
        member_hashes = a.get("member_sha256s")
        members = a.get("members")
        sample_fmt = None
        if a.get("sample_rate") is not None:
            sample_fmt = "%s Hz / %s ch / %s" % (
                a.get("sample_rate"), a.get("channels"), a.get("format"))
        elif a["kind"] == "audio_sound_cue":
            sample_fmt = "SoundCue (see member paths)"
        row = [
            a["logical_path"], a["kind"], a.get("status"), a.get("confidence"),
            a.get("wav_path") or a.get("fragment_path"),
            a.get("sha256"), a.get("wav_sha256"), a.get("duration_ms"),
            sample_fmt,
            a.get("loop"), a.get("sound_class"),
            ", ".join(a.get("commands", [])), a.get("occurrence_count"),
            "; ".join(a.get("blockers", [])) or "—",
        ]
        if a["kind"] == "audio_sound_cue":
            mem = []
            for m in members or []:
                mem.append("%s -> %s (pcm %s, wav %s)" % (
                    m.get("logical_path"), m.get("wav_path"),
                    m.get("sha256"), m.get("wav_sha256")))
            row[5] = "; ".join(member_hashes or []) or a.get("sha256")
            row[6] = "members: " + " | ".join(mem)
            if a.get("selection"):
                row[13] = ("selection=%s; " % _jcompact(a["selection"])) + row[13]
        audio_rows.append(row)
    add(md_table(
        ["Logical path", "Kind", "Status", "Confidence", "Converted path",
         "PCM SHA-256", "WAV SHA-256", "Duration ms", "PCM format", "Loop",
         "Sound class", "Commands", "Occurrences", "Blockers / notes"],
        audio_rows))
    add("#### 10.5.2 Video assets (%d unique movies)" % len(
        [a for a in cue["assets"] if a["kind"] == "video_movie"]))
    add("")
    video_rows = []
    for a in cue["assets"]:
        if a["kind"] != "video_movie":
            continue
        u720 = a.get("uniform720") or {}
        meta = u720.get("meta") or {}
        video_rows.append([
            a["logical_path"], a.get("asset_name"), a.get("status"),
            a.get("movie_package_path"), a.get("relative_path"),
            a.get("sha256"), u720.get("path"), u720.get("sha256"),
            "%sx%s %s %sms fps=%s audio=%s/%s" % (
                meta.get("width"), meta.get("height"), meta.get("video_codec"),
                meta.get("duration_ms"), meta.get("fps"),
                meta.get("has_audio"), meta.get("audio_codec")),
            ", ".join(a.get("commands", [])), a.get("occurrence_count"),
            "; ".join(a.get("blockers", [])) or "—",
        ])
    add(md_table(
        ["Logical path", "Movie", "Status", "Movie package", "Source relative",
         "Source MP4 SHA-256", "Uniform720 path", "Uniform720 SHA-256", "Meta",
         "Commands", "Occurrences", "Blockers"],
        video_rows))
    add("#### 10.5.3 Other assets (%d unique)" % len(
        [a for a in cue["assets"]
         if a["kind"] not in ("audio_wave", "audio_sound_cue", "video_movie")]))
    add("")
    other_rows = []
    for a in cue["assets"]:
        if a["kind"] in ("audio_wave", "audio_sound_cue", "video_movie"):
            continue
        extra = {}
        if a.get("role"):
            extra["role"] = a["role"]
        if a.get("resolution"):
            extra["resolution"] = a["resolution"]
        if a.get("candidate_count"):
            extra["candidate_count"] = a["candidate_count"]
        if a.get("candidates"):
            extra["candidates"] = [
                "%s [%s byte uasset chunk %s offset %s]" % (
                    c.get("asset_name"), c.get("uasset_length"),
                    c.get("uasset_chunk"), c.get("uasset_offset"))
                for c in a["candidates"]]
        for k in ("preset_refs", "uasset_rel", "uasset_chunk",
                  "uasset_length", "uasset_offset", "package_path",
                  "script_id", "relative_path"):
            if a.get(k) not in (None, [], {}):
                extra[k] = a[k]
        other_rows.append([
            a["logical_path"], a["kind"], a.get("status"), a.get("confidence"),
            a.get("sha256"), extra, ", ".join(a.get("commands", [])),
            a.get("occurrence_count"), "; ".join(a.get("blockers", [])) or "—",
        ])
    add(md_table(
        ["Logical path", "Kind", "Status", "Confidence", "SHA-256", "Provenance",
         "Commands", "Occurrences", "Blockers"], other_rows))
    add("#### 10.5.4 Non-resolved asset records")
    add("")
    add(md_table(
        ["Logical path", "Kind", "Status", "Commands", "Blockers"],
        [[a["logical_path"], a["kind"], a["status"],
          ", ".join(a.get("commands", [])),
          "; ".join(a.get("blockers", [])) or "—"]
         for a in cue["assets"] if a.get("status") != "resolved"]))
    add("## 11. Dialogue voice links")
    add("")
    vl = cue["voice_links"]
    add("**Method:** `%s`; **confidence:** `%s`; **exe lookup proven:** `%s`." % (
        vl["method"], vl["confidence"], vl["exe_lookup_proven"]))
    add("")
    add(vl["note"])
    add("")
    add(md_table(["Voice metric", "Value"], [
        [k, v] for k, v in vl["summary"].items()]))
    add("### 11.1 By text table")
    add("")
    add(md_table(
        ["Table", "Total keys", "Matched", "With PCM SHA-256", "Missing",
         "Missing keys"],
        [[t, v["total_keys"], v["matched_keys"], v["with_pcm_sha256"],
          v["missing_keys"], ", ".join(v["missing_key_list"]) or "—"]
         for t, v in vl["by_table"].items()]))
    add("### 11.2 Missing voice keys (%d)" % len(vl["missing_keys"]))
    add("")
    add(md_table(
        ["Table", "Key", "Logical path", "Commands", "Events", "Blockers"],
        [[m["table_id"], m["key"], m["logical_path"], ", ".join(m["commands"]),
          m["event_count"], "; ".join(m["blockers"])]
         for m in vl["missing_keys"]]))
    add("### 11.3 Explicit Voice assets (%d asset, %d occurrences)" % (
        vl["summary"]["explicit_voice_distinct_assets"],
        vl["summary"]["explicit_voice_occurrences"]))
    add("")
    add(md_table(
        ["Asset", "Logical path", "WAV", "PCM SHA-256", "WAV SHA-256",
         "Duration ms", "Occurrences"],
        [[a["asset_name"], a["logical_path"], a["wav_path"], a["sha256"],
          a["wav_sha256"], a["duration_ms"],
          "; ".join("%s [%s]" % (o["node_id"], o["command"])
                    for o in a["occurrences"])]
         for a in vl["explicit_voice_assets"]]))
    add("### 11.4 Full text-key -> Voice map (%d keys)" % len(vl["keys"]))
    add("")
    add(md_table(
        ["Table", "Key", "Voice status", "WAV", "PCM SHA-256", "WAV SHA-256",
         "Duration ms", "Commands", "Events", "Auto active", "Confidence"],
        [[k["table_id"], k["key"], k["voice_status"], k["wav_path"] or "—",
          k["pcm_sha256"] or "—", k["wav_sha256"] or "—",
          k["duration_ms"] or "—", ", ".join(k["commands"]), k["event_count"],
          k["auto_voice_playback_active"], k["confidence"]]
         for k in vl["keys"]]))
    add("## 12. Cross-check with p13")
    add("")
    add("p47 cross-checks its 23-command extraction against the p13 cue owner "
        "deliverable (`analysis/gameplay/av_cues_recovered.json`, %d bytes, "
        "SHA-256 `%s`)." % (
            cross["peer_input"]["bytes"], cross["peer_input"]["sha256"]))
    add("")
    cs = cross["summary"]
    add(md_table(["Cross-check metric", "Value"], [
        ["All 23 command counts match", cs["all_23_command_counts_match"]],
        ["Event intersection", cs["intersection"]],
        ["p47-only / p13-only in scope", "%s / %s" % (
            cs.get("own_only"), cs.get("p13_only_in_scope"))],
        ["Own refs total", cs["own_asset_refs_total"]],
        ["Own ref status counts", cs["own_ref_status_counts"]],
        ["Event asset-ref differences", cs["event_asset_ref_differences"]],
        ["Differences by command", cs["event_asset_ref_differences_by_command"]],
        ["Effective property semantic deltas", cs["effective_property_semantic_deltas"]],
        ["Effective property presence deltas", cs["effective_property_presence_deltas"]],
        ["Effective property float32 rounding deltas", cs["effective_property_float_rounding_deltas"]],
        ["Default delta commands", cs["default_delta_commands"]],
        ["Distinct asset refs intersection", cross["asset_ref_set_comparison"]["intersection"]],
        ["p47 unique refs / p13 scoped unique refs", "%s / %s" % (
            cross["asset_ref_set_comparison"]["own_unique_refs"],
            cross["asset_ref_set_comparison"]["p13_scoped_unique_refs"])],
        ["p47-only unique refs", cross["asset_ref_set_comparison"]["own_only"]],
        ["p13-only unique refs", cross["asset_ref_set_comparison"]["p13_only"]],
        ["Resolved hash mismatches", cross["asset_ref_set_comparison"]["resolved_hash_mismatches"]],
        ["p13 out-of-scope cue events", cs["p13_out_of_scope_cue_events"]],
        ["p13 out-of-scope events by A/V kind", cs["p13_out_of_scope_by_av_kind"]],
        ["p13 out-of-scope audio-kind events", cs["p13_out_of_scope_audio_kind_events"]],
    ]))
    add("### 12.1 VoiceSyncDialogue gating correction (exe-confirmed)")
    add("")
    vsc = cross["voice_sync_gating_correction"]
    add(md_table(["Field", "Value"], [
        [k, v] for k, v in vsc["evidence"].items() if k != "exe_facts"] + [
            ["delta_count", vsc.get("delta_count")],
            ["p13_lookup_voice_paths", vsc.get("p13_lookup_voice_paths")],
        ]))
    add("**Exe facts**")
    add("")
    for fact in vsc["evidence"]["exe_facts"]:
        add("- %s" % fact)
    add("")
    add("**Affected event node ids (%d):** %s" % (
        len(vsc["affected_event_node_ids"]),
        ", ".join("`%s`" % x for x in vsc["affected_event_node_ids"])))
    add("")
    add("### 12.2 Event asset-ref deltas (%d)" % len(
        cross["event_asset_ref_deltas"]))
    add("")
    add(md_table(
        ["Node id", "Command", "Classification", "p47 refs", "p13 refs", "Reason"],
        [[d["node_id"], d["command"], d["classification"],
          _jcompact(d["own_refs"]), _jcompact(d["p13_refs"]), d["reason"]]
         for d in cross["event_asset_ref_deltas"]]))
    add("### 12.3 Default and effective-property deltas")
    add("")
    add(md_table(
        ["Command", "Default delta", "Note"],
        [[k, _jcompact(v.get("fields")), v.get("note")]
         for k, v in cross["default_deltas"].items()]))
    epd = cross["effective_property_deltas"]
    epd_rows = []
    for k in ("defaulted_property_set", "presence", "float32_rounding"):
        groups = epd.get(k, [])
        epd_rows.append([k, "%d groups / %d events" % (
            len(groups), sum(g.get("event_count", 0) for g in groups))])
    epd_rows.append(["semantic", "count=%s" % (epd.get("semantic") or {}).get("count")])
    add(md_table(["Effective-property delta kind", "Count / value"], epd_rows))
    for k in ("defaulted_property_set", "presence", "float32_rounding"):
        if epd.get(k):
            add("**%s:** `%s`" % (k, _jcompact(epd[k])))
            add("")
    add("Semantic deltas: `%s`" % _jcompact(epd.get("semantic")))
    add("")
    add("### 12.4 Voice-link delta")
    add("")
    vld = cross["voice_links_delta"]
    add(vld["explanation"])
    add("")
    add(md_table(["Voice key comparison", "Value"], [
        [k, v] for k, v in vld["key_set_comparison"].items()]))
    add("### 12.5 Differences carried into this dossier")
    add("")
    for d in cross["differences_to_carry_into_dossier"]:
        add("- %s" % d)
    add("")
    add("### 12.6 p13 partial / ctor-only handlers in p47 scope")
    add("")
    add("Commands: %s. This dossier recovers their ctor defaults, vtable slots, "
        "shared Execute entry (`0x144d7c790` for Dialogue/DialogueNoVoice/"
        "VoiceSyncDialogue, `0x144d7b470` for AcceptDialogue/ChoiceDialogue) and "
        "proven voice-gate/skip/wait rules; p13's 14 other ctor-only handlers "
        "outside p47 scope remain p13/owner work." % ", ".join(
            cross["p13_partial_or_ctor_only_handlers_in_scope"]))
    add("")
    add("### 12.7 p13 known semantic blockers (full list carried for reference)")
    add("")
    for b in cross["p13_known_semantic_blockers"]:
        add("- %s" % b)
    add("")
    add("### 12.8 p13 audio-kind events outside p47's 23-command scope")
    add("")
    add(md_table(
        ["Node id", "Command", "Action", "Channels", "Owner note"],
        [[e["node_id"], e["command"], e.get("action"),
          ", ".join(e.get("channels", [])), e.get("owner_note")]
         for e in cross["p13_audio_like_out_of_scope_events"]]))
    add("## 13. Deterministic cue vectors (%d)" % vectors["counts"]["vectors"])
    add("")
    add("Vectors are generated by `tools/rev/av_cue_vectors.py` "
        "(`build_vector_document()` / `evaluate(command, properties, context)`) "
        "and embedded byte-for-byte in `av_cue_functions.json` `vectors`. Each "
        "vector pins the expected dispatch/blocking/wait result for recovered "
        "exe rules; tests recompute every vector via `evaluate()`.")
    add("")
    add(md_table(
        ["Command", "Vectors"],
        [[c, n] for c, n in vectors["counts"]["by_command"].items() if n] +
        [["**Total**", vectors["counts"]["vectors"]]]))
    add(md_table(
        ["Vector id", "Command", "Properties", "Context", "Dispatched",
         "Blocks", "Wait s", "Reason", "Params", "Calls"],
        [[v["id"], v["command"], _jcompact(v["properties"]),
          _jcompact(v["context"]), v["expected"].get("dispatched"),
          v["expected"].get("blocks"), v["expected"].get("wait_seconds"),
          v["expected"].get("reason"),
          _jcompact(v["expected"].get("params", {})),
          ", ".join(v["expected"].get("calls", []))]
         for v in vectors["vectors"]]))
    add("## 14. Blockers and next probes")
    add("")
    add(md_table(
        ["Blocker id", "Topic", "Status", "Commands", "Detail", "Next probe"],
        [[b["id"], b["topic"], b["status"],
          ", ".join(b["affected_commands"]), b["detail"], b["next_probe"]]
         for b in doc["blockers"]]))
    add("## 15. Handoff notes")
    add("")
    h = doc["handoff"]
    for key in ("p56_audio", "p63_video", "p64_dialogue"):
        add("### %s" % key)
        add("")
        for item in h[key]:
            add("- %s" % item)
        add("")
    add("### p13 reconciliation")
    add("")
    for item in h["p13_reconciliation"]:
        add("- %s" % item)
    add("")
    add("## 16. Reproduction and validation")
    add("")
    add("```powershell")
    for k in ("build", "check", "exe_verify", "vectors", "p13_crosscheck", "tests"):
        add("# %s" % k)
        add(doc["reproduction"][k])
    add("```")
    add("")
    add("Determinism: sorted JSON keys, LF line endings, no timestamps or host "
        "paths in generated content; input hashes are captured in §1. "
        "`python tools/rev/build_av_cue_dossier.py --check` exits 0 only when "
        "both committed outputs match byte-for-byte.")
    add("")
    return "\n".join(L)


def build_outputs() -> tuple[bytes, bytes, dict]:
    doc = build_document()
    json_text = E.canonical_json_text(doc)
    json_bytes = json_text.encode("utf-8")
    md_text = render_markdown(doc, json_bytes)
    md_bytes = md_text.encode("utf-8")
    return json_bytes, md_bytes, doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json-out", default=str(REPO / JSON_REL))
    ap.add_argument("--md-out", default=str(REPO / MD_REL))
    ap.add_argument("--check", action="store_true",
                    help="verify existing outputs match byte-for-byte")
    args = ap.parse_args(argv)

    json_bytes, md_bytes, doc = build_outputs()
    outputs = [(Path(args.json_out), json_bytes), (Path(args.md_out), md_bytes)]

    if args.check:
        ok = True
        for path, data in outputs:
            if not path.is_file():
                print("MISSING %s" % path)
                ok = False
                continue
            cur = path.read_bytes()
            if cur != data:
                print("MISMATCH %s committed=%d/%s generated=%d/%s" % (
                    path, len(cur), _sha256_bytes(cur),
                    len(data), _sha256_bytes(data)))
                ok = False
            else:
                print("OK %s bytes=%d sha256=%s" % (
                    path, len(data), _sha256_bytes(data)))
        if not ok:
            return 1
        print("check OK: %d functions, %d commands, %d events, %d assets, %d vectors" % (
            doc["summary"]["functions"], doc["summary"]["commands"],
            doc["summary"]["cue_events"],
            doc["summary"]["unique_assets_total"],
            doc["summary"]["vectors"]["vectors"]))
        return 0

    for path, data in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as fh:
            fh.write(data)
        print("wrote %s bytes=%d sha256=%s" % (
            path, len(data), _sha256_bytes(data)))
    print("summary: functions=%d commands=%d events=%d assets=%d vectors=%d blockers=%d" % (
        doc["summary"]["functions"], doc["summary"]["commands"],
        doc["summary"]["cue_events"], doc["summary"]["unique_assets_total"],
        doc["summary"]["vectors"]["vectors"], doc["summary"]["blockers"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

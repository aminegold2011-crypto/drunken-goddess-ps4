#!/usr/bin/env python3
"""p13 - Recover the exact audio/video cue semantics and trigger tables.

Reads only committed derived manifests (no original game files are needed) and
produces a deterministic report JSON:

  analysis/gameplay/av_cues_recovered.json  (schema dgps4.av-cues-recovered/1)

The recovered command semantics (constructors, vtables, Execute handlers,
helper slots, property offsets/defaults and control-flow rules) come from static
reverse engineering of the original Windows UE 5.8 shipping executable
PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (never committed). Cue trigger
tables come from the decoded cooked EventScript corpus (story_bundle.json) and
every cue is mapped to real asset metadata/hashes in the committed audio/video/
Fam/Flipbook/DataAsset manifests.

Usage:
  python tools/gameplay/recover_av_cues.py --out analysis/gameplay/av_cues_recovered.json
  python tools/gameplay/recover_av_cues.py --check
  python tools/gameplay/recover_av_cues.py --summary
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "dgps4.av-cues-recovered/1"
GENERATOR = "tools/gameplay/recover_av_cues.py"
GENERATOR_VERSION = "1.2.0"
TASK = "p13"

EXE_FILE = "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

INPUT_FILES = [
    "analysis/gameplay/story_bundle.json",
    "analysis/gameplay/story_index.json",
    "analysis/gameplay/event_command_schema.json",
    "analysis/audio/audio_cues.json",
    "analysis/audio/audio_fragment.json",
    "analysis/audio/audio_inventory.json",
    "analysis/video/video_inventory.json",
    "analysis/video/prepared_movies_manifest.json",
    "analysis/video/video_fragment_uniform720.json",
    "analysis/video/video_fragment.json",
    "analysis/gameplay/fam_runtime_manifest.json",
    "analysis/gameplay/fam_animations.json",
    "analysis/flipbooks/flipbook_manifest.json",
    "analysis/gameplay/data_assets.json",
    "analysis/gameplay/extracted/ui/comic_movies.json",
    "analysis/gameplay/extracted/ui/staff_rolls.json",
    "analysis/gameplay/extracted/data/fam_trick_cutin.json",
    "data/config/audio_cues.json",
]

EVIDENCE_LEVELS = {
    "confirmed_exe": "Instruction/address observed directly in shipping exe disassembly; handler semantics recovered.",
    "confirmed_exe_ctor_defaults": "Ctor defaults/offsets + handler entry confirmed from exe; only partial Execute control flow decoded.",
    "confirmed_script": "Serialized command property observed in cooked EventScript assets (story_bundle.json).",
    "confirmed_asset": "Asset path/hash/duration observed in committed audio/video/Fam/Flipbook/DataAsset manifests.",
    "hypothesis_name_convention": "Mapping is strongly supported by exact indexed asset-name matches across the corpus, but the runtime lookup path in the exe is not yet proven.",
    "context_dependent": "Chooser/switch table proves candidate assets, but the active row depends on runtime context (e.g. DrinkerStatus, SoundCue switch Index).",
    "blocker": "Real asset path or content hash could not be confirmed from committed evidence; see blockers.",
}

V = {
    "PlayBGM": dict(
        av_kind="audio", channels=["bgm"], action="play",
        ctor="0x144d646d0", vtable="0x147872510", execute="0x144d64890",
        execute_continuation="0x144d64908",
        helpers={"unbind_bgm_handle": "0x144d64500"},
        defaults={"Sound": None, "FadeInTime": 1.0, "FadeOutTime": 1.0, "bKeepAfterScriptEnd": False},
        property_offsets={"Sound": "0x98 (InstancedStruct 16B)", "FadeInTime": "0xa8 (float32)",
                          "FadeOutTime": "0xac (float32)", "bKeepAfterScriptEnd": "0xb0 (bool8)"},
        confidence="confirmed_exe",
        rules=[
            "Resolves Sound InstancedStruct through 0x144484390 and verifies the resolved class before use.",
            "If owner script actor 0x1414f4400 returns null and bKeepAfterScriptEnd==0 -> abort (no cue).",
            "bKeepAfterScriptEnd==0 binds the BGM handle/weakptr (0x144d64500) so the cue is tied to script lifetime; bKeepAfterScriptEnd==1 skips the lifetime binding and the BGM keeps playing after the script ends.",
            "Skip/fast-forward flag 0x144d56750 (reads outer+0x135) forces FadeInTime and FadeOutTime to 0; otherwise each fade is clamped with max(x,0).",
            "Calls audio director 0x144d4f700(director, 1, Sound, &params{fade_in,fade_out,handle,owner}) -> returns false (command result bool false on all paths).",
        ],
        evidence=["ctor 0x144d646d0 immediate 0x3f800000 at +0xa8/+0xac, byte +0xb0=0",
                  "Execute 0x144d64890..0x144d64a36: addr 0x144d4f700 at 0x144d64a2a; skip flag calls 0x144d56750"]),
    "PlaySE": dict(
        av_kind="audio", channels=["se", "me", "voice", "bgm_cue"], action="play",
        ctor="0x144d64c20", vtable="0x1478748a0", execute="0x144d64e40",
        execute_continuation="0x144d65065",
        helpers={"simple_play": "0x144d4ec80", "advanced_play": "0x144d4e820"},
        defaults={"Sound": None, "Volume": 1.0, "Name": "", "Loop": False, "FadeInTime": 0.0, "bKeepAfterScriptEnd": False},
        property_offsets={"Sound": "0x98 (InstancedStruct 16B)", "Volume": "0xa8 (float32)",
                          "Name": "0xac (FName)", "Loop": "0xb4 (bool8)", "FadeInTime": "0xb8 (float32)",
                          "bKeepAfterScriptEnd": "0xbc (bool8)"},
        confidence="confirmed_exe",
        rules=[
            "Resolves Sound InstancedStruct and queries Sound vtable+0x300 bool (SoundCue loop / looping flag) into dil.",
            "Skip flag 0x144d56750: if Loop==0 && vtable300()==0 && Name==null && bKeepAfterScriptEnd==0 -> exit command without playing; otherwise FadeInTime is forced to 0 and playback continues.",
            "Simple one-shot path (bpl=1) iff Name==null && FadeInTime<=0 && vtable300()==0 && bKeepAfterScriptEnd==0: calls 0x144d4ec80(director, Sound, resolved, Volume, Volume).",
            "Otherwise calls 0x144d4e820(director, Sound, Name, Volume, FadeInTime, keep_ptr_or_null, bKeepAfterScriptEnd, ...).",
            "bKeepAfterScriptEnd controls script-lifetime owner binding (0x144d64a50 at resolved+0x70); when keep==0 and owner lookup 0x1414f4400 returns null -> no play.",
            "Loop is a trigger/skip-selector rule, not a separate audio-director loop call: the loop state comes from the SoundCue asset (vtable+0x300) and the serialized Loop flag.",
        ],
        evidence=["ctor 0x144d64c20: +0xa8=1.0f, +0xac qword 0, +0xb4=0, +0xb8=0.0f, +0xbc=0",
                  "Execute 0x144d64e40: 0x144d56750 skip branch at 0x144d64eb9..0x144d64eea; simple flag bpl at 0x144d64f1c; calls at 0x144d64fxx/0x144d6502x"]),
    "StopBGM": dict(
        av_kind="audio", channels=["bgm"], action="stop",
        ctor="0x144d65760", vtable="0x14788f2f8", execute="0x144d65790",
        helpers={"stop_bgm": "0x144d4d070"},
        defaults={"FadeOutTime": 1.0},
        property_offsets={"FadeOutTime": "0x98 (float32)"},
        confidence="confirmed_exe",
        rules=[
            "If audio director 0x144d4dc20 is non-null: load FadeOutTime, clamp max(fade,0), call 0x144d4d070(director, 1, fade, 0).",
            "Always returns false; there is no Name filter - StopBGM stops the current BGM bus/track.",
        ],
        evidence=["ctor 0x144d65760..0x144d6578a: mov dword [rbx+0x98],0x3f800000 (FadeOutTime default 1.0f)",
                  "Execute 0x144d65790..0x144d657c6: maxss xmm2,0; mov dl,1; call 0x144d4d070"]),
    "StopSE": dict(
        av_kind="audio", channels=["se", "me"], action="stop",
        ctor="0x144d657d0", vtable="0x147890658", execute="0x144d65810",
        helpers={"stop_se": "0x144d4fe20"},
        defaults={"Name": "", "FadeOutTime": 0.5},
        property_offsets={"Name": "0x98 (FName)", "FadeOutTime": "0xa0 (float32)"},
        confidence="confirmed_exe",
        rules=[
            "Calls 0x144d4fe20(director, Name, 0, FadeOutTime, \"StopSE\").",
            "Name is an FName tag used by PlaySE/StopSE (only OverkillVoice, EndNoise, Painful, WinJingle, END02_Footstep in scripts); null Name targets untagged SE.",
        ],
        evidence=["ctor 0x144d657d0..0x144d657fe: +0x98 qword 0, +0xa0=0x3f000000 (0.5f)",
                  "Execute 0x144d65810: call 0x144d4fe20 with string \"StopSE\""]),
    "SetBGMVolume": dict(
        av_kind="audio", channels=["bgm"], action="set_volume",
        ctor="0x144d65230", vtable="0x14787b1f8", execute="0x144d653e0",
        helpers={"set_volume": "0x144d4fae0", "wait_start": "0x144d563d0", "wait_cancel_slot85": "0x144d65270"},
        defaults={"Volume": 1.0, "Duration": 0.5, "Wait": False},
        property_offsets={"Volume": "0x98 (float32)", "Duration": "0x9c (float32)", "Wait": "0xa0 (bool8)"},
        confidence="confirmed_exe",
        rules=[
            "Skip flag 0x144d56750 forces Duration to 0 (immediate volume change, no wait).",
            "Calls 0x144d4fae0(director, Volume, Duration, request) to fade BGM bus volume over Duration.",
            "If Wait!=0 && Duration>0 the command blocks on timer 0x144d563d0(this, Duration); slot85 0x144d65270 -> 0x144d563a0 cancels the timer on abort.",
            "Wait=false is the serialized default in all 59 uses, so scripts do not block on the fade.",
        ],
        evidence=["ctor 0x144d65230: +0x98=1.0f, +0x9c=0.5f, +0xa0=0", "Execute 0x144d653e0 (269 B)"]),
    "SetChallengeBGMLevel": dict(
        av_kind="audio", channels=["bgm"], action="set_challenge_level",
        ctor="0x144d73be0", vtable="0x14787bb78", execute="0x144d73c10",
        helpers={"challenge_subsystem": "0x144d616a0 -> 0x144d56d30", "apply": "0x144e12700"},
        defaults={"Level": 0},
        property_offsets={"Level": "0x98 (int32)"},
        confidence="confirmed_exe",
        rules=["Execute 0x144d73c10 resolves game instance/audio subsystem then calls 0x144e12700(subsystem, Level); no return/fade timing."],
        evidence=["ctor 0x144d73be0 immediate 0 at +0x98", "Execute 0x144d73c10 (54 B)"]),
    "SetVoiceEffect": dict(
        av_kind="audio", channels=["voice_effect"], action="set_profile",
        ctor="0x144d65570", vtable="0x14787f1f8", execute="0x144d655b0",
        helpers={"apply_voice_effect": "0x144d528c0"},
        defaults={"Profile": "", "Fade": -1.0},
        property_offsets={"Profile": "0x98 (FString 16B)", "Fade": "0xa8 (float32)"},
        confidence="confirmed_exe",
        rules=["Resolves world+0x228 and profile FName via 0x142f072e0; calls 0x144d528c0(effect, profile, Fade). Fade=-1.0 means preset default transition."],
        evidence=["ctor 0x144d65570: +0x98 zeroed FString, +0xa8=0xbf800000 (-1.0f)", "Execute 0x144d655b0"]),
    "ClearVoiceEffect": dict(
        av_kind="audio", channels=["voice_effect"], action="clear",
        ctor="0x144d643f0", vtable="0x147861c38", execute="0x144d64420",
        helpers={"clear_voice_effect": "0x144d51c90"},
        defaults={"Fade": -1.0},
        property_offsets={"Fade": "0x98 (float32)"},
        confidence="confirmed_exe",
        rules=["Looks up the empty voice effect and calls 0x144d51c90(director, empty, ..., Fade)."],
        evidence=["ctor 0x144d643f0: +0x98=0xbf800000 (-1.0f)", "Execute 0x144d64420 (215 B)"]),
    "Dialogue": dict(
        av_kind="dialogue", channels=["voice", "text"], action="say",
        ctor="0x144d7bee0", vtable="0x147860f98", execute="0x144d7c790",
        execute_continuations=["0x144d7cc0e", "0x144d7d002"],
        helpers={"abort_slot85": "0x144d7c000", "poll_slot86": "0x144d7dd20",
                 "format_log_slot90": "0x144d7c100", "voice_start": "0x144d7dec0",
                 "event_trigger": "0x144d8f910", "text_parse": "0x144d7e3a0"},
        defaults={"WaitTimeAfterFinishTextAnimation": 0.0, "Auto": False, "MaxWaitSeconds": 30.0,
                  "TextSpeed": 1.0, "Style": "EBCS_DialogueStyle::Default", "Voice": None},
        property_offsets={"WaitTimeAfterFinishTextAnimation": "0x98 (float32)", "Auto": "0x9c (bool8)",
                          "MaxWaitSeconds": "0xa0 (float32)", "TextSpeed": "0xa4 (float32)",
                          "Style": "0xa8 (enum)", "Voice": "0xb0 (InstancedStruct 16B)",
                          "VoiceComponent": "0xc4/0xd0", "Speaker": "0xf0", "Text": "0x108"},
        confidence="confirmed_exe_ctor_defaults",
        rules=[
            "Base Dialogue ctor 0x144d7bee0 inserts an ActiveInstance object (class 0x144ce7f70) at +0x28; MaxWaitSeconds=30.0, Auto=false, TextSpeed=1.0, Voice empty.",
            "On Execute clears state bytes +0x146/+0x148/+0x14b; if ActiveInstance invalid or outer skip flag 0x144d56750 -> skip voice branch; else calls 0x144de36c0 with struct {-1, cmd+0x80, byte Style, 1.0, 0} and dispatches via subsystem vtable+0x650.",
            "Main continuation 0x144d7cc0e: if MaxWaitSeconds>0 starts wait timer (+0xa0); sets +0xe8/+0xf8 and calls 0x144d8f910(..., \"Dialogue\") (text/dialogue event trigger); sets +0x148.",
            "If Voice InstancedStruct (+0xb0) resolves via 0x144484390 and active-instance class check 0x141205d30 passes, starts voice via 0x1414f4060/0x144d7dec0; otherwise voice is auto-resolved from the Text StringTableEntry key (name-convention mapping /Game/Bacchus/Audio/Voice/<key>, hypothesis at runtime).",
            "Wait ends via HandleAudioFinished / HandleTextAnimationFinished / HandleTextRevealed delegates or MaxWaitSeconds timeout; slot86 poll checks +0xc4 object, +0x144 flag and compares +0x140 vs active object +0x19c.",
            "Abort slot85 0x144d7c000 sets +0x14b=1, clears subsystem+0x1a0 if matching +0xd0, logs \"Aborted\", calls vtable+0x650 on +0xd0.",
            "DialogueNoVoice ctor 0x144d7e720 sets +0xc0=1 (no voice); VoiceSyncDialogue ctor 0x144d8c660 sets +0xc1=1 (voice-synced advance).",
        ],
        evidence=["ctor 0x144d7bee0: +0x98=0, +0x9c=0, +0xa0=0x41f00000 (30.0f), +0xa4=1.0f, +0x108 Text",
                  "Execute 0x144d7c790, cont 0x144d7cc0e/0x144d7d002; strings \"Reset\", \"Aborted\", \"@Dialogue\", \"Dialogue\""]),
    "DialogueNoVoice": dict(
        av_kind="dialogue", channels=["text"], action="say_no_voice",
        ctor="0x144d7e720", vtable="0x147860f98", execute="0x144d7c790",
        helpers={"abort_slot85": "0x144d7c000", "poll_slot86": "0x144d7dd20", "format_log_slot90": "0x144d7c100"},
        defaults={"WaitTimeAfterFinishTextAnimation": 0.0, "Auto": False, "MaxWaitSeconds": 30.0,
                  "TextSpeed": 1.0, "Style": "EBCS_DialogueStyle::Default"},
        property_offsets={"no_voice_flag": "0xc0 (byte=1 in ctor)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=["Inherits Dialogue Execute 0x144d7c790 but ctor sets +0xc0=1, suppressing voice playback (text-only cue)."],
        evidence=["ctor 0x144d7e720 sets +0xc0=1; shared vtable 0x147860f98"]),
    "VoiceSyncDialogue": dict(
        av_kind="dialogue", channels=["voice", "text"], action="say_voice_sync",
        ctor="0x144d8c660", vtable="0x147891320", execute="0x144d7c790",
        helpers={"abort_slot85": "0x144d7c000", "poll_slot86": "0x144d7dd20", "format_log_slot90": "0x144d7c100"},
        defaults={"WaitTimeAfterFinishTextAnimation": 0.0, "Auto": False, "MaxWaitSeconds": 30.0,
                  "TextSpeed": 1.0, "Style": "EBCS_DialogueStyle::Default", "Voice": None},
        property_offsets={"voice_sync_flag": "0xc1 (byte=1 in ctor)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=["Inherits Dialogue Execute; ctor sets +0xc1=1 (voice-synced text advance). 12 exports, all Auto=true; 4 set TextSpeed=0."],
        evidence=["ctor 0x144d8c660 sets +0xc1=1; shared Execute 0x144d7c790"]),
    "AcceptDialogue": dict(
        av_kind="dialogue", channels=["voice", "text"], action="say_accept",
        ctor="0x144d7b410", vtable="0x147861570", execute="0x144d7b470",
        helpers={"dialogue_execute": "0x144d7c790"},
        defaults={"WaitTimeAfterFinishTextAnimation": 0.0, "Auto": False, "MaxWaitSeconds": 30.0, "TextSpeed": 1.0, "Voice": None},
        property_offsets={"UI_result_slot": "0x88"},
        confidence="confirmed_exe_ctor_defaults",
        rules=[
            "Execute 0x144d7b470 resolves UI object via game instance+0x80 / class 0x144d04390, calls vtable+0x2e0; if result != 0x141205d60 stores it via 0x1411e85c0 then jumps to Dialogue Execute 0x144d7c790.",
            "All 3 exports set explicit Voice=/Game/Bacchus/Audio/SE/TextType_SOUL (Voice InstancedStruct => voice cue explicit, not name-convention).",
        ],
        evidence=["ctor 0x144d7b410; Execute 0x144d7b470 (188 B); explicit Voice property in CS_Search_AcquireSoul/GetKey scripts"]),
    "ChoiceDialogue": dict(
        av_kind="dialogue", channels=["voice", "text"], action="say_choice",
        ctor="0x144d7b440", vtable="0x147861278", execute="0x144d7b470",
        helpers={"dialogue_execute": "0x144d7c790"},
        defaults={"WaitTimeAfterFinishTextAnimation": 0.0, "Auto": False, "MaxWaitSeconds": 30.0, "TextSpeed": 1.0, "Voice": None},
        property_offsets={"UI_result_slot": "0x88"},
        confidence="confirmed_exe_ctor_defaults",
        rules=["Same Execute 0x144d7b470 as AcceptDialogue; 1 export CS_Search_InteractSoul sets explicit Voice=/Game/Bacchus/Audio/SE/TextType_SOUL."],
        evidence=["ctor 0x144d7b440; Execute 0x144d7b470"]),
}
V.update({
    "PlayFullscreenMovie": dict(
        av_kind="video", channels=["fullscreen_movie"], action="play",
        ctor="0x144d80f90", vtable="0x147873ef0", execute="0x144d812a0",
        execute_continuation="0x144d81542",
        helpers={"cancel_slot85": "0x144d80ff0", "timeout_slot92": "0x144d81590", "finish_callback": "0x144d81550",
                 "entry_play": "0x144d5a180", "entry_hide": "0x144d5a0c0", "entry_stop_reason": "0x144d5a840",
                 "entry_is_active": "0x144d5a130", "entry_is_active_unhidden": "0x144d5a160",
                 "chroma_material": "0x144e57020", "delegate_cleanup": "0x144d810a0"},
        defaults={"Movie": None, "Wait": True, "KeepOnEnd": False, "ChromaKey": False, "MaxWaitSeconds": 15.0},
        property_offsets={"Movie": "0x98 (InstancedStruct 16B)", "Wait": "0xa8 (bool8)",
                          "KeepOnEnd": "0xa9 (bool8)", "ChromaKey": "0xaa (bool8)",
                          "MaxWaitSeconds": "0xac (float32)", "weak_entry": "0xb0", "handle": "0xb8",
                          "handle_id": "0xc0"},
        confidence="confirmed_exe",
        rules=[
            "Ctor 0x144d80f90 defaults: Wait=true, KeepOnEnd=false, ChromaKey=false, MaxWaitSeconds=15.0s.",
            "Execute 0x144d812a0 cleans own weakptr/handle/id, resolves Movie via class 0x143c1d6a0 + 0x144484390, gets the fullscreen movie entry map from world vtable+0x170 -> [world+0x9e8] keyed by 0x144ce9180/0x142f072e0.",
            "Calls entry play 0x144d5a180(entry, movie, cmd, KeepOnEndByte, ChromaKeyByte, &out_handle) -> bool. If another fullscreen movie is active, 0x144d5a180 stops it with reason \"Replaced\" (0x144d59b70(entry,1) + 0x144d59840(entry+0x38,old_id,\"Replaced\")).",
            "0x144d5a180 creates widget/player, sets widget+0xf9=1, player+0x14a=0, calls 0x144e57020(widget,player,ChromaKey): ChromaKey!=0 loads UI material instance 0x144d5e890 and binds Texture param on widget+0x338; non-chroma path follows 0x144e5712c. Binds widget delegates \"HandleEndReached\" (+0x30) and \"HandleMediaOpenFailed\" (+0x60), increments entry handle id (+0xc0 -> +0xc4), stores KeepOnEnd at entry+0xca and active=1 at entry+0xc8, calls 0x143c2ed70(widget,movie) to open media, starts a duration timer (callback 0x144d59960 via 0x144485d00). Open failure -> 0x144d59b70(entry,0) + emits reason \"Failed\" and returns false.",
            "On success: if Wait==0 || KeepOnEnd!=0, resolves owning script object and binds delegate 0x144d80dc0 at object+0x70; if Wait!=0 stores entry weakptr +0xb0, handle id +0xc0, binds finish callback 0x144d81550 at entry+0x38, starts script wait timer 0x144d563d0(this, MaxWaitSeconds), returns true.",
            "Finish callback 0x144d81550 completes the command only if incoming id == [cmd+0xc0] and [cmd+0x90]==0 (not already finished); cleanup 0x144d810a0 then 0x144d56700 finish.",
            "Script wait timeout slot92 0x144d81590: if 0x144d5a160(entry,id) (active && id!=0 && entry+0xc4==id) -> 0x144d5a840(entry,\"Timeout\") (stop charge=1, emits \"Timeout\", cleanup); then if [cmd+0x90]==0 cleanup + finish.",
            "Cancel/abort slot85 0x144d80ff0: clears local state; if 0x144d5a130(entry,id) (active including hidden && id match) -> 0x144d5a840(entry,\"Abort\") + timer cancel 0x144d563a0; no timeout finish.",
            "Observed script serialization: 9 exports all set Wait=false (non-blocking fire-and-forget); ChromaKey=true x6; KeepOnEnd=true x3. No script sets MaxWaitSeconds (all keep 15.0).",
        ],
        evidence=["ctor 0x144d80f90: byte +0xa8=1, +0xa9=0, +0xaa=0, float +0xac=0x41700000 (15.0f)",
                  "Execute 0x144d812a0: call 0x144d5a180; timer 0x144d563d0; callback 0x144d81550; slot85 0x144d80ff0; slot92 0x144d81590",
                  "entry 0x144d5a180: strings \"Replaced\", \"Failed\"; chroma helper 0x144e57020; 0x144d5a0c0 string \"Hidden\"; 0x144d5a840 reason arg"]),
    "WaitFullscreenMovie": dict(
        av_kind="video", channels=["fullscreen_movie"], action="wait",
        ctor="0x144d8e590", vtable="0x147892668", execute="0x144d8e6a0",
        helpers={"cleanup_slot85": "0x144d8e5e0", "timeout_slot92": "0x144d8e840", "cleanup": "0x144d8e640",
                 "finish_callback": "0x144d8e800"},
        defaults={"MaxWaitSeconds": 15.0},
        property_offsets={"MaxWaitSeconds": "0x98 (float32)", "weak_entry": "0x9c", "handle": "0xb0",
                          "weak_caller": "0xa8"},
        confidence="confirmed_exe",
        rules=[
            "Execute 0x144d8e6a0 cleans own weakptr/delegate, gets fullscreen movie entry via world vtable+0x170 -> [world+0x9e8].",
            "If entry+0xc8 active !=0 and entry+0xc4 handle !=0: stores weak entry +0x9c, handle +0xb0, binds callback 0x144d8e800 at entry+0x38 via 0x144d80150, stores caller weakptr +0xa8, starts timer 0x144d563d0(this, MaxWaitSeconds), returns true (blocks script).",
            "Otherwise returns false immediately (no active movie to wait for).",
            "Timeout slot92 0x144d8e840: if 0x144d5a160(entry,id) -> 0x144d5a840(entry,\"Timeout\"); if [cmd+0x90]==0 cleanup 0x144d8e640 + finish 0x144d56700.",
            "Cancel slot85 0x144d8e5e0 clears weakptr/delegate and cancels timer 0x144d563a0.",
        ],
        evidence=["ctor 0x144d8e590: float +0x98=0x41700000 (15.0f), +0x9c.. zeroed",
                  "Execute 0x144d8e6a0 (352 B); slot85 0x144d8e5e0 (96 B); slot92 0x144d8e840 (102 B); cleanup 0x144d8e640"]),
    "HideFullscreenMovie": dict(
        av_kind="video", channels=["fullscreen_movie"], action="hide",
        ctor="0x144d7f400", vtable="0x14786f238", execute="0x144d7f430",
        helpers={"entry_hide": "0x144d5a0c0"},
        defaults={},
        property_offsets={},
        confidence="confirmed_exe",
        rules=[
            "Execute 0x144d7f430 gets world vtable+0x170 -> entry map [world+0x9e8] keyed by class 0x144ce9180, then calls 0x144d5a0c0(entry).",
            "0x144d5a0c0: if entry active -> 0x144d59b70(entry,0) + emit reason \"Hidden\" (entry stays active so WaitFullscreenMovie still waits for real end); else if hidden flag byte +0xc9 -> 0x144d59b70(entry,0); else cleanup 0x144d5a750.",
            "Hide does not stop playback or clear the active handle; it only hides the widget until media end/timeout/abort.",
        ],
        evidence=["Execute 0x144d7f430 (25 B + tail to 0x144d7f4cd)", "0x144d5a0c0 hide logic with string \"Hidden\""]),
    "PauseMovie": dict(
        av_kind="video", channels=["movie"], action="pause",
        ctor="0x144d80080", vtable="0x1478721f0", execute="0x144d800b0",
        helpers={"is_playing": "0x143c2dd20", "pause_player": "0x143c2ef70", "get_player_object": "0x144d4a1c0"},
        defaults={},
        property_offsets={},
        confidence="confirmed_exe",
        rules=[
            "Execute 0x144d800b0 gets movie subsystem via world 0x144d56c10 -> UI subsystem 0x144cee190+0x118+0x428 -> object 0x144d4a1c0; reads media player object at [obj+0x28].",
            "If 0x143c2dd20(player) (IsPlaying) is true -> calls 0x143c2ef70(player) to pause media playback. No script command resumes a paused movie (no ResumeMovie class exists); only 1 PauseMovie export exists.",
        ],
        evidence=["ctor 0x144d80080; Execute 0x144d800b0 (154 B): call 0x143c2dd20 then 0x143c2ef70"]),
    "StopMovie": dict(
        av_kind="video", channels=["movie"], action="stop",
        ctor="0x144d8c4e0", vtable="0x147890338", execute="0x144d8c510",
        helpers={"stop_player": "0x144da49f0"},
        defaults={},
        property_offsets={},
        confidence="confirmed_exe",
        rules=[
            "Execute 0x144d8c510 (26 B + tail 0x144d8c5ac) uses same subsystem lookup as PauseMovie to get the movie player object, calls 0x144da49f0(obj) to stop it, always returns false.",
        ],
        evidence=["ctor 0x144d8c4e0; Execute 0x144d8c510; call 0x144da49f0"]),
    "PlayMovie": dict(
        av_kind="video", channels=["comic_movie"], action="play",
        ctor="0x144d81600", vtable="0x147874230", execute="0x144d81860",
        execute_continuation="0x144d81c61",
        helpers={"cleanup_bound_delegates": "0x144d816a0", "movie_subsystem": "0x144d56c10",
                 "resolve_asset": "0x144484390"},
        defaults={"Movie": None, "WaitForStart": True, "MaxWaitSeconds": 10.0, "AnimationProxy": None},
        property_offsets={"Movie": "0x98 (InstancedStruct 16B)", "WaitForStart": "0xa8 (bool8)",
                          "MaxWaitSeconds": "0xac (float32)", "AnimationProxy": "0xb0 (ObjectProperty)",
                          "state": "0xb8/+0xc0/+0xc8"},
        confidence="confirmed_exe",
        rules=[
            "Ctor defaults: WaitForStart=true, MaxWaitSeconds=10.0s, AnimationProxy=null.",
            "Execute 0x144d81860 calls cleanup 0x144d816a0 (unbinds \"HandlePlayMovie\" on AnimationProxy+0x378 and \"HandleFinished\" on object+0x58, clears +0xb8/+0xc0), gets movie subsystem 0x144d56c10, resolves Movie InstancedStruct, calls PlayMovie, registers delegates and starts timer with [+0xac].",
            "Asset is a DA_ComicMovie_* data asset (11 distinct in scripts) whose FamAnimationData.MediaSource points at a T_* movie in video_inventory; all 13 exports map to real MP4s.",
            "No script serializes WaitForStart/MaxWaitSeconds/AnimationProxy, so all 13 uses keep WaitForStart=true, MaxWaitSeconds=10.0s, no AnimationProxy.",
        ],
        evidence=["ctor 0x144d81600: +0xa8=1, +0xac=0x41200000 (10.0f)", "Execute 0x144d81860 (587 B); cleanup 0x144d816a0 (441 B); strings \"HandlePlayMovie\", \"HandleFinished\""]),
    "PlaySkillMovie": dict(
        av_kind="video", channels=["skill_movie"], action="play",
        ctor="0x144d81d30", vtable="0x147875230", execute="0x144d81e90",
        helpers={"slot85": "0x144d81d90", "slot92": "0x144d827f0", "cleanup": "0x144d81e10",
                 "director_get": "0x144d61f60", "director_play": "0x144e7d8c0", "widget_get": "0x144d61c90",
                 "widget_event_callback": "0x144d82410"},
        defaults={"Movie": None, "Script": None, "MaxWaitSeconds": 15.0},
        property_offsets={"Movie": "0x98 (InstancedStruct 16B)", "Script": "0xa8 (InstancedStruct 16B)",
                          "MaxWaitSeconds": "0xb8 (float32)", "ActiveWidget": "0xc0", "state": "0xc8/+0xd0/+0xd1/+0xd2"},
        confidence="confirmed_exe",
        rules=[
            "Ctor 0x144d81d30 defaults: Movie/Script null, MaxWaitSeconds=15.0s.",
            "Execute 0x144d81e90 resolves Movie and optional Script InstancedStructs, gets skill movie director via world+0x220 (0x144d61f60 \"PlaySkillMovie\"), validates classes 0x143dbe0a0 / 0x144cfe160, calls director 0x144e7d8c0(director,movie,script_or_null); gets widget via 0x144d61c90.",
            "Registers widget delegate callback 0x144d82410 at [widget+0x328] via 0x1444849b0, stores weakptr +0xc8, starts timer 0x144d563d0(this, MaxWaitSeconds); calls widget [widget+0x2c0] unless flags 0x10200000.",
            "Wait loop ends on +0xd2 (set by slot85 0x144d81d90) or +0xd1 (set by slot92 0x144d827f0), then calls widget+0x2c0 to stop. 2 exports: T_PLAYER_PUKEYKISS_A with Script CS_Trick_PukeyKiss, and T_PLAYER_PRAY_SOUL_A with no Script.",
        ],
        evidence=["ctor 0x144d81d30: +0xb8=0x41700000 (15.0f)", "Execute 0x144d81e90 (1003 B); slot85 0x144d81d90; slot92 0x144d827f0; cleanup 0x144d81e10"]),
    "PreloadMovie": dict(
        av_kind="video", channels=["movie"], action="preload",
        ctor="0x144d834e0", vtable="0x147876230", execute="0x144d83600",
        helpers={"cancel_slot85": "0x144d83530", "timeout_slot92": "0x144d838a0", "callback": "0x144d83850",
                 "cleanup": "0x144d835a0", "func_get": "0x144d55c10", "preload_start": "0x144d55af0",
                 "preload_entry": "0x144d5bcd0"},
        defaults={"Movie": None, "Wait": False, "MaxWaitSeconds": 10.0},
        property_offsets={"Movie": "0x98 (InstancedStruct 16B)", "Wait": "0xa8 (bool8)",
                          "MaxWaitSeconds": "0xac (float32)", "state": "0xb0/+0xb4/+0xb8"},
        confidence="confirmed_exe",
        rules=[
            "Ctor defaults Wait=false, MaxWaitSeconds=10.0s. Execute 0x144d83600 cleans weakptr +0xb0, gets function \"PreloadMovie\" (0x144d55c10), resolves Movie, calls 0x144d55af0(func,movie,&out) to start preload.",
            "If Wait==0 returns false immediately after starting preload (fire-and-forget, all 2 script uses keep default false).",
            "If Wait!=0 and media open already finished/valid (0x143c2dd40 true) -> returns false; else sets +0xb8=1, stores weakptr +0xb0, starts timer 0x144d563d0(this, MaxWaitSeconds), binds \"HandleOpenFinished\" on entry+0x50/+0x60, returns true.",
            "Timeout slot92 0x144d838a0 clears +0xb8, unbinds delegates on weak entry +0x50/+0x60, clears +0xb0, cancels timer + finishes. Cancel slot85 0x144d83530 unbinds and cancels timer.",
        ],
        evidence=["ctor 0x144d834e0: +0xa8=0, +0xac=0x41200000 (10.0f)", "Execute 0x144d83600; slot85 0x144d83530 (111 B); slot92 0x144d838a0 (111 B); callback 0x144d83850"]),
    "WaitMovieTime": dict(
        av_kind="video", channels=["movie"], action="wait_time",
        ctor="0x144d8e8b0", vtable="0x1478929a0", execute="0x144d8e9c0",
        helpers={"cleanup": "0x144d8e920", "slot85_cancel": "0x144d8e900", "slot92_timeout": "0x144d8ec20",
                 "tick_callback": "0x144d8ec40", "get_media_time_ticks": "0x143c2cbd0",
                 "is_playing": "0x143c2dd20", "is_paused": "0x143c2dd10"},
        defaults={"Seconds": 0.0, "MaxWaitSeconds": 10.0},
        property_offsets={"Seconds": "0x98 (float32)", "MaxWaitSeconds": "0x9c (float32)",
                          "state": "0xa0 weakptr func, +0xa8 weakptr world, +0xb0 delegate, +0xb8 active"},
        confidence="confirmed_exe",
        rules=[
            "Ctor defaults Seconds=0.0, MaxWaitSeconds=10.0s.",
            "Execute 0x144d8e9c0: skip flag 0x144d56750 -> return false. Gets function \"WaitMovieTime\" (0x144d55c10) -> weakptr +0xa0 -> media player [func+0x28].",
            "If IsPlaying (0x143c2dd20) || IsPaused (0x143c2dd10): current time = 0x143c2cbd0(player,&out) in 100-ns ticks * 1e-7 => seconds; if current >= Seconds -> return false. Else stores weak world +0xa8, active +0xb8=1, starts timer 0x144d563d0(this, MaxWaitSeconds), creates tick delegate callback 0x144d8ec40 (+0xb0), returns true.",
            "Tick callback 0x144d8ec40: if active, resolves player; if skip flag OR current>=Seconds OR not playing/paused -> cleanup 0x144d8e920 + finish 0x144d56700; else re-registers tick delegate (tail 0x144d8ed9f).",
            "Timeout slot92 0x144d8ec20 cleans up + finishes; cancel slot85 0x144d8e900 cleans up + cancels timer.",
            "Both script exports set Seconds=1.9 (MaxWaitSeconds default 10.0); this is relative media-time sync, not wall-clock sleep.",
        ],
        evidence=["ctor 0x144d8e8b0: +0x98=0.0f, +0x9c=0x41200000 (10.0f)", "Execute 0x144d8e9c0 (260 B); call 0x143c2cbd0 * double at 0x146...; callback 0x144d8ec40"]),
    "PlaySequence": dict(
        av_kind="video", channels=["level_sequence"], action="play",
        ctor="0x144d66ba0", vtable="0x147874ef8", execute="0x144d673b0",
        helpers={"cleanup": "0x144d66e10", "stop_player": "0x144d67060", "slot85_abort": "0x144d66bf0",
                 "sequence_play": "0x1443b7df0", "sequence_ended_delegate": "0x141304350"},
        defaults={"Sequence": None, "HideHud": False, "HidePlayer": False},
        property_offsets={"Sequence": "0x98 (InstancedStruct 16B)", "HideHud": "0xa8 (bool8)",
                          "HidePlayer": "0xa9 (bool8)", "SequencePlayer": "0xb0 (weak)", "SequenceActor": "0xb8 (weak)",
                          "active": "0xc0 (bool8)"},
        confidence="confirmed_exe",
        rules=[
            "Ctor 0x144d66ba0 zeroes HideHud (+0xa8) and HidePlayer (+0xa9), defaults false.",
            "Execute 0x144d673b0 cleans own state/stop old player, resolves Sequence InstancedStruct using class 0x1443b2600 + 0x144484390; builds play params with flags ((HideHud&1)<<1 | (HidePlayer&1)) << 3, calls 0x1443b7df0; stores created player at +0xb0 and actor at +0xb8; if player null -> fail/cleanup.",
            "On success sets active +0xc0=1, starts next-tick timer 0x144d563d0(this, 0.0f), binds \"HandleSequenceEnded\" delegate at player+0x268 / actor+0x248, returns true.",
            "Slot85 0x144d66bf0 clears active, stops player 0x144d67060 and unbinds \"HandleSequenceEnded\" (static cleanup 0x144d66e10). 1 script export: CS_Search_StartFromLose Sequence=/Game/Bacchus/Art/LevelSequence/LS_PukePlayer.",
        ],
        evidence=["ctor 0x144d66ba0: +0xa8 word 0; Execute 0x144d673b0: flags from +0xa8/+0xa9, call 0x1443b7df0, string \"HandleSequenceEnded\"",
                  "slot85 0x144d66bf0: reads +0xb0, calls 0x144d67060"]),
    "PlayStaffRoll": dict(
        av_kind="visual", channels=["staff_roll"], action="play",
        ctor="0x144d828e0", vtable="0x147875560", execute="0x144d82ad0",
        helpers={"slot85_abort": "0x144d82990", "slot86": "0x144d832d0", "slot92_timeout": "0x144d83340",
                 "stop_or_reset": "0x144d82860", "abort_helper": "0x144d82a20"},
        defaults={"Data": None, "Wait": True, "KeepOnEnd": False, "FadeSeconds": 0.5, "MaxWaitSeconds": 0.0},
        property_offsets={"Data": "0x98 (InstancedStruct 16B)", "Wait": "0xa8 (bool8)",
                          "KeepOnEnd": "0xa9 (bool8)", "FadeSeconds": "0xac (float32)",
                          "MaxWaitSeconds": "0xb0 (float32)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=[
            "Ctor 0x144d828e0 defaults: Wait=true (+0xa8), KeepOnEnd=false (+0xa9), FadeSeconds=0.5s (+0xac), MaxWaitSeconds=0.0 (+0xb0); helper slot85 sets +0x118=0 and logs \"Abort\" via 0x144d82a20.",
            "Observed props on the 2 exports: Data=/Game/Bacchus/EventScript/StaffRoll/DA_StaffRoll_END020 (FadeSeconds=1.0) and DA_StaffRoll_Ending (defaults); Execute 0x144d82ad0 (1851 B) not fully instruction-traced (partial).",
            "Data assets contain text/scroll/font config only (DT_StaffRoll/DT_StaffRoll_Ending rows, FontObject, RowsTable, ScrollSpeed, TargetDurationSeconds); no music/sound property exists on BCS_StaffRollDataAsset. Any staff-roll BGM must come from surrounding EventScript commands.",
        ],
        evidence=["ctor 0x144d828e0: +0xa8 word=1, +0xac qword 0x3f000000 (0.5f), +0xb0=0", "extracted/ui/staff_rolls.json: properties list has no audio fields"]),
    "PlayFullscreenFlipbook": dict(
        av_kind="visual", channels=["fullscreen_flipbook"], action="play",
        ctor="0x144d804d0", vtable="0x147873bb8", execute="0x144d809c0",
        helpers={"slot85_stop_abort": "0x144d805e0", "slot92_timeout": "0x144d80d50", "entry_lookup": "0x144ce79b0"},
        defaults={"Flipbook": None, "Wait": True, "Loop": False, "Opacity": 1.0, "FadeIn": 0.0,
                  "FadeOut": 0.0, "Height": 100.0, "MaxWaitSeconds": 10.0},
        property_offsets={"Flipbook": "0x98 (InstancedStruct 16B)", "Wait": "0xa8 (bool8)", "Loop": "0xa9 (bool8)",
                          "Opacity": "0xac (float32)", "FadeIn": "0xb0 (float32)", "FadeOut": "0xb4 (float32)",
                          "Height": "0xb8 (float32)", "MaxWaitSeconds": "0xbc (float32)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=[
            "Ctor 0x144d804d0 defaults: Wait=true, Loop=false, Opacity=1.0, FadeIn=0.0, FadeOut=0.0, Height=100.0, MaxWaitSeconds=10.0s.",
            "Execute 0x144d809c0 cleans weakptr +0xc0 / handle +0xc8 / id +0xd0, looks up the shared fullscreen overlay entry (world vtable+0x170 -> +0x9e8 map keyed by 0x144ce79b0); slot85 0x144d805e0 uses reasons \"Abort\" and \"Stopped\" (fade -1.0).",
            "Only 1 script export: CS_Trick_MadnessBell_Reaction sets Loop=true, Opacity=0.8, FadeIn=0.5, FadeOut=0.5, Height=220 (Wait/MaxWaitSeconds keep defaults true/10.0); flipbook PF_TRICKEFFECT_CONFUSE_A -> flipbook_manifest 35 frames @15fps (2.333s).",
        ],
        evidence=["ctor 0x144d804d0: +0xa8 word=1, +0xac=1.0f, +0xb8=0x42c80000 (100.0f), +0xbc=0x41200000 (10.0f)",
                  "slot85 0x144d805e0: strings \"Abort\" and \"Stopped\""]),
    "ShowComicFlipbook": dict(
        av_kind="visual", channels=["comic_flipbook"], action="show",
        ctor="0x144d84f60", vtable="0x147880868", execute="0x144d84fc0",
        helpers={},
        defaults={"Flipbook": None, "FadeSeconds": 0.3, "Center": {"x": 50.0, "y": 50.0}, "Height": 0.0, "Angle": 0.0},
        property_offsets={"Flipbook": "0x98 (InstancedStruct 16B)", "FadeSeconds": "0xa8 (float32)",
                          "Center": "0xb0 (Vector2D double 16B)", "Height": "0xc0 (float32)",
                          "Angle": "0xc4 (float32)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=[
            "Ctor 0x144d84f60 defaults: FadeSeconds=0.3s (+0xa8=0x3e99999a); Center (+0xb0, UE5 double Vector2D 16B) = (50.0, 50.0) from two stores of 0x4049000000000000; Height (+0xc0) = 0.0f and Angle (+0xc4) = 0.0f from the zero qword at +0xc0.",
            "Execute 0x144d84fc0 (100 B) displays a comic flipbook overlay; exact widget path not fully decoded (partial). 3 exports reference PF_GHOST_A_02_PassiveSpecial x2 and PF_GHOST_A_01_SpecialTrick_070.",
        ],
        evidence=["ctor 0x144d84f60: mov dword +0xa8=0x3e99999a (0.3f), movabs rax=0x4049000000000000 (double 50.0), mov qword +0xb0=rax, +0xb8=rax, xor eax,eax, mov qword +0xc0=rax",
                  "Execute 0x144d84fc0"]),
    "ShowEnding": dict(
        av_kind="visual", channels=["ending_call", "voice"], action="show",
        ctor="0x144d86520", vtable="0x147881858", execute="0x144d86610",
        helpers={"slot85_hide": "0x144d865c0"},
        defaults={"Image": None, "Heading": "", "Voice": "", "Name": "", "FadeSeconds": 0.5,
                  "Wait": False, "Zoom": 1.0, "FocusX": 0.5, "FocusY": 0.5, "Layout": 1},
        property_offsets={"Image": "0x98 (InstancedStruct 16B)", "Heading": "0xa8 (FText)", "Voice": "0xb8 (FText)",
                          "Name": "0xc8 (FText)", "FadeSeconds": "0xd8 (float32)", "Wait": "0xdc (bool8)",
                          "Zoom": "0xe0 (float32)", "FocusX": "0xe4 (float32)", "FocusY": "0xe8 (float32)",
                          "Layout": "0xec (enum byte)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=[
            "Ctor 0x144d86520 defaults: three FText fields (Heading/Voice/Name), FadeSeconds=0.5s, Wait=false, Zoom=1.0, FocusX=0.5, FocusY=0.5, Layout=1 (default enum value; scripts serialize EBCS_EndingLayout::Full on 2 exports).",
            "11 exports across ending/game-over scripts: each Voice FText key is END_000_VOICE..END_100_VOICE; all 11 keys have exact /Game/Bacchus/Audio/Voice/<key> assets (name-convention hypothesis for auto voice playback since FText is passed to widget; explicit Voice InstancedStruct is absent for ShowEnding).",
            "Observed FadeSeconds 0.3 x9 and 0.0 x2; Image textures /Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_000..100.",
        ],
        evidence=["ctor 0x144d86520: +0xd8=0x3f000000 (0.5f), +0xdc=0, +0xe0=1.0f, +0xe4/+0xe8=0.5f, +0xec=1",
                  "story_bundle exports ShowEnding x11; audio_cues assets /Game/Bacchus/Audio/Voice/END_*_VOICE x11"]),
    "ShowDeathCall": dict(
        av_kind="audio", channels=["se"], action="show_call",
        ctor="0x144d859f0", vtable="0x147881208", execute="0x144d85c10",
        helpers={"slot92_finish": "0x144d65560"},
        defaults={"Text": "", "Color": "0xffff0000", "Sound": None, "Volume": 1.0, "Font": None,
                  "Typeface": "", "Size": 7.0, "LetterSpacing": 150.0, "FadeSeconds": 2.5, "Scale": 1.1,
                  "ScaleSeconds": 6.0, "Band": True, "BandColor": "0xd9280404", "BandHeight": 18.0,
                  "Background": True, "Wait": True},
        property_offsets={"Text": "0x98 (FText)", "Color": "0xa8 (uint32)", "Sound": "0xb0 (InstancedStruct 16B)",
                          "Volume": "0xc0 (float32)", "Font": "0xc8 (InstancedStruct 16B)",
                          "Typeface": "0xd8 (FName)", "Size": "0xe0 (float32)", "LetterSpacing": "0xe4 (float32)",
                          "FadeSeconds": "0xe8 (float32)", "Scale": "0xec (float32)", "ScaleSeconds": "0xf0 (float32)",
                          "Band": "0xf4 (bool8)", "BandColor": "0xf8 (uint32)", "BandHeight": "0xfc (float32)",
                          "Background": "0x100 (bool8)", "Wait": "0x101 (bool8)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=["Ctor 0x144d859f0 layout follows schema order: Text FText +0x98, Color +0xa8=0xffff0000, Sound InstancedStruct +0xb0, Volume +0xc0=1.0f, Font InstancedStruct +0xc8, Typeface FName +0xd8 (zero), Size +0xe0=7.0f, LetterSpacing +0xe4=150.0f, FadeSeconds +0xe8=2.5f, Scale +0xec=1.1f, ScaleSeconds +0xf0=6.0f, Band +0xf4=true, BandColor +0xf8=0xd9280404, BandHeight +0xfc=18.0f, Background +0x100=true, Wait +0x101=true.",
               "Sound InstancedStruct at +0xb0 confirmed by ctor init and Execute 0x144d85c10 (163 B).",
               "1 script export CS_EVENT_END05_00 sets Sound=/Game/Bacchus/Audio/SE/Blackout, Text key END_040 (table DA_LocalizeTextData_EndingCall), Band=false; it does not serialize FadeSeconds, so the ctor default 2.5s applies."],
        evidence=["ctor 0x144d859f0: FText init +0x98; +0xa8=0xffff0000; InstancedStruct init +0xb0/+0xc8; +0xc0=0x3f800000 (1.0f); +0xe0=0x40e00000 (7.0f); +0xe4=0x43160000 (150.0f); +0xe8=0x40200000 (2.5f); +0xec=0x3f8ccccd (1.1f); +0xf0=0x40c00000 (6.0f); +0xf4=1; +0xf8=0xd9280404; +0xfc=0x41900000 (18.0f); +0x100 word=0x101",
                  "Execute 0x144d85c10"]),
    "CountUpFamAlcoholMax": dict(
        av_kind="audio", channels=["se"], action="countup",
        ctor="0x144d69380", vtable="0x1478628f8", execute="0x144d69520",
        helpers={"slot85_cancel": "0x144d69430"},
        defaults={"Duration": 1.0, "WaitForFade": True, "StepSound": None, "MaxStepSounds": 9},
        property_offsets={"Duration": "0x98 (float32)", "WaitForFade": "0x9c (bool8)",
                          "StepSound": "0xa0 (InstancedStruct 16B)", "MaxStepSounds": "0xb0 (int32)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=["Ctor 0x144d69380 defaults: Duration=1.0s, WaitForFade=true, MaxStepSounds=9, StepSound empty InstancedStruct.",
               "3 exports set StepSound=/Game/Bacchus/Audio/SE/SoundCue/SC_MainGame_Board_Count_Up (SoundCue with SoundNodeSwitch param Index selecting Baccuhs_NumberUp_1..9); schema also has ResolvedStepSound/Duration/WaitForFade/MaxStepSounds."],
        evidence=["ctor 0x144d69380: +0x98=1.0f, +0x9c=1, +0xb0=9", "Execute 0x144d69520 (313 B)"]),
    "ShowBoardPlayerAlcoholMaxPreview": dict(
        av_kind="audio", channels=["se"], action="preview_countup",
        ctor="0x144d716a0", vtable="0x1478801e0", execute="0x144d717a0",
        helpers={"slot85_cancel": "0x144d71720"},
        defaults={"Duration": 1.0, "StepSound": None, "MaxStepSounds": 9},
        property_offsets={"Duration": "0x98 (float32)", "StepSound": "0xa0 (InstancedStruct 16B)",
                          "MaxStepSounds": "0xb0 (int32)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=["Ctor 0x144d716a0 defaults: Duration=1.0s, MaxStepSounds=9, StepSound empty InstancedStruct.",
               "1 export CS_EVENT_END08_00 sets StepSound=/Game/Bacchus/Audio/SE/SoundCue/SC_MainGame_Board_Count_Up."],
        evidence=["ctor 0x144d716a0: +0x98=1.0f, +0xb0=9", "Execute 0x144d717a0 (130 B)"]),
    "VanishActor": dict(
        av_kind="audio", channels=["se"], action="vanish",
        ctor="0x144d632b0", vtable="0x147890ff8", execute="0x144d639b0",
        helpers={"slot85": "0x144d635b0", "slot86": "0x144d64090"},
        defaults={"Name": "", "FrameScales": [], "FrameLifts": [], "LiftUnit": 30.0, "FrameRate": 24.0,
                  "FadeParameter": "", "DestroyAtEnd": True, "Wait": True, "SE": None},
        property_offsets={"Name": "0x98 (FName)", "LiftUnit": "0xc0 (float32)", "FrameRate": "0xc4 (float32)",
                          "FadeParameter": "0xc8 (FName)", "DestroyAtEnd": "0xd0 (bool8)", "Wait": "0xd1 (bool8)",
                          "SE": "0xd8 (InstancedStruct 16B)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=["Ctor 0x144d632b0 layout follows schema order: Name FName +0x98 (zero), FrameScales TArray +0xa0 (empty), FrameLifts TArray +0xb0 (empty), LiftUnit +0xc0=30.0f, FrameRate +0xc4=24.0f, FadeParameter FName +0xc8 (zero), DestroyAtEnd +0xd0=true, Wait +0xd1=true (word +0xd0=0x101), SE InstancedStruct +0xd8 (empty).",
               "1 export CS_EVENT_GoddessFragment_00 sets Name=GoddessFragment, SE=/Game/Bacchus/Audio/SE/SelectGlass (exact wave asset); Wait/DestroyAtEnd keep defaults true.",
               "Execute 0x144d639b0 (205 B) plays the vanish animation and SE at vanish start/end (exact SE call site not instruction-traced; partial)."],
        evidence=["ctor 0x144d632b0: arrays +0xa0/+0xb0 zeroed; +0xc0=0x41f00000 (30.0f); +0xc4=0x41c00000 (24.0f); +0xc8/+0xcc=0; word +0xd0=0x101; InstancedStruct init +0xd8",
                  "Execute 0x144d639b0; script property SE"]),
    "WaitPickKeyItems": dict(
        av_kind="audio", channels=["se"], action="pick_key_items",
        ctor="0x144d76870", vtable="0x147892fe8", execute="0x144d77b90",
        helpers={"slot85_cleanup": "0x144d76a10"},
        defaults={"Items": [], "MoveTime": 0.35, "HoverScale": 1.15, "AppearTime": 1.1,
                  "AppearOffset": {"x": 0.0, "y": 0.0, "z": -8.0}, "AppearStartScale": 1.0,
                  "AppearInterval": 0.15, "AppearStyle": "EBCS_ChobiKeyAppearStyle::Drop", "DropHeight": 8.2,
                  "DropHoldTime": 0.083333, "DropTime": 0.0,
                  "DropStretch": {"x": 1.0, "y": 0.88, "z": 1.04},
                  "LandSquash": {"x": 1.0, "y": 1.08, "z": 0.95}, "LandSquashTime": 0.083333,
                  "DropSE": None, "ShowInfo": True, "PickSE": None},
        property_offsets={"Items": "0x98 (TArray 16B)", "MoveTime": "0xa8 (float32)", "HoverScale": "0xac (float32)",
                          "AppearTime": "0xb0 (float32)", "AppearOffset": "0xb8 (Vector double 24B)",
                          "AppearStartScale": "0xd0 (float32)", "AppearFadeParameter": "0xd4 (FName)",
                          "AppearInterval": "0xdc (float32)", "AppearStyle": "0xe0 (enum byte)",
                          "DropHeight": "0xe4 (float32)", "DropHoldTime": "0xe8 (float32)", "DropTime": "0xec (float32)",
                          "DropStretch": "0xf0 (Vector double 24B)", "LandSquash": "0x108 (Vector double 24B)",
                          "LandSquashTime": "0x120 (float32)", "DropSE": "0x128 (InstancedStruct) -> resolved ptr stored +0x160",
                          "ShowInfo": "0x138 (bool8)", "PickSE": "0x140 (InstancedStruct) -> resolved ptr stored +0x158",
                          "SelectionSubsystem": "0x150", "ResolvedPickSE": "0x158", "ResolvedDropSE": "0x160",
                          "KeyInfoWidget": "0x168"},
        confidence="confirmed_exe_ctor_defaults",
        rules=["Ctor 0x144d76870 layout follows schema order: Items TArray +0x98 (empty); MoveTime +0xa8=0.35f; HoverScale +0xac=1.15f; AppearTime +0xb0=1.1f; AppearOffset (+0xb8, double Vector) = (0.0, 0.0, -8.0); AppearStartScale +0xd0=1.0f; AppearFadeParameter FName +0xd4 (FName init 0x141304720); AppearInterval +0xdc=0.15f; AppearStyle +0xe0=0 (Drop); DropHeight +0xe4=8.2f; DropHoldTime +0xe8=0.083333f; DropTime +0xec=0.0f; DropStretch (+0xf0, double Vector) = (1.0, 0.88, 1.04); LandSquash (+0x108, double Vector) = (1.0, 1.08, 0.95); LandSquashTime +0x120=0.083333f; DropSE InstancedStruct +0x128 (empty); ShowInfo +0x138=true; PickSE InstancedStruct +0x140 (empty).",
               "Execute 0x144d77b90 resolves PickSE (+0x140) via 0x144484390 into ResolvedPickSE +0x158 and DropSE (+0x128) into ResolvedDropSE +0x160 at the start; helper slot85 0x144d76a10 is cleanup.",
               "2 exports (CS_EVENT_110_00 and CS_EVENT_GoddessFragment_00) set DropSE=/Game/Bacchus/Audio/SE/PutGlass and PickSE=/Game/Bacchus/Audio/SE/RewardKey (both also serialize the timing/style properties); exact playback trigger inside the 626-byte Execute is not fully traced (partial)."],
        evidence=["ctor 0x144d76870: +0xa8=0x3eb33333 (0.35f); +0xac=0x3f933333 (1.15f); +0xb0=0x3f8ccccd (1.1f); +0xb8/+0xc0=0, +0xc8=0xc020000000000000 (double -8.0); +0xd0=0x3f800000 (1.0f); +0xdc=0x3e19999a (0.15f); +0xe0=0; +0xe4=0x41033333 (8.2f); +0xe8 qword=0x3daaaaab; double vectors +0xf0/+0xf8/+0x100 and +0x108/+0x110/+0x118; +0x120=0x3daaaaab; InstancedStruct init +0x128; +0x138=1; InstancedStruct init +0x140",
                  "Execute 0x144d77b90: +0x140 resolve -> +0x158 at 0x144d77d73, +0x128 resolve -> +0x160 at 0x144d77ded"]),
    "PlayFamAnim": dict(
        av_kind="fam", channels=["fam_anim"], action="play",
        ctor="0x144d6a120", vtable="0x147872b68", execute="0x144d6a3b0",
        helpers={"cleanup": "0x144d6a1e0", "slot85_stop_cancel": "0x144d6a180", "slot92_timeout": "0x144d6a6e0",
                 "play_by_tag": "0x144daf560", "play_by_asset": "0x144daf620", "stop_handle": "0x144dae1b0"},
        defaults={"Anim": None, "Wait": True, "MaxWaitSeconds": 30.0, "HoldFirstFrame": 0.0},
        property_offsets={"Anim": "0x98 (InstancedStruct 16B)", "Wait": "0xa8 (bool8)",
                          "MaxWaitSeconds": "0xac (float32)", "HoldFirstFrame": "0xb0 (float32)",
                          "AnimationProxy": "see schema (ObjectProperty)", "handle": "0xb8", "state": "0xc0/+0xc1"},
        confidence="confirmed_exe",
        rules=[
            "Ctor defaults: Wait=true, MaxWaitSeconds=30.0s, HoldFirstFrame=0.0.",
            "Execute 0x144d6a3b0 calls cleanup 0x144d6a1e0, clears +0xc0; gets world/subsystem 0x144d56c10; requires both InstancedStruct type (+0xa0) and data (+0x98) non-null.",
            "If Anim data class == 0x14447cc20 (GameplayTag type): reads tag from +0xa0 and calls 0x144daf560(this, tag, 0) (play by tag -> chooser selection at runtime). Else resolves via class 0x144ce4430 + 0x144484390 and calls 0x144daf620(this, asset, 0) (play by asset).",
            "Stores returned handle rax -> +0xb8; null -> false. Calls handle vtable+0x2e8(this,handle); sets active +0xc0=1, +0xc1=Wait; starts timer 0x144d563d0(this, xmm1) where if MaxWaitSeconds>0 && Wait: xmm1 = max(0,HoldFirstFrame) + MaxWaitSeconds, else xmm1 = MaxWaitSeconds.",
            "Binds \"HandlePlayed\" at [handle+0x30] and \"HandleFinished\" at [handle+0x58]; calls handle vtable+0x2a0 to start; returns true.",
            "Slot85 0x144d6a180: if active && wait, clears active, calls 0x144dae1b0(handle) stop/cancel, cleanup, timer cancel 0x144d563a0. Slot92 0x144d6a6e0: clears active; if wait calls 0x144dae1b0(handle); cleanup; finish 0x144d56700.",
            "388 serialized Anim references resolve either by Path to fam_runtime_manifest.animations (388 package paths) or by Tag (16 distinct Bacchus.Anim.Fam.MainGame.* tags) to chooser rows/subtables.",
        ],
        evidence=["ctor 0x144d6a120: +0xa8=1, +0xac=0x41f00000 (30.0f), +0xb0=0.0f, +0xc0 word=0x100",
                  "Execute 0x144d6a3b0 (539 B); helpers 0x144d6a180/0x144d6a6e0; strings \"HandlePlayed\", \"HandleFinished\""]),
    "PlaySearchFamAnim": dict(
        av_kind="fam", channels=["fam_anim"], action="play_search",
        ctor="0x144d6c510", vtable="0x147874bb8", execute="0x144d6c540",
        helpers={"base_execute": "0x144d6a3b0"},
        defaults={"Anim": None, "Wait": True, "MaxWaitSeconds": 30.0, "HoldFirstFrame": 0.0},
        property_offsets={"Anim": "0x98 (InstancedStruct 16B)", "Wait": "0xa8 (bool8)", "MaxWaitSeconds": "0xac (float32)", "HoldFirstFrame": "0xb0 (float32)"},
        confidence="confirmed_exe",
        rules=["Ctor 0x144d6c510 wraps base PlayFamAnim ctor 0x144d6a120 with vt 0x147874bb8 (same defaults).",
               "Execute 0x144d6c540 checks world via 0x144d56740 -> 0x144d573c0 then tail-jumps to base Execute 0x144d6a3b0."],
        evidence=["ctor 0x144d6c510 (33 B); Execute 0x144d6c540 (52 B) jmp 0x144d6a3b0"]),
    "PlayFamAnimNoVoice": dict(
        av_kind="fam", channels=["fam_anim"], action="play_no_voice",
        ctor="0x144d6b7c0", vtable="0x147872ec0", execute="0x144d6a3b0",
        helpers={"base_execute": "0x144d6a3b0"},
        defaults={"Anim": None, "Wait": True, "MaxWaitSeconds": 30.0, "HoldFirstFrame": 0.0, "NoAnimationObjects": False,
                  "PlayerAnim": None, "PlayerAnimMaxFrame": 0, "PlayerAnimAutoRemove": True, "CameraOffsetOnPlay": False,
                  "CameraOffset": {"x": 0.0, "y": 0.0, "z": 0.0}, "Script": None},
        property_offsets={"Anim": "0x98 (InstancedStruct 16B)", "Wait": "0xa8 (bool8)",
                          "MaxWaitSeconds": "0xac (float32)", "HoldFirstFrame": "0xb0 (float32)",
                          "NoAnimationObjects": "0xc8 (bool8)", "PlayerAnim": "0xd0 (InstancedStruct 16B)",
                          "PlayerAnimMaxFrame": "0xe0 (int32)", "PlayerAnimAutoRemove": "0xe4 (bool8)",
                          "CameraOffsetOnPlay": "0xe5 (bool8)", "CameraOffset": "0xe8 (Vector double 24B)",
                          "Script": "0x100 (InstancedStruct 16B)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=["Ctor 0x144d6b7c0 calls base PlayFamAnim ctor 0x144d6a120 then sets vt 0x147872ec0 and derived fields: NoAnimationObjects +0xc8=0, PlayerAnim InstancedStruct +0xd0 (empty), PlayerAnimMaxFrame +0xe0=0, PlayerAnimAutoRemove +0xe4=true, CameraOffsetOnPlay +0xe5=false, CameraOffset +0xe8=(0.0,0.0,0.0) (double Vector), Script InstancedStruct +0x100 (empty). Inherits Execute 0x144d6a3b0.",
               "6 exports; Script property on 4 resolves to EventScripts CS_EVENT_110_03 x2, CS_FamAnim_Win_00, CS_Search_BarDrink_DrinkVoice (embedded/side script reference)."],
        evidence=["ctor 0x144d6b7c0: call 0x144d6a120; +0xc8=0; InstancedStruct +0xd0; +0xe0=0; word +0xe4=1; movups +0xe8 from 0x14862d270 (0.0,0.0), movsd +0xf8 from 0x14862d280 (0.0); InstancedStruct +0x100; word +0x110=0",
                  "schema BCS_ChobiCommand_PlayFamAnimNoVoice own props"]),
    "PlayFamAnimKeepCamera": dict(
        av_kind="fam", channels=["fam_anim"], action="play_keep_camera",
        ctor="0x144d6a900", vtable="0x1478731b8", execute="0x144d6a3b0",
        helpers={"slot21": "0x144d6aba0", "slot85_override": "0x144d6a980", "slot92_override": "0x144d6b130", "base_execute": "0x144d6a3b0"},
        defaults={"Anim": None, "Wait": True, "MaxWaitSeconds": 30.0, "HoldFirstFrame": 0.0, "NoAnimationObjects": False,
                  "PlayerAnim": None, "PlayerAnimMaxFrame": 0, "PlayerAnimAutoRemove": True, "CameraOffsetOnPlay": False,
                  "CameraOffset": {"x": 0.0, "y": 0.0, "z": 0.0}, "Script": None},
        property_offsets={"Anim": "0x98 (InstancedStruct 16B)", "Wait": "0xa8 (bool8)",
                          "MaxWaitSeconds": "0xac (float32)", "HoldFirstFrame": "0xb0 (float32)",
                          "NoAnimationObjects": "0xc8 (bool8)", "PlayerAnim": "0xd0 (InstancedStruct 16B)",
                          "PlayerAnimMaxFrame": "0xe0 (int32)", "PlayerAnimAutoRemove": "0xe4 (bool8)",
                          "CameraOffsetOnPlay": "0xe5 (bool8)", "CameraOffset": "0xe8 (Vector double 24B)",
                          "Script": "0x100 (InstancedStruct 16B)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=["Ctor 0x144d6a900 calls PlayFamAnimNoVoice ctor 0x144d6b7c0 then sets vt 0x1478731b8 and zeroes three qwords at +0x118/+0x120/+0x128 (keep-camera state); inherits all NoVoice defaults including PlayerAnimAutoRemove=true.",
               "2 exports in CS_Search_BarDrink set PlayerAnim=T2DArray_Player_Drink, PlayerAnimMaxFrame=35, Script=CS_Search_BarDrink_CheersVoice or DrinkVoice."],
        evidence=["ctor 0x144d6a900: call 0x144d6b7c0; +0x118/+0x120/+0x128=0", "vtable 0x1478731b8 slot +0x2a0 = Execute 0x144d6a3b0"]),
    "PlayFamTrickCutIn": dict(
        av_kind="fam", channels=["fam_trick_cutin"], action="play",
        ctor="0x144d6c0e0", vtable="0x147873888", execute="0x144d6c2b0",
        helpers={"asset_class": "0x144d01cd0", "resolve_asset": "0x144484390"},
        defaults={"Table": None},
        property_offsets={"Table": "0x98 (InstancedStruct 16B)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=["Execute 0x144d6c2b0 (137 B) resolves Table InstancedStruct (/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamTrickCutIn) via class 0x144d01cd0 + 0x144484390; 1 export CS_Battle_FamRule_CutIn.",
               "Data asset holds 9 cut-in flipbooks (Bottle/Rule/Card + 6 doubles) and flow script CS_Battle_FamRule_CutIn plays fullscreen movie T_FAM_RULE_CUTIN (ChromaKey=true, Wait=false) + FemmeTrick_* sounds."],
        evidence=["ctor 0x144d6c0e0; Execute 0x144d6c2b0; extracted/data/fam_trick_cutin.json; fam_runtime_manifest.trick"]),
    "PreloadFamTrickCutIn": dict(
        av_kind="fam", channels=["fam_trick_cutin"], action="preload",
        ctor="0x144d6c8b0", vtable="0x147875ef0", execute="0x144d6c8e0",
        helpers={},
        defaults={"Table": None},
        property_offsets={"Table": "0x98 (InstancedStruct 16B)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=["1 export CS_Battle_FamRule_Suggest preloads DA_FamTrickCutIn; Execute 0x144d6c8e0 (144 B) resolves Table asset (partial)."],
        evidence=["ctor 0x144d6c8b0; Execute 0x144d6c8e0"]),
    "PreloadFamAnim": dict(
        av_kind="fam", channels=["fam_anim"], action="preload",
        ctor="0x144d6c580", vtable="0x147875bb0", execute="0x144d6c720",
        helpers={"slot85_cancel": "0x144d6c5d0", "slot92_timeout": "0x144d6c870"},
        defaults={"Anim": None},
        property_offsets={"Anim": "0x98 (InstancedStruct 16B)"},
        confidence="confirmed_exe_ctor_defaults",
        rules=["2 exports preload Anim InstancedStruct (Path); Execute 0x144d6c720 (258 B) resolves/preloads and uses timer helpers slot85/92 (partial)."],
        evidence=["ctor 0x144d6c580; Execute 0x144d6c720"]),
})
V["StopFullscreenFlipbook"] = dict(
    av_kind="visual", channels=["fullscreen_flipbook"], action="stop",
    ctor="0x144d8c130", vtable="0x14788fcc8", execute="0x144d8c290",
    helpers={"slot85_cancel": "0x144d8c180", "slot92_timeout": "0x144d8c470",
             "entry_lookup": "0x144ce79b0", "emit_stopped": "0x144d597f0",
             "stop_wait_helper": "0x144d58b50", "delegate_bind": "0x144d80150"},
    defaults={"FadeOut": -1.0, "Wait": False},
    property_offsets={"FadeOut": "0x98 (float32)", "Wait": "0x9c (bool8)",
                      "state": "0xa0 weakptr / 0xa8 handle / 0xb0 id"},
    confidence="confirmed_exe",
    rules=[
        "Ctor 0x144d8c130 defaults: FadeOut=-1.0 (use entry default fade), Wait=false.",
        "Execute 0x144d8c290 clears own weakptr/delegate/id (+0xa0/+0xa8/+0xb0), gets world vtable+0x170 -> flipbook entry map [world+0x9e8] keyed by 0x144ce79b0.",
        "If entry is active or hidden with handle id (+0x11c) nonzero: emits reason \"Stopped\" with FadeOut via 0x144d597f0(entry, FadeOut, \"Stopped\").",
        "If Wait!=0: calls 0x144d58b50(entry, id) and on success stores weak entry, binds callback 0x144d80150 at entry+0x38, starts timer 0x144d563d0(this, 5.0f from .rdata 0x1469698b0) and returns true; otherwise returns false immediately.",
        "Slot85 0x144d8c180 cancels; slot92 0x144d8c470 handles timeout (same pattern as PlayFullscreenFlipbook). 1 export CS_Trick_MadnessBell_Reaction sets no properties (FadeOut=-1, Wait=false).",
    ],
    evidence=["ctor 0x144d8c130: +0x98=0xbf800000 (-1.0f), +0x9c=0, +0xa0/+0xa8=0, +0xb0=0",
              "Execute 0x144d8c290 (415 B): string \"Stopped\" at 0x144d8c388; 0x144d58b50; 0x144d80150; 0x144d563d0"])
V["HideDeathCall"] = dict(
    av_kind="visual", channels=["ending_call"], action="hide_call",
    ctor="0x144d7ee30", vtable="0x147865c98", execute="0x144d7ee70",
    helpers={"slot85_cancel": "0x144d563a0", "world_getter": "0x144d56740",
             "skip_getter": "0x144d56750", "entry_lookup": "0x142f072e0",
             "apply_fade": "0x144d57dc0", "timer_set": "0x144d563d0"},
    defaults={"FadeSeconds": 1.0, "Wait": True},
    property_offsets={"FadeSeconds": "0x98 (float32)", "Wait": "0x9c (bool8)"},
    confidence="confirmed_exe",
    rules=[
        "Ctor 0x144d7ee30 calls base 0x144d56330, sets vtable 0x147865c98, FadeSeconds (+0x98) = 1.0f, Wait (+0x9c) = true.",
        "Execute 0x144d7ee70 (264 B): gets world via vtable+0x170; resolves/validates the current death-call weak handle through 0x144ce5640 and looks up the entry in [world+0x9e8] via 0x142f072e0; returns false when the entry or its +0x38 handle is missing.",
        "If command skip flag 0x144d56750(this) is true, effective fade = 0.0; else effective fade = FadeSeconds (+0x98). Calls 0x144d57dc0(entry, effective_fade) to dismiss the death call.",
        "If Wait (+0x9c) != 0 and effective fade > 0.0, arms timer 0x144d563d0(this, effective_fade) and returns true; otherwise returns false immediately.",
        "Slot85 is base cancel 0x144d563a0. 1 export CS_EVENT_END05_00 export 6 sets no properties (defaults FadeSeconds=1.0, Wait=true).",
    ],
    evidence=[
        "ctor 0x144d7ee30: call 0x144d56330; lea vtable 0x147865c98; mov dword [rbx+0x98]=0x3f800000 (1.0f); mov byte [rbx+0x9c]=1",
        "Execute 0x144d7ee70 (264 B): call [rax+0x170] world; call 0x144ce5640 + weakptr validation; lea rcx,[rsi+0x9e8]; call 0x142f072e0; cmp qword [rax+0x38],0; call 0x144d56750 skip check; movss xmm6,[rdi+0x98] / xorps fallback 0.0; call 0x144d57dc0; cmp byte [rdi+0x9c],0; comiss xmm6,xmm7; jbe return_false; call 0x144d563d0; mov al,1",
        "vtable 0x147865c98 slot84=0x144d7ee70, slot85=0x144d563a0"])
V["HideEnding"] = dict(
    av_kind="visual", channels=["ending_call"], action="hide",
    ctor="0x144d7ef80", vtable="0x147865fc0", execute="0x144d7f010",
    helpers={"slot85_cancel": "0x144d7efc0", "target_subsystem": "0x144cee190",
             "target_lookup": "0x144d61f60", "world_object_lookup": "0x144d61d40",
             "apply_hide": "0x144d99770", "delegate_bind": "0x144485b40",
             "timer_set": "0x144d563d0", "finish_callback": "0x144d7f1f0",
             "base_finish": "0x144d56700"},
    defaults={"FadeSeconds": 0.0, "KeepBackSeconds": 0.0, "Wait": True},
    property_offsets={"FadeSeconds": "0x98 (float32)", "KeepBackSeconds": "0x9c (float32)",
                      "Wait": "0xa0 (bool8)", "state": "0xa8 weakptr / 0xb0 handle id"},
    confidence="confirmed_exe",
    rules=[
        "Ctor 0x144d7ef80 calls base 0x144d56330, sets vtable 0x147865fc0, zeroes FadeSeconds (+0x98) and KeepBackSeconds (+0x9c) as one qword, zeroes state +0xa8/+0xb0, and sets Wait (+0xa0) = true.",
        "Execute 0x144d7f010 (475 B): first unbinds any previous delegate at (+0xa8)+0x380 using handle +0xb0 (0x141176cc0) and clears +0xa8/+0xb0.",
        "Resolves the HideEnding target via 0x144cee190 -> [+0x118] -> [+0x390]/+0x388 and 0x144d61f60(..., \"HideEnding\"), validates it through 0x143dbe0a0, then resolves the world object via vtable+0x170 and 0x144d61d40(world, object, \"HideEnding\") and validates through 0x144ce8290.",
        "Calls 0x144d99770(obj, FadeSeconds (+0x98), KeepBackSeconds (+0x9c)) to hide the ending with those fades. Returns false without calling it if either target/object lookup or validation fails.",
        "If target found, Wait (+0xa0) != 0 and obj+0x3b4 == 0: stores obj at +0xa8, arms timer 0x144d563d0(this, 0.0), binds callback 0x144d7f1f0 at obj+0x380 via 0x144485b40 (handle stored at +0xb0) and returns true; if Wait==0 or obj+0x3b4 != 0 it returns false immediately after apply.",
        "Finish callback 0x144d7f1f0 unbinds the delegate, clears +0xa8/+0xb0 and jumps to base finish 0x144d56700. Slot85 0x144d7efc0 unbinds, clears state and jumps to base cancel 0x144d563a0.",
        "11 exports (CS_Battle_GameOver, CS_EVENT_100_00, CS_EVENT_CHALLENGE_100_00, CS_EVENT_END02/03/05/06/07_01, etc.); script properties FadeSeconds and KeepBackSeconds override ctor defaults when serialized.",
    ],
    evidence=[
        "ctor 0x144d7ef80: call 0x144d56330; mov byte [rbx+0xa0]=1; lea vtable 0x147865fc0; xor eax,eax; mov qword [rbx+0x98]=rax; mov qword [rbx+0xa8]=rax; mov qword [rbx+0xb0]=rax",
        "Execute 0x144d7f010 (475 B): unbind [rbx+0xa8]+0x380 with handle [rbx+0xb0]; call 0x144cee190; [rax+0x118]; [rdx+0x390]; add rdx,0x388; lea r8='HideEnding' at 0x144d7f092; call 0x144d61f60; call 0x143dbe0a0; world via [rax+0x170]; lea r8='HideEnding' at 0x144d7f119; call 0x144d61d40; call 0x144ce8290; movss xmm2,[rbx+0x9c]; movss xmm1,[rbx+0x98]; call 0x144d99770; cmp byte [rbx+0xa0],0 / cmp byte [rdi+0x3b4],0; call 0x144d563d0; call 0x144485b40 (r9=0x144d7f1f0); mov [rbx+0xb0]=handle; return true",
        "Execute alternate/failure paths jump 0x144d7f1de -> xor al,al (return false); slot85 0x144d7efc0 calls 0x141176cc0 then jmp 0x144d563a0; callback 0x144d7f1f0 calls 0x141176cc0 then jmp 0x144d56700",
        "vtable 0x147865fc0 slot84=0x144d7f010, slot85=0x144d7efc0"])


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def norm_logical(p):
    """Normalize an asset path: strip the repeated '.Name' object suffix."""
    if not isinstance(p, str):
        return p
    if "/" not in p:
        return p
    head, tail = p.rsplit("/", 1)
    if "." in tail:
        left, right = tail.split(".", 1)
        if left == right:
            return head + "/" + left
    return p


def norm_num(v):
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, float):
        return round(v, 6)
    if isinstance(v, list):
        return [norm_num(x) for x in v]
    if isinstance(v, dict):
        return {k: norm_num(x) for k, x in v.items()}
    return v


def norm_prop_value(ptype, v):
    if ptype == "StructProperty":
        if isinstance(v, dict) and "instanced_struct" in v:
            props = (v.get("instanced_struct") or {}).get("properties") or {}
            if isinstance(props, dict):
                if isinstance(props.get("Path"), str):
                    return norm_logical(props["Path"])
                if "Tag" in props:
                    t = props["Tag"]
                    if isinstance(t, dict) and isinstance(t.get("TagName"), str):
                        return {"tag": t["TagName"]}
                    if isinstance(t, str):
                        return {"tag": t}
                return {"instanced_struct": norm_num(props)}
        if isinstance(v, dict) and "TagName" in v:
            return {"tag": v["TagName"]}
        return norm_num(v)
    if ptype == "TextProperty":
        if isinstance(v, dict):
            return {k: v.get(k) for k in ("table_id", "key", "history_type") if k in v}
        return v
    if ptype == "FloatProperty":
        try:
            return round(float(v), 6)
        except (TypeError, ValueError):
            return v
    if ptype == "BoolProperty":
        return bool(v)
    if ptype == "NameProperty":
        return "" if v is None else str(v)
    return norm_num(v)


def extract_observed(export):
    out = {}
    for prop in export.get("properties") or []:
        out[prop["name"]] = norm_prop_value(prop.get("type"), prop.get("value"))
    return out


class Resolver:
    def __init__(self, repo: Path):
        self.repo = repo
        self.inputs = {}
        self.input_hashes = {}
        for rel in INPUT_FILES:
            raw = (repo / rel).read_bytes()
            self.input_hashes[rel] = hashlib.sha256(raw).hexdigest()
            self.inputs[rel] = json.loads(raw.decode("utf-8"))

        ac = self.inputs["analysis/audio/audio_cues.json"]
        self.audio_assets = ac["assets"]
        self.audio_by_path = {a["path"]: a for a in self.audio_assets}
        self.audio_by_name = collections.defaultdict(list)
        for a in self.audio_assets:
            self.audio_by_name[a["name"]].append(a)
        af = self.inputs["analysis/audio/audio_fragment.json"]
        self.fragment_entries = af["entries"]
        self.frag_by_path = {e["path"]: e for e in self.fragment_entries}
        self.frag_by_asset_id = {}
        self.frag_by_cat_name = {}
        for e in self.fragment_entries:
            note = e.get("note") or ""
            if note.startswith("asset_id="):
                aid = note[len("asset_id="):]
                self.frag_by_asset_id[aid] = e
                # x02 fragment notes use "<category>/<exact asset name>" (e.g. se/Footstep_Bar_L)
                # while package paths may add a subfolder (SE/Footstep/Footstep_Bar_L).
                parts = aid.split("/", 1)
                if len(parts) == 2:
                    self.frag_by_cat_name[(parts[0].lower(), parts[1].lower())] = e
        ai = self.inputs["analysis/audio/audio_inventory.json"]
        self.inv_by_internal = {}
        self.inv_by_package = {}
        for w in ai["sound_waves"]:
            self.inv_by_internal.setdefault(w.get("internal_path"), w)
            self.inv_by_package.setdefault(w.get("package_path"), w)

        vi = self.inputs["analysis/video/video_inventory.json"]
        self.movies = vi["movies"]
        self.video_by_pkg = {m["movie_package_path"]: m for m in self.movies if m.get("movie_package_path")}
        self.video_by_ref_pkg = collections.defaultdict(list)
        for m in self.movies:
            for rd in m.get("reference_details") or []:
                pkg = rd.get("package")
                if pkg:
                    self.video_by_ref_pkg[pkg].append((m, rd))
        pm = self.inputs["analysis/video/prepared_movies_manifest.json"]
        self.prepared = pm["videos"]
        self.prep_by_filename = {v["filename"].lower(): v for v in self.prepared}
        self.prep_by_src_base = {}
        for v in self.prepared:
            base = (v.get("source_relpath") or "").replace("\\", "/").split("/")[-1].lower()
            self.prep_by_src_base.setdefault(base, v)
        u720 = self.inputs["analysis/video/video_fragment_uniform720.json"]
        self.u720_entries = u720["entries"]
        self.u720_by_path = {e["path"]: e for e in self.u720_entries}
        self.u720_by_index = {}
        for e in self.u720_entries:
            parts = (e.get("note") or "").split()
            if len(parts) >= 4 and parts[0] == "index" and parts[1].isdigit():
                self.u720_by_index[int(parts[1])] = e
        cm = self.inputs["analysis/gameplay/extracted/ui/comic_movies.json"]
        self.comic_assets = cm["assets"]
        self.comic_by_asset = {a["asset"]: a for a in self.comic_assets}

        self.fm = self.inputs["analysis/gameplay/fam_runtime_manifest.json"]
        self.fam_anims = self.fm["animations"]
        self.fam_by_pkg = {a["package_path"]: a for a in self.fam_anims}
        self.media_by_name = {m["name"]: m for m in self.fm["media_sources"]}

        self.fa = self.inputs["analysis/gameplay/fam_animations.json"]
        self.chooser_tables = self.fa["choosers"]["tables"]
        fl = self.inputs["analysis/flipbooks/flipbook_manifest.json"]
        self.flipbooks = fl["flipbooks"]
        self.flip_by_path = {f["asset_path"]: f for f in self.flipbooks}
        self.flip_by_name = {f["asset_name"]: f for f in self.flipbooks}

        da = self.inputs["analysis/gameplay/data_assets.json"]
        self.da_by_path = {x["asset_path"]: x for x in da["inventory"]}
        self.da_dirindex = set(da.get("directory_index_sorted_paths") or [])
        self.da_dirindex_lower = {p.lower(): p for p in self.da_dirindex}
        self.staff_by_name = {a["name"]: a for a in self.inputs["analysis/gameplay/extracted/ui/staff_rolls.json"]["assets"]}
        self.trick_data = self.inputs["analysis/gameplay/extracted/data/fam_trick_cutin.json"]

        self.sb = self.inputs["analysis/gameplay/story_bundle.json"]
        self.scripts = self.sb["assets"]
        self.script_by_basename = {a["basename"]: a for a in self.scripts}
        self.script_by_asset_path = {a["asset_path"]: a for a in self.scripts}

        self._build_chooser_index()

    def _fam_primary_content(self, anim):
        """Return (sha256, kind, media_or_flip_summary) for a fam animation."""
        if not anim:
            return None, None, None
        ms = anim.get("media_source")
        if ms and ms in self.media_by_name:
            m = self.media_by_name[ms]
            return m.get("sha256"), "media_mp4", {
                "name": m.get("name"), "mp4_filename": m.get("mp4_filename"), "file_path": m.get("file_path"),
                "sha256": m.get("sha256"), "bytes": m.get("bytes"), "width": m.get("width"),
                "height": m.get("height"), "fps": m.get("fps"), "frame_count": m.get("frame_count"),
                "duration_seconds": m.get("duration_seconds"), "has_audio": m.get("has_audio"),
                "audio_streams": m.get("audio_streams"), "ps4_action": m.get("ps4_action"),
            }
        fb = anim.get("flipbook")
        if isinstance(fb, dict):
            front = fb.get("front")
            back = fb.get("back")
            f_front = self.flip_by_name.get(front) if front else None
            f_back = self.flip_by_name.get(back) if back else None
            f = f_front or f_back
            if f:
                return (f.get("source") or {}).get("webp_sha256"), "flipbook_webp", {
                    "front_name": front, "back_name": back,
                    "front_sha256": ((f_front or {}).get("source") or {}).get("webp_sha256"),
                    "back_sha256": ((f_back or {}).get("source") or {}).get("webp_sha256"),
                    "front_frames": fb.get("front_frames"), "back_frames": fb.get("back_frames"),
                    "front_duration_seconds": fb.get("front_duration_seconds"),
                    "back_duration_seconds": fb.get("back_duration_seconds"),
                    "loop": fb.get("loop"), "loop_source": "data_asset_flipbook_properties",
                    "asset_name": f.get("asset_name"), "asset_path": f.get("asset_path"),
                    "fps": f.get("fps"), "frame_count": f.get("frame_count"),
                    "duration_ms": f.get("duration_ms"), "duration_seconds": f.get("duration_seconds"),
                    "source_webp_sha256": (f.get("source") or {}).get("webp_sha256"),
                    "source_webp_bytes": (f.get("source") or {}).get("webp_bytes"),
                }
        elif fb:
            f = self.flip_by_name.get(fb)
            if f:
                return (f.get("source") or {}).get("webp_sha256"), "flipbook_webp", {
                    "name": f.get("asset_name"), "asset_path": f.get("asset_path"), "fps": f.get("fps"),
                    "frame_count": f.get("frame_count"), "duration_ms": f.get("duration_ms"),
                    "duration_seconds": f.get("duration_seconds"), "loop": f.get("loop"),
                    "source_webp_sha256": (f.get("source") or {}).get("webp_sha256"),
                    "source_webp_bytes": (f.get("source") or {}).get("webp_bytes"),
                }
        return None, None, None

    def _build_chooser_index(self):
        self.chooser_rows_by_tag = collections.defaultdict(list)
        self.chooser_catalog = {}
        for tn, tb in sorted(self.chooser_tables.items()):
            root = tb.get("root") or {}
            for row in root.get("rows") or []:
                tags = ((row.get("cells") or {}).get("tags") or {}).get("tags") or []
                for rt in tags:
                    self.chooser_rows_by_tag[rt].append({
                        "table": tn, "row_index": row.get("row_index"), "tag": rt,
                        "result": row.get("result"), "result_kind": row.get("result_kind"),
                        "result_path": row.get("result_path"),
                    })
            cat_tables = {}
            for sn, st in sorted((tb.get("subtables") or {}).items()):
                rows = st.get("rows") or [] if isinstance(st, dict) else []
                cand = []
                seen = set()
                for r in rows:
                    rp = r.get("result_path") or r.get("result")
                    if rp in seen:
                        continue
                    seen.add(rp)
                    anim = self.fam_by_pkg.get(rp)
                    sha, hkind, _ = self._fam_primary_content(anim)
                    cand.append({
                        "name": r.get("result") or (anim or {}).get("name") or rp,
                        "package_path": rp, "result_kind": r.get("result_kind"),
                        "exists_in_manifest": anim is not None,
                        "sha256": sha, "hash_kind": hkind,
                    })
                cat_tables[sn] = {
                    "table": tn, "subtable": sn, "row_count": len(rows),
                    "candidate_count": len(cand), "candidates": cand,
                }
            self.chooser_catalog[tn] = cat_tables

    # ---------------- audio ----------------
    def resolve_audio(self, logical, role=None, voice_link=None):
        logical = norm_logical(logical)
        asset = self.audio_by_path.get(logical)
        if asset is None:
            return {
                "role": role, "logical_path": logical, "kind": "audio", "status": "unresolved",
                "resolution": "not_found_in_audio_cues",
                "blockers": ["Audio asset path is not present in analysis/audio/audio_cues.json assets."],
            }
        if asset.get("kind") == "sound_cue":
            cue = asset.get("cue") or {}
            members = []
            seen = set()
            member_paths = list(cue.get("all_waves") or [])
            for ref in cue.get("exact_wave_refs") or []:
                if ref not in member_paths:
                    member_paths.append(ref)
            for g in cue.get("inferred_numbered_groups") or []:
                for ref in g.get("members") or []:
                    if ref not in member_paths:
                        member_paths.append(ref)
            for w in member_paths:
                if w in seen:
                    continue
                seen.add(w)
                members.append(self.resolve_audio(w, role="cue_member"))
            all_ok = bool(members) and all(m.get("status") == "resolved" for m in members)
            groups = [{
                "base_package_path": g.get("base_package_path"),
                "occurrences": g.get("occurrences"),
                "member_count": len(g.get("members") or []),
                "members": g.get("members") or [],
            } for g in (cue.get("inferred_numbered_groups") or [])]
            ref = {
                "role": role, "logical_path": asset["path"], "kind": "audio_sound_cue",
                "status": "resolved" if all_ok else ("partial" if members else "unresolved"),
                "resolution": "audio_cues.assets sound_cue -> cue graph member waves",
                "asset_name": asset["name"], "category": asset["category"], "family": asset.get("family"),
                "sound_class": asset.get("sound_class"), "uasset_rel": asset["rel"],
                "uasset_chunk": (asset.get("uasset") or {}).get("chunk"),
                "uasset_offset": (asset.get("uasset") or {}).get("offset"),
                "uasset_length": (asset.get("uasset") or {}).get("length"),
                "sha256": None, "hash_kind": "members",
                "cue": {
                    "nodes": cue.get("nodes"), "switch_params": cue.get("switch_params"),
                    "exact_wave_refs": cue.get("exact_wave_refs"), "inferred_numbered_groups": groups,
                },
                "members": members,
                "member_sha256s": [m.get("sha256") for m in members],
                "confidence": "confirmed_asset",
            }
            if cue.get("switch_params"):
                ref["selection"] = {
                    "rule": "SoundCue SoundNodeSwitch selects a member wave at runtime; script serializes only the SoundCue asset, not the switch index.",
                    "switch_params": cue.get("switch_params"),
                    "switch_param_value_in_script": None,
                    "confidence": "context_dependent",
                }
            else:
                ref["selection"] = {"rule": "SoundCue exact wave references (no switch params).", "confidence": "confirmed_asset"}
            if voice_link:
                ref["voice_link"] = voice_link
            return ref
        # sound_wave / other audio asset
        frag = None
        frag_path = None
        asset_id = None
        if isinstance(asset.get("path"), str) and asset["path"].startswith("/Game/Bacchus/Audio/"):
            asset_id = asset["path"][len("/Game/Bacchus/Audio/"):].lower()
            frag_path = "audio/" + asset_id
            frag = self.frag_by_path.get(frag_path)
            if frag is None:
                frag = self.frag_by_asset_id.get(asset_id)
            if frag is None and asset.get("category") and asset.get("name"):
                frag = self.frag_by_cat_name.get((str(asset["category"]).lower(), str(asset["name"]).lower()))
        wave = self.inv_by_internal.get(asset["path"]) or self.inv_by_package.get(asset.get("rel"))
        ref = {
            "role": role, "logical_path": asset["path"], "kind": "audio_wave",
            "status": "resolved" if frag else "partial",
            "resolution": "audio_cues.assets path + audio_fragment entry (audio/<id>)",
            "asset_name": asset["name"], "category": asset["category"], "family": asset.get("family"),
            "sound_class": asset.get("sound_class"), "uasset_rel": asset["rel"],
            "uasset_chunk": (asset.get("uasset") or {}).get("chunk"),
            "uasset_offset": (asset.get("uasset") or {}).get("offset"),
            "uasset_length": (asset.get("uasset") or {}).get("length"),
            "fragment_path": frag.get("path") if frag else frag_path,
            "fragment_source": frag.get("source") if frag else None,
            "sha256": frag.get("sha256") if frag else None, "hash_kind": "pcm_s16le" if frag else None,
            "raw_size": frag.get("raw_size") if frag else None, "format": frag.get("format") if frag else None,
            "duration_ms": (frag.get("meta") or {}).get("duration_ms") if frag else None,
            "sample_rate": (frag.get("meta") or {}).get("sample_rate") if frag else None,
            "channels": (frag.get("meta") or {}).get("channels") if frag else None,
            "loop": (frag.get("meta") or {}).get("loop") if frag else None,
            "confidence": "confirmed_asset",
        }
        if asset.get("ubulk"):
            ub = asset["ubulk"]
            ref["ubulk"] = {"chunk": ub.get("chunk"), "offset": ub.get("offset"), "length": ub.get("length"),
                            "stored_bytes": ub.get("stored_bytes"), "block_count": ub.get("block_count")}
        if wave:
            abeu = wave.get("abeu") or {}
            ref["wave_meta"] = {
                "duration_s": wave.get("duration_s"), "sample_rate": abeu.get("sample_rate"),
                "channels": abeu.get("channels"), "frames": abeu.get("frames"), "flags": abeu.get("flags"),
                "streaming_chunks": wave.get("streaming_chunks"), "streaming_bytes": wave.get("streaming_bytes"),
            }
        if frag is None and asset.get("kind") == "sound_wave":
            ref.setdefault("blockers", []).append("No audio_fragment entry for sound_wave asset (PCM hash missing).")
        if voice_link:
            ref["voice_link"] = voice_link
            ref["confidence"] = voice_link.get("confidence", ref["confidence"])
        return ref

    def resolve_voice_key(self, key, table_id, role="Voice", note=None):
        logical = "/Game/Bacchus/Audio/Voice/" + key
        link = {
            "method": "text_key_name_convention",
            "text_table": table_id, "text_key": key,
            "lookup_path": logical,
            "confidence": "hypothesis_name_convention",
            "exe_lookup_proven": False,
            "note": note or ("Exact StringTableEntry key matches /Game/Bacchus/Audio/Voice/<key> by name across the corpus; "
                             "the auto-voice lookup path inside the Dialogue/ShowEnding handlers was not fully proven instruction-by-instruction."),
        }
        if logical in self.audio_by_path:
            return self.resolve_audio(logical, role=role, voice_link=link)
        return {
            "role": role, "logical_path": logical, "kind": "voice_key_candidate", "status": "unresolved",
            "resolution": "text_key_name_convention_not_found", "voice_link": link,
            "confidence": "blocker",
            "blockers": [f"No /Game/Bacchus/Audio/Voice/{key} asset exists for text key {table_id}.{key}."],
        }

    def resolve_voice_effect_profile(self, profile, role="Profile"):
        cands = [a for a in self.audio_assets if a.get("category") == "voiceeffect" and profile and profile.lower() in a["name"].lower()]
        if not cands:
            return {
                "role": role, "logical_path": profile, "kind": "voice_effect_profile", "status": "unresolved",
                "resolution": "profile_not_matched", "confidence": "blocker",
                "blockers": [f"No voiceeffect preset asset name contains profile {profile!r}."],
            }
        out = []
        for a in cands:
            out.append({
                "logical_path": a["path"], "asset_name": a["name"], "category": a["category"],
                "kind": a.get("kind"), "uasset_rel": a["rel"],
                "uasset_chunk": (a.get("uasset") or {}).get("chunk"),
                "uasset_offset": (a.get("uasset") or {}).get("offset"),
                "uasset_length": (a.get("uasset") or {}).get("length"),
                "sha256": None,
            })
        return {
            "role": role, "logical_path": profile, "kind": "voice_effect_preset_candidates",
            "status": "candidates", "resolution": "name_contains_profile_in_voiceeffect_assets",
            "candidates": out, "candidate_count": len(out), "confidence": "context_dependent",
            "blockers": ["Exe resolves Profile FName via 0x142f072e0; exact mapping of profile 'Abyss' to the 5 SEP_/SMX_VoiceAbyss_* presets is not proven (no content hashes in audio_cues for these preset assets)."],
        }
    # ---------------- video ----------------
    def _find_prepared(self, movie):
        prep = self.prep_by_filename.get((movie["name"] + ".mp4").lower())
        if prep is not None:
            return prep
        pak = (movie.get("pak_path_relative_to_mount") or "").replace("\\", "/")
        if pak:
            prep = self.prep_by_src_base.get(pak.split("/")[-1].lower())
        if prep is not None:
            return prep
        rel = (movie.get("relative_path") or "").replace("\\", "/")
        if rel:
            prep = self.prep_by_src_base.get(rel.split("/")[-1].lower())
        return prep

    def _movie_ref(self, movie, logical, role, via, da_comic=None):
        v = movie.get("video") or {}
        a = movie.get("audio") or {}
        c = movie.get("container") or {}
        prep = self._find_prepared(movie)
        pref = None
        if prep:
            out = prep.get("output") or {}
            inp = prep.get("input") or {}
            pref = {
                "filename": prep.get("filename"), "category": prep.get("category"),
                "source_relpath": prep.get("source_relpath"), "output_relpath": prep.get("output_relpath"),
                "app0_path": prep.get("app0_path"), "ok": prep.get("ok"), "errors": prep.get("errors") or [],
                "bytes": out.get("bytes"), "sha256": out.get("sha256"),
                "width": out.get("width"), "height": out.get("height"),
                "video_codec": out.get("video_codec"), "pix_fmt": out.get("pix_fmt"),
                "fps": out.get("fps"), "nb_frames": out.get("nb_frames"), "duration": out.get("duration"),
                "has_audio": out.get("has_audio"), "audio_codec": out.get("audio_codec"),
                "audio_duration": out.get("audio_duration"), "audio_channels": out.get("audio_channels"),
                "audio_sample_rate": out.get("audio_sample_rate"),
            }
        ref = {
            "role": role, "logical_path": logical, "kind": "video_movie", "status": "resolved",
            "resolution": via, "movie_name": movie["name"], "movie_package_path": movie.get("movie_package_path"),
            "relative_path": movie.get("relative_path"), "category": movie.get("category"),
            "sha256": movie.get("sha256"), "hash_kind": "source_mp4_ftyp_sha256",
            "data_size": movie.get("data_size"), "ftyp": movie.get("ftyp_box"),
            "container_duration_seconds": round(c.get("duration_seconds"), 6) if c.get("duration_seconds") is not None else None,
            "video": {k: v.get(k) for k in ("codec_name", "profile", "level", "width", "height", "pix_fmt",
                                            "r_frame_rate", "avg_frame_rate", "duration_seconds", "nb_frames") if k in v},
            "audio": {k: a.get(k) for k in ("present", "codec_name", "profile", "sample_rate_hz", "channels",
                                            "channel_layout", "bit_rate_bps", "duration_seconds") if k in a},
            "prepared": pref, "confidence": "confirmed_asset",
        }
        # Cross-reference the alternative uniform720 PS4 movie pack fragment (all 85 movies
        # are 1280x720 H.264/AAC and indexed by the same movie_XX index as prepared_movies_manifest).
        u720 = None
        if prep is not None and prep.get("index") in self.u720_by_index:
            u = self.u720_by_index[prep["index"]]
            um = u.get("meta") or {}
            u720 = {
                "path": u.get("path"), "app0_path": "/app0/assets/" + (u.get("path") or ""),
                "source": u.get("source"), "sha256": u.get("sha256"), "raw_size": u.get("raw_size"),
                "storage": u.get("storage"), "residency": u.get("residency"),
                "width": um.get("width"), "height": um.get("height"),
                "video_codec": um.get("video_codec"), "audio_codec": um.get("audio_codec"),
                "has_audio": um.get("has_audio"), "duration_ms": um.get("duration_ms"),
                "fps": um.get("fps"), "note": u.get("note"),
            }
        ref["uniform720"] = u720
        if da_comic:
            fam = (da_comic.get("properties") or {}).get("FamAnimationData") or {}
            opts = fam.get("MediaPlayerOptions") or {}
            ref["da_comic_movie"] = {
                "asset": da_comic.get("asset"), "class_name": da_comic.get("className"),
                "media_source": (fam.get("MediaSource") or {}).get("asset"),
                "tracks": opts.get("Tracks"),
                "media_player_options_keys": sorted(opts.keys()),
            }
        # DA_ComicMovie packages that reference this movie
        da_refs = []
        for pkg, entries in self.video_by_ref_pkg.items():
            for m, rd in entries:
                if m["name"] == movie["name"]:
                    da_refs.append({"package": pkg, "count": rd.get("count"), "matched_paths": rd.get("matched_paths")})
        ref["video_inventory_referenced_by"] = sorted(da_refs, key=lambda x: x["package"] or "")
        if pref is None:
            ref.setdefault("blockers", []).append("Movie found in video_inventory but no prepared_movies_manifest entry matched by filename/source.")
        return ref

    def resolve_movie(self, logical, role="Movie"):
        logical = norm_logical(logical)
        da_comic = self.comic_by_asset.get(logical)
        movie = None
        via = None
        if logical in self.video_by_pkg:
            movie = self.video_by_pkg[logical]
            via = "video_inventory.movie_package_path"
        elif da_comic:
            fam = (da_comic.get("properties") or {}).get("FamAnimationData") or {}
            media = (fam.get("MediaSource") or {}).get("asset")
            if media:
                movie = self.video_by_pkg.get(norm_logical(media))
                via = "comic_movies.json FamAnimationData.MediaSource -> video_inventory.movie_package_path"
        if movie is None and logical.startswith("/Game/"):
            pkg = "Bacchus/" + logical[len("/Game/"):] + ".uasset"
            if pkg in self.video_by_ref_pkg:
                movie, rd = self.video_by_ref_pkg[pkg][0]
                via = "video_inventory.reference_details package match"
        if movie is None:
            return {
                "role": role, "logical_path": logical, "kind": "video_movie", "status": "unresolved",
                "resolution": "movie_not_found", "confidence": "blocker",
                "blockers": ["No movie_inventory entry matches this logical path via direct package, DA_ComicMovie MediaSource, or reference_details."],
            }
        ref = self._movie_ref(movie, logical, role, via, da_comic=da_comic)
        if da_comic:
            ref["da_comic_data_asset"] = self.resolve_data_asset(logical, role="DA_ComicMovie")
        return ref

    # ---------------- flipbooks / data assets / fam ----------------
    def resolve_flipbook(self, logical, role="Flipbook"):
        logical = norm_logical(logical)
        name = logical.rsplit("/", 1)[-1] if isinstance(logical, str) else None
        f = self.flip_by_path.get(logical) or self.flip_by_name.get(name)
        if f is not None:
            src = f.get("source") or {}
            atl = f.get("atlas") or {}
            pages = [{"page": p.get("page"), "sha256": p.get("sha256"), "bytes": p.get("bytes"),
                      "width": p.get("width"), "height": p.get("height"), "codec": p.get("codec")}
                     for p in (atl.get("pages") or [])]
            return {
                "role": role, "logical_path": logical, "kind": "flipbook", "status": "resolved",
                "resolution": "flipbook_manifest.flipbooks asset_path/asset_name",
                "asset_name": f.get("asset_name"), "asset_path": f.get("asset_path"), "category": f.get("category"),
                "group": f.get("group"), "fps": f.get("fps"), "frame_count": f.get("frame_count"),
                "duration_ms": f.get("duration_ms"), "duration_seconds": f.get("duration_seconds"),
                "loop": f.get("loop"), "loop_source": f.get("loop_source"),
                "canvas": f.get("canvas"), "content_rect": f.get("content_rect"),
                "default_material": f.get("default_material"),
                "sha256": src.get("webp_sha256"), "hash_kind": "source_webp_sha256",
                "source_webp_bytes": src.get("webp_bytes"), "source_webp_file": src.get("webp_file"),
                "atlas_page_count": atl.get("page_count"), "atlas_pages": pages,
                "render_hints": f.get("render_hints"), "confidence": "confirmed_asset",
            }
        # fallback: fam_runtime_manifest.flipbooks summary
        for x in self.fm.get("flipbooks") or []:
            if isinstance(x, dict) and x.get("name") == name:
                return {
                    "role": role, "logical_path": logical, "kind": "flipbook", "status": "partial",
                    "resolution": "fam_runtime_manifest.flipbooks (no flipbook_manifest atlas entry)",
                    "asset_name": name, "fps": x.get("fps"), "frame_count": x.get("num_frames"),
                    "duration_seconds": x.get("duration_seconds"), "area": x.get("area"),
                    "confidence": "confirmed_asset",
                    "blockers": ["Flipbook present in fam_runtime_manifest but not in analysis/flipbooks/flipbook_manifest.json; content hash unavailable."],
                }
        return {
            "role": role, "logical_path": logical, "kind": "flipbook", "status": "unresolved",
            "resolution": "flipbook_not_found", "confidence": "blocker",
            "blockers": ["Flipbook not present in flipbook_manifest.json or fam_runtime_manifest.flipbooks."],
        }

    def _data_asset_extra(self, name, logical):
        extra = {}
        if name in self.staff_by_name:
            a = self.staff_by_name[name]
            pr = a.get("properties") or {}
            extra["staff_roll"] = {
                "asset": a.get("asset"), "class_name": a.get("className"),
                "entries_count": len(pr.get("Entries") or []),
                "rows_table": (pr.get("RowsTable") or {}).get("asset"),
                "font_object": (pr.get("FontObject") or {}).get("asset"),
                "target_duration_seconds": pr.get("TargetDurationSeconds"),
                "scroll_speed": pr.get("ScrollSpeed"), "end_hold_seconds": pr.get("EndHoldSeconds"),
                "allow_skip": pr.get("bAllowSkip"), "max_consecutive_blank_rows": pr.get("MaxConsecutiveBlankRows"),
                "property_names": sorted(pr.keys()),
                "audio_property_names": sorted(k for k in pr.keys() if any(t in k.lower() for t in ("sound", "audio", "music", "bgm", "voice", "se"))),
                "note": "BCS_StaffRollDataAsset has no audio/music property; any staff-roll BGM comes from surrounding EventScript PlayBGM commands.",
            }
        if name == "DA_FamTrickCutIn":
            props = {}
            for a in self.trick_data.get("assets") or []:
                if a.get("name") == name:
                    props = a.get("properties") or {}
                    break
            cutins = []
            for c in (self.fm.get("trick") or {}).get("cutins") or []:
                fb = self.resolve_flipbook(c.get("flipbook_path") or c.get("flipbook"), role="cutin_flipbook")
                cutins.append({
                    "enum_key": c.get("enum_key"), "flipbook": c.get("flipbook"),
                    "flipbook_path": norm_logical(c.get("flipbook_path")),
                    "is_double": c.get("is_double"), "num_frames": c.get("num_frames"), "fps": c.get("fps"),
                    "duration_seconds": c.get("duration_seconds"),
                    "flipbook_sha256": fb.get("sha256"), "flipbook_hash_kind": fb.get("hash_kind"),
                })
            sounds = {}
            tr = self.fm.get("trick") or {}
            for label, snd in (tr.get("single_sounds") or {}).items():
                hits = self.audio_by_name.get(snd) or []
                sounds["single_" + label] = self.resolve_audio(hits[0]["path"], role="trick_sound") if hits else {
                    "role": "trick_sound", "logical_path": snd, "status": "unresolved", "kind": "audio_by_name_unresolved"}
            for key in ("combo_then_sound", "combo_else_sound"):
                snd = tr.get(key)
                if snd:
                    hits = self.audio_by_name.get(snd) or []
                    sounds[key] = self.resolve_audio(hits[0]["path"], role="trick_sound") if hits else {
                        "role": "trick_sound", "logical_path": snd, "status": "unresolved", "kind": "audio_by_name_unresolved"}
            extra["fam_trick"] = {
                "flow_script": tr.get("flow_script"), "entry_wait_seconds": tr.get("entry_wait_seconds"),
                "fullscreen_movie": tr.get("fullscreen_movie"),
                "fullscreen_chroma_key": tr.get("fullscreen_chroma_key"),
                "fullscreen_wait": tr.get("fullscreen_wait"),
                "combo_threshold": tr.get("combo_threshold"), "combo_threshold_op": tr.get("combo_threshold_op"),
                "trailing_animation": tr.get("trailing_animation"),
                "flipbooks_property": props.get("Flipbooks"),
                "cutins": cutins, "sounds": sounds,
            }
        return extra

    def resolve_data_asset(self, logical, role="Data", expected_name=None, extra=None):
        logical = norm_logical(logical)
        name = expected_name or (logical.rsplit("/", 1)[-1] if isinstance(logical, str) else None)
        rel = None
        pkg_path = None
        if isinstance(logical, str) and logical.startswith("/Game/"):
            rel = "Bacchus/" + logical[len("/Game/"):] + ".uasset"
            pkg_path = "/Game/" + logical[len("/Game/"):] + ".uasset"
        entry = self.da_by_path.get(pkg_path) if pkg_path else None
        if entry is None and name:
            for x in self.da_by_path.values():
                if x.get("asset_name") == name:
                    entry = x
                    break
        if entry is not None:
            extra2 = self._data_asset_extra(entry.get("asset_name"), entry.get("asset_path"))
            ref = {
                "role": role, "logical_path": logical, "kind": "data_asset", "status": "resolved",
                "resolution": "data_assets.inventory",
                "asset_name": entry.get("asset_name"), "package_path": entry.get("asset_path"),
                "file": entry.get("file"), "tier": entry.get("tier"), "category": entry.get("category"),
                "cooked_class": entry.get("cooked_class"),
                "main_export_public_hash": entry.get("main_export_public_hash"),
                "chunk_index": entry.get("chunk_index"), "chunk_bytes": entry.get("chunk_bytes"),
                "export_count": entry.get("export_count"),
                "cue4parse_property_names": entry.get("cue4parse_property_names"),
                "sha256": None, "hash_kind": "ue_main_export_public_hash_only",
                "confidence": "confirmed_asset",
            }
            ref.update(extra2)
            if extra:
                ref.update(extra)
            return ref
        # directory-index presence without parsed package
        if isinstance(logical, str) and logical.startswith("/Game/"):
            cand_lower = pkg_path.lower() if pkg_path else None
            if pkg_path in self.da_dirindex or (cand_lower and cand_lower in self.da_dirindex_lower):
                ref = {
                    "role": role, "logical_path": logical, "kind": "data_asset", "status": "path_only_unresolved_hash",
                    "resolution": "data_assets.directory_index_sorted_paths",
                    "package_path": self.da_dirindex_lower.get(cand_lower, pkg_path),
                    "sha256": None, "confidence": "blocker",
                    "blockers": ["Package path is listed in data_assets directory_index_sorted_paths, but no parsed inventory entry or content hash exists in committed manifests."],
                }
                if extra:
                    ref.update(extra)
                return ref
        ref = {
            "role": role, "logical_path": logical, "kind": "data_asset", "status": "unresolved",
            "resolution": "data_asset_not_found", "sha256": None, "confidence": "blocker",
            "blockers": ["Logical data asset path not found in data_assets inventory or directory index."],
        }
        if extra:
            ref.update(extra)
        return ref

    def resolve_fam_animation(self, logical, role="Anim"):
        logical = norm_logical(logical)
        anim = self.fam_by_pkg.get(logical)
        if anim is None:
            desc = self.resolve_data_asset(logical, role=role)
            if desc.get("status") != "unresolved":
                desc["kind"] = "fam_animation_unmapped_data_asset"
                desc.setdefault("blockers", []).append("Fam animation path not present in fam_runtime_manifest.animations; resolved only as data asset.")
            return desc
        sha, hkind, media = self._fam_primary_content(anim)
        ref = {
            "role": role, "logical_path": anim["package_path"], "kind": "fam_animation",
            "status": "resolved" if sha else "resolved_path_hash_pending",
            "resolution": "fam_runtime_manifest.animations package_path",
            "asset_name": anim["name"], "package_path": anim["package_path"], "phase": anim.get("phase"),
            "phase_key": anim.get("phase_key"), "variant": anim.get("variant"), "character_type": anim.get("character_type"),
            "sequence_index": anim.get("sequence_index"), "backend": anim.get("backend"),
            "media_source": anim.get("media_source"), "flipbook": anim.get("flipbook"),
            "loop": anim.get("loop"), "loop_source": anim.get("loop_source"), "loop_raw": anim.get("loop_raw"),
            "reopen_on_replay": anim.get("reopen_on_replay"), "duration_seconds": anim.get("duration_seconds"),
            "script": anim.get("script"), "referenced_by_script_path": anim.get("referenced_by_script_path"),
            "sha256": sha, "hash_kind": hkind, "confidence": "confirmed_asset",
        }
        if media:
            if hkind == "media_mp4":
                ref["media"] = media
            elif hkind == "flipbook_webp":
                ref["flipbook_summary"] = media
                fb = anim.get("flipbook")
                if isinstance(fb, dict):
                    if fb.get("front"):
                        ref["flipbook_full"] = self.resolve_flipbook(fb.get("front"), role="fam_flipbook_front")
                    if fb.get("back"):
                        ref["flipbook_back_full"] = self.resolve_flipbook(fb.get("back"), role="fam_flipbook_back")
                else:
                    ref["flipbook_full"] = self.resolve_flipbook(fb, role="fam_flipbook")
        if sha is None:
            ref["blockers"] = ["Fam animation has neither a resolved media source hash nor a flipbook source hash in committed manifests."]
        return ref

    def resolve_fam_tag(self, tag, role="Anim"):
        exact_rows = list(self.chooser_rows_by_tag.get(tag, []))
        parent_rows = []
        for rt, rows in sorted(self.chooser_rows_by_tag.items()):
            if rt != tag and tag.startswith(rt + "."):
                parent_rows.extend(rows)
        uniq_rows = {}
        for r in exact_rows + parent_rows:
            rk = (r["table"], r["row_index"], r.get("result"))
            if rk not in uniq_rows or r["tag"] == tag:
                uniq_rows[rk] = r
        compact_rows = sorted(uniq_rows.values(), key=lambda r: (r["table"], r["row_index"], r["tag"]))
        direct_assets = []
        seen_assets = set()
        chooser_subtables = []
        seen_sub = set()
        for row in compact_rows:
            res = row.get("result") or ""
            if res.startswith("chooser:"):
                sn = res.split(":", 1)[1]
                key = (row["table"], sn)
                if key in seen_sub:
                    continue
                seen_sub.add(key)
                cat = (self.chooser_catalog.get(row["table"]) or {}).get(sn) or {}
                chooser_subtables.append({
                    "table": row["table"], "subtable": sn, "row_index": row["row_index"], "row_tag": row["tag"],
                    "catalog_key": row["table"] + "." + sn, "candidate_count": cat.get("candidate_count", 0),
                    "row_count": cat.get("row_count", 0),
                })
            else:
                rp = norm_logical(row.get("result_path") or "")
                if rp and rp not in seen_assets:
                    seen_assets.add(rp)
                    ar = self.resolve_fam_animation(rp, role="chooser_direct_result")
                    ar["chooser_row"] = {"table": row["table"], "row_index": row["row_index"], "row_tag": row["tag"], "match": "exact" if row["tag"] == tag else "parent"}
                    direct_assets.append(ar)
        if chooser_subtables:
            status = "candidates"
            confidence = "context_dependent"
            resolution = "fam_animations.choosers root row -> subtable (runtime context) / direct row"
        elif direct_assets:
            status = "resolved" if len(direct_assets) == 1 else "candidates"
            confidence = "context_dependent"
            resolution = "fam_animations.choosers root row exact/parent direct asset result"
        else:
            status = "unresolved"
            confidence = "blocker"
            resolution = "fam_tag_not_found_in_chooser_tables"
        ref = {
            "role": role, "logical_path": tag, "kind": "fam_gameplay_tag", "status": status,
            "resolution": resolution, "tag": tag, "confidence": confidence,
            "chooser_rows": compact_rows, "direct_assets": direct_assets,
            "chooser_subtables": chooser_subtables,
            "catalog_keys": sorted({s["catalog_key"] for s in chooser_subtables}),
        }
        if status == "unresolved":
            ref["blockers"] = ["Tag not present as exact or parent row in CT_MovieSource_Fam_V3/_Demo chooser tables."]
        elif chooser_subtables:
            ref["blockers"] = ["Runtime chooser context (DrinkerStatus/PlayerState and subtable columns) selects the concrete Fam animation row; script serializes only the GameplayTag."]
        return ref

    def resolve_script_ref(self, logical, role="Script"):
        logical = norm_logical(logical)
        base = logical.rsplit("/", 1)[-1] if isinstance(logical, str) else None
        a = self.script_by_asset_path.get(logical) or self.script_by_basename.get(base)
        if a:
            canonical = a.get("asset_path") or logical
            ref = {
                "role": role, "logical_path": canonical, "kind": "event_script", "status": "resolved",
                "resolution": "story_bundle.assets asset_path/basename",
                "script_id": a.get("script_id"), "basename": a.get("basename"), "asset_path": a.get("asset_path"),
                "category": a.get("category"), "relative_path": a.get("relative_path"),
                "sha256": a.get("sha256"), "hash_kind": "uasset_sha256", "confidence": "confirmed_asset",
            }
            if canonical != logical:
                ref["reference_token"] = logical
            return ref
        return {
            "role": role, "logical_path": logical, "kind": "event_script", "status": "unresolved",
            "resolution": "script_not_found_in_story_bundle", "confidence": "blocker",
            "blockers": ["Script reference not present in story_bundle.assets."],
        }

    def resolve_other_asset(self, logical, role="Asset"):
        logical = norm_logical(logical)
        if isinstance(logical, str) and logical.startswith("/Game/"):
            if self.flip_by_path.get(logical) or self.flip_by_name.get(logical.rsplit("/", 1)[-1]):
                return self.resolve_flipbook(logical, role=role)
            rel_pkg = "/Game/" + logical[len("/Game/"):] + ".uasset"
            if rel_pkg in self.da_by_path:
                return self.resolve_data_asset(logical, role=role)
            if rel_pkg in self.da_dirindex or rel_pkg.lower() in self.da_dirindex_lower:
                return {
                    "role": role, "logical_path": logical, "kind": "asset_other", "status": "path_only_unresolved_hash",
                    "resolution": "data_assets.directory_index_sorted_paths", "package_path": rel_pkg,
                    "sha256": None, "confidence": "blocker",
                    "blockers": ["Logical asset path exists in the directory index, but its content hash/media metadata is not present in the committed AV manifests."],
                }
        return {
            "role": role, "logical_path": logical, "kind": "asset_other", "status": "path_only_unresolved_hash",
            "resolution": "logical_reference_only", "sha256": None, "confidence": "blocker",
            "blockers": ["Logical path observed in EventScript property; committed AV manifests do not contain a content hash for this asset type."],
        }
AV_PREFIX = "BCS_ChobiCommand_"
AV_COMMANDS = frozenset(V.keys())
FAM_ANIM_COMMANDS = ("PlayFamAnim", "PlaySearchFamAnim", "PlayFamAnimNoVoice", "PlayFamAnimKeepCamera")
FAM_TRICK_COMMANDS = ("PlayFamTrickCutIn", "PreloadFamTrickCutIn")
DIALOGUE_COMMANDS = ("Dialogue", "DialogueNoVoice", "VoiceSyncDialogue", "AcceptDialogue", "ChoiceDialogue")
MOVIE_COMMANDS = ("PlayMovie", "PlayFullscreenMovie", "PlaySkillMovie", "PreloadMovie")
BAD_STATUSES = ("unresolved", "partial", "path_only_unresolved_hash")


def short_command(class_name):
    if isinstance(class_name, str) and class_name.startswith(AV_PREFIX):
        name = class_name[len(AV_PREFIX):]
        if name in AV_COMMANDS:
            return name
    return None


def parse_ref_token(token):
    if isinstance(token, int):
        return token
    if isinstance(token, str) and "#" in token:
        try:
            return int(token.rsplit("#", 1)[1])
        except ValueError:
            return None
    return None


def summarize_ref(ref):
    """Compact per-occurrence reference used in cue_events (full details live in asset tables)."""
    if not isinstance(ref, dict):
        return None
    kind = ref.get("kind")
    out = {
        "role": ref.get("role"), "logical_path": ref.get("logical_path"), "kind": kind,
        "status": ref.get("status"), "resolution": ref.get("resolution"),
        "confidence": ref.get("confidence"),
    }
    for k in ("asset_name", "package_path", "fragment_path", "sha256", "hash_kind", "duration_ms",
              "raw_size", "format", "sample_rate", "channels", "category", "backend", "media_source",
              "flipbook", "fps", "frame_count", "duration_seconds", "uasset_rel", "uasset_chunk",
              "main_export_public_hash", "cooked_class", "script_id", "basename", "relative_path",
              "explicit_voice", "tag", "movie_name", "movie_package_path", "da_comic_movie",
              "reference_token"):
        if k in ref and ref[k] is not None:
            out[k] = ref[k]
    if ref.get("blockers"):
        out["blockers"] = ref["blockers"]
    if ref.get("voice_link"):
        out["voice_link"] = ref["voice_link"]
    if ref.get("selection"):
        out["selection"] = ref["selection"]
    if kind == "audio_wave":
        out["category"] = ref.get("category")
        if ref.get("wave_meta"):
            out["wave_meta"] = ref["wave_meta"]
        if ref.get("ubulk"):
            out["ubulk"] = {k: ref["ubulk"].get(k) for k in ("chunk", "offset", "length", "stored_bytes")}
    elif kind == "audio_sound_cue":
        out["category"] = ref.get("category")
        out["members"] = [{
            "logical_path": m.get("logical_path"), "asset_name": m.get("asset_name"),
            "category": m.get("category"), "status": m.get("status"), "sha256": m.get("sha256"),
            "hash_kind": m.get("hash_kind"), "fragment_path": m.get("fragment_path"),
            "duration_ms": m.get("duration_ms"), "loop": m.get("loop"),
        } for m in (ref.get("members") or [])]
        out["member_sha256s"] = ref.get("member_sha256s")
        if ref.get("cue"):
            out["cue"] = ref["cue"]
    elif kind == "video_movie":
        out["prepared"] = ref.get("prepared")
        if ref.get("uniform720") is not None:
            out["uniform720"] = ref.get("uniform720")
        if ref.get("da_comic_movie"):
            out["da_comic_movie"] = ref["da_comic_movie"]
        if isinstance(ref.get("da_comic_data_asset"), dict):
            da = ref["da_comic_data_asset"]
            out["da_comic_data_asset"] = {k: da.get(k) for k in (
                "logical_path", "status", "asset_name", "package_path", "main_export_public_hash",
                "cooked_class", "chunk_bytes") if k in da}
        v = ref.get("video") or {}
        a = ref.get("audio") or {}
        out["video_meta"] = {k: v.get(k) for k in (
            "codec_name", "profile", "width", "height", "pix_fmt", "r_frame_rate", "avg_frame_rate",
            "nb_frames", "duration_seconds") if k in v}
        out["audio_meta"] = {k: a.get(k) for k in (
            "present", "codec_name", "profile", "channels", "sample_rate_hz", "bit_rate_bps",
            "duration_seconds") if k in a}
    elif kind == "fam_animation":
        if ref.get("media"):
            out["media"] = ref["media"]
        if ref.get("flipbook_summary"):
            out["flipbook_summary"] = ref["flipbook_summary"]
        fb = ref.get("flipbook_full")
        if isinstance(fb, dict):
            out["flipbook_front"] = summarize_ref(fb)
        fb2 = ref.get("flipbook_back_full")
        if isinstance(fb2, dict):
            out["flipbook_back"] = summarize_ref(fb2)
    elif kind == "fam_gameplay_tag":
        out["chooser_rows"] = ref.get("chooser_rows")
        out["chooser_subtables"] = ref.get("chooser_subtables")
        out["catalog_keys"] = ref.get("catalog_keys")
        out["direct_assets"] = [{
            "name": a.get("asset_name"), "package_path": a.get("package_path"),
            "status": a.get("status"), "sha256": a.get("sha256"), "hash_kind": a.get("hash_kind"),
        } for a in (ref.get("direct_assets") or [])]
    elif kind == "flipbook":
        out["atlas_page_count"] = ref.get("atlas_page_count")
        out["atlas_pages"] = [{"page": p.get("page"), "sha256": p.get("sha256"), "bytes": p.get("bytes")}
                              for p in (ref.get("atlas_pages") or [])]
        out["source_webp_bytes"] = ref.get("source_webp_bytes")
        out["loop"] = ref.get("loop")
    elif kind in ("data_asset", "fam_animation_unmapped_data_asset"):
        if ref.get("staff_roll"):
            out["staff_roll"] = ref["staff_roll"]
        if ref.get("fam_trick"):
            ft = dict(ref["fam_trick"])
            ft["sounds"] = {k: summarize_ref(v) for k, v in sorted((ft.get("sounds") or {}).items())}
            ft.pop("flipbooks_property", None)
            out["fam_trick"] = ft
    elif kind in ("voice_effect_preset_candidates", "voice_effect_profile"):
        out["candidates"] = ref.get("candidates")
        out["candidate_count"] = ref.get("candidate_count")
    return out


class AssetAggregator:
    TABLE_BY_KIND = {
        "audio_wave": "audio_waves",
        "voice_key_candidate": "voice_key_candidates",
        "audio_sound_cue": "audio_sound_cues",
        "video_movie": "movies",
        "fam_animation": "fam_animations",
        "fam_animation_unmapped_data_asset": "data_assets",
        "fam_gameplay_tag": "fam_tags",
        "flipbook": "flipbooks",
        "data_asset": "data_assets",
        "event_script": "event_scripts",
        "voice_effect_preset_candidates": "voice_effect_profiles",
        "voice_effect_profile": "voice_effect_profiles",
        "asset_other": "other_assets",
    }

    def __init__(self):
        self.tables = collections.defaultdict(dict)

    def add(self, ref, used_by=None, depth=0):
        if not isinstance(ref, dict) or depth > 4:
            return None
        kind = ref.get("kind")
        if kind == "audio_sound_cue":
            for m in ref.get("members") or []:
                self.add(m, {"sound_cue": ref.get("asset_name") or ref.get("logical_path"), "role": "member"}, depth + 1)
        elif kind == "fam_animation":
            for fbkey, role in (("flipbook_full", "flipbook_front"), ("flipbook_back_full", "flipbook_back")):
                fb = ref.get(fbkey)
                if isinstance(fb, dict):
                    self.add(fb, {"fam_animation": ref.get("asset_name") or ref.get("logical_path"), "role": role}, depth + 1)
        elif kind == "video_movie":
            da = ref.get("da_comic_data_asset")
            if isinstance(da, dict):
                self.add(da, {"da_comic_movie": ref.get("logical_path"), "role": "data_asset"}, depth + 1)
        elif kind == "data_asset":
            ft = ref.get("fam_trick")
            if isinstance(ft, dict):
                for label, sref in sorted((ft.get("sounds") or {}).items()):
                    self.add(sref, {"data_asset": ref.get("asset_name") or ref.get("logical_path"),
                                    "role": "trick_sound:" + label}, depth + 1)
        table = self.TABLE_BY_KIND.get(kind, "other_assets")
        key = ref.get("logical_path") or ref.get("asset_name") or ref.get("package_path") or "?"
        base = json.loads(json.dumps(ref, ensure_ascii=False))
        for fbkey, outkey in (("flipbook_full", "flipbook_full_ref"), ("flipbook_back_full", "flipbook_back_full_ref")):
            if kind == "fam_animation" and fbkey in base:
                fb = base.pop(fbkey)
                base[outkey] = (fb.get("asset_name") or fb.get("logical_path")) if isinstance(fb, dict) else None
        if kind == "video_movie" and "da_comic_data_asset" in base:
            da = base.pop("da_comic_data_asset")
            base["da_comic_data_asset_ref"] = da.get("logical_path")
        vl = base.pop("voice_link", None)
        d = self.tables[table]
        if key not in d:
            e = base
            e["used_by"] = []
            e["occurrence_count"] = 0
            d[key] = e
        e = d[key]
        e["occurrence_count"] += 1
        if used_by and used_by not in e["used_by"]:
            e["used_by"].append(used_by)
        if vl is not None:
            vls = e.setdefault("voice_links", [])
            if vl not in vls:
                vls.append(vl)
        bl = ref.get("blockers") or []
        if bl:
            cur = e.setdefault("blockers", [])
            for b in bl:
                if b not in cur:
                    cur.append(b)
        return key

    def finalize(self):
        out = {}
        for table in sorted(self.tables):
            entries = []
            for key in sorted(self.tables[table]):
                e = self.tables[table][key]
                e["used_by"].sort(key=lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False))
                if "voice_links" in e:
                    e["voice_links"].sort(key=lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False))
                if "blockers" in e:
                    e["blockers"] = sorted(e["blockers"])
                entries.append(e)
            out[table] = entries
        return out


def resolve_event_refs(resolver, command, observed, effective):
    refs = []

    def add(ref, explicit_voice=False):
        if ref is None:
            return
        if explicit_voice:
            ref["explicit_voice"] = True
        refs.append(ref)

    if command in ("PlayBGM", "PlaySE"):
        v = observed.get("Sound")
        if isinstance(v, str) and v:
            add(resolver.resolve_audio(v, role="Sound"))
    elif command in ("CountUpFamAlcoholMax", "ShowBoardPlayerAlcoholMaxPreview"):
        v = observed.get("StepSound")
        if isinstance(v, str) and v:
            add(resolver.resolve_audio(v, role="StepSound"))
    elif command == "WaitPickKeyItems":
        for prop in ("DropSE", "PickSE"):
            v = observed.get(prop)
            if isinstance(v, str) and v:
                add(resolver.resolve_audio(v, role=prop))
    elif command == "VanishActor":
        v = observed.get("SE") or observed.get("Sound")
        if isinstance(v, str) and v:
            add(resolver.resolve_audio(v, role="SE"))
    elif command == "ShowDeathCall":
        v = observed.get("Sound")
        if isinstance(v, str) and v:
            add(resolver.resolve_audio(v, role="Sound"))
    elif command in DIALOGUE_COMMANDS:
        voice = observed.get("Voice")
        explicit = isinstance(voice, str) and bool(voice)
        if explicit:
            add(resolver.resolve_audio(voice, role="Voice"), explicit_voice=True)
        if not explicit and command != "DialogueNoVoice":
            text = observed.get("Text")
            if isinstance(text, dict) and text.get("key"):
                add(resolver.resolve_voice_key(text["key"], text.get("table_id") or "", role="voice_auto_text_key"))
    elif command == "ShowEnding":
        voice = observed.get("Voice")
        if isinstance(voice, dict) and voice.get("key"):
            add(resolver.resolve_voice_key(voice["key"], voice.get("table_id") or "DA_LocalizeTextData_EndingCall", role="Voice"))
    elif command in MOVIE_COMMANDS:
        movie = observed.get("Movie")
        if isinstance(movie, str) and movie:
            add(resolver.resolve_movie(movie, role="Movie"))
        if command == "PlaySkillMovie":
            script = observed.get("Script")
            if isinstance(script, str) and script:
                add(resolver.resolve_script_ref(script, role="Script"))
    elif command == "PlaySequence":
        seq = observed.get("Sequence")
        if isinstance(seq, str) and seq:
            r = resolver.resolve_other_asset(seq, role="Sequence")
            if seq.endswith("/LS_PukePlayer"):
                r["package_path"] = "/Game/Bacchus/Art/LevelSequence/LS_PukePlayer.uasset"
                r["blockers"] = [
                    "LevelSequence package /Game/Bacchus/Art/LevelSequence/LS_PukePlayer.uasset appears only in data_assets.directory_index_sorted_paths; it is absent from data_assets.inventory and committed manifests contain neither its package hash nor its LevelSequence track/audio bindings."]
            add(r)
    elif command == "PlayStaffRoll":
        data = observed.get("Data")
        if isinstance(data, str) and data:
            add(resolver.resolve_data_asset(data, role="Data"))
    elif command in ("PlayFullscreenFlipbook", "StopFullscreenFlipbook", "ShowComicFlipbook"):
        fb = observed.get("Flipbook")
        if isinstance(fb, str) and fb:
            add(resolver.resolve_flipbook(fb, role="Flipbook"))
    elif command in FAM_ANIM_COMMANDS or command == "PreloadFamAnim":
        anim = observed.get("Anim")
        if isinstance(anim, dict) and anim.get("tag"):
            add(resolver.resolve_fam_tag(anim["tag"], role="Anim"))
        elif isinstance(anim, str) and anim:
            add(resolver.resolve_fam_animation(anim, role="Anim"))
        script = observed.get("Script")
        if isinstance(script, str) and script:
            add(resolver.resolve_script_ref(script, role="Script"))
    elif command in FAM_TRICK_COMMANDS:
        table = observed.get("Table")
        if isinstance(table, str) and table:
            add(resolver.resolve_data_asset(table, role="Table"))
    elif command == "SetVoiceEffect":
        profile = observed.get("Profile")
        if isinstance(profile, str) and profile:
            add(resolver.resolve_voice_effect_profile(profile, role="Profile"))
    return refs


def merge_effective(command_spec, observed):
    defaults = command_spec.get("defaults") or {}
    effective = {}
    defaulted = []
    for k in defaults:
        if k in observed:
            effective[k] = observed[k]
        else:
            effective[k] = defaults[k]
            defaulted.append(k)
    for k, v in observed.items():
        if k not in effective:
            effective[k] = v
    return effective, sorted(defaulted)
def build_script_cues(resolver, aggregator):
    cue_events = []
    scripts_index = []
    av_exports_total = 0
    av_exports_visited = 0
    root_match = 0
    root_mismatch = []
    orphan_events = []
    for a in sorted(resolver.scripts, key=lambda x: (x.get("category") or "", x.get("relative_path") or "", x.get("basename") or "")):
        by = {e["export_index"]: e for e in a["exports"]}
        for e in a["exports"]:
            if short_command(e.get("class_name")):
                av_exports_total += 1
        root_idx = a.get("root_export_index")
        root = by.get(root_idx) if root_idx is not None else None
        exec_order = list(a.get("execution_order_export_indices") or [])
        root_refs = (root or {}).get("references") or {}
        root_cmds = [parse_ref_token(t) for t in (root_refs.get("Commands") or [])]
        root_cmds = [x for x in root_cmds if x is not None]
        if root_cmds and root_cmds == exec_order:
            root_match += 1
        elif root_cmds != exec_order:
            root_mismatch.append({"script": a["basename"], "root_commands": root_cmds, "execution_order": exec_order})
        visited = set()
        script_events = []
        occurrence = 0

        def visit(idx, path, trail):
            nonlocal occurrence, av_exports_visited
            if idx in visited:
                return
            visited.add(idx)
            e = by.get(idx)
            if e is None:
                return
            short = short_command(e.get("class_name"))
            if short is not None:
                av_exports_visited += 1
                observed = extract_observed(e)
                spec = V[short]
                effective, defaulted = merge_effective(spec, observed)
                refs = resolve_event_refs(resolver, short, observed, effective)
                refs_summary = [summarize_ref(r) for r in refs if r]
                for r in refs:
                    aggregator.add(r, {"script": a["basename"], "export_index": idx,
                                       "command": short, "role": r.get("role") if r else None})
                resolved_n = sum(1 for r in refs_summary if r and r.get("status") == "resolved")
                context_n = sum(1 for r in refs_summary if r and r.get("status") == "candidates")
                unresolved_n = sum(1 for r in refs_summary if r and r.get("status") in BAD_STATUSES)
                blockers = sorted({b for r in refs_summary for b in (r.get("blockers") or [])})
                top_idx = path[0] if path else idx
                top_order = exec_order.index(top_idx) if top_idx in exec_order else None
                ev = {
                    "script_id": a.get("script_id"), "script_basename": a["basename"],
                    "category": a.get("category"), "relative_path": a.get("relative_path"),
                    "export_index": idx, "node_id": e.get("node_id"), "name": e.get("name"),
                    "class_name": e["class_name"], "command": short,
                    "av_kind": spec.get("av_kind"), "channels": list(spec.get("channels") or []),
                    "action": spec.get("action"), "handler_confidence": spec.get("confidence"),
                    "occurrence_index": occurrence,
                    "top_level_export_index": top_idx, "top_level_order_index": top_order,
                    "path_export_indices": path + [idx],
                    "branch_trail": trail,
                    "observed_properties": observed,
                    "effective_properties": effective,
                    "defaulted_properties": defaulted,
                    "asset_refs": refs_summary,
                    "ref_counts": {"total": len(refs_summary), "resolved": resolved_n,
                                   "context_dependent": context_n, "unresolved": unresolved_n},
                    "blockers": blockers,
                    "script_evidence": "confirmed_script",
                }
                script_events.append(ev)
                occurrence += 1
            refs = e.get("references") or {}
            if isinstance(refs, dict):
                for bkey, vals in refs.items():
                    if not isinstance(vals, list):
                        continue
                    for tok in vals:
                        j = parse_ref_token(tok)
                        if j is None:
                            continue
                        visit(j, path + [idx], trail + [{
                            "export_index": idx, "class_name": e.get("class_name"), "branch_key": bkey}])

        if root_cmds:
            start = root_cmds
        elif exec_order:
            start = exec_order
        else:
            start = [e["export_index"] for e in a["exports"] if e.get("role") == "command" and e.get("top_level_order") is not None]
        root_trail = [{"export_index": root_idx, "class_name": (root or {}).get("class_name"), "branch_key": "Commands"}]
        for j in start:
            visit(j, [j], list(root_trail))
        # Defensive: any AV export not reachable through references (expected 0) is still recorded.
        for e in sorted(a["exports"], key=lambda x: x["export_index"]):
            if short_command(e.get("class_name")) and e["export_index"] not in visited:
                before = len(script_events)
                visit(e["export_index"], [e["export_index"]], [])
                if len(script_events) > before:
                    script_events[-1]["orphan_export"] = True
                    orphan_events.append({"script": a["basename"], "export_index": e["export_index"]})
        cue_events.extend(script_events)
        cmd_counts = collections.Counter(ev["command"] for ev in script_events)
        kind_counts = collections.Counter(ev["av_kind"] for ev in script_events)
        channels = {ch for ev in script_events for ch in ev["channels"]}
        scripts_index.append({
            "script_id": a.get("script_id"), "basename": a["basename"], "asset_path": a.get("asset_path"),
            "canonical_path": a.get("canonical_path"), "category": a.get("category"),
            "event_script_category": a.get("event_script_category"),
            "relative_path": a.get("relative_path"), "sha256": a.get("sha256"),
            "root_export_index": root_idx, "export_count": len(a["exports"]),
            "execution_order_export_indices": exec_order,
            "cue_event_count": len(script_events),
            "cue_counts_by_command": dict(sorted(cmd_counts.items())),
            "cue_counts_by_kind": dict(sorted(kind_counts.items())),
            "channels": sorted(channels),
            "has_audio_cues": bool(channels & {"bgm", "se", "me", "voice", "voice_effect", "bgm_cue"}),
            "has_video_cues": bool(channels & {"fullscreen_movie", "movie", "comic_movie", "skill_movie",
                                               "level_sequence", "staff_roll", "fullscreen_flipbook", "comic_flipbook",
                                               "ending_call"}),
            "has_fam_cues": bool(channels & {"fam_anim", "fam_trick_cutin"}),
            "has_text_only_dialogue": any(ev["command"] == "DialogueNoVoice" for ev in script_events),
            "unresolved_ref_count": sum(ev["ref_counts"]["unresolved"] for ev in script_events),
            "context_dependent_ref_count": sum(ev["ref_counts"]["context_dependent"] for ev in script_events),
        })
    traversal_checks = {
        "scripts_total": len(resolver.scripts),
        "scripts_scanned": len(scripts_index),
        "root_commands_match_execution_order_count": root_match,
        "root_commands_mismatch_count": len(root_mismatch),
        "root_commands_mismatch": root_mismatch,
        "av_exports_total": av_exports_total,
        "av_exports_visited": av_exports_visited,
        "orphan_av_exports": orphan_events,
    }
    return cue_events, scripts_index, traversal_checks


def build_voice_summary(cue_events):
    rows_by_key = {}
    explicit_by_path = {}
    for ev in cue_events:
        for r in ev["asset_refs"]:
            if not isinstance(r, dict):
                continue
            if r.get("explicit_voice"):
                lp = r.get("logical_path")
                row = explicit_by_path.setdefault(lp, {
                    "logical_path": lp, "asset_name": r.get("asset_name"), "status": r.get("status"),
                    "sha256": r.get("sha256"), "hash_kind": r.get("hash_kind"),
                    "fragment_path": r.get("fragment_path"), "duration_ms": r.get("duration_ms"),
                    "occurrences": [],
                })
                occ = {"script": ev["script_basename"], "export_index": ev["export_index"],
                       "command": ev["command"], "role": r.get("role")}
                if occ not in row["occurrences"]:
                    row["occurrences"].append(occ)
            vl = r.get("voice_link")
            if isinstance(vl, dict):
                text = ev["observed_properties"].get("Text")
                text_key = (text.get("key") if isinstance(text, dict) else None)
                key = (vl.get("text_table") or "", vl.get("text_key") or "")
                row = rows_by_key.setdefault(key, {
                    "text_table": vl.get("text_table"), "text_key": vl.get("text_key"),
                    "lookup_path": vl.get("lookup_path"),
                    "lookup_audio_path": r.get("logical_path") if r.get("status") == "resolved" else None,
                    "status": r.get("status"), "asset_name": r.get("asset_name"),
                    "sha256": r.get("sha256"), "hash_kind": r.get("hash_kind"),
                    "fragment_path": r.get("fragment_path"), "duration_ms": r.get("duration_ms"),
                    "word_seconds": None,
                    "confidence": "hypothesis_name_convention", "exe_lookup_proven": False,
                    "method": "text_key_name_convention",
                    "occurrences": [], "blockers": r.get("blockers") or [],
                })
                occ = {"script": ev["script_basename"], "export_index": ev["export_index"],
                       "command": ev["command"]}
                if occ not in row["occurrences"]:
                    row["occurrences"].append(occ)
    keys = sorted(rows_by_key.values(), key=lambda x: (x["text_table"] or "", x["text_key"] or ""))
    matched = [r for r in keys if r["status"] == "resolved"]
    missing = [r for r in keys if r["status"] != "resolved"]
    by_table = {}
    for r in keys:
        t = by_table.setdefault(r["text_table"] or "", {
            "total_keys": 0, "matched_keys": 0, "missing_keys": 0, "with_pcm_sha256": 0,
            "missing_key_list": [],
        })
        t["total_keys"] += 1
        if r["status"] == "resolved":
            t["matched_keys"] += 1
        else:
            t["missing_keys"] += 1
            t["missing_key_list"].append(r["text_key"])
        if r.get("sha256"):
            t["with_pcm_sha256"] += 1
    for t in by_table.values():
        t["missing_key_list"] = sorted(t["missing_key_list"])
    explicit = sorted(explicit_by_path.values(), key=lambda x: x["logical_path"] or "")
    return {
        "summary": {
            "distinct_text_keys": len(keys), "matched_text_keys": len(matched),
            "missing_text_keys": len(missing),
            "matched_with_pcm_sha256": sum(1 for r in matched if r.get("sha256")),
            "distinct_tables": len(by_table),
            "explicit_voice_distinct_assets": len(explicit),
            "explicit_voice_occurrences": sum(len(x["occurrences"]) for x in explicit),
            "confidence": "hypothesis_name_convention",
            "exe_lookup_proven": False,
            "note": ("Text StringTableEntry keys match /Game/Bacchus/Audio/Voice/<key> exactly for the matched keys; "
                     "the automatic key->Voice lookup inside Dialogue/ShowEnding handlers is not yet proven at the "
                     "instruction level, so these links are labelled name-convention hypotheses. Explicit Voice "
                     "InstancedStruct properties are confirmed script data."),
        },
        "by_table": dict(sorted(by_table.items())),
        "missing_keys": [{"text_table": r["text_table"], "text_key": r["text_key"],
                          "logical_path": r["lookup_path"], "status": r["status"],
                          "blockers": r.get("blockers") or [],
                          "occurrences": r["occurrences"]} for r in missing],
        "explicit_voice_assets": explicit,
        "keys": [{k: r.get(k) for k in (
            "text_table", "text_key", "lookup_path", "lookup_audio_path", "status", "asset_name",
            "sha256", "hash_kind", "fragment_path", "duration_ms", "confidence", "exe_lookup_proven")}
            for r in keys],
    }
def build_non_script_sources(resolver, aggregator, cue_events):
    fm = resolver.fm
    fa = resolver.fa
    tr = fm.get("trick") or {}

    def by_name_audio(name, role):
        hits = resolver.audio_by_name.get(name) or []
        if not hits:
            return {
                "role": role, "logical_path": name, "kind": "audio_by_name_unresolved",
                "status": "unresolved", "confidence": "blocker",
                "blockers": [f"No audio asset named {name!r} exists in analysis/audio/audio_cues.json."],
            }
        se_hits = [a for a in hits if a.get("category") == "se"]
        asset = sorted(se_hits or hits, key=lambda x: x["path"])[0]
        return resolver.resolve_audio(asset["path"], role=role)

    # --- Fam trick cut-in non-script cue source ---
    da_logical = norm_logical("/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamTrickCutIn")
    da_ref = resolver.resolve_data_asset(da_logical, role="Table")
    aggregator.add(da_ref, {"fam_trick": "DA_FamTrickCutIn", "role": "data_asset"})
    flow_path = tr.get("flow_script")
    flow_ref = resolver.resolve_script_ref(flow_path, role="FlowScript") if flow_path else None
    if flow_ref:
        aggregator.add(flow_ref, {"fam_trick": "DA_FamTrickCutIn", "role": "flow_script"})
    movie = None
    for m in resolver.movies:
        if m.get("name") == tr.get("fullscreen_movie"):
            movie = m
            break
    if movie:
        movie_ref = resolver._movie_ref(movie, movie.get("movie_package_path"), "fullscreen_movie",
                                        "fam_runtime_manifest.trick.fullscreen_movie name match")
    else:
        movie_ref = {
            "role": "fullscreen_movie", "logical_path": tr.get("fullscreen_movie"),
            "kind": "video_movie", "status": "unresolved", "confidence": "blocker",
            "blockers": [f"No movie named {tr.get('fullscreen_movie')!r} in video_inventory."],
        }
    aggregator.add(movie_ref, {"fam_trick": "DA_FamTrickCutIn", "role": "fullscreen_movie"})
    single_sounds = {}
    for label, snd in sorted((tr.get("single_sounds") or {}).items()):
        r = by_name_audio(snd, "single:" + label)
        aggregator.add(r, {"fam_trick": "DA_FamTrickCutIn", "role": "single:" + label})
        single_sounds[label] = summarize_ref(r)
    combo_sounds = {}
    for key in ("combo_then_sound", "combo_else_sound"):
        snd = tr.get(key)
        if snd:
            r = by_name_audio(snd, key)
            aggregator.add(r, {"fam_trick": "DA_FamTrickCutIn", "role": key})
            combo_sounds[key] = summarize_ref(r)
        else:
            combo_sounds[key] = None
    cutins = []
    for c in tr.get("cutins") or []:
        fbpath = c.get("flipbook_path") or c.get("flipbook")
        fbref = resolver.resolve_flipbook(fbpath, role="cutin_flipbook")
        aggregator.add(fbref, {"fam_trick": "DA_FamTrickCutIn", "role": "cutin_flipbook:" + (c.get("enum_key") or "")})
        row = {k: c.get(k) for k in ("enum_key", "enum_key_raw", "flipbook", "is_double", "num_frames",
                                     "fps", "duration_seconds", "resolves", "unique_sprite_count")}
        row["flipbook_path"] = norm_logical(fbpath)
        row["flipbook_ref"] = summarize_ref(fbref)
        cutins.append(row)
    fam_trick_out = {
        "cutin_data_asset": summarize_ref(da_ref),
        "flow_script": flow_path,
        "flow_script_ref": summarize_ref(flow_ref) if flow_ref else None,
        "entry_wait_seconds": tr.get("entry_wait_seconds"),
        "fullscreen_movie_name": tr.get("fullscreen_movie"),
        "fullscreen_movie_ref": summarize_ref(movie_ref),
        "fullscreen_chroma_key": tr.get("fullscreen_chroma_key"),
        "fullscreen_wait": tr.get("fullscreen_wait"),
        "combo_threshold": tr.get("combo_threshold"),
        "combo_threshold_op": tr.get("combo_threshold_op"),
        "single_sounds": single_sounds,
        "combo_sounds": combo_sounds,
        "cutins": cutins,
        "skill_items_count": len(tr.get("skill_items") or []),
        "deck_count": len(tr.get("deck") or []) if isinstance(tr.get("deck"), list) else None,
        "trailing_animation": tr.get("trailing_animation"),
    }

    # --- Fam animation media sources (54 MP4s, all hashed) ---
    media_items = []
    for m in sorted(fm.get("media_sources") or [], key=lambda x: x.get("name") or ""):
        media_items.append({
            "name": m.get("name"), "mp4_filename": m.get("mp4_filename"), "file_path": m.get("file_path"),
            "width": m.get("width"), "height": m.get("height"), "fps": m.get("fps"),
            "frame_count": m.get("frame_count"), "duration_seconds": m.get("duration_seconds"),
            "profile_level": m.get("profile_level"), "pixel_format": m.get("pixel_format"),
            "bytes": m.get("bytes"), "sha256": m.get("sha256"), "has_audio": m.get("has_audio"),
            "audio_streams": m.get("audio_streams"), "faststart": m.get("faststart"),
            "ps4_action": m.get("ps4_action"), "filename_mismatch": m.get("filename_mismatch"),
        })
    fam_flipbooks = []
    for x in sorted(fm.get("flipbooks") or [], key=lambda y: y.get("name") or ""):
        f = resolver.flip_by_name.get(x.get("name"))
        fam_flipbooks.append({
            "name": x.get("name"), "area": x.get("area"), "fps": x.get("fps"),
            "fps_serialized": x.get("fps_serialized"), "num_frames": x.get("num_frames"),
            "duration_seconds": x.get("duration_seconds"),
            "flipbook_manifest_sha256": ((f or {}).get("source") or {}).get("webp_sha256"),
        })

    # --- Fam chooser tables (tag -> candidate animations) ---
    chooser_tables = []
    for tn in sorted(resolver.chooser_tables):
        tb = resolver.chooser_tables[tn]
        root = tb.get("root") or {}
        root_rows = []
        for row in root.get("rows") or []:
            tags = (((row.get("cells") or {}).get("tags") or {}).get("tags")) or []
            rp = norm_logical(row.get("result_path") or "")
            res = row.get("result") or ""
            direct_asset = None
            if res and not res.startswith("chooser:"):
                ar = resolver.resolve_fam_animation(rp, role="chooser_root_result")
                aggregator.add(ar, {"chooser_table": tn, "chooser_root_row": row.get("row_index"),
                                    "role": "root_direct_result"})
                direct_asset = {"name": ar.get("asset_name"), "package_path": ar.get("package_path"),
                                "status": ar.get("status"), "sha256": ar.get("sha256"),
                                "hash_kind": ar.get("hash_kind")}
            root_rows.append({
                "row_index": row.get("row_index"), "tags": tags, "result": res,
                "result_kind": row.get("result_kind"), "result_path": rp,
                "direct_asset": direct_asset,
            })
        subs = []
        for sn, cat in sorted((resolver.chooser_catalog.get(tn) or {}).items()):
            cands = []
            for c in cat.get("candidates") or []:
                if c.get("exists_in_manifest"):
                    ar = resolver.resolve_fam_animation(c["package_path"], role="chooser_candidate")
                    aggregator.add(ar, {"chooser_table": tn, "chooser_subtable": sn, "role": "candidate"})
                    cands.append({
                        "name": c.get("name"), "package_path": c.get("package_path"),
                        "status": ar.get("status"), "sha256": ar.get("sha256"),
                        "hash_kind": ar.get("hash_kind"), "media_source": ar.get("media_source"),
                        "flipbook": ar.get("flipbook"), "duration_seconds": ar.get("duration_seconds"),
                    })
                else:
                    cands.append({"name": c.get("name"), "package_path": c.get("package_path"),
                                  "status": "unresolved", "sha256": None, "hash_kind": None})
            subs.append({
                "subtable": sn, "table": tn, "row_count": cat.get("row_count"),
                "candidate_count": cat.get("candidate_count"), "candidates": cands,
            })
        chooser_tables.append({
            "name": tn, "package_path": tb.get("package_path"), "source_file": tb.get("source_file"),
            "export_count": tb.get("export_count"), "root_row_count": len(root_rows),
            "root_rows": root_rows, "fallback_result": root.get("fallback_result"),
            "fallback_animation": (fm.get("chooser") or {}).get("fallback_animation"),
            "subtables": subs,
        })

    # --- Comic movie data assets (DA_ComicMovie_* -> T_* movie) ---
    comic_items = []
    for a in sorted(resolver.comic_assets, key=lambda x: x.get("asset") or ""):
        lp = norm_logical(a.get("asset"))
        mref = resolver.resolve_movie(lp, role="DA_ComicMovie")
        aggregator.add(mref, {"comic_movie_catalog": lp, "role": "catalog"})
        fam = (a.get("properties") or {}).get("FamAnimationData") or {}
        opts = fam.get("MediaPlayerOptions") or {}
        comic_items.append({
            "asset": lp, "class_name": a.get("className"),
            "media_source": (fam.get("MediaSource") or {}).get("asset"),
            "tracks": opts.get("Tracks"), "play_on_open": opts.get("PlayOnOpen"),
            "loop": opts.get("Loop"), "seek_time": opts.get("SeekTime"),
            "reopen_on_replay": fam.get("bReopenOnReplay"),
            "movie": summarize_ref(mref),
            "used_by_scripts": sorted({ev["script_basename"] for ev in cue_events for r in ev["asset_refs"]
                                       if r.get("kind") == "video_movie" and r.get("logical_path") == lp}),
        })

    # --- Staff roll data assets ---
    staff_items = []
    for name in sorted(resolver.staff_by_name):
        a = resolver.staff_by_name[name]
        lp = norm_logical(a.get("asset"))
        ref = resolver.resolve_data_asset(lp, role="StaffRoll")
        aggregator.add(ref, {"staff_roll_catalog": lp, "role": "catalog"})
        sr = ref.get("staff_roll") or {}
        staff_items.append({
            "asset": lp, "class_name": a.get("className"), "data_asset": summarize_ref(ref),
            "entries_count": len((a.get("properties") or {}).get("Entries") or []),
            "rows_table": sr.get("rows_table"), "font_object": sr.get("font_object"),
            "target_duration_seconds": sr.get("target_duration_seconds"),
            "scroll_speed": sr.get("scroll_speed"), "allow_skip": sr.get("allow_skip"),
            "audio_property_names": sr.get("audio_property_names"),
            "used_by_scripts": sorted({ev["script_basename"] for ev in cue_events for r in ev["asset_refs"]
                                       if r.get("kind") == "data_asset" and r.get("logical_path") == lp}),
        })

    # --- Full flipbook catalog (all 74 flipbooks with source/atlas hashes) ---
    flip_items = []
    for f in sorted(resolver.flipbooks, key=lambda x: x.get("asset_name") or ""):
        ref = resolver.resolve_flipbook(f.get("asset_path"), role="catalog")
        aggregator.add(ref, {"flipbook_manifest": "catalog", "role": "catalog"})
        flip_items.append(summarize_ref(ref))

    # --- SoundCue catalog (5 cues, script-referenced or control assets) ---
    sound_cue_items = []
    for a in sorted([x for x in resolver.audio_assets if x.get("kind") == "sound_cue"], key=lambda x: x["path"]):
        ref = resolver.resolve_audio(a["path"], role="sound_cue_catalog")
        aggregator.add(ref, {"audio_catalog": "sound_cues", "role": "catalog"})
        sound_cue_items.append(summarize_ref(ref))

    # --- Audio waves referenced by Fam scripts (52 SE/Voice waves) ---
    fam_waves = []
    for w in sorted((fa.get("audio") or {}).get("waves") or [], key=lambda x: x.get("name") or ""):
        name = w.get("name")
        folder = w.get("folder")
        lp = norm_logical(w.get("package_path") or f"/Game/Bacchus/Audio/{folder}/{name}")
        ref = resolver.resolve_audio(lp, role="fam_script_audio_wave")
        aggregator.add(ref, {"fam_script_audio_catalog": name, "role": "wave"})
        fam_waves.append({
            "name": name, "folder": folder, "package_path": lp,
            "duration_seconds": w.get("duration_seconds"), "sample_rate": w.get("sample_rate"),
            "channels": w.get("channels"), "sound_class": w.get("sound_class"),
            "playse_reference_count": w.get("playse_reference_count"),
            "resolution": summarize_ref(ref),
        })

    fa_scripts = fa.get("scripts") or {}
    cutin_script = fa_scripts.get("cutin_script")
    if isinstance(cutin_script, dict):
        cutin_script = {k: cutin_script.get(k) for k in (
            "name", "package_path", "source_file", "export_count", "command_class_counts")}
    fam_scripts_out = {
        "summary": {
            "event_script_assets": (fa_scripts.get("summary") or {}).get("event_script_assets"),
            "script_asset_count": (fa_scripts.get("summary") or {}).get("script_asset_count"),
            "relevant_script_count": (fa_scripts.get("summary") or {}).get("relevant_script_count"),
        },
        "se_usage_by_name": fa_scripts.get("se_usage_by_name"),
        "cutin_script": cutin_script,
        "run_script_targets_unresolved": fa_scripts.get("run_script_targets_unresolved"),
    }

    ac = resolver.inputs["analysis/audio/audio_cues.json"]
    audio_controls = {
        "summary": ac.get("summary"),
        "voice_effects": {k: {"path": v.get("path"), "guessed_trigger": v.get("guessed_trigger"),
                              "chunk": v.get("chunk")}
                          for k, v in sorted((ac.get("voice_effects") or {}).items())},
        "sound_classes": {k: {"path": v.get("path"), "parent": v.get("parent"), "bus": v.get("bus")}
                          for k, v in sorted((ac.get("sound_classes") or {}).items())},
    }
    sm = ac.get("sound_mixes")
    if isinstance(sm, dict):
        audio_controls["sound_mixes"] = {k: {"path": v.get("path") if isinstance(v, dict) else v}
                                         for k, v in sorted(sm.items())}
    else:
        audio_controls["sound_mixes"] = sm

    return {
        "fam_trick_cutin": fam_trick_out,
        "fam_animation_media_sources": {"count": len(media_items), "items": media_items},
        "fam_paper_flipbooks": {"count": len(fam_flipbooks), "items": fam_flipbooks},
        "fam_chooser_tables": {"table_count": len(chooser_tables), "tables": chooser_tables},
        "comic_movies": {"count": len(comic_items), "items": comic_items},
        "staff_rolls": {"count": len(staff_items), "items": staff_items},
        "flipbook_catalog": {"count": len(flip_items), "items": flip_items},
        "audio_sound_cue_catalog": {"count": len(sound_cue_items), "items": sound_cue_items},
        "fam_script_audio_waves": {"count": len(fam_waves), "items": fam_waves},
        "fam_scripts": fam_scripts_out,
        "audio_controls": audio_controls,
        "fam_runtime_gaps": fm.get("gaps"),
        "fam_script_cutin_semantics": (fa.get("scripts") or {}).get("cutin_semantics"),
    }


def build_config_cross_check(resolver, cue_events):
    cfg = resolver.inputs["data/config/audio_cues.json"]
    cues = cfg.get("cues") or {}
    sb_names = {a["basename"] for a in resolver.scripts}
    cfg_names = set(cues)
    overlap = sorted(sb_names & cfg_names)
    cfg_only = sorted(cfg_names - sb_names)
    missing = sorted(sb_names - cfg_names)
    our_by_script = collections.defaultdict(set)

    def add_audio_key(ev_script, r):
        kind = r.get("kind")
        if kind == "audio_wave":
            cat = r.get("category")
            name = r.get("asset_name") or (r.get("logical_path") or "").rsplit("/", 1)[-1]
            if cat and name:
                our_by_script[ev_script].add(f"{cat}/{name}")
        elif kind == "audio_sound_cue":
            for m in r.get("members") or []:
                cat = m.get("category")
                name = m.get("asset_name") or (m.get("logical_path") or "").rsplit("/", 1)[-1]
                if cat and name:
                    our_by_script[ev_script].add(f"{cat}/{name}")
        vl = r.get("voice_link")
        if isinstance(vl, dict) and vl.get("text_key"):
            our_by_script[ev_script].add("voice/" + vl["text_key"])

    for ev in cue_events:
        for r in ev["asset_refs"]:
            if isinstance(r, dict):
                add_audio_key(ev["script_basename"], r)
    identical = 0
    diff_scripts = []
    our_only_total = 0
    config_only_total = 0
    union_total = 0
    inter_total = 0
    for name in overlap:
        ours = our_by_script.get(name, set())
        theirs = set()
        for cat in ("bgm", "me", "se", "voice"):
            for x in ((cues[name].get("refs") or {}).get(cat) or []):
                theirs.add(str(x))
        if ours == theirs:
            identical += 1
        else:
            oo = sorted(ours - theirs)
            co = sorted(theirs - ours)
            our_only_total += len(oo)
            config_only_total += len(co)
            diff_scripts.append({"script": name, "our_only_count": len(oo), "config_only_count": len(co),
                                 "our_only_sample": oo[:8], "config_only_sample": co[:8]})
        union_total += len(ours | theirs)
        inter_total += len(ours & theirs)
    diff_scripts.sort(key=lambda x: (-(x["our_only_count"] + x["config_only_count"]), x["script"]))
    return {
        "source": "data/config/audio_cues.json",
        "source_provenance_note": "Name-match derived cue config from data/audio/audio_cue_manifest.json; compared for cross-check only, never used as exe evidence.",
        "config_cue_scripts": len(cfg_names),
        "script_corpus_count": len(sb_names),
        "overlap_script_count": len(overlap),
        "config_keys_not_event_scripts": cfg_only,
        "event_scripts_missing_from_config_count": len(missing),
        "event_scripts_missing_from_config": missing,
        "identical_ref_set_scripts": identical,
        "differing_ref_set_scripts": len(diff_scripts),
        "our_only_ref_occurrences": our_only_total,
        "config_only_ref_occurrences": config_only_total,
        "jaccard_on_overlap": round(inter_total / union_total, 6) if union_total else None,
        "comparison_rule": ("Our side expands SoundCue assets into member waves and includes auto voice text-key candidates "
                            "(voice/<key>); config refs are flattened bgm/me/se/voice entries from cues[*].refs."),
        "differing_scripts_top": diff_scripts[:25],
    }
KNOWN_SEMANTIC_BLOCKERS = [
    "Auto voice resolution from StringTableEntry texts to /Game/Bacchus/Audio/Voice/<key> is a name-convention hypothesis: 658/663 distinct text keys across 6 text tables match exactly (877/882 Dialogue/DialogueNoVoice/VoiceSyncDialogue auto-voice refs plus 11/11 ShowEnding text-key voice refs matched), the exe contains no /Game/Bacchus/Audio/Voice literal, and the automatic key->Voice lookup inside Dialogue/ShowEnding was not proven instruction-by-instruction. The 5 unmatched keys (EVE_090_035, EVE_220_000_00, EVE_220_000_01, EVE_220_000_02, EVE_END02_045) are listed in voice_links.missing_keys.",
    "Fam GameplayTag -> concrete DA_FamAnim_* selection is context dependent: scripts serialize only the tag; the runtime chooser (CT_MovieSource_Fam_V3 roots/subtables keyed by DrinkerStatus/PlayerState/alcohol/level columns, fallback DA_FamAnim_Idle_A_00) selects the asset. Candidate assets with hashes are listed in assets.fam_tags and non_script_cue_sources.fam_chooser_tables.",
    "SoundCue with SoundNodeSwitch selects a member wave at runtime: SC_MainGame_Board_Count_Up selects Baccuhs_NumberUp_1..9 and SC_MainGame_Board_Count_Down selects Baccuhs_NumberDown_1..9 by switch param Index, and SC_MainGame_Serach_FootStep selects Footstep_{Bar,Toilet}_{L,R} by switch param IsRightType; scripts serialize only the SoundCue asset. All 9+9+4 member waves are resolved with PCM hashes in assets.audio_sound_cues.",
    "PlaySequence LS_PukePlayer (/Game/Bacchus/Art/LevelSequence/LS_PukePlayer) is listed only in data_assets.directory_index_sorted_paths; no package hash, tracks, camera cuts or audio bindings are present in committed manifests.",
    "PlayStaffRoll Data assets (DA_StaffRoll, DA_StaffRoll_END020, DA_StaffRoll_Ending) are BCS_StaffRollDataAsset with style/text config only; no Sound/Audio/Music/Voice properties exist, so any staff-roll music must be issued by surrounding EventScript PlayBGM/PlaySE commands.",
    "Dialogue Execute 0x144d7c790 / continuations 0x144d7cc0e,0x144d7d002: explicit Voice InstancedStruct path, delegate names, skip/abort/timer rules confirmed; exact text-reveal timing and auto-voice text lookup path are only partially decoded.",
    "PlayFullscreenFlipbook Loop/Opacity/FadeIn/FadeOut/Height are widget presentation controls (not asset selection); nominal Loop=false default is overridden to true in its single use. The flipbook manifest loop flag is the asset default, not the command override.",
    "StaffRoll/Ending/DeathCall UI textures (T_ENDING_* thumbnails, fonts) are outside the AV media manifests; ShowEnding Image logical paths are preserved in observed_properties but are not audio/video media cues.",
]


def build_unresolved(asset_tables, traversal_checks, voice_summary):
    missing = []
    context = []
    for table in sorted(asset_tables):
        for e in asset_tables[table]:
            base = {
                "table": table, "logical_path": e.get("logical_path"), "kind": e.get("kind"),
                "status": e.get("status"), "confidence": e.get("confidence"),
                "blockers": e.get("blockers") or [], "used_by": e.get("used_by"),
                "occurrence_count": e.get("occurrence_count"), "sha256": e.get("sha256"),
            }
            if e.get("status") in BAD_STATUSES or (table == "voice_key_candidates" and e.get("status") != "resolved"):
                missing.append(base)
            elif e.get("status") == "candidates":
                context.append(base)
    partial_handlers = sorted(k for k, v in V.items() if v.get("confidence") != "confirmed_exe")
    known = list(KNOWN_SEMANTIC_BLOCKERS) + [
        "Partially decoded Execute control flow (confidence=confirmed_exe_ctor_defaults: ctor defaults, "
        "property offsets, vtable slot +0x2a0 and handler entry confirmed from exe; full widget/timing "
        "control flow not traced): " + ", ".join(partial_handlers) + "."
    ]
    return {
        "summary": {
            "missing_or_partial_asset_count": len(missing),
            "context_dependent_asset_count": len(context),
            "missing_voice_text_keys": voice_summary["summary"]["missing_text_keys"],
            "partial_or_ctor_only_handlers": partial_handlers,
            "known_semantic_blockers_count": len(known),
            "orphan_av_exports": len(traversal_checks["orphan_av_exports"]),
        },
        "missing_or_partial_assets": missing,
        "context_dependent_assets": context,
        "partial_or_ctor_only_handlers": partial_handlers,
        "known_semantic_blockers": known,
    }


def build_media_cross_checks(resolver, asset_tables):
    """Reconcile our cue asset table against the b12 audio manifests, the x02 audio
    runtime fragment, the x10 uniform720 video fragment, the action-policy video
    fragment and the e04 prepared movie manifest."""
    ac = resolver.inputs["analysis/audio/audio_cues.json"]
    af = resolver.inputs["analysis/audio/audio_fragment.json"]
    ai = resolver.inputs["analysis/audio/audio_inventory.json"]
    vf = resolver.inputs["analysis/video/video_fragment_uniform720.json"]
    vfa = resolver.inputs["analysis/video/video_fragment.json"]
    pm = resolver.inputs["analysis/video/prepared_movies_manifest.json"]
    vi = resolver.inputs["analysis/video/video_inventory.json"]

    waves = asset_tables.get("audio_waves") or []
    sound_cues = asset_tables.get("audio_sound_cues") or []
    movies = asset_tables.get("movies") or []

    # ---------------- audio: b12 audio_cues + x02 audio_fragment ----------------
    ac_assets = ac.get("assets") or []
    ac_by_path = {a["path"]: a for a in ac_assets}
    ac_waves = [a for a in ac_assets if a.get("kind") == "sound_wave"]
    ac_cues = [a for a in ac_assets if a.get("kind") == "sound_cue"]
    af_entries = af.get("entries") or []
    af_by_path = {e["path"]: e for e in af_entries}
    af_by_cat_name = {}
    for e in af_entries:
        note = e.get("note") or ""
        if note.startswith("asset_id="):
            parts = note[len("asset_id="):].split("/", 1)
            if len(parts) == 2:
                af_by_cat_name[(parts[0].lower(), parts[1].lower())] = e

    def b12_frag(a):
        return af_by_cat_name.get((str(a.get("category", "")).lower(), str(a.get("name", "")).lower()))

    b12_waves_with_fragment = 0
    b12_fragment_path_matches_rule = 0
    for a in ac_waves:
        e = b12_frag(a)
        if e is not None:
            b12_waves_with_fragment += 1
            expected_path = "audio/%s/%s" % (str(a.get("category", "")).lower(), str(a.get("name", "")).lower())
            if e.get("path") == expected_path:
                b12_fragment_path_matches_rule += 1

    our_waves_in_b12 = 0
    our_waves_with_fragment = 0
    our_wave_fragment_sha_mismatches = 0
    direct_fragment_lookup = 0
    cat_name_fallback_lookup = 0
    for w in waves:
        lp = w.get("logical_path")
        a = ac_by_path.get(lp)
        if a is None:
            continue
        our_waves_in_b12 += 1
        fp = w.get("fragment_path")
        e = af_by_path.get(fp) if fp else None
        if e is not None and w.get("sha256"):
            our_waves_with_fragment += 1
            if e.get("sha256") != w.get("sha256"):
                our_wave_fragment_sha_mismatches += 1
        asset_id = lp[len("/Game/Bacchus/Audio/"):].lower() if lp.startswith("/Game/Bacchus/Audio/") else None
        if asset_id and (("audio/" + asset_id) in af_by_path or asset_id in resolver.frag_by_asset_id):
            direct_fragment_lookup += 1
        elif e is not None:
            cat_name_fallback_lookup += 1

    sc_members_total = 0
    sc_members_sha_ok = 0
    for s in sound_cues:
        for m in s.get("members") or []:
            sc_members_total += 1
            a = ac_by_path.get(m.get("logical_path"))
            e = b12_frag(a) if a else None
            if e is not None and m.get("sha256") == e.get("sha256"):
                sc_members_sha_ok += 1

    ai_waves = ai.get("sound_waves") or []
    engine_ui_records = sum(1 for w in ai_waves if str(w.get("category", "")).startswith("Engine/"))
    b12_kinds = collections.Counter(a.get("kind") for a in ac_assets)
    audio_x = {
        "b12_audio_cues": {
            "schema": ac.get("schema"), "task": ac.get("task"), "generator": ac.get("generator"),
            "assets_total": len(ac_assets),
            "counts_by_kind": dict(sorted(b12_kinds.items())),
            "counts_by_category": ac.get("summary", {}).get("counts_by_category"),
            "sound_wave_assets": len(ac_waves),
            "sound_cue_assets": len(ac_cues),
            "voice_effect_presets": b12_kinds.get("voice_effect_preset", 0),
            "sound_classes": b12_kinds.get("sound_class", 0),
            "sound_mixes": b12_kinds.get("sound_mix", 0),
            "attenuation": b12_kinds.get("attenuation", 0),
        },
        "x02_audio_fragment": {
            "schema": af.get("schema"), "producer": af.get("producer"),
            "entries": len(af_entries),
            "b12_sound_waves_with_fragment_entry": b12_waves_with_fragment,
            "fragment_path_rule": "audio/<category>/<lowercased asset name>",
            "fragment_path_matches_rule": b12_fragment_path_matches_rule,
            "raw_bytes_total": sum(e.get("raw_size") or 0 for e in af_entries),
        },
        "our_audio_table": {
            "waves_total": len(waves),
            "waves_present_in_b12": our_waves_in_b12,
            "waves_with_fragment_and_pcm_sha256": our_waves_with_fragment,
            "wave_fragment_sha_mismatches": our_wave_fragment_sha_mismatches,
            "fragment_direct_path_lookup": direct_fragment_lookup,
            "fragment_cat_name_fallback_lookup": cat_name_fallback_lookup,
            "sound_cues_total": len(sound_cues),
            "sound_cues_resolved": sum(1 for s in sound_cues if s.get("status") == "resolved"),
            "sound_cue_members_total": sc_members_total,
            "sound_cue_members_with_sha_matching_fragment": sc_members_sha_ok,
            "b12_waves_not_in_our_cue_table": len(ac_waves) - len({w.get("logical_path") for w in waves
                                                                    if w.get("logical_path") in ac_by_path}),
        },
        "audio_inventory_note": {
            "audio_inventory_sound_wave_records": len(ai_waves),
            "engine_ui_records_excluded_from_b12": engine_ui_records,
            "note": ("analysis/audio/audio_inventory.json scans loose + cooked packages with engine/editor records "
                     "and shortened-name split rows; b12 analysis/audio/audio_cues.json is the canonical 890-wave "
                     "asset map and reconciles 890/890 with the x02 audio fragment, so b12 + fragment are used "
                     "for PCM hash evidence."),
        },
    }

    # ---------------- video: uniform720 + action fragments + prepared manifest ----------------
    u720_entries = vf.get("entries") or []
    action_entries = vfa.get("entries") or []
    prep_videos = pm.get("videos") or []
    action_by_path = {e["path"]: e for e in action_entries}
    u720_by_index = {}
    for e in u720_entries:
        parts = (e.get("note") or "").split()
        if len(parts) >= 4 and parts[0] == "index" and parts[1].isdigit():
            u720_by_index[int(parts[1])] = e
    prep_u_match = 0
    prep_action_sha_match = 0
    prep_action_size_match = 0
    for v in prep_videos:
        out = v.get("output") or {}
        u = u720_by_index.get(v.get("index"))
        if u is not None:
            parts = u["note"].split()
            uname = parts[2].split("/")[-1] if len(parts) > 2 else None
            dur_ms = round((out.get("duration") or 0) * 1000)
            if uname == v.get("filename") and abs(dur_ms - (u.get("meta") or {}).get("duration_ms", -1)) <= 2:
                prep_u_match += 1
        ae = action_by_path.get("video/" + (v.get("output_relpath") or "").split("/")[-1])
        if ae is not None:
            if ae.get("sha256") == out.get("sha256"):
                prep_action_sha_match += 1
            if ae.get("raw_size") == out.get("bytes"):
                prep_action_size_match += 1
    u720_paths = {e["path"] for e in u720_entries}
    same_paths = u720_paths == set(action_by_path)
    identical_sha = sum(1 for e in u720_entries
                        if action_by_path.get(e["path"], {}).get("sha256") == e.get("sha256"))
    all_u720_720p = all((e.get("meta") or {}).get("width") == 1280 and (e.get("meta") or {}).get("height") == 720
                        for e in u720_entries)
    u720_dur_matches_action = sum(
        1 for e in u720_entries
        if action_by_path.get(e["path"], {}).get("meta", {}).get("duration_ms") == (e.get("meta") or {}).get("duration_ms"))
    script_movies_with_u720 = sum(1 for m in movies if isinstance(m.get("uniform720"), dict) and m["uniform720"].get("sha256"))
    script_movies_u720_720p = sum(1 for m in movies
                                 if isinstance(m.get("uniform720"), dict) and m["uniform720"].get("width") == 1280
                                 and m["uniform720"].get("height") == 720)
    video_x = {
        "uniform720_fragment": {
            "schema": vf.get("schema"), "producer": vf.get("producer"),
            "entries": len(u720_entries),
            "raw_bytes_total": sum(e.get("raw_size") or 0 for e in u720_entries),
            "all_entries_1280x720": all_u720_720p,
            "entries_with_audio": sum(1 for e in u720_entries if (e.get("meta") or {}).get("has_audio")),
            "video_codecs": sorted({(e.get("meta") or {}).get("video_codec") for e in u720_entries}),
            "audio_codecs": sorted({(e.get("meta") or {}).get("audio_codec") for e in u720_entries
                                    if (e.get("meta") or {}).get("has_audio")}),
            "app0_path_rule": "video/movie_XX.mp4 -> /app0/assets/video/movie_XX.mp4",
        },
        "action_fragment": {
            "schema": vfa.get("schema"), "producer": vfa.get("producer"),
            "entries": len(action_entries),
            "raw_bytes_total": sum(e.get("raw_size") or 0 for e in action_entries),
            "same_paths_as_uniform720": same_paths,
            "identical_sha256_to_uniform720": identical_sha,
            "transcoded_differing_sha256": len(u720_entries) - identical_sha,
            "duration_ms_matches_uniform720": u720_dur_matches_action,
        },
        "prepared_movies_manifest": {
            "schema": pm.get("schema"), "policy": pm.get("policy"),
            "videos": len(prep_videos),
            "output_bytes_total": sum((v.get("output") or {}).get("bytes") or 0 for v in prep_videos),
            "passed": (pm.get("summary") or {}).get("passed"),
            "failed": (pm.get("summary") or {}).get("failed"),
            "actions": (pm.get("summary") or {}).get("actions"),
            "matches_uniform720_index_name_duration": prep_u_match,
            "matches_action_fragment_sha256": prep_action_sha_match,
            "matches_action_fragment_raw_size": prep_action_size_match,
        },
        "script_movies": {
            "total": len(movies),
            "with_source_sha256": sum(1 for m in movies if m.get("sha256")),
            "with_prepared_action_sha256": sum(1 for m in movies if (m.get("prepared") or {}).get("sha256")),
            "with_uniform720_sha256": script_movies_with_u720,
            "uniform720_1280x720": script_movies_u720_720p,
        },
        "reconciliation_ok": bool(
            same_paths and all_u720_720p and prep_u_match == len(prep_videos)
            and prep_action_sha_match == len(prep_videos) and prep_action_size_match == len(prep_videos)
            and prep_u_match == len(u720_entries) and b12_waves_with_fragment == len(ac_waves)
            and len(af_entries) == len(ac_waves) and our_wave_fragment_sha_mismatches == 0
            and sc_members_sha_ok == sc_members_total and script_movies_with_u720 == len(movies)),
    }
    return {
        "audio_b12_fragment_cross_check": audio_x,
        "video_uniform720_prepared_cross_check": video_x,
    }


def build_cross_checks(cue_events, scripts_index, asset_tables, traversal_checks, voice_summary, config_x):
    cmd_counts = collections.Counter(ev["command"] for ev in cue_events)
    kind_counts = collections.Counter(ev["av_kind"] for ev in cue_events)
    action_counts = collections.Counter(ev["action"] for ev in cue_events)
    channel_counts = collections.Counter(ch for ev in cue_events for ch in ev["channels"])
    ref_status = collections.Counter()
    ref_kind = collections.Counter()
    for ev in cue_events:
        for r in ev["asset_refs"]:
            if isinstance(r, dict):
                ref_status[r.get("status")] += 1
                ref_kind[r.get("kind")] += 1
    status_by_table = {}
    for t in sorted(asset_tables):
        c = collections.Counter(e.get("status") for e in asset_tables[t])
        status_by_table[t] = {
            "total": len(asset_tables[t]),
            "statuses": dict(sorted(c.items())),
            "resolved": c.get("resolved", 0),
            "candidates": c.get("candidates", 0),
            "bad": sum(c.get(s, 0) for s in BAD_STATUSES),
        }
    audio_waves = asset_tables.get("audio_waves") or []
    sound_cues = asset_tables.get("audio_sound_cues") or []
    movies = asset_tables.get("movies") or []
    fam_anims = asset_tables.get("fam_animations") or []
    fam_tags = asset_tables.get("fam_tags") or []
    flipbooks = asset_tables.get("flipbooks") or []
    data_assets = asset_tables.get("data_assets") or []
    voice_keys = asset_tables.get("voice_key_candidates") or []
    scripts_without = [s["basename"] for s in scripts_index if s["cue_event_count"] == 0]
    refs_with_sha = 0
    refs_resolved = 0
    refs_audio = 0
    for ev in cue_events:
        for r in ev["asset_refs"]:
            if not isinstance(r, dict):
                continue
            if r.get("kind") in ("audio_wave", "audio_sound_cue", "video_movie", "fam_animation",
                                 "flipbook", "data_asset", "event_script", "voice_key_candidate",
                                 "fam_gameplay_tag", "voice_effect_preset_candidates"):
                refs_audio += 1
            if r.get("status") == "resolved":
                refs_resolved += 1
            if r.get("sha256") or r.get("member_sha256s") or r.get("main_export_public_hash") or r.get("atlas_pages"):
                refs_with_sha += 1
    return {
        "scripts_total": len(scripts_index),
        "scripts_with_cue_events": sum(1 for s in scripts_index if s["cue_event_count"] > 0),
        "scripts_without_cue_events": scripts_without,
        "cue_events_total": len(cue_events),
        "cue_events_with_asset_refs": sum(1 for ev in cue_events if ev["asset_refs"]),
        "cue_events_control_only": sum(1 for ev in cue_events if not ev["asset_refs"]),
        "cue_events_with_unresolved_refs": sum(1 for ev in cue_events if ev["ref_counts"]["unresolved"] > 0),
        "cue_events_with_context_refs": sum(1 for ev in cue_events if ev["ref_counts"]["context_dependent"] > 0),
        "counts_by_command": dict(sorted(cmd_counts.items())),
        "counts_by_av_kind": dict(sorted(kind_counts.items())),
        "counts_by_action": dict(sorted(action_counts.items())),
        "channel_occurrence_counts": dict(sorted(channel_counts.items())),
        "event_ref_status_counts": dict(sorted((str(k), v) for k, v in ref_status.items())),
        "event_ref_kind_counts": dict(sorted((str(k), v) for k, v in ref_kind.items())),
        "asset_tables": status_by_table,
        "hash_coverage": {
            "audio_waves_total": len(audio_waves),
            "audio_waves_with_pcm_sha256": sum(1 for e in audio_waves if e.get("sha256")),
            "audio_waves_with_voice_links": sum(1 for e in audio_waves if e.get("voice_links")),
            "audio_sound_cues_total": len(sound_cues),
            "audio_sound_cues_all_members_hashed": sum(1 for e in sound_cues
                                                       if e.get("members") and all(m.get("sha256") for m in e.get("members") or [])),
            "movies_total": len(movies),
            "movies_with_source_sha256": sum(1 for e in movies if e.get("sha256")),
            "movies_with_prepared_sha256": sum(1 for e in movies if (e.get("prepared") or {}).get("sha256")),
            "fam_animations_total": len(fam_anims),
            "fam_animations_with_content_sha256": sum(1 for e in fam_anims if e.get("sha256")),
            "fam_tags_total": len(fam_tags),
            "fam_tags_resolved_direct": sum(1 for e in fam_tags if e.get("status") == "resolved"),
            "fam_tags_candidates_context": sum(1 for e in fam_tags if e.get("status") == "candidates"),
            "fam_tags_unresolved": sum(1 for e in fam_tags if e.get("status") == "unresolved"),
            "flipbooks_total": len(flipbooks),
            "flipbooks_with_source_sha256": sum(1 for e in flipbooks if e.get("sha256")),
            "flipbooks_with_atlas_page_hashes": sum(1 for e in flipbooks if e.get("atlas_pages")),
            "data_assets_total": len(data_assets),
            "data_assets_with_public_hash": sum(1 for e in data_assets if e.get("main_export_public_hash")),
            "voice_key_candidates_total": len(voice_keys),
        },
        "voice_summary": voice_summary["summary"],
        "traversal_checks": traversal_checks,
        "config_cross_check": {k: v for k, v in config_x.items() if k != "differing_scripts_top"},
        "config_cross_check_differing_top": config_x.get("differing_scripts_top"),
    }


def generate(repo):
    resolver = Resolver(repo)
    aggregator = AssetAggregator()
    cue_events, scripts_index, traversal_checks = build_script_cues(resolver, aggregator)
    voice_summary = build_voice_summary(cue_events)
    non_script = build_non_script_sources(resolver, aggregator, cue_events)
    config_x = build_config_cross_check(resolver, cue_events)
    asset_tables = aggregator.finalize()
    unresolved = build_unresolved(asset_tables, traversal_checks, voice_summary)
    cross_checks = build_cross_checks(cue_events, scripts_index, asset_tables, traversal_checks,
                                      voice_summary, config_x)
    cross_checks.update(build_media_cross_checks(resolver, asset_tables))
    inputs = [{
        "path": rel,
        "bytes": (repo / rel).stat().st_size,
        "sha256": resolver.input_hashes[rel],
    } for rel in INPUT_FILES]
    return {
        "schema": SCHEMA,
        "task": TASK,
        "generator": GENERATOR,
        "generator_version": GENERATOR_VERSION,
        "source_exe": {
            "file": EXE_FILE,
            "size_bytes": EXE_SIZE,
            "sha256": EXE_SHA256,
            "committed": False,
            "address_convention": "Absolute virtual addresses (image base 0x140000000) from static disassembly of the original Windows UE 5.8 shipping executable.",
        },
        "scope": {
            "audio_video_commands_recovered": sorted(V.keys()),
            "script_corpus": "analysis/gameplay/story_bundle.json: 126 decoded EventScript assets (189 script packages exist in data; 126 present in story_bundle).",
            "asset_categories": ["BGM/SE/ME/Voice waves and SoundCues", "BGM/SE/voice effect controls",
                                 "fullscreen/comic/skill/preload/pause/stop/wait movies", "LevelSequence", "staff roll",
                                 "fullscreen/comic flipbooks", "Dialogue/Choice/Accept/VoiceSync text+voice",
                                 "Fam animations by asset path and GameplayTag, Fam trick cut-in, count-up/step SE",
                                 "ShowEnding/ShowDeathCall/VanishActor/WaitPickKeyItems embedded SE/Voice refs"],
            "non_script_sources": ["DA_FamTrickCutIn", "Fam chooser tables", "DA_ComicMovie catalog",
                                    "BCS_StaffRollDataAsset catalog", "flipbook manifest catalog",
                                    "Fam animation media sources", "SoundCue catalog", "Fam script audio waves"],
        },
        "evidence_levels": EVIDENCE_LEVELS,
        "inputs": inputs,
        "command_semantics": {k: V[k] for k in sorted(V)},
        "cue_events": cue_events,
        "scripts": scripts_index,
        "assets": asset_tables,
        "voice_links": voice_summary,
        "non_script_cue_sources": non_script,
        "cross_checks": cross_checks,
        "unresolved": unresolved,
        "provenance": {
            "derived_from": INPUT_FILES,
            "source_exe_sha256": EXE_SHA256,
            "original_game_files_committed": False,
            "no_ios_port_used": True,
            "notes": [
                "Every cue table row is generated from committed derived manifests; no original game files are required to regenerate this JSON.",
                "Command handler addresses, property offsets/defaults and control rules were recovered by static disassembly of the original Windows shipping exe (never committed).",
                "Confirmed vs hypothesis vs context-dependent vs blocker labels are carried on each asset ref via evidence_levels.",
                "Absolute voices matched only by text-key name convention are excluded from confirmed asset claims and listed under voice_links.missing_keys / confidence hypothesis_name_convention.",
            ],
        },
    }


def print_summary(result):
    cc = result["cross_checks"]
    vo = result["voice_links"]["summary"]
    un = result["unresolved"]["summary"]
    print(f"schema={result['schema']} generator={result['generator_version']}")
    print(f"scripts={cc['scripts_total']} cue_events={cc['cue_events_total']} "
          f"scripts_without_cues={len(cc['scripts_without_cue_events'])}")
    print("counts_by_command=" + json.dumps(cc["counts_by_command"], sort_keys=True))
    print("asset_tables=" + json.dumps({k: v["total"] for k, v in cc["asset_tables"].items()}, sort_keys=True))
    print(f"voice_keys: distinct={vo['distinct_text_keys']} matched={vo['matched_text_keys']} "
          f"missing={vo['missing_text_keys']} explicit_assets={vo['explicit_voice_distinct_assets']}")
    print(f"unresolved: missing_or_partial_assets={un['missing_or_partial_asset_count']} "
          f"context_dependent={un['context_dependent_asset_count']} partial_handlers={len(un['partial_or_ctor_only_handlers'])} "
          f"orphan_av_exports={un['orphan_av_exports']}")
    cfg = cc["config_cross_check"]
    print(f"config_cross_check: config_scripts={cfg['config_cue_scripts']} overlap={cfg['overlap_script_count']} "
          f"identical={cfg['identical_ref_set_scripts']} differing={cfg['differing_ref_set_scripts']} "
          f"jaccard={cfg['jaccard_on_overlap']}")
    print("traversal: " + json.dumps(cc["traversal_checks"], sort_keys=True))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Recover exact audio/video cue semantics and trigger tables (p13).")
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parent.parent.parent),
                    help="Repository root (default: parent of tools/).")
    ap.add_argument("--out", default="analysis/gameplay/av_cues_recovered.json",
                    help="Output JSON path (relative to --repo unless absolute).")
    ap.add_argument("--check", action="store_true",
                    help="Regenerate in memory and fail if --out differs (deterministic drift check).")
    ap.add_argument("--summary", action="store_true", help="Print summary counters.")
    ap.add_argument("--pretty", action="store_true", help="Indent JSON instead of compact canonical form.")
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    out = Path(args.out)
    if not out.is_absolute():
        out = repo / out
    result = generate(repo)
    if args.pretty:
        text = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    else:
        text = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    if args.check:
        if not out.exists():
            print(f"MISSING {out}", file=sys.stderr)
            return 1
        existing = out.read_text(encoding="utf-8")
        if existing != text:
            print(f"STALE {out}: regenerate with tools/gameplay/recover_av_cues.py --out {args.out}", file=sys.stderr)
            return 1
        print(f"OK {out} sha256={hashlib.sha256(text.encode('utf-8')).hexdigest()} bytes={len(text.encode('utf-8'))}")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    if args.summary:
        print_summary(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

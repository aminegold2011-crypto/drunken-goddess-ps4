#!/usr/bin/env python3
"""Deterministic builder for the p17 BCS wait/dialogue/external command family.

Reads only committed repository artifacts:
  * analysis/gameplay/eventscript_vm_recovered.json   (p09 public contract)
  * analysis/gameplay/event_scripts_decoded.json      (126 decoded scripts)

The overlay below records agent-39's capstone findings from the original
shipping executable (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, image base
0x140000000):
  * return contracts, shared Execute bodies, callbacks, limitations
  * schema/native offset conflicts observed in shipping constructors/Execute
  * canonical constructor defaults for the 3 p09 classes and 26 classes
    disassembled by agent-39
  * explicit host-evaluation vectors (state/context -> return, path, decision,
    wait-helper state and selected hook traces)
  * wait-helper operation vectors for 0x144d563d0 / 0x144d56560 / 0x144d56700

Outputs:
  analysis/gameplay/bcs_family_recovered.json
  tests/vectors/bcs_handler_vectors.json

With --check, writes nothing and exits non-zero unless both committed outputs
match freshly rebuilt bytes exactly.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "dgps4.bcs_family_recovered/1"
VECTOR_SCHEMA = "dgps4.bcs_handler_vectors/1"
TASK = "p17"
BUILDER = "tools/gameplay/gen_bcs_handler_vectors.py"
REPO = Path(__file__).resolve().parents[2]
P09_PATH = REPO / "analysis/gameplay/eventscript_vm_recovered.json"
DECODED_PATH = REPO / "analysis/gameplay/event_scripts_decoded.json"
OUT_META = REPO / "analysis/gameplay/bcs_family_recovered.json"
OUT_VECTORS = REPO / "tests/vectors/bcs_handler_vectors.json"

ORDER = [
    "WaitNext", "WaitConfirm", "WaitChoice", "WaitChoiceWithHelp", "WaitEvent",
    "WaitScriptTime", "WaitMovieTime", "WaitPickKeyItems", "WaitSelectGlass",
    "WaitCameraFade", "WaitFullscreenMovie", "Dialogue", "DialogueNoVoice",
    "VoiceSyncDialogue", "ChoiceDialogue", "AcceptDialogue", "PlaySE", "StopSE",
    "PlayBGM", "StopBGM", "SetBGMVolume", "PlayFamAnim", "PlayFamAnimNoVoice",
    "PlayFamAnimKeepCamera", "PlaySearchFamAnim", "FadeIn", "FadeOut",
    "StartMainGame", "StartSearchMode",
]

# short_name -> (return_contract, fully_reversed, shared_handler_group,
#                callbacks, handler_note)
# return_contract codes: void | truefalse | falsedyn | false
META = {
    "WaitNext": ("void", True, "", ["sub_144d759c0", "sub_144d74ec0"],
                 "Resets R, rejects skip, validates ctx/world/widget, subscribes W delegate, requires 32-byte payload dword at +0xa8, resolves target at +0xf0, arms wait max 0.0f and returns true; failure paths return false."),
    "WaitConfirm": ("truefalse", False, "", ["sub_144d8d160"],
                    "Top-level tree recovered (reset, ctx/world/ActiveDialog class checks, widget flag, delegate bind, wait arm 0.0f, confirm/cancel/timer branches); nested dialog-widget cleanup helper internals are only partially modeled."),
    "WaitChoice": ("truefalse", True, "WaitChoice", ["sub_144d5c070"],
                   "Resets, checks ctx/world/choices, optionally selects skip or default choice index, resolves widget class, binds choice delegate, arms MaxWaitSeconds timer, invokes virtual +0x2f8 and branches on selected/canceled/timer/widget-result/owner notify."),
    "WaitChoiceWithHelp": ("truefalse", True, "WaitChoice", ["sub_144d5c070"],
                           "Shares Execute 0x144d8cbb0 with WaitChoice; adds schema Help array at 0xe8; constructor chains WaitChoice and zeroes Help storage."),
    "WaitEvent": ("void", True, "", [],
                  "Requires context and Tag, requires event object (vtable +0x2e8), subscribes delegate, requires event flag dword +0xb8, sets byte +0xc8, arms timer with native MaxWaitSeconds at +0xa0 and returns true; earlier failures return false."),
    "WaitScriptTime": ("truefalse", True, "", [],
                       "Returns (float)(Seconds@0x98 - (world+0x858 - (double)context+0x12c)) > 0.0f after ctx/world guard; notifies 0x144486710 on the true branch."),
    "WaitMovieTime": ("truefalse", True, "", ["sub_144d8ec40"],
                      "Resets and cancels old timer, rejects skip, validates movie object/player/ticking, rejects elapsed ticks*1e-7 >= Seconds, requires world, arms MaxWaitSeconds timer and binds timer delegate."),
    "WaitPickKeyItems": ("void", False, "", ["sub_144d78790"],
                         "Top-level reset/world/selection-subsystem/item-resolution branches recovered; item-entry animation/selection subobject internals and shifted native layout above 0xd0 are only partially modeled."),
    "WaitSelectGlass": ("truefalse", False, "", [],
                        "Top-level reset/ctx/subsystem/PlacementHandler class checks, arm wait, candidate-list and selection invocation branches recovered; selection subsystem internals are partially modeled."),
    "WaitCameraFade": ("truefalse", True, "", ["sub_144d68de0"],
                       "Requires viewport, rejects skip, requires fade-layer flag &8 and active fade value >0, arms MaxWaitSeconds timer; world-null path completes wait immediately, otherwise binds timer delegate and returns true."),
    "WaitFullscreenMovie": ("truefalse", True, "", ["sub_144d8e800"],
                            "Requires world and world+0x9e8 movie object, rejects zero movie id, stores weak references, binds callback sub_144d8e800, arms MaxWaitSeconds timer (default 15.0f) and returns true."),
    "Dialogue": ("void", False, "Dialogue", ["HandleTextAnimationFinished", "HandleTextRevealed"],
                 "Top-level reset R, global/skip cleanup fallback, ctx/widget-context/speech-parameter/text-object checks, callbacks and start branches recovered; full 3639-byte handler text-animation/voice subpaths remain partially modeled."),
    "DialogueNoVoice": ("void", False, "Dialogue", ["HandleTextAnimationFinished", "HandleTextRevealed"],
                        "Shares Dialogue Execute 0x144d7c790; constructor chains Dialogue and sets native byte +0xc0=1 (no p09 own properties)."),
    "VoiceSyncDialogue": ("void", False, "Dialogue", ["HandleTextAnimationFinished", "HandleTextRevealed"],
                          "Shares Dialogue Execute 0x144d7c790; constructor chains DialogueNoVoice and sets native byte +0xc1=1 (no p09 own properties)."),
    "ChoiceDialogue": ("falsedyn", False, "ChoiceDialogue", [],
                       "Acquires ctx+0x80 weak target with class check, rejects 0x141205d60 != 0, stores resolved object, then tail-jumps to Dialogue (0x144d7c790); nested dialogue internals partially modeled."),
    "AcceptDialogue": ("falsedyn", False, "ChoiceDialogue", [],
                       "Shares Execute 0x144d7b470 with ChoiceDialogue; constructor chains Dialogue base and writes its own vtable."),
    "PlaySE": ("false", True, "", [],
               "Resolves Sound struct, checks type, applies skip no-op/simple/advanced audio paths, validates audio and handle, issues play and handle cleanup; always returns false."),
    "StopSE": ("false", True, "", [],
               "If audio manager exists, binds command handle and calls 0x144d4fe20 with Name@0x98 and FadeOutTime@0xa0; always returns false."),
    "PlayBGM": ("false", True, "", [],
                "Validates audio manager and Sound resolution, clamps FadeIn/FadeOut to >=0 with skip->0, validates handle unless keep, calls 0x144d4f700 and returns false."),
    "StopBGM": ("false", True, "", [],
                "If audio manager exists, calls 0x144d4d070(1,max(FadeOutTime@0x98,0),0); always returns false."),
    "SetBGMVolume": ("truefalse", True, "", [],
                     "Validates audio/handle, binds handle, duration = skip ? 0 : Duration@0x9c, calls 0x144d4fae0, arms Duration timer and returns true only when Wait@0xa0 and duration>0; otherwise false."),
    "PlayFamAnim": ("truefalse", True, "PlayFamAnim", [],
                    "Resets, validates ctx/anim subsystem/Anim struct, sets up class or special anim handle, binds HandlePlayed/HandleFinished delegates, arms wait with (Wait&&Max>0 ? max(HoldFirstFrame,0)+Max : Max), calls handle virtual +0x2a0 and returns true."),
    "PlayFamAnimNoVoice": ("truefalse", True, "PlayFamAnim", [],
                           "Shares PlayFamAnim Execute 0x144d6a3b0; adds player-anim/camera/script schema fields and constructor defaults."),
    "PlayFamAnimKeepCamera": ("truefalse", True, "PlayFamAnim", [],
                              "Shares PlayFamAnim Execute 0x144d6a3b0; constructor chains PlayFamAnimNoVoice and writes hidden zero qwords at 0x118/0x120/0x128."),
    "PlaySearchFamAnim": ("truefalse", True, "PlaySearchFamAnim", [],
                          "Own precheck requires ctx and search-anim subsystem (0x144d573c0), then tail-jumps to PlayFamAnim Execute 0x144d6a3b0; failure returns 0."),
    "FadeIn": ("truefalse", True, "", [],
               "Requires ctx/viewport; updates fade object if valid; fade-layer path starts fade, notifies owner if needed, returns false when Wait=0, else arms Duration timer and returns true; zero duration path calls immediate world fade and returns false."),
    "FadeOut": ("truefalse", True, "", [],
                "Requires ctx/viewport; RGB-nonzero color requires fade object and arms only when duration>0 && Wait; black color updates fade object, starts fade, notifies owner if needed, handles immediate duration<=0 or arms Duration timer when Wait."),
    "StartMainGame": ("false", True, "", [],
                      "Requires ctx and main-game subsystem 0x144d56ca0, then calls 0x144df81f0(sub, EventScene@0x98); always returns false."),
    "StartSearchMode": ("false", True, "", [],
                        "Requires ctx and search subsystem 0x144d56dc0, then calls 0x144e200f0(sub, Win@0x98, EventScene@0x99); always returns false."),
}

# Native offsets/conflicts observed in ctor/handler disassembly where they
# differ from p09 schema layout or add material notes.
# short -> field -> (native_offset, conflict, note)
NATIVE_OFFSETS = {
    "WaitEvent": {
        "MaxWaitSeconds": ("0xa0", True, "Execute reads float MaxWaitSeconds at cmd+0xa0; schema places it at 0xa8."),
    },
    "WaitPickKeyItems": {
        "AppearStartScale": ("0xc8", False, "0.0f at 0xc8; high dword 0xcc holds hidden float -2.5f."),
        "AppearFadeParameter": ("0xd4", True, "Constructor writes FName 'O' at 0xd4; schema says 0xd0; extra float 1.0f is written at 0xd0."),
        "AppearInterval": ("0xdc", True, "Constructor writes float 0.15f at 0xdc; schema says 0xd8."),
        "AppearStyle": ("0xdc", True, "Schema offset 0xdc overlaps the float 0.15f written by the constructor; native enum value not established."),
        "DropHeight": ("0xe0", False, "Constructor writes byte 0 at 0xe0; full float width not established."),
        "DropHoldTime": ("0xe4", False, "float 8.2f at 0xe4."),
        "DropTime": ("0xe8", False, "float 1/12 (0x3daaaaab) at 0xe8; hidden float 0.0f at 0xec."),
        "DropStretch": ("0xf0", False, "64-bit constants 1.0 (0xf0) and 0.88 (0xf8)."),
        "LandSquash": ("0x100", False, "64-bit constants 1.04 (0x100) and 1.0 (0x108)."),
        "LandSquashTime": ("0x110", False, "64-bit constants 1.08 (0x110) and 0.95 (0x118)."),
        "ShowInfo": ("0x138", True, "Constructor writes byte 1 at native 0x138; schema places ShowInfo at 0x128 (which receives 0x14115eda0 in the constructor)."),
    },
    "FadeOut": {
        "Color": ("0x9c", True, "Execute and constructor use packed dword Color at 0x9c; schema says 0xa0."),
        "Wait": ("0xa0", True, "Execute and constructor use byte Wait at 0xa0; schema says 0xb0."),
    },
    "PlaySE": {
        "Name": ("0xac", True, "Execute reads FName Name at 0xac; schema says 0xb0."),
        "Loop": ("0xb4", True, "Execute reads byte Loop at 0xb4; schema says 0xb8."),
        "FadeInTime": ("0xb8", True, "Execute reads float FadeInTime at 0xb8; schema says 0xbc."),
        "bKeepAfterScriptEnd": ("0xbc", True, "Execute reads byte keep flag at 0xbc; schema says 0xc0."),
    },
}

# class_name -> list of (property, offset, encoding, canonical_value_text)
# FadeIn, FadeOut and PlayBGM come verbatim from the p09 native_ctor_defaults
# contract (provenance p09); the other 26 classes were disassembled by
# agent-39 from the shipping constructors (provenance agent39_disasm).
CTOR_DEFAULTS = {
    "BCS_ChobiCommand_WaitNext": [],
    "BCS_ChobiCommand_WaitConfirm": [
        ("Message", "0x98", "empty FText (0x1411e5940)", "empty"),
        ("Widget", "0xa8", "zero-initialised instanced struct (0x14115eda0)", "None"),
        ("ActiveDialog", "0xb8", "null object pointer (qwords 0xb8..0xe0 zeroed)", "None"),
    ],
    "BCS_ChobiCommand_WaitChoice": [
        ("Choices", "0x98", "empty TArray (+0x98 data, +0xa0 count)", "[]"),
        ("Widget", "0xa8", "zero-initialised instanced struct (0x14115eda0)", "None"),
        ("MaxWaitSeconds", "0xb8", "float32 0x00000000", "0.0"),
        ("ActiveWidget", "0xc0", "null object pointer (qword 0xc0 zeroed)", "None"),
    ],
    "BCS_ChobiCommand_WaitChoiceWithHelp": [
        ("Help", "0xe8", "empty TArray (+0xe8 data, +0xf0 count)", "[]"),
    ],
    "BCS_ChobiCommand_WaitEvent": [
        ("Tag", "0x98", "zero-initialised instanced struct (qword 0x98 zeroed)", "None"),
        ("MaxWaitSeconds", "0xa0", "float32 0x00000000 at native offset 0xa0 (schema 0xa8)", "0.0"),
    ],
    "BCS_ChobiCommand_WaitScriptTime": [
        ("Seconds", "0x98", "float32 0x00000000", "0.0"),
    ],
    "BCS_ChobiCommand_WaitMovieTime": [
        ("Seconds", "0x98", "float32 0x00000000", "0.0"),
        ("MaxWaitSeconds", "0x9c", "float32 0x41200000", "10.0"),
    ],
    "BCS_ChobiCommand_WaitPickKeyItems": [
        ("Items", "0x98", "empty TArray (+0x98 data, +0xa0 count)", "[]"),
        ("MoveTime", "0xa8", "float32 0x3eb33333", "0.35"),
        ("HoverScale", "0xac", "float32 0x3f933333", "1.15"),
        ("AppearTime", "0xb0", "float32 0x3f8ccccd", "1.1"),
        ("AppearOffset", "0xb8", "zeroed 16-byte struct (qwords 0xb8,0xc0)", "zeroed"),
        ("AppearStartScale", "0xc8", "float32 0x00000000; hidden float -2.5f at 0xcc", "0.0"),
        ("AppearFadeParameter", "0xd4", "FName via 0x141304720('O') at native 0xd4; extra float 1.0f at 0xd0; schema 0xd0", "O"),
        ("AppearInterval", "0xdc", "float32 0x3e19999a at native 0xdc; schema 0xd8", "0.15"),
        ("DropHeight", "0xe0", "byte 0 at 0xe0", "0"),
        ("DropHoldTime", "0xe4", "float32 0x41033333", "8.2"),
        ("DropTime", "0xe8", "float32 0x3daaaaab; hidden float 0.0f at 0xec", "0.083333336"),
        ("DropStretch", "0xf0", "64-bit constants 1.0 (0x3ff0000000000000), 0.88 (0x3fec28f5c0000000)", "1.0,0.88"),
        ("LandSquash", "0x100", "64-bit constants 1.04 (0x3ff0a3d700000000), 1.0 (0x3ff0000000000000)", "1.04,1.0"),
        ("LandSquashTime", "0x110", "64-bit constants 1.08 (0x3ff147ae20000000), 0.95 (0x3fee666660000000)", "1.08,0.95"),
        ("ShowInfo", "0x138", "byte 1 at native 0x138; schema 0x128", "true"),
    ],
    "BCS_ChobiCommand_WaitSelectGlass": [
        ("Remove", "0x98", "byte 0", "false"),
        ("PlacementHandler", "0xa0", "null object pointer (qword 0xa0 zeroed)", "None"),
        ("SelectionSubsystem", "0xa8", "null object pointer (qword 0xa8 zeroed)", "None"),
        ("GlassSelectInputOwner", "0xb0", "null object pointer (qword 0xb0 zeroed)", "None"),
        ("CandidateGlasses", "0xb8", "empty TArray (+0xb8 data, +0xc0 count)", "[]"),
    ],
    "BCS_ChobiCommand_WaitCameraFade": [
        ("MaxWaitSeconds", "0x98", "float32 0x41200000", "10.0"),
    ],
    "BCS_ChobiCommand_WaitFullscreenMovie": [
        ("MaxWaitSeconds", "0x98", "float32 0x41700000", "15.0"),
    ],
    "BCS_ChobiCommand_Dialogue": [
        ("WaitTimeAfterFinishTextAnimation", "0x98", "float32 0x00000000", "0.0"),
        ("Auto", "0x9c", "byte 0", "false"),
        ("MaxWaitSeconds", "0xa0", "float32 0x41f00000", "30.0"),
        ("TextSpeed", "0xa4", "float32 0x3f800000", "1.0"),
        ("Style", "0xa8", "byte 0 (enum)", "0"),
        ("Voice", "0xb0", "zero-initialised instanced struct (0x14115eda0)", "None"),
        ("VoiceComponent", "0xc0", "null object pointer (qword 0xc0 zeroed)", "None"),
    ],
    "BCS_ChobiCommand_DialogueNoVoice": [],
    "BCS_ChobiCommand_VoiceSyncDialogue": [],
    "BCS_ChobiCommand_ChoiceDialogue": [],
    "BCS_ChobiCommand_AcceptDialogue": [],
    "BCS_ChobiCommand_PlaySE": [
        ("Sound", "0x98", "zero-initialised instanced struct (0x14115eda0)", "None"),
        ("Volume", "0xa8", "float32 0x3f800000", "1.0"),
        ("Name", "0xac", "FName None (8 bytes; schema 0xb0)", "None"),
        ("Loop", "0xb4", "byte 0 (schema 0xb8)", "false"),
        ("FadeInTime", "0xb8", "float32 0x00000000 (schema 0xbc)", "0.0"),
        ("bKeepAfterScriptEnd", "0xbc", "byte 0 (schema 0xc0)", "false"),
    ],
    "BCS_ChobiCommand_StopSE": [
        ("Name", "0x98", "FName None (qword zeroed)", "None"),
        ("FadeOutTime", "0xa0", "float32 0x3f000000", "0.5"),
    ],
    "BCS_ChobiCommand_PlayBGM": [
        ("FadeInTime", "0xa8", "float32 0x3f800000", "1.0"),
        ("FadeOutTime", "0xac", "float32 0x3f800000", "1.0"),
        ("bKeepAfterScriptEnd", "0xb0", "byte 0", "false"),
    ],
    "BCS_ChobiCommand_StopBGM": [
        ("FadeOutTime", "0x98", "float32 0x3f800000", "1.0"),
    ],
    "BCS_ChobiCommand_SetBGMVolume": [
        ("Volume", "0x98", "float32 0x3f800000", "1.0"),
        ("Duration", "0x9c", "float32 0x3f000000", "0.5"),
        ("Wait", "0xa0", "byte 0", "false"),
    ],
    "BCS_ChobiCommand_PlayFamAnim": [
        ("Anim", "0x98", "zero-initialised instanced struct (0x14115eda0)", "None"),
        ("Wait", "0xa8", "byte 1", "true"),
        ("MaxWaitSeconds", "0xac", "float32 0x41f00000", "30.0"),
        ("HoldFirstFrame", "0xb0", "float32 0x00000000", "0.0"),
        ("AnimationProxy", "0xb8", "null object pointer (qword 0xb8 zeroed)", "None"),
    ],
    "BCS_ChobiCommand_PlayFamAnimNoVoice": [
        ("NoAnimationObjects", "0xc8", "byte 0", "false"),
        ("PlayerAnim", "0xd0", "zero-initialised instanced struct (0x14115eda0)", "None"),
        ("PlayerAnimMaxFrame", "0xe0", "int32 0", "0"),
        ("PlayerAnimAutoRemove", "0xe4", "byte 1 (word 0xe4=0x0001)", "true"),
        ("CameraOffsetOnPlay", "0xe5", "byte 0", "false"),
        ("CameraOffset", "0xe8", "zeroed 16-byte struct (0x14862d270, 16 zero bytes)", "zeroed"),
        ("Script", "0xf8", "zero-initialised struct (0x14862d280 zero, 0x14115eda0 at +0x100, word 0x110=0)", "None"),
    ],
    "BCS_ChobiCommand_PlayFamAnimKeepCamera": [],
    "BCS_ChobiCommand_PlaySearchFamAnim": [],
    "BCS_ChobiCommand_FadeIn": [
        ("Duration", "0x98", "float32 0x3f800000", "1.0"),
        ("Wait", "0x9c", "byte 1", "true"),
    ],
    "BCS_ChobiCommand_FadeOut": [
        ("Duration", "0x98", "float32 0x3f800000", "1.0"),
        ("Color", "0x9c", "dword 0xff000000 copied from 0x146945604 (opaque black)", "4278190080"),
        ("Wait", "0xa0", "byte 1", "true"),
    ],
    "BCS_ChobiCommand_StartMainGame": [
        ("EventScene", "0x98", "byte 0", "false"),
    ],
    "BCS_ChobiCommand_StartSearchMode": [
        ("Win", "0x98", "byte 1", "true"),
        ("EventScene", "0x99", "byte 0", "false"),
    ],
}

P09_CTOR_CLASSES = {"BCS_ChobiCommand_FadeIn", "BCS_ChobiCommand_FadeOut", "BCS_ChobiCommand_PlayBGM"}

# Named helper/constant evidence references recovered by agent-39.
EVIDENCE_REFS = [
    (0x144d563d0, "bcs_arm_wait_timer", "Clears completion byte +0x90, cancels old timer, if maxWait>0 and world valid binds weak world+0x88 and timer handle+0x80."),
    (0x144d56560, "bcs_cancel_wait_timer", "Cancels timer handle +0x80 when present and clears weak timer world/owner storage."),
    (0x144d56700, "bcs_complete_wait", "First call sets completion byte +0x90, cancels timer and tail-calls 0x144486980; later calls only cancel."),
    (0x144d56740, "bcs_command_context", "Tail-jump to 0x144d616a0 command context lookup."),
    (0x144d56750, "bcs_wait_skip_requested", "Returns command context != null && byte[ctx+0x135] != 0."),
    (0x144d8c7b0, "WaitChoice_Reset", "WaitChoice reset helper invoked at handler entry and cleanup branches."),
    (0x144d8d4a0, "WaitConfirm_Reset", "WaitConfirm reset helper."),
    (0x144d7c2a0, "Dialogue_Reset", "Dialogue reset helper called with tag 'R'; 'N'/'F' used on failure/finish paths."),
    (0x144d6a1e0, "PlayFamAnim_Reset", "PlayFamAnim handler reset helper."),
    (0x144d77540, "WaitPickKeyItems_Reset", "WaitPickKeyItems reset helper."),
    (0x144d6df80, "WaitSelectGlass_Reset", "WaitSelectGlass reset helper."),
    (0x144d8e920, "WaitMovieTime_Reset", "WaitMovieTime reset helper."),
    (0x144d5d300, "color_non_black", "Returns true when any RGB byte (bits 0..23) of packed color is non-zero; alpha ignored."),
    (0x144d5d1f0, "fade_object_valid", "Returns [fade_object+0x48] != 0."),
    (0x146945604, "opaque_black_constant", "Packed dword 0xff000000 copied by FadeOut constructor."),
    (0x1469262f8, "movie_tick_to_seconds", "Float64 constant 1e-7 used to convert WaitMovieTime ticks to seconds."),
    (0x14862d270, "camera_offset_zero_constants", "PlayFamAnimNoVoice constructor copies 16 zero bytes to +0xe8 and 8 zero bytes to +0xf8."),
    (0x14115eda0, "instanced_struct_empty_init", "Empty instanced-struct initializer used by several constructors."),
    (0x144d7b470, "ChoiceDialogue_Execute", "Shared ChoiceDialogue/AcceptDialogue handler acquiring target then tail-jumping to Dialogue."),
    (0x144d7c790, "Dialogue_Execute", "Shared Dialogue/DialogueNoVoice/VoiceSyncDialogue handler."),
    (0x144d8cbb0, "WaitChoice_Execute", "Shared WaitChoice/WaitChoiceWithHelp handler."),
    (0x144d6a3b0, "PlayFamAnim_Execute", "Shared PlayFamAnim/PlayFamAnimNoVoice/PlayFamAnimKeepCamera handler."),
    (0x144d6c540, "PlaySearchFamAnim_Execute", "Prechecks search-anim subsystem then tail-jumps to 0x144d6a3b0."),
]
EVIDENCE_REFS = [(va, name, summary or name) for va, name, summary in EVIDENCE_REFS]

RETURN_TEXT = {
    "void": "void_or_unspecified",
    "truefalse": "returns_true_and_false",
    "falsedyn": "returns_false_or_dynamic",
    "false": "returns_false",
}
GROUP_BY_CATEGORY = {"wait": "wait", "dialogue": "dialogue"}
CTOR_DEFAULT_NAMES = {"FadeIn", "FadeOut", "PlayBGM"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def json_bytes(obj) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8")


def type_text(t):
    kind = t["kind"]
    if "inner" in t:
        return kind + "<" + type_text(t["inner"]) + ">"
    if "struct" in t:
        return kind + "(" + t["struct"] + ")"
    return kind


def p09_value_text(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, int):
        return str(value)
    return str(value)


def build_specs(p09):
    specs = []
    for short in ORDER:
        cls = "BCS_ChobiCommand_" + short
        cmd = p09["commands"][cls]
        handler = cmd["handler"]
        contract, fully, shared, callbacks, note = META[short]
        fields = []
        overrides = NATIVE_OFFSETS.get(short, {})
        for prop in cmd["schema"]["properties"]:
            name = prop["name"]
            schema_offset = prop.get("offset", "")
            native_offset = schema_offset
            conflict = False
            field_note = ""
            if name in overrides:
                native_offset, conflict, field_note = overrides[name]
            fields.append({
                "name": name,
                "type": type_text(prop["type"]),
                "schema_offset": schema_offset,
                "native_offset": native_offset,
                "offset_conflict": conflict,
                "inherited": bool(prop.get("inherited", False)),
                "note": field_note,
            })
        specs.append({
            "short_name": short,
            "class_name": cls,
            "parent_class": cmd["parent"],
            "group": GROUP_BY_CATEGORY.get(cmd["category"], "external"),
            "category": cmd["category"],
            "event_kind": cmd["event_kind"],
            "return_contract": RETURN_TEXT[contract],
            "return_contract_code": contract,
            "in_schema": bool(handler.get("in_schema", False)),
            "fully_reversed": fully,
            "vtable_va": handler["vtable"],
            "slot84_va": handler["slot84_va"],
            "execute_va": handler["execute_va"],
            "ctor_va": handler["ctor_va"],
            "slot84_offset": handler["slot84_offset"],
            "execute_size": handler["execute_size"],
            "class_size": handler["class_size"],
            "decoded_exports": cmd["decoded_exports"],
            "shared_handler_group": shared,
            "shared_with": list(handler.get("shared_handler_with", [])),
            "callbacks": list(callbacks),
            "schema_fields": fields,
            "handler_note": note,
            "evidence": "exe handler %s size %d, ctor %s, vtable %s, slot84 %s; p09 contract + agent-39 capstone disassembly" % (
                handler["execute_va"], handler["execute_size"], handler["ctor_va"],
                handler["vtable"], handler["slot84_va"]),
        })
    return specs


def build_ctors(p09):
    p09_ctors = {c["class"]: c for c in p09["serialization"]["defaults_and_omissions"]["native_ctor_defaults"]}
    ctors = []
    for short in ORDER:
        cls = "BCS_ChobiCommand_" + short
        handler = p09["commands"][cls]["handler"]
        if cls in P09_CTOR_CLASSES:
            src = p09_ctors[cls]
            fields = [{
                "property": f["property"],
                "offset": f["offset"],
                "encoding": f["encoding"],
                "value": p09_value_text(f["value"]),
            } for f in src["fields"]]
            ctors.append({
                "class_name": cls,
                "ctor_va": src["ctor_va"],
                "provenance": "p09",
                "evidence": src["evidence"],
                "fields": fields,
            })
        else:
            fields = [{
                "property": prop,
                "offset": offset,
                "encoding": encoding,
                "value": value,
            } for prop, offset, encoding, value in CTOR_DEFAULTS[cls]]
            ctors.append({
                "class_name": cls,
                "ctor_va": handler["ctor_va"],
                "provenance": "agent39_disasm",
                "evidence": "capstone disassembly of shipping constructor %s; writes vtable %s" % (
                    handler["ctor_va"], handler["vtable"]),
                "fields": fields,
            })
    return ctors


def wait_state(armed=False, seconds=0.0, world=False, flag=False, notified=False):
    return {
        "timer_armed": armed,
        "timer_seconds": seconds,
        "world_bound": world,
        "completion_flag": flag,
        "completion_notified": notified,
    }


WAIT_OP_VECTORS = [
    {"name": "arm_positive_with_world", "ops": [{"op": "arm", "seconds": 5.0, "world_valid": True}],
     "expected": wait_state(True, 5.0, True)},
    {"name": "arm_zero_clears_timer", "ops": [{"op": "arm", "seconds": 0.0, "world_valid": True}],
     "expected": wait_state()},
    {"name": "arm_negative_clears_timer", "ops": [{"op": "arm", "seconds": -1.0, "world_valid": True}],
     "expected": wait_state()},
    {"name": "arm_positive_without_world", "ops": [{"op": "arm", "seconds": 5.0, "world_valid": False}],
     "expected": wait_state()},
    {"name": "arm_then_cancel", "ops": [{"op": "arm", "seconds": 5.0, "world_valid": True}, {"op": "cancel"}],
     "expected": wait_state()},
    {"name": "arm_then_complete_twice", "ops": [
        {"op": "arm", "seconds": 5.0, "world_valid": True}, {"op": "complete"}, {"op": "complete"}],
     "expected": wait_state(False, 0.0, False, True, True)},
    {"name": "complete_twice_without_arm", "ops": [{"op": "complete"}, {"op": "complete"}],
     "expected": wait_state(False, 0.0, False, True, True)},
    {"name": "arm_then_rearm", "ops": [
        {"op": "arm", "seconds": 5.0, "world_valid": True}, {"op": "arm", "seconds": 2.0, "world_valid": True}],
     "expected": wait_state(True, 2.0, True)},
    {"name": "arm_complete_rearm", "ops": [
        {"op": "arm", "seconds": 5.0, "world_valid": True}, {"op": "complete"},
        {"op": "arm", "seconds": 3.0, "world_valid": True}],
     "expected": wait_state(True, 3.0, True, False, True)},
]

WAIT_SKIP_VECTORS = [
    {"name": "skip_context_present", "context": {"context_present": True, "skip_requested": True}, "expected": True},
    {"name": "skip_context_missing", "context": {"context_present": False, "skip_requested": True}, "expected": False},
    {"name": "skip_flag_clear", "context": {"context_present": True, "skip_requested": False}, "expected": False},
    {"name": "skip_both_false", "context": {"context_present": False, "skip_requested": False}, "expected": False},
]

def path_for(handler: str) -> str:
    shared = META[handler][2]
    return shared if shared else handler


def V(name, handler, ret, decision, state=None, ctx=None, wait=None, calls=None, widget_sub=None):
    expected = {
        "return_value": ret,
        "path": path_for(handler),
        "decision": decision,
        "wait": wait if wait is not None else wait_state(),
    }
    if calls is not None:
        expected["calls"] = calls
    if widget_sub is not None:
        expected["widget_event_subscribed"] = widget_sub
    return {
        "name": name,
        "handler": handler,
        "state": state or {},
        "context": ctx or {},
        "expected": expected,
    }


C = "context_present"
VECTORS = [
    # ---- WaitScriptTime -------------------------------------------------
    V("wst_guard_missing", "WaitScriptTime", False, "guard_missing", calls=[]),
    V("wst_time_remaining", "WaitScriptTime", True, "time_remaining",
      state={"seconds": 5.0, "world_time_seconds": 10.0, "context_time_seconds": 7.0},
      ctx={C: True, "world_present": True}, calls=["notify_wait"]),
    V("wst_time_elapsed_equal", "WaitScriptTime", False, "time_elapsed",
      state={"seconds": 3.0, "world_time_seconds": 10.0, "context_time_seconds": 7.0},
      ctx={C: True, "world_present": True}, calls=[]),
    # ---- WaitNext -------------------------------------------------------
    V("wn_skip", "WaitNext", False, "skipped",
      state={"event_payload_ready": True},
      ctx={C: True, "world_present": True, "widget_context_present": True,
           "widget_present": True, "widget_class_valid": True, "skip_requested": True},
      calls=["reset:R"]),
    V("wn_guard_world_missing", "WaitNext", False, "guard_missing",
      ctx={C: True}, calls=["reset:R"]),
    V("wn_bind_failed", "WaitNext", False, "bind_failed",
      state={"event_payload_ready": True},
      ctx={C: True, "world_present": True, "widget_context_present": True,
           "widget_present": True, "widget_class_valid": True,
           "widget_delegate_bind_ok": False},
      calls=["reset:R", "subscribe:W"]),
    V("wn_payload_empty", "WaitNext", False, "payload_empty",
      state={"event_payload_ready": False},
      ctx={C: True, "world_present": True, "widget_context_present": True,
           "widget_present": True, "widget_class_valid": True},
      calls=["reset:R", "subscribe:W"]),
    V("wn_armed", "WaitNext", True, "armed",
      state={"event_payload_ready": True},
      ctx={C: True, "world_present": True, "widget_context_present": True,
           "widget_present": True, "widget_class_valid": True},
      calls=["reset:R", "subscribe:W", "arm_wait", "resolve_target"]),
    # ---- WaitEvent ------------------------------------------------------
    V("we_context_missing", "WaitEvent", False, "context_missing", calls=["reset:WaitEvent"]),
    V("we_no_tag", "WaitEvent", False, "no_tag",
      ctx={C: True, "world_present": True}, calls=["reset:WaitEvent"]),
    V("we_no_event_object", "WaitEvent", False, "no_event_object",
      state={"has_tag": True}, ctx={C: True, "world_present": True},
      calls=["reset:WaitEvent"]),
    V("we_no_event", "WaitEvent", False, "no_event",
      state={"has_tag": True, "event_received": False},
      ctx={C: True, "world_present": True, "event_object_present": True},
      calls=["reset:WaitEvent", "subscribe:W"]),
    V("we_armed", "WaitEvent", True, "armed",
      state={"has_tag": True, "event_received": True, "max_wait_seconds": 5.0},
      ctx={C: True, "world_present": True, "event_object_present": True},
      wait=wait_state(True, 5.0, True),
      calls=["reset:WaitEvent", "subscribe:W", "arm_wait"]),
    # ---- WaitChoice / WaitChoiceWithHelp --------------------------------
    V("wc_context_missing", "WaitChoice", False, "context_missing", calls=["reset:WaitChoice"]),
    V("wc_world_missing", "WaitChoice", False, "world_missing",
      ctx={C: True}, calls=["reset:WaitChoice"]),
    V("wc_no_choices", "WaitChoice", False, "no_choices",
      ctx={C: True, "world_present": True}, calls=["reset:WaitChoice"]),
    V("wc_widget_missing", "WaitChoice", False, "widget_missing",
      state={"choices_count": 2}, ctx={C: True, "world_present": True},
      calls=["reset:WaitChoice"]),
    V("wc_widget_invalid", "WaitChoice", False, "widget_invalid",
      state={"choices_count": 2},
      ctx={C: True, "world_present": True, "widget_present": True},
      calls=["reset:WaitChoice"]),
    V("wc_bind_failed", "WaitChoice", False, "bind_failed",
      state={"choices_count": 2},
      ctx={C: True, "world_present": True, "widget_present": True,
           "widget_class_valid": True, "widget_delegate_bind_ok": False},
      calls=["reset:WaitChoice", "bind_widget_event"]),
    V("wc_selected_skip", "WaitChoice", True, "selected",
      state={"choices_count": 2, "choices_selected": True, "max_wait_seconds": 5.0},
      ctx={C: True, "world_present": True, "widget_context_present": True,
           "skip_requested": True, "widget_present": True, "widget_class_valid": True},
      calls=["reset:WaitChoice", "select_skip_index", "bind_widget_event",
             "arm_wait", "widget_call", "cleanup:selected"],
      widget_sub=True),
    V("wc_canceled", "WaitChoice", True, "canceled",
      state={"choices_count": 2, "choice_canceled": True, "cancel_reason": 3,
             "max_wait_seconds": 5.0},
      ctx={C: True, "world_present": True, "widget_context_present": True,
           "widget_present": True, "widget_class_valid": True},
      wait=wait_state(False, 0.0, False, True, True),
      calls=["reset:WaitChoice", "select_default", "bind_widget_event",
             "arm_wait", "widget_call", "notify_cancel_reason", "complete_wait"],
      widget_sub=True),
    V("wc_widget_result_timer", "WaitChoice", True, "widget_result",
      state={"choices_count": 1, "wait_timer_fired": True, "max_wait_seconds": 5.0},
      ctx={C: True, "world_present": True, "widget_present": True,
           "widget_class_valid": True},
      wait=wait_state(True, 5.0, True),
      calls=["reset:WaitChoice", "bind_widget_event", "arm_wait", "widget_call"],
      widget_sub=True),
    V("wc_widget_result_bool", "WaitChoice", True, "widget_result",
      state={"choices_count": 1, "widget_call_true": True},
      ctx={C: True, "world_present": True, "widget_context_present": True,
           "widget_present": True, "widget_class_valid": True},
      calls=["reset:WaitChoice", "select_default", "bind_widget_event",
             "arm_wait", "widget_call"],
      widget_sub=True),
    V("wc_waiting", "WaitChoice", False, "waiting",
      state={"choices_count": 1, "max_wait_seconds": 2.0},
      ctx={C: True, "world_present": True, "widget_present": True,
           "widget_class_valid": True},
      calls=["reset:WaitChoice", "bind_widget_event", "arm_wait",
             "widget_call", "cancel_wait", "notify_owner"],
      widget_sub=True),
    V("wch_selected_same_handler", "WaitChoiceWithHelp", True, "selected",
      state={"choices_count": 1, "choices_selected": True, "max_wait_seconds": 1.0},
      ctx={C: True, "world_present": True, "widget_present": True,
           "widget_class_valid": True},
      calls=["reset:WaitChoice", "bind_widget_event", "arm_wait",
             "widget_call", "cleanup:selected"],
      widget_sub=True),
    # ---- WaitConfirm ----------------------------------------------------
    V("wcf_context_missing", "WaitConfirm", False, "context_missing",
      calls=["reset:WaitConfirm"]),
    V("wcf_world_missing", "WaitConfirm", False, "world_missing",
      ctx={C: True}, calls=["reset:WaitConfirm"]),
    V("wcf_no_active_dialogue", "WaitConfirm", False, "no_active_dialogue",
      ctx={C: True, "world_present": True}, calls=["reset:WaitConfirm"]),
    V("wcf_class_invalid", "WaitConfirm", False, "class_invalid",
      ctx={C: True, "world_present": True, "active_dialogue_widget_present": True,
           "active_dialogue_class_valid": False}, calls=["reset:WaitConfirm"]),
    V("wcf_world_bind_failed", "WaitConfirm", False, "world_bind_failed",
      ctx={C: True, "world_present": True, "active_dialogue_widget_present": True,
           "active_dialogue_class_valid": True, "confirm_world_bind_ok": False},
      calls=["reset:WaitConfirm"]),
    V("wcf_bind_failed", "WaitConfirm", False, "bind_failed",
      ctx={C: True, "world_present": True, "active_dialogue_widget_present": True,
           "active_dialogue_class_valid": True, "widget_delegate_bind_ok": False},
      calls=["reset:WaitConfirm", "set_widget_flag", "update_dialogs", "bind_delegate"]),
    V("wcf_pending", "WaitConfirm", False, "pending",
      ctx={C: True, "world_present": True, "active_dialogue_widget_present": True,
           "active_dialogue_class_valid": True, "confirm_optional_owner_present": True},
      calls=["reset:WaitConfirm", "set_widget_flag", "update_dialogs",
             "bind_delegate", "bind_owner", "arm_wait", "confirm_show"],
      widget_sub=True),
    V("wcf_confirmed", "WaitConfirm", True, "confirmed",
      state={"confirm_success": True},
      ctx={C: True, "world_present": True, "active_dialogue_widget_present": True,
           "active_dialogue_class_valid": True},
      wait=wait_state(False, 0.0, False, True, True),
      calls=["reset:WaitConfirm", "set_widget_flag", "update_dialogs",
             "bind_delegate", "arm_wait", "confirm_show", "complete_wait"],
      widget_sub=True),
    V("wcf_canceled", "WaitConfirm", True, "canceled",
      state={"confirm_cancel": True, "confirm_cancel_reason": 2},
      ctx={C: True, "world_present": True, "active_dialogue_widget_present": True,
           "active_dialogue_class_valid": True},
      wait=wait_state(False, 0.0, False, True, True),
      calls=["reset:WaitConfirm", "set_widget_flag", "update_dialogs",
             "bind_delegate", "arm_wait", "confirm_show",
             "notify_cancel_reason", "complete_wait"],
      widget_sub=True),
    # ---- WaitMovieTime --------------------------------------------------
    V("wmt_skipped", "WaitMovieTime", False, "skipped",
      ctx={"skip_requested": True}, calls=["reset:WaitMovieTime"]),
    V("wmt_movie_missing", "WaitMovieTime", False, "movie_missing",
      calls=["reset:WaitMovieTime"]),
    V("wmt_player_missing", "WaitMovieTime", False, "player_missing",
      ctx={"movie_object_present": True}, calls=["reset:WaitMovieTime"]),
    V("wmt_not_ticking", "WaitMovieTime", False, "not_ticking",
      ctx={"movie_object_present": True, "movie_player_present": True},
      calls=["reset:WaitMovieTime"]),
    V("wmt_elapsed_equal", "WaitMovieTime", False, "elapsed",
      state={"movie_elapsed_ticks": 10000000, "seconds": 1.0},
      ctx={"movie_object_present": True, "movie_player_present": True,
           "movie_ticking": True, "world_present": True},
      calls=["reset:WaitMovieTime"]),
    V("wmt_world_missing", "WaitMovieTime", False, "world_missing",
      state={"movie_elapsed_ticks": 1000000, "seconds": 1.0},
      ctx={"movie_object_present": True, "movie_player_present": True,
           "movie_ticking": True},
      calls=["reset:WaitMovieTime"]),
    V("wmt_armed", "WaitMovieTime", True, "armed",
      state={"movie_elapsed_ticks": 5000000, "seconds": 2.0, "max_wait_seconds": 5.0},
      ctx={"movie_object_present": True, "movie_player_present": True,
           "movie_ticking": True, "world_present": True},
      wait=wait_state(True, 5.0, True),
      calls=["reset:WaitMovieTime", "bind_timer"]),
    # ---- WaitFullscreenMovie -------------------------------------------
    V("wfm_world_missing", "WaitFullscreenMovie", False, "world_missing",
      calls=["clear_fields"]),
    V("wfm_movie_missing", "WaitFullscreenMovie", False, "movie_missing",
      ctx={"world_present": True}, calls=["clear_fields"]),
    V("wfm_movie_id_zero", "WaitFullscreenMovie", False, "movie_id_zero",
      state={"movie_id": 0},
      ctx={"world_present": True, "fullscreen_movie_object_present": True},
      calls=["clear_fields"]),
    V("wfm_armed", "WaitFullscreenMovie", True, "armed",
      state={"movie_id": 42, "max_wait_seconds": 5.0},
      ctx={"world_present": True, "fullscreen_movie_object_present": True},
      wait=wait_state(True, 5.0, True),
      calls=["clear_fields", "bind_delegate"]),
    # ---- WaitPickKeyItems ----------------------------------------------
    V("wpki_guard_missing", "WaitPickKeyItems", False, "guard_missing",
      calls=["reset:WaitPickKeyItems"]),
    V("wpki_selection_missing", "WaitPickKeyItems", False, "selection_missing",
      ctx={C: True, "world_present": True}, calls=["reset:WaitPickKeyItems"]),
    V("wpki_no_items", "WaitPickKeyItems", False, "no_items",
      ctx={C: True, "world_present": True, "selection_subsystem_present": True},
      calls=["reset:WaitPickKeyItems"]),
    V("wpki_no_resolved_items", "WaitPickKeyItems", False, "no_resolved_items",
      state={"items_count": 2, "resolved_item_count": 0},
      ctx={C: True, "world_present": True, "selection_subsystem_present": True},
      calls=["reset:WaitPickKeyItems"]),
    V("wpki_bind_failed", "WaitPickKeyItems", False, "bind_failed",
      state={"items_count": 2, "resolved_item_count": 2},
      ctx={C: True, "world_present": True, "selection_subsystem_present": True,
           "widget_delegate_bind_ok": False},
      calls=["reset:WaitPickKeyItems", "resolve_items"]),
    V("wpki_armed", "WaitPickKeyItems", True, "armed",
      state={"items_count": 2, "resolved_item_count": 2, "max_wait_seconds": 4.0},
      ctx={C: True, "world_present": True, "selection_subsystem_present": True},
      wait=wait_state(True, 4.0, True),
      calls=["reset:WaitPickKeyItems", "resolve_items", "arm_wait"]),
    # ---- WaitSelectGlass ------------------------------------------------
    V("wsg_context_missing", "WaitSelectGlass", False, "context_missing",
      calls=["reset:WaitSelectGlass"]),
    V("wsg_selection_missing", "WaitSelectGlass", False, "selection_missing",
      ctx={C: True}, calls=["reset:WaitSelectGlass"]),
    V("wsg_placement_missing", "WaitSelectGlass", False, "placement_missing",
      state={"placement_handler_present": False},
      ctx={C: True, "selection_subsystem_present": True},
      calls=["reset:WaitSelectGlass", "setup_selection"]),
    V("wsg_placement_invalid", "WaitSelectGlass", False, "placement_invalid",
      state={"placement_class_valid": False},
      ctx={C: True, "selection_subsystem_present": True},
      calls=["reset:WaitSelectGlass", "setup_selection"]),
    V("wsg_no_candidates", "WaitSelectGlass", False, "no_candidates",
      state={"max_wait_seconds": 2.0},
      ctx={C: True, "world_present": True, "selection_subsystem_present": True},
      calls=["reset:WaitSelectGlass", "setup_selection", "arm_wait"]),
    V("wsg_rejected", "WaitSelectGlass", False, "rejected",
      state={"candidate_glasses_present": True, "selection_rejected": True,
             "max_wait_seconds": 2.0},
      ctx={C: True, "world_present": True, "selection_subsystem_present": True},
      calls=["reset:WaitSelectGlass", "setup_selection", "arm_wait"]),
    V("wsg_matched", "WaitSelectGlass", True, "matched",
      state={"candidate_glasses_present": True, "active_glass_match": True,
             "max_wait_seconds": 2.0},
      ctx={C: True, "world_present": True, "selection_subsystem_present": True},
      wait=wait_state(True, 2.0, True),
      calls=["reset:WaitSelectGlass", "setup_selection", "arm_wait", "select_active"]),
    V("wsg_requested", "WaitSelectGlass", True, "requested",
      state={"candidate_glasses_present": True, "active_glass_match": False,
             "max_wait_seconds": 2.0},
      ctx={C: True, "world_present": True, "selection_subsystem_present": True},
      wait=wait_state(True, 2.0, True),
      calls=["reset:WaitSelectGlass", "setup_selection", "arm_wait", "request_select"]),
    # ---- WaitCameraFade -------------------------------------------------
    V("wcfd_viewport_missing", "WaitCameraFade", False, "viewport_missing", calls=[]),
    V("wcfd_skipped", "WaitCameraFade", False, "skipped",
      ctx={"viewport_present": True, "skip_requested": True}, calls=[]),
    V("wcfd_layer_disabled", "WaitCameraFade", False, "fade_layer_disabled",
      ctx={"viewport_present": True}, calls=[]),
    V("wcfd_inactive", "WaitCameraFade", False, "fade_inactive",
      ctx={"viewport_present": True, "viewport_fade_layer_enabled": True}, calls=[]),
    V("wcfd_no_world", "WaitCameraFade", True, "no_world",
      state={"max_wait_seconds": 3.0},
      ctx={"viewport_present": True, "viewport_fade_layer_enabled": True,
           "viewport_fade_active": True},
      wait=wait_state(False, 0.0, False, True, True),
      calls=["complete_no_world"]),
    V("wcfd_armed", "WaitCameraFade", True, "armed",
      state={"max_wait_seconds": 3.0},
      ctx={"viewport_present": True, "viewport_fade_layer_enabled": True,
           "viewport_fade_active": True, "world_present": True},
      wait=wait_state(True, 3.0, True), calls=["bind_timer"]),
]

VECTORS += [
    # ---- Dialogue family -------------------------------------------------
    V("dlg_cleanup_existing_active", "Dialogue", False, "existing_active",
      ctx={C: True, "skip_requested": False, "dialogue_existing_active": True},
      calls=["reset:R", "cleanup_existing"]),
    V("dlg_cleanup_then_ctx_missing", "Dialogue", False, "context_missing",
      ctx={C: True, "skip_requested": False, "dialogue_existing_active": False},
      calls=["reset:R", "cleanup_existing", "finish_other_dialogue"]),
    V("dlg_context_missing", "Dialogue", False, "context_missing",
      ctx={C: True, "skip_requested": True}, calls=["reset:R"]),
    V("dlg_widget_context_missing", "Dialogue", False, "widget_context_missing",
      ctx={C: True, "skip_requested": True, "dialogue_context_present": True},
      calls=["reset:R"]),
    V("dlg_bind_failed", "Dialogue", False, "bind_failed",
      ctx={C: True, "skip_requested": True, "dialogue_context_present": True,
           "dialogue_widget_context_present": True, "dialogue_callbacks_bind_ok": False},
      calls=["reset:R", "setup_speech"]),
    V("dlg_text_missing", "Dialogue", False, "text_missing",
      ctx={C: True, "skip_requested": True, "dialogue_context_present": True,
           "dialogue_widget_context_present": True, "dialogue_text_object_present": False},
      calls=["reset:R", "setup_speech", "reset:N"]),
    V("dlg_started", "Dialogue", True, "started",
      ctx={C: True, "skip_requested": True, "dialogue_context_present": True,
           "dialogue_widget_context_present": True, "dialogue_text_object_present": True},
      calls=["reset:R", "setup_speech", "start_text"]),
    V("dlg_global_cleanup_started", "Dialogue", True, "started",
      ctx={C: True, "skip_requested": True, "dialogue_global_active": True,
           "dialogue_existing_active": False, "dialogue_context_present": True,
           "dialogue_widget_context_present": True, "dialogue_text_object_present": True},
      calls=["reset:R", "cleanup_existing", "finish_other_dialogue",
             "setup_speech", "start_text"]),
    V("dlnv_started_shared", "DialogueNoVoice", True, "started",
      ctx={C: True, "skip_requested": True, "dialogue_context_present": True,
           "dialogue_widget_context_present": True, "dialogue_text_object_present": True},
      calls=["reset:R", "setup_speech", "start_text"]),
    V("vsd_started_shared", "VoiceSyncDialogue", True, "started",
      ctx={C: True, "skip_requested": True, "dialogue_context_present": True,
           "dialogue_widget_context_present": True, "dialogue_text_object_present": True},
      calls=["reset:R", "setup_speech", "start_text"]),
    # ---- ChoiceDialogue / AcceptDialogue --------------------------------
    V("cd_context_missing", "ChoiceDialogue", False, "context_missing", calls=[]),
    V("cd_target_missing", "ChoiceDialogue", False, "target_missing",
      ctx={"dialogue_context_present": True}, calls=[]),
    V("cd_target_rejected", "ChoiceDialogue", False, "target_rejected",
      ctx={"dialogue_context_present": True, "dialogue_target_present": True,
           "dialogue_target_rejected": True}, calls=[]),
    V("cd_tail_started", "ChoiceDialogue", True, "tail_started",
      ctx={C: True, "skip_requested": True, "dialogue_context_present": True,
           "dialogue_target_present": True, "dialogue_widget_context_present": True,
           "dialogue_text_object_present": True},
      calls=["acquire_target", "reset:R", "setup_speech", "start_text"]),
    V("cd_tail_widget_ctx_missing", "ChoiceDialogue", False, "tail_widget_context_missing",
      ctx={C: True, "skip_requested": True, "dialogue_context_present": True,
           "dialogue_target_present": True},
      calls=["acquire_target", "reset:R"]),
    V("ad_tail_started_shared", "AcceptDialogue", True, "tail_started",
      ctx={C: True, "skip_requested": True, "dialogue_context_present": True,
           "dialogue_target_present": True, "dialogue_widget_context_present": True,
           "dialogue_text_object_present": True},
      calls=["acquire_target", "reset:R", "setup_speech", "start_text"]),
    # ---- PlaySE ----------------------------------------------------------
    V("pse_sound_unresolved", "PlaySE", False, "sound_unresolved",
      ctx={"audio_present": True}, calls=[]),
    V("pse_skip_noop", "PlaySE", False, "skip_noop",
      state={"sound_resolved": True},
      ctx={"audio_present": True, "skip_requested": True}, calls=["query_sound"]),
    V("pse_audio_missing", "PlaySE", False, "audio_missing",
      state={"sound_resolved": True}, ctx={"audio_present": False},
      calls=["query_sound"]),
    V("pse_handle_missing", "PlaySE", False, "handle_missing",
      state={"sound_resolved": True},
      ctx={"audio_present": True, "audio_handle_ok": False},
      calls=["query_sound"]),
    V("pse_play_simple", "PlaySE", False, "issued",
      state={"sound_resolved": True, "volume": 0.0},
      ctx={"audio_present": True},
      calls=["query_sound", "acquire_handle", "play_simple", "attach_handle_cleanup"]),
    V("pse_play_advanced_keep", "PlaySE", False, "issued",
      state={"sound_resolved": True, "has_name": True, "volume": 1.0,
             "keep_after_script_end": True},
      ctx={"audio_present": True, "audio_handle_ok": False},
      calls=["query_sound", "play_advanced"]),
    V("pse_skip_playing_advanced", "PlaySE", False, "issued",
      state={"sound_resolved": True, "sound_is_playing": True, "volume": 0.0},
      ctx={"audio_present": True, "skip_requested": True},
      calls=["query_sound", "acquire_handle", "play_advanced", "attach_handle_cleanup"]),
    # ---- StopSE ----------------------------------------------------------
    V("sse_audio_missing", "StopSE", False, "audio_missing", calls=[]),
    V("sse_issued", "StopSE", False, "issued",
      ctx={"audio_present": True}, calls=["stop_se"]),
    # ---- PlayBGM ---------------------------------------------------------
    V("pbgm_audio_missing", "PlayBGM", False, "audio_missing", calls=[]),
    V("pbgm_sound_unresolved", "PlayBGM", False, "sound_unresolved",
      ctx={"audio_present": True}, calls=[]),
    V("pbgm_handle_missing", "PlayBGM", False, "handle_missing",
      state={"sound_resolved": True}, ctx={"audio_present": True, "audio_handle_ok": False},
      calls=["query_sound"]),
    V("pbgm_issued", "PlayBGM", False, "issued",
      state={"sound_resolved": True, "bgm_fade_in_time": 2.0, "bgm_fade_out_time": 1.0},
      ctx={"audio_present": True}, calls=["query_sound", "play_bgm"]),
    V("pbgm_issued_keep", "PlayBGM", False, "issued",
      state={"sound_resolved": True, "bgm_keep_after_script_end": True},
      ctx={"audio_present": True, "audio_handle_ok": False},
      calls=["query_sound", "play_bgm"]),
    # ---- StopBGM ---------------------------------------------------------
    V("sbgm_audio_missing", "StopBGM", False, "audio_missing", calls=[]),
    V("sbgm_issued", "StopBGM", False, "issued",
      ctx={"audio_present": True}, calls=["stop_bgm"]),
    # ---- SetBGMVolume ----------------------------------------------------
    V("sbv_audio_missing", "SetBGMVolume", False, "audio_missing", calls=[]),
    V("sbv_handle_missing", "SetBGMVolume", False, "handle_missing",
      ctx={"audio_present": True, "audio_handle_ok": False}, calls=[]),
    V("sbv_applied", "SetBGMVolume", False, "applied",
      state={"volume": 0.5, "duration": 1.0, "wait": False},
      ctx={"audio_present": True}, calls=["acquire_handle", "set_volume"]),
    V("sbv_armed", "SetBGMVolume", True, "armed",
      state={"volume": 0.5, "duration": 1.0, "wait": True},
      ctx={"audio_present": True, "world_present": True},
      wait=wait_state(True, 1.0, True), calls=["acquire_handle", "set_volume"]),
    V("sbv_skip_duration_zero", "SetBGMVolume", False, "applied",
      state={"volume": 0.5, "duration": 1.0, "wait": True},
      ctx={"audio_present": True, "skip_requested": True, "world_present": True},
      calls=["acquire_handle", "set_volume"]),
]

VECTORS += [
    # ---- PlayFamAnim family ---------------------------------------------
    V("pfa_context_missing", "PlayFamAnim", False, "context_missing",
      calls=["reset:PlayFamAnim"]),
    V("pfa_anim_context_missing", "PlayFamAnim", False, "anim_context_missing",
      ctx={C: True}, calls=["reset:PlayFamAnim"]),
    V("pfa_anim_unresolved", "PlayFamAnim", False, "anim_unresolved",
      ctx={C: True, "anim_context_present": True},
      calls=["reset:PlayFamAnim"]),
    V("pfa_handle_missing", "PlayFamAnim", False, "handle_missing",
      state={"anim_resolved": True, "anim_handle_valid": False},
      ctx={C: True, "anim_context_present": True},
      calls=["reset:PlayFamAnim", "setup_class_anim"]),
    V("pfa_armed_wait_false_special", "PlayFamAnim", True, "armed",
      state={"anim_resolved": True, "anim_type_special": True,
             "wait": False, "max_wait_seconds": 30.0},
      ctx={C: True, "anim_context_present": True, "world_present": True},
      wait=wait_state(True, 30.0, True),
      calls=["reset:PlayFamAnim", "setup_special_anim",
             "bind_anim_callbacks", "play_anim"]),
    V("pfa_armed_wait_true_hold", "PlayFamAnim", True, "armed",
      state={"anim_resolved": True, "wait": True, "max_wait_seconds": 30.0,
             "hold_first_frame": 2.0},
      ctx={C: True, "anim_context_present": True, "world_present": True},
      wait=wait_state(True, 32.0, True),
      calls=["reset:PlayFamAnim", "setup_class_anim",
             "bind_anim_callbacks", "play_anim"]),
    V("pfanv_armed_shared", "PlayFamAnimNoVoice", True, "armed",
      state={"anim_resolved": True, "wait": False, "max_wait_seconds": 5.0},
      ctx={C: True, "anim_context_present": True, "world_present": True},
      wait=wait_state(True, 5.0, True),
      calls=["reset:PlayFamAnim", "setup_class_anim",
             "bind_anim_callbacks", "play_anim"]),
    V("pfakc_armed_shared", "PlayFamAnimKeepCamera", True, "armed",
      state={"anim_resolved": True, "wait": False, "max_wait_seconds": 5.0},
      ctx={C: True, "anim_context_present": True, "world_present": True},
      wait=wait_state(True, 5.0, True),
      calls=["reset:PlayFamAnim", "setup_class_anim",
             "bind_anim_callbacks", "play_anim"]),
    # ---- PlaySearchFamAnim ----------------------------------------------
    V("psfa_context_missing", "PlaySearchFamAnim", False, "context_missing", calls=[]),
    V("psfa_subsystem_unavailable", "PlaySearchFamAnim", False, "search_anim_unavailable",
      ctx={C: True}, calls=[]),
    V("psfa_tail_anim_unresolved", "PlaySearchFamAnim", False, "tail_anim_unresolved",
      state={"anim_resolved": False},
      ctx={C: True, "search_anim_subsystem_present": True,
           "anim_context_present": True},
      calls=["reset:PlayFamAnim"]),
    V("psfa_tail_armed", "PlaySearchFamAnim", True, "tail_armed",
      state={"anim_resolved": True, "wait": True, "max_wait_seconds": 5.0,
             "hold_first_frame": 1.5},
      ctx={C: True, "search_anim_subsystem_present": True,
           "anim_context_present": True, "world_present": True},
      wait=wait_state(True, 6.5, True),
      calls=["reset:PlayFamAnim", "setup_class_anim",
             "bind_anim_callbacks", "play_anim"]),
    # ---- FadeIn ----------------------------------------------------------
    V("fi_context_missing", "FadeIn", False, "context_missing", calls=[]),
    V("fi_viewport_missing", "FadeIn", False, "viewport_missing",
      ctx={C: True}, calls=[]),
    V("fi_layer_immediate", "FadeIn", False, "immediate",
      state={"duration": 0.0, "wait": True},
      ctx={C: True, "viewport_present": True, "viewport_fade_layer_enabled": True},
      calls=["immediate_fade"]),
    V("fi_layer_not_wait", "FadeIn", False, "applied",
      state={"duration": 2.0, "wait": False},
      ctx={C: True, "viewport_present": True, "viewport_fade_layer_enabled": True,
           "world_present": True},
      calls=["fade_start", "notify_owner"]),
    V("fi_layer_armed", "FadeIn", True, "armed",
      state={"duration": 2.0, "wait": True},
      ctx={C: True, "viewport_present": True, "viewport_fade_layer_enabled": True,
           "fade_object_present": True, "fade_object_valid": True,
           "world_present": True},
      wait=wait_state(True, 2.0, True),
      calls=["fade_object_update", "fade_start"]),
    V("fi_no_layer_immediate", "FadeIn", False, "immediate",
      state={"duration": 0.0, "wait": True},
      ctx={C: True, "viewport_present": True}, calls=["immediate_fade"]),
    V("fi_no_layer_not_waiting", "FadeIn", False, "not_waiting",
      state={"duration": 2.0, "wait": False},
      ctx={C: True, "viewport_present": True}, calls=[]),
    V("fi_no_layer_armed", "FadeIn", True, "armed",
      state={"duration": 2.0, "wait": True},
      ctx={C: True, "viewport_present": True, "world_present": True},
      wait=wait_state(True, 2.0, True), calls=[]),
    # ---- FadeOut ---------------------------------------------------------
    V("fo_context_missing", "FadeOut", False, "context_missing", calls=[]),
    V("fo_viewport_missing", "FadeOut", False, "viewport_missing",
      ctx={C: True}, calls=[]),
    V("fo_nonblack_missing_fadeobj", "FadeOut", False, "fade_object_missing",
      state={"color": 0x00ff0000, "duration": 1.0, "wait": True},
      ctx={C: True, "viewport_present": True, "world_present": True}, calls=[]),
    V("fo_nonblack_armed", "FadeOut", True, "armed",
      state={"color": 0x00ff0000, "duration": 2.0, "wait": True},
      ctx={C: True, "viewport_present": True, "world_present": True,
           "fade_object_present": True, "fade_object_valid": True},
      wait=wait_state(True, 2.0, True), calls=["fade_object_nonblack"]),
    V("fo_nonblack_not_wait", "FadeOut", False, "applied",
      state={"color": 0x00ff0000, "duration": 2.0, "wait": False},
      ctx={C: True, "viewport_present": True, "world_present": True,
           "fade_object_present": True, "fade_object_valid": True},
      calls=["fade_object_nonblack"]),
    V("fo_black_immediate", "FadeOut", False, "immediate",
      state={"color": 0xff000000, "duration": 0.0, "wait": True},
      ctx={C: True, "viewport_present": True, "world_present": True},
      calls=["fade_start_black", "notify_owner", "immediate_fade"]),
    V("fo_black_applied_not_wait", "FadeOut", False, "applied",
      state={"color": 0xff000000, "duration": 2.0, "wait": False},
      ctx={C: True, "viewport_present": True, "world_present": True},
      calls=["fade_start_black", "notify_owner"]),
    V("fo_black_armed", "FadeOut", True, "armed",
      state={"color": 0xff000000, "duration": 2.0, "wait": True},
      ctx={C: True, "viewport_present": True, "world_present": True,
           "fade_object_present": True, "fade_object_valid": True},
      wait=wait_state(True, 2.0, True),
      calls=["fade_object_update", "fade_start_black"]),
    V("fo_skip_duration_zero", "FadeOut", False, "immediate",
      state={"color": 0xff000000, "duration": 2.0, "wait": True},
      ctx={C: True, "viewport_present": True, "world_present": True,
           "skip_requested": True},
      calls=["fade_start_black", "notify_owner", "immediate_fade"]),
    # ---- StartMainGame / StartSearchMode --------------------------------
    V("smg_subsystem_missing", "StartMainGame", False, "subsystem_missing", calls=[]),
    V("smg_issued", "StartMainGame", False, "issued",
      state={"event_scene": True},
      ctx={C: True, "main_game_subsystem_present": True},
      calls=["start_main_game"]),
    V("ssm_subsystem_missing", "StartSearchMode", False, "subsystem_missing", calls=[]),
    V("ssm_issued", "StartSearchMode", False, "issued",
      state={"win_flag": True, "event_scene": False},
      ctx={C: True, "search_subsystem_present": True},
      calls=["start_search_mode"]),
]

def build_outputs():
    p09 = json.loads(P09_PATH.read_text(encoding="utf-8"))
    decoded = json.loads(DECODED_PATH.read_text(encoding="utf-8"))
    specs = build_specs(p09)
    ctors = build_ctors(p09)

    assert len(specs) == 29 and [s["short_name"] for s in specs] == ORDER
    assert all(s["in_schema"] for s in specs)
    assert len(ctors) == 29 and all(c["fields"] or c["class_name"] in (
        "BCS_ChobiCommand_WaitNext", "BCS_ChobiCommand_DialogueNoVoice",
        "BCS_ChobiCommand_VoiceSyncDialogue", "BCS_ChobiCommand_ChoiceDialogue",
        "BCS_ChobiCommand_AcceptDialogue", "BCS_ChobiCommand_PlayFamAnimKeepCamera",
        "BCS_ChobiCommand_PlaySearchFamAnim") for c in ctors)
    names = [v["name"] for v in VECTORS]
    assert len(names) == len(set(names)), "duplicate handler vector names"
    covered = {v["handler"] for v in VECTORS}
    assert covered == set(ORDER), "uncovered handlers: %s" % sorted(set(ORDER) - covered)

    # Cross-check decoded scripts against the p09 contract and per-class counts.
    classes = {s["class_name"]: s for s in specs}
    usage = {s["class_name"]: {"decoded_exports": 0, "scripts": 0} for s in specs}
    scripts_with_family = 0
    for asset in decoded["assets"]:
        seen = set()
        for exp in asset["exports"]:
            cls = exp.get("class_name")
            if cls in usage:
                usage[cls]["decoded_exports"] += 1
                seen.add(cls)
        for cls in seen:
            usage[cls]["scripts"] += 1
        if seen:
            scripts_with_family += 1
    family_exports_total = sum(u["decoded_exports"] for u in usage.values())
    assert decoded["counts"]["assets"] == 126
    assert p09["validation_126_scripts"]["counts"]["scripts"] == 126
    assert p09["validation_126_scripts"]["counts"]["command_exports"] == 6054
    assert p09["validation_126_scripts"]["counts"]["exports_total"] == 6547
    for short in ORDER:
        cls = "BCS_ChobiCommand_" + short
        assert usage[cls]["decoded_exports"] == classes[cls]["decoded_exports"], (
            short, usage[cls]["decoded_exports"], classes[cls]["decoded_exports"])
    assert family_exports_total == 2130, family_exports_total

    input_hashes = {
        "analysis/gameplay/eventscript_vm_recovered.json": {
            "sha256": sha256_file(P09_PATH), "bytes": P09_PATH.stat().st_size},
        "analysis/gameplay/event_scripts_decoded.json": {
            "sha256": sha256_file(DECODED_PATH), "bytes": DECODED_PATH.stat().st_size},
    }
    builder_path = Path(__file__).resolve()
    source_hashes = {
        "algorithm": "sha256",
        "committed_inputs": input_hashes,
        "builder": {"path": BUILDER, "sha256": sha256_file(builder_path),
                    "bytes": builder_path.stat().st_size},
    }

    conflicts = []
    for spec in specs:
        for field in spec["schema_fields"]:
            if field["offset_conflict"]:
                conflicts.append({
                    "class_name": spec["class_name"],
                    "short_name": spec["short_name"],
                    "property": field["name"],
                    "schema_offset": field["schema_offset"],
                    "native_offset": field["native_offset"],
                    "note": field["note"],
                })

    limitations = [{
        "short_name": s["short_name"],
        "class_name": s["class_name"],
        "fully_reversed": s["fully_reversed"],
        "handler_note": s["handler_note"],
    } for s in specs if not s["fully_reversed"]]

    group_counts = {"wait": 0, "dialogue": 0, "external": 0}
    contract_counts = {}
    for s in specs:
        group_counts[s["group"]] += 1
        contract_counts[s["return_contract"]] = contract_counts.get(s["return_contract"], 0) + 1
    rev_true = sum(1 for s in specs if s["fully_reversed"])
    rev_false = len(specs) - rev_true
    ctor_fields_total = sum(len(c["fields"]) for c in ctors)
    p09_ctor_count = sum(1 for c in ctors if c["provenance"] == "p09")
    disasm_ctor_count = sum(1 for c in ctors if c["provenance"] == "agent39_disasm")
    vector_counts_by_handler = {short: 0 for short in ORDER}
    for v in VECTORS:
        vector_counts_by_handler[v["handler"]] += 1

    meta = {
        "schema": SCHEMA,
        "task": TASK,
        "title": "Recovered BCS wait/dialogue/external command family (29 classes) from the shipping UE 5.8 executable",
        "builder": BUILDER,
        "source_hashes": source_hashes,
        "provenance": {
            "executable": {
                "path": "C:/dgps4-cache/original/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
                "image_base": "0x140000000",
                "sha256": p09.get("provenance", {}).get("executable", {}).get("sha256", ""),
            },
            "method": [
                "p09 contract metadata (classes, schema, handler VAs, exports) cross-checked against analysis/gameplay/eventscript_vm_recovered.json",
                "capstone disassembly of 29 Execute bodies, 29 constructors and shared wait helpers from the original shipping exe",
                "126 decoded EventScripts scanned for family class usage and export counts",
            ],
            "class_scope": "29 BCS_ChobiCommand classes: 11 wait, 5 dialogue, 13 external-block audio/animation/fade/flow",
            "vector_model": "Function-level host evaluation vectors encode recovered branch order using explicit presence/outcome fields for engine subsystems; they are not reconstructed UE object memory layouts.",
        },
        "summary": {
            "classes": len(specs),
            "groups": group_counts,
            "decoded_exports_total": family_exports_total,
            "return_contracts": contract_counts,
            "fully_reversed_true": rev_true,
            "fully_reversed_false": rev_false,
            "schema_properties_total": sum(len(s["schema_fields"]) for s in specs),
            "schema_native_offset_conflicts": len(conflicts),
            "ctor_default_classes": len(ctors),
            "ctor_default_fields": ctor_fields_total,
            "p09_ctor_classes": p09_ctor_count,
            "agent39_disasm_ctor_classes": disasm_ctor_count,
            "handler_vectors": len(VECTORS),
            "wait_op_vectors": len(WAIT_OP_VECTORS),
            "wait_skip_vectors": len(WAIT_SKIP_VECTORS),
        },
        "handlers": specs,
        "ctor_defaults": ctors,
        "schema_native_conflicts": conflicts,
        "evidence_refs": [
            {"va": "0x%x" % va, "name": name, "summary": summary}
            for va, name, summary in EVIDENCE_REFS
        ],
        "wait_helpers": {
            "arm_wait": {"va": "0x144d563d0", "semantics": "completion_flag=false; cancel old timer; if max_wait_seconds>0 && world_valid: timer_armed=true, timer_seconds=max_wait_seconds, world_bound=true"},
            "cancel_wait": {"va": "0x144d56560", "semantics": "timer_armed=false; timer_seconds=0; world_bound=false"},
            "complete_wait": {"va": "0x144d56700", "semantics": "if completion_flag already set: cancel and return false; else completion_flag=true, cancel, completion_notified=true, return true"},
            "skip_requested": {"va": "0x144d56750", "semantics": "context_present && skip_requested"},
        },
        "handler_vector_counts_by_handler": vector_counts_by_handler,
        "validation_126_scripts": {
            "p09_counts": p09["validation_126_scripts"]["counts"],
            "decoded_counts": decoded["counts"],
            "scripts_with_family_commands": scripts_with_family,
            "family_exports_total": family_exports_total,
            "per_class_usage": usage,
            "all_checks_passed": True,
        },
        "limitations": limitations,
        "unknowns": [
            "U6: CDO/native default object values are not available from cooked assets; constructor defaults below are shipping ctor writes, not CDO values.",
            "U8: downstream callees of several bound delegates (e.g. 0x144d759c0, 0x144d74ec0, 0x144d8ec40, 0x144d68de0, 0x144d8e800) are invoked by engine callbacks after Execute returns and are not evaluated by handler vectors.",
            "U11: base CBS_Command_Dialogue / BCS_ChobiCommand_SubLevelBase properties remain the owner of agent-2's exe-side closure task; this slice records only the p09 schema view and observed native offsets in these 29 classes.",
            "Partial handlers (8 classes): WaitConfirm, WaitPickKeyItems, WaitSelectGlass, Dialogue, DialogueNoVoice, VoiceSyncDialogue, ChoiceDialogue and AcceptDialogue have fully_reversed=false with explicit limitation notes.",
            "WaitChoice outcome fields (choices_selected, choice_canceled, cancel_reason, widget_call_true) model state produced between handler entry and the widget virtual call; they are vector inputs, not serialized command properties.",
            "PlayFamAnim closure delegates bound on the animation handle (+0x30/+0x58) are documented but their downstream code is outside Execute.",
        ],
    }

    vectors = {
        "schema": VECTOR_SCHEMA,
        "task": TASK,
        "builder": BUILDER,
        "source_hashes": source_hashes,
        "defaults_note": "All BcsCommandState and BcsHostContext fields start false/0 except widget_delegate_bind_ok, audio_handle_ok, active_dialogue_class_valid, confirm_world_bind_ok, placement_handler_present, placement_class_valid and timer_callback_registered which default true. Each vector lists only explicit non-default inputs plus required positives.",
        "counts": {
            "handler_vectors": len(VECTORS),
            "wait_op_vectors": len(WAIT_OP_VECTORS),
            "wait_skip_vectors": len(WAIT_SKIP_VECTORS),
            "handlers_covered": len(covered),
        },
        "handler_vectors": VECTORS,
        "wait_operations": WAIT_OP_VECTORS,
        "wait_skip": WAIT_SKIP_VECTORS,
    }
    return meta, vectors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify committed outputs match a fresh rebuild")
    args = ap.parse_args(argv)
    meta, vectors = build_outputs()
    targets = [(OUT_META, json_bytes(meta)), (OUT_VECTORS, json_bytes(vectors))]
    ok = True
    for path, data in targets:
        rel = path.relative_to(REPO)
        if args.check:
            same = path.exists() and path.read_bytes() == data
            print(("OK   " if same else "DIFF ") + str(rel) + " bytes=%d sha256=%s" % (
                len(data), sha256_bytes(data)))
            ok = ok and same
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            print("wrote %s bytes=%d sha256=%s" % (rel, len(data), sha256_bytes(data)))
    s = meta["summary"]
    print("summary: classes=%d groups=%s exports=%d reversed=%d/%d conflicts=%d ctor_fields=%d vectors=%d wait_ops=%d wait_skip=%d" % (
        s["classes"], s["groups"], s["decoded_exports_total"], s["fully_reversed_true"],
        s["classes"], s["schema_native_offset_conflicts"], s["ctor_default_fields"],
        s["handler_vectors"], s["wait_op_vectors"], s["wait_skip_vectors"]))
    return 0 if (ok or not args.check) else 1


if __name__ == "__main__":
    raise SystemExit(main())

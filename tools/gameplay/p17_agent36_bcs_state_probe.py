#!/usr/bin/env python3
"""Independent exe probe + vector oracle for p17 agent-36 BCS state handlers.

Slice: the 128 BCS_ChobiCommand_* classes left after agent-39's 29
wait/dialogue/audio/anim/fade wrappers.  Of those, 33 Execute bodies are fully
modeled here; the other 95 are catalogued from the p09 dossier and the shipping
PE without implementing guessed semantics.

The probe re-derives from the shipping exe (independent of the p09 pseudocode):
  * Execute VA/size and .pdata RUNTIME_FUNCTION exact range
  * direct call targets (in order), virtual-call slots, command/host field
    displacements, immediate constants
  * UTF-16 FName string literals passed to 0x141304720
  * ctor field default stores (disassembling each ctor_va)
  * return contract shape (constant false / conditional yield / dynamic bool)

It then emits:
  analysis/gameplay/p17_agent36_bcs_state_handlers.json   (128-entry catalog)
  tests/vectors/p17_agent36_bcs_state_vectors.json        (Python-oracle vectors)

Usage:
  python tools/gameplay/p17_agent36_bcs_state_probe.py --build
  python tools/gameplay/p17_agent36_bcs_state_probe.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

try:
    import capstone
    import pefile
except ImportError as exc:  # pragma: no cover
    raise SystemExit("pefile and capstone are required: %s" % exc)

ROOT = Path(__file__).resolve().parents[2]
EXE_PATH = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DOSSIER_PATH = ROOT / "analysis/gameplay/eventscript_vm_recovered.json"
MANIFEST_PATH = ROOT / "analysis/gameplay/p17_agent36_bcs_state_handlers.json"
VECTORS_PATH = ROOT / "tests/vectors/p17_agent36_bcs_state_vectors.json"

# Agent-39's delivered 29 BCS wait/dialogue/external handlers (see
# reports/helpers/p17-agent-39.md).  These are NOT part of this slice.
AGENT39_COVERED = {
    "AcceptDialogue", "ChoiceDialogue", "Dialogue", "DialogueNoVoice",
    "FadeIn", "FadeOut", "PlayBGM", "PlayFamAnim", "PlayFamAnimKeepCamera",
    "PlayFamAnimNoVoice", "PlaySE", "PlaySearchFamAnim", "SetBGMVolume",
    "StartMainGame", "StartSearchMode", "StopBGM", "StopSE",
    "VoiceSyncDialogue", "WaitCameraFade", "WaitChoice", "WaitChoiceWithHelp",
    "WaitConfirm", "WaitEvent", "WaitFullscreenMovie", "WaitMovieTime",
    "WaitNext", "WaitPickKeyItems", "WaitScriptTime", "WaitSelectGlass",
}

PREFIX = "BCS_ChobiCommand_"

# ---------------------------------------------------------------------------
# Modeled handler expectations (all targets are shipping-exe VAs).
# `calls` preserves order and duplicates; `slots` are virtual-call slots;
# `cmd_fields` are offsets read from the command object (>= 0x98);
# `host_fields` are offsets of inline host-object accesses (weakptr / fields);
# `struct_fields` is the fade-gate weak-object check layout;
# `immediates` are 32-bit immediates that must appear in the Execute body;
# `ctor_defaults` maps an offset to exact little-endian bytes written by ctor.
# ---------------------------------------------------------------------------
MODELED = {
    "AddCoin": {
        "semantics": "add_coin_saturating",
        "summary": "root->save; sum = i64(i32(save+0x238)) + i64(i32(cmd+0x98)); saturate to [INT32_MIN,INT32_MAX]; call 0x144e12810(save, u32(sum))",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56d30", "0x144e12810"],
        "slots": [],
        "cmd_fields": ["0x98"],
        "host_fields": ["0x238"],
        "struct_fields": [],
        "immediates": ["0x7fffffff", "0x80000000"],
        "ctor_defaults": {"0x98": "00000000"},
    },
    "AdvanceChallengeRounds": {
        "semantics": "advance_challenge_rounds",
        "summary": "root->save; a=u32(0x144e0a690(save, i32(cmd+0x98))); call 0x144e13590(save, i32(cmd+0x98), u32(a))",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56d30", "0x144e0a690", "0x144e13590"],
        "slots": [],
        "cmd_fields": ["0x98"],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {"0x98": "05000000"},
    },
    "ApplyBattleStartBonus": {
        "semantics": "apply_battle_start_bonus",
        "summary": "root; ctx=0x144d56ca0(root); call 0x144deb400(ctx)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56ca0", "0x144deb400"],
        "slots": [],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {},
    },
    "BoardEndFaceToCamera": {
        "semantics": "board_face_to_camera",
        "summary": "FName(L\"EndFaceToCamera\") at 0x147938b18; call 0x144d72770(cmd, FName)",
        "return_contract": "constant_false",
        "calls": ["0x141304720", "0x144d72770"],
        "slots": [],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "strings": [["0x147938b18", "EndFaceToCamera"]],
        "ctor_defaults": {},
    },
    "BoardFaceToCamera": {
        "semantics": "board_face_to_camera",
        "summary": "FName(L\"StartFaceToCamera\") at 0x147938af0; call 0x144d72770(cmd, FName)",
        "return_contract": "constant_false",
        "calls": ["0x141304720", "0x144d72770"],
        "slots": [],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "strings": [["0x147938af0", "StartFaceToCamera"]],
        "ctor_defaults": {},
    },
    "ClearFamRoomMorningTalk": {
        "semantics": "clear_fam_room_morning_talk",
        "summary": "root; save=0x144d56d30(root); if save: 0x144e08aa0(save); 0x144e06500(save)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56d30", "0x144e08aa0", "0x144e06500"],
        "slots": [],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {},
    },
    "EndBoardDrinkPreview": {
        "semantics": "board_drink_preview",
        "summary": "root; ui=0x144d56dc0(root); 0x144e189a0(ui)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56dc0", "0x144e189a0"],
        "slots": [],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {},
    },
    "EndMainGame": {
        "semantics": "end_or_restart_main_game",
        "summary": "if root: root2; ctx=0x144d56ca0(root2); call 0x144defc00(ctx)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56740", "0x144d56ca0", "0x144defc00"],
        "slots": [],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {},
    },
    "HideSearchFam": {
        "semantics": "toggle_search_fam",
        "summary": "root; if 0x144d573c0(root): obj=0x144d56c10(root); if obj: vtbl+0x348(obj, 1)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d573c0", "0x144d56c10"],
        "slots": ["0x348"],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {},
    },
    "LockInput": {
        "semantics": "lock_input",
        "summary": "if !(0.0f >= Seconds): v=0x144de49e0(); if v: FName(L\"Script\") at 0x1471a29b8; 0x144de5440(v, &local, v, FName, Seconds)",
        "return_contract": "constant_false",
        "calls": ["0x144de49e0", "0x141304720", "0x144de5440"],
        "slots": [],
        "cmd_fields": ["0x98"],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "strings": [["0x1471a29b8", "Script"]],
        "ctor_defaults": {"0x98": "00000000"},
    },
    "MarkPaintingSeen": {
        "semantics": "mark_painting_seen",
        "summary": "if 0x144e1aa10(cmd+0x98 qword): root->save; if 0x144e0d7d0(save, cmd+0x98 qword): 0x144e06500(save)",
        "return_contract": "constant_false",
        "calls": ["0x144e1aa10", "0x144d56740", "0x144d56d30", "0x144e0d7d0", "0x144e06500"],
        "slots": [],
        "cmd_fields": ["0x98"],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {"0x98": "0000000000000000"},
    },
    "MarkTipAcquired": {
        "semantics": "mark_tip_acquired",
        "summary": "root; save=0x144d56d30(root); call 0x144e0dc30(save, qword(cmd+0x98))",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56d30", "0x144e0dc30"],
        "slots": [],
        "cmd_fields": ["0x98"],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {"0x98": "0000000000000000"},
    },
    "PrepareBoardDrinkPreview": {
        "semantics": "board_drink_preview",
        "summary": "root; ui=0x144d56dc0(root); 0x144e1b770(ui)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56dc0", "0x144e1b770"],
        "slots": [],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {},
    },
    "RecordOneNight": {
        "semantics": "record_one_night",
        "summary": "root; save=0x144d56d30(root); if save: 0x144e0f100(save); 0x144e06500(save)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56d30", "0x144e0f100", "0x144e06500"],
        "slots": [],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {},
    },
    "ResetDepthOfField": {
        "semantics": "fade_reset",
        "summary": "weak gate; 0x144db5cc0(target, f32 Duration@0x98); if Wait@0x9c && Duration>0: 0x144d563d0(cmd), yield 1",
        "return_contract": "conditional_yield",
        "calls": ["0x142884850", "0x144cfbcb0", "0x144db5cc0", "0x144d563d0"],
        "slots": ["0x170"],
        "cmd_fields": ["0x98", "0x9c"],
        "host_fields": [],
        "struct_fields": ["0x10", "0x30", "0x38"],
        "immediates": [],
        "ctor_defaults": {"0x98": "0000003f", "0x9c": "00"},
    },
    "ResetScreenDark": {
        "semantics": "fade_reset",
        "summary": "weak gate; 0x144db5d80(target, f32 Duration@0x98); if Wait@0x9c && Duration>0: 0x144d563d0(cmd), yield 1",
        "return_contract": "conditional_yield",
        "calls": ["0x142884850", "0x144cfbcb0", "0x144db5d80", "0x144d563d0"],
        "slots": ["0x170"],
        "cmd_fields": ["0x98", "0x9c"],
        "host_fields": [],
        "struct_fields": ["0x10", "0x30", "0x38"],
        "immediates": [],
        "ctor_defaults": {"0x98": "0000003f", "0x9c": "00"},
    },
    "ResetVignette": {
        "semantics": "fade_reset",
        "summary": "weak gate; 0x144db5dd0(target, f32 Duration@0x98); if Wait@0x9c && Duration>0: 0x144d563d0(cmd), yield 1",
        "return_contract": "conditional_yield",
        "calls": ["0x142884850", "0x144cfbcb0", "0x144db5dd0", "0x144d563d0"],
        "slots": ["0x170"],
        "cmd_fields": ["0x98", "0x9c"],
        "host_fields": [],
        "struct_fields": ["0x10", "0x30", "0x38"],
        "immediates": [],
        "ctor_defaults": {"0x98": "0000003f", "0x9c": "00"},
    },
    "RestartMainGame": {
        "semantics": "end_or_restart_main_game",
        "summary": "if root: root2; ctx=0x144d56ca0(root2); call 0x144df5ed0(ctx)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56740", "0x144d56ca0", "0x144df5ed0"],
        "slots": [],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {},
    },
    "ResumeSearchMode": {
        "semantics": "resume_search_mode",
        "summary": "if root: root2; ui=0x144d56dc0(root2); call 0x144e1e040(ui)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56740", "0x144d56dc0", "0x144e1e040"],
        "slots": [],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {},
    },
    "SetCameraFOV": {
        "semantics": "set_camera_fov",
        "summary": "weak gate; target+0x29a0 = maxss(f32 FOV@0x98, 0.0f)",
        "return_contract": "constant_false",
        "calls": ["0x142884850", "0x144cfbcb0"],
        "slots": ["0x170"],
        "cmd_fields": ["0x98"],
        "host_fields": ["0x29a0"],
        "struct_fields": ["0x10", "0x30", "0x38"],
        "immediates": [],
        "ctor_defaults": {"0x98": "00000000"},
    },
    "SetChallengeBGMLevel": {
        "semantics": "set_challenge_bgm_level",
        "summary": "root; save=0x144d56d30(root); call 0x144e12700(save, i32(cmd+0x98))",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56d30", "0x144e12700"],
        "slots": [],
        "cmd_fields": ["0x98"],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {"0x98": "00000000"},
    },
    "SetFamInRoom": {
        "semantics": "set_fam_in_room",
        "summary": "root; save=0x144d56d30(root); 0x144e12aa0(save, u8 cmd+0x98); 0x144e06500(save)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56d30", "0x144e12aa0", "0x144e06500"],
        "slots": [],
        "cmd_fields": ["0x98"],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {"0x98": "00"},
    },
    "SetFamRoomDocumentsRead": {
        "semantics": "set_fam_room_documents_read",
        "summary": "root; ui=0x144d56dc0(root); call 0x144e1f400(ui, u8 cmd+0x98)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56dc0", "0x144e1f400"],
        "slots": [],
        "cmd_fields": ["0x98"],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {"0x98": "00"},
    },
    "SetGoddessFragmentDisplayHidden": {
        "semantics": "set_goddess_fragment_display_hidden",
        "summary": "root; ui=0x144d56dc0(root); *(u8*)(ui+0x228) = cmd.u8(0x98)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56dc0"],
        "slots": [],
        "cmd_fields": ["0x98"],
        "host_fields": ["0x228"],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {"0x98": "01"},
    },
    "SetPlayerInFamRoom": {
        "semantics": "set_player_in_fam_room",
        "summary": "root; ui=0x144d56dc0(root); call 0x144e200d0(ui, u8 cmd+0x98)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56dc0", "0x144e200d0"],
        "slots": [],
        "cmd_fields": ["0x98"],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {"0x98": "00"},
    },
    "SetPlayerLocation": {
        "semantics": "set_player_location",
        "summary": "if root: root2; actor=0x144d56ae0(root2); call 0x14240a3b0(actor, &cmd+0x98, 0, 0, 0)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56740", "0x144d56ae0", "0x14240a3b0"],
        "slots": [],
        "cmd_fields": ["0x98"],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {"0x98": "00" * 24},
    },
    "SetScreenDark": {
        "semantics": "set_screen_dark",
        "summary": "weak gate; 0x144db5fa0(target, DarkAdd@0x98, Duration@0x9c); if Wait@0xa0 && Duration>0: 0x144d563d0(cmd), yield 1",
        "return_contract": "conditional_yield",
        "calls": ["0x142884850", "0x144cfbcb0", "0x144db5fa0", "0x144d563d0"],
        "slots": ["0x170"],
        "cmd_fields": ["0x98", "0x9c", "0xa0"],
        "host_fields": [],
        "struct_fields": ["0x10", "0x30", "0x38"],
        "immediates": [],
        "ctor_defaults": {"0x98": "3333b33e", "0x9c": "0000003f", "0xa0": "00"},
    },
    "SetVignette": {
        "semantics": "set_vignette",
        "summary": "weak gate; 0x144db6010(target, Intensity@0x98, Duration@0x9c); if Wait@0xa0 && Duration>0: 0x144d563d0(cmd), yield 1",
        "return_contract": "conditional_yield",
        "calls": ["0x142884850", "0x144cfbcb0", "0x144db6010", "0x144d563d0"],
        "slots": ["0x170"],
        "cmd_fields": ["0x98", "0x9c", "0xa0"],
        "host_fields": [],
        "struct_fields": ["0x10", "0x30", "0x38"],
        "immediates": [],
        "ctor_defaults": {"0x98": "cdcccc3e", "0x9c": "0000003f", "0xa0": "00"},
    },
    "ShowBoardDrinkPreview": {
        "semantics": "board_drink_preview",
        "summary": "root; ui=0x144d56dc0(root); 0x144e17740(ui)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56dc0", "0x144e17740"],
        "slots": [],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {},
    },
    "ShowSearchFam": {
        "semantics": "toggle_search_fam",
        "summary": "root; if 0x144d573c0(root): obj=0x144d56c10(root); if obj: vtbl+0x348(obj, 0)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d573c0", "0x144d56c10"],
        "slots": ["0x348"],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {},
    },
    "StartComicNoSkip": {
        "semantics": "start_comic_no_skip",
        "summary": "b=0x144d8be60(cmd); mgr=0x144d55f90(cmd); if mgr: 0x144d56170(mgr, FName(L\"StartComicNoSkip\")); return b",
        "return_contract": "dynamic_bool",
        "calls": ["0x144d8be60", "0x144d55f90", "0x141304720", "0x144d56170"],
        "slots": [],
        "cmd_fields": [],
        "host_fields": [],
        "struct_fields": [],
        "immediates": [],
        "strings": [["0x1479397b8", "StartComicNoSkip"]],
        "ctor_defaults": {},
    },
    "TiltBoard": {
        "semantics": "tilt_board",
        "summary": "root; ctx=0x144d56ca0(root); actor=*(u64*)(ctx+0x2a8); if actor: call reset?0x144e42f40:0x144e428b0(actor)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56ca0", "0x144e42f40", "0x144e428b0"],
        "slots": [],
        "cmd_fields": ["0x98"],
        "host_fields": ["0x2a8"],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {"0x98": "00"},
    },
    "UseBarDrink": {
        "semantics": "use_bar_drink",
        "summary": "root; ui/save; if vtbl+0x2e8(ui) && !ui.u8(0xc8) && !ui.u8(0x212): 0x144e0f760(save); 0x144e1f3d0(ui, 1)",
        "return_contract": "constant_false",
        "calls": ["0x144d56740", "0x144d56dc0", "0x144d56d30", "0x144e0f760", "0x144e1f3d0"],
        "slots": ["0x2e8"],
        "cmd_fields": [],
        "host_fields": ["0xc8", "0x212"],
        "struct_fields": [],
        "immediates": [],
        "ctor_defaults": {},
    },
}

# Sanity: every modeled handler is checked below against the p09 command set.

HOST_DEFAULTS = {
    "root": 1,
    "save": 2,
    "ui": 3,
    "board": 4,
    "player": 5,
    "searchfam": 6,
    "world": 7,
    "fade_target": 8,
    "fade_candidate": 9,
    "comic_manager": 10,
    "lock_controller": 11,
    "ctx_actor": 12,
    "searchfam_gate": True,
    "weak_alive": True,
    "ui_ready": True,
    "comic_bool": True,
    "painting_valid": True,
    "painting_applied": True,
    "ui_c8": 0,
    "ui_212": 0,
    "save_coin": 0,
    "advance_count": 0,
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class PeImage:
    def __init__(self) -> None:
        if not EXE_PATH.exists():
            raise SystemExit("shipping exe not found: %s" % EXE_PATH)
        self.pe = pefile.PE(str(EXE_PATH), fast_load=True)
        self.image_base = int(self.pe.OPTIONAL_HEADER.ImageBase)
        self.sections = []
        for section in self.pe.sections:
            self.sections.append(
                (
                    int(section.VirtualAddress),
                    int(section.Misc_VirtualSize),
                    int(section.PointerToRawData),
                    int(section.SizeOfRawData),
                    section.Name.rstrip(b"\x00").decode("ascii", "replace"),
                )
            )
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        self._pdata = self._load_pdata()

    def _load_pdata(self):
        pdata = None
        for s in self.pe.sections:
            if s.Name.rstrip(b"\x00") == b".pdata":
                pdata = s
                break
        if pdata is None:
            return []
        raw = pdata.get_data()
        entries = []
        for off in range(0, len(raw) - (len(raw) % 12), 12):
            begin, end, unwind = struct.unpack_from("<III", raw, off)
            if begin == 0 or end == 0:
                continue
            entries.append((begin, end, unwind))
        return entries

    def rva(self, va: int) -> int:
        return va - self.image_base

    def va(self, rva: int) -> int:
        return self.image_base + rva

    def read_va(self, va: int, size: int) -> bytes:
        rva = self.rva(va)
        for virt, vsize, raw_off, raw_size, _name in self.sections:
            if virt <= rva < virt + max(vsize, raw_size):
                delta = rva - virt
                if delta + size > raw_size:
                    return b""
                start = raw_off + delta
                return self.pe.__data__[start:start + size]
        return b""

    def section_of(self, va: int):
        rva = self.rva(va)
        for virt, vsize, raw_off, raw_size, name in self.sections:
            if virt <= rva < virt + max(vsize, raw_size):
                return name
        return None

    def disasm(self, va: int, size: int):
        raw = self.read_va(va, size)
        if len(raw) != size:
            return None
        insns = list(self.md.disasm(raw, va))
        if not insns:
            return None
        consumed = sum(i.size for i in insns)
        return insns if consumed == size else None

    def pdata_range(self, va: int, size: int):
        begin = self.rva(va)
        end = begin + size
        for b, e, _u in self._pdata:
            if b == begin and e == end:
                return (b, e)
        return None

    def pdata_containing(self, va: int):
        begin = self.rva(va)
        for b, e, _u in self._pdata:
            if b <= begin < e:
                return (b, e)
        return None

    def pdata_group(self, va: int):
        """Return (first_entry, contiguous_group_end_rva) for a function RVA.

        MSVC emits multiple contiguous RUNTIME_FUNCTION fragments when a
        function contains calls/epilogues with distinct unwind state.  The
        fragments partition the function, but the next function can also be
        adjacent in .pdata; callers must bound the group with CFG reachability.
        """
        begin = self.rva(va)
        starts = {b: e for b, e, _u in self._pdata}
        if begin not in starts:
            return None
        first = (begin, starts[begin])
        cursor = begin
        while cursor in starts:
            cursor = starts[cursor]
        return first, cursor

    def function_cfg(self, entry_va: int, limit: int = 0x2000):
        """Follow direct control flow from entry_va to find reachable extent.

        Returns (insns_in_address_order, extent_size, complete) or (None, 0,
        False) when an unsupported indirect transfer is reached.
        """
        pending = [entry_va]
        seen = {}
        complete = True
        budget = 4096
        while pending and budget > 0:
            budget -= 1
            va = pending.pop()
            if va in seen:
                continue
            raw = self.read_va(va, 15)
            if not raw:
                complete = False
                break
            decoded = list(self.md.disasm(raw, va, count=1))
            if not decoded:
                complete = False
                break
            insn = decoded[0]
            if insn.address < entry_va or insn.address - entry_va > limit:
                complete = False
                break
            seen[va] = insn
            nxt = insn.address + insn.size
            mnem = insn.mnemonic
            if mnem in ("ret", "int3", "ud2"):
                continue
            ops = insn.operands
            if mnem == "jmp":
                if ops and ops[0].type == capstone.x86.X86_OP_IMM:
                    pending.append(int(ops[0].imm))
                else:
                    complete = False
                continue
            if mnem.startswith("j") and len(ops) >= 1 and ops[0].type == capstone.x86.X86_OP_IMM:
                pending.append(int(ops[0].imm))
                pending.append(nxt)
                continue
            pending.append(nxt)
        if not seen:
            return None, 0, False
        end = max(i.address + i.size for i in seen.values())
        size = end - entry_va
        insns = self.disasm(entry_va, size)
        if insns is None:
            return None, size, False
        if len(insns) != len(seen):
            complete = False
        return insns, size, complete

    def format_va(self, va: int) -> str:
        return "0x%x" % va

    def decode_utf16z(self, va: int, limit: int = 128) -> str | None:
        raw = self.read_va(va, limit)
        text = []
        for i in range(0, len(raw) - 1, 2):
            code = raw[i] | (raw[i + 1] << 8)
            if code == 0:
                break
            if code < 0x20 or code > 0x7E:
                return None
            text.append(chr(code))
        if len(text) < 2:
            return None
        return "".join(text)


class Checks:
    def __init__(self) -> None:
        self.total = 0
        self.failures = []

    def ok(self, condition: bool, label: str) -> bool:
        self.total += 1
        if not condition:
            self.failures.append(label)
        return bool(condition)


def analyze_ctor(pe: PeImage, ctor_va: int, checks: Checks, label: str):
    """Disassemble ctor until ret and collect explicit field defaults (>=0x98)."""
    raw = pe.read_va(ctor_va, 0x200)
    if not raw:
        checks.ok(False, label + ".ctor.readable")
        return {}
    insns = []
    for insn in pe.md.disasm(raw, ctor_va):
        insns.append(insn)
        if insn.mnemonic == "ret":
            break
    checks.ok(bool(insns) and insns[-1].mnemonic == "ret", label + ".ctor.ret")
    stores = {}
    reg_const = {}  # canonical 64-bit reg name -> bytes (small explicit values only)
    xmm_const = {}  # xmm reg id -> bytes

    def canon_reg(reg_id):
        name = pe.md.reg_name(reg_id).lower()
        aliases = {
            "al": "rax", "ah": "rax", "ax": "rax", "eax": "rax",
            "bl": "rbx", "bh": "rbx", "bx": "rbx", "ebx": "rbx",
            "cl": "rcx", "ch": "rcx", "cx": "rcx", "ecx": "rcx",
            "dl": "rdx", "dh": "rdx", "dx": "rdx", "edx": "rdx",
            "si": "rsi", "esi": "rsi", "di": "rdi", "edi": "rdi",
            "bp": "rbp", "ebp": "rbp", "sp": "rsp", "esp": "rsp",
        }
        return aliases.get(name, name)

    for insn in insns:
        ops = insn.operands
        if insn.mnemonic == "xor" and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_REG and ops[0].reg == ops[1].reg:
            reg_const[canon_reg(ops[0].reg)] = b"\x00" * 8
            continue
        if insn.mnemonic == "lea" and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_REG and ops[1].type == capstone.x86.X86_OP_MEM and ops[1].mem.base == capstone.x86.X86_REG_RIP:
            reg_const[canon_reg(ops[0].reg)] = ("addr", insn.address + insn.size + ops[1].mem.disp)
            continue
        if insn.mnemonic in ("movups", "movsd", "movss") and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_REG and ops[1].type == capstone.x86.X86_OP_MEM and ops[1].mem.base == capstone.x86.X86_REG_RIP:
            size = 16 if insn.mnemonic == "movups" else (8 if insn.mnemonic == "movsd" else 4)
            tgt = insn.address + insn.size + ops[1].mem.disp
            xmm_const[ops[0].reg] = pe.read_va(tgt, size)
            continue
        if insn.mnemonic in ("movups", "movsd", "movss", "mov") and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_MEM and ops[1].type == capstone.x86.X86_OP_REG:
            mem = ops[0].mem
            if mem.base == capstone.x86.X86_REG_RBX and mem.index == 0 and mem.segment == 0:
                dst_off = mem.disp
                if dst_off < 0x98:
                    continue
                if insn.mnemonic == "movups" and ops[1].reg in xmm_const:
                    stores[dst_off] = xmm_const[ops[1].reg]
                elif insn.mnemonic == "movsd" and ops[1].reg in xmm_const:
                    stores[dst_off] = xmm_const[ops[1].reg]
                elif insn.mnemonic == "movss" and ops[1].reg in xmm_const:
                    stores[dst_off] = xmm_const[ops[1].reg]
                elif insn.mnemonic == "mov":
                    key = canon_reg(ops[1].reg)
                    if key in reg_const:
                        val = reg_const[key]
                        if isinstance(val, tuple):
                            continue  # vtable store
                        nbytes = ops[0].size if ops[0].size else 8
                        stores[dst_off] = val[:nbytes]
            continue
        if insn.mnemonic in ("mov", "movups", "movsd", "movss") and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_MEM and ops[1].type == capstone.x86.X86_OP_IMM:
            mem = ops[0].mem
            if mem.base == capstone.x86.X86_REG_RBX and mem.index == 0 and mem.segment == 0 and mem.disp >= 0x98:
                size = ops[0].size
                if size == 0:
                    size = 1
                stores[mem.disp] = int(ops[1].imm & ((1 << (size * 8)) - 1)).to_bytes(size, "little")
    return stores


def verify_handler(pe: PeImage, cls: str, entry: dict, spec: dict, checks: Checks):
    label = cls.replace(PREFIX, "")
    handler = entry["handler"]
    exec_va = int(handler["execute_va"], 16)
    exec_size = int(handler["execute_size"])
    ctor_va = int(handler["ctor_va"], 16)

    checks.ok(pe.section_of(exec_va) == ".text", label + ".execute.in_text")
    checks.ok(pe.section_of(ctor_va) == ".text", label + ".ctor.in_text")
    pgroup = pe.pdata_group(exec_va)
    checks.ok(pgroup is not None and pgroup[0][0] == pe.rva(exec_va), label + ".pdata_start_entry")

    insns, cfg_size, cfg_complete = pe.function_cfg(exec_va)
    checks.ok(insns is not None and cfg_complete, label + ".cfg_extent_complete")
    if insns is None:
        return None
    # The p09 dossier grouped contiguous .pdata fragments blindly for some
    # handlers and included the next adjacent function.  The CFG extent is
    # authoritative; mismatches are recorded as size corrections in the
    # manifest instead of failing the probe.
    checks.ok(cfg_size > 0, label + ".cfg_size_positive")
    checks.ok(pgroup is not None and pgroup[1] >= pe.rva(exec_va) + cfg_size, label + ".pdata_covers_cfg_extent")
    exec_size = cfg_size

    calls = [pe.format_va(int(i.operands[0].imm)) for i in insns if i.mnemonic == "call" and i.operands and i.operands[0].type == capstone.x86.X86_OP_IMM]
    checks.ok(calls == spec["calls"], "%s.calls_order %r != %r" % (label, calls, spec["calls"]))

    slot_candidates = {"0x170", "0x2e8", "0x348"}
    slots = []
    disps = set()
    imms = set()
    riptargets = []
    mnemonics = []
    for insn in insns:
        mnemonics.append((insn.mnemonic, insn.op_str))
        for op in insn.operands:
            if op.type == capstone.x86.X86_OP_MEM:
                if op.mem.base == capstone.x86.X86_REG_RIP:
                    riptargets.append((insn, insn.address + insn.size + op.mem.disp))
                else:
                    d = op.mem.disp
                    if d >= 0:
                        disps.add("0x%x" % d)
                        if "0x%x" % d in slot_candidates and insn.mnemonic in ("call", "mov"):
                            slots.append("0x%x" % d)
            elif op.type == capstone.x86.X86_OP_IMM:
                imms.add("0x%x" % (int(op.imm) & 0xFFFFFFFF))

    checks.ok(sorted(set(slots)) == sorted(spec["slots"]), "%s.slots %r != %r" % (label, sorted(set(slots)), spec["slots"]))
    for field in spec["cmd_fields"] + spec["host_fields"] + spec["struct_fields"]:
        checks.ok(field in disps, "%s.field_%s_present" % (label, field))
    for imm in spec["immediates"]:
        checks.ok(imm in imms, "%s.immediate_%s_present" % (label, imm))

    strings = []
    for insn, tgt in riptargets:
        text = pe.decode_utf16z(tgt)
        if text is not None:
            strings.append((insn.address, tgt, text))
    got_strings = sorted({(pe.format_va(t), text) for _a, t, text in strings})
    want_strings = sorted((va, text) for va, text in spec.get("strings", []))
    checks.ok(got_strings == want_strings, "%s.strings %r != %r" % (label, got_strings, want_strings))

    contract = spec["return_contract"]
    has_xor_al = any(m == "xor" and s == "al, al" for m, s in mnemonics)
    has_mov_al_1 = any(m == "mov" and s.startswith("al, 1") for m, s in mnemonics)
    if contract == "constant_false":
        checks.ok(has_xor_al, label + ".return.xor_al")
        checks.ok(not has_mov_al_1, label + ".return.no_yield_branch")
    elif contract == "conditional_yield":
        checks.ok(has_xor_al and has_mov_al_1, label + ".return.conditional_yield")
    elif contract == "dynamic_bool":
        checks.ok(any(m == "movzx" and s == "eax, dil" for m, s in mnemonics), label + ".return.movzx_eax_dil")
        checks.ok(any(m == "movzx" and s == "edi, al" for m, s in mnemonics), label + ".return.movzx_edi_al")
    else:
        checks.ok(False, label + ".return.unknown_contract")

    stores = analyze_ctor(pe, ctor_va, checks, label)
    want = {}
    for off_hex, hexbytes in spec["ctor_defaults"].items():
        want[int(off_hex, 16)] = bytes.fromhex(hexbytes)
    # Compare by byte coverage: every expected byte must match, and no other
    # >=0x98 field bytes may be written by the ctor.
    got_bytes = {}
    for off, raw in stores.items():
        for i, b in enumerate(raw):
            got_bytes[off + i] = b
    want_bytes = {}
    for off, raw in want.items():
        for i, b in enumerate(raw):
            want_bytes[off + i] = b
    checks.ok(got_bytes == want_bytes, "%s.ctor_defaults got=%s want=%s" % (
        label,
        "".join("%02x" % got_bytes[k] for k in sorted(got_bytes)),
        "".join("%02x" % want_bytes[k] for k in sorted(want_bytes)),
    ))

    schema_props = []
    for prop in entry.get("schema", {}).get("properties", []):
        if prop.get("offset") is None:
            continue
        schema_props.append({
            "name": prop["name"],
            "type": prop["type"]["kind"],
            "offset": prop["offset"],
            "inherited": bool(prop.get("inherited", False)),
        })
    return {
        "class": cls,
        "short_name": label,
        "family": entry.get("family"),
        "category": entry.get("category"),
        "event_kind": entry.get("event_kind"),
        "decoded_exports": entry.get("decoded_exports", 0),
        "observed_script_count": int((entry.get("observed") or {}).get("script_count", 0)),
        "execute_va": handler["execute_va"],
        "execute_size": exec_size,
        "p09_execute_size": int(handler["execute_size"]),
        "p09_size_matches_cfg": cfg_size == int(handler["execute_size"]),
        "execute_size_basis": "CFG reachable extent from entry (linear disasm exact; pdata group covers range)",
        "p09_size_basis": handler.get("size_basis"),
        "ctor_va": handler["ctor_va"],
        "vtable": handler.get("vtable"),
        "slot84_va": handler.get("slot84_va"),
        "registration_func_va": handler.get("registration_func_va"),
        "register_native_va": handler.get("register_native_va"),
        "module": handler.get("module"),
        "pdata_first_fragment": [pe.format_va(pe.va(pgroup[0][0])), pe.format_va(pe.va(pgroup[0][1]))] if pgroup else None,
        "pdata_contiguous_group_end": pe.format_va(pe.va(pgroup[1])) if pgroup else None,
        "schema_properties": schema_props,
        "modeled": True,
        "semantics_id": spec["semantics"],
        "summary": spec["summary"],
        "return_contract": contract,
        "direct_calls": calls,
        "virtual_slots": spec["slots"],
        "command_fields": spec["cmd_fields"],
        "host_fields": spec["host_fields"],
        "struct_fields": spec["struct_fields"],
        "strings": [{"va": va, "text": text} for va, text in spec.get("strings", [])],
        "ctor_defaults": [{"offset": off, "hex": hx} for off, hx in sorted(spec["ctor_defaults"].items())],
        "instruction_count": len(insns),
    }


def build_manifest(pe: PeImage, checks: Checks):
    checks.ok(EXE_PATH.exists() and sha256_file(EXE_PATH) == EXE_SHA256, "exe.sha256")
    dossier = json.loads(DOSSIER_PATH.read_text(encoding="utf-8"))
    commands = dossier["commands"]
    bcs = sorted(k for k in commands if k.startswith(PREFIX))
    checks.ok(len(bcs) == 157, "dossier.bcs_total_157")
    covered_present = sorted(PREFIX + n for n in AGENT39_COVERED)
    checks.ok(all(k in commands for k in covered_present), "dossier.agent39_names_present")
    remaining = sorted(k for k in bcs if k not in set(covered_present))
    checks.ok(len(remaining) == 128, "dossier.remaining_128")
    checks.ok(set(PREFIX + n for n in MODELED) <= set(remaining), "modeled_subset_of_remaining")
    checks.ok(len(MODELED) == 33, "modeled_count_33")

    handlers = []
    for cls in remaining:
        entry = commands[cls]
        short = cls[len(PREFIX):]
        if short in MODELED:
            record = verify_handler(pe, cls, entry, MODELED[short], checks)
            if record is not None:
                record["modeled"] = True
                handlers.append(record)
        else:
            handler = entry.get("handler", {})
            schema_props = []
            for prop in entry.get("schema", {}).get("properties", []):
                if prop.get("offset") is None:
                    continue
                schema_props.append({
                    "name": prop["name"],
                    "type": prop["type"]["kind"],
                    "offset": prop["offset"],
                    "inherited": bool(prop.get("inherited", False)),
                })
            exec_va = int(handler["execute_va"], 16)
            p09_size = int(handler["execute_size"])
            ctor_va = int(handler["ctor_va"], 16)
            checks.ok(pe.section_of(exec_va) == ".text", cls + ".catalog.execute_in_text")
            checks.ok(pe.section_of(ctor_va) == ".text", cls + ".catalog.ctor_in_text")
            pgroup = pe.pdata_group(exec_va)
            checks.ok(pgroup is not None and pgroup[0][0] == pe.rva(exec_va), cls + ".catalog.pdata_start_entry")
            cfg_insns, cfg_size, cfg_complete = pe.function_cfg(exec_va)
            exec_size = cfg_size if (cfg_insns is not None and cfg_complete and cfg_size > 0) else p09_size
            checks.ok(pgroup is not None and pgroup[1] >= pe.rva(exec_va) + exec_size, cls + ".catalog.pdata_covers_extent")
            handlers.append({
                "class": cls,
                "short_name": short,
                "family": entry.get("family"),
                "category": entry.get("category"),
                "event_kind": entry.get("event_kind"),
                "decoded_exports": entry.get("decoded_exports", 0),
                "observed_script_count": int((entry.get("observed") or {}).get("script_count", 0)),
                "execute_va": handler["execute_va"],
                "execute_size": exec_size,
                "p09_execute_size": p09_size,
                "p09_size_matches_cfg": (exec_size == p09_size),
                "cfg_extent_verified": bool(cfg_insns is not None and cfg_complete),
                "execute_size_basis": "CFG reachable extent from entry" if (cfg_insns is not None and cfg_complete) else "p09 execute_size fallback (CFG extent not verified)",
                "p09_size_basis": handler.get("size_basis"),
                "ctor_va": handler["ctor_va"],
                "vtable": handler.get("vtable"),
                "slot84_va": handler.get("slot84_va"),
                "registration_func_va": handler.get("registration_func_va"),
                "register_native_va": handler.get("register_native_va"),
                "module": handler.get("module"),
                "pdata_first_fragment": [pe.format_va(pe.va(pgroup[0][0])), pe.format_va(pe.va(pgroup[0][1]))] if pgroup else None,
                "pdata_contiguous_group_end": pe.format_va(pe.va(pgroup[1])) if pgroup else None,
                "schema_properties": schema_props,
                "modeled": False,
                "semantics_id": None,
                "summary": "catalog_only: catalogued from p09 dossier and PE; Execute body not modeled in this slice",
                "return_contract": None,
                "direct_calls": [],
                "virtual_slots": [],
                "command_fields": [],
                "host_fields": [],
                "struct_fields": [],
                "strings": [],
                "ctor_defaults": [],
                "instruction_count": len(cfg_insns) if cfg_insns else 0,
            })

    handlers.sort(key=lambda h: h["class"])
    size_corrections = [
        {
            "class": h["class"],
            "p09_execute_size": h["p09_execute_size"],
            "verified_execute_size": h["execute_size"],
            "pdata_first_fragment_end": h["pdata_first_fragment"][1] if h["pdata_first_fragment"] else None,
            "pdata_contiguous_group_end": h["pdata_contiguous_group_end"],
        }
        for h in handlers
        if not h["p09_size_matches_cfg"]
    ]
    manifest = {
        "schema": "p17_agent36_bcs_state_handlers/v1",
        "task": "p17",
        "agent": 36,
        "title": "Remaining BCS_ChobiCommand non-wait state handlers (catalog + 33 modeled)",
        "builder": "tools/gameplay/p17_agent36_bcs_state_probe.py",
        "source_exe": {
            "path_hint": "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "sha256": EXE_SHA256,
            "image_base": "0x%x" % pe.image_base,
        },
        "source_dossier": {
            "path": "analysis/gameplay/eventscript_vm_recovered.json",
            "sha256": sha256_file(DOSSIER_PATH),
        },
        "scope": {
            "bcs_chobi_command_total": len(bcs),
            "agent39_delivered": len(covered_present),
            "remaining_after_agent39": len(remaining),
            "modeled": len(MODELED),
            "catalog_only": len(remaining) - len(MODELED),
        },
        "verification": {
            "checks_run": checks.total,
            "failures": len(checks.failures),
        },
        "p09_size_corrections": size_corrections,
        "handlers": handlers,
    }
    return manifest


# ---------------------------------------------------------------------------
# Vector oracle: independent Python mirror of the modeled Execute semantics.
# Canonical trace lines are shared with the C++ test's RecordingHost.
# ---------------------------------------------------------------------------

def va_hex(value: int) -> str:
    return "0x%x" % value


def arg(kind: str, u: int = 0, text: str | None = None):
    return {"k": kind, "u": u, "text": text}


def fmt_arg(a) -> str:
    k = a["k"]
    u = a["u"]
    if k == "Handle":
        return "h:0x%x" % u
    if k == "Command":
        return "cmd"
    if k == "CmdPtr":
        return "cmd+0x%x" % u
    if k == "LocalPtr":
        return "local+0x%x" % u
    if k == "U8":
        return "u8:0x%x" % u
    if k == "U32":
        return "u32:0x%x" % u
    if k == "I32":
        return "i32:%d" % (u - (1 << 32) if u >= (1 << 31) else u)
    if k == "U64":
        return "u64:0x%x" % u
    if k == "F32":
        return "f32:0x%08x" % u
    if k == "FName":
        return "fname:0x%x" % u
    if k == "StringLiteral":
        return 'str:0x%x:"%s"' % (u, a["text"])
    raise ValueError(k)


def fmt_args(args) -> str:
    return "[" + ", ".join(fmt_arg(a) for a in args) + "]"


class CommandBytesPy:
    def __init__(self, fields):
        self.data = bytearray(0x100)
        for f in fields:
            off = int(f["offset"], 16)
            kind = f["kind"]
            if kind == "u8":
                self.data[off] = int(f["value"]) & 0xFF
            elif kind == "i32":
                self.data[off:off + 4] = struct.pack("<i", int(f["value"]))
            elif kind == "u64":
                self.data[off:off + 8] = struct.pack("<Q", int(f["value"], 16) if isinstance(f["value"], str) else int(f["value"]))
            elif kind == "f32":
                bits = f["bits"]
                bits = int(bits, 16) if isinstance(bits, str) else int(bits)
                self.data[off:off + 4] = struct.pack("<I", bits & 0xFFFFFFFF)
            else:
                raise ValueError(kind)

    def u8(self, off): return self.data[off]
    def i32(self, off): return struct.unpack_from("<i", self.data, off)[0]
    def u32(self, off): return struct.unpack_from("<I", self.data, off)[0]
    def u64(self, off): return struct.unpack_from("<Q", self.data, off)[0]
    def f32bits(self, off): return self.u32(off)
    def f32(self, off): return struct.unpack_from("<f", self.data, off)[0]


def f32_bits(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", value))[0]


def bits_f32(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


class PyHost:
    def __init__(self, cfg):
        self.cfg = cfg
        self.trace = []

    def call(self, va, args):
        if va == 0x141304720:
            # FName construction returns the FName value (modeled by host as
            # the string-literal VA; both oracle and C++ RecordingHost agree).
            res = args[1]["u"]
        else:
            res = {
                0x144d56740: self.cfg["root"],
                0x144d56d30: self.cfg["save"],
                0x144d56dc0: self.cfg["ui"],
                0x144d56ca0: self.cfg["board"],
                0x144d56ae0: self.cfg["player"],
                0x144d56c10: self.cfg["searchfam"],
                0x144d573c0: 1 if self.cfg["searchfam_gate"] else 0,
                0x142884850: self.cfg["fade_target"],
                0x144cfbcb0: self.cfg["fade_candidate"],
                0x144d8be60: 1 if self.cfg["comic_bool"] else 0,
                0x144d55f90: self.cfg["comic_manager"],
                0x144e1aa10: 1 if self.cfg["painting_valid"] else 0,
                0x144e0d7d0: 1 if self.cfg["painting_applied"] else 0,
                0x144e0a690: self.cfg["advance_count"] & 0xFFFFFFFF,
                0x144de49e0: self.cfg["lock_controller"],
            }.get(va, 0)
        self.trace.append("call %s %s -> 0x%x" % (va_hex(va), fmt_args(args), res))
        return res

    def vcmd(self, slot):
        res = self.cfg["world"] if slot == 0x170 else 0
        self.trace.append("vcmd 0x%x -> 0x%x" % (slot, res))
        return res

    def vcall(self, obj, slot, args):
        if slot == 0x2E8:
            res = 1 if self.cfg["ui_ready"] else 0
        else:
            res = 0
        self.trace.append("vcall h:0x%x 0x%x %s -> 0x%x" % (obj, slot, fmt_args(args), res))
        return res

    def weak(self, target, cand):
        res = bool(self.cfg["weak_alive"])
        self.trace.append("weak h:0x%x h:0x%x -> %s" % (target, cand, "true" if res else "false"))
        return res

    def load_u8(self, obj, off):
        val = 0
        if obj == self.cfg["ui"] and off == 0xC8:
            val = self.cfg["ui_c8"] & 0xFF
        elif obj == self.cfg["ui"] and off == 0x212:
            val = self.cfg["ui_212"] & 0xFF
        self.trace.append("load8 h:0x%x +0x%x -> u8:0x%x" % (obj, off, val))
        return val

    def load_u32(self, obj, off):
        val = 0
        if obj == self.cfg["save"] and off == 0x238:
            val = self.cfg["save_coin"] & 0xFFFFFFFF
        self.trace.append("load32 h:0x%x +0x%x -> u32:0x%x" % (obj, off, val))
        return val

    def load_u64(self, obj, off):
        val = self.cfg["ctx_actor"] if (obj == self.cfg["board"] and off == 0x2A8) else 0
        self.trace.append("load64 h:0x%x +0x%x -> 0x%x" % (obj, off, val))
        return val

    def store_u8(self, obj, off, val):
        self.trace.append("store8 h:0x%x +0x%x = u8:0x%x" % (obj, off, val & 0xFF))

    def store_f32(self, obj, off, bits):
        self.trace.append("storef32 h:0x%x +0x%x = f32:0x%08x" % (obj, off, bits & 0xFFFFFFFF))


def py_fade_gate(host: PyHost, cmd: CommandBytesPy):
    world = host.vcmd(0x170)
    target = host.call(0x142884850, [arg("Handle", world), arg("U32", 0)])
    if not target:
        return 0
    cand = host.call(0x144cfbcb0, [arg("U32", 0)])
    if not host.weak(target, cand):
        return 0
    return target


def py_pos_gt_zero(bits: int) -> bool:
    return bits_f32(bits) > 0.0  # NaN -> False, matches jbe/comiss


def py_simulate(short: str, cmd: CommandBytesPy, cfg):
    host = PyHost(cfg)
    yield_ = False

    def root_call():
        return host.call(0x144d56740, [arg("Command")])

    if short == "ApplyBattleStartBonus":
        root = root_call()
        if root:
            ctx = host.call(0x144d56ca0, [arg("Handle", root)])
            if ctx:
                host.call(0x144deb400, [arg("Handle", ctx)])
    elif short == "ClearFamRoomMorningTalk":
        root = root_call()
        if root:
            save = host.call(0x144d56d30, [arg("Handle", root)])
            if save:
                host.call(0x144e08aa0, [arg("Handle", save)])
                host.call(0x144e06500, [arg("Handle", save)])
    elif short == "RecordOneNight":
        root = root_call()
        if root:
            save = host.call(0x144d56d30, [arg("Handle", root)])
            if save:
                host.call(0x144e0f100, [arg("Handle", save)])
                host.call(0x144e06500, [arg("Handle", save)])
    elif short in ("EndMainGame", "RestartMainGame", "ResumeSearchMode"):
        root = root_call()
        if root:
            root2 = root_call()
            accessor, fnva = {
                "EndMainGame": (0x144d56ca0, 0x144defc00),
                "RestartMainGame": (0x144d56ca0, 0x144df5ed0),
                "ResumeSearchMode": (0x144d56dc0, 0x144e1e040),
            }[short]
            obj = host.call(accessor, [arg("Handle", root2)])
            if obj:
                host.call(fnva, [arg("Handle", obj)])
    elif short in ("PrepareBoardDrinkPreview", "ShowBoardDrinkPreview", "EndBoardDrinkPreview"):
        root = root_call()
        if root:
            ui = host.call(0x144d56dc0, [arg("Handle", root)])
            if ui:
                fnva = {
                    "PrepareBoardDrinkPreview": 0x144e1b770,
                    "ShowBoardDrinkPreview": 0x144e17740,
                    "EndBoardDrinkPreview": 0x144e189a0,
                }[short]
                host.call(fnva, [arg("Handle", ui)])
    elif short == "SetChallengeBGMLevel":
        root = root_call()
        if root:
            save = host.call(0x144d56d30, [arg("Handle", root)])
            if save:
                host.call(0x144e12700, [arg("Handle", save), arg("I32", cmd.i32(0x98) & 0xFFFFFFFF)])
    elif short == "SetFamRoomDocumentsRead":
        root = root_call()
        if root:
            ui = host.call(0x144d56dc0, [arg("Handle", root)])
            if ui:
                host.call(0x144e1f400, [arg("Handle", ui), arg("U8", cmd.u8(0x98))])
    elif short == "SetPlayerInFamRoom":
        root = root_call()
        if root:
            ui = host.call(0x144d56dc0, [arg("Handle", root)])
            if ui:
                host.call(0x144e200d0, [arg("Handle", ui), arg("U8", cmd.u8(0x98))])
    elif short == "SetFamInRoom":
        root = root_call()
        if root:
            save = host.call(0x144d56d30, [arg("Handle", root)])
            if save:
                host.call(0x144e12aa0, [arg("Handle", save), arg("U8", cmd.u8(0x98))])
                host.call(0x144e06500, [arg("Handle", save)])
    elif short == "MarkTipAcquired":
        root = root_call()
        if root:
            save = host.call(0x144d56d30, [arg("Handle", root)])
            if save:
                host.call(0x144e0dc30, [arg("Handle", save), arg("U64", cmd.u64(0x98))])
    elif short == "MarkPaintingSeen":
        name = cmd.u64(0x98)
        valid = host.call(0x144e1aa10, [arg("U64", name)])
        if valid:
            root = root_call()
            if root:
                save = host.call(0x144d56d30, [arg("Handle", root)])
                if save:
                    applied = host.call(0x144e0d7d0, [arg("Handle", save), arg("U64", name)])
                    if applied:
                        host.call(0x144e06500, [arg("Handle", save)])
    elif short == "SetGoddessFragmentDisplayHidden":
        root = root_call()
        if root:
            ui = host.call(0x144d56dc0, [arg("Handle", root)])
            if ui:
                host.store_u8(ui, 0x228, cmd.u8(0x98))
    elif short == "AddCoin":
        root = root_call()
        if root:
            save = host.call(0x144d56d30, [arg("Handle", root)])
            if save:
                raw = host.load_u32(save, 0x238)
                coin = raw - (1 << 32) if raw >= (1 << 31) else raw
                amount = cmd.i32(0x98)
                total = coin + amount
                if total > 0x7FFFFFFF:
                    total = 0x7FFFFFFF
                if total < -0x80000000:
                    total = -0x80000000
                host.call(0x144e12810, [arg("Handle", save), arg("U32", total & 0xFFFFFFFF)])
    elif short in ("HideSearchFam", "ShowSearchFam"):
        root = root_call()
        if root:
            gate = host.call(0x144d573c0, [arg("Handle", root)])
            if gate:
                obj = host.call(0x144d56c10, [arg("Handle", root)])
                if obj:
                    host.vcall(obj, 0x348, [arg("U8", 1 if short == "HideSearchFam" else 0)])
    elif short == "TiltBoard":
        root = root_call()
        if root:
            ctx = host.call(0x144d56ca0, [arg("Handle", root)])
            if ctx:
                actor = host.load_u64(ctx, 0x2A8)
                if actor:
                    fnva = 0x144e42f40 if cmd.u8(0x98) != 0 else 0x144e428b0
                    host.call(fnva, [arg("Handle", actor)])
    elif short in ("BoardFaceToCamera", "BoardEndFaceToCamera"):
        sva, text = (("0x147938af0", "StartFaceToCamera") if short == "BoardFaceToCamera"
                     else ("0x147938b18", "EndFaceToCamera"))
        fn = host.call(0x141304720, [arg("LocalPtr", 0x38), arg("StringLiteral", int(sva, 16), text)])
        host.call(0x144d72770, [arg("Command"), arg("FName", fn)])
    elif short == "StartComicNoSkip":
        b = host.call(0x144d8be60, [arg("Command")])
        yield_ = bool(b & 0xFF)
        mgr = host.call(0x144d55f90, [arg("Command")])
        if mgr:
            fn = host.call(0x141304720, [arg("LocalPtr", 0x38), arg("StringLiteral", 0x1479397b8, "StartComicNoSkip")])
            host.call(0x144d56170, [arg("Handle", mgr), arg("FName", fn)])
    elif short == "SetPlayerLocation":
        root = root_call()
        if root:
            root2 = root_call()
            actor = host.call(0x144d56ae0, [arg("Handle", root2)])
            if actor:
                host.call(0x14240a3b0, [arg("Handle", actor), arg("CmdPtr", 0x98), arg("U32", 0), arg("U32", 0), arg("U8", 0)])
    elif short == "UseBarDrink":
        root = root_call()
        if root:
            ui = host.call(0x144d56dc0, [arg("Handle", root)])
            save = host.call(0x144d56d30, [arg("Handle", root)])
            if ui and save:
                ready = host.vcall(ui, 0x2E8, [])
                if ready:
                    if host.load_u8(ui, 0xC8) == 0:
                        if host.load_u8(ui, 0x212) == 0:
                            host.call(0x144e0f760, [arg("Handle", save)])
                            host.call(0x144e1f3d0, [arg("Handle", ui), arg("U8", 1)])
    elif short == "LockInput":
        bits = cmd.f32bits(0x98)
        sec = bits_f32(bits)
        if not (0.0 >= sec):
            v = host.call(0x144de49e0, [])
            if v:
                fn = host.call(0x141304720, [arg("LocalPtr", 0x58), arg("StringLiteral", 0x1471a29b8, "Script")])
                host.call(0x144de5440, [arg("Handle", v), arg("LocalPtr", 0x50), arg("Handle", v), arg("FName", fn), arg("F32", bits)])
    elif short == "AdvanceChallengeRounds":
        root = root_call()
        if root:
            save = host.call(0x144d56d30, [arg("Handle", root)])
            if save:
                count = cmd.i32(0x98)
                a = host.call(0x144e0a690, [arg("Handle", save), arg("I32", count & 0xFFFFFFFF)])
                host.call(0x144e13590, [arg("Handle", save), arg("I32", count & 0xFFFFFFFF), arg("U32", a & 0xFFFFFFFF)])
    elif short in ("ResetDepthOfField", "ResetScreenDark", "ResetVignette"):
        target = py_fade_gate(host, cmd)
        if target:
            fnva = {
                "ResetDepthOfField": 0x144db5cc0,
                "ResetScreenDark": 0x144db5d80,
                "ResetVignette": 0x144db5dd0,
            }[short]
            durbits = cmd.f32bits(0x98)
            host.call(fnva, [arg("Handle", target), arg("F32", durbits)])
            if cmd.u8(0x9C) != 0 and py_pos_gt_zero(durbits):
                host.call(0x144d563d0, [arg("Command")])
                yield_ = True
    elif short in ("SetScreenDark", "SetVignette"):
        target = py_fade_gate(host, cmd)
        if target:
            fnva = 0x144db5fa0 if short == "SetScreenDark" else 0x144db6010
            vbits = cmd.f32bits(0x98)
            dbits = cmd.f32bits(0x9C)
            host.call(fnva, [arg("Handle", target), arg("F32", vbits), arg("F32", dbits)])
            if cmd.u8(0xA0) != 0 and py_pos_gt_zero(dbits):
                host.call(0x144d563d0, [arg("Command")])
                yield_ = True
    elif short == "SetCameraFOV":
        target = py_fade_gate(host, cmd)
        if target:
            bits = cmd.f32bits(0x98)
            fov = bits_f32(bits)
            out = fov if fov > 0.0 else 0.0
            host.store_f32(target, 0x29A0, f32_bits(out))
    else:
        raise ValueError("no oracle for " + short)

    return {"yield": yield_, "trace": host.trace}


def F(off, kind, value=None, bits=None):
    entry = {"offset": off, "kind": kind}
    if kind == "f32":
        entry["bits"] = bits
    else:
        entry["value"] = value
    return entry


def build_vectors():
    vectors = []

    def add(handler, vid, fields=None, **overrides):
        cfg = dict(HOST_DEFAULTS)
        cfg.update(overrides)
        cls = PREFIX + handler
        cmd = CommandBytesPy(fields or [])
        expect = py_simulate(handler, cmd, cfg)
        vectors.append({
            "id": "%s__%s" % (handler, vid),
            "handler": handler,
            "class": cls,
            "cmd_fields": fields or [],
            "host": cfg,
            "expect": expect,
        })

    # 1 ApplyBattleStartBonus
    add("ApplyBattleStartBonus", "ok")
    add("ApplyBattleStartBonus", "root_null", root=0)
    add("ApplyBattleStartBonus", "ctx_null", board=0)

    # 2 ClearFamRoomMorningTalk
    add("ClearFamRoomMorningTalk", "ok")
    add("ClearFamRoomMorningTalk", "root_null", root=0)
    add("ClearFamRoomMorningTalk", "save_null", save=0)

    # 3 RecordOneNight
    add("RecordOneNight", "ok")
    add("RecordOneNight", "root_null", root=0)
    add("RecordOneNight", "save_null", save=0)

    # 4 EndMainGame
    add("EndMainGame", "ok")
    add("EndMainGame", "root_null", root=0)
    add("EndMainGame", "ctx_null", board=0)

    # 5 RestartMainGame
    add("RestartMainGame", "ok")
    add("RestartMainGame", "root_null", root=0)
    add("RestartMainGame", "ctx_null", board=0)

    # 6 ResumeSearchMode
    add("ResumeSearchMode", "ok")
    add("ResumeSearchMode", "root_null", root=0)
    add("ResumeSearchMode", "ui_null", ui=0)

    # 7-9 board drink preview
    for h in ("PrepareBoardDrinkPreview", "ShowBoardDrinkPreview", "EndBoardDrinkPreview"):
        add(h, "ok")
        add(h, "root_null", root=0)
        add(h, "ui_null", ui=0)

    # 10 SetChallengeBGMLevel
    add("SetChallengeBGMLevel", "level_3", [F("0x98", "i32", 3)])
    add("SetChallengeBGMLevel", "level_neg1", [F("0x98", "i32", -1)])
    add("SetChallengeBGMLevel", "root_null", [F("0x98", "i32", 3)], root=0)
    add("SetChallengeBGMLevel", "save_null", [F("0x98", "i32", 3)], save=0)

    # 11 SetFamRoomDocumentsRead
    add("SetFamRoomDocumentsRead", "true", [F("0x98", "u8", 1)])
    add("SetFamRoomDocumentsRead", "zero", [F("0x98", "u8", 0)])
    add("SetFamRoomDocumentsRead", "nonzero_byte", [F("0x98", "u8", 0x7F)])
    add("SetFamRoomDocumentsRead", "ui_null", [F("0x98", "u8", 1)], ui=0)
    add("SetFamRoomDocumentsRead", "root_null", [F("0x98", "u8", 1)], root=0)

    # 12 SetPlayerInFamRoom
    add("SetPlayerInFamRoom", "true", [F("0x98", "u8", 1)])
    add("SetPlayerInFamRoom", "zero", [F("0x98", "u8", 0)])
    add("SetPlayerInFamRoom", "ui_null", [F("0x98", "u8", 1)], ui=0)

    # 13 SetFamInRoom
    add("SetFamInRoom", "true", [F("0x98", "u8", 1)])
    add("SetFamInRoom", "zero", [F("0x98", "u8", 0)])
    add("SetFamInRoom", "root_null", [F("0x98", "u8", 1)], root=0)
    add("SetFamInRoom", "save_null", [F("0x98", "u8", 1)], save=0)

    # 14 MarkTipAcquired
    name1 = "0x123456789abcdef0"
    add("MarkTipAcquired", "name", [F("0x98", "u64", name1)])
    add("MarkTipAcquired", "root_null", [F("0x98", "u64", name1)], root=0)
    add("MarkTipAcquired", "save_null", [F("0x98", "u64", name1)], save=0)

    # 15 MarkPaintingSeen
    name2 = "0x0000002a00000001"
    add("MarkPaintingSeen", "applied", [F("0x98", "u64", name2)])
    add("MarkPaintingSeen", "invalid", [F("0x98", "u64", name2)], painting_valid=False)
    add("MarkPaintingSeen", "not_applied", [F("0x98", "u64", name2)], painting_applied=False)
    add("MarkPaintingSeen", "root_null", [F("0x98", "u64", name2)], root=0)
    add("MarkPaintingSeen", "save_null", [F("0x98", "u64", name2)], save=0)

    # 16 SetGoddessFragmentDisplayHidden
    add("SetGoddessFragmentDisplayHidden", "hidden_true", [F("0x98", "u8", 1)])
    add("SetGoddessFragmentDisplayHidden", "hidden_false", [F("0x98", "u8", 0)])
    add("SetGoddessFragmentDisplayHidden", "root_null", [F("0x98", "u8", 1)], root=0)
    add("SetGoddessFragmentDisplayHidden", "ui_null", [F("0x98", "u8", 1)], ui=0)

    # 17 AddCoin
    add("AddCoin", "positive", [F("0x98", "i32", 50)], save_coin=100)
    add("AddCoin", "negative", [F("0x98", "i32", -250)], save_coin=100)
    add("AddCoin", "to_zero", [F("0x98", "i32", 5)], save_coin=-5)
    add("AddCoin", "overflow_max", [F("0x98", "i32", 2000000000)], save_coin=2000000000)
    add("AddCoin", "overflow_boundary", [F("0x98", "i32", 1)], save_coin=2147483647)
    add("AddCoin", "overflow_exact", [F("0x98", "i32", 0)], save_coin=2147483647)
    add("AddCoin", "underflow_min", [F("0x98", "i32", -2000000000)], save_coin=-2000000000)
    add("AddCoin", "underflow_boundary", [F("0x98", "i32", -1)], save_coin=-2147483648)
    add("AddCoin", "underflow_exact", [F("0x98", "i32", 0)], save_coin=-2147483648)
    add("AddCoin", "i32_min_plus_max", [F("0x98", "i32", 2147483647)], save_coin=-2147483648)
    add("AddCoin", "root_null", [F("0x98", "i32", 50)], root=0)
    add("AddCoin", "save_null", [F("0x98", "i32", 50)], save=0)

    # 18-19 search fam
    add("HideSearchFam", "ok")
    add("HideSearchFam", "root_null", root=0)
    add("HideSearchFam", "gate_false", searchfam_gate=False)
    add("HideSearchFam", "obj_null", searchfam=0)
    add("ShowSearchFam", "ok")
    add("ShowSearchFam", "root_null", root=0)
    add("ShowSearchFam", "gate_false", searchfam_gate=False)
    add("ShowSearchFam", "obj_null", searchfam=0)

    # 20 TiltBoard
    add("TiltBoard", "reset_true", [F("0x98", "u8", 1)])
    add("TiltBoard", "reset_false", [F("0x98", "u8", 0)])
    add("TiltBoard", "nonzero_byte", [F("0x98", "u8", 0x80)])
    add("TiltBoard", "actor_null", [F("0x98", "u8", 1)], ctx_actor=0)
    add("TiltBoard", "board_null", [F("0x98", "u8", 1)], board=0)
    add("TiltBoard", "root_null", [F("0x98", "u8", 1)], root=0)

    # 21-22 board face camera
    add("BoardFaceToCamera", "ok")
    add("BoardFaceToCamera", "ignores_host", root=0, save=0, ui=0)
    add("BoardEndFaceToCamera", "ok")
    add("BoardEndFaceToCamera", "ignores_host", root=0, save=0, ui=0)

    # 23 StartComicNoSkip
    add("StartComicNoSkip", "yield_true", comic_bool=True)
    add("StartComicNoSkip", "yield_false", comic_bool=False)
    add("StartComicNoSkip", "manager_null", comic_manager=0)
    add("StartComicNoSkip", "yield_false_manager_null", comic_bool=False, comic_manager=0)

    # 24 SetPlayerLocation
    loc = [F("0x98", "u64", "0x4014000000000000"), F("0xa0", "u64", "0x4000000000000000")]
    add("SetPlayerLocation", "ok", loc)
    add("SetPlayerLocation", "root_null", loc, root=0)
    add("SetPlayerLocation", "actor_null", loc, player=0)

    # 25 UseBarDrink
    add("UseBarDrink", "ok")
    add("UseBarDrink", "root_null", root=0)
    add("UseBarDrink", "ui_null", ui=0)
    add("UseBarDrink", "save_null", save=0)
    add("UseBarDrink", "ui_not_ready", ui_ready=False)
    add("UseBarDrink", "ui_c8_blocked", ui_c8=1)
    add("UseBarDrink", "ui_212_blocked", ui_212=1)
    add("UseBarDrink", "ui_c8_and_212", ui_c8=2, ui_212=2)

    # 26 LockInput
    add("LockInput", "seconds_1_5", [F("0x98", "f32", bits="0x3fc00000")])
    add("LockInput", "seconds_tiny_positive", [F("0x98", "f32", bits="0x00000001")])
    add("LockInput", "seconds_zero", [F("0x98", "f32", bits="0x00000000")])
    add("LockInput", "seconds_negative", [F("0x98", "f32", bits="0xbf800000")])
    add("LockInput", "seconds_nan", [F("0x98", "f32", bits="0x7fc00000")])
    add("LockInput", "controller_null", [F("0x98", "f32", bits="0x3e800000")], lock_controller=0)
    add("LockInput", "seconds_inf", [F("0x98", "f32", bits="0x7f800000")])

    # 27 AdvanceChallengeRounds
    add("AdvanceChallengeRounds", "count_5_prev_3", [F("0x98", "i32", 5)], advance_count=3)
    add("AdvanceChallengeRounds", "count_neg1_prev_ffff", [F("0x98", "i32", -1)], advance_count=0xFFFFFFFF)
    add("AdvanceChallengeRounds", "root_null", [F("0x98", "i32", 5)], root=0)
    add("AdvanceChallengeRounds", "save_null", [F("0x98", "i32", 5)], save=0)

    # 28 ResetDepthOfField
    reset_fields = [F("0x98", "f32", bits="0x3f000000"), F("0x9c", "u8", 1)]
    add("ResetDepthOfField", "wait_ok", reset_fields)
    add("ResetDepthOfField", "wait_false", [F("0x98", "f32", bits="0x3f000000"), F("0x9c", "u8", 0)])
    add("ResetDepthOfField", "duration_zero", [F("0x98", "f32", bits="0x00000000"), F("0x9c", "u8", 1)])
    add("ResetDepthOfField", "duration_negative", [F("0x98", "f32", bits="0xbf800000"), F("0x9c", "u8", 1)])
    add("ResetDepthOfField", "duration_nan", [F("0x98", "f32", bits="0x7fc00000"), F("0x9c", "u8", 1)])
    add("ResetDepthOfField", "target_null", reset_fields, fade_target=0)
    add("ResetDepthOfField", "weak_false", reset_fields, weak_alive=False)
    add("ResetDepthOfField", "world_null", reset_fields, world=0, fade_target=0)

    # 29 ResetScreenDark
    add("ResetScreenDark", "wait_ok", reset_fields)
    add("ResetScreenDark", "wait_false", [F("0x98", "f32", bits="0x3f000000"), F("0x9c", "u8", 0)])
    add("ResetScreenDark", "duration_zero", [F("0x98", "f32", bits="0x00000000"), F("0x9c", "u8", 1)])
    add("ResetScreenDark", "weak_false", reset_fields, weak_alive=False)
    add("ResetScreenDark", "target_null", reset_fields, fade_target=0)

    # 30 ResetVignette
    add("ResetVignette", "wait_ok", reset_fields)
    add("ResetVignette", "wait_false", [F("0x98", "f32", bits="0x3f000000"), F("0x9c", "u8", 0)])
    add("ResetVignette", "duration_negative", [F("0x98", "f32", bits="0xbf800000"), F("0x9c", "u8", 1)])
    add("ResetVignette", "weak_false", reset_fields, weak_alive=False)

    # 31 SetScreenDark
    dark_ok = [F("0x98", "f32", bits="0x3eb33333"), F("0x9c", "f32", bits="0x3f000000"), F("0xa0", "u8", 1)]
    add("SetScreenDark", "wait_ok", dark_ok)
    add("SetScreenDark", "wait_false", [F("0x98", "f32", bits="0x3eb33333"), F("0x9c", "f32", bits="0x3f000000"), F("0xa0", "u8", 0)])
    add("SetScreenDark", "duration_zero", [F("0x98", "f32", bits="0x3eb33333"), F("0x9c", "f32", bits="0x00000000"), F("0xa0", "u8", 1)])
    add("SetScreenDark", "duration_nan", [F("0x98", "f32", bits="0x3eb33333"), F("0x9c", "f32", bits="0x7fc00000"), F("0xa0", "u8", 1)])
    add("SetScreenDark", "negative_value", [F("0x98", "f32", bits="0xbf800000"), F("0x9c", "f32", bits="0x3f000000"), F("0xa0", "u8", 1)])
    add("SetScreenDark", "weak_false", dark_ok, weak_alive=False)
    add("SetScreenDark", "target_null", dark_ok, fade_target=0)

    # 32 SetVignette
    vig_ok = [F("0x98", "f32", bits="0x3ecccccd"), F("0x9c", "f32", bits="0x3f000000"), F("0xa0", "u8", 1)]
    add("SetVignette", "wait_ok", vig_ok)
    add("SetVignette", "wait_false", [F("0x98", "f32", bits="0x3ecccccd"), F("0x9c", "f32", bits="0x3f000000"), F("0xa0", "u8", 0)])
    add("SetVignette", "duration_zero", [F("0x98", "f32", bits="0x3ecccccd"), F("0x9c", "f32", bits="0x00000000"), F("0xa0", "u8", 1)])
    add("SetVignette", "weak_false", vig_ok, weak_alive=False)

    # 33 SetCameraFOV
    add("SetCameraFOV", "fov_70", [F("0x98", "f32", bits="0x428c0000")])
    add("SetCameraFOV", "fov_negative_clamped", [F("0x98", "f32", bits="0xc0a00000")])
    add("SetCameraFOV", "fov_zero", [F("0x98", "f32", bits="0x00000000")])
    add("SetCameraFOV", "fov_nan_clamped", [F("0x98", "f32", bits="0x7fc00000")])
    add("SetCameraFOV", "fov_small_positive", [F("0x98", "f32", bits="0x00000001")])
    add("SetCameraFOV", "target_null", [F("0x98", "f32", bits="0x428c0000")], fade_target=0)
    add("SetCameraFOV", "weak_false", [F("0x98", "f32", bits="0x428c0000")], weak_alive=False)

    vectors.sort(key=lambda v: v["id"])
    payload = {
        "schema": "p17_agent36_bcs_state_vectors/v1",
        "task": "p17",
        "agent": 36,
        "builder": "tools/gameplay/p17_agent36_bcs_state_probe.py",
        "oracle": "independent Python mirror of Execute semantics; shared canonical trace format with test_p17_agent36_bcs_state_handlers.cpp",
        "handler_count": len({v["handler"] for v in vectors}),
        "count": len(vectors),
        "vectors": vectors,
    }
    return payload


def dumps(obj) -> str:
    return json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true", help="verify exe and write manifest + vectors")
    mode.add_argument("--check", action="store_true", help="verify exe and compare regenerated outputs byte-exact")
    args = parser.parse_args(argv)

    pe = PeImage()
    checks = Checks()
    manifest = build_manifest(pe, checks)
    if checks.failures:
        print("EXE VERIFY FAILED: %d/%d checks failed" % (len(checks.failures), checks.total))
        for failure in checks.failures[:50]:
            print("  -", failure)
        return 1
    manifest["verification"]["checks_run"] = checks.total
    vectors = build_vectors()

    manifest_text = dumps(manifest)
    vectors_text = dumps(vectors)

    if args.build:
        MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
        VECTORS_PATH.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST_PATH.write_text(manifest_text, encoding="utf-8", newline="\n")
        VECTORS_PATH.write_text(vectors_text, encoding="utf-8", newline="\n")
        print("wrote %s (%d bytes, sha256 %s)" % (
            MANIFEST_PATH.relative_to(ROOT).as_posix(), len(manifest_text.encode("utf-8")),
            hashlib.sha256(manifest_text.encode("utf-8")).hexdigest()))
        print("wrote %s (%d bytes, sha256 %s)" % (
            VECTORS_PATH.relative_to(ROOT).as_posix(), len(vectors_text.encode("utf-8")),
            hashlib.sha256(vectors_text.encode("utf-8")).hexdigest()))
        print("checks=%d failures=0 handlers=%d modeled=%d catalog_only=%d vectors=%d" % (
            checks.total, len(manifest["handlers"]), manifest["scope"]["modeled"],
            manifest["scope"]["catalog_only"], vectors["count"]))
        return 0

    ok = True
    for path, text, label in ((MANIFEST_PATH, manifest_text, "manifest"), (VECTORS_PATH, vectors_text, "vectors")):
        if not path.exists():
            print("MISSING %s: %s" % (label, path))
            ok = False
            continue
        current = path.read_text(encoding="utf-8")
        if current != text:
            print("MISMATCH %s: %s" % (label, path.relative_to(ROOT).as_posix()))
            ok = False
        else:
            print("OK %s sha256 %s" % (label, hashlib.sha256(text.encode("utf-8")).hexdigest()))
    print("checks=%d failures=0 handlers=%d modeled=%d catalog_only=%d vectors=%d" % (
        checks.total, len(manifest["handlers"]), manifest["scope"]["modeled"],
        manifest["scope"]["catalog_only"], vectors["count"]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

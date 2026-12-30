#!/usr/bin/env python3
"""p45 / agent-22 helper probe: exe-anchored BCS_PlayerProgressSubsystem save evidence.

Independent, stdlib-only verification of the shipping UE 5.8 executable for the
agent-22 p45 slice: BCS_SaveGame reflection layout (SaveDataVersion at +0x28),
all subsystem populate/write paths stamping SaveDataVersion = 19, signed version
branch thresholds and absence of upper-bound refusal, GameData (+0x3f8) vs
ChallengeData (+0x408) slot routing/class casts/default object creation, and
MySaveModule active path + legacy directory migration bytes.

Usage:
  python tools/rev/p45_agent22_probe.py            # human summary, exit 0 if OK
  python tools/rev/p45_agent22_probe.py --json     # print pinned evidence JSON
  python tools/rev/p45_agent22_probe.py --write    # write analysis/rev JSON
  python tools/rev/p45_agent22_probe.py --check    # fail if pinned JSON differs
  --exe PATH                                       # default cache location

Pinned target (Windows shipping exe, image base 0x140000000):
  size 151393064, sha256
  9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

EXE_NAME = "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
) / EXE_NAME
REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_PATH = REPO_ROOT / "analysis" / "rev" / "p45_agent22_save_orchestration.json"


class PEImage:
    """Minimal read-only PE32+ mapper (VA -> file offset, no external deps)."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        d = self.data
        if d[:2] != b"MZ":
            raise ValueError("not a PE file (missing MZ)")
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        if d[pe:pe + 4] != b"PE\0\0":
            raise ValueError("not a PE file (missing PE signature)")
        coff = pe + 4
        nsec = struct.unpack_from("<H", d, coff + 2)[0]
        optsz = struct.unpack_from("<H", d, coff + 16)[0]
        opt = coff + 20
        if struct.unpack_from("<H", d, opt)[0] != 0x20B:
            raise ValueError("expected PE32+ (0x20b)")
        self.image_base = struct.unpack_from("<Q", d, opt + 24)[0]
        self.sections = []
        so = opt + optsz
        for i in range(nsec):
            o = so + i * 40
            name = d[o:o + 8].rstrip(b"\0").decode("latin1")
            vsize, rva, rsize, raw = struct.unpack_from("<IIII", d, o + 8)
            self.sections.append((name, rva, vsize, raw, rsize))

    def off(self, va: int) -> int:
        rva = va - self.image_base
        for _name, sva, vsize, raw, rsize in self.sections:
            if sva <= rva < sva + max(vsize, rsize):
                off = raw + (rva - sva)
                if off >= len(self.data):
                    break
                return off
        raise KeyError(f"VA {va:#x} not in any mapped PE section")

    def read(self, va: int, n: int) -> bytes:
        o = self.off(va)
        if o + n > len(self.data):
            raise KeyError(f"read past EOF at {va:#x}+{n}")
        return self.data[o:o + n]

    def u16(self, va: int) -> int:
        return struct.unpack("<H", self.read(va, 2))[0]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def cstr(self, va: int, maxlen: int = 96) -> str:
        o = self.off(va)
        end = self.data.index(b"\0", o)
        return self.data[o:min(end, o + maxlen)].decode("ascii")


# ---------------------------------------------------------------------------
# Byte anchors: (name, va, expected hex, note, rel_kind, rel_target)
# rel_kind: None | "call"/"jmp" (e8/e9 rel32 at +1) | "rip" (48 8d xx disp32 at +3)
# ---------------------------------------------------------------------------
ANCHORS = [
    # BCS_PlayerProgressSubsystem ctor 0x144d11460
    ("ctor_vptr_lea", 0x144D1147E, "488d053b9fbf02", "ctor: lea rax,[rip+..] -> vtable 0x14790b3c0", "rip", 0x14790B3C0),
    ("ctor_gamedata_slot_lea", 0x144D116A3, "488d8bf8030000", "ctor: lea rcx,[rbx+0x3f8] (GameData slot FString member)"),
    ("ctor_gamedata_name_lea", 0x144D116B1, "488d15509bc101", "ctor: lea rdx,[rip+..] -> W:GameData", "rip", 0x14692B208),
    ("ctor_zero_3d8", 0x144D1180D, "4889bbd8030000", "ctor: mov [rbx+0x3d8],rdi (null default SaveGame ptr)"),
    ("ctor_zero_3e0", 0x144D11814, "4889bbe0030000", "ctor: mov [rbx+0x3e0],rdi (null GameData object ptr)"),
    ("ctor_zero_3e8", 0x144D1181B, "4889bbe8030000", "ctor: mov [rbx+0x3e8],rdi (null ChallengeData object ptr)"),
    ("ctor_zero_3f0", 0x144D11822, "4088bbf0030000", "ctor: mov byte [rbx+0x3f0],dil=0 (slot mode 0=GameData)"),
    ("ctor_challenge_slot_lea", 0x144D1182E, "488d8b08040000", "ctor: lea rcx,[rbx+0x408] (ChallengeData slot FString member)"),
    ("ctor_challenge_name_lea", 0x144D11835, "488d15cc83c002", "ctor: lea rdx,[rip+..] -> W:ChallengeData", "rip", 0x147919C08),
    # BCS_SaveGame class builder 0x144d0b220 and Default object creation in save entry
    ("class_staticclass_entry", 0x144D0B220, "4c8bdc4883ec7884c90f85a3000000", "BCS_SaveGame::StaticClass builder (cl=0 builds /Script/Bacchus.BCS_SaveGame; cl!=0 returns global 0x148afde20)"),
    ("save_entry_head", 0x144E06510, "48895c2420555741574883ec30488b81d803000033ed440f", "save entry: checks [rcx+0x3d8] first"),
    ("save_entry_staticclass_call", 0x144E06538, "e8e34cf0ff", "save entry: call BCS_SaveGame::StaticClass(0) when +0x3d8 null", "call", 0x144D0B220),
    ("save_entry_newobject_call", 0x144E0655D, "e88e4ca7fd", "save entry: call NewObject 0x14287b1f0", "call", 0x14287B1F0),
    ("save_entry_cast_call", 0x144E0656C, "e8af4cf0ff", "save entry: cast check 0x144d0b220 on new object", "call", 0x144D0B220),
    ("save_entry_store_3d8", 0x144E065A8, "4889bbd8030000", "save entry: mov [rbx+0x3d8],rdi (default SaveGame object)"),
    ("save_entry_mode_cmp", 0x144E065AF, "4038abf0030000", "save entry: cmp byte [rbx+0x3f0],bpl (selects +0x3e0 vs +0x3e8)"),
    ("save_entry_store_3e0", 0x144E065D5, "488983e0030000", "save entry: mov [rbx+0x3e0],rax (mode 0 active GameData object)"),
    ("save_entry_store_3e8", 0x144E065FB, "488983e8030000", "save entry: mov [rbx+0x3e8],rax (mode 1 active ChallengeData object)"),
    ("save_entry_populate_1b4_call", 0x144E06779, "e8f2340000", "save entry: call 0x144e09c70 (populate OneNightCount +0x1b4 from +0x260)", "call", 0x144E09C70),
    ("save_entry_stamp_19", 0x144E06799, "c7402813000000", "save entry: mov dword [rax+0x28],0x13 (SaveDataVersion=19)"),
    ("save_entry_post_call", 0x144E067A0, "e8cb500000", "save entry: call 0x144e0b870", "call", 0x144E0B870),
    ("save_entry_serialize_call", 0x144E067B4, "e8d7f60200", "save entry: call 0x144e35e90", "call", 0x144E35E90),
    ("save_entry_listener_mode_cmp", 0x144E069AF, "80bbf003000001", "save entry: cmp byte [rbx+0x3f0],1 (select +0x408 vs +0x3f8 for listener)"),
    ("save_entry_listener_call1", 0x144E069D6, "e8c57c0000", "save entry: call listener 0x144e0e6a0", "call", 0x144E0E6A0),
    ("save_entry_listener_call2", 0x144E06A01, "e89a7c0000", "save entry: call listener 0x144e0e6a0 (mode 0 path)", "call", 0x144E0E6A0),
    ("save_entry_tail_call", 0x144E06A09, "e8e2790000", "save entry: call tail helper 0x144e0e3f0", "call", 0x144E0E3F0),
    # Other subsystem writer/populate stamps of SaveDataVersion=19
    ("writer_stamp_0608a", 0x144E06242, "c7402813000000", "func 0x144e0608a: mov dword [rax+0x28],0x13"),
    ("writer_stamp_f912", 0x144E0FC19, "c7402813000000", "func 0x144e0f912: mov dword [rax+0x28],0x13"),
    ("writer_stamp_10844", 0x144E10BB1, "c7402813000000", "func 0x144e10844: mov dword [rax+0x28],0x13"),
    ("writer_stamp_13730", 0x144E13740, "c7422813000000", "func 0x144e13730: mov dword [rdx+0x28],0x13 (copies subsystem state into save object)"),
    # Save entry callers
    ("caller_reset_new", 0x144E094D3, "e838d0ffff", "func 0x144e09390 (new/reset): call save entry 0x144e06510", "call", 0x144E06510),
    ("caller_save_after_mutation", 0x144E0DE47, "e8c486ffff", "func 0x144e0dd60 (save after mutation): call save entry 0x144e06510", "call", 0x144E06510),
    ("caller_challenge_save", 0x144E0E063, "e8a884ffff", "func 0x144e0e010 (challenge save): call save entry 0x144e06510", "call", 0x144E06510),
    ("caller_f912_tail", 0x144E0FCCB, "e94068ffff", "func 0x144e0f912 tail jmp save entry 0x144e06510", "jmp", 0x144E06510),
    # GameData loader 0x144e0e300
    ("demobuild_stub", 0x144480680, "32c0c3cc", "DemoBuild stub: xor al,al; ret; jmp 0x144d90f80 -> here => false in shipping"),
    ("demobuild_cond_jmp", 0x144D90F80, "e9fbf66eff", "DemoBuild cond: jmp 0x144480680 (resolves false)", "jmp", 0x144480680),
    ("gamedata_loader_demobuild_call", 0x144E0E30D, "e86e2367ff", "GameData loader: call DemoBuild stub; jne 0x144e0e3d7", "call", 0x144480680),
    ("gamedata_guard", 0x144E0E31A, "388319040000", "GameData loader: cmp byte [rbx+0x419],al(0); jne fail"),
    ("gamedata_mode_cmp", 0x144E0E326, "3883f0030000", "GameData loader: cmp byte [rbx+0x3f0],al(0); je return true (nothing to load in mode 0)"),
    ("gamedata_active_ptr_cmp", 0x144E0E332, "4883bbe003000000", "GameData loader: cmp qword [rbx+0x3e0],0; jne reuse/apply"),
    ("gamedata_slot_lea", 0x144E0E33C, "488d8bf8030000", "GameData loader: lea rcx,[rbx+0x3f8] (GameData slot)"),
    ("gamedata_load_call", 0x144E0E345, "e86622a8fd", "GameData loader: call LoadGameFromSlot 0x1428905b0(&+0x3f8,0)", "call", 0x1428905B0),
    ("gamedata_staticclass_call", 0x144E0E354, "e8c7ceefff", "GameData loader: call BCS_SaveGame::StaticClass(0) for cast", "call", 0x144D0B220),
    ("gamedata_reset_call", 0x144E0E3AA, "e8c1faffff", "GameData loader: call reset helper 0x144e0de70(save)", "call", 0x144E0DE70),
    ("gamedata_apply_jmp", 0x144E0E3C5, "e956500000", "GameData loader tail: jmp SetActiveSave 0x144e13420(this,0,obj)", "jmp", 0x144E13420),
    # ChallengeData loader 0x144e0df20
    ("challenge_loader_ending_gate_call", 0x144E0DF2D, "e86ee4ffff", "ChallengeData loader: call 0x144e0c3a0 (ending/selection gate); fail -> false", "call", 0x144E0C3A0),
    ("challenge_loader_guard", 0x144E0DF3A, "80bb1904000000", "ChallengeData loader: cmp byte [rbx+0x419],0; jne fail"),
    ("challenge_loader_mode_cmp", 0x144E0DF47, "80bbf003000001", "ChallengeData loader: cmp byte [rbx+0x3f0],1; if mode already 1 -> +0x232=1 return true"),
    ("challenge_loader_set232", 0x144E0DF50, "c6833202000001", "ChallengeData loader: mov byte [rbx+0x232],1 (success flag)"),
    ("challenge_loader_cached_ptr_cmp", 0x144E0DF64, "4883bbe803000000", "ChallengeData loader: cmp qword [rbx+0x3e8],0; jne reuse"),
    ("challenge_loader_slot_exists_call", 0x144E0DF71, "e8babbffff", "ChallengeData loader: call 0x144e09b30 slot-exists when +0x3e8 null", "call", 0x144E09B30),
    ("challenge_loader_slot_lea", 0x144E0DF86, "488d8b08040000", "ChallengeData loader: lea rcx,[rbx+0x408] (ChallengeData slot)"),
    ("challenge_loader_load_call", 0x144E0DF8F, "e81c26a8fd", "ChallengeData loader: call LoadGameFromSlot 0x1428905b0(&+0x408,0)", "call", 0x1428905B0),
    ("challenge_loader_staticclass_arg", 0x144E0DF9C, "33c9", "ChallengeData loader: xor ecx,ecx (StaticClass(0) -> BCS_SaveGame)"),
    ("challenge_loader_staticclass_call", 0x144E0DF9E, "e87dd2efff", "ChallengeData loader: call BCS_SaveGame::StaticClass(0) cast", "call", 0x144D0B220),
    ("challenge_loader_gamelevel_call", 0x144E0DFCB, "e870d6ffff", "ChallengeData loader: call 0x144e0b640 -> max(1,manager+0x120)", "call", 0x144E0B640),
    ("challenge_loader_gamelevel_cmp", 0x144E0DFD0, "3947307520", "ChallengeData loader: cmp [rdi+0x30],eax (GameLevel); jne fail"),
    ("challenge_loader_reset_call", 0x144E0DFDB, "e890feffff", "ChallengeData loader: call reset helper 0x144e0de70(save)", "call", 0x144E0DE70),
    ("challenge_loader_apply_call", 0x144E0DFE8, "e833540000", "ChallengeData loader: call SetActiveSave 0x144e13420(this,1,obj)", "call", 0x144E13420),
    ("challenge_loader_fail", 0x144E0DFF5, "488b5c243032c0", "ChallengeData loader fail path: return false (does not set +0x232)"),
    # SetActiveSave 0x144e13420
    ("set_active_guard", 0x144E13428, "80b91904000000", "SetActiveSave: cmp byte [rcx+0x419],0 -> return false"),
    ("set_active_mode_cmp", 0x144E13444, "0fb681f0030000", "SetActiveSave: movzx eax, byte [rcx+0x3f0]"),
    ("set_active_mode_cmp2", 0x144E1344B, "403ac5", "SetActiveSave: cmp al,bpl (mode); je return true if already active mode"),
    ("set_active_slot_clear_call", 0x144E13481, "e83a37ceff", "SetActiveSave: call 0x144af6bc0 (clear old slot object)", "call", 0x144AF6BC0),
    ("set_active_apply_call", 0x144E13544, "e817e5ffff", "SetActiveSave: call ApplyLoadedSave 0x144e11a60(this,1) when +0x3d8!=0", "call", 0x144E11A60),
    ("set_active_copy_260", 0x144E13556, "3883f0030000", "SetActiveSave: cmp byte [rbx+0x3f0],al(0) around +0x260 copy"),
    ("set_active_store_260", 0x144E13570, "898360020000", "SetActiveSave: mov [rbx+0x260],eax (OneNightCount copy)"),
    ("set_active_clear_232", 0x144E13576, "c6833202000000", "SetActiveSave tail: mov byte [rbx+0x232],0; return true"),
    # ApplyLoadedSave 0x144e11a60
    ("applysave_ptr_required", 0x144E11A71, "4883b9d803000000", "ApplyLoadedSave: cmp qword [rcx+0x3d8],0; requires non-null SaveGame"),
    ("applysave_gate_v2", 0x144E11ACF, "837828027d09", "ApplyLoadedSave: cmp dword [rax+0x28],2; jge latest (v<2 legacy)"),
    ("applysave_gate_v3", 0x144E11BCB, "837828037c08", "ApplyLoadedSave: cmp dword [rax+0x28],3; jl legacy (v>=3 uses +0x1c0)"),
    ("applysave_gate_v19", 0x144E11C06, "837a28137c06", "ApplyLoadedSave: cmp dword [rdx+0x28],0x13; jl (v>=19 enables post19 branch when sil)"),
    ("applysave_gate_v1", 0x144E11C44, "44397a287d", "ApplyLoadedSave: cmp dword [rdx+0x28],r15d(1); jge latest (v<1 legacy defaults)"),
    ("applysave_gate_v5", 0x144E12123, "837828057d0f", "ApplyLoadedSave: cmp dword [rax+0x28],5; jge skip legacy migration"),
    ("applysave_v5_migration_call", 0x144E1212C, "e8ffaeffff", "ApplyLoadedSave: v<5 call 0x144e0d030", "call", 0x144E0D030),
    ("applysave_v5_legacy_flag", 0x144E12131, "c6831b04000001", "ApplyLoadedSave: v<5 mov byte [rbx+0x41b],1"),
    ("applysave_after_v5_call", 0x144E1213B, "e8f0f4ffff", "ApplyLoadedSave: call 0x144e11630", "call", 0x144E11630),
    # SaveGame reset helper 0x144e0de70 (SearchState legacy reset)
    ("reset_helper_head", 0x144E0DE70, "4885d2747f55488bec", "BCS_SaveGame reset helper 0x144e0de70: test rdx,rdx; je ret; prologue"),
    ("reset_helper_gate_v7", 0x144E0DE7D, "837a28077d6c", "reset helper: cmp dword [rdx+0x28],7; jge skip; v<7 resets +0x280 SearchState"),
    ("reset_helper_template_call", 0x144E0DECE, "e8ed6cffff", "reset helper: call 0x144e04bc0(obj+0x280, template)", "call", 0x144E04BC0),
    # GameLevel helper 0x144e0b640
    ("gamelevel_helper_head", 0x144E0B640, "488b81d0020000", "0x144e0b640: rax=[rcx+0x2d0] (manager)"),
    ("gamelevel_helper_ret", 0x144E0B64C, "8b8020010000", "0x144e0b640: eax=[rax+0x120]; max(1,eax) via cmovl"),
    # Search-related version gates (same SaveDataVersion field)
    ("search_gate_getter_v7", 0x144E181BA, "837828077c10", "func 0x144e181a0: cmp [rax+0x28],7; jl false; requires byte [save+0x280]!=0"),
    ("search_gate_consumer_v7", 0x144E1E070, "837828070f8c09040000", "func 0x144e1e040: cmp [rax+0x28],7; jl early (legacy)"),
    ("search_gate_consumer_v14", 0x144E16C20, "837e280e4c8be00f8c", "func 0x144e16bdb: cmp [rsi+0x28],0x0e; jl legacy; v>=14 uses +0x2a8/+0x2c0 search fields"),
    # Delete/reset 0x144e09660
    ("reset_clear_3e8", 0x144E09709, "4889abe8030000", "reset/delete: mov [rbx+0x3e8],rbp=0"),
    ("reset_gamedata_slot_lea", 0x144E09710, "488d8bf8030000", "reset/delete: lea rcx,[rbx+0x3f8] (GameData slot)"),
    ("reset_gamedata_slot_exists_call", 0x144E09717, "e8442ba7fd", "reset/delete: call 0x14287c260 slot-exists(&+0x3f8,0)", "call", 0x14287C260),
    ("reset_gamedata_reset_call", 0x144E09723, "e8187e0000", "reset/delete: call 0x144e11540", "call", 0x144E11540),
    ("reset_gamedata_delete_call", 0x144E09752, "e8c91fa7fd", "reset/delete: call 0x14287b720 delete slot(&+0x3f8,0)", "call", 0x14287B720),
    ("reset_challenge_slot_lea", 0x144E096D7, "488d8b08040000", "reset/delete: lea rcx,[rbx+0x408] (ChallengeData slot)"),
    ("reset_challenge_slot_exists_call", 0x144E096DE, "e87d2ba7fd", "reset/delete: call 0x14287c260 slot-exists(&+0x408,0)", "call", 0x14287C260),
    ("reset_challenge_delete_call", 0x144E096F3, "e82820a7fd", "reset/delete: call 0x14287b720 delete slot(&+0x408,0)", "call", 0x14287B720),
    # Generic GVAS loader/writer path
    ("generic_loader_magic_cmp", 0x142890768, "817c2460475641537411", "generic loader: cmp dword [rsp+0x60],0x53415647 ('GVAS'); je"),
    ("generic_loader_fileversion_cmp", 0x1428902F1, "837c2454037c10", "generic loader: cmp dword [rsp+0x54],3; jl legacy; no upper-bound refusal"),
    ("generic_save_core_call", 0x14289AF46, "e815feffff", "SaveGameToSlot helper 0x14289af20: call SaveGameToMemory 0x14289ad60", "call", 0x14289AD60),
    ("gamedata_save_direct_call", 0x144E0D1F7, "e824dda8fd", "SaveGameData 0x144e0d150: call 0x14289af20(obj,&+0x3f8,0)", "call", 0x14289AF20),
    ("savegame_slot_direct_call", 0x144E0D1FC, "84c0752680", "SaveGameData: test al,al; jne ... (fallthrough on raw slot write failure)"),
    # Path construction 0x1461b1090 and legacy migration 0x1461b0cf0
    ("path_env_lea", 0x1461B10B9, "488d15b8693101", "path builder: lea rdx,[rip+..] -> W:LOCALAPPDATA", "rip", 0x1474C7A78),
    ("path_env_read_call", 0x1461B10C3, "e8289c16fb", "path builder: call 0x14131acf0(env var)", "call", 0x14131ACF0),
    ("path_empty_lea", 0x1461B10D3, "488d0d46197700", "path builder: lea rcx -> empty FString 0x146922a20 when env empty", "rip", 0x146922A20),
    ("path_seg_dotdot_lea", 0x1461B10FC, "488d05a58c7800", "path builder segment[1]: W:..", "rip", 0x146939DA8),
    ("path_seg_locallow_lea", 0x1461B1112, "488d05b7693101", "path builder segment[2]: W:LocalLow", "rip", 0x1474C7AD0),
    ("path_seg_alliance_lea", 0x1461B112A, "488d0537a27801", "path builder segment[3]: W:AllianceArts", "rip", 0x14793B368),
    ("path_seg_game_lea", 0x1461B113C, "488d05ed587801", "path builder segment[4]: W:PUKEY_GODDESS_SHOT_TRICK", "rip", 0x147936A30),
    ("path_join_call1", 0x1461B114E, "e83d5111fb", "path builder: call join(5 segments) 0x1412c6290", "call", 0x1412C6290),
    ("path_format_lea", 0x1461B1156, "488d15b3c0c901", "path builder: lea rdx -> W:%s.sav", "rip", 0x147E4D210),
    ("path_format_call", 0x1461B1161, "e84a45fcfa", "path builder: call format 0x1411756b0('%s.sav', slot)", "call", 0x1411756B0),
    ("path_join_call2", 0x1461B11A1, "e8ea5011fb", "path builder: call join(activeDir, filename) 0x1412c6290", "call", 0x1412C6290),
    ("path_migration_call", 0x1461B1246, "e8a5faffff", "path builder: call migration helper 0x1461b0cf0 under critical section", "call", 0x1461B0CF0),
    ("path_migration_store", 0x1461B1252, "88052c6a9802", "path builder: mov [0x148b37c84],al (migration result bool)"),
    ("legacy_scan_glob_lea", 0x1461B0E74, "488d0555ecea00", "migration helper: lea rax -> W:*.sav", "rip", 0x14705FAD0),
    ("legacy_vtable_78", 0x1461B0E7F, "488b5978", "migration helper: mov rbx,[rcx+0x78] (file enumeration vtable slot)"),
    ("legacy_enum_call", 0x1461B0E5C, "e89ff8fffa", "migration helper: call 0x1411b0700 (file API)", "call", 0x1411B0700),
    ("legacy_join_call1", 0x1461B0DF0, "e89b5411fb", "migration helper: call join 0x1412c6290", "call", 0x1412C6290),
    ("legacy_active_exists_call", 0x1461B0E08, "ff9018010000", "migration helper: call [rax+0x118] (activeDir exists)"),
    ("legacy_copy_call", 0x1461B0FC2, "ff9008020000", "migration helper: call [rax+0x208] (copy/move file to activeDir)"),
    ("legacy_fail_report", 0x1461B101E, "41ffd0", "migration helper: call r8 = [rax+0x1f8] (report failure on activeDir)"),
    ("legacy_ret_true", 0x1461B106D, "b001", "migration helper: mov al,1"),
]

# (name, va, text, encoding, note)
STRINGS = [
    ("GameData", 0x14692B208, "GameData", "u16", "slot name in ctor (+0x3f8)"),
    ("ChallengeData", 0x147919C08, "ChallengeData", "u16", "slot name in ctor (+0x408)"),
    ("BCS_SaveGame", 0x14791A4E8, "BCS_SaveGame", "u16", "class name used by StaticClass builder 0x144d0b220"),
    ("Script_Bacchus", 0x1478458C0, "/Script/Bacchus", "u16", "package path for BCS_SaveGame class builder"),
    ("LOCALAPPDATA", 0x1474C7A78, "LOCALAPPDATA", "u16", "environment variable name in path builder 0x1461b10b9"),
    ("LocalLow", 0x1474C7AD0, "LocalLow", "u16", "path segment"),
    ("AllianceArts", 0x14793B368, "AllianceArts", "u16", "path segment"),
    ("PUKEY_GODDESS_SHOT_TRICK", 0x147936A30, "PUKEY_GODDESS_SHOT_TRICK", "u16", "active path segment"),
    ("dotdot", 0x146939DA8, "..", "u16", "path segment"),
    ("sav_format", 0x147E4D210, "%s.sav", "u16", "filename format"),
    ("DrunkenGoddessReflux", 0x147E4D1E0, "DrunkenGoddessReflux", "u16", "legacy migration directory name (also passed to migration helper)"),
    ("sav_glob", 0x14705FAD0, "*.sav", "u16", "migration scan glob"),
    ("SaveDataVersion_name", 0x1478E1480, "SaveDataVersion", "ascii", "FProperty name string pointed to by descriptors 0x1478de9e0 / 0x1479273c0"),
]

PROP_ARRAY_VA = 0x1478E0598
PROP_ARRAY_COUNT = 69
PROP_ARRAY_ENTRY0 = 0x144D0B1B0
PROP_ARRAY_METHOD_TARGET = 0x144D0B1B0
SAVEDATAVERSION_DESC = 0x1478DE9E0
SAVEDATAVERSION_DUP_DESC = 0x1479273C0
TYPE_NAMES = {
    0: "Type0x00",
    3: "IntProperty",
    0xA: "Type0x0a",
    0x14: "SetProperty",
    0x16: "ArrayProperty",
    0x17: "MapProperty",
    0x19: "StructProperty",
    0x1E: "EnumProperty",
    0x4C: "BoolProperty",
}

GATES = [
    ("applysave_v_lt_1", 0x144E11C44, 1, "applysave_gate_v1", "ApplyLoadedSave 0x144e11a60",
     "cmp dword [rdx+0x28], r15d (1); jge latest",
     "v<1 legacy defaults: +0x19c=1; qword +0x1d8=1; +0x1e0=0; +0x274=max(0,[save+0x2c]); +0x1e4=0. v>=1 reads GameLevel +0x30, LevelWinCount +0x34, ChallengeMaxStartedInternalLevel +0x38, ChallengeBattleRound +0x3c, byte +0x40, ChallengeBGMGameLevel +0x44."),
    ("applysave_v_lt_2", 0x144E11ACF, 2, "applysave_gate_v2", "ApplyLoadedSave 0x144e11a60",
     "cmp dword [rax+0x28], 2; jge latest",
     "v<2 only caps +0x238 when [save+0x1c4] (Coins) > 0; v>=2 always clamps +0x238=max(0,min([save+0x1c4], manager+0xe4 or 0x7fffffff))."),
    ("applysave_v_lt_3", 0x144E11BCB, 3, "applysave_gate_v3", "ApplyLoadedSave 0x144e11a60",
     "cmp dword [rax+0x28], 3; jl legacy",
     "v<3 derives +0x240 from max(0,[save+0x1bc]-[this+0x23c]); v>=3 reads [save+0x1c0] (PersistentAlcoholMaxBonus) directly."),
    ("applysave_v_lt_5", 0x144E12123, 5, "applysave_gate_v5", "ApplyLoadedSave 0x144e11a60",
     "cmp dword [rax+0x28], 5; jge skip",
     "v<5 calls 0x144e0d030 and sets byte [this+0x41b]=1; v>=5 skips."),
    ("reset_legacy_v_lt_7", 0x144E0DE7D, 7, "reset_helper_gate_v7", "SaveGame reset helper 0x144e0de70",
     "cmp dword [rdx+0x28], 7; jge skip",
     "v<7 resets 0x50-byte SearchState at save+0x280 via 0x144e04bc0(template byte0=0,byte1=1); v>=7 keeps serialized SearchState."),
    ("search_getter_v_lt_7", 0x144E181BA, 7, "search_gate_getter_v7", "func 0x144e181a0",
     "cmp dword [rax+0x28], 7; jl false",
     "returns true iff subsystem+0x3d8!=null, version>=7 and byte [save+0x280]!=0; v<7 returns false."),
    ("search_restore_v_lt_7", 0x144E1E070, 7, "search_gate_consumer_v7", "func 0x144e1e040",
     "cmp dword [rax+0x28], 7; jl early",
     "v<7 takes legacy early path; v>=7 additionally requires byte [save+0x280]!=0 and (vtable+0x2e8)==0."),
    ("search_fields_v_lt_14", 0x144E16C20, 14, "search_gate_consumer_v14", "func 0x144e16bdb",
     "cmp dword [rsi+0x28], 0x0e; jl legacy",
     "v<14 uses legacy branch at 0x144e16cb2; v>=14 reads search fields at save+0x2b8/+0x2c0."),
    ("applysave_v_ge_19", 0x144E11C06, 19, "applysave_gate_v19", "ApplyLoadedSave 0x144e11a60",
     "cmp dword [rdx+0x28], 0x13; jl skip",
     "when sil!=0 and v>=19 sets cl=1, enabling +0x244 clamp even when [save+0x1c8] (LP) <= 0; v<19 only clamps when [save+0x1c8]>0. No upper-bound compare exists after this gate."),
]

WRITER_STAMPS = [
    ("writer_stamp_0608a", 0x144E0608A, 0x144E06242, "0x144e0608a"),
    ("save_entry_stamp_19", 0x144E06510, 0x144E06799, "0x144e06510 (cold part 0x144e06618)"),
    ("writer_stamp_f912", 0x144E0F912, 0x144E0FC19, "0x144e0f912"),
    ("writer_stamp_10844", 0x144E10844, 0x144E10BB1, "0x144e10844"),
    ("writer_stamp_13730", 0x144E13730, 0x144E13740, "0x144e13730"),
]


def verify_anchors(img: PEImage, anchors) -> list:
    out = []
    for item in anchors:
        name, va, hx, note = item[0], item[1], item[2], item[3]
        kind = item[4] if len(item) > 4 else None
        target = item[5] if len(item) > 5 else None
        expected = bytes.fromhex(hx)
        actual = img.read(va, len(expected))
        if actual != expected:
            raise AssertionError(f"anchor {name} @ {va:#x}: expected {hx}, got {actual.hex()}")
        rec = {"va": f"{va:#x}", "bytes": hx, "note": note}
        if kind in ("call", "jmp"):
            if actual[0] not in (0xE8, 0xE9):
                raise AssertionError(f"anchor {name}: expected call/jmp opcode, got {actual[0]:#x}")
            rel = struct.unpack_from("<i", actual, 1)[0]
            got = va + 5 + rel
            if got != target:
                raise AssertionError(f"anchor {name}: rel target {got:#x} != {target:#x}")
            rec["rel_kind"] = kind
            rec["rel_target"] = f"{target:#x}"
        elif kind == "rip":
            if actual[:2] != b"\x48\x8d":
                raise AssertionError(f"anchor {name}: expected lea 48 8d, got {actual[:2].hex()}")
            rel = struct.unpack_from("<i", actual, 3)[0]
            got = va + 7 + rel
            if got != target:
                raise AssertionError(f"anchor {name}: rip target {got:#x} != {target:#x}")
            rec["rel_kind"] = "rip"
            rec["rel_target"] = f"{target:#x}"
        out.append((name, rec))
    return out


def verify_strings(img: PEImage) -> list:
    out = []
    for name, va, text, enc, note in STRINGS:
        raw = text.encode("utf-16le") + b"\0\0" if enc == "u16" else text.encode("ascii") + b"\0"
        actual = img.read(va, len(raw))
        if actual != raw:
            raise AssertionError(f"string {name} @ {va:#x}: expected {raw.hex()}, got {actual.hex()}")
        out.append({
            "name": name, "va": f"{va:#x}", "text": text, "encoding": enc,
            "raw_hex": raw.hex(), "note": note,
        })
    return out


def parse_descriptor(img: PEImage, desc_va: int) -> dict:
    name_ptr = img.u64(desc_va)
    name = img.cstr(name_ptr)
    return {
        "descriptor_va": f"{desc_va:#x}",
        "name_ptr": f"{name_ptr:#x}",
        "name": name,
        "flags": f"0x{img.u64(desc_va + 0x10):016x}",
        "type_id": img.u32(desc_va + 0x18),
        "type_name": TYPE_NAMES.get(img.u32(desc_va + 0x18), f"Type0x{img.u32(desc_va + 0x18):x}"),
        "dim": img.u16(desc_va + 0x30),
        "offset_raw": img.u16(desc_va + 0x32),
        "field_u34": img.u16(desc_va + 0x34),
        "field_u38": img.u32(desc_va + 0x38),
    }


def parse_property_layout(img: PEImage) -> dict:
    entry0 = img.u64(PROP_ARRAY_VA)
    if entry0 != PROP_ARRAY_ENTRY0:
        raise AssertionError(f"property array entry0 {entry0:#x} != {PROP_ARRAY_ENTRY0:#x}")
    props = []
    for i in range(1, PROP_ARRAY_COUNT):
        rec = parse_descriptor(img, img.u64(PROP_ARRAY_VA + i * 8))
        rec["array_index"] = i
        rec["is_template_descriptor"] = rec["flags"] == "0x0000000000000000"
        props.append(rec)
    top = [p for p in props if not p["is_template_descriptor"]]
    tmpl = [p for p in props if p["is_template_descriptor"]]
    if len(top) != 48 or len(tmpl) != 20:
        raise AssertionError(f"descriptor counts: top={len(top)} template={len(tmpl)} expected 48/20")
    sd = [p for p in top if p["name"] == "SaveDataVersion"]
    if len(sd) != 1:
        raise AssertionError(f"expected one top-level SaveDataVersion descriptor, got {len(sd)}")
    sd = sd[0]
    if (sd["descriptor_va"], sd["type_id"], sd["dim"], sd["offset_raw"], sd["flags"]) != (
        f"{SAVEDATAVERSION_DESC:#x}", 3, 1, 0x28, "0x0010000001000004"
    ):
        raise AssertionError(f"SaveDataVersion descriptor mismatch: {sd}")
    dup = parse_descriptor(img, SAVEDATAVERSION_DUP_DESC)
    if (dup["name"], dup["type_id"], dup["dim"], dup["offset_raw"], dup["flags"]) != (
        "SaveDataVersion", 3, 1, 0x28, "0x0010000001000014"
    ):
        raise AssertionError(f"duplicate SaveDataVersion descriptor mismatch: {dup}")
    return {
        "property_array_va": f"{PROP_ARRAY_VA:#x}",
        "entry0_method_va": f"{PROP_ARRAY_ENTRY0:#x}",
        "entry_count": PROP_ARRAY_COUNT,
        "descriptor_count": len(props),
        "top_level_count": len(top),
        "template_descriptor_count": len(tmpl),
        "descriptor_bytes_note": "name_ptr@+0x00, flags u64@+0x10, type_id u32@+0x18, dim u16@+0x30, offset_raw u16@+0x32, field_u34 u16@+0x34, field_u38 u32@+0x38; RAF aa",
        "save_data_version": {
            "descriptor_va": sd["descriptor_va"],
            "duplicate_descriptor_va": dup["descriptor_va"],
            "duplicate_descriptor": dup,
            "type_id": 3,
            "type_name": "IntProperty",
            "dim": 1,
            "uproperty_offset": "0x28",
            "offset_raw": 0x28,
            "flags_primary": sd["flags"],
            "flags_duplicate": dup["flags"],
            "encoding": "int32 little-endian at BCS_SaveGame+0x28",
        },
        "top_level_properties": top,
        "template_descriptors": tmpl,
        "notes": [
            "Reflection descriptor array order is recorded as-is; it is not proven here to equal GVAS serialized tag order.",
            "For IntProperty descriptors offset_raw (+0x32) equals the UPROPERTY offset (SaveDataVersion=0x28). BoolProperty descriptors show offset_raw=0x0001 and a separate u16 field_u34 (e.g. 0x02d0); bool storage encoding is not decoded in this slice.",
            "p12/p73 cite 46 BCS_SaveGame properties from usmap; this reflection array has 48 non-template descriptors including duplicate/type-0x0a entries (ReturnValue and the duplicate SaveDataVersion registration). Difference not reconciled here.",
        ],
    }


def version_matrix() -> tuple:
    versions = [-2147483648, -1, 0, 1, 2, 3, 4, 5, 6, 7, 13, 14, 18, 19, 20, 100, 2147483647]
    thresh = {
        "applysave_v_lt_1": 1, "applysave_v_lt_2": 2, "applysave_v_lt_3": 3,
        "applysave_v_lt_5": 5, "reset_legacy_v_lt_7": 7, "search_getter_v_lt_7": 7,
        "search_restore_v_lt_7": 7, "search_fields_v_lt_14": 14,
    }
    rows = []
    for v in versions:
        gates = {gid: (v < t) for gid, t in thresh.items()}
        gates["applysave_v_ge_19"] = v >= 19
        rows.append({
            "save_data_version": v,
            "writer_populate_stamps_19": True,
            "gates": gates,
            "legacy_defaults_branch": v < 1,
            "legacy_caps_branch": v < 2,
            "legacy_alcohol_branch": v < 3,
            "legacy_migration_flag_branch": v < 5,
            "search_state_reset_branch": v < 7,
            "search_state_getter_returns_true_possible": v >= 7,
            "search_fields_modern_branch": v >= 14,
            "post19_clamp_enabled_when_sil_true": v >= 19,
            "exe_rejects_newer_version": False,
            "exe_rejects_negative_or_old_version": False,
        })
    byv = {r["save_data_version"]: r for r in rows}
    checks = [
        ("v19_writer_value_enables_ge19", byv[19]["gates"]["applysave_v_ge_19"] and not byv[19]["search_state_reset_branch"]),
        ("v20_same_gate_row_as_v19", byv[20]["gates"] == byv[19]["gates"]),
        ("v100_same_gate_row_as_v19", byv[100]["gates"] == byv[19]["gates"]),
        ("intmax_same_gate_row_as_v19", byv[2147483647]["gates"] == byv[19]["gates"]),
        ("v19_v20_v100_intmax_not_rejected", all(byv[k]["exe_rejects_newer_version"] is False for k in (19, 20, 100, 2147483647))),
        ("v4_not_refused_and_legacy_migration_branch", byv[4]["exe_rejects_newer_version"] is False and byv[4]["legacy_migration_flag_branch"] is True),
        ("v3_no_upper_bound_gate", byv[3]["gates"]["applysave_v_ge_19"] is False and byv[3]["exe_rejects_newer_version"] is False),
        ("v0_legacy_defaults", byv[0]["legacy_defaults_branch"] and byv[0]["legacy_caps_branch"] and byv[0]["legacy_alcohol_branch"]),
        ("neg1_legacy_defaults", byv[-1]["legacy_defaults_branch"] is True),
        ("intmin_legacy_defaults", byv[-2147483648]["legacy_defaults_branch"] is True),
        ("v7_search_state_preserved", byv[7]["search_state_reset_branch"] is False and byv[7]["search_state_getter_returns_true_possible"] is True),
        ("v13_legacy_vs_v14_modern_search_fields", byv[13]["search_fields_modern_branch"] is False and byv[14]["search_fields_modern_branch"] is True),
    ]
    if not all(ok for _n, ok in checks):
        raise AssertionError(f"policy self-check failed: {checks}")
    return rows, [{"name": n, "passed": True} for n, _ok in checks]


def build_evidence(img: PEImage) -> dict:
    anchors = dict(verify_anchors(img, ANCHORS))
    strings = verify_strings(img)
    layout = parse_property_layout(img)
    matrix, checks = version_matrix()
    gate_list = []
    for gid, va, thresh, anchor, func, compare, meaning in GATES:
        if anchor not in anchors:
            raise AssertionError(f"gate {gid} references missing anchor {anchor}")
        gate_list.append({
            "id": gid, "va": f"{va:#x}", "threshold": thresh,
            "anchor": anchor, "function": func, "compare": compare, "branch_if_lt_or_ge": meaning,
        })
    stamps = []
    for anchor, func_va, store_va, func_label in WRITER_STAMPS:
        if anchor not in anchors:
            raise AssertionError(f"writer stamp missing anchor {anchor}")
        stamps.append({
            "function": func_label, "function_va": f"{func_va:#x}",
            "store_va": f"{store_va:#x}", "anchor": anchor,
            "value": 19, "value_hex": "0x13",
        })
    ev = {
        "schema": "p45_agent22_save_orchestration_v1",
        "task": "p45",
        "agent": 22,
        "role": "helper",
        "slice": "BCS_PlayerProgressSubsystem save/load orchestration + MySaveModule path/migration (independent exe verification)",
        "target": {
            "exe_name": EXE_NAME,
            "size": EXE_SIZE,
            "sha256": EXE_SHA256,
            "image_base": f"{IMAGE_BASE:#x}",
            "pe_sections": [
                {"name": n, "rva": f"{r:#x}", "vsize": v, "raw_ptr": p, "raw_size": rs}
                for n, r, v, p, rs in img.sections if n in (".text", ".rdata", ".data")
            ],
        },
        "verification": {
            "anchors_checked": len(anchors),
            "strings_checked": len(strings),
            "all_anchor_bytes_match": True,
            "all_relative_targets_match": True,
            "descriptor_checks": True,
            "policy_matrix_checks": checks,
        },
        "headline_findings": [
            "BCS_SaveGame.SaveDataVersion is IntProperty UPROPERTY +0x28 (descriptor 0x1478de9e0 in reflection array 0x1478e0598, duplicate descriptor 0x1479273c0).",
            "All five shipping BCS_PlayerProgressSubsystem populate/write paths stamp SaveDataVersion=19 (0x13): 0x144e06242, 0x144e06799 (save entry 0x144e06510), 0x144e0fc19, 0x144e10bb1, 0x144e13740.",
            "Subsystem loaders/ApplyLoadedSave only perform signed lower-bound compares against SaveDataVersion (1,2,3,5,7,14,19); there is no upper-bound compare or newer-version refusal branch. Values >=19 take the latest branch, negatives take legacy branches.",
            "p12/p73 typed host policy 'valid 0..3; >3 refused UNSUPPORTED_VERSION' is host policy, not exe behavior, for BCS_SaveGame. p73 explicitly marks SaveDataVersion>3 as not probed.",
            "ChallengeData slot +0x408 uses BCS_SaveGame::StaticClass(0) at 0x144e0df9e (BCS_SaveGame, not a challenge-specific class), rejects GameLevel mismatch at 0x144e0dfd0, then applies via 0x144e13420(this,1,obj).",
            "DemoBuild stub 0x144480680 is 32 c0 c3 cc (xor al,al; ret = false) reached by jmp 0x144d90f80; shipping does not take the DemoBuild early-return path.",
            "No checksum or compression envelope is present in slot writes: SaveGameData 0x144e0d150 calls 0x14289af20 -> SaveGameToMemory 0x14289ad60 then raw slot write; generic loader checks magic 0x53415647 ('GVAS') and only compares FileVersion <3 (no upper bound).",
        ],
        "anchors": anchors,
        "strings": strings,
        "bcs_savegame_class": {
            "name": "BCS_SaveGame",
            "class_path": "/Script/Bacchus.BCS_SaveGame",
            "staticclass_builder_va": "0x144d0b220",
            "class_size": "0x2d0",
            "alignment": 8,
            "class_flags": "0x10000000",
            "class_name_string_va": "0x14791a4e8",
            "package_string_va": "0x1478458c0",
            "global_class_holder_va": "0x148afde20",
            "new_object_va": "0x14287b1f0",
            "cast_check_va": "0x14287b720",
            "slot_exists_va": "0x14287c260",
            "source": "BCS_SaveGame::StaticClass builder 0x144d0b220 verified by anchor class_staticclass_entry + string anchors; class size/flags from builder immediates noted in prior agent-22 disassembly",
        },
        "property_layout": layout,
        "version_model": {
            "field": "BCS_SaveGame+0x28 (int32, SaveDataVersion)",
            "writer_value": 19,
            "writer_stamps": stamps,
            "gates": gate_list,
            "upper_bound_refusal_found": False,
            "checksum_validation_found": False,
            "policy_matrix": matrix,
            "policy_model_note": "Policy matrix transcribes static compare/branch bytes listed in gates[]; it models branch selection, not a full runtime execution. Signed comparisons: jge/jl on int32 at +0x28.",
        },
    }
    ev["orchestration"] = orchestration_facts(anchors)
    ev["corrupt_and_default_rules"] = corrupt_default_facts()
    ev["paths"] = paths_facts(anchors, strings)
    ev["cross_check"] = crosscheck_facts()
    ev["open_items"] = open_items()
    return ev


def _need_anchors(names, anchors, where):
    missing = [n for n in names if n not in anchors]
    if missing:
        raise AssertionError(f"{where}: missing anchors {missing}")


def orchestration_facts(anchors: dict) -> dict:
    used = [
        "save_entry_head", "save_entry_staticclass_call", "save_entry_newobject_call",
        "save_entry_cast_call", "save_entry_store_3d8", "save_entry_mode_cmp",
        "save_entry_store_3e0", "save_entry_store_3e8", "save_entry_stamp_19",
        "save_entry_populate_1b4_call", "save_entry_listener_mode_cmp",
        "save_entry_listener_call1", "save_entry_listener_call2", "save_entry_tail_call",
        "caller_reset_new", "caller_save_after_mutation", "caller_challenge_save", "caller_f912_tail",
        "gamedata_loader_demobuild_call", "gamedata_guard", "gamedata_mode_cmp",
        "gamedata_active_ptr_cmp", "gamedata_slot_lea", "gamedata_load_call",
        "gamedata_staticclass_call", "gamedata_reset_call", "gamedata_apply_jmp",
        "challenge_loader_ending_gate_call", "challenge_loader_guard", "challenge_loader_mode_cmp",
        "challenge_loader_set232", "challenge_loader_cached_ptr_cmp", "challenge_loader_slot_exists_call",
        "challenge_loader_slot_lea", "challenge_loader_load_call", "challenge_loader_staticclass_arg",
        "challenge_loader_staticclass_call", "challenge_loader_gamelevel_call",
        "challenge_loader_gamelevel_cmp", "challenge_loader_reset_call", "challenge_loader_apply_call",
        "challenge_loader_fail", "set_active_guard", "set_active_mode_cmp", "set_active_mode_cmp2",
        "set_active_apply_call", "set_active_store_260", "set_active_clear_232",
        "applysave_ptr_required", "applysave_gate_v1", "applysave_gate_v2", "applysave_gate_v3",
        "applysave_gate_v5", "applysave_gate_v19", "applysave_v5_migration_call",
        "applysave_v5_legacy_flag", "applysave_after_v5_call", "reset_helper_head",
        "reset_helper_gate_v7", "gamelevel_helper_head", "gamelevel_helper_ret",
        "reset_clear_3e8", "reset_gamedata_slot_lea", "reset_gamedata_slot_exists_call",
        "reset_gamedata_reset_call", "reset_gamedata_delete_call", "reset_challenge_slot_lea",
        "reset_challenge_slot_exists_call", "reset_challenge_delete_call",
        "generic_save_core_call", "gamedata_save_direct_call", "savegame_slot_direct_call",
    ]
    _need_anchors(used, anchors, "orchestration")
    return {
        "subsystem": {
            "class": "BCS_PlayerProgressSubsystem (vtable 0x14790b3c0, ctor 0x144d11460, size 0x4de)",
            "members": {
                "+0x232": "challenge data active/loaded flag (set to 1 by ChallengeData loader success and mode==1 early return; cleared to 0 by SetActiveSave tail)",
                "+0x260": "OneNightCount mirror (copied from save+0x1b4 via 0x144e09c70 in save entry; copied back in SetActiveSave)",
                "+0x3d8": "default SaveGame object pointer (created by save entry if null)",
                "+0x3e0": "active GameData object pointer",
                "+0x3e8": "active ChallengeData object pointer",
                "+0x3f0": "current slot mode byte (0=GameData, 1=ChallengeData)",
                "+0x3f8": "FString slot name 'GameData' (ctor lea @0x144d116a3; name W:GameData @0x144d116b1)",
                "+0x408": "FString slot name 'ChallengeData' (ctor lea @0x144d1182e; name W:ChallengeData @0x144d11835)",
                "+0x418": "guard byte checked by SaveGameData/async refresh",
                "+0x419": "guard byte: loaders/SetActiveSave return false when non-zero",
                "+0x41b": "legacy flag set to 1 by ApplyLoadedSave when SaveDataVersion < 5",
            },
            "ctor_evidence": ["ctor_vptr_lea", "ctor_gamedata_slot_lea", "ctor_gamedata_name_lea",
                              "ctor_zero_3d8", "ctor_zero_3e0", "ctor_zero_3e8", "ctor_zero_3f0",
                              "ctor_challenge_slot_lea", "ctor_challenge_name_lea"],
        },
        "save_flow": {
            "triggers": [
                {"function": "0x144e09390", "role": "new/reset save", "call_site": "0x144e094d3", "anchor": "caller_reset_new"},
                {"function": "0x144e0dd60", "role": "save after state mutation", "call_site": "0x144e0de47", "anchor": "caller_save_after_mutation"},
                {"function": "0x144e0e010", "role": "challenge save", "call_site": "0x144e0e063", "anchor": "caller_challenge_save"},
                {"function": "0x144e0f912", "role": "save + tail jump", "call_site": "0x144e0fccb", "anchor": "caller_f912_tail"},
            ],
            "entry_0x144e06510": {
                "object_creation": "if [this+0x3d8]==null: BCS_SaveGame::StaticClass(0) @0x144e06538 -> NewObject 0x14287b1f0 @0x144e0655d -> cast 0x144d0b220 @0x144e0656c -> store [this+0x3d8] @0x144e065a8",
                "mode_routing": "cmp byte [this+0x3f0],0 @0x144e065af: mode 0 stores new object at +0x3e0 @0x144e065d5; mode 1 stores it at +0x3e8 @0x144e065fb",
                "populate_order_observed": "state fields copied into object at +0x3d8; 0x144e09c70 copies OneNightCount +0x1b4 from subsystem+0x260 @0x144e06779; then SaveDataVersion=19 stamped @0x144e06799; then 0x144e0b870 @0x144e067a0 and 0x144e35e90 @0x144e067b4",
                "field_copy_map_from_disassembly": {
                    "save+0x1b1": "subsystem+0x25c (byte)", "save+0x1b2": "subsystem+0x25d (byte)",
                    "save+0x1b4": "subsystem+0x260 via 0x144e09c70", "save+0x1bc": "clamp(subsystem+0x23c + subsystem+0x240)",
                    "save+0x1c0": "subsystem+0x240", "save+0x1c4": "subsystem+0x238", "save+0x1c8": "subsystem+0x244",
                    "save+0x28": "19 (0x13)", "save+0x2c": "subsystem+0x270", "save+0x30": "subsystem+0x19c",
                    "save+0x34": "subsystem+0x274", "save+0x38": "subsystem+0x1d8", "save+0x3c": "subsystem+0x1dc",
                    "save+0x40": "subsystem+0x1e0 (byte)", "save+0x44": "subsystem+0x1e4",
                },
                "listeners": "mode==1 selects slot +0x408 else +0x3f8 @0x144e069af; listener 0x144e0e6a0 called @0x144e069d6 / @0x144e06a01; tail helper 0x144e0e3f0 @0x144e06a09",
            },
            "save_data_0x144e0d150": {
                "object_choice": "[this+0x3e0] else (mode byte +0x3f0==0 ? [this+0x3d8] : null)",
                "preconditions": "0x144e0c3a0(this)==true; object non-null; byte [obj+0x1b0]==0 (then sets [obj+0x1b0]=1)",
                "raw_slot_write": "if guards +0x419==0, +0x418==0, +0x1f8==0: call 0x14289af20(obj,&this+0x3f8,0) @0x144e0d1f7; otherwise fallback listener 0x144e0e6a0 + 0x144e0e3f0; slot always +0x3f8 (GameData)",
                "tail_0x14289af20": "calls SaveGameToMemory 0x14289ad60 into a TArray @0x14289af46, gets save system, invokes vtable+0x28(saveSystem, 0, slotFString, userIndex, buffer) raw slot write",
            },
        },
        "load_flow": {
            "ending_selection_gate_0x144e0c3a0": {
                "condition": "returns true iff manager=[this+0x2d0] non-null, int [manager+0x248] != 0, and that int value is present in save.AchievedEndingIDs array (+0x158 data, +0x160 count); if called while +0x3e0 null and mode +0x3f0 != 0 returns false; mode 0/null-object checks apply before array lookup",
                "callers": ["SaveGameData 0x144e0d150", "ChallengeData loader 0x144e0df20 start"],
            },
            "gamedata_loader_0x144e0e300": {
                "steps": [
                    "call DemoBuild stub 0x144480680 @0x144e0e30d: returns false (32 c0 c3 cc); jne 0x144e0e3d7 early-return-true is NOT taken in shipping",
                    "if byte [this+0x419]!=0 return false @0x144e0e31a",
                    "if byte [this+0x3f0]==0 return true without loading @0x144e0e326 (mode is not GameData)",
                    "if [this+0x3e0]!=0 skip slot load and apply existing pointer @0x144e0e332",
                    "call LoadGameFromSlot 0x1428905b0(&this+0x3f8, 0) @0x144e0e345 -> null => failure/return false (0x144e0e377 clears rdi, 0x144e0e3ca returns false; +0x3e0 stored null)",
                    "call BCS_SaveGame::StaticClass(0) @0x144e0e354 and compare object class; mismatch clears rdi=null @0x144e0e377",
                    "store [this+0x3e0]=obj, call reset helper 0x144e0de70(this,obj) @0x144e0e3aa",
                    "tail jmp SetActiveSave 0x144e13420(this, 0, obj) @0x144e0e3c5",
                ],
            },
            "challenge_loader_0x144e0df20": {
                "steps": [
                    "call 0x144e0c3a0 @0x144e0df2d; false => return false",
                    "if byte [this+0x419]!=0 return false @0x144e0df3a",
                    "if byte [this+0x3f0]==1: set byte [this+0x232]=1 and return true @0x144e0df47/0x144e0df50 (already in ChallengeData mode)",
                    "if [this+0x3e8]==null: call 0x144e09b30 slot-exists; false => fail @0x144e0df64..0x144e0df71",
                    "reuse [this+0x3e8] if non-null, else LoadGameFromSlot 0x1428905b0(&this+0x408, 0) @0x144e0df8f",
                    "cast via BCS_SaveGame::StaticClass(0) (xor ecx,ecx @0x144e0df9c; call @0x144e0df9e); null/wrong class => fail",
                    "call 0x144e0b640 (max(1, [manager+0x120])) @0x144e0dfcb; cmp [obj+0x30],eax @0x144e0dfd0; GameLevel mismatch => fail",
                    "call reset helper 0x144e0de70(this,obj) @0x144e0dfdb",
                    "call SetActiveSave 0x144e13420(this, 1, obj) @0x144e0dfe8; if true falls through to set +0x232=1 @0x144e0df50; any failure returns false without setting +0x232 @0x144e0dff5",
                ],
                "resolves_p12_open_item": "ChallengeData slot +0x408 is loaded as BCS_SaveGame (StaticClass 0 at 0x144e0df9e), not a challenge-specific class",
            },
            "set_active_0x144e13420": {
                "steps": [
                    "if byte [this+0x419]!=0 return false @0x144e13428",
                    "if byte [this+0x3f0]==mode (bpl) return true @0x144e13444/0x144e1344b",
                    "clear/move old +0x3e0/+0x3e8 slots via refcount helpers 0x144af6bc0 / 0x14141a2a0; set +0x3f0=mode; +0x3d8=obj; store +0x3e0 (mode 0) or +0x3e8 (mode 1)",
                    "if [this+0x3d8]!=0 call ApplyLoadedSave 0x144e11a60(this, sil=1) @0x144e13544",
                    "copy save/current +0x1b4 -> this+0x260 @0x144e13570; clear byte [this+0x232]=0 @0x144e13576; return true",
                ],
            },
            "apply_loaded_save_0x144e11a60": {
                "precondition": "requires [this+0x3d8]!=null (cmp @0x144e11a71; else return)",
                "version_gates": "see version_model.gates; all gates are signed lower-bound compares on [save+0x28]",
                "final": "no upper-bound check; after gate work clamps +0x27c, clears byte [this+0x1ec]=0, fires event 0x142302eb0 on subsystem+0xa0 with old/new ending id if changed",
            },
            "reset_helper_0x144e0de70": "null-safe (test rdx,rdx @0x144e0de70); if SaveDataVersion < 7 (@0x144e0de7d) resets 0x50-byte SearchState at save+0x280 via 0x144e04bc0(template byte0=0,byte1=1) @0x144e0dece; called by both loaders and from 0x144e0c82d/0x144e0dfdb/0x144e0e3aa",
            "delete_reset_0x144e09660": {
                "steps": [
                    "clears subsystem +0x1b0, +0x1b8, +0x1c0, +0x1c8, +0x1d4",
                    "requires +0x418==0 and +0x419==0",
                    "if mode +0x3f0==1 calls GameData loader 0x144e0e300; failure => return false",
                    "if not DemoBuild and slotExists(&+0x408)==true: delete slot(&+0x408) @0x144e096f3; clear [this+0x3e8] @0x144e09709",
                    "slotExists(&+0x3f8) @0x144e09717: delete slot(&+0x3f8) @0x144e09752 and call 0x144e11540 @0x144e09723/0x144e0975e; returns true only if deletes succeed",
                ],
            },
            "async_refresh_0x144e13350": "guards +0x418/+0x419; if mode +0x3f0==1 calls GameData loader 0x144e0e300; caches/restores subsystem+0x254 around 0x144e106f0; success calls 0x142f057b0 -> 0x144e124c0 (not fully mapped in this slice)",
        },
        "derived_notes": [
            "All save entry stamps write 19 regardless of previous object contents; any input/probe value at +0x28 is overwritten on subsystem populate paths 0x144e0608a/0x144e06510/0x144e0f912/0x144e10844/0x144e13730.",
            "0x144e13730 copies subsystem fields into an existing save object and stamps +0x28=19 (callers 0x144e082c7, 0x144e0fd70; from prior agent-22 disassembly).",
            "Not fully mapped in this slice: SaveGameData continuation past 0x144e0d290, internals of listener 0x144e0e6a0, exact field semantics of +0x2a8/+0x2c0 in 0x144e16bdb beyond version gate, and non-critical helper internals.",
        ],
    }


def corrupt_default_facts() -> list:
    return [
        {
            "case": "no checksum or compression envelope",
            "exe_evidence": "slot write path 0x14289af20 -> SaveGameToMemory 0x14289ad60 -> raw save-system vtable+0x28 write; loader magic check at 0x142890768 expects 0x53415647 ('GVAS') and p73 probe31 files are raw GVAS",
            "behavior": "no hash/CRC/checksum field or validation routine found in this slice; desktop .sav is raw GVAS bytes",
            "confidence": "confirmed for inspected writer/loader path; not a proof that no other subsystem checks file size or external metadata",
        },
        {
            "case": "bad magic / corrupt container",
            "exe_evidence": "cmp dword [rsp+0x60],0x53415647 at 0x142890768; mismatch goes to failure/null return; p73 probe31 bad-magic case rejected by original",
            "behavior": "LoadGameFromSlot 0x1428905b0 returns null; GameData loader returns false with +0x3e0 null; ChallengeData loader returns false with +0x232 unset",
            "confidence": "confirmed (disassembly + p73 live probe31 observation)",
        },
        {
            "case": "null, truncated or unparsable slot",
            "exe_evidence": "GameData loader test rax,rax @0x144e0e34d then je @0x144e0e377 clears object and returns false; ChallengeData loader test rax,rax @0x144e0df97 then fail path @0x144e0dfc1/0x144e0dff5",
            "behavior": "load returns false; no default object is substituted on load failure; +0x232 not set for ChallengeData",
            "confidence": "confirmed; p73 probe31 truncation rejected by original",
        },
        {
            "case": "wrong class in GVAS header",
            "exe_evidence": "BCS_SaveGame::StaticClass(0) @0x144e0e354 (GameData) and @0x144e0df9e (ChallengeData) then class hierarchy/qword compare; mismatch sets object pointer null and fails",
            "behavior": "reject as load failure; p73 probe31 wrong-class rejected by original; BCS_SystemSaveGame is a separate class with separate loading path",
            "confidence": "confirmed (disassembly + p73 probe31); exact class-check helper semantics not renamed",
        },
        {
            "case": "GVAS FileVersion < 3 (legacy header)",
            "exe_evidence": "cmp dword [rsp+0x54],3; jl legacy @0x1428902f1",
            "behavior": "takes legacy branch; p73 probe31 observed FileVersion=2 rejected by original and FileVersion=4 accepted",
            "confidence": "confirmed disassembly; live observation from p73 probe31",
        },
        {
            "case": "GVAS FileVersion > 3 (newer header)",
            "exe_evidence": "only cmp <3 at 0x1428902f1; no upper-bound compare in inspected loader header path",
            "behavior": "accepted and parsed with v3 layout (p73 probe31 FileVersion=4 accepted); host p12/p73 strict refusal is host policy",
            "confidence": "confirmed (disassembly + p73 live probe)",
        },
        {
            "case": "SaveDataVersion negative or old (0..18)",
            "exe_evidence": "signed gates at 0x144e11acf/0x144e11bcb/0x144e11c44/0x144e12123, 0x144e0de7d, 0x144e181ba, 0x144e1e070, 0x144e16c20; see version_model",
            "behavior": "not refused; v<1/2/3/5/7/14 select legacy/migration branches; negative int32 takes all legacy branches",
            "confidence": "confirmed branch bytes; runtime behavior of every legacy path not executed here",
        },
        {
            "case": "SaveDataVersion newer (>3, including 19 and above)",
            "exe_evidence": "only signed lower-bound compares; latest gate cmp [rdx+0x28],0x13; jl @0x144e11c06 (v>=19 enables same branch); no compare >19 or refusal branch found",
            "behavior": "not refused by subsystem loader/ApplyLoadedSave; values 19, 20, 100, 0x7fffffff follow identical static branch rows",
            "confidence": "confirmed for the nine listed gates in this slice; not a whole-binary proof against checks in other functions",
        },
        {
            "case": "ChallengeData GameLevel mismatch",
            "exe_evidence": "call 0x144e0b640 @0x144e0dfcb -> max(1,[manager+0x120]); cmp [obj+0x30],eax; jne fail @0x144e0dfd0",
            "behavior": "reject ChallengeData slot; return false without setting +0x232",
            "confidence": "confirmed disassembly; live probe not performed by agent-22",
        },
        {
            "case": "ChallengeData ending selection gate",
            "exe_evidence": "call 0x144e0c3a0 @0x144e0df2d; requires manager+0x2d0, [manager+0x248]!=0, id present in AchievedEndingIDs (+0x158/+0x160)",
            "behavior": "if gate false, ChallengeData loader returns false before touching slot; exact meaning of manager+0x248 not named in this slice",
            "confidence": "confirmed bytes; field naming hypothesis",
        },
        {
            "case": "default SaveGame object creation",
            "exe_evidence": "save entry 0x144e06510: if [this+0x3d8]==null calls StaticClass(0), NewObject 0x14287b1f0, cast, stores +0x3d8, then stores +0x3e0 (mode 0) or +0x3e8 (mode 1), populates state and stamps 19",
            "behavior": "first save creates a default BCS_SaveGame object; mode controls which active pointer receives it; stored save always has SaveDataVersion=19",
            "confidence": "confirmed disassembly and anchors; CDO default at +0x28 not read here",
        },
        {
            "case": "save entry with existing +0x3d8 object",
            "exe_evidence": "0x144e06510 loads [rcx+0x3d8]; if non-null skips allocation, reuses object, re-populates fields and restamps +0x28=19",
            "behavior": "existing/default object is overwritten by subsystem state; any previous SaveDataVersion is replaced with 19",
            "confidence": "confirmed disassembly",
        },
    ]


def paths_facts(anchors: dict, strings: list) -> dict:
    used = [
        "path_env_lea", "path_env_read_call", "path_empty_lea", "path_seg_dotdot_lea",
        "path_seg_locallow_lea", "path_seg_alliance_lea", "path_seg_game_lea",
        "path_join_call1", "path_format_lea", "path_format_call", "path_join_call2",
        "path_migration_call", "path_migration_store", "legacy_scan_glob_lea",
        "legacy_vtable_78", "legacy_enum_call", "legacy_join_call1", "legacy_active_exists_call",
        "legacy_copy_call", "legacy_fail_report", "legacy_ret_true",
    ]
    _need_anchors(used, anchors, "paths")
    smap = {s["name"]: s["va"] for s in strings}
    return {
        "active_path_builder": {
            "va": "0x1461b1090",
            "signature": "(this, outFString, slotFString)",
            "env_var": {"name": "LOCALAPPDATA", "string_va": smap["LOCALAPPDATA"], "read_call": "0x14131acf0 @0x1461b10c3"},
            "empty_env_fallback": {"string_va": "0x146922a20", "note": "empty FString selected when env length at [rbp-0x49]==0"},
            "segment_array": [
                {"index": 0, "value": "%LOCALAPPDATA% (env value or empty)", "note": "at [rbp-0x19], length [rbp-0x11]"},
                {"index": 1, "value": "..", "string_va": smap["dotdot"]},
                {"index": 2, "value": "LocalLow", "string_va": smap["LocalLow"]},
                {"index": 3, "value": "AllianceArts", "string_va": smap["AllianceArts"]},
                {"index": 4, "value": "PUKEY_GODDESS_SHOT_TRICK", "string_va": smap["PUKEY_GODDESS_SHOT_TRICK"]},
            ],
            "join_helper": "0x1412c6290 (called @0x1461b114e with 5 segments, then @0x1461b11a1 with activeDir+filename; helper 0x141174930 handles '/'/'\\' separators)",
            "filename_format": {"value": "%s.sav", "string_va": smap["sav_format"], "format_call": "0x1411756b0 @0x1461b1161"},
            "result_for_slots": {
                "GameData": "%LOCALAPPDATA%\\..\\LocalLow\\AllianceArts\\PUKEY_GODDESS_SHOT_TRICK\\GameData.sav",
                "ChallengeData": "%LOCALAPPDATA%\\..\\LocalLow\\AllianceArts\\PUKEY_GODDESS_SHOT_TRICK\\ChallengeData.sav",
            },
            "migration_invocation": "always calls migration helper 0x1461b0cf0 @0x1461b1246 under critical section 0x148b37c88; stores bool result at 0x148b37c84 @0x1461b1252",
        },
        "legacy_migration_helper": {
            "va": "0x1461b0cf0",
            "signature": "(struct {*activeDir, *localAppDataEnv, *legacyGameDirName}, ...)",
            "legacy_segments": ["%LOCALAPPDATA%", "..", "LocalLow", "AllianceArts", "DrunkenGoddessReflux"],
            "legacy_game_dir_string_va": smap["DrunkenGoddessReflux"],
            "logic": [
                "if activeDir exists (platform file API vtable+0x118 @0x1461b0e08) return true (skip migration)",
                "build legacyDir from env base + [.., LocalLow, AllianceArts, legacyGameDirName (DrunkenGoddessReflux)] via 0x1412c6290",
                "if legacyDir does not exist return true",
                "enumerate legacyDir\\*.sav (glob string 0x14705fad0 @0x1461b0e74; helper 0x1411b0700 @0x1461b0e5c; vtable+0x78 @0x1461b0e7f)",
                "for each FString entry call platform vtable+0x208(file, activeDir) @0x1461b0fc2 to copy/move to activeDir",
                "count failures; if >0 call platform vtable+0x1f8(activeDir) @0x1461b101e to report",
                "return true (al=1 @0x1461b106d) after cleanup",
            ],
            "source_strings": ["LOCALAPPDATA", "dotdot", "LocalLow", "AllianceArts", "DrunkenGoddessReflux", "sav_glob"],
        },
        "notes": [
            "Active .sav directory is %LOCALAPPDATA%\\..\\LocalLow\\AllianceArts\\PUKEY_GODDESS_SHOT_TRICK (not the Saved/Config INI directory).",
            "Migration only copies .sav files; it does not rename the legacy directory or touch INI files.",
            "This is Windows desktop original behavior; no PS4/Orbis path exists in these functions - console root remains host policy and console-PENDING.",
        ],
    }


def crosscheck_facts() -> dict:
    return {
        "scoped_to": "BCS_SaveGame writes through BCS_PlayerProgressSubsystem populate/write paths; BCS_SystemSaveGame and BCS_GameUserSettings are separate classes and out of this scan",
        "p12_p73_save_data_version_policy": {
            "claims": {
                "p12": "docs/gameplay/save_format_recovered.md: typed SaveDataVersion valid 0..3; >3 is UNSUPPORTED_VERSION; <0 VALIDATION_FAILED (also notes FileVersion has no upper bound)",
                "p73": "docs/gameplay/save_format_host.md: host supports 0..3 and refuses >3; table marks SaveDataVersion >3 as 'not probed' by original",
            },
            "exe_counter_evidence": "BCS_SaveGame.SaveDataVersion is +0x28; all five subsystem writer/populate paths stamp 19; loaders only compare signed lower bounds (1,2,3,5,7,14,19) with no upper-bound compare/refusal",
            "verdict": "For BCS_SaveGame, host 'valid 0..3 / >3 refused' is host policy, not recovered exe behavior. Original writer emits 19 for subsystem-populated saves and original loader does not refuse newer values (>3). Host codecs should document this divergence; typed refusal of >3 cannot be presented as faithful original validation.",
            "p12_negative_policy": "p12 VALIDATION_FAILED for <0 also has no exe refusal branch; negative int32 follows legacy v<1 branches.",
        },
        "v3_capture_provenance": {
            "scan": "agent-22 scanned 73 C:\\dgps4-a51\\probe_out\\*.sav over SSH: only 4 files contain a SaveDataVersion property tag (2 identical BCS_SaveGame files, 2 identical BCS_SystemSaveGame files)",
            "bcs_savegame_v3_files": [
                {"name": "reloaded_scalars.sav", "size": 2327, "sha256_prefix": "1b01c3b0", "SaveDataVersion": 3, "class": "/Script/Bacchus.BCS_SaveGame"},
                {"name": "bcs_savegame_scalars.sav", "size": 2327, "sha256_prefix": "1b01c3b0", "SaveDataVersion": 3, "class": "/Script/Bacchus.BCS_SaveGame"},
            ],
            "provenance": "C:\\dgps4-a51\\tools_tmp\\probe17.js defines saveObj() calling generic SaveGameToMemory 0x14289ad60; at the end it loads a hardcoded GVAS hex via 0x142890130 into an object, mutates fields in memory, then calls saveObj(obj, 'reloaded_scalars'). The v3 value therefore came from the hand-built input fixture and was preserved by the generic serializer; the probe bypasses the subsystem populate paths that stamp 19.",
            "confidence": "confirmed from probe17.js source and output hash; explains why this capture must not be used to infer the subsystem SaveDataVersion",
            "default_captures": "35 bcs_savegame_default captures (sha f447f99c...) carry zero properties/tags; consistent with never-populated default object, give no SaveDataVersion evidence",
            "system_class": "p31_i_system_class.sav / systemsave_culture.sav (sha d007c2b8..., 1869 B) are BCS_SystemSaveGame with SaveDataVersion=3; separate class, writer not inspected by agent-22, do not generalize either value to it without its own writer evidence",
        },
        "challenge_data_class": {
            "p12_open_item": "p12 listed ChallengeData target class as open",
            "resolution": "Challenge loader 0x144e0df20 casts via BCS_SaveGame::StaticClass(0) (xor ecx,ecx @0x144e0df9c, call 0x144d0b220 @0x144e0df9e) => class /Script/Bacchus.BCS_SaveGame; then rejects GameLevel mismatch ([obj+0x30] vs max(1,[manager+0x120]) @0x144e0dfcb/0x144e0dfd0)",
            "status": "exe-confirmed",
        },
        "demobuild_claim": {
            "correction": "DemoBuild stub 0x144480680 bytes are 32 c0 c3 cc (xor al,al; ret => false), reached by jmp 0x144d90f80. In GameData loader 0x144e0e300 test al; jne early-return-true is NOT taken in shipping. Any note saying DemoBuild stub returns true is wrong.",
            "impact": "Shipping GameData loader proceeds to +0x419/+0x3f0 checks and loads slot +0x3f8; it does not short-circuit.",
        },
        "file_version": {
            "finding": "generic loader cmp dword [rsp+0x54],3; jl @0x1428902f1 (no upper bound); matches p12/p73 probe31 observation FileVersion=4 accepted, FileVersion=2 rejected; host strict refusal is host policy",
        },
        "property_count": {
            "finding": "reflection descriptor array 0x1478e0598 has 69 entries (method pointer + 68 descriptors: 48 non-template, 20 template); p73/p12 cite 46 BCS_SaveGame properties from usmap; not reconciled in this slice",
            "impact": "none for SaveDataVersion offset (descriptor + raw store bytes agree); may reflect transient/deprecated/duplicate registration entries",
        },
        "cross_check_with_tools_save": "agent-22 did not modify tools/save or tests/persistence; the p45 owner can fold the BCS_SaveGame writer value 19 / no-upper-bound rule into analysis/rev/save_functions.json and docs/rev/save_dossier.md. Existing p73 fixtures bcs_savegame_scalars.sav and bcs_savegame_search_state.sav encode SaveDataVersion=3 from the probe generator; they remain valid syntax/format fixtures but are not faithful subsystem-writer value fixtures.",
    }


def open_items() -> list:
    return [
        "No live runtime execution of ApplyLoadedSave per SaveDataVersion was performed by agent-22; branch-level exe proof only. Next probe: isolated LOCALAPPDATA or in-process load of crafted BCS_SaveGame GVAS with SaveDataVersion in {-1,0,3,4,7,14,19,20} through 0x144e0e300/0x144e13420, then observe subsystem fields and whether a subsequent save restamps 19.",
        "SaveGameData 0x144e0d150 continuation past 0x144e0d290 (separate branch creating NewObject) and listener 0x144e0e6a0 internals were not fully mapped in this slice.",
        "BCS_SystemSaveGame writer (capture value 3) and BCS_GameUserSettings INI serialization are separate classes and out of agent-22 scope; do not generalize the BCS_SaveGame=19 result to them without direct writer evidence.",
        "BCS_SaveGame CDO default at +0x28 was not read; irrelevant to populated subsystem writes (always stamped 19), but relevant to any raw NewObject + generic SaveGameToSlot path.",
        "Reflection count 48 non-template descriptors vs p73/p12 usmap 46 properties not reconciled.",
        "ChallengeData ending-selection gate 0x144e0c3a0 field [manager+0x248] is only described by data flow; semantic name is a hypothesis.",
        "Windows active path and migration helper are exe-confirmed; PS4 save root is host policy (console-PENDING).",
    ]


def main() -> int:
    ap = argparse.ArgumentParser(description="p45 agent-22 exe-anchored save orchestration probe")
    ap.add_argument("--exe", default=str(DEFAULT_EXE), help="path to shipping exe")
    ap.add_argument("--json", action="store_true", help="print evidence JSON to stdout")
    ap.add_argument("--write", action="store_true", help="write analysis/rev/p45_agent22_save_orchestration.json")
    ap.add_argument("--check", action="store_true", help="verify pinned JSON equals regenerated JSON")
    args = ap.parse_args()
    exe = Path(args.exe)
    if not exe.is_file():
        print(f"ERROR: exe not found: {exe}", file=sys.stderr)
        return 2
    img = PEImage(exe)
    sha = hashlib.sha256(img.data).hexdigest()
    if len(img.data) != EXE_SIZE or sha != EXE_SHA256 or img.image_base != IMAGE_BASE:
        print(f"ERROR: exe is not the pinned shipping build: size={len(img.data)} sha256={sha} base={img.image_base:#x}", file=sys.stderr)
        return 3
    ev = build_evidence(img)
    text = json.dumps(ev, indent=2, ensure_ascii=True) + "\n"
    if args.json:
        sys.stdout.write(text)
        return 0
    if args.write:
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUT_PATH.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {OUT_PATH} ({len(text)} bytes)")
        return 0
    if args.check:
        if not OUT_PATH.is_file():
            print(f"ERROR: missing {OUT_PATH}", file=sys.stderr)
            return 1
        current = OUT_PATH.read_text(encoding="utf-8")
        if current != text:
            print(f"ERROR: {OUT_PATH} is stale/different; run --write", file=sys.stderr)
            return 1
        print(f"PASS check: {OUT_PATH.name} matches regenerated evidence ({len(text)} bytes)")
        return 0
    v = ev["verification"]
    print(f"PASS p45 agent-22 probe: {EXE_NAME}")
    print(f"  sha256={sha} size={len(img.data)} base={img.image_base:#x}")
    print(f"  anchors={v['anchors_checked']} strings={v['strings_checked']} descriptors={ev['property_layout']['descriptor_count']} (top={ev['property_layout']['top_level_count']}, template={ev['property_layout']['template_descriptor_count']})")
    print(f"  SaveDataVersion @ +0x28; writer stamps={len(ev['version_model']['writer_stamps'])} all value=19; gates={len(ev['version_model']['gates'])}; upper_bound_refusal={ev['version_model']['upper_bound_refusal_found']}")
    print(f"  policy rows={len(ev['version_model']['policy_matrix'])} checks={len(v['policy_matrix_checks'])} all_pass=True")
    print(f"  evidence json would be {len(text)} bytes -> {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

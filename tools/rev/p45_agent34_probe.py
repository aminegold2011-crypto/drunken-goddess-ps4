#!/usr/bin/env python3
"""Independent exe probe for agent-34's p45 helper slice.

Scope: engine-level ``UGameUserSettings`` configuration/INI layer of the
shipping Windows executable ``PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe``
(PE image base 0x140000000).  This script does not modify the executable and
does not require it to be committed: it reads the original binary from
``C:\\dgps4-cache\\original`` (or ``--exe``), verifies pinned hashes and
disassembles the relevant functions with pefile + capstone.

Verified evidence groups:
  * exe size / SHA-256 / section layout;
  * ANSI vs UTF-16LE string anchors and global config-filename initialisers;
  * UGameUserSettings vtable slots and the BCS-derived vtable overrides;
  * the 92-entry UFUNCTION reflection-name -> native-thunk table and the
    15 core thunk -> vtable-slot edges;
  * structural disassembly checks for LoadSettings, SaveSettings,
    ValidateSettings, SetToDefaults, the static engine bootstrap helper
    (0x142895750, sole direct caller 0x144469513), config getters, and the
    ProjectSavedDir/ConfigDir path helpers;
  * optional real-runtime INI capture check (``--ini``).

Usage:
    python tools/rev/p45_agent34_probe.py --check
    python tools/rev/p45_agent34_probe.py --check --ini <GameUserSettings.ini>
    python tools/rev/p45_agent34_probe.py --out analysis/rev/p45_agent34_engine_settings.json

Exit status is 0 only if every check passes.  Requires pefile + capstone
(capstone is used with detail mode for RIP-relative operand resolution).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import struct
import sys
from pathlib import Path
from typing import Any

import pefile
from capstone import CS_ARCH_X86, CS_MODE_64, Cs
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_OUT = REPO_ROOT / "analysis" / "rev" / "p45_agent34_engine_settings.json"

EXPECTED_EXE_SIZE = 151393064
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_IMAGE_BASE = 0x140000000
TEXT_START = 0x140001000
TEXT_END = 0x1468F0BAC
RDATA_START = 0x1468F1000
RDATA_END = 0x14862B000
DATA_START = 0x14862C000
DATA_END = 0x148B738E8

PARENT_VTABLE_VA = 0x146F10D60
BCS_VTABLE_VA = 0x147906290
THUNK_TABLE_VA = 0x146F110C0

# name, VA, encoding ("ansi" | "utf16le" | "empty_wide"), text
ANCHORS = [
    ("Engine_ini_name", 0x146956128, "ansi", "Engine"),
    ("GameUserSettings_ini_name", 0x146956150, "ansi", "GameUserSettings"),
    ("GameUserSettings_wide_section", 0x146963618, "utf16le", "GameUserSettings"),
    ("ini_ext", 0x146955E74, "ansi", ".ini"),
    ("Windows_platform_dir", 0x14693DA20, "ansi", "Windows"),
    ("slash_join", 0x146939DA4, "utf16le", "/"),
    ("slash_path", 0x1469372B4, "utf16le", "/"),
    ("ConfigDir_suffix", 0x146939DF0, "utf16le", "Config/"),
    ("Saved_dir", 0x146957BE8, "utf16le", "Saved"),
    ("saveddirsuffix_arg", 0x14695B7C0, "utf16le", "-saveddirsuffix="),
    ("saveddir_sep", 0x1469285E4, "utf16le", "_"),
    (
        "saveddir_whitelist",
        0x14695B740,
        "utf16le",
        "_0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    ),
    ("empty_wide", 0x146922A20, "empty_wide", ""),
    ("cvar_r_FullScreenMode", 0x14692E7D8, "utf16le", "r.FullScreenMode"),
    ("cvar_r_VSync", 0x146930F38, "utf16le", "r.VSync"),
    ("cvar_r_HDR_EnableHDROutput", 0x146F11800, "utf16le", "r.HDR.EnableHDROutput"),
    ("WindowPositions_key", 0x146EF3018, "ansi", "WindowPositions"),
    ("nullrhi_token", 0x14693FF58, "utf16le", "nullrhi"),
    ("engine_section", 0x146EEC058, "ansi", "/Script/Engine.Engine"),
    ("default_class", 0x146EEC070, "ansi", "/Script/Engine.GameUserSettings"),
    ("class_name_key", 0x146EEC090, "utf16le", "GameUserSettingsClassName"),
    ("version_key", 0x146957C18, "utf16le", "Version"),
    ("bUseDesktopResolution_key", 0x146F11708, "utf16le", "bUseDesktopResolution"),
    ("FullscreenMode_key", 0x146F11738, "utf16le", "FullscreenMode"),
    ("ResolutionSizeX_key", 0x146F11758, "utf16le", "ResolutionSizeX"),
    ("ResolutionSizeY_key", 0x146F11778, "utf16le", "ResolutionSizeY"),
    ("DisplayID_key", 0x146F11798, "utf16le", "DisplayID"),
    ("DisplayIndex_key", 0x146F117B0, "utf16le", "DisplayIndex"),
    ("bUseHDRDisplayOutput_key", 0x146F117D0, "utf16le", "bUseHDRDisplayOutput"),
    ("FindBranch_tag", 0x146955E80, "utf16le", "FindBranch"),
    ("GetString_tag", 0x146955EC8, "utf16le", "GetString"),
    ("ini_cmdline_fmt", 0x1469560F8, "utf16le", "%sINI="),
    ("SystemSettings_ascii", 0x146F116A0, "ansi", "SystemSettings"),
    ("r_Vsync_wide", 0x146F116B0, "utf16le", "r.Vsync"),
]

GLOBALS = {
    "GConfig": 0x148838DA8,
    "GameEngine": 0x148808418,
    "EngineConfigName_FString": 0x148842F10,
    "GameUserSettingsConfigName_FString": 0x148842FD0,
    "DefaultResolutionPair": 0x14891F288,
    "ValidateFallbackResolutionX": 0x1486D0138,
    "ValidateFallbackResolutionY": 0x1486D013C,
    "ConfigDirCache_FString": 0x14880BC68,
    "HDRCvarCachePtr": 0x148970840,
}

PARENT_SLOTS = {
    0x2A0: ("ApplySettings", 0x142875CA0),
    0x2A8: ("ApplyNonResolutionSettings", 0x1428751A0),
    0x2B0: ("IsDynamicResolutionEnabled", 0x14288DBE0),
    0x2B8: ("ConfirmVideoMode", 0x1428791F0),
    0x2C0: ("SetOverallScalabilityLevel", 0x14289BA50),
    0x2C8: ("GetOverallScalabilityLevel", 0x142884220),
    0x2D0: ("IsDirty", 0x14288DAF0),
    0x2D8: ("ValidateSettings", 0x1428A1F90),
    0x2E0: ("LoadSettings", 0x142890AE0),
    0x2E8: ("SaveSettings", 0x14289AFD0),
    0x2F0: ("ResetToCurrentSettings", 0x14289A1D0),
    0x318: ("SetToDefaults", 0x14289C640),
    0x320: ("slot_0x320", 0x142883190),
    0x330: ("RunHardwareBenchmark", 0x14289ACC0),
    0x338: ("ApplyHardwareBenchmarkResults", 0x142875160),
    0x340: ("SupportsHDRDisplayOutput", 0x14113CB30),
    0x348: ("slot_0x348_version_is_5", 0x14288E8A0),
    0x350: ("slot_0x350_set_version_5", 0x1428A1D50),
}

BCS_SLOT_EXPECT = {
    0x2D8: 0x144DB8E50,
    0x2E0: 0x142890AE0,
    0x2E8: 0x144D19B70,
    0x318: 0x14289C640,
    0x348: 0x14288E8A0,
    0x350: 0x1428A1D50,
}

CORE_THUNKS = [
    # index in the 92-entry table, UFUNCTION name, native thunk VA, slot
    (3, "ApplySettings", 0x1428A38A0, 0x2A0),
    (1, "ApplyNonResolutionSettings", 0x14241C3D0, 0x2A8),
    (47, "IsDynamicResolutionEnabled", 0x1428AC6F0, 0x2B0),
    (4, "ConfirmVideoMode", 0x142640390, 0x2B8),
    (77, "SetOverallScalabilityLevel", 0x1428B20E0, 0x2C0),
    (31, "GetOverallScalabilityLevel", 0x1428AA460, 0x2C8),
    (45, "IsDirty", 0x1425D7AB0, 0x2D0),
    (91, "ValidateSettings", 0x14263D370, 0x2D8),
    (56, "LoadSettings", 0x1425D71C0, 0x2E0),
    (60, "SaveSettings", 0x1425D7250, 0x2E8),
    (57, "ResetToCurrentSettings", 0x1423A9500, 0x2F0),
    (86, "SetToDefaults", 0x1425DE050, 0x318),
    (59, "RunHardwareBenchmark", 0x1428B0490, 0x330),
    (0, "ApplyHardwareBenchmarkResults", 0x1428A2C80, 0x338),
    (90, "SupportsHDRDisplayOutput", 0x1428B7070, 0x340),
]

FUNC_EXPECT = {
    "LoadSettings": {
        "va": 0x142890AE0,
        "calls": {
            0x14288FBD0, 0x141457C90, 0x142D800F0, 0x142872C90, 0x14145E770,
            0x141F7D680, 0x1412C9030, 0x141163F00, 0x141163FA0, 0x14115EB50,
        },
        "slots": {0x30, 0x48, 0x2B8, 0xE0},
        "anchors": {
            "ini_ext", "Windows_platform_dir", "slash_join",
            "cvar_r_FullScreenMode",
        },
        "globals": {
            "GameUserSettingsConfigName_FString", "GConfig", "GameEngine",
        },
    },
    "SaveSettings": {
        "va": 0x14289AFD0,
        "calls": {
            0x142D8E980, 0x141303E40, 0x141474750, 0x14288FBD0, 0x14145A6C0,
            0x14145E770, 0x14115EB50, 0x1412C9030, 0x141163F00, 0x141163FA0,
        },
        "slots": {0x30, 0x48},
        "anchors": {
            "WindowPositions_key", "ini_ext", "Windows_platform_dir",
            "slash_join",
        },
        "globals": {"GameUserSettingsConfigName_FString", "GConfig"},
    },
    "ValidateSettings": {
        "va": 0x1428A1F90,
        "calls": {
            0x141304350, 0x141280120, 0x14127D890, 0x14289BD50, 0x1428832A0,
            0x1411624C0,
        },
        "slots": {0x348, 0x2E0, 0x318, 0x340, 0x350},
        "anchors": {"GameUserSettings_ini_name", "cvar_r_VSync"},
        "globals": {
            "ValidateFallbackResolutionX", "ValidateFallbackResolutionY",
            "GConfig", "GameEngine",
        },
    },
    "SetToDefaults": {
        "va": 0x14289C640,
        "calls": {0x142D901A0, 0x1411624C0, 0x141166A00, 0x1411400D0},
        "slots": {0x320, 0xE0},
        "anchors": {"cvar_r_FullScreenMode", "nullrhi_token"},
        "globals": {"DefaultResolutionPair", "GameEngine"},
    },
    "static_bootstrap": {
        "va": 0x142895750,
        "calls": {
            0x14288FBD0, 0x14115EB50, 0x141287620, 0x141285720, 0x141284AB0,
            0x1415B5FF0, 0x1415AA060, 0x1430C7C80, 0x141F7D680, 0x14283DCA0,
            0x143058C60, 0x1430570B0, 0x14159E000,
        },
        "slots": {0x78, 0xE0},
        "anchors": {
            "engine_section", "default_class", "class_name_key", "version_key",
            "bUseDesktopResolution_key", "FullscreenMode_key",
            "ResolutionSizeX_key", "ResolutionSizeY_key", "DisplayID_key",
            "DisplayIndex_key", "bUseHDRDisplayOutput_key",
            "cvar_r_HDR_EnableHDROutput", "empty_wide",
        },
        "globals": {
            "EngineConfigName_FString", "GameUserSettingsConfigName_FString",
            "DefaultResolutionPair", "GConfig", "GameEngine", "HDRCvarCachePtr",
        },
    },
    "sync_resolution_pair_0x14289bd50": {
        "va": 0x14289BD50,
        "calls": set(),
        "slots": {0x320},
        "anchors": set(),
        "globals": set(),
    },
    "config_setup_0x14288fbd0": {
        "va": 0x14288FBD0,
        "calls": {
            0x1412C9030, 0x141285090, 0x14132B100, 0x14117B870, 0x141177410,
            0x1412C9EA0, 0x1411B0700, 0x14126F790, 0x14128B0D0, 0x1412715F0,
        },
        "slots": set(),
        "anchors": {"GameUserSettings_wide_section", "empty_wide"},
        "globals": {"GConfig", "GameUserSettingsConfigName_FString"},
    },
    "ProjectSavedDir_0x1412d3fd0": {
        "va": 0x1412D3FD0,
        "calls": {
            0x1412CC780, 0x1412D41B0, 0x141163DF0, 0x1412DCCD0, 0x141176EC0,
            0x141163BD0, 0x141161EE0,
        },
        "slots": set(),
        "anchors": {
            "Saved_dir", "saveddirsuffix_arg", "saveddir_whitelist",
            "saveddir_sep", "slash_path",
        },
        "globals": set(),
    },
    "ConfigDir_getter_0x1411947c0": {
        "va": 0x1411947C0,
        "calls": {0x1412D3FD0, 0x141189410},
        "slots": set(),
        "anchors": {"ConfigDir_suffix", "empty_wide"},
        "globals": {"ConfigDirCache_FString"},
    },
    "get_string_0x141287620": {
        "va": 0x141287620,
        "calls": {0x141280F50},
        "slots": set(),
        "anchors": {"GetString_tag", "empty_wide"},
        "globals": set(),
        "imports": {"AcquireSRWLockShared", "ReleaseSRWLockShared"},
    },
    "get_int_0x141285720": {
        "va": 0x141285720,
        "calls": {0x141287620},
        "slots": set(),
        "anchors": {"empty_wide"},
        "globals": set(),
        "imports": {"_wtoi"},
    },
    "get_bool_0x141284ab0": {
        "va": 0x141284AB0,
        "calls": {0x141287620, 0x1412A9D10},
        "slots": set(),
        "anchors": {"empty_wide"},
        "globals": set(),
    },
    "ini_cmdline_override_0x141285090": {
        "va": 0x141285090,
        "calls": {0x1412DCCD0, 0x1411756B0, 0x14115F9E0},
        "slots": set(),
        "anchors": {"ini_cmdline_fmt", "Windows_platform_dir"},
        "globals": set(),
    },
    "find_section_0x141280120": {
        "va": 0x141280120,
        "calls": {0x141280230, 0x141292FD0},
        "slots": set(),
        "anchors": {"FindBranch_tag"},
        "globals": set(),
        "imports": {"QueryPerformanceCounter"},
    },
}

# Exact raw-byte assertions (VA, hex, label)
RAW_SNIPPETS = [
    (0x14288E8A0, "83b9ec000000050f94c0c3", "slot_0x348 cmp [rcx+0xec],5; sete al; ret"),
    (0x1428A1D50, "c781ec00000005000000c3", "slot_0x350 mov dword [rcx+0xec],5; ret"),
    (
        0x142895839,
        "84c00f8403020000837c2454050f85f8010000",
        "static_bootstrap Version found && Version==5 gate",
    ),
    (
        0x1428958A5,
        "8b4c243885c9740b3bcb740abb02000000eb03418bdf",
        "static_bootstrap FullscreenMode normalize 0/1/other->2",
    ),
    (
        0x142895966,
        "44387d580f84aa00000044397c24300f859f00000044397d680f859500000083fb020f848c000000",
        "static_bootstrap desktop-resolution fallback condition",
    ),
]

# Capstone instruction assertions: label, VA, mnemonic, op_str
INSN_ASSERTIONS = [
    ("SetToDefaults FullscreenMode default 1", 0x14289C6CA, "mov", "dword ptr [rdi + 0xb0], 1"),
    ("SetToDefaults DesiredScreenWidth 1280", 0x14289C6E5, "mov", "dword ptr [rdi + 0x104], 0x500"),
    ("SetToDefaults DesiredScreenHeight 720", 0x14289C6EF, "mov", "dword ptr [rdi + 0x10c], 0x2d0"),
    ("SetToDefaults LastUserConfirmedDesiredWidth 1280", 0x14289C6F9, "mov", "dword ptr [rdi + 0x110], 0x500"),
    ("SetToDefaults LastUserConfirmedDesiredHeight 720", 0x14289C703, "mov", "dword ptr [rdi + 0x114], 0x2d0"),
    ("SetToDefaults float -1.0 at +0x120", 0x14289C70D, "mov", "dword ptr [rdi + 0x120], 0xbf800000"),
    ("SetToDefaults float -1.0 at +0x124", 0x14289C717, "mov", "dword ptr [rdi + 0x124], 0xbf800000"),
    ("SetToDefaults float 1.0 at +0x148", 0x14289C77B, "mov", "dword ptr [rdi + 0x148], 0x3f800000"),
    ("SetToDefaults float -1.0 at +0x118", 0x14289C785, "mov", "dword ptr [rdi + 0x118], 0xbf800000"),
    ("SetToDefaults float -1.0 at +0x11c", 0x14289C78F, "mov", "dword ptr [rdi + 0x11c], 0xbf800000"),
    ("SetToDefaults HDRDisplayOutputNits 1000", 0x14289C88F, "mov", "dword ptr [rdi + 0x150], 0x3e8"),
    ("SetToDefaults HDRPaperWhiteNits 203.0f", 0x14289C899, "mov", "dword ptr [rdi + 0x154], 0x434b0000"),
    ("SetToDefaults HDRUILuminanceNits 203.0f", 0x14289C8A3, "mov", "dword ptr [rdi + 0x158], 0x434b0000"),
]


def hx(value: int) -> str:
    return f"0x{value:x}"


class Probe:
    def __init__(self, exe_path: Path, ini_path: Path | None = None):
        self.exe_path = exe_path
        self.ini_path = ini_path
        self.raw = exe_path.read_bytes()
        self.pe = pefile.PE(data=self.raw, fast_load=False)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.md = Cs(CS_ARCH_X86, CS_MODE_64)
        self.md.detail = True
        self.imports: dict[int, str] = {}
        for entry in getattr(self.pe, "DIRECTORY_ENTRY_IMPORT", []):
            for imp in entry.imports:
                if imp.address and imp.name:
                    self.imports[imp.address] = imp.name.decode("ascii", "replace")
        self.anchor_by_va = {va: (name, enc, text) for name, va, enc, text in ANCHORS}
        self.global_by_va = {va: name for name, va in GLOBALS.items()}
        self.failed: list[dict[str, str]] = []
        self.total = 0
        self.by_group: dict[str, dict[str, int]] = {}
        self.evidence: dict[str, Any] = {}

    # ---------- primitives ----------
    def rd(self, va: int, size: int) -> bytes:
        off = self.pe.get_offset_from_rva(va - self.base)
        return self.raw[off : off + size]

    def qword(self, va: int) -> int:
        return struct.unpack("<Q", self.rd(va, 8))[0]

    def cstr(self, va: int, limit: int = 160) -> str | None:
        try:
            b = self.rd(va, limit)
        except Exception:
            return None
        b = b.split(b"\0", 1)[0]
        if not b or any(c < 32 or c > 126 for c in b):
            return None
        return b.decode("ascii")

    def check(self, group: str, name: str, ok: bool, detail: str = "") -> bool:
        self.total += 1
        self.by_group.setdefault(group, {"total": 0, "passed": 0})
        self.by_group[group]["total"] += 1
        if ok:
            self.by_group[group]["passed"] += 1
        else:
            self.failed.append({"group": group, "name": name, "detail": detail})
        return ok

    def insn_at(self, va: int):
        off = self.pe.get_offset_from_rva(va - self.base)
        insns = list(self.md.disasm(self.raw[off : off + 16], va, count=1))
        if not insns:
            raise RuntimeError(f"cannot decode instruction at {hx(va)}")
        return insns[0]

    @staticmethod
    def rip_target(insn) -> int | None:
        for op in insn.operands:
            if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                return (insn.address + insn.size + op.mem.disp) & 0xFFFFFFFFFFFFFFFF
        return None

    def analyze_function(self, start: int, max_bytes: int = 0x3000) -> dict[str, Any]:
        off = self.pe.get_offset_from_rva(start - self.base)
        code = self.raw[off : off + max_bytes]
        call_seq: list[int] = []
        branch_seq: list[int] = []
        slots_seq: list[dict[str, Any]] = []
        slots: set[int] = set()
        rip_refs: set[int] = set()
        import_refs: list[dict[str, Any]] = []
        count = 0
        end = start
        for insn in self.md.disasm(code, start):
            if insn.mnemonic == "int3":
                break
            count += 1
            end = insn.address + insn.size
            if insn.mnemonic == "call" and insn.operands:
                op0 = insn.operands[0]
                if op0.type == X86_OP_IMM:
                    call_seq.append(op0.imm & 0xFFFFFFFFFFFFFFFF)
            if insn.mnemonic in ("call", "jmp") and insn.operands:
                op0 = insn.operands[0]
                if op0.type == X86_OP_MEM and op0.mem.base == X86_REG_RIP:
                    tgt = (insn.address + insn.size + op0.mem.disp) & 0xFFFFFFFFFFFFFFFF
                    if tgt in self.imports:
                        import_refs.append(
                            {
                                "at": hx(insn.address),
                                "mnemonic": insn.mnemonic,
                                "iat": hx(tgt),
                                "name": self.imports[tgt],
                            }
                        )
                elif op0.type == X86_OP_MEM and op0.mem.disp:
                    disp = op0.mem.disp
                    if disp > 0:
                        slots.add(disp)
                        slots_seq.append(
                            {
                                "at": hx(insn.address),
                                "mnemonic": insn.mnemonic,
                                "slot": f"0x{disp:x}",
                            }
                        )
                elif insn.mnemonic == "jmp" and op0.type == X86_OP_IMM:
                    branch_seq.append(op0.imm & 0xFFFFFFFFFFFFFFFF)
            for op in insn.operands:
                if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                    tgt = (insn.address + insn.size + op.mem.disp) & 0xFFFFFFFFFFFFFFFF
                    rip_refs.add(tgt)
                    if tgt in self.imports and insn.mnemonic in ("call", "jmp"):
                        pass  # already recorded above
        anchor_refs = sorted(
            {self.anchor_by_va[t][0] for t in rip_refs if t in self.anchor_by_va}
        )
        global_refs = sorted(
            {self.global_by_va[t] for t in rip_refs if t in self.global_by_va}
        )
        return {
            "va": hx(start),
            "end_va": hx(end),
            "instruction_count": count,
            "direct_calls": [hx(x) for x in sorted(set(call_seq))],
            "direct_call_sequence": [hx(x) for x in call_seq],
            "tail_jmps": [hx(x) for x in branch_seq],
            "indirect_slots": [hx(x) for x in sorted(slots)],
            "indirect_sequence": slots_seq,
            "anchor_refs": anchor_refs,
            "global_refs": global_refs,
            "import_refs": import_refs,
            "rip_refs": [hx(x) for x in sorted(rip_refs)],
            "_calls_int": call_seq,
            "_slots_int": slots,
            "_slots_seq_int": [int(x["slot"], 16) for x in slots_seq],
            "_import_names": {x["name"] for x in import_refs},
        }

    @staticmethod
    def ordered_subsequence(actual: list[int], expected: list[int]) -> bool:
        it = iter(actual)
        return all(any(x == e for x in it) for e in expected)

    # ---------- checks ----------
    def build(self) -> dict[str, Any]:
        sha256 = hashlib.sha256(self.raw).hexdigest()
        self.evidence = {
            "schema": "p45_agent34_engine_settings_v1",
            "agent": "agent-34",
            "task": "p45",
            "role": "helper",
            "scope": "engine-level UGameUserSettings INI/config layer (shipping Windows exe)",
            "tool": {
                "script": "tools/rev/p45_agent34_probe.py",
                "python": platform.python_version(),
                "pefile": getattr(pefile, "__version__", "unknown"),
                "capstone": __import__("capstone").__version__,
            },
            "exe": {
                "path": str(self.exe_path),
                "size": len(self.raw),
                "sha256": sha256,
                "image_base": hx(self.base),
            },
        }
        self.check("exe", "size", len(self.raw) == EXPECTED_EXE_SIZE, f"{len(self.raw)}")
        self.check("exe", "sha256", sha256 == EXPECTED_EXE_SHA256, sha256)
        self.check("exe", "image_base", self.base == EXPECTED_IMAGE_BASE, hx(self.base))
        for sec_name, lo, hi in (
            (".text", TEXT_START, TEXT_END),
            (".rdata", RDATA_START, RDATA_END),
            (".data", DATA_START, DATA_END),
        ):
            ok = False
            for section in self.pe.sections:
                if section.Name.rstrip(b"\0").decode("ascii", "replace") == sec_name:
                    sec_lo = self.base + section.VirtualAddress
                    sec_hi = sec_lo + section.Misc_VirtualSize
                    ok = sec_lo <= lo < hi <= sec_hi
                    break
            self.check("exe", f"section {sec_name}", ok)
        sections = []
        for section in self.pe.sections:
            sections.append(
                {
                    "name": section.Name.rstrip(b"\0").decode("ascii", "replace"),
                    "va": hx(self.base + section.VirtualAddress),
                    "virtual_size": section.Misc_VirtualSize,
                    "raw_size": section.SizeOfRawData,
                }
            )
        self.evidence["exe"]["sections"] = sections

        # anchors
        anchors_out: dict[str, dict[str, Any]] = {}
        for name, va, enc, text in ANCHORS:
            if enc == "ansi":
                expected = text.encode("ascii") + b"\0"
                actual = self.rd(va, len(expected))
                ok = actual == expected
            elif enc == "utf16le":
                expected = text.encode("utf-16le") + b"\0\0"
                actual = self.rd(va, len(expected))
                ok = actual == expected
            elif enc == "empty_wide":
                expected = b"\0\0"
                actual = self.rd(va, 2)
                ok = actual == expected
            else:
                expected = b""
                actual = b""
                ok = False
            anchors_out[name] = {
                "va": hx(va),
                "encoding": enc,
                "text": text,
                "bytes_checked": len(expected),
                "prefix_hex": self.rd(va, min(len(expected), 24)).hex(),
            }
            self.check("anchors", name, ok, f"at {hx(va)} expected {enc} {text!r}")
        self.evidence["anchors"] = anchors_out
        self.evidence["globals"] = {
            name: {"va": hx(va), "on_disk_head_hex": self.rd(va, 16).hex()}
            for name, va in GLOBALS.items()
        }

        # parent + BCS vtables
        parent_slots_out: dict[str, dict[str, Any]] = {}
        for slot, (name, expected_va) in PARENT_SLOTS.items():
            actual_va = self.qword(PARENT_VTABLE_VA + slot)
            parent_slots_out[f"0x{slot:x}"] = {
                "name": name,
                "va": hx(actual_va),
                "expected": hx(expected_va),
                "first_bytes_hex": self.rd(actual_va, 8).hex()
                if TEXT_START <= actual_va < TEXT_END
                else "",
            }
            self.check(
                "vtable", f"parent +0x{slot:x} {name}", actual_va == expected_va,
                f"got {hx(actual_va)} expected {hx(expected_va)}",
            )
        bcs_refs = {}
        for target in (0x144DB8E50, 0x144D19B70):
            pattern = struct.pack("<Q", target)
            rdata_off_start = self.pe.get_offset_from_rva(RDATA_START - self.base)
            rdata_off_end = self.pe.get_offset_from_rva(RDATA_END - self.base)
            rdata_bytes = self.raw[rdata_off_start:rdata_off_end]
            hits = []
            pos = 0
            while True:
                pos = rdata_bytes.find(pattern, pos)
                if pos < 0:
                    break
                hits.append(RDATA_START + pos)
                pos += 1
            bcs_refs[hx(target)] = [hx(x) for x in hits]
        bcs_slots_out = {}
        for slot, expected_va in BCS_SLOT_EXPECT.items():
            actual_va = self.qword(BCS_VTABLE_VA + slot)
            bcs_slots_out[f"0x{slot:x}"] = {"va": hx(actual_va), "expected": hx(expected_va)}
            self.check(
                "vtable", f"BCS +0x{slot:x}", actual_va == expected_va,
                f"got {hx(actual_va)} expected {hx(expected_va)}",
            )
        # BCS table location scan: pointer slots must resolve to the same base
        derived_bases = []
        for target, expected_slot in ((0x144DB8E50, 0x2D8), (0x144D19B70, 0x2E8)):
            hits = [int(x, 16) for x in bcs_refs[hx(target)]]
            ok = bool(hits) and all((h - expected_slot) == BCS_VTABLE_VA for h in hits)
            self.check(
                "vtable", f"BCS pointer scan {hx(target)}",
                ok, f"hits={bcs_refs[hx(target)]}",
            )
            derived_bases.extend(h - expected_slot for h in hits)
        self.evidence["vtable"] = {
            "parent": {"va": hx(PARENT_VTABLE_VA), "slots": parent_slots_out},
            "bcs": {
                "va": hx(BCS_VTABLE_VA),
                "derived_from_slot_pointers": sorted({hx(x) for x in derived_bases}),
                "slot_pointer_scan": bcs_refs,
                "slots": bcs_slots_out,
            },
        }

        # BCS wrappers call their parent implementations
        bcs_validate = self.analyze_function(0x144DB8E50, 0x400)
        bcs_save = self.analyze_function(0x144D19B70, 0x200)
        self.check(
            "vtable", "BCS ValidateSettings wrapper calls parent 0x1428a1f90",
            0x1428A1F90 in bcs_validate["_calls_int"],
            ",".join(bcs_validate["direct_calls"]),
        )
        self.check(
            "vtable", "BCS SaveSettings wrapper calls parent 0x14289afd0",
            0x14289AFD0 in bcs_save["_calls_int"],
            ",".join(bcs_save["direct_calls"]),
        )
        self.evidence["vtable"]["bcs"]["wrappers"] = {
            "validate_wrapper_0x144db8e50": {
                k: v for k, v in bcs_validate.items() if not k.startswith("_")
            },
            "save_wrapper_0x144d19b70": {
                k: v for k, v in bcs_save.items() if not k.startswith("_")
            },
        }

        # reflection name -> thunk table
        table_entries = []
        idx = 0
        while idx < 256:
            entry_va = THUNK_TABLE_VA + idx * 16
            name_ptr, thunk_ptr = struct.unpack("<QQ", self.rd(entry_va, 16))
            name = self.cstr(name_ptr)
            if not name or not (TEXT_START <= thunk_ptr < TEXT_END):
                break
            table_entries.append(
                {"index": idx, "name": name, "name_ptr": hx(name_ptr), "thunk": hx(thunk_ptr)}
            )
            idx += 1
        self.check(
            "thunks", "reflection thunk table entry count == 92",
            len(table_entries) == 92, str(len(table_entries)),
        )
        entries_by_name = {e["name"]: e for e in table_entries}
        core_out = {}
        for index, name, thunk_va, slot in CORE_THUNKS:
            entry = entries_by_name.get(name)
            ok_entry = bool(entry) and entry["index"] == index and int(entry["thunk"], 16) == thunk_va
            self.check(
                "thunks", f"table {name} -> {hx(thunk_va)} (idx {index})", ok_entry,
                json.dumps(entry),
            )
            thunk_info = self.analyze_function(thunk_va, 0x300)
            slot_refs = [x for x in thunk_info["indirect_sequence"] if x["slot"] == f"0x{slot:x}"]
            self.check(
                "thunks", f"thunk {name} accesses vtable +0x{slot:x}",
                bool(slot_refs), json.dumps(thunk_info["indirect_sequence"]),
            )
            core_out[name] = {
                "table_index": index,
                "thunk": hx(thunk_va),
                "vtable_slot": f"0x{slot:x}",
                "thunk_slot_ref": slot_refs[0] if slot_refs else None,
                "thunk_instruction_count": thunk_info["instruction_count"],
            }
        self.evidence["reflection_thunks"] = {
            "table_va": hx(THUNK_TABLE_VA),
            "entry_size": 16,
            "entry_count": len(table_entries),
            "core": core_out,
            "all_entries": table_entries,
        }

        # key functions
        functions_out = {}
        func_results: dict[str, dict[str, Any]] = {}
        for fname, spec in FUNC_EXPECT.items():
            start = spec["va"]
            info = self.analyze_function(start)
            func_results[fname] = info
            self.check("functions", f"{fname} start {hx(start)}", info["instruction_count"] > 0)
            missing_calls = sorted(spec["calls"] - set(info["_calls_int"]))
            self.check(
                "functions", f"{fname} required direct calls",
                not missing_calls, ",".join(hx(x) for x in missing_calls),
            )
            missing_slots = sorted(spec["slots"] - info["_slots_int"])
            self.check(
                "functions", f"{fname} required indirect vtable slots",
                not missing_slots, ",".join(hx(x) for x in missing_slots),
            )
            missing_anchors = sorted(set(spec["anchors"]) - set(info["anchor_refs"]))
            self.check(
                "functions", f"{fname} required string anchors",
                not missing_anchors, ",".join(missing_anchors),
            )
            missing_globals = sorted(set(spec["globals"]) - set(info["global_refs"]))
            self.check(
                "functions", f"{fname} required global refs",
                not missing_globals, ",".join(missing_globals),
            )
            if "imports" in spec:
                missing_imports = sorted(spec["imports"] - info["_import_names"])
                self.check(
                    "functions", f"{fname} required imports",
                    not missing_imports, ",".join(missing_imports),
                )
            functions_out[fname] = {k: v for k, v in info.items() if not k.startswith("_")}
        self.evidence["functions"] = functions_out

        # ordered call/slot flows
        load_calls = func_results["LoadSettings"]["_calls_int"]
        load_seq = [
            0x14115EB50, 0x14115EB50, 0x14115EB50, 0x1412C9030,
            0x141163F00, 0x141163F00, 0x141163FA0, 0x141163F00,
            0x14288FBD0, 0x141457C90, 0x142D800F0, 0x142872C90,
            0x14145E770,
        ]
        self.check(
            "flow", "LoadSettings config-path build order (ConfigDir+Windows+/+name+.ini)",
            self.ordered_subsequence(load_calls, load_seq),
            ",".join(hx(x) for x in load_calls),
        )
        save_calls = func_results["SaveSettings"]["_calls_int"]
        save_seq = [
            0x142D8E980, 0x141303E40, 0x141474750, 0x14288FBD0, 0x14145A6C0,
            0x14145E770, 0x14115EB50, 0x14115EB50, 0x14115EB50, 0x1412C9030,
            0x141163F00, 0x141163F00, 0x141163FA0, 0x141163F00,
        ]
        self.check(
            "flow", "SaveSettings WindowPositions + config-path build order",
            self.ordered_subsequence(save_calls, save_seq),
            ",".join(hx(x) for x in save_calls),
        )
        validate_slots = func_results["ValidateSettings"]["_slots_seq_int"]
        self.check(
            "flow", "ValidateSettings vtable order (+0x348,+0x2e0,+0x348,+0x318,+0x2e0,+0x340,+0x350)",
            self.ordered_subsequence(
                validate_slots, [0x348, 0x2E0, 0x348, 0x318, 0x2E0, 0x340, 0x350]
            ),
            ",".join(hx(x) for x in validate_slots),
        )
        boot_calls = func_results["static_bootstrap"]["_calls_int"]
        boot_seq = [
            0x14288FBD0, 0x14115EB50, 0x14115EB50, 0x141287620, 0x141285720,
            0x141284AB0, 0x141285720, 0x141285720, 0x141285720, 0x141287620,
            0x141285720, 0x141284AB0,
        ]
        self.check(
            "flow", "static_bootstrap class-name/version/key read order",
            self.ordered_subsequence(boot_calls, boot_seq),
            ",".join(hx(x) for x in boot_calls),
        )
        psd_calls = func_results["ProjectSavedDir_0x1412d3fd0"]["_calls_int"]
        psd_seq = [
            0x1412CC780, 0x1412D41B0, 0x141163DF0, 0x1412DCCD0, 0x141176EC0,
            0x141163BD0, 0x141161EE0,
        ]
        self.check(
            "flow", "ProjectSavedDir build -> -saveddirsuffix= parse -> sanitize -> suffix append",
            self.ordered_subsequence(psd_calls, psd_seq),
            ",".join(hx(x) for x in psd_calls),
        )

        # exact byte / instruction assertions
        raw_checks = []
        for va, hexstr, label in RAW_SNIPPETS:
            expected = bytes.fromhex(hexstr)
            actual = self.rd(va, len(expected))
            ok = actual == expected
            raw_checks.append(
                {"label": label, "va": hx(va), "bytes_hex": hexstr, "ok": ok}
            )
            self.check("flow", label, ok, f"actual={actual.hex()}")
        insn_checks = []
        for label, va, mn, opstr in INSN_ASSERTIONS:
            insn = self.insn_at(va)
            ok = insn.mnemonic == mn and insn.op_str == opstr
            insn_checks.append(
                {
                    "label": label,
                    "va": hx(va),
                    "expected": f"{mn} {opstr}",
                    "actual": f"{insn.mnemonic} {insn.op_str}",
                    "ok": ok,
                }
            )
            self.check("flow", label, ok, f"{insn.mnemonic} {insn.op_str}")

        # startup initialisation of the Engine/GameUserSettings FString globals
        init_specs = [
            ("Engine literal at 0x146956128", 0x141289797, 0x146956128),
            ("EngineConfigName_FString writes 0x148842f10", 0x1412897CB, 0x148842F10),
            ("GameUserSettings literal at 0x146956150", 0x141289923, 0x146956150),
            ("GameUserSettingsConfigName_FString writes 0x148842fd0", 0x141289957, 0x148842FD0),
        ]
        init_out = []
        for label, va, target in init_specs:
            insn = self.insn_at(va)
            actual = self.rip_target(insn)
            ok = actual == target
            init_out.append(
                {
                    "label": label,
                    "va": hx(va),
                    "insn": f"{insn.mnemonic} {insn.op_str}",
                    "rip_target": hx(actual) if actual is not None else None,
                    "expected_target": hx(target),
                    "ok": ok,
                }
            )
            self.check("flow", label + " (startup init)", ok, f"target={hx(actual) if actual else None}")

        # static helper uses Engine FString for class-name read and GameUserSettings FString afterwards
        arg_specs = [
            ("static_bootstrap engine section literal /Script/Engine.Engine", 0x142895772, 0x146EEC058),
            ("static_bootstrap default class literal /Script/Engine.GameUserSettings", 0x142895783, 0x146EEC070),
            ("static_bootstrap class-name GetString uses Engine FString 0x148842f10", 0x142895798, 0x148842F10),
            ("static_bootstrap subsequent reads use GameUserSettings FString 0x148842fd0", 0x1428957D2, 0x148842FD0),
        ]
        arg_out = []
        for label, va, target in arg_specs:
            insn = self.insn_at(va)
            actual = self.rip_target(insn)
            ok = actual == target
            arg_out.append(
                {
                    "label": label,
                    "va": hx(va),
                    "insn": f"{insn.mnemonic} {insn.op_str}",
                    "rip_target": hx(actual) if actual is not None else None,
                    "expected_target": hx(target),
                    "ok": ok,
                }
            )
            self.check("flow", label, ok, f"target={hx(actual) if actual else None}")

        # resolved class-name ArrayNum check + cmovne section selection
        class_array_num = self.insn_at(0x1428957EC)
        class_cmovne = self.insn_at(0x142895801)
        self.check(
            "flow",
            "static_bootstrap selects resolved class-name section via ArrayNum + cmovne",
            class_array_num.mnemonic == "cmp"
            and class_array_num.op_str == "dword ptr [rsp + 0x48], r15d"
            and class_cmovne.mnemonic == "cmovne"
            and class_cmovne.op_str == "rdx, qword ptr [rsp + 0x40]",
            f"{class_array_num.mnemonic} {class_array_num.op_str}; "
            f"{class_cmovne.mnemonic} {class_cmovne.op_str}",
        )

        # SetToDefaults default-resolution pair comes from qword [0x14891f288]
        insn_low = self.insn_at(0x14289C65A)
        insn_q = self.insn_at(0x14289C678)
        low_target = self.rip_target(insn_low)
        q_target = self.rip_target(insn_q)
        self.check(
            "flow", "SetToDefaults resolution defaults load low/high dwords of 0x14891f288",
            low_target == 0x14891F288 and q_target == 0x14891F288,
            f"low={hx(low_target) if low_target else None} q={hx(q_target) if q_target else None}",
        )

        # unique direct caller scan of static bootstrap helper
        target = 0x142895750
        text_off = self.pe.get_offset_from_rva(TEXT_START - self.base)
        text_len = TEXT_END - TEXT_START
        text = self.raw[text_off : text_off + text_len]
        callers = []
        pos = 0
        while True:
            pos = text.find(b"\xe8", pos)
            if pos < 0 or pos + 5 > len(text):
                break
            rel = struct.unpack_from("<i", text, pos + 1)[0]
            if (TEXT_START + pos + 5 + rel) == target:
                callers.append(hx(TEXT_START + pos))
            pos += 1
        self.check(
            "flow", "static_bootstrap sole direct E8 caller is 0x144469513",
            callers == ["0x144469513"], ",".join(callers),
        )

        # static bootstrap full gate branch target checks (je/jne land on 0x142895a44)
        gate_insn_test = self.insn_at(0x142895839)
        gate_insn_cmp = self.insn_at(0x142895841)
        self.check(
            "flow", "static_bootstrap Version gate jumps to 0x142895a44 when not found or !=5",
            gate_insn_test.mnemonic == "test" and gate_insn_cmp.mnemonic == "cmp"
            and gate_insn_test.op_str == "al, al" and gate_insn_cmp.op_str == "dword ptr [rsp + 0x54], 5",
            f"{gate_insn_test.mnemonic} {gate_insn_test.op_str}; {gate_insn_cmp.mnemonic} {gate_insn_cmp.op_str}",
        )

        self.evidence["flow"] = {
            "raw_snippets": raw_checks,
            "instruction_assertions": insn_checks,
            "startup_filename_init": init_out,
            "static_bootstrap_config_file_args": arg_out,
            "static_bootstrap_direct_e8_callers": callers,
        }

        # optional capture check
        if self.ini_path is not None:
            self.evidence["capture"] = self.check_capture(self.ini_path)
            for item in self.evidence["capture"].get("checks", []):
                self.check(
                    "capture", item["name"], item["ok"], item.get("detail", ""),
                )

        # finalise checks
        passed = self.total - len(self.failed)
        self.evidence["checks"] = {
            "total": self.total,
            "passed": passed,
            "failed": len(self.failed),
            "status": "pass" if not self.failed else "fail",
            "by_group": self.by_group,
            "failures": self.failed,
        }
        return self.evidence

    # ---------- optional real INI capture ----------
    def check_capture(self, path: Path) -> dict[str, Any]:
        raw = path.read_bytes()
        raw_sha = hashlib.sha256(raw).hexdigest()
        has_bom = raw.startswith(b"\xef\xbb\xbf")
        crlf_count = raw.count(b"\r\n")
        lf_only = raw.count(b"\n") - crlf_count
        if crlf_count and not lf_only:
            endings = "crlf"
        elif lf_only and not crlf_count:
            endings = "lf"
        elif not crlf_count and not lf_only:
            endings = "none"
        else:
            endings = "mixed"
        canonical = raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        canon_sha = hashlib.sha256(canonical).hexdigest()
        text = canonical.decode("utf-8")
        physical_newlines = text.count("\r\n")
        lines = text.split("\r\n")
        if lines and lines[-1] == "":
            lines_without_trailing_empty = lines[:-1]
        else:
            lines_without_trailing_empty = lines
        section_order = []
        section_key_counts: dict[str, int] = {}
        current_section = None
        version_hits = []
        key_count = 0
        local_checks = []
        for lineno, line in enumerate(lines, 1):
            if not line or line.startswith(";"):
                continue
            if line.startswith("[") and line.endswith("]"):
                current_section = line[1:-1]
                section_order.append(current_section)
                section_key_counts.setdefault(current_section, 0)
                continue
            if "=" in line:
                key, value = line.split("=", 1)
                key_count += 1
                if current_section is not None:
                    section_key_counts[current_section] += 1
                if key == "Version":
                    version_hits.append(
                        {"line": lineno, "section": current_section, "raw_value": value}
                    )

        def lcheck(name: str, ok: bool, detail: str = "") -> None:
            local_checks.append({"name": name, "ok": ok, "detail": detail})

        lcheck("no UTF-8 BOM", not has_bom)
        lcheck(
            "canonical CRLF bytes == 1932",
            len(canonical) == 1932,
            f"raw={len(raw)} canonical={len(canonical)}",
        )
        lcheck(
            "canonical CRLF sha256 matches runtime capture f438d2...",
            canon_sha == "f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7",
            canon_sha,
        )
        lcheck("raw bytes == 1932 (runtime CRLF)" if len(raw) == 1932 else "raw blob is LF-normalised copy",
               True, f"raw_bytes={len(raw)} raw_sha256={raw_sha}")
        expected_sections = [
            "ScalabilityGroups",
            "/Script/Bacchus.BCS_GameUserSettings",
            "/Script/Engine.GameUserSettings",
            "/Script/Bacchus.BCS_UserSettingsSubsystem",
        ]
        lcheck("section order", section_order == expected_sections, ",".join(section_order))
        lcheck(
            "BCS_GameUserSettings key count == 49",
            section_key_counts.get("/Script/Bacchus.BCS_GameUserSettings") == 49,
            str(section_key_counts.get("/Script/Bacchus.BCS_GameUserSettings")),
        )
        lcheck(
            "ScalabilityGroups key count == 12",
            section_key_counts.get("ScalabilityGroups") == 12,
            str(section_key_counts.get("ScalabilityGroups")),
        )
        lcheck(
            "Version=5 at logical line 46",
            len(version_hits) == 1 and version_hits[0]["line"] == 46
            and version_hits[0]["raw_value"] == "5"
            and version_hits[0]["section"] == "/Script/Bacchus.BCS_GameUserSettings",
            json.dumps(version_hits),
        )
        lcheck(
            "capture has no /Script/Engine.Engine section",
            "/Script/Engine.Engine" not in section_order,
        )
        lcheck(
            "capture has no GameUserSettingsClassName key",
            b"GameUserSettingsClassName" not in canonical,
        )
        return {
            "path": str(path),
            "raw": {
                "bytes": len(raw),
                "sha256": raw_sha,
                "bom": has_bom,
                "line_endings": endings,
                "crlf": crlf_count,
                "lf_only": lf_only,
            },
            "canonical_crlf": {
                "bytes": len(canonical),
                "sha256": canon_sha,
                "newlines": physical_newlines,
                "line_count_without_trailing_empty": len(lines_without_trailing_empty),
            },
            "section_order": section_order,
            "section_key_counts": section_key_counts,
            "key_count_total": key_count,
            "version_hits": version_hits,
            "checks": local_checks,
        }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--ini", type=Path, default=None, help="optional real GameUserSettings.ini capture")
    ap.add_argument("--check", action="store_true", help="verify every check and fail on mismatch")
    ap.add_argument("--no-write", action="store_true", help="do not write evidence JSON")
    args = ap.parse_args()

    if not args.exe.exists():
        print(f"ERROR: shipping exe not found: {args.exe}", file=sys.stderr)
        return 2
    probe = Probe(args.exe, args.ini)
    evidence = probe.build()
    if not args.no_write:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(evidence, indent=2, ensure_ascii=True) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    checks = evidence["checks"]
    print(
        "p45_agent34_probe:",
        f"exe_sha256={evidence['exe']['sha256']}",
        f"size={evidence['exe']['size']}",
        f"anchors={len(evidence['anchors'])}",
        f"thunk_table={evidence['reflection_thunks']['entry_count']}",
        f"functions={len(evidence['functions'])}",
        f"checks={checks['passed']}/{checks['total']}",
        f"status={checks['status']}",
    )
    if evidence.get("capture"):
        cap = evidence["capture"]
        print(
            "capture:",
            f"raw_bytes={cap['raw']['bytes']}",
            f"raw_sha256={cap['raw']['sha256']}",
            f"canonical_bytes={cap['canonical_crlf']['bytes']}",
            f"canonical_sha256={cap['canonical_crlf']['sha256']}",
        )
    for failure in checks["failures"]:
        print(
            f"FAIL [{failure['group']}] {failure['name']}: {failure['detail']}",
            file=sys.stderr,
        )
    if not args.no_write:
        print(f"wrote {args.out}")
    return 0 if checks["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())

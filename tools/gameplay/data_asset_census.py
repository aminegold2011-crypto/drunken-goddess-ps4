#!/usr/bin/env python3
"""Census every DataAsset / DataTable-like package under /Game/Bacchus.

Reads the shipped UE5 IoStore containers directly (no original files are
copied into the repository):

  * PUKEY_GODDESS_SHOT_TRICK-Windows.utoc/.ucas  -- packages + directory index
  * global.utoc/.ucas                            -- global name map + script objects

The main container uses Oodle for its compressed blocks.  A compatible Oodle
runtime DLL must be supplied with --oodle-dll (or DG_OODLE_DLL); no Oodle
binary is committed to this repo.  The public OodleUE release used for task
b02 was:

  https://github.com/WorkingRobot/OodleUE/releases/download/2026-06-04-1357/clang-cl-x64-release.zip
  (bin/oodle-data-shared.dll)

Optional inputs:
  * --probe-json <asset_probe.json>  cross-check classes/property names against
    task a07's CUE4Parse probe manifest and attach property name lists.
  * --typed-reps <reps.json>         embed typed property inspection produced by
    tools/ue5/data_asset_dump (CUE4Parse + .usmap generated from the shipping
    executable) into the five representative assets.

Output is a deterministic JSON manifest.  It records:

  * counts for the complete IoStore directory index under /Game/Bacchus
  * one row for every DataAsset / DataTable-like package: primary top-level
    export class resolved from the cooked ZenPackage export map + global.ucas
    ScriptObjects, the name-prefix guess, package flags and evidence
  * tier "gameplay_data" (DataAsset/DataTable-like gameplay, text and config
    assets) and tier "other_dataasset_derived" (remaining DataAsset-derived
    event-script/input/blendable/targeting assets under /Game/Bacchus)
  * excluded prefix look-alikes (DA_/DT_/Data_ names whose primary cooked class
    is not data-like) with their actual class
  * structural and readable-string inspection of five representative assets,
    plus optional typed inspection with a generated usmap
  * an extraction plan for all inventory assets
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

TOOL_NAME = "dgps4-data-asset-census"
TOOL_VERSION = "1.1.0"
SCHEMA = "dgps4-gameplay-data-assets-v1"
OODLEUE_URL = (
    "https://github.com/WorkingRobot/OodleUE/releases/download/"
    "2026-06-04-1357/clang-cl-x64-release.zip"
)
A07_PROBE_SCHEMA = "dgps4.asset_probe/1"
TYPED_REPS_SCHEMA = "dgps4.data_asset_representatives/1"
NULL_REF = 0xFFFFFFFFFFFFFFFF
TOC_MAGIC = b"-==--==--==--==-"

# Tier "gameplay_data": DataAsset / DataTable-like gameplay, text and config
# assets. "class ends with DataAsset" is handled in code; these are the
# non-obvious classes found in this build.
SPECIAL_CLASS_CATEGORIES = {
    "DataTable": "data_table",
    "LocalizeTextData": "localization_data_asset",
    "BCS_AbilitySet": "custom_data_asset",
    "BCS_InputConfig": "custom_data_asset",
    "BCS_ChobiAssetTable": "table_like_asset",
    "ChooserTable": "table_like_asset",
}
# Tier "other_dataasset_derived": remaining /Game/Bacchus assets whose class is
# DataAsset-derived according to task a07's CUE4Parse mapping hierarchy
# (HasBase(class, "DataAsset")), but which are not gameplay value tables.
OTHER_DATAASSET_CLASS_CATEGORIES = {
    "CBS_ScriptAsset": "event_script_asset",
    "InputAction": "input_asset",
    "InputMappingContext": "input_asset",
    "BCS_PostProcessDarkBlendable": "postprocess_blendable_data_asset",
    "SIB_SteamInputActionMappings": "input_mapping_data_asset",
    "TargetingPreset": "targeting_data_asset",
}
CATEGORY_TIER = {
    "data_asset": "gameplay_data",
    "localization_data_asset": "gameplay_data",
    "custom_data_asset": "gameplay_data",
    "table_like_asset": "gameplay_data",
    "data_table": "gameplay_data",
    "event_script_asset": "other_dataasset_derived",
    "input_asset": "other_dataasset_derived",
    "postprocess_blendable_data_asset": "other_dataasset_derived",
    "input_mapping_data_asset": "other_dataasset_derived",
    "targeting_data_asset": "other_dataasset_derived",
}
CATEGORY_EVIDENCE = {
    "data_asset": "cooked class name ends with DataAsset (DataAsset-derived; class hierarchy cross-checked against a07 when --probe-json is supplied)",
    "localization_data_asset": "LocalizeTextData class under /Game/Bacchus/Text; DataAsset-derived in a07's mapping hierarchy",
    "custom_data_asset": "known non-DataAsset-suffixed gameplay config class (BCS_AbilitySet / BCS_InputConfig); DataAsset-derived in a07's mapping hierarchy",
    "table_like_asset": "table-like asset class (BCS_ChobiAssetTable / ChooserTable); included as a DataTable-like table asset",
    "data_table": "cooked DataTable class with DT_ prefix; rows decoded against the RowStruct mapping",
    "event_script_asset": "DataAsset-derived per a07 CUE4Parse mapping hierarchy (CBS_ScriptAsset); event-script container asset, not a gameplay value table",
    "input_asset": "DataAsset-derived per a07 CUE4Parse mapping hierarchy (Enhanced Input action / mapping context)",
    "postprocess_blendable_data_asset": "DataAsset-derived per a07 CUE4Parse mapping hierarchy (BCS_PostProcessDarkBlendable)",
    "input_mapping_data_asset": "DataAsset-derived per a07 CUE4Parse mapping hierarchy (SIB_SteamInputActionMappings)",
    "targeting_data_asset": "DataAsset-derived per a07 CUE4Parse mapping hierarchy (TargetingPreset; contains nested TargetingFilterTask subobjects)",
}
PREFIXES = ("DA_", "DT_", "Data_", "CT_")
NAME_HINTS = {
    "DA_": "DataAsset (DA_ prefix)",
    "DT_": "DataTable (DT_ prefix)",
    "Data_": "Data/config asset (Data_ prefix)",
    "CT_": "Chooser/table asset (CT_ prefix)",
}
UNPREFIXED_NAME_GUESS = "unprefixed name; class not inferable from name alone"

REPRESENTATIVE_PATHS = [
    "/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0010.uasset",
    "/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0010.uasset",
    "/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/DA_MainGameRule.uasset",
    "/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_BarPainting.uasset",
    "/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus.uasset",
]

REPRESENTATIVE_NOTES = {
    "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0010.uasset": [
        "Cooked class BCS_SkillItemDataAsset (template Default__BCS_SkillItemDataAsset); 8 exports: 1 top-level "
        "DataAsset plus 7 subobjects (3 x BP_SkillEffect_AddDrawCard_C, 4 x BP_SkillEffect_ChangeOtherCardRandom_C).",
        "Typed properties (CUE4Parse + generated usmap): bIsSpecial=true, SkillItemID=10, "
        "ItemName=FText[StringTableEntry], Icon=T_CARD_I_01_Resetshot_100_LEVEL1, "
        "DescriptionImage=T_BOTTLE_I_01_Leviavit_100, RequiredAlcohol=2, RankRequiredAlcohol=[2,14,26,38], "
        "SkillDataMap (MapProperty, 1 entry keyed EBCS_SkillType::ActiveSkill).",
        "SkillDataMap value: Icons=[4 card textures T_CARD_I_01_Resetshot_100_LEVEL1..4], SkillName=FText, "
        "SkillType=EBCS_SkillType::ActiveSkill, bForceMoveToSelectGlass=false, RankDataMap keys 0..3 whose "
        "SkillEffects point at the local effect subobjects and SkillDescriptionMain=FText; "
        "SkillVideo=T_PLAYER_RESETSHOT_A, SkillScript=CS_Trick_ResetShot, "
        "ReactionScript=CS_Trick_ResetShot_Reaction, AfterCheerScript=None.",
        "Subobject effects: AddDrawCard RandomPercent=50/25/100, "
        "Additional Skill Item Data Assets=[DA_SkillItemV2_0001], Intermediate=true; all 7 effects have "
        "bActivateAfterSkillMovie=true.",
        "Raw 392-byte DA payload contains readable strings SYS_00TRK_10_00..SYS_00TRK_10_04 (5 localization keys); "
        "package names/imports also reference DA_SkillItemV2_0001, DA_LocalizeTextData_Trick, CS_Trick_ResetShot, "
        "CS_Trick_ResetShot_Reaction, T_PLAYER_RESETSHOT_A and /Script/Bacchus.",
    ],
    "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0010.uasset": [
        "Cooked class BCS_DrinkDataAsset (template Default__BCS_DrinkDataAsset); single 97-byte export with "
        "5 unversioned-header fragments / 6 non-zero schema values (all 6 serialized properties decoded).",
        "Typed properties (CUE4Parse + generated usmap): DrinkID=10, DrinkName=FText[StringTableEntry], "
        "Alcohol=1, TP=1, Icon=T_BOTTLE_I_00_Hellmouth_010, AdditionalSkills=[DA_SkillItemV2_0001 (Weight 70), "
        "DA_SkillItemV2_0002 (Weight 20), DA_SkillItemV2_0003 (Weight 10)].",
        "Raw payload readable string SYS_02BOT_10_00; package-local names include DA_LocalizeTextData_Drink.",
    ],
    "/Game/Bacchus/Gameplay/MainGame/DA_MainGameRule.uasset": [
        "Cooked class BCS_MainGameRuleDataAsset (template Default__BCS_MainGameRuleDataAsset); single 950-byte "
        "export; 21 serialized properties decoded (of 51 properties declared for the class in the usmap).",
        "Typed scalars/refs: InitialAlcoholMax=14, NegaPulse=DA_NegaPulse, "
        "LevelLookSrsOutlineMaterial=MI_PP_SRSOutline, PlayerLevelDataTable=DT_PlayerLevelStatus, "
        "FamAnimationChooserTable=CT_MovieSource_Fam_V3, CheckSkillItem=DA_SkillItemV2_0001, "
        "SelfDestructTrick=DA_SkillItemV2_0003, SelfDestructUseCount=3, MaxSearchAvailableCount=4, "
        "SearchAvailableCountDenominator=5.",
        "Arrays/structs: InitialUnlockedDrinks 2 (DA_Drink_0010, DA_Drink_0020), GameLevelDatas 5 "
        "(DA_GameLevel_01..05), DrinkTransformRules 2 (DA_Drink_0010 -> DA_Drink_0030 rate 30 / "
        "DA_Drink_0040 rate 100), DrinkDeckPatterns 4, FamSkillItemDataAssets 18, EscapeSpecialSouls 3, "
        "HardModifiers {FamAlcoholMaxMultiplier=1.5, FamSkillComboWeightMultipliers with DA_FamSkillItem_0006 "
        "x2.0, FamSkillsIgnoringFamAlcoholCondition=[DA_FamSkillItem_0006]}.",
        "ClassProperty refs: WB_SearchLevelRoundBanner_C, WB_AutoSaveToast_C, WB_Common_TrickCancelButton_C; "
        "TrickCancelButtonOffset=(X=-190,Y=-170). This is the master-data reference hub for the gameplay DataAssets.",
    ],
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_BarPainting.uasset": [
        "Cooked class BCS_InteractPointDataAsset (template Default__BCS_InteractPointDataAsset); single 77-byte "
        "export; 4 serialized properties decoded.",
        "Typed properties (CUE4Parse + generated usmap): SpotID=EBCS_SearchModeInteractPointID::BarPainting, "
        "Script=CS_Search_Painting_Bar, HiddenPaintingMaterial=MI_SPECIALART_Blank, "
        "HiddenPaintingSourceMaterials=[MI_SPECIALART_020, MI_Picture02].",
        "Raw imports reference the same script/material targets; package payload has no readable ASCII literals "
        "(all data is name-table indices and object references).",
    ],
    "/Game/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus.uasset": [
        "Cooked class DataTable (template Default__DataTable); single 823-byte export; "
        "RowStruct=Class'/Script/Bacchus.BCS_PlayerLevelTableRow'.",
        "Typed rows (CUE4Parse + generated usmap): 20 rows (keys 1..20) with 8 IntProperty columns: "
        "XPToThisLevel, XPToThisLevelHard, AlcoholMax, TrickCount, HandLimit, LP, SoulCapacity, SoulVariety.",
        "Example rows: key 1 -> {XPToThisLevel=0, XPToThisLevelHard=0, AlcoholMax=15, TrickCount=0, HandLimit=2, "
        "LP=0, SoulCapacity=3, SoulVariety=7}; key 2 -> {30,33,16,0,3,0,3,7}; "
        "key 20 -> {125,191,34,2,7,3,7,13}. All 20 rows are encoded in typed_inspection.data_table.",
        "Raw package-local names include row keys 1..20 as strings and the row struct name; payload is the native "
        "DataTable row map (not a plain unversioned property header), so typed decoding is required.",
    ],
}


class CensusError(RuntimeError):
    pass


def u16(data, off):
    return struct.unpack_from("<H", data, off)[0]


def u32(data, off):
    return struct.unpack_from("<I", data, off)[0]


def i32(data, off):
    return struct.unpack_from("<i", data, off)[0]


def u64(data, off):
    return struct.unpack_from("<Q", data, off)[0]


def sha256_file(path, chunk_size=8 * 1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk_size)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def content_to_ue_path(raw_path):
    marker = "/Content/"
    if marker in raw_path:
        return "/Game/" + raw_path.split(marker, 1)[1]
    return raw_path


def asset_basename(ue_path):
    name = ue_path.rsplit("/", 1)[-1]
    for ext in (".uasset", ".umap", ".ubulk"):
        if name.endswith(ext):
            return name[: -len(ext)]
    return name


# ---------------------------------------------------------------------------
# Oodle LZ decompression via the public OodleUE data runtime DLL
# ---------------------------------------------------------------------------
class OodleDecoder:
    def __init__(self, dll_path):
        if not dll_path or not Path(dll_path).is_file():
            raise CensusError(
                "An Oodle runtime DLL is required to decompress the shipped .ucas blocks. "
                "Pass --oodle-dll <path-to-oodle-data-shared.dll> or set DG_OODLE_DLL. "
                f"Task b02 used the public OodleUE release: {OODLEUE_URL}"
            )
        self.dll_path = str(dll_path)
        try:
            dll = ctypes.CDLL(self.dll_path)
            fn = dll.OodleLZ_Decompress
        except (OSError, AttributeError) as exc:
            raise CensusError(f"Could not load OodleLZ_Decompress from {self.dll_path}: {exc}") from exc
        fn.restype = ctypes.c_ssize_t
        fn.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ssize_t,
            ctypes.c_void_p,
            ctypes.c_ssize_t,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.c_ssize_t,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_ssize_t,
            ctypes.c_int,
        ]
        self._fn = fn

    def decompress(self, src, uncompressed_size):
        out = ctypes.create_string_buffer(uncompressed_size)
        got = self._fn(
            src,
            len(src),
            out,
            uncompressed_size,
            1,  # fnaCaller
            0,  # decode_thread_phase
            0,  # threadPhase
            None,
            0,
            None,
            None,
            None,
            0,
            3,  # OodleLZ_FuzzSafe_Yes
        )
        if got != uncompressed_size:
            raise CensusError(f"OodleLZ_Decompress returned {got}, expected {uncompressed_size}")
        return out.raw


# ---------------------------------------------------------------------------
# Minimal UE5 IoStore TOC v8 reader (main + global containers)
# ---------------------------------------------------------------------------
class IoStoreContainer:
    def __init__(self, utoc_path, ucas_path, oodle=None, parse_directory=True):
        self.utoc_path = str(utoc_path)
        self.ucas_path = str(ucas_path)
        self.toc = Path(utoc_path).read_bytes()
        self.ucas = Path(ucas_path).read_bytes()
        d = self.toc
        if d[:16] != TOC_MAGIC:
            raise CensusError(f"Bad IoStore magic in {utoc_path}")
        self.version = d[16]
        if self.version != 8:
            raise CensusError(f"Unsupported TOC version {self.version} in {utoc_path}; expected 8")
        self.header_size = u32(d, 0x14)
        self.entry_count = u32(d, 0x18)
        self.block_count = u32(d, 0x1C)
        self.block_entry_size = u32(d, 0x20)
        self.compression_method_count = u32(d, 0x24)
        self.compression_method_length = u32(d, 0x28)
        self.block_size = u32(d, 0x2C)
        self.directory_index_size = u32(d, 0x30)
        self.partition_count = u32(d, 0x34)
        self.container_id = d[0x38:0x40]
        self.flags = d[0x50]
        self.seed_count = u32(d, 0x54)
        self.partition_size = u64(d, 0x58)
        if self.block_entry_size != 12 or self.partition_count != 1:
            raise CensusError(
                f"Unsupported TOC layout in {utoc_path}: "
                f"block_entry_size={self.block_entry_size}, partition_count={self.partition_count}"
            )

        pos = self.header_size
        self.chunk_ids = [d[pos + i * 12 : pos + (i + 1) * 12] for i in range(self.entry_count)]
        pos += self.entry_count * 12

        self.chunk_ranges = []
        for i in range(self.entry_count):
            b = d[pos + i * 10 : pos + (i + 1) * 10]
            off = (b[4]) | (b[3] << 8) | (b[2] << 16) | (b[1] << 24) | (b[0] << 32)
            length = (b[9]) | (b[8] << 8) | (b[7] << 16) | (b[6] << 24) | (b[5] << 32)
            self.chunk_ranges.append((off, length))
        pos += self.entry_count * 10
        pos += self.seed_count * 4

        self.blocks = []
        for i in range(self.block_count):
            v, w = struct.unpack_from("<QI", d, pos + i * 12)
            self.blocks.append(
                (
                    v & ((1 << 40) - 1),
                    (v >> 40) & 0xFFFFFF,
                    w & 0xFFFFFF,
                    (w >> 24) & 0xFF,
                )
            )
        pos += self.block_count * 12

        self.compression_methods = ["None"]
        for i in range(self.compression_method_count):
            raw = d[pos + i * self.compression_method_length : pos + (i + 1) * self.compression_method_length]
            self.compression_methods.append(raw.split(b"\0", 1)[0].decode("latin1"))
        pos += self.compression_method_count * self.compression_method_length
        self.directory_index_offset = pos
        self.meta_offset = pos + self.directory_index_size

        if parse_directory and self.directory_index_size:
            self._parse_directory()

        self._oodle = oodle
        self._block_cache = {}
        self._full_paths = None

    def _read_fstring(self, pos):
        d = self.toc
        n = i32(d, pos)
        pos += 4
        if n > 0:
            s = d[pos : pos + n].split(b"\0", 1)[0].decode("latin1")
            pos += n
        elif n < 0:
            n2 = -n
            s = d[pos : pos + n2 * 2].decode("utf-16-le").split("\0", 1)[0]
            pos += n2 * 2
        else:
            s = ""
        return s, pos

    def _parse_directory(self):
        d = self.toc
        pos = self.directory_index_offset
        mount, pos = self._read_fstring(pos)
        n_dirs = u32(d, pos)
        pos += 4
        dirs = [struct.unpack_from("<4I", d, pos + i * 16) for i in range(n_dirs)]
        pos += n_dirs * 16
        n_files = u32(d, pos)
        pos += 4
        files = [struct.unpack_from("<3I", d, pos + i * 12) for i in range(n_files)]
        pos += n_files * 12
        n_strings = u32(d, pos)
        pos += 4
        strings = []
        for _ in range(n_strings):
            s, pos = self._read_fstring(pos)
            strings.append(s)
        self.directory = {
            "mount": mount,
            "num_dirs": n_dirs,
            "num_files": n_files,
            "num_strings": n_strings,
            "dirs": dirs,
            "files": files,
            "strings": strings,
        }
        if pos != self.directory_index_offset + self.directory_index_size:
            raise CensusError(
                f"Directory index parser consumed {pos - self.directory_index_offset} bytes, "
                f"expected {self.directory_index_size}"
            )

    def indexed_paths(self):
        """Return [(raw_path, chunk_index)] from the directory index."""
        if self._full_paths is not None:
            return self._full_paths
        if not hasattr(self, "directory"):
            self._full_paths = []
            return self._full_paths
        dirs = self.directory["dirs"]
        files = self.directory["files"]
        strings = self.directory["strings"]
        out = []

        def walk(index, prefix):
            cur = index
            seen = set()
            while cur != 0xFFFFFFFF:
                if cur in seen:
                    raise CensusError("Cycle in IoStore directory index")
                seen.add(cur)
                name_idx, child, sibling, first_file = dirs[cur]
                name = strings[name_idx] if name_idx != 0xFFFFFFFF else ""
                cur_prefix = prefix + ("/" + name if name else "")
                if first_file != 0xFFFFFFFF:
                    f = first_file
                    fseen = set()
                    while f != 0xFFFFFFFF:
                        if f in fseen:
                            raise CensusError("Cycle in IoStore file index")
                        fseen.add(f)
                        fname_idx, next_file, user_data = files[f]
                        out.append((cur_prefix + "/" + strings[fname_idx], user_data))
                        f = next_file
                if child != 0xFFFFFFFF:
                    walk(child, cur_prefix)
                cur = sibling

        walk(0, "")
        out.sort(key=lambda item: item[0])
        self._full_paths = out
        return out

    def _decompress_block(self, block_index):
        cached = self._block_cache.get(block_index)
        if cached is not None:
            return cached
        off, csize, usize, method = self.blocks[block_index]
        if off + csize > len(self.ucas):
            raise CensusError(
                f"Block {block_index} range {off}+{csize} exceeds ucas size {len(self.ucas)}"
            )
        raw = self.ucas[off : off + csize]
        if method == 0:
            out = raw[:usize]
        elif method == 1:
            if self._oodle is None:
                raise CensusError("Oodle block encountered but no Oodle decoder was configured")
            out = self._oodle.decompress(raw, usize)
        else:
            name = self.compression_methods[method] if method < len(self.compression_methods) else "?"
            raise CensusError(f"Unsupported compression method index {method} ({name}) in block {block_index}")
        if len(self._block_cache) > 128:
            self._block_cache.clear()
        self._block_cache[block_index] = out
        return out

    def read_range(self, chunk_index, start=0, length=None):
        """Read [start, start+length) of a chunk's uncompressed bytes."""
        chunk_off, chunk_len = self.chunk_ranges[chunk_index]
        if length is None:
            length = chunk_len - start
        if start < 0 or length < 0 or start + length > chunk_len:
            raise CensusError(f"Chunk {chunk_index} range {start}+{length} outside {chunk_len}")
        pos = chunk_off + start
        remaining = length
        parts = []
        bs = self.block_size
        while remaining > 0:
            bi = pos // bs
            in_block = pos % bs
            block = self._decompress_block(bi)
            take = min(len(block) - in_block, remaining)
            if take <= 0:
                raise CensusError(f"Short decompressed block at block {bi}")
            parts.append(block[in_block : in_block + take])
            remaining -= take
            pos += take
        return b"".join(parts)

    def read_chunk(self, chunk_index):
        return self.read_range(chunk_index, 0, self.chunk_ranges[chunk_index][1])

    def summary(self):
        return {
            "toc_version": self.version,
            "entry_count": self.entry_count,
            "block_count": self.block_count,
            "block_size": self.block_size,
            "directory_index_size": self.directory_index_size,
            "compression_methods": self.compression_methods,
            "container_id": self.container_id.hex(),
            "flags": self.flags,
            "ucas_bytes": len(self.ucas),
        }


# ---------------------------------------------------------------------------
# global.ucas: FNameBatch + FScriptObjectEntry table
# ---------------------------------------------------------------------------
class GlobalScriptData:
    def __init__(self, container):
        self.container = container
        if not container.compression_methods or container.entry_count < 1:
            raise CensusError("global.utoc has no ScriptObjects chunk")
        data = container.read_chunk(0)
        self.chunk_bytes = len(data)
        pos = 0
        num, num_string_bytes = struct.unpack_from("<II", data, pos)
        pos += 8
        hash_version = u64(data, pos)
        pos += 8
        if num > 200000 or num_string_bytes > len(data):
            raise CensusError("Unexpected global name batch header")
        pos += num * 8  # hashes
        raw_headers = data[pos : pos + num * 2]
        pos += num * 2
        lengths = []
        utf16 = []
        for i in range(num):
            b0 = raw_headers[2 * i]
            b1 = raw_headers[2 * i + 1]
            utf16.append((b0 & 0x80) != 0)
            lengths.append(((b0 & 0x7F) << 8) | b1)
        if pos + num_string_bytes > len(data):
            raise CensusError("Global name batch string bytes are truncated")
        strings_bytes = data[pos : pos + num_string_bytes]
        pos += num_string_bytes
        names = []
        off = 0
        for length, is_utf16 in zip(lengths, utf16):
            nbytes = length * (2 if is_utf16 else 1)
            raw = strings_bytes[off : off + nbytes]
            off += nbytes
            names.append(raw.decode("utf-16-le" if is_utf16 else "utf-8"))
        if off != num_string_bytes:
            raise CensusError(
                f"Global name batch consumed {off} string bytes, expected {num_string_bytes}"
            )
        self.names = names
        self.hash_version = hash_version
        num_objects = i32(data, pos)
        pos += 4
        if num_objects < 0 or pos + num_objects * 32 > len(data):
            raise CensusError("Global script object table is truncated")
        self.entries = []
        self.by_global_index = {}
        for i in range(num_objects):
            name_lo, name_extra, global_index, outer_index, cdo_class = struct.unpack_from(
                "<IIQQQ", data, pos + i * 32
            )
            entry = {
                "name_lo": name_lo,
                "name_extra": name_extra,
                "global_index": global_index,
                "outer_index": outer_index,
                "cdo_class_index": cdo_class,
            }
            self.entries.append(entry)
            self.by_global_index[global_index] = entry

    def name_of(self, name_lo, extra=0):
        idx = name_lo & 0x3FFFFFFF
        name = self.names[idx] if idx < len(self.names) else f"?name_index_{idx}"
        # FMappedName ExtraIndex stores the FName number; UI displays number 1 as no suffix.
        if extra:
            name = f"{name}_{extra - 1}"
        return name

    def resolve_script_import(self, package_object_index):
        entry = self.by_global_index.get(package_object_index)
        if entry is None:
            return None
        return self.name_of(entry["name_lo"], entry["name_extra"])


# ---------------------------------------------------------------------------
# ZenPackage header reader
# ---------------------------------------------------------------------------
class ZenPackage:
    def __init__(self, raw):
        self.raw = raw
        self.byte_length = len(raw)
        if len(raw) < 0x3C:
            raise CensusError("Zen package shorter than 0x3c-byte summary")
        self.has_versioning_info = u32(raw, 0)
        self.header_size = u32(raw, 4)
        self.name_mapped = (u32(raw, 8), u32(raw, 12))
        self.package_flags = u32(raw, 16)
        self.cooked_header_size = u32(raw, 20)
        self.imported_hashes_offset = u32(raw, 24)
        self.import_map_offset = u32(raw, 28)
        self.export_map_offset = u32(raw, 32)
        self.export_bundle_entries_offset = u32(raw, 36)
        self.dependency_bundle_headers_offset = u32(raw, 40)
        self.dependency_bundle_entries_offset = u32(raw, 44)
        self.imported_package_names_offset = u32(raw, 48)
        self.cell_import_map_offset = u32(raw, 52)
        self.cell_export_map_offset = u32(raw, 56)

        if self.has_versioning_info:
            raise CensusError("Versioned ZenPackage headers are not supported by this census")
        if self.header_size > len(raw):
            raise CensusError(
                f"Zen header size {self.header_size} exceeds loaded bytes {len(raw)}"
            )

        # Name batch begins at 0x3c in the unversioned cook format used by this build.
        pos = 0x3C
        num = u32(raw, pos)
        self.names = []
        if num == 0:
            self.name_batch_end = pos + 4
        else:
            num_string_bytes = u32(raw, pos + 4)
            hash_ver = u64(raw, pos + 8)
            p = pos + 16 + num * 8
            raw_headers = raw[p : p + num * 2]
            p += num * 2
            lengths = []
            utf16 = []
            for i in range(num):
                b0 = raw_headers[2 * i]
                b1 = raw_headers[2 * i + 1]
                utf16.append((b0 & 0x80) != 0)
                lengths.append(((b0 & 0x7F) << 8) | b1)
            if p + num_string_bytes > len(raw):
                raise CensusError("Zen package name batch is malformed")
            strings_bytes = raw[p : p + num_string_bytes]
            p += num_string_bytes
            off = 0
            for length, is_utf16 in zip(lengths, utf16):
                nbytes = length * (2 if is_utf16 else 1)
                s = strings_bytes[off : off + nbytes]
                off += nbytes
                self.names.append(s.decode("utf-16-le" if is_utf16 else "utf-8"))
            if off != num_string_bytes:
                raise CensusError(
                    f"Zen package name batch consumed {off} string bytes, expected {num_string_bytes}"
                )
            self.name_batch_end = p

        if not (self.imported_hashes_offset <= self.import_map_offset <= self.export_map_offset <= self.header_size):
            raise CensusError("Zen package section offsets are not monotonic")

        self.imports = [
            u64(raw, self.import_map_offset + i * 8)
            for i in range((self.export_map_offset - self.import_map_offset) // 8)
        ]
        self.imported_hashes = [
            u64(raw, self.imported_hashes_offset + i * 8)
            for i in range((self.import_map_offset - self.imported_hashes_offset) // 8)
        ]

        self.exports = []
        n_exports = (self.cell_import_map_offset - self.export_map_offset) // 72
        for i in range(n_exports):
            b = self.export_map_offset + i * 72
            serial_off, serial_size = struct.unpack_from("<QQ", raw, b)
            name_lo, name_extra = struct.unpack_from("<II", raw, b + 16)
            outer, cls, sup, tpl, public_hash = struct.unpack_from("<QQQQQ", raw, b + 24)
            obj_flags, filter_flags = struct.unpack_from("<IB", raw, b + 64)
            self.exports.append(
                {
                    "serial_offset": serial_off,
                    "serial_size": serial_size,
                    "name_mapped": (name_lo, name_extra),
                    "outer": outer,
                    "class": cls,
                    "super": sup,
                    "template": tpl,
                    "public_hash": public_hash,
                    "object_flags": obj_flags,
                    "filter_flags": filter_flags,
                }
            )

    def custom_name(self, mapped):
        lo, extra = mapped
        idx = lo & 0x3FFFFFFF
        name = self.names[idx] if idx < len(self.names) else f"?pkg_name_index_{idx}"
        if extra:
            name = f"{name}_{extra - 1}"
        return name

    def mapped_name(self, mapped, global_data):
        lo, extra = mapped
        typ = lo >> 30
        idx = lo & 0x3FFFFFFF
        if typ == 0:  # package-local name map
            name = self.names[idx] if idx < len(self.names) else f"?pkg_name_index_{idx}"
        elif typ == 2:  # global name map
            name = global_data.name_of(lo, 0)
        else:
            name = global_data.name_of(lo, 0)
        if extra:
            name = f"{name}_{extra - 1}"
        return name

    def package_name(self, global_data):
        return self.mapped_name(self.name_mapped, global_data)

    def export_name(self, index, global_data):
        return self.mapped_name(self.exports[index]["name_mapped"], global_data)

    def export_data(self, index):
        e = self.exports[index]
        start = self.header_size + e["serial_offset"]
        end = start + e["serial_size"]
        if end > len(self.raw):
            raise CensusError(
                f"Export {index} range {start}+{e['serial_size']} exceeds package bytes {len(self.raw)}"
            )
        return self.raw[start:end]


# ---------------------------------------------------------------------------
# IoContainerHeader (needed to map PackageImport refs -> imported packages)
# ---------------------------------------------------------------------------
class ContainerHeader:
    def __init__(self, data):
        sig, self.version = struct.unpack_from("<II", data, 0)
        if sig != 0x496F436E:
            raise CensusError(f"Bad IoContainerHeader signature 0x{sig:08x}")
        pos = 8
        self.container_id = data[pos : pos + 8]
        pos += 8
        self.package_count = u32(data, pos)
        pos += 4
        self.package_ids = list(struct.unpack_from(f"<{self.package_count}Q", data, pos))
        pos += self.package_count * 8
        store_size = u32(data, pos)
        pos += 4
        store_start = pos
        store_end = store_start + store_size
        entries = []
        p = store_start
        for _ in range(self.package_count):
            base = p
            if self.version < 3:
                p += 8  # ExportCount + ExportBundleCount
            num_imported, offset_to_data = struct.unpack_from("<ii", data, p)
            p += 8
            imported = []
            if num_imported > 0:
                import_pos = base + offset_to_data
                if import_pos < 0 or import_pos + num_imported * 8 > len(data):
                    raise CensusError("ContainerHeader imported-package view is out of bounds")
                imported = list(struct.unpack_from(f"<{num_imported}Q", data, import_pos))
            p += 8  # ShaderMapHashes CArrayView
            entries.append(imported)
        if p > store_end:
            raise CensusError("ContainerHeader store entries overran their section")
        self.store_imported_packages = entries
        self.store_end = store_end


# ---------------------------------------------------------------------------
# Unversioned property header decoding (names still require type mappings)
# ---------------------------------------------------------------------------
def parse_unversioned_header(data):
    pos = 0
    fragments = []
    zero_mask_num = 0
    unmasked_num = 0
    while True:
        if pos + 2 > len(data):
            raise CensusError("Truncated FUnversionedHeader")
        packed = u16(data, pos)
        pos += 2
        fr = {
            "skip": packed & 0x7F,
            "has_zero_mask": bool(packed & 0x80),
            "value_num": (packed >> 9) & 0x7F,
            "is_last": bool(packed & 0x100),
        }
        fragments.append(fr)
        if fr["has_zero_mask"]:
            zero_mask_num += fr["value_num"]
        else:
            unmasked_num += fr["value_num"]
        if fr["is_last"]:
            break
        if len(fragments) > 512:
            raise CensusError("Unreasonable FUnversionedHeader fragment count")

    zero_mask = b""
    if zero_mask_num > 0:
        if zero_mask_num <= 8:
            nbytes = 1
        elif zero_mask_num <= 16:
            nbytes = 2
        else:
            nbytes = ((zero_mask_num + 31) // 32) * 4
        if pos + nbytes > len(data):
            raise CensusError("Truncated FUnversionedHeader zero mask")
        zero_mask = data[pos : pos + nbytes]
        pos += nbytes

    nonzero_indices = []
    schema_index = 0
    zero_index = 0
    for fr in fragments:
        schema_index += fr["skip"]
        for _ in range(fr["value_num"]):
            is_nonzero = True
            if fr["has_zero_mask"]:
                byte_pos = zero_index >> 3
                bit = (zero_mask[byte_pos] >> (zero_index & 7)) & 1 if byte_pos < len(zero_mask) else 0
                is_nonzero = bit == 0
                zero_index += 1
            if is_nonzero:
                nonzero_indices.append(schema_index)
            schema_index += 1

    return {
        "fragments": fragments,
        "fragment_count": len(fragments),
        "zero_mask_count": zero_mask_num,
        "zero_mask_hex": zero_mask.hex(),
        "nonzero_schema_indices": nonzero_indices,
        "nonzero_schema_value_count": len(nonzero_indices),
        "header_bytes": pos,
        "value_stream_bytes": max(len(data) - pos, 0),
        "has_nonzero_values": unmasked_num > 0 or any(
            ((zero_mask[(i >> 3)] >> (i & 7)) & 1) == 0
            for i in range(min(zero_mask_num, len(zero_mask) * 8))
        ),
    }


def scan_readable_strings(data, base_offset=0, min_len=4):
    ascii_hits = []
    for m in re.finditer(rb"[\x20-\x7e]{%d,}" % min_len, data):
        ascii_hits.append({"offset": base_offset + m.start(), "value": m.group().decode("ascii")})
    utf16_hits = []
    for m in re.finditer(rb"(?:[\x20-\x7e]\x00){%d,}" % min_len, data):
        utf16_hits.append({"offset": base_offset + m.start(), "value": m.group().decode("utf-16-le")})
    return ascii_hits, utf16_hits


# ---------------------------------------------------------------------------
# Package resolution across the container
# ---------------------------------------------------------------------------
class PackageResolver:
    def __init__(self, main_container, global_data, container_header):
        self.io = main_container
        self.global_data = global_data
        self.container_header = container_header
        self.paths = main_container.indexed_paths()
        self.raw_path_to_index = {path: idx for path, idx in self.paths}
        self.pid_to_raw_path = {}
        for raw_path, idx in self.paths:
            chunk_id = self.io.chunk_ids[idx]
            if chunk_id[11] == 1:  # ExportBundleData
                pid = int.from_bytes(chunk_id[:8], "little")
                self.pid_to_raw_path[pid] = raw_path
        self.pid_to_container_pos = {pid: i for i, pid in enumerate(container_header.package_ids)}
        self._header_cache = {}
        self._full_cache = {}

    def _attach_store(self, pkg, idx):
        chunk_id = self.io.chunk_ids[idx]
        pid = int.from_bytes(chunk_id[:8], "little")
        pkg.chunk_index = idx
        pkg.package_id = pid
        cpos = self.pid_to_container_pos.get(pid)
        pkg.container_entry_index = cpos
        pkg.store_imported_packages = (
            self.container_header.store_imported_packages[cpos] if cpos is not None else []
        )
        return pkg

    def load_header(self, chunk_index):
        pkg = self._header_cache.get(chunk_index)
        if pkg is not None:
            return pkg
        head = self.io.read_range(chunk_index, 0, 64)
        header_size = u32(head, 4)
        raw = self.io.read_range(chunk_index, 0, header_size)
        pkg = ZenPackage(raw)
        self._attach_store(pkg, chunk_index)
        self._header_cache[chunk_index] = pkg
        return pkg

    def load_full(self, chunk_index):
        pkg = self._full_cache.get(chunk_index)
        if pkg is not None:
            return pkg
        pkg = ZenPackage(self.io.read_chunk(chunk_index))
        self._attach_store(pkg, chunk_index)
        self._full_cache[chunk_index] = pkg
        return pkg

    def resolve_ref(self, pkg, ref, depth=0):
        if ref == NULL_REF:
            return None
        typ = ref >> 62
        value = ref & ((1 << 62) - 1)
        if typ == 0:  # local export
            index = value & 0xFFFFFFFF
            if index < len(pkg.exports):
                return {
                    "kind": "export",
                    "index": index,
                    "name": pkg.export_name(index, self.global_data),
                }
            return {"kind": "export", "index": index, "invalid": True}
        if typ == 1:  # script import
            name = self.global_data.resolve_script_import(ref)
            out = {"kind": "script_import", "script_object_id": f"0x{ref:016x}"}
            if name is None:
                out["unknown"] = True
            else:
                out["name"] = name
            return out
        if typ == 2:  # package import (public export hash)
            pkg_ref = (value >> 32) & 0x3FFFFFFF
            hash_index = value & 0xFFFFFFFF
            out = {
                "kind": "package_import",
                "imported_package_index": pkg_ref,
                "export_hash_index": hash_index,
            }
            imported_ids = pkg.store_imported_packages
            if pkg_ref < len(imported_ids) and hash_index < len(pkg.imported_hashes):
                imported_pid = imported_ids[pkg_ref]
                raw_target = self.pid_to_raw_path.get(imported_pid)
                target_hash = pkg.imported_hashes[hash_index]
                out["export_hash"] = f"0x{target_hash:016x}"
                if raw_target:
                    out["package"] = content_to_ue_path(raw_target)
                    target_idx = self.raw_path_to_index[raw_target]
                    if depth < 2:
                        try:
                            target_pkg = self.load_header(target_idx)
                            for ei, exp in enumerate(target_pkg.exports):
                                if exp["public_hash"] == target_hash:
                                    out["export_index"] = ei
                                    out["export_name"] = target_pkg.export_name(ei, self.global_data)
                                    cls_ref = exp["class"]
                                    if (cls_ref >> 62) == 1:
                                        cls_name = self.global_data.resolve_script_import(cls_ref)
                                        if cls_name:
                                            out["export_class"] = cls_name
                                    break
                        except CensusError as exc:
                            out["resolution_error"] = str(exc)
            return out
        return {"kind": "null"}

    def class_label(self, pkg, class_ref):
        info = self.resolve_ref(pkg, class_ref)
        if not info:
            return None, info
        if info["kind"] == "script_import":
            return info.get("name"), info
        if info["kind"] == "package_import":
            name = info.get("export_name")
            if not name and info.get("package"):
                name = info["package"].rsplit("/", 1)[-1].rsplit(".", 1)[0]
            return name, info
        if info["kind"] == "export":
            return info.get("name"), info
        return None, info


def category_and_tier_for_class(class_name):
    """Return (category, tier) for a cooked top-level export class, or (None, None)."""
    if not class_name:
        return None, None
    if class_name in SPECIAL_CLASS_CATEGORIES:
        category = SPECIAL_CLASS_CATEGORIES[class_name]
        return category, CATEGORY_TIER[category]
    if class_name.endswith("DataAsset"):
        return "data_asset", "gameplay_data"
    if class_name in OTHER_DATAASSET_CLASS_CATEGORIES:
        category = OTHER_DATAASSET_CLASS_CATEGORIES[class_name]
        return category, CATEGORY_TIER[category]
    return None, None


def name_prefix_for(asset_name):
    for prefix in PREFIXES:
        if asset_name.startswith(prefix):
            return prefix
    return None


def name_based_class_guess(asset_name):
    prefix = name_prefix_for(asset_name)
    return NAME_HINTS[prefix] if prefix else UNPREFIXED_NAME_GUESS


def select_primary_export(pkg, global_data, ue_path):
    """Choose the package's primary top-level export.

    Cooked Zen packages can store subobjects before the top-level asset export
    (e.g. DT_TargetPreset_Interact has four targeting tasks before the
    TargetingPreset export). Rule: among exports whose Outer is null pick the
    one whose name equals the asset basename, then the first basename_ prefixed
    export, then the first non-Default__ export, then the first top-level one.
    """
    base = asset_basename(ue_path)
    names = [pkg.export_name(i, global_data) for i in range(len(pkg.exports))]
    top_indices = [i for i, e in enumerate(pkg.exports) if e["outer"] == NULL_REF]
    if not top_indices:
        top_indices = list(range(len(pkg.exports)))
    for i in top_indices:
        if names[i] == base:
            return i, "exact_basename", top_indices
    for i in top_indices:
        if names[i].startswith(base + "_"):
            return i, "basename_prefix", top_indices
    for i in top_indices:
        if not names[i].startswith("Default__"):
            return i, "first_non_default", top_indices
    return top_indices[0], "first_top_level", top_indices


def decode_package_flags(flags):
    names = []
    table = [
        (0x80000000, "PKG_FilterEditorOnly"),
        (0x00002000, "PKG_UnversionedProperties"),
        (0x00000200, "PKG_Cooked"),
    ]
    for bit, label in table:
        if flags & bit:
            names.append(label)
    return names


def format_ref_for_json(info):
    """Strip internal package hash fields from representative import records."""
    if info is None:
        return {"kind": "null"}
    kind = info.get("kind")
    if kind == "script_import":
        out = {"kind": "script_import"}
        if "name" in info:
            out["name"] = info["name"]
        if info.get("unknown"):
            out["unknown"] = True
            out["script_object_id"] = info.get("script_object_id")
        return out
    if kind == "package_import":
        out = {"kind": "package_import"}
        for key in ("package", "export_name", "export_class", "export_hash"):
            if info.get(key) is not None:
                out[key] = info[key]
        return out
    if kind == "export":
        out = {"kind": "export"}
        out["name"] = info.get("name")
        out["index"] = info.get("index")
        return out
    return {"kind": kind or "null"}


def ref_label(info):
    if not info:
        return None
    if info["kind"] == "script_import":
        return info.get("name") or f"unknown_script:{info.get('script_object_id')}"
    if info["kind"] == "package_import":
        if info.get("export_name"):
            pkg = info.get("package")
            return f"{info['export_name']} ({pkg})" if pkg else info["export_name"]
        return info.get("package") or f"unresolved_package_import:{info.get('imported_package_index')}"
    if info["kind"] == "export":
        return f"{info.get('name')} (local export {info.get('index')})"
    return None



def representative_detail(resolver, raw_path, ue_path):
    idx = resolver.raw_path_to_index[raw_path]
    pkg = resolver.load_full(idx)
    g = resolver.global_data
    main_index, main_rule, top_indices = select_primary_export(pkg, g, ue_path)
    e0 = pkg.exports[main_index]
    cls_name, cls_info = resolver.class_label(pkg, e0["class"])
    template_name = None
    if e0["template"] != NULL_REF:
        tinfo = resolver.resolve_ref(pkg, e0["template"])
        template_name = ref_label(tinfo) if tinfo else None
        if template_name and " (" in template_name:
            template_name = template_name.split(" (", 1)[0]

    imports = []
    for i, ref in enumerate(pkg.imports):
        info = resolver.resolve_ref(pkg, ref)
        rec = {"index": i}
        rec.update(format_ref_for_json(info))
        imports.append(rec)

    exports = []
    for i, exp in enumerate(pkg.exports):
        cinfo = resolver.resolve_ref(pkg, exp["class"])
        oinfo = resolver.resolve_ref(pkg, exp["outer"]) if exp["outer"] != NULL_REF else None
        exports.append(
            {
                "index": i,
                "name": pkg.export_name(i, g),
                "class": ref_label(cinfo) if cinfo else None,
                "outer": ref_label(oinfo) if oinfo else None,
                "is_top_level": exp["outer"] == NULL_REF,
                "is_primary": i == main_index,
                "serial_offset": exp["serial_offset"],
                "serial_size": exp["serial_size"],
                "public_export_hash": f"0x{exp['public_hash']:016x}",
                "object_flags": f"0x{exp['object_flags']:08x}",
            }
        )

    main_data = pkg.export_data(main_index)
    unversioned = None
    if main_data:
        try:
            unversioned = parse_unversioned_header(main_data)
        except CensusError as exc:
            unversioned = {"error": str(exc)}
    value_start = unversioned.get("header_bytes", 0) if unversioned else 0
    if value_start <= len(main_data):
        ascii_hits, utf16_hits = scan_readable_strings(main_data[value_start:], base_offset=value_start)
    else:
        ascii_hits, utf16_hits = [], []

    return {
        "asset_path": ue_path,
        "asset_name": asset_basename(ue_path),
        "cooked_class": cls_name,
        "cooked_class_ref": format_ref_for_json(cls_info),
        "package_name": pkg.package_name(g),
        "template": template_name,
        "primary_export_index": main_index,
        "primary_export_rule": main_rule,
        "primary_export_name": pkg.export_name(main_index, g),
        "top_level_export_count": len(top_indices),
        "package_flags": f"0x{pkg.package_flags:08x}",
        "package_flags_decoded": decode_package_flags(pkg.package_flags),
        "chunk_index": idx,
        "chunk_bytes": resolver.io.chunk_ranges[idx][1],
        "package_bytes": len(pkg.raw),
        "zen_header_bytes": pkg.header_size,
        "cooked_header_bytes": pkg.cooked_header_size,
        "local_names": pkg.names,
        "imports": imports,
        "exports": exports,
        "main_export_serial_size": e0["serial_size"],
        "main_export_public_hash": f"0x{e0['public_hash']:016x}",
        "main_export_unversioned_header": unversioned,
        "main_export_readable_strings_ascii": ascii_hits,
        "main_export_readable_strings_utf16le": utf16_hits,
        "analyst_notes": REPRESENTATIVE_NOTES.get(ue_path, []),
    }


def extraction_plan(summary):
    return {
        "status": "unblocked_with_generated_usmap",
        "confirmed": [
            "Shipping packages are UE 5.8 (++UE5+Release-5.8 / CL-58902052 in the executable) cooked unversioned: "
            "PackageFlags 0x80002200 = PKG_FilterEditorOnly | PKG_UnversionedProperties | PKG_Cooked, Zen "
            "bHasVersioningInfo=0. Typed property decoding therefore requires a .usmap mapping.",
            "Task a07 proved the path end-to-end with CUE4Parse 1.2.2.202612 + UsmapGenerator from the shipping "
            "executable: mapping SHA-256 d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de "
            "(1,651,197 bytes, 11,593 structs, 2,079 enums); all 4,201 packages loaded (0 failures) with "
            "GAME_UE5_8, yielding 18,404 exports and 47,844 property tags.",
            "This census independently resolves the cooked class of all 3,651 /Game/Bacchus .uasset packages "
            "from ZenPackage primary top-level export class refs (global.ucas ScriptObjects + package import "
            "public-export hashes); 0 classification errors. Cross-check with a07's DataAsset index matches "
            "401/401 /Game/Bacchus DataAsset-derived assets when --probe-json is supplied.",
            f"The inventory lists {summary['data_asset_like_total']} DataAsset/DataTable-like assets: "
            f"{summary['gameplay_data_asset_like_total']} gameplay/text/config data assets and tables "
            f"(tier gameplay_data) plus {summary['other_dataasset_derived_total']} other DataAsset-derived "
            f"assets (tier other_dataasset_derived: event scripts, input assets, blendable/targeting helpers).",
            "Five representative assets were decoded with the generated usmap by tools/ue5/data_asset_dump "
            "(typed_inspection on each representative): 4 DataAsset classes with typed property values and "
            "DT_PlayerLevelStatus with its mapped RowStruct and all 20 rows.",
        ],
        "remaining_limitations": [
            "FText values are StringTableEntry references (FText.ToString() is empty); localized text must be "
            "joined by key against the 17 LocalizeTextData assets (1,447 entries x 15 languages per a07).",
            "Nested unversioned structs are wrapped in FScriptStruct.StructType (FStructFallback); consumers "
            "must unwrap them before reading fields (tools/ue5/data_asset_dump handles this in summaries).",
            "The .usmap mapping and Oodle runtime DLL are external/generated binaries and are not committed; "
            "the mapping is regenerated from the exact shipping executable (or supplied with --mappings).",
            "global.utoc is not mounted by CUE4Parse (it has no directory index); CUE4Parse's main .utoc + .pak "
            "cover all 4,201 packages, while this census reads global.utoc directly for ScriptObjects.",
            "a07's CUE4Parse probe (tools/ue5/cue4parse_probe) was delivered on branch agent-20/a07 / done/a07; "
            "it is referenced here as peer tooling and may not yet be merged into main at b02 delivery time.",
        ],
        "plan": [
            {
                "step": 1,
                "goal": "Generate mappings for the exact executable build",
                "details": "Run tools/ue5/cue4parse_probe (a07) or tools/ue5/data_asset_dump (b02); both call "
                "UsmapGenerator.Generate(shipping_exe, temp.usmap, EUsmapCompressionMethod.None) using the "
                "bundled CUE4Parse-Natives.dll. Verify the .usmap SHA-256 is "
                "d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de before decoding.",
            },
            {
                "step": 2,
                "goal": "Decode every inventory asset against the mapping",
                "details": "Write inventory[].file (path relative to Content/, i.e. asset_path without /Game/) to a list "
                "file and pass it to tools/ue5/data_asset_dump --assets @list.txt. That emits typed top-level "
                "properties for each export (FScriptStruct unwrapped), plus DataTable RowStruct/columns/rows. "
                "For package-wide summaries reuse tools/ue5/cue4parse_probe. Keep only derived metadata.",
            },
            {
                "step": 3,
                "goal": "Normalize into per-class clean-room manifests",
                "details": "Split decoded values into small tables by cooked class: BCS_SkillItemDataAsset (21), "
                "BCS_DrinkDataAsset (12), BCS_FamSkillItemDataAsset (19), BCS_SoulDataAsset (54), "
                "BCS_FamAnimationDataAsset (83), BCS_InteractPointDataAsset (14), BCS_GameLevelDataAsset (5), "
                "BCS_DrinkDeckTemplateDataAsset (4), BCS_KeyItemDataAsset / BCS_LevelLookDataAsset / "
                "BCS_StaffRollDataAsset (3 each), BCS_DrinkerDataAsset (2), other single-instance data assets, "
                "DataTables (3), LocalizeTextData (17) and the tier-B event-script/input assets (149).",
            },
            {
                "step": 4,
                "goal": "Resolve references and localized text",
                "details": "ObjectProperty values already render as /Game/... paths or local export paths; use "
                "the Python census import tables (IoContainerHeader package id + imported public export hash) "
                "to cross-check. Resolve FText StringTableEntry keys against LocalizeTextData entries "
                "(Languages + LocalizeTexts[].Key/Texts[]) so runtime text is available in 15 languages.",
            },
            {
                "step": 5,
                "goal": "Validate the merged dataset",
                "details": "Check every emitted asset path against inventory[].asset_path, cooked class against "
                "inventory[].cooked_class, and payload sizes/public hashes against the Python census. Confirm "
                "all 401 DataAsset-derived paths, 3 DataTables and 2 ChooserTables are covered; report any "
                "decode errors per asset.",
            },
        ],
        "fallback_without_mappings": [
            "tools/gameplay/data_asset_census.py (this tool) needs only an Oodle runtime DLL: it emits primary "
            "top-level export class evidence, imports with resolved target packages, package-local names, "
            "unversioned fragment/schema indices and readable payload strings.",
            "Without a mapping CUE4Parse throws MappingException; when generated with --probe-json this manifest "
            "still lists serialized property names for all 401 DataAsset-derived assets from a07's probe.",
        ],
        "commands": [
            "powershell -ExecutionPolicy Bypass -File tools\\ue5\\cue4parse_probe\\run.ps1  # a07 all-package probe -> analysis/gameplay/asset_probe.json",
            "dotnet run --project tools\\ue5\\data_asset_dump -c Release -- --paks <Paks> --out <reps.json>  # 5 representative assets",
            "dotnet run --project tools\\ue5\\data_asset_dump -c Release -- --paks <Paks> --out <all.json> --assets @assets.txt",
            "python tools\\gameplay\\data_asset_census.py --oodle-dll <oodle-data-shared.dll> --probe-json <asset_probe.json> --typed-reps <reps.json> --out analysis\\gameplay\\data_assets.json",
        ],
    }


def load_json_with_sha(path):
    raw = Path(path).read_bytes()
    try:
        data = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CensusError(f"Could not parse JSON {path}: {exc}") from exc
    return data, hashlib.sha256(raw).hexdigest()


def cross_check_and_enrich_with_probe(inventory, probe_path):
    probe, probe_sha = load_json_with_sha(probe_path)
    schema = probe.get("schema")
    if schema != A07_PROBE_SCHEMA:
        raise CensusError(
            f"Unexpected probe JSON schema {schema!r} in {probe_path}; expected {A07_PROBE_SCHEMA!r}"
        )
    families = probe.get("asset_families") or {}
    da_index = (families.get("data_assets") or {}).get("index") or []
    probe_da = {}
    for item in da_index:
        rel = item.get("file")
        if not rel:
            continue
        probe_da["/Game/" + rel] = item
    probe_da_bacchus = {p: e for p, e in probe_da.items() if p.startswith("/Game/Bacchus/")}

    dt_index = families.get("data_tables") or []
    probe_dt = {"/Game/" + e["file"]: e for e in dt_index if e.get("file")}

    our_da = {}
    our_tables_only = {}
    for rec in inventory:
        p = rec["asset_path"]
        if rec["category"] == "data_table" or rec["cooked_class"] == "ChooserTable":
            our_tables_only[p] = rec
        else:
            our_da[p] = rec

    class_mismatches = []
    matched = 0
    attached_props = 0
    for p, rec in our_da.items():
        entry = probe_da.get(p)
        if entry is None:
            continue
        matched += 1
        rec["cue4parse_class"] = entry.get("class")
        rec["cue4parse_property_names"] = list(entry.get("properties") or [])
        attached_props += 1
        if entry.get("class") != rec["cooked_class"]:
            class_mismatches.append(
                {
                    "asset_path": p,
                    "census_cooked_class": rec["cooked_class"],
                    "probe_cue4parse_class": entry.get("class"),
                }
            )

    matched_tables = 0
    for p, rec in our_tables_only.items():
        entry = probe_dt.get(p)
        if entry is None:
            continue
        matched_tables += 1
        rec["cue4parse_data_table"] = {
            "row_struct": entry.get("row_struct"),
            "row_count": entry.get("row_count"),
            "columns": list(entry.get("columns") or []),
        }

    mappings = probe.get("mappings") or {}
    packages = probe.get("packages") or {}
    cross = {
        "probe_schema": schema,
        "probe_tool": probe.get("tool"),
        "probe_cue4parse_version": probe.get("cue4parse_version"),
        "probe_file_sha256": probe_sha,
        "probe_engine": probe.get("engine"),
        "probe_mapping": {
            "usmap_sha256": mappings.get("usmap_sha256"),
            "usmap_bytes": mappings.get("usmap_bytes"),
            "struct_types": mappings.get("struct_types"),
            "enum_types": mappings.get("enum_types"),
            "source": mappings.get("source"),
        },
        "probe_packages": {
            "total": packages.get("total"),
            "loaded_ok": packages.get("loaded_ok"),
            "failed": packages.get("failed"),
            "exports": packages.get("exports"),
            "property_tags": packages.get("property_tags"),
        },
        "probe_data_assets_total": len(probe_da),
        "probe_data_assets_bacchus": len(probe_da_bacchus),
        "probe_data_assets_non_bacchus": len(probe_da) - len(probe_da_bacchus),
        "our_dataasset_derived_bacchus": len(our_da),
        "our_dataasset_derived_matched_in_probe": matched,
        "class_mismatches": class_mismatches,
        "missing_from_our_inventory": sorted(set(probe_da_bacchus) - set(our_da)),
        "our_dataasset_derived_not_in_probe": sorted(set(our_da) - set(probe_da_bacchus)),
        "our_table_only_not_in_probe_data_assets": sorted(set(our_tables_only) - set(probe_da)),
        "probe_data_tables_total": len(probe_dt),
        "our_data_tables_total": sum(1 for r in our_tables_only.values() if r["category"] == "data_table"),
        "data_table_paths_matched": matched_tables,
        "property_name_lists_attached": attached_props,
        "non_bacchus_probe_data_assets_ignored": sorted(set(probe_da) - set(probe_da_bacchus)),
    }
    return cross


def attach_typed_representatives(representatives, typed_reps_path):
    typed, typed_sha = load_json_with_sha(typed_reps_path)
    schema = typed.get("schema")
    if schema != TYPED_REPS_SCHEMA:
        raise CensusError(
            f"Unexpected typed representatives schema {schema!r} in {typed_reps_path}; "
            f"expected {TYPED_REPS_SCHEMA!r}"
        )
    assets = typed.get("assets") or []
    by_path = {a.get("asset_path"): a for a in assets if a.get("asset_path")}
    for rep in representatives:
        p = rep["asset_path"]
        entry = by_path.get(p)
        if entry is None:
            raise CensusError(f"Typed representatives file {typed_reps_path} has no entry for {p}")
        if entry.get("error"):
            raise CensusError(f"Typed inspection failed for {p}: {entry['error']}")
        if entry.get("cooked_class") != rep["cooked_class"]:
            raise CensusError(
                f"Class mismatch for {p}: census={rep['cooked_class']!r} typed={entry.get('cooked_class')!r}"
            )
        ti = {
            "primary_export_index": entry.get("primary_export_index"),
            "primary_export_name": entry.get("primary_export_name"),
            "primary_export_property_count": entry.get("primary_export_property_count"),
            "top_level_export_count": entry.get("top_level_export_count"),
            "flags": entry.get("flags"),
            "exports": entry.get("exports") or [],
        }
        if entry.get("data_table") is not None:
            ti["data_table"] = entry["data_table"]
        rep["typed_inspection"] = ti

    provenance = {
        "schema": schema,
        "tool": typed.get("tool"),
        "cue4parse_version": typed.get("cue4parse_version"),
        "engine": typed.get("engine"),
        "mappings": typed.get("mappings"),
        "file_sha256": typed_sha,
        "loaded_assets": typed.get("loaded_assets"),
        "failed_assets": typed.get("failed_assets"),
        "assets_in_file": len(by_path),
        "note": "Typed inspection was produced by tools/ue5/data_asset_dump with a .usmap generated from the "
        "shipping executable (same mapping SHA-256 as a07's probe). It is embedded per representative under "
        "representatives[].typed_inspection.",
    }
    return provenance


def build_manifest(paks_dir, oodle_dll, probe_json=None, typed_reps=None):
    paks_dir = Path(paks_dir)
    main_utoc = paks_dir / "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"
    main_ucas = paks_dir / "PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"
    global_utoc = paks_dir / "global.utoc"
    global_ucas = paks_dir / "global.ucas"
    for p in (main_utoc, main_ucas, global_utoc, global_ucas):
        if not p.is_file():
            raise CensusError(f"Missing required IoStore file: {p}")

    oodle = OodleDecoder(oodle_dll)
    main_io = IoStoreContainer(main_utoc, main_ucas, oodle=oodle, parse_directory=True)
    global_io = IoStoreContainer(global_utoc, global_ucas, oodle=oodle, parse_directory=False)
    global_data = GlobalScriptData(global_io)

    container_header_chunks = [
        i for i, cid in enumerate(main_io.chunk_ids) if cid[11] == 6
    ]
    if len(container_header_chunks) != 1:
        raise CensusError(f"Expected exactly one ContainerHeader chunk, found {len(container_header_chunks)}")
    container_header = ContainerHeader(main_io.read_chunk(container_header_chunks[0]))
    resolver = PackageResolver(main_io, global_data, container_header)

    raw_paths = resolver.paths
    raw_bacchus_all = [p for p, _ in raw_paths if "/Bacchus/" in content_to_ue_path(p)]
    raw_bacchus_uasset = [(p, idx) for p, idx in raw_paths if "/Bacchus/" in content_to_ue_path(p) and p.endswith(".uasset")]

    # Directory inventory counts for the manifest's source section.
    bacchus_by_ext = Counter(Path(p).suffix.lower() for p, _ in raw_paths if "/Bacchus/" in content_to_ue_path(p))
    bacchus_dirs = Counter()
    for p, _ in raw_paths:
        ue = content_to_ue_path(p)
        if "/Bacchus/" in ue:
            bacchus_dirs[ue.rsplit("/", 1)[0]] += 1

    rows = []
    errors = []
    for raw_path, idx in raw_bacchus_uasset:
        ue_path = content_to_ue_path(raw_path)
        try:
            pkg = resolver.load_header(idx)
            if not pkg.exports:
                raise CensusError("package has zero exports")
            primary_idx, primary_rule, top_indices = select_primary_export(pkg, global_data, ue_path)
            e0 = pkg.exports[primary_idx]
            cls_name, cls_info = resolver.class_label(pkg, e0["class"])
            rows.append(
                {
                    "raw_path": raw_path,
                    "ue_path": ue_path,
                    "idx": idx,
                    "pkg": pkg,
                    "primary_index": primary_idx,
                    "primary_rule": primary_rule,
                    "top_level_export_count": len(top_indices),
                    "class": cls_name,
                    "class_info": cls_info,
                }
            )
        except CensusError as exc:
            errors.append({"asset_path": ue_path, "error": str(exc)})
    if errors:
        raise CensusError(f"Failed to classify {len(errors)} packages, first: {errors[0]}")

    inventory = []
    excluded = []
    class_counts = Counter()
    category_counts = Counter()
    tier_counts = Counter()
    primary_rule_counts = Counter()
    for row in rows:
        ue_path = row["ue_path"]
        pkg = row["pkg"]
        cls_name = row["class"]
        asset_name = asset_basename(ue_path)
        prefix = name_prefix_for(asset_name)
        category, tier = category_and_tier_for_class(cls_name)
        primary_rule_counts[row["primary_rule"]] += 1
        if category is None:
            if prefix is not None:
                excluded.append(
                    {
                        "asset_path": ue_path,
                        "asset_name": asset_name,
                        "name_prefix": prefix,
                        "name_prefix_hint": NAME_HINTS.get(prefix),
                        "actual_cooked_class": cls_name,
                        "chunk_index": row["idx"],
                        "chunk_bytes": main_io.chunk_ranges[row["idx"]][1],
                        "reason": "DA_/DT_/Data_/CT_ prefix looks data-like but the primary top-level export "
                        "class is not a DataAsset/DataTable-like class; excluded from the data-asset inventory.",
                    }
                )
            continue

        ei = row["primary_index"]
        e0 = pkg.exports[ei]
        main_name = pkg.export_name(ei, global_data)
        class_counts[cls_name] += 1
        category_counts[category] += 1
        tier_counts[tier] += 1
        ref_kind = (row["class_info"] or {}).get("kind")
        evidence = [
            f"primary top-level ZenPackage export[{ei}] '{main_name}' (selected by rule '{row['primary_rule']}') "
            f"has cooked class {cls_name} (class ref kind {ref_kind})",
            f"export[{ei}] public_hash=0x{e0['public_hash']:016x} payload={e0['serial_size']}B "
            f"package_flags=0x{pkg.package_flags:08x}",
        ]
        if prefix:
            evidence.append(f"asset basename prefix {prefix} -> {NAME_HINTS.get(prefix)}")
        else:
            evidence.append("asset basename has no DA_/DT_/Data_/CT_ prefix; class comes from export map")
        evidence.append(CATEGORY_EVIDENCE[category])
        if row["top_level_export_count"] != 1:
            evidence.append(f"package has {row['top_level_export_count']} top-level exports")

        inventory.append(
            {
                "asset_path": ue_path,
                "file": ue_path[len("/Game/"):] if ue_path.startswith("/Game/") else ue_path,
                "asset_name": asset_name,
                "directory": ue_path.rsplit("/", 1)[0],
                "tier": tier,
                "category": category,
                "guessed_class": cls_name,
                "cooked_class": cls_name,
                "class_confidence": "confirmed_from_cooked_export_map",
                "name_based_class_guess": name_based_class_guess(asset_name),
                "cooked_class_ref_kind": ref_kind,
                "name_prefix": prefix,
                "name_class_hint": NAME_HINTS.get(prefix) if prefix else None,
                "evidence": evidence,
                "chunk_index": row["idx"],
                "chunk_bytes": main_io.chunk_ranges[row["idx"]][1],
                "package_name": pkg.package_name(global_data),
                "primary_export_index": ei,
                "primary_export_selection_rule": row["primary_rule"],
                "top_level_export_count": row["top_level_export_count"],
                "main_export_name": main_name,
                "main_export_public_hash": f"0x{e0['public_hash']:016x}",
                "export_count": len(pkg.exports),
                "local_name_count": len(pkg.names),
                "package_flags": f"0x{pkg.package_flags:08x}",
            }
        )

    inventory.sort(key=lambda r: r["asset_path"])
    excluded.sort(key=lambda r: r["asset_path"])

    representatives = []
    for raw_path in REPRESENTATIVE_PATHS:
        if raw_path not in resolver.raw_path_to_index:
            raise CensusError(f"Representative asset not present in directory index: {raw_path}")
        representatives.append(
            representative_detail(resolver, raw_path, content_to_ue_path(raw_path))
        )

    cross_check = None
    if probe_json:
        cross_check = cross_check_and_enrich_with_probe(inventory, probe_json)

    typed_provenance = None
    if typed_reps:
        typed_provenance = attach_typed_representatives(representatives, typed_reps)
        if cross_check is not None and typed_provenance.get("mappings"):
            probe_map_sha = (cross_check.get("probe_mapping") or {}).get("usmap_sha256")
            typed_map_sha = (typed_provenance.get("mappings") or {}).get("usmap_sha256")
            if probe_map_sha and typed_map_sha and probe_map_sha != typed_map_sha:
                raise CensusError(
                    "Typed representatives were decoded with a different usmap than the a07 probe: "
                    f"{typed_map_sha} vs {probe_map_sha}"
                )

    dataasset_derived = [
        r for r in inventory if not (r["category"] == "data_table" or r["cooked_class"] == "ChooserTable")
    ]
    table_only = [
        r for r in inventory if (r["category"] == "data_table" or r["cooked_class"] == "ChooserTable")
    ]
    summary = {
        "data_asset_like_total": len(inventory),
        "gameplay_data_asset_like_total": tier_counts.get("gameplay_data", 0),
        "other_dataasset_derived_total": tier_counts.get("other_dataasset_derived", 0),
        "dataasset_derived_total": len(dataasset_derived),
        "table_only_total": len(table_only),
        "by_tier": dict(sorted(tier_counts.items())),
        "by_category": dict(sorted(category_counts.items())),
        "by_cooked_class": dict(sorted(class_counts.items())),
        "gameplay_by_cooked_class": dict(
            sorted(
                Counter(r["cooked_class"] for r in inventory if r["tier"] == "gameplay_data").items()
            )
        ),
        "by_name_prefix": dict(
            sorted(Counter(r["name_prefix"] or "(none)" for r in inventory).items())
        ),
        "primary_export_selection_rules": dict(sorted(primary_rule_counts.items())),
        "excluded_prefix_lookalikes": len(excluded),
        "representatives_inspected": len(representatives),
        "representatives_with_typed_inspection": sum(
            1 for r in representatives if r.get("typed_inspection") is not None
        ),
    }

    # Compact directory summary: only counts (full sorted directory index is
    # embedded below so every indexed path under /Game/Bacchus can be audited).
    directory_index_paths = sorted(content_to_ue_path(p) for p, _ in raw_paths)
    directory_index_bytes = json.dumps(directory_index_paths, ensure_ascii=True).encode("utf-8")

    manifest = {
        "schema": SCHEMA,
        "tool": {"name": TOOL_NAME, "version": TOOL_VERSION},
        "source": {
            "paks_dir_note": "Original cache is not committed; paths below are basenames only.",
            "main_utoc": {
                "name": main_utoc.name,
                "bytes": main_utoc.stat().st_size,
                "sha256": sha256_file(main_utoc),
            },
            "main_ucas": {
                "name": main_ucas.name,
                "bytes": main_ucas.stat().st_size,
                "sha256": sha256_file(main_ucas),
            },
            "global_utoc": {
                "name": global_utoc.name,
                "bytes": global_utoc.stat().st_size,
                "sha256": sha256_file(global_utoc),
            },
            "global_ucas": {
                "name": global_ucas.name,
                "bytes": global_ucas.stat().st_size,
                "sha256": sha256_file(global_ucas),
            },
            "main_container": main_io.summary(),
            "global_container": global_io.summary(),
            "main_container_directory_mount": main_io.directory["mount"],
            "main_container_dir_entries": main_io.directory["num_dirs"],
            "main_container_file_entries": main_io.directory["num_files"],
            "main_container_string_entries": main_io.directory["num_strings"],
            "global_name_count": len(global_data.names),
            "global_script_object_count": len(global_data.entries),
            "container_header_packages": container_header.package_count,
            "container_header_package_ids_mapped_to_paths": sum(
                1 for pid in container_header.package_ids if pid in resolver.pid_to_raw_path
            ),
            "indexed_paths_total": len(raw_paths),
            "bacchus_paths_total": len(raw_bacchus_all),
            "bacchus_paths_by_extension": dict(sorted(bacchus_by_ext.items())),
            "bacchus_uasset_packages_classified": len(rows),
            "bacchus_uasset_classification_errors": len(errors),
            "bacchus_directory_count": len(bacchus_dirs),
            "top_level_export_selection_rules": dict(sorted(primary_rule_counts.items())),
        },
        "summary": summary,
        "inventory": inventory,
        "excluded_prefix_lookalikes": excluded,
        "representatives": representatives,
        "cross_check_with_a07": cross_check,
        "typed_inspection_provenance": typed_provenance,
        "extraction_plan": extraction_plan(summary),
        "directory_index_sha256": hashlib.sha256(directory_index_bytes).hexdigest(),
        "directory_index_sorted_paths": directory_index_paths,
    }
    return manifest


def print_summary(manifest, out_path):
    s = manifest["summary"]
    src = manifest["source"]
    print(f"Wrote {out_path} ({Path(out_path).stat().st_size} bytes)")
    print(
        f"Directory index: {src['indexed_paths_total']} files; /Bacchus: {src['bacchus_paths_total']} "
        f"({src['bacchus_paths_by_extension']}); {src['bacchus_uasset_packages_classified']} uassets classified, "
        f"{src['bacchus_uasset_classification_errors']} errors"
    )
    print(
        f"DataAsset/DataTable-like: {s['data_asset_like_total']} "
        f"(gameplay_data={s['gameplay_data_asset_like_total']}, "
        f"other_dataasset_derived={s['other_dataasset_derived_total']}; "
        f"DataAsset-derived={s['dataasset_derived_total']}, table-only={s['table_only_total']})"
    )
    for k, v in s["by_tier"].items():
        print(f"  tier {k}: {v}")
    for k, v in s["by_category"].items():
        print(f"  category {k}: {v}")
    for k, v in s["by_cooked_class"].items():
        print(f"  class {k}: {v}")
    print(f"Primary export selection rules: {s['primary_export_selection_rules']}")
    print(f"Excluded prefix look-alikes: {s['excluded_prefix_lookalikes']}")
    cc = manifest.get("cross_check_with_a07")
    if cc:
        print(
            f"Cross-check a07: matched {cc['our_dataasset_derived_matched_in_probe']}/"
            f"{cc['probe_data_assets_bacchus']} Bacchus DataAssets; class mismatches={len(cc['class_mismatches'])}; "
            f"missing={len(cc['missing_from_our_inventory'])}; data tables matched={cc['data_table_paths_matched']}; "
            f"property lists attached={cc['property_name_lists_attached']}"
        )
    for rep in manifest["representatives"]:
        typed = rep.get("typed_inspection")
        print(
            f"  rep {rep['asset_name']}: class={rep['cooked_class']} primary_export={rep['primary_export_index']} "
            f"chunk={rep['chunk_bytes']}B exports={len(rep['exports'])} names={len(rep['local_names'])} "
            f"typed={'yes' if typed else 'no'}"
            + (f" typed_exports={len(typed['exports'])}" if typed else "")
        )


def build_arg_parser():
    here = Path(__file__).resolve()
    repo_root = here.parents[2]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "--paks-dir",
        default=os.environ.get(
            "DG_PAKS_DIR",
            r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks",
        ),
        help="Directory containing the shipped .utoc/.ucas containers",
    )
    ap.add_argument(
        "--oodle-dll",
        default=os.environ.get("DG_OODLE_DLL", ""),
        help="Path to oodle-data-shared.dll (or set DG_OODLE_DLL)",
    )
    ap.add_argument(
        "--out",
        default=str(repo_root / "analysis" / "gameplay" / "data_assets.json"),
        help="Output JSON manifest path",
    )
    ap.add_argument(
        "--probe-json",
        default="",
        help="Optional task a07 asset_probe.json to cross-check classes/property names against",
    )
    ap.add_argument(
        "--typed-reps",
        default="",
        help="Optional JSON from tools/ue5/data_asset_dump to embed typed representative inspection",
    )
    return ap


def main(argv=None):
    args = build_arg_parser().parse_args(argv)
    manifest = build_manifest(args.paks_dir, args.oodle_dll, args.probe_json or None, args.typed_reps or None)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print_summary(manifest, out_path)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except CensusError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)

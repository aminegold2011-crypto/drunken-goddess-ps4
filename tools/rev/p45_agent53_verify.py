#!/usr/bin/env python3
"""Independent verifier for agent-53's p45 helper slice.

Verifies, from the committed real GameUserSettings.ini captures and (in full
mode) the original shipping exe plus the p12 Python codec and p73 C++ codec:

  * capture manifest hashes / layout invariants (always, also ``--captures-only``);
  * original exe SHA-256 + PE anchors (GVAS magic/version reader/writer, save
    path and legacy-migration functions, property/enum/class strings);
  * p12 Python branch checks (vector generator check, validator, 73 unit tests);
  * p73 C++ branch checks (fixture checker, CMake/Ninja build, ctest + 4 test
    binaries, independent harness compiled against libdg_save);
  * real capture conformance of both codecs (parse, byte-exact round-trip,
    49 BCS-section keys = 16 BCS + 33 inherited UGameUserSettings keys,
    apply-unchanged byte identity, and byte identity of a deterministic change);
  * shared fixture byte identity (11 .sav files) and all INI fixture semantics;
  * INI edge-case matrix and GVAS mutation/extra-vector matrix, with documented
    and expected divergences (unexpected changes fail verification).

Usage:
    python tools/rev/p45_agent53_verify.py
    python tools/rev/p45_agent53_verify.py --out analysis/rev/p45_agent53_verification.json
    python tools/rev/p45_agent53_verify.py --captures-only --out <tmp.json>
    python tools/rev/p45_agent53_verify.py --p12-ref origin/agent-52/p12 \
        --p73-ref origin/agent-51/p73 --exe <path-to-shipping-exe> --work-dir <dir>

Exit status is 0 only when every expected check passes and no unexpected
divergence appears.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_DIR = REPO_ROOT / "tests" / "rev" / "p45_agent53_vectors"
HARNESS_SRC = REPO_ROOT / "tools" / "rev" / "p45_agent53_cpp_harness.cpp"
DEFAULT_OUT = REPO_ROOT / "analysis" / "rev" / "p45_agent53_verification.json"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_P12_REF = "origin/agent-52/p12"
DEFAULT_P73_REF = "origin/agent-51/p73"

EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_SIZE = 151393064
EXPECTED_CAPTURE_640_SHA256 = "f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7"
EXPECTED_CAPTURE_1280_SHA256 = "c9d5053983b93a91342f49416c24c2ed1115ea95cfada1afb656bd09d49fab5f"
EXPECTED_UINAV_SHA256 = "1ebb2aef795b99213497c0bf13880278651fdb5cf1a7bfc27205bd336dd1660d"

SCALABILITY_KEYS = [
    "sg.ResolutionQuality",
    "sg.ViewDistanceQuality",
    "sg.AntiAliasingQuality",
    "sg.ShadowQuality",
    "sg.GlobalIlluminationQuality",
    "sg.ReflectionQuality",
    "sg.PostProcessQuality",
    "sg.TextureQuality",
    "sg.EffectsQuality",
    "sg.FoliageQuality",
    "sg.ShadingQuality",
    "sg.LandscapeQuality",
]
SCALABILITY_VALUES = {
    "sg.ResolutionQuality": "100",
    "sg.ViewDistanceQuality": "1",
    "sg.AntiAliasingQuality": "1",
    "sg.ShadowQuality": "1",
    "sg.GlobalIlluminationQuality": "1",
    "sg.ReflectionQuality": "1",
    "sg.PostProcessQuality": "1",
    "sg.TextureQuality": "1",
    "sg.EffectsQuality": "3",
    "sg.FoliageQuality": "1",
    "sg.ShadingQuality": "1",
    "sg.LandscapeQuality": "1",
}
BCS_OBSERVED_KEYS = [
    "TextSpeedType",
    "SoundVolumeMaster",
    "SoundVolumeBGM",
    "SoundVolumeSE",
    "SoundVolumeVoice",
    "LookSensitivityMouse",
    "LookSensitivityGamepad",
    "bSpecialScreenEffect",
    "SearchFieldOfView",
    "SearchMoveSpeedPercent",
    "bInvertLookYMouse",
    "bInvertLookYGamepad",
    "MoveKeyPreset",
    "BorderlessRenderResolution",
    "bBacchusDefaultsApplied",
    "bMoveKeyPresetInitialized",
]
BCS_INHERITED_KEYS = [
    "bUseVSync",
    "bUseDynamicResolution",
    "ResolutionSizeX",
    "ResolutionSizeY",
    "LastUserConfirmedResolutionSizeX",
    "LastUserConfirmedResolutionSizeY",
    "FullscreenMode",
    "LastConfirmedFullscreenMode",
    "PreferredFullscreenMode",
    "DisplayID",
    "DisplayIndex",
    "LastUserConfirmedDisplayID",
    "LastUserConfirmedDisplayIndex",
    "Version",
    "AudioQualityLevel",
    "LastConfirmedAudioQualityLevel",
    "FrameRateLimit",
    "DynamicResolutionFrameTarget",
    "DesiredScreenWidth",
    "DesiredScreenHeight",
    "LastUserConfirmedDesiredScreenWidth",
    "LastUserConfirmedDesiredScreenHeight",
    "LastRecommendedScreenWidth",
    "LastRecommendedScreenHeight",
    "LastCPUBenchmarkResult",
    "LastGPUBenchmarkResult",
    "LastGPUBenchmarkMultiplier",
    "bUseHDRDisplayOutput",
    "bUseHDRDisplayCalibration",
    "HDRDisplayOutputNits",
    "HDRPaperWhiteNits",
    "HDRUILuminanceNits",
    "bIsHDRUILuminanceSeparate",
]
BCS_ALL_KEYS = BCS_OBSERVED_KEYS + BCS_INHERITED_KEYS
CAPTURE_SECTIONS = [
    "ScalabilityGroups",
    "/Script/Bacchus.BCS_GameUserSettings",
    "/Script/Engine.GameUserSettings",
    "/Script/Bacchus.BCS_UserSettingsSubsystem",
]
EXPECTED_BCS_SETTINGS = {
    "TextSpeedType": "Normal",
    "SoundVolumeMaster": 100,
    "SoundVolumeBGM": 100,
    "SoundVolumeSE": 100,
    "SoundVolumeVoice": 100,
    "LookSensitivityMouse": 3,
    "LookSensitivityGamepad": 3,
    "bSpecialScreenEffect": True,
    "SearchFieldOfView": 80,
    "SearchMoveSpeedPercent": 100,
    "bInvertLookYMouse": False,
    "bInvertLookYGamepad": False,
    "MoveKeyPreset": "WASD",
    "BorderlessRenderResolution": [0, 0],
    "DialogueTextSpeedScale": 1.0,
    "bDialogueIgnoreUserTextSpeed": False,
    "bBacchusDefaultsApplied": True,
    "bMoveKeyPresetInitialized": True,
}
EXPECTED_DIFF_1280 = {
    35: ("ResolutionSizeX=640", "ResolutionSizeX=853"),
    36: ("ResolutionSizeY=360", "ResolutionSizeY=640"),
    37: ("LastUserConfirmedResolutionSizeX=640", "LastUserConfirmedResolutionSizeX=853"),
    38: ("LastUserConfirmedResolutionSizeY=360", "LastUserConfirmedResolutionSizeY=640"),
}

# PE anchors verified directly from the shipping build.
ANCHORS = [
    (
        "gvas_reader_magic_cmp",
        0x142890283,
        "817c245047564153",
        "cmp dword ptr [rsp+0x50], 0x53415647 ('GVAS' LE)",
    ),
    (
        "gvas_reader_file_version_cmp",
        0x1428902F1,
        "837c245403",
        "cmp dword ptr [rsp+0x54], 3 (GVAS FileVersion gate)",
    ),
    (
        "gvas_reader_magic_cmp_2",
        0x142890768,
        "817c2460475641537411",
        "cmp dword ptr [rsp+0x60], 0x53415647; je +0x11",
    ),
    (
        "gvas_writer_magic_store",
        0x14289AE36,
        "c744242047564153",
        "mov dword ptr [rsp+0x20], 0x53415647 ('GVAS' LE)",
    ),
    (
        "gvas_writer_file_version_store",
        0x14289AE3E,
        "c744242403000000",
        "mov dword ptr [rsp+0x24], 3 (GVAS FileVersion write)",
    ),
    (
        "gvas_writer_magic_store_2",
        0x1428B074B,
        "c744245047564153",
        "mov dword ptr [rsp+0x50], 0x53415647 ('GVAS' LE)",
    ),
    (
        "gvas_writer_file_version_store_2",
        0x1428B0753,
        "c744245403000000",
        "mov dword ptr [rsp+0x54], 3 (GVAS FileVersion write)",
    ),
    (
        "save_path_function_entry",
        0x1461B1090,
        "48895c2408555657488d6c24b9",
        "MySaveModule path helper entry (LOCALAPPDATA path composition)",
    ),
    (
        "save_migration_function_entry",
        0x1461B0CF0,
        "4055415441564157488d6c24f8",
        "legacy save migration function entry (LocalLow legacy *.sav scan)",
    ),
]
RIP_REFS = [
    ("path_helper", 0x1461B10B9, 0x1474C7A78, "LOCALAPPDATA"),
    ("path_helper", 0x1461B10CC, 0x147E4D1E0, "DrunkenGoddessReflux"),
    ("path_helper", 0x1461B10FC, 0x146939DA8, ".."),
    ("path_helper", 0x1461B1112, 0x1474C7AD0, "LocalLow"),
    ("path_helper", 0x1461B112A, 0x14793B368, "AllianceArts"),
    ("path_helper", 0x1461B113C, 0x147936A30, "PUKEY_GODDESS_SHOT_TRICK"),
    ("path_helper", 0x1461B1156, 0x147E4D210, "%s.sav"),
    ("migration", 0x1461B0D95, 0x146939DA8, ".."),
    ("migration", 0x1461B0DA0, 0x1474C7AD0, "LocalLow"),
    ("migration", 0x1461B0DAB, 0x14793B368, "AllianceArts"),
    ("migration", 0x1461B0E74, 0x14705FAD0, "*.sav"),
]
ASCII_STRINGS = [
    (0x1478D28D8, "TextSpeedType"),
    (0x1478D28E8, "SoundVolumeMaster"),
    (0x1478D2900, "SoundVolumeBGM"),
    (0x1478D2910, "SoundVolumeSE"),
    (0x1478D2960, "SoundVolumeVoice"),
    (0x1478D2988, "LookSensitivityMouse"),
    (0x1478D29A0, "LookSensitivityGamepad"),
    (0x1478D2A20, "bSpecialScreenEffect"),
    (0x1478A5413, "SearchFieldOfView"),
    (0x1478A5943, "SearchMoveSpeedPercent"),
    (0x1478D2A68, "bInvertLookYMouse"),
    (0x1478D2AC0, "bInvertLookYGamepad"),
    (0x14789FAEC, "MoveKeyPreset"),
    (0x1478D2AE8, "BorderlessRenderResolution"),
    (0x1478D2B08, "DialogueTextSpeedScale"),
    (0x1478D2B78, "bDialogueIgnoreUserTextSpeed"),
    (0x1478D2C30, "bBacchusDefaultsApplied"),
    (0x1478D2CC8, "bMoveKeyPresetInitialized"),
    (0x1478F5510, "EBCS_TextSpeedType_Slow"),
    (0x1478F5528, "EBCS_TextSpeedType_Normal"),
    (0x1478F5548, "EBCS_TextSpeedType_Fast"),
    (0x1478F5570, "EBCS_TextSpeedType_Maximum"),
    (0x14789F720, "EBCS_Difficulty::Normal"),
    (0x14789F738, "EBCS_Difficulty::Hard"),
    (0x146956150, "GameUserSettings"),
    (0x146955E74, ".ini"),
    (0x146EEC070, "/Script/Engine.GameUserSettings"),
    (0x146CA5798, "GameUserSettingsClassName"),
    (0x1476170E7, "SystemData"),
]
UTF16_STRINGS = [
    (0x1478D45D2, "BCS_GameUserSettings"),
    (0x1475557B0, "/Script/Bacchus.BCS_UserSettingsSubsystem"),
    (0x147555870, "LastWindowTitle"),
    (0x147E4D268, "MySaveModule"),
    (0x14754FFA0, "SaveGameSystemModule"),
    (0x14692B208, "GameData"),
    (0x147919C08, "ChallengeData"),
    (0x147617116, "SystemData"),
    (0x1478FBED2, "BCS_PlayerProgressSubsystem"),
    (0x146EEC090, "GameUserSettingsClassName"),
]
ABSENT_STRINGS = [
    "EBCS_Difficulty_Normal",
    "EBCS_Difficulty_Hard",
    "TextFieldSpeed",
    "GameUserSettings.ini",
    "Saved/Config",
    "Config/Windows",
]

P12_TO_CANON = {
    "INVALID_ENVELOPE": "InvalidEnvelope",
    "UNSUPPORTED_VERSION": "UnsupportedVersion",
    "PARSE_ERROR": "ParseError",
    "KIND_MISMATCH": "KindMismatch",
    "VALIDATION_FAILED": "ValidationFailed",
}

# INI edge-case divergences between p12 (strict) and p73 (host loader).
# Each entry records the exact observed behavior; any change fails verification.
KNOWN_INI_DIVERGENCES = {
    "bom": {
        "p12": {"parse_ok": False},
        "p73": {"parse_ok": True, "typed_ok": True},
        "summary": "p12 rejects UTF-8 BOM; p73 accepts it and round-trips bytes",
    },
    "bool_1": {
        "p12": {"parse_ok": True, "typed_ok": False},
        "p73": {"parse_ok": True, "typed_ok": True, "bSpecialScreenEffect": True},
        "summary": "p12 requires True/False; p73 also accepts 1/0",
    },
    "bool_0": {
        "p12": {"parse_ok": True, "typed_ok": False},
        "p73": {"parse_ok": True, "typed_ok": True, "bSpecialScreenEffect": False},
        "summary": "p12 requires True/False; p73 also accepts 1/0",
    },
    "vec_spaces": {
        "p12": {"parse_ok": True, "typed_ok": False},
        "p73": {"parse_ok": True, "typed_ok": True, "BorderlessRenderResolution": [0, 0]},
        "summary": "p12 requires canonical (X=int,Y=int); p73 allows whitespace",
    },
    "vec_lower": {
        "p12": {"parse_ok": True, "typed_ok": False},
        "p73": {"parse_ok": True, "typed_ok": True, "BorderlessRenderResolution": [5, 7]},
        "summary": "p12 requires uppercase X=/Y=; p73 also accepts lowercase x=/y=",
    },
    "invalid_utf8": {
        "p12": {"parse_ok": False},
        "p73": {"parse_ok": True, "typed_ok": True},
        "summary": "p12 validates UTF-8; p73 operates on raw bytes without UTF-8 validation",
    },
}

# GVAS matrix divergences (p12 strict vs p73 loader).
EXPECTED_GVAS_ERROR_CODE_DIVERGENCES = {
    "class_unknown": ("KindMismatch", "UnknownClass"),
}
EXPECTED_GVAS_TYPED_ROUNDTRIP_DIVERGENCES = {
    "leading_byte_1": "p73 typed save canonicalizes class_leading_byte to 0",
    "trailer_nonzero": "p73 typed save canonicalizes 4-byte trailer to 00 00 00 00",
}
EXPECTED_TOLERANT_ONLY_ACCEPTS = {
    "file_version_4",
    "file_version_65",
    "fixture_file_version4",
    "ue4_521",
    "ue5_1017",
}

SHARED_SAV_NAMES = [
    "bcs_savegame_default.sav",
    "bcs_savegame_file_version4.sav",
    "bcs_savegame_future_data_version.sav",
    "bcs_savegame_map_int_int.sav",
    "bcs_savegame_map_name_int.sav",
    "bcs_savegame_scalars.sav",
    "bcs_savegame_search_state.sav",
    "bcs_savegame_soul_array.sav",
    "bcs_savegame_unknown_field.sav",
    "bcs_system_culture.sav",
    "bcs_system_default.sav",
]
SHARED_SAV_PINNED = {
    "bcs_savegame_default.sav": "f447f99c8a5871bb38bd039d4cbe1739dd5390f5cfc137536fefaa62086a5fb2",
    "bcs_savegame_file_version4.sav": "37655aea99ace9fc2e7f33651e1d9986cfd025cccabbd46581992a436e2128de",
    "bcs_savegame_future_data_version.sav": "908d832592b96003fbc0617b80bd45a00bbbe919ea6878a1a2d074630518e343",
    "bcs_savegame_map_int_int.sav": "a2236f0945be8f70a9bc045b351d531922bb8d4bbc4a43a00c8b6af860e634e4",
    "bcs_savegame_map_name_int.sav": "128b69d5679e1c5a4e0af62eda892b24c6f80688f14acb1ee0cc54f412d4650e",
    "bcs_savegame_scalars.sav": "1b01c3b02731f161bbe8987b8f4871c69084c80b17c807d8910212870a8bf2be",
    "bcs_savegame_search_state.sav": "f86d2d3be313ff9e3faa4258ca9bcd5892d34301640d8460e176ba08bba5d2ce",
    "bcs_savegame_soul_array.sav": "6fda7192c88bef905328602a61baabc5d77a6cc6a33f9855bbbde4534204f92e",
    "bcs_savegame_unknown_field.sav": "18063dfa9c5b2ffd0186a548e32919bc62aa7f29e086c0e446926fc7d4218b0c",
    "bcs_system_culture.sav": "d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071",
    "bcs_system_default.sav": "4bc2ebdeb2ec01d3b429e6a065b3fe0643d79061bf44d115fc489a2f55824b2a",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canon_p12_code(code: str) -> str:
    return P12_TO_CANON.get(code, code)


def norm_enum(value: Any) -> Any:
    if isinstance(value, str):
        if "::" in value:
            return value.rsplit("::", 1)[-1]
        if "_" in value:
            return value.rsplit("_", 1)[-1]
    return value


def norm_settings(values: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in values.items():
        if key == "TextSpeedType":
            out[key] = norm_enum(value)
        elif key == "BorderlessRenderResolution":
            out[key] = [int(x) for x in value]
        elif key == "DialogueTextSpeedScale":
            out[key] = round(float(value), 9)
        else:
            out[key] = value
    return out


def settings_match(a: dict[str, Any], b: dict[str, Any]) -> bool:
    na, nb = norm_settings(a), norm_settings(b)
    if set(na) != set(nb):
        return False
    for key in na:
        if na[key] != nb[key]:
            return False
    return True


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, sort_keys=False, ensure_ascii=True) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


class Verification:
    def __init__(self) -> None:
        self.failures: list[str] = []
        self.commands: list[str] = []
        self.start = time.time()

    def check(self, cond: bool, msg: str) -> bool:
        if not cond:
            self.failures.append(msg)
        return bool(cond)

    def run(
        self,
        cmd: list[str],
        cwd: Path | None = None,
        timeout: int = 600,
        text: bool = True,
    ) -> subprocess.CompletedProcess:
        self.commands.append(
            (str(cwd) + " :: " if cwd else "") + " ".join(str(c) for c in cmd)
        )
        try:
            if text:
                return subprocess.run(
                    [str(c) for c in cmd],
                    cwd=str(cwd) if cwd else None,
                    capture_output=True,
                    text=True,
                    errors="replace",
                    timeout=timeout,
                )
            return subprocess.run(
                [str(c) for c in cmd],
                cwd=str(cwd) if cwd else None,
                capture_output=True,
                timeout=timeout,
            )
        except Exception as exc:  # noqa: BLE001
            return subprocess.CompletedProcess(
                [str(c) for c in cmd], 127, "", f"exception: {exc!r}"
            )


def parse_pe_sections(data: bytes) -> dict[str, Any]:
    if data[:2] != b"MZ":
        raise ValueError("missing MZ")
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off : pe_off + 4] != b"PE\0\0":
        raise ValueError("missing PE signature")
    machine, nsec = struct.unpack_from("<HH", data, pe_off + 4)
    opt_size = struct.unpack_from("<H", data, pe_off + 20)[0]
    opt_off = pe_off + 24
    magic = struct.unpack_from("<H", data, opt_off)[0]
    if magic != 0x20B:
        raise ValueError(f"not PE32+ (magic={magic:#x})")
    image_base = struct.unpack_from("<Q", data, opt_off + 24)[0]
    sec_off = opt_off + opt_size
    sections = []
    for i in range(nsec):
        off = sec_off + i * 40
        name = data[off : off + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", data, off + 8)
        sections.append(
            {
                "name": name,
                "virtual_address": vaddr,
                "virtual_size": vsize,
                "raw_size": rsize,
                "raw_pointer": rptr,
            }
        )
    return {
        "machine": machine,
        "image_base": image_base,
        "sections": sections,
    }


def va_to_off(pe: dict[str, Any], va: int) -> int | None:
    rva = va - pe["image_base"]
    for sec in pe["sections"]:
        span = max(sec["virtual_size"], sec["raw_size"])
        if sec["virtual_address"] <= rva < sec["virtual_address"] + span:
            delta = rva - sec["virtual_address"]
            if delta >= sec["raw_size"]:
                return None
            return sec["raw_pointer"] + delta
    return None


def verify_exe(v: Verification, exe: Path) -> dict[str, Any]:
    out: dict[str, Any] = {"path": str(exe), "exists": exe.is_file()}
    if not v.check(exe.is_file(), f"exe not found: {exe}"):
        out["status"] = "fail"
        return out
    data = exe.read_bytes()
    out["size_bytes"] = len(data)
    out["sha256"] = sha256_bytes(data)
    v.check(len(data) == EXPECTED_EXE_SIZE, f"exe size {len(data)} != {EXPECTED_EXE_SIZE}")
    v.check(
        out["sha256"] == EXPECTED_EXE_SHA256,
        f"exe sha256 {out['sha256']} != {EXPECTED_EXE_SHA256}",
    )
    pe = parse_pe_sections(data)
    out["image_base"] = f"0x{pe['image_base']:x}"
    out["pe_sections"] = pe["sections"]
    v.check(pe["image_base"] == 0x140000000, "unexpected image base")
    text_sec = next(s for s in pe["sections"] if s["name"] == ".text")
    rdata_sec = next(s for s in pe["sections"] if s["name"] == ".rdata")
    out["text_section"] = text_sec
    out["rdata_section"] = rdata_sec

    anchor_rows = []
    for name, va, expected_hex, meaning in ANCHORS:
        off = va_to_off(pe, va)
        got = data[off : off + len(expected_hex) // 2] if off is not None else b""
        ok = got.hex() == expected_hex
        v.check(ok, f"anchor {name} @0x{va:x}: got {got.hex()} expected {expected_hex}")
        anchor_rows.append(
            {
                "name": name,
                "va": f"0x{va:x}",
                "expected_hex": expected_hex,
                "observed_hex": got.hex(),
                "meaning": meaning,
                "ok": ok,
            }
        )
    out["anchors"] = anchor_rows

    ref_rows = []
    for group, va, target_va, expected_str in RIP_REFS:
        off = va_to_off(pe, va)
        ok = False
        observed_target = None
        observed_str = None
        if off is not None:
            b = data[off : off + 7]
            if len(b) == 7 and b[0] in (0x48, 0x4C) and b[1] == 0x8D and (b[2] & 0xC7) == 0x05:
                disp = struct.unpack_from("<i", b, 3)[0]
                target = va + 7 + disp
                observed_target = target
                toff = va_to_off(pe, target)
                if toff is not None:
                    # The shipping engine stores these path fragments as
                    # null-terminated UTF-16LE strings in .rdata.
                    end = toff
                    while end + 1 < len(data) and data[end : end + 2] != b"\0\0":
                        end += 2
                    if end + 1 < len(data):
                        observed_str = data[toff:end].decode("utf-16le", "replace")
                        ok = target == target_va and observed_str == expected_str
        observed_hex = f"0x{observed_target:x}" if observed_target is not None else "None"
        v.check(
            ok,
            f"rip ref {group} @0x{va:x} -> {observed_hex} {observed_str!r}, "
            f"expected 0x{target_va:x} {expected_str!r}",
        )
        ref_rows.append(
            {
                "group": group,
                "instruction_va": f"0x{va:x}",
                "expected_target_va": f"0x{target_va:x}",
                "observed_target_va": f"0x{observed_target:x}" if observed_target else None,
                "string": expected_str,
                "observed_string": observed_str,
                "ok": ok,
            }
        )
    out["rip_refs"] = ref_rows

    ascii_rows = []
    for va, expected_str in ASCII_STRINGS:
        off = va_to_off(pe, va)
        raw = data[off : off + len(expected_str) + 1] if off is not None else b""
        ok = raw == expected_str.encode("ascii") + b"\0"
        v.check(ok, f"ASCII string @0x{va:x}: got {raw[:64]!r}, expected {expected_str!r}")
        ascii_rows.append(
            {"va": f"0x{va:x}", "text": expected_str, "observed": raw[:80].decode("ascii", "replace"), "ok": ok}
        )
    out["ascii_strings"] = ascii_rows

    utf16_rows = []
    for va, expected_str in UTF16_STRINGS:
        off = va_to_off(pe, va)
        expected = expected_str.encode("utf-16le") + b"\0\0"
        raw = data[off : off + len(expected)] if off is not None else b""
        ok = raw == expected
        v.check(
            ok,
            f"UTF-16 string @0x{va:x}: got {raw[:80].hex()}, expected {expected_str!r}",
        )
        utf16_rows.append(
            {"va": f"0x{va:x}", "text": expected_str, "observed_hex_prefix": raw[:80].hex(), "ok": ok}
        )
    out["utf16_strings"] = utf16_rows

    absent_rows = []
    for text in ABSENT_STRINGS:
        a_count = data.count(text.encode("ascii"))
        u_count = data.count(text.encode("utf-16le"))
        ok = a_count == 0 and u_count == 0
        v.check(ok, f"string {text!r} should be absent but ascii={a_count} utf16={u_count}")
        absent_rows.append({"text": text, "ascii_count": a_count, "utf16_count": u_count, "ok": ok})
    out["absent_strings"] = absent_rows
    out["status"] = "pass" if all(
        r.get("ok", True)
        for group in (anchor_rows, ref_rows, ascii_rows, utf16_rows, absent_rows)
        for r in group
    ) else "fail"
    return out


def verify_captures(v: Verification) -> dict[str, Any]:
    out: dict[str, Any] = {"vectors_dir": str(VECTORS_DIR), "files": {}}
    manifest_path = VECTORS_DIR / "manifest.json"
    v.check(manifest_path.is_file(), "manifest.json missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    out["manifest_schema"] = manifest.get("schema")
    v.check(
        manifest.get("schema") == "p45_agent53_capture_manifest_v1",
        "unexpected manifest schema",
    )
    prov = manifest.get("provenance", {})
    v.check(prov.get("exe_sha256") == EXPECTED_EXE_SHA256, "manifest exe sha mismatch")
    v.check(prov.get("exe_size_bytes") == EXPECTED_EXE_SIZE, "manifest exe size mismatch")

    def parse_kv_file(raw: bytes) -> dict[str, Any]:
        lines = raw.split(b"\r\n")
        trailing = lines[-1] == b""
        logical = lines[:-1] if trailing else lines
        sections: list[dict[str, Any]] = []
        current: dict[str, Any] | None = None
        kv: list[tuple[str, str]] = []
        blanks = 0
        comments = 0
        for idx, line_b in enumerate(logical, 1):
            line = line_b.decode("utf-8")
            if line == "":
                blanks += 1
            elif line.startswith(";") or line.startswith("#"):
                comments += 1
            elif line.startswith("[") and line.endswith("]"):
                if current is not None:
                    current["keys"] = kv
                    sections.append(current)
                current = {"name": line[1:-1], "header_line": idx, "keys": []}
                kv = []
            else:
                if current is None:
                    raise ValueError(f"key outside section at line {idx}")
                key, sep, value = line.partition("=")
                if not sep:
                    raise ValueError(f"malformed line {idx}: {line!r}")
                kv.append((key, value))
        if current is not None:
            current["keys"] = kv
            sections.append(current)
        return {
            "lines": [x.decode("utf-8") for x in logical],
            "logical_line_count": len(logical),
            "trailing_crlf": trailing,
            "blank_line_count": blanks,
            "comment_line_count": comments,
            "section_names": [s["name"] for s in sections],
            "sections": sections,
        }

    for name in (
        "capture_640x360_GameUserSettings.ini",
        "capture_1280x720_GameUserSettings.ini",
        "capture_UINavigation.ini",
    ):
        path = VECTORS_DIR / name
        ok = v.check(path.is_file(), f"missing capture {name}")
        if not ok:
            continue
        raw = path.read_bytes()
        meta = manifest["files"][name]
        digest = sha256_bytes(raw)
        v.check(digest == meta["sha256"], f"{name} sha256 {digest} != manifest")
        v.check(len(raw) == meta["bytes"], f"{name} bytes {len(raw)} != manifest")
        v.check(not raw.startswith(b"\xef\xbb\xbf"), f"{name} unexpectedly has UTF-8 BOM")
        v.check(b"\r\n" in raw and raw.endswith(b"\r\n"), f"{name} not CRLF-terminated")
        parsed = parse_kv_file(raw)
        rec: dict[str, Any] = {
            "bytes": len(raw),
            "sha256": digest,
            "logical_line_count": parsed["logical_line_count"],
            "section_names": [s["name"] for s in parsed["sections"]],
            "first_line": parsed["lines"][0],
        }
        if name.startswith("capture_UINavigation"):
            v.check(digest == EXPECTED_UINAV_SHA256, "UINavigation sha mismatch")
            v.check(len(raw) == 9060, "UINavigation size mismatch")
            v.check(parsed["logical_line_count"] == 5, "UINavigation line count != 5")
            v.check(
                parsed["lines"][0] == ";METADATA=(Diff=true, UseCommands=true)",
                "UINavigation metadata header mismatch",
            )
            v.check(
                parsed["section_names"]
                == ["/Script/UINavigation.UINavDefaultInputSettings"],
                "UINavigation section mismatch",
            )
            v.check(
                len(parsed["sections"][0]["keys"]) == 2,
                "UINavigation key count != 2",
            )
            rec["key_count"] = len(parsed["sections"][0]["keys"])
            out["files"][name] = rec
            continue

        expected_sha = (
            EXPECTED_CAPTURE_640_SHA256
            if "640x360" in name
            else EXPECTED_CAPTURE_1280_SHA256
        )
        v.check(digest == expected_sha, f"{name} unpinned sha {digest}")
        v.check(len(raw) == 1932, f"{name} size != 1932")
        v.check(parsed["logical_line_count"] == 72, f"{name} logical lines != 72")
        v.check(parsed["blank_line_count"] == 4, f"{name} blank lines != 4")
        v.check(parsed["comment_line_count"] == 1, f"{name} comments != 1")
        v.check(
            parsed["lines"][0] == ";METADATA=(Diff=true, UseCommands=true)",
            f"{name} metadata header mismatch",
        )
        v.check(parsed["section_names"] == CAPTURE_SECTIONS, f"{name} sections mismatch")
        secs = {s["name"]: s for s in parsed["sections"]}
        scal = secs["ScalabilityGroups"]["keys"]
        v.check([k for k, _ in scal] == SCALABILITY_KEYS, f"{name} scalability key order mismatch")
        v.check(
            {k: val for k, val in scal} == SCALABILITY_VALUES,
            f"{name} scalability values mismatch",
        )
        bcs = secs["/Script/Bacchus.BCS_GameUserSettings"]["keys"]
        v.check([k for k, _ in bcs] == BCS_ALL_KEYS, f"{name} BCS section 49-key order mismatch")
        v.check(len(BCS_OBSERVED_KEYS) == 16 and len(BCS_INHERITED_KEYS) == 33, "constant split")
        bcs_map = dict(bcs)
        v.check(bcs_map.get("TextSpeedType") == "EBCS_TextSpeedType_Normal", "TextSpeedType mismatch")
        v.check(bcs_map.get("SoundVolumeMaster") == "100", "SoundVolumeMaster mismatch")
        v.check(bcs_map.get("bSpecialScreenEffect") == "True", "bSpecialScreenEffect mismatch")
        v.check(bcs_map.get("BorderlessRenderResolution") == "(X=0,Y=0)", "resolution IntPoint mismatch")
        v.check(bcs_map.get("bBacchusDefaultsApplied") == "True", "defaults flag mismatch")
        v.check(bcs_map.get("bMoveKeyPresetInitialized") == "True", "preset flag mismatch")
        v.check(bcs_map.get("Version") == "5", "Version!=5")
        v.check(bcs_map.get("DisplayID") == "", "DisplayID not empty")
        v.check(bcs_map.get("LastUserConfirmedDisplayID") == "", "LastUserConfirmedDisplayID not empty")
        v.check(bcs_map.get("FrameRateLimit") == "30.000000", "FrameRateLimit mismatch")
        v.check(bcs_map.get("HDRPaperWhiteNits") == "203.000000", "HDRPaperWhiteNits mismatch")
        v.check(bcs_map.get("HDRUILuminanceNits") == "203.000000", "HDRUILuminanceNits mismatch")
        v.check(
            "DialogueTextSpeedScale" not in bcs_map and "bDialogueIgnoreUserTextSpeed" not in bcs_map,
            "GVAS-only settings keys unexpectedly present in capture INI",
        )
        eng = secs["/Script/Engine.GameUserSettings"]["keys"]
        v.check(eng == [("bUseDesiredScreenHeight", "False")], "Engine.GameUserSettings section mismatch")
        sub = secs["/Script/Bacchus.BCS_UserSettingsSubsystem"]["keys"]
        v.check(
            sub == [("LastWindowTitle", "Drunken Goddess Reflux")],
            "BCS_UserSettingsSubsystem section mismatch",
        )
        rec.update(
            {
                "scalability_key_count": len(scal),
                "bcs_section_key_count": len(bcs),
                "bcs_observed_key_count": len(BCS_OBSERVED_KEYS),
                "bcs_inherited_engine_key_count": len(BCS_INHERITED_KEYS),
                "inherited_key_order": [k for k, _ in bcs[16:]],
                "resolution_size": [bcs_map["ResolutionSizeX"], bcs_map["ResolutionSizeY"]],
            }
        )
        out["files"][name] = rec

    if "capture_640x360_GameUserSettings.ini" in out["files"] and (
        "capture_1280x720_GameUserSettings.ini" in out["files"]
    ):
        a = (VECTORS_DIR / "capture_640x360_GameUserSettings.ini").read_bytes().split(b"\r\n")
        b = (VECTORS_DIR / "capture_1280x720_GameUserSettings.ini").read_bytes().split(b"\r\n")
        diffs = []
        for i, (x, y) in enumerate(zip(a, b), 1):
            if x != y:
                diffs.append((i, x.decode(), y.decode()))
        v.check(len(a) == len(b), "640/1280 line count differs")
        v.check(
            [(i, x, y) for i, x, y in diffs] == [(i, x, y) for i, (x, y) in sorted(EXPECTED_DIFF_1280.items())],
            f"640 vs 1280 diff mismatch: {diffs}",
        )
        out["diff_640_vs_1280"] = [
            {"line": i, "from": x, "to": y} for i, x, y in diffs
        ]
    out["status"] = "pass" if not v.failures else "fail"
    return out


def git_bytes(repo: Path, args: list[str]) -> bytes:
    cp = subprocess.run(
        ["git", "-C", str(repo)] + args, capture_output=True, check=True
    )
    return cp.stdout


def extract_ref(repo: Path, ref: str, dest: Path) -> str:
    commit = git_bytes(repo, ["rev-parse", ref + "^{commit}"]).decode().strip()
    archive = git_bytes(repo, ["archive", "--format=tar", ref])
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tf:
        try:
            tf.extractall(dest, filter="data")
        except TypeError:  # Python < 3.12
            tf.extractall(dest)
    return commit


def load_p12(p12_root: Path):
    tools = p12_root / "tools" / "gameplay"
    path = tools / "bcs_save_codec.py"
    spec = importlib.util.spec_from_file_location("bcs_save_codec_p45", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def p12_verify(v: Verification, p12_root: Path) -> dict[str, Any]:
    out: dict[str, Any] = {"root": str(p12_root)}
    checks = [
        ("gen_save_vectors", [sys.executable, "tools/gameplay/gen_save_vectors.py", "--check"]),
        ("validate_save_format", [sys.executable, "tools/gameplay/validate_save_format.py"]),
        ("unittest", [sys.executable, "tests/gameplay/test_bcs_save_codec.py"]),
    ]
    for name, cmd in checks:
        cp = v.run(cmd, cwd=p12_root, timeout=300)
        v.check(cp.returncode == 0, f"p12 {name} failed rc={cp.returncode}: {cp.stderr[-300:]}")
        text = (cp.stdout or "") + (cp.stderr or "")
        rec: dict[str, Any] = {"returncode": cp.returncode, "tail": text.strip().splitlines()[-6:]}
        if name == "gen_save_vectors":
            m = re.search(
                r"(\d+) vectors \+ manifest\.json checked, (\d+) failure\(s\), pinned spec hashes (\d+)/(\d+) match",
                text,
            )
            v.check(m is not None, "p12 gen_save_vectors summary line missing")
            if m:
                rec.update(
                    {
                        "vectors_checked": int(m.group(1)),
                        "failures": int(m.group(2)),
                        "pinned_hashes_match": int(m.group(3)),
                        "pinned_hashes_total": int(m.group(4)),
                    }
                )
                v.check(int(m.group(1)) == 20, "p12 vectors checked != 20")
                v.check(int(m.group(2)) == 0, "p12 vector failures != 0")
                v.check(m.group(3) == m.group(4) == "11", "p12 pinned spec hashes != 11/11")
        elif name == "validate_save_format":
            m = re.search(r"(\d+) vectors checked \((\d+) bytes\)", text)
            sha = re.search(r"analysis sha256 ([0-9a-f]{64})", text)
            v.check(m is not None and sha is not None, "p12 validate summary line missing")
            if m:
                rec["vectors_checked"] = int(m.group(1))
                rec["vectors_bytes"] = int(m.group(2))
                v.check(rec["vectors_checked"] == 20, "p12 validate vectors != 20")
            if sha:
                rec["analysis_sha256"] = sha.group(1)
            v.check("matches schema + builder" in text, "p12 validate schema check missing")
        elif name == "unittest":
            m = re.search(r"Ran (\d+) tests?", text)
            v.check(m is not None, "p12 unittest Ran line missing")
            if m:
                rec["tests_run"] = int(m.group(1))
                v.check(rec["tests_run"] == 73, "p12 unittest count != 73")
            v.check(re.search(r"(?m)^OK\s*$", text) is not None, "p12 unittest not OK")
        out[name] = rec
    module = load_p12(p12_root)
    out["module_functions_present"] = all(
        hasattr(module, n)
        for n in (
            "IniDocument",
            "settings_from_ini",
            "apply_settings_to_ini",
            "load_typed",
            "save_typed",
            "DEFAULT_POLICY",
            "ORIGINAL_TOLERANT_POLICY",
            "windows_settings_path",
            "windows_save_root",
            "windows_legacy_save_root",
            "legacy_save_candidates",
            "slot_path",
        )
    )
    v.check(out["module_functions_present"], "p12 expected API missing")
    return out


def p73_verify(v: Verification, p73_root: Path, work_dir: Path, cxx_arg: str) -> dict[str, Any]:
    out: dict[str, Any] = {"root": str(p73_root)}
    cp = v.run(
        [sys.executable, "tools/save/gen_bcs_fixtures.py", "--check"],
        cwd=p73_root,
        timeout=120,
    )
    v.check(cp.returncode == 0, f"p73 fixture check failed rc={cp.returncode}: {cp.stderr[-300:]}")
    text = (cp.stdout or "") + (cp.stderr or "")
    ok_lines = [ln for ln in text.splitlines() if ln.startswith("OK ")]
    m = re.search(r"(\d+) fixtures \(checked\), (\d+) failure\(s\)", text)
    v.check(m is not None, "p73 fixture summary missing")
    out["fixture_check"] = {
        "returncode": cp.returncode,
        "fixtures_ok_lines": len(ok_lines),
        "summary": m.group(0) if m else None,
        "failures": int(m.group(2)) if m else None,
    }
    if m:
        v.check(int(m.group(1)) == 14, "p73 fixtures checked != 14")
        v.check(int(m.group(2)) == 0, "p73 fixture failures != 0")
    v.check(len(ok_lines) == 14, "p73 fixture OK lines != 14")

    cmake = shutil.which("cmake")
    ctest = shutil.which("ctest")
    ninja = shutil.which("ninja")
    cxx = shutil.which(cxx_arg) or shutil.which("g++") or shutil.which("clang++")
    out["tools"] = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "cmake": cmake,
        "ctest": ctest,
        "ninja": ninja,
        "cxx": cxx,
    }
    if cmake:
        out["cmake_version"] = v.run([cmake, "--version"]).stdout.splitlines()[0]
    if cxx:
        out["cxx_version"] = v.run([cxx, "--version"]).stdout.splitlines()[0]
    if ninja:
        out["ninja_version"] = v.run([ninja, "--version"]).stdout.splitlines()[0]
    v.check(bool(cmake and ctest and cxx), "missing cmake/ctest/C++ compiler for p73 build")
    if not (cmake and ctest and cxx):
        out["status"] = "fail"
        return out

    build = work_dir / "p73_build"
    configure = [
        cmake,
        "-S",
        str(p73_root / "src" / "save"),
        "-B",
        str(build),
        "-DCMAKE_BUILD_TYPE=Release",
        "-DDG_SAVE_BUILD_TESTS=ON",
        f"-DCMAKE_CXX_COMPILER={cxx}",
    ]
    if ninja:
        configure += ["-G", "Ninja"]
    cp = v.run(configure, timeout=300)
    v.check(cp.returncode == 0, f"p73 cmake configure failed: {cp.stderr[-500:]}")
    cp = v.run([cmake, "--build", str(build)], timeout=600)
    v.check(cp.returncode == 0, f"p73 cmake build failed: {(cp.stdout + cp.stderr)[-800:]}")
    out["build_returncode"] = cp.returncode

    cp = v.run([ctest, "--test-dir", str(build), "--output-on-failure", "-C", "Release"], timeout=300)
    ctest_text = (cp.stdout or "") + (cp.stderr or "")
    v.check(cp.returncode == 0, f"p73 ctest failed rc={cp.returncode}")
    m = re.search(r"(\d+)% tests passed, (\d+) tests failed out of (\d+)", ctest_text)
    v.check(m is not None, "p73 ctest summary missing")
    out["ctest"] = {
        "returncode": cp.returncode,
        "percent": int(m.group(1)) if m else None,
        "failed": int(m.group(2)) if m else None,
        "total": int(m.group(3)) if m else None,
    }
    if m:
        v.check(m.group(1) == "100" and m.group(2) == "0" and m.group(3) == "4", "p73 ctest not 4/4 pass")

    suffix = ".exe" if os.name == "nt" else ""
    test_rows = []
    for target in ("dg_save_tests", "dg_save_tests_ps4sim", "dg_save_bcs_tests", "dg_save_bcs_tests_ps4sim"):
        exe_path = build / (target + suffix)
        v.check(exe_path.is_file(), f"p73 test binary missing: {exe_path}")
        if not exe_path.is_file():
            continue
        cp = v.run([str(exe_path)], timeout=180)
        text = (cp.stdout or "") + (cp.stderr or "")
        row: dict[str, Any] = {"target": target, "returncode": cp.returncode}
        v.check(cp.returncode == 0, f"p73 {target} rc={cp.returncode}")
        if target.startswith("dg_save_bcs_tests"):
            m = re.search(r"bcs_save tests: (\d+) checks, (\d+) failures", text)
            if m:
                row.update({"checks": int(m.group(1)), "failures": int(m.group(2))})
                v.check(int(m.group(1)) == 693 and int(m.group(2)) == 0, f"p73 {target} not 693/0")
            else:
                v.check(False, f"p73 {target} summary missing")
        else:
            m = re.search(
                r"Tests: (\d+), Checks: (\d+), Failed tests: (\d+), Failed checks: (\d+)", text
            )
            if m:
                row.update(
                    {
                        "tests": int(m.group(1)),
                        "checks": int(m.group(2)),
                        "failed_tests": int(m.group(3)),
                        "failed_checks": int(m.group(4)),
                    }
                )
                v.check(
                    m.group(1) == "31" and m.group(2) == "1186" and m.group(3) == "0" and m.group(4) == "0",
                    f"p73 {target} not 31/1186/0/0",
                )
            else:
                v.check(False, f"p73 {target} summary missing")
        test_rows.append(row)
    out["test_binaries"] = test_rows

    lib = build / "libdg_save.a"
    v.check(lib.is_file(), f"p73 libdg_save.a missing at {lib}")
    harness_exe = work_dir / ("p45_agent53_cpp_harness" + suffix)
    if lib.is_file():
        cmd = [
            cxx,
            "-std=c++17",
            "-O1",
            "-I",
            str(p73_root / "src" / "save" / "include"),
            str(HARNESS_SRC),
            str(lib),
            "-o",
            str(harness_exe),
        ]
        cp = v.run(cmd, timeout=300)
        v.check(cp.returncode == 0, f"harness compile failed: {(cp.stdout + cp.stderr)[-800:]}")
        if cp.returncode == 0:
            out["harness_compiled"] = True
            out["harness_exe"] = str(harness_exe)
    out["status"] = "pass" if not v.failures else "fail"
    return out


def run_harness(v: Verification, harness: Path, args: list[str], timeout: int = 120) -> dict[str, Any]:
    cp = v.run([str(harness)] + args, timeout=timeout)
    if cp.returncode != 0:
        v.failures.append(f"harness {' '.join(args)} rc={cp.returncode}: {(cp.stderr or '')[-300:]}")
        return {"_harness_returncode": cp.returncode, "_stderr": cp.stderr[-300:]}
    try:
        return json.loads(cp.stdout.strip().splitlines()[-1])
    except Exception as exc:  # noqa: BLE001
        v.failures.append(f"harness {' '.join(args)} invalid JSON: {exc!r}")
        return {"_harness_parse_error": repr(exc), "_stdout": cp.stdout[:300]}


def p12_ini_parse_row(C, raw: bytes) -> dict[str, Any]:
    row: dict[str, Any] = {
        "parse_ok": False,
        "roundtrip_identical": False,
        "typed_ok": False,
    }
    try:
        doc = C.IniDocument.parse(raw)
    except C.CodecError as exc:
        row["error_code"] = canon_p12_code(exc.code)
        row["error"] = exc.message[:240]
        return row
    row["parse_ok"] = True
    row["roundtrip_identical"] = doc.serialize() == raw
    try:
        values, unknown = C.settings_from_ini(doc)
    except C.CodecError as exc:
        row["error_code"] = canon_p12_code(exc.code)
        row["error"] = exc.message[:240]
        return row
    row["typed_ok"] = True
    row["values"] = norm_settings(values)
    row["unknown_count"] = len(unknown)
    row["unknown_keys"] = list(unknown)
    return row


def p73_ini_row(j: dict[str, Any]) -> dict[str, Any]:
    row: dict[str, Any] = {
        "parse_ok": bool(j.get("parse_ok")),
        "roundtrip_identical": bool(j.get("roundtrip_identical")),
        "typed_ok": bool(j.get("typed_ok")),
    }
    if not row["parse_ok"]:
        row["error_code"] = j.get("error_code")
        row["error"] = j.get("error_message", "")[:240]
        return row
    if not row["typed_ok"]:
        row["error_code"] = j.get("typed_error_code")
        row["error"] = j.get("typed_error_message", "")[:240]
        return row
    row["values"] = norm_settings(j["typed"])
    row["unknown_count"] = j.get("unknown_count")
    row["unknown_keys"] = j.get("unknown_keys", [])
    return row


def compare_ini_rows(a: dict[str, Any], b: dict[str, Any]) -> tuple[bool, str]:
    for key in ("parse_ok", "roundtrip_identical", "typed_ok"):
        if a[key] != b[key]:
            return False, f"{key} differs"
    if not a["parse_ok"]:
        if a.get("error_code") != b.get("error_code"):
            return False, f"parse error code {a.get('error_code')} != {b.get('error_code')}"
        return True, ""
    if not a["parse_ok"]:
        return True, ""
    if not a["typed_ok"]:
        if a.get("error_code") != b.get("error_code"):
            return False, f"typed error code {a.get('error_code')} != {b.get('error_code')}"
        return True, ""
    if a.get("unknown_count") != b.get("unknown_count"):
        return False, f"unknown_count {a.get('unknown_count')} != {b.get('unknown_count')}"
    if a.get("unknown_keys") != b.get("unknown_keys"):
        return False, "unknown_keys differ"
    if not settings_match(a["values"], b["values"]):
        return False, "typed values differ"
    return True, ""


def ini_matrix_cases() -> dict[str, bytes]:
    base = (
        "[/Script/Bacchus.BCS_GameUserSettings]\r\n"
        "TextSpeedType=EBCS_TextSpeedType_Normal\r\n"
        "SoundVolumeMaster=100\r\n"
    )
    repl = lambda old, new: base.replace(old, new).encode()  # noqa: E731
    return {
        "base_valid": base.encode(),
        "bom": b"\xef\xbb\xbf" + base.encode(),
        "no_final_eol": base[:-2].encode(),
        "lf_only": base.replace("\r\n", "\n").encode(),
        "enum_Maximum_ini": repl("EBCS_TextSpeedType_Normal", "EBCS_TextSpeedType_Maximum"),
        "enum_short": repl("EBCS_TextSpeedType_Normal", "Maximum"),
        "enum_colon": repl("EBCS_TextSpeedType_Normal", "EBCS_TextSpeedType::Maximum"),
        "enum_numeric": repl("EBCS_TextSpeedType_Normal", "3"),
        "enum_bad": repl("EBCS_TextSpeedType_Normal", "EBCS_TextSpeedType_Turbo"),
        "enum_wrong_enum_prefix": repl("EBCS_TextSpeedType_Normal", "EBCS_Difficulty_Normal"),
        "vol_150": repl("SoundVolumeMaster=100", "SoundVolumeMaster=150"),
        "vol_neg": repl("SoundVolumeMaster=100", "SoundVolumeMaster=-1"),
        "vol_float": repl("SoundVolumeMaster=100", "SoundVolumeMaster=99.5"),
        "vol_plus": repl("SoundVolumeMaster=100", "SoundVolumeMaster=+50"),
        "vol_spaces": repl("SoundVolumeMaster=100", "SoundVolumeMaster = 55 "),
        "dup_key": (base + "SoundVolumeMaster=55\r\n").encode(),
        "dup_section": (
            base
            + "[/Script/Bacchus.BCS_GameUserSettings]\r\nSoundVolumeMaster=42\r\n"
        ).encode(),
        "malformed_line": (base + "not_a_kv_line\r\n").encode(),
        "malformed_section": (base + "[MissingClose\r\n").encode(),
        "unknown_section": (base + "[Other]\r\nFoo=Bar\r\n").encode(),
        "comment_hash": (base + "# hash comment\r\n").encode(),
        "comment_semicolon": (base + "; semi comment\r\n").encode(),
        "bool_True": (base + "bSpecialScreenEffect=True\r\n").encode(),
        "bool_true_lower": (base + "bSpecialScreenEffect=true\r\n").encode(),
        "bool_1": (base + "bSpecialScreenEffect=1\r\n").encode(),
        "bool_0": (base + "bSpecialScreenEffect=0\r\n").encode(),
        "bool_yes": (base + "bSpecialScreenEffect=yes\r\n").encode(),
        "bool_spaces": (base + "bSpecialScreenEffect= True \r\n").encode(),
        "vec_spaces": (base + "BorderlessRenderResolution=(X=0, Y=0)\r\n").encode(),
        "vec_lower": (base + "BorderlessRenderResolution=(x=5,y=7)\r\n").encode(),
        "vec_neg": (base + "BorderlessRenderResolution=(X=-1,Y=720)\r\n").encode(),
        "vec_bad": (base + "BorderlessRenderResolution=(0,0)\r\n").encode(),
        "float_integer": (base + "DialogueTextSpeedScale=2\r\n").encode(),
        "float_decimal": (base + "DialogueTextSpeedScale=1.5\r\n").encode(),
        "float_bad": (base + "DialogueTextSpeedScale=abc\r\n").encode(),
        "invalid_utf8": base.encode() + b"; \xff\xfe\r\n",
        "empty": b"",
        "section_missing": b"[Other]\r\nFoo=Bar\r\n",
        "value_with_equals": (base + "MoveKeyPreset=A=B\r\n").encode(),
        "quoted_value": (base + 'MoveKeyPreset="WASD"\r\n').encode(),
    }


def verify_ini_matrix(v: Verification, C, harness: Path, work_dir: Path) -> dict[str, Any]:
    tmp = work_dir / "ini_matrix"
    tmp.mkdir(parents=True, exist_ok=True)
    rows = []
    divergences = []
    for label, raw in ini_matrix_cases().items():
        p12 = p12_ini_parse_row(C, raw)
        path = tmp / (label + ".ini")
        path.write_bytes(raw)
        j = run_harness(v, harness, ["ini-quiet", str(path)])
        p73 = p73_ini_row(j)
        same, detail = compare_ini_rows(p12, p73)
        known = label in KNOWN_INI_DIVERGENCES
        if same:
            if known:
                v.failures.append(
                    f"INI known divergence {label} no longer diverges; update KNOWN_INI_DIVERGENCES/doc"
                )
            divergences_marker = None
        else:
            if not known:
                v.failures.append(f"INI unexpected divergence in {label}: {detail}")
            # If a known divergence is expected, assert the exact observed shape.
            if known:
                exp = KNOWN_INI_DIVERGENCES[label]
                for impl, row, exp_row in (
                    ("p12", p12, exp["p12"]),
                    ("p73", p73, exp["p73"]),
                ):
                    for key, val in exp_row.items():
                        actual = row.get(key) if key in row else row.get("values", {}).get(key)
                        if key in ("bSpecialScreenEffect", "BorderlessRenderResolution"):
                            actual = row.get("values", {}).get(key)
                        if actual != val:
                            v.failures.append(
                                f"INI known divergence {label} {impl} {key}={actual!r} expected {val!r}"
                            )
                        if len(v.failures) > 40:
                            break
            divergences.append(
                {
                    "case": label,
                    "detail": detail,
                    "known": known,
                    "summary": KNOWN_INI_DIVERGENCES.get(label, {}).get("summary"),
                    "p12": {k: p12.get(k) for k in ("parse_ok", "typed_ok", "error_code")},
                    "p73": {k: p73.get(k) for k in ("parse_ok", "typed_ok", "error_code")},
                }
            )
        rows.append(
            {
                "case": label,
                "bytes": len(raw),
                "semantically_same": same,
                "detail": detail,
                "p12": p12,
                "p73": p73,
            }
        )
    return {
        "cases": len(rows),
        "semantic_agreements": sum(1 for r in rows if r["semantically_same"]),
        "divergences": divergences,
        "expected_divergence_cases": sorted(KNOWN_INI_DIVERGENCES),
        "rows": rows,
    }


def p12_ini_fixture_row(C, raw: bytes) -> dict[str, Any]:
    row = p12_ini_parse_row(C, raw)
    row["sha256"] = sha256_bytes(raw)
    return row


def verify_ini_fixtures(
    v: Verification,
    C,
    harness: Path,
    p12_vectors: Path,
    p73_fixtures: Path,
) -> dict[str, Any]:
    paths: list[tuple[str, Path]] = []
    for p in sorted(p12_vectors.glob("*.ini")):
        paths.append(("p12:" + p.name, p))
    for p in sorted(p73_fixtures.glob("*.ini")):
        paths.append(("p73:" + p.name, p))
    rows = []
    for label, path in paths:
        raw = path.read_bytes()
        p12 = p12_ini_fixture_row(C, raw)
        j = run_harness(v, harness, ["ini-quiet", str(path)])
        p73 = p73_ini_row(j)
        same, detail = compare_ini_rows(p12, p73)
        v.check(same, f"INI fixture {label} semantic mismatch: {detail}")
        rows.append(
            {
                "fixture": label,
                "bytes": len(raw),
                "sha256": sha256_bytes(raw),
                "semantically_same": same,
                "detail": detail,
                "p12": p12,
                "p73": p73,
            }
        )
    return {"fixtures": len(rows), "rows": rows}


def verify_real_capture_codecs(
    v: Verification,
    C,
    harness: Path,
    work_dir: Path,
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    cap640 = VECTORS_DIR / "capture_640x360_GameUserSettings.ini"
    cap1280 = VECTORS_DIR / "capture_1280x720_GameUserSettings.ini"
    uinav = VECTORS_DIR / "capture_UINavigation.ini"
    raw640 = cap640.read_bytes()
    raw1280 = cap1280.read_bytes()

    # p12 defaults -> expected
    empty_vals, empty_unknown = C.settings_from_ini(C.IniDocument.parse(b""))
    v.check(len(empty_unknown) == 0, "p12 empty INI has unknown keys")
    v.check(
        settings_match(empty_vals, EXPECTED_BCS_SETTINGS),
        "p12 defaults != expected BCS settings",
    )
    out["p12_defaults"] = norm_settings(empty_vals)
    # p73 defaults
    jdef = run_harness(v, harness, ["defaults"])
    p73_def = norm_settings({k: jdef.get(k) for k in EXPECTED_BCS_SETTINGS})
    v.check(
        set(EXPECTED_BCS_SETTINGS).issubset(set(jdef)),
        "p73 defaults missing expected keys",
    )
    v.check(
        settings_match(p73_def, EXPECTED_BCS_SETTINGS),
        "p73 defaults != expected BCS settings",
    )
    out["p73_defaults"] = p73_def
    v.check(
        jdef.get("gvas_text_speed")
        == [
            "EBCS_TextSpeedType::Slow",
            "EBCS_TextSpeedType::Normal",
            "EBCS_TextSpeedType::Fast",
            "EBCS_TextSpeedType::Maximum",
        ],
        f"p73 gvas_text_speed mismatch: {jdef.get('gvas_text_speed')}",
    )
    v.check(
        jdef.get("ini_text_speed")
        == [
            "EBCS_TextSpeedType_Slow",
            "EBCS_TextSpeedType_Normal",
            "EBCS_TextSpeedType_Fast",
            "EBCS_TextSpeedType_Maximum",
        ],
        "p73 ini_text_speed mismatch",
    )
    v.check(
        jdef.get("gvas_difficulty") == ["EBCS_Difficulty::Normal", "EBCS_Difficulty::Hard"],
        "p73 gvas_difficulty mismatch",
    )
    v.check(
        jdef.get("ini_difficulty") == ["EBCS_Difficulty_Normal", "EBCS_Difficulty_Hard"],
        "p73 ini_difficulty mismatch",
    )
    out["p73_enum_spellings"] = {
        "gvas_text_speed": jdef.get("gvas_text_speed"),
        "ini_text_speed": jdef.get("ini_text_speed"),
        "gvas_difficulty": jdef.get("gvas_difficulty"),
        "ini_difficulty": jdef.get("ini_difficulty"),
    }

    for label, path, raw in (("640x360", cap640, raw640), ("1280x720", cap1280, raw1280)):
        rec: dict[str, Any] = {}
        # p12
        doc = C.IniDocument.parse(raw)
        v.check(doc.serialize() == raw, f"p12 {label} parse/serialize not byte-identical")
        v.check(
            doc.section_names() == CAPTURE_SECTIONS,
            f"p12 {label} sections mismatch: {doc.section_names()}",
        )
        keys = doc.keys("/Script/Bacchus.BCS_GameUserSettings")
        v.check(keys == BCS_ALL_KEYS, f"p12 {label} BCS keys mismatch")
        vals, unknown = C.settings_from_ini(doc)
        v.check(
            settings_match(vals, EXPECTED_BCS_SETTINGS),
            f"p12 {label} typed values != expected",
        )
        v.check(list(unknown) == BCS_INHERITED_KEYS, f"p12 {label} unknown keys != 33 inherited")
        d_same = C.IniDocument.parse(raw)
        ret = C.apply_settings_to_ini(d_same, dict(vals))
        v.check(ret is None, f"p12 {label} apply return != None ({ret!r})")
        v.check(
            d_same.serialize() == raw,
            f"p12 {label} apply unchanged not byte-identical",
        )

        # p73
        j = run_harness(v, harness, ["ini", str(path)])
        v.check(j.get("parse_ok") is True, f"p73 {label} parse failed: {j}")
        v.check(j.get("sections") == CAPTURE_SECTIONS, f"p73 {label} sections mismatch")
        v.check(j.get("bcs_key_count") == 49, f"p73 {label} bcs_key_count != 49")
        v.check(j.get("bcs_keys") == BCS_ALL_KEYS, f"p73 {label} BCS keys mismatch")
        v.check(j.get("roundtrip_identical") is True, f"p73 {label} parse roundtrip not identical")
        v.check(j.get("typed_ok") is True, f"p73 {label} typed parse failed")
        v.check(j.get("unknown_count") == 33, f"p73 {label} unknown count != 33")
        v.check(j.get("unknown_keys") == BCS_INHERITED_KEYS, f"p73 {label} unknown keys mismatch")
        v.check(
            settings_match(j.get("typed", {}), EXPECTED_BCS_SETTINGS),
            f"p73 {label} typed values != expected",
        )
        v.check(
            j.get("apply_unchanged_identical") is True,
            f"p73 {label} apply unchanged not identical",
        )
        v.check(j.get("changed_len") == 1933, f"p73 {label} changed_len != 1933")
        v.check(j.get("changed_lines") == [17, 18, 24], f"p73 {label} changed lines mismatch")
        rec.update(
            {
                "p12_roundtrip_identical": True,
                "p12_unknown_count": len(unknown),
                "p12_apply_unchanged_identical": True,
                "p73_parse_roundtrip_identical": j.get("roundtrip_identical"),
                "p73_typed_ok": j.get("typed_ok"),
                "p73_unknown_count": j.get("unknown_count"),
                "p73_apply_unchanged_identical": j.get("apply_unchanged_identical"),
                "p73_changed_len": j.get("changed_len"),
                "p73_changed_lines": j.get("changed_lines"),
            }
        )
        if label == "640x360":
            # p12 deterministic change and byte-exact comparison with p73 `apply`.
            changed = dict(vals)
            changed["TextSpeedType"] = "Maximum"
            changed["SoundVolumeMaster"] = 77
            changed["bSpecialScreenEffect"] = False
            d_changed = C.IniDocument.parse(raw)
            C.apply_settings_to_ini(d_changed, changed)
            p12_changed = d_changed.serialize()
            v.check(len(p12_changed) == 1933, f"p12 changed len {len(p12_changed)} != 1933")
            out_changed = work_dir / "p73_changed_capture640.ini"
            cp = v.run([str(harness), "apply", str(path), str(out_changed)], timeout=60)
            v.check(cp.returncode == 0, f"p73 apply command failed: {cp.stderr[-200:]}")
            p73_changed = out_changed.read_bytes() if out_changed.is_file() else b""
            v.check(
                p12_changed == p73_changed,
                "p12 and p73 changed capture outputs differ",
            )
            diffs = []
            a_lines = raw.split(b"\r\n")
            b_lines = p12_changed.split(b"\r\n")
            v.check(len(a_lines) == len(b_lines), "changed output line count differs")
            for i, (x, y) in enumerate(zip(a_lines, b_lines), 1):
                if x != y:
                    diffs.append((i, x.decode("utf-8"), y.decode("utf-8")))
            v.check(
                diffs
                == [
                    (17, "TextSpeedType=EBCS_TextSpeedType_Normal", "TextSpeedType=EBCS_TextSpeedType_Maximum"),
                    (18, "SoundVolumeMaster=100", "SoundVolumeMaster=77"),
                    (24, "bSpecialScreenEffect=True", "bSpecialScreenEffect=False"),
                ],
                f"changed lines unexpected: {diffs}",
            )
            rec["changed_output"] = {
                "bytes": len(p12_changed),
                "sha256": sha256_bytes(p12_changed),
                "changed_lines": [d[0] for d in diffs],
                "changes": [{"line": i, "from": x, "to": y} for i, x, y in diffs],
                "p12_equals_p73": p12_changed == p73_changed,
            }
        out[label] = rec

    # UINavigation secondary capture.
    unav_raw = uinav.read_bytes()
    doc_u = C.IniDocument.parse(unav_raw)
    v.check(doc_u.serialize() == unav_raw, "p12 UINavigation parse/serialize not identical")
    v.check(
        doc_u.section_names() == ["/Script/UINavigation.UINavDefaultInputSettings"],
        "p12 UINavigation section mismatch",
    )
    unav_keys = doc_u.keys("/Script/UINavigation.UINavDefaultInputSettings")
    v.check(len(unav_keys) == 2, f"p12 UINavigation key count {len(unav_keys)} != 2")
    ju = run_harness(v, harness, ["ini-quiet", str(uinav)])
    v.check(ju.get("parse_ok") is True and ju.get("roundtrip_identical") is True, "p73 UINavigation parse/roundtrip failed")
    v.check(ju.get("sections") == ["/Script/UINavigation.UINavDefaultInputSettings"], "p73 UINavigation section mismatch")
    v.check(ju.get("bcs_key_count") == 0, "p73 UINavigation unexpectedly has BCS keys")
    out["uinavigation"] = {
        "p12_sections": doc_u.section_names(),
        "p12_key_count": len(unav_keys),
        "p12_roundtrip_identical": True,
        "p73_parse_roundtrip_identical": ju.get("roundtrip_identical"),
        "p73_sections": ju.get("sections"),
    }
    return out


def verify_paths(v: Verification, C, harness: Path) -> dict[str, Any]:
    local = r"C:\Users\RDP\AppData\Local"
    p12 = {
        "ini": C.windows_settings_path(local),
        "save_root": C.windows_save_root(local),
        "legacy": C.windows_legacy_save_root(local),
        "game": C.slot_path(C.windows_save_root(local), "GameData"),
        "challenge": C.slot_path(C.windows_save_root(local), "ChallengeData"),
        "system": C.slot_path(C.windows_save_root(local), "SystemData"),
        "legacy_candidates_game": C.legacy_save_candidates(local, "GameData"),
    }
    j = run_harness(v, harness, ["paths", local])
    p73 = {
        "ini": j.get("ini"),
        "save_root": j.get("save_root"),
        "legacy": j.get("legacy"),
        "game": j.get("game"),
        "challenge": j.get("challenge"),
        "system": j.get("system"),
    }

    def norm(p: str | None) -> str | None:
        if not p:
            return p
        return os.path.normpath(p).replace("\\", "/").lower()

    pairs = {}
    for key in ("ini", "save_root", "legacy", "game", "challenge", "system"):
        same = norm(p12[key]) == norm(p73[key])
        v.check(same, f"path mismatch {key}: p12={p12[key]!r} p73={p73[key]!r}")
        pairs[key] = {
            "p12_raw": p12[key],
            "p73_raw": p73[key],
            "normalized_equal": same,
            "normalized": norm(p12[key]),
        }
    expected_norm = {
        "ini": "c:/users/rdp/appdata/local/pukey_goddess_shot_trick/saved/config/windows/gameusersettings.ini",
        "save_root": "c:/users/rdp/appdata/locallow/alliancearts/pukey_goddess_shot_trick",
        "legacy": "c:/users/rdp/appdata/locallow/alliancearts/drunkengoddessreflux",
        "game": "c:/users/rdp/appdata/locallow/alliancearts/pukey_goddess_shot_trick/gamedata.sav",
        "challenge": "c:/users/rdp/appdata/locallow/alliancearts/pukey_goddess_shot_trick/challengedata.sav",
        "system": "c:/users/rdp/appdata/locallow/alliancearts/pukey_goddess_shot_trick/systemdata.sav",
    }
    for key, exp in expected_norm.items():
        v.check(pairs[key]["normalized"] == exp, f"normalized path {key}={pairs[key]['normalized']!r} != {exp!r}")
    v.check(
        p12["legacy_candidates_game"]
        == [
            "C:/Users/RDP/AppData/LocalLow/AllianceArts/DrunkenGoddessReflux/GameData.sav",
            "C:/Users/RDP/AppData/LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK/GameData.sav",
        ],
        f"p12 legacy candidates mismatch: {p12['legacy_candidates_game']}",
    )
    return {
        "local_appdata_input": local,
        "pairs": pairs,
        "p12_legacy_candidates_game": p12["legacy_candidates_game"],
        "p73_has_legacy_candidates_helper": False,
        "representation_note": (
            "p12 returns forward-slash paths with '..' normalized away; p73 returns "
            "backslash LOCALAPPDATA joined with forward-slash components and keeps "
            "'Local/../LocalLow' literally. After path normalization they agree."
        ),
    }


def p12_sav_row(C, data: bytes, policy, strict: bool) -> dict[str, Any]:
    row: dict[str, Any] = {"ok": False}
    try:
        tf = C.load_typed(data, policy)
    except C.CodecError as exc:
        row["error_code"] = canon_p12_code(exc.code)
        row["error"] = exc.message[:240]
        return row
    row["ok"] = True
    row["schema_name"] = tf.schema_name
    row["class_name"] = tf.class_name
    try:
        row["roundtrip_identical"] = C.save_typed(tf) == data
    except Exception as exc:  # noqa: BLE001
        row["roundtrip_identical"] = False
        row["roundtrip_error"] = repr(exc)
    paths = sorted(tf.unknown_paths())
    row["unknown_count"] = len(paths)
    row["unknown_paths"] = paths
    row["class_leading_byte"] = tf.class_leading_byte
    row["trailer_hex"] = tf.trailer.hex()
    # SaveDataVersion value where applicable (typed values may hold it).
    if "SaveDataVersion" in tf.values:
        row["save_data_version"] = tf.values["SaveDataVersion"]
    elif tf.schema_name == "BCS_SystemSaveGame" and "SaveDataVersion" in tf.values:
        row["save_data_version"] = tf.values["SaveDataVersion"]
    return row


def p73_sav_row(v: Verification, harness: Path, path: Path) -> dict[str, Any]:
    j = run_harness(v, harness, ["sav", str(path)])
    row: dict[str, Any] = {"raw": j}
    if not j.get("gvas_ok"):
        row.update(
            {
                "ok": False,
                "stage": "gvas",
                "error_code": j.get("gvas_code"),
                "error": j.get("gvas_error", "")[:240],
            }
        )
        return row
    if not j.get("typed_ok"):
        row.update(
            {
                "ok": False,
                "stage": "typed",
                "error_code": j.get("typed_code"),
                "error": j.get("typed_error", "")[:240],
                "gvas_roundtrip_identical": j.get("gvas_roundtrip_identical"),
            }
        )
        return row
    row.update(
        {
            "ok": True,
            "stage": "typed",
            "class_name": j.get("class_name"),
            "gvas_roundtrip_identical": j.get("gvas_roundtrip_identical"),
            "typed_roundtrip_identical": j.get("typed_roundtrip_identical"),
            "unknown_count": j.get("unknown_count"),
            "unknown_paths": sorted(j.get("unknown_fields", [])),
            "property_count": j.get("property_count"),
            "class_leading_byte": j.get("class_leading_byte"),
            "trailer_hex": bytes(j.get("trailer", [])).hex(),
        }
    )
    if "save_data_version" in j:
        row["save_data_version"] = j["save_data_version"]
    return row


def build_gvas_cases(p12_vectors: Path, p73_fixtures: Path) -> dict[str, tuple[bytes, str]]:
    base = (p73_fixtures / "bcs_savegame_default.sav").read_bytes()
    fv = (p73_fixtures / "bcs_savegame_future_data_version.sav").read_bytes()
    class_off = base.find(b"/Script/Bacchus.BCS_SaveGame")
    assert class_off > 0

    def patch(data: bytes, off: int, fmt: str, value: int) -> bytes:
        b = bytearray(data)
        struct.pack_into(fmt, b, off, value)
        return bytes(b)

    def replace_once(data: bytes, old: bytes, new: bytes) -> bytes:
        assert len(old) == len(new) and data.count(old) >= 1
        return data.replace(old, new, 1)

    cases: dict[str, tuple[bytes, str]] = {
        "baseline": (base, "p73 fixture baseline (zero-property BCS_SaveGame)"),
        "bad_magic": (replace_once(base, b"GVAS", b"XVAS"), "mutation: magic"),
        "file_version_2": (patch(base, 4, "<i", 2), "mutation: FileVersion=2"),
        "file_version_4": (patch(base, 4, "<i", 4), "mutation: FileVersion=4"),
        "file_version_65": (patch(base, 4, "<i", 65), "mutation: FileVersion=65"),
        "ue4_521": (patch(base, 8, "<i", 521), "mutation: UE4Version=521"),
        "ue4_523": (patch(base, 8, "<i", 523), "mutation: UE4Version=523"),
        "ue5_1017": (patch(base, 12, "<i", 1017), "mutation: UE5Version=1017"),
        "ue5_1019": (patch(base, 12, "<i", 1019), "mutation: UE5Version=1019"),
        "custom_fmt_2": (patch(base, 48, "<i", 2), "mutation: CustomVersionFormat=2"),
        "custom_fmt_4": (patch(base, 48, "<i", 4), "mutation: CustomVersionFormat=4"),
        "custom_count_82": (patch(base, 52, "<i", 82), "mutation: custom version count 82"),
        "custom_count_84": (patch(base, 52, "<i", 84), "mutation: custom version count 84"),
        "class_unknown": (replace_once(base, b"BCS_SaveGame", b"BCS_EvilGame"), "mutation: unknown class"),
        "leading_byte_1": (
            patch(base, class_off + len(b"/Script/Bacchus.BCS_SaveGame") + 1, "<B", 1),
            "mutation: class leading byte 0x01",
        ),
        "trailer_nonzero": (patch(base, len(base) - 1, "<B", 1), "mutation: trailer last byte 0x01"),
        "trunc_empty": (b"", "mutation: empty"),
        "trunc_3": (base[:3], "mutation: 3 bytes"),
        "trunc_10": (base[:10], "mutation: 10 bytes"),
        "trunc_header_60": (base[:60], "mutation: 60 bytes"),
        "trunc_class": (base[: class_off - 10], "mutation: truncated before class"),
        "trunc_mid_props": (base[:900], "mutation: truncated mid custom table"),
        "trunc_minus_trailer": (base[:-4], "mutation: missing 4-byte trailer"),
        "trunc_minus_none": (base[:-9], "mutation: missing None terminator"),
        "none_corrupt": (
            base[: base.rfind(b"None")] + b"Nome" + base[base.rfind(b"None") + 4 :],
            "mutation: corrupted None terminator",
        ),
        "fixture_file_version4": (
            (p73_fixtures / "bcs_savegame_file_version4.sav").read_bytes(),
            "p73 fixture FileVersion=4",
        ),
        "unknown_field_fixture": (
            (p73_fixtures / "bcs_savegame_unknown_field.sav").read_bytes(),
            "p73 fixture forward BoolProperty",
        ),
        "system_default": ((p73_fixtures / "bcs_system_default.sav").read_bytes(), "p73 fixture system default"),
        "system_culture": ((p73_fixtures / "bcs_system_culture.sav").read_bytes(), "p73 fixture system culture"),
        "settings_gvas_nondefault": (
            (p12_vectors / "p12_settings_gvas_nondefault.sav").read_bytes(),
            "p12 extra vector: GameUserSettings GVAS nondefault",
        ),
        "p12_forward_props": (
            (p12_vectors / "p12_savegame_forward_props.sav").read_bytes(),
            "p12 extra vector: forward properties",
        ),
        "p12_search_populated": (
            (p12_vectors / "p12_savegame_search_populated.sav").read_bytes(),
            "p12 extra vector: populated SearchState",
        ),
        "p12_system_utf16": (
            (p12_vectors / "p12_system_utf16.sav").read_bytes(),
            "p12 extra vector: UTF-16 culture/string",
        ),
        "p12_file_version2": (
            (p12_vectors / "p12_file_version2.sav").read_bytes(),
            "p12 extra vector: FileVersion=2",
        ),
    }
    # future SaveDataVersion fixture (payload value 4 at the end of the tag)
    pattern = b"\x04\x00\x00\x00\x05\x00\x00\x00None"
    assert fv.count(pattern) == 1, f"future fixture payload pattern count {fv.count(pattern)}"
    payload_off = fv.find(pattern)
    cases["future_data_v3"] = (patch(fv, payload_off, "<i", 3), "mutation: future fixture SaveDataVersion=3")
    cases["future_data_v4"] = (fv, "p73 fixture SaveDataVersion=4")
    cases["future_data_v5"] = (patch(fv, payload_off, "<i", 5), "mutation: future fixture SaveDataVersion=5")
    return cases


def verify_gvas_matrix(
    v: Verification,
    C,
    harness: Path,
    work_dir: Path,
    p12_vectors: Path,
    p73_fixtures: Path,
) -> dict[str, Any]:
    tmp = work_dir / "gvas_matrix"
    tmp.mkdir(parents=True, exist_ok=True)
    rows = []
    unexpected = []
    error_code_divergences = []
    typed_rt_divergences = []
    accepted_p12 = []
    accepted_p73 = []
    tolerant_diff = []
    for label, (data, desc) in build_gvas_cases(p12_vectors, p73_fixtures).items():
        p12_strict = p12_sav_row(C, data, C.DEFAULT_POLICY, True)
        p12_tol = p12_sav_row(C, data, C.ORIGINAL_TOLERANT_POLICY, False)
        path = tmp / (label + ".sav")
        path.write_bytes(data)
        p73 = p73_sav_row(v, harness, path)
        if p12_tol["ok"] != p12_strict["ok"]:
            tolerant_diff.append(label)
        if p12_strict["ok"] != p73["ok"]:
            unexpected.append(f"{label}: accept divergence p12_strict={p12_strict['ok']} p73={p73['ok']}")
        elif p12_strict["ok"]:
            accepted_p12.append(label)
            accepted_p73.append(label)
            v.check(
                p12_strict.get("unknown_paths") == p73.get("unknown_paths"),
                f"GVAS {label}: unknown paths differ p12={p12_strict.get('unknown_paths')} p73={p73.get('unknown_paths')}",
            )
            v.check(
                p12_strict.get("class_name") == p73.get("class_name"),
                f"GVAS {label}: class_name differs p12={p12_strict.get('class_name')} p73={p73.get('class_name')}",
            )
            v.check(
                p12_strict.get("roundtrip_identical") is True,
                f"GVAS {label}: p12 strict roundtrip not identical",
            )
            if p12_strict.get("save_data_version") != p73.get("save_data_version"):
                # Some classes (GameUserSettings) do not carry SaveDataVersion in both codecs.
                if "save_data_version" in p12_strict or "save_data_version" in p73:
                    v.failures.append(
                        f"GVAS {label}: SaveDataVersion {p12_strict.get('save_data_version')} != {p73.get('save_data_version')}"
                    )
            if p73.get("gvas_roundtrip_identical") is not True:
                v.failures.append(f"GVAS {label}: p73 gvas roundtrip not identical")
            if p73.get("typed_roundtrip_identical") is not True:
                typed_rt_divergences.append(label)
                if label not in EXPECTED_GVAS_TYPED_ROUNDTRIP_DIVERGENCES:
                    v.failures.append(f"GVAS {label}: unexpected p73 typed roundtrip canonicalization")
        else:
            codes = (p12_strict.get("error_code"), p73.get("error_code"))
            if codes[0] != codes[1]:
                error_code_divergences.append({"case": label, "p12": codes[0], "p73": codes[1]})
                exp = EXPECTED_GVAS_ERROR_CODE_DIVERGENCES.get(label)
                if exp != codes:
                    v.failures.append(f"GVAS {label}: unexpected error code divergence {codes}")
            elif label in EXPECTED_GVAS_ERROR_CODE_DIVERGENCES:
                v.failures.append(f"GVAS known error-code divergence {label} no longer diverges")
        rows.append(
            {
                "case": label,
                "description": desc,
                "bytes": len(data),
                "sha256": sha256_bytes(data),
                "p12_strict": {k: p12_strict.get(k) for k in ("ok", "error_code", "stage", "error") if k in p12_strict}
                | {
                    k: p12_strict[k]
                    for k in (
                        "roundtrip_identical",
                        "unknown_count",
                        "unknown_paths",
                        "save_data_version",
                        "class_name",
                        "trailer_hex",
                        "class_leading_byte",
                    )
                    if k in p12_strict
                },
                "p12_tolerant": {k: p12_tol.get(k) for k in ("ok", "error_code", "roundtrip_identical") if k in p12_tol},
                "p73": {
                    k: p73.get(k)
                    for k in (
                        "ok",
                        "stage",
                        "error_code",
                        "gvas_roundtrip_identical",
                        "typed_roundtrip_identical",
                        "unknown_count",
                        "unknown_paths",
                        "save_data_version",
                        "class_name",
                        "property_count",
                        "trailer_hex",
                        "class_leading_byte",
                    )
                    if k in p73
                },
            }
        )
    for msg in unexpected:
        v.failures.append(f"GVAS accept/reject mismatch: {msg}")
    if set(tolerant_diff) != EXPECTED_TOLERANT_ONLY_ACCEPTS:
        v.failures.append(
            f"p12 tolerant-only accepts {sorted(tolerant_diff)} != expected {sorted(EXPECTED_TOLERANT_ONLY_ACCEPTS)}"
        )
    if set(typed_rt_divergences) != set(EXPECTED_GVAS_TYPED_ROUNDTRIP_DIVERGENCES):
        v.failures.append(
            f"GVAS typed roundtrip divergences {sorted(typed_rt_divergences)} != expected "
            f"{sorted(EXPECTED_GVAS_TYPED_ROUNDTRIP_DIVERGENCES)}"
        )
    if {d["case"] for d in error_code_divergences} != set(EXPECTED_GVAS_ERROR_CODE_DIVERGENCES):
        v.failures.append(
            f"GVAS error code divergences {[d['case'] for d in error_code_divergences]} != expected "
            f"{sorted(EXPECTED_GVAS_ERROR_CODE_DIVERGENCES)}"
        )
    return {
        "cases": len(rows),
        "p12_strict_and_p73_accept_agree": len(unexpected) == 0,
        "accepted_count_p12_strict": len(accepted_p12),
        "accepted_count_p73": len(accepted_p73),
        "error_code_divergences": error_code_divergences,
        "typed_roundtrip_divergences": typed_rt_divergences,
        "p12_tolerant_only_accepts": sorted(tolerant_diff),
        "rows": rows,
    }


def verify_shared_fixtures(
    v: Verification,
    C,
    harness: Path,
    p12_vectors: Path,
    p73_fixtures: Path,
    work_dir: Path,
) -> dict[str, Any]:
    tmp = work_dir / "shared_fixtures"
    tmp.mkdir(parents=True, exist_ok=True)
    p12_sav = sorted(p.name for p in p12_vectors.glob("*.sav"))
    p73_sav = sorted(p.name for p in p73_fixtures.glob("*.sav"))
    shared = sorted(set(p12_sav) & set(p73_sav))
    v.check(shared == SHARED_SAV_NAMES, f"shared .sav set changed: {shared}")
    rows = []
    for name in SHARED_SAV_NAMES:
        a = (p12_vectors / name).read_bytes()
        b = (p73_fixtures / name).read_bytes()
        sha = sha256_bytes(a)
        v.check(a == b, f"shared fixture bytes differ between p12 and p73: {name}")
        v.check(sha == SHARED_SAV_PINNED.get(name), f"shared fixture {name} sha {sha} != pinned")
        p12s = p12_sav_row(C, a, C.DEFAULT_POLICY, True)
        p12t = p12_sav_row(C, a, C.ORIGINAL_TOLERANT_POLICY, False)
        p73 = p73_sav_row(v, harness, p73_fixtures / name)
        expect_typed = name not in (
            "bcs_savegame_file_version4.sav",
            "bcs_savegame_future_data_version.sav",
        )
        if name == "bcs_savegame_file_version4.sav":
            v.check(p12s["ok"] is False and p12s.get("error_code") == "UnsupportedVersion", f"{name} p12 strict should refuse")
            v.check(p12t["ok"] is True and p12t.get("roundtrip_identical") is True, f"{name} p12 tolerant should accept roundtrip")
            v.check(p73["ok"] is False and p73.get("error_code") == "UnsupportedVersion", f"{name} p73 should refuse")
            v.check(p73["raw"].get("gvas_ok") is False, f"{name} p73 gvas should refuse")
        elif name == "bcs_savegame_future_data_version.sav":
            v.check(p12s["ok"] is False and p12s.get("error_code") == "UnsupportedVersion", f"{name} p12 strict should refuse")
            v.check(p12t["ok"] is False and p12t.get("error_code") == "UnsupportedVersion", f"{name} p12 tolerant should refuse")
            v.check(p73["ok"] is False and p73.get("error_code") == "UnsupportedVersion", f"{name} p73 should refuse")
            v.check(p73["raw"].get("gvas_roundtrip_identical") is True, f"{name} p73 gvas roundtrip should be true")
        else:
            v.check(expect_typed, "internal expectation")
            v.check(p12s["ok"] is True and p12s.get("roundtrip_identical") is True, f"{name} p12 strict roundtrip")
            v.check(p12t["ok"] is True and p12t.get("roundtrip_identical") is True, f"{name} p12 tolerant roundtrip")
            v.check(p73["ok"] is True, f"{name} p73 typed load failed: {p73}")
            v.check(p73.get("gvas_roundtrip_identical") is True, f"{name} p73 gvas roundtrip")
            v.check(p73.get("typed_roundtrip_identical") is True, f"{name} p73 typed roundtrip")
            v.check(
                p12s.get("unknown_paths") == p73.get("unknown_paths"),
                f"{name} unknown paths differ: {p12s.get('unknown_paths')} vs {p73.get('unknown_paths')}",
            )
            v.check(p12s.get("class_name") == p73.get("class_name"), f"{name} class_name differs")
            if "save_data_version" in p12s or "save_data_version" in p73:
                v.check(
                    p12s.get("save_data_version") == p73.get("save_data_version"),
                    f"{name} SaveDataVersion differs: {p12s.get('save_data_version')} vs {p73.get('save_data_version')}",
                )
        rows.append(
            {
                "name": name,
                "bytes": len(a),
                "sha256": sha,
                "p12_equals_p73_bytes": a == b,
                "p12_strict_ok": p12s["ok"],
                "p12_tolerant_ok": p12t["ok"],
                "p73_ok": p73["ok"],
                "p12_unknown_paths": p12s.get("unknown_paths"),
                "p73_unknown_paths": p73.get("unknown_paths"),
                "p12_save_data_version": p12s.get("save_data_version"),
                "p73_save_data_version": p73.get("save_data_version"),
            }
        )
    return {
        "shared_names": SHARED_SAV_NAMES,
        "p12_only_sav": sorted(set(p12_sav) - set(p73_sav)),
        "p73_only_sav": sorted(set(p73_sav) - set(p12_sav)),
        "rows": rows,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--captures-only", action="store_true")
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--p12-ref", default=DEFAULT_P12_REF)
    ap.add_argument("--p73-ref", default=DEFAULT_P73_REF)
    ap.add_argument("--cxx", default="g++")
    ap.add_argument("--work-dir", default="")
    args = ap.parse_args()

    out_path = Path(args.out).resolve()
    v = Verification()
    result: dict[str, Any] = {
        "schema": "p45_agent53_verification_v1",
        "agent": "agent-53",
        "task": "p45",
        "generator": "tools/rev/p45_agent53_verify.py",
        "mode": "captures-only" if args.captures_only else "full",
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "repo_root": str(REPO_ROOT),
            "vectors_dir": str(VECTORS_DIR),
        },
    }

    if args.captures_only:
        result["captures"] = verify_captures(v)
        result["failures"] = v.failures
        result["summary"] = {
            "status": "pass" if not v.failures else "fail",
            "failure_count": len(v.failures),
        }
        write_json(out_path, result)
        print(f"p45_agent53 captures-only: {result['summary']['status']} ({len(v.failures)} failures) -> {out_path}")
        for msg in v.failures[:20]:
            print("FAIL:", msg)
        return 0 if not v.failures else 1

    own_work = not args.work_dir
    work_dir = (
        Path(args.work_dir).resolve()
        if args.work_dir
        else Path(tempfile.mkdtemp(prefix="p45_agent53_work_"))
    )
    work_dir.mkdir(parents=True, exist_ok=True)
    try:
        result["captures"] = verify_captures(v)
        result["exe"] = verify_exe(v, Path(args.exe))

        p12_commit = extract_ref(REPO_ROOT, args.p12_ref, work_dir / "p12")
        p73_commit = extract_ref(REPO_ROOT, args.p73_ref, work_dir / "p73")
        result["source_refs"] = {
            "p12_ref": args.p12_ref,
            "p12_commit": p12_commit,
            "p73_ref": args.p73_ref,
            "p73_commit": p73_commit,
        }
        p12_root = work_dir / "p12"
        p73_root = work_dir / "p73"
        p12_out = p12_verify(v, p12_root)
        C = load_p12(p12_root)
        p73_out = p73_verify(v, p73_root, work_dir, args.cxx)
        result["p12"] = p12_out
        result["p73"] = p73_out

        harness_exe = Path(p73_out.get("harness_exe", work_dir / "missing_harness"))
        if harness_exe.is_file():
            result["real_capture_codecs"] = verify_real_capture_codecs(v, C, harness_exe, work_dir)
            result["paths"] = verify_paths(v, C, harness_exe)
            result["ini_fixtures"] = verify_ini_fixtures(
                v, C, harness_exe, p12_root / "tests" / "gameplay" / "save_vectors", p73_root / "src" / "save" / "tests" / "fixtures"
            )
            result["ini_matrix"] = verify_ini_matrix(v, C, harness_exe, work_dir)
            result["shared_fixtures"] = verify_shared_fixtures(
                v, C, harness_exe, p12_root / "tests" / "gameplay" / "save_vectors", p73_root / "src" / "save" / "tests" / "fixtures", work_dir
            )
            result["gvas_matrix"] = verify_gvas_matrix(
                v, C, harness_exe, work_dir, p12_root / "tests" / "gameplay" / "save_vectors", p73_root / "src" / "save" / "tests" / "fixtures"
            )
        else:
            v.failures.append("harness executable unavailable; matrices skipped")
    finally:
        if own_work:
            shutil.rmtree(work_dir, ignore_errors=True)

    result["command_count"] = len(v.commands)
    result["commands"] = v.commands
    result["failures"] = v.failures
    result["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    result["elapsed_seconds"] = round(time.time() - v.start, 2)
    result["summary"] = {
        "status": "pass" if not v.failures else "fail",
        "failure_count": len(v.failures),
        "ini_matrix_cases": result.get("ini_matrix", {}).get("cases"),
        "ini_matrix_divergences": len(result.get("ini_matrix", {}).get("divergences", [])),
        "gvas_matrix_cases": result.get("gvas_matrix", {}).get("cases"),
        "shared_fixtures": len(result.get("shared_fixtures", {}).get("rows", [])),
        "ini_fixtures": result.get("ini_fixtures", {}).get("fixtures"),
    }
    write_json(out_path, result)
    print(
        f"p45_agent53 full verification: {result['summary']['status']} "
        f"({len(v.failures)} failures) -> {out_path}"
    )
    if result.get("summary", {}).get("ini_matrix_cases"):
        s = result["summary"]
        print(
            f"  INI matrix: {s['ini_matrix_cases']} cases, {s['ini_matrix_divergences']} documented divergences; "
            f"GVAS matrix: {s['gvas_matrix_cases']} cases; shared fixtures: {s['shared_fixtures']}; "
            f"INI fixtures: {s['ini_fixtures']}"
        )
    for msg in v.failures[:30]:
        print("FAIL:", msg)
    if len(v.failures) > 30:
        print(f"... {len(v.failures) - 30} more failures in JSON")
    return 0 if not v.failures else 1


if __name__ == "__main__":
    raise SystemExit(main())

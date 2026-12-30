#!/usr/bin/env python3
"""p06 helper agent-55 probe: U13 Data_PlayerSearch -> native consumer proof.

Re-derives the U13 search-speed / camera-rate mapping from the shipping
UE 5.8 exe bytes (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe) plus
small derived evidence.  Standard library only, deterministic, offline.

Confirmed chain (all VAs, image base 0x140000000):

  Data_PlayerSearch = BCS_SearchModeCharacterDataAsset (reflection offsets)
      PropertyBag "MoveSpeed"                -> +0x680  (Float, default 150.0)
      PropertyBag "CameraRotationSpeedRate"  -> +0x688  (Float, default 1.0)
      cooked payload: MoveSpeed = 280.0f, CameraRotationSpeedRate = 1.5f
  BCS_SearchModeCharacter (vtable 0x14790b990):
      slot 111 0x144dc2150 (BeginPlay):
          MoveSpeed        -> CharacterMovement[+0x330] MaxWalkSpeed[+0x288]
          snapshot base    -> actor+0x698
          CameraRotationSpeedRate -> actor+0x688 (consumed by BP IA_Look:
              AddControllerYawInput(CameraRotationSpeedRate * X), see agent-2)
          percent = Quantize(GameUserSettings.SearchMoveSpeedPercent) or 100
          MaxWalkSpeed = 1.0 (actor+0x69c) * base (actor+0x698)
                         * (float(percent) * 0.01f)
          writes MaxWalkSpeed only when |current - target| > 1e-8f
          registers GameUserSettings delegate callback 0x144dc2400
      slot 112 0x144dc23a0 (EndPlay): unbinds callback handle actor+0x6a0
      recalc   0x144dc20c0: same quantize + speed formula
      callback 0x144dc2400: if Quantize(settings) != actor+0x6a8 -> recalc
  BCS_GameUserSettings (+0x1e4 SearchMoveSpeedPercent, default 100)
  BCS_DeveloperSettings_UserSettings (+0x114 Min=50, +0x118 Max=130,
      +0x11c Interval=10, +0x120 Default=100)
  Quantizer 0x144db7d20 / setter 0x144db8d30: nearest-step clamp/round in
      [min, min + steps*interval]; default 50..130 step 10.

Usage:
  python tools/rev/p06_agent55_probe.py --check
  python tools/rev/p06_agent55_probe.py --check --raw-package <Data_PlayerSearch.uasset>
        --data-json <Data_PlayerSearch.uasset.json>
        --bp-json <BP_Player_Search.uasset.json>
  python tools/rev/p06_agent55_probe.py --emit-evidence analysis/rev/p06_agent55_u13.json
  python tools/rev/p06_agent55_probe.py --print-vectors
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO_ROOT / "analysis" / "extraction" / "manifest.part-001.jsonl"

EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

# (name, virtual address, raw file offset, size) observed from PE section table.
SECTIONS = (
    (".text", 0x140001000, 0x600, 0x68EFC00),
    (".rdata", 0x1468F1000, 0x68F0200, 0x1D3AE00),
    (".data", 0x14862C000, 0x862B000, 0x1CB600),
)

# Full-function SHA-256 over the raw bytes at [va, va+size).
FUNC_SHA256 = (
    ("BCS_SearchModeCharacter::ctor", 0x144DC1F70, 0x14A,
     "f251374c4f058b35bbd1c28af4972bfe61fa872bb38341c614edfb0f643df361"),
    ("BCS_SearchModeCharacter::BeginPlay(slot111)", 0x144DC2150, 0x250,
     "ff7d4c12d77d0f1ac143925811082f197dd0fa3e90df2d58d01f4421f0a8da8b"),
    ("BCS_SearchModeCharacter::Recalc", 0x144DC20C0, 0x83,
     "e80e9323bd5ab57ffe9ac6208791f474b3695d041aad23bcf794ca9256d4accb"),
    ("BCS_SearchModeCharacter::EndPlay(slot112)", 0x144DC23A0, 0x55,
     "027ed9776c8845d172f5e95457d9cb86c5c7b1d08edaf77d9bdc4080ac05d74d"),
    ("BCS_SearchModeCharacter::OnSettingsChanged", 0x144DC2400, 0x42,
     "cc375d93818d82ca163c27f6b8a706bf1449c7291e1310cc2baee4f604d0d371"),
    ("BCS_SearchModeCharacterDataAsset::ctor", 0x144DC2450, 0x259,
     "e5675c4de43bde7b67a8081cb916cfe21d7c7a4137c84e61fe4fc21f86fc9704"),
    ("GetGameUserSettings", 0x144DB7280, 0x4F,
     "29a7f07ce458c16a5a621592837af88d538ed95743897f0474ed75c6013d81ba"),
    ("QuantizeSearchMoveSpeedPercent", 0x144DB7D20, 0xD5,
     "eab98d9cc4c3de8978b0c0162e350bf86a088c1d330d6a25c27b071d1487902a"),
    ("SetSearchMoveSpeedPercent", 0x144DB8D30, 0xE6,
     "e57117d54a51bc01f11c7a53cfd62a467786c768b24f137e4ef008e7fdc7d124"),
    ("BCS_GameUserSettings::ctor", 0x144D0E3F0, 0xE0,
     "92520563543be2460bb56edf1ee625fda2d34446751262f9ac6294df16fc63de"),
)

FUNC_PREFIX = (
    ("BCS_SearchModeCharacter::StaticClass", 0x144D05700, "4c8bdc4883ec7884c90f85a300000048"),
    ("BCS_SearchModeCharacterDataAsset::StaticClass", 0x144D07DF0, "4c8bdc4883ec7884c90f85a300000048"),
    ("BCS_GameUserSettings::StaticClass", 0x144D09080, "4c8bdc4883ec7884c90f85a700000048"),
    ("BCS_DeveloperSettings_UserSettings::StaticClass", 0x144CEC630, "4c8bdc4883ec7884c90f85a300000048"),
    ("BCS_AbilitySystemComponent::StaticClass", 0x144CC5BD0, "4c8bdc4883ec7884c90f85a700000048"),
    ("SIB_SteamNativeInputBridge::StaticClass", 0x144C65720, "4c8bdc4883ec7884c90f85a700000048"),
    ("BCS_SearchModeSubsystem::StaticClass", 0x144D061C0, "4c8bdc4883ec7884c90f85a700000048"),
    ("BCS_SearchModeCharacter::ctor_thunk", 0x144D0DF60, "488b014885c0740b488bd1488bc8e9fd"),
    ("BCS_SearchModeCharacterDataAsset::ctor_thunk", 0x144D0FC00, "488b094885c90f8544280b00c3cccccc"),
    ("BCS_SearchModeCharacter::deleting_dtor", 0x144D14F30, "48895c2408574883ec20488d054f6abf"),
    ("T_IsDemoBuild_FalseStub", 0x144480680, "32c0c3cccccccccccccccccccccccccc"),
    ("DemoBuild_JumpToFalseStub", 0x144D90F80, "e9fbf66effcccccccccccccccccccccc"),
)

VTABLES = (
    ("BCS_SearchModeCharacter vtable[111] (BeginPlay)", 0x14790B990 + 111 * 8, 0x144DC2150),
    ("BCS_SearchModeCharacter vtable[112] (EndPlay)", 0x14790B990 + 112 * 8, 0x144DC23A0),
)

UTF16_STRINGS = (
    ("class BCS_SearchModeCharacter", 0x14791AFD8, "BCS_SearchModeCharacter"),
    ("class BCS_SearchModeSubsystem", 0x14791B4A0, "BCS_SearchModeSubsystem"),
    ("class BCS_GameUserSettings", 0x1479067E0, "BCS_GameUserSettings"),
    ("class BCS_DeveloperSettings_UserSettings", 0x1478BC100, "BCS_DeveloperSettings_UserSettings"),
    ("class BCS_AbilitySystemComponent", 0x1478521B8, "BCS_AbilitySystemComponent"),
    ("class SIB_SteamNativeInputBridge", 0x147817AA0, "SIB_SteamNativeInputBridge"),
    ("FName MoveSpeed", 0x14793ADA0, "MoveSpeed"),
    ("FName CameraRotationSpeedRate", 0x14793ADB8, "CameraRotationSpeedRate"),
)

# Reflection property descriptor slot: slot qword0 = name ptr, slot+0x30 packed
# offset (offset << 16 | 1).  Independently proves native UPROPERTY offsets.
REFLECT_SLOTS = (
    ("SearchModeCharacterDataAsset", 0x1478EF400, 0x680),
    ("CameraRotationSpeedRate", 0x1478EF458, 0x688),
    ("SteamNativeBridge", 0x1478EF4B0, 0x690),
    ("AbilitySystem", 0x1478EF3B0, 0x678),
    ("SearchFieldOfView", 0x1478D14E0, 0x1E0),
    ("SearchMoveSpeedPercent", 0x1478D1580, 0x1E4),
    ("MinSearchMoveSpeedPercent", 0x1478A31A0, 0x114),
    ("MaxSearchMoveSpeedPercent", 0x1478A3240, 0x118),
    ("SearchMoveSpeedPercentInterval", 0x1478A3298, 0x11C),
    ("DefaultSearchMoveSpeedPercent", 0x1478A32E8, 0x120),
)

F32_CONSTANTS = (
    ("150.0f DataAsset MoveSpeed default", 0x146A1F590, "00001643", 150.0),
    ("1.0f DataAsset CameraRate default / actor+0x69c", 0x146926338, "0000803f", 1.0),
    ("0.01f percent scale", 0x1469262C8, "0ad7233c", 0.009999999776482582),
    ("1e-8f MaxWalkSpeed write epsilon", 0x14693DE04, "77cc2b32", 9.99999993922529e-09),
)
F64_CONSTANTS = (
    ("0.5 quantizer tie/rounding bias", 0x146926380, "000000000000e03f", 0.5),
)

# Exact instruction windows (hex) proving the formula / callback control flow.
CODE_WINDOWS = (
    ("BeginPlay speed formula @0x144dc229d", 0x144DC229D, 0x50,
     "f30f108f9c060000f30f598f98060000660f6ec10f5bc0f30f59050c40b601f30f59c8"
     "f30f108088020000f30f5cc10f54054d42b6010f2f052abbb7017608f30f118888020000"
     "488bcfe8d4e663fd33"),
    ("Recalc speed formula @0x144dc20e4", 0x144DC20E4, 0x60,
     "488b8330030000898ba80600004885c07447f30f108b9c060000f30f598b9806000066"
     "0f6ec10f5bc0f30f5905b341b601f30f59c8f30f108088020000f30f5cc10f5405f443"
     "b6010f2f05d1bcb7017608f30f1188880200004883c4205bc3cc"),
    ("OnSettingsChanged full body @0x144dc2400", 0x144DC2400, 0x42,
     "40574883ec20488bf9e8724effff4885c0742948895c2430488bc88b9fa8060000e8fa"
     "58ffff3bc3488b5c2430740d488bcf4883c4205fe984fcffff4883c4205fc3"),
    ("EndPlay full body @0x144dc23a0", 0x144DC23A0, 0x55,
     "48895c2408574883ec204883b9a0060000008bfa488bd97428e8c24effff4885c07413"
     "488b93a0060000488d88a8010000e8ea483bfc48c783a0060000000000008bd7488bcb"
     "488b5c24304883c4205fe98bf3ddfd"),
    ("Setter store+quantize head @0x144db8d3d", 0x144DB8D3D, 0x2D,
     "8991e401000033c9e8e638f3ff488bd84883b818010000007508488bc8e8b15863fc48"
     "8b8b1801000041ba0100"),
    ("Quantizer rounding @0x144db7dbc", 0x144DB7DBC, 0x20,
     "f20f580dbce5b601f2480f2dd148d1fa8bca410fafca03cb413bc9440f4cda45"),
)

# Byte patterns inside constructor bodies proving default initializers.
INIT_PATTERNS = (
    ("GameUserSettings SearchFieldOfView=80", 0x144D0E3F0, 0xE0, "c783e001000050000000"),
    ("GameUserSettings SearchMoveSpeedPercent=100", 0x144D0E3F0, 0xE0, "c783e401000064000000"),
    ("Character CameraRotationSpeedRate=1.0f", 0x144DC1F70, 0x14A, "c787880600000000803f"),
    ("Character speed multiplier=1.0f", 0x144DC1F70, 0x14A, "c7879c0600000000803f"),
    ("DevSettings Min=50", 0x144DB1F30, 0x1505, "c7821401000032000000"),
    ("DevSettings Max=130", 0x144DB1F30, 0x1505, "c7821801000082000000"),
    ("DevSettings Interval=10", 0x144DB1F30, 0x1505, "c7821c0100000a000000"),
    ("DevSettings Default=100", 0x144DB1F30, 0x1505, "c7822001000064000000"),
)

# Direct rel32 call sites (E8) for the quantizer and setter.
DIRECT_CALLS = (
    ("quantize <- 0x144d20c7e", 0x144D20C7E, 0x144DB7D20),
    ("quantize <- Recalc 0x144dc20d6", 0x144DC20D6, 0x144DB7D20),
    ("quantize <- BeginPlay 0x144dc227d", 0x144DC227D, 0x144DB7D20),
    ("quantize <- callback 0x144dc2421", 0x144DC2421, 0x144DB7D20),
    ("quantize <- 0x144e979e9", 0x144E979E9, 0x144DB7D20),
    ("setter <- 0x144d294be", 0x144D294BE, 0x144DB8D30),
    ("setter <- 0x144e95b8d", 0x144E95B8D, 0x144DB8D30),
)

RAW_PACKAGE_SIZE = 502
RAW_PACKAGE_SHA256 = "ff275bf960173879b232c58ffa893a9a8c462cb43449885429619b7e0b4861eb"
RAW_PACKAGE_BLAKE3_160 = "b14cd4d362d0a3e1ede10b3fbcc27c5e8a3c1f1ec3de48ed6b34d63097d25357"
RAW_PACKAGE_PAYLOAD = bytes.fromhex("000500008c430000c03f")  # SerialSize 10: 280.0f, 1.5f
RAW_PACKAGE_PAYLOAD_OFFSET = 0x1E4
RAW_PACKAGE_TAIL = bytes.fromhex("00000000c1832a9e")

F32_0_01 = struct.unpack("<f", bytes.fromhex("0ad7233c"))[0]


def va_to_raw(va: int) -> int | None:
    for _name, vaddr, raw, size in SECTIONS:
        if vaddr <= va < vaddr + size:
            return raw + (va - vaddr)
    return None


def read_bytes(data: bytes, va: int, size: int) -> bytes:
    off = va_to_raw(va)
    if off is None or off + size > len(data):
        raise ValueError(f"VA {va:#x} (+{size:#x}) is not mapped in the file")
    return data[off:off + size]


def read_u64(data: bytes, va: int) -> int:
    return struct.unpack("<Q", read_bytes(data, va, 8))[0]


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


def f32_hex(x: float) -> str:
    return "0x%08x" % struct.unpack("<I", struct.pack("<f", x))[0]


def quantize_search_move_speed_percent(
    value: int, minimum: int = 50, maximum: int = 130, interval: int = 10
) -> int:
    """Port of 0x144db7d20 / 0x144db8d30 (nearest step, ties round up).

    Assembly: I=max(1,interval); steps=max(1, trunc((max-min)/I));
    upper=min+steps*I; c=clamp(value,min,upper); d=c-min;
    x = 2.0*(double)d/(double)I + 0.5; n = cvtsd2si(x) (round-half-even);
    step = n >> 1; step=min(step,steps); return min + step*I.
    With non-negative d and integer I, floor((2*d+I)/(2*I)) reproduces the
    exact same result including the d/I = k+0.5 tie (cvtsd2si picks the
    even integer 2k+2, so step becomes k+1).
    """
    step_interval = max(1, interval)
    steps = max(1, int((maximum - minimum) / step_interval))
    upper = minimum + steps * step_interval
    clamped = min(max(value, minimum), upper)
    delta = clamped - minimum
    step = (2 * delta + step_interval) // (2 * step_interval)
    step = min(step, steps)
    return minimum + step * step_interval


def walk_speed(
    base_move_speed: float, quantized_percent: int, multiplier: float = 1.0
) -> float:
    """Port of the MaxWalkSpeed formula in 0x144dc2150 / 0x144dc20c0."""
    scaled_base = f32(f32(multiplier) * f32(base_move_speed))
    percent_scale = f32(f32(float(quantized_percent)) * F32_0_01)
    return f32(scaled_base * percent_scale)


def build_vectors() -> dict:
    pct_inputs = (
        -100, 0, 49, 50, 54, 55, 56, 57, 58, 59, 60, 64, 65, 74, 75, 84, 85,
        94, 95, 99, 100, 104, 105, 106, 109, 110, 114, 115, 116, 124, 125,
        126, 129, 130, 131, 200, 999,
    )
    quantizer = [
        {"input": v, "output": quantize_search_move_speed_percent(v)} for v in pct_inputs
    ]
    nondefault = [
        {"config": {"min": 0, "max": 100, "interval": 25}, "input": v,
         "output": quantize_search_move_speed_percent(v, 0, 100, 25)}
        for v in (-5, 0, 12, 13, 37, 50, 62, 63, 87, 88, 100, 150)
    ]
    bases = (("asset_Data_PlayerSearch_280", 280.0),
             ("class_default_150", 150.0),
             ("bp_cdo_105", 105.0))
    percents = (50, 60, 70, 80, 90, 100, 110, 120, 130)
    table = []
    for label, base in bases:
        for pct in percents:
            speed = walk_speed(base, pct)
            table.append({
                "profile": label,
                "base_move_speed": base,
                "percent": pct,
                "max_walk_speed": speed,
                "max_walk_speed_f32_hex": f32_hex(speed),
            })
    return {
        "quantizer_defaults": {"min": 50, "max": 130, "interval": 10, "default": 100},
        "quantizer_vectors": quantizer,
        "quantizer_alt_config_vectors": nondefault,
        "walk_speed_vectors": table,
    }


def check_exe(data: bytes) -> dict:
    result: dict = {
        "path": str(DEFAULT_EXE),
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "size_ok": len(data) == EXE_SIZE,
    }
    result["sha256_ok"] = result["sha256"] == EXE_SHA256

    functions = []
    for name, va, size, expected in FUNC_SHA256:
        actual = hashlib.sha256(read_bytes(data, va, size)).hexdigest()
        functions.append({"name": name, "va": va, "size": size,
                          "sha256": actual, "expected": expected, "ok": actual == expected})
    result["functions"] = functions

    prefixes = []
    for name, va, expected in FUNC_PREFIX:
        actual = read_bytes(data, va, 16).hex()
        prefixes.append({"name": name, "va": va, "hex": actual,
                         "expected": expected, "ok": actual == expected})
    result["prefixes"] = prefixes

    vtables = []
    for name, slot, expected in VTABLES:
        actual = read_u64(data, slot)
        vtables.append({"name": name, "slot": slot, "target": actual,
                        "expected": expected, "ok": actual == expected})
    result["vtables"] = vtables

    strings = []
    for name, va, expected in UTF16_STRINGS:
        raw = read_bytes(data, va, 2 * (len(expected) + 2))
        text = raw.decode("utf-16le", errors="replace").split("\x00")[0]
        strings.append({"name": name, "va": va, "text": text,
                        "expected": expected, "ok": text == expected})
    result["utf16_strings"] = strings

    reflections = []
    for name, slot, expected_offset in REFLECT_SLOTS:
        name_ptr = read_u64(data, slot)
        raw = read_bytes(data, name_ptr, 64).split(b"\x00")[0]
        prop_name = raw.decode("ascii", errors="replace")
        packed = read_u64(data, slot + 0x30)
        offset = (packed >> 16) & 0xFFFF
        low = packed & 0xFFFF
        ok = prop_name == name and offset == expected_offset and low == 1
        reflections.append({"name": name, "slot": slot, "name_ptr": name_ptr,
                            "prop_name": prop_name, "packed": packed,
                            "offset": offset, "expected_offset": expected_offset,
                            "ok": ok})
    result["reflect_slots"] = reflections

    f32s = []
    for name, va, expected_hex, expected_value in F32_CONSTANTS:
        raw = read_bytes(data, va, 4)
        value = struct.unpack("<f", raw)[0]
        f32s.append({"name": name, "va": va, "bytes": raw.hex(),
                     "expected_bytes": expected_hex, "value": value,
                     "expected_value": expected_value,
                     "ok": raw.hex() == expected_hex and value == expected_value})
    result["f32_constants"] = f32s

    f64s = []
    for name, va, expected_hex, expected_value in F64_CONSTANTS:
        raw = read_bytes(data, va, 8)
        value = struct.unpack("<d", raw)[0]
        f64s.append({"name": name, "va": va, "bytes": raw.hex(),
                     "expected_bytes": expected_hex, "value": value,
                     "expected_value": expected_value,
                     "ok": raw.hex() == expected_hex and value == expected_value})
    result["f64_constants"] = f64s

    windows = []
    for name, va, size, expected_hex in CODE_WINDOWS:
        raw = read_bytes(data, va, size)
        windows.append({"name": name, "va": va, "size": size,
                        "expected_sha256": hashlib.sha256(
                            bytes.fromhex(expected_hex)).hexdigest(),
                        "ok": raw.hex() == expected_hex})
    result["code_windows"] = windows

    inits = []
    for name, va, size, pattern_hex in INIT_PATTERNS:
        body = read_bytes(data, va, size)
        pattern = bytes.fromhex(pattern_hex)
        at = body.find(pattern)
        inits.append({"name": name, "va": va, "size": size, "pattern": pattern_hex,
                      "offset": (va + at) if at >= 0 else None, "ok": at >= 0})
    result["init_patterns"] = inits

    calls = []
    for name, site, target in DIRECT_CALLS:
        raw = read_bytes(data, site, 5)
        rel = struct.unpack("<i", raw[1:5])[0]
        actual = site + 5 + rel
        calls.append({"name": name, "site": site, "target": target,
                      "actual": actual,
                      "ok": raw[0] == 0xE8 and actual == target})
    result["direct_calls"] = calls

    result["all_ok"] = (
        result["size_ok"] and result["sha256_ok"]
        and all(g["ok"] for key in ("functions", "prefixes", "vtables",
                                    "utf16_strings", "reflect_slots",
                                    "f32_constants", "f64_constants",
                                    "code_windows", "init_patterns",
                                    "direct_calls")
                for g in result[key])
    )
    return result


def check_manifest(path: Path) -> dict:
    if not path.exists():
        return {"skipped": True, "path": str(path), "reason": "file not found"}
    needle = "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Search/Player/Data_PlayerSearch.uasset"
    entry = None
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if "Data_PlayerSearch.uasset" in line and needle in line:
                obj = json.loads(line)
                if obj.get("path") == needle:
                    entry = obj
                    break
    if entry is None:
        return {"skipped": False, "path": str(path), "ok": False, "reason": "entry not found"}
    out = {
        "skipped": False,
        "path": str(path),
        "manifest_path": entry.get("path"),
        "sha256": entry.get("sha256"),
        "size": entry.get("size"),
        "blake3_160": entry.get("blake3"),
        "verification_ok": (entry.get("verification") or {}).get("ok"),
        "ok": (entry.get("sha256") == RAW_PACKAGE_SHA256
               and entry.get("size") == RAW_PACKAGE_SIZE
               and entry.get("blake3") == RAW_PACKAGE_BLAKE3_160
               and (entry.get("verification") or {}).get("ok") is True),
    }
    return out


def check_raw_package(path: Path) -> dict:
    if not path.exists():
        return {"skipped": True, "path": str(path), "reason": "file not found"}
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    payload = raw[RAW_PACKAGE_PAYLOAD_OFFSET:RAW_PACKAGE_PAYLOAD_OFFSET + len(RAW_PACKAGE_PAYLOAD)]
    move_speed = struct.unpack("<f", raw[0x1E6:0x1EA])[0]
    camera_rate = struct.unpack("<f", raw[0x1EA:0x1EE])[0]
    checks = {
        "size_ok": len(raw) == RAW_PACKAGE_SIZE,
        "sha256_ok": sha == RAW_PACKAGE_SHA256,
        "header_ok": raw[:8] == bytes.fromhex("0000000078010000"),
        "payload_ok": payload == RAW_PACKAGE_PAYLOAD,
        "tail_ok": raw[-8:] == RAW_PACKAGE_TAIL,
        "move_speed_280_ok": move_speed == 280.0,
        "camera_rate_1_5_ok": camera_rate == 1.5,
        "strings_ok": all(s.encode("ascii") in raw for s in
                          ("Data_PlayerSearch", "MoveSpeed", "CameraRotationSpeedRate")),
    }
    return {
        "skipped": False,
        "path": str(path),
        "size": len(raw),
        "sha256": sha,
        "payload_offset": RAW_PACKAGE_PAYLOAD_OFFSET,
        "payload_hex": payload.hex(),
        "move_speed": move_speed,
        "move_speed_f32_hex": f32_hex(move_speed),
        "camera_rate": camera_rate,
        "camera_rate_f32_hex": f32_hex(camera_rate),
        "checks": checks,
        "ok": all(checks.values()),
    }


def check_data_json(path: Path) -> dict:
    if not path.exists():
        return {"skipped": True, "path": str(path), "reason": "file not found"}
    doc = json.loads(path.read_text(encoding="utf-8"))
    exports = doc.get("exports", [])
    root = exports[0] if exports else {}
    props = root.get("properties", [])
    bag = next((p for p in props if p.get("name") == "PropertyBag"), {})
    value = bag.get("value", {})
    descs = value.get("PropertyDescs", {}).get("items", [])
    names = [d.get("Name") for d in descs]
    types = [d.get("ValueType") for d in descs]
    expected_ids = [
        {"A": 968267513, "B": 1173918594, "C": 773116080, "D": 3586413942},
        {"A": 2657351939, "B": 1221003982, "C": 1335037374, "D": 1191538278},
    ]
    checks = {
        "class_ok": doc.get("cooked_class") == "BCS_SearchModeCharacterDataAsset",
        "export_name_ok": root.get("name") == "Data_PlayerSearch",
        "bag_present": bool(bag),
        "bag_is_instanced_propertybag": (
            bag.get("struct_type") == "InstancedPropertyBag"
            and bag.get("type") == "StructProperty"),
        "desc_count_2": len(descs) == 2,
        "names_order_ok": names == ["MoveSpeed", "CameraRotationSpeedRate"],
        "types_float_ok": types == ["Float", "Float"],
        "flags_edit_ok": [d.get("PropertyFlags") for d in descs] == ["Edit", "Edit"],
        "ids_ok": [d.get("ID") for d in descs] == expected_ids,
        "serial_size_10": value.get("SerialSize") == 10,
    }
    return {
        "skipped": False,
        "path": str(path),
        "asset_path": doc.get("asset_path"),
        "cooked_class": doc.get("cooked_class"),
        "descriptions": [
            {"name": d.get("Name"), "value_type": d.get("ValueType"),
             "property_flags": d.get("PropertyFlags"), "id": d.get("ID")}
            for d in descs
        ],
        "serial_size": value.get("SerialSize"),
        "checks": checks,
        "ok": all(checks.values()),
    }


def _find_export_property(doc: dict, export_name: str, prop_name: str):
    for export in doc.get("exports", []):
        if export.get("name") != export_name:
            continue
        for prop in export.get("properties", []):
            if prop.get("name") == prop_name:
                return prop.get("value")
    return None


def check_bp_json(path: Path) -> dict:
    if not path.exists():
        return {"skipped": True, "path": str(path), "reason": "file not found"}
    doc = json.loads(path.read_text(encoding="utf-8"))
    cdo = "Default__BP_Player_Search_C"
    asset_ref = _find_export_property(doc, cdo, "SearchModeCharacterDataAsset")
    ui_class = _find_export_property(doc, cdo, "Search Mode UI Class")
    is_won = _find_export_property(doc, cdo, "Is Won")
    max_walk = _find_export_property(doc, "CharMoveComp", "MaxWalkSpeed")
    max_crouch = _find_export_property(doc, "CharMoveComp", "MaxWalkSpeedCrouched")
    gravity = _find_export_property(doc, "CharMoveComp", "bApplyGravityWhileJumping")
    desired_rot = _find_export_property(doc, "CharMoveComp", "bUseControllerDesiredRotation")
    half_height = _find_export_property(doc, "CollisionCylinder", "CapsuleHalfHeight")
    camera_loc = _find_export_property(doc, "GameplayCamera_GEN_VARIABLE", "RelativeLocation")
    camera_loc = camera_loc if isinstance(camera_loc, dict) else {}
    bindings = []
    for export in doc.get("exports", []):
        if export.get("export_type") != "EnhancedInputActionDelegateBinding":
            continue
        for prop in export.get("properties", []):
            if prop.get("name") == "InputActionDelegateBindings":
                for item in (prop.get("value") or {}).get("items", []):
                    action = str(item.get("InputAction", ""))
                    bindings.append({
                        "input_action": action.rsplit(".", 1)[-1].rstrip("'"),
                        "trigger_event": item.get("TriggerEvent"),
                        "function": item.get("FunctionNameToBind"),
                    })
    expected_bindings = [
        {"input_action": "IA_Interact", "trigger_event": "ETriggerEvent::Started"},
        {"input_action": "IA_Move", "trigger_event": "ETriggerEvent::Triggered"},
        {"input_action": "IA_Look", "trigger_event": "ETriggerEvent::Triggered"},
    ]
    exported = {
        "cdo_SearchModeCharacterDataAsset": asset_ref,
        "cdo_SearchModeUI_Class": ui_class,
        "cdo_IsWon": is_won,
        "CharMoveComp_MaxWalkSpeed": max_walk,
        "CharMoveComp_MaxWalkSpeedCrouched": max_crouch,
        "CharMoveComp_bApplyGravityWhileJumping": gravity,
        "CharMoveComp_bUseControllerDesiredRotation": desired_rot,
        "CapsuleHalfHeight": half_height,
        "GameplayCamera_RelativeLocation": camera_loc,
        "EnhancedInputActionDelegateBindings": bindings,
    }
    checks = {
        "data_asset_ref_ok": isinstance(asset_ref, str)
        and "/Game/Bacchus/Gameplay/Search/Player/Data_PlayerSearch.Data_PlayerSearch" in asset_ref,
        "ui_class_ok": isinstance(ui_class, str) and "WB_SearchMode" in ui_class,
        "is_won_true": is_won is True,
        "max_walk_105": max_walk == 105.0,
        "max_walk_crouched_105": max_crouch == 105.0,
        "gravity_false": gravity is False,
        "desired_rotation_true": desired_rot is True,
        "capsule_half_height_90": half_height == 90.0,
        "camera_relative_location_0_0_65": (
            camera_loc.get("X") == 0.0 and camera_loc.get("Y") == 0.0
            and camera_loc.get("Z") == 65.0),
        "three_enhanced_input_bindings": [
            {"input_action": b["input_action"], "trigger_event": b["trigger_event"]}
            for b in bindings
        ] == expected_bindings,
    }
    return {
        "skipped": False,
        "path": str(path),
        "cooked_class": doc.get("cooked_class"),
        "values": exported,
        "checks": checks,
        "ok": all(checks.values()),
    }


def print_group(title: str, entries: list[dict], label_key: str = "name") -> None:
    bad = [e for e in entries if not e.get("ok")]
    print(f"[{'PASS' if not bad else 'FAIL'}] {title}: {len(entries) - len(bad)}/{len(entries)}")
    for e in bad:
        print(f"       FAIL {e.get(label_key)}")


def run_all(exe_path: Path, args) -> tuple[dict, bool]:
    data = exe_path.read_bytes()
    exe = check_exe(data)
    print(f"exe: {exe_path}")
    print(f"     size={exe['size']} sha256={exe['sha256']}")
    print(f"[{'PASS' if exe['size_ok'] else 'FAIL'}] exe size == {EXE_SIZE}")
    print(f"[{'PASS' if exe['sha256_ok'] else 'FAIL'}] exe sha256 == {EXE_SHA256}")
    for key, title in (
        ("functions", "function SHA-256 ranges"),
        ("prefixes", "function/class entry points"),
        ("vtables", "vtable slots 111/112"),
        ("utf16_strings", "UTF-16 class/FName strings"),
        ("reflect_slots", "reflection property slots/offsets"),
        ("f32_constants", "float constants"),
        ("f64_constants", "double constants"),
        ("code_windows", "formula/callback instruction windows"),
        ("init_patterns", "constructor default initializers"),
        ("direct_calls", "quantizer/setter direct call sites"),
    ):
        print_group(title, exe[key])

    optional = {
        "manifest": check_manifest(Path(args.manifest) if args.manifest else DEFAULT_MANIFEST),
        "raw_package": check_raw_package(Path(args.raw_package)) if args.raw_package else {"skipped": True, "reason": "not provided"},
        "data_json": check_data_json(Path(args.data_json)) if args.data_json else {"skipped": True, "reason": "not provided"},
        "bp_json": check_bp_json(Path(args.bp_json)) if args.bp_json else {"skipped": True, "reason": "not provided"},
    }
    all_ok = exe["all_ok"]
    for key, res in optional.items():
        if res.get("skipped"):
            print(f"[SKIP] {key}: {res.get('reason', 'not found')} ({res.get('path', '')})")
            continue
        print(f"[{'PASS' if res.get('ok') else 'FAIL'}] {key}: {res.get('path')}")
        all_ok = all_ok and bool(res.get("ok"))

    evidence = {
        "schema": "dgps4.p06.agent55.u13/1",
        "generator": "tools/rev/p06_agent55_probe.py",
        "scope": "p06 U13: Data_PlayerSearch PropertyBag decode + exe/BP consumer proof (MoveSpeed vs CameraRotationSpeedRate)",
        "image_base": hex(IMAGE_BASE),
        "exe": exe,
        "optional": optional,
        "model": build_vectors(),
        "confirmed_findings": [
            "Data_PlayerSearch is BCS_SearchModeCharacterDataAsset with a 2-entry InstancedPropertyBag: MoveSpeed(Float)=280.0f then CameraRotationSpeedRate(Float)=1.5f (SerialSize 10, payload 000500008c430000c03f).",
            "BCS_SearchModeCharacterDataAsset native defaults are MoveSpeed=150.0f and CameraRotationSpeedRate=1.0f (ctor 0x144dc2450).",
            "BCS_SearchModeCharacter slot 111 (BeginPlay 0x144dc2150) writes MoveSpeed to CharacterMovement(+0x330)->MaxWalkSpeed(+0x288), snapshots it at actor+0x698, and writes CameraRotationSpeedRate to actor+0x688.",
            "MaxWalkSpeed = actor+0x69c (1.0f) * actor+0x698 (base MoveSpeed) * (float(quantized_percent) * 0.01f), guarded by |current - target| > 1e-8f; identical in Recalc 0x144dc20c0.",
            "Quantized percent comes from BCS_GameUserSettings.SearchMoveSpeedPercent (+0x1e4, default 100) through quantizer 0x144db7d20 using BCS_DeveloperSettings_UserSettings (+0x114 Min=50, +0x118 Max=130, +0x11c Interval=10, +0x120 Default=100); null settings fall back to 100.",
            "BeginPlay binds callback 0x144dc2400 on GameUserSettings(+0x1a8) and stores the handle at actor+0x6a0; callback recomputes when quantized percent changes; slot 112 EndPlay 0x144dc23a0 removes the binding.",
            "BP_Player_Search CDO references Data_PlayerSearch, Is Won=true, Search Mode UI Class=WB_SearchMode, CharMoveComp MaxWalkSpeed=105 (pre-BeginPlay default), CapsuleHalfHeight=90; IA_Look consumes actor+0x688 via agent-2 K2 graph (CameraRotationSpeedRate).",
            "The prototype's 'camera Z 65' is not in Data_PlayerSearch: it is BP_Player_Search GameplayCamera_GEN_VARIABLE RelativeLocation=(0,0,65) on a GameplayCameraComponent; Data_PlayerSearch only has MoveSpeed and CameraRotationSpeedRate.",
            "Independent U14 cross-check: 0x144480680 is xor al,al; ret (32 c0 c3 cc) and 0x144d90f80 is a 5-byte jmp to it (DemoBuild condition always false).",
        ],
        "hypotheses_and_limits": [
            "The exact GameUserSettings +0x1a8 delegate property/event name is not symbol-resolved in the stripped exe; registration (0x144d43090), callback (0x144dc2400) and removal (0x141176cc0) behavior is proven from instructions.",
            "For exceptional dev-settings values where (max-min) is negative or interval <= 0, the quantizer was only verified for the shipping defaults (50/130/10); gameplay behavior for non-positive intervals follows the disassembled clamping but is untested on console.",
            "U13 is a host-side static/byte-level proof; no PS4/Orbis hardware run was performed by this helper slice.",
        ],
    }
    return evidence, all_ok


def print_vectors() -> None:
    vectors = build_vectors()
    print("quantizer default config 50..130 step 10 (input -> output):")
    print("  " + ", ".join(f"{v['input']}->{v['output']}" for v in vectors["quantizer_vectors"]))
    print("quantizer alt config min=0 max=100 interval=25:")
    print("  " + ", ".join(f"{v['input']}->{v['output']}" for v in vectors["quantizer_alt_config_vectors"]))
    print("MaxWalkSpeed (multiplier 1.0, float32 hex):")
    for row in vectors["walk_speed_vectors"]:
        print(f"  {row['profile']:28s} pct={row['percent']:3d} -> "
              f"{row['max_walk_speed']:.9g} {row['max_walk_speed_f32_hex']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exe", default=str(DEFAULT_EXE))
    parser.add_argument("--manifest", default=None,
                        help="extraction manifest JSONL (default repo analysis/extraction/manifest.part-001.jsonl)")
    parser.add_argument("--raw-package", default=None,
                        help="optional raw 502-byte Data_PlayerSearch.uasset")
    parser.add_argument("--data-json", default=None,
                        help="optional CookedJsonExport of Data_PlayerSearch.uasset.json")
    parser.add_argument("--bp-json", default=None,
                        help="optional CookedJsonExport of BP_Player_Search.uasset.json")
    parser.add_argument("--check", action="store_true", help="verify exe anchors and optional artifacts")
    parser.add_argument("--emit-evidence", default=None, metavar="PATH",
                        help="write derived evidence JSON to PATH")
    parser.add_argument("--print-vectors", action="store_true")
    args = parser.parse_args(argv)

    if args.print_vectors:
        print_vectors()
        if not (args.check or args.emit_evidence):
            return 0

    if not (args.check or args.emit_evidence):
        parser.print_help()
        return 0

    exe_path = Path(args.exe)
    if not exe_path.exists():
        print(f"ERROR: original exe not found at {exe_path}; run: python bin\\ps4-fetch.py ensure")
        return 2
    evidence, ok = run_all(exe_path, args)

    if args.emit_evidence:
        out = Path(args.emit_evidence)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(evidence, indent=2, sort_keys=False) + "\n", encoding="utf-8")
        print(f"wrote evidence: {out} ({out.stat().st_size} bytes)")

    print("OVERALL:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

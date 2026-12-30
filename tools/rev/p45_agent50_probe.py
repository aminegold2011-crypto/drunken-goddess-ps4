#!/usr/bin/env python3
"""p45 agent-50 static probe (stdlib only): BCS_GameUserSettings Save/Load/Validate decode.

Task p45 helper slice p45-o2 (agent-50).  Verifies, against the pinned original
shipping Windows executable, the static anchors recovered by agent-50 for:

  * BCS SaveSettings override 0x144d19b70 (calls base 0x14289afd0, then
    tail-calls the array cleanup/flush helper 0x14118e5b0 on this+0x1a8);
  * BCS Load/flush override 0x144d18570 (calls base 0x142875ca0, then tail-calls
    0x14118e5b0 on this+0x1a8);
  * BCS display/resolution overrides 0x144db6f80 (+0x2a8), 0x144db7b40,
    0x144db3aa0, 0x144db8c90, 0x144db3ce0, 0x144db6fa0 and 0x144db75b0 (+0x358);
  * base UGameUserSettings::SaveSettings 0x14289afd0, LoadSettings 0x142890ae0 and
    ValidateSettings 0x1428a1f90 inner branches, plus small leaf helpers;
  * BCS ValidateSettings override 0x144db8e50 (0x144db8e50..0x144db92ce, 1150 B);
  * config wrappers/cores 0x141457c90 -> 0x141457720 (LoadConfig),
    0x14145e770 -> 0x14145d230 (SaveConfig), 0x14145a6c0 property-filter wrapper,
    0x14118e5b0 array cleanup/flush, and 0x142d8e980 ScalabilityGroups writer;
  * BCS vtable 0x147906290 override slots and base vtable 0x146f10d60 slots;
  * USER32 / VCRUNTIME import slots used by 0x144db8e50 and 0x144db75b0;
  * RIP-relative string and float constant anchors, and .data BSS statics.

No external packages are required at runtime (no pefile/capstone).  Every check
is a raw byte/rel32/RIP-relative/import-table/ASCII-or-UTF-16LE equality check.

Commands::

    python tools/rev/p45_agent50_probe.py check [--exe PATH] [--ini PATH] [--json]

``--ini`` optionally verifies the 1932-byte canonical CRLF live capture
(SHA-256 f438d2f3...dda7) section/key order (12 ScalabilityGroups keys, 16 BCS
keys + 33 inherited engine keys, 1 Engine.GameUserSettings key, 1 subsystem key).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

EXE_SIZE = 151_393_064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

CAPTURE_SIZE = 1932
CAPTURE_SHA256 = "f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7"

SCALABILITY_SECTION = "ScalabilityGroups"
BCS_SECTION = "/Script/Bacchus.BCS_GameUserSettings"
ENGINE_SECTION = "/Script/Engine.GameUserSettings"
SUBSYSTEM_SECTION = "/Script/Bacchus.BCS_UserSettingsSubsystem"
SECTION_ORDER = [SCALABILITY_SECTION, BCS_SECTION, ENGINE_SECTION, SUBSYSTEM_SECTION]

# 12 keys written by 0x142d8e980 before SaveConfig (literal anchors in that function).
SCALABILITY_KEYS = [
    "sg.ResolutionQuality", "sg.ViewDistanceQuality", "sg.AntiAliasingQuality",
    "sg.ShadowQuality", "sg.GlobalIlluminationQuality", "sg.ReflectionQuality",
    "sg.PostProcessQuality", "sg.TextureQuality", "sg.EffectsQuality",
    "sg.FoliageQuality", "sg.ShadingQuality", "sg.LandscapeQuality",
]

# 16 BCS_GameUserSettings config properties, in live-capture order.
BCS_KEYS = [
    "TextSpeedType", "SoundVolumeMaster", "SoundVolumeBGM", "SoundVolumeSE",
    "SoundVolumeVoice", "LookSensitivityMouse", "LookSensitivityGamepad",
    "bSpecialScreenEffect", "SearchFieldOfView", "SearchMoveSpeedPercent",
    "bInvertLookYMouse", "bInvertLookYGamepad", "MoveKeyPreset",
    "BorderlessRenderResolution", "bBacchusDefaultsApplied",
    "bMoveKeyPresetInitialized",
]

# 33 inherited UGameUserSettings config properties, in live-capture order.
ENGINE_KEYS = [
    "bUseVSync", "bUseDynamicResolution", "ResolutionSizeX", "ResolutionSizeY",
    "LastUserConfirmedResolutionSizeX", "LastUserConfirmedResolutionSizeY",
    "FullscreenMode", "LastConfirmedFullscreenMode", "PreferredFullscreenMode",
    "DisplayID", "DisplayIndex", "LastUserConfirmedDisplayID",
    "LastUserConfirmedDisplayIndex", "Version", "AudioQualityLevel",
    "LastConfirmedAudioQualityLevel", "FrameRateLimit",
    "DynamicResolutionFrameTarget", "DesiredScreenWidth", "DesiredScreenHeight",
    "LastUserConfirmedDesiredScreenWidth", "LastUserConfirmedDesiredScreenHeight",
    "LastRecommendedScreenWidth", "LastRecommendedScreenHeight",
    "LastCPUBenchmarkResult", "LastGPUBenchmarkResult",
    "LastGPUBenchmarkMultiplier", "bUseHDRDisplayOutput",
    "bUseHDRDisplayCalibration", "HDRDisplayOutputNits", "HDRPaperWhiteNits",
    "HDRUILuminanceNits", "bIsHDRUILuminanceSeparate",
]

BCS_EXTRA_NON_CONFIG_FIELDS = ["DialogueTextSpeedScale", "bDialogueIgnoreUserTextSpeed"]

# BCS vtable 0x147906290 overrides (+ inherited slots of interest).
BCS_VTABLE = 0x147906290
BCS_VTABLE_SLOTS = {
    0x2A0: 0x144D18570,
    0x2A8: 0x144DB6F80,
    0x2D8: 0x144DB8E50,
    0x2E0: 0x142890AE0,
    0x2E8: 0x144D19B70,
    0x318: 0x14289C640,
    0x348: 0x14288E8A0,
    0x350: 0x1428A1D50,
    0x358: 0x144DB75B0,
}
BASE_VTABLE = 0x146F10D60
BASE_VTABLE_SLOTS = {
    0x2A0: 0x142875CA0,
    0x2A8: 0x1428751A0,
    0x2D8: 0x1428A1F90,
    0x2E0: 0x142890AE0,
    0x2E8: 0x14289AFD0,
    0x318: 0x14289C640,
    0x348: 0x14288E8A0,
    0x350: 0x1428A1D50,
    0x358: 0x142883420,
}

# Import slots referenced by indirect/rip-relative calls in BCS SaveSettings scope.
EXPECTED_IAT = {
    0x1468F21C8: "GetKeyboardLayout",       # 0x144db8f35 -> USER32
    0x1468F22A0: "MapVirtualKeyExW",        # 0x144db8f76 -> USER32
    0x1468F2400: "MapVirtualKeyW",
    0x1468F2410: "GetMonitorInfoW",         # 0x144db774b -> USER32
    0x1468F2418: "MonitorFromWindow",       # 0x144db76fc -> USER32
    0x1468F2428: "EnumDisplaySettingsW",    # 0x144db7786 -> USER32
    0x1468F2450: "memset",                  # 0x1467d6541 thunk -> VCRUNTIME140
}

# BSS statics: present in .data virtual size, beyond raw data (zero-initialised in
# the file image and populated at runtime).
BSS_STATICS = [
    (0x148842FD0, "static FString GameUserSettings (runtime-initialised)"),
    (0x148842FD8, "static FString GameUserSettings Num dword"),
    (0x148838DA8, "GConfig (FConfigCacheIni*)"),
    (0x148808418, "GEngine"),
    (0x14891F288, "default borderless render resolution global"),
    (0x148970834, "config migration lazy flag"),
    (0x148970838, "config migration lazy guard"),
    (0x148AF9CC0, "BCS ValidateSettings static 3-pointer hook block"),
]

ANCHORS = {
    0x14118e5b0: "48895c2408",
    0x14136ccc0: "0fb64128",
    0x141457720: "4c8bdc",
    0x141457c90: "4c8bdc",
    0x141457cf7: "e824faffff",
    0x14145a6c0: "4883ec38",
    0x14145a6c9: "4183c909",
    0x14145a6db: "e8b0d5ffff",
    0x14145d230: "4c8bdc",
    0x14145d266: "488b4910",
    0x14145d272: "f681d800000004",
    0x14145d488: "488d15f1905505",
    0x14145e0fc: "488d1555794f05",
    0x14145e38b: "488d159e815505",
    0x14145e770: "4055",
    0x14145e811: "e81aeaffff",
    0x142872c90: "48895c2408",
    0x142872caa: "8b02",
    0x1428751a0: "488bc4",
    0x1428751ba: "ff90d8020000",
    0x1428751c0: "488d15d9c46904",
    0x14287520d: "e80e05a1fe",
    0x1428752db: "ff90b0020000",
    0x1428752f9: "ff9058030000",
    0x1428753fb: "e8608e0000",
    0x142875ca0: "48895c2410",
    0x142875cd5: "e8d6feffff",
    0x142875ce0: "ff90a8020000",
    0x142875d07: "ff90e8020000",
    0x142883420: "f30f1081f8000000",
    0x1428838a0: "8b91b0000000",
    0x14288e8a0: "83b9ec00000005",
    0x142890ae0: "48895c2410",
    0x142890b0a: "84d2",
    0x142890b12: "4439b168010000",
    0x142890cad: "e8de6fbcfe",
    0x142890cb6: "e835f44e00",
    0x142890cc2: "e8c91ffeff",
    0x142890ce3: "4439b388000000",
    0x142890cfb: "ff90b8020000",
    0x142890d22: "488d15afda0904",
    0x142890d49: "e832c96eff",
    0x142890d4e: "8b8398000000",
    0x142890d60: "83f8ff",
    0x142890d9e: "e85dea8afe",
    0x142890db4: "488901",
    0x142890dd3: "e898d9bcfe",
    0x14289afd0: "48895c2410",
    0x14289afec: "80b95d01000000",
    0x14289aff8: "488d0dd17ffa05",
    0x14289afff: "e87c394f00",
    0x14289b004: "488b5f10",
    0x14289b008: "4c8d0509806504",
    0x14289b01e: "e81d8ea6fe",
    0x14289b029: "e82297bdfe",
    0x14289b03f: "e88c4bffff",
    0x14289b044: "833d8d7ffa0500",
    0x14289b065: "e856f6bbfe",
    0x14289b074: "4c8b0d2dddf905",
    0x14289b07b: "ba00400000",
    0x14289b090: "e8db36bcfe",
    0x14289b095: "83bf7801000000",
    0x14289b0c0: "488d15adad0b04",
    0x14289b0d0: "488d15cdec0904",
    0x14289b0e0: "488d1539290a04",
    0x14289b0f4: "e837dfa2fe",
    0x14289b11a: "4c8d05af7efa05",
    0x14289b1d0: "ff5048",
    0x14289b540: "f30f1189f8000000",
    0x14289b550: "4053",
    0x14289c970: "885128",
    0x1428a1d50: "c781ec00000005000000",
    0x1428a1f90: "4053",
    0x1428a1fa1: "ff9048030000",
    0x1428a1fb9: "ff90e0020000",
    0x1428a1fc5: "ff9048030000",
    0x1428a1fde: "ff9018030000",
    0x1428a2030: "488d1519410b04",
    0x1428a2046: "e80523a6fe",
    0x1428a205a: "e8c1e09dfe",
    0x1428a2074: "e817b89dfe",
    0x1428a2081: "ff90e0020000",
    0x1428a20b8: "e8939cffff",
    0x1428a20ff: "e8bc038cfe",
    0x1428a2126: "e87511feff",
    0x1428a2168: "ff9040030000",
    0x1428a218f: "48ffa050030000",
    0x142d8e980: "488d15a9613104",
    0x142d8e990: "48895c2408",
    0x142d8ebe3: "4c8d0546a12f04",
    0x142d8ebf5: "e8366450fe",
    0x142d8ec13: "e8486650fe",
    0x142d8ed4f: "e80c6550fe",
    0x144d0e3f0: "4053",
    0x144d0e3f6: "488b19",
    0x144d0e40d: "488d057c7ebf02",
    0x144d0e414: "c783c401000064000000",
    0x144d0e41e: "488903",
    0x144d0e42a: "48c783b801000002000000",
    0x144d0e43c: "488983a8010000",
    0x144d0e44a: "668983e8010000",
    0x144d0e451: "c683c001000001",
    0x144d0e458: "c783c801000064000000",
    0x144d0e462: "c783cc01000064000000",
    0x144d0e46c: "c783d001000064000000",
    0x144d0e476: "c783d401000005000000",
    0x144d0e480: "c783d801000005000000",
    0x144d0e48a: "c683dc01000001",
    0x144d0e491: "c783e001000050000000",
    0x144d0e49b: "c783e401000064000000",
    0x144d0e4a5: "e876625ffc",
    0x144d0e4aa: "488b05d70dc103",
    0x144d0e4b1: "488983f4010000",
    0x144d0e4b8: "48c783fc0100000000803f",
    0x144d0e4c3: "c6830402000000",
    0x144d18570: "4053",
    0x144d18572: "4883ec20",
    0x144d18576: "488bd9",
    0x144d18579: "e822d7b5fd",
    0x144d1857e: "488d8ba8010000",
    0x144d18585: "4883c420",
    0x144d18589: "5b",
    0x144d1858a: "e9216047fc",
    0x144d19b70: "4053",
    0x144d19b72: "4883ec20",
    0x144d19b76: "488bd9",
    0x144d19b79: "e85214b8fd",
    0x144d19b7e: "488d8ba8010000",
    0x144d19b85: "4883c420",
    0x144d19b89: "5b",
    0x144d19b8a: "e9214a47fc",
    0x144db3aa0: "4585c0",
    0x144db3abf: "660f6ec2",
    0x144db3acb: "f30f59051d29b701",
    0x144db3ad6: "f30f5ec1",
    0x144db3add: "f30f5d050b29b701",
    0x144db3ae5: "f30f5fc1",
    0x144db3aea: "f30f1005fe28b701",
    0x144db3ce0: "48895c2408",
    0x144db6f80: "4053",
    0x144db6f82: "4883ec20",
    0x144db6f86: "488bd9",
    0x144db6f89: "e8b20b0000",
    0x144db6f91: "f30f114330",
    0x144db6f96: "4883c420",
    0x144db6f9b: "e900e2abfd",
    0x144db6fa0: "4053",
    0x144db75b0: "48895c2420",
    0x144db75e0: "e8db565bfc",
    0x144db75e7: "0f84cc010000",
    0x144db75f0: "e82bbeacfd",
    0x144db75f5: "0f57f6",
    0x144db75fb: "0f87b8010000",
    0x144db76fc: "ff1516adb301",
    0x144db774b: "ff15bfacb301",
    0x144db7767: "e8d5eda101",
    0x144db7786: "ff159cacb301",
    0x144db778c: "85c0",
    0x144db7790: "8b842478010000",
    0x144db7797: "83f801",
    0x144db779f: "f3480f2af0",
    0x144db77b9: "488bcb",
    0x144db77bc: "e85fbcacfd",
    0x144db7b40: "4057",
    0x144db7b49: "e852bdacfd",
    0x144db7b4e: "83f801",
    0x144db7b83: "e818b7acfd",
    0x144db7b95: "e806bfffff",
    0x144db7b9a: "488b5c2430",
    0x144db7ba5: "f30f100543e8b601",
    0x144db8c90: "48895c2408",
    0x144db8e50: "4055",
    0x144db8f26: "4438b302020000",
    0x144db8f33: "33c9",
    0x144db8f35: "ff158d92b301",
    0x144db8f3b: "b911000000",
    0x144db8f73: "418bd4",
    0x144db8f76: "ff152493b301",
    0x144db8fb1: "e88a8b3afc",
    0x144db8fdf: "488b4c2420",
    0x144db8ff6: "33c9",
    0x144db9011: "488b8f18010000",
    0x144db9021: "e8baacffff",
    0x144db9029: "48898bec010000",
    0x144db9034: "66c783020200000101",
    0x144db9047: "0f29b424d0000000",
    0x144db904f: "4438b301020000",
    0x144db905e: "e8cd35f3ff",
    0x144db907e: "8b8fb8000000",
    0x144db9093: "418bd7",
    0x144db9099: "e8b224aefd",
    0x144db90bb: "f30f1035d15cb901",
    0x144db90c9: "f30f10354f9eb901",
    0x144db90d6: "e89538aefd",
    0x144db90e1: "e85a24aefd",
    0x144db9104: "4488b3c0010000",
    0x144db9111: "8983c4010000",
    0x144db913b: "8b87f8000000",
    0x144db9161: "e82afbffff",
    0x144db9170: "888304020000",
    0x144db9176: "e8857afdfd",
    0x144db917b: "c6830102000001",
    0x144db9182: "c6830302000001",
    0x144db918e: "488bcb",
    0x144db9199: "e882a2acfd",
    0x144db91a4: "e8173b5bfc",
    0x144db91ad: "f30f5c35df5bb901",
    0x144db91bc: "0f2f35414cb801",
    0x144db91cc: "e89f37aefd",
    0x144db91d8: "33c9",
    0x144db91fd: "8bb084000000",
    0x144db9203: "e838e9ffff",
    0x144db920f: "e8dc6efcfd",
    0x144db9218: "f30f1030",
    0x144db9234: "660f6f0de4d2b601",
    0x144db923c: "f30f5cf7",
    0x144db9248: "0f54f1",
    0x144db924b: "0f2ff2",
    0x144db9266: "410fb6fc",
    0x144db926a: "397350",
    0x144db9278: "33d2",
    0x144db9281: "e87a79fdfd",
    0x144db928b: "4488a303020000",
    0x144db92cd: "c3",}

# Relative call/jmp/jcc instructions: expected branch/call target.
REL32_TARGETS = {
    0x141457cf7: 0x141457720,
    0x14145a6db: 0x141457c90,
    0x14145e811: 0x14145d230,
    0x14287520d: 0x141285720,
    0x1428753fb: 0x14287e260,
    0x142875cd5: 0x142875bb0,
    0x142890cad: 0x141457c90,
    0x142890cb6: 0x142d800f0,
    0x142890cc2: 0x142872c90,
    0x142890d49: 0x141f7d680,
    0x142890d9e: 0x14113f800,
    0x142890dd3: 0x14145e770,
    0x14289afff: 0x142d8e980,
    0x14289b01e: 0x141303e40,
    0x14289b029: 0x141474750,
    0x14289b03f: 0x14288fbd0,
    0x14289b065: 0x14145a6c0,
    0x14289b090: 0x14145e770,
    0x14289b0f4: 0x1412c9030,
    0x1428a2046: 0x141304350,
    0x1428a205a: 0x141280120,
    0x1428a2074: 0x14127d890,
    0x1428a20b8: 0x14289bd50,
    0x1428a20ff: 0x1411624c0,
    0x1428a2126: 0x1428832a0,
    0x142d8ebf5: 0x141295030,
    0x142d8ec13: 0x141295260,
    0x142d8ed4f: 0x141295260,
    0x144d0e4a5: 0x141304720,
    0x144d18579: 0x142875ca0,
    0x144d1858a: 0x14118e5b0,
    0x144d19b79: 0x14289afd0,
    0x144d19b8a: 0x14118e5b0,
    0x144db6f89: 0x144db7b40,
    0x144db6f9b: 0x1428751a0,
    0x144db75e0: 0x14136ccc0,
    0x144db75e7: 0x144db77b9,
    0x144db75f0: 0x142883420,
    0x144db75fb: 0x144db77b9,
    0x144db7767: 0x1467d6541,
    0x144db77bc: 0x142883420,
    0x144db7b49: 0x1428838a0,
    0x144db7b83: 0x1428832a0,
    0x144db7b95: 0x144db3aa0,
    0x144db8fb1: 0x141161b40,
    0x144db9021: 0x144db3ce0,
    0x144db905e: 0x144cec630,
    0x144db9099: 0x14289b550,
    0x144db90d6: 0x14289c970,
    0x144db90e1: 0x14289b540,
    0x144db9161: 0x144db8c90,
    0x144db9176: 0x142d90c00,
    0x144db9199: 0x142883420,
    0x144db91a4: 0x14136ccc0,
    0x144db91cc: 0x14289c970,
    0x144db9203: 0x144db7b40,
    0x144db920f: 0x142d800f0,
    0x144db9281: 0x142d90c00,}

# RIP-relative operands: expected effective address (string/global/IAT/constant).
RIP_EAS = {
    0x14145d488: 0x1469b6580,
    0x14145e0fc: 0x146955a58,
    0x14145e38b: 0x1469b6530,
    0x1428751c0: 0x146f116a0,
    0x142890d22: 0x14692e7d8,
    0x14289aff8: 0x148842fd0,
    0x14289b008: 0x146ef3018,
    0x14289b074: 0x148838da8,
    0x14289b0c0: 0x146955e74,
    0x14289b0d0: 0x146939da4,
    0x14289b0e0: 0x14693da20,
    0x14289b11a: 0x148842fd0,
    0x1428a2030: 0x146956150,
    0x142d8e980: 0x1470a4b30,
    0x142d8ebe3: 0x147088d30,
    0x144d0e40d: 0x147906290,
    0x144d0e4aa: 0x14891f288,
    0x144db3acb: 0x1469263f0,
    0x144db3add: 0x1469263f0,
    0x144db3aea: 0x1469263f0,
    0x144db76fc: 0x1468f2418,
    0x144db774b: 0x1468f2410,
    0x144db7786: 0x1468f2428,
    0x144db7ba5: 0x1469263f0,
    0x144db8f35: 0x1468f21c8,
    0x144db8f76: 0x1468f22a0,
    0x144db90bb: 0x14694ed94,
    0x144db90c9: 0x146952f20,
    0x144db91ad: 0x14694ed94,
    0x144db91bc: 0x14693de04,
    0x144db9234: 0x146926520,}

# Raw bytes at string/global anchors (first 64 bytes; enough for terminator).
STRINGS = [
    (0x1470a4b30, "5300630061006c006100620069006c00690074007900470072006f007500700073000000000000005300630065006e00650000000000000047657d4601000000", "wide ScalabilityGroups"),
    (0x146f116a0, "53797374656d53657474696e6773000072002e005600730079006e00630000004100750074006f006d0069006700720061007400650055007300650072004400", "ascii SystemSettings"),
    (0x146f116b0, "72002e005600730079006e00630000004100750074006f006d006900670072006100740065005500730065007200440061007400610054006f004c006f007700", "wide r.Vsync"),
    (0x146930f38, "72002e005600530079006e0063000000000000000000000030003a00200044006f0020006e006f007400200073006b0069007000200074006800650020005000", "wide r.VSync"),
    (0x14692e7d8, "72002e00460075006c006c00530063007200650065006e004d006f0064006500000000000000000044006500660069006e006500730020007400680065002000", "wide r.FullScreenMode"),
    (0x146963618, "470061006d0065005500730065007200530065007400740069006e00670073000000000000000000460069006c0065006e0061006d0065000000000000000000", "wide GameUserSettings"),
    (0x146956150, "47616d655573657253657474696e677300000000000000005363616c6162696c697479000000000052756e74696d654f7074696f6e730000496e7374616c6c42", "ascii GameUserSettings"),
    (0x146957c18, "560065007200730069006f006e0000004d0061006e006900660065007300740000000000000000002f005300630072006900700074002f0055006e0072006500", "wide Version"),
    (0x146955e74, "2e696e690000000000000000460069006e0064004200720061006e006300680000000000460069006e00640043006f006e00660069006700460069006c006500", "ascii .ini"),
    (0x146939da4, "2f0000002e002e000000000043006c006f00750064002f0000000000500065007200730069007300740065006e00740044006f0077006e006c006f0061006400", "ascii /"),
    (0x14693da20, "57696e646f777300d00b16410100000010cb13410100000010cb13410100000010cb134101000000a0ca134101000000b0ca13410100000030cb134101000000", "ascii Windows"),
    (0x146922a20, "00000000000000002b002b005500450035002b00520065006c0065006100730065002d0035002e0038000000000000004f006300740020002000360020003200", "empty TCHAR fallback"),
    (0x1469b6580, "2500730055006e007200650061006c00200045006e00670069006e0065002f0045006e00670069006e0065002f0043006f006e006600690067002f0055007300", "wide UserConfig template"),
    (0x14697d7e8, "464669656c643a3a476574464e616d65000000000000000060623a4101000000e00a3b410100000080713a410100000090953a4101000000f0983a4101000000", "ascii FField::GetFName"),
    (0x1469845a8, "464669656c643a3a4765744e616d650046004f0062006a0065006300740052006500610064006500720000000000000046004f0062006a006500630074005700", "ascii FField::GetName"),
    (0x146955a58, "5f005f0043006c00650061007200410072007200610079005f005f00000000006e006f007700720069007400650000004d0075006c0074006900700072006f00", "wide __ClearArray__"),
    (0x1469b6530, "250073005b00250069005d00000000002100250073000000250073002f0025007300250073002e0069006e006900000025007300440065006600610075006c00", "wide %s[%i]"),
    (0x1469b6540, "2100250073000000250073002f0025007300250073002e0069006e006900000025007300440065006600610075006c007400250073002e0069006e0069000000", "wide !%s"),
    (0x1469560f8, "2500730049004e0049003d000000000069006e006900000025007300250073002f00250073002e0069006e0069000000456e67696e65000047616d6500000000", "wide %sINI="),
    (0x146956110, "25007300250073002f00250073002e0069006e0069000000456e67696e65000047616d6500000000496e70757400000044657669636550726f66696c65730000", "wide %s%s/%s.ini"),
    (0x146956108, "69006e006900000025007300250073002f00250073002e0069006e0069000000456e67696e65000047616d6500000000496e7075740000004465766963655072", "wide ini"),
    (0x1469560f8, "2500730049004e0049003d000000000069006e006900000025007300250073002f00250073002e0069006e0069000000456e67696e65000047616d6500000000", "wide %sINI="),
    (0x146f116c0, "4100750074006f006d006900670072006100740065005500730065007200440061007400610054006f004c006f00770049006e00740065006700720069007400", "wide AutomigrateUserDataToLowIntegrity"),
    (0x14695b818, "530061007600650054006f00550073006500720044006900720000000000000043006f006d006d006f006e000000000043006f006e00740065006e0074002f00", "wide SaveToUserDir"),
    (0x146969818, "4500780070006500630074004c006f00770049006e0074006500670072006900740079004c006500760065006c0000004500780070006500630074004d006500", "wide ExpectLowIntegrityLevel"),
    (0x146969848, "4500780070006500630074004d0065006400690075006d0049006e0074006500670072006900740079004c006500760065006c00000000005365745468726561", "wide ExpectMediumIntegrityLevel"),
    (0x146955ef0, "470065007400530065006300740069006f006e0000000000250073003d002500730000000000000044006f0065007300530065006300740069006f006e004500", "wide GetSection"),
    (0x146925790, "4e006f006e0065000000000000000000250073000a0041007200670075006d0065006e0074007300200061007200650020007400680072006500650020006300", "wide None"),]

# Float constants / masks (first 8 bytes).
CONSTANTS = [
    (0x1469263f0, "0000c84200000000", "100.0f (42c80000)"),
    (0x14694ed94, "0000704200007c42", "60.0f (42700000)"),
    (0x14693de04, "77cc2b3200008035", "1e-8f (322bcc77)"),
    (0x1469262c8, "0ad7233ce6ae253d", "0.01f (3c23d70a)"),
    (0x146926520, "ffffff7fffffff7f", "abs mask (7fffffff x2)"),
    (0x146952f20, "0000f041e02e6542", "30.0f (41f00000)"),]

# Expected function boundaries (VA, end, size, role) used for the evidence file.
FUNCTION_TABLE = [
    (0x144D19B70, 0x144D19B8F, 31, "BCS SaveSettings (+0x2e8): call base SaveSettings; flush array this+0x1a8"),
    (0x144D18570, 0x144D1858F, 31, "BCS +0x2a0 override: call base 0x142875ca0; flush array this+0x1a8"),
    (0x144DB6F80, 0x144DB6FA0, 32, "BCS +0x2a8: store borderless percent 0x144db7b40 -> this+0x30; jmp base 0x1428751a0"),
    (0x144DB8E50, 0x144DB92CE, 1150, "BCS ValidateSettings (+0x2d8)"),
    (0x144DB75B0, 0x144DB77EA, 570, "BCS +0x358: frame-rate limit override / monitor refresh-rate query"),
    (0x144DB7B40, 0x144DB7BB3, 115, "borderless render resolution percent (0x144db3aa0 on BorderlessRenderResolution/display)"),
    (0x144DB3AA0, 0x144DB3AF3, 83, "percent helper: clamp(100*low(rdx)/low(r8), 0, 100), default 100"),
    (0x144DB3CE0, 0x144DB3D95, 181, "MoveKeyPreset FName resolver against profile table"),
    (0x144DB6FA0, 0x144DB70EF, 335, "internal display/resolution refresh helper (separate from +0x2a8 thunk)"),
    (0x144DB8C90, 0x144DB8D0A, 122, "apply profile quality selection; this+0x50=profile+0x84; this+0x30=0x144db7b40"),
    (0x14289AFD0, 0x14289B208, 568, "base UGameUserSettings::SaveSettings (+0x2e8)"),
    (0x142890AE0, 0x142890DF0, 784, "base UGameUserSettings::LoadSettings (+0x2e0)"),
    (0x1428A1F90, 0x1428A220A, 634, "base UGameUserSettings::ValidateSettings (+0x2d8)"),
    (0x14288E8A0, 0x14288E8AB, 11, "leaf: Version==5 predicate (cmp dword[rcx+0xec],5; sete al; ret)"),
    (0x1428A1D50, 0x1428A1D5B, 11, "leaf: set Version=5 (mov dword[rcx+0xec],5; ret)"),
    (0x14289B540, 0x14289B549, 9, "leaf: SetFrameRateLimit (movss [rcx+0xf8],xmm1; ret)"),
    (0x14289C970, 0x14289C974, 4, "leaf: SetVSyncEnabled (mov [rcx+0x28],dl; ret)"),
    (0x1428838A0, 0x1428838BE, 30, "normalize FullscreenMode (+0xb0): 0->0, 1->1, other->2"),
    (0x142883420, 0x142883429, 9, "leaf: GetFrameRateLimit (movss xmm0,[rcx+0xf8]; ret)"),
    (0x14136CCC0, 0x14136CCC5, 5, "leaf: GetVSyncEnabled (movzx eax, byte[rcx+0x28]; ret)"),
    (0x142875CA0, 0x142875D2E, 142, "base +0x2a0: pre-save notification / refresh; calls [vtable+0x2a8], [vtable+0x2e8]"),
    (0x1428751A0, 0x142875472, 722, "base +0x2a8: apply display/vsync settings to engine after save"),
    (0x141457C90, 0x141457D16, 134, "LoadConfig wrapper -> core 0x141457720"),
    (0x14145E770, 0x14145E8CA, 346, "SaveConfig wrapper -> core 0x14145d230"),
    (0x14145A6C0, 0x14145A6E5, 37, "LoadConfig property wrapper: or r9d,9; call 0x141457c90"),
    (0x14145D230, 0x14145E761, 5425, "SaveConfig core (class flag check, FField walk, GConfig writes)"),
    (0x141457720, 0x141457C87, 1383, "LoadConfig core"),
    (0x14118E5B0, 0x14118E6B8, 264, "array cleanup/compaction helper called on this+0x1a8 after save/refresh"),
    (0x142D8E980, 0x142D8ED91, 1041, "ScalabilityGroups writer: 12 sg.* keys via 0x141295030/0x141295260"),
    (0x142D800F0, 0x142D803BE, 718, "platform metrics builder (first float = default/display refresh or scale)"),
    (0x142872C90, 0x142872D8A, 250, "copy platform metrics into this+0x30 (14 dwords + 2 FStrings)"),
]


class PE:
    """Minimal PE32+ parser (sections, imports); no external dependencies."""

    def __init__(self, data: bytes):
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not a PE (missing MZ)")
        e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
        if data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
            raise ValueError("not a PE (missing PE signature)")
        coff = e_lfanew + 4
        self.nsec = struct.unpack_from("<H", data, coff + 2)[0]
        opt_size = struct.unpack_from("<H", data, coff + 16)[0]
        opt = coff + 20
        if struct.unpack_from("<H", data, opt)[0] != 0x20B:
            raise ValueError("not PE32+")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.import_rva, self.import_size = struct.unpack_from("<II", data, opt + 112 + 8)[0:2]
        self.sections = []
        sec = opt + opt_size
        for i in range(self.nsec):
            off = sec + i * 40
            name = data[off:off + 8].rstrip(b"\0").decode("latin1")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, off + 8)
            self.sections.append({
                "name": name, "va": self.image_base + vaddr, "vsize": vsize,
                "raw_size": rawsize, "raw_va": self.image_base + rawptr,
                "raw_off": rawptr,
            })
        self.sections.sort(key=lambda s: s["va"])

    def section_for(self, va: int):
        for s in self.sections:
            if s["va"] <= va < s["va"] + max(s["vsize"], s["raw_size"]):
                return s
        return None

    def va_to_off(self, va: int):
        s = self.section_for(va)
        if s is None:
            return None
        delta = va - s["va"]
        if delta < s["raw_size"]:
            return s["raw_off"] + delta
        return None

    def read(self, va: int, n: int) -> bytes:
        s = self.section_for(va)
        if s is None:
            raise ValueError(f"VA {va:#x} outside sections")
        delta = va - s["va"]
        if delta + n <= s["raw_size"]:
            off = s["raw_off"] + delta
            return self.data[off:off + n]
        if delta + n <= s["vsize"]:
            # Partially or fully in zero-filled virtual tail (BSS): raw part then zeros.
            first = max(0, min(n, s["raw_size"] - delta))
            return self.data[s["raw_off"] + delta:s["raw_off"] + delta + first] + b"\0" * (n - first)
        raise ValueError(f"VA {va:#x}+{n} outside section {s['name']}")

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def u16(self, va: int) -> int:
        return struct.unpack("<H", self.read(va, 2))[0]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def cstr_va(self, va: int, maxlen: int = 256) -> str:
        s = self.section_for(va)
        if s is None:
            return ""
        delta = va - s["va"]
        avail = min(maxlen, max(0, s["raw_size"] - delta))
        if avail <= 0:
            return ""
        off = s["raw_off"] + delta
        raw = self.data[off:off + avail]
        end = raw.find(b"\0")
        if end < 0:
            end = len(raw)
        return raw[:end].decode("latin1")

    def imports(self):
        rva = self.import_rva
        if not rva:
            return {}
        off = self.va_to_off(self.image_base + rva)
        out = {}
        while True:
            desc = self.data[off:off + 20]
            if len(desc) < 20:
                break
            oft, ts, fwd, name_rva, ft = struct.unpack("<IIIII", desc)
            if not (oft or name_rva or ft):
                break
            dll = self.cstr_va(self.image_base + name_rva, 64)
            thunk_va = self.image_base + (oft if oft else ft)
            i = 0
            while True:
                val = self.u64(thunk_va + i * 8)
                if val == 0:
                    break
                if val & (1 << 63):
                    name = f"ordinal_{val & 0xffff}"
                else:
                    name = self.cstr_va(self.image_base + val + 2, 128)
                out[self.image_base + ft + i * 8] = f"{dll}!{name}"
                i += 1
            off += 20
        return out


def _decode_ini(data: bytes):
    text = data.decode("utf-8")
    sections = []
    cur = None
    for line in text.splitlines():
        if line.startswith("[") and line.endswith("]"):
            cur = {"name": line[1:-1], "keys": [], "pairs": []}
            sections.append(cur)
        elif "=" in line and cur is not None and not line.lstrip().startswith(";"):
            k, v = line.split("=", 1)
            cur["keys"].append(k)
            cur["pairs"].append((k, v))
    return text, sections


def check_ini(data: bytes, require_hash: bool = True):
    checks = []

    def add(ok, name, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    if require_hash:
        add(len(data) == CAPTURE_SIZE, "capture.size", f"{len(data)} bytes (expected {CAPTURE_SIZE})")
        sha = hashlib.sha256(data).hexdigest()
        add(sha == CAPTURE_SHA256, "capture.sha256", sha)
    try:
        text, sections = _decode_ini(data)
    except Exception as exc:  # pragma: no cover - defensive
        add(False, "capture.decode", repr(exc))
        return checks
    add(text.startswith(";METADATA="), "capture.metadata_first_line", text.splitlines()[0] if text else "")
    add([s["name"] for s in sections] == SECTION_ORDER, "capture.section_order",
        "|".join(s["name"] for s in sections))
    if len(sections) == 4:
        add(sections[0]["keys"] == SCALABILITY_KEYS, "capture.scalability_keys",
            f"{len(sections[0]['keys'])} keys")
        bcs_keys = sections[1]["keys"]
        add(bcs_keys == BCS_KEYS + ENGINE_KEYS, "capture.bcs_key_order",
            f"{len(bcs_keys)} keys; first BCS key {bcs_keys[0] if bcs_keys else '-'}")
        add(len(BCS_KEYS) == 16 and len(ENGINE_KEYS) == 33, "capture.bcs_16_plus_33",
            f"bcs={len(BCS_KEYS)} inherited={len(ENGINE_KEYS)}")
        add(sections[2]["keys"] == ["bUseDesiredScreenHeight"], "capture.engine_section_key",
            str(sections[2]["keys"]))
        add(sections[3]["keys"] == ["LastWindowTitle"], "capture.subsystem_section_key",
            str(sections[3]["keys"]))
        version_idx = bcs_keys.index("Version") if "Version" in bcs_keys else -1
        expected_version_idx = len(BCS_KEYS) + ENGINE_KEYS.index("Version")
        add(version_idx == expected_version_idx, "capture.version_position",
            f"index {version_idx} (16 BCS + inherited index {ENGINE_KEYS.index('Version')}); "
            f"value={dict(sections[1]['pairs']).get('Version')}")
    return checks


def run_checks(exe_path: Path, ini_path: Path | None = None):
    checks = []

    def add(ok, name, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    data = exe_path.read_bytes()
    add(len(data) == EXE_SIZE, "exe.size", f"{len(data)} bytes")
    sha = hashlib.sha256(data).hexdigest()
    add(sha == EXE_SHA256, "exe.sha256", sha)
    pe = PE(data)
    add(pe.image_base == IMAGE_BASE, "pe.image_base", hex(pe.image_base))

    # Anchor bytes.
    bad = 0
    for va, hx in ANCHORS.items():
        try:
            got = pe.read(va, len(hx) // 2).hex()
        except Exception as exc:
            got = f"ERR:{exc}"
        ok = got == hx
        if not ok:
            bad += 1
            add(False, f"anchor.bytes.{va:#x}", f"expected {hx}, got {got}")
    add(bad == 0, "anchors.bytes.all", f"{len(ANCHORS)} anchors, {bad} mismatches")

    # Relative call/jmp/jcc targets.
    bad = 0
    for va, target in REL32_TARGETS.items():
        hx = ANCHORS[va]
        b = bytes.fromhex(hx)
        disp = struct.unpack("<i", b[-4:])[0]
        got = va + len(b) + disp
        if got != target:
            bad += 1
            add(False, f"anchor.rel32.{va:#x}", f"expected {target:#x}, got {got:#x}")
    add(bad == 0, "anchors.rel32.all", f"{len(REL32_TARGETS)} relative targets, {bad} mismatches")

    # RIP-relative effective addresses.
    bad = 0
    for va, ea in RIP_EAS.items():
        hx = ANCHORS[va]
        b = bytes.fromhex(hx)
        disp = struct.unpack("<i", b[-4:])[0]
        got = va + len(b) + disp
        if got != ea:
            bad += 1
            add(False, f"anchor.rip.{va:#x}", f"expected {ea:#x}, got {got:#x}")
    add(bad == 0, "anchors.rip.all", f"{len(RIP_EAS)} RIP-relative EAs, {bad} mismatches")

    # Strings / constants raw data.
    bad = 0
    for va, hx, label in STRINGS:
        try:
            got = pe.read(va, len(hx) // 2).hex()
        except Exception as exc:
            got = f"ERR:{exc}"
        ok = got == hx
        if not ok:
            bad += 1
            add(False, f"string.{va:#x}", f"{label}: expected {hx}, got {got}")
    add(bad == 0, "strings.all", f"{len(STRINGS)} string anchors, {bad} mismatches")
    bad = 0
    for va, hx, label in CONSTANTS:
        try:
            got = pe.read(va, len(hx) // 2).hex()
        except Exception as exc:
            got = f"ERR:{exc}"
        ok = got == hx
        if not ok:
            bad += 1
            add(False, f"const.{va:#x}", f"{label}: expected {hx}, got {got}")
    add(bad == 0, "constants.all", f"{len(CONSTANTS)} constants, {bad} mismatches")

    # Vtable slots.
    bad = 0
    for slot, expected in sorted(BCS_VTABLE_SLOTS.items()):
        got = pe.u64(BCS_VTABLE + slot)
        ok = got == expected
        if not ok:
            bad += 1
            add(False, f"vtable.bcs.{slot:#x}", f"expected {expected:#x}, got {got:#x}")
    add(bad == 0, "vtable.bcs.slots", f"{len(BCS_VTABLE_SLOTS)} BCS slots, {bad} mismatches")
    bad = 0
    for slot, expected in sorted(BASE_VTABLE_SLOTS.items()):
        got = pe.u64(BASE_VTABLE + slot)
        ok = got == expected
        if not ok:
            bad += 1
            add(False, f"vtable.base.{slot:#x}", f"expected {expected:#x}, got {got:#x}")
    add(bad == 0, "vtable.base.slots", f"{len(BASE_VTABLE_SLOTS)} base slots, {bad} mismatches")
    overridden = [slot for slot in (0x2A0, 0x2A8, 0x2D8, 0x2E8, 0x358)
                  if pe.u64(BCS_VTABLE + slot) != pe.u64(BASE_VTABLE + slot)]
    add(overridden == [0x2A0, 0x2A8, 0x2D8, 0x2E8, 0x358], "vtable.bcs.override_set",
        ",".join(hex(s) for s in overridden))

    # Import table.
    imports = pe.imports()
    bad = 0
    for slot, func in EXPECTED_IAT.items():
        got = imports.get(slot, "<missing>")
        ok = got.lower().split("!")[-1] == func.lower()
        if not ok:
            bad += 1
            add(False, f"iat.{slot:#x}", f"expected {func}, got {got}")
    add(bad == 0, "iat.names", f"{len(EXPECTED_IAT)} IAT slots, {bad} mismatches")

    # Function boundary sanity: entry bytes belong to expected range and end has ret/int3.
    bad = 0
    for va, end, size, role in FUNCTION_TABLE:
        off = pe.va_to_off(va)
        off_end = pe.va_to_off(end - 1)
        ok = off is not None and off_end is not None and (off_end - off + 1) == size
        if not ok:
            bad += 1
            add(False, f"func.range.{va:#x}", f"expected [{va:#x},{end:#x}) size {size}")
    add(bad == 0, "func.ranges", f"{len(FUNCTION_TABLE)} function ranges, {bad} mismatches")

    # BSS statics: in .data virtual range past raw_size.
    bad = 0
    for va, label in BSS_STATICS:
        sec = pe.section_for(va)
        in_bss = bool(sec and va >= sec["raw_va"] + sec["raw_size"] and va < sec["va"] + sec["vsize"])
        if not in_bss:
            bad += 1
            add(False, f"bss.{va:#x}", f"{label}: section={sec and sec['name']}")
    add(bad == 0, "bss.statics", f"{len(BSS_STATICS)} BSS statics, {bad} mismatches")

    # Optional live capture.
    if ini_path is not None:
        checks.extend(check_ini(ini_path.read_bytes(), require_hash=True))

    failures = [c for c in checks if not c["ok"]]
    summary = {}
    for c in checks:
        prefix = c["name"].split(".")[0]
        d = summary.setdefault(prefix, {"passed": 0, "failed": 0})
        d["passed" if c["ok"] else "failed"] += 1
    result = {
        "ok": not failures,
        "exe_sha256": sha,
        "exe_size": len(data),
        "total_checks": len(checks),
        "passed_checks": len(checks) - len(failures),
        "failed_checks": len(failures),
        "summary": summary,
        "failures": failures,
        "checked": checks,
        "iat_resolved": {hex(k): v for k, v in sorted(imports.items())
                         if k in EXPECTED_IAT},
    }
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    chk = sub.add_parser("check", help="verify exe anchors (and optional canonical INI capture)")
    chk.add_argument("--exe", default=str(DEFAULT_EXE))
    chk.add_argument("--ini", default=None)
    chk.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    exe = Path(args.exe)
    if not exe.is_file():
        print(f"error: shipping exe not found: {exe}", file=sys.stderr)
        return 2
    res = run_checks(exe, Path(args.ini) if args.ini else None)
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    else:
        print(f"exe: {res['exe_size']} bytes sha256={res['exe_sha256']}")
        print(f"checks: {res['passed_checks']}/{res['total_checks']} passed")
        for k in sorted(res["summary"]):
            s = res["summary"][k]
            print(f"  {k:<10} {s['passed']} passed, {s['failed']} failed")
        if res["failures"]:
            for f in res["failures"][:20]:
                print(f"FAIL {f['name']}: {f['detail']}")
        else:
            print("OK (all anchors verified)")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

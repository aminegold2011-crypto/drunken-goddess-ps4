"""Deterministic shipping-exe probe for p06 agent-34's U04 asset-side slice.

Evidence gathered from the original Windows UE 5.8 shipping executable kept at
C:\\dgps4-cache\\original (never committed):
  * PE identity (size + SHA-256 + image base)
  * Capstone-verified function hashes, constants, call edges and call scans
  * Unicorn execution of the real 0x144e2e120 sparse-map getter body and the
    real 0x144e36370 is-default predicate body against synthetic memory
  * pure-Python merge/reset/asset cross-check vectors

Outputs:
  analysis/rev/p06_agent34_findings.json
  analysis/rev/p06_agent34_vectors.json

Usage (from repo root):
  python tools/rev/p06_agent34_probe.py
  python tools/rev/p06_agent34_probe.py --check
  python tools/rev/p06_agent34_probe.py --exe <path> --out-dir <dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

try:
    import pefile
    from capstone import CS_ARCH_X86, CS_MODE_64, Cs
    from unicorn import UC_ARCH_X86, UC_MODE_64, Uc
    from unicorn.x86_const import (
        UC_X86_REG_RAX,
        UC_X86_REG_RCX,
        UC_X86_REG_RDX,
        UC_X86_REG_RSP,
        UC_X86_REG_XMM0,
    )
except ImportError as exc:  # pragma: no cover - environment diagnostic
    raise SystemExit(
        "p06_agent34_probe requires pefile, capstone and unicorn: " + str(exc)
    )

# Make sibling model importable regardless of cwd.
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import p06_agent34_model as model  # noqa: E402

DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK"
    r"\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_EXE_SIZE = 151_393_064
EXPECTED_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
EXPECTED_IMAGE_BASE = 0x140000000

LOOKUP_START = 0x144E2E120
LOOKUP_END = 0x144E2E1A7
PREDICATE_START = 0x144E36370
PREDICATE_END = 0x144E363B0

# Function hashes computed from the shipping exe.  Every range is the exact
# function body (pdata where available; explicit range for leaf functions
# without pdata entries, 0x144e2e120 and 0x144e36370).
FUNCTION_SPECS: list[dict[str, Any]] = [
    {
        "name": "soul_GetSpecialDrinkRateMultiplier_impl",
        "start": 0x144E2E120,
        "end": 0x144E2E1A7,
        "sha256": "8fbf2df8cfb8a9c5c3e48ee8cf5b4cf09ee8434570aa0f5ad07510aa0097c459",
        "pdata": None,
        "role": "exact special-drink sparse-map lookup; default 1.0f",
    },
    {
        "name": "soul_merge_next_round_effect",
        "start": 0x144E36190,
        "end": 0x144E3634D,
        "sha256": "4f36c55f590b049a1a409a5390718ee26ff65a6205597c032f7c1fcd6ba9f1c7",
        "pdata": "0x14818f410",
        "role": "merge NextRoundEffect into BCS_SoulModifierTotals",
    },
    {
        "name": "soul_next_round_effect_is_default",
        "start": 0x144E36370,
        "end": 0x144E363B0,
        "sha256": "1dd812a1ea90b0701170333be09941a513567ffc24ccdf0182a45c96776940a2",
        "pdata": None,
        "role": "is-default predicate for BCS_SoulNextRoundEffect",
    },
    {
        "name": "soul_reset_modifier_totals",
        "start": 0x144E365B0,
        "end": 0x144E36789,
        "sha256": "c148c90c3584a59ef3dfd6edaafe0445f3612474aceb0a7a4671fa40397eda73",
        "pdata": "0x1484c215c",
        "role": "reset BCS_SoulModifierTotals + map",
    },
    {
        "name": "soul_round_rebuild_with_pending_effects",
        "start": 0x144E29B90,
        "end": 0x144E29D9B,
        "sha256": "99f3ad1fff665e6ec0955cd51cfc29c15011f85e5f2c857db7dfdd94b1a65b8e",
        "pdata": "0x1481a7234",
        "role": "reset totals, loop pending soul IDs, merge each +0x1d8 effect",
    },
    {
        "name": "soul_GetEffectiveRequiredCoin_impl",
        "start": 0x144E2D9E0,
        "end": 0x144E2DA78,
        "sha256": "ec0b68a2489f84b008b08f7c59549f93c16ae51f2829627e7c78bf7c7c1817f1",
        "pdata": "0x1484c16bc",
        "role": "coin requirement; uses 0x144e0ab30+0x40, NOT 0x144e2e120",
    },
    {
        "name": "soul_AcquireSoul_impl",
        "start": 0x144E293E0,
        "end": 0x144E29B7A,
        "sha256": "a3a5a89746e5a77bc6dd3983dfb925894d68a5bfed8d8f163b6d6843052c3a31",
        "pdata": "0x1484c16ec",
        "role": "acquire flow; predicate at 0x144e29aa1 appends pending next-round soul",
    },
]

CAN_ACQUIRE_RANGE = (0x144E2A6D0, 0x144E2A9AC)
CAN_ACQUIRE_PDATA_CHUNKS = [
    (0x144E2A6D0, 0x144E2A75A),
    (0x144E2A75A, 0x144E2A7D4),
    (0x144E2A7D4, 0x144E2A7F2),
    (0x144E2A800, 0x144E2A85E),
    (0x144E2A860, 0x144E2A8A1),
    (0x144E2A8A1, 0x144E2A999),
    (0x144E2A999, 0x144E2A9AC),
]

CALL_EDGE_SPECS: list[dict[str, Any]] = [
    {
        "caller": "UFUNCTION wrapper 0x144d218a0",
        "site": 0x144D21916,
        "target": 0x144E2E120,
    },
    {
        "caller": "unidentified result helper 0x144dee180",
        "site": 0x144DEEBA3,
        "target": 0x144E2E120,
    },
    {
        "caller": "round rebuild 0x144e29b90",
        "site": 0x144E29C56,
        "target": 0x144E36190,
    },
    {
        "caller": "round rebuild 0x144e29b90",
        "site": 0x144E29BC9,
        "target": 0x144E365B0,
    },
    {
        "caller": "totals clear helper 0x144e2cd30",
        "site": 0x144E2CD40,
        "target": 0x144E365B0,
    },
    {
        "caller": "save read helper 0x144e31ec0",
        "site": 0x144E32436,
        "target": 0x144E365B0,
    },
    {
        "caller": "save/load helper 0x144e344b0",
        "site": 0x144E346C7,
        "target": 0x144E365B0,
    },
    {
        "caller": "AcquireSoul 0x144e293e0",
        "site": 0x144E29AA1,
        "target": 0x144E36370,
    },
    {
        "caller": "GetEffectiveRequiredCoin 0x144e2d9e0",
        "site": 0x144E2D9FB,
        "target": 0x144E2DC40,
    },
    {
        "caller": "GetEffectiveRequiredCoin 0x144e2d9e0",
        "site": 0x144E2DA08,
        "target": 0x144E0AB30,
    },
    {
        "caller": "CanAcquireSoul 0x144e2a6d0",
        "site": 0x144E2A72D,
        "target": 0x144E2DC40,
    },
    {
        "caller": "CanAcquireSoul 0x144e2a6d0",
        "site": 0x144E2A75F,
        "target": 0x144E2DC40,
    },
    {
        "caller": "CanAcquireSoul 0x144e2a6d0",
        "site": 0x144E2A76C,
        "target": 0x144E0AB30,
    },
]

RAW_BYTE_SPECS: list[dict[str, Any]] = [
    {
        "label": "lookup_entry_mov_eax_rcx_2d0",
        "va": 0x144E2E120,
        "hex": "8b81d0020000",
    },
    {
        "label": "predicate_entry_movss_xmm0_rcx",
        "va": 0x144E36370,
        "hex": "f30f1001",
    },
    {
        "label": "reset_sets_totals_coin_multiplier_1p0f",
        "va": 0x144E36624,
        "hex": "c741100000803f",
    },
    {
        "label": "merge_accumulators_and_coin_multiplier_sequence",
        "va": 0x144E36199,
        "hex": (
            "8b42084c8bf101018b420c01410c8b4204014104"
            "f30f1002f30f594110f30f114110"
        ),
    },
    {
        "label": "merge_default_map_value_1p0f",
        "va": 0x144E36277,
        "hex": "c74424700000803f",
    },
    {
        "label": "merge_boost_multiply_existing_value",
        "va": 0x144E36312,
        "hex": "f30f104320f30f594004f30f114004",
    },
]

CONSTANT_SPECS: list[dict[str, Any]] = [
    {
        "label": "lookup_default_1p0f",
        "va": 0x146926338,
        "hex": "0000803f",
    },
    {
        "label": "predicate_epsilon_1e_8f",
        "va": 0x14693DE04,
        "hex": "77cc2b32",
    },
    {
        "label": "predicate_abs_mask_16b",
        "va": 0x146926520,
        "hex": "ffffff7fffffff7fffffff7fffffff7f",
    },
    {
        "label": "reset_template_constant_16b",
        "va": 0x14692AB90,
        "hex": "0000000080000000ffffffff00000000",
    },
]


class ExeImage:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.data = path.read_bytes()
        self.pe = pefile.PE(data=self.data, fast_load=True)
        self.image_base = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections: list[tuple[str, int, int, int]] = []
        for section in self.pe.sections:
            name = section.Name.rstrip(b"\0").decode("ascii", "replace")
            self.sections.append(
                (
                    name,
                    section.VirtualAddress,
                    max(section.Misc_VirtualSize, section.SizeOfRawData),
                    section.PointerToRawData,
                )
            )

    def offset(self, va: int) -> int:
        rva = va - self.image_base
        for _name, virtual_address, virtual_size, raw_off in self.sections:
            if virtual_address <= rva < virtual_address + virtual_size:
                return raw_off + (rva - virtual_address)
        raise ValueError(f"VA not mapped in PE sections: {va:#x}")

    def read(self, va: int, size: int) -> bytes:
        off = self.offset(va)
        return self.data[off : off + size]

    def disasm(self, start: int, end: int | None = None, size: int | None = None):
        if end is not None:
            size = end - start
        if size is None:
            raise ValueError("end or size required")
        md = Cs(CS_ARCH_X86, CS_MODE_64)
        md.detail = True
        return list(md.disasm(self.read(start, size), start))

    def fn_sha256(self, start: int, end: int) -> str:
        return hashlib.sha256(self.read(start, end - start)).hexdigest()


def decode_direct_call_target(img: ExeImage, site: int) -> tuple[bool, int | None, str]:
    insns = img.disasm(site, size=16)
    if not insns:
        return False, None, "no instruction decoded"
    ins = insns[0]
    if ins.mnemonic != "call" or not ins.operands or ins.operands[0].type != 2:
        return False, None, f"{ins.mnemonic} {ins.op_str}"
    return True, int(ins.operands[0].imm), f"{ins.mnemonic} {ins.op_str}"


def direct_calls(img: ExeImage, start: int, end: int) -> list[dict[str, Any]]:
    out = []
    for ins in img.disasm(start, end=end):
        if (
            ins.mnemonic in ("call", "jmp")
            and ins.operands
            and ins.operands[0].type == 2
        ):
            out.append(
                {
                    "site": ins.address,
                    "site_hex": f"0x{ins.address:x}",
                    "mnemonic": ins.mnemonic,
                    "target": int(ins.operands[0].imm),
                    "target_hex": f"0x{int(ins.operands[0].imm):x}",
                }
            )
    return out


def build_lookup_vectors() -> list[dict[str, Any]]:
    def vector(
        vid: str,
        description: str,
        key: int,
        expected_bits: int,
        *,
        num: int,
        free_count: int,
        hash_size: int,
        bucket_mode: str,
        buckets: list[int],
        elements: list[dict[str, int]],
    ) -> dict[str, Any]:
        return {
            "id": vid,
            "description": description,
            "key": key,
            "expected_bits": expected_bits,
            "map": {
                "num": num,
                "free_count": free_count,
                "hash_size": hash_size,
                "bucket_mode": bucket_mode,
                "buckets": buckets,
                "elements": elements,
            },
        }

    single_buckets = [-1] * 8
    single_buckets[100 & 7] = 0
    single_map = [{"key": 100, "value_bits": 0x40000000, "next": -1}]

    collision_buckets = [-1] * 8
    collision_buckets[5 & 7] = 1
    collision_elements = [
        {"key": 5, "value_bits": 0x40100000, "next": -1},   # 2.25f
        {"key": 13, "value_bits": 0x40600000, "next": 0},   # 3.5f -> chain to 0
    ]

    exact_buckets = [-1] * 4
    exact_buckets[7 & 3] = 0
    zero_buckets = [-1] * 4
    zero_buckets[0] = 0
    high_buckets = [-1] * 8
    high_buckets[0xFFFFFFFE & 7] = 0

    return [
        vector(
            "empty_map_default",
            "Num==FreeCount==0 returns 1.0f before reading buckets/elements",
            70,
            0x3F800000,
            num=0,
            free_count=0,
            hash_size=0,
            bucket_mode="inline",
            buckets=[],
            elements=[],
        ),
        vector(
            "all_free_stale_map_default",
            "Num==FreeCount>0 returns 1.0f even with stale elements/buckets",
            70,
            0x3F800000,
            num=2,
            free_count=2,
            hash_size=8,
            bucket_mode="external",
            buckets=[],
            elements=[{"key": 70, "value_bits": 0x40800000, "next": -1}],
        ),
        vector(
            "single_hit_external_bucket",
            "single entry key 100 returns stored 2.0f",
            100,
            0x40000000,
            num=1,
            free_count=0,
            hash_size=8,
            bucket_mode="external",
            buckets=single_buckets,
            elements=single_map,
        ),
        vector(
            "single_miss_external_bucket",
            "bucket maps to key 100; lookup key 101 returns default 1.0f",
            101,
            0x3F800000,
            num=1,
            free_count=0,
            hash_size=8,
            bucket_mode="external",
            buckets=single_buckets,
            elements=single_map,
        ),
        vector(
            "collision_chain_head_hit",
            "key 13 is bucket head and returns 3.5f",
            13,
            0x40600000,
            num=2,
            free_count=0,
            hash_size=8,
            bucket_mode="external",
            buckets=collision_buckets,
            elements=collision_elements,
        ),
        vector(
            "collision_chain_tail_hit",
            "key 5 is second in chain via next=0 and returns 2.25f",
            5,
            0x40100000,
            num=2,
            free_count=0,
            hash_size=8,
            bucket_mode="external",
            buckets=collision_buckets,
            elements=collision_elements,
        ),
        vector(
            "collision_chain_miss",
            "key 21 hashes to same bucket but is absent in chain -> 1.0f",
            21,
            0x3F800000,
            num=2,
            free_count=0,
            hash_size=8,
            bucket_mode="external",
            buckets=collision_buckets,
            elements=collision_elements,
        ),
        vector(
            "exact_float_bits_passthrough",
            "stored value bits 0xbf800001 are returned bit-exactly",
            7,
            0xBF800001,
            num=1,
            free_count=0,
            hash_size=4,
            bucket_mode="external",
            buckets=exact_buckets,
            elements=[{"key": 7, "value_bits": 0xBF800001, "next": -1}],
        ),
        vector(
            "inline_bucket_hit",
            "bucket ptr null selects inline +0x300 array; key 70 -> 4.0f",
            70,
            0x40800000,
            num=1,
            free_count=0,
            hash_size=2,
            bucket_mode="inline",
            buckets=[0, -1],
            elements=[{"key": 70, "value_bits": 0x40800000, "next": -1}],
        ),
        vector(
            "inline_bucket_miss",
            "inline bucket 1 is -1 for key 71 -> default 1.0f",
            71,
            0x3F800000,
            num=1,
            free_count=0,
            hash_size=2,
            bucket_mode="inline",
            buckets=[0, -1],
            elements=[{"key": 70, "value_bits": 0x40800000, "next": -1}],
        ),
        vector(
            "key_zero_hit",
            "key 0 can be stored and found (merge skips ID 0, getter does not)",
            0,
            0x40400000,
            num=1,
            free_count=0,
            hash_size=4,
            bucket_mode="external",
            buckets=zero_buckets,
            elements=[{"key": 0, "value_bits": 0x40400000, "next": -1}],
        ),
        vector(
            "u32_high_bit_key",
            "mov r9d,edx zero-extends key; 0xfffffffe & 7 = bucket 6 -> 1.5f",
            0xFFFFFFFE,
            0x3FC00000,
            num=1,
            free_count=0,
            hash_size=8,
            bucket_mode="external",
            buckets=high_buckets,
            elements=[
                {"key": 0xFFFFFFFE, "value_bits": 0x3FC00000, "next": -1}
            ],
        ),
    ]


def build_predicate_vectors() -> list[dict[str, Any]]:
    return [
        {
            "id": "default_noop",
            "description": "coin 1.0f, dwords 0, draw count 0, boosts empty",
            "effect": {},
            "expected": True,
        },
        {
            "id": "coin_multiplier_2x",
            "description": "CoinGainedMultiplier 2.0f is not within 1e-8f of 1.0f",
            "effect": {"coin_bits": 0x40000000},
            "expected": False,
        },
        {
            "id": "coin_nextafter_1p0",
            "description": "next f32 above 1.0f (0x3f800001) fails epsilon check",
            "effect": {"coin_bits": 0x3F800001},
            "expected": False,
        },
        {
            "id": "coin_prev_1p0",
            "description": "next f32 below 1.0f (0x3f7fffff) fails epsilon check",
            "effect": {"coin_bits": 0x3F7FFFFF},
            "expected": False,
        },
        {
            "id": "dword4_nonzero",
            "description": "dword +0x04 nonzero -> not default",
            "effect": {"dword_4": 1},
            "expected": False,
        },
        {
            "id": "dword8_nonzero",
            "description": "dword +0x08 nonzero -> not default",
            "effect": {"dword_8": 1},
            "expected": False,
        },
        {
            "id": "dwordc_nonzero",
            "description": "dword +0x0c nonzero -> not default",
            "effect": {"dword_c": 1},
            "expected": False,
        },
        {
            "id": "draw_count_zero_explicit",
            "description": "DrawSkillItemCount 0 -> default",
            "effect": {"draw_skill_item_count": 0},
            "expected": True,
        },
        {
            "id": "draw_count_positive",
            "description": "DrawSkillItemCount 1 -> not default",
            "effect": {"draw_skill_item_count": 1},
            "expected": False,
        },
        {
            "id": "draw_count_negative",
            "description": "signed cmp jg: -1 <= 0 passes",
            "effect": {"draw_skill_item_count": -1},
            "expected": True,
        },
        {
            "id": "boost_present_rate_2x",
            "description": "SpecialDrinkRateBoosts Num=1 -> not default",
            "effect": {
                "boosts": [{"drink_id": 70, "rate_bits": 0x40000000}]
            },
            "expected": False,
        },
        {
            "id": "boost_present_identity_rate",
            "description": "predicate checks boost count only; count=1 -> not default even if rate=1.0f",
            "effect": {
                "boosts": [{"drink_id": 70, "rate_bits": 0x3F800000}]
            },
            "expected": False,
        },
        {
            "id": "candidates_count_ignored",
            "description": "predicate never reads candidate array count at +0x20; still default when count<=0 and boosts empty",
            "effect": {
                "draw_skill_item_count": 0,
                "draw_candidates_count": 3,
            },
            "expected": True,
        },
    ]


def build_totals_vectors() -> list[dict[str, Any]]:
    return [
        {
            "id": "reset_clears_dirty_totals_and_map",
            "steps": [
                {
                    "op": "seed_dirty",
                    "dword_0": 11,
                    "dword_4": 22,
                    "dword_8": 33,
                    "dword_c": 44,
                    "coin_bits": 0x40400000,
                    "map_bits": {"70": 0x40000000},
                },
                {"op": "reset"},
            ],
            "lookup_keys": [70],
            "expected": {
                "dword_0": 0,
                "dword_4": 0,
                "dword_8": 0,
                "dword_c": 0,
                "coin_bits": 0x3F800000,
                "map_bits": {},
                "lookup_bits": {"70": 0x3F800000},
            },
        },
        {
            "id": "merge_scalar_fields_and_coin_multiplier",
            "steps": [
                {"op": "reset"},
                {
                    "op": "merge",
                    "coin_bits": 0x40000000,
                    "dword_4": 3,
                    "dword_8": 5,
                    "dword_c": 7,
                },
            ],
            "lookup_keys": [],
            "expected": {
                "dword_0": 5,
                "dword_4": 3,
                "dword_8": 0,
                "dword_c": 7,
                "coin_bits": 0x40000000,
                "map_bits": {},
                "lookup_bits": {},
            },
        },
        {
            "id": "merge_two_effects_and_boost_stacking",
            "steps": [
                {"op": "reset"},
                {
                    "op": "merge",
                    "coin_bits": 0x40000000,
                    "dword_4": 1,
                    "dword_8": 2,
                    "dword_c": 3,
                    "boosts": [
                        {"drink_id": 70, "rate_bits": 0x40000000}
                    ],
                },
                {
                    "op": "merge",
                    "coin_bits": 0x3FC00000,
                    "dword_4": 4,
                    "dword_8": 5,
                    "dword_c": 6,
                    "boosts": [
                        {"drink_id": 70, "rate_bits": 0x40400000},
                        {"drink_id": 100, "rate_bits": 0x40200000},
                    ],
                },
            ],
            "lookup_keys": [50, 70, 100],
            "expected": {
                "dword_0": 7,
                "dword_4": 5,
                "dword_8": 0,
                "dword_c": 9,
                "coin_bits": 0x40400000,
                "map_bits": {"70": 0x40C00000, "100": 0x40200000},
                "lookup_bits": {
                    "50": 0x3F800000,
                    "70": 0x40C00000,
                    "100": 0x40200000,
                },
            },
        },
        {
            "id": "merge_skips_drink_id_zero_and_unresolved",
            "steps": [
                {"op": "reset"},
                {
                    "op": "merge",
                    "boosts": [
                        {"drink_id": 0, "rate_bits": 0x40000000},
                        {
                            "drink_id": 70,
                            "rate_bits": 0x40000000,
                            "resolved": False,
                        },
                        {"drink_id": 100, "rate_bits": 0x40000000},
                    ],
                },
            ],
            "lookup_keys": [0, 70, 100],
            "expected": {
                "dword_0": 0,
                "dword_4": 0,
                "dword_8": 0,
                "dword_c": 0,
                "coin_bits": 0x3F800000,
                "map_bits": {"100": 0x40000000},
                "lookup_bits": {
                    "0": 0x3F800000,
                    "70": 0x3F800000,
                    "100": 0x40000000,
                },
            },
        },
    ]


class SyntheticEmulator:
    """Unicorn harness executing the real leaf functions on synthetic memory."""

    THIS = 0x20000000
    ELEMENTS = 0x21000000
    BUCKETS = 0x21001000
    STACK = 0x22000000
    SENTINEL = 0x23000000
    STACK_SIZE = 0x20000
    SP_OFFSET = 0x18000

    def __init__(self, img: ExeImage) -> None:
        self.img = img
        self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        # Code pages: lookup 0x144e2e120 and predicate 0x144e36370.
        for page, start, end in (
            (0x144E2E000, LOOKUP_START, LOOKUP_END),
            (0x144E36000, PREDICATE_START, PREDICATE_END),
        ):
            self.mu.mem_map(page, 0x2000)
            self.mu.mem_write(start, img.read(start, end - start))
        # Constants pages used by the leaf functions.
        for page in (0x146926000, 0x14693D000):
            self.mu.mem_map(page, 0x1000)
            self.mu.mem_write(page, img.read(page, 0x1000))
        # Synthetic object/element/bucket/stack/sentinel pages.
        self.mu.mem_map(self.THIS, 0x1000)
        self.mu.mem_map(self.ELEMENTS, 0x2000)
        self.mu.mem_map(self.STACK, self.STACK_SIZE)
        self.mu.mem_map(self.SENTINEL, 0x1000)
        self.mu.mem_write(self.SENTINEL, b"\xcc")

    def _call(self, start: int, rcx: int, rdx: int = 0) -> int:
        sp = self.STACK + self.SP_OFFSET
        self.mu.mem_write(sp, struct.pack("<Q", self.SENTINEL))
        self.mu.reg_write(UC_X86_REG_RSP, sp)
        self.mu.reg_write(UC_X86_REG_RCX, rcx)
        self.mu.reg_write(UC_X86_REG_RDX, rdx)
        self.mu.reg_write(UC_X86_REG_XMM0, 0)
        self.mu.emu_start(start, self.SENTINEL)
        return int(self.mu.reg_read(UC_X86_REG_XMM0)) & 0xFFFFFFFF

    def run_lookup_vector(self, vec: dict[str, Any]) -> int:
        spec = vec["map"]
        # Clear synthetic object and element/bucket pages.
        self.mu.mem_write(self.THIS, b"\x00" * 0x400)
        self.mu.mem_write(self.ELEMENTS, b"\x00" * 0x2000)
        self.mu.mem_write(self.BUCKETS, b"\xff" * 0x1000)

        this = self.THIS
        # TMap lives inline at this+0x2c8.
        self.mu.mem_write(
            this + model.SS_MAP_DATA, struct.pack("<Q", self.ELEMENTS)
        )
        self.mu.mem_write(
            this + model.SS_MAP_NUM, struct.pack("<I", spec["num"])
        )
        self.mu.mem_write(
            this + model.SS_MAP_FREE_COUNT,
            struct.pack("<I", spec["free_count"]),
        )
        self.mu.mem_write(
            this + model.SS_MAP_HASH_SIZE,
            struct.pack("<I", spec["hash_size"]),
        )
        buckets = [int(x) for x in spec["buckets"]]
        if spec["bucket_mode"] == "external":
            self.mu.mem_write(
                this + model.SS_MAP_BUCKET_PTR,
                struct.pack("<Q", self.BUCKETS),
            )
            bucket_base = self.BUCKETS
        elif spec["bucket_mode"] == "inline":
            self.mu.mem_write(
                this + model.SS_MAP_BUCKET_PTR, struct.pack("<Q", 0)
            )
            bucket_base = this + model.SS_MAP_INLINE_BUCKETS
        else:
            raise ValueError(f"unknown bucket_mode: {spec['bucket_mode']}")
        for index, value in enumerate(buckets):
            self.mu.mem_write(
                bucket_base + index * 4, struct.pack("<i", value)
            )
        for index, element in enumerate(spec["elements"]):
            self.mu.mem_write(
                self.ELEMENTS + index * model.MAP_ELEMENT_STRIDE,
                struct.pack(
                    "<IIiI",
                    int(element["key"]) & 0xFFFFFFFF,
                    int(element["value_bits"]) & 0xFFFFFFFF,
                    int(element["next"]),
                    0,
                ),
            )
        return self._call(LOOKUP_START, this, int(vec["key"]) & 0xFFFFFFFF)

    def run_predicate_vector(self, vec: dict[str, Any]) -> bool:
        self.mu.mem_write(self.THIS, b"\x00" * 0x100)
        effect = vec["effect"]
        this = self.THIS
        self.mu.mem_write(
            this + 0x00,
            struct.pack("<I", int(effect.get("coin_bits", 0x3F800000))),
        )
        self.mu.mem_write(
            this + 0x04, struct.pack("<I", int(effect.get("dword_4", 0)))
        )
        self.mu.mem_write(
            this + 0x08, struct.pack("<I", int(effect.get("dword_8", 0)))
        )
        self.mu.mem_write(
            this + 0x0C, struct.pack("<I", int(effect.get("dword_c", 0)))
        )
        self.mu.mem_write(
            this + 0x10,
            struct.pack(
                "<i", int(effect.get("draw_skill_item_count", 0))
            ),
        )
        self.mu.mem_write(
            this + 0x20,
            struct.pack(
                "<I", int(effect.get("draw_candidates_count", 0))
            ),
        )
        boosts = effect.get("boosts", [])
        self.mu.mem_write(this + 0x30, struct.pack("<I", len(boosts)))
        self._call(PREDICATE_START, this)
        al = int(self.mu.reg_read(UC_X86_REG_RAX)) & 0xFF
        return al == 1


def build_outputs(exe_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    img = ExeImage(exe_path)
    checks: list[dict[str, Any]] = []

    def check(name: str, ok: bool, detail: Any) -> None:
        checks.append({"name": name, "pass": bool(ok), "detail": detail})

    exe_size = len(img.data)
    exe_sha = hashlib.sha256(img.data).hexdigest()
    check(
        "exe_size",
        exe_size == EXPECTED_EXE_SIZE,
        f"observed={exe_size} expected={EXPECTED_EXE_SIZE}",
    )
    check(
        "exe_sha256",
        exe_sha == EXPECTED_EXE_SHA256,
        f"observed={exe_sha} expected={EXPECTED_EXE_SHA256}",
    )
    check(
        "pe_image_base",
        img.image_base == EXPECTED_IMAGE_BASE,
        f"observed={img.image_base:#x} expected={EXPECTED_IMAGE_BASE:#x}",
    )

    functions_out: list[dict[str, Any]] = []
    for spec in FUNCTION_SPECS:
        start, end = spec["start"], spec["end"]
        actual = img.fn_sha256(start, end)
        match = actual == spec["sha256"]
        check(
            f"function_sha256:{spec['name']}",
            match,
            f"{start:#x}..{end:#x} size={end - start} observed={actual} expected={spec['sha256']}",
        )
        functions_out.append(
            {
                "name": spec["name"],
                "start_hex": f"0x{start:x}",
                "end_hex": f"0x{end:x}",
                "size_bytes": end - start,
                "sha256": actual,
                "expected_sha256": spec["sha256"],
                "match": match,
                "pdata": spec["pdata"],
                "role": spec["role"],
            }
        )

    # Raw instruction bytes / embedded immediates.
    raw_out = []
    for spec in RAW_BYTE_SPECS:
        raw = img.read(spec["va"], len(spec["hex"]) // 2)
        actual = raw.hex()
        ok = actual == spec["hex"]
        check(
            f"raw_bytes:{spec['label']}", ok, f"{spec['va']:#x} {actual}"
        )
        raw_out.append(
            {
                "label": spec["label"],
                "va_hex": f"0x{spec['va']:#x}",
                "expected_hex": spec["hex"],
                "observed_hex": actual,
                "match": ok,
            }
        )

    const_out = []
    for spec in CONSTANT_SPECS:
        raw = img.read(spec["va"], len(spec["hex"]) // 2)
        actual = raw.hex()
        ok = actual == spec["hex"]
        check(
            f"constant:{spec['label']}", ok, f"{spec['va']:#x} {actual}"
        )
        const_out.append(
            {
                "label": spec["label"],
                "va_hex": f"0x{spec['va']:#x}",
                "expected_hex": spec["hex"],
                "observed_hex": actual,
                "match": ok,
            }
        )

    # Call edge assertions, Capstone-decoded at the exact site.
    edges_out = []
    for spec in CALL_EDGE_SPECS:
        ok, target, decoded = decode_direct_call_target(img, spec["site"])
        match = ok and target == spec["target"]
        check(
            f"call_edge:{spec['site']:#x}->{spec['target']:#x}",
            match,
            f"decoded={decoded!r} caller={spec['caller']}",
        )
        edges_out.append(
            {
                "caller": spec["caller"],
                "site_hex": f"0x{spec['site']:x}",
                "target_hex": f"0x{spec['target']:x}",
                "decoded": decoded,
                "match": match,
            }
        )

    # Function call scans (direct call/jmp imm operands).
    scan_ranges = [
        ("lookup_0x144e2e120", LOOKUP_START, LOOKUP_END),
        ("predicate_0x144e36370", PREDICATE_START, PREDICATE_END),
        ("merge_0x144e36190", 0x144E36190, 0x144E3634D),
        ("reset_0x144e365b0", 0x144E365B0, 0x144E36789),
        ("round_rebuild_0x144e29b90", 0x144E29B90, 0x144E29D9B),
        (
            "get_effective_required_coin_0x144e2d9e0",
            0x144E2D9E0,
            0x144E2DA78,
        ),
    ]
    calls_by_function: dict[str, list[dict[str, Any]]] = {}
    for name, start, end in scan_ranges:
        calls = direct_calls(img, start, end)
        calls_by_function[name] = calls
    # CanAcquireSoul is split across pdata chunks; scan each chunk.
    can_acquire_calls: list[dict[str, Any]] = []
    for start, end in CAN_ACQUIRE_PDATA_CHUNKS:
        can_acquire_calls.extend(direct_calls(img, start, end))
    calls_by_function["can_acquire_soul_0x144e2a6d0_pdata_chunks"] = (
        can_acquire_calls
    )

    def targets_of(name: str) -> set[int]:
        return {c["target"] for c in calls_by_function[name]}

    check(
        "lookup_is_leaf_no_calls",
        len(calls_by_function["lookup_0x144e2e120"]) == 0,
        calls_by_function["lookup_0x144e2e120"],
    )
    check(
        "predicate_is_leaf_no_calls",
        len(calls_by_function["predicate_0x144e36370"]) == 0,
        calls_by_function["predicate_0x144e36370"],
    )
    check(
        "merge_expected_direct_calls",
        {
            0x1414AE5B0,
            0x1414D5A90,
            0x144CECEA0,
            0x141D97970,
        }.issubset(targets_of("merge_0x144e36190")),
        sorted(calls_by_function["merge_0x144e36190"], key=lambda c: c["site"]),
    )
    check(
        "reset_expected_direct_calls",
        {
            0x1411C4430,
            0x1411400D0,
            0x141151160,
            0x1467CA450,
        }.issubset(targets_of("reset_0x144e365b0")),
        sorted(calls_by_function["reset_0x144e365b0"], key=lambda c: c["site"]),
    )
    check(
        "round_rebuild_expected_direct_calls",
        {
            0x144E365B0,
            0x144E36190,
            0x144E29DA0,
            0x14113F360,
            0x14115D520,
            0x144D30CD0,
            0x142302EB0,
        }.issubset(targets_of("round_rebuild_0x144e29b90")),
        sorted(
            calls_by_function["round_rebuild_0x144e29b90"],
            key=lambda c: c["site"],
        ),
    )
    check(
        "get_effective_required_coin_calls_0x144e2dc40_and_0x144e0ab30_not_lookup",
        0x144E2DC40 in targets_of("get_effective_required_coin_0x144e2d9e0")
        and 0x144E0AB30 in targets_of("get_effective_required_coin_0x144e2d9e0")
        and 0x144E2E120
        not in targets_of("get_effective_required_coin_0x144e2d9e0"),
        sorted(
            calls_by_function["get_effective_required_coin_0x144e2d9e0"],
            key=lambda c: c["site"],
        ),
    )
    can_targets = {
        c["target"]
        for c in calls_by_function[
            "can_acquire_soul_0x144e2a6d0_pdata_chunks"
        ]
    }
    check(
        "can_acquire_soul_calls_0x144e2dc40_and_0x144e0ab30_not_lookup",
        0x144E2DC40 in can_targets
        and 0x144E0AB30 in can_targets
        and 0x144E2E120 not in can_targets,
        sorted(can_acquire_calls, key=lambda c: c["site"]),
    )
    for entry in calls_by_function.values():
        for call in entry:
            call["site_hex"] = f"0x{call['site']:x}"
            call["target_hex"] = f"0x{call['target']:x}"
            # drop raw int duplicates only if JSON readability desired; keep ints too

    # Cooked data cross-check (uses the same model as tests).
    cooked = model.load_cooked_data(REPO_ROOT)
    cooked_summary = cooked["summary"]
    check(
        "cooked_souls_54_and_sources_match",
        cooked_summary["soul_count"] == 54
        and cooked_summary["normalized_54_souls_match"],
        {
            "soul_count": cooked_summary["soul_count"],
            "sources": cooked_summary["sources"],
        },
    )
    check(
        "cooked_special_drink_table",
        cooked_summary["drinks"]["special_ids"]
        == [50, 60, 70, 80, 90, 100, 110, 120]
        and cooked_summary["drinks"]["boostable_special_ids"]
        == [50, 60, 70, 80, 90, 100, 110],
        {
            "special_ids": cooked_summary["drinks"]["special_ids"],
            "boostable_special_ids": cooked_summary["drinks"][
                "boostable_special_ids"
            ],
        },
    )

    # Unicorn emulation of both leaf bodies.
    emu = SyntheticEmulator(img)
    lookup_vectors_out = []
    lookup_passed = 0
    for vec in build_lookup_vectors():
        spec = vec["map"]
        buckets = spec["buckets"]
        if spec["bucket_mode"] == "external" and not buckets and spec[
            "hash_size"
        ]:
            # all_free stale-map vector intentionally has empty buckets; the
            # early Num==FreeCount return happens before any bucket read.
            buckets_for_model = [-1] * spec["hash_size"]
        else:
            buckets_for_model = buckets
        elements_model = [
            model.MapElement(
                key=int(e["key"]),
                value_bits=int(e["value_bits"]),
                next_index=int(e["next"]),
            )
            for e in spec["elements"]
        ]
        model_bits = model.lookup_from_tmap_layout(
            vec["key"],
            num=spec["num"],
            free_count=spec["free_count"],
            hash_size=spec["hash_size"],
            buckets=buckets_for_model,
            elements=elements_model,
        )
        emu_bits = emu.run_lookup_vector(vec)
        passed = (
            emu_bits == vec["expected_bits"]
            and model_bits == vec["expected_bits"]
            and emu_bits == model_bits
        )
        lookup_passed += int(passed)
        lookup_vectors_out.append(
            {
                "id": vec["id"],
                "description": vec["description"],
                "key_u32": vec["key"] & 0xFFFFFFFF,
                "map": spec,
                "expected_bits": vec["expected_bits"],
                "expected_float": model.f32_float_from_bits(
                    vec["expected_bits"]
                ),
                "emulated_bits": emu_bits,
                "emulated_float": model.f32_float_from_bits(emu_bits),
                "model_bits": model_bits,
                "emulator_matches_expected": emu_bits
                == vec["expected_bits"],
                "model_matches_expected": model_bits
                == vec["expected_bits"],
                "pass": passed,
            }
        )
    check(
        "unicorn_lookup_vectors",
        lookup_passed == len(lookup_vectors_out),
        f"{lookup_passed}/{len(lookup_vectors_out)} passed",
    )

    predicate_vectors_out = []
    predicate_passed = 0
    for vec in build_predicate_vectors():
        eff = vec["effect"]
        boosts = [
            model.DrinkRateBoost(
                drink_id=int(b.get("drink_id", 0)),
                rate_multiplier_bits=int(b.get("rate_bits", 0x40000000)),
            )
            for b in eff.get("boosts", [])
        ]
        effect = model.NextRoundEffect(
            coin_gained_multiplier_bits=int(eff.get("coin_bits", 0x3F800000)),
            dword_4=int(eff.get("dword_4", 0)),
            dword_8=int(eff.get("dword_8", 0)),
            dword_c=int(eff.get("dword_c", 0)),
            draw_skill_item_count=int(eff.get("draw_skill_item_count", 0)),
            draw_candidates_count=int(eff.get("draw_candidates_count", 0)),
            boosts=boosts,
        )
        model_result = effect.is_default()
        emu_result = emu.run_predicate_vector(vec)
        passed = (
            emu_result is vec["expected"]
            and model_result is vec["expected"]
            and emu_result is model_result
        )
        predicate_passed += int(passed)
        predicate_vectors_out.append(
            {
                "id": vec["id"],
                "description": vec["description"],
                "effect": eff,
                "expected": vec["expected"],
                "emulated": emu_result,
                "model": model_result,
                "emulator_matches_expected": emu_result
                is vec["expected"],
                "model_matches_expected": model_result is vec["expected"],
                "pass": passed,
            }
        )
    check(
        "unicorn_predicate_vectors",
        predicate_passed == len(predicate_vectors_out),
        f"{predicate_passed}/{len(predicate_vectors_out)} passed",
    )

    # Pure-Python totals reset/merge step vectors.
    totals_vectors_out = []
    totals_passed = 0
    for vec in build_totals_vectors():
        totals = model.totals_from_step_vector(vec["steps"])
        snap = totals.snapshot(vec["lookup_keys"])
        expected = vec["expected"]
        got_compact = {
            "dword_0": snap["dword_0"],
            "dword_4": snap["dword_4"],
            "dword_8": snap["dword_8"],
            "dword_c": snap["dword_c"],
            "coin_bits": snap["coin_gained_multiplier_bits"],
            "map_bits": {
                str(k): int(v)
                for k, v in snap["special_drink_rate_bits"].items()
            },
            "lookup_bits": {
                str(k): int(v)
                for k, v in snap["lookups_bits"].items()
            },
        }
        passed = got_compact == expected
        totals_passed += int(passed)
        totals_vectors_out.append(
            {
                "id": vec["id"],
                "steps": vec["steps"],
                "lookup_keys": vec["lookup_keys"],
                "expected": expected,
                "observed": got_compact,
                "pass": passed,
            }
        )
    check(
        "totals_reset_merge_vectors",
        totals_passed == len(totals_vectors_out),
        f"{totals_passed}/{len(totals_vectors_out)} passed",
    )

    # Cooked boost flow through the model.
    records = cooked["records"]
    drinks_by_name = cooked["drinks_by_name"]
    lookup_keys = [0, 10, 50, 60, 70, 80, 90, 100, 110, 120]
    boost_souls = [
        rec for rec in records if rec["special_drink_rate_boosts"]
    ]
    effect_souls = [rec for rec in records if rec["next_round_effect_keys"]]
    t_boost, _ = model.apply_cooked_boost_souls(
        boost_souls, drinks_by_name, lookup_keys
    )
    boost_snap = t_boost.snapshot(lookup_keys)
    t_all, _ = model.apply_cooked_boost_souls(
        effect_souls, drinks_by_name, lookup_keys
    )
    all_snap = t_all.snapshot(lookup_keys)
    expected_boost_lookup = {
        "0": 0x3F800000,
        "10": 0x3F800000,
        "50": 0x40000000,
        "60": 0x40000000,
        "70": 0x40000000,
        "80": 0x40000000,
        "90": 0x40000000,
        "100": 0x40000000,
        "110": 0x40000000,
        "120": 0x3F800000,
    }
    cooked_boost_flow_ok = (
        boost_snap["lookups_bits"] == expected_boost_lookup
        and boost_snap["coin_gained_multiplier_bits"] == 0x3F800000
        and all_snap["lookups_bits"] == expected_boost_lookup
        and all_snap["coin_gained_multiplier_bits"]
        == 0x40000000  # Miser01 CoinGainedMultiplier 2.0f
    )
    check(
        "cooked_boost_flow_through_model",
        cooked_boost_flow_ok,
        {
            "boost_soul_count": len(boost_souls),
            "next_round_effect_soul_count": len(effect_souls),
            "boost_snapshot": boost_snap,
            "all_effect_snapshot": all_snap,
        },
    )

    all_passed = all(item["pass"] for item in checks)
    findings: dict[str, Any] = {
        "schema": "p06_agent34_u04_findings_v1",
        "generated_by": "tools/rev/p06_agent34_probe.py",
        "slice": (
            "U04 asset-side closure: BCS_SoulModifierTotals reset/merge/map "
            "lookup, BCS_SoulNextRoundEffect predicate/layout, cooked soul "
            "AppearCondition and SpecialDrinkRateBoosts cross-check"
        ),
        "exe": {
            "file_name": exe_path.name,
            "size_bytes": exe_size,
            "sha256": exe_sha,
            "image_base_hex": f"0x{img.image_base:x}",
            "expected_size_ok": exe_size == EXPECTED_EXE_SIZE,
            "expected_sha256_ok": exe_sha == EXPECTED_EXE_SHA256,
        },
        "static_verification": {
            "functions": functions_out,
            "raw_byte_checks": raw_out,
            "constant_checks": const_out,
            "call_edges": edges_out,
            "direct_call_scans": calls_by_function,
            "checks": checks,
            "checks_total": len(checks),
            "checks_passed": sum(1 for item in checks if item["pass"]),
            "all_passed": all_passed,
        },
        "recovered_runtime": {
            "soul_subsystem_offsets": {
                "totals_inline_base": "0x2b0",
                "totals_size_bytes": 0x68,
                "map_base": "0x2c8",
                "map_data_ptr": "0x2c8",
                "map_num": "0x2d0",
                "map_max": "0x2d4",
                "map_free_count": "0x2fc",
                "map_inline_buckets": "0x300",
                "map_bucket_ptr": "0x308 (null => inline +0x300)",
                "map_hash_size": "0x310",
            },
            "map_element_layout": {
                "stride_bytes": 0x10,
                "key_u32_offset": 0x00,
                "value_f32_offset": 0x04,
                "next_i32_offset": 0x08,
                "bucket_index_rule": "u32(key) & (HashSize - 1)",
                "empty_rule": "Num (+0x08 from map base) == FreeCount (+0x34)",
                "default_value_bits": "0x3f800000 (1.0f)",
                "bucket_sentinel": -1,
            },
            "next_round_effect_layout": {
                "held_at_soul_asset_offset": "0x1d8",
                "size_bytes": 0x38,
                "coin_gained_multiplier_f32": "+0x00 (default 1.0f)",
                "dword_fields": [
                    "+0x04",
                    "+0x08",
                    "+0x0c",
                ],
                "dword_name_mapping_status": "HYPOTHESIS",
                "draw_skill_item_count_s32": "+0x10",
                "draw_skill_item_candidates_tarray": {
                    "data": "+0x18",
                    "num": "+0x20",
                    "max": "+0x24",
                },
                "special_drink_rate_boosts_tarray": {
                    "data": "+0x28",
                    "num": "+0x30",
                    "max": "+0x34",
                    "element_stride_bytes": 0x30,
                    "element_soft_object_ptr": "+0x00",
                    "element_rate_multiplier_f32": "+0x28",
                    "resolved_drink_id_u32_on_drink_asset": "+0x34",
                },
            },
            "predicate_0x144e36370": {
                "argument": "pointer to BCS_SoulNextRoundEffect (soul_asset+0x1d8)",
                "return_true_meaning": (
                    "effect is default/no-op; AcquireSoul skips appending the "
                    "soul to pending next-round list at this+0x108"
                ),
                "conditions": [
                    "abs(f32[+0x00] - 1.0f) <= 1e-8f (comiss+ja; NaN passes)",
                    "u32[+0x04] == 0",
                    "u32[+0x08] == 0",
                    "u32[+0x0c] == 0",
                    "s32[+0x10] <= 0",
                    "u32[+0x30] (SpecialDrinkRateBoosts.Num) == 0",
                ],
                "not_checked": "u32[+0x20] DrawSkillItemCandidates.Num",
                "constants": {
                    "one_f32_va": "0x146926338",
                    "epsilon_f32_va": "0x14693de04",
                    "abs_mask_va": "0x146926520",
                },
            },
            "reset_0x144e365b0": {
                "arguments": "rcx = BCS_SoulModifierTotals*",
                "writes": [
                    "u64[+0x00] = 0; u64[+0x08] = 0 (four dwords zero)",
                    "f32[+0x10] = 1.0f (mov dword [rcx+0x10], 0x3f800000)",
                    "TMap at +0x18 reset to empty default template",
                ],
                "map_default_template_observed": {
                    "map_data": 0,
                    "map_num": 0,
                    "map_max": 0,
                    "map_0x2c": "0x80 (from const 0x14692ab90)",
                    "map_0x30": "0xffffffff (from const 0x14692ab90)",
                    "map_free_count": 0,
                    "map_inline_buckets": 0,
                    "map_bucket_ptr": 0,
                    "map_hash_size": 0,
                },
                "callers_verified": [
                    "0x144e29bc9 (round rebuild 0x144e29b90)",
                    "0x144e2cd40 (helper 0x144e2cd30)",
                    "0x144e32436 (save-read helper 0x144e31ec0)",
                    "0x144e346c7 (save/load helper 0x144e344b0)",
                ],
            },
            "merge_0x144e36190": {
                "arguments": (
                    "rcx = BCS_SoulModifierTotals*, rdx = "
                    "BCS_SoulNextRoundEffect* (soul_asset+0x1d8)"
                ),
                "scalar_semantics": [
                    "totals[+0x00] u32 += effect[+0x08] u32",
                    "totals[+0x0c] u32 += effect[+0x0c] u32",
                    "totals[+0x04] u32 += effect[+0x04] u32",
                    "totals[+0x10] f32 = f32(effect[+0x00] * totals[+0x10])",
                ],
                "boost_semantics": [
                    "iterate effect TArray data at +0x28, count at +0x30, stride 0x30",
                    "skip entry if qword[entry+0x08] == 0",
                    "resolve soft object ptr at entry+0x00 via 0x1414ae5b0",
                    "if null call 0x1414d5a90(entry+0x08,0,0) then resolve again; skip if null",
                    "validate object class against BCS_DrinkDataAsset UClass from 0x144cecea0",
                    "drink_id = u32[drink_object+0x34]; skip if 0",
                    "map find-or-add key=drink_id default value 1.0f; add via 0x141d97970",
                    "map[drink_id] f32 = f32(entry[+0x28] * existing_or_default_1.0f)",
                ],
                "only_caller_verified": "0x144e29c56 in round rebuild 0x144e29b90",
            },
            "lookup_0x144e2e120": {
                "arguments": "rcx = SoulSubsystem*, edx = drink ID",
                "pseudocode": [
                    "if u32[rcx+0x2d0] == u32[rcx+0x2fc]: return 1.0f",
                    "buckets = qword[rcx+0x308] ?: lea rcx+0x300",
                    "idx = u32(edx) & (u32[rcx+0x310] - 1)",
                    "head = i32[buckets + idx*4]; if head == -1 return 1.0f",
                    "loop element = data + head*0x10",
                    "if u32[element+0] == key return f32[element+4]",
                    "head = i32[element+8]; if head != -1 repeat; else return 1.0f",
                ],
                "direct_callers": [
                    {
                        "site": "0x144d21916",
                        "caller": "wrapper 0x144d218a0",
                    },
                    {
                        "site": "0x144deeba3",
                        "caller": "unidentified result helper 0x144dee180 (drink ID from [rbx+0x34])",
                    },
                ],
            },
            "round_rebuild_0x144e29b90": {
                "summary": (
                    "zeroes output TArray, calls reset 0x144e365b0 on this+0x2b0, "
                    "loops pending soul IDs at this+0x108/+0x110, resolves each "
                    "soul asset via 0x144c67fe0(this+0x320,id), calls merge "
                    "0x144e36190 on soul_asset+0x1d8, then if DrawSkillItemCount "
                    "(+0x10) > 0 copies DrawSkillItemCandidates into out entry"
                ),
                "key_call_sites": {
                    "reset": "0x144e29bc9",
                    "soul_lookup_map": "0x144e29c2f",
                    "merge": "0x144e29c56",
                    "candidate_array_copy": "0x144e29d05 via 0x144d30cd0",
                },
                "caller": "0x144debbcb in 0x144debb90",
            },
            "next_round_effect_is_default_call_site": {
                "caller": "AcquireSoul 0x144e293e0",
                "site": "0x144e29aa1",
                "argument": "rcx = r13 + 0x1d8 (soul asset NextRoundEffect)",
                "branch": (
                    "al==1 jumps to 0x144e29af5 (skips append); al==0 appends "
                    "qword from [rbp+0x88] to TArray at this+0x108"
                ),
            },
            "corrections": [
                {
                    "topic": "GetEffectiveRequiredCoin / CanAcquireSoul multiplier",
                    "status": "CONFIRMED_CORRECTION",
                    "detail": (
                        "Neither 0x144e2d9e0 nor 0x144e2a6d0 calls "
                        "GetSpecialDrinkRateMultiplier 0x144e2e120. Both call "
                        "0x144e2dc40 and 0x144e0ab30 and read float at "
                        "[0x144e0ab30(...)+0x40] (fallback 1.0f) as the coin "
                        "multiplier. Prior dossier summaries conflating this "
                        "with the special-drink map are incorrect."
                    ),
                },
                {
                    "topic": "0x144e36370 argument is BCS_SoulNextRoundEffect, not BCS_SoulModifierTotals",
                    "status": "CONFIRMED",
                    "detail": (
                        "AcquireSoul passes soul_asset+0x1d8 to 0x144e36370, "
                        "the same address merged by 0x144e36190. It gates "
                        "whether a soul's next-round effect is queued."
                    ),
                },
                {
                    "topic": "RequiredUnlockedSpecialDrinkCount",
                    "status": "CONFIRMED_COOKED_FIELD_RUNTIME_UNRESOLVED",
                    "detail": (
                        "Cooked DA_Soul_Unique_Envy01 AppearCondition contains "
                        "RequiredUnlockedSpecialDrinkCount=4 in both "
                        "search_mode.json and souls.json. Owner U04 pseudocode "
                        "for 0x144e2f600 does not show this check; runtime "
                        "enforcement is not decoded in this slice."
                    ),
                },
                {
                    "topic": "Special drink count",
                    "status": "CONFIRMED_COOKED_FIELD",
                    "detail": (
                        "drinks.json marks 8 drinks bIsSpecial=true: IDs "
                        "50,60,70,80,90,100,110,120. Seven IDs 50..110 are "
                        "boostable by the 7 cooked SpecialDrinkRateBoosts; "
                        "ID 120 is special but has no soul boost/unlock entry."
                    ),
                },
            ],
        },
        "cooked_cross_check": cooked_summary,
        "emulation": {
            "lookup_0x144e2e120": {
                "vectors_total": len(lookup_vectors_out),
                "vectors_passed": lookup_passed,
            },
            "predicate_0x144e36370": {
                "vectors_total": len(predicate_vectors_out),
                "vectors_passed": predicate_passed,
            },
        },
        "model_totals_vectors": {
            "vectors_total": len(totals_vectors_out),
            "vectors_passed": totals_passed,
        },
        "cooked_boost_flow": {
            "boost_souls": [r["name"] for r in boost_souls],
            "next_round_effect_souls": [r["name"] for r in effect_souls],
            "boost_only_snapshot": boost_snap,
            "all_effect_souls_snapshot": all_snap,
            "expected_boost_lookup_bits": expected_boost_lookup,
            "pass": cooked_boost_flow_ok,
        },
        "unresolved": [
            {
                "id": "U04-34-A",
                "topic": "0x144dee180 class identity and exact formula consuming 0x144e2e120 result",
                "status": "UNRESOLVED",
                "evidence": (
                    "Direct call at 0x144deeba3 passes drink ID [rbx+0x34] "
                    "and this pointer to 0x144e2e120; result goes to xmm7. "
                    "Function 0x144dee180 has 0xfb6 bytes across 3 pdata chunks "
                    "(0x144dee180, 0x144deeb7b, 0x144deec7d) and is not yet "
                    "matched to a named UObject method."
                ),
                "next_probe": (
                    "Identify 0x144dee180 via callers 0x144def8c0/0x144df10e0 "
                    "and vtable/reflection records, then decode how multiplier "
                    "xmm7 is applied to result/round fields."
                ),
            },
            {
                "id": "U04-34-B",
                "topic": "NextRoundEffect +0x04/+0x08/+0x0c cooked field-name mapping",
                "status": "HYPOTHESIS",
                "evidence": (
                    "Merge destinations and arithmetic are confirmed, but the "
                    "cooked names FreeChangeCountBonus / RequiredAlcoholOffset "
                    "/ AlcoholMaxBonus are not yet paired one-to-one with the "
                    "three raw dword offsets."
                ),
                "next_probe": (
                    "Trace consumers of BCS_SoulModifierTotals +0x2b0/+0x2b4/"
                    "0x2b8/+0x2bc (e.g. GetRoundTotals 0x144d209a0 per owner "
                    "U03/agent-46) to name each accumulator."
                ),
            },
            {
                "id": "U04-34-C",
                "topic": "RequiredUnlockedSpecialDrinkCount runtime enforcement",
                "status": "UNRESOLVED_IN_THIS_SLICE",
                "evidence": (
                    "Cooked field exists on DA_Soul_Unique_Envy01 (=4); both "
                    "exports agree. Owner U04 recovered eligibility pseudocode "
                    "does not include this check; 0x144e2f600 body was not "
                    "decoded here (avoided overlap with agent-39/owner)."
                ),
                "next_probe": (
                    "Decode the special-drink-unlock-count branch inside "
                    "0x144e2f600 (and/or BCS_SoulAppearCondition field offset) "
                    "and add eligibility vectors asserting Envy01 unlocks only "
                    "when at least 4 distinct special drinks are unlocked."
                ),
            },
            {
                "id": "U04-34-D",
                "topic": "Identity of 0x144e2dc40 return object and 0x144e0ab30 asset",
                "status": "UNRESOLVED",
                "evidence": (
                    "GetEffectiveRequiredCoin and CanAcquireSoul use "
                    "0x144e2dc40 -> 0x144e0ab30 -> float[+0x40] for the coin "
                    "multiplier; exact class/dataasset identity is not fully "
                    "named in this slice."
                ),
                "next_probe": (
                    "Resolve 0x142f057b0/0x144cfba40/0x142f072e0 class "
                    "descriptors and 0x144de61c0 default object to name the "
                    "coin-rate data asset."
                ),
            },
        ],
        "console_status": (
            "Host-side analysis only; PS4/Orbis hardware execution is "
            "console-PENDING and not claimed."
        ),
    }

    vectors: dict[str, Any] = {
        "schema": "p06_agent34_u04_vectors_v1",
        "generated_by": "tools/rev/p06_agent34_probe.py",
        "exe_sha256": exe_sha,
        "lookup_0x144e2e120": lookup_vectors_out,
        "predicate_0x144e36370": predicate_vectors_out,
        "totals_reset_merge": totals_vectors_out,
        "cooked_boost_flow": {
            "boost_souls": [r["name"] for r in boost_souls],
            "next_round_effect_souls": [r["name"] for r in effect_souls],
            "lookup_keys": lookup_keys,
            "boost_only_snapshot": boost_snap,
            "all_effect_souls_snapshot": all_snap,
            "expected_boost_lookup_bits": expected_boost_lookup,
            "pass": cooked_boost_flow_ok,
        },
        "summary": {
            "lookup_vectors_total": len(lookup_vectors_out),
            "lookup_vectors_passed": lookup_passed,
            "predicate_vectors_total": len(predicate_vectors_out),
            "predicate_vectors_passed": predicate_passed,
            "totals_vectors_total": len(totals_vectors_out),
            "totals_vectors_passed": totals_passed,
            "cooked_boost_flow_pass": cooked_boost_flow_ok,
            "all_passed": (
                lookup_passed == len(lookup_vectors_out)
                and predicate_passed == len(predicate_vectors_out)
                and totals_passed == len(totals_vectors_out)
                and cooked_boost_flow_ok
                and all_passed
            ),
        },
    }
    return findings, vectors


def dump_json(data: Any) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--exe",
        type=Path,
        default=DEFAULT_EXE,
        help="path to original shipping executable",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=REPO_ROOT / "analysis" / "rev",
        help="output directory for findings/vectors JSON",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="compare generated JSON against committed JSON; do not write",
    )
    args = parser.parse_args(argv)

    if not args.exe.is_file():
        print(f"ERROR: original exe not found: {args.exe}", file=sys.stderr)
        return 2
    findings, vectors = build_outputs(args.exe)
    findings_text = dump_json(findings)
    vectors_text = dump_json(vectors)
    findings_path = args.out_dir / "p06_agent34_findings.json"
    vectors_path = args.out_dir / "p06_agent34_vectors.json"

    checks = findings["static_verification"]["checks"]
    failed_checks = [c["name"] for c in checks if not c["pass"]]
    print(
        "binary: "
        f"{findings['exe']['file_name']} size={findings['exe']['size_bytes']} "
        f"sha256={findings['exe']['sha256']} image_base={findings['exe']['image_base_hex']}"
    )
    print(
        f"checks: {findings['static_verification']['checks_passed']}/"
        f"{findings['static_verification']['checks_total']} passed"
        + (f" failed={failed_checks}" if failed_checks else "")
    )
    print(
        "emulation: "
        f"lookup {findings['emulation']['lookup_0x144e2e120']['vectors_passed']}/"
        f"{findings['emulation']['lookup_0x144e2e120']['vectors_total']} "
        f"predicate {findings['emulation']['predicate_0x144e36370']['vectors_passed']}/"
        f"{findings['emulation']['predicate_0x144e36370']['vectors_total']}"
    )
    print(
        "model_totals: "
        f"{findings['model_totals_vectors']['vectors_passed']}/"
        f"{findings['model_totals_vectors']['vectors_total']} "
        f"cooked_boost_flow={'PASS' if findings['cooked_boost_flow']['pass'] else 'FAIL'}"
    )
    print(
        "cooked: "
        f"souls={findings['cooked_cross_check']['soul_count']} "
        f"appear_condition_souls={findings['cooked_cross_check']['appear_condition']['soul_count']} "
        f"boosts={len(findings['cooked_cross_check']['special_drink_boost_links'])} "
        f"special_drinks={findings['cooked_cross_check']['drinks']['special_count']}"
    )

    all_ok = (
        findings["static_verification"]["all_passed"]
        and vectors["summary"]["all_passed"]
    )
    if args.check:
        if not findings_path.is_file() or not vectors_path.is_file():
            print(
                f"CHECK FAIL: missing committed output {findings_path} or {vectors_path}",
                file=sys.stderr,
            )
            return 1
        existing_findings = json.loads(
            findings_path.read_text(encoding="utf-8")
        )
        existing_vectors = json.loads(
            vectors_path.read_text(encoding="utf-8")
        )
        match_findings = existing_findings == findings
        match_vectors = existing_vectors == vectors
        print(
            f"check: findings_match={match_findings} vectors_match={match_vectors}"
        )
        if not match_findings or not match_vectors:
            print(
                "CHECK FAIL: committed JSON differs from freshly generated JSON",
                file=sys.stderr,
            )
            return 1
    else:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        findings_path.write_text(findings_text, encoding="utf-8", newline="\n")
        vectors_path.write_text(vectors_text, encoding="utf-8", newline="\n")
        print(
            f"wrote: {findings_path} ({len(findings_text.encode('utf-8'))} bytes), "
            f"{vectors_path} ({len(vectors_text.encode('utf-8'))} bytes)"
        )

    if not all_ok:
        print("RESULT: FAIL", file=sys.stderr)
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

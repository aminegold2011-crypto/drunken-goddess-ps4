#!/usr/bin/env python3
"""Helper agent-45 probe for p15 residual unit U03 (DrinkTransformRules).

Recovers and re-derives the U03 slice of the p15 bar rules from the original
UE 5.8 shipping executable + cooked data, and emits a deterministic evidence
artifact ``analysis/gameplay/p15_agent45_u03.json``.

Scope of this slice:
  * runtime/cooked DrinkTransformRule layouts, append order (modifier rules
    before base rules), first-match/no-chaining roll protocol, rate RNG math,
    target-unlock gate (drawable deck bypass vs TemporarilyDrawableDrinks map);
  * SetupDrinkDeck pattern sampling + 3-slot (not 4) fallback and deck sort;
  * how TemporarilyDrawableDrinks and AllowedAlcohols enter PoolBuilder and
    how min-rate / base-rate interact with the special-drink weights;
  * the permanent drink unlock plumbing (PlayerProgressSubsystem::UnlockDrink)
    and what is still unresolved about unlocking 0030/0040 on a fresh save.

Read-only w.r.t. owner files (agent-20/p15 owns main_game_session.*,
bar_rules.cpp and the shared bar_rules_*.json artifacts). New helper-prefixed
artifacts only; no original game files/binaries/media are committed.

Usage (from repository root):
  python tools/gameplay/p15_agent45_u03_probe.py
  python tools/gameplay/p15_agent45_u03_probe.py --check
  python tools/gameplay/p15_agent45_u03_probe.py --write
  python tools/gameplay/p15_agent45_u03_probe.py --exe <path-to-shipping-exe>

Default validates the committed artifact against freshly derived data and
prints a summary (never writes). ``--write`` regenerates the artifact;
``--check`` byte-compares it; ``--exe`` additionally checks the original exe
sha256/size and every 16-byte function / data signature through a pure-Python
PE VA->raw mapping (the exe is never copied into the repo).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]

SCHEMA = "dgps4.rev.p15_agent45_u03/1"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
EXE_IMAGE_BASE = 0x140000000

MAIN_RULE_PATH = ROOT / "analysis" / "gameplay" / "extracted" / "data" / "main_game_rule.json"
DRINKS_PATH = ROOT / "analysis" / "gameplay" / "extracted" / "data" / "drinks.json"
FAM_SKILLS_PATH = ROOT / "analysis" / "gameplay" / "extracted" / "data" / "fam_skills.json"
KEY_ITEMS_PATH = ROOT / "analysis" / "gameplay" / "extracted" / "data" / "key_items.json"
BLUEPRINTS_PATH = ROOT / "analysis" / "gameplay" / "bar_rules_blueprints.json"
SEARCH_MODE_PATH = ROOT / "analysis" / "gameplay" / "search_mode.json"
OUT_PATH = ROOT / "analysis" / "gameplay" / "p15_agent45_u03.json"

BASE = {
    "owner_branch": "agent-20/p15",
    "owner_commit": "8deae2f60de15b85e1628ba08687b407762c0c8a",
    "helper_branch": "agent-45/help-p15",
    "scope": "helper-prefixed new files only; owner files not modified",
}

# 16-byte raw signatures at function entry (shipping exe, image base 0x140000000).
# ``--exe`` re-verifies every row against the original binary.
FUNCTIONS = [
    {
        "name": "AppendTransformRules",
        "va": "0x144dea9a0",
        "signature16": "48895c24204154415641574883ec2048",
        "role": "append cooked BCS_DrinkTransformRule (stride 0x68) into runtime TArray<RuntimeRule> (stride 0x20); resolves soft target/source drinks and sets fromModifier flag",
        "confidence": "confirmed",
    },
    {
        "name": "RuntimeTransformRuleCtor",
        "va": "0x144de9b70",
        "signature16": "85d27435488d410833c9660f1f440000",
        "role": "constructs runtime rule element (0x20 bytes) from cooked element; +0 type, +4 sourceID, +8 sourceAlcoholType, +0xc targetID, +0x10 targetPtr, +0x18 rate, +0x1c requireUnlocked, +0x1d fromModifier",
        "confidence": "confirmed",
    },
    {
        "name": "SetupDrinkDeck",
        "va": "0x144df7710",
        "signature16": "4055535741554157488dac2440ffffff",
        "role": "clears MS+0xc8 deck; early-out if MS+0xe0 == MS+0x10c; appends modifier rules then base rules; samples pattern or 3-slot fallback; draws/transforms/decorates/sorts deck",
        "confidence": "confirmed",
    },
    {
        "name": "SortDeckDrinks",
        "va": "0x144dea0f0",
        "signature16": "4883fa020f8c1a0200004c8bdc535748",
        "role": "sort wrapper for MS+0xc8 deck; delegates to 0x144de9f40 comparator (Alcohol asc, DrinkID desc)",
        "confidence": "confirmed",
    },
    {
        "name": "SortDeckLeaf",
        "va": "0x144de9f40",
        "signature16": "4056488bf24c8bd14883fa020f8c8e01",
        "role": "hybrid quicksort/insertion/heapsort comparing Alcohol(+0x4c) asc then DrinkID(+0x34) desc; ignores r8/r9",
        "confidence": "confirmed",
    },
    {
        "name": "ApplyDrinkTransform",
        "va": "0x144deb6c0",
        "signature16": "44884424185741554883ec684c8bea48",
        "role": "single-pass first-match transform over flat runtime rule array; target unlock gate; rate RNG roll; returns target or original source; no chaining",
        "confidence": "confirmed",
    },
    {
        "name": "GetCandidateDrinkFromPool",
        "va": "0x144def8c0",
        "signature16": "488bc45553488d68a14881ecf8000000",
        "role": "builds pool via 0x144dee180; picks normal (uniform) or special (weighted) or threshold roll; calls ApplyDrinkTransform 0x144deb6c0; debug strings only around result",
        "confidence": "confirmed",
    },
    {
        "name": "BuildDrinkPool",
        "va": "0x144dee180",
        "signature16": "4488442418488954241048894c240855",
        "role": "PoolBuilder: candidate filter by strong flag / AllowedAlcohols, split normal vs special vs transform-only, second pass over TemporarilyDrawableDrinks MS+0x3f8, computes minRate/base rate and special weights, calls 0x144de6440",
        "confidence": "confirmed",
    },
    {
        "name": "NormalizePoolWeights",
        "va": "0x144de6440",
        "signature16": "48895c241048896c2418564156415748",
        "role": "normalizes base threshold + special weights to percent summing to 100; threshold = basePseudoWeight * 100 / (basePseudoWeight + sum positive weights)",
        "confidence": "confirmed",
    },
    {
        "name": "ComputeBaseThresholdRate",
        "va": "0x144de6410",
        "signature16": "f30f1025d8ffb301660f6ed90f28c40f",
        "role": "clamp(100.0 - float(N_special) * ratePerKind, minRate, 100.0)",
        "confidence": "confirmed",
    },
    {
        "name": "PickWeightedSpecial",
        "va": "0x144df3c80",
        "signature16": "40574883ec40448b4118488bf94585c0",
        "role": "weighted pick over special weights (rand&0x7fff)/32767*sum; uniform fallback 0x141ea8830 when sum<=0 or count mismatch; backward fallback to last positive weight",
        "confidence": "confirmed",
    },
    {
        "name": "ApplyDrinkDrawModifier",
        "va": "0x144df6de0",
        "signature16": "488bc44881ec8800000048895810488b",
        "role": "copies 0x40-byte modifier struct from r8 to MS+0x3a8; clears MS+0x3f8/MS+0x408; resolves TemporarilyDrawableDrinks TSoftObjectPtrs into MS+0x3f8 and inserts IDs into MS+0x408",
        "confidence": "confirmed",
    },
    {
        "name": "CopyModifierStruct",
        "va": "0x144dea630",
        "signature16": "48895c240848896c2410488974241848",
        "role": "copies 0x40-byte BCS drink draw modifier struct (4 TArray fields + float + bool + padding) from r8 to MS+0x3a8",
        "confidence": "confirmed",
    },
    {
        "name": "FindDrawableDrinkByID",
        "va": "0x144df0630",
        "signature16": "48895c241048897c2418554156415748",
        "role": "linear scan over all buckets of TMap MS+0xd8 (stride 0x20, TArray<Drink*> at elem+8) for enabled (+0x30!=0) drink with DrinkID(+0x34)==arg",
        "confidence": "confirmed",
    },
    {
        "name": "GetDrinkBlessingCount",
        "va": "0x144df1060",
        "signature16": "8b81800100004c8bc93b81ac01000074",
        "role": "TMap lookup on MS+0x178 (data+0x178,count+0x180) returning int value at entry+4, 0 if absent; blessing count used for alcohol doubling shift",
        "confidence": "confirmed",
    },
    {
        "name": "ApplyBartenderABV",
        "va": "0x144deb320",
        "signature16": "48895c2408574883ec20488bfa488bd9",
        "role": "for bAlcoholFollowsBartender drinks sets Alcohol(+0x4c)=clamp((1<<clamp(drink+0xac,0,16))*base,-99,99); already recovered in U10/U12",
        "confidence": "confirmed",
    },
    {
        "name": "ResolveDrinkRuntimeCopy",
        "va": "0x144df2a60",
        "signature16": "48895c24084889742418574883ec2048",
        "role": "resolves/duplicates runtime drink copy, assigns +0xa8 serial, copies +0xac, applies blessing-count alcohol doubling clamp[-99,99]; already recovered in U10/U12",
        "confidence": "confirmed",
    },
    {
        "name": "InitDrinkDeckOption",
        "va": "0x144df1ff0",
        "signature16": "48895c241048896c2418488974242057",
        "role": "clears MS+0x128/MS+0x178/MS+0xd8; creates strong/weak buckets in MS+0xd8 and appends resolved drinks by Alcohol>=4; no permanent-unlock writes",
        "confidence": "confirmed",
    },
    {
        "name": "UnlockDrinkUFunctionThunk",
        "va": "0x144d2ab70",
        "signature16": "48895c24084889742418574883ec2033",
        "role": "reflection thunk for BCS_PlayerProgressSubsystem.UnlockDrink(Drink); extracts UFunction arg and calls 0x144e136c0",
        "confidence": "confirmed",
    },
    {
        "name": "PlayerProgressUnlockDrink",
        "va": "0x144e136c0",
        "signature16": "48895c2408574883ec20488bd9e86e24",
        "role": "core UnlockDrink(this=PlayerProgressSubsystem, rdx=drink): add via 0x144e05b40, rebuild via 0x144e0eb50, fire bool delegate this+0xb0 once and drink delegate this+0x50",
        "confidence": "confirmed",
    },
    {
        "name": "PlayerProgressAddUnlockedDrink",
        "va": "0x144e05b40",
        "signature16": "48895c2408574883ec20488bf94885d2",
        "role": "resolves drink by ID via 0x144e09f50 (+0x34), scans this+0x2e0 TArray<Object*> for duplicates, appends retained pointer, returns it",
        "confidence": "confirmed",
    },
    {
        "name": "PlayerProgressRebuildUnlockState",
        "va": "0x144e0eb50",
        "signature16": "48895c2410488974241848897c242055",
        "role": "rebuilds PlayerProgress maps/arrays (+0x470/+0x4c8/+0x4f8/+0x2f0 etc.) from unlocked list this+0x2e0; invoked after UnlockDrink and other progress changes",
        "confidence": "confirmed-existence; internal fields only partially mapped",
    },
    {
        "name": "PlayerProgressFindDrinkByID",
        "va": "0x144e09f50",
        "signature16": "8b81280400004c8bc9448bd23b815404",
        "role": "map lookup helper keyed by DrinkID; used by 0x144e05b40 to resolve the drink before adding",
        "confidence": "confirmed-call-site; exact owning map field not fully named",
    },
    {
        "name": "RewardEffectUnlockDrinkApply",
        "va": "0x144dccf90",
        "signature16": "40534883ec20488bd9e8d2c16aff4883",
        "role": "BCS_RewardEffect_UnlockDrink execute/apply candidate: gets reward effect [rbx+0x60] drink, outer world, progress subsystem via 0x144da8e20, calls UnlockDrink 0x144e136c0",
        "confidence": "high (vtable/apply caller; not referenced by cooked packages found so far)",
    },
    {
        "name": "ItemGrantUnlockDrinksPath",
        "va": "0x144e29524",
        "signature16": "4c89b42440010000e80f3f0000498bcf",
        "role": "item/asset grant path: resolves r13=0x144e2d440(asset), iterates r13+0x168 and +0x178 TSoftObjectPtr arrays (stride 0x28), resolves/class-checks drinks, calls UnlockDrink",
        "confidence": "high (call graph + soft-ptr array resolution + UnlockDrink call)",
    },
    {
        "name": "CreateStrongWeakDeckBucket",
        "va": "0x144de9db0",
        "signature16": "48895c241048896c2418488974242057",
        "role": "creates TMap bucket element (stride 0x20) in MS+0xd8 keyed by strong flag with TArray<Drink*> at elem+8",
        "confidence": "confirmed",
    },
    {
        "name": "RandRangeInclusive",
        "va": "0x141ea8830",
        "signature16": "48895c24084889742410574883ec208b",
        "role": "engine integer RNG helper RandRange(min=ecx, max=edx) inclusive, used for uniform pool picks and deck pattern weighted roll",
        "confidence": "confirmed",
    },
]

# Constants / data read from the shipping exe (sha256 above) at fixed VAs.
CONSTANTS = [
    {
        "name": "RateRollScale",
        "va": "0x146aa36e0",
        "bytes": "9001483b",
        "value_f32": 0.0030518509447574615,
        "meaning": "~100/32767; multiplies (rand()&0x7fff) => 0..100 in transform Rate roll and GetCandidate threshold roll",
    },
    {
        "name": "WeightedPickScale",
        "va": "0x146952cb4",
        "bytes": "00010038",
        "value_f32": 3.0518509447574615e-05,
        "meaning": "1/32767; multiplies (rand()&0x7fff)*sumWeights in weighted special picker 0x144df3c80",
    },
    {
        "name": "FallbackSlotScale",
        "va": "0x146952cb8",
        "bytes": "00018038",
        "value_f32": 6.103701889514923e-05,
        "meaning": "2/32767; multiplies (rand()&0x7fff) for 50/50 fallback strong/weak slot; floor==0 => strong",
    },
    {
        "name": "OneFloat",
        "va": "0x146926338",
        "bytes": "0000803f",
        "value_f32": 1.0,
        "meaning": "default multiplier 1.0 (SpecialDrinkRateMultiplier default, soul/obj multiplier fallback)",
    },
    {
        "name": "HundredFloat",
        "va": "0x1469263f0",
        "bytes": "0000c842",
        "value_f32": 100.0,
        "meaning": "percent ceiling used by rate helper 0x144de6410 and weight normalizer 0x144de6440",
    },
]

STRING_LITERALS = [
    {
        "va": "0x14793bea8",
        "encoding": "utf-16le",
        "text": " FamSkill",
        "meaning": "debug-only FString constructed/freed in ApplyDrinkTransform when rule fromModifier(+0x1d)!=0; no gameplay effect",
    },
    {
        "va": "0x14793be84",
        "encoding": "utf-16le",
        "first8_bytes_hex": "fa572c6700000000",
        "meaning": "debug log label for normal-pool pick in GetCandidate (UTF-16LE code units 0x57fa 0x672c; non-ASCII; not gameplay)",
    },
    {
        "va": "0x14793be8c",
        "encoding": "utf-16le",
        "first8_bytes_hex": "79728a6b00000000",
        "meaning": "debug log label for special-pool pick in GetCandidate (UTF-16LE code units 0x7279 0x6b8a; non-ASCII; not gameplay)",
    },
    {
        "va": "0x14793be98",
        "encoding": "utf-16le",
        "first8_bytes_hex": "2800095916538c5f",
        "meaning": "debug format string used around transformed drink result (UTF-16LE; non-ASCII; not gameplay)",
    },
]

# ---------------------------------------------------------------------------
# Float32 / deterministic reference model (mirrors the recovered assembly)
# ---------------------------------------------------------------------------

RATE_SCALE = 0.0030518509447574615
PICK_SCALE = 3.0518509447574615e-05
SLOT_SCALE = 6.103701889514923e-05
DEFAULT_BASE_MIN_RATE = 60
DEFAULT_SPECIAL_RATE_PER_KIND = 10
DEFAULT_STRONG_SPECIAL_WEIGHT = 50
DEFAULT_WEAK_SPECIAL_WEIGHT = 50
SPECIAL_WEIGHT_CLAMP = 99


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def rate_roll_value(rand15: int) -> int:
    """ApplyDrinkTransform Rate roll: min(99, trunc(f32(rand&0x7fff)*RATE_SCALE))."""
    n = rand15 & 0x7FFF
    raw = int(f32(f32(n) * f32(RATE_SCALE)))
    return min(99, raw)


def rate_roll_succeeds(rand15: int, rate: int) -> bool:
    if rate <= 0:
        return False
    return rate_roll_value(rand15) < rate


def fallback_slot_is_strong(rand15: int) -> bool:
    """SetupDrinkDeck fallback slot: strong iff min(1, trunc(f32(n)*f32(2/32767))) == 0."""
    n = rand15 & 0x7FFF
    v = int(f32(f32(n) * f32(SLOT_SCALE)))
    return min(v, 1) == 0


def compute_base_threshold_rate(n_special: int, rate_per_kind: float, min_rate: float) -> float:
    """0x144de6410: clamp(100 - N*ratePerKind, minRate, 100)."""
    return min(100.0, max(f32(min_rate), f32(100.0 - f32(float(n_special) * f32(rate_per_kind)))))


def normalize_pool_weights(has_base: bool, base_rate: float, weights: list[float]) -> dict:
    """0x144de6440: returns threshold and normalized special weights (sum 100 when any mass)."""
    base = max(f32(base_rate), 0.0) if has_base else 0.0
    pos = [max(f32(w), 0.0) for w in weights]
    total = f32(base + sum(pos))
    count = len(pos)
    if total > 0.0:
        scale = f32(1.0 / total)
        threshold = f32(f32(base * 100.0) * scale)
        out = [f32(f32(w * 100.0) * scale) for w in pos]
        return {"threshold": threshold, "weights": out, "mode": "normalized"}
    if has_base:
        return {"threshold": 100.0, "weights": [0.0] * count, "mode": "base_only"}
    if count <= 0:
        return {"threshold": 0.0, "weights": [], "mode": "empty"}
    uniform = f32(100.0 / count)
    return {"threshold": 0.0, "weights": [uniform] * count, "mode": "uniform_no_base"}


def weighted_pick(weights: list[float], rand15: int):
    """0x144df3c80: returns index; uniform fallback (0..count-1) if sum<=0/mismatch.

    For the deterministic trace, the uniform fallback is computed as
    floor((rand15 / 32768) * count) clamped to [0, count-1] (a possible outcome
    of engine RandRange; the real uniform path is delegated to 0x141ea8830).
    """
    count = len(weights)
    if count == 0:
        return {"index": None, "path": "empty"}
    pos = [max(f32(w), 0.0) for w in weights]
    total = f32(sum(pos))
    if total <= 0.0:
        idx = min(count - 1, int((rand15 & 0x7FFF) / 32768.0 * count))
        return {"index": idx, "path": "uniform_fallback"}
    thr = f32(f32(f32(rand15 & 0x7FFF) * f32(PICK_SCALE)) * total)
    for i, w in enumerate(pos):
        if w <= 0.0:
            continue
        if thr < w:
            return {"index": i, "path": "weighted", "threshold_value": thr}
        thr = f32(thr - w)
    for i in range(count - 1, -1, -1):
        if pos[i] > 0.0:
            return {"index": i, "path": "weighted_last_positive"}
    return {"index": count - 1, "path": "last_index"}


# --- synthetic drink / pool / transform model ---------------------------------


def _drink(drink_id: int, alcohol: int, *, enabled: bool = True, draw_only_by_transform: bool = False,
           is_special: bool = False) -> dict:
    return {
        "id": drink_id,
        "alcohol": alcohol,
        "enabled": enabled,
        "draw_only_by_transform": draw_only_by_transform,
        "is_special": is_special,
        "shift": 0,
    }


def build_pool_model(ms: dict, strong_flag: int) -> dict:
    """Reference model of PoolBuilder 0x144dee180 + 0x144de6440."""
    rule = ms.get("rule") or {}
    min_rate = 0.0 if ms.get("ignore_base_min_rate", False) else float(
        rule.get("base_min_rate", DEFAULT_BASE_MIN_RATE))
    allowed = ms.get("allowed_alcohols") or []
    buckets = ms.get("buckets") or {}

    if allowed:
        candidates = []
        for key in sorted(buckets.keys()):
            candidates.extend(buckets[key])
    else:
        candidates = list(buckets.get(strong_flag, []))

    normal: list[dict] = []
    special: list[dict] = []
    transform_only: list[dict] = []
    for d in candidates:
        if d is None or not d["enabled"]:
            continue
        if allowed and d["alcohol"] not in allowed:
            continue
        if d["draw_only_by_transform"]:
            transform_only.append(d)
        elif d["is_special"]:
            if not any(s["id"] == d["id"] for s in special):
                special.append(d)
        else:
            normal.append(d)

    blocked = set(ms.get("blocked_ids") or [])
    for d in ms.get("temporarily_drawable") or []:
        if d is None or not d["enabled"]:
            continue
        if d["id"] in blocked:
            continue
        if allowed:
            if d["alcohol"] not in allowed:
                continue
        else:
            if (d["alcohol"] >= 4) != (strong_flag != 0):
                continue
        # findable in drawable buckets (0x144df0630) or scan temp list by ID (both require enabled)
        found = any(x["id"] == d["id"] and x["enabled"] for b in buckets.values() for x in b)
        if not found:
            found = any(x["id"] == d["id"] and x["enabled"] for x in (ms.get("temporarily_drawable") or []))
        if not found:
            continue
        transform_only = [t for t in transform_only if t["id"] != d["id"]]
        existing = {x["id"] for x in normal} | {x["id"] for x in special}
        if d["id"] not in existing:
            if d["is_special"]:
                special.append(d)
            else:
                normal.append(d)

    has_base = len(normal) > 0
    if has_base:
        rate_per_kind = rule.get("special_rate_per_kind", DEFAULT_SPECIAL_RATE_PER_KIND)
        base_rate = compute_base_threshold_rate(len(special), float(rate_per_kind), min_rate)
    else:
        base_rate = 0.0
        min_rate = 0.0

    special_weights = []
    for d in special:
        rate = rule.get("strong_special_weight", DEFAULT_STRONG_SPECIAL_WEIGHT) if d["alcohol"] >= 4 \
            else rule.get("weak_special_weight", DEFAULT_WEAK_SPECIAL_WEIGHT)
        weight = f32(f32(float(rate)) * f32(ms.get("special_rate_multiplier", 1.0)))
        weight = f32(weight * f32(1.0))  # soul multiplier (default 1.0)
        weight = f32(weight * f32(1.0))  # object multiplier (default 1.0)
        special_weights.append(weight)

    norm = normalize_pool_weights(has_base, base_rate, special_weights)
    return {
        "normal": [d["id"] for d in normal],
        "special": [d["id"] for d in special],
        "transform_only": [d["id"] for d in transform_only],
        "min_rate": min_rate,
        "base_rate": base_rate,
        "special_weights": special_weights,
        "threshold": norm["threshold"],
        "normalized_special_weights": norm["weights"],
        "normalize_mode": norm["mode"],
    }


def apply_transform_model(ms: dict, source, strong_flag: int, rules: list[dict], rand15: int):
    """Reference model of ApplyDrinkTransform 0x144deb6c0."""
    if source is None:
        return None
    if not rules:
        return source
    source_id = source["id"]
    source_alc = source["alcohol"]
    allowed = ms.get("allowed_alcohols") or []
    blocked = set(ms.get("blocked_ids") or [])
    drawable_ids = {d["id"] for b in (ms.get("buckets") or {}).values() for d in b if d["enabled"]}
    temp_ids = {d["id"] for d in (ms.get("temporarily_drawable") or [])}

    for idx, rule in enumerate(rules):
        rtype = rule.get("source_type", 0)
        target_id = rule["target_id"]
        if target_id == -1 or target_id == source_id:
            continue
        if target_id in blocked:
            continue
        # AllowedAlcohols target blessed-alcohol gate
        if allowed and rule.get("target_present", True):
            target_alc = rule.get("target_base_alcohol", 0)
            shift = clamp_shift(target_id, ms, rule.get("target_shift", 0))
            blessed = f32_shift_int(target_alc, shift)
            if blessed is None or blessed not in allowed:
                continue
        # Source match
        if rtype == 0:
            if rule.get("source_id", -1) == -1 or rule.get("source_id", -2) != source_id:
                continue
        elif rtype == 1:
            want = rule.get("source_alcohol_type", 0)
            if allowed:
                actual = 1 if (source_alc >= 4) else 0
            else:
                actual = 1 if (strong_flag != 0) else 0
            if want != actual:
                continue
        elif rtype == 2:
            pass
        else:
            continue
        # Target resolve: drawable deck bypass (0x144df0630) else unlock gate
        if target_id in drawable_ids:
            pass
        else:
            if not rule.get("target_present", True) or not rule.get("target_enabled", True):
                continue
            if rule.get("require_unlocked", False):
                if target_id not in temp_ids:
                    continue
        rate = rule.get("rate", 0)
        if rate <= 0:
            continue
        if rate_roll_succeeds(rand15, rate):
            return {"target_id": target_id, "returned": "target", "rule_index": idx}
    return {"target_id": source_id, "returned": "source", "rule_index": None}


def clamp_shift(target_id: int, ms: dict, target_shift: int) -> int:
    """n = clamp(min(16, GetDrinkBlessingCount(MS,id)) - target+0xac, 0, 16)."""
    count = min(16, (ms.get("blessing_counts") or {}).get(target_id, 0))
    n = count - target_shift
    return max(0, min(16, n))


def f32_shift_int(value: int, shift: int):
    """32-bit integer doubling loop with [-99,99] clamp mirroring drink blessing shift."""
    v = int(value)
    for _ in range(max(0, min(16, shift))):
        v = (v * 2) & 0xFFFFFFFF
        if v >= 0x80000000:
            v -= 0x100000000
    return max(-99, min(99, v))


def sort_deck_model(ids_with_alc: list[tuple[int, int]]) -> list[int]:
    """Comparator: Alcohol(+0x4c) ascending, then DrinkID(+0x34) descending."""
    return [d for d, _ in sorted(ids_with_alc, key=lambda pair: (pair[1], -pair[0]))]


# ---------------------------------------------------------------------------
# Data crosschecks (cooked JSON committed in the repo)
# ---------------------------------------------------------------------------


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _ref_basename(value: str) -> str:
    return value.rsplit("/", 1)[-1]


def _rule_from_cooked(rule: dict) -> dict:
    src = rule.get("SourceDrink")
    tgt = rule.get("TargetDrink")
    src_asset = src.get("asset", "") if isinstance(src, dict) else ""
    tgt_asset = tgt.get("asset", "") if isinstance(tgt, dict) else ""
    return {
        "SourceType": rule.get("SourceType"),
        "SourceDrink": _ref_basename(src_asset) if src_asset else "",
        "SourceAlcoholType": rule.get("SourceAlcoholType"),
        "TargetDrink": _ref_basename(tgt_asset) if tgt_asset else "",
        "Rate": rule.get("Rate"),
        "bRequireTargetUnlocked": rule.get("bRequireTargetUnlocked"),
    }


def derive_data_crosschecks() -> dict:
    rule_assets = load_json(MAIN_RULE_PATH)["assets"]
    rule = next(a for a in rule_assets if a.get("name") == "DA_MainGameRule")
    props = rule["properties"]
    initial_unlocked = [_ref_basename(x["asset"]) for x in props.get("InitialUnlockedDrinks", [])]
    base_rules = [_rule_from_cooked(r) for r in props.get("DrinkTransformRules", [])]
    patterns = [
        {
            "StrongDrinkCount": p.get("StrongDrinkCount"),
            "WeakDrinkCount": p.get("WeakDrinkCount"),
            "Weight": p.get("Weight"),
        }
        for p in props.get("DrinkDeckPatterns", [])
    ]

    drinks = {}
    for asset in load_json(DRINKS_PATH)["assets"]:
        p = asset["properties"]
        drinks[str(p.get("DrinkID"))] = {
            "asset": asset.get("name"),
            "DrinkID": p.get("DrinkID"),
            "Alcohol": p.get("Alcohol"),
            "TP": p.get("TP"),
            "bDrawOnlyByTransform": bool(p.get("bDrawOnlyByTransform", False)),
            "bIsSpecial": bool(p.get("bIsSpecial", False)),
            "bAlcoholFollowsBartender": bool(p.get("bAlcoholFollowsBartender", False)),
            "bIgnorePerGlassAlcoholEffects": bool(p.get("bIgnorePerGlassAlcoholEffects", False)),
        }

    blueprints = load_json(BLUEPRINTS_PATH)["blueprints"]
    fam_modifiers = {}
    for key in [
        "GA_FamSkillEffect_Astakila",
        "GA_FamSkillEffect_Armageddon",
        "GA_FamSkillEffect_Chaser",
        "GA_FamSkillEffect_HellSpiritus",
        "GA_FamSkillEffect_InfernoSeven",
        "GA_FamSkillEffect_SuddenDeath",
    ]:
        bp = blueprints.get(key)
        if bp is not None:
            fam_modifiers[key] = bp.get("cdo_properties", {}).get("Modifier")

    # Cooked unlock lists: search_mode.json is a compiled dump of search/key-item/soul
    # data assets; regex extracts every non-empty UnlockDrinks* list.
    search_text = SEARCH_MODE_PATH.read_text(encoding="utf-8")
    unlock_lists = re.findall(r'UnlockDrinks\w*"\s*:\s*\[([^\]]*)\]', search_text)
    unlock_targets = sorted({m for lst in unlock_lists for m in re.findall(r"DA_Drink_\d+", lst)})
    key_items = load_json(KEY_ITEMS_PATH)["assets"]
    key_item_unlock = {}
    for asset in key_items:
        props2 = asset.get("properties", {})
        for k, v in props2.items():
            if "UnlockDrink" in k and v:
                key_item_unlock[asset.get("name") + "." + k] = [
                    _ref_basename(x.get("asset", "")) if isinstance(x, dict) else x for x in v
                ]
    fam_skills = load_json(FAM_SKILLS_PATH)["assets"]
    fam_unlock_props = {}
    for asset in fam_skills:
        for k, v in asset.get("properties", {}).items():
            if "UnlockDrink" in k and v:
                fam_unlock_props[asset.get("name") + "." + k] = v

    return {
        "main_game_rule": {
            "InitialUnlockedDrinks": initial_unlocked,
            "DrinkTransformRules": base_rules,
            "DrinkDeckPatterns": patterns,
            "serialized_fields_present": sorted(
                k for k in props
                if k in ("BaseDrinkMinRate", "SpecialDrinkRatePerKind",
                         "StrongSpecialDrinkWeight", "WeakSpecialDrinkWeight")
            ),
            "note": "pool rate constants are read directly from DA_MainGameRule +0x184/+0x188/+0x18c/+0x190; if the rule asset is null the code falls back to literal 60/10/50/50. The extracted property list does not serialize those four fields, so their cooked values are treated as defaults/unknown from JSON alone and are not asserted here.",
        },
        "drinks": drinks,
        "fam_modifier_cdos": fam_modifiers,
        "unlock_lists": {
            "search_mode_json_list_count": len(unlock_lists),
            "search_mode_json_targets": unlock_targets,
            "key_item_unlock_props": key_item_unlock,
            "fam_skill_unlock_props": fam_unlock_props,
            "targets_0030_or_0040_found": any(
                t in ("DA_Drink_0030", "DA_Drink_0040") for t in unlock_targets
            ) or any("0030" in json.dumps(v) or "0040" in json.dumps(v)
                     for v in list(key_item_unlock.values()) + list(fam_unlock_props.values())),
        },
    }


# ---------------------------------------------------------------------------
# Reference traces (deterministic model outputs stored in the artifact)
# ---------------------------------------------------------------------------


def build_traces(data: dict) -> dict:
    traces = {}

    # T1: rate roll table / boundary values
    rates = {
        "0": {"succeeds_n0": rate_roll_succeeds(0, 0), "succeeds_n32767": rate_roll_succeeds(32767, 0)},
        "1": {"succeeds_n0": rate_roll_succeeds(0, 1), "succeeds_n327": rate_roll_succeeds(327, 1),
              "succeeds_n328": rate_roll_succeeds(328, 1), "succeeds_n32767": rate_roll_succeeds(32767, 1)},
        "30": {"succeeds_n0": rate_roll_succeeds(0, 30), "succeeds_n9830": rate_roll_succeeds(9830, 30),
               "succeeds_n9831": rate_roll_succeeds(9831, 30)},
        "100": {"succeeds_n0": rate_roll_succeeds(0, 100),
                "succeeds_n32767": rate_roll_succeeds(32767, 100)},
    }
    traces["T1_rate_roll"] = {
        "formula": "n=rand()&0x7fff; pct=min(99, trunc(f32(n)*f32(0x3b480190))); success iff Rate>0 and pct<Rate",
        "samples": {str(n): rate_roll_value(n) for n in [0, 1, 327, 328, 16384, 32766, 32767]},
        "by_rate": rates,
        "rate_positive_count": sum(1 for n in range(32768) if rate_roll_succeeds(n, 30)),
        "rate_100_count": sum(1 for n in range(32768) if rate_roll_succeeds(n, 100)),
    }

    # T2: fallback 3-slot 50/50 roll distribution
    strong_count = sum(1 for n in range(32768) if fallback_slot_is_strong(n))
    first_weak = next(n for n in range(32768) if not fallback_slot_is_strong(n))
    traces["T2_fallback_three_slot"] = {
        "formula": "strong iff min(1, trunc(f32(n)*f32(0x38800100))) == 0, n=rand()&0x7fff",
        "strong_rand_count": strong_count,
        "weak_rand_count": 32768 - strong_count,
        "first_weak_rand": first_weak,
        "samples": {str(n): ("strong" if fallback_slot_is_strong(n) else "weak")
                    for n in [0, 16383, 16384, 32767]},
        "slot_call_sites": ["0x144df7a7e", "0x144df7b2f", "0x144df7be0"],
        "slot_count": 3,
        "owner_u14_correction": "owner U14/U03 claim 'fallback four-slot draw' is wrong; assembly has exactly three unrolled strong/weak rolls and three GetCandidate calls",
    }

    # T3: SetupDrinkDeck rule order + first-match/no-chaining with Armageddon modifier
    armageddon_rules = [
        {"source_type": 1, "source_id": -1, "source_alcohol_type": 1, "target_id": 40,
         "target_present": True, "target_enabled": True, "target_base_alcohol": 9,
         "target_shift": 0, "rate": 100, "require_unlocked": False, "from_modifier": True},
        {"source_type": 1, "source_id": -1, "source_alcohol_type": 0, "target_id": 30,
         "target_present": True, "target_enabled": True, "target_base_alcohol": -3,
         "target_shift": 0, "rate": 100, "require_unlocked": False, "from_modifier": True},
    ]
    base_rules = [
        {"source_type": 0, "source_id": 10, "source_alcohol_type": 0, "target_id": 30,
         "target_present": True, "target_enabled": True, "target_base_alcohol": -3,
         "target_shift": 0, "rate": 30, "require_unlocked": True, "from_modifier": False},
        {"source_type": 0, "source_id": 10, "source_alcohol_type": 0, "target_id": 40,
         "target_present": True, "target_enabled": True, "target_base_alcohol": 9,
         "target_shift": 0, "rate": 100, "require_unlocked": True, "from_modifier": False},
    ]
    ms_arm = {"buckets": {1: [_drink(20, 5), _drink(80, 5, is_special=True)],
                          0: [_drink(10, 1), _drink(70, 1, is_special=True)]},
              "temporarily_drawable": [], "allowed_alcohols": [], "blocked_ids": []}
    ms_base = {"buckets": {1: [_drink(20, 5)], 0: [_drink(10, 1)]},
               "temporarily_drawable": [], "allowed_alcohols": [], "blocked_ids": []}
    d10 = _drink(10, 1)
    d20 = _drink(20, 5)
    traces["T3_setup_order_and_first_match"] = {
        "rule_array_order": "AppendTransformRules(MS+0x3b0, fromModifier=1) then AppendTransformRules(Rule+0x198, fromModifier=0)",
        "armageddon_plus_base_weak_0010": apply_transform_model(
            ms_arm, d10, 0, armageddon_rules + base_rules, 0),
        "armageddon_plus_base_strong_0020": apply_transform_model(
            ms_arm, d20, 1, armageddon_rules + base_rules, 0),
        "base_only_weak_0010_0030_locked": apply_transform_model(
            ms_base, d10, 0, base_rules, 0),
        "base_only_weak_0010_0030_unlocked_in_deck": apply_transform_model(
            {"buckets": {1: [_drink(20, 5)], 0: [_drink(10, 1), _drink(30, -3)]},
             "temporarily_drawable": [], "allowed_alcohols": [], "blocked_ids": []},
            d10, 0, base_rules, 0),
        "note": "first passing rule with a winning rate roll returns immediately (target is returned, never re-fed as source)",
    }

    # T4: HellSpiritus continue after failed rate roll
    hell_rules = [
        {"source_type": 1, "source_id": -1, "source_alcohol_type": 1, "target_id": 40,
         "target_present": True, "target_enabled": True, "target_base_alcohol": 9,
         "target_shift": 0, "rate": 20, "require_unlocked": False, "from_modifier": True},
        {"source_type": 0, "source_id": 10, "source_alcohol_type": 0, "target_id": 40,
         "target_present": True, "target_enabled": True, "target_base_alcohol": 9,
         "target_shift": 0, "rate": 100, "require_unlocked": False, "from_modifier": True},
    ]
    # Source 0010 is weak (Alcohol 1) so first rule (Strong) does not match.
    # Use a strong source with ID 10 (synthetic, Alcohol 5) to exercise roll-failure fallthrough.
    strong_id10 = _drink(10, 5)
    failures = [n for n in range(32768) if not rate_roll_succeeds(n, 20)]
    traces["T4_hellspiritus_continue_on_failed_roll"] = {
        "rules": [{"source_type": "AlcoholType Strong", "target": 40, "rate": 20},
                  {"source_type": "SpecificDrink 0010", "target": 40, "rate": 100}],
        "strong_0010_with_rand_fail_rule1": apply_transform_model(
            ms_arm, strong_id10, 1, hell_rules, failures[0]),
        "strong_0010_with_rand_pass_rule1": apply_transform_model(
            ms_arm, strong_id10, 1, hell_rules, 0),
        "first_failing_rand_for_rate_20": failures[0],
        "note": "a rule that matches source but loses its rate roll falls through to the next rule; earlier failure does not consume the source",
    }

    # T5: AllowedAlcohols + TemporarilyDrawableDrinks (SuddenDeath)
    ms_sd = {
        "buckets": {
            1: [_drink(20, 5), _drink(40, 9, draw_only_by_transform=True), _drink(80, 5, is_special=True)],
            0: [_drink(10, 1), _drink(30, -3, draw_only_by_transform=True), _drink(70, 1, is_special=True)],
        },
        "temporarily_drawable": [_drink(40, 9, draw_only_by_transform=True)],
        "blocked_ids": [],
        "allowed_alcohols": [5, 9],
        "ignore_base_min_rate": False,
        "special_rate_multiplier": 1.0,
        "rule": {},
    }
    def _rule_0010_to(target_id: int, base_alc: int, require_unlocked: bool) -> dict:
        return {
            "source_type": 0, "source_id": 10, "source_alcohol_type": 0,
            "target_id": target_id, "target_present": True, "target_enabled": True,
            "target_base_alcohol": base_alc, "target_shift": 0, "rate": 100,
            "require_unlocked": require_unlocked, "from_modifier": False,
        }

    gate_temp_only = {
        "buckets": {1: [_drink(20, 5)], 0: [_drink(10, 1)]},
        "temporarily_drawable": [_drink(40, 9)],
        "allowed_alcohols": [5, 9],
        "blocked_ids": [],
    }
    gate_deck_has_0030 = {
        "buckets": {1: [_drink(20, 5)], 0: [_drink(10, 1), _drink(30, -3)]},
        "temporarily_drawable": [],
        "allowed_alcohols": [],
        "blocked_ids": [],
    }
    gate_temp_0030 = {
        "buckets": {1: [_drink(20, 5)], 0: [_drink(10, 1)]},
        "temporarily_drawable": [_drink(30, -3)],
        "allowed_alcohols": [5, 9],
        "blocked_ids": [],
    }
    traces["T5_allowed_alcohols_and_temporarily_drawable"] = {
        "setup": "SuddenDeath AllowedAlcohols=[5,9], TemporarilyDrawableDrinks=[0040]; deck buckets include 0010(1),0020(5),0030(-3,transform-only),0040(9,transform-only),0070(1,special),0080(5,special)",
        "pool_strong": build_pool_model(ms_sd, 1),
        "gate_temp_only_0010_to_0030_require_unlocked": apply_transform_model(
            gate_temp_only, _drink(10, 1), 0, [_rule_0010_to(30, -3, True)], 0),
        "gate_temp_only_0010_to_0040_require_unlocked": apply_transform_model(
            gate_temp_only, _drink(10, 1), 0, [_rule_0010_to(40, 9, True)], 0),
        "gate_temp_only_0010_to_0040_require_unlocked_false": apply_transform_model(
            gate_temp_only, _drink(10, 1), 0, [_rule_0010_to(40, 9, False)], 0),
        "gate_temp_0030_blocked_by_allowed_alcohols": apply_transform_model(
            gate_temp_0030, _drink(10, 1), 0, [_rule_0010_to(30, -3, True)], 0),
        "gate_deck_contains_0030_bypass": apply_transform_model(
            gate_deck_has_0030, _drink(10, 1), 0, [_rule_0010_to(30, -3, True)], 0),
        "note": "AllowedAlcohols replaces the pool bucket lookup with all buckets filtered to Alcohol in list, and makes the target gate compare blessed target alcohol against the list; 0040 is admitted from TemporarilyDrawableDrinks and removed from transform-only; a target already in the drawable deck MS+0xd8 bypasses the unlock gate",
    }

    # T6/T7: weight normalization, base threshold and min-rate interaction
    traces["T6_weights_and_min_rate"] = {
        "case_base60_one_special50": normalize_pool_weights(True, 60.0, [50.0]),
        "case_base60_three_special50": normalize_pool_weights(True, 60.0, [50.0, 50.0, 50.0]),
        "case_base_default10specials": {
            "rate_helper": compute_base_threshold_rate(10, 10.0, 60.0),
            "normalized": normalize_pool_weights(True, compute_base_threshold_rate(10, 10.0, 60.0),
                                                 [50.0] * 10),
        },
        "case_no_normal_three_special": normalize_pool_weights(False, 0.0, [50.0, 50.0, 50.0]),
        "case_zero_specials_with_base": normalize_pool_weights(True, 60.0, [0.0, 0.0]),
        "case_zero_base_and_zero_specials_with_base": normalize_pool_weights(True, 0.0, [0.0, 0.0]),
        "case_all_zero_no_base": normalize_pool_weights(False, 0.0, [0.0, 0.0, 0.0]),
        "inferno_seven": {
            "ignore_base_min_rate": True,
            "special_multiplier": 2.0,
            "rate_helper_n10": compute_base_threshold_rate(10, 10.0, 0.0),
            "weights_10_specials_50x2": [100.0] * 10,
            "normalized_with_base": normalize_pool_weights(
                True, compute_base_threshold_rate(10, 10.0, 0.0), [100.0] * 10),
            "note": "bIgnoreBaseDrinkMinRate only changes minRate from rule default(60) to 0; base pseudo-weight becomes clamp(100-N*10,0,100)=0 at N>=10, so threshold=0 and all draws go to specials with positive weight",
        },
    }

    # T8: GetCandidate branch selection
    traces["T8_get_candidate_branches"] = {
        "normal_only": {"normal_count": 4, "special_count": 0, "path": "uniform_normal"},
        "special_only": {"normal_count": 0, "special_count": 3, "path": "weighted_special"},
        "both_zero": {"normal_count": 0, "special_count": 0, "path": "null"},
        "both_non_zero_roll_below_threshold": {"threshold": 54.545455, "rand15": 0, "roll": 0.0,
                                                "path": "uniform_normal"},
        "both_non_zero_roll_equal_threshold": {"threshold": 50.0, "rand15": 16384,
                                               "roll": f32(f32(16384.0) * f32(RATE_SCALE)),
                                               "path": "weighted_special"},
        "weighted_pick_two_specials": {
            "weights": [60.0, 40.0],
            "rand0": weighted_pick([60.0, 40.0], 0),
            "rand19660": weighted_pick([60.0, 40.0], 19660),
            "rand26214": weighted_pick([60.0, 40.0], 26214),
            "rand32767": weighted_pick([60.0, 40.0], 32767),
        },
        "weighted_pick_zero_sum_fallback": weighted_pick([0.0, 0.0], 100),
    }

    # T9: deck sort
    deck = [(10, 1), (20, 5), (30, -3), (40, 9), (50, 1), (120, 1)]
    traces["T9_deck_sort"] = {
        "input": [{"id": i, "alcohol": a} for i, a in deck],
        "sorted_ids": sort_deck_model(deck),
        "comparator": "Alcohol(+0x4c) ascending; ties DrinkID(+0x34) descending",
    }

    # T10: unlock source audit from data + exe call graph facts
    ul = data["unlock_lists"]
    traces["T10_unlock_audit"] = {
        "initial_unlocked": data["main_game_rule"]["InitialUnlockedDrinks"],
        "base_transform_rules": data["main_game_rule"]["DrinkTransformRules"],
        "cooked_unlock_targets": ul["search_mode_json_targets"],
        "cooked_unlock_list_count": ul["search_mode_json_list_count"],
        "key_item_unlock_props": ul["key_item_unlock_props"],
        "targets_0030_or_0040_found": ul["targets_0030_or_0040_found"],
        "native_unlock_plumbing": [
            "0x144d2ab70 UFunction thunk BCS_PlayerProgressSubsystem.UnlockDrink -> 0x144e136c0",
            "0x144e136c0 -> 0x144e05b40 add drink pointer to this+0x2e0, then 0x144e0eb50 rebuild, then delegates",
            "0x144dccf90 RewardEffect_UnlockDrink apply -> 0x144e136c0",
            "0x144e29524 item grant path reads soft-ptr arrays +0x168/+0x178 -> 0x144e136c0",
            "0x144e2e372 soul/reward path reads +0x68 array -> UnlockDrink",
        ],
        "permanent_unlock_of_0030_0040": "UNRESOLVED on fresh save: 0030/0040 are not in InitialUnlockedDrinks and no cooked UnlockDrinks/UnlockDrinksOnFirstGrant list contains them; they are usable via transform rules and TemporarilyDrawableDrinks (which do not touch PlayerProgress unlocked list).",
    }

    return traces


# ---------------------------------------------------------------------------
# Artifact construction
# ---------------------------------------------------------------------------


def build_artifact() -> dict:
    data = derive_data_crosschecks()
    traces = build_traces(data)

    return {
        "schema": SCHEMA,
        "task": "p15",
        "agent": 45,
        "slice": "U03",
        "title": "DrinkTransformRules roll protocol, rule order/chaining, unlock gate for 0030/0040, draw-modifier pools and min-rate/base-rate interaction",
        "base": BASE,
        "source": {
            "exe_name": "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "exe_sha256": EXE_SHA256,
            "exe_size": EXE_SIZE,
            "image_base": "0x140000000",
            "disassembler": "capstone 5.0.7 + pefile 2024.8.26 (local analysis only)",
            "original_game_files_committed": False,
            "ios_port_used": False,
        },
        "functions": FUNCTIONS,
        "constants": CONSTANTS,
        "string_literals": STRING_LITERALS,
        "runtime_rule_layout": {
            "struct_size": 32,
            "offset_0x00": "SourceType (u8): EBCS_DrinkTransformSourceType 0=SpecificDrink, 1=AlcoholType, 2=Any",
            "offset_0x04": "SourceDrinkID (i32): source runtime drink +0x34, or -1 when SourceType!=SpecificDrink or source soft ptr unresolved",
            "offset_0x08": "SourceAlcoholType (u8): EBCS_DrinkAlcoholType 0=Weak, 1=Strong (cooked elem+0x30)",
            "offset_0x0c": "TargetDrinkID (i32): target asset +0x34",
            "offset_0x10": "TargetDrink ptr (runtime drink/asset pointer)",
            "offset_0x18": "Rate (i32 percent; cooked elem+0x60)",
            "offset_0x1c": "bRequireTargetUnlocked (u8; cooked elem+0x64)",
            "offset_0x1d": "fromModifier (u8; 1=modifier AdditionalTransformRules, 0=base rule asset)",
        },
        "cooked_rule_layout": {
            "BCS_DrinkTransformRule": {
                "stride": "0x68",
                "SourceType": "elem+0x00",
                "SourceDrink": "elem+0x08 TSoftObjectPtr resolved only when SourceType==0; unresolved -> skip rule",
                "SourceAlcoholType": "elem+0x30",
                "TargetDrink": "elem+0x38 TSoftObjectPtr resolved via 0x1414ae5b0 + class check 0x144cecea0 vs BCS_DrinkDataAsset; unresolved/wrong class -> skip rule",
                "Rate": "elem+0x60",
                "bRequireTargetUnlocked": "elem+0x64",
            }
        },
        "recovered_logic": {
            "append_transform_rules": {
                "va": "0x144dea9a0",
                "behavior": "iterates cooked rule array (R8/r8b=fromModifier, rcx=&outArray, rdx=&sourceArray); each cooked elem stride 0x68 -> runtime ctor 0x144de9b70 (stride 0x20); target soft ptr at elem+0x38 resolved and class-checked; source soft ptr at elem+0x08 resolved only when SourceType(elem+0)==0; unresolved target/source skips rule; SourceDrinkID=runtime source+0x34 or -1; TargetDrinkID=target+0x34; Rate=elem+0x60; bRequireTargetUnlocked=elem+0x64; fromModifier passed through at +0x1d",
                "pseudocode": [
                    "for elem in sourceArray (stride 0x68):",
                    "  tgt = resolve_soft(elem+0x38)  # 0x1414ae5b0; class must be BCS_DrinkDataAsset",
                    "  if tgt is null or not class_ok: continue",
                    "  src = null",
                    "  if u8[elem+0] == 0: src = resolve_soft(elem+0x08); if src is null: continue",
                    "  rule.type = u8[elem+0]",
                    "  rule.source_id = src ? i32[src+0x34] : -1",
                    "  rule.source_alc_type = u8[elem+0x30]",
                    "  rule.target_id = i32[tgt+0x34]",
                    "  rule.target_ptr = tgt",
                    "  rule.rate = i32[elem+0x60]",
                    "  rule.require_unlocked = u8[elem+0x64]",
                    "  rule.from_modifier = fromModifier",
                    "  outArray.push(rule)",
                ],
            },
            "setup_drink_deck": {
                "va": "0x144df7710",
                "behavior": "clears MS+0xc8 TArray (count=0, frees if capacity>0 via 0x1411400d0); early returns at 0x144df7e2b when dword[MS+0xe0]==dword[MS+0x10c]; builds local rule array by appending modifier AdditionalTransformRules (MS+0x3b0, fromModifier=1) FIRST then base MainGameRule DrinkTransformRules (Rule+0x198, fromModifier=0); if Rule==null or no valid positive-weight pattern, performs exactly 3 unrolled fallback strong/weak rolls; for each pattern slot calls GetCandidateDrinkFromPool 0x144def8c0(strongFlag) then 0x144df2a60 + 0x144deb320 and appends to MS+0xc8; finally sorts MS+0xc8 via 0x144dea0f0",
                "early_return_guard": "if dword[MS+0xe0] == dword[MS+0x10c] return after clearing deck; exact field semantics unresolved (context guard, not a rule parameter)",
                "rule_order": ["MS+0x3b0 modifier rules (fromModifier=1)", "Rule+0x198 base rules (fromModifier=0)"],
                "pattern_selection": {
                    "source": "Rule+0x1a8 ptr, Rule+0x1b0 count, stride 12 bytes = {i32 strongCount, i32 weakCount, i32 weight}",
                    "valid_filter": "strong+weak > 0 and weight > 0",
                    "roll": "0x141ea8830(1, totalWeight) inclusive; subtract cumulative weight until roll <= weight (weighted interval selection)",
                    "base_asset_patterns": "4 rows (1s2w w45, 2s1w w45, 0s3w w5, 3s0w w5); total weight 100",
                },
                "fallback": {
                    "slots": 3,
                    "slot_roll_site": ["0x144df7a44", "0x144df7af5", "0x144df7ba6"],
                    "candidate_call_site": ["0x144df7a7e", "0x144df7b2f", "0x144df7be0"],
                    "formula": "n=rand()&0x7fff; v=min(1, trunc(f32(n)*f32(0x146952cb8))); strongFlag=1 iff v==0 else 0 (16384/32768 strong, 16384/32768 weak)",
                    "note": "exactly three independent slots; there is no fourth slot (corrects shared U14 text)",
                },
                "post_processing": "each picked candidate -> 0x144df2a60 runtime copy/blessing doubling -> 0x144deb320 bartender ABV -> append MS+0xc8; final 0x144dea0f0(MS+0xc8) sort; r8b=byte[rsp+0x30] and r9=&rsp+0x30 passed to 0x144dea0f0 are unused by the sort path",
            },
            "deck_sort": {
                "wrapper_va": "0x144dea0f0",
                "leaf_va": "0x144de9f40",
                "comparator": "Alcohol(+0x4c) ascending; on equal Alcohol, DrinkID(+0x34) descending",
                "algorithm": "hybrid quicksort / insertion sort / heapsort over pointer array; leaf ignores r8/r9",
            },
            "apply_drink_transform": {
                "va": "0x144deb6c0",
                "signature": "(rcx=MS, rdx=sourceDrink, r8b=strongFlag, r9=TArray<RuntimeRule>*) -> targetPtr or source/null",
                "chaining": "none: first matching rule whose Rate roll succeeds is returned immediately; no recursion/re-feed of target",
                "per_rule_steps": [
                    "0: source==null -> return 0; empty rules array -> return source",
                    "1: targetID=rule+0xc; if targetID==-1 or targetID==source->DrinkID(+0x34): skip",
                    "2: if targetID present in blocked map MS+0x128 (TMap, stride 0xc): skip",
                    "3: if AllowedAlcohols count MS+0x3c8 != 0 and rule target ptr(+0x10) != null: n=clamp(min(16, GetDrinkBlessingCount(MS,targetID)) - target->[+0xac], 0, 16); v=target->Alcohol(+0x4c) << n (32-bit doubling loop); if v not any dword in MS+0x3c0[0..MS+0x3c8): skip",
                    "4: source match by SourceType(rule+0): 0 SpecificDrink (rule+4 != -1 && rule+4 == source->DrinkID); 1 AlcoholType (if AllowedAlcohols==0 compare rule+8 to strongFlag else compare rule+8 to (source->Alcohol>=4)); 2 Any always matches; other type skip",
                    "5: target resolve: p=0x144df0630(MS,targetID) scans all buckets of MS+0xd8 for enabled(+0x30!=0) drink with ID targetID; if found -> use p and bypass unlock gate; else if bRequireTargetUnlocked(rule+0x1c)==0 require rule+0x10 target ptr non-null and enabled(+0x30!=0) else skip; else (require unlocked) require targetID in MS+0x408 TMap (TemporarilyDrawableDrinks ID map; data+0x408,count+0x410,hash+0x440/+0x450) AND rule+0x10 target ptr non-null and enabled else skip",
                    "6: rate=rule+0x18; if rate<=0 skip; n=rand()&0x7fff; roll=min(99, trunc(f32(n)*f32(0x146aa36e0))); success iff roll < rate",
                    "7: on success: if fromModifier(rule+0x1d)==0 return target; else allocate/free debug FString L\" FamSkill\" via 0x14115ec10/0x1411c4430 then return target (debug only)",
                ],
                "target_gate_summary": "If target is already in the drawable deck buckets MS+0xd8 (returned by 0x144df0630) the bRequireTargetUnlocked check is skipped. Otherwise: require_unlocked=false accepts the rule's target asset pointer if enabled; require_unlocked=true additionally requires the target ID to be present in MS+0x408 (active modifier TemporarilyDrawableDrinks IDs).",
            },
            "modifier_struct": {
                "location": "MS+0x3a8, size 0x40",
                "offsets": {
                    "+0x00": "float SpecialDrinkRateMultiplier (default 1.0f)",
                    "+0x04": "bool bIgnoreBaseDrinkMinRate (also byte MS+0x3ac)",
                    "+0x08": "TArray<BCS_DrinkTransformRule> AdditionalTransformRules (elem 0x68; data MS+0x3b0, count MS+0x3b8)",
                    "+0x18": "TArray<int> AllowedAlcohols (data MS+0x3c0, count MS+0x3c8)",
                    "+0x28": "TArray<TSoftObjectPtr<BCS_DrinkDataAsset>> TemporarilyDrawableDrinks (data MS+0x3d0, count MS+0x3d8; elem stride 0x28)",
                },
            },
            "apply_drink_draw_modifier": {
                "va": "0x144df6de0",
                "behavior": "0x144dea630 copies 0x40-byte modifier struct from r8 to MS+0x3a8; stores input object rdx at MS+0x3e0 via 0x141502df0; clears MS+0x3f8 array count and MS+0x408 TMap; iterates MS+0x3d0/count MS+0x3d8 TSoftObjectPtrs: resolves via 0x1414ae5b0 (+fallback 0x1414d5a90), class-checks via 0x144cecea0 as drink asset, resolves runtime drink via 0x144df2a60, appends to MS+0x3f8 and inserts DrinkID(+0x34) into MS+0x408 via 0x141265780",
                "callers": [
                    "0x144d285a0 (BP VM thunk for draw modifier application; passes MS and modifier struct)",
                    "0x144dd3b50 -> jmp 0x144dd3bc3 (ability/effect apply: gets object via vt+0x170, 0x144d49b10, class flag 0x10200000, calls 0x144df6de0(rcx=MS, rdx=obj, r8=obj+0x4e8))",
                ],
            },
            "pool_builder": {
                "va": "0x144dee180",
                "pool_layout": {
                    "+0x00": "TArray<Drink*> normal (ptr+0,count+8,cap+0xc)",
                    "+0x10": "TArray<Drink*> special (ptr+0x10,count+0x18,cap+0x1c)",
                    "+0x20": "TArray<float> normalized special weights (ptr+0x20,count+0x28)",
                    "+0x30": "TArray<Drink*> transform-only (bDrawOnlyByTransform; ptr+0x30,count+0x38)",
                    "+0x40": "TArray<int> seen IDs",
                    "+0x50": "float threshold percent",
                    "+0x54": "float avg special weight",
                    "+0x58": "float minRate",
                },
                "min_rate": "if MS+0x3ac(bIgnoreBaseDrinkMinRate)!=0 -> 0.0f; else if MS+0x2d0(MainGameRule)!=null -> float(Rule+0x190 BaseDrinkMinRate) else 60.0f",
                "candidate_gather": "if AllowedAlcohols count MS+0x3c8 != 0: concat all buckets of TMap MS+0xd8 (strong and weak); else take bucket keyed strongFlag",
                "first_pass_filter": "skip null or disabled(+0x30==0); if AllowedAlcohols active require Alcohol(+0x4c) in MS+0x3c0[0..MS+0x3c8); then: bDrawOnlyByTransform(+0x49) -> transform-only array; else bIsSpecial(+0x48) -> dedupe by ID and append special; else append normal",
                "temporarily_drawable_pass": "iterate MS+0x3f8/count MS+0x400 (resolved TemporarilyDrawableDrinks): skip null/disabled; skip ID in blocked MS+0x128; filter: if AllowedAlcohols active require Alcohol in MS+0x3c0 else require (Alcohol>=4)==strongFlag; resolve via 0x144df0630 else scan MS+0x3f8 for enabled matching ID; remove matching IDs from transform-only array (stable partition); if ID not already in normal or special: append to special if bIsSpecial else normal; append ID to seen list if absent",
                "weights": {
                    "base_threshold_raw": "if normal count==0 -> 0.0f; else N=special count, ratePerKind=(Rule!=null? Rule+0x184 SpecialDrinkRatePerKind : 10), minRate=pool+0x58; 0x144de6410(N, ratePerKind, minRate) = clamp(100 - N*ratePerKind, minRate, 100); note if normal count==0 pool+0x58 is set to 0",
                    "special_weight": "float(rate) * MS+0x3a8(SpecialDrinkRateMultiplier) * soulMult * objMult; rate = (drink->Alcohol>=4 ? StrongSpecialDrinkWeight(Rule+0x18c) : WeakSpecialDrinkWeight(Rule+0x188)), fallback 50 if Rule==null; soulMult=0x144e2e120(SoulSubsystem(MS+0x144df1a10), drinkID), default 1.0; objMult=*(float*)(0x144e0ab30(B)+0x30) where B=0x144df17e0(MS), default 1.0; non-finite or negative -> replaced by 1.0 (soul/obj) or 0.0 (final weight) via 0x1468f2910 checks",
                    "normalization": "call 0x144de6440(&weights, hasBase=(normal count!=0), &threshold, &outWeights, rawBaseThreshold)",
                    "avg_weight": "pool+0x54 = mean(pool+0x20 weights), 0 if special count<=0",
                },
                "notes": [
                    "base pseudo-weight and special weights are all scaled together; threshold is basePseudoWeight*100/sum, not an independent percentage",
                    "when normal count==0 hasBase=false so basePseudoWeight=0 and threshold=0; special weights are normalized to sum 100",
                    "when minRate=0 and N*rate>=100, base pseudo-weight=0 and threshold=0 even when normal drinks exist, so specials with positive weight always win",
                ],
            },
            "weight_normalization": {
                "va": "0x144de6440",
                "formula": "base = hasBase ? max(rawBaseRate,0) : 0; sum = base + sum(max(w_i,0)); if sum>0: inv=1.0f/sum (divss), threshold=(base*100.0f)*inv, out_i=(max(w_i,0)*100.0f)*inv; elif hasBase: threshold=100.0f exactly, out_i=0 (zeros appended count times); else: threshold=0, out_i=100.0f/count (count>0)",
                "f32_order_note": "threshold and each weight are multiplied by 100 then by (1/sum) in f32; e.g. base=60,sum=60 yields 100.0000076f, matching the assembly's sequential mulss",
            },
            "rate_helper": {
                "va": "0x144de6410",
                "formula": "clamp(100.0 - float(N) * ratePerKind, minRate, 100.0) using SSE minss/maxss",
            },
            "weighted_picker": {
                "va": "0x144df3c80",
                "args_view": "rcx points to view: +0x10 special array, +0x18 special count, +0x20 weights array, +0x28 weights count",
                "behavior": "if special count==0 return null; if weights count != special count or sum(max(w,0))<=0 -> uniform 0x141ea8830(0,count-1); else thr=f32(rand()&0x7fff)*f32(1/32767)*sum; iterate max(w_i,0)>0: if thr < w_i return special[i]; thr -= w_i; after loop scan backwards for first w_i>0 and return it; else return item[count-1]",
            },
            "get_candidate": {
                "va": "0x144def8c0",
                "behavior": "calls PoolBuilder 0x144dee180(MS, &pool, strongFlag); if normal count==0 and special count==0 -> return null; if special count==0 -> uniform normal (0x141ea8830(0,normalCount-1)); if normal count==0 -> weighted special (0x144df3c80); else roll=(rand()&0x7fff)*f32(0x146aa36e0) (0..100), if roll < pool.threshold(+0x50) -> uniform normal else weighted special; then debug string formatting around picked drink, then call ApplyDrinkTransform 0x144deb6c0(MS, picked, strongFlag, rulesArray) and return its result (saved in r15 -> rax=rbx at 0x144defbe6); debug branches are side-effect free apart from temporary FStrings",
                "all_zero_return": "0x144defb88",
                "transform_call_site": "0x144def9b7",
            },
            "init_drink_deck_option": {
                "va": "0x144df1ff0",
                "behavior": "clears maps MS+0x128 (blocked), MS+0x178 (blessing counts), MS+0xd8 (deck buckets); creates bucket key 1 then key 0 in MS+0xd8 via 0x144de9db0, each element (stride 0x20) holds TArray<Drink*> at +8; resolves each input drink via 0x144df2a60, strong=(Alcohol(+0x4c)>=4), appends to bucket[strong]",
                "unlock_semantics": "does NOT add to PlayerProgressSubsystem unlocked list; it only populates the current drawable deck buckets MS+0xd8",
                "callers": "only BP VM thunk 0x144d23370 (reads TArray param from FFrame and calls 0x144df1ff0); no direct native callers found",
            },
            "find_drawable_drink_by_id": {
                "va": "0x144df0630",
                "behavior": "linear scan over every bucket of TMap MS+0xd8 (stride 0x20, bucket array at elem+8) returning first drink with enabled(+0x30)!=0 and DrinkID(+0x34)==arg; null if none",
            },
            "blessing_count_map": {
                "va": "0x144df1060",
                "behavior": "TMap lookup on MS+0x178 (data+0x178, count+0x180) returning int value at entry+4, 0 if missing; named GetDrinkBlessingCount in U12/U10; used by ApplyDrinkTransform AllowedAlcohols blessed-target check and 0x144df2a60 runtime copy shift",
            },
            "unlock_path": {
                "player_progress_unlock_drink": {
                    "thunk": "0x144d2ab70",
                    "core": "0x144e136c0",
                    "behavior": [
                        "0x144d2ab70 is BCS_PlayerProgressSubsystem.UnlockDrink UFunction thunk: extracts Drink arg via 0x14149e3e0/0x1414d5550/0x1414d5580 then calls 0x144e136c0(this, arg)",
                        "0x144e136c0: rdi=0x144e05b40(this, drink); if null return; call 0x144e0eb50(this, 1) rebuild; if byte[this+0x41a]==0 set 1 and fire bool multicast delegate this+0xb0 via 0x142302eb0 with 1; fire delegate this+0x50 with rdi (likely OnDrinkUnlocked)",
                        "0x144e05b40: resolve drink by dword[drink+0x34] via 0x144e09f50(this, id); scan TArray<Object*> this+0x2e0 for ptr; if absent append (retain hook 0x14141a2a0); return resolved ptr",
                        "0x144e0eb50: rebuild function over this+0x2e0 (per-drink 0x144dc37b0, rebuilds maps +0x4c8/+0x4f8/+0x470, re-adds objects at +0x2f0); internal field semantics partially mapped",
                    ],
                    "direct_callers": [
                        "0x144d2ab70 (BP thunk UnlockDrink)",
                        "0x144dccf90-0x144dccfe5 (RewardEffect_UnlockDrink apply candidate: field [rbx+0x60] is drink to unlock; calls 0x144da8e20 to get subsystem)",
                        "0x144e29524-0x144e29ab2 (item/asset grant path: soft-ptr arrays +0x168 and +0x178 on 0x144e2d440(asset); unlocks each resolved drink)",
                        "0x144e2e372-0x144e2e3f4 (mid-function callback in 0x144e2... path: iterates r14+0x68/count r14+0x70 soft ptrs resolved via 0x144e0c900, calls UnlockDrink)",
                    ],
                },
                "cooked_and_blueprint_usage": "StateProbe --scan-refs over 3672 packages found 0 Blueprint/package references to RewardEffect_UnlockDrink or native UnlockDrink beyond name-table mentions in DA_MainGameRule, drinks 0030/0040/0120, DA_KeyItem_GoddessFragment, DA_FamSkillItem_0006 and GA_FamSkillEffect_Armageddon/Astakila/Chaser/HellSpiritus/SuddenDeath; cooked unlock lists target only 0050..0110 (souls) and 0120 (GoddessFragment key item); no native caller of InitDrinkDeckOption(0x144d23370) or ApplyDrinkDrawModifier(0x144d285a0) thunks exists inside the exe (Blueprint-driven)",
                "fresh_save_unlock_of_0030_0040": "UNRESOLVED: 0030/0040 are excluded from InitialUnlockedDrinks, absent from all discovered cooked unlock lists, and their only base transform rules (0010->0030 rate 30; 0010->0040 rate 100) have bRequireTargetUnlocked=true. They are still reachable in play through modifier rules (Chaser/Armageddon/HellSpiritus), TemporarilyDrawableDrinks (Chaser 0030, SuddenDeath 0040) and the deck cards that emit them; permanent unlock likely comes from a Blueprint/save path not referenced by static package text or from a save already containing them.",
            },
        },
        "corrections_to_shared_artifacts": [
            "U03 (shared bar_rules_recovered.json / bar_rules_units.json): roll protocol is now recovered. Rules are appended modifier-first then base into one flat array; ApplyDrinkTransform scans once, skips on target==source/ID==-1/blocked/AllowedAlcohols blessed target mismatch/source mismatch/gate fail/rate<=0/rate-roll fail, returns first winning target immediately, no chaining. Rate <=0 is explicitly skipped. Rate>0 always succeeds when Rate>=100 because roll is clamped to <=99. RNG uses engine rand()&0x7fff with f32 scale 100/32767, not a uniform 0..99 draw.",
            "U03 unlock status: 0030/0040 are not in InitialUnlockedDrinks and no cooked UnlockDrinks list found targets them; base rules requiring unlocked are therefore inert on a fresh save until another (unresolved) unlock path populates PlayerProgress. However target unlock gate is bypassed when target is already present in the current drawable deck buckets MS+0xd8, and TemporarilyDrawableDrinks populates MS+0x408 for require_unlocked=true rules.",
            "U14: fallback deck is THREE (3) unrolled strong/weak slots at 0x144df7a44/0x144df7af5/0x144df7ba6 with candidate calls at 0x144df7a7e/0x144df7b2f/0x144df7be0, not four. Each slot is exactly 50/50 (n in 0..16383 strong, 16384..32767 weak).",
            "U14 pool threshold: the rate helper computes a raw base pseudo-weight clamp(100 - Nspecial*ratePerKind, minRate, 100) (minRate from Rule+0x190 default 60 unless MS+0x3ac bIgnoreBaseDrinkMinRate -> 0, or 0 when normal pool empty), but 0x144de6440 then normalizes base pseudo-weight and special weights together: threshold = base * 100/(base + sum(weights)) and special weights scaled to the same denominator. It is not a standalone percentage and is not just 'default weight 100'.",
            "Shared U03/U14 only describe U03 partially; this helper artifact is additive evidence. Owner files were not modified.",
        ],
        "data_crosschecks": data,
        "reference_traces": traces,
        "blockers": [
            {
                "id": "U03-B1",
                "question": "Which cooked asset/Blueprint/save path permanently unlocks drinks 0030 and 0040 on a fresh save?",
                "status": "unresolved",
                "evidence": "No cooked unlock list in search_mode.json/key_items.json/fam_skills.json targets 0030/0040; StateProbe scan-refs found no package referencing RewardEffect_UnlockDrink or native UnlockDrink; no native caller of InitDrinkDeckOption/ApplyDrawModifier thunks (Blueprint-driven).",
                "next_probe": "Attach a debugger/breakpoint at 0x144e136c0 (or 0x144d2ab70) during fresh-save progression and log the drink pointer/ID and call stack; alternatively inspect Blueprint-generated bytecode/events for calls to UnlockDrink or InitDrinkDeckOption and log InitDrinkDeckOption's input array on level/game start (0x144d23370).",
            },
            {
                "id": "U03-B2",
                "question": "Exact meaning of SetupDrinkDeck early return guard dword[MS+0xe0]==dword[MS+0x10c]",
                "status": "observed-guard; context semantics not named",
                "evidence": "cmp at 0x144df7774, je 0x144df7e2b skips all rule/deck building after clearing MS+0xc8",
                "next_probe": "Find writers of MS+0xe0 and MS+0x10c and log their values during new game/level start.",
            },
        ],
        "summary": "Recovered U03: cooked/runtime rule layouts, AppendTransformRules, SetupDrinkDeck (modifier rules first, base rules second, weighted pattern pick, 3-slot 50/50 fallback, deck sort Alcohol asc/DrinkID desc), ApplyDrinkTransform (first-match, no chaining, unlock gate with deck bypass/MS+0x408, AllowedAlcohols blessed-target check, rate roll min(99,trunc(f32(rand&0x7fff)*f32(100/32767))) < Rate, Rate<=0 skip), ApplyDrinkDrawModifier/TemporarilyDrawableDrinks -> MS+0x3f8/MS+0x408, PoolBuilder AllowedAlcohols/TemporarilyDrawableDrinks filtering, special weight formula and normalization, min-rate/base-rate interaction, GetCandidate branch protocol, weighted picker, InitDrinkDeckOption, and PlayerProgressSubsystem::UnlockDrink plumbing. Permanent fresh-save unlock trigger for 0030/0040 remains an explicit blocker (U03-B1).",
        "verification": {
            "probe_check": "python tools/gameplay/p15_agent45_u03_probe.py --check",
            "unit_tests": "python tests/gameplay/test_p15_agent45_u03.py -v",
            "exe_signatures": "python tools/gameplay/p15_agent45_u03_probe.py --check --exe <original exe>",
        },
    }


def check_offline_inputs(artifact: dict) -> None:
    """Sanity assertions tying the artifact to committed inputs."""
    data = artifact["data_crosschecks"]
    mgr = data["main_game_rule"]
    assert mgr["InitialUnlockedDrinks"] == ["DA_Drink_0010", "DA_Drink_0020"], mgr["InitialUnlockedDrinks"]
    assert len(mgr["DrinkTransformRules"]) == 2
    r0, r1 = mgr["DrinkTransformRules"]
    assert r0 == {
        "SourceType": "EBCS_DrinkTransformSourceType::SpecificDrink",
        "SourceDrink": "DA_Drink_0010",
        "SourceAlcoholType": "EBCS_DrinkAlcoholType::Weak",
        "TargetDrink": "DA_Drink_0030",
        "Rate": 30,
        "bRequireTargetUnlocked": True,
    }, r0
    assert r1["TargetDrink"] == "DA_Drink_0040" and r1["Rate"] == 100 and r1["bRequireTargetUnlocked"] is True
    assert len(mgr["DrinkDeckPatterns"]) == 4
    assert sum(p["Weight"] for p in mgr["DrinkDeckPatterns"]) == 100
    d = data["drinks"]
    assert d["30"]["Alcohol"] == -3 and d["30"]["bDrawOnlyByTransform"] is True
    assert d["40"]["Alcohol"] == 9 and d["40"]["bDrawOnlyByTransform"] is True
    assert d["120"]["bAlcoholFollowsBartender"] is True
    fm = data["fam_modifier_cdos"]
    assert fm["GA_FamSkillEffect_Armageddon"]["AdditionalTransformRules"]["count"] == 2
    assert fm["GA_FamSkillEffect_Chaser"]["TemporarilyDrawableDrinks"]["items"] == ["DA_Drink_0030.DA_Drink_0030"]
    assert fm["GA_FamSkillEffect_SuddenDeath"]["AllowedAlcohols"]["items"] == [5, 9]
    assert fm["GA_FamSkillEffect_InfernoSeven"]["SpecialDrinkRateMultiplier"] == 2.0
    assert fm["GA_FamSkillEffect_InfernoSeven"]["bIgnoreBaseDrinkMinRate"] is True
    assert data["unlock_lists"]["targets_0030_or_0040_found"] is False

    tr = artifact["reference_traces"]
    assert tr["T2_fallback_three_slot"]["strong_rand_count"] == 16384
    assert tr["T2_fallback_three_slot"]["first_weak_rand"] == 16384
    assert tr["T3_setup_order_and_first_match"]["armageddon_plus_base_weak_0010"]["target_id"] == 30
    assert tr["T3_setup_order_and_first_match"]["armageddon_plus_base_strong_0020"]["target_id"] == 40
    assert tr["T3_setup_order_and_first_match"]["base_only_weak_0010_0030_locked"]["target_id"] == 10
    assert tr["T3_setup_order_and_first_match"]["base_only_weak_0010_0030_unlocked_in_deck"]["target_id"] == 30
    assert tr["T4_hellspiritus_continue_on_failed_roll"]["strong_0010_with_rand_fail_rule1"]["target_id"] == 40
    assert tr["T4_hellspiritus_continue_on_failed_roll"]["strong_0010_with_rand_pass_rule1"]["rule_index"] == 0
    p5 = tr["T5_allowed_alcohols_and_temporarily_drawable"]["pool_strong"]
    assert p5["normal"] == [20, 40], p5
    assert p5["special"] == [80], p5
    assert p5["transform_only"] == [], p5
    t5 = tr["T5_allowed_alcohols_and_temporarily_drawable"]
    assert t5["gate_temp_only_0010_to_0030_require_unlocked"]["target_id"] == 10
    assert t5["gate_temp_only_0010_to_0040_require_unlocked"]["target_id"] == 40
    assert t5["gate_temp_only_0010_to_0040_require_unlocked_false"]["target_id"] == 40
    assert t5["gate_temp_0030_blocked_by_allowed_alcohols"]["target_id"] == 10
    assert t5["gate_deck_contains_0030_bypass"]["target_id"] == 30
    t4 = tr["T4_hellspiritus_continue_on_failed_roll"]
    assert t4["strong_0010_with_rand_fail_rule1"]["target_id"] == 40
    assert t4["strong_0010_with_rand_fail_rule1"]["rule_index"] == 1
    assert t4["strong_0010_with_rand_pass_rule1"]["rule_index"] == 0
    assert tr["T9_deck_sort"]["sorted_ids"] == [30, 120, 50, 10, 20, 40]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def pe_va_to_offset(data: bytes, image_base: int, va: int) -> int:
    if len(data) < 0x40:
        raise RuntimeError("exe too small")
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off:pe_off + 4] != b"PE\0\0":
        raise RuntimeError("missing PE signature")
    num_sections = struct.unpack_from("<H", data, pe_off + 6)[0]
    opt_size = struct.unpack_from("<H", data, pe_off + 20)[0]
    opt_off = pe_off + 24
    magic = struct.unpack_from("<H", data, opt_off)[0]
    if magic not in (0x20B, 0x10B):
        raise RuntimeError("unknown optional header magic %#x" % magic)
    if struct.unpack_from("<Q", data, opt_off + 24)[0] != image_base:
        raise RuntimeError("image base mismatch")
    sec_off = opt_off + opt_size
    rva = va - image_base
    for i in range(num_sections):
        off = sec_off + i * 40
        vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, off + 8)
        if vaddr <= rva < vaddr + max(vsize, raw_size):
            if rva - vaddr >= raw_size:
                break
            return raw_ptr + (rva - vaddr)
    raise RuntimeError("VA %#x not mapped" % va)


def check_exe(path: Path) -> dict:
    data = path.read_bytes()
    if len(data) != EXE_SIZE:
        raise RuntimeError("exe size mismatch: %d != %d" % (len(data), EXE_SIZE))
    sha = hashlib.sha256(data).hexdigest()
    if sha != EXE_SHA256:
        raise RuntimeError("exe sha256 mismatch: %s != %s" % (sha, EXE_SHA256))
    checked = 0
    for fn in FUNCTIONS:
        va = int(fn["va"], 16)
        off = pe_va_to_offset(data, EXE_IMAGE_BASE, va)
        raw = data[off:off + 16]
        expected = bytes.fromhex(fn["signature16"])
        if raw != expected:
            raise RuntimeError("%s signature mismatch at %s: exe %s != recorded %s"
                               % (fn["name"], fn["va"], raw.hex(), expected.hex()))
        checked += 1
    for c in CONSTANTS:
        va = int(c["va"], 16)
        off = pe_va_to_offset(data, EXE_IMAGE_BASE, va)
        raw = data[off:off + 4]
        expected = bytes.fromhex(c["bytes"])
        if raw != expected:
            raise RuntimeError("constant %s mismatch at %s: exe %s != recorded %s"
                               % (c["name"], c["va"], raw.hex(), expected.hex()))
        val = struct.unpack("<f", raw)[0]
        if abs(val - c["value_f32"]) > 1e-12:
            raise RuntimeError("constant %s float mismatch: %r != %r" % (c["name"], val, c["value_f32"]))
        checked += 1
    for s in STRING_LITERALS:
        va = int(s["va"], 16)
        off = pe_va_to_offset(data, EXE_IMAGE_BASE, va)
        if "text" in s:
            raw = data[off:off + len(s["text"]) * 2]
            if raw.decode("utf-16le") != s["text"]:
                raise RuntimeError("string literal mismatch at %s" % s["va"])
        else:
            expected = bytes.fromhex(s["first8_bytes_hex"])
            raw = data[off:off + len(expected)]
            if raw != expected:
                raise RuntimeError("string literal mismatch at %s: %s" % (s["va"], raw.hex()))
        checked += 1
    return {
        "exe_sha256": sha,
        "exe_size": len(data),
        "function_signatures_checked": len(FUNCTIONS),
        "constants_checked": len(CONSTANTS),
        "string_literals_checked": len(STRING_LITERALS),
        "matched": checked,
    }


def dumps_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=False) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate artifact and byte-compare it")
    parser.add_argument("--write", action="store_true", help="regenerate the artifact JSON")
    parser.add_argument("--exe", help="optional path to original shipping exe for signature verification")
    args = parser.parse_args(argv)

    artifact = build_artifact()
    check_offline_inputs(artifact)
    text = dumps_json(artifact)

    if args.write:
        OUT_PATH.write_text(text, encoding="utf-8", newline="\n")
        try:
            shown = OUT_PATH.relative_to(ROOT).as_posix()
        except ValueError:
            shown = str(OUT_PATH)
        print("wrote %s (%d bytes)" % (shown, len(text.encode("utf-8"))))
    else:
        if not OUT_PATH.exists():
            raise RuntimeError("artifact missing: %s (run --write)" % OUT_PATH)
        committed = OUT_PATH.read_text(encoding="utf-8")
        check_offline_inputs(load_json(OUT_PATH))
        if args.check and committed != text:
            raise RuntimeError("artifact is stale: run --write")
        if committed != text:
            print("note: artifact differs from regenerated text (run --write)")

    if args.exe:
        res = check_exe(Path(args.exe))
        print("exe verified: size=%d sha256=%s matched=%d functions=%d constants=%d strings=%d"
              % (res["exe_size"], res["exe_sha256"], res["matched"],
                 res["function_signatures_checked"], res["constants_checked"],
                 res["string_literals_checked"]))

    print("p15 agent-45 U03 probe OK: functions=%d constants=%d rules_in_traces=%d traces=%d"
          % (len(FUNCTIONS), len(CONSTANTS),
             len(artifact["data_crosschecks"]["main_game_rule"]["DrinkTransformRules"]),
             len(artifact["reference_traces"])))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        print("ERROR: %s" % exc, file=sys.stderr)
        sys.exit(1)

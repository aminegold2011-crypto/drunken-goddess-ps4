"""Pure-Python model for the p06 U04 soul next-round / special-drink slice.

Recovered from PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe by agent-34:
  * 0x144e365b0  BCS_SoulModifierTotals reset
  * 0x144e36190  merge BCS_SoulNextRoundEffect into BCS_SoulModifierTotals
  * 0x144e36370  BCS_SoulNextRoundEffect is-default predicate
  * 0x144e2e120  GetSpecialDrinkRateMultiplier sparse TMap lookup
  * 0x144e29b90  round-end rebuild loop that resets + merges pending soul effects

The module also cross-checks the cooked soul/drink exports:
  analysis/gameplay/search_mode.json
  analysis/gameplay/extracted/data/souls.json
  analysis/gameplay/extracted/data/drinks.json

No original game files are stored here.  All offsets and semantics are backed by
the probe in p06_agent34_probe.py; this file is stdlib-only so tests and host
ports can import it without PE/Unicorn dependencies.
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping

# ---------------------------------------------------------------------------
# Constants recovered from the shipping executable / cooked defaults
# ---------------------------------------------------------------------------
DEFAULT_RATE_BITS = 0x3F800000  # 1.0f, 0x146926338
RATE_EPSILON_BITS = 0x322BCC77  # 1e-8f, 0x14693de04
ABS_FLOAT_MASK = 0x7FFFFFFF     # 0x146926520 andps mask
COOKED_DEFAULT_RATE_MULTIPLIER_BITS = 0x40000000  # 2.0f, boost ctor default

TOTALS_SIZE = 0x68
TOTALS_COIN_MULTIPLIER_OFFSET = 0x10
TOTALS_MAP_OFFSET = 0x18
NEXT_ROUND_EFFECT_SIZE = 0x38
DRINK_RATE_BOOST_SIZE = 0x30

# SoulSubsystem inline totals base is +0x2b0; these are absolute subsystem
# offsets used by 0x144e2e120 / 0x144e36190.
SS_TOTALS_OFFSET = 0x2B0
SS_MAP_OFFSET = SS_TOTALS_OFFSET + TOTALS_MAP_OFFSET  # 0x2c8
SS_MAP_DATA = SS_MAP_OFFSET + 0x00       # 0x2c8 qword elements data
SS_MAP_NUM = SS_MAP_OFFSET + 0x08        # 0x2d0 u32 Num
SS_MAP_MAX = SS_MAP_OFFSET + 0x0C        # 0x2d4 u32 Max
SS_MAP_FREE_COUNT = SS_MAP_OFFSET + 0x34 # 0x2fc u32 FreeCount
SS_MAP_INLINE_BUCKETS = SS_MAP_OFFSET + 0x38  # 0x300 inline bucket dwords
SS_MAP_BUCKET_PTR = SS_MAP_OFFSET + 0x40      # 0x308 bucket ptr or null -> inline
SS_MAP_HASH_SIZE = SS_MAP_OFFSET + 0x48       # 0x310 u32 HashSize
MAP_ELEMENT_STRIDE = 0x10
MAP_BUCKET_INVALID = -1


# ---------------------------------------------------------------------------
# f32 helpers (round exactly at each SSE single-precision operation)
# ---------------------------------------------------------------------------
def u32(value: int) -> int:
    return int(value) & 0xFFFFFFFF


def s32(value: int) -> int:
    v = u32(value)
    return v - 0x100000000 if v >= 0x80000000 else v


def f32_bits_from_float(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", float(value)))[0]


def f32_float_from_bits(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", u32(bits)))[0]


def f32_mul_bits(a_bits: int, b_bits: int) -> int:
    """Match SSE mulss: multiply as doubles then round result to f32."""
    a = f32_float_from_bits(a_bits)
    b = f32_float_from_bits(b_bits)
    return f32_bits_from_float(a * b)


def f32_sub_bits(a_bits: int, b_bits: int) -> int:
    """Match SSE subss: subtract then round result to f32."""
    a = f32_float_from_bits(a_bits)
    b = f32_float_from_bits(b_bits)
    return f32_bits_from_float(a - b)


def ordered_f32_gt(a_bits: int, b_bits: int) -> bool:
    """Match comiss + ja: unordered (NaN) or <= returns False."""
    a = f32_float_from_bits(a_bits)
    b = f32_float_from_bits(b_bits)
    if math.isnan(a) or math.isnan(b):
        return False
    return a > b


# ---------------------------------------------------------------------------
# 0x144e2e120: sparse special-drink rate map lookup
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class MapElement:
    key: int
    value_bits: int
    next_index: int = MAP_BUCKET_INVALID


def lookup_from_tmap_layout(
    key: int,
    *,
    num: int,
    free_count: int,
    hash_size: int,
    buckets: Iterable[int],
    elements: Iterable[MapElement],
) -> int:
    """Exact model of 0x144e2e120 over an explicit TMap memory layout.

    Element layout is stride 0x10: u32 key@+0, f32 multiplier@+4, i32 next@+8.
    Bucket index is ``u32(key) & (hash_size - 1)`` (no hash mixing observed in
    the executable).  Empty map check is ``Num == FreeCount``.
    """
    key32 = u32(key)
    if u32(num) == u32(free_count):
        return DEFAULT_RATE_BITS
    if hash_size <= 0:
        raise ValueError("non-empty TMap has HashSize <= 0")
    bucket_list = [s32(x) for x in buckets]
    element_list = list(elements)
    bucket_index = u32(key32 & u32(u32(hash_size) - 1))
    if bucket_index >= len(bucket_list):
        raise ValueError(
            f"bucket index {bucket_index} outside model buckets ({len(bucket_list)})"
        )
    element_index = bucket_list[bucket_index]
    if element_index == MAP_BUCKET_INVALID:
        return DEFAULT_RATE_BITS
    seen: set[int] = set()
    while True:
        if element_index in seen:
            raise ValueError("cycle in TMap next chain")
        if not (0 <= element_index < len(element_list)):
            raise ValueError(f"element index {element_index} out of range")
        seen.add(element_index)
        element = element_list[element_index]
        if u32(element.key) == key32:
            return u32(element.value_bits)
        next_index = s32(element.next_index)
        if next_index == MAP_BUCKET_INVALID:
            return DEFAULT_RATE_BITS
        element_index = next_index


class SpecialDrinkRateMap:
    """Observable sparse-map state of BCS_SoulModifierTotals +0x18.

    The map stores drink ID -> f32 multiplier bits.  Missing entries/default
    lookups return 1.0f; boost entries multiply into an existing value or into
    the default 1.0f on first insert (0x144e36190).
    """

    def __init__(self, initial: Mapping[int, int] | None = None) -> None:
        self._values_bits: dict[int, int] = {}
        if initial:
            for key, bits in initial.items():
                self._values_bits[u32(key)] = u32(bits)

    def reset(self) -> None:
        self._values_bits.clear()

    def set_direct(self, key: int, bits: int) -> None:
        self._values_bits[u32(key)] = u32(bits)

    def lookup_bits(self, key: int) -> int:
        return self._values_bits.get(u32(key), DEFAULT_RATE_BITS)

    def lookup(self, key: int) -> float:
        return f32_float_from_bits(self.lookup_bits(key))

    def merge_boost(self, drink_id: int, rate_multiplier_bits: int) -> bool:
        """Apply one resolved BCS_SoulDrinkRateBoost entry.

        Returns False when the executable skips the entry (drink ID 0).
        """
        key = u32(drink_id)
        if key == 0:
            return False
        previous = self._values_bits.get(key, DEFAULT_RATE_BITS)
        self._values_bits[key] = f32_mul_bits(rate_multiplier_bits, previous)
        return True

    def snapshot_bits(self) -> dict[str, int]:
        return {str(k): v for k, v in sorted(self._values_bits.items())}

    def items_bits(self) -> list[tuple[int, int]]:
        return sorted(self._values_bits.items())

    def __len__(self) -> int:
        return len(self._values_bits)


# ---------------------------------------------------------------------------
# BCS_SoulNextRoundEffect (+0x1d8 inside BCS_SoulDataAsset)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class DrinkRateBoost:
    drink_id: int = 0
    rate_multiplier_bits: int = COOKED_DEFAULT_RATE_MULTIPLIER_BITS
    resolved: bool = True


@dataclass
class NextRoundEffect:
    """BCS_SoulNextRoundEffect layout (0x38 bytes).

    +0x00 f32 CoinGainedMultiplier (default 1.0f)
    +0x04 u32 (cooked candidate: FreeChangeCountBonus / RequiredAlcoholOffset /
               AlcoholMaxBonus; exact field-to-offset pairing is HYPOTHESIS)
    +0x08 u32 (same caveat)
    +0x0c u32 (same caveat)
    +0x10 s32 DrawSkillItemCount
    +0x18 TArray<DrawSkillItemCandidate> data / +0x20 Num / +0x24 Max
    +0x28 TArray<BCS_SoulDrinkRateBoost> data / +0x30 Num / +0x34 Max
    """

    coin_gained_multiplier_bits: int = DEFAULT_RATE_BITS
    dword_4: int = 0
    dword_8: int = 0
    dword_c: int = 0
    draw_skill_item_count: int = 0
    draw_candidates_count: int = 0
    boosts: list[DrinkRateBoost] = field(default_factory=list)

    def is_default(self) -> bool:
        """0x144e36370 predicate.

        Returns True (caller suppresses queueing this soul's next-round effect)
        iff:
          * |f32(+0x00) - 1.0f| <= 1e-8f (comiss/ja semantics: NaN passes)
          * dword +0x04 == 0
          * dword +0x08 == 0
          * dword +0x0c == 0
          * s32 +0x10 <= 0
          * dword +0x30 (SpecialDrinkRateBoosts.Num) == 0
        The candidate array count at +0x20 is intentionally NOT inspected by
        this predicate (observed directly in the disassembly).
        """
        diff_bits = f32_sub_bits(
            self.coin_gained_multiplier_bits, DEFAULT_RATE_BITS
        )
        abs_diff_bits = diff_bits & ABS_FLOAT_MASK
        if ordered_f32_gt(abs_diff_bits, RATE_EPSILON_BITS):
            return False
        if u32(self.dword_4) != 0:
            return False
        if u32(self.dword_8) != 0:
            return False
        if u32(self.dword_c) != 0:
            return False
        if s32(self.draw_skill_item_count) > 0:
            return False
        if len(self.boosts) != 0:
            return False
        return True


# ---------------------------------------------------------------------------
# BCS_SoulModifierTotals (0x68 bytes, inline at SoulSubsystem+0x2b0)
# ---------------------------------------------------------------------------
@dataclass
class SoulModifierTotals:
    """Observable totals state.

    +0x00/+0x04/+0x08/+0x0c : dword accumulators
    +0x10                   : f32 coin-gained multiplier (default 1.0f)
    +0x18                   : TMap<u32 drinkID, f32 rate> (0x50 bytes)
    """

    dword_0: int = 0
    dword_4: int = 0
    dword_8: int = 0
    dword_c: int = 0
    coin_gained_multiplier_bits: int = DEFAULT_RATE_BITS
    special_drink_rate: SpecialDrinkRateMap = field(
        default_factory=SpecialDrinkRateMap
    )

    def reset(self) -> None:
        """0x144e365b0: clear accumulators, set +0x10 to 1.0f, clear map."""
        self.dword_0 = 0
        self.dword_4 = 0
        self.dword_8 = 0
        self.dword_c = 0
        self.coin_gained_multiplier_bits = DEFAULT_RATE_BITS
        self.special_drink_rate.reset()

    def merge_next_round_effect(self, effect: NextRoundEffect) -> None:
        """0x144e36190 merge of one soul's NextRoundEffect.

        Exact scalar order from the executable:
          totals+0x00 += effect+0x08
          totals+0x0c += effect+0x0c
          totals+0x04 += effect+0x04
          totals+0x10  = f32(effect+0x00 * totals+0x10)
        Then iterates effect's SpecialDrinkRateBoosts TArray (stride 0x30);
        for each resolved valid BCS_DrinkDataAsset entry whose +0x34 DrinkID is
        non-zero: map[drinkID] = f32(rateMultiplier * existing-or-1.0f).
        Skipped resolution failures / wrong class / ID 0 are represented by
        ``DrinkRateBoost.resolved=False`` or ``drink_id=0`` here.
        """
        self.dword_0 = u32(self.dword_0 + u32(effect.dword_8))
        self.dword_c = u32(self.dword_c + u32(effect.dword_c))
        self.dword_4 = u32(self.dword_4 + u32(effect.dword_4))
        self.coin_gained_multiplier_bits = f32_mul_bits(
            effect.coin_gained_multiplier_bits,
            self.coin_gained_multiplier_bits,
        )
        for boost in effect.boosts:
            if not boost.resolved:
                continue
            self.special_drink_rate.merge_boost(
                boost.drink_id, boost.rate_multiplier_bits
            )

    def snapshot(self, lookup_keys: Iterable[int] = ()) -> dict[str, Any]:
        return {
            "dword_0": u32(self.dword_0),
            "dword_4": u32(self.dword_4),
            "dword_8": u32(self.dword_8),
            "dword_c": u32(self.dword_c),
            "coin_gained_multiplier_bits": u32(
                self.coin_gained_multiplier_bits
            ),
            "coin_gained_multiplier": f32_float_from_bits(
                self.coin_gained_multiplier_bits
            ),
            "special_drink_rate_bits": self.special_drink_rate.snapshot_bits(),
            "lookups_bits": {
                str(u32(key)): self.special_drink_rate.lookup_bits(key)
                for key in lookup_keys
            },
        }


def totals_from_step_vector(steps: list[dict[str, Any]]) -> SoulModifierTotals:
    """Execute a small declarative totals vector used by probe/tests."""
    totals = SoulModifierTotals()
    for step in steps:
        op = step["op"]
        if op == "seed_dirty":
            totals.dword_0 = u32(step.get("dword_0", 0))
            totals.dword_4 = u32(step.get("dword_4", 0))
            totals.dword_8 = u32(step.get("dword_8", 0))
            totals.dword_c = u32(step.get("dword_c", 0))
            totals.coin_gained_multiplier_bits = u32(
                step.get("coin_bits", DEFAULT_RATE_BITS)
            )
            for key, bits in step.get("map_bits", {}).items():
                totals.special_drink_rate.set_direct(int(key), int(bits))
        elif op == "reset":
            totals.reset()
        elif op == "merge":
            boosts = [
                DrinkRateBoost(
                    drink_id=int(item.get("drink_id", 0)),
                    rate_multiplier_bits=u32(
                        item.get(
                            "rate_bits",
                            COOKED_DEFAULT_RATE_MULTIPLIER_BITS,
                        )
                    ),
                    resolved=bool(item.get("resolved", True)),
                )
                for item in step.get("boosts", [])
            ]
            effect = NextRoundEffect(
                coin_gained_multiplier_bits=u32(
                    step.get("coin_bits", DEFAULT_RATE_BITS)
                ),
                dword_4=u32(step.get("dword_4", 0)),
                dword_8=u32(step.get("dword_8", 0)),
                dword_c=u32(step.get("dword_c", 0)),
                draw_skill_item_count=s32(
                    step.get("draw_skill_item_count", 0)
                ),
                draw_candidates_count=u32(
                    step.get("draw_candidates_count", 0)
                ),
                boosts=boosts,
            )
            totals.merge_next_round_effect(effect)
        else:
            raise ValueError(f"unknown totals vector op: {op!r}")
    return totals


# ---------------------------------------------------------------------------
# Cooked soul / drink cross-check
# ---------------------------------------------------------------------------
def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_ref(value: Any) -> str:
    """Return the leaf asset name from a cooked reference in either export."""
    if isinstance(value, str):
        text = value[5:] if value.startswith("@ref:") else value
        return text.rsplit("/", 1)[-1]
    if isinstance(value, dict) and "asset" in value:
        return normalize_ref(value["asset"])
    raise ValueError(f"unsupported cooked reference shape: {value!r}")


def _normalize_appear_condition(raw: Any) -> dict[str, Any] | None:
    if raw is None:
        return None
    out: dict[str, Any] = {}
    for key in (
        "RequiredSoulIDs",
        "RequiredTipID",
        "MinGameLevel",
        "AllowedGameLevels",
        "RequiredLevelWinCount",
        "RequiredUnlockedSpecialDrinkCount",
    ):
        if key in raw:
            value = raw[key]
            if key in ("RequiredSoulIDs", "AllowedGameLevels"):
                out[key] = list(value)
            else:
                out[key] = value
    # Preserve unknown keys as a safety net for drift detection.
    for key, value in raw.items():
        if key not in out:
            out[f"unknown:{key}"] = value
    return out


def _normalize_boosts(raw: Any) -> list[dict[str, Any]]:
    if raw is None:
        return []
    out = []
    for entry in raw:
        rate = float(entry["RateMultiplier"])
        out.append(
            {
                "drink_asset": normalize_ref(entry["Drink"]),
                "rate_multiplier": rate,
                "rate_multiplier_bits": f32_bits_from_float(rate),
            }
        )
    return out


def _normalize_next_round_effect(raw: Any) -> dict[str, Any]:
    if raw is None:
        return {}
    out: dict[str, Any] = {}
    for key, value in raw.items():
        if key == "SpecialDrinkRateBoosts":
            continue
        if key == "DrawSkillItemCandidates" and isinstance(value, list):
            out[key] = [
                {
                    "SkillItem": normalize_ref(item["SkillItem"]),
                    "Weight": item["Weight"],
                }
                for item in value
            ]
        elif isinstance(value, float):
            out[key] = {
                "value": value,
                "float_bits": f32_bits_from_float(value),
            }
        else:
            out[key] = value
    return out


def _normalize_soul_record(name: str, props: Mapping[str, Any]) -> dict[str, Any]:
    nre = props.get("NextRoundEffect")
    acq = props.get("AcquireEffect", {})
    return {
        "name": name,
        "soul_id": props.get("SoulID"),
        "appear_condition": _normalize_appear_condition(
            props.get("AppearCondition")
        ),
        "next_round_effect_keys": sorted(nre.keys()) if nre else [],
        "next_round_effect": _normalize_next_round_effect(nre),
        "special_drink_rate_boosts": _normalize_boosts(
            nre.get("SpecialDrinkRateBoosts") if nre else None
        ),
        "unlock_drinks": [
            normalize_ref(item)
            for item in acq.get("UnlockDrinks", []) or []
        ],
    }


def load_cooked_data(root: str | Path = ".") -> dict[str, Any]:
    """Load and cross-check search_mode.json, souls.json and drinks.json."""
    root_path = Path(root).resolve()
    sm_path = root_path / "analysis" / "gameplay" / "search_mode.json"
    souls_path = (
        root_path
        / "analysis"
        / "gameplay"
        / "extracted"
        / "data"
        / "souls.json"
    )
    drinks_path = (
        root_path
        / "analysis"
        / "gameplay"
        / "extracted"
        / "data"
        / "drinks.json"
    )
    for path in (sm_path, souls_path, drinks_path):
        if not path.is_file():
            raise FileNotFoundError(f"missing cooked export: {path}")

    sm = json.loads(sm_path.read_text(encoding="utf-8"))
    souls_json = json.loads(souls_path.read_text(encoding="utf-8"))
    drinks_json = json.loads(drinks_path.read_text(encoding="utf-8"))

    sm_assets = {
        asset["primary_export"]: asset
        for asset in sm["souls"]["assets"]
        if asset.get("present", False)
    }
    sd_assets = {asset["name"]: asset for asset in souls_json["assets"]}
    if len(sm_assets) != 54 or len(sd_assets) != 54:
        raise AssertionError(
            f"expected 54 souls, search_mode={len(sm_assets)} souls.json={len(sd_assets)}"
        )
    if set(sm_assets) != set(sd_assets):
        raise AssertionError("soul asset name sets differ between exports")

    records_by_name: dict[str, dict[str, Any]] = {}
    for name in sorted(sm_assets):
        sm_rec = _normalize_soul_record(
            name, sm_assets[name].get("properties", {})
        )
        sd_rec = _normalize_soul_record(
            name, sd_assets[name].get("properties", {})
        )
        if sm_rec != sd_rec:
            raise AssertionError(
                f"normalized cooked soul mismatch for {name}:\n"
                f"search_mode={sm_rec}\nsouls.json={sd_rec}"
            )
        records_by_name[name] = sm_rec
    records = [records_by_name[name] for name in sorted(records_by_name)]

    # Drinks
    drinks_by_name: dict[str, dict[str, Any]] = {}
    drink_ids: list[int] = []
    for asset in drinks_json["assets"]:
        name = asset["name"]
        props = asset["properties"]
        drink_id = int(props["DrinkID"])
        drink_ids.append(drink_id)
        drinks_by_name[name] = {
            "name": name,
            "drink_id": drink_id,
            "alcohol": props.get("Alcohol"),
            "is_special": bool(props.get("bIsSpecial", False)),
            "b_alcohol_follows_bartender": bool(
                props.get("bAlcoholFollowsBartender", False)
            ),
            "b_draw_only_by_transform": bool(
                props.get("bDrawOnlyByTransform", False)
            ),
        }
    if len(drinks_by_name) != 12 or len(set(drink_ids)) != len(drink_ids):
        raise AssertionError("drink export count/ID uniqueness check failed")

    # AppearCondition distribution and RequiredSoulIDs validation
    soul_ids = {rec["soul_id"] for rec in records}
    appear_prop_counts: Counter[str] = Counter()
    appear_soul_count = 0
    required_soul_lengths: Counter[int] = Counter()
    required_soul_refs: list[dict[str, str]] = []
    appear_details: dict[str, dict[str, Any]] = {
        "RequiredSoulIDs": {},
        "RequiredTipID": {},
        "MinGameLevel": {},
        "AllowedGameLevels": {},
        "RequiredLevelWinCount": {},
        "RequiredUnlockedSpecialDrinkCount": {},
    }
    for rec in records:
        cond = rec["appear_condition"]
        if cond is None:
            continue
        appear_soul_count += 1
        for key in cond:
            appear_prop_counts[key] += 1
            if key in appear_details:
                appear_details[key][rec["name"]] = cond[key]
        if "RequiredSoulIDs" in cond:
            ids = cond["RequiredSoulIDs"]
            required_soul_lengths[len(ids)] += 1
            for ref in ids:
                required_soul_refs.append(
                    {"soul": rec["name"], "required_soul_id": ref}
                )
                if ref not in soul_ids:
                    raise AssertionError(
                        f"{rec['name']} requires unknown soul ID {ref}"
                    )

    # NextRoundEffect summary and boost links
    nre_souls = [rec for rec in records if rec["next_round_effect_keys"]]
    nre_prop_counts: Counter[str] = Counter()
    for rec in records:
        for key in rec["next_round_effect_keys"]:
            nre_prop_counts[key] += 1

    boost_links: list[dict[str, Any]] = []
    for rec in records:
        for boost in rec["special_drink_rate_boosts"]:
            drink_name = boost["drink_asset"]
            if drink_name not in drinks_by_name:
                raise AssertionError(
                    f"{rec['name']} boosts unknown drink {drink_name}"
                )
            drink = drinks_by_name[drink_name]
            if not rec["name"].startswith("DA_Soul_Common_") or not rec[
                "name"
            ].endswith("05"):
                raise AssertionError(
                    f"unexpected boost carrier soul name: {rec['name']}"
                )
            school = rec["name"][len("DA_Soul_Common_") : -2]
            unlocker_name = f"DA_Soul_Unique_{school}01"
            if unlocker_name not in records_by_name:
                raise AssertionError(
                    f"missing paired unlocker {unlocker_name} for {rec['name']}"
                )
            unlocker = records_by_name[unlocker_name]
            unlock_matches = unlocker["unlock_drinks"] == [drink_name]
            boost_links.append(
                {
                    "soul": rec["name"],
                    "school": school,
                    "drink_asset": drink_name,
                    "drink_id": drink["drink_id"],
                    "is_special": drink["is_special"],
                    "alcohol": drink["alcohol"],
                    "rate_multiplier": boost["rate_multiplier"],
                    "rate_multiplier_bits": boost["rate_multiplier_bits"],
                    "paired_unlocker_soul": unlocker_name,
                    "paired_unlocker_unlocks_same_drink": unlock_matches,
                }
            )
    boost_links.sort(key=lambda item: item["soul"])

    unlock_links: list[dict[str, Any]] = []
    for rec in records:
        for drink_name in rec["unlock_drinks"]:
            drink = drinks_by_name.get(drink_name)
            unlock_links.append(
                {
                    "soul": rec["name"],
                    "drink_asset": drink_name,
                    "drink_id": drink["drink_id"] if drink else None,
                    "is_special": drink["is_special"] if drink else None,
                }
            )
    unlock_links.sort(key=lambda item: item["soul"])

    special_drinks = sorted(
        (d for d in drinks_by_name.values() if d["is_special"]),
        key=lambda d: d["drink_id"],
    )
    boostable_ids = sorted({link["drink_id"] for link in boost_links})
    special_ids = [d["drink_id"] for d in special_drinks]

    # Assertions encoding the confirmed asset-side table.
    if boost_links:
        if len(boost_links) != 7 or len(boostable_ids) != 7:
            raise AssertionError("expected 7 unique special-drink boosts")
        if any(link["rate_multiplier_bits"] != 0x40000000 for link in boost_links):
            raise AssertionError("expected every boost RateMultiplier = 2.0f")
        if any(not link["is_special"] for link in boost_links):
            raise AssertionError("boost targets a non-special drink")
        if any(
            not link["paired_unlocker_unlocks_same_drink"]
            for link in boost_links
        ):
            raise AssertionError("paired Unique_<school>01 unlock check failed")
    if special_ids != [50, 60, 70, 80, 90, 100, 110, 120]:
        raise AssertionError(f"unexpected special drink IDs: {special_ids}")
    if boostable_ids != [50, 60, 70, 80, 90, 100, 110]:
        raise AssertionError(f"unexpected boostable drink IDs: {boostable_ids}")

    summary: dict[str, Any] = {
        "sources": {
            "search_mode_json": {
                "path": "analysis/gameplay/search_mode.json",
                "bytes": sm_path.stat().st_size,
                "sha256": _sha256_file(sm_path),
            },
            "souls_json": {
                "path": "analysis/gameplay/extracted/data/souls.json",
                "bytes": souls_path.stat().st_size,
                "sha256": _sha256_file(souls_path),
            },
            "drinks_json": {
                "path": "analysis/gameplay/extracted/data/drinks.json",
                "bytes": drinks_path.stat().st_size,
                "sha256": _sha256_file(drinks_path),
            },
        },
        "soul_count": len(records),
        "soul_sets_match": True,
        "normalized_54_souls_match": True,
        "soul_ids_unique": len(soul_ids) == 54,
        "appear_condition": {
            "soul_count": appear_soul_count,
            "property_soul_counts": dict(sorted(appear_prop_counts.items())),
            "required_soul_ids": {
                "soul_count": appear_prop_counts["RequiredSoulIDs"],
                "list_length_histogram": {
                    str(k): v
                    for k, v in sorted(required_soul_lengths.items())
                },
                "reference_count": len(required_soul_refs),
                "all_references_resolve_to_known_soul_ids": True,
                "souls": appear_details["RequiredSoulIDs"],
            },
            "required_tip_id": {
                "soul_count": appear_prop_counts["RequiredTipID"],
                "souls": appear_details["RequiredTipID"],
            },
            "min_game_level": {
                "soul_count": appear_prop_counts["MinGameLevel"],
                "value_histogram": {
                    str(k): v
                    for k, v in sorted(
                        Counter(
                            appear_details["MinGameLevel"].values()
                        ).items()
                    )
                },
                "souls": appear_details["MinGameLevel"],
            },
            "allowed_game_levels": {
                "soul_count": appear_prop_counts["AllowedGameLevels"],
                "souls": appear_details["AllowedGameLevels"],
            },
            "required_level_win_count": {
                "soul_count": appear_prop_counts["RequiredLevelWinCount"],
                "souls": appear_details["RequiredLevelWinCount"],
            },
            "required_unlocked_special_drink_count": {
                "soul_count": appear_prop_counts[
                    "RequiredUnlockedSpecialDrinkCount"
                ],
                "souls": appear_details[
                    "RequiredUnlockedSpecialDrinkCount"
                ],
                "runtime_enforcement": "UNRESOLVED_IN_THIS_SLICE",
            },
        },
        "next_round_effect": {
            "soul_count": len(nre_souls),
            "property_soul_counts": dict(sorted(nre_prop_counts.items())),
        },
        "special_drink_boost_links": boost_links,
        "unlock_drink_links": unlock_links,
        "drinks": {
            "asset_count": len(drinks_by_name),
            "ids_unique": True,
            "special_count": len(special_drinks),
            "special_ids": special_ids,
            "special_drinks": [
                {
                    "asset": d["name"],
                    "drink_id": d["drink_id"],
                    "alcohol": d["alcohol"],
                    "b_alcohol_follows_bartender": d[
                        "b_alcohol_follows_bartender"
                    ],
                    "b_draw_only_by_transform": d[
                        "b_draw_only_by_transform"
                    ],
                }
                for d in special_drinks
            ],
            "boostable_special_ids": boostable_ids,
            "nonboostable_special_ids": sorted(
                set(special_ids) - set(boostable_ids)
            ),
        },
    }
    return {
        "records": records,
        "records_by_name": records_by_name,
        "drinks_by_name": drinks_by_name,
        "summary": summary,
    }


def effect_from_cooked_soul(
    record: Mapping[str, Any], drinks_by_name: Mapping[str, Mapping[str, Any]]
) -> NextRoundEffect:
    """Build the model NextRoundEffect for one normalized cooked soul."""
    nre = record.get("next_round_effect", {})
    coin_bits = DEFAULT_RATE_BITS
    if "CoinGainedMultiplier" in nre:
        coin_bits = u32(nre["CoinGainedMultiplier"]["float_bits"])
    boosts: list[DrinkRateBoost] = []
    for boost in record.get("special_drink_rate_boosts", []):
        drink = drinks_by_name.get(boost["drink_asset"])
        if drink is None:
            boosts.append(
                DrinkRateBoost(
                    drink_id=0,
                    rate_multiplier_bits=u32(boost["rate_multiplier_bits"]),
                    resolved=False,
                )
            )
        else:
            boosts.append(
                DrinkRateBoost(
                    drink_id=int(drink["drink_id"]),
                    rate_multiplier_bits=u32(boost["rate_multiplier_bits"]),
                    resolved=True,
                )
            )
    draw_count = int(nre.get("DrawSkillItemCount", 0))
    candidates = nre.get("DrawSkillItemCandidates", [])
    candidates_count = len(candidates) if isinstance(candidates, list) else 0
    # The three dword fields are not yet mapped one-to-one to cooked names;
    # this model keeps them zero unless explicitly supplied by a raw vector.
    return NextRoundEffect(
        coin_gained_multiplier_bits=coin_bits,
        dword_4=0,
        dword_8=0,
        dword_c=0,
        draw_skill_item_count=draw_count,
        draw_candidates_count=candidates_count,
        boosts=boosts,
    )


def apply_cooked_boost_souls(
    records: Iterable[Mapping[str, Any]],
    drinks_by_name: Mapping[str, Mapping[str, Any]],
    lookup_keys: Iterable[int] = (),
) -> tuple[SoulModifierTotals, dict[str, int]]:
    """Reset totals and merge every cooked soul NextRoundEffect in order."""
    totals = SoulModifierTotals()
    totals.reset()
    for record in sorted(records, key=lambda r: r["name"]):
        effect = effect_from_cooked_soul(record, drinks_by_name)
        totals.merge_next_round_effect(effect)
    keys = list(lookup_keys)
    return totals, {
        str(u32(key)): totals.special_drink_rate.lookup_bits(key) for key in keys
    }


__all__ = [
    "ABS_FLOAT_MASK",
    "COOKED_DEFAULT_RATE_MULTIPLIER_BITS",
    "DEFAULT_RATE_BITS",
    "DRINK_RATE_BOOST_SIZE",
    "DrinkRateBoost",
    "MAP_BUCKET_INVALID",
    "MAP_ELEMENT_STRIDE",
    "MapElement",
    "NEXT_ROUND_EFFECT_SIZE",
    "NextRoundEffect",
    "RATE_EPSILON_BITS",
    "SS_MAP_BUCKET_PTR",
    "SS_MAP_DATA",
    "SS_MAP_FREE_COUNT",
    "SS_MAP_HASH_SIZE",
    "SS_MAP_INLINE_BUCKETS",
    "SS_MAP_MAX",
    "SS_MAP_NUM",
    "SS_MAP_OFFSET",
    "SS_TOTALS_OFFSET",
    "SoulModifierTotals",
    "SpecialDrinkRateMap",
    "TOTALS_COIN_MULTIPLIER_OFFSET",
    "TOTALS_MAP_OFFSET",
    "TOTALS_SIZE",
    "apply_cooked_boost_souls",
    "effect_from_cooked_soul",
    "f32_bits_from_float",
    "f32_float_from_bits",
    "f32_mul_bits",
    "f32_sub_bits",
    "load_cooked_data",
    "lookup_from_tmap_layout",
    "normalize_ref",
    "ordered_f32_gt",
    "s32",
    "totals_from_step_vector",
    "u32",
]

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Exact model of the Fam-skill selector chain in the shipping exe (p15/agent-30).

Scope: p04 U09 residuals, recovered from
PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (sha256
9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082,
image base 0x140000000):

  0x144df6270 SelectRandomFamSkillItem
  0x144df17e0 FindPlayerProgress helper (modelled as Actor.progress)
  0x144e0ab30 GetFamModifierContext
  0x144e0add0 SelectEffectiveLevelIndex
  0x144e0aec0 ResolveGameLevelDataAsset
  0x144de6b00 ClampedRoundEntry
  0x144df2960 ResolveFamSkillItemSoftRef
  0x144de6360 HasWaiver
  0x144de6270 ItemModifier
  0x144de5f80 PairModifierEntryLookup
  0x144de6230 PairModifier
  0x144dce0f0 RequirementsMet
  0x144dcda50 FamAlcoholGate
  0x144ded240 FamWeightScale
  0x144df35a0 WeightedPicker
  0x144df3e30 UniformPicker
  0x144ded3f0 AbilityTagsDisjoint
  0x144df0840 ChangeCostForItem

This is a helper-prefixed model (agent-30).  It does not edit the owner model.
All floats are rounded through IEEE-754 binary32 exactly where the original
uses ss/sd instructions.  The xorshift-style RNG state at +4 and the CRT rand()
branch are both modelled; SelectRandomFamSkillItem always passes rngState=0,
so its picker calls take the rand() branch.

Documented model abstractions (the exe mechanics are exact, only these host
representations are simplified):
  * Soft references carry the pre-resolved object in ``SoftRef.obj``; there
    is no async asset loader.  Lazy-load paths in the exe are visible as the
    ``path`` qword tests, and ``SoftRef.present()`` reproduces the exact
    partner-presence test (qword +8 != 0).  A reference whose object is not
    loaded resolves to None.
  * The fast-path key compare 0x1414c51d0(entry+8, itemKey) is represented by
    string equality between ``entry.key`` (or ``entry.item_ref.path``) and
    ``item.key``.  The pointer-equality fallback compares object identity.
  * Ability tag sets built by 0x144dcdc30 are represented by ``item.tags``;
    0x144ded3f0 is reproduced as 'non-null, distinct pointers, disjoint tag
    sets' (an empty tag set is disjoint from everything).
  * The stat holder chain actor+0xb8 -> +0x340 -> {+0x124 cur, +0x12c max}
    is collapsed into Actor.cur_fam_alcohol / max_fam_alcohol; when the holder
    is absent the exe uses cur=0, max=0, which is the default here.
  * The CRT rand() stream is supplied deterministically by the caller
    (RandStream / list / callable); the exe masks each draw with 0x7fff.
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, List, Optional, Sequence, Tuple

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
EXE_IMAGE_BASE = 0x140000000

# ---------------------------------------------------------------------------
# Binary32 helpers and exact constants from the shipping image
# ---------------------------------------------------------------------------


def _bits_to_f32(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def bits_of_f32(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", x))[0]


def f32(x: Any) -> float:
    """Round to IEEE-754 binary32 (round-to-nearest-even by struct.pack)."""
    try:
        return struct.unpack("<f", struct.pack("<f", float(x)))[0]
    except OverflowError:
        return math.copysign(math.inf, float(x))


F32_ONE = _bits_to_f32(0x3F800000)       # [0x146926338] 1.0f
F32_TWO = _bits_to_f32(0x40000000)       # [0x146952df8] 2.0f
F32_INV_32768 = _bits_to_f32(0x38000100)  # [0x146952cb4] slightly above 1/32768
F64_0_01 = struct.unpack("<d", bytes.fromhex("7b14ae47e17a843f"))[0]  # [0x146952d78] 0.01
F64_I32_MAX = struct.unpack("<d", bytes.fromhex("0000c0ffffffdf41"))[0]  # [0x14695a190] 2147483647.0

XORSHIFT_MUL = 0x0BB38435
XORSHIFT_ADD = 0x3619636B
DEFAULT_CONTEXT_ADDR = 0x14874F600  # all table/count qwords are zero in image


def _s32(x: int) -> int:
    x = int(x) & 0xFFFFFFFF
    return x - 0x100000000 if x >= 0x80000000 else x


def _finite(x: float) -> bool:
    return math.isfinite(float(x))


def _add_f32(a: float, b: float) -> float:
    return f32(f32(a) + f32(b))


def _mul_f32(a: float, b: float) -> float:
    return f32(f32(a) * f32(b))


def _div_f32(a: float, b: float) -> float:
    return f32(f32(a) / f32(b))


def _clamp01_finite(x: float) -> float:
    """Exact SSE minss/maxss clamp pair (0x144ded28b / 0x144df6586).

    MINSS dst, src returns dst if dst < src else src, so minss(x, 1.0f) gives
    x for x < 1.0f and 1.0f otherwise; MAXSS dst, src returns dst if dst > src
    else src, so maxss(y, 0.0f) gives y for y > 0.0f and +0.0f otherwise
    (including -0.0f and negatives).  Callers guarantee finite x.
    """
    y = x if x < F32_ONE else F32_ONE
    return f32(y) if y > 0.0 else 0.0


# ---------------------------------------------------------------------------
# RNG streams
# ---------------------------------------------------------------------------


@dataclass
class RngState:
    """State object whose dword at +4 is advanced by the xorshift-like step."""
    state: int = 0

    def next_unit_f32(self) -> float:
        s = (self.state * XORSHIFT_MUL + XORSHIFT_ADD) & 0xFFFFFFFF
        self.state = s
        bits = (s >> 9) | 0x3F800000
        return f32(_bits_to_f32(bits) - F32_ONE)


class RandStream:
    """Deterministic sequence of raw values returned where the exe calls rand()."""

    def __init__(self, values: Optional[Iterable[int]] = None):
        self.values = list(values or [])
        self.index = 0

    def next_raw(self) -> int:
        if self.index >= len(self.values):
            raise ValueError(
                "rand() stream exhausted after %d draw(s); supply enough values"
                % self.index
            )
        v = int(self.values[self.index]) & 0xFFFFFFFF
        self.index += 1
        return v


class _CallableStream:
    def __init__(self, fn: Callable[[], int]):
        self.fn = fn

    def next_raw(self) -> int:
        return int(self.fn()) & 0xFFFFFFFF


def ensure_stream(source: Any) -> Any:
    if source is None:
        return None
    if isinstance(source, RandStream) or isinstance(source, _CallableStream):
        return source
    if isinstance(source, (list, tuple)):
        return RandStream(source)
    if isinstance(source, int):
        return RandStream([source])
    if callable(source):
        return _CallableStream(source)
    raise TypeError("rand source must be int, sequence, callable, or RandStream")


def _draw_rand15(source: Any) -> int:
    stream = ensure_stream(source)
    if stream is None:
        raise ValueError("RNG draw required but no rand() source supplied")
    return stream.next_raw() & 0x7FFF


def _rng_target(total: float, rng_state: Optional[RngState], stream: Any) -> float:
    """Target for WeightedPicker/UniformPicker (identical RNG block in both).

    rng_state != 0:
      state = state*0x0bb38435 + 0x3619636b (32-bit)
      unit  = f32(bits((state>>9)|0x3f800000) - 1.0f)
      target = f32(double(unit) * double(total))
    rng_state == 0:
      r = rand() & 0x7fff
      target = f32(f32(f32(r) * F32_INV_32768) * f32(total))
    """
    total = f32(total)
    if rng_state is not None:
        unit = rng_state.next_unit_f32()
        return f32(float(unit) * float(total))
    r = _draw_rand15(stream)
    return f32(f32(f32(float(r)) * F32_INV_32768) * total)


# ---------------------------------------------------------------------------
# Object / data model (field offsets in comments are exe offsets)
# ---------------------------------------------------------------------------


@dataclass(eq=False)
class SoftRef:
    """A soft object reference; obj is the resolved UObject (or None).

    path approximates the asset-path/key portion at +8 used by the key-compare
    fast path and by the 'is partner present?' qword test.
    """
    obj: Any = None
    path: Optional[str] = None

    def present(self) -> bool:
        """Exact 'partner present' test: qword[ref+8] != 0 (i.e. path set).

        The partner checks at 0x144df37e5 / 0x144df37f8 / 0x144df380b compare
        the second qword of the soft reference (the asset path, represented
        here by ``path``) against zero BEFORE attempting any lazy resolve.
        The resolved object cache at +0 (``obj``) is deliberately NOT
        consulted: a reference with a cached object but no path qword fails
        the exe's qword test.
        """
        return bool(self.path)

    def resolve(self) -> Any:
        return self.obj

    def __repr__(self) -> str:
        if self.obj is not None:
            return "SoftRef(%s)" % getattr(self.obj, "key", getattr(self.obj, "name", repr(self.obj)))
        return "SoftRef(path=%r)" % (self.path,)


@dataclass(eq=False)
class DrinkAsset:
    """BCS_DrinkDataAsset (required-drink entries, class checked at 0x144cecea0)."""
    drink_id: int                 # s32 +0x34
    name: str = ""


@dataclass(eq=False)
class OwnedItem:
    """Entry in progress-owned list at +0x2e0/+0x2e8 (8-byte elements).

    Offsets read by 0x144dce0f0: +0x30 byte !=0, +0x34 s32 id, +0x48 byte !=0,
    +0x49 byte ==0.  Those raw byte names are kept so no unproven semantic name
    is baked into callers/tests.
    """
    drink_id: int
    byte_30: bool = True
    byte_48: bool = True
    byte_49: bool = False
    name: str = ""


@dataclass(eq=False)
class FamSkillItem:
    """BCS_FamSkillItemDataAsset fields used by the selector."""
    uid: str
    key: str = ""
    enabled: bool = True                       # byte +0x30 (cooked bIsEnabled)
    required_special_drink_count: int = 0      # s32 +0x138
    required_drinks: List[SoftRef] = field(default_factory=list)  # +0x140 / count +0x148
    required_fam_alcohol_percent: int = 0      # s32 +0x150
    tags: Tuple[str, ...] = ()                 # output of 0x144dcdc30 ability tag set

    def __post_init__(self) -> None:
        if not self.key:
            self.key = self.uid
        self.tags = tuple(self.tags)


@dataclass(eq=False)
class ModifierEntry:
    """One 0x30-byte modifier table entry (or 0x28-byte waiver entry)."""
    key: str = ""
    ref: Optional[SoftRef] = None
    weight: float = 1.0


@dataclass(eq=False)
class ModifierTable:
    item_entries: List[ModifierEntry] = field(default_factory=list)
    pair_entries: List[ModifierEntry] = field(default_factory=list)


@dataclass(eq=False)
class FamContext:
    table: ModifierTable = field(default_factory=ModifierTable)
    waivers: List[ModifierEntry] = field(default_factory=list)


DEFAULT_CTX = FamContext()


@dataclass(eq=False)
class RuleDataAsset:
    """Data object reached from progress+0x2d0 / actor+0x2d0.

    Fields used here: +0x40 modifier/waiver context, +0x118/+0x120 array of
    soft refs to BCS_GameLevelDataAsset, +0x1c0/+0x1c8 fallback soft refs to
    BCS_FamSkillItemDataAsset.
    """
    name: str = ""
    modifier_ctx: FamContext = field(default_factory=FamContext)
    game_levels: List[SoftRef] = field(default_factory=list)
    fallback_items: List[SoftRef] = field(default_factory=list)


@dataclass(eq=False)
class RoundEntry:
    """One 16-byte entry of the selector rounds array (ptr +0x30, count +0x38).

    U09 selector code only reads the s32 at +4 (0x144e0add0 -> 0x144de6b00 ->
    [entry+4] > 0) and uses it as a 1-based game-level table index.  The name
    ``fam_table_level`` is descriptive only; the offset and use are verified.
    The other three words are kept for record fidelity and are never read by
    the selector path (the static default record 0x14793b880 has +4 == 0 and
    an unrelated 10 at +8).
    """
    word_0: int = 0
    fam_table_level: int = 0
    word_8: int = 0
    word_12: int = 0


@dataclass(eq=False)
class SelectorEntry:
    """One 0x38-byte FamSkillItems entry."""
    item_ref: SoftRef
    weight: float = 1.0
    scaling_mode: int = 0
    change_cost: int = 0


@dataclass(eq=False)
class ComboGroup:
    """One 0x68-byte FamSkillCombos entry."""
    random_pair: bool = False
    primary_ref: SoftRef = field(default_factory=SoftRef)
    partner_ref: SoftRef = field(default_factory=SoftRef)
    weight: float = 1.0
    scaling_mode: int = 0
    change_cost: int = 0


@dataclass(eq=False)
class GameLevelAsset:
    """Resolved BCS_GameLevelDataAsset (selector object)."""
    name: str
    rounds: List[RoundEntry] = field(default_factory=list)          # +0x30/+0x38
    items: List[SelectorEntry] = field(default_factory=list)        # +0x138/+0x140
    combo_base_chance: float = 0.0                                  # +0x148
    combo_cost_percent: int = 100                                   # s32 +0x14c
    combos: List[ComboGroup] = field(default_factory=list)          # +0x150/+0x158


@dataclass(eq=False)
class Progress:
    current_level_index: int = 1       # s32 +0x19c
    current_round_index: int = 0        # s32 +0x274
    field_1dc: int = 0                  # s32 +0x1dc
    flag_1e0: bool = False              # byte +0x1e0
    byte_254: int = 0                   # byte +0x254
    rule_data: Optional[RuleDataAsset] = None  # +0x2d0
    owned: List[OwnedItem] = field(default_factory=list)  # +0x2e0/+0x2e8


@dataclass(eq=False)
class Actor:
    """Caller state (MainGameStateAbility-ish) needed by SelectRandomFamSkillItem."""
    progress: Optional[Progress] = None
    rule_data: Optional[RuleDataAsset] = None  # +0x2d0 fallback list
    cur_fam_alcohol: int = 0                  # +0xb8->+0x340->+0x124
    max_fam_alcohol: int = 0                  # +0xb8->+0x340->+0x12c


@dataclass
class Candidate:
    item: FamSkillItem
    weight: float


@dataclass
class WeightedRecord:
    group_index: int
    random_pair: bool
    primary: Optional[FamSkillItem]
    secondary: Optional[FamSkillItem]
    change_cost: int
    weight: float
    scale: float


@dataclass
class WeightedResult:
    success: bool
    primary: Optional[FamSkillItem] = None
    secondary: Optional[FamSkillItem] = None
    out_int: int = -1


@dataclass
class SelectResult:
    primary: Optional[FamSkillItem] = None
    out_item: Optional[FamSkillItem] = None  # arg2 out-param: secondary on weighted success
    out_bool: bool = False                   # arg3 out-param: 1 iff weighted picker succeeded
    out_int: int = -1                        # arg4 out-param: weighted cost/change cost
    path: str = "none"


# ---------------------------------------------------------------------------
# U09 primitives
# ---------------------------------------------------------------------------


def fam_weight_scale(mode: int, cur: int, maxv: int) -> float:
    """0x144ded240 (byte mode, edx famCur, r8d famMax)."""
    mode = int(mode) & 0xFF
    cur = _s32(cur)
    maxv = _s32(maxv)
    if mode == 1:
        if maxv <= 0:
            return 0.0
        ratio = _div_f32(float(cur), float(maxv))
        return _clamp01_finite(ratio)
    if mode == 2:
        if maxv > 0 and (2 * cur) >= maxv:
            return F32_TWO
        return F32_ONE
    return F32_ONE


def effective_weight(mode: int, cur: int, maxv: int, weight: float) -> float:
    """Post-scale sanitisation used by the owner U09 model.

    Exact candidate loop additionally requires the raw weight to be finite and
    strictly > 0 before this multiply; this helper isolates the multiply/sanitise
    behaviour so the owner vectors remain directly comparable.
    """
    w = _mul_f32(fam_weight_scale(mode, cur, maxv), f32(weight))
    if not _finite(w) or w < 0.0:
        return 0.0
    return 0.0 if w == 0.0 else w


def chance_probability(chance_raw: float, cur: int, maxv: int) -> float:
    """0x144df6566..0x144df65c6: clamped selector chance * clamped cur/max.

    Exact order: clamp base chance (isfinite ? minss/maxss(0..1) : 0), then
    if max > 0: ratio = divss(f32(cur), f32(max)), minss/maxss(0..1), else 0;
    finally mulss(ratio, clamped_chance).
    """
    cur = _s32(cur)
    maxv = _s32(maxv)
    c = f32(chance_raw)
    if _finite(c):
        c = _clamp01_finite(c)
    else:
        c = 0.0
    if maxv > 0:
        ratio = _div_f32(float(cur), float(maxv))
        ratio = _clamp01_finite(ratio)
    else:
        ratio = 0.0
    return _mul_f32(ratio, c)


def selector_chance(gate: int, chance_raw: float, cur: int, maxv: int) -> float:
    """Owner-compatible view where gate == (selector combo count != 0)."""
    if not gate:
        return 0.0
    return chance_probability(chance_raw, cur, maxv)


def selector_rand_threshold(rand15: int) -> float:
    """0x144df65e4..0x144df65f0: f32((rand & 0x7fff) * 0x38000100f)."""
    return _mul_f32(float(int(rand15) & 0x7FFF), F32_INV_32768)


def selector_uses_weighted(gate: int, chance_raw: float, cur: int, maxv: int,
                           rand15: int) -> bool:
    """Owner-compatible predicate; exact SelectRandom also has the arg5 bypass."""
    if not gate:
        return False
    chance = chance_probability(chance_raw, cur, maxv)
    if not (chance > 0.0):
        return False
    return chance > selector_rand_threshold(rand15)


# ---------------------------------------------------------------------------
# Context / selector lookup helpers
# ---------------------------------------------------------------------------


def _resolve_fam_skill(ref: Optional[SoftRef]) -> Optional[FamSkillItem]:
    """0x144df2960: lazy soft resolve + exact class check BCS_FamSkillItemDataAsset."""
    if ref is None:
        return None
    obj = ref.resolve()
    return obj if isinstance(obj, FamSkillItem) else None


def _resolve_drink(ref: Optional[SoftRef]) -> Optional[DrinkAsset]:
    if ref is None:
        return None
    obj = ref.resolve()
    return obj if isinstance(obj, DrinkAsset) else None


def _resolve_game_level(ref: Optional[SoftRef]) -> Optional[GameLevelAsset]:
    if ref is None:
        return None
    obj = ref.resolve()
    return obj if isinstance(obj, GameLevelAsset) else None


def get_selector_context(progress: Optional[Progress]) -> FamContext:
    """0x144e0ab30 wrapped into SelectRandom's progress branch.

    0x144480680 is literally `xor al,al; ret` in the shipping exe, so its two
    branches are dead.  Rule-data context is used iff the rule data exists and
    either (game-level count > 1 and currentLevelIndex == count) or byte+0x254==1.
    Otherwise the static empty default context 0x14874f600 is returned.
    """
    if progress is not None:
        data = progress.rule_data
        if data is not None:
            count = len(data.game_levels)
            idx = _s32(progress.current_level_index)
            byte_254 = int(progress.byte_254) & 0xFF
            if (count > 1 and idx == count) or byte_254 == 1:
                return data.modifier_ctx
    return DEFAULT_CTX


def get_game_selector(progress: Progress, one_based_index: int) -> Optional[GameLevelAsset]:
    """0x144e0aec0(progress, edx index): 1-based game_levels array lookup."""
    data = progress.rule_data
    if data is None:
        return None
    idx = _s32(_s32(one_based_index) - 1)
    if idx < 0 or idx >= len(data.game_levels):
        return None
    return _resolve_game_level(data.game_levels[idx])


def round_entry_clamped(selector: GameLevelAsset, one_based_index: int) -> RoundEntry:
    """0x144de6b00(selector, edx index): clamped round entry or static default.

    Exact 32-bit steps:
      r8d = count; if count == 0 -> return [0x14793b880] (16 bytes
        {0, 0, 10, 0}; only +4 is read by the round override and is 0;
        word_8=10 is preserved in the decoded record)
      ecx = count - 1; eax = index - 1
      if (s32)(index - 1) < count - 1: r8d = index else r8d = count
      ecx = r8d - 1; idx = ecx > 0 ? ecx : 0
      return [selector+0x30] + idx*0x10
    Equivalent to clamping (index-1) into [0, count-1] with signed 32-bit
    wrap-around semantics.
    """
    count = len(selector.rounds)
    if count == 0:
        # Static default record at 0x14793b880: {0, 0, 10, 0}.
        return RoundEntry(word_8=10)
    n = _s32(one_based_index)
    eax = _s32(n - 1)
    r8 = n if eax < (count - 1) else count
    ecx = _s32(r8 - 1)
    idx = ecx if ecx > 0 else 0
    return selector.rounds[idx]


def effective_selector_index(progress: Progress) -> int:
    """0x144e0add0(progress): effective 1-based level index feeding 0x144e0aec0.

    Normal levels use progress+0x19c (current_level_index).  Only when the rule
    data has >1 entries and currentLevelIndex == count (the last level table)
    does a round override apply: -> 4 when (s32)(roundIndex+1) == +0x1dc and
    byte +0x1e0 != 0, else the selected GameLevelDataAsset's clamped round
    entry (+0x30, stride 0x10) FamTableLevel at +4 if > 0, else
    currentLevelIndex.  0x144480680 is `xor al,al; ret` in the shipping image,
    so the two gated duplicated blocks are dead and omitted.
    """
    idx = _s32(progress.current_level_index)
    data = progress.rule_data
    count = len(data.game_levels) if data is not None else 0
    if data is None or count <= 1 or idx != count:
        return idx
    round_idx = _s32(progress.current_round_index)
    round_one_based = _s32(round_idx + 1)
    if _s32(progress.field_1dc) == round_one_based and (int(progress.flag_1e0) & 0xFF) != 0:
        return 4
    sel = get_game_selector(progress, idx)
    if sel is not None:
        entry = round_entry_clamped(sel, round_one_based)
        fam_level = _s32(entry.fam_table_level)
        if fam_level > 0:
            return fam_level
    return idx


# ---------------------------------------------------------------------------
# Modifier tables and waivers
# ---------------------------------------------------------------------------


def _entry_matches(entry: ModifierEntry, item: FamSkillItem) -> bool:
    if entry.key and item.key and entry.key == item.key:
        return True
    if entry.ref is not None:
        obj = _resolve_fam_skill(entry.ref)
        if obj is item:
            return True
    return False


def item_modifier(ctx: Optional[FamContext], item: Optional[FamSkillItem]) -> float:
    """0x144de6270(ctx, item): first matching entry weight, else/default 1.0f."""
    if item is None:
        return F32_ONE
    if ctx is None:
        raise ValueError("item_modifier(ctx, item) requires a non-null context for non-null item")
    for entry in ctx.table.item_entries:
        if _entry_matches(entry, item):
            w = f32(entry.weight)
            if _finite(w) and w >= 0.0:
                return w
            return F32_ONE
    return F32_ONE


def _pair_entry_lookup(ctx: Optional[FamContext], item: Optional[FamSkillItem]) -> float:
    """0x144de5f80(ctx, item): pair modifier lookup; ctx->[0]->+0x20/+0x28.

    Null item returns 1.0f before dereferencing ctx (exe tests rdx first); a
    non-null item with a null context would crash at [ctx+0x20] in the exe,
    so the model raises instead.
    """
    if item is None:
        return F32_ONE
    if ctx is None:
        raise ValueError("pair modifier lookup requires a non-null context for non-null item")
    for entry in ctx.table.pair_entries:
        if _entry_matches(entry, item):
            w = f32(entry.weight)
            if _finite(w) and w >= 0.0:
                return w
            return F32_ONE
    return F32_ONE


def pair_modifier(ctx: Optional[FamContext], a: Optional[FamSkillItem],
                  b: Optional[FamSkillItem]) -> float:
    """0x144de6230(ctx,a,b) = pairLookup(a) * pairLookup(b) in f32."""
    return _mul_f32(_pair_entry_lookup(ctx, a), _pair_entry_lookup(ctx, b))


def is_waived(ctx: Optional[FamContext], item: Optional[FamSkillItem]) -> bool:
    """0x144de6360(ctx,item): item is in ctx+0x10/+0x18 waiver array."""
    if item is None:
        return False
    if ctx is None:
        raise ValueError("is_waived(ctx, item) requires a non-null context for non-null item")
    for entry in ctx.waivers:
        if _entry_matches(entry, item):
            return True
    return False


# ---------------------------------------------------------------------------
# Eligibility predicate and Fam-alcohol gate
# ---------------------------------------------------------------------------


def requirements_met(item: Optional[FamSkillItem], owned: Sequence[Optional[OwnedItem]]) -> bool:
    """0x144dce0f0(item, &ownedList)."""
    if item is None:
        return False
    spec = _s32(item.required_special_drink_count)
    required = item.required_drinks
    if spec <= 0 and len(required) == 0:
        return True
    if spec > 0:
        distinct = set()
        for obj in owned:
            if obj is None:
                continue
            if not obj.byte_30:
                continue
            if not obj.byte_48:
                continue
            if obj.byte_49:
                continue
            distinct.add(_s32(obj.drink_id))
        if len(distinct) < spec:
            return False
    # required unlocked drink array: stride 0x28 at item+0x140, count at +0x148
    if required:
        for ref in required:
            drink = _resolve_drink(ref)
            if drink is None:
                return False
            found = False
            for obj in owned:
                if obj is None:
                    continue
                if _s32(obj.drink_id) == _s32(drink.drink_id):
                    found = True
                    break
            if not found:
                return False
    return True


def fam_alcohol_gate(item: Optional[FamSkillItem], owned: Sequence[Optional[OwnedItem]],
                     cur: int, maxv: int, waiver: bool) -> bool:
    """0x144dcda50(item, &ownedList, cur, maxv, waiverByte)."""
    if not requirements_met(item, owned):
        return False
    if waiver:
        return True
    req = _s32(item.required_fam_alcohol_percent)
    if req <= 0:
        return True
    cur = _s32(cur)
    maxv = _s32(maxv)
    if maxv <= 0:
        return False
    return (cur * 100) >= (req * maxv)


# ---------------------------------------------------------------------------
# Candidate array construction
# ---------------------------------------------------------------------------


def build_candidates(selector: GameLevelAsset, ctx: FamContext,
                     owned: Sequence[Optional[OwnedItem]], cur: int,
                     maxv: int) -> List[Candidate]:
    """SelectRandomFamSkillItem 0x144df6460..0x144df653a candidate loop."""
    out: List[Candidate] = []
    for entry in selector.items:
        raw_w = f32(entry.weight)
        if not _finite(raw_w):
            continue
        if not (raw_w > 0.0):  # comiss 0,w; jae skips zero/negative/NaN
            continue
        item = _resolve_fam_skill(entry.item_ref)
        if item is None:
            continue
        if not item.enabled:
            continue
        waiver = is_waived(ctx, item)
        if not fam_alcohol_gate(item, owned, cur, maxv, waiver):
            continue
        scale = fam_weight_scale(entry.scaling_mode, cur, maxv)
        w = _mul_f32(scale, raw_w)
        if not _finite(w) or w < 0.0:
            w = 0.0
        out.append(Candidate(item, w))
    return out


# ---------------------------------------------------------------------------
# UniformPicker 0x144df3e30
# ---------------------------------------------------------------------------


def uniform_picker(candidates: Sequence[Candidate], ctx: FamContext,
                   rng_state: Optional[RngState] = None,
                   rand_source: Any = None) -> Optional[FamSkillItem]:
    """0x144df3e30(&array, ctx, rngState).

    temp[i] = itemModifier(ctx,item[i]) * rawWeight[i], both sums accumulated
    sequentially in f32.  Use modified weights iff modifiedSum > 0 (strict);
    else raw weights iff rawSum > 0; else return None.  Zero/negative/NaN
    adjusted weights are skipped in the scan.  The last positive entry is kept
    and returned if the rounded target overshoots the accumulated sum.
    """
    if not candidates:
        return None
    stream = ensure_stream(rand_source) if rng_state is None else None
    raw_weights: List[float] = []
    adjusted: List[float] = []
    raw_sum = 0.0
    mod_sum = 0.0
    for cand in candidates:
        raw_w = f32(cand.weight)
        raw_weights.append(raw_w)
        raw_sum = _add_f32(raw_sum, raw_w)
        mod = item_modifier(ctx, cand.item)
        t = _mul_f32(mod, raw_w)
        adjusted.append(t)
        mod_sum = _add_f32(mod_sum, t)
    if mod_sum > 0.0:
        weights = adjusted
        total = mod_sum
    elif raw_sum > 0.0:
        weights = raw_weights
        total = raw_sum
    else:
        return None
    target = _rng_target(total, rng_state, stream)
    accum = 0.0
    chosen: Optional[FamSkillItem] = None
    for i, cand in enumerate(candidates):
        w = weights[i]
        if not (w > 0.0):  # skips NaN, +0, -0, negatives
            continue
        accum = _add_f32(accum, w)
        chosen = cand.item
        # comiss target, accum; jbe -> break when target <= accum OR unordered
        if not (target > accum):
            break
    return chosen


# ---------------------------------------------------------------------------
# Pair disjointness and pair cost
# ---------------------------------------------------------------------------


def disjoint_items(a: Optional[FamSkillItem], b: Optional[FamSkillItem]) -> bool:
    """0x144ded3f0(a,b): false on null/same pointer, else disjoint tag sets.

    The full 0x144dcdc30 ability-tag serialisation is represented by the
    item.tags tuple; the tested predicate is the exact one from 0x144ded3f0.
    """
    if a is None or b is None:
        return False
    if a is b:
        return False
    return set(a.tags).isdisjoint(set(b.tags))


def change_cost_for_item(selector: Optional[GameLevelAsset],
                         item: Optional[FamSkillItem]) -> int:
    """0x144df0840(selector,item): entry ChangeCost (+0x30), else -1.

    Match order per entry: key compare on entry soft path (+8) against the key
    built from `item`, then resolved direct object class-check == item.
    """
    if selector is None or item is None:
        return -1
    for entry in selector.items:
        ref = entry.item_ref
        if ref is not None and ref.path and ref.path == item.key:
            return _s32(entry.change_cost)
        obj = ref.resolve() if ref is not None else None
        if not isinstance(obj, FamSkillItem):
            continue
        if obj is item:
            return _s32(entry.change_cost)
    return -1


# ---------------------------------------------------------------------------
# WeightedPicker 0x144df35a0
# ---------------------------------------------------------------------------


def _group_mode_scale(mode: int, cur: int, maxv: int) -> float:
    """WeightedPicker 0x144df3690..0x144df36ef; same formulas as 0x144ded240."""
    return fam_weight_scale(mode, cur, maxv)


def weighted_picker(selector: Optional[GameLevelAsset],
                    candidates: Sequence[Candidate],
                    owned: Sequence[Optional[OwnedItem]],
                    cur: int, maxv: int, ctx: FamContext, flag: int,
                    rng_state: Optional[RngState] = None,
                    rand_source: Any = None) -> WeightedResult:
    """0x144df35a0(sel, candArray, owned, cur, max, ctx, flag, ..., rngState).

    Returns WeightedResult(success, outPrimary, outSecondary, outInt).  Note
    the picker's outSecondary pointer is the caller SelectRandom's outItem arg.
    """
    if selector is None or len(selector.combos) <= 0:
        return WeightedResult(False)
    flag = int(flag) & 0xFF
    stream = ensure_stream(rand_source) if rng_state is None else None
    cur = _s32(cur)
    maxv = _s32(maxv)

    records: List[WeightedRecord] = []
    for group_index, group in enumerate(selector.combos):
        mode_scale = _group_mode_scale(group.scaling_mode, cur, maxv)
        g = _mul_f32(mode_scale, f32(group.weight))
        if not _finite(g) or not (g > 0.0):
            continue
        if group.random_pair:
            if len(candidates) < 2:
                continue
            records.append(WeightedRecord(group_index, True, None, None, -1, g, g))
            continue
        primary = _resolve_fam_skill(group.primary_ref)
        if primary is None or not primary.enabled:
            continue
        if not fam_alcohol_gate(primary, owned, cur, maxv, is_waived(ctx, primary)):
            continue
        # Exact qword[group+0x38] != 0 test (SoftRef.present uses path only).
        partner_present = bool(group.partner_ref is not None and group.partner_ref.present())
        if flag != 0 and not partner_present:
            continue
        secondary: Optional[FamSkillItem] = None
        if partner_present:
            secondary = _resolve_fam_skill(group.partner_ref)
            if secondary is None or not secondary.enabled or secondary is primary:
                continue
            if not fam_alcohol_gate(secondary, owned, cur, maxv, is_waived(ctx, secondary)):
                continue
        sec_mod = item_modifier(ctx, secondary) if secondary is not None else F32_ONE
        prim_mod = item_modifier(ctx, primary)
        pair_mod = pair_modifier(ctx, primary, secondary)
        weight = _mul_f32(_mul_f32(pair_mod, sec_mod), _mul_f32(g, prim_mod))
        records.append(WeightedRecord(group_index, False, primary, secondary,
                                      _s32(group.change_cost), weight, g))

    while True:
        if not records:
            return WeightedResult(False)
        sum_w = 0.0
        sum_s = 0.0
        for rec in records:
            sum_w = _add_f32(sum_w, rec.weight)
            sum_s = _add_f32(sum_s, rec.scale)
        if sum_w > 0.0:
            use_weights = True
            total = sum_w
        elif sum_s > 0.0:
            use_weights = False
            total = sum_s
        else:
            return WeightedResult(False)
        if not _finite(total):
            return WeightedResult(False)
        target = _rng_target(total, rng_state, stream)
        accum = 0.0
        hit = -1
        last_positive = -1
        for i, rec in enumerate(records):
            val = rec.weight if use_weights else rec.scale
            if not (val > 0.0):
                continue
            accum = _add_f32(accum, val)
            last_positive = i
            # comiss target, accum; jbe -> hit when target <= accum OR unordered
            if not (target > accum):
                hit = i
                break
        chosen = hit if hit >= 0 else last_positive
        if chosen < 0:
            return WeightedResult(False)
        rec = records[chosen]
        if rec.random_pair:
            pair: Optional[Tuple[FamSkillItem, FamSkillItem]] = None
            for _attempt in range(32):
                pick1 = uniform_picker(candidates, ctx, rng_state, stream)
                pick2 = uniform_picker(candidates, ctx, rng_state, stream)
                if disjoint_items(pick1, pick2):
                    pair = (pick1, pick2)
                    break
            if pair is None:
                if flag == 0:
                    return WeightedResult(False)
                del records[chosen]
                continue
            pick1, pick2 = pair
            c1 = change_cost_for_item(selector, pick2)
            c2 = change_cost_for_item(selector, pick1)
            if c1 < 0:
                c1 = 0
            if c2 < 0:
                c2 = 0
            factor = _s32(selector.combo_cost_percent)
            if factor < 0:
                factor = 0
            # addsd(cost2, cost1); mulsd factor; mulsd 0.01; minsd I32_MAX
            raw = ((float(c1) + float(c2)) * float(factor)) * F64_0_01
            capped = raw if raw <= F64_I32_MAX else F64_I32_MAX
            out_int = int(capped)  # cvttsd2si truncates toward zero
            if pick1 is None:
                return WeightedResult(False)
            return WeightedResult(True, pick1, pick2, out_int)
        return WeightedResult(True, rec.primary, rec.secondary, rec.change_cost)


# ---------------------------------------------------------------------------
# SelectRandomFamSkillItem 0x144df6270
# ---------------------------------------------------------------------------


def _fallback_select(actor: Actor, ctx: FamContext,
                     owned: Sequence[Optional[OwnedItem]], cur: int, maxv: int,
                     stream: Any) -> SelectResult:
    """0x144df668e..0x144df67eb fallback list + uniform pick."""
    rule = actor.rule_data
    if rule is None or len(rule.fallback_items) == 0:
        return SelectResult(path="fallback")
    fallback: List[Candidate] = []
    for ref in rule.fallback_items:
        item = _resolve_fam_skill(ref)
        if item is None or not item.enabled:
            continue
        if not fam_alcohol_gate(item, owned, cur, maxv, is_waived(ctx, item)):
            continue
        fallback.append(Candidate(item, F32_ONE))
    chosen = None
    if fallback:
        chosen = uniform_picker(fallback, ctx, None, stream)
    return SelectResult(chosen, None, False, -1, "fallback")


def select_random_fam_skill_item(actor: Actor, flag: int = 0,
                                 rand_source: Any = None) -> SelectResult:
    """0x144df6270(actor, outItem, outBool, outInt, byte flag) return primary.

    SelectResult maps the ABI:
      primary   -> return value (rax)
      out_item  -> *arg2 (zeroed; secondary only when the weighted picker wins)
      out_bool  -> *arg3 (1 only when weighted picker wins; 0 for uniform/fallback)
      out_int   -> *arg4 (-1 unless weighted picker wins, then combo/change cost)
      path      -> diagnostic: weighted / uniform_candidates / fallback / none
    """
    flag = int(flag) & 0xFF
    stream = ensure_stream(rand_source) if rand_source is not None else None
    progress = actor.progress
    if progress is not None:
        ctx = get_selector_context(progress)
        owned = list(progress.owned)
    else:
        ctx = DEFAULT_CTX
        owned = []
    cur = _s32(actor.cur_fam_alcohol)
    maxv = _s32(actor.max_fam_alcohol)

    selector: Optional[GameLevelAsset] = None
    if progress is not None:
        idx = effective_selector_index(progress)
        selector = get_game_selector(progress, idx)

    if selector is not None:
        candidates = build_candidates(selector, ctx, owned, cur, maxv)
        try_weighted = False
        if flag != 0:
            try_weighted = True
        elif len(selector.combos) != 0:
            chance = chance_probability(selector.combo_base_chance, cur, maxv)
            if chance > 0.0:
                r = _draw_rand15(stream)
                threshold = _mul_f32(float(r), F32_INV_32768)
                try_weighted = chance > threshold
        if try_weighted:
            # SelectRandom always passes rngState=0 (stack [rsp+0x50]=r15=0).
            wr = weighted_picker(selector, candidates, owned, cur, maxv,
                                 ctx, flag, rng_state=None, rand_source=stream)
            if wr.success:
                return SelectResult(wr.primary, wr.secondary, True, wr.out_int, "weighted")
        if len(candidates) != 0:
            chosen = uniform_picker(candidates, ctx, None, stream)
            return SelectResult(chosen, None, False, -1, "uniform_candidates")
    return _fallback_select(actor, ctx, owned, cur, maxv, stream)

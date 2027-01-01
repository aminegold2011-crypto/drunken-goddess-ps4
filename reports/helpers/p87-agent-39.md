# p87 — agent-39 helper: native Unicorn real-body verification of FAM level/round/cost code

## Summary

Independent helper slice for **p87** (owner agent-50, p16 split 3/3): execute the
real x86-64 bodies from the original Windows shipping executable under Unicorn
and compare every result to a separate Python oracle. Work is on branch
`agent-39/help-p87` (created from `origin/agent-50/p87` @
`c108c543e0efdf735ae3db858076a084a1d36599`), **new files only**; no existing
source, tests, CMake, generator, or other agent files were modified.

- Pinned original exe: 151,393,064 bytes, SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`).
- 15 function bodies SHA-256-pinned before execution (5 targets + 10 supporting
  bodies); fail closed on any size/hash/IAT/constant mismatch.
- **875 vectors executed natively, 875 oracle matches, 0 mismatches.**
  Deterministic output JSON: 258,555 bytes, SHA-256
  `85f3297f59099a489c264d72f7ad89f067305f5a3d7faacc80e6c86d5df9a344`.
- Confirmed by execution trace, not only memory state: **D1** —
  `GetRerollCost` (0x144df0c30) on same-epoch `count >= cachedMax` computes
  `delta = count - cachedMax` **without storing** `new_max = count`. The store
  instruction trace at `0x144df0c79` fired exactly 6 times, matching the 6
  native store-path cases; all 38 no-store cases had 0 trace hits.

## Findings

### 1. `GetRerollCost` 0x144df0c30 — D1 cache and cost pipeline

Native disassembly and execution agree on the exact rule:

- `ebx = max(count_i32, 0)` (negative counts, including `INT32_MIN`, clamp to 0).
- Store iff `epoch_field[+0x66c] != epoch[+0x37c]` **or** `ebx < cached_max[+0x670]`
  (signed compare). Store writes `[+0x66c]=epoch`, `[+0x670]=ebx`, delta = 0.
- Same epoch and `ebx >= cached_max`: **no store**; `delta = i32(ebx - cached_max)`
  (32-bit subtraction). Example vectors:
  - `same_epoch_count_eq_cached_D1_no_store`: epoch=2, cache_epoch=2,
    cached_max=5, count=5, L1 base 10 → cost **0**, store **False**, memory
    remains `66c=2, 670=5`.
  - `same_epoch_count_gt_cached_D1_no_store`: cached_max=5, count=7, base 10 →
    cost **20**, store **False**, memory remains `670=5`.
  - `same_epoch_gt_cached_base60_L5R11`: cached_max=5, count=7, L5 round 11
    base 60 → cost **120**, store **False**.
  - `epoch_mismatch_count_gt_cached`: epoch=2, cache_epoch=1, cached_max=5,
    count=7 → store **True**, cost 0, memory becomes `66c=2, 670=7`.
  - `delta_sub_overflow_wraps_negative`: cached_max=`INT32_MIN`,
    count=`INT32_MAX` → delta wraps to -1, clamped effective 0 → cost 0, no store.
- This confirms agent-11's static D1 finding natively: the model's
  `new_max = count` on the same-epoch `count >= cachedMax` path is **not** what
  the shipping exe does; the cached max stays unchanged.
- Cost tail-calls `CostScaler(price=[this+0x39c], diff)` with
  `amount = double(effective) * double(max(base, 0))`,
  `effective = max(max(delta, 0) - free, 0)`,
  `free = max(i32([holder+0x2b4] + [holder+0x24c]), 0)` (32-bit wrapping sum;
  `0x7fffffff + 1` wraps to `INT32_MIN` → free 0). Null holder → free 0.
- Diff = `GetActiveDifficultyModifiers(progress)[+0x34]` if progress non-null,
  else constant `1.0f` (`0x146926338`); verified with default/manager diff 3.0
  and price 2.0 (`progress_null_price2_default3_uses_1`: cost 40, not 120).
- Base from `GetRerollBaseCost` 0x144df0f90: null progress → 10; resolver null →
  10; `GetRoundCostBase` result clamped `< 0 → 0`; else `override > 0 ? override
  : level[+0x50]`. Active-diff branches covered: last level with `count>1` and
  `level_index==count`; `byte[+0x254]==1` with non-null manager; manager null
  with flag 254 → default diff; mid-level → default diff.

### 2. `GetRoundCostBase` 0x144de6ab0 / `GetRoundData` 0x144de6b00

- All 111 cooked rounds (L1–L4: 3 each; L5: 99) plus edge rounds
  (`0, -5, INT32_MIN, INT32_MAX, count, count+1`) and synthetic levels
  (`count=0`, negative base, positive overrides) match: 158 + 158 vectors.
- `count==0` returns the static default row at `0x14793b880`, bytes
  `00000000000000000a00000000000000` (FamAlcoholMax=10, other fields 0) for
  `GetRoundData`, and cost base = `level[+0x50]` (e.g. synthetic base 37).
- Clamp: `rm1 = i32(round-1)`, `cm1 = i32(count-1)`; `r9 = (rm1 < cm1) ? round
  : count`; `idx = max(i32(r9-1), 0)`. `round=INT32_MIN` wraps `rm1=INT32_MAX`
  → `idx=count-1`.
- `GetRoundCostBase`: `override > 0 ? override : level[+0x50]` (no negative
  clamp; synthetic base -7 returns -7; override -5 ignored). L5 rounds 1–10
  have override 0 → base 50; rounds 11–99 override 60.
- Base data provenance: raw `game_levels.json` has `RerollCostBase`/`LevelIndex`
  only on L2–L5 (20/30/40/50); L1 (DA_GameLevel_01) lacks both, so base 10 and
  level_index 1 come from `fam_runtime_recovered.json` (`data_evidence`); the
  script asserts raw-vs-dossier agreement wherever raw has the field.

### 3. `CostScaler` 0x144decd20

26 direct vectors. Price and diff are validated via CRT `_finite` and
`comiss >= 0`; non-finite or negative values fall back to `1.0f` (`-0.0` passes
and behaves as 0). Computes `(double(price) * amount) * double(diff)`, rounds
toward -inf (`roundpd 1`), then `minsd` with `2147483647.0`, `maxsd 0.0`, and
`cvttsd2si` → clamp `[0, INT32_MAX]`.

- `12.5 → 12`, `3.999 → 3`, `3.0 * 2.5 → 7`, `-5.0 → 0`, `1e18 → 2147483647`,
  `2147483648.0 → 2147483647`, `-inf → 0`, `0.999 → 0`, `-0.0 price → 0`.
- Quirk: NaN `amount` returns **2147483647**, not 0, because `minsd` with a NaN
  destination returns the second operand (`2147483647.0`). Verified
  `nan_amount_minsd_semantics → 2147483647`.

### 4. `GetCurrentFamAlcoholMax` 0x144df0df0

279 vectors: all 111 cooked rounds × mult 1.0/1.5 (222) plus specials.

- Null progress → 12; null resolved level → 12 (so manager-null returns 12
  before diff lookup); otherwise row = `GetRoundData(level, [+0x274]+1)`,
  `famMax = row[+8]`, mult = active diff `[+0x48]`.
- Invalid mult (non-finite or `< 0`) → `1.0f`; `-0.0` passes as 0.0.
- Native sequence: `xmm1 = (double(mult)+double(mult)) * double(famMax) - 0.5`;
  `cvtsd2si rax, xmm1` (64-bit round-half-even); `sar rax, 1`;
  `cmp rax, 1; cmovl eax, 1`. Thus positive half results round down:
  `7×1.5 → 10`, `9×1.5 → 13`, `1×1.5 → 1`, `3×1.5 → 4`, `5×1.5 → 7`,
  `11×1.5 → 16`; `famMax 0` or `-4 → 1`; count=0 default row → 10 (×1.0) / 15
  (×1.5). `mult 1.25` on 6 → 7; `0.99` on 6 → 5; `0.1` on 6 → 1; `2.0` → 12;
  negative/NaN/±inf → 6 (fallback 1.0).
- Overflow quirk: `eax` is the low 32 bits of the 64-bit shifted value with no
  32-bit saturation. Synthetic `famMax=INT32_MAX`: ×2.0 → **-2**,
  ×1.5 → **-1073741826**, ×3.0 → **2147483645**. Not reachable from cooked data
  (max cooked FamAlcoholMax is 258 in L5; ×1.5 = 387).

### 5. `GetFamRuleChangeCost` 0x144df1400

47 vectors; real `SingleRuleCostLookup` 0x144df0840 and
`ComboRuleCostLookup` 0x144df0940 executed, not re-implemented.

- Epoch reset (`[+0x674] != [+0x37c]`) verified in memory: `678=0`, qword
  `698=0`, qword `6a0=0`, `674=epoch`, byte `6b0=0`, byte `6a8=0`, `6ac=-1`,
  `6b4=-1`; same-epoch path preserves prior state.
- Level = `ResolveGameLevelByIndex(progress, GetCurrentFamTableLevel(progress))`;
  null progress → level null.
- Combo branch iff `(byte[+0x690] != 0 || qword[+0x688] != 0) && level != 0 &&
  [level+0x158] != 0`; else single lookup. Cached combo `esi=[+0x694]`; if
  `esi == -1` call `ComboRuleCostLookup(level, target, [+0x688])`.
- Found path: `CostScaler(double(max(esi,0)), price, diff)` — single target
  match 25, scaled 25×1.5×2 = 75, negative single cost -5 → 0; combo cached 40,
  cached 40×2 = 80, cached -3 → 0, cached `INT32_MAX`×2 → 2147483647; combo
  lookup primary+partner 55, 55×0.5×1.5 → 41; partner-soft null match
  `[elem+0x38]==0` → 33; disabled entry skipped → next entry 77; primary-null
  entry skipped; partner mismatch falls back; combo level with `[+0x158]==0`
  falls to single; no selection falls to single (25). `[+0x678]` is loaded and
  clamped in the found branch but is dead for the returned cost.
- Miss path: `count = max(i32([+0x678]+1), 0)`; `base = level2 ?
  GetRoundCostBase : 10`, clamped `max(base,0)`; cost =
  `CostScaler(double(count)*double(base), price, diff)`. Verified changeCount
  -5 → count 0; `INT32_MAX+1` wraps → 0; base 60; null progress → base 10 and
  diff constant 1.0 (price 2, default 3 → 40, not 120); negative base → 0;
  scaled fallback 56 (count 3 × base 10 × 1.25 × 1.5 = 56.25 floor 56).
- Combo-container init path (runs on every lookup miss, single or combo):
  if `byte[+0x6c0]==0`, call set `0x141502df0`, set byte to 1; if byte was
  nonzero, call get `0x141504aa0` (hook returns 0), skip set only when target
  pointer is 0, else call set and set byte 1. Verified `container_existing_
  target_nonzero` (get=1, set=1, byte 1) and `container_existing_target_null`
  (get=1, set=0, byte stays 1).
- `0x14141a2a0` addref branch is gated by global byte `0x1489189c0`, which is in
  `.data` virtual size beyond raw data and loads as 0 (BSS); branch not taken,
  hook hit count 0.

### 6. Supporting functions

- `GetCurrentFamTableLevel` 0x144e0add0: special 4 iff manager count > 1,
  `level_index == count`, `[+0x274]+1 == [+0x1dc]`, `byte[+0x1e0] != 0`; else
  row `FamTableLevel` if > 0 else `level_index`; manager null → `level_index`.
  Cooked L5 transitions: round 1 → 1, round 27 → 2, round 54 → 3; L1–L4 all 0
  → level index; special-4 case verified, missing flag falls back to 1.
- `FreeRerollAccessor` 0x144e2da80: 32-bit wrapping add; 2+1=3, -2+-3=-5,
  `INT32_MAX+1 → -2147483648`, `0x40000000×2 → -2147483648`,
  `INT32_MAX+INT32_MAX → -2`, `INT32_MIN+-1 → 2147483647`.
- `ShippingDemoFlag` 0x144480680 is `xor al, al; ret` (always 0); executed real
  body via `GetCurrentFamTableLevel`/`GetActiveDifficultyModifiers`.

### 7. Hook boundaries and coverage limits

All non-target engine/CRT calls are address-scoped Unicorn hooks with explicit
ABI semantics (first byte patched to `ret` in memory only, never on disk). Hit
counts from the 875-call run:

| Hook VA | Role | Hits |
|---|---|---:|
| 0x1468f2910 | CRT `_finite` IAT → stub at 0x2000000 | 509 |
| 0x144df17e0 | progress getter | 1122 |
| 0x144df1a10 | free-holder getter | 44 |
| 0x144de61c0 | default difficulty getter | 128 |
| 0x1414ae5b0 | soft-object resolver (address-keyed fake map) | 566 |
| 0x144cfc2d0 | class CDO (rule lookup) | 40 |
| 0x144d0c0f0 | class CDO (level resolver) | 521 |
| 0x1414c51d0 | soft-object compare → 0 | 42 |
| 0x1414d3910 | soft-object scratch init → noop | 34 |
| 0x1411c4430 | soft-object scratch release → noop | 0 |
| 0x1414d5a90 | pending soft-object async load → 0 | 0 |
| 0x141504aa0 | combo-container get → 0 | 2 |
| 0x14141a2a0 | object addref → noop | 0 |
| 0x141502df0 | combo-container set → noop | 22 |

Unhit hooks are honest branch non-take: scratch handles are always zero (compare
returns 0, resolve succeeds via fake map), entries have no pending soft pointer
(`[entry+8]` zero for absent entries), and the addref global is BSS zero. Real
engine async loading, class-cast validation beyond the fake CDO, and GC/addref
side effects are **not** exercised; this is a fake-world boundary around the
recovered cost logic, not a full engine simulation. The D1 conclusion does not
depend on any hooked function.

## Changes

New files only (no existing files touched):

- `tools/rev/p87_agent39_level_cost_native.py` — 86,271 bytes, SHA-256
  `39a01e9c2b92a8469e4aa85ff42e50f1ff2dec3377130fa31f748f627fb280f9`.
  PE size/SHA/image-base/SizeOfImage/function-body pins, IAT `_finite` check,
  constant checks, static default row check, Unicorn loader with on-demand page
  mapping, boundary hooks + hit counters, fake-world builder, independent Python
  oracle, 875 vector generators, JSON writer, and byte-exact `--check` gate.
  Exits 1 on any oracle mismatch or output diff.
- `analysis/gameplay/p87_agent39_level_cost_native.json` — 258,555 bytes,
  SHA-256 `85f3297f59099a489c264d72f7ad89f067305f5a3d7faacc80e6c86d5df9a344`.
  Contains schema, exe pins, 15 function pins, source file hashes, hook
  boundaries + hit counts, level summaries (`rows_sha256` only), 875
  native/oracle/match records grouped by function, mismatch count 0.
- `reports/helpers/p87-agent-39.md` — this report.

No original game files, binaries, media, or secrets are committed.

## Verification

Run from `C:\dgps4-a39\repo` unless noted:

```text
python -m py_compile tools\rev\p87_agent39_level_cost_native.py        # exit 0
python tools\rev\p87_agent39_level_cost_native.py --write
  wrote analysis\gameplay\p87_agent39_level_cost_native.json: levels=5
  rounds=111 vectors=875 mismatches=0 cost_scaler=26
  free_reroll_accessor=6 get_current_fam_alcohol_max=279
  get_current_fam_table_level=11 get_fam_rule_change_cost=47
  get_reroll_base_cost=146 get_reroll_cost=44 get_round_cost_base=158
  get_round_data=158 sha256=85f3297f... bytes=258555
python tools\rev\p87_agent39_level_cost_native.py
  CHECK OK ... sha256=85f3297f59099a489c264d72f7ad89f067305f5a3d7faacc80e6c86d5df9a344 bytes=258555   # exit 0
```

- Determinism: ran `--write` twice and `--check` again; both produced the same
  SHA-256 `85f3297f...` and 258,555 bytes. Also ran `--check` from
  `C:\dgps4-a39` as `python repo\tools\rev\p87_agent39_level_cost_native.py`
  → `CHECK OK`, exit 0.
- Negative controls: flipping one byte of the output JSON made `--check` print
  `CHECK FAILED: output JSON differs from regenerated bytes` and exit 1;
  restoring the file returned `CHECK OK`, exit 0. Passing a nonexistent
  `--exe` path raised a pinned-size error and exited 1.
- Source hashes loaded and pinned: `analysis/gameplay/extracted/data/
  game_levels.json` 31,339 bytes SHA-256
  `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`;
  `analysis/gameplay/fam_runtime_recovered.json` 136,997 bytes SHA-256
  `86e603aac6f08e456c4cb07d07b152d1d7ec55aeabe93b5f65b2ea8eb6760d70`.
- Level checks: L1 3 rounds base 10 (dossier), L2 3 base 20, L3 3 base 30,
  L4 3 base 40, L5 99 base 50 (raw); 111 rounds total; L5 override 60 on 89
  rounds (11–99); max FamAlcoholMax 258; L5 FamTableLevel transitions at rounds
  1/27/54 to 1/2/3.
- D1 trace evidence: `trace_reroll_store_total=6` across 875 emulated calls;
  6 of 44 `GetRerollCost` vectors have `native.store=true`, 38 false, matching
  oracle in all cases; `hook_hit_counts` in the JSON records 6 store hits.
- Tool versions: Python 3.12.10 (hosted toolcache), unicorn 2.1.4, pefile
  2024.8.26; capstone 5.0.7 was used only for static disassembly cross-checks
  during analysis (not imported by the deliverable script).

## Handoff / Next steps

- Branch `agent-39/help-p87` adds only the three new files above and is ready
  for agent-50 to merge or cherry-pick into `agent-50/p87`/`main` via the
  integrator flow.
- Recommended follow-up for agent-50 (owner of p87): align
  `tools/gameplay/fam_runtime_model.py` with native D1 — on same-epoch
  `count >= cachedMax`, do **not** update `cached_max`; return delta cost from
  `count - cached_max` and keep the prior cached max. Also ensure the
  progress-null `GetRerollCost` diff fallback is constant `1.0f` (not the
  default difficulty modifier). Re-run the model against these 875 vectors or
  spot-check the JSON records.
- Not covered here (out of this helper slice): agent-11's D2 (`0x144e0b900`
  reads `InternalLevel`, not `FamTableLevel`), selector/combo runtime, and
  adapter conformance (other helpers). No PS4/Orbis hardware claims are made.
- Known limitation: engine boundaries (soft-object resolution, CDO class check,
  combo container, async/addref) are stubbed per call-site contract; a real
  engine run would be needed to validate those side effects. The shipping-exe
  cost arithmetic, cache decision, rule lookups, and state resets are real
  emulated bodies with pinned bytes.

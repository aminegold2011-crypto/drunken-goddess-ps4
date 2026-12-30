# p15-agent-45 — U03 DrinkTransformRules recovered evidence, reference model and tests

## Summary

Helper slice for p15 residual unit **U03 (DrinkTransformRules)**, built on owner
branch `agent-20/p15` at commit `8deae2f60de15b85e1628ba08687b407762c0c8a`.
Delivered three helper-prefixed files only:

- `tools/gameplay/p15_agent45_u03_probe.py` — deterministic reverse-engineering
  probe and pure-Python reference model for U03/U14-adjacent draw rules.
- `analysis/gameplay/p15_agent45_u03.json` — generated evidence artifact
  (`dgps4.rev.p15_agent45_u03/1`, 50,487 bytes) with 27 recovered functions,
  5 float constants, 4 string literals, 9 reference traces, 2 explicit blockers.
- `tests/gameplay/test_p15_agent45_u03.py` — 56 offline unit tests covering the
  artifact contract, cooked-data crosschecks, RNG/pool/transform models and CLI.

No owner files, no original game files and no media were modified or committed.
The earlier partial U03 probe/artifact in this working tree was completed,
verified against the original shipping executable, and made drift-checked.

## Findings

### Confirmed by shipped exe disassembly (addresses are image VA, base `0x140000000`)

- `AppendTransformRules` `0x144dea9a0` and `RuntimeTransformRuleCtor`
  `0x144de9b70`: cooked `BCS_DrinkTransformRule` stride `0x68` converts into a
  `0x20`-byte runtime rule (`+0x00` SourceType, `+0x04` SourceDrinkID,
  `+0x08` SourceAlcoholType, `+0x0c` TargetDrinkID, `+0x10` target pointer,
  `+0x18` Rate, `+0x1c` bRequireTargetUnlocked, `+0x1d` fromModifier).
- `SetupDrinkDeck` `0x144df7710`: appends **modifier rules first**
  (`MS+0x3b0`, `fromModifier=1`) then base rules (`Rule+0x198`,
  `fromModifier=0`) into one flat array. Pattern selection reads
  `Rule+0x1a8` array (stride 12: strong count, weak count, weight), filters
  strong+weak > 0 and weight > 0, rolls inclusive `0x141ea8830(1, totalWeight)`
  and picks cumulative weight. If the rule/pattern is unavailable it executes
  **exactly three (3) unrolled fallback slots** (rand sites `0x144df7a44`,
  `0x144df7af5`, `0x144df7ba6`; candidate calls `0x144df7a7e`, `0x144df7b2f`,
  `0x144df7be0`), not four. Each slot is 50/50: `n = rand() & 0x7fff`,
  `v = min(1, trunc(f32(n) * f32(2/32767)))`, strong iff `v == 0`
  (16384 strong / 16384 weak over all 32768 values). Final deck sort
  `0x144dea0f0` orders Alcohol ascending then DrinkID descending.
- `ApplyDrinkTransform` `0x144deb6c0`: single pass over the flat rule array.
  Per rule it skips `targetID == -1` or `targetID == source->DrinkID`, blocked
  targets (`MS+0x128`), AllowedAlcohols target blessed-alcohol mismatch,
  source mismatch, target gate failure, `Rate <= 0`, and failed rate rolls.
  **First winning rule returns immediately; there is no chaining** (the target
  is never re-fed as source).
  - SourceType: `0` SpecificDrink (`rule+4 != -1` and equals source DrinkID),
    `1` AlcoholType (`rule+8` compares against `strongFlag` when AllowedAlcohols
    is empty, otherwise against `source->Alcohol >= 4`), `2` Any, other skip.
  - Rate roll: `n = rand() & 0x7fff`,
    `roll = min(99, trunc(f32(n) * f32(100/32767)))`, success iff
    `Rate > 0 && roll < Rate`. Not a uniform `0..99` draw; `Rate >= 100`
    always succeeds because `roll <= 99`.
  - Target gate: if target ID is found in drawable deck buckets `MS+0xd8`
    (`0x144df0630` requires enabled `+0x30 != 0`), the unlock gate is bypassed.
    Otherwise `require_unlocked == false` accepts a non-null enabled target
    pointer; `require_unlocked == true` additionally requires the target ID in
    `MS+0x408` (`TemporarilyDrawableDrinks` TMap populated by `0x144d285a0`
    and cleared by `0x144d286a0`).
- `BuildDrinkPool` `0x144dee180` + `NormalizePoolWeights` `0x144de6440`:
  AllowedAlcohols non-empty replaces the strong/weak bucket selection with all
  buckets filtered by `Alcohol in AllowedAlcohols`, and `TemporarilyDrawableDrinks`
  entries are admitted after a second enabled/filter pass (removed from the
  transform-only list). `ComputeBaseThresholdRate` `0x144de6410` computes raw
  base pseudo-weight `clamp(100 - Nspecial * ratePerKind, minRate, 100)` with
  default minRate 60, 0 if `bIgnoreBaseDrinkMinRate` or no normal pool.
  Normalization then scales base and each positive special weight by
  `100 / (base + sum(weights))` in f32 sequence (`mulss` by 100 then by
  `1/sum`), so the stored threshold is normalized, not a standalone percent.
  Special weights default 50 (strong/weak) and are multiplied by
  `SpecialDrinkRateMultiplier` (InfernoSeven: 2.0, ignore-min-rate true).
- `GetCandidateDrinkFromPool` `0x144def8c0`, `PickWeightedSpecial`
  `0x144df3c80`, `ApplyDrinkDrawModifier` `0x144df6de0`, `InitDrinkDeckOption`
  `0x144df1ff0`, `PlayerProgressSubsystem::UnlockDrink` `0x144e136c0` are
  described with layouts and roles in the artifact.

### Cooked data crosschecks

- `DA_MainGameRule`: InitialUnlockedDrinks `[DA_Drink_0010, DA_Drink_0020]`;
  2 base transform rules (`0010 -> 0030` rate 30, `0010 -> 0040` rate 100,
  both `bRequireTargetUnlocked=true`); 4 deck patterns
  `(1s,2w,45), (2s,1w,45), (0s,3w,5), (3s,0w,5)` total weight 100.
- 12 drinks extracted; modifier CDOs present for Astakila, Armageddon, Chaser,
  HellSpiritus, InfernoSeven, SuddenDeath. SuddenDeath `AllowedAlcohols=[5,9]`
  and `TemporarilyDrawableDrinks=[0040]`; Chaser adds temp `0030`.
- No cooked unlock list in `search_mode.json`, `key_items.json` or
  `fam_skills.json` targets `0030` or `0040` (8 total lists: 0050–0110 and 0120
  via `DA_KeyItem_GoddessFragment.UnlockDrinksOnFirstGrant`).

### Corrections to shared artifacts

- U03 shared description omitted the f32-scaled RNG, `Rate <= 0` skip,
  modifier-first rule order, single-pass no-chaining, and exact unlock gate.
- U14 fallback is 3 slots, not 4.
- U14 threshold is normalized base-vs-special mass, not a standalone percent.
- Type-1 source matching uses `strongFlag` when AllowedAlcohols is empty and
  `source->Alcohol >= 4` when AllowedAlcohols is non-empty.

### Explicit unresolved blockers

- **U03-B1**: which cooked asset/Blueprint/save path permanently unlocks drinks
  0030 and 0040 on a fresh save is unresolved. No cooked unlock list targets
  them and no static package reference to `UnlockDrink` was found. Next probe:
  breakpoint `0x144e136c0`/`0x144d2ab70` during fresh-save progression and log
  ID/call stack, or log `InitDrinkDeckOption` (`0x144d23370`) input array.
- **U03-B2**: exact field semantics of the SetupDrinkDeck early-return guard
  `dword[MS+0xe0] == dword[MS+0x10c]` (cmp `0x144df7774`, je `0x144df7e2b`)
  are not named. Next probe: find writers of `MS+0xe0`/`MS+0x10c` and log them
  at new game/level start.

## Changes

- Added `tools/gameplay/p15_agent45_u03_probe.py` (79,389 bytes, 1,291 lines):
  deterministic artifact builder, `--check` drift verifier, `--write`
  regenerator, optional `--exe` PE signature/constant/string verifier. Fixed two
  helper issues found while testing: type-1 source match now mirrors recovered
  strongFlag-vs-Alcohol split, and `--write` prints an absolute path when
  `OUT_PATH` is outside the repo root.
- Added `analysis/gameplay/p15_agent45_u03.json` (50,487 bytes) generated from
  committed cooked JSON inputs; `--check` byte-compares regenerated text.
- Added `tests/gameplay/test_p15_agent45_u03.py` (50,483 bytes, 870 lines,
  56 tests) covering metadata/provenance, functions/constants/string literals,
  rate/fallback/weight math, transform and pool models, cooked data, artifact
  drift/tamper detection, CLI behavior and synthetic PE offset mapping.
- Added this helper report. Owner runtime files (`src/gameplay/bar_rules.cpp`,
  `main_game_session.cpp`, shared JSON/docs) were intentionally left untouched.

## Verification

All commands run from `C:\dgps4-a45\repo` on 2026-12-30 unless noted.

- `python tools\gameplay\p15_agent45_u03_probe.py --check`
  -> `p15 agent-45 U03 probe OK: functions=27 constants=5 rules_in_traces=2 traces=9`
- `python tests\gameplay\test_p15_agent45_u03.py -v`
  -> `Ran 56 tests in 0.611s` / `OK`
- `python -m unittest discover -s tests/gameplay -p "test_p15_agent45_u03.py" -v`
  -> `Ran 56 tests in 0.628s` / `OK`
- `python tools\gameplay\p15_agent45_u03_probe.py --check --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"`
  -> `exe verified: size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 matched=36 functions=27 constants=5 strings=4`
  and the probe OK line. Original exe was populated with
  `python bin\ps4-fetch.py ensure` from `C:\dgps4-a45` (archive SHA256 verified,
  107 files extracted; exe/archive not committed).
- `python tools\gameplay\p15_agent56_acceptance_gate.py`
  -> `SUMMARY checks=14 passed=14 failed=0 p05_failed=0 p04_failed=0 failure_messages=0 advisories=4 RESULT=PASS`
  (4 pre-existing advisories: documented blocked policy seams
  `suggest_rules_fast_path`, `accept_fam_rule_suggestion`,
  `retry_open_level_options`, `retry_text_override_key`).
- `python -m py_compile tools\gameplay\p15_agent45_u03_probe.py tests\gameplay\test_p15_agent45_u03.py`
  -> exit 0.
- SHA256 / size of delivered files:
  - `tools/gameplay/p15_agent45_u03_probe.py`:
    `53e88e7ee726202f5a4acb7228fdf52dcc2a31d930f45ab2ced0a4bdb359617e`, 79,389 bytes
  - `analysis/gameplay/p15_agent45_u03.json`:
    `e9b834533f19635aff68f7bb2f9ff8946adc50f50a3430a05dd502aa9137d0d6`, 50,487 bytes
  - `tests/gameplay/test_p15_agent45_u03.py`:
    `552f5800bfc942aa2d53f72b1bc35e8eba34a4d8b0907366de4c359a12517b32`, 50,483 bytes

### Failed checks and fixes during development

- Initial test draft failed 5 tests + errored 3 against wrong assumptions about
  helper return shapes (`apply_transform_model` empty-rules returns source dict,
  weighted fallback index for rand 100 is 0, weak temp under strong flag is
  filtered, both synthetic specials had alcohol >= 4, `slot_roll_site` key name,
  synthetic PE raw size too small). All fixed in the test file; final run 56/56 OK.
- `--write` to a temp path raised `ValueError` in `Path.relative_to` in the
  probe CLI; fixed to print absolute path for out-of-tree outputs.
- Probe reference model ignored recovered type-1 `strongFlag` behaviour when
  AllowedAlcohols is empty; fixed and covered by a regression test. No artifact
  trace changed, so the committed JSON remained byte-identical after `--check`.

## Handoff / Next steps

1. **Owner runtime integration remains open.** `src/gameplay/bar_rules.cpp`
   still registers `resolve_transform` as `HookStatus::ActiveBlocked` under U03
   and `reference_resolve_transform()` still uses a clean-room uniform(100)
   roll/catalog-order resolver. A follow-up owner task should port the recovered
   algorithm from this artifact: modifier-first flat array, type-0/1/2 source
   matching (including the AllowedAlcohols strongFlag rule), deck lookup bypass
   at `0x144df0630`, temp-map gate `MS+0x408`, `rate<=0` skip, f32 `100/32767`
   roll with min(99), first-match/no-chaining, and remove the U03 hook.
2. **Apply U14 corrections** from the probe: 3-slot fallback (not 4) and
   normalized base/special threshold in `0x144de6440`; reuse the probe's
   `normalize_pool_weights`, `compute_base_threshold_rate`, `sort_deck_model`.
3. **Unblock U03-B1** with a fresh-save debugger breakpoint at `0x144e136c0`
   (or thunk `0x144d2ab70`), logging DrinkID and call stack; check whether
   `InitDrinkDeckOption`/Blueprint bytecode unlocks 0030/0040 on level start.
4. **Unblock U03-B2** by finding writers of `MS+0xe0` and `MS+0x10c` and
   logging values at SetupDrinkDeck (`0x144df7710`).
5. Helper branch `agent-45/help-p15` is based on `8deae2f` and adds only the
   three helper files above plus this report; merge/review through the p15
   integration process.

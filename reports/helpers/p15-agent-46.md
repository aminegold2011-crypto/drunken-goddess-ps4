# p15 helper agent-46 — residual U24: BCS_FamSkillAbility_LockRandomTrickType (ability fields, picker, handler, clear, gate, predicate)

## Summary

Resolved residual unit **U24** of `agent-20/p15` on top of owner commit
`edf747b46cec102fd370f1b6317740291dd8def6` (helper branch `agent-46/help-p15`,
local merge commit `2c2c57f`). The slice recovers the complete
`BCS_FamSkillAbility_LockRandomTrickType` lock flow from the original shipping
executable (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`; capstone 5.0.9 + pefile 2024.8.26):

- constructor `0x144dd2990` and the exact object layout of `+0x4e8..+0x52c`;
- picker `0x144dd2e50` (primary vtable slot `+0x4a0`) that selects the locked
  skill id, seals the others and binds the `HandleCurrentSkillItemsChanged`
  delegate;
- handler `0x144dd2a20` (UFunction `HandleCurrentSkillItemsChanged`, thunk
  `0x144cf83a0`, metadata `0x1478c9f98`) that seals newly eligible non-matching
  items;
- clear/unseal `0x144dd3800` (vtable slot `+0x4b0`) and unsubscribe helper
  `0x144dd39c0`;
- gate `0x1448810c0` and skill-item predicate `0x144dd00d0` with exact
  instruction-level branch behavior, plus the filter helper `0x144e0a9e0` and
  its relationship to existing U19 `CanUseTrick 0x144ded680` /
  `SetSkillItemsSealed 0x144df74b0`.

Deliverables are three new helper-prefixed files (no owner file was edited,
no original game binary/data was committed, no iOS-port material was used):

- `tools/gameplay/p15_agent46_u24_probe.py` — deterministic evidence generator /
  checker + reference behavioral model;
- `analysis/gameplay/p15_agent46_u24.json` — machine-readable evidence (27
  function signatures, ability field map, step-by-step picker/handler/clear
  pseudocode, gate/predicate pseudocode, data cross-check, proposed owner
  patches, 8 reference traces);
- `tests/gameplay/test_p15_agent46_u24.py` — 46 unit tests (all pass).

Key corrections to the old p04/p15 U24 record (details below): the
`+0x4e8/+0x518/+0x520/+0x528/+0x52c` fields belong to the **ability instance
`this`**, not to the state object `MS`; and the matching/locked skill item is
**never sealed and never appended** to `+0x518` — only the non-matching items
are sealed/appended.

## Findings

All addresses are VAs in the shipping exe; all claims below are confirmed by
full disassembly unless explicitly marked hypothesis or unresolved.

### 1. Object layout — `+0x4e8..+0x52c` are ability fields (`this`)

Constructor `0x144dd2990` calls base ctor `0x144d3b1a0`, writes primary vtable
`0x1478c9a90` at `[this]` and secondary vtable `0x1478c9f48` at `[this+0x28]`,
zeroes `+0x4e8/+0x4f0/+0x4f8`, constructs a 16-byte `TArray` at `+0x500`
(`0x141178c10`), sets `float[this+0x510] = 0x3eaaaaab` (= 1/3f), zeroes the
`+0x518` array data pointer and `+0x520` count, sets `int[this+0x528] = -1`
and `qword[this+0x52c] = 0`. Handler/picker/clear all read these fields off
the same `this` (`rsi`/`r15`/`rdi`), while the state object `B` (passed as
`rcx` to `CanUseTrick 0x144ded680` and `SetSkillItemsSealed 0x144df74b0`) is a
different object obtained from `0x144d49b10([vtable+0x170](this))`.

Field summary (full detail in `analysis/gameplay/p15_agent46_u24.json`
`ability_fields`):

| field | layout | role |
| --- | --- | --- |
| `this+0x4e8` / `+0x4f0` | 8 B each | preferred-id source: if `[+0x4f0]!=0` base is `&this+0x4e8`, else `0x144e03a70()+0x1d0`; through `0x1414ae5b0` and `0x144cff420` yields preferred id from `[obj+0x34]` |
| `this+0x4f8`, `this+0x500..0x50f` | 8 B, 16 B | zeroed / `TArray` constructed by ctor; untouched by U24 bodies |
| `this+0x510` | float32 | preferred-id reroll probability, ctor 1/3f |
| `this+0x518` / `+0x520` | ptr / int32 | `TArray<FWeakObjectPtr>` (stride 8) of skill items sealed by this ability; count at `+0x520`, capacity `+0x524` |
| `this+0x528` | int32 | selected/locked skill id, sentinel `-1` |
| `this+0x52c` | 8 B | `FWeakObjectPtr` to object `A` (owns skill list and delegate); never the selected item pointer |
| `this+0xcf`, `this+0x388`, `this+0x38b`, `this+0x414` | bytes | inherited gate-helper state (see gate below) |
| `this+0xd4..+0xe4`, `+0x328`, `+0x330` | 20 B / 8 B / 4 B | forwarded as arguments to fallback slot `+0x440` (`0x144d3ee90`) |

Object roles:

- `A`: resolved from `this+0x52c` via `0x141504aa0` in handler/clear/unsubscribe;
  owns skill-item array at `A+0x300` (data) / `A+0x308` (count) / `A+0x30c`
  (capacity) and the 16-byte-element delegate `TArray` at `A+0x178`.
- `B`: state object returned by `0x144d49b10([vtable+0x170](this))`, where
  `[vtable+0x170]` = `0x14487fe90` (checks `byte[rcx+8]&0x10`, follows
  `[rcx+0x20]` vtable, tail-jumps slot `+0x170`). `B` is what the owner calls
  `MS`.

### 2. Picker `0x144dd2e50` (vtable `+0x4a0`, 15 steps)

Entry clears `this+0x518` and sets `this+0x528 = -1`, then calls unsubscribe
`0x144dd39c0`. It resolves `B` (via `vtable+0x170` → `0x144d49b10`) and `A`
(via `[B+0x228]!=0`, `[B+0x228]+0x100` → `0x144cfba40` check → `0x142f072e0`),
validates both as UObjects (`[obj+0xc]` index into GUObjectArray
`0x14891bb00`/`0x14891bb08`, flags mask `0x10200000`), and jumps to fallback
slot `+0x440` (`0x144d3ee90`) if either is invalid or if any of the lists below
becomes empty. Fallback passes `edx=[this+0x330]`, `r8=[this+0x328]`,
`r9=&copy(this+0xd4..+0xe4)` (20 bytes), and stack bytes `[rsp+0x20]=1`,
`[rsp+0x28]=0`.

Main path:

1. Preferred id (default `-1`) from `+0x4e8/+0x4f0` path described above.
2. `raw = 0x144e0a9e0(A)`: non-null entries of `A+0x300/+0x308` with
   `byte[item+0xa1]!=0` and `0x144dd00d0(item)==true`.
3. `filtered` = stable compaction of `raw` keeping `byte[item+0x130]==0`
   (not sealed) and `0x144dd00d0(item)`; empty → fallback.
4. `choices` = items of `filtered` for which `0x144ded680(B, item, &status)`
   is true (al only; status byte ignored); if none eligible, `choices =
   filtered`.
5. Dedup `choices` by `dword[item+0x34]` keeping first occurrence into parallel
   arrays `unique_ids` (int32) and `unique_items` (pointers).
6. `pick = 0x141ea8830(0, count-1)` (inclusive). If `preferred_id != -1` and
   `unique_ids[pick] == preferred_id`: let `p = float[this+0x510]`;
   `p >= 1.0f` (`0x146926338`) → always reroll; `p <= 0.0f` → never; otherwise
   `r = (rng() & 0x7fff) * float[0x146952cb4]` (`1/32768`), reroll iff `r < p`
   (strict), using RNG slot `0x1468f2e28`; reroll replaces `pick` once with
   `0x141ea8830(0, count-1)`.
7. `this+0x528 = unique_ids[pick]`, `selected = unique_items[pick]`; build
   debug `"%d:%s"` string (`0x14793b2b0` UTF-16).
8. **`others` = items of `filtered` with `item+0x34 != this+0x528`** — built
   from `filtered`, **not** from `choices`, so `CanUseTrick`-ineligible items
   are still locked/sealed.
9. Bind `HandleCurrentSkillItemsChanged` (`0x14793b280`) via `0x141304350` FName
   builder and `0x144c97f10(A+0x178, this, name)`; set `this+0x52c` =
   weak(`A`) via `0x141502df0`.
10. If `others` non-empty: `0x144df74b0(B, &others, 1)` seals them, then each
    is appended as a weak pointer to `this+0x518` with **no dedup**. Free temps.

### 3. Handler `0x144dd2a20` — UFunction `HandleCurrentSkillItemsChanged`

Thunk `0x144cf83a0`; metadata pointer at `0x1478c9f98`; ASCII name
`"HandleCurrentSkillItemsChanged"` at `0x1478b2400` (and `0x14793b280`); UTF-16
class name follows at `0x1478c9fa0`. Steps (8):

1. Return if `0x1448810c0(this)` is false; return if `int[this+0x528] == -1`.
2. `A = 0x141504aa0(&this+0x52c)`; `B = 0x144d49b10([vtable+0x170](this))`;
   validate both UObjects (flags mask `0x10200000`), else return.
3. `raw = 0x144e0a9e0(A)`.
4. `temp = [item in raw : non-null, byte[item+0x130]==0, 0x144dd00d0(item), and
   dword[item+0x34] != dword[this+0x528]]`. Matching/locked items are skipped
   and left unsealed — **not appended** to `+0x518`.
5. If `temp` non-empty: `0x144df74b0(B, &temp, 1)`.
6. For each item in `temp`: build weak pointer (`0x141502df0`), scan existing
   `this+0x518` weak pointers with equality helper `0x144b0b300`, append only
   when absent (dedup).
7. Debug-only tail: iterates `A+0x300`, calls `0x144dd00d0`, builds FStrings via
   `0x1411756b0` / `0x141161ee0` using `","` (`0x146941b48`), `"%d:%s"`
   (`0x14793b2b0`) and UTF-16 labels `"封印"` (sealed) at `0x14793b2a0` and
   `"使用可能"` (usable) at `0x14793b2a8`; frees temporaries. No gameplay state
   change.

### 4. Clear `0x144dd3800` (vtable `+0x4b0`) and unsubscribe `0x144dd39c0`

`0x144dd3800` takes `edx` (boolean, only forwarded to the no-op) and:
calls `0x144dd39c0(this)`; sets `this+0x528 = -1`; calls `0x144479830` (slot
`+0x4a8`, bytes `c2 00 00` = immediate `ret 0`, no observable effect); resolves
`B` via `vtable+0x170` → `0x144d49b10` and validates it (invalid → return);
resolves each `this+0x518` weak pointer through `0x141504aa0` into a raw pointer
list; calls `0x144df74b0(B, &list, 0)` to unseal; clears/frees the `+0x518`
array.

`0x144dd39c0` resolves `this+0x52c` → `A`, builds the FName from
`0x14793b280`, scans 16-byte entries of `A+0x178` for matching name whose weak
object resolves (`0x141504cc0`) to `this`, removes matching entries via
`0x1467d653b`, and clears `this+0x52c`.

### 5. Gate `0x1448810c0` (exact behavior, name unresolved)

```text
global = dword[0x148aea858]; cf = byte[this+0xcf]
if global == 0 and cf == 0: return byte[this+0x388] != 0
if cf == 1: return byte[this+0x388] != 0
return UObjectValid(this)   # [this+0xc] index into GUObjectArray
                            # [0x14891bb00]/[0x14891bb08]; true iff
                            # (flags & 0x10200000) == 0
```

Neighbors recovered: `0x144881130` returns `byte[this+0x38b]` (or 1 when
global != 0 and `byte[+0xcf]==0`); `0x144881150` returns `byte[this+0x414]`;
`0x144881160` checks `+0x388/+0x389`, global, `+0xcf`, then weak pointer
`r8+0x20` → `0x141504aa0` → `0x1448d95a0`/`0x1448e4e70`, else calls
`0x1448810c0`. Gate is shared (95 call sites in 86 functions starting
`0x14486a71e`); writes to `+0x388/+0x389/+0xcf` occur at `0x144860fc0`,
`0x144861b60`, `0x1448631e0`, `0x144863380`, `0x1448770f8`. Semantic/schema
name remains unresolved.

### 6. Predicate `0x144dd00d0` (exact behavior, name unresolved)

```text
if dword[item+0xb0] == dword[item+0xdc]: return false
entries = qword[item+0xa8]; stride 0xa8; next index at entry+0xa0
keys = qword[item+0xe8] if non-null else item+0xe0
start1 = dword[keys]
if start1 != -1: walk from start1; if byte[entry] == 0 return true
start2 = dword[keys + ((dword[item+0xf0]-1) & 1) * 4]
if start2 == -1: return false
walk from start2; if byte[entry] == 1 return true; else false
```

11 call sites confirmed: `0x144d2306e`, `0x144dd2b76`, `0x144dd2d6b`,
`0x144dd310e`, `0x144dd3142`, `0x144dd625f`, `0x144dd62a2`, `0x144e08396`,
`0x144e085ec`, `0x144e087c4`, `0x144e0aa67`.

### 7. Relationship to existing U19 helpers and data cross-check

- `0x144e0a9e0(A, out)`: clears `out`, walks `A+0x300` data / `A+0x308` count,
  keeps non-null items with `byte[+0xa1]!=0` and `0x144dd00d0(item)`; does not
  test `+0x130` (sealed filtering happens in picker/handler). Returns `out`.
- `0x144ded680` (U19 `CanUseTrick`): used by picker only as boolean
  eligibility filter on `B`; detailed reason codes already owned by U19.
- `0x144df74b0` (U19 `SetSkillItemsSealed`): called with seal byte 1 by picker
  (`others`) and handler (`temp`), and 0 by clear; sets `byte[item+0x130]`,
  skips null/same-value, returns changed count, notifies `0x142302eb0(B+0x468)`
  when changed count > 0.
- Data linkage: `analysis/gameplay/extracted/data/fam_skills.json`
  `DA_FamSkillItem_0012` (`BCS_FamSkillItemDataAsset`, `SkillItemID 12`,
  `CutInCategory EBCS_FamTrickCategory::Card`, `ItemName SYS_01RUL_12_00`)
  rank 0 `SkillEffects` → `BCS_SkillEffect_ActivateDirectorAbility_Fam` with
  `FamAbilityClass = {name: BCS_FamSkillAbility_LockRandomTrickType,
  nativeModule: /Script/Bacchus}`. Localization
  (`DA_LocalizeTextData_FamRule.json`, 15 languages):
  `SYS_01RUL_12_00` en = "Limit"; `SYS_01RUL_12_01` en = "You will only be able
  to use one random type of Drunken Deception card this turn."
- Reflection cross-check: `b20_token_evidence.json` lists
  `BCS_PlayerProgressSubsystem` (57 props) with
  `OnCurrentSkillItemsChanged: MulticastDelegateProperty` (also matched by
  `boot_b18_state_probe.json` mappings) and
  `CurrentSkillItems: ArrayProperty inner=ObjectProperty`, and
  `BCS_MainGameSubsystem` (52 props) with `TrickUseRestriction` and
  `OnTrickUseConditionChanged`. Class `BCS_FamSkillAbility_LockRandomTrickType`
  is in `analysis/gameplay/classes.json` at `/native_classes/classes/393`,
  parent `BCS_FamSkillGameplayAbility`, registration func `0x144cec960`,
  class slot `0x148afce18`.

### 8. Corrections to old U24 record (owner patch proposed, not applied)

1. `+0x4e8/+0x4f0` source of preferred id, `+0x518/+0x520` sealed weak list,
   `+0x528` locked id and `+0x52c` weak `A` are **ability (`this`) fields**, not
   `MS` fields. The state object `B` (`MS`) is distinct; gate/predicate are
   read from `this`, not `MS`.
2. Old U24 says the matching entry (`+0x34 == +0x528`) is appended to the
   locked list (`MS+0x518`). Disassembly of both picker (`0x144dd3530..`
   `others` construction) and handler (`0x144dd2b90..` skip condition) shows
   matching entries are skipped: neither sealed nor appended. Picker appends
   `others` from `filtered` with **no dedup**; handler appends its non-matching
   `temp` with weak-pointer dedup (`0x144b0b300`). Owner model return shape
   (`seal_indices`/`match_indices`) is behaviorally right for the handler, but
   its docstring and W188-W193 notes must stop saying fields are `MS+...` and
   must clarify `match_indices` are skipped/unsealed/not appended.
3. `0x144dd2a20` is the `HandleCurrentSkillItemsChanged` UFunction body (thunk
   `0x144cf83a0`), not the picker: `+0x528` is written and `+0x518` initially
   populated by picker `0x144dd2e50` (slot `+0x4a0`); `0x144dd3800` (slot
   `+0x4b0`) clears and unseals. Gate `0x1448810c0` is checked only in the
   handler, not in picker/clear.
4. Old U24 replaced-by: see `proposed_owner_patch` in
   `analysis/gameplay/p15_agent46_u24.json` (U24 unit, blocker replacement,
   model docstring replacement, W188-W193 note fix, recommended new vectors for
   picker/handler/clear/gate/predicate).

### 9. Residual blockers and hypotheses (explicitly labelled)

- **Hypothesis only:** `A` ≈ `BCS_PlayerProgressSubsystem` (reflected
  `OnCurrentSkillItemsChanged` delegate, `CurrentSkillItems` array) and `B` ≈
  `BCS_MainGameSubsystem` (`TrickUseRestriction`). Not statically proven by a
  name xref; requires runtime/class-pointer trace.
- **Unresolved names:** schema/UPROPERTY names for gate `0x1448810c0` (and
  global `0x148aea858`, `+0xcf`, `+0x388`) and predicate `0x144dd00d0`;
  UFUNCTION names for vtable slots `+0x4a0` (picker), `+0x4b0` (clear), `+0x440`
  (`0x144d3ee90` fallback target), `+0x4a8` (`0x144479830` ret 0); preferred-id
  source field semantics through `+0x4e8/+0x4f0`.
- **Unresolved runtime:** no live breakpoint/trace of `0x144dd2e50`,
  `0x144dd2a20`, `0x144dd3800`, `0x1448810c0`, `0x144dd00d0` yet.

## Changes

New helper-prefixed files only (working tree otherwise clean; owner files
untouched):

| file | size / sha256 | purpose |
| --- | --- | --- |
| `tools/gameplay/p15_agent46_u24_probe.py` | sha256 `b9bbee06779de304a96f9df74b396dde5ffc042274af8379acbe1c9da4d372b3` | generator, `--check`/`--write`, `--exe` signature verification, reference model/traces |
| `analysis/gameplay/p15_agent46_u24.json` | 56,657 bytes, sha256 `7f8810fb6b2fd32cb636395d4db081489576f8e857def262cddddf42508dc6fe` | evidence artifact (27 signatures, 15/8/7 steps, gate/predicate pseudocode, cross-checks, proposed owner patch, 8 traces) |
| `tests/gameplay/test_p15_agent46_u24.py` | sha256 `d313f59e8bf7419e47a95aa022d7e746919808fccf88caf57b1f227539cb7c03` | 46 tests (schema/signatures/crosscheck/gate/predicate/filter/picker/handler/clear/traces/CLI/local-exe) |
| `reports/helpers/p15-agent-46.md` | this report | helper deliverable |

No original game files, binaries, media, dumps or secrets are committed; no
owner file (`bar_rules_units.json`, `bar_rules_recovered.json`,
`bar_rule_vectors.json`, `bar_rule_model.py`, `bar_rules.*`,
`bar_rules_recovered.md`, etc.) was modified.

## Verification

Run from `C:\dgps4-a46\repo` (Python 3.12.10, Windows):

```text
python tools/gameplay/p15_agent46_u24_probe.py --write
  wrote analysis/gameplay/p15_agent46_u24.json (56657 bytes)
  p15 agent-46 U24 probe OK: functions=27 picker_steps=15 handler_steps=8 clear_steps=7 predicate_call_sites=11 traces=8

python tools/gameplay/p15_agent46_u24_probe.py --check --exe C:\dgps4-cache\agent46\exe.bin
  p15 agent-46 U24 probe OK: functions=27 picker_steps=15 handler_steps=8 clear_steps=7 predicate_call_sites=11 traces=8
  exe verified: size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 signatures=27/27

python -m unittest discover -s tests/gameplay -p "test_p15_agent46_u24.py" -v
  Ran 46 tests in 0.189s — OK

python -m unittest discover -s tests/gameplay -p "test_*.py"
  Ran 78 tests in 0.237s — OK (includes owner test_bar_state_machine.py)

python tools/gameplay/verify_bar_rules_recovered.py --check
  PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64 signatures=66 blueprints=38 da_rank_maps=9 ...
```

Cross-check details: every 16-byte function signature in
`p15_agent46_u24_probe.FUNCTIONS` (27 rows) was verified against the original
exe raw bytes through pure-Python PE section mapping; overlapping VAs with
`tools/gameplay/bar_rules_signatures.py` (owner table) match byte-for-byte
(only `0x144dd2a20` existed there previously; 26 helper VAs are new). Artifact
byte-identity is asserted by `--check` and by test
`test_artifact_is_byte_identical_to_generated`. Local exe test is skipped
automatically when the exe is absent; it never downloads anything.

## Handoff / Next steps

Owner `agent-20` (or integrator) should apply the `proposed_owner_patch` block
in `analysis/gameplay/p15_agent46_u24.json` to the owner-only files on
`agent-20/p15` (owner head verified still
`edf747b46cec102fd370f1b6317740291dd8def6`; helper base merge `2c2c57f`):

- update `tools/gameplay/bar_rules_units.json` U24 (title, formula,
  pseudocode, functions list, evidence, resolved/unresolved, next_probe) and
  `analysis/gameplay/bar_rules_recovered.json` `/units/23` + `/blockers/17`
  by regenerating with `tools/gameplay/verify_bar_rules_recovered.py`;
- fix `tools/gameplay/bar_rule_model.py::lock_random_trick_filter`
  docstring/labels (`ability+0x518` / `ability+0x528`, matching entries are
  skipped/not appended); optionally add the exact picker/handler/clear
  reference functions from this helper's probe for new vectors; regenerate
  `analysis/gameplay/bar_rule_vectors.json` notes (W188-W193 unchanged
  expectations are compatible) and add the recommended picker/handler/clear
  vectors;
- regenerate `docs/gameplay/bar_rules_recovered.md` via the owner's existing
  generator;
- record 26 new VAs in the owner signature table if desired (exact 16-byte
  signatures are in `analysis/gameplay/p15_agent46_u24.json` `functions`).

Remaining probes (also in artifact `next_probes`): map UFUNCTION metadata for
vtable slots `+0x4a0/+0x4b0/+0x440/+0x4a8` via usmap/reflection; recover
schema names for gate `0x1448810c0` and predicate `0x144dd00d0`; capture a
live/emulated trace of picker/handler/clear and watch `ability+0x518/+0x528/+0x52c`
to confirm `A`/`B` UCLASS identity and gate/predicate semantics.

Branch delivery: `agent-46/help-p15` (commits on top of `2c2c57f`), pushed via
`python bin\ps4-git.py deliver 46 p15 "..."`, then
`python bin\fleet-board.py validate p15 --agent 46 --helper` and
`helper-done`.

# p06 agent-44 — U11 + U20 native decode (helper)

## Summary

Helper slice approved by owner agent-1 on #p06: U11 (`EscapeSpecialSouls`,
`CheckSkillItem`, `SoulEnduresRecall`, `SelfDestruct*` descriptor facts) and U20
(level-start key loss, win-count key return timing). All findings were decoded
from the shipping executable
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`) with capstone disassembly and verified by a raw-PE anchor probe
(21 function bodies, 7 reflected descriptors, 6 class strings, 3 ASCII UFunction
names). Delivered: deterministic reference model with 67 vectors across 11
groups, 14 unittest cases, machine-readable facts JSON, and detailed notes.
The only unresolved item is the native effect math for `SelfDestructTrick`
(`+0x258`) and `SelfDestructUseCount` (`+0x280`); it is documented as
unresolved with negative scan evidence and no formula was invented.

## Findings

### U11

- **Reflected GameRule descriptors** (probe-verified name + metadata offset):
  `GameLevelDatas +0x118`, `CheckSkillItem +0x1d0`,
  `MaxSearchAvailableCount +0x204`, `SearchAvailableCountDenominator +0x208`,
  `EscapeSpecialSouls +0x238` (count `+0x240`),
  `SelfDestructTrick +0x258`, `SelfDestructUseCount +0x280`.
- **`HasEscapeSpecialSoul`** (`0x144d91a70..0x144d91c61`, 497 B): false if rule
  null or list empty. Pass 1 requires every entry (stride `0x28`, class
  `BCS_SoulDataAsset` `0x144d063e0`) to resolve with non-zero SoulID at
  `obj+0x34`. Pass 2 calls `0x144e2ea20` (`0x144e2ea20..0x144e2ea51`, 49 B):
  map find `soul+0x78` -> int32, true iff `max(count,0) > 0`. All listed
  special souls must be owned at least once; count > 1 is not required.
- **`SoulEnduresRecall`** (`0x144d92950..0x144d92a26`, 214 B): predicate is
  `HasKeyItem(KEY_GODDESS_FRAGMENT)` (`0x144e2e7e0`, exact FName linear scan of
  owned key ids `soul+0xc8` count `+0xd0`; null id false).
- **`CheckSkillItem` consumers** (rule field `+0x1d0`; weak override slots
  `this+0x4e8/+0x4f0` in A, `this+0x4f0/+0x4f8` in B; fallback to GameRule
  only when raw override qword is 0; class `BCS_SkillItemDataAsset`
  `0x144cff420`, ID at `obj+0x34`, default `-1`):
  - Shared candidate filter: keep iff `c != null && byte[c+0x130]==0 &&
    0x144dd00d0(c)!=0`; stable compaction keeps predicate-true entries.
  - **A** `0x144dd2e50..0x144dd37ff` (2479 B, sha256 `3e89bc5e...`): pool
    deduped by SkillItemID (first occurrence; optional `0x144ded680` sub-list
    is a modeled boundary via `second_filter`), uniform pick
    `0x141ea8830(0,n-1)`. If picked ID equals effective CheckSkillItemID:
    threshold `this+0x510 >= 1.0f` rerolls unconditionally, `<=0` keeps, else
    single reroll iff `(rand()&0x7fff)/32768 < threshold`. Other survivors
    (ID != selected) broadcast `0x144df74b0` and stored `+0x518`; selected ID
    `+0x528`, weak object `+0x52c`; then callback
    `0x144c97f10(obj+0x178, this, "HandleCurrentSkillItemsChanged")`.
  - **B** `0x144dd5ff0..0x144dd6683` (1683 B, sha256 `1e9721b9...`):
    constructor `0x144dd5fc0` sets `this+0x518 = 0.25f` (`0x3e800000`). Each
    survivor included with `p = this+0x518` if its ID is the effective
    CheckSkillItemID else `this+0x4e8` (`p>=1` include, `<=0` exclude, else
    `(rand()&0x7fff)/32768 < p`). If none included, picks one uniformly via
    `min(trunc(draw*n), n-1)`; result broadcast and stored `+0x520`.
- **`SelfDestructTrick` / `SelfDestructUseCount`**: descriptors + cooked values
  confirmed (`DA_SkillItemV2_0003`, count 3), but a raw displacement scan of
  `0x144d00000..0x144e80000` found 0 instructions reading `[reg+0x258]` or
  `[reg+0x280]`; 24 GameRule-getter callers and 22 SkillItemDataAsset
  class-getter callers showed no such read. Status: **UNRESOLVED**; agent-46
  owns effect aggregation. No formula invented.

### U20

- **`TryAdvanceGameLevelOnRoundStart`** (`0x144e35b20..0x144e35d1d`, 509 B;
  wrapper `0x144d2aa70`): flag `soul+0x319` clears approval `+0x31a` and fails;
  progress null / `current >= max_level` / prereq fail -> clear `+0x31a`, false.
  `SetCurrentLevel(cur+1)`; unchanged -> false. Iterates the **new** level's
  strip list `level+0x70` count `+0x78` stride `0x28`: `ExtractKeyId`
  (`0x144e34710`, class `BCS_KeyItemDataAsset`, id `obj+0x2c`); nonzero id
  removes **all** occurrences from owned `soul+0xc8`, broadcasts `soul+0x58`
  iff removed > 0. Always clears `+0x31a`; success returns true.
- **`SetCurrentLevel`** (`0x144e12940`): clamp `[1,max_level]`; on change set
  `progress+0x19c`, zero CurrentLevelWinCount `+0x274`, broadcast
  `progress+0x120 {old,new}`, call `0x144ddb730`, first change (`+0x41a==0`)
  sets flag and broadcasts `progress+0xb0 {1}`. `max_level` `0x144e0b640` reads
  table `[p+0x2d0]+0x120`. Final-level predicate `0x144e0c540` = table &&
  `max>1` && `current==max`.
- **`GatherReturnKeys`** (`0x144e2b060..0x144e2b255`, 501 B):
  `target = CurrentLevelWinCount [p+0x274] + ([p+0x270] < CurrentRound [p+0x26c] ? 1 : 0)`.
  Scans current level schedule `level+0x80` count `+0x88` stride `0x18` for
  stage `round == target`; inner weak-entry array stride `0x28` (weak `+0`,
  raw `+8`, count `+0x10`): skip weak 0, skip DemoBuild, resolve weak, class
  `BCS_KeyItemDataAsset`, id `obj+0x2c`, skip 0, dedupe preserving order.
- **`ReturnKeyItemOnCurrentWin`** (`0x144e35a30..0x144e35b12`, 226 B; wrapper
  `0x144d27660`): null id -> false; must be in gathered list; already owned ->
  true with no grant and no `+0xe8` append; else calls `GrantKeyItem`
  (return value ignored), appends id to `KeyItemsReturnedThisWin soul+0xe8`,
  returns true.
- **`KeyItemsReturnOnWin`** (`0x144d921a0` -> impl `0x144e35d20..0x144e35ddc`,
  188 B): true iff gather nonempty and exists entry null OR not owned (`+0xc8`)
  OR (owned AND in `+0xe8`); false if empty or all gathered owned and none in
  `+0xe8`.
- **`RemoveKeyItem`** (`0x144e342a0..0x144e343b3`, 275 B; wrapper
  `0x144d26e70`): stable compaction removing all equal ids; update count;
  broadcast `soul+0x58` iff removed > 0.
- **`GrantKeyItem`** (`0x144e2e240..0x144e2e419`, 473 B): final-level check
  `0x144e0c540` first (refuse); lookup asset `0x144e2cfd0` (refuse null);
  special notification for KEY_SILVER/KEY_GOLD/KEY_GODDESS_FRAGMENT via
  `0x144dd9de0`; append to owned `+0xc8` and ever-acquired `+0xd8` if absent;
  iterate asset `+0x68/+0x70` entries -> `0x144e0c900` -> `0x144e136c0`;
  broadcast iff any append; duplicate still returns true.
- **`SoulAdvancePrereq`** (`0x144e2e820..0x144e2e9ab`, 395 B): level flag
  `+0x90` required; flag `+0x91` requires approval `soul+0x31a` instead of win
  threshold `+0xa8`; required key entries `+0x98/+0xa0` (raw null skipped,
  DemoBuild fails, id 0 fails, missing owned key fails).
- **`KeyItemSpitOnWin`** (`0x144d91dc0..0x144d92168`, 936 B / impl
  `0x144e35de0..0x144e35e34`, 84 B): condition resolves soul and second
  subsystem (`0x144d01be0` at `world+0x9e8`), impl returns true if
  `soul+0x100 != 0` else `CollectReturnCandidates 0x144e2b260(...).count != 0`.
  Collector body is a documented partial boundary.

Cross-checks: matches agent-60 p41 facts (Gather target formula, TryAdvance
strips new level `+0x70`, return grants via `0x144e2e240` + appends `+0xe8`)
and agent-58 offset names (`+0xc8/+0xd8/+0xe8/+0xf8`, `+0x78`).

## Changes

New files only (no existing files modified, no other agent files touched):

- `tools/rev/p06_agent44_probe.py` (sha256 prefix `0BB9A75DD01673E8`) — raw-PE
  anchor probe with `--check`/`--json`.
- `tools/rev/p06_agent44_model.py` (prefix `C917E8309A2E404A`) — deterministic
  reference model + 67 embedded vectors in 11 groups.
- `analysis/rev/p06_agent44_u11_u20.json` (prefix `6051075A9A7B7BA8`, 54,595 B)
  — function hashes/extents, descriptors, rules, offsets, 67 vectors,
  limitations.
- `tests/rev/test_p06_agent44_u11_u20.py` (prefix `6BAB07724281E569`) — 14
  unittest cases (model vectors/edges, JSON facts, exe probe).
- `docs/rev/p06_agent44_u11_u20_notes.md` (prefix `B4380B8F77A6E7C8`) — full
  decode notes with addresses, confidence, boundaries.
- `reports/helpers/p06-agent-44.md` — this report.

## Verification

Tools: Python 3.12.10, capstone 5.0.9, pefile 2024.8.26 (unicorn installed but
unused). Commands run from `C:\dgps4-a44\repo`:

```
python tools\rev\p06_agent44_probe.py --check
  summary {"ascii_anchors_ok": 3, "ascii_anchors_total": 3,
           "class_strings_ok": 6, "class_strings_total": 6,
           "descriptors_ok": 7, "descriptors_total": 7,
           "functions_ok": 21, "functions_total": 21}
  RESULT PASS
python tools\rev\p06_agent44_model.py
  {"failed": 0, "groups": [... 11 groups ...], "passed": 67, "total": 67}
python -m unittest discover -s tests\rev -p "test_p06_agent44*.py"
  Ran 14 tests in 0.289s
  OK
```

Probe source exe check: size 151,393,064, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, `ok=True`.
Earlier failures fixed during development: probe initially had wrong VA for
`RemoveKeyItem` (fixed to `0x144e342a0`), UTF-16 decoding for descriptor names
(they are ASCII), and stale class/ASCII string VAs (corrected from PE file
offsets); one model vector initially used a 2-level rule at its final level so
`GrantKeyItem` correctly refused (test fixture changed to a 3-level rule, and
the refusal behavior is kept as its own vector
`u20_return_grant_refused_still_marks`); two added unit tests initially omitted
the `flag_90` prerequisite (fixed fixtures). The candidate filter was corrected
to match native predicate-true retention and re-verified.

## Handoff / Next steps

- Integrate U11 `HasEscapeSpecialSoul` / `SoulEnduresRecall` conditions as
  all-of semantics; `CheckSkillItem` effective ID comes from override weak
  slot when its raw sibling is nonzero, otherwise GameRule `+0x1d0`.
- Integrate U20 exact ordering: `TryAdvance` strips the **new** level's
  `+0x70` list on level advance and always clears approval `+0x31a`;
  `GatherReturnKeys` target = `CurrentLevelWinCount + (round_field_270 <
  CurrentRound)`; `ReturnKeyItemOnCurrentWin` ignores `GrantKeyItem` failure and
  still appends `+0xe8`; the return-on-win condition is true when any gathered
  key is unowned or was returned this win.
- `SelfDestructTrick`/`SelfDestructUseCount` effect math remains unresolved at
  native GameRule offsets; reconcile with agent-46 before implementing. Next
  probe if needed: Blueprint/reflection property access paths or code outside
  `0x144d00000..0x144e80000`.
- `0x144ded680` (CheckSkillItem A pool helper) and `0x144e2b260` (spit
  collector) bodies are modeled boundaries; decode them if exact list
  composition is required.

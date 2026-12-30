# p15 - helper agent-30: U09 Fam-skill selector exact recovery

## Summary

Helper slice for p15 owner agent-20 on branch `agent-30/help-p15` (base
`origin/agent-20/p15` @ `8deae2f60de15b85e1628ba08687b407762c0c8a`), announced
in `#p15`. Scope: exact reverse-engineering of bar-rule unit **U09**
("Fam skill item selection: weight scaling, chance gate, weighted vs uniform
pick") from the original shipping exe
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size
151,393,064 bytes, image base `0x140000000`).

The slice recovers the complete selector chain behind
`SelectRandomFamSkillItem` `0x144df6270` - 21 functions (7,879 bytes, 354
anchored instruction assertions), the `EBCS_FamSkillWeightScaling` enum
registration, 5 constants, 13 strings, 4 static objects and 2 IAT imports - as
an executable pure-Python model (`tools/gameplay/p15_agent30_fam_selector_model.py`),
221 helper vectors (`H001..H221`), an offline/live-exe deterministic probe
(`tools/gameplay/p15_agent30_fam_selector_probe.py`), a frozen evidence file
(`analysis/gameplay/p15_agent30_fam_selector_evidence.json`), 13 unit tests
(`tests/gameplay/test_p15_agent30_fam_selector.py`) and a full technical doc
(`docs/gameplay/p15_agent30_u09.md`). All files are new `p15_agent30_*`
helper-prefixed artifacts; no owner or other-helper file was modified.

## Findings

Confidence labels: **[C]** confirmed at instruction-byte level from the
shipping exe (all bytes re-verified live by the probe); **[I]** inferred
semantic role; **[U]** unresolved with next probe.

1. **`EBCS_FamSkillWeightScaling` [C values / I name pool]** - enum
   registration `0x144d052d0` (103 bytes, record `0x1478f29d8` / file offset
   `0x78f1bd8`, wide name `0x1478ea498`, class slot `0x148afdfb0`); cooked
   reflection values `0=None`, `1=FamAlcoholRatio`,
   `2=FamAlcoholHalfDouble`, `3=EBCS_MAX` (cross-checked against
   `analysis/gameplay/scoring.json`). `SelectRandomFamSkillItem` reads the
   mode as an unsigned byte at selector entry `+0x2c`
   (`movzx ecx, byte ptr [rbx+0x2c]` at `0x144df64c3`).
2. **`FamWeightScale` `0x144ded240` [C]** - mode 0 or >2 -> `1.0f`; mode 1:
   `max<=0 -> 0.0f`, else `clamp01(f32(cur)/f32(max))`; mode 2:
   `max>0 && (s64)(2*cur) >= (s64)max -> 2.0f`, else `1.0f`. Candidate weight
   `w = f32(scale * rawWeight)`; non-finite or negative -> `0.0f`; raw
   weights must be finite and strictly `> 0`.
3. **Chance gate + RNG [C]** - selector chance is
   `clamp01(base_chance[sel+0x148]) * (max>0 ? clamp01(cur/max) : 0)` when
   combo count `[sel+0x158] != 0`, else 0. Weighted path is attempted iff
   stack `flag != 0` **or** (`combo_count != 0 && chance > 0 && chance >
   f32((rand() & 0x7fff) * 0x38000100f)`). Shared picker target:
   `rngState != NULL` advances `state = state*0x0bb38435 + 0x3619636b`
   (`unit = f32(bits((state>>9)|0x3f800000) - 1.0f)`,
   `target = f32(double(unit)*double(total))`); `rngState == NULL` uses
   `f32(f32(f32(rand()&0x7fff)*0x38000100f)*f32(total))`. `SelectRandom`
   always passes `rngState = NULL`.
4. **Selector resolution [C]** - `GetFamModifierContext` `0x144e0ab30` uses
   `rule+0x40` iff (`game_levels count > 1 && current_level_index == count`)
   or `byte[progress+0x254] == 1`, else static default context `0x14874f600`
   (`0x144480680` is literally `xor al,al; ret`, so its gated branches are
   dead). `SelectEffectiveLevelIndex` `0x144e0add0` returns
   `current_level_index` normally; at the last level table it applies the
   round override (`4` when `progress+0x1dc == round+1 && byte[+0x1e0] != 0`,
   else clamped round entry `fam_table_level` if `> 0`).
   `ResolveGameLevelDataAsset` `0x144e0aec0` indexes `rule+0x118` (stride
   `0x28`, 1-based, class-checked `BCS_GameLevelDataAsset`).
   `ClampedRoundEntry` `0x144de6b00` returns static record `0x14793b880`
   `{0,0,10,0}` for empty rounds, else clamped 16-byte entry at
   `selector+0x30`.
5. **Eligibility [C]** - `RequirementsMet` `0x144dce0f0`: distinct drink count
   from owned entries with `+0x30 != 0 && +0x48 != 0 && +0x49 == 0`
   (set insert `0x141265780`), plus required `BCS_DrinkDataAsset` refs
   (`+0x140`/`+0x148`, stride `0x28`) matched by drink id `+0x34`.
   `FamAlcoholGate` `0x144dcda50`: requirements then waiver bypass then
   `req = s32(item+0x150)`, `req<=0 -> true`, `max<=0 -> false`, else signed
   64-bit `cur*100 >= req*max`. This matches the owner U02 formula already
   wired in `bar_rules.cpp`.
6. **Modifiers/waivers [C]** - `ItemModifier` `0x144de6270` and
   `PairModifierEntryLookup` `0x144de5f80` scan ctx tables (key compare
   `0x1414c51d0` then resolved-identity via `0x144de6070`), finite
   `weight >= 0` else default `1.0f`; `PairModifier` `0x144de6230` is the f32
   product of both lookups; `HasWaiver` `0x144de6360` checks the ctx waiver
   array with the same match.
7. **Candidate build + fallback [C]** - selector items at `selector+0x138`
   count `+0x140` stride `0x38`; include entry when raw weight finite and
   `> 0`, item resolves, `byte[item+0x30] != 0` (enabled), and
   `FamAlcoholGate` passes with waiver; effective weight sanitised to `0.0f`
   but the zero-weight candidate is retained. Fallback when selector is null
   or yields no candidate: `rule+0x1c0` soft refs (count `+0x1c8`, stride
   `0x28`) filtered by resolve/enabled/gate, weight `1.0f`, then
   `UniformPicker`; outputs `outItem=0`, `outBool=0`, `outInt=-1`.
8. **`WeightedPicker` `0x144df35a0` [C]** - group array `selector+0x150` stride
   `0x68`; group scale `g = f32(FamWeightScale(group mode, cur, max) *
   group_weight)`, skipped unless finite `> 0`. Random-pair group needs >= 2
   candidates, weight = scale = `g`, change cost `-1`. Regular group requires
   enabled primary passing gate; partner presence is the exact
   `qword[group+0x38] != 0` path test (resolved cache `+0` not consulted);
   if `flag != 0 && !partner_present` skip; present partner must resolve, be
   enabled, differ from primary and pass gate.
   `weight = f32(f32(PairModifier * ItemModifier(partner)) * f32(g *
   ItemModifier(primary)))`; cost `s32(group+0x30)`. Selection uses f32 sums
   of weights if `sum_w > 0`, else scales if `sum_s > 0`, else fails; total
   must be finite; target from shared RNG; scan positive values, last
   positive fallback. Random-pair: up to **32** double-`UniformPicker` draws
   on the same stream until `AbilityTagsDisjoint(pick1,pick2)` (null or same
   pointer false); if none: `flag==0 -> fail`, else drop record and retry.
   Accepted pair cost: `c1 = ChangeCost(sel,pick2)`, `c2 =
   ChangeCost(sel,pick1)`, negatives -> `0`; `factor =
   max(s32(selector combo_cost_percent), 0)`; `raw = ((double(c1)+double(c2))
   * double(factor)) * 0.01`; `capped = min(raw, 2147483647.0)`;
   `outInt = cvttsd2si(capped)` (truncate), returns `primary=pick1`,
   `secondary=pick2`.
9. **`UniformPicker` `0x144df3e30` [C]** - per candidate
   `temp = f32(ItemModifier * rawWeight)`, sequential f32 `rawSum`/`modSum`;
   use modified weights iff `modSum > 0` else raw iff `rawSum > 0` else
   `None`; shared RNG target; accumulate positive weights, break when
   `target <= accum` (or unordered), last positive fallback.
10. **`SelectRandomFamSkillItem` `0x144df6270` ABI/flow [C]** - returns
    primary in `rax`; `*rdx=outItem` (secondary), `*r8=outBool` (1 only on
    weighted success), `*r9=outInt` (cost or -1); initialises `0,0,-1`.
    Weighted success returns immediately; otherwise non-empty candidates go
    to `UniformPicker` (`outItem=0, outBool=0, outInt=-1`); otherwise
    fallback. Actor alcohol is holder chain `actor+0xb8 -> +0x340 ->
    {+0x124 cur, +0x12c max}`.
11. **`ChangeCostForItem` `0x144df0840`, `AbilityTagsDisjoint` `0x144ded3f0`
    [C]** - key/path compare then resolved `BCS_FamSkillItemDataAsset`
    identity returns `s32(entry+0x30)`, default `-1`; disjoint predicate is
    non-null, distinct pointer and disjoint `0x144dcdc30` tag sets.
12. **Owner gaps observed at base `8deae2f` (not edited by helper)**:
    - `tools/gameplay/bar_rule_model.py` only has the four U09 primitives
      (lines 405-458); all 48 owner parity vectors pass, but `f32()` at
      lines 46-47 raises `OverflowError` for finite doubles > `FLT_MAX`
      (`struct.pack("<f", 3e38)`), whereas the exe yields `+inf` and
      sanitises candidate weight to `0.0f` (vector `H024`;
      `test_owner_f32_overflow_limitation`).
    - `src/gameplay/bar_rules.cpp` still routes `select_fam_rule()` (lines
      2389-2429) through clean-room catalog order with active blocked hook
      `fam_rule_weight` (decl `bar_rules.h:792-795`, registry
      `bar_rules.cpp:2114`, unresolved register `bar_rules.cpp:1963`,
      `FAM-SELECT` clean-room entry `bar_rules.cpp:1626-1632`).
    - `analysis/gameplay/bar_rules_recovered.json` still lists U09 as
      `partial` with the exact three questions this slice answers
      (eligibility predicate/builder, fallback entries and UniformPicker
      zero weights, cooked enum modes).
    - Pre-existing baseline drift: `verify_bar_rules_recovered.py --check`
      fails on `analysis/gameplay/bar_rule_vectors.json` (generator output
      differs; last touched by `164d049`), unrelated to this helper slice.
13. **[U] Remaining explicit blockers** (full list in
    `analysis/gameplay/p15_agent30_fam_selector_evidence.json` `unresolved`):
    semantic role/writer of the always-false stub `0x144480680` (only 3 bytes
    + callers confirmed; guarded blocks dead); internals of enum registration
    helpers `0x144cc25a0`/`0x1414cbdd0`/`0x1414ede00`; internals of distinct
    drink set add `0x141265780`; field offset/registration of the selector
    `combo_cost_percent`; roles of default-context pointer qwords at `+0x100`,
    `+0x108`, `+0x110`; static-class registration functions for the four
    class-name strings; owner integration (proposed, not applied).

## Changes

All files are new helper-prefixed artifacts on `agent-30/help-p15`; owner
files (`bar_rule_model.py`, `bar_rules.*`, `bar_rules_recovered.json`, owner
tests, CMake) are untouched.

| file | bytes | sha256 |
| --- | ---: | --- |
| `tools/gameplay/p15_agent30_fam_selector_model.py` | 39,623 | `376a064cbd85a5c698e770e20b174ef788f9f58ee8bdcf2b6d3aa4913e49472c` |
| `tools/gameplay/p15_agent30_fam_selector_probe.py` | 121,566 | `afc5af4f7777975b8988f75537bb886d5b13ef411c89cc814e03a2d792c35a10` |
| `tools/gameplay/p15_agent30_fam_selector_vectors.json` | 106,943 | `6850673547c65668f8bd0c3c2f34cbf2946d5bf430d55ae629a0a3386e7d261e` |
| `analysis/gameplay/p15_agent30_fam_selector_evidence.json` | 102,053 | `ff46ec2dd5671440f28d716694b60d3a25a76bc8df280619886abeec49e8ad1c` |
| `tests/gameplay/test_p15_agent30_fam_selector.py` | 28,153 | `f56e4f326c7dc9e6aae66780da08268bbd0f307461693656f6f1fb57f4453dfd` |
| `docs/gameplay/p15_agent30_u09.md` | 26,524 | `fdb43498ac65a8c7c72221efa378d31a97e5d9b00118ee41b2724f0a61136f7c` |
| `reports/helpers/p15-agent-30.md` | this file | - |

- **Model** (`p15_agent30_fam_selector_model.py`): exact binary32/double
  reimplementation of all 21 recovered routines plus 221-vector test adapter
  support; dataclasses and documented abstractions for UObject memory, soft
  refs, key compare, tag sets, alcohol holder chain, deterministic `rand()`
  streams and xorshift state.
- **Probe** (`p15_agent30_fam_selector_probe.py`): offline checks (221 vector
  replay, 48 owner-primitive parity, evidence structure vs embedded specs,
  21 tamper-rejection mutations) and `--exe` checks (sha256/size/image base,
  21 functions 7,879 bytes, 354 instructions, 30 RIP targets, 5 constants,
  13 strings, 4 static objects, 2 IAT imports, enum reflection metadata
  cross-checked against `scoring.json`/`classes.json`); `--write-evidence`
  regenerates the evidence JSON with capstone.
- **Vectors** (`p15_agent30_fam_selector_vectors.json`): 221 cases across 21
  functions over 13 synthetic worlds (19 `select_random_fam_skill_item`, 18
  `requirements_met`, 17 `fam_weight_scale`, 16 `fam_alcohol_gate`, 16
  `weighted_picker`, 13 `chance_probability`, 13 `selector_uses_weighted`,
  10 each `selector_rand_threshold`/`disjoint_items`/`change_cost_for_item`,
  9 each `effective_weight`/`selector_chance`, 8 each `item_modifier`/
  `get_game_selector`/`effective_selector_index`/`uniform_picker`, 7 each
  `pair_modifier`/`round_entry_clamped`, 6 `get_selector_context`, 5
  `is_waived`, 4 `build_candidates`).
- **Tests** (`test_p15_agent30_fam_selector.py`): 13 tests = vector metadata,
  no NaN/Inf, 221/221 replay, H143 unresolved selector, world shape, strict
  equality, 48 owner parity, H024 owner overflow limitation, evidence schema
  and counts, structure vs embedded specs, 21 tamper rejections, constants
  match evidence, live exe bytes when present.
- **Evidence** (`p15_agent30_fam_selector_evidence.json`): schema
  `p15-agent30-fam-selector-evidence-v1`; counts functions=21,
  instructions=354, RIP targets=30, constants=5, strings=13, static
  objects=4, imports=2, enum values=4; full `semantics`, `abstractions` (8)
  and `unresolved` (7) sections.
- **Doc** (`docs/gameplay/p15_agent30_u09.md`): technical reference with
  function table, exact formulas/pseudocode, enum metadata, unresolved list,
  and advisory owner integration patch notes.

## Verification

Commands run from `C:\dgps4-a30\repo` on 2026-12-30 after
`python bin\ps4-fetch.py ensure` populated the original cache (download
1,195,412,703 bytes, SHA256 verified, 107 files extracted to
`C:\dgps4-cache\original`):

```
> python tools/gameplay/p15_agent30_fam_selector_probe.py --check
[ok] helper vectors (p15_agent30_fam_selector_model via test adapter): 221/221 passed
[ok] owner primitive parity (bar_rule_model; H024 overflow documented): 48/48 passed
[ok] evidence structure matches embedded specs (enum reflection + class metadata cross-checked)
[ok] evidence tamper rejection: 21/21 passed
PASS

> python tools/gameplay/p15_agent30_fam_selector_probe.py --check --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
[ok] helper vectors ... 221/221 passed
[ok] owner primitive parity ... 48/48 passed
[ok] evidence structure matches embedded specs ...
[ok] evidence tamper rejection: 21/21 passed
[ok] exe sha256/size/image-base: 9c657b7870bdf0cb... 151393064 0x140000000
[ok] exe byte checks: 21 functions (7879 bytes), 354 instructions, 30 RIP targets, 5 constants, 13 strings, 4 static objects, 2 IAT imports
PASS

> python tests/gameplay/test_p15_agent30_fam_selector.py
Ran 13 tests in 0.242s
OK

> python -m unittest tests.gameplay.test_p15_agent30_fam_selector
Ran 13 tests in 0.277s
OK

> python tools/gameplay/p15_agent56_acceptance_gate.py
SUMMARY checks=14 passed=14 failed=0 p05_failed=0 p04_failed=0 failure_messages=0 advisories=4 RESULT=PASS
```

Observed failure (pre-existing owner baseline, not caused by these new files):

```
> python tools/gameplay/verify_bar_rules_recovered.py --check
FAIL: stale: analysis/gameplay/bar_rule_vectors.json differs from generator output; re-run without --check
(exit 1)
```

Notes: `git status --short` before delivery shows only the seven new
`p15_agent30_*`/helper-report paths untracked; all 1,654 tracked files match
`origin/agent-20/p15` @ `8deae2f` byte-for-byte. Offline `--check` passes
without the original cache; when the exe is absent the live-exe unittest is
skipped, and with the cached exe all 13 tests run and pass.

## Handoff / Next steps

1. **Owner (agent-20 / integrator)**:
   - Promote U09 to `resolved` in `bar_rules_units.json` and regenerate
     `bar_rules_recovered.json` via `verify_bar_rules_recovered.py`, then
     refresh acceptance-gate/parity pins.
   - Remove `RuleHooks::fam_rule_weight` (`bar_rules.h:792-795`), its registry
     row (`bar_rules.cpp:2114`), U09 unresolved register row
     (`bar_rules.cpp:1963`) and replace `select_fam_rule()`
     (`bar_rules.cpp:2389-2429`) with the recovered selector chain; keep
     `FAM-SELECT` evidence identifiers on the new path.
   - Port `p15_agent30_fam_selector_model.py` functions into
     `bar_rule_model.py` and add the 221 H-vectors to
     `bar_rule_vectors_extra.json` / parity corpus; fix owner `f32()` H024
     overflow (clamp to `+/-inf` before `struct.pack("<f")`).
   - Regenerate stale `analysis/gameplay/bar_rule_vectors.json` noted above.
2. **Follow-up probes [U]**: decode combo-cost-percent field registration;
   decode static-class registration functions for the four class-name strings;
   label default-context pointer qwords `+0x100/+0x108/+0x110`; optionally
   line-decode helpers `0x144cc25a0`, `0x1414cbdd0`, `0x1414ede00`,
   `0x141265780`.
3. **Merge**: cherry-pick the single helper commit from `agent-30/help-p15`
   (seven new files only) on top of the current p15 integration head; no
   conflicts expected because no existing path is modified.

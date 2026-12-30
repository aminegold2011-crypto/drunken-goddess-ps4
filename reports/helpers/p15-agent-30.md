# p15 — agent-30 helper report: U09 Fam skill item selection chain

## Summary

Helper slice delivered on branch `agent-30/help-p15` (based on
`origin/agent-20/p15` @ `8deae2f`; owner p15 completion `164d049`). Scope was
the unclaimed p04 **U09** residual cluster: `SelectRandomFamSkillItem`
(`0x144df6270`), `WeightedPicker` (`0x144df35a0`), `UniformPicker`
(`0x144df3e30`), `FamWeightScale` (`0x144ded240`), `FamAlcoholGate`
(`0x144dcda50`), selector eligibility/fallback and the
`EBCS_FamSkillWeightScaling` enum mapping.

All delivered files are new helper-only files; no owner or other-helper file
was edited. The complete traceable write-up with proposed owner patch is in
`docs/gameplay/p15_agent30_u09.md`.

Original exe: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size `151,393,064`, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`.

## Findings

### Enum `EBCS_FamSkillWeightScaling`

- `scoring.json` `/confirmed/enums/EBCS_FamSkillWeightScaling` and
  `classes.json` `types[22]` agree: `0=None`, `1=FamAlcoholRatio`,
  `2=FamAlcoholHalfDouble`, `3=EBCS_MAX`.
- Reflection registration function `0x144d052d0` (103 bytes, `ret` at
  `0x144d05336`) uses wide enum name `0x1478ea498` and class slot
  `0x148afdfb0`; record at VA `0x1478f29d8` (file offset `0x78f1bd8`, 40 bytes,
  sha256 `883b989869914a38519cdb95a4df70c616807cb97cdf8ed26c6e0cdd109376a1`)
  contains qwords `[0x144d052d0, 0x1478ea498, 0x148afdfb0, 0, 0]`.
- ASCII display-name strings verified at `0x1478ea368` (`...::None`),
  `0x1478ea390` (`...::FamAlcoholRatio`), `0x1478ea3c0`
  (`...::FamAlcoholHalfDouble`), `0x1478ea460` (type name); no ASCII
  `EBCS_MAX` string exists in the image.
- `0x148afdfb0`/`0x148afdfb8` are uninitialized `.data` slots; the probe maps
  VAs with `rsize` only so they are never raw-read and are verified solely as
  RIP-relative instruction targets.
- Selector mode byte is read with `movzx ecx, byte ptr [rbx+0x2c]` at
  `0x144df64c3` and passed to `FamWeightScale` at `0x144df64cd`.

### Recovered function inventory (21 functions, 7,879 bytes)

Every function was verified linearly gap-free with exact instruction count,
last instruction, trailing `0xCC` fill (except `ModifierEntryResolveHelper`
ending exactly at its `ret`), `first16` and sha256 over the full range.

| Function | VA–end | Size | Insns |
|---|---|---:|---:|
| `EnumRegistration` | `0x144d052d0–0x144d05337` | 103 | 23 |
| `FamAlcoholGate` | `0x144dcda50–0x144dcdac0` | 112 | 34 |
| `RequirementsMet` | `0x144dce0f0–0x144dce340` | 592 | 160 |
| `PairModifierEntryLookup` | `0x144de5f80–0x144de6070` | 240 | 63 |
| `ModifierEntryResolveHelper` | `0x144de6070–0x144de61c0` | 336 | 97 |
| `DefaultFamModifierContext` | `0x144de61c0–0x144de6230` | 112 | 20 |
| `PairModifier` | `0x144de6230–0x144de6270` | 64 | 17 |
| `ItemModifier` | `0x144de6270–0x144de6360` | 240 | 62 |
| `HasWaiver` | `0x144de6360–0x144de6440` | 224 | 61 |
| `ClampedRoundEntry` | `0x144de6b00–0x144de6b40` | 64 | 18 |
| `FamWeightScale` | `0x144ded240–0x144ded2b0` | 112 | 33 |
| `AbilityTagsDisjoint` | `0x144ded3f0–0x144ded680` | 656 | 172 |
| `ChangeCostForItem` | `0x144df0840–0x144df0940` | 256 | 71 |
| `FindPlayerProgress` | `0x144df17e0–0x144df1890` | 176 | 53 |
| `ResolveFamSkillItemSoftRef` | `0x144df2960–0x144df29e0` | 128 | 39 |
| `WeightedPicker` | `0x144df35a0–0x144df3c80` | 1760 | 433 |
| `UniformPicker` | `0x144df3e30–0x144df40b0` | 640 | 159 |
| `SelectRandomFamSkillItem` | `0x144df6270–0x144df6850` | 1504 | 359 |
| `GetFamModifierContext` | `0x144e0ab30–0x144e0abb0` | 128 | 34 |
| `SelectEffectiveLevelIndex` | `0x144e0add0–0x144e0aec0` | 240 | 61 |
| `ResolveGameLevelDataAsset` | `0x144e0aec0–0x144e0af80` | 192 | 51 |

### Confirmed mechanics (details and exact anchors in the doc/evidence)

- `FamWeightScale 0x144ded240`: mode 0/unknown → `1.0f`; mode 1: `max<=0` →
  `0.0f` else clamp01(f32(cur)/f32(max)); mode 2: `max>0 && (s64)(2*cur) >=
  max` → `2.0f` else `1.0f`.
- `Selector chance`: requires combo count `[sel+0x158] != 0` for the chance
  path (not for the arg5 bypass); `c = clamp01(selector+0x148)`,
  `ratio = max>0 ? clamp01(f32(cur)/f32(max)) : 0`, `chance = f32(ratio * c)`;
  weighted iff `flag != 0` OR (`chance > 0` and `chance > f32((rand()&0x7fff)
  * f32(0x38000100))`). Constants: `1.0f` `0x146926338`, `2.0f` `0x146952df8`,
  `0x38000100` `0x146952cb4`, `0.01` double `0x146952d78`, `2147483647.0`
  double `0x14695a190`.
- Candidate build (`selector+0x138/+0x140`, entry stride `0x38`): raw weight
  `+0x28` must be finite and `>0`; item resolved by `0x144df2960` class check,
  enabled byte `+0x30 != 0`, `FamAlcoholGate` with `HasWaiver`; effective
  weight `f32(scale * raw)`; non-finite or `<0` entries stay in the candidate
  array with weight `0.0f` (`-0.0` canonicalized to `+0.0`).
- `SelectRandomFamSkillItem`: zeroes `*outItem=0`, `*outBool=0`, `*outInt=-1`;
  actor fam alcohol chain `+0xb8 -> +0x340 -> {+0x124 cur, +0x12c max}`;
  selector chosen via `SelectEffectiveLevelIndex 0x144e0add0` then
  `ResolveGameLevelDataAsset 0x144e0aec0`. Weighted attempt uses
  `WeightedPicker` with `rngState=NULL`; on success returns its primary and
  writes `outItem=secondary`, `outBool=1`, `outInt=weighted outInt`. On failed
  weighted attempt, candidate count zero → fallback, else `UniformPicker`
  with `rngState=NULL`, returning primary with `outItem=0,outBool=0,outInt=-1`.
  Fallback scans `rule=actor+0x2d0`, `rule+0x1c0` soft refs / count `+0x1c8`
  stride `0x28`, filters resolved enabled items through `FamAlcoholGate` with
  waiver, weight `1.0f`, runs `UniformPicker` (rngState=NULL), returns selected
  item or NULL with `outItem=0,outBool=0,outInt=-1`.
- `WeightedPicker 0x144df35a0`: selector combo groups `sel+0x150`, count
  `s32[sel+0x158]` (must be `>0`), stride `0x68`; confirmed group offsets:
  `+0x00` random-pair byte, `+0x08` primary soft ref, `+0x30` partner soft ref
  (path qword `+0x38`), `+0x58` weight f32, `+0x5c` scaling mode byte, `+0x60`
  change cost s32. `g = f32(FamWeightScale * weight)`, skip unless finite and
  `>0`. Random-pair group requires ≥2 candidates and adds record
  `{random_pair, weight=g, scale=g, change_cost=-1}`. Normal group requires
  primary resolve/enabled/gate, skips when `flag != 0 && [group+0x38]==0`;
  partner present iff `[group+0x38]!=0`, and if present must resolve, be
  enabled, differ from primary, and pass gate; weight `= f32(f32(pair_mod *
  sec_mod) * f32(g * prim_mod))`. Sums weights and scales sequentially f32;
  use weights iff `sumW>0`, else scales iff `sumS>0`; total must be finite.
  Shared RNG target: state path `state = state*0x0bb38435 + 0x3619636b`,
  `unit = f32(bits_to_f32((state>>9)|0x3f800000) - 1.0f)`,
  `target = f32(double(unit)*double(total))`; NULL-state path
  `r = rand()&0x7fff`, `target = f32(f32(f32(r)*0x38000100f)*total)`.
  Scan skips `!(val>0)`, f32-accumulates, remembers last positive, stops when
  `!(target>accum)`.
  Random-pair record: up to 32 attempts of two `UniformPicker` draws accepted
  when `AbilityTagsDisjoint`; on exhaustion `flag==0` fails, else deletes the
  record and retries selection. Accepted pair cost:
  `c1=ChangeCost(sel,pick2)`, `c2=ChangeCost(sel,pick1)`, negatives → 0,
  `factor = max(s32[sel+0x14c],0)`, `raw = ((double(c1)+double(c2)) *
  double(factor)) * 0.01`, cap `min(raw, 2147483647.0)`, `cvttsd2si`
  truncates toward zero. Success writes `outPrimary=pick1`,
  `outSecondary=pick2`, `outInt=cost`, `bl=1`.
- `UniformPicker 0x144df3e30`: empty → NULL; per candidate
  `rawSum += f32(weight)`, `t = f32(ItemModifier(ctx,item)*f32(weight))`,
  `modSum += t`; choose modified iff `modSum>0`, else raw iff `rawSum>0`,
  else NULL; target via shared RNG block; scan positive weights, accumulate,
  return last chosen (NULL if none).
- Eligibility: `RequirementsMet 0x144dce0f0` NULL → false; `spec=s32[item+0x138]`
  required special-drink count, required refs `item+0x140` count `+0x148`
  stride `0x28`; spec<=0 and no required refs → true; spec>0 counts distinct
  `s32[owned+0x34]` among non-null owned entries with byte `+0x30!=0`,
  `+0x48!=0`, `+0x49==0` (insert helper `0x141265780`), fails if count<spec;
  each required drink soft ref must resolve to `BCS_DrinkDataAsset`
  (`StaticClass 0x144cecea0`) and match some non-null owned entry's `+0x34`
  id. `FamAlcoholGate 0x144dcda50`: requirements false → false; waiver → true;
  `req=s32[item+0x150]<=0` → true; `max<=0` → false; else
  `(s64)(cur*100) >= (s64)(req*max)`.
- Modifiers/waiver: `ItemModifier 0x144de6270` and
  `PairModifierEntryLookup 0x144de5f80` first-match lookup by key compare
  (`0x1414c51d0`) or resolved-object identity (`ModifierEntryResolveHelper
  0x144de6070`), weight validated with `_finite` (IAT `0x1468f2910`,
  DLL `api-ms-win-crt-math-l1-1-0.dll`, hint 41) and `>=0`, else default
  `1.0f`; `PairModifier 0x144de6230 = f32(lookup(a)*lookup(b))`;
  `HasWaiver 0x144de6360` membership over waiver array.
- Selector helpers: `GetFamModifierContext 0x144e0ab30` returns rule+0x40
  context iff rule non-null and ((game_levels count>1 and current idx==count)
  or `byte[progress+0x254]==1`), else tail-jumps `DefaultFamModifierContext
  0x144de61c0` → static `0x14874f600`. The always-false stub
  `0x144480680` (`32 c0 c3`) makes the `al`-tested early branches dead.
  `SelectEffectiveLevelIndex 0x144e0add0`: normal `s32[progress+0x19c]`; when
  rule non-null, count>1, idx==count: round override `4` if
  `s32[progress+0x1dc]==roundOneBased && byte[progress+0x1e0]!=0`, else
  `ResolveGameLevelDataAsset(progress,idx)` → `ClampedRoundEntry` → return
  `s32[entry+4]` if `>0`; otherwise idx. `ResolveGameLevelDataAsset
  0x144e0aec0`: one-based index into `rule+0x118` array (count `rule+0x120`,
  stride `0x28`), resolves soft ref and checks `BCS_GameLevelDataAsset`
  (`StaticClass 0x144d0c0f0`). `ClampedRoundEntry 0x144de6b00`: count
  `s32[selector+0x38]`; 0 → static `0x14793b880` `{0,0,10,0}`; else signed
  32-bit clamp steps returning `selector+0x30 + idx*0x10`.
- `ChangeCostForItem 0x144df0840`: null selector/item → -1; entry stride
  `0x38`, key compare `0x1414c51d0(entry+8,itemKey)` or resolved identity
  after `BCS_FamSkillItemDataAsset` class check (`StaticClass 0x144cfc2d0`) →
  `s32[entry+0x30]`, default -1. `AbilityTagsDisjoint 0x144ded3f0`: null or
  same pointer → false, else tag-set disjoint test via `0x144dcdc30` and
  `0x141149f80`.
- IAT `rand` slot `0x1468f2e28`: `api-ms-win-crt-utility-l1-1-0.dll`, hint 27,
  name at `0x14862b122`; called from `0x144df65d9`, `0x144df3a0f`,
  `0x144df3fdd`.
- Static default context `0x14874f600` sha256
  `a1ef2f41d03213400a607f979a8526496aef901ce6bb67d0eea357449bfe7c41`
  (0x120 bytes; seven 1.0f at +0x30..+0x48; +0x58=14, +0x8c=128,
  +0x90=0xffffffff, +0xdc=128, +0xe0=-1; qwords +0x100=0x143d5b340,
  +0x108=0x144cc25a0, +0x110=0x144e8ee20; table qwords +0x00..+0x2f zero).
- Wide class strings verified: `BCS_FamSkillItemDataAsset` (`0x1478db542`,
  `0x147901658`), `BCS_GameLevelDataAsset` (`0x1478f2bba`, `0x1479039b0`),
  `BCS_DrinkDataAsset` (`0x1478b2e3a`, `0x1478beb70`),
  `BCS_PlayerProgressSubsystem` (`0x1478fbed2`, `0x147919bd0`).

### Owner model finding

`bar_rule_model.f32` (`tools/gameplay/bar_rule_model.py` line 46) does not
handle binary32 overflow: `struct.pack("<f", float(x))` raises `OverflowError`.
Vector `H024` (mode 2, cur=7, max=14, weight=3e38) produces `scale=2.0`,
`2.0 * 3e38 = +inf` in the exe, and `_finite` sanitizes it to `0.0f`.
Agent-30 model returns `0.0`; owner model raises `OverflowError`. This is the
only divergence among the 48 shared-primitive vectors; owner parity is
otherwise 47/47. Fix: catch `OverflowError` in `f32` and return
`math.copysign(math.inf, float(x))`, matching `p15_agent30_fam_selector_model.f32`.

## Changes

Added (all new helper files, nothing shared edited):

- `tools/gameplay/p15_agent30_fam_selector_model.py` — exact stdlib model of
  21 recovered functions + supporting dataclasses/helpers (39,623 bytes;
  sha256 `376a064cbd85a5c698e770e20b174ef788f9f58ee8bdcf2b6d3aa4913e49472c`).
- `tools/gameplay/p15_agent30_fam_selector_vectors.json` — 221 cases
  (`H001`–`H221`), 13 worlds, schema `p15-agent30-fam-selector-vectors-v1`
  (106,943 bytes; sha256
  `6850673547c65668f8bd0c3c2f34cbf2946d5bf430d55ae629a0a3386e7d261e`).
- `tools/gameplay/p15_agent30_fam_selector_probe.py` — pure-stdlib verifier;
  embedded spec tables; `--check`, `--check --exe`, `--write-evidence`
  (124,841 bytes; sha256
  `c6bf9ee11dd98775ff2c3f7e69cd9ba75eb6336bc2431b5c457cba94b10cb63f`).
- `analysis/gameplay/p15_agent30_fam_selector_evidence.json` — 21 functions,
  377 instruction anchors (32 RIP-relative targets), 5 constants, 13 strings,
  4 static objects, 2 IAT imports, enum reflection, semantics, abstractions,
  unresolved list (106,902 bytes; sha256
  `8ca9312a1bedcd5cfbe91833c5888db840632c3961003ac48f4598c406aa1ebb`).
- `tests/gameplay/test_p15_agent30_fam_selector.py` — 13 tests: 221-vector
  replay, metadata/NaN checks, owner parity + H024 limitation, evidence
  schema/counts/structure, 21 tamper mutations, optional real-exe check
  (28,153 bytes; sha256
  `e7cb394c62a4bad082306d8b674e2410895f158619c2ccf5065fd5ae19da6be0`).
- `docs/gameplay/p15_agent30_u09.md` — recovered U09 documentation + proposed
  owner patch for `bar_rule_model.py`, `bar_rules_recovered.json`,
  `src/gameplay/bar_rules.{h,cpp}`, `audit_rule_hooks_p15.py`,
  `docs/gameplay/bar_rules_recovered.md` (37 KB; updated after final write).
- `reports/helpers/p15-agent-30.md` — this report.

Vector corrections made during derivation (final expectations are the
recovered ones): `H143` (unresolved `game_levels[1]` -> None), `H176`
(waived item keeps raw weight via mode-2 below threshold; non-waived item
dropped; mode-1 scales to 0), `H193` (random-pair group with one distinct
candidate exhausts 32 draws and fails with flag 0), `H219` (no progress ->
default context/empty owned; fallback rejects required-drink-missing item).

Proposed owner patch (not applied; helper scope): details in
`docs/gameplay/p15_agent30_u09.md` section 7. Summary: fix `bar_rule_model.f32`
overflow; promote U09 in `bar_rules_recovered.json` and integrate the full
recovered chain into `bar_rule_model.py`; replace the clean-room
`select_fam_rule`/`RuleHooks::fam_rule_weight` path in `bar_rules.cpp` with the
recovered selector functions and remove the U09 hook from `RuleHooks` and
`audit_rule_hooks_p15.py`; update `docs/gameplay/bar_rules_recovered.md`.

## Verification

Environment: Windows, Python 3.12.10; capstone 5.0.7 installed for
`--write-evidence` generation only; all verification paths pure stdlib.

Commands run from `repo/`:

```
python tools/gameplay/p15_agent30_fam_selector_probe.py --write-evidence --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
python tools/gameplay/p15_agent30_fam_selector_probe.py --check --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
python tests/gameplay/test_p15_agent30_fam_selector.py -v
```

Observed outputs:

```
wrote ...\analysis\gameplay\p15_agent30_fam_selector_evidence.json (21 functions, 377 instructions, 5 constants, 13 strings, 4 static objects, 2 imports)
[ok] helper vectors (p15_agent30_fam_selector_model via test adapter): 221/221 passed
[ok] owner primitive parity (bar_rule_model; H024 overflow documented): 48/48 passed
[ok] evidence structure matches embedded specs (enum reflection + class metadata cross-checked)
[ok] evidence tamper rejection: 21/21 passed
[ok] exe sha256/size/image-base: 9c657b7870bdf0cb... 151393064 0x140000000
[ok] exe byte checks: 21 functions (7879 bytes), 377 instructions, 32 RIP targets, 5 constants, 13 strings, 4 static objects, 2 IAT imports
PASS
Ran 13 tests in 0.304s
OK
```

The `--exe` check verified: exe sha256/size and image base, all 8 PE section
records, 21 function byte ranges (7,879 bytes total, including full-range
sha256/first16/metrics), 377 anchored instruction byte ranges (including 32
RIP-relative target computations), 5 constant byte blocks + decoded values,
13 ASCII/UTF-16 strings, 4 static objects (round default record, default
modifier context, bool-false stub and enum registration record) including
fields and file offsets, and both IAT imports (slot qword, hint/name bytes,
name VA, DLL via import descriptors).

Offline `--check` (no exe) passes the same vector/parity/structure/tamper
checks; `verify_evidence_structure` cross-checks `scoring.json` enum values
and `classes.json` enum reflection + the four class reflection records.

## Handoff / Next steps

1. Integrator/owner: apply the proposed owner patch (or cherry-pick helper
   artifacts and port formulas) — the U09 slice is ready to promote from
   `partial` to `resolved` in `bar_rules_recovered.json`.
2. Owner C++: the clean-room `fam_rule_weight` hook and rule-level
   `select_fam_rule` reference path are superseded; wire the recovered item
   selector chain and remove the hook from `audit_rule_hooks_p15.py`.
3. Optional verifier: run an independent Unicorn/live-exe replay of
   `SelectRandomFamSkillItem` against the 19 helper vectors if a PS4/Windows
   runtime harness is available; no live breakpoint was taken here.
4. Residual unknowns to keep marked honestly: internal bodies of enum helpers
   `0x144cc25a0`/`0x1414cbdd0`/`0x1414ede00`, distinct-insert helper
   `0x141265780`, tag builder `0x144dcdc30`; cooked-schema property name for
   `selector+0x14c`; roles of default-context qwords `+0x100/+0x108/+0x110`;
   `FindPlayerProgress` subsystem lookup body (abstracted as `Progress`).

Branch: `agent-30/help-p15` (base `origin/agent-20/p15` @ `8deae2f`). No
commits touch owner/shared files. Board completion uses `validate p15
--agent 30 --helper` and `helper-done p15 --agent 30`.

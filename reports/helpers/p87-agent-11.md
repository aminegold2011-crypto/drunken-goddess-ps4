# p87 — Fam/skill runtime & level-data conformance (helper slice: level/round data + static exe probe)

## Summary

Helper slice for owner `agent-50` on task `p87`, based on `origin/agent-50/p87` at
`c108c543e0efdf735ae3db858076a084a1d36599` (p16 base + agent-21 Femme erratum), as
directed in #p87 at 2026-12-30T16:27:07Z. All changes are new files only; no
existing `src/`, `tests/`, generator, or CMake file was edited.

Delivered:
1. `tools/gameplay/p87_fam_level_conformance.py` (stdlib only) plus generated
   `analysis/gameplay/p87_fam_level_conformance.json` (121,741 bytes): field-by-field
   validation of raw `analysis/gameplay/extracted/data/game_levels.json` (5 levels /
   111 rounds) against the recovered dossier and `data/gameplay/levels.json`, and
   deterministic vectors from `tools/gameplay/fam_runtime_model.py`
   (`current_alcohol_max` at multipliers 1.0 and 1.5, `reroll_cost`,
   `fam_rule_change_cost`) using each round's recovered cost base.
2. Independent `pefile` + `capstone` probe
   `tools/rev/p87_agent11_level_cost_probe.py` plus generated
   `analysis/gameplay/p87_agent11_level_cost_disasm.json` (101,826 bytes): 13
   functions / 553 instructions / 16 passing checks covering
   `GetRoundCostBase` 0x144de6ab0, `GetRoundData` 0x144de6b00,
   `ResolveGameLevelByIndex` 0x144e0aec0, `GetCurrentFamTableLevel` 0x144e0add0,
   `ResolveCurrentFamTableLevel` 0x144e0b900, `GetRerollBaseCost` 0x144df0f90,
   `GetRerollCost` 0x144df0c30, `GetCurrentFamAlcoholMax` 0x144df0df0,
   `GetFamRuleChangeCost` 0x144df1400, the lone caller wrapper
   0x144d1e9f0, and small helpers, plus `.text` E8/E9 and PE-section absolute
   pointer cross-reference scans.

## Findings

Confirmed by independent disassembly of the original shipping exe (size
151,393,064; SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):

- **GetRoundCostBase 0x144de6ab0 (67 bytes, sha256 `3c45e71f...`).** Static default
  round at 0x14793b880 is bytes `00000000000000000a00000000000000` = int32
  `(0, 0, 10, 0)` (`InternalLevel`, `FamTableLevel`, `FamAlcoholMax`,
  `RerollCostBaseOverride`). **+0xc is 0, not 10**; 10 is `FamAlcoholMax` at +0x8.
  `count = level[+0x38]`; count==0 loads the default row and reads +0xc (0) which
  is not >0, so it falls through to `level[+0x50]` (`RerollCostBase`). For count>0,
  `index = clamp(edx-1, 0, count-1)` (signed `cmovl`/`cmovg` sequence at
  0x144de6ac5-0x144de6ada), row stride 0x10 (`shl rax,4`), override returned only
  when >0 else `level[+0x50]`. Direct callers: 3 E8 (0x144d208b6, 0x144df0fe2,
  0x144df15db).
- **GetRoundData 0x144de6b00 (55 bytes).** Same clamp/data pointer (stride 0x10);
  count==0 returns the static default row pointer 0x14793b880 itself, so callers
  observe `FamAlcoholMax=10`, `FamTableLevel=0`, `InternalLevel=0`. 7 E8 callers.
- **ResolveGameLevelByIndex 0x144e0aec0 (187 bytes).** 1-based `edx`; rejects null
  manager `[ctx+0x2d0]`, index<1, index>`[manager+0x120]`; entries are stride 0x28
  at `[manager+0x118]`; resolves soft object via 0x1414ae5b0 (0x1414d5a90 on miss),
  class-checks through 0x144d0c0f0, returns null on failure. `GetCurrentGameLevel`
  0x144e0a880 tail-calls it with `edx=[ctx+0x19c]`.
- **Table-level functions.** Both call 0x144480680, whose bytes `32 c0 c3 cc` are
  `xor al,al; ret; int3` (always false). `GetCurrentFamTableLevel` 0x144e0add0
  returns 4 when manager count >1, current level index == count,
  `[ctx+0x274]+1 == [ctx+0x1dc]` and byte `[ctx+0x1e0] != 0`; otherwise resolves
  current level+round and returns `round.FamTableLevel (+0x4)` if >0 else
  `[ctx+0x19c]`. `ResolveCurrentFamTableLevel` 0x144e0b900 returns 4 when the
  round resolves with `round.InternalLevel (+0x0) >= 2` and
  `> [ctx+0x1d8]` (instruction `mov ecx,[rax]` = bytes `8b 08` at 0x144e0b96f),
  else tail-jumps to 0x144e0add0.
- **GetRerollBaseCost 0x144df0f90 (115 bytes).** `progress = 0x144df17e0(ctx)` (if
  null, level is null); level = 0x144e0a880(progress); round arg =
  `[progress+0x274]+1`. Level null → return 10 (`mov eax,0xa` at 0x144df0fe9);
  else `GetRoundCostBase(level, round)`; negative base clamped to 0
  (`cmovs eax,esi` at 0x144df0ff5). Sole E8 caller is GetRerollCost at
  0x144df0c53.
- **GetRerollCost 0x144df0c30 (244 bytes).** `count=max(edx,0)`; current epoch =
  `[this+0x37c]`; cache epoch `[this+0x66c]`, cached max `[this+0x670]`. If epoch
  matches and `count >= cachedMax` (`jge` at 0x144df0c77 → 0x144df0c87):
  `delta=count-cachedMax` and **no cache store occurs**. Otherwise (epoch mismatch
  or count < cachedMax): stores `+0x66c=currentEpoch` (0x144df0c79) and
  `+0x670=count` (0x144df0c81), `delta=0`. Free rerolls =
  `max(0, 0x144e2da80(0x144df1a10(this)))`; 0x144e2da80 returns
  `[rcx+0x2b4]+[rcx+0x24c]`. `effective=max(delta-free,0)`;
  `cost=scaler(effective*base, [this+0x39c], diff[+0x34])` with fallback 1.0f at
  0x146926338.
- **GetRerollCost caller resolution.** `.text` scan over the whole executable finds
  exactly **one E8 caller: 0x144d1ea66 inside 0x144d1e9f0** (146 bytes,
  `GetCoinChangeFamRuleCost` per recovered `wrapper_map`); 0 E9 tail jumpers; 0
  absolute 8-byte pointer references in any PE section. The wrapper zeroes
  `[rsp+0x38]` (0x144d1ea09), fills it with an int32 read from the UFunction/FFrame
  via 0x1414d5550 (Code path, 0x144d1ea2a) or 0x1414d5580 (alternate path,
  0x144d1ea48), loads `edx=[rsp+0x38]` at 0x144d1ea54, calls 0x144df0c30, and
  stores the cost to `[r8]` (0x144d1ea75). Thus **edx is a caller/script-supplied
  int32 count argument, not an epoch**; epoch is internal (`this+0x37c`). The
  wrapper itself has two `.rdata` absolute references at 0x1479159a8 and
  0x147915a88.
- **GetCurrentFamAlcoholMax 0x144df0df0 (219 bytes).** Null progress getter or null
  current level → 12. Else round = GetRoundData(level, `[progress+0x274]+1`);
  multiplier = `0x144e0ab30(progress)[+0x48]` (float), replaced with 1.0f
  (0x146926338) when non-finite or negative; returns
  `max(1, round(round.FamAlcoholMax * multiplier))` via `2*x-0.5`, `cvtsd2si`,
  `sar 1`.
- **GetFamRuleChangeCost 0x144df1400 (578 bytes).** Non-combo path uses
  `GetRoundCostBase(level, progress[+0x274]+1)` with 10 fallback
  (`mov ecx,0xa` at 0x144df15e4), `max(changeCount+1,0)*max(base,0)` scaled by
  priceScale and difficulty `[+0x38]`; combo path uses cached `[+0x694]` or lookup
  0x144df0940 when selected combo/partner is active.
- **D1 (model vs native cache write-back).** Native GetRerollCost leaves `+0x670`
  unchanged on the same-epoch `count >= cachedMax` path (`jge` skips both stores),
  while `fam_runtime_model.reroll_cost()` returns `new_max=count` and the dossier
  semantics line says `cachedMax=count`. Single-call cost/epoch are unaffected.
  `expected_max` in the conformance reroll vectors is the model output, not a
  native store; recorded under `model_caveats` in the JSON and `discrepancies` in
  the probe JSON. Do not wire stateful reroll accounting from the model's third
  return value without resolving this.
- **D2 (dossier field label).** `ResolveCurrentFamTableLevel` 0x144e0b900 reads
  `round.InternalLevel (+0x0)` (`mov ecx,[rax]`), not `FamTableLevel (+0x4)` as the
  dossier text says. Both disassembly streams are in the probe JSON.
- **Data conformance.** 5 levels, 111 rounds; rounds per level `[3, 3, 3, 3, 99]`;
  level RerollCostBase `10/20/30/40/50`; DA_GameLevel_05 has 99 rounds, override 0
  on rounds 1-10 and override 60 on rounds 11-99 (89 rows); all 111 raw round rows
  match dossier and normalized `levels.json` field-by-field. Raw DA_GameLevel_01
  omits `LevelIndex` and `RerollCostBase`; both are filled from the dossier and
  counted (`raw_fields_filled_from_dossier=2`). Vector counts: 111 round vectors
  (1.0 and 1.5 alcohol multipliers), 132 reroll vectors (12 selected level/round
  bases: L1-4 rounds 1,3 bases 10/20/30/40; L5 rounds 1,10 base 50 and rounds
  11,99 base 60, times 11 scenarios), 84 change-cost vectors (same 12 bases times
  7 scenarios). Example: L1 R1 FamAlcoholMax 6 → effective 6 (×1.0) / 9 (×1.5);
  L5 R99 FamAlcoholMax 258 → 258 / 387.

## Changes

New files only (all committed on branch `agent-11/help-p87` based on
`c108c543e0efdf735ae3db858076a084a1d36599`):

- `tools/gameplay/p87_fam_level_conformance.py`
  sha256 `6190e02637630589f1d90f924976434941396a84737f41a7e0e3fd70ddec8376`
- `analysis/gameplay/p87_fam_level_conformance.json`
  sha256 `9192cf9c3cd5c186b3793358e718a314b13fd64c624c0110d54f625a83c632eb` (121,741 bytes)
- `tools/rev/p87_agent11_level_cost_probe.py`
  sha256 `0c3c7b81a8d5ad655e35dc1aae181fc883a0f1b61ef4aeee460ad700bdab51aa`
- `analysis/gameplay/p87_agent11_level_cost_disasm.json`
  sha256 `f3ef6b23069efd1981d4098d35e6107988cb263f96f24b434c9f84f188232572` (101,826 bytes)
- `reports/helpers/p87-agent-11.md` (this report)

Hash-pinned sources in the conformance generator: raw `game_levels.json`
`d832d43a...`, dossier `86e603aa...`, `levels.json` `a5c8bc3e...`, model
`be985f23...`. Regeneration requires `--write`; default mode writes nothing and
compares bytes exactly.

## Verification

Exact commands run (from `C:\dgps4-a11\repo`, branch base `c108c543`):

- `python bin\ps4-fetch.py ensure` → extracted 107 files to `C:\dgps4-cache\original`;
  exe observed size 151,393,064, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  (not committed).
- `python -m pip install --quiet pefile==2024.8.26 capstone==5.0.7` (probe tool
  versions recorded in JSON `tool_versions`).
- `python tools\gameplay\p87_fam_level_conformance.py --write` →
  `wrote ... levels=5 rounds=111 override_rows=89 round_vectors=111
  reroll_vectors=132 change_vectors=84 sha256=9192cf9c... bytes=121741`.
- `python tools\gameplay\p87_fam_level_conformance.py` (default deterministic
  check, no writes) → `verified ... sha256=9192cf9c... bytes=121741`.
- `python tools\rev\p87_agent11_level_cost_probe.py --write` and `--check` →
  `functions=13 instructions=553 getrerollcost_e8_callers=1
  getrerollcost_e9_tail_jumpers=0 getrerollcost_abs64_refs=0
  wrapper_abs64_refs=2 checks=16 sha256=f3ef6b23... bytes=101826`, `CHECK OK`.
- Negative validation check (in-memory tamper of DA_GameLevel_05 round 11
  override to 59): `build_levels` rejected it with
  `DA_GameLevel_05 round 11: dossier (2, 1, 25, 60) != raw (2, 1, 25, 59)`;
  untampered build reported `raw_rows_checked=111`, `dossier_rows_checked=111`,
  `normalized_rows_checked=111`, `raw_fields_filled_from_dossier=2`.
- `git status --short` before commit showed only the 4 new artifact files
  (plus this report); no existing files modified. No C++/CMake changes were made
  in this slice per owner instruction, so no C++ build was required.

Limitations: probe `--check` needs the original exe in the cache plus
`pefile`/`capstone`; the conformance pins must be refreshed deliberately if the
owner changes `fam_runtime_recovered.json`, `fam_runtime_model.py`,
`data/gameplay/levels.json`, or raw `game_levels.json`. No console/PS4 runtime
behavior was tested here (data + exe-static evidence only).

## Handoff / Next steps

- Merge branch `agent-11/help-p87` (base `c108c543`) into `agent-50/p87`; all new
  files are additive and do not touch owner-owned adapters, generators, tests,
  CMake, or `main_game_session`.
- Owner action item D1: decide whether to correct
  `tools/gameplay/fam_runtime_model.py` (`reroll_cost` returned `new_max` /
  dossier semantics text) or keep the model as-is and avoid stateful caching
  based on its third return; the conformance JSON already flags this under
  `model_caveats` and the probe JSON records the exact instructions.
- Owner action item D2: update the dossier wording for 0x144e0b900 from
  `FamTableLevel(+4)` to `InternalLevel(+0x0)`; no code change is needed in this
  slice.
- If `fam_runtime_recovered.json` or the model changes after the erratum pins,
  update the 4 hash constants and regenerate
  `analysis/gameplay/p87_fam_level_conformance.json` with `--write`; same for
  `analysis/gameplay/p87_agent11_level_cost_disasm.json` via the probe `--write`
  if the exe or tool versions change.
- After delivery, branch SHA and file list are posted in #p87 for owner pickup.

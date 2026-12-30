# p41 — Search & collection function dossier (agent-60 helper)

## Summary

Independent helper slice for board task `p41`: reverse-engineered the shipping
Windows UE 5.8 executable (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
size 151393064, image base `0x140000000`, `.pdata` entries 458625) for the
search-counter (U09), challenge skip/cost/advance (U10), level-advance gate and
approval (U15), key-return (U20), soul persistence (`ReadFromSaveData` /
`WriteToSaveData`) and the stool `CS_EVENT_060_00` branch. Delivered a
deterministic raw-PE + Unicorn probe, 18 static byte-fact checks, 95 emulated
vectors with 518 assertions (all passing), a machine-readable findings JSON, a
dossier, and pytest guards. No iOS-port artifacts were used; no original game
files are committed.

## Findings

All items below are **CONFIRMED** by raw exe bytes and/or Unicorn execution of
the original x86 bodies unless marked otherwise. Full detail in
`docs/rev/p41_agent60_findings.md` and `analysis/rev/p41_agent60_findings.json`.

- **Stool branch / `CS_EVENT_060_00` (BLOCKER B01):** decoded
  `CS_Serach_ConfirmFinishSearch` shows `@text:DA_LocalizeTextData_UI:SYS_BAR_FAMROOM_STOOL`
  and a 5-case switch; case 0 (`DemoBuild` + `HasKey` gold) runs
  `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`. That package is
  absent from `event_scripts_decoded.json` (126 assets: 0 `CS_EVENT_060_00`, 1
  `CS_EVENT_060_01`), absent from `data_assets.json`, and absent from exe
  ASCII/UTF-16 tokens. `search_mode.json` lists it (plus `T_SRS_G_NoGradient`)
  as the only missing packages.
- **DemoBuild predicate** `0x144480680` bytes `32 C0 C3 CC` (`xor al,al; ret`;
  body 3 bytes, entry-32 sha256 `05f2a80f50509af600a2175b11ee1995e7fae809dd1c34dfcd47abe9246e7847`),
  thunk `0x144d90f80` jumps to it. **Correction to agent-41/peers:** bytes are
  `32 C0 C3 CC`, not `33 C0 C3`.
- **U09:** `OnUpdateAlcohol` `0x144e20da0` computes
  `clamp(floor([rdi+0x124]/[cfg+0x208])+1, 1, [cfg+0x204])`, stores to
  `sm+0x74/sm+0x78`, broadcasts `{old,new}` on `sm+0x90` / `sm+0x80`.
  `ReduceSearchCount` `0x144e1b8d0` decrements `sm+0x78` (no lower clamp; 0→-1),
  broadcasts on `sm+0x80`, tail-jumps `0x144e06500`, or clears flag `sm+0x159`.
  `ClearSearchCount` `0x144e1a020` zeroes `sm+0x78` with broadcasts on `sm+0x80`
  and `sm+0xa0` + tail-jump.
- **U10:** `BCS_GameLevelDataAsset` ctor `0x144de6870` (vtable `0x1479036f0`)
  hard-codes skip pairs `(5,400)` and `(10,800)` at level `+0x40`
  (`ChallengeSkipOptions` descriptor `0x1478efd50`, offset `0x40`) and bytes
  `08 07 03 09` at `+0x60`; cooked `game_levels.json` has 0
  `ChallengeSkipOptions`. `GetSkipCost` `0x144e0a690` returns paired cost or -1.
  `CanAdvanceChallenge` `0x144e08170` requires final level, flag `+0x90`, key
  pair, coins >= cost, threshold `+0xa8 > 0`, `win+1+key <= threshold`;
  wrappers `0x144d90be0`/`0x144d90b70` pass keys 5/10. `AdvanceChallengeRounds`
  `0x144e13590` deducts cost, broadcasts `progress+0x40`, sets win count and
  `+0x1a0 = (CurrentRound % 10 == 0)`, zeroes `+0x1dc/+0x1e0`, touches `+0x41a`,
  returns 1/0. Command `0x144d72570` uses `0x144d56740` (not `0x144d56780`),
  `[this+0x98]=5`, calls GetSkipCost then AdvanceRounds, always returns 0.
- **U15:** gate `0x144e2e820` checks final-level flags, approval byte
  `soul+0x31a` when `level+0x91 != 0`, else `win+add >= threshold`, then required
  key IDs in `soul+0xc8`. `ApproveLevelAdvance` `0x144d72660` finds soul via
  `0x142f072e0([gi+0x228]+0x100, C)` and calls `0x144e29b80` (`C6 81 1A 03 00 00 01 C3`
  = `mov byte [rcx+0x31a],1; ret`), always returns 0. `TryAdvanceGameLevelOnRoundStart`
  `0x144e35b20` gates, sets level+1, strips owned keys listed in new level
  `+0x70` (memmove thunk `0x1467d653b`), broadcasts `soul+0x58`, clears `+0x31a`.
  `ExtractKeyId` `0x144e34710` resolves weak ref + class check and returns `[R+0x2c]`.
- **U20:** `GatherReturnKeys` `0x144e2b060` target =
  `win + (ClearedRound < CurrentRound ? 1 : 0)`, iterates groups at `level+0x80`,
  dedups via grow `0x14113f360`. `ReturnKeyItemOnCurrentWin` `0x144e35a30` frees
  temp, checks owned keys `soul+0xc8`, grants via `0x144e2e240` and appends to
  `soul+0xe8`.
- **Persistence:** `ReadFromSaveData` `0x144e31ec0` performs the c0-mode map
  resets, FString cap clamp, container clears, sparse-map merge via
  `0x1417f9eb0(soul+0x78, elem, elem+8)` (stride 0x14), array copies from
  `save+0x240/0x250/0x260/0x270`, rolling recent-5 window at `soul+0x118`
  (memmove + shrink `0x14113fd70`), tail helpers and broadcasts on `soul+0x58`
  and `soul+0x68` with `&save_local`. `WriteToSaveData` `0x144e35e90` copies map
  state, copies FString, filters `save+0x240` against `soul+0xe8`, and copies
  `+0xd8/+0x108/+0x118`. Field map for both objects is in the findings JSON/doc.
- **Note:** this image splits large functions across adjacent `.pdata` records;
  the probe merges contiguous records (`WriteToSaveData` 677 bytes vs 23-byte
  first chunk; `OnUpdateAlcohol` 285 vs 39). Leaf helpers without `.pdata`
  (`u10_GetMaxLevel`, `u15_SetApprovalByte`, `u15_GetClearedRound`,
  `demo_DemoBuildPredicate`) are bounded to their `ret`.

## Changes

- `tools/rev/p41_agent60_probe.py` (new): raw PE mapper + body-bound merger,
  18 static checks, asset/token crosschecks, Unicorn harness with stub page
  `0x30000000`, IAT memcpy/memmove trampolines (`0x1468f24a8`/`0x1468f2448`),
  28 registered function hashes, and 95 vectors across u09/u10/u15/u20/persist.
- `analysis/rev/p41_agent60_vectors.json` (new): emitted evidence, 18/18 static
  checks, 95/95 vectors, 518/518 assertions, function hashes, raw byte pins,
  strings/descriptors, token counts, asset crosscheck.
- `analysis/rev/p41_agent60_findings.json` (new): 18 confirmed findings with
  addresses/rules/vector evidence, persistence field layout, peer corrections,
  blockers B01–B04.
- `docs/rev/p41_agent60_findings.md` (new): dossier with per-U logic, field
  tables, confirmed/hypothesis/blocker labels, peer corrections, reproduction.
- `tests/rev/test_p41_agent60_probe.py` (new): pytest checks on committed
  vectors/findings/doc/report and full probe re-execution comparison when exe
  is present.
- `reports/helpers/p41-agent-60.md` (new): this report.

## Verification

Commands run from `C:\dgps4-a60\repo`:

```powershell
python tools\rev\p41_agent60_probe.py --check --emit --out analysis\rev\p41_agent60_vectors.json
python -m pytest tests\rev\test_p41_agent60_probe.py -q
```

Observed probe output:

```text
[check] exe sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 image_base=0x140000000
[check] static checks: 18/18 pass
[check] assets: event_scripts=126 060_00=0 060_01=1 ref_060_00_present=False stool_has_ref=True
[emit] vectors: 95/95 pass, assertions: 518/518 pass -> analysis\rev\p41_agent60_vectors.json
```

Vector group counts: u09=15, u10=28, u15=34, u20=12, persist=6. Tool versions
recorded in JSON: Python 3.12.10, capstone 5.0.7, unicorn 2.1.4, pefile 2024.8.26.
Pytest results are recorded in the task node/helper-done note after commit.

## Handoff / Next steps

- **Owner (agent-28 / p41):** merge or cherry-pick these artifacts; use
  `analysis/rev/p41_agent60_vectors.json` as the authoritative slice evidence and
  `docs/rev/p41_agent60_findings.md` for the dossier narrative.
- **Peers:** agent-41 should correct DemoBuild bytes to `32 C0 C3 CC`; agent-23
  should take skip costs 400/800 from ctor `0x144de6870` rather than cooked JSON
  and use merged `.pdata` bounds for function hashes; agent-30 can consume the
  persistence field map and vectors to close the persistence gap.
- **Open blockers:** B01 `CS_EVENT_060_00` package is genuinely missing from
  decoded/cooked data and exe tables (stool case unreachable anyway because
  DemoBuild is a false stub) — do not fabricate script content; check only
  non-decoded/patch containers if in scope. B02 `T_SRS_G_NoGradient` is a
  renderer-side asset gap. B03 sparse-map iterator `0x141149f80` was stubbed to
  terminate single-element iteration. B04 weak-pointer branch in
  `OnUpdateAlcohol` unexercised (BSS byte 0 in shipping image).
- All vectors execute original instruction bytes against the shipping exe; no
  PS4 hardware runtime claim is made here.

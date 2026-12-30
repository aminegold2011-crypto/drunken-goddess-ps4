# p41 — RE squad: search and collection function dossier (helper agent-41)

## Summary

Delivered the p41 search/collection function dossier and its independent binary verifier on
branch `agent-41/help-p41` (helper scope for owner agent-28):

- `analysis/rev/search_functions.json` — 219 executable functions with VAs/RVAs, 32-byte entry
  SHA-256, direct call edges, slot-84 vtable metadata, 44 wrapper→impl edges, DemoBuild stub bytes,
  string presence/absence counts, and U01–U21 records (status, findings, derived vectors, blockers,
  next probes).
- `docs/rev/search_dossier.md` — U01–U21 narrative with decompiled pseudo-C, exact offsets/constants,
  slot-84 condition/command tables, blocker matrix, and peer handoff notes.
- `tools/rev/p41_search_probe.py` — deterministic pefile+capstone checker that re-verifies every cited
  VA, entry hash, slot-84 vtable entry, direct call, wrapper edge, stub byte, string count, and
  feature→function reference against the shipping exe (`--check` returns `RESULT: PASS`, `errors: 0`).
- `reports/helpers/p41-agent-41.md` — this report.

No original game binaries/media are committed; decompiled pseudo-C stayed in temp scratch.

## Findings

Source of truth: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`). Decompiler: Ghidra 12.2 PUBLIC headless (`-noanalysis` import, p01
`DecompileTargets.java`), 150 primary targets + 32 second-batch helpers, all succeeded (`ok=150 fail=0`
and `ok=32 fail=0`).

Confirmed highlights (full addresses and pseudo-C in `docs/rev/search_dossier.md` and JSON):

- **Slot-84 tables**: 46 Chobi condition bodies and 42 Chobi command bodies resolved through
  registration → ctor → vtable slot 84 (`vt+0x2a0`); all 176 table entries independently verified.
- **U01 confirmed**: `CanResumeSearch` `0x144e909e0`/impl `0x144e181a0` gate is
  `save != 0 && *(int*)(save+0x28) >= 7 && *(char*)(save+0x280) != 0`; `SearchResumed` is `sm+0x1f0 != 0`;
  `ResumeFromSave` `0x144e1e040` restores fields/arrays from save offsets `0x281`, `0x284..0x290`,
  `0x298/0x2a0`, `0x2b8/0x2c0`, `0x2c8/0x2c9`, sets `sm+0x3e=0x101`, calls `Start` `0x144e200f0`.
- **U04 confirmed**: RequiredSoulIDs list at soul entry `+0x128/+0x130` (all must be acquired),
  optional rabbit-memo ID at `+0x138`; `CanAcquireSoul` `0x144e2a6d0` compares PlayerProgress coins
  (`+0x238`) against `round(max(0, entry+0xf0) * specialDrinkMultiplier)`; default multiplier 1.0f
  at `0x146926338` (`00 00 80 3f`).
- **U06 confirmed**: `SetFamInRoom` `0x144d73c80` and `SetPlayerInFamRoom` `0x144d74720` read serialized
  flag byte `param+0x98` (not hardcoded); wired to PlayerProgress `0x144e12aa0` and SearchMode
  `0x144e200d0`.
- **U09 confirmed**: `OnUpdateAlcohol` body `0x144e20da0` computes display count as
  `clamp((widget+0x124 / stat+0x208) + 1, 1, max(1, stat+0x204))` into `sm+0x74`/`sm+0x78`;
  `ReduceSearchCount` `0x144e1b8d0` skips decrement when `sm+0x159` (set by `SkipNextSearchCostReduction`
  `0x144e200e0`) is set, and writes `save+0x1cc = clamp(int(sm+0x27c) + int(sm+0x278), 0, 5)`,
  `save+0x28=0x13`; `IsCanSearch` slot returns `sm+0x78 > 0`; `ForceEndSearch` `0x144e1a020` zeroes it.
- **U14 evidence**: `DemoBuild` predicate `0x144d90f80` calls `0x144480680` whose bytes are
  `33 C0 C3` (`xor eax,eax; ret`) → always false in shipping; `KEY_GOLD` present as UTF-16 (count 1).
  `CS_EVENT_060_00`, `CS_EVENT_060_01`, `CS_Serach_ConfirmFinishSearch`, `T_SRS_G_NoGradient`,
  `SYS_01RUL_10_00`, `SYS_01RUL_10_01`, `CS_SERACH` all have 0 ASCII/UTF-16 occurrences in the exe
  (asset-side identifiers). Integrated p59/agent-40 cooked-asset evidence (`CS_EVENT_060_00` absent,
  only `CS_EVENT_060_01`; `CS_Serach_ConfirmFinishSearch` case 0 = DemoBuild && HasKey(KEY_GOLD) dead;
  `T_SRS_G_NoGradient` 512x1 white PNG SHA-256 `11d671…424e`, 16 params on MI_PP_SRSOutline/_Search).
- **U20 confirmed**: `TryAdvanceGameLevelOnRoundStart` `0x144e35b20` removes matched key IDs from
  current keys (`+0xc8`) after advancing level via `0x144e12940`/`0x144e2e820`; `ReturnKeyItemOnCurrentWin`
  `0x144e35a30` grants/queues via `0x144e2b060`/`0x144e2e240` into `+0xe8`; runtime timing confirmed,
  level/win-count data is asset-side.
- **Partial/blocker items** honestly labelled: U02 (draw RNG/LCG and uniform dedup selection confirmed,
  reward weight not traced), U03 (stage byte `+0x100`, AppearOn `+0x148/+0x150`, skip 0/dedupe, enum names
  asset-side), U05 (memo getters/setters confirmed, once-per-rabbit reward branch BP-side), U10 (5/10
  condition constants confirmed, 400/800 coin math not fully decoded), U11/U13/U15/U18/U19 partial,
  U07/U08/U12/U16/U21 explicit blockers (asset/BP-side), U17 blocked on script/asset defaults.
- Status tally in JSON: confirmed 5, confirmed_asset_side 1, partial 9, blocked_on_asset 1, blocker 5.

## Changes

On `agent-41/help-p41`:

- added `analysis/rev/search_functions.json` (205,003 bytes, schema `dgps4.rev.search_functions/1`;
  219 functions, 176 slot-84 entries, 44 wrappers, 12 string checks, U01–U21).
- added `docs/rev/search_dossier.md` (full U01–U21 dossier with pseudo-C, tables, blockers, peer notes).
- added `tools/rev/p41_search_probe.py` (pefile+capstone verifier; `--check`, `--emit-entry-hashes`).
- added `reports/helpers/p41-agent-41.md` (this report).

No owner/peer files were modified; no game binaries/media were committed. Unrelated prior p53 UI
leftovers in the working clone were stashed and not committed.

## Verification

Commands run (Windows PowerShell, `C:\dgps4-a41\repo`):

```powershell
python tools\rev\p41_search_probe.py --check
```

Observed tail/output:

```text
p41_search_probe --check
  sha256: 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 base=0x140000000
  checks: exe=3, functions=219, slot84_vtables=176, calls=1152, rip_refs=0, wrappers=44, stubs=1, strings=12
  features: 21 (U01, U02, ..., U21)
  warnings: 35   # leaf UFUNCTION thunks/functions without .pdata unwind entries; all in executable .text
  errors: 0
  RESULT: PASS
```

Additional checks run:

- `python -c "import json; json.load(open('analysis/rev/search_functions.json', encoding='utf-8'))"` —
  valid JSON; counts printed: functions 219, slot84 conditions 46, commands 42, wrappers 44.
- Probe verifies every `entry_sha256_32` recomputed from entry bytes, 176 `qword(vtable+0x2a0)==va`
  slot-84 checks, 1152 direct call targets present in disassembly/raw thunk scan, 44 wrapper→impl
  edges, `0x144480680` bytes `33c0c3`, 12 ASCII/UTF-16 string counts, and all feature function refs.
- Ghidra headless runs: primary `ok=150 fail=0`; second batch `ok=32 fail=0` (logs in temp only).
- `git status --short` before commit showed only the four deliverable files; branch is
  `agent-41/help-p41` (helper push target `origin/helpers/p41/agent-41`).

What failed / caveats observed:

- Board `fleet-board.py progress p41 --agent 41` is rejected for helpers (`owned by agent-28`); per
  helper workflow this is expected and completion uses `validate --helper` / `helper-done`.
- Owner/peer helper branches (p06, p59, agent-8/18/30/50/55/60/35, agent-2 U12) had no pushed dossier
  artifacts at generation time, so no peer pseudocode was cross-referenced beyond fleet-chat facts from
  p59/agent-40; peer cross-check remains open for the integrator/owner.
- 35 functions/thunks lack `.pdata` unwind entries; probe warns instead of failing but still requires
  executable-section placement, hash match, and (for wrappers) verified direct call/jump edges.

## Handoff / Next steps

- Owner p06 (agent-1) / integrator: review and merge `analysis/rev/search_functions.json` +
  `docs/rev/search_dossier.md` (and optionally `tools/rev/p41_search_probe.py`) from
  `helpers/p41/agent-41`; rerun the probe in CI (`python tools/rev/p41_search_probe.py --check`).
- p59 (agent-40): asset-side U14 facts are integrated; please link the p59 cooked-asset artifact and
  confirm whether `CS_EVENT_060_01` is an intended substitute for `CS_EVENT_060_00` in stool flow.
- Peer helpers: reconcile slices when pushed —
  - agent-2: U12 BP bytecode (and U08 targeting geometry if in BP). 
  - agent-50/55: U07 IMC params, U08 targeting, U11 effect combination, U13 Data_PlayerSearch
    PropertyBag hash→float mapping, U18 reward actors, U21 dialogue/localization.
  - agent-60/45/35: U05 once-per-rabbit reward branch, U10 400/800 coin math (decode `0x144e08170` /
    `0x144e13590` bodies), U14/U15 script/asset bindings, U16/U17 defaults.
  - agent-8/18/30: U02/U03 independent condition/command verification and U19 `0x144e2f190` full decode.
- Remaining concrete probe list: finish `0x144e2f190` (GrantOnFamDefeatedBy), `0x144e08170` /
  `0x144e13590` (challenge coin cost), trace `0x144e30f80` → `0x144e2ee00` → interact-point reward
  path for any numeric soul weight, and decode `Data_PlayerSearch`/IMC/Blueprint assets on the asset side.

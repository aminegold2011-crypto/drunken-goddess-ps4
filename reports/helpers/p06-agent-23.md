# p06 — Helper report: U10 challenge rounds and U15 level advance native slice

## Summary

Agent-23 helper slice on branch `agent-23/help-p06`, scoped to the claimed
U10/U15 native slice. Decoded from raw bytes of the original Windows shipping
exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):

- **U10** full rule chain: `ChallengeSkipOptions` lookup (`0x144e0a690`),
  `CanAdvanceChallenge` (`0x144e08170`), `AdvanceChallengeRounds`
  (`0x144e13590`), context conditions 5/10 (`0x144d90be0`/`0x144d90b70`),
  `cmd_AdvanceChallengeRounds` ctor/Execute (`0x144d72540`/`0x144d72570`),
  `ChallengeMode` (`0x144e0c540`), level record resolver (`0x144e0aec0`).
- **U15** full flow: `cmd_ApproveLevelAdvance` (`0x144d72660` ->
  `0x144e29b80`), `AreAdvanceConditionsMet` (`0x144e2e820`), on-win add bit
  (`0x144e35e40`, `0x144d90820`), `TryAdvanceGameLevelOnRoundStart`
  (`0x144e35b20`), key-item resolver (`0x144e34710`), `SetGameLevel`
  (`0x144e12940`), `SetLevelWinCount` (`0x144e12a30`), `TouchProgress`
  (`0x144e0d290`), player resolver (`0x144e2dc40`).
- **Resolved prior blockers/corrections:** 400/800 skip costs come from the
  native `UBCS_GameLevelDataAsset` constructor `0x144de6870` (immediate stores
  `{5, 0x190}` at `0x144de69d7` and `{10, 0x320}` at `0x144de6a10`), not from
  cooked data; `ChallengeSkipOptions` is `+0x40` (`0x1478efd50`, metadata
  `0x400001`); DemoBuild stub `0x144480680` bytes are `32 c0 c3 cc`
  (`xor al,al; ret; int3`), correcting peer prose `33 c0 c3`; U15 `this` is
  `BCS_SoulSubsystem` (`0x144cff6e0`, name at `0x1479214f0`, owned key items
  `+0xc8`/`+0xd0`, approval byte `+0x31a`), not `PlayerProgressSubsystem`.

Delivered deterministic probe, reference model, 62 vectors, unit tests, notes,
and JSON evidence. No PS4 hardware/runtime claim is made; all findings are
host-side static RE.

## Findings

All items below are **confirmed** from raw exe bytes/pseudocode unless labeled
otherwise. Full pseudocode and per-function hashes are in
`docs/rev/p06_agent23_u10_u15_notes.md` and
`analysis/rev/p06_agent23_u10_u15.json`.

### Reflected `BCS_PlayerProgressSubsystem` offsets

Resolved from descriptors (name pointer at `[D]`, metadata qword at `[D+0x30]`,
`offset = qword >> 16`, low flag bits `0x0001`):

- `CurrentGameLevel` `+0x19c` (`0x1478f35b0`, `0x19c0001`)
- `CurrentCoins` `+0x238` (`0x1478f37a0`, `0x2380001`)
- `CurrentRound` `+0x26c` (`0x1478f3af0`, `0x26c0001`)
- `ClearedRound` `+0x270` (`0x1478f3b28`, `0x2700001`)
- `CurrentLevelWinCount` `+0x274` (`0x1478f3b78`, `0x2740001`)
- `MainGameRule` `+0x2d0` (`0x1478f3de0`, `0x2d00001`)

`BCS_SoulSubsystem` descriptors: `OnKeyItemsChanged` `+0x58` (`0x1478f6cb0`,
`0x580001`), `OwnedKeyItemIDs` `+0xc8` (`0x1478f6ef8`, `0xc80001`; count at
`+0xd0`). `BCS_GameLevelDataAsset`: `ChallengeSkipOptions` `+0x40` (`+0x48`
count), `RerollCostBase` `+0x50` (`0x1478efd88`, `0x500001`).

### U10 challenge rounds

- `0x144e0a690(progress, count)`: resolves current level record via
  `0x144e0aec0(progress, [progress+0x19c])`, scans 8-byte pairs at
  `[rec+0x40]` count `[rec+0x48]`, returns `Cost` for `Count == count`, else
  `-1`.
- `0x144e08170(progress, N)` returns true iff: DemoBuild false; data nonzero;
  `[data+0x120] > 1`; `CurrentGameLevel == [data+0x120]` (last level only);
  record resolves; option exists with `cost >= 0`; `byte[rec+0x90] != 0`
  (`bEnabled`); `win_count+1 >= 1` signed; `N > 0`; `coins >= cost`;
  `dword[rec+0xa8] > 0`; `(win_count+1)+N <= [rec+0xa8]`.
- Cooked L5 has `RequiredLevelWinCount = 99` and no serialized
  `ChallengeSkipOptions`, so count 5 requires `coins >= 400` and
  `win_count <= 93`; count 10 requires `coins >= 800` and `win_count <= 88`.
- `0x144e13590(progress, count, cost)` adds the check
  `lookup(progress,count) == cost` to the same gates, then performs:
  `coins -= cost` (broadcast `0x142302eb0(progress+0x40,{old,new})` if
  changed); `SetLevelWinCount` to `win_count+count` (sets `+0x1a0` from
  `CurrentRound % 10 == 0`); clears dword `+0x1dc` and byte `+0x1e0`; calls
  `0x144e0d290` (sets `+0x41a=1` and broadcasts byte 1 at `+0xb0` on first
  touch); returns true.
- `0x144d72540` sets default Count `5` at `[cmd+0x98]`; `0x144d72570` Execute
  looks up cost for Count, calls `0x144e13590(progress, Count, cost)`, and
  **always returns false** (`xor al,al`). Conditions 5/10 call
  `0x144e08170(progress,5/10)`. `0x144e0c540` is the `ChallengeMode` check.

### U15 level advance

- `0x144d72660` (`cmd_ApproveLevelAdvance`) resolves `BCS_SoulSubsystem` from
  `[world+0x228]` TMap and calls `0x144e29b80` → `mov byte [soul+0x31a],1`;
  always returns false.
- `0x144e2e820(soul, player, add)`: if `bRequireScriptApproval` (`rec+0x91`)
  is set, requires `byte[soul+0x31a] != 0` and skips the numeric threshold;
  otherwise requires `win_count + add >= RequiredLevelWinCount` (signed). Then
  each `RequiredKeyItems` entry (stride 0x28): null `[entry+8]==0` is skipped;
  DemoBuild true fails; soft ref must resolve with retry `0x1414d5a90`; class
  check `0x144d053b0` (`UBCS_KeyItemDataAsset`); id `qword[obj+0x2c]` must be
  nonzero and present in `OwnedKeyItemIDs`.
- `0x144e35e40` computes `add = (ClearedRound < CurrentRound) ? 1 : 0` using
  `0x144e0a7a0` (`[player+0x270]`) and calls `0x144e2e820`;
  `0x144d90820` resolves the soul subsystem and tail-jumps to it.
- `0x144e35b20` (`TryAdvanceGameLevelOnRoundStart`): fails/returns 0 with
  `+0x31a` cleared if lock byte `+0x319` nonzero, player null, current level
  >= max level, condition with add=0 fails, or SetGameLevel did not change
  level. On success increments level (clamped), resets win count, resolves the
  new level's `KeyItemsLostOnLevelStart` (`+0x70`/`+0x78`), removes each
  resolved key-item id from `OwnedKeyItemIDs` (broadcasting `+0x58` per
  removal), clears `+0x31a`, returns 1. If new level record is null, clears
  `+0x31a` and returns 1 without stripping.
- `0x144e12940` clamps level to `[1, max([data+0x120],1)]`, resets
  `CurrentLevelWinCount` to 0, broadcasts level change on `progress+0x120`,
  optionally notifies world (`0x144de9ec0`/`0x144ddb730`), touches `+0x41a`.
- `0x144e12a30` clamps win count to `>= 0`, ignores no-op sets, writes
  `+0x274`, updates `+0x1a0 = (CurrentRound % 10 == 0)`, touches `+0x41a`.
- Cooked data: L1 needs Silver; L2 needs Gold; L3 requires script approval,
  has `RequiredLevelWinCount 3`, needs GoddessFragment, and strips Silver+Gold
  on entering L3; L4 needs 3 wins; L5 needs 99 wins and is terminal.

### DemoBuild stub

- `0x144480680`: `32 c0 c3 cc` (`xor al,al; ret; int3`) → false; verified
  independently in probe. `0x144d90f80`: `e9 fbf6 6eff` = jmp `0x144480680`.
- `ChallengeSkipOptions` ctor immediates verified:
  `0x144de69d7` `c744246005000000c744246490010000` (5, 400) and
  `0x144de6a10` `c74424600a000000c744246420030000` (10, 800).

### Confidence / limits

- Raw offsets observed in instructions but not matched to reflected property
  names in this slice: progress `+0x1dc`, `+0x1e0`, `+0x1a0`, `+0x41a`, `+0xb0`;
  soul `+0x319`, `+0x31a`. Logic depends only on offsets.
- Broadcast payload structs and downstream world notification effects
  (`0x144de9ec0`, `0x144ddb730`) were not decoded; the model records events
  only. No blocker for the decision/mutation rules in this slice.
- Hypotheses: none required. No runtime/hardware verification on PS4.

## Changes

Added helper-scoped files only (no owner files, no original binaries/media):

- `tools/rev/p06_agent23_probe.py` — stdlib-only PE/`.pdata` raw-byte verifier
  (`--check`, `--verbose`, `--exe`, `--evidence`), 262 checks against evidence.
- `tools/rev/p06_agent23_model.py` — pure-Python reference model of the decoded
  U10/U15 rules plus vector replay CLI (`--vectors`).
- `analysis/rev/p06_agent23_u10_u15.json` — exe identity, 29 function entries
  with `.pdata` chunk spans/SHA-256, 27 raw byte checks, 10 reflected fields,
  ctor defaults, structured decoded rules, confidence labels, limits.
- `analysis/rev/p06_agent23_u10_u15_vectors.json` — 62 deterministic vectors
  covering U10 lookup/can-advance/advance/mutation and U15 condition/on-win
  add/approval/TryAdvance/setters, with expected results and state snapshots.
- `tests/rev/test_p06_agent23_u10_u15.py` — 14 unit tests (rule boundaries,
  mutations, cooked-data cross-check, evidence schema, vector replay, raw-exe
  probe skipped only if the original exe is absent).
- `docs/rev/p06_agent23_u10_u15_notes.md` — decoded pseudocode, descriptor
  table, cooked data table, corrections, limits, reproduce commands.
- `reports/helpers/p06-agent-23.md` — this report.

## Verification

Executed from `C:\dgps4-a23\repo` on branch `agent-23/help-p06` (original exe
present at the cache path; Python 3 with stdlib only for probe/tests):

```text
> python -X utf8 tools\rev\p06_agent23_probe.py --check
PASS p06_agent23_probe: exe_sha256=9c657b7870bdf0cb.. functions=29 byte_checks=27 reflection_fields=10 checks=262

> python -X utf8 tools\rev\p06_agent23_model.py --vectors analysis\rev\p06_agent23_u10_u15_vectors.json
vectors: 62 passed, 0 failed, total 62

> python -X utf8 -m unittest tests.rev.test_p06_agent23_u10_u15 -v
Ran 14 tests in 1.319s
OK
```

Key function SHA-256 prefixes confirmed by the probe (full hashes in the JSON):
`0x144e0aec0` `3231489b3237979f`; `0x144e0a690` `752527d3622a7c97`;
`0x144e08170` `7e27c371fa68f12c`; `0x144e13590` `c9047578c32ed44f`;
`0x144d72540` `cd9a897040bd2729`; `0x144d72570` `3e81edaf3c128610`;
`0x144d90be0` `a92ab999f8fed9c9`; `0x144d90b70` `5c5fe4ef5b78bd54`;
`0x144e0c540` `a29ab6a132dcae78`; `0x144d72660` `23dd88ff497f5d83`;
`0x144e2e820` `35606ba8d4efb362`; `0x144e35b20` `fd989dd18cc16312`;
`0x144e34710` `d2ed60dc806009d7`; `0x144e12940` `efcf07c24a8d6976`;
`0x144e12a30` `bfdb1a99da91a7e6`; `0x144e0d290` `4cc9ca57dd6bf176`;
`0x144e35e40` `a5dc1f4b3054938a`; `0x144de6870` `656a7c44aa4f6687`;
`0x144d0c0f0` `5f96f90e58b3116e`; `0x144cff6e0` `3b4103e615ef84de`.

Cross-checks in tests: `game_levels.json` has 5 assets, none contains
`ChallengeSkipOptions`; L1/L2/L3/L4/L5 `AdvanceCondition` and L3
`KeyItemsLostOnLevelStart` match the table above; probe skipped only when the
original exe is absent, and was observed to pass with the real exe.

## Handoff / Next steps

- Integrator/owner: reuse `analysis/rev/p06_agent23_u10_u15.json` and
  `tools/rev/p06_agent23_model.py` for the p06 final artifact; cite the
  corrections (ctor 400/800 defaults, SoulSubsystem `this`, DemoBuild `32 c0`).
- Remaining outside this helper slice: wire the modeled events into runtime
  broadcast structs, confirm `+0x319` writer and the exact payload of
  `0x142302eb0` broadcasts, and validate behavior in PS4/homebrew runtime
  (console PENDING; no hardware evidence claimed here).
- Peers: `agent-41` (DemoBuild byte correction), `agent-30`/p41 (SoulSubsystem
  ownership and TryAdvance), `agent-45`/`agent-55`/`agent-2` (p06 search
  owners) can consume this evidence without re-disassembling.
- Branch `agent-23/help-p06` delivered via `ps4-git.py deliver 23 p06`; no
  changes to `main`, `TASK.md`, `bin/**`, board files, or other agents'
  reports.

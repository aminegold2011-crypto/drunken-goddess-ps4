# p41 — RE squad: search and collection function dossier (helper agent-8)

## Summary

Independent helper slice for **p41** (branch `agent-8/help-p41`, owner agent-28
/ p06 agent-1). It adds a deterministic probe that (1) re-derives every
`BCS_ChobiCondition_*` / `BCS_ChobiCommand_*` UTFUNCTION slot-84 function VA from
shipping-exe bytes, (2) executes 129 real shipping-code vectors under Unicorn
with documented synthetic objects/stub boundaries, and (3) verifies the decoded
`CS_Serach_ConfirmFinishSearch` stool branch and the missing `CS_EVENT_060_00`
chain from `analysis/gameplay/event_scripts_decoded.json` plus `audio_cues.json`.

Result: `--check` **PASS** — slot84 235/235 resolved, peer diff vs agent-41
88/88 matched (0 mismatches), 129/129 emulation vectors, 542/542 assertions,
36/36 script checks. No owner deliverables were edited; new files only.

## Findings

### Static exe facts (reproducible)

- Exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  size 151,393,064, image base `0x140000000`, entry `0x1467cb628`,
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Slot-84 re-derivation (registration → init thunk `48 8b 09 48 85 c9 0f 85 rel32 c3`
  → ctor → vtable → `qword [vtable+0x2a0]` → `.text`): **235/235** classes
  resolved (46 conditions + 189 commands); includes base-inherited slot84 stubs
  (`0x147565030` condition / `0x147562518` command).
- Peer diff against agent-41's `origin/agent-41/help-p41:analysis/rev/search_functions.json`
  (sha256 `624930df431049a0a8c3ea97065ceb9d70ef12f93330c267e146f4ebd34e26f1`):
  all **88/88** entries (46 conditions + 42 commands) agree on `va`, `vtable_va`,
  `ctor_va`, `registration_va`, `entry_sha256_32`.
- `DemoBuild`: slot `0x144d90f80` is a 5-byte relative `jmp` to `0x144480680`;
  bytes there are `32 C0 C3 CC` (`xor al,al; ret; int3`), result false. Confirmed
  by emulation and bytes (supersedes earlier p41 prose `33 C0 C3`).
- Whole-image string scans: `KEY_GOLD`, `KEY_SILVER`, `KEY_GODDESS_FRAGMENT`
  each 1 UTF-16LE hit (0 ASCII); `CS_EVENT_060_00`, `CS_EVENT_060_01`,
  `CS_EVENT_070_00`, `CS_Serach_ConfirmFinishSearch`, `SYS_BAR_FAMROOM_STOOL`,
  `T_SRS_G_NoGradient`, `SYS_01RUL_10_00`, `SYS_01RUL_10_01`,
  `DA_FamAnim_Drink_A_Key`, `EVE_060_010` all 0 ASCII and 0 UTF-16LE hits
  (asset/localization side, not native exe).

### Emulated slot-84 semantics (129 vectors, 542 assertions, 33 classes)

Real exe bodies execute unmodified from a mapped PE in Unicorn; every synthetic
object resolver / deep-helper stub is recorded per vector (`stub_boundaries`,
`stub_calls`) and reproducible from `tools/rev/p41_agent8_emu.py`.

- **U01**: `CanResumeSearch` `0x144d909e0` → native `0x144e181a0`: true iff
  save `[progress+0x3d8]` non-null ∧ `s32[save+0x28] >= 7` ∧ `byte[save+0x280]!=0`
  (levels 6/7/8, flag 0/1, null chains covered); `SearchResumed` `0x144d92880` =
  `byte[sm+0x1f0]!=0`; `StartSearchMode`/`ResumeSearchMode` wrapper arg forwarding.
- **U05**: `RabbitMemoAcquired` `0x144d92700` reads key from global `0x148b00408`
  then native `0x144e0bdb0(subA,key)`; `RabbitHasMemo` `0x144d92640` weak ptr
  `ctx+0x80` → `0x141504aa0` → object wrapper `0x144cfc020` → `0x144e1a340`;
  `MarkRabbitMemoAcquired` wrapper forwards `subA` to `0x144e0d9c0`.
- **U06**: `SetFamInRoom` `0x144d73c80` reads serialized property `byte[cmd+0x98]`,
  native `0x144e12aa0(subA,flag)` updates `[subA+0x25c]`, sets `[subA+0x41a]=1`
  and fires event `0x142302eb0(subA+0xb0)` payload 1 only on change; wrapper
  always requests save-dirty `0x144e06500(subA)`. `SetPlayerInFamRoom` stores raw
  `byte[cmd+0x98]` at `[subB+0x210]`. `FamInRoom` getter reads `[subA+0x25c]`.
- **U10**: `ChallengeCanAdvance5/10` call native `0x144e08170(subA,5|10)`;
  `ChallengeMode` `0x144d90c50` requires `[subA+0x2d0]!=0`, `cfg+0x120>1`,
  `[subA+0x19c]==cfg+0x120`; `AdvanceChallengeRounds` `0x144d72570` forwards
  `dword[cmd+0x98]` to `0x144e0a690` then `0x144e13590(subA,count,eax)` (both
  stubbed in this vector; internal coin/winCount math is owned by agent-60).
- **U11**: `SoulEnduresRecall` `0x144d92950` builds `KEY_GODDESS_FRAGMENT` and
  calls native `0x144e2e7e0`; `HasKey`/`EverAcquiredKey` scan current `[P+0xc8]`
  vs ever `[P+0xd8]` arrays (`[P+0xd0]`/`[P+0xe0]` counts).
- **U15**: `ApproveLevelAdvance` `0x144d72660` resolves GI→container→Progress and
  native `0x144e29b80` sets `byte[P+0x31a]=1`; wrapper returns 0; it does **not**
  call `DemoBuild`.
- **U17**: `GameLevel` compare: op `byte[self+0x38]` 0..5 (=,≠,<,≤,>,≥),
  `s32[self+0x3c]` vs `s32[P+0x19c]` via native `0x14448d300` — 18 vectors
  (all true/false, invalid op 6, signed negatives, null chains);
  `NewGame`/`AfterRetry`/`LevelAdvanced` byte reads `+0x198`/`+0x199`/`+0x45a`.
- **U20**: `RemoveKeyItem` `0x144d73440` → native `0x144e342a0(P,key)` compacts
  `[P+0xc8]`/`[P+0xd0]` (memmove import thunk given memmove semantics), fires
  event `0x142302eb0(P+0x58)` on removal, requests save-dirty on Save only when
  removed; present/absent/duplicate/tail/map-miss covered.
- Additional emulated classes: `AddCoin` (`0x144d724e0` → `0x144e12810`,
  signed saturation + clamp `[0, min(INT_MAX,cfg+0xe4)]`, 8 vectors),
  `SetFamRoomDocumentsRead` (4), `FamRoomDocumentsRead` (2),
  `SetChallengeBGMLevel` (`0x144d73c10` → `0x144e12700`: writes `[subA+0x1e4]`
  and `[save+0x44]` only on change when `arg != 0 && arg <= cfg cap(3) &&
  [subA+0x19c]==cfg cap`; 6 vectors), `UseBarDrink` (9, gate
  virtual `[subB.vtable+0x2e8]` + `[subB+0xc8]==0` + `[subB+0x212]==0`, sets
  `save[+0x1e0]=1`, `[subA+0x41a]=1`, `[subB+0x212]=1`), `BarDrinkUsed` (2),
  `MarkTipAcquired`/`TipAcquired` (3+4), `LoseSearch` (3), `NewGame` (2),
  `LevelAdvanced` (2), `AfterRetry` (2), `StartSearchMode`/`ResumeSearchMode`.

### Stool branch and `CS_EVENT_060_00` (36/36 script checks)

From 126 decoded assets in `analysis/gameplay/event_scripts_decoded.json`:

- `CS_Serach_ConfirmFinishSearch` (asset 94): IF export 43 on
  `BCS_ChobiCondition_FamInRoom`; then export 8 `ShowBlackBelt`
  `SYS_BAR_FAMROOM_STOOL`; else 18 commands incl. `PlaySE SitDown`, `FadeOut 0.2`,
  `PlaySearchFamAnim DA_FamAnim_Idle_A_02`, `SetPlayerLocation (0,0,95)`,
  `SetPlayerRotation yaw -90`, `SetCameraOffset (90,-60,10)`, then switch export 49:
  - case 0 (exp 20): `DemoBuild` + `HasKey KEY_GOLD` → `CS_EVENT_060_00`.
  - case 1 (exp 21): `HasKey KEY_SILVER` + `GameLevel` → `CS_EVENT_040_00`.
  - case 2 (exp 22): `HasKey KEY_GOLD` + `GameLevel{2}` → `CS_EVENT_070_00`.
  - case 3 (exp 23): `GameLevel{3}` + `HasKey KEY_SILVER` + `HasKey KEY_GOLD` → `CS_EVENT_120_00`.
  - case 4 (exp 24): unconditional → `CS_Search_FamTalk_Normal`.
- **Original behavior for the missing target**: case 0 is the only reference to
  `CS_EVENT_060_00`, and it is dead in the shipping exe because `DemoBuild`
  always returns false (`32 C0 C3 CC`). `CS_EVENT_060_00` does not exist in the
  126 decoded scripts. Its present sibling `CS_EVENT_060_01` (asset 39, tokens
  `EVE_060_010/020/050`, `DA_FamAnim_Drink_A_Key`) is referenced only by
  `CS_EVENT_070_00` export 43 (asset 40, which also runs `CS_Search_BarDrink`
  at export 44). So the live stool path is `FamInRoom → ShowBlackBelt`; the
  else path never reaches `CS_EVENT_060_00`, and `CS_EVENT_060_01` is reached
  only via `CS_EVENT_070_00` (KEY_GOLD + level 2).
- Audio cross-check: `SitDown` cue is path-referenced by asset 94 and asset 30
  (`CS_EVENT_000_01`) in `analysis/audio/audio_cues.json` (high-strength refs).

## Changes

New helper-scoped files only (no owner/other-agent files edited):

- `tools/rev/p41_agent8_emu.py` — 2,916 lines, sha256
  `9de3874653676e151322291b5619e2150716ebd75d8e3cf222bc0871a830816d`
  (probe; deps pefile 2024.8.26, capstone 5.0.7, unicorn 2.1.4, Python 3.12.10).
- `analysis/rev/p41_agent8_emu_vectors.json` — 363,212 bytes, sha256
  `9c2a523ee87e50eae245b644bca6d931bc885947d95ce62db4c6e31b030ec651`
  (`dgps4.rev.p41_agent8_emu_vectors/1`; includes slot84 table 235 entries,
  peer diff, string scan, 129 vectors, script graph 36 checks).
- `docs/rev/p41_agent8_emulation.md` — per-class vector table, U01-U21
  contribution matrix, script graph, reproduce commands, limitations.
- `reports/helpers/p41-agent-8.md` — this report.

## Verification

Commands run (from `C:\dgps4-a8\repo`, Python 3.12.10; `pip install pefile
capstone unicorn`):

```
python tools\rev\p41_agent8_emu.py --check
  [p41-agent8] exe sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064
  [p41-agent8] slot84=235/235 peer_diff=None
  [p41-agent8] emulation vectors=129/129 assertions=542/542 script_checks=36/36
  [p41-agent8] status=PASS

git show origin/agent-41/help-p41:analysis/rev/search_functions.json > C:\dgps4-a8\peer_p41_agent41_search_functions.json
python tools\rev\p41_agent8_emu.py --check --peer-json C:\dgps4-a8\peer_p41_agent41_search_functions.json
  slot84=235/235 peer_diff=88/88
  emulation vectors=129/129 assertions=542/542 script_checks=36/36
  status=PASS

python tools\rev\p41_agent8_emu.py --emit --peer-json C:\dgps4-a8\peer_p41_agent41_search_functions.json
  emitted analysis\rev\p41_agent8_emu_vectors.json (363212 bytes)
```

- Determinism: re-emitting to a temp path produced byte-identical output
  (sha256 `9c2a523e...` both times; verified with Get-FileHash).
- Secondary cross-check: 12 of 33 emulated slot VAs overlap agent-50's
  `p41_agent50_bytefacts.json`; 12/12 agree on VA and 16-byte entry prefix; all
  33 emulated entry sha256 values re-hash from the exe with 0 mismatches.
- Failures encountered and fixed: restored workspace had an unborn `master`
  index with origin/main content untracked (`ps4-git start-task` refused);
  resolved with `git checkout -f -B agent-8/help-p41 refs/remotes/origin/main`
  and removal of stray `__pycache__`; `import pefile` initially missing, fixed
  with `pip install pefile capstone unicorn`. No probe check failures remain.

## Handoff / Next steps

- Integrated findings for owners: use the 129 vectors as executable semantic
  oracles for U01/U05/U06/U10/U11/U15/U17/U20 and the common condition/command
  set; slot84 table is independent confirmation of agent-41's 88 entries.
- Explicit remaining blockers/other-owner scope (not covered by this helper):
  U02/U03/U04 soul draw/eligibility/RNG (agent-18/13), U09 counter formulas and
  persistence Read/WriteFromSaveData (agent-60/30), U08 native trace (agent-50
  static) / BP side (agent-2), U12 Kismet (agent-2), U13 Data_PlayerSearch
  (agent-55/23), U14 asset-side `T_SRS_G_NoGradient` cooked texture proof
  (p59/agent-40/23; exe-side already 0 hits), U18/U19/U21
  (agent-2/47/45), U07/U16 asset/localization side, ChallengeSkipOptions
  400/800 cost table partial blocker (localization labels only).
- Notify p06 (agent-1), p41 owner (agent-28), and p59 (agent-40) in fleet chat
  with artifact paths and the corrected DemoBuild bytes / dead-case-0 result.

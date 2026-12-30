# p06 — agent-27 helper: U01/U09 search-mode state machine and alcohol-status evidence

## Summary

Independent helper slice for task p06: recover and validate the native
`BCS_SearchModeSubsystem` U01 state machine (resume/start/force-end/simple
predicates/ChobiContext queries) and the remaining U09 alcohol rules
(`OnUpdateAlcohol`, `UpdateAlcoholStatus`) from the original Windows UE 5.8
shipping executable.

Delivered four new files on branch `agent-27/help-p06` (base `origin/main`
`6ed57ab`), without touching the owner's files or any other helper's files:

- `tools/rev/p06_agent27_probe.py` — raw-PE static verifier plus Unicorn
  x86-64 execution harness for the shipping function bodies.
- `analysis/rev/p06_agent27_u01_u09.json` - derived evidence bundle
  (268,423 bytes, SHA-256 `9c1a01e586fa09f58621de461dd37874f569574b6e80178344178f936d7becc0`).
- `tests/rev/test_p06_agent27_u01_u09.py` - 19 JSON-only and model tests,
  plus an optional live probe static check.
- `docs/rev/p06_agent27_u01_u09_notes.md` - function map, pseudocode-level
  rules, vector matrix, corrections, and explicit limits.

Result: **99/99 static checks (including 39 raw instruction-byte anchors),
85/85 Unicorn vectors, 555/555 assertions, 32 logged stub boundaries, 19/19
unittest tests OK.** No external blocker.
All dynamic evidence is host-side emulation of the shipping Windows bytes;
PS4/console runtime execution was not in scope and is not claimed.

## Findings

### Source identity and tools

- Original binary: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- Size `151393064` bytes; SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
  image base `0x140000000`; entry point `0x1467cb628`.
- Python `3.12.10`, capstone `5.0.7`, pefile `2024.8.26`, unicorn `2.1.4`.
- No original executable or game assets are committed; only derived JSON,
  source, docs, tests and this report.

### Recovered U01 behavior

- `CanResumeFromSave` body `0x144e181a0` (wrapper `0x144d1cd00`) returns true
  iff progress subsystem (`0x144e1a2a0`) is non-null, `save = progress+0x3d8`
  is non-null, `s32[save+0x28] >= 7`, and `byte[save+0x280] != 0`.
- `ResumeFromSave` body `0x144e1e040` (wrapper `0x144d27630`): guards (progress,
  save, version, in-progress byte, first `[vt+0x2e8] == 0`), copies two local
  TArrays (strides `0x10` at save `+0x298`, `0x14` at save `+0x2b8`), gates on
  world/manager, sets `word[sm+0x1f0]=0x0101`, unconditionally recomputes
  `CurrentRound`, optionally sets bartender level, performs pre-Start status
  updates, overrides runtime `sm+0x74`/`sm+0x78` from save `+0x290`/`+0x28c`,
  calls `Start(sm, save+0x281, 0)`, clears `byte[sm+0x1f1]` at `0x144e1e30d`,
  and performs a second `[vt+0x2e8]` check. On second-check failure it rolls
  back `sm+0x74`/`sm+0x78` and clears `sm+0x1f0`/`sm+0x1f2` (`sm+0x1f1` is
  already zero from the post-Start clear) but does not revert the round write
  or pre-Start status updates. On success it copies
  `sm+0x211`/`sm+0x212` from save `+0x2c8`/`+0x2c9`, conditionally broadcasts
  `sm+0x90` then `sm+0x80`, calls board helper `0x144e1d560`, repeats status
  updates, clears `progress+0x41c` and `progress+0x1b7`, frees local arrays, and
  returns true.
- `Start` body `0x144e200f0` (wrapper `0x144d2a550`): `0x1f1` guards the path;
  when `0x1f1==0` it clears `0x1f0` before testing `Param3`. `Param3!=0` writes
  `c8=Param3`, `count=1`, and returns through `[vt+0x2f0]`. Otherwise it writes
  `c8=0` (fresh path also clears `progress+0x41c`), writes `bIsWon/0x70=Param2`,
  shows `SEARCH_COUNT` and (only when `Param2==0`) `TOILET_SEARCH` when
  `0x1f1==0` and world/text manager resolve, packs the weak player, updates
  status only when `0x70==0 && 0x1f0==0`, calls `OnUpdateAlcohol`, and cleans
  the player's `OnUpdateAlcohol` delegate with copy-tail-and-shrink removal
  before broadcasting the FName `OnUpdateAlcohol`.
- `ForceEndSearch` body `0x144e1a020` (wrapper `0x144d1e130`): if
  `s32[sm+0x78] <= 0`, no-op; otherwise stores `0`, broadcasts `(old,0)` on
  `sm+0x80` then `sm+0xa0`, and tail-calls `0x144e06500(progress)` when the
  progress accessor is non-null.
- `SkipNextSearchCostReduction` body `0x144e200e0` is exactly `c6 81 59 01 00
  00 01 c3` (`byte[sm+0x159]=1; ret`); `SetPlayerInFamRoom` `0x144e200d0` is
  `88 91 10 02 00 00 c3` (`byte[sm+0x210]=dl; ret`).
- `IsCanSearch` `0x144d23670` writes `[out] = (s32[sm+0x78] > 0)`;
  `IsSkipping` `0x144d240f0` writes `[out] = byte[sm+0x159]`, both with UFunction
  frame-code adjustment. `SetKeyItemDisplaysForceHidden` `0x144e20080` calls
  prep `0x144e181e0`, writes `byte[sm+0x15a]=dl`, resolves world, and calls
  `0x144e1b940(sm)` only when world is non-null and `(byte[world+0x18d] & 8)==0`.
- ChobiContext queries (`0x144d92880` `SearchResumed`, `0x144d92470`
  `LoseSearch`, `0x144d909e0` `CanResumeSearch`) resolve context
  `0x144d56780` -> weak `ctx+0x1e8` (`0x144d56dc0` -> `0x141504aa0`) -> `sm`.
  Null context/weak returns false. They then read `byte[sm+0x1f0] != 0`,
  `byte[sm+0xc8]==0 && byte[sm+0x70]==0`, or call `CanResumeFromSave(sm)`
  respectively.

### Recovered U09 behavior

- `OnUpdateAlcohol` body `0x144e20da0`: five guards return early
  (`byte[sm+0x1f2]!=0`, `byte[sm+0x213]!=0`, invalid weak `sm+0x68`, null
  `[status+0x340]`, null asset from `0x144e03a70`). For a valid asset:
  `new = max(1, min(trunc(s32[status+0x124] / s32[asset+0x208]) + 1,
  s32[asset+0x204]))`; writes `new` to both `sm+0x74` and `sm+0x78`; broadcasts
  `sm+0x90` with `(old74,new)` only when changed, followed by `sm+0x80` with
  `(old78,new)` only when changed.
- `UpdateAlcoholStatus` body `0x144dab010`: saves old current
  (`component+0x124`), clamps `new` at `>=0`, stores `previous` at `+0x128` as
  old current when `r8b!=0` and as clamped new current when `r8b==0`, computes
  percent `min(current/max, 1.0f)` when `max>0` else `0`, and writes state `2`
  when `ratio > 0.6f`, `1` when `ratio > 0.2f`, else `0`. It resolves weak
  owner `+0x1c8` and always broadcasts delegate `+0xd0` with the owner value.
  Float constants are checked at `0x146926338` (`1.0f`), `0x146A129CC`
  (`0.6f`), `0x1469698A0` (`0.2f`). Strict-`>` boundaries are covered by
  vectors at 20/21/60/61 percent and clamped 150 percent.

### Corrections / clarifications to the owner U01/U09 bundle

Compared against the final owner bundle
`origin/agent-1/p06:analysis/gameplay/search_rules_recovered.json` at
`160112a` (SHA-256
`00c27d5b6a7bb44ac7fb0a3acb575313924e042fb6a78c9d1bb71878550e2d03`, read as
a local comparison copy; byte-identical to the comparison file we inspected).
These are the points our exe decode and vectors require to be stated exactly:

1. `CurrentRound` (`p+0x26c`) is **always** assigned
   `s32[p+0x270] + (save+0x281==0 ? 1 : 0)` via getter `0x144e0a7a0`; it is not
   conditional on the previous `CurrentRound` being zero and is not a
   modification of the old `CurrentRound`. Probe initializes `CurrentRound=3`,
   `ClearedRound=12`, and shows the final write is 12 (with `save+0x281!=0`)
   or 13 (with `save+0x281==0`).
2. `+0x1b7` and `+0x41c` are **progress-subsystem** bytes, not save fields.
   `ResumeFromSave` clears `progress+0x41c` and `progress+0x1b7`; `Start`
   clears `progress+0x41c` on its fresh path.
3. `Start` never clears `sm+0x1f1`; it only reads it. `ResumeFromSave` writes
   `byte[sm+0x1f1]=0` after `Start` returns and before the second
   `[vt+0x2e8]` call.
4. `Start` clears `sm+0x1f0` only when `sm+0x1f1==0`, and does so before
   checking `Param3`. With `1f1!=0` and `Param3!=0`, `1f0` is left untouched,
   `c8=Param3`, `count=1`, and it returns early. With `1f1!=0` and `Param3==0`
   it continues at `0x144e2013a` rather than returning (skips progress reset,
   text block, and status reset, but still reaches manager/OnUpdateAlcohol/
   cleanup/broadcast).
5. Delegate cleanup is copy-tail-and-shrink (the original tail entry lands in
   the removed slot; final order is not stable compaction). The
   `start_cleanup_remove_loop` vector ends with `[original entry0, original
   entry4]`, three 16-byte memmoves, three shrink calls with new counts
   `[4,3,2]`, and keeps the final broadcast.
6. `OnUpdateAlcohol` floors at 1 even when `asset+0x204==0`, broadcasts only
   changed fields, and always orders `+0x90` before `+0x80`.
7. Owner U09 does not state an `UpdateAlcoholStatus` rule. Our recovered body
   `0x144dab010` sets `previous` to old current for `r8b!=0` (not to its prior
   previous field) and to clamped new current for `r8b==0`; the state
   thresholds are strict `>` at `0.2f` and `0.6f`, and the result is always
   broadcast via `+0xd0` after weak owner resolve.
8. `ForceEndSearch` checks `count <= 0` (negative is also a no-op), broadcasts
   `(old,0)` on both `+0x80` and `+0xa0`, and only then resolves progress for
   the tail call `0x144e06500`.

### Reflection offsets confirmed

Class registration records parsed from the exe (counts are offset-bearing
property records / raw descriptor slots scanned): `BCS_SearchModeSubsystem`
(`0x1478faf90` / `0x144d061c0`, 15/20) gives `MainGamePlayer 0x68`,
`MaxSearchCount 0x74`, `CurrentCanSearchCount 0x78`,
`OnSearchCountChanged 0x80`, `OnMaxSearchCountChanged 0x90`,
`OnSearchExhausted 0xa0`; `BCS_MainGameSubsystem` (`0x1478e77d0` /
`0x144d01be0`, 50/62) gives weak `Player 0xb0`, weak `Bartender 0xb8`,
`Board 0x2a8`, `MainGameRule 0x2d0`; `BCS_MainGameRuleDataAsset`
(`0x1478e7960` / `0x144d040b0`, 38/60) gives
`MaxSearchAvailableCount 0x204`, `SearchAvailableCountDenominator 0x208`;
`BCS_DrinkerStatusComponent` (`0x1478a5250` / `0x144ce8a90`, 24/31) gives
`OnUpdatedAlcohol 0xd0`, `AlcoholCurrent 0x124`, `AlcoholPrevious 0x128`,
`AlcoholMax 0x12c`, `AlcoholCurrentPercent 0x130`, `AlcoholState 0x1a0`;
`BCS_Drinker` (`0x1478aa500` / `0x144ce7a90`, 4/4) gives `DrinkerStatus 0x340`;
`BCS_PlayerProgressSubsystem` (`0x1478f6f40` / `0x144cfba40`, 63/74) gives
`CurrentRound 0x26c`, `CurrentLevelWinCount 0x274`, `SaveData 0x3d8`.
`bIsWon` is a BoolProperty with bitfield metadata and no direct byte offset
from the parser; its byte offset `0x70` is established by Start writes and the
LoseSearch/vector reads.

## Changes

New files only:

- `tools/rev/p06_agent27_probe.py` — standalone deterministic probe with
  `--check` and `--emit --out <json>` modes; `PEImage` static/byte checks and
  `Emulator` Unicorn execution with logged stub calls.
- `analysis/rev/p06_agent27_u01_u09.json` - 268,423-byte derived artifact:
  source identity, tool versions, 99 static checks/facts, function entry
  bytes/hashes, 39 key instruction-byte anchors with first-instruction
  disassembly, reflection descriptors, constants, 85 vectors with per-check
  results and logged call records, and stub-boundary summary.
- `tests/rev/test_p06_agent27_u01_u09.py` - 19 tests validating schema/source
  hash, function addresses/hashes, key instruction-byte anchors, descriptor
  slot counts and offsets, static checks, vector totals, independent Python
  models for OnUpdateAlcohol/UpdateAlcoholStatus/CanResumeFromSave, U01 state
  contracts, and live `--check` when the exe and Python dependencies are
  available.
- `docs/rev/p06_agent27_u01_u09_notes.md` — full evidence notes and limits.
- `reports/helpers/p06-agent-27.md` — this report.

No owner/shared files were edited. No binaries/assets were committed.

## Verification

Commands run from `C:\dgps4-a27\repo`:

```powershell
python tools\rev\p06_agent27_probe.py --check
python tools\rev\p06_agent27_probe.py --emit --out analysis\rev\p06_agent27_u01_u09.json
Get-FileHash analysis\rev\p06_agent27_u01_u09.json -Algorithm SHA256
python -m unittest tests.rev.test_p06_agent27_u01_u09 -v
```

Observed results:

```text
STATIC: 99/99
STATIC: 99/99
VECTORS: 85/85  ASSERTIONS: 555/555  STUB_BOUNDARIES: 32
  U01_canresume: vectors=7 checks=15/15
  U01_chobi_queries: vectors=12 checks=40/40
  U01_forceend: vectors=5 checks=22/22
  U01_resume: vectors=12 checks=176/176
  U01_setkey: vectors=4 checks=24/24
  U01_simple: vectors=8 checks=13/13
  U01_start: vectors=12 checks=108/108
  U09_onupdate: vectors=14 checks=69/69
  U09_status: vectors=11 checks=88/88
OUT: analysis\rev\p06_agent27_u01_u09.json bytes=268423 sha256=9c1a01e586fa09f58621de461dd37874f569574b6e80178344178f936d7becc0
```

Two independent `--emit` runs to temp files produced byte-identical JSON with
the same SHA-256 (`9c1a01e5...7becc0`).

`python -m unittest tests.rev.test_p06_agent27_u01_u09 -v`:

```text
Ran 19 tests in 0.305s
OK
```

Boundary honesty: all 32 external stubs are logged in the JSON per vector and
listed in `summary.stub_boundaries` / `docs/rev/p06_agent27_u01_u09_notes.md`.
They include engine services whose real side effects are not executed:
progress/world/manager/game-rule accessors, weak-pointer valid/resolve/pack/keep,
TArray alloc/free/copy/memmove/shrink, UFunction text/FName/delegate helpers,
bartender/board helpers, key-display refresh, virtual `[vt+0x2e8]`/`[vt+0x2f0]`,
Chobi context getter, and status/onupdate boundaries where explicitly stubbed
in call-order vectors. The OnUpdateAlcohol GC keepalive branches behind global
flags and the denominator-zero divide edge were not exercised; cooked data
`DA_MainGameRule` has denominator 5 and max 4. Out of scope and owned by
peers: persistence `WriteToSave`/`ReadFromSaveData`, `ReduceSearchCount`,
`RefreshKeyItemDisplays` body, outer interact-point glue, asset-side checks,
and NoGradient/`CS_EVENT_060_00`.

## Handoff / Next steps

- Integrator: merge branch `agent-27/help-p06` (additive files only).
- Owner agent-1 / p06 maintainers: fold the eight corrections above into
  `analysis/gameplay/search_rules_recovered.json` and the recovered rules doc;
  the main semantic items affecting runtime parity are unconditional round
  recomputation, progress-vs-save offsets for `0x1b7`/`0x41c`, Start/Resume
  `0x1f0`/`0x1f1` ordering, copy-tail cleanup order, and strict alcohol-state
  thresholds/previous semantics.
- Next probes if needed: complete UFunction wrapper bodies beyond entry checks
  and executed wrapper-forward vectors; exercise `OnUpdateAlcohol` GC-keepalive
  paths by setting the shipping global flags; probe zero/negative denominator
  behavior only if an invalid asset can reach `OnUpdateAlcohol`.
- No PS4 console validation is claimed; host Unicorn and static PE evidence are
  deterministic and reproducible with the commands above.

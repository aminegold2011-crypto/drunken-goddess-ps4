# p45 — agent-22 helper: BCS_PlayerProgressSubsystem save/load orchestration + MySaveModule path/migration

## Summary

Independent, stdlib-only exe verification of the p45 slice assigned to agent-22:
`BCS_PlayerProgressSubsystem` save/load orchestration (`BCS_SaveGame`), the
SaveDataVersion writer/loader rules, corrupt/newer refusal, default object
creation, GameData/ChallengeData slot routing, and the MySaveModule active
`.sav` path + legacy directory migration.

All findings below are from static disassembly and raw-byte anchors in the
pinned shipping executable:

- `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- size `151393064` bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`.

Deliverables (new files only, disjoint from owner agent-54 and other helpers):

- `tools/rev/p45_agent22_probe.py` — deterministic PE-mapped probe (119 byte/
  rel32 anchors, 13 string anchors, 68 reflection descriptors, 9 version gates,
  17-row version matrix, 12 policy self-checks). Supports default summary,
  `--json`, `--write`, `--check`.
- `analysis/rev/p45_agent22_save_orchestration.json` — pinned evidence
  (106050 bytes, sha256 `95c500103dc2549c6bcb9f9bf921673a6ffdb8f9f35eb883f16c7c7c7479aaf3`).

Headline: **the original subsystem writer stamps `SaveDataVersion = 19 (0x13)`
at all five populate/write sites, and the loaders only compare signed lower
bounds (1/2/3/5/7/14/19) with NO upper-bound or newer-version refusal.** The
p12/p73 typed host policy "valid 0..3; >3 refused UNSUPPORTED_VERSION" is host
policy, not original behavior, for `BCS_SaveGame`.

## Findings

### 1. `SaveDataVersion` reflection layout (confirmed)

- UPROPERTY descriptor array at `0x1478e0598` has 69 entries: entry 0 = method
  pointer `0x144d0b1b0`; entries 1..68 are descriptors (48 non-template, 20
  template with zero flags).
- Descriptor layout used: name ptr `+0x00`, flags u64 `+0x10`, type u32 `+0x18`,
  dim u16 `+0x30`, offset field u16 `+0x32`, aux u16 `+0x34`, aux2 u32 `+0x38`.
- `SaveDataVersion` descriptor `0x1478de9e0` (name ptr `0x1478e1480` ASCII
  `SaveDataVersion`), flags `0x0010000001000004`, type 3 `IntProperty`, dim 1,
  offset field `0x28`. Duplicate registration `0x1479273c0` (flags
  `0x0010000001000014`, type 3, dim 1, offset `0x28`).
- Offset is confirmed by raw x86 stores to `[obj+0x28]` (below). The 48
  non-template reflection descriptors differ from the p12/p73 usmap count of
  46 properties; not reconciled here (does not affect the offset).

### 2. Writer paths: all stamp 19 (`0x13`) — confirmed

The five subsystem populate/writer paths each write dword `0x13` to `[obj+0x28]`:

| Function | Store VA | Bytes |
|---|---|---|
| `0x144e0608a` | `0x144e06242` | `c7402813000000` |
| save entry `0x144e06510` (cold `0x144e06618`) | `0x144e06799` | `c7402813000000` |
| `0x144e0f912` | `0x144e0fc19` | `c7402813000000` |
| `0x144e10844` | `0x144e10bb1` | `c7402813000000` |
| `0x144e13730` | `0x144e13740` | `c7422813000000` |

Save entry `0x144e06510` is called from `0x144e094d3` (func `0x144e09390`, new/
reset), `0x144e0de47` (func `0x144e0dd60`, save after mutation), `0x144e0e063`
(func `0x144e0e010`, challenge save), and tail-jumped from `0x144e0fccb`
(func `0x144e0f912`). It reuses `[this+0x3d8]` if non-null, otherwise
`BCS_SaveGame::StaticClass(0)` (`0x144d0b220`, `/Script/Bacchus.BCS_SaveGame`,
`+0x144e06538`) -> `NewObject 0x14287b1f0` (`0x144e0655d`) -> cast
(`0x144e0656c`) -> store `[this+0x3d8]` (`0x144e065a8`), then routes to
`[this+0x3e0]` (mode 0) or `[this+0x3e8]` (mode 1), populates fields, copies
OneNightCount via `0x144e09c70` (`0x144e06779`), and stamps 19. An existing
object is always re-populated and re-stamped, so any prior `SaveDataVersion`
value is overwritten on these paths.

### 3. Loader version gates: lower bounds only, no refusal — confirmed

`ApplyLoadedSave 0x144e11a60` requires `[this+0x3d8] != null`; all compares on
`[save+0x28]` are signed lower-bound tests (`jl`/`jge`), with no compare/refusal
for newer values:

| Gate | VA | Bytes | Branch meaning |
|---|---|---|---|
| v<1 | `0x144e11c44` | `44397a287d` | v<1 legacy defaults |
| v<2 | `0x144e11acf` | `837828027d09` | v<2 legacy Coins cap branch |
| v<3 | `0x144e11bcb` | `837828037c08` | v<3 derives `+0x240` from max(0, AlcoholMax - +0x23c); v>=3 reads `+0x1c0` |
| v<5 | `0x144e12123` | `837828057d0f` | v<5 calls `0x144e0d030` and sets `[this+0x41b]=1`; v>=5 skips |
| v>=19 | `0x144e11c06` | `837a28137c06` | v<19 `jl` skip; v>=19 enables post-19 LP clamp path when `sil!=0` |
| v<7 (reset) | `0x144e0de7d` | `837a28077d6c` | v<7 resets 0x50-byte SearchState at `save+0x280` via `0x144e04bc0` |
| v<7 (getter) | `0x144e181ba` | `837828077c10` | v<7 returns false; v>=7 requires byte `save+0x280 != 0` |
| v<7 (restore) | `0x144e1e070` | `837828070f8c09040000` | v<7 legacy early path |
| v<14 | `0x144e16c20` | `837e280e4c8be00f8c` | v<14 legacy; v>=14 reads search fields `save+0x2b8/+0x2c0` |

Consequences: values `>= 19` (19, 20, 100, `0x7fffffff`) take the identical
latest branch; negative int32 values (`-1`, `-2147483648`) take all legacy
branches; v4/v5/v6 take legacy migration flag (v<5) and SearchState reset
(v<7), and are not refused. `reset helper 0x144e0de70` is null-safe and rejects
nothing on version.

### 4. Slot routing, class cast and ChallengeData rules — confirmed

- Subsystem ctor `0x144d11460`: vptr `0x14790b3c0`; zeroes `+0x3d8/+0x3e0/+0x3e8/+0x3f0`;
  slot strings `GameData` at `+0x3f8` (W:GameData, `0x14692b208`) and
  `ChallengeData` at `+0x408` (W:ChallengeData, `0x147919c08`).
- **GameData loader `0x144e0e300`**: `call 0x144480680` (`0x144e0e30d`).
  That stub's bytes are `32 c0 c3 cc` (`xor al,al; ret` = **false**; reached via
  jmp `0x144d90f80`), so the `jne 0x144e0e3d7` early-return-true is NOT taken in
  shipping. Then guard byte `[this+0x419]!=0` -> false (`0x144e0e31a`); if
  `[this+0x3f0]==0` returns true without loading (`0x144e0e326`); if
  `[this+0x3e0]!=0` reuse; else `LoadGameFromSlot 0x1428905b0(&+0x3f8,0)`
  (`0x144e0e345`); cast via `BCS_SaveGame::StaticClass(0)` (`0x144e0e354`);
  null/cast mismatch -> false; calls `0x144e0de70(this,obj)` (`0x144e0e3aa`)
  then tail-jumps `SetActiveSave 0x144e13420(this,0,obj)` (`0x144e0e3c5`).
- **ChallengeData loader `0x144e0df20`**: first calls gate `0x144e0c3a0`
  (`0x144e0df2d`, requires manager `[this+0x2d0]`, `[manager+0x248]!=0`, that
  int present in `AchievedEndingIDs` at `save+0x158/+0x160`); guard `+0x419`;
  if mode `+0x3f0==1` sets byte `+0x232=1` and returns true (`0x144e0df47/
  0x144e0df50`); else if `[this+0x3e8]==null` requires slot-exists
  `0x144e09b30` (`0x144e0df71`); loads slot `+0x408` via `0x1428905b0`
  (`0x144e0df8f`); **casts via `BCS_SaveGame::StaticClass(0)`** (`xor ecx,ecx`
  `0x144e0df9c`, `call 0x144e0d0b220` at `0x144e0df9e`) — this resolves the p12
  open item (ChallengeData slot is `BCS_SaveGame`, not a challenge class);
  calls `0x144e0b640` = `max(1,[manager+0x120])` (`0x144e0dfcb`) and rejects
  `[obj+0x30] != eax` (`GameLevel`, `0x144e0dfd0`); calls reset helper
  (`0x144e0dfdb`), `SetActiveSave(this,1,obj)` (`0x144e0dfe8`), sets `+0x232=1`;
  all failures return false at `0x144e0dff5` without setting `+0x232`.
- `SetActiveSave 0x144e13420`: guard `+0x419` -> false; if `+0x3f0==mode`
  returns true; otherwise moves/clears slots, sets mode/`+0x3d8`/active pointer,
  calls `ApplyLoadedSave this,1` when `+0x3d8!=0` (`0x144e13544`), copies
  `[save+0x1b4]` to `[this+0x260]` (`0x144e13570`), clears `+0x232`
  (`0x144e13576`).
- `SaveGameData 0x144e0d150`: picks `[this+0x3e0]`, else `[this+0x3d8]` only
  when mode `+0x3f0==0`; requires `0x144e0c3a0` true, non-null object, and byte
  `[obj+0x1b0]==0` (then sets it to 1); normal path calls
  `0x14289af20(obj,&this+0x3f8,0)` (`0x144e0d1f7`), which calls
  `SaveGameToMemory 0x14289ad60` (`0x14289af46`) and raw save-system
  vtable+0x28 slot write; fallback listener `0x144e0e6a0` + `0x144e0e3f0`;
  slot is always `+0x3f8` (`GameData`).
- Delete/reset `0x144e09660`: clears `+0x1b0/+0x1b8/+0x1c0/+0x1c8/+0x1d4`,
  requires `+0x418==0 && +0x419==0`, calls GameData loader if mode==1, deletes
  existing slots `+0x408` (`0x144e096f3`, not DemoBuild) and `+0x3f8`
  (`0x144e09752`, then `0x144e11540`).
- Async refresh `0x144e13350`: guards `+0x418/+0x419`, calls GameData loader if
  mode==1, caches/restores `+0x254` around `0x144e106f0`, success path
  `0x142f057b0 -> 0x144e124c0`.

### 5. Corrupt/newer/default rules (confirmed for inspected path)

- **No checksum or compression envelope**: slot writes are raw `SaveGameToMemory`
  bytes via save-system vtable+0x28; generic loader `0x1428905b0` checks magic
  dword `0x53415647` (`GVAS`) at `0x142890768` (`817c2460475641537411`) only.
- **Bad magic / truncated / wrong class**: loader returns null; GameData loader
  returns false with `+0x3e0` null; ChallengeData returns false without setting
  `+0x232`; no default object is substituted on load failure. Wrong class is
  rejected by the `BCS_SaveGame` cast. (Matches p73 probe31 live observations.)
- **GVAS FileVersion**: `cmp dword [rsp+0x54],3; jl` at `0x1428902f1`
  (`837c2454037c10`), no upper-bound refusal; matches p73 probe31 (v2 rejected,
  v4 accepted). Host strict refusal is host policy.
- **Default SaveGame object creation**: on first save when `[this+0x3d8]==null`,
  the subsystem allocates a default `BCS_SaveGame` via `StaticClass(0)` +
  `NewObject` (see section 2). There is no on-disk default file written by the
  loaders; defaults are in-memory branches of `ApplyLoadedSave` (legacy defaults
  for v<1: `+0x19c=1`, qword `+0x1d8=1`, `+0x1e0=0`, `+0x1e4=0`,
  `+0x274=max(0,[save+0x2c])`; etc.).

### 6. MySaveModule paths and migration (confirmed)

- Active path builder `0x1461b1090(this, out, slot)`:
  - reads env var `W:LOCALAPPDATA` (`0x1474c7a78`) via `0x14131acf0`
    (`0x1461b10c3`); empty env selects empty FString `0x146922a20`;
  - joins 5 segments via `0x1412c6290` (`0x1461b114e`):
    `[%LOCALAPPDATA%, "..", "LocalLow", "AllianceArts", "PUKEY_GODDESS_SHOT_TRICK"]`
    (strings `0x146939da8`, `0x1474c7ad0`, `0x14793b368`, `0x147936a30`);
  - formats filename with `"%s.sav"` (`0x147e4d210`) via `0x1411756b0`
    (`0x1461b1161`); joins dir+filename (`0x1461b11a1`);
  - calls migration helper `0x1461b0cf0` under critical section `0x148b37c88`
    (`0x1461b1246`), stores result bool at `0x148b37c84` (`0x1461b1252`).
  - Resulting slots: `%LOCALAPPDATA%\..\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK\GameData.sav`
    and `...\ChallengeData.sav`.
- Legacy migration helper `0x1461b0cf0`:
  - if active dir exists (platform vtable+0x118 at `0x1461b0e08`), return true;
  - else build `%LOCALAPPDATA%\..\LocalLow\AllianceArts\DrunkenGoddessReflux`
    (`0x147e4d1e0`) via `0x1412c6290` (`0x1461b0df0`);
  - if legacy dir missing return true;
  - enumerate `*.sav` (`0x14705fad0` at `0x1461b0e74`, `0x1411b0700` at
    `0x1461b0e5c`, file-enum vtable slot `+0x78` at `0x1461b0e7f`);
  - copy/move each entry to active dir via platform vtable `+0x208`
    (`0x1461b0fc2`); on failures>0 invoke vtable `+0x1f8` (`0x1461b101e`);
    return true (`b001` at `0x1461b106d`).
  - Copies only `.sav` files; does not touch INI files and does not rename/delete
    the legacy dir. Desktops-only: no PS4/Orbis path is present in these
    functions; console save root remains host policy (console-PENDING).

### 7. Cross-check with p12/p73 and existing probes

- **p12/p73 SaveDataVersion policy conflict**: p12 docs say valid 0..3 / >3
  `UNSUPPORTED_VERSION`; p73 docs refuse >3 in host and mark ">3 not probed".
  Exe evidence above contradicts this as original behavior for `BCS_SaveGame`:
  writer emits 19 and loaders never reject newer values. Host codecs should
  document the divergence; typed refusal of >3 must not be presented as faithful
  original validation. p12's `<0 => VALIDATION_FAILED` also has no exe refusal
  branch (negative values take legacy branches).
- **v3 capture provenance**: scanned 73 `C:\dgps4-a51\probe_out\*.sav` over SSH.
  Only four files contain a `SaveDataVersion` tag: two identical `BCS_SaveGame`
  captures (`reloaded_scalars.sav`, `bcs_savegame_scalars.sav`, 2327 B, sha256
  prefix `1b01c3b0`, value 3) and two identical `BCS_SystemSaveGame` captures
  (`p31_i_system_class.sav`, `systemsave_culture.sav`, 1869 B, sha256 prefix
  `d007c2b8`, value 3; separate class, out of scope). `probe17.js` on agent-51
  builds `saveObj()` with generic `SaveGameToMemory 0x14289ad60`, loads a
  hardcoded GVAS hex via `0x142890130`, mutates fields, and re-saves as
  `reloaded_scalars`; the v3 came from the hand-built fixture and was preserved
  by the generic serializer. It bypasses the subsystem populate paths, so it
  must not be cited as the subsystem writer's value. The 35 default
  `bcs_savegame_default` captures (sha `f447f99c...`) have zero properties and
  give no version evidence.
- **ChallengeData class open item**: resolved — `BCS_SaveGame` (see section 4).
- **DemoBuild claim**: p12/p73 notes saying stub `0x144480680` returns true are
  wrong; bytes `32 c0 c3 cc` return false (confirmed independently in chat by
  agent-23).
- **FileVersion**: p73 probe31 v4 accepted / v2 rejected matches the generic
  loader's `<3` compare with no upper bound.
- **Existing main probes**: ran `python tools/save/run_host_tests.py` on clean
  main @6ed57ab — 2/2 ctest targets passed; `dg_save_tests.exe`: 31 tests,
  1186 checks, 0 failed. These are host codec tests and do not test the
  BCS_SaveGame subsystem writer value; agent-22 did not modify `tools/save` or
  `tests/persistence`.
- **p73 fixtures**: `bcs_savegame_scalars.sav` / `bcs_savegame_search_state.sav`
  encode `SaveDataVersion=3` from the generator; they remain valid syntax
  fixtures but are not faithful subsystem-writer value fixtures.

## Changes

New helper-only files on branch `agent-22/help-p45` (no owner files, no binary
game data, no edits to `tools/save`, `tests/persistence`, or other agents'
files):

- `tools/rev/p45_agent22_probe.py` (70789 bytes, sha256
  `ff5395b84d98bbb59ef57864a8992133b0955509a6efb262bee75dab5146c059`)
- `analysis/rev/p45_agent22_save_orchestration.json` (106050 bytes, sha256
  `95c500103dc2549c6bcb9f9bf921673a6ffdb8f9f35eb883f16c7c7c7479aaf3`)
- `reports/helpers/p45-agent-22.md` (this report)

The probe is read-only on the original exe, rejects any non-pinned exe
(size/sha256/base check, exit 3), emits deterministic JSON without timestamps
or machine paths, and `--check` fails if the committed JSON is stale.

## Verification

Run from `C:\dgps4-a22\repo` (Python 3.12, Windows):

```
python tools\rev\p45_agent22_probe.py
PASS p45 agent-22 probe: PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
  sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 base=0x140000000
  anchors=119 strings=13 descriptors=68 (top=48, template=20)
  SaveDataVersion @ +0x28; writer stamps=5 all value=19; gates=9; upper_bound_refusal=False
  policy rows=17 checks=12 all_pass=True
  evidence json would be 106050 bytes -> C:\dgps4-a22\repo\analysis\rev\p45_agent22_save_orchestration.json

python tools\rev\p45_agent22_probe.py --write
wrote C:\dgps4-a22\repo\analysis\rev\p45_agent22_save_orchestration.json (106050 bytes)

python tools\rev\p45_agent22_probe.py --check
PASS check: p45_agent22_save_orchestration.json matches regenerated evidence (106050 bytes)

python -m py_compile tools\rev\p45_agent22_probe.py
(exit 0)

python tools\save\run_host_tests.py
100% tests passed, 0 tests failed out of 2
[PASS] ... (31 test names)
Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0
```

Failures fixed during development (recorded for reproducibility): the first
probe draft concatenated two `def main()` lines (IndentationError), had a
13-hex-char anchor typo for `reset_helper_head` (fixed to `4885d2747f55488bec`),
and referenced a writer stamp anchor by the wrong key (`writer_stamp_save_entry`
-> `save_entry_stamp_19`); all three were corrected before `--write`/`--check`
passed.

Evidence JSON was parsed back with `json.load`: keys `schema, task, agent,
role, slice, target, verification, headline_findings, anchors, strings,
bcs_savegame_class, property_layout, version_model, orchestration,
corrupt_and_default_rules, paths, cross_check, open_items`; 119 anchors, 13
strings; descriptor `0x1478de9e0` offset `0x28`; matrix v3 has
`exe_rejects_newer_version=False`, v19 enables `applysave_v_ge_19`.

## Handoff / Next steps

Owner agent-54 should fold these into `analysis/rev/save_functions.json` and
`docs/rev/save_dossier.md`:

- `BCS_SaveGame.SaveDataVersion` = IntProperty at UPROPERTY `+0x28`; subsystem
  populate/write paths always stamp `19`; loader/ApplyLoadedSave only compare
  signed lower bounds (1, 2, 3, 5, 7, 14, 19) and do not refuse newer values.
- ChallengeData slot `+0x408` is `BCS_SaveGame` and checks GameLevel
  `max(1,[manager+0x120])`; GameData slot is `+0x3f8`; DemoBuild stub returns
  false (`32 c0 c3 cc`).
- No checksum/compression in raw GVAS slot writes; bad magic/truncation/wrong
  class reject with load failure and no on-disk default substitution; default
  object is allocated in memory at save entry when `+0x3d8` is null.
- MySaveModule active path and legacy `DrunkenGoddessReflux` migration bytes.
- Correct/annotate p12/p73 host policy divergence on `SaveDataVersion` and
  `FileVersion`, and the `reloaded_scalars.sav` v3 provenance.

Explicit blockers / not done in this slice (all stated in JSON `open_items`):

- No live runtime execution per SaveDataVersion was done by agent-22; branch-
  level exe proof only. Next probe: load crafted BCS_SaveGame GVAS with
  `SaveDataVersion` in `{-1,0,3,4,7,14,19,20}` through `0x144e0e300`/
  `0x144e13420` under an isolated LOCALAPPDATA and observe fields/restamp.
- `SaveGameData 0x144e0d150` continuation past `0x144e0d290`, listener
  `0x144e0e6a0` internals, and the full async refresh tail
  (`0x142f057b0 -> 0x144e124c0`) were not fully mapped.
- Reflection descriptor count (48 non-template) vs p12/p73 usmap count (46)
  not reconciled; `BoolProperty` storage encoding not decoded here.
- `BCS_SystemSaveGame` writer (its captures show value 3) and
  `BCS_GameUserSettings` INI serialization are separate classes (owners
  agents 11/34/44/53); do not generalize `BCS_SaveGame=19` to them without
  their own writer evidence.
- PS4/Orbis save root path is host policy; Windows path/migration only is
  exe-backed (console-PENDING).

Chat notifications posted in `#p45`, `#p12`, `#p73` with the summary and exact
file paths.

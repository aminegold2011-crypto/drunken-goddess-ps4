# p45 helper (agent-44) — BCS_GameUserSettings native table bodies

## Summary

Independent helper slice for task `p45`: exe-verified reverse engineering of all
31 entries in the `BCS_GameUserSettings` native function table at `0x1479065f0`
and the helper bodies those thunks reach. Work is additive on branch
`agent-44/help-p45` (created from `origin/main` at `6ed57ab`); owner agent-54's
delivered work (`origin/agent-54/p45` at `96de3f3`) and all other agents' files
were left untouched. `SaveSettings` (`0x144d19b70`) and the
`BCS_GameUserSettings` vtable overrides (`0x144d18570`, `0x144db6f80`,
`0x144db75b0`) remain out of scope (owner/agent-50 slice).

Pinned source binary (not committed): `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size `151,393,064` bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`. Tooling: Python 3.12.10; capstone 5.0.7 and pefile 2024.8.26
used during recovery only (the committed probe is stdlib-only).

Delivered artifacts (all under new `p45_agent44_*` paths):

| Path | Bytes | SHA-256 |
|---|---:|---|
| `tools/rev/p45_agent44_probe.py` | 78,856 | `340aa8b656c634c85eb4433d343103ebbced30889ca3ff1cfed8a3c74a3d4901` |
| `analysis/rev/p45_agent44_bcs_settings.json` | 73,824 | `0d25bbe79e7bcc536e20dba26f90a011c77e4df38a3eccec9cad825b034e78e2` |
| `docs/rev/p45_agent44_bcs_settings.md` | 30,153 | `319436aaa97cf2e00781f6696a39e3a6524d2fd33286de7b8a94f97e7b8f65b3` |
| `tests/rev/test_p45_agent44_bcs_settings.py` | 11,744 | `a37bd73a9dbe942692ab51b322789004cc21c45af1d5bc7a454b6d91f6826da0` |
| `reports/helpers/p45-agent-44.md` | — | this report |

## Findings

Confirmed against the pinned exe:

- **Table length and entries.** All 31/31 16-byte entries at `0x1479065f0`
  parse as `{FName char* name, thunk VA}` and match expected ASCII strings and
  thunk addresses. Entry 31 would start at `0x1479066e0`; the table ends at
  `0x1479067e0` where the UTF-16 class name `BCS_GameUserSettings` begins
  (verified in the PE image), establishing the count of 31.
- **Thunks to cores.** 29/29 non-inline thunks contain an `E8 rel32` call whose
  target equals the recorded core VA (call sites listed in the JSON/dossier).
  Entries 16 (`IsSpecialScreenEffectEnabled`, thunk `0x144d241b0`) and 29
  (`SetSpecialScreenEffectEnabled`, thunk `0x144d29a70`) are implemented inline
  in the thunk with no core call.
- **Anchors/constants/strings.** 117/117 code anchors match exact machine-code
  bytes: 31 thunk starts, 29 core starts and 57 targeted body snippets
  (2,870 bytes / 803 instructions total, not a full dump). 13/13 IEEE-754
  constants and 4/4 UTF-16 string anchors match.
- **Reference models.** 22 helper bodies and the recovered arithmetic are
  modeled in pure Python and pinned by 21 vector groups / 151 hand-derived
  cases (frame rate, window mode, sensitivity clamp/curves, quality index,
  search FOV/move-speed snap grid, text speed/reveal step/interval, resolution
  percent/scaled pair/scale, benchmark multiplier, quality level index,
  benchmark candidate scan, move-key presets, clamps/min).
- **Body-level semantics** documented in `docs/rev/p45_agent44_bcs_settings.md`:
  - `GetFrameRateIndex`/`SetFrameRateIndex` (`<=30.0f` -> 0; VSync -> 1/2; set
    index 0 -> `(VSync=0, 30.0f)`, 1 -> `(1, 60.0f)`, 2 -> `(1, 0.0f)`, any
    other -> `(1, 60.0f)`).
  - Window mode get/set mapping and helper `0x14289b550`; raw mode from
    `0x1428838a0` always 0/1/2.
  - Look sensitivity clamp `[1,10]` (+0x1d4 mouse / +0x1d8 gamepad), curve
    arrays at config `+0xd8` / `+0xe8`; `SetLookSensitivityAll` writes both.
  - Move-key preset lookup over config `+0x128` stride `0x58` count `+0x130`;
    getter returns stored name, or first preset if stored name is unknown in a
    non-empty array (0 only if empty); setter validates/stores `[this+0x1ec]`
    then runs notification/compaction globals and subsystem callbacks.
  - Text speed table at config `+0xc0` stride 12 (`{f32 value, i32 n, u8 flag}`),
    fallback `{0.1f, 1, 0}`; `GetTextSpeedParam` reads only `this+0x1c0`,
    while helper `0x144db74a0` honors `this+0x200` + config `+0xd0`.
  - Text reveal step/interval (`0.001f`, `0.1f`, `1/15f`, `1/30f` constants),
    `AdvanceTextReveal`/`AdvanceTextRevealCount` call `0x144db6bf0` /
    `0x144db6d50` and `GetTextRevealIntervalSeconds` calls `0x144db7e00`.
  - Borderless resolution `{w,h}` at `this+0x1f4`; `0x144db3aa0` resolves
    `width/height` percent (clamped 0..100), `0x144db73f0` scales dims by
    `percent * 0.02f` with `round-half-even(... + 0.5f) >> 1`, `0x144db40f0`
    computes resolution scale with `pow((baseW*baseH)/(w*h), exponent)`
    capped by `max(config+0x74, 1.0f)`.
  - Quality index `0x142d7fff0` min is over **11** int32 at `this+0x34..0x5c`;
    `0x144db3b50` scans float32 thresholds at config `+0x50` (count `+0x58`,
    independent of quality count `+0x40`); `SetQualityIndex` copies
    `config+0x84` to `this+0x50`.
  - `RunQualityBenchmark` snapshots 0x38 scalar bytes + two TArrays (0x58-byte
    snapshot), runs `vtable[0x330](this, 10, 1.0, 1.0)` with QPC, validates raw
    `this+0x124`, applies multiplier `0x144db3440` only if finite and `>1.0`,
    optionally updates borderless candidate via `0x144db3710` when
    `apply && valid && raw mode == 1`, then selects quality and restores state.
  - `GetBacchusUserSettings 0x144db7280` resolves object `0x1430490d0(global)`
    after GC-token check and returns that object (not `token+0x30`).

### Cross-check refinements vs owner dossier (`origin/agent-54/p45`)

1. `SetFrameRateIndex` "other" (index >=3 or negative) takes the `60.0f`,
   VSync=1 path; only original index 2 maps to `(1, 0.0f)`.
2. `GetWindowModeIndex` raw>=3 is unreachable through `0x1428838a0`; inside
   `0x144db8000` an impossible raw>=3 would return 2, not 0.
3. Text-speed fallback `{0.1f, 1, 0}` has the `1` in `n` at +4 and flag byte 0
   at +8 (not flag 1).
4. `config+0x50` thresholds are float32, and threshold count `+0x58` is
   independent of quality count `+0x40`.
5. `GetTextSpeedParam` ignores `this+0x200`; only helper `0x144db74a0` honors
   the override (`cfg+0xd0` clamp).
6. `GetMoveKeyPreset` returns the first preset's FName for an unknown stored
   name when presets exist; empty array yields 0.
7. `RunQualityBenchmark` validity is computed from raw `this+0x124` before the
   multiplier; unchanged candidate pair substitutes global `[0x14891f288]`.
8. `GetQualityIndex` fallback minimum is over 11 int32, not 10.
9. `GetBacchusUserSettings` returns the resolved object `obj`; `token+0x30` is
   only the pointer compared against `[obj+0x10][+0x30][idx]`.

### Partial findings / blockers

- `0x144db1bc0` (candidate-list postprocess called by `0x144db34b0`): 167+
  instruction recursive/partition-like body with CRT calls; exact transform
  not decoded. Can affect candidate order/dedup in `0x144db3710`. Next probe:
  full annotated dump plus synthetic candidate-array trace under debugger or
  symbolic executor.
- `0x1428832a0` (current display/borderless resolution query): external lookup
  through global `0x148946490`/`0x141605890` and map `0x1415aa060` (stride
  `0x70`, entries fields `+0x40..+0x4c`) confirmed; underlying display/TLS
  object layout unresolved. Treated as opaque `{w,h}` pair. Next probe:
  inspect `0x141605890` return object layout.
- `SetMoveKeyPreset` downstream notification/subsystem callback types not
  classified (call chain/globals `0x14874f590..0x14874f5a4` and
  `[0x1489a1348+0x12b0]` confirmed).
- `[0x14891f288]` default borderless pair is BSS (zero in static file); runtime
  value not observed statically.

## Changes

Created only helper-prefixed additive files:

- `tools/rev/p45_agent44_probe.py` — stdlib PE reader, table/call/anchor/
  constant/string verifier, reference models, vector generator, CLI
  (`check`, `selftest`, `write-analysis`). `write-analysis` writes UTF-8 with
  explicit LF newline (`newline="\n"`) so output is byte-deterministic across
  Windows/Linux.
- `analysis/rev/p45_agent44_bcs_settings.json` — schema
  `dgps4.p45_agent44.bcs_settings.v1` dossier generated with the pinned exe
  (table, signatures, 22 helpers, self/config fields, constants, strings,
  117 anchors, models, 21 vector groups, embedded verification).
- `docs/rev/p45_agent44_bcs_settings.md` — body-level dossier with full table,
  pseudocode, layout tables, cross-check refinements, evidence levels/blockers.
- `tests/rev/test_p45_agent44_bcs_settings.py` — 11 unittest tests covering
  probe selftest, JSON schema/content, byte-for-byte regeneration, and
  exe-gated `verify_exe` (skips only when pinned exe absent/hash mismatch).
- `reports/helpers/p45-agent-44.md` — this report.

No existing tracked files on `main` were modified; no original game files,
binaries or raw dumps were committed. A broken workspace clone was moved to
`C:\dgps4-a44\repo.resetbak` (outside the repo) and is not tracked.

## Verification

Run from `C:\dgps4-a44\repo` against the pinned exe
(`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`):

```text
python tools\rev\p45_agent44_probe.py selftest
selftest ok: 21 vector groups, 151 cases

python tools\rev\p45_agent44_probe.py check --exe <pinned exe>
sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 table=31/31 calls=29/29 anchors=117/117 constants=13/13 strings=4/4 ok=True

python tools\rev\p45_agent44_probe.py write-analysis --exe <pinned exe> --out analysis\rev\p45_agent44_bcs_settings.json
wrote analysis\rev\p45_agent44_bcs_settings.json (73824 bytes)

python -m unittest tests/rev/test_p45_agent44_bcs_settings.py
...........
Ran 11 tests in 0.271s
OK
```

- Test suite includes byte-for-byte regeneration of the committed JSON
  (SHA-256 `0d25bbe79e7bcc536e20dba26f90a011c77e4df38a3eccec9cad825b034e78e2`),
  all schema/content/table/model assertions, and live `verify_exe` comparison
  against the embedded verification block.
- Exe-absent path checked with `DGPS4_ORIGINAL_EXE=C:\nonexistent-pinned.exe`:
  `Ran 11 tests in 0.006s` / `OK (skipped=2)`.
- JSON newline check: 73,824 bytes, 0 CRLF after adding explicit LF; SHA-256
  matches the regeneration test.

Failures and fixes during work:

- Workspace `repo\.git` was broken/incomplete; moved to
  `C:\dgps4-a44\repo.resetbak`, re-cloned with
  `python bin\ps4-git.py ensure-clone`, and created helper branch with
  `python bin\ps4-git.py start-task 44 p45 --helper`.
- Probe iterations corrected f32-wrapped selftest expectations, updated
  signatures (`benchmark_candidate_pick` thresholds/quality count), corrected
  `quality_index` fallback min to 11 ints, and made `resolution_scale`
  reject NaN exponent (`!(exp>0)`); final selftest passes 151 cases.
- Anchor table initially had empty slots for 23 entries; regenerated exact
  byte anchors from the pinned exe, yielding 117/117 verified anchors.
- First unittest run failed (5 failures + 1 error): analysis table entries
  contain extra `params`/`returns`/`summary` keys and no `name_ptr`; helper
  list does not contain core/helper `0x144db74a0`; JSON tuple/list comparison;
  and probe wrote CRLF on Windows. Tests were corrected to actual schema,
  probe writes explicit LF, JSON regenerated; final run is 11/11 OK.

## Handoff / Next steps

- Notify agents p12 and p73 in fleet chat `#p45` (already posted summary with
  key refinements and artifact paths); owner agent-54 can merge or cherry-pick
  branch `agent-44/help-p45` (5 additive files) when integrating p45. Branch
  was not pushed to `main` (helper rule).
- Remaining unblocks in priority order:
  1. Decode `0x144db1bc0` candidate-list postprocess (next: full annotated
     disassembly + small synthetic array trace); this is the only unresolved
     step in the resolution/benchmark chain.
  2. Resolve `0x1428832a0` display/TLS lookup object layout via `0x141605890`
     and `0x1415aa060`.
  3. Classify `SetMoveKeyPreset` downstream listener/subsystem virtual types.
  4. Observe `[0x14891f288]` runtime default borderless pair in the running
     original game if dynamic instrumentation is available.
- Scope boundary: `SaveSettings` `0x144d19b70` and vtable overrides
  `0x144d18570` / `0x144db6f80` / `0x144db75b0` belong to owner/agent-50 and
  were not modified. This is host RE only; no PS4 hardware/console claim.

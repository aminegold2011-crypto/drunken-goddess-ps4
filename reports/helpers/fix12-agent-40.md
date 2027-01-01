# fix12 — agent-40 helper report (F6 independent verification + producer-side flag-writer probe and post-reset outcome table)

## Summary

Helper slice on task `fix12` (par03 session/result/script mismatches, F6
`GetRetryOpenLevelOptions`), based on `origin/agent-22/help-fix12` @
`bfffe9f8`. Agent-22's F6 reader/policy implementation was already delivered,
so this slice is additive and makes **no production C++ change**:

1. **Independent verification of `bfffe9f8`** — fresh Release Ninja build of the
   branch (`BUILD_EXIT=0`) and full `ctest` **198/198 passed** in 24.06 s
   (`CTEST_EXIT=0`).
2. **Producer-side F6 probe** — deterministic stdlib tool
   `tools/parity/fix12_agent40_retry_writers_probe.py` pinning from the original
   Shipping exe the `.rdata` name/thunk entries of the seven subsystem methods
   involved, all subsystem flag-writer sites feeding the F6 reader, the only
   `+0x3f0` writer (`0x144e134b7`) and its exact direct xrefs, the
   progress-object decoy writes, `.pdata` chunk chains and a Capstone write
   audit, plus a 16-case static post-`ResetProgressForNewGame` →
   `GetRetryOpenLevelOptions` outcome table.
3. **Evidence + tests + docs** — pinned evidence JSON/disasm/stdout, parity
   unittest (10 tests), U16/blocker/G10 wording updates. Residual truth limits
   are kept explicit: no live original runtime capture (`B_RUNTIME_CAPTURE`),
   no recovered gameplay names for `+0x1b0/+0x1b4/+0x1b6/+0x1c8`,
   `ShowGrowthScreenLeftOnly` (`B_SHOW_GROWTH_LEFT`) still unresolved, no PS4
   console run.

## Findings

### A. Baseline verification of `bfffe9f8` (agent-22 F6 implementation)

- Config: `cmake -S C:\dgps4-a40\repo -B C:\dgps4-a40\work\f6-a40\build -G Ninja
  -DCMAKE_BUILD_TYPE=Release
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe
  -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe`.
- Build: `cmake --build C:\dgps4-a40\work\f6-a40\build -j` -> `BUILD_EXIT=0`.
- Tests: `ctest --test-dir C:\dgps4-a40\work\f6-a40\build -j 8
  --output-on-failure` -> `CTEST_EXIT=0`, `100% tests passed, 0 tests failed
  out of 198` (24.06 s).
- The a22 reader byte anchors (`0x144e65a70..0x144e65be6`) and host policy
  (`SessionContext::retry_*`, `challenge_choice_only` forcing the challenge
  flag, `rec_scoring::get_retry_open_level_options`) reproduce what this
  helper's independent original-exe analysis found; no delta was found in the
  F6 reader precedence.

### B. Original exe pins (writer probe)

- Exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  — 151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
  `0x140000000` (all matched by the probe).
- Probe result (`PROBE_EXIT=0`): `named_entries=7/7 byte_anchors=115/115
  call_checks=19/19 pdata_chunks=9/9 xrefs=10/10
  writer_scan=CHECKED(10/10 funcs)`; `writer_sites=35 decoy_writes=15
  outcome_rows=16 outcome_counts={"": 8, "From=Continue?": 2,
  "From=NewGame?": 6}`; `probe_canonical_sha256=bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`.
- Evidence files (`reports/evidence/fix12/agent-40/`):
  - `retry_writers_probe.json` — 79,921 B, sha256 `0f55aab7ef85077eee2a2ad38cefa45990c81353c64adf698bd6a64aa98f34ff`
  - `retry_writers_disasm.txt` — 121,981 B, sha256 `bfecbb2ea1fdd9c96ca6447b4968f018a639518274dbb069eefc1b4557b8745d`
  - `retry_writers_probe_stdout.txt` — 929 B, sha256 `9ccc106dc6339c2e4c8eee0e20bb1e2cd937f0854dd36fed8ad2e0b1a9e2d6c3`

### C. Named `.rdata` name/pointer entries and thunks (confirmed from exe bytes)

Each listed entry `(name_ptr, thunk_ptr)` is 16 B; each thunk is 43 B with the
pattern `40 53 48 83 ec 20 48 8b 42 20 45 33 c9 48 85 c0 49 8b d8 41 0f 95 c1
49 03 c1 4c 89 4a 20 e8 <rel32> 88 03 48 83 c4 20 5b c3` (call at thunk+0x1e):

| Name | Entry VA | Thunk VA | Call site -> target |
| --- | --- | --- | --- |
| `AsyncSaveData` | `0x1479193d0` | `0x144d1c540` | `0x144d1c55e` -> `0x144e06500` (stub `mov dl,1; jmp 0x144e06510`; impl `0x144e06510..0x144e06a1e`) |
| `DeleteSaveData` | `0x147919430` | `0x144d1d8a0` | `0x144d1d8be` -> `0x144e09660` (`.pdata` 4 chunks `0x144e09660..0x144e09776`) |
| `PrepareChallengeContinueFromTitle` | `0x1479199d0` | `0x144d26330` | `0x144d2634e` -> `0x144e0df20` |
| `PrepareChallengeNewGameFromTitle` | `0x1479199e0` | `0x144d26360` | `0x144d2637e` -> `0x144e0e010` |
| `StartChallengeFromTitle` | `0x147919b90` | `0x144d26360` | same thunk -> `0x144e0e010` |
| `PrepareNormalContinueFromTitle` | `0x1479199f0` | `0x144d26390` | `0x144d263ae` -> `0x144e0e300` |
| `ResetProgressForNewGame` | `0x147919aa0` | `0x144d273e0` | `0x144d273fe` -> `0x144e106f0` (`.pdata` 9 chunks `0x144e106f0..0x144e1153a`) |

### D. Subsystem flag writers (confirmed static control flow)

All 35 subsystem writer sites and 15 decoy writes are pinned by raw byte
anchor in the probe; the optional Capstone audit independently disassembled
every flag-offset memory operand in 10 functions and matched the expected
write-VA set (50 writes / 66 reads total; `cmp`/`test` classified as reads,
only `mov`-family with memory destination as writes):

- **`+0x3f0` has exactly one writer: `0x144e134b7`**
  (`40 88 ab f0 03 00 00` = `mov byte[rbx+0x3f0],bpl`), with a same-value
  short circuit at `0x144e13444` (`movzx eax,byte[rcx+0x3f0]`) and guard
  `0x144e13428` (`cmp byte[rcx+0x419],0`). It first calls the clear helper
  `0x144e08ae0` at `0x144e134b2`. Exact direct rel32 xrefs to `0x144e13420`
  (3): `0x144e0dfe8` `call` (`dl=1` at `0x144e0dfe3`,
  `PrepareChallengeContinueFromTitle`), `0x144e0e049` `call` (`dl=1` at
  `0x144e0e044`, `PrepareChallengeNewGameFromTitle`/`StartChallengeFromTitle`),
  `0x144e0e3c5` `jmp` (tail, `dl=0` at `0x144e0e3b6`,
  `PrepareNormalContinueFromTitle`). `PrepareChallengeNewGame` also calls the
  challenge reset helper `0x144e0e970` at `0x144e0e055` and `AsyncSaveData`
  impl `0x144e06510` with `dl=0` at `0x144e0e063`.
- **`ResetProgressForNewGame 0x144e106f0` never writes `+0x3f0`.**
  - Challenge branch: `0x144e10711` `cmp byte[rdi+0x3f0],1` -> `0x144e10727`
    `jmp 0x144e0e970`. Helper `0x144e0e970` (guard `cmp [rbx+0x3f0],1`,
    `cmp [rbx+0x419],al`, progress object present) calls clear helper
    `0x144e08ae0` at `0x144e0e9f2`, then sets `+0x1d4=1` (`0x144e0eaf5`),
    `+0x41a=1` (`0x144e0eb0c`). Clear helper `0x144e08ae0` zeroes
    qword `+0x1b0` (covers `+0x1b0..+0x1b7`), `+0x1b8`, `+0x1c8`, `+0x1c0`,
    `+0x1d4`, `+0x41c`.
  - Blocked early exit: `0x144e1072c`/`0x144e10739` test `+0x418`/`+0x419`;
    nonzero returns 0 at `0x144e1152d` with no flag writes.
  - `dword[+0x1b0] != 0`: `0x144e10750` clears word `+0x1b6` (`+0x1b6/+0x1b7`),
    `0x144e1075a` clears `+0x1b8`, `0x144e10761` clears qword `+0x1c8`,
    `0x144e10768` clears `+0x1b0`, then calls `0x144e0e090` at `0x144e1076e`.
    Helper `0x144e0e090` bounds-checks the value (lower `cmp edx,1` at
    `0x144e0e0bd`; upper `cap=[cap+0x120]`, `cmovl` floor 1 at `0x144e0e0e7`,
    `jg` exit at `0x144e0e0ec`); on success sets `+0x41c=1` (`0x144e0e2a0`),
    `+0x1d4=1` (`0x144e0e2a7`), `+0x41a=1` (`0x144e0e2be`); on bounds fail
    returns 0 with no flag writes.
  - Continue-accept: `0x144e10788` tests `+0x1b6`, `0x144e10795` loads
    qword `+0x1c8`, `0x144e107d9` `test eax,0x10200000`; when all pass,
    `0x144e107f5` sets word `+0x1b6 = 0x0100` (`+0x1b6=0`, `+0x1b7=1`),
    `0x144e107fe` clears `+0x1d4`, `0x144e10805` clears `+0x1b5`,
    `0x144e1080c` clears `+0x1b8`, `0x144e10828` clears `+0x1c8`.
  - Otherwise chunkB `0x144e10844`: clears `+0x1d4` (`0x144e10844`) and
    `+0x1b7` (`0x144e1084b`); if `byte[+0x1b4] != 0` (`0x144e10852`) sets
    word `+0x1b4 = 0x0100` (`+0x1b4=0`, `+0x1b5=1`) at `0x144e10866` and
    `+0x41c=1` (`0x144e10c98`); if `+0x1b4 == 0` clears `+0x1c8`
    (`0x144e10ca9`), `+0x1c0` (`0x144e10cb0`) and word `+0x1b5`
    (`+0x1b5/+0x1b6`) at `0x144e10d17`.
- **`DeleteSaveData 0x144e09660`**: clears qword `+0x1b0` (`0x144e0966f`),
  `+0x1b8`, qword `+0x1c8`, qword `+0x1c0`, `+0x1d4` (`0x144e0968b`), then
  `cmp byte[rcx+0x3f0],1` (`0x144e096ac`) and calls `PrepareNormalContinue`
  `0x144e0e300` at `0x144e096b5`.
- **`AsyncSaveData` impl `0x144e06510` is read-only on the subsystem flags**
  (`cmp [rbx+0x3f0],bpl` at `0x144e065af`, `cmp [rbx+0x41c],bpl` at
  `0x144e067f6`). Its flag-like offset writes at `0x144e066b1`, `0x144e066d7`,
  `0x144e0675c`, `0x144e06770`, `0x144e0687d` target the progress object
  loaded from `[rbx+0x3d8]` (`0x144e066a4`, `0x144e066ca`, `0x144e0674e`,
  `0x144e06762`, `0x144e06876`), and `0x144e06789` targets the result of
  `0x144e09c70()` — none are subsystem flags.
- **Decoys recorded separately (15)**: Reset chunkB/tail writes to
  `[subsystem+0x3d8]` at `0x144e10975`, `0x144e109a9`, `0x144e10b07`,
  `0x144e10b22`, `0x144e10b63`, `0x144e10b8a`, `0x144e1147b`, `0x144e1148e`;
  challenge reset progress write `0x144e0ea8a`; AsyncSaveData progress writes
  listed above. These are exactly the sites an unassisted xref search would
  wrongly count as subsystem `+0x1d4/+0x1b4/+0x1c8/+0x1b0/+0x1b8` writers; the
  probe's context anchors and Capstone audit keep them out of the subsystem
  writer set.
- Consistency note: these addresses agree with the writer addresses posted
  independently by agent-36 (`0x144e10780+0x144e10844`, `0x144e10d17`,
  `0x144e13420+0x144e13454`, `0x144e09660`, also recorded in
  `reports/helpers/fix12-agent-22.md` lines 67-70); this probe adds byte
  pins, `.pdata` chunk chains, exact xref sets and the decoy separation.

### E. Post-`ResetProgressForNewGame` -> F6 outcome table (static model)

G10 order: `ResetProgressForNewGame` -> `AsyncSaveData` ->
`bStartNewGame = !challenge_choice_only` -> `GetRetryOpenLevelOptions`
(reader precedence byte-pinned by agent-22). Model in the probe
(`build_model()`, checked against expected flags/paths/outcomes):

| Case | Reset path | F6 result |
| --- | --- | --- |
| `challenge_reset_clears_and_sets_1d4` | `challenge_reset_0x144e0e970` (`+0x1d4=1`, all others cleared) | `""` |
| `challenge_reset_progress_null_guard` | guard fail (`0x144e0eb34`), flags unchanged, `+0x3f0` stays 1 | `""` |
| `challenge_reset_419_guard` | guard fail, flags unchanged | `""` |
| `early_exit_418` | `early_exit_0x144e1152d` | `From=NewGame?` |
| `early_exit_418_prior_continue` | `early_exit_0x144e1152d` | `From=Continue?` |
| `early_exit_419_prior_1d4` | `early_exit_0x144e1152d` | `""` |
| `save_1b0_bounds_ok` | `save_state_1b0_e090_ok` (`+0x1d4=1`) | `""` |
| `save_1b0_bounds_fail` | `save_state_1b0_e090_bounds_fail` | `From=NewGame?` |
| `save_1b0_bounds_fail_prior_1b5` | bounds fail, prior `+0x1b5=1` kept | `""` |
| `save_1b0_bounds_fail_prior_1d4` | bounds fail, prior `+0x1d4=1` kept | `""` |
| `continue_accept_tag_clear` | `continue_accept_0x144e107e0` (`+0x1b7=1`) | `From=Continue?` |
| `continue_tag_10200000_blocked` | `chunkB_1b4_zero` | `From=NewGame?` |
| `continue_tag_00200000_blocked` | `chunkB_1b4_zero` | `From=NewGame?` |
| `continue_skipped_1c8_null` | `chunkB_1b4_zero` | `From=NewGame?` |
| `chunkB_1b4_nonzero_sets_1b5` | `chunkB_1b4_nonzero` (`+0x1b5=1`) | `""` |
| `chunkB_1b4_zero_clears_1b5_1b6` | `chunkB_1b4_zero` | `From=NewGame?` |

Counts: `""` 8, `From=NewGame?` 6, `From=Continue?` 2. Cross-check with the
host: from a clean state (zero flags, `challenge_choice_only=false`) the reset
leaves `+0x1d4/+0x1b5/+0x1b7` cleared, so F6 resolves `From=NewGame?`; with
`challenge_choice_only=true` the host forces the challenge flag and resolves
`""` — matching the two static producer outcomes that are reachable from a
clean state. No production C++ change was needed.

## Changes

- `tools/parity/fix12_agent40_retry_writers_probe.py` (new): deterministic
  stdlib PE probe (raw byte anchors, `.rdata` name/thunk table, rel32 call
  checks, `.pdata` chunk chains, rel32 xref scan) + optional Capstone writer
  audit/annotated disasm + static model and 16-row outcome table; CLI supports
  `--exe`, `--json-out`, `--disasm-out`, `--check REF`, `--check-offline REF`,
  `--skip-exe`, `--quiet`.
- `reports/evidence/fix12/agent-40/retry_writers_probe.json`,
  `retry_writers_disasm.txt`, `retry_writers_probe_stdout.txt` (new): pinned
  original-exe evidence (79,921 B / 121,981 B / 929 B, hashes above).
- `tests/parity/test_fix12_agent40_retry_writers_probe.py` (new): 10 stdlib
  unittests — evidence pins/totals, named entries/thunks, writer/decoy sets,
  byte anchors for every writer/decoy, xrefs/pdata, Capstone write lists,
  post-reset outcome table, `--check-offline`, deterministic `--skip-exe`, and
  full exe `--check` when the original exe is present.
- `docs/gameplay/scoring_recovered.md`: U16 row (writer sites statically
  pinned; live timing pending), U16 bullet (named thunks, `+0x3f0` only writer,
  reset/prepare/delete writers, decoys, 16-case outcome table, unassigned field
  names), `B_RETRY_OPTION_BYTES` next-probe text (writers pinned; live log
  remains under `B_RUNTIME_CAPTURE`). U16 stays **partial**.
- `docs/gameplay/session_controller.md`: G10 policy row and residual-seam item
  3 now reference the producer probe and the static writer/outcome results;
  `B_RETRY_OPTION_BYTES` live timing still listed.
- `tools/parity/README.md`: layout row for the new probe.
- No production source (`src/**`) or CMake change; no original game bytes
  committed (only small derived JSON/text evidence).

## Verification

All commands run on host Windows from `C:\dgps4-a40` (MinGW g++ 14.2.0,
CMake + Ninja, Python 3 with capstone 5.0.7 / pefile 2024.8.26 installed;
probe itself uses stdlib only, Capstone optional).

1. **Baseline branch build** — configure/build/ctest commands in Findings A:
   `BUILD_EXIT=0`, `CTEST_EXIT=0`, **198/198** tests passed in 24.06 s
   (`work\f6-a40\configure.log`, `build.log`, `ctest.log`).
2. **Writer probe** —
   `python -X utf8 repo\tools\parity\fix12_agent40_retry_writers_probe.py --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" --json-out repo\reports\evidence\fix12\agent-40\retry_writers_probe.json --disasm-out repo\reports\evidence\fix12\agent-40\retry_writers_disasm.txt`
   -> `PROBE_EXIT=0`; output:
   `exe file=... size=151393064 sha256=9c657b78...5aa082 match=True
   image_base=0x140000000`, `named_entries=7/7 byte_anchors=115/115
   call_checks=19/19 pdata_chunks=9/9 xrefs=10/10
   writer_scan=CHECKED(10/10 funcs)`,
   `writer_sites=35 decoy_writes=15 outcome_rows=16
   outcome_counts={"": 8, "From=Continue?": 2, "From=NewGame?": 6}`,
   `probe_canonical_sha256=bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`,
   `PASS: ...`.
3. **Re-check against fresh generation** —
   `python -X utf8 repo\tools\parity\fix12_agent40_retry_writers_probe.py --check repo\reports\evidence\fix12\agent-40\retry_writers_probe.json --quiet`
   -> `CHECK PASS: generated probe matches ... (named_entries=7/7
   byte_anchors=115/115 call_checks=19/19 pdata_chunks=9/9 xrefs=10/10
   model_outcome_rows=16 probe_canonical_sha256=bf93827b...)`, `CHECK_EXIT=0`.
4. **Offline check (no exe)** —
   `python -X utf8 repo\tools\parity\fix12_agent40_retry_writers_probe.py --check-offline repo\reports\evidence\fix12\agent-40\retry_writers_probe.json --quiet`
   -> `OFFLINE CHECK PASS: model matches ... outcome_rows=16`,
   `OFFLINE_EXIT=0`.
5. **Parity unittest** —
   `python -X utf8 repo\tests\parity\test_fix12_agent40_retry_writers_probe.py -v`
   -> `Ran 10 tests in 3.174s`, `OK`, `TEST_EXIT=0` (includes the full exe
   `--check` test; one earlier run failed only because two non-F6 helper
   anchors `0x144e0e1a5`/`0x144e0e200` were missing from `BYTE_ANCHORS`; the
   anchors were added and the evidence regenerated, after which all 10 passed).
6. **Capstone audit detail** — 10/10 functions matched expected write-VA sets:
   ResetProgress `0x144e106f0` 24 writes/39 reads; helper `0x144e0e090` 5/5;
   challenge reset `0x144e0e970` 3/5; clear flags `0x144e08ae0` 6/0; writer
   `0x144e13420` 1/4; DeleteSaveData `0x144e09660` 5/3; the three `Prepare*`
   functions 0 writes/2 reads each; AsyncSaveData impl `0x144e06510` 6/4.
7. **Not verified / blocked** — live original runtime capture and PS4 console
   execution remain PENDING/BLOCKED; gameplay meaning of save-state fields
   `+0x1b0/+0x1b4/+0x1b6/+0x1c8` is not recovered (only static reads/writes/
   tests are modeled); tag lookup at `0x144e107a5..0x144e107d9` is modeled as
   boolean `(tag_word & 0x10200000) != 0`; rel32 xref scan covers `E8/E9/0F8x`
   in `.text` only (short `rel8` jumps, indirect calls/vtables not
   enumerated — e.g. `DeleteSaveData` short jump `0x144e0963a` -> `0x144e09660`
   is covered by `.pdata`, not the xref table).

## Handoff / Next steps

- Owner agent-31: merge/cherry-pick `agent-40/help-fix12` (based on `bfffe9f8`,
  additive files only; docs edits are U16/G10 text blocks that may need a
  trivial conflict resolution if other branches touch the same lines).
- No production C++ fix is required from this slice: the F6 reader/policy from
  `bfffe9f8` matches the producer-side static outcomes for clean-start flag
  states (`From=NewGame?` default, `""` with `challenge_choice_only`).
- Remaining open items are truth limits, not code defects found here:
  live log of writer hits at each result (`B_RETRY_OPTION_BYTES` /
  `B_RUNTIME_CAPTURE`), recovered gameplay names for `+0x1b0/+0x1b4/+0x1b6/
  +0x1c8`, `ShowGrowthScreenLeftOnly` (`B_SHOW_GROWTH_LEFT`), and PS4
  hardware verification (PENDING).
- Re-run command for CI/next helper:
  `python -X utf8 tools\parity\fix12_agent40_retry_writers_probe.py --exe <original exe> --check reports\evidence\fix12\agent-40\retry_writers_probe.json --quiet`
  (or `--check-offline` without the original cache).

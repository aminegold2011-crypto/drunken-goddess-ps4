# fix12c — helper agent-48: independent original-exe verification of LP residual, F6 reader/writer probes, current_game_level and add_battle_xp

## Summary

Helper slice on `agent-48/help-fix12c` for task `fix12c` (owner agent-22),
based on `origin/agent-22/fix12c` @ `04cb1fcf` (includes `808420a3` a40 F6
verification/writer probe, `522ffa49` integration of the agent-48 LP residual
`ab00b798`, and `04cb1fcf` F6 witness ledger + r15/p20 pins + docs).

I independently verified the integrated head on a host where
`C:\dgps4-cache\original` is restored (`bin\ps4-fetch.py ensure`), so the live
original-exe probes that owner agent-22 could not run were re-executed here:

- Live rerun of the F6 reader probe `fix12_agent22_retry_open_level_options.py`
  -> PASS (65/65 byte checks, 10/10 call checks, 2/2 lea checks, 10/10 U16
  vectors, pdata OK; disassembly byte-identical to committed evidence).
- Live rerun of the a40 producer-side writer probe
  `fix12_agent40_retry_writers_probe.py --check ...` -> PASS and generated
  probe JSON byte-identical to committed `reports/evidence/fix12/agent-40/retry_writers_probe.json`
  (canonical sha256 `bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`).
- Fresh full host build (CMake + Ninja Release, MinGW g++ 15.2.0,
  `-DDG_BUILD_TESTS=ON`) and full `ctest` -> 201/201 pass; session target
  51/51 tests pass.
- Witness ledger re-run *with* `--ctest-output` pointing at the raw
  `dg_gameplay_session_tests.exe` output -> verdict PASS,
  `cpp_verification.checked=True`, observed line
  `fix12c_f6_witness: base_rows=64 raw_rows=210 counts new=49 continue=4 empty=11`.
- `fix12_agent22_retry_open_level_options.py` / `p07_validate.py --exe` /
  p20 trace validate + check-golden + scoring audit all PASS on the exact head.
- Added a new independent original-exe anchor probe
  `tools/parity/fix12c_agent48_lp_reset_probe.py` (163/163 byte anchors,
  21/21 rel32/short-jump targets, memory-write scan across 8 function windows,
  DT hash/LP bands, exe-derived reset matrix and final-level override table)
  with deterministic evidence JSON.
- Added regression tests to `tests/gameplay/test_main_game_session_results.cpp`:
  full 26-value XP grid x Normal/Hard x reset/start-new-game (416 assertions),
  final-level Hard override (`current_game_level == 5`) during both flows, and
  `INT_MAX` XP clamp at level 20 LP 3.

No correctness defect was found in the integrated LP residual, F6
`get_retry_open_level_options`/`challenge_check`, `current_game_level` forcing,
or `add_battle_xp` forwarding on `04cb1fcf`. Live original runtime capture and
PS4 console parity remain BLOCKED (see Handoff).

## Findings

Exe pin re-verified: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000` (pefile 2024.8.26, capstone 5.0.7).

### LP residual (ctor / reset / new-game / add_battle_xp)

All source-line references are in `src/gameplay/main_game_session.cpp` and
`src/gameplay/scoring_recovered.cpp` at `04cb1fcf` and match the original
disassembly re-read for this slice:

- Constructor `0x144d11460`: byte/dword/qword anchors `0x144d11474` (+0x19c
  `current_game_level=1`), `0x144d11683` (`qword [rbx+0x244]=0` -> LP/MaxLP=0),
  `0x144d1168a` (`qword [rbx+0x24c]=1` -> level=1, XP=0), `0x144d11695`
  (difficulty byte +0x254=0). Host `ProgressSnapshot` defaults LP=0/max_lp=0;
  host-only `initial_lp` is absent from `src/`.
- `ApplyLevelRow 0x144e05e50`: `0x144e05efc`/`0x144e05f0a` read `row+0x1c`
  (LP), `0x144e05f04`/`0x144e05f0d` write `[rbx+0x248]` MaxLP and `[rbx+0x244]`
  LP raw. Host `apply_level_row` sets `max_lp = row.lp; lp = row.lp`.
- `ResetProgressForNewGame 0x144d273e0`: shared-refcount wrapper at
  `0x144d273e6..0x144d273fa`, `call 0x144e106f0` at `0x144d273fe`, result byte
  at `0x144d27403`; memory-write scan confirms it writes none of
  +0x19c/+0x244/+0x248/+0x24c/+0x250/+0x254 directly.
- `ResetOrTransitionCore 0x144e106f0` reset path `0x144e10cb7..0x144e111ff`:
  saves level +0x24c, XP +0x250, diff +0x254; calls `DeleteOldSave 0x144e11540`
  at `0x144e11135`; restores diff byte at `0x144e11142`; `xp = max(0, xp)` at
  `0x144e11148..0x144e11151`; `GetMaxPlayerLevel 0x144e0b670` at
  `0x144e11157`; table +0x2d8 null branch at `0x144e1115f..0x144e11166`;
  effective difficulty override `rule+0x120 > 1 && [rdi+0x19c]==count -> 1`
  at `0x144e11193..0x144e111a7`; `GetEffectiveTotalXP 0x144e0ad70` at
  `0x144e111b5`; `CalcLevelForXP 0x144e07fb0` at `0x144e111c5` (hard column
  `row+0x0c` when >= 0 else `row+0x08`, measured at `0x144e080b4..0x144e080c0`);
  clamp `[1, maxLevel]` at `0x144e111d0..0x144e111e7`; level stored at
  `0x144e111e9`; `GetLevelRow 0x144e0b130` at `0x144e111ef`;
  `ApplyLevelRow 0x144e05e50` at `0x144e111ff`. Host
  `reset_recovered_progress_baseline()` implements this exact sequence; the
  reset window write scan shows only `0x144e111e9` (+0x24c),
  `0x144e11151` (+0x250), `0x144e11142` (+0x254) writes to the modelled state
  fields, and no direct LP/MaxLP write before `ApplyLevelRow`.
- `StartNewGameWithDifficulty 0x144e13350`: guard bytes +0x418/+0x419 at
  `0x144e1335a`/`0x144e1336d`, optional Precheck only when +0x3f0==1 at
  `0x144e1337a`, saves old diff +0x254 at `0x144e13398`, clears +0x1b0 dword
  and +0x1d4 byte at `0x144e1339f`/`0x144e133a5`, calls ShippingDemoFlag
  `0x144480680` (xor al,al; ret) at `0x144e133ac`, writes +0x254=arg at
  `0x144e133b8`, calls `0x144e106f0` at `0x144e133c1`, restores old diff on
  failure at `0x144e133cf`, calls helpers `0x142f057b0`/`0x144e124c0` at
  `0x144e133e9`/`0x144e133f1`. Window scan confirms no direct writes to
  +0x19c/+0x244/+0x248/+0x24c/+0x250; the only +0x254 writes are the
  pre-reset argument store and the failure restore. It never writes +0x19c,
  so a final-level override persists through New Game; host sets difficulty
  then recomputes and preserves `total_xp`/`current_game_level`.
- `GetDifficulty 0x144e0aad0` (demo -> 0 at `0x144e0aae2`; rule+0x120 > 1 and
  +0x19c == count -> 1 at `0x144e0aaff..0x144e0ab12`; else byte +0x254 at
  `0x144e0ab14`), `GetEffectiveTotalXP` thunk `0x144e0ad70` -> impl
  `0x144e07f00` (hard multiplier rule+0x84 at `0x144e07f39..0x144e07f4c`,
  floor `roundpd` at `0x144e07f91`, clamp to INT_MAX/0 at
  `0x144e07f97..0x144e07fa3`), `GetMaxPlayerLevel 0x144e0b670` (table count
  default 20 at `0x144e0b6aa`, rule+0x180 override min at
  `0x144e0b6c3..0x144e0b6e0`) all match the host functions.
- `AddBattleXP 0x144e05570`: always reads/zeros +0x258 run alcohol
  (`0x144e0557a..0x144e05585`), clamps negative amount at `0x144e05591`,
  early-outs on amount<=0 or null table at `0x144e05598..0x144e055a5`, clamps
  total XP at `0x144e055d0..0x144e055d3`. LP carry at `0x144e05663..0x144e056a7`:
  reads old LP +0x244 and old MaxLP +0x248, calls `ApplyLevelRow` at
  `0x144e0567c`, computes `gain = max(0, new_max_lp - old_max_lp)`
  (`0x144e05681..0x144e05693`), `lp = max(0, min(new_max_lp, old_lp + gain))`
  (`0x144e05697..0x144e056a4`), writes +0x244 at `0x144e056a7`. Host
  `rec_scoring::add_battle_xp` matches; window scan confirms only
  `0x144e056a7` writes +0x244 in this block and no +0x248 write there.
  `MemoryProgressService::add_battle_xp` snapshots `total_xp`, `player_level`,
  `lp`, `max_lp`, difficulty byte, `current_game_level`,
  `run_alcohol_consumed`, calls `rec_scoring::add_battle_xp` with the 20-row
  DT table and default `Rule`, and writes back all fields (the other
  `ApplyLevelRow` writes +0x23c/+0x278/+0x234/+0x264/+0x268 are outside
  `ProgressSnapshot`; documented bounded note, not a new defect).

### F6 GetRetryOpenLevelOptions and current_game_level

- Live a22 reader probe at `04cb1fcf` (evidence
  `reports/evidence/fix12c/agent-48/a22_reader_live_probe.json` and
  `a22_reader_probe_live.log`): exe pins OK, `byte_checks: 65/65`,
  `call_checks: 10/10`, `lea_checks: 2/2`, pdata entries for
  thunk `0x144d208e0`, impl `0x144e65a70..0x144e65be6`, ChallengeCheck
  `0x144e0c370`, `truth_table counts {"From=NewGame?": 17, "From=Continue?": 4,
  "": 11}`, `u16 vectors: 10/10 matched`, VERDICT PASS. The generated disasm
  file is byte-identical to `reports/evidence/fix12/agent22/retry_open_level_options_disasm.txt`
  (sha256 `62c14341...`); the JSON differs from committed
  `reports/evidence/fix12/agent22/retry_open_level_options_probe.json` only in
  `u16_vector_crosscheck.path` (local repo path).
- Live a40 writer probe at `04cb1fcf` (log `a40_writers_probe_live.log`):
  `named_entries=7/7 byte_anchors=115/115 call_checks=19/19 pdata_chunks=9/9
  xrefs=10/10 writer_scan=CHECKED(10/10 funcs)`, writer_sites=35,
  decoy_writes=15, outcome_rows=16, outcome_counts `{"": 8, "From=NewGame?": 6,
  "From=Continue?": 2}`, canonical sha256 `bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`,
  `CHECK PASS` against committed evidence.
- Witness ledger with live test output (evidence
  `reports/evidence/fix12c/agent-48/f6_witness_ledger_verified.{json,txt}`):
  `F6 witness ledger verdict: PASS`, base rows 64 counts `new=49 continue=4
  empty=11`, a22 probe rows 32 extra 13, a40 outcome rows 16, cpp witness
  `checked=True` with observed line `fix12c_f6_witness: base_rows=64
  raw_rows=210 counts new=49 continue=4 empty=11`, `problems=[]`.
- `current_game_level` default is 1 (first game level, no override). With
  `current_game_level == 5` (rule `GameLevelCount` CDO 0x120=5 from
  `kRuleCdoDefaultsJson`), `get_difficulty` returns 1/Hard regardless of the
  stored Normal byte in reset/new-game/add_battle_xp, exactly as
  `0x144e0aad0`; covered by the new tests below.

### Bounded modelling notes (no fix requested on this slice)

- Null level table `+0x2d8`: original reset path falls back to the saved level
  (`0x144e111cc`) and skips `ApplyLevelRow` (LP/MaxLP unchanged). The host
  always has the 20-row `DT_PlayerLevelStatus` table and models the non-null
  Shipping default path only; unreachable in normal Shipping play.
- Demo flag: `ShippingDemoFlag 0x144480680` is `xor al,al; ret` (false); host
  passes `demo_build=false` and does not model a demo build.
- `ResetOrTransitionCore` takes the recompute reset path only when byte +0x1b4
  == 0; otherwise it loads pending save data. Host reset/new-game always
  recomputes, which matches the recovered title New Game / GameOver Retry
  flows exercised by r15/p20 and the unit tests. The pending-save load path is
  outside this slice.
- `GetEffectiveTotalXP` / `CalcLevelForXP` / `GetMaxPlayerLevel` agree with
  the exe disassembly including INT_MAX clamp and floor; the probe's
  exe-derived matrix rows are checked against host tests for the same grid.

## Changes

- `tests/gameplay/test_main_game_session_results.cpp` (+130 lines inside
  `DG_TEST(r15_progress_add_battle_xp_recovered_semantics)`):
  - Full `DT_PlayerLevelStatus` cumulative XP grid (26 XP values including
    -25, 0, 1, 29, 30, 32, 33, 62, 63, 70, 71, 99, 100, 140, 141, 185, 186,
    412, 413, 1371, 1372, 1933, 1934, 1999, 100000, INT_MAX) x Normal/Hard x
    `reset_progress_for_new_game`/`start_new_game_with_difficulty` = 416
    assertions on clamped XP, recomputed level, LP and MaxLP from the DT row LP
    column (bands 1-2:0, 3-5:1, 6-9:2, 10-20:3).
  - Final-level Hard override test: XP=63, stored Normal, `current_game_level`
    4 -> level 3 LP 1; set 5 -> reset gives level 2 LP 0 (Hard thresholds);
    `start_new_game_with_difficulty(Normal)` while cgl==5 still recomputes as
    Hard (level 2 LP 0). Additional Hard XP=71 -> level 3 LP 1 and Normal byte
    with cgl==5 -> level 3 LP 1.
  - `INT_MAX` XP clamp test: total XP stays INT_MAX, level 20, LP=MaxLP=3 with
    Hard and `current_game_level=5`.
- `tools/parity/fix12c_agent48_lp_reset_probe.py`: new independent original-exe
  anchor probe; deterministic JSON (`LF` bytes, sorted keys, no timestamps,
  repo-relative datatable path). Checks exe size/sha256/image base, 163 byte
  anchors, 21 call/jump targets, 8 disassembly write windows with exact
  expected VAs per modelled field, `DT_PlayerLevelStatus.json` hash and LP
  bands, and emits the 52-row reset matrix + 24-row final-level override
  matrix.
- `reports/evidence/fix12c/agent-48/`:
  - `lp_reset_exe_probe.json` 35,353 B sha256
    `c078d0d21feaf15bd66af8382f106592f5fe3fcc40d767cf5391157aa4e39725`
  - `f6_witness_ledger_verified.json` 64,950 B sha256
    `f42cb4955e06857cfc331079edc3756003a5366b5252f120440ebb8ddd3dcb49`
  - `f6_witness_ledger_verified.txt` 6,203 B sha256
    `55b346c2c05129bf88617b25836e3c26955b2817393c9e6468a35b70513601c8`
  - `ctest_full_summary.txt` 31,472 B sha256
    `4aef2bdafa9c6eada1f40de0819364f490c286633b488e7b4a03722695211e6a`
  - `ctest_gameplay_session_verbose.txt` 6,899 B sha256
    `725cc1e9b8379f544060407ec4f2548616c62141de28bedc893a2b2b22b27448`
  - `gameplay_session_tests_output.txt` 5,556 B sha256
    `2cad39ab039ca7230266e52c39f7861103efcff49dff016f83a68c6df862b4f0`
  - `a22_reader_live_probe.json` 27,748 B sha256
    `fe27d5824cee75fbd071d953ba82d66561a73fd9332e96f2bdb3d47d30d68ef6`
  - `a22_reader_probe_live.log` 1,479 B sha256
    `2e996c88ae98fdf898ce47b9125e6af3d2b86b0ef2f8b5ce45779d79cdf13f64`
  - `a40_writers_probe_live.log` 1,067 B sha256
    `cfcefebdd4350ef4e33d0ebd6e47eae81ebe05bd1aa8510d2e7d0add81d0c33a`
  - `p07_validate_exe.txt` 392 B sha256
    `b1465a75a585a8b6f921d6d25d6a9c6441d0b9ce3b145dd36ad3d1757aec391d`
  - `p20_trace_validate.txt` 273 B sha256
    `bad1845896266cc4fbaafd6458fb9aa02ad19681c0fc0021f3aed0b82ea71aba`
  - `p20_check_golden.txt` 165 B sha256
    `d6a52224883b7b4cd3b152ef25faf5f8e5c4cab3ae2632e53fc0cda9a9e35f06`
  - `p20_agent47_audit.txt` 259 B sha256
    `9499cf6d07758c6a61d4c8a1a683b454af5a2457fc426d82ee1b64e6026e45cf`

## Verification

All commands were run from `C:\dgps4-a48\repo` unless noted; build directory
`C:\dgps4-a48\work\build_fix12c_a48`.

- Build:
  `cmake -S C:/dgps4-a48/repo -B C:/dgps4-a48/work/build_fix12c_a48 -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON`
  then `cmake --build C:/dgps4-a48/work/build_fix12c_a48 -j 8`
  (MinGW g++ 15.2.0, 667 targets) -> BUILD_OK; after the test edit, incremental
  rebuild compiled `test_main_game_session_results.cpp.obj` and relinked
  `dg_gameplay_session_tests.exe`.
- Session target: `C:\dgps4-a48\work\build_fix12c_a48\bin\dg_gameplay_session_tests.exe`
  -> `Summary: 51/51 tests passed, 0 failed checks` (exit 0); witness line
  printed. (An initial run caught a test-side expected-counter typo 400 vs
  actual 416; fixed to `sizeof(xps)/sizeof(xps[0]) * 16` and reran green.)
- Full ctest: `ctest --output-on-failure -j 4` in the build directory ->
  `100% tests passed out of 201`, 19.58 s (evidence
  `ctest_full_summary.txt`). Verbose `ctest -V -j 4` -> exit 0, 16.61 s;
  `ctest -V -R "^gameplay\.session_controller$"` -> exit 0 with the witness
  line (used as ledger evidence `ctest_gameplay_session_verbose.txt`).
- Witness ledger:
  `python tools\parity\fix12_agent22c_retry_witness_ledger.py --ctest-output reports/evidence/fix12c/agent-48/gameplay_session_tests_output.txt --out reports/evidence/fix12c/agent-48/f6_witness_ledger_verified.json --out-text reports/evidence/fix12c/agent-48/f6_witness_ledger_verified.txt`
  -> `F6 witness ledger verdict: PASS` (base 64 / new=49 continue=4 empty=11,
  a22 rows=32 extra=13, a40 rows=16 counts `{'': 8, 'From=NewGame?': 6,
  'From=Continue?': 2}`, cpp checked=True, problems=[]). The script requires
  the exact un-prefixed C++ line, so the raw test-binary output was passed
  (ctest -V prefixes lines with `137:`).
- LP/reset original-exe probe:
  `python tools\parity\fix12c_agent48_lp_reset_probe.py --out reports/evidence/fix12c/agent-48/lp_reset_exe_probe.json`
  -> `byte_anchors=163/163 rel32_targets=21/21 memory_write_scan=PASS`,
  `datatable sha256=f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf sha256_ok=True rows=20 lp_bands={'1-2': [0], '3-5': [1], '6-9': [2], '10-20': [3]} bands_ok=True`,
  `matrix rows=52 sha256=a8031510389f508073adb106542898a3bdcd9856903be0163651d0ed8cb4fd53`,
  `override rows=24 sha256=1334051fde3fdf3e51d060ce512d78550a9f2ab0f89b02ad016baff6d59c6621`,
  `VERDICT: PASS`. Rerun to a second path produced byte-identical output
  (35,353 B, sha256 `c078d0d2...`) proving determinism.
- Original-exe F6 probes (live, exe cache restored):
  - `python tools\parity\fix12_agent22_retry_open_level_options.py --out C:\dgps4-a48\work\fix12c_a48_runs\a22_reader_probe_live.json`
    -> VERDICT PASS, counts above; disasm sha256 identical to committed.
  - `python tools\parity\fix12_agent40_retry_writers_probe.py --check reports\evidence\fix12\agent-40\retry_writers_probe.json --out C:\dgps4-a48\work\fix12c_a48_runs\a40_writers_probe_live.json`
    -> `CHECK PASS`, canonical sha256 `bf93827b...` identical to committed.
- Scoring validator: `python tools\gameplay\p07_validate.py --exe` ->
  `[data] hashes 5/5 PASS`, `[vectors] 414/414 PASS units=30`,
  `[dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=414 PASS`,
  `[constants] 111/111 PASS`,
  `[exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS`,
  `OVERALL PASS` (evidence `p07_validate_exe.txt`).
- p20 pins:
  - `python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl --expect-sha256 f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12 --expect-bytes 106311`
    -> `PASS ... bytes=106311 records=769`, exit 0.
  - `python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --golden analysis\parity\p20_trace_golden.json`
    -> PASS exit 0.
  - `python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl --session-trace-hash a6ce4727d645f155`
    -> `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result transitions conform)`.
  - Direct file hashes: `analysis/gameplay/r15_full_round_trace.txt` 37,533 B
    sha256 `c009aa85752418c7c8854ecd2d9c2d5b400b57ae0952af46edef0dcdd255f606`;
    `analysis/parity/p20_full_playthrough.trace.jsonl` 106,311 B sha256
    `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`;
    `analysis/parity/p20_trace_golden.json` 2,624 B sha256
    `734a32b10917646555c58264f38dff470428b826bfcc93d9fa1b2fc94f206437`.
  - The seed-12345 trace hash `581e1b878bc2cfbb` from the owner report was not
    independently regenerated on this slice (not claimed as re-verified here).

## Handoff / Next steps

- Integrator: this helper branch (`agent-48/help-fix12c`) adds only the two new
  regression-test blocks in `tests/gameplay/test_main_game_session_results.cpp`,
  the new probe tool `tools/parity/fix12c_agent48_lp_reset_probe.py`, evidence
  under `reports/evidence/fix12c/agent-48/`, and this report. Cherry-pick the
  helper commits onto `agent-22/fix12c` or the fix12 union; no production
  source change is requested from this slice.
- Re-run on a host with the original exe cache:
  `python tools\parity\fix12c_agent48_lp_reset_probe.py` (expect PASS,
  163/163 + 21/21 + memory_write_scan PASS, sha256 `c078d0d2...`), plus the
  a22/a40 live probes and full `ctest` on the merged tree.
- Remaining BLOCKED residuals stay open until live evidence exists:
  `B_RETRY_OPTION_BYTES` / `B_RUNTIME_CAPTURE` (no live original runtime
  capture or PS4 console capture was performed; all evidence here is static
  original-exe bytes, recovered probes, and host unit/ctest results),
  `B_SHOW_GROWTH_LEFT` (slot-84 thunk body undecoded; field names for
  +0x1b0/+0x1b4/+0x1b6/+0x1c8 unrecovered), and PS4 console parity (PENDING).
  Do not promote static evidence to a live/console pass.

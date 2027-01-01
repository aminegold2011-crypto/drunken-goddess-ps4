# fix12c — helper report (agent-1): independent original-exe verification of F6 retry options, LP/reset recompute and AddBattleXP anchors

## Summary

Independent helper verification on branch `agent-1/help-fix12c`, based on owner a22's
`04cb1fcfb038bd3a04a8756617349542908fcdfe` (`fix12c: F6 witness ledger + fresh
r15/p20 pins + LP=0/current_game_level docs and evidence`). No owner code, pins or
evidence were modified; all changes are additive (one new probe tool, one new
offline test, one new evidence directory, this report).

What this slice did, chosen because agent-22's host lacked `C:\dgps4-cache` and
a39/a40/a48 already own the AddBattleXP/writer/LP-static summaries:

1. Re-ran the owner's committed probes **live against the original shipping exe**
   on this host (exe pin `9c657b78...5aa082`, 151,393,064 B, image base
   `0x140000000`): a22 F6 `GetRetryOpenLevelOptions` probe, a40 retry-writer
   probe (`--check`), `p07_validate.py --exe`, owner ctest/session binaries and
   the a22c witness ledger.
2. Added a new deterministic, committed **LP/reset original-exe anchor probe**
   (`tools/parity/fix12_agent1_lp_reset_probe.py`) covering ctor LP=0, no
   `initial_lp`, `ApplyLevelRow` LP/MaxLP=row.LP, `ResetProgressForNewGame ->
   ResetOrTransitionCore` reset recompute, GetDifficulty/GetEffectiveTotalXP/
   CalcLevelForXP/GetMaxPlayerLevel/GetLevelRow, StartNewGameWithDifficulty,
   Shipping demo flag = false, the `DT_PlayerLevelStatus` pin and LP bands, and
   23 offline reset/LP vectors. Live result: **PASS (95/95 anchors, 17/17 call
   targets, 95/95 Capstone text checks, 23/23 vectors, 9/9 host-source checks)**.
3. Cross-reviewed the owner tree against the original disassembly and host
   sources; found no functional mismatch on `04cb1fcf`. Documented three
   non-blocking observations and truthful BLOCKED items (see below).

## Changes

New files only:

- `tools/parity/fix12_agent1_lp_reset_probe.py` — stdlib PE32+ mapper (no pefile
  needed) + optional Capstone 5.x instruction-text check; 95 anchor byte strings
  and 17 rel32 call-target checks from the pinned exe; demo flag bytes
  `32c0c3` at `0x144480680`; `DT_PlayerLevelStatus` sha256/rowCount/LP-band/spot
  checks; offline model + 23 vectors; host-source sanity checks
  (`initial_lp` absent in code, recompute functions present); JSON/TXT evidence
  output; `--offline` mode for CI without the original cache.
- `tests/parity/test_fix12_agent1_lp_reset_probe.py` — 9 stdlib unittest cases
  (model vectors, ctor LP=0, reset LP recompute from row, LP bands, difficulty
  override/demo, effective-XP floor clamp, call-target decoder, offline CLI PASS,
  anchor-table shape). Runs without the exe.
- `reports/evidence/fix12/agent1/lp_reset_anchors_probe.json` +
  `lp_reset_anchors_probe.txt` — live probe output (verdict PASS).
- `reports/evidence/fix12/agent1/live_rerun_a22_retry_open_level_options.json` +
  `_disasm.txt` + `live_rerun_a22_stdout.txt` — fresh original-exe F6 probe run.
- `reports/evidence/fix12/agent1/live_rerun_a40_retry_writers_check.txt` — fresh
  original-exe writer-probe `--check` run.
- `reports/evidence/fix12/agent1/live_rerun_p07_validate_exe.txt` — p07 `--exe`.
- `reports/evidence/fix12/agent1/live_rerun_owner_ctest_201.txt` — `ctest` run.
- `reports/evidence/fix12/agent1/live_rerun_ledger.txt` — witness-ledger repro
  and the CRLF/LF pin explanation.
- `reports/helpers/fix12c-agent-1.md` — this report.

## Verification

### 1. Independent original-exe reruns (all on `04cb1fcf`, clean build)

Build used for C++ runs: `C:\dgps4-a1\work\agent1-build` (Ninja, Release,
source `C:/dgps4-a1/repo`); build exit 0. Python host: `pefile 2024.8.26`,
`capstone 5.0.7` installed locally (not required by the new tool except optional
Capstone).

- **a22 F6 probe** — `python tools\parity\fix12_agent22_retry_open_level_options.py`:
  exe pin size/sha OK; `byte_checks: 65/65`; `call_checks: 10/10`;
  `lea_checks: 2/2`; truth-table counts `{"From=NewGame?": 17, "From=Continue?": 4, "": 11}`;
  u16 vectors `10/10`; Capstone 5.0.7 disassembled the thunk `0x144d208e0`
  (36 insns), impl `0x144e65a70` (109 insns), ChallengeCheck `0x144e0c370`
  (17 insns), demo flag `0x144480680` (2 insns); `VERDICT: PASS`. Live JSON vs
  committed `reports/evidence/fix12/agent22/retry_open_level_options_probe.json`:
  the only differing field is `u16_vector_crosscheck.path` (owner host
  `C:\dgps4-a22\repo` vs `C:\dgps4-a1\repo`). Saved in
  `reports/evidence/fix12/agent1/live_rerun_a22_*`.
- **a40 writer probe** — `python tools\parity\fix12_agent40_retry_writers_probe.py
  --repo . --check reports\evidence\fix12\agent-40\retry_writers_probe.json
  --json-out ... --disasm-out ...`: `named_entries=7/7 byte_anchors=115/115
  call_checks=19/19 pdata_chunks=9/9 xrefs=10/10`, `writer_scan=CHECKED(10/10
  funcs)`, `writer_sites=35 decoy_writes=15 outcome_rows=16`,
  `probe_canonical_sha256=bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`;
  `CHECK PASS` against committed evidence. Freshly emitted JSON 79,921 B
  sha256 `0f55aab7...34ff`, disasm 121,981 B sha256 `bfecbb2e...745d`.
- **p07 scoring gates** — `python tools\gameplay\p07_validate.py --exe`:
  hashes 5/5, vectors 414/414 (30 units), dossier 30/30, constants 111/111,
  exe sha/size + image base + fingerprints 88/88 + data checks 14/14,
  `OVERALL PASS`.
- **Owner C++ tests** — `ctest --test-dir C:\dgps4-a1\work\agent1-build
  --output-on-failure -j 8`: **201/201 passed, 0 failed** (21.08 s, log saved).
  Direct `dg_gameplay_session_tests.exe`: **51/51 checks passed**, witness line
  `fix12c_f6_witness: base_rows=64 raw_rows=210 counts new=49 continue=4 empty=11`.
  Owner pins reproduced on this build: r15 597 entries / 153 ticks hash
  `a6ce4727d645f155`, seed12345 `581e1b878bc2cfbb`, p20 769 records / 767 body /
  106,311 B sha256 `f1d10cba...de12`.
- **a22c witness ledger** — reproduced with the committed ctest file: verdict
  PASS, `base rows=64 counts new=49 continue=4 empty=11`, a22 probe ok, a40
  probe ok, cpp witness checked. TXT output sha256 `55B346C2...01C8` matches
  committed `f6_witness_ledger.txt`. The regenerated JSON differs from committed
  `A5995D59...` at exactly one field: `cpp_verification.ctest_output`
  (committed JSON records 5556 B `2CAD39AB...`, regenerated records 5451 B
  `E02C0693...` for the committed LF file). Explanation verified: the 5556-byte
  image is the Windows CRLF working-tree output; a fresh direct
  `dg_gameplay_session_tests.exe` run on agent-1 reproduced exactly 5556 B /
  `2CAD39AB039CA7230266E52C39F7861103EFCFF49DFF016F83A68C6DF862B4F0`, and git
  `eol=lf` normalization yields the committed 5451 B / `E02C0693...` file. All
  logic fields match; see `live_rerun_ledger.txt`.

### 2. New LP/reset anchor probe (independent, live)

Command: `python tools\parity\fix12_agent1_lp_reset_probe.py` (default exe and
outputs). Result: `verdict: PASS`.

- exe size/sha256/image base OK; **anchors 95/95 bytes**, **call targets 17/17**,
  Capstone 5.0.7 **95 disassembled / 0 text mismatches**. Groups:
  ctor 4/4, apply_level_row 4/4, reset_progress_for_new_game 4/4, reset_core
  29/29, start_new_game 11/11, get_difficulty 10/10, effective_total_xp_wrapper
  7/7, effective_total_xp_core 9/9, calc_level_for_xp 10/10, max_player_level
  5/5, get_level_row 2/2.
- Demo flag `0x144480680` bytes `32c0c3` (`xor al, al; ret` -> Shipping is not a
  demo build).
- `DT_PlayerLevelStatus`: sha256
  `f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf` OK, 20 rows,
  LP rows 1-2 = 0, 3-5 = 1, 6-9 = 2, 10-20 = 3 OK, spot fields row2
  (30/33/0) and row20 (125/191/LP 3/AlcoholMax 34) OK.
- Offline model vectors **23/23**: fresh reset level 1 LP 0; Normal XP 30->L2
  LP0, 59->L2, 63->L3 LP1, 100->L4, 141->L5, 186->L6 LP2, 236->L7, 290->L8,
  349->L9, 413->L10 LP3, huge ->L20 LP3; negative XP clamped 0; final game
  level 5 forces Hard thresholds (33->L2, 71->L3 LP1, 523->L10 LP3); game level
  4 does not override; Hard multiplier 1.5 floor(150) -> L4 LP1; Normal ignores
  multiplier; demo forces difficulty 0; null table keeps saved level with no
  ApplyLevelRow (LP untouched); rule `MaxPlayerLevelOverride=5` clamps to L5.
- Host source checks 9/9 (`initial_lp` only appears in comments; recompute
  functions present).

Anchors independently re-derived and matching a48's LP slice: ctor
`0x144d11683` writes qword 0 to `+0x244` (LP and MaxLP) and `0x144d1168a`
writes level 1; `ApplyLevelRow 0x144e05e50` (`0x144e05f04`/`0x144e05f0d`) writes
row `+0x1c` to `+0x248` and `+0x244`; `ResetProgressForNewGame 0x144d273e0`
calls `0x144e106f0`; reset path `0x144e10cb7..0x144e1121a` saves level/XP/diff,
calls DeleteOldSave `0x144e11540`, restores diff, clamps XP `max(0)`, calls
GetMaxPlayerLevel, computes effective difficulty (demo / GameLevelCount>1 and
`current_game_level==count` -> Hard), effective XP `0x144e0ad70`, CalcLevelForXP
`0x144e07fb0`, clamps level to `[1, max_level]`, writes `+0x24c`, calls
GetLevelRow `0x144e0b130` and ApplyLevelRow `0x144e05e50`; null table
(`+0x2d8==0`) falls back to saved level and skips ApplyLevelRow. Host
`MemoryProgressService::reset_recovered_progress_baseline` and
`scoring_recovered.cpp` (`get_difficulty`, `effective_total_xp`,
`calc_level_for_xp`, `max_player_level`, `apply_level_row`, `get_retry_open_
level_options`, `add_battle_xp`) match these anchors and vectors.

### 3. Cross-review findings

No functional mismatch found in `04cb1fcf` on the F6 truth table/precedence,
LP=0 ctor/no `initial_lp`, reset/new-game LP recompute, `current_game_level`
forwarding in `add_battle_xp`, or the shipped-rule defaults (GameLevelDatas
count 5, HardModifiers omits XPMultiplier so CDO 1.0 applies). Observations for
owners:

1. **a6 retry-save state machine scope gap in `04cb1fcf`** (not a defect in this
   branch): a20's `#fix12c` message listed a6 `6b9596ee` (retry_save_state.h/.cpp,
   6 tests, probe PASS) as still-needed fix12c scope, and `04cb1fcf` does not
   contain it. a20 has since merged `04cb1fcf` as `944774aa` and WIP-merged a6
   in `origin/agent-20/fix12` @ `f6a226f7`. a22/a20 should confirm the final
   fix12c/final tree includes a6 before the release gate. This helper branch is
   additive on top of `04cb1fcf` and should merge cleanly in either order.
2. **Witness-ledger JSON pin is line-ending sensitive** (minor determinism):
   committed `f6_witness_ledger.json` pins the CRLF working-tree bytes of the
   ctest/session output (5556 B, `2CAD39AB...`) while the committed file is LF
   (5451 B, `E02C0693...`); regenerating on a clean checkout passes with an
   identical TXT hash but a different JSON at that one pin. Suggested follow-up:
   normalize line endings before hashing, or record both hashes.
3. **Null-DT reset fallback**: host `reset_recovered_progress_baseline` always
   passes the static `default_level_rows()` table, whereas the original reset
   path checks `+0x2d8` and falls back to the saved level without ApplyLevelRow
   when null. Not reachable with Shipping data; documented only.
4. `add_battle_xp` H3 remains covered by a39's independent verification; this
   report only re-checked its anchors indirectly through the p07 and ctest gates
   and did not duplicate a39's residual witness work.

### 4. Blockers (truthful, unchanged)

| Blocker | Status on this slice | Evidence / why |
|---|---|---|
| `B_RETRY_OPTION_BYTES` — live per-result option bytes at `GetRetryOpenLevelOptions` time | **BLOCKED** | Static disassembly truth table/writers verified (`65/65`, `115/115` anchors, 16 outcome rows), but no live original-runtime observation of the option byte array per retry result exists here. No guessed bytes were added. |
| `B_RUNTIME_CAPTURE` — live original runtime / PS4 console capture | **BLOCKED** | No PS4 hardware or instrumented live original run on this host; all checks are static exe + committed cooked-table extracts + host unit tests. PS4 console parity remains PENDING. |
| `B_SHOW_GROWTH_LEFT` — slot-84 thunk body / field names `+0x1b0/+0x1b4/+0x1b6/+0x1c8` | **PENDING (not in this slice)** | Unchanged from owner report; no new evidence claimed here. |

None of the above is claimed as PASS, and no placeholder bytes/formulas were
introduced. `--offline` mode of the new probe marks exe checks `SKIPPED`, never
PASS, when the original cache is absent; the live `PASS` comes only from the
pinned original exe run on this host.

## Handoff / Next steps

- Owner a22 / integrator a20: merge `agent-1/help-fix12c` (helper ref
  `origin/helpers/fix12c/agent-1` after delivery); it is additive on `04cb1fcf`.
  Regenerate final pins/goldens once on the merged final tree (including a6 if
  in scope).
- Optional: normalize line endings before hashing the ctest/session output in
  the a22c ledger, or record the CRLF+LF hashes in the ledger.
- Re-run `python tools\parity\fix12_agent1_lp_reset_probe.py` and
  `python tests\parity\test_fix12_agent1_lp_reset_probe.py -v` on any host with
  the original cache (offline mode works without it).
- Next for agent-1: pick the next open/parity row via `fleet-board.py next` (or
  P95-30 original-game logic cross-review in `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md`).

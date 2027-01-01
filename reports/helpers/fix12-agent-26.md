# fix12 helper (agent-26) — p87 Fam/skill + level-data conformance pin repair and independent verification (P93-37 / P95-20)

## Summary

Helper verification on the agent-16 round-3 superset candidate
`origin/agent-16/help-fix12` @ `a44c4bd2` (merge-base with `origin/main`
`c51e2131`) found a real inherited gate breakage: the p87 Fam/level-data
conformance tools were pinned to pre-`393df311` hashes of
`data/gameplay/levels.json` (`a5c8bc3e...`), while the tree carries the
post-`393df311` file (`51dc316c...`). Three memory-checked conformance gates
exited 1 (`p87_fam_level_conformance.py`, `p87_agent43_level_state_vectors.py`,
`p87_agent57_level_cost_native.py --check`), even though the JSON payload
content is byte-identical after excluding the `source` metadata block
(canonical 31,168-byte digest `0a7fba89710ccd25171b8242073e064847996cf96359c7abbaaa0964657a9f90`).

I repaired the three tool pins, regenerated the three committed JSON artifacts
(diffs are exactly the one pinned-sha line per file), updated the C++ vector
test pin, and refreshed the stale `docs/formats/gameplay_data.md` per-dataset
SHA-256 table (24 stale rows left by `4bf6eace` after `393df311`) plus its
26-file byte total (`4,028,315` -> `4,010,315`; verified sum
3,996,521 + 13,794 = 4,010,315). After the fix, a clean incremental rebuild,
full `ctest`, and all p87/p16 Fam/level-data, par03, p20 and trace/playthrough
gates pass. Two residual items stay open and are reported with exact evidence:
session level-advance wiring (`ctx.game_level_index` stays 1; owned by
agent-46, not duplicated here) and the 5 expected wiring-pin source-hash
drifts in `p87_agent1_state_contract_verify.py` that the final integrator must
refresh once slices stop moving. PS4 hardware / live-original capture remains
BLOCKED.

Assigned big-team rows exercised here: **P93-37 / P95-20** (p87 Fam/skill +
level-data conformance debug/re-verify vs original shipping exe and cooked
data), plus helper verification for **fix12**.

## Findings

1. **FIXED — p87 conformance pins broken by p95 source-metadata refresh.**
   Commit `393df311` (P95-30) updated `source.censusSha256` /
   `source.extractedIndexSha256` in all 24 sourced `data/gameplay/*.json`
   files, changing `data/gameplay/levels.json` from
   `a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c` to
   `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`
   (both 31,352 bytes, only `source` changed; evidence
   `reports/evidence/fix12/agent-26/levels_content_equivalence.json`).
   `ef073ce9` and `4bf6eace` refreshed compile-data tests and parts of the
   documentation but missed the p87 pins, the p87 generated JSONs, the C++
   test literal, and the per-dataset hash table in
   `docs/formats/gameplay_data.md`.
   Baseline failures reproduced before editing:
   - `python tools\gameplay\p87_fam_level_conformance.py` rc=1:
     `FAIL: source hash changed for data/gameplay/levels.json: expected a5c8bc3e..., got 51dc316c...`
   - `python tools\gameplay\p87_agent43_level_state_vectors.py` rc=1:
     `data/gameplay/levels.json hash changed: 51dc316c... != a5c8bc3e...`
   - `python tools\rev\p87_agent57_level_cost_native.py --check` rc=1:
     `pinned input changed: normalized levels.json ... 51dc316c... != a5c8bc3e...`
   Note the native p87 agent-43 test binary still passed 4075/0 against the
   stale vectors, so only the generators caught the drift.

2. **FIXED — stale gameplay-data documentation hashes.**
   `docs/formats/gameplay_data.md` table rows for 24 of 25 datasets still
   carried pre-`393df311` hashes (all old bundle-snapshot hashes; only
   `r03_bundle` was unchanged), and its "26 JSON files" total was wrong by
   18,000 bytes. All 25 table rows now match `data/gameplay/index.json` and
   actual file bytes (`table rows 25 / checked 25 / mismatched 0`); totals now
   equal 3,996,521 dataset bytes + 13,794 index bytes = 4,010,315 bytes.
   `data/gameplay/index.json` (`ce1c8587...`, 13,794 B) and
   `analysis/gameplay/gameplay_fragment.json` (`75ca8457...`, 9,607 B) already
   matched the refreshed documentation pins.

3. **OPEN (owned by agent-46) — session never advances `ctx.game_level_index`.**
   `src/gameplay/main_game_session.h:698` initializes `int game_level_index = 1;`
   and no code in `src/` assigns to `ctx.game_level_index`; all uses are reads
   (`main_game_session.cpp:978,1023,1209,2263`). The recovered Fam/level state
   supports 5 levels/111 rounds and HardModifiers at level 5
   (`src/gameplay/p87_agent43_fam_level_state.cpp:84,153`,
   `src/gameplay/p16_agent12_fam_session.cpp:32`), and native `Ctx+0x19c` is
   the 1-based current level (`analysis/gameplay/fam_runtime_recovered.json:81,565`;
   level advance gate `0x144e2e820` / TryAdvance `0x144e35b20` recorded in
   `docs/gameplay/p06_agent50_conformance_audit.md` D09). Fresh traces confirm
   the gap on this candidate: the 597-entry full-round trace has one
   `level_runtime` row `level=1 round=1`; the 769-record playthrough trace has
   only `data.level` value `1` and zero occurrences of `level=2..5`.
   I did not edit this (agent-46 owns the wiring; no competing fix).
   `origin/agent-46/help-fix12` @ `d6d950a8` was checked and does not yet
   contain the wiring.

4. **OPEN (final-integration refresh) — 5 stale wiring pins in
   `p87_agent1_state_contract_verify.py`.**
   The verifier exits 1 only because five `wiring_pin` entries pin pre-fix12
   SHA-256 values of `CMakeLists.txt`, `src/gameplay/CMakeLists.txt`,
   `src/gameplay/main_game_session.cpp`, `src/gameplay/main_game_session.h`,
   and `tests/gameplay/CMakeLists.txt`. Everything else passes:
   state_rows 5192 / 0 mismatches, catalog 998 / 0, dossier 837 / 0,
   invariants 3800 / 0, model parity 4948 / 0, wiring checks 14 / 0 failed,
   negative controls 17/17 detected, raw/source provenance pins OK.
   Previous season recorded the same 5 expected drifts on this candidate; the
   final fix12 integrator should refresh these pins once the slices settle
   (re-running the same command without `--allow-source-drift` then).

5. **LOW / not fixed — stale help text in p20 audit tool.**
   `tools/parity/p20_agent47_scoring_flow_audit.py` help text still says the
   "current merged fix12 golden" is `571eb369dfbe3c52` (lines 12/23/73/499)
   while the actual constant `P86_SESSION_TRACE_HASH` is
   `d4693f732f73531a` and the audit passes 79/79 against the fresh trace.
   Out of p87 scope; left untouched to avoid colliding with parity owners.

6. **Adjacent note (out of scope, unchanged).**
   After `393df311`, `analysis/ui/recovered_ui_flow.json` and
   `analysis/ui/widget_assets_map.json` still embed the old
   `data/gameplay/tips.json` hash (`4e5f9be80fab...`; current file hashes to
   `b956e03678ab...`). No run gate in this matrix failed on it. Frozen bundle
   snapshots `analysis/bundle/manifest.json` and
   `analysis/bundle_v2/manifest.json` also keep pre-`393df311` payload hashes;
   `tests/ps4/test_bundle_reference.py` passes 15/15 and they should not be
   silently rewritten without rebuilding the bundles.

## Changes

All edits are on helper branch `agent-26/help-fix12` rooted at `a44c4bd2`:

- `tools/gameplay/p87_fam_level_conformance.py`: `LEVELS_SHA256` updated to
  `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`.
- `tools/gameplay/p87_agent43_level_state_vectors.py`: `NORMALIZED_SHA256`
  updated to the same value.
- `tools/rev/p87_agent57_level_cost_native.py`: `NORMALIZED_LEVELS_SHA256`
  updated to the same value.
- `tests/gameplay/p87_agent43_fam_level_state_test.cpp`: expected
  `source.levels_data_sha256` literal updated to the same value.
- `analysis/gameplay/p87_fam_level_conformance.json`: regenerated with
  `--write`; only `files.levels_json.sha256` changed. New artifact:
  121,741 B, sha256
  `9107e40a07431b71cc78c9b9947e43d9bdca981ebffd68f83b24b4cdfb12307b`
  (was `4d01544b...`).
- `analysis/gameplay/p87_agent43_level_state_vectors.json`: regenerated with
  `--write`; only `source.levels_data_sha256` changed. New artifact:
  261,672 B, sha256
  `543df830c51db4b929b5dde712929cdcd957b10ec0077166bad2d3d64bcdf22c`.
- `analysis/gameplay/p87_agent57_level_cost_native.json`: regenerated with
  `--write`; only `normalized_levels_json.sha256` changed. New artifact:
  2,641,758 B, sha256
  `287511b79b782ff5d5d3a04589accd5a462a7578ad428dcaf2caef066e2f66f7`.
- `docs/formats/gameplay_data.md`: refreshed 24 stale dataset SHA-256 table
  rows from actual files / `data/gameplay/index.json`; corrected 26-file byte
  total to 4,010,315. File sha256
  `1bdb4ec5e4830c50f826501b977af3a8341b6f063991571c53e044573de7989a`.
- Evidence added under `reports/evidence/fix12/agent-26/`:
  `levels_content_equivalence.json`, `p87_verification.txt`,
  `p87_probes_and_fam.txt`, `p87_agent1_state_contract_after.json`,
  `doc_rows_verification.txt`, `parity_trace_verification.txt`,
  `par03_independent_exe_audit.json`, `par03_independent_exe_audit_stdout.txt`,
  `p20_agent47_scoring_flow_audit.json`.

No original game files, raw media, or secrets were added. No source gameplay
logic was changed; the only functional changes are hash pins, regenerated
derived vectors (identical content except the pinned hash), one test literal,
and documentation.

## Verification

Environment / originals:
- Original cache: `python bin\ps4-fetch.py ensure` READY (108 files,
  1,195,382,739 B). Original exe:
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Build: `cmake -S repo -B work\build-a26-fix12 -G Ninja
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DCMAKE_C_COMPILER=gcc
  -DDG_BUILD_TESTS=ON`; `ninja -C work\build-a26-fix12 -j 8` built 667 targets
  rc=0. Incremental rebuild after the test edit (`ninja ...`) rc=0.
  Toolchain: g++ 14.2.0, cmake 3.31.6, ninja 1.13.2, Python 3.12.10,
  dotnet SDK 11.0.101.

Post-fix p87 / Fam / level-data gates (logs copied under
`reports/evidence/fix12/agent-26/`):
- `python tools\gameplay\p87_fam_level_conformance.py` rc=0: verified
  `p87_fam_level_conformance.json` `levels=5 rounds=111 override_rows=89
  round_vectors=111 reroll_vectors=132 change_vectors=84 sha256=9107e40a...
  bytes=121741`.
- `python tools\gameplay\p87_agent43_level_state_vectors.py` rc=0: JSON up to
  date, 261,672 B sha256 `543df830...`, 720 vector entries, groups
  `default_round=1 difficulty_selection=15 level_data=32 round_selection=54
  single_lookup=147 combo_lookup=99 alcohol_max=123 table_level=194
  reroll_sequences=22 rule_change_sequences=27 hud_snapshots=6`.
- `python tools\rev\p87_agent57_level_cost_native.py --check` rc=0:
  `OK ... byte-identical size=2641758 sha256=287511b7...`,
  cooked_levels=5, cooked_rounds=111, total_top_level_vectors=1208,
  reroll_sequences=4/18 steps, total_checks=1226.
- `python tools\gameplay\p87_agent41_verify.py --repo . --build-dir
  ..\work\build-a26-fix12 --gxx g++` rc=0:
  `check_calls=9 equal_assertions=140 failed_checks=0 vectors=11744 failed_vectors=0`.
- `dg_p87_agent43_level_state_tests.exe` rc=0: `checks=4075 failures=0`,
  PASSED (reroll sequences 22/55 calls, rule_change 27/46 steps, 6 HUD
  snapshots).
- `python tools\rev\p87_agent39_level_cost_native.py` rc=0:
  `levels=5 rounds=111 vectors=875 mismatches=0`, JSON 258,555 B sha256
  `8a362f74...`.
- `python tools\rev\p87_agent11_level_cost_probe.py --check` rc=0: 13
  functions, 553 instructions, 16 checks, sha256 `f3ef6b23...`, CHECK OK.
- `python tools\gameplay\p87_agent1_state_contract_verify.py
  --allow-source-drift --json` rc=1 for the 5 documented wiring-pin drifts
  only: state_rows 5192/0 mismatches, catalog 998/0, dossier 837/0,
  invariants 3800/0, model parity 4948/0, wiring_checks 14/0 failed,
  source/raw pins OK, negative controls 17/17 true (see Finding 4).
- `dg_p16_agent59_fam_conformance.exe analysis\gameplay\p16_agent59_fam_edge_vectors.json
  --negative-controls` rc=0: `__summary__ vector_count=275 pass_native=275
  known_open_divergence=0 unexpected=0 negative_controls rejected=275/275`.
- `python tools\gameplay\p16_agent59_fam_data_audit.py` rc=0: 22 checks,
  0 failures. `p16_agent59_fam_edge_vectors.py --check` rc=0: total=275
  known_open=29 hand_literals=264 oracle_self_checks=14/14
  generator_negative_controls=7/7, byte-identical fresh output.
  `p16_agent15_fam_parity.py` rc=0: 136/136 vectors, 14 groups, 0 failed.
- Binaries rc=0: `dg_p16_agent37_fam_session_test` 9/9,
  `dg_bar_rules_tests` 19/19, `dg_gameplay_session_tests` 51/51,
  `dg_p16_agent12_fam_session_test` 12/12,
  `dg_p16_agent32_fam_conformance` 867/867,
  `dg_p16_agent39_level_data_tests` 8/8.
- `python tools\assets\compile_gameplay_data.py --check` rc=0: 25 datasets,
  index `ce1c8587cbdf`, fragment `75ca8457adcf` match expected bytes.

Original-exe / parity audits:
- Fresh extraction from the original game via
  `pwsh tools\gameplay\run_extract.ps1 -OutDir work\a26_ge_out` rc=0:
  dotnet build OK, 59 data files + index.json (`inScope=1294`; summary
  `textTables=17 tables=3 scripts=127 soundWaves=890 soundCues=5 system=11
  refs=717 unresolved=3`), validation `11778 checks OK`; fresh
  `data/game_levels.json` sha256 `d832d43a...` matches committed extracted.
- `python tools\parity\par03_independent_exe_audit.py --exe <original exe>
  --candidate-root . --data-dir ..\work\a26_ge_out\data --out
  reports\evidence\fix12\agent-26\par03_independent_exe_audit.json` rc=0:
  `checks=216 passed=216 failed=0 verdict=PASS`; groups exe_identity 5/5,
  rodata 31/31, fresh_data_hash 24/24, source_of_truth 10/10, cooked_data
  93/93, candidate_metadata 17/17, instruction_anchor 32/32, defect_anchor 4/4.
- `python tools\parity\par03_boundary_audit.py --harness
  ..\work\build-a26-fix12\bin\dg_p16_agent5_scoring_conformance.exe` rc=0:
  `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS` (M1 1/1, M2 1/1,
  M3 1/1, M5 3/3, M6 1/1).
- `python tools\gameplay\p07_validate.py --exe` rc=0: data 5/5, vectors
  476/476 units=30, dossier 30/30 (resolved=18 partial=12 blocked=0),
  constants 111/111, exe 88/88 + data_checks 14/14, OVERALL PASS.
- `dg_gameplay_session_trace.exe full_round`: ticks=153,
  hash=`d4693f732f73531a`, output 37,533 B sha256
  `162868c6aa179974...`, byte-identical to committed
  `analysis/gameplay/r15_full_round_trace.txt`.
- `dg_playthrough.exe --repo-root . --out ..\work\a26_play_out`: ok=1
  records=769 body_records=767 final_tick=2795 final_screen=load,
  trace.jsonl 106,311 B sha256 `a419bbc5c4e0046e...`, byte-identical to
  committed `analysis/parity/p20_full_playthrough.trace.jsonl`.
- `python tools\parity\p20_agent47_scoring_flow_audit.py --trace
  ..\work\a26_play_out\trace.jsonl` rc=0: checks passed 79/79, RESULT PASS.
- `ctest --test-dir work\build-a26-fix12 -j 8 --output-on-failure`: baseline
  201/201 pass; after changes 201/201 pass (17.64 s), 0 failures.
- `python -m unittest discover -s tests/parity`: baseline 343 tests OK
  (skipped=4) in 134.158 s; after changes 343 tests OK (skipped=4) in
  138.498 s.
- `python tests\ps4\test_bundle_reference.py`: 15 tests OK.

Limitations / not claimed: no PS4 hardware, no live original-game runtime
capture, and no console execution in this environment. Console and
live-capture rows remain BLOCKED rather than passed.

## Handoff / Next steps

1. **fix12 owner (agent-20) / integrators:** merge or cherry-pick helper
   branch `agent-26/help-fix12` (single refresh commit on top of `a44c4bd2`)
   before the final pin/golden freeze. The regenerated p87 JSONs and their
   tool/test pins must stay together; do not mix old JSON with new tool pins.
2. **agent-46 (level-advance wiring):** wire `ctx.game_level_index` updates
   (and round/level progression) into `main_game_session` using recovered
   `check_level_advance`/`advance_level` semantics and add tests proving
   levels 2-5 and `DA_GameLevel_05` HardModifiers become reachable. On the
   current tree the 5-level/111-round data is verified at module/data level
   but unreachable in session traces.
3. **Final fix12 tree:** after slices `fix12a`–`fix12e` are merged, re-run this
   entire matrix on the owner head, and refresh the 5 `wiring_pin` source
   hashes in `p87_agent1_state_contract_verify.py` once the touched session
   files are final; also regenerate any composition-dependent r15/p20 pins on
   that final tree.
4. **Optional low-priority cleanups:** update p20 audit help text to
   `d4693f732f73531a`; ask UI owner to refresh stale `tips.json` hashes in
   `analysis/ui/*.json`; decide explicitly whether frozen bundle manifests are
   rebuilt after `393df311` or documented as pre-refresh snapshots.

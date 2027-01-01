# fix12 — helper agent-36: p16_agent38 synthetic parity corpus drift on the fix12 candidate tree

## Summary

On fix12 candidate base `68e0ff0e` (`origin/agent-13/help-fix12`), the fix12 tree had **4 failing parity tests + a failing parity gate** caused by recovered-model corrections that were never propagated to the synthetic `p16_agent38` corpus:

- `tests.parity.test_p16_agent38_parity`: 3/11 failed — replay hash drift (`159be268…` current model vs stale `0a69921f…` golden), `run_parity.py gate` `gate_passed=1 gate_failed=2`, and `--write-corpus` regeneration crashing with `KeyError: 'coins'`.
- `tests.parity.test_p16_agent38_host`: 1/7 failed — `test_fam_binding_when_recovered_runtime_is_merged` (compiled C++ host output vs stale golden).

Root cause: `p06_search_rules_oracle.advance_challenge_rounds` now enforces the native-exact gate `0x144e1364f` (`(win+1) + N <= required_wins`), so the emitter's second `N=5` skip fails with `exceeds_required_wins` and does not return `coins`/`win_count` keys; and `fam_runtime_model.reroll_cost` now follows p87 D1 (`0x144df0c67..0x87` cache-hit path skips the stores), so `new_cached_max` stays `0` on epoch-match hits. The emitter and C++ host still assumed both calls always succeed.

Agent-29 had already fixed these exact `p16_agent38` regressions on the unrelated fix06 branch (`origin/agent-29/help-fix06` @ `cd072adf`). The 7 affected `p16_agent38` files on our base are byte-identical to `cd072adf`'s parent, so I ported **only those 7 files** onto `agent-36/help-fix12` (deliberately excluding a29's fix06 U11 oracle/vector changes), then independently re-derived and verified the semantics against the original shipping exe and refreshed corpus. Added a deterministic original-exe byte-anchor probe + 6 unit tests + evidence JSON.

Branch: `agent-36/help-fix12` (base `68e0ff0e`). No `src/` runtime code, r15/p20 traces or other fix12 pins were changed.

## Findings

- **Challenge-skip gate is real in the original exe** (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`):
  - `0x144e1363e` `movsxd rdx, dword ptr [rsi + 0xa8]` loads `required_wins`.
  - `0x144e13649` `movsxd rcx, r9d` (`win+1`) ; `0x144e1364c` `add rcx, rbp` (`+ N`) ; `0x144e1364f` `cmp rcx, rdx` ; `0x144e13652` `jg 0x144e136a7`.
  - `0x144e136a7` `xor al, al` then epilogue `ret` — returns false with **no store**; the first mutation (`coins -= cost`, store at `[rbx+0x238]`) starts only at `0x144e13654`.
  - Exact site bytes: `0x144e1363e` `486396a8000000`; `0x144e13649` `4963c94803cd483bca7f53`; `0x144e136a7` `32c0`; `0x144e13654` `418bc02bc7418d3c29898338020000`.
  - Consequence: `skip_5` (win 0→5, coins 1000→600) succeeds; `skip_5_second` at win 5 fails `exceeds_required_wins` (6+5 > 10) and leaves coins=600/win_count=5/touched_41a=1; only 2 `challenge_skip_5` score rows and `challenge_advances=1`.
- **Reroll cache is no-store on hit (p87 D1)**:
  - `0x144df0c67` `cmp [rdi+0x66c], edx` (cached_epoch vs current_epoch from `+0x37c`); `0x144df0c6d` `jne 0x144df0c79`; `0x144df0c6f` `mov eax, [rdi+0x670]` (cached_max); `0x144df0c75` `cmp ebx, eax`; `0x144df0c77` `jge 0x144df0c87` skips both stores at `0x144df0c79..0x144df0c86`; `0x144df0c87` `mov rcx, rdi; sub ebx, eax` computes delta from the retained `cached_max`.
  - Exact site bytes: `0x144df0c67` `39976c060000750a8b87700600003bd87d0e`; `0x144df0c79` `89976c0600008bc3899f70060000`; `0x144df0c87` `488bcf2bd8`.
  - Consequence: epoch-match hits keep `new_cached_max == cached_max` (`0`); only the epoch-mismatch `count=5` case stores `new_cached_max=5`.
- **Base failure reproduction (before change)**:
  - `python -m unittest tests.parity.test_p16_agent38_parity -v` → `Ran 11 tests ... FAILED (failures=3)`: `test_replays_execute_byte_identically_to_goldens` (`'159be26820b3d330…' != '0a69921fcd303de6…'`), `test_separate_manifest_gate_passes_with_documented_coverage_gaps` (rc 1, `gate_passed=1 gate_failed=2`), `test_write_corpus_regenerates_committed_files_byte_for_byte` (rc 1, `KeyError: 'coins'`).
  - `python -m unittest tests.parity.test_p16_agent38_host -v` → 1 failure: `test_fam_binding_when_recovered_runtime_is_merged` (compiled host output rejected against stale golden).
- **Dedup / credit:** the same emitter/host/golden fix already existed as part of agent-29's fix06 commit `cd072adf`; this branch ports the `p16_agent38` subset onto fix12 and adds independent original-exe anchors. It does not take ownership of a29's fix06 U11 `has_escape_special_soul`/oracle/vector changes.

## Changes

- Ported from `cd072adf` (exact files; no fix06 oracle/vector edits):
  - `tools/parity/p16_agent38_emit.py` — `build_search_flow` now loops over the two `N=5` skips, emits `reason` via `.get("reason", "")`, records post-call player state (`coins`/`win_count`/`touched_41a`), increments `challenge_advances` only on success, and emits `coin`/`challenge_win_count` score rows only when the advance succeeded. SHA-256 `d27041a22589efb8b22f2e550dd5a9aeeafd85c8e0d9becbfb603d1181bb86bd` (72,297 B).
  - `tools/parity/p16_agent38_host.cpp` — `advance_challenge_rounds` mirrors all native gates in order (`max_level_le_1`, `not_max_level`, `record_missing`, `disabled`, `cost_mismatch`, 32-bit `win+1` wrap, `nonpositive_rounds`, `negative_cost`, `insufficient_coins`, `required_wins_nonpositive`, `exceeds_required_wins`) with no mutation on failure; `emit_search_flow` emits post-call state and gated score rows. SHA-256 `2a4924a499a25e406df0279a12a574838b048a251a1b1e8f259505146e487f1d` (88,270 B).
  - `tools/parity/p16_agent38_goldens/p16_agent38_search_flow.jsonl` — 77→75 records, 10,755 B, sha256 `71312167b44dfd45a33416897b4fa473622d4196afb14cae76272be414a8f892`.
  - `tools/parity/p16_agent38_goldens/p16_agent38_fam_flow.jsonl` — 77 records, 11,299 B, sha256 `159be26820b3d3301327a5126c8cf5b13d9a56ec5c477739441714407986318d` (reroll `new_cached_max` 1→0 on two epoch-match rows).
  - `tools/parity/p16_agent38_manifest.json` — refreshed pins; manifest sha256 `15fc96119375f5d5e25481e8096702153a78d0ed97e0d711e4fe9e5ca2810d5d` (3,200 B). `scoring_flow` unchanged (169 records, 19,664 B, sha256 `2db2e45eeb224c1a56d0d40fcacfb6cd28d0d735d8ed1e1eec2df98d337c1652`).
  - `tests/parity/test_p16_agent38_parity.py` — EXPECTED pins updated; search edges now assert `[False, True, False]`, reasons `["cost_mismatch", "", "exceeds_required_wins"]`, win_counts `[0, 5, 5]`, coins `[1000, 600, 600]`, `challenge_advances == 1`; FAM edges add `new_cached_max` map `{match_count0:0, match_count1:0, match_count2:0, mismatch_count5:5}`; manifest sha updated.
  - `tests/parity/test_p16_agent38_host.py` — compared record pairs 76→74 for the 75-record search trace.
- Added (new, unique to this helper slice):
  - `tools/parity/fix12_agent36_p16_corpus_anchors.py` — deterministic stdlib PE parser + 7 raw-byte VA anchors (listed above), recovered-model checks (challenge skip gate, reroll cache no-store), refreshed corpus pin/row checks, `--skip-exe` mode, `--out` JSON. SHA-256 `02022228369c11418023ccdf676bf5730d96b2c114c02b15523b41d1eab7c499` (16,462 B).
  - `tests/parity/test_fix12_agent36_p16_corpus_anchors.py` — 6 tests: synthetic PE section mapping/bounds, anchor table sanity, recovered-model anchor semantics, committed corpus pins, CLI `--skip-exe` mode, real-exe anchors (skips cleanly when cache absent). SHA-256 `7b5ef577a32c3b0fe4d80ab123dcc9aaf8983de917e26195477501b4757e74a4` (5,094 B).
  - `reports/evidence/fix12/agent36/p16_corpus_anchors.json` — CLI output with exe sha256, all 7 anchors, model + corpus checks (`status: pass`), 5,172 B, sha256 `0cd31ee8a409fa68a145f682ddc53451a02f1398b98d38172527bd242e1efb6d`.
  - `reports/evidence/fix12/agent36/verification_summary.json` and `reports/evidence/fix12/agent36/parity_full_suite_a36.txt`.

## Verification

- `python -m unittest tests.parity.test_p16_agent38_parity -v` → `Ran 11 tests in 1.010s`, `OK` (was 3 failures).
- `python -m unittest tests.parity.test_p16_agent38_host -v` → `Ran 7 tests in 50.334s`, `OK` (was 1 failure; compiles the real C++ host against `scoring_recovered.cpp`, `fam_skill_runtime.cpp`, `search_collection.cpp`, `json.cpp` and diffs host output against the refreshed goldens with 0 mismatches).
- `python tools/parity/run_parity.py gate --manifest tools/parity/p16_agent38_manifest.json --allow-coverage-gaps` → `PARITY GATE PASS`, `entries: total=3 gate_passed=3 gate_failed=0`, `sources={'original': 0, 'synthetic': 3}`, `coverage_gaps=['boot','title','menu','save','load','settings']`; `[PASS] p16_agent38.fam_flow records=77 compared=76 mismatches=0`; `[PASS] p16_agent38.scoring_flow records=169 compared=168 mismatches=0`; `[PASS] p16_agent38.search_flow records=75 compared=74 mismatches=0`. Strict gate (no `--allow-coverage-gaps`) still exits 1 by design (synthetic-only corpus, test asserts this).
- `python -m unittest discover -s tests/parity -p "test_*.py"` → `Ran 335 tests in 91.763s`, `OK (skipped=4)` (includes the 6 new anchor tests; log `reports/evidence/fix12/agent36/parity_full_suite_a36.txt`; same check as `tools/ci/validate_repo.py` `check_parity_harness_tests`).
- `python tools/parity/fix12_agent36_p16_corpus_anchors.py --out reports/evidence/fix12/agent36/p16_corpus_anchors.json` (run on the fetched cache) → exit 0, `status: pass`, exe `151393064` B sha256 `9c657b78…`, sections `.text/.rdata/.data/.pdata/.msvcjmc/_RDATA/.rsrc/.reloc`, 7/7 anchors `match=true`, `model_checks.pass=true`, `corpus_checks.pass=true`.
- `python -m unittest tests.parity.test_fix12_agent36_p16_corpus_anchors -v` → `Ran 6 tests in 0.178s`, `OK` (real-exe test executed, not skipped).
- Emitter regeneration check (inside the corpus test): `test_write_corpus_regenerates_committed_files_byte_for_byte` passed — temp minimal repo `--write-corpus` reproduces all 7 committed files byte-for-byte and the manifest sha256 `15fc9611…`.
- Manual emitter probe: `python tools/parity/p16_agent38_emit.py --replay tools/parity/p16_agent38_goldens/replays/p16_agent38_search_flow.replay.json --repo . --out <tmp>` → sha256 `71312167…`, 10,755 B, 75 records, `skip_5_second` = `{ok:false, reason:"exceeds_required_wins", coins:600, win_count:5, touched_41a:1}`, `challenge_advances:1`.
- `python tools/ci/validate_repo.py --quick --json-out <tmp>/validate_quick_a36.json` → `Summary: 28 passed, 7 failed, 10 skipped (45 checks, 380.8s)`, `RESULT: FAIL`. The parity/markdown/static checks relevant to this slice all pass: `py-compile` PASS (465 Python files), `markdown-reports` PASS (192 task + 134 helper reports), `parity-trace-unittest` PASS (19 tests OK, 1 skipped), `parity-harness-tests` PASS (**335 tests OK, 4 skipped** — includes the 6 new anchor tests), `parity-gate` PASS (9 entries, 6 gate_passed, 0 gate_failed). The 7 failing checks are pre-existing and do not touch this branch's files: `json-files` + `asset-pipeline-gate` + `asset-pipeline-unittest` fail on two untouched BOM JSON files (`analysis/parity/p89_live_capture_a34/run_config.json`, `analysis/release_gate/p95_owner/bootslice_positive.json`); `repo-hygiene-tests`/`repo-hygiene-audit` fail on untouched `board/tasks.json` entries and pre-existing `agent-kit/` iOS-reference violations; `ui-recovery-validate` fails on untouched `tests/ui/goldens/screen_trees.json` determinism hash; `placeholder-gate` fails on stale `analysis/placeholder_scan.json` matches in untouched `src/` files. A line-ending violation (`parity_full_suite_a36.txt` CRLF) was found by the audit and fixed to LF; re-running `audit_repo.py --skip-history` shows **0 violations on this slice's paths**.

## Handoff / Next steps

- **Owner a31 / integrator a2 (combined superset) / a52 / a32:** merge or cherry-pick the 7 `p16_agent38` files from this branch (or ensure a29's `cd072adf` p16 subset is already in the combined tree). Expected pins: manifest sha256 `15fc96119375f5d5e25481e8096702153a78d0ed97e0d711e4fe9e5ca2810d5d`; search_flow 75 records / 10,755 B / `71312167b44dfd45a33416897b4fa473622d4196afb14cae76272be414a8f892`; scoring_flow 169 / 19,664 B / `2db2e45eeb224c1a56d0d40fcacfb6cd28d0d735d8ed1e1eec2df98d337c1652`; fam_flow 77 / 11,299 B / `159be26820b3d3301327a5126c8cf5b13d9a56ec5c477739441714407986318d`. If the combined tree regenerates the corpus differently, run `python tools/parity/fix12_agent36_p16_corpus_anchors.py --skip-exe` to see which pin/row drifted.
- **Do not** merge a29's full `cd072adf` into fix12 just for this: it also carries fix06 U11 `p06_search_rules_oracle.has_escape_special_soul` and vector/search changes outside fix12 scope. Only the 7 `p16_agent38` files were taken here.
- No changes to F1–F8 slices, `src/` C++ runtime, r15/p20 traces/goldens, or other fix12 pins; merging this branch should not require re-pinning r15/p20.
- **BLOCKED / not claimed:** the `p16_agent38` corpus is explicitly **synthetic** (model-derived, `source: "synthetic"`), not an original runtime capture; live original runtime capture and PS4 console execution remain BLOCKED on this host and are not claimed by this slice. The documented coverage gaps (`boot`, `title`, `menu`, `save`, `load`, `settings`) remain by design.
- Progress note: `.agent/progress/fix12-agent-36.md`.

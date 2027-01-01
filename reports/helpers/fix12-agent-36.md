# fix12 — helper agent-36: p16_agent38 synthetic parity corpus drift on the fix12 candidate tree

## Summary

**Round 2 (unified p16_agent38 slice + independent verification).** Agent-24's round-2 branch (`origin/agent-24/help-fix12` @ `d228ccf6`) unified the two competing p16 fixes by adopting this branch's a36/a29 corpus (`required_wins=10`, 75-record `search_flow`, failure-path exercised) and fixing five host `advance_challenge_rounds` fidelity divergences against the p06 oracle / original `0x144e13590` (empty-present vs absent `skip_options`, `nullptr` `no_data` ordering, raw cost compare then `negative_cost` at `0x144e13637`), adding a 26-case gate-table test. I independently verified `d228ccf6` (29 tests OK with my anchor suite copied in, gate PASS 3/3, anchors pass), then brought its host fixes and gate test onto `agent-36/help-fix12` on top of my anchors: 22 core p16 tests OK, host 7/7 OK, full `tests/parity` 340 OK (4 skipped), anchor tool `status: pass` 7/7. I also checked the owner's early integration head `origin/agent-20/fix12` @ `c73d1677`: it does **not** yet contain the p16 fix (`test_p16_agent38_parity` 11 tests, 3 failures, `KeyError: 'coins'`, old manifest pins `0a69921f...`/`4e11974a...`), so the p16 slice must be merged there. Added a pin note to stale p86 report pins. Round 1 details are below.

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

### Round 2 findings

- **Full original-exe disassembly of `0x144e13590..0x144e136bd` (49 instructions, Capstone 5.0.7, `reports/evidence/fix12/agent36/r2/exe_0x144e13590_capstone.txt`) settles the host-fidelity questions:**
  - `0x144e13608..0x144e13614` calls `GetSkipCost` (`0x144e0a690`) and compares the raw result with `cost_arg` (`cmp eax, edi; jne 0x144e136a7`); there is no separate `lookup < 0` gate. `negative_cost` is the later `test edi, edi; js 0x144e136a7` at `0x144e13635..0x144e13637`. Agent-24's unified gate (`lookup != cost_arg`, then `cost_arg < 0`) is therefore closer to native than the a29/a36-r1 early `cost < 0` check (which differed only on the degenerate missing-option + `cost_arg=-1` reason).
  - Present-but-empty `skip_options`: native `GetSkipCost` walks the record array (`+0x40/+0x48`, returns `-1` at `0x144e0a6cd`), so the p06 default table `{5:400,10:800}` applies only when the key is absent. Agent-24's `ChallengeRecord::has_skip_options` fixes the r1 host wrongly accepting an empty-present map.
  - Gate order and final check match both hosts and the p06 oracle: `nullptr` data -> `no_data`; `max_level <= 1`; `level == max_level`; record lookup; `enabled`; raw cost compare; `inc r9d/cmp r9d,1/jl` (32-bit `win+1 >= 1`); `test ebp,ebp; jle` (`N > 0`); `test edi,edi; js` (`cost_arg >= 0`); `cmp r8d,edi; jl` (coins); `test edx,edx; jle` (`required_wins > 0`); `movsxd rcx,r9d; add rcx,rbp; cmp rcx,rdx; jg` (`(int64)(win+1) + N <= required_wins`). No mutation happens before `0x144e13654`; success zeroes `+0x1dc`/`+0x1e0` and calls `0x144e0d290` to mark `+0x41a`, matching the oracle's `cleared_1dc/cleared_1e0/touched_41a`.
  - So the a24-vs-a36 p16 conflict was never a contradiction in the recovered gate formula; both implemented `(win+1)+N <= required_wins`. Only the fixture `required_wins` differed (10 exercises the `exceeds_required_wins` rejection and leaves 75 records; 20 admits both `skip_5` calls and keeps 77 records). a24-r2 adopted the 10-based corpus plus gate-table coverage.
- **Independent verification of `origin/agent-24/help-fix12` @ `d228ccf6`** (fresh detached worktree with this branch's anchor tool/test copied read-only): 29 tests OK (11 parity + 5 gates + 6 anchors + 7 host compile), `run_parity.py gate --allow-coverage-gaps` -> `PARITY GATE PASS` manifest `15fc9611...` 3/3 entries, 0 mismatches; anchors tool `status: pass` 7/7.
- **Owner early head `origin/agent-20/fix12` @ `c73d1677`**: p16 still unfixed - `tests.parity.test_p16_agent38_parity` -> 11 tests, 3 failures (`KeyError: 'coins'` in `build_search_flow`; manifest pins still `0a69921f...` / `4e11974a...`). `tests.gameplay.test_p16_agent52_generated_data_literals` -> 20 tests OK with 7 `src/gameplay/*_data.inc` on both my branch and `c73d1677`, so par03's 3-failure note was from older candidate `a520f1f1` and is already resolved.
- **Stale p86 pins (par03 handoff item):** `reports/tasks/p86.md` numbers are the `agent-5/p86` snapshot; added a 5-line note after the title stating the par03 flag and pointing to `reports/tasks/fix12.md` for current candidate pins, without rewriting historical snapshot values. `p20_agent47_scoring_flow_audit.py`'s `--session-trace-hash` example list (`f142f4eacaa64e57`) is informational, not a pin, and was left unchanged.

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

### Round 2 changes (on top of `25eabc44`)

- `tools/parity/p16_agent38_host.cpp` - replaced with the unified version from `origin/agent-24/help-fix12` @ `d228ccf6` (89,224 B, sha256 `98a09af40a4cd7238dd4faf1751554c2e9002f5b140e2cbe3a8d2833da20b599`): adds `ChallengeRecord::has_skip_options`, `advance_challenge_rounds(const ChallengeData*)` `no_data` gate, raw `lookup != cost_arg` compare + later `negative_cost`, keeps the a36 fixture `required_wins=10` and 75-record search golden.
- `tests/parity/test_p16_agent38_gates.py` - new from `d228ccf6` (13,697 B, sha256 `555dfda19c22815948d9ad5312418d50467ef3db726276d52b4392d215c41bc3`): 5 unittest methods (26 gate cases compiled against the real host TU + recovered runtimes and compared to the p06 oracle; empty-present vs absent options, negative-cost ordering, i32 wrap, exact boundary, no-mutation-on-reject).
- `reports/tasks/p86.md` - 5-line pin note added after the title; no historical numbers changed.
- `reports/evidence/fix12/agent36/r2/` - `r2_summary.json`, `p16_anchors_a36_branch_r2.json`, `a36_anchors_on_a24_d228ccf6.json`, `exe_0x144e13590_capstone.txt`, logs (`a36_p16_core_r2.txt`, `a36_host_r2.txt`, `a36_parity_full_r2.txt`, `a24_d228ccf6_tests_r2.txt`, `a24_d228ccf6_gate_r2.txt`, `owner_c73d1677_p16_parity_fail.txt`).
- Unchanged from Round 1: `p16_agent38_emit.py`, goldens, manifest, parity/host test expectations, anchor tool/test.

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

### Round 2 verification

- On `agent-36/help-fix12` (working tree after applying a24's host fix + gate test):
  - `python -m unittest tests.parity.test_p16_agent38_parity tests.parity.test_p16_agent38_gates tests.parity.test_fix12_agent36_p16_corpus_anchors -v` -> `Ran 22 tests in 8.944s`, `OK` (11 parity + 5 gates + 6 anchors).
  - `python -m unittest tests.parity.test_p16_agent38_host -v` -> `Ran 7 tests in 45.589s`, `OK`.
  - `python -m unittest discover -s tests/parity -p "test_*.py"` -> `Ran 340 tests in 100.649s`, `OK (skipped=4)`.
  - `python tools/parity/fix12_agent36_p16_corpus_anchors.py --out reports/evidence/fix12/agent36/r2/p16_anchors_a36_branch_r2.json` -> `status: pass`, 7/7 original-exe anchors, model + corpus checks pass.
- Independent verification of `origin/agent-24/help-fix12` @ `d228ccf6` in a fresh detached worktree (`C:\Users\RDP\AppData\Local\Temp\opencode\wt_a36_verify_a24`) with this branch's anchor tool/test copied in read-only:
  - `python -m unittest tests.parity.test_p16_agent38_parity tests.parity.test_p16_agent38_gates tests.parity.test_fix12_agent36_p16_corpus_anchors tests.parity.test_p16_agent38_host -v` -> `Ran 29 tests in 54.301s`, `OK`.
  - `python tools/parity/run_parity.py gate --manifest tools/parity/p16_agent38_manifest.json --allow-coverage-gaps` -> `PARITY GATE PASS`, manifest sha256 `15fc9611...`, 3/3 entries, `mismatches=0`; `[PASS] p16_agent38.search_flow records=75 compared=74`, `fam_flow records=77 compared=76`, `scoring_flow records=169 compared=168`.
  - anchor tool -> `status: pass` (JSON `a36_anchors_on_a24_d228ccf6.json`).
- Owner early integration head `origin/agent-20/fix12` @ `c73d1677` in detached worktree `wt_a36_verify_c73d`:
  - `python -m unittest tests.parity.test_p16_agent38_parity` -> `Ran 11 tests in 0.510s`, `FAILED (failures=3)` (`KeyError: 'coins'` in `build_search_flow`; manifest pins still `0a69921f...`/`4e11974a...`).
  - `python -m unittest tests.gameplay.test_p16_agent52_generated_data_literals` -> `Ran 20 tests in 0.135s`, `OK` (7 `src/gameplay/*_data.inc`).

## Handoff / Next steps

- **Owner a31 / integrator a2 (combined superset) / a52 / a32:** merge or cherry-pick the 7 `p16_agent38` files from this branch (or ensure a29's `cd072adf` p16 subset is already in the combined tree). Expected pins: manifest sha256 `15fc96119375f5d5e25481e8096702153a78d0ed97e0d711e4fe9e5ca2810d5d`; search_flow 75 records / 10,755 B / `71312167b44dfd45a33416897b4fa473622d4196afb14cae76272be414a8f892`; scoring_flow 169 / 19,664 B / `2db2e45eeb224c1a56d0d40fcacfb6cd28d0d735d8ed1e1eec2df98d337c1652`; fam_flow 77 / 11,299 B / `159be26820b3d3301327a5126c8cf5b13d9a56ec5c477739441714407986318d`. If the combined tree regenerates the corpus differently, run `python tools/parity/fix12_agent36_p16_corpus_anchors.py --skip-exe` to see which pin/row drifted.
- **Do not** merge a29's full `cd072adf` into fix12 just for this: it also carries fix06 U11 `p06_search_rules_oracle.has_escape_special_soul` and vector/search changes outside fix12 scope. Only the 7 `p16_agent38` files were taken here.
- No changes to F1–F8 slices, `src/` C++ runtime, r15/p20 traces/goldens, or other fix12 pins; merging this branch should not require re-pinning r15/p20.
- **BLOCKED / not claimed:** the `p16_agent38` corpus is explicitly **synthetic** (model-derived, `source: "synthetic"`), not an original runtime capture; live original runtime capture and PS4 console execution remain BLOCKED on this host and are not claimed by this slice. The documented coverage gaps (`boot`, `title`, `menu`, `save`, `load`, `settings`) remain by design.
- Progress note: `.agent/progress/fix12-agent-36.md`.

### Round 2 handoff

- **Owner agent-20 / integrators (agent-14 / agent-2):** `agent-20/fix12` @ `c73d1677` still lacks the p16 slice. Merge the canonical p16 files from either (a) this branch's updated commit (Round 1 7 files + a24 host fidelity fixes + `test_p16_agent38_gates.py` + anchors tool/test) or (b) `origin/agent-24/help-fix12` @ `d228ccf6`'s p16 files (same 7 corpus files + unified host + gates test). Expected pins remain manifest sha256 `15fc96119375f5d5e25481e8096702153a78d0ed97e0d711e4fe9e5ca2810d5d`; search 75 records / 10,755 B / `71312167b44dfd45a33416897b4fa473622d4196afb14cae76272be414a8f892`; fam 77 / 11,299 B / `159be26820b3d3301327a5126c8cf5b13d9a56ec5c477739441714407986318d`; scoring 169 / 19,664 B / `2db2e45eeb224c1a56d0d40fcacfb6cd28d0d735d8ed1e1eec2df98d337c1652`. Do **not** take a24's round-1 `a9d1d9c7` (`required_wins=20`, 77-record) variant; it is superseded.
- Keep `tests/parity/test_p16_agent38_gates.py` (5 tests) - it locks the original `0x144e13590` gate ordering including empty-present `skip_options` rejection and negative-cost ordering. The anchors tool/test add 6 tests and skip the exe anchor cleanly when the cache is absent.
- `reports/tasks/p86.md` now carries a pin note pointing to `reports/tasks/fix12.md`; the final fix12 report should include the final candidate r15/p20 pin block so that reference resolves.
- Still BLOCKED/PENDING as in Round 1: the p16 corpus is synthetic, live-original runtime capture is BLOCKED, and PS4 console execution was not run.

---

## Round 3 — independent re-verification of owner final tree `af2ddd78` + helper fixes

### R3 Summary

Independently re-verified the owner final integration tree `origin/agent-20/fix12` @
`af2ddd78` (`5cb71c28` + owner report only: `git diff --stat 5cb71c28 af2ddd78` is
`reports/tasks/fix12.md +218`), in a fresh worktree
`C:\dgps4-a36\work\fix12-final-a36` with the original shipping exe restored
(`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`). Every item in the owner's verification table reproduced
PASS except for three findings; two are fixed on `agent-36/help-fix12` on top of
`af2ddd78`, and all shared pins/traces stay byte-identical:

1. **Parity `unittest` count differs from the owner's host** (no product failure):
   owner `reports/tasks/fix12.md` records `407 tests OK (skipped=4)`; on this host
   `python -m unittest discover -s tests/parity -p "test_*.py"` gives
   `Ran 423 tests in 190.999s`, `OK (skipped=2)` (optional host deps present, so
   fewer skips). 0 failures in both.
2. **`tools/gameplay/fix12a_agent28_abort_callback_audit.py` is stale on `af2ddd78`**:
   runs 44/45, rc=1, single FAIL `gameover_callbacks_shared_completion` (tool still
   expected the pre-fix12b 5-arg GameOver `run_script`; merged fix12b call is 6 args
   `(true, on_done, ..., on_done, on_done)`). Fixed the audit tool on the helper
   branch -> 45/45, rc=0. Original Kismet agrees with the 6-arg routing: GameOver
   `OnCompleted` bind/add @256/@279, `OnAborted` @320/@343, `OnFailed` @384/@407 all
   enter the shared completion block @508 (`OnFailed` function entry @489,
   `OnCompleted` @712, `OnAborted` @688). Source: committed
   `reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json`
   sha256 `b6fbd56c3db9b3a9004ad55144d5b852f48427fb52652720d73775e2b282fdae`;
   extracted statements in `reports/evidence/fix12/agent36/r3/gameover_kismet_statements.txt`.
3. **Real original-vs-port mismatch found and FIXED on the helper branch: `IsFamOverkill`
   player-busted gate (`playerStatus.byte_0x120`, IsBusted)** — details in R3 Findings.
4. **Pin-refresh coverage gap closed**: the owner's `fix12_pin_consistency_audit.py`
   registry did not include the agent-9 saved-progress bridge test/audit pins (and one
   a19 result-audit test pin). Registered 12 patterns; pins checked 40 -> **63**,
   0 stale/missing, 3/3 artifacts OK, `--refresh` still idempotent (zero tracked
   changes). r15/p20/reference-flow trace pins were unchanged by the source fix.

### R3 Findings

- **`IsFamOverkill` byte `+0x120` gate (original exe, independent capstone/objdump check):**
  - `IsFamOverkill` `0x144df26b0` compares the live player status byte at
    `[rdx+0x120]` with zero (`cmpb $0x0,0x120(%rdx)` at `0x144df273c`; non-zero ->
    false) before checking Fam excess >= `Rule.OverkillAlcoholMargin` (`+0xec`, CDO 10).
    Evidence: `reports/evidence/fix12/agent36/r3/exe_isfamoverkill_0x144df26b0.asm`.
  - `CalcVictoryCoinReward` `0x144ded2b0` calls it (`0x144df26b0` at `0x144ded350`;
    `exe_calcvictorycoin_0x144ded2b0.asm`) and only adds
    `OverkillCoinPerAlcohol (+0xf0, CDO 5) * excess` when it is true.
  - **Port before fix (on `af2ddd78`):** `evaluate_overkill` / `evaluate_victory_coin_reward`
    hardcoded `status.byte_0x120 = 0` and `VictoryCoinInput` had no `player_busted`
    field; the session only computed `player_busted` *after* evaluating overkill (in the
    later `busted_select` block) and never passed it to the overkill predicate or coin
    reward. Under BustBoth (player 17/14, Fam 17/6, excess 11 >= margin 10) the port
    still reported `overkill=true` and would have paid the +5*11 bonus.
  - **Fix (helper branch):** `VictoryCoinInput::player_busted=false`,
    `evaluate_overkill(..., bool player_busted=false)`,
    `apply_fam_overkill(..., bool player_busted=false)`,
    `RuntimeGameplayService::apply_battle_overkill(..., bool player_busted=false)`;
    `MainGameSession` computes `player_busted`/`fam_busted` before overkill evaluation,
    sets `ctx.last_player_busted`/`last_fam_busted`, passes `player_busted` into
    `evaluate_overkill`, the `on_overkill_evaluated` story-runner bridge, the
    `evaluate_session_victory_coin` input, and `RuntimeEngine`'s
    `apply_battle_overkill`. `scoring.cpp` maps `player_busted` to `byte_0x120`.
  - **Tests added:** `tests/gameplay/test_scoring.cpp` (`evaluate_overkill(24,14,hooks,true)`:
    excess 10, `overkill=false`, resolved); `tests/gameplay/test_p16_agent47_scoring_facade.cpp`
    (busted `VictoryCoinInput`: 84 coins, no +5*12); `tests/event_runtime/test_event_conditions.cpp`
    (`apply_fam_overkill(state,60,50,hooks,true)` false and `BCS_ChobiCondition_FamOverkill`
    false); `tests/gameplay/test_main_game_session_results.cpp` (BustBoth:
    `overkill_excess==0`, overkill trace `player=17/14 fam=17/6 excess=11 margin=10 overkill=false alcohol_score=34`,
    victory_coin `base=68 coins=68 resolved=true`).
  - **Trace/pin impact: none.** Fresh r15 full-round trace is byte-identical to the
    owner's pinned trace (599/598 entries, 153 ticks, hash `84d8b725fc947348`, 37,580 B,
    sha256 `4417b1ab...`); fresh `dg_playthrough` (2 runs) equals committed golden sha256
    `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`;
    reference flow trace `e11f4bbe...` and evidence sha `00012d1f...` still match.
- **a28 stale audit check (tool fix):** `fix12a_agent28_abort_callback_audit.py` now
  accepts the 6-arg GameOver call (`argc=6`, `complete=aborted=failed=on_done`) and
  describes it as `complete/abort/failed=shared @508 completion block`; before
  (`a28_audit_before.txt`) 44/45 rc=1 `gameover_callbacks_shared_completion`; after
  (`a28_audit_after.txt/.json`) 45/45 rc=0, no FAIL. This is a tool-only fix; no
  runtime code changed for it.
- **Pin coverage (independent scan `pin_coverage_scan.py`):** before helper change the
  registry had 36 PINS rules / 9 files and missed 33 of 53 token occurrences
  (docs 18, `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp` 7 incl. six
  `84d8b725fc947348` literals and entries 598 / script counters 56 & 974,
  `tools/parity/fix12_agent9_save_load_f2_f7_audit.py` 7 incl. FRESH/ALT/PLAYTHROUGH
  hashes and records 770/body 768, `tests/parity/test_fix12a_agent19_result_command_audit.py` 1).
  After registering 12 rules in `fix12_pin_consistency_audit.py`: 48 PINS / 12 files,
  **63 checked, 0 stale/missing**, 3/3 artifacts OK; the 18 remaining uncovered tokens
  are all prose in `docs/gameplay/session_controller.md` / `docs/parity_playthrough.md`,
  which the tool docstring explicitly excludes. `--refresh` is idempotent
  (`before == after` diff sha256 `76c205bf780d38f7978f1dde7928188f0520d30cd3225c63ef52b8856c15f3ac`).
  Legacy advisory is 10 historical pin literals in docs/tests/tool self-checks (unchanged
  by the fix; the earlier 186 was only because untracked `evidence_a36/` lived inside
  the repo tree — it was moved out before the final audit).
- **Owner table items independently reproduced on `af2ddd78` (before helper edits):**
  fresh CMake/Ninja Release build rc=0 (673 targets, log in work dir), `ctest --test-dir build`
  **205/205** rc=0, session `test_main_game_session_scenario` **69/69**, pin audit 40/40
  PASS 0 stale + 3/3 artifacts and refresh idempotent, `p20_validate` PASS, p20
  check-golden PASS, p20 determinism runs=3 identical, p20 agent-47 audit 79/79 PASS,
  fresh `dg_playthrough` x2 rc=0 sha `a079ce1b...` = golden, reference flow 818 records /
  63 oracle checks / evidence sha `00012d1f...` = committed, a9 26/26, a6 93/93,
  a53 36/36, a19 7 checks 0 mismatches, a56 restart audit PASS, a52 42/42, f5 154/154,
  p16 anchors pass, `p07_validate --exe` OVERALL PASS (data 5/5, vectors 476/476,
  constants 111/111, exe fingerprints 88/88 + data checks 14/14), par03 independent
  216/216 PASS, par03 boundary 171/171 checks 178 defect probes 7/7 open=0, a57 overkill
  exe 8/8 (incl. `is_fam_overkill_player_status_byte_0x120_must_be_zero`), a57 branch
  17/17, a57 event-id rc=0, parity unittest 423 OK skipped=2.
- **After the player_busted fix:** rebuild rc=0 (76 targets), `ctest` **205/205** rc=0,
  scoring_ui 11/11, a47 8/8, event_runtime 98 tests 0 failed, session 69/69; direct
  bridge exes `dg_fix12_agent51_overkill_bridge_tests` PASS,
  `dg_fix12_agent9_saved_progress_bridge_tests` all passed,
  `dg_fix12_agent20_r23_bridge_tests` 3/3, `dg_fix12_agent12_board_state_tests` 6/6;
  all audits above re-run green on the fixed build.
- **BLOCKED residuals unchanged (console/runtime-PENDING, not claimed):**
  `B_RUNTIME_CAPTURE` (live original runtime capture), `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`,
  PS4 hardware 0/12 (no console run), `B_SHOW_GROWTH_LEFT`
  (`growth_is_level_up_only`/ShowGrowthScreen), `WB_Ending_Kari` Delay(5.0)/WaitNext 0.1s,
  `Ending_02` `CS_EVENT_100_00` optional open, `HideEnding`/`SetBGMVolume` durations.

### R3 Changes

Base `af2ddd78`; commit on `agent-36/help-fix12`:

- `src/gameplay/scoring.h`, `src/gameplay/scoring.cpp` — `VictoryCoinInput::player_busted`,
  `evaluate_overkill(..., player_busted)`, `byte_0x120` mapped from the flag.
- `src/gameplay/main_game_session.h`, `src/gameplay/main_game_session.cpp` — compute
  `player_busted`/`fam_busted` before overkill; set `ctx.last_player_busted`/`last_fam_busted`;
  pass through overkill, story-runner bridge, victory-coin input.
- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp` /
  `src/event_runtime/src/condition_providers.cpp`,
  `src/event_runtime/include/dg/event_runtime/event_router.hpp` /
  `src/event_runtime/src/event_router.cpp`, `src/ps4_app/runtime_engine.cpp` — pass
  `player_busted` through `apply_fam_overkill` / `apply_battle_overkill`.
- Tests: `tests/gameplay/test_scoring.cpp`, `tests/gameplay/test_p16_agent47_scoring_facade.cpp`,
  `tests/gameplay/test_main_game_session_results.cpp`,
  `tests/event_runtime/test_event_conditions.cpp`.
- `tools/gameplay/fix12a_agent28_abort_callback_audit.py` — 6-arg GameOver callback check
  + docstring/description.
- `tools/parity/fix12_pin_consistency_audit.py` — 12 new pin patterns for a9 bridge
  test / a9 audit tool / a19 result-audit test (40 -> 63 pins checked).
- Evidence: `reports/evidence/fix12/agent36/r3/` (48 files, 221,036 B) — `r3_summary.json`
  (all results + changed-file sha256s + evidence file hashes), `helper_code_changes.diff`
  (full diff), ctest/session/unittest/direct-exe logs, pin audit json/txt + refresh
  status + coverage scans, fresh p20/ref-flow/playthrough logs, all re-run audit logs,
  original-exe capstone/objdump extracts (`exe_isfamoverkill_0x144df26b0.asm`,
  `exe_calcvictorycoin_0x144ded2b0.asm`), `gameover_kismet_statements.txt`,
  a28 before/after logs.

No changes to `reports/tasks/fix12.md` (owner/other-agent report left untouched) or to
any trace/golden artifact.

### R3 Verification

Commands (all in `C:\dgps4-a36\work\fix12-final-a36`, build dir `build`, MinGW g++ 14.2 /
Ninja Release; all evidence copied under `reports/evidence/fix12/agent36/r3/`):

- `cmake --build build -j4` -> rc=0 (post-fix 76 targets).
- `ctest --test-dir build` -> `100% tests passed, 0 tests failed out of 205` (`ctest_player_busted.txt`).
- `build\bin\test_main_game_session_scenario.exe` -> `69/69 tests passed, 0 failed checks`
  (`session_tests_player_busted.txt`).
- `build\bin\test_scoring_ui...` / `test_p16_agent47_scoring_facade...` / `test_event_conditions...`
  -> 11/11, 8/8, 98 tests 0 failed (`scoring_ui_player_busted.txt`, `a47_player_busted.txt`,
  `event_runtime_player_busted.txt`).
- `python -m unittest discover -s tests/parity -p "test_*.py"` -> `Ran 423 tests in 190.999s`,
  `OK (skipped=2)` (`unittest_parity_fix.txt`).
- `dg_playthrough` x2 -> both `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b...`
  (`pt_fix1.log`, `pt_fix2.log`); `p20_agent31_acceptance.py` validate PASS (`p20_validate_fix.txt`);
  `p20_trace_tool.py check-golden` PASS (`p20_check_golden_fix.txt`); determinism runs=3
  `identical=true` (`p20_determinism_fix.txt`); `p20_agent47_scoring_flow_audit.py`
  79/79 PASS (`p20_a47_fix.txt/.json`).
- reference flow `p20_agent21` scenario x2 -> `records=818 bytes=146463 sha256=e11f4bbe...`
  `deterministic=true checks=63 passed`, evidence sha `00012d1f...` equals committed
  `analysis/parity/p20_agent21_reference_flow_evidence.json` (`ref_flow_fix.txt`).
- `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir build --json-out ...`
  -> `verdict=PASS ... pins: 63 checked, 0 stale/missing`, 3/3 artifacts OK
  (`pin_audit_fix.txt/.json`); with `--refresh` -> rc=0, `git diff` sha256 before == after
  (`pin_audit_refresh_fix.txt`, `refresh_idempotent.txt`).
- `python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...` -> rc=0,
  45/45 PASS, no FAIL (`a28_audit_after.txt/.json`); pre-fix on `af2ddd78`:
  44/45 rc=1 (`a28_audit_before.txt`).
- Original-exe / parity audits re-run post-fix: `p07_validate.py --exe` rc=0 OVERALL PASS
  (`p07_validate_exe_fix.txt`); `par03_independent_exe_audit.py` 216/216 PASS
  (`par03_independent_fix.txt`); `par03_boundary_audit.py --harness build\bin\dg_p16_agent5_scoring_conformance.exe`
  rc=0 boundary 171/171, checks 178, probes 7/7 open=0 (`par03_boundary_fix.txt`);
  a57 overkill exe 8/8 (`a57_overkill_exe_fix.txt`), branch 17/17
  (`a57_overkill_branch_fix.txt`), event-id rc=0 (`a57_event_id_fix.txt`);
  a9 26/26 (`a9_audit_fix.txt`), a6 93/93 (`a6_audit_fix.txt`), a53 36/36
  (`a53_audit_fix.txt`), a19 7 checks 0 mismatches trace hash `84d8b725fc947348`
  (`a19_audit_fix.txt`), a56 rc=0 (`a56_restart_audit_fix.txt`), a52 42/42
  (`a52_audit_fix.txt`), f5 154/154 PASS (`f5_audit_fix.txt`), anchors pass
  (`anchors_fix.txt`).

### R3 Handoff / Next steps

- **Owner agent-20 / integrators (a14 / a2):** `agent-36/help-fix12` is delivered on top
  of `af2ddd78` with the four changes above. Merge/cherry-pick it into `agent-20/fix12`
  (or take the individual fixes: `player_busted` gate + 4 tests, a28 tool check, 12 pin
  rules). After merge re-run `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir <build>`
  (expect `63 checked, 0 stale/missing`) and `ctest` (205/205); no r15/p20/reference-flow
  trace or golden regeneration is needed (pins unchanged, verified byte-identical).
- **Owner agent-20:** the owner report's `### Independent helper re-verification` section
  still says `_Pending helper response on final tree 5cb71c28_`; this Round 3 section +
  `reports/evidence/fix12/agent36/r3/r3_summary.json` is the response. I did not edit
  `reports/tasks/fix12.md` (other-agent report); please append/link these results before
  requesting `done fix12`.
- **Do not** treat the a28 tool fix as runtime evidence; it only aligns the audit with the
  merged 6-arg `run_script` signature and the original Kismet shared `@508` completion.
- **Residual mismatches / blockers:** none new beyond the unchanged BLOCKED list in R3
  Findings (live original runtime capture, BP bytecode cross-checks, retry option bytes,
  PS4 hardware 0/12, growth-screen flag, `WB_Ending_Kari`/`Ending_02` timings,
  HideEnding/SetBGMVolume durations). Console execution is still NOT claimed.
- Progress note: `.agent/progress/fix12-agent-36.md`.

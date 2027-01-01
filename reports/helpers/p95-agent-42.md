# p95 helper agent-42 — slice-integration regression verification on candidate `a900566a`

## Summary

**Verdict: BLOCKED — candidate `origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b`
(2026-12-30 19:30:02 UTC) is not slice-complete and is not release-ready.**

Independently audited the latest p95 owner candidate (origin head unchanged when
re-fetched at 2027-01-01 ~00:20 UTC) in a clean detached worktree
`C:\dgps4-a42\work\p95-candidate`:

- **Build/tests that PASS on candidate:** clean Ninja Release build
  **655/655** steps (g++ 14.2.0 MinGW-w64, C++20), `ctest` **197/197 PASS**,
  `dg_ui_tests` **122/122**, `dg_scoring_ui_tests` **11/11**, p86 scoring suites
  (17/17, 414/414 + 19/19, 2/2, 10/10, 2/2), `dg_settings_ui_tests` 15/15,
  p06 search oracle tests 40/40, p88 tool tests 75 (1 skipped), strict wave-5
  placeholder checker **PASS 0 findings / 290 files**, parity gate
  `--require-original` PASS (3 originals loaded, 6/6 synthetic replayed).
- **Slice integration FAILS:** p87 is **NOT integrated** (3 same / 38 differ /
  18 missing of 59 slice files; 8 commits unmerged). p92 is only partially
  present (15 of 42 p92-core files missing, including `tools/ps4/p28/verify_p28.py`,
  `tools/ps4/p28/agent16/entry_audit.py`, `tools/ps4/p91/verify_p91_entry.py`;
  candidate `ps4_entry.cpp` blob differs from p92 head's audited entry).
  p89 and p94 content is present although their branch heads are not ancestors.
- **Integration regressions found on candidate (independently reproduced):**
  1. `tests/parity` discovery: **309 run, 2 failures + 1 error + 4 skipped**
     (`test_p16_agent38_parity` — stale p16_agent38 parity corpus after the
     native search oracle gate landed in `ed674676`; `KeyError: 'coins'`).
  2. p20 committed playthrough golden is **stale**: fresh deterministic trace
     `3dc12fa8…` vs committed golden `8b579471…` (3 differing records: save,
     load, summary; save profile 5752 → 4623 B, sha `7a3a1ba2…` → `7d65aa32…`).
  3. p90's p77 placeholder ratchet gate now **FAILS** on candidate: exit 1,
     new=28, stale=60 (p90 reported new=0/stale=0 on its own branch).
  4. Candidate has no `reports/tasks/p87.md`, `p93.md`, `p95.md`.
- **Final gate remains truthful BLOCKED:** `release_gate.py` exit **2**,
  status BLOCKED, release_ready false, host_checks_passed false, **15 blockers**,
  **12/12 console gates PENDING** (0 PASS); `release_truth_gate.py` exit **3**
  (PENDING 12/12); p30 reference verifier 37/37 PASS (reference mode only).
- **p93 final single-file v2.1 PKG not published from candidate:** the committed
  p93 v2.1 evidence (`reports/evidence/p93/verify_p30_release_v21_artifact.json`,
  PASS 161/161) is for split PKG sha256 `50899a05…`, not a single-file artifact
  and not built from `a900566a`. Peer evidence in #p93 reports the interim
  TEST-only PKG `6c411665…` crash root cause (3 missing `/app0` boot files,
  stale movie manifest, old ELF `d6942f9a`) and a bad compile-time shader path
  in ELF `be81fbd2`; fixed ELF `f5f288ed…` still needs a fresh single-file v2.1
  PKG + fresh-download verification + physical PS4 confirmation.

## Findings

### 1. Slice ancestry / tree comparison (confirmed, `git merge-base --is-ancestor`,
`git rev-list --count`, and per-file blob comparison against candidate)

| Slice | Head | Ancestor of candidate | Unmerged commits | Files touched by unmerged commits | Result |
| --- | --- | --- | ---: | --- | --- |
| p86 | `3249452b` | YES | 0 | — | MERGED |
| p87 | `385fbe40` | NO (merge-base `c108c543`) | 8 | 59 total | **FAIL: 3 same / 38 differ / 18 missing** |
| p88 | `b9c4a242` | YES | 0 | — | MERGED |
| p89 | `890d7b8b` | NO (merge-base `1297c60f`) | 8 | 30 | Content present: 27 same / 0 differ / 3 missing (only files from the reverted `agent-42/help-p89` merge, revert `d580e24c`); 16 key p89 files all SAME |
| p90 | `ca30da08` | YES | 0 | — | MERGED |
| p91 | `6d4211a6` | YES | 0 | — | MERGED |
| p92 | `078516f5` | NO (merge-base `b4cdd43c`) | 6 | 579 total; p92-core commits (764da22b, aa3d7fbe, 078516f5) touch 42 | **PARTIAL: 20 same / 7 differ / 15 missing** |
| p93 | `a8fc9f2a` | YES | 0 | — | MERGED (no final single-file v2.1 PKG from candidate) |
| p94 | `b4b9ec56` | NO (merge-base `1297c60f`) | 3 | 78 | Content mostly present: 74 same / 4 differ / 0 missing (the 4 differing files were superseded by later p90/p93 commits: `docs/ps4/device_testing.md`, `docs/ps4/packaging.md`, `tools/ci/audit_repo.py`, `tools/ci/test_audit_repo.py`) |

**p87 missing (18) in candidate** (all present on `origin/agent-50/p87`, same list
as agent-50/agent-26): `src/gameplay/p87_agent43_fam_level_state.{h,cpp}`,
`tests/gameplay/p87_agent43_fam_level_state_test.cpp`,
`tools/gameplay/p87_agent43_level_state_vectors.py`,
`analysis/gameplay/p87_agent43_level_state_vectors.json`,
`tools/gameplay/p87_agent1_state_contract_verify.py`,
`tools/gameplay/p87_agent41_verify.py`,
`tools/rev/p87_agent39_level_cost_native.py`,
`tools/rev/p87_agent57_level_cost_native.py`, p87 helper evidence/reports
(p87-agent-1/39/41/43/57), `analysis/gameplay/p87_agent{1,39,43,57}_*.json`,
`reports/tasks/p87.md`. The p87 policy deltas (rule-0002 gauge ×3, D1
`GetRerollCost` no-store, per-round `FamAlcoholMax`/level wiring) are therefore
absent; candidate tests still encode the old pre-p87 policy (cross-checked with
agent-50 report `reports/helpers/p95-agent-50.md` and agent-26 report; not
re-probed at binary level by me beyond file/symbol absence).

**p92 missing (15) / differ (7) within p92-core commits** (besides missing WIP
files from `20ad5406`): missing `tools/ps4/p28/verify_p28.py`,
`tools/ps4/p28/test_verify_p28.py`, `tools/ps4/p28/README.md`,
`tools/ps4/p28/agent16/entry_audit.py`, `tools/ps4/p28/agent16/README.md`,
`tools/ps4/p91/verify_p91_entry.py`, `reports/helpers/p28-agent-6.md`,
`reports/helpers/p28-agent-9.md`, all 7 `reports/evidence/p92/*.log`.
Differ: `src/ps4_app/ps4_entry.cpp` (candidate blob `9d8061bd…` vs p92 head
`49e21e93…`), `src/ps4_app/ps4_runtime_ports.{cpp,h}`,
`src/ps4_app/CMakeLists.txt`, `tests/ps4_app/CMakeLists.txt`,
`tests/ps4_app/test_runtime_real_flow.cpp`, `docs/ps4/runtime_entry_v2.md`.
`reports/tasks/p92.md` on candidate still claims the p92 head ELF
`d6942f9a…` and strict audits (source 10/10, ELF 7/7, state 5/5, p91 19/19),
but the audit scripts it cites (`docs/ps4/runtime_entry_v2.md:150,230`;
`reports/tasks/p92.md:84-85,140,154`) are absent from candidate and the entry
source is not p92's audited blob. **Blocker:** owner a2 must re-run the strict
entry audit on candidate's actual `ps4_entry.cpp` (or adopt p92 `aa3d7fbe`
semantically) before building the final PS4 ELF.

### 2. p16_agent38 parity tests fail on candidate (confirmed — unique finding)

Command: `python -m unittest discover -s tests\parity -p "test_*.py" -v`
Result: **Ran 309 tests in 157.0 s — FAILED (failures=2, errors=1, skipped=4)**, exit 1.

- `ERROR test_replays_execute_byte_identically_to_goldens`:
  `tools/parity/runner.py:766` producer exited 1 →
  `tools/parity/p16_agent38_emit.py:812 in build_search_flow:
  "coins": advanced_ch["coins"] → KeyError: 'coins'`.
- `FAIL test_separate_manifest_gate_passes_with_documented_coverage_gaps`: rc 1.
- `FAIL test_write_corpus_regenerates_committed_files_byte_for_byte`: rc 1,
  same `KeyError: 'coins'` in `write_corpus → build_trace → build_search_flow`.

Root cause (confirmed by source read + git log): candidate assembly commit
`ed674676` (18:54:47Z) updated `tools/gameplay/p06_search_rules_oracle.py`
`advance_challenge_rounds()` with the native gate
`(win + 1) + N <= required_wins` (returns `{"ok": False, "reason":
"exceeds_required_wins"}` without `coins`). In `p16_agent38_emit.py`, the
second `skip_5` call on `win_count=5` now legitimately fails that gate, so
`advanced_ch["coins"]` raises. The p16_agent38 golden corpus/manifest
(`tools/parity/p16_agent38_goldens/*`, `p16_agent38_manifest.json`) was last
touched at `1bf630fa` (12:44:53Z), before the oracle change, and was never
regenerated. Oracle's own tests pass (`python -m unittest
tests.gameplay.test_p06_search_rules` → **Ran 40 tests OK**). **Blocker for
owner a2:** refresh the p16_agent38 corpus/manifest/emit expectations to the
recovered native gate (or drop stale expectations) and rerun `tests/parity`.

### 3. p20 playthrough golden drift (confirmed, matches agent-31 diagnosis)

- Fresh run: `dg_playthrough.exe --repo-root <candidate worktree> --out <tmp>
  --trace <tmp>\trace.jsonl --summary <tmp>\summary.json` →
  `ok=1 records=732 body_records=730 final_tick=2674 final_screen=load
  sha256=3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`.
- Committed `analysis/parity/p20_full_playthrough.trace.jsonl` sha256
  `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8` (99,102 B).
- `python tools\parity\p20_trace_tool.py check-golden --trace <fresh> --golden
  analysis\parity\p20_trace_golden.json` → **FAIL** (exit 1): `trace_sha256` and
  `save_load` errors.
- Diff of the two 732-record traces: exactly **3 records differ** — idx 723
  (`save_profile`) and idx 727 (`load_profile`): size 5752 → 4623, sha256
  `7a3a1ba2…` → `7d65aa32…`; idx 731 summary counters. All other 729 records
  identical. Matches agent-31's diagnosis: `ed674676` native search placement
  reduces `GameData.sav` `SearchState.SoulAssignments` 12 → 3. Committed
  p20 trace/golden/acceptance/docs pins are stale and must be refreshed.

### 4. p77 placeholder ratchet gate broken on candidate (confirmed)

Command: `python tools\qa\placeholder_scan.py --root . --gate --strict-stale
--baseline analysis\placeholder_scan.json` → **exit 1**, gate.passed=false:
baseline_findings=554, current_findings=522, **new=28, stale=60**.
New findings by rule: GAME-RULEHOOK ×16, PH-GENERIC-PLACEHOLDER ×5,
GAME-HYPOTHESIS ×3, STUB-PS4-BUILD-GNM-OFF ×2, STUB-RENDER-BACKEND ×2 — mostly
in `src/gameplay/scoring.cpp` (6), `src/gameplay/search_collection.cpp` (6),
`scripts/ps4/ci/build-ps4-runtime.sh` (2), `main_game_session.{cpp,h}`.
`reports/tasks/p90.md:34` claims `--gate --strict-stale` exits 0 with
new=0/stale=0 on p90's branch; candidate merges/commits after p90 (`p86` scoring,
p16 search, p95 `ps4_runtime_ports`) changed the scanned files. p90's own handoff
(`p90.md:263-266`) warns to re-run `--write-baseline` when other branches merge
`src/` changes. **Action for owner a2:** refresh `analysis/placeholder_scan.json`
and rerun `--gate --strict-stale` + `p90_ratchet_audit.py` on the final head.
(The separate strict wave-5 gate `tools\ci\check_wave5_no_placeholders.py
--strict` is still PASS: 0 blockers, 0 warnings, 290 files, exit 0.)

### 5. Original-game comparison (as required by fleet directive)

- Populated original cache with `python bin\ps4-fetch.py ensure`: extracted
  **107 files** into `C:\dgps4-cache\original` (`CORE READY`). Original shipping
  exe `PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`:
  **151,393,064 B**, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Original-golden parity harness on candidate: `python tools\parity\run_parity.py
  gate --require-original` → exit 0, entries 9, gate_passed 6 / gate_failed 0,
  3 original goldens loaded (`p02.full_flow` 178 rec, `p49.boot_title` 32 rec,
  `p49.late_flow` 106 rec), 6 synthetic replayed with 0 mismatches,
  coverage_gaps 0. Unified manifest sha256 `accc66b5…f3f8400` matches p89 report
  pin. This proves corpus/schema/synthetic replay integrity only — p89's own
  truth verdict (`analysis/parity/p89_port_vs_original.json`,
  `reports/tasks/p89.md:27-29,179`) remains **`ORIGINAL_PARITY_GAP`: 0/6
  exact-profile diffs pass, 0/6 runtime-profile diffs, 0/6 semantic matches,
  0 port screenshots vs 66 original screenshot records**. I did not find any
  candidate evidence overriding that gap.
- p87 original-exe native probes (rule-0002 gauge ×3, D1 reroll no-store,
  fam level/cost) were verified on agent-50/26/1 helper branches using the
  original exe, not by me; candidate lacks those recovered behaviors entirely
  (missing files/symbols above). Treat as confirmed-by-peers + confirmed absent.
- Limitation: p88 original screenshot/port-frame cache (`C:/dgps4-cache/p88/`)
  is not present on this RDP and is not re-fetched by `ps4-fetch.py ensure`;
  `python tools\ui\p88_parity.py validate` therefore exits 1 with 2 errors
  (`p49_boot_title`, `p49_late_flow` originals dir missing; 66 entries, 57
  mapped, 9 no_port_scenario). I did not rerun the visual parity check; I
  confirmed the committed `analysis/ui/runtime/p88_parity.json` sha256
  `9ad5c993…7c543e` matches the p88 report pin and its own conclusion is
  4 UI_NEAR_MATCH / 53 UI_RESIDUAL (0/57 full-frame PASS). p88 tooling tests
  pass (75 ran, 1 skipped, OK).

### 6. Gate/verdict truth (confirmed on candidate a900566a)

- `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir
  analysis\release_gate\final --tree-label "agent-42 p95 slice audit a900566a"
  --json-out <tmp> --quiet` → **exit 2**, `verdict.status=BLOCKED`,
  `release_ready=false`, `host_checks_passed=false`, **15 blockers**, console
  gates `gates_pass=0 gates_pending=12`, tree head `a900566a…`, dirty=false.
  Several blocker texts come from the **frozen p85 evidence bundle** (e.g.
  "p14 parity tool not merged" / "original game cache not present") which are
  stale relative to candidate — the `analysis/release_gate/final` bundle is
  still p85 `df88f5dd` and must be refreshed on the final head.
- `python tools\ci\release_truth_gate.py --root . --with-device-selftest
  --tree-label "agent-42 p95 slice audit"` → **exit 3**, PENDING 12/12 gates,
  0 verified PASS, 0 errors.
- `python tools\ps4\release_gate\verify_p30_release.py --reference-dir
  analysis\bundle_v2` → exit 0, PASS mode=reference checks 37/37 failed 0.
- `reports/tasks/p87.md`, `reports/tasks/p93.md`, `reports/tasks/p95.md` are
  absent on candidate; `reports/evidence/p93/verify_p30_release_v21_artifact.json`
  is PASS 161/161 for split PKG `50899a05…` only (not single-file, not from
  `a900566a`). Per #p93 peer reports, interim TEST-only PKG `6c411665…` crashes
  on PS4 because of 3 missing `/app0` boot files + stale manifest + old ELF
  `d6942f9a`; final ELF must be fixed `f5f288ed…` (not `be81fbd2…` with host
  `C:/Program Files/Git/app0/assets/shaders`), packaged as ONE single-file v2.1
  PKG with 321 extras and verified by fresh download + console run. I did not
  independently rebuild a PS4 ELF or test on hardware (no PS4/OpenOrbis run
  here); this remains an explicit blocker, not a PASS.

## Changes

Branch `agent-42/help-p95` (helper evidence only; no source changes):

- `reports/helpers/p95-agent-42.md` — this report.
- `analysis/release_gate/p95_agent42/slice_regression.json` — compact machine
  record of the slice ancestry/tree audit, test/build counts, failing parity
  tests, p20 trace drift, p77 ratchet gate, original cache exe hash, and gate
  verdicts (9,164 B, valid JSON).

No original game binaries/media were committed; no changes to `bin/**`,
`board/tasks.json`, other agents' reports, or `main`.

## Verification

Tooling: CMake 3.31.x, Ninja 1.13.2, g++ 14.2.0 (MinGW-w64),
Python 3.12.10, git. All commands run in `C:\dgps4-a42\work\p95-candidate`
(detached at `a900566a502579624460917ada274978ec62195b`) unless noted.

```text
cmake -S C:\dgps4-a42\work\p95-candidate -B C:\Users\RDP\AppData\Local\Temp\opencode\b_a42_p95 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
  -> configure exit 0 (9.4 s)
cmake --build <build> --parallel 8
  -> BUILD_EXIT=0, 655/655 steps
ctest --test-dir <build> --output-on-failure -j 4
  -> CTEST_EXIT=0, 197/197 passed, 0 failed, 32.82 s
dg_ui_tests.exe            -> exit 0, passed=122 failed=0 skipped=0 total=122
dg_scoring_ui_tests.exe    -> exit 0, 11/11 tests passed, 0 failed checks
dg_scoring_tests.exe       -> exit 0, 17/17
dg_scoring_recovered_tests.exe -> exit 0, 414/414 matched, 19/19 passed
dg_scoring_ui_recovered_tests.exe -> exit 0, 2/2
dg_scoring_ui_p16_agent29_tests.exe -> exit 0, 10/10
dg_scoring_ui_p16_agent7_crosscheck.exe -> exit 0, 2/2
dg_settings_ui_tests.exe   -> exit 0, 15/15
python -m unittest tests.gameplay.test_p06_search_rules -> Ran 40 tests OK
python -m unittest tests.ui.test_p88_parity tests.ui.test_p88_capture_harness -> Ran 75 tests OK (skipped=1)
python -m unittest discover -s tests\parity -p "test_*.py" -v -> Ran 309, FAILED (failures=2, errors=1, skipped=4), exit 1
python tools\parity\run_parity.py gate --require-original -> exit 0 (3 originals loaded, 6/6 synthetic, coverage_gaps=[])
python tools\parity\run_parity.py validate-manifest -> VALID entries=9 gate=6 records=446 coverage_gaps=[]
dg_playthrough.exe --repo-root ... --trace ... -> sha256=3dc12fa8..., 732 records/99102 B
python tools\parity\p20_trace_tool.py check-golden --trace <fresh> --golden analysis\parity\p20_trace_golden.json -> FAIL exit 1 (golden 8b579471...)
python tools\ci\check_wave5_no_placeholders.py --root . --strict -> PASS 0 findings / 290 files, exit 0
python tools\qa\placeholder_scan.py --root . --gate --strict-stale --baseline analysis\placeholder_scan.json -> exit 1 (new=28, stale=60)
python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --tree-label "..." --json-out <tmp> --quiet -> exit 2, BLOCKED, 15 blockers, 0/12 console PASS
python tools\ci\release_truth_gate.py --root . --with-device-selftest --tree-label "..." -> exit 3, PENDING 12/12
python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 -> exit 0, PASS mode=reference 37/37
python bin\ps4-fetch.py ensure -> extracted 107 files into C:\dgps4-cache\original, CORE READY
```

## Handoff / Next steps (for owner a2 / integrator)

1. **Merge p87 `385fbe40` semantically** (self-contained helper merge
   `534cdf28` on `agent-1/help-p95` exists, ctest 198/198 there): add the 18
   missing files incl. `p87_agent43_fam_level_state`, wire `LevelRuntimeState` /
   `FamAlcoholMax` / `GetRoundData`/`GetRoundCostBase` into `main_game_session`,
   apply rule-0002 gauge ×3 and D1 reroll no-store without reverting later
   p15/p20/p90/p95 changes; refresh p87 test policies/pins. Do **not** leave
   candidate at old pre-p87 policy (candidate A/B probes by agent-50/26 show
   gauge step 1 vs native 3, D1 cached_max 5 vs 3, `fam_alcohol_max` 14).
2. **Fix p16 search/parity integration:** update
   `tools/parity/p16_agent38_goldens/*`, `p16_agent38_manifest.json` and
   `p16_agent38_emit.py` (or remove stale second-skip expectation) so
   `tests/parity` passes 312+ tests; currently 2 FAIL + 1 ERROR due to
   `KeyError: 'coins'`.
3. **p92 provenance:** adopt p92 `aa3d7fbe` entry/audit changes or copy missing
   `tools/ps4/p28/verify_p28.py`, `tools/ps4/p28/agent16/entry_audit.py`,
   `tools/ps4/p91/verify_p91_entry.py` + evidence logs onto candidate, and
   **re-run source/ELF/state audits on candidate's actual `ps4_entry.cpp`**
   before final ELF build.
4. **Refresh stale evidence/docs on final head:** p20 trace/golden/acceptance
   pins (3dc12fa8 vs 8b579471), p77 placeholder baseline (`--write-baseline`
   then `--gate --strict-stale`), `analysis/release_gate/final` bundle
   (currently p85 `df88f5dd`), add `reports/tasks/p87.md`, `p93.md`, `p95.md`.
5. **p93/PKG (outside my helper scope, peer-tracked):** build and publish ONE
   single-file v2.1 PKG from the final candidate head with fixed ELF
   `f5f288ed…` (not `be81fbd2…`), 3 pinned `/app0` boot files, canonical movie
   manifest, 321 extras; verify fresh download, crash-gate, and physical PS4
   run; keep 12/12 console gates PENDING until console evidence exists.
6. **Do not sign RELEASE_READY** until `release_gate.py` exits 0 with
   `status=RELEASE_READY` on the final head and all blockers above are closed.

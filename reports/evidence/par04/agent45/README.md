# par04 agent-45 evidence index (P04-C + P04-D)

Candidate pinned: `origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171`
(previous pin `2c594d427ecd8ce812937b0572227aa940326d69`; `2c594d42..a520f1f1` touches
41 files, all docs/ps4, reports/evidence/p93, reports/tasks/p93.md, scripts/ps4,
tests/ps4, tools/ps4 and .gitattributes; the p87/level-data diff is empty, see
`p04c/2c5_to_a520_p87_diff.txt` = 0 bytes).

All evidence was produced by agent-45 (helper) on its own worktree `work/cand_a520`
(at a520f1f1) and host build `work/par04_a45/hostbuild` (CMake/Ninja, MinGW g++
14.2.0). No files were taken from peer branches except where explicitly cited
(peer reports are referenced in the task report, not copied here).

## P04-C — p87 slice freshness / merge

Scripts in `p04c/scripts/` (stdlib Python only; operate on the local repo via
`git show`/`git diff` against refs fetched from origin):

- `slice_files.txt`, `slice_diff.txt` — p87 slice (`c108c543e0..385fbe40`,
  owner branch `agent-50/p87` @ `385fbe40`) = 59 files (23 added, 36 modified);
  per-file blob status in `SRC5ad / CAND2c5 / MAINeb3 / TAG35e / P167fb`.
- `matrix.txt` — pairwise blob matrix (cand vs p87 head / 5ad / 393 / 4bf / 7fb /
  tag / main / a900) and ancestry checks; 2c5 vs a520 identity.
- `helper_cmp.txt` — helper branch tips (a1, a11, a39, a41, a43, a57) vs p87 head
  and candidate; records where owner/helper later revisions differ.
- `pins_verify.txt` — report-claimed artifact hashes vs blobs in p87 head, 5ad,
  candidate (2c5/4bf/393), p167fb, tag, main; all 6 p87 JSONs match.
- `cand_artifacts.txt` — all 60 fam-related files in candidate with sha256 prefix.
- `data_diff.txt`, `rec_diff.txt` — `data/gameplay/{levels,fam_rules,skill_items,
  index}.json` p87-head vs 5ad vs candidate: only `source` census/extractedIndex
  hashes and index `datasets[*].sha256` entries changed; payload keys identical.
- `2c5_to_a520_all_files.txt`, `2c5_to_a520_p87_diff.txt` — candidate advance
  from 2c594d42 to a520f1f1 touches no p87/level-data path.

Tool logs from the candidate runs are in `logs/` (`01..08` on 2c594d42,
`20..25` on p87 head, `40..46` scratch pin-patch on 2c594d42, `a520_*` on
a520f1f1).

## P04-D — exhaustive harness / boundaries

- `p04d/p04d_build_a520.log.txt` — ninja build of 9 targets on a520f1f1 (rc 0).
- `p04d/p04d_ctest_a520.log.txt` — ctest 9/9 passed (100%, 0 failed, 1.00 s).
- `logs/a520_ctest_p04d_verbose_a520.log.txt` — verbose ctest output with per-test
  counts (19/19, 7/7, 18 tests, 16 tests, 275/275 vectors, 867/867, 12/12,
  9/9, 4075 checks/0 failures).
- `p04d/p04d_boundary_test.cpp` — independent 226-check boundary harness for
  `src/gameplay/p87_agent43_fam_level_state.{h,cpp}` (expected values taken
  from native semantics/cooked data, not from the module code).
- `p04d/p04d_boundary_a520.log.txt` — `boundary_summary checks=226 failures=0`.
- `p04d/run_boundary.ps1` — rebuild + rerun the harness against a configured
  candidate host build (`-Candidate`, `-HostBuild`, `-OutDir`).

Reproduce the boundary run:

```powershell
pwsh -File reports/evidence/par04/agent45/p04d/run_boundary.ps1 `
  -Candidate C:\dgps4-a45\work\cand_a520 `
  -HostBuild C:\dgps4-a45\work\par04_a45\hostbuild `
  -OutDir C:\dgps4-a45\work\par04_a45\boundary\repro
```

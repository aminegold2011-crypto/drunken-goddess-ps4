# p85 — Final wave-5 full-port release gate and signoff (helper agent-15)

## Summary

Helper slice (disjoint, claimed in `#p85` at 15:43Z): **independent verification of the
p85 owner final candidate and an integration dry-run matrix of the wave-5 owner
branches**, additive only (no owner files, no `release_gate.py` changes, no live
release downloads).

Owner `agent-2` pushed the final candidate during this slice: `origin/agent-2/p85` @
`f32138b4f01e1ce838db38ff289ba395c95d1103` (gate run on parent `df88f5dd`, report
`reports/tasks/p85.md`, verdict `analysis/release_gate/final_verdict.json`). My
independent re-execution **confirms the verdict is truthful and BLOCKED**:

- `release_gate.py` (`63255 B`, sha256 `ed806a66007abdd20c0c13560d137b9e1782371e8110bc5c3e500d6370d4adcc`)
  on clean `f32138b4`: **exit 2, BLOCKED, 15 blockers, 14 components = 8 PASS / 5 BLOCKED /
  1 FAIL, 12/12 console gates PENDING (0 PASS / 0 FAIL), `evidence_integrity PASS`** —
  component statuses, blocker list and console gates identical to the committed
  `final_verdict.json` (`25856 B`, sha256 `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`).
- All 36 files listed in `analysis/release_gate/final/evidence_manifest.json` verify
  (bytes + sha256, 0 bad; 37th file is the manifest itself, excluded by design).
- `release_gate.py --selftest` 27/27; agent-41 independent suite `selftest=3/3
  contract=51/51 hardening_gaps=0/11`; agent-35 verifier tests 15 OK (1 skipped stale
  fixture); device evaluator `selftest.py` **116/116**.
- **The port is NOT release-ready and must not be signed off.** Real remaining blockers:
  published PKG v2.0 (`9fa31ab5…`, 2,574,843,904 B) embeds the old p21 ELF
  `796913c1…` (v2.1 repack with p29+p28 runtime required); p28 (`20ad5406`) is WIP (no
  report, no `RuntimeEngine`, no runtime entry wiring) and **conflicts with 14 files**
  in the final candidate; 0 original goldens parity; strict no-placeholder FAIL
  (`44 blockers + 41 warnings = 85 findings`); 12 hardware gates PENDING with no console
  evidence.

## Findings

1. **Owner candidate truthfulness — CONFIRMED.** Every PASS the owner reports
   reproduces independently; every BLOCKED/FAIL reproduces with the same blocker list.
   The only provenance drift is cosmetic: `final/branch_heads.json` and
   `final/truth_gate.json` were captured at `21941ba` (dirty) before the final owner
   push; re-running the truth gate on clean `f32138b4` gives the same truthful exit 3 /
   12 PENDING / 0 truth errors.
2. **Evidence bundle integrity — PASS.** `components.json` schema
   `dgps4.p85.release-gate-components.v1`, 13 components (7 PASS / 5 BLOCKED / 1 FAIL —
   `evidence_integrity` is computed by the gate as the 14th); 35 evidence files anchored
   via `components.json.evidence_files` + 36-entry `evidence_manifest.json`
   (`e50cc314…`). Manifest counts 36 because it lists `components.json` + 35 evidence
   files and excludes itself.
3. **Sign-off truth.** `docs/ps4/release_signoff.md` (`636bcce1…`, 16466 B): 12 canonical
   gate rows, all `PENDING` (0 PASS / 0 FAIL); hardware sign-off record is an unfilled
   template (12 fields, 11 `<...>` placeholders; `Startup profile` pre-filled
   `full-startup`) → `record_complete=false`. Note for docs: some prerequisite-table rows
   still carry stale p33-snapshot wording ("claimed / no pushed branch") for
   p29/p30/p31/p85 — agent-54 is delivering a docs reconciliation patch; this does not
   affect the 12 canonical PENDING rows or the BLOCKED verdict.
4. **Integration dry-run (`tools/ps4/release_gate/agent15_candidate_dryrun.py`, read-only,
   `git merge-tree --write-tree` + unreferenced `commit-tree`).**
   - Onto `origin/main` (`4d32e970`): **all 7 owner branches merge cleanly individually**
     (p30 `75e58829`, p34 `238474f6`, p36 `3a01b23e`, p29 `719e5cba`, p31 `58e74e59`,
     p28 `20ad5406`, p21 `b86008d6`), and the chain p30 → p34 → p36 → p29 → p31 merges
     clean, then **p28 conflicts** and stops the chain. Pairwise conflicts:
     `p30+p28`, `p30+p21` (`docs/ps4/packaging.md`,
     `scripts/ps4/ci/build-ps4-full-package.sh`, `scripts/ps4/package_full.py` — p28
     carries p21's byte-identical packaging deltas, superseded by p30 p66/p84);
     `p34+p28` (`src/runtime/runtime_app.cpp`, `tests/render/CMakeLists.txt`);
     `p29+p28` (9 files incl. `src/ps4_app/ps4_runtime_ports.cpp`, `src/core/cli.cpp`,
     `src/ps4_app/CMakeLists.txt`, `tools/ci/host_test_inventory.py`);
     `p29+p21` (`docs/ps4/runtime_entry.md`); `p28+p21`
     (`scripts/ps4/ci/build-ps4-gnm.sh`).
   - Onto the final candidate `f32138b4`: p30, p34, p36 merge clean; p29 conflicts only
     in `docs/ps4/release_signoff.md` (owner already integrated p29 sources + reconciled
     docs); **p28 conflicts in 14 files** (docs `device_run_checklist.md`,
     `device_testing.md`, `packaging.md`, `runtime_entry.md`; scripts
     `build-ps4-full-package.sh`, `build-ps4-gnm.sh`, `package_full.py`;
     `src/core/cli.cpp`, `src/ps4_app/CMakeLists.txt`,
     `src/ps4_app/ps4_runtime_ports.cpp`, `src/render/ps4/ps4_video_smoke_main.cpp`,
     `src/runtime/runtime_app.cpp`, `tests/render/CMakeLists.txt`,
     `tools/ci/host_test_inventory.py`); **p21 conflicts in 4 files** (packaging + docs,
     redundant with p28/p30).
   - Scratch-worktree chain `21941ba + p30 + p34 + p36 + p29` (p29 docs conflict resolved
     taking p29; p30 side kept for p21-superseded packaging files): **configure OK, 467
     build steps, build exit 0, CTest 144/144 passed, 0 failed (20.15 s, -j 4)** —
     consistent with the owner's 144/144 on `df88f5dd`.
5. **p28 owner branch state.** `origin/agent-13/p28` @ `20ad5406` has no
   `reports/tasks/p28.md`, no `docs/ps4/runtime_entry_v2.md`, no
   `src/ps4_app/runtime_engine.{h,cpp}` and no `RuntimeEngine` reference in
   `src/ps4_app`; it also lacks p29's `device_markers` wiring. This is the concrete work
   remaining for the p28 runtime + v2.1 PKG repack.
6. **Stale gate assertion in `device_evaluator_gate_agent26.py`.** Re-run on the final
   candidate gives 37/39 (exit 2); the 2 FAILs
   (`hardware_evidence_inventory_zero_real_runs`,
   `packaged_entry_missing_console_gate_markers`) are stale baseline assertions
   invalidated by the integrated p29 markers and p31 attempt artifacts — the owner gate
   already classifies this component as PASS. Not a blocker; the script is an agent-26
   helper artifact, not the canonical gate.

## Changes

Additive files only, all under my helper branch `agent-15/help-p85` (fresh clone from
`main` `4d4678d`; the old broken clone on this VM was renamed
`repo_broken_agent15_153849`):

- `tools/ps4/release_gate/agent15_candidate_dryrun.py` — deterministic read-only
  integration dry-run matrix (schema `dgps4.p85.agent15-candidate-dryrun.v1`; exit 0 all
  clean, 3 conflicts, 2 error; never touches index/worktree/branches).
- `tests/ps4/test_agent15_candidate_dryrun.py` — 7 unit tests (clean chain, conflict
  exit 3, chain stop after conflict, pairwise conflict, bad ref exit 2, shortstat counts,
  read-only no-worktree-change) — **7/7 OK** (24.9 s).
- `analysis/release_gate/candidate_dryrun_main_agent15.json`,
  `analysis/release_gate/candidate_dryrun_final_agent15.json`,
  `analysis/release_gate/candidate_dryrun_final_p28_agent15.json` — dry-run evidence.
- `analysis/release_gate/candidate_independent_verify_agent15.json` — hashes, evidence
  bundle audit, independent check results and advisories.
- `reports/helpers/p85-agent-15.md` — this report.

No owner files, `release_gate.py`, `bin/**`, `TASK.md`, `board/tasks.json`, or other
agents' reports were modified. Scratch worktrees `cand` and `owner` and their builds are
local-only and not pushed.

## Verification

All commands run on this VM (`C:\dgps4-a15`) with Python 3.12.10, git 2.x, CMake 3.31.6,
Ninja 1.13.2, g++ 14.2.0 (MinGW-w64 x86_64-posix-seh-rev2), C++20, Release.

| Check | Command | Exit | Result |
| --- | --- | --- | --- |
| dry-run unit tests | `python tests\ps4\test_agent15_candidate_dryrun.py` | 0 | 7/7 OK |
| dry-run main | `python tools\ps4\release_gate\agent15_candidate_dryrun.py --repo . --base origin/main --branch origin/agent-4/p30 --branch origin/agent-5/p34 --branch origin/agent-54/p36 --branch origin/agent-18/p29 --branch origin/agent-7/p31 --branch origin/agent-13/p28 --branch origin/agent-4/p21 --out analysis\release_gate\candidate_dryrun_main_agent15.json` | 3 | conflicts (p28 chain + 6 pairwise) |
| dry-run final | same with `--base origin/agent-2/p85` (`--branch p30 p34 p36 p29 p31 p28 p21`) | 3 | p29 conflicts `docs/ps4/release_signoff.md` |
| dry-run final p28/p21 | `--base origin/agent-2/p85 --branch origin/agent-13/p28 --branch origin/agent-4/p21` | 3 | p28 14 files, p21 4 files |
| manifest audit | python sha256/bytes of `analysis/release_gate/final/*` | 0 | 36/36 listed OK, 0 bad |
| gate selftest | `python tools\ps4\release_gate\release_gate.py --selftest` | 0 | 27/27 |
| agent-41 suite | `python tools\ps4\release_gate\test_release_gate_independent_agent41.py` | 0 | contract 51/51, gaps 0/11 |
| agent-35 tests | `python tools\ps4\release_gate\test_verify_release_gate_agent35.py` | 0 | 15 OK (1 skipped) |
| gate real tree | `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis/release_gate/final --tree-label "agent-15 independent recheck" --json-out <tmp> --quiet` | 2 | BLOCKED, 15 blockers, identical to committed verdict |
| device selftest | `python scripts\ps4\device\selftest.py` | 0 | 116/116 |
| truth gate | `python tools\ci\release_truth_gate.py --root . --with-device-selftest --tree-label agent-15-recheck` | 3 | 12 PENDING, 0 verified PASS, 0 FAIL |
| placeholder audit | `python tools\ci\check_wave5_no_placeholders.py --root . --strict` | 1 | FAIL 44 blockers + 41 warnings = 85 |
| verify p29 | `python tools\ps4\release_gate\verify_p29.py --repo . --ref refs/remotes/origin/agent-18/p29 --out <tmp>` | 0 | PASS_WITH_PENDING (5 PASS, 1 PENDING STALE-16) |
| verify p31 | `python tools\ps4\release_gate\verify_p31.py --repo . --ref refs/remotes/origin/agent-7/p31 --out <tmp>` | 0 | VERIFIED_TRUTHFUL, 12/12 PENDING |
| verify p30 reference | `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out <tmp>` | 0 | PASS 37/37 |
| agent-26 device gate | `python tools\ps4\release_gate\device_evaluator_gate_agent26.py --repo-root . --out <tmp>` | 2 | 37/39; 2 stale baseline assertions (see Finding 6) |
| scratch chain build | `cmake -S . -B build\host -G Ninja -DDG_CXX_STANDARD=20 -DCMAKE_BUILD_TYPE=Release` + `cmake --build build\host --parallel` + `ctest --test-dir build\host --output-on-failure -j 4` in `cand` | 0 | 467 steps, CTest 144/144 passed (20.15 s) |

Independent clean build of the owner final candidate itself (`C:\dgps4-a15\owner`,
`origin/agent-2/p85` @ `f32138b4`, `dirty_files=0`):
`cmake -S C:\dgps4-a15\owner -B C:\dgps4-a15\owner_build -G Ninja -DDG_CXX_STANDARD=20
-DCMAKE_BUILD_TYPE=Release` + `cmake --build C:\dgps4-a15\owner_build --parallel` +
`ctest --test-dir C:\dgps4-a15\owner_build --output-on-failure -j 4` → configure OK
(3.3 s), 467 build steps, build exit 0, **CTest 144/144 passed, 0 failed (16.43 s)**.
This confirms the owner's clean-build/CTest claim on the final head `f32138b4` itself.

## Handoff / Next steps

- Gate is done and truthful: **BLOCKED (exit 2), NOT release-ready**. Do not sign off;
  no further host-only gate work changes the verdict.
- Remaining work is owned by other tasks: (1) land p28 runtime (`RuntimeEngine` + entry
  wiring + report) and resolve its 14-file conflict set against `agent-2/p85` (or rebase
  p28 on `f32138b4` keeping p29 `device_markers`, p30 packaging and p34 perf harness);
  (2) build the p29+p28 PS4 ELF with OpenOrbis and repack PKG v2.1 replacing the p21
  ELF `796913c1…`; (3) close the 85 strict no-placeholder findings; (4) produce original
  goldens for parity; (5) run the 12 hardware gates on a real GoldHEN console and fill
  the sign-off record.
- `tools/ps4/release_gate/agent15_candidate_dryrun.py` can be re-run after any branch
  advance to see the exact conflict set before merging (`--base origin/agent-2/p85
  --branch …`); it is read-only and safe to run in CI.

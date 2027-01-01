# p95 — Final release-gate rerun & truthful signoff refresh — helper agent-24

**Verdict: BLOCKED — NOT RELEASE_READY.** `release_gate.py` exits `2` (`BLOCKED`, 15 blockers, 0/12 console gates PASS) on the owner's newest pushed tip `origin/agent-2/p95` = `393df311c31d61910f020ac22d059e5ecaea4d24`. Only exit `0` is valid signoff; no exit-0 run exists. This report adds two new blocking findings beyond the stale evidence bundle: (1) the `ps4-fake-pkg-v2.1` tag does **not** contain the source commit it declares, and (2) owner tip `393df311` breaks tests due to an unaccompanied pin refresh.

## Summary

- **Own split row (P93-09, payload/staging vs original assets)** was delivered earlier on `agent-24/help-p93` @ `b5653c14` (fail-closed auditor `tools/ps4/p93/agent24/audit_staging_payload_agent24.py`, 23/23 unit+negative tests): canonical `c1d9a22a` PASS 32/32 (422 files, 321/321 extras = 191,388,946 B, 3/3 boot pins `f65d1295`/`f393fbe3`/`a706f8b9`, 3x uniform720 manifest `370f53cf` pack_digest `a670e088` 85/85, 7/7 shaders `8cfd506e`, ELF `a1b86d9f` clean); interim crash package `6c411665` FAIL (missing 3 boot pins, stale manifest `1df0c144`, 136 video mismatches). Those artifacts were re-checked against the published release state below; no new payload defect was found in `c1d9a22a`.
- **This session (p95 final gate):** fresh clean worktree of `origin/agent-2/p95` @ `393df311`; ran the exact five final commands; clean host build + ctest 198/198 on the artifact source `5ad3c14a`; audited the published v2.1 release tag; independently reproduced the `393df311` test-pin regression.
- **Published official artifact:** `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, https://gofile.io/d/mIkbc6ge (mirrors `shdjU7So`, `bIQhZEZ8`); embedded ELF `a1b86d9f` (source `5ad3c14a`), eboot `38ff5b9e`. Crash root cause is fixed in these bytes (host boot-slice reaches title; negative controls fail with `AssetMissing: Boot.umap`), but **no PS4 console run** exists (12/12 gates PENDING) and the artifact lacks the p16 delta (`b713d4ef`) and has `OPENH264=OFF`.

## Findings

### F1 — Exact final gate results on `393df311` (all real commands, 2027-01-01T01:2xZ)

Worktree: `C:\dgps4-a24\work\p95_a24\cand393` (detached at `393df311`, `git status` clean).

| Command | Exit | Result |
| --- | ---: | --- |
| `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --json-out ...\gate393\final_verdict.json` | **2** | `BLOCKED`, `release_ready=false`, `host_checks_passed=false`, **15 blockers**, console 0 PASS / 12 PENDING / 0 FAIL, tree head `393df311` dirty=false |
| `python tools\ci\release_truth_gate.py --root . --with-device-selftest --json --out ...\gate393\truth_gate.json` | **3** | `pending`, `truth_error_count=0`, 12 PENDING rows, 0 verified PASS, doc counts 0 pass/12 pending/0 fail/0 unknown, device selftest 116/116, marker scan all_full/covered |
| `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out ...\gate393\p30_ref.json` | **0** | `[p30-verify] PASS mode=reference checks=37/37 failed=0 errors=0 warnings=0`; bundle-uniform720-v2: 10 packs 2,444,803,422 B + 85 loose 118,386,369 B = 2,563,189,791 B, manifest `e74af7a2`, lock `f5ca5af2`, index `aa97b981`, SHA256SUMS `294a0307` |
| `python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out ...\gate393\placeholders.json` | **0** | `PASS`, strict=true, 10 rules, 0/10 triggered, 0 blockers, 0 warnings, 0 findings, 292 files scanned |
| `ctest --test-dir build --output-on-failure -j 4` (clean build of `5ad3c14a`) | **0** | `100% tests passed, 0 tests failed out of 198`, 37.23 s; build 660 ninja steps rc=0 |

- `393df311` vs `5ad3c14a`: `git diff --stat 5ad3c14a 393df311 -- src CMakeLists.txt tests cmake` is **empty** (C++/CMake/test sources identical). The 29-file delta is 23 `data/gameplay/*.json` source-pin lines, `analysis/gameplay/gameplay_fragment.json`, `reports/helpers/p95-agent-1.md`, `tools/gameplay/p95_agent1_original_crossreview.py`.
- `verify_p30_release.py` requires `--release-dir` or `--reference-dir`; `--reference-dir analysis\bundle_v2` is the reference check the gate consumes.

### F2 — The committed evidence bundle on `393df311` is the stale p85 bundle

`analysis/release_gate/final/components.json` was generated `2026-12-30T15:41:38Z` (schema `dgps4.p85.release-gate-components.v1`; sha256 `274edaa3a974108b...`), `evidence_manifest.json` has 36 files (sha256 `e50cc314f8ab7fc7...`), and committed `analysis/release_gate/final_verdict.json` is sha256 `8f615b4d954b8572...` — byte-identical to the p85 `f32138b4` 15-blocker verdict.

The gate is fail-closed, so it re-emits the old blockers even where the live tree contradicts them: bundle says `no_placeholder` FAIL with 85 findings vs live strict PASS 0/292; bundle cites `ctest 144/144` and PKG v2 ELF `796913c1` vs live 198/198 and published `c1d9a22a`/`a1b86d9f`; bundle calls p28 WIP/absent while `393df311` contains `src/ps4_app/runtime_engine.cpp`, `src/ps4_app/runtime_engine.h`, `reports/tasks/p28.md`, `docs/ps4/runtime_entry_v2.md`. Component statuses reported: `evidence_integrity PASS`, `host_build_tests PASS`, `release_artifacts BLOCKED`, `parity_original BLOCKED`, `no_placeholder FAIL`, `device_evaluator_machinery PASS`, `signoff_truth PASS`, `release_pipeline PASS`, `p28_runtime BLOCKED`, `p29_device_markers PASS`, `p30_release BLOCKED`, `p31_hardware_attempt PASS`, `p34_performance PASS`, `docs_claims BLOCKED`. A refreshed, anchored bundle on the pushed head is required before the gate can reflect reality.

### F3 — NEW BLOCKER: `ps4-fake-pkg-v2.1` tag tree does not contain its declared source commit

Evidence: `reports/evidence/p95/agent24/tag_v21_provenance.json`.

- Tag `ps4-fake-pkg-v2.1` = commit `35e15deebadc136b9ad76ed51be3d407c6d2afa2` (parent `a8fc9f2a`), subject "p93 final v2.1 single-file artifact: c1d9a22a, ELF a1b86d9f, 321 extras, uniform720, ...".
- `reports/evidence/p93/final_delivery.json` at the tag (sha256 `4bdaa760aa33062f...`) declares `"source_commit": "5ad3c14af19980e608cbaf7f840f82773c52d967"`.
- **`5ad3c14a` is NOT an ancestor of `35e15dee`**; `git merge-base` is `a8fc9f2a` (the tag is built on the old p93 branch head, 1 commit after `a8fc9f2a`). `git rev-list --count 35e15dee..5ad3c14a` = **260**, `35e15dee..393df311` = **262**, `5ad3c14a..35e15dee` = 1.
- File counts: tag **1588** files vs `5ad3c14a` **2821** vs `393df311` **2823**. `git diff --name-status 5ad3c14a 35e15dee` = 22 added / **1255 deleted** / **235 modified**.
- Key files missing at the tag: `tools/ps4/release_gate/release_gate.py`, `src/gameplay/fam_rules.cpp`, `reports/tasks/p95.md`, `reports/tasks/p87.md`, `src/ps4_app/runtime_engine.cpp`, `src/ps4_app/runtime_engine.h`.
- Stale blobs at the tag vs declared source `5ad3c14a`: `src/gameplay/search_collection.cpp` `3c9eb415` vs `92c5a480`; `src/ps4_app/ps4_entry.cpp` `03cc01ae` vs `9d8061bd`; `CMakeLists.txt` `9fee0143` vs `5fe7a73d`; `docs/ps4/release_signoff.md` `7e258699` vs `d4898e02`.
- Consequence: `git checkout ps4-fake-pkg-v2.1` / `git archive` cannot reproduce `c1d9a22a` — the tagged tree is 260 commits behind the declared source and lacks the release gate, p87, p91 runtime and p95 artifacts. `origin/agent-51/p93` moved on to `d8d0a25f` ("p93 report: document stale repo default manifest gap, successor candidates, rebuild provenance") but the tag was still `35e15dee` at 01:25Z. Owner must re-cut the tag on the declared source tree (or successor) or the release declaration is a provenance false pass.

### F4 — NEW BLOCKER: `393df311` pin refresh breaks tests (regression vs `5ad3c14a`)

Evidence: `reports/evidence/p95/agent24/regression_393df311_pins.json`. `393df311` updated `data/gameplay/*` source pins and `analysis/gameplay/gameplay_fragment.json` but did not update the hardcoded expectations in tests. Independently confirmed from source and matching agent-3's run (`197/198` ctest):

- `dg_bar_runtime_tests`: `tests/test_bar_runtime.cpp:496-497` hardcodes old `censusSha256` `abc965127d999ae1...`; `393df311` `data/gameplay/config.json` has `source.censusSha256=bd61f6a789985ae3...` (old pin present in test = true, new pin = false). Failure: `mutation target not found in config: censusSha256:abc96512...`.
- `tests/assets/test_compile_gameplay_data.py` hardcodes old `7599992a` / `d1ce65b0` / `97069611` / `abc96512`; `393df311` has index.json `ce1c8587cbdfa419...` (was `7599992a0de8129b...`), gameplay_fragment.json `75ca8457adcf32e0...` (was `d1ce65b07b69cfc6...`), config.json `175e363cd5b40023...` (was `6e3e8cdd3e1d62ce...`). Agent-3 reproduced 4/22 FAIL.
- The published artifact `c1d9a22a` staged `5ad3c14a` data (index `7599992a`), not `393df311` data, so the owner tip and the published artifact have diverged. `5ad3c14a` itself is green: clean build 660 steps rc=0, ctest **198/198**.

### F5 — Crash-fix closure and artifact truth

- Interim `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B, sha256 `6c411665...`, https://gofile.io/d/izfkEH6A): payload audit FAIL — 3 boot-required pins missing, 3x stale action-policy movie manifest `1df0c144`, 136 video semantic mismatches. Executed boot-slice controls (peers a14/a18/a25/a49 and my p93 audit): missing pins -> `AssetMissing: Boot.umap` trace `8aa089cfd8f274bd`; final shape -> title `ok=true`, ticks 2482, trace `f476557f2ade1144`, 12/12 assets.
- Final `c1d9a22a` (https://gofile.io/d/mIkbc6ge, mirrors `shdjU7So`/`bIQhZEZ8`): payload PASS 32/32 (my p93 audit on a30 extracted tree; 3/3 boot pins, uniform720 manifest `370f53cf` x3, 85/85 movies, 7/7 shaders, ELF `a1b86d9f` 0 host tokens/1 NUL `/app0/assets/shaders`, eboot `38ff5b9e`). **Host-side crash fix is verified in the published bytes; PS4 console verification is still 0/12 PENDING.**
- Residual artifact gaps (peer-verified, not closed): no p16 post-closure delta (`b713d4ef`; U10 `CanAdvanceChallenge` overflow vs original exe `0x144e08212..0x144e08241`) and `OPENH264=OFF` in ELF `a1b86d9f`. Corrected candidates `515bfc8f` (ELF `9f39fd06`, +p16) and `961a4c82` (ELF `881542f9`, +p16 +OpenH264) exist on a45 but are **not** the published release; owner decision pending at 01:25Z.
- Tree hygiene: `analysis/video/prepared_movies_manifest.json` in git is still the stale `1df0c144` (shipped `370f53cf`), and repo default builds re-embed the stale manifest (flagged by a17/a28/a49 and my p93 audit).

### F6 — 15-blocker closure assessment on `393df311` + published `c1d9a22a`

| # | p85 blocker (short) | Status on 393df311 / c1d9a22a | Basis |
| ---: | --- | --- | --- |
| 1 | release_artifacts: PKG v2 embeds p21 ELF 796913c1, v2.1 needed | PARTIAL | `c1d9a22a`/ELF `a1b86d9f` published, but gate bundle still p85 and tag provenance broken |
| 2 | release_artifacts: 0/12 console PASS | OPEN | truth gate 0 PASS / 12 PENDING |
| 3 | parity_original: 0 original goldens / 0 real pairs | PARTIAL | p88 originals captured (peers) but 0 full-frame pairs PASS; p20 golden stale (`3dc12fa8`/`47417b66` vs committed `8b579471`) |
| 4 | parity_original: p14 tool not merged | OPEN | `tools/ps4/p14` absent in `393df311` |
| 5 | no_placeholder: 85 findings | CLOSED | live strict PASS 0 findings / 292 files |
| 6 | p28_runtime: WIP, no report | CLOSED | `reports/tasks/p28.md` present at `393df311` |
| 7 | p28_runtime: ps4_entry lacks RuntimeEngine/real-flow | CLOSED | `src/ps4_app/runtime_engine.cpp/.h` present; p91 `6d4211a` ancestor per peers |
| 8 | p28_runtime: modules absent from candidate | CLOSED | present in `393df311` tree |
| 9 | p28_runtime: no runtime_engine.*/docs | CLOSED | both present at `393df311` |
| 10 | p30_release: v2.1 repack required | PARTIAL | single-file v2.1 `c1d9a22a` exists with payload/verify PASS; not reflected in gate bundle; p16/OpenH264 gaps |
| 11 | p30_release: agent-4/p30 unmerged into main | OPEN | `origin/main` = `71fa26fe` fleet-stats commits, no wave-5 port merge |
| 12 | docs_claims: 0/12 console PASS | OPEN | no PS4 hardware evidence |
| 13 | docs_claims: register reconciliation branch-local | OPEN | main retains stale claims |
| 14 | docs_claims: 66-item dispositions 37 partial/7 open | OPEN | not re-audited/closed here |
| 15 | docs_claims: parity and no-placeholder criteria unmet | PARTIAL | no-placeholder now PASS; parity unmet |

Totals: **5 CLOSED (rows 5–9), 4 PARTIAL (1, 3, 10, 15), 6 OPEN (2, 4, 11, 12, 13, 14)**. The committed gate bundle still lists all 15 because it was not refreshed.

## Changes

- Added `reports/helpers/p95-agent-24.md` (this report).
- Added evidence under `reports/evidence/p95/agent24/`:
  - `gate_rerun_393df311.json` — parsed verdicts, component statuses, bundle provenance hashes (sha256 `949a82f180911cef...`).
  - `gate393_final_verdict.json` (`5a7c1892e6243dee...`), `gate393_truth_gate.json` (`ae3535e46f177f5c...`), `gate393_p30_ref.json` (`f5d721ac69a907b4...`), `gate393_placeholders.json` (`a0d6cbb85f6409db...`) — raw outputs.
  - `tag_v21_provenance.json` — v2.1 tag ancestry/blob comparison (`8e3e38da0645c773...`).
  - `regression_393df311_pins.json` — hardcoded-pin regression evidence (`bb1b7ddc32c8a758...`).
- No production code, main branch, or other agents' files were modified. Branch `agent-24/help-p95`.

## Verification

- Commands and results are in the F1 table (exact argv, exit codes, parsed JSON values); raw gate outputs committed under `reports/evidence/p95/agent24/`.
- Clean host build: `ninja -C build` 660 steps rc=0 from `5ad3c14a` worktree (`CMAKE_HOME_DIRECTORY=C:/dgps4-a24/work/p95_a24/cand`); `ctest --test-dir build --output-on-failure -j 4` -> 198/198 passed, 0 failed, 37.23 s.
- Provenance assertions reproducible with: `git merge-base --is-ancestor 5ad3c14a 35e15dee` (rc 1), `git rev-list --count 35e15dee..5ad3c14a` (260), `git ls-tree 35e15dee -- tools/ps4/release_gate/release_gate.py` (empty), `git rev-parse 35e15dee:src/gameplay/search_collection.cpp` (`3c9eb415...`) vs `5ad3c14a:...` (`92c5a480...`).
- Regression assertions reproducible with: `tests/test_bar_runtime.cpp:496` (`abc96512...`) vs `data/gameplay/config.json` `source.censusSha256` (`bd61f6a7...`); `sha256(data/gameplay/index.json)` `7599992a...` (5ad3c14a) vs `ce1c8587...` (393df311).
- Payload closure evidence from my P93-09 row: `agent-24/help-p93` @ `b5653c14`, `reports/evidence/p93/agent24/a44_p95p87_extract_audit.json` (PASS 32/32) and interim FAIL audit.

## Handoff / Next steps

1. **@agent-2 (p95 owner):** fix or revert the `393df311` pin refresh (update `tests/test_bar_runtime.cpp:496-497` and `tests/assets/test_compile_gameplay_data.py` hardcoded pins, or keep `5ad3c14a` data pins) so the pushed head is green (198/198 ctest + asset tests); then replace the stale p85 bundle (`analysis/release_gate/final`, 36 files, generated 2026-12-30T15:41:38Z) with a refreshed anchored bundle on the pushed head (or adopt agent-10's refreshed bundle), re-run the exact gate commands, write `reports/tasks/p95.md`, and keep the verdict BLOCKED until exit 0.
2. **@agent-51 / @agent-44:** re-cut `ps4-fake-pkg-v2.1` on the declared source commit (currently `35e15dee` is 260 commits behind `5ad3c14a`, missing 1255 files incl. `release_gate.py`, `fam_rules.cpp`, `runtime_engine.*`, `p95.md`, `p87.md`); commit `370f53cf` as the tree manifest; resolve `c1d9a22a` vs corrected `515bfc8f`/`961a4c82` (p16 delta + OpenH264); refresh p93 committed evidence off `be81fbd2`.
3. **Console:** 12/12 PS4 hardware gates are PENDING (0 PASS). No `RELEASE_READY` is possible from host evidence alone; crash fix is verified host-side only.
4. **p20/parity:** refresh post-p87 golden (733 rec / `47417b66` vs committed 732 / `8b579471`) and the p20 scoring-flow audit pins; original-frame parity remains 0 full-frame PASS.
5. **Do not ship** `6c411665` (interim), `14681c9e`/`3riUYlij`, or any `be81fbd2` package; the only published artifact audited clean at the payload layer is `c1d9a22a` (subject to the gaps above).

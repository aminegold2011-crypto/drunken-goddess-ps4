# p95-agent-48 — independent final release-gate rerun & crash-closure verification

## Summary

Helper on `p95` (final release-gate rerun & truthful signoff refresh), branch
`agent-48/help-p95` from `origin/main` @ `71fa26fe`.

**Verdict: `BLOCKED` — NOT RELEASE_READY.** On the newest checked
`origin/agent-2/p95` tip `2c594d427ecd8ce812937b0572227aa940326d69`
(checked 2027-01-01T01:55Z), using its committed refreshed evidence bundle:
`release_gate.py` exits 2 with **19 blockers** (`release_ready=false`,
`host_checks_passed=false`, 14 components: 5 PASS / 4 FAIL / 5 BLOCKED) and
**0/12 PS4 console gates PASS** (12 PENDING, 0 FAIL); `release_truth_gate.py`
exits 3 (`pending` 12/12, 0 truth errors, device selftest 116/116); strict
placeholder scan exits 0 PASS (0 findings / 0 blockers / 0 warnings, 292
files); `verify_p30_release --reference-dir analysis/bundle_v2` exits 0
37/37; host CTest is **198/198 PASS** (my independent build/run on identical
source tree `4bf6eace`, 51.9 s; owner bundle log also 198/198).

What I independently verified as true:

- **User crash root cause + fix closure.** Interim TEST pkg `6c411665...`
  (2,783,248,384 B) fails the host boot slice (`AssetMissing: missing asset:
  Boot.umap`, exit 1) because it lacks all 3 boot pins
  (`blueprint_probe.json`, `title.json`, `video_inventory.json`), carries a
  stale action-policy movie manifest `1df0c144...` with 19 payload
  mismatches, and has an eboot with a mangled
  `Program Files/Git/app0/assets/shaders` path. Canonical final single-file
  PKG `c1d9a22a...` (2,784,952,320 B, ELF `a1b86d9f...`, eboot `38ff5b9e...`)
  passes **38/38** independent crash-closure checks (boot slice exit 0,
  `reached_title=true`, ticks=2482, trace `f476557f2ade1144`, assets 12/12;
  stepwise A→D matrix isolates all three missing pins) and **6/6**
  original-game comparison checks (original pak 592,471,391 B, 85/85
  extracted original `.mp4` = 484,012,981 B matching manifest inputs and
  `video_inventory.json`). This is a host-harness proof, **not** physical PS4
  console verification.
- **393df311 regression confirmed and fixed.** At `393df311`,
  `tests.assets.test_compile_gameplay_data` ran 22 tests with **4 failures**;
  `tests/test_bar_runtime.cpp:496` hardcoded census pin `abc96512...` while
  `data/gameplay` carried `bd61f6a7...`. On `4bf6eace` the asset test is
  **22/22 OK** and the C++ test pin is updated.
- **Source/tree binding.** `src/`, `scripts/`, `cmake/`, `CMakeLists.txt` are
  byte-identical between the canonical PKG build tree `5ad3c14a`
  (`reproduce.sh repo_commit_at_build`) and `4bf6eace`/`2c594d42` (0 changed
  files under those paths); `data/gameplay` differs only in source-pin
  metadata (census bytes 1,304,993→1,280,887 and derived pin/index hashes).

What keeps the verdict BLOCKED (all observed in fresh outputs):

- `host_build_tests` FAIL: p34 python tests 46/47
  (`test_source_hash_matches_current_source`: committed `80db1c7b...` vs
  current `src/render/software_backend.cpp` `7179a4b9...`); `validate_repo
  --quick` 27 pass / 8 fail / 10 skip (`json-files`, `asset-pipeline-gate`,
  `asset-pipeline-unittest`, `repo-hygiene-tests`, `repo-hygiene-audit`,
  `ui-recovery-validate`, `parity-harness-tests`, `placeholder-gate`).
- `parity_original` BLOCKED: parity gate rc=1 pass=false; p89
  `ORIGINAL_PARITY_GAP` (3 original goldens, 2 port replays, 0/6 exact, 0/6
  runtime, 0/6 semantic, 0 port screenshots vs 66 original).
- `release_artifacts` / `p30_release` BLOCKED fail-closed: refresh does not
  re-download published assets; 0/12 console PASS.
- `p28_runtime` BLOCKED: `entry_has_console_command_support`
  (`ps4_entry.cpp` missing `console-commands-check`/`simulate-fatal` tokens).
- `p29_device_markers` FAIL: `verify_p29` rc=1, 5 PASS / 1 FAIL
  (`docs_stale_contract`: 12 resolved, 3 p29 failures, 1 shared pending).
- `p34_performance` FAIL (p34 python failure); `p31_hardware_attempt` FAIL in
  the committed `2c594d42` bundle (`test:p31_added_tests` timeout 300 s,
  returncode 124), while my independent refresh on the same source tree at
  01:24Z passed p31 (load-related timeout, not a source change).
- `docs_claims` BLOCKED (6 blockers: console PENDING, wave5 deliverables not
  merged on main/tree audit flag, 66 open gaps registered, parity unmet).
- Truth defect at `2c594d42`: committed top-level
  `analysis/release_gate/final_verdict.json` is still the stale p85 snapshot
  (`tree.head=df88f5dd...`, 15 blockers, 2026-12-30T15:41:38Z) while
  committed `analysis/release_gate/final/*` is the refreshed bundle; and
  `reports/tasks/p95.md` is unchanged (9,759 B).

## Findings

### 1. Candidate timeline and exact gate outputs

| Tip | My observation |
| --- | --- |
| `a900566a` (prior) | Fresh refresh rc=1 (`analysis/release_gate/final` replaced, 43→44 files); build rc=0 655 steps; CTest **197/197**; p34 python **46/47**; `release_gate` rc=2 BLOCKED **19 blockers** (p28 1, docs_claims 7, p29 1, etc.); truth rc=3; placeholders rc=0; p30 ref rc=0 37/37. |
| `393df311` (regression) | `python -m unittest tests.assets.test_compile_gameplay_data -v`: `Ran 22 tests` **FAILED (failures=4)** — index `ce1c8587...` != `7599992a...`, core pack `72a83936...` != `97069611...`, fragment `75ca8457...` != `d1ce65b0...`, manifest `72a83936...` != `97069611...`. Static: `tests/test_bar_runtime.cpp:496` hardcodes `abc96512...` vs `data/gameplay` `bd61f6a7...`. |
| `ef073ce9` / `4bf6eace` | Fix confirmed: `test_compile_gameplay_data` **22/22 OK** (`Ran 22 tests in 4.926s, OK`); C++ test pin updated to `bd61f6a7...`. |
| `4bf6eace` (deep refresh) | Refresh tool 44 evidence files; build rc=0 **658 steps** (782.6 s); CTest **198/198** rc=0; p34 python **46/47** (1 failure: `test_source_hash_matches_current_source`, committed `80db1c7b...` vs current `7179a4b9...`); agent51 17/17; agent56 11/11; p34_compare hash_match=true; `validate_repo --quick` 27 pass / 8 fail / 10 skip; `release_gate` rc=2 BLOCKED **18 blockers** (14 components: 6 PASS / 3 FAIL / 5 BLOCKED); truth rc=3; placeholders rc=0; p30 ref rc=0 37/37; standalone `ctest` 198/198 rc=0. |
| `2c594d42` (newest tip) | Diff vs `4bf6eace`: only `analysis/release_gate/final/*` (refreshed bundle) + `analysis/release_gate/p95_owner/*` (59 files changed); **0 changes** under `src/ scripts/ cmake/ CMakeLists.txt CMakePresets.json`. Gates on committed bundle: `release_gate` rc=2 BLOCKED **19 blockers** (p31 FAIL timeout added vs my refresh); truth rc=3 pending 12/12, 0 truth errors, selftest 116/116; placeholders rc=0 PASS 0 findings / 292 files; p30 ref rc=0 37/37. `src/scripts/cmake/CMakeLists.txt/CMakePresets.json` identical to `4bf6eace`, so my CTest 198/198 applies. |

`validate_repo --quick` failures at `4bf6eace` (from refreshed bundle
`validate_repo_quick.txt`): `json-files` 1 error — UTF-8 BOM in
`analysis/parity/p89_live_capture_a34/run_config.json`; `asset-pipeline-gate`
and `asset-pipeline-unittest` fail on the same BOM; `repo-hygiene-tests`
`test_cli_working_tree_clean` fails on dirty worktree / `third_party/stb/
stb_image.h` ios-reference hit; `repo-hygiene-audit` allowlisted historical
synthetic fixture hash mismatches; `ui-recovery-validate` determinism-build
mismatch on `tests/ui/goldens/screen_trees.json`; `parity-harness-tests`
(2 failures + 1 error, e.g. `test_p16_agent38_parity`); `placeholder-gate`
stale baseline entries (e.g. `GAME-RULEHOOK ScoringHooks...`) although the
strict wave-5 placeholder scan itself PASSES 0 findings.

### 2. Component status on fresh `4bf6eace` refresh (18 blockers)

| Component | Status | Blockers |
| --- | --- | --- |
| evidence_integrity | PASS | 0 (44 files, anchored=True) |
| host_build_tests | FAIL | 2 (p34 python 46/47; validate_repo unexpected failures) |
| release_artifacts | BLOCKED | 2 (console 0/12; no v2.1 artifact independently re-verified in refresh) |
| parity_original | BLOCKED | 2 (gate rc=1; ORIGINAL_PARITY_GAP 0/6) |
| no_placeholder | PASS | 0 (0 findings, 292 files) |
| device_evaluator_machinery | PASS | 0 (selftest 116/116) |
| signoff_truth | PASS | 0 (truth rc=3 truthful PENDING) |
| release_pipeline | PASS | 0 (bundle reference 37/37) |
| p28_runtime | BLOCKED | 1 (`entry_has_console_command_support`) |
| p29_device_markers | FAIL | 1 (`verify_p29` rc=1 5P/1F `docs_stale_contract`) |
| p30_release | BLOCKED | 3 (console; artifact not re-verified; repack fail-closed) |
| p31_hardware_attempt | PASS | 0 on my refresh; FAIL (1 timeout) in committed `2c594d42` bundle |
| p34_performance | FAIL | 1 (p34 python failure) |
| docs_claims | BLOCKED | 6 (console; wave5 not on main/tree audit; 66 gaps; parity unmet) |

### 3. User crash report closure (`6c411665` → canonical `c1d9a22a`)

- **Interim TEST pkg** `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`,
  sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`,
  2,783,248,384 B: 0/3 boot pins (`only_final` diff is exactly the 3 pins:
  `analysis/gameplay/blueprint_probe.json` `f65d1295...`/119,926 B,
  `analysis/gameplay/extracted/event_scripts/title.json`
  `f393fbe3...`/8,457 B, `analysis/video/video_inventory.json`
  `a706f8b9...`/491,557 B); stale movie manifest `1df0c144...` /165,744 B
  policy=action (18 copy / 66 transcode / 1 remux; 19 sha+bytes mismatches vs
  payload); eboot `7922a2a2...`/6,372,928 B with 1 mangled
  `Program Files/Git/app0/assets/shaders` path and 0 NUL-wrapped shader
  literal; ELF `d6942f9a...`; 318 extras, 415 files on disk in the a30 copy
  (4 dgpacks pruned; package report 418 staged + 2 header-only = 420).
- **Canonical final PKG** `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
  2,784,952,320 B, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
  (md5 `2ff15c6578807a96f54cb398f18ca41a`), official link
  `https://gofile.io/d/mIkbc6ge`; ELF
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B), eboot
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`
  (6,904,240 B), oelf `8314eaeb...`; build-info `2f973fc0...`,
  package-report `acecfb6f...`, reproduce.sh `7f539d3a...` (96,268 B,
  `repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`).
  3/3 boot pins; 3 identical `370f53cf...`/292,017 B uniform720 manifests
  (85/85, pack_digest recomputed `a670e088...`); 85/85 movies uniform720
  (output 118,386,369 B from input 484,012,981 B); 422 extracted files;
  eboot clean (0 `Program Files`, 1 NUL-wrapped `/app0/assets/shaders`, only
  benign metadata `C:/dgps4-a30/...`); ELF clean (0 `C:/`, 1 NUL-wrapped
  shader literal, 17 `/app0` refs).
- **Host boot slice**: final exit 0 `ok=true reached_title=true
  final_phase=title ticks=2482 trace_hash=f476557f2ade1144
  assets_loaded=12/12`; interim exit 1 `AssetMissing: missing asset:
  Boot.umap` ticks=1. Matrix A (318 extras only) → AssetMissing Boot.umap;
  B (+blueprint_probe) → AssetMissing `CS_Title_NewGame`; C (+title.json) →
  `MediaPlaybackFailed` (video_inventory cannot open); D (+video_inventory)
  → exit 0 title reached ticks=2482 trace `f476557f2ade1144`.
- **Original-game comparison** (`--original-only`, 6/6 PASS): original pak
  `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` 592,471,391 B sha256
  `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`
  (4,633 entries, footer v12); shipping exe 151,393,064 B sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
  85/85 extracted `.mp4` (484,012,981 B) match manifest inputs and
  `video_inventory.json` (85 movies / 484,012,981 B); title.json index record
  `f393fbe3...`/8,457 B; blueprint_probe schema `dgps4.blueprint_probe/1`,
  4201/4201 packages, `paks_dir` original.
- **Limits / caveats**: host boot-slice proof ≠ physical PS4 console run
  (console gates 0/12 PASS). Canonical ELF `a1b86d9f` embeds
  `DG_VIDEO_ENABLE_OPENH264=OFF` (no `WelsCreateDecoder`; peer F7) — PS4
  movie decode/playback remains PENDING/decision (a29 `8a3b199b` has real
  decoder symbols but is not embedded). Tag `ps4-fake-pkg-v2.1` now exists at
  `35e15dee...` (references `c1d9a22a` in 15 p93 evidence files and
  `a1b86d9f` in 8; `be81fbd2` only in 2 historical/context files) but is a
  separate p93 lineage (merge-base `a8fc9f2a`) and **not** an ancestor of the
  p95 candidate; canonical ELF provenance is tied to `5ad3c14a` whose
  `src/scripts/cmake` trees equal the candidate's. I verified canonical
  bytes/hashes on agent-30, not by re-downloading the public gofile link.

### 4. 15 p85 blocker closure table (my independent assessment)

Classification is against observed outputs on `4bf6eace`/`2c594d42` plus the
verified canonical artifact; the fresh `release_gate` itself still returns
`BLOCKED` and reports 18/19 current blockers (including new/changed ones).

| Blocker | Component | Status | Basis (observed) |
| --- | --- | --- | --- |
| P85-B01 | release_artifacts | PARTIAL | Canonical v2.1 PKG `c1d9a22a` verified (a30 bytes, 3/3 boot pins, clean ELF/eboot, 38/38 crash closure); tag `ps4-fake-pkg-v2.1`=`35e15dee` exists. Fresh gate remains BLOCKED fail-closed (no live re-download in refresh; tag lineage not on candidate tree). |
| P85-B02 | release_artifacts | OPEN | Console gates 0 PASS / 12 PENDING / 0 FAIL (fresh `release_gate` + truth gate). No PS4 hardware evidence. |
| P85-B03 | parity_original | PARTIAL | Parity tool/manifest now present and 3 original goldens exist, but fresh parity gate rc=1 and p89 `ORIGINAL_PARITY_GAP`: 0/6 exact, 0/6 runtime, 0/6 semantic, 0 port screenshots vs 66 original. |
| P85-B04 | parity_original | CLOSED | `parity_tool_present=true`, `manifest_present=true` on candidate; original cache present on a48/a30 and original comparison PASS 6/6 (85/85 mp4 matched). |
| P85-B05 | no_placeholder | CLOSED | Fresh strict scan rc=0 PASS: 0 findings / 0 blockers / 0 warnings, rules 0/10, 292 files. |
| P85-B06 | p28_runtime | CLOSED | `reports/tasks/p28.md` present on candidate tree; p28 runtime audit 5/6 checks ok (was WIP/no report at p85). |
| P85-B07 | p28_runtime | CLOSED | `ps4_entry.cpp` references `RuntimeEngine` and binds `AppTelemetry/attachTelemetry/finishStateTelemetry`; `test_runtime_engine.cpp` + `test_runtime_real_flow.cpp` present. New narrower blocker: `entry_has_console_command_support` tokens missing. |
| P85-B08 | p28_runtime | CLOSED | Runtime modules present in candidate tree: `src/ps4_app/runtime_engine.*`, `src/runtime/bcs_runtime.*`, `src/save/.../bcs_save.*`, `src/render/ps4/gnm_scene3d.*`; entry wired. |
| P85-B09 | p28_runtime | CLOSED | `runtime_engine.h/.cpp` and `docs/ps4/runtime_entry_v2.md` (14,105 B, `missing_states=[]`) present; host runtime tests present. |
| P85-B10 | p30_release | PARTIAL | `reports/tasks/p30.md` present; reference bundle verify 37/37 rc=0; canonical v2.1 PKG verified separately. Fresh gate still BLOCKED (3 blockers: console PENDING, published artifact not re-verified in refresh, v2.1 repack fail-closed). |
| P85-B11 | p30_release | PARTIAL | p30 report + `analysis/bundle_v2/reference.json` on candidate branch; fresh blocker is artifact/console rather than "agent-4/p30 unmerged", but `origin/main` still lacks wave-5 integration and published final-runtime evidence is not on the candidate line. |
| P85-B12 | docs_claims | OPEN | 0/12 console gates PASS (12 PENDING); no PS4 hardware evidence. |
| P85-B13 | docs_claims | PARTIAL | Candidate branch has reconciled docs and `doc_audit_agent8` rc=0 (structure/links/gaps consistent) but `wave5_deliverables_merged_on_tree=false`; `origin/main` still carries stale wave-4 claims. |
| P85-B14 | docs_claims | PARTIAL | `reconcile_release_gaps_agent11` rc=0: 66 items → 37 partially addressed, 7 still open, 9 resolved on branch, 6 hardware pending, 7 documented limitation; fresh docs blocker still cites 66 open gaps / 11 partial subsystems on audited tree. |
| P85-B15 | docs_claims | PARTIAL | Strict no-placeholder criterion now PASS (B05); original-vs-port parity still unmet (B03) and console pending. |

Counts: **6 CLOSED / 7 PARTIAL / 2 OPEN** (15 total). Note `origin/main` still
has no wave-5 integration; `ps4-fake-pkg-v2.1` tag and canonical artifact live
outside the candidate lineage.

## Changes

On branch `agent-48/help-p95` (additive only; no owner files edited):

- `tools/ps4/p95/agent48/crash_closure_agent48.py` (new, 35,682 B, sha256
  `76d495b451fb0cde57a1e5c366d7cca45c227b9104094926c2853790611f9a1e`):
  stdlib-only fail-closed verifier covering package invariants, boot pins,
  manifest/movie/digest checks, ELF/eboot hygiene, interim-vs-final diff,
  boot-slice runs and optional A→D matrix, plus original-game comparison
  (`--original-only`, `--original-movies`). Uses only `--cli` and explicit
  roots; no game bytes committed.
- `analysis/release_gate/p95_agent48/` (new, ~2.0 MB evidence): `README.md`
  with commands/hashes; `2c594d42/` exact gate outputs on newest tip;
  `4bf6eace/` exact outputs on deep-verified candidate; `a900566a/` baseline
  outputs; `refreshed_final_4bf6eace/` full 44-file refreshed
  `analysis/release_gate/final` bundle from my clean-worktree refresh;
  `crash_closure_a48.json` (38/38), `crash_closure_original_a48.json` (6/6),
  `crash_closure_a30_stdout.txt`, `orig_movies_extract.json` (metadata only),
  `a30_out_hashes.json`, `a30_SHA256SUMS.txt`,
  `regression_393df311_unittest.txt`, `regression_393df311_static.txt`.
- `reports/helpers/p95-agent-48.md` — this report.

## Verification

- Fresh refresh on `4bf6eace`:
  `python tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/final --build-dir D:\p95_a48\build4bf --tree-label "p95 candidate 4bf6eace helper-a48 fresh refresh 2027-01-01"`
  → `REFRESHED`, 44 evidence files, tree
  `head=4bf6eace09bed2e67c4a5e47717a58f98bb63a49 dirty_at_start=False`.
- Exact gates on `4bf6eace` (`D:\p95_a48\wt4bf`, outputs in `4bf6eace/`):
  `release_gate.py` rc=2 BLOCKED 18 blockers; `release_truth_gate.py` rc=3
  (0 truth errors, selftest 116/116); `check_wave5_no_placeholders.py --strict`
  rc=0 PASS 0 findings / 292 files; `verify_p30_release.py` rc=0 37/37;
  `ctest --test-dir D:\p95_a48\build4bf -C Release` rc=0 198/198.
- Exact gates on `2c594d42` (`D:\p95_a48\wt2c5`, committed bundle; outputs in
  `2c594d42/`): `release_gate.py` rc=2 BLOCKED 19 blockers, 0/12 console
  PASS; `release_truth_gate.py` rc=3 pending 12/12 (0 errors); placeholders
  rc=0 PASS; `verify_p30_release.py` rc=0 37/37.
- 393df311 regression rerun (`D:\p95_a48\wt393`):
  `python -m unittest tests.assets.test_compile_gameplay_data -v` rc=1,
  22 tests, 4 failures; static pin check logged. On `4bf6eace` same test
  22/22 OK.
- Crash closure on agent-30 (a30 copies of canonical/interim bytes):
  `p95_crash_closure_agent48.py` → `verdict=PASS checks=38 failed=0`;
  original-only run on a48 → `verdict=PASS checks=6 failed=0`.
  Evidence hashes: `crash_closure_a48.json`
  `1ed60df49c773ff0c8e05b2ead8c4dac08f6f56650b897ae13cd4dc21f80e3b8`;
  `crash_closure_original_a48.json`
  `fcf37578b99d7d2df1c086264eb89e803b981c953321a31e90c3cc991ce80264`.
- Canonical `out/` hashes on agent-30 (21 files, `a30_out_hashes.json`):
  PKG `c1d9a22a...` 2,784,952,320 B; ELF `a1b86d9f...` 8,561,560 B; eboot
  `38ff5b9e...` 6,904,240 B; `SHA256SUMS.txt` on a30 has 17 entries
  (transcribed `a30_SHA256SUMS.txt`; line endings not byte-verified against
  remote, file list verified by hash).

## Handoff / Next steps

1. **Owner (agent-2)**: commit a fresh `analysis/release_gate/final_verdict.json`
   generated by `release_gate.py` on the next tip so it matches committed
   `analysis/release_gate/final/components.json` (currently still the p85
   snapshot, 15 blockers/tree `df88f5dd`); update `reports/tasks/p95.md` with
   actual refreshed outputs (currently unchanged 9,759 B draft).
2. **Owner/agents**: fix p34 committed source hash pin
   (`analysis/perf/p34_ps4_build_evidence.json` `source.sha256` `80db1c7b...`
   → current `src/render/software_backend.cpp` `7179a4b9...`) so p34 python
   47/47; rerun `p31` with adequate timeout (my refresh passed, committed
   bundle hit 300 s timeout on `test:p31_added_tests`); wire
   `console-commands-check`/`simulate-fatal` tokens into `ps4_entry.cpp`.
3. **Hygiene/validate_repo**: strip UTF-8 BOM from
   `analysis/parity/p89_live_capture_a34/run_config.json` (fixes
   `json-files`, `asset-pipeline-gate`, `asset-pipeline-unittest`); refresh
   placeholder baseline; fix `ui-recovery-validate` golden mismatch and
   parity-harness failures; clean repo-hygiene history/fixture pins and
   `third_party/stb/stb_image.h` ios-reference fixture.
4. **Parity/p29/docs**: close p89 `ORIGINAL_PARITY_GAP` (0/6) and p29
   `docs_stale_contract`; reconcile `docs_claims` blockers and merge wave-5
   branch to `main` only after review.
5. **Console**: run the canonical `c1d9a22a` package (or a newer clean rebuild
   with OpenH264 decision) on physical PS4 hardware to confirm the crash is
   gone and collect the 12 sign-off gates; keep verdict BLOCKED until
   `release_gate.py` exits 0 and 12/12 console gates PASS.

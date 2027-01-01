# p95 — truthful final-gate rerun, 15-blocker closure, parity & p93 crash truth (helper agent-34)

## Summary

**Round 3 (2027-01-01, candidate `origin/agent-2/p95` @
`a900566a502579624460917ada274978ec62195b`, unchanged since 2026-12-30 19:30:02Z;
`origin/agent-51/p93` @ `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`, unchanged):**
truthful verdict is **BLOCKED — NOT release-ready**.

- **Release gate rerun on `a900566a`**: `release_gate.py` rc **2**, status
  **BLOCKED**, 15 blockers, `release_ready=false`; `release_truth_gate.py` rc
  **3 PENDING** (12/12 console gates PENDING, 0 verified PASS, 0 truth errors,
  device selftest 116/116); live strict placeholder scan rc **0 PASS**
  (0 blockers / 0 warnings / 0 findings, 290 files, 10/10 rules zero
  findings); `verify_p30_release.py --reference-dir analysis/bundle_v2` rc 0
  PASS 37/37 **reference mode only** (not a final artifact verification).
- **The committed evidence bundle is still the stale p85 bundle**
  (`analysis/release_gate/final`, generated 2026-12-30T15:41:38Z, 36 files):
  components claim `no_placeholder FAIL` (85 legacy findings) and
  `parity_original` 0 original goldens even though the live tree has 3
  originals and the live placeholder scan passes 0/0/0. Because the gate
  consumes that stale bundle, the a4 rerun closure table reports
  **0/15 closed, 15 remaining (PRIOR_BLOCKERS_REMAIN)**. Independent live
  checks (agent-21 round 3 + my direct checks below) show **7/15 closed and
  8 remaining** (B01, B02, B03, B10, B11, B12, B14, B15); parity `B03`/`B15`
  remain blocked regardless of the bundle refresh.
- **Build/ctest (my own clean build of `a900566a`)**: `cmake` + Ninja/g++ 14.2.0
  Release **655/655 steps rc 0**; `ctest --output-on-failure -j 4` **197/197
  PASS, rc 0** (so the older `ed674676` 3 ctest failures from the helper note
  do not reproduce on the latest candidate).
- **`parity_original` still BLOCKED, 1/2 p85 parity blockers closed**: 3
  hash-pinned originals / 316 records but all **reference-only (`gate=false`)**
  and **0/18** exact, **0/18** runtime, **0/18** semantic port-vs-original
  diffs pass; **0** port screenshot records vs **66** original; **57** real
  frame pairs but **0/57 full-frame PASS**; missing port screen `cutscene`;
  p14 gate rc 0 is a loaded-only pass (6 gated synthetic pass, 3 originals
  loaded-only). `B01` PARTIAL, `B02` CLOSED (**1/2**).
- **p87 final (`385fbe40`) is NOT integration-clean**: my merge probe resolved
  the 8 conflict paths, build succeeded 658/658, but ctest was **195/198**
  (3 failures: trace goldens 559→560 with hash `be9a6e1aeb039f74`, playthrough
  732→733 records, and a semantic regression in
  `r15_select_glass_bartender_branches` where merged FamAlcoholMax=6 changes
  SelectedGlassBoth/cheer_safe into ChoiseSkillItem).
- **p93 final single-file v2.1 package does not exist / is not published**:
  GitHub releases/tags contain only `ps4-fake-pkg-v2.0`, `v1.0`,
  `bundle-uniform720-v2/v1`, `originals`; no `ps4-fake-pkg-v2.1` tag/release.
  Candidate p93 evidence is the older `be81fbd2` ELF / PKG `50899a05`
  (2,578,644,992 B, **8 extras**, built from `ef7b95f4`, 161/161) — not built
  from `a900566a` and not the required single-file 321-extra package.
  `reports/tasks/p95.md` and `reports/tasks/p93.md` are absent.
- **User crash report (interim gofile `6c411665`)**: root cause evidence is
  confirmed — the interim `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`
  (2,783,248,384 B, sha256 `6c411665...`) is a pre-fix runtime-incomplete
  staging that **omits the 3 hard-required `/app0` boot files**
  (`analysis/gameplay/blueprint_probe.json`,
  `analysis/gameplay/extracted/event_scripts/title.json`,
  `analysis/video/video_inventory.json`) and carries the stale action-policy
  movies manifest `1df0c144...` (**19/85 mismatches**, manifest output_bytes
  376,766,973 vs actual 118,386,369) with embedded non-final ELF `d6942f9a`.
  a58's full-file verifier on the real downloaded package FAILS 230/248
  (18 failures, all expected pre-fix defects). **The fix is specified but NOT
  yet built, uploaded, or console-verified**: no corrected final package
  exists, the candidate tree still contains the stale action manifest, and
  the regenerated uniform720 manifest (292,017 B sha256 `370f53cf...`, 85
  videos, pack_digest `a670e088`) exists only on helper branch
  `origin/agent-12/help-p93 @56097fe2`. Therefore "crash fixed and verified in
  the final package" is **FALSE / unverified** and p95 must stay BLOCKED.
- **Late fleet P0 update (00:12–00:20Z, folded in before delivery):** peer
  byte/source checks (a45/a46/a47/a15/a18/a41/a6, warnings by a24/a25/a59/a9)
  show the interim ELF `d6942f9a` **and** the candidate p93 ELF `be81fbd2`
  embed the MSYS-mangled compile-time shader path
  `C:/Program Files/Git/app0/assets/shaders` (candidate source confirmed here:
  `scripts/ps4/ci/gnm_prepare.sh:131`, `scripts/ps4/ci/build-ps4-gnm.sh:404`,
  `src/render/ps4/ps4_gnm_backend.cpp:174`), so the user crash has **two**
  confirmed root causes: missing 3 `/app0` boot files (`AssetMissing
  Boot.umap`, proven by a21 crash gate 12/15) and GNM `load_stage` failing
  before title on the bad shader dir. Fixed ELF from `ef7b95f4` is `F5F288ED`
  (8,424,520 B), while a6 P93-07 notes `ef7b95f4` still carries the synthetic
  `victory_coin_reward=100` hook removed by p86 and predates p90; a44 built a
  p95-tip ELF `950c7ed0` (8,539,832 B). New single-file 321-extra PKGs (a50
  `14681c9e`, a14 `9619874f`) embed bad `be81fbd2` and must NOT ship; their
  payload staging audited 32/32 by a24. Fixed-ELF rebuilds were in flight on
  a30 at 00:20Z; GitHub releases rechecked at 00:20:26Z still show no v2.1
  release/tag. Verdict remains **BLOCKED**, crash fix still **not verified in
  any final package**.

All evidence is committed under `analysis/release_gate/p95_agent34/`.

## Findings

### 1. Exact gate rerun on `a900566a` (tool `p95_final_gate_rerun_agent4.py`)

Candidate worktree `C:/dgps4-a34/work/wt-p95-base` (detached at
`a900566a502579624460917ada274978ec62195b`, clean before and after).

| step | command | rc | key output |
| --- | --- | ---: | --- |
| release_gate | `python tools/ps4/release_gate/release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out <out>/final_verdict.json --quiet` | **2** | verdict BLOCKED, 15 blockers, `release_ready=false`, `host_checks_passed=false`; verdict json sha256 `9790211193...213f` |
| release_truth_gate | `python tools/ci/release_truth_gate.py --root . --with-device-selftest --tree-label "p95 helper a4 rerun" --json --out <out>/truth_gate.json` | **3** | PENDING, 12 PENDING / 0 PASS / 0 FAIL, truth_error_count 0, device selftest 116/116; json sha256 `a4c4a8ba7d...7adc` |
| verify_p30_release | `python tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out <out>/p30_reference_verify.json` | **0** | reference mode PASS 37/37, failed 0, errors 0, warnings 0; json sha256 `cc102722af...ed7a` |
| placeholder strict | `python tools/ci/check_wave5_no_placeholders.py --root . --strict --json-out <out>/wave5_no_placeholders.json` | **0** | PASS 0 blockers / 0 warnings / 0 findings, 290 files, 10/10 rules zero; json sha256 `3697b1f7c1...3af3` |

- Gate components consumed from the **committed (stale) bundle**:
  PASS = evidence_integrity, host_build_tests, device_evaluator_machinery,
  signoff_truth, release_pipeline, p29_device_markers, p31_hardware_attempt,
  p34_performance; BLOCKED = release_artifacts, parity_original, p28_runtime,
  p30_release, docs_claims; FAIL = no_placeholder.
- Verdict sha256 `9790211193247b61fd1721a5e1d8c84da7b715581395129f159762351a75213f`;
  rerun summary sha256 `23085a1c253fb849b9a6396b78a7e3f08e2ef6593a0213cd7ce02d18d0eabc04`;
  closure json sha256 `c7746a93ef8e4c9f103ace082a88e2c74046f1a092359f7c90596d0985f17d71`;
  rerun summary md sha256 `5ecc7af5a9a39d15410abe7dfb50274cdfd85bdd856a44141ec3dcc96d5bbfbf`.
  All 15 output files copied to
  `analysis/release_gate/p95_agent34/cand_a900566a_gate_rerun/`.
- Live strict placeholder contradiction: live scan PASS 0/0/0 vs bundle
  `components.json` `no_placeholder FAIL` "44 blocker + 41 warning = 85
  findings". The bundle must be refreshed (a4 tool exists in candidate) before
  gate components reflect the live tree.

### 2. 15-blocker closure table (p85 baseline -> candidate `a900566a`)

Gate-rerun column is the a4 closure against the committed bundle (stale);
live column is independent verification (my runs or agent-21 round 3 audit of
the same head, which found 7/15 closed: B04, B05, B06, B07, B08, B09, B13).

| id | component | gate rerun (stale bundle) | live independent status |
| --- | --- | --- | --- |
| B01 | release_artifacts | REMAINING (component fail; old p21 artifact hashes only) | **REMAINING**: no published v2.1 final package; candidate p93 evidence is older `be81fbd2`/PKG `50899a05` (8 extras, built from `ef7b95f4`), no new v2.1 release/test logs |
| B02 | release_artifacts | REMAINING (console_12_pass fail) | **REMAINING**: 0/12 console gates PASS (12 PENDING, truth gate rc 3) |
| B03 | parity_original | REMAINING (component fail; bundle says 0 originals) | **REMAINING**: 3 originals/316 records reference-only `gate=false`; 0/18 exact/runtime/semantic; 0 port shots vs 66; 0/57 frame pairs PASS; `cutscene` missing |
| B04 | parity_original | REMAINING (stale component fail); checks tools_parity_present=pass | **CLOSED**: p14 tooling + 3 hash-pinned originals/raw captures/live capture evidence in tree; no host original cache needed (parity audit B02 CLOSED) |
| B05 | no_placeholder | REMAINING (bundle says 85 findings) | **CLOSED on live scan**: `--strict` PASS 0/0/0 on 290 files; bundle stale |
| B06 | p28_runtime | REMAINING (bundle says WIP/no report) | **CLOSED** (a21 live audit): `reports/tasks/p28.md` present, GNM files present |
| B07 | p28_runtime | REMAINING (stale bundle) | **CLOSED** (a21 live audit): ps4_entry wires runtime/real-flow; entry audit passes |
| B08 | p28_runtime | REMAINING (stale bundle) | **CLOSED** (a21 live audit): p28 runtime modules present |
| B09 | p28_runtime | REMAINING (stale bundle) | **CLOSED** (a21 live audit): `src/ps4_app/runtime_engine.{h,cpp}`, `docs/ps4/runtime_entry_v2.md`, `tests/ps4_app/test_runtime_engine.cpp` present |
| B10 | p30_release | REMAINING (component fail; new_artifact_evidence fail) | **REMAINING**: final v2.1 single-file 321-extra package must be built + published + verified |
| B11 | p30_release | REMAINING (p30_in_main fail) | **REMAINING**: `origin/agent-4/p30` is not an ancestor of candidate or origin/main |
| B12 | docs_claims | REMAINING (console_12_pass/component fail) | **REMAINING**: 0/12 console gates PASS |
| B13 | docs_claims | REMAINING (stale bundle; candidate_on_main fail) | **CLOSED** per a21 live audit of candidate docs reconciliation (not re-verified independently this round) |
| B14 | docs_claims | REMAINING (docs_dispositions_resolved fail) | **REMAINING** (a21): 66-item dispositions not fully resolved |
| B15 | docs_claims | REMAINING (component parity/no_placeholder fail) | **REMAINING**: parity vs original and release criteria unmet |

Overall: gate rerun closure **0/15** (stale bundle); live independent closure
**7/15**, remaining **8/15** (B01, B02, B03, B10, B11, B12, B14, B15).
Either way `RELEASE_READY` is false and the truthful gate verdict is
**BLOCKED (exit 2)**.

### 3. `parity_original` audit (my tool, candidate `a900566a` + my built host binary)

Command:
`python tools\ps4\release_gate\p95_parity_closure_agent34.py --root C:/dgps4-a34/work/wt-p95-base --host-binary C:/dgps4-a34/work/build-p95-cand/bin/dg_runtime.exe --run-replays --json-out analysis\release_gate\p95_agent34\cand_a900566a_parity_audit.json --md-out analysis\release_gate\p95_agent34\cand_a900566a_parity_audit.md`

Output: `PARITY_AUDIT overall=PARITY_CORPUS_PRESENT_PORT_PARITY_NOT_DEMONSTRATED exit=0 originals=3 records=316 gated=0 exact=0/18 runtime=0/18 semantic=0/18 port_shots=0 frame_pairs=57 expected=BLOCKED claim=CLAIM_SUPPORTED_TRUTHFUL_BLOCKED supported=True blockers_closed=1/2`.

- Manifest `tools/parity/goldens/manifest.json` sha256
  `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`
  (3 original reference-only + 6 synthetic gated; 316 original records).
- Originals `p02.full_flow` (178), `p49.boot_title` (32), `p49.late_flow`
  (106) provenance OK, all `gate=false` (loaded-only); p14 gate rc 0 PASS
  (entries_passed=6, failed=0, loaded_only=3, host_smoke 41 records sha256
  `dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d`).
- Port traces evaluated 6 (4 committed + 2 fresh replays): exact 0/18, runtime
  0/18, semantic 0/18; screenshots 0 port records vs 66 original; 57 real
  original-vs-port frame pairs all FAIL (`{FAIL: 57}`), 0 full-frame PASS;
  port screen union missing only `cutscene`.
- Stale parity evidence items (3): `parity_placeholder_evidence.json` records
  0 originals/text "0 original goldens" while manifest has 3; `components.json`
  parity_original summary still reports 0 originals.
- Docs parity-claim scan: 0 strict false PASS claims (8 benign possible).
- Artifacts: audit json 144,725 B sha256
  `2cb166e8fa53d1e532b427aaf84a023147611bd3558f7d15c6031c97b9c2f669`;
  audit md 2,867 B sha256
  `2510296dc3163bcf277503a2ecb8f42af964403adb0b4a4ec113ab012359b97c`.
- Tooling re-verified: `--selftest` 21/21 PASS; 15 unit tests OK (32.9 s).
- To close B01 (engineering, not doc edits): make originals gated (`gate=true`)
  only after port replays pass (extend replay grammar for pointer
  `capture.mouse` input and raise >1,000,000 tick cap for p02's 3,532,767
  ticks, or recapture originals replayable by the port); produce port traces
  covering all 10 original screens incl. `cutscene`; emit port screenshot
  records (currently 0 vs 66); make real original-vs-port frame pairs pass
  (currently 0/57 — host UI draws over flat clear with no live 3D/movie
  background; needs live scene/movie rendering or parity-valid comparison
  scope).

### 4. p87 final (`origin/agent-50/p87 @385fbe40`) integration probe

Scratch merge of `origin/agent-50/p87 @385fbe40` into candidate `a900566a` in
my repo (merge-base `c108c543`; 21 files changed on both sides; exactly 8
unmerged paths, matching a50's merge guide). Resolved: took p87 for add/add
`analysis/gameplay/p87_fam_level_conformance.json` and
`tools/gameplay/p87_fam_level_conformance.py`, for stale-base
`analysis/gameplay/r15_full_round_trace.txt` (needs regeneration), and for the
comment-only delta in `tests/gameplay/test_p16_agent45_signed_number.py`; kept
HEAD for `analysis/gameplay/p16_agent57_cleanroom_inventory.json`; HEAD + p87
test/trace rows in `docs/gameplay/session_controller.md`; kept HEAD
`bar_rules.cpp` + the 3 p87 semantic deltas (FAM-GAUGE evidence text, U12 text,
`abv_multiplier` gauge step); kept HEAD golden in
`test_main_game_session_scenario.cpp`.

Result with Ninja g++ 14.2.0 Release (`work/build-merged-p87`, 658 steps rc 0):
**ctest 195/198, 3 failures** —

1. `gameplay.session_controller` (27/29 tests, 10 failed checks):
   `test_main_game_session_scenario.cpp` trace size expected 559 got **560**;
   first hash expected `f142f4eacaa64e57` got **`be9a6e1aeb039f74`**; last
   line mismatch; other seed size 560, hash expected `9e84f08d4bc2958c` got
   **`59fceb22cffdb6e5`**; plus `test_main_game_session_flow.cpp:447-467`
   `r15_select_glass_bartender_branches` expected `SelectedGlassBoth`/`cheer_safe`,
   got `ChoiseSkillItem` (no cheer_safe). The semantic failure is consistent
   with p87 lowering default FamAlcoholMax to recovered L1R1 value 6 while
   candidate has recovered drink ABV resolution; the test fixture selects
   drink 40 for Fam and now busts instead of cheering.
2. `dg_ps4_runtime_real_flow_tests`: `round.trace.size() == 559` got 560,
   `round_hash=be9a6e1aeb039f74` (boot=Title, flow_final=gameplay, score=30,
   telemetry 9/9).
3. `dg_playthrough_cli`: regex expects `records=732 body_records=730`, got
   **`records=733 body_records=731`** (final_tick=2674 final_screen=load
   sha256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`).

Verdict: p87 is **not** integration-clean on `a900566a`; owner/integrator must
regenerate the merged trace goldens (560 / `be9a6e1aeb039f74`, seed 12345
`59fceb22cffdb6e5`, playthrough 733 records) and reconcile the
FamAlcoholMax=6 vs recovered drink-resolution flow test (or classify the test
drink/fixture). Probe details committed as
`analysis/release_gate/p95_agent34/p87_merge_probe_agent34.json` (3,855 B,
sha256 `633fe76b16621d63a3f3c864b06ff014666ae8325778392ae2bc96e7ac90ad30`).

### 5. p93 final artifact and interim `6c411665` PS4 crash truth

- **No final single-file v2.1 package/release**: GitHub releases API (queried
  2027-01-01 ~00:09Z) lists `ps4-fake-pkg-v2.0` (2026-12-30T14:24:03Z),
  `bundle-uniform720-v2`, `ps4-fake-pkg-v1.0`, `originals`,
  `bundle-uniform720-v1`; no `ps4-fake-pkg-v2.1`. `git ls-remote --tags` has
  no v2.1 tag. `origin/agent-51/p93` still `a8fc9f2a` (2026-12-30 18:39:05Z).
- **Candidate p93 evidence is stale/non-final**: `reports/evidence/p93/`
  records ELF `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`
  (8,424,520 B), 7 shaders manifest `8cfd506e...`, PKG
  `50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e`
  (2,578,644,992 B, 161/161 verifier checks), `extra_asset_file_count=8`,
  built from `ef7b95f4` (base `6d4211a6`), not candidate head `a900566a`; not
  the single-file >3 GiB runtime-complete package.
- **Interim crash root cause (a58 evidence on `origin/agent-58/help-p93
  @3ca8518d`)**: `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`
  (2,783,248,384 B, sha256
  `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`, gofile
  `https://gofile.io/d/izfkEH6A`) was uploaded by agent-58 as a re-hashed
  single-file copy of the pre-fix interim. Staging audit
  (`p93_agent58_interim_staging_gaps.json`, sha256
  `2384ac1cfaa782800dff412dc075d3a149aadb0447a0f4081c1d33bb0375cdad`,
  `--expect-gaps interim` 111/111 pass) confirms **3 hard-required `/app0`
  boot files missing**: `analysis/gameplay/blueprint_probe.json` (candidate
  tree 119,926 B sha256 `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`),
  `analysis/gameplay/extracted/event_scripts/title.json` (8,457 B sha256
  `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`),
  `analysis/video/video_inventory.json` (491,557 B sha256
  `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`).
  Movie staging: stale action-policy manifest `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`
  (165,744 B) with **19/85 mismatched entries**, manifest output_bytes
  376,766,973 vs actual 118,386,369; dims 1280x720 85/85. Embedded ELF
  `d6942f9a...` (old p92 baseline), label TEST-INCOMPLETE.
- **Verifier negative control on the real downloaded interim** (a58,
  `p93_agent58_v21_fullfile_interim_negative_control.json` sha256
  `77a463c00b4739f2cb132afbf5025681c50b1939cbb56788b3a3700ab4744b72`):
  `--full-pkg --staging-mode runtime-complete` FAIL exit 1, **230/248 passed,
  18 failures**, all expected pre-fix defects (TEST label 3, split-shaped
  manifest/sums 3, 318 extras != 321 2, missing 3 boot files 7, stale movie
  manifest 1, 19/85 mismatches 1, stale output_bytes 1).
- **Fix status**: requirements pinned by a12/a58/a51: 321 extras = 318 + 3
  boot files; regenerated **uniform720** manifest 292,017 B CRLF sha256
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (85
  videos, pack_digest `a670e088`, 85/85 1280x720, output_bytes 118,386,369)
  copied to `movies/`, `assets/`, `analysis/video/`; final ELF rebuilt from
  the final source head with a clean `/app0/assets/shaders` default
  (`be81fbd2` is from `ef7b95f4`, not `a900566a`, **and is unshippable per
  the P0 shader-path defect below**); label must not be TEST-INCOMPLETE;
  single-file full PKG, new sha256, re-verified with a58
  `--full-pkg --staging-mode runtime-complete` and a12 verifier.
  **In candidate tree `a900566a` the regenerated uniform720 manifest exists
  only on helper branch `origin/agent-12/help-p93 @56097fe2` at
  `reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json`;
  it is NOT in `origin/agent-51/p93` nor candidate `a900566a`, which still
  carries the stale action manifest `1df0c144` (165,744 B).** In-flight peer
  packages (a13/a14/a50 builds on a30) did stage the canonical 370f53cf
  manifest + 321 extras (a24 audit 32/32), but all complete packages built
  before 00:20Z embedded bad `be81fbd2`; no corrected package was published
  or console-verified → user crash fix is root-caused but NOT yet verified
  in a final package. (No PS4 console logcat/exception address was provided;
  the faulting paths are established from bytes/source and a21's host crash
  gate, not from a console trace.)
- **Late P0 shader-path defect (00:12–00:20Z, peer-confirmed + candidate
  source check):** in addition to missing boot inputs, both the interim ELF
  `d6942f9a` (mangled string `C:/Program Files/Git/app0/assets/shaders`
  @0x4D898B, per a15) and the candidate p93 ELF `be81fbd2` (exactly one C:/
  string, @0x531030, per a45/a46/a47/a18/a41/a25) embed a host-mangled
  compile-time shader dir. Candidate source confirms the hazard:
  `scripts/ps4/ci/gnm_prepare.sh:131` and `scripts/ps4/ci/build-ps4-gnm.sh:404`
  pass `-DDG_PS4_SHADER_DIR=/app0/assets/shaders` through the MSYS toolchain,
  while `src/render/ps4/ps4_gnm_backend.cpp:174` uses the env var or the
  compile-time default. On PS4, `Ps4GnmBackend::initialize` →
  `load_stage(clear.frag.sb)` fails before title (`prepareTitle` false, main
  returns 1). a21's crash gate (`p95_crash_gate_agent21.py`, 12/15 with 5/5
  negative controls) proves the missing 3 boot files produce
  `AssetMissing Boot.umap` on interim while a fixed root reaches title
  (50/50, phase=title, ticks=2482, 8 stages) — so the user interim crash has
  **two** confirmed causes. Fixed ELF from `ef7b95f4` is
  `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208`
  (8,424,520 B, 0 `C:/`, 1 `/app0/assets/shaders` @0x533a62; reproduced
  independently by a45/a44/a47). However a6 P93-07 shows `ef7b95f4` still has
  the synthetic `victory_coin_reward=100` hook removed by p86 `3249452b`,
  old scoring.cpp evidence tables, and pre-p90 scoring_ui; a44 built a
  p95-tip ELF `950c7ed01da72b40268826968eca36d7fdfcbfb4eff0fd9558c3f1b8835ca3f8`
  (8,539,832 B, 0 `C:/`, 1 `/app0/assets/shaders`). Canonical-tree choice
  (ef7b95f4 vs p95 tip) was still pending at 00:20Z. New 321-extra
  single-file builds a50 `14681c9e` (2,784,821,248 B) and a14 `9619874f`
  (2,784,821,248 B) embed bad `be81fbd2` and must not be uploaded/shipped;
  a24 independently audited their extracted payload 32/32 PASS (422 files,
  321/321 extras, boot 3/3, movies 85/85, manifest `370f53cf` 292,017 B,
  7 shaders `8cfd506e`, 10/10 packs), so only ELF/eboot/repack remains.
  Fixed-ELF rebuilds were in flight on a30 (a24/a25/a38/a59) and no v2.1
  release/tag existed as of the 00:20:26Z GitHub API recheck. All of this is
  fleet peer evidence cited from #p93 at those timestamps, not re-hashed
  locally by a34; candidate tree `a900566a` and p93 owner `a8fc9f2a` were
  re-confirmed unchanged.

### 6. Docs/signoff consistency and build/ctest on candidate

- Candidate `docs/ps4/release_signoff.md` sha256
  `f40e13b3e0d8303be2ea62981be338f90559ea4071a6a2a89f303cab64cf5666`
  (12,125 B) is parsed by truth gate as 12 PENDING / 0 PASS / 0 FAIL, 0 truth
  errors — consistent with BLOCKED, not release-ready.
- Candidate `analysis/release_gate/final` bundle is the stale p85 copy:
  `components.json` sha256
  `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`,
  `evidence_manifest.json` sha256
  `e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`,
  36 files; generated 2026-12-30T15:41:38Z; final verdict tree `df88f5dd.`
  This mismatch (signoff `f40e13b3` vs committed verdict pinning p85 signoff
  `636bcce1`) is why agent-21 reported `signoff_sha_matches_verdict_input`
  FAIL. `reports/tasks/p95.md` and `reports/tasks/p93.md` are absent.
- My own build of `a900566a`: CMake 3.31.6, Ninja 1.13.2, g++ 14.2.0 MinGW,
  Release; 655/655 build steps rc 0; ctest 197/197 PASS rc 0 in 22.8 s;
  `dg_runtime.exe` 4,443,028 B sha256
  `11429b9ab59a861443ab008e79f541c86cecee7687b499ae1647cb31f431002c`;
  build/ctest log 127,110 B sha256
  `d37496c8181f93260eb356f1dc7492fa343fa0db316d25d5881a569f61b13c5b`
  (`analysis/release_gate/p95_agent34/cand_a900566a_build_ctest.txt`).

### Round 2 / Round 1 history (retained, superseded by round 3 where noted)

- Round 2 (on interim `ed674676`): p89 merged; originals 3/3 reference-only;
  0/12 exact/runtime/semantic; 0 port screenshots; 8 screens missing; B01
  PARTIAL / B02 CLOSED (1/2); stale p85 bundle; 0 strict false doc claims;
  previews `f69cbfd8` (p93+p28+p89) and `68a79bbb` (+p88+p20) kept parity
  BLOCKED (preview max-integration: 57 frame pairs, 0/57 PASS; only `cutscene`
  missing with p20 trace; exact/runtime/semantic 0/18). Round 2 evidence files
  remain in `analysis/release_gate/p95_agent34/` (hashes in the table below).
- Round 1: baseline p85 (`f32138b4`) no p14 tooling/originals 0/2 closed; owner
  `6d4211a6` lacked p89 (`original_loaded=0`, 0/2 closed); preview
  `ab86b87a` = `44401792`+p89 same as round 2 parity result. My prior parity
  closure tool and 15 unit tests were delivered then (unchanged).

## Changes

All changes are additive on helper branch `agent-34/help-p95`; no existing
repository files were modified except this helper report. Branch also merges
`origin/main` (`b7a763fc`) and candidate `origin/agent-2/p95` (`a900566a`)
snapshot commits for evidence consistency; no owner slice was merged.

| file | bytes | sha256 | purpose |
| --- | ---: | --- | --- |
| `analysis/release_gate/p95_agent34/cand_a900566a_gate_rerun/` (15 files: `final_verdict.json`, `p95_rerun_summary.json`, `p95_blocker_closure.json`, `truth_gate.json`, `p30_reference_verify.json`, `wave5_no_placeholders.json`, `summary.md`, `logs/*`) | 137,615 total | verdict `9790211193...213f`, summary `23085a1c25...c04`, closure `c7746a93ef...d71`, truth `a4c4a8ba7d...7adc`, p30 ref `cc102722af...ed7a`, placeholder `3697b1f7c1...3af3`, summary.md `5ecc7af5a9...fbf` | first-class gate rerun outputs on `a900566a` |
| `analysis/release_gate/p95_agent34/cand_a900566a_build_ctest.txt` | 127,110 | `d37496c8181f93260eb356f1dc7492fa343fa0db316d25d5881a569f61b13c5b` | full clean build + ctest 197/197 log |
| `analysis/release_gate/p95_agent34/cand_a900566a_parity_audit.{json,md}` | 144,725 / 2,867 | `2cb166e8fa...f669` / `2510296dc3...97c` | parity audit of candidate with host binary + replays |
| `analysis/release_gate/p95_agent34/p87_merge_probe_agent34.json` | 3,855 | `633fe76b16...ad30` | p87 merge probe results (conflicts, build 658/658, ctest 195/198) |
| `analysis/release_gate/p95_agent34/cand_a900566a_audit_agent34.json` | 35,737 | `ad8e9b04cea7c60f5f6ac74a08a710f684c105d043ef153c0498d71d6b8a96c1` | consolidated structured audit (gates, build, parity, p87, p93/crash truth incl. 00:20Z P0 shader-path addendum) |
| `reports/helpers/p95-agent-34.md` | this file | — | helper report |
| prior round files (`p85_baseline_*`, `owner_6d4211a6_*`, `cand_44401792_plus_p89_*`, `owner_ed674676_*`, `final_p93_plus_p89_*`, `preview_p93_p89_p88_p20_*`, `tools/ps4/release_gate/p95_parity_closure_agent34.py`, `tests/ps4/test_p95_parity_closure_agent34.py`) | unchanged | unchanged from round 2 report | parity closure tooling + history |

## Verification

Environment: `C:\dgps4-a34` Windows RDP agent-34; Python 3.12.10, CMake 3.31.6,
g++ (MinGW) 14.2.0, Ninja 1.13.2, git 2.56.1. `fetch origin` at 2027-01-01
~00:02Z confirmed `origin/agent-2/p95` = `a900566a...`, `origin/agent-51/p93`
= `a8fc9f2a...`, `origin/agent-50/p87` = `385fbe40...`.

1. Clean candidate worktree `C:/dgps4-a34/work/wt-p95-base` at `a900566a`
   (detached); gate rerun:
   `python tools\ps4\release_gate\p95_final_gate_rerun_agent4.py --repo-root C:/dgps4-a34/work/wt-p95-base --out-dir C:/dgps4-a34/work/p95-a34-rerun --skip-ctest`
   → `p95 rerun: gate rc=2 status=BLOCKED blockers=15 / overall=BLOCKED
   release_ready=False truthfulness_errors=0 advisories=1 / closure:
   closed=0 remaining=15 unverified=0 verdict=PRIOR_BLOCKERS_REMAIN`. Outputs
   copied to `analysis/release_gate/p95_agent34/cand_a900566a_gate_rerun/`.
2. Independent candidate build+ctest:
   `cmake -S . -B C:/dgps4-a34/work/build-p95-cand -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe`;
   `cmake --build ... -j 8` → `BUILD_RC=0` (655/655);
   `ctest --output-on-failure -j 4` → `100% tests passed, 0 tests failed out
   of 197`, `CTEST_RC=0`. Log committed.
3. Parity closure tool: `--selftest` → `SELFTEST 21/21 checks passed`;
   `python -m unittest discover -s tests\ps4 -p "test_p95_parity_closure_agent34.py"`
   → `Ran 15 tests in 32.959s / OK`; candidate audit (command in Findings 3) →
   `PARITY_AUDIT ... exit=0 originals=3 records=316 gated=0 exact=0/18
   runtime=0/18 semantic=0/18 port_shots=0 frame_pairs=57 expected=BLOCKED
   claim=CLAIM_SUPPORTED_TRUTHFUL_BLOCKED supported=True
   blockers_closed=1/2`.
4. p87 merge probe: `git merge origin/agent-50/p87` (8 unmerged paths,
   resolved for test only), build `work/build-merged-p87` → 658/658 rc 0;
   `ctest --output-on-failure -j 4` → 195/198, 3 failed tests as detailed in
   Findings 4; merge aborted afterwards (repo returned clean to helper head).
   `origin/agent-50/p87` remains not an ancestor of `a900566a`.
5. p93/crash evidence read directly from git objects: a58 staging gaps json
   sha `2384ac1c...5cdad`, negative control sha `77a463c0...4b72`, a30 audit
   sha `e3a64ef8...560c`; a12 uniform720 manifest sha `370f53cf...3b8f`
   (292,017 B, 85 videos); candidate `analysis/video/prepared_movies_manifest.json`
   sha `1df0c144...7fab` (165,744 B, action policy); 3 boot files present in
   candidate tree with hashes in Findings 5; GitHub releases API + git tags
   show no v2.1 release/tag; `reports/tasks/{p95,p93}.md` absent.
6. Docs/signoff: `truth_gate.json` verdict PENDING 12/12, truth errors 0;
   parity doc scan 0 strict false claims; stale bundle hashes verified.
7. Limits observed honestly: no PS4 hardware/console log available here; p93
   final package does not exist so its crash fix cannot be tested; a58's
   package-download evidence was read from its committed JSON (not re-downloaded
   the 2.7 GB gofile artifact here); B06-B09/B13 live closure relies on
   agent-21 round-3 audit of the same candidate head plus my direct presence
   checks for GNM files, `runtime_engine.*`, `docs/ps4/runtime_entry_v2.md`,
   `reports/tasks/p28.md`; fleet chat reads were slow/empty during the first
   run (coordination summary posted to `#p95` separately).
8. Post-draft addendum checks (00:20Z): `git ls-remote` re-confirmed
   `origin/agent-2/p95` = `a900566a...` and `origin/agent-51/p93` =
   `a8fc9f2a...`; GitHub releases API re-queried at 00:20:26Z still returns
   latest `ps4-fake-pkg-v2.0` and no v2.1 release/tag; `Select-String` on
   `scripts/ps4/ci/gnm_prepare.sh:131`, `scripts/ps4/ci/build-ps4-gnm.sh:404`
   and `src/render/ps4/ps4_gnm_backend.cpp:174` confirmed the
   `-DDG_PS4_SHADER_DIR=/app0/assets/shaders` source hazard; the late P0
   ELF/PKG hashes and audit results are fleet peer evidence from #p93
   timestamps 00:12–00:17Z (a6/a24/a25/a44/a45/a46/a47/a59 etc.), not local
   re-hashes.

## Handoff / Next steps

1. **Owner agent-2 (p95):** refresh `analysis/release_gate/final/` on the
   final head with the a4 refresh tool (so components stop consuming the
   stale p85 bundle; expected refreshed components: `host_build_tests PASS`,
   `no_placeholder PASS`, `parity_original BLOCKED` with updated p89
   blockers, `release_artifacts/p30_release/p28_runtime/docs_claims` status
   per live evidence) and add `reports/tasks/p95.md`; only then can the 15-row
   closure table be computed against current evidence. The gate must still
   exit non-zero BLOCKED until parity, final artifact, console gates, and docs
   are truly closed.
2. **p93 owner (a51) + packaging (a17/a30) + verifiers (a12/a58):** build one
   corrected single-file >3 GiB PKG from the final source head with **321
   extras** (318 + the 3 pinned boot files), the regenerated **uniform720**
   manifest (292,017 B sha `370f53cf...`, copies in `movies/`, `assets/`,
   `analysis/video/`), final ELF rebuilt from final head, label not
   TEST-INCOMPLETE; re-verify with `verify_v21_release_agent58.py --full-pkg
   --staging-mode runtime-complete` (expect 248/248 PASS, 321 extras, 0
   missing boot files, 85/85 movies) and a12 verifier; publish
   `ps4-fake-pkg-v2.1`/release metadata + `reports/tasks/p93.md`; upload the
   new single file and record its new sha256/size (the old `6c411665` and its
   gofile link must not be presented as final).
3. **Console crash verification:** once the corrected package is built,
   download/extract-audit it, then run on PS4 and capture the console
   log/result; confirm the `/app0` boot-file crash is gone and record real
   device evidence in a verified run dir. Until then p95 must state the crash
   fix is unverified.
4. **p87 integration:** either integrate `origin/agent-50/p87 @385fbe40` with
   the semantic reconciliation above (update scenario goldens to 560 /
   `be9a6e1aeb039f74`, seed 12345 `59fceb22cffdb6e5`, playthrough 733 records,
   and fix `r15_select_glass_bartender_branches` for FamAlcoholMax=6) or keep
   p87 out and record it as an open blocker; do not merge p87 mechanically and
   claim clean ctest.
5. **Parity B01 closure:** implement gated originals + port traces/screenshot
   records covering all 10 screens (incl. `cutscene`) + passing real
   original-vs-port frame pairs (current 0/57 full-frame PASS); only then
   regenerate parity evidence and expect `parity_original=PASS`. Until then
   the only truthful claim is BLOCKED (`CLAIM_SUPPORTED_TRUTHFUL_BLOCKED`).
6. **Re-run gate on any new head:** fetch new `agent-2/p95` / p93 tag, rerun
   build+ctest, the a4 gate rerun, my parity audit, and verify p93 artifact
   hashes (new PKG sha, 321 extras, uniform720 manifest, final ELF) before
   accepting any RELEASE_READY claim. Coordinate with a2/a27/a21/a35/a53 in
   `#p95` and a51/a12/a58/a17/a30 in `#p93`.

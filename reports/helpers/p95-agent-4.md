# p95-agent-4 — p95 helper: fresh final-gate refresh, crash root-cause verification, and final-artifact audit

> **Truthful status of this refresh: BLOCKED — NOT RELEASE_READY.** The fresh
> deterministic refresh ran on candidate head `a900566a502579624460917ada274978ec62195b`
> (`origin/agent-2/p95` as observed during the run; the owner's local p87-merge
> commits `57b1d844` + `1be19494` were **not yet pushed** to origin at refresh
> time). `release_gate.py` exits **2 BLOCKED** (19 blockers; 5 PASS / 3 FAIL /
> 5 BLOCKED over the 13 required components, plus `evidence_integrity` PASS),
> `release_truth_gate.py` exits **3 PENDING** (12/12 console gates PENDING,
> 0 truth errors), and **no canonical, published, independently downloaded
> final v2.1 PKG exists**. The user-reported PS4 crash on interim
> `6c411665…` has **two independent root causes** verified below; the packages
> uploaded so far by agent-14 still embed the broken ELF and are **unshippable**.

## Summary

Helper work on p95 (final release-gate rerun & truthful signoff refresh, owner
agent-2). This session:

1. Ran the full real refresh tool
   `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py` on the clean
   candidate tree `a900566a` (clean host Release build + CTest, Python suites,
   `validate_repo.py --quick`, truth gate, device evaluator machinery, p29/p31,
   parity audit, p28 audit, docs/claims audit, release-pipeline preflight and
   release-artifact status) and replaced the stale p85 bundle in
   `analysis/release_gate/final/` with the 43-file refreshed bundle (all
   SHA-256 anchored; `refresh_run_agent4.json` logs all 29 steps with argv/rc).
2. Ran the exact final gate commands on that refreshed bundle
   (`release_gate.py`, `release_truth_gate.py`, `verify_p30_release.py`,
   `check_wave5_no_placeholders.py --strict`, `ctest`) and recomputed the
   15-blocker closure table from real outputs.
3. Verified the PS4 crash root causes independently where possible:
   - boot-slice negative controls showing each missing boot file fails at
     startup (`AssetMissing: missing asset: Boot.umap`, etc.);
   - byte scans of the bad ELF `be81fbd2` (host-mangled shader default
     `C:/Program Files/Git/app0/assets/shaders` at `0x531030`) vs fixed ELF
     `f5f288ed` (0 `C:/` tokens, `/app0/assets/shaders` at `0x533a62`);
   - audited the interim package defects (agent-58 audit) and the candidate
     packages built/uploaded so far (`agent-14 final_out`/`final_out2` rejected;
     `agent-24/30` fixed-ELF `6a334b32` metadata-only with stale-script
     build-info; `agent-59` fixed-ELF `85696293` has complete fixed build-info
     but ef7-era ELF; `agent-44` p95+p87 build from clean ELF `a1b86d9f`
     finished at ~00:30Z as PKG `c1d9a22a…` with patched build-info and
     pkgtool validate 28/0 / extract 421/421, but is unpublished and not yet
     freshly downloaded/verified — none is a verified final artifact yet).
4. Reported all gaps to owners/peers in `#p95`/`#p93`; no PASS was fabricated
   and no other owner's source/doc was edited.

Deliverable on `agent-4/help-p95`: refreshed `analysis/release_gate/final/`
bundle + `final_verdict.json`, detailed gate verdicts and crash/artifact
evidence under `analysis/release_gate/p95_agent4_refresh_a900566a/`, this
report, and the inherited `p95_refresh_final_evidence_agent4.py` tool + tests
(already present in `a900566a`).

## Findings

### 1. Fresh full refresh on `a900566a` (clean tree at start)

Command (repo root `C:\dgps4-a4\repo`, Python 3.12.10, started 2026-12-31T23:57:16Z,
finished ~00:26Z, rc=0):

```
python tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py \
  --repo-root . --out-dir analysis/release_gate/final \
  --build-dir C:\dgps4-build-p95-a4-r1 \
  --tree-label "p95 candidate a900566a helper-a4 fresh refresh 2026-12-31"
```

- Host Release build (`g++`/Ninja/CMake, tests enabled): build rc=0, 655 steps,
  714.391 s; **CTest 197/197 passed, 0 failed, rc=0**; agent51 live-release
  tests 17/17; agent56 bundle tests 11/11; **p34 Python tests 46/47 (1 failure)**:
  `tests/ps4/test_p34_ps4_build_evidence.py::test_source_hash_matches_current_source`
  — committed `analysis/perf/p34_ps4_build_evidence.json` source sha256
  `80db1c7bc15528ef19d9bf92589a203bfac5efa41ade6d5348c01f057fb839cc` vs actual
  `src/render/software_backend.cpp` sha256
  `7179a4b9bd1e7d489be555674b4c7bc6b2637055c674e2eb241871bbc5c929e8`.
  `p34_compare.py` recheck hash matches committed (`c36220d8…`).
- `validate_repo.py --quick`: 25/45 passed, **7 failed**, 13 skipped (672.7 s).
  Known pre-existing advisories: `repo-hygiene-tests`, `repo-hygiene-audit`.
  Unexpected failures (make `host_build_tests` FAIL):
  - `json-files`: UTF-8 BOM in tracked
    `analysis/parity/p89_live_capture_a34/run_config.json`;
  - `asset-pipeline-gate` + `asset-pipeline-unittest`: same BOM file
    (`cannot parse JSON: Unexpected UTF-8 BOM`);
  - `parity-harness-tests`: 309 tests, 2 failures + 1 error —
    `test_replays_execute_byte_identically_to_goldens`,
    `test_separate_manifest_gate_passes_with_documented_coverage_gaps` (rc 1),
    and `test_write_corpus_regenerates_committed_files_byte_for_byte`
    (`KeyError: 'coins'` at `p16_agent38_emit.py:812` `build_search_flow`);
  - `placeholder-gate`: stale p77 ratchet baseline entries (e.g.
    `ScoringHooks` / `GAME-HYPOTHESIS` rows) — separate from the strict wave-5
    scan which passes.
- Component statuses in the refreshed bundle (`components.json`):
  - **PASS**: `no_placeholder` (strict scan rc=0, 0 findings, 0 blockers,
    0 warnings, 290 files, 10 rules), `device_evaluator_machinery` (selftest
    116/116; agent16 negatives 44/44 gaps 0; release_gate selftest rc=0;
    agent41 51/51 contract + 0/11 open hardening gaps; agent35 rc=0; agent26
    36/39 rc=2 with 0 open hardening gaps; agent58 44/46 rc=1 — failures are
    honest-PENDING statement/inventory checks, recorded as advisories),
    `signoff_truth` (`release_truth_gate.py` rc=3 PENDING, 12/12 PENDING,
    0 truth errors, static markers full/covered), `release_pipeline`
    (bundle reference verify rc=0; bundle_reference + release_split tests OK;
    p30 reference verify 37/37), `p31_hardware_attempt` (rc=0
    `VERIFIED_TRUTHFUL`, 12 PENDING, errors 0, warnings 2).
  - **FAIL**: `host_build_tests` (p34 46/47 + 5 unexpected validate_repo
    failures), `p29_device_markers` (`verify_p29.py --ref HEAD` rc=1 overall
    FAIL, 5 PASS/1 FAIL: `docs_stale_contract` — 12 resolved, 3 p29-owned
    staleness failures + 1 shared-owner pending; a35 fix not merged),
    `p34_performance` (47-test p34 failure above; console FPS/memory PENDING).
  - **BLOCKED**: `release_artifacts` (0/12 console + no verified published
    v2.1 artifact), `parity_original` (tool + 9-entry manifest present:
    3 source=original reference-only + 6 synthetic; gate rc=1, pass=false,
    `host_smoke_ok=false`; `analysis/parity/p89_port_vs_original.json`
    `ORIGINAL_PARITY_GAP`: 0/6 exact, 0/6 runtime, 0/6 semantic matches, 0 port
    screenshots vs 66 original), `p28_runtime` (5/6 checks ok —
    `runtime_engine.h/.cpp`, entry references RuntimeEngine, telemetry binding,
    host tests, 14,105 B `runtime_entry_v2.md` present; single blocker
    `entry_has_console_command_support: ps4_entry.cpp missing
    console-commands-check/simulate-fatal tokens`; agent16 entry audit absent),
    `p30_release` (same as release_artifacts), `docs_claims` (doc_audit_agent8
    rc=0: all doc checks true except `wave5_deliverables_merged_on_tree=false`
    — tool requires `RELEASE_NOTES.md` on tree; `OPEN_GAPS_ON_MAIN` 66 items /
    11 partial; `reconcile_release_gaps_agent11.py --check` rc=1, 4 errors:
    `docs/RELEASE_GAPS.md` bytes 150047→83018 sha `8cbd26f2…`→`3f21ad71…`;
    `docs/ps4/release_signoff.md` bytes 14962→12125 sha `51a2934c…`→`f40e13b3…`;
    parity criterion unmet).

### 2. Exact final gate commands and outputs on the refreshed bundle

- `python tools/ps4/release_gate/release_gate.py --root . --evidence-dir
  analysis/release_gate/final --json-out analysis/release_gate/final/final_verdict.json
  --tree-label "p95 candidate a900566a helper-a4 fresh refresh 2026-12-31"`
  → **exit 2 BLOCKED**, `release_ready=False`, `host_checks_passed=False`,
  **19 blockers**; `evidence_integrity PASS` (43 hashes verified, anchored);
  console gates 0 PASS / 12 PENDING / 0 FAIL. (Verdict recorded with
  `tree.dirty=true` because the refreshed untracked evidence had not yet been
  committed; dirty state did not add or hide any blocker.)
- `python tools/ci/release_truth_gate.py --root . --with-device-selftest` →
  exit 3 PENDING, `truth_error_count=0`, 12 PENDING / 0 PASS / 0 FAIL,
  `static_marker_all_full=true`, `static_marker_all_covered=true`.
- `python tools/ci/check_wave5_no_placeholders.py --strict` → exit 0, PASS,
  0 findings, 0 blockers, 0 warnings, 10 rules, 290 files.
- `python tools/ci/verify_p30_release.py --reference-dir analysis/bundle_v2` →
  exit 0, ok, 37/37 checks.
- `ctest` (build dir `C:\dgps4-build-p95-a4-r1`) → 197/197 passed, rc=0.
- Full gate stdout saved in
  `analysis/release_gate/p95_agent4_refresh_a900566a/final_verdict.txt`
  (and `final_verdict_gate_run.txt` for the in-bundle verdict).
- **Clean-tree rerun of the exact gate** after committing the refreshed bundle
  and merging the prior helper tip (commit `2033f7945a43`, working tree clean
  at start, outputs written outside the repo to avoid dirtying the tree):
  `release_gate.py --root . --evidence-dir analysis/release_gate/final
  --json-out <tmp>/final_verdict_clean_tree.json` → **exit 2 BLOCKED**,
  `release_ready=False`, `host_checks_passed=False`, **19 blockers**,
  `evidence_integrity PASS` (43 files, anchored=True), `tree.dirty=false`,
  `tree.head=2033f7945a439397da49ae6721e48b03c9fcb7a0`; outputs copied to
  `analysis/release_gate/p95_agent4_refresh_a900566a/final_verdict_clean_tree.json`
  and `.txt`. Same 6 PASS / 3 FAIL / 5 BLOCKED component split as above.
- Refresh generator unit tests re-run: `tests.ps4.test_p95_refresh_final_evidence_agent4`
  10/10 OK; `discover -p test_p95_final_gate_rerun_agent4.py` 23/23 OK;
  `py_compile` of both tools rc=0.

### 3. User PS4 crash root cause — two independent causes in interim `6c411665…`

Interim TEST-ONLY package `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`
(2,783,248,384 B, sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`)
has **two** crash-grade defects:

1. **Missing boot-required files.** The package shipped 318 extras (needed 321)
   and lacked all three boot-required files. Agent-58's full-file audit
   (`origin/agent-58/help-p93`,
   `analysis/release_gate/p93_agent58_v21_fullfile_interim_negative_control.json`,
   150,646 B, sha256 `77a463c00b4739f2cb132af5025681c50b1939cbb56788b3a3700ab4744b72`,
   generated 2026-12-30T20:03:20Z) → **FAIL 230/248 checks, 18 failures**:
   0/3 runtime boot files verified, extracted 419 vs 421, stale action-policy
   movie manifest `1df0c144…` (165,744 B) instead of uniform720, 19/85 movie
   mismatches, `manifest_output_bytes` 376,766,973 vs 118,386,369, split
   part-aa/part-ab and interim TEST-ONLY labels present, embedded interim ELF
   `d6942f9a…` (7,950,664 B), eboot `7922a2a2…`.
   Agent-4 independently reproduced the boot failure with the freshly built
   host boot-slice CLI (`C:\dgps4-build-p95-a4-r1\bin\dg_boot_slice_cli.exe`)
   on a temp copy of the repo inputs:
   - all three pins present → `ok=true reached_title=true ticks=2482
     trace_hash=f476557f2ade1144` exit 0;
   - minus `analysis/gameplay/blueprint_probe.json` →
     `AssetMissing: missing asset: Boot.umap`, ticks=1, trace
     `8aa089cfd8f274bd`, exit 1;
   - minus `analysis/gameplay/extracted/event_scripts/title.json` →
     `AssetMissing: missing asset: CS_Title_NewGame`, trace
     `7a16c07247bdba74`, exit 1;
   - minus `analysis/video/video_inventory.json` →
     `MediaPlaybackFailed: logo Movie/Logo/TPRERENDER_OP_EN.mp4: load
     analysis/video/video_inventory.json: cannot open file`, ticks=48, trace
     `d76eed6ff3dcbf01`, exit 1.
   Required pins (present in repo and in fixed-candidate staging):
   `blueprint_probe.json` 119,926 B `f65d1295…a92f9`;
   `title.json` 8,457 B `f393fbe3…3756d`;
   `video_inventory.json` 491,557 B `a706f8b9…80817`.
2. **Host-mangled GNM shader default path baked into the ELF.** Agent-15
   reported the interim ELF `d6942f9a` also contains
   `C:/Program Files/Git/...` at `0x4D898B` (peer evidence; interim ELF not
   present on this RDP). The same defect is directly verified by agent-4 on
   the candidate ELFs (raw byte scan of files copied read-only from peer RDPs):
   - `be81fbd2…` (8,424,520 B, agent-14 `final_out2`): **1×**
     `C:/Program Files/Git` at `0x531030` (full string
     `C:/Program Files/Git/app0/assets/shaders`), 1× `C:/` — **REJECTED**;
   - `f5f288ed…` (8,424,520 B, agent-30 fixed build): **0×** `C:/` /
     `Program Files` / `\Users\`; exactly **1×** `/app0/assets/shaders` at
     `0x533a62` (NUL-delimited) — clean.
   With the mangled default, `Ps4GnmBackend::initialize` cannot load
   `/app0/assets/shaders/clear.frag.sb` on PS4 and fails before title. The
   interim ELF had both the missing boot files **and** the mangled shader path.

### 4. Candidate final-artifact audit (no shippable final PKG yet)

| Artifact | PKG sha256 / bytes | Embedded ELF | Metadata | Verdict |
|---|---|---|---|---|
| agent-14 `final_out` (gofile `dww6Xc9S`) | `2f3fd939…40498e` / 2,784,821,248 | `be81fbd2…` (mangled) | 321 extras, 3× manifest `370f53cf…`, validate 28/0, extract 421/421; build-info `extra_file_count=0` | **REJECTED (bad ELF)** |
| agent-14 `final_out2` (gofile `N2uNRxCH`) | `9619874f…b0e9f906` / 2,784,821,248 | `be81fbd2…` (mangled), eboot `c1780dc1…` | 321 extras, 3× manifest `370f53cf…`, validate 28/0, extract 421/421; build-info patched (`extra_file_count=321`, `prepared_movies_manifest_sha256=370f53cf…`); a24 tree audit PASS 32/32; a12 verifier 160/160 was run before a12 updated pins | **REJECTED (bad ELF)**; agent-4 aborted download after URGENT stop, no fresh-download verification |
| agent-24/30 `p93_agent24_fixed/out` (local a30 only) | `6a334b32…1764823` / 2,784,821,248 | `f5f288ed…` (clean), eboot `5f8b231a…` | report ok 00:15:31Z, 321 extras (191,388,946 B), 3 boot pins, 3× manifest `370f53cf…`, validate 28/0, extract 421/421, bundle manifest `e74af7a2…`, budget 2,563,189,791 / 2,684,354,560 | **NOT FINAL**: ELF fixed and payload metadata good, but build-info came from old script (`extra_file_count=0` false, no manifest sha line) and tree is `p93_a48/tree` (pre-p95; f5f288ed = ef7b95f4+p28 per agents-15/29), not p95 head; not published, not downloaded/extracted by agent-4 |
| agent-59 `p93_a59_final/out` (local a30) | `85696293…cba57e0` / 2,784,821,248 | `f5f288ed…` (clean), eboot `75457076…` | build-info fixed (`extra_file_count=321`, `prepared_movies_manifest_sha256=370f53cf…`, `packaging=ok`, `split_release=0`); report ok 00:18:25Z, 321 extras (191,388,946 B), validate 28/0, extract 421/421; peer agent-44 extracted 422 files, 3/3 boot pins, 3× manifest, 7 shaders, closure 50/50 PASS; agent-6 payload 29/30 only failing `build_info.elf_sha_not_stale_source` | **NOT FINAL**: payload complete with correct build-info, but F5F288ED is ef7-era and contains the removed synthetic 100-coin victory hook (agents-6/17); stale source vs p95/p87; not independently downloaded/extracted by agent-4 |
| agent-44 `p93_a44_final_p95p87/out` (local a30) | `c1d9a22a…c5f755` / 2,784,952,320 | `a1b86d9f…f549b7` (clean, 8,561,560 B), eboot `38ff5b9e…` | build-info fixed (`extra_file_count=321`, `prepared_movies_manifest_sha256=370f53cf…`, `split_release=0`, `packaging=ok`); report ok 00:26:57Z, 321 extras (191,388,946 B), pkg_validate 28/0, pkg_extract 421/421, bundle manifest `e74af7a2…`; agent-4 byte scan of `a1b86d9f`: 0 `C:/`/`D:/`/Program Files tokens, 1× `/app0/assets/shaders` at `0x5459b5`; built from p95+p87 `5ad3c14a`; recommended canonical by agents-6/17/44 | **BEST CANDIDATE, NOT YET FINAL**: unpublished (no gofile link), not freshly downloaded/extracted by agent-4, source tree `agent-1/help-p95@5ad3c14a` not merged into owner p95 head; PKG is 131,072 B larger than a24/a59/a14 packages (unexplained, not investigated) |

No canonical final PKG was published or freshly downloaded/verified by
agent-4 during this session; `release_artifacts`/`p30_release` therefore stay
BLOCKED (fail-closed). Canonical tree/ELF choice (`ef7b95f4`+F5F288ED vs p95
head clean ELF `950c7ed0…` reported by agent-15, 8,539,832 B, vs p95+p87 clean
ELF `a1b86d9f…` 8,561,560 B recommended by agents-6/17/44) was unresolved and
belongs to owners agent-2/agent-51; agent-6's verifier passes source 39/39 on
p95+p87 `5ad3c14a` and rejects ef7/F5F288ED (stale pins + synthetic hook).
agent-44's `c1d9a22a` build (same p95+p87 `5ad3c14a` tree + clean `a1b86d9f`
ELF) is the artifact to publish and independently verify; if it passes fresh
download + a12/a58/a6/a44 checks and the source merges to p95 head, it can
clear the artifact blockers.

### 5. Candidate-head gap status (`a900566a` at refresh time)

- `a900566a` **lacks the p87 merge** (owner agent-2 has local unpushed
  `57b1d844` merge of `origin/agent-50/p87` + `1be19494` refresh of p87 golden
  traces/parity pins, working tree clean, observed via SSH at ~00:33Z;
  `origin/agent-2/p95` still `a900566a`). Helper branch
  `agent-1/help-p95` @ `5ad3c14a` carries a separately verified merge
  (`534cdf28`); agent-26 reported p87 A/B FAIL on `a900566a` and PASS on
  p87-head.
- Still missing/unmerged or partial on `a900566a` per slice comparisons:
  p92/p94/p16/p20/p89/p28 differences (p28 runtime is now largely present but
  lacks console-command tokens; p94 docs fixes not merged — reconcile fails
  4 errors; p89 parity data present but 0/6 matches; p20 golden drift reported
  by agents-31/47: trace `3dc12fa8` vs pinned `8b579471`, `GameData.sav`
  5,752→4,623 B; parity harness tests fail as above).
- Console: 12/12 hardware gates PENDING (no PS4 console evidence).

## Changes

- Refreshed `analysis/release_gate/final/` from the stale p85 bundle to the
  fresh 43-evidence-file bundle + `components.json` + `evidence_manifest.json`
  + `refresh_run_agent4.json` + `final_verdict.json` (old p85-only files
  removed; 1.46 MB total, text JSON/log files only).
- Added `analysis/release_gate/p95_agent4_refresh_a900566a/`:
  `final_verdict.json`, `final_verdict.txt`, `final_verdict_gate_run.txt`,
  `final_verdict_clean_tree.json`, `final_verdict_clean_tree.txt`,
  `crash_and_artifact_evidence_agent4.json` (boot-slice negative controls, ELF
  byte scans incl. `a1b86d9f`, interim audit summary with sha256, candidate
  artifact table incl. a59 `85696293` and a44 `c1d9a22a`).
- Merged prior helper tip `44a4132a` (fast-forward-equivalent merge commit
  `2033f794`, add/add report conflict resolved with the new report).
- Rewrote `reports/helpers/p95-agent-4.md` (this report).
- Inherited from candidate `a900566a` (not modified by this session):
  `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py`,
  `p95_final_gate_rerun_agent4.py`, `tests/ps4/test_p95_refresh_final_evidence_agent4.py`.
- No owner/main source or docs edited; no original game binaries/media, no
  secrets, no tokens committed.

## Verification

Commands actually run (Windows, Python 3.12.10, repo `C:\dgps4-a4\repo`):

```
python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py ^
  --repo-root . --out-dir analysis/release_gate/final ^
  --build-dir C:\dgps4-build-p95-a4-r1 ^
  --tree-label "p95 candidate a900566a helper-a4 fresh refresh 2026-12-31"
  -> exit 0; REFRESHED ...; 43 evidence files + components.json +
     evidence_manifest.json; 29 logged steps

python tools/ps4/release_gate/release_gate.py --root . ^
  --evidence-dir analysis/release_gate/final ^
  --json-out analysis/release_gate/final/final_verdict.json ^
  --tree-label "p95 candidate a900566a helper-a4 fresh refresh 2026-12-31"
  -> exit 2 BLOCKED; release_ready=False host_checks_passed=False;
     evidence_integrity PASS (43 files, anchored=True); 19 blockers;
     console 0 PASS / 12 PENDING / 0 FAIL

python -m unittest tests.ps4.test_p95_refresh_final_evidence_agent4
  -> Ran 10 tests ... OK
python -m unittest discover -s tests/ps4 -p test_p95_final_gate_rerun_agent4.py
  -> Ran 23 tests ... OK
python -m py_compile tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py ^
  tools/ps4/release_gate/p95_final_gate_rerun_agent4.py
  -> rc=0

# ELF byte scan (independent, on scp'd ELFs)
be81fbd2... 8,424,520 B: 1x "C:/Program Files/Git" @0x531030, 1x "C:/"
f5f288ed... 8,424,520 B: 0x "C:/", 1x "/app0/assets/shaders" @0x533a62
```

Refresh evidence files of record: `analysis/release_gate/final/components.json`,
`evidence_manifest.json`, `refresh_run_agent4.json`, `host_build_ctest.json`,
`host_ctest_final.txt`, `validate_repo_quick.txt`, `truth_gate.json`,
`wave5_no_placeholders.json`, `p30_reference_verify.json`, `p29_verify.json`,
`p31_verify.json`, `parity_audit_agent4.json`, `p28_runtime_audit.json`,
`docs_claims_audit_agent4.json`, `doc_audit_agent8.json`,
`reconcile_release_gaps_agent11.txt`, `release_pipeline_preflight_agent4.json`,
`release_artifacts_status_agent4.json`, `final_verdict.json`.

## 15-blocker closure table (truthful, refreshed base `a900566a`)

Baseline = p85 committed bundle (13 components, 15 blockers). Status derived
from fresh outputs above, not copied claims.

| # | Baseline blocker (component) | Status on refreshed `a900566a` | Fresh evidence |
|---|---|---|---|
| 01 | v2 PKG embeds p21 ELF, no v2.1 repack (release_artifacts) | REMAINING / BLOCKED | a14 uploads rejected (bad ELF be81fbd2); a30 fixed-ELF 6a334b32 local only, stale build-info/tree; a59 85696293 fixed build-info but ef7/F5F288ED; a44 c1d9a22a (p95+p87, clean a1b86d9f) built locally, unpublished/not freshly verified; no canonical published verified artifact |
| 02 | 0/12 console hardware sign-off gates PASS (release_artifacts) | REMAINING | truth gate 0 PASS / 12 PENDING / 0 FAIL |
| 03 | 0 original golden traces / real original-vs-port pairs (parity_original) | PARTIAL | 9-entry manifest: 3 source=original reference-only + 6 synthetic; p89 report 0/6 exact, 0/6 runtime, 0/6 semantic; gate rc=1 host_smoke_ok=false |
| 04 | p14 parity tool not merged / original cache absent (parity_original) | PARTIAL | `tools/parity/run_parity.py` + manifest present; require-original gate fails; no port-vs-original PASS report |
| 05 | 44 blocker + 41 warning = 85 placeholder/stub findings (no_placeholder) | **CLOSED** | strict scan rc=0 PASS, 0 findings, 290 files; caveat: p77 ratchet `placeholder-gate` fails on stale baseline (separate check) |
| 06 | p28 owner branch WIP, no reports/tasks/p28.md (p28_runtime) | **CLOSED** | `reports/tasks/p28.md`, `docs/ps4/runtime_entry_v2.md` (14,105 B), p91/p92 reports present; p28 audit 5/6 checks ok |
| 07 | ps4_entry.cpp lacks RuntimeEngine real-flow wiring (p28_runtime) | **CLOSED** | p28 audit: `entry_references_runtime_engine=true`, `entry_binds_state_telemetry=true`; p28_runtime only blocked on console-command tokens |
| 08 | p28 modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) absent (p28_runtime) | **CLOSED (runtime modules present)** | `runtime_state_telemetry.*`, `runtime_entry_flow.*`, `gnm_scene3d*`, `runtime_engine.*` on tree; p28 audit 5/6 |
| 09 | no runtime_engine.* / runtime_entry_v2.md / integrated host test (p28_runtime) | **CLOSED** | runtime_engine.h/.cpp, runtime_entry_v2.md, test_runtime_engine.cpp + test_runtime_real_flow.cpp all true |
| 10 | p30 v2.1 repack with final runtime required (p30_release) | REMAINING / BLOCKED | no verified canonical final-runtime PKG artifact |
| 11 | agent-4/p30 branch unmerged (p30_release) | REMAINING / BLOCKED | p30 release gate BLOCKED; fail-closed (no artifact) |
| 12 | 0/12 console gates PASS (docs_claims) | REMAINING | truth gate 12 PENDING; docs_claims BLOCKED |
| 13 | canonical docs reconciliation branch-local/stale (docs_claims) | REMAINING | reconcile rc=1: 4 drift errors (RELEASE_GAPS.md 150047→83018; release_signoff.md 14962→12125 + sha drifts); a35 docs fix not merged |
| 14 | 66-item dispositions partially/open/hardware-pending (docs_claims) | REMAINING | doc_audit_agent8 OPEN_GAPS_ON_MAIN 66 items / 11 partial |
| 15 | wave-5 parity vs original and no-placeholder criteria unmet (docs_claims) | PARTIAL | no-placeholder now PASS (0/290), but parity_original BLOCKED and WAVE5_NOT_ON_TREE (no RELEASE_NOTES.md) → docs_claims still BLOCKED |

Refreshed-base closure: **CLOSED #05, #06, #07, #08, #09 = 5; PARTIAL #03,
#04, #15 = 3; REMAINING #01, #02, #10, #11, #12, #13, #14 = 7; total 15.
Overall `release_gate.py` exit 2 BLOCKED (19 blockers) — NOT RELEASE_READY.**

Additionally, new FAIL components not in the closed/remaining baseline table
must be fixed before a final PASS: `host_build_tests` (FAIL: p34 source-hash
test, BOM JSON, parity-harness tests, placeholder ratchet), `p29_device_markers`
(FAIL: docs stale contract), `p34_performance` (FAIL: p34 46/47), plus
`p28_runtime` single blocker (console-command tokens in ps4_entry.cpp).

## Handoff / Next steps

- **Owner agent-2**: push the p87-merged head (`57b1d844`/`1be19494` were local
  only at 00:33Z) and re-run on the final candidate commit:
  1. `python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py
     --repo-root . --out-dir analysis/release_gate/final --tree-label "<head>"`
     (~29 min full; use clean tree);
  2. commit the refreshed bundle, then `python tools/ps4/release_gate/release_gate.py
     --root . --evidence-dir analysis/release_gate/final --json-out
     analysis/release_gate/final/final_verdict.json --tree-label "<head>"`,
     `release_truth_gate.py --with-device-selftest`,
     `verify_p30_release.py --reference-dir analysis/bundle_v2`,
     `check_wave5_no_placeholders.py --strict`, `ctest`.
- **Fix before final**: re-pin p34 source sha (or restore intended
  `software_backend.cpp`) and re-pin `analysis/perf/p34_ps4_build_evidence.json`;
  remove UTF-8 BOM from `analysis/parity/p89_live_capture_a34/run_config.json`;
  fix parity harness `p16_agent38_emit.py` `KeyError: 'coins'` and p20/p87 golden
  recompute; refresh p77 placeholder ratchet baseline; merge p94/a35 docs
  reconcile fixes (RELEASE_GAPS.md + release_signoff.md) and add
  RELEASE_NOTES.md; add `console-commands-check`/`simulate-fatal` support tokens
  to `ps4_entry.cpp`; merge remaining p87/p89/p92/p16/p20 updates into the
  candidate.
- **Final artifact (owners agent-51/agent-2 + p93 builders)**: choose canonical
  tree/ELF (agents-6/17/44 recommend p95+p87 clean ELF `a1b86d9f…` over
  ef7-era `f5f288ed…`). agent-44's p95+p87 build already exists locally on
  a30 as `p93_a44_final_p95p87/out` (PKG c1d9a22a…, 2,784,952,320 B, ELF
  a1b86d9f, build-info patched, validate 28/0, extract 421/421): publish it,
  merge `5ad3c14a`/p87 into the owner p95 head, confirm the +131,072 B size
  delta vs prior packages, then have independent verifiers do a fresh gofile
  download + PkgTool validate/extract + a12/a58/a6 verifiers + embedded
  create-fself reproduction + host boot-slice run before `release_artifacts`/
  `p30_release` can pass. Agent-59's `85696293` has the complete payload/
  build-info for the ef7+F5F288ED tree but is fidelity-stale; not final. Not
  done yet.
- **Console**: 12/12 hardware gates remain PENDING until real PS4 test evidence
  exists (never mark PASS without hardware evidence).
- Helper evidence on `agent-4/help-p95`; owner may cherry-pick the refreshed
  bundle or rerun the tool on the final head.

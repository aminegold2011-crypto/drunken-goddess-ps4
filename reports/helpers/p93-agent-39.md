# p93-agent-39 — Independent release-gate rerun on fixed-ELF candidate (P93-46)

## Summary

Independent release-gate rerun and artifact verification for the canonical
Drunken Goddess PS4 fixed-ELF candidate:

| Item | Value |
|---|---|
| Candidate source | `5ad3c14af19980e608cbaf7f840f82773c52d967` (`origin/agent-1/help-p95` = p95 `a900566a` + p87 merge; 2,821 blobs) |
| ELF | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` (8,561,560 B) |
| eboot | `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (6,904,240 B) |
| oelf | `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` (8,797,320 B) |
| PKG | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (2,784,952,320 B), a30 `p93_a44_final_p95p87\out`, also hash-verified on a12 |

**Truthful verdict: BLOCKED — not RELEASE_READY.** On exact `5ad3c14a`:
- `release_gate.py --evidence-dir analysis\release_gate\final` → **exit 2 BLOCKED**, 15 blockers, 8 PASS / 5 BLOCKED / 1 FAIL components, 0/12 console gates PASS (12 PENDING), record incomplete.
- `release_truth_gate.py --with-device-selftest` → **exit 3 PENDING**, 12/12 PENDING, 0 PASS, 0 FAIL, `truth_errors=0`, device selftest 116/116.
- Clean host build + ctest → **198/198 PASSED**, 0 failed (ctest 84.20 s).
- Live tree scans: strict placeholder scan **PASS 0 blockers/0 warnings/0 findings** over 292 files (0/10 rules); `verify_p30_release.py --reference-dir analysis\bundle_v2` **PASS 37/37**.
- Fresh independent PKG verification (own remote run on a30): PKG sha256/bytes match, PkgTool `pkg_validate` **28 OK / 0 FAIL**, `pkg_listentries` 14 entries (param.sfo/icon0 present), fresh `pkg_extract` **422 files / 2,762,823,233 B**, extracted `eboot.bin` = out eboot `38ff5b9e`, 3 boot pins and uniform720 manifest `370f53cf` present.
- Committed `analysis/release_gate/final` bundle is stale (p85-era: claims 144/144 ctest, 44+41 placeholder findings, p28 runtime absent, 0/10 rules vs live 292-file PASS) and is superseded by the fresh anchored bundle generated in this row (`work\src_5ad3c14a_refresh\analysis\release_gate\final_agent39`, 43 evidence files): `release_gate.py --evidence-dir` → **exit 2 BLOCKED**, 19 blockers, 6 PASS / 5 BLOCKED / 3 FAIL components, evidence_integrity PASS (43 files anchored), 0/12 console PASS (12 PENDING).

**Crash-fix status (user-reported PS4 crash of interim gofile package `6c411665...`):**
the two root causes identified by the fleet are not present in canonical
`c1d9a22a` — the three boot-required files are packaged (pins
`blueprint_probe.json f65d1295`, `event_scripts/title.json f393fbe3`,
`video_inventory.json a706f8b9`) and the ELF `a1b86d9f` scans clean (0 host
tokens, one NUL-wrapped `/app0/assets/shaders`; independent peer rebuild from
clean `git archive 5ad3c14a` byte-identical per TALK commit `3bca0f4d`).
However the crash fix is **NOT hardware-verified**: `c1d9a22a` is not
published/uploaded, has no fresh-download verification, and 0/12 console gates
have PS4 evidence. The verdict stays BLOCKED/console-PENDING.

## Findings

### 1. Canonical candidate pins and independent artifact verification

- Source checkout: detached worktree `work\src_5ad3c14a` at
  `5ad3c14af19980e608cbaf7f840f82773c52d967` (2,821 files). Candidate is not merged to
  `origin/main` (checked earlier `f55365a5`).
- Own remote verification script (`work\a30_verify_artifact.py`, outputs copied
  to `reports\evidence\p93\agent39\fresh_artifact_a30\`):
  - a30 `out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` = 2,784,952,320 B sha256
    `c1d9a22a...` (matches SHA256SUMS and a12 copy).
  - `PkgTool.Core.exe pkg_validate` rc=0: 28 OK / 0 FAIL (4.67 s);
    `pkg_listentries` rc=0: 14 entries + trailing line, param.sfo and icon0.png present.
  - Fresh `pkg_extract` to clean dir rc=0 (26.1 s): 422 files, 2,762,823,233 B,
    manifest sha256 `b9531a565c463d4108d34a4ded21fa1714aa45b8a3f20beb0f1495b97973c0c3`;
    top counts analysis 184, assets 104, data 43, movies 86, eboot 1, sce_module 2, sce_sys 2.
  - Stage-vs-extract compare: 424 stage files → 421 matched, 0 mismatched;
    3 stage-only generated files (`pkg.gp4`, `sce_sys/icon0.png`,
    `sce_sys/param.sfo`); 1 uroot-only `sce_sys/keystone`.
  - Key extracted pins: eboot.bin `38ff5b9e` (6,904,240 B); boot pins
    `analysis/gameplay/blueprint_probe.json` `f65d1295` 119,926 B,
    `analysis/gameplay/extracted/event_scripts/title.json` `f393fbe3` 8,457 B,
    `analysis/video/video_inventory.json` `a706f8b9` 491,557 B;
    `assets/prepared_movies_manifest.json` `370f53cf` 292,017 B;
    `assets/manifest.json` `e74af7a2` 1,131,680 B; 7 shaders; 85 mp4 under
    `movies/` + 85 under `assets/video/` (118,386,369 B each set);
    out ELF `a1b86d9f` (8,561,560 B), oelf `8314eaeb` (8,797,320 B).
  - a30 live `SHA256SUMS.txt` (17 entries, sha256 `769eb36c...`) verified 17/17
    ok; a39 local copy of the out metadata (18 files, PKG not copied locally)
    verified 18/19 ok, only PKG absent locally (remote hash verified).
    `reproduce.sh` 96,268 B sha256 `7f539d3a...`, `bash -n` rc=0 (earlier),
    `repo_commit_at_build=5ad3c14a...`; build-info `2f973fc0` (2,776 B);
    package-report `acecfb6f` (272,190 B).
- Peer provenance evidence (cited, not re-run by a39): TALK commit
  `3bca0f4d4eaf2a4b5fa2ed739701632882029905` (agent-45) rebuilt ELF
  `a1b86d9f` byte-identically from clean `git archive 5ad3c14a` (MSYS path
  handling fixed, `-DDG_PS4_SHADER_DIR=/app0/assets/shaders`, 71.5 s), and
  a46/a35/a18 TALK reports confirm clean token scans and p87 symbols.

### 2. Provenance nuance — ELF vs packaging tree (must be stated honestly)

- ELF provenance: peer-independent rebuild from clean `5ad3c14a` (above) +
  a46 symbol audit (`p87_agent43`, `get_reroll_cost`,
  `MultiplyGlassAlcohol`, etc.) support `a1b86d9f` = `5ad3c14a` build. a39 did
  not run the PS4 cross-compile itself.
- Packaging tree provenance: the a30 build tree is **not** a full `5ad3c14a`
  checkout. Direct manifest comparison (`work\p93_a39\tree_blob2_a30.txt`,
  `...\tree_manifest_local_5ad3c14a.txt`):
  - a30 tree = 1,565 files; vs `ff5790be` (Dec 30 17:50, 1,563 files):
    1,560 same, 3 modified packaging scripts, 2 `__pycache__` extra, 0 missing;
    `a8fc9f2a` = `ff5790be` + 18 newer evidence files (source subset identical).
  - a30 tree vs `5ad3c14a` (2,821 files): 1,330 same, 229 different (226 base
    plus 3 patched scripts), 6 extra, 1,262 missing (reports/tests/tools/src/etc.).
  - Three packaging scripts patched locally vs their base (identical in
    `ff5790be` and `5ad3c14a`): `scripts/ps4/ci/build-ps4-full-package.sh`
    +33/-2 (PS4_REPO_COMMIT override + extra-file handling),
    `scripts/ps4/ci/write_reproduce.py` +9/-0 (`--repo-commit`),
    `scripts/ps4/package_full.py` +22/-3 (allow `analysis/`, `data/` extras).
  - `build-info.txt` records `compiler=unused linker=unused cmake=unused`
    (ELF injected prebuilt into packaging run; matches
    `run_final_a44.sh` `PS4_ELF=...\fixed_elf_p95p87\drunken_goddess.elf`),
    and its `pkg_report_sha256=c1d9a22a...` equals the PKG sha, not the actual
    `package-report.json` sha `acecfb6f...` (minor metadata defect).
  - `reproduce.sh` `repo_commit_at_build=5ad3c14a...` is set via the
    `PS4_REPO_COMMIT` env override, not derived from tree git history.
- Payload provenance (own comparison of `package-report.json` staging list vs
  worktrees): of 423 staged files, 180 paths exist in `5ad3c14a`; **179 match
  byte-for-byte**, sole mismatch is `analysis/video/prepared_movies_manifest.json`
  (generated uniform720 manifest `370f53cf` replacing tracked `1df0c144`).
  4 staged paths exist in `5ad3c14a` but not in `ff5790be`
  (`analysis/ui/inputs/p44/ui_nav_rules.json`,
  `analysis/ui/runtime/p18_flow_bindings.json`,
  `analysis/ui/runtime/ui_texture_index.json`,
  `data/config/boot_harness_scenarios.json`) — these came from runtime_inputs
  extras and match `5ad3c14a`. The other 243 staged paths are bundle_v2
  assets (104), movies (86), 47 generated font-atlas pages, toolchain boot files
  (sce_sys 3, sce_module 2), and eboot.bin; 321 extras = analysis 184,
  movies 86, data 43, 7 shaders, 1 prepared manifest (191,388,946 B).
- Conclusion: ELF matches `5ad3c14a` (peer rebuild); packaged repo-tracked
  payload matches `5ad3c14a` (179/180 + 4 newer extras); but the **packaging
  pipeline was executed from a `ff5790be`-era snapshot plus local script
  patches and env override**, not from the canonical commit tree. This is a
  documented provenance caveat, not a payload/ELF content mismatch. See
  `reports\evidence\p93\agent39\provenance_analysis.json`.

### 3. Gate runs on clean `5ad3c14a` (outputs in `reports\evidence\p93\agent39\committed_bundle_gates\`)

| Command | rc | Result | Output sha256 |
|---|---:|---|---|
| `pwsh scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a39\work\p93_build39` | 0 | Configure 5.5 s; clean build; ctest **198/198 passed, 0 failed**, 84.20 s; `host build complete` | log `work\p93_a39\host_build_5ad3c14a.log` |
| `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --json-out ...` | **2** | **BLOCKED**: 15 blockers; components 8 PASS / 5 BLOCKED / 1 FAIL (`no_placeholder FAIL`, `release_artifacts BLOCKED`, `parity_original BLOCKED`, `p28_runtime BLOCKED`, `p30_release BLOCKED`, `docs_claims BLOCKED`); console 0 PASS / 12 PENDING / 0 FAIL, `record_complete=false`, `run_dir_verified=false` | `release_gate_committed.json` `f8681ba3...` (25,894 B); txt `fb097a73...` |
| `python tools\ci\release_truth_gate.py --root . --with-device-selftest ...` | **3** | **PENDING** `truthful, not release-signed-off`: 0 PASS / 12 PENDING / 0 FAIL, `truth_errors=0`, device selftest 116/116 | `truth_gate.json` `7024b6a8...` (12,132 B); txt `33f8c3f1...` |
| `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out ...` | 0 | **PASS** mode=reference checks 37/37, failed 0, errors 0 (v2.0 bundle metadata only) | `verify_p30_ref.json` `dee0dccd...` (8,136 B) |
| `python tools\ci\check_wave5_no_placeholders.py --root . --strict` | 0 | **PASS** status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=292 strict=True | `placeholders_strict.json` `a0d6cbb8...` (3,497 B) |

Committed-bundle staleness: `analysis\release_gate\final` on `5ad3c14a` is the
p85-era bundle (`generated` old evidence: ctest 144/144, placeholder scan
44 blockers + 41 warnings = 85 findings, `p28_runtime` claims modules absent,
`p30_release` claims no v2.1 repack). Those prose claims contradict the live
tree (198/198 tests, 0 placeholder findings, `runtime_engine.*` /
`runtime_entry_flow.*` / `runtime_state_telemetry.*` and
`ps4_entry.cpp` RuntimeEngine wiring present, `docs/ps4/runtime_entry_v2.md`
present). Direct live reruns above supersede the stale prose, and the
refreshed anchored bundle generated below replaces it.

### 4. Refreshed anchored evidence bundle (`p95_refresh_final_evidence_agent4.py`)

Command (fresh detached worktree `work\src_5ad3c14a_refresh` at clean
`5ad3c14a`, `dirty_at_start=False`):
`python tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/final_agent39 --tree-label "5ad3c14a canonical candidate independent refresh agent-39" --build-dir C:\dgps4-a39\work\p93_build39_refresh --run-gate --verdict-out C:\dgps4-a39\work\p93_a39\gate\release_gate_refreshed.json`
→ refresh rc 0, 43 evidence files + `components.json` + `evidence_manifest.json`
written to `work\src_5ad3c14a_refresh\analysis\release_gate\final_agent39\`
(copied to `reports\evidence\p93\agent39\refreshed_bundle\`); nested
`release_gate.py` on that bundle → **exit 2 BLOCKED**, 19 blockers,
release_ready=false, host_checks_passed=false, console 0 PASS / 12 PENDING /
0 FAIL, `record_complete=false`, `run_dir_verified=false`.
Verdict JSON sha256 `b4a0f333377151129b6ac811c90a4f76948290b9a5a970e79c687d65b0166860`
(36,112 B); `components.json` `0a019f105e08a0d2447127f6f090cfacbfc07bfa1bdd498497c59581eff4f67a`;
`evidence_manifest.json` `3714065ad0b760a7a6b339e75c02cb19f9a76567a2358c3579c2b0f267339515`;
refresh log `bfbec611c7ba3c32a78eb92688a42a26626b4a2a4f96192930d626db4fd628b3`;
refreshed `truth_gate.json` `e37f35d9...` (12,144 B).

Components (14): **PASS 6** — evidence_integrity (43 files anchored),
no_placeholder (strict scan rc 0, 0 findings, 0/0/0, 292 files),
device_evaluator_machinery (selftest 116/116, negatives ok, agent16 44/44,
agent41 contract 51/51), signoff_truth (truth gate rc 3 PENDING 12/12,
truth_errors=0, static marker all full/covered), release_pipeline (preflight
rc 0, bundle reference ok), p31_hardware_attempt (VERIFIED_TRUTHFUL 12 PENDING).
**BLOCKED 5** — release_artifacts (2: no console PASS; no published v2.1
re-download), parity_original (2: parity gate rc 1 pass=false; 0/6 exact and
0/6 runtime diffs, 0/6 semantic, 0 port screenshots vs 66 originals, 3
original + 6 synthetic entries), p28_runtime (1: 5/6 source checks ok;
`entry_has_console_command_support` — `ps4_entry.cpp` lacks
`console-commands-check` / `simulate-fatal` tokens; agent16 entry audit
absent), p30_release (3: no console PASS, no published v2.1 verified, repack
unverified), docs_claims (7: 0/12 console PASS, wave5 reports not detected by
doc_audit, 66 open gaps/11 partial subsystems, all 12 gates PENDING,
`reconcile_release_gaps_agent11.py --check` rc 1 with 4 baseline drift errors
— `docs/RELEASE_GAPS.md` pinned 150,047 B/`8cbd26f2` vs actual 83,018 B/`3f21ad71`,
`docs/ps4/release_signoff.md` pinned 14,962 vs actual 12,125 — parity
criterion unmet, doc_audit `wave5_deliverables_merged_on_tree=false`).
**FAIL 3** — host_build_tests (2: fresh build rc 0, 658 steps, ctest
**198/198**, agent51 17/17, agent56 11/11, p34_compare hash match
`c36220d8`; but `p34_python_tests` 46/47 rc 1 and `validate_repo.py --quick`
7 failures: `json-files`, `asset-pipeline-gate`, `asset-pipeline-unittest`,
`repo-hygiene-tests`, `repo-hygiene-audit`, `parity-harness-tests`,
`placeholder-gate` — 25 pass / 7 fail / 13 skip, 637 s), p29_device_markers
(verify_p29 rc 1 overall FAIL: 5 PASS / 1 FAIL `docs_stale_contract`),
p34_performance (same p34 python 46/47 failure; p34_compare recheck rc 0
hash_match=true sha `c36220d8b9ad1cc83a50f2985a7ea60ef480033aeb5aec5ae0f69e7e0a8d359e`).

Refreshed bundle detail: build step in refresh took 843.4 s, ctest 198/198
passed; validate_repo quick 637.5 s; refreshed bundle is uncommitted evidence
in the detached worktree (copied to `refreshed_bundle\`), not on candidate
`analysis\release_gate\final`. Two tool observations: (a) `doc_audit_agent8`
reports `wave5_deliverables_merged_on_tree=false` while also recording
`p_task_reports_on_tree=52` and the p28 audit finding
`docs/ps4/runtime_entry_v2.md` 14,105 B present — internal inconsistency to
investigate; (b) refreshed docs claim still fails `reconcile_release_gaps`
due to docs baseline drift (not a runtime artifact defect).

### 5. Negative controls and tool-scope checks (`negative_controls\`)

| ID | Manipulation | Expected | Observed |
|---|---|---|---|
| A | Copied committed evidence bundle, appended `TAMPERED_BY_AGENT39` to `host_ctest_final.txt`, ran `release_gate.py --evidence-dir` on copy | reject hash anchor | **rc=2 BLOCKED**, component `evidence_integrity BLOCKED - evidence missing/unverifiable` (`neg_evidence_tamper.json` `3478642e...`) |
| B | Flipped signoff gate 1 `boot` PENDING→PASS in a copy; `release_truth_gate.py --signoff` | reject unverified PASS | truth error `gate 1 (boot): PASS claim has no verified evidence run (supply --run-dir or reference the run in the evidence cell)`; nonzero exit (`neg_truth_fake_pass.json` `28e2c110...`) |
| C | Scratch `src/ui/placeholder_tamper.cpp` with `placeholder_min`/`placeholder_color`; strict placeholder scan | FAIL rule W5-UI-PLACEHOLDER-BLOCKS | **rc=1 FAIL**, `W5-UI-PLACEHOLDER-BLOCKS` blocker 2 findings, `status=FAIL blockers=2 warnings=0 findings=2 rules_triggered=1/10 files_scanned=3` (`neg_placeholder_tamper.json` `740f22c1...`) |
| D | Copied `analysis/bundle_v2`, appended one byte to `manifest.json`; `verify_p30_release.py --reference-dir` | FAIL hash check | **rc nonzero**, 4 FAIL: manifest bytes 1,131,683 sha `8145b6eb...` vs declared 1,131,680 `e74af7a2...`; SHA256SUMS/lock mismatch; checks 33/37 failed=4 errors=4 (`neg_p30_ref_tamper.json` `7ca27677...`) |
| E | `verify_p30_release.py --release-dir` on empty dir to probe single-file PKG support | reject / tool scope | FAIL `release-manifest.json` missing, checks 0/1; tool requires a split-release directory layout and has no single-file PKG verification mode → tooling gap; independent PkgTool validate/extract/hash checks used instead (`neg_p30_singlefile_release.json` `30b104b0...`) |
| F | Code inspection `release_gate.py` lines 854–872 + rg `artifact_dir` | metadata only? | `--artifact-dir`/`--bundle-dir` only test directory existence and record `path` + `file_count` in `inputs`; no hashes/content verification → trust must come from independent artifact evidence |

### 6. Original-game comparison (what is and is not proven)

- Observed on agent-1 (only probed peer with `C:\dgps4-cache\original`):
  `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` 592,471,391 B sha256
  `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` — matches
  `analysis/video/video_inventory.json` `source.pak.sha256`/size exactly.
  Other original paks hashed on agent-1 (global.ucas 3,485,872 `40c9c3bb...`,
  global.utoc 842 `df13f8e8...`, Windows.ucas 390,163,568 `03a5b87e...`,
  Windows.utoc 849,459 `6a4290fe...`); exe 736,048 B `dfbaba08...`.
- Video payload: 85/85 movies in `prepared_movies_manifest` (sha `370f53cf`)
  match `video_inventory.json` input sha256+bytes (484,012,981 B total);
  85/85 outputs match extracted PKG uroot `movies/movie_XX.mp4`
  sha256+bytes (118,386,369 B total; uniform 1280x720 H.264 High@L4.0
  transcode, `pack_digest` `a670e088...`). This is a hash/byte linkage to the
  original pak inventory, **not** a quality/runtime parity verdict.
- Not proven by a39: original-vs-port runtime frame/audio parity (original
  cache absent on a39 and on 7/8 probed peers), console playback, and any
  GNM/audio/save behavior on PS4. `parity_original` remains BLOCKED.

### 7. Residual blockers / flags (owner action needed)

1. **No published final package, no console evidence.** `c1d9a22a` exists only
   on a30 (copied to a12/a35 etc.), not uploaded/published; no release/tag; no
   fresh-download verification; 12/12 console gates PENDING. Crash fix is
   therefore not verified on PS4 hardware.
2. **OpenH264 OFF in canonical ELF.** Host configure log shows FFmpeg missing
   and OpenH264 not enabled; canonical ELF `a1b86d9f` 8,561,560 B. Peer a29
   rebuilt an OpenH264-ON ELF on a30 (`work\p93_a29\drunken_goddess_5ad3c14a_openh264_on.elf`,
   9,092,056 B sha256 `8a3b199b44d062ad45c901a848828d5caa5d237df615eeab492f4c823650f7d4`,
   mtime 2027-01-01T00:34:33Z) — not packaged/adopted; owner decision pending.
   Video decode hook unavailable in canonical ELF (documented gap).
3. **p16 post-closure delta not in `5ad3c14a` / `c1d9a22a`.**
   `src/gameplay/search_native_rules.*` absent from `5ad3c14a`; commit
   `e5ae2141` (p16 helper a23) exists on another branch; peer a19 merged-tree
   candidate (`7fbce423`, ELF on a30 `fixed_elf_a19_p95p87p16\RESULT.txt`:
   8,561,560 B sha `9f39fd06...`) not adopted. Owner decision pending.
4. **Packaging-tree provenance mismatch** (Section 2): ff5790be snapshot + 3
   local script patches + `PS4_REPO_COMMIT` override; build-info
   `compiler/linker/cmake=unused` and mislabeled `pkg_report_sha256`.
5. **Stale committed evidence bundle** on candidate still says p85-era numbers
   and 15 blockers; refreshed bundle generated in this row must be committed
   by owner/integrator (I only have helper branch).
6. **Other known gaps observed in fleet evidence**: p20 golden/save digest
   drift after p87 merge (peer a33/a57), `compile_gameplay_data --check` stale
   data pins (peer a1), `search_native_rules`/p16 delta, `verify_p30_release`
   lacks single-file PKG release mode, `release_gate --artifact-dir` verifies
   no hashes, no PS4 console run dir.
7. **Fresh refreshed-bundle blockers (19)** add live failures to fix before
   exit 0: host_build_tests (p34 python 46/47; validate_repo quick 7 fails
   incl. repo-hygiene/json-files/asset-pipeline/parity-harness/placeholder-gate),
   p29 `docs_stale_contract`, p34 same p34 test, p28 console-command tokens
   in `ps4_entry.cpp`, docs baseline drift + `reconcile_release_gaps_agent11`
   errors, plus the standing console/publish/parity blockers.

## Changes

- No candidate source/CMake/data changes (candidate `5ad3c14a` untouched;
  detached worktree only used for read-only gate runs and out-of-repo build).
- Added helper report `reports/helpers/p93-agent-39.md` and evidence under
  `reports/evidence/p93/agent39/`:
  - `package_pins.json`, `provenance_analysis.json`, `original_comparison.json`
  - `committed_bundle_gates/` (release_gate, truth_gate, verify_p30_ref,
    placeholders_strict JSON/txt/md)
  - `fresh_artifact_a30/` (own remote verify summary, uroot manifest 422 files,
    pkg_validate/listentries logs, SHA256SUMS check, build-info, reproduce.sh,
    live SHA256SUMS)
  - `negative_controls/` (A–F outputs + summary JSON)
  - `refreshed_bundle/` (fresh 43-file anchored bundle inputs, refreshed
    release-gate verdict `release_gate_refreshed.json` sha `b4a0f333...`,
    refresh log, `components.json`, `evidence_manifest.json`, truth gate,
    host build/ctest summary, validate_repo quick JSON/txt, p28/parity/p29/
    p34/release_artifacts/docs audits).

## Verification

Commands run by a39 (all in `C:\dgps4-a39\work\...` unless noted):
- `pwsh scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a39\work\p93_build39` on clean `work\src_5ad3c14a` → rc 0, configure 5.5 s, **198/198 ctest passed**, 0 failed, 84.20 s.
- `python tools\ci\release_truth_gate.py --root . --with-device-selftest --json --out ...` → rc 3, PENDING 12/12, truth_errors 0, device selftest 116/116.
- `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out ...` → rc 0, 37/37 PASS.
- `python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out ...` → rc 0, PASS 0/0/0, 292 files.
- `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --json-out ...` → rc 2 BLOCKED, 15 blockers, 0/12 console PASS.
- Remote a30 `python C:/dgps4-a30/work/p93_a39_verify_artifact.py` → PKG `c1d9a22a`/2,784,952,320 B; pkg_validate 28/0; listentries 14; extract 422 files 2,762,823,233 B; stage 421 matched/0 mismatch; key pins/eboot/ELF/oelf exact.
- Negative controls A–F (Section 5) → all fail-closed as expected; tooling gaps documented (E, F).
- `python tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py ... --run-gate` on clean `work\src_5ad3c14a_refresh` → rc 0, 43-file anchored bundle `analysis/release_gate/final_agent39`, nested `release_gate.py` rc 2 BLOCKED, 19 blockers, 6 PASS / 5 BLOCKED / 3 FAIL, console 0/12, verdict sha `b4a0f333...`.
- Provenance comparisons via `git ls-tree` + worktree sha256 manifests (`work\p93_a39\tree_blob2_a30.txt`, `tree_manifest_local_5ad3c14a.txt`, `package-report.json`) → Section 2 numbers.
- Original comparison via `video_inventory.json` / `prepared_movies_manifest_370f53cf.json` / a30 uroot manifest + agent-1 original pak hash scan → 85/85 input/output matches, original pak hash `5ce71aed...` matches inventory.

## Handoff / Next steps

1. **Owner/integrator:** decide whether to accept the `ff5790be+patches`
   packaging tree with canonical ELF `a1b86d9f`/PKG `c1d9a22a` (documented
   provenance caveat), or rebuild the single-file PKG from a clean
   `5ad3c14a` worktree with the 3 script patches applied (so `reproduce.sh`
   commit and packaging tree are self-consistent). If rebuilt, all pins
   (ELF unchanged, PKG/eboot/oelf hashes may change) must be re-verified.
2. **Adopt refreshed evidence**: review Section 4 refreshed component statuses
   and anchor `analysis/release_gate/final` to the fresh bundle on the
   canonical branch; commit the refreshed bundle/evidence and rerun
   `release_gate.py` to confirm identical rc/blockers.
3. **Resolve open decisions:** OpenH264 ON ELF (`8a3b199b`) vs canonical
   (`a1b86d9f`, video decode hook unavailable); p16 post-closure search-rule
   delta (`e5ae2141` / a19 merged candidate) incorporation and pin refresh;
   fix build-info `pkg_report_sha256` field and packaging-tree provenance.
4. **Ship verification (cannot be skipped):** upload canonical PKG to the
   authoritative gofile/release, fresh-download + hash + PkgTool validate/extract
   from the downloaded bytes, then install on PS4 and run the 12 console gates
   (boot/title, GNM first-light, UI, audio, video, pad, saves, telemetry,
   console commands, cleanup, evidence manifest, evaluation) capturing a
   `device_run.py` run dir; update `docs/ps4/release_signoff.md` rows with real
   evidence; rerun `release_truth_gate.py --run-dir` and `release_gate.py`
   until exit 0. Until then the truthful verdict remains **BLOCKED**.
5. **Tooling improvements:** add single-file PKG (v2.1) release verification
   mode to `verify_p30_release.py`; make `release_gate.py --artifact-dir`
   verify hashes/ELF token pins (or drop misleading flag); refresh p20
   golden/save pins after p87 merge; refresh stale `data/gameplay` source pins
   so `compile_gameplay_data --check` passes.

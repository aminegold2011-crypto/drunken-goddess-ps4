# p95 — agent-28 helper: merged-candidate final gate rerun, canonical PKG audit reverify, crash boot differential, and owner refreshed-bundle audit

## Summary

Helper: **agent-28** (branch `agent-28/help-p95`, forked from `origin/main` `71fa26fe`).
Task: `p95` — Final release-gate rerun & truthful signoff refresh.

**Truthful verdict: BLOCKED / NOT RELEASE_READY.** No `release_gate.py` invocation exited 0.

I assembled the merged candidate tree **`9d2fca0c6d8988f6fe937e6678ec207c03dcbed2`** =
`origin/agent-2/p95` **`2c594d42`** (owner tip, which carries the refreshed
`analysis/release_gate/final/` bundle produced from `4bf6eace`) + `origin/agent-51/p93`
**`d8d0a25f`** (tag `ps4-fake-pkg-v2.1` @ `35e15dee`); the only merge conflict was a
`.gitattributes` union resolved cleanly. On that clean tree:

| Gate | Result | Evidence |
|---|---|---|
| `release_gate.py` on committed refreshed bundle | **rc 2 BLOCKED**, 19 blockers, 14 components (5 PASS / 4 FAIL / 5 BLOCKED), `release_ready=False` | `reports/evidence/p95/agent28/release_gate_refreshed_9d2fca0c.json` |
| `release_gate.py` on stale p85 bundle (at `6be3bee5` = `4bf6eace`+`d8d0a25f`) | rc 2 BLOCKED, 15 old p85 blockers | `release_gate_committed_bundle_6be3bee5.json` |
| `release_truth_gate.py --with-device-selftest` | rc 3 **PENDING**, 12/12 console gates PENDING, 0 truth errors, device selftest 116/116 | `truth_gate_9d2fca0c.json` / `.md` |
| `check_wave5_no_placeholders.py --strict` | rc 0 PASS, 0 findings / 0 blockers / 0 warnings, 10 rules, 292 files | `wave5_no_placeholders_9d2fca0c.json` |
| `verify_p30_release.py` single-file mode | rc 0 PASS 105/105 on committed p93 release metadata + canonical `c1d9a22a` PKG | `verify_p30_singlefile_9d2fca0c.json` |
| `verify_p30_release.py --reference-dir analysis/bundle_v2` | rc 0 PASS 37/37 | `verify_p30_reference_9d2fca0c.json` |
| Host Release build (MSVC 19.44.35230.0, Ninja) + CTest | build rc 0 (658 steps), **ctest 198/198 PASS** (54.12 s) | `host_build_ctest_9d2fca0c.json`, `ctest_9d2fca0c_tail.txt` |
| Gameplay data tests / compile check | 22/22 OK; `compile_gameplay_data.py --check` rc 0 (25 datasets, index `ce1c8587cbdf`, fragment `75ca8457adcf`) | summary below |
| Canonical PKG independent staging audit (agent-28 tool) | PASS 32/32 checks, 29/29 controls (28 negative) | `audit_p95_reverify_c1d9a22a.json`, `controls_final_c1d9a22a.json` |
| Crash-fix boot-slice differential | positive reaches title `f476557f2ade1144`; minus-3-pins negative reproduces `AssetMissing: missing asset: Boot.umap` | `bootslice_final_c1d9a22a_summary.json`, `bootslice_negctl_minus3bootpins_summary.json` |
| `verify_p29.py` (refreshed-bundle blocker) | **rc 1 FAIL** — `docs_stale_contract`: 3 p29-owned staleness failures, 1 shared-owner pending | `verify_p29_9d2fca0c.json` |
| `tests/ps4/test_p34_*.py` (refreshed-bundle blocker) | **Ran 47, FAILED (failures=1)** — stale source-hash pin | `p34_python_tests_9d2fca0c_failure.txt` |

The user crash report (interim TEST pkg `6c411665`, 2,783,248,384 B) is **root-caused
and fixed host-side in canonical `c1d9a22a`**, with boot-slice positive/negative
differential evidence; **PS4 console re-test remains PENDING**, so crash closure is
host-side only.

## Findings

### 1. Owner refreshed bundle (`2c594d42`) is real but still blocked, and two claims remain stale

Owner `2c594d42` (2027-01-01T01:51:16Z) added refreshed files under
`analysis/release_gate/final/` plus `analysis/release_gate/p95_owner/`. I audited the
committed bytes (`owner_refreshed_bundle_2c594d42_audit.json`,
`refresh_df40b6ca_summary.json`):

- `refresh_run_agent4.json` (sha256 `42ac4b9c6c9de5f7...`) records tree head
  `4bf6eace09bed2e67c4a5e47717a58f98bb63a49`, branch `agent-2/p95`, dirty_at_start
  false, generated `2027-01-01T01:17:33Z`, run on owner host `C:\dgps4-a2\repo`,
  `post_run_git_status_porcelain_count=1`. Its ctest was **198/198 PASS** (owner
  commitment to "host 198/198" is accurate for ctest).
- **Eight refresh steps were non-zero**: `p34_python_tests` rc 1 (47 ran, 1 failed),
  `validate_repo_quick` rc 1 (json-files BOM plus asset-pipeline-gate /
  asset-pipeline-unittest / ui-recovery-validate / parity-harness-tests /
  placeholder failures), `release_truth_gate` rc 3 (expected PENDING),
  `device_signoff_agent58` rc 1 (44/46, stale_doc_findings 16), `device_evaluator_gate_agent26`
  rc 2, `verify_p29` rc 1, `verify_p31` rc 2 (`test:p31_added_tests` timeout after
  300 s with `--p31-full-tests`), `parity_gate` rc 1.
- `analysis/release_gate/final/components.json` (sha256 `4fda8ec01d2bcc67...`,
  generated `2027-01-01T01:17:33Z`) has **13 components / 19 blockers**:
  4 PASS (`no_placeholder`, `device_evaluator_machinery`, `signoff_truth`,
  `release_pipeline`), 4 FAIL (`host_build_tests` 2, `p29_device_markers` 1,
  `p31_hardware_attempt` 1, `p34_performance` 1), 5 BLOCKED (`release_artifacts` 2,
  `parity_original` 2, `p28_runtime` 1, `p30_release` 3, `docs_claims` 6).
  `release_gate.py` adds `evidence_integrity` PASS → my run is 14 components / 19
  blockers, rc 2 BLOCKED.
- **`analysis/release_gate/final_verdict.json` was NOT refreshed**: sha256
  `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`, byte-identical
  to `4bf6eace`, still the p85 snapshot (`generated_utc` 2026-12-30T15:41:38Z, tree
  `df88f5dd`, 15 old blockers). The owner report `reports/tasks/p95.md` (unchanged by
  `2c594d42`, 9,759 B) claims at lines 13-15 and 136-137 that `final_verdict.json` was
  refreshed from the exact release gate run — **unsupported by the committed file**.
- Two **invalid tracked JSON files** exist in the merged tree (`json_validity_scan_9d2fca0c.json`,
  2 bad of 621):
  - `analysis/parity/p89_live_capture_a34/run_config.json` — UTF-8 BOM (`ef bb bf 7b`),
    pre-existing (p89); makes `validate_repo.py --quick` `json-files` FAIL.
  - `analysis/release_gate/p95_owner/bootslice_positive.json` — **key=value text**
    (`ok=true`, `reached_title=true`, `ticks=2482`, `trace_hash=f476557f2ade1144`) with
    a `.json` extension, added by `2c594d42`. It is byte-valid evidence of the owner's
    boot trace, but invalid JSON.
- `p31` FAIL in the committed bundle is a runner-timeout artifact: owner refresh used
  `--p31-full-tests` and hit a 300 s timeout in `test:p31_added_tests`; my own refresh
  on `df40b6ca` without that flag and peers' fresh refreshes (agent-13, agent-48)
  recorded `p31_hardware_attempt` PASS. It is still honestly reported as FAIL in the
  committed bundle and in the gate verdict.
- Independent reruns confirm the other two FAILs are real on the tree, not host noise:
  - `p34`: `test_p34_ps4_build_evidence.py::test_source_hash_matches_current_source`
    fails `80db1c7bc15528ef19d9bf92589a203bfac5efa41ade6d5348c01f057fb839cc !=
    7179a4b9bd1e7d489be555674b4c7bc6b2637055c674e2eb241871bbc5c929e8`
    (`analysis/perf/p34_ps4_build_evidence.json` pins stale source digest `80db1c7b`;
    current digest `7179a4b9`).
  - `verify_p29.py --repo . --ref HEAD --json`: rc 1, `overall=FAIL`,
    `summary {"PASS": 5, "FAIL": 1}`, failing check `docs_stale_contract` (3 p29-owned
    staleness failures, 1 shared-owner pending).
- `origin/main` moved from `71fa26fe` to **`eb38eb2d`** during this session (board
  `par01`-`par14` parity tracks + fleet scripts/docs only). `9d2fca0c`, `d8d0a25f` and
  `2c594d42` are **not ancestors of `origin/main`**; main still lacks the wave-5
  integration and canonical release metadata.

### 2. Superseded-tree refresh (`df40b6ca = 393df311 + d8d0a25f`)

Before the owner pushed `2c594d42`, I ran the 29-step refresh tool on the then-current
merge `df40b6ca` (`refresh_df40b6ca_components.json`, `refresh_df40b6ca_run.json`,
summary in `refresh_df40b6ca_summary.json`): build rc 0 (658 steps, MSVC 19.44.35230.0),
**ctest 197/198** (`dg_bar_runtime_tests` FAIL at `tests/test_bar_runtime.cpp:247`,
mutation target `"censusSha256":"abc96512..."` not found), gameplay tests 4 FAIL
(stale pins), `validate_repo_quick` rc 124 (600 s step timeout). Refresh result:
13 components / 19 blockers with `p31 PASS` (full p31 tests not requested). Owner
`ef073ce9` (in `4bf6eace`) fixed the pins; on `6be3bee5` the rebuilt tree passed
ctest 198/198 and gameplay 22/22, and `compile_gameplay_data.py --check` returned rc 0.

### 3. 15 prior p85 blockers: closure on current tree

From p85's `analysis/release_gate/final_verdict.json` (15 blockers) plus my own
observations and peers' (`agent-13`, `agent-14`, `agent-23`, `agent-48`) cross-checks.
Full per-row basis in `blocker_closure_agent28.json`.

| ID | Component | Status | Basis (own observation unless noted) |
|---|---|---|---|
| B01 | release_artifacts | **CLOSED** | Canonical v2.1 single-file PKG `c1d9a22a...` 2,784,952,320 B, ELF `a1b86d9f...`, 321 extras, 3 boot pins, 7 shaders, manifest `370f53cf`; own audit 32/32, p30 single-file 105/105; refreshed bundle no longer lists p21-ELF blocker (adds "no published v2.1 PKG/bundle independently re-verified in this refresh") |
| B02 | release_artifacts | **OPEN** | 0/12 console gates PASS; truth gate rc 3 PENDING |
| B03 | parity_original | **PARTIAL** | parity tools present, refreshed `parity_gate` rc 1 with `require_original=True`; `p89_port_vs_original.json` verdict `ORIGINAL_PARITY_GAP` |
| B04 | parity_original | **CLOSED** | `tools/parity/*` in tree; `C:\dgps4-cache\original` present on this host |
| B05 | no_placeholder | **CLOSED** | strict scan PASS, 0 findings / 292 files; refreshed bundle `no_placeholder` PASS |
| B06 | p28_runtime | **CLOSED** | `reports/tasks/p28.md`, `runtime_engine.*`, `runtime_state_telemetry.*`, `bcs_runtime.*`, `bcs_save.cpp` present |
| B07 | p28_runtime | **PARTIAL** | `ps4_entry.cpp` constructs `RuntimeEngine`; refreshed bundle narrows p28 to 1 blocker: missing console-commands-check / simulate-fatal tokens; no console evidence |
| B08 | p28_runtime | **CLOSED** | recovered runtime modules present in tree |
| B09 | p28_runtime | **CLOSED** | `docs/ps4/runtime_entry_v2.md` + `runtime_engine.{h,cpp}` present |
| B10 | p30_release | **PARTIAL** | host-side v2.1 artifact verified, but tag `35e15dee` is not the declared source `5ad3c14a`, tracked manifest stale `1df0c144`, p16 delta `7fbce423` and OpenH264 ON absent from embedded ELF; refreshed bundle has 3 p30 blockers |
| B11 | p30_release | **PARTIAL** | p93/p30 integration not on `origin/main` (`eb38eb2d`); p30 single-file verifier only on candidate/tag branches |
| B12 | docs_claims | **OPEN** | 0/12 console gates; refreshed bundle `HARDWARE_PENDING` |
| B13 | docs_claims | **PARTIAL** | branch-local reconciliation; main lacks it; refreshed docs_claims BLOCKED incl `OPEN_GAPS_ON_MAIN` (66 placeholder/unknown items) and `WAVE5_NOT_ON_TREE` from doc_audit_agent8 |
| B14 | docs_claims | **PARTIAL** | reconciliation refreshed on branch, dispositions still partial; refreshed docs_claims 6 blockers; `reconcile_release_gaps_agent11` rc 0 in owner refresh (rc 1 in my `df40b6ca` run, likely stale-tree docs) |
| B15 | docs_claims | **PARTIAL** | no-placeholder criterion met, original parity (B03) and console (B02/B12) unmet |

Counts: **6 CLOSED / 7 PARTIAL / 2 OPEN**. In the refreshed `2c594d42` bundle these
15 rows are replaced by 19 new blockers (listed in `release_gate_refreshed_9d2fca0c.json`):
`host_build_tests` (p34 test + validate_repo quick failures), `release_artifacts`
(0/12 console + no independent v2.1 re-verification), `parity_original` (2),
`p28_runtime` (1), `p29_device_markers` (1), `p30_release` (3), `p31_hardware_attempt`
(timeout, 1), `p34_performance` (1), `docs_claims` (6). No `RELEASE_READY`.

### 4. Crash report root cause and fix evidence (host-side only)

Interim TEST-ONLY package `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`
(2,783,248,384 B, `https://gofile.io/d/izfkEH6A`) omits 3 boot-required `/app0` files
(`analysis/gameplay/blueprint_probe.json` `f65d1295…`,
`analysis/gameplay/extracted/event_scripts/title.json` `f393fbe3…`,
`analysis/video/video_inventory.json` `a706f8b9…`), carries stale manifest `1df0c144`,
and its old ELF had a host-mangled `C:/Program Files/Git/app0/...` shader path
(peer agent-13/agent-14/agent-54 evidence; independently reproduced mechanism below).

Canonical final single-file PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
(`work\p93\final\candidate_a44\`, 2,784,952,320 B, sha256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, md5
`2ff15c6578807a96f54cb398f18ca41a`; gofile `mIkbc6ge`; tag/release ps4-fake-pkg-v2.1
metadata assets only, no PKG asset) payload fix:

- Own extraction `work\p93\final\extract_a44\uroot` (422 files) + `audit_staging_agent28.py`
  on canonical PKG/ELF/metadata: **PASS 32/32**, controls **29/29** (28 negative
  controls + 1 positive, tree unmodified canary true). PKG→uroot→ELF→extras→shader
  manifest→boot pins→eboot/oelf hashes all match.
- Boot slice (`work\p95\build\bin\dg_boot_slice_cli.exe --repo-root <uroot>
  --output-dir work\p95\bootslice_final --fresh`): **rc 0, ok=true,
  reached_title=true, final_phase=title, ticks=2482, trace_hash=`f476557f2ade1144`,
  assets_loaded=12/12**.
- Negative control (`work\p95\uroot_negctl`, same 422-file hardlink tree minus exactly
  the 3 boot pins): **rc 1, ok=false, final_phase=error, ticks=1,
  trace_hash=`8aa089cfd8f274bd`, error=`AssetMissing: missing asset: Boot.umap`**.
  Each of the 3 omissions breaks boot (peer agent-54 per-pin isolation: blueprint →
  `Boot.umap`; title.json → `CS_Title_NewGame`; video_inventory → `MediaPlaybackFailed`).
- Canonical ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B, built from `5ad3c14a`) has **`DG_VIDEO_ENABLE_OPENH264=OFF`**; eboot
  `38ff5b9e…`, oelf `8314eaea…`.
- **Not PS4-console verified**: no console available in the fleet; 12/12 sign-off
  gates remain PENDING. Crash closure is host-side root cause + payload fix +
  boot-slice differential only.

### 5. Payload vs candidate-tree drift and tag provenance

Own `compare_pkg_payload_vs_tree_agent28.py` (`pkg_payload_vs_tree_drift.json`):
canonical PKG uroot has 422 files vs candidate tree `df40b6ca` (data identical to
`9d2fca0c` for these paths): **154 byte-identical, 26 different, 242 package-only
generated files not tracked in git** (eboot.bin, sce_module/sce_sys, dgpack, movies,
shaders, font atlas, etc.).

- 25 of 26 diffs are `data/gameplay/*.json` + `analysis/gameplay/gameplay_fragment.json`
  solely from `393df311`'s source-pin metadata refresh (`censusSha256`/`extractedIndexSha256`,
  plus index.json dataset hashes); payload semantics unchanged. The canonical PKG
  embeds the old `5ad3c14a` pins (`abc96512` / `6d350bec`, index `7599992a`); the
  candidate tree has new pins (`bd61f6a7` / `1163b513`, index `ce1c8587`, fragment
  `75ca8457`). Repo-default rebuild therefore does not byte-match canonical PKG.
- The 26th diff: canonical PKG embeds `assets/prepared_movies_manifest.json` sha256
  `370f53cf…` (uniform720, 85/85 1280x720), while all audited trees still track
  stale action-policy manifest `1df0c144…` (peer agent-30/agent-41/agent-54 evidence;
  agent-30 has a successor `4b760064` with `370f53cf` in-tree + OpenH264 ON, unpublished).
- Tag `ps4-fake-pkg-v2.1` `35e15dee`: `reports/evidence/p93/final_delivery.json`
  declares `source_commit 5ad3c14af19980e608cbaf7f840f82773c52d967`, but
  `git merge-base 35e15dee 5ad3c14a` = `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`
  (not an ancestor); tag tree 1,588 files vs 2,821 at `5ad3c14a`, 1,512 files changed
  (`+19,824 / -1,795,203`), missing `tools/ps4/release_gate/release_gate.py`,
  `src/gameplay/fam_rules.cpp`, `src/ps4_app/runtime_engine.cpp`, `reports/tasks/p95.md`,
  `reports/tasks/p87.md`. The canonical PKG **cannot be rebuilt from the tagged tree**.

## Changes

Committed on `agent-28/help-p95` (helper-only paths; owner/peer files untouched):

- Tools (`tools/ps4/p95/agent28/`):
  - `audit_staging_agent28.py` — independent fail-closed P93-21 staging/hash audit
    (re-derives PKG/ELF/uroot/extras/shader/boot-pin measurements from artifact bytes
    against independently gathered pins).
  - `run_controls_agent28.py` — 29 positive/negative self-controls for that audit.
  - `compare_pkg_payload_vs_tree_agent28.py` — read-only byte comparison of PkgTool
    uroot payload vs candidate worktree.
- Evidence (`reports/evidence/p95/agent28/`, 35 files):
  - Gate outputs: `release_gate_committed_bundle_6be3bee5.json`,
    `release_gate_refreshed_9d2fca0c.json`, `truth_gate_6be3bee5.*`,
    `truth_gate_9d2fca0c.*`, `wave5_no_placeholders_6be3bee5.json`,
    `wave5_no_placeholders_9d2fca0c.json`, `verify_p30_singlefile_6be3bee5.json`,
    `verify_p30_singlefile_9d2fca0c.json`, `verify_p30_reference_6be3bee5.json`,
    `verify_p30_reference_9d2fca0c.json`, `verify_p29_9d2fca0c.json`.
  - Build/test: `host_build_ctest_9d2fca0c.json`, `ctest_9d2fca0c_tail.txt`,
    `ctest_393df311_tail.txt`, `p34_python_tests_9d2fca0c_failure.txt`,
    `json_validity_scan_9d2fca0c.json`.
  - Audit/crash/drift: `audit_p95_reverify_c1d9a22a.json`, `audit_final_c1d9a22a.json`,
    `controls_final_c1d9a22a.json`, `verify_p30_singlefile_c1d9a22a.json`,
    `candidate_SHA256SUMS.txt`, `expected_p93_final_agent28.json`,
    `expected_extras_source_agent30.json`, `pkg-validate.agent28.txt`,
    `pkg-listentries.agent28.txt`, `bootslice_final_c1d9a22a_summary.json`,
    `bootslice_negctl_minus3bootpins_summary.json`, `pkg_payload_vs_tree_drift.json`.
  - Owner bundle / refresh / closure: `owner_refreshed_bundle_2c594d42_audit.json`,
    `refresh_df40b6ca_summary.json`, `refresh_df40b6ca_components.json`,
    `refresh_df40b6ca_run.json`, `blocker_closure_agent28.json`.
- Report: `reports/helpers/p95-agent-28.md` (this file).

No original game binaries/media, no tokens/secrets, no iOS-port artifacts were added.

## Verification

Environment: Windows RDP `C:\dgps4-a28`, MSVC 19.44.35230.0 (VS 2022 Enterprise),
CMake + Ninja Release, Python 3.12.10, PkgTool.Core (LibOrbrisPkg 0.2.231.0),
worktrees `work\p95\wt-latest` (`agent-28/p95-latest`, HEAD `9d2fca0c`),
scratch `work\p95\wt-cand` (`agent-28/p95-cand`, `df40b6ca`), build
`work\p95\build-latest`, `work\p95\build`, `work\p95\refresh_build`.

Commands and observed results:

1. `git worktree add -b agent-28/p95-latest ... 4bf6eace` then
   `git merge --no-ff origin/agent-51/p93` → conflict only `.gitattributes` (resolved
   keeping both rules: `analysis/rev/p15_agent52_q3_scan.json -text` and
   `reports/evidence/p93/release_metadata/** -text`) → `6be3bee5`; later
   `git merge --no-ff origin/agent-2/p95` (`2c594d42`) → clean `9d2fca0c`.
2. `cmake -S .../wt-latest -B .../build-latest -G Ninja -DCMAKE_BUILD_TYPE=Release` +
   `cmake --build ... --parallel` → configure rc 0, build rc 0, 658 steps (MSVC
   warnings only, logs `work\p95\build_latest.log`).
3. `ctest --test-dir .../build-latest --output-on-failure -j 4` → **198/198 passed,
   0 failed, 54.12 s, rc 0** (`ctest_9d2fca0c_tail.txt`; `git diff --stat 6be3bee5
   9d2fca0c -- src tests tools scripts CMakeLists.txt data` is empty, so the same
   binaries cover `9d2fca0c`).
4. `python tests\assets\test_compile_gameplay_data.py` → Ran 22 tests, OK, rc 0;
   `python tools\assets\compile_gameplay_data.py --check` → `check ok: 25 datasets,
   index, and fragment match expected bytes (index ce1c8587cbdf, fragment 75ca8457adcf)`,
   rc 0 (both on `6be3bee5`/source-identical `9d2fca0c`).
5. `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir
   analysis\release_gate\final --json-out ... --tree-label "..." --quiet`:
   - on `6be3bee5` with stale p85 bundle → rc 2, BLOCKED, 15 blockers, components
     `release_artifacts/parity_original/no_placeholder/p28_runtime/p30_release/docs_claims`
     not PASS (`release_gate_committed_bundle_6be3bee5.json`);
   - on `9d2fca0c` with refreshed `2c594d42` bundle → rc 2, **BLOCKED, 19 blockers,
     release_ready False, 5 PASS / 4 FAIL / 5 BLOCKED**
     (`release_gate_refreshed_9d2fca0c.json`).
6. `python tools\ci\release_truth_gate.py --root . --with-device-selftest --json --out
   ... --md ... --quiet` → **rc 3 PENDING**, doc_counts `{pass:0, pending:12, fail:0,
   unknown:0}`, truth_errors 0, static markers all_full/all_covered, device selftest
   **116/116** (both `6be3bee5` and `9d2fca0c`).
7. `python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out ...`
   → **rc 0 PASS**, strict true, rules 10, rules_triggered 0, blockers 0, warnings 0,
   findings 0, files_scanned 292.
8. `python tools\ps4\release_gate\verify_p30_release.py --release-dir
   work\p95\p30_check_latest --expected-sha256 c1d9a22a... --expected-bytes 2784952320
   --json-out ...` (p93 release metadata + hardlinked canonical PKG) → **PASS
   mode=release checks=105/105 failed=0 errors=0 warnings=0 rc 0**;
   `--reference-dir analysis\bundle_v2` → **PASS mode=reference checks=37/37 rc 0**.
9. `python tools\ps4\release_gate\verify_p29.py --repo . --ref HEAD --out ... --json`
   → **rc 1**, `overall FAIL`, PASS 5 / FAIL 1, failing `docs_stale_contract`
   ("12 resolved, 3 p29-owned staleness failures, 1 shared-owner pending").
10. `python -X utf8 -m unittest discover -s tests/ps4 -p "test_p34_*.py"` → **Ran 47,
    FAILED (failures=1)**, `test_source_hash_matches_current_source`
    `80db1c7bc15528ef... != 7179a4b9bd1e7d48...` (rc 1).
11. Own staging audit: `python tools\ps4\p95\agent28\audit_staging_agent28.py --uroot
    work\p93\final\extract_a44\uroot --pkg ...candidate_a44\...pkg --elf
    ...drunken_goddess.elf --spec ... --extras-source ... --out ...` → **PASS 32/32,
    0 failed** on `c1d9a22a` (also re-verified PASS on the canonical artifact this
    session: `audit_p95_reverify_c1d9a22a.json`). Controls: 29/29 (28 negative + 1
    positive, canary unmodified).
12. Boot-slice positive/negative (`dg_boot_slice_cli.exe` built from merged tree,
    `--fresh` / negative hardlink tree minus 3 boot pins) → positive rc 0 title trace
    `f476557f2ade1144` ticks 2482 12/12; negative rc 1 `AssetMissing: missing asset:
    Boot.umap` tick 1 trace `8aa089cfd8f274bd`.
13. JSON validity scan (621 `.json` files) → 2 bad: BOM in
    `analysis/parity/p89_live_capture_a34/run_config.json`; non-JSON text in
    `analysis/release_gate/p95_owner/bootslice_positive.json` (added `2c594d42`).
14. Superseded refresh `df40b6ca`: build rc 0 658 steps, ctest 197/198 (known stale
    pin, fixed by `ef073ce9`), gameplay 4/22 fail, refresh 13 components / 19
    blockers (`refresh_df40b6ca_*.json`).
15. `git ls-remote origin refs/heads/main` → `eb38eb2d671d5b76367386ca4295f88bed61cb78`;
    `git merge-base --is-ancestor` rc 1 for `9d2fca0c`, `d8d0a25f`, `2c594d42` vs
    `origin/main`.

## Handoff / Next steps

No exit-0 `RELEASE_READY` evidence exists; all work below must land before sign-off
(truthful status remains BLOCKED / PENDING_CONSOLE):

1. **Fix refreshed-bundle red rows on the candidate tree:**
   - `analysis/perf/p34_ps4_build_evidence.json` pins stale source sha `80db1c7b…`;
     refresh to current `7179a4b9…` (failing `test_p34_ps4_build_evidence.py:186`).
   - Rename/convert `analysis/release_gate/p95_owner/bootslice_positive.json` (currently
     key=value text) to a `.txt` file or valid JSON; strip UTF-8 BOM from
     `analysis/parity/p89_live_capture_a34/run_config.json` (or make `validate_repo.py`
     BOM-tolerant with justification). Both cause `validate_repo.py --quick`
     `json-files` FAIL.
   - Fix `verify_p29.py` `docs_stale_contract` staleness (3 p29-owned lines in
     `docs/ps4/release_signoff.md` / `runtime_constraints.md` per agent-14) so
     `p29_device_markers` can return PASS.
   - Re-run p31 verification without the runner's 300 s full-test timeout, or raise
     the refresh step timeout, then re-commit refreshed `analysis/release_gate/final/`.
2. **Replace stale top-level `analysis/release_gate/final_verdict.json`** (still p85
   `8f615b4d…`, tree `df88f5dd`, 15 blockers) with the refreshed verdict output from
   the rerun, and update `reports/tasks/p95.md` claims to match committed bytes.
3. **Source/payload reconciliation:** commit `370f53cf…` uniform720 manifest as the
   in-tree default (currently stale `1df0c144…` everywhere), land the p93 `package_full.py`
   `--extra-file-list` / prefix fix (agent-41/agent-30 evidence) so clean merged tree
   rebuilds canonical payload fail-closed, include p16 delta `7fbce423` and OpenH264
   ON where required, then rebuild/republish the final PKG from a real 40-hex source
   commit (tag `35e15dee` is not a rebuildable descendant of declared `5ad3c14a`).
4. **Merge to main:** `origin/main` `eb38eb2d` still lacks the p93/p95 integration,
   canonical release metadata and reconciliation docs; `p30` `75e5882` remains
   unmerged. Integrator merge is required before release docs can be authoritative.
5. **PS4 console verification (cannot be done on Windows hosts):** boot canonical/
   successor PKG on a real PS4, confirm the user-reported crash is gone, record real
   device evidence for all 12 sign-off gates (`release_truth_gate.py --run-dir ...`)
   and re-run `release_gate.py` only when hardware evidence exists. Until then the
   only truthful status is **BLOCKED / PENDING_CONSOLE**.

Evidence paths are relative to repo root under `reports/evidence/p95/agent28/`; tools
under `tools/ps4/p95/agent28/`. Peer evidence cited above lives on their branches
(`agent-13`, `agent-14`, `agent-23`, `agent-30`, `agent-41`, `agent-48`, `agent-54`)
and is not committed on `agent-28/help-p95`.

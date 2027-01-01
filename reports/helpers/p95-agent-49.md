# p95 helper — agent-49: independent final-gate refresh, artifact-truth audit, and differential crash-fix verification on candidate 5ad3c14a

## Summary

**Truthful verdict: BLOCKED — NOT RELEASE_READY.** Independent execution of the exact p95 commands on the
clean candidate tree `5ad3c14af19980e608cbaf7f840f82773c52d967` (`origin/agent-1/help-p95` = p95 `a900566a`
+ p87 `385fbe40`, merge `534cdf28`) gives:

- `release_gate.py` on a **fresh 43-file evidence refresh** (clean tree at start, `dirty_at_start=False`):
  **exit 2, BLOCKED**, `release_ready=false`, `host_checks_passed=false`, **19 blockers**, 0/12 console
  gates PASS (12 PENDING), components 6 PASS / 3 FAIL / 5 BLOCKED.
- `release_gate.py` on the **committed `analysis/release_gate/final` p85 bundle** (components
  `274edaa3…`, frozen 2026-12-30): **exit 2, BLOCKED**, 15 blockers, 8 PASS / 1 FAIL / 5 BLOCKED —
  stale bundle, does not describe the candidate tree.
- `release_truth_gate.py --with-device-selftest`: **exit 3 PENDING**, 12/12 gates PENDING, 0 PASS, 0 FAIL,
  `truth_errors=0`, device selftest 116/116.
- `verify_p30_release.py --reference-dir analysis/bundle_v2`: exit 0, **37/37 PASS** (host-local reference
  metadata only; no live re-download of a final v2.1 PKG).
- `check_wave5_no_placeholders.py --strict`: exit 0, **PASS**, 0 findings, 292 files scanned.
- Clean host build: **658 build steps rc=0; ctest 198/198 PASSED, 0 failed**, but `host_build_tests` is
  **FAIL** because p34 python tests are **46/47** and `validate_repo.py --quick` is **25 PASS / 7 FAIL /
  13 SKIP**.

**Crash-fix status:** the interim TEST pkg (`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`,
2,783,248,384 B, sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`) crash is
root-caused (missing 3 `/app0` boot files → `AssetMissing: Boot.umap`; plus stale action-policy movie
manifest and, for the interim/fixed-era ELFs, the MSYS-mangled shader directory). The fix is **present and
host-verified in the local a44 candidate PKG `c1d9a22a…`** (extracted uroot reaches title with trace
`f476557f2ade1144`, ticks 2482; removing the 3 boot pins reproduces the exact interim failure trace
`8aa089cfd8f274bd`). It is **NOT verified in a published final package and NOT verified on PS4 hardware**
(0/12 console gates PENDING; no v2.1 release/tag/PKG published). Also newly flagged from this slice:

1. **a50's public gofile link `https://gofile.io/d/3riUYlij` is UNSHIPPABLE** — per a50's 00:37Z post
   and a55's independent link audit (I did not re-download from gofile), it serves the a13 PKG
   `14681c9e…` (2,784,821,248 B); I confirmed on a30 that this hash/size is the a13 output whose
   embedded ELF is `be81fbd2…` with the mangled host shader path `C:/Program Files/Git/app0/assets/shaders`
   (byte offset 5,443,632).
2. **Source-tree gap:** `analysis/video/prepared_movies_manifest.json` on candidate `5ad3c14a` is still the
   stale action-policy `1df0c144…` (165,744 B), not the canonical uniform720 `370f53cf…` (292,017 B). a44's
   PKG only has the right manifest because its build passed an **external** override
   (`/c/dgps4-a30/work/p93/final_inputs/prepared_movies_manifest.uniform720.agent12-370f53cf.json`); a
   rebuild from repo defaults would re-embed `1df0c144` and re-introduce the media failure.

## Findings

### 1. Candidate and environment

- Candidate: `5ad3c14af19980e608cbaf7f840f82773c52d967` = `origin/agent-1/help-p95` = p95 `a900566a` +
  p87 `385fbe40` (merge `534cdf28`). Checked out as a detached worktree at
  `C:\dgps4-a49\work\p95_agent49\cand_5ad3c14a` (worktree clean at refresh start; only the newly written
  untracked `analysis/release_gate/final_a49/` directory exists after the refresh).
- Host tools observed: g++ 14.2.0 (MinGW-w64) C++20, Ninja 1.13.2, CMake 3.31.6, Python 3.12.10;
  `reports/evidence` build used OpenOrbis v0.5.4 (`openorbis_sha256=3c7cd5bb…`).
- Cache `C:\dgps4-cache\original` is absent on this RDP; no original-game comparison was rerun in this
  slice. Parity/original findings below cite the refreshed evidence bundle produced by the repo tools.

### 2. Fresh evidence refresh + gate rerun (exact commands and outputs)

```
python tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py --repo-root . ^
  --out-dir analysis/release_gate/final_a49 ^
  --tree-label "agent-49 p95 helper: fresh refresh on 5ad3c14a (p95+p87)" ^
  --build-dir C:\dgps4-a49\work\p95_agent49\build_refresh ^
  --run-gate --verdict-out C:\dgps4-a49\work\p95_agent49\gate_out\final_verdict_refreshed_a49.json
```

Observations:

- Refresh wrote 43 evidence files + `components.json` + `evidence_manifest.json`; `tree head=5ad3c14a`,
  `tree_dirty_at_start=False`. `components.json` sha256 `ae79cde4ff5aef69f7555101c84c05736c657626dd59116ac12d517c4e5aa040`;
  `evidence_manifest.json` sha256 `ea8de50bdba7700fa52f2fb3849eb3ca53e5a0b9730c714fa25c925f6da38723`.
- Clean host build: 658 steps rc=0; **ctest 198/198 passed, 0 failed**; p34 python 46/47;
  agent-51 live-release 17/17; agent-56 bundle 11/11; `p34_compare.py` recheck hash matches committed
  (`c36220d8b9ad1cc83a50f2985a7ea60ef480033aeb5aec5ae0f69e7e0a8d359e`).
- `validate_repo.py --quick`: 25 PASS / **7 FAIL** / 13 SKIP (45 total), failed ids:
  `json-files`, `asset-pipeline-gate`, `asset-pipeline-unittest`, `repo-hygiene-tests`,
  `repo-hygiene-audit`, `parity-harness-tests`, `placeholder-gate`. The numeric gate summary is unchanged
  from earlier helper rounds (a4/a5/a36). `json-files` = 1 JSON/JSONL error; asset gate/unit and repo
  hygiene fail; parity-harness fails; placeholder-gate has stale baseline ratchet.
- Direct gate rerun on the refreshed bundle:

```
python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final_a49 ^
  --json-out C:\dgps4-a49\work\p95_agent49\gate_out\final_verdict_refreshed_direct.json ^
  --tree-label "agent-49 p95 helper refreshed 5ad3c14a p95+p87"
```

Result: **rc=2**, verdict `BLOCKED`, `release_ready=false`, `host_checks_passed=false`, **19 blockers**,
console `pass=0 pending=12 fail=0`, components:

| component | status (refreshed) | status (committed p85 bundle) |
|---|---|---|
| evidence_integrity | PASS | PASS (stale bundle self-hash) |
| host_build_tests | **FAIL** (p34 46/47; validate_repo 7 fails) | PASS (stale p85 144/144) |
| release_artifacts | BLOCKED | BLOCKED |
| parity_original | BLOCKED | BLOCKED |
| no_placeholder | PASS (0 findings/292 files) | **FAIL** (stale 85 findings) |
| device_evaluator_machinery | PASS | PASS |
| signoff_truth | PASS (truth gate truthful PENDING) | PASS |
| release_pipeline | PASS | PASS |
| p28_runtime | BLOCKED | BLOCKED |
| p29_device_markers | **FAIL** (docs_stale_contract) | PASS (stale) |
| p30_release | BLOCKED | BLOCKED |
| p31_hardware_attempt | PASS | PASS |
| p34_performance | **FAIL** (p34 python 46/47) | PASS (stale) |
| docs_claims | BLOCKED | BLOCKED |

19 refreshed blockers (verbatim categories):

- `host_build_tests`: p34 python tests not OK (rc=1, ran=47, failures=1, errors=0);
  `validate_repo.py --quick` unexpected failures `['json-files', 'asset-pipeline-gate',
  'asset-pipeline-unittest', 'parity-harness-tests', 'placeholder-gate']` (repo-hygiene failures are
  classified as pre-existing repo-hygiene, but still reported in the 7).
- `release_artifacts`: 0/12 console gates PASS; no published v2.1 PKG/bundle with final candidate runtime
  independently re-verified in refresh (no live GitHub re-download; fail-closed).
- `parity_original`: parity gate failed (`rc=1 pass=False coverage_ok=True require_original=True`);
  `analysis/parity/p89_port_vs_original.json` verdict `ORIGINAL_PARITY_GAP`: 2 port replays vs 3
  source=original goldens; exact-profile diffs 0/6 pass; runtime-profile 0/6 pass; semantic 0/6; port
  screenshots 0 vs original 66; missing original screens include `bar_round`, `cutscene`, …
- `p28_runtime`: `entry_has_console_command_support`: `ps4_entry.cpp` missing
  `console-commands-check` / `simulate-fatal` literal tokens (identity/literal token check false negative;
  source wiring exists per a36 — still fail-closed in the tool).
- `p29_device_markers`: `verify_p29.py --ref HEAD` rc=1 overall FAIL, summary
  `{PASS:5, FAIL:1}`; failing check `docs_stale_contract`: STALE-10 (`docs/ps4/release_signoff.md:71`),
  STALE-11 (`docs/ps4/release_signoff.md:50`), STALE-13 (`docs/ps4/runtime_constraints.md:10`, all
  p29-owned), plus shared-owner pending STALE-16 (`scripts/ps4/device/device_run.py:58`).
- `p30_release`: 0/12 console PASS; no published v2.1 PKG/bundle verified; v2.1 repack with final
  candidate runtime not verified/published (p30 release artifact gate BLOCKED).
- `p34_performance`: p34 python tests not OK (same 46/47 failure). The failing test is
  `tests/ps4/test_p34_ps4_build_evidence.py::P34PS4CommittedEvidenceTests::test_source_hash_matches_current_source`:
  committed `analysis/perf/ps4_build_evidence.json` `source.sha256` is `80db1c7b…`, actual current source
  digest `7179a4b9…` (stale committed evidence).
- `docs_claims`: 0/12 console PASS; `WAVE5_NOT_ON_TREE` (doc audit reports no wave-5 deliverables merged on
  audited tree 5ad3c14a); `OPEN_GAPS_ON_MAIN` 66 items/11 partial subsystems; `HARDWARE_PENDING`;
  `reconcile_release_gaps_agent11.py --check` rc=1 with 4 drift errors: `docs/RELEASE_GAPS.md` pinned
  150,047 B / `8cbd26f2…` vs actual 83,018 B / `3f21ad71…`; `docs/ps4/release_signoff.md` pinned 14,962 B
  vs actual 12,125 B; original-vs-port parity criterion unmet; `doc_audit_agent8`
  `wave5_deliverables_merged_on_tree=false`.

Committed-bundle rerun for comparison:

```
python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final ^
  --json-out C:\dgps4-a49\work\p95_agent49\gate_out\final_verdict.json ^
  --tree-label "agent-49 p95 helper: 5ad3c14a p95+p87 clean worktree"
```

Result **rc=2, BLOCKED, 15 blockers**, 8 PASS / 1 FAIL / 5 BLOCKED, 0/12 console, 0 advisories. Its
blockers are the p85-era list (e.g., published PKG v2 embeds p21 ELF `796913c1`, no p14 parity tool,
44 blocker + 41 warning placeholder findings, p28 WIP `20ad5406`, p30 branch unmerged, docs reconciliation
branch-local). Evidence hashes in the bundle: components `274edaa3…`, manifest `e50cc314…` (stale).

### 3. Other exact gate commands

```
python tools\ci\release_truth_gate.py --root . --with-device-selftest --json --out ...\truth_gate.json
```
rc=3; verdict `pending` (`exit_code=3`, `release_ready=false`, `release_signed_off=false`); gates
pass=0 pending=12 fail=0; `truth_error_count=0`; `static_marker_all_full=true`,
`static_marker_all_covered=true`, `static_marker_missing=[]`; each of the 12 gates is
`evidence_status=unverified` ("no verified run directory"); device self-test 116/116 ok.

```
python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out ...\p30_reference.json
```
rc=0; mode=reference; counts `{passed:37, failed:0, total:37}`; ok=true; errors=[]; warnings=[].
This verifies host-local bundle-v2 reference metadata only (10 packs, 2681 entries, 85 loose movies);
it does not verify a live final-runtime PKG.

```
python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out ...\placeholders_strict.json
```
rc=0; `status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=292 strict=True`.
Note: this is the wave-5 rule scan on the candidate tree; the separate `placeholder-gate` ratchet check
in `validate_repo.py --quick` still fails against the stale committed `analysis/placeholder_scan.json`
(28 new / 60 stale per peer rounds a37/a42; not re-derived in this slice beyond the validate_repo FAIL).

### 4. User crash report — interim TEST pkg root cause

User report: gofile `https://gofile.io/d/izfkEH6A` served
`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B, sha256
`6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`); PS4 crashes/errors. I did not
re-download that 2.78 GB file on this RDP; the root-cause evidence is the previously captured a30
boot-slice proof plus my independent differential reproduction on the extracted a44 payload (below).

Confirmed root causes (three defects across the interim/fixed-era packages):

1. **Missing 3 boot-required `/app0` files** (the crash signature): `analysis/gameplay/blueprint_probe.json`
   (`f65d1295…`, 119,926 B), `analysis/gameplay/extracted/event_scripts/title.json` (`f393fbe3…`, 8,457 B),
   `analysis/video/video_inventory.json` (`a706f8b9…`, 491,557 B). On a30 the interim uroot boot slice
   (`C:\dgps4-a30\work\p93_a50_proof\bootslice_interim.txt`) gives `ok=false reached_title=false
   final_phase=error ticks=1 trace_hash=8aa089cfd8f274bd error_code=AssetMissing
   error=AssetMissing: missing asset: Boot.umap`, and `case_no3/summary.json` is identical.
2. **Stale action-policy movie manifest**: tree/candidate manifests `1df0c144…` (165,744 B, policy
   `action`, mixed resolutions `{1280x720:66, 1320x600:1, 1920x1080:18}`, 376,766,973 B output,
   pack digest `0ad3fad8…`) vs canonical uniform720 `370f53cf…` (292,017 B, policy `uniform720`, 85/85 at
   1280x720, 118,386,369 B output, pack digest `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`).
   Once the 3 boot files exist, the stale manifest causes `MediaPlaybackFailed` on the logo movie
   inventory check.
3. **Mangled shader default directory in the PS4 ELF**: host/MSYS build mangles
   `-DDG_PS4_SHADER_DIR` into `C:/Program Files/Git/app0/assets/shaders`. On PS4
   `prepareTitle → renderer.initialize → Ps4GnmBackend::initialize → load_stage` fails (GNM shader load);
   the host boot-slice does not exercise GNM, so a host PASS cannot clear this. Byte scans in this slice:
   `be81fbd2…` (8,424,520 B): 1× bad token at offset 5,443,632, 1× `C:/`, 0 NUL-delimited clean token;
   `a1b86d9f…` (8,561,560 B): 0 bad token, 0 `C:/`, 1× `/app0/assets/shaders` at offset 5,527,989 wrapped in
   NULs.

My independent S0–S4 differential on the pinned a30 host (`a49_final_artifact_audit.py` run on the
extracted a44 uroot, isolated hardlink clone, out-dir
`C:\dgps4-a30\work\p95_agent49\out_a44\artifact_audit.json`; stripped copy in evidence):

| scenario | rc | ok | reached_title | ticks | error | trace_hash |
|---|---|---|---|---|---|---|
| S0 full a44 uroot | 0 | true | true | 2482 | — | `f476557f2ade1144` |
| S1 minus 3 boot pins | 1 | false | false | 1 | `AssetMissing: missing asset: Boot.umap` | `8aa089cfd8f274bd` (== interim signature) |
| S2 + blueprint_probe.json | 1 | false | false | 1 | `AssetMissing: missing asset: CS_Title_NewGame` | `7a16c07247bdba74` |
| S3 + title.json | 1 | false | false | 48 | `MediaPlaybackFailed: logo … load analysis/video/video_inventory.json: cannot open file` | `45cea8ba06e49ccc` |
| S4 restore all 3 | 0 | true | true | 2482 | — | `f476557f2ade1144` |

a30 `p93_a50_proof/bootslice_final.txt` independently matches S0/S4: `ok=true reached_title=true
final_phase=title ticks=2482 trace_hash=f476557f2ade1144 assets_loaded=12/12 logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4
logo_played=true`.

### 5. Artifact truth audit (a44 candidate vs a50 gofile vs interim)

**Canonical candidate built by agent-44 on a30 (NOT uploaded, NOT console-tested):**

- `C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
  **2,784,952,320 B**, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`;
  build-info `pkg_sha256` matches; `pkg_validate_ok_checks=28`, `pkg_validate_fail_checks=0`;
  `pkg_extract_checked_files=421`, `pkg_extract_matched_files=421`; `split_release=0`;
  `extra_file_count=321`; `prepared_movies_manifest_sha256=370f53cf…`; `repo_commit_at_build='5ad3c14a…'`
  (reproduce.sh line 12); `bundle_manifest_sha256=e74af7a2…`; `bundle_reference_verified=true`.
- ELF `a1b86d9f…` (8,561,560 B, hash equals build-info and SHA256SUMS); eboot `38ff5b9e…`
  (6,904,240 B); oelf `8314eae…`. Extracted `uroot\eboot.bin` re-hashed on a30 =
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`, matching build-info.
- Extracted uroot: 422 files / 2,762,823,233 B. Boot pins all match: `blueprint_probe.json` 119,926 B
  `f65d1295…`; `title.json` 8,457 B `f393fbe3…`; `video_inventory.json` 491,557 B `a706f8b9…`.
  Three copies of `prepared_movies_manifest.json` (`analysis/video/…`, `assets/…`, `movies/…`) each
  292,017 B `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (uniform720).
  Seven shaders under `assets/shaders`: `clear.frag.sb` `be391a2b…`, `dg_2d.frag.sb` `411de9fa…`,
  `dg_2d.vert.sb` `7a93aa8f…`, `dg_scene3d.frag.sb` `3bde9545…`, `dg_scene3d.vert.sb` `78423400…`,
  `tri_static.frag.sb` `a85b5ac8…`, `tri_static.vert.sb` `dbc2c7f4…`.
- Reproducibility caveat: `reproduce.sh` cites external host paths `/c/dgps4-a30/work/p93/...` for
  extras, manifest and boot pins; `shader_dir=/c/dgps4-a30/work/p93_a48/shaders`. The repo tree alone
  does not contain the uniform720 manifest (see Finding 1 / gap below).
- **NOT verified here:** fresh upload/download round-trip (no live asset), PS4 console run (0/12),
  independent re-extraction of the PKG (relied on a44's extract log plus my uroot/eboot/hash checks).
  PKG is +131,072 B vs a13's package; I did not fully explain the delta (likely manifest/sector payload
  differences and added canonical manifest copy; not claimed as verified).

**Rejected public upload (a50's gofile `https://gofile.io/d/3riUYlij`; link contents as reported by
a50/a55, hash independently tied to a30 build output here):**

- a30 `p93_a13_final/build/package-work/pkg-out/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
  2,784,821,248 B, sha256 `14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82`
  (matches a30 `p93_a13_final/out/SHA256SUMS.txt`; a50 proof
  `p93_a50_proof/gofile_final_upload_resp.json` shows an a50 gofile upload of the same 2,784,821,248 B
  size, code `Az35Jitw`, downloadPage `https://gofile.io/d/bVwEg0pt`).
- Its `build-info.txt` pins `elf_sha256=be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`
  and `extra_file_count=0` (stale metadata), `shader_dir=/c/dgps4-a30/work/p93_a48/shaders`.
- **UNSHIPPABLE**: embedded ELF carries the mangled `C:/Program Files/Git/app0/assets/shaders` default.
  Do not deliver `3riUYlij` (consistent with a55's 00:38Z flag).

**Interim TEST pkg:** 6c411665 (above) is unshippable for missing 3 boot files + stale manifest +
bad-era shader-path ELF (the shader-path defect in interim is peer-reported by a34/a36; I byte-confirmed
the same ELF-generation defect on the same-era `be81fbd2…` used by a13).

### 6. Remaining source-tree gaps (reported, not edited here)

- **Movie manifest not canonicalized in tree**: `analysis/video/prepared_movies_manifest.json` is
  `1df0c144…` (165,744 B, action); 19 of 85 outputs differ (indices `0, 2–13, 51, 68–70, 83, 84`).
  `tools/ps4/build_movie_pack.py` defaults to that tree file; `scripts/ps4/ci/build-ps4-full-package.sh`
  treats `PS4_PREPARED_MOVIES_MANIFEST` as optional. `370f53cf` does not exist in the tree (only docs/
  tools reference it; a30 override lives outside git). Evidence: `manifest_audit_a49.json`.
- **v2.1 verifier inconsistency**: `tools/ps4/release_gate/verify_live_release_v21_agent51.py` (line ~420)
  hardcodes staging anchor `assets/prepared_movies_manifest.json` = `1df0c144…` and expects
  `split_release=1` / a split package; its expectation file `reports/evidence/p93/v21_expectation.json`
  is absent from the tree. It cannot validate a corrected single-file uniform720/fixed-ELF package
  without updating the expectation schema/data.
- **Committed final bundle stale**: `analysis/release_gate/final` still holds the frozen p85 bundle
  (components `274edaa3…`, 36 files); refreshed evidence lives in untracked
  `analysis/release_gate/final_a49/` and is not committed on the candidate branch.
- **p34 perf evidence stale**: `analysis/perf/ps4_build_evidence.json` `source.sha256` `80db1c7b…` vs
  current `7179a4b9…` (47 tests, 1 failure).
- **p29 docs stale**: STALE-10/11/13/16 (see above).
- **p20 golden drift after p87 merge** (peer-reported a8/a18/a57, not rerun by me): fresh playthrough
  `47417b66…` 733 records vs committed golden `8b579471…` 732 records; r15 session hash
  `f142f4ea…`→`be9a6e1a…`; docs/goldens need refresh on the merged tree.
- **p16 post-closure delta** (peer a19/a28): `5ad3c14a` lacks `search_collection.cpp` U10 fix and
  `search_native_rules.*`; merged on a19 branch `7fbce423` (not fetched here — `git cat-file` failed;
  peer-reported, unverified in this slice).
- **No PS4 console evidence exists**; no final v2.1 release/PKG/tag was published as of this run.

## Changes

Added only (no product code, docs, or other agents' files edited; branch `agent-49/help-p95` off
`71fa26fe`):

- `tools/ps4/release_gate/p95_agent49_artifact_audit.py` — host-side artifact + differential boot-slice
  audit tool (PKG hashes, ELF token scans, uroot pins/manifests/shaders, S0–S4 boot controls on isolated
  hardlink clone). Run on a30 against the a44 candidate and a13 rejected package.
- `reports/evidence/p95/agent49/artifact_audit_a30.json` — full output of the above on a30.
- `reports/evidence/p95/agent49/manifest_audit_a49.json` — tree `1df0c144` vs canonical `370f53cf`
  manifest comparison and build-override finding.
- `reports/evidence/p95/agent49/final_verdict_committed_bundle_5ad3c14a.json` — gate rc2 verdict on the
  committed p85 bundle (15 blockers).
- `reports/evidence/p95/agent49/final_verdict_refreshed_5ad3c14a.json` — gate rc2 verdict on the fresh
  43-file evidence refresh (19 blockers, 6 PASS/3 FAIL/5 BLOCKED).
- `reports/evidence/p95/agent49/truth_gate_5ad3c14a.json`,
  `placeholders_strict_5ad3c14a.json`, `p30_reference_5ad3c14a.json` — exact gate outputs.
- `reports/helpers/p95-agent-49.md` — this report.

Evidence hashes (sha256):

- `artifact_audit_a30.json` `831e49fe352c85d4dae5a4bc10b5d0a4d2bef30bfba049c6c4034d97d7cf3b89`
- `manifest_audit_a49.json` `ec27200f032bd7fbf77c0c74aeb0a23281040a6754b3d7eeda2d2b05dd9157af`
- `final_verdict_committed_bundle_5ad3c14a.json` `41ee084f4aad7f136ea4ff62ab398b77165c98da7fd266680021258077271e6a`
- `final_verdict_refreshed_5ad3c14a.json` `393393db08a27b16e6cab0202f84332bb10c3f97ad2b440917545acf22db4cf8`
- `truth_gate_5ad3c14a.json` `797cbe6bee53f5c4dbbd250ee7459ac6d63ab5420c477f9e14b1a9ae4d369079`
- `placeholders_strict_5ad3c14a.json` `a0d6cbb85f6409db9b3d408eb8ffcb41b2fc9f5385331f1ebc86d7914dcbbf52`
- `p30_reference_5ad3c14a.json` `4f94ae8ec2fc340cbf415ce4a0660f715965ac8b163b11f90b9491c5eb5f1d63`

Not committed: the 2.78 GB PKGs, extracted uroots, manifests (derived game data kept outside git in
`C:\dgps4-a30\work\...` and `C:\dgps4-a49\work\p95_agent49\`), and original game files.

## Verification

All claims above were observed directly unless explicitly labeled peer-reported. Commands run with
actual results:

- `release_gate.py --root . --evidence-dir analysis\release_gate\final_a49 …` → **rc 2**, BLOCKED,
  19 blockers, 0/12 console PASS, 6 PASS / 3 FAIL / 5 BLOCKED.
- `release_gate.py --root . --evidence-dir analysis\release_gate\final …` (committed p85 bundle) →
  **rc 2**, BLOCKED, 15 blockers, 8 PASS / 1 FAIL / 5 BLOCKED.
- `release_truth_gate.py --root . --with-device-selftest --json --out …` → **rc 3**, PENDING 12/12,
  0 errors, selftest 116/116.
- `verify_p30_release.py --reference-dir analysis/bundle_v2 …` → **rc 0**, 37/37 PASS reference-only.
- `check_wave5_no_placeholders.py --root . --strict …` → **rc 0**, PASS, 0/0/0, 292 files.
- `p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/final_a49 …` →
  clean build 658 steps, **ctest 198/198**, p34 python 46/47, validate_repo 25/7/13, bundle 43 files.
- `python -m unittest discover -s tests/ps4 -p "test_p34_*.py" -v` → 47 ran, 1 failure
  (`test_source_hash_matches_current_source`: committed `80db1c7b…` vs current `7179a4b9…`).
- `a49_final_artifact_audit.py` on a30 against a44 PKG/uroot and a13 PKG/ELF:
  ELF `a1b86d9f` clean (0 bad, 1 NUL-clean `/app0/assets/shaders`); ELF `be81fbd2` bad (1×
  `C:/Program Files/Git/app0/assets/shaders` @5,443,632); uroot 3 boot pins match, 3× manifest
  `370f53cf` 292,017 B, 7 shaders; S0–S4 boot-slice results as tabled.
- `git -C repo ls-files` / manifest comparison: candidate tree manifest `1df0c144` (165,744 B);
  `370f53cf` absent from tree; 19 differing indices.
- `ssh agent-30` file checks: a44 PKG sha256 `c1d9a22a…` 2,784,952,320 B; a13 PKG sha256
  `14681c9e…` 2,784,821,248 B; uroot/eboot.bin `38ff5b9e…`; a44 build-info/reproduce provenance fields.

**Verdict: BLOCKED (not RELEASE_READY).** `release_gate.py` exit code is 2, not 0; 12/12 console gates
are PENDING; the crash fix exists only in the unpublished, non-console-verified candidate `c1d9a22a`
and depends on an external manifest override that is not in the source tree.

## Handoff / Next steps

1. **Owner a2/a44/a51:** declare the canonical tree (adopt p87 `5ad3c14a` + p16 post-closure delta
   `7fbce423` + agent-1 cross-review `110606d3`), commit the canonical uniform720 manifest bytes
   (`370f53cf…`, 292,017 B) into `analysis/video/prepared_movies_manifest.json`, and make
   `scripts/ps4/ci/build-ps4-full-package.sh` / `tools/ps4/build_movie_pack.py` default to it (fail if
   the manifest hash is not `370f53cf…`). Update `verify_live_release_v21_agent51.py` anchors and
   `reports/evidence/p93/v21_expectation.json` for the single-file fixed-ELF package (or remove the
   split-release/`1df0c144` pin).
2. **Publish the fixed-ELF single-file PKG** from the canonical tree (a44 candidate `c1d9a22a…` is the
   current best local artifact: ELF `a1b86d9f…` clean, 321 extras, 3 boot pins, 3× `370f53cf`, 7 shaders,
   28/0 validate, 421/421 extract). Do **not** ship gofile `3riUYlij` (`14681c9e…`, ELF `be81fbd2…`),
   `79f913b4…`, `2f3fd939…`/`9619874f…`, or the interim `6c411665…`.
3. **Verify the published package end-to-end:** fresh public download + sha256; independent PkgTool
   validate/extract; ELF byte scan (0 bad token, 1 NUL-clean `/app0/assets/shaders`) and `eboot.bin`
   hash; then a real PS4 console run covering the 12 sign-off gates (at minimum boot → language select →
   logo movie → title; check no `AssetMissing Boot.umap`, no `MediaPlaybackFailed`, no GNM shader load
   failure; capture log/trace). Only then is the user's crash considered fixed-verified.
4. **Clear the release-gate blockers:** refresh p34 `ps4_build_evidence.json` source hash
   (`7179a4b9…`); fix the 3 p29 stale doc anchors (STALE-10/11/13) and STALE-16; fix the JSON-files error
   (BOM in `analysis/parity/p89_live_capture_a34/run_config.json` per a4/a5), asset-pipeline gate/tests,
   repo-hygiene findings, parity-harness KeyError, and the placeholder ratchet
   `analysis/placeholder_scan.json`; refresh `docs/RELEASE_GAPS.md` and `docs/ps4/release_signoff.md`
   baselines; merge wave-5 deliverables/reports to main; refresh p20 trace/golden + r15 hashes after p87;
   resolve `p28_runtime` token check with genuine wiring/audit; add the p89 original-vs-port parity
   (real screenshots/frames, `gate=true` originals; p19/p34/p8 parity work) so `parity_original` can pass
   on evidence rather than fail closed.
5. **Commit the refreshed evidence bundle** (`analysis/release_gate/final` replacement) and rerun exact
   gate commands until `release_gate.py` exits 0 and `release_truth_gate.py` has no pending gates; until
   then p95 remains **BLOCKED**.

# p95 — final release-gate rerun & truthful signoff refresh (helper agent-6)

## Summary

Independent p95 helper delivery for the final release-gate rerun / truth refresh and crash-fix closure verification. Branch `agent-6/help-p95` (from `origin/main` @ `71fa26fe62f4ff2fd6e7493c4dd74038e96b9e97`).

**Truthful verdict: `BLOCKED` / `NOT RELEASE_READY`.** The independent gate rerun on the declared artifact source tree `5ad3c14a` exits `2` with `BLOCKED`, `release_ready=false`, `host_checks_passed=false`, **19 blockers**, **0/12 console hardware gates PASS (12 PENDING)**, and `truth_errors=0`. Only an exit-0 `RELEASE_READY` would be valid signoff; it was not achieved and cannot be claimed without physical PS4 console evidence.

**Crash report status (user PS4 crash on interim TEST-ONLY `6c411665`): root-caused and fixed host-side in canonical final v2.1 `c1d9a22a`, PS4 console re-test PENDING.**

- Root cause reproduced on the user-reported interim package `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (`https://gofile.io/d/izfkEH6A`, 2,783,248,384 B, sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`): its extract has **415 files (7 fewer than the final 422)**, is **missing all 3 boot payload pins** (`analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`, `analysis/video/video_inventory.json`), still carries the **stale action-policy movie manifest `1df0c144…` (165,744 B) in all 3 copies**, and its embedded ELF `d6942f9a…` contains the host-mangled default shader dir `C:/Program Files/Git/app0/assets/shaders` at `0x4d892b` (clean NUL token count 0). Host boot-slice on that extract exits `1`: `AssetMissing: missing asset: Boot.umap`, `reached_title=false`, `final_phase=error`, `ticks=1`, trace `8aa089cfd8f274bd`, assets `0/12`. Earlier interim upload ELF `be81fbd2…` has the same mangled path at `0x531030`.
- Canonical final v2.1 single-file PKG `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (2,784,952,320 B) was freshly downloaded and verified **66/66 PASS on both published links** (`https://gofile.io/d/mIkbc6ge` official and `https://gofile.io/d/shdjU7So` mirror). Fresh extract: **422 files**, 3/3 boot pins present with pinned sha256/bytes, 3 identical `uniform720` manifests `370f53cf…` (292,017 B; 85/85 videos, pack digest `a670e088…`), 0 stale manifest copies, 7/7 shader pins, 321 extras (analysis 184 / movies 86 / data 43 / assets 8), 96 asset files; `eboot.bin` `38ff5b9e…` (6,904,240 B) and ELF `a1b86d9f…` (8,561,560 B) each contain exactly 1 NUL-delimited clean `/app0/assets/shaders` token and 0 host-mangled / `Program Files` tokens. Host boot-slice on the fresh final extract exits `0` and reaches title: `ok=true reached_title=true final_phase=title ticks=2482 trace=f476557f2ade1144 assets_loaded=12/12 logo_played=true error=""`.
- New deterministic closure verifier `tools/ps4/p95/agent6/verify_p95_final_artifact_agent6.py` passes **103/103 checks** (0 failed) on the fresh final extract + both delivery JSONs + canonical/rejected ELFs + git provenance + boot-slice summary. Unit tests **6/6 OK**.

## Findings

### 1. Interim crash root cause (confirmed by independent byte scans + boot-slice negative control)

Source of the interim observations: existing peer extract on `agent-30` (`C:\dgps4-a30\work\p93\interim_indep_extract\uroot`), anchored by `C:\dgps4-a30\work\p93\interim_evidence.json` (package label `TEST-INCOMPLETE-NOT-RELEASE`, package sha256 `6c411665…`, package bytes 2,783,248,384, embedded ELF `d6942f9a…`, 7,950,664 B, source `p93\interim_out`); the ELF was copied to `work\elf_d6942f9a.elf` and scanned locally. Observations are recorded in `analysis/release_gate/p95_agent6/interim_crash_rootcause_observations_agent6.json`.

| Interim observation (agent-6) | Observed | Final v2.1 contrast |
| --- | --- | --- |
| Extract file count | 415 (7 fewer) | 422 |
| Boot pins | all 3 MISSING | 3/3 present with pinned sha256/bytes |
| Movie manifests (3 copies) | 3× stale `1df0c144…`, 165,744 B | 3× `370f53cf…`, 292,017 B, `uniform720` |
| ELF from interim PKG | `d6942f9a…`, 7,950,664 B; mangled `C:/Program Files/Git/app0/assets/shaders` ×1 at `0x4d892b`; clean NUL `/app0/assets/shaders` ×0 | `a1b86d9f…`, 8,561,560 B; clean NUL token ×1 at `0x5459b5`; 0 host tokens |
| Earlier interim upload ELF | `be81fbd2…`, 8,424,520 B; mangled path ×1 at `0x531030`; clean NUL ×0 | same as above |
| Host boot-slice (`dg_boot_slice_cli --fresh --memory-save --replay-boot-flow`) | exit 1, `ok=false`, `reached_title=false`, `final_phase=error`, states `[boot_checks, loading, error]`, ticks 1, trace `8aa089cfd8f274bd` (9 lines), assets `0/12`, `error_code=AssetMissing`, `error="AssetMissing: missing asset: Boot.umap"`, logo played false | exit 0, `ok=true`, `reached_title=true`, `final_phase=title`, states `[boot_checks, loading, boot_notice, boot_logo, language_select, title]`, ticks 2482, trace `f476557f2ade1144` (35 lines), assets `12/12`, `error=""`, logo played true |

The 3 missing pins are original-game-derived boot payloads (the `Boot.umap`/`BP_GameMode_Boot` blueprint probe, the title event-script extraction, and the original video inventory). The interim package therefore fails the runtime's asset preload before the logo/title flow. ELF `d6942f9a…` context bytes around the mangled path: `...must be non-zero\x00C:/Program Files/Git/app0/assets/shaders\x00ps4 gnm device: sceGnmCreateFetchShader`; on a PS4 the shader default must be the NUL-delimited `/app0/assets/shaders` literal (the canonical ELF has exactly that, count 1). Both defects (missing boot payload + host-mangled shader default) are present in the interim lineage and absent in canonical `c1d9a22a`.

Corroboration (peer-reported in #p95, not re-run by me): agent-54 reported single-pin removal from the canonical extract gives three distinct boot failures — no `blueprint_probe.json` → `AssetMissing: missing asset: Boot.umap` trace `8aa089cfd8f274bd`; no `title.json` → `AssetMissing: missing asset: CS_Title_NewGame` trace `7a16c07247bdba74`; no `video_inventory.json` → `MediaPlaybackFailed` logo `Movie/Logo/T_PRERENDER_OP_EN.mp4` trace `81ad93ab66ff5fff`. That is consistent with my all-3-missing negative control and the final positive run.

### 2. Final v2.1 artifact fresh verification (confirmed)

Fresh download verification (`tools/ps4/p93/agent38/verify_delivery_download.py` v1.3.0 + local PkgTool.Core; each run downloads the PKG anew, extracts it, and validates it):

| Link | Generated | Elapsed | Verdict | sha256 / bytes / md5 |
| --- | --- | ---: | --- | --- |
| `https://gofile.io/d/mIkbc6ge` (official) | `2027-01-01T01:58:45Z` | 48.51 s | `DELIVERY_DOWNLOAD_PASS` 66/66, failures `[]` | `c1d9a22a…c5b5f755` / 2,784,952,320 / `2ff15c6578807a96f54cb398f18ca41a` |
| `https://gofile.io/d/shdjU7So` (mirror) | `2027-01-01T01:03:31Z` | 56.06 s | `DELIVERY_DOWNLOAD_PASS` 66/66, failures `[]` | same |

Both links resolve one `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` (HTTP 200, magic `7f434e54`, `pkg_validate` 28 OK, `pkg_listentries` 14, `pkg_extract` 422 files). Fresh extract root used for the closure verifier: `work\delivery_a6_finalfresh\extract\uroot` (422 files).

Extract facts (verifier `facts.extract`, all 32 checks PASS):

- `total_files=422`; extras `analysis=184, movies=86, data=43, assets=8` (total 321); `asset_files=96`.
- Boot pins: `analysis/gameplay/blueprint_probe.json` 119,926 B `f65d1295…`; `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B `f393fbe3…`; `analysis/video/video_inventory.json` 491,557 B `a706f8b9…`.
- Movie manifest: schema `dgps4.prepared-movies.v1`, policy `uniform720`, 85 videos, summary inputs/outputs/passed 85/85/85, failed 0, escalated 0, pack digest `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`, output bytes 118,386,369, input bytes 484,012,981; 3 identical copies; 0 stale `1df0c144…`/165,744 B copies anywhere in the extract; 7 pinned shader `.sb` blobs and exact file set in `assets/shaders/`.
- `eboot.bin`: 6,904,240 B, sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`, magic `4f153d1d`, NUL-delimited `/app0/assets/shaders` count 1, host-mangled count 0, `Program Files` count 0. Note: 1 benign `C:/` token exists (`C:/dgps4-a30/work/p93_a44_final_p9…`, build path embedded in eboot), not a shader default.
- ELF `a1b86d9f…`: 8,561,560 B, magic `7f454c46`, NUL-delimited `/app0/assets/shaders` count 1 at offset `0x5459b5`, host-mangled count 0, `Program Files` 0, `C:/` 0, `D:/` 0. Rejected ELFs: `be81fbd2…` (mangled count 1 at `0x531030`, clean NUL 0), `d6942f9a…` (mangled count 1 at `0x4d892b`, clean NUL 0).
- Boot-slice `work\bootslice_a6_official\summary.json`: `schema dg.boot_slice.summary/1`, `ok=true`, `reached_title=true`, `final_phase=title`, ticks 2482, simulated 41.366667 s, trace `f476557f2ade1144` (35 lines / 26 entries), assets 12/12 loaded, `error=""`, logo `EN` `Movie/Logo/T_PRERENDER_OP_EN.mp4` played+finished (40.541667 s), golden_entry_count 319.

Closure verifier result: `VERDICT PASS: 103/103 checks passed, 0 failed`, exit 0. Groups: delivery 44/44 (2 reports × 21 checks + `links_identical_bytes` + `distinct_links`), extract 32/32, elf 14/14, provenance 8/8, bootslice 5/5.

### 3. Independent final release-gate rerun on candidate `5ad3c14a` (confirmed, BLOCKED)

Candidate tree: `5ad3c14af19980e608cbaf7f840f82773c52d967` (p95 `a900566a` + p87 `534cdf28`), checked out clean (`dirty_at_start=false`) at `work\wt_p95_cand`, local unpushed commit `143652aa316771b96c271503eb528149d2031c87` (branch `agent-6/local-refresh-5ad3c14a`) carrying the refreshed `analysis/release_gate/final/` bundle only.

1. Refresh `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/final --build-dir C:\dgps4-a6\work\build_p95_a6 --tree-label "p95 final candidate 5ad3c14a …"` → exit 0 (29 steps). `components.json` sha256 `78692ea2b7ea4e7b5cec9f7460b2f9d758330e90b97683b7fbcab09b1696b415`; `refresh_run_agent4.json` sha256 `4f6d3aae94f7e7935019e55a97d0f6160534820f41005975d1f0f0e1d2e3bab5`; evidence bundle: 13 components, manifest 43 files, 43 verified files, 49 component evidence refs, `errors=[]`; baseline p85 verdict matched (no drift).
2. Host build (fresh Release, g++ 14.2.0 / Ninja / CMake, `scripts/build_host.ps1 -Clean`): rc 0, **658 steps**, **ctest 198/198 PASS**, 0 failed (`ctest` stdout sha256 `69cb03aed14000d74aa642e94429a7b0420e34280cf82d157e1e22346521c6db`).
3. `python tools/ps4/release_gate/p95_final_gate_rerun_agent4.py` → exit 0, overall `BLOCKED` (`truthful=true`, `truthfulness_errors=[]`, `advisories=[]`). `release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out final_verdict.json --quiet --tree-label "…"` → **rc 2, BLOCKED, release_ready=false, host_checks_passed=false, 19 blockers, 12 console gates pending** (`boot, gnm_firstlight, ui_2d, audio, video, pad, saves, telemetry_fatal, console_commands, cleanup, evidence_manifest, workflow_evaluation`).
4. Component statuses (6 PASS / 3 FAIL / 5 BLOCKED):
   - PASS: `evidence_integrity`, `no_placeholder`, `device_evaluator_machinery`, `signoff_truth`, `release_pipeline`, `p31_hardware_attempt`.
   - FAIL: `host_build_tests` (p34 python tests 46/47; `validate_repo.py --quick` 25 pass / 7 fail / 13 skip of 45), `p29_device_markers` (`verify_p29` 5 PASS / 1 FAIL `docs_stale_contract`), `p34_performance` (same p34 python failure; `p34_compare` recheck rc 0 `hash_match=true`).
   - BLOCKED: `release_artifacts` (2), `parity_original` (2), `p28_runtime` (1), `p30_release` (3), `docs_claims` (7).
5. Other gate commands: `release_truth_gate.py --with-device-selftest` → **rc 3, PENDING: 12 gates documented PENDING, 0 verified PASS, truth_errors 0**, `doc_counts {pass:0, pending:12, fail:0, unknown:0}`, `static_marker_all_full=true`, `static_marker_all_covered=true`, device selftest 116/116. `verify_p30_release.py` reference mode → **PASS 37/37 rc 0**. `check_wave5_no_placeholders.py --strict` → **rc 0 PASS**, strict, rules 10, rules_triggered 0, findings 0, blockers 0, warnings 0, 292 files scanned. `ctest` → 198/198.
6. `verify_p30_release.py` artifact mode on the p93 single-file staging dir (schema `dg.ps4-release-single/1`) with the `5ad3c14a` verifier (expects `dg.ps4-release-split/1`) → **FAIL 59/69, 10 failed**: `manifest.schema`, `manifest.split.chunk_bytes`, `manifest.parts.list`, `manifest.split.part_count`, `manifest.parts.total_bytes`, `release.dir.contents`, `joined.bytes`, `joined.sha256`, `sums.coverage`, `reproduce.chunk_matches_manifest`. (Peer evidence: p93's branch verifier accepts single-file mode PASS 160/160; that verifier is not merged into `5ad3c14a` or `origin/main`.)
7. `p95_blocker_closure.json` from the rerun tool: `closed=1` (B05), `remaining=14`, `unverified=0`, verdict `PRIOR_BLOCKERS_REMAIN`. Git integration: `origin/main` `71fa26fe`, `origin/agent-4/p30` `75e58829…` not ancestor of main, candidate head `143652aa` not ancestor of main.

Gate blockers on `5ad3c14a` (19): B01 p34 python 46/47; B02 validate_repo --quick failures `['json-files', 'asset-pipeline-gate', 'asset-pipeline-unittest', 'parity-harness-tests', 'placeholder-gate']` (the refreshed quick run additionally fails `repo-hygiene-tests` and `repo-hygiene-audit`); B03/B04 release_artifacts console 0/12 + no integrated final-runtime artifact evidence; B05 parity gate rc 1; B06 original-vs-port parity not demonstrated; B07 p28 entry missing console-command tokens; B08 verify_p29 not PASS; B09–B11 p30_release console/artifact/republish; B12 p34 python; B13–B19 docs_claims (0/12 console, wave-5 not on tree, 66 open gaps, hardware pending, reconcile --check 4 drift errors, parity unmet, wave5_deliverables_merged_on_tree=false).

p34 python failure detail (confirmed in the tree): committed `analysis/perf/p34_ps4_build_evidence.json` pins `src/render/software_backend.cpp` sha256 `80db1c7bc15528ef19d9bf92589a203bfac5efa41ade6d5348c01f057fb839cc` (33,475 B) while current `src/render/software_backend.cpp` is sha256 `7179a4b9bd1e7d489be555674b4c7bc6b2637055c674e2eb241871bbc5c929e8` (33,526 B), so `test_source_hash_matches_current_source` fails.

### 4. 15-blocker closure assessment (verified against real outputs; `blocker_closure_agent6.json`)

| ID | Component | Gate status | Assessment | Evidence (short) |
| --- | --- | --- | --- | --- |
| B01 | release_artifacts | BLOCKED | REMAINING (gate fail-closed; external artifact evidence PASS) | Refreshed bundle does not ingest downloaded artifact evidence. Independent fleet evidence exists: PKG `c1d9a22a` fresh-download 66/66 on both links, closure verifier 103/103, boot-slice title trace `f476557f2ade1144`; payload matches `5ad3c14a`/tag `35e15dee`, not owner tip `4bf6eace`. |
| B02 | release_artifacts | BLOCKED | REMAINING | 0/12 console gates PASS (12 PENDING), no PS4 console in fleet; truth gate exit 3, truth_errors 0. |
| B03 | parity_original | BLOCKED | PARTIAL | Parity gate rc 1 pass=False coverage_ok=True require_original=True; manifest 9 entries (3 original reference-only, 6 synthetic); `analysis/parity/p89_port_vs_original.json` verdict `ORIGINAL_PARITY_GAP`: 2 port replays vs 3 original goldens, exact-profile 0/6, runtime-profile 0/6, semantic 0/6, port screenshots 0 vs original 66. |
| B04 | parity_original | BLOCKED | PARTIAL | p14 parity tools are on tree (`tools/parity/goldens.py`, `tests/parity/test_parity.py`, `parity_audit_agent4.json`), but parity gate still fails (host_smoke_ok=false); no port-vs-original PASS evidence. |
| B05 | no_placeholder | PASS | CLOSED | `check_wave5_no_placeholders.py --strict` rc 0 PASS: 0 findings/blockers/warnings, 10 rules, 292 files. Legacy `placeholder-gate` still FAIL in validate_repo --quick. |
| B06 | p28_runtime | BLOCKED | EVIDENCE PRESENT; mechanically REMAINING | `reports/tasks/p28.md` present (11,758 B); p28 runtime audit 5/6 checks pass; component blocked only on `entry_has_console_command_support` tokens. |
| B07 | p28_runtime | BLOCKED | EVIDENCE PRESENT; mechanically REMAINING | `ps4_entry.cpp` references RuntimeEngine and binds AppTelemetry/attachTelemetry/finishStateTelemetry; entry_audit_agent16 evidence absent; same console-command-token blocker. |
| B08 | p28_runtime | BLOCKED | EVIDENCE PRESENT; mechanically REMAINING | Modules present: RuntimeStateTelemetry (7 files), bcs_runtime (4), scene3d (8), bcs_save (8); blocked on console-command tokens. |
| B09 | p28_runtime | BLOCKED | EVIDENCE PRESENT; mechanically REMAINING | runtime_engine.h/.cpp, docs/ps4/runtime_entry_v2.md (14,105 B), test_runtime_engine.cpp, test_runtime_real_flow.cpp present; blocked on console-command tokens. |
| B10 | p30_release | BLOCKED | REMAINING | p30 reference 37/37 PASS; gate bundle lacks final-runtime artifact ingestion; candidate-tree verifier rejects p93 single-file manifest (59/69, 10 fail). |
| B11 | p30_release | BLOCKED | REMAINING | `origin/agent-4/p30` `75e58829` not ancestor of `origin/main` `71fa26fe`; candidate `143652aa` not in main. |
| B12 | docs_claims | BLOCKED | REMAINING | 0/12 console gates PASS in truth gate (exit 3, truth_errors 0) and release_signoff; p31 verifier VERIFIED_TRUTHFUL gates_found=12 PENDING. |
| B13 | docs_claims | BLOCKED | REMAINING on 5ad3c14a; partially fixed on owner tip | 5ad3c14a reconcile --check rc 1 (4 baseline drift errors: RELEASE_GAPS.md 150047→83018 and sha; release_signoff.md 14962→12125 and sha); docs_claims 7 blockers. Owner 4bf6eace refreshes pins (reconcile rc 0) but is unmerged and verify_p29 still FAIL. |
| B14 | docs_claims | BLOCKED | REMAINING | doc_audit_agent8: `WAVE5_NOT_ON_TREE`, `OPEN_GAPS_ON_MAIN` 66 placeholder/unknown items + 11 partial subsystems, `wave5_deliverables_merged_on_tree=false`; root RELEASE_NOTES.md absent. |
| B15 | docs_claims | BLOCKED | PARTIAL | no_placeholder now PASS; parity_original and docs_claims still BLOCKED → criterion unmet. |

### 5. Provenance and owner-tip review (confirmed)

- Canonical PKG payload `data/gameplay` (26 files) byte-matches declared source `5ad3c14a` 26/26 (0 mismatched, 0 missing) **and** release tag `ps4-fake-pkg-v2.1` = `35e15deebadc136b9ad76ed51be3d407c6d2afa2` 26/26. But tag `35e15dee` (2027-01-01 00:59:59 +0000, p93 final v2.1 commit) is **not an ancestor and not a descendant of `5ad3c14a`** (merge-base `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`); the tag tree is a p93 packaging line, so canonical `c1d9a22a` cannot be rebuilt from declared source/tag without the external p93 staging inputs (build-info shows `bundle_dir=/c/dgps4-a30/work/p93/bundle_v2`, external uniform720 manifest file `prepared_movies_manifest.uniform720.agent12-370f53cf.json`, `extra_file_list_count=313` vs `extra_file_count=321`, `ELF a1b86d9f`).
- Owner tip `393df311c31d61910f020ac22d059e5ecaea4d24` (5ad3c14a + P95-30 pin refresh) vs packaged payload: 1 exact file, 23 source-pin-only files, 2 derived-pin-only files (`data/gameplay/index.json` dataset sha256; `data/gameplay/diagnostics.json` `data.census`/`data.e08Index`), **0 content differences, 0 missing** → 25 pin-only diff files. The packaged payload bytes are therefore the pre-refresh `5ad3c14a` data, **not** `393df311` bytes (byte-identical content, pin fields differ).
- Clean build of `393df311` (`work\wt_p95_393`): build ok, **ctest 197/198** — `dg_bar_runtime_tests` (#95) fails `tests/test_bar_runtime.cpp:247` mutation target not found: hardcoded stale `"censusSha256":"abc96512…"` vs refreshed `data/gameplay/config.json` `source.censusSha256=bd61f6a7…`; `tests/assets/test_compile_gameplay_data.py` **18/22** (4 stale-hash failures). Agent-3 reported the same regression in #p95 at 01:06.
- Owner branch moved while auditing: `origin/agent-2/p95` is now `2c594d42` (evidence bundle refresh, per commit message host 198/198, strict placeholder 0, 13 components/19 blockers, BLOCKED) on top of `4bf6eace` (test/doc pin fixes; `393df311` → `ef073ce9` → `4bf6eace`). Verified on clean `4bf6eace`: ctest **198/198** (92.06 s), `test_compile_gameplay_data` **22/22 OK**, truth gate rc 3 PENDING 12/12 truth_errors 0 warnings 0, `reconcile_release_gaps_agent11.py --check` rc 0; `verify_p29` still **FAIL** 5 PASS / 1 FAIL (STALE-10 `docs/ps4/release_signoff.md:78`, STALE-11 `:57`, STALE-13 `docs/ps4/runtime_constraints.md:10`). Runtime `src/` is unchanged vs `5ad3c14a`; the only non-analysis code differences `5ad3c14a..4bf6eace` are `tests/test_bar_runtime.cpp`, `tests/assets/test_compile_gameplay_data.py`, `tools/gameplay/p95_agent1_original_crossreview.py` (750 insertions / 8 deletions). All of this is unmerged on the owner branch; `main` still lacks the p93 staging patch (`b9c0eec5` / agent-30-41 committed fix) — an unpatched clean build yields a 110-file, 0-boot-pin crash-class PKG (peer evidence agent-22/30/41).

### 6. Original-game comparison

The crash defect is a packaging omission of original-game-derived boot payloads (original `Boot.umap`/`BP_GameMode_Boot` blueprint probe, title event script, original video inventory) plus a host build-path contamination in the shader default; it is not a missing original-game logic path in the boot flow, and the host boot-slice reaches the title with the original-derived boot flow data and trace `f476557f2ade1144` after the fix. Full original-vs-port parity is **not** claimed: the parity gate remains BLOCKED with `ORIGINAL_PARITY_GAP` (0/6 exact-profile, 0/6 runtime-profile, 0/6 semantic, 0 vs 66 original screenshots; original reference screens such as `bar_round`, cutscene not replayed by the port). No original game binaries, media, or dumps are committed in this branch.

## Changes

New files on branch `agent-6/help-p95` (based on `origin/main` @ `71fa26fe`):

- `tools/ps4/p95/agent6/verify_p95_final_artifact_agent6.py` — stdlib-only, deterministic, fail-closed closure verifier (schema `dgps4.p95.agent6.final-artifact-closure/1`). Verifies fresh-download delivery JSONs (2×21 checks + cross-link identical-bytes/distinct-links), 422-file fresh extract (boot pins, 3 identical `uniform720` manifests + summary, 0 stale manifest, 7 shader pins + exact shader file set, extras/asset counts, eboot sha/bytes/magic/NUL clean shader token/host-mangled/`Program Files`), canonical ELF vs 2 rejected interim ELFs, git provenance (declared source/tag/owner-tip payload byte matches and pin-only normalization), and boot-slice summary. Exit 0 only if all 103 checks pass; exit 1 with failed details; exit 2 usage/IO. (Rebuilt after a checkpoint restore wiped the untracked files; reconstructed from the surviving `.pyc` disassembly + work artifacts and verified to reproduce the prior output with 0 changed check details.)
- `tests/ps4/p95/agent6/test_verify_p95_final_artifact_agent6.py` — 4 pin-normalization unit tests (`strip_source`, `strip_derived_pins` for index diagnostics/other, `strip_source` nesting) and 2 fail-closed CLI tests (empty extract + bad inputs → rc 1 FAIL report; missing extract → rc 2 `extract root not found`).
- `analysis/release_gate/p95_agent6/` — 29 evidence files, 472,900 B total, all JSON/text (largest 59,650 B):
  - Artifact/crash closure: `crashfix_closure_agent6.json` (103/103 PASS), `delivery_final_official_mIkbc6ge_agent6.json`, `delivery_final_mirror_shdjU7So_agent6.json`, `bootslice_summary_final_official_extract_agent6.json`, `bootslice_summary_interim_a30_extract_agent6.json`, `interim_crash_rootcause_observations_agent6.json`.
  - Stage/extract/ELF/source audits: `source_audit_5ad3c14a_agent6.json` (39/39 PASS), `elf_audit_a1b86d9f_agent6.json` (11/11 PASS), `stage_audit_a44_stage_agent6.json` (43/43 PASS), `extract_audit_a44_extract_agent6.json` (43/43 PASS), `build-info_a44_out_agent6.txt`, `SHA256SUMS_a44_out_agent6.txt`.
  - Independent gate rerun: `gate_final_verdict_5ad3c14a_agent6.json` (rc 2 BLOCKED 19 blockers), `gate_rerun_summary_5ad3c14a_agent6.json` + `.md`, `a4_closure_tool_output_5ad3c14a_agent6.json`, `truth_gate_rerun_5ad3c14a_agent6.json` (rc 3, 12/12 PENDING), `p30_reference_verify_rerun_agent6.json` (37/37 PASS), `p30_artifact_verify_single_stage_5ad3c14a_verifier_agent6.json` (59/69 FAIL), `wave5_no_placeholders_rerun_agent6.json` (PASS 0/292), `refreshed_components_5ad3c14a_agent6.json`, `refreshed_run_5ad3c14a_agent6.json`, `refreshed_host_build_ctest_5ad3c14a_agent6.json`, `refreshed_validate_repo_quick_5ad3c14a_agent6.json`.
  - Owner-tip checks and closure synthesis: `truth_gate_owner4bf6eace_agent6.json`, `owner_tip_regression_and_4bf6fix_agent6.json`, `independent_gate_rerun_agent6.json`, `blocker_closure_agent6.json`.
  - `SHA256SUMS_agent6.txt` — sha256 manifest for the other 28 files (verified 0 mismatches).
- `reports/helpers/p95-agent-6.md` — this report.

No other agents' code or reports were modified. No original game files, binaries, or media are committed. Work products (fresh 2.78 GB PKG, extracts, ELF copies, build trees, logs) remain under `work\` and are not committed.

## Verification

Commands and real outputs:

```text
# Closure verifier on fresh extract + both fresh-download JSONs + ELF + git + boot-slice
cd C:\dgps4-a6\repo
python tools\ps4\p95\agent6\verify_p95_final_artifact_agent6.py ^
  --extract-root C:\dgps4-a6\work\delivery_a6_finalfresh\extract\uroot ^
  --delivery-json C:\dgps4-a6\work\evidence_p95_a6\delivery_a6_final_official_mIkbc6ge.json ^
  --delivery-json C:\dgps4-a6\work\evidence_p95_a6\delivery_a6_final_shdjU7So.json ^
  --elf C:\dgps4-a6\work\elf_a1b86d9f.elf ^
  --bad-elf C:\dgps4-a6\work\elf_be81fbd2.elf ^
  --bad-elf C:\dgps4-a6\work\elf_d6942f9a.elf ^
  --git-repo C:\dgps4-a6\repo ^
  --bootslice-summary C:\dgps4-a6\work\bootslice_a6_official\summary.json ^
  --out C:\dgps4-a6\work\evidence_p95_a6\crashfix_closure_agent6.json
VERDICT PASS: 103/103 checks passed, 0 failed          (exit 0)

# Unit tests
python -m unittest tests.ps4.p95.agent6.test_verify_p95_final_artifact_agent6 -v
Ran 6 tests in 0.122s
OK                                                       (exit 0)

# Fresh 422-file extract count
(Get-ChildItem C:\dgps4-a6\work\delivery_a6_finalfresh\extract\uroot -Recurse -File | Measure-Object).Count
422

# Fresh download delivery verifier (official, 2027-01-01T01:58:45Z)
python C:\dgps4-a6\work\verify_delivery_download_agent38.py --url https://gofile.io/d/mIkbc6ge --mode final ...
DELIVERY_DOWNLOAD_PASS  66/66  failures []  elapsed 48.51s  sha c1d9a22a…  bytes 2784952320
# Mirror (2027-01-01T01:03:31Z): gofile.io/d/shdjU7So → 66/66  elapsed 56.06s  failures []

# Independent gate refresh + rerun on clean 5ad3c14a (work\wt_p95_cand, local commit 143652aa)
python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/final --build-dir C:\dgps4-a6\work\build_p95_a6 --tree-label "p95 final candidate 5ad3c14a ... agent-6 independent refresh 2027-01-01"
exit 0  steps=29  components=13  manifest_files=43  verified_files=43  errors=[]
host build: rc 0, 658 steps; ctest 198/198 passed, 0 failed
python tools/ps4/release_gate/p95_final_gate_rerun_agent4.py ...
exit 0  overall BLOCKED  release_gate rc 2  BLOCKED  blockers 19  release_ready false  host_checks_passed false
truth_gate rc 3  PENDING 12/12  0 verified PASS  truth_errors 0
verify_p30 --reference-dir: PASS 37/37 rc 0
verify_p30 --release-dir (p93 single-file staging, 5ad3c14a verifier): FAIL 59/69, 10 failed
check_wave5_no_placeholders --strict: PASS rc 0  findings 0  blockers 0  warnings 0  rules 10  files 292
p95_blocker_closure: closed 1 (B05)  remaining 14  unverified 0  verdict PRIOR_BLOCKERS_REMAIN

# Owner tip 393df311 clean build (work\wt_p95_393)
ctest: 197/198 passed (dg_bar_runtime_tests #95 FAIL: stale hardcoded censusSha256 pin)
test_compile_gameplay_data: 18/22 (4 stale-hash failures)
# Owner 4bf6eace
ctest: 198/198 passed, 0 failed (Total Test time 92.06 s)
test_compile_gameplay_data: Ran 22 tests OK
release_truth_gate: rc 3 PENDING 12/12 truth_errors 0 warnings 0
reconcile_release_gaps_agent11 --check: rc 0
verify_p29: FAIL 5 PASS / 1 FAIL (STALE-10 release_signoff.md:78, STALE-11 :57, STALE-13 runtime_constraints.md:10)
```

Reproducibility notes:

- Fresh closure JSON `analysis/release_gate/p95_agent6/crashfix_closure_agent6.json` is 31,311 B, sha256 `f28752b2f6253614…`; the pre-restore output (`work\crashfix_closure_agent6_old.json`, 31,307 B, sha256 `fd10da15568cb5a1…`) had identical 103 check names, identical `ok` values and 0 changed check details; only `inputs.extract_root` path differs (`delivery_a6_official` → `delivery_a6_finalfresh`).
- `analysis/release_gate/p95_agent6/SHA256SUMS_agent6.txt`: 28 entries, verified 28/28 against files, 0 mismatches; all 28 JSON files parse cleanly.
- Delivery JSONs contain no interim sha prefix (`6c411665`) in their report text; closure check `delivery.<report>.no_interim_content` PASS.

## Handoff / Next steps

1. **Physical PS4 console evidence is the hard blocker.** Boot canonical `c1d9a22a` (or a newer integrated rebuild) on real PS4 hardware, capture telemetry/Klog, and close the 12 PENDING console gates. The crash fix is verified host-side only; the interim crash cannot be signed off on device until a console run exists. Do not flip any gate to PASS without console evidence.
2. **Produce a reproducible integrated candidate and re-tag.** Tag `ps4-fake-pkg-v2.1` (`35e15dee`) diverges from declared source `5ad3c14a` (merge-base `a8fc9f2a`) and the canonical PKG needs external p93 staging inputs (manifest `370f53cf`, 313-file extras list, prebuilt ELF `a1b86d9f`). Merge the p93 packaging changes (single-file release manifest + single-file mode in `verify_p30_release.py`; `package_full.py --extra-file-list` + `analysis/`/`data/` extra prefixes and payload-shape guard; in-tree uniform720 manifest `370f53cf`; staging patch `b9c0eec5` equivalent) plus owner fixes (`4bf6eace`/`2c594d42`) into one candidate, rebuild the PKG from committed sources only, and re-tag. Then update the verifier pins (`FINAL_PKG_SHA256`, `CANONICAL_ELF_SHA256`, manifest pins) for the new artifact and re-run the 103-check closure verifier.
3. **Integrate artifact evidence into the release gate.** `release_artifacts` and `p30_release` stay BLOCKED because the refreshed bundle does not ingest the fresh-download delivery JSONs, closure verifier report, or single-file p30 result. Add the committed artifact evidence (or an explicit ingestion step) without weakening fail-closed semantics; keep `analysis/release_gate/final` out-of-tree during refresh (`--out-dir` inside repo pollutes validate_repo hygiene/JSON checks).
4. **Clear the remaining host gate failures on the integrated candidate:** stale `analysis/perf/p34_ps4_build_evidence.json` source pin (`80db1c7b…` vs current `software_backend.cpp` `7179a4b9…`); `validate_repo.py --quick` failures (`json-files` UTF-8 BOM in `analysis/parity/p89_live_capture_a34/run_config.json`, `asset-pipeline-gate`, `asset-pipeline-unittest`, `repo-hygiene-tests`, `repo-hygiene-audit`, `parity-harness-tests`, `placeholder-gate`); p29 stale docs lines (`docs/ps4/release_signoff.md:57/:78`, `docs/ps4/runtime_constraints.md:10`); p28 `ps4_entry.cpp` console-command tokens; docs reconcile pins; p30 single-file verifier merge; original-vs-port parity goldens/screens; owner `2c594d42` evidence bundle vs committed `analysis/release_gate/final` staleness.
5. **Keep the two crash guards enforced in CI/build:** (a) fail the build/package if the payload lacks any of the 3 boot pins, has any stale `1df0c144`/165,744 B manifest, or differs from the 3× `370f53cf` uniform720 manifest; (b) fail the build if the ELF/eboot lacks exactly one NUL-delimited `/app0/assets/shaders` token or contains `C:/Program Files/Git` / `Program Files` / host drive tokens. Both are already encoded in `tools/ps4/p95/agent6/verify_p95_final_artifact_agent6.py`.
6. **Verify canonical ELF features before sign-off:** peer reports (agent-13/owner) state canonical ELF `a1b86d9f` was built with `DG_VIDEO_ENABLE_OPENH264=OFF` (null movie decode hook) and that a newer successor with OpenH264 ON exists on an unmerged branch; confirm the final console package embeds an OpenH264-capable ELF before PS4 movie playback sign-off (not independently re-run in this slice).
7. **Board follow-up:** this helper delivery is `agent-6/help-p95`; owner of p95 should incorporate these closure findings into `reports/tasks/p95.md` and keep the truthful verdict `BLOCKED / NOT RELEASE_READY` until (1) and (2) are done.

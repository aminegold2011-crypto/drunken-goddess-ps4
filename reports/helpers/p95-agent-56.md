# p95 — Agent 56 P95-08 clean-VM independent gate #3

## Summary

Independent clean-VM second-opinion verdict: **BLOCKED** (not release-ready).

Tested candidate `origin/agent-2/p95` at `a900566a502579624460917ada274978ec62195b` in clean detached worktrees on `C:\dgps4-a56` (fresh clone worktree, MinGW-w64 Release build, fresh evidence refresh, live gates).

What is solid:
- Clean host build succeeded (655 build steps, exit 0); `ctest` passed **197/197** (59.27 s) in my explicit clean-build run, and the refresh's own `host_ctest_final.txt` again shows 197/197 passed.
- `check_wave5_no_placeholders.py --strict`: exit 0, PASS, 0 findings over 290 files.
- `verify_p30_release.py --reference-dir analysis/bundle_v2`: exit 0, PASS 37/37.
- `release_truth_gate.py --with-device-selftest`: exit 3, truthful `pending` (0 PASS / 12 PENDING / 0 FAIL, 0 truth errors, device selftest 116/116).
- Boot crash root cause of the interim TEST package is reproduced host-side as a fail-fast 3-missing-file chain, and the fixed candidate artifact has all 3 pins + uniform720 manifest + clean ELF/eboot.

Why it remains **BLOCKED**:
- Fresh evidence refresh + `release_gate.py` on `a900566a` returns **BLOCKED, exit 2, 20 blockers** (14 components: 6 PASS, 3 FAIL, 5 BLOCKED); console gates 0 PASS / 12 PENDING.
- Committed `analysis/release_gate/final` on the candidate is a frozen p85 snapshot (26,192 B `components.json`, generated `2026-12-30T15:41:38Z`); running the exact gates against it gives 15 blockers and shows the committed bundle is not current.
- Committed `reports/evidence/p93/*` is stale old-base split evidence (2,578,644,992 B split PKG, old ELF `be81fbd2`, `extra_file_count=0`).
- Slice freshness: p87, p16, p92, p94, p28, p89 deltas are not on `a900566a`.
- The canonical single-file candidate `c1d9a22a...` (2,784,952,320 B, built by agent-44 on agent-30 from `5ad3c14a` = `a900566a` + p87) passes local/peer checks, but is **not published as a GitHub release/tag `ps4-fake-pkg-v2.1`** and has **no PS4 console evidence**. So the final crash fix is verified host-side only, not on PS4 in a published final package.

## Findings

### 1. Candidate head and clean build
- `git ls-remote origin refs/heads/agent-2/p95` returned `a900566a502579624460917ada274978ec62195b` (checked repeatedly through 00:57Z). The local unpushed commits `57b1d844`/`1be19494` reported for agent-2 were never delivered to origin.
- Clean worktree build (`scripts/build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja`) succeeded: CMake configured in 7.1 s, 655 Ninja steps, exit 0. `ctest` 197/197 passed (0 failed, 59.27 s). Log saved at `work\p95_agent56\host_build_a900566a.log` (not committed).
- Note: the build log identifies the compiler as GNU 15.2.0 (MinGW-w64) with CMake/Ninja; the committed p85 snapshot's text mentioning an older compiler/144 tests is stale.

### 2. Fresh refresh gate result (truthful BLOCKED)
Command (in clean detached worktree `work\p95_agent56\cand_refresh` at `a900566a`, tree clean at start):
`python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/final --tree-label "p95 agent56 clean a900566a refreshed" --build-dir C:\dgps4-a56\work\p95_agent56\build_a56_refresh --run-gate --verdict-out ...\gate_a56_refresh\final_verdict_refreshed.json`

Result: refresh tool exit 0; refreshed bundle has 43 evidence files + `components.json` (36,567 B, sha256 `b3116f48226aac81b07434ae0982a9f8e855136dbce9318f71bdf83a11f6ecca`) + `evidence_manifest.json` (7,040 B, sha256 `30cc7d42c8cf93a7c4f3d1af2c4841782c01c7a66352c5130aa4563fc7f060ae`). `release_gate.py` verdict **BLOCKED exit 2**, 20 blockers, console 0 PASS / 12 PENDING / 0 FAIL.

| Component | Status | Key blocker(s) |
|---|---|---|
| evidence_integrity | PASS | 43 files verified, anchored=True |
| host_build_tests | FAIL | spurious ctest-0 parse blocker (see bug below); p34 Python 46/47; validate_repo --quick failures |
| release_artifacts | BLOCKED | 0/12 console hardware gates; no published v2.1 final-runtime artifact re-verified |
| parity_original | BLOCKED | parity gate rc=1 `host-smoke FAIL ticks=24 records=None`; p89 port-vs-original gap (0/6 diffs, 0/66 screens) |
| no_placeholder | PASS | strict rc=0, 0 findings / 290 files |
| device_evaluator_machinery | PASS | selftest 116/116; advisory sub-checks remain (agent26 36/39, agent58 44/46) |
| signoff_truth | PASS | truthful pending 12/12, 0 truth errors |
| release_pipeline | PASS | host preflight; real PS4 repack not executed |
| p28_runtime | BLOCKED | `entry_has_console_command_support`: ps4_entry.cpp missing console-commands-check/simulate-fatal tokens |
| p29_device_markers | FAIL | `docs_stale_contract`: STALE-10/STALE-11 release_signoff.md, STALE-13 runtime_constraints.md |
| p30_release | BLOCKED | 0/12 console gates; no published final-runtime v2.1 package verified |
| p31_hardware_attempt | PASS | VERIFIED_TRUTHFUL, 12 gates PENDING, hardware PENDING_NO_CONSOLE_EVIDENCE |
| p34_performance | FAIL | p34 Python 46/47 (`test_source_hash_matches_current_source`) |
| docs_claims | BLOCKED | wave-5 deliverables not merged on candidate; 66 gaps + 11 partial subsystems; docs baseline drift |

**Concrete refresh-tool bug found (helps explain one false FAIL):** `parse_ctest()` in `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py` searches `(\d+)% tests passed,\s*(\d+) tests failed out of (\d+)`. When all tests pass, ctest prints `100% tests passed out of 197` (no `, N tests failed` clause), so the regex misses, total stays 0, and `host_build_ctest.json` records `ctest: {ran: true, rc: 0, total: 0, passed: 0, failed: 0}` despite `host_ctest_final.txt`/`host_build_p95.txt` showing `197/197` and `[exit_code=0]`. This emits the bogus blocker `host_build_tests: host ctest reported zero tests`. The regex should also accept `(\d+)% tests passed out of (\d+)` with failed defaulting to 0.

Other concrete failures reproduced:
- `tests/ps4/test_p34_*.py`: 47 ran, 46 ok, 1 fail — `P34PS4CommittedEvidenceTests.test_source_hash_matches_current_source` at `tests/ps4/test_p34_ps4_build_evidence.py:186`: committed `source.sha256` `80db1c7b...` != current source digest `7179a4b9...`.
- `validate_repo.py --quick`: 45 checks, 28 PASS / 7 FAIL / 10 SKIP (476.8 s). FAIL ids: `json-files` (`analysis/parity/p89_live_capture_a34/run_config.json` has UTF-8 BOM), `asset-pipeline-gate`, `asset-pipeline-unittest`, `repo-hygiene-tests`, `repo-hygiene-audit`, `parity-harness-tests`, `placeholder-gate` (strict-stale baseline).
- `verify_p29.py --ref HEAD`: rc=1 overall FAIL, summary PASS 5 / FAIL 1; failing check `docs_stale_contract` (3 p29 failures + 1 shared pending STALE-16 `scripts/ps4/device/device_run.py:58`).
- `reconcile_release_gaps_agent11.py --check`: rc=1, docs baseline drift — `docs/RELEASE_GAPS.md` pinned 150047 B / sha `8cbd26f2...` vs actual 83018 B / sha `3f21ad71...`; `docs/ps4/release_signoff.md` pinned 14962 B vs actual 12125 B.

### 3. Gates on committed evidence (stale p85 bundle)
- `release_gate.py --evidence-dir analysis/release_gate/final --json-out ... --tree-label agent56-clean-a900566a`: **exit 2 BLOCKED**, 15 blockers, 8 PASS / 5 BLOCKED / 1 FAIL; evidence hashes verified (36 files, anchored=True); no_placeholder FAIL (44 blockers + 41 warnings in old snapshot; fresh strict run passes).
- `reports/evidence/p93/release_metadata` fails `verify_p30_release.py --release-dir` (exit 1, 10 failed / 10 errors): committed metadata is an old-base 2-part split subset, `build-info.txt` LF sha `41fb2e91...` does not match `SHA256SUMS.txt` entry `21026ceb...`, `package-report.json` is absent, parts absent.
- Committed `reports/evidence/p93/final_elf_build_info.json` (sha `18d316b9...`) pins ELF `be81fbd26f89799e...` (8,424,520 B), source base `6d4211a6`, integration `ef7b95f4`; this is not the current candidate.
- Committed `reports/evidence/p93/verify_p30_release_v21_artifact.json` (sha `72799817...`) is PASS 161/161 for old split PKG sha `50899a05...` (2,578,644,992 B = 1,992,294,400 + 586,350,592), eboot `d79edd0e...`, `extra_file_count=0`, manifest from `C:/dgps4-a51/...`.

### 4. Slice freshness vs `a900566a`
Computed with `git merge-base` and tree maps over `src/tools/scripts/data/tests` (`analysis/release_gate/p95_agent56/slice_freshness.json`):

| Slice | Branch head | Is ancestor | Ahead | Missing code paths | Differing code paths |
|---|---|---|---:|---:|---:|
| p16 | origin/agent-60/p16 | no | 13 | 0 | 4 |
| p28 | origin/agent-13/p28 | no | 3 | 13 | 80 |
| p86 | origin/agent-5/p86 | yes | 0 | 0 | 0 |
| p87 | origin/agent-50/p87 | no | 8 | 8 | 28 |
| p88 | origin/agent-33/p88 | yes | 0 | 0 | 0 |
| p89 | origin/agent-34/p89 | no | 8 | 0 | 79 |
| p90 | origin/agent-12/p90 | yes | 0 | 0 | 0 |
| p91 | origin/agent-23/p91 | yes | 0 | 0 | 0 |
| p92 | origin/agent-48/p92 | no | 6 | 16 | 80 |
| p93 | origin/agent-51/p93 | yes | 0 | 0 | 0 |
| p94 | origin/agent-35/p94 | no | 3 | 0 | 2 |
| p95 | origin/agent-2/p95 | yes | 0 | 0 | 0 |

p87 missing code includes `src/gameplay/p87_agent43_fam_level_state.cpp/.h`, tests, tools and reports; p28/p92 miss runtime entry/audit/tooling paths. Also missing on candidate: `reports/tasks/p87.md`, `p93.md`, `p95.md`.

### 5. Interim TEST package crash root cause — reproduced host-side
Binary: clean-built `work\p95_agent56\build_a900566a\bin\dg_boot_slice_cli.exe` on candidate a900566a; trees under `work\p95_agent56\root_fixed` and `root_crash` (evidence `analysis/release_gate/p95_agent56/boot_crash_repro.json`).

| Stage | Exit | Result | Ticks | Trace hash | Error |
|---|---:|---|---:|---|---|
| full fixed tree (3 pins present) | 0 | title, 12/12 assets, logo `Movie/Logo/T_PRERENDER_OP_EN.mp4` | 2482 | `f476557f2ade1144` | none |
| interim shape (3 boot files absent) | 1 | error, 0/12 | 1 | `8aa089cfd8f274bd` | `AssetMissing: missing asset: Boot.umap` |
| + `blueprint_probe.json` only | 1 | error | 1 | `7a16c07247bdba74` | `AssetMissing: missing asset: CS_Title_NewGame` |
| + `title.json` only | 1 | error, 12/12 | 48 | `76ead110f1f7fa13` | `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load analysis/video/video_inventory.json: cannot open file` |
| + all 3 boot files | 0 | title | 2482 | `f476557f2ade1144` | none |

Boot pins in candidate tree and fixed tree: `analysis/gameplay/blueprint_probe.json` 119,926 B sha256 `f65d1295...`; `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B sha256 `f393fbe3...`; `analysis/video/video_inventory.json` 491,557 B sha256 `a706f8b9...`.

Original-game comparison (independent): original exe `C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` is 151,393,064 B sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (matches `kOriginalExeSha256`). Exe has 0 plaintext hits for boot names (packed), but `PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` contains all 12 required boot assets (`Boot.umap`, `BP_GameMode_Boot`, `BP_PlayerController_Boot`, `WB_Boot`, `WB_LanguageSelect`, `WB_Title`, `WB_Setting`, `CS_Title_NewGame/Continue/Settings/Exit`) plus `T_PRERENDER_OP_EN`/`_JP`; `.ucas` contains the matching `WB_Title`, `WB_Setting`, `CS_Title_*`, and `T_PRERENDER_OP_*` strings. So the pins are real original asset data, not invented.

Manifest pin: candidate tree `analysis/video/prepared_movies_manifest.json` is 165,744 B sha256 `1df0c144...`, policy `action`, summary output_bytes 376,766,973, 85 videos, generated 2026-12-29T10:55:40Z — **stale** vs required `uniform720` manifest 292,017 B sha256 `370f53cf...`, policy `uniform720`, 85 videos, output_bytes 118,386,369, generated 2026-12-31T23:57:58Z. Note `dg_boot_slice_cli` does not read the prepared manifest; that is a packaging pin issue verified separately in the artifact below.

### 6. p93 final artifact audit
Evidence `analysis/release_gate/p95_agent56/p93_artifact_audit.json` and `elf_byte_scans.json`.

Committed candidate on `a900566a` is **not** the final single-file artifact. Latest candidate found on agent-30 at `C:\dgps4-a30\work\p93_a44_final_p95p87\out` (source tree `5ad3c14a` = a900566a + p87 385fbe40 merge, 63 files changed vs a900566a):
- PKG: `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, **2,784,952,320 B**, single file (`split_release=0`), magic `7f434e54`, sha256 **`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`**, mtime 2027-01-01T00:30:25Z. Independently re-hashed in place on agent-30 over SSH (hash matched).
- ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` (8,561,560 B); local byte scan: 0 `C:/`, 0 `Program Files`, 0 `Git/app0`; exactly one NUL-terminated `/app0/assets/shaders` at 0x5459b5. eboot `38ff5b9e...` (6,904,240 B) local check: no host path, 1 clean shader dir.
- Extracted tree on agent-30 (`build/package-work/extract/uroot`, 422 files): all 3 boot pins match (`f65d1295`, `f393fbe3`, `a706f8b9`); 3 copies of manifest (`analysis/video/`, `movies/`, `assets/`) each 292,017 B sha256 `370f53cf...`; 7 shader `.sb` files match pinned hashes; `package-report.json` status ok/mode full/generated 2027-01-01T00:26:57Z; build-info shows `extra_file_count=321`, `extra_asset_total_bytes=191,388,946`, `bundle_manifest_sha256=e74af7a2...`, bundle total 2,563,189,791 <= 2,684,354,560, `pkg_validate_ok_checks=28`, `fail_checks=0`, `pkg_extract_matched=421/421`; package-report staging extras 321 (314 extra + 7 shader).
- ELF negative/clean matrix: `be81fbd2...` (8,424,520 B, old a13) has host-mangled `C:/Program Files/Git/app0/assets/shaders` at 0x531030 — bad; `f5f288ed...` (a59) clean path; `a1b86d9f...` (a44 canonical) clean path on p95+p87 source.
- Peers report two GoFile mirrors of exact `c1d9a22a` (`https://gofile.io/d/shdjU7So` by agent-25, `https://gofile.io/d/bIQhZEZ8` by agent-38) and agent-38 reports fresh download PASS 64/64 (md5 `2ff15c6578807a96f54cb398f18ca41a`, PkgTool 28/0, extract 422 files). I did not independently re-download from GoFile (API 401 unauthenticated); my checks were in place on agent-30 over SSH.
- **Not final/released:** no GitHub release or tag `ps4-fake-pkg-v2.1` exists (live GitHub API releases/tags at 00:55Z list only `ps4-fake-pkg-v2.0`, `bundle-uniform720-v2/v1`, `ps4-fake-pkg-v1.0`, `originals`, `agent-state`). `ps4-fake-pkg-v2.0` is the old split package. `c1d9a22a` is not built from canonical `origin/agent-2/p95` (`a900566a` lacks p87), is not referenced by his head, and has no PS4 console run. Therefore crash-fix verification on real PS4 hardware in a published final package is **absent**.

### 7. Independent original-vs-port comparison / other findings
- `dg_playthrough.exe` fresh run on a900566a produced `summary` ok=1 records=732 final_tick=2674 sha256 `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`; committed golden `analysis/parity/p20_full_playthrough.trace.jsonl` (99,102 B) is sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`. Lines 724 and 728 differ in `GameData` save size/hash (5752 B golden vs 4623 B fresh, sha `7a3a1ba2...` vs `7d65aa32...`), and line 732 summary differs. This independently reproduces the p20 trace drift peers reported.
- No placeholders/stubs passed off: strict placeholder scan on a900566a is clean (0/290), and the p93 candidate carries real original assets/extracted data (321 extras, 85 movie payloads, 7 shaders). Remaining defects are integration freshness, parity/claims, and missing hardware evidence, not fake assets.
- No PS4 console/hardware evidence exists for any of the 12 gates (0 PASS / 12 PENDING); no PS4 crash test of the canonical single-file candidate was observed.

## Changes

Only helper evidence and report on branch `agent-56/help-p95` (no game source or original binaries changed/committed):
- `reports/helpers/p95-agent-56.md` (this report).
- `analysis/release_gate/p95_agent56/final_verdict_refreshed.json` (fresh refresh verdict, BLOCKED 20 blockers).
- `analysis/release_gate/p95_agent56/refresh_summary.json` (component table, blocker list, ctest parser bug, p34/p29/validate_repo details).
- `analysis/release_gate/p95_agent56/release_gate_committed_evidence_verdict.json`, `release_gate_committed_evidence.txt`, `truth_gate.json`, `truth_gate.txt`, `placeholders_strict.json`, `p30_reference.json`, `p30_reference.txt` (exact-command outputs on committed evidence).
- `analysis/release_gate/p95_agent56/boot_crash_repro.json`, `elf_byte_scans.json`, `original_asset_scan.json`, `p93_artifact_audit.json`, `slice_freshness.json`.
- `analysis/release_gate/p95_agent56/host_build_ctest_refresh.json`, `host_ctest_final_refresh.txt`, `validate_repo_quick_refresh.json`.

All files are JSON/text under 40 KB each; no PKG/ELF/original game files committed. Work artifacts (worktrees, build dirs, PKG/ELF copies) remain under `C:\dgps4-a56\work\p95_agent56\`.

## Verification

Commands and observed results (all run 2026-12-31 23:xxZ – 2027-01-01 00:57Z):
- Clean worktree at `origin/agent-2/p95` `a900566a...` (`git status --porcelain` empty before/after relevant checks). `git -C repo ls-remote origin refs/heads/agent-2/p95` => `a900566a...`.
- `pwsh -NoProfile -File scripts/build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a56\work\p95_agent56\build_a900566a` => configure 7.1 s, 655 build steps, `ctest` 197/197 passed, 0 failed, 59.27 s, exit 0 (`work\p95_agent56\host_build_a900566a.log`).
- `python tools/ps4/release_gate/release_gate.py --evidence-dir analysis/release_gate/final --json-out ...\gate_a900566a\final_verdict.json --tree-label agent56-clean-a900566a` => **exit 2 BLOCKED**; 15 blockers; 14 components (8 PASS / 5 BLOCKED / 1 FAIL); console pass=0 pending=12 fail=0; evidence 36 files anchored=True.
- `python tools/ci/release_truth_gate.py --tree-label agent56-clean-a900566a --with-device-selftest --json --out ...\truth_gate.json --md ...\truth_gate.md` => **exit 3**; status `pending`, release_ready=false, 0 PASS / 12 PENDING, truth_errors=0, device_selftest 116/116.
- `python tools/ci/check_wave5_no_placeholders.py --strict --json-out ...\placeholders_strict.json` => **exit 0 PASS**; strict=true, blockers=0, warnings=0, findings=0, files_scanned=290, rules_triggered=0/10.
- `python tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out ...\p30_reference.json` => **exit 0 PASS**; reference mode 37/37, failed 0.
- `python tools/ps4/release_gate/verify_p30_release.py --release-dir reports/evidence/p93/release_metadata --json-out ...\p30_release_metadata.json` => **exit 1 FAIL**; 10 failed / 10 errors (stale old-base split metadata subset).
- `python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py ... --run-gate ...` in `cand_refresh` => tool exit 0; refreshed bundle 43 evidence files; verdict **BLOCKED exit 2**, 20 blockers, 6 PASS / 3 FAIL / 5 BLOCKED; evidence_integrity PASS anchored=True; components sha256 `b3116f48...`, manifest sha256 `30cc7d42...`.
- `python -m unittest discover -p "test_p34_*.py"` in `cand/tests/ps4` => Ran 47 tests, FAILED (failures=1): `test_source_hash_matches_current_source` (`80db1c7b...` != `7179a4b9...`).
- `dg_boot_slice_cli.exe` crash-repro matrix => results in section 5 (fixed stage exit 0, ticks 2482, trace `f476557f2ade1144`; interim 3-missing stage exit 1 `Boot.umap` missing; intermediate stages as tabled).
- `dg_playthrough.exe --repo-root . --out ... --trace ... --summary ...` on a900566a => exit 0, ok=1 records=732 sha256 `3dc12fa8...` vs golden `8b579471...` (3 differing lines as above).
- p93 in-place checks on `agent-30` over SSH: PKG bytes 2,784,952,320, magic `7f434e54`, sha256 `c1d9a22a...` matches build-info/SHA256SUMS/report; 19 SHA256SUMS entries checked (18 non-PKG match; PKG matched on retry after transient sharing lock); extract uroot 422 files with pins/shaders/manifest verified; local byte scans of 3 ELF copies (`be81fbd2` bad host path, `f5f288ed`/`a1b86d9f` clean).
- GitHub API releases/tags rechecked => no `ps4-fake-pkg-v2.1`; only v2.0/old split and bundle/agent-state/originals releases.

## Handoff / Next steps

1. **Fix the refresh tool parse bug** (`tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py parse_ctest`): accept `100% tests passed out of N` (and `N tests failed out of N` when present) so `host_build_ctest.json` reports total/passed/failed accurately and stops emitting the false `host ctest reported zero tests` blocker; add a unit test.
2. **Refresh candidate head / integrate slices:** owner agent-2 must update `origin/agent-2/p95` with p87 (`385fbe40`), p16 post-closure delta, p92 (verify_p28/entry audit tooling), p94, p28, p89 as required, then republish. Re-run p34 source-hash pin (update committed `source.sha256` from current source `7179a4b9...`), strip UTF-8 BOM from `analysis/parity/p89_live_capture_a34/run_config.json`, refresh placeholder baseline and docs baselines, fix ps4_entry console-command tokens, refresh p29 stale docs anchors, and update/refresh p20 golden trace after p87 merge (or explain the 5752->4623 save size change with original-game evidence).
3. **Make the final single-file v2.1 package official and from the final head:** publish the verified a44-style single-file build (or a newer rebuild from the integrated head) as GitHub release asset(s) with `{build-info.txt, package-report.json, reproduce.sh, SHA256SUMS.txt, *.pkg}`; keep the 3 boot pins, uniform720 manifest `370f53cf...` in all 3 locations, 7 pinned shaders, and clean ELF/eboot (`/app0/assets/shaders`, 0 host paths). Do not label anything `TEST`/`interim`/split in the release name.
4. **Run it on a real PS4:** reproduce the user's crash path on the published package, capture boot-to-title evidence, and record console evidence for the 12 signoff gates (currently 0 PASS / 12 PENDING). Update `docs/ps4/release_signoff.md`, `docs/RELEASE_GAPS.md`, and their baselines consistently; parity against original must demonstrate original goldens replayed/compared (host-smoke currently fails).
5. **Final gate rerun:** after the above, rerun all required gates on a clean checkout of the final head and require `release_gate.py` exit 0 (`release_ready=true`), `release_truth_gate` non-pending, and zero blockers before declaring `RELEASE_READY`. Until then the truthful verdict is **BLOCKED**.

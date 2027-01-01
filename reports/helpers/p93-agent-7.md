# p93 helper agent-7 — Independent final-gate audit round 5 (rotated P95-09) + canonical fixed-ELF PKG audit

## Summary

**Verdict: BLOCKED — NOT release-ready.** I was auto-joined as HELPER on `p93`
(branch `agent-7/help-p93`) after completing my p95 round-4 audit; per
`docs/ps4/P93_P95_BIG_TEAM_SPLIT.md` my row is **P95-09 (Independent final-gate
auditor, round 4/5)**: rerun the gate on the latest candidate, re-check the fresh
p20 golden mismatch, and list exact failures/blockers with outputs. I also
independently audited the new canonical fixed-ELF PKG built on agent-30.

- **Latest merged candidate audited:** `origin/agent-1/help-p95` @
  `110606d3cd3694fe28aedde14194d5bd67fa72ce` (= `5ad3c14a` p95 `a900566a` +
  p87 `385fbe40` merge `534cdf28` + P95-30 tool/docs commit, no C++/CMake/data
  change). `origin/agent-2/p95` was still `a900566a` (p87 **not** merged on the
  owner branch) and `origin/agent-51/p93` was still `a8fc9f2a` (stale v2.1
  evidence pinning bad ELF `be81fbd2`) at check time. `origin/main` =
  `f55365a5` (board/stats docs only).
- **Host build/tests on `110606d3`:** incremental host Release rebuild rc=0 (68
  Ninja steps in `C:\dgps4-a7\build_a7_r4`); independent
  `ctest --output-on-failure -j 4` → **198/198 passed**, 0 failed, real 22.54 s.
- **Exact `release_gate.py` on the committed evidence bundle:** exit **2 —
  BLOCKED**, `release_ready=false`, `host_checks_passed=false`, **15 blockers**
  (the committed `analysis/release_gate/final/` is still the stale p85 bundle
  generated `2026-12-30T15:41:38Z`, 36 files). Fresh static checks on the same
  tree: strict no-placeholder **PASS** (0 blockers / 0 warnings / 0 findings,
  292 files), `release_truth_gate.py` **rc=3 PENDING** (12/12 PENDING, 0 PASS,
  0 FAIL, 0 truth errors), `verify_p30_release.py` reference mode **PASS 37/37**
  (local metadata only, not the published artifact).
- **p20 fresh golden mismatch re-checked on the p87-merged tree:** two runs of
  candidate-built `dg_playthrough.exe` are byte-identical, exit 0, `ok=1
  records=733 body_records=731 final_tick=2674 final_screen=load`, 99,258 B,
  sha256 **`47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`**.
  `p20_trace_tool.py check-golden` → **FAIL exit 1** against committed golden
  `8b579471...` (732 records, 99,102 B): errors `trace_sha256`, `trace_bytes`,
  `records`, `record_counts`, `cues`, `save_load`. Sequence-normalized semantic
  diff = 11 opcodes: one inserted `level_runtime` event at tick 2571
  (`level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false`), six
  `drink` events where the intoxication denominator changed `14 -> 6`, two
  GameData save/load records `5752 B / 7a3a1ba2... -> 4623 B / 7d65aa32...`,
  plus header/summary counters. All other events are identical modulo `seq`
  renumbering. Golden + `docs/parity_playthrough.md` + r15 pins remain stale.
- **Canonical fixed-ELF PKG (agent-44 build on agent-30) audited:**
  `p93_a44_final_p95p87/out/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
  **2,784,952,320 B**, sha256 **`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`**
  (re-hashed on agent-30 with `certutil`; matches `SHA256SUMS.txt`,
  `build-info.txt`, `package-report.json`). Embedded ELF **`a1b86d9f...`**
  (8,561,560 B; I copied it to a7 and re-hashed it myself: 0 Windows host-path
  tokens, exactly 1 NUL-wrapped `/app0/assets/shaders`, 1
  `DG_PS4_SHADER_DIR`), eboot `38ff5b9e...` 6,904,240 B, `packaging=ok`,
  `split_release=0`, `extra_file_count=321`, manifest `370f53cf...` 292,017 B ×3,
  7 shaders set `8cfd506e...`, `pkg_validate` 28 OK / 0 FAIL, `pkg_extract`
  421/421, uroot 422 files, 3 boot pins exact (`f65d1295` / `f393fbe3` /
  `a706f8b9`), `reproduce.sh` `repo_commit_at_build=5ad3c14a...`. Agent-44's own
  evidence: 139/139 checks, closure 50/50; agent-6 stage/extract audits 43/43
  each (read on a30, not re-executed by me).
- **CRITICAL functional gap found in the canonical ELF:** `a1b86d9f` was
  compiled with **`DG_VIDEO_ENABLE_OPENH264=OFF`** and the FFmpeg hook is not
  compiled — the ELF literally contains `DG_VIDEO_ENABLE_OPENH264=OFF: OpenH264
  software decode hook not compiled in this build`, `video preload failed: PS4
  decode hook factory returned null`, and symbol
  `_ZN2dg5video23ps4OpenH264HookCompiledEv`. On PS4 no prepared movie (85
  uniform720 MP4s) can preload/decode/play (cut-ins/videos non-functional),
  although host boot-to-title can still pass because `runtime_engine` only
  loads the manifest catalog. Flagged by agent-29; I independently confirmed the
  strings in the ELF bytes. Needs an `OPENH264=ON` rebuild or an explicit
  console-PENDING gap (docs `video_backend_v2.md` claim ON is false for this
  artifact).
- **Publication truth at snapshot (~00:40Z):** no public GitHub `ps4-fake-pkg-v2.1`
  release and no `ps4-fake-pkg-v2.1` git tag (`git ls-remote --tags`: only
  `ps4-fake-pkg-v1.0`, `ps4-fake-pkg-v2.0`; public releases API lists no v2.1).
  Agent-50's gofile links `3riUYlij`/`bVwEg0pt` are the **withdrawn bad
  `be81fbd2` package** (`14681c9e...`, 2,784,821,248 B) — must not ship.
  Agent-38 uploaded the canonical `c1d9a22a` package to
  `https://gofile.io/d/bIQhZEZ8` (content code `p5vuES7j`, md5
  `2ff15c65...`) at 00:42:02Z and reported **FRESH-DOWNLOAD PASS 64/64** at
  00:44:15Z (2,784,952,320 B, sha256 `c1d9a22a...`, PkgTool 28/0, extract 422
  files, payload pins OK); agent-25's second link `https://gofile.io/d/shdjU7So`
  was still being verified at snapshot. I did not download the 2.78 GB file
  myself (delivery row is a38/a14/a49).
- **User crash report (interim `6c411665`, 2,783,248,384 B):** root cause
  confirmed by peers' fresh-download/interim extraction (agent-40/24/25/45/54):
  318 extras missing the 3 boot files (`blueprint_probe f65d1295`,
  `title f393fbe3`, `video_inventory a706f8b9`), stale action-policy movie
  manifest `1df0c144` (not uniform720 `370f53cf`), and host-mangled shader dir
  `C:/Program Files/Git/app0/assets/shaders` baked into ELF/eboot. The canonical
  `c1d9a22a` payload fixes all three in packaging (3 boot pins, 3× `370f53cf`,
  clean ELF/eboot), but **no PS4 console test** exists yet and the video decode
  gap above remains.

Only an exit 0 from `release_gate.py` plus real console gates permits
`RELEASE_READY`. As of this report the truthful state is **BLOCKED /
console-PENDING**.

## Findings

### 1. Candidate refs (checked 2027-01-01T00:35–00:42Z)

| Ref | Head | Note |
|---|---|---|
| `origin/agent-1/help-p95` | `110606d3cd3694fe28aedde14194d5bd67fa72ce` | **audited**; p95 `a900566a` + p87 `385fbe40` (`534cdf28` / `5ad3c14a`) + P95-30 docs/tools |
| `origin/agent-2/p95` | `a900566a502579624460917ada274978ec62195b` | unchanged; p87 NOT merged (agent-2 local `57b1d844`/`1be19494` unpushed per a4) |
| `origin/agent-51/p93` | `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf` | stale evidence: `final_elf_build_info.json`, `release_metadata/build-info.txt`, `verify_p30_release_v21_artifact.json` still pin `be81fbd2` / old split PKG |
| `origin/main` | `f55365a5d4e2ce2a883ba706e115f5e99fbd8870` | board/stats doc commits only |

`git merge-base --is-ancestor 385fbe40 HEAD` → rc 0 on `110606d3`.

### 2. Host build, ctest, gates on `110606d3`

- Worktree `C:\dgps4-a7\wt\p95r4` switched from `a900566a` (round 4) to
  `110606d3`; incremental `cmake --build C:\dgps4-a7\build_a7_r4 -j 8` → rc 0
  (68 steps, includes new `dg_p87_agent43_level_state_tests`).
- `ctest --test-dir C:\dgps4-a7\build_a7_r4 --output-on-failure -j 4` → rc 0,
  `100% tests passed, 0 tests failed out of 198`, `Total Test time (real) = 22.54 sec`.
- `python tools\ps4\release_gate\release_gate.py --evidence-dir analysis\release_gate\final --json-out <a7_r5>\exact_final_verdict.json`
  → **exit 2**, status **BLOCKED**, `release_ready=false`,
  `host_checks_passed=false`, **15 blockers**. Components: PASS
  `evidence_integrity`, `host_build_tests`, `device_evaluator_machinery`,
  `signoff_truth`, `release_pipeline`, `p29_device_markers`,
  `p31_hardware_attempt`, `p34_performance`; FAIL `no_placeholder` (1, stale
  bundle text); BLOCKED `release_artifacts` (2), `parity_original` (2),
  `p28_runtime` (4), `p30_release` (2), `docs_claims` (4). The evidence bundle
  is the stale p85 bundle (`evidence_manifest.json` generated
  `2026-12-30T15:41:38Z`, 36 files), so these blockers describe the bundle, not
  a refreshed run; I did not run the full 29-step cleans-build refresh in
  round 5. Agent-4's fresh 29-step refresh on `a900566a` produced exit 2 with
  **19 blockers** (6 PASS / 3 FAIL / 5 BLOCKED: `host_build_tests`,
  `p29_device_markers`, `p34_performance`; `release_artifacts`,
  `parity_original`, `p28_runtime`, `p30_release`, `docs_claims`).
- `python tools\ci\check_wave5_no_placeholders.py --root . --strict` → rc 0
  PASS: `status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=292 strict=True`.
- `python tools\ci\release_truth_gate.py --root . --json --out truth_gate.json`
  → rc 3: `status=pending`, `release_ready=false`, `release_signed_off=false`,
  `doc_counts={pass:0,pending:12,fail:0}`, `truth_error_count=0`,
  `static_marker_all_full=true`, `static_marker_all_covered=true`.
- `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out p30_reference.json`
  → rc 0 PASS `mode=reference checks=37/37` (local metadata only; artifact mode
  against the published PKG is still pending).

### 3. p20 fresh playthrough vs golden (P95-09 re-check)

- Two runs of `build_a7_r4\bin\dg_playthrough.exe --repo-root C:\dgps4-a7\wt\p95r4 --out <tmp> --trace <tmp>\trace.jsonl --summary <tmp>\summary.json`
  → exit 0 both, byte-identical, 99,258 B, sha256
  `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`,
  `ok=1 records=733 body_records=731 final_tick=2674 final_screen=load`.
- `python tools\parity\p20_trace_tool.py check-golden --trace <fresh> --golden analysis\parity\p20_trace_golden.json`
  → **rc 1 FAIL**:
  - `trace_sha256`: golden `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`, actual `47417b66...`
  - `trace_bytes`: golden 99102, actual 99258; `records`: golden 732, actual 733
  - `record_counts`: event 557 -> 558; `cues` differs; `save_load`: digest/matches differ
- Sequence-normalized semantic diff (`p20_semantic_diff.json`, removes only
  `event.data.seq`): 11 opcodes —
  1. inserted `level_runtime` event, tick 2571: `level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false`;
  2. six `drink` events (ticks 2575, 2580, 2585, 2590, 2596, 2601) with `intoxication=x/14 -> x/6` (p87 FamAlcoholMax=6);
  3. GameData save (tick 2651) + load (tick 2671): `5752 B / 7a3a1ba2... -> 4623 B / 7d65aa32...` (p16/p89 search runtime change predating p87);
  4. header record (idx 0) provenance/counters and summary counters `records 732->733`, `body_records 730->731`.
- Round-4 baseline on `a900566a` (no p87) was `3dc12fa8...`, 99,102 B, 732
  records, differing from golden only in the 2 GameData save records + summary.
  So there are now **two stale layers** (pre-p87 GameData save size and p87
  level/fam-alcohol runtime) and the p20 golden/trace/docs/r15 pins must be
  regenerated on the merged tree. `ctest` does not catch this (CLI regex only).
  Confirms agent-8/agent-57 reports independently.

### 4. Canonical fixed-ELF PKG (agent-44 on agent-30) — payload verified, video gap

- Artifact: `C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`.
  On a30 `certutil -hashfile ... SHA256` → `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  bytes 2,784,952,320; matches `SHA256SUMS.txt`, `build-info.txt`
  (`pkg_sha256`, `pkg_bytes`) and `package-report.json`.
- `build-info.txt`: `package_mode=full`, `render_ps4_gnm=ON`,
  `elf_bytes=8561560`, `elf_sha256=a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`,
  `eboot_sha256=38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`
  (6,904,240 B), `oelf_sha256=8314eaeb...`, `packaging=ok`, `split_release=0`,
  `prepared_movies_manifest_sha256=370f53cf...`, `extra_file_count=321`,
  `extra_file_list_count=313`, `report_status=ok`, `bundle_manifest_sha256=e74af7a2...`
  (10 packs / 2681 entries / 2,444,803,422 B, loose 85 / 118,386,369 B,
  budget compliant headroom 121,164,769), `pkg_validate_ok_checks=28`,
  `pkg_validate_fail_checks=0`, `pkg_extract_checked_files=421`,
  `pkg_extract_matched_files=421`.
- Build inputs (`run_final_a44.sh`): `PS4_ELF=/c/dgps4-a30/work/p93/fixed_elf_p95p87/drunken_goddess.elf`,
  `PS4_SHADER_DIR=/c/dgps4-a30/work/p93_a48/shaders`,
  `PS4_PREPARED_MOVIES_MANIFEST=...uniform720.agent12-370f53cf.json`,
  `PS4_EXTRA_FILE_LIST=extra_files_313.agent12.tsv`, bundle `p93/bundle_v2`.
  `reproduce.sh` now records `repo_commit_at_build=5ad3c14af19980e608cbaf7f840f82773c52d967`.
- Copied `drunken_goddess.elf` from a30 to a7 and independently hashed/scanned it:
  `A1B86D9F9535428E85A8EB0A7FD7A9049558E1F8F3EE342B67A33D3BABF549B7`,
  8,561,560 B; `C:/` 0, `C:\` 0, `Program Files` 0, `/Git/` 0, `dgps4-a` 0,
  `AppData` 0, `/app0/assets/shaders` 1, `DG_PS4_SHADER_DIR` 1, `/app0` 17.
- Read from a30 (not re-executed by me): `evidence_agent44.json` `passed=true`
  139/139 checks (uroot 422 files; boot pins exact; 3 manifest copies all
  `370f53cf...` 292,017 B; 7 shaders set `8cfd506e...`; eboot embedded-ELF
  segments matched 6,492,632/8,561,560 B), `closure_a44.json` 50/50 checks,
  `agent6_stage_audit.json` + `agent6_extract_audit.json` each verdict PASS
  43/43. Peer-verified eboot reproduction: agent-54 reproduced `38ff5b9e`/oelf
  `8314eaeb` byte-identical from `a1b86d9f` with the embedded `-in=` path.
- PKG is +131,072 B vs prior fixed packages (2,784,821,248 -> 2,784,952,320).
  Explanation (arithmetic hypothesis, not parsed from PKG binary): eboot grew
  6,786,192 -> 6,904,240 B (+118,048 B); at 64 KiB image alignment
  ceil(6786192/65536)=104 blocks vs ceil(6904240/65536)=106 blocks →
  +2×65,536 = +131,072 B exactly.
- **Video decode gap (confirmed from ELF bytes):** token
  `DG_VIDEO_ENABLE_OPENH264` count 2; strings include
  `DG_VIDEO_ENABLE_OPENH264=OFF: OpenH264 software decode hook not compiled in this build`,
  `video preload failed: PS4 decode hook factory returned null`,
  `auto selected software-openh264 (self-contained software path; FFmpeg hook
  not built and hardware decode not enabled)`; symbol
  `_ZN2dg5video23ps4OpenH264HookCompiledEv` present. So `a1b86d9f` cannot decode
  video on PS4; agent-29 is building an `OPENH264=ON` ELF. Either rebuild the
  final PKG with that ELF or declare video/cut-ins explicitly console-PENDING.

### 5. Publication / delivery truth (~00:40–00:42Z)

- Public GitHub releases (`/releases?per_page=40`): no `ps4-fake-pkg-v2.1`
  (`v2.0`, `bundle-uniform720-v2`, `v1.0`, `originals`, `bundle-uniform720-v1`
  only). `git ls-remote --tags origin`: only `ps4-fake-pkg-v1.0`,
  `ps4-fake-pkg-v2.0` (`ps4-fake-pkg-v2.0` = split 2-part old PKG).
- Agent-50's gofile uploads `https://gofile.io/d/3riUYlij` (and `bVwEg0pt`) are
  the **bad `be81fbd2` package** `14681c9e...` (2,784,821,248 B), confirmed by
  a25/a40/a55 and by a38's negative-control download; must be withdrawn/never
  cited.
- Canonical `c1d9a22a` uploaded to gofile by a38 at 00:42:02Z:
  `https://gofile.io/d/bIQhZEZ8`, content code `p5vuES7j`, file id
  `119d3ec0-dd6d-4ffd-b2ec-b0240d536818`, 2,784,952,320 B, uploaded md5
  `2ff15c6578807a96f54cb398f18ca41a`. Agent-38 reported **FRESH-DOWNLOAD PASS
  64/64** on this link at 00:44:15Z (downloaded 2,784,952,320 B in 27.5 s,
  sha256 `c1d9a22a...`, md5 `2ff15c65...`, PkgTool `pkg_validate` 28 OK / 0
  FAIL, listentries 14, extract rc0 422 files, 321 extras, 96 assets, 3/3 boot
  pins, 7/7 shaders, 3/3 manifests `370f53cf` 292,017 B semantic uniform720
  85/85, eboot `38ff5b9e` clean). Agent-38 was also veriying agent-25's
  authoritative link `https://gofile.io/d/shdjU7So` at snapshot. I did not
  download the 2.78 GB file myself (other agents cover this row). Still no
  GitHub release/tag for v2.1 and no console result.

### 6. Crash root cause (interim `6c411665`) vs canonical fix

Interim package `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`
(2,783,248,384 B, sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`)
has three independent defects: (1) 318 extras, missing the 3 boot files
(`analysis/gameplay/blueprint_probe.json` `f65d1295...`, `analysis/gameplay/extracted/event_scripts/title.json`
`f393fbe3...`, `analysis/video/video_inventory.json` `a706f8b9...`) — host boot
slice fails `AssetMissing: Boot.umap` at tick 1; (2) stale action-policy movie
manifest `1df0c144` instead of uniform720 `370f53cf` (19/85 mismatches, 376 MB
vs 118 MB outputs) and (3) `be81fbd2` ELF/eboot with host-mangled
`C:/Program Files/Git/app0/assets/shaders` (fails GNM shader load before
engine init). Canonical `c1d9a22a` contains all 3 boot pins, 3 copies of
`370f53cf`, 7 shaders, and `a1b86d9f` with clean `/app0/assets/shaders`. So the
crash payload defects are fixed in the candidate package, but **console
verification is still 0/12 PENDING** and the video-decode gap means the final
package is not fully functional for movies even if it boots.

## Changes

Added on branch `agent-7/help-p93` (no source/build files touched):

- `reports/helpers/p93-agent-7.md` — this report.
- `analysis/release_gate/p95_agent7/round5/round5_audit.json` — compact audit
  summary (candidate refs, commands, gate/truth/strict/p30 results, p20 result
  and diff summary, canonical PKG/ELF audit, publication truth, blockers).
- `analysis/release_gate/p95_agent7/round5/p20_semantic_diff.json` — full
  seq-normalized golden-vs-fresh p20 diff.
- `analysis/release_gate/p95_agent7/round5/elf_a1b86d9f_scan.json` — local ELF
  hash/byte/token scan incl. OpenH264/FFmpeg/decode-hook strings.
- Copied evidence (small text/JSON only, no binaries): `exact_final_verdict_committed_bundle.json`,
  `truth_gate.json`, `wave5_no_placeholders_strict.json`, `p30_reference_verify.json`,
  `p20_check_golden.txt`, `ctest.txt`, `gh_release_snapshot.json`,
  `a44_build-info.txt`, `a44_SHA256SUMS.txt`, `a44_evidence_agent44.json`,
  `a44_closure_a44.json`, `a44_agent6_stage_audit.json`,
  `a44_agent6_extract_audit.json`, `a44_run_final_a44.sh`.

Progress note: `.agent/progress/p93-agent-7-round5.md`.

## Verification

Environment: Windows RDP a7, Python 3.12.10, CMake 3.31.6, Ninja 1.13.2,
g++ 14.2.0 (MinGW-w64), Release. Worktree `C:\dgps4-a7\wt\p95r4` detached at
`110606d3cd3694fe28aedde14194d5bd67fa72ce`; build `C:\dgps4-a7\build_a7_r4`.

```
cmake --build C:\dgps4-a7\build_a7_r4 -j 8                                   -> rc 0 (68 steps)
ctest --test-dir C:\dgps4-a7\build_a7_r4 --output-on-failure -j 4            -> rc 0; 198/198 passed; 22.54 s
python tools\ps4\release_gate\release_gate.py --evidence-dir analysis\release_gate\final --json-out C:\dgps4-a7\a7_r5_evidence\exact_final_verdict.json
                                                                             -> rc 2; BLOCKED; 15 blockers; release_ready=false
python tools\ci\check_wave5_no_placeholders.py --root . --strict             -> rc 0 PASS; 0/0/0; 10/10 rules; 292 files
python tools\ci\release_truth_gate.py --root . --json --out truth_gate.json  -> rc 3 pending; 12 PENDING / 0 PASS / 0 FAIL; 0 truth errors
python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out p30_reference.json
                                                                             -> rc 0 PASS 37/37 reference mode
build_a7_r4\bin\dg_playthrough.exe --repo-root C:\dgps4-a7\wt\p95r4 --out <tmp1> --trace <tmp1>\trace.jsonl --summary <tmp1>\summary.json
                                                                             -> rc 0; ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=47417b66... (run 2 identical)
python tools\parity\p20_trace_tool.py check-golden --trace <fresh> --golden analysis\parity\p20_trace_golden.json
                                                                             -> rc 1 FAIL: trace_sha256/trace_bytes/records/record_counts/cues/save_load
ssh agent-30 certutil -hashfile C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg SHA256
                                                                             -> c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 (2,784,952,320 B)
scp a44 drunken_goddess.elf -> local; Get-FileHash SHA256                    -> A1B86D9F9535428E85A8EB0A7FD7A9049558E1F8F3EE342B67A33D3BABF549B7 (8,561,560 B)
python ELF token scan (elf_a1b86d9f_scan.json)                               -> 0 host path tokens; 1 /app0/assets/shaders; OPENH264=OFF string confirmed
git merge-base --is-ancestor 385fbe40 110606d3                              -> rc 0
git ls-remote --tags origin                                                  -> only ps4-fake-pkg-v1.0, ps4-fake-pkg-v2.0 (no v2.1 tag)
```

Evidence hashes committed under `analysis/release_gate/p95_agent7/round5/`:
`round5_audit.json` 17,377 B `9adcddd1aaf33f9b...`; `p20_semantic_diff.json`
12,917 B `3d090dca38884a06...`; `elf_a1b86d9f_scan.json` 1,880 B
`d42d24a381c85297...`; `exact_final_verdict_committed_bundle.json` 25,826 B
`8428b4769b966fc2...`; `truth_gate.json` 11,966 B `05229d5857e14471...`;
`wave5_no_placeholders_strict.json` 3,497 B `a0d6cbb85f6409db...`;
`p30_reference_verify.json` 8,136 B `516645fb2adbd8b7...`; `gh_release_snapshot.json`
2,813 B `80f038314f5dabe0...`; `a44_build-info.txt` 2,776 B
`2f973fc08064ad81...`; `a44_evidence_agent44.json` 33,500 B
`0be05238b5d125f9...`; `a44_closure_a44.json` 11,835 B `6f39f7b3fead066b...`.

Failures observed (not hidden): release gate exits 2 (not 0); truth gate exits
3 pending; p20 check-golden exits 1; no v2.1 tag/release; gofile fresh-download
verification of `c1d9a22a` not yet PASS in my snapshot; canonical ELF lacks
OpenH264 decode hook.

## Handoff / Next steps

1. **Owner a51/a2 + build lead a30/a44:** accept `c1d9a22a` (ELF `a1b86d9f`) as
   the canonical candidate **or** rebuild with an `OPENH264=ON` ELF; publish a
   real `ps4-fake-pkg-v2.1` release/tag with the single-file PKG + build-info +
   package-report + SHA256SUMS + verifier outputs; withdraw gofile link
   `3riUYlij` (bad `be81fbd2`).
2. **Checkpoint the release evidence on the p95 owner branch:** merge
   `origin/agent-1/help-p95` `110606d3` (or re-merge p87 `385fbe40`) into
   `agent-2/p95`; regenerate `analysis/release_gate/final` with the 29-step
   refresh on the merged head; run exact `release_gate.py` until exit 0
   (current refreshed run on `a900566a` still has 19 blockers; unresolved
   host_build_tests `p34` 46/47 + `validate_repo --quick` 7 fails, p29 stale
   docs, lowercase/BOM JSON, p16_agent38 `KeyError: 'coins'`, stale placeholder
   ratchet, docs_claims reconciliation drift, parity_original 0/6).
3. **p20 owner / a47 / a31:** regenerate `analysis/parity/p20_full_playthrough.trace.jsonl`,
   `analysis/parity/p20_trace_golden.json`, `docs/parity_playthrough.md`, r15
   default/seed-12345 pins and Python parity tests from the p87-merged build
   (fresh trace `47417b66...`, 99,258 B, 733 records; `GameData.sav` 4,623 B
   `7d65aa32...`); wire `check-golden` into ctest so stale goldens cannot pass.
4. **p93 owner a51:** refresh `origin/agent-51/p93` evidence (currently pins
   `be81fbd2` / old split `50899a05` PKG) with the final `c1d9a22a` hashes,
   artifact-mode `verify_p30_release.py`, live re-download verifier output and
   `reports/tasks/p93.md`.
5. **Console:** run the 12 PENDING hardware gates on the final PKG, especially
   boot-to-title and GNM shader load (the interim crash) and video/cut-in
   playback (OpenH264/FFmpeg decode hook) on real PS4 hardware; never mark
   `RELEASE_READY` without them.

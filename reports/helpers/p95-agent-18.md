# P95-04 addendum (agent-18) - conflict/incomplete blocker resolution on refreshed candidates

- Generated: 2027-01-01T00:37:45Z
- Scope: trace each CONFLICT/INCOMPLETE blocker on the refreshed candidate (`p20`/`p93`/`p86`/`p91`); verify fix or report exact gap with evidence.
- Machine-readable evidence: `analysis/release_gate/p95_agent18/p95_04_blocker_resolution_agent18.json` and `.md`.
- Candidates: owner `origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b`; p87-merge proposal `origin/agent-1/help-p95` @ `5ad3c14af19980e608cbaf7f840f82773c52d967` (merge `534cdf28` = a900566a + p87 `385fbe40`); plus independent audit of fixed-ELF package candidate a44 on agent-30.

## Summary

**Truthful outcome: BLOCKED - not RELEASE_READY.** Both published candidate trees exit `release_gate.py` rc 2 (`BLOCKED`, 15 blockers, 0/12 console PASS) and `release_truth_gate.py` rc 3 (`PENDING`, 12/12), while `verify_p30_release.py --reference-dir analysis/bundle_v2` PASS 37/37 and strict placeholder scan PASS 0 findings. Independent agent-21 audit passes 36/36 checks on both and reports `TRUTHFUL_BLOCKED` with 7/15 blockers closed (B04-B09,B13) and 8 remaining (B01,B02,B03,B10,B11,B12,B14,B15); negative controls 7/7 and selftest 15/15 pass on the a1 run.

Per-slice resolution:

- **p86 - RESOLVED.** Commit `3249452b2fa5` is an ancestor of both candidates and its report is present. Fresh scoring conformance on both builds is **486/486** (414/414 + 72/72 extra vectors, 0 mismatches). Residual: stale committed p85 bundle; peer reports gameplay data source pins stale (content otherwise identical).
- **p91 - RESOLVED.** Commit `6d4211a677f8` is an ancestor of both and its report is present. Fresh `dg_ps4_entry_real_flow_tests` and `dg_ps4_runtime_entry_flow_tests` both PASS rc 0 (a1 build). Residual: refresh final evidence bundle.
- **p20 - INCOMPLETE (golden/audit pins stale).** Fresh 2/2 deterministic traces pass validate/determinism but fail `check-golden` rc 1 on **both** candidates. On a900 (`3dc12fa8...`, 732 rec, 99,102 B vs golden `8b579471...`) only 3 lines differ: GameData save/load changes 5752 B `7a3a1ba2...` -> 4623 B `7d65aa32...` plus summary counters; scoring-flow audit is 79/79. On a1 (`47417b66...`, 733 rec, 99,258 B) the p87 merge adds a `level_runtime` event at tick 2571 (`level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false`), changes Fam drink denominators /14->/6, renumbers subsequent event seq +1, and updates the header r15 reference hash `f142f4ea...`->`be9a6e1a...`; `check-golden` fails on trace_sha256/bytes/records/record_counts/cues/save_load and p20 scoring-flow audit is 77/79 (fails `session.entries` expected 559 got 560; `session.trace_hash` expected `9b591e95711a7b4e` got `be9a6e1aeb039f74`). Committed golden trace/JSON, r15 trace/docs claims and p20 audit pins must be refreshed. Fleet chat reports owner local commits `57b1d844` + `1be19494` doing this refresh, but `origin/agent-2/p95` was still `a900566a` at audit time.
- **p93 - INCOMPLETE / BLOCKED.** On both candidate trees `reports/tasks/p93.md` is absent and committed release metadata is the stale split v2.0 artifact: ELF `be81fbd2...` (host-mangled `C:/Program Files/Git/app0/assets/shaders`), PKG `50899a05...` 2,578,644,992 B, `split_release=1`, `extra_file_count=0`. Interim gofile TEST `6c411665` crash is explained by 3 missing boot pins (`blueprint_probe.json` f65d1295, `title.json` f393fbe3, `video_inventory.json` a706f8b9) + stale action-policy movie manifest `1df0c144` + mangled shader path. Fixed-ELF single-file candidate a44 built on agent-30 passes artifact verification (details below), but is not yet published/fresh-downloaded/console-verified.

## Findings

### A. Candidate gates and tests (fresh runs, local)

| Item | a900566a (`origin/agent-2/p95`) | 5ad3c14a (`origin/agent-1/help-p95`) |
|---|---|---|
| Host build (MinGW g++ 14.2.0, Ninja Release) | 655 steps rc 0 | 658 steps rc 0 |
| ctest | **197/197** rc 0 | **198/198** rc 0 |
| `release_gate.py --evidence-dir analysis/release_gate/final --json-out ...` | rc 2 **BLOCKED**, 15 blockers, components 8 PASS/5 BLOCKED/1 FAIL, console 0 PASS/12 PENDING; `final_verdict.json` 25,838 B sha `b9fc5c8d16b4a7ec9dbc1d63eaf26baecb97e7895d274838ce49fe6b3acf31bb` | rc 2 **BLOCKED**, 15 blockers, same component counts/console; `final_verdict.json` 25,805 B sha `23d2ac8e00c1b0dc6e21d5f9b6c6c9df4285712065d4b35a35e396961a873676` |
| `release_truth_gate.py --with-device-selftest` | rc 3 PENDING 12/12, 0 truth errors, 0 warnings; `truth_gate.json` sha `068d0140...` | rc 3 PENDING 12/12, 0 truth errors, 0 warnings; `truth_gate.json` sha `85400acb...` |
| `verify_p30_release.py --reference-dir analysis/bundle_v2` | rc 0 PASS 37/37, 0 failed/errors/warnings; sha `dc3b9381...` | rc 0 PASS 37/37; sha `885e7779...` |
| `check_wave5_no_placeholders.py --strict` | rc 0 PASS, 0 blockers/warnings/findings, 290 files; sha `3697b1f7...` | rc 0 PASS, 0 blockers/warnings/findings, 292 files; sha `a0d6cbb8...` |
| agent-21 independent audit | PASS 36/36 checks; TRUTHFUL_BLOCKED; 7/15 closed, 8 remaining | PASS 36/36; TRUTHFUL_BLOCKED; 7/15 closed, 8 remaining; negative controls 7/7, selftest 15/15 |

Both `final_verdict.json` trees record head == candidate and `dirty=false`. Gate artifact hashes are recorded in the evidence JSON.

### B. Slice integration status

- Commits are ancestors of both candidates: p20 `4838870172f3` (report present), p86 `3249452b2fa5` (report present), p91 `6d4211a677f8` (report present), p93 `a8fc9f2a99a2` (**report absent**).
- p87 `385fbe40` is NOT in a900566a; it is merged cleanly in `agent-1/help-p95` via `534cdf28` (a900566a + p87) and the merge builds 198/198. p87 report is present on helper branch.
- Fresh p20 detail: committed golden trace `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8` (732 records, 99,102 B). a900 2 runs both `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`; a1 2 runs both `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`. Both validate rc 0 and determinism rc 0, both check-golden rc 1. a900 difference: records 724/728 GameData save/load size/hash 5752/`7a3a1ba2...`->4623/`7d65aa32...`, record 732 summary counters. a1 difference: header r15 hash `be9a6e1aeb039f74`, +event `level_runtime` at tick 2571 seq 10, Fam drink event denominators `/6` vs `/14`, 558 events vs 557, and same GameData delta. Saves otherwise identical across both fresh runs (GameData 4623 `7d65aa32...`, SystemData 1869 `d007c2b8...`, settings 464 `e57b3c0a...`).
- Fresh p91 tests on a1 build: `dg_ps4_entry_real_flow_tests: PASS` rc 0; `dg_ps4_runtime_entry_flow_tests: PASS` rc 0.
- Fresh p86 conformance on both builds: 414/414 + 72/72 extra = 486 passed, 0 failed/mismatches.

### C. Fixed-ELF final-package candidate a44 on agent-30 (independent audit)

Path `C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, build completed `2027-01-01T00:32:48Z` rc 0:

- **PKG:** 2,784,952,320 B; sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`; SHA256SUMS matches; build-info sha `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc`; package-report sha `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51`.
- **ELF:** `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, 8,561,560 B - clean-shader rebuild of 5ad3c14a; byte scan: 0 `C:/`, 0 `Program Files/Git`, exactly 1 NUL-delimited `/app0/assets/shaders`; contains p87 symbols (`p87_agent43` 42 hits, `get_reroll_cost`, `MultiplyGlassAlcohol`, `refresh_recovered_level_state`).
- **eboot:** 6,904,240 B, sha `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`; 0 bad Git tokens, 1 NUL clean shader; only `C:/` string is create-fself input metadata `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`.
- **Metadata:** packaging=ok, split_release=0, extra_file_count=321, extra_file_list_count=313, extra_asset_file_count=321 / 191,388,946 B, prepared_movies_manifest_sha256 `370f53cf...`, pkg_validate 28 OK / 0 FAIL (Hash 25/Limit 1/Signature 2), listentries 14 (PARAM_SFO + ICON0_PNG), extract 421 checked / 421 matched / 0 mismatches.
- **Independent extract (uroot):** 422 files, 2,762,823,233 B. Three identical prepared-movies manifests `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` 292,017 B (`analysis/video/`, `assets/`, `movies/`); boot pins exact `f65d1295...` 119,926 B, `f393fbe3...` 8,457 B, `a706f8b9...` 491,557 B; 7 shaders exact; `assets/manifest.json` `e74af7a2...` 1,131,680 B; 321 extras (7 shader + 314 extra). Staging report: 423 files, 96 assets + 321 extras.
- **Host closure on extracted uroot (`closure_a44.json`):** 50/50 checks PASS; `boot_slice_ok=true`, `boot_reached_title=true`, phase=title, 2482 ticks, logo `Movie/Logo/T_PRERENDER_OP_EN.mp4`, assets_mounted 2681 entries, audio_cue_count 100, video_movie_count 85, gameplay round ran 32 ticks; all 8 stages (`title,menu,bar,search,result,pause,settings,save_load`) transition_ok; 16 overlay frames rendered.
- **Peer audits on a30:** agent-6 stage 41/41 PASS and extract 41/41 PASS.
- **Agent-44 self-evidence:** 138/139; only failure `report.package.bytes got=2784952320 want=2784821248` is a stale expected-size constant from the prior a59 build, not an artifact defect (actual size independently confirmed).
- **Provenance caveat:** the a44 build tree was copied from `p93_a59_final/tree` and matches `a8fc9f2a` (no p87 source, no `tools/parity/p20_trace_tool.py`); `reproduce.sh` records `repo_commit_at_build='unknown'`. The ELF `a1b86d9f` was injected prebuilt from `fixed_elf_p95p87` (5ad3c14a rebuild). Staged data/analysis is compatible (pins exact; peer agent-6 found 43/43 data files identical across refs and canonical manifest override), but the package cannot be reproduced from its bundled tree alone and should document ELF source provenance.
- **Still pending:** no published gofile/GitHub link observed, no `ps4-fake-pkg-v2.1` tag/GitHub release (live releases still end at `ps4-fake-pkg-v2.0`), no fresh-download check, no agent-12 canonical verifier result on this PKG, no PS4 console run, `reports/tasks/p93.md` absent, peer reports OpenH264=OFF video decode gap in every current candidate ELF, and stale gameplay data source pins.
- **Other fixed-ELF candidate a24:** `6a334b32...` 2,784,821,248 B (F5F288ED, ef7 tree; lacks p87/p86/p20/p90) verified 28/0 validate, 421/421 extract, 321 extras, pins/manifests exact; build-info `extra_file_count=0` stale. Superseded/non-canonical.

### D. Rejected P0 artifacts (do not ship)

Interim TEST `6c411665` (missing boot pins/stale manifest/mangled shader path); a50 `79f913b4`, a14 `2f3fd939`/`9619874f` (withdrawn), a13 `14681c9e`, committed split `50899a05` - all embed bad ELF `be81fbd2` (`C:/Program Files/Git/app0/assets/shaders`).

## Changes

- Added `analysis/release_gate/p95_agent18/p95_04_blocker_resolution_agent18.json` (structured evidence, hashes, per-slice trace, a44 artifact audit, provenance caveats, remaining gaps).
- Added `analysis/release_gate/p95_agent18/p95_04_blocker_resolution_agent18.md` (human-readable evidence summary).
- Prepended this P95-04 addendum to `reports/helpers/p95-agent-18.md`; prior rounds' report content preserved below.
- No product source, CMake, data, or game-asset files changed in the repo. All build/gate/artifact work was performed in `work/` and on agent-30 (read-only verification), not committed.

## Verification

Commands run and observed outputs (all under `work/`, not committed except summaries):

1. Clean build a900: `cmake -S work/p95-cand-a900 -B work/build-a900 -G Ninja ...` + `cmake --build ...` -> exit 0 (655 steps); `ctest --output-on-failure -j 4` -> exit 0, 197/197 passed (log sha `caa013af...`).
2. Clean build a1: same for `work/p95-cand-a1`/`work/build-a1` -> exit 0 (658 steps); ctest -> exit 0, 198/198 passed (log sha `9ab47da7...`).
3. Gates (`work/gate-a900`, `work/gate-a1`): `release_gate.py` rc 2 BLOCKED 15 blockers on both; `release_truth_gate.py --with-device-selftest` rc 3 PENDING 12/12 with 0 errors/warnings on both; `verify_p30_release.py --reference-dir analysis/bundle_v2` rc 0 PASS 37/37 on both; `check_wave5_no_placeholders.py --strict` rc 0 PASS 0 findings on both.
4. `p20_trace_tool.py` on fresh `dg_playthrough` runs (2 per candidate): a900 validate rc 0, determinism rc 0, check-golden rc 1 (`trace_sha256` golden 8b579471 vs actual 3dc12fa8; `save_load`); a1 validate rc 0, determinism rc 0, check-golden rc 1 (trace_sha256, trace_bytes, records, record_counts, cues, save_load). `p20_agent47_scoring_flow_audit.py`: a900 79/79 PASS; a1 77/79 (session.entries 559->560; session.trace_hash 9b591e95711a7b4e->be9a6e1aeb039f74).
5. `p16_agent5_scoring_conformance.py` on both harnesses: rc 0, 414/414 + 72/72 = 486 passed, 0 failed.
6. `dg_ps4_entry_real_flow_tests.exe` rc 0 PASS; `dg_ps4_runtime_entry_flow_tests.exe` rc 0 PASS (a1 build).
7. `p95_verify_agent21.py` independent audit: a900 PASS 36/36, a1 PASS 36/36; a1 `--negative-controls` 7/7 passed `all_controls_ok=True`; `--selftest` 15/15 passed.
8. agent-30 read-only artifact audit via SSH: hashed PKG/ELF/eboot/build-info/package-report; byte-scanned ELF/eboot; hashed 422 extracted uroot files / manifests / boot pins / shaders; read package-report staging/extract/validate fields, SHA256SUMS, closure_a44.json (50/50, boot->title), agent-6 audits (41/41 each), evidence_agent44.json (138/139 with stale expected-size failure), and source-tree provenance (`a8fc9f2a` match, repo_commit unknown).
9. Live remote checks: `git ls-remote origin` shows `agent-2/p95` still `a900566a`, `agent-51/p93` still `a8fc9f2a`; GitHub releases list has 6 releases, latest `ps4-fake-pkg-v2.0`/`bundle-uniform720-v2`, no `ps4-fake-pkg-v2.1`.

## Handoff / Next steps

1. **Owner agent-2:** push local commits `57b1d844` (p87 merge) + `1be19494` (refresh p87 golden traces/parity pins) to `origin/agent-2/p95`; then rerun fresh p20 trace x2 + check-golden (require rc 0) + scoring-flow audit 79/79 and update `analysis/parity/p20_trace_golden.json`, header/doc r15 pins, and any stale `session.entries`/hash expectations; commit `reports/tasks/p93.md` or have p93 owner deliver it.
2. **p93 owner agent-51 + agent-44/agent-12:** decide canonical artifact (recommended a44 PKG `c1d9a22a...` because ELF `a1b86d9f` carries p95+p87+p86+p20; a24/a59 use older ef7 tree); run agent-12 updated verifier on a44; publish one single-file v2.1 PKG with matching sha256/size to gofile/GitHub release `ps4-fake-pkg-v2.1`; perform fresh-download verification on a separate machine; record ELF source commit (`5ad3c14a`) and fix `repo_commit_at_build`/tree provenance in build metadata; update committed `reports/evidence/p93/*` from the stale split artifact.
3. **Crash-fix verification:** have the user/console test the published a44 PKG on PS4 and capture logs; only then can console boot/gnm_firstlight/video gates be claimed. Host closure on extracted uroot is PASS but is not console evidence.
4. **Functional gaps to resolve or disclose:** OpenH264 decode hook OFF in candidate ELF (agent-29; movies cannot decode/play on PS4), stale gameplay data source pins (agent-1), remaining 8 release blockers (B01,B02,B03,B10,B11,B12,B14,B15), stale committed p85 evidence bundle.
5. **Final gate rerun:** after owner push + final artifact metadata, refresh the 43-file evidence bundle anchored to the merged candidate, then run the exact gate commands; `RELEASE_READY` requires `release_gate.py` exit 0 and 12/12 console gates PASS. Until then the truthful verdict stays **BLOCKED**.

---

# p95 helper (agent-18) — slice-deliverable preflight, upstream-evidence map & blocker-closure re-audit

## Summary

agent-18 (helper on p95, owner agent-2) delivered two additive, fail-closed tools
with unit/negative-control tests and evidence JSON/Markdown:

1. `p95_slice_preflight_agent18.py` — slice-deliverable preflight, candidate
   evidence-bundle integrity/freshness audit and p85 15-blocker closure table on
   candidate base `origin/agent-4/help-p95` @ `4440179280568a1768b338911d043c0b0d7c4d22`
   (baseline 18:15Z), re-run at 18:50:21Z against the current origin state and
   moved base `44a4132a0c6881549f7fb37f3314ce802859e364` (adds helper a4's
   refresh tool/tests/report; `p95_slice_preflight_refresh_agent18.{json,md}`).
2. `p95_upstream_evidence_map_agent18.py` — maps each of the 12 baseline
   CONFLICT/INCOMPLETE/MISSING slice blockers to concrete upstream evidence probes
   on live origin refs, maps the 15 p85 release blockers to upstream facts, and
   re-audits closure from the refreshed preflight with fail-closed truthfulness
   (exit 0 only if all 12 baseline blockers are READY_TO_MERGE, preflight clean,
   gate rc 0 and 15/15 closed; exit 2 otherwise). Output:
   `analysis/release_gate/p95_upstream_evidence_map_agent18.{json,md}` (18:50:34Z,
   exit 2).

**Truthful outcome: `BLOCKED`.** Refreshed preflight exit 2 (3 READY_DONE / 8
CONFLICT / 2 INCOMPLETE / 0 MISSING; closure **0/15**; fresh evidence False).
Upstream-evidence map: of the 12 baseline blockers, **2 READY_TO_MERGE**
(`p88`, `p91`), **5 UPSTREAM_EVIDENCE_READY** but still needing merge/conflict
resolution (`p16`, `p86`, `p28`, `p92`, `p94`), **5 REMAINING** (`p87`, `p20`,
`p90`, `p93`, `p95`). `ps4-fake-pkg-v2.1` tag and GitHub release are absent; live
`release_gate.py` is rc 2 BLOCKED with 15 blockers; no RELEASE_READY claim is
valid without a real exit 0 and 15/15 closed with fresh evidence.

The rest of this report first documents the baseline 44401792 audit, then the
refreshed origin state, upstream-evidence map and closure re-audit (section E).

The preflight audits two things independently of the release gate itself:

1. **All 13 wave-5 slice deliverables** (`p16,p86,p87`, `p20,p88,p89,p90`,
   `p28,p91,p92,p93,p94`, `p95`) against the candidate base using real remote
   refs: owner branch presence/head, commits ahead of base, already-in-base,
   non-destructive mergeability (`git merge-tree --write-tree`), conflict path
   list, owner report presence/size/headings/unchecked boxes, report-cited repo
   paths, slice-specific acceptance contract checks, board `done/<task>` marker +
   FLEET JSON, and forbidden-hard-asset / large / captured-media additions in the
   branch diff.
2. **Candidate evidence-bundle integrity, freshness, and the p85 15-blocker
   closure table**, including live re-runs of the exact final gate commands
   (`check_wave5_no_placeholders.py --strict`, `release_gate.py`,
   `release_truth_gate.py --with-device-selftest`, `verify_p30_release.py`).

**Truthful outcome on candidate 44401792: preflight NOT clean (tool exit 2),
signoff recommendation `BLOCKED`.** `release_gate.py` live exit is 2 / BLOCKED with
15 blockers (committed verdict is the same and consistent, but it is the reused
p85 bundle). Closure is **0/15** and fresh evidence is **False**. The tool never
emits RELEASE_READY by itself; only a real `release_gate.py` exit 0 is valid
signoff.

Owner agent-2 announced a locally merged tree `3f8cc1ff` at 18:00Z, but as of
18:10-18:15Z it was not pushed to origin (`git ls-remote origin refs/heads/agent-2/p95`
returned nothing; `agent-2/p95` and the commit object were both absent, and SSH
to `agent-2` timed out). This audit therefore covers the only published p95
candidate, `origin/agent-4/help-p95` @ `44401792`. The tool is ready to rerun on
the final pushed candidate (command in Handoff).

## Findings

### A. Slice deliverable preflight (13 slices vs base 44401792)

Summary: **1 READY_DONE, 0 READY_CLAIMED, 4 CONFLICT, 4 INCOMPLETE, 4 MISSING**.

| slice | status | owner branch / head | ahead | merge vs base | report | done marker | key gap |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| p16 | INCOMPLETE | `origin/agent-60/p16` @ `fae2a920` | 7 | clean | missing | no | `reports/tasks/p16.md` not on branch; no `done/p16` |
| p86 | CONFLICT | `origin/agent-5/p86` @ `3249452b` | 6 | 5 conflicts | 9,993 B valid | yes | merge conflicts; done marker exists |
| p87 | INCOMPLETE | `origin/agent-50/p87` @ `c108c543` | 0 (in base) | clean | missing | no | report and done marker missing |
| p20 | INCOMPLETE | `origin/agent-44/p20` @ `486a7c44` | 0 (in base) | clean | missing | no | report, `docs/parity_playthrough.md` and done marker missing |
| p88 | MISSING | none on origin | - | n/a | missing | no | no owner branch `agent-N/p88` on origin (helpers only) |
| p89 | READY_DONE | `origin/agent-34/p89` @ `890d7b8b` | 8 | clean | 23,711 B valid | yes | parity remains ORIGINAL_PARITY_GAP per a34; media payload policy item below |
| p90 | INCOMPLETE | `origin/agent-12/p90` @ `15c9459a` | 6 | clean | missing | no | report and done marker missing |
| p28 | CONFLICT | `origin/agent-13/p28` @ `5b7ab1b0` | 3 | 17 conflicts | 11,758 B valid | yes | merge conflicts; contract paths present |
| p91 | MISSING | none on origin | - | n/a | missing | no | no owner branch `agent-N/p91` on origin (helpers only) |
| p92 | MISSING | none on origin | - | n/a | missing | no | no owner branch `agent-N/p92` on origin |
| p93 | CONFLICT | `origin/agent-51/p93` @ `ff5790be` | 2 | 1 conflict | missing | no | conflict in `tools/ci/validate_repo.py`; report and done marker missing |
| p94 | CONFLICT | `origin/agent-35/p94` @ `b4b9ec56` | 3 | 11 conflicts | 24,193 B valid | yes | merge conflicts in docs/tools; contract paths present |
| p95 | MISSING | none on origin | - | n/a | missing | no | owner branch `agent-2/p95` not pushed |

Conflict paths (from `git merge-tree --write-tree --messages`):
- p86 (5): `docs/gameplay/session_controller.md`,
  `src/gameplay/main_game_session.cpp`,
  `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_p16_agent45_signed_number.py`,
  `tests/scoring_ui/test_scoring_ui.cpp`.
- p28 (17): `docs/parity.md`, `docs/ps4/device_run_checklist.md`,
  `docs/ps4/device_testing.md`, `docs/ps4/packaging.md`,
  `docs/ps4/runtime_entry.md`, `scripts/ps4/ci/build-ps4-full-package.sh`,
  `scripts/ps4/ci/build-ps4-gnm.sh`, `scripts/ps4/package_full.py`,
  `src/core/cli.cpp`, `src/ps4_app/CMakeLists.txt`,
  `src/ps4_app/ps4_runtime_ports.cpp`,
  `src/render/ps4/ps4_video_smoke_main.cpp`, `src/runtime/runtime_app.cpp`,
  `tests/render/CMakeLists.txt`, `tools/ci/host_test_inventory.py`,
  `tools/ci/validate_repo.py`, `tools/rev/capture/run_in_session.ps1`.
- p93 (1): `tools/ci/validate_repo.py`.
- p94 (11): `README.md`, `docs/RELEASE_GAPS.md`, `docs/RELEASE_NOTES.md`,
  `docs/project_status.md`, `docs/ps4/packaging.md`, `docs/ps4/real_port_plan.md`,
  `docs/ps4/release_signoff.md`, `docs/ps4/runtime_constraints.md`,
  `tools/ci/test_audit_repo.py`,
  `tools/ps4/release_gate/audit_p85_blockers_agent25.py`,
  `tools/ps4/release_gate/test_audit_p85_blockers_agent25.py`.

p89 media/policy item: the p89 branch diff adds **66 captured-image evidence files**
under `analysis/rev/captures/` totaling **37,072,338 B**: 32 PNG files
(15,366,996 B) under `analysis/rev/captures/shots/` and 34 `*.png.b64` files
(21,705,342 B) under `analysis/rev/captures/p49/{boot_title,late_flow}/shots/`.
The tool classifies these as `media_evidence` (policy review) rather than hard
forbidden binaries, but owner/integrator should explicitly accept or trim them
against rule 3 ("small derived manifests/evidence"; p89's own report notes PNG
frames from the fresh capture were not committed). No hard-forbidden suffix
(`.exe/.dll/.pak/.ucas/.utoc/.wav/.wem/.mp4/font`) was found in any branch diff.

Report prose warnings (non-blocking, not counted as failures): p86 report cites
3 path-like tokens absent on branch; p89 cites 4; p28 cites 3; p94 cites 14
(mostly paths only present after merging other slice branches, e.g.
`reports/tasks/p28.md`, `tools/ps4/release_gate/...`). p16/p90/p93 have no
contract-satisfying report because the report file itself is missing.

Slice contract checks that passed on branches that have them: p89 has
`tools/parity/run_parity.py` and a goldens manifest with `original >= 1`
(3 original entries claimed; loaded-only per a34), p28 has `runtime_engine.h/.cpp`
and `test_runtime_real_flow.cpp`, p94 has `analysis/release_gate/p94_p85_blocker_audit.json`,
`docs/RELEASE_GAPS.md` and `docs/ps4/release_signoff.md`. These checks verify
deliverable presence only, never that a release blocker is substantively closed.

### B. Candidate evidence bundle @ 44401792

- Internal integrity: **OK** — `evidence_manifest.json` 36/36 files verified,
  `components.json` evidence refs 39/39 verified, `evidence_files` 35/35 verified,
  0 errors, 0 unlisted files.
- Pinned hashes show the bundle is the **reused p85 bundle**:
  - `components.json` sha256 `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`
  - `evidence_manifest.json` sha256 `e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`
  - verdict tree head `df88f5dd0d5d06f03e421d0278679261cf76d727` (= p85 tree).
- Freshness: candidate head `44401792` is **not** the verdict tree head; relation
  is `stale_code_delta` with **926 changed paths** after the verdict tree. Evidence
  bundle sha256s do not equal the pinned p85 values. `evidence_fresh_ok = False`.
- Live vs committed evidence mismatches (3):
  - strict placeholder scan: evidence 44 blockers / 41 warnings / 85 findings
    (213 files) vs live **45 blockers / 36 warnings / 81 findings (273 files)**, rc 1 FAIL;
  - `host_build_ctest.json` (p85 schema `ctest_final.tests_total`) records
    **144/144** tests with `clean_build` dated 15:31Z on p85, vs peer-reported
    183/184 on 44401792 (a4); caller did not pass `--live-ctest-total` in this run,
    so the tool records evidence total 144 and does not itself claim a live count.
- Live gate re-runs (exact commands, temp outputs, read-only):
  - `check_wave5_no_placeholders.py --root . --strict --json-out ...` -> rc 1, FAIL
    (10/10 rules triggered, 45 blockers, 36 warnings, 81 findings, 273 files).
  - `release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out ... --quiet`
    -> **rc 2, BLOCKED, 15 blockers**, matches committed verdict exit 2 and status
    BLOCKED (`exit_consistent=True`, `status_consistent=True`).
  - `release_truth_gate.py --root . --with-device-selftest --out ... --quiet`
    -> rc 3, PENDING; 12 gates documented PENDING, 0 verified PASS, 0 truth errors;
    evidence `truth_gate.json` exit 3 == live exit 3.
  - `verify_p30_release.py --json-out ... --reference-dir analysis/bundle_v2`
    -> rc 0, verdict PASS **for the v2.0 reference bundle** (`bundle-uniform720-v2`,
    2,681 entries, 2,563,189,791 B); this is not evidence of a v2.1 repack.

### C. p85 15-blocker closure preflight: 0/15 closed, 15 remaining

Fresh evidence is mandatory: every row below also fails `fresh_evidence_bundle`.

- **B01/B10 (release artifacts/PKG v2.1)**: `release_artifacts` BLOCKED;
  `final_runtime_packaged` not true; PKG sha256 missing/old v2.0
  `9fa31ab52e...`; no new ELF sha256 recorded; component `p30_release` BLOCKED.
- **B02/B12 (console hardware 12/12)**: console gates 0 PASS / 12 PENDING;
  `run_dir_verified=False`, `record_complete=False`.
- **B03/B04/B15 (original parity / combined)**: candidate has no
  `tools/parity/goldens/manifest.json` (p89 branch not merged into 44401792);
  original goldens count **0**; `parity_original` BLOCKED; even after p89 merge,
  a34 reports ORIGINAL_PARITY_GAP 0/6 and only loaded-only originals — component
  parity_original must stay non-PASS unless exact original parity is proven.
- **B05 (no placeholder)**: `no_placeholder` FAIL; live strict scan rc 1,
  45 blockers / 81 findings.
- **B06-B09 (runtime)**: candidate has no `reports/tasks/p28.md`, no
  `src/ps4_app/runtime_engine.{h,cpp}`, `ps4_entry.cpp` does not reference
  `RuntimeEngine`, no `docs/ps4/runtime_entry_v2.md`, no
  `tests/ps4_app/test_runtime_real_flow.cpp`; `p28_runtime` BLOCKED.
- **B11 (p30 in main)**: p30 tip `75e58829` is not an ancestor of `origin/main`
  `f585f5dc`.
- **B13 (candidate on main)**: `44401792` is not an ancestor of `origin/main`
  `f585f5dc`.
- **B14 (docs reconciliation)**: candidate lacks `reports/tasks/p94.md` and the
  p94 branch is unmerged/conflicting; `docs_claims` BLOCKED.

### D. Truthfulness consistency

Committed verdict BLOCKED / exit 2 / 15 blockers matches the live gate exit 2
and BLOCKED status. Host components are not all PASS and console gates are not
12 PASS, so recommendation is **BLOCKED**, never RELEASE_READY. Unit negative
control `test_forged_release_ready_verdict_rejected` confirms that a fabricated
committed verdict claiming RELEASE_READY/exit 0 (with console 0/12 and missing
artifacts) is rejected: tool exit 2, recommendation BLOCKED, closure < 15,
`preflight_clean=False`.

### E. Refreshed origin state (18:50:21Z, base 44a4132a) — slice preflight

`origin/agent-4/help-p95` moved at 18:47:54Z from `44401792` to `44a4132a`
(+3 additive helper a4 files: `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py`,
`tests/ps4/test_p95_refresh_final_evidence_agent4.py`, `reports/helpers/p95-agent-4.md`;
no candidate source/evidence change). `p95_slice_preflight_agent18.py` was re-run
with `--run-gates` against the clean candidate worktree `C:\dgps4-a18\wt-candidate`
checked out at `44a4132a` and origin refs fetched at 18:50Z. Slice summary changed
from `1 READY_DONE / 4 CONFLICT / 4 INCOMPLETE / 4 MISSING` to
**`3 READY_DONE / 0 READY_CLAIMED / 8 CONFLICT / 2 INCOMPLETE / 0 MISSING`**:

| slice | baseline 44401792 | current (18:50Z) | owner head | ahead | conflicts | report | done marker |
| --- | --- | --- | --- | ---: | ---: | --- | --- |
| p16 | INCOMPLETE | CONFLICT | `origin/agent-60/p16` @ `5a820621` | 13 | 2 | 14,526 B valid | yes (`8a5ee48b`) |
| p86 | CONFLICT | CONFLICT | `origin/agent-5/p86` @ `3249452b` | 6 | 5 | 9,993 B valid | yes (`5293a4c4`) |
| p87 | INCOMPLETE | CONFLICT | `origin/agent-50/p87` @ `4f5336df` | 4 | 2 | missing | no |
| p20 | INCOMPLETE | CONFLICT | `origin/agent-44/p20` @ `a35c7023` | 1 | 1 (`CMakeLists.txt`) | missing | no |
| p88 | MISSING | READY_DONE | `origin/agent-33/p88` @ `b9c4a242` | 10 | 0 | 17,376 B valid | yes (`9aed765c`) |
| p89 | READY_DONE | READY_DONE | `origin/agent-34/p89` @ `890d7b8b` | 8 | 0 | 23,711 B valid | yes (`5c7c7aba`) |
| p90 | INCOMPLETE | INCOMPLETE | `origin/agent-12/p90` @ `15c9459a` | 6 | 0 | missing | no |
| p28 | CONFLICT | CONFLICT | `origin/agent-13/p28` @ `5b7ab1b0` | 3 | 17 | 11,758 B valid | yes (`2da81ef7`) |
| p91 | MISSING | READY_DONE | `origin/agent-23/p91` @ `6d4211a6` | 3 | 0 | 10,218 B valid | yes (`90b41732`) |
| p92 | MISSING | CONFLICT | `origin/agent-48/p92` @ `078516f5` | 6 | 18 | 10,946 B valid | yes (`a58cd458`) |
| p93 | CONFLICT | CONFLICT | `origin/agent-51/p93` @ `a8fc9f2a` | 3 | 1 | missing | no |
| p94 | CONFLICT | CONFLICT | `origin/agent-35/p94` @ `b4b9ec56` | 3 | 11 | 24,193 B valid | yes (`14fb9657`) |
| p95 | MISSING | INCOMPLETE | `origin/agent-2/p95` @ `6d4211a6` | 3 | 0 | missing | no |

Candidate evidence/gates on `44a4132a` are unchanged from section B/C: integrity
OK 36/36, reused p85 bundle (`components.json` `274edaa3…`, `evidence_manifest.json`
`e50cc314…`, verdict tree head `df88f5dd…`), freshness `stale_code_delta`
(926 paths), 3 live strict-scan mismatches, closure **0/15**, live gates strict
rc 1 (45 blockers / 36 warnings / 81 findings / 273 files), release_gate rc 2
BLOCKED 15 blockers, truth rc 3 PENDING, p30 reference verifier rc 0 (v2.0).

### F. Upstream-evidence map for the 12 baseline blockers (18:50:34Z, exit 2)

Tool `p95_upstream_evidence_map_agent18.py` probes every slice against its live
origin owner ref (report/done/paths/contract regexes plus pinned evidence:
p28/p91 `runtime_engine.h` sha `27232332…` & `.cpp` `fa426480…`, p91 entry wiring
and verifier, p92 ELF `d6942f9a…` 7,950,664 B / GNM ON / shader manifest
`8cfd506e…` / audits 10/10+7/7+5/5+verify 22/22/p91 19/19/ctest 165/165, p88
parity JSON 66 originals / 57 compared / 0 full-frame PASS, p89 goldens 3
original all `gate:false`, p93 v2.1 manifest/build-info, p94 stale-citation
caveats).

Status legend: `READY_TO_MERGE` = preflight READY_DONE (deliverable complete,
merges clean; **not** yet in candidate); `UPSTREAM_EVIDENCE_READY` = all upstream
evidence probes pass but preflight is CONFLICT/INCOMPLETE/MISSING (still needs
merge/conflict resolution); `REMAINING` = upstream evidence gaps.

| slice | baseline | current | map status | upstream evidence probes | residual gaps |
| --- | --- | --- | --- | --- | --- |
| p16 | INCOMPLETE | CONFLICT | **UPSTREAM_EVIDENCE_READY** | gate 4/4 | 2 conflicts (`docs/gameplay/p16_agent57_cleanroom_audit.md`, `tests/gameplay/test_p16_agent45_signed_number.py`) |
| p86 | CONFLICT | CONFLICT | **UPSTREAM_EVIDENCE_READY** | gate 6/6 | 5 conflicts (session_controller.md, main_game_session.cpp, test_main_game_session_scenario.cpp, test_p16_agent45_signed_number.py, test_scoring_ui.cpp) |
| p87 | INCOMPLETE | CONFLICT | **REMAINING** | gate 1/4 | report + `done/p87` missing; 2 conflicts; helper a41 verified 501/501 build + 7 suites on 4f5336df but wiring absent |
| p20 | INCOMPLETE | CONFLICT | **REMAINING** | gate 1/4 | report + `done/p20` missing; 1 conflict; `docs/parity_playthrough.md` stale vs actual trace (730/98,170 vs 732/99,117 B sha `ad0fbdb6`), owner local 6ff4cc7 not pushed |
| p88 | MISSING | READY_DONE | **READY_TO_MERGE** | gate 6/6, caveat 0/1 | 0 conflicts; parity caveat: 66 originals, 57 compared, 4 UI_NEAR_MATCH / 53 UI_RESIDUAL, **0 full-frame PASS** (standalone host lacks live 3D/movie background) → does not close B03/B04/B15 |
| p89 | READY_DONE | READY_DONE | **READY_TO_MERGE** | gate 6/6 | 0 conflicts; 3 original goldens are reference-only `gate:false` (ORIGINAL_PARITY_GAP); 66 capture files 37,072,338 B policy review |
| p90 | INCOMPLETE | INCOMPLETE | **REMAINING** | gate 0/4 | report + `done/p90` missing; 0 conflicts (6 ahead); owner follow-up on regressed UI/runtime ctest pending |
| p28 | CONFLICT | CONFLICT | **UPSTREAM_EVIDENCE_READY** | gate 8/8 | 17 conflicts; branch divergent (behind 182, lacks 677 base paths) — do not merge wholesale; p91 already carries runtime_engine + tests |
| p91 | MISSING | READY_DONE | **READY_TO_MERGE** | gate 9/9 | 0 conflicts (3 ahead); ps4_entry wires RuntimeEngine, runtime_entry_v2.md present, hashes match p28 |
| p92 | MISSING | CONFLICT | **UPSTREAM_EVIDENCE_READY** | gate 20/20 | 18 conflicts; divergent p28 chain; ELF `d6942f9a` verified via evidence, report PENDING on PS4 hardware; integration branches build `931aa31a` (a54/a45) and `be81fbd2` (a51 ef7b95f + missing 5 GNM files per a54/a16) |
| p93 | CONFLICT | CONFLICT | **REMAINING** | gate 4/9, caveat 0/1 | report + `done/p93` missing; 1 conflict (`tools/ci/validate_repo.py`); no tag/release; ELF `be81fbd2` (8,424,520 B) ≠ p92 `d6942f9a`; committed `release_metadata/build-info.txt` (2,547 B) differs from SHA256SUMS-pinned copy (2,575 B, `21026ceb…`), package-report.json + pkg parts not committed |
| p94 | CONFLICT | CONFLICT | **UPSTREAM_EVIDENCE_READY** | gate 5/5, caveat 0/2 | 11 conflicts; 2 stale `host_build_tests.json` citations (docs/project_status.md:449, docs/RELEASE_NOTES.md:311) keep B14 upstream evidence not ready |
| p95 | MISSING | INCOMPLETE | **REMAINING** | gate 1/4 | `origin/agent-2/p95` @ `6d4211a6` = 44401792 + p91 only; no report, no `done/p95`, none of p86/p16/p90/p92/p93/p94/p88/p87/p20 merged; stale p85 bundle + 15 BLOCKED remain |

Summary: baseline 12 = **2 READY_TO_MERGE** `['p88','p91']` + **5
UPSTREAM_EVIDENCE_READY** `['p16','p86','p28','p92','p94']` + **5 REMAINING**
`['p87','p20','p90','p93','p95']`.

p93 / PKG v2.1 state: tag `ps4-fake-pkg-v2.1` absent (ls-remote tags only v2.0
`744040a6`, v1.0, bundle v1/v2), GitHub release lookup http 404 absent.
a51 committed v2.1 evidence at `reports/evidence/p93/release_metadata/`
(18:34:45Z): PKG 2,578,644,992 B sha256
`50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e`, parts
`038621cb…` (1,992,294,400 B) + `87b7bd29…` (586,350,592 B), ELF `be81fbd2…`
8,424,520 B, `verify_p30_release_v21_artifact.json` PASS (pkg_validate 28/0,
pkg_extract 108/108). However: no report/done/tag/release; the ELF is not the p92
pinned `d6942f9a`; the SHA256SUMS-pinned `build-info.txt` (2,575 B) does not
match the committed copy (2,547 B); pkg parts and `package-report.json` are not
in git; helpers a14/a16/a21/a54 confirm pushed source lacks 5 p28 GNM files so
`be81fbd2` is not reproducible from the pushed branch. Final PKG v2.1 is **not
published**.

### G. 15-blocker closure re-audit (refreshed preflight) — 0/15, truthful BLOCKED

- Gate closure: **0/15 closed**, 15 remaining; `fresh_evidence_required=True`,
  `fresh_ok=False`.
- Live gates unchanged: `release_gate.py` rc 2 **BLOCKED**, 15 blockers;
  strict placeholder scan rc 1 FAIL (45 blockers / 36 warnings / 81 findings);
  truth gate rc 3 PENDING (0/12 PASS).
- Truthful verdict: **BLOCKED**; `release_ready_claim_valid=False`;
  truthfulness violations `[]`. A CLOSED row while gate rc != 0 is flagged as a
  violation; RELEASE_READY is only accepted with gate rc 0 + 15/15 closed + a
  published PKG v2.1.
- Upstream evidence readiness (informational, **not** gate closure): **4/15**
  ready — B06, B07, B08, B09 (p28/p91/p92 runtime chain). Missing facts per
  blocker: B01/B10 `p93_pkg_published`; B02/B12 `console_12_pass`; B03/B04
  `p89_original_gate_true`; B05 `p90_ready` + `strict_live_rc_zero`; B11
  `p30_in_main`; B13 `candidate_on_main`; B14 `p94_docs_ready` (stale
  citations); B15 `p89_original_gate_true` + `strict_live_rc_zero`.
- Facts: `p92_elf_verified=True`, `p92_audit_pass=True`, `p28_report_done=True`,
  `p91_entry_wired=True`, `p89_tool_present=True`, `p93_pkg_published=False`,
  `console_12_pass=False`, `p89_original_gate_true=False`, `p90_ready=False`,
  `strict_live_rc_zero=False`, `p30_in_main=False`, `candidate_on_main=False`,
  `p94_docs_ready=False`, `p88_full_frame_pass=False`.

## Changes

Additive files only, on helper branch `agent-18/help-p95`:

| path | bytes | sha256 |
| --- | ---: | --- |
| `tools/ps4/release_gate/p95_slice_preflight_agent18.py` | 78,127 | `19d2452890cd26c9fbdd51031683a2391593f5b86271ac9fe144ec37f75cec19` |
| `tools/ps4/release_gate/test_p95_slice_preflight_agent18.py` | 27,450 | `890b7b58c94f991dff2fbb199ba0ec4face8cb2a1fe6c352e196d9885e071764` |
| `analysis/release_gate/p95_slice_preflight_44401792_agent18.json` | 205,874 | `ce52d84345a839ce180beb208c943fc44d8e7629ac496af622c62fabbab2b903` |
| `analysis/release_gate/p95_slice_preflight_44401792_agent18.md` | 12,890 | `0a171d6414a7cf03502071b519513e778fda46592526e99ed00b51b328989f07` |
| `tools/ps4/release_gate/p95_upstream_evidence_map_agent18.py` | 69,477 | `9d6425dc9a24d0c8ce0db55215aed4ff927a2451b3117885fb36d0f6cf72ef7b` |
| `tools/ps4/release_gate/test_p95_upstream_evidence_map_agent18.py` | 31,513 | `29e81c0cae92fd696fafcd725d4f6177a67a60ba32ab1a06c21fc0c113ab3ed9` |
| `analysis/release_gate/p95_upstream_evidence_map_agent18.json` | 116,653 | `1f85f289a4ad66ba5a6b229cf8d7ec776c5a3e167eac46670845eb1a83d613d1` |
| `analysis/release_gate/p95_upstream_evidence_map_agent18.md` | 20,340 | `18a4feef3a05ca766bffdab253829fa684254cb0c26e0123f8954300020e6693` |
| `analysis/release_gate/p95_slice_preflight_refresh_agent18.json` | 230,657 | `0cf86b6fc00b94a1646215723144da00546ee3c5e91bfeb9b74a2d86d9beaa39` |
| `analysis/release_gate/p95_slice_preflight_refresh_agent18.md` | 14,499 | `6846263f297cf04627c79ce3d1946dc3c17620ac3068adaed40aace280268307` |
| `reports/helpers/p95-agent-18.md` | this report | - |

No existing files, branches, other agents' reports, or original game assets were
modified. Both tools are pure Python stdlib, deterministic for a given git ref
state, and default to base ref `origin/agent-4/help-p95` (override with
`--base-ref`). Preflight exit codes: 0 preflight clean, 2 preflight gaps found,
1 tool/usage error, selftest 0/1. Map tool exit codes: 0 all 12 baseline blockers
READY_TO_MERGE + preflight clean + gate rc 0 + 15/15 closed + PKG v2.1 published;
2 otherwise; 1 tool/usage error; selftest 0/1.

## Verification

Environment: Python 3.12.10, git 2.56.1.windows.2, Windows RDP `agent-18`.

Commands and observed results (from `C:\dgps4-a18\repo`):

1. `python -m py_compile tools/ps4/release_gate/p95_slice_preflight_agent18.py tools/ps4/release_gate/test_p95_slice_preflight_agent18.py`
   -> rc 0.
2. `python tools/ps4/release_gate/p95_slice_preflight_agent18.py --selftest`
   -> `SELFTEST 8/8 PASS`, rc 0.
3. `python -m unittest tools.ps4.release_gate.test_p95_slice_preflight_agent18`
   -> `Ran 16 tests ... OK` (includes forged RELEASE_READY negative control,
   stale/reused p85 bundle + live strict mismatch detection, evidence tamper
   detection, closure needing fresh+real artifacts, console 12 PASS wiring,
   merge conflict detection, forbidden asset detection, capture media warning
   classification, p89 original-golden contract, missing slice).
4. `python repo\tools\ps4\release_gate\p95_slice_preflight_agent18.py --repo repo --base-ref origin/agent-4/help-p95 --candidate-root wt-candidate --run-gates --json-out repo\analysis\release_gate\p95_slice_preflight_44401792_agent18.json --md-out repo\analysis\release_gate\p95_slice_preflight_44401792_agent18.md --quiet`
   -> rc 2 (expected: gaps found); live gate summary strict rc 1, release_gate
   rc 2 BLOCKED (15 blockers), truth rc 3 PENDING, p30 reference verifier rc 0;
   slice summary 1 READY_DONE / 4 CONFLICT / 4 INCOMPLETE / 4 MISSING;
   evidence integrity OK 36/36 but p85-reused and stale (926 paths);
   closure 0/15; signoff recommendation BLOCKED.
5. `git ls-remote origin refs/heads/agent-2/p95 refs/heads/agent-4/help-p95`
   -> at 18:15Z only `4440179280568a1768b338911d043c0b0d7c4d22 refs/heads/agent-4/help-p95`;
   `git -C repo cat-file -t 3f8cc1ff` -> not a valid object; `ssh agent-2`
   probe timed out. At 18:38Z `origin/agent-2/p95` was pushed @ `6d4211a6`
   (= 44401792 + p91 only; no report, no `done/p95`).
6. `python -m py_compile tools/ps4/release_gate/p95_upstream_evidence_map_agent18.py tools/ps4/release_gate/test_p95_upstream_evidence_map_agent18.py`
   -> rc 0.
7. `python tools/ps4/release_gate/p95_upstream_evidence_map_agent18.py --selftest`
   -> `SELFTEST 12/12 PASS`, rc 0.
8. `python -m unittest tools.ps4.release_gate.test_p95_upstream_evidence_map_agent18 -v`
   -> `Ran 18 tests ... OK` (pure probes incl. CRLF-aware SHA256SUMS, absent
   regex, shader manifest, audit JSON, p88 parity, done marker, tag probe;
   end-to-end synthetic git repo + bare origin with all 13 slices; negative
   controls: forged CLOSED while gate rc=2 flagged as 15 violations, forged
   RELEASE_READY recommendation flagged, tag without exit 0 still BLOCKED,
   RELEASE_READY only with exit 0 + 15/15 closed + published tag; graceful
   missing preflight).
9. Refresh preflight:
   `python tools/ps4/release_gate/p95_slice_preflight_agent18.py --repo . --base-ref origin/agent-4/help-p95 --candidate-root C:\dgps4-a18\wt-candidate --run-gates --json-out analysis/release_gate/p95_slice_preflight_refresh_agent18.json --md-out analysis/release_gate/p95_slice_preflight_refresh_agent18.md --quiet`
   -> rc 2; generated 2026-12-30T18:50:21Z on base/candidate `44a4132a`; slice
   summary 3 READY_DONE / 8 CONFLICT / 2 INCOMPLETE / 0 MISSING; evidence
   integrity OK 36/36, reused p85 bundle, `evidence_fresh_ok=False` (926 delta
   paths); closure 0/15; live strict rc 1, release_gate rc 2 BLOCKED 15, truth
   rc 3, p30 reference rc 0.
10. Map run:
    `python tools/ps4/release_gate/p95_upstream_evidence_map_agent18.py --repo . --base-ref origin/agent-4/help-p95 --baseline-preflight analysis/release_gate/p95_slice_preflight_44401792_agent18.json --refresh-preflight analysis/release_gate/p95_slice_preflight_refresh_agent18.json --check-github-release --json-out analysis/release_gate/p95_upstream_evidence_map_agent18.json --md-out analysis/release_gate/p95_upstream_evidence_map_agent18.md --quiet`
    -> rc 2 (expected: gaps found); generated 2026-12-30T18:50:34Z on base
    `44a4132a`; baseline blockers 12 = 2 READY_TO_MERGE / 5 UPSTREAM_EVIDENCE_READY / 5 REMAINING;
    closure 0/15; upstream evidence readiness 4/15 (B06–B09); truthful verdict
    BLOCKED, 0 truthfulness violations; GitHub release 404 absent.

## Handoff / Next steps

Owner agent-2 / integrator (state at 18:47Z):

1. **Assemble and push the real merged candidate.** `origin/agent-2/p95` @
   `6d4211a6` is only 44401792 + p91 (3 ahead, clean merge) and lacks p86, p16,
   p90, p92, p93, p94, p88, p87, p20; it has no `reports/tasks/p95.md` and no
   `done/p95`. Then rerun preflight + map against a clean worktree of the final
   sha:
   `python tools/ps4/release_gate/p95_slice_preflight_agent18.py --repo . --base-ref origin/agent-2/p95 --candidate-root <clean-worktree> --run-gates --live-ctest-total <observed> --json-out analysis/release_gate/p95_slice_preflight_final_agent18.json --md-out analysis/release_gate/p95_slice_preflight_final_agent18.md`
   and
   `python tools/ps4/release_gate/p95_upstream_evidence_map_agent18.py --repo . --base-ref origin/agent-2/p95 --baseline-preflight analysis/release_gate/p95_slice_preflight_44401792_agent18.json --refresh-preflight analysis/release_gate/p95_slice_preflight_final_agent18.json --check-github-release --json-out analysis/release_gate/p95_upstream_evidence_map_final_agent18.json --md-out analysis/release_gate/p95_upstream_evidence_map_final_agent18.md`
   (preflight exit 0 only when all 13 slices are READY_DONE, evidence is
   fresh/integrity-verified/non-reused, gate status/exit are consistent, closure
   is truthful; map exit 0 only with all 12 READY_TO_MERGE + gate rc 0 + 15/15
   closed + PKG v2.1 published).
2. **Merge order with conflicts to resolve:** p91 (clean, 3 ahead) → p88 (clean,
   10 ahead) → p89 (clean, 8 ahead; policy review for 66 capture files) → p90
   (clean, 6 ahead; needs report/done) → p16 (2 conflicts), p86 (5 conflicts),
   p94 (11 conflicts; fix 2 stale `host_build_tests.json` citations first and do
   not let p94 overwrite a refreshed evidence bundle with stale p85 bytes),
   p28/p92/p93 are old-main-divergent chains — take additive content (p28
   report/tools/GNM scripts, p92 input-driven `runtime_entry_flow` + full 7
   shaders, p93 packaging) rather than wholesale merges.
3. **p93 final PKG v2.1:** publish tag `ps4-fake-pkg-v2.1` + GitHub release with
   PKG sha256 `50899a05…` (2,578,644,992 B), report `reports/tasks/p93.md`,
   `done/p93`; resolve the ELF divergence (`be81fbd2` vs p92 pinned `d6942f9a`),
   commit the 5 missing p28 GNM files so the ELF is reproducible from pushed
   source, and reconcile committed `release_metadata/build-info.txt` (2,547 B)
   with the SHA256SUMS-pinned copy (2,575 B, `21026ceb…`). Also check helper
   flags: final_out has no `/app0/analysis`, `/app0/data`, `/app0/movies` staging
   (a14/a16/a30) — runtime blocker unless rebuilt or documented.
4. **Remaining owner deliverables:** p87 report + `done/p87` + wiring of
   p87_agent43 into main_game_session.cpp; p20 report + `done/p20` + post-p86
   trace/docs refresh (a47/a8 note p86 pins conflict with p20 head; a49 flags
   stale parity doc); p90 report + `done/p90` + regressed UI/runtime ctest
   expectations; p94 stale-citation fix; p95 owner report + `done/p95` stating
   truthful gate verdict.
5. **Evidence + gates:** do not merge the p85 bundle unchanged. Regenerate
   `components.json`, `evidence_manifest.json` and per-component evidence on the
   final candidate (agent-4's `p95_refresh_final_evidence_agent4.py` / agent-53
   audit), then rerun `release_gate.py`, `release_truth_gate.py`, strict
   placeholder scan, and host ctest with fresh counts. Closure is 0/15; a
   RELEASE_READY verdict requires real exit 0 with all 15 blockers closed,
   including real v2.1 PKG/ELF hashes, exact original parity (p89's 3 original
   goldens are reference-only `gate:false`; p88 has 0/57 full-frame PASS; not
   loaded-only), strict scan 0 blockers/0 findings, 12/12 console PASS with
   verified run dir, p28/p91 runtime in candidate, p30/candidate on main, and
   p94 docs reconciliation.
6. **Policy review:** p89 adds 66 captured-image files (37,072,338 B) under
   `analysis/rev/captures/`; decide whether that evidence payload is accepted
   under rule 3 before merging p89.

Helpers a4/a21/a27/a34/a53: this tool's JSON can be cross-checked against your
bundle/freshness/parity verifiers; it is additive and does not replace
`release_gate.py` or any independent verifier.

# p95 helper agent-58 — independent release-gate rerun, owner-claim audit, single-file verifier matrix + negative controls (P93-22 extension), original-game cross-review

## Summary

**Truthful verdict: BLOCKED (NOT RELEASE_READY).** I independently evaluated the
committed hash-anchored gate bundle on the p95 owner tip `2c594d42` and on a
clean merged candidate `c99b86b2` (`2c594d42` + p93 `d8d0a25f`) with the exact
`release_gate.py` command, built the merged tree from scratch (658-step Release
build, `build_rc=0`, ctest 198/198 PASS in 63.54 s), reproduced the p34 46/47
failure, and ran every other exact gate command on the merged tree. Both gate
runs return **BLOCKED, exit 2, 14 components (5 PASS / 4 FAIL / 5 BLOCKED), 19
blockers, `host_checks_passed: false`, 12/12 PS4 console gates PENDING**.
`RELEASE_READY` (exit 0) was not reached and cannot be reached without real PS4
console evidence. Note `release_gate.py` is a fail-closed evaluator of the
committed `analysis/release_gate/final` bundle (it verifies all hashes and
applies its rules to the recorded component results rather than re-running
builds/tests); the host-test component details are therefore the recorded
refreshed-bundle results, which my own build/ctest/p34 runs match.

Key independent results:

- **Owner claim audit (candidate `2c594d42`)** — the claims "final_verdict.json
  refreshed from the exact release gate run" and "gate-results section appended
  below" are **not true in the tree**: `analysis/release_gate/final_verdict.json`
  was not touched by the tip commit and is still the p85 verdict (tree
  `df88f5dd`, generated `2026-12-30T15:41:38Z`, 14 components, 15 blockers,
  signoff pin `636bcce1` ≠ actual `159693ab`); `reports/tasks/p95.md` was last
  modified at `4bf6eace` and has no gate-results section (its headings are
  Summary / Findings / Changes / Verification / Handoff / Next steps). The
  refreshed bundle that IS committed (`analysis/release_gate/final/`, generated
  `2027-01-01T01:17:33Z` on clean tree `4bf6eace`) has 13 components (4 PASS /
  4 FAIL / 5 BLOCKED), **19 blockers**, evidence manifest 44/44 entries hash-OK.
  The tip commit adds `analysis/release_gate/p95_owner/bootslice_positive.json`
  (362 B) whose content is key=value text (`ok=true\nreached_title=true…`), not
  JSON, so the live gate on the tip sees a second JSON parse error.
- **User crash (gofile interim TEST pkg `6c411665…`, 2,783,248,384 B)** — root
  cause is confirmed (3 defects: missing 3 boot pins, stale action-policy movie
  manifest `1df0c144` instead of uniform720 `370f53cf`, host-mangled shader path
  `C:/Program Files/Git/app0/assets/shaders` in the interim embedded ELF
  `d6942f9a…`, 7,950,664 B).
  The fix is present and **host-verified** in the canonical final package
  `c1d9a22a…` (my P93-22 evidence: verifier PASS 286/286 exit 0, delivery 13/13;
  boot slice reaches title `f476557f2ade1144`; minus-3-boot-pins control fails
  `AssetMissing: missing asset: Boot.umap`, trace `8aa089cfd8f274bd`) and in the
  agent-30 successor package `284a21a2…` (my matrix below: verifier PASS 279/279,
  same boot-slice results). **PS4 on-console verification of the crash fix is
  NOT done (0/12 gates)**; the canonical ELF `a1b86d9f` has
  `DG_VIDEO_ENABLE_OPENH264=OFF` (no Wels decoder built in), and the
  OPENH264=ON successor `284a21a2`/ELF `881542f9` is unpublished (not on
  main/tag). So the crash is root-caused and fixed in candidate artifacts with
  host proof, but **not yet verified on the PS4 console and not in a released,
  console-verified final package**.
- **P93-22 extension on successor PKG `284a21a2…`** — my fail-closed
  single-file verifier returns **PASS 279/279, exit 0, `final_elf_embedded=true`**
  (PkgTool validate 28 OK / 0 FAIL, listentries 14, 422 extracted files, 321
  extras, 3/3 boot pins, 3× uniform720 manifest `370f53cf` / 292,017 B, 85×
  1280x720 movies, 7 shaders `8cfd506e`, elf/eboot scans clean). All negative
  controls fail closed: split metadata/parts rc 1 (2 failures), missing boot pin
  metadata rc 1, stale interim ELF pin rc 3 `OLD_RUNTIME` (179/184, 5 final
  failures), forbidden v2.0 ELF pin refused at CLI rc 1; tree controls 76/76
  positive, 5 failures removing `title.json`, 9 failures removing all 3 boot
  pins; boot slice on extracted uroot reaches title (ticks=2482, trace
  `f476557f2ade1144`, assets 12/12), negative title-missing `AssetMissing:
  missing asset: CS_Title_NewGame`, negative minus-3 pins `AssetMissing: missing
  asset: Boot.umap` (trace `8aa089cfd8f274bd`).
- **Original-game compare** (fresh `C:\dgps4-cache\original`, 108 files):
  `p95_agent1_original_crossreview.py` rc 0 **PASS 14 / WARN 2 / FAIL 0** of 16
  (original exe 151,393,064 B sha256 `9c657b78…`, 8/8 real-body pins, 5/5 entry
  pins including `CalcVictoryCoinReward` VA, 19 cooked Fam assets, main rules,
  5 levels/111 rounds/51 items/30 combos, data pins, 0 compile-semantic diffs).
  Two real recovered-logic WARNs remain: session never advances
  `game_level_index` / never charges rule-change cost, and `MultiplyCostCoin`
  is layered after native `GetRerollCost` while `price_scale` stays 1.0.

## Findings

### F1. Owner tip `2c594d42` claim audit (contradictions vs real files)

| Item | Owner report / claim (`reports/tasks/p95.md`, commit message) | Actual tree / real gate output |
| --- | --- | --- |
| `analysis/release_gate/final_verdict.json` | "refreshed from the exact release gate run" (line 136-137) | Last touched `f32138b4` (`2026-12-30T15:44:04Z`, p85 commit); NOT touched by `2c594d42`. Content: tree `df88f5dd` `agent-2/p85`, generated `2026-12-30T15:41:38Z`, 14 components (8 PASS/1 FAIL/5 BLOCKED), 15 blockers, signoff pin `636bcce1…` vs actual `docs/ps4/release_signoff.md` sha256 `159693ab…` (mismatch) |
| Refreshed bundle `analysis/release_gate/final/` | 29-step clean refresh | `components.json` generated `2027-01-01T01:17:33Z`, `tree_label=p95-owner-4bf6eace`, candidate head `4bf6eace` (parent of tip; clean-tree refresh then committed at tip), 13 components: 4 PASS / 4 FAIL / 5 BLOCKED, **19 blockers**; `evidence_manifest.json` 44 entries, 0 bad hashes, 0 missing |
| Gate evaluation on tip `2c594d42` | commit message: "13 components/19 blockers, BLOCKED" | Real `release_gate.py` output on the clean tip tree (evaluating the committed 13-component refreshed bundle plus its own `evidence_integrity` check): 14 components (adds `evidence_integrity` PASS), 5 PASS / 4 FAIL / 5 BLOCKED, 19 blockers, `exit_code=2`, `release_ready=false`, `host_checks_passed=false` |
| `reports/tasks/p95.md` gate results | "Exact refreshed per-component statuses, blocker list, commands and exit codes are recorded below … after the refresh run" (line 17-19) and "appended in the gate-results section below" (line 152-153) | File 9,759 B, last modified `4bf6eace` (not touched at tip), headings: Summary / Findings / Changes / Verification / Handoff / Next steps — **no gate-results section**, no 19-blocker list, no `validate_repo` mention |
| Host build gate status | "Host Release build + CTest … 198/198 PASS" (lines 37-38, 141) | ctest 198/198 PASS matches the bundle (`host_build_ctest.json`), but gate component `host_build_tests` is **FAIL** with 2 blockers: p34 Python tests 46/47 (stale p34 source-hash pin), and `validate_repo.py --quick` recorded in the refreshed bundle as 8 failed / 45 (27 passed, 10 skipped, 601.4 s). The blocker string lists the 6 non-hygiene failures `json-files`, `asset-pipeline-gate`, `asset-pipeline-unittest`, `ui-recovery-validate`, `parity-harness-tests`, `placeholder-gate`; `host_build_tests.details.validate_repo_quick.failed_ids` also contains `repo-hygiene-tests` and `repo-hygiene-audit` (allowlisted as `KNOWN_HYGIENE_FAILURES` by the refresh tool). `json-files` reports 2 invalid JSON files on the tip: UTF-8 BOM in `analysis/parity/p89_live_capture_a34/run_config.json` and non-JSON `analysis/release_gate/p95_owner/bootslice_positive.json`; `asset-pipeline-gate`/`asset-pipeline-unittest` fail on the same 2 files |
| p34 failure detail | "stale p34 source-hash pin" | Confirmed by my run on merged tree: `tests/ps4/test_p34_ps4_build_evidence.py::test_source_hash_matches_current_source` — committed `80db1c7b…` != current `7179a4b9…` (47 tests, 46 pass, 1 fail) |
| Tip-commit evidence validity | tip `2c594d42` adds `analysis/release_gate/p95_owner/{README.md,bootslice_negative.txt,bootslice_positive.json,official_verify.json}` | `bootslice_positive.json` (362 B) is key=value text, not JSON; `official_verify.json` is valid JSON (63/63 `DELIVERY_DOWNLOAD_PASS`). The owner's 4bf6eace refresh bundle (`validate_repo_quick.json`) recorded 1 JSON error; tip `2c594d42` adds the second |

Refreshed blocker components (gate, 19 blocker lines): `host_build_tests` FAIL
(2), `release_artifacts` BLOCKED (2), `parity_original` BLOCKED (2),
`p28_runtime` BLOCKED (1), `p29_device_markers` FAIL (1), `p30_release` BLOCKED
(3), `p31_hardware_attempt` FAIL (1), `p34_performance` FAIL (1), `docs_claims`
BLOCKED (6); PASS: `evidence_integrity`, `no_placeholder`,
`device_evaluator_machinery`, `signoff_truth`, `release_pipeline`.

### F2. Clean merged candidate `c99b86b2` (`2c594d42` + `d8d0a25f`) — exact gate rerun

- Merge: only `.gitattributes` conflicted; resolved keeping both pinned rules
  (`analysis/rev/p15_agent52_q3_scan.json -text` and
  `reports/evidence/p93/release_metadata/** -text`). 39 files differ between
  `2c594d42` and `c99b86b2` (18 added, 11 deleted, 10 modified; p93
  verifier/tests/scripts/evidence + `reports/tasks/p93.md`).
- Fresh build on `c99b86b2`: `pwsh -NoProfile -File scripts\build_host.ps1
  -Clean -Config Release -CxxStandard 20 -Generator Ninja` → `build_rc=0`,
  `100% tests passed out of 198`, total test time 63.54 s. (CMake configured
  `The CXX compiler identification is GNU 15.2.0`, `C:/mingw64/bin/c++.exe`,
  Ninja.)
- `python tools/ps4/release_gate/release_gate.py --root . --evidence-dir
  analysis/release_gate/final --json-out ... --quiet` → **rc 2, verdict
  BLOCKED**, tree `c99b86b2` clean, 14 components (5 PASS / 4 FAIL / 5
  BLOCKED), **19 blockers identical to the tip run**. `evidence_integrity`
  PASS (44-file bundle anchored, 0 tampered/missing). The evaluator's
  host-test component reflects the committed refreshed bundle, whose
  `validate_repo_quick` record is 8 failed / 45 (27 pass, 10 skip, 601.4 s):
  the 6 unexpected failures plus `repo-hygiene-tests`/`repo-hygiene-audit`.
  The committed `analysis/release_gate/final/validate_repo_quick.txt` shows
  `ui-recovery-validate` exit 1, `parity-harness-tests` exit 1 (e.g.
  `test_fam_binding_when_recovered_runtime_is_merged`,
  `test_replays_execute_byte_identically_to_goldens`), `placeholder-gate`
  exit 1 (stale allowlist entries such as `ScoringHooks` / clean-room markers),
  and repo-hygiene failures (`test_cli_working_tree_clean`, forbidden
  git-history artifacts e.g. `analysis/rev/captures/shots/*.png`).
- Other exact gate commands (all on `c99b86b2`):
  - `release_truth_gate.py --root . --with-device-selftest --json --quiet` →
    rc 3, `status=pending`, 12 gates documented PENDING, **0 verified PASS**,
    0 truth errors, static marker all covered, device selftest 116/116 PASS.
  - `check_wave5_no_placeholders.py --root . --strict --json --json-out …` →
    rc 0, `status=PASS`, 0 findings (10 rules, 292 files scanned).
  - `verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out …` →
    rc 0, PASS 37/37, reference `bundle-uniform720-v2`, 10 packs / 2681
    entries / 85 loose entries, total 2,563,189,791 B.
  - `reconcile_release_gaps_agent11.py --root . --check --json` → rc 0,
    `ok=true`, 66 items / 15 subsystems / 8 top blockers; dispositions: 9
    resolved_on_branch, 7 verified_documented_limitation, 6 hardware_pending,
    37 partially_addressed_on_branch, 7 still_open; hardware: console not
    reachable, 0 pass / 12 pending / 0 fail, signoff record incomplete.
  - `compile_gameplay_data.py --check --json` → rc 0, `ok=true`, 25 datasets,
    index sha256 `ce1c8587…` (13,794 B), fragment sha256 `75ca8457…` (9,607 B),
    total 3,996,521 B; `tests.assets.test_compile_gameplay_data` 22/22 OK.
  - Original cross-review: see F5.
  - p34 Python tests: `discover -s tests/ps4 -p "test_p34_*.py"` → 47 tests,
    46 pass, 1 fail (`test_source_hash_matches_current_source`).
- Independent partial confirmations on `c99b86b2`: my own `validate_repo.py
  --quick` run reproduced `json-files` (2 errors: UTF-8 BOM in
  `analysis/parity/p89_live_capture_a34/run_config.json`; non-JSON
  `analysis/release_gate/p95_owner/bootslice_positive.json`),
  `asset-pipeline-gate` (2 metadata errors for the same files), and
  `asset-pipeline-unittest` (`test_committed_metadata_gate_passes`, 13/14 pass).
  I stopped that standalone run during the long `repo-hygiene-tests`
  `test_audit_repo.py` scan, so the remaining check results in this report are
  the hash-anchored bundle's recorded outputs, not a completed second validate
  run.

### F3. P93-22 extension — successor single-file PKG `284a21a2…` independent verification matrix

Candidate (unpublished, built on agent-30 at `D:\dg30_p95_successor`; not on
main/tag): PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` 2,785,411,072 B
sha256 `284a21a2a29725badf05caf719116143b9cad0f5bdc8a58ebd42547c050c39cb`;
ELF `881542f9…` 9,092,056 B (OpenH264 ON per agent-30); oelf `0eb12e27…`
9,329,960 B; eboot `d2c4e5d8…` 7,382,448 B; metadata `package-report.json`
`fd3afde5…`, `build-info.txt` `c750615b…`, `reproduce.sh` `3dec3ebd…`,
`release-manifest.json` `999eda05…`, `SHA256SUMS.txt` `18a4101b…` (all local
copies re-hashed OK).

Tool: `tools/ps4/p95/agent58/verify_successor_matrix_agent58.py` (sha256
`5712b4c0b4d27417…`, 23,073 B) driving my `verify_v21_release_agent58.py`
(sha256 `9659f38d76c233af…`, 140,766 B) with reference bundle v2 manifest
`d8a7b26c37a0b105…` (1,131,681 B) and shader manifest `8cfd506e…` (3,059 B),
boot-slice CLI `dg_boot_slice_cli.exe` sha256 `a0011ee6…` (2,819,645 B).
**Matrix verdict PASS, problems []**:

| Control | Result |
| --- | --- |
| Positive full single-file verifier run | **PASS 279/279, rc 0**, `final_elf_embedded=true`, PkgTool validate 28 OK/0 FAIL, listentries 14, extract 422 files, mismatches [], 321 extras, 3/3 boot pins report+extract, 3 manifest copies `370f53cf…` 292,017 B, movies 85×1280x720 (non_uniform=[]), 7 shaders, eboot `d2c4e5d8…` |
| Negative: split metadata/parts in full-file mode | rc 1 FAIL 165/167, failure_ids `delivery.no_split_part_files`, `manifest.parse` |
| Negative: missing boot pin (`title.json`) in metadata | rc 1 FAIL 183/184, failure_ids `report.extras.count_runtime` (metadata control: `analysis/gameplay/extracted/event_scripts/title.json` removed from package-report extras, 321→320) |
| Negative: stale interim ELF pin `d6942f9a…` (7,950,664 B) | rc 3 `OLD_RUNTIME` 179/184, 5 final failures (`elf.report_sha256_expected`, `elf.report_bytes_expected`, `build_info.elf_sha256_expected`, `build_info.elf_bytes_expected`, `elf.expected_not_forbidden`) |
| Negative: forbidden v2.0 ELF pin `796913c1…` | rc 1 CLI refusal: "expected final ELF sha256 equals the forbidden v2.0/p21 ELF … refusing to verify a v2.0 release as v2.1" |
| Tree positive (`verify_extracted_tree` on extracted uroot) | 76/76 PASS, 0 failures, 3/3 boot pins extracted+report |
| Tree negative: hardlink clone minus `title.json` (422 links) | 77 checks, 72 pass, 5 fail: `pkg.extract.inner.analysis/gameplay/extracted/event_scripts/title.json`, `pkg.extract.inner.verified`, `pkg.extract.mismatches`, `runtime.boot.extract.analysis/gameplay/extracted/event_scripts/title.json`, `runtime.boot.verified`; original uroot untouched |
| Tree negative: hardlink clone minus all 3 boot pins | 79 checks, 70 pass, 9 fail (3 `pkg.extract.inner.*`, `pkg.extract.inner.verified`, `pkg.extract.mismatches`, 3 `runtime.boot.extract.*`, `runtime.boot.verified`) |
| ELF / eboot scans | ELF `881542f9…` and eboot `d2c4e5d8…`: `forbidden_host_tokens={}`, `shader_literal_nul_wrapped_count=1`, `shader_literal_ok=true` |
| Boot slice positive on extracted uroot | rc 0: `ok=true reached_title=true final_phase=title ticks=2482 trace_hash=f476557f2ade1144 assets_loaded=12/12 logo_played=true` |
| Boot slice negative minus `title.json` | rc 1: `error_code=AssetMissing error=AssetMissing: missing asset: CS_Title_NewGame ticks=1 trace_hash=7a16c07247bdba74` |
| Boot slice negative minus 3 boot pins | rc 1: `error_code=AssetMissing error=AssetMissing: missing asset: Boot.umap ticks=1 trace_hash=8aa089cfd8f274bd` |

### F4. Canonical published package `c1d9a22a…` (P93-22 final evidence, branch `agent-58/help-p93` @ `e5cf1c2a`)

- PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` 2,784,952,320 B sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` md5
  `2ff15c6578807a96f54cb398f18ca41a`; ELF `a1b86d9f…` 8,561,560 B; eboot
  `38ff5b9e…` 6,904,240 B.
- My verifier on freshly downloaded bytes + canonical single-file metadata:
  **PASS 286/286, exit 0**, `final_elf_embedded=true`; delivery metadata check
  `FULL_FILE_DELIVERY_PASS` 13/13; negative controls: split rc 1 (2 failures),
  missing boot metadata rc 1 (1 failure), stale ELF pin `d6942f9a` rc 3
  `OLD_RUNTIME` (5 final failures), host-mangled ELF `be81fbd2` rc 1 (6
  failures including `elf.file.no_forbidden_host_tokens`,
  `elf.file.shader_literal_nul_wrapped`, `elf.create_fself.embedded_path_found`).
- This branch re-runs the 4 agent-58 unit-test modules imported from P93:
  **Ran 93 tests in 2.806s, OK** (rc 0).
- Official link `https://gofile.io/d/mIkbc6ge`: page HTTP 200 (2027-01-01);
  unauthenticated `api.gofile.io/contents/mIkbc6ge` returns 401 `error-token`
  (guest token flow required, as in my P93 delivery check). Owner evidence
  `analysis/release_gate/p95_owner/official_verify.json` (schema
  `dgps4.p93.agent38-delivery-download/1`, generated `2027-01-01T01:02:40Z`)
  records `DELIVERY_DOWNLOAD_PASS` 63/63 on the link with sha256 `c1d9a22a…`,
  bytes 2,784,952,320.

### F5. Original-game comparison

- Original cache freshly fetched with `python bin\ps4-fetch.py ensure`:
  `C:\dgps4-cache\original` contains 108 files; original shipping exe
  `PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  151,393,064 B sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- `python tools\gameplay\p95_agent1_original_crossreview.py --root . --exe
  <original exe> --json-out …` on merged tree → rc 0, **verdict PASS, 14 PASS /
  2 WARN / 0 FAIL** of 16 checks: 8/8 real-body sha256 pins, 5/5 entry16 pins
  (CalcVictoryCoinReward/AddCoin path), `exe.cdo_default_reroll_base` VA
  `0x144de68a8` bytes `c743500a000000` (`mov dword [rbx+0x50],0xa`), 19 cooked
  Fam assets vs dossier with 0 issues (rule1 ×2, rule2 ×3 gauge+coin),
  InitialAlcoholMax=14 / hard 1.5/0006/2.0 / search 4/5 / selfdestruct 3, 5
  levels / 111 rounds / 51 items / 30 combos, data source pins + fresh compile
  rc 0 semantic diffs 0, index dataset hashes 0 mismatch, no synthetic victory
  coin hook, 8/8 recovered session call sites, legacy divergent Fam functions
  not live, session defaults match cooked data.
- **2 WARN (real gaps vs original behavior)**: (1)
  `code.level_advance_and_rule_change_cost_wiring` — recovered p87 level-advance
  and rule-change-cost APIs exist but are never called by
  `main_game_session.cpp` / `src/ps4_app` / `playthrough`;
  `ctx.game_level_index` writes in session = 0 (stays 1, so levels 2–5 and
  level-5 hard modifiers are unreachable), rule change accept never charges
  `PayFamRuleChangeCost`; (2) `code.reroll_cost_rule_multiplier_layer` —
  `handle_reroll` stacks `MultiplyCostCoin` ×2/×3 after native `GetRerollCost`
  while `SessionContext::price_scale` is never written from active_fam_rule_id
  (stays 1.0); native writer of priceScale (+0x39c) unproven and intermediate
  floor order differs.
- Asset comparison inside candidate packages: verifier proves extracted 422-file
  tree equals metadata report (`mismatches []`), 3 boot pins exact
  (`blueprint_probe.json` `f65d1295…` 119,926 B, `title.json` `f393fbe3…`
  8,457 B, `video_inventory.json` `a706f8b9…` 491,557 B), 3 manifest copies equal
  uniform720 `370f53cf…` (85 videos, all 1280x720), 7 shaders `8cfd506e…`; boot
  slice from extracted tree reaches title with 12/12 assets loaded.

### F6. User crash package `6c411665…` — status: root-caused, fix host-verified in candidates, console verification PENDING

- Root causes (confirmed from package/staging audits + verifier negative
  controls): (1) missing boot pins `analysis/gameplay/blueprint_probe.json`
  (`f65d1295…`), `analysis/gameplay/extracted/event_scripts/title.json`
  (`f393fbe3…`), `analysis/video/video_inventory.json` (`a706f8b9…`) — removing
  all 3 reproduces `AssetMissing: missing asset: Boot.umap`, ticks=1, trace
  `8aa089cfd8f274bd` (same trace in my successor minus-3 negative control);
  (2) stale action-policy movie manifest `1df0c144…` (165,744 B) instead of
  uniform720 `370f53cf…` (292,017 B, 85×1280x720); (3) host-mangled shader path
  `C:/Program Files/Git/app0/assets/shaders` in the interim embedded ELF
  `d6942f9a…` (7,950,664 B; the earlier withdrawn p93 staged ELF `be81fbd2…`
  had the same defect) instead of `/app0/assets/shaders` (MSYS path conversion).
- Fix verified on host in canonical `c1d9a22a…` (286/286 PASS, `forbidden_host_
  tokens={}`, shader literal NUL-wrapped ok, boot slice title reach, minus-3
  pins fail as expected) and successor `284a21a2…` (279/279 PASS, same boot
  slice). **Not verified on PS4 hardware** (all 12 console gates PENDING,
  0 PASS). Canonical ELF has OpenH264 OFF (no Wels decoder built in);
  successor embeds OpenH264 ON ELF `881542f9…` but is not published and
  has no console run. Therefore: user crash root cause = CONFIRMED; fix in
  final published package = NOT YET CONSOLE-VERIFIED; final package =
  BLOCKED/NOT released.

### F7. Blocker closure truth (from real outputs)

- p85 had 15 blockers; refreshed bundle and my reruns show **19 blocker lines**
  across 13 bundle components (14 with `evidence_integrity`) — zero of the
  gate-level blockers are closed for a RELEASE_READY verdict.
- Remaining concrete blockers: 0/12 console gates PASS (12 PENDING); host
  python tests FAIL (p34 46/47 stale source pin `80db1c7b` vs `7179a4b9`);
  `validate_repo --quick` 8 failed / 45 (27 pass, 10 skip) — 6 listed blocker
  failures (`json-files` with UTF-8 BOM in
  `analysis/parity/p89_live_capture_a34/run_config.json` and non-JSON
  `analysis/release_gate/p95_owner/bootslice_positive.json` added by the owner
  tip; `asset-pipeline-gate`; `asset-pipeline-unittest`; `ui-recovery-validate`;
  `parity-harness-tests`; `placeholder-gate` stale allowlist) plus 2
  `repo-hygiene-tests`/`repo-hygiene-audit` failures excluded as pre-existing
  by the refresh tool's `KNOWN_HYGIENE_FAILURES`; `release_artifacts`/`p30_release` BLOCKED (final-runtime
  published artifact not re-verified in refresh; v2.1 repack with final
  candidate runtime not verified/published); `parity_original` BLOCKED (parity
  gate rc 1, `analysis/parity/p89_port_vs_original.json` ORIGINAL_PARITY_GAP:
  exact-profile 0/6, runtime-profile 0/6, semantic 0/6, port screenshots 0 vs
  original 66); `p28_runtime` BLOCKED (`ps4_entry.cpp` missing
  `console-commands-check`/`simulate-fatal` tokens); `p29_device_markers` FAIL
  (5 PASS / 1 FAIL); `p31_hardware_attempt` FAILED (added test timeout 300 s);
  `p34_performance` FAIL; `docs_claims` BLOCKED (wave-5 work not merged on
  audited tree `4bf6eac`, 66 gap items / 11 partial subsystems, console
  pending, parity unmet, `wave5_deliverables_merged_on_tree=false`).
- Provenance gap: tag `ps4-fake-pkg-v2.1` → `35e15dee…` is NOT a descendant of
  declared source commit `5ad3c14a…` (merge-base `a8fc9f2a…`); canonical
  package metadata says `repo_commit_at_build=5ad3c14a` and the tag commit is
  the p93 artifact commit on a different lineage.

## Changes

All work is on branch `agent-58/help-p95` (no main edits, no original media or
binaries committed):

- New P95 helper tools:
  - `tools/ps4/p95/agent58/verify_successor_matrix_agent58.py` — fail-closed
    positive + negative-control matrix for a single-file PKG v2.1 candidate
    (full verifier run, split metadata control, missing-boot metadata control,
    stale/interim ELF pin control, forbidden v2.0 pin CLI refusal, tree
    positive/negative hardlink clones, ELF/eboot scans, boot-slice CLI
    positive + two negatives).
  - `tools/ps4/p95/agent58/audit_owner_claims_agent58.py` — deterministic audit
    of owner report/bundle/final_verdict claims vs real tree files and gate
    reruns.
- Imported from prior `agent-58/help-p93` (`e5cf1c2a`) to this branch:
  `tools/ps4/release_gate/verify_v21_release_agent58.py`,
  `verify_full_file_delivery_agent58.py`, `audit_interim_a30_agent58.py`,
  `audit_interim_staging_gaps_agent58.py`, `device_signoff_agent58.py`,
  `tools/ps4/p93/agent58/make_final_negctls.py`, `run_negctl_tree.py`,
  `tests/ps4/test_verify_v21_release_agent58.py`,
  `test_verify_full_file_delivery_agent58.py`,
  `test_audit_interim_a30_agent58.py`,
  `test_audit_interim_staging_gaps_agent58.py` (93 unit tests OK).
- New evidence (small derived JSON/text, no game data):
  - `analysis/release_gate/p95_agent58_successor/`:
    `successor_matrix.json`, `successor_matrix_stdout.txt`,
    `positive_verify.json`, `negctl_split.json`, `negctl_missing_boot.json`,
    `negctl_stale_elf_pin.json`, `successor_stage_manifest_agent58.json`.
  - `analysis/release_gate/p95_agent58_merge_gates/`:
    `owner_claim_audit.json`, `release_gate_merge_verdict.json`,
    `release_truth_gate.json`, `check_wave5_no_placeholders_strict.json`,
    `verify_p30_release_reference.json`, `reconcile_release_gaps_agent11.json`,
    `compile_gameplay_data_check.json`, `compile_gameplay_unittest.txt`,
    `p95_agent1_original_crossreview.json`, `p34_unittest_failure.txt`,
    `build_ctest_summary.txt`.
- Report: `reports/helpers/p95-agent-58.md` (this file).

## Verification

Evidence hashes (sha256 prefix, bytes; hashes are of the committed files,
which git stores LF-normalized) under
`analysis/release_gate/p95_agent58_merge_gates/`:

| File | Bytes | sha256 (16) |
| --- | --- | --- |
| `owner_claim_audit.json` | 21,697 | `5c84d35ae7db8ea2` |
| `release_gate_merge_verdict.json` | 49,790 | `6d10cbe0d9b96e50` |
| `release_truth_gate.json` | 12,142 | `c24e54be5af3c2e7` |
| `check_wave5_no_placeholders_strict.json` | 3,497 | `a0d6cbb85f6409db` |
| `verify_p30_release_reference.json` | 7,887 | `d274e389dedb1383` |
| `reconcile_release_gaps_agent11.json` | 11,239 | `e1c7aeffe83c40a0` |
| `compile_gameplay_data_check.json` | 10,568 | `85bd85252fbdb9c0` |
| `compile_gameplay_unittest.txt` | 121 | `1dd7b667da5465fe` |
| `p95_agent1_original_crossreview.json` | 6,124 | `11c9fa0bb127cf20` |
| `p34_unittest_failure.txt` | 982 | `12c02e6b53461575` |
| `build_ctest_summary.txt` | 336 | `2c510df22ba95a6b` |
| `validate_repo_partial_agent58.txt` | 5,299 | `bac2afd7938c02f7` |

Under `analysis/release_gate/p95_agent58_successor/` (sha256 prefix, bytes):

| File | Bytes | sha256 (16) | Result |
| --- | --- | --- | --- |
| `successor_matrix.json` | 19,661 | `ebc0a3c5b98dada0` | verdict PASS, problems [] |
| `positive_verify.json` | 155,518 | `7a72ee6fe4df868e` | PASS 279/279, exit 0 |
| `negctl_split.json` | 126,905 | `ebe88c6d82527eba` | FAIL rc 1, 2 failures |
| `negctl_missing_boot.json` | 130,523 | `f6e92a357881cf7a` | FAIL rc 1, 1 failure |
| `negctl_stale_elf_pin.json` | 132,197 | `d8b7924eecc329a3` | OLD_RUNTIME rc 3, 5 failures |
| `successor_matrix_stdout.txt` | 5,893 | `5f70284822a394eb` | full run log |
| `successor_stage_manifest_agent58.json` | 2,591 | `1e5481ce62a8cb5d` | stage hashes |

Exact commands/results run by me on this RDP:

- `python bin\ps4-fetch.py ensure` → `C:\dgps4-cache\original` 108 files.
- Worktrees: `wt_tip` at `2c594d42`; `wt_merge` at merge `c99b86b2` (parents
  `2c594d42`, `d8d0a25f`).
- `pwsh -NoProfile -File scripts\build_host.ps1 -Clean -Config Release
  -CxxStandard 20 -Generator Ninja` → build_rc=0, 198/198 ctest PASS; CMake
  configured CXX as GNU 15.2.0 (`C:/mingw64/bin/c++.exe`), Ninja.
- `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir
  analysis\release_gate\final --json-out … --quiet` on `2c594d42` → rc 2,
  BLOCKED, 14 components, 19 blockers, tree clean. Same on `c99b86b2` → rc 2,
  BLOCKED, 14 components, 19 blockers. (`release_gate.py` verifies the
  committed refreshed bundle fail-closed; `evidence_integrity` PASS.)
- `python tools\ci\validate_repo.py --quick --json-out …` (standalone, on
  `c99b86b2`) → stopped during `repo-hygiene-tests` `test_audit_repo.py` scan;
  partial log `validate_repo_partial_agent58.txt` shows `json-files` 2 errors,
  `asset-pipeline-gate` (2 metadata errors), `asset-pipeline-unittest`
  (1 failure, 13/14). Remaining validate check results cited in this report are
  the hash-anchored refreshed-bundle outputs.
- `python tools\ci\release_truth_gate.py --root . --with-device-selftest --json
  --out … --quiet` → rc 3 pending (12 PENDING, 0 PASS, 0 truth errors; device
  selftest 116/116).
- `python tools\ci\check_wave5_no_placeholders.py --root . --strict --json
  --json-out …` → rc 0 PASS 0 findings.
- `python tools\ps4\release_gate\verify_p30_release.py --reference-dir
  analysis\bundle_v2 --json-out …` → rc 0 PASS 37/37.
- `python tools\ps4\release_gate\reconcile_release_gaps_agent11.py --root .
  --check --json` → rc 0 ok=true.
- `python tools\assets\compile_gameplay_data.py --check --json` → rc 0 ok=true;
  `python -m unittest tests.assets.test_compile_gameplay_data` → 22 tests OK.
- `python -m unittest discover -s tests\ps4 -p "test_p34_*.py"` → 47 tests, 1
  failure (`80db1c7b…` != `7179a4b9…`).
- `python tools\gameplay\p95_agent1_original_crossreview.py --root . --exe
  C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
  --json-out …` → rc 0 PASS 14/2/0.
- `python -m unittest tests.ps4.test_verify_v21_release_agent58
  tests.ps4.test_verify_full_file_delivery_agent58
  tests.ps4.test_audit_interim_a30_agent58
  tests.ps4.test_audit_interim_staging_gaps_agent58` → Ran 93 tests, OK.
- On agent-30 (PKG in place, no 2.78 GB artifact copied): `python
  verify_successor_matrix_agent58.py --verify-script … --pkg
  D:\dg30_p95_successor\release_stage_single\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
  --stage … --elf …\drunken_goddess.elf --shader-manifest …\shader-manifest.json
  --reference-dir …\ref_bundle_v2 --toolchain …\OpenOrbis\PS4Toolchain
  --work-root … --expected-elf-sha256 881542f9… --expected-elf-bytes 9092056
  --expected-pkg-sha256 284a21a2… --expected-pkg-bytes 2785411072
  --expected-runtime-manifest-sha256 370f53cf… --expected-runtime-manifest-bytes
  292017 --boot-slice-cli …\dg_boot_slice_cli.exe --out …` → verdict PASS,
  problems [], all controls as in F3.
- `python tools\ps4\p95\agent58\audit_owner_claims_agent58.py --tip-worktree
  …\wt_tip --tip-gate-json … --merge-gate-json … --out
  analysis\release_gate\p95_agent58_merge_gates\owner_claim_audit.json` → audit
  JSON above (stored final verdict stale, report untouched, 19 blockers).

## Handoff / Next steps

1. **Owner (p95) must fix the claim/tree mismatch**: regenerate
   `analysis/release_gate/final_verdict.json` from the actual final gate run on
   the final candidate tree (replacing the stale p85 JSON with stale signoff pin
   `636bcce1…`), and append the promised gate-results section (14 components,
   19 blockers, exact commands/exit codes) to `reports/tasks/p95.md`. Do not
   sign RELEASE_READY: exit code is 2 BLOCKED.
2. **Clear the host-side blockers**: refresh p34 committed evidence source pin
   (`80db1c7b…` → current `7179a4b9…`); fix the 8 `validate_repo --quick`
   failures — `json-files` (UTF-8 BOM in
   `analysis/parity/p89_live_capture_a34/run_config.json`; and
   `analysis/release_gate/p95_owner/bootslice_positive.json`, which is
   key=value text with a `.json` suffix), the resulting
   `asset-pipeline-gate`/`asset-pipeline-unittest` failures,
   `ui-recovery-validate`, `parity-harness-tests`, `placeholder-gate`, and
   repo-hygiene (`repo-hygiene-tests`/`repo-hygiene-audit`, currently
   allowlisted as pre-existing rather than fixed); p29 FAIL (5/1), p31
   added-test 300 s timeout, p28 console-command tokens in `ps4_entry.cpp`,
   and parity original gap (0/6 profiles, 0 port screenshots vs 66 original;
   see `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` par01-par14).
3. **Pick and publish one final artifact with provenance**: canonical
   `c1d9a22a…` (host PASS 286/286, but ELF OpenH264 OFF and tag `35e15dee` not
   descended from declared `5ad3c14a`), or agent-30 successor `284a21a2…`
   (host PASS 279/279 with OpenH264 ON ELF `881542f9…`, not published). Rebuild
   from the final evidenced source tip, re-run my verifier matrix, then test on
   a real PS4: boot/crash retest + all 12 hardware gates. Only exit 0
   RELEASE_READY with 12/12 console evidence is valid signoff.
4. **PS4 crash re-test focus**: verify `/app0` contains the 3 boot pins, 3×
   uniform720 `370f53cf…` manifest, 7 shaders, and that the embedded ELF/eboot
   has no `C:/Program Files/Git` tokens; expected boot slice reaches title
   (ticks=2482, trace `f476557f2ade1144`); missing pins must fail closed with
   `AssetMissing: Boot.umap` rather than crashing.
5. **Gameplay fidelity WARNs from original cross-review**: wire recovered
   level advance/rule-change cost (levels 2–5, T13 cost) and resolve
   `price_scale`/native `GetRerollCost` multiplier layering; re-run
   `p95_agent1_original_crossreview.py` until 0 WARN.
6. Evidence for reviewers: this branch (`agent-58/help-p95`), evidence dirs
   above, and P93-22 canonical evidence on `agent-58/help-p93` (`e5cf1c2a`).

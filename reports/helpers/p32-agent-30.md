# p32 — Independent parity and no-placeholder audit (helper agent-30)

## Summary

Helper slice for `p32` on branch `agent-30/help-p32` from `origin/main` `b4cdd43c996259a14821763893b747446bc8d85f`.
No owner `agent-51/p32` work branch existed on `origin` at audit time (only `claims/p32` and helper refs), so this
slice audits `origin/main` plus the pushed wave-5 task branches directly. I did not edit
`docs/RELEASE_GAPS.md`, `analysis/release_gaps.json`, other agents' reports, `board/`, or `bin/`.

Delivered a deterministic stdlib-only auditor (`tools/ci/p32_parity_audit.py`) with four independent slices and
six compact evidence JSON files. Headline confirmed findings:

- **No-placeholder is NOT met on main or on isolated wave-5 branches.** Re-running the p77 scanner on main gives
  **716 genuine findings / 136 suppressed** (identical to the p77 baseline, sha256 `2118ddf3…`), including
  **137 blocker**, 525 high, 54 medium. Scanning 9 representative wave-5 branches with the same p77 scanner keeps
  **blocker=137 on every sampled branch**; the best p77 reduction is `p35` (716→675, removing 41
  `PH-5X7-FALLBACK-GLYPH` hits only). An independent raw-signal scan of **244** pushed agent branches finds main at
  517 raw hits (486 files, 147 files with hits), 152 branches with net zero and 109 branches touching scanned code;
  largest raw reductions are p15 branches (-18/-21), largest raw increases are `p64` (+69, audio-smoke fake device /
  synthetic text) and `p18` (+33, largely comments/counters explicitly rejecting placeholder blocks and the 5x7 font).
  Raw signals are heuristic and not a gate.
- **Parity evidence provenance:** p02 and p49 are authentic original-build WARP captures: exe sha256
  `9c657b78…` (151,393,064 B) matches `C:\dgps4-cache\original`; p02 has 32/32 committed curated screenshots
  hash/byte-verified (162 raw shots, 1292 trace records, record-type counts match; the manifest trace hash is a CRLF
  working-copy hash, CRLF-normalised blob matches exactly while the committed LF blob differs by one byte per line);
  p49 has 13/13 boot_title and 21/21 late_flow shots b64→PNG sha256 verified, traces 216 and 771 records verified.
  p14 (6/6) and p51 (3/3) are **synthetic only** (`synthetic-unit-vector`, host replay; provenance explicitly says
  NOT parity-qualified). p52 is a 19-pair synthetic calibration matrix (7 expected PASS / 12 expected FAIL,
  expectation mismatches 0, `verdict PASS` = expectation match, not game-frame parity). p18 compares host renders
  against p02 original captures (15/15 and 13/13 reference hashes match p02): **full-frame parity 0 pass / 15 fail
  and 0 pass / 13 fail**, UI-only near-match 2/15 and 3/13 with residual alignment lists. **Full original-vs-port
  parity is NOT demonstrated.**
- **UI/asset reference existence:** 93/93 layout textures resolve (62 exact manifest paths + 31 via the p18
  `ui_texture_index` pack_path mapping; index 91/91 pack paths present and sha256-matched; the 2 not in the index are
  exact manifest paths). `p30` bundle-v2 covers all 31 v1-verbatim-missing paths (17 alternate paths + 14 index pack
  paths). Fonts 17/17 present and sha256-matched; sounds 10/10; the 4 UI video references (`t_fam_standby_a_typec_07`
  and `t_prerender_op_{en,jp,sc}`) are named by original filename and resolve via `prepared_movies_manifest.json` to
  `video/movie_60/68/69/70.mp4` (all present in v1 and v2). 23/23 layout widgets exist in `widget_inventory.json`
  with widget trees (0 in the bundle manifest because they are class definitions, not payload entries); open item:
  `widget_inventory` has 101 widget blueprints / 100 trees, with `WB_OverkillBonus` lacking a widget tree. 9/9
  external dataset files exist and match declared `dataset_sha256` under the canonical-JSON encoding (the declared
  hash is not the raw file hash). `reference_integrity.json` recount is fully consistent: 154 refs, 583 occurrences,
  statuses 124 resolved / 9 external_dataset / 16 not_converted / 4 runtime_owned / 1 engine_internal, 0 missing.
- **Claim re-counts:** q08 `analysis/release_gaps.json` counts all match their own contents (15 subsystems:
  4 implemented+pending hardware, 11 partial, 0 implemented+host-tested, 0 missing; 66 placeholders/unknowns
  [13 placeholder, 26 unknown, 5 assumption, 9 unwired, 5 limitation, 4 missing, 4 drift]; 12/12 hardware gates
  PENDING, 0 pass; 4/4 preconditions PENDING; 8 top blockers; 15/15 artifact hashes verified). It remains a
  historical wave-4 clean-room register (generated 2026-12-29, base `c8edad6d…`), not a wave-5 sign-off.
  p30 bundle-v2 claims confirmed: 2681 entries, 10 packs, pack bytes 2,444,803,422 + loose 118,386,369 =
  2,563,189,791 B; manifest sha256 `e74af7a2…` matches `bundle_lock.json`. Host build of main: ctest **141/141
  passed**, inventory OK 22 modules / 131 required / 141 registered. `validate_repo.py --quick` on main:
  **23 passed, 2 failed, 10 skipped — FAIL** (pre-existing repo-hygiene failures: `audit_repo` flags board task 231
  `tam06` as invalid task id + report-path mismatch, and `test_audit_repo.py` `test_cli_working_tree_clean` fails on
  that audit exit code, with a stale 140-task pin behind it).
- **PS4 hardware status remains PENDING** (0/12 gates pass; no console or hardware run was performed).

## Findings

### 1. No-placeholder / stub / fallback scan

**p77 scanner re-count (confirmed).** Using `tools/qa/placeholder_scan.py` from `origin/agent-9/p77`
(commit `19a454af`, scanner sha256 `ef735d88b310ffc385987327076b24016321238b465d5dbb959ef270cb6ee012`, 47,852 B)
against main `b4cdd43` produced a scan JSON byte-identical (sha256 `2118ddf349e6cf4e31ab351165406d51511bcea89c28b81afb2b1d4d7cc45214`,
364,089 B) to the branch baseline: 520 files, 15 rules, 10 allowlist entries, 716 genuine findings across 104 files,
136 suppressed benign, config sha256 `117014065a6779ae8b27f00a111c41b72c79ed67fdb01d94570413649597320e`.
Severity: blocker 137 / high 525 / medium 54. Top rules: GAME-RULEHOOK 245, PH-PLACEHOLDER-STATE 119,
GAME-HYPOTHESIS 102, PH-5X7-FALLBACK-GLYPH 44, GAME-DIAGNOSTIC-CONTINUE 40, STUB-RENDER-BACKEND 39,
PH-GENERIC-PLACEHOLDER 31, GAME-CLEANROOM-MARKER 25, PH-HASHED-BLOCK 20, CLAIM-UNVERIFIED 18, STUB-DECODE-HOOK 15,
STUB-PS4-BUILD-GNM-OFF 8, STUB-TODO-MARKER 5, STUB-BLACK-FRAME-SHELL 3, STUB-VIDEO-FFMPEG-DEFAULT-OFF 2.
The `--gate --strict-stale` ratchet passes with new=0, stale=0, config matched — this means no regression vs the
716 baseline, **not** that placeholders are gone.

**p77 scanner on selected isolated wave-5 branch archives** (`git archive <ref> src scripts/ps4`, scanner `--root`,
evidence `analysis/release/p32_agent30_p77_branches.json`, all branches keep blocker=137):

| Task | Branch | Findings | Δ vs main | blocker / high / medium |
| --- | --- | ---: | ---: | --- |
| main | `origin/main` b4cdd43 | 716 | 0 | 137 / 525 / 54 |
| p15 | `origin/agent-20/p15` `8deae2f6` | 715 | -1 | 137 / 518 / 60 |
| p17 | `origin/agent-3/p17` `620561e2` | 717 | +1 | 137 / 526 / 54 |
| p18 | `origin/agent-32/p18` `afb9a242` | 739 | +23 | 137 / 527 / 75 |
| p19 | `origin/agent-12/p19` `0c0719e0` | 717 | +1 | 137 / 525 / 55 |
| p21 | `origin/agent-4/p21` `b86008d6` | 714 | -2 | 137 / 523 / 54 |
| p25 | `origin/agent-11/p25` `661f7b8c` | 719 | +3 | 137 / 525 / 57 |
| p27 | `origin/agent-49/p27` `24aa9d0d` | 709 | -7 | 137 / 522 / 50 |
| p35 | `origin/agent-57/p35` `42561c05` | 675 | -41 | 137 / 484 / 54 |
| p64 | `origin/agent-39/p64` `99974f3d` | 717 | +1 | 137 / 526 / 54 |

`p35` removes only `PH-5X7-FALLBACK-GLYPH` (44→3, delta -41); every other rule and the blocker count are unchanged.

**Independent raw-signal scan on all pushed wave-5 branches (confirmed counts, heuristic meaning).**
`p32_parity_audit.py scan` scans `src`, `scripts/ps4` and `tools/{ci,parity,qa,rev,ui}` with 11 patterns separate
from p77's rules (rule hits can overlap; not a gate). Main: 517 raw hits in 486 files (147 files with hits):
RAW-PLACEHOLDER 137, RAW-HYPOTHESIS 126, RAW-CLEANROOM 66, RAW-SYNTHETIC 52, RAW-FAKE-MOCK 45, RAW-STUB 40,
RAW-PLACEHOLDER-ASSET 23, RAW-FALLBACK-GLYPH 14, RAW-TODO 8, RAW-NOT-IMPLEMENTED 6. 244 `origin/agent-N/(help-)pNN`
branches compared by multiset delta keyed on (rule, path, sha1(normalised line text)): 152 net 0, 109 change scanned
files. Largest reductions: `agent-23/help-p15` -21, and owner p15 plus five p15 helper branches -18 each; `p27` -8.
Largest increases: `p64` +69 (RAW-FAKE-MOCK 19, RAW-SYNTHETIC 50 — audio-smoke fake device harness comments/test
code), `p18` +33 (RAW-PLACEHOLDER 17, RAW-PLACEHOLDER-ASSET 10, RAW-FALLBACK-GLYPH 2, RAW-CLEANROOM 1,
RAW-FAKE-MOCK 1, RAW-SYNTHETIC 2) and p18 helper branches +18..+41 (max `agent-58/help-p18`). **Hypothesis/interpretation:** sampled p18 new
lines are comments/counters that explicitly reject placeholder blocks and the 5x7 fallback font (e.g.
`// Never falls back to placeholder blocks or the 5x7 bitmap font` and `placeholders=%u` statistics), so the raw
increase is not proof of a placeholder regression; p77's own scan (+23) needs owner review too. Branches p21, p30,
p36, p49, p52, p77, p85 have raw net 0.

### 2. Parity evidence reality check

| Evidence | Ref / head | Authoritative content | Provenance verdict |
| --- | --- | --- | --- |
| p02 capture | `origin/agent-6/p02` `cd65c4ac` | 32/32 curated PNG blobs byte+sha256 verified (15,366,996 B); 162 raw shots (manifest notes 117 of 162 raw screenshots not committed); trace 1292 records, record-type counts match; exe sha256 `9c657b78…` = cache exe | **Original build WARP capture**, verified; trace manifest hash is CRLF working-copy form (`7f344ddb…`), LF blob `333aebf1…`; CRLF-normalised blob reproduces `7f344ddb…` exactly |
| p49 boot_title | `origin/agent-37/p49` `16c13798` | 13/13 shots b64→PNG sha256+bytes+sidecar verified; trace 216 lines, sha/bytes match; exe sha matches cache | **Original build WARP capture**, verified (`runnermv4wwbs`, fresh userdata) |
| p49 late_flow | `origin/agent-37/p49` | 21/21 shots b64→PNG sha256+bytes+sidecar verified; trace 771 lines, sha/bytes match; exe sha matches cache | **Original build WARP capture**, verified (seeded save interactive flow) |
| p14 golden traces | `origin/agent-17/p14` `99ff3779` | 6 entries, 6/6 golden blobs sha/bytes verified; manifest sha `5694ad07…` | **Synthetic only** (`source=synthetic`, `provenance=synthetic-unit-vector`, descriptions say not game evidence) |
| p51 replay/traces | `origin/agent-35/p51` `72a234d9` | 3/3 trace blobs + sidecars sha/bytes verified; manifest sha `584b3ac5…` | **Synthetic host replay only** (`source=host`, `synthetic=true`; manifest provenance says NOT parity-qualified) |
| p52 screenshot diff | `origin/agent-29/p52` `6095b02f` | report sha `c389f527…`; 19 pairs = 7 expected PASS + 12 expected FAIL; 19/19 expectations met, mismatches 0, `verdict PASS` | **Synthetic calibration fixture matrix only**; PASS is expectation match, not parity on game frames |
| p18 host UI captures | `origin/agent-32/p18` `afb9a242` | 15 capture pairs + 13 agent29 pairs; all 28 reference frames match p02 manifest sha256; 28 host golden frames; full-frame **0 pass / 15 fail** and **0 pass / 13 fail**; capture evidence: UI near-match 2/15 (`title_default`, `title_has_save`), screen mapping aligned 9 / partial 4 / mismatch 2; agent29 parity: UI near-match 3/13 (`title`, `result_level`, `title_default`), UI residual aligned 7/10, mapping aligned 7 / partial 3 / mismatch 3, p22 cross-check 10/10 | **Partial UI-layer parity work against real p02 captures; full-frame parity not met**, residual list honest |
| p85 cross-check | `origin/agent-2/p85` `21941ba2` | evidence sha `026cd13a…`; its scan-of-main values agree with fresh p77 scan (716/136/520/severity); truth verdict NOT_MET/NOT_DEMONSTRATED | Consistent with this audit |

No full original-vs-port parity exists. p02/p49 provide real original reference data; p18 is the only slice
comparing a port render against those originals and it passes only a UI-layer near-match subset, never full frame.

### 3. UI/asset reference existence (main + p18 index + p30 bundle v2)

- Layout textures: 93 runtime paths in `analysis/ui/runtime/ui_layouts_bundle.json`; v1 manifest exact match 62
  (including `textures/ui/common/line_0316` and `textures/ui/gameover/daialgue_0316`); 31 are not verbatim paths
  (19 direct, 11 texture-array layers, 1 paper-sprite texture). The p18 `ui_texture_index.json` (91 entries:
  exact 60, ui_art_to_art 15, inventory_fragment 10, trailing_underscore 6) maps all 91 to `pack_path`s present in
  v1 manifest with matching sha256 (0 missing, 0 sha mismatches) → **93/93 resolved, 0 unresolved**. Bundle v2
  covers all 31 v1-missing paths (0 direct, 17 alt `textures/ui/→textures/`, 14 via index pack_path, 0 unresolved).
  Note: `ui_layouts_bundle` texture sha256 is the converted PNG hash while manifest sha256 is the packed runtime
  hash, so a direct hash comparison is not expected to match.
- Fonts 17/17 present in manifest and sha256-matched (`data/ui/font_manifest.json`); sounds 10/10 present.
- Videos: 4 UI references use original filenames; `analysis/video/prepared_movies_manifest.json` maps
  `T_FAM_STANDBY_A_TYPEC_07→movie_60`, `T_PRERENDER_OP_EN→movie_68`, `JP→movie_69`, `SC→movie_70`; all 4 targets
  (`video/movie_NN.mp4`) exist in v1 and v2 manifests → **4/4 resolved** (naive exact-path check would flag all 4).
- Widgets: 23/23 in `widget_inventory.json` with widget trees; 0/23 in bundle manifest (expected: class definitions
  compiled/kept as layouts, not payload). `widget_inventory` reports 4201 packages scanned, 101 widget blueprints,
  100 widget trees, 1028 nodes, **1 widget without tree: `WB_OverkillBonus`** (explicit residual item).
- External datasets: 9/9 files exist; 9/9 declared `dataset_sha256` match canonical JSON serialization
  (`json.dumps(sort_keys=True, indent=2, ensure_ascii=False)+"\n"`, per `tools/assets/compile_ui_layouts.py`);
  raw file sha256 differs for 9/9 as expected from that canonical encoding.
- Reference integrity re-count: 154 refs, 583 occurrences, status counts resolved 124, external_dataset 9,
  not_converted 16, runtime_owned 4, engine_internal 1; reason counts (21 explained unresolved): material 9,
  media_player 4, material_instance 3, texture_array 2, engine_script_enum 1, niagara 1, paper_sprite 1; missing
  localization_keys/runtime_assets/sounds_without_extracted_wav/text_bindings all 0; all 5 consistency checks true.

### 4. Claim re-counts, host verification, and register status

- q08 `analysis/release_gaps.json`: schema `dgps4.release-gaps/1`, generated 2026-12-29T19:15:10Z on clean-room
  snapshot `c8edad6d…`; 15 subsystems (11 partial, 4 implemented+pending hardware), 66 placeholders/unknowns,
  12 hardware gates all PENDING (0 pass), 4 preconditions PENDING, 8 top blockers, 15/15 artifact files verified
  (bytes + sha256). `python tools/ci/check_release_gaps.py` → PASS, 6 passed/0 failed, docs_links_checked=296,
  report_bytes=12889. Main `docs/RELEASE_GAPS.md` has 44 `PENDING` occurrences and is the historical wave-4 audit;
  p33 branch adds a historical banner (not edited here). **Register consistency confirmed; wave-5 currency not claimed.**
- p30 bundle-v2 (`origin/agent-4/p30` `744040a6`): manifest 1,131,680 B sha256 `e74af7a2…`; 2681 entries
  (texture 1225, audio 890, data 375, raw 89, video 85, font 17); 10 packs; pack bytes 2,444,803,422 + loose
  118,386,369 = total 2,563,189,791 B; `bundle_lock.json` manifest sha matches; all claims confirmed.
- Host build of main `b4cdd43`: 456/456 build steps, 69 executables, `ctest` **141/141 passed** (42.62 s),
  `host_test_inventory.py` OK 22 modules / 131 required / 141 registered / C++20 — matches the p85 helper claim.
- `python tools/ci/validate_repo.py --quick` on main: **23 passed, 2 failed, 10 skipped (666.7 s), RESULT FAIL**.
  Observed failure detail: `audit_repo.py --json` reports `board/tasks.json` tasks[231] as `invalid task id 'tam06'`
  and report path `reports/taming/tam06.md` != `reports/tasks/index-231.md` (board_tasks=232, passed=false). Direct
  `python tools/ci/test_audit_repo.py -v` → Ran 19 tests in 65.151 s, FAILED (failures=1): 18 ok,
  `RepoIntegrationTests.test_cli_working_tree_clean` FAIL with `AssertionError: 1 != 0` (its `audit_repo` subprocess
  exits 1 on the board errors); that test also pins `board_tasks == 140`, now 232.
  Both are pre-existing main hygiene issues in `tools/ci` + `board/tasks.json`, unrelated to this audit's files;
  **main is not validator-green**.

## Changes

New files only (no edits to existing docs/registers/other reports):

| Path | Bytes | SHA-256 |
| --- | ---: | --- |
| `tools/ci/p32_parity_audit.py` | 69,544 | `64cfaee69905b12de4fe4b591f3a0254876993f4ddf952d1eebbe27c1a0c2609` |
| `analysis/release/p32_agent30_scan.json` | 651,409 | `b98734f54a914b2a82bf002ad2498c665d10e84ad62b632c4553c2c73dcbf76b` |
| `analysis/release/p32_agent30_ui.json` | 22,616 | `4e59e248f628b7415041075fb601e2eba9060a808bc71a949254048f025f0aa0` |
| `analysis/release/p32_agent30_parity.json` | 27,910 | `d5652cc98c3e314e83417fa7c7d56ad0f994b9e1d65e2b644964e4278fb54b8f` |
| `analysis/release/p32_agent30_claims.json` | 15,799 | `3b047362f4e3cd861b25cf087d8366322eb5bc7ab82ac02c292922a1eaa7f771` |
| `analysis/release/p32_agent30_p77_branches.json` | 11,380 | `a86d7ca3862c07cf08b3042c6086a6e946e2632d3c4890527ee9af6231e5ca96` |
| `analysis/release/p32_agent30_host.json` | 2,720 | `3fdd44e9809fffb540233a29581a18c79695213011d1c768d1590d8172d04056` |
| `reports/helpers/p32-agent-30.md` | this report | — |

`p32_parity_audit.py` subcommands: `scan`, `ui`, `parity`, `claims`, `all`. It uses only Python stdlib and git
(`ls-tree`, `cat-file --batch`, refs), writes no timestamps, and reads refs so it never mutates the working tree.

## Verification

- `python tools\ci\p32_parity_audit.py all --repo . --out-dir analysis\release --fresh-scan <temp>\wt\main_scan.json --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  → `all: scan_main=517 branches=244 ui_textures=93/93 parity_original_captures=True p77=716` (exit 0).
  Determinism: hashes before/after rerun identical for scan/ui/parity/claims (the four sha256 values above);
  `python -m py_compile tools\ci\p32_parity_audit.py` OK.
- p77 fresh scan command: `python <p77 worktree>\tools\qa\placeholder_scan.py --root <main repo> --json-out <temp>\wt\main_scan.json`
  → 716 genuine, 136 suppressed benign; gate PASS (new 0, stale 0, config matched). Fresh output sha256 equals
  baseline `2118ddf3…`; `identical_to_baseline_findings=true`, `identical_to_baseline_suppressed=true`.
- p77 branch scans: `git archive <ref> src scripts/ps4 | tar -x -C <temp>/raw_scan/<task>` then
  `python <p77>\tools\qa\placeholder_scan.py --root <dir> --json-out <temp>/raw_scan/<task>.json` for the 9 refs in
  the table; all reported `placeholder scan: <N> genuine findings, 136 suppressed benign`; results recorded in
  `analysis/release/p32_agent30_p77_branches.json`.
- Original exe independently hashed: 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
  matches `env.exe_sha256` in p02 and `exe_sha256` in both p49 bundles.
- Host verification commands/results recorded in `analysis/release/p32_agent30_host.json`:
  cmake configure 6.2 s; ninja 456/456 steps; ctest 141/141 passed (42.62 s); host_test_inventory OK; 69 exe files.
  `python tools/ci/validate_repo.py --quick` → 23 passed, 2 failed, 10 skipped (666.7 s), FAIL (pre-existing
  hygiene, details above). `python tools/ci/check_release_gaps.py` → PASS 6/0.
- Parity blob verification by script (no manual claims): p02 32/32 curated shots, p49 13/13 + 21/21 b64 shots,
  p14 6/6 golden blobs, p51 3/3 trace blobs; p18 references 15/15 + 13/13 match p02 manifest sha256.
- Fleet chat status posted to `#p32` (scope/announcement before audit); no peer DMs requiring action were received.
- Cleanup: temp p77 git worktree and selected branch archives live outside the repo; worktree removed and pruned
  (`git worktree list` shows only `C:/dgps4-a30/repo`).

## Handoff / Next steps

- **Owner agent-51 (`p32`):** use `analysis/release/p32_agent30_*.json` as the independent audit slice; rerun
  `python tools\ci\p32_parity_audit.py all ...` after wave-5 branches land to recompute every number. Merge only
  through the normal integrator path from `agent-30/help-p32`.
- **No-placeholder gate remains unmet:** main still has 716 p77 genuine findings including 137 blockers; sampled
  wave-5 branches keep 137 blockers (p35 removes only 41 fallback-glyph highs; p18 adds 23 findings mostly from new
  UI code needing owner disposition). Do not sign off the wave-5 no-placeholder bar until the baseline is ratcheted
  toward zero after integration. Raw scan hits on p18/p64 should be reviewed by their owners as comments/test-harness
  text, not assumed regressions.
- **Parity:** full-frame parity versus original is 0 pass on p18 pairs; p14/p51/p52 are synthetic/calibration only.
  p18 hosts 28 real-capture-vs-render pairs; owners should drive UI-only near-match (2/15, 3/13) and residual UI
  alignment toward full-frame passes, and resolve the p18/missing widget tree `WB_OverkillBonus` plus package the p18
  `ui_texture_index` mapping (or add it to main bundle tooling) so UI layout textures resolve without a branch-only
  index.
- **Packaging/evidence hygiene:** p02 trace manifest records CRLF working-copy bytes/sha while the committed blob is
  LF; record the normalised hash or add a `.gitattributes` note so future verifiers do not flag it. Add the 4 UI
  video alias mappings (`T_FAM_STANDBY_A_TYPEC_07`→`movie_60`, `T_PRERENDER_OP_{EN,JP,SC}`→`movie_68/69/70`) to
  bundle docs/tools so exact-path audits resolve them directly.
- **Validator:** fix pre-existing main hygiene failures (`board/tasks.json` tasks[231] `tam06` invalid task id +
  report-path mismatch; `test_audit_repo.py` `test_cli_working_tree_clean` stale `board_tasks == 140` pin, now 232) so
  `validate_repo.py --quick` is green before release sign-off.
- **Hardware:** all 12 PS4 release gates remain PENDING (0 pass), 4 preconditions PENDING; this audit ran host-only
  and must not be cited as console evidence.

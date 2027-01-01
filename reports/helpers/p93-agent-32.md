# p93 — P93-41: p90 UI/replay/gameplay verification on fixed-ELF candidate (agent-32 helper)

## Summary

Independent verification of the **p90 UI / replay / gameplay** slice on the
canonical fixed-ELF v2.1 candidate, with comparison against the original game
cache (`C:\dgps4-cache\original`). No p90 regression was found in the shipped
candidate; two process/evidence gaps and the known release blockers below need
owner action.

Candidate under test (per owner `reports/tasks/p93.md`, `reproduce.sh`, and
published tag `ps4-fake-pkg-v2.1` @ `35e15dee`, owner tip `d8d0a25f`):

- ELF source tree: `5ad3c14af19980e608cbaf7f840f82773c52d967` (p95 + p87 + p86 + p20 + p90)
- Embedded ELF `drunken_goddess.elf`: 8,561,560 B, sha256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
- Single-file PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: 2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
- Embedded fSELF eboot: sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`
- Live link: https://gofile.io/d/mIkbc6ge (fresh-download PASS 64/64 by peers; not re-downloaded on a32 this season)

Result in one line: **p90 slice fresh and all p90 host tests/strict gates PASS**
(host ctest 198/198; strict placeholder gate 0 findings/292 files; p90 tip
`ca30da08` passes standalone); **p77 ratchet gate FAIL on the integrated tree is
integration re-anchor drift only** (32 new / 61 stale, audit PASS, all 32 new
findings in files first modified after p90 by later merges; baseline refresh is
an owner action); **p20 committed playthrough golden is stale** versus a fresh
deterministic trace (p87 `level_runtime` event + GameData digest change; ctest
still passes because its regex expects the new 733-record count); **original
parity remains `ORIGINAL_PARITY_GAP`** (reference-only originals gate=false);
**PS4 console boot remains PENDING**.

Evidence bundle: `reports/evidence/p93/agent32/p93_agent32_p90_verification.json`
(39,142 B, sha256 `5e3eee40a37c3a6ff98b7f02d6e01deffc526b76cbc051824517c066b399a83e`).

## Findings

### 1. Candidate identity and artifact metadata (confirmed)

- Remote owner build output on agent-30
  (`C:\dgps4-a30\work\p93_a44_final_p95p87\out`, copied to
  `C:\dgps4-a32\work\p93-32-a30meta`): `build-info.txt` 2,776 B
  `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc`;
  `package-report.json` 272,190 B
  `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51`;
  `reproduce.sh` 96,268 B
  `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c`
  (remote `certutil -hashfile ... SHA256` matches); `SHA256SUMS.txt` 1,482 B
  `769eb36cdfbba95a3f2b825a502f6e9fececa3098af33e4fbda3738407109023`
  with **17 entries**; 8/8 metadata files copied locally match their listed
  digests. Remote ELF `certutil` = `a1b86d9f...` (8,561,560 B); local
  `work\p93-a32-final` copies of ELF/build-info/package-report match the same
  hashes.
- `package-report.json`: `pkg_extract` 421 checked / 421 matched / 0 mismatches
  (root `uroot`); staging asset files 96, extra asset files 321 (191,388,946 B),
  total staged files 423; PKG bytes 2,784,952,320 sha256 `c1d9a22a...`.
- SHA256SUMS discrepancy reconciled: the older local copy
  (`work\p93-a32-final\SHA256SUMS.txt`, sha256 `e7c9cef0...`, 1,482 B) differs
  from the final remote file **only on line 17**: stale local pinned
  `reproduce.sh` `b4e44eb0...`, while final remote pins `7f539d3a...`, which
  equals the actual remote `reproduce.sh` hash and the owner report. The final
  metadata is coherent; the local copy is a leftover from an earlier export
  (also missing `reproduce.sh`/eboot/oelf).
- ELF token scan on local `a1b86d9f...`: 0 `C:/`, 0 `C:\`, 0 `Program Files`,
  **1 NUL-wrapped `/app0/assets/shaders` at file offset `0x5459b5`
  (5,527,989)**, 0 `WelsCreateDecoder`. This confirms the MSYS shader-path
  defect is gone and is consistent with the peers' OPENH264=OFF finding
  (candidate carries no Wels decoder; 85 movies cannot decode; peers a5/a15
  report video decode is not on the boot/title path).

### 2. p90 slice integration freshness (confirmed)

Diff base `44401792..p90_tip ca30da087e361b2885922a10c123b893b5d30627` = 152
files (118 M / 30 A / 4 D). On canonical `5ad3c14a`:

- 132 non-deleted blobs identical (132/148).
- 16 blobs modified after p90 **only by later integration commits**
  (p86/p87/p20/p16/p95/p91/p92/p88/p89), map in the evidence JSON
  (`p90_freshness.changed`): `.github/workflows/build-ps4.yml`, `CMakeLists.txt`,
  `src/gameplay/bar_rules.{h,cpp}`, `src/ps4_app/ps4_runtime_ports.{h,cpp}`,
  `src/render/CMakeLists.txt`, `src/ui/CMakeLists.txt`,
  `src/ui/real/real_screen_renderer.cpp`, `src/ui/runtime/ui_screen_runtime.h`,
  `src/ui/tests/CMakeLists.txt`, `tests/ps4_app/CMakeLists.txt`,
  `tests/test_bar_rules.cpp`, `tests/test_bar_runtime.cpp`,
  `tools/ci/audit_repo.py`, `tools/ci/test_audit_repo.py`.
- 4 p90 deletions remain absent: `src/ui/bitmap_fallback_font.{h,cpp}`,
  `src/ui/tests/test_bitmap_font.cpp`,
  `tests/replay/golden/placeholder_demo.replay.json`.
- Prior P90-32 work intact on candidate: `src/platform/window_ps4.cpp`
  (10,562 B, sha256 `e216639f...`); `tests/replay/golden/boot_flow.replay.json`
  (19,977 B, sha256 `4399196a...`, blob `b3681720`, identical to p90 tip);
  `tests/replay/golden/manifest.json` (1,197 B, sha256 `d7f1fa24...`) expects
  trace `daa94841...`, 69 frames / 109 events / 94 ticks; `rank_parameters`
  declaration is clean (`SkillRankParameters rank_parameters(const RulesCatalog&
  catalog, int skill_id, int rank);`, no dead hook param).

### 3. Host build and p90 test suites (confirmed)

Host build from canonical `work\wt-p93-canon` in `work\p93-a32-build` (Ninja)
finished rc0 (660 steps, 119 `bin/*.exe`). `ctest` (log
`work\p93-32-ctest.txt`): **198/198 PASS, 0 failed, 29.34 s**.

Targeted p90 binaries run from `work\p93-a32-build\bin` (log
`work\p93-32-targeted-tests.log`), all rc0 except the bundle-dependent demo:

| Binary | Result |
| --- | --- |
| `dg_ui_tests.exe` | passed=122 failed=0 skipped=0 total=122 |
| `dg_scoring_ui_tests.exe` | 11/11 tests, 0 failed checks |
| `dg_scoring_ui_recovered_tests.exe` | 2/2 |
| `dg_scoring_ui_p16_agent29_tests.exe` | 10/10 |
| `dg_scoring_ui_p16_agent7_crosscheck.exe` | 2/2 |
| `dg_replay_tests.exe` | 10 tests, 546 checks, 0 failures |
| `dg_replay_runtime_input_tests.exe` | checks=261 failures=0 |
| `dg_gameplay_session_tests.exe` | 29/29 |
| `dg_gameplay_rules_tests.exe` | 10/10 |
| `dg_bar_rules_tests.exe` | 19/19 |
| `dg_bar_runtime_tests.exe` | 7/7 |
| `dg_ps4_window_fallback_tests.exe` | checks=46 failures=0 |
| `dg_playthrough_tests.exe` | 2 tests, 0 failed |
| `dg_p20_edge_flows_tests.exe` | 5 tests, 0 failed |
| `dg_runtime_app_tests.exe` | 26/26 |
| `dg_settings_ui_tests.exe` | 15/15 |
| `dg_ui_real_flow_demo.exe` | rc=1: `texture library open failed: cannot open C:/dgps4-cache/bundle/ui.dgpack ...` (environment, see below) |

`dg_playthrough_cli` is a ctest test name, not an executable; the CLI is
`dg_playthrough.exe` and it passed both in ctest and as two direct runs
(`work\p93-32-p20\run1`, `run2`). `dg_ui_real_flow_demo.exe` needs
`ui.dgpack` (92,409,984 B) + `textures.dgpack` (1,064,824,576 B) + 47 font
pages (49,283,072 B) in a local bundle cache, which is absent on a32; the
failure is a missing-asset environment error before any scenario runs, not a
test assertion failure. Real-asset UI frame rendering therefore remains covered
by peer p18/p88 evidence, not by a32 this season.

### 4. Placeholder gates and p77 ratchet triage (confirmed)

- Strict wave-5 gate: canonical `5ad3c14a` **PASS**, 0 findings / 0 warnings /
  0 blockers / rules_triggered 0 of 10, files_scanned 292
  (`work\p93-32-strict.json`); p90 tip `ca30da08` **PASS**, 0/0/0, 273 files
  (`work\p93-32-p90-strict.json`).
- p77 placeholder scan gate: p90 tip **PASS** new=0 stale=0 (554 findings,
  136 suppressed benign; `work\p93-32-p90-p77.json`). Canonical `5ad3c14a`
  **FAIL rc1**: 525 findings vs committed baseline 554
  (`analysis/placeholder_scan.json` sha `1be35d7b...`), **new=32, stale=61**
  (`work\p93-32-p77.json`).
- Ratchet audit `p90_ratchet_audit.py`: **PASS rc0**, config_sha256 match,
  total delta -29, new_by_change_kind = 23 `same_path_rule_changed_line` + 9
  `rule_exists_other_path`, `unexplained_new_rules=0`
  (`work\p93-32-p77-ratchet-audit.json`).
- All 32 new findings sit in 17 files that were each first modified after p90
  by later integration commits: 20 in `ed674676` (p95 candidate assembly),
  4 in `3727bc97` (p18/p87 slices), 4 in `b59ed033` (p92 GNM-ON), 2 in
  `168298e0` (p87 level/round state), 1 in `0e191f1c` (p87 rule-0002 gauge),
  1 in `a35c7023` (p20 snapshot). Examples reviewed: comment/string keyword
  matches in `scripts/ps4/ci/build-ps4-runtime.sh` (GNM-off diagnostic log
  line), `src/gameplay/bar_rules.cpp` (rule-hook comment),
  `src/gameplay/main_game_session.{h,cpp}` (hypothesis/policy comments),
  `src/gameplay/p87_agent43_fam_level_state.h` (placeholder-word comments);
  none is a p90 runtime placeholder or stub. Assignment map is in the evidence
  JSON (`p77_ratchet.new_finding_attribution`).
- Conclusion: the FAIL is a stale baseline anchor from integration re-writes
  of existing files, not a p90 regression. The gate cannot pass on the
  integrated tree until the owner refreshes the baseline.

### 5. p20 playthrough trace vs committed golden (confirmed regression in repo pins)

- Fresh `dg_playthrough.exe` run twice on `5ad3c14a` produces byte-identical
  traces: 733 records, 99,258 B, sha256
  `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`
  (`work\p93-32-p20\run1|run2\trace.jsonl`); `p20_trace_tool.py validate` rc0
  (`dg-p20-trace-check-v1`).
- Committed `analysis/parity/p20_full_playthrough.trace.jsonl`: 732 records,
  99,102 B, sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`;
  `check-golden` **FAIL rc1**.
- Root cause (reproduced): p87 integration inserts an event at tick 2571,
  seq 10, type `level_runtime`, detail
  `level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false`, which
  shifts all later event sequence numbers +1 and event count 557 -> 558;
  GameData save at tick 2651 is now 4,623 B
  sha256 `7d65aa32...` vs golden 5,752 B `7a3a1ba2...` (load tick 2671 same new
  digest); summary counters are records 733 / body_records 731 /
  save_profile_bytes 4623 / save_profile_sha256 `7d65aa32...` vs golden
  732 / 730 / 5752 / `7a3a1ba2...`.
- `tests/playthrough/CMakeLists.txt` `PASS_REGULAR_EXPRESSION` was updated in
  merge `534cdf28` to expect `records=733 body_records=731`, so ctest 198/198
  passes while the committed golden trace/golden JSON/docs are stale. Coverage
  gap: `check-golden` is not wired into ctest/CI.

### 6. Replay / input dossier and original exe identity (confirmed)

- `python tools\rev\verify_input_dossier.py --cli work\p93-a32-build\bin\dg_replay.exe`
  with original cache present: rc0, `checks: passed=1104 failed=0 skipped=3
  total=1107`; skips are original `Config/DefaultInput.ini`,
  `Config/DefaultUINavSettings.ini`, `Config/DefaultGame.ini` (not present in
  the 107-file core cache). Without `--cli`: rc0 `passed=1062 failed=0
  skipped=4 total=1066` (4th skip = live CLI replay). p90 report prior values
  (1056/0/2 and 1098/0/1) were from an environment without the original cache.
- Original cache fetched via `python bin\ps4-fetch.py ensure` (107 files);
  original exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` is 151,393,064 B
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  matching the pinned hash in `tools/parity/goldens/manifest.json` (confirmed
  by direct hash and occurrence count in the manifest).

### 7. Original-game comparison for p90 UI/fonts/flow (confirmed + gaps)

- **Fonts/assets:** all 17/17 face `source_asset` `.ufont` names in
  `data/ui/font_manifest.json` (57,142 B, sha256
  `b5d3d6244db9f1866a293555e95b15df6dc62d181ca02d751fb67fd3aa2056f6`)
  are present in the original cooked `.pak`/`.utoc`
  (`work\p93-32-original-fonts.json`). That manifest pins the atlas manifest
  `analysis/fonts/font_atlas_manifest.json` (4,096,679 B, sha256
  `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f`; 47
  pages 1024x1024 r8, 49,283,072 B, 92,157 glyph records, 15 faces baked /
  2 unbaked per manifest summary). On the extracted candidate payload on a30
  (`...\package-work\extract\uroot`, via my own script
  `C:\dgps4-a30\work\a32_verify_atlas_uroot.py`): manifest hash matches
  `85f200d7...`; **47/47 `.r8` pages match manifest sha256 + byte size** (0
  bad, 0 missing); `data/ui/font_manifest.json` is 57,142 B `b5d3d624...`.
- **Flow/state comparison:** original captured reference traces
  (`tools/parity/goldens/originals/...`, all `gate=false` reference-only):
  `p49.boot_title` states `boot -> title -> settings -> title -> menu -> cutscene`;
  `p49.late_flow` `title -> bar_round -> search -> bar_round -> cutscene ->
  bar_round -> result -> pause -> settings -> menu`; `p02.full_flow` `boot ->
  title -> settings -> menu -> cutscene -> bar_round -> result -> pause ->
  settings -> pause -> title -> load -> bar_round -> menu -> search`. The port
  p20 trace collapsed state sequence is `boot -> video -> title -> gameplay ->
  pause -> settings -> pause -> gameplay -> pause -> title -> menu -> bar_round
  -> search -> result -> save -> load`. Concrete matches: `boot`, `title`,
  `menu`, `bar_round`, `search`, `result`, `pause`, `settings`, `load` all
  appear on both sides. Concrete differences: port p20 has extra `video`
  (boot logo) and `save` screens; port uses `gameplay` where original captures
  label the bar-round screen `bar_round`; original `cutscene` screen is absent
  from the p20 trace; p49/p02 are separate original scenarios, not one
  like-for-like port scenario.
- **Parity gate vs parity gap:** `python tools\parity\run_parity.py gate
  --manifest tools\parity\goldens\manifest.json --require-original --report
  work\p93-32-parity-gate.json` returns rc0: PASS, 6 gate entries passed /
  0 failed, 3 original entries loaded-only (178 + 32 + 106 records), 6
  synthetic entries replayed 0 mismatches, manifest sha `accc66b5...`. This
  gate only checks reference goldens load (original entries `gate=false`), and
  does **not** establish parity: `analysis/parity/p89_port_vs_original.json`
  verdict remains `ORIGINAL_PARITY_GAP` (2 port replays of 60 records each,
  exact diffs 0/6, runtime diffs 0/6, semantic matches 0/6, port screenshots 0
  vs original 66; port-only replay slices miss 8 original screens). Host
  full-playthrough p20 is the closest port flow trace, but it has no
  screenshots and no `cutscene` screen.
- **ELF/replay relation to known gaps:** local ELF scan finds 0
  `WelsCreateDecoder` and 3 `DG_VIDEO` strings, consistent with OPENH264=OFF
  (0/85 movies decodable on console; peer a5 reports boot/title is not on the
  decode path). p16 source-tree delta absent from `5ad3c14a` remains a
  provenance gap (peer a33 found canonical ELF U10 gate semantically equal to
  shipping exe 0x144e08212..41; the ELF is not functionally wrong, but build
  source != p16-merged source).

### 8. What is confirmed vs hypothesis vs blocker

- Confirmed: candidate hashes/metadata coherence; p90 integration freshness;
  host build/ctest + targeted p90 suites; strict gate PASS; p77 drift
  attribution and ratchet audit PASS; p20 fresh trace determinism and stale
  golden root cause; p46 dossier counts; original exe hash; 17/17 original
  font assets; 47/47 shipped atlas pages; ELF shader-token cleanliness; p90
  prior artifacts intact.
- Hypothesis / not independently reproduced on a32: PS4 console behavior of
  `c1d9a22a` (no console; boot-slice PASS traces are peers' evidence); fresh
  gofile download/byte hash of the 2.78 GB PKG (peers' evidence; a32 verified
  remote metadata/extract via a30); p88/p18 real-asset rendered UI frames
  (demo requires 1.15 GB bundle cache not present on a32); audio/video runtime
  parity beyond peer findings.
- Blockers/open gaps for the release: PS4 console boot/GNM/UI/audio/video
  hardware evidence is PENDING (p95 release gate remains BLOCKED, 12/12
  console gates PENDING); OPENH264=OFF movie decode gap in shipped ELF;
  p16 delta/source-tree provenance gap; repo-default movie manifest still
  stale `1df0c144...` while package payload is correct `370f53cf...`; p93
  owner tree/meta is on a packaging lineage separate from `5ad3c14a` (ELF
  built from a clean archive of `5ad3c14a`); main `71fa26fe` does not contain
  p93/p95 wave-5 integration.

## Changes

- Added `reports/helpers/p93-agent-32.md` (this report) on branch
  `agent-32/help-p93`.
- Added deterministic verification evidence
  `reports/evidence/p93/agent32/p93_agent32_p90_verification.json` (39,142 B,
  sha256 `5e3eee40...`), containing p90 slice freshness map, p77 new-finding
  attribution, full targeted test results, p20 analyze/validate/golden data,
  font/original comparisons, artifact metadata reconciliation and remote
  extract atlas check.
- No source/data/code changes were made by this helper; all verification ran
  in isolated worktrees `work\wt-p93-canon` (`5ad3c14a`), `work\wt-p90-a32`
  (`ca30da08`), build `work\p93-a32-build`, and read-only checks on remote a30
  extract/metadata.

## Verification

Commands and logs (all on agent-32 unless noted; worktree `C:\dgps4-a32\work\wt-p93-canon`):

```powershell
python bin\ps4-fetch.py ensure   # 107 original files; exe sha 9c657b78... matches pinned
# host build in work\p93-a32-build (Ninja, canonical 5ad3c14a): rc0, 660 steps, 119 exes
ctest --test-dir C:\dgps4-a32\work\p93-a32-build --output-on-failure
#   -> 100% tests passed, 0 tests failed out of 198 (29.34 s)   [work\p93-32-ctest.txt]
# targeted binaries in work\p93-a32-build\bin (see table)        [work\p93-32-targeted-tests.log]
python tools\ci\check_wave5_no_placeholders.py --strict --json-out C:\dgps4-a32\work\p93-32-strict.json
#   -> PASS 0 blockers/0 warnings/0 findings/292 files, rc0
python tools\ci\check_wave5_no_placeholders.py --root C:\dgps4-a32\work\wt-p90-a32 --strict --json-out C:\dgps4-a32\work\p93-32-p90-strict.json
#   -> p90 tip ca30da08 PASS 0/0/0, 273 files
python tools\qa\placeholder_scan.py --root C:\dgps4-a32\work\wt-p90-a32 --gate --strict-stale --baseline analysis\placeholder_scan.json --json-out C:\dgps4-a32\work\p93-32-p90-p77.json
#   -> p90 tip PASS new=0 stale=0, 554 findings
python tools\qa\placeholder_scan.py --root C:\dgps4-a32\work\wt-p93-canon --gate --strict-stale --baseline analysis\placeholder_scan.json --json-out C:\dgps4-a32\work\p93-32-p77.json
#   -> FAIL rc1: baseline 554, current 525, new=32, stale=61
python tools\qa\p90_ratchet_audit.py --before analysis\placeholder_scan.json --after work\p93-32-p77.json --json-out work\p93-32-p77-ratchet-audit.json
#   -> PASS rc0: delta -29, 23 same_path_rule_changed_line + 9 rule_exists_other_path, unexplained_new_rules=0
work\p93-a32-build\bin\dg_playthrough.exe --repo-root work\wt-p93-canon --out work\p93-32-p20\run1 --trace work\p93-32-p20\run1\trace.jsonl --summary work\p93-32-p20\run1\summary.json
#   -> run1 == run2 = 733 records / 99,258 B / sha256 47417b66..., final_screen=load
python tools\parity\p20_trace_tool.py validate --trace work\p93-32-p20\run1\trace.jsonl --json --out work\p93-32-p20-validate.json
#   -> rc0
python tools\parity\p20_trace_tool.py check-golden --trace work\p93-32-p20\run1\trace.jsonl --golden analysis\parity\p20_trace_golden.json --json --out work\p93-32-p20-golden-check.json
#   -> rc1 (golden 8b579471 732 rec vs fresh 47417b66 733 rec)
python tools\rev\verify_input_dossier.py --cli work\p93-a32-build\bin\dg_replay.exe
#   -> rc0 passed=1104 failed=0 skipped=3 total=1107   [work\p93-32-input-dossier-cli.log]
python tools\parity\run_parity.py gate --manifest tools\parity\goldens\manifest.json --require-original --report work\p93-32-parity-gate.json
#   -> PASS rc0: 6 gate entries passed, 0 failed, 3 original loaded-only, manifest accc66b5...
```

Original/extract checks: `work\p93-32-original-fonts.json` (17/17 faces found in
original pak/utoc, exe 9c657b78 match true); remote a30 script
`a32_verify_atlas_uroot.py` -> manifest `85f200d7...`, 47/47 pages ok, 0 bad,
0 missing, `data/ui/font_manifest.json` `b5d3d624...`; remote `certutil` ELF
`a1b86d9f...` and `reproduce.sh` `7f539d3a...`.

## Handoff / Next steps

- **Owner p95/p20:** regenerate
  `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json` and `docs/parity_playthrough.md` from
  the fresh deterministic trace `47417b66...` (733 records), or explicitly
  document the accepted p87 `level_runtime`/GameData delta; wire
  `p20_trace_tool.py check-golden` into ctest/CI so a stale golden cannot pass
  under a regex-only test. Note the `534cdf28` ctest regex already expects 733
  while the golden stayed 732.
- **Owner p90/integrator:** refresh `analysis/placeholder_scan.json` baseline on
  the integrated candidate tree (re-scan + `--write-baseline`, committing the
  new baseline) and re-run `--gate --strict-stale` + `p90_ratchet_audit.py`;
  the 32 new / 61 stale findings are integration re-anchors, not p90
  placeholders, and are fully attributed in
  `reports/evidence/p93/agent32/p93_agent32_p90_verification.json`.
- **Owner p93/p95 release:** keep p93 final artifact findings truthful —
  `c1d9a22a` fixes the user crash causes at package level and reaches title in
  host boot-slice (peer evidence), but PS4 console confirmation is still
  PENDING; OPENH264=OFF and p16 provenance gap remain; commit the canonical
  `370f53cf...` movie manifest + extra list as repo defaults before any future
  rebuild; update agent-1 audit pins; p95 final release gate remains BLOCKED.
- **Next helper slice if desired:** rerun `dg_ui_real_flow_demo` over the
  shipped `ui.dgpack` + `textures.dgpack` + 47 atlas pages on a machine that
  holds the full bundle cache (or a30 after a local host build) and compare the
  28 frames against original p02/p49 screenshots; and rerun these p90 checks on
  any successor ELF/PKG (e.g. combined p16 + OpenH264 ON candidate) with new
  pins. Do not reuse this verification for a different artifact identity.

# p20 — Host full-playthrough core flow & deterministic trace (helper agent-9)

## Summary

Independent host-integration, save-format, scoring-result and docs-consistency
verification for p20 on the owner's landed post-p86 branch
`origin/agent-44/p20` @ `48388701` (`p20: full host playthrough trace, p86
scoring merge, p73 GVAS/INI save stage, docs + audits`), merged into helper
branch `agent-9/help-p20` at `b840e0a5`.

Final result on the landed tree: **PASS, 13/13 checks, 0 failed, 0 skipped,
0 gaps** (`dgps4.p20-agent9-host-integration/2`), with two fresh builds/runs
producing byte-identical output:

- Trace: **732 records / 730 body records**, **99,102 bytes**, sha256
  `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`,
  `final_tick=2674`, `final_screen=load`, all 10 required screens present.
- The owner-committed `analysis/parity/p20_full_playthrough.trace.jsonl` is
  byte-identical to the reproduced trace.
- Save/load is the recovered p73 GVAS/INI format, not clean-room DGRS:
  `GameData.sav` 5,752 B `7a3a1ba2…`, `SystemData.sav` 1,869 B `d007c2b8…`
  (byte-identical to recovered fixture `bcs_system_culture.sav`),
  `GameUserSettings.ini` 464 B `e57b3c0a…`.
- Post-p86 result/scoring values: `session_trace_hash=f142f4eacaa64e57`
  (559 entries, 32 ticks), `result_status_rows=4`, `result_bound=37`,
  `victory_coin base=0 coins=0 resolved=true unresolved=`, `add_coin
  amount=0 coin=0->0`, coin score delta/value 0 at tick 2590.
- Fresh build + full ctest: **185/185 PASS** (including
  `dg_playthrough_tests`, `dg_playthrough_cli`, `dg_boot_harness_tests`,
  `dg_p20_edge_flows_tests`); Python checker unit tests **40/40 OK**.

This delivery updates the existing helper checker/tests/evidence/report; no
owner files (`src/playthrough/**`, `docs/parity_playthrough.md`,
`reports/tasks/p20.md`) were edited by agent-9.

## Findings

1. **DGRS save gap is closed on the landed tree.** `dg_playthrough` writes
   `save_state/GameData.sav`, `save_state/SystemData.sav` and
   `save_state/GameUserSettings.ini`. The checker now parses GVAS independently
   (stdlib only) and validates it against `analysis/gameplay/save_format_recovered.json`:
   magic `GVAS`, FileVersion 3, UE4 522 / UE5 1018, engine 5.8.4 @ 58902052
   `++UE5+Release-5.8`, custom-version format 3 with the exact 83-entry table,
   typed class names (`/Script/Bacchus.BCS_SaveGame`,
   `/Script/Bacchus.BCS_SystemSaveGame`), property TypeTree/order subset, None
   terminator and 4-byte zero trailer, plus decoded values (`SaveDataVersion=3`,
   `Coins=50`, `UnlockedDrinkIDs=[10,20]`, 1 acquired soul, `SearchState`
   present, `CultureName=en-US`). The INI is checked for UTF-8/no BOM, CRLF,
   exact `[/Script/Bacchus.BCS_GameUserSettings]` section and 16 keys/order,
   `SoundVolumeMaster=100`. Legacy DGRS files are a hard failure; a non-GVAS
   magic is recorded as a gap.
   - `GameData.sav`: 5,752 B, `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7`,
     properties `[SaveDataVersion, UnlockedDrinkIDs, Coins, AcquiredSoulCounts,
     OwnedKeyItemIDs, EverAcquiredKeyItemIDs, RecentAcquiredSoulIDs, SearchState]`.
   - `SystemData.sav`: 1,869 B, `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071`,
     properties `[SaveDataVersion, CultureName]`, byte-identical to
     `src/save/tests/fixtures/bcs_system_culture.sav`.
   - `GameUserSettings.ini`: 464 B,
     `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83`.
2. **Post-p86 values confirmed; expected pins corrected for merged p20.**
   `f142f4eacaa64e57` / 559 entries / 4 status rows / 37 result bindings are
   the correct pins for the p20 base carrying newer p15/p16 changes, not
   p86-only's `9b591e95711a7b4e` / 547 entries (independently reproduced by
   helpers a31/a47/a22). Pre-p86 was `18ab32864d7c9869` / 559 entries / 6 rows
   / `base=100 coins=200` and is recorded as a gap if observed. Choice dialog
   keys (`SYS_05BTN_END_000` retry / `SYS_05BTN_TTL_000` title,
   `use_money=false`, `retry_text_resolved=true`) and growth scores
   (`xp.total` 0->0, `player.level` 1->1) match.
3. **Docs consistency now passes on landed docs.** `docs/parity_playthrough.md`
   (23,308 B, sha256 `e4b21d3eea64bbeb0456b0b03099e5356b70cfbc3ad928d0ef948bccafa300ba`)
   mentions 732/730 records, 99,102 B, trace sha `8b579471…`, all three save
   sizes/sha prefixes and `GameData`/`SystemData`/`GameUserSettings.ini`,
   `GVAS`, and `records=732`. The earlier DGRS/PersistenceService wording is
   now only an explicitly historical/negated limitation note ("earlier … no
   longer used"); the checker rejects active stale claims while allowing such
   negated history notes.
4. **Other integration checks pass unchanged:** boot prefix 108 playthrough
   records vs 107 p75 `dg_boot_harness_cli` prefix records cut at
   `title_entered` (tick 2549) with the single known tick-2500
   `TrickListButton` focus delta; 14 audio records from 5 executed scripts at
   ticks 2571/2590/2596/2601 matching `p20_av_cue_table.json` (25,213 B sha
   `5c38fa85…`, generator `--check` OK) and manifest/decoded assets; video
   `T_PRERENDER_OP_EN` play/end 2,433 ticks; UI mounted/bound paths resolve
   against 101 layouts + 63 r23 screen paths; p14 `run_parity.py validate`
   VALID and `p20_trace_tool.py validate` PASS; linkage has 26 `libdg_*.a`
   including all 7 required recovered libraries, no `libdg_runtime.a`, no
   `app_scene`.
5. **Honest scope limits remain (owner-documented, not regressions):** audio
   records are a recovered p13 table projection at dispatch ticks, not a
   `dg::audio` mixer/WAV decode; video records are the p75 boot-harness logo
   timeline, not host video decode; post-title/intro stages are scripted at
   fixed tick bases with no post-title `input` records; EventScript VM is not
   linked; growth uses xp 0 / level 1 inputs; no screenshots/console parity.
   These are recorded as warnings/limitations, not passed off as complete.

## Changes

- Updated `tools/parity/p20_agent9_host_integration_check.py` (schema
  `dgps4.p20-agent9-host-integration/2`, 79,753 B, sha256
  `e9e082597cddb60d0b185a1695dceef1377e552e90691527ce95cd5713e114cb`):
  independent GVAS envelope/property parser + schema validation, INI
  validation, exact-file/slot/digest checks, legacy DGRS hard failure;
  post-p86 scoring/result-row verification (`f142f4ea…`, 559 entries, 4 rows,
  37 bound, victory/add_coin/score/dialog checks); docs-consistency audit for
  `docs/parity_playthrough.md`; committed-trace reproduction check; 13 checks
  total. It only reads the repo and runs the two host binaries into a
  caller-provided work dir; it never edits owner files.
- Updated `tests/parity/test_p20_agent9_host_integration.py` (37,072 B, sha256
  `674724093dbb283c016baa43a7adaeaf3a26e78582808f8fdf0e5b25620c50f2`):
  40 pure-stdlib tests (was 28), adding synthetic recovered-GVAS/INI fixtures,
  header/property-order/values tamper negatives, truncated GVAS, fixture
  byte-match, INI rules, post-p86/pre-p86/mismatch scoring cases, docs stale /
  negated-history / missing-token cases.
- Refreshed `analysis/parity/p20_agent9_host_integration.json` (32,581 B,
  sha256 `8cbf74523696348d3a17709b564b2804191814a8fc6a906e25107b4107a08d15`)
  with the schema-2 evidence from two fresh runs on a clean tree at helper
  commit `2845f081` (source_state dirty=[], binaries sha256, per-check
  results, gaps=[], warnings).
- Removed stale `analysis/parity/p20_agent9_trace_pre_p86.jsonl` (pre-GVAS
  730-record helper copy); the owner-committed 732-record trace is now landed
  and verified byte-identical to reproduction.
- Updated this report. No changes to main, owner files, or other agents'
  branches.

## Verification

All commands from `C:\dgps4-a9` with `$env:PYTHONUTF8="1"`:

1. Merged landed owner head into helper branch:
   `git -C repo fetch origin "refs/heads/agent-*:refs/remotes/origin/agent-*" --prune`;
   `git -C repo -c user.name=agent-9 -c user.email=agent-9@fleet.local merge --no-edit origin/agent-44/p20`
   → merge commit `b840e0a5` on top of `48388701`; owner files verified intact
   (`src/playthrough/playthrough.cpp` 68,571 B sha
   `7fb33e9cf87969d560dd44c368b3700e183ddece5dc8ae8ffe1123646645ec6c`).
2. Fresh clean build (MinGW g++ 14.2, CMake, Ninja, `build-p20-4838`):
   `cmake -S repo -B build-p20-4838 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`;
   `cmake --build build-p20-4838 -j 16` → all 602 ninja steps, exit 0.
   Binaries: `dg_playthrough.exe` 5,712,998 B sha
   `a9d589bac88f4f108104b20ad24e93e6c9219768e254887fe698d04fa31ddeb8`;
   `dg_boot_harness_cli.exe` 3,464,499 B sha
   `07fa58241ae465a7f0b92b7f47fa2cd3055bcfb031fdff41a6ffbd222268a014`;
   `dg_playthrough_tests.exe` 5,776,425 B sha
   `1f83848092e328b749d2f94d083ae4dfd8459ed4533957c840b037b11faad493`.
3. `ctest --test-dir build-p20-4838 --output-on-failure` →
   **100% tests passed, 0 tests failed out of 185** (includes
   `dg_playthrough_tests` Passed 0.53 s, `dg_playthrough_cli` Passed 0.26 s,
   `dg_p20_edge_flows_tests` Passed 1.18 s, all 4 boot harness CLI tests).
4. Integration checker:
   `python repo\tools\parity\p20_agent9_host_integration_check.py --repo repo --playthrough-exe build-p20-4838\bin\dg_playthrough.exe --boot-harness-exe build-p20-4838\bin\dg_boot_harness_cli.exe --work-dir C:\Users\RDP\AppData\Local\Temp\opencode\a9_chk_4838 --build-dir build-p20-4838 --out <evidence.json>`
   → `PASS checks=13 failed=[] skipped=[] gaps=[] trace_sha256=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8 records=732`, exit 0.
   Both runs stdout `ok=1 records=732 body_records=730 final_tick=2674
   final_screen=load sha256=8b579471…`; determinism confirms identical
   trace/summary and identical `GameData.sav`, `SystemData.sav`,
   `GameUserSettings.ini` across runs.
5. Independent GVAS/INI parse on run1 `save_state/`: both `.sav` files parsed
   to exact end offsets with recovered header/class/property schema and values;
   `SystemData.sav` sha equals `bcs_system_culture.sav`; INI section/keys
   parse clean with CRLF; legacy DGRS files absent.
6. Scoring/result check: `scoring_p86` PASS state `post_p86` with observed
   `session_trace_hash=f142f4eacaa64e57`, `session_entries=559`,
   `result_status_rows=4`, `result_bound=37`, `victory_coin
   base=0 coins=0 resolved=true unresolved=`, `add_coin amount=0 coin=0->0`,
   coin score `(delta 0, value 0, tick 2590)`, xp `0/0`, level `0/1`, result
   choice dialog keys verified.
7. Docs consistency: `docs_consistency` PASS, 23,308 B, missing=[], stale=[].
   Committed trace check PASS: committed 99,102 B sha `8b579471…` matches
   reproduced run1.
8. Python unit tests: `python -m unittest discover -s repo\tests\parity -p "test_p20_agent9*.py" -v`
   → `Ran 40 tests ... OK` (also checked against the checker on pre-p86
   a35c7023 earlier in session, which failed only `scoring_p86` and
   `docs_consistency` with gaps `pre_p86_scoring_result_rows`,
   `docs_parity_playthrough_stale`, confirming gap detection).
9. Evidence refreshed on clean tree (commit `2845f081`, `source_state.dirty=[]`):
   `analysis/parity/p20_agent9_host_integration.json` 32,581 B sha256
   `8cbf74523696348d3a17709b564b2804191814a8fc6a906e25107b4107a08d15`,
   `pass=true`, 13 checks, `gaps=[]`; then checked with
   `python bin\fleet-board.py validate p20 --agent 9 --helper`.

## Handoff / Next steps

1. Owner a44 / integrator: merge `agent-9/help-p20` (or cherry-pick
   `b840e0a5..HEAD`) to bring the enhanced schema-2 checker (13 checks) and
   40-test suite; the current `48388701` tree already passes all 13 checks and
   all 185 ctest tests.
2. Because the enhanced checker now reports 13 checks (adds `scoring_p86`,
   `docs_consistency`, `committed_trace`), update the owner doc sentence
   "all 10 checks PASS" in `docs/parity_playthrough.md` line ~252 to 13 checks
   when integrating this helper branch (agent-9 did not edit owner docs).
3. Remaining honest p20 gaps are unchanged and owner-documented: EventScript
   VM not linked, audio cue projection only (no mixer/WAV decode), video logo
   timeline only, scripted post-title stages with no post-title input records,
   growth xp 0/level 1 inputs, no screenshots/console parity. Re-run this
   checker on any later owner head and pitch the expected pins if scoring
   changes again.

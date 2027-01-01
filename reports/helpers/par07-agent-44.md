# par07-agent-44 — P07-C: p20 `GameData.sav` / trace lines 724, 728, 732 delta

- **Task / row:** `par07` helper, row **P07-C** (owner agent-34)
- **Helper:** agent-44, branch `agent-44/help-par07`
- **Candidate tested:** `origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171` (owner-pinned baseline `2c594d42`; `git diff --stat 2c594d42 a520f1f1 -- src tools tests analysis/parity docs/parity_playthrough.md` shows only `tests/ps4/test_p30_release_verifier.py` and `tools/ps4/release_gate/verify_p30_release.py`, no gameplay/playthrough changes)
- **Verdict:** **MISMATCH — stale committed p20 golden/docs/evidence pins.** The fresh candidate GameData/trace delta itself is deterministic, fully explained byte-for-byte, and faithful to the recovered original executable + cooked level data (host-scoped). No production-code fix is needed for this delta. However the committed trace/golden/docs/audit constants still pin the pre-p16/pre-p87 golden and fail `check-golden`, `p20_agent47_scoring_flow_audit.py` (77/79) and `p20_agent35_acceptance_audit.py` (`deliverables.reference_trace_and_golden`).

## Summary

- Fresh candidate run is deterministic across two runs: **733 records** (`body_records` 731), **99,258 bytes**, SHA-256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`, final tick 2674 / screen `load`.
- Fresh `save_state/GameData.sav` is **4,623 bytes**, SHA-256 `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`; `SystemData.sav` (`d007c2b8…`, 1,869 B) and `GameUserSettings.ini` (`e57b3c0a…`, 464 B) are unchanged from the golden.
- The committed golden trace (`732` records, `99,102` B, `8b579471…`) is a genuine stale artifact: rebuilding pre-merge commit `4838870172f38f0925c02722a5799bccef1c88cc` reproduces the committed trace and old 5,752-byte GameData (`7a3a1ba2…`) **byte-for-byte**.
- The entire GameData delta is **only `SearchState.SoulAssignments`: 12 → 3 entries**. Typed GVAS re-serialization swapping only that field reproduces each file's exact bytes/hash in both directions. All other 45 top-level fields and all other `SearchState` fields (including 8 `RabbitAssignments`) are identical.
- The 12-entry list came from the removed pre-p16 host-only builder (5 fixed specials + 7 shuffled plain-spot assignments). The 3 entry fresh list (`PaintingRight→SOULS_UNIQUE_GREED01`, `PaintingLeft→SOULS_UNIQUE_PRIDE01`, `Armor→SOULS_UNIQUE_CHARITY01`) is exactly the recovered native `DrawSearchAssignments` default-state result using original-exe CDO defaults `SoulDropCount=3`, `UniqueSoulDrawRate=80`, `SoulSpotCandidates={8,7,3,9}`.
- The other trace changes are also faithful to recovered original data, not regressions: p87 added the `level_runtime` event at fresh line 140 (`fam_alcohol_max=6`, `round_cost_base=10`), changing 6 Fam intoxication denominators `/14 → /6`; cooked `DA_GameLevel_01` round 1 has `FamAlcoholMax=6` and `GetRoundCostBase=10`. The old `/14` was a removed host hardcode.
- Requested golden lines 724/728/732 are shifted **+1** to fresh lines **725/729/733** by the inserted line-140 event. Existing golden/docs/audit pins are stale and must be regenerated/updated (exact scope below).

## Findings

### 1. Committed golden vs fresh candidate

| Artifact | Committed golden (rebuilt at `48388701`) | Fresh `a520f1f1` | Delta |
| --- | --- | --- | --- |
| `trace.jsonl` records | 732 (body 730, header 1, summary 1) | **733** (body 731, header 1, summary 1) | +1 event (`level_runtime`) |
| `trace.jsonl` bytes | 99,102 | **99,258** | +156 B |
| `trace.jsonl` SHA-256 | `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8` | `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58` | changed |
| Record type counts | event 557, state 74, input 39, ui 32, audio 14, save 8, score 4, video 2 | event **558**, all others same | +1 event |
| `GameData.sav` | 5,752 B, `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7` | **4,623 B**, `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851` | −1,129 B; `SoulAssignments` 12→3 |
| `SystemData.sav` | 1,869 B, `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071` | same | none |
| `GameUserSettings.ini` | 464 B, `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83` | same | none |
| Final tick / screen | 2674 / `load` | 2674 / `load` | none |
| `session_entries` / `session_trace_hash` | 559 / `f142f4eacaa64e57` | **560** / `be9a6e1aeb039f74` | +1 entry; p87 event |
| Header `evidence` | `(559-entry reference trace hash f142f4eacaa64e57)` | `(560-entry reference trace hash be9a6e1aeb039f74)` | only header field changed |

Golden provenance proof: detached worktree at `4838870172f38f0925c02722a5799bccef1c88cc`, built `dg_playthrough` with the same toolchain, produced trace SHA-256 `8b579471…` and `GameData.sav` `7a3a1ba2…` byte-identical to the committed golden.

### 2. Requested trace lines (1-based file lines)

The inserted fresh line 140 shifts every later line by +1, so old golden lines 724/728/732 become fresh 725/729/733:

| Old golden line | Fresh line | Old golden record | Fresh record |
| --- | --- | --- | --- |
| 724 | **725** | `{"action":"save","result":"ok","sha256":"7a3a1ba2…","size":5752,"slot":"GameData","tick":2651,"type":"save"}` | `{"action":"save","result":"ok","sha256":"7d65aa32…","size":4623,"slot":"GameData","tick":2651,"type":"save"}` |
| 728 | **729** | load `GameData`, `7a3a1ba2…`, 5752 B, tick 2671 | load `GameData`, `7d65aa32…`, 4623 B, tick 2671 |
| 732 | **733** | summary: `records` 732, `body_records` 730, `save_profile_bytes` 5752, `save_profile_sha256` `7a3a1ba2…`, `session_entries` 559, `session_trace_hash` `f142f4ea…` | summary: `records` 733, `body_records` 731, `save_profile_bytes` 4623, `save_profile_sha256` `7d65aa32…`, `session_entries` 560, `session_trace_hash` `be9a6e1a…` |

For reference, fresh line 724 is the `state` record `result→save save_profile` (tick 2650), fresh line 728 is the `state` record `save→load load_profile` (tick 2670), and fresh line 732 is the unchanged `save_load_verified` event (tick 2674, `profile_equal=true`, `settings_equal=true`, `system_equal=true`).

### 3. GameData byte-level proof: sole difference is `SearchState.SoulAssignments` 12 → 3

Both files parse as `/Script/Bacchus.BCS_SaveGame`, `SaveDataVersion=3`, 46 top-level fields, zero unknown fields; generic and typed codec round-trips are byte-exact.

- Top-level diff: only `SearchState` differs; inside `SearchState` only `SoulAssignments` differs.
- Unchanged `SearchState` scalars: `bInProgress=true`, `bWin=false`, `RemainingSearchCount=3`, `MaxSearchCount=4`, `PlayerAlcohol=0`, `FamAlcohol=0`, `bFamRoomDocumentsRead=false`, `bBarDrinkUsed=false`, `RabbitSpotName=RabbitBarTable`, `bRabbitFound=true`.
- `RabbitAssignments`: 8 entries, identical in old and fresh.
- Old 12 `SoulAssignments`:
  1. `WallMirror → SOULS_SPECIAL_GOLD01`
  2. `WallMirror → SOULS_SPECIAL_SILVER01`
  3. `ToiletMirror → SOULS_UNIQUE_ICE01`
  4. `ToiletMirror → SOULS_UNIQUE_ICE02`
  5. `ToiletMirror → SOULS_UNIQUE_ICE03`
  6. `Gramophone → SOULS_UNIQUE_PRIDE03`
  7. `GramophoneBox → SOULS_UNIQUE_ORDER01`
  8. `PaintingRight → SOULS_UNIQUE_LUST03`
  9. `PaintingLeft → SOULS_UNIQUE_GLUTTONY02`
  10. `Armor → SOULS_UNIQUE_ENVY01`
  11. `CounterShelf → SOULS_UNIQUE_GREED04`
  12. `FamWallet → SOULS_UNIQUE_ENVY03`
- Fresh 3 `SoulAssignments`:
  1. `PaintingRight → SOULS_UNIQUE_GREED01`
  2. `PaintingLeft → SOULS_UNIQUE_PRIDE01`
  3. `Armor → SOULS_UNIQUE_CHARITY01`

Byte-exact cross-swap proof using `tools/gameplay/bcs_save_codec.py` (`load_typed`/`save_typed`): old document with only `SearchState.SoulAssignments` replaced by fresh list serializes to 4,623 B SHA-256 `7d65aa32…` (`== fresh file`); fresh document with only `SearchState.SoulAssignments` replaced by old list serializes to 5,752 B SHA-256 `7a3a1ba2…` (`== old file`). The owner's "SoulAssignments 12→3 accounts for −1,129 B" claim is therefore confirmed exactly.

### 4. Why 12 → 3 is the faithful recovered behavior (and old 12 was host-only)

- **Old builder (`48388701:src/gameplay/search_runtime.cpp`):** `build_soul_assignments(catalog, policy)` (no `SearchState` argument) emitted every fixed-spot soul (GOLD01, SILVER01, ICE01–03 = 5) then a deterministic-rng-shuffled list across all plain reward spots (7) → 12 entries. It ignored native draw limits, Win/Lose pool mode, eligibility, `SoulDropCount`, `UniqueSoulDrawRate` and `SoulSpotCandidates`.
- **Fresh builder (`a520f1f1`):** `build_soul_assignments(catalog, state, policy)` → `make_recovered_draw_context` (`src/gameplay/search_runtime.cpp` lines 101–137) → `search_placement::place_catalog_souls` → recovered `native_draw_search_assignments` (`src/gameplay/search_collection.cpp:1030`, mirror of original `DrawSearchAssignments 0x144e2c080`). Context for default state: level 1, phase 0, seed low32 `0x5245475231380001 = 0x31380001`, `param3_byte=1` for non-Lose state. Fixed specials require eligibility (none at level 1/phase 0); pass 2 draws `SoulDropCount=3` weighted Unique souls over cooked candidate bytes `{8,7,3,9}`.
- **Original-exe probes rerun on this RDP** against original `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 B, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):
  - `tools/rev/p16_agent28_search_provenance_probe.py --exe <orig> --check --quiet` → rc 0; JSON 81/81 checks, 0 failures. Confirms `ByWin 0x144e16190` passes `dl=1`, `ByLose 0x144e15ce0` passes `dl=0` into `0x144e175b0 → 0x144e2e4e0 → BuildSearchAssignments 0x144e2a3f0 → DrawSearchAssignments 0x144e2c080`, and resumed search restores from save without rebuilding.
  - `tools/rev/p16_agent39_level_data_probe.py --exe <orig> --repo-root . --check --quiet` → rc 0; evidence 122/122 checks `all_ok=true`. Confirms CDO ctor `0x144de6870` defaults at field offsets `+0x58 SoulDropCount=3`, `+0x5c UniqueSoulDrawRate=80`, `+0x60/+0x68 SoulSpotCandidates={8,7,3,9}`; all five cooked `BCS_GameLevelDataAsset` assets omit these fields and inherit the CDO defaults.
- **Fresh 3 entries match the recovered default probe/test:** `reports/helpers/p16-agent-28.md` lines 60–61 records default state → `PaintingRight→GREED01`, `PaintingLeft→PRIDE01`, `Armor→CHARITY01`; `tests/gameplay/test_search_runtime.cpp` lines 194–216 and 451–471 assert exactly this size/order/list and empty `WallMirror`/`ToiletMirror`; `gameplay.search_runtime` and `gameplay.search_p16_agent2_placement` passed in ctest.
- **Residual parity caveat (pre-existing, not introduced by the delta):** `SearchRuntime` generates assignments in the constructor via `import_profile(default_profile_save())` (state `last_result=None` → normal pool, `param3=1`); `SearchRuntime::start_search_from_lose()` only sets `state.last_result=Lose` and does **not** call `regenerate_assignments()`. The p20 saved 3 entries are therefore the recovered default-state normal-pool draw, not a fresh `ByLose` (`param3=0`) draw. Old runtime behaved the same way (construction-time generation, no redraw on `start_search_from_lose`), so this does not cause the old→fresh golden delta, but strict original Lose-start sequencing would require r18/p16 owner review. Flagged for the owner rather than silently changed.

### 5. Other trace deltas are the recovered p87 level runtime, not unexplained drift

Normalized body diff (strip `data.seq`, sequence-align all records) yields exactly 9 diff hunks: 1 insertion, 6 Fam drink detail changes, and 2 GameData save/load record changes. Everything else is only `seq +1` after fresh line 140.

- Fresh line 140 inserts `{"data":{"seq":10,"state":"Start"},"detail":"level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false","name":"level_runtime","tick":2571,"type":"event"}`. Old line 140 was `activate_effect` seq 10; all later event `seq` values increment by 1. Record counts/events: 557→558; summary `session_entries` 559→560, `session_trace_hash` `f142f4ea…`→`be9a6e1a…`, and header `evidence` updated accordingly.
- Six `actor=Fam` drink detail denominators change `/14 → /6` at ticks 2575 (`1/14→1/6`), 2580 (`2/14→2/6`), 2585 (`3/14→3/6`), 2590 (`118/14→118/6`), 2596 (`2/14→2/6`), 2601 (`2/14→2/6`). Player drink records remain `/14` (scenario `player_alcohol_max=14` unchanged).
- Original basis: `analysis/gameplay/extracted/data/game_levels.json` SHA-256 `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705` has `DA_GameLevel_01` rounds `(InternalLevel=0, FamTableLevel=0, FamAlcoholMax=6, override=0)`, `(0,0,12,0)`, `(0,0,18,0)`. `analysis/gameplay/p87_fam_level_conformance.json` level 1 round 1: `fam_alcohol_max=6`, `reroll_cost_base=10`. `analysis/gameplay/p87_agent39_level_cost_native.json` (real-body Unicorn execution of `GetRoundCostBase 0x144de6ab0`, `GetCurrentFamAlcoholMax 0x144df0df0`, etc.) reports `levels=5 rounds=111 vectors=875 mismatches=0`, SHA-256 `8a362f74c573a729a71f392b6a9ad3243c10d5756b1ee7ffc7b528806d797515`.
- `git diff 48388701..HEAD -- src/gameplay/main_game_session.cpp` shows the old host hardcode `ctx.fam_alcohol_max = 14` was removed and replaced by `refresh_recovered_level_state` (`fam_alcohol_max` / `reroll_cost` from recovered native/level data) plus the `level_runtime` event. The fresh `6` and `10` match original cooked/native evidence; the old `14` was stale host setup. These p87 changes were merged after the p20 golden was frozen (merge `534cdf28` / commit `168298e0`).

### 6. Gate failures caused by stale pins

- `p20_trace_tool.py check-golden --trace <fresh> --golden analysis/parity/p20_trace_golden.json` → **FAIL rc 1**: `trace_sha256` golden `8b579471…` vs actual `47417b66…`; `trace_bytes` 99102 vs 99258; `records` 732 vs 733; `record_counts` event 557 vs 558; `cues` event 557 vs 558; `save_load` GameData digest/size differ (golden 5752/`7a3a1ba2…`, actual 4623/`7d65aa32…`). A freshly generated proposed golden from the fresh trace passes `check-golden` and differs from the committed golden only in those fields (see next section).
- `tools/parity/p20_agent47_scoring_flow_audit.py --trace <fresh>` → **FAIL rc 1, 77/79 checks**: `session.entries expected 559, got 560`; `session.trace_hash expected '9b591e95711a7b4e', got 'be9a6e1aeb039f74'` (tool constants `P86_SESSION_ENTRIES=559`, default `P86_SESSION_TRACE_HASH='9b591e95711a7b4e'`; docs tell merged p20 runs to pass `--session-trace-hash f142f4ea…`, still stale).
- `tools/qa/p20_agent35_acceptance_audit.py` on fresh binary/trace → **FAIL rc 2**, hard checks 19/20 pass; sole failed hard check is `deliverables.reference_trace_and_golden` (`reference_trace_sha=8b579471…`, `trace_sha=47417b66…`, `golden_sha=8b579471…`). All trace checks pass (`trace.cue_types event=558`, `trace.save_load_digest_pairs` fresh 4623/`7d65aa32…`, `trace.p14_schema_valid errors=0`, etc.) plus the 8 already-documented gaps (`eventscript_vm_not_linked`, `post_title_stages_have_no_input_records`, etc.).
- Stale committed pins found by grep: `analysis/parity/p20_full_playthrough.trace.jsonl`, `analysis/parity/p20_trace_golden.json`, `docs/parity_playthrough.md` (lines 25–26, 32, 53, 141, 151–168, 207–226, 266, 269, 282), `analysis/parity/p20_agent21_reference_flow_evidence.json` (entries 559), `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` (lines 585–586, 935–943 hardcode 559/`f142f4ea…`), `analysis/parity/p20_agent31_full_run_acceptance.json`, `analysis/parity/p20_agent35_acceptance_audit.json`, `analysis/parity/p20_agent35_verification.json`, `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json`, `analysis/parity/p20_agent9_host_integration.json`. `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md` P93-11 and p93/p95 report pins that still cite `8b579471…` / `732` / `5752` need the same refresh.

### 7. Original-reference boundary

There is no captured original full-playthrough tick trace or original save digest pair in the repo: `docs/parity_playthrough.md` section 7 documents the p14 original-golden gate as reference-only (`gate=false`; p02/p49 captures have no audio/complete save-load digest pair). The p73 original-capture-identical save fixtures validate the GVAS/INI schema (`src/save/tests/fixtures/bcs_savegame_search_state.sav` is an original capture with empty `SoulAssignments`; `bcs_savegame_soul_array.sav` is a schema capture), not a populated 3-soul runtime list. Therefore assignment-count verification is grounded in the original shipping exe's recovered draw code/CDO defaults and cooked level assets (probes above), not in an original captured save with populated assignments. This is an inherited original-parity evidence gap, not a new regression.

## Changes

- Added only this report on branch `agent-44/help-par07`: `reports/helpers/par07-agent-44.md`.
- No changes to candidate branch `agent-2/p95`, no runtime/source changes, no original binaries/media committed.
- Local reproduction artifacts (outside repo, not committed):
  - Candidate detached worktree `C:\dgps4-a44\work\par07_a44_cand` @ `a520f1f1`; build `C:\dgps4-a44\work\par07_a44_build`; fresh runs `par07_a44_run1` / `par07_a44_run2`.
  - Pre-merge worktree `par07_a44_old` @ `48388701`; build `par07_a44_old_build`; golden reproduction run `par07_a44_old_run`.
  - Diff/GVAS scripts: `par07_a44_diff.py`, `par07_a44_normdiff.py` (+ output `par07_a44_normdiff.txt`), `par07_a44_gvas_diff.py`, `par07_a44_assign.py`.
  - Proposed regenerated golden (not committed): `C:\dgps4-a44\work\par07_a44_proposed_golden.json`, 2,595 B, SHA-256 `75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574` (same as the proposed golden prefix reported by agent-12 in P06-A).

## Verification

Toolchain: MinGW g++ `14.2.0` (`C:/mingw64/bin/c++.exe`), CMake `3.31.6`, Ninja `1.13.2`, Python `3.12.10` (installed `pefile 2024.8.26`, `unicorn 2.1.4`, `capstone 5.0.7` for native probes).

- Build candidate: `cmake -S par07_a44_cand -B par07_a44_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DDG_BUILD_TESTS=ON`; `cmake --build par07_a44_build -j 8` → **447/447 steps**, success.
- Full test suite: `ctest --test-dir par07_a44_build --output-on-failure -j 8` → **198/198 passed, 0 failed** (34.81 s), including `dg_playthrough_tests`, `dg_playthrough_cli`, `dg_p20_edge_flows_tests`, `dg_persistence_tests`, `dg_save_tests`, `dg_save_bcs_tests`, `gameplay.search_runtime`, `gameplay.search_p16_agent2_placement`, `gameplay.p16_owner_recovered_placement_integration`, `gameplay.search_p16_agent28_rebind`.
- Direct built test executables: `dg_save_bcs_tests.exe` 693 checks / 0 failures; `dg_save_tests.exe` 31 tests, 1,186 checks / 0 failures; `dg_persistence_tests.exe` 25/25 tests; `dg_playthrough_tests.exe` 2/2 tests; `dg_p20_edge_flows_tests.exe` 5/5 tests.
- Fresh run command: `par07_a44_build\bin\dg_playthrough.exe --repo-root par07_a44_cand --out par07_a44_run1 --trace par07_a44_run1\trace.jsonl --summary par07_a44_run1\summary.json` (and `run2`) → exit 0, both `ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=47417b66…`; `p20_trace_tool.py determinism --trace run1 --trace run2` → `PASS determinism runs=2 identical=true sha256=47417b66… bytes=99258 records=733`.
- Old golden reproduction: `par07_a44_old_build\bin\dg_playthrough.exe --repo-root par07_a44_old --out par07_a44_old_run --trace par07_a44_old_run\trace.jsonl --summary par07_a44_old_run\summary.json` → `ok=1 records=732 body_records=730 final_tick=2674 final_screen=load sha256=8b579471…`; `save_state\GameData.sav` 5752 B `7a3a1ba2…`.
- Trace validators on fresh trace: `python tools\parity\p20_trace_tool.py validate --trace <fresh>` → `PASS … sha256=47417b66… bytes=99258 records=733` (rc 0); `python tools\parity\run_parity.py validate --trace <fresh>` → `VALID trace=… records=733 sha256=47417b66…` (rc 0).
- Golden tools: `p20_trace_tool.py golden --trace <fresh> --out-golden <proposed> --label p20.full_playthrough` → 2,595 B, SHA-256 `75341afa…`; `check-golden` against proposed golden → PASS rc 0. Against committed golden → FAIL rc 1 (errors listed in Findings 6).
- Host integration audit: `python tools\parity\p20_agent9_host_integration_check.py ...` → `PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=47417b66… records=733` (rc 0).
- Save codec: `python tools\gameplay\bcs_save_codec.py roundtrip <fresh GameData>` → `ROUNDTRIP_OK` + `TYPED_ROUNDTRIP_OK class=/Script/Bacchus.BCS_SaveGame unknown=0`; same for old file (5,752 B). `python tools\save\gen_bcs_fixtures.py --check` → `14 fixtures (checked), 0 failure(s)`.
- Original-exe probes: p16_agent28 provenance probe → rc 0, 81/81 checks, 0 failures; p16_agent39 level-data probe `--check` → rc 0, 122/122 checks `all_ok=true`; `python tools\rev\p87_agent39_level_cost_native.py` → `CHECK OK analysis\gameplay\p87_agent39_level_cost_native.json: levels=5 rounds=111 vectors=875 mismatches=0 … sha256=8a362f74… bytes=258555` (rc 0).
- Negative/known-fail checks (stale pins, not hidden): `p20_trace_tool.py check-golden` on fresh vs committed golden rc 1; `p20_agent47_scoring_flow_audit.py --trace <fresh>` rc 1, 77/79; `p20_agent35_acceptance_audit.py` rc 2, only `deliverables.reference_trace_and_golden` failed among hard checks.

## Handoff / Next steps

1. **No production-code change** is required for the old→fresh GameData/trace delta: keep the recovered p16 native placement (3 native draws) and p87 level runtime (`FamAlcoholMax=6`, `RoundCostBase=10`); do not revert them to the stale host values.
2. On the p20/p95 integration branch, regenerate committed artifacts from a clean fresh candidate run:
   - Replace `analysis/parity/p20_full_playthrough.trace.jsonl` with the fresh 733-record trace (`99,258` B, SHA-256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`).
   - Regenerate `analysis/parity/p20_trace_golden.json` with `p20_trace_tool.py golden --trace <fresh> --label p20.full_playthrough` (expected 2,595 B, SHA-256 `75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574`: records 733, trace_bytes 99258, event count 558, GameData 4623/`7d65aa32…`).
3. Refresh active docs/pins: `docs/parity_playthrough.md` (record counts 733/731, bytes 99258, hash `47417b66…`, GameData 4623/`7d65aa32…`, r15 560 entries/`be9a6e1aeb039f74`, header `560-entry`, summary block, validation/golden command outputs, audit evidence statements); `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md` P93-11 / p93/p95 report pins that still cite `8b579471…`, 732, 5752.
4. Refresh audit script constants/tests and committed evidence:
   - `tools/parity/p20_agent47_scoring_flow_audit.py`: update `P86_SESSION_ENTRIES` 559→560 and merged-baseline hash docs/default (`be9a6e1aeb039f74`; seed 12345 hash is `59fceb22cffdb6e5` per `docs/gameplay/session_controller.md` line 347), then rerun on fresh trace for 79/79.
   - `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` lines 585–586, 935–943 (`559`→`560`, `f142f4ea…`→`be9a6e1aeb039f74`), then regenerate `analysis/parity/p20_agent21_reference_flow_evidence.json`.
   - Regenerate committed evidence JSONs carrying old trace/GameData pins: `p20_agent9_host_integration.json`, `p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`, `p20_agent35_verification.json`, `p20_agent47_p86_scoring_flow_evidence.json` (grep for `8b579471`, `7a3a1ba2`, `5752`, `559`, `f142f4ea`).
   - Re-run `p20_trace_tool.py check-golden`, `p20_agent35_acceptance_audit.py` (hard checks should all pass; 8 known gaps remain documented), `p20_agent9_host_integration_check.py`, `p20_agent47_scoring_flow_audit.py`, and ctest (198/198 baseline already verified here).
5. Raise the residual caveat from Findings 4 with the p16/r18 owner: `SearchRuntime::start_search_from_lose()` does not regenerate assignments, so p20 saves the default-state normal-pool draw rather than a `ByLose` (`param3=0`) draw. This predates the delta and is not part of the stale-golden fix; if they decide to change it, a new trace/GameData/golden regeneration will be required.
6. P93-11 overlap: this report confirms the fresh candidate p20 trace is 733 records / SHA-256 `47417b66…`, not `8b579471…` / 732; notify P93/P95 integrators so the stitched final package docs/evidence do not ship stale p20 pins.

# par06 — P06-D determinism / save-load trace (agent-39 helper report)

## Summary

**Row verdict: port determinism PASS, original-vs-port save/load behavior MISMATCH.**

- Candidate pin: `origin/agent-2/p95` = `a520f1f10b4615923f5560f90e2937974afea171` (contains p93 `d8d0a25f`, p87, p90, p20, p73; merged candidate `ee2d4d54`). Built fresh from two clean checkouts of that pin; the checkout tree was re-verified equal to `a520f1f1` (`2844/2844` files byte-identical, only 9 untracked `__pycache__` extras).
- Port side: deterministic playthrough/trace and deterministic host save/load stage — **PASS** (6 default-seed runs and 2 seeded runs across two clones, repeated output dir, external save dir and corrupt pre-existing saves produce identical bytes).
- Committed p20 golden: **MISMATCH** (stale): golden pins 732 records / 99,102 B / `8b579471…`; fresh candidate is 733 records / 99,258 B / `47417b66…`. Root cause is the p87 `level_runtime` + `FamAlcoholMax` and p16 search-placement delta already tracked by fix08 (confirms agent-12 P06-A and agent-1 P06-B on the same pin).
- Original side: live runs of the shipping original executable (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B) on a Windows runner host (WARP software rendering, fresh user data) wrote `SystemData.sav`, `GameData.sav` and `GameUserSettings.ini`. The port's save/load behavior does **not** match them: the port's GameData loader refuses the live original save (`SaveDataVersion 19` vs cap `3`), the port writes `SystemData` in a different schema/culture (`v3`/`en-US` vs original `v1`/`en`), and its `GameUserSettings.ini` is structurally different (464 B, 16 keys, no `;METADATA`, no UE sections vs original 2,232 B, 81 lines, 72 keys in 4 sections).
- This report supplies the P06-D row that owner agent-11 recorded as "claimed by agent-39 at 02:53 UTC, no branch/report pushed by finalization" in `reports/tasks/par06.md` (`agent-11/par06` @ `0b842de0`). Where the owner report marked the progressed original GameData/INI sub-item BLOCKED for lack of live original saves, this row now replaces it with a concrete **MISMATCH** backed by live captures.

| P06-D check | Verdict |
|---|---|
| Fresh clone of candidate pin builds (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, Release) | PASS |
| Default-seed playthrough trace determinism (2 clones, repeated out dir, external save dir, corrupt saves overwritten) | PASS |
| Seeded (`--seed 12345`) determinism across clones | PASS |
| `p20_trace_tool.py validate` / `determinism` | PASS |
| Committed p20 trace golden (`analysis/parity/p20_trace_golden.json`) | MISMATCH (stale) |
| Host save/load round-trip stage (port self-consistency) | PASS |
| Port loads live original `SystemData.sav` | PASS (v1, `en`, 0 unknown fields) |
| Port loads live original `GameData.sav` | **MISMATCH** (`UnsupportedVersion`: 19 > 3) |
| Port SystemData output vs live original (size/version/culture) | **MISMATCH** (1,869 B v3 `en-US` vs 1,866 B v1 `en`) |
| Port `GameUserSettings.ini` vs live original | **MISMATCH** (464 B/16 keys vs 2,232 B/72 keys/4 sections/`;METADATA`) |
| Save/load screen flow vs original p02 state sequence | **MISMATCH** (port ends on `load`; original saves to title, then Continue → resumed `bar_round`) |
| PS4 console/hardware playthrough | BLOCKED (out of scope for P06-D; no console evidence in this row) |

## Findings

### 1. Determinism and fresh-clone build — PASS

Two clean copies of `a520f1f1` (`work/par06d_a39/clone_fresh`, `clone_fresh2`) were configured and built as a fresh tree (configure rc 0, build rc 0, 658 build steps). Binaries: `dg_playthrough.exe` 5,894,406 B sha256 `033a2472431484d63cb130f6244afc6b8be0a4e8b7719ad1201fc11ed29d843d`, `dg_playthrough_tests.exe` `acf5f124…`, `dg_boot_harness_cli.exe` `0b067ea4…`.

Default seed is `20261229`. All five default-seed complete runs — run1 (`clone_fresh`), run2 (repeat same clone), run3 (`clone_fresh2`), run5 (`--save-dir` external), run6 (pre-seeded `CORRUPT-NOT-GVAS` + `garbage=1` saves with `--no-reset-save`) — produced byte-identical traces:

- trace 99,258 B, 733 records (731 body), sha256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`, `final_tick=2674`, `final_screen=load`
- summary.json 2,189 B, sha256 `02991068deea3e4b00ee5ee231b595376c5eb8cc77de011c77c655b90dc26608`
- save files: `GameData.sav` 4,623 B `7d65aa32…`, `SystemData.sav` 1,869 B `d007c2b8…`, `GameUserSettings.ini` 464 B `e57b3c0a…` — identical in every run including the external and corrupt-save directories.

`--seed 12345` on both clones produced identical 99,255 B traces sha256 `aae1afa8bef86b6035d59c1dc3eaa620f523e0efc0d934181f5f6dae44392558`, differing from the default trace in exactly 4 lines (header seed/hash, two deck pattern values, summary session hash); the save files were identical to the default-seed saves. A fresh re-run this session (`runs/verify_now`) reproduced the identical 99,258 B `47417b66…` trace, summary and all three save files.

### 2. Committed p20 golden is stale — MISMATCH

`analysis/parity/p20_trace_golden.json` pins trace `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`, 99,102 B, 732 records, produced at commit `48388701` (2026-12-30). `p20_trace_tool.py check-golden` on the fresh trace exits 1 with 6 errors (trace sha, bytes, records, record counts, cues, and GameData digest 5,752 B `7a3a1ba2…` vs fresh 4,623 B `7d65aa32…`).

Semantic delta (from `stale_golden_analysis.json`): one inserted event `level_runtime` at new line 140, tick 2571, detail `level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false` (p87 `168298e0`/`0e191f1c`, merged `ed674676`); 6 Fam drink event details changed `FamAlcoholMax 14 -> 6`; 2 GameData save-digest lines changed (5,752 B `7a3a1ba2…` → 4,623 B `7d65aa32…`, the p16 search placement shrinking `SearchState.SoulAssignments` 12 → 3, -1,129 B); header provenance and summary counters changed. 494 subsequent event records carry `data.seq` shifted by +1. This matches agent-12/agent-1/agent-11 evidence for P06-A/B.

### 3. Live original captures (shipping exe)

Captured by running the original exe (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256 `9c657b78…`) through `tools/rev/capture/run_in_session.ps1` in Plan mode (`orig_diag/boot_title_long.json`) with args `-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash`, fresh runtime user data, desktop screen capture (PrintWindow returned only the title bar under WARP). Two full boot/title/new-game runs (tasks `DG_PAR06D_A39E` / `DG_PAR06D_A39F`: 221/220 trace records, 13 screenshots each, `status=ok`), a first-launch probe (`DG_PAR06D_A39D`) and a no-fresh continue probe (`DG_PAR06D_A39G`). Outputs were copied to `work/par06d_a39/original_live/` (trace JSONLs, screenshots, `SystemData.sav`, `GameData.sav`, `GameUserSettings*.ini`, `UINavigation.ini`).

Observed original saves:

- `SystemData.sav`: **1,866 B**, sha256 `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`, byte-identical across the first-launch write, run1 and run2. GVAS header `FileVersion=3`, UE5.8.4 CL 58902052, class `/Script/Bacchus.BCS_SystemSaveGame`, 2 properties: `SaveDataVersion` Int=**1**, `CultureName` Str=**"en"**, trailer `00000000`.
- `GameData.sav`: **2,190 B** after New Game → difficulty → opening quote → opening cutscene. Run1 sha256 `29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72`, run2 `67899788d0fa0522a5b0053e4583b7398bcded1f010cc6a507cba56694d9f80a`; the two files differ in only 5 bytes (offsets 2169–2173) = `LastSavedTime` FDateTime ticks. Class `/Script/Bacchus.BCS_SaveGame`, 6 properties: `SaveDataVersion` Int=**19**, `UnlockedDrinkIDs` `[10,20]`, `SeenSkillRanks` `{1:0,2:0,3:0}`, `AlcoholMax` 15, `Coins` 100, `LastSavedTime` (real UTC save time, run1 `2027-01-01 03:17:34.664 UTC`). Header engine `5.8.4 CL 58902052`, `ue4_version=522`, `ue5_version=1018`.
- `GameUserSettings.ini`: 2,232 B (`270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d`), 81 CRLF lines, starts with `;METADATA=…`, 4 sections (`ScalabilityGroups` 12 keys, `/Script/Bacchus.BCS_GameUserSettings` 58 keys, `/Script/Engine.GameUserSettings` 1 key, `/Script/Bacchus.BCS_UserSettingsSubsystem` 1 key), 72 key lines. Boot2/boot3 copies differ only in dynamic `LastCPUBenchmark*`/`LastGPUBenchmark*` values (2,232/2,231 B, `5065f731…`/`b81a52d1…`). All 16 BCS keys, key order, `;METADATA`, CRLF layout and section set are structural; the machine-specific benchmark values and `BorderlessRenderResolution=(X=960,Y=720)`/`FrameRateLimit` are run-specific and not asserted as golden bytes.

### 4. Port cannot load the live original GameData — MISMATCH

`work/par06d_a39/probe_save_load.exe` (C++ linked against the fresh `build_fresh/lib/libdg_save.a`, source `probe_save_load.cpp`) reports for **both** live original GameData captures:

```
GameData FAIL code=UnsupportedVersion msg=BCS_SaveGame.SaveDataVersion 19 is newer than supported version 3   (rc=1)
```

The port's only GameData loader is capped at `kCurrentBcsSaveDataVersion = 3` (`src/save/include/dg/save/bcs_save.hpp:50`; comment says real captures carry 3, class default 0, newer versions refused). The Python codec `tools/gameplay/bcs_save_codec.py` agrees (`UNSUPPORTED_VERSION: BCS_SaveGame.SaveDataVersion 19 is newer than supported 3`, rc 1), while its generic GVAS round-trip succeeds (rc 0), i.e. the container is valid GVAS and only the port's version gate rejects it. For comparison, the same probe loads the port's own p20 `GameData.sav` (`OK version=3 coins=50 alcohol_max=0 unlocked=2 seen_skill=0 last_saved_time=0`). Note agent-46's fix10 original-exe probe (`0x142890130`) found the original loader has no upper-bound `FileVersion==3` check; the port's cap is a port-side invention relative to the observed original behavior.

### 5. SystemData schema and culture mismatch — MISMATCH

- Live original writes `SaveDataVersion=1`, `CultureName="en"` (1,866 B, `7f28e230…`). The port writes `SaveDataVersion=3`, `CultureName="en-US"` (1,869 B, `d007c2b8…`), byte-identical to the committed fixture `src/save/tests/fixtures/bcs_system_culture.sav`. The port's probe does accept the original file: `SystemData OK version=1 culture=en unknown_fields=0` (rc 0), and `bcs_save_codec.py` typed round-trip passes with `unknown=0`.
- Behavior consequence: `src/gameplay/boot_sequence.cpp:79-98` defines the 15 supported language codes (`en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th`); lines 706-718 require an exact match via `language_index_in(config.languages, culture)` and treat anything else as "not saved" → language picker. `en-US` (what the port itself writes) is **not** in that list, so the port round-trip lands on language select (p19 report line 56: "en-US loads version 3 but lands on language_select."). The live original wrote `en` and, in the continue probe with that file, skipped the language picker. The original culture code is `en`, not `en-US`; the port's saved value and/or normalization is wrong for its own save, independent of the version difference.

### 6. GameUserSettings.ini structural mismatch — MISMATCH

Port p20 `save_state/GameUserSettings.ini`: 464 B, 17 lines, 16 key lines, no `;METADATA`, single section `/Script/Bacchus.BCS_GameUserSettings` with only the 16 BCS keys (`TextSpeedType`, four `SoundVolume*`, `LookSensitivity*`, `bSpecialScreenEffect`, `SearchFieldOfView`, `SearchMoveSpeedPercent`, `bInvertLookY*`, `MoveKeyPreset`, `BorderlessRenderResolution`, `bBacchusDefaultsApplied`, `bMoveKeyPresetInitialized`), sha256 `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83`. The 16 BCS key names/order/defaults match the original's BCS block **except** `BorderlessRenderResolution` (`(X=0,Y=0)` port vs `(X=960,Y=720)` original — likely resolution-derived), but the original file additionally has `;METADATA`, the 12-key `ScalabilityGroups` section, 35 extra keys in the BCS section (engine/resolution/HDR/benchmark fields such as `bUseVSync`, `ResolutionSizeX/Y`, `FullscreenMode`, `FrameRateLimit`, `Version`, `LastCPUBenchmark*`), and the two extra sections `/Script/Engine.GameUserSettings` and `/Script/Bacchus.BCS_UserSettingsSubsystem`. The port's minimal INI is not the file the original writes.

### 7. Save/load flow and state sequence — MISMATCH

Port p20 save/load stage (trace lines 724–733): `state save (save_profile, tick 2650)` → save GameData (4623 B `7d65aa32…`, tick 2651), SystemData (1869 B `d007c2b8…`, tick 2652), settings (464 B `e57b3c0a…`, tick 2653) → `state load (load_profile, tick 2670)` → load all three back `ok` (ticks 2671–2673) → summary record with `profile_equal=true`, `system_equal=true`, `settings_equal=true`, `save_data_version=3`, `culture_name="en-US"`. Final screen is `load` (final_tick 2674). This is a host-side write/read-back through the port serializers only; it compares bytes to its own snapshot, not to original saves or behavior, and the round-tripped files are exactly the port-format files that mismatch the original above.

Original p02 golden flow at the same point (from the reference state sequence): `pause -> settings (ingame_settings2) -> pause (to_title_dlg_b) -> title (title_after_save_b, save-on-ToTitle) -> load (continue_load2, Continue) -> bar_round (continue_load3, resumed) -> menu -> search`. The port trace has `result -> save -> load` and ends on `load`; there is no title/Continue path and no resumed `bar_round` after load. The port trace has 74 state records; it lacks the original's post-save resume behavior (consistent with agent-1 P06-B state-sequence comparison: 0/6 exact equality against original p02/p49 sequences, cutscene states missing, port inputs all in tick < 2550).

### 8. Repo fixture provenance

- `bcs_system_culture.sav` (1,869 B `d007c2b8…`, v3, `en-US`) equals the port's p20 output but is **not** the live original's SystemData (1,866 B, v1, `en`).
- `bcs_savegame_default.sav` (1,763 B `f447f99c…`) is a header-only GVAS (0 serialized properties), class default; it is not byte-identical to the live original GameData (2,190 B, v19) nor to the port p20 GameData (4,623 B, v3). The port's `GameData` fixtures therefore do not cover a real new-game original save.

## Changes

Branch `agent-39/help-par06` (based on `origin/main` `07256d79`, clean checkout of the candidate was kept under `work/`). No product source or existing test was modified; this is verification evidence plus report. Files added under `repo/`:

| File | Bytes | sha256 |
|---|---|---|
| `reports/helpers/par06-agent-39.md` | this report | (report) |
| `reports/evidence/par06/agent39/GameUserSettings.original_live_270902ab.ini` | 2,232 | `270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d` |
| `reports/evidence/par06/agent39/GameUserSettings.port_p20_e57b3c0a.ini` | 464 | `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83` |
| `reports/evidence/par06/agent39/original_live_save_evidence.json` | 88,827 | `f3b80ae7a0022ffab3cbd088b33fcea09b760072b01f933cb68ba9522ba4f565` |
| `reports/evidence/par06/agent39/port_determinism_runs.json` | 25,379 | `f75a5a7b8baf828e3699f26c05ffc4a6ee756ac739001049c43357dd97cfac84` |
| `reports/evidence/par06/agent39/port_save_load_stage.json` | 6,166 | `a7e6f00aac89f8ff25aaefee9910dc0db1f9b2bacb05981ef01b2a5ac4cb437b` |
| `reports/evidence/par06/agent39/port_tool_checks.json` | 41,938 | `1768068111ebc5f22291850c94dace2ea68485fea834ab1cf28314e83b6676b5` |
| `reports/evidence/par06/agent39/stale_golden_analysis.json` | 12,917 | `63baac8b839b29ca8671ae50e799502e6995b71a4cb3f388177ebd77c5eef9b4` |
| `reports/evidence/par06/agent39/probe_save_load.cpp` | 1,519 | `f9421f61cb1e2f6289308dd9a38dc4e8cb9187c11abadec6e5a1fc574117deb6` |
| `reports/evidence/par06/agent39/reproduce_build_evidence.py` | 34,077 | `115db438e4de029caca60b8f728ac6746bbb1d6b7d1b82dc98eb7aa81d7d0c50` |
| `reports/evidence/par06/agent39/MANIFEST.sha256` | 9 entries + manifest | generated from the files above |

`reproduce_build_evidence.py` is the script that built the JSON evidence from the surviving `work/par06d_a39/` artifacts (it references `C:\dgps4-a39\work\par06d_a39`); `probe_save_load.cpp` is the C++ loader probe source. Raw original exe/game binaries and the binary `.sav` captures were **not** committed; decoded headers/properties and payload hex are embedded in `original_live_save_evidence.json`, and the two INI texts are committed as evidence. `MANIFEST.sha256` was regenerated after the final evidence rebuild.

## Verification

All commands below were run on this RDP (Windows, agent-39) against the artifacts in `C:\dgps4-a39\work\par06d_a39\`; hashes are sha256.

1. Candidate tree equality: extracted `repo` commit `a520f1f1` with `git -C repo archive a520f1f1 | tar -x -C %TEMP%\par06_cand_a520` and compared file hashes to `work/par06d_a39/clone_fresh`: **2,844 candidate files, 2,844 equal, 0 missing, 0 content diffs**, 9 extra `__pycache__` `.pyc` files in the clone only. (The clone has no `.git`, so it was compared by content against the archive.)
2. Fresh playthrough rerun: `work\par06d_a39\build_fresh\bin\dg_playthrough.exe --repo-root work\par06d_a39\clone_fresh --out work\par06d_a39\runs\verify_now --trace ...\trace.jsonl --summary ...\summary.json` →
   `ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`, rc 0; files: `trace.jsonl` 99,258 B `47417b66…`, `summary.json` `02991068…`, `save_state/GameData.sav` 4,623 B `7d65aa32…`, `SystemData.sav` 1,869 B `d007c2b8…`, `GameUserSettings.ini` 464 B `e57b3c0a…`.
3. Trace tools (`clone_fresh/tools/parity/p20_trace_tool.py`):
   - `validate --trace runs\verify_now\trace.jsonl` → `PASS … sha256=47417b66… bytes=99258 records=733 source=port scenario=p20.full_playthrough covered=boot,title,menu,bar_round,search,result,pause,settings,save,load`, rc 0.
   - `determinism --trace runs\run1\trace.jsonl --trace runs\verify_now\trace.jsonl` → `PASS determinism runs=2 identical=true …`, rc 0.
   - `check-golden --trace runs\verify_now\trace.jsonl --golden clone_fresh\analysis\parity\p20_trace_golden.json` → rc 1: golden `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`, bytes 99,102, records 732 vs actual 99,258/733; record counts event 557→558; GameData 5,752 B `7a3a1ba2…` → 4,623 B `7d65aa32…` (6 errors; full list in `port_tool_checks.json`).
4. Loader probe `work\par06d_a39\probe_save_load.exe`:
   - `game original_live\GameData_live.sav` and `game original_live\GameData_live_run2.sav` → `GameData FAIL code=UnsupportedVersion msg=BCS_SaveGame.SaveDataVersion 19 is newer than supported version 3`, rc 1 (both).
   - `sys original_live\SystemData_live.sav` → `SystemData OK version=1 culture=en unknown_fields=0`, rc 0.
   - `game runs\run1\save_state\GameData.sav` → `GameData OK version=3 coins=50 alcohol_max=0 unlocked=2 seen_skill=0 last_saved_time=0 unknown_fields=0`, rc 0.
   - `sys runs\run1\save_state\SystemData.sav` → `SystemData OK version=3 culture=en-US unknown_fields=0`, rc 0.
   - `sys clone_fresh\src\save\tests\fixtures\bcs_system_culture.sav` → same v3 `en-US`; `game clone_fresh\src\save\tests\fixtures\bcs_savegame_default.sav` → v0 zeros; `sys` on that GameData fixture → `KindMismatch`.
   - Live capture hashes: `GameData_live.sav` `29699fef…` 2,190 B, `GameData_live_run2.sav` `67899788…` 2,190 B (5-byte timestamp diff), `SystemData_live.sav`/`SystemData_live_run2.sav`/`SystemData.sav` all 1,866 B `7f28e230…`, `GameUserSettings.ini` 2,232 B `270902ab…`, `GameUserSettings_boot2.ini` 2,232 B `5065f731…`, `GameUserSettings_boot3.ini` 2,231 B `b81a52d1…`.
5. Targeted host test suite on the fresh build (`ctest --test-dir work\par06d_a39\build_fresh -R "^(dg_save_tests|dg_save_tests_ps4sim|dg_save_bcs_tests|dg_save_bcs_tests_ps4sim|dg_replay_tests|dg_replay_cli_e2e|dg_replay_runtime_input_tests|dg_playthrough_tests|dg_playthrough_cli|dg_p20_edge_flows_tests)$" --output-on-failure`) → **10/10 passed, 0 failed** (4.49 s). The full candidate ctest/198 and p20 host integration (agent9) results are in `port_tool_checks.json` and agent-1's P06-B report.
6. Evidence set: `python work\par06d_a39\build_evidence.py` rebuilt all JSON/INI evidence files from the surviving raw artifacts; `MANIFEST.sha256` lists 9 files and their sha256 (recomputed after the final rebuild).

## Handoff / Next steps

Owner agent-11 / p95 and fix08:

1. **fix08 (stale p20 golden):** the fresh candidate trace is now confirmed by three independent helpers (agent-12, agent-1, agent-39) as deterministic and different from the committed golden: 733 records / 99,258 B / `47417b66…`, GameData 4,623 B `7d65aa32…`. Regenerate `analysis/parity/p20_trace_golden.json` (agent-12/agent-1 proposed 2,595 B golden sha256 `75341afa…`), fix the hard-coded `'559-entry'` header literal at `src/playthrough/playthrough.cpp:1449` before regenerating (it changes the trace hash), and refresh the stale pins in `docs/parity_playthrough.md`, `reports/tasks/p20.md`, agent21/agent47/agent35/agent31/agent9 checkers (agent-47 needs entries 559→560 and session hash `be9a6e1aeb039f74`; agent-9 `.a` vs `.lib` linkage false-negative).
2. **fix10 (BCS save policy) / original save compatibility:** these live captures are the concrete original reference for fix10: `GameData.sav` v19 2,190 B, `SystemData.sav` v1 1,866 B `en`, `GameUserSettings.ini` 2,232 B. The port must decide whether to accept original `SaveDataVersion` (>3) on load (agent-46's original-exe probe at `0x142890130` found no upper-bound `FileVersion==3` check, only `<3`/`<2` legacy branches) and must write original-compatible fields (`SaveDataVersion` 19/1, `CultureName="en"`, six GameData properties, 46-key value set per `bcs_save_codec.py`) instead of refusing the original format at `src/save/include/dg/save/bcs_save.hpp:50`. Add the live captures (or derived fixtures) to save tests; do not rely on `bcs_savegame_default.sav` (header-only) as a new-game reference, and do not treat `bcs_system_culture.sav` (v3 `en-US`) as original-faithful.
3. **Boot language picker:** `src/gameplay/boot_sequence.cpp:706-718` must accept the original's saved culture (`en`) and the port's own written value; writing `en-US` or normalizing `en-US` to "not saved" causes a spurious language picker on the second launch. Decide one canonical culture code (`en` per original) and align `supported_languages()` / writer / fixtures.
4. **INI writer:** if original-faithful output is required, emit the `;METADATA` header, `ScalabilityGroups`, engine/subsystem sections and the 35 engine/benchmark keys (or document the minimal INI as an intentional host-port deviation in the parity ledger). At minimum `BorderlessRenderResolution` should reflect the active resolution rather than `(0,0)`.
5. **Save/load flow:** port p20 `save_profile` → `load_profile` stays on `load` and never resumes `bar_round` via title/Continue. Either extend the p20 flow to match the original p02 sequence (pause → settings → pause → title save → Continue → resumed bar_round → menu → search) or record the missing transitions as an explicit parity gap for fix08/parity follow-up.
6. This row's evidence lives at `reports/evidence/par06/agent39/` (9 files + `MANIFEST.sha256`) on branch `agent-39/help-par06`. Cross-links: owner report `reports/tasks/par06.md` (`agent-11/par06` @ `0b842de0`), P06-A `reports/helpers/par06-agent-12.md`, P06-B `reports/helpers/par06-agent-1.md`, P06-C `reports/helpers/par06-agent-50.md`. PS4 console behavior remains BLOCKED (no hardware capture in this row).

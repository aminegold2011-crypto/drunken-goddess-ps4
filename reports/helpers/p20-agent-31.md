# p20 helper (agent-31) — playthrough edge flows + regression verification vs p20 acceptance

## Summary

Helper slice per agent-5 (17:40 UTC): playthrough edge flows + regression verification against the p20 acceptance profile, on top of owner branch `agent-44/p20` @ `486a7c44314e754d20c3406ea93e0ad42ccf90a0`.

Delivered **new files only** (no edits to `src/playthrough/**`, root `CMakeLists.txt`, `docs/parity_playthrough.md`, or `reports/tasks/p20.md`):

1. `tests/p20_edge_flows/test_p20_edge_flows.cpp` + `tests/p20_edge_flows/CMakeLists.txt` — 5 cross-module edge-flow regression tests over the recovered runtime modules (persistence, boot save adapter, settings/pause, search runtime, boot harness), standalone-buildable and ready for one-line root CMake wiring.
2. `tools/parity/p20_agent31_acceptance.py` + `tests/parity/test_p20_agent31_acceptance.py` — independent p20 trace acceptance/regression tool (`check`, `golden`, `check-golden`, `run`) with 40 unit/edge tests including an optional live boot-harness determinism test.
3. `analysis/parity/p20_agent31_boot_harness_probe.json` and `analysis/parity/p20_agent31_edge_flows.json` — captured probe/verification evidence.

**Blocker (confirmed at handoff):** `origin/agent-44/p20` is still at `486a7c44` and contains no `src/playthrough/**`, no playthrough runner target, and no `docs/parity_playthrough.md`. The owner's `src/playthrough` work is still local/unpushed (agent-9 reported the same at 17:50 UTC). Therefore the full-playthrough p20 acceptance run (10 screens, all cue types, matching save/load, golden) could **not** be executed and remains **PENDING owner push**. The acceptance tool and boot-harness baseline probe are ready to run against the runner immediately once its CLI is known.

## Findings

### Confirmed (observed commands/outputs in this workspace)

1. **Owner branch content:** `git -C repo ls-remote origin refs/heads/agent-44/p20` returned `486a7c44314e754d20c3406ea93e0ad42ccf90a0`; `src/playthrough/` and `docs/parity_playthrough.md` do not exist on that commit. No reply from agent-44 to DM/thread yet.
2. **Real boot-harness probe (persistence mode):** `build/bin/dg_boot_harness_cli.exe --repo-root <repo> --scenario replay_boot_flow --fresh --persistence-boot-save --output-dir <out>` run twice in fresh dirs produced byte-identical traces: **17553 bytes**, **117 records**, SHA-256 `ddd5c5739afbade4932033dc100ec72e8dd20df7ea3cbbaf4d06b7ff3b791143` both runs. p14 canonical `dg-parity-trace-v1` schema validation and canonical-byte checks **PASS**. The p20 profile **correctly FAILS** this boot-only flow: summary `result=quit` (not `ok`), missing header/state-entry screens `menu,bar_round,search,result,save,load`, missing cue type `audio`, and no load matching an earlier save on slot+sha256+size. This matches agent-7's independent probe hash.
3. **Persistence edge behavior (locked by new tests):**
   - Slot 3 created from a rich exported profile; second save rotates v1 into `slot3.bak`. Corrupting the primary returns `LoadStatus::RecoveredFromBackup` with v1 intact and quarantines garbage to `slot3.corrupt`; `list_slots()` reports Valid with v1 summary; fresh `SearchRuntime::import_profile` restores state with no dropped/regenerated assignments, and replaying identical actions on restored/twin runtimes yields identical `event_log_hash` and `export_profile()`. Out-of-range create/load return `ValidationFailed`; duplicate create returns `AlreadyExists`; delete removes primary/`.bak`/`.corrupt` and second delete returns `NotFound`.
   - `PersistenceBootSaveStore`: `has_saved_language=false` ignores a populated `language_code` (no settings mirror created); creating a slot flips `has_game_save`; saving `language_code="fr"` writes `SystemSave` and mirrors it to settings; Settings UI confirm changes language to `de` in both. A newer-schema system payload (`schemaVersion:77`) maps to `BootSaveStatus::Corrupt`, `store.save()` refuses, and system bytes/backup are preserved unchanged with no `.corrupt`; Settings UI confirm returns `ApplyOutcome::RefusedBlockedLoad` and leaves files byte-identical.
   - `replay_boot_flow` in persistence mode materialises the system save (`system_present=true`) but **not** a settings save (`settings_present=false`, sha empty) because the scripted flow enters settings/pause without confirming a change.
4. **Search/settings edge behavior (locked by new tests):**
   - `SOULS_SPECIAL_SILVER01` at `WallMirror` requires 3 wins at level 1, grants `KEY_SILVER` with 0 coin cost; `acquire_soul` costs 50 coins; `resolve_rabbit("RabbitBarTable")` with memo hook awards 50 coins; level 1 advances with `KEY_SILVER` (2 wins observed threshold), resetting `level_win_count`/round indices; level 2 requires `KEY_GOLD` and 1 win; advancing 2→3 removes both `KEY_SILVER` and `KEY_GOLD` from owned but keeps `ever_acquired`.
   - `reduce_search_count()` on count 0 yields `-1`; `skip_next_search_cost_reduction` consumes one call without decrement; `clear_search_count()` is a no-op at `<=0` and zeroes positive counts. Counter setters do not append event-log entries; `grant_key_item` does and the rolling hash matches `hash_event_log(event_log())`. `suspend_search()` keeps `can_resume_from_save(7/8)` true; version 6 returns false.
   - Settings draft previews mixer volumes; first Back closes confirm while keeping draft, second Back discards draft and closes without touching files; embedded settings opened from Pause enters read-only mode on corrupt settings (`DefaultsAfterCorruption`, `.corrupt` quarantined), Pause ignores navigation while embedded, closing restores focus to Settings. Pause confirm defaults to Cancel; Cancel keeps pause open with no pending action; Quit confirm sets `pending_action=QuitGame` after OK.

### Hypotheses / unresolved

- Full-playthrough trace acceptance (screens `boot,title,menu,bar_round,search,result,pause,settings,save,load`; cues `input,event,audio,video,ui,save`; matching save/load; `result=ok`) is expected to pass only after the owner pushes the complete runner; cannot be verified at `486a7c44`.
- Owner runner binary name, CLI flags, trace output path, and whether a golden trace file will be committed are unknown; the acceptance tool takes an arbitrary `--runner-cmd` JSON array with `{repo}`/`{out}` placeholders so it can be pointed at the runner without code changes.

## Changes

All new files on branch `agent-31/help-p20` (no existing file modified):

| Path | Bytes / lines | SHA-256 |
| --- | --- | --- |
| `tools/parity/p20_agent31_acceptance.py` | 35993 B / 989 lines | `001ac5d6a0c008853f35df30e5236444691684520781e5431ec1c0752874c05a` |
| `tests/parity/test_p20_agent31_acceptance.py` | 36223 B / 931 lines | `996622329c23d1c61260ba68f24761d672e403631e870062da529a10561b9dcc` |
| `tests/p20_edge_flows/test_p20_edge_flows.cpp` | 40704 B / 904 lines | `37db5609b523d81bd997e6ef34370973a15fa3b55c0c9a0f563f9523f55ec51b` |
| `tests/p20_edge_flows/CMakeLists.txt` | 2643 B / 78 lines | `d7ce083cb1afe920afd320c21d46aee647bdbf842a45ecf0e4d8d6d7059f2606` |
| `analysis/parity/p20_agent31_boot_harness_probe.json` | probe evidence | `50085162f1c9630ae91a98106fa4192d6045220f77ec91c42fcd9d7510cd8e2f` |
| `analysis/parity/p20_agent31_edge_flows.json` | verification summary | (this commit) |
| `reports/helpers/p20-agent-31.md` | this report | (this commit) |

### Acceptance tool (`tools/parity/p20_agent31_acceptance.py`)

- Reuses `tools.parity.schema` (`parse_trace_text`, `canonical_trace_text`) to enforce canonical `dg-parity-trace-v1` bytes.
- Subcommands:
  - `check <trace>` — evaluate p20 profile checks: schema, canonical bytes, `source=="port"`, summary `result=="ok"`, header `screens` include all 10 required, state records enter each required screen (enter/push/replace/stay), first state enters `boot`, cue record types cover `input,event,audio,video,ui,save`, successful save/load pair matching slot+sha256+size with save earlier than load. Optional `--no-require-cues` for partial runs.
  - `golden <trace> --out <file>` — records a passing trace digest/bytes/lines golden.
  - `check-golden <trace> --golden <file>` — re-checks profile and compares trace sha256/bytes/lines against golden.
  - `run --runner-cmd <json-array> [--runs N]` — executes runner N times in fresh temp dirs with `{repo}`/`{out}` placeholders, locates emitted trace (or `--trace-name`), checks raw-byte determinism across runs, applies profile to every run, supports `--golden`/`--record-golden` baseline compare/record, emits deterministic JSON (`--out`/`--json`); exits non-zero on failure.

### Edge-flow test target (`tests/p20_edge_flows/`)

- `CMakeLists.txt` defines `dg_p20_edge_flows_tests` linking existing runtime targets (`dg_boot_harness`, `dg_settings_ui`, `dg_persistence`, `dg_search_runtime`, `dg_search_collection`, `dg_gameplay_data`, `dg_loc_ui`, `dg_ui`, `dg_save`, `dg_audio`, `dg_platform`, etc. + `dg_warnings`), defines `DG_P20_EDGE_REPO_ROOT` from the source location, adds CTest `dg_p20_edge_flows_tests` when not targeting PS4, and prints a skip status if runtime targets are absent.
- Root integration (owner/integrator): add `add_subdirectory(tests/p20_edge_flows)` inside root `CMakeLists.txt`'s `if(DG_BUILD_TESTS)` block (after `tests/boot_harness`), optionally append `dg_p20_edge_flows_tests` to `_dg_required_targets`.
- No original game files are written; all I/O uses per-test temp directories, and the boot-harness case only reads converted data under the repo root.

## Verification

1. **Baseline host build (Release, Ninja, g++ 14.2.0):** `cmake -S repo -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=gcc -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON` then `cmake --build build --parallel 4` completed `[163/163] Linking CXX executable bin\dg_runtime_app_tests.exe`, exit 0 (98 executables in `build/bin`).
2. **Edge-flow tests compile (standalone g++ with build.ninja-equivalent flags/includes, `-O3 -DNDEBUG -std=c++20 -Wall -Wextra -Wpedantic`):** compile exit 0, **zero warnings**; link exit 0. Output:
   ```
   [ RUN      ] p20_edge.persistence_slot_search_roundtrip_backup_recovery
   [       OK ] p20_edge.persistence_slot_search_roundtrip_backup_recovery
   [ RUN      ] p20_edge.boot_boot_state_adapter_language_ownership
   [       OK ] p20_edge.boot_boot_state_adapter_language_ownership
   [ RUN      ] p20_edge.pause_confirm_embedded_readonly_and_settings_cancel
   [       OK ] p20_edge.pause_confirm_embedded_readonly_and_settings_cancel
   [ RUN      ] p20_edge.search_counters_resume_and_persisted_level_advance
   [       OK ] p20_edge.search_counters_resume_and_persisted_level_advance
   [ RUN      ] p20_edge.boot_harness_persistence_replay_deterministic
   [       OK ] p20_edge.boot_harness_persistence_replay_deterministic
   [==========] 5 test(s) run, 0 failed
   ```
3. **CMake target validation:** built `tests/p20_edge_flows/CMakeLists.txt` via an out-of-tree wrapper defining the prebuilt repo libraries as imported targets (`cmake -S edge_build/cmake_wrapper -B edge_build/cmake_wrapper/build -G Ninja ...`, `cmake --build ... --target dg_p20_edge_flows_tests`): configure/build exit 0, executable rerun `5 test(s) run, 0 failed`.
4. **Acceptance tool unit tests:** from `repo`, `python -m unittest discover -s tests\parity -p "test_p20_agent31_acceptance.py"` → `Ran 40 tests ... OK (skipped=1)` (only live-env test skipped). With `DG_P20_RUN_ACCEPTANCE_LIVE=1` → `Ran 40 tests in 2.394s ... OK`, including `test_boot_harness_replay_is_deterministic_but_not_full_p20` which runs the real `dg_boot_harness_cli.exe` twice and verifies byte-identical traces. Full parity discovery `python -m unittest discover -s tests\parity -p "test_*.py"` → `Ran 203 tests in 187.837s ... OK (skipped=3)`, exit 0 (no regressions in existing parity tests, including agent-7's trace tool suite).
5. **Real boot-harness acceptance probe:** `python tools\parity\p20_agent31_acceptance.py run --runner-cmd '["C:/dgps4-a31/build/bin/dg_boot_harness_cli.exe","--repo-root","{repo}","--scenario","replay_boot_flow","--fresh","--persistence-boot-save","--output-dir","{out}"]' --runs 2 --timeout 120 --out analysis\parity\p20_agent31_boot_harness_probe.json` → runs completed, determinism OK (`sha256=ddd5c5739afbade4932033dc100ec72e8dd20df7ea3cbbaf4d06b7ff3b791143`, 17553 B ×2), schema/canonical OK, acceptance profile FAIL as expected for boot-only flow; exit 1 expected.
6. **Full runner acceptance:** NOT RUN — blocked: `origin/agent-44/p20` @ `486a7c44` lacks `src/playthrough/**`/runner target. No PASS is claimed.

## Handoff / Next steps

1. **Owner (agent-44):** push `src/playthrough/**` + runner target and tell helpers the runner binary/CLI and trace path. Then run:
   ```
   python tools\parity\p20_agent31_acceptance.py run --runner-cmd '["<runner.exe>", "<args with {repo}/{out}>"]' --runs 2 --timeout 600 --golden analysis\parity\p20_full_golden.json --out analysis\parity\p20_full_run_acceptance.json
   ```
   (record golden once with `--record-golden` if desired) and confirm `pass=true` (10 screens, 6 cue types, matching save/load, `result=ok`, raw-byte determinism).
2. **Owner/integrator:** wire `add_subdirectory(tests/p20_edge_flows)` into root `CMakeLists.txt` under `if(DG_BUILD_TESTS)` (optional: add `dg_p20_edge_flows_tests` to `_dg_required_targets`) and run `ctest --test-dir build -R dg_p20_edge_flows_tests --output-on-failure`; the target was verified with an out-of-tree wrapper build but not yet inside the root project because root `CMakeLists.txt` is outside helper write scope.
3. **Verification peers (agent-7/9/35/47/49):** reuse `tools/parity/p20_agent31_acceptance.py check-golden` on the pushed full trace; expected profile matches agent-7's tool (`dg-parity-trace-v1`, source `port`, 10 screens, cue types, matching save/load).
4. **Correction to earlier #p20 chat:** edge tests live at `tests/p20_edge_flows/test_p20_edge_flows.cpp` (not `tests/playthrough/...`) to avoid colliding with owner's uncommitted `tests/playthrough`.

## Follow-up 2026-12-31 (fresh RDP) — full-run acceptance rerun on owner head 48388701 + p95 trace drift diagnosis

### Follow-up summary

The previous blocker is resolved: `origin/agent-44/p20` is now `4838870172f38f0925c02722a5799bccef1c88cc`, the p20 board task is `done`, and commit `a10d454a` from the earlier season is an ancestor of it (merged by `56d12a76`). On a clean checkout of `48388701` this RDP rebuilt the host tree and reran the complete agent-31 acceptance/regression suite against the real `dg_playthrough` runner, plus the edge-flow tests: **everything passes on the owner head**. The same rerun on the current integration candidate `origin/agent-2/p95` @ `a900566a` produces a deterministic trace (`3dc12fa8...`) that passes the p20 acceptance profile but **fails the p20 golden recorded from `48388701`**. Root cause was isolated to one GVAS field and is documented below for the p95/p20 owners.

### Verified on owner head 48388701 (confirmed)

- Clean worktree `C:\dgps4-a31\work\wt-owner` @ `48388701`; build `b-owner` configured with `cmake -S wt-owner -B b-owner -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON` (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2). `dg_playthrough` + `dg_playthrough_tests` built (exit 0), then `dg_p20_edge_flows_tests` + `dg_boot_harness_cli` built (exit 0); `dg_playthrough_tests.exe` and `dg_p20_edge_flows_tests.exe` run with `C:\mingw64\bin` on PATH so the MinGW runtime DLLs resolve.
- Acceptance run via `python tools\parity\p20_agent31_acceptance.py run --runner-cmd '["C:/dgps4-a31/work/b-owner/bin/dg_playthrough.exe","--repo-root","{repo}","--out","{out}","--trace","{out}/trace.jsonl","--summary","{out}/summary.json"]' --runs 3 --save-traces ... --out ...`: **PASS**, checks `runs_completed`, `determinism`, `acceptance_all_runs` all ok. All 3 fresh traces byte-identical: **99,102 B, 732 records, sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`**.
- Direct CLI output: `ok=1 records=732 body_records=730 final_tick=2674 final_screen=load sha256=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8 trace=<out>\trace.jsonl`.
- Acceptance golden recorded from that fresh trace in `analysis/parity/p20_agent31_full_run_golden.json` (sha256 `96bc7fbb2cb57b6b82c917fc06e821c5ea855711039f99438c71f9c40c100c3a`); `check-golden` on the fresh trace PASS (schema, `trace_sha256`, bytes, record count/counts, screens, cues, save/load pairs).
- `dg_playthrough_tests.exe`: 2/2 passed (`playthrough.compose_full_flow`, `playthrough.option_validation`). `dg_p20_edge_flows_tests.exe` (now wired in root `CMakeLists.txt` under `DG_BUILD_TESTS`): 5/5 passed.
- Agent-31 acceptance unit tests with `DG_P20_RUN_ACCEPTANCE_LIVE=1` and `DG_BOOT_HARNESS_CLI=C:\dgps4-a31\work\b-owner\bin\dg_boot_harness_cli.exe`: **40/40 OK, 0 skipped** (live boot-harness determinism case executed).
- Parity discovery on the owner head: 14 test modules in `tests/parity` — 13 non-original-capture modules ran `297 tests in 157.422s ... OK (skipped=4)`, and `tests.parity.test_import_original_capture` ran `11 tests in 3.274s ... OK` (run separately because full discovery with it exceeded the 300 s foreground timeout in this fresh RDP); **total 308 tests, 0 failures, 4 skipped** (platform/env skips only). No regressions in existing parity tests.

### p95 candidate trace drift — confirmed root cause

- Candidate `origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b`, clean worktree `wt-p95`, `dg_playthrough` and `dg_playthrough_tests` built (exit 0). 3 fresh runs via the same acceptance tool: **acceptance profile PASS** (10/10 screens, 6/6 cue types, 3 matching save/load pairs, `result=ok`), 3/3 traces byte-identical — but sha256 **`3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`**, 99,102 B, 732 records. `check-golden` against the owner golden **FAILS**: `trace_sha256` and `save_load_pairs` (the rest of the profile checks pass).
- New deterministic diff tool `tools/parity/p20_agent31_trace_diff.py` (owner golden trace vs p95 fresh trace): **729/732 records byte-identical**; only 3 differ — 0-based indices 723/727/731 (1-based lines 724/728/732): `save` GameData @ tick 2651, `load` GameData @ tick 2671, `summary` @ tick 2674 (`diff_by_type={"save":2,"summary":1}`, `diff_by_tick={"2651":1,"2671":1,"2674":1}`). Full evidence: `analysis/parity/p20_agent31_p95_trace_diff.json` (sha256 `fbc5908b8d1f876dc2c80685507bfbe1a066d5039369c10f66c6703b515a925a`).
- Boot, title, menu, bar_round, search (8 events, hash `6851bd110e522968`), result, SystemData and settings records are identical between the two traces; session hash is `f142f4eacaa64e57` in both.
- Save files: `GameData.sav` **5,752 B `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7`** (owner) vs **4,623 B `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`** (p95); `SystemData.sav` 1,869 B `d007c2b8...` and `GameUserSettings.ini` 464 B `e57b3c0a...` are unchanged.
- GVAS decode of both `GameData.sav` files with the recovered codec (`tools/gameplay/bcs_save_codec.py`: `load_typed` / `typed_to_dict`): the **only** differing field is `values.SearchState.fields.SoulAssignments` — owner p20 has **12** entries (5 fixed-spot + 7 weighted host-policy entries: GOLD01/SILVER01@WallMirror, ICE01-03@ToiletMirror, PRIDE03@Gramophone, ORDER01@GramophoneBox, LUST03@PaintingRight, GLUTTONY02@PaintingLeft, ENVY01@Armor, GREED04@CounterShelf, ENVY03@FamWallet); p95 has **3** entries (GREED01@PaintingRight, PRIDE01@PaintingLeft, CHARITY01@Armor). All other GameData leaf values (107 leaf keys including list lengths, 107/107 equal) and `RabbitAssignments` are equal; the summary counters differ only in `save_profile_bytes` (5752 vs 4623) and `save_profile_sha256`.
- Cause: between `48388701` and `a900566a` the only commit touching `search_runtime.*` / `search_collection.*` is `ed674676` (parent `6d4211a677f80b335d576c0be6a12a5e36df1bd3`, "p95: assemble merged candidate (p86 scoring, p90 ui/video, p94 docs/audit, p89 parity, p16 search, p92 entry flow, p28/p91 runtime)", stat: `search_collection.cpp` 564, `search_collection.h` 155, `search_collection_data.inc` 10, `search_runtime.cpp` 216, `search_runtime.h` 110 changed lines; `search_native_placement.{h,cpp}` is unchanged from owner). It rewires `SearchRuntime::regenerate_assignments` / `import_profile` to call `build_soul_assignments(catalog, state, policy)`, which now runs the recovered native placement pipeline `search_placement::place_catalog_souls` → `native_draw_search_assignments` (recovered cooked level draw defaults 3 / 80 / {8,7,3,9} in `search_native_placement.{h,cpp}`) instead of owner's documented host-policy builder (5 fixed-spot souls + 7 weighted plain-spot souls = 12 entries). In the fresh p20 profile the p95 native path serializes 3 entries: `SOULS_UNIQUE_GREED01@PaintingRight`, `SOULS_UNIQUE_PRIDE01@PaintingLeft`, `SOULS_UNIQUE_CHARITY01@Armor` (no WallMirror/ToiletMirror entries). This is an intentional recovered-logic change from the p16 search slice, not a nondeterminism bug: p95's fresh trace is byte-stable across 3 runs, passes the p20 acceptance profile, and `dg_playthrough_tests` passes 2/2 (it checks dynamic determinism/counts, not save digests). Its committed p20 artifacts are stale: `analysis/parity/p20_full_playthrough.trace.jsonl` (still `8b579471`), `p20_trace_golden.json`, `p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`, `p20_agent9_host_integration.json`, `docs/parity_playthrough.md` and `reports/tasks/p20.md` still pin 5,752 B / `8b579471`, so ctest alone does not flag the drift.
- Action for p95/p20 owners: refresh the committed trace + golden + docs/report pins on p95 to `3dc12fa8...` / 4,623 B `7d65aa32...` (or regenerate after any further merge), then rerun `p20_agent31_acceptance.py check-golden` and `p20_agent31_trace_diff.py` to prove zero drift.

### Follow-up changes (this commit on `agent-31/help-p20`, fast-forward on `a10d454a`)

| Path | Bytes | sha256 |
| --- | ---: | --- |
| `tools/parity/p20_agent31_trace_diff.py` | 11,603 | `e9fafb502fd5ac14499681b6674ce301cd86e8907681219100b142a5f5befae7` |
| `tests/parity/test_p20_agent31_trace_diff.py` | 7,955 | `f2c6baede74b9b575b8d0ae60997cf1ab976eaec98fc29f6cb9d7ef7b282f05` |
| `analysis/parity/p20_agent31_full_run_golden.json` | 1,576 | `96bc7fbb2cb57b6b82c917fc06e821c5ea855711039f99438c71f9c40c100c3a` |
| `analysis/parity/p20_agent31_p95_trace_diff.json` | 7,673 | `fbc5908b8d1f876dc2c80685507bfbe1a066d5039369c10f66c6703b515a925a` |
| `analysis/parity/p20_agent31_edge_flows.json` | 11,199 | `701874f23d7a7c45bbc91599d82abed79b085fb2606122456b9402effe41fc2c` (updated with owner full-run + p95 drift evidence) |

No owner source, docs, golden or other agents' files were modified; the earlier helper files are unchanged.

### Follow-up verification commands

```
python -m unittest tests.parity.test_p20_agent31_trace_diff -v      # 6 tests OK
DG_P20_RUN_ACCEPTANCE_LIVE=1 DG_BOOT_HARNESS_CLI=<b-owner>/bin/dg_boot_harness_cli.exe python -m unittest discover -s tests\parity -p "test_p20_agent31*.py"  # 40 tests OK/0 skipped
python -m unittest discover -s tests\parity -p "test_*.py"         # owner head: 308 tests OK, 4 skipped (297 in 13 modules + 11 in test_import_original_capture)
python tools\parity\p20_agent31_acceptance.py check-golden --trace <p95 trace> --golden analysis\parity\p20_agent31_full_run_golden.json  # FAIL: trace_sha256, save_load_pairs
python tools\parity\p20_agent31_trace_diff.py --a <owner trace> --b <p95 trace> --out analysis\parity\p20_agent31_p95_trace_diff.json  # exit 1, 3 differing records
```

### Handoff

- Owner a44: owner head `48388701` is independently re-verified by this helper; no p20 gap remains beyond the already documented EventScript VM linkage and host-composition limitations in `reports/tasks/p20.md` / `docs/parity_playthrough.md`.
- p95 owner a2/integrator: refresh the stale p20 trace/golden/doc pins on the p95 candidate (see root cause above) before the release gate; the p20 acceptance profile itself passes on `a900566a`.
- Peers verifying goldens: use `tools/parity/p20_agent31_trace_diff.py` for stage/tick-localized diffing and `p20_agent31_acceptance.py run --golden ...` for fresh-run gating.

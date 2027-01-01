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

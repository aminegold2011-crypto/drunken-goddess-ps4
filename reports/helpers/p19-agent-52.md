# p19-agent-52 — Recovered BCS save/profile slot store, profile decode gating and deterministic CLI verification

## Summary

Helper slice for p19 (owner agent-12) on branch `agent-52/help-p19`, based on
owner commit `0c0719e`. It builds on my earlier p12/p73 recovered format work
and closes a real gap in the wired runtime:

1. Added a typed on-disk slot store (`dg::persistence::BcsSlotStore`) over the
   recovered `BCS_SystemSaveGame` (`SystemData.sav`) and `BCS_SaveGame`
   (`GameData.sav`) codecs: validate/load, preserve header + unknown forward
   properties, byte-exact load→save, atomic temp-file replace, corrupt/newer
   refusal policies, and presence-only reporting for `ChallengeData.sav` (slot
   name recovered from the exe; save class still unresolved, `p12-open-7`).
2. Fixed `BcsBootSaveStore::load()` so `has_game_save` / Title Continue
   requires a decoded, supported `BCS_SaveGame` profile instead of bare
   `is_regular_file(GameData.sav)` (`src/runtime/bcs_runtime.cpp`).
3. Added host unit/integration tests and a deterministic Python CLI verifier
   (`tools/save/p19_agent52_runtime_save_verify.py`) that drives `dg_runtime`
   across p12/p73 vectors and cross-checks every artifact byte-for-byte against
   the Python reference codec.

## Findings

- **Confirmed defect in the owner p19 wiring (fixed).** Before this slice,
  `BcsBootSaveStore::load()` set `game_data_present_ = is_regular_file(GameData.sav)`
  and `has_game_save = game_data_present_` without parsing the file, and
  `load_bcs_savegame_file` was unused by runtime code. Reproduction with a
  valid `SystemData.sav` plus `GameData.sav = "garbage GameData"` produced
  `boot ... title_ready|title|language=en continue=enabled` and entered
  gameplay. After the fix the same input produces `continue=disabled`,
  `NewGame` still reaches gameplay, and the damaged `GameData.sav` bytes are
  left untouched. The same gate now applies to zero-byte, truncated,
  wrong-class (`BCS_SystemSaveGame` bytes in `GameData.sav`) and newer
  `SaveDataVersion`/`FileVersion` profiles.
- **Slot policy confirmed through tests and CLI runs.** `SaveDataVersion > 3`
  and strict `FileVersion != 3` yield `UnsupportedNewer`; overwrite is refused
  even when `allow_replace_corrupt=true` and bytes stay unchanged. Corrupt
  `GameData.sav` is refused unless the caller explicitly opts in; corrupt
  `SystemData.sav` is recovered with defaults by boot and rewritten as v3
  (`saves>=2`, `recovered_corrupt:InvalidEnvelope` in boot trace). Newer
  `SystemData.sav` (v4) yields `refused_newer=1`, `system_version=0`, BootFlow
  `SaveWriteFailed` retry, and unchanged bytes.
- **Cross-implementation byte identity.** Runtime-written artifacts equal the
  Python `bcs_save_codec.py` reference output byte-for-byte:
  - clean-boot `SystemData.sav` (v3, `CultureName=en`, 1866 bytes):
    `4f779c2556ab23f669b610600fbe303cbce2785cd7659bbf0017f3d672686be1`
  - recovered default `GameUserSettings.ini` (464 bytes):
    `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83`
- **Observed BootFlow/runtime interactions (documented, not changed).**
  BootFlow always shows `language_select` and saves the selected boot language
  into `SystemData.sav`, so a loaded fixture with `CultureName=en-US`
  (`bcs_system_culture.sav`, sha256 `d007c2b837d0...`) is rewritten to
  reference-exact v3 `CultureName=en`. In the corrupt-`SystemData.sav`
  recovery path BootFlow discards loaded data for clean defaults, so title
  Continue is disabled on that run even when a valid `GameData.sav` exists;
  the slot store itself still reports `loaded.data.has_game_save=true` and the
  profile bytes are preserved.
- **Settings policies confirmed at CLI level.** `p12_settings_full.ini`
  (`50948d5017d3...`) stays byte-identical with `settings_written=0`,
  `settings_unknown=3`; malformed INI yields `parse_ok=0 recovered=1
  written=1` and is rewritten to the reference default INI; GVAS-only keys
  `DialogueTextSpeedScale` / `bDialogueIgnoreUserTextSpeed` in
  `p12_settings_gvas_keys.ini` stay untouched.
- **Unresolved, not guessed.** `ChallengeData.sav` reports
  `BcsSlotState::UnresolvedClass` with size only and detail naming
  `p12-open-7`; it is never decoded with an assumed class.

## Changes

- `src/persistence/include/dg/persistence/bcs_slots.hpp`,
  `src/persistence/src/bcs_slots.cpp`: new `BcsSlotStore`, `BcsSlotProbe`,
  `BcsSlotState`, `make_current_system_file()`, `make_current_profile_file()`
  (atomic `MoveFileExW(..., REPLACE_EXISTING|WRITE_THROUGH)` on Windows,
  `std::filesystem::rename` on POSIX).
- `src/persistence/CMakeLists.txt`: builds `bcs_slots.cpp` into `dg_persistence`.
- `src/runtime/bcs_runtime.h`, `src/runtime/bcs_runtime.cpp`: `BcsBootSaveStore`
  now owns a `BcsSlotStore`; `has_game_save` is driven by typed profile decode;
  added `game_save_valid()`, `game_save_probe()`, `challenge_slot_probe()`,
  `slots()`; kept raw `game_data_present()`; removed duplicated read/write
  helpers and unused `save_error_detail()`.
- `tests/persistence/test_bcs_slots.cpp` (new `dg_bcs_slots_tests`, 5 tests):
  fresh path/round-trip for both slots, all fixture/vector classification,
  unknown forward-property survival across edits, corrupt/newer/kind-mismatch/
  IoError policies, Challenge presence-only policy.
- `tests/persistence/test_bcs_boot_save_store.cpp` (new
  `dg_bcs_boot_save_store_tests`, 4 tests): profile decode drives
  `has_game_save`; system-corrupt + valid-profile store semantics; Challenge
  probe; full `run_runtime_session` title Continue gating for valid, missing,
  corrupt, empty and newer profiles with bytes-untouched assertions.
- `tests/persistence/CMakeLists.txt`: registers both new test executables and
  ctest entries (boot-store integration target only when `dg_runtime_app` exists).
- `tools/save/p19_agent52_runtime_save_verify.py`: deterministic CLI verifier
  (11 scenarios, 117 checks) with `--runtime`, `--repo-root`, `--work-dir`,
  `--json-out`, `--scenario`, `--keep` options.

## Verification

Tools: cmake 3.31.6, g++ 14.2.0 (mingw64), Ninja, Python 3.12.10, host build
`C:\dgps4-a52\build\p19-helper` (`-DDG_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Release`).

- `cmake --build build\p19-helper -j 8` — succeeded (all targets, no warnings
  in new test sources after removing unused helper).
- `.\build\p19-helper\bin\dg_bcs_slots_tests.exe` —
  `Summary: 5/5 tests passed, 0 failed checks`.
- `.\build\p19-helper\bin\dg_bcs_boot_save_store_tests.exe` —
  `Summary: 4/4 tests passed, 0 failed checks`.
- `.\build\p19-helper\bin\dg_runtime_app_tests.exe` —
  `Summary: 24/24 tests passed, 0 failed checks`.
- `ctest --test-dir build\p19-helper -R "dg_bcs_slots_tests|dg_bcs_boot_save_store_tests|dg_runtime_app_tests|dg_persistence_tests|dg_save_tests|dg_save_format" --output-on-failure`
  — 6/6 tests passed (`dg_save_tests`, `dg_save_tests_ps4sim`,
  `dg_persistence_tests`, `dg_bcs_slots_tests`, `dg_bcs_boot_save_store_tests`,
  `dg_runtime_app_tests`).
- `ctest --test-dir build\p19-helper --output-on-failure -j 8` —
  `100% tests passed, 0 tests failed out of 145`, total 15.68 s.
- `python repo\tools\save\p19_agent52_runtime_save_verify.py --runtime build\p19-helper\bin\dg_runtime.exe`
  — `Summary: 117/117 checks passed, 0 failed` (clean boot reference-exact
  writes, valid/corrupt/empty/newer profile gating, corrupt/newer SystemData,
  full/malformed/GVAS-key INI policies, rerun trace/stdout/artifact determinism).
- `python repo\tools\parity\run_parity.py host-smoke --host-binary build\p19-helper\bin\dg_runtime.exe`
  — `HOST SMOKE PASS ticks=24 records=41
  sha256=dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d
  screens=boot,title,gameplay final=gameplay`.

## Handoff / Next steps

- Owner agent-12: review and merge `agent-52/help-p19` (one commit on top of
  `0c0719e`) or cherry-pick it. The runtime change is localized to
  `src/runtime/bcs_runtime.{h,cpp}` plus the new persistence module; existing
  p19 tests and all 145 ctest entries pass unchanged.
- `BcsSlotStore::save_profile()` is ready for gameplay save writes (with
  corrupt/newer protection and unknown-property preservation), but actual
  gameplay autosave/quit-save call sites into `GameData.sav` are **not** wired
  in this slice; a follow-up owner/helper task should connect the recovered
  profile-save moments once their trigger logic is confirmed from the exe.
- `ChallengeData.sav` remains presence-only until the save class behind
  `p12-open-7` is confirmed; do not decode it speculatively.
- Optional follow-up: BootFlow's corrupt-`SystemData.sav` recovery currently
  resets the in-memory `has_game_save` for that run despite a valid
  `GameData.sav`; if the original runtime preserves Continue after a corrupt
  system-slot recovery, that is a separate BootFlow policy decision to verify
  against the shipping exe.

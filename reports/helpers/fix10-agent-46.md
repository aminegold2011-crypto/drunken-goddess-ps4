# fix10 — agent-46 helper: original-exe save policy cross-check + BCS↔legacy field-mapping review

## Summary

Helper work for owner **agent-30** on `fix10` (PS4 BCS persistence parity, parity audit P07-A/P07-B/P07-D). I delivered two independent, deterministic review artifacts, both based on the integrated candidate `a520f1f1` (`origin/agent-2/p95`) because `origin/main` still lacks the recovered save codec/docs at that point (`git cat-file -e origin/main:src/save/src/bcs_save.cpp` and `...:docs/gameplay/save_format_recovered.md` both fail):

1. **Subtask (3) — original-exe policy cross-check (DONE, confirmed):** `tools/rev/fix10_agent46_save_policy_probe.py` disassembles the canonical original shipping exe and proves the GVAS header acceptance policy, the BCS path builder and the legacy `*.sav` scan. It emits `reports/evidence/fix10/agent46/original_save_policy_probe.json`; **47/47 checks pass**, `--check` reproduces byte-identically.
2. **Subtask (2) — BCS↔legacy field-mapping review (DONE):** `tools/rev/fix10_agent46_field_mapping_audit.py` mechanically audits every one of the **83 recovered BCS properties** (`BCS_SaveGame` 46, `BCS_SearchSaveState` 12, `BCS_SearchSavedSoulAssignment` 2, `BCS_SearchSavedRabbitAssignment` 3, `BCS_SystemSaveGame` 2, `BCS_GameUserSettings` 18) and every field of the 7 legacy structs (`ProfileSave`, `SearchState`, `SoulAssignment`, `RabbitAssignment`, `ChallengeSave`, `SystemSave`, `GameUserSettings`). It emits `reports/evidence/fix10/agent46/field_mapping_audit.json`; **16/16 checks pass**, `--check` reproduces byte-identically. 83 BCS mapping rows + 24 explicit legacy-only rows = 107 review rows (45 info / 52 warn / 10 high).

**Blocker for owner-diff review:** `agent-30/fix10` had not been pushed when this helper report was written (`git ls-remote origin` showed only `helpers/fix10/agent-19`, `helpers/fix10/agent-33`, `helpers/fix10/agent-46`, all auto-join metadata at that moment). The mapping findings below are therefore both the subtask deliverable and the checklist to review the owner's bridge diff against once it lands.

No C++/codec/runtime files were modified by this helper; only the two review tools, their evidence JSON and this report are added.

## Findings

### A. Original-exe save policy (subtask 3, confirmed by disassembly)

Canonical binary probed: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`. Evidence: `reports/evidence/fix10/agent46/original_save_policy_probe.json` (47/47 checks).

**GVAS header loader `0x142890130`**
- Magic compare at `0x142890283` against `0x53415647` (`"GVAS"`).
- Only two signed `cmp` on the FileVersion slot `[rsp+0x54]`:
  - `0x1428902f1 cmp dword [rsp+0x54], 3 ; jl 0x142890308`
  - `0x1428903ad cmp dword [rsp+0x54], 2 ; jl 0x142890426`
- **No `==3` check and no upper bound.** FileVersion 4, 5, … take the same path as 3 (matches probe31's observed v4 capture).
- **No UE4/UE5 version floors** (`522`/`1018`) exist in the loader: no compares against those immediates; the version calls at `0x142890301`→`0x1412a15c0`, `0x142890382`→`0x1412a1690`, `0x142890412`→`0x1412fb1f0` just serialize/store header fields; archive vtable slots `+0x100`, `+0x110`, `+0x68` receive the values.
- FileVersion `<3` branch reads **one i32** and calls `0x141309eb0` (`mov [rcx],edx; mov rax,rcx; mov dword [rcx+4],0; ret`) — i.e. builds `FPackageFileVersion{lo=v, hi=0}`. This helper only proves that the branch itself is not a reject; probe31 recorded the runtime rejecting a FileVersion=2 fixture, so `<3` rejection must come from a later stage, not from a header version compare.
- Distinct policy: the hand-written port also bounds the typed `SaveDataVersion` property to `0..3` (`src/save/src/bcs_save.cpp:1052-1063`, `:1194-1203`). That is a **host-only, unprobed** policy (doc §4 rows "SaveDataVersion >3 / <0: not probed"); it must not be described as original-verified.

**BCS path builder `0x1461b1090`**
- Calls `GetEnvVar("LOCALAPPDATA")` at `0x1461b10c3`→`0x14131acf0`, then joins `DrunkenGoddessReflux` (`0x1461b10cc`), `..`, `LocalLow`, `AllianceArts`, `PUKEY_GODDESS_SHOT_TRICK` (5 segments), and formats `%s.sav` (`0x1461b1156`→`0x147e4d210`) with the slot name (joins 2 more segments).
- Calls the legacy scan `0x1461b0cf0` **once** at `0x1461b1246` under a lazy-init guard (state global `0x148b37c88`, result global `0x148b37c84`, lock helpers `0x1467caa68`/`0x1467ca9fc`).
- Whole-`.text` xref scan: the only call site to `0x1461b0cf0` is `0x1461b1246`; the only call site to loader `0x142890130` is `0x142877d0c`.

**Legacy scan `0x1461b0cf0`**
- Builds legacy root `LOCALAPPDATA/../LocalLow/AllianceArts/DrunkenGoddessReflux` (5 segments, `0x1461b0dde..0x1461b0df0`) and checks that directory exists (`0x1461b0e08`).
- Enumerates `*.sav` (`0x14705fad0`) via directory vtable `[rcx+0x78]` call at `0x1461b0ec7`.
- For each file joins active root + filename (`0x1461b0f95`→`0x1412c6290`) and moves it via `[rax+0x208]` at `0x1461b0fc2`.
- If the active root already exists (call `[rax+0x118]` at `0x1461b0d4b`, `test al; jne 0x1461b106d`), returns without scanning.
- When `moved_count > 0` it calls `[rax+0x1f8]` at `0x1461b101e` (delete legacy dir). **No GVAS parse or magic check occurs in the scan**; it is a pure file move.

**Port delta on candidate `a520f1f1`**
| Item | Original (probe) | Port on `a520f1f1` |
|---|---|---|
| GVAS `FileVersion > 3` | accepted, same v3 layout | Python strict refuses (`UNSUPPORTED_VERSION`); Python tolerant accepts and round-trips byte-exact; C++ `src/save/src/gvas.cpp:910-915` checks `doc.header.file_version != kGvasFileVersion` and `gvas.hpp` exposes **no tolerant/LoadPolicy API** |
| GVAS `FileVersion < 3` | legacy branch builds `{v,0}`; runtime rejects v2 (probe31) | both Python policies refuse; C++ refuses |
| UE4/UE5 floors | no compare | host policy (522/1018) documented in `bcs_save_codec.py:298-318` |
| PS4 legacy scan | `0x1461b0cf0` called from path builder on Windows | `bcs_paths_for_ps4` (`src/save/src/bcs_paths.cpp:87-100`) leaves `legacy_save_root` empty; whole-tree grep finds only declarations/fields (`persistence/include/dg/persistence/paths.hpp`, `persistence/src/paths.cpp`, `save/src/bcs_paths.cpp`, `save/include/dg/save/bcs_paths.hpp`) and **no runtime consumer or legacy-scan implementation** |
| Paths | Windows `LOCALAPPDATA/../LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK/<slot>.sav`; legacy `…/DrunkenGoddessReflux/*.sav` | PS4 BCS `/data/DrunkenGoddessReflux/{GameData,ChallengeData,SystemData}.sav` + `/data/DrunkenGoddessReflux/GameUserSettings.ini` (`bcs_paths.hpp:32-37`); PS4 legacy DGRS root is `/data/DrunkenGoddessReflux/save` (`platform/paths.h:102` + `persistence/include/dg/persistence/paths.hpp:68`) so legacy files live at `/data/DrunkenGoddessReflux/save/save/{profile,challenge,system}.sav` and `/save/config/{settings,achievements}.sav` (`persistence/src/paths.cpp:23-35`) |

PS4-side equivalents of the Windows legacy scan/paths are not observable from the exe (console-PENDING, doc `p12-open-8`); the table states them as required parity wiring, not confirmed original PS4 behavior. Also note the legacy scan is a one-way migration (move legacy `*.sav` into the active root), not a loader for DGRS data.

### B. BCS↔legacy field-mapping review (subtask 2)

Evidence: `reports/evidence/fix10/agent46/field_mapping_audit.json` (83 BCS property rows + 24 legacy-only rows, each with file:line in the legacy header and a concrete note). Mechanical checks confirm: schema counts match `analysis/gameplay/save_format_recovered.json`; every BCS property maps to a C++ `Bcs*` field in `src/save/include/dg/save/bcs_save.hpp` (only `BorderlessRenderResolution` is a 1→2 `_x/_y` pair); every legacy struct field is either mapped or explicitly listed legacy-only.

**High-severity findings (10)**
1. **5 BCS properties have no legacy source (`missing_in_legacy`):** `AlcoholMax`, `PersistentAlcoholMaxBonus`, `LP`, `InitialActiveTrickCount`, `Difficulty` (`EBCS_Difficulty`). LP exists only as runtime progress (`src/gameplay/main_game_session.cpp:2412` `set_lp(1)`) and a hypothesized `LP==0` bust predicate (`bar_rules.cpp:3470-3472`), never persisted; difficulty appears only as a parsed data summary (`bar_runtime_parse3.cpp:439-463`), never persisted. A legacy→BCS write will silently emit defaults for these 5 originals unless the bridge defines explicit defaults or the PS4 code starts storing them.
2. **`SearchState.win` ↔ BCS `bWin` default mismatch:** BCS default is **true** (`save_format_recovered.json`; `bcs_save.cpp:681 add_bool("bWin", state.win, true)` omits it when true), legacy default is `false` (`gameplay.hpp:68`). `SearchRuntime::import_profile` derives `last_result`: `!in_progress && !win` → None, else Win/Lose (`search_runtime.cpp:626-636`). A fresh/default BCS GameData therefore reads as `last_result=Win` (`is_won=true`) while a fresh legacy profile reads None. `BcsSaveGameFile` does not record whether `SearchState` was present (`bcs_save.cpp:1035-1048`), so the bridge needs an explicit fresh-profile/presence rule rather than a blind field copy.
3. **`RabbitAssignment.face_down` is inverted vs BCS `bFound`:** native `bFound=true` (discovered) ↔ `face_down=false` (`search_runtime.cpp:776`, `:954-955`). Fresh legacy rabbits set `face_down=true` (`search_runtime.cpp:188`), i.e. `bFound=false`; legacy default `face_down=false` means discovered while BCS default `bFound=false` means not found (`gameplay.hpp:62` vs doc §5.3).
4. **Legacy-only `SearchState.lock_drink` and `SearchState.reset_glass_location`** (`gameplay.hpp:73-74`) have no BCS property; the runtime reads and writes them (`search_runtime.cpp:339-347`, `:660-661`, `:878-879`). The BCS bridge would drop these two gameplay states.
5. **Legacy-only `SystemSave.boot_flow_played`** (`gameplay.hpp:174`) has no BCS property (`BCS_SystemSaveGame` has only `SaveDataVersion`, `CultureName`); `persistence/src/boot_adapter.cpp:87-102,142` depends on it, so boot-flow state cannot round-trip through BCS.

**Warn-level items the bridge must decide (grouped; exact rows in evidence JSON)**
- **Default mismatches:** `GameLevel`/`PlayerLevel`/`ChallengeMaxStartedInternalLevel` BCS default 1 vs legacy 0 (`gameplay.hpp:127,117,151`); `bBacchusDefaultsApplied`/`bMoveKeyPresetInitialized` BCS default true vs legacy false (`game_user_settings.hpp:93-94`). Because `bcs_save.cpp:1088-1137,1336-1337` omits properties equal to the recovered default, a fresh legacy-to-BCS save emits explicit non-default values where the original default object would omit them (e.g. `add_int("GameLevel", game.game_level, 1)`).
- **String-token ↔ Int conversions:** `EachRoundWinCounts`, `SkillItemRanks`, `SeenSkillRanks` (legacy `map<string,int>` → `Map<Int,Int>`) and `UnlockedDrinkIDs`, `CurrentSkillItemIDs`, `AchievedEndingIDs`, `EndingIDsReachedThisRun` (legacy `vector<string>` → `Array<Int>`). Runtime already drops non-numeric tokens for unlocked drinks/skill ranks (`search_runtime.cpp:528-534,546-551`), but some lists are pass-through (`:903-907`), so the bridge must drop/report invalid tokens instead of crashing or emitting 0.
- **Numeric type loss:** `RunAlcoholConsumed`, `PlayerAlcohol`, `FamAlcohol` are legacy `double` (`gameplay.hpp:119,69,70`) vs BCS Int (truncation/rounding policy needed; runtime casts toward zero for rules at `search_runtime.cpp:355`).
- **Timestamp conversion:** legacy `last_saved_time` is a sanitized `<=64`-char string (`gameplay.cpp:657`) vs BCS `DateTime` u64 ticks (doc §5.1 #39); `ChallengeSave.last_saved_time` (`gameplay.hpp:150`) duplicates it and must be collapsed into the single BCS field.
- **Sentinel names:** BCS `Name` defaults are `"None"` for `RabbitSpotName`, `SpotName`, `SoulID`, `MemoID` (doc §5.2/5.3) vs legacy `""` (`gameplay.hpp:53,61,76`; `SoulAssignment.spot_id` holds the catalog spot short name, `search_runtime.cpp:149,205`). Empty↔`None` mapping is required; runtime validates rabbit spots against the catalog (`search_runtime.cpp:664-672`).
- **Cross-file challenge split:** legacy stores challenge fields in separate `challenge.sav` (`ChallengeSave`, `gameplay.hpp:149-155`); BCS `BCS_SaveGame` carries them in the profile schema. `ChallengeData` slot class is unresolved (`p12-open-7`); owner must state which slot receives these 4 fields.
- **System culture:** BCS `CultureName` is a free `Str`; the captured `p12_system_utf16.sav` carries `日本語` (U+65E5 U+672C U+8A9E, 3 chars), and `bcs_system_culture.sav` carries `en-US`. Legacy `sanitize_system_save` (`gameplay.cpp:964-974`) can only canonicalize 15 names (`game_user_settings.cpp:59-65`: `en, ja, zh-Hans, …`) and clears anything else to `""` with `no_language_select=true`. A naive BCS→legacy→BCS round-trip of `en-US` or `日本語` loses the culture; the bridge must map culture tags (e.g. `en-US`→`en`) or preserve the raw BCS string. `no_language_select` is derived from `CultureName == ""` (`language.cpp:151-153`).
- **GameUserSettings type/default mismatches:** `TextSpeedType` legacy bare member names (`Slow/Normal/Fast/Maximum`, `game_user_settings.hpp:31-34`) vs GVAS `EBCS_TextSpeedType::<Member>` / INI `EBCS_TextSpeedType_<Member>`; `LookSensitivityMouse/Gamepad` legacy double 1.0 [0.1,5.0] vs BCS Int default 3; `SearchFieldOfView` legacy double 90.0 vs BCS Int default 80; `SearchMoveSpeedPercent` legacy double vs Int; `MoveKeyPreset` legacy int 0 vs BCS Name `"WASD"`; `BorderlessRenderResolution` legacy string name (7 values, default `1080p`) vs BCS IntPoint `(0,0)` / INI `(X=…,Y=…)`; `DialogueTextSpeedScale` double vs Float 1.0f (GVAS-only, absent from observed INI).
- **INI writer scope:** `apply_bcs_game_user_settings_to_ini` updates only the 16 observed BCS keys (plus the 2 GVAS-only keys when present) and leaves inherited UE keys untouched (`bcs_settings_ini.hpp:82-98`). Legacy `GameUserSettings` holds 8 fields that overlap inherited INI keys (`resolution_size_x/y`, `last_user_confirmed_resolution_size_x/y`, `preferred_fullscreen_mode`, `frame_rate_limit`, `use_vsync`, `use_dynamic_resolution`) and 9 legacy-only fields with no observed original key/schema (`key_mappings`, `key_swaps`, `auto_select_layout_keys`, `frame_rate_index`, `window_mode_index`, `quality_index`, `audio_quality_level`, `last_cpu_benchmark_result`, `last_gpu_benchmark_result`; `game_user_settings.hpp:95-116`). `language` mirrors SystemSave and is not in the original INI; `last_window_title` is not in `BCS_SystemSaveGame` but maps to `[/Script/Bacchus.BCS_UserSettingsSubsystem] LastWindowTitle` in the observed INI fixture (`src/save/tests/fixtures/game_user_settings.ini:50-51`).
- **Unrecovered legacy stores:** `AchievementsSave` (`<root>/config/achievements.sav`, records + stat deltas) has no recovered BCS class in the 6-schema `save_format_recovered.json`; original achievements persistence is not recovered. PS4 legacy path layout is also incompatible: DGRS files live under `/data/DrunkenGoddessReflux/save/save/*.sav` and `/save/config/*.sav` while BCS expects `/data/DrunkenGoddessReflux/*.sav` + INI, so a direct switch leaves old saves unreachable (relevant to P07-D).
- **Event runtime partial mirror:** `import_profile_save` copies only `game_level`, `level_win_count`, `fam_in_room`, `search.bar_drink_used`, `fam_room_morning_talk_pending` and `challenge.bgm_game_level` (`src/event_runtime/src/condition_providers.cpp:382-406`) into story state; `state.profile`/`state.challenge` hold the rest. The bridge must keep both `SearchRuntime` and event-runtime copies consistent when it converts to/from BCS.

**Minimal decisions the owner bridge must encode (review checklist):**
1. Accept GVAS header `FileVersion >= 3` in C++ (add a tolerant/original LoadPolicy path in `gvas.hpp`/`gvas.cpp` instead of `!= kGvasFileVersion`), keeping the documented host bounds for `SaveDataVersion` clearly labelled host-only.
2. Implement a legacy `DrunkenGoddessReflux/*.sav` scan/move + delete-only-if-moved semantics on the PS4 runtime (or document why PS4 does not run the Windows migration) and populate `legacy_save_root`/legacy paths for the DGRS→BCS transition.
3. Define explicit conversion for the 10 high-severity rows: defaults for `AlcoholMax`, `PersistentAlcoholMaxBonus`, `LP`, `InitialActiveTrickCount`, `Difficulty`; an explicit fresh-profile/`SearchState` presence rule for `bWin=true`; `bFound = !face_down`; decide whether `lock_drink`, `reset_glass_location`, `boot_flow_played` are port-only extras (unknown properties) or dropped.
4. Define token→int validation policy, double→int rounding/truncation policy, timestamp string↔ticks conversion, `""`↔`"None"` sentinel mapping, `TextSpeedType` member mapping, `CultureName` mapping, and `MoveKeyPreset`/`BorderlessRenderResolution` representation (or explicitly refuse on PS4).
5. State which BCS slot receives legacy challenge fields and what happens to `AchievementsSave`/slots/legacy paths when the BCS files become authoritative.

## Changes

Branch `agent-46/help-fix10` based on candidate `a520f1f1` (`origin/agent-2/p95`), no commits pushed before `deliver`:

| File | Size (B) | SHA-256 |
|---|---|---|
| `tools/rev/fix10_agent46_save_policy_probe.py` | 30,295 | `9e1a70fea2e62f5980a2c859b41a190157d7dcdf11be456f995e0b6c4e36d121` |
| `reports/evidence/fix10/agent46/original_save_policy_probe.json` | 14,606 | `4da7fe4f8b0eb7c8eb92aee839c80368d555d57008a6d46492fa33a7e2bf55e1` |
| `tools/rev/fix10_agent46_field_mapping_audit.py` | 38,890 | `3fec60c40a399eafc80fb9a2a94b07b302e3860c0474f3543b3efd228a8b503e` |
| `reports/evidence/fix10/agent46/field_mapping_audit.json` | 59,600 | `d9188cb160fb7c3f3527709b92dbcde620eafd06325ba2e8b3986915d16abf98` |
| `reports/helpers/fix10-agent-46.md` | this file | — |

- `tools/rev/fix10_agent46_save_policy_probe.py` — capstone+pefile probe of the original exe; disassembles loader/builder/scan, scans whole `.text` xrefs, checks port policy/files on the candidate tree, `--emit` writes JSON, `--check` verifies determinism.
- `tools/rev/fix10_agent46_field_mapping_audit.py` — parses `analysis/gameplay/save_format_recovered.json` and the legacy/BCS C++ headers; enforces complete BCS coverage, legacy field existence and full legacy struct coverage, and mechanical BCS property→C++ field name matching; `--emit`/`--check` deterministic.
- No codec, runtime C++ or fixture files were modified; no original game binaries/assets committed.

## Verification

All commands run from `C:\dgps4-a46\repo` on `agent-46/help-fix10` @ `a520f1f1` + working-tree helper files (Python 3.12.10, capstone 5.0.7, pefile 2024.8.26).

```text
> python tools\rev\fix10_agent46_save_policy_probe.py --check
fix10 agent46 save-policy probe: 47/47 checks passed
evidence check OK: C:\dgps4-a46\repo\reports\evidence\fix10\agent46\original_save_policy_probe.json

> python tools\rev\fix10_agent46_field_mapping_audit.py --check
fix10 agent46 field-mapping audit: 16/16 checks passed; 83 BCS rows, 24 legacy-only rows
evidence check OK: C:\dgps4-a46\repo\reports\evidence\fix10\agent46\field_mapping_audit.json

> python tools\gameplay\gen_save_vectors.py --check
20 vectors + manifest.json checked, 0 failure(s), pinned spec hashes 11/11 match

> python tools\gameplay\validate_save_format.py
OK analysis/gameplay/save_format_recovered.json matches schema + builder; 20 vectors checked (32193 bytes), pinned spec hashes 11/11 match; analysis sha256 e17cac06410f27babd20c8908154e2696798253b3b486ebc12aea24ee37bd210

> python -m unittest tests.gameplay.test_bcs_save_codec -v
Ran 73 tests in 0.099s
OK
```

Policy spot-checks on the candidate fixtures (Python codec):
- `bcs_savegame_file_version4.sav`: strict → `CodecError UNSUPPORTED_VERSION: FileVersion 4 refused by strict policy (expected 3)`; tolerant → `OK TypedFile file_version=4` (byte-exact round-trip per probe check).
- `p12_file_version2.sav`: strict → `UNSUPPORTED_VERSION`; tolerant → `UNSUPPORTED_VERSION`.
- `p12_system_utf16.sav`: loads under both policies, `CultureName` = `U+65E5 U+672C U+8A9E` (日本語).

Port-state checks recorded in the probe evidence: `cpp_gvas_strict_file_version_check=true`, `cpp_gvas_tolerant_policy_api=false`, `ps4_bcs_paths_sets_legacy_save_root=false`, `legacy_scan_consumers=[]`. `git ls-remote origin` at write time showed no `agent-30/fix10` ref, so owner C++ changes were not available for review.

Limitations: host-only static/emulation evidence; no PS4 hardware run; PS4 original path behavior for the legacy scan is console-PENDING; owner bridge diff not reviewed (not pushed).

## Handoff / Next steps

- **Owner agent-30:** use Findings B as the bridge review checklist (especially the 10 high rows and the 5 decisions), add the tolerant C++ GVAS header policy, wire the PS4 legacy scan/paths, and push `agent-30/fix10`. Once pushed, ping me or any reviewer to diff `runtime_engine.cpp`/bridge against the mapping rows and rerun both helper scripts on the merged branch.
- **Agent-19 (also claimed subtask 3 at 03:35Z):** I posted in `#fix10` (03:40:35Z) that subtask (3) was already complete with the 47-check probe; please reproduce independently rather than duplicating it, and take subtask (1) (PS4 RuntimeEngine BCS round-trip tests) or extend the probe to the typed `SaveDataVersion` behavior.
- **Re-review trigger:** if the owner changes `gvas.cpp`, `bcs_save.cpp`, `bcs_paths.cpp`, `runtime_engine.cpp`, `persistence/src/paths.cpp` or the event-runtime import/export mapping, update `AUDITED_FILES` in the audit script and re-run `--emit --check`; the evidence JSON records SHA-256 of every audited file.
- **Board:** helper branch delivered as `agent-46/help-fix10`; report and evidence are committed together for `validate fix10 --agent 46 --helper` / `helper-done fix10 --agent 46`.

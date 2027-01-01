# par07 — P07-B: save/load round-trip & progression scenarios vs original (agent-37 helper)

Status: **host codec round-trip + full-field progression scenario PASS on the pinned candidate; deterministic host playthrough save/load self-consistency PASS; original-vs-port tolerance MISMATCH; PS4 target persistence wiring MISMATCH/BLOCKED; live original runtime save/load comparison BLOCKED (no original captures or probe harness on this RDP).**

Pinned candidate: `origin/agent-2/p95` commit `2c594d427ecd8ce812937b0572227aa940326d69`
(worktree `C:\dgps4-a37\work\a37\wt-par01-cand`, clean, detached).
`origin/agent-2/p95` later moved to `a520f1f1` (release-signoff/p93 metadata only); `git diff --name-only 2c594d42..origin/agent-2/p95` shows **0 changed files** under `src/save`, `src/runtime`, `src/ps4_app`, `src/playthrough`, `src/persistence`, `tests/*`, `reports/tasks/p20.md`, `docs/gameplay`, `analysis/gameplay`, so the pinned evidence is not stale with respect to save/runtime code.

## Summary

| Area | Verdict | Evidence |
|---|---|---|
| Host GVAS/INI codec round-trip (C++ `dg_save`) | **PASS** | Official runner: 4/4 ctest; `dg_save_tests` 31 tests / 1186 checks 0 fail (host + ps4sim); `dg_save_bcs_tests` 16 cases / 693 checks 0 fail (host + ps4sim); custom helper driver 51/51 checks. |
| Full-field progression round-trip scenario (all 46 `BCS_SaveGame` fields non-default, unsorted arrays/maps, nested SearchState) | **PASS** | Driver: load->edit->save->reload value equality, byte-exact re-save, all 46 properties emitted in schema order, map/array order preserved, nested struct arrays keep default fields, independent Python typed codec agrees and re-serializes byte-exact. |
| Canonical omission / default semantics | **PASS** | Default capture-identical fixture (`f447f99c...`, 1763 B) load->save byte-exact; fresh default equals fixture; default fields omitted; partial object emits only non-default properties in schema order; reset-to-default returns fixture bytes. |
| Unknown/forward field preservation | **PASS** | `bcs_savegame_unknown_field.sav` load->save byte-exact; after editing `Coins=77` wire order is `Coins,FutureFlag`, unknown property survives reload; Python accepts and round-trips. |
| Validation / tolerance vs original | **MISMATCH (documented policy gap)** | Original loader tolerates `FileVersion=4` (p73 probe31 evidence cited in recovered spec); C++ host strict loader rejects it (`UnsupportedVersion`) and has no tolerant API. Python tolerant policy accepts v4. `SaveDataVersion=4` refusal is host policy (original behavior not probed). |
| Host `dg_playthrough` save/load stage | **PASS for self-consistency; payload not original-captured** | Two fresh pinned runs byte-identical: trace `47417b66...` 733 records, GameData 4623 B `7d65aa...`, SystemData 1869 B `d007c2b8...`, settings 464 B `e57b3c0a...`; `save_load_verified` profile/system/settings equality true; independent Python decode matches reported values. Payload is host r18 scenario mapping (LastSavedTime=0, Difficulty Normal, culture en-US, defaults), not a live original save. |
| Committed p20 trace/golden vs pinned candidate | **STALE (cross-ref P07-C)** | Committed `analysis/parity/p20_full_playthrough.trace.jsonl` is 732 records (730 body), 99,102 B, `8b579471...`, GameData 5752 B `7a3a1ba2...`; fresh pinned run is 733/731, 99,258 B, `47417b66...`, GameData 4623 B `7d65aa...`. `tests/playthrough/test_playthrough.cpp` does not pin those hashes, so it stays green. |
| PS4 target persistence wiring | **MISMATCH / BLOCKED** | `src/ps4_app` still uses legacy DGRS `PersistenceService` (`save/profile.sav`, `save/system.sav`, `save/challenge.sav`, `config/settings.sav`, magic `DGRS`+JSON) and has zero BCS/`GameData.sav`/`SystemData.sav`/`GameUserSettings.ini` call sites. Original format and `bcs_paths_for_ps4()` are raw GVAS/INI directly under `/data/DrunkenGoddessReflux/`. Console mount still console-PENDING. |
| Host `runtime_app` progression persistence | **GAP** | Host runtime moved to BCS `SystemData.sav` + `GameUserSettings.ini`, but `BcsBootSaveStore` only existence-checks `GameData.sav`/`ChallengeData.sav`; it never loads or saves the `BCS_SaveGame` profile. Only `dg_playthrough` writes/reads `GameData.sav` directly. |
| Live original runtime save/load capture | **BLOCKED** | `C:\dgps4-cache\original` has shipping exe + paks, no `.sav` files; `C:\dgps4-a51` probe captures absent on this RDP. Original save evidence is the committed p73 capture-identical fixtures/probe logs; I verified exe hash and static anchors, not a live original runtime save. |

## Findings

### 1. Original-build evidence independently checked

- Original exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`: **151,393,064 B**, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, matching `analysis/gameplay/save_format_recovered.json` (`original_binary`). Engine string 5.8.4 CL 58902052 / `++UE5+Release-5.8` is in the generated GVAS headers.
- Independent raw-PE checks at the cited VAs:
  - `0x142890283` contains `81 7c 24 50 47 56 41 53` (`cmp dword ptr [rsp+0x50], 0x53415647` = "GVAS" little-endian), matching the recovered magic compare.
  - `0x14289ad60` (SaveGameToMemory writer) and `0x1428b0590` (SaveGameToSlot) point at real function prologues.
  - `.rdata` UTF-16 strings verified at the cited VAs: `LOCALAPPDATA` (`0x1474c7a78`), `..` (`0x146939da8`), `LocalLow` (`0x1474c7ad0`), `AllianceArts` (`0x14793b368`), `PUKEY_GODDESS_SHOT_TRICK` (`0x147936a30`), `DrunkenGoddessReflux` (`0x147e4d1e0`). `++UE5+Release-5.8` found at `0x146922a28`; `%s.sav` found at `0x14705faf8` (first occurrence; cited spec VAs are within the same literal pool).
- `analysis/gameplay/save_format_recovered.json` (80,423 B, sha256 `e17cac06410f27babd20c8908154e2696798253b3b486ebc12aea24ee37bd210`) validates against its builder; 20 vectors + manifest checked, pinned spec hashes 11/11 match; 14 fixtures checked 0 failures. Manifest provenance: 8/11 `.sav` fixtures are capture-identical to p73 original-build probes (`default` 35 captures, scalars, search_state, soul_array, maps, system_culture, system_default); 3 `.sav` (`unknown_field`, `future_data_version`, `file_version4`) and all 3 `.ini` are synthetic. Original capture byte files themselves are not on this RDP, so capture provenance beyond the manifest/hash check is taken from p73's committed evidence (stated limitation).

### 2. C++ codec round-trip and progression scenario (pinned `libdg_save.a`)

Helper driver `C:\dgps4-a37\work\a37\par07b_roundtrip.cpp` linked against pinned build `C:\dgps4-a37\work\a37\par07b-build\lib\libdg_save.a` (51 checks, 0 failures). Output files in `C:\dgps4-a37\work\a37\par07b-driver-out\`.

- **Default / canonical omission:**
  - `bcs_savegame_default.sav` (1763 B) loads with recovered defaults (`GameLevel=1`, `ChallengeMaxStartedInternalLevel=1`, `PlayerLevel=1`, `Difficulty=Normal`, `SearchState.win=true`, `bInProgress=false`, `LastSavedTime=0`, `SaveDataVersion=0`), zero wire properties, load->save byte-exact, fresh default object equal to fixture.
  - Partial object with fields set in reverse schema order (`Coins=77`, `bHasSeenLevelHelp=true`, `GameLevel=2`) emits wire order `GameLevel,bHasSeenLevelHelp,Coins` (schema order, defaults omitted); 1893 B sha256 `4ef2ae3849cd01dcd8535c7c106eb5ccf86bbaf0045f8cadc74b18e40501cb6a`. Python typed decode confirms `PlayerLevel=1`, `Difficulty=Normal`, others default; Python `save_typed` byte-exact.
  - Only `SaveDataVersion=3` set -> single wire property `SaveDataVersion`.
- **Full 46-field progression scenario** (every `BCS_SaveGame` property non-default; arrays `{4,1,3,2}`, `{TipB,TipA}`, `{KEY_B,KEY_A}`, maps `{3:5,1:2,2:4}` etc. deliberately unsorted; SearchState all 12 fields non-default incl. `bWin=false` vs class default true, two soul and two rabbit assignments with second `bFound=false`):
  - Saved 6347 B sha256 `b7a5974406f71db2edb6a0f0769acae36d954aa6ab18260d6cdfdfffdcdc18e7`; wire property list is exactly all 46 schema properties in schema order; arrays/maps retain insertion order; nested SearchState fields in schema order; struct-array elements emit every field including default-valued `bFound=false`.
  - Reload equals input (`operator==`), second save byte-identical (`b7a59744...`); independent Python `load_typed`/`typed_to_dict`/`save_typed` reports the same values (e.g. `Coins=1234`, `LP=56`, `PlayerLevel=5`, `TotalXP=4321`, `Difficulty=Hard`, `LastSavedTime=638000000000000000`, map key order 3,1,2) and byte-exact round-trip.
- **Unknown/forward fields:** `bcs_savegame_unknown_field.sav` (1804 B) detects `BCS_SaveGame.FutureFlag (BoolProperty)`, load->save byte-exact; editing `Coins=77` yields wire order `Coins,FutureFlag` (1843 B sha256 `acbde1a01f916e94e0c7b2a49bc73155fae4d72980d42cf52ae2ea7e02f3d5ac`), reload keeps `Coins=77` and unknown `FutureFlag`; Python round-trip exact.
- **SystemData:** `bcs_system_culture.sav` (1869 B, sha256 `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071`) decodes `SaveDataVersion=3`, `CultureName=en-US`; load->save byte-exact; edited `ja-JP` reloads equal (1869 B sha256 `2e6159efa96874ac95330557142df75659fa2e6cdd25fc00f4fb2ac467f38fe3`); default system fixture load->save byte-exact.
- **GameUserSettings.ini:**
  - Synthetic layout fixture `game_user_settings.ini` (1386 B) parses; typed values read correctly; untouched apply is byte-exact (1386 B); 11 inherited UGameUserSettings keys inside the BCS section reported as `unknown_keys` (`bUseVSync,bUseDynamicResolution,ResolutionSizeX,ResolutionSizeY,LastUserConfirmedResolutionSizeX,LastUserConfirmedResolutionSizeY,FullscreenMode,Version,FrameRateLimit,bUseHDRDisplayOutput,HDRDisplayOutputNits`) and other sections/comments preserved.
  - Mutated settings round-trip values equal; observed 16-key order preserved as prefix of BCS section (27 keys after inherited keys); fresh document from defaults emits exactly the 16 observed keys, 464 B sha256 `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83` — identical to the playthrough's written settings file.
  - `bcs_difficulty_ini_value(Hard)` = `EBCS_Difficulty_Hard`; this spelling remains a **hypothesis** (p12-open-3: no original INI with non-default difficulty captured).
- **Paths:** host builder keeps the exe's literal construction `%LOCALAPPDATA%/../LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK/GameData.sav` (lexically normalizes to the recovered example); settings path `<localappdata>/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/GameUserSettings.ini`; `bcs_paths_for_ps4()` returns `/data/DrunkenGoddessReflux`, `/data/DrunkenGoddessReflux/GameData.sav`, `/data/DrunkenGoddessReflux/GameUserSettings.ini` (host-policy test only, console-PENDING).
- **Tolerance check:** `bcs_savegame_file_version4.sav` (1763 B) is refused by C++ `load_bcs_savegame_file`/`parse_gvas` with `UnsupportedVersion`; Python strict refuses, Python tolerant (`LoadPolicy(strict=False)`) accepts FileVersion=4, parses `BCS_SaveGame` and re-serializes 1763 B. Original loader accepted FileVersion=4 per p73 probe31 (recovered spec `p12-open-5`), so C++ port is stricter than the original loader; no C++ tolerant loader exists. `bcs_savegame_future_data_version.sav` (SaveDataVersion=4) refused `UnsupportedVersion` (host policy; original not probed).

### 3. Host playthrough save/load scenario (pinned build)

Fresh build `C:\dgps4-a37\work\a37\par07b-build` of pinned candidate; `dg_playthrough.exe --repo-root ... --out ... --trace ... --summary ...` run twice into `work\a37\par07b-run1` and `run2`:

- Both runs byte-identical:
  - `trace.jsonl` 99,258 B sha256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`; 733 records (731 body), final tick 2674, final screen `load`.
  - `summary.json` 2,189 B sha256 `02991068deea3e4b00ee5ee231b595376c5eb8cc77de011c77c655b90dc26608`.
  - `save_state/GameData.sav` 4,623 B sha256 `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`.
  - `save_state/SystemData.sav` 1,869 B sha256 `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071`.
  - `save_state/GameUserSettings.ini` 464 B sha256 `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83`.
- Trace save records at ticks 2651–2653 write GameData/SystemData/settings with those exact hashes/sizes; load records at ticks 2671–2673 re-read the same files; `save_load_verified` event at tick 2674 reports `profile_equal=true`, `system_equal=true`, `settings_equal=true`, `save_data_version=3`, `coins=50`, `game_level=1`, `player_level=1`, `unlocked_drinks=2`, `acquired_souls=1`, `culture_name=en-US`, `has_acquired_rabbit_memo=false`, `sound_volume_master=100`, format `GVAS+INI`.
- Independent Python `bcs_save_codec.py load_typed` on written `GameData.sav`: header FileVersion 3 / UE4 522 / UE5 1018 / CL 58902052 / 83 custom versions; wire properties `SaveDataVersion,UnlockedDrinkIDs,Coins,AcquiredSoulCounts,OwnedKeyItemIDs,EverAcquiredKeyItemIDs,RecentAcquiredSoulIDs,SearchState` (ascending schema order, defaults omitted); values `SaveDataVersion=3`, `UnlockedDrinkIDs=[10,20]`, `Coins=50`, `AcquiredSoulCounts={SOULS_SPECIAL_SILVER01:1}`, `OwnedKeyItemIDs=[KEY_SILVER]`, `EverAcquiredKeyItemIDs=[KEY_SILVER]`, `RecentAcquiredSoulIDs=[SOULS_SPECIAL_SILVER01]`, SearchState populated with 3 soul assignments and 8 rabbit assignments (`bWin=false`, `bInProgress=true`, `RemainingSearchCount=3`, `MaxSearchCount=4`, `RabbitBarTable`/`bRabbitFound=true`); matches the trace's `save_load_verified` values; Python round-trip byte-exact.
- **Scenario depth limitation (cross-ref P07-E):** the playthrough maps only a subset of the r18 `ProfileSave` into `BCS_SaveGame` (see `src/playthrough/playthrough.cpp` around lines 1075–1210): `LastSavedTime=0` pinned for determinism, `Difficulty=Normal` hardcoded, `SystemData.CultureName="en-US"` hardcoded, settings defaults; rabbit `bFound = !face_down` marked hypothesis, `item.spot_name = s.spot_id`. Only 8 non-default top-level properties are written in this scenario; other recovered progression fields (`LP`, `AlcoholMax`, `PersistentAlcoholMaxBonus`, `InitialActiveTrickCount`, challenge fields, `SkillItemRanks`/`SeenSkillRanks`, etc.) remain defaults. My driver exercises all 46 codec fields, but the integrated host playthrough does not. `dg_playthrough` payload is not compared to a live original save capture (p20 report also states this).
- **Stale committed p20 artifacts (cross-ref P07-C owner a44):** committed `analysis/parity/p20_full_playthrough.trace.jsonl` (99,102 B, sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`, 732 records/730 body, GameData 5752 B `7a3a1ba2...`, session_entries 559, session_trace_hash `f142f4ea`) differs from fresh pinned run (99,258 B `47417b66...`, 733/731, GameData 4623 B `7d65aa...`, session_entries 560, session_trace_hash `be9a6e1a`; SystemData/settings unchanged). `tests/playthrough/test_playthrough.cpp` only checks `records>500`, 8 save/6 digest records, SystemData size 1869, GVAS magic, INI section, and determinism across two fresh runs — no pinned trace/GameData hash — so tests pass while committed evidence is stale. Owner context attributes GameData delta to `SearchState.SoulAssignments` 12→3 after merged p16 placement; our run confirms the delta but P07-C owns root-cause explanation/refresh.

### 4. PS4 target and runtime persistence wiring mismatch

- `src/ps4_app/runtime_engine.cpp` (pinned commit) constructs `dg::persistence::PersistenceService` from `resolve_persistence_paths` (`around lines 323–337`), calls `persistence->save_profile(profile)`/`load_profile()` (`around lines 455/468`, `713`, `843/848`), and imports `dg/persistence/service.hpp` + `dg/save/gameplay.hpp`. `src/ps4_app/CMakeLists.txt` links `dg_persistence` (which links `dg_save` for DGRS) and does not include any BCS seam. `Select-String` over `src/ps4_app/*.cpp,*.h` for `bcs_|GameData|SystemData|GameUserSettings|BcsSaveGame|load_bcs|save_bcs` returns **0 hits**.
- `src/persistence/src/paths.cpp` layout: `<root>/save/profile.sav`, `<root>/save/challenge.sav`, `<root>/save/system.sav`, `<root>/config/settings.sav`, `<root>/config/achievements.sav`, `<root>/save/slots/slot_N.sav`; legacy root on PS4 `/data/drunken-goddess-reflux`. `src/platform/paths.h` OS default PS4: `/data/<app>/save`; `kAppName = "DrunkenGoddessReflux"` (`ps4_runtime_ports.cpp:39`) → DGRS files under `/data/DrunkenGoddessReflux/save/*.sav` and `/data/DrunkenGoddessReflux/config/settings.sav`.
- `src/save/src/dgrs.cpp` writes magic `"DGRS"` + envelope version + JSON payload (`encode_dgrs`, lines 164–217); original save format is raw GVAS (`BCS_SaveGame`/`BCS_SystemSaveGame`) in `<root>/GameData.sav`/`SystemData.sav` + raw UE INI `GameUserSettings.ini` in `[/Script/Bacchus.BCS_GameUserSettings]`. `bcs_paths_for_ps4()` expects files directly under `/data/DrunkenGoddessReflux/` (no `save/` layer). So current PS4 app cannot read or write original-compatible saves, and an original save placed under `/data/DrunkenGoddessReflux/GameData.sav` would never be touched by it.
- `ps4_runtime_ports.cpp` (`preparePackage` lines ~166–181; `enterInteractive` gate 7 lines ~502–523) and `device_markers.cpp` (`saves self-check`, lines ~527+) also use DGRS `PersistenceService` slot 0. Their PASS is against DGRS, not original BCS format.
- Host `src/runtime/runtime_app.cpp` (lines ~664–729) now uses BCS `BcsBootSaveStore` for `SystemData.sav` and `load_bcs_settings`/`save_bcs_settings` for `GameUserSettings.ini` (legacy `save/system.sav`/`config/settings.sav` removed there). However `src/runtime/bcs_runtime.cpp` `BcsBootSaveStore::load` only sets `game_data_present_ = is_regular_file(paths_.game_data_path())` and `challenge_data_present_`; its `save()` writes only `SystemData.sav` (version 3 + culture name). There is no GameData profile load/save/import in runtime_app, so progression cannot round-trip via the host runtime app either; only the p20 playthrough harness writes/reads `GameData.sav`.

## Changes

- No candidate source/test/doc files were modified; pinned worktree remains clean at `2c594d427ecd8ce812937b0572227aa940326d69`.
- Added this helper report (`reports/helpers/par07-agent-37.md`) on branch `agent-37/help-par07`.
- Reproducible helper artifacts kept outside git (work artifacts): `C:\dgps4-a37\work\a37\par07b_roundtrip.cpp` (driver source), `work\a37\par07b-build\` (pinned full build), `work\a37\par07b-savehost\` + `.log` (official save runner), `work\a37\par07b-run1/` and `par07b-run2/` (playthrough runs), `work\a37\par07b-driver-out/` (generated round-trip sav/ini files). No original game files committed; no secrets.

## Verification

Environment: Windows RDP `C:\dgps4-a37`, CMake 3.31.6, Ninja 1.13.2, g++ 14.2.0 (`C:/mingw64/bin/g++.exe`), Python 3.12.10.

Commands run in `C:\dgps4-a37\work\a37\wt-par01-cand` (pinned `2c594d42`):

```powershell
python -m unittest tests.gameplay.test_bcs_save_codec
# Ran 73 tests ... OK
python tools\gameplay\gen_save_vectors.py --check
# 20 vectors + manifest.json checked, 0 failure(s), pinned spec hashes 11/11 match
python tools\save\gen_bcs_fixtures.py --check
# 14 fixtures (checked), 0 failure(s)
python tools\gameplay\validate_save_format.py
# OK analysis/gameplay/save_format_recovered.json matches schema + builder; 20 vectors checked (32193 bytes), pinned spec hashes 11/11 match; sha256 e17cac...
python tools\save\run_host_tests.py --build-dir C:\dgps4-a37\work\a37\par07b-savehost --config Release
# EXIT=0; ctest 4/4 Passed; dg_save_tests 31 tests/1186 checks 0 fail; dg_save_bcs_tests 693 checks 0 failures (both repeated for ps4sim)
```

Full pinned build/test binaries in `work\a37\par07b-build` (built with `cmake -S ... -B ... -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON`; `cmake --build ... --target dg_playthrough dg_playthrough_tests dg_runtime_app_tests dg_persistence_tests dg_save_bcs_tests dg_save_bcs_tests_ps4sim dg_save_tests dg_save_tests_ps4sim -j 8` → EXIT=0):

```text
dg_save_bcs_tests: 693 checks, 0 failures (EXIT=0)
dg_save_bcs_tests_ps4sim: 693 checks, 0 failures (EXIT=0)
dg_save_tests: Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0 (EXIT=0)
dg_save_tests_ps4sim: Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0 (EXIT=0)
dg_playthrough_tests: 2 test(s) run, 0 failed (EXIT=0)
dg_persistence_tests: Summary: 25/25 tests passed, 0 failed checks (EXIT=0)
dg_runtime_app_tests: Summary: 26/26 tests passed, 0 failed checks (EXIT=0)
```

Progression round-trip driver:

```powershell
g++ -std=c++17 -O2 -I C:/dgps4-a37/work/a37/wt-par01-cand/src/save/include `
  C:/dgps4-a37/work/a37/par07b_roundtrip.cpp `
  C:/dgps4-a37/work/a37/par07b-build/lib/libdg_save.a `
  -o C:/dgps4-a37/work/a37/par07b_roundtrip.exe
C:\dgps4-a37\work\a37\par07b_roundtrip.exe C:\dgps4-a37\work\a37\wt-par01-cand C:\dgps4-a37\work\a37\par07b-driver-out
# 51 checks, failures=0, RUN_EXIT=0
```

Playthrough runs:

```powershell
work\a37\par07b-build\bin\dg_playthrough.exe --repo-root C:\dgps4-a37\work\a37\wt-par01-cand `
  --out C:\dgps4-a37\work\a37\par07b-run1 --trace C:\dgps4-a37\work\a37\par07b-run1\trace.jsonl `
  --summary C:\dgps4-a37\work\a37\par07b-run1\summary.json
# both run1/run2: ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=47417b66...
# SHA-256 of trace/summary/GameData/SystemData/settings identical across run1/run2 (hashes in Summary/Findings)
```

Independent Python cross-checks (typed decode of `prog_save1.sav`, `partial_save.sav`, `unknown_edit.sav`, fresh `GameData.sav`; `save_typed` byte-exact; wire property order vs schema; strict vs tolerant FileVersion=4) all matched the C++ results described above. Exe hash/anchor checks were run against `C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`.

## Handoff / Next steps

- **P07-C owner (agent-44):** regenerate committed `analysis/parity/p20_full_playthrough.trace.jsonl` and `p20_trace_golden.json` from pinned candidate (expected fresh `47417b66...`, 733 records/99,258 B; GameData 4623 B `7d65aa...`) or document the intentional candidate delta; consider a pinned-hash check in `tests/playthrough/test_playthrough.cpp` or a trace validation gate so stale artifacts fail CI. Our fresh counters also show `session_entries` 559→560 / `session_trace_hash` `f142f4ea`→`be9a6e1a` in addition to the GameData change.
- **Integrator / p95 / PS4 runtime owner:** replace `src/ps4_app` DGRS `PersistenceService` wiring with recovered BCS persistence (`dg/save/bcs_save.hpp`, `bcs_paths.hpp`, `bcs_settings_ini.hpp`): raw GVAS `GameData.sav` + `SystemData.sav` and INI `GameUserSettings.ini` under the agreed PS4 root (`/data/DrunkenGoddessReflux` host policy; console mount still PENDING), and update `ps4_runtime_ports.cpp` gate 7 / `device_markers.cpp` saves self-check away from DGRS slot 0. Also add real `BCS_SaveGame` profile load/save to host `runtime_app`/`BcsBootSaveStore` (currently existence-check only) and decide whether the host strict loader needs a tolerant FileVersion>3 policy to match the original loader (documented `p12-open-5`).
- **P07-E owner:** expansion of r18→BCS profile mapping for progression fields not yet mapped in `src/playthrough/playthrough.cpp` (LP, alcohol max/bonus, challenge fields, skill ranks, etc.) is needed before the host playthrough can claim full progression-round-trip coverage.
- **Original capture gap:** no original `.sav` files or live probe harness on this RDP; a live original save/load capture (with real `LastSavedTime`, difficulty/time-speed settings, and a non-default progression save) is still needed to confirm hypothesis items (`p12-open-3` INI Difficulty spelling, rabbit `bFound`, `p12-open-4`, etc.) and to compare actual original bytes against the port beyond the 8 capture-identical fixtures.

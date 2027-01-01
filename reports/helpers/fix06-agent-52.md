# fix06 — helper verification (agent-52)

## Summary

Independent helper verification of owner agent-28's `fix06` tree
(`22cdb8c84696256e855a4f49a8539983e8848fa5`, owner report `reports/tasks/fix06.md`)
on branch `agent-52/help-fix06`.

Delivered on the helper branch:

1. **Real PS4 ELF-level closure proof** with the Orbis toolchain (OpenOrbis
   PS4Toolchain + LLVM clang 20.1.8): full build 318/318 targets, then an
   incremental rebuild after the U11 fix; ELF `drunken_goddess` 7,895,640 bytes
   sha256 `3561be344c6359d927c3531f407132aca73f084d4656bee4935ff87056b293d0`,
   **0 forbidden mock/memory/synthetic symbols**. The owner report noted that no
   PS4 ELF was produced or run locally; this closes that build-level gap (GNM
   OFF, see limitations).
2. **Independent host build + full ctest**: 198/198 passed on the final helper
   tree (and 198/198 on the owner tree), plus `dg_ps4_runtime_engine_tests`
   PASS; closure-tool unit tests 21/21 and 47/47 PASS.
3. **Independent EventScript execution and original-artifact evidence**: real
   recovered entry scripts run in the shared-state harness (2/2 finished, 0
   faults, 217 events, 310 commands, 0 unknown); original exe/UTOC/cooked
   manifest evidence rechecked for the entry scripts and main-game rules.
4. **Fixed a confirmed U11 recovered-rule discrepancy** (`27c02804`): the p06
   oracle/vectors modeled `HasEscapeSpecialSoul 0x144d91a70` as an OR over
   `{field_34, soul_ids}` entries, while raw exe disassembly proves an
   all-entries AND loop with one qword key per entry (`obj+0x34`) and
   `IsSoulAcquired 0x144e2ea20`. Oracle, vectors, direct tests, recovered
   dossier JSON/Markdown, p16 conformance constant/extra vectors, and the
   cleanroom inventory pin were updated together; all affected tests pass.

Honest scope limits: PS4 build is `-DDG_RENDER_PS4_GNM=OFF` (no OpenGNM on this
RDP) and there is no PS4 hardware run; residual unresolved mechanics remain
**35** (search 10, scoring 9, bar 16), unchanged from the owner report.

Evidence JSON: `reports/evidence/fix06/agent52/ps4_elf_verification.json`.

## Findings

### PS4 build and ELF closure

- Toolchain: OpenOrbis `PS4Toolchain` extracted from
  `work\openorbis\toolchain-llvm-18.tar.gz` (158,688,666 bytes; CHANGELOG
  latest entry v0.5.2); LLVM `clang version 20.1.8` (target
  x86_64-pc-windows-msvc).
- Configure: CMake/Ninja, Release, toolchain
  `cmake/toolchains/ps4.cmake`, `-DDG_RENDER_PS4_GNM=OFF`.
- Full build on owner tree `22cdb8c8`: **318/318** targets, 0 errors, 8
  unused-symbol warnings only, stderr 0 bytes. Incremental rebuild after
  helper commit `27c02804`: `[1/3] search_collection.cpp.obj`,
  `[2/3] libdg_search_collection.a`, `[3/3] bin\drunken_goddess`, rc 0.
- ELF: `elf64-x86-64`, `_start` 0xb9b98, `main` 0x20, DT_NEEDED
  `libkernel.so`, `libScePad.so`, `libSceAudioOut.so`, `libSceUserService.so`,
  `libSceVideoOut.so`, `libSceGnmDriver.so`; `llvm-nm` 16,810 defined lines /
  113 undefined lines with 49 `sce*` undefined imports.
- Symbol scan across all 13 built PS4 binaries with `llvm-nm -C`:
  `MemoryScriptRunner`, `MemoryProgressService`, `MemoryPresentationService`,
  `MemorySearchModeService`, `MemoryMapNavigationService`,
  `MemoryGameMenuService`, `MemoryBootAssetSource`, `MemoryBootSaveStore`,
  `MemoryBootMediaPlayer`, `SyntheticBootMediaPlayer`, `MockConditionProvider`,
  `build_synthetic_screen`, `load_synthetic_screen`,
  `ScreenRuntime::load_synthetic`, `run_full_round_scenario`,
  `SyntheticBuilder`, `MainGameSession` -> **0 defined / 0 undefined** in
  `drunken_goddess` and every other PS4 binary. `dg::boot_harness::` appears
  only in the separate `dg_boot_harness_cli` dev binary (outside the
  `drunken_goddess` link closure; verified by the agent-59 closure audit).
- `dg::ps4app::RuntimeEngine::Impl::launch_gameplay` at `0xbfb90` (size
  `0x167d`, 107 calls) calls `RuntimeAdapter::run_script` at `0xbfe34 ->
  0x255050`, `apply_ui_scenario` at `0xbfc1b -> 0xc57d0`,
  `RuntimeStateTelemetry::enter` at `0xbfbe7 -> 0xd7f10`; 0 forbidden call
  names in its body. Entry script constants and
  `analysis/gameplay/story_bundle.json` / error string are embedded.

### Closure checks against the real ELF

- `tools/ps4/fix06/ps4_gameplay_path_check.py` (owner tool + unit tests):
  `cmake_ps4_define PASS`, `ps4_gameplay_entry PASS`, `ps4_guard_scan PASS
  files=565 host_only_skipped=47 violations=0`, `elf_symbols PASS defined=17240
  forbidden=0`, `RESULT PASS`. Tests: 21/21 OK.
- `tools/ps4/fix06/audit_fix06_ps4_closure.py` (agent-59): `PASS`, closure 34
  targets / 124 sources (124 C/C++), host-only targets outside closure True,
  ELF symbols 17,353, blocking 0. Tests: 47/47 OK.
- `scripts/ps4/ci/fix06_ps4_closure_gate.sh` wrapper: runs the 47 audit unit
  tests then `fix06 PS4 closure/no-mock audit PASS` on the ELF and writes
  `fix06-ps4-closure-audit.json/md` (32,792 / 2,089 bytes). All three checks
  pass on the helper-tree ELF (`3561be34...`); they also passed on the
  owner-tree ELF (`d3f1eba8...`) before the U11 text-only rebuild.

### Host build and recovered runtime

- `ctest --test-dir work\fix06_a52\build -j 4 --output-on-failure`:
  **100% tests passed, 0 failed out of 198** (18.02 s on helper tree; 198/198
  on owner tree as well). `dg_ps4_runtime_engine_tests.exe`: PASS.
- `dg_eventscript_harness.exe` with `--shared-state` on
  `/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_00` and
  `/Game/Bacchus/EventScript/Battle/CS_Battle_Start`:
  `OK scripts=2 finished=2 faulted=0 events=217 diagnostics=0 commands=310
  unknown=0 records_sha256=14d2366b6087bac0347ca8ed8b12299f6c9fc865cda637148448ff9c21d477c9
  suite_trace_hash=49f2d065e92f7d31` (220 trace records, identical on owner
  and helper trees).
- Original artifact evidence: original exe 151,393,064 bytes sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image
  base `0x140000000`. UTOC ASCII hits: `CS_Battle_Start` 0x9978e,
  `CS_EVENT_000_00` 0x7f035, `GA_MainGameState_Start` 0xa1f70; exe UTF-16
  markers `BCS_MainGameSubsystem` (0x78ea042/0x7915060) and
  `BCS_ChobiCommand_StartMainGame` (0x78843a2/0x788e180). Cooked export
  manifest records both entry scripts as `CBS_ScriptAsset`
  (`CS_Battle_Start`: 39 exports, json sha256 `4beb4ac5...`; `CS_EVENT_000_00`:
  77 exports, json sha256 `a9961518...`).
- Residual unresolved tables on the tree: search `resolved_mechanics()` 21
  entries, `unresolved_mechanics()` 10 (`U01,U02,U05,U07,U08,U11,U12,U18,U19,U21`);
  scoring 9 (`U10-U14,U16,U17,U19,U20`); bar_rules 16; total **35** (owner
  report 46 -> 35). Scoring U10-U20 (agent-17) and bar rows are not reduced
  here.

### U11 `has_escape_special_soul` divergence and fix (`27c02804`)

- Exe disassembly (`HasEscapeSpecialSoul 0x144d91a70`): loop 1
  `0x144d91b60-0x144d91bd3` reads count `dword[subsystem+0x240]` (empty ->
  false), entries `+0x238` stride `0x28`, and requires every entry to resolve
  (`0x1414ae5b0`, retry `0x1414d5a90`), match class descriptor `0x144d063e0`
  and carry nonzero `qword[obj+0x34]`; loop 2 `0x144d91bf0-0x144d91c3e`
  requires every entry key `obj+0x34` to pass `IsSoulAcquired 0x144e2ea20`
  (map at `+0x78`; missing/negative/zero -> false, true iff count > 0). All
  entries AND.
- Old oracle modeled OR over `{field_34 bool, soul_ids list}` and returned
  true on the first complete entry; vector `U11_escape_all_acquired` had a
  `field_34: 0` entry and expected true, contradicting the exe.
- Fix: oracle now uses entries `{resolved, class_ok, soul_key_34}` and an
  acquired count map accepting int/str keys; 3 escape vectors rewritten
  (`U11_escape_all_acquired` expected true; `U11_escape_partial` false;
  `U11_escape_unresolved_entry` replaces `U11_escape_zero_field`, false);
  U11 remains 5 vectors and total remains 311. Regenerated vectors: 118,624
  bytes sha256
  `bdecaa6420c4246b3f6e1e15183ec2ef7aa2405e1d28ef74513294cbae7c1a88`.
- Direct `test_u11_recall_escape` covers exe-shaped positives and negatives:
  empty list, missing key, zero count, negative count, unresolved, class
  mismatch, key 0, and missing explicit fields.
- Dependent pins updated: `tests/gameplay/test_p06_search_rules.py`
  `VECTORS_SHA256`; `tools/gameplay/p16_agent51_search_conformance.py`
  `P06_DISK_SHA256` and deterministic
  `analysis/gameplay/p16_agent51_extra_vectors.json` regenerated (131,689
  bytes sha256 `128168648d714f39b856e210bba8888a146c5c6d953ae3ac75801074b36a2b0e`);
  `analysis/gameplay/search_rules_recovered.json` U11 rule text; docs
  `search_rules_recovered.md`, `p16_agent51_search_conformance.md`,
  `p16_agent57_cleanroom_audit.md`; cleanroom inventory
  `recovered_sources` pin for `search_rules_recovered.json` (82,924 bytes,
  sha256 `5c2b4562...`, inventory 271,119 bytes sha256
  `56c88bf5a551191705706587cdda0c67613708b1db89b246e5689add312a29d0`);
  `search_collection.cpp` U11 caveat/follow-up strings and the C++ test comment
  no longer claim oracle divergence.
- C++ `native_has_escape_special_soul` and the catalog wrapper already matched
  the exe AND loop and needed no logic change. C05 battle/drink effect
  combination and consumption math remains an explicit pending caveat.

## Changes

Branch `agent-52/help-fix06` (based on owner fix06 tree `22cdb8c8`):

- Commit `27c02804ed7ba4c0b2dd7344eece4ec9b5345732` "fix06 helper a52: align
  p06 U11 has_escape_special_soul oracle/vectors to exe all-entries AND loop":
  `tools/gameplay/p06_search_rules_oracle.py`,
  `analysis/gameplay/p06_search_rules_vectors.json`,
  `analysis/gameplay/search_rules_recovered.json`,
  `analysis/gameplay/p16_agent51_extra_vectors.json`,
  `analysis/gameplay/p16_agent57_cleanroom_inventory.json`,
  `tools/gameplay/p16_agent51_search_conformance.py`,
  `tests/gameplay/test_p06_search_rules.py`,
  `tests/gameplay/test_p16_agent17_search_catalog.cpp`,
  `src/gameplay/search_collection.cpp` (caveat/follow-up text only),
  `docs/gameplay/search_rules_recovered.md`,
  `docs/gameplay/p16_agent51_search_conformance.md`,
  `docs/gameplay/p16_agent57_cleanroom_audit.md`.
- Following commit on the same branch adds this report and
  `reports/evidence/fix06/agent52/ps4_elf_verification.json`.
- No original game binaries/media are committed; all evidence is derived
  manifests/JSON/Markdown.

## Verification

| Command | Observed result |
| --- | --- |
| `cmake -S C:\dgps4-a52\repo -B C:\dgps4-a52\work\fix06_a52\build_ps4_final -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_TOOLCHAIN_FILE=C:/dgps4-a52/repo/cmake/toolchains/ps4.cmake -DPS4_TOOLCHAIN=C:/dgps4-a52/work/openorbis/OpenOrbis/PS4Toolchain -DPS4_CLANG=...clang.exe -DPS4_CLANGXX=...clang++.exe -DPS4_LD=...ld.lld.exe -DPS4_AR=...llvm-ar.exe -DPS4_RANLIB=...llvm-ranlib.exe -DDG_RENDER_PS4_GNM=OFF` | configure OK |
| `cmake --build C:\dgps4-a52\work\fix06_a52\build_ps4_final -j 8` | full 318/318, 0 errors; incremental after `27c02804` 3/3, rc 0 |
| ELF sha256 check | `3561be344c6359d927c3531f407132aca73f084d4656bee4935ff87056b293d0`, 7,895,640 bytes; owner-tree ELF was `d3f1eba8...` |
| `llvm-nm -C --defined-only/--undefined-only` scan of all PS4 bins | 0 forbidden defined/undefined; host-only only in `dg_boot_harness_cli` |
| `llvm-objdump -d` on `launch_gameplay` | 0xbfb90 size 0x167d, 107 calls, `run_script` 0xbfe34, forbidden 0 |
| `python -X utf8 tools\ps4\fix06\ps4_gameplay_path_check.py --repo . --elf ...\drunken_goddess --json ...\owner_check_helper.json` | RESULT PASS (defined=17240 forbidden=0) |
| `python -X utf8 tools\ps4\fix06\audit_fix06_ps4_closure.py --tree . --elf ...\drunken_goddess --build-dir ...\build_ps4_final ...` | PASS, 34 targets / 124 sources / 17,353 ELF symbols / 0 blocking |
| `bash scripts/ps4/ci/fix06_ps4_closure_gate.sh ... --out-dir ...\gate_out_helper` | PASS, 47 audit tests OK |
| `python -X utf8 -m unittest tests.ps4.test_fix06_ps4_gameplay_path_check` / `python -X utf8 tests\ps4\test_fix06_ps4_closure_audit.py` | 21 tests OK / 47 tests OK |
| `cmake --build C:\dgps4-a52\work\fix06_a52\build -j 8` and `ctest --test-dir C:\dgps4-a52\work\fix06_a52\build -j 4 --output-on-failure` | 198/198 passed, 0 failed, 18.02 s |
| `dg_ps4_runtime_engine_tests.exe` | PASS |
| `python -X utf8 tools\gameplay\p06_search_rules_oracle.py --emit` / `--check` | 118,624 B sha256 `bdecaa64...`; CHECK OK, evidence PASS pins=14 facts_groups=14, 311 vectors |
| `python -X utf8 tools\gameplay\p16_agent51_search_conformance.py --audit-corpus --check-extra --selftest` | PASS: canonical-match, 81 vectors/142 assertions/0 failures; extra 160/160, 47/47 oracle cross-checks, selftest 28 checks |
| `python -X utf8 -m unittest tests.gameplay.test_p06_search_rules tests.gameplay.test_p16_agent51_search_conformance tests.gameplay.test_p16_agent57_cleanroom_audit` | Ran 66 tests in 1.337s, OK (skipped=1 expected baseline drift skip) |
| `dg_eventscript_harness.exe --bundle ...\story_bundle.json --script ...CS_EVENT_000_00 --script ...CS_Battle_Start --shared-state --out ...\entry_scripts_trace_helper.jsonl` | 2/2 finished, 0 faulted, 217 events, 310 commands, 0 unknown, records_sha256 `14d2366b...`, suite_trace_hash `49f2d065e92f7d31` |
| Original exe/UTOC/cooked manifest probes | exe sha256 `9c657b78...`, matches recorded hits/hashes |

## Handoff / Next steps

- Integrator/owner can merge or cherry-pick helper commit `27c02804` (U11
  oracle/vector/test/doc/pin alignment) independently of this report commit.
  The helper branch is based on the owner's completed `fix06` tip `22cdb8c8`;
  the owner's `fix06` done ref `1906c997` remains the task completion record.
- Remaining fix06-related work is **not** done here and stays explicitly open:
  - PS4 console hardware execution and a full GNM-ON build (`-DDG_RENDER_PS4_GNM=ON`)
    with OpenGNM / CI Linux workflow; local ELF proof is GNM OFF.
  - Residual 35 mechanics: scoring U10-U20 (agent-17) and 16 bar_rules items;
    C05 battle/drink effect math for U11 SelfDestructTrick/EscapeSpecialSouls/
    CheckSkillItem is still pending.
  - `/app0` staging gap for `analysis/**` and `data/**` (notably
    `/app0/analysis/gameplay/story_bundle.json` required by `launch_gameplay`)
    in `scripts/ps4/package_full.py`, owned by p93 staging rows.
- Evidence JSON `reports/evidence/fix06/agent52/ps4_elf_verification.json`
  carries exact commands, hashes, artifact paths, and limitations for release
  sign-off.

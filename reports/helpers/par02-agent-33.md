# par02 helper - P02-A ELF symbol/function/string coverage vs original exe (agent-33)

## Summary

**Verdict: MISMATCH (port-side parity gaps); console status PENDING/BLOCKED (not tested on PS4).**
I audited the candidate PS4 ELF (`a1b86d9f...`, 8,561,560 B) against the original
Win64 shipping executable (`9c657b78...`, 151,393,064 B) and the candidate
`p95` source tree (`origin/agent-2/p95@2c594d42`), on row **P02-A** (helper
branch `agent-33/help-par02`).

The original exe is **stripped** (PE `PointerToSymbolTable=0`, `NumberOfSymbols=0`,
94 middleware-only exports), so a literal exe-symbol vs ELF-symbol name diff is
impossible. Instead the audit measures PE structure, loaded-string overlap,
ELF symbol/byte evidence, referenced marker strings, validated exe-VA citations
in the candidate tree, and the CMake PS4 link closure. The tool and raw JSON/MD
evidence are committed so every count below is reproducible.

The ELF compiles the full recovered-game modules expected for the PS4 target,
but it also contains confirmed port-side gaps that block a parity PASS:

1. **No compiled video decode backend** - FFmpeg and OpenH264 hooks are exact
   return-false / null-writer stubs; the ELF says there is no PS4 decode backend.
2. **89 synthetic/mock/memory-service symbols are compiled in** and the PS4
   runtime default gameplay flow runs an in-memory full-round scenario using
   `MemoryScriptRunner` and `Memory*Service` adapters.
3. **46 unresolved mechanics** remain in compiled `unresolved_mechanics()`
   tables (bar 16, scoring 9, search 21), plus compiled hypothesis/fallback
   functions (`*_is_hypothesis`, `skill_draw_weight_hypothesis`, `fallback_*`).
4. **Host-only modules with recovered exe-VA-backed logic are outside the PS4
   link closure**: `src/boot_harness` (10 exe-VA citations) and `src/scoring_ui`
   (39 citations); `settings_ui`/pause-menu symbols are absent from the ELF.
5. **Render limitations are compiled in**: GNM frame capture is not implemented
   (tiled `R8G8B8A8_SRGB` targets need detiling/GPU copy) and MSAA is not
   implemented (`msaa_samples must be 1`).

The candidate p95 package is already labelled TEST-ONLY / INCOMPLETE / BLOCKED
by its owner (12/12 console gates PENDING). This audit does not claim hardware
behavior; it adds static binary/source evidence for why parity cannot pass yet.

## Findings

### Inputs and identity pins (computed)

| input | size | SHA-256 | pin |
|---|---:|---|---|
| Original exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | 151,393,064 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` | match |
| Candidate ELF `a44_final_p95p87_elf.elf` | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | match |

Candidate tree audited: `origin/agent-2/p95@2c594d427ecd8ce812937b0572227aa940326d69`
(worktree `wt-par02-a33`); source pin referenced by p95: `5ad3c14af19980e608cbaf7f840f82773c52d967`.
Owner-reported p95 canonical package and provenance caveats (`c1d9a22a...` PKG,
video built `DG_VIDEO_ENABLE_OPENH264=OFF`, packaging/pin drift) are background
from `reports/tasks/p95.md`, not re-derived by this P02-A pass.

### P02A-01 (LIMITATION) - Original exe symbol names are unavailable

- PE32+ x86-64, image base `0x140000000`, `SizeOfImage=0x93de000`, entry RVA
  `0x67cb628`, 8 sections (`.text` RVA `0x1000`, `vsize 0x68efbac`; `.rdata`
  `0x68f1000`; `.data` `0x862c000`; `.pdata`; `.msvcjmc`; `_RDATA`; `.rsrc`;
  `.reloc`).
- `PointerToSymbolTable=0`, `NumberOfSymbols=0`; 94 exports are middleware only
  (e.g., `D3D12SDKPath`, `INTC_D3D11_Xess*`, `nsvg*`, `src_*`); 963 imports from
  41 DLLs. No game/engine symbol names exist to compare literally against ELF
  `.symtab`.
- Loaded string corpus (`.rdata`+`.data`): ASCII 97,621 occurrences / 95,347
  unique; UTF-16LE 80,808 / 80,267 unique.
- Consequence: "coverage" is evidence-based (PE VA validation, string overlap,
  ELF symbols/bytes/xrefs, source citations), not a symbol-name diff.

### P02A-02 (MISMATCH) - Candidate ELF has no compiled video decode backend

Curated video symbols in `.symtab` (9), exact bytes from `.text`:

| VA | size | body kind | bytes | symbol |
|---|---:|---|---|---|
| `0x4b8df0` | 8 | return_false_stub | `55 48 89 e5 31 c0 5d c3` | `dg::video::ps4FfmpegHookCompiled()` |
| `0x4b8e00` | 16 | write_null_out_param_stub | `55 48 89 e5 48 89 f8 48 c7 07 00 00 00 00 5d c3` | `dg::video::createPs4FfmpegDecodeHook()` |
| `0x4b8e10` | 8 | return_false_stub | `55 48 89 e5 31 c0 5d c3` | `dg::video::ps4OpenH264HookCompiled()` |
| `0x4b8e20` | 16 | write_null_out_param_stub | `55 48 89 e5 48 89 f8 48 c7 07 00 00 00 00 5d c3` | `dg::video::createPs4OpenH264DecodeHook()` |

Also present: `queryPs4VideoBackendAvailability` (`0x4b7a20`),
`createPs4VideoDecodeHook` (`0x4b7ae0`, `0x4b7c40`),
`Ps4VideoBackendAvailability` (`0x4b8d60`), `selectPs4DecodeBackend` (`0x4b9c20`)
with 2 call xrefs each to the hooks. Five strings referenced by dg functions
confirm the backend is off:

- `0x52d30f` FFmpeg software decode hook is not compiled in this build (FFmpeg development files were not found at configure time)
- `0x54aca4` `DG_VIDEO_ENABLE_OPENH264=OFF: OpenH264 software decode hook not compiled in this build`
- `0x548a56` no PS4 decode backend available: no software decoder (FFmpeg or OpenH264) is built and hardware-videodec2 is not enabled
- `0x548acf` hardware-videodec2 not enabled and software fallback was disabled by the caller
- `0x55a1b3` hardware-videodec2 not enabled and software-ffmpeg is not available

The ELF does have 204 `dg::video` functions, so the module is linked; the
actual decode path is disabled/stubbed in this candidate.

### P02A-03 (MISMATCH) - Synthetic/mock/memory services are compiled in and used by the PS4 runtime path

89 dg-qualified curated symbols in `.symtab`:

| category | symbols | examples / evidence |
|---|---:|---|
| `memory_services` | 68 | `MemoryProgressService`, `MemoryPresentationService`, `MemorySearchModeService`, `MemoryMapNavigationService`, `MemoryGameMenuService` |
| `synthetic_boot_media` | 9 | `SyntheticBootMediaPlayer` ctor/play/update/stop; 5 `R_X86_64_RELATIVE` relocation refs (vtable/typeinfo) |
| `memory_script_runner` | 6 | `MemoryScriptRunner::run_script` (`0x257460`, 906 B), `pump`, `has_call`, ctor; no direct `E8` call xrefs from non-destructor code in byte scan, but class is constructed by source paths below |
| `mock_provider` | 4 | `dg::event_runtime::MockConditionProvider::{evaluate,name,ctor,dtor}` |
| `synthetic_ui_builder` | 2 | `dg::ui::build_synthetic_screen()` (`0x1e3450`), anonymous `SyntheticBuilder::build_node()` (`0x1e4270`, 14,725 B) |

Confirmed source cross-check in the candidate tree (line numbers from the
audited worktree):

- `src/gameplay/boot_sequence.cpp:1353-1376`: `BootFlow` ctor installs
  `MemoryBootAssetSource`, `MemoryBootSaveStore`, and `SyntheticBootMediaPlayer`
  whenever the corresponding dependency is null. `src/bootslice/boot_slice.cpp:2196-2198`
  replaces `deps.assets`, `deps.save_store`, `deps.media` with real adapters
  (`ConvertedBootMediaPlayer`), so the boot slice uses real media, but
  `src/replay/src/harness.cpp:17` constructs `BootFlow()` with defaults and thus
  the synthetic defaults remain reachable in linked code.
- `src/ps4_app/ps4_entry.cpp:466`: `engine_config.enable_gameplay = true`.
- `src/ps4_app/runtime_engine.cpp:731-733`: `launch_gameplay()` calls
  `dg::gameplay::session::run_full_round_scenario()` when gameplay is enabled.
- `src/gameplay/main_game_session.cpp:2407-2416`: `run_full_round_scenario()`
  binds `MemoryProgressService`, `MemoryPresentationService`,
  `MemorySearchModeService`, `MemoryMapNavigationService`,
  `MemoryGameMenuService`, and `std::make_shared<MemoryScriptRunner>(true)`.
- `src/gameplay/main_game_session.cpp:2258`: normal `MainGameSession`
  construction also falls back to `MemoryScriptRunner` when no script
  dependency is supplied.

So synthetic/mock services are not dead test-only code: the default PS4 runtime
gameplay flow runs an in-memory scenario backed by them.

### P02A-04 (MISMATCH) - Unresolved mechanics admission tables and hypothesis/fallback functions are compiled in

Source table cross-check (parsed from `unresolved_mechanics()` bodies in the
candidate tree; corresponding functions exist in the ELF at `0x299350` bar
(4,603 B), `0x2b5c80` scoring (2,689 B), `0x317880` search (5,981 B)):

| source file | unresolved entries | IDs |
|---|---:|---|
| `src/gameplay/bar_rules.cpp` | 16 | U03-U09, U12, U14, U16-U21, U24 |
| `src/gameplay/scoring.cpp` | 9 | U10-U14, U16, U17, U19, U20 |
| `src/gameplay/search_collection.cpp` | 21 | U01-U21 |
| **total** | **46** | |

The ELF references **18** admission strings through RIP-relative lea/mov from
compiled `unresolved_mechanics()` functions (bar 7, scoring 7, search 4);
examples:

- `0x5077ab` Gauge audio bytecode order and delegates recovered; live playback order capture pending.
- `0x54768b` The pattern counts (StrongDrinkCount/WeakDrinkCount) are typed, but sampling with vs without replacement, weighting by BottleOption weight, and slot ordering in the 3-glass deck are unverified.
- `0x52c5a1` Residual C10: ignore flag bits +0x170 & 4 are inferred and the full collision-channel fallback matrix/world actor transforms are not emulated.
- `0x507216` TransformRuleDef is typed ... but the RNG roll protocol, whether transforms can chain, and how target drinks 0030/0040 become 'unlocked' ... are not traced.

Compiled hypothesis/fallback symbols (curated):

| category | VA | kind | symbol / note |
|---|---|---|---|
| hypothesis_flag | `0x2b8b30` | return_false_stub | `dg::gameplay::scoring::cumulative_xp_is_hypothesis()` |
| hypothesis_formula | `0x34c320` | nontrivial, 95 B | `dg::gameplay::rules::skill_draw_weight_hypothesis()` (definition `src/gameplay/rules/rules.cpp:211`, declaration `rules.h:169`; only those 2 source hits, so no source callers) |
| fallback_constant | `0x2db970` | return_const_2 | `dg::gameplay::scoring::recovered::game_level_victory_coin_multiplier_fallback()` returns 2 |
| bar_fallback | `0x298570` | nontrivial, 38 B | `dg::gameplay::bar::fallback_slot_strong()` |
| bar_fallback | `0x2985a0` | nontrivial, 556 B | `dg::gameplay::bar::fallback_pattern()` |

These are labelled unresolved/hypothesis in source rather than passed off as
complete, but they remain unimplemented/guessed logic in the ELF; parity is
therefore incomplete.

Binary-wide trivial-body scan (13,087 of 13,090 defined FUNC symbols have
size > 0 and were classified): nontrivial 12,765; `empty_ret` 107;
`return_false_stub` 104; `return_const_other` 107; `write_null_out_param_stub`
3; `return_const_2` 1. Of these, dg-qualified trivial candidates are 12
return-false, 3 null-writer, 1 return-2 (the curated categories above include
the material ones).

### P02A-05 (MISMATCH) - Host-only modules with exe-VA-backed logic sit outside the PS4 link closure

CMake parse under `DG_TARGET_PS4=ON` (root + `src` tree, conditional branches
evaluated in `add_subdirectory` order): 62 targets parsed, closure from
`drunken_goddess` = 34 targets:

`dg_audio, dg_avsync, dg_bar_rules, dg_boot_sequence, dg_boot_slice, dg_core,
dg_core_state, dg_event_runtime, dg_fam_runtime, dg_gameplay_data,
dg_gameplay_rules, dg_gameplay_session, dg_input, dg_loc_ui, dg_loc_ui_boot,
dg_persistence, dg_platform, dg_ps4_app, dg_render, dg_replay, dg_save,
dg_scoring, dg_search_collection, dg_search_native_placement,
dg_search_p16_agent39, dg_search_runtime, dg_story, dg_text, dg_ui, dg_video,
dg_video_runtime, dg_warnings, dgpack, drunken_goddess`.

28 targets are excluded, including `dg_settings_ui`, `dg_scoring_ui`,
`dg_slice`, `dg_vertical_slice`, `dg_boot_harness`, `dg_host_av`,
`dg_playthrough`, `dg_perf`, `dg_ps4_probe`, `dg_scene3d`. `dg_runtime_app` is
not defined under PS4 (guarded by `if(NOT DG_TARGET_PS4 AND ...)` in
`src/runtime/CMakeLists.txt:73`), and the `drunken_goddess` link line that
references it is in the non-PS4 branch.

Candidate-tree exe-VA citations (nine-hex-digit `0x14xxxxxxx`, validated against
PE image range/sections) by `src` module and link status:

| src module | files w/ cites | citations | distinct VAs | PS4 linked target(s) |
|---|---:|---:|---:|---|
| gameplay | 30 | 938 | 371 | dg_fam_runtime, dg_gameplay_data, dg_gameplay_rules, dg_gameplay_session, dg_scoring, dg_search_* |
| story | 12 | 768 | 346 | dg_story |
| ui | 5 | 40 | 20 | dg_ui |
| save | 3 | 5 | 4 | dg_save |
| **scoring_ui** | **2** | **39** | **30** | **none (dg_scoring_ui excluded)** |
| **boot_harness** | **1** | **10** | **10** | **none (dg_boot_harness* excluded)** |

`src/scoring_ui/recovered_result_composition.*` cites original exe VAs for
result-composition logic (e.g., `CalcDrinkDeckBonus 0x144decde0`,
`MakeSignedNumberText 0x144e57270`, overkill widget functions); equivalent
recovered functions exist in the linked `dg_scoring` module
(`calc_drink_deck_bonus` at ELF `0x2eb2f0`, `make_signed_number_text` at
`0x2eb7e0`, `plan_show_overkill_bonus`), so the logic is not wholly absent, but
the `scoring_ui` target itself is not in the PS4 closure.

`src/boot_harness/boot_harness.cpp:2112-2116` cites 7 boot-flow exe VAs
(`ShouldPlayBootFlow 0x144cd22d0` etc.) that are not in the ELF. Pause/settings
UI symbols are absent from the ELF (`PauseMenuController=0`,
`SettingsUiController=0`, `SettingsOptions=0`, `settings_ui=0`); PS4
`RuntimeEngine` instead calls generic UI scenarios `game_menu` and
`settings_basic` (`src/ps4_app/runtime_engine.cpp:816-828`).

### P02A-06 (MISMATCH) - GNM render limitations compiled into the ELF

Two strings are referenced by `dg::render::(anonymous)::Ps4GnmDeviceImpl`:

- `0x509250` `ps4 gnm capture is not implemented: the R8G8B8A8_SRGB render targets are tiled and require sceGpa detiling (or GPU copy to linear memory) before CPU readback` - in `captureFrame`.
- `0x53664b` `ps4 gnm device: msaa_samples must be 1 (MSAA render targets are not implemented)` - in `initialize`.

`libSceGnmDriver.so` is a NEEDED library and the render module has 171
dg-qualified functions, so GNM is linked; CPU capture and MSAA are explicit
unimplemented paths.

### P02A-07 (INFO) - String overlap and domain token coverage

| corpus | exe | ELF |
|---|---:|---:|
| loaded ASCII occurrences | 97,621 | 10,419 |
| unique ASCII | 95,347 | 10,377 |
| exact shared ASCII | - | 623 (6.00% of ELF unique) |
| casefold shared unique | - | 799 |
| unique UTF-16LE / shared | 80,267 | 2 / 1 shared |

Token counts (strings containing token; exe / ELF / exact-shared):

| token | exe | ELF | shared | token | exe | ELF | shared |
|---|---:|---:|---:|---|---:|---:|---:|
| `/Game` | 6 | 59 | 1 | `CS_EVENT` | 0 | 42 | 0 |
| `Boot.umap` | 0 | 8 | 0 | `T_PRERENDER` | 0 | 10 | 0 |
| `app0` | 0 | 26 | 0 | `EventScript` | 6 | 12 | 0 |
| `Fam` | 206 | 298 | 38 | `Search` | 204 | 173 | 36 |
| `Drink` | 172 | 152 | 16 | `Bacchus` | 72 | 75 | 7 |
| `Overkill` | 4 | 49 | 2 | `FamSkill` | 33 | 61 | 4 |
| `OpenH264` | 0 | 4 | 0 | `FFmpeg` | 0 | 4 | 0 |
| `Gnm` | 0 | 15 | 0 | `sceGnm` | 0 | 10 | 0 |
| `Unreal` | 17 | 0 | 0 | `UMG` | 75 | 0 | 0 |
| `Widget` | 543 | 35 | 8 | `Movie` | 482 | 30 | 1 |

Interpretation: the ELF contains recovered original identifiers/asset paths
(`/Game`, `CS_EVENT`, `T_PRERENDER`, `Boot.umap`, `app0`, enum/asset names) but
most of its 10,377 unique loaded strings are port-authored status/error/format
messages; it does not link UE reflection metadata (`Unreal`/`UMG` = 0). Low
exact overlap is therefore not by itself proof of missing assets, but it shows
ELF strings cannot be used as a proxy for original code coverage.

### P02A-08 (PASS, range-level only) - Exe-VA citations validate against the PE image

- Regex `(?<![0-9A-Za-z_])0x14[0-9a-fA-F]{7}\b` (nine hex digits after `0x`;
  deliberately excludes 8-digit `0x14xxxxxx` constants such as SHA-256 K
  values `0x14292967`).
- Scanned 7 top dirs (`src, analysis, tools, reports, tests, docs, schemas`):
  **2,336 files** scanned, **389** with citations, **105,351** citations,
  **21,140 distinct VAs**, **valid 105,351 / invalid 0**.
- Section distribution: `.text` 96,267; `.rdata` 7,756; `.data` 1,132;
  `(image_base)` 185; `.pdata` 3; `_RDATA` 2; `.rsrc` 2; `.reloc` 2;
  `.msvcjmc` 2.
- Top dirs (files / files with cites / citations / distinct VAs): `src` 616 /
  53 / 1,800 / 736; `analysis` 554 / 78 / 76,727 / 20,562; `tools` 390 / 88 /
  8,623 / 2,513; `reports` 354 / 82 / 2,740 / 1,304; `tests` 277 / 56 / 8,029 /
  2,434; `docs` 132 / 31 / 7,431 / 2,226; `schemas` 13 / 1 / 1 / 1.
- Top cited VAs: `0x144480680` (x2,542, `.text`), `0x141148e30` (x1,596),
  `0x144479830` (x1,318), `0x144486b30` (x1,235), `0x14141a2a0` (x1,120).
- Caveat: validation proves the address lies in the PE image / a section, not
  that the cited address is semantically the claimed function or that the
  port's implementation matches original behavior (semantic oracle work belongs
  to P02-C). `.pdata`/`_RDATA`/`.rsrc`/`.reloc`/`.msvcjmc` hits (13 total) are
  non-code addresses; image-base refs (185) are module-base references.

### ELF structure summary

- ELF64 ET_DYN x86-64 PIE, entry `0xb9b98`, 562 sections, 4 `PT_LOAD`;
  NEEDED: `libkernel.so`, `libScePad.so`, `libSceAudioOut.so`,
  `libSceUserService.so`, `libSceGnmDriver.so`, `libSceVideoOut.so`.
- Loaded sections: `.text` addr `0x0` size `0x4c46ff`; `.plt` `0x4c4700` size
  `0x910`; `.rodata` `0x500ac0` size `0x74dfd`; `.data.rel.ro` `0x634000` size
  `0x18008`; `.data` `0x658050` size `0x90`.
- `.symtab`: 18,794 symbols; 13,090 defined FUNC (145 undefined); `.dynsym`
  279; dg-qualified functions 4,248.
- dg namespace histogram: gameplay 1227, ui 534, save 234, audio 230, video
  204, loc_ui 171, render 171, core 162, ps4app 160, assets 154, story 135,
  persistence 128, runtime 126, input 108, event_runtime 102, platform 101,
  text 94, bootslice 80, replay 59, avsync 42, other dg 26.
- Namespace probes all 0 in `.symtab`: `settings_ui`, `scoring_ui`, `dg::slice`,
  `boot_harness`, `host_av`, `playthrough`, `dg::perf`, `PauseMenuController`,
  `SettingsUiController`, `SettingsOptions`, `recovered_result_composition`,
  `VerticalSlice`.

## Changes

All changes are in `repo/` on branch `agent-33/help-par02` (no edits to
`bin/**`, board files, or other agents' reports; no original game files added):

- `tools/ps4/par02/agent33/audit_p02a_elf_exe_coverage.py` - stdlib-only Python
  3.12 audit tool (PE32+/ELF64 parsers, symtab/xref/stub classifier, marker
  strings, string overlap/token table, PE-validated exe-VA citation inventory,
  CMake PS4 link-closure evaluator, source unresolved-table cross-check,
  deterministic JSON/Markdown output). SHA-256
  `5be14e644488dabdd37ac2b32959f7b9fb4073e876e0e3b47fba94880eaee3a0`.
- `tests/ps4/test_par02_agent33_audit.py` - 13 unittest cases using synthetic
  PE/ELF/CMake/tree fixtures (stub classifier, VA regex, PE/ELF parsing and
  xref/marker scan, CMake condition/closure, evidence inventory, unresolved
  table parsing, pins/schema). SHA-256
  `d8b94d877287d74eec8acc09a7abe53426e2bf0e206fa6d18ac11623b22df66e`.
- `reports/evidence/par02/agent33/p02a_elf_exe_coverage.json` - full machine
  evidence (146,952 B, SHA-256
  `5a370d4bd27e0853dbda1b1b3e31d9d3833600032f4fdecdb6eb51bcc90257da`).
- `reports/evidence/par02/agent33/p02a_elf_exe_coverage.md` - rendered audit
  report (28,348 B, SHA-256
  `2fc7a0666a572ac58dd670c64fb342b92ff70e59ea06643ec6646440c338d5fc`).
- `reports/helpers/par02-agent-33.md` - this report.

## Verification

Commands actually run (working dir `C:\dgps4-a33\repo`, Python 3.12.10):

```powershell
python -m unittest tests.ps4.test_par02_agent33_audit -v
# -> Ran 13 tests in 0.023s, OK

python tools\ps4\par02\agent33\audit_p02a_elf_exe_coverage.py `
  --original-exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" `
  --elf "C:\dgps4-build-a33\p95_a33\elfs\a44_final_p95p87_elf.elf" `
  --tree "C:\dgps4-a33\wt-par02-a33" `
  --out-dir "C:\dgps4-a33\repo\reports\evidence\par02\agent33"
# -> P02-A verdict: MISMATCH
#    [LIMITATION] P02A-01 ... [MISMATCH] P02A-02, P02A-03, P02A-04, P02A-05, P02A-06
#    [INFO] P02A-07 ... [PASS] P02A-08
#    wrote p02a_elf_exe_coverage.json and p02a_elf_exe_coverage.md
```

Pins were verified by the tool's SHA-256/size checks (`pin_match: true` for
both exe and ELF); JSON is deterministic (no timestamps/randomness). The
tool's ELF parser counts were cross-checked against the raw `.symtab`/section
layouts in the JSON evidence; the report's counts are copied directly from the
committed JSON, not hand-summarized from stale probes.

What is **not** verified: no PS4 console run, no runtime playback/rendering
capture, no semantic equivalence check of cited exe VAs vs implementation
(P02-C), and p95 package provenance/build details are taken from owner reports.

## Handoff / Next steps

1. **Release gate**: keep P02-A parity as **MISMATCH** for candidate ELF
   `a1b86d9f...`; do not mark the final package parity-pass while the p95
   candidate has the confirmed gaps above (p95 owner verdict is already
   BLOCKED/TEST-ONLY with 12/12 console gates PENDING).
2. **Video**: build with a real PS4 decode backend (FFmpeg/OpenH264 or
   hardware-videodec2) and replace the exact stubbed hook functions; then
   re-audit. Until then, real video playback cannot be claimed.
3. **Runtime services**: wire the PS4 default gameplay path to real
   session/media/presentation dependencies rather than
   `run_full_round_scenario()` + `Memory*Service`/`MemoryScriptRunner`; keep
   memory/mock adapters test-only (or out of the PS4 link closure) and verify
   the replay/boot default paths.
4. **Unresolved mechanics**: close or explicitly track the 46 entries
   (bar 16, scoring 9, search 21) and hypothesis/fallback functions with
   original-exe probes/captures; have P02-C verify semantic equivalence.
5. **Link closure**: decide and document the status of `src/scoring_ui`
   (39 citations, 30 VAs) and `src/boot_harness` (10 citations, 10 VAs) -
   either link them on PS4 or record accepted ownership by `dg_scoring`/other
   linked targets; check `settings_ui`/pause-menu behavior against original.
6. **Render**: implement GNM render-target detiling/linear readback for
   `captureFrame` and MSAA support (or record console-only blocker with
   evidence); test on PS4 hardware.
7. **Re-audit**: when a new ELF is produced, update `PIN_ELF_SHA256` /
   `PIN_ELF_SIZE` (and exe pin if changed) in the tool, re-run both unittest
   and the audit command, and attach fresh JSON/MD evidence.

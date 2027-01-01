# P02-A - ELF symbol/function/string coverage vs original shipping exe

Schema: `dgps4.par02.p02a.elf-exe-coverage.v1`

## Verdict

**MISMATCH** - candidate ELF `a1b86d9f...` contains confirmed disabled/stub video backend code, compiled-in synthetic/mock services, embedded unresolved-mechanics admission tables, and host-only modules with exe-VA-backed logic outside the PS4 link closure.

| id | status | finding |
|---|---|---|
| P02A-01 | LIMITATION | Original shipping exe is stripped: literal exe-vs-ELF symbol-name diff impossible |
| P02A-02 | MISMATCH | Candidate ELF has no compiled video decode backend |
| P02A-03 | MISMATCH | Synthetic/mock service implementations are compiled into the PS4 ELF and substitute for original runtime providers |
| P02A-04 | MISMATCH | ELF embeds unresolved_mechanics() admission tables and hypothesis/fallback functions |
| P02A-05 | MISMATCH | Host-only src modules with original-exe VA citations are outside the PS4 link closure |
| P02A-06 | MISMATCH | Render device limitations compiled into ELF (GNM capture/MSAA not implemented) |
| P02A-07 | INFO | Loaded string overlap is low; ELF strings are port-authored error/format text plus recovered identifiers |
| P02A-08 | PASS | Candidate-tree exe-VA citations validate against PE sections |

## Inputs / identity

| input | path | size | sha256 | pin match |
|---|---|---:|---|---|
| original_exe | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | 151393064 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` | yes |
| candidate_elf | `C:\dgps4-build-a33\p95_a33\elfs\a44_final_p95p87_elf.elf` | 8561560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | yes |

Candidate source tree: `C:\dgps4-a33\wt-par02-a33`; source pin 5ad3c14af19980e608cbaf7f840f82773c52d967; candidate pin origin/agent-2/p95@2c594d427ecd8ce812937b0572227aa940326d69.

## 1. Original exe structure (PE32+)

- Machine `0x8664`, `.text` RVA `0x1000`, SizeOfImage `0x93de000`, entry RVA `0x67cb628`; PointerToSymbolTable=`0x0`, NumberOfSymbols=0 (stripped).
- Exports: 94 (AmdPowerXpressRequestHighPerformance, D3D12SDKPath, D3D12SDKVersion, INTC_D3D11_XessCreateContext, INTC_D3D11_XessDestroyContext, INTC_D3D11_XessExecute, INTC_D3D11_XessForceLegacyScaleFactors, INTC_D3D11_XessGetExposureMultiplier, INTC_D3D11_XessGetInitParams, INTC_D3D11_XessGetInputResolution, INTC_D3D11_XessGetIntelXeFXVersion, INTC_D3D11_XessGetJitterScale ...) - middleware/plugin exports only; no game/engine symbols.
- Imports: 963 symbols from 41 DLLs.
- Loaded string corpus from sections ['.rdata', '.data']: ASCII 97621 (unique 95347), UTF-16LE 80808 (unique 80267).

| PE section | RVA | vsize | raw ptr | raw size |
|---|---:|---:|---:|---:|
| .text | 0x1000 | 0x68efbac | 0x600 | 0x68efc00 |
| .rdata | 0x68f1000 | 0x1d3adec | 0x68f0200 | 0x1d3ae00 |
| .data | 0x862c000 | 0x5478e8 | 0x862b000 | 0x1cb600 |
| .pdata | 0x8b74000 | 0x53fa0c | 0x87f6600 | 0x53fc00 |
| .msvcjmc | 0x90b4000 | 0x8 | 0x8d36200 | 0x200 |
| _RDATA | 0x90b5000 | 0x5d410 | 0x8d36400 | 0x5d600 |
| .rsrc | 0x9113000 | 0x8c6ec | 0x8d93a00 | 0x8c800 |
| .reloc | 0x91a0000 | 0x23d218 | 0x8e20200 | 0x23d400 |

## 2. Candidate ELF structure and symbols

- ELF64 ET_DYN x86-64 PIE, entry `0xb9b98`, sections=562, PT_LOAD=4.
- Loaded sections: .text addr=0x0 size=0x4c46ff off=0x4000, .plt addr=0x4c4700 size=0x910 off=0x4c8700, .rodata addr=0x500ac0 size=0x74dfd off=0x504ac0, .data.rel.ro addr=0x634000 size=0x18008 off=0x638000, .data addr=0x658050 size=0x90 off=0x65c050.
- NEEDED libraries: libkernel.so, libScePad.so, libSceAudioOut.so, libSceUserService.so, libSceGnmDriver.so, libSceVideoOut.so.
- `.symtab`: 18794 symbols (defined FUNC=13090, undefined=145); `.dynsym`: 279; dg-qualified functions=4248.
- dg namespace histogram: dg::gameplay=1227, dg::ui=534, dg::save=234, dg::audio=230, dg::video=204, dg::loc_ui=171, dg::render=171, dg::core=162, dg::ps4app=160, dg::assets=154, dg::story=135, dg::persistence=128, dg::runtime=126, dg::input=108, dg::event_runtime=102, dg::platform=101, dg::text=94, dg::bootslice=80, dg::replay=59, dg::avsync=42, dg=26.
- Namespace probes (symbol-name substring counts): settings_ui=0, scoring_ui=0, dg::slice=0, boot_harness=0, host_av=0, playthrough=0, dg::perf=0, PauseMenuController=0, SettingsUiController=0, SettingsOptions=0, recovered_result_composition=0, VerticalSlice=0.

### Curated stub / hypothesis / mock / synthetic symbols

| category | va | size | body kind | call xrefs* | reloc ptrs | raw ptrs | symbol |
|---|---|---:|---|---:|---:|---:|---|
| bar_fallback | 0x298570 | 38 | nontrivial | 0 | 0 | 0 | `dg::gameplay::bar::fallback_slot_strong()` |
| bar_fallback | 0x2985a0 | 556 | nontrivial | 0 | 0 | 0 | `dg::gameplay::bar::fallback_pattern()` |
| fallback_constant | 0x2db970 | 11 | return_const_2 | 0 | 0 | 0 | `dg::gameplay::scoring::recovered::game_level_victory_coin_multiplier_fallback()` |
| hypothesis_flag | 0x2b8b30 | 8 | return_false_stub | 0 | 0 | 0 | `dg::gameplay::scoring::cumulative_xp_is_hypothesis()` |
| hypothesis_formula | 0x34c320 | 95 | nontrivial | 0 | 0 | 0 | `dg::gameplay::rules::skill_draw_weight_hypothesis()` |
| memory_script_runner | 0x257460 | 906 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryScriptRunner::run_script()` |
| memory_script_runner | 0x2577f0 | 375 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryScriptRunner::pump()` |
| memory_script_runner | 0x257970 | 138 | nontrivial | 0 | 0 | 0 | `dg::gameplay::session::MemoryScriptRunner::has_call()` |
| memory_script_runner | 0x272b00 | 82 | nontrivial | 1 | 0 | 0 | `dg::gameplay::session::MemoryScriptRunner::Pending()` |
| memory_script_runner | 0x275000 | 344 | nontrivial | 3 | 1 | 0 | `dg::gameplay::session::MemoryScriptRunner()` |
| memory_script_runner | 0x275160 | 33 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryScriptRunner()` |
| memory_services | 0x257a00 | 310 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryProgressService::add_battle_xp()` |
| memory_services | 0x257b40 | 324 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryProgressService::achieve_ending()` |
| memory_services | 0x257c90 | 26 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryProgressService::reset_progress_for_new_game()` |
| memory_services | 0x257cb0 | 32 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryProgressService::start_new_game_with_difficulty()` |
| memory_services | 0x257cd0 | 17 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryProgressService::prepare_normal_continue_from_title()` |
| memory_services | 0x257cf0 | 246 | nontrivial | 10 | 0 | 0 | `dg::gameplay::session::MemoryPresentationService::push()` |
| memory_services | 0x257df0 | 327 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryPresentationService::show_widget()` |
| memory_services | 0x257f40 | 327 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryPresentationService::hide_widget()` |
| memory_services | 0x258090 | 842 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryPresentationService::set_text()` |
| memory_services | 0x2583e0 | 315 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryPresentationService::play_audio()` |
| memory_services | 0x258520 | 320 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryPresentationService::play_sequence()` |
| memory_services | 0x258660 | 327 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryPresentationService::set_camera_mode()` |
| memory_services | 0x2587b0 | 658 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryPresentationService::start_camera_fade()` |
| memory_services | 0x258a50 | 214 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryPresentationService::show_choice_dialog()` |
| memory_services | 0x258ee0 | 771 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryPresentationService::update_coin_display()` |
| memory_services | 0x2591f0 | 213 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryPresentationService::set_draw_cards()` |
| memory_services | 0x2592d0 | 136 | nontrivial | 0 | 0 | 0 | `dg::gameplay::session::MemoryPresentationService::count()` |
| memory_services | 0x259360 | 440 | nontrivial | 0 | 0 | 0 | `dg::gameplay::session::MemoryPresentationService::has()` |
| memory_services | 0x259520 | 501 | nontrivial | 0 | 1 | 0 | `dg::gameplay::session::MemoryMapNavigationService::open_level_by_soft_object_ptr()` |
| memory_services | 0x2731c0 | 66 | nontrivial | 1 | 0 | 0 | `dg::gameplay::session::MemoryPresentationService::Event()` |
| memory_services | ... | | | | | | 48 more symbols in JSON evidence |
| mock_provider | 0x28ea20 | 318 | nontrivial | 0 | 1 | 0 | `dg::event_runtime::MockConditionProvider::evaluate()` |
| mock_provider | 0x290430 | 160 | nontrivial | 0 | 1 | 0 | `dg::event_runtime::MockConditionProvider()` |
| mock_provider | 0x2904d0 | 162 | nontrivial | 0 | 1 | 0 | `dg::event_runtime::MockConditionProvider()` |
| mock_provider | 0x290580 | 25 | nontrivial | 0 | 1 | 0 | `dg::event_runtime::MockConditionProvider::name()` |
| synthetic_boot_media | 0x39a430 | 70 | nontrivial | 1 | 0 | 0 | `dg::gameplay::boot::SyntheticBootMediaPlayer()` |
| synthetic_boot_media | 0x39a480 | 146 | nontrivial | 0 | 0 | 0 | `dg::gameplay::boot::SyntheticBootMediaPlayer::set_failure()` |
| synthetic_boot_media | 0x39a520 | 19 | nontrivial | 0 | 0 | 0 | `dg::gameplay::boot::SyntheticBootMediaPlayer::set_duration_override()` |
| synthetic_boot_media | 0x39a540 | 149 | nontrivial | 0 | 0 | 0 | `dg::gameplay::boot::SyntheticBootMediaPlayer::fail_next_play()` |
| synthetic_boot_media | 0x39a5e0 | 639 | nontrivial | 0 | 1 | 0 | `dg::gameplay::boot::SyntheticBootMediaPlayer::play()` |
| synthetic_boot_media | 0x39a860 | 426 | nontrivial | 0 | 1 | 0 | `dg::gameplay::boot::SyntheticBootMediaPlayer::update()` |
| synthetic_boot_media | 0x39aa10 | 21 | nontrivial | 0 | 1 | 0 | `dg::gameplay::boot::SyntheticBootMediaPlayer::stop()` |
| synthetic_boot_media | 0x3a2ac0 | 68 | nontrivial | 0 | 1 | 0 | `dg::gameplay::boot::SyntheticBootMediaPlayer()` |
| synthetic_boot_media | 0x3a2b10 | 74 | nontrivial | 0 | 1 | 0 | `dg::gameplay::boot::SyntheticBootMediaPlayer()` |
| synthetic_ui_builder | 0x1e3450 | 2814 | nontrivial | 1 | 0 | 0 | `dg::ui::build_synthetic_screen()` |
| synthetic_ui_builder | 0x1e4270 | 14725 | nontrivial | 2 | 0 | 0 | `dg::ui::_GLOBAL__N_1::SyntheticBuilder::build_node()` |
| video_backend_disabled | 0x4b7a20 | 186 | nontrivial | 2 | 0 | 0 | `dg::video::queryPs4VideoBackendAvailability()` |
| video_backend_disabled | 0x4b7ae0 | 345 | nontrivial | 1 | 0 | 0 | `dg::video::createPs4VideoDecodeHook()` |
| video_backend_disabled | 0x4b7c40 | 784 | nontrivial | 0 | 0 | 0 | `dg::video::createPs4VideoDecodeHook()` |
| video_backend_disabled | 0x4b8d60 | 132 | nontrivial | 6 | 0 | 0 | `dg::video::Ps4VideoBackendAvailability()` |
| video_backend_disabled | 0x4b8df0 | 8 | return_false_stub | 1 | 0 | 0 | `dg::video::ps4FfmpegHookCompiled()` |
| video_backend_disabled | 0x4b8e00 | 16 | write_null_out_param_stub | 2 | 0 | 0 | `dg::video::createPs4FfmpegDecodeHook()` |
| video_backend_disabled | 0x4b8e10 | 8 | return_false_stub | 1 | 0 | 0 | `dg::video::ps4OpenH264HookCompiled()` |
| video_backend_disabled | 0x4b8e20 | 16 | write_null_out_param_stub | 2 | 0 | 0 | `dg::video::createPs4OpenH264DecodeHook()` |
| video_backend_disabled | 0x4b9c20 | 2584 | nontrivial | 2 | 0 | 0 | `dg::video::selectPs4DecodeBackend()` |

\* Call xrefs are a heuristic byte scan for `E8 rel32` targets; reloc ptrs are `R_X86_64_RELATIVE` addends in `.rela.dyn` (vtable/function-pointer refs); raw ptrs are literal 8-byte VA occurrences in loaded data.

### Binary trivial-body scan (all defined functions)

| body kind | count |
|---|---:|
| empty_ret | 107 |
| nontrivial | 12765 |
| return_const_2 | 1 |
| return_const_other | 107 |
| return_false_stub | 104 |
| write_null_out_param_stub | 3 |

dg-qualified trivial stub candidates: {'return_const_2': 1, 'return_false_stub': 12, 'write_null_out_param_stub': 3}.

- `return_const_2`: dg::gameplay::scoring::recovered::game_level_victory_coin_multiplier_fallback()@0x2db970

- `return_false_stub`: dg::gameplay::session::_GLOBAL__N_1::SessionStateBase::handle_game_event()@0x25f7d0, std::__1::__function::__func()@0x271200, std::__1::__function::__func()@0x2714d0, dg::gameplay::scoring::cumulative_xp_is_hypothesis()@0x2b8b30, dg::gameplay::search::native_propertyless_bool_default()@0x31df70, dg::core::State::handle_event()@0x3a2b80, dg::render::_GLOBAL__N_1::NullBackend::kind()@0x451070, dg::assets::AssetPack::built_with_system_zlib()@0x47e0e0, dg::video::VideoSource::isHardwareAccelerated()@0x4b7280, dg::video::_GLOBAL__N_1::Ps4UnresolvedDecodeHook::isOpen()@0x4b8d30, dg::video::ps4FfmpegHookCompiled()@0x4b8df0, dg::video::ps4OpenH264HookCompiled()@0x4b8e10

- `write_null_out_param_stub`: dg::render::createPs4VulkanBackend()@0x468470, dg::video::createPs4FfmpegDecodeHook()@0x4b8e00, dg::video::createPs4OpenH264DecodeHook()@0x4b8e20

## 3. Referenced marker strings in compiled dg functions

Keyword-matched strings actually referenced via RIP-relative lea/mov in `.text` and owned by a dg function (benign `placeholder` formatting strings in text/loc_ui: 10).

### Admission strings from unresolved_mechanics() ({'bar': 7, 'scoring': 7, 'search': 4})

**bar (7)**
- `0x507216` TransformRuleDef is typed (0010->0030 rate30, 0010->0040 rate100, both bRequireTargetUnlocked) but the RNG roll protocol, whether transforms can chain, and how target drinks 0030/0040 become 'unlocked' (initial unlocked set is only {0010,0020} and key items only unlock 0120) are not traced. - `_ZN2dg8gameplay3bar20unresolved_mechanicsEv`
- `0x50da5a` HandCountDrawDecay=0.7 on 0002/0003 is typed, but the exact formula (per copy, per hand size, rounding), pool weighting, and Doping's 'for each glass you have drunk' scope (total turn glasses vs round glasses) are not traced. - `_ZN2dg8gameplay3bar20unresolved_mechanicsEv`
- `0x520aaf` Proven: FillRankRequiredAlcohol 0x144dcfc10 (Fixed/OffsetFromAlcoholMax/percentage, clamp>=0, prefix max), GetEffectiveTrickRank 0x144dce5f0, GetEffectiveTrickRequiredAlcohol 0x144dce860, GetRankRequirementOffset 0x144dce9d0. Remaining: who writes SoulSubsystem+0x2bc (rule 0009 +20 hypothesis), runt - `_ZN2dg8gameplay3bar20unresolved_mechanicsEv`
- `0x535a6d` Buff/debuff cards are typed bAutoRemove=true, AutoRemoveRemainTurn=2, localized 'disappears after two turns', but whether the tick happens at turn end before/after the next draw or when the Fam rule changes is not traced. - `_ZN2dg8gameplay3bar20unresolved_mechanicsEv`
- `0x542ddb` Exposed as typed MainRuleDef scalars and catalog entries; no invented runtime is implemented. Disabled rules are rejected by fam_rule_eligible. - `_ZN2dg8gameplay3bar20unresolved_mechanicsEv`
- `0x54768b` The pattern counts (StrongDrinkCount/WeakDrinkCount) are typed, but sampling with vs without replacement, weighting by BottleOption weight, and slot ordering in the 3-glass deck are unverified. - `_ZN2dg8gameplay3bar20unresolved_mechanicsEv`
- `0x54dd4e` describe_fam_rule exposes chaos_trick/hangover/blind_shuffle flags and a caller can implement hand rewrites using draw_random_skill; no invented random hand rewrite is performed by this module. - `_ZN2dg8gameplay3bar20unresolved_mechanicsEv`

**scoring (7)**
- `0x5077ab` Gauge audio bytecode order and delegates recovered; live playback order capture pending. - `_ZN2dg8gameplay7scoring20unresolved_mechanicsEv`
- `0x511699` AddCoin/SetCoin helper, event scripts and AddCoinBattleWin_C bytecode recovered; BustPlayer K2 branches and live draw/lose capture pending. - `_ZN2dg8gameplay7scoring20unresolved_mechanicsEv`
- `0x52e629` Predicate and widget Tick/slide/fade are recovered; live overkill win overlay visibility/timeline capture pending. - `_ZN2dg8gameplay7scoring20unresolved_mechanicsEv`
- `0x530d6e` Retry text resolver, IsLevelUpOnly byte +0x328, retry options and growth setup recovered; ShowGrowthScreenLeftOnly body and option-byte writers pending. - `_ZN2dg8gameplay7scoring20unresolved_mechanicsEv`
- `0x53364c` Core DA_MainGameRule ctor defaults and 7 HardModifiers 1.0f defaults recovered; remaining property values and live CDO dump pending. - `_ZN2dg8gameplay7scoring20unresolved_mechanicsEv`
- `0x538569` Thresholds, effective rank, required alcohol and skill-map ops recovered; RankAdjustmentHelper soul writer and percent branch pending. - `_ZN2dg8gameplay7scoring20unresolved_mechanicsEv`
- `0x552c0d` PlayRate = CountUpLength * EndTime / AlcoholUpdateEffectDuration recovered with default 1.0; duration value source pending. - `_ZN2dg8gameplay7scoring20unresolved_mechanicsEv`

**search (4)**
- `0x508a0c` C++ search module implements serialized EventScript flows plus data-driven availability; script-less actors dispatch to BlueprintOnly with InteractBlueprintUnhandled (no invented script); p06 oracle carries bp_reward_interaction decision tables. - `_ZN2dg8gameplay6search20unresolved_mechanicsEv`
- `0x52c5a1` Residual C10: ignore flag bits +0x170 & 4 are inferred and the full collision-channel fallback matrix/world actor transforms are not emulated. - `_ZN2dg8gameplay6search20unresolved_mechanicsEv`
- `0x5590c0` Every execution follows the script literal (+50) unless hooks rabbit_reward_allowed denies; memo default false via hook rabbit_has_memo (host supplies the runtime entry lookup); no consumed flag is invented. - `_ZN2dg8gameplay6search20unresolved_mechanicsEv`
- `0x55932e` execute_interaction keeps script-less reward actors as BlueprintOnly with InteractBlueprintUnhandled (no dedicated DA script exists; no script body is invented); WallMirror/ToiletMirror fixed-spot offers come from soul FixedSpotCandidates; p06 oracle covers reward_effect_decision vectors. - `_ZN2dg8gameplay6search20unresolved_mechanicsEv`

### Disabled video backend strings (5)
- `0x52d30f` FFmpeg software decode hook is not compiled in this build (FFmpeg development files were not found at configure time)
- `0x548a56` no PS4 decode backend available: no software decoder (FFmpeg or OpenH264) is built and hardware-videodec2 is not enabled
- `0x548acf` hardware-videodec2 not enabled and software fallback was disabled by the caller
- `0x54aca4` DG_VIDEO_ENABLE_OPENH264=OFF: OpenH264 software decode hook not compiled in this build
- `0x55a1b3` hardware-videodec2 not enabled and software-ffmpeg is not available

### Render limitations (2)
- `0x509250` ps4 gnm capture is not implemented: the R8G8B8A8_SRGB render targets are tiled and require sceGpa detiling (or GPU copy to linear memory) before CPU readback - `_ZNK2dg6render12_GLOBAL__N_116Ps4GnmDeviceImpl12captureFrameERNSt3__16vectorIhNS3_9allocatorIhEEEEPNS3_12basic_stringIcNS3_11char_traitsIcEENS5_IcEEEE`
- `0x53664b` ps4 gnm device: msaa_samples must be 1 (MSAA render targets are not implemented) - `_ZN2dg6render12_GLOBAL__N_116Ps4GnmDeviceImpl10initializeERKNS0_15GnmDeviceConfigEPNSt3__112basic_stringIcNS6_11char_traitsIcEENS6_9allocatorIcEEEE`

### Synthetic/mock strings (2)
- `0x506439` unknown synthetic widget type " - `_ZN2dg2ui12_GLOBAL__N_116SyntheticBuilder10build_nodeERKNS0_9JsonValueEiRKNSt3__112basic_stringIcNS6_11char_traitsIcEENS6_9allocatorIcEEEENS0_10WidgetKindEib`
- `0x531847` synthetic media failure - `_ZN2dg8gameplay4boot24SyntheticBootMediaPlayer11set_failureEbNSt3__112basic_stringIcNS3_11char_traitsIcEENS3_9allocatorIcEEEE`

## 4. Loaded string overlap and token coverage

- exe unique ASCII=95347, ELF unique ASCII=10377, exact shared=623 (6.00% of ELF), casefold-shared=799.
- UTF-16LE: exe unique=80267, ELF=2, shared=1.

| token | exe strings | ELF strings | shared exact strings |
|---|---:|---:|---:|
| EventScript | 6 | 12 | 0 |
| Bacchus | 72 | 75 | 7 |
| Fam | 206 | 298 | 38 |
| Drink | 172 | 152 | 16 |
| Skill | 195 | 143 | 8 |
| Search | 204 | 173 | 36 |
| Widget | 543 | 35 | 8 |
| Movie | 482 | 30 | 1 |
| Localize | 29 | 60 | 0 |
| /Game | 6 | 59 | 1 |
| Boot.umap | 0 | 8 | 0 |
| CS_EVENT | 0 | 42 | 0 |
| app0 | 0 | 26 | 0 |
| shader | 42 | 13 | 0 |
| OpenH264 | 0 | 4 | 0 |
| FFmpeg | 0 | 4 | 0 |
| T_PRERENDER | 0 | 10 | 0 |
| Gnm | 0 | 15 | 0 |
| sceGnm | 0 | 10 | 0 |
| Save | 137 | 32 | 1 |
| Result | 592 | 33 | 0 |
| Overkill | 4 | 49 | 2 |
| FamSkill | 33 | 61 | 4 |
| Unreal | 17 | 0 | 0 |
| Gameplay | 642 | 59 | 0 |
| Blueprint | 161 | 19 | 0 |
| UMG | 75 | 0 | 0 |
| SaveGame | 13 | 2 | 0 |
| Audio | 489 | 41 | 0 |
| Cue | 127 | 9 | 0 |
| Video | 43 | 83 | 0 |
| Frame | 592 | 28 | 4 |
| logo | 1 | 31 | 0 |

Longest shared exact ASCII strings (top 15):
- (200) `0001020304050607080910111213141516171819202122232425262728293031323334353637383940414243444546474849505152535455565758596061626364656667686970717273747576777879`
- (54) `EBCS_SearchModeInteractPointID::ToiletPaintingDoorSide`
- (51) `EBCS_SearchModeInteractPointID::RabbitUnderFamTable`
- (50) `EBCS_RankRequiredAlcoholMode::OffsetFromAlcoholMax`
- (50) `EBCS_SearchModeInteractPointID::RabbitFamRoomChair`
- (49) `EBCS_SearchModeInteractPointID::FamRoomDoorInside`
- (49) `EBCS_SearchModeInteractPointID::RabbitFamRoomSide`
- (49) `EBCS_SearchModeInteractPointID::RabbitTreasureBox`
- (48) `EBCS_SearchModeInteractPointID::FamRoomDocuments`
- (48) `EBCS_SearchModeInteractPointID::RabbitArmorStool`
- (47) `EBCS_SearchModeInteractPointID::FamRoomPainting`
- (46) `EBCS_SearchModeInteractPointID::RabbitBarTable`
- (46) `EBCS_SearchModeInteractPointID::SpecialPoint00`
- (46) `EBCS_SearchModeInteractPointID::ToiletPainting`
- (45) `EBCS_SearchModeInteractPointID::GramophoneBox`

## 5. Candidate-tree original-exe VA citations

- Regex `(?<![0-9A-Za-z_])0x14[0-9a-fA-F]{7}\b` (excludes 8-digit 0x14xxxxxx SHA-256 constants); scanned dirs ['src', 'analysis', 'tools', 'reports', 'tests', 'docs', 'schemas'].
- Files scanned=2336; files with citations=389; citations=105351; distinct VAs=21140; valid=105351; invalid=0.
- Valid citations by PE section: {'(image_base)': 185, '.data': 1132, '.msvcjmc': 2, '.pdata': 3, '.rdata': 7756, '.reloc': 2, '.rsrc': 2, '.text': 96267, '_RDATA': 2}.

| top dir | files | files w/ cites | citations | distinct VAs | valid | invalid |
|---|---:|---:|---:|---:|---:|---:|
| src | 616 | 53 | 1800 | 736 | 1800 | 0 |
| analysis | 554 | 78 | 76727 | 20562 | 76727 | 0 |
| tools | 390 | 88 | 8623 | 2513 | 8623 | 0 |
| reports | 354 | 82 | 2740 | 1304 | 2740 | 0 |
| tests | 277 | 56 | 8029 | 2434 | 8029 | 0 |
| docs | 132 | 31 | 7431 | 2226 | 7431 | 0 |
| schemas | 13 | 1 | 1 | 1 | 1 | 0 |

| src module | files | files w/ cites | citations | distinct VAs | PS4 linked targets | excluded targets |
|---|---:|---:|---:|---:|---|---|
| assets | 13 | 0 | 0 | 0 | dgpack | - |
| audio | 34 | 0 | 0 | 0 | dg_audio | dg_audio_service |
| avsync | 13 | 0 | 0 | 0 | dg_avsync | - |
| boot_harness | 6 | 1 | 10 | 10 | - | dg_boot_harness, dg_boot_harness_cli |
| bootslice | 3 | 0 | 0 | 0 | dg_boot_slice | dg_boot_slice_cli |
| core | 23 | 0 | 0 | 0 | - | - |
| event_runtime | 9 | 0 | 0 | 0 | dg_event_runtime | - |
| gameplay | 60 | 30 | 938 | 371 | dg_fam_runtime, dg_gameplay_data, dg_gameplay_rules, dg_gameplay_session, dg_scoring, dg_search_collection, dg_search_native_placement, dg_search_p16_agent39, dg_search_runtime | dg_bar_runtime, dg_game_menu_flow, dg_native_script_effects |
| host | 2 | 0 | 0 | 0 | - | - |
| host_av | 5 | 0 | 0 | 0 | - | dg_host_av, dg_host_av_cli |
| input | 30 | 0 | 0 | 0 | dg_input | - |
| loc_ui | 11 | 0 | 0 | 0 | dg_loc_ui, dg_loc_ui_boot | dg_loc_ui_report, loc_ui_audit |
| main.cpp | 1 | 0 | 0 | 0 | - | - |
| perf | 4 | 0 | 0 | 0 | - | dg_perf, dg_perf_ps4_sample |
| persistence | 10 | 0 | 0 | 0 | dg_persistence | - |
| platform | 50 | 0 | 0 | 0 | dg_platform | - |
| playthrough | 3 | 0 | 0 | 0 | - | dg_playthrough, dg_playthrough_core |
| probe | 5 | 0 | 0 | 0 | - | dg_ps4_probe |
| ps4_app | 15 | 0 | 0 | 0 | dg_ps4_app | - |
| render | 48 | 0 | 0 | 0 | dg_render | dg_ps4_video_smoke_host, dg_scene3d, dg_scene3d_cli |
| replay | 22 | 0 | 0 | 0 | dg_replay | dg_regression_runner, dg_replay_cli |
| runtime | 32 | 0 | 0 | 0 | dg_video_runtime | - |
| save | 31 | 3 | 5 | 4 | dg_save | - |
| scoring_ui | 4 | 2 | 39 | 30 | - | dg_scoring_ui |
| settings_ui | 8 | 0 | 0 | 0 | - | dg_settings_ui |
| slice | 5 | 0 | 0 | 0 | - | dg_slice, dg_vertical_slice |
| story | 21 | 12 | 768 | 346 | dg_story | - |
| text | 20 | 0 | 0 | 0 | dg_text | - |
| ui | 93 | 5 | 40 | 20 | dg_ui | - |
| video | 35 | 0 | 0 | 0 | dg_video | - |

Top cited VAs: 0x144480680x2542(.text); 0x141148e30x1596(.text); 0x144479830x1318(.text); 0x144486b30x1235(.text); 0x14141a2a0x1120(.text); 0x144486d60x1061(.text); 0x1444862d0x1015(.text); 0x144d56700x856(.text); 0x1414cf160x770(.text); 0x14448a1d0x754(.text).

### Source unresolved_mechanics() table cross-check
- `src/gameplay/bar_rules.cpp`: 16 entries (U03, U04, U05, U06, U07, U08, U09, U12, U14, U16, U17, U18, U19, U20, U21, U24)
- `src/gameplay/scoring.cpp`: 9 entries (U10, U11, U12, U13, U14, U16, U17, U19, U20)
- `src/gameplay/search_collection.cpp`: 21 entries (U01, U02, U03, U04, U05, U06, U07, U08, U09, U10, U11, U12, U13, U14, U15, U16, U17, U18, U19, U20, U21)

## 6. CMake PS4 link closure (DG_TARGET_PS4=ON)

- Targets parsed=62; closure from `drunken_goddess`=34: dg_audio, dg_avsync, dg_bar_rules, dg_boot_sequence, dg_boot_slice, dg_core, dg_core_state, dg_event_runtime, dg_fam_runtime, dg_gameplay_data, dg_gameplay_rules, dg_gameplay_session, dg_input, dg_loc_ui, dg_loc_ui_boot, dg_persistence, dg_platform, dg_ps4_app, dg_render, dg_replay, dg_save, dg_scoring, dg_search_collection, dg_search_native_placement, dg_search_p16_agent39, dg_search_runtime, dg_story, dg_text, dg_ui, dg_video, dg_video_runtime, dg_warnings, dgpack, drunken_goddess.
- Excluded targets (28) with exe-VA-citing source modules flagged above: dg_audio_service(src/audio/CMakeLists.txt), dg_bar_runtime(src/gameplay/CMakeLists.txt), dg_boot_harness(src/boot_harness/CMakeLists.txt), dg_boot_harness_cli(src/boot_harness/CMakeLists.txt), dg_boot_slice_cli(src/bootslice/CMakeLists.txt), dg_fam_integration(CMakeLists.txt), dg_game_menu_flow(src/gameplay/CMakeLists.txt), dg_headless_loop(src/CMakeLists.txt), dg_host_av(src/host_av/CMakeLists.txt), dg_host_av_cli(src/host_av/CMakeLists.txt), dg_loc_ui_report(src/loc_ui/CMakeLists.txt), dg_native_script_effects(src/gameplay/CMakeLists.txt), dg_perf(src/perf/CMakeLists.txt), dg_perf_ps4_sample(src/perf/CMakeLists.txt), dg_playthrough(src/playthrough/CMakeLists.txt), dg_playthrough_core(src/playthrough/CMakeLists.txt), dg_ps4_probe(src/probe/CMakeLists.txt), dg_ps4_video_smoke_host(src/render/CMakeLists.txt), dg_regression_runner(src/replay/CMakeLists.txt), dg_replay_cli(src/replay/CMakeLists.txt), dg_scene3d(src/render/CMakeLists.txt), dg_scene3d_cli(src/render/CMakeLists.txt), dg_scoring_ui(src/scoring_ui/CMakeLists.txt), dg_settings_ui(src/settings_ui/CMakeLists.txt), dg_slice(src/slice/CMakeLists.txt), dg_telemetry_demo(src/CMakeLists.txt), dg_vertical_slice(src/slice/CMakeLists.txt), loc_ui_audit(src/loc_ui/CMakeLists.txt).

## 7. Limitations / next probes

- No PS4 console was exercised; everything here is host-side static evidence (binary bytes, ELF headers/symbols/relocations, PE structure, candidate tree).
- Original exe has no COFF symbols; mapping original pseudocode functions to port functions relies on exe VA citations in source/analysis, which were validated only for address range/section, not for semantic equivalence (owned by P02-C).
- Call/data-pointer xref counts are byte-scan heuristics (not a full disassembler).
- Re-run this tool when a new candidate ELF is produced; pins would need updating.

## 8. Reproduce

```
python tools/ps4/par02/agent33/audit_p02a_elf_exe_coverage.py \
  --original-exe <original exe> --elf <candidate elf> \
  --tree <candidate source tree> --out-dir reports/evidence/par02/agent33
```


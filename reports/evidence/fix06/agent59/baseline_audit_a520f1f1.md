# fix06 PS4 closure / no-mock audit

- Tool: `fix06-agent59-audit-v3`
- Tree: `C:\dgps4-a59\work\fix06_a59\base_p95`
- ELF: `C:\dgps4-a59\work\fix06_a59\build_base_p95\bin\drunken_goddess`
- ELF SHA-256: `5c809cc4a2b3b81d56f026bd166eceed94d7561fc09ae6499423234c670493dd` (8235336 bytes)
- Verdict: **FAIL**

## CMake PS4 link closure

- targets in graph: 62; closure of `drunken_goddess`: 34 targets; closure sources: 210 (210 C/C++)
- closure: `drunken_goddess, dg_core, dg_platform, dg_warnings, dg_ps4_app, dgpack, dg_persistence, dg_boot_sequence, dg_core_state, dg_save, dg_video_runtime, dg_text, dg_render, dg_video, dg_avsync, dg_audio, dg_input, dg_story, dg_event_runtime, dg_fam_runtime, dg_bar_rules, dg_scoring, dg_gameplay_data, dg_search_collection, dg_gameplay_rules, dg_search_runtime, dg_search_native_placement, dg_search_p16_agent39, dg_gameplay_session, dg_boot_slice, dg_ui, dg_loc_ui_boot, dg_loc_ui, dg_replay`
- host-only `dg_boot_harness`: present_in_graph=True excluded_for_ps4=False in_ps4_closure=False
- host-only `dg_boot_harness_cli`: present_in_graph=True excluded_for_ps4=False in_ps4_closure=False
- host-only `dg_scoring_ui`: present_in_graph=True excluded_for_ps4=False in_ps4_closure=False

## Default PS4 gameplay path

- enable_gameplay assignments in ps4_entry.cpp: `['true']`
- launch_gameplay found: True
- launch_gameplay blocking identifiers: `['run_full_round_scenario']`
- launch_gameplay real service markers: `[]`
- closure .cpp preprocessed (DG_TARGET_PS4=1): 210
- VIOLATION: PS4 launch_gameplay active body calls blocking mock/memory/synthetic API: run_full_round_scenario
- VIOLATION: PS4 launch_gameplay active body wires no real recovered service (story/search/persistence/real adapters); empty or stub path
- VIOLATION: active PS4 closure source src/bootslice/boot_slice.cpp references blocking identifiers: MemoryBootSaveStore
- VIOLATION: active PS4 closure source src/event_runtime/src/condition_providers.cpp references blocking identifiers: MockConditionProvider
- VIOLATION: active PS4 closure source src/gameplay/boot_sequence.cpp references blocking identifiers: MemoryBootAssetSource, MemoryBootSaveStore, SyntheticBootMediaPlayer
- VIOLATION: active PS4 closure source src/gameplay/main_game_session.cpp references blocking identifiers: MemoryGameMenuService, MemoryMapNavigationService, MemoryPresentationService, MemoryProgressService, MemoryScriptRunner, MemorySearchModeService, run_full_round_scenario
- VIOLATION: active PS4 closure source src/ps4_app/runtime_engine.cpp references blocking identifiers: run_full_round_scenario
- VIOLATION: active PS4 closure source src/ui/runtime/ui_model.cpp references blocking identifiers: SyntheticBuilder, build_synthetic_screen, load_synthetic_screen
- VIOLATION: active PS4 closure source src/ui/runtime/ui_screen_runtime.cpp references blocking identifiers: load_synthetic_screen
- warning: src/ps4_app/ps4_entry.cpp has no active launchGameplay reference

## Ninja build closure (ground truth)

- inputs: 453; objects: 210; sources: 210; host-only sources in closure: 0

## ELF symbol audit

- symbols: 18074; blocking symbols: 216
- `memory_script_runner`: 19 (defined=19 undefined=0) e.g. `_ZNSt3__16vectorIN2dg8gameplay7session18MemoryScriptRunner7PendingENS_9allocatorIS5_EEED2Ev`
- `memory_services`: 101 (defined=101 undefined=0) e.g. `_ZN2dg8gameplay7session21MemoryProgressService13add_battle_xpEi`
- `synthetic_boot_media`: 20 (defined=20 undefined=0) e.g. `_ZN2dg8gameplay4boot24SyntheticBootMediaPlayerC2Ed`
- `memory_boot_fixtures`: 51 (defined=51 undefined=0) e.g. `_ZNSt3__111make_sharedIN2dg8gameplay4boot19MemoryBootSaveStoreEJEEENS_9enable_ifIXntsr8is_arrayIT_EE5valueENS_10shared_ptrIS6_EEE4typeEDpOT0_`
- `mock_provider`: 7 (defined=7 undefined=0) e.g. `_ZNK2dg13event_runtime21MockConditionProvider8evaluateERKNS0_14ConditionQueryE`
- `run_full_round_scenario`: 14 (defined=14 undefined=0) e.g. `_ZTVNSt3__110__function6__funcIZN2dg8gameplay7session23run_full_round_scenarioEmE3$_0NS_9allocatorIS5_EEFbRKNS4_14SessionContextEEEE`
- `synthetic_screen`: 4 (defined=4 undefined=0) e.g. `_ZN2dg2ui12_GLOBAL__N_116SyntheticBuilder10build_nodeERKNS0_9JsonValueEiRKNSt3__112basic_stringIcNS6_11char_traitsIcEENS6_9allocatorIcEEEENS0_10WidgetKindEib`
- VIOLATION: 19 blocking memory_script_runner symbol(s) in PS4 ELF (defined=19 undefined=0)
- VIOLATION: 101 blocking memory_services symbol(s) in PS4 ELF (defined=101 undefined=0)
- VIOLATION: 20 blocking synthetic_boot_media symbol(s) in PS4 ELF (defined=20 undefined=0)
- VIOLATION: 51 blocking memory_boot_fixtures symbol(s) in PS4 ELF (defined=51 undefined=0)
- VIOLATION: 7 blocking mock_provider symbol(s) in PS4 ELF (defined=7 undefined=0)
- VIOLATION: 14 blocking run_full_round_scenario symbol(s) in PS4 ELF (defined=14 undefined=0)
- VIOLATION: 4 blocking synthetic_screen symbol(s) in PS4 ELF (defined=4 undefined=0)

## Violations summary

- PS4 launch_gameplay active body calls blocking mock/memory/synthetic API: run_full_round_scenario
- PS4 launch_gameplay active body wires no real recovered service (story/search/persistence/real adapters); empty or stub path
- active PS4 closure source src/bootslice/boot_slice.cpp references blocking identifiers: MemoryBootSaveStore
- active PS4 closure source src/event_runtime/src/condition_providers.cpp references blocking identifiers: MockConditionProvider
- active PS4 closure source src/gameplay/boot_sequence.cpp references blocking identifiers: MemoryBootAssetSource, MemoryBootSaveStore, SyntheticBootMediaPlayer
- active PS4 closure source src/gameplay/main_game_session.cpp references blocking identifiers: MemoryGameMenuService, MemoryMapNavigationService, MemoryPresentationService, MemoryProgressService, MemoryScriptRunner, MemorySearchModeService, run_full_round_scenario
- active PS4 closure source src/ps4_app/runtime_engine.cpp references blocking identifiers: run_full_round_scenario
- active PS4 closure source src/ui/runtime/ui_model.cpp references blocking identifiers: SyntheticBuilder, build_synthetic_screen, load_synthetic_screen
- active PS4 closure source src/ui/runtime/ui_screen_runtime.cpp references blocking identifiers: load_synthetic_screen
- 19 blocking memory_script_runner symbol(s) in PS4 ELF (defined=19 undefined=0)
- 101 blocking memory_services symbol(s) in PS4 ELF (defined=101 undefined=0)
- 20 blocking synthetic_boot_media symbol(s) in PS4 ELF (defined=20 undefined=0)
- 51 blocking memory_boot_fixtures symbol(s) in PS4 ELF (defined=51 undefined=0)
- 7 blocking mock_provider symbol(s) in PS4 ELF (defined=7 undefined=0)
- 14 blocking run_full_round_scenario symbol(s) in PS4 ELF (defined=14 undefined=0)
- 4 blocking synthetic_screen symbol(s) in PS4 ELF (defined=4 undefined=0)

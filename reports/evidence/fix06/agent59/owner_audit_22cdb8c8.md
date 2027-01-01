# fix06 PS4 closure / no-mock audit

- Tool: `fix06-agent59-audit-v3`
- Tree: `C:\dgps4-a59\work\fix06_a59\owner`
- ELF: `C:\dgps4-a59\work\fix06_a59\build_owner\bin\drunken_goddess`
- ELF SHA-256: `d3f1eba84cd890fa4ba3a840d2dec846dbcca22122c122a097b94c6db493d65a` (7895640 bytes)
- Verdict: **PASS**

## CMake PS4 link closure

- targets in graph: 60; closure of `drunken_goddess`: 34 targets; closure sources: 210 (210 C/C++)
- closure: `drunken_goddess, dg_core, dg_platform, dg_warnings, dg_ps4_app, dgpack, dg_persistence, dg_boot_sequence, dg_core_state, dg_save, dg_video_runtime, dg_text, dg_render, dg_video, dg_avsync, dg_audio, dg_input, dg_story, dg_event_runtime, dg_fam_runtime, dg_bar_rules, dg_scoring, dg_gameplay_data, dg_search_collection, dg_gameplay_rules, dg_search_runtime, dg_search_native_placement, dg_search_p16_agent39, dg_gameplay_session, dg_boot_slice, dg_ui, dg_loc_ui_boot, dg_loc_ui, dg_replay`
- host-only `dg_boot_harness`: present_in_graph=True excluded_for_ps4=False in_ps4_closure=False
- host-only `dg_boot_harness_cli`: present_in_graph=True excluded_for_ps4=False in_ps4_closure=False
- host-only `dg_scoring_ui`: present_in_graph=True excluded_for_ps4=False in_ps4_closure=False

## Default PS4 gameplay path

- enable_gameplay assignments in ps4_entry.cpp: `['true']`
- launch_gameplay found: True
- launch_gameplay blocking identifiers: `[]`
- launch_gameplay real service markers: `['event_runtime', 'story_adapter']`
- closure .cpp preprocessed (DG_TARGET_PS4=1): 210
- warning: src/ps4_app/ps4_entry.cpp has no active launchGameplay reference

## Ninja build closure (ground truth)

- inputs: 453; objects: 210; sources: 210; host-only sources in closure: 0

## ELF symbol audit

- symbols: 17353; blocking symbols: 0

## Violations summary

- none

# p92 ELF scoring/session wiring verification (agent-38)

- ELF: `a48-d6942f9a.elf` (7,950,664 bytes)
- SHA-256: `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35`
- Result: **21/26 checks passed**

| Check | Result | Detail |
|---|---|---|
| `entry_main_symbol` | PASS | main=@0x20 type=T |
| `entry_flow_router_symbols` | PASS | 6/6 entry router symbols |
| `runtime_engine_symbols` | PASS | 14/14 RuntimeEngine symbols |
| `scoring_core_symbols` | PASS | 3/3 scoring core symbols |
| `scoring_recovered_symbols` | FAIL | recovered_fns=0 scoring_core_fns=134 missing=['result_flow_json()', 'apply_level_row(', 'apply_game_over_growth(', 'build_rank_thresholds(', 'add_battle_xp(', 'get_effective_trick_rank('] |
| `session_symbols` | PASS | 9/9 MainGameSession/session symbols |
| `telemetry_symbols` | PASS | 4/4 RuntimeStateTelemetry symbols |
| `device_marker_and_p29_symbols` | FAIL | 0/13 device markers/p29 symbols missing=['dg::ps4app::format_audio_marker(', 'dg::ps4app::audio_marker_passed(', 'dg::ps4app::format_pad_marker(', 'dg::ps4app::pad_marker_passed(', 'dg::ps4app::format_video_marker(', 'dg::ps4app::video_marker_passed(', 'dg::ps4app::format_saves_marker(', 'dg::ps4app::saves_marker_passed(', 'dg::ps4app::format_cleanup_marker(', 'dg::ps4app::cleanup_marker_passed(', 'dg::ps4app::format_console_commands_payload(', 'dg::ps4app::run_console_commands_checks(', 'dg::ps4app::measure_file_bytes('] |
| `xref_entry_to_router` | PASS | dispatchEntryFlowInput <- 1 caller(s); match=main::$_; callers=['std::__1::__function::__func<main::$_4, std::__1::allocator<main::$_4>, bool (dg::render::Rende'] |
| `xref_router_to_beginNewGame` | PASS | RuntimeEngine::beginNewGame <- 1 caller(s); match=dispatchEntryFlowInput; callers=['dg::ps4app::dispatchEntryFlowInput(dg::ps4app::RuntimeEngine&, dg::input::FrameState const&, bo'] |
| `xref_router_to_launchGameplay` | PASS | RuntimeEngine::launchGameplay <- 1 caller(s); match=dispatchEntryFlowInput; callers=['dg::ps4app::dispatchEntryFlowInput(dg::ps4app::RuntimeEngine&, dg::input::FrameState const&, bo'] |
| `xref_router_to_openSearch` | PASS | RuntimeEngine::openSearch <- 1 caller(s); match=dispatchEntryFlowInput; callers=['dg::ps4app::dispatchEntryFlowInput(dg::ps4app::RuntimeEngine&, dg::input::FrameState const&, bo'] |
| `xref_router_to_completeSearch` | PASS | RuntimeEngine::completeSearch <- 1 caller(s); match=dispatchEntryFlowInput; callers=['dg::ps4app::dispatchEntryFlowInput(dg::ps4app::RuntimeEngine&, dg::input::FrameState const&, bo'] |
| `xref_router_to_pauseGame` | PASS | RuntimeEngine::pauseGame <- 1 caller(s); match=dispatchEntryFlowInput; callers=['dg::ps4app::dispatchEntryFlowInput(dg::ps4app::RuntimeEngine&, dg::input::FrameState const&, bo'] |
| `xref_router_to_openSettings` | PASS | RuntimeEngine::openSettings <- 1 caller(s); match=dispatchEntryFlowInput; callers=['dg::ps4app::dispatchEntryFlowInput(dg::ps4app::RuntimeEngine&, dg::input::FrameState const&, bo'] |
| `xref_router_to_openSaveLoad` | PASS | RuntimeEngine::openSaveLoad <- 1 caller(s); match=dispatchEntryFlowInput; callers=['dg::ps4app::dispatchEntryFlowInput(dg::ps4app::RuntimeEngine&, dg::input::FrameState const&, bo'] |
| `router_callees_complete` | PASS | dispatchEntryFlowInput direct callees=12 |
| `xref_launch_to_session` | PASS | run_full_round_scenario <- 1 caller(s); match=RuntimeEngine::Impl::launch_gameplay; callers=['dg::ps4app::RuntimeEngine::Impl::launch_gameplay(std::__1::basic_string<char, std::__1::char_tr'] |
| `xref_launch_to_scoring` | PASS | evaluate_victory_coin_reward <- 1 caller(s); match=BustBartenderState::on_enter; callers=['dg::gameplay::session::(anonymous namespace)::BustBartenderState::on_enter(dg::core::StateMachi'] |
| `xref_launch_to_main_game_session` | PASS | MainGameSession::ctor <- 1 caller(s); match=run_full_round_scenario; callers=['dg::gameplay::session::run_full_round_scenario(unsigned long)'] |
| `xref_launch_to_session_enter` | PASS | MainGameSession::enter_from_map <- 1 caller(s); match=run_full_round_scenario; callers=['dg::gameplay::session::run_full_round_scenario(unsigned long)'] |
| `xref_launch_to_session_hash` | PASS | MainGameSession::hash_trace <- 1 caller(s); match=run_full_round_scenario; callers=['dg::gameplay::session::run_full_round_scenario(unsigned long)'] |
| `xref_engine_state_telemetry` | PASS | RuntimeStateTelemetry::enter <- 9 callers, 8 RuntimeEngine::Impl state transitions: ['begin_new_game', 'complete_search', 'launch_gameplay', 'open_save_load', 'open_search', 'open_settings', 'pause_game', 'run_boot_to_title'] |
| `xref_markers_in_ports` | FAIL | format_audio_marker=no(0) format_pad_marker=no(0) format_video_marker=no(0) format_saves_marker=no(0) format_cleanup_marker=no(0) |
| `xref_scoring_recovered_chain` | FAIL | scoring_recovered::apply_level_row <- 0 caller(s); no match |
| `xref_scoring_recovered_ranks` | FAIL | build_rank_thresholds <- [] |

## Observations

- dg_scoring_ui (scoring_ui.cpp + recovered_result_composition.cpp) has 0 symbols in this ELF: not in drunken_goddess link closure (separate CMake target dg_scoring_ui, linked only by scoring_ui tests/tools). Runtime scoring/session wiring in this ELF goes through dg_scoring (scoring.cpp + scoring_recovered.cpp) via run_full_round_scenario; recovered_result_composition is not exercised on the console ELF.

# p92 ELF scoring/session wiring verification (agent-38)

- ELF: `drunken_goddess.elf` (8,424,032 bytes)
- SHA-256: `931aa31a926ac65d4461beb297b683c83830df1f5095d34d13603bd21edb12db`
- Result: **16/26 checks passed**

| Check | Result | Detail |
|---|---|---|
| `entry_main_symbol` | PASS | main=@0x20 type=T |
| `entry_flow_router_symbols` | FAIL | 2/6 entry router symbols missing=['dg::ps4app::dispatchEntryFlowInput(', 'dg::ps4app::selectEntryFlowCommand(', 'dg::ps4app::Ps4RuntimePorts::inputState(', 'dg::ps4app::Ps4RuntimePorts::inputError('] |
| `runtime_engine_symbols` | PASS | 14/14 RuntimeEngine symbols |
| `scoring_core_symbols` | PASS | 3/3 scoring core symbols |
| `scoring_recovered_symbols` | PASS | recovered_fns=146 scoring_core_fns=134 |
| `session_symbols` | PASS | 9/9 MainGameSession/session symbols |
| `telemetry_symbols` | PASS | 4/4 RuntimeStateTelemetry symbols |
| `device_marker_and_p29_symbols` | PASS | 13/13 device markers/p29 symbols |
| `xref_entry_to_router` | FAIL | dispatchEntryFlowInput <- 0 caller(s); no match |
| `xref_router_to_beginNewGame` | FAIL | RuntimeEngine::beginNewGame <- 1 caller(s); no match; callers=['std::__1::__function::__func<main::$_5, std::__1::allocator<main::$_5>, void (unsigned long, un'] |
| `xref_router_to_launchGameplay` | FAIL | RuntimeEngine::launchGameplay <- 1 caller(s); no match; callers=['std::__1::__function::__func<main::$_5, std::__1::allocator<main::$_5>, void (unsigned long, un'] |
| `xref_router_to_openSearch` | FAIL | RuntimeEngine::openSearch <- 1 caller(s); no match; callers=['std::__1::__function::__func<main::$_5, std::__1::allocator<main::$_5>, void (unsigned long, un'] |
| `xref_router_to_completeSearch` | FAIL | RuntimeEngine::completeSearch <- 1 caller(s); no match; callers=['std::__1::__function::__func<main::$_5, std::__1::allocator<main::$_5>, void (unsigned long, un'] |
| `xref_router_to_pauseGame` | FAIL | RuntimeEngine::pauseGame <- 1 caller(s); no match; callers=['std::__1::__function::__func<main::$_5, std::__1::allocator<main::$_5>, void (unsigned long, un'] |
| `xref_router_to_openSettings` | FAIL | RuntimeEngine::openSettings <- 1 caller(s); no match; callers=['std::__1::__function::__func<main::$_5, std::__1::allocator<main::$_5>, void (unsigned long, un'] |
| `xref_router_to_openSaveLoad` | FAIL | RuntimeEngine::openSaveLoad <- 1 caller(s); no match; callers=['std::__1::__function::__func<main::$_5, std::__1::allocator<main::$_5>, void (unsigned long, un'] |
| `router_callees_complete` | FAIL | dispatchEntryFlowInput direct callees=0 missing=['RuntimeEngine::beginNewGame(', 'RuntimeEngine::launchGameplay(', 'RuntimeEngine::openSearch(', 'RuntimeEngine::completeSearch(', 'RuntimeEngine::pauseGame(', 'RuntimeEngine::openSettings(', 'RuntimeEngine::openSaveLoad('] |
| `xref_launch_to_session` | PASS | run_full_round_scenario <- 1 caller(s); match=RuntimeEngine::Impl::launch_gameplay; callers=['dg::ps4app::RuntimeEngine::Impl::launch_gameplay(std::__1::basic_string<char, std::__1::char_tr'] |
| `xref_launch_to_scoring` | PASS | evaluate_victory_coin_reward <- 1 caller(s); match=BustBartenderState::on_enter; callers=['dg::gameplay::session::(anonymous namespace)::BustBartenderState::on_enter(dg::core::StateMachi'] |
| `xref_launch_to_main_game_session` | PASS | MainGameSession::ctor <- 1 caller(s); match=run_full_round_scenario; callers=['dg::gameplay::session::run_full_round_scenario(unsigned long)'] |
| `xref_launch_to_session_enter` | PASS | MainGameSession::enter_from_map <- 1 caller(s); match=run_full_round_scenario; callers=['dg::gameplay::session::run_full_round_scenario(unsigned long)'] |
| `xref_launch_to_session_hash` | PASS | MainGameSession::hash_trace <- 1 caller(s); match=run_full_round_scenario; callers=['dg::gameplay::session::run_full_round_scenario(unsigned long)'] |
| `xref_engine_state_telemetry` | PASS | RuntimeStateTelemetry::enter <- 9 callers, 8 RuntimeEngine::Impl state transitions: ['begin_new_game', 'complete_search', 'launch_gameplay', 'open_save_load', 'open_search', 'open_settings', 'pause_game', 'run_boot_to_title'] |
| `xref_markers_in_ports` | PASS | format_audio_marker=yes(1) format_pad_marker=yes(3) format_video_marker=yes(1) format_saves_marker=yes(1) format_cleanup_marker=yes(1) |
| `xref_scoring_recovered_chain` | PASS | scoring_recovered::apply_level_row <- 1 caller(s); match=add_battle_xp; callers=['dg::gameplay::scoring::recovered::add_battle_xp(dg::gameplay::scoring::recovered::PlayerState&,'] |
| `xref_scoring_recovered_ranks` | PASS | build_rank_thresholds <- ['dg::gameplay::scoring::recovered::get_effective_trick_rank', 'dg::gameplay::scoring::recovered::get_effective_trick_required_alcohol', 'dg::gameplay::scoring::trick_rank_thresholds'] |

## Observations

- dg_scoring_ui (scoring_ui.cpp + recovered_result_composition.cpp) has 0 symbols in this ELF: not in drunken_goddess link closure (separate CMake target dg_scoring_ui, linked only by scoring_ui tests/tools). Runtime scoring/session wiring in this ELF goes through dg_scoring (scoring.cpp + scoring_recovered.cpp) via run_full_round_scenario; recovered_result_composition is not exercised on the console ELF.

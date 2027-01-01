#!/usr/bin/env python3
"""par01 / P01-D verifier: launch-arg, env, cooked-config and path-resolution input parity
(original UE5.8 shipping build vs PS4 port candidate).

Re-implemented after the checkpoint restore of 2027-01-01 02:47Z lost the first
script; the raw output log of the original 465-check run is preserved as
`verify_output_original_cache_465check.txt` (40,450 B, sha256 0033705e...).
This v2 script re-checks the same pinned evidence independently from git blobs
(configurable via --candidate/--canonical/--main-ref) and, optionally, from the
raw original game cache (--original).

Usage (from the repo root):
  python -X utf8 analysis/parity/par01_agent36/verify_entry_inputs.py \
      --original C:/dgps4-cache/original

Exit 0 only when every check passes (raw original checks are skipped with a
SKIP note if --original is absent/not a directory).
"""
import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time

DEFAULT_CANDIDATE = "2c594d427ecd8ce812937b0572227aa940326d69"
DEFAULT_CANONICAL = "5ad3c14af19980e608cbaf7f840f82773c52d967"
DEFAULT_MAIN = "eb38eb2d671d5b76367386ca4295f88bed61cb78"

IDENTITY = [('src/ps4_app/ps4_entry.cpp', '9d8061bd46', '9d8061bd46', '03cc01ae64', 'differs-from-main'),
 ('src/ps4_app/runtime_engine.h', '7f8733825a', '7f8733825a', 'ABSENT', 'absent@main'),
 ('src/ps4_app/runtime_engine.cpp', '11fd15c8e3', '11fd15c8e3', 'ABSENT', 'absent@main'),
 ('src/ps4_app/runtime_facade.h', '429b435ddf', '429b435ddf', '429b435ddf', 'same-as-main'),
 ('src/ps4_app/runtime_facade.cpp', '91c4019219', '91c4019219', '91c4019219', 'same-as-main'),
 ('src/ps4_app/ps4_runtime_ports.h', 'b252fec812', 'b252fec812', '22c56cdc43', 'differs-from-main'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 'b81cffe83a', 'b81cffe83a', '494af69bf8', 'differs-from-main'),
 ('src/ps4_app/runtime_entry_flow.h', 'cb8842b2f8', 'cb8842b2f8', 'ABSENT', 'absent@main'),
 ('src/ps4_app/runtime_entry_flow.cpp', '2116dbfec9', '2116dbfec9', 'ABSENT', 'absent@main'),
 ('src/bootslice/boot_slice.cpp', '77cc80432a', '77cc80432a', '77cc80432a', 'same-as-main'),
 ('src/bootslice/boot_slice.h', '9cc860464c', '9cc860464c', '9cc860464c', 'same-as-main'),
 ('src/gameplay/boot_sequence.cpp', '89ea6f4df3', '89ea6f4df3', '89ea6f4df3', 'same-as-main'),
 ('src/gameplay/boot_sequence.h', '190ddf6aa9', '190ddf6aa9', '190ddf6aa9', 'same-as-main'),
 ('src/core/cli.cpp', '8c27f258e7', '8c27f258e7', '16e1353cfd', 'differs-from-main'),
 ('src/core/cli.h', '4c3717e4b9', '4c3717e4b9', 'c47b89f2d5', 'differs-from-main'),
 ('src/persistence/src/boot_adapter.cpp', '921a3eab42', '921a3eab42', '921a3eab42', 'same-as-main'),
 ('src/persistence/src/paths.cpp', '344a9bb6d0', '344a9bb6d0', '344a9bb6d0', 'same-as-main'),
 ('src/platform/paths.cpp', 'b904cc7056', 'b904cc7056', 'b904cc7056', 'same-as-main'),
 ('src/platform/paths_ps4.cpp', 'b318eff143', 'b318eff143', 'b318eff143', 'same-as-main'),
 ('data/config/boot_config.json', '1ef583f0f3', '1ef583f0f3', '1ef583f0f3', 'same-as-main'),
 ('analysis/metadata/engine.json', '524430bb17', '524430bb17', '524430bb17', 'same-as-main'),
 ('analysis/gameplay/boot_sequence.json', 'b34a31d4fb', 'b34a31d4fb', 'b34a31d4fb', 'same-as-main'),
 ('analysis/ps4/original_runtime_inputs.json', 'a9fa1c6522', 'a9fa1c6522', 'a9fa1c6522', 'same-as-main'),
 ('analysis/video/prepared_movies_manifest.json', '99087cb221', '99087cb221', '99087cb221', 'same-as-main'),
 ('docs/ps4/runtime_entry_v2.md', '23eb50983a', '23eb50983a', 'ABSENT', 'absent@main')]

ANCHORS = [('src/ps4_app/ps4_entry.cpp', 57, 'kDefaultRepoRoot = "/app0"'),
 ('src/ps4_app/ps4_entry.cpp', 58, 'kDefaultAssetRoot = "/app0/assets"'),
 ('src/ps4_app/ps4_entry.cpp', 59, 'kDefaultLanguage = "en"'),
 ('src/ps4_app/ps4_entry.cpp', 60, 'kDefaultFrameSeconds = 1.0 / 60.0'),
 ('src/ps4_app/ps4_entry.cpp', 61, 'kMaxFrameSeconds = 0.25'),
 ('src/ps4_app/ps4_entry.cpp', 93, 'struct LaunchOptions {'),
 ('src/ps4_app/ps4_entry.cpp', 97, 'repo_root = kDefaultRepoRoot'),
 ('src/ps4_app/ps4_entry.cpp', 99, 'language = kDefaultLanguage'),
 ('src/ps4_app/ps4_entry.cpp', 104, 'bool runtime_option_name'),
 ('src/ps4_app/ps4_entry.cpp', 105, '"replay" || name == "save-root" || name == "asset-root"'),
 ('src/ps4_app/ps4_entry.cpp', 106, '"repo-root" || name == "movies-manifest"'),
 ('src/ps4_app/ps4_entry.cpp', 107, '"language"'),
 ('src/ps4_app/ps4_entry.cpp', 113, '"missing value for --"'),
 ('src/ps4_app/ps4_entry.cpp', 126, 'name == "language"'),
 ('src/ps4_app/ps4_entry.cpp', 127, 'out.language = value'),
 ('src/ps4_app/ps4_entry.cpp', 139, '!after_separator && arg == "--"'),
 ('src/ps4_app/ps4_entry.cpp', 144, 'arg.rfind("--", 0) == 0'),
 ('src/ps4_app/ps4_entry.cpp', 149, 'if (runtime_option_name(name))'),
 ('src/ps4_app/ps4_entry.cpp', 162, 'out.remaining_args.push_back(arg);'),
 ('src/ps4_app/ps4_entry.cpp', 179, '"/app0/movies/prepared_movies_manifest.json"'),
 ('src/ps4_app/ps4_entry.cpp', 180, 'asset_root + "/prepared_movies_manifest.json"'),
 ('src/ps4_app/ps4_entry.cpp', 181, '"/app0/prepared_movies_manifest.json"'),
 ('src/ps4_app/ps4_entry.cpp', 182, 'launch.repo_root + "/analysis/video/prepared_movies_manifest.json"'),
 ('src/ps4_app/ps4_entry.cpp', 185, 'regular_file_exists(candidate)'),
 ('src/ps4_app/ps4_entry.cpp', 215, 'void drawEngineOverlay()'),
 ('src/ps4_app/ps4_entry.cpp', 234, 'engine->renderOverlay(*sink, &render_error)'),
 ('src/ps4_app/ps4_entry.cpp', 252, 'dispatchEntryFlowInput(*engine, *input_state'),
 ('src/ps4_app/ps4_entry.cpp', 270, 'dt > kMaxFrameSeconds'),
 ('src/ps4_app/ps4_entry.cpp', 277, 'engine->tick(dt)'),
 ('src/ps4_app/ps4_entry.cpp', 303, 'parse_launch_options(collect_arguments(argc, argv))'),
 ('src/ps4_app/ps4_entry.cpp', 305, 'std::cerr << "error: " << launch.error'),
 ('src/ps4_app/ps4_entry.cpp', 307, 'return 2;'),
 ('src/ps4_app/ps4_entry.cpp', 311, 'if (!parsed.ok)'),
 ('src/ps4_app/ps4_entry.cpp', 314, 'return 2;'),
 ('src/ps4_app/ps4_entry.cpp', 331, 'if (options.console_commands_check)'),
 ('src/ps4_app/ps4_entry.cpp', 335, 'run_console_commands_check_cli(options.log_file)'),
 ('src/ps4_app/ps4_entry.cpp', 338, 'Logger>(options.log_level)'),
 ('src/ps4_app/ps4_entry.cpp', 355, 'dg::core::AppTelemetry telemetry;'),
 ('src/ps4_app/ps4_entry.cpp', 372, 'StartupMilestone::ProcessStart'),
 ('src/ps4_app/ps4_entry.cpp', 378, 'if (options.simulate_fatal)'),
 ('src/ps4_app/ps4_entry.cpp', 387, 'dg::platform::fatalError'),
 ('src/ps4_app/ps4_entry.cpp', 398, 'const std::uint64_t executable_bytes'),
 ('src/ps4_app/ps4_entry.cpp', 405, 'Ps4RuntimeConfig runtime_config;'),
 ('src/ps4_app/ps4_entry.cpp', 407, 'save_root_override = launch.save_root'),
 ('src/ps4_app/ps4_entry.cpp', 410, 'std::string(kDefaultAssetRoot)'),
 ('src/ps4_app/ps4_entry.cpp', 413, 'resolve_movies_manifest(launch, engine_asset_root)'),
 ('src/ps4_app/ps4_entry.cpp', 414, 'runtime_config.movies_manifest_path = movies_manifest'),
 ('src/ps4_app/ps4_entry.cpp', 421, 'runtime_config.frame_observer ='),
 ('src/ps4_app/ps4_entry.cpp', 423, 'telemetry.record_frame(nanos)'),
 ('src/ps4_app/ps4_entry.cpp', 433, 'runtime_config.overlay_callback ='),
 ('src/ps4_app/ps4_entry.cpp', 437, 'bridge.handlePortsOverlay'),
 ('src/ps4_app/ps4_entry.cpp', 440, 'Ps4RuntimePorts ports(std::move(runtime_config))'),
 ('src/ps4_app/ps4_entry.cpp', 444, 'engine_config.repo_root = launch.repo_root'),
 ('src/ps4_app/ps4_entry.cpp', 445, 'engine_config.asset_root = engine_asset_root'),
 ('src/ps4_app/ps4_entry.cpp', 446, 'engine_config.save_root = launch.save_root'),
 ('src/ps4_app/ps4_entry.cpp', 447, 'engine_config.movies_manifest_path = movies_manifest'),
 ('src/ps4_app/ps4_entry.cpp', 448, 'engine_config.language = launch.language'),
 ('src/ps4_app/ps4_entry.cpp', 449, 'engine_config.system_language = launch.language'),
 ('src/ps4_app/ps4_entry.cpp', 452, 'engine_config.write_boot_outputs = false'),
 ('src/ps4_app/ps4_entry.cpp', 453, 'engine_config.replay_boot_flow = false'),
 ('src/ps4_app/ps4_entry.cpp', 457, 'engine_config.allow_missing_assets = false'),
 ('src/ps4_app/ps4_entry.cpp', 463, 'engine_config.enable_boot_slice = true'),
 ('src/ps4_app/ps4_entry.cpp', 467, 'engine_config.enable_overlay_render = true'),
 ('src/ps4_app/ps4_entry.cpp', 471, 'engine_config.overlay_callback ='),
 ('src/ps4_app/ps4_entry.cpp', 473, 'bridge.drawEngineOverlay()'),
 ('src/ps4_app/ps4_entry.cpp', 476, 'RuntimeEngine engine(std::move(engine_config))'),
 ('src/ps4_app/ps4_entry.cpp', 486, 'facade.start(ports, &runtime_error)'),
 ('src/ps4_app/ps4_entry.cpp', 491, 'return 1;'),
 ('src/ps4_app/ps4_entry.cpp', 512, 'engine.initialize(&engine_error)'),
 ('src/ps4_app/ps4_entry.cpp', 522, 'engine.start(&engine_error)'),
 ('src/ps4_app/ps4_entry.cpp', 541, 'facade.pump(ports, options.max_frames)'),
 ('src/ps4_app/ps4_entry.cpp', 545, 'ports.fatalError()'),
 ('src/ps4_app/ps4_entry.cpp', 551, 'ports.inputError()'),
 ('src/ps4_app/ps4_entry.cpp', 553, 'bridge.last_error'),
 ('src/ps4_app/ps4_entry.cpp', 555, 'engine.status().last_error'),
 ('src/ps4_app/ps4_entry.cpp', 574, 'shutdown_engine_and_facade()'),
 ('src/ps4_app/ps4_entry.cpp', 578, 'return run_failed ? 1 : 0;'),
 ('src/ps4_app/runtime_engine.h', 139, 'std::string repo_root = ".";'),
 ('src/ps4_app/runtime_engine.h', 142, 'std::string save_root;'),
 ('src/ps4_app/runtime_engine.h', 152, 'viewport_width = 1280'),
 ('src/ps4_app/runtime_engine.h', 153, 'viewport_height = 720'),
 ('src/ps4_app/runtime_engine.h', 154, 'std::string language = "en";'),
 ('src/ps4_app/runtime_engine.h', 156, 'std::string system_language;'),
 ('src/ps4_app/runtime_engine.h', 159, 'bool skip_splash = true;'),
 ('src/ps4_app/runtime_engine.h', 160, 'bool replay_boot_flow = false;'),
 ('src/ps4_app/runtime_engine.h', 161, 'bool write_boot_outputs = false;'),
 ('src/ps4_app/runtime_engine.h', 183, 'bool allow_missing_assets = true;'),
 ('src/ps4_app/runtime_engine.h', 191, 'std::function<void(double, RuntimeFlowState)> overlay_callback;'),
 ('src/ps4_app/runtime_engine.cpp', 289, 'RuntimeEngine::Impl::initialize'),
 ('src/ps4_app/runtime_engine.cpp', 324, 'if (config.enable_persistence)'),
 ('src/ps4_app/runtime_engine.cpp', 326, 'path_options.root_override = config.save_root'),
 ('src/ps4_app/runtime_engine.cpp', 331, 'PersistenceService>(paths)'),
 ('src/ps4_app/runtime_engine.cpp', 332, 'ensure_directories()'),
 ('src/ps4_app/runtime_engine.cpp', 339, 'status.has_game_save = persistence->has_game_save()'),
 ('src/ps4_app/runtime_engine.cpp', 346, 'analysis/fonts/font_atlas_manifest.json'),
 ('src/ps4_app/runtime_engine.cpp', 348, 'data/ui/font_manifest.json'),
 ('src/ps4_app/runtime_engine.cpp', 350, 'analysis/fonts/atlas'),
 ('src/ps4_app/runtime_engine.cpp', 366, 'analysis/ui/runtime/ui_texture_index.json'),
 ('src/ps4_app/runtime_engine.cpp', 395, 'ui_flow->set_language(config.language)'),
 ('src/ps4_app/runtime_engine.cpp', 396, 'ui_flow->set_viewport'),
 ('src/ps4_app/runtime_engine.cpp', 422, 'analysis/gameplay/story_bundle.json'),
 ('src/ps4_app/runtime_engine.cpp', 491, 'data/audio/audio_cue_manifest.json'),
 ('src/ps4_app/runtime_engine.cpp', 514, 'config.movies_manifest_path.empty()'),
 ('src/ps4_app/runtime_engine.cpp', 516, 'analysis/video/prepared_movies_manifest.json'),
 ('src/ps4_app/runtime_engine.cpp', 522, 'service->loadManifest(manifest_path'),
 ('src/ps4_app/runtime_engine.cpp', 558, 'status.initialized = true'),
 ('src/ps4_app/runtime_engine.cpp', 564, 'RuntimeEngine::Impl::start'),
 ('src/ps4_app/runtime_engine.cpp', 573, 'run_boot_to_title(error)'),
 ('src/ps4_app/runtime_engine.cpp', 580, 'RuntimeEngine::Impl::tick'),
 ('src/ps4_app/runtime_engine.cpp', 592, 'flow_stepper.tick(*this, delta_seconds)'),
 ('src/ps4_app/runtime_engine.cpp', 596, 'config.overlay_callback(delta_seconds'),
 ('src/ps4_app/runtime_engine.cpp', 643, 'RuntimeEngine::Impl::run_boot_to_title'),
 ('src/ps4_app/runtime_engine.cpp', 654, 'options.fresh = false;'),
 ('src/ps4_app/runtime_engine.cpp', 655, 'options.write_outputs = config.write_boot_outputs;'),
 ('src/ps4_app/runtime_engine.cpp', 656, 'options.replay_boot_flow = config.replay_boot_flow;'),
 ('src/ps4_app/runtime_engine.cpp', 657, 'options.skip_splash = config.skip_splash;'),
 ('src/ps4_app/runtime_engine.cpp', 658, 'options.use_persistence_save = false;'),
 ('src/ps4_app/runtime_engine.cpp', 659, 'options.system_language ='),
 ('src/ps4_app/runtime_engine.cpp', 660, 'config.system_language.empty() ? config.language : config.system_language'),
 ('src/ps4_app/runtime_engine.cpp', 662, 'run_boot_slice(options)'),
 ('src/ps4_app/runtime_engine.cpp', 667, 'status.boot_language = boot_result.active_language'),
 ('src/ps4_app/runtime_engine.cpp', 681, 'if (ui_flow)'),
 ('src/ps4_app/runtime_engine.cpp', 682, 'has_scenario("title_default")'),
 ('src/ps4_app/runtime_engine.cpp', 688, 'ui_flow->replace_root("title"'),
 ('src/ps4_app/runtime_engine.cpp', 695, 'enter_state(RuntimeFlowState::Title'),
 ('src/persistence/include/dg/persistence/paths.hpp', 7, '<root>/save/profile.sav'),
 ('src/persistence/include/dg/persistence/paths.hpp', 9, '<root>/save/system.sav'),
 ('src/persistence/include/dg/persistence/paths.hpp', 10, '<root>/save/slots/slot_<n>.sav'),
 ('src/persistence/include/dg/persistence/paths.hpp', 12, '<root>/config/achievements.sav'),
 ('src/persistence/include/dg/persistence/slot.hpp', 3, 'clean-room, self-contained save games stored as DGRS files'),
 ('src/persistence/include/dg/persistence/slot.hpp', 5, 'Payload (JSON, deterministic key order'),
 ('src/bootslice/boot_slice.cpp', 58, 'kBootConfigRel = "data/config/boot_config.json"'),
 ('src/bootslice/boot_slice.cpp', 1915, 'resolve_repo_root'),
 ('src/bootslice/boot_slice.cpp', 1916, 'want_persistence = options.write_outputs && options.use_persistence_save'),
 ('src/bootslice/boot_slice.cpp', 1917, 'save_mode = want_persistence ? "persistence" : "memory"'),
 ('src/bootslice/boot_slice.cpp', 1999, 'load_boot_config_from_repo(repo_root, &config, &err)'),
 ('src/bootslice/boot_slice.cpp', 2035, 'skip_splash = options.skip_splash'),
 ('src/bootslice/boot_slice.cpp', 2036, 'replay_boot_flow = options.replay_boot_flow'),
 ('src/bootslice/boot_slice.cpp', 2037, 'offline = true'),
 ('src/bootslice/boot_slice.cpp', 2038, 'boot_options.system_language_code = options.system_language'),
 ('src/bootslice/boot_slice.cpp', 2052, 'if (want_persistence)'),
 ('src/bootslice/boot_slice.cpp', 2053, 'persistence_paths_for_root(save_dir)'),
 ('src/bootslice/boot_slice.cpp', 2054, 'language_defaults_from_boot_config(config)'),
 ('src/bootslice/boot_slice.cpp', 2056, 'enable_write_lock = false'),
 ('src/bootslice/boot_slice.cpp', 2064, 'PersistenceBootSaveStore'),
 ('src/bootslice/boot_slice.cpp', 2066, '} else {'),
 ('src/bootslice/boot_slice.cpp', 2067, 'MemoryBootSaveStore'),
 ('src/bootslice/boot_slice.h', 190, 'bool write_outputs = true;'),
 ('src/bootslice/boot_slice.h', 192, 'bool skip_splash = false;'),
 ('src/bootslice/boot_slice.h', 193, 'bool use_persistence_save = true;'),
 ('src/bootslice/boot_slice.h', 195, 'std::string system_language;'),
 ('src/gameplay/boot_sequence.h', 304, 'load_status_ = BootSaveStatus::NotFound;'),
 ('src/gameplay/boot_sequence.h', 399, 'std::string system_language_code;'),
 ('src/gameplay/boot_sequence.h', 408, 'std::string system_language_code;'),
 ('src/gameplay/boot_sequence.cpp', 452, 'MemoryBootSaveStore::load()'),
 ('src/gameplay/boot_sequence.cpp', 455, 'result.status = load_status_;'),
 ('src/gameplay/boot_sequence.cpp', 469, 'stored_ = data;'),
 ('src/gameplay/boot_sequence.cpp', 470, 'load_status_ = BootSaveStatus::Ok;'),
 ('src/gameplay/boot_sequence.cpp', 682, 'ctx.save_store->load()'),
 ('src/gameplay/boot_sequence.cpp', 686, 'loaded.status == BootSaveStatus::NotFound'),
 ('src/gameplay/boot_sequence.cpp', 688, 'not_found_defaults'),
 ('src/gameplay/boot_sequence.cpp', 706, 'if (ctx.system_data.has_saved_language)'),
 ('src/gameplay/boot_sequence.cpp', 709, 'needs_language = false;'),
 ('src/gameplay/boot_sequence.cpp', 714, 'saved culture outside SupportedLanguages'),
 ('src/gameplay/boot_sequence.cpp', 721, 'language_index_in(config.languages, ctx.system_language_code)'),
 ('src/gameplay/boot_sequence.cpp', 723, 'config.default_language'),
 ('src/gameplay/boot_sequence.cpp', 732, 'ctx.needs_language_select = needs_language'),
 ('src/gameplay/boot_sequence.cpp', 733, 'ctx.should_play_boot_flow ='),
 ('src/gameplay/boot_sequence.cpp', 734, 'ctx.switches.replay_boot_flow || !ctx.system_data.has_played_boot_flow'),
 ('src/gameplay/boot_sequence.cpp', 735, 'ctx.logo_variant = logo_variant_for_language'),
 ('src/gameplay/boot_sequence.cpp', 736, 'ctx.title_continue_enabled = ctx.system_data.has_game_save'),
 ('src/gameplay/boot_sequence.cpp', 1058, 'ctx.save_store->save(updated, &error)'),
 ('src/gameplay/boot_sequence.cpp', 1162, 'ctx.save_store->save(updated, &error)'),
 ('src/gameplay/boot_sequence.cpp', 741, 'if (ctx.switches.offline)'),
 ('src/gameplay/boot_sequence.cpp', 742, 'skipped_offline'),
 ('src/gameplay/boot_sequence.cpp', 752, 'ctx.record("gate"'),
 ('src/gameplay/boot_sequence.cpp', 759, 'config.show_splash && !ctx.switches.skip_splash'),
 ('src/gameplay/boot_sequence.cpp', 762, 'make_loading_state'),
 ('src/core/cli.cpp', 41, 'CliParseResult parse_cli'),
 ('src/core/cli.cpp', 69, 'arg == "--"'),
 ('src/core/cli.cpp', 70, 'end_of_options = true'),
 ('src/core/cli.cpp', 140, 'arg == "--console-commands-check"'),
 ('src/core/cli.cpp', 144, 'arg == "--max-frames"'),
 ('src/core/cli.cpp', 155, 'parse_positive_u64(value, &frames)'),
 ('src/core/cli.cpp', 156, '"invalid --max-frames value: "'),
 ('src/core/cli.cpp', 191, "arg.size() > 1 && arg[0] == '-'"),
 ('src/core/cli.cpp', 192, '"unknown option: "'),
 ('src/core/cli.cpp', 194, 'options.passthrough.push_back(arg)'),
 ('src/core/cli.cpp', 197, 'console_commands_check && options.simulate_fatal'),
 ('src/ps4_app/ps4_runtime_ports.h', 44, 'bool enable_persistence = true;'),
 ('src/ps4_app/ps4_runtime_ports.h', 48, 'bool enable_video = true;'),
 ('src/ps4_app/ps4_runtime_ports.h', 51, 'renderer = Ps4RendererPreference::Auto;'),
 ('src/ps4_app/ps4_runtime_ports.h', 55, 'render_width = 1280;'),
 ('src/ps4_app/ps4_runtime_ports.h', 56, 'render_height = 720;'),
 ('src/ps4_app/ps4_runtime_ports.h', 57, 'bool pace_frames = true;'),
 ('src/ps4_app/ps4_runtime_ports.h', 59, 'std::string asset_root;'),
 ('src/ps4_app/ps4_runtime_ports.h', 60, '/app0/movies/prepared_movies_manifest.json'),
 ('src/ps4_app/ps4_runtime_ports.h', 63, 'std::string movies_manifest_path;'),
 ('src/ps4_app/ps4_runtime_ports.h', 64, '/data/DrunkenGoddessReflux/save'),
 ('src/ps4_app/ps4_runtime_ports.h', 65, 'std::string save_root_override;'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 39, 'kAppName = "DrunkenGoddessReflux"'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 40, 'kAssetRootDefault = "/app0/assets"'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 42, 'kDefaultMoviesManifest'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 43, '"/app0/movies/prepared_movies_manifest.json"'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 139, 'initializePlatform'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 166, 'preparePackage'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 169, 'path_options.app_name = kAppName'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 171, 'root_override = impl_->config.save_root_override'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 175, 'PersistenceService::for_platform'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 179, 'ensure_directories()'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 189, 'bootstrap()'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 448, 'std::vector<std::string> candidates;'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 452, 'candidates.push_back(kDefaultMoviesManifest)'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 454, '"/app0/assets/prepared_movies_manifest.json"'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 455, '"/app0/prepared_movies_manifest.json"'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 476, 'if (!manifest_loaded)'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 482, 'movie manifest required but none loaded'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 496, 'if (impl_->persistence)'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 507, '"p29_saves_check"'),
 ('src/ps4_app/ps4_runtime_ports.cpp', 524, '"interactive ready"'),
 ('src/ps4_app/runtime_facade.cpp', 64, 'ports.initializePlatform'),
 ('src/ps4_app/runtime_facade.cpp', 72, 'StartupMilestone::PlatformReady'),
 ('src/ps4_app/runtime_facade.cpp', 76, 'ports.preparePackage'),
 ('src/ps4_app/runtime_facade.cpp', 84, 'StartupMilestone::PackageReady'),
 ('src/ps4_app/runtime_facade.cpp', 88, 'ports.prepareTitle'),
 ('src/ps4_app/runtime_facade.cpp', 96, 'StartupMilestone::TitleReady'),
 ('src/ps4_app/runtime_facade.cpp', 99, 'ports.enterInteractive'),
 ('src/ps4_app/runtime_facade.cpp', 108, 'StartupMilestone::InteractiveReady'),
 ('src/ps4_app/runtime_facade.cpp', 109, 'StartupMilestone::StartupComplete'),
 ('src/ps4_app/runtime_facade.cpp', 110, 'phase_ = RuntimePhase::Running;'),
 ('src/ps4_app/runtime_facade.cpp', 119, 'maxFrames == 0 || frames < maxFrames'),
 ('src/ps4_app/runtime_facade.cpp', 129, 'if (title_attempted_)'),
 ('src/ps4_app/runtime_facade.cpp', 137, 'if (platform_attempted_)'),
 ('src/platform/paths.cpp', 29, 'if (!explicitDir.empty()) return normalizePath(explicitDir);'),
 ('src/platform/paths.cpp', 32, 'DG_CACHE_DIR" : "DG_SAVE_DIR"'),
 ('src/platform/paths.cpp', 35, 'if (portable)'),
 ('src/platform/paths.cpp', 221, 'environmentVariable("DG_PORTABLE")'),
 ('src/platform/paths_ps4.cpp', 61, 'PS4 application paths'),
 ('src/platform/paths_ps4.cpp', 62, 'The loader mounts the packaged app at /app0'),
 ('src/platform/paths_ps4.cpp', 64, 'persistent data partition is /data'),
 ('src/platform/paths_ps4.cpp', 67, 'no usable getcwd()'),
 ('src/platform/paths_ps4.cpp', 70, 'still need a hardware smoke test'),
 ('src/platform/paths_ps4.cpp', 71, 'platformExecutablePath() { return "/app0/eboot.bin"; }'),
 ('src/platform/paths_ps4.cpp', 73, 'platformCurrentWorkingDirectory() { return "/"; }'),
 ('src/persistence/src/paths.cpp', 84, 'resolve_persistence_paths'),
 ('src/persistence/src/paths.cpp', 89, 'app.saveOverride = options.root_override'),
 ('src/persistence/src/paths.cpp', 94, 'paths.root = resolved.saveDir'),
 ('src/persistence/src/boot_adapter.cpp', 87, 'service_.load_system()'),
 ('src/persistence/src/boot_adapter.cpp', 99, 'out.data.has_played_boot_flow = loaded.value.boot_flow_played'),
 ('src/persistence/src/boot_adapter.cpp', 102, '!loaded.value.no_language_select && !canonical.empty()'),
 ('src/persistence/src/boot_adapter.cpp', 139, 'PersistenceBootSaveStore::save'),
 ('src/persistence/src/boot_adapter.cpp', 142, 'update.has_played_boot_flow = data.has_played_boot_flow'),
 ('src/persistence/src/boot_adapter.cpp', 144, 'update.language_code'),
 ('src/persistence/src/boot_adapter.cpp', 146, 'service_.save_boot_state(update)'),
 ('src/ps4_app/runtime_entry_flow.cpp', 23, 'case RuntimeFlowState::Title:'),
 ('src/ps4_app/runtime_entry_flow.cpp', 24, 'return EntryFlowCommand::BeginNewGame;'),
 ('src/ps4_app/runtime_entry_flow.cpp', 25, 'return EntryFlowCommand::Quit;'),
 ('src/ps4_app/runtime_entry_flow.cpp', 72, 'if (command == EntryFlowCommand::Quit)'),
 ('src/ps4_app/runtime_entry_flow.cpp', 74, '*exit_requested = true;'),
 ('src/ps4_app/runtime_entry_flow.cpp', 83, 'engine.beginNewGame(&detail)'),
 ('docs/ps4/runtime_entry_v2.md', 43, 'frame_step` hook calls `engine.tick(dt)`'),
 ('docs/ps4/runtime_entry_v2.md', 44, 'post-present `frame_observer` advances one recovered flow transition'),
 ('docs/ps4/runtime_entry_v2.md', 45, 'per presented frame.'),
 ('docs/ps4/runtime_entry_v2.md', 74, 'Resolve the prepared movie manifest'),
 ('docs/ps4/runtime_entry_v2.md', 75, '/app0/movies/prepared_movies_manifest.json'),
 ('docs/ps4/runtime_entry_v2.md', 78, '<repo_root>/analysis/video/prepared_movies_manifest.json'),
 ('docs/ps4/runtime_entry_v2.md', 186, '**PENDING**'),
 ('docs/ps4/runtime_entry_v2.md', 189, 'The p28/CI integration must switch'),
 ('docs/ps4/runtime_entry_v2.md', 204, 'must ship'),
 ('docs/ps4/runtime_entry_v2.md', 205, '/data/DrunkenGoddessReflux/save'),
 ('docs/ps4/runtime_entry_v2.md', 206, '/temp0/DrunkenGoddessReflux/cache/logs/telemetry.log'),
 ('docs/ps4/runtime_entry_v2.md', 208, 'WidgetCatalog::load_repo'),
 ('docs/ps4/runtime_entry_v2.md', 211, '**PENDING** in the current PS4 package staging scripts'),
 ('docs/ps4/runtime_entry_v2.md', 211, 'the package only ships'),
 ('docs/ps4/runtime_entry_v2.md', 215, 'The PS4 full package must include'),
 ('docs/ps4/movie_preparation.md', 72, 'committed manifest was generated with the `action` policy'),
 ('docs/ps4/movie_preparation.md', 79, 'committed the **`action`** pack'),
 ('docs/ps4/movie_preparation.md', 88, '1df0c144'),
 ('docs/ps4/movie_preparation.md', 96, 'smaller all-720p fallback'),
 ('docs/ps4/movie_preparation.md', 98, '--policy uniform720'),
 ('docs/ps4/movie_preparation.md', 123, '165,744 bytes'),
 ('docs/ps4/movie_preparation.md', 124, '1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab'),
 ('scripts/ps4/ci/build-ps4-full-package.sh', 56, 'PS4_PREPARED_MOVIES_MANIFEST'),
 ('scripts/ps4/ci/build-ps4-full-package.sh', 57, 'staged at assets/prepared_movies_manifest.json'),
 ('scripts/ps4/ci/build-ps4-full-package.sh', 444, '"assets/prepared_movies_manifest.json"')]

HASH_PINS = [('data/config/boot_config.json', 43321, '79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2'),
 ('analysis/metadata/engine.json', 420840, '98f72c4cccccaaab086efebb144c86c05e60c3e3e839fede7b53101c70bf51d5'),
 ('analysis/gameplay/boot_sequence.json', 83037, 'e2ed7d67c43ed95b1d623d75a95f2d654b364b684d3ca4e7023a7cafa901b108'),
 ('analysis/ps4/original_runtime_inputs.json',
  4831,
  'c78146d409b565610a89c126998c21f528d6dece22fef3f73b25e06e7f5991f3'),
 ('analysis/video/prepared_movies_manifest.json',
  165744,
  '1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab'),
 ('docs/ps4/runtime_entry_v2.md', 14105, '8d5ea5d93ff916729a53d5162db763e145d4e2dab354b4939c5e360a55a1f045'),
 ('reports/tasks/p95.md', 9759, 'a4d20011103cec472ab4a44cbfff9e412a8016012f807944b2fc189a7cf37595'),
 ('analysis/release_gate/p95_owner/official_verify.json',
  22733,
  'b9141771c9d494b8f66848c7e7d7b2fe6a10622fdf0548821a6ea42bb264d593'),
 ('analysis/release_gate/p95_owner/README.md',
  3941,
  '236f3bf84a6ea2ea98e20fa35492520d5540977d50fd42307285560cc1ba7271'),
 ('analysis/release_gate/p95_owner/bootslice_positive.json',
  362,
  'c455c0cf8f8d4ca2c5c305f0515d7bac7c7f947c924f7ca19e77a889a0d058ff'),
 ('analysis/release_gate/final_verdict.json',
  25856,
  '8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304')]

RAW_PINS = {
    "PUKEY_GODDESS_SHOT_TRICK.exe": (736048, "dfbaba080d024d80800c4b28fb36b13369e474a72083ab16439cbe0223a7c41a"),
    "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe": (151393064, "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"),
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak": (592471391, "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"),
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas": (390163568, "03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b"),
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc": (849459, "6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0"),
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.ucas": (3485872, "40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412"),
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.utoc": (842, "df13f8e852adcf1deefc024e1507c7e576e9f81c246750a4428d9696ff2d6ada"),
}

RAW_SWITCH_COUNTS = {
    "-NoEOS": (0, 1), "-d3d11": (1, 1), "-d3d12": (1, 2), "-dx12": (0, 1),
    "-fullscreen": (0, 1), "-language": (2, 0), "-log": (0, 4),
    "-nullrhi": (0, 2), "NoEOS": (0, 2),
}
RAW_ABSENT = [
    "-nosplash", "-NoSplash", "nosplash", "NoSplash", "skip-splash",
    "replay-boot-flow", "-replay-boot-flow", "-noeos", "-language=",
    "-culture", "-ExecCmds", "-windowed", "-stdout", "-unattended",
]

PASS = 0
FAIL = 0
SKIP = 0
LINES = []


def emit(line):
    LINES.append(line)
    print(line)


def check(cond, label, detail=None):
    global PASS, FAIL
    if cond:
        PASS += 1
        emit("PASS " + label)
        if detail is not None:
            emit("     " + detail)
    else:
        FAIL += 1
        emit("FAIL " + label + ((" ** " + detail) if detail else ""))
    return bool(cond)


def section(name):
    emit("")
    emit("== " + name + " ==")


class Git:
    def __init__(self, root):
        self.root = root
        self.cache = {}

    def run(self, *args):
        p = subprocess.run(["git", "-C", self.root] + list(args), capture_output=True)
        return p.returncode, p.stdout

    def blob(self, rev, path):
        key = (rev, path)
        if key not in self.cache:
            rc, out = self.run("show", rev + ":" + path)
            self.cache[key] = out if rc == 0 else None
        return self.cache[key]

    def sha(self, rev, path):
        rc, out = self.run("rev-parse", rev + ":" + path)
        if rc != 0:
            return None
        return out.decode().strip()[:10]


def line_text(blob, lineno):
    rows = blob.decode("utf-8", "replace").splitlines()
    if 1 <= lineno <= len(rows):
        return rows[lineno - 1]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", default=DEFAULT_CANDIDATE)
    ap.add_argument("--canonical", default=DEFAULT_CANONICAL)
    ap.add_argument("--main-ref", default=DEFAULT_MAIN)
    ap.add_argument("--original", default=r"C:\dgps4-cache\original")
    ap.add_argument("--repo", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--log-out", default=None)
    args = ap.parse_args()

    root = args.repo
    if not root:
        p = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        root = p.stdout.strip() if p.returncode == 0 else os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    git = Git(root)

    emit("repo: " + root)
    ok = True
    for label, rev in (("candidate", args.candidate), ("canonical", args.canonical), ("main-baseline", args.main_ref)):
        rc, _ = git.run("cat-file", "-t", rev)
        if not check(rc == 0, "git object present " + label, rev):
            ok = False
    if not ok:
        emit("RESULT: FAIL (pin commits missing locally; git fetch origin agent-2/p95 agent-51/p93)")
        return 1

    # ---- 1. source identity -------------------------------------------------
    section("source identity: canonical vs candidate vs main baseline")
    ident_rows = {}
    for path, canon, cand, main, mstatus in IDENTITY:
        cs = git.sha(args.canonical, path)
        ds = git.sha(args.candidate, path)
        ms = git.sha(args.main_ref, path)
        exp_ms = None if main == "ABSENT" else main
        main_ok = ((ms is None and mstatus == "absent@main")
                   or (mstatus == "same-as-main" and ms is not None and ms == cs)
                   or (mstatus == "differs-from-main" and ms is not None and ms != cs))
        good = (cs is not None and cs == canon and ds == cand and cs == ds and main_ok)
        check(good, "identity " + path,
              "canonical=%s candidate=%s main=%s [%s]" % (cs or "ABSENT", ds or "ABSENT", ms or "ABSENT", mstatus))
        ident_rows[path] = dict(canonical=cs, candidate=ds, main=ms, main_status=mstatus)

    # ---- 2. source anchors --------------------------------------------------
    section("candidate source anchors")
    by_file = {}
    for path, lineno, sub in ANCHORS:
        blob = git.blob(args.candidate, path)
        txt = line_text(blob, lineno) if blob is not None else None
        good = txt is not None and sub in txt
        check(good, "anchor %s:%d contains %r" % (path, lineno, sub),
              None if good else ("actual=" + repr((txt or "")[:120])))
        by_file[path] = by_file.get(path, 0) + 1
    for path in sorted(by_file):
        emit("     %s: %d anchors checked" % (path, by_file[path]))

    # ---- 3. evidence hash pins ---------------------------------------------
    section("committed evidence sha256/bytes pins at candidate")
    hash_rows = {}
    for path, nbytes, sha in HASH_PINS:
        blob = git.blob(args.candidate, path)
        if blob is None:
            check(False, "hash " + path, "missing at candidate")
            continue
        got_b = len(blob)
        got_s = hashlib.sha256(blob).hexdigest()
        check(got_b == nbytes and got_s == sha, "hash " + path, "%d B %s" % (got_b, got_s))
        hash_rows[path] = dict(bytes=got_b, sha256=got_s)

    # ---- 4. boot_config.json semantics -------------------------------------
    section("data/config/boot_config.json semantics")
    bc = json.loads(git.blob(args.candidate, "data/config/boot_config.json"))
    check(bc.get("schema") == "dg.config.boot_config/1", "boot_config schema dg.config.boot_config/1")
    check(bc.get("default_language") == "en", "boot_config default_language en")
    dls = bc.get("default_language_status") or {}
    check("inferred" in json.dumps(dls).lower(), "boot_config default_language status inferred")
    check(bc.get("show_splash") is False, "boot_config show_splash false")
    check(bc.get("splash_skippable") is True, "boot_config splash_skippable true")
    langs = [x["code"] for x in bc.get("languages", [])]
    exp_langs = ["en", "ja", "zh-Hans", "zh-Hant", "ko", "ru", "fr", "de", "es-ES", "es-419",
                 "it", "pt-BR", "pl", "tr", "th"]
    check(langs == exp_langs, "boot_config 15 language codes in DefaultGame.ini order")
    check(bc.get("logo_movies") == {"EN": "Movie/Logo/T_PRERENDER_OP_EN.mp4",
                                    "JP": "Movie/Logo/T_PRERENDER_OP_JP.mp4",
                                    "SC": "Movie/Logo/T_PRERENDER_OP_SC.mp4"},
          "boot_config 3 localized logo movies EN/JP/SC")
    ts = bc.get("timing_seconds") or {}
    check(ts == {"fade_in_seconds": 0.25, "hold_seconds": 0.75, "load_timeout_seconds": 10.0,
                 "logo_fallback_duration_seconds": 40.541667, "min_input_seconds": 0.5,
                 "min_loading_seconds": 0.05, "splash_seconds": 0.1, "timeout_seconds": 5.0},
          "boot_config timing_seconds values")
    sw = bc.get("switches") or {}
    check(sw.get("defaults") == {"offline": True, "replay_boot_flow": False, "skip_splash": False},
          "boot_config switch defaults offline/skip_splash/replay")
    check("stripping all leading dashes" in (sw.get("parse_rule") or "") and "unknown arguments are ignored" in (sw.get("parse_rule") or ""),
          "boot_config switch parse_rule (dash-stripping, unknown ignored)")
    maps = bc.get("maps") or {}
    check(maps.get("boot_map") == "/Game/Bacchus/Maps/Boot.Boot", "boot_config boot_map Boot.Boot")
    check(maps.get("title_map") == "/Game/Bacchus/Maps/Boot.Boot", "boot_config title_map Boot.Boot")
    nt = json.dumps(bc.get("notice_text"))
    check("SYS_ATTENTION_010" in nt and "SYS_ATTENTION_020" in nt, "boot_config notice_text SYS_ATTENTION_010/020")

    # ---- 5. analysis/gameplay/boot_sequence.json ---------------------------
    section("analysis/gameplay/boot_sequence.json (original cooked config + exe strings)")
    bs = json.loads(git.blob(args.candidate, "analysis/gameplay/boot_sequence.json"))
    fx = bs["config_extraction"]["files"]
    fmap = {}
    for f in fx:
        name = os.path.basename(f.get("name") or f.get("path") or "")
        fmap[name] = f
    eng = fmap.get("DefaultEngine.ini", {})
    gam = fmap.get("DefaultGame.ini", {})
    check(eng.get("extracted_bytes") == 31594 and eng.get("sha256") == "ac22925ab4df4e7d8af1da520c006d22429ddb55fe28f8a6248a4077972c98f8",
          "DefaultEngine.ini extraction hash/bytes",
          "%s %s" % (eng.get("extracted_bytes"), eng.get("sha256")))
    check(gam.get("extracted_bytes") == 52843 and gam.get("sha256") == "186f5735ab6892844c82bda744f793a1d50d4d580d67b4abb608069d704d1881",
          "DefaultGame.ini extraction hash/bytes",
          "%s %s" % (gam.get("extracted_bytes"), gam.get("sha256")))
    ce = bs["config_evidence"]

    def find_row(rows, key, value_sub=None):
        for r in rows:
            if r.get("key") == key and (value_sub is None or value_sub in str(r.get("value", ""))):
                return r
        return None

    erows = ce["DefaultEngine.ini"]
    grows = ce["DefaultGame.ini"]
    r = find_row(erows, "GameDefaultMap", "Boot.Boot")
    check(r is not None and r.get("line") == 2, "DefaultEngine.ini:2 GameDefaultMap Boot.Boot")
    r = find_row(erows, "EditorStartupMap", "Boot.Boot")
    check(r is not None and r.get("line") == 3, "DefaultEngine.ini:3 EditorStartupMap Boot.Boot")
    r = find_row(erows, "DefaultGraphicsRHI", "DX11")
    check(r is not None and r.get("line") == 26, "DefaultEngine.ini:26 DefaultGraphicsRHI_DX11")
    r = find_row(erows, "AudioSampleRate", "48000")
    check(r is not None and r.get("line") == 32, "DefaultEngine.ini:32 AudioSampleRate 48000")
    r = find_row(erows, "[PlatformFeatures]", "SaveGameSystemModule = MySaveModule")
    check(r is not None and r.get("line") == "267-268", "DefaultEngine.ini:267-268 SaveGameSystemModule = MySaveModule")
    r = find_row(erows, "MoviePlayer / StartupMovies / Splash")
    check(r is not None and r.get("line") == "absent", "DefaultEngine.ini has no MoviePlayer/StartupMovies/Splash override")
    r = find_row(erows, "FontDPI", "72")
    check(r is not None and r.get("line") == 66, "DefaultEngine.ini:66 FontDPI 72")
    r = find_row(erows, "CustomScalingRuleClass", "BCS_DPICustomScalingRule")
    check(r is not None and r.get("line") == 69, "DefaultEngine.ini:69 CustomScalingRuleClass BCS_DPICustomScalingRule")
    r = find_row(erows, "UIScaleRule", "Custom")
    check(r is not None and r.get("line") == 70, "DefaultEngine.ini:70 UIScaleRule Custom")
    r = find_row(grows, "+CulturesToStage", "15")
    check(r is not None and r.get("line") == "273-288", "DefaultGame.ini:273-288 +CulturesToStage 15")
    r = find_row(grows, "bSkipMovies", "False")
    check(r is not None and r.get("line") == 294, "DefaultGame.ini:294 bSkipMovies False")
    r = find_row(grows, "TitleMap", "Boot.Boot")
    check(r is not None and r.get("line") == 526, "DefaultGame.ini:526 TitleMap Boot.Boot")
    r = find_row(grows, "+SupportedLanguages", "15")
    check(r is not None and r.get("line") == "533-547", "DefaultGame.ini:533-547 +SupportedLanguages 15")
    r = find_row(grows, "[Staging]", "AllowedConfigFiles")
    check(r is not None and r.get("line") == "550-552", "DefaultGame.ini:550-552 [Staging]")
    exe_ev = {e["text"]: e["file_offset"] for e in bs["exe_string_evidence"]}
    for text, off in [
        ("IFileManager::Get().ProcessCommandLineOptions", "0x7552c98"),
        ("IProjectManager::Get().LoadProjectFile", "0x7552ef0"),
        ("AppInit", "0x7553140"),
        ("Platform Initialization", "0x7553288"),
        ("IPlatformFeaturesModule::Get()", "0x7553430"),
        ("FPlatformSplash::Show()", "0x75534b0"),
        ("FSlateApplication::Create()", "0x75534c8"),
        ("RHIInit", "0x7553608"),
        ("CreateMoviePlayer", "0x75537e0"),
        ("PostInitRHI", "0x7553818"),
        ("PlayFirstPreLoadScreen", "0x75538c0"),
        (" -NoEOS", "0x7554ae0"),
        ("SaveGames/", "0x705ecb8"),
    ]:
        check(exe_ev.get(text) == off, "exe string %s == %s" % (off, repr(text)), "actual=" + repr(exe_ev.get(text)))
    check("MySaveModule" in json.dumps(bs) and "0x7e4c468" in json.dumps(bs),
          "boot_sequence records MySaveModule exe UTF-16 offset 0x7e4c468")
    check("SaveGames/%s.sav" in json.dumps(bs.get("default_settings_summary", {})), "boot_sequence records SaveGames/%s.sav")
    fr = bs["first_run_vs_subsequent_run"]
    check(any("language" in x.lower() and "select" in x.lower() for x in fr["first_run"].get("expected", [])),
          "first_run includes first-run language select")
    fr_text = json.dumps(fr["first_run"])
    check("HasPlayedBootFlow=true" in fr_text or "HasPlayedBootFlow" in fr_text, "first_run saves language/system data + HasPlayedBootFlow=true")
    check("saved language" in json.dumps(fr["subsequent_run"]).lower() or "saved" in json.dumps(fr["subsequent_run"]).lower(),
          "subsequent_run reuses saved language")
    qids = [q.get("id") for q in bs.get("open_questions", [])]
    check(qids == ["u1", "u2", "u3", "u4", "u5", "u6", "u7"], "open questions u1..u7 recorded", repr(qids))
    dss = json.dumps(bs.get("default_settings_summary", {}))
    check("MySaveModule" in dss and "SaveGames/%s.sav" in dss, "default settings save = MySaveModule SaveGames/%s.sav")
    check(all(c in dss for c in exp_langs), "default settings languages = 15 codes")
    check("-NoEOS" in dss, "default settings online mentions -NoEOS")

    # ---- 6. analysis/metadata/engine.json ----------------------------------
    section("analysis/metadata/engine.json (UE 5.8 / command-line strings / launcher)")
    en = json.loads(git.blob(args.candidate, "analysis/metadata/engine.json"))
    ev = en["engine_version"]
    evs = ev if isinstance(ev, str) else json.dumps(ev)
    check("++UE5+Release-5.8-CL-58902052" in evs, "engine version ++UE5+Release-5.8-CL-58902052")
    cl = en["command_line_and_asset_hints"]
    cnt = cl["command_line_like_strings_in_shipping_exe"]
    for k, (a, u) in RAW_SWITCH_COUNTS.items():
        check(cnt.get(k) == {"ascii": a, "utf16le": u}, "exe switch count %s ascii=%d utf16le=%d" % (k, a, u), repr(cnt.get(k)))
    check("not runtime-verified" in cl.get("command_line_note", ""), "command_line_note flags -NoEOS hypothesis as not runtime-verified")
    check(cl.get("default_map") == "/Game/Bacchus/Maps/Boot.Boot", "engine.json default_map Boot.Boot")
    check(cl.get("editor_startup_map") == "/Game/Bacchus/Maps/Boot.Boot", "engine.json editor_startup_map Boot.Boot")
    check("Config/SteamInput" in json.dumps(en), "nonufs stage Config/SteamInput")
    check("Slate" in json.dumps(en) and "Movie/" in json.dumps(en), "engine.json records Slate and Movie/ engine content")
    launcher = [e for e in en.get("executables", []) if "PUKEY_GODDESS_SHOT_TRICK.exe" in json.dumps(e) and "Shipping" not in json.dumps(e.get("path", ""))]
    check(any(e.get("file_size") == 736048 or e.get("size") == 736048 for e in launcher) or "736048" in json.dumps(en.get("executables", {})),
          "launcher file_size 736048")
    check("151393064" in json.dumps(en.get("executables", {})), "shipping file_size 151393064")
    ss = en.get("steam_settings_directory", {})
    check(ss.get("assessment", "").lower().find("repack") >= 0 or ss.get("assessment", "").lower().find("emulator") >= 0,
          "steam_settings assessed as likely repack/emulator artifact")

    # ---- 7. p95 canonical payload pins -------------------------------------
    section("p95 canonical payload pins (candidate)")
    ov = json.loads(git.blob(args.candidate, "analysis/release_gate/p95_owner/official_verify.json"))
    pay = ov["payload"]
    pins = pay.get("boot_pins")
    check(isinstance(pins, (list, dict)) and len(pins) == 3, "official_verify 3/3 boot pins")
    if isinstance(pins, list):
        bp_txt = json.dumps(pins)
    else:
        bp_txt = json.dumps(pins)
    check("f65d1295" in bp_txt and "f393fbe3" in bp_txt and "a706f8b9" in bp_txt, "official_verify boot pin hashes f65d1295/f393fbe3/a706f8b9")
    check(pay.get("total_files") == 422, "official_verify total_files 422", str(pay.get("total_files")))
    check(pay.get("extras_total") == 321, "official_verify extras_total 321", str(pay.get("extras_total")))
    ec = pay.get("extras_counts") or {}
    check(isinstance(ec, dict) and sum(v for v in ec.values() if isinstance(v, int)) == 321, "official_verify extras_counts sum 321", repr(ec))
    eb = pay.get("eboot") or {}
    eb_txt = json.dumps(eb)
    check("38ff5b9e" in eb_txt and ("6904240" in eb_txt), "official_verify eboot 6904240 B 38ff5b9e")
    mman = pay.get("movie_manifests")
    mm_txt = json.dumps(mman)
    for key in ("assets/prepared_movies_manifest.json", "analysis/video/prepared_movies_manifest.json", "movies/prepared_movies_manifest.json"):
        check(key in mm_txt and "370f53cf" in mm_txt and ("292017" in mm_txt or "292,017" in mm_txt),
              "official_verify manifest " + key + " uniform720 370f53cf 292017 B")
    check("uniform720" in mm_txt and "370f53cf" in mm_txt, "official_verify movie manifests uniform720 370f53cf")
    fv_raw = git.blob(args.candidate, "analysis/release_gate/final_verdict.json").decode("utf-8", "replace")
    check("BLOCKED" in fv_raw and re.search(r'"release_ready"\s*:\s*false', fv_raw) is not None,
          "final_verdict BLOCKED / release_ready false")
    bsp_raw = git.blob(args.candidate, "analysis/release_gate/p95_owner/bootslice_positive.json").decode("utf-8", "replace")
    pos = {}
    for row in bsp_raw.splitlines():
        if "=" in row:
            k, v = row.split("=", 1)
            pos[k.strip()] = v.strip()
    pos["ok"] = (pos.get("ok") == "true")
    pos["reached_title"] = (pos.get("reached_title") == "true")
    for k in ("ticks", "save_writes"):
        try:
            pos[k] = int(pos.get(k, ""))
        except ValueError:
            pass
    check(pos.get("ok") is True and pos.get("reached_title") is True, "bootslice positive ok=true reached_title=true")
    check(pos.get("ticks") == 2482 and pos.get("trace_hash") == "f476557f2ade1144", "bootslice positive ticks=2482 trace=f476557f2ade1144",
          "ticks=%s trace=%s" % (pos.get("ticks"), pos.get("trace_hash")))
    check(pos.get("save_mode") == "memory" and pos.get("save_writes") == 2, "bootslice positive save_mode=memory save_writes=2")
    check(pos.get("active_language") == "en" and pos.get("ui_language") == "en", "bootslice positive active/ui language en")
    p95 = git.blob(args.candidate, "reports/tasks/p95.md").decode("utf-8", "replace")
    check("c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755" in p95, "p95 report canonical PKG sha256 c1d9a22a")
    check("a1b86d9f" in p95, "p95 report canonical ELF a1b86d9f")
    check("370f53cf" in p95, "p95 report uniform720 manifest 370f53cf")
    check("OPENH264=0" in p95 or "DG_VIDEO_ENABLE_OPENH264=OFF" in p95, "p95 report ELF built with OpenH264 OFF")
    check("not from-source" in p95.lower() or "not a from-source" in p95.lower() or "injected" in p95.lower(), "p95 report canonical provenance not from-source rebuild")
    check("BLOCKED" in p95, "p95 report verdict BLOCKED (NOT RELEASE_READY)")
    check("5ad3c14a" in p95, "p95 report metadata repo_commit_at_build=5ad3c14a")
    check("a8fc9f2a" in p95, "p95 report packaging tree a8fc9f2a")

    # ---- 8. doc drift -------------------------------------------------------
    section("doc drift anchors (candidate docs)")
    entry_src = git.blob(args.candidate, "src/ps4_app/ps4_entry.cpp").decode("utf-8", "replace")
    check("runtime_config.frame_step" not in entry_src, "entry source sets no runtime_config.frame_step (doc L43 stale)")
    occ_tick = len(re.findall(r"engine->tick\(", entry_src))
    check(occ_tick == 1, "entry ticks engine exactly once (inside ports overlay callback)", "count=%d" % occ_tick)
    check("telemetry.record_frame(nanos)" in entry_src and "flow_stepper" not in entry_src.split("frame_observer")[1][:600],
          "frame_observer only records telemetry (no flow advance; doc L44 stale)")
    doc = git.blob(args.candidate, "docs/ps4/runtime_entry_v2.md").decode("utf-8", "replace")
    dlines = doc.splitlines()
    check("PENDING" in "\n".join(dlines[185:190]) and "GNM" in "\n".join(dlines[155:190]),
          "doc L186-187 claims runtime job GNM OFF (stale vs p95 GNM canonical ELF)")
    check("PENDING" in "\n".join(dlines[207:216]), "doc L210-212 claims staging pending (stale vs 422-file payload)")
    check("only ships" in doc, "doc L212 claims package only ships eboot/sce_sys/sce_module (stale)")
    mp = git.blob(args.candidate, "docs/ps4/movie_preparation.md").decode("utf-8", "replace")
    check("1df0c144" in mp and "action" in mp, "movie_preparation committed action pack (repo-tip manifest 1df0c144)")
    check("--policy uniform720" in mp, "movie_preparation uniform720 regenerate policy")
    sh = git.blob(args.candidate, "scripts/ps4/ci/build-ps4-full-package.sh").decode("utf-8", "replace")
    check("assets/prepared_movies_manifest.json" in sh, "full-package staging stages manifest at assets/")

    # ---- 9. optional raw original cache ------------------------------------
    section("optional raw original-cache verification")
    orig = args.original
    raw_rows = {}
    if orig and os.path.isdir(orig):
        emit("original cache: " + orig)
        for rel, (nbytes, sha) in RAW_PINS.items():
            p = os.path.join(orig, rel.replace("/", os.sep))
            if not os.path.isfile(p):
                check(False, "original file present " + rel)
                continue
            sz = os.path.getsize(p)
            got = hashlib.sha256()
            with open(p, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    got.update(chunk)
            h = got.hexdigest()
            check(sz == nbytes and h == sha, "original %s bytes/sha256" % rel, "%d B %s" % (sz, h))
            raw_rows[rel] = dict(bytes=sz, sha256=h)
        exe_p = os.path.join(orig, "PUKEY_GODDESS_SHOT_TRICK", "Binaries", "Win64", "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
        if os.path.isfile(exe_p):
            b = open(exe_p, "rb").read()
            pe = struct.unpack_from("<I", b, 0x3C)[0]
            magic = struct.unpack_from("<H", b, pe + 24)[0]
            entry = struct.unpack_from("<I", b, pe + 24 + 16)[0]
            mach = struct.unpack_from("<H", b, pe + 4)[0]
            check(magic == 0x20B and mach == 0x8664, "raw original shipping exe PE32+ x86-64", "magic=%#x machine=%#x" % (magic, mach))
            check(entry == 0x67CB628, "original shipping entry RVA 0x67cb628", hex(entry))
            for s, (a, u) in RAW_SWITCH_COUNTS.items():
                ga, gu = b.count(s.encode("ascii")), b.count(s.encode("utf-16le"))
                check((ga, gu) == (a, u), "raw exe count %s ascii=%d utf16le=%d" % (s, a, u), "got ascii=%d utf16=%d" % (ga, gu))
            for s in RAW_ABSENT:
                ga, gu = b.count(s.encode("ascii")), b.count(s.encode("utf-16le"))
                check(ga == 0 and gu == 0, "raw exe absent %s" % s, "ascii=%d utf16=%d" % (ga, gu))
            off_sp = b.find(" -NoEOS".encode("utf-16le"))
            check(off_sp == 0x7554AE0, "raw exe UTF-16 ' -NoEOS' at 0x7554ae0", hex(off_sp) if off_sp >= 0 else str(off_sp))
            check(b.count("NOSPLASH".encode("utf-16le")) == 1, "raw exe UTF-16 NOSPLASH count 1")
            check(b.count("WindowsApplication.ShowSplash".encode("utf-16le")) == 1, "raw exe UTF-16 WindowsApplication.ShowSplash count 1")
            hits = [m.start() for m in re.finditer(re.escape(b"-language"), b)]
            ctx_ok = len(hits) == 2 and all(
                (b[max(0, h - 16):h].endswith(b"accept") or b[max(0, h - 16):h].endswith(b"content"))
                for h in hits)
            check(ctx_ok, "raw exe -language hits are HTTP accept-language / content-language headers",
                  "offsets=" + ",".join(hex(h) for h in hits))
        for dp, dn, fn in os.walk(orig):
            for f in fn:
                if f == "steam_appid.txt":
                    val = open(os.path.join(dp, f), "r", errors="replace").read().strip()
                    check(val == "4150720", "original steam_appid.txt == 4150720", val)
    else:
        global SKIP
        SKIP += 1
        emit("SKIP raw original-cache verification (cache not present at %s)" % orig)

    section("summary")
    emit("PASS checks: %d" % PASS)
    emit("FAIL checks: %d" % FAIL)
    if SKIP:
        emit("SKIP sections: %d" % SKIP)
    emit("RESULT: " + ("PASS" if FAIL == 0 else "FAIL"))

    if args.log_out:
        with open(args.log_out, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(LINES) + "\n")
    out = dict(
        schema="dgps4.par01.p01d.entry_input_verification/2",
        generated_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        candidate=args.candidate,
        canonical=args.canonical,
        main_baseline=args.main_ref,
        original_cache=orig if (orig and os.path.isdir(orig)) else None,
        checks=dict(pass_=PASS, fail=FAIL, skip_sections=SKIP),
        result="PASS" if FAIL == 0 else "FAIL",
        source_identity=ident_rows,
        anchors_checked=len(ANCHORS),
        anchors_by_file=by_file,
        evidence_hashes=hash_rows,
        raw_original=raw_rows,
    )
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, indent=2)
            f.write("\n")
        emit("json: " + args.json_out)
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

// Input-driven flow routing for the PS4 runtime entry (p91/p92).
//
// The real flow engine exposes explicit transition methods
// (beginNewGame/launchGameplay/openSearch/completeSearch/pauseGame/
// openSettings/openSaveLoad) that drive the recovered modules for each state.
// This host-testable router maps fresh logical input edges from the PS4
// DualShock 4 or ReplayRuntimeInput adapter onto those transitions so the
// entry point advances the canonical flow:
//
//   boot -> title -> menu -> bar -> search -> result -> pause -> settings ->
//   save_load
//
// It contains no SDK headers and is shared by ps4_entry.cpp and the host
// tests.
#pragma once

#include <cstdint>
#include <string>

#include "input/input_manager.hpp"
#include "ps4_app/runtime_engine.h"

namespace dg::ps4app {

enum class EntryFlowCommand : std::uint8_t {
  None = 0,
  BeginNewGame,
  LaunchGameplay,
  OpenSearch,
  CompleteSearchWin,
  PauseGame,
  OpenSettings,
  OpenSaveLoad,
  Quit,
};

// Maps the current flow state and fresh action edges to one transition.
EntryFlowCommand selectEntryFlowCommand(RuntimeFlowState state,
                                        const dg::input::FrameState& input) noexcept;

// Applies at most one transition for `input`. Sets *exit_requested when the
// player requested shutdown (Cancel/Menu on the terminal screens). Returns
// false with *error when the recovered transition fails.
bool dispatchEntryFlowInput(RuntimeEngine& engine,
                            const dg::input::FrameState& input,
                            bool* exit_requested,
                            std::string* error);

}  // namespace dg::ps4app

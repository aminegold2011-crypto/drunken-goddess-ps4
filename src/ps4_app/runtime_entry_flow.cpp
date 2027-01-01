#include "ps4_app/runtime_entry_flow.h"

#include <string>

namespace dg::ps4app {
namespace {

bool justPressed(const dg::input::FrameState& input,
                 dg::input::LogicalAction action) noexcept {
  return input.action(action).just_pressed;
}

}  // namespace

EntryFlowCommand selectEntryFlowCommand(
    RuntimeFlowState state, const dg::input::FrameState& input) noexcept {
  const bool confirm = justPressed(input, dg::input::LogicalAction::Confirm);
  const bool cancel = justPressed(input, dg::input::LogicalAction::Cancel);
  const bool menu = justPressed(input, dg::input::LogicalAction::Menu);
  const bool tab_right = justPressed(input, dg::input::LogicalAction::TabRight);

  switch (state) {
    case RuntimeFlowState::Title:
      if (confirm) return EntryFlowCommand::BeginNewGame;
      if (cancel) return EntryFlowCommand::Quit;
      break;
    case RuntimeFlowState::Menu:
      if (confirm) return EntryFlowCommand::LaunchGameplay;
      if (cancel) return EntryFlowCommand::Quit;
      break;
    case RuntimeFlowState::Bar:
      if (confirm) return EntryFlowCommand::OpenSearch;
      if (menu) return EntryFlowCommand::PauseGame;
      if (cancel) return EntryFlowCommand::Quit;
      break;
    case RuntimeFlowState::Search:
      if (confirm) return EntryFlowCommand::CompleteSearchWin;
      if (cancel) return EntryFlowCommand::Quit;
      break;
    case RuntimeFlowState::Result:
      if (confirm) return EntryFlowCommand::PauseGame;
      if (cancel) return EntryFlowCommand::Quit;
      break;
    case RuntimeFlowState::Pause:
      if (confirm || menu) return EntryFlowCommand::OpenSettings;
      if (cancel) return EntryFlowCommand::Quit;
      break;
    case RuntimeFlowState::Settings:
      if (confirm || tab_right) return EntryFlowCommand::OpenSaveLoad;
      if (cancel) return EntryFlowCommand::Quit;
      break;
    case RuntimeFlowState::SaveLoad:
      if (confirm || cancel || menu) return EntryFlowCommand::Quit;
      break;
    case RuntimeFlowState::Boot:
    case RuntimeFlowState::None:
    case RuntimeFlowState::Count:
      break;
  }
  return EntryFlowCommand::None;
}

bool dispatchEntryFlowInput(RuntimeEngine& engine,
                            const dg::input::FrameState& input,
                            bool* exit_requested,
                            std::string* error) {
  const EntryFlowCommand command =
      selectEntryFlowCommand(engine.currentState(), input);
  if (command == EntryFlowCommand::None) {
    return true;
  }
  if (command == EntryFlowCommand::Quit) {
    if (exit_requested != nullptr) {
      *exit_requested = true;
    }
    return true;
  }

  std::string detail;
  bool ok = false;
  switch (command) {
    case EntryFlowCommand::BeginNewGame:
      ok = engine.beginNewGame(&detail);
      break;
    case EntryFlowCommand::LaunchGameplay:
      ok = engine.launchGameplay(&detail);
      break;
    case EntryFlowCommand::OpenSearch:
      ok = engine.openSearch(&detail);
      break;
    case EntryFlowCommand::CompleteSearchWin:
      ok = engine.completeSearch(true, &detail);
      break;
    case EntryFlowCommand::PauseGame:
      ok = engine.pauseGame(&detail);
      break;
    case EntryFlowCommand::OpenSettings:
      ok = engine.openSettings(&detail);
      break;
    case EntryFlowCommand::OpenSaveLoad:
      ok = engine.openSaveLoad(&detail);
      break;
    case EntryFlowCommand::None:
    case EntryFlowCommand::Quit:
      return true;
  }
  if (!ok) {
    if (error != nullptr) {
      *error = detail.empty() ? "runtime flow transition failed" : detail;
    }
    return false;
  }
  return true;
}

}  // namespace dg::ps4app

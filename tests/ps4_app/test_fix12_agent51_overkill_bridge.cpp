// fix12 helper agent-51 regression test: P03-C overkill condition bridge.
//
// Bug on owner WIP e2019bb3 (a33 W1): RuntimeEngine::launch_gameplay built the
// session StoryScriptRunner without Options::condition_state, and
// run_full_round_scenario passed no overkill update into the runner. The a25
// on_overkill_evaluated observer updated RuntimeEngine::Impl::story_state, but
// the decoded session scripts read the runner's private RuntimeState, so
// BCS_ChobiCondition_FamOverkill in CS_Battle_Win (If_0 export 235 /
// If_9 export 237) and CS_EVENT_010_00 (If_1 export 55) always evaluated
// false on the turn-4 overkill round (Fam 118/6, excess 112 >= margin 10).
//
// This test proves the condition branches in the decoded bundle and pins the
// host-observable result on both the scenario driver and the production
// RuntimeEngine::launch_gameplay path. Original game evidence for the
// condition provider and overkill predicate is documented in
// docs/gameplay/scoring_recovered.md and
// reports/helpers/fix12-agent-25.md (IsFamOverkill 0x144df26b0,
// GetExcessAlcohol 0x144daa4d0, BCS_ChobiCondition_FamOverkill 0x144d91550).
#include "ps4_app/runtime_engine.h"

#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <memory>
#include <string>
#include <system_error>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/story/script.hpp"
#include "gameplay/main_game_session.h"
#include "gameplay/story_script_runner.h"

#ifndef DG_FIX12_AGENT51_REPO_ROOT
#define DG_FIX12_AGENT51_REPO_ROOT "."
#endif

namespace {

using dg::gameplay::session::ScenarioResult;
using dg::gameplay::session::ScriptExecution;
using dg::gameplay::session::StoryScriptRunner;
using dg::ps4app::RuntimeEngine;
using dg::ps4app::RuntimeEngineConfig;
using dg::ps4app::RuntimeEngineStatus;

int g_failures = 0;

void reportFailure(const char* file, int line, const char* expression) {
  ++g_failures;
  std::printf("FAIL %s:%d: %s\n", file, line, expression);
}

#define CHECK(expr)                                    \
  do {                                                 \
    if (!(expr)) {                                     \
      reportFailure(__FILE__, __LINE__, #expr);        \
    }                                                  \
  } while (false)

#define CHECK_EQ(actual, expected)                                     \
  do {                                                                 \
    const auto& a_ = (actual);                                         \
    const auto& e_ = (expected);                                       \
    if (!(a_ == e_)) {                                                 \
      reportFailure(__FILE__, __LINE__, #actual " == " #expected);     \
      std::printf("  actual:   %s\n  expected: %s\n",                  \
                  std::to_string(a_).c_str(), std::to_string(e_).c_str()); \
    }                                                                  \
  } while (false)

#define CHECK_STR(actual, expected)                                    \
  do {                                                                 \
    const std::string a_ = (actual);                                   \
    const std::string e_ = (expected);                                 \
    if (!(a_ == e_)) {                                                 \
      reportFailure(__FILE__, __LINE__, #actual " == " #expected);     \
      std::printf("  actual:   %s\n  expected: %s\n", a_.c_str(),      \
                  e_.c_str());                                         \
    }                                                                  \
  } while (false)

std::shared_ptr<const dg::story::ScriptLibrary> loadBundle() {
  const std::filesystem::path bundle =
      std::filesystem::path(DG_FIX12_AGENT51_REPO_ROOT) /
      "analysis/gameplay/story_bundle.json";
  dg::save::Result<dg::story::ScriptLibrary> loaded =
      dg::story::ScriptLibrary::load_from_file(bundle.string());
  if (!loaded.ok()) {
    std::printf("story bundle load failed: %s\n", loaded.error().message.c_str());
    return nullptr;
  }
  return std::make_shared<const dg::story::ScriptLibrary>(loaded.take());
}

long long executedCommands(const ScriptExecution& execution) {
  return static_cast<long long>(execution.executed_commands);
}

bool hasExport(const ScriptExecution& execution, int export_index) {
  for (const dg::story::OutputEvent& event : execution.events) {
    if (event.export_index == export_index) {
      return true;
    }
  }
  return false;
}

}  // namespace

int main() {
  const std::shared_ptr<const dg::story::ScriptLibrary> library = loadBundle();
  CHECK(library != nullptr);
  if (library == nullptr) {
    std::printf("dg_fix12_agent51_overkill_bridge_tests: %d failure(s)\n", g_failures);
    return 1;
  }

  // -----------------------------------------------------------------------
  // A. Decoded CS_Battle_Win / CS_EVENT_010_00 FamOverkill branch semantics.
  //    CS_Battle_Win If_0 export 235 (BCS_ChobiCondition_FamOverkill):
  //      Then (overkill): Dialogue_0(13) PlaySE_0(50) If_0(236 FamTableLevel:
  //        PlayFamAnim_1(49)/Random_0(263)/PlaySE(53)/Wait(283)/
  //        VoiceSyncDialogue_0(79)/SpawnEffect_0(67)) -> 122 commands.
  //      Else (no overkill): Dialogue_1(14) PreloadFamAnim_0(55)
  //        PlaySE_1(51) PlayFamAnim_0(47) Wait_0(286) Switch_0(276)
  //        SpawnEffect_0(69) -> 117 commands; If_9(237) runs in both orders
  //        but its Then (TiltBoard_0(78), ShowOverkillBonus_0(66)) only with
  //        FamOverkill=true.
  //    CS_EVENT_010_00 If_1 export 55: Then TiltBoard_0(32),
  //      ShowOverkillBonus_0(27) -> +2 commands (57 -> 59).
  //    Total delta over the two scripts = +7 (174 -> 181), matching the
  //    full-round 1089 -> 1096 command delta.
  // -----------------------------------------------------------------------
  {
    StoryScriptRunner runner(library);
    CHECK(runner.condition_state().battle.fam_overkill == false);
    runner.run_script("CS_Battle_Win", false, {});
    runner.run_script("CS_EVENT_010_00", false, {});
    const ScriptExecution* win_false = runner.last_execution("CS_Battle_Win");
    const ScriptExecution* event_false = runner.last_execution("CS_EVENT_010_00");
    CHECK(win_false != nullptr && win_false->found && win_false->finished &&
          !win_false->faulted);
    CHECK(event_false != nullptr && event_false->found &&
          event_false->finished && !event_false->faulted);
    if (win_false != nullptr && event_false != nullptr) {
      CHECK_EQ(executedCommands(*win_false), 117LL);
      CHECK_EQ(executedCommands(*event_false), 57LL);
      // Non-overkill control: Else branch of CS_Battle_Win If_0, no
      // overkill UI in either script.
      CHECK(hasExport(*win_false, 235));
      CHECK(hasExport(*win_false, 14));   // Dialogue_1
      CHECK(hasExport(*win_false, 55));   // PreloadFamAnim_0
      CHECK(hasExport(*win_false, 51));   // PlaySE_1
      CHECK(hasExport(*win_false, 47));   // PlayFamAnim_0
      CHECK(hasExport(*win_false, 286));  // Wait_0
      CHECK(hasExport(*win_false, 276));  // Switch_0
      CHECK(hasExport(*win_false, 237));  // If_9 condition false
      CHECK(!hasExport(*win_false, 13));  // Dialogue_0 (Then)
      CHECK(!hasExport(*win_false, 49));  // PlayFamAnim_1 (Then)
      CHECK(!hasExport(*win_false, 78));  // TiltBoard_0 (overkill)
      CHECK(!hasExport(*win_false, 66));  // ShowOverkillBonus_0 (overkill)
      CHECK_EQ(win_false->command_count("BCS_ChobiCommand_ShowOverkillBonus_0"), 0);
      CHECK_EQ(win_false->command_count("BCS_ChobiCommand_TiltBoard_0"), 0);
      CHECK(hasExport(*event_false, 55));  // If_1 condition false
      CHECK(!hasExport(*event_false, 32)); // TiltBoard_0
      CHECK(!hasExport(*event_false, 27)); // ShowOverkillBonus_0
      CHECK_EQ(event_false->command_count("BCS_ChobiCommand_ShowOverkillBonus_0"), 0);
      const long long false_commands =
          executedCommands(*win_false) + executedCommands(*event_false);
      CHECK_EQ(false_commands, 174LL);

      // Apply the recovered overkill predicate (Fam 118/6 -> excess 112 >=
      // default margin 10) to the runner condition state, exactly like the
      // fixed session bridge does with ctx.fam_intoxication/fam_alcohol_max.
      const dg::gameplay::scoring::ScoringHooks hooks;
      CHECK(dg::event_runtime::apply_fam_overkill(runner.condition_state(),
                                                  118, 6, hooks));
      CHECK(runner.condition_state().battle.fam_overkill);
      runner.run_script("CS_Battle_Win", false, {});
      runner.run_script("CS_EVENT_010_00", false, {});
      const ScriptExecution* win_true = runner.last_execution("CS_Battle_Win");
      const ScriptExecution* event_true =
          runner.last_execution("CS_EVENT_010_00");
      CHECK(win_true != nullptr && win_true->found && win_true->finished &&
            !win_true->faulted);
      CHECK(event_true != nullptr && event_true->found &&
            event_true->finished && !event_true->faulted);
      if (win_true != nullptr && event_true != nullptr) {
        CHECK_EQ(executedCommands(*win_true), 122LL);
        CHECK_EQ(executedCommands(*event_true), 59LL);
        // Overkill: Then branch of If_0 -> Dialogue_0/PlaySE_0/If_0(236)/
        // PlayFamAnim_1/Random/Wait/VoiceSyncDialogue/SpawnEffect and Then of
        // If_9 -> TiltBoard_0 + ShowOverkillBonus_0; the non-overkill Else
        // chain (PreloadFamAnim/PlayFamAnim_0/Wait/Switch) is skipped.
        CHECK(hasExport(*win_true, 235));
        CHECK(hasExport(*win_true, 13));   // Dialogue_0
        CHECK(hasExport(*win_true, 50));   // PlaySE_0
        CHECK(hasExport(*win_true, 236));  // If_0 FamTableLevel (nested in Then)
        CHECK(hasExport(*win_true, 49));   // PlayFamAnim_1 (236 Else)
        CHECK(hasExport(*win_true, 263));  // Random_0 (236 Else)
        CHECK(hasExport(*win_true, 53));   // PlaySE_0 (Random branch)
        CHECK(hasExport(*win_true, 283));  // Wait_0
        CHECK(hasExport(*win_true, 79));   // VoiceSyncDialogue_0 (Random)
        CHECK(hasExport(*win_true, 67));   // SpawnEffect_0 (236 Else)
        CHECK(hasExport(*win_true, 78));   // TiltBoard_0 (overkill)
        CHECK(hasExport(*win_true, 66));   // ShowOverkillBonus_0 (overkill)
        CHECK(!hasExport(*win_true, 14));  // Dialogue_1 (Else)
        CHECK(!hasExport(*win_true, 55));  // PreloadFamAnim_0 (Else)
        CHECK(!hasExport(*win_true, 51));  // PlaySE_1 (Else)
        CHECK(!hasExport(*win_true, 47));  // PlayFamAnim_0 (Else)
        CHECK(!hasExport(*win_true, 286)); // Wait_0 (Else)
        CHECK(!hasExport(*win_true, 276)); // Switch_0 (Else)
        CHECK(!hasExport(*win_true, 48));  // PlayFamAnim_0 (236 Then)
        CHECK(!hasExport(*win_true, 52));  // PlaySE_0 (236 Then)
        CHECK(!hasExport(*win_true, 285)); // Wait_0 (236 Then)
        CHECK_EQ(win_true->command_count("BCS_ChobiCommand_ShowOverkillBonus_0"), 1);
        CHECK_EQ(win_true->command_count("BCS_ChobiCommand_TiltBoard_0"), 1);
        CHECK(hasExport(*event_true, 55));  // If_1 condition true
        CHECK(hasExport(*event_true, 32));  // TiltBoard_0
        CHECK(hasExport(*event_true, 27));  // ShowOverkillBonus_0
        CHECK_EQ(event_true->command_count("BCS_ChobiCommand_ShowOverkillBonus_0"), 1);
        CHECK_EQ(event_true->command_count("BCS_ChobiCommand_TiltBoard_0"), 1);
        const long long true_commands =
            executedCommands(*win_true) + executedCommands(*event_true);
        CHECK_EQ(true_commands, 181LL);
        CHECK_EQ(true_commands - false_commands, 7LL);
      }
    }
  }

  // -----------------------------------------------------------------------
  // B. run_full_round_scenario with a decoded StoryScriptRunner: the scenario
  //    bridge mirrors the original live-subsystem condition read, so turn 4
  //    (the single overkill Cheer) drives the Then branch of
  //    CS_EVENT_010_00 If_1 (+2 commands). fix12 F2 with corrected MarkFamWon
  //    polarity (0x144e0d530 returns TRUE on the fresh save): BustBartender
  //    runs only CS_EVENT_010_00 (not CS_Battle_Win), so the full round
  //    executes 56 scripts and 974 decoded commands; with default
  //    bIsRecoverCoinFlip=false (no WB_CoinFlip_C @4963 rows) the merged
  //    fix12e tree (a57 R3 a13 F3/F4 + a60 F7 + a18 F5 + a20 F1/F2 union;
  //    fix03 scoring changes leave this trace unchanged) is 597 entries /
  //    153 ticks / d4693f732f73531a, matching helper agent-47 b590bd1f.
  // -----------------------------------------------------------------------
  {
    auto runner = std::make_shared<StoryScriptRunner>(library);
    const ScenarioResult round =
        dg::gameplay::session::run_full_round_scenario(20261229, runner);
    CHECK_EQ(round.ticks, std::uint64_t(153));
    CHECK_EQ(round.trace.size(), std::size_t(597));
    CHECK_STR(round.trace_hash, std::string("d4693f732f73531a"));
    CHECK_EQ(runner->executions().size(), std::size_t(56));
    CHECK_EQ(runner->completed().size(), std::size_t(56));
    CHECK_EQ(runner->aborted().size(), std::size_t(0));
    long long commands = 0;
    int faults = 0;
    for (const ScriptExecution& execution : runner->executions()) {
      if (!execution.found || !execution.finished || execution.faulted) {
        ++faults;
      }
      commands += executedCommands(execution);
    }
    CHECK_EQ(faults, 0);
    CHECK_EQ(commands, 974LL);
    const ScriptExecution* event_010 =
        runner->last_execution("CS_EVENT_010_00");
    // F2: the fresh save has bFamWon=0, MarkFamWon returns TRUE, so
    // CS_EVENT_010_00 is the only T26 result script selected; CS_Battle_Win
    // is covered standalone in section A above.
    CHECK(runner->last_execution("CS_Battle_Win") == nullptr);
    CHECK(event_010 != nullptr && event_010->found && event_010->finished &&
          !event_010->faulted);
    if (event_010 != nullptr) {
      CHECK_EQ(executedCommands(*event_010), 59LL);
      CHECK(hasExport(*event_010, 55));
      CHECK(hasExport(*event_010, 32));
      CHECK(hasExport(*event_010, 27));
      CHECK_EQ(event_010->command_count("BCS_ChobiCommand_ShowOverkillBonus_0"),
               1);
      CHECK_EQ(event_010->command_count("BCS_ChobiCommand_TiltBoard_0"), 1);
      // Typed show_overkill_bonus event emitted by the mapped handler for the
      // single BCS_ChobiCommand_ShowOverkillBonus execution (W1 condition
      // FamOverkill If_1 Then branch, export 27).
      CHECK_EQ(event_010->event_count("show_overkill_bonus"), 1);
      CHECK_EQ(event_010->class_count("BCS_ChobiCommand_ShowOverkillBonus"), 1);
    }
  }

  // -----------------------------------------------------------------------
  // C. Production RuntimeEngine::launch_gameplay path (W1 + F2): the runner
  //    shares StoryState with runtime_gameplay/story_state, so the a25
  //    on_overkill_evaluated -> apply_battle_overkill update is visible to
  //    the decoded scripts. With corrected F2 only CS_EVENT_010_00 runs at
  //    T26 (56 scripts); the W1 FamOverkill If_1 adds +2 commands over the
  //    972 baseline of the other scripts (-> 974), and the merged fix12e
  //    trace is 597 entries / 153 ticks / d4693f732f73531a. The single
  //    ShowOverkillBonus command must also be visible on the production
  //    RuntimeEngineStatus counter (gameplay_script_show_overkill_bonus_commands
  //    == 1, restored here after a20's F2 pin refresh dropped the assertion).
  // -----------------------------------------------------------------------
  {
    const std::filesystem::path repo_root = DG_FIX12_AGENT51_REPO_ROOT;
    const std::filesystem::path save_root =
        std::filesystem::temp_directory_path() /
        "dg_fix12_agent51_overkill_bridge_tests";
    std::error_code ec;
    std::filesystem::remove_all(save_root, ec);
    std::filesystem::create_directories(save_root, ec);
    CHECK(!ec);

    RuntimeEngineConfig config;
    config.repo_root = repo_root.string();
    config.save_root = save_root.string();
    config.language = "en";
    config.system_language = "en";
    config.skip_splash = true;
    config.write_boot_outputs = false;
    config.allow_missing_assets = true;
    config.viewport_width = 1280;
    config.viewport_height = 720;
    std::uint64_t fake_clock = 1'000'000'000ULL;
    config.state_clock = [&fake_clock]() -> std::uint64_t {
      fake_clock += 1'000'000ULL;
      return fake_clock;
    };

    RuntimeEngine engine(config);
    std::string error;
    CHECK(engine.initialize(&error));
    if (!engine.initialized()) {
      std::printf("initialize error: %s\n", error.c_str());
    } else {
      CHECK(engine.start(&error));
      if (!engine.running()) {
        std::printf("start error: %s\n", error.c_str());
      }
      CHECK(engine.runFullFlow(&error));
      if (!error.empty()) {
        std::printf("runFullFlow error: %s\n", error.c_str());
      }
      const RuntimeEngineStatus& status = engine.status();
      CHECK(status.gameplay_round_ran);
      CHECK_STR(status.gameplay_trace_hash, std::string("d4693f732f73531a"));
      CHECK_EQ(status.gameplay_script_executions, 56);
      CHECK_EQ(status.gameplay_script_commands, 974LL);
      CHECK_EQ(status.gameplay_script_show_overkill_bonus_commands, 1);
      CHECK_EQ(status.gameplay_script_faults, 0);
      CHECK_EQ(status.gameplay_overkill_evaluations, std::uint64_t(6));
      CHECK_EQ(status.gameplay_overkill_true_count, std::uint64_t(1));
      CHECK(!status.gameplay_fam_overkill);
    }
    std::filesystem::remove_all(save_root, ec);
  }

  if (g_failures == 0) {
    std::printf("dg_fix12_agent51_overkill_bridge_tests: PASS\n");
  } else {
    std::printf("dg_fix12_agent51_overkill_bridge_tests: %d failure(s)\n",
                g_failures);
  }
  return g_failures == 0 ? 0 : 1;
}

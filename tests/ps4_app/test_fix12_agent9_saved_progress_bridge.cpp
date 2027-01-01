// fix12 helper agent-9 (P93-12 Host integration + save-load/trace debug)
// regression test: saved-progress -> session bridge for F2/F7.
//
// Confirmed gap on the integrated fix12 tree: the port persisted
// BCS_SaveGame.bHasWonAgainstFam [save+0x1b8] and AchievedEndingIDs
// [save+0x168] through the recovered GVAS codec (GameData.sav) and the host
// ProfileSave mirror, but no host/session code seeded
// MemoryProgressService.fam_won / achieved_endings from a loaded save.
// prepare_normal_continue_from_title() left them untouched and every
// run_full_round_scenario() built a fresh default MemoryProgressService.
//
// Original behavior (derived evidence in analysis/gameplay/ +
// reports/evidence/fix12/agent-53/f2_markfamwon_polarity_audit.json):
//   * MarkFamWon 0x144e0d530 returns TRUE only when save byte +0x1b8 changes
//     0->1 and FALSE when already set; BustBartender SwitchValue @4546 runs
//     CS_EVENT_010_00 on true (first win) and CS_Battle_Win on false (repeat).
//   * ResetProgressForNewGame / StartNewGameWithDifficulty reset 0x144e106f0
//     clears +0x1b8 at 0x144e1075a (New Game + Retry); Continue
//     (PrepareNormalContinueFromTitle) does not reset it.
//   * AchieveEnding 0x144e051a0 dedup-appends EndingID to [this+0x3d8]+0x168
//     which mirrors the saved array; endings persist across New Game/Retry.
//
// This test pins:
//   1. MemoryProgressService::restore_saved_progress semantics (restore /
//      Continue keeps / New Game reset clears fam_won only / dedupe).
//   2. BcsSaveGame GVAS codec roundtrip of both fields + bridge mapping.
//   3. PersistenceService ProfileSave roundtrip + bridge token parsing.
//   4. Session round: fresh default progress at T26 selects CS_EVENT_010_00
//      (trace 598 entries / 84d8b725fc947348 on the integrated agent-47 tree
//      with decoded body-before-completed ordering, HideCoinUI x2 interleaved
//      with HideOverkillBonus and saved-progress bridge; 56 scripts) while
//      progress restored from a loaded GameData.sav with bHasWonAgainstFam=true
//      selects CS_Battle_Win (597 entries: one HideCoinUI occurrence, trace
//      hash differs; CS_EVENT_010_00 not executed) and dedupes AchieveEnding(1).
//   5. RuntimeEngine host paths: fresh save (p20 flow unchanged), pre-seeded
//      profile.sav launched via launchGameplay (Continue-like: CS_Battle_Win)
//      and pre-seeded profile.sav after beginNewGame (reset -> CS_EVENT_010_00
//      and persisted bHasWonAgainstFam=false; AchievedEndingIDs preserved).
#include "ps4_app/runtime_engine.h"

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <memory>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

#include "dg/persistence/paths.hpp"
#include "dg/persistence/service.hpp"
#include "dg/save/bcs_save.hpp"
#include "dg/save/gameplay.hpp"
#include "dg/story/script.hpp"
#include "gameplay/main_game_session.h"
#include "gameplay/saved_progress_bridge.h"
#include "gameplay/search_runtime.h"
#include "gameplay/story_script_runner.h"

#ifndef DG_FIX12_AGENT9_REPO_ROOT
#define DG_FIX12_AGENT9_REPO_ROOT "."
#endif

namespace {

using dg::gameplay::session::MainGameSession;
using dg::gameplay::session::MemoryProgressService;
using dg::gameplay::session::MemoryScriptRunner;
using dg::gameplay::session::SavedProgressBridge;
using dg::gameplay::session::ScenarioResult;
using dg::gameplay::session::ScriptExecution;
using dg::gameplay::session::ScriptRunner;
using dg::gameplay::session::SessionDependencies;
using dg::gameplay::session::SessionPolicies;
using dg::gameplay::session::StateIndex;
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
      std::filesystem::path(DG_FIX12_AGENT9_REPO_ROOT) /
      "analysis/gameplay/story_bundle.json";
  dg::save::Result<dg::story::ScriptLibrary> loaded =
      dg::story::ScriptLibrary::load_from_file(bundle.string());
  if (!loaded.ok()) {
    std::printf("story bundle load failed: %s\n", loaded.error().message.c_str());
    return nullptr;
  }
  return std::make_shared<const dg::story::ScriptLibrary>(loaded.take());
}

int countCalls(const StoryScriptRunner& runner, std::string_view script) {
  int n = 0;
  for (const StoryScriptRunner::Call& call : runner.calls()) {
    if (call.script == script) {
      ++n;
    }
  }
  return n;
}

long long totalCommands(const StoryScriptRunner& runner) {
  long long total = 0;
  for (const ScriptExecution& exec : runner.executions()) {
    total += static_cast<long long>(exec.executed_commands);
  }
  return total;
}

const ScriptExecution* findExecution(const StoryScriptRunner& runner,
                                     std::string_view script) {
  return runner.last_execution(script);
}

long long executionCommands(const ScriptExecution* exec) {
  return exec == nullptr ? 0LL : static_cast<long long>(exec->executed_commands);
}

bool traceHasDetail(const ScenarioResult& round, std::string_view action,
                    std::string_view substring) {
  for (const dg::gameplay::session::SessionTraceEntry& entry : round.trace) {
    if (entry.action == action &&
        entry.detail.find(substring) != std::string::npos) {
      return true;
    }
  }
  return false;
}

bool traceHasDetail(const dg::gameplay::session::SessionContext& ctx,
                    std::string_view action, std::string_view substring) {
  for (const dg::gameplay::session::SessionTraceEntry& entry : ctx.trace) {
    if (entry.action == action &&
        entry.detail.find(substring) != std::string::npos) {
      return true;
    }
  }
  return false;
}

dg::save::BcsSaveGameFile wonSaveFile() {
  dg::save::BcsSaveGameFile file;
  file.game.save_data_version = dg::save::kCurrentBcsSaveDataVersion;
  file.game.game_level = 2;
  file.game.player_level = 2;
  file.game.coins = 1600;
  file.game.total_xp = 42;
  file.game.has_won_against_fam = true;
  // Deliberately includes a duplicate id; the bridge must dedupe in order.
  file.game.achieved_ending_ids = {1, 2, 1};
  return file;
}

bool saveProfileToRoot(const std::filesystem::path& root,
                       const dg::save::ProfileSave& profile,
                       std::string* error) {
  const dg::persistence::PersistencePaths paths =
      dg::persistence::persistence_paths_for_root(root.string());
  dg::persistence::PersistenceService service(paths);
  const dg::save::Result<void> dirs = service.ensure_directories();
  if (!dirs.ok()) {
    *error = "ensure_directories: " + dirs.error().message;
    return false;
  }
  const dg::save::Result<void> saved = service.save_profile(profile);
  if (!saved.ok()) {
    *error = "save_profile: " + saved.error().message;
    return false;
  }
  return true;
}

bool loadProfileFromRoot(const std::filesystem::path& root,
                         dg::save::ProfileSave* out, std::string* error) {
  const dg::persistence::PersistencePaths paths =
      dg::persistence::persistence_paths_for_root(root.string());
  dg::persistence::PersistenceService service(paths);
  const dg::persistence::ProfileLoadResult loaded = service.load_profile();
  if (!loaded.usable()) {
    *error = "profile not usable: " + loaded.detail;
    return false;
  }
  *out = loaded.value;
  return true;
}

RuntimeEngineConfig engineConfig(const std::filesystem::path& repo_root,
                                 const std::filesystem::path& save_root) {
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
  return config;
}

}  // namespace

int main() {
  // Unique per invocation so a ctest run and an audit/helper run cannot
  // clobber each other's save roots (agent-47 fix12a integration).
  const std::string temp_tag =
      std::to_string(std::chrono::steady_clock::now().time_since_epoch().count());
  const std::filesystem::path root =
      std::filesystem::temp_directory_path() /
      ("dg_fix12_agent9_saved_progress_tests_" + temp_tag);

  // -----------------------------------------------------------------------
  // 1. MemoryProgressService::restore_saved_progress semantics
  // -----------------------------------------------------------------------
  {
    MemoryProgressService progress;
    CHECK(!progress.fam_won());
    CHECK(progress.achieved_endings().empty());
    progress.restore_saved_progress(true, {1, 1, 2, 1});
    CHECK(progress.fam_won());
    CHECK(progress.achieved_endings() == (std::vector<int>{1, 2}));

    // Continue keeps the restored values (PrepareNormalContinueFromTitle does
    // not clear save byte +0x1b8 or +0x168).
    progress.prepare_normal_continue_from_title();
    CHECK(progress.fam_won());
    CHECK(progress.achieved_endings() == (std::vector<int>{1, 2}));
    CHECK(!progress.b_start_new_game());

    // AchieveEnding(1) is a no-op append when the restored save already has
    // ending 1; a new ending appends in order.
    progress.achieve_ending(1);
    CHECK(progress.achieved_endings() == (std::vector<int>{1, 2}));
    progress.achieve_ending(3);
    CHECK(progress.achieved_endings() == (std::vector<int>{1, 2, 3}));

    // Retry reset clears fam_won (0x144e106f0 clears +0x1b8 at 0x144e1075a)
    // and keeps the achieved-ending list (+0x168 is not cleared).
    progress.reset_progress_for_new_game();
    CHECK(!progress.fam_won());
    CHECK(progress.achieved_endings() == (std::vector<int>{1, 2, 3}));

    // New Game (StartNewGameWithDifficulty 0x144e13350 -> same reset) clears
    // fam_won and keeps achieved endings.
    progress.restore_saved_progress(true, {1, 2});
    CHECK(progress.fam_won());
    progress.start_new_game_with_difficulty(
        dg::gameplay::scoring::Difficulty::Normal);
    CHECK(!progress.fam_won());
    CHECK(progress.achieved_endings() == (std::vector<int>{1, 2}));

    // Restoring a save with false/empty clears previously held values.
    MemoryProgressService clear_progress;
    clear_progress.mark_fam_won();
    clear_progress.achieve_ending(4);
    clear_progress.restore_saved_progress(false, {});
    CHECK(!clear_progress.fam_won());
    CHECK(clear_progress.achieved_endings().empty());
  }

  // -----------------------------------------------------------------------
  // 2. BCS_SaveGame GVAS roundtrip + bridge mapping
  // -----------------------------------------------------------------------
  {
    const dg::save::BcsSaveGameFile file = wonSaveFile();
    const dg::save::Result<std::string> bytes =
        dg::save::save_bcs_savegame_file(file);
    CHECK(bytes.ok());
    if (!bytes.ok()) {
      std::printf("save_bcs_savegame_file: %s\n", bytes.error().message.c_str());
      return 1;
    }
    const dg::save::Result<dg::save::BcsSaveGameFile> loaded =
        dg::save::load_bcs_savegame_file(bytes.value());
    CHECK(loaded.ok());
    if (!loaded.ok()) {
      std::printf("load_bcs_savegame_file: %s\n",
                  loaded.error().message.c_str());
      return 1;
    }
    CHECK(loaded.value().game.has_won_against_fam);
    CHECK(loaded.value().game.achieved_ending_ids ==
          (std::vector<std::int32_t>{1, 2, 1}));
    const SavedProgressBridge bridge =
        dg::gameplay::session::saved_progress_from_bcs_save(loaded.value().game);
    CHECK(bridge.has_won_against_fam);
    CHECK(bridge.achieved_ending_ids == (std::vector<int>{1, 2}));
    CHECK_EQ(bridge.duplicate_ending_ids, 1);
    MemoryProgressService seeded;
    dg::gameplay::session::restore_saved_progress(seeded, bridge);
    CHECK(seeded.fam_won());
    CHECK(seeded.achieved_endings() == (std::vector<int>{1, 2}));
  }

  // -----------------------------------------------------------------------
  // 3. ProfileSave token parsing + PersistenceService roundtrip
  // -----------------------------------------------------------------------
  {
    int id = 0;
    CHECK(dg::gameplay::session::parse_saved_ending_token("1", &id) && id == 1);
    CHECK(dg::gameplay::session::parse_saved_ending_token("-5", &id) && id == -5);
    CHECK(!dg::gameplay::session::parse_saved_ending_token("", &id));
    CHECK(!dg::gameplay::session::parse_saved_ending_token(" 1", &id));
    CHECK(!dg::gameplay::session::parse_saved_ending_token("1x", &id));
    CHECK(!dg::gameplay::session::parse_saved_ending_token("+1", &id));
    CHECK(!dg::gameplay::session::parse_saved_ending_token(
        "99999999999999999999", &id));
    CHECK(!dg::gameplay::session::parse_saved_ending_token("-", &id));

    dg::save::ProfileSave in_memory = dg::save::default_profile_save();
    in_memory.has_won_against_fam = true;
    in_memory.achieved_ending_ids = {"1", "bad", "2", "1"};
    const SavedProgressBridge parsed =
        dg::gameplay::session::saved_progress_from_profile_save(in_memory);
    CHECK(parsed.has_won_against_fam);
    CHECK(parsed.achieved_ending_ids == (std::vector<int>{1, 2}));
    CHECK_EQ(parsed.skipped_ending_tokens, 1);
    CHECK_EQ(parsed.duplicate_ending_ids, 1);

    std::error_code ec;
    std::filesystem::remove_all(root, ec);
    std::filesystem::create_directories(root, ec);
    CHECK(!ec);

    dg::save::ProfileSave profile = dg::save::default_profile_save();
    profile.has_won_against_fam = true;
    profile.achieved_ending_ids = {"1", "2"};
    profile.game_level = 2;
    profile.coins = 1600;
    std::string error;
    CHECK(saveProfileToRoot(root / "persist", profile, &error));
    if (!error.empty()) {
      std::printf("persist save error: %s\n", error.c_str());
    }
    dg::save::ProfileSave loaded = dg::save::default_profile_save();
    CHECK(loadProfileFromRoot(root / "persist", &loaded, &error));
    CHECK(loaded.has_won_against_fam);
    CHECK(loaded.achieved_ending_ids == (std::vector<std::string>{"1", "2"}));
    CHECK_EQ(loaded.game_level, 2);
    const SavedProgressBridge loaded_bridge =
        dg::gameplay::session::saved_progress_from_profile_save(loaded);
    CHECK(loaded_bridge.has_won_against_fam);
    CHECK(loaded_bridge.achieved_ending_ids == (std::vector<int>{1, 2}));
    CHECK_EQ(loaded_bridge.skipped_ending_tokens, 0);

    // fix12a helper agent-14: SearchRuntime import/export/dedupe must use the
    // same int32 ending contract as the bridge and the original
    // ArrayProperty int32 (+0x168, AchieveEnding 0x144e051a0 appends the raw
    // int32): negative and >kMaxGameplayCounter ids must survive reload and
    // dedupe instead of being dropped by the unsigned token parser.
    {
      dg::gameplay::search_runtime::SearchRuntime int32_runtime;
      dg::save::ProfileSave int32_profile = dg::save::default_profile_save();
      int32_profile.achieved_ending_ids = {"1", "-5", "2000000000", "1",
                                           "2147483647", "2147483648", "x"};
      const dg::gameplay::search_runtime::ImportReport report =
          int32_runtime.import_profile(int32_profile);
      CHECK_EQ(report.invalid_ending_tokens, 2);  // >int32 + non-numeric
      dg::save::ProfileSave exported = int32_runtime.export_profile();
      CHECK(exported.achieved_ending_ids ==
            (std::vector<std::string>{"-5", "1", "2000000000",
                                      "2147483647"}));
      int32_runtime.apply_round_progress_to_saved_profile(false, {-5, 7});
      exported = int32_runtime.export_profile();
      CHECK(exported.achieved_ending_ids ==
            (std::vector<std::string>{"-5", "1", "7", "2000000000",
                                      "2147483647"}));
      dg::gameplay::search_runtime::SearchRuntime reloaded;
      const dg::gameplay::search_runtime::ImportReport reload_report =
          reloaded.import_profile(exported);
      CHECK_EQ(reload_report.invalid_ending_tokens, 0);
      CHECK(reloaded.state().endings_achieved ==
            (std::vector<int>{-5, 1, 7, 2000000000, 2147483647}));
      const SavedProgressBridge int32_bridge =
          dg::gameplay::session::saved_progress_from_profile_save(exported);
      CHECK(int32_bridge.achieved_ending_ids ==
            (std::vector<int>{-5, 1, 7, 2000000000, 2147483647}));
    }

    // ---------------------------------------------------------------------
    // 4. Session round: T26 script selection from saved vs fresh progress
    // ---------------------------------------------------------------------
    const auto library = loadBundle();
    CHECK(library != nullptr);
    if (library == nullptr) {
      return 1;
    }
    auto fresh_runner = std::make_shared<StoryScriptRunner>(library);
    const ScenarioResult fresh =
        dg::gameplay::session::run_full_round_scenario(20261229, fresh_runner);
    CHECK_EQ(fresh.trace.size(), static_cast<std::size_t>(598));
    CHECK_STR(fresh.trace_hash, std::string("84d8b725fc947348"));
    CHECK_EQ(fresh_runner->executions().size(), static_cast<std::size_t>(56));
    CHECK_EQ(countCalls(*fresh_runner, "CS_EVENT_010_00"), 1);
    CHECK_EQ(countCalls(*fresh_runner, "CS_Battle_Win"), 0);
    CHECK(traceHasDetail(fresh, "script_select",
                         "MarkFamWon=true -> CS_EVENT_010_00 (SwitchValue @4546)"));
    const ScriptExecution* fresh_event =
        findExecution(*fresh_runner, "CS_EVENT_010_00");
    CHECK(fresh_event != nullptr);
    CHECK(fresh_event != nullptr && fresh_event->found &&
          fresh_event->finished && !fresh_event->faulted);
    const long long fresh_event_commands = executionCommands(fresh_event);
    const long long fresh_total_commands = totalCommands(*fresh_runner);
    CHECK_EQ(fresh_total_commands, 974LL);
    CHECK_EQ(fresh_total_commands,
             915LL + fresh_event_commands); // 57 base + 2 W1 overkill = 59

    // Seed from the GVAS-roundtripped won save (bHasWonAgainstFam=true).
    const dg::save::Result<std::string> won_bytes =
        dg::save::save_bcs_savegame_file(wonSaveFile());
    CHECK(won_bytes.ok());
    const dg::save::Result<dg::save::BcsSaveGameFile> won_loaded =
        dg::save::load_bcs_savegame_file(won_bytes.value());
    CHECK(won_loaded.ok());
    auto seeded_progress = std::make_shared<MemoryProgressService>();
    dg::gameplay::session::restore_saved_progress(
        *seeded_progress,
        dg::gameplay::session::saved_progress_from_bcs_save(
            won_loaded.value().game));
    CHECK(seeded_progress->fam_won());
    CHECK(seeded_progress->achieved_endings() == (std::vector<int>{1, 2}));

    auto seeded_runner = std::make_shared<StoryScriptRunner>(library);
    const ScenarioResult seeded = dg::gameplay::session::run_full_round_scenario(
        20261229, seeded_runner, SessionPolicies{}, seeded_progress);
    // CS_Battle_Win executes one HideCoinUI (exec 53) whereas CS_EVENT_010_00
    // executes two (exec 20/41), so the seeded repeat-win trace has 597 rows.
    CHECK_EQ(seeded.trace.size(), static_cast<std::size_t>(597));
    CHECK(seeded.trace_hash != fresh.trace_hash);
    CHECK_EQ(seeded_runner->executions().size(), static_cast<std::size_t>(56));
    CHECK_EQ(countCalls(*seeded_runner, "CS_EVENT_010_00"), 0);
    CHECK_EQ(countCalls(*seeded_runner, "CS_Battle_Win"), 1);
    CHECK(traceHasDetail(seeded, "script_select",
                         "MarkFamWon=false -> CS_Battle_Win (SwitchValue @4546)"));
    CHECK(!traceHasDetail(seeded, "script_select", "CS_EVENT_010_00"));
    CHECK(findExecution(*seeded_runner, "CS_EVENT_010_00") == nullptr);
    const ScriptExecution* win =
        findExecution(*seeded_runner, "CS_Battle_Win");
    CHECK(win != nullptr);
    CHECK(win != nullptr && win->found && win->finished && !win->faulted);
    const long long win_commands = executionCommands(win);
    const long long seeded_total_commands = totalCommands(*seeded_runner);
    CHECK_EQ(seeded_total_commands,
             fresh_total_commands - fresh_event_commands + win_commands);
    CHECK(seeded_total_commands > fresh_total_commands);
    // The seeded session's restored ending 1/2 are not duplicated and a new
    // ending appends after them.
    seeded_progress->achieve_ending(1);
    seeded_progress->achieve_ending(2);
    CHECK(seeded_progress->achieved_endings() == (std::vector<int>{1, 2}));
    seeded_progress->achieve_ending(3);
    CHECK(seeded_progress->achieved_endings() == (std::vector<int>{1, 2, 3}));

    // Ending_01/Ending_02 via the real session state: restored ending 1 is
    // not re-appended (AchieveEnding dedupe), new ending 2 appends.
    {
      auto ending_progress = std::make_shared<MemoryProgressService>();
      ending_progress->restore_saved_progress(true, {1});
      SessionDependencies deps;
      deps.progress = ending_progress;
      deps.scripts = std::make_shared<MemoryScriptRunner>(true);
      dg::core::StateMachine machine;
      MainGameSession session(std::move(deps));
      session.enter_state(machine, StateIndex::Ending_02);
      machine.step(1.0 / 60.0);
      CHECK(ending_progress->achieved_endings() == (std::vector<int>{1, 2}));
      CHECK(traceHasDetail(*session.context(), "achieve_ending", "ending_id=2"));
      session.enter_state(machine, StateIndex::Ending_01);
      machine.step(1.0 / 60.0);
      CHECK(ending_progress->achieved_endings() == (std::vector<int>{1, 2}));
      CHECK(traceHasDetail(*session.context(), "achieve_ending", "ending_id=1"));
    }

    // ---------------------------------------------------------------------
    // 5. RuntimeEngine host integration (fresh p20 flow, Continue-like
    //    launch from pre-seeded profile.sav, New Game reset)
    // ---------------------------------------------------------------------
    const std::filesystem::path repo_root = DG_FIX12_AGENT9_REPO_ROOT;
    const std::filesystem::path full_fresh = root / "engine_fresh";
    {
      RuntimeEngine engine(engineConfig(repo_root, full_fresh));
      std::string error;
      CHECK(engine.initialize(&error));
      CHECK(engine.start(&error));
      CHECK(engine.runFullFlow(&error));
      if (!error.empty()) {
        std::printf("runFullFlow error: %s\n", error.c_str());
      }
      const RuntimeEngineStatus& status = engine.status();
      CHECK(status.gameplay_round_ran);
      CHECK(status.gameplay_progress_seeded_from_save);
      CHECK(!status.gameplay_saved_has_won_against_fam);
      CHECK_EQ(status.gameplay_saved_achieved_ending_count, 0);
      CHECK_STR(status.gameplay_trace_hash,
                std::string("84d8b725fc947348"));
      CHECK_EQ(status.gameplay_script_executions, 56);
      CHECK_EQ(status.gameplay_script_commands, 974LL);
      engine.shutdown();
    }

    const std::filesystem::path full_won_continue = root / "engine_won_continue";
    {
      dg::save::ProfileSave profile = dg::save::default_profile_save();
      profile.has_won_against_fam = true;
      profile.achieved_ending_ids = {"1", "2"};
      profile.game_level = 2;
      profile.coins = 1600;
      std::string error;
      CHECK(saveProfileToRoot(full_won_continue, profile, &error));
      RuntimeEngine engine(engineConfig(repo_root, full_won_continue));
      CHECK(engine.initialize(&error));
      CHECK(engine.start(&error));
      // Continue-like launch: load profile.sav at startup, do not start a New
      // Game, enter gameplay directly.
      CHECK(engine.launchGameplay(&error));
      if (!error.empty()) {
        std::printf("won continue launchGameplay error: %s\n", error.c_str());
      }
      const RuntimeEngineStatus& status = engine.status();
      CHECK(status.gameplay_round_ran);
      CHECK(status.gameplay_progress_seeded_from_save);
      CHECK(status.gameplay_saved_has_won_against_fam);
      CHECK_EQ(status.gameplay_saved_achieved_ending_count, 2);
      CHECK_STR(status.gameplay_trace_hash, seeded.trace_hash);
      CHECK_EQ(status.gameplay_script_executions, 56);
      CHECK_EQ(status.gameplay_script_commands, seeded_total_commands);
      CHECK_EQ(status.gameplay_script_faults, 0);
      CHECK(status.gameplay_script_show_overkill_bonus_commands >= 1);
      // fix12 helper agent-17 round 3 write-back: the full_round scenario ends
      // with Turn 6 BustPlayer LP==0 -> WB_GameOver Retry, and Retry's
      // ResetProgressForNewGame 0x144e106f0 clears BCS_SaveGame +0x1b8 at
      // 0x144e1075a. The seeded gameplay_saved_* fields above keep the
      // pre-round value; the post-round session fam_won=false is written back
      // to profile.sav.
      CHECK(status.gameplay_progress_written_back);
      CHECK(!status.gameplay_persisted_has_won_against_fam);
      CHECK_EQ(status.gameplay_persisted_achieved_ending_count, 2);
      engine.shutdown();

      dg::save::ProfileSave persisted = dg::save::default_profile_save();
      CHECK(loadProfileFromRoot(full_won_continue, &persisted, &error));
      CHECK(!persisted.has_won_against_fam);
      CHECK(persisted.achieved_ending_ids ==
            (std::vector<std::string>{"1", "2"}));

      // The reloaded post-Retry save has bHasWonAgainstFam=false, so the next
      // launch seeds fam_won=false and runs the first-win CS_EVENT_010_00
      // path (same as original ResetProgressForNewGame clearing +0x1b8).
      RuntimeEngine after_retry(engineConfig(repo_root, full_won_continue));
      CHECK(after_retry.initialize(&error));
      CHECK(after_retry.start(&error));
      CHECK(after_retry.launchGameplay(&error));
      const RuntimeEngineStatus& rstatus = after_retry.status();
      CHECK(rstatus.gameplay_round_ran);
      CHECK(rstatus.gameplay_progress_seeded_from_save);
      CHECK(!rstatus.gameplay_saved_has_won_against_fam);
      CHECK_STR(rstatus.gameplay_trace_hash,
                std::string("84d8b725fc947348"));
      after_retry.shutdown();
    }

    const std::filesystem::path full_won_newgame = root / "engine_won_newgame";
    {
      dg::save::ProfileSave profile = dg::save::default_profile_save();
      profile.has_won_against_fam = true;
      profile.achieved_ending_ids = {"1", "2"};
      profile.game_level = 2;
      profile.coins = 1600;
      std::string error;
      CHECK(saveProfileToRoot(full_won_newgame, profile, &error));
      RuntimeEngine engine(engineConfig(repo_root, full_won_newgame));
      CHECK(engine.initialize(&error));
      CHECK(engine.start(&error));
      CHECK(engine.beginNewGame(&error));
      // New Game reset persisted bHasWonAgainstFam=false before the round.
      {
        dg::save::ProfileSave after_new_game = dg::save::default_profile_save();
        CHECK(loadProfileFromRoot(full_won_newgame, &after_new_game, &error));
        CHECK(!after_new_game.has_won_against_fam);
        CHECK(after_new_game.achieved_ending_ids ==
              (std::vector<std::string>{"1", "2"}));
      }
      CHECK(engine.launchGameplay(&error));
      if (!error.empty()) {
        std::printf("won newgame launchGameplay error: %s\n", error.c_str());
      }
      const RuntimeEngineStatus& status = engine.status();
      CHECK(status.gameplay_round_ran);
      CHECK(status.gameplay_progress_seeded_from_save);
      CHECK(!status.gameplay_saved_has_won_against_fam);
      CHECK_EQ(status.gameplay_saved_achieved_ending_count, 2);
      CHECK_STR(status.gameplay_trace_hash,
                std::string("84d8b725fc947348"));
      CHECK_EQ(status.gameplay_script_executions, 56);
      CHECK_EQ(status.gameplay_script_commands, 974LL);
      engine.shutdown();

      // fix12 helper agent-17 round 3 write-back: after the New Game round
      // (which also ends with Turn 6 Retry -> ResetProgressForNewGame clearing
      // +0x1b8) the persisted profile ends with bHasWonAgainstFam=false while
      // AchievedEndingIDs {"1","2"} persist across the reset (dedup, no
      // duplicates appended).
      CHECK(status.gameplay_progress_written_back);
      CHECK(!status.gameplay_persisted_has_won_against_fam);
      CHECK_EQ(status.gameplay_persisted_achieved_ending_count, 2);
      dg::save::ProfileSave persisted = dg::save::default_profile_save();
      CHECK(loadProfileFromRoot(full_won_newgame, &persisted, &error));
      CHECK(!persisted.has_won_against_fam);
      CHECK(persisted.achieved_ending_ids ==
            (std::vector<std::string>{"1", "2"}));
      CHECK_EQ(persisted.game_level, 2);
    }

    // ---------------------------------------------------------------------
    // 6. Write-back regression (fix12 helper agent-17 round 3): the finished
    //    round's final MemoryProgressService state (fam_won after the Retry
    //    reset / AchieveEnding list) is applied to the save mirror and
    //    persisted to profile.sav; direct SearchRuntime semantics pin both
    //    directions (MarkFamWon sets true, ResetProgressForNewGame clears).
    // ---------------------------------------------------------------------
    const std::filesystem::path wb_root = root / "engine_writeback";
    {
      RuntimeEngine engine(engineConfig(repo_root, wb_root));
      std::string error;
      CHECK(engine.initialize(&error));
      CHECK(engine.start(&error));
      CHECK(engine.runFullFlow(&error));
      if (!error.empty()) {
        std::printf("writeback runFullFlow error: %s\n", error.c_str());
      }
      const RuntimeEngineStatus& status = engine.status();
      CHECK(status.gameplay_round_ran);
      CHECK(!status.gameplay_saved_has_won_against_fam);
      CHECK(status.gameplay_progress_written_back);
      // full_round ends with WB_GameOver Retry -> ResetProgressForNewGame
      // clears +0x1b8, so the persisted post-round byte is false.
      CHECK(!status.gameplay_persisted_has_won_against_fam);
      CHECK_STR(status.gameplay_trace_hash,
                std::string("84d8b725fc947348"));
      engine.shutdown();

      dg::save::ProfileSave persisted = dg::save::default_profile_save();
      CHECK(loadProfileFromRoot(wb_root, &persisted, &error));
      CHECK(!persisted.has_won_against_fam);

      // Same save root again: fresh first-win path (deterministic).
      RuntimeEngine cont(engineConfig(repo_root, wb_root));
      CHECK(cont.initialize(&error));
      CHECK(cont.start(&error));
      CHECK(cont.launchGameplay(&error));
      if (!error.empty()) {
        std::printf("writeback continue launchGameplay error: %s\n",
                    error.c_str());
      }
      const RuntimeEngineStatus& cstatus = cont.status();
      CHECK(cstatus.gameplay_round_ran);
      CHECK(cstatus.gameplay_progress_seeded_from_save);
      CHECK(!cstatus.gameplay_saved_has_won_against_fam);
      CHECK(cstatus.gameplay_progress_written_back);
      CHECK_STR(cstatus.gameplay_trace_hash,
                std::string("84d8b725fc947348"));
      CHECK_EQ(cstatus.gameplay_script_executions, 56);
      CHECK_EQ(cstatus.gameplay_script_commands, 974LL);
      cont.shutdown();

      // Direct save-mirror semantics (MarkFamWon writes +0x1b8=1; Retry/New
      // Game ResetProgressForNewGame clears it; AchieveEnding dedup-appends
      // +0x168 against existing decimal id tokens).
      dg::gameplay::search_runtime::SearchRuntime runtime;
      dg::save::ProfileSave seed = dg::save::default_profile_save();
      seed.has_won_against_fam = false;
      seed.achieved_ending_ids = {"1"};
      runtime.import_profile(seed);
      runtime.apply_round_progress_to_saved_profile(true, {1, 2});
      dg::save::ProfileSave out = runtime.export_profile();
      CHECK(out.has_won_against_fam);
      CHECK(out.achieved_ending_ids ==
            (std::vector<std::string>{"1", "2"}));
      runtime.apply_round_progress_to_saved_profile(false, {2});
      out = runtime.export_profile();
      CHECK(!out.has_won_against_fam);
      CHECK(out.achieved_ending_ids ==
            (std::vector<std::string>{"1", "2"}));
    }

    // ---------------------------------------------------------------------
    // 7. Persist-failure truthfulness (fix12a helper agent-14): when
    //    profile.sav cannot be written, launch_gameplay must not report
    //    gameplay_progress_written_back=true and must surface the save error
    //    (a52 audit previously only checked that persist() was called, with
    //    its result cast to void).
    // ---------------------------------------------------------------------
    const std::filesystem::path fail_root = root / "engine_persist_fail";
    {
      std::error_code ec;
      std::filesystem::create_directories(fail_root / "save" / "profile.sav",
                                          ec);
      CHECK(!ec);
      RuntimeEngine engine(engineConfig(repo_root, fail_root));
      std::string error;
      CHECK(engine.initialize(&error));
      if (!error.empty()) {
        std::printf("persist_fail initialize error: %s\n", error.c_str());
      }
      CHECK(engine.start(&error));
      const bool launched = engine.launchGameplay(&error);
      const RuntimeEngineStatus& status = engine.status();
      CHECK(!launched);
      CHECK(status.gameplay_round_ran);
      CHECK(!status.gameplay_progress_written_back);
      CHECK(!status.gameplay_persisted_has_won_against_fam);
      CHECK_EQ(status.gameplay_persisted_achieved_ending_count, 0);
      CHECK(!status.last_error.empty());
      CHECK(error.find("profile persist failed") != std::string::npos);
      CHECK_STR(status.gameplay_trace_hash, std::string("84d8b725fc947348"));
      engine.shutdown();
    }
  }

  std::error_code cleanup_ec;
  std::filesystem::remove_all(root, cleanup_ec);

  if (g_failures != 0) {
    std::printf("dg_fix12_agent9_saved_progress_bridge_tests: %d failure(s)\n",
                g_failures);
    return 1;
  }
  std::printf("dg_fix12_agent9_saved_progress_bridge_tests: all passed\n");
  return 0;
}

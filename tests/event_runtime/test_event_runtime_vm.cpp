// r14 ScriptVm integration tests: real 126-script condition coverage, full
// library run with providers + router services, determinism and real-script
// condition branching.
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <string_view>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/event_runtime/event_router.hpp"
#include "dg/event_runtime/runtime_adapter.hpp"
#include "dg/save/json.hpp"
#include "dg/save/gameplay.hpp"
#include "dg/story/bundle.hpp"
#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"
#include "gameplay/search_collection.h"
#include "test_framework.h"

#ifndef DG_EVENT_RUNTIME_SOURCE_DIR
#define DG_EVENT_RUNTIME_SOURCE_DIR "."
#endif

namespace {

namespace er = dg::event_runtime;
namespace save = dg::save;
namespace story = dg::story;
namespace gsearch = dg::gameplay::search;
using save::Json;

std::string source_path(const char* relative) {
  return std::string(DG_EVENT_RUNTIME_SOURCE_DIR) + "/" + relative;
}

uint64_t fnv1a_update(uint64_t hash, std::string_view data) {
  for (unsigned char byte : data) {
    hash ^= static_cast<uint64_t>(byte);
    hash *= 1099511628211ULL;
  }
  return hash;
}

// Mirrors story::run_script_smoke's per-script trace hash (bundle.cpp) so the
// adapter's event stream can be compared with the r02 smoke oracle.
uint64_t hash_script_events(const story::Script& script,
                            const story::ScriptVm& vm) {
  uint64_t hash = 1469598103934665603ULL;
  hash = fnv1a_update(hash, script.asset_path);
  hash = fnv1a_update(hash, story::status_name(vm.status()));
  for (const story::OutputEvent& event : vm.events()) {
    hash = fnv1a_update(hash, event.kind);
    hash = fnv1a_update(hash, event.command_class);
    hash = fnv1a_update(hash, event.command_name);
    hash = fnv1a_update(hash, std::to_string(event.export_index));
    hash = fnv1a_update(hash, save::dump_json(event.payload, false));
  }
  return hash;
}

bool eval(const er::RuntimeState& state, const char* name,
          const Json& properties = Json::object()) {
  const std::optional<bool> result =
      er::evaluate_runtime_condition(state, name, properties);
  return result.has_value() && *result;
}

struct FullRunResult {
  er::ScriptRunReport report;
  er::RouterStats stats;
  er::ConditionEvaluator::Stats condition_stats;
  er::RuntimeState state;
  std::vector<std::string> non_finished;
  int diagnostics = 0;
  uint64_t trace_hash = 0;
  int dialogue_records = 0;
  int presentation_records = 0;
  std::string profile_json;
  std::string challenge_json;
};

// Drives the real library with the full adapter stack (runtime state
// condition provider + recording dialogue/presentation mocks + concrete
// RuntimeAudio/Gameplay/Save services). `per_script` runs script by script so
// a deterministic trace hash and diagnostic total can be collected.
FullRunResult run_full_library(const story::ScriptLibrary& library,
                               bool per_script,
                               const er::ScriptRunPolicy& policy = {}) {
  const gsearch::Catalog& catalog = gsearch::default_catalog();
  FullRunResult out;
  out.state = er::make_runtime_state(&catalog);

  er::ConditionEvaluator evaluator;
  evaluator.set_state(out.state);

  er::EventRouter router;
  er::RecordingDialogueService dialogue;
  er::RecordingPresentationService presentation;
  router.set_dialogue_service(&dialogue);
  router.set_presentation_service(&presentation);
  router.bind_runtime_services(out.state, &catalog);

  story::ScriptVm vm(library);
  er::RuntimeAdapter adapter(vm, out.state, evaluator, router);

  if (per_script) {
    for (const story::Script& script : library.scripts()) {
      const er::ScriptRunReport one =
          adapter.run_script(script.asset_path, policy);
      out.report.scripts += one.scripts;
      out.report.finished += one.finished;
      out.report.steps += one.steps;
      out.report.advances += one.advances;
      out.report.choices += one.choices;
      out.report.timer_steps += one.timer_steps;
      out.report.externals += one.externals;
      out.report.events_emitted += one.events_emitted;
      out.report.events_routed += one.events_routed;
      out.report.commands_executed += one.commands_executed;
      out.report.faulted = out.report.faulted || one.faulted;
      if (one.finished == 0) {
        out.non_finished.push_back(script.asset_path);
      }
      out.diagnostics += static_cast<int>(vm.diagnostics().size());
      out.trace_hash ^= hash_script_events(script, vm);
    }
  } else {
    out.report = adapter.run_library(library, policy, &out.non_finished);
  }

  out.stats = router.stats();
  out.condition_stats = evaluator.stats();
  out.dialogue_records = static_cast<int>(dialogue.events.size());
  out.presentation_records = static_cast<int>(presentation.events.size());
  out.profile_json =
      save::dump_json(save::profile_to_json(er::export_profile_save(out.state)));
  out.challenge_json =
      save::dump_json(save::challenge_to_json(er::export_challenge_save(out.state)));
  return out;
}

int sum_category(const er::RouterStats& stats,
                 std::initializer_list<const char*> categories) {
  int total = 0;
  for (const char* category : categories) {
    const auto it = stats.by_category.find(category);
    if (it != stats.by_category.end()) {
      total += it->second;
    }
  }
  return total;
}

}  // namespace

TEST_CASE("event_vm.real_library_condition_coverage") {
  const save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_file(
          source_path("analysis/gameplay/story_bundle.json"));
  REQUIRE(loaded.ok());
  const story::ScriptLibrary& library = loaded.value();
  REQUIRE(library.size() == 126);

  int chobi_exports = 0;
  int core_exports = 0;
  int other_condition_exports = 0;
  int total_exports = 0;
  std::set<std::string> chobi_classes;
  std::set<std::string> core_classes;
  for (const story::Script& script : library.scripts()) {
    for (const story::Export& export_value : script.exports) {
      ++total_exports;
      const std::string& class_name = export_value.class_name;
      if (class_name.rfind("BCS_ChobiCondition_", 0) == 0) {
        ++chobi_exports;
        chobi_classes.insert(class_name);
      } else if (class_name.rfind("CBS_Condition_", 0) == 0) {
        ++core_exports;
        core_classes.insert(class_name);
      } else if (class_name.find("Condition") != std::string::npos) {
        ++other_condition_exports;
      }
    }
  }
  CHECK_EQ(chobi_exports, 237);
  CHECK_EQ(core_exports, 130);
  CHECK_EQ(chobi_exports + core_exports, 367);
  CHECK_EQ(other_condition_exports, 0);
  CHECK_EQ(chobi_classes.size(), std::size_t(38));
  CHECK_EQ(core_classes.size(), std::size_t(3));

  er::RuntimeState state = er::make_runtime_state(&gsearch::default_catalog());
  er::ConditionEvaluator evaluator;
  evaluator.set_state(state);
  story::ConditionContext context;
  context.evaluator = evaluator.callback();
  // Seed the core CBS_Condition_ArgBool/ArgInt keys referenced by the library
  // so standalone evaluation of all 130 core predicates is error-free (the VM
  // itself resets/populates these per call in the full-run tests).
  for (const story::Script& script : library.scripts()) {
    for (const story::Export& export_value : script.exports) {
      if (export_value.class_name == "CBS_Condition_ArgBool") {
        context.set_bool(story::property_string(export_value, "Key"), false);
      } else if (export_value.class_name == "CBS_Condition_ArgInt") {
        context.set_int(story::property_string(export_value, "Key"), 0);
      }
    }
  }

  int evaluated = 0;
  int chobi_true = 0;
  int chobi_false = 0;
  int core_true = 0;
  int core_false = 0;
  int demo_build_exports = 0;
  for (const story::Script& script : library.scripts()) {
    for (const story::Export& export_value : script.exports) {
      const std::string& class_name = export_value.class_name;
      const bool is_chobi =
          class_name.rfind("BCS_ChobiCondition_", 0) == 0;
      const bool is_core = class_name.rfind("CBS_Condition_", 0) == 0;
      if (!is_chobi && !is_core) {
        continue;
      }
      std::string error;
      const bool result =
          story::evaluate_condition(export_value, context, &error);
      if (!error.empty()) {
        std::fprintf(stderr, "condition error %s: %s\n", class_name.c_str(),
                     error.c_str());
      }
      CHECK(error.empty());
      ++evaluated;
      if (class_name == "BCS_ChobiCondition_DemoBuild") {
        ++demo_build_exports;
        // Native 0x144d80f80 is a 6-byte jump to the always-false leaf
        // 0x144480680; the cond_wrap 0x144486ff0 XOR of bNegate at cond+0x28
        // is still applied on top of that raw false, but the host state
        // evaluator is never consulted.
        CHECK_EQ(result, story::property_bool(export_value, "bNegate", false));
      }
      if (is_chobi) {
        if (result) {
          ++chobi_true;
        } else {
          ++chobi_false;
        }
      } else {
        if (result) {
          ++core_true;
        } else {
          ++core_false;
        }
      }
    }
  }
  CHECK_EQ(evaluated, 367);
  CHECK_EQ(chobi_true + chobi_false, 237);
  CHECK_EQ(core_true + core_false, 130);
  CHECK_EQ(demo_build_exports, 13);
  // ConditionEvaluator stats count only the BCS_ChobiCondition_* queries that
  // ScriptVm delegates to host state; DemoBuild (13 exports) is natively false.
  const int delegated_chobi = 237 - demo_build_exports;
  CHECK_EQ(evaluator.stats().handled, delegated_chobi);
  CHECK_EQ(evaluator.stats().unhandled, 0);
  CHECK_EQ(evaluator.stats().handled_by_class.size(), std::size_t(37));
  int handled_sum = 0;
  for (const auto& entry : evaluator.stats().handled_by_class) {
    CHECK(entry.first != "BCS_ChobiCondition_DemoBuild");
    CHECK(er::runtime_condition_classes().end() !=
          std::find(er::runtime_condition_classes().begin(),
                    er::runtime_condition_classes().end(), entry.first));
    CHECK(entry.second > 0);
    handled_sum += entry.second;
  }
  CHECK_EQ(handled_sum, delegated_chobi);
  for (const std::string& class_name : er::runtime_condition_classes()) {
    if (class_name == "BCS_ChobiCondition_DemoBuild") {
      CHECK(evaluator.stats().handled_by_class.count(class_name) == 0);
      continue;
    }
    CHECK(evaluator.stats().handled_by_class.count(class_name) == 1);
  }
  std::cout << "[ r14-conditions ] exports=" << total_exports
            << " conditions=" << evaluated << " chobi=" << chobi_exports
            << " (" << chobi_true << " true / " << chobi_false << " false)"
            << " core=" << core_exports << " (" << core_true << " true / "
            << core_false << " false) chobi_classes=" << chobi_classes.size()
            << '\n';
}

TEST_CASE("event_vm.real_library_full_run") {
  const save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_file(
          source_path("analysis/gameplay/story_bundle.json"));
  REQUIRE(loaded.ok());
  const story::ScriptLibrary& library = loaded.value();
  REQUIRE(library.size() == 126);

  // Reference r02 smoke oracle on the same library (default context).
  const story::SmokeReport smoke = story::run_library_smoke(library, false);
  CHECK_EQ(smoke.scripts, std::size_t(126));
  CHECK_EQ(smoke.finished, 126);
  CHECK_EQ(smoke.faulted, 0);
  CHECK_EQ(smoke.events, std::size_t(3200));
  CHECK_EQ(smoke.commands, std::size_t(4784));
  CHECK_EQ(smoke.diagnostics, std::size_t(30));
  CHECK_EQ(story::trace_hash_hex(smoke.trace_hash),
           std::string("deec35e17870388f"));

  const FullRunResult run = run_full_library(library, false);
  const er::RouterStats& stats = run.stats;

  CHECK_EQ(run.report.scripts, 126);
  CHECK_EQ(run.report.finished, 126);
  CHECK(!run.report.faulted);
  CHECK(run.non_finished.empty());
  CHECK(run.report.final_status == story::VmStatus::Finished);
  CHECK(run.report.last_error.empty());
  CHECK(run.report.advances > 0);
  CHECK(run.report.choices > 0);
  CHECK(run.report.externals > 0);
  CHECK_EQ(run.report.events_routed, stats.total_events);
  CHECK_EQ(run.report.events_emitted, stats.total_events);

  // Classification arithmetic.
  CHECK_EQ(stats.unclassified_events, 0);
  CHECK_EQ(stats.lifecycle_events + stats.control_events +
               stats.typed_command_events + stats.generic_command_events,
           stats.total_events);
  CHECK_EQ(stats.routed_events, stats.typed_command_events);
  CHECK_EQ(stats.unrouted_events, stats.generic_command_events);
  CHECK_EQ(stats.routed_events + stats.unrouted_events + stats.lifecycle_events +
               stats.control_events,
           stats.total_events);
  // The 4 former generic BP command classes are recovered p09 Blueprint
  // handlers that emit typed bp_* events, so there are no generic/unrouted
  // commands left in the decoded library.
  CHECK(stats.unrouted_by_category.empty());
  CHECK_EQ(stats.generic_command_events, 0);
  CHECK(stats.generic_classes.empty());
  CHECK_EQ(stats.unrouted_events, 0);

  // Per-category by_kind totals equal total events.
  int by_kind_total = 0;
  for (const auto& entry : stats.by_kind) {
    by_kind_total += entry.second;
  }
  CHECK_EQ(by_kind_total, stats.total_events);
  int by_category_total = 0;
  for (const auto& entry : stats.by_category) {
    by_category_total += entry.second;
  }
  CHECK_EQ(by_category_total, stats.total_events);

  // Recording mocks received exactly the routed category totals.
  CHECK_EQ(run.dialogue_records,
           sum_category(stats, {"dialogue", "wait"}));
  CHECK_EQ(run.presentation_records,
           sum_category(stats, {"animation", "actor", "camera", "board",
                                "comic", "effect", "fade", "input", "movie",
                                "system", "ui"}));
  CHECK(run.dialogue_records > 0);
  CHECK(run.presentation_records > 0);
  CHECK(stats.by_category.at("audio") > 0);
  CHECK(stats.by_category.at("gameplay") > 0);
  CHECK(stats.by_category.at("save") > 0);

  // Condition provider chain during the real run.
  CHECK_EQ(run.condition_stats.unhandled, 0);
  CHECK(run.condition_stats.handled > 0);
  int handled_sum = 0;
  for (const auto& entry : run.condition_stats.handled_by_class) {
    CHECK(er::runtime_condition_classes().end() !=
          std::find(er::runtime_condition_classes().begin(),
                    er::runtime_condition_classes().end(), entry.first));
    handled_sum += entry.second;
  }
  CHECK_EQ(handled_sum, run.condition_stats.handled);
  CHECK(run.condition_stats.handled_by_class.size() <=
        er::runtime_condition_classes().size());

  // Real services applied runtime state mutations during the run (values
  // observed on the deterministic auto-resolution path; see the r14 report).
  CHECK(run.state.search.bar_drink_used);
  CHECK_EQ(run.state.search.bar_drink_count, 1);
  CHECK_EQ(run.state.search.coins, 50);
  CHECK_EQ(run.state.search.challenge_bgm_level, 1);
  CHECK_EQ(run.state.search.challenge_rounds_advanced, 0);
  CHECK(!run.state.profile.fam_in_room && !run.state.search.fam_in_room);
  CHECK_EQ(run.state.profile.achieved_ending_ids.size(), std::size_t(11));
  CHECK_EQ(run.state.profile.ending_ids_reached_this_run.size(), std::size_t(11));
  CHECK_EQ(run.state.profile.acquired_tip_ids.size(), std::size_t(4));
  CHECK_EQ(run.state.profile.seen_painting_ids.size(), std::size_t(3));
  CHECK_EQ(run.state.profile.one_night_count, 1);
  CHECK(!run.state.battle.level_advanced);
  CHECK(eval(run.state, "BCS_ChobiCondition_OneNightEnding"));
  CHECK(eval(run.state, "BCS_ChobiCondition_BarDrinkUsed"));

  std::cout << "[ r14-run ] scripts=" << run.report.scripts
            << " finished=" << run.report.finished
            << " faulted=" << (run.report.faulted ? 1 : 0)
            << " steps=" << run.report.steps
            << " advances=" << run.report.advances
            << " choices=" << run.report.choices
            << " timer_steps=" << run.report.timer_steps
            << " externals=" << run.report.externals
            << " events=" << stats.total_events
            << " commands=" << run.report.commands_executed << '\n';
  std::cout << "[ r14-run ] lifecycle=" << stats.lifecycle_events
            << " control=" << stats.control_events
            << " typed=" << stats.typed_command_events
            << " generic=" << stats.generic_command_events
            << " unclassified=" << stats.unclassified_events
            << " routed=" << stats.routed_events
            << " unrouted=" << stats.unrouted_events << '\n';
  std::cout << "[ r14-run ] categories:";
  for (const auto& entry : stats.by_category) {
    std::cout << ' ' << entry.first << '=' << entry.second;
  }
  std::cout << '\n';
  std::cout << "[ r14-run ] generic_classes:";
  for (const auto& entry : stats.generic_classes) {
    std::cout << ' ' << entry.first << '=' << entry.second;
  }
  std::cout << '\n';
  std::cout << "[ r14-run ] conditions: handled="
            << run.condition_stats.handled
            << " unhandled=" << run.condition_stats.unhandled
            << " classes=" << run.condition_stats.handled_by_class.size()
            << " dialogue_records=" << run.dialogue_records
            << " presentation_records=" << run.presentation_records << '\n';
  std::cout << "[ r14-run ] state: game_level=" << run.state.search.game_level
            << " challenge_rounds_advanced="
            << run.state.search.challenge_rounds_advanced
            << " challenge_bgm_level="
            << run.state.search.challenge_bgm_level
            << " challenge_save_bgm=" << run.state.challenge.bgm_game_level
            << " battle_round=" << run.state.challenge.battle_round
            << " bar_drink_used="
            << (run.state.search.bar_drink_used ? 1 : 0)
            << " bar_drink_count=" << run.state.search.bar_drink_count
            << " coins=" << run.state.search.coins
            << " fam_in_room="
            << ((run.state.search.fam_in_room ||
                 run.state.profile.fam_in_room)
                    ? 1
                    : 0)
            << " endings=" << run.state.profile.achieved_ending_ids.size()
            << " reached=" << run.state.profile.ending_ids_reached_this_run.size()
            << " tips=" << run.state.profile.acquired_tip_ids.size()
            << " paintings=" << run.state.profile.seen_painting_ids.size()
            << " one_night=" << run.state.profile.one_night_count
            << " level_advanced="
            << (run.state.battle.level_advanced ? 1 : 0)
            << '\n';
  std::cout << "[ r14-run ] baseline_smoke: events=" << smoke.events
            << " commands=" << smoke.commands
            << " diagnostics=" << smoke.diagnostics
            << " trace=" << story::trace_hash_hex(smoke.trace_hash) << '\n';
}

TEST_CASE("event_vm.determinism_and_trace_hash") {
  const save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_file(
          source_path("analysis/gameplay/story_bundle.json"));
  REQUIRE(loaded.ok());
  const story::ScriptLibrary& library = loaded.value();
  REQUIRE(library.size() == 126);

  const FullRunResult first = run_full_library(library, true);
  const FullRunResult second = run_full_library(library, true);

  CHECK_EQ(first.report.scripts, 126);
  CHECK_EQ(first.report.finished, 126);
  CHECK(!first.report.faulted);
  CHECK(first.non_finished.empty());
  CHECK_EQ(first.report.events_routed, first.stats.total_events);
  CHECK_EQ(first.report.events_emitted, first.stats.total_events);
  CHECK_EQ(first.condition_stats.unhandled, 0);
  CHECK_EQ(first.stats.unclassified_events, 0);
  CHECK(first.trace_hash != 0);
  CHECK_EQ(first.trace_hash, second.trace_hash);
  CHECK_EQ(first.report.events_emitted, second.report.events_emitted);
  CHECK_EQ(first.report.commands_executed, second.report.commands_executed);
  CHECK_EQ(first.report.steps, second.report.steps);
  CHECK_EQ(first.report.advances, second.report.advances);
  CHECK_EQ(first.report.choices, second.report.choices);
  CHECK_EQ(first.report.externals, second.report.externals);
  CHECK_EQ(first.diagnostics, second.diagnostics);
  CHECK_EQ(first.stats.total_events, second.stats.total_events);
  CHECK_EQ(first.stats.lifecycle_events, second.stats.lifecycle_events);
  CHECK_EQ(first.stats.control_events, second.stats.control_events);
  CHECK_EQ(first.stats.typed_command_events, second.stats.typed_command_events);
  CHECK_EQ(first.stats.generic_command_events, second.stats.generic_command_events);
  CHECK_EQ(first.stats.routed_events, second.stats.routed_events);
  CHECK_EQ(first.stats.unrouted_events, second.stats.unrouted_events);
  CHECK(first.stats.by_kind == second.stats.by_kind);
  CHECK(first.stats.by_category == second.stats.by_category);
  CHECK(first.stats.generic_classes == second.stats.generic_classes);
  CHECK(first.stats.unrouted_by_category == second.stats.unrouted_by_category);
  CHECK(first.stats.unhandled_kinds == second.stats.unhandled_kinds);
  CHECK_EQ(first.condition_stats.handled, second.condition_stats.handled);
  CHECK_EQ(first.condition_stats.unhandled, second.condition_stats.unhandled);
  CHECK(first.condition_stats.handled_by_class ==
        second.condition_stats.handled_by_class);
  CHECK_EQ(first.profile_json, second.profile_json);
  CHECK_EQ(first.challenge_json, second.challenge_json);

  std::cout << "[ r14-determinism ] events=" << first.report.events_emitted
            << " commands=" << first.report.commands_executed
            << " diagnostics=" << first.diagnostics
            << " trace_hash=" << story::trace_hash_hex(first.trace_hash)
            << " (per-script XOR) repeat=identical\n";
}

TEST_CASE("event_vm.real_script_condition_branching") {
  const save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_file(
          source_path("analysis/gameplay/story_bundle.json"));
  REQUIRE(loaded.ok());
  const story::ScriptLibrary& library = loaded.value();
  const story::Script* cutin_script = library.find("CS_Battle_FamRule_CutIn");
  REQUIRE(cutin_script != nullptr);

  struct BranchRun {
    er::ScriptRunReport report;
    int audio_play_se = 0;
    std::string sound_path;
    int presentation_movie = 0;
    int presentation_cutin = 0;
    int presentation_anim = 0;
    er::RouterStats stats;
    er::ConditionEvaluator::Stats conditions;
    er::RuntimeState state;
  };

  auto run_branch = [&](const char* cut_in, int table_level,
                        bool use_mock_false) {
    BranchRun out;
    out.state = er::make_runtime_state(&gsearch::default_catalog());
    out.state.battle.fam_trick_cut_in = cut_in;
    out.state.search.fam_table_level = table_level;

    er::ConditionEvaluator evaluator;
    std::shared_ptr<er::MockConditionProvider> mock =
        std::make_shared<er::MockConditionProvider>("mock");
    if (use_mock_false) {
      mock->set_answer("BCS_ChobiCondition_FamTrickCutIn", false);
    }
    evaluator.add_provider(mock);
    evaluator.set_state(out.state);

    er::EventRouter router;
    er::RecordingDialogueService dialogue;
    er::RecordingAudioService audio;
    er::RecordingPresentationService presentation;
    router.set_dialogue_service(&dialogue);
    router.set_audio_service(&audio);
    router.set_presentation_service(&presentation);

    story::ScriptVm vm(library);
    er::RuntimeAdapter adapter(vm, out.state, evaluator, router);
    out.report = adapter.run_script(cutin_script->asset_path);
    out.stats = router.stats();
    out.conditions = evaluator.stats();

    out.audio_play_se = audio.count_kind("play_se");
    for (const story::OutputEvent& event : audio.events) {
      if (event.kind == "play_se") {
        const Json* sound = event.payload.find("sound_path");
        if (sound != nullptr && sound->is_string()) {
          out.sound_path = sound->as_string();
        }
      }
    }
    out.presentation_movie = presentation.count_kind("play_fullscreen_movie");
    out.presentation_cutin = presentation.count_kind("play_fam_trick_cut_in");
    out.presentation_anim = presentation.count_kind("play_fam_anim");
    return out;
  };

  // Real-state single trick (Rule) at table level 4: entry FamTrickCutIn
  // (no Value) is false -> switch chooses Rule SE + PlayFamTrickCutIn, trailing
  // FamTableLevel == 4 plays the idle loop.
  const BranchRun rule = run_branch("Rule", 4, false);
  CHECK_EQ(rule.report.finished, 1);
  CHECK(!rule.report.faulted);
  CHECK_EQ(rule.audio_play_se, 1);
  CHECK(rule.sound_path.find("FemmeTrick_Rule") != std::string::npos);
  CHECK_EQ(rule.presentation_cutin, 1);
  CHECK_EQ(rule.presentation_movie, 0);
  CHECK_EQ(rule.presentation_anim, 1);
  CHECK_EQ(rule.stats.by_category.at("audio"), 1);
  CHECK_EQ(rule.stats.by_category.at("animation"), 2);
  CHECK_EQ(rule.conditions.handled_by_class.at("BCS_ChobiCondition_FamTrickCutIn"), 3);
  CHECK(rule.conditions.handled_by_class.count("BCS_ChobiCondition_FamTableLevel") == 1);

  // Bottle at table level 1: Bottle SE + cut-in flipbook, no trailing idle
  // animation because FamTableLevel == 4 is false.
  const BranchRun bottle = run_branch("Bottle", 1, false);
  CHECK_EQ(bottle.report.finished, 1);
  CHECK_EQ(bottle.audio_play_se, 1);
  CHECK(bottle.sound_path.find("FemmeTrick_Bottle") != std::string::npos);
  CHECK_EQ(bottle.presentation_cutin, 1);
  CHECK_EQ(bottle.presentation_anim, 0);
  CHECK_EQ(bottle.presentation_movie, 0);

  // No single trick cut-in (default empty state): entry FamTrickCutIn is true
  // -> movie branch plays T_FAM_RULE_CUTIN; no SE / PlayFamTrickCutIn.
  const BranchRun movie = run_branch("", 4, false);
  CHECK_EQ(movie.report.finished, 1);
  CHECK_EQ(movie.audio_play_se, 0);
  CHECK_EQ(movie.presentation_movie, 1);
  CHECK_EQ(movie.presentation_cutin, 0);
  CHECK_EQ(movie.presentation_anim, 1);

  // Mock provider overrides FamTrickCutIn to false while the state still says
  // Rule: all three cases fail -> default case picks combo SE by table level.
  const BranchRun combo = run_branch("Rule", 4, true);
  CHECK_EQ(combo.report.finished, 1);
  CHECK_EQ(combo.audio_play_se, 1);
  CHECK(combo.sound_path.find("FemmeTrick_Combo2") != std::string::npos);
  CHECK_EQ(combo.presentation_cutin, 1);
  CHECK_EQ(combo.presentation_anim, 1);
  CHECK_EQ(combo.presentation_movie, 0);
  CHECK_EQ(combo.conditions.handled_by_class.at("BCS_ChobiCondition_FamTrickCutIn"), 4);
  // The default switch arm contains the Combo1/Combo2 If, so it emits one more
  // control event than the matched Rule arm.
  CHECK_EQ(combo.stats.total_events, rule.stats.total_events + 1);
  CHECK_EQ(rule.stats.total_events, 9);
  CHECK_EQ(combo.stats.total_events, 10);
}

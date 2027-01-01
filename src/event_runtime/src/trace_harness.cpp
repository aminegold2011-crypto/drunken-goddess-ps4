// Host EventScript execution harness with deterministic JSONL traces (p70).
#include "dg/event_runtime/trace_harness.hpp"

#include <cstdint>
#include <map>
#include <memory>
#include <ostream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/event_runtime/event_router.hpp"
#include "dg/save/json.hpp"
#include "dg/story/bundle.hpp"
#include "gameplay/search_collection.h"

namespace dg::event_runtime {
namespace {

using Json = story::Json;
constexpr uint64_t kFnvOffsetBasis = 1469598103934665603ULL;

uint64_t fnv1a_update(uint64_t hash, std::string_view data) {
  for (unsigned char byte : data) {
    hash ^= static_cast<uint64_t>(byte);
    hash *= 1099511628211ULL;
  }
  return hash;
}

Json counts_to_json(const std::map<std::string, int>& counts) {
  Json::Object object;
  for (const auto& entry : counts) {
    object.emplace(entry.first, Json(static_cast<int64_t>(entry.second)));
  }
  return Json(std::move(object));
}

Json string_list_to_json(const std::vector<std::string>& values) {
  Json::Array array;
  array.reserve(values.size());
  for (const std::string& value : values) {
    array.push_back(Json(value));
  }
  return Json(std::move(array));
}

// Per-runtime-scope state matching the r14 integration stack: RuntimeState
// condition provider + recording dialogue/presentation mocks + concrete
// RuntimeAudio/Gameplay/Save services bound by EventRouter.
struct ScriptRuntime {
  RuntimeState state;
  ConditionEvaluator evaluator;
  EventRouter router;
  RecordingDialogueService dialogue;
  RecordingPresentationService presentation;

  ScriptRuntime()
      : state(make_runtime_state(&gameplay::search::default_catalog())) {
    const gameplay::search::Catalog* catalog =
        &gameplay::search::default_catalog();
    evaluator.set_state(state);
    router.set_dialogue_service(&dialogue);
    router.set_presentation_service(&presentation);
    router.bind_runtime_services(state, catalog);
  }
};

}  // namespace

HarnessResult run_trace_scripts(
    const story::ScriptLibrary& library,
    const std::vector<std::string>& script_paths_or_aliases,
    const HarnessOptions& options, std::ostream& out,
    std::string_view bundle_sha256) {
  HarnessResult result;
  std::vector<const story::Script*> scripts;
  scripts.reserve(script_paths_or_aliases.size());
  for (const std::string& arg : script_paths_or_aliases) {
    const story::Script* script = library.find(arg);
    if (script == nullptr) {
      result.error = "script not found: " + arg;
      return result;
    }
    scripts.push_back(script);
  }

  std::unique_ptr<ScriptRuntime> shared_runtime;
  if (!options.isolated) {
    shared_runtime = std::make_unique<ScriptRuntime>();
  }

  std::string records;
  uint64_t suite_hash = kFnvOffsetBasis;
  int condition_handled_total = 0;
  int condition_unhandled_total = 0;

  auto append_script_line = [&](const Json& record) -> std::string {
    std::string line = save::dump_json(record, false);
    out << line << '\n';
    records.append(line);
    records.push_back('\n');
    return line;
  };

  for (const story::Script* script : scripts) {
    std::unique_ptr<ScriptRuntime> local_runtime;
    ScriptRuntime* runtime = shared_runtime.get();
    if (runtime == nullptr) {
      local_runtime = std::make_unique<ScriptRuntime>();
      runtime = local_runtime.get();
    }

    story::ScriptVm vm(library, options.vm);
    for (const auto& entry : options.bool_args) {
      vm.conditions().set_bool(entry.first, entry.second);
    }
    for (const auto& entry : options.int_args) {
      vm.conditions().set_int(entry.first, entry.second);
    }
    for (const auto& entry : options.string_args) {
      vm.conditions().set_string(entry.first, entry.second);
    }

    RuntimeAdapter adapter(vm, runtime->state, runtime->evaluator,
                           runtime->router);
    const ConditionEvaluator::Stats condition_before =
        runtime->evaluator.stats();
    const ScriptRunReport report =
        adapter.run_script(script->asset_path, options.policy);
    const ConditionEvaluator::Stats condition_after =
        runtime->evaluator.stats();

    ScriptTraceSummary summary;
    summary.asset_path = script->asset_path;
    summary.category = script->category;
    summary.final_status = report.final_status;
    summary.finished = report.finished == 1;
    summary.faulted = report.faulted;
    summary.steps = report.steps;
    summary.advances = report.advances;
    summary.choices = report.choices;
    summary.timer_steps = report.timer_steps;
    summary.externals = report.externals;
    summary.commands_executed = report.commands_executed;
    summary.events = static_cast<int>(vm.events().size());
    summary.diagnostics = static_cast<int>(vm.diagnostics().size());
    summary.conditions_handled =
        condition_after.handled - condition_before.handled;
    summary.conditions_unhandled =
        condition_after.unhandled - condition_before.unhandled;
    summary.unknown_commands =
        static_cast<int>(vm.unknown_command_count());
    summary.first_error = vm.last_error();

    condition_handled_total += summary.conditions_handled;
    condition_unhandled_total += summary.conditions_unhandled;

    uint64_t script_hash = kFnvOffsetBasis;
    for (const story::OutputEvent& event : vm.events()) {
      const RouteCategory route = classify_event_kind(event.kind);
      const char* route_name = route_category_name(route);
      Json record = Json::object();
      record.set("type", Json("event"));
      record.set("script", Json(script->asset_path));
      record.set("sequence", Json(static_cast<int64_t>(event.sequence)));
      record.set("kind", Json(event.kind));
      record.set("command_class", Json(event.command_class));
      record.set("command_name", Json(event.command_name));
      record.set(
          "export_index",
          Json(static_cast<int64_t>(event.export_index)));
      record.set("category", Json(route_name));
      record.set("payload", event.payload);
      const std::string line = append_script_line(record);
      script_hash = fnv1a_update(script_hash, line);
      script_hash = fnv1a_update(script_hash, "\n");
      suite_hash = fnv1a_update(suite_hash, line);
      suite_hash = fnv1a_update(suite_hash, "\n");

      ++summary.event_kinds[event.kind];
      ++summary.route_categories[route_name];
      const Json* schema_mapped = event.payload.find("schema_mapped");
      if (event.kind == "command" && schema_mapped != nullptr &&
          schema_mapped->is_bool() && !schema_mapped->as_bool()) {
        std::string class_key = event.command_class;
        if (class_key.empty()) {
          const Json* class_name = event.payload.find("class_name");
          if (class_name != nullptr && class_name->is_string()) {
            class_key = class_name->as_string();
          }
        }
        ++summary.unknown_classes[class_key];
      }
      if (event.kind == "run_script" || event.kind == "jump") {
        const Json* resolved = event.payload.find("resolved");
        if (resolved != nullptr && resolved->is_bool() &&
            !resolved->as_bool()) {
          if (event.kind == "run_script") {
            std::string target;
            const Json* target_path = event.payload.find("script_path");
            if (target_path != nullptr && target_path->is_string()) {
              target = target_path->as_string();
            }
            summary.missing_targets.push_back("run_script:" + target);
          } else {
            std::string label;
            const Json* label_value = event.payload.find("label");
            if (label_value != nullptr && label_value->is_string()) {
              label = label_value->as_string();
            }
            summary.missing_targets.push_back("jump:" + label);
          }
        }
      }
    }

    for (std::size_t i = 0; i < vm.diagnostics().size(); ++i) {
      Json record = Json::object();
      record.set("type", Json("diagnostic"));
      record.set("script", Json(script->asset_path));
      record.set("index", Json(static_cast<int64_t>(i)));
      record.set("message", Json(vm.diagnostics()[i]));
      const std::string line = append_script_line(record);
      script_hash = fnv1a_update(script_hash, line);
      script_hash = fnv1a_update(script_hash, "\n");
      suite_hash = fnv1a_update(suite_hash, line);
      suite_hash = fnv1a_update(suite_hash, "\n");
    }
    summary.trace_hash = script_hash;

    Json summary_json = Json::object();
    summary_json.set("type", Json("script_summary"));
    summary_json.set("script", Json(summary.asset_path));
    summary_json.set("category", Json(summary.category));
    summary_json.set("status",
                     Json(story::status_name(summary.final_status)));
    summary_json.set("finished", Json(summary.finished));
    summary_json.set("faulted", Json(summary.faulted));
    summary_json.set("steps", Json(static_cast<int64_t>(summary.steps)));
    summary_json.set("advances",
                     Json(static_cast<int64_t>(summary.advances)));
    summary_json.set("choices", Json(static_cast<int64_t>(summary.choices)));
    summary_json.set("timer_steps",
                     Json(static_cast<int64_t>(summary.timer_steps)));
    summary_json.set("externals",
                     Json(static_cast<int64_t>(summary.externals)));
    summary_json.set(
        "commands_executed",
        Json(static_cast<int64_t>(summary.commands_executed)));
    summary_json.set("events", Json(static_cast<int64_t>(summary.events)));
    summary_json.set("diagnostics",
                     Json(static_cast<int64_t>(summary.diagnostics)));
    summary_json.set("unknown_commands",
                     Json(static_cast<int64_t>(summary.unknown_commands)));
    summary_json.set(
        "conditions_handled",
        Json(static_cast<int64_t>(summary.conditions_handled)));
    summary_json.set(
        "conditions_unhandled",
        Json(static_cast<int64_t>(summary.conditions_unhandled)));
    summary_json.set("event_kinds", counts_to_json(summary.event_kinds));
    summary_json.set("route_categories",
                     counts_to_json(summary.route_categories));
    summary_json.set("unknown_classes",
                     counts_to_json(summary.unknown_classes));
    summary_json.set("missing_targets",
                     string_list_to_json(summary.missing_targets));
    summary_json.set("first_error", Json(summary.first_error));
    summary_json.set("trace_hash",
                     Json(story::trace_hash_hex(summary.trace_hash)));
    append_script_line(summary_json);

    ++result.scripts;
    if (summary.finished) {
      ++result.finished;
    }
    if (summary.faulted) {
      ++result.faulted;
    }
    result.events += summary.events;
    result.diagnostics += summary.diagnostics;
    result.commands_executed += summary.commands_executed;
    result.unknown_commands += summary.unknown_commands;
    for (const auto& entry : summary.event_kinds) {
      result.event_kinds[entry.first] += entry.second;
    }
    for (const auto& entry : summary.route_categories) {
      result.route_categories[entry.first] += entry.second;
    }
    for (const auto& entry : summary.unknown_classes) {
      result.unknown_classes[entry.first] += entry.second;
    }
    for (const std::string& target : summary.missing_targets) {
      result.missing_targets.push_back(target);
    }
    result.script_summaries.push_back(std::move(summary));
  }

  result.suite_trace_hash = suite_hash;
  result.records_sha256 = story::sha256_hex(records);
  result.ok = result.scripts > 0 && result.finished == result.scripts &&
              result.faulted == 0;

  Json suite = Json::object();
  suite.set("type", Json("suite_summary"));
  suite.set("schema", Json(kTraceSchema));
  suite.set("ok", Json(result.ok));
  suite.set("scripts", Json(static_cast<int64_t>(result.scripts)));
  suite.set("finished", Json(static_cast<int64_t>(result.finished)));
  suite.set("faulted", Json(static_cast<int64_t>(result.faulted)));
  suite.set("events", Json(static_cast<int64_t>(result.events)));
  suite.set("diagnostics", Json(static_cast<int64_t>(result.diagnostics)));
  suite.set(
      "commands_executed",
      Json(static_cast<int64_t>(result.commands_executed)));
  suite.set("unknown_commands",
            Json(static_cast<int64_t>(result.unknown_commands)));
  suite.set("event_kinds", counts_to_json(result.event_kinds));
  suite.set("route_categories", counts_to_json(result.route_categories));
  suite.set("unknown_classes", counts_to_json(result.unknown_classes));
  suite.set("missing_targets",
            string_list_to_json(result.missing_targets));
  suite.set("conditions_handled",
            Json(static_cast<int64_t>(condition_handled_total)));
  suite.set("conditions_unhandled",
            Json(static_cast<int64_t>(condition_unhandled_total)));
  suite.set("bundle_sha256", Json(std::string(bundle_sha256)));
  suite.set("isolated", Json(options.isolated));
  suite.set("vm_seed", Json(static_cast<int64_t>(options.vm.random_seed)));
  suite.set("max_commands_per_step",
            Json(static_cast<int64_t>(options.vm.max_commands_per_step)));
  suite.set("max_call_depth",
            Json(static_cast<int64_t>(options.vm.max_call_depth)));
  suite.set("stop_on_missing_script",
            Json(options.vm.stop_on_missing_script));
  suite.set("strict_unknown_commands",
            Json(options.vm.strict_unknown_commands));
  suite.set("step_seconds", Json(options.policy.step_seconds));
  suite.set("max_steps", Json(static_cast<int64_t>(options.policy.max_steps)));
  suite.set("auto_advance", Json(options.policy.auto_advance));
  suite.set("default_choice",
            Json(static_cast<int64_t>(options.policy.default_choice)));
  suite.set(
      "max_choices_per_script",
      Json(static_cast<int64_t>(options.policy.max_choices_per_script)));
  suite.set("auto_resume_external",
            Json(options.policy.auto_resume_external));
  suite.set("records_sha256", Json(result.records_sha256));
  suite.set("suite_trace_hash",
            Json(story::trace_hash_hex(result.suite_trace_hash)));
  suite.set("error", Json(result.error));
  out << save::dump_json(suite, false) << '\n';
  return result;
}

HarnessResult run_trace_suite(const story::ScriptLibrary& library,
                              const HarnessOptions& options, std::ostream& out,
                              std::string_view bundle_sha256) {
  std::vector<std::string> paths;
  paths.reserve(library.scripts().size());
  for (const story::Script& script : library.scripts()) {
    paths.push_back(script.asset_path);
  }
  return run_trace_scripts(library, paths, options, out, bundle_sha256);
}

}  // namespace dg::event_runtime

// Host EventScript VM harness tests (task p70).
//
// Covers the 173 decoded command classes, explicit unknown-command handling
// (default continue vs strict fault), missing RunScript/Jump targets, jump
// target resolution, condition argument seeding, wait driving and the
// deterministic JSONL trace emitted for all 126 decoded scripts.
#include <algorithm>
#include <cstdint>
#include <fstream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/event_runtime/event_router.hpp"
#include "dg/event_runtime/runtime_adapter.hpp"
#include "dg/event_runtime/trace_harness.hpp"
#include "dg/save/json.hpp"
#include "dg/story/bundle.hpp"
#include "dg/story/command_handlers.hpp"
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
using Json = save::Json;

std::string source_path(const char* relative) {
  return std::string(DG_EVENT_RUNTIME_SOURCE_DIR) + "/" + relative;
}

const story::ScriptLibrary& real_library() {
  static const save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_file(
          source_path("analysis/gameplay/story_bundle.json"));
  return loaded.value();
}

Json make_props(std::initializer_list<std::pair<const char*, Json>> items) {
  Json::Object object;
  for (const auto& item : items) {
    object.emplace(std::string(item.first), item.second);
  }
  return Json(std::move(object));
}

Json make_ref(int export_id, const std::string& name) {
  Json::Object object;
  object.emplace("package_index", Json(export_id + 1));
  object.emplace("name", Json(name));
  return Json(std::move(object));
}

Json ftext(const std::string& key) {
  Json::Object object;
  object.emplace("flags", Json(0));
  object.emplace("history_type", Json("StringTableEntry"));
  object.emplace("table_id", Json("TestTable"));
  object.emplace("key", Json(key));
  object.emplace("source_string", Json(""));
  object.emplace("localized_string", Json(""));
  return Json(std::move(object));
}

Json instanced_path(const std::string& path) {
  Json::Object properties;
  properties.emplace("Path", Json(path));
  Json::Object instanced;
  instanced.emplace("properties", Json(std::move(properties)));
  Json::Object root;
  root.emplace("instanced_struct", Json(std::move(instanced)));
  return Json(std::move(root));
}

Json tag_value(const std::string& tag) {
  Json::Object object;
  object.emplace("TagName", Json(tag));
  return Json(std::move(object));
}

Json instanced_tag(const std::string& tag) {
  Json::Object properties;
  properties.emplace("Tag", tag_value(tag));
  Json::Object instanced;
  instanced.emplace("properties", Json(std::move(properties)));
  Json::Object root;
  root.emplace("instanced_struct", Json(std::move(instanced)));
  return Json(std::move(root));
}

struct Builder {
  story::Script script;

  int add(const std::string& class_name, Json properties = Json::object(),
          const std::string& name = "") {
    story::Export export_value;
    export_value.export_index = static_cast<int>(script.exports.size());
    export_value.class_name = class_name;
    export_value.name =
        name.empty() ? class_name + "_" + std::to_string(export_value.export_index)
                     : name;
    export_value.properties = std::move(properties);
    script.exports.push_back(std::move(export_value));
    return script.exports.back().export_index;
  }

  Json ref(int export_id) const {
    const story::Export& export_value =
        script.exports[static_cast<std::size_t>(export_id)];
    return make_ref(export_id, export_value.name);
  }

  Json refs(std::initializer_list<int> export_ids) const {
    Json::Array array;
    for (int export_id : export_ids) {
      array.push_back(ref(export_id));
    }
    return Json(std::move(array));
  }

  void finish(const std::string& path, std::vector<int> order) {
    Json::Array commands;
    for (int export_id : order) {
      commands.push_back(ref(export_id));
    }
    const int root_id = add("CBS_ScriptAsset",
                            make_props({{"Commands", Json(std::move(commands))}}),
                            "Root");
    script.asset_path = path;
    script.root_export_index = root_id;
    script.execution_order = std::move(order);
    script.rebuild_index();
  }
};

bool parse_jsonl(const std::string& text, std::vector<Json>& records,
                 std::string& error) {
  std::size_t pos = 0;
  while (pos < text.size()) {
    const std::size_t newline = text.find('\n', pos);
    const std::size_t end = newline == std::string::npos ? text.size() : newline;
    if (end > pos) {
      const save::Result<Json> parsed =
          save::parse_json(std::string_view(text).substr(pos, end - pos));
      if (!parsed.ok()) {
        error = "invalid JSONL line at offset " + std::to_string(pos) + ": " +
                parsed.error().message;
        return false;
      }
      if (!parsed.value().is_object()) {
        error = "JSONL line is not an object at offset " + std::to_string(pos);
        return false;
      }
      records.push_back(parsed.value());
    }
    if (newline == std::string::npos) {
      break;
    }
    pos = newline + 1;
  }
  return true;
}

std::vector<Json> parse_trace_or_empty(const std::string& text) {
  std::vector<Json> records;
  std::string error;
  if (!parse_jsonl(text, records, error)) {
    return {};
  }
  return records;
}

std::string record_type(const Json& record) {
  const Json* type = record.find("type");
  return type != nullptr && type->is_string() ? type->as_string() : "";
}

std::string record_string(const Json& record, const char* key) {
  const Json* value = record.find(key);
  return value != nullptr && value->is_string() ? value->as_string() : "";
}

std::string payload_string(const Json& record, const char* key) {
  const Json* payload = record.find("payload");
  if (payload == nullptr || !payload->is_object()) {
    return {};
  }
  return record_string(*payload, key);
}

int count_records(const std::vector<Json>& records, const char* type) {
  int count = 0;
  for (const Json& record : records) {
    if (record_type(record) == type) {
      ++count;
    }
  }
  return count;
}

const Json* find_event_record(const std::vector<Json>& records,
                              const std::string& kind,
                              const std::string& command_class = {}) {
  for (const Json& record : records) {
    if (record_type(record) != "event") {
      continue;
    }
    if (record_string(record, "kind") != kind) {
      continue;
    }
    if (!command_class.empty() &&
        record_string(record, "command_class") != command_class) {
      continue;
    }
    return &record;
  }
  return nullptr;
}

const Json* find_summary(const std::vector<Json>& records,
                         const std::string& script_path) {
  for (const Json& record : records) {
    if (record_type(record) == "script_summary" &&
        record_string(record, "script") == script_path) {
      return &record;
    }
  }
  return nullptr;
}

struct HarnessRun {
  er::HarnessOptions options;
  er::HarnessResult result;
  std::string jsonl;
  std::vector<Json> records;
};

HarnessRun run_harness(const story::ScriptLibrary& library,
                       const std::vector<std::string>& scripts,
                       const er::HarnessOptions& options) {
  HarnessRun run;
  run.options = options;
  std::ostringstream out;
  run.result =
      er::run_trace_scripts(library, scripts, options, out, "test-bundle");
  run.jsonl = out.str();
  run.records = parse_trace_or_empty(run.jsonl);
  return run;
}

er::HarnessOptions full_suite_options(bool shared_state) {
  er::HarnessOptions options;
  options.isolated = !shared_state;
  return options;
}

}  // namespace

TEST_CASE("event_harness.catalog_and_handler_coverage") {
  const story::ScriptLibrary& library = real_library();
  REQUIRE(library.size() == 126);

  std::set<std::string> command_classes;
  std::set<std::string> condition_classes;
  int total_exports = 0;
  for (const story::Script& script : library.scripts()) {
    for (const story::Export& export_value : script.exports) {
      ++total_exports;
      const std::string& cls = export_value.class_name;
      if (cls.rfind("CBS_Command_", 0) == 0 ||
          cls.rfind("BCS_ChobiCommand_", 0) == 0 ||
          cls.rfind("BP_ChobiCommand_", 0) == 0) {
        command_classes.insert(cls);
      } else if (cls.find("Condition") != std::string::npos) {
        condition_classes.insert(cls);
      }
    }
  }
  CHECK_EQ(total_exports, 6547);
  CHECK_EQ(command_classes.size(), std::size_t(173));
  CHECK_EQ(condition_classes.size(), std::size_t(41));

  std::size_t handler_count = 0;
  const story::CommandHandlerSpec* handlers =
      story::command_handlers(handler_count);
  REQUIRE(handlers != nullptr);
  CHECK_EQ(handler_count, std::size_t(132));
  int typed_handlers = 0;
  int generic_handlers = 0;
  for (std::size_t i = 0; i < handler_count; ++i) {
    if (handlers[i].typed) {
      ++typed_handlers;
      CHECK(handlers[i].event_kind != nullptr &&
            std::string_view(handlers[i].event_kind) != "command");
    } else {
      ++generic_handlers;
      CHECK_EQ(std::string(handlers[i].event_kind), std::string("command"));
      CHECK_EQ(std::string(handlers[i].category), std::string("unknown"));
      CHECK(handlers[i].reason != nullptr &&
            std::string_view(handlers[i].reason).size() > 0);
    }
  }
  CHECK_EQ(typed_handlers, 128);
  CHECK_EQ(generic_handlers, 4);

  const std::string catalog_path =
      source_path("analysis/gameplay/event_command_handlers.json");
  std::ifstream input(catalog_path, std::ios::binary);
  REQUIRE(input.good());
  std::ostringstream buffer;
  buffer << input.rdbuf();
  const save::Result<Json> parsed = save::parse_json(buffer.str());
  REQUIRE(parsed.ok());
  const Json* classes_json = parsed.value().find("classes");
  REQUIRE(classes_json != nullptr && classes_json->is_object());
  CHECK_EQ(classes_json->as_object().size(), std::size_t(173));

  const std::set<std::string> silent_controls = {
      "CBS_Command_Case", "CBS_Command_Comment", "CBS_Command_Label",
      "CBS_Command_Weight"};
  int r02_typed = 0;
  int r27_typed = 0;
  int r02_silent = 0;
  int generic = 0;
  for (const std::string& cls : command_classes) {
    const Json* entry = classes_json->find(cls);
    REQUIRE(entry != nullptr && entry->is_object());
    const std::string origin = record_string(*entry, "origin");
    const std::string status = record_string(*entry, "status");
    const story::CommandHandlerSpec* handler =
        story::find_command_handler(cls);
    if (handler == nullptr) {
      CHECK_EQ(origin, std::string("r02"));
      if (status == "silent_control") {
        CHECK(silent_controls.count(cls) == 1);
        ++r02_silent;
      } else {
        CHECK_EQ(status, std::string("typed_event"));
        // Silent controls have no event kind; typed r02 classes do.
        const Json* event_kind = entry->find("event_kind");
        CHECK(event_kind != nullptr && event_kind->is_string() &&
              !event_kind->as_string().empty());
        ++r02_typed;
      }
    } else {
      CHECK_EQ(origin, std::string("r27"));
      CHECK_EQ(std::string(handler->class_name), cls);
      if (handler->typed) {
        CHECK_EQ(status, std::string("typed_event"));
        CHECK_EQ(record_string(*entry, "event_kind"),
                 std::string(handler->event_kind));
        CHECK_EQ(record_string(*entry, "category"),
                 std::string(handler->category));
        ++r27_typed;
      } else {
        CHECK_EQ(status, std::string("generic_unknown"));
        CHECK_EQ(record_string(*entry, "event_kind"), std::string("command"));
        CHECK_EQ(record_string(*entry, "category"), std::string("unknown"));
        CHECK_EQ(record_string(*entry, "reason"),
                 std::string(handler->reason));
        ++generic;
      }
    }
  }
  CHECK_EQ(r02_typed, 37);
  CHECK_EQ(r27_typed, 128);
  CHECK_EQ(r02_silent, 4);
  CHECK_EQ(generic, 4);
}

TEST_CASE("event_harness.synthetic_all_classes_and_unknown_contract") {
  const story::ScriptLibrary& source = real_library();
  std::set<std::string> command_classes;
  for (const story::Script& script : source.scripts()) {
    for (const story::Export& export_value : script.exports) {
      const std::string& cls = export_value.class_name;
      if (cls.rfind("CBS_Command_", 0) == 0 ||
          cls.rfind("BCS_ChobiCommand_", 0) == 0 ||
          cls.rfind("BP_ChobiCommand_", 0) == 0) {
        command_classes.insert(cls);
      }
    }
  }
  REQUIRE(command_classes.size() == 173);

  Builder builder;
  std::vector<int> order;
  for (const std::string& cls : command_classes) {
    order.push_back(builder.add(cls));
  }
  const std::string script_path = "/Game/Test/Replay/AllCommandClasses";
  builder.finish(script_path, order);
  story::ScriptLibrary library;
  REQUIRE(library.add_script(std::move(builder.script)));

  const HarnessRun default_run =
      run_harness(library, {script_path}, er::HarnessOptions());
  REQUIRE(default_run.result.ok);
  CHECK_EQ(default_run.result.scripts, 1);
  CHECK_EQ(default_run.result.finished, 1);
  CHECK_EQ(default_run.result.faulted, 0);
  CHECK_EQ(default_run.result.commands_executed, 173);
  CHECK_EQ(default_run.result.unknown_commands, 4);
  CHECK(default_run.result.diagnostics >= 4);
  CHECK_EQ(static_cast<int>(default_run.records.size()),
           default_run.result.events + default_run.result.diagnostics + 2);

  const Json* suite = &default_run.records.back();
  CHECK_EQ(record_type(*suite), std::string("suite_summary"));
  const Json* unknown_classes = suite->find("unknown_classes");
  REQUIRE(unknown_classes != nullptr && unknown_classes->is_object());
  CHECK_EQ(unknown_classes->as_object().size(), std::size_t(4));
  CHECK_EQ(unknown_classes->find("BP_ChobiCommand_AddCoinBattleWin_C")
               ->as_int(),
           int64_t(1));
  CHECK_EQ(unknown_classes->find("BP_ChobiCommand_HideCoinUI_C")->as_int(),
           int64_t(1));
  CHECK_EQ(unknown_classes->find("BP_ChobiCommand_HideSelectGlassGuide_C")
               ->as_int(),
           int64_t(1));
  CHECK_EQ(unknown_classes->find("BP_ChobiCommand_ShowSelectGlassGuide_C")
               ->as_int(),
           int64_t(1));

  const std::set<std::string> silent_controls = {
      "CBS_Command_Case", "CBS_Command_Comment", "CBS_Command_Label",
      "CBS_Command_Weight"};
  const std::set<std::string> generic_classes = {
      "BP_ChobiCommand_AddCoinBattleWin_C",
      "BP_ChobiCommand_HideCoinUI_C",
      "BP_ChobiCommand_HideSelectGlassGuide_C",
      "BP_ChobiCommand_ShowSelectGlassGuide_C"};
  std::set<std::string> observed_classes;
  int generic_events = 0;
  for (const Json& record : default_run.records) {
    if (record_type(record) != "event") {
      continue;
    }
    const std::string cls = record_string(record, "command_class");
    if (cls.empty()) {
      continue;
    }
    observed_classes.insert(cls);
    const Json* payload = record.find("payload");
    REQUIRE(payload != nullptr && payload->is_object());
    const Json* schema_mapped = payload->find("schema_mapped");
    if (record_string(record, "kind") == "command") {
      ++generic_events;
      CHECK(generic_classes.count(cls) == 1);
      CHECK(schema_mapped != nullptr && schema_mapped->is_bool() &&
            !schema_mapped->as_bool());
      CHECK_EQ(record_string(*payload, "category"), std::string("unknown"));
      CHECK(!record_string(*payload, "unknown_reason").empty());
    } else {
      CHECK(generic_classes.count(cls) == 0);
      CHECK(schema_mapped == nullptr);
    }
  }
  CHECK_EQ(generic_events, 4);
  for (const std::string& cls : command_classes) {
    if (silent_controls.count(cls) == 1) {
      CHECK(observed_classes.count(cls) == 0);
    } else {
      CHECK(observed_classes.count(cls) == 1);
    }
  }

  // Strict unknown handling: the first generic class emits its explicit event
  // and then faults; remaining commands are not executed.
  er::HarnessOptions strict;
  strict.vm.strict_unknown_commands = true;
  const HarnessRun strict_run = run_harness(library, {script_path}, strict);
  CHECK(!strict_run.result.ok);
  CHECK_EQ(strict_run.result.scripts, 1);
  CHECK_EQ(strict_run.result.finished, 0);
  CHECK_EQ(strict_run.result.faulted, 1);
  CHECK_EQ(strict_run.result.unknown_commands, 1);
  REQUIRE(!strict_run.result.script_summaries.empty());
  const er::ScriptTraceSummary& strict_summary =
      strict_run.result.script_summaries[0];
  CHECK(strict_summary.faulted);
  CHECK(!strict_summary.finished);
  CHECK_EQ(strict_summary.unknown_commands, 1);
  CHECK(strict_summary.first_error.find("unknown command class: BP_") == 0);
  CHECK_EQ(strict_run.records.back().find("strict_unknown_commands")->as_bool(),
           true);
  // All 165 typed command classes executed before the first BP class; the
  // faulting generic command event is still in the trace.
  const Json* fault_event =
      find_event_record(strict_run.records, "command", "BP_ChobiCommand_AddCoinBattleWin_C");
  REQUIRE(fault_event != nullptr);
  const Json* strict_payload = fault_event->find("payload");
  REQUIRE(strict_payload != nullptr);
  const Json* strict_schema = strict_payload->find("schema_mapped");
  CHECK(strict_schema != nullptr && strict_schema->is_bool() &&
        !strict_schema->as_bool());
}

TEST_CASE("event_harness.unlisted_command_class_is_explicit_unknown") {
  Builder builder;
  const int command_id = builder.add("BP_ChobiCommand_Unlisted_C");
  const int after_id = builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("AfterUnlisted")}}));
  const std::string script_path = "/Game/Test/Unlisted";
  builder.finish(script_path, {command_id, after_id});
  story::ScriptLibrary library;
  REQUIRE(library.add_script(std::move(builder.script)));

  const HarnessRun run = run_harness(library, {script_path}, er::HarnessOptions());
  REQUIRE(run.result.ok);
  CHECK_EQ(run.result.unknown_commands, 1);
  const Json* event = find_event_record(run.records, "command");
  REQUIRE(event != nullptr);
  const Json* payload = event->find("payload");
  REQUIRE(payload != nullptr);
  CHECK_EQ(record_string(*event, "command_class"),
           std::string("BP_ChobiCommand_Unlisted_C"));
  const Json* schema_mapped = payload->find("schema_mapped");
  CHECK(schema_mapped != nullptr && schema_mapped->is_bool() &&
        !schema_mapped->as_bool());
  CHECK_EQ(record_string(*payload, "category"), std::string("unknown"));
  CHECK_EQ(record_string(*payload, "unknown_reason"),
           std::string("command class not in decoded handler catalog"));
  // Default continues to the following Log command.
  CHECK(find_event_record(run.records, "log") != nullptr);
  CHECK_EQ(run.result.commands_executed, 2);

  er::HarnessOptions strict;
  strict.vm.strict_unknown_commands = true;
  const HarnessRun strict_run =
      run_harness(library, {script_path}, strict);
  CHECK(!strict_run.result.ok);
  CHECK_EQ(strict_run.result.faulted, 1);
  CHECK_EQ(strict_run.result.commands_executed, 1);
  CHECK(find_event_record(strict_run.records, "log") == nullptr);
}

TEST_CASE("event_harness.missing_targets_and_jump_resolution") {
  story::ScriptLibrary library;

  Builder missing_run;
  const int run_id = missing_run.add(
      "CBS_Command_RunScript",
      make_props({{"Script",
                   instanced_path("/Game/Test/Missing.CS_Missing")}}));
  const int run_log = missing_run.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("AfterMissing")}}));
  missing_run.finish("/Game/Test/CS_MissingRun", {run_id, run_log});
  REQUIRE(library.add_script(std::move(missing_run.script)));

  Builder missing_jump;
  const int jump_id = missing_jump.add(
      "CBS_Command_Jump", make_props({{"Label", Json("NoSuchLabel")}}));
  const int jump_log = missing_jump.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("AfterJump")}}));
  missing_jump.finish("/Game/Test/CS_MissingJump", {jump_id, jump_log});
  REQUIRE(library.add_script(std::move(missing_jump.script)));

  Builder resolved_jump;
  Json::Array target_path;
  Json::Object step;
  step.emplace("Section", Json("None"));
  step.emplace("Index", Json(2));
  target_path.push_back(Json(std::move(step)));
  const int resolved_jump_id = resolved_jump.add(
      "CBS_Command_Jump",
      make_props({{"Label", Json("TargetLabel")},
                  {"TargetPath", Json(std::move(target_path))}}));
  const int skipped_id = resolved_jump.add(
      "CBS_Command_CallFunction",
      make_props({{"FunctionName", Json("Skipped")}}));
  const int label_id = resolved_jump.add(
      "CBS_Command_Label", make_props({{"Name", Json("TargetLabel")}}));
  const int reached_id = resolved_jump.add(
      "CBS_Command_CallFunction",
      make_props({{"FunctionName", Json("Reached")}}));
  resolved_jump.finish("/Game/Test/CS_ResolvedJump",
                       {resolved_jump_id, skipped_id, label_id, reached_id});
  REQUIRE(library.add_script(std::move(resolved_jump.script)));

  {
    const HarnessRun run = run_harness(
        library, {"/Game/Test/CS_MissingRun"}, er::HarnessOptions());
    REQUIRE(run.result.ok);
    CHECK_EQ(run.result.commands_executed, 2);
    CHECK_EQ(run.result.diagnostics, 1);
    CHECK_EQ(run.result.script_summaries[0].missing_targets.size(),
             std::size_t(1));
    CHECK_EQ(run.result.script_summaries[0].missing_targets[0],
             std::string("run_script:/Game/Test/Missing.CS_Missing"));
    const Json* event = find_event_record(run.records, "run_script");
    REQUIRE(event != nullptr);
    const Json* payload = event->find("payload");
    REQUIRE(payload != nullptr);
    const Json* resolved = payload->find("resolved");
    CHECK(resolved != nullptr && resolved->is_bool() && !resolved->as_bool());
    CHECK(find_event_record(run.records, "log") != nullptr);
    bool saw_diagnostic = false;
    for (const Json& record : run.records) {
      if (record_type(record) == "diagnostic" &&
          record_string(record, "message").find(
              "RunScript target not found: /Game/Test/Missing.CS_Missing") !=
              std::string::npos) {
        saw_diagnostic = true;
      }
    }
    CHECK(saw_diagnostic);
  }
  {
    er::HarnessOptions stop;
    stop.vm.stop_on_missing_script = true;
    const HarnessRun run =
        run_harness(library, {"/Game/Test/CS_MissingRun"}, stop);
    CHECK(!run.result.ok);
    CHECK_EQ(run.result.faulted, 1);
    CHECK_EQ(run.result.commands_executed, 1);
    CHECK(find_event_record(run.records, "log") == nullptr);
    const er::ScriptTraceSummary& summary = run.result.script_summaries[0];
    CHECK(summary.faulted);
    CHECK(!summary.finished);
    CHECK(summary.first_error.find("RunScript target not found:") == 0);
    CHECK_EQ(summary.missing_targets.size(), std::size_t(1));
  }
  {
    const HarnessRun run = run_harness(
        library, {"/Game/Test/CS_MissingJump"}, er::HarnessOptions());
    REQUIRE(run.result.ok);
    CHECK_EQ(run.result.commands_executed, 2);
    CHECK_EQ(run.result.diagnostics, 1);
    CHECK_EQ(run.result.script_summaries[0].missing_targets.size(),
             std::size_t(1));
    CHECK_EQ(run.result.script_summaries[0].missing_targets[0],
             std::string("jump:NoSuchLabel"));
    const Json* event = find_event_record(run.records, "jump");
    REQUIRE(event != nullptr);
    const Json* payload = event->find("payload");
    REQUIRE(payload != nullptr);
    const Json* resolved = payload->find("resolved");
    CHECK(resolved != nullptr && resolved->is_bool() && !resolved->as_bool());
    CHECK(find_event_record(run.records, "log") != nullptr);
  }
  {
    const HarnessRun run = run_harness(
        library, {"/Game/Test/CS_ResolvedJump"}, er::HarnessOptions());
    REQUIRE(run.result.ok);
    CHECK_EQ(run.result.commands_executed, 3);
    CHECK_EQ(run.result.diagnostics, 0);
    const Json* jump = find_event_record(run.records, "jump");
    REQUIRE(jump != nullptr);
    const Json* jump_payload = jump->find("payload");
    REQUIRE(jump_payload != nullptr);
    const Json* resolved = jump_payload->find("resolved");
    CHECK(resolved != nullptr && resolved->is_bool() && resolved->as_bool());
    const Json* target_index = jump_payload->find("target_index");
    CHECK(target_index != nullptr && target_index->is_integer() &&
          target_index->as_int() == 2);
    const Json* call = find_event_record(run.records, "call_function");
    REQUIRE(call != nullptr);
    const Json* call_payload = call->find("payload");
    REQUIRE(call_payload != nullptr);
    CHECK_EQ(record_string(*call_payload, "function_name"),
             std::string("Reached"));
  }
}

TEST_CASE("event_harness.condition_args_and_wait_driving") {
  // ArgBool branch with seeded true / false / missing values.
  Builder cond_builder;
  const int then_call = cond_builder.add(
      "CBS_Command_CallFunction",
      make_props({{"FunctionName", Json("ThenBranch")}}));
  const int else_call = cond_builder.add(
      "CBS_Command_CallFunction",
      make_props({{"FunctionName", Json("ElseBranch")}}));
  const int cond_id = cond_builder.add(
      "CBS_Condition_ArgBool", make_props({{"Key", Json("IsFirst")}}));
  const int if_id = cond_builder.add(
      "CBS_Command_If",
      make_props({{"Conditions", cond_builder.refs({cond_id})},
                  {"ThenCommands", cond_builder.refs({then_call})},
                  {"ElseCommands", cond_builder.refs({else_call})}}));
  const std::string cond_path = "/Game/Test/CS_ConditionFlow";
  cond_builder.finish(cond_path, {if_id});
  story::ScriptLibrary cond_library;
  REQUIRE(cond_library.add_script(std::move(cond_builder.script)));

  auto run_condition = [&](bool seed, bool value) {
    er::HarnessOptions options;
    if (seed) {
      options.bool_args["IsFirst"] = value;
    }
    return run_harness(cond_library, {cond_path}, options);
  };
  {
    const HarnessRun run = run_condition(true, true);
    REQUIRE(run.result.ok);
    const Json* event = find_event_record(run.records, "if");
    REQUIRE(event != nullptr);
    const Json* payload = event->find("payload");
    REQUIRE(payload != nullptr);
    CHECK_EQ(record_string(*payload, "branch"), std::string("then"));
    const Json* call = find_event_record(run.records, "call_function");
    REQUIRE(call != nullptr);
    CHECK_EQ(payload_string(*call, "function_name"), std::string("ThenBranch"));
  }
  {
    const HarnessRun run = run_condition(true, false);
    REQUIRE(run.result.ok);
    const Json* event = find_event_record(run.records, "if");
    REQUIRE(event != nullptr);
    CHECK_EQ(record_string(*event->find("payload"), "branch"),
             std::string("else"));
    const Json* call = find_event_record(run.records, "call_function");
    REQUIRE(call != nullptr);
    CHECK_EQ(payload_string(*call, "function_name"), std::string("ElseBranch"));
  }
  {
    // Missing arg: condition evaluates false, diagnostic stays visible.
    const HarnessRun run = run_condition(false, false);
    REQUIRE(run.result.ok);
    CHECK_EQ(run.result.diagnostics, 1);
    const Json* event = find_event_record(run.records, "if");
    REQUIRE(event != nullptr);
    CHECK_EQ(record_string(*event->find("payload"), "branch"),
             std::string("else"));
    bool saw_diagnostic = false;
    for (const Json& record : run.records) {
      if (record_type(record) == "diagnostic" &&
          record_string(record, "message").find(
              "ArgBool key not set: IsFirst") != std::string::npos) {
        saw_diagnostic = true;
      }
    }
    CHECK(saw_diagnostic);
  }

  // Wait-driving counters across Dialogue / Wait / WaitNext / WaitChoice /
  // WaitEvent and ResultIndex branching on the selected choice.
  Builder wait_builder;
  const int result_then = wait_builder.add(
      "CBS_Command_CallFunction",
      make_props({{"FunctionName", Json("PickedTwo")}}));
  const int result_else = wait_builder.add(
      "CBS_Command_CallFunction",
      make_props({{"FunctionName", Json("PickedOther")}}));
  const int result_cond = wait_builder.add(
      "CBS_Condition_ResultIndex", make_props({{"Value", Json(2)}}));
  const int result_if = wait_builder.add(
      "CBS_Command_If",
      make_props({{"Conditions", wait_builder.refs({result_cond})},
                  {"ThenCommands", wait_builder.refs({result_then})},
                  {"ElseCommands", wait_builder.refs({result_else})}}));
  const int dialogue1 = wait_builder.add(
      "BCS_ChobiCommand_Dialogue", make_props({{"Text", ftext("Hello")}}));
  const int dialogue2 = wait_builder.add(
      "BCS_ChobiCommand_Dialogue",
      make_props({{"Text", ftext("Auto")}, {"Auto", Json(true)}}));
  const int wait_seconds = wait_builder.add(
      "CBS_Command_Wait", make_props({{"Seconds", Json(0.25)}}));
  const int wait_next = wait_builder.add("BCS_ChobiCommand_WaitNext");
  Json::Array choices;
  choices.push_back(Json("ChoiceA"));
  choices.push_back(Json("ChoiceB"));
  const int wait_choice = wait_builder.add(
      "BCS_ChobiCommand_WaitChoice",
      make_props({{"Choices", Json(std::move(choices))}}));
  const int wait_event = wait_builder.add(
      "BCS_ChobiCommand_WaitEvent",
      make_props({{"Tag", instanced_tag("Bacchus.Event.Test.Done")}}));
  const int end_call = wait_builder.add(
      "CBS_Command_CallFunction",
      make_props({{"FunctionName", Json("Finished")}}));
  const std::string wait_path = "/Game/Test/CS_WaitDriving";
  wait_builder.finish(wait_path,
                      {dialogue1, dialogue2, wait_seconds, wait_next,
                       wait_choice, result_if, wait_event, end_call});
  story::ScriptLibrary wait_library;
  REQUIRE(wait_library.add_script(std::move(wait_builder.script)));

  er::HarnessOptions wait_options;
  wait_options.policy.default_choice = 2;
  const HarnessRun wait_run =
      run_harness(wait_library, {wait_path}, wait_options);
  REQUIRE(wait_run.result.ok);
  const er::ScriptTraceSummary& summary = wait_run.result.script_summaries[0];
  CHECK(summary.finished);
  CHECK_EQ(summary.advances, 2);
  CHECK_EQ(summary.timer_steps, 3);
  CHECK_EQ(summary.choices, 1);
  CHECK_EQ(summary.externals, 1);
  // CBS_Condition_ResultIndex is evaluated natively by the VM; the
  // ConditionEvaluator stats only count delegated BCS_ChobiCondition_* queries.
  CHECK_EQ(summary.conditions_handled, 0);
  CHECK_EQ(summary.conditions_unhandled, 0);

  std::map<std::string, int> kinds;
  for (const Json& record : wait_run.records) {
    if (record_type(record) == "event") {
      ++kinds[record_string(record, "kind")];
    }
  }
  CHECK_EQ(kinds["dialogue"], 2);
  CHECK_EQ(kinds["wait"], 1);
  CHECK_EQ(kinds["wait_next"], 1);
  CHECK_EQ(kinds["wait_choice"], 1);
  CHECK_EQ(kinds["choice_selected"], 1);
  CHECK_EQ(kinds["wait_event"], 1);
  CHECK_EQ(kinds["external_resume"], 1);
  CHECK_EQ(kinds["call_function"], 2);
  const Json* if_event = find_event_record(wait_run.records, "if");
  REQUIRE(if_event != nullptr);
  CHECK_EQ(record_string(*if_event->find("payload"), "branch"),
           std::string("then"));
  bool saw_picked_two = false;
  for (const Json& record : wait_run.records) {
    if (record_type(record) == "event" &&
        record_string(record, "kind") == "call_function" &&
        payload_string(record, "function_name") == "PickedTwo") {
      saw_picked_two = true;
    }
  }
  CHECK(saw_picked_two);
}

TEST_CASE("event_harness.real_suite_jsonl_determinism") {
  const story::ScriptLibrary& library = real_library();
  std::vector<std::string> paths;
  for (const story::Script& script : library.scripts()) {
    paths.push_back(script.asset_path);
  }
  REQUIRE(paths.size() == 126);

  {
    // Isolated mode: one fresh RuntimeState per script; deterministic per
    // script independent of suite order.
    std::ostringstream out_a;
    std::ostringstream out_b;
    const er::HarnessResult result_a = er::run_trace_scripts(
        library, paths, full_suite_options(false), out_a, "test-bundle");
    const er::HarnessResult result_b = er::run_trace_scripts(
        library, paths, full_suite_options(false), out_b, "test-bundle");
    REQUIRE(result_a.ok);
    REQUIRE(result_b.ok);
    CHECK_EQ(out_a.str(), out_b.str());
    CHECK_EQ(result_a.records_sha256, result_b.records_sha256);
    CHECK_EQ(result_a.suite_trace_hash, result_b.suite_trace_hash);

    CHECK_EQ(result_a.scripts, 126);
    CHECK_EQ(result_a.finished, 126);
    CHECK_EQ(result_a.faulted, 0);
    CHECK_EQ(result_a.events, 3217);
    CHECK_EQ(result_a.diagnostics, 60);
    CHECK_EQ(result_a.commands_executed, 4735);
    CHECK_EQ(result_a.unknown_commands, 18);
    CHECK_EQ(result_a.unknown_classes.size(), std::size_t(4));
    CHECK_EQ(result_a.unknown_classes.at("BP_ChobiCommand_AddCoinBattleWin_C"),
             3);
    CHECK_EQ(result_a.unknown_classes.at("BP_ChobiCommand_HideCoinUI_C"), 6);
    CHECK_EQ(result_a.unknown_classes.at("BP_ChobiCommand_HideSelectGlassGuide_C"),
             5);
    CHECK_EQ(result_a.unknown_classes.at("BP_ChobiCommand_ShowSelectGlassGuide_C"),
             4);
    CHECK_EQ(result_a.records_sha256,
             std::string("72d40e77d7725c9f5f84f68dc603f84cdbce706e5f1267f9309211fdfe224c37"));
    CHECK_EQ(story::trace_hash_hex(result_a.suite_trace_hash),
             std::string("9638c7a5c062f99a"));
    CHECK_EQ(result_a.script_summaries.size(), std::size_t(126));

    std::vector<Json> records;
    std::string parse_error;
    REQUIRE(parse_jsonl(out_a.str(), records, parse_error));
    CHECK_EQ(static_cast<int>(records.size()),
             result_a.events + result_a.diagnostics + 126 + 1);
    CHECK_EQ(count_records(records, "event"), result_a.events);
    CHECK_EQ(count_records(records, "diagnostic"), result_a.diagnostics);
    CHECK_EQ(count_records(records, "script_summary"), 126);
    CHECK_EQ(count_records(records, "suite_summary"), 1);
    CHECK_EQ(record_type(records.back()), std::string("suite_summary"));

    // Every summary carries a 16-hex trace hash and consistent counts.
    int summary_events = 0;
    int summary_diagnostics = 0;
    int summary_commands = 0;
    int summary_unknown = 0;
    for (const er::ScriptTraceSummary& summary : result_a.script_summaries) {
      CHECK(summary.finished);
      CHECK(!summary.faulted);
      CHECK_EQ(story::trace_hash_hex(summary.trace_hash).size(),
               std::size_t(16));
      summary_events += summary.events;
      summary_diagnostics += summary.diagnostics;
      summary_commands += summary.commands_executed;
      summary_unknown += summary.unknown_commands;
    }
    CHECK_EQ(summary_events, result_a.events);
    CHECK_EQ(summary_diagnostics, result_a.diagnostics);
    CHECK_EQ(summary_commands, result_a.commands_executed);
    CHECK_EQ(summary_unknown, 18);

    // Suite summary echoes options, config and the records SHA-256 computed
    // over every non-suite record line.
    const Json& suite = records.back();
    CHECK_EQ(record_string(suite, "schema"),
             std::string(er::kTraceSchema));
    CHECK_EQ(suite.find("scripts")->as_int(), int64_t(126));
    CHECK_EQ(suite.find("finished")->as_int(), int64_t(126));
    CHECK_EQ(suite.find("events")->as_int(), int64_t(3217));
    CHECK_EQ(suite.find("unknown_commands")->as_int(), int64_t(18));
    CHECK_EQ(record_string(suite, "records_sha256"),
             result_a.records_sha256);
    CHECK_EQ(suite.find("isolated")->as_bool(), true);
    CHECK_EQ(suite.find("vm_seed")->as_int(), int64_t(12345));
    CHECK_EQ(suite.find("strict_unknown_commands")->as_bool(), false);
    CHECK_EQ(suite.find("stop_on_missing_script")->as_bool(), false);
    CHECK_EQ(record_string(suite, "bundle_sha256"), std::string("test-bundle"));
    CHECK_EQ(suite.find("conditions_handled")->as_int(), int64_t(228));
    CHECK_EQ(suite.find("conditions_unhandled")->as_int(), int64_t(0));

    // Recompute records SHA-256 from the JSONL records before suite_summary.
    std::string records_text;
    {
      std::size_t pos = 0;
      const std::string& text = out_a.str();
      while (pos < text.size()) {
        const std::size_t newline = text.find('\n', pos);
        const std::size_t end =
            newline == std::string::npos ? text.size() : newline;
        const std::string line = text.substr(pos, end - pos);
        pos = newline == std::string::npos ? text.size() : newline + 1;
        if (line.find("\"type\":\"suite_summary\"") != std::string::npos) {
          break;
        }
        records_text += line;
        records_text.push_back('\n');
      }
    }
    CHECK_EQ(story::sha256_hex(records_text), result_a.records_sha256);

    // Single-script isolated run reproduces the same per-script trace hash.
    const story::Script* battle_win = library.find("CS_Battle_Win");
    REQUIRE(battle_win != nullptr);
    std::ostringstream single_out;
    const er::HarnessResult single_result = er::run_trace_scripts(
        library, {battle_win->asset_path}, full_suite_options(false),
        single_out, "test-bundle");
    REQUIRE(single_result.ok);
    REQUIRE(single_result.script_summaries.size() == 1);
    const Json* suite_summary = find_summary(records, battle_win->asset_path);
    REQUIRE(suite_summary != nullptr);
    CHECK_EQ(record_string(*suite_summary, "trace_hash"),
             story::trace_hash_hex(single_result.script_summaries[0].trace_hash));
    CHECK_EQ(single_result.script_summaries[0].events,
             static_cast<int>(suite_summary->find("events")->as_int()));
    // Single-script run also flags no missing target for this script.
    CHECK(single_result.script_summaries[0].missing_targets.empty());
  }

  {
    // Shared-state mode reproduces the r14 full-run integration counts and
    // reports the single missing RunScript target in the decoded library.
    std::ostringstream out_a;
    std::ostringstream out_b;
    const er::HarnessResult result_a = er::run_trace_scripts(
        library, paths, full_suite_options(true), out_a, "test-bundle");
    const er::HarnessResult result_b = er::run_trace_scripts(
        library, paths, full_suite_options(true), out_b, "test-bundle");
    REQUIRE(result_a.ok);
    REQUIRE(result_b.ok);
    CHECK_EQ(out_a.str(), out_b.str());
    CHECK_EQ(result_a.scripts, 126);
    CHECK_EQ(result_a.finished, 126);
    CHECK_EQ(result_a.faulted, 0);
    CHECK_EQ(result_a.events, 3137);
    CHECK_EQ(result_a.diagnostics, 60);
    CHECK_EQ(result_a.commands_executed, 4624);
    CHECK_EQ(result_a.unknown_commands, 18);
    CHECK_EQ(result_a.unknown_classes.size(), std::size_t(4));
    CHECK_EQ(result_a.unknown_classes.at("BP_ChobiCommand_AddCoinBattleWin_C"),
             3);
    CHECK_EQ(result_a.unknown_classes.at("BP_ChobiCommand_HideCoinUI_C"), 6);
    CHECK_EQ(result_a.unknown_classes.at("BP_ChobiCommand_HideSelectGlassGuide_C"),
             5);
    CHECK_EQ(result_a.unknown_classes.at("BP_ChobiCommand_ShowSelectGlassGuide_C"),
             4);
    CHECK_EQ(result_a.records_sha256,
             std::string("e2051d27ae2d42f4adc6f223aab2185c08dd26c6ccfa8e9f015422c31655276e"));
    CHECK_EQ(story::trace_hash_hex(result_a.suite_trace_hash),
             std::string("3b719ad0f943002a"));

    std::vector<Json> records;
    std::string parse_error;
    REQUIRE(parse_jsonl(out_a.str(), records, parse_error));
    const Json& suite = records.back();
    CHECK_EQ(suite.find("isolated")->as_bool(), false);
    CHECK_EQ(suite.find("conditions_handled")->as_int(), int64_t(229));
    CHECK_EQ(suite.find("conditions_unhandled")->as_int(), int64_t(0));

    // Static corpus vs execution: CS_Serach_ConfirmFinishSearch references
    // the missing /Game/.../EVENT_060/CS_EVENT_060_00 target from a conditional
    // branch (DemoBuild + HasKey) that the deterministic default state does
    // not enter, so the runtime trace encounters zero missing targets. The
    // missing-target policies are covered by the synthetic tests above.
    const story::Script* confirm =
        library.find("CS_Serach_ConfirmFinishSearch");
    REQUIRE(confirm != nullptr);
    int static_missing_run_targets = 0;
    for (const story::Export& export_value : confirm->exports) {
      if (export_value.class_name != "CBS_Command_RunScript") {
        continue;
      }
      const std::string target_path =
          story::instanced_property_summary(export_value, "Script");
      if (target_path.find("CS_EVENT_060_00") != std::string::npos &&
          library.find(target_path) == nullptr) {
        ++static_missing_run_targets;
      }
    }
    CHECK_EQ(static_missing_run_targets, 1);

    int missing_target_scripts = 0;
    for (const er::ScriptTraceSummary& summary : result_a.script_summaries) {
      if (!summary.missing_targets.empty()) {
        ++missing_target_scripts;
      }
    }
    CHECK_EQ(missing_target_scripts, 0);
    CHECK(result_a.missing_targets.empty());
    const Json* suite_missing = suite.find("missing_targets");
    REQUIRE(suite_missing != nullptr && suite_missing->is_array());
    CHECK(suite_missing->as_array().empty());
  }
}

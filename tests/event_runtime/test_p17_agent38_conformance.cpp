// p17 helper (agent-38): independent public-API EventScript conformance matrix.
//
// New-files-only helper test. It does not touch owner VM/handler sources and
// checks the checked-in golden snapshot against the source corpus, then probes
// the public VM/harness APIs:
//   * all 173 recovered command classes, one isolated strict script per class,
//     requiring the recovered event_kind and route category (4 BP + 4 silent
//     controls included);
//   * all 53 recovered condition classes through public evaluate_condition /
//     ConditionEvaluator / evaluate_runtime_condition (38 runtime BCS, 3 native
//     CBS, 12 schema-less unused classes);
//   * all 126 decoded scripts through run_trace_suite in isolated default,
//     strict-unknown and shared-state modes, cross-checked against the golden
//     per-script structure and recovered command event/route contract;
//   * the actual decoded CS_Serach_ConfirmFinishSearch dangling RunScript branch
//     (export 44 -> missing EVENT_060/CS_EVENT_060_00) with a host evaluator
//     that takes the branch, requiring the recovered diagnostic and parent
//     continuation.
//
// The base branch (origin/agent-3/p17@8018511) is expected to fail the
// recovered-contract assertions; reports/helpers/p17-agent-38.md records the
// exact base failures and the post-integration green condition.
#include <algorithm>
#include <cstdint>
#include <fstream>
#include <map>
#include <optional>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/event_runtime/runtime_adapter.hpp"
#include "dg/event_runtime/trace_harness.hpp"
#include "dg/save/json.hpp"
#include "dg/story/bundle.hpp"
#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"
#include "test_framework.h"

#ifndef DG_EVENT_RUNTIME_SOURCE_DIR
#define DG_EVENT_RUNTIME_SOURCE_DIR "."
#endif

namespace {

namespace er = dg::event_runtime;
namespace save = dg::save;
namespace story = dg::story;
using Json = save::Json;

constexpr const char* kGoldenSchema = "dgps4.p17_agent38_golden/1";

std::string source_path(const char* relative) {
  return std::string(DG_EVENT_RUNTIME_SOURCE_DIR) + "/" + relative;
}

const story::ScriptLibrary& real_library() {
  static const save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_file(
          source_path("analysis/gameplay/story_bundle.json"));
  return loaded.value();
}

bool read_file_text(const std::string& path, std::string& out) {
  std::ifstream input(path, std::ios::binary);
  if (!input.good()) {
    return false;
  }
  std::ostringstream buffer;
  buffer << input.rdbuf();
  out = buffer.str();
  return true;
}

bool load_json_file(const std::string& path, Json& out) {
  std::string text;
  if (!read_file_text(path, text)) {
    return false;
  }
  const save::Result<Json> parsed = save::parse_json(text);
  if (!parsed.ok() || !parsed.value().is_object()) {
    return false;
  }
  out = parsed.value();
  return true;
}

std::string json_string(const Json& object, const char* key) {
  const Json* value = object.find(key);
  if (value == nullptr || !value->is_string()) {
    return {};
  }
  return value->as_string();
}

bool json_int(const Json& object, const char* key, int64_t& out) {
  const Json* value = object.find(key);
  if (value == nullptr || !value->is_integer()) {
    return false;
  }
  out = value->as_int();
  return true;
}

bool json_bool(const Json& object, const char* key, bool& out) {
  const Json* value = object.find(key);
  if (value == nullptr || !value->is_bool()) {
    return false;
  }
  out = value->as_bool();
  return true;
}

Json make_props(std::initializer_list<std::pair<const char*, Json>> items) {
  Json::Object object;
  for (const auto& item : items) {
    object.emplace(std::string(item.first), item.second);
  }
  return Json(std::move(object));
}

bool is_command_class(std::string_view cls) {
  return cls.rfind("CBS_Command_", 0) == 0 ||
         cls.rfind("BCS_ChobiCommand_", 0) == 0 ||
         cls.rfind("BP_ChobiCommand_", 0) == 0;
}

bool is_condition_class(std::string_view cls) {
  return cls.rfind("BCS_ChobiCondition_", 0) == 0 ||
         cls.rfind("CBS_Condition_", 0) == 0;
}

struct GoldenModel {
  struct CommandRow {
    std::string cls;
    std::string dispatch;
    std::string event_kind;
    std::string category;
    std::string family;
    int64_t decoded_exports = 0;
  };
  struct ConditionRow {
    std::string cls;
    std::string dispatch;
    std::string family;
    bool used = false;
    int64_t decoded_exports = 0;
  };
  struct ScriptRow {
    std::string path;
    std::string category;
    std::string status;
    std::string asset_sha256;
    int64_t exports = 0;
    int64_t commands = 0;
    int64_t conditions = 0;
    int64_t run_script_exports = 0;
    int64_t unresolved_run_script_exports = 0;
    int64_t bp_command_exports = 0;
  };

  std::string schema;
  std::string content_sha256;
  std::map<std::string, std::string> sources;
  std::map<std::string, int64_t> counts;
  std::map<std::string, int64_t> vector_counts;
  std::vector<std::string> behavioral_ids;
  std::vector<CommandRow> commands;
  std::map<std::string, std::size_t> command_index;
  std::vector<ConditionRow> conditions;
  std::vector<ScriptRow> scripts;
  std::string dangling_script;
  std::string dangling_target;
  int64_t dangling_export_index = -1;
};

bool parse_golden_model(const Json& root, GoldenModel& model) {
  model.schema = json_string(root, "schema");
  if (model.schema != kGoldenSchema) {
    return false;
  }
  model.content_sha256 = json_string(root, "content_sha256");
  if (model.content_sha256.size() != 64) {
    return false;
  }

  const Json* sources = root.find("sources");
  if (sources == nullptr || !sources->is_object()) {
    return false;
  }
  for (const auto& entry : sources->as_object()) {
    if (!entry.second.is_string() || entry.second.as_string().size() != 64) {
      return false;
    }
    model.sources[entry.first] = entry.second.as_string();
  }

  const Json* counts = root.find("counts");
  if (counts == nullptr || !counts->is_object()) {
    return false;
  }
  for (const auto& entry : counts->as_object()) {
    if (!entry.second.is_integer()) {
      return false;
    }
    model.counts[entry.first] = entry.second.as_int();
  }

  const Json* vector_counts = root.find("vector_counts");
  if (vector_counts == nullptr || !vector_counts->is_object()) {
    return false;
  }
  for (const auto& entry : vector_counts->as_object()) {
    if (!entry.second.is_integer()) {
      return false;
    }
    model.vector_counts[entry.first] = entry.second.as_int();
  }

  const Json* behavioral_ids = root.find("behavioral_vector_ids");
  if (behavioral_ids == nullptr || !behavioral_ids->is_array()) {
    return false;
  }
  for (const Json& id : behavioral_ids->as_array()) {
    if (!id.is_string() || id.as_string().empty()) {
      return false;
    }
    model.behavioral_ids.push_back(id.as_string());
  }

  const Json* dangling = root.find("dangling_run_script");
  if (dangling == nullptr || !dangling->is_object()) {
    return false;
  }
  model.dangling_script = json_string(*dangling, "script");
  model.dangling_target = json_string(*dangling, "target");
  if (!json_int(*dangling, "export_index", model.dangling_export_index) ||
      model.dangling_script.empty() || model.dangling_target.empty()) {
    return false;
  }

  const Json* commands = root.find("commands");
  if (commands == nullptr || !commands->is_array()) {
    return false;
  }
  for (const Json& entry : commands->as_array()) {
    if (!entry.is_object()) {
      return false;
    }
    GoldenModel::CommandRow row;
    row.cls = json_string(entry, "class");
    row.dispatch = json_string(entry, "dispatch");
    row.category = json_string(entry, "category");
    row.family = json_string(entry, "family");
    const Json* event_kind = entry.find("event_kind");
    if (event_kind == nullptr) {
      return false;
    }
    if (event_kind->is_string()) {
      row.event_kind = event_kind->as_string();
    } else if (!event_kind->is_null()) {
      return false;
    }
    if (!json_int(entry, "decoded_exports", row.decoded_exports) ||
        row.cls.empty() || row.dispatch.empty() || row.category.empty()) {
      return false;
    }
    if (row.dispatch == "silent_control") {
      if (!row.event_kind.empty()) {
        return false;
      }
    } else if (row.event_kind.empty() || row.event_kind == "command") {
      return false;
    }
    model.command_index[row.cls] = model.commands.size();
    model.commands.push_back(std::move(row));
  }

  const Json* conditions = root.find("conditions");
  if (conditions == nullptr || !conditions->is_array()) {
    return false;
  }
  for (const Json& entry : conditions->as_array()) {
    if (!entry.is_object()) {
      return false;
    }
    GoldenModel::ConditionRow row;
    row.cls = json_string(entry, "class");
    row.dispatch = json_string(entry, "dispatch");
    row.family = json_string(entry, "family");
    if (!json_bool(entry, "used", row.used) ||
        !json_int(entry, "decoded_exports", row.decoded_exports) ||
        row.cls.empty() || row.dispatch.empty() || row.family.empty()) {
      return false;
    }
    if (row.used != (row.decoded_exports > 0)) {
      return false;
    }
    model.conditions.push_back(std::move(row));
  }

  const Json* scripts = root.find("scripts");
  if (scripts == nullptr || !scripts->is_array()) {
    return false;
  }
  for (const Json& entry : scripts->as_array()) {
    if (!entry.is_object()) {
      return false;
    }
    GoldenModel::ScriptRow row;
    row.path = json_string(entry, "path");
    row.category = json_string(entry, "category");
    row.status = json_string(entry, "status");
    row.asset_sha256 = json_string(entry, "asset_sha256");
    if (!json_int(entry, "exports", row.exports) ||
        !json_int(entry, "commands", row.commands) ||
        !json_int(entry, "conditions", row.conditions) ||
        !json_int(entry, "run_script_exports", row.run_script_exports) ||
        !json_int(entry, "unresolved_run_script_exports",
                  row.unresolved_run_script_exports) ||
        !json_int(entry, "bp_command_exports", row.bp_command_exports) ||
        row.path.empty() || row.category.empty() || row.status.empty() ||
        row.asset_sha256.size() != 64) {
      return false;
    }
    model.scripts.push_back(std::move(row));
  }
  return true;
}

bool parse_jsonl(const std::string& text, std::vector<Json>& records) {
  std::size_t pos = 0;
  while (pos < text.size()) {
    const std::size_t newline = text.find('\n', pos);
    const std::size_t end = newline == std::string::npos ? text.size() : newline;
    if (end > pos) {
      const save::Result<Json> parsed = save::parse_json(
          std::string_view(text).substr(pos, end - pos));
      if (!parsed.ok() || !parsed.value().is_object()) {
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

std::string record_string(const Json& record, const char* key) {
  return json_string(record, key);
}

struct ScriptBuilder {
  story::Script script;

  int add(const std::string& class_name,
          Json properties = Json::object()) {
    story::Export export_value;
    export_value.export_index = static_cast<int>(script.exports.size());
    export_value.class_name = class_name;
    export_value.name =
        class_name + "_" + std::to_string(export_value.export_index);
    export_value.properties = std::move(properties);
    script.exports.push_back(std::move(export_value));
    return script.exports.back().export_index;
  }

  Json ref(int export_id) const {
    const story::Export& export_value =
        script.exports[static_cast<std::size_t>(export_id)];
    Json::Object object;
    object.emplace("package_index", Json(export_id + 1));
    object.emplace("name", Json(export_value.name));
    return Json(std::move(object));
  }

  void finish(const std::string& path, std::vector<int> order) {
    Json::Array commands;
    for (int export_id : order) {
      commands.push_back(ref(export_id));
    }
    Json::Object props;
    props.emplace("Commands", Json(std::move(commands)));
    const int root_id =
        add("CBS_ScriptAsset", Json(std::move(props)));
    script.asset_path = path;
    script.root_export_index = root_id;
    script.execution_order = std::move(order);
    script.rebuild_index();
  }
};

struct TraceRun {
  er::HarnessResult result;
  std::string jsonl;
  std::vector<Json> records;
};

TraceRun run_suite(const story::ScriptLibrary& library, bool isolated,
                   bool strict) {
  TraceRun run;
  er::HarnessOptions options;
  options.isolated = isolated;
  options.vm.strict_unknown_commands = strict;
  std::ostringstream out;
  run.result =
      er::run_trace_suite(library, options, out, "p17-agent38-golden");
  run.jsonl = out.str();
  return run;
}

struct EventAudit {
  int command_events = 0;
  int violations = 0;
  std::string first_violation;
};

void record_audit_violation(EventAudit& audit, const std::string& message) {
  ++audit.violations;
  if (audit.first_violation.empty()) {
    audit.first_violation = message;
  }
}

EventAudit audit_command_events(const std::vector<Json>& records,
                                const GoldenModel& model) {
  EventAudit audit;
  for (const Json& record : records) {
    if (record_string(record, "type") != "event") {
      continue;
    }
    const std::string cls = record_string(record, "command_class");
    if (cls.empty()) {
      continue;
    }
    ++audit.command_events;
    const std::string script = record_string(record, "script");
    const std::string kind = record_string(record, "kind");
    const std::string category = record_string(record, "category");
    const auto row_it = model.command_index.find(cls);
    if (row_it == model.command_index.end()) {
      record_audit_violation(audit, script + ": unknown class " + cls);
      continue;
    }
    const GoldenModel::CommandRow& row = model.commands[row_it->second];
    if (row.dispatch == "silent_control") {
      record_audit_violation(audit,
                             script + ": silent class emitted " + cls);
      continue;
    }
    if (kind != row.event_kind) {
      record_audit_violation(audit, script + ": " + cls + " kind=" + kind +
                                         " expected=" + row.event_kind);
    }
    if (category != row.category) {
      record_audit_violation(audit, script + ": " + cls + " route=" +
                                         category + " expected=" + row.category);
    }
  }
  return audit;
}

}  // namespace

TEST_CASE("event_p17_agent38.golden_manifest_and_sources") {
  Json root;
  REQUIRE(load_json_file(
      source_path("analysis/gameplay/p17_agent38_contract_golden.json"), root));
  GoldenModel model;
  REQUIRE(parse_golden_model(root, model));

  const std::map<std::string, std::string> source_files = {
      {"eventscript_vm_recovered.json",
       "analysis/gameplay/eventscript_vm_recovered.json"},
      {"event_scripts_decoded.json",
       "analysis/gameplay/event_scripts_decoded.json"},
      {"eventscript_vm_vectors.json",
       "tests/vectors/eventscript_vm_vectors.json"},
      {"story_bundle.json", "analysis/gameplay/story_bundle.json"},
  };
  CHECK_EQ(model.sources.size(), source_files.size());
  for (const auto& entry : source_files) {
    const auto source_it = model.sources.find(entry.first);
    REQUIRE(source_it != model.sources.end());
    std::string bytes;
    REQUIRE(read_file_text(source_path(entry.second.c_str()), bytes));
    CHECK_EQ(source_it->second, story::sha256_hex(bytes));
  }

  CHECK_EQ(model.commands.size(), std::size_t(173));
  int typed = 0;
  int silent = 0;
  int bp = 0;
  int64_t command_exports = 0;
  std::set<std::string> categories;
  for (const auto& row : model.commands) {
    command_exports += row.decoded_exports;
    categories.insert(row.category);
    if (row.dispatch == "silent_control") {
      ++silent;
    } else if (row.dispatch == "bp_blueprint") {
      ++bp;
    } else if (row.dispatch == "typed_event") {
      ++typed;
    } else {
      CHECK(false);
    }
  }
  CHECK_EQ(typed, 165);
  CHECK_EQ(silent, 4);
  CHECK_EQ(bp, 4);
  CHECK_EQ(command_exports, int64_t(6054));
  CHECK_EQ(categories.size(), std::size_t(20));

  CHECK_EQ(model.conditions.size(), std::size_t(53));
  int runtime_bcs = 0;
  int native_cbs = 0;
  int unused = 0;
  int64_t condition_exports = 0;
  for (const auto& row : model.conditions) {
    condition_exports += row.decoded_exports;
    if (row.dispatch == "runtime_bcs") {
      ++runtime_bcs;
      CHECK(row.used);
    } else if (row.dispatch == "native_cbs") {
      ++native_cbs;
      CHECK(row.used);
    } else if (row.dispatch == "unused_no_schema") {
      ++unused;
      CHECK(!row.used);
    } else {
      CHECK(false);
    }
  }
  CHECK_EQ(runtime_bcs, 38);
  CHECK_EQ(native_cbs, 3);
  CHECK_EQ(unused, 12);
  CHECK_EQ(condition_exports, int64_t(367));

  CHECK_EQ(model.scripts.size(), std::size_t(126));
  CHECK_EQ(model.vector_counts.at("total"), int64_t(481));
  CHECK_EQ(model.vector_counts.at("behavioral"), int64_t(48));
  CHECK_EQ(model.vector_counts.at("commands"), int64_t(173));
  CHECK_EQ(model.vector_counts.at("conditions"), int64_t(53));
  CHECK_EQ(model.vector_counts.at("scripts"), int64_t(126));
  CHECK_EQ(model.vector_counts.at("opcode_total"), int64_t(226));
  CHECK_EQ(model.counts.at("commands"), int64_t(173));
  CHECK_EQ(model.counts.at("conditions"), int64_t(53));
  CHECK_EQ(model.counts.at("scripts"), int64_t(126));
  CHECK_EQ(model.counts.at("exports_total"), int64_t(6547));
  CHECK_EQ(model.counts.at("command_exports"), int64_t(6054));
  CHECK_EQ(model.counts.at("condition_exports"), int64_t(367));
  CHECK_EQ(model.counts.at("run_script_exports"), int64_t(153));
  CHECK_EQ(model.counts.at("unresolved_run_script_exports"), int64_t(1));
  CHECK_EQ(model.counts.at("bp_command_exports"), int64_t(17));
  CHECK_EQ(model.behavioral_ids.size(), std::size_t(48));
  CHECK_EQ(std::set<std::string>(model.behavioral_ids.begin(),
                                 model.behavioral_ids.end())
               .size(),
           std::size_t(48));
  CHECK_EQ(model.dangling_script,
           std::string(
               "/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch"));
  CHECK(model.dangling_target.find("CS_EVENT_060_00") != std::string::npos);
  CHECK(model.dangling_export_index == 44);
}

TEST_CASE("event_p17_agent38.golden_corpus_126_rows") {
  Json root;
  REQUIRE(load_json_file(
      source_path("analysis/gameplay/p17_agent38_contract_golden.json"), root));
  GoldenModel model;
  REQUIRE(parse_golden_model(root, model));
  const story::ScriptLibrary& library = real_library();
  REQUIRE(library.size() == 126);
  REQUIRE(library.scripts().size() == 126);
  REQUIRE(model.scripts.size() == 126);

  std::map<std::string, int64_t> command_counts;
  std::map<std::string, int64_t> condition_counts;
  int64_t total_exports = 0;
  int64_t total_commands = 0;
  int64_t total_conditions = 0;
  int64_t total_runs = 0;
  int64_t total_unresolved = 0;
  int64_t total_bp = 0;
  int scripts_with_unresolved = 0;

  for (std::size_t i = 0; i < model.scripts.size(); ++i) {
    const GoldenModel::ScriptRow& row = model.scripts[i];
    const story::Script& script = library.scripts()[i];
    CHECK_EQ(script.asset_path, row.path);
    CHECK_EQ(script.category, row.category);
    int64_t exports = static_cast<int64_t>(script.exports.size());
    int64_t commands = 0;
    int64_t conditions = 0;
    int64_t runs = 0;
    int64_t unresolved = 0;
    int64_t bp = 0;
    for (const story::Export& export_value : script.exports) {
      const std::string& cls = export_value.class_name;
      if (is_command_class(cls)) {
        ++commands;
        ++command_counts[cls];
        if (cls.rfind("BP_ChobiCommand_", 0) == 0) {
          ++bp;
        }
        if (cls == "CBS_Command_RunScript") {
          ++runs;
          const std::string target =
              story::instanced_property_summary(export_value, "Script");
          if (target.empty() || library.find(target) == nullptr) {
            ++unresolved;
            CHECK_EQ(script.asset_path, model.dangling_script);
            CHECK_EQ(static_cast<int64_t>(export_value.export_index),
                     model.dangling_export_index);
            CHECK_EQ(target, model.dangling_target);
          }
        }
      } else if (is_condition_class(cls)) {
        ++conditions;
        ++condition_counts[cls];
      }
    }
    CHECK_EQ(exports, row.exports);
    CHECK_EQ(commands, row.commands);
    CHECK_EQ(conditions, row.conditions);
    CHECK_EQ(runs, row.run_script_exports);
    CHECK_EQ(unresolved, row.unresolved_run_script_exports);
    CHECK_EQ(bp, row.bp_command_exports);
    total_exports += exports;
    total_commands += commands;
    total_conditions += conditions;
    total_runs += runs;
    total_unresolved += unresolved;
    total_bp += bp;
    if (unresolved > 0) {
      ++scripts_with_unresolved;
    }
  }

  CHECK_EQ(total_exports, int64_t(6547));
  CHECK_EQ(total_commands, int64_t(6054));
  CHECK_EQ(total_conditions, int64_t(367));
  CHECK_EQ(total_runs, int64_t(153));
  CHECK_EQ(total_unresolved, int64_t(1));
  CHECK_EQ(total_bp, int64_t(17));
  CHECK_EQ(scripts_with_unresolved, 1);
  CHECK_EQ(command_counts.size(), std::size_t(173));
  CHECK_EQ(condition_counts.size(), std::size_t(41));

  for (const auto& row : model.commands) {
    const auto count_it = command_counts.find(row.cls);
    REQUIRE(count_it != command_counts.end());
    CHECK_EQ(count_it->second, row.decoded_exports);
  }
  for (const auto& row : model.conditions) {
    const auto count_it = condition_counts.find(row.cls);
    if (row.used) {
      REQUIRE(count_it != condition_counts.end());
      CHECK_EQ(count_it->second, row.decoded_exports);
    } else {
      CHECK(count_it == condition_counts.end());
      CHECK_EQ(row.decoded_exports, int64_t(0));
    }
  }
}

TEST_CASE("event_p17_agent38.command_173_dispatch_matrix") {
  Json root;
  REQUIRE(load_json_file(
      source_path("analysis/gameplay/p17_agent38_contract_golden.json"), root));
  GoldenModel model;
  REQUIRE(parse_golden_model(root, model));
  REQUIRE(model.commands.size() == 173);

  story::ScriptLibrary matrix;
  std::vector<std::string> paths;
  paths.reserve(model.commands.size());
  for (const auto& row : model.commands) {
    ScriptBuilder builder;
    const int command_id = builder.add(row.cls);
    const std::string path =
        "/Game/Test/P17Agent38/Matrix/" + row.cls;
    builder.finish(path, {command_id});
    REQUIRE(matrix.add_script(std::move(builder.script)));
    paths.push_back(path);
  }
  REQUIRE(matrix.size() == 173);

  TraceRun run = run_suite(matrix, true, true);
  REQUIRE(parse_jsonl(run.jsonl, run.records));
  REQUIRE(run.result.script_summaries.size() == 173);
  CHECK_EQ(run.result.scripts, 173);
  CHECK_EQ(run.result.finished, 173);
  CHECK_EQ(run.result.faulted, 0);
  CHECK_EQ(run.result.unknown_commands, 0);
  CHECK(run.result.unknown_classes.empty());
  CHECK(run.result.ok);

  std::map<std::string, std::vector<std::pair<std::string, std::string>>>
      command_events;
  for (const Json& record : run.records) {
    if (record_string(record, "type") != "event") {
      continue;
    }
    const std::string cls = record_string(record, "command_class");
    if (cls.empty()) {
      continue;
    }
    command_events[record_string(record, "script")].push_back(
        {record_string(record, "kind"), record_string(record, "category")});
  }

  for (std::size_t i = 0; i < model.commands.size(); ++i) {
    const GoldenModel::CommandRow& row = model.commands[i];
    const er::ScriptTraceSummary& summary = run.result.script_summaries[i];
    CHECK_EQ(summary.asset_path, paths[i]);
    CHECK_EQ(summary.diagnostics >= 0, true);
    if (row.dispatch == "silent_control") {
      CHECK(summary.finished);
      CHECK(!summary.faulted);
      CHECK_EQ(summary.commands_executed, 1);
      CHECK_EQ(summary.unknown_commands, 0);
      CHECK(summary.unknown_classes.empty());
      CHECK(summary.first_error.empty());
      const auto events_it = command_events.find(summary.asset_path);
      if (events_it != command_events.end()) {
        CHECK(events_it->second.empty());
      }
      continue;
    }

    CHECK(summary.finished);
    CHECK(!summary.faulted);
    CHECK_EQ(summary.unknown_commands, 0);
    CHECK(summary.unknown_classes.empty());
    CHECK(summary.first_error.empty());
    CHECK(summary.commands_executed >= 1);
    const auto events_it = command_events.find(summary.asset_path);
    const bool has_events =
        events_it != command_events.end() && !events_it->second.empty();
    CHECK(has_events);
    if (!has_events) {
      continue;
    }
    for (const auto& event : events_it->second) {
      CHECK_EQ(event.first, row.event_kind);
      CHECK_EQ(event.second, row.category);
    }
    CHECK(summary.event_kinds.find(row.event_kind) !=
          summary.event_kinds.end());
  }
}

TEST_CASE("event_p17_agent38.condition_53_class_matrix") {
  Json root;
  REQUIRE(load_json_file(
      source_path("analysis/gameplay/p17_agent38_contract_golden.json"), root));
  GoldenModel model;
  REQUIRE(parse_golden_model(root, model));
  REQUIRE(model.conditions.size() == 53);

  er::RuntimeState state = er::make_runtime_state();
  er::ConditionEvaluator evaluator;
  evaluator.set_state(state);
  story::ConditionContext context;
  context.evaluator = evaluator.callback();

  int runtime_checked = 0;
  int native_checked = 0;
  int unused_checked = 0;

  for (const auto& row : model.conditions) {
    if (row.dispatch == "runtime_bcs") {
      ++runtime_checked;
      const std::optional<bool> direct =
          er::evaluate_runtime_condition(state, row.cls, Json::object());
      CHECK(direct.has_value());

      evaluator.reset_stats();
      story::Export condition;
      condition.class_name = row.cls;
      condition.properties = Json::object();
      std::string error;
      const bool result = story::evaluate_condition(condition, context, &error);
      CHECK(error.empty());
      if (row.cls == "BCS_ChobiCondition_DemoBuild") {
        // Native 0x144d90f80 is a 6-byte jump to the always-false leaf
        // 0x144480680 (32 C0 C3): evaluated by the VM itself, never delegated
        // to the host BCS state evaluator.
        CHECK(!result);
        CHECK_EQ(evaluator.stats().handled, 0);
        CHECK_EQ(evaluator.stats().unhandled, 0);
        CHECK(evaluator.stats().handled_by_class.empty());
        continue;
      }
      (void)result;
      CHECK_EQ(evaluator.stats().handled, 1);
      CHECK_EQ(evaluator.stats().unhandled, 0);
      CHECK(evaluator.stats().handled_by_class.count(row.cls) == 1);
    } else if (row.dispatch == "native_cbs") {
      ++native_checked;
      story::ConditionContext core_context;
      core_context.evaluator = evaluator.callback();
      evaluator.reset_stats();
      story::Export condition;
      condition.class_name = row.cls;
      bool expected = false;
      if (row.cls == "CBS_Condition_ArgBool") {
        condition.properties =
            make_props({{"Key", Json("P17ArgBool")}});
        core_context.set_bool("P17ArgBool", true);
        expected = true;
      } else if (row.cls == "CBS_Condition_ArgInt") {
        condition.properties =
            make_props({{"Key", Json("P17ArgInt")}, {"Value", Json(7)}});
        core_context.set_int("P17ArgInt", 7);
        expected = true;
      } else if (row.cls == "CBS_Condition_ResultIndex") {
        condition.properties = make_props({{"Value", Json(1)}});
        core_context.result_index = 1;
        expected = true;
      } else {
        CHECK(false);
      }
      std::string error;
      const bool result =
          story::evaluate_condition(condition, core_context, &error);
      CHECK(error.empty());
      CHECK_EQ(result, expected);
      CHECK_EQ(evaluator.stats().handled, 0);
      CHECK_EQ(evaluator.stats().unhandled, 0);
    } else if (row.dispatch == "unused_no_schema") {
      ++unused_checked;
      evaluator.reset_stats();
      story::Export condition;
      condition.class_name = row.cls;
      condition.properties = Json::object();
      std::string error;
      const bool result = story::evaluate_condition(condition, context, &error);
      (void)result;
      // Base VM falls through to the generic bool/int lookup and reports
      // "condition int/bool input not set: <class>" for these 12 classes.
      // Recovered condition support must recognize them without that failure.
      CHECK(error.empty());
    } else {
      CHECK(false);
    }
  }

  CHECK_EQ(runtime_checked, 38);
  CHECK_EQ(native_checked, 3);
  CHECK_EQ(unused_checked, 12);
}

TEST_CASE("event_p17_agent38.real_suite_126_execution") {
  Json root;
  REQUIRE(load_json_file(
      source_path("analysis/gameplay/p17_agent38_contract_golden.json"), root));
  GoldenModel model;
  REQUIRE(parse_golden_model(root, model));
  const story::ScriptLibrary& library = real_library();
  REQUIRE(library.size() == 126);
  REQUIRE(model.scripts.size() == 126);

  // Isolated default mode, run twice for determinism.
  TraceRun isolated = run_suite(library, true, false);
  TraceRun isolated_again = run_suite(library, true, false);
  REQUIRE(parse_jsonl(isolated.jsonl, isolated.records));
  REQUIRE(parse_jsonl(isolated_again.jsonl, isolated_again.records));
  CHECK(isolated.jsonl == isolated_again.jsonl);
  CHECK_EQ(isolated.result.records_sha256,
           isolated_again.result.records_sha256);
  CHECK_EQ(isolated.result.suite_trace_hash,
           isolated_again.result.suite_trace_hash);

  CHECK(isolated.result.ok);
  CHECK_EQ(isolated.result.scripts, 126);
  CHECK_EQ(isolated.result.finished, 126);
  CHECK_EQ(isolated.result.faulted, 0);
  CHECK_EQ(isolated.result.unknown_commands, 0);
  CHECK(isolated.result.unknown_classes.empty());
  REQUIRE(isolated.result.script_summaries.size() == 126);
  REQUIRE(!isolated.records.empty());
  CHECK_EQ(record_string(isolated.records.back(), "type"),
           std::string("suite_summary"));
  CHECK_EQ(record_string(isolated.records.back(), "schema"),
           std::string(er::kTraceSchema));

  for (std::size_t i = 0; i < model.scripts.size(); ++i) {
    const GoldenModel::ScriptRow& row = model.scripts[i];
    const er::ScriptTraceSummary& summary =
        isolated.result.script_summaries[i];
    CHECK_EQ(summary.asset_path, row.path);
    CHECK_EQ(summary.category, row.category);
    CHECK(summary.finished);
    CHECK(!summary.faulted);
    CHECK_EQ(summary.unknown_commands, 0);
    CHECK(summary.unknown_classes.empty());
    CHECK_EQ(summary.conditions_unhandled, 0);
  }

  const EventAudit isolated_audit =
      audit_command_events(isolated.records, model);
  CHECK(isolated_audit.command_events > 0);
  CHECK_EQ(isolated_audit.violations, 0);
  CHECK_EQ(isolated_audit.first_violation, std::string());

  // Strict unknown mode: all 126 scripts must finish with zero unknown
  // commands and zero faults under the recovered 173-class dispatch.
  TraceRun strict = run_suite(library, true, true);
  REQUIRE(parse_jsonl(strict.jsonl, strict.records));
  CHECK(strict.result.ok);
  CHECK_EQ(strict.result.scripts, 126);
  CHECK_EQ(strict.result.finished, 126);
  CHECK_EQ(strict.result.faulted, 0);
  CHECK_EQ(strict.result.unknown_commands, 0);
  CHECK(strict.result.unknown_classes.empty());
  CHECK_EQ(strict.jsonl.find("\"strict_unknown_commands\":true") !=
               std::string::npos,
           true);

  // Shared-state mode: same recovered command/route contract, deterministic.
  TraceRun shared = run_suite(library, false, false);
  REQUIRE(parse_jsonl(shared.jsonl, shared.records));
  CHECK(shared.result.ok);
  CHECK_EQ(shared.result.scripts, 126);
  CHECK_EQ(shared.result.finished, 126);
  CHECK_EQ(shared.result.faulted, 0);
  CHECK_EQ(shared.result.unknown_commands, 0);
  CHECK(shared.result.unknown_classes.empty());
  const EventAudit shared_audit =
      audit_command_events(shared.records, model);
  CHECK(shared_audit.command_events > 0);
  CHECK_EQ(shared_audit.violations, 0);
  CHECK_EQ(shared_audit.first_violation, std::string());
}

TEST_CASE("event_p17_agent38.real_dangling_run_script_branch") {
  const story::ScriptLibrary& library = real_library();
  const story::Script* confirm = library.find("CS_Serach_ConfirmFinishSearch");
  REQUIRE(confirm != nullptr);
  REQUIRE(confirm->exports.size() > 44);
  REQUIRE(confirm->exports[44].class_name == "CBS_Command_RunScript");
  REQUIRE(confirm->exports[1].class_name == "BCS_ChobiCommand_PlaySE");

  auto drive_vm = [&](story::ScriptVm& vm, const std::string& path) {
    REQUIRE(vm.start(path));
    for (int i = 0; i < 2000 && !vm.finished() && !vm.faulted(); ++i) {
      switch (vm.status()) {
        case story::VmStatus::Running:
          vm.step(1.0);
          break;
        case story::VmStatus::WaitingTimer:
          vm.step(vm.timer_remaining() > 0.0 ? vm.timer_remaining() : 1.0);
          break;
        case story::VmStatus::WaitingAdvance:
          vm.advance();
          break;
        case story::VmStatus::WaitingChoice:
          vm.choose(1);
          break;
        case story::VmStatus::WaitingExternal:
          vm.resume_external();
          break;
        case story::VmStatus::Idle:
          vm.step(0.0);
          break;
        default:
          break;
      }
    }
  };

  {
    // Export 43 Else -> export 49 Switch. Case 0 (export 20) is guarded by
    // native BCS_ChobiCondition_DemoBuild (0x144d90f80 -> always-false leaf
    // 0x144480680) AND HasKey(KEY_GOLD), so export 44 RunScript ->
    // CS_EVENT_060_00 is a dead branch as shipped: even a permissive host
    // evaluator that answers true for every other BCS predicate cannot enter
    // it. No event or diagnostic for the missing target may appear.
    story::ScriptVm vm(library);
    story::ConditionContext conditions;
    conditions.evaluator = [](const std::string& class_name,
                              const story::Json&) -> std::optional<bool> {
      if (class_name == "BCS_ChobiCondition_DemoBuild") {
        return true;  // must be ignored: native fixed false wins
      }
      if (class_name == "BCS_ChobiCondition_FamInRoom") {
        return false;
      }
      return true;
    };
    vm.set_condition_context(conditions);
    drive_vm(vm, confirm->asset_path);
    CHECK(vm.finished());
    CHECK(!vm.faulted());

    bool reached_missing_target = false;
    for (const story::OutputEvent& event : vm.events()) {
      if (event.kind != "run_script" ||
          event.command_class != "CBS_Command_RunScript") {
        continue;
      }
      const Json* script_path = event.payload.find("script_path");
      if (script_path != nullptr && script_path->is_string() &&
          script_path->as_string().find("CS_EVENT_060_00") !=
              std::string::npos) {
        reached_missing_target = true;
      }
    }
    CHECK(!reached_missing_target);
    for (const std::string& diagnostic : vm.diagnostics()) {
      CHECK(diagnostic.find("the script asset could not be resolved") ==
            std::string::npos);
    }
  }

  {
    // Missing-target handler contract using the real export-44 RunScript
    // properties followed by the real export-1 PlaySE command: the missing
    // target logs the recovered diagnostic, emits run_script resolved=false,
    // pushes no frame, and the containing frame continues to the next command.
    story::Script synthetic;
    synthetic.asset_path = "/Game/Test/CS_DanglingRunScriptMissingTarget";
    synthetic.category = "test";
    story::Export run_script;
    run_script.export_index = 0;
    run_script.name = "CBS_Command_RunScript_0";
    run_script.class_name = "CBS_Command_RunScript";
    run_script.properties = confirm->exports[44].properties;
    run_script.property_types = confirm->exports[44].property_types;
    story::Export play_se;
    play_se.export_index = 1;
    play_se.name = "BCS_ChobiCommand_PlaySE_0";
    play_se.class_name = "BCS_ChobiCommand_PlaySE";
    play_se.properties = confirm->exports[1].properties;
    play_se.property_types = confirm->exports[1].property_types;
    story::Export root;
    root.export_index = 2;
    root.name = "Root";
    root.class_name = "CBS_ScriptAsset";
    Json::Array commands;
    {
      Json::Object ref;
      ref.emplace("package_index", Json(1));
      ref.emplace("name", Json(run_script.name));
      commands.push_back(Json(std::move(ref)));
    }
    {
      Json::Object ref;
      ref.emplace("package_index", Json(2));
      ref.emplace("name", Json(play_se.name));
      commands.push_back(Json(std::move(ref)));
    }
    root.properties = make_props({{"Commands", Json(std::move(commands))}});
    synthetic.exports.push_back(std::move(run_script));
    synthetic.exports.push_back(std::move(play_se));
    synthetic.exports.push_back(std::move(root));
    synthetic.root_export_index = 2;
    synthetic.execution_order = {0, 1};
    synthetic.rebuild_index();

    story::ScriptLibrary synthetic_library;
    REQUIRE(synthetic_library.add_script(std::move(synthetic)));
    story::ScriptVm vm(synthetic_library);
    drive_vm(vm, "/Game/Test/CS_DanglingRunScriptMissingTarget");
    CHECK(vm.finished());
    CHECK(!vm.faulted());

    const story::OutputEvent* missing_event = nullptr;
    const story::OutputEvent* play_event = nullptr;
    for (const story::OutputEvent& event : vm.events()) {
      if (event.kind == "run_script" &&
          event.command_class == "CBS_Command_RunScript") {
        const Json* script_path = event.payload.find("script_path");
        if (script_path != nullptr && script_path->is_string() &&
            script_path->as_string().find("CS_EVENT_060_00") !=
                std::string::npos) {
          missing_event = &event;
          const Json* resolved = event.payload.find("resolved");
          CHECK(resolved != nullptr && resolved->is_bool() &&
                !resolved->as_bool());
          const Json* frame_pushed = event.payload.find("frame_pushed");
          CHECK(frame_pushed != nullptr && frame_pushed->is_bool() &&
                !frame_pushed->as_bool());
        }
      }
      if (event.kind == "play_se") {
        play_event = &event;
      }
    }
    REQUIRE(missing_event != nullptr);
    REQUIRE(play_event != nullptr);
    CHECK(play_event->sequence > missing_event->sequence);

    bool saw_recovered_diagnostic = false;
    bool saw_legacy_diagnostic = false;
    for (const std::string& diagnostic : vm.diagnostics()) {
      if (diagnostic.find("the script asset could not be resolved") !=
          std::string::npos) {
        saw_recovered_diagnostic = true;
      }
      if (diagnostic.find("RunScript target not found") != std::string::npos) {
        saw_legacy_diagnostic = true;
      }
    }
    CHECK(saw_recovered_diagnostic);
    CHECK(!saw_legacy_diagnostic);
  }
}

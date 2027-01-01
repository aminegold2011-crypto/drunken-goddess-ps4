// Independent counterexample probe for fix04 (agent-4 helper):
// RunScript 0x14448eb60 parent-chain checks vs RecoveredVm after Jump.
#include <cstdio>
#include <initializer_list>
#include <string>
#include <utility>
#include <vector>

#include "dg/save/json.hpp"
#include "dg/story/recovered_vm.hpp"
#include "dg/story/script.hpp"

namespace save = dg::save;
namespace story = dg::story;
namespace rv = dg::story::recovered_vm;
using Json = save::Json;

static Json make_prop(const char* name, const char* type, Json value) {
  Json::Object object;
  object["name"] = name;
  object["type"] = type;
  object["value"] = std::move(value);
  return Json(std::move(object));
}
static Json make_export(int index, const char* class_name,
                        Json properties = Json::array()) {
  Json::Object object;
  object["export_index"] = index;
  object["name"] = std::string(class_name) + "_" + std::to_string(index);
  object["class_name"] = class_name;
  object["outer_export_index"] = nullptr;
  object["top_level_order"] = nullptr;
  object["properties"] = std::move(properties);
  return Json(std::move(object));
}
static Json make_export_with_props(int index, const char* class_name,
                                   std::initializer_list<Json> properties) {
  Json::Array array;
  for (const Json& property : properties) array.push_back(property);
  return make_export(index, class_name, Json(std::move(array)));
}
static Json ints(std::initializer_list<int> values) {
  Json::Array array;
  for (int value : values) array.emplace_back(static_cast<int64_t>(value));
  return Json(std::move(array));
}
static Json make_asset(const char* path, int root_index, Json::Array exports,
                       Json order) {
  Json::Object object;
  object["asset_path"] = path;
  object["event_script_category"] = "Test";
  object["root_export_index"] = root_index;
  object["execution_order_export_indices"] = std::move(order);
  object["exports"] = Json(std::move(exports));
  return Json(std::move(object));
}
static story::ScriptLibrary make_library_from_assets(Json::Array assets) {
  Json::Object root;
  root["assets"] = Json(std::move(assets));
  save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_json_text(
          save::dump_json(Json(std::move(root))));
  if (!loaded.ok()) return story::ScriptLibrary();
  return loaded.take();
}
static Json simple_asset(const char* path, Json commands,
                         Json::Array extra_exports = Json::Array()) {
  Json::Array exports;
  Json::Array order;
  Json::Array root_props;
  root_props.push_back(
      make_prop("Commands", "ArrayProperty", std::move(commands)));
  Json fingerprint = Json::object();
  fingerprint.set("CompilerVersion", Json(static_cast<int64_t>(4)));
  root_props.push_back(
      make_prop("Fingerprint", "StructProperty", std::move(fingerprint)));
  exports.push_back(
      make_export(0, "CBS_ScriptAsset", Json(std::move(root_props))));
  order.push_back(Json(static_cast<int64_t>(0)));
  for (Json& extra : extra_exports) {
    const Json* index_value = extra.find("export_index");
    if (index_value != nullptr && index_value->is_integer())
      order.emplace_back(index_value->as_int());
    exports.push_back(std::move(extra));
  }
  return make_asset(path, 0, std::move(exports), Json(std::move(order)));
}
static Json script_ref(const char* target) {
  Json props = Json::object();
  props.set("Path", Json(target));
  Json inner = Json::object();
  inner.set("properties", std::move(props));
  Json outer = Json::object();
  outer.set("instanced_struct", std::move(inner));
  return outer;
}
static Json run_script_export(int index, const char* target) {
  return make_export_with_props(
      index, "CBS_Command_RunScript",
      {make_prop("Script", "StructProperty", script_ref(target))});
}
static Json jump_export(int index, int target_index) {
  Json entry = Json::object();
  entry.set("Section", Json("None"));
  entry.set("Index", Json(target_index));
  Json array = Json::array({std::move(entry)});
  return make_export_with_props(
      index, "CBS_Command_Jump",
      {make_prop("TargetPath", "ArrayProperty", std::move(array))});
}
static std::string join(const std::vector<std::string>& items) {
  std::string out;
  for (const auto& item : items) {
    if (!out.empty()) out += ",";
    out += item;
  }
  return out;
}
static void dump(const char* label, rv::RecoveredVm& vm) {
  std::printf("[%s] ticks=%d status=%s dispatched(%zu)=%s\n", label,
              vm.ticks(), vm.status().c_str(),
              vm.dispatched_commands().size(),
              join(vm.dispatched_commands()).c_str());
  std::printf("[%s] diagnostics(%zu):\n", label, vm.diagnostics().size());
  for (const auto& d : vm.diagnostics()) {
    std::printf("   va=%s reason=%s target=%s\n", d.string_va.c_str(),
                d.reason.c_str(), d.target_asset.c_str());
  }
}

int main() {
  // ---- Scenario 1: Jump inside nested script must not drop caller frame.
  // A: [RunScript B, Comment]; B: [Comment, Jump->Comment].
  {
    Json::Array assets;
    assets.push_back(simple_asset(
        "/Game/Test/CS_CE_A", ints({1, 2}),
        Json::Array{run_script_export(1, "/Game/Test/CS_CE_B"),
                    make_export(2, "CBS_Command_Comment")}));
    assets.push_back(simple_asset(
        "/Game/Test/CS_CE_B", ints({1, 2, 3}),
        Json::Array{make_export(1, "CBS_Command_Comment"), jump_export(2, 3),
                    make_export(3, "CBS_Command_Comment")}));
    const story::ScriptLibrary lib = make_library_from_assets(std::move(assets));
    std::printf("lib.size=%zu\n", lib.size());
    rv::RecoveredVm vm(lib, {});
    std::string status = vm.start("/Game/Test/CS_CE_A");
    dump("S1-chain-dropped", vm);
    // Expected (original): 6 commands: RunScript, Comment(B), Jump,
    // Comment(B target), Comment(A after). Actual port: 5 (A after lost).
    std::printf("S1 status=%s\n", status.c_str());
  }
  // ---- Scenario 2: origin recursion check after Jump in nested script.
  // A: [RunScript B, Comment]; B: [Jump->RunScript A, Comment, RunScript A].
  {
    Json::Array assets;
    assets.push_back(simple_asset(
        "/Game/Test/CS_CE2_A", ints({1, 2}),
        Json::Array{run_script_export(1, "/Game/Test/CS_CE2_B"),
                    make_export(2, "CBS_Command_Comment")}));
    assets.push_back(simple_asset(
        "/Game/Test/CS_CE2_B", ints({1, 2, 3}),
        Json::Array{jump_export(1, 3), make_export(2, "CBS_Command_Comment"),
                    run_script_export(3, "/Game/Test/CS_CE2_A")}));
    const story::ScriptLibrary lib = make_library_from_assets(std::move(assets));
    rv::RecoveredVm vm(lib, {});
    std::string status = vm.start("/Game/Test/CS_CE2_A");
    dump("S2-origin-after-jump", vm);
    std::printf("S2 status=%s\n", status.c_str());
  }
  // ---- Scenario 3: depth limit must still count the active RunScript A->B
  // after B jumps. limit=1 (R_A active => B's RunScript C must be rejected).
  {
    Json::Array assets;
    assets.push_back(simple_asset(
        "/Game/Test/CS_CE3_A", ints({1}),
        Json::Array{run_script_export(1, "/Game/Test/CS_CE3_B")}));
    assets.push_back(simple_asset(
        "/Game/Test/CS_CE3_B", ints({1, 2, 3}),
        Json::Array{jump_export(1, 3), make_export(2, "CBS_Command_Comment"),
                    run_script_export(3, "/Game/Test/CS_CE3_C")}));
    assets.push_back(simple_asset("/Game/Test/CS_CE3_C", ints({1}),
                                  Json::Array{make_export(
                                      1, "CBS_Command_Comment")}));
    const story::ScriptLibrary lib = make_library_from_assets(std::move(assets));
    rv::VmConfig config;
    config.nested_script_depth_limit = 1;
    rv::RecoveredVm vm(lib, config);
    std::string status = vm.start("/Game/Test/CS_CE3_A");
    dump("S3-depth-after-jump", vm);
    std::printf("S3 status=%s\n", status.c_str());
  }
  return 0;
}

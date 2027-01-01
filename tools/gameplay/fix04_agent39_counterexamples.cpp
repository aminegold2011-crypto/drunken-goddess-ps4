// Standalone public-API counterexamples for task fix04 (helper agent-39).
//
// These checks are written independently of the owner's test suite and assert
// the original-executable behaviors established by
// tools/gameplay/probe_fix04_agent39.py:
//
//   P02C-01 cond_array 0x1444afbb0: every entry is evaluated (no early exit);
//            empty array returns false.
//   P02C-02 switch_case_match 0x14448e290: out=1 init; per-slot generation /
//            state(3,4) guard AFTER cond_wrap and before false handling; abort
//            returns ret=0 and leaves out=true; empty conditions returns
//            (1,true) with no guard.
//   P02C-05 Wait 0x14448f1f0 + wait_helper 0x144486710: float32 Seconds, wait
//            flag, aborted context forces delay 0, null timer manager path
//            allocates + clamps negative delay to 0, manager path keeps
//            negative delay.
//   P02C-06 Jump 0x14448e4d0 / jump_register 0x14448aa80 / jump_handler
//            0x144488c50: forward relocation, out-of-range fallthrough, guard
//            rejection after completion, pending target cleared.
//   P02C-07 Random 0x14448e6b0: float32 roll reaches 1.0 at r=32767 and selects
//            the trailing tiny positive weight via fallback; null candidate has
//            weight 0; rand() is drawn exactly once BEFORE validation even when
//            the roll fails (empty/all-zero lists).
//   P02C-07b CBS_Condition_Random 0x14448f6a0: strict float32 prob > roll, so
//            Probability=1.0 at r=32767 is false and 0.5 at r=16384 is false.
//   P02C-08 RunScript 0x14448eb60: default depth limit 8 (cooked
//            MaxNestedScriptDepth), allow 7 / reject 8 boundary, negative limit
//            clamped to 0, not-compiled and recursion diagnostics with exact
//            message VA; 0x14448e030 is NOT CallFunction (see probe script).
//   P02C-09 CallFunction 0x14448da90: returns false (AL=0), records
//            last_call_function_result, env hook function_found=false path.
//
// Build (MinGW g++ 14.2 or any C++17 compiler) against the target tree:
//   g++ -std=c++17 -O0 -I<TREE>/src/story/include -I<TREE>/src/save/include \
//       fix04_agent39_counterexamples.cpp \
//       <TREE>/src/story/src/{command_table,script,recovered_vm,
//           recovered_core_handlers,recovered_cbs_control,
//           recovered_bcs_handlers,recovered_bcs_state_handlers,
//           recovered_condition_classes}.cpp \
//       <TREE>/src/save/src/json.cpp -o fix04_agent39_counterexamples.exe
//
// On the pre-fix baseline (a520f1f1) this file does not compile because the
// public API it exercises (wait_aborted/wait_delay_seconds fields,
// wait_timer_manager_available, rand_source, script_compile_state,
// call_function_env, jump_register, last_call_function_result,
// nested_script_depth_limit default 8) is missing; on fixed trees it builds
// and prints PASS/FAIL per section and exits 0 iff all checks pass.
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <iostream>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/save/json.hpp"
#include "dg/story/recovered_vm.hpp"
#include "dg/story/script.hpp"

namespace {

namespace save = dg::save;
namespace story = dg::story;
namespace rv = dg::story::recovered_vm;
using Json = save::Json;

int g_checks = 0;
int g_failures = 0;
const char* g_section = "";

void section(const char* name) {
  if (g_section[0] != '\0') {
    std::cout << "  -> " << g_section << " done\n";
  }
  g_section = name;
  std::cout << "[" << name << "]\n";
}

void check(bool condition, const char* expression, int line) {
  ++g_checks;
  if (!condition) {
    ++g_failures;
    std::cerr << "FAIL line " << line << " (" << g_section << "): "
              << expression << "\n";
  }
}

#define CHECK(expr) check((expr), #expr, __LINE__)

template <typename A, typename B>
void check_eq(const A& actual, const B& expected, const char* a_text,
              const char* b_text, int line) {
  ++g_checks;
  if (!(actual == expected)) {
    ++g_failures;
    std::cerr << "FAIL line " << line << " (" << g_section << "): "
              << a_text << " == " << b_text << " (actual=" << actual
              << " expected=" << expected << ")\n";
  }
}

#define CHECK_EQ(a, b) check_eq((a), (b), #a, #b, __LINE__)

// ------------------------------------------------------------ JSON builders
Json make_prop(const char* name, const char* type, Json value) {
  Json::Object object;
  object["name"] = name;
  object["type"] = type;
  object["value"] = std::move(value);
  return Json(std::move(object));
}

Json make_export_values(int index, const char* class_name,
                        Json::Array properties) {
  Json::Object object;
  object["export_index"] = index;
  object["name"] = std::string(class_name) + "_" + std::to_string(index);
  object["class_name"] = class_name;
  object["outer_export_index"] = nullptr;
  object["top_level_order"] = nullptr;
  object["properties"] = Json(std::move(properties));
  return Json(std::move(object));
}

Json make_export(int index, const char* class_name) {
  return make_export_values(index, class_name, {});
}

Json ints(std::initializer_list<int> values) {
  Json::Array array;
  for (int value : values) {
    array.emplace_back(static_cast<int64_t>(value));
  }
  return Json(std::move(array));
}

Json make_asset(const char* path, int root_index, Json exports,
                Json order) {
  Json::Object object;
  object["asset_path"] = path;
  object["event_script_category"] = "Test";
  object["root_export_index"] = root_index;
  object["execution_order_export_indices"] = std::move(order);
  object["exports"] = std::move(exports);
  return Json(std::move(object));
}

story::ScriptLibrary make_library_from_assets(Json::Array assets) {
  Json::Object root;
  root["assets"] = Json(std::move(assets));
  save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_json_text(
          save::dump_json(Json(std::move(root))));
  if (!loaded.ok()) {
    std::cerr << "FAIL: library load error: " << loaded.error().message
              << "\n";
    ++g_failures;
    return story::ScriptLibrary();
  }
  return loaded.take();
}

story::ScriptLibrary make_library(Json asset) {
  Json::Array assets;
  assets.push_back(std::move(asset));
  return make_library_from_assets(std::move(assets));
}

Json simple_asset(const char* path, Json commands,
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
      make_export_values(0, "CBS_ScriptAsset", std::move(root_props)));
  order.push_back(Json(static_cast<int64_t>(0)));
  for (Json& extra : extra_exports) {
    const Json* index_value = extra.find("export_index");
    if (index_value != nullptr && index_value->is_integer()) {
      order.emplace_back(index_value->as_int());
    }
    exports.push_back(std::move(extra));
  }
  return make_asset(path, 0, std::move(exports), Json(std::move(order)));
}

Json script_ref(const char* path) {
  Json path_properties = Json::object();
  path_properties.set("Path", Json(path));
  Json instanced = Json::object();
  instanced.set("properties", std::move(path_properties));
  Json value = Json::object();
  value.set("instanced_struct", std::move(instanced));
  return value;
}

Json run_script_asset(const char* asset_path, const char* target_path) {
  return simple_asset(
      asset_path, ints({1}),
      Json::Array{make_export_values(
          1, "CBS_Command_RunScript",
          {make_prop("Script", "StructProperty", script_ref(target_path))})});
}

const story::Export* find_export(const story::ScriptLibrary& library,
                                 const char* asset_path, int export_index) {
  const story::Script* script = library.find(asset_path);
  return script != nullptr ? script->find_export(export_index) : nullptr;
}

rv::RuntimeCommand make_command(const story::ScriptLibrary& library,
                                const char* asset_path, int export_index) {
  const story::Export* export_value =
      find_export(library, asset_path, export_index);
  rv::RuntimeCommand cmd;
  cmd.asset_path = asset_path;
  cmd.export_index = export_index;
  cmd.export_value = export_value;
  cmd.class_name = export_value != nullptr ? export_value->class_name : "";
  return cmd;
}

// ----------------------------------------------------------- condition lib
constexpr const char* kCondPath = "/Game/Test/FIX04_Cond";

story::ScriptLibrary make_condition_library() {
  Json::Array exports;
  exports.push_back(make_export_values(
      0, "CBS_ScriptAsset",
      {make_prop("Commands", "ArrayProperty", ints({9})),
       make_prop("Fingerprint", "StructProperty", Json::object())}));
  exports.push_back(make_export_values(
      1, "CBS_Condition_Bool",
      {make_prop("Value", "BoolProperty", Json(true))}));
  exports.push_back(make_export_values(
      2, "CBS_Condition_Bool",
      {make_prop("Value", "BoolProperty", Json(true))}));
  exports.push_back(make_export_values(
      3, "CBS_Condition_Bool",
      {make_prop("Value", "BoolProperty", Json(false))}));
  // Case 4: empty Conditions.
  exports.push_back(make_export_values(
      4, "CBS_Command_Case",
      {make_prop("Conditions", "ArrayProperty", ints({}))}));
  // Case 5: [true, true].
  exports.push_back(make_export_values(
      5, "CBS_Command_Case",
      {make_prop("Conditions", "ArrayProperty", ints({1, 2}))}));
  // Case 6: [true, false].
  exports.push_back(make_export_values(
      6, "CBS_Command_Case",
      {make_prop("Conditions", "ArrayProperty", ints({1, 3}))}));
  // Case 7: [true, false, true] (third slot must not be evaluated).
  exports.push_back(make_export_values(
      7, "CBS_Command_Case",
      {make_prop("Conditions", "ArrayProperty", ints({1, 3, 2}))}));
  // Case 8: [false, true] (second slot must not be evaluated).
  exports.push_back(make_export_values(
      8, "CBS_Command_Case",
      {make_prop("Conditions", "ArrayProperty", ints({3, 1}))}));
  // Export 9: root command so start() can bring the VM to Stopped.
  exports.push_back(make_export(9, "CBS_Command_Comment"));
  return make_library(make_asset(kCondPath, 0, std::move(exports),
                                 ints({0, 9})));
}

// --------------------------------------------------------------- P02C-01/02
void test_cond_array() {
  section("P02C-01 cond_array");
  const story::ScriptLibrary lib = make_condition_library();
  CHECK_EQ(lib.size(), std::size_t(1));
  rv::RecoveredVm vm(lib, {});

  CHECK(!vm.cond_array(kCondPath, {}));
  CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(0));

  CHECK(vm.cond_array(kCondPath, {1, 2}));
  CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(2));

  // False first entry: both remaining entries still evaluate.
  CHECK(!vm.cond_array(kCondPath, {3, 1, 2}));
  CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(5));

  // True, true, false: all three evaluated.
  CHECK(!vm.cond_array(kCondPath, {1, 2, 3}));
  CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(8));
}

void test_switch_case_match() {
  section("P02C-02 switch_case_match");
  {
    const story::ScriptLibrary lib = make_condition_library();
    rv::RecoveredVm vm(lib, {});
    const rv::SwitchMatchResult empty = vm.switch_case_match(kCondPath, 4);
    CHECK_EQ(empty.ret, 1);
    CHECK(empty.matched);
    CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(0));

    const rv::SwitchMatchResult all_true = vm.switch_case_match(kCondPath, 5);
    CHECK_EQ(all_true.ret, 1);
    CHECK(all_true.matched);
    CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(2));

    const rv::SwitchMatchResult one_false =
        vm.switch_case_match(kCondPath, 6);
    CHECK_EQ(one_false.ret, 1);
    CHECK(!one_false.matched);
    CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(4));

    // [true, false, true]: stops at the false slot (2 evals, not 3).
    const rv::SwitchMatchResult third_not_evaluated =
        vm.switch_case_match(kCondPath, 7);
    CHECK_EQ(third_not_evaluated.ret, 1);
    CHECK(!third_not_evaluated.matched);
    CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(6));

    // [false, true]: stops at first false (1 eval, not 2).
    const rv::SwitchMatchResult first_false =
        vm.switch_case_match(kCondPath, 8);
    CHECK_EQ(first_false.ret, 1);
    CHECK(!first_false.matched);
    CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(7));
  }
  // Stopped state: guard runs AFTER cond_wrap and BEFORE the false branch.
  {
    const story::ScriptLibrary lib = make_condition_library();
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start(kCondPath), std::string("stopped"));
    CHECK(vm.state() == rv::VmState::Stopped);
    const std::size_t before = vm.dispatched_conditions().size();
    const rv::SwitchMatchResult aborted = vm.switch_case_match(kCondPath, 6);
    CHECK_EQ(aborted.ret, 0);
    CHECK(aborted.matched);  // out byte untouched at 1
    CHECK_EQ(vm.dispatched_conditions().size(), before + 1);
    // Empty conditions jumps straight to ret=1 without a guard check.
    const rv::SwitchMatchResult empty = vm.switch_case_match(kCondPath, 4);
    CHECK_EQ(empty.ret, 1);
    CHECK(empty.matched);
    CHECK_EQ(vm.dispatched_conditions().size(), before + 1);
  }
  // Generation bump inside condition evaluation (abort) -> ret=0, matched=1.
  {
    Json::Array assets;
    assets.push_back(make_asset(
        kCondPath, 0,
        Json::array({
            make_export(0, "CBS_ScriptAsset"),
            make_export_values(
                1, "CBS_Condition_Bool",
                {make_prop("Value", "BoolProperty", Json(true))}),
            make_export_values(
                2, "CBS_Command_Case",
                {make_prop("Conditions", "ArrayProperty", ints({1, 2}))}),
        }),
        ints({0})));
    assets.push_back(simple_asset(
        "/Game/Test/FIX04_Park", ints({1}),
        Json::Array{make_export_values(
            1, "CBS_Command_Wait",
            {make_prop("Seconds", "FloatProperty", Json(1.0))})}));
    const story::ScriptLibrary combined =
        make_library_from_assets(std::move(assets));
    CHECK_EQ(combined.size(), std::size_t(2));
    rv::VmConfig park_config;
    park_config.auto_resume = false;
    park_config.condition_resolver =
        [](std::string_view, const story::Export&, rv::RecoveredVm& vmo)
        -> std::optional<bool> {
      vmo.abort();
      return true;
    };
    rv::RecoveredVm logged(combined, park_config);
    CHECK_EQ(logged.start("/Game/Test/FIX04_Park"), std::string("stopped"));
    CHECK(logged.state() == rv::VmState::Waiting);
    const int before_gen = logged.generation();
    const std::size_t before_cond = logged.dispatched_conditions().size();
    const rv::SwitchMatchResult guarded =
        logged.switch_case_match(kCondPath, 2);
    CHECK_EQ(guarded.ret, 0);
    CHECK(guarded.matched);
    CHECK_EQ(logged.dispatched_conditions().size(), before_cond + 1);
    CHECK_EQ(logged.generation(), before_gen + 1);
    CHECK(logged.state() == rv::VmState::Stopped);
  }
}

// ----------------------------------------------------------------- P02C-05
void test_wait() {
  section("P02C-05 Wait");
  const story::ScriptLibrary lib = make_library(simple_asset(
      "/Game/Test/FIX04_Wait", ints({1, 2}),
      Json::Array{
          make_export_values(
              1, "CBS_Command_Wait",
              {make_prop("Seconds", "FloatProperty", Json(0.1))}),
          make_export_values(
              2, "CBS_Command_Wait",
              {make_prop("Seconds", "FloatProperty", Json(-3.0))})}));
  CHECK_EQ(lib.size(), std::size_t(1));
  const float f01 = static_cast<float>(0.1);
  CHECK(f01 != 0.1);  // float32 truncation observable
  {
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/FIX04_Wait"), std::string("stopped"));
    const auto& cmds = vm.commands();
    CHECK_EQ(cmds.size(), std::size_t(2));
    CHECK_EQ(cmds[0].wait_flag, 1);
    CHECK_EQ(cmds[0].wait_seconds, f01);
    CHECK_EQ(cmds[0].wait_delay_seconds, f01);
    CHECK(!cmds[0].wait_aborted);
    CHECK(!cmds[0].wait_timer_allocated);
    CHECK(cmds[0].wait_callback_registered);
    // Manager path stores negative delay unchanged (0x144485fc0 branch).
    CHECK_EQ(cmds[1].wait_seconds, -3.0f);
    CHECK_EQ(cmds[1].wait_delay_seconds, -3.0f);
    CHECK(!cmds[1].wait_aborted);
    CHECK(!cmds[1].wait_timer_allocated);
    CHECK(cmds[1].wait_callback_registered);
  }
  // Null timer manager fallback allocates 0x28 closure and clamps to >= 0.
  {
    rv::VmConfig config;
    config.wait_timer_manager_available = false;
    rv::RecoveredVm vm(lib, config);
    CHECK_EQ(vm.start("/Game/Test/FIX04_Wait"), std::string("stopped"));
    const auto& cmds = vm.commands();
    CHECK_EQ(cmds[0].wait_delay_seconds, f01);
    CHECK(!cmds[0].wait_aborted);
    CHECK(cmds[0].wait_timer_allocated);
    CHECK(cmds[0].wait_callback_registered);
    CHECK_EQ(cmds[1].wait_seconds, -3.0f);
    CHECK_EQ(cmds[1].wait_delay_seconds, 0.0f);
    CHECK(!cmds[1].wait_aborted);
    CHECK(cmds[1].wait_timer_allocated);
    CHECK(cmds[1].wait_callback_registered);
  }
  // Aborting context (ctx+0x135) forces delay 0 and keeps wait_seconds.
  {
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/MISSING_ASSET"), std::string("error"));
    CHECK(vm.state() == rv::VmState::Aborting);
    rv::RuntimeCommand cmd = make_command(lib, "/Game/Test/FIX04_Wait", 1);
    cmd.generation = vm.generation();
    cmd.sequence = vm.sequence();
    CHECK(vm.execute_command(cmd));
    CHECK_EQ(cmd.wait_flag, 1);
    CHECK_EQ(cmd.wait_seconds, f01);
    CHECK(cmd.wait_aborted);
    CHECK_EQ(cmd.wait_delay_seconds, 0.0f);
    CHECK(!cmd.wait_timer_allocated);
    CHECK(cmd.wait_callback_registered);
  }
}

// ----------------------------------------------------------------- P02C-07
Json weight_export(int index, double weight) {
  return make_export_values(
      index, "CBS_Command_Weight",
      {make_prop("Weight", "FloatProperty", Json(weight)),
       make_prop("Commands", "ArrayProperty", ints({}))});
}

void test_random() {
  section("P02C-07 Random");
  // r=32767 -> float32 roll == 1.0f; two candidates [1.0, 1e-10] select the
  // trailing tiny positive weight via the last-positive fallback.
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/FIX04_RandRoll", ints({1}),
        Json::Array{
            make_export_values(
                1, "CBS_Command_Random",
                {make_prop("Candidates", "ArrayProperty", ints({2, 3}))}),
            weight_export(2, 1.0), weight_export(3, 1e-10)}));
    int draws = 0;
    rv::VmConfig config;
    config.rand_source = [&draws]() {
      ++draws;
      return 32767;
    };
    rv::RecoveredVm vm(lib, config);
    CHECK_EQ(vm.start("/Game/Test/FIX04_RandRoll"),
             std::string("stopped"));
    CHECK_EQ(draws, 1);
    // Pool: Random command plus the selected Weight candidate command.
    CHECK(vm.commands().size() >= std::size_t(1));
    CHECK(vm.commands()[0].selected_candidate == std::vector<int>({3}));
  }
  // Failing random (all weights <= 0) still consumes exactly one rand() draw.
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/FIX04_RandFail", ints({1}),
        Json::Array{
            make_export_values(
                1, "CBS_Command_Random",
                {make_prop("Candidates", "ArrayProperty", ints({2, 3}))}),
            weight_export(2, 0.0), weight_export(3, -1.0)}));
    int draws = 0;
    rv::VmConfig config;
    config.rand_source = [&draws]() {
      ++draws;
      return 0;
    };
    rv::RecoveredVm vm(lib, config);
    vm.start("/Game/Test/FIX04_RandFail");
    CHECK_EQ(draws, 1);
    CHECK_EQ(vm.commands().size(), std::size_t(1));
    CHECK(vm.commands()[0].selected_candidate.empty());
    CHECK(!vm.has_error());
  }
  // Empty candidate list still consumes one rand() draw before validation.
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/FIX04_RandEmpty", ints({1}),
        Json::Array{make_export_values(
            1, "CBS_Command_Random",
            {make_prop("Candidates", "ArrayProperty", ints({}))})}));
    int draws = 0;
    rv::VmConfig config;
    config.rand_source = [&draws]() {
      ++draws;
      return 0;
    };
    rv::RecoveredVm vm(lib, config);
    vm.start("/Game/Test/FIX04_RandEmpty");
    CHECK_EQ(draws, 1);
    CHECK_EQ(vm.commands().size(), std::size_t(1));
    CHECK(vm.commands()[0].selected_candidate.empty());
  }
  // Null candidate (missing export index 900) has float32 weight 0.0f and is
  // skipped without error; first positive weight is selected at roll 0.
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/FIX04_RandNull", ints({1}),
        Json::Array{
            make_export_values(
                1, "CBS_Command_Random",
                {make_prop("Candidates", "ArrayProperty",
                           ints({900, 2, 3}))}),
            weight_export(2, 0.5), weight_export(3, 1.5)}));
    int draws = 0;
    rv::VmConfig config;
    config.rand_source = [&draws]() {
      ++draws;
      return 0;
    };
    rv::RecoveredVm vm(lib, config);
    CHECK_EQ(vm.start("/Game/Test/FIX04_RandNull"), std::string("stopped"));
    CHECK_EQ(draws, 1);
    CHECK(vm.commands().size() >= std::size_t(1));
    CHECK(vm.commands()[0].selected_candidate == std::vector<int>({2}));
    CHECK(!vm.has_error());
  }
  // Only a null candidate: total 0 fails, still one draw, no error.
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/FIX04_RandNullOnly", ints({1}),
        Json::Array{make_export_values(
            1, "CBS_Command_Random",
            {make_prop("Candidates", "ArrayProperty", ints({900}))})}));
    int draws = 0;
    rv::VmConfig config;
    config.rand_source = [&draws]() {
      ++draws;
      return 0;
    };
    rv::RecoveredVm vm(lib, config);
    vm.start("/Game/Test/FIX04_RandNullOnly");
    CHECK_EQ(draws, 1);
    CHECK(vm.commands()[0].selected_candidate.empty());
    CHECK(!vm.has_error());
  }
}

// ---------------------------------------------------------------- P02C-07b
void test_condition_random() {
  section("P02C-07b CBS_Condition_Random");
  const story::ScriptLibrary lib = make_library(make_asset(
      "/Game/Test/FIX04_CondRand", 0,
      Json::array({
          make_export(0, "CBS_ScriptAsset"),
          make_export_values(
              1, "CBS_Condition_Random",
              {make_prop("Probability", "FloatProperty", Json(1.0))}),
          make_export_values(
              2, "CBS_Condition_Random",
              {make_prop("Probability", "FloatProperty", Json(0.5))}),
          make_export_values(
              3, "CBS_Condition_Random",
              {make_prop("Probability", "FloatProperty", Json(0.5))}),
      }),
      ints({0})));
  CHECK_EQ(lib.size(), std::size_t(1));
  int draw = 32767;
  rv::VmConfig config;
  config.rand_source = [&draw]() { return draw; };
  rv::RecoveredVm vm(lib, config);
  // roll(32767) == 1.0f, strict 1.0 > 1.0 is false.
  CHECK(!vm.evaluate_condition_export("/Game/Test/FIX04_CondRand", 1).value);
  // roll(16384) == 0.5000152587890625 > 0.5 -> false.
  draw = 16384;
  CHECK(!vm.evaluate_condition_export("/Game/Test/FIX04_CondRand", 2).value);
  // roll(0) == 0.0f -> 0.5 > 0 true.
  draw = 0;
  CHECK(vm.evaluate_condition_export("/Game/Test/FIX04_CondRand", 3).value);
}

// ----------------------------------------------------------------- P02C-08
story::ScriptLibrary make_chain_library() {
  Json::Array assets;
  for (int i = 0; i < 9; ++i) {
    const std::string path =
        "/Game/Test/FIX04_Chain_" + std::to_string(i);
    const std::string next =
        "/Game/Test/FIX04_Chain_" + std::to_string(i + 1);
    assets.push_back(run_script_asset(path.c_str(),
                                      (next + ".FIX04_Chain_" +
                                       std::to_string(i + 1)).c_str()));
  }
  assets.push_back(simple_asset(
      "/Game/Test/FIX04_Chain_9", ints({1}),
      Json::Array{make_export(1, "CBS_Command_Comment")}));
  return make_library_from_assets(std::move(assets));
}

void test_run_script() {
  section("P02C-08 RunScript");
  const story::ScriptLibrary chain = make_chain_library();
  CHECK_EQ(chain.size(), std::size_t(10));
  CHECK_EQ(rv::VmConfig{}.nested_script_depth_limit, 8);
  // Default limit 8: S0..S7 push S8; S8 cannot push S9 (nested depth 8).
  {
    rv::RecoveredVm vm(chain, {});
    CHECK_EQ(vm.start("/Game/Test/FIX04_Chain_0"),
             std::string("stopped"));
    CHECK_EQ(vm.diagnostics().size(), std::size_t(1));
    const rv::Diagnostic& d = vm.diagnostics()[0];
    CHECK_EQ(d.reason,
             std::string("the nested script depth limit of 8 was reached"));
    CHECK_EQ(d.string_va, std::string("0x14756c4a0"));
    CHECK_EQ(d.target_asset, std::string("/Game/Test/FIX04_Chain_9"));
    CHECK(!d.frame_pushed);
    // S9 comment never dispatched; S8 RunScript did dispatch.
    bool saw_chain9 = false;
    for (const auto& c : vm.commands()) {
      if (c.asset_path == "/Game/Test/FIX04_Chain_9") saw_chain9 = true;
    }
    CHECK(!saw_chain9);
  }
  // Limit 9 allows the same 9-deep chain to finish at S9.
  {
    rv::VmConfig config;
    config.nested_script_depth_limit = 9;
    rv::RecoveredVm vm(chain, config);
    CHECK_EQ(vm.start("/Game/Test/FIX04_Chain_0"),
             std::string("stopped"));
    CHECK(vm.diagnostics().empty());
    CHECK(!vm.has_error());
    bool saw_chain9_comment = false;
    for (const auto& c : vm.commands()) {
      if (c.asset_path == "/Game/Test/FIX04_Chain_9" &&
          c.class_name == "CBS_Command_Comment") {
        saw_chain9_comment = true;
      }
    }
    CHECK(saw_chain9_comment);
  }
  // Negative limit is clamped to 0 (cmovs r8d,r12d) -> reject at depth 0.
  {
    rv::VmConfig config;
    config.nested_script_depth_limit = -5;
    rv::RecoveredVm vm(chain, config);
    vm.start("/Game/Test/FIX04_Chain_0");
    CHECK_EQ(vm.diagnostics().size(), std::size_t(1));
    CHECK_EQ(vm.diagnostics()[0].reason,
             std::string("the nested script depth limit of 0 was reached"));
    CHECK_EQ(vm.diagnostics()[0].string_va,
             std::string("0x14756c4a0"));
  }
  // Not-compiled states -> exact message/VA; target not entered.
  for (int state : {0, -1, 2}) {
    rv::VmConfig config;
    config.script_compile_state = [state](std::string_view) { return state; };
    rv::RecoveredVm vm(chain, config);
    vm.start("/Game/Test/FIX04_Chain_0");
    CHECK_EQ(vm.diagnostics().size(), std::size_t(1));
    const std::string expected =
        std::string("the target script is not compiled: ") +
        (state <= 0 ? "The script has never been compiled"
                    : "The compiled command cache is stale");
    CHECK_EQ(vm.diagnostics()[0].reason, expected);
    CHECK_EQ(vm.diagnostics()[0].string_va,
             std::string("0x14756c360"));
    bool entered_chain1 = false;
    for (const auto& c : vm.commands()) {
      if (c.asset_path == "/Game/Test/FIX04_Chain_1") entered_chain1 = true;
    }
    CHECK(!entered_chain1);
  }
  // Recursion messages: origin=self 0x14756c430; further-up 0x14756c3b0.
  {
    const story::ScriptLibrary self = make_library(run_script_asset(
        "/Game/Test/FIX04_Self", "/Game/Test/FIX04_Self.FIX04_Self"));
    rv::RecoveredVm vm(self, {});
    vm.start("/Game/Test/FIX04_Self");
    CHECK_EQ(vm.diagnostics().size(), std::size_t(1));
    CHECK_EQ(vm.diagnostics()[0].reason,
             std::string("the target script is the one that started this run"));
    CHECK_EQ(vm.diagnostics()[0].string_va,
             std::string("0x14756c430"));
  }
  {
    Json::Array assets;
    assets.push_back(run_script_asset("/Game/Test/FIX04_RA",
                                      "/Game/Test/FIX04_RB"));
    assets.push_back(run_script_asset("/Game/Test/FIX04_RB",
                                      "/Game/Test/FIX04_RC"));
    // C targets B again: B is chain[1], not chain[0].
    assets.push_back(run_script_asset("/Game/Test/FIX04_RC",
                                      "/Game/Test/FIX04_RB"));
    const story::ScriptLibrary lib =
        make_library_from_assets(std::move(assets));
    rv::RecoveredVm vm(lib, {});
    vm.start("/Game/Test/FIX04_RA");
    bool found_further_up = false;
    for (const auto& d : vm.diagnostics()) {
      if (d.reason ==
              "the target script is already running further up the call "
              "chain" &&
          d.string_va == "0x14756c3b0") {
        found_further_up = true;
      }
    }
    CHECK(found_further_up);
  }
}

// ----------------------------------------------------------------- P02C-09
void test_call_function() {
  section("P02C-09 CallFunction");
  const story::ScriptLibrary lib = make_library(simple_asset(
      "/Game/Test/FIX04_Call", ints({1}),
      Json::Array{make_export_values(
          1, "CBS_Command_CallFunction",
          {make_prop("FunctionName", "NameProperty", Json("DoThing")),
           make_prop("Args", "ArrayProperty", ints({}))})}));
  const story::ScriptLibrary args_lib = make_library(simple_asset(
      "/Game/Test/FIX04_CallArgs", ints({1}),
      Json::Array{make_export_values(
          1, "CBS_Command_CallFunction",
          {make_prop("FunctionName", "NameProperty", Json("DoThing")),
           make_prop("Args", "ArrayProperty", ints({1, 2, 3}))})}));
  CHECK_EQ(lib.size(), std::size_t(1));
  CHECK_EQ(args_lib.size(), std::size_t(1));
  {
    // Default host env supplies a zero-parameter UFunction named DoThing;
    // zero Args match the parameter count and ProcessEvent runs.
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/FIX04_Call"), std::string("stopped"));
    const story::recovered::CallFunctionResult& result =
        vm.last_call_function_result();
    CHECK_EQ(result.execute_return, 0);
    CHECK_EQ(result.function_name, std::string("DoThing"));
    CHECK(result.function_name_nonzero);
    CHECK_EQ(result.arg_count, 0);
    CHECK(result.param_count_match);
    CHECK(result.process_event_invoked);
    CHECK_EQ(vm.commands().size(), std::size_t(1));
    CHECK_EQ(vm.commands()[0].finished, 1);
  }
  {
    // Three Args against a zero-parameter UFunction fail the recovered
    // parameter-count check (0x14448dc..) so ProcessEvent is not invoked;
    // the handler still returns AL=0 and post_exec completes the command.
    rv::RecoveredVm vm(args_lib, {});
    CHECK_EQ(vm.start("/Game/Test/FIX04_CallArgs"),
             std::string("stopped"));
    const story::recovered::CallFunctionResult& result =
        vm.last_call_function_result();
    CHECK_EQ(result.execute_return, 0);
    CHECK_EQ(result.function_name, std::string("DoThing"));
    CHECK_EQ(result.arg_count, 3);
    CHECK(!result.param_count_match);
    CHECK(!result.process_event_invoked);
    CHECK_EQ(vm.commands().size(), std::size_t(1));
    CHECK_EQ(vm.commands()[0].finished, 1);
  }
  // Function not found via env hook: no ProcessEvent, still returns 0.
  {
    int hook_calls = 0;
    rv::VmConfig config;
    config.call_function_env =
        [&hook_calls](const std::string& name, const Json*,
                      rv::RecoveredVm&)
        -> story::recovered::CallFunctionEnvironment {
      ++hook_calls;
      story::recovered::CallFunctionEnvironment env;
      env.active_context_resolved = true;
      env.target_object_resolved = true;
      env.function_found = false;
      env.function.name = name;
      return env;
    };
    rv::RecoveredVm vm(args_lib, config);
    CHECK_EQ(vm.start("/Game/Test/FIX04_CallArgs"),
             std::string("stopped"));
    const story::recovered::CallFunctionResult& result =
        vm.last_call_function_result();
    CHECK_EQ(hook_calls, 1);
    CHECK_EQ(result.execute_return, 0);
    CHECK_EQ(result.function_name, std::string("DoThing"));
    CHECK(!result.function_found);
    CHECK(!result.process_event_invoked);
  }
  // Empty/omitted FunctionName: NAME_None -> function_name_nonzero false.
  {
    const story::ScriptLibrary empty = make_library(simple_asset(
        "/Game/Test/FIX04_CallEmpty", ints({1}),
        Json::Array{make_export(1, "CBS_Command_CallFunction")}));
    rv::RecoveredVm vm(empty, {});
    vm.start("/Game/Test/FIX04_CallEmpty");
    const story::recovered::CallFunctionResult& result =
        vm.last_call_function_result();
    CHECK_EQ(result.execute_return, 0);
    CHECK(!result.function_name_nonzero);
    CHECK(!result.process_event_invoked);
  }
}

// ----------------------------------------------------------------- P02C-06
Json jump_target(int index) {
  Json entry = Json::object();
  entry.set("Section", Json("None"));
  entry.set("Index", Json(index));
  return Json::array({std::move(entry)});
}

Json jump_prop(Json target) {
  return make_prop("TargetPath", "ArrayProperty", std::move(target));
}

void test_jump() {
  section("P02C-06 Jump");
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/FIX04_Jump", ints({1, 2, 3, 4}),
        Json::Array{
            make_export(1, "CBS_Command_Comment"),
            make_export_values(2, "CBS_Command_Jump",
                               {jump_prop(jump_target(3))}),
            make_export(3, "CBS_Command_Comment"),
            make_export(4, "CBS_Command_Comment")}));
    CHECK_EQ(lib.size(), std::size_t(1));
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/FIX04_Jump"), std::string("stopped"));
    CHECK(!vm.has_error());
    CHECK(vm.jump_target() == nullptr);
    CHECK(vm.diagnostics().empty());
    // Dispatch order: Comment(1), Jump(2), then relocated Comment(3),
    // Comment(4). Relocation replaces the root frame at export 3.
    CHECK(vm.dispatched_commands().size() >= std::size_t(4));
    if (vm.dispatched_commands().size() >= 4) {
      CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_Comment"));
      CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Jump"));
      CHECK_EQ(vm.dispatched_commands()[2], std::string("CBS_Command_Comment"));
      CHECK_EQ(vm.dispatched_commands()[3], std::string("CBS_Command_Comment"));
    }
    // Guard rejection once execution has moved on: jump_register requires
    // ctx+0xc8 == cmd (current command) and state not 3/4.
    rv::RuntimeCommand& jump_cmd =
        const_cast<rv::RuntimeCommand&>(vm.commands()[1]);
    CHECK(!vm.jump_register(jump_cmd));
    CHECK(vm.jump_target() == nullptr);
    CHECK(!vm.jump_handler(jump_cmd));
    CHECK(vm.jump_target() == nullptr);
  }
  // Out-of-range TargetPath index: jump_handler returns false, no relocation,
  // and execution falls through the remaining root commands.
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/FIX04_JumpBad", ints({1, 2, 3, 4}),
        Json::Array{
            make_export(1, "CBS_Command_Comment"),
            make_export_values(2, "CBS_Command_Jump",
                               {jump_prop(jump_target(99))}),
            make_export(3, "CBS_Command_Comment"),
            make_export(4, "CBS_Command_Comment")}));
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/FIX04_JumpBad"), std::string("stopped"));
    CHECK(!vm.has_error());
    CHECK(vm.jump_target() == nullptr);
    CHECK_EQ(vm.dispatched_commands().size(), std::size_t(4));
    CHECK_EQ(vm.ticks(), 4);
  }
}

}  // namespace

int main() {
  test_cond_array();
  test_switch_case_match();
  test_wait();
  test_random();
  test_condition_random();
  test_run_script();
  test_call_function();
  test_jump();
  std::cout << "  -> " << g_section << " done\n";
  std::cout << "fix04_agent39_cpp_counterexamples: " << (g_checks - g_failures)
            << "/" << g_checks << " checks passed";
  if (g_failures != 0) {
    std::cout << " (" << g_failures << " FAILED)";
  }
  std::cout << "\n";
  return g_failures == 0 ? 0 : 1;
}

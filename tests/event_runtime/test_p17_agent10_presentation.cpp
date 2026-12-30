// Task p17 (agent-10 helper slice) tests: recovered Execute semantics for 20
// unique BCS_ChobiCommand_* presentation / UI / fade / effect / sublevel /
// stop-effect handlers, replayed against the independent Python oracle vectors
// in tests/vectors/p17_agent10_presentation_vectors.json and the exe-derived
// manifest in analysis/gameplay/p17_agent10_presentation_handlers.json.
//
// The RecordingHost below mirrors tools/gameplay/p17_agent10_presentation_probe.py
// (PyHost), including its generic JSON host-config encoding, so every call,
// virtual call, vcmd, weak-object check, field load/store, stack access, array
// access and fname lookup is compared as an ordered canonical trace string.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/save/json.hpp"
#include "dg/story/recovered_bcs_presentation_handlers.hpp"
#include "test_framework.h"

#ifndef DG_EVENT_RUNTIME_SOURCE_DIR
#define DG_EVENT_RUNTIME_SOURCE_DIR "."
#endif

namespace {

namespace pres = dg::story::recovered_bcs_presentation;
using dg::save::Json;

std::string source_path(const char* relative) {
  return std::string(DG_EVENT_RUNTIME_SOURCE_DIR) + "/" + relative;
}

bool load_json_file(const char* relative, Json* out, std::string* error) {
  const std::string path = source_path(relative);
  std::ifstream input(path, std::ios::binary);
  if (!input.good()) {
    *error = "cannot open " + path;
    return false;
  }
  std::ostringstream buffer;
  buffer << input.rdbuf();
  const dg::save::Result<Json> parsed = dg::save::parse_json(buffer.str());
  if (!parsed.ok()) {
    *error = "cannot parse " + path + ": " + parsed.error().message;
    return false;
  }
  *out = parsed.value();
  return true;
}

uint64_t hex_or_int_u64(const Json& value) {
  if (value.is_string()) {
    return std::stoull(value.as_string(), nullptr, 0);
  }
  if (value.is_bool()) {
    return value.as_bool() ? 1 : 0;
  }
  return static_cast<uint64_t>(value.as_int(0));
}

uint32_t hex_or_int_u32(const Json& value) {
  return static_cast<uint32_t>(hex_or_int_u64(value) & 0xFFFFFFFFu);
}

uint64_t parse_hex(const std::string& text) {
  return std::stoull(text, nullptr, 16);
}

std::string hex_u64(uint64_t value) {
  char buffer[32];
  std::snprintf(buffer, sizeof(buffer), "0x%llx",
                static_cast<unsigned long long>(value));
  return buffer;
}

std::string hex_u32_padded(uint32_t value) {
  char buffer[32];
  std::snprintf(buffer, sizeof(buffer), "0x%08x", value);
  return buffer;
}

std::vector<std::string> split_colon(const std::string& text) {
  std::vector<std::string> out;
  std::size_t start = 0;
  while (true) {
    const std::size_t pos = text.find(':', start);
    if (pos == std::string::npos) {
      out.push_back(text.substr(start));
      break;
    }
    out.push_back(text.substr(start, pos - start));
    start = pos + 1;
  }
  return out;
}

// Exact mirror of fmt_arg() in p17_agent10_presentation_probe.py.
std::string format_arg(const pres::Arg& arg) {
  char buffer[256];
  switch (arg.kind) {
    case pres::ArgKind::Handle:
      std::snprintf(buffer, sizeof(buffer), "h:0x%llx",
                    static_cast<unsigned long long>(arg.u));
      return buffer;
    case pres::ArgKind::Command:
      return "cmd";
    case pres::ArgKind::CmdPtr:
      std::snprintf(buffer, sizeof(buffer), "cmd+0x%x", arg.aux);
      return buffer;
    case pres::ArgKind::LocalPtr:
      std::snprintf(buffer, sizeof(buffer), "local+0x%x", arg.aux);
      return buffer;
    case pres::ArgKind::U8:
      std::snprintf(buffer, sizeof(buffer), "u8:0x%x",
                    static_cast<unsigned>(arg.u & 0xFFu));
      return buffer;
    case pres::ArgKind::U32:
      std::snprintf(buffer, sizeof(buffer), "u32:0x%x",
                    static_cast<uint32_t>(arg.u));
      return buffer;
    case pres::ArgKind::I32:
      std::snprintf(buffer, sizeof(buffer), "i32:%d",
                    static_cast<int32_t>(static_cast<uint32_t>(arg.u)));
      return buffer;
    case pres::ArgKind::U64:
      std::snprintf(buffer, sizeof(buffer), "u64:0x%llx",
                    static_cast<unsigned long long>(arg.u));
      return buffer;
    case pres::ArgKind::F32:
      std::snprintf(buffer, sizeof(buffer), "f32:0x%08x",
                    static_cast<uint32_t>(arg.u));
      return buffer;
    case pres::ArgKind::FName:
      std::snprintf(buffer, sizeof(buffer), "fname:0x%llx",
                    static_cast<unsigned long long>(arg.u));
      return buffer;
    case pres::ArgKind::StringLiteral:
      std::snprintf(buffer, sizeof(buffer), "str:0x%llx:\"%s\"",
                    static_cast<unsigned long long>(arg.u), arg.text.c_str());
      return buffer;
    case pres::ArgKind::FieldPtr:
      std::snprintf(buffer, sizeof(buffer), "f:h:0x%llx+0x%x",
                    static_cast<unsigned long long>(arg.u), arg.aux);
      return buffer;
    case pres::ArgKind::Bytes: {
      std::string out = "bt:" + std::to_string(arg.size) + ":";
      for (uint32_t i = 0; i < arg.size && i < arg.data.size(); ++i) {
        char byte[4];
        std::snprintf(byte, sizeof(byte), "%02x", arg.data[i]);
        out += byte;
      }
      return out;
    }
  }
  return "?";
}

std::string format_args(const std::vector<pres::Arg>& args) {
  std::string out = "[";
  for (std::size_t i = 0; i < args.size(); ++i) {
    if (i != 0) {
      out += ", ";
    }
    out += format_arg(args[i]);
  }
  out += "]";
  return out;
}

struct Pair64Less {
  bool operator()(const std::pair<uint64_t, uint64_t>& a,
                  const std::pair<uint64_t, uint64_t>& b) const {
    if (a.first != b.first) return a.first < b.first;
    return a.second < b.second;
  }
};

struct Pair32Less {
  bool operator()(const std::pair<uint64_t, uint32_t>& a,
                  const std::pair<uint64_t, uint32_t>& b) const {
    if (a.first != b.first) return a.first < b.first;
    return a.second < b.second;
  }
};

struct HostConfig {
  std::map<uint64_t, uint64_t> call_returns;
  std::map<std::pair<uint64_t, uint32_t>, uint64_t, Pair32Less> vcall_returns;
  std::map<uint32_t, uint64_t> vcmd_returns;
  std::map<std::pair<uint64_t, uint64_t>, bool, Pair64Less> weak_returns;
  std::map<std::pair<uint64_t, uint32_t>, uint64_t, Pair32Less> u8_fields;
  std::map<std::pair<uint64_t, uint32_t>, uint64_t, Pair32Less> u32_fields;
  std::map<std::pair<uint64_t, uint32_t>, uint64_t, Pair32Less> u64_fields;
  std::map<std::pair<uint64_t, uint32_t>, uint64_t, Pair32Less> array64;
  std::map<uint32_t, uint64_t> stack64;
  std::map<uint32_t, uint32_t> stack32;
  std::map<uint32_t, uint32_t> fname;
};

void parse_obj_map(const Json& host, const char* key,
                   std::map<std::pair<uint64_t, uint32_t>, uint64_t,
                            Pair32Less>* out) {
  const Json* section = host.find(key);
  if (section == nullptr) return;
  for (const auto& entry : section->as_object()) {
    const std::vector<std::string> parts = split_colon(entry.first);
    if (parts.size() != 2) continue;
    (*out)[{parse_hex(parts[0]), static_cast<uint32_t>(parse_hex(parts[1]))}] =
        hex_or_int_u64(entry.second);
  }
}

void parse_stack64(const Json& host, const char* key,
                   std::map<uint32_t, uint64_t>* out) {
  const Json* section = host.find(key);
  if (section == nullptr) return;
  for (const auto& entry : section->as_object()) {
    (*out)[static_cast<uint32_t>(parse_hex(entry.first))] =
        hex_or_int_u64(entry.second);
  }
}

void parse_stack32(const Json& host, const char* key,
                   std::map<uint32_t, uint32_t>* out) {
  const Json* section = host.find(key);
  if (section == nullptr) return;
  for (const auto& entry : section->as_object()) {
    (*out)[static_cast<uint32_t>(parse_hex(entry.first))] =
        hex_or_int_u32(entry.second);
  }
}

HostConfig parse_host(const Json& host) {
  HostConfig cfg;
  if (const Json* returns = host.find("returns")) {
    for (const auto& entry : returns->as_object()) {
      const std::string& key = entry.first;
      const uint64_t value = hex_or_int_u64(entry.second);
      if (key.rfind("weak:", 0) == 0) {
        const std::vector<std::string> parts = split_colon(key);
        if (parts.size() == 3) {
          cfg.weak_returns[{parse_hex(parts[1]), parse_hex(parts[2])}] =
              value != 0;
        }
      } else if (key.rfind("vcmd:", 0) == 0) {
        const std::vector<std::string> parts = split_colon(key);
        if (parts.size() == 2) {
          cfg.vcmd_returns[static_cast<uint32_t>(parse_hex(parts[1]))] = value;
        }
      } else if (key.rfind("vc:", 0) == 0) {
        const std::vector<std::string> parts = split_colon(key);
        if (parts.size() >= 3) {
          cfg.vcall_returns[{parse_hex(parts[1]),
                             static_cast<uint32_t>(parse_hex(parts[2]))}] =
              value;
        }
      } else {
        cfg.call_returns[parse_hex(key)] = value;
      }
    }
  }
  parse_obj_map(host, "u8", &cfg.u8_fields);
  parse_obj_map(host, "u32", &cfg.u32_fields);
  parse_obj_map(host, "u64", &cfg.u64_fields);
  parse_obj_map(host, "array64", &cfg.array64);
  parse_stack64(host, "stack64", &cfg.stack64);
  parse_stack32(host, "stack32", &cfg.stack32);
  parse_stack32(host, "fname", &cfg.fname);
  return cfg;
}

// Mirrors PyHost in tools/gameplay/p17_agent10_presentation_probe.py.
class RecordingHost final : public pres::Host {
 public:
  explicit RecordingHost(const HostConfig& cfg) : cfg_(cfg) {}

  const std::vector<std::string>& trace() const { return trace_; }

  pres::Result call(uint64_t va, const std::vector<pres::Arg>& args) override {
    const auto it = cfg_.call_returns.find(va);
    const uint64_t result = it == cfg_.call_returns.end() ? 0 : it->second;
    trace_.push_back("call " + hex_u64(va) + " " + format_args(args) +
                     " -> " + hex_u64(result));
    return pres::Result{result};
  }

  pres::Result virtual_call(uint64_t object, uint32_t vtable_slot,
                            const std::vector<pres::Arg>& args) override {
    const auto key = std::make_pair(object, vtable_slot);
    const auto it = cfg_.vcall_returns.find(key);
    const uint64_t result = it == cfg_.vcall_returns.end() ? 0 : it->second;
    trace_.push_back("vcall h:" + hex_u64(object) + " " + hex_u64(vtable_slot) +
                     " " + format_args(args) + " -> " + hex_u64(result));
    return pres::Result{result};
  }

  pres::Result virtual_call_on_command(const pres::CommandBytes& /*cmd*/,
                                       uint32_t vtable_slot,
                                       const std::vector<pres::Arg>& args) override {
    const auto it = cfg_.vcmd_returns.find(vtable_slot);
    const uint64_t result = it == cfg_.vcmd_returns.end() ? 0 : it->second;
    trace_.push_back("vcmd " + hex_u64(vtable_slot) + " " + format_args(args) +
                     " -> " + hex_u64(result));
    return pres::Result{result};
  }

  bool weak_object_matches(uint64_t target, uint64_t candidate) override {
    const auto key = std::make_pair(target, candidate);
    const auto it = cfg_.weak_returns.find(key);
    const bool result = it != cfg_.weak_returns.end() && it->second;
    trace_.push_back("weak h:" + hex_u64(target) + " h:" + hex_u64(candidate) +
                     " -> " + (result ? "true" : "false"));
    return result;
  }

  uint8_t load_u8(uint64_t object, uint32_t offset) override {
    const auto it = cfg_.u8_fields.find({object, offset});
    const uint8_t value =
        it == cfg_.u8_fields.end() ? 0 : static_cast<uint8_t>(it->second & 0xFFu);
    trace_.push_back("load8 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " -> u8:" + hex_u64(value));
    return value;
  }

  uint32_t load_u32(uint64_t object, uint32_t offset) override {
    const auto it = cfg_.u32_fields.find({object, offset});
    const uint32_t value = it == cfg_.u32_fields.end()
                               ? 0
                               : static_cast<uint32_t>(it->second & 0xFFFFFFFFu);
    trace_.push_back("load32 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " -> u32:" + hex_u64(value));
    return value;
  }

  uint64_t load_u64(uint64_t object, uint32_t offset) override {
    const auto it = cfg_.u64_fields.find({object, offset});
    const uint64_t value = it == cfg_.u64_fields.end() ? 0 : it->second;
    trace_.push_back("load64 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " -> " + hex_u64(value));
    return value;
  }

  void store_u64(uint64_t object, uint32_t offset, uint64_t value) override {
    cfg_.u64_fields[{object, offset}] = value;
    trace_.push_back("store64 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " = " + hex_u64(value));
  }

  uint32_t fname_flags(uint32_t index) override {
    const auto it = cfg_.fname.find(index);
    const uint32_t value = it == cfg_.fname.end() ? 0 : it->second;
    trace_.push_back("fname " + hex_u64(index) + " -> flags " +
                     hex_u32_padded(value));
    return value;
  }

  uint64_t stack_load_u64(uint32_t offset) override {
    const auto it = cfg_.stack64.find(offset);
    const uint64_t value = it == cfg_.stack64.end() ? 0 : it->second;
    trace_.push_back("stack64 +" + hex_u64(offset) + " -> " + hex_u64(value));
    return value;
  }

  uint32_t stack_load_u32(uint32_t offset) override {
    const auto it = cfg_.stack32.find(offset);
    const uint32_t value = it == cfg_.stack32.end() ? 0 : it->second;
    trace_.push_back("stack32 +" + hex_u64(offset) + " -> u32:" +
                     hex_u64(value));
    return value;
  }

  void stack_store_u32(uint32_t offset, uint32_t value) override {
    cfg_.stack32[offset] = value;
    trace_.push_back("stackstore32 +" + hex_u64(offset) + " = u32:" +
                     hex_u64(value));
  }

  uint64_t array_load_u64(uint64_t array, uint32_t index) override {
    const auto it = cfg_.array64.find({array, index});
    const uint64_t value = it == cfg_.array64.end() ? 0 : it->second;
    trace_.push_back("array64 h:" + hex_u64(array) + " [" + hex_u64(index) +
                     "] -> " + hex_u64(value));
    return value;
  }

 private:
  HostConfig cfg_;
  std::vector<std::string> trace_;
};

void apply_cmd_field(pres::CommandBytes& cmd, const Json& field) {
  const Json* offset_json = field.find("offset");
  const Json* kind_json = field.find("kind");
  if (offset_json == nullptr || kind_json == nullptr) {
    return;
  }
  const std::size_t offset = static_cast<std::size_t>(
      std::stoul(offset_json->as_string(), nullptr, 16));
  const std::string& kind = kind_json->as_string();
  const Json* value = field.find("value");
  if (value == nullptr) {
    return;
  }
  if (kind == "u8") {
    cmd.set_u8(offset, static_cast<uint8_t>(hex_or_int_u64(*value) & 0xFFu));
  } else if (kind == "u32") {
    cmd.set_u32(offset, hex_or_int_u32(*value));
  } else if (kind == "u64") {
    cmd.set_u64(offset, hex_or_int_u64(*value));
  } else if (kind == "f32bits") {
    cmd.set_u32(offset, hex_or_int_u32(*value));
  }
}

const char* return_contract_name(pres::ReturnContract contract) {
  switch (contract) {
    case pres::ReturnContract::ConstantFalse:
      return "constant_false";
    case pres::ReturnContract::ConditionalYield:
      return "conditional_yield";
    case pres::ReturnContract::DynamicBool:
      return "dynamic_bool";
  }
  return "?";
}

bool load_vectors(Json* doc, std::string* error) {
  return load_json_file("tests/vectors/p17_agent10_presentation_vectors.json",
                        doc, error);
}

bool load_manifest(Json* doc, std::string* error) {
  return load_json_file("analysis/gameplay/p17_agent10_presentation_handlers.json",
                        doc, error);
}

bool trace_matches(const RecordingHost& host, const Json& expected_trace,
                   std::string* message) {
  const Json::Array& expected = expected_trace.as_array();
  const std::vector<std::string>& actual = host.trace();
  if (expected.size() != actual.size()) {
    std::ostringstream out;
    out << "trace length " << actual.size() << " != expected "
        << expected.size();
    for (std::size_t i = 0; i < expected.size() || i < actual.size(); ++i) {
      out << "\n  [" << i << "] expected: "
          << (i < expected.size() ? expected[i].as_string() : "<none>")
          << "\n  [" << i << "] actual:   "
          << (i < actual.size() ? actual[i] : "<none>");
    }
    *message = out.str();
    return false;
  }
  for (std::size_t i = 0; i < expected.size(); ++i) {
    if (expected[i].as_string() != actual[i]) {
      std::ostringstream out;
      out << "trace mismatch at [" << i << "]: expected \""
          << expected[i].as_string() << "\", actual \"" << actual[i] << "\"";
      *message = out.str();
      return false;
    }
  }
  return true;
}

}  // namespace

TEST_CASE("p17_agent10.handler_table") {
  const std::vector<pres::HandlerInfo>& table = pres::handlers();
  CHECK_EQ(table.size(), std::size_t(20));
  std::string previous;
  for (const pres::HandlerInfo& info : table) {
    CHECK(info.class_name != nullptr);
    CHECK(info.short_name != nullptr);
    CHECK(info.semantics_id != nullptr);
    CHECK(std::string_view(info.class_name).rfind("BCS_ChobiCommand_", 0) == 0);
    if (!previous.empty()) {
      CHECK(previous < std::string(info.class_name));
    }
    previous = info.class_name;
    const pres::HandlerInfo* found = pres::find_handler(info.class_name);
    CHECK(found != nullptr);
    if (found != nullptr) {
      CHECK_EQ(std::string(found->short_name), std::string(info.short_name));
      CHECK_EQ(found->execute_va, info.execute_va);
      CHECK_EQ(found->execute_size, info.execute_size);
      CHECK_EQ(found->ctor_va, info.ctor_va);
      CHECK_EQ(static_cast<int>(found->return_contract),
               static_cast<int>(info.return_contract));
    }
  }
  CHECK(pres::find_handler("BCS_ChobiCommand_NotARealClass") == nullptr);
  CHECK(pres::find_handler("") == nullptr);
  CHECK(pres::find_handler("CBS_Command_If") == nullptr);
  // Classes owned by other slices are not duplicated in this module.
  CHECK(pres::find_handler("BCS_ChobiCommand_SetScreenDark") == nullptr);
  CHECK(pres::find_handler("BCS_ChobiCommand_SetVignette") == nullptr);
  CHECK(pres::find_handler("BCS_ChobiCommand_EnableDrunkEffect") == nullptr);

  HostConfig defaults;
  RecordingHost host(defaults);
  pres::CommandBytes cmd;
  cmd.bytes.fill(0x5A);
  const pres::CommandBytes before = cmd;
  const pres::ExecResult unknown =
      pres::execute_handler("BCS_ChobiCommand_NotARealClass", cmd, host);
  CHECK(!unknown.found);
  CHECK(!unknown.modeled);
  CHECK(!unknown.yield);
  CHECK(host.trace().empty());
  CHECK(cmd.bytes == before.bytes);
}

TEST_CASE("p17_agent10.manifest_catalog_matches_module") {
  Json manifest;
  std::string error;
  REQUIRE(load_manifest(&manifest, &error));

  const Json* schema = manifest.find("schema");
  REQUIRE(schema != nullptr);
  CHECK_EQ(schema->as_string(),
           std::string("p17_agent10_bcs_presentation_handlers/v1"));
  CHECK_EQ(manifest.find("task")->as_string(), std::string("p17"));
  CHECK_EQ(manifest.find("agent")->as_int(), int64_t{10});

  const Json* scope = manifest.find("scope");
  REQUIRE(scope != nullptr && scope->is_object());
  CHECK_EQ(scope->find("presentation_classes_in_p17")->as_int(), int64_t{24});
  CHECK_EQ(scope->find("modeled")->as_int(), int64_t{20});
  CHECK_EQ(scope->find("already_modeled_by_agent36")->size(), std::size_t{4});
  CHECK_EQ(scope->find("claimed_elsewhere")->size(), std::size_t{4});

  const Json* source_exe = manifest.find("source_exe");
  REQUIRE(source_exe != nullptr);
  CHECK_EQ(source_exe->find("sha256")->as_string(),
           std::string("9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"));

  const Json* verification = manifest.find("verification");
  REQUIRE(verification != nullptr);
  CHECK_EQ(verification->find("failures")->as_int(), int64_t{0});
  CHECK(verification->find("checks_run")->as_int() > 0);

  const Json* handlers_json = manifest.find("handlers");
  REQUIRE(handlers_json != nullptr && handlers_json->is_array());
  CHECK_EQ(handlers_json->size(), std::size_t(20));

  const std::vector<pres::HandlerInfo>& table = pres::handlers();
  for (const Json& entry : handlers_json->as_array()) {
    const std::string& class_name = entry.find("class_name")->as_string();
    const pres::HandlerInfo* info = pres::find_handler(class_name);
    CHECK(info != nullptr);
    if (info == nullptr) continue;
    CHECK_EQ(std::string(info->short_name),
             entry.find("short_name")->as_string());
    CHECK_EQ(std::string(info->semantics_id),
             entry.find("semantics_id")->as_string());
    CHECK_EQ(hex_u64(info->execute_va),
             entry.find("execute_va")->as_string());
    CHECK_EQ(static_cast<int64_t>(info->execute_size),
             entry.find("execute_size")->as_int());
    CHECK_EQ(hex_u64(info->ctor_va), entry.find("ctor_va")->as_string());
    CHECK_EQ(std::string(return_contract_name(info->return_contract)),
             entry.find("return_contract")->as_string());
    CHECK(entry.find("execute_sha256") != nullptr);
  }
  CHECK_EQ(table.size(), std::size_t(20));
}

TEST_CASE("p17_agent10.ctor_defaults_and_zeroing") {
  Json manifest;
  std::string error;
  REQUIRE(load_manifest(&manifest, &error));
  const Json* handlers_json = manifest.find("handlers");
  REQUIRE(handlers_json != nullptr);

  std::size_t checked = 0;
  for (const Json& entry : handlers_json->as_array()) {
    const std::string& class_name = entry.find("class_name")->as_string();
    ++checked;

    pres::CommandBytes cmd;
    cmd.bytes.fill(0xCC);
    CHECK(pres::initialize_command(class_name, cmd));

    const Json* stores = entry.find("ctor_immediate_stores");
    REQUIRE(stores != nullptr && stores->is_array());
    for (const Json& store : stores->as_array()) {
      const std::size_t offset = static_cast<std::size_t>(
          std::stoul(store.find("offset")->as_string(), nullptr, 16));
      const uint64_t width = hex_or_int_u64(*store.find("width"));
      const uint64_t value = hex_or_int_u64(*store.find("value"));
      REQUIRE(offset + width <= pres::CommandBytes::kSize);
      for (uint64_t i = 0; i < width; ++i) {
        const uint8_t expected =
            static_cast<uint8_t>((value >> (8 * i)) & 0xFFu);
        if (cmd.bytes[offset + static_cast<std::size_t>(i)] != expected) {
          dg_ctx.fail(__FILE__, __LINE__,
                      class_name + ": ctor store mismatch at offset " +
                          hex_u64(offset + i));
        }
      }
    }
  }
  CHECK_EQ(checked, std::size_t(20));

  // Base-ctor defaults recovered from the exe call graph (not immediate
  // stores in the derived ctor): SubLevel Wait/MaxWait, WhiteOut color.
  pres::CommandBytes sub;
  sub.bytes.fill(0xCC);
  CHECK(pres::initialize_command("BCS_ChobiCommand_ShowSubLevel", sub));
  CHECK_EQ(sub.u8(0xa8), uint8_t{1});
  CHECK_EQ(sub.u32(0xac), uint32_t{0x41a00000u});
  CHECK_EQ(sub.u32(0xb0), uint32_t{0});
  CHECK_EQ(sub.u64(0x98), uint64_t{0});
  pres::CommandBytes hide_sub;
  hide_sub.bytes.fill(0xCC);
  CHECK(pres::initialize_command("BCS_ChobiCommand_HideSubLevel", hide_sub));
  CHECK_EQ(hide_sub.u8(0xa8), uint8_t{1});
  CHECK_EQ(hide_sub.u32(0xac), uint32_t{0x41a00000u});

  pres::CommandBytes white;
  white.bytes.fill(0xCC);
  CHECK(pres::initialize_command("BCS_ChobiCommand_WhiteOut", white));
  CHECK_EQ(white.f32(0x98), 1.0f);
  CHECK_EQ(white.u32(0x9c), uint32_t{0xffffffffu});
  CHECK_EQ(white.u8(0xa0), uint8_t{1});

  // initialize_command refuses unknown classes and leaves bytes untouched.
  pres::CommandBytes untouched;
  untouched.bytes.fill(0xA5);
  const pres::CommandBytes before = untouched;
  CHECK(!pres::initialize_command("BCS_ChobiCommand_SetScreenDark", untouched));
  CHECK(untouched.bytes == before.bytes);
  CHECK(!pres::initialize_command("NotAHandler", untouched));
  CHECK(untouched.bytes == before.bytes);
}

TEST_CASE("p17_agent10.handler_vectors") {
  Json vectors_doc;
  std::string error;
  REQUIRE(load_vectors(&vectors_doc, &error));

  const Json* schema = vectors_doc.find("schema");
  REQUIRE(schema != nullptr);
  CHECK_EQ(schema->as_string(),
           std::string("p17_agent10_presentation_vectors/v1"));
  const Json* vectors = vectors_doc.find("vectors");
  REQUIRE(vectors != nullptr && vectors->is_array());
  CHECK_EQ(vectors_doc.find("handler_count")->as_int(), int64_t{20});
  CHECK_EQ(vectors_doc.find("count")->as_int(), int64_t{116});
  CHECK_EQ(vectors->size(), std::size_t(116));

  std::map<std::string, int> per_handler;
  std::size_t mismatches = 0;
  for (const Json& vector : vectors->as_array()) {
    const std::string& id = vector.find("id")->as_string();
    const std::string& class_name = vector.find("class")->as_string();
    const std::string& short_name = vector.find("short")->as_string();
    const pres::HandlerInfo* info = pres::find_handler(class_name);
    if (info == nullptr) {
      dg_ctx.fail(__FILE__, __LINE__, id + ": unknown class " + class_name);
      ++mismatches;
      continue;
    }
    CHECK_EQ(std::string(info->short_name), short_name);
    per_handler[class_name] += 1;

    pres::CommandBytes cmd;
    cmd.bytes.fill(0);
    if (const Json* fields = vector.find("fields")) {
      for (const Json& field : fields->as_array()) {
        apply_cmd_field(cmd, field);
      }
    }

    const HostConfig cfg = parse_host(*vector.find("host"));
    RecordingHost host(cfg);
    const pres::ExecResult result =
        pres::execute_handler(class_name, cmd, host);
    CHECK(result.found);
    CHECK(result.modeled);
    const Json* expect = vector.find("expect");
    REQUIRE(expect != nullptr);
    const bool expected_yield = expect->find("yield")->as_bool();
    if (result.yield != expected_yield) {
      dg_ctx.fail(__FILE__, __LINE__,
                  id + ": yield mismatch: expected " +
                      (expected_yield ? "true" : "false") + ", actual " +
                      (result.yield ? "true" : "false"));
      ++mismatches;
    }
    std::string message;
    if (!trace_matches(host, *expect->find("trace"), &message)) {
      dg_ctx.fail(__FILE__, __LINE__, id + ": " + message);
      ++mismatches;
    }
  }
  CHECK_EQ(per_handler.size(), std::size_t(20));
  for (const auto& entry : per_handler) {
    if (entry.second < 2) {
      dg_ctx.fail(__FILE__, __LINE__,
                  entry.first + ": fewer than 2 vectors");
    }
  }
  if (mismatches != 0) {
    dg_ctx.fail(__FILE__, __LINE__,
                std::to_string(mismatches) + " vector(s) mismatched");
  }
}

TEST_CASE("p17_agent10.vector_replay_deterministic") {
  Json vectors_doc;
  std::string error;
  REQUIRE(load_vectors(&vectors_doc, &error));
  const Json* vectors = vectors_doc.find("vectors");
  REQUIRE(vectors != nullptr && vectors->is_array());
  std::size_t comparable = 0;
  for (const Json& vector : vectors->as_array()) {
    const std::string& class_name = vector.find("class")->as_string();
    pres::CommandBytes cmd;
    cmd.bytes.fill(0);
    if (const Json* fields = vector.find("fields")) {
      for (const Json& field : fields->as_array()) {
        apply_cmd_field(cmd, field);
      }
    }
    const HostConfig cfg = parse_host(*vector.find("host"));
    RecordingHost first(cfg);
    RecordingHost second(cfg);
    const pres::ExecResult r1 = pres::execute_handler(class_name, cmd, first);
    const pres::ExecResult r2 = pres::execute_handler(class_name, cmd, second);
    CHECK_EQ(r1.found, r2.found);
    CHECK_EQ(r1.modeled, r2.modeled);
    CHECK_EQ(r1.yield, r2.yield);
    CHECK(first.trace() == second.trace());
    ++comparable;
  }
  CHECK_EQ(comparable, std::size_t(116));
}

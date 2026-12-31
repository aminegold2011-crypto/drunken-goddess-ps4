// Task p17 (agent-36 slice) tests: recovered Execute semantics for 33 remaining
// BCS_ChobiCommand_* state handlers, replayed against the independent Python
// oracle vectors in tests/vectors/p17_agent36_bcs_state_vectors.json and the
// exe-derived catalog in analysis/gameplay/p17_agent36_bcs_state_handlers.json.
//
// The RecordingHost below mirrors tools/gameplay/p17_agent36_bcs_state_probe.py
// (PyHost) so every call / virtual-call / inline weak-object check / field
// load / store is compared as an ordered canonical trace.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/save/json.hpp"
#include "dg/story/recovered_bcs_state_handlers.hpp"
#include "test_framework.h"

#ifndef DG_EVENT_RUNTIME_SOURCE_DIR
#define DG_EVENT_RUNTIME_SOURCE_DIR "."
#endif

namespace {

namespace bcs = dg::story::recovered_bcs_state;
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
  return static_cast<uint64_t>(value.as_int(0));
}

uint32_t hex_or_int_u32(const Json& value) {
  return static_cast<uint32_t>(hex_or_int_u64(value) & 0xFFFFFFFFu);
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

// Exact mirror of fmt_arg() in p17_agent36_bcs_state_probe.py.
std::string format_arg(const bcs::Arg& arg) {
  char buffer[256];
  switch (arg.kind) {
    case bcs::ArgKind::Handle:
      std::snprintf(buffer, sizeof(buffer), "h:0x%llx",
                    static_cast<unsigned long long>(arg.u));
      return buffer;
    case bcs::ArgKind::Command:
      return "cmd";
    case bcs::ArgKind::CmdPtr:
      std::snprintf(buffer, sizeof(buffer), "cmd+0x%x", arg.aux);
      return buffer;
    case bcs::ArgKind::LocalPtr:
      std::snprintf(buffer, sizeof(buffer), "local+0x%x", arg.aux);
      return buffer;
    case bcs::ArgKind::U8:
      std::snprintf(buffer, sizeof(buffer), "u8:0x%x",
                    static_cast<unsigned>(arg.u & 0xFFu));
      return buffer;
    case bcs::ArgKind::U32:
      std::snprintf(buffer, sizeof(buffer), "u32:0x%x",
                    static_cast<uint32_t>(arg.u));
      return buffer;
    case bcs::ArgKind::I32:
      std::snprintf(buffer, sizeof(buffer), "i32:%d",
                    static_cast<int32_t>(static_cast<uint32_t>(arg.u)));
      return buffer;
    case bcs::ArgKind::U64:
      std::snprintf(buffer, sizeof(buffer), "u64:0x%llx",
                    static_cast<unsigned long long>(arg.u));
      return buffer;
    case bcs::ArgKind::F32:
      std::snprintf(buffer, sizeof(buffer), "f32:0x%08x",
                    static_cast<uint32_t>(arg.u));
      return buffer;
    case bcs::ArgKind::FName:
      std::snprintf(buffer, sizeof(buffer), "fname:0x%llx",
                    static_cast<unsigned long long>(arg.u));
      return buffer;
    case bcs::ArgKind::StringLiteral:
      std::snprintf(buffer, sizeof(buffer), "str:0x%llx:\"%s\"",
                    static_cast<unsigned long long>(arg.u), arg.text.c_str());
      return buffer;
  }
  return "?";
}

std::string format_args(const std::vector<bcs::Arg>& args) {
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

struct HostConfig {
  uint64_t root = 1;
  uint64_t save = 2;
  uint64_t ui = 3;
  uint64_t board = 4;
  uint64_t player = 5;
  uint64_t searchfam = 6;
  uint64_t world = 7;
  uint64_t fade_target = 8;
  uint64_t fade_candidate = 9;
  uint64_t comic_manager = 10;
  uint64_t lock_controller = 11;
  uint64_t ctx_actor = 12;
  uint32_t save_coin = 0;
  uint32_t advance_count = 0;
  uint8_t ui_c8 = 0;
  uint8_t ui_212 = 0;
  bool searchfam_gate = true;
  bool comic_bool = true;
  bool painting_valid = true;
  bool painting_applied = true;
  bool ui_ready = true;
  bool weak_alive = true;
};

HostConfig parse_host(const Json& host) {
  HostConfig cfg;
  auto read_u64 = [&](const char* key, uint64_t* target) {
    if (const Json* value = host.find(key)) {
      if (value->is_integer()) {
        *target = static_cast<uint64_t>(value->as_int());
      }
    }
  };
  auto read_bool = [&](const char* key, bool* target) {
    if (const Json* value = host.find(key)) {
      if (value->is_bool()) {
        *target = value->as_bool();
      }
    }
  };
  read_u64("root", &cfg.root);
  read_u64("save", &cfg.save);
  read_u64("ui", &cfg.ui);
  read_u64("board", &cfg.board);
  read_u64("player", &cfg.player);
  read_u64("searchfam", &cfg.searchfam);
  read_u64("world", &cfg.world);
  read_u64("fade_target", &cfg.fade_target);
  read_u64("fade_candidate", &cfg.fade_candidate);
  read_u64("comic_manager", &cfg.comic_manager);
  read_u64("lock_controller", &cfg.lock_controller);
  read_u64("ctx_actor", &cfg.ctx_actor);
  if (const Json* value = host.find("save_coin")) {
    cfg.save_coin =
        static_cast<uint32_t>(static_cast<uint64_t>(value->as_int(0)) & 0xFFFFFFFFu);
  }
  if (const Json* value = host.find("advance_count")) {
    cfg.advance_count = static_cast<uint32_t>(
        static_cast<uint64_t>(value->as_int(0)) & 0xFFFFFFFFu);
  }
  if (const Json* value = host.find("ui_c8")) {
    cfg.ui_c8 = static_cast<uint8_t>(value->as_int(0) & 0xFF);
  }
  if (const Json* value = host.find("ui_212")) {
    cfg.ui_212 = static_cast<uint8_t>(value->as_int(0) & 0xFF);
  }
  read_bool("searchfam_gate", &cfg.searchfam_gate);
  read_bool("comic_bool", &cfg.comic_bool);
  read_bool("painting_valid", &cfg.painting_valid);
  read_bool("painting_applied", &cfg.painting_applied);
  read_bool("ui_ready", &cfg.ui_ready);
  read_bool("weak_alive", &cfg.weak_alive);
  return cfg;
}

// Mirrors PyHost in tools/gameplay/p17_agent36_bcs_state_probe.py.
class RecordingHost final : public bcs::Host {
 public:
  explicit RecordingHost(const HostConfig& cfg) : cfg_(cfg) {}

  const std::vector<std::string>& trace() const { return trace_; }

  bcs::Result call(uint64_t va, const std::vector<bcs::Arg>& args) override {
    uint64_t result = 0;
    if (va == 0x141304720ULL) {
      if (args.size() >= 2) {
        result = args[1].u;
      }
    } else if (va == 0x144d56740ULL) {
      result = cfg_.root;
    } else if (va == 0x144d56d30ULL) {
      result = cfg_.save;
    } else if (va == 0x144d56dc0ULL) {
      result = cfg_.ui;
    } else if (va == 0x144d56ca0ULL) {
      result = cfg_.board;
    } else if (va == 0x144d56ae0ULL) {
      result = cfg_.player;
    } else if (va == 0x144d56c10ULL) {
      result = cfg_.searchfam;
    } else if (va == 0x144d573c0ULL) {
      result = cfg_.searchfam_gate ? 1 : 0;
    } else if (va == 0x142884850ULL) {
      result = cfg_.fade_target;
    } else if (va == 0x144cfbcb0ULL) {
      result = cfg_.fade_candidate;
    } else if (va == 0x144d8be60ULL) {
      result = cfg_.comic_bool ? 1 : 0;
    } else if (va == 0x144d55f90ULL) {
      result = cfg_.comic_manager;
    } else if (va == 0x144e1aa10ULL) {
      result = cfg_.painting_valid ? 1 : 0;
    } else if (va == 0x144e0d7d0ULL) {
      result = cfg_.painting_applied ? 1 : 0;
    } else if (va == 0x144e0a690ULL) {
      result = cfg_.advance_count;
    } else if (va == 0x144de49e0ULL) {
      result = cfg_.lock_controller;
    }
    trace_.push_back("call " + hex_u64(va) + " " + format_args(args) +
                     " -> " + hex_u64(result));
    return bcs::Result{result};
  }

  bcs::Result virtual_call(uint64_t object, uint32_t vtable_slot,
                           const std::vector<bcs::Arg>& args) override {
    uint64_t result = 0;
    if (vtable_slot == 0x2E8u) {
      result = cfg_.ui_ready ? 1 : 0;
    }
    trace_.push_back("vcall h:" + hex_u64(object) + " " + hex_u64(vtable_slot) +
                     " " + format_args(args) + " -> " + hex_u64(result));
    return bcs::Result{result};
  }

  bcs::Result virtual_call_on_command(const bcs::CommandBytes& /*cmd*/,
                                      uint32_t vtable_slot) override {
    const uint64_t result = vtable_slot == 0x170u ? cfg_.world : 0;
    trace_.push_back("vcmd " + hex_u64(vtable_slot) + " -> " + hex_u64(result));
    return bcs::Result{result};
  }

  bool weak_object_matches(uint64_t target, uint64_t candidate) override {
    trace_.push_back("weak h:" + hex_u64(target) + " h:" + hex_u64(candidate) +
                     " -> " + (cfg_.weak_alive ? "true" : "false"));
    return cfg_.weak_alive;
  }

  uint8_t load_u8(uint64_t object, uint32_t offset) override {
    uint8_t value = 0;
    if (object == cfg_.ui && offset == 0xC8u) {
      value = cfg_.ui_c8;
    } else if (object == cfg_.ui && offset == 0x212u) {
      value = cfg_.ui_212;
    }
    trace_.push_back("load8 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " -> u8:" + hex_u64(value));
    return value;
  }

  uint32_t load_u32(uint64_t object, uint32_t offset) override {
    uint32_t value = 0;
    if (object == cfg_.save && offset == 0x238u) {
      value = cfg_.save_coin;
    }
    trace_.push_back("load32 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " -> u32:" + hex_u64(value));
    return value;
  }

  uint64_t load_u64(uint64_t object, uint32_t offset) override {
    uint64_t value = 0;
    if (object == cfg_.board && offset == 0x2A8u) {
      value = cfg_.ctx_actor;
    }
    trace_.push_back("load64 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " -> " + hex_u64(value));
    return value;
  }

  void store_u8(uint64_t object, uint32_t offset, uint8_t value) override {
    trace_.push_back("store8 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " = u8:" + hex_u64(value));
  }

  void store_f32(uint64_t object, uint32_t offset, float value) override {
    uint32_t bits = 0;
    std::memcpy(&bits, &value, sizeof(bits));
    trace_.push_back("storef32 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " = f32:" + hex_u32_padded(bits));
  }

 private:
  HostConfig cfg_;
  std::vector<std::string> trace_;
};

void apply_cmd_field(bcs::CommandBytes& cmd, const Json& field) {
  const Json* offset_json = field.find("offset");
  const Json* kind_json = field.find("kind");
  if (offset_json == nullptr || kind_json == nullptr) {
    return;
  }
  const std::size_t offset =
      static_cast<std::size_t>(std::stoul(offset_json->as_string(), nullptr, 16));
  const std::string& kind = kind_json->as_string();
  if (kind == "u8") {
    const Json* value = field.find("value");
    cmd.set_u8(offset, static_cast<uint8_t>(value->as_int(0) & 0xFF));
  } else if (kind == "i32") {
    const Json* value = field.find("value");
    cmd.set_i32(offset, static_cast<int32_t>(value->as_int(0)));
  } else if (kind == "u64") {
    const Json* value = field.find("value");
    cmd.set_u64(offset, hex_or_int_u64(*value));
  } else if (kind == "f32") {
    const Json* bits = field.find("bits");
    cmd.set_u32(offset, hex_or_int_u32(*bits));
  }
}

const char* return_contract_name(bcs::ReturnContract contract) {
  switch (contract) {
    case bcs::ReturnContract::ConstantFalse:
      return "constant_false";
    case bcs::ReturnContract::ConditionalYield:
      return "conditional_yield";
    case bcs::ReturnContract::DynamicBool:
      return "dynamic_bool";
  }
  return "?";
}

bool load_vectors(Json* doc, std::string* error) {
  if (!load_json_file("tests/vectors/p17_agent36_bcs_state_vectors.json", doc,
                      error)) {
    return false;
  }
  const Json* vectors = doc->find("vectors");
  if (vectors == nullptr || !vectors->is_array()) {
    *error = "vectors array missing";
    return false;
  }
  return true;
}

bool load_manifest(Json* doc, std::string* error) {
  return load_json_file("analysis/gameplay/p17_agent36_bcs_state_handlers.json",
                        doc, error);
}

const Json* find_vector(const Json& vectors_doc, const std::string& id) {
  const Json* vectors = vectors_doc.find("vectors");
  if (vectors == nullptr) {
    return nullptr;
  }
  for (const Json& vector : vectors->as_array()) {
    const Json* id_json = vector.find("id");
    if (id_json != nullptr && id_json->as_string() == id) {
      return &vector;
    }
  }
  return nullptr;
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

TEST_CASE("p17_agent36.handler_table") {
  const std::vector<bcs::HandlerInfo>& table = bcs::handlers();
  CHECK_EQ(table.size(), std::size_t(33));
  std::string previous;
  for (const bcs::HandlerInfo& info : table) {
    CHECK(info.class_name != nullptr);
    CHECK(info.short_name != nullptr);
    CHECK(info.semantics_id != nullptr);
    CHECK(std::string_view(info.class_name).rfind("BCS_ChobiCommand_", 0) == 0);
    if (!previous.empty()) {
      CHECK(previous < std::string(info.class_name));
    }
    previous = info.class_name;
    const bcs::HandlerInfo* found = bcs::find_handler(info.class_name);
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
  CHECK(bcs::find_handler("BCS_ChobiCommand_NotARealClass") == nullptr);
  CHECK(bcs::find_handler("") == nullptr);
  CHECK(bcs::find_handler("CBS_Command_If") == nullptr);

  // Unknown commands are refused without any host side effect.
  HostConfig defaults;
  RecordingHost host(defaults);
  bcs::CommandBytes cmd;
  cmd.bytes.fill(0x5A);
  const bcs::CommandBytes before = cmd;
  const bcs::ExecResult unknown =
      bcs::execute_handler("BCS_ChobiCommand_NotARealClass", cmd, host);
  CHECK(!unknown.found);
  CHECK(!unknown.modeled);
  CHECK(!unknown.yield);
  CHECK(host.trace().empty());
  CHECK(cmd.bytes == before.bytes);
}

TEST_CASE("p17_agent36.manifest_catalog_matches_module") {
  Json manifest;
  std::string error;
  REQUIRE(load_manifest(&manifest, &error));

  const Json* schema = manifest.find("schema");
  REQUIRE(schema != nullptr);
  CHECK_EQ(schema->as_string(), std::string("p17_agent36_bcs_state_handlers/v1"));
  const Json* scope = manifest.find("scope");
  REQUIRE(scope != nullptr && scope->is_object());
  CHECK_EQ(scope->find("bcs_chobi_command_total")->as_int(), int64_t{157});
  CHECK_EQ(scope->find("agent39_delivered")->as_int(), int64_t{29});
  CHECK_EQ(scope->find("remaining_after_agent39")->as_int(), int64_t{128});
  CHECK_EQ(scope->find("modeled")->as_int(), int64_t{33});
  CHECK_EQ(scope->find("catalog_only")->as_int(), int64_t{95});
  const Json* verification = manifest.find("verification");
  REQUIRE(verification != nullptr);
  CHECK_EQ(verification->find("failures")->as_int(), int64_t{0});

  const Json* handlers_json = manifest.find("handlers");
  REQUIRE(handlers_json != nullptr && handlers_json->is_array());
  CHECK_EQ(handlers_json->size(), std::size_t(128));

  const std::vector<bcs::HandlerInfo>& table = bcs::handlers();
  std::size_t modeled_count = 0;
  std::size_t catalog_only_count = 0;
  for (const Json& entry : handlers_json->as_array()) {
    const Json* class_json = entry.find("class");
    const Json* modeled_json = entry.find("modeled");
    REQUIRE(class_json != nullptr && modeled_json != nullptr);
    const std::string& class_name = class_json->as_string();
    CHECK(class_name.rfind("BCS_ChobiCommand_", 0) == 0);
    const bool modeled = modeled_json->as_bool();
    const bcs::HandlerInfo* info = bcs::find_handler(class_name);
    if (modeled) {
      ++modeled_count;
      CHECK(info != nullptr);
      if (info == nullptr) {
        continue;
      }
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
    } else {
      ++catalog_only_count;
      CHECK(info == nullptr);
    }
  }
  CHECK_EQ(modeled_count, table.size());
  CHECK_EQ(modeled_count, std::size_t(33));
  CHECK_EQ(catalog_only_count, std::size_t(95));
}

TEST_CASE("p17_agent36.ctor_defaults_and_zeroing") {
  Json manifest;
  std::string error;
  REQUIRE(load_manifest(&manifest, &error));
  const Json* handlers_json = manifest.find("handlers");
  REQUIRE(handlers_json != nullptr);

  std::size_t checked = 0;
  for (const Json& entry : handlers_json->as_array()) {
    const std::string& class_name = entry.find("class")->as_string();
    if (!entry.find("modeled")->as_bool()) {
      continue;
    }
    ++checked;
    bcs::CommandBytes expected;
    expected.bytes.fill(0);
    const Json* defaults = entry.find("ctor_defaults");
    REQUIRE(defaults != nullptr && defaults->is_array());
    for (const Json& item : defaults->as_array()) {
      const std::size_t offset = static_cast<std::size_t>(
          std::stoul(item.find("offset")->as_string(), nullptr, 16));
      const std::string& hex = item.find("hex")->as_string();
      REQUIRE(hex.size() % 2 == 0);
      for (std::size_t i = 0; i < hex.size(); i += 2) {
        const uint8_t byte = static_cast<uint8_t>(
            std::stoul(hex.substr(i, 2), nullptr, 16));
        REQUIRE(offset + i / 2 < bcs::CommandBytes::kSize);
        expected.bytes[offset + i / 2] = byte;
      }
    }

    bcs::CommandBytes cmd;
    cmd.bytes.fill(0xCC);
    CHECK(bcs::initialize_command(class_name, cmd));
    if (cmd.bytes != expected.bytes) {
      dg_ctx.fail(__FILE__, __LINE__,
                  class_name + ": initialize_command bytes differ from manifest ctor_defaults");
    }
  }
  CHECK_EQ(checked, std::size_t(33));

  // initialize_command refuses unknown/catalog-only classes and leaves bytes.
  bcs::CommandBytes untouched;
  untouched.bytes.fill(0xA5);
  const bcs::CommandBytes before = untouched;
  CHECK(!bcs::initialize_command("BCS_ChobiCommand_AchieveEnding", untouched));
  CHECK(untouched.bytes == before.bytes);
  CHECK(!bcs::initialize_command("NotAHandler", untouched));
  CHECK(untouched.bytes == before.bytes);
}

TEST_CASE("p17_agent36.catalog_only_refused_without_side_effects") {
  Json manifest;
  std::string error;
  REQUIRE(load_manifest(&manifest, &error));
  const Json* handlers_json = manifest.find("handlers");
  REQUIRE(handlers_json != nullptr);

  const HostConfig defaults;
  std::size_t catalog_only = 0;
  for (const Json& entry : handlers_json->as_array()) {
    if (entry.find("modeled")->as_bool()) {
      continue;
    }
    ++catalog_only;
    const std::string& class_name = entry.find("class")->as_string();
    bcs::CommandBytes cmd;
    cmd.bytes.fill(0x3C);
    const bcs::CommandBytes before = cmd;
    RecordingHost host(defaults);
    const bcs::ExecResult result =
        bcs::execute_handler(class_name, cmd, host);
    CHECK(!result.found);
    CHECK(!result.modeled);
    CHECK(!result.yield);
    CHECK(host.trace().empty());
    CHECK(cmd.bytes == before.bytes);
  }
  CHECK_EQ(catalog_only, std::size_t(95));
}

TEST_CASE("p17_agent36.handler_vectors") {
  Json vectors_doc;
  std::string error;
  REQUIRE(load_vectors(&vectors_doc, &error));

  const Json* schema = vectors_doc.find("schema");
  REQUIRE(schema != nullptr);
  CHECK_EQ(schema->as_string(),
           std::string("p17_agent36_bcs_state_vectors/v1"));
  const Json* vectors = vectors_doc.find("vectors");
  REQUIRE(vectors != nullptr && vectors->is_array());
  CHECK_EQ(vectors_doc.find("handler_count")->as_int(), int64_t{33});
  CHECK_EQ(vectors_doc.find("count")->as_int(), int64_t{146});
  CHECK_EQ(vectors->size(), std::size_t(146));

  std::size_t executed = 0;
  std::size_t mismatches = 0;
  for (const Json& vector : vectors->as_array()) {
    const std::string& id = vector.find("id")->as_string();
    const std::string& class_name = vector.find("class")->as_string();
    const bcs::HandlerInfo* info = bcs::find_handler(class_name);
    if (info == nullptr) {
      ++mismatches;
      dg_ctx.fail(__FILE__, __LINE__, id + ": unknown handler class " + class_name);
      continue;
    }
    if (vector.find("handler")->as_string() != info->short_name) {
      ++mismatches;
      dg_ctx.fail(__FILE__, __LINE__,
                  id + ": short_name mismatch with manifest table");
    }

    const HostConfig cfg = parse_host(*vector.find("host"));
    bcs::CommandBytes cmd;
    const Json* fields = vector.find("cmd_fields");
    REQUIRE(fields != nullptr && fields->is_array());
    for (const Json& field : fields->as_array()) {
      apply_cmd_field(cmd, field);
    }

    const Json* expect = vector.find("expect");
    REQUIRE(expect != nullptr);
    const bool expect_yield = expect->find("yield")->as_bool();
    const Json* expected_trace = expect->find("trace");

    RecordingHost host(cfg);
    const bcs::ExecResult result =
        bcs::execute_handler(class_name, cmd, host);
    ++executed;
    if (!result.found || !result.modeled) {
      ++mismatches;
      dg_ctx.fail(__FILE__, __LINE__, id + ": handler not reported as modeled");
      continue;
    }
    if (result.yield != expect_yield) {
      ++mismatches;
      dg_ctx.fail(__FILE__, __LINE__,
                  id + ": yield " + (result.yield ? "true" : "false") +
                      " != expected " + (expect_yield ? "true" : "false"));
    }
    std::string message;
    if (!trace_matches(host, *expected_trace, &message)) {
      ++mismatches;
      dg_ctx.fail(__FILE__, __LINE__, id + ": " + message);
    }

    // Determinism: an identical replay yields an identical canonical trace.
    RecordingHost replay_host(cfg);
    const bcs::ExecResult replay =
        bcs::execute_handler(class_name, cmd, replay_host);
    if (replay.found != result.found || replay.modeled != result.modeled ||
        replay.yield != result.yield ||
        replay_host.trace() != host.trace()) {
      ++mismatches;
      dg_ctx.fail(__FILE__, __LINE__, id + ": non-deterministic replay");
    }
  }
  CHECK_EQ(executed, std::size_t(146));
  CHECK_EQ(mismatches, std::size_t(0));

  // Every modeled handler must carry at least two independent vectors.
  std::size_t coverage_gaps = 0;
  for (const bcs::HandlerInfo& info : bcs::handlers()) {
    std::size_t count = 0;
    for (const Json& vector : vectors->as_array()) {
      if (vector.find("class")->as_string() == info.class_name) {
        ++count;
      }
    }
    if (count < 2) {
      ++coverage_gaps;
      dg_ctx.fail(__FILE__, __LINE__,
                  std::string(info.class_name) + ": fewer than 2 vectors");
    }
  }
  CHECK_EQ(coverage_gaps, std::size_t(0));
}

TEST_CASE("p17_agent36.ctor_defaults_drive_execute") {
  Json vectors_doc;
  std::string error;
  REQUIRE(load_vectors(&vectors_doc, &error));

  // Handlers whose ctor defaults equal (or map onto) a vector's cmd fields:
  // initialize_command() must reproduce that vector's canonical trace.
  const std::vector<std::pair<const char*, const char*>> mapped = {
      {"BCS_ChobiCommand_AddCoin", "AddCoin__overflow_exact"},
      {"BCS_ChobiCommand_AdvanceChallengeRounds",
       "AdvanceChallengeRounds__count_5_prev_3"},
      {"BCS_ChobiCommand_ApplyBattleStartBonus", "ApplyBattleStartBonus__ok"},
      {"BCS_ChobiCommand_BoardEndFaceToCamera", "BoardEndFaceToCamera__ok"},
      {"BCS_ChobiCommand_BoardFaceToCamera", "BoardFaceToCamera__ok"},
      {"BCS_ChobiCommand_ClearFamRoomMorningTalk",
       "ClearFamRoomMorningTalk__ok"},
      {"BCS_ChobiCommand_EndBoardDrinkPreview", "EndBoardDrinkPreview__ok"},
      {"BCS_ChobiCommand_EndMainGame", "EndMainGame__ok"},
      {"BCS_ChobiCommand_HideSearchFam", "HideSearchFam__ok"},
      {"BCS_ChobiCommand_LockInput", "LockInput__seconds_zero"},
      {"BCS_ChobiCommand_PrepareBoardDrinkPreview",
       "PrepareBoardDrinkPreview__ok"},
      {"BCS_ChobiCommand_RecordOneNight", "RecordOneNight__ok"},
      {"BCS_ChobiCommand_ResetDepthOfField", "ResetDepthOfField__wait_false"},
      {"BCS_ChobiCommand_ResetScreenDark", "ResetScreenDark__wait_false"},
      {"BCS_ChobiCommand_ResetVignette", "ResetVignette__wait_false"},
      {"BCS_ChobiCommand_RestartMainGame", "RestartMainGame__ok"},
      {"BCS_ChobiCommand_ResumeSearchMode", "ResumeSearchMode__ok"},
      {"BCS_ChobiCommand_SetCameraFOV", "SetCameraFOV__fov_zero"},
      {"BCS_ChobiCommand_SetFamInRoom", "SetFamInRoom__zero"},
      {"BCS_ChobiCommand_SetFamRoomDocumentsRead",
       "SetFamRoomDocumentsRead__zero"},
      {"BCS_ChobiCommand_SetGoddessFragmentDisplayHidden",
       "SetGoddessFragmentDisplayHidden__hidden_true"},
      {"BCS_ChobiCommand_SetPlayerInFamRoom", "SetPlayerInFamRoom__zero"},
      {"BCS_ChobiCommand_SetPlayerLocation", "SetPlayerLocation__ok"},
      {"BCS_ChobiCommand_SetScreenDark", "SetScreenDark__wait_false"},
      {"BCS_ChobiCommand_SetVignette", "SetVignette__wait_false"},
      {"BCS_ChobiCommand_ShowBoardDrinkPreview",
       "ShowBoardDrinkPreview__ok"},
      {"BCS_ChobiCommand_ShowSearchFam", "ShowSearchFam__ok"},
      {"BCS_ChobiCommand_StartComicNoSkip", "StartComicNoSkip__yield_true"},
      {"BCS_ChobiCommand_TiltBoard", "TiltBoard__reset_false"},
      {"BCS_ChobiCommand_UseBarDrink", "UseBarDrink__ok"},
  };
  CHECK_EQ(mapped.size(), std::size_t(30));

  std::size_t checked = 0;
  for (const auto& item : mapped) {
    const Json* vector = find_vector(vectors_doc, item.second);
    if (vector == nullptr) {
      dg_ctx.fail(__FILE__, __LINE__,
                  std::string("missing vector ") + item.second);
      continue;
    }
    bcs::CommandBytes cmd;
    if (!bcs::initialize_command(item.first, cmd)) {
      dg_ctx.fail(__FILE__, __LINE__,
                  std::string("initialize_command failed for ") + item.first);
      continue;
    }
    const HostConfig cfg = parse_host(*vector->find("host"));
    RecordingHost host(cfg);
    const bcs::ExecResult result =
        bcs::execute_handler(item.first, cmd, host);
    const Json* expect = vector->find("expect");
    std::string message;
    if (!result.found || !result.modeled ||
        result.yield != expect->find("yield")->as_bool() ||
        !trace_matches(host, *expect->find("trace"), &message)) {
      dg_ctx.fail(__FILE__, __LINE__,
                  std::string(item.first) + " ctor defaults vs " +
                      item.second + ": " + message);
      continue;
    }
    ++checked;
  }
  CHECK_EQ(checked, mapped.size());

  // Remaining three handlers have non-zero ctor defaults not represented by a
  // zero-field vector; assert their recovered default execution directly
  // (default host handles: root=1 save=2, advance/valid/applied=true).
  const HostConfig defaults;
  {
    bcs::CommandBytes cmd;
    REQUIRE(bcs::initialize_command("BCS_ChobiCommand_MarkTipAcquired", cmd));
    RecordingHost host(defaults);
    const bcs::ExecResult result = bcs::execute_handler(
        "BCS_ChobiCommand_MarkTipAcquired", cmd, host);
    CHECK(result.found && result.modeled && !result.yield);
    const std::vector<std::string> expected = {
        "call 0x144d56740 [cmd] -> 0x1",
        "call 0x144d56d30 [h:0x1] -> 0x2",
        "call 0x144e0dc30 [h:0x2, u64:0x0] -> 0x0",
    };
    CHECK(host.trace() == expected);
  }
  {
    bcs::CommandBytes cmd;
    REQUIRE(bcs::initialize_command("BCS_ChobiCommand_MarkPaintingSeen", cmd));
    RecordingHost host(defaults);
    const bcs::ExecResult result = bcs::execute_handler(
        "BCS_ChobiCommand_MarkPaintingSeen", cmd, host);
    CHECK(result.found && result.modeled && !result.yield);
    const std::vector<std::string> expected = {
        "call 0x144e1aa10 [u64:0x0] -> 0x1",
        "call 0x144d56740 [cmd] -> 0x1",
        "call 0x144d56d30 [h:0x1] -> 0x2",
        "call 0x144e0d7d0 [h:0x2, u64:0x0] -> 0x1",
        "call 0x144e06500 [h:0x2] -> 0x0",
    };
    CHECK(host.trace() == expected);
  }
  {
    bcs::CommandBytes cmd;
    REQUIRE(bcs::initialize_command("BCS_ChobiCommand_SetChallengeBGMLevel",
                                    cmd));
    RecordingHost host(defaults);
    const bcs::ExecResult result = bcs::execute_handler(
        "BCS_ChobiCommand_SetChallengeBGMLevel", cmd, host);
    CHECK(result.found && result.modeled && !result.yield);
    const std::vector<std::string> expected = {
        "call 0x144d56740 [cmd] -> 0x1",
        "call 0x144d56d30 [h:0x1] -> 0x2",
        "call 0x144e12700 [h:0x2, i32:0] -> 0x0",
    };
    CHECK(host.trace() == expected);
  }
}

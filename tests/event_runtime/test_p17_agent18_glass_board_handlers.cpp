// Task p17 (agent-18 helper slice) tests: recovered Execute semantics for 9
// glass/board BCS_ChobiCommand_* handlers, replayed against the independent
// Python oracle vectors in tests/vectors/p17_agent18_glass_board_vectors.json
// and the exe-derived catalog in
// analysis/gameplay/p17_agent18_glass_board_handlers.json.
//
// RecordingHost below mirrors tools/gameplay/p17_agent18_glass_board_probe.py
// (PyHost) bit-for-bit: every call / virtual-call / weak-object check / field
// load / store is recorded in the same canonical trace format, and direct
// command writes are compared as the final full 0x120 cmd_hex plus the
// oracle's ordered cmd_writes log.
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/save/json.hpp"
#include "dg/story/recovered_bcs_glass_board_handlers.hpp"
#include "test_framework.h"

#ifndef DG_EVENT_RUNTIME_SOURCE_DIR
#define DG_EVENT_RUNTIME_SOURCE_DIR "."
#endif

namespace {

namespace bcs = dg::story::recovered_bcs_glass_board;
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

std::string hex16_u64(uint64_t value) {
  char buffer[32];
  std::snprintf(buffer, sizeof(buffer), "0x%016llx",
                static_cast<unsigned long long>(value));
  return buffer;
}

std::string bytes_hex(const std::array<uint8_t, bcs::CommandBytes::kSize>& bytes) {
  static const char* kDigits = "0123456789abcdef";
  std::string out;
  out.reserve(bytes.size() * 2);
  for (uint8_t byte : bytes) {
    out.push_back(kDigits[byte >> 4]);
    out.push_back(kDigits[byte & 0x0Fu]);
  }
  return out;
}

// Exact mirror of fmt_arg() in tools/gameplay/p17_agent18_glass_board_probe.py.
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
  uint64_t ui_1e0 = 3;
  uint64_t ui_1e8 = 4;
  uint64_t placed_by1 = 5;
  uint64_t placed_by2 = 6;
  uint64_t glass = 7;
  uint64_t instance_owner = 8;
  uint64_t sound_owner = 9;
  uint64_t effect = 10;
  uint64_t world = 11;
  uint64_t scene = 12;
  int32_t scene_min = 3;
  uint64_t snapshot = 13;
  uint64_t cache_alloc = 14;
  uint64_t transformed = 15;
  uint64_t spawned = 16;
  uint32_t effect_duration_bits = 0x3f800000u;
  uint64_t fname_buf = 17;
  uint64_t ctx_actor = 18;
  bool gate = true;
  bool preview_ok = true;
  int32_t preview_min = 0;
  int32_t preview_max = 5;
  bool inner_ok = true;
  bool weak_valid = true;
  std::vector<uint64_t> weak_invalid;
  std::map<std::pair<uint64_t, uint32_t>, std::array<uint8_t, 8>> mem;
  std::map<uint64_t, uint64_t> call_returns;
};

HostConfig parse_host(const Json& host) {
  HostConfig cfg;
  auto read_u64 = [&](const char* key, uint64_t* target) {
    if (const Json* value = host.find(key)) {
      *target = hex_or_int_u64(*value);
    }
  };
  auto read_i32 = [&](const char* key, int32_t* target) {
    if (const Json* value = host.find(key)) {
      *target = static_cast<int32_t>(value->as_int(0));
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
  read_u64("ui_1e0", &cfg.ui_1e0);
  read_u64("ui_1e8", &cfg.ui_1e8);
  read_u64("placed_by1", &cfg.placed_by1);
  read_u64("placed_by2", &cfg.placed_by2);
  read_u64("glass", &cfg.glass);
  read_u64("instance_owner", &cfg.instance_owner);
  read_u64("sound_owner", &cfg.sound_owner);
  read_u64("effect", &cfg.effect);
  read_u64("world", &cfg.world);
  read_u64("scene", &cfg.scene);
  read_i32("scene_min", &cfg.scene_min);
  read_u64("snapshot", &cfg.snapshot);
  read_u64("cache_alloc", &cfg.cache_alloc);
  read_u64("transformed", &cfg.transformed);
  read_u64("spawned", &cfg.spawned);
  if (const Json* value = host.find("effect_duration_bits")) {
    cfg.effect_duration_bits = hex_or_int_u32(*value);
  }
  read_u64("fname_buf", &cfg.fname_buf);
  read_u64("ctx_actor", &cfg.ctx_actor);
  read_bool("gate", &cfg.gate);
  read_bool("preview_ok", &cfg.preview_ok);
  read_i32("preview_min", &cfg.preview_min);
  read_i32("preview_max", &cfg.preview_max);
  read_bool("inner_ok", &cfg.inner_ok);
  read_bool("weak_valid", &cfg.weak_valid);

  if (const Json* weak = host.find("weak_invalid")) {
    if (weak->is_array()) {
      for (const Json& item : weak->as_array()) {
        cfg.weak_invalid.push_back(hex_or_int_u64(item));
      }
    }
  }
  if (const Json* mem = host.find("mem")) {
    if (mem->is_array()) {
      for (const Json& entry : mem->as_array()) {
        const Json* object_json = entry.find("object");
        const Json* offset_json = entry.find("offset");
        const Json* kind_json = entry.find("kind");
        const Json* value_json = entry.find("value");
        if (object_json == nullptr || offset_json == nullptr ||
            kind_json == nullptr || value_json == nullptr) {
          continue;
        }
        const uint64_t object = hex_or_int_u64(*object_json);
        const uint32_t offset = hex_or_int_u32(*offset_json);
        const std::string& kind = kind_json->as_string();
        std::array<uint8_t, 8> cell{};
        if (kind == "u8") {
          cell[0] = static_cast<uint8_t>(hex_or_int_u64(*value_json) & 0xFFu);
        } else {
          const uint64_t raw = hex_or_int_u64(*value_json);
          for (int i = 0; i < 8; ++i) {
            cell[static_cast<std::size_t>(i)] =
                static_cast<uint8_t>((raw >> (8 * i)) & 0xFFu);
          }
        }
        cfg.mem[std::make_pair(object, offset)] = cell;
      }
    }
  }
  if (const Json* returns = host.find("call_returns")) {
    if (returns->is_object()) {
      for (const auto& kv : returns->as_object()) {
        cfg.call_returns[std::stoull(kv.first, nullptr, 0)] =
            hex_or_int_u64(kv.second);
      }
    }
  }
  return cfg;
}

// Mirrors PyHost in tools/gameplay/p17_agent18_glass_board_probe.py.
class RecordingHost final : public bcs::Host {
 public:
  explicit RecordingHost(const HostConfig& cfg) : cfg_(cfg) {}

  const std::vector<std::string>& trace() const { return trace_; }

  bcs::Result call(uint64_t va, const std::vector<bcs::Arg>& args) override {
    uint64_t result = 0;
    if (va == 0x144d56740ULL) {
      result = cfg_.root;
    } else if (va == 0x144d56d30ULL) {
      result = cfg_.save;
    } else if (va == 0x144d56ca0ULL) {
      result = cfg_.ui_1e0;
    } else if (va == 0x144d56dc0ULL) {
      result = cfg_.ui_1e8;
    } else if (va == 0x144d56cb0ULL) {
      result = cfg_.placed_by1;
    } else if (va == 0x144d56c10ULL) {
      result = cfg_.placed_by2;
    } else if (va == 0x144e09f50ULL) {
      result = cfg_.glass;
    } else if (va == 0x144c31740ULL) {
      result = cfg_.instance_owner;
    } else if (va == 0x142e45f70ULL) {
      result = cfg_.sound_owner;
    } else if (va == 0x144484390ULL) {
      result = cfg_.effect;
    } else if (va == 0x144d37810ULL) {
      result = cfg_.cache_alloc;
    } else if (va == 0x14115d520ULL) {
      result = cfg_.snapshot;
    } else if (va == 0x14125cb50ULL) {
      result = cfg_.transformed;
    } else if (va == 0x142a07040ULL) {
      result = cfg_.spawned;
    } else if (va == 0x144c43c60ULL) {
      result = cfg_.effect_duration_bits;
    } else if (va == 0x141303e40ULL) {
      result = cfg_.fname_buf;
    } else if (va == 0x144d49b10ULL) {
      result = cfg_.scene;
    } else if (va == 0x142884850ULL) {
      result = cfg_.ctx_actor;
    } else {
      const auto it = cfg_.call_returns.find(va);
      if (it != cfg_.call_returns.end()) {
        result = it->second;
      }
    }
    trace_.push_back("call " + hex_u64(va) + " " + format_args(args) +
                     " -> " + hex_u64(result));
    return bcs::Result{result};
  }

  bcs::Result call_with_context(uint64_t va, const std::vector<bcs::Arg>& args,
                                bcs::CommandBytes& cmd) override {
    if (va != 0x144e17910ULL) {
      return call(va, args);
    }
    cmd.set_i32(0xd0, -1);
    cmd.set_i32(0xd4, -1);
    uint64_t result = 0;
    if (cfg_.preview_ok) {
      cmd.set_i32(0xd0, cfg_.preview_min);
      cmd.set_i32(0xd4, cfg_.preview_max);
      result = 1;
    }
    trace_.push_back("call " + hex_u64(va) + " " + format_args(args) +
                     " -> " + hex_u64(result));
    return bcs::Result{result};
  }

  bcs::Result virtual_call(uint64_t object, uint32_t vtable_slot,
                           const std::vector<bcs::Arg>& args) override {
    const uint64_t result =
        (vtable_slot == 0x3c8u && cfg_.inner_ok) ? 1u : 0u;
    trace_.push_back("vcall h:" + hex_u64(object) + " " +
                     hex_u64(vtable_slot) + " " + format_args(args) +
                     " -> " + hex_u64(result));
    return bcs::Result{result};
  }

  bcs::Result virtual_call_on_command(bcs::CommandBytes& cmd,
                                      uint32_t vtable_slot,
                                      const std::vector<bcs::Arg>& args) override {
    if (vtable_slot == 0x170u) {
      const uint64_t result = cfg_.world;
      trace_.push_back("vcmd " + hex_u64(vtable_slot) + " " +
                       format_args(args) + " -> " + hex_u64(result));
      return bcs::Result{result};
    }
    if (vtable_slot == 0x2e8u) {
      const int32_t ec =
          (cfg_.world != 0 && cfg_.scene != 0) ? cfg_.scene_min : -1;
      cmd.set_i32(0xec, ec);
      const uint64_t target =
          (!args.empty() && args[0].kind == bcs::ArgKind::Handle) ? args[0].u : 0;
      if (target != 0) {
        cmd.set_u32(0xf0, silent_u32(target, 0x12c));
      }
      trace_.push_back("vcmd " + hex_u64(vtable_slot) + " " +
                       format_args(args) + " -> 0x0");
      return bcs::Result{0};
    }
    trace_.push_back("vcmd " + hex_u64(vtable_slot) + " " + format_args(args) +
                     " -> 0x0");
    return bcs::Result{0};
  }

  bool global_retain_gate() override { return cfg_.gate; }

  bool weak_object_valid(uint64_t object) override {
    bool invalid = false;
    for (uint64_t value : cfg_.weak_invalid) {
      if (value == object) {
        invalid = true;
        break;
      }
    }
    const bool result = cfg_.weak_valid && !invalid;
    trace_.push_back("weak h:" + hex_u64(object) + " -> " +
                     (result ? "true" : "false"));
    return result;
  }

  uint8_t load_u8(uint64_t object, uint32_t offset) override {
    const std::array<uint8_t, 8> cell = read_cell(object, offset);
    const uint8_t value = cell[0];
    trace_.push_back("load8 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " -> u8:" + hex_u64(value));
    return value;
  }

  uint32_t load_u32(uint64_t object, uint32_t offset) override {
    const std::array<uint8_t, 8> cell = read_cell(object, offset);
    const uint32_t value =
        static_cast<uint32_t>(cell[0]) |
        (static_cast<uint32_t>(cell[1]) << 8) |
        (static_cast<uint32_t>(cell[2]) << 16) |
        (static_cast<uint32_t>(cell[3]) << 24);
    trace_.push_back("load32 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " -> u32:" + hex_u64(value));
    return value;
  }

  uint64_t load_u64(uint64_t object, uint32_t offset) override {
    const std::array<uint8_t, 8> cell = read_cell(object, offset);
    uint64_t value = 0;
    for (int i = 7; i >= 0; --i) {
      value = (value << 8) | cell[static_cast<std::size_t>(i)];
    }
    trace_.push_back("load64 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " -> " + hex_u64(value));
    return value;
  }

  double load_f64(uint64_t object, uint32_t offset) override {
    const std::array<uint8_t, 8> cell = read_cell(object, offset);
    uint64_t bits = 0;
    for (int i = 7; i >= 0; --i) {
      bits = (bits << 8) | cell[static_cast<std::size_t>(i)];
    }
    double value = 0.0;
    std::memcpy(&value, &bits, sizeof(value));
    trace_.push_back("loadf64 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " -> f64:" + hex16_u64(bits));
    return value;
  }

  void store_u64(uint64_t object, uint32_t offset, uint64_t value) override {
    std::array<uint8_t, 8> cell{};
    for (int i = 0; i < 8; ++i) {
      cell[static_cast<std::size_t>(i)] =
          static_cast<uint8_t>((value >> (8 * i)) & 0xFFu);
    }
    cfg_.mem[std::make_pair(object, offset)] = cell;
    trace_.push_back("store64 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " = " + hex_u64(value));
  }

  void store_f64(uint64_t object, uint32_t offset, double value) override {
    uint64_t bits = 0;
    std::memcpy(&bits, &value, sizeof(bits));
    std::array<uint8_t, 8> cell{};
    for (int i = 0; i < 8; ++i) {
      cell[static_cast<std::size_t>(i)] =
          static_cast<uint8_t>((bits >> (8 * i)) & 0xFFu);
    }
    cfg_.mem[std::make_pair(object, offset)] = cell;
    trace_.push_back("storef64 h:" + hex_u64(object) + " +" + hex_u64(offset) +
                     " = f64:" + hex16_u64(bits));
  }

 private:
  std::array<uint8_t, 8> read_cell(uint64_t object, uint32_t offset) const {
    const auto it = cfg_.mem.find(std::make_pair(object, offset));
    if (it == cfg_.mem.end()) {
      return std::array<uint8_t, 8>{};
    }
    return it->second;
  }

  uint32_t silent_u32(uint64_t object, uint32_t offset) const {
    const std::array<uint8_t, 8> cell = read_cell(object, offset);
    return static_cast<uint32_t>(cell[0]) |
           (static_cast<uint32_t>(cell[1]) << 8) |
           (static_cast<uint32_t>(cell[2]) << 16) |
           (static_cast<uint32_t>(cell[3]) << 24);
  }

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

// Replays one oracle cmd_writes record ({offset, kind, value}) onto cmd.
void apply_cmd_write(bcs::CommandBytes& cmd, const Json& write) {
  const Json* offset_json = write.find("offset");
  const Json* kind_json = write.find("kind");
  const Json* value_json = write.find("value");
  if (offset_json == nullptr || kind_json == nullptr || value_json == nullptr) {
    return;
  }
  const std::size_t offset =
      static_cast<std::size_t>(std::stoul(offset_json->as_string(), nullptr, 16));
  const std::string& kind = kind_json->as_string();
  const uint64_t value = hex_or_int_u64(*value_json);
  if (kind == "u8") {
    cmd.set_u8(offset, static_cast<uint8_t>(value & 0xFFu));
  } else if (kind == "u32") {
    cmd.set_u32(offset, static_cast<uint32_t>(value & 0xFFFFFFFFu));
  } else if (kind == "i32") {
    cmd.set_i32(offset, static_cast<int32_t>(static_cast<uint32_t>(value)));
  } else if (kind == "u64") {
    cmd.set_u64(offset, value);
  } else if (kind == "f64") {
    double d = 0.0;
    std::memcpy(&d, &value, sizeof(d));
    cmd.set_f64(offset, d);
  }
}

bcs::CommandBytes build_cmd_fields(const Json& fields) {
  bcs::CommandBytes cmd;
  for (const Json& field : fields.as_array()) {
    apply_cmd_field(cmd, field);
  }
  return cmd;
}

bool verify_cmd_writes_consistency(const Json& vector, std::string* message) {
  bcs::CommandBytes reconstructed =
      build_cmd_fields(*vector.find("cmd_fields"));
  const Json* expect = vector.find("expect");
  const Json* writes = expect == nullptr ? nullptr : expect->find("cmd_writes");
  if (writes == nullptr || !writes->is_array()) {
    *message = "cmd_writes missing";
    return false;
  }
  for (const Json& write : writes->as_array()) {
    apply_cmd_write(reconstructed, write);
  }
  const std::string& expected_hex =
      vector.find("expect")->find("cmd_hex")->as_string();
  const std::string actual_hex = bytes_hex(reconstructed.bytes);
  if (actual_hex != expected_hex) {
    *message = "cmd_writes replay mismatch: replay=" + actual_hex +
               " cmd_hex=" + expected_hex;
    return false;
  }
  return true;
}

const char* return_contract_name(bcs::ReturnContract contract) {
  switch (contract) {
    case bcs::ReturnContract::ConstantFalse:
      return "constant_false";
    case bcs::ReturnContract::ConditionalYield:
      return "conditional_yield";
  }
  return "?";
}

bool load_vectors(Json* doc, std::string* error) {
  if (!load_json_file("tests/vectors/p17_agent18_glass_board_vectors.json", doc,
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
  return load_json_file("analysis/gameplay/p17_agent18_glass_board_handlers.json",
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

TEST_CASE("p17_agent18.handler_table") {
  const std::vector<bcs::HandlerInfo>& table = bcs::handlers();
  CHECK_EQ(table.size(), std::size_t(9));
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
  CHECK(bcs::find_handler("BCS_ChobiCommand_AddCoin") == nullptr);

  // Unknown commands are refused without any host or command side effect.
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

TEST_CASE("p17_agent18.manifest_catalog_matches_module") {
  Json manifest;
  std::string error;
  REQUIRE(load_manifest(&manifest, &error));

  const Json* schema = manifest.find("schema");
  REQUIRE(schema != nullptr);
  CHECK_EQ(schema->as_string(),
           std::string("p17_agent18_glass_board_handlers/v1"));
  const Json* scope = manifest.find("scope");
  REQUIRE(scope != nullptr && scope->is_object());
  CHECK_EQ(scope->find("bcs_chobi_command_total")->as_int(), int64_t{157});
  CHECK_EQ(scope->find("modeled")->as_int(), int64_t{9});
  CHECK_EQ(scope->find("ctored")->as_int(), int64_t{9});
  CHECK_EQ(scope->find("classes")->size(), std::size_t(9));
  const Json* verification = manifest.find("verification");
  REQUIRE(verification != nullptr);
  CHECK_EQ(verification->find("failures")->as_int(), int64_t{0});

  const Json* discrepancies = manifest.find("p09_schema_discrepancies");
  REQUIRE(discrepancies != nullptr && discrepancies->is_array());
  CHECK_EQ(discrepancies->size(), std::size_t(2));

  const Json* host_contract = manifest.find("host_contract");
  REQUIRE(host_contract != nullptr && host_contract->is_object());
  const Json* call_returns = host_contract->find("special_call_returns");
  REQUIRE(call_returns != nullptr && call_returns->is_object());
  CHECK(call_returns->find("0x144d56740") != nullptr);
  CHECK(call_returns->find("0x144dc5aa0") == nullptr);
  const Json* call_notes = host_contract->find("special_call_notes");
  REQUIRE(call_notes != nullptr && call_notes->is_object());
  CHECK(call_notes->find("0x144e17910") != nullptr);
  CHECK(call_notes->find("0x144d697b0") != nullptr);

  const Json* handlers_json = manifest.find("handlers");
  REQUIRE(handlers_json != nullptr && handlers_json->is_array());
  CHECK_EQ(handlers_json->size(), std::size_t(9));

  const std::vector<bcs::HandlerInfo>& table = bcs::handlers();
  std::size_t modeled_count = 0;
  for (const Json& entry : handlers_json->as_array()) {
    const Json* class_json = entry.find("class");
    const Json* modeled_json = entry.find("modeled");
    REQUIRE(class_json != nullptr && modeled_json != nullptr);
    const std::string& class_name = class_json->as_string();
    CHECK(class_name.rfind("BCS_ChobiCommand_", 0) == 0);
    if (!modeled_json->as_bool()) {
      continue;
    }
    ++modeled_count;
    const bcs::HandlerInfo* info = bcs::find_handler(class_name);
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
  }
  CHECK_EQ(modeled_count, table.size());
  CHECK_EQ(modeled_count, std::size_t(9));

  // The three handlers whose ctor defaults are non-zero / non-trivial are
  // represented in the manifest ctor_defaults array.
  for (const Json& entry : handlers_json->as_array()) {
    const std::string& short_name = entry.find("short_name")->as_string();
    const Json* defaults = entry.find("ctor_defaults");
    REQUIRE(defaults != nullptr && defaults->is_array());
    if (short_name == "RemoveAllGlasses") {
      CHECK_EQ(defaults->size(), std::size_t(0));
    } else {
      CHECK(defaults->size() >= std::size_t(1));
    }
  }
}

TEST_CASE("p17_agent18.ctor_defaults_and_zeroing") {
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
                  class_name +
                      ": initialize_command bytes differ from manifest ctor_defaults");
    }
  }
  CHECK_EQ(checked, std::size_t(9));

  // initialize_command refuses unknown classes and leaves bytes untouched.
  bcs::CommandBytes untouched;
  untouched.bytes.fill(0xA5);
  const bcs::CommandBytes before = untouched;
  CHECK(!bcs::initialize_command("BCS_ChobiCommand_AddCoin", untouched));
  CHECK(untouched.bytes == before.bytes);
  CHECK(!bcs::initialize_command("NotAHandler", untouched));
  CHECK(untouched.bytes == before.bytes);
}

TEST_CASE("p17_agent18.handler_vectors") {
  Json vectors_doc;
  std::string error;
  REQUIRE(load_vectors(&vectors_doc, &error));

  const Json* schema = vectors_doc.find("schema");
  REQUIRE(schema != nullptr);
  CHECK_EQ(schema->as_string(),
           std::string("p17_agent18_glass_board_vectors/v1"));
  const Json* vectors = vectors_doc.find("vectors");
  REQUIRE(vectors != nullptr && vectors->is_array());
  CHECK_EQ(vectors_doc.find("handler_count")->as_int(), int64_t{9});
  CHECK_EQ(vectors_doc.find("count")->as_int(), int64_t{105});
  CHECK_EQ(vectors->size(), std::size_t(105));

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
    const Json* fields = vector.find("cmd_fields");
    REQUIRE(fields != nullptr && fields->is_array());

    const Json* expect = vector.find("expect");
    REQUIRE(expect != nullptr);
    const bool expect_yield = expect->find("yield")->as_bool();
    const Json* expected_trace = expect->find("trace");
    const std::string& expected_hex = expect->find("cmd_hex")->as_string();

    // The oracle cmd_writes log must reconstruct the final cmd_hex exactly.
    std::string consistency_message;
    if (!verify_cmd_writes_consistency(vector, &consistency_message)) {
      ++mismatches;
      dg_ctx.fail(__FILE__, __LINE__, id + ": " + consistency_message);
    }

    bcs::CommandBytes cmd = build_cmd_fields(*fields);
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
    const std::string actual_hex = bytes_hex(cmd.bytes);
    if (actual_hex != expected_hex) {
      ++mismatches;
      dg_ctx.fail(__FILE__, __LINE__,
                  id + ": cmd_hex mismatch\n  expected: " + expected_hex +
                      "\n  actual:   " + actual_hex);
    }

    // Determinism: an identical replay from the initial bytes yields an
    // identical canonical trace and final command bytes.
    bcs::CommandBytes replay_cmd = build_cmd_fields(*fields);
    RecordingHost replay_host(cfg);
    const bcs::ExecResult replay =
        bcs::execute_handler(class_name, replay_cmd, replay_host);
    if (replay.found != result.found || replay.modeled != result.modeled ||
        replay.yield != result.yield ||
        replay_host.trace() != host.trace() ||
        replay_cmd.bytes != cmd.bytes) {
      ++mismatches;
      dg_ctx.fail(__FILE__, __LINE__, id + ": non-deterministic replay");
    }
  }
  CHECK_EQ(executed, std::size_t(105));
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

TEST_CASE("p17_agent18.ctor_defaults_drive_execute") {
  Json vectors_doc;
  std::string error;
  REQUIRE(load_vectors(&vectors_doc, &error));

  // For all 9 handlers, vectors whose cmd_fields exactly equal the recovered
  // ctor default bytes: initialize_command() must reproduce the same trace,
  // yield and final cmd_hex as applying those fields explicitly.
  const std::vector<std::pair<const char*, const char*>> mapped = {
      {"BCS_ChobiCommand_AddGlass", "AddGlass__ctor_defaults"},
      {"BCS_ChobiCommand_ArrangeGlassesSymmetric",
       "ArrangeGlassesSymmetric__ok_default"},
      {"BCS_ChobiCommand_BreakAllGlasses",
       "BreakAllGlasses__ctor_defaults_spawn"},
      {"BCS_ChobiCommand_CountUpFamAlcoholMax",
       "CountUpFamAlcoholMax__ctor_defaults"},
      {"BCS_ChobiCommand_HideBoard", "HideBoard__ctor_defaults"},
      {"BCS_ChobiCommand_RemoveAllGlasses",
       "RemoveAllGlasses__ctor_defaults"},
      {"BCS_ChobiCommand_SetGlassLabel", "SetGlassLabel__ctor_defaults"},
      {"BCS_ChobiCommand_ShowBoard", "ShowBoard__ctor_defaults"},
      {"BCS_ChobiCommand_ShowBoardPlayerAlcoholMaxPreview",
       "ShowBoardPlayerAlcoholMaxPreview__ctor_defaults"},
  };
  CHECK_EQ(mapped.size(), std::size_t(9));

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
    const bcs::CommandBytes expected_cmd =
        build_cmd_fields(*vector->find("cmd_fields"));
    if (cmd.bytes != expected_cmd.bytes) {
      dg_ctx.fail(__FILE__, __LINE__,
                  std::string(item.first) +
                      ": ctor defaults differ from vector cmd_fields");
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
        !trace_matches(host, *expect->find("trace"), &message) ||
        bytes_hex(cmd.bytes) != expect->find("cmd_hex")->as_string()) {
      dg_ctx.fail(__FILE__, __LINE__,
                  std::string(item.first) + " ctor defaults vs " +
                      item.second + ": " + message);
      continue;
    }
    ++checked;
  }
  CHECK_EQ(checked, mapped.size());
}

// p16 agent-51: thin JSONL conformance harness for the recovered native
// search/collection rules (p06 U01/U02/U04/U09).
//
// Reads one JSON object per input line: {"id","group","inputs"} and writes
// one JSON object per output line: {"id","output"} (or {"id","error"}).
// The Python driver tools/gameplay/p16_agent51_search_conformance.py builds
// the inputs, runs this executable and performs strict differential compares.
// This adapter contains no expected values and no business logic beyond
// input/output translation to the public native_* API in search_collection.h.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/data/json.h"
#include "gameplay/search_collection.h"

using dg::gameplay::data::JsonValue;
using namespace dg::gameplay::search;

namespace {

// ---------------------------------------------------------------------------
// JSON input helpers (the strict gameplay reader rejects bare Infinity/NaN,
// so the Python driver encodes non-finite rates as marker strings).
// ---------------------------------------------------------------------------

const JsonValue* field(const JsonValue& obj, const char* key) { return obj.find(key); }

int jint(const JsonValue& obj, const char* key, int fallback = 0) {
    const JsonValue* v = field(obj, key);
    if (v == nullptr || v->is_null()) return fallback;
    int out = fallback;
    if (v->is_number() && v->as_int(out)) return out;
    if (v->is_bool()) return v->as_bool() ? 1 : 0;
    return fallback;
}

bool jbool(const JsonValue& obj, const char* key, bool fallback = false) {
    const JsonValue* v = field(obj, key);
    if (v == nullptr || v->is_null()) return fallback;
    if (v->is_bool()) return v->as_bool();
    if (v->is_number()) return v->as_number() != 0.0;
    if (v->is_string()) return !v->as_string().empty();
    return fallback;
}

std::uint64_t parse_int_literal(const std::string& text) {
    if (text.empty()) return 0;
    try {
        return std::stoull(text, nullptr, 0);
    } catch (...) {
        return 0;
    }
}

std::uint64_t ju64(const JsonValue& obj, const char* key, std::uint64_t fallback = 0) {
    const JsonValue* v = field(obj, key);
    if (v == nullptr || v->is_null()) return fallback;
    if (v->is_number()) {
        const double n = v->as_number();
        if (n < 0.0) return fallback;
        return static_cast<std::uint64_t>(n);
    }
    if (v->is_string()) return parse_int_literal(v->as_string());
    return fallback;
}

double jdouble(const JsonValue& obj, const char* key, double fallback = 0.0) {
    const JsonValue* v = field(obj, key);
    if (v == nullptr || v->is_null()) return fallback;
    if (v->is_number()) return v->as_number();
    if (v->is_string()) {
        const std::string& s = v->as_string();
        if (s == "__Infinity__") return std::numeric_limits<double>::infinity();
        if (s == "__NegInfinity__") return -std::numeric_limits<double>::infinity();
        if (s == "__NaN__") return std::numeric_limits<double>::quiet_NaN();
        try {
            return std::stod(s);
        } catch (...) {
            return fallback;
        }
    }
    return fallback;
}

std::vector<int> jint_array(const JsonValue& obj, const char* key) {
    std::vector<int> out;
    const JsonValue* v = field(obj, key);
    if (v == nullptr || !v->is_array()) return out;
    for (const auto& item : v->as_array()) {
        int x = 0;
        if (item.is_number() && item.as_int(x)) out.push_back(x);
    }
    return out;
}

std::vector<std::uint64_t> ju64_array(const JsonValue& obj, const char* key) {
    std::vector<std::uint64_t> out;
    const JsonValue* v = field(obj, key);
    if (v == nullptr || !v->is_array()) return out;
    for (const auto& item : v->as_array()) {
        if (item.is_number()) {
            out.push_back(static_cast<std::uint64_t>(item.as_number()));
        } else if (item.is_string()) {
            out.push_back(parse_int_literal(item.as_string()));
        }
    }
    return out;
}

std::vector<std::uint8_t> jbyte_array(const JsonValue& array_value) {
    std::vector<std::uint8_t> out;
    if (!array_value.is_array()) return out;
    for (const auto& item : array_value.as_array()) {
        int x = 0;
        if (item.is_number() && item.as_int(x)) out.push_back(static_cast<std::uint8_t>(x & 0xFF));
    }
    return out;
}

std::vector<std::uint8_t> parse_hex_bytes(const std::string& hex) {
    std::vector<std::uint8_t> out;
    auto nibble = [](char c) -> int {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        return -1;
    };
    for (std::size_t i = 0; i + 1 < hex.size(); i += 2) {
        const int hi = nibble(hex[i]);
        const int lo = nibble(hex[i + 1]);
        if (hi < 0 || lo < 0) break;
        out.push_back(static_cast<std::uint8_t>((hi << 4) | lo));
    }
    return out;
}

NativeAcquireGate parse_gate(const JsonValue& inputs) {
    NativeAcquireGate gate;
    const JsonValue* v = field(inputs, "gate_bytes_hex");
    if (v == nullptr || !v->is_string()) return gate;
    std::vector<std::uint8_t> bytes = parse_hex_bytes(v->as_string());
    if (bytes.size() < 52) bytes.resize(52, 0);
    float f0 = 0.0f;
    int d4 = 0, d8 = 0, d12 = 0, d16 = 0, d48 = 0;
    std::memcpy(&f0, bytes.data() + 0, sizeof(float));
    std::memcpy(&d4, bytes.data() + 4, 4);
    std::memcpy(&d8, bytes.data() + 8, 4);
    std::memcpy(&d12, bytes.data() + 12, 4);
    std::memcpy(&d16, bytes.data() + 16, 4);
    std::memcpy(&d48, bytes.data() + 48, 4);
    gate.f0 = f0;
    gate.d4 = d4;
    gate.d8 = d8;
    gate.d12 = d12;
    gate.d16 = d16;
    gate.d48 = d48;
    return gate;
}

NativeDrawInput parse_draw_input(const JsonValue& inputs) {
    NativeDrawInput in;
    in.seed_state = static_cast<std::uint32_t>(ju64(inputs, "seed_state"));
    const JsonValue* rand_value = field(inputs, "rand_value");
    if (rand_value != nullptr && !rand_value->is_null()) {
        in.seed_state = static_cast<std::uint32_t>(ju64(inputs, "rand_value"));
    }
    in.param3_byte = static_cast<std::uint8_t>(jint(inputs, "param3_byte") & 0xFF);
    in.level = jint(inputs, "level");
    in.phase = jint(inputs, "phase");
    in.final_level_flag = jbool(inputs, "final_level_flag");
    in.flag_satisfied = jbool(inputs, "flag_satisfied");
    if (const JsonValue* ld = field(inputs, "level_data")) {
        if (ld->is_object()) {
            in.level_data.limit = jint(*ld, "limit");
            in.level_data.weight_cap = jint(*ld, "weight_cap");
            if (const JsonValue* bytes = field(*ld, "bytes")) {
                in.level_data.bytes = jbyte_array(*bytes);
            }
        }
    }
    if (const JsonValue* spots = field(inputs, "spots")) {
        if (spots->is_array()) {
            for (const auto& spot : spots->as_array()) {
                NativeDrawSpot s;
                s.id = field(spot, "id") != nullptr ? ju64(spot, "id") : ju64(spot, "obj_id");
                s.category = jint(spot, "category");
                s.weight = jint(spot, "weight");
                s.group_key = ju64(spot, "group_key");
                s.mode = jint(spot, "mode");
                s.enabled = jbool(spot, "enabled", true);
                s.min_level = jint(spot, "min_level");
                s.min_phase = jint(spot, "min_phase");
                s.final_gate = jbool(spot, "final_gate");
                s.required_flag = jbool(spot, "required_flag");
                s.challenge_gate = jbool(spot, "challenge_gate");
                s.stage_list = jint_array(spot, "stage_list");
                if (const JsonValue* appear = field(spot, "appearon")) {
                    s.appear_on = jbyte_array(*appear);
                }
                s.appearon_flag = jint(spot, "appearon_flag");
                s.acquired_count = jint(spot, "acquired_count");
                s.required_soul_ids = ju64_array(spot, "required_soul_ids");
                in.spots.push_back(std::move(s));
            }
        }
    }
    if (const JsonValue* counts = field(inputs, "required_soul_counts")) {
        if (counts->is_object()) {
            for (const auto& kv : counts->as_object()) {
                int count = 0;
                if (kv.second.is_number()) kv.second.as_int(count);
                in.acquired_soul_counts[parse_int_literal(kv.first)] = count;
            }
        }
    }
    return in;
}

// ---------------------------------------------------------------------------
// JSON output helpers
// ---------------------------------------------------------------------------

std::string jstr(std::string_view s) {
    std::string out;
    out.push_back('"');
    for (const char c : s) {
        const unsigned char u = static_cast<unsigned char>(c);
        if (c == '"' || c == '\\') {
            out.push_back('\\');
            out.push_back(c);
        } else if (c == '\n') {
            out += "\\n";
        } else if (u < 0x20) {
            static const char hex[] = "0123456789abcdef";
            out += "\\u00";
            out.push_back(hex[(u >> 4) & 0xF]);
            out.push_back(hex[u & 0xF]);
        } else {
            out.push_back(c);
        }
    }
    out.push_back('"');
    return out;
}

std::string jbool(bool value) { return value ? "true" : "false"; }

std::string join_items(const std::vector<std::string>& items) {
    std::string out = "[";
    for (std::size_t i = 0; i < items.size(); ++i) {
        if (i != 0) out.push_back(',');
        out += items[i];
    }
    out.push_back(']');
    return out;
}

std::string jarr_u64(const std::vector<std::uint64_t>& values) {
    std::vector<std::string> items;
    items.reserve(values.size());
    for (std::uint64_t v : values) items.push_back(std::to_string(v));
    return join_items(items);
}

std::string jarr_records(const std::vector<NativeDrawRecord>& records) {
    std::vector<std::string> items;
    items.reserve(records.size());
    for (const auto& rec : records) {
        items.push_back("{\"byte\":" + std::to_string(rec.byte) +
                        ",\"id\":" + std::to_string(rec.id) + "}");
    }
    return join_items(items);
}

// ---------------------------------------------------------------------------
// Group handlers
// ---------------------------------------------------------------------------

std::string handle_required_coin(const JsonValue& inputs) {
    const int required_field = jint(inputs, "required_coin_field");
    const double multiplier = jdouble(inputs, "multiplier", 1.0);
    return "{\"required_coin\":" + std::to_string(native_required_coin(required_field, multiplier)) + "}";
}

std::string handle_acquire(const JsonValue& inputs) {
    NativeAcquireInput in;
    in.soul_id = ju64(inputs, "soul_id");
    in.soul_present = jbool(inputs, "soul_present", true);
    in.soul_enabled = jbool(inputs, "soul_enabled", true);
    in.category = jint(inputs, "soul_category");
    in.acquired_count_before = jint(inputs, "acquired_count_before");
    in.required_coin_field = jint(inputs, "required_coin_field");
    in.multiplier = jdouble(inputs, "multiplier", 1.0);
    in.coins_before = jint(inputs, "coins_before");
    in.recent_before = ju64_array(inputs, "recent_before");
    in.gate = parse_gate(inputs);
    const NativeAcquireOutput out = native_acquire_soul(in);
    std::string coin_calls = "[]";
    if (out.set_coin_called) {
        coin_calls = "[{\"old\":" + std::to_string(out.set_coin_old) +
                     ",\"arg\":" + std::to_string(out.set_coin_arg) +
                     ",\"new\":" + std::to_string(out.set_coin_new) + "}]";
    }
    return std::string("{\"ok\":") + jbool(out.ok) +
           ",\"coins_after\":" + std::to_string(out.coins_after) +
           ",\"required_coin\":" + std::to_string(out.required_coin) +
           ",\"map_count_after\":" + std::to_string(out.map_count_after) +
           ",\"recent_ids_after\":" + jarr_u64(out.recent_ids_after) +
           ",\"spawn_ids_after\":" + jarr_u64(out.spawn_ids_after) +
           ",\"broadcast_calls\":" + std::to_string(out.broadcast_calls) +
           ",\"set_coin_calls\":" + coin_calls + "}";
}

std::string handle_eligibility(const JsonValue& inputs) {
    const JsonValue* obj = field(inputs, "object");
    NativeEligibilityObject object;
    if (obj != nullptr && obj->is_object()) {
        object.enabled = jbool(*obj, "enabled", true);
        object.category = jint(*obj, "category");
        object.min_level = jint(*obj, "min_level");
        object.stage_list = jint_array(*obj, "stage_list");
        object.min_phase = jint(*obj, "min_phase");
        object.required_soul_ids = ju64_array(*obj, "required_soul_ids");
        object.required_flag = jbool(*obj, "required_flag");
        object.final_gate = jbool(*obj, "final_gate");
        object.challenge_gate = jbool(*obj, "challenge_gate");
    }
    NativeEligibilityInput in;
    in.level = jint(inputs, "level");
    in.phase = jint(inputs, "phase");
    in.acquired_value = jint(inputs, "acquired_value");
    in.final_level_flag = jbool(inputs, "final_level_flag");
    in.flag_satisfied = jbool(inputs, "flag_satisfied");
    if (const JsonValue* counts = field(inputs, "required_soul_counts")) {
        if (counts->is_object()) {
            for (const auto& kv : counts->as_object()) {
                int count = 0;
                if (kv.second.is_number()) kv.second.as_int(count);
                in.required_soul_counts[parse_int_literal(kv.first)] = count;
            }
        }
    }
    const NativeEligibilityOutcome out = native_soul_eligibility(object, in);
    return std::string("{\"return_al\":") + (out.eligible ? "1" : "0") +
           ",\"challenge_gate_blocked\":" + jbool(out.challenge_gate_blocked) + "}";
}

std::string handle_draw(const JsonValue& inputs) {
    const NativeDrawInput in = parse_draw_input(inputs);
    const NativeDrawOutput out = native_draw_search_assignments(in);
    return "{\"records\":" + jarr_records(out.records) +
           ",\"final_state\":" + std::to_string(out.final_state) + "}";
}

std::string handle_build(const JsonValue& inputs) {
    const NativeDrawInput in = parse_draw_input(inputs);
    std::map<std::uint64_t, std::uint64_t> slot_values;
    if (const JsonValue* slots = field(inputs, "slot_values")) {
        if (slots->is_object()) {
            for (const auto& kv : slots->as_object()) {
                const std::uint64_t key = parse_int_literal(kv.first);
                std::uint64_t value = 0;
                if (kv.second.is_string()) {
                    value = parse_int_literal(kv.second.as_string());
                } else if (kv.second.is_object()) {
                    value = ju64(kv.second, "value");
                } else if (kv.second.is_number()) {
                    value = static_cast<std::uint64_t>(kv.second.as_number());
                }
                slot_values[key] = value;
            }
        }
    }
    const NativeBuildOutput out = native_build_search_assignments(in, slot_values);
    return "{\"records\":" + jarr_records(out.records) +
           ",\"mapped_values\":" + jarr_u64(out.mapped_values) +
           ",\"final_state\":" + std::to_string(out.final_state) +
           ",\"rand_calls\":" + std::to_string(out.rand_calls) +
           ",\"seed_pair_equal\":" + jbool(out.seed_pair_equal) + "}";
}

std::string handle_on_update_alcohol(const JsonValue& inputs) {
    NativeAlcoholRule rule;
    rule.alcohol_current = jint(inputs, "alcohol_current", jint(inputs, "alcohol_current_124"));
    rule.denominator = jint(inputs, "denominator", 5);
    rule.max_search_count = jint(inputs, "max_search_count", 4);
    int max_search_count = jint(inputs, "max_search_count", 4);
    int current_search_count = jint(inputs, "current_search_count", max_search_count);
    const bool flag_1f2 = jbool(inputs, "flag_1f2", false);
    const bool flag_213 = jbool(inputs, "flag_213", false);
    const bool drinker_ready = jbool(inputs, "drinker_ready", true);
    const NativeCounterOutcome out = native_on_update_alcohol(
        rule, max_search_count, current_search_count, flag_1f2, flag_213, drinker_ready);
    return std::string("{\"skipped\":") + jbool(out.skipped) +
           ",\"changed\":" + jbool(out.changed) +
           ",\"max_changed\":" + jbool(out.max_changed) +
           ",\"current_changed\":" + jbool(out.current_changed) +
           ",\"old_max\":" + std::to_string(out.old_max) +
           ",\"new_max\":" + std::to_string(out.new_max) +
           ",\"old_current\":" + std::to_string(out.old_current) +
           ",\"new_current\":" + std::to_string(out.new_current) + "}";
}

std::string handle_reduce(const JsonValue& inputs) {
    int current = jint(inputs, "current_search_count");
    bool skip = jbool(inputs, "skip_next_cost_reduction", false);
    const NativeCounterOutcome out = native_reduce_search_count(current, skip);
    return std::string("{\"skipped\":") + jbool(out.skipped) +
           ",\"changed\":" + jbool(out.changed) +
           ",\"old_current\":" + std::to_string(out.old_current) +
           ",\"new_current\":" + std::to_string(out.new_current) +
           ",\"skip_flag_after\":" + jbool(skip) + "}";
}

std::string handle_clear(const JsonValue& inputs) {
    int current = jint(inputs, "current_search_count");
    const NativeCounterOutcome out = native_clear_search_count(current);
    return std::string("{\"skipped\":") + jbool(out.skipped) +
           ",\"changed\":" + jbool(out.changed) +
           ",\"exhausted_changed\":" + jbool(out.exhausted_changed) +
           ",\"old_current\":" + std::to_string(out.old_current) +
           ",\"new_current\":" + std::to_string(out.new_current) + "}";
}

std::string handle_can_resume(const JsonValue& inputs) {
    const bool present = jbool(inputs, "save_present", false);
    const int version = jint(inputs, "save_version");
    const bool in_progress = jbool(inputs, "in_progress", false);
    const bool result = native_can_resume_from_save(present, version, in_progress);
    return std::string("{\"can_resume\":") + jbool(result) + "}";
}

std::string dispatch(const std::string& group, const JsonValue& inputs, std::string& error) {
    if (group == "required_coin") return handle_required_coin(inputs);
    if (group == "acquire") return handle_acquire(inputs);
    if (group == "eligibility") return handle_eligibility(inputs);
    if (group == "draw") return handle_draw(inputs);
    if (group == "build") return handle_build(inputs);
    if (group == "on_update_alcohol") return handle_on_update_alcohol(inputs);
    if (group == "reduce_search_count") return handle_reduce(inputs);
    if (group == "clear_search_count") return handle_clear(inputs);
    if (group == "can_resume_from_save") return handle_can_resume(inputs);
    error = "unknown group: " + group;
    return "";
}

int process_line(const std::string& line) {
    JsonValue root;
    dg::gameplay::data::JsonParseError parse_error;
    if (!dg::gameplay::data::parse_json(line, root, &parse_error)) {
        std::cout << "{\"id\":\"__parse_error__\",\"error\":" << jstr(parse_error.message)
                  << "}\n";
        return 0;
    }
    const JsonValue* id_value = field(root, "id");
    const JsonValue* group_value = field(root, "group");
    const JsonValue* inputs = field(root, "inputs");
    if (id_value == nullptr || !id_value->is_string() || group_value == nullptr ||
        !group_value->is_string() || inputs == nullptr || !inputs->is_object()) {
        std::cout << "{\"id\":\"__malformed_input__\",\"error\":\"missing id/group/inputs\"}\n";
        return 0;
    }
    std::string error;
    const std::string output = dispatch(group_value->as_string(), *inputs, error);
    if (!error.empty()) {
        std::cout << "{\"id\":" << jstr(id_value->as_string()) << ",\"error\":" << jstr(error)
                  << "}\n";
    } else {
        std::cout << "{\"id\":" << jstr(id_value->as_string()) << ",\"output\":" << output
                  << "}\n";
    }
    return 0;
}

}  // namespace

int main(int argc, char** argv) {
    std::ios::sync_with_stdio(false);
    std::ifstream file;
    std::istream* stream = &std::cin;
    if (argc > 2) {
        std::cerr << "usage: " << argv[0] << " [input.jsonl]  (default stdin)\n";
        return 2;
    }
    if (argc == 2) {
        file.open(argv[1], std::ios::binary);
        if (!file) {
            std::cerr << "cannot open input: " << argv[1] << "\n";
            return 2;
        }
        stream = &file;
    }
    std::string line;
    while (std::getline(*stream, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty()) continue;
        process_line(line);
    }
    return 0;
}

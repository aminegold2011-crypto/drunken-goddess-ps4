// p16 agent-29: JSONL conformance adapter for the real-exe Unicorn vectors in
// analysis/rev/p16_agent29_search_vectors.json.
//
// The adapter is intentionally thin: it translates one wire request per line
// into calls to the recovered native_* search API in
// gameplay/search_collection.h and prints one result object per line. It
// contains no expected values and no business logic of its own.
//
// Wire format (one JSON object per line):
//   {"id": "...", "group": "required_coin", "inputs": {
//      "soul_present": bool, "required_coin_field": int,
//      "multiplier_bits": "0x3fc00000", "progress_present": bool}}
//   {"id": "...", "group": "count_unlocked_special_drinks", "inputs": {
//      "entries": [null | {present, drink_id, enabled, special, draw_only}]}}
//   {"id": "...", "group": "eligibility", "inputs": {
//      "object": {enabled, category, min_level, stage_list, min_phase,
//                 required_soul_ids, required_flag, final_gate,
//                 grant_key_items_num, challenge_gate,
//                 required_unlocked_special_drink_count},
//      "level": int, "phase": int, "acquired_value": int,
//      "final_level_flag": bool, "is_challenge_mode": bool,
//      "progress_present": bool, "flag_satisfied": bool,
//      "required_soul_counts": {"<u64 decimal>": int},
//      "unlocked_drinks": [{present, drink_id, enabled, special, draw_only}]}}
// Output:
//   {"id": "...", "output": {"return_eax": int}}
//   {"id": "...", "output": {"return_al": 0|1, "eligible": bool,
//                            "challenge_gate_blocked": bool, "deny": "..."}}
//   {"id": "...", "error": "..."}
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/data/json.h"
#include "gameplay/search_collection.h"

using dg::gameplay::data::JsonValue;
using namespace dg::gameplay::search;

namespace {

const JsonValue* field(const JsonValue& obj, const char* key) { return obj.find(key); }

int jint(const JsonValue& obj, const char* key, int fallback = 0) {
    const JsonValue* v = field(obj, key);
    if (v == nullptr || v->is_null()) return fallback;
    int out = fallback;
    if (v->is_number() && v->as_int(out)) return out;
    if (v->is_bool()) return v->as_bool() ? 1 : 0;
    if (v->is_string()) {
        try {
            return static_cast<int>(std::stoll(v->as_string(), nullptr, 0));
        } catch (...) {
            return fallback;
        }
    }
    return fallback;
}

bool jbool(const JsonValue& obj, const char* key, bool fallback = false) {
    const JsonValue* v = field(obj, key);
    if (v == nullptr || v->is_null()) return fallback;
    if (v->is_bool()) return v->as_bool();
    if (v->is_number()) return v->as_number() != 0.0;
    if (v->is_string()) {
        const std::string text = v->as_string();
        if (text.empty()) return false;
        try {
            return std::stoll(text, nullptr, 0) != 0;
        } catch (...) {
            return true;
        }
    }
    return fallback;
}

std::uint64_t parse_u64_literal(const std::string& text) {
    if (text.empty()) return 0;
    try {
        return std::stoull(text, nullptr, 0);
    } catch (...) {
        return 0;
    }
}

std::vector<int> jint_array(const JsonValue& obj, const char* key) {
    std::vector<int> out;
    const JsonValue* v = field(obj, key);
    if (v == nullptr || !v->is_array()) return out;
    for (const auto& item : v->as_array()) {
        int x = 0;
        if (item.is_number() && item.as_int(x)) {
            out.push_back(x);
        } else if (item.is_string()) {
            try {
                out.push_back(static_cast<int>(std::stoll(item.as_string(), nullptr, 0)));
            } catch (...) {
            }
        }
    }
    return out;
}

std::vector<std::uint64_t> ju64_array(const JsonValue& obj, const char* key) {
    std::vector<std::uint64_t> out;
    const JsonValue* v = field(obj, key);
    if (v == nullptr || !v->is_array()) return out;
    for (const auto& item : v->as_array()) {
        if (item.is_number()) {
            const double n = item.as_number();
            if (n >= 0.0) out.push_back(static_cast<std::uint64_t>(n));
        } else if (item.is_string()) {
            out.push_back(parse_u64_literal(item.as_string()));
        }
    }
    return out;
}

bool parse_hex_u32(const std::string& text, std::uint32_t& out) {
    if (text.empty()) return false;
    try {
        out = static_cast<std::uint32_t>(std::stoull(text, nullptr, 0));
        return true;
    } catch (...) {
        return false;
    }
}

// Decode an IEEE-754 binary32 bit pattern to the exact double value the native
// code sees after cvtss2sd.
double f32_bits_to_double(std::uint32_t bits) {
    float f = 0.0f;
    std::memcpy(&f, &bits, sizeof(float));
    return static_cast<double>(f);
}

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

std::string handle_required_coin(const JsonValue& inputs) {
    // 0x144e2d9e0: rdx == null soul returns 0 before touching progress/rate.
    if (!jbool(inputs, "soul_present", true)) return "{\"return_eax\":0}";
    const int required_field = jint(inputs, "required_coin_field");
    double multiplier = 1.0;
    const bool progress_present = jbool(inputs, "progress_present", true);
    if (progress_present) {
        const JsonValue* bits_value = field(inputs, "multiplier_bits");
        std::uint32_t bits = 0x3f800000u;
        if (bits_value != nullptr && bits_value->is_string()) {
            parse_hex_u32(bits_value->as_string(), bits);
        } else if (bits_value != nullptr && bits_value->is_number()) {
            bits = static_cast<std::uint32_t>(bits_value->as_number());
        }
        multiplier = f32_bits_to_double(bits);
    }
    const int result = native_required_coin(required_field, multiplier);
    return "{\"return_eax\":" + std::to_string(result) + "}";
}

std::string handle_count_unlocked_special_drinks(const JsonValue& inputs) {
    // 0x144dcdac0: build the raw UnlockedDrinks element list (null elements
    // modelled as present=false); the recovered native helper applies the
    // bIsEnabled/bIsSpecial/bDrawOnlyByTransform filters and low-32-bit key.
    std::vector<NativeDrinkElement> drinks;
    const JsonValue* entries = field(inputs, "entries");
    if (entries != nullptr && entries->is_array()) {
        for (const auto& item : entries->as_array()) {
            NativeDrinkElement drink;
            if (item.is_null()) {
                drink.present = false;
            } else if (item.is_object()) {
                drink.present = jbool(item, "present", true);
                const JsonValue* id = field(item, "drink_id");
                std::uint64_t raw_id = 0;
                if (id != nullptr && id->is_string()) {
                    raw_id = parse_u64_literal(id->as_string());
                } else if (id != nullptr && id->is_number() && id->as_number() >= 0.0) {
                    raw_id = static_cast<std::uint64_t>(id->as_number());
                }
                drink.drink_id = static_cast<int>(static_cast<std::uint32_t>(raw_id));
                drink.enabled = jbool(item, "enabled", true);
                drink.is_special = jbool(item, "special", true);
                drink.draw_only_by_transform = jbool(item, "draw_only", false);
            } else {
                drink.present = false;
            }
            drinks.push_back(drink);
        }
    }
    const int count = native_count_unique_special_drinks(drinks);
    return "{\"return_eax\":" + std::to_string(count) + "}";
}

std::string handle_eligibility(const JsonValue& inputs) {
    NativeEligibilityObject object;
    const JsonValue* obj = field(inputs, "object");
    if (obj != nullptr && obj->is_object()) {
        object.enabled = jbool(*obj, "enabled", true);
        object.category = jint(*obj, "category");
        object.min_level = jint(*obj, "min_level");
        object.stage_list = jint_array(*obj, "stage_list");
        object.min_phase = jint(*obj, "min_phase");
        object.required_soul_ids = ju64_array(*obj, "required_soul_ids");
        object.required_flag = jbool(*obj, "required_flag");
        object.final_gate = jbool(*obj, "final_gate");
        object.grant_key_items_num = jint(*obj, "grant_key_items_num");
        object.challenge_gate = jbool(*obj, "challenge_gate");
        object.required_unlocked_special_drink_count =
            jint(*obj, "required_unlocked_special_drink_count");
    }
    NativeEligibilityInput in;
    in.level = jint(inputs, "level");
    in.phase = jint(inputs, "phase");
    in.acquired_value = jint(inputs, "acquired_value");
    in.final_level_flag = jbool(inputs, "final_level_flag");
    in.is_challenge_mode = jbool(inputs, "is_challenge_mode");
    in.progress_present = jbool(inputs, "progress_present", true);
    in.flag_satisfied = jbool(inputs, "flag_satisfied");
    if (const JsonValue* drinks = field(inputs, "unlocked_drinks")) {
        if (drinks->is_array()) {
            for (const auto& item : drinks->as_array()) {
                NativeDrinkElement drink;
                if (item.is_null()) {
                    drink.present = false;
                } else if (item.is_object()) {
                    drink.present = jbool(item, "present", true);
                    drink.drink_id = jint(item, "drink_id", jint(item, "id_lo"));
                    drink.enabled = jbool(item, "enabled", true);
                    drink.is_special = jbool(item, "special", true);
                    drink.draw_only_by_transform = jbool(item, "draw_only");
                } else {
                    drink.present = false;
                }
                in.unlocked_drinks.push_back(drink);
            }
        }
    }
    if (const JsonValue* counts = field(inputs, "required_soul_counts")) {
        if (counts->is_object()) {
            for (const auto& kv : counts->as_object()) {
                int count = 0;
                if (kv.second.is_number()) {
                    kv.second.as_int(count);
                } else if (kv.second.is_string()) {
                    try {
                        count = static_cast<int>(std::stoll(kv.second.as_string(), nullptr, 0));
                    } catch (...) {
                    }
                }
                in.required_soul_counts[parse_u64_literal(kv.first)] = count;
            }
        }
    }
    const NativeEligibilityOutcome out = native_soul_eligibility(object, in);
    return std::string("{\"return_al\":") + (out.eligible ? "1" : "0") +
           ",\"eligible\":" + jbool(out.eligible) +
           ",\"challenge_gate_blocked\":" + jbool(out.challenge_gate_blocked) +
           ",\"deny\":" + jstr(out.deny) + "}";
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
    const std::string id = id_value->as_string();
    const std::string group = group_value->as_string();
    std::string output;
    std::string error;
    if (group == "required_coin") {
        output = handle_required_coin(*inputs);
    } else if (group == "eligibility") {
        output = handle_eligibility(*inputs);
    } else if (group == "count_unlocked_special_drinks") {
        output = handle_count_unlocked_special_drinks(*inputs);
    } else {
        error = "unknown group: " + group;
    }
    if (!error.empty()) {
        std::cout << "{\"id\":" << jstr(id) << ",\"error\":" << jstr(error) << "}\n";
    } else {
        std::cout << "{\"id\":" << jstr(id) << ",\"output\":" << output << "}\n";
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

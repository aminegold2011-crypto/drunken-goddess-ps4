// p16 agent-53: JSONL conformance adapter for the 15 CountUnlockedSpecialDrinks
// (0x144dcdac0) real-exe Unicorn vectors in
// analysis/rev/p16_agent29_search_vectors.json.
//
// This adapter is intentionally thin: it translates one wire request per line
// into a call to the recovered `native_count_unique_special_drinks` API in
// gameplay/search_collection.h and prints one result object per line. It
// contains no expected values and no business logic of its own.
//
// Wire format (one JSON object per line):
//   {"id": "...", "group": "count_unlocked_special_drinks", "inputs": {
//      "array_count": int,
//      "entries": [ null | {"present": bool, "drink_id": uint32,
//                           "enabled": bool, "is_special": bool,
//                           "draw_only_by_transform": bool}, ... ]}}
// Output:
//   {"id": "...", "output": {"return_eax": int}}
//   {"id": "...", "error": "..."}
//
// id_hi note: the native counter reads only the low dword at [obj+0x34] as the
// TSet key (agent-29 finding count_11/count_15); NativeDrinkElement exposes
// that 32-bit key as `drink_id`, so a vector's id_hi is intentionally absent
// from the wire representation.
#include <cstdint>
#include <fstream>
#include <iostream>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/data/json.h"
#include "gameplay/search_collection.h"

using dg::gameplay::data::JsonValue;
using namespace dg::gameplay::search;

namespace {

const JsonValue* field(const JsonValue& obj, const char* key) { return obj.find(key); }

std::uint64_t parse_u64_literal(const std::string& text) {
    if (text.empty()) return 0;
    try {
        return std::stoull(text, nullptr, 0);
    } catch (...) {
        return 0;
    }
}

bool jbool(const JsonValue& obj, const char* key, bool fallback = false) {
    const JsonValue* v = field(obj, key);
    if (v == nullptr || v->is_null()) return fallback;
    if (v->is_bool()) return v->as_bool();
    if (v->is_number()) return v->as_number() != 0.0;
    if (v->is_string()) {
        const std::string text = v->as_string();
        if (text.empty()) return false;
        return parse_u64_literal(text) != 0;
    }
    return fallback;
}

std::uint32_t ju32(const JsonValue& obj, const char* key, std::uint32_t fallback = 0) {
    const JsonValue* v = field(obj, key);
    if (v == nullptr || v->is_null()) return fallback;
    if (v->is_number()) {
        const double number = v->as_number();
        if (!(number >= 0.0) || number > 4294967295.0) return fallback;
        return static_cast<std::uint32_t>(number);
    }
    if (v->is_string()) {
        return static_cast<std::uint32_t>(parse_u64_literal(v->as_string()));
    }
    return fallback;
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

std::string handle_count(const JsonValue& inputs, std::string& error) {
    const JsonValue* entries_value = field(inputs, "entries");
    if (entries_value == nullptr || !entries_value->is_array()) {
        error = "missing entries array";
        return {};
    }
    const auto& entries = entries_value->as_array();
    if (const JsonValue* count = field(inputs, "array_count")) {
        int declared = 0;
        const bool has_declared = count->is_number() ? count->as_int(declared)
                                   : count->is_string() ? (declared = static_cast<int>(
                                                               parse_u64_literal(count->as_string())),
                                                           true)
                                                        : false;
        if (!has_declared) {
            error = "invalid array_count";
            return {};
        }
        if (declared < 0 || static_cast<std::size_t>(declared) != entries.size()) {
            error = "array_count does not match entries length";
            return {};
        }
    }
    std::vector<NativeDrinkElement> drinks;
    drinks.reserve(entries.size());
    for (const auto& item : entries) {
        NativeDrinkElement drink;
        if (item.is_null()) {
            drink.present = false;
        } else if (item.is_object()) {
            drink.present = jbool(item, "present", true);
            // Native key at +0x34 is a 32-bit dword; store it bit-exactly in
            // the int32 field (two's-complement wrap is preserved by the
            // recovered counter's static_cast<std::uint32_t>).
            drink.drink_id = static_cast<int>(ju32(item, "drink_id", 0));
            drink.enabled = jbool(item, "enabled", true);
            drink.is_special = jbool(item, "is_special", true);
            drink.draw_only_by_transform = jbool(item, "draw_only_by_transform", false);
        } else {
            error = "entry must be null or object";
            return {};
        }
        drinks.push_back(drink);
    }
    const int count = native_count_unique_special_drinks(drinks);
    return std::string("{\"return_eax\":") + std::to_string(count) + "}";
}

void process_line(const std::string& line) {
    JsonValue root;
    dg::gameplay::data::JsonParseError parse_error;
    if (!dg::gameplay::data::parse_json(line, root, &parse_error)) {
        std::cout << "{\"id\":\"__parse_error__\",\"error\":" << jstr(parse_error.message)
                  << "}\n";
        return;
    }
    const JsonValue* id_value = field(root, "id");
    const JsonValue* group_value = field(root, "group");
    const JsonValue* inputs = field(root, "inputs");
    if (id_value == nullptr || !id_value->is_string() || group_value == nullptr ||
        !group_value->is_string() || inputs == nullptr || !inputs->is_object()) {
        std::cout << "{\"id\":\"__malformed_input__\",\"error\":\"missing id/group/inputs\"}\n";
        return;
    }
    const std::string id = id_value->as_string();
    const std::string group = group_value->as_string();
    std::string output;
    std::string error;
    if (group == "count_unlocked_special_drinks") {
        output = handle_count(*inputs, error);
    } else {
        error = "unknown group: " + group;
    }
    if (!error.empty()) {
        std::cout << "{\"id\":" << jstr(id) << ",\"error\":" << jstr(error) << "}\n";
    } else {
        std::cout << "{\"id\":" << jstr(id) << ",\"output\":" << output << "}\n";
    }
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

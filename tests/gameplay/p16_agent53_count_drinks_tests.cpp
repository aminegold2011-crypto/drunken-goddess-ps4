// p16 agent-53: standalone C++ conformance test for the 15 real-exe
// CountUnlockedSpecialDrinks 0x144dcdac0 vectors captured by agent-29.
//
// Vector source (read-only, unchanged):
//   analysis/rev/p16_agent29_search_vectors.json
//   schema p16_agent29_search_vectors_v1, group count_unlocked_special_drinks.
//
// The vectors were produced by full-body Unicorn emulation of the shipping
// executable (tools/rev/p16_agent29_search_probe.py). Agent-29's runtime
// adapter skipped them because no standalone count API existed at the time;
// owner head now exposes native_count_unique_special_drinks() in
// src/gameplay/search_collection.h and SearchState::count_unlocked_special_drinks
// wires the catalog path to it.
//
// Native layout mapping (probe build_drink_objects):
//   null pointer            -> NativeDrinkElement.present = false
//   byte [obj+0x30] enabled -> enabled   (nonzero byte == true, default 1)
//   dword [obj+0x34] id_lo  -> drink_id  (32-bit TSet key)
//   dword [obj+0x38] id_hi  -> ignored by the native key read
//   byte [obj+0x48] special -> is_special (nonzero byte == true, default 1)
//   byte [obj+0x49] drawonly-> draw_only_by_transform (nonzero byte == true,
//                              default 0)
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <string>
#include <vector>

#include "gameplay/data/json.h"
#include "gameplay/search_collection.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

#ifndef DG_P16_AGENT53_VECTORS_PATH
#define DG_P16_AGENT53_VECTORS_PATH "analysis/rev/p16_agent29_search_vectors.json"
#endif

using dg::gameplay::data::JsonValue;
using namespace dg::gameplay::search;

namespace {

constexpr const char* kTargetGroup = "count_unlocked_special_drinks";
constexpr const char* kExpectedFunctionVa = "0x144dcdac0";

const char* const kExpectedIds[] = {
    "count_01_empty_array",
    "count_02_all_null_entries",
    "count_03_single_special",
    "count_04_duplicate_same_key",
    "count_05_distinct_three",
    "count_06_duplicate_mixed_order",
    "count_07_disabled_excluded",
    "count_08_non_special_excluded",
    "count_09_draw_only_excluded",
    "count_10_nonzero_byte_values",
    "count_11_key_uses_low_dword_only",
    "count_12_null_interleaved",
    "count_13_zero_and_max_dword_keys",
    "count_14_four_special_drinks",
    "count_15_draw_only_zero_and_hi_bits",
};

void expect(bool condition, const std::string& message) {
    if (!condition) dg::test::report_failure(__FILE__, __LINE__, message);
}

std::uint64_t parse_literal(const std::string& text) {
    if (text.empty()) return 0;
    std::size_t i = 0;
    int base = 10;
    if (text.size() >= 2 && text[0] == '0' && (text[1] == 'x' || text[1] == 'X')) {
        i = 2;
        base = 16;
    }
    std::uint64_t out = 0;
    for (; i < text.size(); ++i) {
        const char c = text[i];
        int digit = -1;
        if (c >= '0' && c <= '9') digit = c - '0';
        else if (base == 16 && c >= 'a' && c <= 'f') digit = c - 'a' + 10;
        else if (base == 16 && c >= 'A' && c <= 'F') digit = c - 'A' + 10;
        if (digit < 0 || digit >= base) break;
        out = out * static_cast<std::uint64_t>(base) + static_cast<std::uint64_t>(digit);
    }
    return out;
}

bool jliteral(const JsonValue& obj, const char* key, std::uint64_t* out) {
    const JsonValue* v = obj.find(key);
    if (v == nullptr || v->is_null()) return false;
    if (v->is_string()) {
        *out = parse_literal(v->as_string());
        return true;
    }
    if (v->is_number()) {
        const double n = v->as_number();
        if (n < 0.0 || !(n <= 18446744073709551615.0)) return false;
        *out = static_cast<std::uint64_t>(n);
        return true;
    }
    if (v->is_bool()) {
        *out = v->as_bool() ? 1u : 0u;
        return true;
    }
    return false;
}

int jint_literal(const JsonValue& obj, const char* key, int fallback) {
    std::uint64_t raw = 0;
    if (!jliteral(obj, key, &raw)) return fallback;
    return static_cast<int>(raw);
}

bool jbyte_nonzero(const JsonValue& obj, const char* key, int fallback_byte) {
    std::uint64_t raw = 0;
    if (!jliteral(obj, key, &raw)) raw = static_cast<std::uint64_t>(fallback_byte) & 0xFFu;
    return (raw & 0xFFu) != 0;
}

std::string jstr(const JsonValue& obj, const char* key) {
    const JsonValue* v = obj.find(key);
    if (v == nullptr || !v->is_string()) return std::string();
    return v->as_string();
}

const JsonValue* field(const JsonValue& obj, const char* key) { return obj.find(key); }

int32_t u32_to_i32(std::uint32_t value) {
    if (value >= 0x80000000u) {
        return static_cast<int32_t>(static_cast<int64_t>(value) - 0x100000000LL);
    }
    return static_cast<int32_t>(value);
}

struct VectorEntry {
    bool present = false;
    std::uint32_t id_lo = 0;
    std::uint32_t id_hi = 0;
    bool enabled = true;
    bool is_special = true;
    bool draw_only_by_transform = false;
};

struct CountVector {
    std::string id;
    std::string description;
    int array_count = 0;
    std::vector<VectorEntry> entries;
    int expected = 0;
    int raw_return_eax = 0;
    bool observed_emulation_ok = false;
    bool observed_passed = false;
    std::string function_va;
};

bool parse_vectors_file(std::vector<CountVector>& out, std::string& error) {
    std::string text;
    if (!dg::gameplay::data::read_text_file(DG_P16_AGENT53_VECTORS_PATH, text, &error)) {
        return false;
    }
    JsonValue root;
    dg::gameplay::data::JsonParseError parse_error;
    if (!dg::gameplay::data::parse_json(text, root, &parse_error)) {
        error = "json parse error: " + parse_error.message;
        return false;
    }
    if (!root.is_object()) {
        error = "root is not object";
        return false;
    }
    if (jstr(root, "schema") != "p16_agent29_search_vectors_v1") {
        error = "unexpected schema";
        return false;
    }
    if (jstr(root, "task") != "p16" || jint_literal(root, "agent", -1) != 29) {
        error = "task/agent mismatch";
        return false;
    }
    const JsonValue* summary = field(root, "summary");
    if (summary == nullptr || !summary->is_object()) {
        error = "missing summary";
        return false;
    }
    if (jint_literal(*summary, "total_vectors", -1) != 88 ||
        jint_literal(*summary, "vectors_passed", -1) != 88) {
        error = "unexpected summary vector totals";
        return false;
    }
    const JsonValue* counts = field(*summary, "vector_counts");
    if (counts == nullptr || !counts->is_object() ||
        jint_literal(*counts, kTargetGroup, -1) != 15) {
        error = "unexpected vector_counts";
        return false;
    }
    const JsonValue* vectors = field(root, "vectors");
    if (vectors == nullptr || !vectors->is_array() || vectors->as_array().size() != 88) {
        error = "unexpected vectors array size";
        return false;
    }
    for (const auto& vec : vectors->as_array()) {
        if (jstr(vec, "group") != kTargetGroup) continue;
        CountVector parsed;
        parsed.id = jstr(vec, "id");
        parsed.description = jstr(vec, "description");
        parsed.function_va = jstr(vec, "function_va");
        const JsonValue* passed = field(vec, "passed");
        parsed.observed_passed = passed != nullptr && passed->is_bool() && passed->as_bool();
        const JsonValue* observed = field(vec, "observed");
        if (observed != nullptr && observed->is_object()) {
            const JsonValue* ok = observed->find("emulation_ok");
            parsed.observed_emulation_ok =
                ok != nullptr && ok->is_bool() && ok->as_bool();
            const JsonValue* ret = observed->find("return_eax");
            if (ret != nullptr && ret->is_string()) {
                parsed.raw_return_eax = static_cast<int>(parse_literal(ret->as_string()));
            }
        }
        const JsonValue* inputs = field(vec, "inputs");
        if (inputs == nullptr || !inputs->is_object()) {
            error = "vector " + parsed.id + " missing inputs";
            return false;
        }
        parsed.array_count = jint_literal(*inputs, "array_count", -1);
        const JsonValue* entries = inputs->find("entries");
        if (entries == nullptr || !entries->is_array()) {
            error = "vector " + parsed.id + " missing entries";
            return false;
        }
        for (const auto& item : entries->as_array()) {
            VectorEntry entry;
            if (item.is_null()) {
                entry.present = false;
            } else if (item.is_object()) {
                entry.present = true;
                std::uint64_t raw = 0;
                if (jliteral(item, "id_lo", &raw)) {
                    entry.id_lo = static_cast<std::uint32_t>(raw & 0xFFFFFFFFu);
                }
                if (jliteral(item, "id_hi", &raw)) {
                    entry.id_hi = static_cast<std::uint32_t>(raw & 0xFFFFFFFFu);
                }
                entry.enabled = jbyte_nonzero(item, "enabled", 1);
                entry.is_special = jbyte_nonzero(item, "special", 1);
                entry.draw_only_by_transform = jbyte_nonzero(item, "draw_only", 0);
            } else {
                error = "vector " + parsed.id + " entry is neither null nor object";
                return false;
            }
            parsed.entries.push_back(entry);
        }
        const JsonValue* expected = field(vec, "expected");
        if (expected == nullptr || !expected->is_object()) {
            error = "vector " + parsed.id + " missing expected";
            return false;
        }
        std::uint64_t expected_raw = 0;
        if (!jliteral(*expected, "return_eax", &expected_raw)) {
            error = "vector " + parsed.id + " missing expected.return_eax";
            return false;
        }
        parsed.expected = static_cast<int>(expected_raw & 0xFFFFFFFFu);
        out.push_back(parsed);
    }
    return true;
}

std::vector<CountVector> load_count_vectors() {
    std::vector<CountVector> vectors;
    std::string error;
    if (!parse_vectors_file(vectors, error)) {
        expect(false, "load vectors failed: " + error);
    }
    return vectors;
}

std::vector<NativeDrinkElement> to_native(const CountVector& vec) {
    std::vector<NativeDrinkElement> drinks;
    drinks.reserve(vec.entries.size());
    for (const VectorEntry& entry : vec.entries) {
        NativeDrinkElement drink;
        drink.present = entry.present;
        drink.drink_id = static_cast<int>(u32_to_i32(entry.id_lo));
        drink.enabled = entry.enabled;
        drink.is_special = entry.is_special;
        drink.draw_only_by_transform = entry.draw_only_by_transform;
        drinks.push_back(drink);
    }
    return drinks;
}

}  // namespace

DG_TEST(p16_agent53_vector_schema_and_pins) {
    std::vector<CountVector> vectors;
    std::string error;
    const bool ok = parse_vectors_file(vectors, error);
    DG_CHECK(ok);
    if (!ok) {
        dg::test::report_failure(__FILE__, __LINE__, error);
        return;
    }
    DG_CHECK_EQ(vectors.size(), static_cast<std::size_t>(15));
    if (vectors.size() != 15) return;
    for (std::size_t i = 0; i < 15; ++i) {
        const CountVector& v = vectors[i];
        expect(v.id == kExpectedIds[i],
               "vector[" + std::to_string(i) + "] id " + v.id + " != " + kExpectedIds[i]);
        expect(v.function_va == kExpectedFunctionVa,
               v.id + " function_va " + v.function_va);
        expect(v.observed_passed, v.id + " probe passed flag not true");
        expect(v.observed_emulation_ok, v.id + " probe emulation_ok not true");
        expect(v.array_count == static_cast<int>(v.entries.size()),
               v.id + " array_count " + std::to_string(v.array_count) + " != entries " +
                   std::to_string(v.entries.size()));
        expect(v.raw_return_eax == v.expected,
               v.id + " observed return_eax " + std::to_string(v.raw_return_eax) +
                   " != expected " + std::to_string(v.expected));
    }
}

DG_TEST(p16_agent53_count_vectors_native) {
    const std::vector<CountVector> vectors = load_count_vectors();
    DG_CHECK_EQ(vectors.size(), static_cast<std::size_t>(15));
    std::size_t passed = 0;
    for (const CountVector& vec : vectors) {
        const int actual = native_count_unique_special_drinks(to_native(vec));
        if (actual == vec.expected) {
            ++passed;
        } else {
            expect(false, vec.id + " expected " + std::to_string(vec.expected) + " got " +
                              std::to_string(actual));
        }
    }
    DG_CHECK_EQ(passed, static_cast<std::size_t>(15));
}

DG_TEST(p16_agent53_count_vectors_catalog_wrapper) {
    const std::vector<CountVector> vectors = load_count_vectors();
    DG_CHECK_EQ(vectors.size(), static_cast<std::size_t>(15));
    std::size_t wrapper_checked = 0;
    std::size_t wrapper_passed = 0;
    for (const CountVector& vec : vectors) {
        bool has_null = false;
        Catalog catalog;
        std::vector<int> unlocked;
        for (const VectorEntry& entry : vec.entries) {
            if (!entry.present) {
                has_null = true;
                continue;
            }
            DrinkDef drink;
            const int32_t signed_id = u32_to_i32(entry.id_lo);
            drink.drink_id = static_cast<int>(signed_id);
            drink.enabled = entry.enabled;
            drink.is_special = entry.is_special;
            drink.draw_only_by_transform = entry.draw_only_by_transform;
            catalog.drinks.push_back(drink);
            unlocked.push_back(drink.drink_id);
        }
        // NativeDrinkElement models null element pointers; the catalog wrapper
        // builds its TArray from catalog Drinks, so null-entry vectors are
        // covered by p16_agent53_count_vectors_native instead.
        if (has_null) continue;
        SearchState state = make_initial_state(catalog);
        state.unlocked_drinks = unlocked;
        const int actual = state.count_unlocked_special_drinks(catalog);
        ++wrapper_checked;
        if (actual == vec.expected) {
            ++wrapper_passed;
        } else {
            expect(false, vec.id + " search-state wrapper expected " +
                              std::to_string(vec.expected) + " got " +
                              std::to_string(actual));
        }
    }
    DG_CHECK_EQ(wrapper_checked, static_cast<std::size_t>(13));
    DG_CHECK_EQ(wrapper_passed, static_cast<std::size_t>(13));
}

DG_TEST(p16_agent53_negative_controls) {
    const std::vector<CountVector> vectors = load_count_vectors();
    DG_CHECK_EQ(vectors.size(), static_cast<std::size_t>(15));
    for (const CountVector& vec : vectors) {
        const int actual = native_count_unique_special_drinks(to_native(vec));
        // A deliberately tampered expected value is detected.
        const bool tampered_match = actual == vec.expected + 1;
        expect(!tampered_match, vec.id + " tampered expectation unexpectedly matched");
    }
    // Direct native API sanity checks independent of the corpus.
    NativeDrinkElement special_a;
    special_a.drink_id = 7;
    NativeDrinkElement special_b = special_a;
    special_b.drink_id = 8;
    DG_CHECK_EQ(native_count_unique_special_drinks({}), 0);
    DG_CHECK_EQ(native_count_unique_special_drinks({special_a}), 1);
    DG_CHECK_EQ(native_count_unique_special_drinks({special_a, special_b}), 2);
    special_b.enabled = false;
    DG_CHECK_EQ(native_count_unique_special_drinks({special_a, special_b}), 1);
}

int main() { return run_gameplay_test_suite("p16 agent-53 count drinks"); }

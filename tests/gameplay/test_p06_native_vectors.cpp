// Host conformance test for the 40 native search/collection vectors folded
// from p06/agent-13 Unicorn execution + agent-50 normalization.
//
// Source artifact:
//   analysis/gameplay/p06_agent50_conformance_vectors.json
//   acquire 17, eligibility 14, draw 7, build 2.
//
// The vectors are parsed at runtime through the strict gameplay JSON reader.
// Python's json.dumps emits non-standard bare Infinity for acquire_16; the
// loader below rewrites only that token to a string marker read as +inf.
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <map>
#include <string>
#include <vector>

#include "gameplay/data/json.h"
#include "gameplay/search_collection.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

using dg::gameplay::data::JsonValue;
using namespace dg::gameplay::search;

namespace {

std::string preprocess_nonfinite(std::string text) {
    struct Replacement {
        const char* from;
        const char* to;
    };
    const Replacement replacements[] = {
        {": Infinity", ": \"__Infinity__\""},
        {": -Infinity", ": \"__NegInfinity__\""},
        {": NaN", ": \"__NaN__\""},
    };
    for (const auto& r : replacements) {
        const std::string from(r.from);
        const std::string to(r.to);
        std::size_t pos = 0;
        while ((pos = text.find(from, pos)) != std::string::npos) {
            text.replace(pos, from.size(), to);
            pos += to.size();
        }
    }
    return text;
}

int jint(const JsonValue& obj, const char* key, int fallback = 0) {
    const JsonValue* value = obj.find(key);
    if (value == nullptr || value->is_null()) return fallback;
    int out = fallback;
    if (value->is_number()) {
        if (!value->as_int(out)) return fallback;
        return out;
    }
    if (value->is_bool()) return value->as_bool() ? 1 : 0;
    return fallback;
}

bool jbool(const JsonValue& obj, const char* key, bool fallback = false) {
    const JsonValue* value = obj.find(key);
    if (value == nullptr || value->is_null()) return fallback;
    if (value->is_bool()) return value->as_bool();
    if (value->is_number()) return value->as_number() != 0.0;
    if (value->is_string()) return !value->as_string().empty();
    return fallback;
}

std::uint64_t ju64(const JsonValue& obj, const char* key, std::uint64_t fallback = 0) {
    const JsonValue* value = obj.find(key);
    if (value == nullptr || value->is_null()) return fallback;
    if (value->is_number()) {
        const double number = value->as_number();
        if (number < 0.0) return fallback;
        return static_cast<std::uint64_t>(number);
    }
    if (value->is_string()) {
        try {
            return std::stoull(value->as_string(), nullptr, 0);
        } catch (...) {
            return fallback;
        }
    }
    return fallback;
}

std::uint64_t parse_hex64(const std::string& text) {
    if (text.empty()) return 0;
    try {
        return std::stoull(text, nullptr, 0);
    } catch (...) {
        return 0;
    }
}

double jdouble(const JsonValue& obj, const char* key, double fallback = 0.0) {
    const JsonValue* value = obj.find(key);
    if (value == nullptr || value->is_null()) return fallback;
    if (value->is_number()) return value->as_number();
    if (value->is_string()) {
        const std::string& s = value->as_string();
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
    const JsonValue* value = obj.find(key);
    if (value == nullptr || !value->is_array()) return out;
    for (const auto& item : value->as_array()) {
        int v = 0;
        if (item.as_int(v)) out.push_back(v);
    }
    return out;
}

std::vector<std::uint8_t> jbyte_array(const JsonValue& elem) {
    std::vector<std::uint8_t> out;
    if (!elem.is_array()) return out;
    for (const auto& item : elem.as_array()) {
        int v = 0;
        if (item.as_int(v)) out.push_back(static_cast<std::uint8_t>(v & 0xFF));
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

std::vector<std::uint64_t> ju64_array(const JsonValue& obj, const char* key) {
    std::vector<std::uint64_t> out;
    const JsonValue* value = obj.find(key);
    if (value == nullptr || !value->is_array()) return out;
    for (const auto& item : value->as_array()) {
        if (item.is_number()) {
            out.push_back(static_cast<std::uint64_t>(item.as_number()));
        }
    }
    return out;
}

NativeAcquireGate parse_gate(const std::string& hex) {
    std::vector<std::uint8_t> bytes = parse_hex_bytes(hex);
    if (bytes.size() < 52) bytes.resize(52, 0);
    NativeAcquireGate gate;
    std::memcpy(&gate.f0, bytes.data() + 0, sizeof(float));
    std::int32_t d4 = 0, d8 = 0, d12 = 0, d16 = 0, d48 = 0;
    std::memcpy(&d4, bytes.data() + 4, 4);
    std::memcpy(&d8, bytes.data() + 8, 4);
    std::memcpy(&d12, bytes.data() + 12, 4);
    std::memcpy(&d16, bytes.data() + 16, 4);
    std::memcpy(&d48, bytes.data() + 48, 4);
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
    if (inputs.find("rand_value") != nullptr) {
        in.seed_state = static_cast<std::uint32_t>(ju64(inputs, "rand_value"));
    }
    in.param3_byte = static_cast<std::uint8_t>(jint(inputs, "param3_byte"));
    in.level = jint(inputs, "level");
    in.phase = jint(inputs, "phase");
    in.final_level_flag = jbool(inputs, "final_level_flag");
    in.flag_satisfied = jbool(inputs, "flag_satisfied");

    const JsonValue* level_data = inputs.find("level_data");
    if (level_data != nullptr && level_data->is_object()) {
        in.level_data.limit = jint(*level_data, "limit");
        in.level_data.weight_cap = jint(*level_data, "weight_cap");
        if (const JsonValue* bytes = level_data->find("bytes")) {
            in.level_data.bytes = jbyte_array(*bytes);
        }
    }

    const JsonValue* spots = inputs.find("spots");
    if (spots != nullptr && spots->is_array()) {
        for (const auto& spot : spots->as_array()) {
            NativeDrawSpot s;
            s.id = ju64(spot, "id", 0);
            if (spot.find("id") == nullptr) s.id = ju64(spot, "obj_id", 0);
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
            if (const JsonValue* appear = spot.find("appearon")) {
                s.appear_on = jbyte_array(*appear);
            }
            s.appearon_flag = jint(spot, "appearon_flag");
            s.acquired_count = jint(spot, "acquired_count");
            if (const JsonValue* req = spot.find("required_soul_ids")) {
                s.required_soul_ids = ju64_array(spot, "required_soul_ids");
                (void)req;
            }
            in.spots.push_back(std::move(s));
        }
    }
    return in;
}

void check_records(const std::vector<NativeDrawRecord>& got, const JsonValue& expected_obj) {
    const JsonValue* records = expected_obj.find("records");
    if (records == nullptr || !records->is_array()) {
        DG_CHECK(false);
        return;
    }
    DG_CHECK_EQ(got.size(), records->as_array().size());
    for (std::size_t i = 0; i < got.size() && i < records->as_array().size(); ++i) {
        const auto& exp = records->as_array()[i];
        DG_CHECK_EQ(got[i].byte, static_cast<std::uint32_t>(jint(exp, "byte")));
        DG_CHECK_EQ(got[i].id, ju64(exp, "id"));
    }
}

}  // namespace

DG_TEST(p06_native_acquire_vectors_17) {
    std::string text;
    std::string error;
    DG_CHECK(dg::gameplay::data::read_text_file(DG_P06_AGENT50_VECTORS_PATH, text, &error));
    if (text.empty()) return;
    text = preprocess_nonfinite(std::move(text));
    JsonValue root;
    dg::gameplay::data::JsonParseError parse_error;
    DG_CHECK(dg::gameplay::data::parse_json(text, root, &parse_error));
    const JsonValue* native = root.find("native_vectors");
    DG_CHECK(native != nullptr);
    if (native == nullptr) return;
    const JsonValue* acquire = native->find("acquire");
    DG_CHECK(acquire != nullptr && acquire->is_array());
    if (acquire == nullptr || !acquire->is_array()) return;
    DG_CHECK_EQ(acquire->as_array().size(), static_cast<std::size_t>(17));

    for (const auto& vec : acquire->as_array()) {
        const JsonValue* inputs = vec.find("inputs");
        const JsonValue* expected = vec.find("expected");
        DG_CHECK(inputs != nullptr && expected != nullptr);
        if (inputs == nullptr || expected == nullptr) continue;

        NativeAcquireInput in;
        in.soul_id = ju64(*inputs, "soul_id");
        in.soul_present = jbool(*inputs, "soul_present", true);
        in.soul_enabled = jbool(*inputs, "soul_enabled");
        in.category = jint(*inputs, "soul_category");
        in.acquired_count_before = jint(*inputs, "acquired_count_before");
        in.required_coin_field = jint(*inputs, "required_coin_field");
        in.multiplier = jdouble(*inputs, "multiplier", 1.0);
        in.coins_before = jint(*inputs, "coins_before");
        in.recent_before = ju64_array(*inputs, "recent_before");
        in.gate = parse_gate([](const JsonValue& obj) {
            const JsonValue* v = obj.find("gate_bytes_hex");
            return v != nullptr && v->is_string() ? v->as_string() : std::string();
        }(*inputs));

        const NativeAcquireOutput out = native_acquire_soul(in);
        DG_CHECK_EQ(out.ok, jbool(*expected, "ok"));
        DG_CHECK_EQ(out.coins_after, jint(*expected, "coins_after"));
        DG_CHECK_EQ(out.broadcast_calls, jint(*expected, "broadcast_calls"));
        if (expected->find("required_coin") != nullptr) {
            DG_CHECK_EQ(out.required_coin, jint(*expected, "required_coin"));
        }
        if (expected->find("map_count_after") != nullptr) {
            DG_CHECK_EQ(out.map_count_after, jint(*expected, "map_count_after"));
        }
        DG_CHECK(out.recent_ids_after == ju64_array(*expected, "recent_ids_after"));
        DG_CHECK(out.spawn_ids_after == ju64_array(*expected, "spawn_ids_after"));

        const JsonValue* coin_calls = expected->find("set_coin_calls");
        if (coin_calls != nullptr && coin_calls->is_array()) {
            if (coin_calls->as_array().empty()) {
                DG_CHECK(!out.set_coin_called);
            } else {
                DG_CHECK(out.set_coin_called);
                const auto& call = coin_calls->as_array()[0];
                DG_CHECK_EQ(out.set_coin_old, jint(call, "old"));
                DG_CHECK_EQ(out.set_coin_arg, jint(call, "arg"));
                DG_CHECK_EQ(out.set_coin_new, jint(call, "new"));
            }
        } else {
            DG_CHECK(!out.set_coin_called);
        }
    }
}

DG_TEST(p06_native_eligibility_vectors_14) {
    std::string text;
    if (!dg::gameplay::data::read_text_file(DG_P06_AGENT50_VECTORS_PATH, text)) {
        DG_CHECK(false);
        return;
    }
    JsonValue root;
    DG_CHECK(dg::gameplay::data::parse_json(preprocess_nonfinite(std::move(text)), root));
    const JsonValue* native = root.find("native_vectors");
    const JsonValue* eligibility = native != nullptr ? native->find("eligibility") : nullptr;
    DG_CHECK(eligibility != nullptr && eligibility->is_array());
    if (eligibility == nullptr || !eligibility->is_array()) return;
    DG_CHECK_EQ(eligibility->as_array().size(), static_cast<std::size_t>(14));

    for (const auto& vec : eligibility->as_array()) {
        const JsonValue* inputs = vec.find("inputs");
        const JsonValue* expected = vec.find("expected");
        DG_CHECK(inputs != nullptr && expected != nullptr);
        if (inputs == nullptr || expected == nullptr) continue;
        const JsonValue* obj = inputs->find("object");
        DG_CHECK(obj != nullptr && obj->is_object());
        if (obj == nullptr || !obj->is_object()) continue;

        NativeEligibilityObject object;
        object.enabled = jbool(*obj, "enabled", true);
        object.category = jint(*obj, "category");
        object.min_level = jint(*obj, "min_level");
        object.stage_list = jint_array(*obj, "stage_list");
        object.min_phase = jint(*obj, "min_phase");
        object.required_soul_ids = ju64_array(*obj, "required_soul_ids");
        object.required_flag = jbool(*obj, "required_flag");
        object.final_gate = jbool(*obj, "final_gate");
        object.challenge_gate = jbool(*obj, "challenge_gate");

        NativeEligibilityInput in;
        in.level = jint(*inputs, "level");
        in.phase = jint(*inputs, "phase");
        in.final_level_flag = jbool(*inputs, "final_level_flag");
        in.flag_satisfied = jbool(*inputs, "flag_satisfied");
        in.acquired_value = jint(*inputs, "acquired_value");
        if (const JsonValue* counts = inputs->find("required_soul_counts")) {
            if (counts->is_object()) {
                for (const auto& kv : counts->as_object()) {
                    int count = 0;
                    if (kv.second.is_number()) kv.second.as_int(count);
                    in.required_soul_counts[parse_hex64(kv.first)] = count;
                }
            }
        }

        const NativeEligibilityOutcome out = native_soul_eligibility(object, in);
        DG_CHECK_EQ(out.eligible ? 1 : 0, jint(*expected, "return_al"));
        // C02/B01 closed (agent-46): the retired stub marker is always false;
        // real challenge-gate denial is asserted by p16_agent46_* vectors.
        DG_CHECK(!out.challenge_gate_blocked);
    }
}

DG_TEST(p06_native_draw_vectors_7) {
    std::string text;
    if (!dg::gameplay::data::read_text_file(DG_P06_AGENT50_VECTORS_PATH, text)) {
        DG_CHECK(false);
        return;
    }
    JsonValue root;
    DG_CHECK(dg::gameplay::data::parse_json(preprocess_nonfinite(std::move(text)), root));
    const JsonValue* native = root.find("native_vectors");
    const JsonValue* draw = native != nullptr ? native->find("draw") : nullptr;
    DG_CHECK(draw != nullptr && draw->is_array());
    if (draw == nullptr || !draw->is_array()) return;
    DG_CHECK_EQ(draw->as_array().size(), static_cast<std::size_t>(7));

    for (const auto& vec : draw->as_array()) {
        const JsonValue* inputs = vec.find("inputs");
        const JsonValue* expected = vec.find("expected");
        DG_CHECK(inputs != nullptr && expected != nullptr);
        if (inputs == nullptr || expected == nullptr) continue;
        const NativeDrawInput in = parse_draw_input(*inputs);
        const NativeDrawOutput out = native_draw_search_assignments(in);
        check_records(out.records, *expected);
        DG_CHECK_EQ(out.final_state,
                    static_cast<std::uint32_t>(ju64(*expected, "final_state")));
    }
}

DG_TEST(p06_native_build_vectors_2) {
    std::string text;
    if (!dg::gameplay::data::read_text_file(DG_P06_AGENT50_VECTORS_PATH, text)) {
        DG_CHECK(false);
        return;
    }
    JsonValue root;
    DG_CHECK(dg::gameplay::data::parse_json(preprocess_nonfinite(std::move(text)), root));
    const JsonValue* native = root.find("native_vectors");
    const JsonValue* build = native != nullptr ? native->find("build") : nullptr;
    DG_CHECK(build != nullptr && build->is_array());
    if (build == nullptr || !build->is_array()) return;
    DG_CHECK_EQ(build->as_array().size(), static_cast<std::size_t>(2));

    for (const auto& vec : build->as_array()) {
        const JsonValue* inputs = vec.find("inputs");
        const JsonValue* expected = vec.find("expected");
        DG_CHECK(inputs != nullptr && expected != nullptr);
        if (inputs == nullptr || expected == nullptr) continue;
        NativeDrawInput in = parse_draw_input(*inputs);
        std::map<std::uint64_t, std::uint64_t> slot_values;
        if (const JsonValue* slots = inputs->find("slot_values")) {
            if (slots->is_object()) {
                for (const auto& kv : slots->as_object()) {
                    const std::uint64_t key = parse_hex64(kv.first);
                    const std::uint64_t value =
                        kv.second.is_string()
                            ? parse_hex64(kv.second.as_string())
                            : static_cast<std::uint64_t>(ju64(kv.second, "value"));
                    slot_values[key] = value;
                }
            }
        }
        const NativeBuildOutput out = native_build_search_assignments(in, slot_values);
        check_records(out.records, *expected);
        DG_CHECK(out.mapped_values == ju64_array(*expected, "mapped_values"));
        if (expected->find("final_state") != nullptr) {
            DG_CHECK_EQ(out.final_state,
                        static_cast<std::uint32_t>(ju64(*expected, "final_state")));
        }
        DG_CHECK_EQ(out.seed_pair_equal, jbool(*expected, "seed_pair_equal"));
        DG_CHECK_EQ(out.rand_calls, jint(*expected, "rand_calls"));
    }
}

DG_TEST(p06_native_rng_reference_sequence) {
    // agent-50 normalized rng_comparison: seed 0x12345678 bound 100 count 5.
    NativeLcg32 rng(0x12345678u);
    const std::uint32_t expected[5] = {58, 86, 47, 67, 30};
    for (const std::uint32_t value : expected) {
        DG_CHECK_EQ(rng.index(100), value);
    }
    DG_CHECK_EQ(rng.state(), 0x4e837367u);
}

int main() { return run_gameplay_test_suite("p06 native vector"); }

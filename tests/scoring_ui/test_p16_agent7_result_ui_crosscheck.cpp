// p16 helper agent-7: independent cross-check of the recovered result-screen
// composition adapter (src/scoring_ui/recovered_result_composition.{h,cpp})
// against agent-4's independent oracle vectors in
// analysis/gameplay/p16_agent4_result_ui_vectors.json.
//
// Agent-4 derived those vectors from the shipping exe disassembly/static
// contracts (tools/gameplay/p16_agent4_result_ui_oracle.py, 159 vectors).
// Agent-48's adapter was pushed after agent-4's audit, so this test drives the
// real C++ adapter implementation with every agent-4 vector that targets the
// functions owned by recovered_result_composition (132 executable vectors +
// 3 native metadata/contract vectors). Comparison is exact (no epsilon) so
// NaN/SSE ordering/double-precision/float32-rounding differences are caught.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/data/json.h"
#include "scoring_ui/recovered_result_composition.h"
#include "../gameplay/gameplay_test_runner.h"

namespace {

namespace rec = dg::scoring_ui::recovered;
using dg::gameplay::data::JsonValue;

const JsonValue* find(const JsonValue& obj, std::string_view key)
{
    return obj.is_object() ? obj.find(key) : nullptr;
}

template <typename T>
std::string join_ints(const std::vector<T>& values)
{
    std::string out;
    for (std::size_t i = 0; i < values.size(); ++i) {
        if (i != 0) {
            out += ",";
        }
        out += std::to_string(values[i]);
    }
    return out;
}

std::int32_t get_i32(const JsonValue& obj, std::string_view key, std::int32_t fallback = 0)
{
    const JsonValue* v = find(obj, key);
    if (v == nullptr || !v->is_number()) {
        return fallback;
    }
    return static_cast<std::int32_t>(static_cast<std::int64_t>(v->as_number()));
}

double get_double(const JsonValue& obj, std::string_view key, double fallback = 0.0)
{
    const JsonValue* v = find(obj, key);
    if (v == nullptr || !v->is_number()) {
        return fallback;
    }
    return v->as_number();
}

bool get_bool(const JsonValue& obj, std::string_view key, bool fallback = false)
{
    const JsonValue* v = find(obj, key);
    if (v == nullptr || !v->is_bool()) {
        return fallback;
    }
    return v->as_bool();
}

std::string get_string(const JsonValue& obj, std::string_view key,
                       const std::string& fallback = std::string())
{
    const JsonValue* v = find(obj, key);
    if (v == nullptr || !v->is_string()) {
        return fallback;
    }
    return v->as_string();
}

bool is_null_member(const JsonValue& obj, std::string_view key)
{
    const JsonValue* v = find(obj, key);
    return v == nullptr || v->is_null();
}

bool truthy(const JsonValue& obj, std::string_view key)
{
    const JsonValue* v = find(obj, key);
    if (v == nullptr) {
        return false;
    }
    if (v->is_bool()) {
        return v->as_bool();
    }
    if (v->is_number()) {
        return v->as_number() != 0.0;
    }
    return false;
}

bool parse_number_or_special(const JsonValue* v, double& out)
{
    if (v == nullptr) {
        return false;
    }
    if (v->is_number()) {
        out = v->as_number();
        return true;
    }
    if (!v->is_string()) {
        return false;
    }
    const std::string text = v->as_string();
    if (text == "nan" || text == "NaN") {
        out = std::numeric_limits<double>::quiet_NaN();
        return true;
    }
    if (text == "inf" || text == "+inf") {
        out = std::numeric_limits<double>::infinity();
        return true;
    }
    if (text == "-inf") {
        out = -std::numeric_limits<double>::infinity();
        return true;
    }
    return false;
}

double get_number_or_special(const JsonValue& obj, std::string_view key, double fallback)
{
    double value = 0.0;
    if (parse_number_or_special(find(obj, key), value)) {
        return value;
    }
    return fallback;
}

void check_exact_double(const char* label, double got, double expected)
{
    if (std::isnan(expected)) {
        if (!std::isnan(got)) {
            dg::test::report_failure(__FILE__, __LINE__,
                                     std::string(label) + ": expected NaN, got " +
                                         std::to_string(got));
        }
        return;
    }
    if (got == 0.0 && expected == 0.0) {
        // Bit-exact signed zero (subss/subsd produce +0.0 where old p07 used -0.0).
        if (std::signbit(got) != std::signbit(expected)) {
            dg::test::report_failure(__FILE__, __LINE__,
                                     std::string(label) + ": zero sign mismatch");
        }
        return;
    }
    if (!(got == expected)) {
        char buffer[192];
        std::snprintf(buffer, sizeof(buffer), "%s: got %.17g expected %.17g", label, got,
                      expected);
        dg::test::report_failure(__FILE__, __LINE__, buffer);
    }
}

void check_vec2(const char* label, double got_x, double got_y, const JsonValue* arr)
{
    DG_CHECK(arr != nullptr && arr->is_array() && arr->as_array().size() == 2);
    if (arr == nullptr || !arr->is_array() || arr->as_array().size() != 2) {
        return;
    }
    check_exact_double((std::string(label) + ".x").c_str(), got_x,
                       arr->as_array()[0].as_number());
    check_exact_double((std::string(label) + ".y").c_str(), got_y,
                       arr->as_array()[1].as_number());
}

void check_snapshot(const rec::OverkillWidgetSnapshot& s, const JsonValue& expected)
{
    DG_CHECK_EQ(s.slide_active, get_bool(expected, "slide_active"));
    DG_CHECK_EQ(s.fade_active, get_bool(expected, "fade_active"));
    DG_CHECK_EQ(s.state_word, static_cast<std::uint32_t>(get_i32(expected, "state_word")));
    check_exact_double("state.elapsed", static_cast<double>(s.elapsed),
                       get_double(expected, "elapsed"));
    check_exact_double("state.opacity", static_cast<double>(s.opacity),
                       get_double(expected, "opacity"));
    check_exact_double("state.translation_x", static_cast<double>(s.translation_x),
                       get_double(expected, "translation_x"));
    check_exact_double("state.translation_y", static_cast<double>(s.translation_y),
                       get_double(expected, "translation_y"));
    DG_CHECK_EQ(s.removed, get_bool(expected, "removed"));
    check_exact_double("state.saved_opacity", static_cast<double>(s.saved_opacity),
                       get_double(expected, "saved_opacity"));
    check_exact_double("state.saved_x", static_cast<double>(s.saved_x),
                       get_double(expected, "saved_x"));
    check_exact_double("state.saved_y", static_cast<double>(s.saved_y),
                       get_double(expected, "saved_y"));
}

void check_overkill_sequence(const JsonValue& inputs, const JsonValue& expected)
{
    const JsonValue* defaults = find(inputs, "defaults");
    const JsonValue empty(JsonValue::make_object());
    const JsonValue& d = defaults != nullptr && defaults->is_object() ? *defaults : empty;
    rec::OverkillWidgetState state(
        static_cast<float>(get_number_or_special(d, "slide_duration", 0.15)),
        static_cast<float>(get_number_or_special(d, "slide_offset_x", -120.0)),
        static_cast<float>(get_number_or_special(d, "fade_duration", 0.2)));
    if (get_bool(inputs, "has_bonus_text", false)) {
        state.attach_bonus_text();
        if (!is_null_member(inputs, "bonus_text")) {
            state.set_text(get_string(inputs, "bonus_text"));
        }
    }

    const JsonValue* ops = find(inputs, "ops");
    const JsonValue* expected_steps = find(expected, "steps");
    DG_CHECK(ops != nullptr && ops->is_array());
    DG_CHECK(expected_steps != nullptr && expected_steps->is_array());
    if (ops == nullptr || expected_steps == nullptr || !ops->is_array() ||
        !expected_steps->is_array()) {
        return;
    }
    DG_CHECK_EQ(ops->as_array().size(), expected_steps->as_array().size());
    for (std::size_t i = 0; i < ops->as_array().size() && i < expected_steps->as_array().size();
         ++i) {
        const JsonValue& op = ops->as_array()[i];
        const JsonValue& exp = expected_steps->as_array()[i];
        DG_CHECK(op.is_array() && !op.as_array().empty());
        if (!op.is_array() || op.as_array().empty()) {
            continue;
        }
        const std::string name = op.as_array()[0].as_string();
        DG_CHECK_EQ(name, get_string(exp, "op"));
        if (name == "show_start") {
            state.show_start();
            check_snapshot(state.snapshot(), *find(exp, "state"));
        } else if (name == "hide") {
            state.hide();
            check_snapshot(state.snapshot(), *find(exp, "state"));
        } else if (name == "tick") {
            double dt = 0.0;
            const JsonValue* dt_value =
                op.as_array().size() > 1 ? &op.as_array()[1] : nullptr;
            DG_CHECK(parse_number_or_special(dt_value, dt));
            state.tick(static_cast<float>(dt));
            check_snapshot(state.snapshot(), *find(exp, "state"));
        } else if (name == "set_text") {
            const std::string text =
                op.as_array().size() > 1 ? op.as_array()[1].as_string() : std::string();
            const bool ok = state.set_text(text);
            DG_CHECK_EQ(ok, get_bool(exp, "return"));
            const JsonValue* bonus = find(exp, "bonus_text");
            if (bonus == nullptr || bonus->is_null()) {
                DG_CHECK(!state.has_bonus_text());
            } else {
                DG_CHECK(state.has_bonus_text());
                DG_CHECK_EQ(state.bonus_text(), bonus->as_string());
            }
        } else {
            dg::test::report_failure(__FILE__, __LINE__, "unknown overkill op " + name);
        }
    }
    check_snapshot(state.snapshot(), *find(expected, "final"));
}

void check_result_flow_contract(const JsonValue& expected)
{
    int scripts_checked = 0;
    for (const auto& entry : expected.as_object()) {
        const std::string& contract_key = entry.first;
        const JsonValue& exp = entry.second;
        const std::string script =
            contract_key == "CS_EVENT_END03_END09"
                ? std::string("CS_EVENT_END03_00/END05_00/END06_00/END07_01/END08_00/END09_00")
                : contract_key;
        const rec::ResultScriptPlan plan = rec::plan_result_script(script);
        ++scripts_checked;
        DG_CHECK(plan.found);
        if (!plan.found) {
            dg::test::report_failure(__FILE__, __LINE__, "script not found: " + script);
            continue;
        }
        std::vector<std::string> got_commands;
        for (const rec::ResultScriptStep& step : plan.steps) {
            got_commands.push_back(step.command);
        }
        std::vector<std::string> expected_commands;
        const JsonValue* cmds = find(exp, "commands");
        DG_CHECK(cmds != nullptr && cmds->is_array());
        if (cmds != nullptr && cmds->is_array()) {
            for (const JsonValue& v : cmds->as_array()) {
                expected_commands.push_back(v.as_string());
            }
        }
        DG_CHECK_EQ(dg::test::to_text(got_commands), dg::test::to_text(expected_commands));
        const JsonValue* eo = find(exp, "exec_order");
        if (eo != nullptr && eo->is_array()) {
            std::vector<int> expected_order;
            for (const JsonValue& v : eo->as_array()) {
                expected_order.push_back(static_cast<int>(v.as_number()));
            }
            DG_CHECK_EQ(join_ints(plan.exec_order), join_ints(expected_order));
        }
    }
    DG_CHECK_EQ(scripts_checked, 9);
}

void check_overkill_constructor_contract(const JsonValue& expected)
{
    const rec::OverkillLayout& layout = rec::overkill_layout();
    const JsonValue* defaults = find(expected, "defaults");
    const JsonValue* cdo = find(expected, "cdo_overrides");
    DG_CHECK(defaults != nullptr && defaults->is_object());
    DG_CHECK(cdo != nullptr && cdo->is_object());
    if (defaults == nullptr || !defaults->is_object() || cdo == nullptr ||
        !cdo->is_object()) {
        return;
    }
    check_vec2("defaults.BandPosition", layout.ctor_band_position.x,
               layout.ctor_band_position.y, find(*defaults, "BandPosition"));
    check_vec2("defaults.BandSize", layout.ctor_band_size.x, layout.ctor_band_size.y,
               find(*defaults, "BandSize"));
    check_exact_double(
        "defaults.SlideInDuration", static_cast<double>(layout.slide_in_duration),
        static_cast<double>(static_cast<float>(get_double(*defaults, "SlideInDuration"))));
    check_exact_double(
        "defaults.SlideInOffsetX", static_cast<double>(layout.slide_in_offset_x),
        static_cast<double>(static_cast<float>(get_double(*defaults, "SlideInOffsetX"))));
    check_exact_double(
        "defaults.FadeOutDuration", static_cast<double>(layout.fade_out_duration),
        static_cast<double>(static_cast<float>(get_double(*defaults, "FadeOutDuration"))));

    const auto float_bits = [](float value) {
        std::uint32_t bits = 0;
        std::memcpy(&bits, &value, sizeof(bits));
        return bits;
    };
    const auto check_bits = [&](const char* label, float value, std::string_view key) {
        const std::string expected_bits = get_string(*defaults, key);
        DG_CHECK(!expected_bits.empty());
        if (expected_bits.empty()) {
            return;
        }
        const unsigned long parsed = std::stoul(expected_bits, nullptr, 16);
        char buffer[128];
        std::snprintf(buffer, sizeof(buffer), "%s bits: got 0x%08lx expected %s",
                      label, static_cast<unsigned long>(float_bits(value)),
                      expected_bits.c_str());
        if (float_bits(value) != static_cast<std::uint32_t>(parsed)) {
            dg::test::report_failure(__FILE__, __LINE__, buffer);
        }
    };
    check_bits("SlideInDuration", layout.slide_in_duration, "SlideInDuration_bits");
    check_bits("SlideInOffsetX", layout.slide_in_offset_x, "SlideInOffsetX_bits");
    check_bits("FadeOutDuration", layout.fade_out_duration, "FadeOutDuration_bits");

    check_vec2("cdo.BandPosition", layout.cdo_band_position.x, layout.cdo_band_position.y,
               find(*cdo, "BandPosition"));
    check_vec2("cdo.BandSize", layout.cdo_band_size.x, layout.cdo_band_size.y,
               find(*cdo, "BandSize"));
    check_vec2("cdo.BandBrush.ImageSize", static_cast<double>(layout.brush_width),
               static_cast<double>(layout.brush_height), find(*cdo, "BandBrush.ImageSize"));
    check_exact_double("cdo.TextFont.Size", static_cast<double>(layout.cdo_font_size),
                       get_double(*cdo, "TextFont.Size"));
    DG_CHECK_EQ(std::string(layout.font_name),
                get_string(*cdo, "TextFont.FontObject"));
    DG_CHECK_EQ(std::string(layout.brush_texture),
                get_string(*cdo, "BandBrush.ResourceObject"));
    DG_CHECK_EQ(std::string(layout.text_key), get_string(*cdo, "text_key"));

    const JsonValue* children = find(expected, "native_children");
    DG_CHECK(children != nullptr && children->is_array());
    const auto& model = rec::overkill_children();
    if (children != nullptr && children->is_array()) {
        DG_CHECK_EQ(children->as_array().size(), model.size());
        for (std::size_t i = 0; i < children->as_array().size() && i < model.size(); ++i) {
            DG_CHECK_EQ(std::string(model[i].name), children->as_array()[i].as_string());
        }
    }
}

void check_wb_coin_runtime_metadata(const JsonValue& expected)
{
    const rec::CoinAnimationConstants& c = rec::coin_animation_constants();
    check_exact_double("timer_seconds", c.timer_interval_seconds,
                       get_double(expected, "timer_seconds", -1.0));
    DG_CHECK_EQ(c.end_animation_start, 0);
    DG_CHECK_EQ(c.end_animation_end, 1);
    DG_CHECK_EQ(c.end_animation_num_loops, 1);
    check_exact_double("end_animation_playback_speed", c.end_animation_playback_speed, 2.0);
    DG_CHECK(c.end_animation_pingpong);
    DG_CHECK(!c.end_uses_out_animation);
    DG_CHECK_EQ(get_string(expected, "end_animation"), std::string("(0,1,1) PingPong 2.0"));
}

}  // namespace

DG_TEST(p16_agent7_agent4_result_ui_vectors_crosscheck)
{
    const std::string path =
        std::string(DG_SCORING_UI_REPO_ROOT) +
        "/analysis/gameplay/p16_agent4_result_ui_vectors.json";
    std::string text;
    std::string error;
    DG_CHECK(dg::gameplay::data::read_text_file(path, text, &error));
    if (!error.empty()) {
        dg::test::report_failure(__FILE__, __LINE__, "read_text_file: " + error);
    }
    JsonValue root;
    dg::gameplay::data::JsonParseError parse_error;
    DG_CHECK(dg::gameplay::data::parse_json(text, root, &parse_error));
    const JsonValue* vectors = find(root, "vectors");
    DG_CHECK(vectors != nullptr && vectors->is_array());
    if (vectors == nullptr || !vectors->is_array()) {
        return;
    }

    std::map<std::string, int> counts;
    int checked = 0;
    int skipped = 0;
    int mismatched = 0;

    for (const JsonValue& vector : vectors->as_array()) {
        if (!vector.is_object()) {
            continue;
        }
        const std::string id = get_string(vector, "id");
        const std::string runner = get_string(vector, "runner");
        const JsonValue* inputs = find(vector, "inputs");
        const JsonValue* expected = find(vector, "expected");
        const int failures_before = dg::test::failure_count();
        DG_CHECK(inputs != nullptr && inputs->is_object());
        DG_CHECK(expected != nullptr);
        if (inputs == nullptr || expected == nullptr) {
            continue;
        }
        bool handled = true;
        if (runner == "calc_drink_deck_bonus") {
            const JsonValue* comps = find(*inputs, "components");
            DG_CHECK(comps != nullptr && comps->is_array());
            std::vector<std::optional<rec::DeckDrinkComponent>> components;
            if (comps != nullptr && comps->is_array()) {
                for (const JsonValue& c : comps->as_array()) {
                    if (c.is_null()) {
                        components.push_back(std::nullopt);
                    } else {
                        rec::DeckDrinkComponent comp;
                        comp.alcohol = get_i32(c, "alcohol");
                        comp.is_special = truthy(c, "is_special");
                        components.push_back(comp);
                    }
                }
            }
            const float a = static_cast<float>(get_double(*inputs, "mult_a", 1.0));
            const float b = static_cast<float>(get_double(*inputs, "mult_b", 1.0));
            const rec::DeckBonusTotals got = rec::calc_drink_deck_bonus(components, a, b);
            DG_CHECK_EQ(got.sum_alcohol, get_i32(*expected, "sum_alcohol"));
            DG_CHECK_EQ(got.special_count, get_i32(*expected, "special_count"));
            DG_CHECK_EQ(got.same_alcohol_count, get_i32(*expected, "same_alcohol_count"));
            DG_CHECK_EQ(got.bonus, get_i32(*expected, "bonus"));
            const rec::DeckBonusTotals agg = rec::calc_drink_deck_bonus_aggregate(
                get_i32(*expected, "sum_alcohol"), get_i32(*expected, "special_count"),
                get_i32(*expected, "same_alcohol_count"), a, b);
            DG_CHECK_EQ(agg.bonus, get_i32(*expected, "bonus"));
        } else if (runner == "make_signed_number_text") {
            const std::int32_t value = get_i32(*inputs, "value");
            const bool space = get_bool(*inputs, "leading_space", false);
            DG_CHECK_EQ(rec::make_signed_number_text(value, space), expected->as_string());
        } else if (runner == "get_excess_alcohol") {
            const JsonValue* fam = find(*inputs, "fam");
            const bool present = fam != nullptr && fam->is_object();
            const std::int32_t got = rec::get_excess_alcohol(
                present, present ? get_i32(*fam, "alcohol") : 0,
                present ? get_i32(*fam, "alcohol_max") : 0);
            DG_CHECK_EQ(got, static_cast<std::int32_t>(expected->as_number()));
        } else if (runner == "is_fam_overkill") {
            const JsonValue* fam = find(*inputs, "fam");
            const JsonValue* status = find(*inputs, "player_status");
            const JsonValue* rule = find(*inputs, "rule");
            rec::OverkillPredicateInput in;
            in.fam_component_present = fam != nullptr && fam->is_object();
            if (in.fam_component_present) {
                in.fam_alcohol = get_i32(*fam, "alcohol");
                in.fam_alcohol_max = get_i32(*fam, "alcohol_max");
            }
            in.player_status_present = status != nullptr && status->is_object();
            if (in.player_status_present) {
                in.player_status_byte_0x120 = static_cast<std::uint32_t>(
                    get_i32(*status, "byte_0x120"));
            }
            in.rule_present = rule != nullptr && rule->is_object();
            if (in.rule_present) {
                if (find(*rule, "0xec") != nullptr) {
                    in.overkill_margin = get_i32(*rule, "0xec");
                } else if (find(*rule, "overkill_margin") != nullptr) {
                    in.overkill_margin = get_i32(*rule, "overkill_margin");
                } else {
                    in.overkill_margin = 10;
                }
            }
            DG_CHECK_EQ(rec::is_fam_overkill(in), expected->as_bool());
        } else if (runner == "resolve_retry_button_text") {
            const bool hide = get_bool(*inputs, "hide_retry_button", false);
            const std::string override_text =
                is_null_member(*inputs, "override_text")
                    ? std::string()
                    : get_string(*inputs, "override_text");
            const std::string default_text = get_string(*inputs, "default_text");
            DG_CHECK_EQ(rec::resolve_retry_button_text(hide, override_text, default_text),
                        expected->as_string());
        } else if (runner == "is_level_up_only") {
            const std::uint32_t flag = static_cast<std::uint32_t>(
                get_i32(*inputs, "flag_byte_0x328"));
            DG_CHECK_EQ(rec::is_level_up_only(flag), expected->as_bool());
        } else if (runner == "set_level_up_only") {
            const std::uint32_t flag = static_cast<std::uint32_t>(
                get_i32(*inputs, "flag_byte_0x328"));
            const bool value = get_bool(*inputs, "value");
            DG_CHECK_EQ(rec::set_level_up_only(flag, value),
                        static_cast<std::uint32_t>(expected->as_number()));
        } else if (runner == "challenge_check") {
            const bool got = rec::challenge_check(
                get_bool(*inputs, "subsystem_present", true),
                get_i32(*inputs, "challenge_flag_3f0", 0),
                get_bool(*inputs, "demo_build", false));
            DG_CHECK_EQ(got, expected->as_bool());
        } else if (runner == "get_retry_open_level_options") {
            const std::string got = rec::get_retry_open_level_options(
                get_bool(*inputs, "has_gi", true), get_bool(*inputs, "has_subsystem", true),
                get_i32(*inputs, "challenge_flag_3f0", 0),
                get_i32(*inputs, "continue_flag_1b7", 0),
                get_i32(*inputs, "flag_1d4", 0), get_i32(*inputs, "flag_1b5", 0),
                get_bool(*inputs, "demo_build", false));
            DG_CHECK_EQ(got, expected->as_string());
        } else if (runner == "plan_show_overkill_bonus") {
            const rec::OverkillShowPlan plan = rec::plan_show_overkill_bonus(
                get_bool(*inputs, "widget_exists"), get_bool(*inputs, "fade_active"));
            DG_CHECK_EQ(plan.create_widget, get_bool(*expected, "create_widget"));
            DG_CHECK_EQ(plan.call_show, get_bool(*expected, "call_show"));
            DG_CHECK_EQ(plan.restart_slide, get_bool(*expected, "restart_slide"));
            DG_CHECK_EQ(plan.set_text, get_bool(*expected, "set_text"));
        } else if (runner == "overkill_widget_sequence") {
            check_overkill_sequence(*inputs, *expected);
        } else if (runner == "wb_coin_step") {
            const std::int32_t current = get_i32(*inputs, "current");
            const std::int32_t goal = get_i32(*inputs, "goal");
            DG_CHECK_EQ(rec::wb_coin_step(current, goal),
                        static_cast<std::int32_t>(expected->as_number()));
        } else if (runner == "wb_coin_tick_sequence") {
            std::int32_t current = get_i32(*inputs, "current");
            const std::int32_t goal = get_i32(*inputs, "goal");
            const std::int32_t start = current;
            const int steps = get_i32(*inputs, "steps");
            const JsonValue* exp_trace = find(*expected, "trace");
            DG_CHECK(exp_trace != nullptr && exp_trace->is_array());
            std::vector<std::int32_t> trace;
            for (int i = 0; i < steps; ++i) {
                current = rec::wb_coin_tick(current, goal);
                trace.push_back(current);
                if (current == goal) {
                    break;
                }
            }
            std::vector<std::int32_t> expected_trace;
            if (exp_trace != nullptr && exp_trace->is_array()) {
                for (const JsonValue& v : exp_trace->as_array()) {
                    expected_trace.push_back(static_cast<std::int32_t>(v.as_number()));
                }
            }
            DG_CHECK_EQ(join_ints(trace), join_ints(expected_trace));
            DG_CHECK_EQ(current, get_i32(*expected, "final"));
            DG_CHECK_EQ(current == goal, get_bool(*expected, "reached"));
            DG_CHECK_EQ(rec::wb_coin_step(start, goal), get_i32(*expected, "step_from_start"));
        } else if (runner == "board_count_up_play_rate") {
            const std::int32_t length = get_i32(*inputs, "count_up_length");
            const float end_time = static_cast<float>(
                get_number_or_special(*inputs, "end_time", 0.0));
            const float duration = static_cast<float>(
                get_number_or_special(*inputs, "duration", 0.0));
            const double got = rec::board_count_up_play_rate(length, end_time, duration);
            check_exact_double(id.c_str(), got, expected->as_number());
        } else if (runner == "alcohol_update_effect_duration") {
            const float interval_min = static_cast<float>(
                get_number_or_special(*inputs, "interval_min", 0.5));
            const float interval_max = static_cast<float>(
                get_number_or_special(*inputs, "interval_max", 1.0));
            const std::int32_t min_count =
                static_cast<std::int32_t>(get_number_or_special(*inputs, "min_count", 1.0));
            const std::int32_t max_count =
                static_cast<std::int32_t>(get_number_or_special(*inputs, "max_count", 5.0));
            const float got = rec::alcohol_update_effect_duration(
                get_i32(*inputs, "count_up_length"), interval_min, interval_max,
                min_count, max_count);
            check_exact_double(id.c_str(), static_cast<double>(got), expected->as_number());
        } else if (runner == "overkill_constructor_contract") {
            check_overkill_constructor_contract(*expected);
        } else if (runner == "wb_coin_runtime_metadata") {
            check_wb_coin_runtime_metadata(*expected);
        } else if (runner == "result_flow_contract") {
            check_result_flow_contract(*expected);
        } else {
            handled = false;
        }
        if (handled) {
            ++checked;
            ++counts[runner];
            if (dg::test::failure_count() != failures_before) {
                ++mismatched;
            }
        } else {
            ++skipped;
        }
    }

    DG_CHECK_EQ(checked, 135);
    DG_CHECK_EQ(skipped, 24);
    DG_CHECK_EQ(vectors->as_array().size(), 159u);
    DG_CHECK_EQ(counts["calc_drink_deck_bonus"], 19);
    DG_CHECK_EQ(counts["overkill_widget_sequence"], 18);
    DG_CHECK_EQ(counts["is_fam_overkill"], 11);
    DG_CHECK_EQ(counts["get_retry_open_level_options"], 10);
    DG_CHECK_EQ(counts["wb_coin_step"], 8);
    DG_CHECK_EQ(counts["wb_coin_tick_sequence"], 6);
    DG_CHECK_EQ(counts["board_count_up_play_rate"], 7);
    DG_CHECK_EQ(counts["alcohol_update_effect_duration"], 12);
    DG_CHECK_EQ(counts["result_flow_contract"], 1);
    std::printf(
        "p16_agent7 agent-4 crosscheck: %d/%d handled vectors matched, %d mismatched "
        "(132 executable + 3 contract/metadata; %d/159 outside recovered_result_composition)\n",
        checked - mismatched, checked, mismatched, skipped);
}

DG_TEST(p16_agent7_native_nan_and_double_precision_edges)
{
    const float nan = std::numeric_limits<float>::quiet_NaN();

    // Native Tick 0x144E76130 uses MINSS/MAXSS: NaN dt -> alpha 1.0 in both
    // branches, so the slide completes and the fade completes/removes.
    {
        rec::OverkillWidgetState state;
        state.show_start();
        state.tick(nan);
        const rec::OverkillWidgetSnapshot snap = state.snapshot();
        DG_CHECK(!snap.slide_active);
        DG_CHECK_EQ(snap.state_word, 0u);
        check_exact_double("nan_dt_slide.opacity", snap.opacity, 1.0);
        check_exact_double("nan_dt_slide.translation_x", snap.translation_x, 0.0);
    }
    {
        rec::OverkillWidgetState state;
        state.show_start();
        state.tick(0.2f);
        state.hide();
        state.tick(nan);
        const rec::OverkillWidgetSnapshot snap = state.snapshot();
        DG_CHECK(!snap.fade_active);
        DG_CHECK(snap.removed);
        DG_CHECK_EQ(snap.state_word, 0u);
        check_exact_double("nan_dt_fade.opacity", snap.opacity, 0.0);
        check_exact_double("nan_dt_fade.translation_x", snap.translation_x, -120.0);
        check_exact_double("nan_dt_fade.translation_y", snap.translation_y, 0.0);
    }

    // NaN slide/fade durations: duration = NaN takes the native non-positive
    // path (alpha=1) for slide; fade hide retains state, tick completes.
    {
        rec::OverkillWidgetState state(nan, -120.0f, 0.2f);
        state.show_start();
        state.tick(0.1f);
        const rec::OverkillWidgetSnapshot snap = state.snapshot();
        DG_CHECK(!snap.slide_active);
        check_exact_double("nan_slide_duration.opacity", snap.opacity, 1.0);
        check_exact_double("nan_slide_duration.translation_x", snap.translation_x, 0.0);
    }
    {
        rec::OverkillWidgetState state(0.15f, -120.0f, nan);
        state.show_start();
        state.tick(0.2f);
        state.hide();
        DG_CHECK(state.snapshot().fade_active);
        DG_CHECK(!state.snapshot().removed);
        state.tick(0.1f);
        const rec::OverkillWidgetSnapshot snap = state.snapshot();
        DG_CHECK(!snap.fade_active);
        DG_CHECK(snap.removed);
        check_exact_double("nan_fade_duration.opacity", snap.opacity, 0.0);
        check_exact_double("nan_fade_duration.translation_x", snap.translation_x, -120.0);
    }

    // Non-dyadic fade translation is double precision (cvtps2pd/cvtss2sd +
    // subsd/mulsd/addsd), not rounded to float32; opacity uses subss order.
    {
        rec::OverkillWidgetState state;
        state.show_start();
        state.tick(0.05f);
        state.hide();
        state.tick(0.07f);
        const rec::OverkillWidgetSnapshot snap = state.snapshot();
        check_exact_double("non_dyadic_fade.opacity", snap.opacity, 0.21666665375232697);
        check_exact_double("non_dyadic_fade.translation_x", snap.translation_x,
                           -93.99999976158142);
        check_exact_double("non_dyadic_fade.saved_x", snap.saved_x, -80.0);
        const rec::OverkillVisualState visual = rec::overkill_visual_state(state);
        check_exact_double("non_dyadic_fade.band_x", visual.band_x,
                           36.0 + (-93.99999976158142));
    }

    // Slide x SSE order: offset - (offset * alpha) in float32.
    {
        rec::OverkillWidgetState state;
        state.show_start();
        state.tick(0.1f);
        const rec::OverkillWidgetSnapshot snap = state.snapshot();
        check_exact_double("slide_0_1.opacity", snap.opacity, 0.6666666269302368);
        check_exact_double("slide_0_1.translation_x", snap.translation_x,
                           -40.00000762939453);
    }

    // U13: WB_MainGame_Board_Score.ExecuteUbergraph (UMG L1166-L1588) divides
    // in double: 1.0 / ((double(duration) / double(length)) / double(end_time)).
    // (3, 0.2f, 0.3f) therefore yields 1.9999999503294648, NOT float32 2.0.
    check_exact_double("board_rate_non_dyadic",
                       rec::board_count_up_play_rate(3, 0.2f, 0.3f),
                       1.9999999503294648);
    check_exact_double("board_rate_positive",
                       rec::board_count_up_play_rate(10, 0.5f, 2.5f), 2.0);
    check_exact_double("board_rate_zero_length_fallback",
                       rec::board_count_up_play_rate(0, 0.5f, 2.0f), 1.0);
    check_exact_double("board_rate_zero_end_time_fallback",
                       rec::board_count_up_play_rate(10, 0.0f, 2.5f), 1.0);
    check_exact_double("board_rate_zero_duration",
                       rec::board_count_up_play_rate(5, 1.0f, 0.0f), 1.0);
    check_exact_double("board_rate_negative_duration",
                       rec::board_count_up_play_rate(5, 1.0f, -1.0f), 1.0);
    check_exact_double("board_rate_negative_length",
                       rec::board_count_up_play_rate(-3, 0.5f, 1.0f), 1.0);
    check_exact_double("board_rate_nan_end_time_fallback",
                       rec::board_count_up_play_rate(
                           10, std::numeric_limits<float>::quiet_NaN(), 2.5f),
                       1.0);
    check_exact_double("board_rate_nan_duration_fallback",
                       rec::board_count_up_play_rate(
                           10, 0.5f, std::numeric_limits<float>::quiet_NaN()),
                       1.0);

    // U13 GetAlcoholUpdateEffectDuration 0x144de95d0 SSE order:
    // diff/range float divide, minss(.,1.0f) (NaN->1.0f), maxss(.,0.0f),
    // span=subss(max_interval,min_interval), addss(mulss(t,span),min_interval).
    check_exact_double("duration_default_0", rec::alcohol_update_effect_duration(0), 0.5);
    check_exact_double("duration_default_1", rec::alcohol_update_effect_duration(1), 0.5);
    check_exact_double("duration_default_2", rec::alcohol_update_effect_duration(2), 0.625);
    check_exact_double("duration_default_3", rec::alcohol_update_effect_duration(3), 0.75);
    check_exact_double("duration_default_4", rec::alcohol_update_effect_duration(4), 0.875);
    check_exact_double("duration_default_5", rec::alcohol_update_effect_duration(5), 1.0);
    check_exact_double("duration_default_6", rec::alcohol_update_effect_duration(6), 1.0);
    check_exact_double("duration_negative_count",
                       rec::alcohol_update_effect_duration(-5), 0.5);
    check_exact_double("duration_non_dyadic_f32_order",
                       rec::alcohol_update_effect_duration(3, 0.1f, 0.7f),
                       0.3999999761581421);
    check_exact_double("duration_custom_interval_range",
                       rec::alcohol_update_effect_duration(7, 0.2f, 0.6f, 3, 11),
                       0.40000003576278687);
    check_exact_double("duration_zero_range_nan_high",
                       rec::alcohol_update_effect_duration(5, 0.5f, 1.0f, 5, 5), 1.0);
    check_exact_double("duration_zero_range_neg_low",
                       rec::alcohol_update_effect_duration(2, 0.5f, 1.0f, 5, 5), 0.5);
    check_exact_double("duration_negative_range",
                       rec::alcohol_update_effect_duration(7, 0.5f, 1.0f, 10, 5),
                       0.800000011920929);
}

int main()
{
    return run_gameplay_test_suite("p16_agent7_result_ui_crosscheck");
}

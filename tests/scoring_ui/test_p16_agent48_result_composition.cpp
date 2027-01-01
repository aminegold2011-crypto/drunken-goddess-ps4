// p16 helper agent-48: vector-driven tests for the recovered result-screen
// composition module (src/scoring_ui/recovered_result_composition.{h,cpp}).
//
// Runs the p07 reference vectors (analysis/gameplay/scoring_vectors.json) that
// belong to the result-UI slice (H8/U09, H9/U10, U12, U13, U16, U18) against the
// C++ recovered implementation, plus the p07 result-flow script composition
// (H10/U14/U15/U16) and native WB_OverkillBonus layout assertions.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <limits>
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

int get_int(const JsonValue& obj, std::string_view key, int fallback = 0)
{
    const JsonValue* v = find(obj, key);
    if (v == nullptr || !v->is_number()) {
        return fallback;
    }
    return static_cast<int>(v->as_number());
}

double get_double(const JsonValue& obj, std::string_view key, double fallback = 0.0)
{
    const JsonValue* v = find(obj, key);
    if (v == nullptr || !v->is_number()) {
        return fallback;
    }
    return v->as_number();
}

double get_number_or_special(const JsonValue& obj, std::string_view key, double fallback = 0.0)
{
    const JsonValue* v = find(obj, key);
    if (v == nullptr) {
        return fallback;
    }
    if (v->is_number()) {
        return v->as_number();
    }
    if (v->is_string()) {
        const std::string text = v->as_string();
        if (text == "nan" || text == "NaN") {
            return std::numeric_limits<double>::quiet_NaN();
        }
        if (text == "inf" || text == "+inf") {
            return std::numeric_limits<double>::infinity();
        }
        if (text == "-inf") {
            return -std::numeric_limits<double>::infinity();
        }
    }
    return fallback;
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

void check_float(const char* label, double got, double expected)
{
    DG_CHECK_NEAR(got, expected, 1e-9);
    if (expected == 0.0) {
        if (std::signbit(got) != std::signbit(expected)) {
            dg::test::report_failure(__FILE__, __LINE__,
                                     std::string(label) + ": zero sign mismatch");
        }
    }
}

void check_snapshot(const rec::OverkillWidgetSnapshot& s, const JsonValue& expected,
                    const double* expected_translation_x_override = nullptr)
{
    DG_CHECK_EQ(s.slide_active, get_bool(expected, "slide_active"));
    DG_CHECK_EQ(s.fade_active, get_bool(expected, "fade_active"));
    DG_CHECK_EQ(s.state_word, static_cast<std::uint32_t>(get_int(expected, "state_word")));
    check_float("elapsed", s.elapsed, get_double(expected, "elapsed"));
    check_float("opacity", s.opacity, get_double(expected, "opacity"));
    const double expected_tx = expected_translation_x_override != nullptr
                                   ? *expected_translation_x_override
                                   : get_double(expected, "translation_x");
    check_float("translation_x", s.translation_x, expected_tx);
    check_float("translation_y", s.translation_y, get_double(expected, "translation_y"));
    DG_CHECK_EQ(s.removed, get_bool(expected, "removed"));
    check_float("saved_opacity", s.saved_opacity, get_double(expected, "saved_opacity"));
    check_float("saved_x", s.saved_x, get_double(expected, "saved_x"));
    check_float("saved_y", s.saved_y, get_double(expected, "saved_y"));
}

std::string join_ints(const std::vector<int>& values)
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

float get_float_or_nan(const JsonValue& obj, std::string_view key, double fallback)
{
    const JsonValue* v = find(obj, key);
    if (v != nullptr && v->is_string() && v->as_string() == "nan") {
        return std::numeric_limits<float>::quiet_NaN();
    }
    return static_cast<float>(get_double(obj, key, fallback));
}

void check_overkill_sequence(const JsonValue& inputs, const JsonValue& expected)
{
    const JsonValue* defaults = find(inputs, "defaults");
    const JsonValue empty(JsonValue::make_object());
    const JsonValue& d = defaults != nullptr && defaults->is_object() ? *defaults : empty;
    rec::OverkillWidgetState state(
        get_float_or_nan(d, "slide_duration", 0.15),
        get_float_or_nan(d, "slide_offset_x", -120.0),
        get_float_or_nan(d, "fade_duration", 0.2));
    if (get_bool(inputs, "has_bonus_text", false)) {
        state.attach_bonus_text();
        state.set_text(get_string(inputs, "bonus_text", "Overkill Bonus"));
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
        const JsonValue* exp_state = find(exp, "state");
        if (name == "show_start") {
            state.show_start();
            check_snapshot(state.snapshot(), *exp_state);
        } else if (name == "hide") {
            state.hide();
            check_snapshot(state.snapshot(), *exp_state);
        } else if (name == "tick") {
            const double dt = op.as_array().size() > 1 ? op.as_array()[1].as_number() : 0.0;
            state.tick(static_cast<float>(dt));
            check_snapshot(state.snapshot(), *exp_state);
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

void check_result_flow(const JsonValue& expected_event_scripts, int& scripts_checked)
{
    for (const auto& entry : expected_event_scripts.as_object()) {
        const std::string& name = entry.first;
        const JsonValue& exp = entry.second;
        const rec::ResultScriptPlan plan = rec::plan_result_script(name);
        ++scripts_checked;
        if (!plan.found) {
            dg::test::report_failure(__FILE__, __LINE__, "script not found: " + name);
            continue;
        }
        DG_CHECK_EQ(plan.script, name);
        std::vector<int> expected_order;
        const JsonValue* eo = find(exp, "exec_order");
        if (eo != nullptr && eo->is_array()) {
            for (const JsonValue& v : eo->as_array()) {
                expected_order.push_back(static_cast<int>(v.as_number()));
            }
        }
        DG_CHECK_EQ(join_ints(plan.exec_order), join_ints(expected_order));
        std::vector<std::string> expected_commands;
        const JsonValue* cmds = find(exp, "commands");
        if (cmds != nullptr && cmds->is_array()) {
            for (const JsonValue& v : cmds->as_array()) {
                expected_commands.push_back(v.as_string());
            }
        }
        std::vector<std::string> got_commands;
        for (const rec::ResultScriptStep& step : plan.steps) {
            got_commands.push_back(step.command);
        }
        DG_CHECK_EQ(dg::test::to_text(got_commands), dg::test::to_text(expected_commands));
        DG_CHECK_EQ(static_cast<int>(plan.steps.size()),
                    static_cast<int>(expected_commands.size()));
        for (std::size_t i = 0; i < plan.steps.size() && i < expected_order.size(); ++i) {
            DG_CHECK_EQ(plan.steps[i].exec_index, expected_order[i]);
        }
        if (const JsonValue* note = find(exp, "note"); note != nullptr && note->is_string()) {
            DG_CHECK_EQ(std::string(plan.note), note->as_string());
        } else {
            DG_CHECK_EQ(std::string(plan.note), std::string());
        }
    }
}

}  // namespace

DG_TEST(recovered_result_vectors_h8_h9_u12_u16_u18)
{
    const std::string path =
        std::string(DG_SCORING_UI_REPO_ROOT) + "/analysis/gameplay/scoring_vectors.json";
    std::string text;
    std::string error;
    DG_CHECK(dg::gameplay::data::read_text_file(path, text, &error));
    JsonValue root;
    dg::gameplay::data::JsonParseError parse_error;
    DG_CHECK(dg::gameplay::data::parse_json(text, root, &parse_error));
    const JsonValue* vectors = find(root, "vectors");
    DG_CHECK(vectors != nullptr && vectors->is_array());
    if (vectors == nullptr || !vectors->is_array()) {
        return;
    }

    int handled = 0;
    int snapshots_handled = 0;
    int out_of_scope = 0;
    int deck = 0;
    int signed_text = 0;
    int excess = 0;
    int overkill = 0;
    int retry_text = 0;
    int level_up_only = 0;
    int set_level_up = 0;
    int challenge = 0;
    int retry_options = 0;
    int overkill_plans = 0;
    int overkill_seq = 0;
    int coin_step = 0;
    int coin_tick = 0;
    int board_duration = 0;
    int board_rate = 0;

    for (const JsonValue& vector : vectors->as_array()) {
        if (!vector.is_object()) {
            continue;
        }
        const std::string id = get_string(vector, "id");
        const std::string runner = get_string(vector, "runner");
        const JsonValue* inputs = find(vector, "inputs");
        const JsonValue* expected = find(vector, "expected");
        if (inputs == nullptr || expected == nullptr) {
            continue;
        }
        bool consumed = true;

        if (runner == "calc_drink_deck_bonus") {
            ++deck;
            const JsonValue* comps = find(*inputs, "components");
            DG_CHECK(comps != nullptr && comps->is_array());
            std::vector<std::optional<rec::DeckDrinkComponent>> components;
            for (const JsonValue& c : comps->as_array()) {
                if (c.is_null()) {
                    components.push_back(std::nullopt);
                } else {
                    rec::DeckDrinkComponent comp;
                    comp.alcohol = get_int(c, "alcohol");
                    comp.is_special = get_int(c, "is_special", 0) != 0;
                    components.push_back(comp);
                }
            }
            const float a = static_cast<float>(get_double(*inputs, "mult_a", 1.0));
            const float b = static_cast<float>(get_double(*inputs, "mult_b", 1.0));
            const rec::DeckBonusTotals got = rec::calc_drink_deck_bonus(components, a, b);
            DG_CHECK_EQ(got.sum_alcohol, get_int(*expected, "sum_alcohol"));
            DG_CHECK_EQ(got.special_count, get_int(*expected, "special_count"));
            DG_CHECK_EQ(got.same_alcohol_count, get_int(*expected, "same_alcohol_count"));
            DG_CHECK_EQ(got.bonus, get_int(*expected, "bonus"));
            const rec::DeckBonusTotals agg = rec::calc_drink_deck_bonus_aggregate(
                get_int(*expected, "sum_alcohol"), get_int(*expected, "special_count"),
                get_int(*expected, "same_alcohol_count"), a, b);
            DG_CHECK_EQ(agg.bonus, get_int(*expected, "bonus"));
        } else if (runner == "make_signed_number_text") {
            ++signed_text;
            const int value = get_int(*inputs, "value");
            const bool space = get_bool(*inputs, "leading_space", false);
            DG_CHECK_EQ(rec::make_signed_number_text(value, space), expected->as_string());
        } else if (runner == "get_excess_alcohol") {
            ++excess;
            const JsonValue* fam = find(*inputs, "fam");
            const bool present = fam != nullptr && fam->is_object();
            const int got = rec::get_excess_alcohol(
                present, present ? get_int(*fam, "alcohol") : 0,
                present ? get_int(*fam, "alcohol_max") : 0);
            DG_CHECK_EQ(got, static_cast<int>(expected->as_number()));
        } else if (runner == "is_fam_overkill") {
            ++overkill;
            const JsonValue* fam = find(*inputs, "fam");
            const JsonValue* status = find(*inputs, "player_status");
            const JsonValue* rule = find(*inputs, "rule");
            rec::OverkillPredicateInput in;
            in.fam_component_present = fam != nullptr && fam->is_object();
            if (in.fam_component_present) {
                in.fam_alcohol = get_int(*fam, "alcohol");
                in.fam_alcohol_max = get_int(*fam, "alcohol_max");
            }
            in.player_status_present = status != nullptr && status->is_object();
            if (in.player_status_present) {
                in.player_status_byte_0x120 =
                    static_cast<std::uint32_t>(get_int(*status, "byte_0x120"));
            }
            in.rule_present = rule != nullptr && rule->is_object();
            if (in.rule_present) {
                in.overkill_margin = get_int(*rule, "0xec");
            }
            DG_CHECK_EQ(rec::is_fam_overkill(in), expected->as_bool());
        } else if (runner == "resolve_retry_button_text") {
            ++retry_text;
            const bool hide = get_bool(*inputs, "hide_retry_button", false);
            const std::string override_text =
                is_null_member(*inputs, "override_text")
                    ? std::string()
                    : get_string(*inputs, "override_text");
            const std::string default_text = get_string(*inputs, "default_text");
            DG_CHECK_EQ(rec::resolve_retry_button_text(hide, override_text, default_text),
                        expected->as_string());
        } else if (runner == "is_level_up_only") {
            ++level_up_only;
            const std::uint32_t flag =
                static_cast<std::uint32_t>(get_int(*inputs, "flag_byte_0x328"));
            DG_CHECK_EQ(rec::is_level_up_only(flag), expected->as_bool());
        } else if (runner == "set_level_up_only") {
            ++set_level_up;
            const std::uint32_t flag =
                static_cast<std::uint32_t>(get_int(*inputs, "flag_byte_0x328"));
            const bool value = get_bool(*inputs, "value");
            DG_CHECK_EQ(rec::set_level_up_only(flag, value),
                        static_cast<std::uint32_t>(expected->as_number()));
        } else if (runner == "challenge_check") {
            ++challenge;
            const bool got = rec::challenge_check(
                get_bool(*inputs, "subsystem_present", true),
                get_int(*inputs, "challenge_flag_3f0", 0),
                get_bool(*inputs, "demo_build", false));
            DG_CHECK_EQ(got, expected->as_bool());
        } else if (runner == "get_retry_open_level_options") {
            ++retry_options;
            const std::string got = rec::get_retry_open_level_options(
                get_bool(*inputs, "has_gi", true), get_bool(*inputs, "has_subsystem", true),
                get_int(*inputs, "challenge_flag_3f0", 0),
                get_int(*inputs, "continue_flag_1b7", 0), get_int(*inputs, "flag_1d4", 0),
                get_int(*inputs, "flag_1b5", 0), get_bool(*inputs, "demo_build", false));
            DG_CHECK_EQ(got, expected->as_string());
        } else if (runner == "plan_show_overkill_bonus") {
            ++overkill_plans;
            const rec::OverkillShowPlan plan = rec::plan_show_overkill_bonus(
                get_bool(*inputs, "widget_exists"), get_bool(*inputs, "fade_active"));
            DG_CHECK_EQ(plan.create_widget, get_bool(*expected, "create_widget"));
            DG_CHECK_EQ(plan.call_show, get_bool(*expected, "call_show"));
            DG_CHECK_EQ(plan.restart_slide, get_bool(*expected, "restart_slide"));
            DG_CHECK_EQ(plan.set_text, get_bool(*expected, "set_text"));
        } else if (runner == "overkill_widget_sequence") {
            ++overkill_seq;
            check_overkill_sequence(*inputs, *expected);
        } else if (runner == "wb_coin_step") {
            ++coin_step;
            const int current = get_int(*inputs, "current");
            const int goal = get_int(*inputs, "goal");
            DG_CHECK_EQ(rec::wb_coin_step(current, goal),
                        static_cast<int>(expected->as_number()));
        } else if (runner == "wb_coin_tick_sequence") {
            ++coin_tick;
            int current = get_int(*inputs, "current");
            const int goal = get_int(*inputs, "goal");
            const int start = current;
            const int steps = get_int(*inputs, "steps");
            const JsonValue* exp_trace = find(*expected, "trace");
            DG_CHECK(exp_trace != nullptr && exp_trace->is_array());
            std::vector<int> trace;
            for (int i = 0; i < steps; ++i) {
                current = rec::wb_coin_tick(current, goal);
                trace.push_back(current);
                if (current == goal) {
                    break;
                }
            }
            std::vector<int> expected_trace;
            if (exp_trace != nullptr && exp_trace->is_array()) {
                for (const JsonValue& v : exp_trace->as_array()) {
                    expected_trace.push_back(static_cast<int>(v.as_number()));
                }
            }
            DG_CHECK_EQ(join_ints(trace), join_ints(expected_trace));
            DG_CHECK_EQ(current, get_int(*expected, "final"));
            DG_CHECK_EQ(current == goal, get_bool(*expected, "reached"));
            DG_CHECK_EQ(rec::wb_coin_step(start, goal), get_int(*expected, "step_from_start"));
        } else if (runner == "alcohol_update_effect_duration") {
            ++board_duration;
            const float got = rec::alcohol_update_effect_duration(
                get_int(*inputs, "count_up_length"),
                static_cast<float>(get_double(*inputs, "interval_min", 0.5)),
                static_cast<float>(get_double(*inputs, "interval_max", 1.0)),
                get_int(*inputs, "min_count", 1), get_int(*inputs, "max_count", 5));
            DG_CHECK_EQ(static_cast<double>(got), expected->as_number());
        } else if (runner == "board_count_up_play_rate") {
            ++board_rate;
            const double got = rec::board_count_up_play_rate(
                get_int(*inputs, "count_up_length"),
                static_cast<float>(get_number_or_special(*inputs, "end_time", 0.0)),
                static_cast<float>(get_number_or_special(*inputs, "duration", 0.0)));
            DG_CHECK_EQ(got, expected->as_number());
        } else if (runner == "result_flow_snapshot") {
            // Eight snapshot vectors exist overall. Five assert recovered
            // primitives implemented in this module; U18_010 (widget string
            // catalog) and U16_039 (native flow metadata) are metadata
            // snapshots whose primitives are asserted by the vector tests and
            // the scoring_ui binder tests; U20_001 is out of this slice.
            if (id == "H10_U14_014_coin_flow_win_and_draw_commands") {
                ++snapshots_handled;
                // H10 stores scripts as flat "event_scripts.<name>" keys.
                JsonValue::Object script_map;
                const std::string prefix = "event_scripts.";
                for (const auto& entry : expected->as_object()) {
                    if (entry.first.rfind(prefix, 0) == 0) {
                        script_map[entry.first.substr(prefix.size())] = entry.second;
                    }
                }
                DG_CHECK(script_map.size() >= 3);
                const JsonValue scripts = JsonValue::make_object(script_map);
                int scripts_checked = 0;
                check_result_flow(scripts, scripts_checked);
                DG_CHECK_EQ(scripts_checked, 3);
                const JsonValue* bytecode = find(*expected, "add_coin_battle_win_bytecode");
                DG_CHECK(bytecode != nullptr && bytecode->is_array());
                if (bytecode != nullptr && bytecode->is_array()) {
                    const auto& got = rec::add_coin_battle_win_bytecode();
                    DG_CHECK_EQ(got.size(), bytecode->as_array().size());
                    for (std::size_t i = 0;
                         i < got.size() && i < bytecode->as_array().size(); ++i) {
                        DG_CHECK_EQ(got[i], bytecode->as_array()[i].as_string());
                    }
                }
                // Gating snapshot: UseMoney only disables below cost, no deduction.
                const rec::ChoiceGating gated = rec::evaluate_choice_gating(9, true, 10);
                DG_CHECK(gated.right_button_disabled);
                DG_CHECK(!gated.deducts_coin);
            } else if (id == "U15_108_result_flow_event_scripts_and_levels") {
                ++snapshots_handled;
                const JsonValue* scripts = find(*expected, "event_scripts");
                DG_CHECK(scripts != nullptr && scripts->is_object());
                if (scripts != nullptr && scripts->is_object()) {
                    int scripts_checked = 0;
                    check_result_flow(*scripts, scripts_checked);
                    DG_CHECK_EQ(scripts_checked, 9);
                }
            } else if (id == "U12_010_wb_coin_bytecode_and_end_semantics") {
                ++snapshots_handled;
                const rec::CoinAnimationConstants& c = rec::coin_animation_constants();
                DG_CHECK_NEAR(c.timer_interval_seconds, 0.02, 1e-12);
                DG_CHECK_EQ(c.end_animation_start, 0);
                DG_CHECK_EQ(c.end_animation_end, 1);
                DG_CHECK_EQ(c.end_animation_num_loops, 1);
                DG_CHECK_NEAR(c.end_animation_playback_speed, 2.0, 1e-12);
                DG_CHECK(c.end_animation_pingpong);
                DG_CHECK(!c.end_uses_out_animation);
                DG_CHECK_EQ(rec::make_signed_number_text(25), std::string("+25"));
                // Step/tick formulas are exercised by the U12 vectors above.
            } else if (id == "H9_U10_114_overkill_defaults_and_widget_layout") {
                ++snapshots_handled;
                const rec::OverkillLayout& l = rec::overkill_layout();
                DG_CHECK_EQ(l.ctor_band_position.x, 24.0);
                DG_CHECK_EQ(l.ctor_band_position.y, 200.0);
                DG_CHECK_EQ(l.ctor_band_size.x, 300.0);
                DG_CHECK_EQ(l.ctor_band_size.y, 40.0);
                DG_CHECK_EQ(l.cdo_band_position.x, 36.0);
                DG_CHECK_EQ(l.cdo_band_position.y, 290.0);
                DG_CHECK_EQ(l.cdo_band_size.x, 430.0);
                DG_CHECK_EQ(l.cdo_band_size.y, 34.0);
                DG_CHECK_EQ(l.cdo_font_size, 20);
                DG_CHECK_EQ(std::string(l.font_name), std::string("Font_Heading"));
                DG_CHECK_EQ(std::string(l.text_key), std::string("SYS_05BTN_ING_070"));
                DG_CHECK_EQ(l.brush_width, 430);
                DG_CHECK_EQ(l.brush_height, 34);
                DG_CHECK_EQ(l.widget_visibility_slate, 3u);
                const auto& children = rec::overkill_children();
                DG_CHECK_EQ(children.size(), 4u);
                DG_CHECK_EQ(std::string(children[0].name), std::string("OverkillRoot"));
                DG_CHECK_EQ(std::string(children[1].name), std::string("OverkillBand"));
                DG_CHECK_EQ(std::string(children[2].name), std::string("OverkillBackground"));
                DG_CHECK_EQ(std::string(children[3].name), std::string("OverkillText"));
            } else if (id == "U13_001_board_play_rate_metadata") {
                ++snapshots_handled;
                // Native double formula 1.0/((duration/length)/end_time), else 1.0.
                DG_CHECK_EQ(rec::board_count_up_play_rate(10, 2.0f, 4.0f), 5.0);
                DG_CHECK_EQ(rec::board_count_up_play_rate(10, 2.0f, 0.0f), 1.0);
                DG_CHECK_EQ(rec::board_count_up_play_rate(10, 2.0f, -1.0f), 1.0);
                DG_CHECK_EQ(rec::board_count_up_play_rate(3, 0.2f, 0.3f), 1.9999999503294648);
                DG_CHECK_EQ(rec::alcohol_update_effect_duration(3), 0.75f);
            } else {
                consumed = false;
            }
        } else {
            consumed = false;
        }
        if (consumed) {
            ++handled;
        } else {
            ++out_of_scope;
        }
    }

    DG_CHECK_EQ(deck, 13);
    DG_CHECK_EQ(signed_text, 9);
    DG_CHECK_EQ(excess, 4);
    DG_CHECK_EQ(overkill, 8);
    DG_CHECK_EQ(retry_text, 5);
    DG_CHECK_EQ(level_up_only, 4);
    DG_CHECK_EQ(set_level_up, 3);
    DG_CHECK_EQ(challenge, 5);
    DG_CHECK_EQ(retry_options, 10);
    DG_CHECK_EQ(overkill_plans, 3);
    DG_CHECK_EQ(overkill_seq, 16);
    DG_CHECK_EQ(coin_step, 6);
    DG_CHECK_EQ(coin_tick, 3);
    DG_CHECK_EQ(board_duration, 15);
    DG_CHECK_EQ(board_rate, 11);
    DG_CHECK_EQ(snapshots_handled, 5);
    DG_CHECK_EQ(handled, 120);
    DG_CHECK_EQ(out_of_scope, 320);
    std::printf(
        "p16_agent48 result-UI slice vectors matched: %d/440 (deck=%d signed=%d excess=%d "
        "overkill=%d retry=%d levelup=%d setlevel=%d challenge=%d options=%d plans=%d seq=%d "
        "coin_step=%d coin_tick=%d duration=%d rate=%d snapshots=%d; %d out-of-slice handled by agent-36 runner)\n",
        handled, deck, signed_text, excess, overkill, retry_text, level_up_only, set_level_up,
        challenge, retry_options, overkill_plans, overkill_seq, coin_step, coin_tick,
        board_duration, board_rate, snapshots_handled, out_of_scope);
}

DG_TEST(recovered_result_edge_cases_and_visuals)
{
    // Signed text: default culture grouping (UseGrouping=1, comma every 3
    // digits for |N| >= 1000), 999/1000 boundary, INT_MIN/INT_MAX, spaces.
    DG_CHECK_EQ(rec::make_signed_number_text(-2147483647 - 1, false),
                std::string("-2,147,483,648"));
    DG_CHECK_EQ(rec::make_signed_number_text(-2147483647 - 1, true),
                std::string("- 2,147,483,648"));
    DG_CHECK_EQ(rec::make_signed_number_text(2147483647, true),
                std::string("+ 2,147,483,647"));
    DG_CHECK_EQ(rec::make_signed_number_text(0, false), std::string("+0"));
    DG_CHECK_EQ(rec::make_signed_number_text(0, true), std::string("+ 0"));
    DG_CHECK_EQ(rec::make_signed_number_text(999, false), std::string("+999"));
    DG_CHECK_EQ(rec::make_signed_number_text(999, true), std::string("+ 999"));
    DG_CHECK_EQ(rec::make_signed_number_text(1000, false), std::string("+1,000"));
    DG_CHECK_EQ(rec::make_signed_number_text(1000, true), std::string("+ 1,000"));
    DG_CHECK_EQ(rec::make_signed_number_text(-999, false), std::string("-999"));
    DG_CHECK_EQ(rec::make_signed_number_text(-1000, true), std::string("- 1,000"));
    DG_CHECK_EQ(rec::make_signed_number_text(1234, false), std::string("+1,234"));
    DG_CHECK_EQ(rec::make_signed_number_text(-1234, true), std::string("- 1,234"));
    DG_CHECK_EQ(rec::make_signed_number_text(999999, true), std::string("+ 999,999"));

    // Deck formula edge cases: pair 3,3 -> trunc(6*1.5)=9; triple -> 18; quad -> 12.
    {
        std::vector<std::optional<rec::DeckDrinkComponent>> pair = {
            rec::DeckDrinkComponent{3, false}, rec::DeckDrinkComponent{3, false}};
        const rec::DeckBonusTotals r = rec::calc_drink_deck_bonus(pair);
        DG_CHECK_EQ(r.bonus, 9);
        DG_CHECK_EQ(r.same_alcohol_count, 2);
    }
    {
        std::vector<std::optional<rec::DeckDrinkComponent>> triple = {
            rec::DeckDrinkComponent{3, false}, rec::DeckDrinkComponent{3, false},
            rec::DeckDrinkComponent{3, false}};
        DG_CHECK_EQ(rec::calc_drink_deck_bonus(triple).bonus, 18);
    }
    {
        std::vector<std::optional<rec::DeckDrinkComponent>> quad = {
            rec::DeckDrinkComponent{3, false}, rec::DeckDrinkComponent{3, false},
            rec::DeckDrinkComponent{3, false}, rec::DeckDrinkComponent{3, false}};
        DG_CHECK_EQ(rec::calc_drink_deck_bonus(quad).bonus, 12);
    }
    {
        std::vector<std::optional<rec::DeckDrinkComponent>> neg = {
            rec::DeckDrinkComponent{-5, false}};
        const rec::DeckBonusTotals r = rec::calc_drink_deck_bonus(neg);
        DG_CHECK_EQ(r.sum_alcohol, -5);
        DG_CHECK_EQ(r.bonus, 0);
    }
    // Multiplier negative fallback 1.0: pair 3,3 -> 9 base, a=-1 -> 1, b=2 -> 18.
    {
        std::vector<std::optional<rec::DeckDrinkComponent>> pair = {
            rec::DeckDrinkComponent{3, false}, rec::DeckDrinkComponent{3, false}};
        DG_CHECK_EQ(rec::calc_drink_deck_bonus(pair, -1.0f, 2.0f).bonus, 18);
        DG_CHECK_EQ(rec::calc_drink_deck_bonus(pair, 1.5f, 2.0f).bonus, 27);
    }

    // U13 board CountUpPlayRate exact double algebra and guard fallback 1.0.
    DG_CHECK_EQ(rec::board_count_up_play_rate(10, 2.0f, 4.0f), 5.0);
    DG_CHECK_EQ(rec::board_count_up_play_rate(10, 2.0f, 0.0f), 1.0);
    DG_CHECK_EQ(rec::board_count_up_play_rate(10, 2.0f, -3.0f), 1.0);
    DG_CHECK_EQ(rec::board_count_up_play_rate(0, 2.0f, 4.0f), 1.0);
    DG_CHECK_EQ(rec::board_count_up_play_rate(10, 0.0f, 4.0f), 1.0);
    DG_CHECK_EQ(rec::board_count_up_play_rate(-3, 2.0f, 4.0f), 1.0);
    DG_CHECK_EQ(rec::board_count_up_play_rate(3, 0.2f, 0.3f), 1.9999999503294648);
    // GetAlcoholUpdateEffectDuration 0x144de95d0 SSE order.
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(0), 0.5f);
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(2), 0.625f);
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(3), 0.75f);
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(4), 0.875f);
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(6), 1.0f);
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(-5), 0.5f);
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(3, 0.1f, 0.7f), 0.3999999761581421f);
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(5, 0.5f, 1.0f, 5, 5), 1.0f);
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(2, 0.5f, 1.0f, 5, 5), 0.5f);

    // WB_Coin step/tick extremes (no int32 overflow in the difference).
    DG_CHECK_EQ(rec::wb_coin_step(0, 25), 1);
    DG_CHECK_EQ(rec::wb_coin_step(0, 26), 2);
    DG_CHECK_EQ(rec::wb_coin_step(0, 50), 2);
    DG_CHECK_EQ(rec::wb_coin_step(0, 51), 3);
    DG_CHECK_EQ(rec::wb_coin_step(-2147483647 - 1, 2147483647), 171798692);
    DG_CHECK_EQ(rec::wb_coin_tick(2147483647, 2147483647), 2147483647);
    DG_CHECK_EQ(rec::wb_coin_tick(-2147483647 - 1, -2147483647 - 1), -2147483647 - 1);

    // Choice gating: game-over UseMoney=false, no deduction; coin check only
    // disables the right button when GetCoin() < UseMoneyCount.
    const rec::ChoiceGating game_over = rec::evaluate_choice_gating(0, false, 10);
    DG_CHECK(!game_over.use_money);
    DG_CHECK(!game_over.right_button_disabled);
    DG_CHECK(!game_over.deducts_coin);
    const rec::ChoiceGating poor = rec::evaluate_choice_gating(5, true, 10);
    DG_CHECK(poor.right_button_disabled);
    DG_CHECK(!poor.deducts_coin);
    const rec::ChoiceGating rich = rec::evaluate_choice_gating(10, true, 10);
    DG_CHECK(!rich.right_button_disabled);

    // Overkill state machine: hidden before show + zero fade removes; set_text
    // without attached text returns false; visual composition rect.
    {
        rec::OverkillWidgetState s;
        DG_CHECK(!s.set_text("+28"));
        DG_CHECK(!s.has_bonus_text());
        DG_CHECK(!s.snapshot().removed);
        rec::OverkillVisualState v = rec::overkill_visual_state(s);
        DG_CHECK(!v.drawn);
        DG_CHECK_EQ(v.band_x, 36.0);
        DG_CHECK_EQ(v.band_y, 290.0);
        DG_CHECK_EQ(v.band_width, 430.0);
        DG_CHECK_EQ(v.band_height, 34.0);

        s.attach_bonus_text();
        DG_CHECK(s.set_text("+28"));
        DG_CHECK_EQ(s.bonus_text(), std::string("+28"));

        s.show_start();
        s.tick(0.15f);
        DG_CHECK(!s.slide_active());
        DG_CHECK_NEAR(s.snapshot().opacity, 1.0f, 1e-6f);
        v = rec::overkill_visual_state(s);
        DG_CHECK(v.drawn);
        DG_CHECK_EQ(v.band_x, 36.0);
        s.hide();
        DG_CHECK(s.fade_active());
        DG_CHECK(!s.snapshot().removed);
        v = rec::overkill_visual_state(s);
        DG_CHECK(v.drawn);
        s.tick(0.2f);
        DG_CHECK(s.snapshot().removed);
        DG_CHECK(!s.fade_active());
        v = rec::overkill_visual_state(s);
        DG_CHECK(!v.drawn);

        rec::OverkillWidgetState zero(0.15f, -120.0f, 0.0f);
        zero.attach_bonus_text();
        zero.show_start();
        zero.tick(0.15f);
        zero.hide();
        DG_CHECK(zero.snapshot().removed);
        DG_CHECK_EQ(zero.snapshot().state_word, 0u);
    }
    // Show plan.
    {
        const rec::OverkillShowPlan absent = rec::plan_show_overkill_bonus(false, false);
        DG_CHECK(absent.create_widget && absent.call_show && absent.restart_slide &&
                 absent.set_text);
        const rec::OverkillShowPlan fading = rec::plan_show_overkill_bonus(true, true);
        DG_CHECK(!fading.create_widget && !fading.call_show && fading.restart_slide &&
                 fading.set_text);
        const rec::OverkillShowPlan idle = rec::plan_show_overkill_bonus(true, false);
        DG_CHECK(!idle.create_widget && !idle.call_show && !idle.restart_slide &&
                 idle.set_text);
    }

    // All individual END scripts resolve to the same ShowGrowthScreen command.
    for (const char* name : {"CS_EVENT_END03_00", "CS_EVENT_END05_00", "CS_EVENT_END06_00",
                             "CS_EVENT_END07_01", "CS_EVENT_END08_00",
                             "CS_EVENT_END09_00"}) {
        const rec::ResultScriptPlan p = rec::plan_result_script(name);
        DG_CHECK(p.found);
        DG_CHECK_EQ(p.steps.size(), 1u);
        DG_CHECK_EQ(std::string(p.steps[0].command),
                    std::string("ShowGrowthScreen(RetryText=SYS_05BTN_END_020)"));
        DG_CHECK_EQ(std::string(p.steps[0].text_key), std::string("SYS_05BTN_END_020"));
    }
    DG_CHECK(!rec::plan_result_script("CS_UNKNOWN").found);
}

int main()
{
    return run_gameplay_test_suite("p16_agent48_result_composition");
}

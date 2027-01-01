// Out-of-tree crosscheck of agent-48's recovered_result_composition module
// against agent-4's p16 oracle vectors (159 vectors) + extra edge probes.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/data/json.h"
#include "scoring_ui/recovered_result_composition.h"

namespace rec = dg::scoring_ui::recovered;
using dg::gameplay::data::JsonValue;

namespace {

int g_pass = 0, g_fail = 0, g_skip = 0;
std::vector<std::string> g_handled_runners;

const JsonValue* find(const JsonValue& obj, std::string_view key)
{
    return obj.is_object() ? obj.find(key) : nullptr;
}

bool get_bool(const JsonValue& obj, std::string_view key, bool fallback = false)
{
    const JsonValue* v = find(obj, key);
    return (v != nullptr && v->is_bool()) ? v->as_bool() : fallback;
}

int get_int(const JsonValue& obj, std::string_view key, int fallback = 0)
{
    const JsonValue* v = find(obj, key);
    if (v == nullptr || !v->is_number()) return fallback;
    return static_cast<int>(v->as_number());
}

double get_double(const JsonValue& obj, std::string_view key, double fallback = 0.0)
{
    const JsonValue* v = find(obj, key);
    if (v == nullptr || !v->is_number()) return fallback;
    return v->as_number();
}

float get_f32_or_nan(const JsonValue& obj, std::string_view key, double fallback)
{
    const JsonValue* v = find(obj, key);
    if (v == nullptr) return static_cast<float>(fallback);
    if (v->is_string()) {
        if (v->as_string() == "nan" || v->as_string() == "NaN") {
            return std::numeric_limits<float>::quiet_NaN();
        }
        if (v->as_string() == "inf") return std::numeric_limits<float>::infinity();
        if (v->as_string() == "-inf") return -std::numeric_limits<float>::infinity();
    }
    if (v->is_number()) return static_cast<float>(v->as_number());
    return static_cast<float>(fallback);
}

std::string get_string(const JsonValue& obj, std::string_view key,
                       const std::string& fallback = std::string())
{
    const JsonValue* v = find(obj, key);
    return (v != nullptr && v->is_string()) ? v->as_string() : fallback;
}

bool is_null_member(const JsonValue& obj, std::string_view key)
{
    const JsonValue* v = find(obj, key);
    return v == nullptr || v->is_null();
}

std::string fmt_double(double v)
{
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.17g", v);
    return buf;
}

std::string fmt_f32(float v)
{
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.9g", static_cast<double>(v));
    return buf;
}

void report_fail(const std::string& id, const std::string& detail)
{
    ++g_fail;
    std::printf("FAIL %s :: %s\n", id.c_str(), detail.c_str());
}

void report_pass() { ++g_pass; }
void report_skip(const std::string& id, const std::string& why)
{
    ++g_skip;
    std::printf("SKIP %s :: %s\n", id.c_str(), why.c_str());
}

bool near_exact(double got, double expected)
{
    if (std::isnan(expected)) return std::isnan(got);
    if (std::isnan(got)) return false;
    return got == expected;
}

// Compare snapshot against expected JSON object, strict exact equality.
std::string compare_snapshot(const rec::OverkillWidgetSnapshot& s, const JsonValue& exp)
{
    std::string out;
    auto add = [&out](const std::string& field, const std::string& got, const std::string& want) {
        if (!out.empty()) out += "; ";
        out += field + " got=" + got + " expected=" + want;
    };
    const bool exp_slide = get_bool(exp, "slide_active");
    if (s.slide_active != exp_slide) add("slide_active", s.slide_active ? "1" : "0", exp_slide ? "1" : "0");
    const bool exp_fade = get_bool(exp, "fade_active");
    if (s.fade_active != exp_fade) add("fade_active", s.fade_active ? "1" : "0", exp_fade ? "1" : "0");
    const unsigned exp_word = static_cast<unsigned>(get_int(exp, "state_word"));
    if (s.state_word != exp_word) add("state_word", std::to_string(s.state_word), std::to_string(exp_word));
    const double exp_elapsed = get_double(exp, "elapsed");
    if (!near_exact(static_cast<double>(s.elapsed), exp_elapsed))
        add("elapsed", fmt_double(static_cast<double>(s.elapsed)), fmt_double(exp_elapsed));
    const double exp_opacity = get_double(exp, "opacity");
    if (!near_exact(static_cast<double>(s.opacity), exp_opacity))
        add("opacity", fmt_double(static_cast<double>(s.opacity)), fmt_double(exp_opacity));
    const double exp_x = get_double(exp, "translation_x");
    if (!near_exact(static_cast<double>(s.translation_x), exp_x))
        add("translation_x", fmt_double(static_cast<double>(s.translation_x)), fmt_double(exp_x));
    const double exp_y = get_double(exp, "translation_y");
    if (!near_exact(static_cast<double>(s.translation_y), exp_y))
        add("translation_y", fmt_double(static_cast<double>(s.translation_y)), fmt_double(exp_y));
    const bool exp_removed = get_bool(exp, "removed");
    if (s.removed != exp_removed) add("removed", s.removed ? "1" : "0", exp_removed ? "1" : "0");
    const double exp_saved_op = get_double(exp, "saved_opacity");
    if (!near_exact(static_cast<double>(s.saved_opacity), exp_saved_op))
        add("saved_opacity", fmt_double(static_cast<double>(s.saved_opacity)), fmt_double(exp_saved_op));
    const double exp_saved_x = get_double(exp, "saved_x");
    if (!near_exact(static_cast<double>(s.saved_x), exp_saved_x))
        add("saved_x", fmt_double(static_cast<double>(s.saved_x)), fmt_double(exp_saved_x));
    const double exp_saved_y = get_double(exp, "saved_y");
    if (!near_exact(static_cast<double>(s.saved_y), exp_saved_y))
        add("saved_y", fmt_double(static_cast<double>(s.saved_y)), fmt_double(exp_saved_y));
    return out;
}

void check_overkill_sequence(const std::string& id, const JsonValue& inputs,
                             const JsonValue& expected)
{
    const JsonValue* defaults = find(inputs, "defaults");
    static const JsonValue empty = JsonValue::make_object();
    const JsonValue& d = (defaults != nullptr && defaults->is_object()) ? *defaults : empty;
    rec::OverkillWidgetState state(get_f32_or_nan(d, "slide_duration", 0.15),
                                   get_f32_or_nan(d, "slide_offset_x", -120.0),
                                   get_f32_or_nan(d, "fade_duration", 0.2));
    if (get_bool(inputs, "has_bonus_text", false)) {
        state.attach_bonus_text();
        if (const JsonValue* bt = find(inputs, "bonus_text");
            bt != nullptr && bt->is_string()) {
            state.set_text(bt->as_string());
        }
    }
    const JsonValue* ops = find(inputs, "ops");
    const JsonValue* steps = find(expected, "steps");
    if (ops == nullptr || !ops->is_array() || steps == nullptr || !steps->is_array()) {
        report_fail(id, "malformed vector ops/steps");
        return;
    }
    std::string problems;
    const auto& ops_a = ops->as_array();
    const auto& steps_a = steps->as_array();
    if (ops_a.size() != steps_a.size()) {
        problems += "ops/steps size mismatch; ";
    }
    for (std::size_t i = 0; i < ops_a.size() && i < steps_a.size(); ++i) {
        const JsonValue& op = ops_a[i];
        const JsonValue& exp = steps_a[i];
        if (!op.is_array() || op.as_array().empty()) {
            problems += "bad op[" + std::to_string(i) + "]; ";
            continue;
        }
        const std::string name = op.as_array()[0].as_string();
        const std::string exp_op = get_string(exp, "op");
        if (name != exp_op) {
            problems += "op[" + std::to_string(i) + "] name=" + name + " expected=" + exp_op + "; ";
        }
        if (name == "show_start") {
            state.show_start();
            const JsonValue* es = find(exp, "state");
            std::string d2 = es ? compare_snapshot(state.snapshot(), *es) : "missing state";
            if (!d2.empty()) problems += "step[" + std::to_string(i) + "] show_start " + d2 + "; ";
        } else if (name == "hide") {
            state.hide();
            const JsonValue* es = find(exp, "state");
            std::string d2 = es ? compare_snapshot(state.snapshot(), *es) : "missing state";
            if (!d2.empty()) problems += "step[" + std::to_string(i) + "] hide " + d2 + "; ";
        } else if (name == "tick") {
            double dt = op.as_array().size() > 1 ? op.as_array()[1].as_number() : 0.0;
            state.tick(static_cast<float>(dt));
            const JsonValue* es = find(exp, "state");
            std::string d2 = es ? compare_snapshot(state.snapshot(), *es) : "missing state";
            if (!d2.empty()) problems += "step[" + std::to_string(i) + "] tick " + d2 + "; ";
        } else if (name == "set_text") {
            const std::string text =
                op.as_array().size() > 1 ? op.as_array()[1].as_string() : std::string();
            const bool ok = state.set_text(text);
            const bool exp_ret = get_bool(exp, "return");
            if (ok != exp_ret) {
                problems += "step[" + std::to_string(i) + "] set_text return got=" +
                            (ok ? "1" : "0") + " expected=" + (exp_ret ? "1" : "0") + "; ";
            }
            const JsonValue* eb = find(exp, "bonus_text");
            const bool exp_null = (eb == nullptr || eb->is_null());
            const rec::OverkillWidgetSnapshot snap = state.snapshot();
            if (exp_null) {
                if (!snap.bonus_text.empty()) {
                    problems += "step[" + std::to_string(i) + "] bonus_text got=\"" +
                                snap.bonus_text + "\" expected=null; ";
                }
            } else if (eb->is_string()) {
                if (!snap.has_bonus_text || snap.bonus_text != eb->as_string()) {
                    problems += "step[" + std::to_string(i) + "] bonus_text got=\"" +
                                snap.bonus_text + "\" expected=\"" + eb->as_string() + "\"; ";
                }
            }
        } else {
            problems += "step[" + std::to_string(i) + "] unknown op " + name + "; ";
        }
    }
    const JsonValue* ef = find(expected, "final");
    if (ef != nullptr) {
        std::string d2 = compare_snapshot(state.snapshot(), *ef);
        if (!d2.empty()) problems += "final " + d2 + "; ";
    }
    if (problems.empty()) report_pass();
    else report_fail(id, problems);
}

void check_plan_contract(const std::string& id, const JsonValue& expected_contract)
{
    std::string problems;
    std::vector<std::string> names;
    for (const auto& entry : expected_contract.as_object()) names.push_back(entry.first);
    for (const std::string& name : names) {
        const JsonValue& exp = *find(expected_contract, name);
        const rec::ResultScriptPlan plan = rec::plan_result_script(name);
        if (!plan.found) {
            problems += name + ": found=false expected found=true; ";
            continue;
        }
        if (plan.script != name) {
            problems += name + ": script='" + plan.script + "'; ";
        }
        const JsonValue* eo = find(exp, "exec_order");
        if (eo != nullptr && eo->is_array()) {
            std::vector<int> want;
            for (const JsonValue& v : eo->as_array()) want.push_back(static_cast<int>(v.as_number()));
            if (plan.exec_order != want) {
                std::string got_s, want_s;
                for (int v : plan.exec_order) got_s += std::to_string(v) + ",";
                for (int v : want) want_s += std::to_string(v) + ",";
                problems += name + ": exec_order got=[" + got_s + "] expected=[" + want_s + "]; ";
            }
        }
        const JsonValue* cmds = find(exp, "commands");
        if (cmds != nullptr && cmds->is_array()) {
            std::vector<std::string> want;
            for (const JsonValue& v : cmds->as_array()) want.push_back(v.as_string());
            std::vector<std::string> got;
            for (const auto& step : plan.steps) got.push_back(step.command);
            if (got != want) {
                std::string got_s, want_s;
                for (const auto& s : got) got_s += "\"" + s + "\",";
                for (const auto& s : want) want_s += "\"" + s + "\",";
                problems += name + ": commands got=[" + got_s + "] expected=[" + want_s + "]; ";
            }
        }
        const JsonValue* en = find(exp, "note");
        if (en != nullptr && en->is_string() && plan.note != en->as_string()) {
            problems += name + ": note got=\"" + plan.note + "\" expected=\"" + en->as_string() + "\"; ";
        }
    }
    if (problems.empty()) report_pass();
    else report_fail(id, problems);
}

void check_overkill_contract(const std::string& id, const JsonValue& expected)
{
    std::string problems;
    auto num = [&problems](const char* name, double got, double want) {
        if (got != want) {
            problems += std::string(name) + " got=" + fmt_double(got) + " expected=" + fmt_double(want) + "; ";
        }
    };
    auto str = [&problems](const char* name, const std::string& got, const std::string& want) {
        if (got != want) {
            problems += std::string(name) + " got=\"" + got + "\" expected=\"" + want + "\"; ";
        }
    };
    const rec::OverkillLayout& l = rec::overkill_layout();
    const JsonValue* d = find(expected, "defaults");
    const JsonValue* c = find(expected, "cdo_overrides");
    if (d != nullptr && c != nullptr) {
        const JsonValue* bp = find(*d, "BandPosition");
        const JsonValue* bs = find(*d, "BandSize");
        const JsonValue* cbp = find(*c, "BandPosition");
        const JsonValue* cbs = find(*c, "BandSize");
        if (bp && bp->is_array() && bp->as_array().size() == 2) {
            num("ctor.BandPosition.x", l.ctor_band_position.x, bp->as_array()[0].as_number());
            num("ctor.BandPosition.y", l.ctor_band_position.y, bp->as_array()[1].as_number());
        }
        if (bs && bs->is_array() && bs->as_array().size() == 2) {
            num("ctor.BandSize.x", l.ctor_band_size.x, bs->as_array()[0].as_number());
            num("ctor.BandSize.y", l.ctor_band_size.y, bs->as_array()[1].as_number());
        }
        if (cbp && cbp->is_array() && cbp->as_array().size() == 2) {
            num("cdo.BandPosition.x", l.cdo_band_position.x, cbp->as_array()[0].as_number());
            num("cdo.BandPosition.y", l.cdo_band_position.y, cbp->as_array()[1].as_number());
        }
        if (cbs && cbs->is_array() && cbs->as_array().size() == 2) {
            num("cdo.BandSize.x", l.cdo_band_size.x, cbs->as_array()[0].as_number());
            num("cdo.BandSize.y", l.cdo_band_size.y, cbs->as_array()[1].as_number());
        }
        num("SlideInDuration", l.slide_in_duration, get_double(*d, "SlideInDuration"));
        num("SlideInOffsetX", l.slide_in_offset_x, get_double(*d, "SlideInOffsetX"));
        num("FadeOutDuration", l.fade_out_duration, get_double(*d, "FadeOutDuration"));
        num("TextFont.Size", l.cdo_font_size, get_double(*c, "TextFont.Size"));
        str("TextFont.FontObject", l.font_name, get_string(*c, "TextFont.FontObject"));
        str("text_key", l.text_key, get_string(*c, "text_key"));
        str("BandBrush.ResourceObject", l.brush_texture, get_string(*c, "BandBrush.ResourceObject"));
        const JsonValue* img = find(*c, "BandBrush.ImageSize");
        if (img && img->is_array() && img->as_array().size() == 2) {
            num("BandBrush.ImageSize.w", l.brush_width, img->as_array()[0].as_number());
            num("BandBrush.ImageSize.h", l.brush_height, img->as_array()[1].as_number());
        }
        if (l.widget_visibility_slate != 3) {
            problems += "widget_visibility_slate got=" + std::to_string(l.widget_visibility_slate) + " expected=3; ";
        }
    } else {
        problems += "missing defaults/cdo_overrides in contract; ";
    }
    const JsonValue* nc = find(expected, "native_children");
    if (nc != nullptr && nc->is_array()) {
        const auto& kids = rec::overkill_children();
        if (kids.size() != nc->as_array().size()) {
            problems += "children count got=" + std::to_string(kids.size()) + " expected=" +
                        std::to_string(nc->as_array().size()) + "; ";
        } else {
            for (std::size_t i = 0; i < kids.size(); ++i) {
                if (std::string(kids[i].name) != nc->as_array()[i].as_string()) {
                    problems += "child[" + std::to_string(i) + "] got=" + kids[i].name +
                                " expected=" + nc->as_array()[i].as_string() + "; ";
                }
            }
        }
    }
    // constructor initial snapshot
    rec::OverkillWidgetState st;
    const rec::OverkillWidgetSnapshot snap = st.snapshot();
    if (snap.state_word != 0 || snap.slide_active || snap.fade_active || snap.removed) {
        problems += "ctor initial state not zero; ";
    }
    if (problems.empty()) report_pass();
    else report_fail(id, problems);
}

bool is_supported_runner(const std::string& r)
{
    static const char* kSupported[] = {
        "overkill_widget_sequence", "plan_show_overkill_bonus", "get_excess_alcohol",
        "is_fam_overkill", "calc_drink_deck_bonus", "make_signed_number_text",
        "wb_coin_step", "wb_coin_tick_sequence", "board_count_up_play_rate",
        "alcohol_update_effect_duration",
        "resolve_retry_button_text", "is_level_up_only", "set_level_up_only",
        "challenge_check", "get_retry_open_level_options", "overkill_constructor_contract",
        "result_flow_contract", "game_over_choice_contract", "deck_bonus_display_contract",
        "board_play_rate_contract", "wb_coin_runtime_metadata",
    };
    for (const char* s : kSupported) if (r == s) return true;
    return false;
}

void evaluate_vector(const std::string& id, const std::string& runner, const JsonValue& inp,
                     const JsonValue& exp)
{
    if (runner == "overkill_widget_sequence") {
        check_overkill_sequence(id, inp, exp);
    } else if (runner == "plan_show_overkill_bonus") {
        const rec::OverkillShowPlan plan =
            rec::plan_show_overkill_bonus(get_bool(inp, "widget_exists"), get_bool(inp, "fade_active"));
        std::string problems;
        auto chk = [&](const char* k, bool got) {
            const bool want = get_bool(exp, k);
            if (got != want) problems += std::string(k) + " got=" + (got ? "1" : "0") +
                                        " expected=" + (want ? "1" : "0") + "; ";
        };
        chk("create_widget", plan.create_widget);
        chk("call_show", plan.call_show);
        chk("restart_slide", plan.restart_slide);
        chk("set_text", plan.set_text);
        if (problems.empty()) report_pass(); else report_fail(id, problems);
    } else if (runner == "get_excess_alcohol") {
        const JsonValue* fam = find(inp, "fam");
        const bool present = fam != nullptr && fam->is_object();
        const int got = rec::get_excess_alcohol(present, present ? get_int(*fam, "alcohol") : 0,
                                                present ? get_int(*fam, "alcohol_max") : 0);
        const int want = static_cast<int>(exp.as_number());
        if (got == want) report_pass();
        else report_fail(id, "got=" + std::to_string(got) + " expected=" + std::to_string(want));
    } else if (runner == "is_fam_overkill") {
        rec::OverkillPredicateInput in;
        const JsonValue* fam = find(inp, "fam");
        const JsonValue* ps = find(inp, "player_status");
        const JsonValue* rule = find(inp, "rule");
        in.fam_component_present = fam != nullptr && fam->is_object();
        if (in.fam_component_present) {
            in.fam_alcohol = get_int(*fam, "alcohol");
            in.fam_alcohol_max = get_int(*fam, "alcohol_max");
        }
        in.player_status_present = ps != nullptr && ps->is_object();
        if (in.player_status_present) {
            in.player_status_byte_0x120 = static_cast<std::uint32_t>(get_int(*ps, "byte_0x120"));
        }
        in.rule_present = rule != nullptr && rule->is_object();
        if (in.rule_present) {
            if (const JsonValue* v = find(*rule, "0xec"); v != nullptr && v->is_number())
                in.overkill_margin = static_cast<int>(v->as_number());
            else if (const JsonValue* v2 = find(*rule, "overkill_margin");
                     v2 != nullptr && v2->is_number())
                in.overkill_margin = static_cast<int>(v2->as_number());
            else
                in.overkill_margin = 10;
        }
        const bool got = rec::is_fam_overkill(in);
        const bool want = exp.as_bool();
        if (got == want) report_pass();
        else report_fail(id, std::string("got=") + (got ? "true" : "false") + " expected=" + (want ? "true" : "false"));
    } else if (runner == "calc_drink_deck_bonus") {
        std::vector<std::optional<rec::DeckDrinkComponent>> comps;
        const JsonValue* cv = find(inp, "components");
        if (cv != nullptr && cv->is_array()) {
            for (const JsonValue& item : cv->as_array()) {
                if (item.is_null()) {
                    comps.push_back(std::nullopt);
                } else if (item.is_object()) {
                    rec::DeckDrinkComponent c;
                    c.alcohol = get_int(item, "alcohol");
                    c.is_special = get_int(item, "is_special", 0) != 0;
                    comps.push_back(c);
                }
            }
        }
        const float a = static_cast<float>(get_double(inp, "mult_a", 1.0));
        const float b = static_cast<float>(get_double(inp, "mult_b", 1.0));
        const rec::DeckBonusTotals got = rec::calc_drink_deck_bonus(comps, a, b);
        const rec::DeckBonusTotals agg = rec::calc_drink_deck_bonus_aggregate(
            got.sum_alcohol, got.special_count, got.same_alcohol_count, a, b);
        std::string problems;
        auto chk = [&](const char* k, int g, int w) {
            if (g != w) problems += std::string(k) + " got=" + std::to_string(g) +
                                    " expected=" + std::to_string(w) + "; ";
        };
        chk("sum_alcohol", got.sum_alcohol, get_int(exp, "sum_alcohol"));
        chk("special_count", got.special_count, get_int(exp, "special_count"));
        chk("same_alcohol_count", got.same_alcohol_count, get_int(exp, "same_alcohol_count"));
        chk("bonus", got.bonus, get_int(exp, "bonus"));
        if (agg.bonus != got.bonus || agg.sum_alcohol != got.sum_alcohol ||
            agg.special_count != got.special_count || agg.same_alcohol_count != got.same_alcohol_count) {
            problems += "aggregate differs from component path; ";
        }
        if (problems.empty()) report_pass(); else report_fail(id, problems);
    } else if (runner == "make_signed_number_text") {
        const std::string got = rec::make_signed_number_text(
            static_cast<int32_t>(get_int(inp, "value")), get_bool(inp, "leading_space"));
        const std::string want = exp.as_string();
        if (got == want) report_pass();
        else report_fail(id, "got=\"" + got + "\" expected=\"" + want + "\"");
    } else if (runner == "wb_coin_step") {
        const int got = rec::wb_coin_step(get_int(inp, "current"), get_int(inp, "goal"));
        const int want = static_cast<int>(exp.as_number());
        if (got == want) report_pass();
        else report_fail(id, "got=" + std::to_string(got) + " expected=" + std::to_string(want));
    } else if (runner == "wb_coin_tick_sequence") {
        int current = get_int(inp, "current");
        const int goal = get_int(inp, "goal");
        const int steps = get_int(inp, "steps");
        std::vector<int> trace;
        for (int i = 0; i < steps; ++i) {
            current = rec::wb_coin_tick(current, goal);
            trace.push_back(current);
            if (current == goal) break;
        }
        std::string problems;
        const JsonValue* et = find(exp, "trace");
        std::vector<int> want_trace;
        if (et && et->is_array()) for (const JsonValue& v : et->as_array()) want_trace.push_back(static_cast<int>(v.as_number()));
        if (trace != want_trace) {
            std::string gs, ws;
            for (int v : trace) gs += std::to_string(v) + ",";
            for (int v : want_trace) ws += std::to_string(v) + ",";
            problems += "trace got=[" + gs + "] expected=[" + ws + "]; ";
        }
        if (current != get_int(exp, "final"))
            problems += "final got=" + std::to_string(current) + " expected=" + std::to_string(get_int(exp, "final")) + "; ";
        if ((current == goal) != get_bool(exp, "reached"))
            problems += "reached mismatch; ";
        if (rec::wb_coin_step(get_int(inp, "current"), goal) != get_int(exp, "step_from_start"))
            problems += "step_from_start mismatch; ";
        if (problems.empty()) report_pass(); else report_fail(id, problems);
    } else if (runner == "board_count_up_play_rate") {
        const double got = rec::board_count_up_play_rate(
            get_int(inp, "count_up_length"),
            get_f32_or_nan(inp, "end_time", 0.0),
            get_f32_or_nan(inp, "duration", 0.0));
        const double want = exp.as_number();
        if (got == want) report_pass();
        else report_fail(id, "got=" + fmt_double(got) + " expected=" + fmt_double(want));
    } else if (runner == "alcohol_update_effect_duration") {
        const float got = rec::alcohol_update_effect_duration(
            get_int(inp, "count_up_length"),
            get_f32_or_nan(inp, "interval_min", 0.5),
            get_f32_or_nan(inp, "interval_max", 1.0),
            get_int(inp, "min_count", 1), get_int(inp, "max_count", 5));
        const double want = exp.as_number();
        if (static_cast<double>(got) == want) report_pass();
        else report_fail(id, "got=" + fmt_double(static_cast<double>(got)) +
                                 " expected=" + fmt_double(want));
    } else if (runner == "resolve_retry_button_text") {
        const JsonValue* ov = find(inp, "override_text");
        const std::string override_text = (ov != nullptr && ov->is_string()) ? ov->as_string() : std::string();
        const std::string got = rec::resolve_retry_button_text(
            get_bool(inp, "hide_retry_button"), override_text, get_string(inp, "default_text"));
        const std::string want = exp.as_string();
        if (got == want) report_pass();
        else report_fail(id, "got=\"" + got + "\" expected=\"" + want + "\"");
    } else if (runner == "is_level_up_only") {
        const bool got = rec::is_level_up_only(static_cast<uint32_t>(get_int(inp, "flag_byte_0x328")));
        if (got == exp.as_bool()) report_pass();
        else report_fail(id, "got=" + std::string(got ? "true" : "false") + " expected=" + (exp.as_bool() ? "true" : "false"));
    } else if (runner == "set_level_up_only") {
        const uint32_t got = rec::set_level_up_only(
            static_cast<uint32_t>(get_int(inp, "flag_byte_0x328")), get_bool(inp, "value"));
        const uint32_t want = static_cast<uint32_t>(exp.as_number());
        if (got == want) report_pass();
        else report_fail(id, "got=" + std::to_string(got) + " expected=" + std::to_string(want));
    } else if (runner == "challenge_check") {
        const bool got = rec::challenge_check(get_bool(inp, "subsystem_present"),
                                              get_int(inp, "challenge_flag_3f0"),
                                              get_bool(inp, "demo_build", false));
        if (got == exp.as_bool()) report_pass();
        else report_fail(id, "got=" + std::string(got ? "true" : "false") + " expected=" + (exp.as_bool() ? "true" : "false"));
    } else if (runner == "get_retry_open_level_options") {
        const std::string got = rec::get_retry_open_level_options(
            get_bool(inp, "has_gi", true), get_bool(inp, "has_subsystem", true),
            get_int(inp, "challenge_flag_3f0", 0), get_int(inp, "continue_flag_1b7", 0),
            get_int(inp, "flag_1d4", 0), get_int(inp, "flag_1b5", 0),
            get_bool(inp, "demo_build", false));
        const std::string want = exp.as_string();
        if (got == want) report_pass();
        else report_fail(id, "got=\"" + got + "\" expected=\"" + want + "\"");
    } else if (runner == "overkill_constructor_contract") {
        check_overkill_contract(id, exp);
    } else if (runner == "result_flow_contract") {
        check_plan_contract(id, exp);
    } else if (runner == "game_over_choice_contract") {
        std::string problems;
        if (rec::kGameOverChoiceUseMoney != false) problems += "kGameOverChoiceUseMoney != false; ";
        if (rec::kChoiceDefaultUseMoneyCount != 10) problems += "kChoiceDefaultUseMoneyCount != 10; ";
        const rec::ChoiceGating g0 = rec::evaluate_choice_gating(0, false, 10);
        if (g0.right_button_disabled || g0.deducts_coin) problems += "use_money=false disabled/deducts; ";
        const rec::ChoiceGating g1 = rec::evaluate_choice_gating(9, true, 10);
        if (!g1.right_button_disabled || g1.deducts_coin) problems += "coin=9/use_money=true not disabled-only; ";
        const rec::ChoiceGating g2 = rec::evaluate_choice_gating(10, true, 10);
        if (g2.right_button_disabled || g2.deducts_coin) problems += "coin=10/use_money=true disabled/deducts; ";
        if (get_bool(exp, "use_money") != false) problems += "oracle contract mismatch use_money; ";
        if (problems.empty()) report_pass(); else report_fail(id, problems);
    } else if (runner == "deck_bonus_display_contract") {
        // API-level check of MakeSignedNumberText(28) placeholder CDO and type mapping
        // presence is in scoring_ui.cpp, not this module; check the recovered text fn.
        std::string problems;
        if (rec::make_signed_number_text(28, false) != "+28") problems += "MakeSignedNumberText(28) != +28; ";
        const JsonValue* tb = find(exp, "type_bonus");
        if (tb == nullptr) problems += "type_bonus missing in oracle contract; ";
        if (problems.empty()) report_pass(); else report_fail(id, problems);
    } else if (runner == "board_play_rate_contract") {
        // Module implements the exact double formula and guard; contract metadata
        // must match the recovered U13 getter/formula.
        std::string problems;
        if (rec::board_count_up_play_rate(10, 0.5f, 2.5f) != 2.0) problems += "board rate positive != 2.0; ";
        if (rec::board_count_up_play_rate(10, 0.5f, 0.0f) != 1.0) problems += "duration=0 fallback != 1.0; ";
        if (rec::board_count_up_play_rate(-3, 0.5f, 1.0f) != 1.0) problems += "length<0 fallback != 1.0; ";
        if (rec::alcohol_update_effect_duration(3) != 0.75f) problems += "duration getter(3) != 0.75; ";
        const JsonValue* formula = find(exp, "formula");
        if (formula == nullptr || !formula->is_string() ||
            formula->as_string().find("1.0 / ((double(Duration) / double(CountUpLength)) / double(EndTime))") ==
                std::string::npos) {
            problems += "contract formula mismatch; ";
        }
        if (problems.empty()) report_pass(); else report_fail(id, problems);
    } else if (runner == "wb_coin_runtime_metadata") {
        std::string problems;
        const rec::CoinAnimationConstants& c = rec::coin_animation_constants();
        if (c.timer_interval_seconds != 0.02) problems += "timer_interval_seconds != 0.02; ";
        if (c.end_animation_start != 0 || c.end_animation_end != 1 || c.end_animation_num_loops != 1)
            problems += "end_animation tuple != (0,1,1); ";
        if (c.end_animation_playback_speed != 2.0 || !c.end_animation_pingpong)
            problems += "end_animation playback/pingpong mismatch; ";
        if (c.end_uses_out_animation != false) problems += "end_uses_out_animation != false; ";
        if (problems.empty()) report_pass(); else report_fail(id, problems);
    } else {
        report_skip(id, "runner not exposed by agent-48 module: " + runner);
    }
}

void run_extra_probes()
{
    std::printf("--- EXTRA PROBES (not in committed 159 vectors; oracle SSE/double model) ---\n");
    // 1. NaN dt during slide-in: oracle: minss(NaN,1.0)=1.0 -> alpha=1, opacity=1, x=0, slide clears.
    {
        rec::OverkillWidgetState st;
        st.show_start();
        st.tick(std::numeric_limits<float>::quiet_NaN());
        const rec::OverkillWidgetSnapshot s = st.snapshot();
        std::printf("PROBE nan_dt_slide: slide_active=%d state_word=%u opacity=%s x=%s elapsed=%s\n",
                    s.slide_active ? 1 : 0, s.state_word, fmt_double(s.opacity).c_str(),
                    fmt_double(static_cast<double>(s.translation_x)).c_str(),
                    fmt_double(s.elapsed).c_str());
    }
    // 2. NaN dt during fade-out: oracle: minss(NaN,1.0)=1.0 -> alpha=1, opacity=0, x=-120, removed=true.
    {
        rec::OverkillWidgetState st;
        st.show_start();
        st.tick(0.2f);
        st.hide();
        st.tick(std::numeric_limits<float>::quiet_NaN());
        const rec::OverkillWidgetSnapshot s = st.snapshot();
        std::printf("PROBE nan_dt_fade: fade_active=%d state_word=%u removed=%d opacity=%s x=%s elapsed=%s\n",
                    s.fade_active ? 1 : 0, s.state_word, s.removed ? 1 : 0,
                    fmt_double(s.opacity).c_str(),
                    fmt_double(static_cast<double>(s.translation_x)).c_str(),
                    fmt_double(s.elapsed).c_str());
    }
    // 3. Fade x/y double precision vs float32 snapshot: saved_x=-80 from slide 0.05, progress 0.35.
    {
        rec::OverkillWidgetState st;
        st.show_start();
        st.tick(0.05f);
        st.hide();
        st.tick(0.07f);
        const rec::OverkillWidgetSnapshot s = st.snapshot();
        std::printf("PROBE fade_xy_double: opacity=%s x=%s y=%s (oracle x=-93.99999976158142 opacity=0.21666665375232697)\n",
                    fmt_double(s.opacity).c_str(),
                    fmt_double(static_cast<double>(s.translation_x)).c_str(),
                    fmt_double(static_cast<double>(s.translation_y)).c_str());
    }
    // 4. Board play rate non-dyadic exact double (oracle formula).
    {
        const double got3 = rec::board_count_up_play_rate(3, 0.2f, 0.3f);
        const double got10 = rec::board_count_up_play_rate(10, 0.1f, 0.3f);
        std::printf("PROBE board_rate(3,0.2,0.3): got=%s oracle_double=1.9999999503294648\n",
                    fmt_double(got3).c_str());
        std::printf("PROBE board_rate(10,0.1,0.3): got=%s\n", fmt_double(got10).c_str());
    }
    // 5. Overkill slide x 0.1 non-dyadic exact f32 bit compare.
    {
        rec::OverkillWidgetState st;
        st.show_start();
        st.tick(0.1f);
        const rec::OverkillWidgetSnapshot s = st.snapshot();
        std::printf("PROBE slide_x_0.1: x=%s (oracle=-40.00000762939453)\n",
                    fmt_double(static_cast<double>(s.translation_x)).c_str());
    }
    // 6. Overkill fade opacity non-dyadic from saved_opacity=1/3, progress=0.35.
    {
        rec::OverkillWidgetState st;
        st.show_start();
        st.tick(0.05f);
        st.hide();
        st.tick(0.07f);
        const rec::OverkillWidgetSnapshot s = st.snapshot();
        std::printf("PROBE fade_opacity_non_dyadic: saved=%s opacity=%s (oracle opacity=0.21666665375232697)\n",
                    fmt_double(s.saved_opacity).c_str(), fmt_double(s.opacity).c_str());
    }
    // 7. Overkill visual state: band position follows translation (fade double vs f32 snapshot).
    {
        rec::OverkillWidgetState st;
        st.show_start();
        st.tick(0.05f);
        st.hide();
        st.tick(0.07f);
        const rec::OverkillVisualState v = rec::overkill_visual_state(st);
        std::printf("PROBE visual_state_fade: drawn=%d band_x=%s band_y=%s opacity=%s\n",
                    v.drawn ? 1 : 0, fmt_double(v.band_x).c_str(), fmt_double(v.band_y).c_str(),
                    fmt_double(v.opacity).c_str());
    }
}

}  // namespace

int main(int argc, char** argv)
{
    if (argc < 2) {
        std::printf("usage: %s <p16_agent4_result_ui_vectors.json>\n", argv[0]);
        return 2;
    }
    std::string text, err;
    if (!dg::gameplay::data::read_text_file(argv[1], text, &err)) {
        std::printf("read failed: %s\n", err.c_str());
        return 2;
    }
    JsonValue root;
    dg::gameplay::data::JsonParseError perr;
    if (!dg::gameplay::data::parse_json(text, root, &perr)) {
        std::printf("parse failed at %zu: %s\n", perr.offset, perr.message.c_str());
        return 2;
    }
    const JsonValue* vectors = find(root, "vectors");
    if (vectors == nullptr || !vectors->is_array()) {
        std::printf("no vectors array\n");
        return 2;
    }
    int total = 0;
    for (const JsonValue& v : vectors->as_array()) {
        ++total;
        const std::string id = get_string(v, "id");
        const std::string runner = get_string(v, "runner");
        const JsonValue* inp = find(v, "inputs");
        const JsonValue* exp = find(v, "expected");
        if (inp == nullptr || exp == nullptr) {
            report_fail(id, "missing inputs/expected");
            continue;
        }
        evaluate_vector(id, runner, *inp, *exp);
    }
    std::printf("SUMMARY total=%d pass=%d fail=%d skip=%d\n", total, g_pass, g_fail, g_skip);
    run_extra_probes();
    return 0;
}

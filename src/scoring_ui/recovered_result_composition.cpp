// Recovered result-screen composition (task p16, helper agent-48).
//
// Native-exactness fixes by agent-7 cross-checked against the independent
// agent-4 oracle/vectors (analysis/gameplay/p16_agent4_result_ui_vectors.json)
// in tests/scoring_ui/test_p16_agent7_result_ui_crosscheck.cpp. Tick mirrors
// the native SSE instruction order/precision; trigger-adapter tests continue
// to run the p07 vectors in analysis/gameplay/scoring_vectors.json.

#include "scoring_ui/recovered_result_composition.h"

#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <string>
#include <utility>

namespace dg::scoring_ui::recovered {

namespace {

using std::int32_t;
using std::uint32_t;
using std::uint64_t;

constexpr int32_t kIntMax = std::numeric_limits<int32_t>::max();
constexpr int32_t kIntMin = std::numeric_limits<int32_t>::min();

// Two's-complement 32-bit wrap without signed overflow UB.
int32_t wrap32(uint64_t value)
{
    const uint32_t u = static_cast<uint32_t>(value & 0xFFFFFFFFULL);
    if (u <= 0x7FFFFFFFU) {
        return static_cast<int32_t>(u);
    }
    return static_cast<int32_t>(static_cast<int64_t>(u) - 0x100000000LL);
}

int32_t floor_clamp_i32_value(double x)
{
    if (std::isnan(x) || x <= 0.0) {
        return 0;
    }
    if (x >= static_cast<double>(kIntMax)) {
        return kIntMax;
    }
    return static_cast<int32_t>(std::floor(x));
}

// cvttsd2si semantics: truncate toward zero; out of range / NaN -> INT_MIN.
int32_t trunc_i32_from_double(double x)
{
    if (std::isnan(x) || x >= 2147483648.0 || x <= -2147483649.0) {
        return kIntMin;
    }
    return static_cast<int32_t>(std::trunc(x));
}

// SSE float32 helper for _f32_finite_nonneg_or_one.
float f32_finite_nonneg_or_one(float x)
{
    if (!std::isfinite(x) || x < 0.0f) {
        return 1.0f;
    }
    return x;
}

int32_t apply_deck_multipliers(int32_t bonus, float mult_a, float mult_b)
{
    if (bonus <= 0) {
        return bonus;
    }
    const float a = f32_finite_nonneg_or_one(mult_a);
    const float b = f32_finite_nonneg_or_one(mult_b);
    const double z = (static_cast<double>(bonus) * static_cast<double>(a)) *
                     static_cast<double>(b);
    return floor_clamp_i32_value(z);
}

int32_t scale_deck_base(int32_t base, int32_t same_alcohol_count)
{
    if (same_alcohol_count == 2) {
        return trunc_i32_from_double(static_cast<double>(base) * 1.5);
    }
    if (same_alcohol_count == 3) {
        return wrap32(static_cast<uint64_t>(static_cast<int64_t>(base) +
                                            static_cast<int64_t>(base)));
    }
    return base;
}

// Explicit float32 ops so no FMA contraction or excess precision can change the
// recovered SSE timeline. The volatile store forces the binary32 rounding point
// on every compiler.
float f32_add(float a, float b)
{
    volatile float r = static_cast<float>(a + b);
    return r;
}

float f32_sub(float a, float b)
{
    volatile float r = static_cast<float>(a - b);
    return r;
}

float f32_mul(float a, float b)
{
    volatile float r = static_cast<float>(a * b);
    return r;
}

float f32_div(float a, float b)
{
    volatile float r = static_cast<float>(a / b);
    return r;
}

// Explicit double precision helpers (SSE2 subsd/mulsd/addsd rounding points)
// so an FMA-capable target (e.g. PS4 Jaguar) cannot contract the fade
// interpolation into a fused multiply-add. Native Tick 0x144e761a7..1ee emits
// separate subsd/mulsd/addsd instructions.
double f64_add(double a, double b)
{
    volatile double r = a + b;
    return r;
}

double f64_sub(double a, double b)
{
    volatile double r = a - b;
    return r;
}

double f64_mul(double a, double b)
{
    volatile double r = a * b;
    return r;
}

double f64_div(double a, double b)
{
    volatile double r = a / b;
    return r;
}

// x86 MINSS/MAXSS operand semantics: if either operand is NaN the result is
// the second operand (src). This is why a NaN dt becomes alpha=1.0 after
// `minss alpha, 1.0; maxss alpha, 0.0` in native Overkill_Tick.
float minss(float a, float b)
{
    return (a < b) ? a : b;
}

float maxss(float a, float b)
{
    return (a > b) ? a : b;
}

}  // namespace

// ---- H8 / U09 -------------------------------------------------------------

DeckBonusTotals calc_drink_deck_bonus(
    const std::vector<std::optional<DeckDrinkComponent>>& components, float mult_a,
    float mult_b)
{
    int32_t total = 0;
    int32_t special = 0;
    std::map<int32_t, int32_t> counts;
    for (const std::optional<DeckDrinkComponent>& comp : components) {
        if (!comp.has_value()) {
            continue;
        }
        const int32_t alcohol = comp->alcohol;
        total = wrap32(static_cast<uint64_t>(static_cast<int64_t>(total) + alcohol));
        if (comp->is_special) {
            ++special;
        }
        ++counts[alcohol];
    }
    int32_t same = 0;
    for (const auto& entry : counts) {
        if (entry.second > same) {
            same = entry.second;
        }
    }

    DeckBonusTotals out;
    out.sum_alcohol = total;
    out.special_count = special;
    out.same_alcohol_count = same;
    const int32_t base =
        wrap32(static_cast<uint64_t>(static_cast<int64_t>(total) + 5LL * special));
    const int32_t scaled = scale_deck_base(base, same);
    const int32_t bonus = scaled > 0 ? scaled : 0;
    out.bonus = apply_deck_multipliers(bonus, mult_a, mult_b);
    return out;
}

DeckBonusTotals calc_drink_deck_bonus_aggregate(int32_t sum_alcohol,
                                                int32_t special_drink_count,
                                                int32_t same_alcohol_count, float mult_a,
                                                float mult_b)
{
    DeckBonusTotals out;
    out.sum_alcohol = sum_alcohol;
    out.special_count = special_drink_count;
    out.same_alcohol_count = same_alcohol_count;
    const int32_t base = wrap32(static_cast<uint64_t>(static_cast<int64_t>(sum_alcohol) +
                                                      5LL * special_drink_count));
    const int32_t scaled = scale_deck_base(base, same_alcohol_count);
    const int32_t bonus = scaled > 0 ? scaled : 0;
    out.bonus = apply_deck_multipliers(bonus, mult_a, mult_b);
    return out;
}

// ---- U18 ------------------------------------------------------------------

std::string make_signed_number_text(int32_t value, bool leading_space)
{
    std::string digits;
    if (value == kIntMin) {
        digits = "2147483648";
    } else {
        const int32_t magnitude = value < 0 ? -value : value;
        digits = std::to_string(magnitude);
    }
    // FText::AsNumber(abs(value), Options=nullptr, TargetCulture=empty) at
    // 0x1411f23c0 selects the default-culture formatter's options at +0x8c,
    // initialized by 0x1411b7960 -> 0x1411e52f0 (FNumberFormattingOptions::
    // Default, UseGrouping=1). The number builder 0x1411cc9f0/0x1411ccb50
    // therefore inserts the en/invariant group separator ',' every 3 digits
    // (probe: tools/rev/p16_agent45_signed_number_exe_probe.py).
    std::string grouped;
    grouped.reserve(digits.size() + digits.size() / 3);
    const std::size_t n = digits.size();
    for (std::size_t i = 0; i < n; ++i) {
        if (i != 0 && (n - i) % 3 == 0) {
            grouped.push_back(',');
        }
        grouped.push_back(digits[i]);
    }
    std::string out;
    out.reserve(14);
    out.push_back(value >= 0 ? '+' : '-');
    if (leading_space) {
        out.push_back(' ');
    }
    out += grouped;
    return out;
}

// ---- H9 / U10 predicate ---------------------------------------------------

int32_t get_excess_alcohol(bool fam_component_present, int32_t alcohol,
                           int32_t alcohol_max)
{
    if (!fam_component_present) {
        return 0;
    }
    const int32_t d = wrap32(static_cast<uint64_t>(static_cast<int64_t>(alcohol) -
                                                  static_cast<int64_t>(alcohol_max)));
    return d > 0 ? d : 0;
}

bool is_fam_overkill(const OverkillPredicateInput& input)
{
    if (!input.fam_component_present || !input.player_status_present) {
        return false;
    }
    const int32_t excess = get_excess_alcohol(true, input.fam_alcohol, input.fam_alcohol_max);
    const int32_t margin =
        input.rule_present ? (input.overkill_margin > 1 ? input.overkill_margin : 1) : 10;
    const bool status_clear = (input.player_status_byte_0x120 & 0xFFu) == 0u;
    return excess >= margin && status_clear;
}

// ---- H9 / U10 WB_OverkillBonus state machine ------------------------------

OverkillWidgetState::OverkillWidgetState(float slide_duration, float slide_offset_x,
                                         float fade_duration)
    : slide_duration_(slide_duration),
      slide_offset_x_(slide_offset_x),
      fade_duration_(fade_duration)
{
}

void OverkillWidgetState::attach_bonus_text()
{
    has_bonus_text_ = true;
}

void OverkillWidgetState::show_start()
{
    state_word_ = 0x0001u;
    elapsed_ = 0.0f;
    opacity_ = 0.0f;
    x_ = static_cast<double>(slide_offset_x_);
    y_ = 0.0;
    removed_ = false;
}

void OverkillWidgetState::hide()
{
    state_word_ = 0x0100u;
    elapsed_ = 0.0f;
    saved_opacity_ = opacity_;
    saved_x_ = x_;
    saved_y_ = y_;
    if (fade_duration_ <= 0.0f) {
        state_word_ = 0;
        removed_ = true;
    }
}

void OverkillWidgetState::tick(float dt)
{
    const float step = dt;
    if (slide_active()) {
        // 0x144e76229: addss elapsed; comiss duration,0; jbe -> alpha=1.0;
        // else divss/minss(1.0)/maxss(0.0).
        elapsed_ = f32_add(elapsed_, step);
        float alpha = 1.0f;
        if (slide_duration_ > 0.0f) {
            alpha = maxss(minss(f32_div(elapsed_, slide_duration_), 1.0f), 0.0f);
        }
        opacity_ = alpha;
        // 0x144e7627a: movaps xmm0, offset; mulss xmm0, alpha;
        // subss offset, xmm0; cvtps2pd -> double translation.
        x_ = static_cast<double>(
            f32_sub(slide_offset_x_, f32_mul(slide_offset_x_, alpha)));
        y_ = 0.0;
        if (alpha >= 1.0f) {
            state_word_ &= ~0x00FFu;
        }
    } else if (fade_active()) {
        // 0x144e76165: addss elapsed; divss by fadeDuration; minss(1.0);
        // maxss(0.0) unconditionally (NaN/fade<=0 resolve through SSE order).
        elapsed_ = f32_add(elapsed_, step);
        const float alpha =
            maxss(minss(f32_div(elapsed_, fade_duration_), 1.0f), 0.0f);
        // 0x144e76197: mulss(savedOpacity, alpha); subss(savedOpacity, product).
        opacity_ = f32_sub(saved_opacity_, f32_mul(saved_opacity_, alpha));
        // 0x144e761ca..dd: cvtss2sd alpha; translation interpolation in double
        // precision: x = (offset - savedX) * alpha + savedX; y = savedY - savedY * alpha.
        const double alpha_d = static_cast<double>(alpha);
        const double offset_d = static_cast<double>(slide_offset_x_);
        const double saved_x = saved_x_;
        const double saved_y = saved_y_;
        const double dx = f64_sub(offset_d, saved_x);
        x_ = f64_add(f64_mul(dx, alpha_d), saved_x);
        y_ = f64_sub(saved_y, f64_mul(saved_y, alpha_d));
        if (alpha >= 1.0f) {
            state_word_ &= ~0xFF00u;
            removed_ = true;
        }
    }
}

bool OverkillWidgetState::set_text(const std::string& text)
{
    if (!has_bonus_text_) {
        return false;
    }
    bonus_text_ = text;
    return true;
}

OverkillWidgetSnapshot OverkillWidgetState::snapshot() const
{
    OverkillWidgetSnapshot s;
    s.slide_active = slide_active();
    s.fade_active = fade_active();
    s.state_word = state_word_;
    s.elapsed = elapsed_;
    s.opacity = opacity_;
    s.translation_x = x_;
    s.translation_y = y_;
    s.removed = removed_;
    s.saved_opacity = saved_opacity_;
    s.saved_x = saved_x_;
    s.saved_y = saved_y_;
    s.has_bonus_text = has_bonus_text_;
    s.bonus_text = bonus_text_;
    return s;
}

OverkillShowPlan plan_show_overkill_bonus(bool widget_exists, bool fade_active)
{
    OverkillShowPlan plan;
    if (!widget_exists) {
        plan.create_widget = true;
        plan.call_show = true;
        plan.restart_slide = true;
        plan.set_text = true;
        return plan;
    }
    if (fade_active) {
        plan.restart_slide = true;
        plan.set_text = true;
        return plan;
    }
    plan.set_text = true;
    return plan;
}

const std::array<OverkillChildDescriptor, kOverkillChildCount>& overkill_children()
{
    // Names recovered from docs/gameplay/scoring_recovered.md (H9 OnPaint builds
    // OverkillRoot / OverkillBand / OverkillBackground / OverkillText). The
    // widget tree is empty by design. Role/alignment values are the plan's
    // overlay layout: band fills the root, background fills the band and the
    // text is vertically centered (v_align=2), matching the CDO band/text font.
    static const std::array<OverkillChildDescriptor, kOverkillChildCount> children = {{
        {"OverkillRoot", "", "root", 0, 0},
        {"OverkillBand", "OverkillRoot", "band", 0, 0},
        {"OverkillBackground", "OverkillBand", "background", 0, 0},
        {"OverkillText", "OverkillBand", "text", 0, 2},
    }};
    return children;
}

const OverkillLayout& overkill_layout()
{
    static const OverkillLayout layout;
    return layout;
}

OverkillVisualState overkill_visual_state(const OverkillWidgetState& state)
{
    const OverkillWidgetSnapshot snap = state.snapshot();
    OverkillVisualState visual;
    visual.slide_active = snap.slide_active;
    visual.fade_active = snap.fade_active;
    visual.removed = snap.removed;
    visual.opacity = snap.opacity;
    visual.translation_x = static_cast<double>(snap.translation_x);
    visual.translation_y = static_cast<double>(snap.translation_y);
    visual.drawn = !snap.removed && (snap.opacity > 0.0f || snap.slide_active);
    visual.band_x = kOverkillCdoBandX + visual.translation_x;
    visual.band_y = kOverkillCdoBandY + visual.translation_y;
    visual.band_width = kOverkillCdoBandW;
    visual.band_height = kOverkillCdoBandH;
    return visual;
}

// ---- U16 retry text and growth-screen flags -------------------------------

std::string resolve_retry_button_text(bool hide_retry_button,
                                      const std::string& override_text,
                                      const std::string& default_text)
{
    if (hide_retry_button) {
        return std::string();
    }
    if (!override_text.empty()) {
        return override_text;
    }
    return default_text;
}

bool is_level_up_only(uint32_t flag_word)
{
    return (flag_word & 0xFFu) != 0u;
}

uint32_t set_level_up_only(uint32_t flag_word, bool value)
{
    return (flag_word & ~0xFFu) | (value ? 1u : 0u);
}

bool challenge_check(bool subsystem_present, int32_t challenge_flag_3f0, bool demo_build)
{
    if (demo_build || !subsystem_present) {
        return false;
    }
    return (static_cast<uint32_t>(challenge_flag_3f0) & 0xFFu) == 1u;
}

std::string get_retry_open_level_options(bool has_gi, bool has_subsystem,
                                         int32_t challenge_flag_3f0,
                                         int32_t continue_flag_1b7, int32_t flag_1d4,
                                         int32_t flag_1b5, bool demo_build)
{
    if (!has_gi || !has_subsystem) {
        return "From=NewGame?";
    }
    if (challenge_check(has_subsystem, challenge_flag_3f0, demo_build)) {
        return std::string();
    }
    if ((static_cast<uint32_t>(continue_flag_1b7) & 0xFFu) != 0u) {
        return "From=Continue?";
    }
    if ((static_cast<uint32_t>(flag_1d4) & 0xFFu) != 0u ||
        (static_cast<uint32_t>(flag_1b5) & 0xFFu) != 0u) {
        return std::string();
    }
    return "From=NewGame?";
}

ChoiceGating evaluate_choice_gating(int coin, bool use_money, int use_money_count)
{
    ChoiceGating gating;
    gating.use_money = use_money;
    gating.use_money_count = use_money_count;
    gating.right_button_disabled = use_money && coin < use_money_count;
    gating.deducts_coin = false;
    return gating;
}

// ---- U12 WB_Coin ----------------------------------------------------------

int32_t wb_coin_step(int32_t current, int32_t goal)
{
    const int64_t diff = static_cast<int64_t>(goal) - static_cast<int64_t>(current);
    const uint64_t magnitude =
        diff < 0 ? static_cast<uint64_t>(-diff) : static_cast<uint64_t>(diff);
    const uint64_t step = (magnitude + 24ULL) / 25ULL;
    return step < 1ULL ? 1 : static_cast<int32_t>(step);
}

int32_t wb_coin_tick(int32_t current, int32_t goal)
{
    const int32_t step = wb_coin_step(current, goal);
    const int64_t lo = static_cast<int64_t>(current) - static_cast<int64_t>(step);
    const int64_t hi = static_cast<int64_t>(current) + static_cast<int64_t>(step);
    int64_t value = static_cast<int64_t>(goal);
    if (value < lo) {
        value = lo;
    }
    if (value > hi) {
        value = hi;
    }
    return static_cast<int32_t>(value);
}

const CoinAnimationConstants& coin_animation_constants()
{
    static const CoinAnimationConstants constants;
    return constants;
}

// ---- U13 board score count-up ---------------------------------------------

double board_count_up_play_rate(std::int32_t count_up_length, float end_time, float duration)
{
    // Native WB_MainGame_Board_Score.ExecuteUbergraph (UMG lift L637-L1588):
    //   CountUpLength int32; EndTime float32 GetEndTime(); Duration float32
    //   GetAlcoholUpdateEffectDuration 0x144de95d0.
    // L826/L864/L1038/L1114: Greater_DoubleDouble(end_time, 0) &&
    // Greater_IntInt(length, 0) && Greater_DoubleDouble(duration, 0).
    // Any false/NaN result jumps to L1588 (CountUp PlayRate = 1.0). The true
    // path is double arithmetic: duration/length, then /end_time, then 1.0/x.
    const double end_d = static_cast<double>(end_time);
    const double duration_d = static_cast<double>(duration);
    if (!(end_d > 0.0) || count_up_length <= 0 || !(duration_d > 0.0)) {
        return 1.0;
    }
    const double duration_over_length =
        f64_div(duration_d, static_cast<double>(count_up_length));
    const double scaled = f64_div(duration_over_length, end_d);
    return f64_div(1.0, scaled);
}

float alcohol_update_effect_duration(std::int32_t count_up_length, float interval_min,
                                     float interval_max, std::int32_t min_count,
                                     std::int32_t max_count)
{
    // Native BCS_MainGameRuleDataAsset.GetAlcoholUpdateEffectDuration
    // 0x144de95d0. Every operation mirrors one SSE/GP instruction in order.
    const std::int32_t diff = wrap32(static_cast<std::uint64_t>(
        static_cast<std::int64_t>(count_up_length) - static_cast<std::int64_t>(min_count)));
    const std::int32_t range = wrap32(static_cast<std::uint64_t>(
        static_cast<std::int64_t>(max_count) - static_cast<std::int64_t>(min_count)));
    const float lo = interval_min;                 // [rcx+0x1b8]
    const float hi = interval_max;                 // [rcx+0x1bc]
    const float span = f32_sub(hi, lo);            // subss xmm2, xmm3
    const float t_raw =
        f32_div(static_cast<float>(diff), static_cast<float>(range));  // divss
    // minss xmm0, [0x146926338]=1.0f (NaN -> 1.0f); maxss xmm0, 0.0f.
    const float t = maxss(minss(t_raw, 1.0f), 0.0f);
    return f32_add(f32_mul(t, span), lo);          // mulss + addss
}

// ---- H10 / U14 / U15 / U16 result-screen scripts --------------------------

ResultScriptPlan plan_result_script(std::string_view script_name)
{
    ResultScriptPlan plan;
    plan.script = std::string(script_name);
    const auto add = [&plan](int exec_index, ResultCommandKind kind, const char* command,
                             const char* text_key = "") {
        ResultScriptStep step;
        step.exec_index = exec_index;
        step.kind = kind;
        step.command = command;
        step.text_key = text_key;
        plan.steps.push_back(step);
    };

    if (script_name == "CS_Battle_Win") {
        plan.found = true;
        plan.exec_order = {26, 53, 54, 60};
        add(26, ResultCommandKind::AddCoinBattleWin, "AddCoinBattleWin");
        add(53, ResultCommandKind::HideCoinUI, "HideCoinUI");
        add(54, ResultCommandKind::HideOverkillBonus, "HideOverkillBonus");
        add(60, ResultCommandKind::ShowLevelUp, "ShowLevelUp");
    } else if (script_name == "CS_Battle_Draw") {
        plan.found = true;
        plan.exec_order = {26, 30};
        add(26, ResultCommandKind::AddCoinBattleWin, "AddCoinBattleWin");
        add(30, ResultCommandKind::HideCoinUI, "HideCoinUI");
        plan.restarts_battle_after_coin = true;
        plan.note = "Shares AddCoinBattleWin_C with Win; battle restarts after coin grant.";
    } else if (script_name == "CS_Battle_Lose") {
        plan.found = true;
        plan.proceeds_to_search = true;
        plan.note = "No decoded result commands; Lose proceeds to search mode.";
    } else if (script_name == "CS_EVENT_010_00") {
        plan.found = true;
        plan.exec_order = {8, 20, 21, 41, 44};
        add(8, ResultCommandKind::AddCoinBattleWin, "AddCoinBattleWin");
        add(20, ResultCommandKind::HideCoinUI, "HideCoinUI");
        add(21, ResultCommandKind::HideOverkillBonus, "HideOverkillBonus");
        add(41, ResultCommandKind::HideCoinUI, "HideCoinUI");
        add(44, ResultCommandKind::ShowLevelUp, "ShowLevelUp");
    } else if (script_name == "CS_EVENT_110_00") {
        plan.found = true;
        plan.exec_order = {39, 40};
        add(39, ResultCommandKind::ShowOverkillBonus,
            "ShowOverkillBonus(Text=SYS_05BTN_ING_070)", kOverkillTextKey);
        add(40, ResultCommandKind::AddCoinBattleWin, "AddCoinBattleWin");
    } else if (script_name == "CS_EVENT_100_00") {
        plan.found = true;
        plan.exec_order = {40};
        add(40, ResultCommandKind::ShowGrowthScreen,
            "ShowGrowthScreen(RetryText=SYS_05BTN_END_020)", "SYS_05BTN_END_020");
    } else if (script_name == "CS_EVENT_CHALLENGE_100_00") {
        plan.found = true;
        plan.exec_order = {74};
        add(74, ResultCommandKind::ShowGrowthScreenLeftOnly, "ShowGrowthScreenLeftOnly");
    } else if (script_name == "CS_EVENT_END10_00") {
        plan.found = true;
        plan.exec_order = {105};
        add(105, ResultCommandKind::ShowGrowthScreenLeftOnly, "ShowGrowthScreenLeftOnly");
    } else if (script_name ==
               "CS_EVENT_END03_00/END05_00/END06_00/END07_01/END08_00/END09_00") {
        plan.found = true;
        add(-1, ResultCommandKind::ShowGrowthScreen,
            "ShowGrowthScreen(RetryText=SYS_05BTN_END_020)", "SYS_05BTN_END_020");
    } else if (script_name == "CS_EVENT_END03_00" || script_name == "CS_EVENT_END05_00" ||
               script_name == "CS_EVENT_END06_00" || script_name == "CS_EVENT_END07_01" ||
               script_name == "CS_EVENT_END08_00" || script_name == "CS_EVENT_END09_00") {
        // Same command as the p07 combined entry; exec indices come from
        // analysis/gameplay/event_scripts_decoded.json.
        int exec_index = -1;
        if (script_name == "CS_EVENT_END03_00") {
            exec_index = 77;
        } else if (script_name == "CS_EVENT_END05_00") {
            exec_index = 41;
        } else if (script_name == "CS_EVENT_END06_00") {
            exec_index = 57;
        } else if (script_name == "CS_EVENT_END07_01") {
            exec_index = 86;
        } else if (script_name == "CS_EVENT_END08_00") {
            exec_index = 76;
        } else if (script_name == "CS_EVENT_END09_00") {
            exec_index = 87;
        }
        plan.found = true;
        if (exec_index >= 0) {
            plan.exec_order = {exec_index};
        }
        add(exec_index, ResultCommandKind::ShowGrowthScreen,
            "ShowGrowthScreen(RetryText=SYS_05BTN_END_020)", "SYS_05BTN_END_020");
    }
    return plan;
}

const std::vector<std::string>& add_coin_battle_win_bytecode()
{
    static const std::vector<std::string> bytecode = {
        "CBS_Command::Execute",
        "GetAllWidgetsOfClass(WB_MainGame_C)[0].PopCoinUI()",
        "Delay(0.5)",
        "GetWorldSubsystem(BCS_MainGameSubsystem).CalcVictoryCoinReward()",
        "GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem).AddCoin(reward)",
        "FinishExecute",
    };
    return bytecode;
}

}  // namespace dg::scoring_ui::recovered

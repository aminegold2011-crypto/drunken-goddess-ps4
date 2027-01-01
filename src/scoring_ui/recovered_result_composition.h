// Recovered result-screen composition (task p16, helper agent-48).
//
// Native result-screen logic recovered from the shipping UE 5.8 executable
// (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe) and documented in
// docs/gameplay/scoring_recovered.md, tools/gameplay/p07_scoring_model.py and
// analysis/gameplay/scoring_vectors.json. Every routine below mirrors the
// recovered native behaviour and the p07 reference vectors:
//
//   * CalcDrinkDeckBonus 0x144decde0                     (H8 / U09)
//   * MakeSignedNumberText 0x144e57270                   (U18)
//   * GetExcessAlcohol 0x144daa4d0 / IsFamOverkill
//     0x144df26b0                                        (H9 / U10)
//   * BCS_OverkillBonusWidget ctor 0x144d0f480,
//     OnPaint 0x144e75a80, ShowStart 0x144e762c0,
//     Hide 0x144e76320, SetText 0x144e76380,
//     Tick 0x144e76130, ShowOverkillBonus 0x144d8a290,
//     HideOverkillBonus 0x144d8a200                      (H9 / U10)
//   * ResolveRetryButtonText 0x144e65ec0,
//     IsLevelUpOnly 0x144d23aa0, SetLevelUpOnly 0x144e65f50,
//     ShowGrowthScreen 0x144d86f30,
//     ShowGrowthScreenLeftOnly slot93 override 0x144d872c0
//     (replaces RetryText with the default FText and sets hide byte +0x340=1),
//     ChallengeCheck 0x144e0c370,
//     GetRetryOpenLevelOptions 0x144e65a70               (U16)
//   * WB_Coin On Update Coin / Tick                      (U12)
//   * BCS_MainGameRuleDataAsset.GetAlcoholUpdateEffectDuration 0x144de95d0
//     and WB_MainGame_Board_Score ExecuteUbergraph CountUpPlayRate (UMG
//     L637-L1588, double arithmetic)                        (U13)
//   * Result-screen EventScript composition              (H10 / U14 / U16)
//
// Open blockers are kept explicit:
//   B_OVERKILL_RUNTIME - live Overkill visibility/timeline on a true overkill
//                        win has not been captured; the static state machine
//                        is exact per the H9/U10 vectors.
//   B_COIN_END_SEMANTIC- static End() bytecode (In PingPong 2.0) is modelled;
//                        live visual intent is unverified.
#pragma once

#include <array>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace dg::scoring_ui::recovered {

// ---- H8 / U09: CalcDrinkDeckBonus 0x144decde0 -----------------------------
//
// Iterates played drink components: +0x4c alcohol (int32), +0x48 isSpecial
// (byte != 0). sum = sum(alcohol); special = count(isSpecial); same = max
// multiplicity of an alcohol value. base = sum + 5 * special;
//   same == 2 -> trunc_i32(double(base) * 1.5)
//   same == 3 -> int32(base * 2)  (wrapping)
//   otherwise -> base
// bonus = max(0, scaled); if bonus > 0:
//   bonus = floor_clamp_i32((double(bonus) * f32(a)) * f32(b)) clamped
//   [0, INT_MAX]; each multiplier is float32 finite && >= 0, else 1.0f.
struct DeckDrinkComponent {
    std::int32_t alcohol = 0;  // component +0x4c
    bool is_special = false;   // component +0x48 != 0
};

struct DeckBonusTotals {
    std::int32_t sum_alcohol = 0;
    std::int32_t special_count = 0;
    std::int32_t same_alcohol_count = 0;
    std::int32_t bonus = 0;
};

DeckBonusTotals calc_drink_deck_bonus(
    const std::vector<std::optional<DeckDrinkComponent>>& components,
    float mult_a = 1.0f, float mult_b = 1.0f);

// Aggregate-input form of the same recovered formula (used by the r17
// DeckBonusInputs adapter path; same_alcohol_count is the max multiplicity).
DeckBonusTotals calc_drink_deck_bonus_aggregate(
    std::int32_t sum_alcohol, std::int32_t special_drink_count,
    std::int32_t same_alcohol_count, float mult_a = 1.0f, float mult_b = 1.0f);

// ---- U18: MakeSignedNumberText 0x144e57270 --------------------------------
//
// sign = '+' when value >= 0 else '-'; optional prefix ' '; digits are the
// decimal FText::AsNumber(abs(value)) (INT_MIN -> 2147483648). Exe-verified
// grouping (agent-45): Options=null selects FNumberFormattingOptions::Default
// (UseGrouping=1) for the en/invariant default culture, so ',' is inserted
// every 3 digits (1234 -> "+1,234", INT_MIN -> "-2,147,483,648").
std::string make_signed_number_text(std::int32_t value, bool leading_space = false);

// ---- H9 / U10: overkill predicate -----------------------------------------
struct OverkillPredicateInput {
    bool fam_component_present = true;
    std::int32_t fam_alcohol = 0;      // FAM component +0x124
    std::int32_t fam_alcohol_max = 0;  // FAM component +0x12c
    bool player_status_present = true;
    std::uint32_t player_status_byte_0x120 = 0;  // low byte == 0
    bool rule_present = true;
    std::int32_t overkill_margin = 10;  // rule +0xec OverkillAlcoholMargin
};

std::int32_t get_excess_alcohol(bool fam_component_present, std::int32_t alcohol,
                                std::int32_t alcohol_max);
bool is_fam_overkill(const OverkillPredicateInput& input);

// ---- H9 / U10: WB_OverkillBonus native composition and state machine ------
inline constexpr float kOverkillSlideInDuration = 0.15f;   // +0x470
inline constexpr float kOverkillSlideInOffsetX = -120.0f;  // +0x474
inline constexpr float kOverkillFadeOutDuration = 0.2f;    // +0x478

inline constexpr double kOverkillCtorBandX = 24.0;  // +0x450 ctor
inline constexpr double kOverkillCtorBandY = 200.0;
inline constexpr double kOverkillCtorBandW = 300.0;  // +0x460 ctor
inline constexpr double kOverkillCtorBandH = 40.0;

inline constexpr double kOverkillCdoBandX = 36.0;  // CDO BandPosition
inline constexpr double kOverkillCdoBandY = 290.0;
inline constexpr double kOverkillCdoBandW = 430.0;  // CDO BandSize
inline constexpr double kOverkillCdoBandH = 34.0;

inline constexpr int kOverkillCdoFontSize = 20;
inline constexpr const char* kOverkillFontName = "Font_Heading";
inline constexpr const char* kOverkillTextKey = "SYS_05BTN_ING_070";
inline constexpr const char* kOverkillBrushTexture =
    "Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi";

struct Vec2d {
    double x = 0.0;
    double y = 0.0;
};

enum class OverkillTextUpdate {
    NotAttached,  // SetText returns false when BonusText (+0x480) is null
    Updated,
};

struct OverkillWidgetSnapshot {
    bool slide_active = false;
    bool fade_active = false;
    std::uint32_t state_word = 0;
    float elapsed = 0.0f;
    float opacity = 0.0f;
    // Native render-transform translation is FVector2D (double). The slide
    // branch computes float32 SSE then widens (cvtps2pd); the fade branch
    // interpolates in double precision (cvtss2sd + subsd/mulsd/addsd).
    double translation_x = 0.0;
    double translation_y = 0.0;
    bool removed = false;
    float saved_opacity = 0.0f;
    double saved_x = 0.0;
    double saved_y = 0.0;
    bool has_bonus_text = false;
    std::string bonus_text;
};

// Pure model of BCS_OverkillBonusWidget 0x144d0f480 / vtable 0x147917ac0.
// Field mapping: state_word +0x4a0 (low byte slide-in active, high byte
// fade-out active), elapsed +0x488, saved opacity +0x48c, saved translation
// +0x490, opacity/translation, BonusText +0x480, removed flag.
class OverkillWidgetState {
public:
    explicit OverkillWidgetState(float slide_duration = kOverkillSlideInDuration,
                                 float slide_offset_x = kOverkillSlideInOffsetX,
                                 float fade_duration = kOverkillFadeOutDuration);

    float slide_duration() const { return slide_duration_; }
    float slide_offset_x() const { return slide_offset_x_; }
    float fade_duration() const { return fade_duration_; }
    bool slide_active() const { return (state_word_ & 0xFFu) != 0; }
    bool fade_active() const { return ((state_word_ >> 8) & 0xFFu) != 0; }
    bool has_bonus_text() const { return has_bonus_text_; }
    const std::string& bonus_text() const { return bonus_text_; }

    // OnPaint 0x144e75a80 creates OverkillText and stores it at +0x480; until
    // then SetText returns false.
    void attach_bonus_text();

    // ShowStart 0x144e762c0: restart slide-in, preserve saved_* fields.
    void show_start();
    // Hide 0x144e76320: start fade-out; zero fade duration removes immediately.
    void hide();
    // Tick 0x144e76130: slide-in has priority over fade-out. Mirrors the
    // native SSE order (mulss/subss opacity and slide x; double-precision fade
    // translation; MINSS/MAXSS clamp semantics so NaN dt completes the branch).
    void tick(float dt);
    // SetText 0x144e76380: no-op returning false when +0x480 is null.
    bool set_text(const std::string& text);

    OverkillWidgetSnapshot snapshot() const;

private:
    float slide_duration_ = kOverkillSlideInDuration;
    float slide_offset_x_ = kOverkillSlideInOffsetX;
    float fade_duration_ = kOverkillFadeOutDuration;
    float elapsed_ = 0.0f;
    float saved_opacity_ = 0.0f;
    double saved_x_ = 0.0;
    double saved_y_ = 0.0;
    std::uint32_t state_word_ = 0;
    float opacity_ = 0.0f;
    double x_ = 0.0;
    double y_ = 0.0;
    bool removed_ = false;
    bool has_bonus_text_ = false;
    std::string bonus_text_;
};

// ShowOverkillBonus 0x144d8a290 wrapper plan.
struct OverkillShowPlan {
    bool create_widget = false;
    bool call_show = false;
    bool restart_slide = false;
    bool set_text = false;
};

OverkillShowPlan plan_show_overkill_bonus(bool widget_exists, bool fade_active);

// Recovered native OnPaint composition data (+0x450/+0x460/+0x470..+0x478,
// CDO Font_Heading 20, brush and key SYS_05BTN_ING_070).
struct OverkillLayout {
    Vec2d ctor_band_position{kOverkillCtorBandX, kOverkillCtorBandY};
    Vec2d ctor_band_size{kOverkillCtorBandW, kOverkillCtorBandH};
    Vec2d cdo_band_position{kOverkillCdoBandX, kOverkillCdoBandY};
    Vec2d cdo_band_size{kOverkillCdoBandW, kOverkillCdoBandH};
    float slide_in_duration = kOverkillSlideInDuration;
    float slide_in_offset_x = kOverkillSlideInOffsetX;
    float fade_out_duration = kOverkillFadeOutDuration;
    int cdo_font_size = kOverkillCdoFontSize;
    const char* font_name = kOverkillFontName;
    const char* text_key = kOverkillTextKey;
    const char* brush_texture = kOverkillBrushTexture;
    int brush_width = 430;
    int brush_height = 34;
    unsigned int widget_visibility_slate = 3;  // OnPaint 0x144e7610a: mov dl,3
};

struct OverkillChildDescriptor {
    const char* name = "";
    const char* parent = "";  // empty for OverkillRoot
    const char* role = "";
    int h_align = 0;  // overlay slot alignment for band children (0=Fill)
    int v_align = 0;  // 0=Fill (background), 2=Center (text)
};

inline constexpr int kOverkillChildCount = 4;
const std::array<OverkillChildDescriptor, kOverkillChildCount>& overkill_children();
const OverkillLayout& overkill_layout();

// Computed native visual state of the four-child composition.
struct OverkillVisualState {
    bool drawn = false;
    bool slide_active = false;
    bool fade_active = false;
    bool removed = false;
    float opacity = 0.0f;
    double translation_x = 0.0;
    double translation_y = 0.0;
    double band_x = kOverkillCdoBandX;
    double band_y = kOverkillCdoBandY;
    double band_width = kOverkillCdoBandW;
    double band_height = kOverkillCdoBandH;
};

OverkillVisualState overkill_visual_state(const OverkillWidgetState& state);

// ---- U16: retry text and growth-screen flags ------------------------------
inline constexpr bool kGameOverChoiceUseMoney = false;
inline constexpr int kChoiceDefaultUseMoneyCount = 10;

std::string resolve_retry_button_text(bool hide_retry_button,
                                      const std::string& override_text,
                                      const std::string& default_text);
bool is_level_up_only(std::uint32_t flag_word);
std::uint32_t set_level_up_only(std::uint32_t flag_word, bool value);
bool challenge_check(bool subsystem_present, std::int32_t challenge_flag_3f0,
                     bool demo_build = false);
std::string get_retry_open_level_options(bool has_gi = true, bool has_subsystem = true,
                                         std::int32_t challenge_flag_3f0 = 0,
                                         std::int32_t continue_flag_1b7 = 0,
                                         std::int32_t flag_1d4 = 0,
                                         std::int32_t flag_1b5 = 0,
                                         bool demo_build = false);

// WB_Choise created by WB_GameOver sets UseMoney=false; coin gating (when
// UseMoney is true) only checks GetCoin() < UseMoneyCount for disable and
// never deducts coins.
struct ChoiceGating {
    bool use_money = false;
    int use_money_count = 10;
    bool right_button_disabled = false;
    bool deducts_coin = false;
};

ChoiceGating evaluate_choice_gating(int coin, bool use_money,
                                    int use_money_count = kChoiceDefaultUseMoneyCount);

// ---- U12: WB_Coin ---------------------------------------------------------
std::int32_t wb_coin_step(std::int32_t current, std::int32_t goal);
std::int32_t wb_coin_tick(std::int32_t current, std::int32_t goal);

struct CoinAnimationConstants {
    double timer_interval_seconds = 0.02;
    int end_animation_start = 0;
    int end_animation_end = 1;
    int end_animation_num_loops = 1;
    double end_animation_playback_speed = 2.0;
    bool end_animation_pingpong = true;
    bool end_uses_out_animation = false;
};

const CoinAnimationConstants& coin_animation_constants();

// ---- U13: WB_MainGame_Board_Score CountUpPlayRate -------------------------
// Native WB_MainGame_Board_Score.ExecuteUbergraph (UMG lift L637-L1588):
//   length   = int32 CountUpLength (Abs_Int(AlcoholCurrent - AlcoholPrevious))
//   end_time = float32 Change->WidgetAnimation.GetEndTime()
//   duration = float32 GetAlcoholUpdateEffectDuration(length) 0x144de95d0
// Guard: double(end_time) > 0 && length > 0 && double(duration) > 0; any false
// or NaN edge takes the L1588 fallback 1.0. True branch is double arithmetic
// in this exact associativity:
//   1.0 / ((double(duration) / double(length)) / double(end_time)).
double board_count_up_play_rate(std::int32_t count_up_length, float end_time, float duration);

// BCS_MainGameRuleDataAsset.GetAlcoholUpdateEffectDuration 0x144de95d0.
// CDO defaults: AlcoholUpdateEffectDuration FloatInterval [0.5f (+0x1b8),
// 1.0f (+0x1bc)] over AlcoholUpdateEffectChangeAmountRange Int32Interval
// [1 (+0x1fc), 5 (+0x200)]. Exact SSE order:
//   diff  = s32(count - min_count); range = s32(max_count - min_count);
//   span  = subss(max_interval, min_interval);
//   t     = minss(divss(float(diff), float(range)), 1.0f); // NaN -> 1.0f
//   t     = maxss(t, 0.0f);
//   return addss(mulss(t, span), min_interval);
float alcohol_update_effect_duration(std::int32_t count_up_length,
                                     float interval_min = 0.5f,
                                     float interval_max = 1.0f,
                                     std::int32_t min_count = 1,
                                     std::int32_t max_count = 5);

// ---- Result-screen EventScript composition --------------------------------
enum class ResultCommandKind {
    AddCoinBattleWin,
    HideCoinUI,
    HideOverkillBonus,
    ShowLevelUp,
    ShowOverkillBonus,
    ShowGrowthScreen,
    ShowGrowthScreenLeftOnly,
};

struct ResultScriptStep {
    int exec_index = -1;  // 0-based exec entry index when known, else -1
    ResultCommandKind kind = ResultCommandKind::HideCoinUI;
    const char* command = "";
    const char* text_key = "";
};

struct ResultScriptPlan {
    bool found = false;
    std::string script;
    std::vector<int> exec_order;
    std::vector<ResultScriptStep> steps;
    bool restarts_battle_after_coin = false;
    bool proceeds_to_search = false;
    const char* note = "";
};

ResultScriptPlan plan_result_script(std::string_view script_name);

// AddCoinBattleWin_C bytecode order (PopCoinUI -> Delay(0.5) ->
// CalcVictoryCoinReward -> AddCoin(reward) -> FinishExecute).
const std::vector<std::string>& add_coin_battle_win_bytecode();

}  // namespace dg::scoring_ui::recovered

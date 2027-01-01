// Scoring / difficulty / result-screen UI adapter (task r17; p16 recovered
// conformance in p86).
//
// Binds the deterministic outputs of dg::gameplay::scoring (g02, p16 recovered
// rebind) onto the executable extracted screen models driven by
// dg::ui::ScreenRuntime (r06).
//
// Design constraints (see reports/helpers/p16-agent-48.md and
// reports/helpers/p16-agent-4.md):
//   * Result-screen composition recovered in p16 (deck U09, overkill H9/U10,
//     retry text/flags U16, WB_Coin U12, board play-rate U13, signed number
//     format U18 and result event-script plans) lives in
//     scoring_ui/recovered_result_composition.h and is wired in here, taking
//     precedence with the existing ScoringHooks kept as overrides. Scoring
//     values (XP, levels, rank, endings, difficulty, deck bonus, overkill,
//     coin step and board play rate) come from dg::gameplay::scoring.
//     GrowthGauge/CoinAnimator/BoardScoreCountPlan are reused directly so
//     animation stepping stays owned by g02.
//   * No parallel screen manager: the caller owns the ScreenRuntime instances
//     (one per extracted widget screen) and the WidgetCatalog, loads them via
//     ScreenRuntime::load_extracted, and passes them in. The adapter only
//     mutates widget text/visibility/percent/switcher state and appends dynamic
//     status-up rows from the WB_GameOver_StatusUp template.
//   * Hooks stay narrow: ScoringHooks (already defined by g02) is forwarded
//     unchanged; the adapter adds only two explicit binding parameters
//     (choice dialog `use_money_count`, board score actor name).
//
// Evidence: recovered p07 dossier analysis/gameplay/scoring_recovered.json,
// extracted widget layouts analysis/ui/layouts/widgets/**/*.json,
// docs/gameplay/scoring.md, analysis/gameplay/scoring.json (g02/b14) and the
// extracted localization tables
// analysis/gameplay/extracted/text/DA_LocalizeTextData_*.json.
#pragma once

#include <array>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/scoring.h"
#include "scoring_ui/recovered_result_composition.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_screen_runtime.h"

namespace dg::scoring_ui {

namespace scoring = ::dg::gameplay::scoring;

namespace screens {
inline constexpr const char* kDifficultySelect = "WB_DifficultySelect";
inline constexpr const char* kGameOver = "WB_GameOver";
inline constexpr const char* kStatusUp = "WB_GameOver_StatusUp";
inline constexpr const char* kChoice = "WB_Choise";
inline constexpr const char* kCoin = "WB_Coin";
inline constexpr const char* kDeckBonus = "WB_MainGame_DrinkDeckBonus";
inline constexpr const char* kBoardScore = "WB_MainGame_Board_Score";
inline constexpr const char* kEnding = "WB_Ending";
inline constexpr const char* kOverkill = "WB_OverkillBonus";
}  // namespace screens

// Result of one bind pass. `bound` counts successful widget mutations,
// `missing` counts paths rejected by the runtime (missing node or unsupported
// widget kind), and `events` carries the g02 event trace for the operation.
struct BindingReport {
    int bound = 0;
    int missing = 0;
    std::vector<std::string> missing_paths;
    std::vector<scoring::ScoringEvent> events;
    bool ok() const { return missing == 0; }
};

// Text resolver shared by all bind functions. Lookup order:
//   1. WidgetCatalog localization tables (UI, System) in `language`,
//   2. EndingCall table auto-loaded from the repo text directory,
//   3. dg::gameplay::scoring::localized_text(key) (recovered extracted
//      English table).
// Missing keys resolve to an empty string so the screen renders blank instead
// of invented English text.
class ScoringUiBinder {
public:
    explicit ScoringUiBinder(ui::WidgetCatalog& catalog, std::string language = "en");

    const ui::WidgetCatalog& catalog() const { return catalog_; }
    const std::string& language() const { return language_; }
    std::string resolve_key(std::string_view key) const;
    bool ending_table_loaded() const { return ending_table_loaded_; }
    const std::string& ending_table_error() const { return ending_table_error_; }

private:
    ui::WidgetCatalog& catalog_;
    std::string language_;
    ui::LocalizationStore extra_loc_;
    bool ending_table_loaded_ = false;
    std::string ending_table_error_;
};

// Binds the expanded WB_GameOver_Gauge widget below `gauge_prefix` (for
// example "Root/PanelOverlay/Content/Body/LeftPanel/WB_GameOver_Gauge" or
// "CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge"): ProgressBar percent,
// current/next XP, level label/current/max. Returns false when a path is
// missing; diagnostics go to `report` when provided.
bool bind_gauge(ui::ScreenRuntime& rt, std::string_view gauge_prefix,
                const scoring::GaugeTextState& state, const ScoringUiBinder& texts,
                std::string_view label_key = "SYS_05BTN_MNU_015",
                BindingReport* report = nullptr);

// ---- Difficulty select (WB_DifficultySelect) -----------------------------

struct DifficultyUiResult {
    bool ok = false;
    scoring::Difficulty difficulty = scoring::Difficulty::Normal;
    int selected_card = 0;  // 0 = Card_Normal, 1 = Card_Hard
    scoring::DifficultyPreview preview;
    scoring::GaugeTextState gauge;  // GrowthGauge(preview.effective_total_xp, preview.level)
    BindingReport bind;
};

// `raw_difficulty` follows EBCS_Difficulty (0 Normal, 1 Hard); invalid values
// fall back to Normal through g02 select_difficulty (U06).
DifficultyUiResult bind_difficulty_select(ui::ScreenRuntime& rt, const ScoringUiBinder& texts,
                                          int raw_difficulty,
                                          const scoring::ScoringHooks& hooks = {});

// `card_index` is the clicked card (0 Card_Normal, 1 Card_Hard).
DifficultyUiResult bind_difficulty_card(ui::ScreenRuntime& rt, const ScoringUiBinder& texts,
                                        int card_index,
                                        const scoring::ScoringHooks& hooks = {});

// ---- Growth / result screen (WB_GameOver + WB_GameOver_StatusUp + WB_Choise)

struct GrowthUiResult {
    bool ok = false;
    scoring::GrowthTransitionResult transition;
    int status_rows = 0;
    BindingReport bind;
};

// Runs g02 simulate_growth_transition and binds the result onto `rt`
// (WB_GameOver) and, when non-null, `choice_rt` (WB_Choise). Status rows are
// appended under CanvasPanel_19/VerticalBox_67/VerticalBox_StatusUpRoot using
// the extracted WB_GameOver_StatusUp template. `rt` must be ready before the
// call.
GrowthUiResult bind_game_over(ui::ScreenRuntime& rt, ui::ScreenRuntime* choice_rt,
                              ui::WidgetCatalog& ui_catalog, const ScoringUiBinder& texts,
                              const scoring::GrowthTransitionInput& input,
                              const scoring::ScoringHooks& hooks = {});

// Replaces the dynamic status-up rows below VerticalBox_StatusUpRoot. Returns
// the number of rows appended, or -1 when the parent node is missing.
int bind_status_rows(ui::ScreenRuntime& rt, ui::WidgetCatalog& ui_catalog,
                     const ScoringUiBinder& texts,
                     const std::vector<scoring::StatusUpItem>& items,
                     BindingReport* report = nullptr);

// Binds a ChoiceDialogModel onto WB_Choise: both text switchers
// (0 = plain text, 1 = "use money" text + coin count), the plain/coin text
// variants and the "View Hand" button label. `use_money_count` mirrors the
// WB_Choise UseMoneyCount default (10, recovered kChoiceDefaultUseMoneyCount).
// Recovered p07 U16: the WB_GameOver-created WB_Choise has UseMoney=false;
// ResolveRetryButtonText hides the right label when hide_retry_button (+0x340)
// is set, otherwise uses the override/default key. Coin gating disables the
// right button only when use_money and GetCoin() < UseMoneyCount; coins are
// never deducted here and the extracted WB_Choise layout exposes no disabled
// button state.
bool bind_choice_dialog(ui::ScreenRuntime& choice_rt, const ScoringUiBinder& texts,
                        const scoring::ChoiceDialogModel& choice, int use_money_count = 10,
                        BindingReport* report = nullptr);

// ---- Ending screen (WB_Ending) -------------------------------------------

struct EndingUiResult {
    bool ok = false;
    scoring::EndingPresentation presentation;
    std::string name_text;
    std::string heading_text;
    std::string voice_text;
    BindingReport bind;
};

// Binds an ending by ID (1..11): NameText, CommonFrame heading + serif voice
// line, FullVoiceText and Normal/Full layout visibility. Picture textures
// (T_ENDING_*) are not bound; see analysis/gameplay/scoring_recovered.json.
EndingUiResult bind_ending(ui::ScreenRuntime& rt, const ScoringUiBinder& texts, int ending_id,
                           const scoring::ScoringCatalog& scoring_catalog =
                               scoring::default_catalog());

// ---- Deck bonus (WB_MainGame_DrinkDeckBonus) -----------------------------

struct DeckBonusUiResult {
    bool ok = false;
    scoring::DeckBonusDisplay display;
    BindingReport bind;
};

// Binds heading, base score, house special, type bonus and challenge coin
// bonus. U09 is resolved natively with the recovered CalcDrinkDeckBonus
// formula: HorizontalBox_59 is Visible and TextBlock_CoinBonus carries
// MakeSignedNumberText(OutBonusResult) ("+N"), overwriting the extracted CDO
// "+28" text. `hooks.deck_bonus_result` / `hooks.format_signed_number` keep
// override precedence.
DeckBonusUiResult bind_deck_bonus(ui::ScreenRuntime& rt, const ScoringUiBinder& texts,
                                  const scoring::DeckBonusInputs& inputs,
                                  const scoring::ScoringHooks& hooks = {});

// ---- Coin widget (WB_Coin) -----------------------------------------------

struct CoinUiResult {
    bool ok = false;
    scoring::CoinChangePlan plan;
    BindingReport bind;
};

// Binds one coin number + optional change label. When `widget_visible` is
// false the root Overlay_24 is Collapsed and the change label is collapsed.
bool bind_coin_state(ui::ScreenRuntime& rt, int current_coin, bool widget_visible,
                     std::string_view change_label, bool show_change,
                     BindingReport* report = nullptr);

// Starts a coin change (g02 plan_coin_change) and binds the pre-tick state:
// Money_text = old_coin, change label Visible (when allowed), root visibility
// from `widget_visible`. Drive CoinAnimator::tick() and call bind_coin_state
// with each outcome.current to animate headlessly.
CoinUiResult bind_coin_change(ui::ScreenRuntime& rt, int old_coin, int new_coin,
                              bool widget_visible = true,
                              const scoring::ScoringHooks& hooks = {});

// ---- Board score (WB_MainGame_Board_Score) -------------------------------

struct BoardScoreUiResult {
    bool ok = false;
    scoring::BoardScoreCountPlan plan;
    BindingReport bind;
};

// Binds TextBlock_Name / TextBlock_Score (final `current`) / TextBlock_MAX and
// returns g02 plan_board_score_count for per-step animation. The exact U13
// CountUpPlayRate needs the Change animation end time (GetEndTime, float32)
// and GetAlcoholUpdateEffectDuration(length) (0x144de95d0); the untimed binder
// has no animation handle, so without hooks.board_play_rate it reports the
// recovered L1588 fallback 1.0. Callers with animation timing should use
// bind_board_score_timed.
BoardScoreUiResult bind_board_score(ui::ScreenRuntime& rt, int previous, int current,
                                    int current_max, std::string_view name = "FAM",
                                    const scoring::ScoringHooks& hooks = {});

// U13 CountUpPlayRate overload: native double formula
// 1.0 / ((double(duration) / double(length)) / double(end_time)) when
// end_time > 0 && length > 0 && duration > 0, else the recovered 1.0
// fallback. end_time/duration are narrowed to float32 like the native
// GetEndTime() and 0x144de95d0 return values. `hooks.board_play_rate` keeps
// override precedence.
BoardScoreUiResult bind_board_score_timed(ui::ScreenRuntime& rt, int previous, int current,
                                          int current_max, double end_time_seconds,
                                          double duration_seconds,
                                          std::string_view name = "FAM",
                                          const scoring::ScoringHooks& hooks = {});

// Sets only TextBlock_Score (for count-up stepping).
bool set_board_score_value(ui::ScreenRuntime& rt, int value, BindingReport* report = nullptr);

// ---- Overkill bonus (WB_OverkillBonus, native composition) ---------------

struct OverkillUiResult {
    scoring::OverkillEvaluation evaluation;
    std::string widget_text_key;
    std::string widget_text;
    bool runtime_bindable = false;  // false: extracted widget tree has 0 widgets
    // Native OnPaint composition metadata (recovered H9/U10). The extracted
    // WB_OverkillBonus tree is empty by design; OnPaint builds 4 children.
    recovered::OverkillLayout widget_layout;
    std::array<std::string, recovered::kOverkillChildCount> child_names{};
    bool native_composition = true;
};

// Evaluates the recovered IsFamOverkill predicate (max(0, alcohol-alcohol_max)
// >= max(1, Rule.OverkillAlcoholMargin) with CDO margin 10,
// player_status.byte_0x120 == 0) and resolves SYS_05BTN_ING_070. The default
// path and hooks.overkill_predicate both report resolved=true.
// WB_OverkillBonus has no extracted widget tree (0 widgets in
// analysis/ui/layouts), so no ScreenRuntime binding is attempted; the recovered
// ctor/CDO layout, brush and 4 native children are exposed in the result.
OverkillUiResult bind_overkill(const ScoringUiBinder& texts, int intoxication, int alcohol_max,
                               const scoring::ScoringHooks& hooks = {});

}  // namespace dg::scoring_ui

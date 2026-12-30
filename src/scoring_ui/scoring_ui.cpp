#include "scoring_ui/scoring_ui.h"

#include <algorithm>
#include <string>
#include <type_traits>
#include <utility>

namespace dg::scoring_ui {

namespace {

using ui::Visibility;

// U16 hide byte (+0x340) is carried by agent-36's recovered scoring.h as
// GrowthTransitionInput::hide_retry_button / ChoiceDialogModel::hide_retry_button.
// The detection keeps the adapter compiling against the pre-merge scoring.h too.
template <typename T, typename = void>
struct HasHideRetryButton : std::false_type {};

template <typename T>
struct HasHideRetryButton<T, std::void_t<decltype(std::declval<T>().hide_retry_button)>>
    : std::true_type {};

template <typename T>
bool hide_retry_flag(const T& value)
{
    if constexpr (HasHideRetryButton<T>::value) {
        return value.hide_retry_button;
    } else {
        (void)value;
        return false;
    }
}

void fail(BindingReport& report, const std::string& path)
{
    ++report.missing;
    report.missing_paths.push_back(path);
}

void succeed(BindingReport& report)
{
    ++report.bound;
}

bool bind_text(ui::ScreenRuntime& rt, BindingReport& report, const std::string& path,
               const std::string& text)
{
    if (!rt.set_text(path, text)) {
        fail(report, path);
        return false;
    }
    succeed(report);
    return true;
}

bool bind_vis(ui::ScreenRuntime& rt, BindingReport& report, const std::string& path,
              Visibility visibility)
{
    if (!rt.set_visibility(path, visibility)) {
        fail(report, path);
        return false;
    }
    succeed(report);
    return true;
}

bool bind_percent(ui::ScreenRuntime& rt, BindingReport& report, const std::string& path,
                  float percent)
{
    if (!rt.set_percent(path, percent)) {
        fail(report, path);
        return false;
    }
    succeed(report);
    return true;
}

bool bind_switcher(ui::ScreenRuntime& rt, BindingReport& report, const std::string& path,
                   int index)
{
    if (!rt.set_switcher_index(path, index)) {
        fail(report, path);
        return false;
    }
    succeed(report);
    return true;
}

void merge_report(BindingReport& dst, const BindingReport& src)
{
    dst.bound += src.bound;
    dst.missing += src.missing;
    dst.missing_paths.insert(dst.missing_paths.end(), src.missing_paths.begin(),
                             src.missing_paths.end());
    dst.events.insert(dst.events.end(), src.events.begin(), src.events.end());
}

const char* const kLeftPanel = "Root/PanelOverlay/Content/Body/LeftPanel";
const char* const kRightPanel = "Root/PanelOverlay/Content/Body/RightPanel";
const char* const kDifficultyGaugePrefix =
    "Root/PanelOverlay/Content/Body/LeftPanel/WB_GameOver_Gauge";
const char* const kStatusUpRootPath =
    "CanvasPanel_19/VerticalBox_67/VerticalBox_StatusUpRoot";

DifficultyUiResult bind_difficulty_selection(ui::ScreenRuntime& rt, const ScoringUiBinder& texts,
                                             const scoring::DifficultySelection& selection,
                                             const scoring::ScoringHooks& hooks)
{
    DifficultyUiResult result;
    BindingReport& report = result.bind;
    result.difficulty = selection.difficulty;
    result.selected_card = static_cast<int>(selection.difficulty);
    report.events = selection.events;

    const scoring::ScoringCatalog& scoring_catalog = scoring::default_catalog();
    result.preview = scoring::preview_difficulty(scoring_catalog, result.difficulty, hooks);
    report.events.insert(report.events.end(), result.preview.events.begin(),
                         result.preview.events.end());

    // Heading: WB_Common_Frame instance, HeadingRoot is Collapsed by default.
    const std::string common = "Root/PanelOverlay/WB_Common_Frame";
    bind_vis(rt, report, common + "/HeadingRoot", Visibility::Visible);
    bind_text(rt, report, common + "/HeadingRoot/HeadingTextBlock",
              texts.resolve_key("SYS_SELECT_DIFFICULTY", "Difficulty"));
    bind_text(rt, report, common + "/HeadingRoot/HeadingSerifTextBlock", "");

    // Difficulty cards + selection check marks.
    for (const scoring::DifficultyCardDef& card : scoring_catalog.difficulty_rules.cards) {
        const std::string card_path =
            std::string(kRightPanel) + "/" + std::string(card.card_name);
        bind_text(rt, report,
                  card_path +
                      "/Overlay_Root/CardContent/CardBody/Header/BandRoot/Text_Title",
                  texts.resolve_key(card.title_key, card.title_en));
        bind_text(rt, report, card_path + "/Overlay_Root/CardContent/CardBody/Text_Description",
                  texts.resolve_key(card.description_key, card.description_en));
        bind_vis(rt, report,
                 card_path + "/Overlay_Root/CardContent/CardBody/Header/CheckRoot/"
                             "CheckOverlay/Image_Check",
                 card.difficulty == result.difficulty ? Visibility::Visible
                                                      : Visibility::Collapsed);
    }

    // Left stat rows from DifficultyPreview.
    struct RowBinding {
        const char* row;
        const char* suffix;
        const char* label_key;
        int value;
    };
    const RowBinding rows[] = {
        {"Row_AlcoholMax", "AlcoholMax", "SYS_05BTN_MNU_020", result.preview.alcohol_max},
        {"Row_LP", "LP", "SYS_05BTN_MNU_021", result.preview.lp},
        {"Row_InitialHandCount", "InitialHandCount", "SYS_05BTN_MNU_022",
         result.preview.initial_hand_count},
        {"Row_HandLimit", "HandLimit", "SYS_05BTN_MNU_023", result.preview.hand_limit},
    };
    for (const RowBinding& row : rows) {
        const std::string base = std::string(kLeftPanel) + "/" + row.row + "/" + row.row +
                                 "_Size/" + row.row + "_Box";
        bind_text(rt, report, base + "/Label_" + row.suffix,
                  texts.resolve_key(row.label_key, scoring::localized_text(row.label_key)));
        bind_text(rt, report, base + "/Text_" + row.suffix, std::to_string(row.value));
    }

    // Embedded WB_GameOver_Gauge preview: g02 GrowthGauge initialized with the
    // preview total XP and level (Init(Preview.EffectiveTotalXP, Preview.Level)).
    scoring::GrowthGauge gauge(scoring_catalog, result.difficulty,
                               result.preview.effective_total_xp, result.preview.level, hooks);
    result.gauge = gauge.state();
    bind_gauge(rt, kDifficultyGaugePrefix, result.gauge, texts, "SYS_05BTN_MNU_015", &report);

    // Embedded WB_Coin preview.
    const std::string coin = std::string(kLeftPanel) + "/WB_Coin";
    bind_text(rt, report, coin + "/Money_text", std::to_string(result.preview.coin));
    bind_vis(rt, report, coin + "/Overlay_0/Money_text_ChangeValue", Visibility::Collapsed);

    // Footer confirm/back labels.
    bind_text(rt, report,
              "Root/PanelOverlay/Content/FooterOverlay/YesButton/NavButton/NavText",
              texts.resolve_key("SYS_05BTN_SET_051", "Confirm"));
    bind_text(rt, report,
              "Root/PanelOverlay/Content/FooterOverlay/NoButton/NavButton/NavText",
              texts.resolve_key("SYS_05BTN_SET_052", "Back"));

    result.ok = report.ok();
    return result;
}

std::string repo_root_from_layouts_dir(const std::string& layouts_dir)
{
    const std::string forward = "analysis/ui/layouts";
    const std::string backward = "analysis\\ui\\layouts";
    for (const std::string& suffix : {forward, backward}) {
        if (layouts_dir.size() >= suffix.size() &&
            layouts_dir.compare(layouts_dir.size() - suffix.size(), suffix.size(), suffix) == 0) {
            return layouts_dir.substr(0, layouts_dir.size() - suffix.size());
        }
    }
    const std::size_t pos = layouts_dir.find("analysis");
    if (pos != std::string::npos) {
        return layouts_dir.substr(0, pos);
    }
    return {};
}

}  // namespace

ScoringUiBinder::ScoringUiBinder(ui::WidgetCatalog& catalog, std::string language)
    : catalog_(catalog), language_(language.empty() ? std::string("en") : std::move(language))
{
    const std::string root = repo_root_from_layouts_dir(catalog_.layouts_dir());
    if (root.empty()) {
        ending_table_error_ = "cannot derive repo root from layouts dir: " + catalog_.layouts_dir();
        return;
    }
    const std::string path =
        root + "analysis/gameplay/extracted/text/DA_LocalizeTextData_EndingCall.json";
    ending_table_loaded_ = extra_loc_.load_table_file("EndingCall", path, &ending_table_error_);
}

std::string ScoringUiBinder::resolve_key(std::string_view key, std::string_view fallback_en) const
{
    if (key.empty()) {
        return std::string(fallback_en);
    }
    const std::string k(key);
    std::string text = catalog_.localization().resolve("UI", k, language_);
    if (text.empty()) {
        text = catalog_.localization().resolve("System", k, language_);
    }
    if (text.empty()) {
        text = extra_loc_.resolve("EndingCall", k, language_);
    }
    if (text.empty()) {
        text = std::string(scoring::localized_text(k));
    }
    if (text.empty()) {
        text = std::string(fallback_en);
    }
    return text;
}

bool bind_gauge(ui::ScreenRuntime& rt, std::string_view gauge_prefix,
                const scoring::GaugeTextState& state, const ScoringUiBinder& texts,
                std::string_view label_key, BindingReport* report)
{
    BindingReport local;
    std::string base(gauge_prefix);
    while (!base.empty() && base.back() == '/') {
        base.pop_back();
    }
    if (base.empty()) {
        fail(local, "<empty gauge prefix>");
    } else {
        bind_percent(rt, local, base + "/SizeBox_0/Overlay_Gauge/ProgressBar",
                     static_cast<float>(state.progress));
        bind_text(rt, local, base + "/SizeBox_0/Overlay_Gauge/HorizontalBox_0/Text_CurrentXP",
                  std::to_string(state.display_xp));
        bind_text(rt, local, base + "/SizeBox_0/Overlay_Gauge/HorizontalBox_0/Text_NextXP",
                  std::to_string(state.next_xp));
        bind_text(rt, local, base + "/HorizontalBox_50/TextBlock_55",
                  texts.resolve_key(label_key, scoring::localized_text(label_key)));
        bind_text(rt, local, base + "/HorizontalBox_50/Text_CurrentLevel",
                  std::to_string(state.current_level));
        bind_text(rt, local, base + "/HorizontalBox_50/Text_MaxLevel",
                  std::to_string(state.max_level));
    }
    const bool ok = local.ok();
    if (report != nullptr) {
        merge_report(*report, local);
    }
    return ok;
}

DifficultyUiResult bind_difficulty_select(ui::ScreenRuntime& rt, const ScoringUiBinder& texts,
                                          int raw_difficulty,
                                          const scoring::ScoringHooks& hooks)
{
    return bind_difficulty_selection(rt, texts, scoring::select_difficulty(raw_difficulty), hooks);
}

DifficultyUiResult bind_difficulty_card(ui::ScreenRuntime& rt, const ScoringUiBinder& texts,
                                        int card_index, const scoring::ScoringHooks& hooks)
{
    return bind_difficulty_selection(rt, texts, scoring::select_difficulty_card(card_index), hooks);
}

int bind_status_rows(ui::ScreenRuntime& rt, ui::WidgetCatalog& ui_catalog,
                     const ScoringUiBinder& texts,
                     const std::vector<scoring::StatusUpItem>& items, BindingReport* report)
{
    BindingReport local;
    int rows = 0;
    const int parent = rt.find_node(kStatusUpRootPath);
    if (parent < 0) {
        fail(local, kStatusUpRootPath);
    } else {
        rt.clear_appended_children(kStatusUpRootPath);
        ui::InstantiateOptions options;
        options.language = texts.language();
        for (std::size_t i = 0; i < items.size(); ++i) {
            const scoring::StatusUpItem& item = items[i];
            const std::string row_name = "Row_" + std::to_string(i);
            std::string error;
            const int row_root = rt.append_template_child(kStatusUpRootPath, ui_catalog,
                                                          screens::kStatusUp, row_name, options,
                                                          &error);
            if (row_root < 0) {
                fail(local, std::string(kStatusUpRootPath) + "/" + row_name + ": " + error);
                continue;
            }
            const std::string row_path =
                rt.model().nodes[static_cast<std::size_t>(row_root)].path;
            // g02 StatusUpItem::category is a display key for stat rows (e.g.
            // SYS_05BTN_MNU_020) or a raw parameter name (e.g. TrickCount).
            bind_text(rt, local, row_path + "/HorizontalBox_22/Text_Category",
                      texts.resolve_key(item.category, item.category));
            bind_text(rt, local, row_path + "/HorizontalBox_22/SizeBox_1/Overlay_0/Text_Old",
                      std::to_string(item.old_value));
            bind_text(rt, local, row_path + "/HorizontalBox_22/SizeBox_1/Overlay_0/Text_New",
                      std::to_string(item.new_value));
            // Confirmed WB_GameOver_StatusUp bytecode: equal values set
            // Image_Arrow and Text_New to Hidden (2), changed values Visible (0).
            bind_vis(rt, local, row_path + "/HorizontalBox_22/SizeBox_1/Overlay_0/Image_Arrow",
                     item.arrow_visible ? Visibility::Visible : Visibility::Hidden);
            bind_vis(rt, local, row_path + "/HorizontalBox_22/SizeBox_1/Overlay_0/Text_New",
                     item.new_visible ? Visibility::Visible : Visibility::Hidden);
            ++rows;
        }
    }
    if (report != nullptr) {
        merge_report(*report, local);
    }
    return parent < 0 ? -1 : rows;
}

bool bind_choice_dialog(ui::ScreenRuntime& choice_rt, const ScoringUiBinder& texts,
                        const scoring::ChoiceDialogModel& choice, int use_money_count,
                        BindingReport* report)
{
    BindingReport local;
    const std::string left_base = "CanvasPanel_12/Root_Hand_Left/Root_Hand_Left_text";
    const std::string left_switcher = left_base + "/WidgetSwitcher_Text_Left";
    const std::string left_coin =
        left_switcher + "/Overlay_165/SizeBox_0/VerticalBox_0";
    const std::string right_base = "CanvasPanel_12/Root_Hand_Right/Root_Hand_text_Right";
    const std::string right_switcher = right_base + "/WidgetSwitcher_Text_Right";
    const std::string right_coin =
        right_switcher +
        "/Overlay_UseCoin_Right/SizeBox_UseCoin_Right/VerticalBox_UseCoin_Right";

    const std::string left_text = texts.resolve_key(choice.left_text_key, choice.left_text_en);
    const std::string right_base_text =
        texts.resolve_key(choice.right_text_key, choice.right_text_en);
    // U16 ResolveRetryButtonText hide byte (+0x340) -> empty right label.
    const bool hide_retry = hide_retry_flag(choice);
    const std::string right_text = recovered::resolve_retry_button_text(
        hide_retry, right_base_text, right_base_text);
    const std::string count_text = std::to_string(use_money_count);
    // Coin gating only checks GetCoin() < UseMoneyCount to disable; no deduction.
    const recovered::ChoiceGating gating =
        recovered::evaluate_choice_gating(0, choice.use_money, use_money_count);

    bind_text(choice_rt, local, left_switcher + "/TextBox_Left", left_text);
    bind_text(choice_rt, local, left_coin + "/FitScale_UseCoin_Left/TextBox_UseCoin_Left_00",
              left_text);
    bind_text(choice_rt, local, left_coin + "/HorizontalBox_0/TextBox_UseCoin_Left_01",
              count_text);
    bind_text(choice_rt, local, right_switcher + "/FitSize_Right/FitScale_Right/TextBox_Right",
              right_text);
    bind_text(choice_rt, local, right_coin + "/TextBox_UseCoin_Right_00", right_text);
    bind_text(choice_rt, local,
              right_coin + "/HorizontalBox_UseCoin_Right/TextBox_UseCoin_Right_01", count_text);
    const int index = gating.use_money ? 1 : 0;
    bind_switcher(choice_rt, local, left_switcher, index);
    bind_switcher(choice_rt, local, right_switcher, index);
    // HandCheckButton is an embedded WB_MainGame_HandCheckButton_C that is not
    // expanded in the extracted WB_Choise layout and is unrelated to the g02
    // ChoiceDialogModel, so it stays untouched.

    const bool ok = local.ok();
    if (report != nullptr) {
        merge_report(*report, local);
    }
    return ok;
}

GrowthUiResult bind_game_over(ui::ScreenRuntime& rt, ui::ScreenRuntime* choice_rt,
                              ui::WidgetCatalog& ui_catalog, const ScoringUiBinder& texts,
                              const scoring::GrowthTransitionInput& input,
                              const scoring::ScoringHooks& hooks)
{
    GrowthUiResult result;
    BindingReport& report = result.bind;
    result.transition =
        scoring::simulate_growth_transition(scoring::default_catalog(), input, hooks);
    report.events = result.transition.events;

    // p07 U16 WB_GameOver constructs WB_Choise with UseMoney=false and resolves
    // the right label through ResolveRetryButtonText(SYS_05BTN_TTL_000):
    // hide byte -> empty, nonempty override key -> override, else default.
    result.transition.choice.use_money = recovered::kGameOverChoiceUseMoney;
    const bool hide_retry = hide_retry_flag(input);
    const std::string default_retry_key = "SYS_05BTN_TTL_000";
    std::string right_key;
    if (hooks.resolve_retry_text) {
        right_key = std::string(hooks.resolve_retry_text(input.retry_text_override_key,
                                                         default_retry_key));
        if (hide_retry) {
            right_key.clear();
        }
    } else {
        right_key = recovered::resolve_retry_button_text(
            hide_retry, input.retry_text_override_key, default_retry_key);
    }
    result.transition.choice.retry_text_resolved = true;
    if (result.transition.choice.right_text_key != right_key) {
        result.transition.choice.right_text_key = right_key;
        if (right_key.empty()) {
            result.transition.choice.right_text_en.clear();
        } else {
            result.transition.choice.right_text_en =
                texts.resolve_key(right_key, scoring::localized_text(right_key));
            if (result.transition.choice.right_text_en.empty()) {
                result.transition.choice.right_text_en = right_key;
            }
        }
    }

    const scoring::ResultScreenLayout& layout = result.transition.layout;

    // Confirmed WB_GameOver Construct bytecode: bChallengeChoiceOnly collapses
    // VerticalBox_67 and SkipButton; otherwise both are Visible/Skip available.
    bind_vis(rt, report, "CanvasPanel_19/VerticalBox_67",
             layout.growth_controls_hidden ? Visibility::Collapsed : Visibility::Visible);
    bind_vis(rt, report, "CanvasPanel_19/SkipButton",
             layout.skip_button_available ? Visibility::Visible : Visibility::Collapsed);
    bind_text(rt, report, "CanvasPanel_19/SkipButton/SkipButton/LabelText",
              texts.resolve_key("SYS_05BTN_EVT_000", "Skip"));
    bind_gauge(rt, "CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge",
               result.transition.gauge_after, texts, layout.gauge_label_key, &report);

    const int rows =
        bind_status_rows(rt, ui_catalog, texts, result.transition.status_items, &report);
    result.status_rows = rows > 0 ? rows : 0;

    if (choice_rt != nullptr) {
        bind_choice_dialog(*choice_rt, texts, result.transition.choice, 10, &report);
    }

    result.ok = result.transition.ok && report.ok();
    return result;
}

EndingUiResult bind_ending(ui::ScreenRuntime& rt, const ScoringUiBinder& texts, int ending_id,
                           const scoring::ScoringCatalog& scoring_catalog)
{
    EndingUiResult result;
    BindingReport& report = result.bind;
    result.presentation = scoring::resolve_ending_presentation(scoring_catalog, ending_id);
    report.events = result.presentation.events;
    const scoring::EndingDef* ending = result.presentation.ending;
    if (ending == nullptr) {
        fail(report, "ending:" + std::to_string(ending_id));
        return result;
    }

    result.name_text = texts.resolve_key(ending->name_key, ending->name_en);
    result.heading_text = texts.resolve_key(ending->heading_key, ending->heading_en);
    const std::string voice_key = std::string(ending->name_key) + "_VOICE";
    result.voice_text = texts.resolve_key(voice_key, "");

    bind_text(rt, report, "RootCanvas/NameText", result.name_text);
    bind_vis(rt, report, "RootCanvas/CommonFrame/HeadingRoot", Visibility::Visible);
    bind_text(rt, report, "RootCanvas/CommonFrame/HeadingRoot/HeadingTextBlock",
              result.heading_text);
    // WB_Ending defaults pair HeadingText='BAD END' with HeadingSerifText =
    // ending-1 voice quote, so the serif block carries the voice line.
    bind_text(rt, report, "RootCanvas/CommonFrame/HeadingRoot/HeadingSerifTextBlock",
              result.voice_text);
    bind_text(rt, report, "RootCanvas/FullVoiceText", result.voice_text);

    const bool full = ending->layout == scoring::EndingLayout::Full;
    const Visibility normal_vis = full ? Visibility::Collapsed : Visibility::Visible;
    const Visibility full_vis = full ? Visibility::Visible : Visibility::Collapsed;
    bind_vis(rt, report, "RootCanvas/PictureSizeBox", normal_vis);
    bind_vis(rt, report, "RootCanvas/FullPictureScaleBox", full_vis);
    bind_vis(rt, report, "RootCanvas/FullVoiceBand", full_vis);
    bind_vis(rt, report, "RootCanvas/FullVoiceText", full_vis);
    bind_vis(rt, report, "RootCanvas/FullNameBand", full_vis);
    bind_vis(rt, report, "RootCanvas/NameText", Visibility::Visible);

    result.ok = report.ok();
    return result;
}

DeckBonusUiResult bind_deck_bonus(ui::ScreenRuntime& rt, const ScoringUiBinder& texts,
                                  const scoring::DeckBonusInputs& inputs,
                                  const scoring::ScoringHooks& hooks)
{
    DeckBonusUiResult result;
    BindingReport& report = result.bind;
    result.display = scoring::build_deck_bonus_display(inputs, hooks);
    // U09: OutBonusResult is recovered natively (CalcDrinkDeckBonus). The
    // scoring layer only resolves it when the legacy hook is provided, so fill
    // the recovered value while preserving hook/format override precedence.
    const bool scored_resolved = result.display.bonus_resolved;
    if (!scored_resolved) {
        const recovered::DeckBonusTotals totals = recovered::calc_drink_deck_bonus_aggregate(
            inputs.sum_alcohol, inputs.special_drink_count, inputs.same_alcohol_count);
        result.display.bonus_result = totals.bonus;
        result.display.bonus_resolved = true;
        if (hooks.format_signed_number) {
            result.display.bonus_text = hooks.format_signed_number(result.display.bonus_result);
        } else {
            result.display.bonus_text =
                recovered::make_signed_number_text(result.display.bonus_result);
        }
        // Mirror the g02 event trace for a resolved OutBonusResult.
        result.display.events.push_back(scoring::make_event(
            scoring::EventType::DeckBonusDisplayed, "g02.deck.challenge",
            result.display.bonus_result, 1, 0));
        result.display.events.push_back(scoring::make_event(
            scoring::EventType::DeckBonusDisplayed, "g02.number_format",
            result.display.bonus_result, 0, 0));
    } else if (!hooks.format_signed_number) {
        result.display.bonus_text =
            recovered::make_signed_number_text(result.display.bonus_result);
    } else if (result.display.bonus_text.empty()) {
        result.display.bonus_text = hooks.format_signed_number(result.display.bonus_result);
    }
    report.events = result.display.events;

    const std::string base = "CanvasPanel_54/Overlay_85/VerticalBox_26";
    bind_text(rt, report, base + "/Overlay_0/Text_Heading",
              texts.resolve_key(result.display.heading_key, result.display.heading_en));

    // g02 already formats the three lines ("<label> : <value>"); bind them
    // verbatim instead of re-formatting here.
    bind_text(rt, report, base + "/HorizontalBox_57/VerticalBox_74/TextBlock_Basic",
              result.display.basic_line);
    bind_text(rt, report, base + "/HorizontalBox_57/VerticalBox_74/TextBlock_Special",
              result.display.special_line);
    bind_text(rt, report, base + "/HorizontalBox_57/VerticalBox/TextBlock_SameAlcohol",
              result.display.same_alcohol_line);

    // U09: MakeSignedNumberText(OutBonusResult) overwrites the extracted CDO
    // "+28" placeholder; HorizontalBox_59 is shown with the signed bonus.
    const std::string coin_row = base + "/HorizontalBox_57/HorizontalBox_59";
    bind_vis(rt, report, coin_row, Visibility::Visible);
    bind_text(rt, report, coin_row + "/TextBlock_CoinBonus", result.display.bonus_text);

    result.ok = report.ok();
    return result;
}

bool bind_coin_state(ui::ScreenRuntime& rt, int current_coin, bool widget_visible,
                     std::string_view change_label, bool show_change, BindingReport* report)
{
    BindingReport local;
    bind_vis(rt, local, "Overlay_24",
             widget_visible ? Visibility::Visible : Visibility::Collapsed);
    bind_text(rt, local, "Overlay_24/Money_text", std::to_string(current_coin));
    bind_text(rt, local, "Overlay_24/Overlay_0/Money_text_ChangeValue",
              std::string(change_label));
    const bool show = widget_visible && show_change && !change_label.empty();
    bind_vis(rt, local, "Overlay_24/Overlay_0/Money_text_ChangeValue",
             show ? Visibility::Visible : Visibility::Collapsed);
    const bool ok = local.ok();
    if (report != nullptr) {
        merge_report(*report, local);
    }
    return ok;
}

CoinUiResult bind_coin_change(ui::ScreenRuntime& rt, int old_coin, int new_coin,
                              bool widget_visible, const scoring::ScoringHooks& hooks)
{
    CoinUiResult result;
    result.plan = scoring::plan_coin_change(old_coin, new_coin, widget_visible, hooks);
    // U12 recovered WB_Coin: IsLose is cur > goal, step = max(1,
    // (abs(goal-cur)+24)/25), timer 0.02 s, gain label "+{value}".
    const recovered::CoinAnimationConstants& coin_constants =
        recovered::coin_animation_constants();
    result.plan.is_lose = old_coin > new_coin;
    result.plan.step = recovered::wb_coin_step(old_coin, new_coin);
    result.plan.timer_interval_seconds = coin_constants.timer_interval_seconds;
    const std::int64_t diff64 =
        static_cast<std::int64_t>(new_coin) - static_cast<std::int64_t>(old_coin);
    result.plan.label_diff = static_cast<int>(
        std::clamp<std::int64_t>(diff64, -2147483647LL - 1, 2147483647LL));
    if (result.plan.widget_visible && !hooks.format_signed_number) {
        result.plan.change_label = recovered::make_signed_number_text(result.plan.label_diff);
    }
    result.bind.events = result.plan.events;
    bind_coin_state(rt, old_coin, result.plan.widget_visible, result.plan.change_label,
                    result.plan.play_show_change_value, &result.bind);
    result.ok = result.bind.ok();
    return result;
}

BoardScoreUiResult bind_board_score(ui::ScreenRuntime& rt, int previous, int current,
                                    int current_max, std::string_view name,
                                    const scoring::ScoringHooks& hooks)
{
    BoardScoreUiResult result;
    result.plan = scoring::plan_board_score_count(previous, current, hooks);
    // U13 fallback: CountUpPlayRate = CountUpLength * EndTime / Duration with
    // 1.0 when Duration is not positive. AlcoholUpdateEffectDuration's value
    // is unresolved (B_BOARD_DURATION), so Duration is treated as 0 here and
    // hooks.board_play_rate (or bind_board_score_timed) supplies a real rate.
    if (!result.plan.play_rate_resolved) {
        result.plan.play_rate = recovered::board_count_up_play_rate(
            static_cast<double>(result.plan.length), 1.0, 0.0);
    }
    result.bind.events = result.plan.events;
    bind_text(rt, result.bind, "Overlay_Score/VerticalBox/TextBlock_Name", std::string(name));
    bind_text(rt, result.bind, "Overlay_Score/VerticalBox/TextBlock_Score",
              std::to_string(current));
    bind_text(rt, result.bind, "Overlay_Score/VerticalBox/TextBlock_MAX",
              std::to_string(current_max));
    result.ok = result.bind.ok();
    return result;
}

BoardScoreUiResult bind_board_score_timed(ui::ScreenRuntime& rt, int previous, int current,
                                          int current_max, double end_time_seconds,
                                          double duration_seconds,
                                          std::string_view name,
                                          const scoring::ScoringHooks& hooks)
{
    BoardScoreUiResult result =
        bind_board_score(rt, previous, current, current_max, name, hooks);
    if (!hooks.board_play_rate) {
        result.plan.play_rate = recovered::board_count_up_play_rate(
            static_cast<double>(result.plan.length), end_time_seconds, duration_seconds);
        result.plan.play_rate_resolved = true;
    }
    return result;
}

bool set_board_score_value(ui::ScreenRuntime& rt, int value, BindingReport* report)
{
    BindingReport local;
    bind_text(rt, local, "Overlay_Score/VerticalBox/TextBlock_Score", std::to_string(value));
    const bool ok = local.ok();
    if (report != nullptr) {
        merge_report(*report, local);
    }
    return ok;
}

OverkillUiResult bind_overkill(const ScoringUiBinder& texts, int intoxication, int alcohol_max,
                               const scoring::ScoringHooks& hooks)
{
    OverkillUiResult result;
    result.evaluation.intoxication = intoxication;
    result.evaluation.alcohol_max = alcohol_max;
    result.evaluation.excess = recovered::get_excess_alcohol(true, intoxication, alcohol_max);
    result.evaluation.reference_margin = 10;
    result.evaluation.widget_text_key = recovered::kOverkillTextKey;
    // H9/U10 IsFamOverkill: excess >= max(1, rule margin) and player status
    // byte_0x120 == 0. Default rule margin 10; fam and status present.
    recovered::OverkillPredicateInput predicate;
    predicate.fam_component_present = true;
    predicate.fam_alcohol = intoxication;
    predicate.fam_alcohol_max = alcohol_max;
    predicate.player_status_present = true;
    predicate.player_status_byte_0x120 = 0;
    predicate.rule_present = true;
    predicate.overkill_margin = 10;
    const bool reference_overkill = recovered::is_fam_overkill(predicate);
    if (hooks.overkill_predicate) {
        result.evaluation.overkill =
            hooks.overkill_predicate(intoxication, alcohol_max, reference_overkill);
        result.evaluation.resolved = true;
    } else {
        result.evaluation.overkill = reference_overkill;
        result.evaluation.resolved = false;
    }
    result.evaluation.events.push_back(scoring::make_event(
        scoring::EventType::OverkillEvaluated, "g02.overkill", intoxication, alcohol_max,
        result.evaluation.excess));
    result.widget_text_key = std::string(result.evaluation.widget_text_key);
    result.widget_text = texts.resolve_key(result.widget_text_key, "Overkill Bonus");
    const ui::CatalogPackage* pkg = texts.catalog().find_package(screens::kOverkill);
    result.runtime_bindable = pkg != nullptr && pkg->widgets > 0;
    result.widget_layout = recovered::overkill_layout();
    const auto& children = recovered::overkill_children();
    for (std::size_t i = 0; i < children.size() && i < result.child_names.size(); ++i) {
        result.child_names[i] = children[i].name;
    }
    return result;
}

}  // namespace dg::scoring_ui

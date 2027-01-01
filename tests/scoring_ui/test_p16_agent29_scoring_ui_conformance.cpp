// p16 helper agent-29: conformance tests for the scoring_ui result-screen
// adapter (src/scoring_ui/scoring_ui.{h,cpp}) and differential parity between
// the recovered result-UI module (scoring_ui::recovered) and the recovered
// scoring runtime (gameplay::scoring::recovered).
//
// Covers:
//   * ScoringUiBinder text resolution from real extracted localization tables
//     with missing keys failing visibly (empty result, no invented English).
//   * Status row category key resolution versus raw g02 parameter identity.
//   * Choice dialog hide_retry_button / UseMoney=false / coin gating contract.
//   * Overkill recovered predicate + resolved=true default and hook path.
//   * Deck bonus recovered CalcDrinkDeckBonus aggregate + signed text + hooks.
//   * WB_Coin recovered step/label/timer + animator + signed number parity.
//   * Board score CountUpPlayRate U13 default/timed/hook behavior.
//   * Result event-script plan coverage, including individual END scripts.
//   * Difficulty/ending bindings resolving every text from real tables.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/data/json.h"
#include "gameplay/scoring.h"
#include "gameplay/scoring_recovered.h"
#include "scoring_ui/recovered_result_composition.h"
#include "scoring_ui/scoring_ui.h"
#include "ui/runtime/ui_screen_runtime.h"

#include "../gameplay/gameplay_test_runner.h"

namespace {

namespace scoring = dg::gameplay::scoring;
namespace rec_g = dg::gameplay::scoring::recovered;
namespace rec = dg::scoring_ui::recovered;
namespace sui = dg::scoring_ui;
namespace ui = dg::ui;
using dg::gameplay::data::JsonValue;

ui::WidgetCatalog& cat()
{
    static ui::WidgetCatalog catalog;
    static bool attempted = false;
    static std::string error;
    if (!attempted) {
        attempted = true;
        if (!catalog.load_repo(std::string(DG_SCORING_UI_REPO_ROOT), &error)) {
            std::fprintf(stderr, "WidgetCatalog::load_repo failed: %s\n", error.c_str());
        }
    }
    return catalog;
}

bool load(ui::ScreenRuntime& rt, const char* asset, const std::string& lang = "en")
{
    ui::InstantiateOptions options;
    options.language = lang;
    std::string error;
    const bool ok = rt.load_extracted(cat(), asset, options, &error);
    if (!ok) {
        std::fprintf(stderr, "load_extracted(%s) failed: %s\n", asset, error.c_str());
    }
    rt.set_viewport(960.0f, 540.0f);
    return ok;
}

std::string text_of(const ui::ScreenRuntime& rt, const std::string& path)
{
    const int idx = rt.find_node(path);
    if (idx < 0) {
        dg::test::report_failure(__FILE__, __LINE__, "missing node " + path);
        return std::string();
    }
    return rt.node_text(idx);
}

void expect_text(ui::ScreenRuntime& rt, const std::string& path, const std::string& expected)
{
    const std::string got = text_of(rt, path);
    if (got != expected) {
        dg::test::report_failure(__FILE__, __LINE__,
                                 path + ": got '" + got + "' expected '" + expected + "'");
    }
}

void expect_visibility(ui::ScreenRuntime& rt, const std::string& path, ui::Visibility expected)
{
    const int idx = rt.find_node(path);
    if (idx < 0) {
        dg::test::report_failure(__FILE__, __LINE__, "missing node " + path);
        return;
    }
    if (rt.node_visibility(idx) != expected) {
        dg::test::report_failure(__FILE__, __LINE__, path + ": unexpected visibility");
    }
}

void expect_arranged(ui::ScreenRuntime& rt, const std::string& path, bool expected)
{
    const int idx = rt.find_node(path);
    if (idx < 0) {
        dg::test::report_failure(__FILE__, __LINE__, "missing node " + path);
        return;
    }
    if (rt.is_arranged(idx) != expected) {
        dg::test::report_failure(__FILE__, __LINE__, path + ": unexpected arranged state");
    }
}

// ---------------------------------------------------------------------------

DG_TEST(p16_agent29_resolve_key_real_tables_and_missing_keys_fail_visible)
{
    DG_CHECK(cat().loaded());
    sui::ScoringUiBinder binder(cat());
    DG_CHECK(binder.ending_table_loaded());
    DG_CHECK(binder.ending_table_error().empty());

    const char* ui_keys[] = {
        "SYS_SELECT_DIFFICULTY",
        "SYS_SELECT_DIFFICULTY_01_TITLE",
        "SYS_SELECT_DIFFICULTY_02_TITLE",
        "SYS_SELECT_DIFFICULTY_01_TEXT",
        "SYS_SELECT_DIFFICULTY_02_TEXT",
        "SYS_05BTN_MNU_015",
        "SYS_05BTN_MNU_020",
        "SYS_05BTN_MNU_021",
        "SYS_05BTN_MNU_022",
        "SYS_05BTN_MNU_023",
        "SYS_05BTN_SET_051",
        "SYS_05BTN_SET_052",
        "SYS_05BTN_EVT_000",
        "SYS_05BTN_TTL_000",
        "SYS_05BTN_END_000",
        "SYS_05BTN_END_010",
        "SYS_05BTN_END_020",
        "SYS_05BTN_ING_010",
        "SYS_05BTN_ING_011",
        "SYS_05BTN_ING_012",
        "SYS_05BTN_ING_013",
        "SYS_05BTN_ING_070",
    };
    for (const char* key : ui_keys) {
        const std::string expected = cat().localization().resolve("UI", key, "en");
        DG_CHECK(!expected.empty());
        DG_CHECK_EQ(binder.resolve_key(key), expected);
    }

    // Spot checks against the extracted UI table text.
    DG_CHECK_EQ(binder.resolve_key("SYS_SELECT_DIFFICULTY"), std::string("Difficulty"));
    DG_CHECK_EQ(binder.resolve_key("SYS_SELECT_DIFFICULTY_01_TITLE"), std::string("[Straight]"));
    DG_CHECK_EQ(binder.resolve_key("SYS_SELECT_DIFFICULTY_02_TITLE"), std::string("[Strong]"));
    DG_CHECK_EQ(binder.resolve_key("SYS_05BTN_SET_051"), std::string("Confirm"));
    DG_CHECK_EQ(binder.resolve_key("SYS_05BTN_SET_052"), std::string("Back"));
    DG_CHECK_EQ(binder.resolve_key("SYS_05BTN_EVT_000"), std::string("Skip"));
    DG_CHECK_EQ(binder.resolve_key("SYS_05BTN_TTL_000"), std::string("New Game"));
    DG_CHECK_EQ(binder.resolve_key("SYS_05BTN_END_010"), std::string("Retry"));
    DG_CHECK_EQ(binder.resolve_key("SYS_05BTN_END_020"), std::string("Continue"));
    DG_CHECK_EQ(binder.resolve_key("SYS_05BTN_ING_070"), std::string("Overkill Bonus"));

    // Every ending name, heading and voice key resolves from the real tables.
    const scoring::ScoringCatalog& catalog = scoring::default_catalog();
    DG_CHECK_EQ(catalog.endings.size(), static_cast<std::size_t>(11));
    for (const scoring::EndingDef& ending : catalog.endings) {
        DG_CHECK_EQ(binder.resolve_key(ending.name_key), std::string(ending.name_en));
        DG_CHECK_EQ(binder.resolve_key(ending.heading_key), std::string(ending.heading_en));
        const std::string voice_key = std::string(ending.name_key) + "_VOICE";
        DG_CHECK(!binder.resolve_key(voice_key).empty());
    }

    // Missing keys resolve empty (no invented English text).
    DG_CHECK(binder.resolve_key("SYS_DOES_NOT_EXIST_AGENT29").empty());
    DG_CHECK(binder.resolve_key("Difficulty").empty());
    DG_CHECK(binder.resolve_key("Confirm").empty());
    DG_CHECK(binder.resolve_key("LP").empty());
    DG_CHECK(binder.resolve_key("").empty());

    // Japanese resolution comes from the same extracted tables.
    sui::ScoringUiBinder binder_ja(cat(), "ja");
    DG_CHECK_EQ(binder_ja.resolve_key("SYS_SELECT_DIFFICULTY"), std::string("難易度"));
    DG_CHECK_EQ(binder_ja.resolve_key("SYS_05BTN_SET_051"), std::string("決定"));
    DG_CHECK_EQ(binder_ja.resolve_key("END_000_VOICE"), std::string("「これで永遠に一緒だね？」"));
}

DG_TEST(p16_agent29_difficulty_and_ending_bindings_use_real_tables)
{
    ui::ScreenRuntime rt;
    DG_CHECK(load(rt, sui::screens::kDifficultySelect));
    sui::ScoringUiBinder binder(cat());

    const auto normal = sui::bind_difficulty_select(rt, binder, 0);
    DG_CHECK(normal.ok);
    DG_CHECK_EQ(normal.bind.missing, 0);
    const std::string common = "Root/PanelOverlay/WB_Common_Frame";
    expect_text(rt, common + "/HeadingRoot/HeadingTextBlock", "Difficulty");
    expect_text(rt,
                "Root/PanelOverlay/Content/Body/RightPanel/Card_Normal/Overlay_Root/CardContent/"
                "CardBody/Header/BandRoot/Text_Title",
                "[Straight]");
    expect_text(rt,
                "Root/PanelOverlay/Content/Body/RightPanel/Card_Hard/Overlay_Root/CardContent/"
                "CardBody/Header/BandRoot/Text_Title",
                "[Strong]");
    expect_text(rt,
                "Root/PanelOverlay/Content/Body/RightPanel/Card_Normal/Overlay_Root/CardContent/"
                "CardBody/Text_Description",
                binder.resolve_key("SYS_SELECT_DIFFICULTY_01_TEXT"));
    expect_text(rt,
                "Root/PanelOverlay/Content/Body/RightPanel/Card_Hard/Overlay_Root/CardContent/"
                "CardBody/Text_Description",
                binder.resolve_key("SYS_SELECT_DIFFICULTY_02_TEXT"));
    const std::string left = "Root/PanelOverlay/Content/Body/LeftPanel";
    expect_text(rt, left + "/Row_AlcoholMax/Row_AlcoholMax_Size/Row_AlcoholMax_Box/Label_AlcoholMax",
                "Max Intoxication");
    expect_text(rt, left + "/Row_LP/Row_LP_Size/Row_LP_Box/Label_LP",
                "Lives (number of candles)");
    expect_text(rt, left + "/Row_InitialHandCount/Row_InitialHandCount_Size/"
                       "Row_InitialHandCount_Box/Label_InitialHandCount",
                "Starting Hand Size");
    expect_text(rt, left + "/Row_HandLimit/Row_HandLimit_Size/Row_HandLimit_Box/Label_HandLimit",
                "Max Hand Size");
    expect_text(rt, "Root/PanelOverlay/Content/FooterOverlay/YesButton/NavButton/NavText",
                "Confirm");
    expect_text(rt, "Root/PanelOverlay/Content/FooterOverlay/NoButton/NavButton/NavText", "Back");

    const auto hard = sui::bind_difficulty_select(rt, binder, 1);
    DG_CHECK(hard.ok);
    DG_CHECK(hard.difficulty == scoring::Difficulty::Hard);
    DG_CHECK(hard.selected_card == 1);

    // All 11 endings bind with non-empty name/heading/voice text.
    ui::ScreenRuntime ert;
    DG_CHECK(load(ert, sui::screens::kEnding));
    const scoring::ScoringCatalog& scoring_catalog = scoring::default_catalog();
    for (int id = 1; id <= 11; ++id) {
        const auto res = sui::bind_ending(ert, binder, id, scoring_catalog);
        DG_CHECK(res.ok);
        DG_CHECK_EQ(res.bind.missing, 0);
        DG_CHECK(res.presentation.ending != nullptr);
        const scoring::EndingDef* ending = scoring_catalog.find_ending(id);
        DG_CHECK(ending != nullptr);
        if (ending == nullptr) {
            continue;
        }
        DG_CHECK_EQ(res.name_text, std::string(ending->name_en));
        DG_CHECK_EQ(res.heading_text, std::string(ending->heading_en));
        DG_CHECK(!res.name_text.empty());
        DG_CHECK(!res.heading_text.empty());
        DG_CHECK(!res.voice_text.empty());
        expect_text(ert, "RootCanvas/NameText", res.name_text);
        expect_text(ert, "RootCanvas/CommonFrame/HeadingRoot/HeadingTextBlock",
                    res.heading_text);
        expect_text(ert, "RootCanvas/CommonFrame/HeadingRoot/HeadingSerifTextBlock",
                    res.voice_text);
    }
}

DG_TEST(p16_agent29_status_rows_resolve_keys_and_keep_raw_identity)
{
    ui::ScreenRuntime rt;
    DG_CHECK(load(rt, sui::screens::kGameOver));
    sui::ScoringUiBinder binder(cat());

    const std::vector<scoring::StatusUpItem> items = {
        {"LP", 5, 5, false, false},
        {"SYS_05BTN_MNU_020", 2, 4, true, true},
        {"TrickCount", 0, 1, true, true},
        {"SYS_05BTN_MNU_021", 3, 4, true, true},
    };
    sui::BindingReport report;
    DG_CHECK_EQ(sui::bind_status_rows(rt, cat(), binder, items, &report), 4);
    DG_CHECK(report.ok());
    const std::string parent = "CanvasPanel_19/VerticalBox_67/VerticalBox_StatusUpRoot";
    const auto row = [&parent](int i, const char* leaf) {
        return parent + "/Row_" + std::to_string(i) + "/" + leaf;
    };
    expect_text(rt, row(0, "HorizontalBox_22/Text_Category"), "LP");
    expect_text(rt, row(1, "HorizontalBox_22/Text_Category"), "Max Intoxication");
    expect_text(rt, row(2, "HorizontalBox_22/Text_Category"), "TrickCount");
    expect_text(rt, row(3, "HorizontalBox_22/Text_Category"), "Lives (number of candles)");
    expect_visibility(rt, row(0, "HorizontalBox_22/SizeBox_1/Overlay_0/Text_New"),
                      ui::Visibility::Hidden);
    expect_visibility(rt, row(1, "HorizontalBox_22/SizeBox_1/Overlay_0/Text_New"),
                      ui::Visibility::Visible);
    expect_text(rt, row(1, "HorizontalBox_22/SizeBox_1/Overlay_0/Text_Old"), "2");
    expect_text(rt, row(1, "HorizontalBox_22/SizeBox_1/Overlay_0/Text_New"), "4");
}

DG_TEST(p16_agent29_choice_dialog_hide_retry_and_coin_gating)
{
    ui::ScreenRuntime choice;
    DG_CHECK(load(choice, sui::screens::kChoice));
    sui::ScoringUiBinder binder(cat());

    const std::string left_sw =
        "CanvasPanel_12/Root_Hand_Left/Root_Hand_Left_text/WidgetSwitcher_Text_Left";
    const std::string left_coin = left_sw + "/Overlay_165/SizeBox_0/VerticalBox_0";
    const std::string right_sw =
        "CanvasPanel_12/Root_Hand_Right/Root_Hand_text_Right/WidgetSwitcher_Text_Right";
    const std::string right_coin =
        right_sw + "/Overlay_UseCoin_Right/SizeBox_UseCoin_Right/VerticalBox_UseCoin_Right";
    const std::string right_plain = right_sw + "/FitSize_Right/FitScale_Right/TextBox_Right";

    scoring::ChoiceDialogModel hidden;
    hidden.left_text_key = "SYS_05BTN_END_010";
    hidden.right_text_key = "SYS_05BTN_TTL_000";
    hidden.use_money = false;
    hidden.hide_retry_button = true;
    DG_CHECK(sui::bind_choice_dialog(choice, binder, hidden, 25));
    expect_text(choice, right_plain, "");
    expect_text(choice, right_coin + "/TextBox_UseCoin_Right_00", "");
    expect_text(choice, left_sw + "/TextBox_Left", "Retry");
    expect_text(choice, left_coin + "/HorizontalBox_0/TextBox_UseCoin_Left_01", "25");
    expect_arranged(choice, left_sw + "/TextBox_Left", true);
    expect_arranged(choice, left_sw + "/Overlay_165", false);
    expect_arranged(choice, right_sw + "/FitSize_Right", true);
    expect_arranged(choice, right_sw + "/Overlay_UseCoin_Right", false);

    // Coin gating contract: disable only when use_money and coin < count; no
    // coin deduction.
    const rec::ChoiceGating short_funds = rec::evaluate_choice_gating(5, true, 10);
    DG_CHECK(short_funds.use_money);
    DG_CHECK_EQ(short_funds.use_money_count, 10);
    DG_CHECK(short_funds.right_button_disabled);
    DG_CHECK(!short_funds.deducts_coin);
    const rec::ChoiceGating exact_funds = rec::evaluate_choice_gating(10, true, 10);
    DG_CHECK(!exact_funds.right_button_disabled);
    const rec::ChoiceGating game_over_gating = rec::evaluate_choice_gating(0, false, 10);
    DG_CHECK(!game_over_gating.right_button_disabled);
    DG_CHECK(!game_over_gating.deducts_coin);

    // use_money = true selects the coin branch switcher index (1).
    scoring::ChoiceDialogModel coin = hidden;
    coin.hide_retry_button = false;
    coin.use_money = true;
    coin.left_text_key = "SYS_05BTN_END_000";
    coin.right_text_key = "SYS_05BTN_TTL_000";
    DG_CHECK(sui::bind_choice_dialog(choice, binder, coin, 10));
    expect_text(choice, right_plain, "New Game");
    expect_text(choice, left_sw + "/TextBox_Left", "Title Screen");
    expect_arranged(choice, left_sw + "/TextBox_Left", false);
    expect_arranged(choice, left_sw + "/Overlay_165", true);
    expect_arranged(choice, right_sw + "/FitSize_Right", false);
    expect_arranged(choice, right_sw + "/Overlay_UseCoin_Right", true);

    // GrowthTransitionInput.hide_retry_button hides the right label and keeps
    // UseMoney=false through bind_game_over.
    ui::ScreenRuntime go;
    ui::ScreenRuntime go_choice;
    DG_CHECK(load(go, sui::screens::kGameOver));
    DG_CHECK(load(go_choice, sui::screens::kChoice));
    scoring::GrowthTransitionInput input;
    input.run_alcohol_consumed = 0;
    input.hide_retry_button = true;
    const auto res = sui::bind_game_over(go, &go_choice, cat(), binder, input);
    DG_CHECK(res.ok);
    DG_CHECK(res.transition.choice.hide_retry_button);
    DG_CHECK(res.transition.choice.right_text_key.empty());
    DG_CHECK(res.transition.choice.right_text_en.empty());
    DG_CHECK(res.transition.choice.retry_text_resolved);
    DG_CHECK(!res.transition.choice.use_money);
    expect_text(go_choice, right_plain, "");
    expect_text(go_choice, left_sw + "/TextBox_Left", "Title Screen");
    expect_arranged(go_choice, left_sw + "/TextBox_Left", true);
    expect_arranged(go_choice, right_sw + "/FitSize_Right", true);

    // resolve_retry_text hook returning an override key resolves real text.
    scoring::ScoringHooks hooks;
    hooks.resolve_retry_text = [](std::string_view, std::string_view) -> std::string_view {
        return "SYS_05BTN_END_010";
    };
    scoring::GrowthTransitionInput hooked;
    hooked.run_alcohol_consumed = 0;
    hooked.retry_text_override_key = "IGNORED_BY_HOOK";
    const auto res_hook = sui::bind_game_over(go, &go_choice, cat(), binder, hooked, hooks);
    DG_CHECK(res_hook.ok);
    DG_CHECK_EQ(res_hook.transition.choice.right_text_key, std::string("SYS_05BTN_END_010"));
    DG_CHECK_EQ(res_hook.transition.choice.right_text_en, std::string("Retry"));
    expect_text(go_choice, right_plain, "Retry");

    // Hook key is cleared when the hide byte is set.
    hooked.hide_retry_button = true;
    const auto res_hook_hidden =
        sui::bind_game_over(go, &go_choice, cat(), binder, hooked, hooks);
    DG_CHECK(res_hook_hidden.ok);
    DG_CHECK(res_hook_hidden.transition.choice.right_text_key.empty());
    expect_text(go_choice, right_plain, "");
}

DG_TEST(p16_agent29_overkill_recovered_predicate_and_resolved)
{
    sui::ScoringUiBinder binder(cat());
    struct Case {
        int intoxication;
        int alcohol_max;
    };
    const Case cases[] = {
        {120, 100}, {110, 100}, {109, 100}, {100, 100}, {90, 100},
        {0, 0}, {-5, 10}, {std::numeric_limits<int>::max(),
                           std::numeric_limits<int>::min()},
    };
    int overkill_count = 0;
    for (const Case& c : cases) {
        rec::OverkillPredicateInput predicate;
        predicate.fam_alcohol = c.intoxication;
        predicate.fam_alcohol_max = c.alcohol_max;
        predicate.overkill_margin = 10;
        const int excess = rec::get_excess_alcohol(true, c.intoxication, c.alcohol_max);
        const bool expected_overkill = rec::is_fam_overkill(predicate);
        if (expected_overkill) {
            ++overkill_count;
        }

        const auto res = sui::bind_overkill(binder, c.intoxication, c.alcohol_max);
        DG_CHECK_EQ(res.evaluation.excess, excess);
        DG_CHECK_EQ(res.evaluation.overkill, expected_overkill);
        DG_CHECK(res.evaluation.resolved);
        DG_CHECK_EQ(res.evaluation.reference_margin, 10);
        DG_CHECK_EQ(res.evaluation.widget_text_key, std::string_view("SYS_05BTN_ING_070"));
        DG_CHECK_EQ(res.widget_text_key, std::string("SYS_05BTN_ING_070"));
        DG_CHECK_EQ(res.widget_text, std::string("Overkill Bonus"));
        DG_CHECK(!res.runtime_bindable);
        DG_CHECK(res.native_composition);
        DG_CHECK_EQ(res.evaluation.events.size(), static_cast<std::size_t>(1));
        DG_CHECK(res.evaluation.events[0].type == scoring::EventType::OverkillEvaluated);
        DG_CHECK_EQ(res.evaluation.events[0].rule_id, std::string_view("g02.overkill"));

        // Differential parity against gameplay::scoring::recovered.
        JsonValue::Object fam_fields;
        fam_fields["alcohol"] = JsonValue::make_number(static_cast<double>(c.intoxication));
        fam_fields["alcohol_max"] =
            JsonValue::make_number(static_cast<double>(c.alcohol_max));
        const JsonValue fam = JsonValue::make_object(std::move(fam_fields));
        JsonValue::Object status_fields;
        status_fields["byte_0x120"] = JsonValue::make_number(0.0);
        const JsonValue status = JsonValue::make_object(std::move(status_fields));
        const rec_g::Rule rule;
        DG_CHECK_EQ(rec_g::get_excess_alcohol(&fam), static_cast<long long>(excess));
        DG_CHECK_EQ(rec_g::is_fam_overkill(&fam, &status, &rule), expected_overkill);
    }
    DG_CHECK(overkill_count >= 2);

    // Hook override reports resolved=true and receives the recovered reference.
    bool seen_reference = false;
    scoring::ScoringHooks hooks;
    hooks.overkill_predicate = [&seen_reference](int, int, bool reference) {
        seen_reference = reference;
        return !reference;
    };
    const auto equal = sui::bind_overkill(binder, 120, 100, hooks);
    DG_CHECK(seen_reference);
    DG_CHECK(!equal.evaluation.overkill);
    DG_CHECK(equal.evaluation.resolved);
    DG_CHECK_EQ(equal.evaluation.excess, 20);
}

DG_TEST(p16_agent29_deck_bonus_recovered_aggregate_and_hooks)
{
    ui::ScreenRuntime rt;
    DG_CHECK(load(rt, sui::screens::kDeckBonus));
    sui::ScoringUiBinder binder(cat());
    const std::string base = "CanvasPanel_54/Overlay_85/VerticalBox_26";

    struct Case {
        int sum_alcohol;
        int special_drink_count;
        int same_alcohol_count;
    };
    const Case cases[] = {
        {10, 2, 3}, {10, 2, 2}, {10, 2, 1}, {10, 2, 0}, {0, 0, 0},
        {-5, 0, 0}, {10, 2, 4}, {1073741820, 10, 3},
    };
    for (const Case& c : cases) {
        scoring::DeckBonusInputs inputs;
        inputs.sum_alcohol = c.sum_alcohol;
        inputs.special_drink_count = c.special_drink_count;
        inputs.same_alcohol_count = c.same_alcohol_count;
        const rec::DeckBonusTotals totals = rec::calc_drink_deck_bonus_aggregate(
            c.sum_alcohol, c.special_drink_count, c.same_alcohol_count);
        const auto res = sui::bind_deck_bonus(rt, binder, inputs);
        DG_CHECK(res.ok);
        DG_CHECK_EQ(res.bind.missing, 0);
        DG_CHECK(res.display.bonus_resolved);
        DG_CHECK_EQ(res.display.bonus_result, totals.bonus);
        DG_CHECK_EQ(res.display.bonus_text, rec::make_signed_number_text(totals.bonus));
        expect_visibility(rt, base + "/HorizontalBox_57/HorizontalBox_59", ui::Visibility::Visible);
        expect_text(rt, base + "/HorizontalBox_57/HorizontalBox_59/TextBlock_CoinBonus",
                    res.display.bonus_text);
        expect_text(rt, base + "/HorizontalBox_57/VerticalBox_74/TextBlock_Basic",
                    res.display.basic_line);
        expect_text(rt, base + "/HorizontalBox_57/VerticalBox_74/TextBlock_Special",
                    res.display.special_line);
        expect_text(rt, base + "/HorizontalBox_57/VerticalBox/TextBlock_SameAlcohol",
                    res.display.same_alcohol_line);
        int challenge_events = 0;
        int format_events = 0;
        for (const scoring::ScoringEvent& ev : res.display.events) {
            if (ev.rule_id == "g02.deck.challenge") {
                ++challenge_events;
                DG_CHECK_EQ(ev.a, totals.bonus);
            }
            if (ev.rule_id == "g02.number_format") {
                ++format_events;
                DG_CHECK_EQ(ev.a, totals.bonus);
            }
        }
        DG_CHECK_EQ(challenge_events, 1);
        DG_CHECK_EQ(format_events, 1);
    }

    // Component-list form of CalcDrinkDeckBonus agrees with the aggregate form.
    const std::vector<std::optional<rec::DeckDrinkComponent>> components = {
        rec::DeckDrinkComponent{10, false},
        rec::DeckDrinkComponent{10, false},
        rec::DeckDrinkComponent{10, true},
        rec::DeckDrinkComponent{20, false},
        rec::DeckDrinkComponent{30, true},
        std::nullopt,
    };
    const rec::DeckBonusTotals from_components = rec::calc_drink_deck_bonus(components);
    const rec::DeckBonusTotals from_aggregate = rec::calc_drink_deck_bonus_aggregate(
        from_components.sum_alcohol, from_components.special_count,
        from_components.same_alcohol_count);
    DG_CHECK_EQ(from_components.sum_alcohol, 80);
    DG_CHECK_EQ(from_components.special_count, 2);
    DG_CHECK_EQ(from_components.same_alcohol_count, 3);
    DG_CHECK_EQ(from_components.bonus, 180);
    DG_CHECK_EQ(from_aggregate.bonus, from_components.bonus);

    // Hook overrides keep precedence: deck_bonus_result + format_signed_number.
    scoring::DeckBonusInputs inputs;
    inputs.sum_alcohol = 10;
    inputs.special_drink_count = 2;
    inputs.same_alcohol_count = 3;
    scoring::ScoringHooks hooks;
    hooks.deck_bonus_result = [](const scoring::DeckBonusInputs& in) {
        return in.sum_alcohol + 18;
    };
    const auto resolved = sui::bind_deck_bonus(rt, binder, inputs, hooks);
    DG_CHECK(resolved.ok);
    DG_CHECK(resolved.display.bonus_resolved);
    DG_CHECK_EQ(resolved.display.bonus_result, 28);
    DG_CHECK_EQ(resolved.display.bonus_text, std::string("+28"));

    scoring::ScoringHooks alt;
    alt.deck_bonus_result = hooks.deck_bonus_result;
    alt.format_signed_number = [](int value) { return "BONUS=" + std::to_string(value); };
    const auto formatted = sui::bind_deck_bonus(rt, binder, inputs, alt);
    DG_CHECK(formatted.ok);
    DG_CHECK_EQ(formatted.display.bonus_text, std::string("BONUS=28"));
    expect_text(rt, base + "/HorizontalBox_57/HorizontalBox_59/TextBlock_CoinBonus",
                "BONUS=28");

    scoring::ScoringHooks format_only;
    format_only.format_signed_number = [](int value) { return "BONUS=" + std::to_string(value); };
    const auto formatted_recovered = sui::bind_deck_bonus(rt, binder, inputs, format_only);
    DG_CHECK(formatted_recovered.ok);
    DG_CHECK_EQ(formatted_recovered.display.bonus_result, 40);
    DG_CHECK_EQ(formatted_recovered.display.bonus_text, std::string("BONUS=40"));
}

DG_TEST(p16_agent29_recovered_differential_parity)
{
    // U18 signed number text.
    const int signed_values[] = {
        0, 1, -1, 9, 10, -10, 99, 999, 1000, -1000, 1234, -1234, 999999,
        std::numeric_limits<int>::max(), std::numeric_limits<int>::min(),
    };
    for (int value : signed_values) {
        DG_CHECK_EQ(rec::make_signed_number_text(value, false),
                    rec_g::make_signed_number_text(value, false));
        DG_CHECK_EQ(rec::make_signed_number_text(value, true),
                    rec_g::make_signed_number_text(value, true));
    }
    DG_CHECK_EQ(rec::make_signed_number_text(0), std::string("+0"));
    DG_CHECK_EQ(rec::make_signed_number_text(1234), std::string("+1,234"));
    DG_CHECK_EQ(rec::make_signed_number_text(1000), std::string("+1,000"));
    DG_CHECK_EQ(rec::make_signed_number_text(-1234), std::string("-1,234"));
    DG_CHECK_EQ(rec::make_signed_number_text(std::numeric_limits<int>::min()),
                std::string("-2,147,483,648"));

    // U12 WB_Coin step/tick.
    struct Pair {
        int current;
        int goal;
    };
    const Pair pairs[] = {
        {100, 150}, {150, 80}, {0, 0}, {0, 25}, {0, 26}, {10, -10}, {-40, 60},
        {1000000000, -1000000000},
    };
    for (const Pair& p : pairs) {
        const int step = rec::wb_coin_step(p.current, p.goal);
        DG_CHECK_EQ(step, static_cast<int>(rec_g::wb_coin_step(p.current, p.goal)));
        DG_CHECK_EQ(rec::wb_coin_tick(p.current, p.goal),
                    static_cast<int>(rec_g::wb_coin_tick(p.current, p.goal)));
        const int64_t lo = static_cast<int64_t>(p.current) - step;
        const int64_t hi = static_cast<int64_t>(p.current) + step;
        const int64_t clamped = std::max(lo, std::min<int64_t>(p.goal, hi));
        DG_CHECK_EQ(rec::wb_coin_tick(p.current, p.goal), static_cast<int>(clamped));
    }
    DG_CHECK_EQ(rec::wb_coin_step(100, 150), 2);
    DG_CHECK_EQ(rec::wb_coin_step(150, 80), 3);
    DG_CHECK_EQ(rec::wb_coin_step(0, 0), 1);
    DG_CHECK_EQ(rec::wb_coin_step(0, 25), 1);
    DG_CHECK_EQ(rec::wb_coin_step(0, 26), 2);

    // U16 retry button text + level-up-only flag helpers.
    const std::string def = "SYS_05BTN_TTL_000";
    for (const char* override_key : {"", "SYS_05BTN_END_020"}) {
        for (bool hide : {false, true}) {
            const std::string override_text(override_key);
            const std::string* override_ptr = override_text.empty() ? nullptr : &override_text;
            DG_CHECK_EQ(rec::resolve_retry_button_text(hide, override_text, def),
                        rec_g::resolve_retry_button_text(hide, override_ptr, def));
        }
    }
    for (uint32_t word : {0u, 1u, 0xffu, 0x100u, 0x12345678u}) {
        DG_CHECK_EQ(rec::is_level_up_only(word), rec_g::is_level_up_only(word));
        DG_CHECK_EQ(rec::set_level_up_only(word, true),
                    static_cast<uint32_t>(rec_g::set_level_up_only(word, true)));
        DG_CHECK_EQ(rec::set_level_up_only(word, false),
                    static_cast<uint32_t>(rec_g::set_level_up_only(word, false)));
    }

    // U09 deck bonus differential (components form).
    JsonValue::Array components;
    for (int alcohol : {10, 10, 20}) {
        JsonValue::Object comp;
        comp["alcohol"] = JsonValue::make_number(static_cast<double>(alcohol));
        comp["is_special"] = JsonValue::make_number(alcohol == 10 ? 1.0 : 0.0);
        components.push_back(JsonValue::make_object(std::move(comp)));
    }
    const JsonValue components_json = JsonValue::make_array(std::move(components));
    const rec_g::DrinkDeckBonus g_deck =
        rec_g::calc_drink_deck_bonus(components_json, 1.0, 1.0);
    const rec::DeckBonusTotals ui_deck =
        rec::calc_drink_deck_bonus_aggregate(static_cast<int>(g_deck.sum_alcohol),
                                             static_cast<int>(g_deck.special_count),
                                             static_cast<int>(g_deck.same_alcohol_count));
    DG_CHECK_EQ(ui_deck.bonus, static_cast<int>(g_deck.bonus));
    DG_CHECK_EQ(g_deck.sum_alcohol, 40LL);
    DG_CHECK_EQ(g_deck.special_count, 2LL);
    DG_CHECK_EQ(g_deck.same_alcohol_count, 2LL);
    DG_CHECK_EQ(g_deck.bonus, 75LL);
}

DG_TEST(p16_agent29_coin_widget_recovered_plan_and_animator)
{
    ui::ScreenRuntime rt;
    DG_CHECK(load(rt, sui::screens::kCoin));
    sui::ScoringUiBinder binder(cat());

    struct Pair {
        int current;
        int goal;
    };
    const Pair pairs[] = {
        {100, 150}, {150, 80}, {0, 0}, {-40, 60}, {10, 10},
        {1000000000, -1000000000},
    };
    for (const Pair& p : pairs) {
        const auto res = sui::bind_coin_change(rt, p.current, p.goal, true);
        DG_CHECK(res.ok);
        DG_CHECK_EQ(res.bind.missing, 0);
        DG_CHECK_EQ(res.plan.old_coin, p.current);
        DG_CHECK_EQ(res.plan.new_coin, p.goal);
        DG_CHECK_EQ(res.plan.is_lose, p.current > p.goal);
        DG_CHECK_EQ(res.plan.step, rec::wb_coin_step(p.current, p.goal));
        DG_CHECK_NEAR(res.plan.timer_interval_seconds, 0.02, 1e-12);
        const int64_t diff64 = static_cast<int64_t>(p.goal) - static_cast<int64_t>(p.current);
        const int expected_diff =
            static_cast<int>(std::clamp<int64_t>(diff64, -2147483647LL - 1, 2147483647LL));
        DG_CHECK_EQ(res.plan.label_diff, expected_diff);
        DG_CHECK_EQ(res.plan.change_label, rec::make_signed_number_text(expected_diff));
        DG_CHECK(res.plan.plays_gain_coins_se == (p.current <= p.goal));
        DG_CHECK(res.plan.plays_lose_coins_se == (p.current > p.goal));
        expect_visibility(rt, "Overlay_24", ui::Visibility::Visible);
        expect_text(rt, "Overlay_24/Money_text", std::to_string(p.current));
        expect_text(rt, "Overlay_24/Overlay_0/Money_text_ChangeValue", res.plan.change_label);
        expect_visibility(rt, "Overlay_24/Overlay_0/Money_text_ChangeValue",
                          ui::Visibility::Visible);
    }

    // Hidden widget collapses root and label and leaves the label empty.
    const auto hidden = sui::bind_coin_change(rt, 10, 10, false);
    DG_CHECK(hidden.ok);
    DG_CHECK(!hidden.plan.widget_visible);
    DG_CHECK(hidden.plan.change_label.empty());
    expect_visibility(rt, "Overlay_24", ui::Visibility::Collapsed);
    expect_visibility(rt, "Overlay_24/Overlay_0/Money_text_ChangeValue",
                      ui::Visibility::Collapsed);

    // format_signed_number hook overrides the label while the recovered step
    // and timer stay fixed.
    scoring::ScoringHooks fmt;
    fmt.format_signed_number = [](int value) { return "FMT=" + std::to_string(value); };
    const auto gain = sui::bind_coin_change(rt, 100, 150, true, fmt);
    DG_CHECK(gain.ok);
    DG_CHECK_EQ(gain.plan.change_label, std::string("FMT=50"));
    DG_CHECK_EQ(gain.plan.step, 2);
    expect_text(rt, "Overlay_24/Overlay_0/Money_text_ChangeValue", "FMT=50");

    // CoinAnimator stepping follows the recovered fixed step and reaches goal.
    for (const Pair& p : pairs) {
        if (p.current == p.goal) {
            scoring::CoinAnimator idle(p.current);
            const scoring::CoinTickOutcome idle_tick = idle.tick();
            DG_CHECK(idle_tick.finished);
            DG_CHECK_EQ(idle_tick.current, p.current);
            continue;
        }
        scoring::CoinAnimator animator(p.current);
        const scoring::CoinChangePlan begin = animator.begin_change(p.goal);
        const int step = rec::wb_coin_step(p.current, p.goal);
        DG_CHECK_EQ(begin.step, step);
        int expected = p.current;
        int guard = 0;
        scoring::CoinTickOutcome tick;
        do {
            tick = animator.tick();
            if (expected < p.goal) {
                expected = std::min(p.goal, expected + step);
            } else if (expected > p.goal) {
                expected = std::max(p.goal, expected - step);
            }
            DG_CHECK_EQ(tick.current, expected);
            ++guard;
        } while (!tick.finished && guard < 100000);
        DG_CHECK(tick.finished);
        DG_CHECK_EQ(animator.current_coin(), p.goal);
    }
}

DG_TEST(p16_agent29_board_score_play_rate_and_plan_parity)
{
    ui::ScreenRuntime rt;
    DG_CHECK(load(rt, sui::screens::kBoardScore));

    struct Case {
        int previous;
        int current;
    };
    const Case cases[] = {{47, 150}, {150, 20}, {0, 50}, {50, 50}};
    for (const Case& c : cases) {
        const scoring::BoardScoreCountPlan facade =
            scoring::plan_board_score_count(c.previous, c.current);
        const auto res = sui::bind_board_score(rt, c.previous, c.current, 200, "FAM");
        DG_CHECK(res.ok);
        DG_CHECK_EQ(res.bind.missing, 0);
        DG_CHECK_EQ(res.plan.previous, facade.previous);
        DG_CHECK_EQ(res.plan.current, facade.current);
        DG_CHECK_EQ(res.plan.length, std::abs(c.current - c.previous));
        DG_CHECK_EQ(res.plan.steps.size(), facade.steps.size());
        DG_CHECK_EQ(res.plan.steps.size(), static_cast<std::size_t>(res.plan.length));
        for (std::size_t i = 0; i < res.plan.steps.size() && i < facade.steps.size(); ++i) {
            DG_CHECK_EQ(res.plan.steps[i].index, facade.steps[i].index);
            DG_CHECK_EQ(res.plan.steps[i].value, facade.steps[i].value);
            DG_CHECK_EQ(res.plan.steps[i].is_up, facade.steps[i].is_up);
            DG_CHECK_EQ(res.plan.steps[i].sound_cue, facade.steps[i].sound_cue);
        }
        DG_CHECK(res.plan.play_rate_resolved);
        // Untimed binder: no animation handle -> recovered L1588 fallback 1.0.
        DG_CHECK_EQ(rec::board_count_up_play_rate(res.plan.length, 0.0f, 0.0f), 1.0);
        DG_CHECK_EQ(res.plan.play_rate, 1.0);
        expect_text(rt, "Overlay_Score/VerticalBox/TextBlock_Name", "FAM");
        expect_text(rt, "Overlay_Score/VerticalBox/TextBlock_Score",
                    std::to_string(c.current));
        expect_text(rt, "Overlay_Score/VerticalBox/TextBlock_MAX", "200");
    }

    // U13 timed rates use the native double formula
    // 1.0 / ((double(duration) / double(length)) / double(end_time)).
    const auto timed = sui::bind_board_score_timed(rt, 0, 50, 100, 2.0, 4.0, "GOD");
    DG_CHECK(timed.ok);
    DG_CHECK(timed.plan.play_rate_resolved);
    DG_CHECK_EQ(timed.plan.play_rate, rec::board_count_up_play_rate(50, 2.0f, 4.0f));
    DG_CHECK_EQ(timed.plan.play_rate, 25.0);

    // Non-dyadic exact double value (float32 end/duration -> double divide).
    const auto timed_exact = sui::bind_board_score_timed(rt, 0, 50, 100, 0.2, 0.3, "GOD");
    DG_CHECK(timed_exact.ok);
    const double expected_exact = rec::board_count_up_play_rate(50, 0.2f, 0.3f);
    DG_CHECK_EQ(timed_exact.plan.play_rate, expected_exact);
    DG_CHECK(expected_exact != 1.0 / ((30.0 / 50.0) / 0.2));

    const auto timed_zero = sui::bind_board_score_timed(rt, 0, 50, 100, 2.0, 0.0, "GOD");
    DG_CHECK(timed_zero.ok);
    DG_CHECK(timed_zero.plan.play_rate_resolved);
    DG_CHECK_EQ(timed_zero.plan.play_rate, rec::board_count_up_play_rate(50, 2.0f, 0.0f));
    DG_CHECK_EQ(timed_zero.plan.play_rate, 1.0);

    const auto timed_negative = sui::bind_board_score_timed(rt, 0, 50, 100, 3.0, -2.0, "GOD");
    DG_CHECK(timed_negative.ok);
    DG_CHECK_EQ(timed_negative.plan.play_rate, 1.0);

    // U13 getter GetAlcoholUpdateEffectDuration 0x144de95d0 CDO defaults.
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(0), 0.5f);
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(1), 0.5f);
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(3), 0.75f);
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(5), 1.0f);
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(6), 1.0f);
    DG_CHECK_EQ(rec::alcohol_update_effect_duration(5, 0.5f, 1.0f, 5, 5), 1.0f);

    // board_play_rate hook keeps precedence, including on the timed overload.
    bool hook_saw_reference = false;
    scoring::ScoringHooks hooks;
    hooks.board_play_rate = [&hook_saw_reference](int previous, int current, double reference) {
        hook_saw_reference = previous != current && reference == 1.0;
        return previous == current ? 99.0 : 2.5;
    };
    const auto fast = sui::bind_board_score(rt, 0, 50, 100, "GOD", hooks);
    DG_CHECK(fast.ok);
    DG_CHECK(fast.plan.play_rate_resolved);
    DG_CHECK_NEAR(fast.plan.play_rate, 2.5, 1e-12);
    DG_CHECK(hook_saw_reference);
    const auto timed_hook = sui::bind_board_score_timed(rt, 0, 50, 100, 2.0, 4.0, "GOD", hooks);
    DG_CHECK(timed_hook.ok);
    DG_CHECK_NEAR(timed_hook.plan.play_rate, 2.5, 1e-12);
}

DG_TEST(p16_agent29_result_script_plan_coverage)
{
    struct ExpectedStep {
        int exec_index;
        const char* command;
        const char* text_key;
    };
    struct ExpectedPlan {
        const char* script;
        std::vector<int> exec_order;
        std::vector<ExpectedStep> steps;
    };
    const std::vector<ExpectedPlan> expected = {
        {"CS_Battle_Win",
         {26, 53, 54, 60},
         {{26, "AddCoinBattleWin", ""},
          {53, "HideCoinUI", ""},
          {54, "HideOverkillBonus", ""},
          {60, "ShowLevelUp", ""}}},
        {"CS_Battle_Draw",
         {26, 30},
         {{26, "AddCoinBattleWin", ""}, {30, "HideCoinUI", ""}}},
        {"CS_Battle_Lose", {}, {}},
        {"CS_EVENT_010_00",
         {8, 20, 21, 41, 44},
         {{8, "AddCoinBattleWin", ""},
          {20, "HideCoinUI", ""},
          {21, "HideOverkillBonus", ""},
          {41, "HideCoinUI", ""},
          {44, "ShowLevelUp", ""}}},
        {"CS_EVENT_110_00",
         {39, 40},
         {{39, "ShowOverkillBonus(Text=SYS_05BTN_ING_070)", "SYS_05BTN_ING_070"},
          {40, "AddCoinBattleWin", ""}}},
        {"CS_EVENT_100_00",
         {40},
         {{40, "ShowGrowthScreen(RetryText=SYS_05BTN_END_020)", "SYS_05BTN_END_020"}}},
        {"CS_EVENT_CHALLENGE_100_00",
         {74},
         {{74, "ShowGrowthScreenLeftOnly", ""}}},
        {"CS_EVENT_END10_00",
         {105},
         {{105, "ShowGrowthScreenLeftOnly", ""}}},
        {"CS_EVENT_END03_00/END05_00/END06_00/END07_01/END08_00/END09_00",
         {},
         {{-1, "ShowGrowthScreen(RetryText=SYS_05BTN_END_020)", "SYS_05BTN_END_020"}}},
        {"CS_EVENT_END03_00",
         {77},
         {{77, "ShowGrowthScreen(RetryText=SYS_05BTN_END_020)", "SYS_05BTN_END_020"}}},
        {"CS_EVENT_END05_00",
         {41},
         {{41, "ShowGrowthScreen(RetryText=SYS_05BTN_END_020)", "SYS_05BTN_END_020"}}},
        {"CS_EVENT_END06_00",
         {57},
         {{57, "ShowGrowthScreen(RetryText=SYS_05BTN_END_020)", "SYS_05BTN_END_020"}}},
        {"CS_EVENT_END07_01",
         {86},
         {{86, "ShowGrowthScreen(RetryText=SYS_05BTN_END_020)", "SYS_05BTN_END_020"}}},
        {"CS_EVENT_END08_00",
         {76},
         {{76, "ShowGrowthScreen(RetryText=SYS_05BTN_END_020)", "SYS_05BTN_END_020"}}},
        {"CS_EVENT_END09_00",
         {87},
         {{87, "ShowGrowthScreen(RetryText=SYS_05BTN_END_020)", "SYS_05BTN_END_020"}}},
    };
    for (const ExpectedPlan& e : expected) {
        const rec::ResultScriptPlan plan = rec::plan_result_script(e.script);
        DG_CHECK(plan.found);
        DG_CHECK_EQ(plan.script, std::string(e.script));
        DG_CHECK_EQ(plan.exec_order.size(), e.exec_order.size());
        for (std::size_t i = 0; i < plan.exec_order.size() && i < e.exec_order.size(); ++i) {
            DG_CHECK_EQ(plan.exec_order[i], e.exec_order[i]);
        }
        DG_CHECK_EQ(plan.steps.size(), e.steps.size());
        for (std::size_t i = 0; i < plan.steps.size() && i < e.steps.size(); ++i) {
            DG_CHECK_EQ(plan.steps[i].exec_index, e.steps[i].exec_index);
            DG_CHECK_EQ(std::string(plan.steps[i].command), std::string(e.steps[i].command));
            DG_CHECK_EQ(std::string(plan.steps[i].text_key), std::string(e.steps[i].text_key));
        }
    }
    DG_CHECK(rec::plan_result_script("CS_Battle_Lose").proceeds_to_search);
    DG_CHECK(rec::plan_result_script("CS_Battle_Draw").restarts_battle_after_coin);
    DG_CHECK(!std::string(rec::plan_result_script("CS_Battle_Lose").note).empty());
    const rec::ResultScriptPlan unknown = rec::plan_result_script("CS_DOES_NOT_EXIST_AGENT29");
    DG_CHECK(!unknown.found);
    DG_CHECK(unknown.steps.empty());

    const std::vector<std::string>& bytecode = rec::add_coin_battle_win_bytecode();
    DG_CHECK_EQ(bytecode.size(), static_cast<std::size_t>(6));
    DG_CHECK_EQ(bytecode.front(), std::string("CBS_Command::Execute"));
    DG_CHECK_EQ(bytecode.back(), std::string("FinishExecute"));
}

}  // namespace

int main()
{
    return run_gameplay_test_suite("p16_agent29_scoring_ui_conformance");
}

// Wave-5 real UI flow runtime tests (task p18).
//
// Exercises the committed p18 flow bindings (analysis/ui/runtime/
// p18_flow_bindings.json), the guard evaluator, the screen stack over the
// extracted widget layouts (18 screens, 28 capture scenarios), the recovered
// dispatch flows (37 flows -> 72 rules), widget animations and p53 timer sites.
#include "test_framework.h"

#include <cmath>
#include <string>
#include <unordered_map>
#include <vector>

#include "ui/flow/ui_flow_runtime.h"
#include "ui/runtime/ui_catalog.h"

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

using namespace dg::ui;
using namespace dg::ui::flow;

std::string repo_file(const char* rel)
{
    return std::string(DG_UI_REPO_ROOT) + "/" + rel;
}

bool load_flow_fixture(WidgetCatalog& catalog, UiFlowRuntime& flow, std::string* error)
{
    std::string err;
    if (!catalog.load_repo(DG_UI_REPO_ROOT, &err)) {
        if (error != nullptr) {
            *error = "catalog: " + err;
        }
        return false;
    }
    if (!flow.load_bindings_file(repo_file("analysis/ui/runtime/p18_flow_bindings.json"),
                                 &err)) {
        if (error != nullptr) {
            *error = "bindings: " + err;
        }
        return false;
    }
    flow.set_catalog(&catalog);
    flow.set_viewport(960.0f, 540.0f);
    flow.set_scale_mode(ScaleMode::Fit);
    return true;
}

}  // namespace

// ---------------------------------------------------------------------------
// Guard evaluator
// ---------------------------------------------------------------------------

TEST_CASE("p18_flow_guard_evaluator_handles_boolean_comparison_and_builtins")
{
    std::unordered_map<std::string, StateValue> state;
    state["has_save"] = StateValue::make_bool(false);
    state["confirm_context"] = StateValue::make_string("new_game");
    state["settings_page"] = StateValue::make_number(2.0);
    state["blocks_game_menu"] = StateValue::make_bool(true);
    std::string err;

    // Empty guard is accepted (the runtime normalizes missing guards to always).
    CHECK(evaluate_flow_guard("", "title", 1, state, &err));
    CHECK(evaluate_flow_guard("always", "title", 1, state, &err));
    CHECK(!evaluate_flow_guard("never", "title", 1, state, &err));

    // Built-ins.
    CHECK(evaluate_flow_guard("top == title", "title", 1, state, &err));
    CHECK(!evaluate_flow_guard("top == title", "settings", 1, state, &err));
    CHECK(evaluate_flow_guard("stack_depth >= 2", "settings", 2, state, &err));
    CHECK(!evaluate_flow_guard("stack_depth > 2", "settings", 2, state, &err));
    CHECK(evaluate_flow_guard("stack_depth == 3", "x", 3, state, &err));

    // State lookup, unquoted literal fallback and boolean operators.
    CHECK(!evaluate_flow_guard("has_save", "title", 1, state, &err));
    CHECK(evaluate_flow_guard("not has_save", "title", 1, state, &err));
    CHECK(evaluate_flow_guard("!has_save", "title", 1, state, &err));
    CHECK(evaluate_flow_guard("top == title and not has_save", "title", 1, state, &err));
    CHECK(!evaluate_flow_guard("top == title and has_save", "title", 1, state, &err));
    CHECK(evaluate_flow_guard("blocks_game_menu", "main_hud", 1, state, &err));
    CHECK(evaluate_flow_guard("confirm_context == new_game", "settings_confirm", 2, state,
                              &err));
    CHECK(evaluate_flow_guard("confirm_context == \"new_game\"", "settings_confirm", 2, state,
                              &err));
    CHECK(!evaluate_flow_guard("confirm_context != new_game", "settings_confirm", 2, state,
                               &err));
    CHECK(evaluate_flow_guard("settings_page == 2 && top == title", "title", 1, state, &err));
    CHECK(evaluate_flow_guard("settings_page > 1 || never", "title", 1, state, &err));
    CHECK(evaluate_flow_guard("(top == title or top == settings) and not has_save", "title",
                              1, state, &err));
    CHECK(!evaluate_flow_guard("(top == title or top == settings) and has_save", "title", 1,
                               state, &err));

    // Malformed expressions fail closed with an error message.
    err.clear();
    CHECK(!evaluate_flow_guard("top ==", "title", 1, state, &err));
    CHECK(!err.empty());
    err.clear();
    CHECK(!evaluate_flow_guard("(top == title", "title", 1, state, &err));
    CHECK(!err.empty());
    err.clear();
    CHECK(!evaluate_flow_guard("top < title", "title", 1, state, &err));
    CHECK(!err.empty());
}

// ---------------------------------------------------------------------------
// Bindings + catalog + screen mounting
// ---------------------------------------------------------------------------

TEST_CASE("p18_flow_bindings_load_and_expose_recovered_counts")
{
    WidgetCatalog catalog;
    UiFlowRuntime flow;
    std::string err;
    REQUIRE(load_flow_fixture(catalog, flow, &err));
    CHECK(flow.loaded());
    CHECK_EQ(flow.bindings().get_string("schema", ""),
             std::string("dgps4.ui_flow_bindings/1"));
    CHECK_EQ(flow.screen_ids().size(), static_cast<std::size_t>(18));
    CHECK_EQ(flow.scenario_ids().size(), static_cast<std::size_t>(28));
    CHECK_EQ(flow.rule_count(), static_cast<std::size_t>(72));

    const JsonValue* summary = flow.bindings().find("summary");
    REQUIRE(summary != nullptr);
    CHECK_EQ(summary->get_int("flows", -1), 37);
    CHECK_EQ(summary->get_int("flows_with_rules", -1), 37);
    CHECK_EQ(summary->get_int("screens", -1), 18);
    CHECK_EQ(summary->get_int("scenarios", -1), 28);
    CHECK_EQ(summary->get_int("dispatch_rules", -1), 72);
    CHECK_EQ(summary->get_int("navigation_unified_bindings", -1), 27);
    CHECK_EQ(summary->get_int("navigation_unique_keys", -1), 26);
    CHECK_EQ(summary->get_int("timer_sites", -1), 5);
    CHECK_EQ(summary->get_int("timer_handle_ops", -1), 14);
    CHECK_EQ(summary->get_int("animation_packages", -1), 33);
    CHECK_EQ(summary->get_int("named_animations", -1), 77);
    CHECK_EQ(summary->get_int("runtime_text_keys", -1), 35);
    CHECK_EQ(summary->get_int("urls", -1), 4);

    // Recovered initial runtime state.
    CHECK(!flow.state("has_save").truthy());
    CHECK(!flow.state("blocks_game_menu").truthy());
    CHECK_EQ(flow.state("settings_page").number_value, 0.0);
    CHECK_EQ(flow.state("choice_context").string_value, std::string(""));
    CHECK_EQ(flow.state("confirm_context").string_value, std::string(""));

    // Bad documents fail cleanly and leave the runtime unloaded.
    UiFlowRuntime bad;
    JsonValue doc;
    CHECK(!bad.load_bindings_file(repo_file("analysis/ui/runtime/does_not_exist.json"),
                                  &err));
    CHECK(!err.empty());
    doc = JsonValue{};
    doc.type = JsonType::Object;
    err.clear();
    CHECK(!bad.load_bindings_json(doc, &err));
    CHECK(!err.empty());
}

TEST_CASE("p18_flow_mounts_all_18_screens_from_extracted_layouts")
{
    WidgetCatalog catalog;
    UiFlowRuntime flow;
    std::string err;
    REQUIRE(load_flow_fixture(catalog, flow, &err));
    REQUIRE(flow.screen_ids().size() == 18);

    for (const std::string& id : flow.screen_ids()) {
        const JsonValue* info = flow.screen_info(id);
        REQUIRE(info != nullptr);
        const std::string asset = info->get_string("mount_asset", "");
        CHECK(!asset.empty());
        err.clear();
        CHECK_MSG(flow.replace_root(id, &err), id + ": " + err);
        CHECK_EQ(flow.stack_size(), 1);
        CHECK_EQ(flow.layer_screen(-1), id);
        CHECK_EQ(flow.layer_asset(-1), asset);
        const std::vector<std::string> screens = flow.stack_screens();
        const std::vector<std::string> assets = flow.stack_assets();
        REQUIRE(screens.size() == 1);
        REQUIRE(assets.size() == 1);
        CHECK_EQ(screens[0], id);
        CHECK_EQ(assets[0], asset);
        const ScreenRuntime* rt = flow.top();
        REQUIRE(rt != nullptr);
        CHECK(rt->ready());
        CHECK_GT(rt->node_count(), 0);
        CHECK_GT(rt->paint_order().size(), static_cast<std::size_t>(0));
        CHECK_EQ(rt->viewport_width(), 960.0f);
        CHECK_EQ(rt->viewport_height(), 540.0f);
        CHECK_EQ(flow.last_errors().size(), static_cast<std::size_t>(0));
    }

    // Mounting by cooked asset name leaves the screen id empty but keeps the
    // real asset name.
    err.clear();
    CHECK_MSG(flow.replace_root("WB_MainGame_Board", &err), err);
    CHECK_EQ(flow.layer_screen(-1), std::string(""));
    CHECK_EQ(flow.layer_asset(-1), std::string("WB_MainGame_Board"));
    CHECK(flow.top() != nullptr);

    // Stack semantics: replace_root resets, push appends, pop removes; popping
    // the root is rejected and leaves the stack intact.
    err.clear();
    CHECK_MSG(flow.replace_root("title", &err), err);
    CHECK_MSG(flow.push("settings", &err), err);
    CHECK_MSG(flow.push("settings_confirm", &err), err);
    CHECK_EQ(flow.stack_size(), 3);
    CHECK_EQ(flow.layer_screen(0), std::string("title"));
    CHECK_EQ(flow.layer_screen(1), std::string("settings"));
    CHECK_EQ(flow.layer_screen(2), std::string("settings_confirm"));
    CHECK_EQ(flow.top_index(), 2);
    CHECK(flow.layer(0) != nullptr && flow.layer(1) != nullptr && flow.layer(2) != nullptr);
    CHECK(flow.layer(3) == nullptr);
    CHECK_MSG(flow.pop(&err), err);
    CHECK_EQ(flow.stack_size(), 2);
    CHECK_EQ(flow.top()->node_count() > 0, true);
    CHECK_MSG(flow.pop(&err), err);
    CHECK_EQ(flow.stack_size(), 1);
    err.clear();
    CHECK(!flow.pop(&err));
    CHECK(!err.empty());
    CHECK_EQ(flow.stack_size(), 1);

    // Unknown screen/asset and missing catalog errors.
    err.clear();
    CHECK(!flow.replace_root("no_such_screen", &err));
    CHECK(!err.empty());
    CHECK_EQ(flow.top() != nullptr, true);

    UiFlowRuntime no_catalog;
    REQUIRE(no_catalog.load_bindings_file(repo_file("analysis/ui/runtime/p18_flow_bindings.json"),
                                          &err));
    err.clear();
    CHECK(!no_catalog.replace_root("title", &err));
    CHECK(!err.empty());
    CHECK(!no_catalog.push("title", &err));
    CHECK_EQ(no_catalog.stack_size(), 0);
}

// ---------------------------------------------------------------------------
// All 28 capture scenarios
// ---------------------------------------------------------------------------

TEST_CASE("p18_flow_applies_all_28_capture_scenarios")
{
    WidgetCatalog catalog;
    UiFlowRuntime flow;
    std::string err;
    REQUIRE(load_flow_fixture(catalog, flow, &err));
    REQUIRE(flow.scenario_ids().size() == 28);

    const std::unordered_map<std::string, std::string> expected_top = {
        {"boot", "boot"},
        {"language_select", "language_select"},
        {"title_default", "title"},
        {"title_has_save", "title"},
        {"title_exit_confirm", "settings_confirm"},
        {"title_delete_confirm", "settings_confirm"},
        {"credits", "credits"},
        {"difficulty_select", "difficulty_select"},
        {"settings_basic", "settings"},
        {"settings_sound", "settings"},
        {"settings_language", "settings"},
        {"settings_confirm", "settings_confirm"},
        {"main_hud", "main_hud"},
        {"bar_hud", "WB_MainGame_Board"},
        {"game_menu", "game_menu"},
        {"game_menu_title_confirm", "settings_confirm"},
        {"game_menu_quit", "game_menu_quit"},
        {"trick_list", "trick_list"},
        {"game_over", "game_over"},
        {"choice", "choice"},
        {"choice_simple", "choice_simple"},
        {"ending", "ending"},
        {"ending_kari", "ending_kari"},
        {"tips", "tips"},
        {"comic", "comic"},
        {"search_mode", "WB_SearchMode"},
        {"search_level_round_banner", "WB_SearchLevelRoundBanner"},
        {"drink_result", "WB_MainGame_DrinkResult"},
    };
    CHECK_EQ(expected_top.size(), static_cast<std::size_t>(28));

    for (const std::string& id : flow.scenario_ids()) {
        err.clear();
        CHECK_MSG(flow.apply_scenario(id, &err), id + ": " + err);
        if (!err.empty()) {
            continue;
        }
        const auto it = expected_top.find(id);
        REQUIRE(it != expected_top.end());
        CHECK_GT(flow.stack_size(), 0);
        if (flow.stack_size() <= 0) {
            continue;
        }
        const std::string top = flow.layer_screen(-1).empty() ? flow.layer_asset(-1)
                                                              : flow.layer_screen(-1);
        CHECK_EQ(top, it->second);
        CHECK_EQ(flow.last_errors().size(), static_cast<std::size_t>(0));
        for (int i = 0; i < flow.stack_size(); ++i) {
            const ScreenRuntime* rt = flow.layer(i);
            REQUIRE(rt != nullptr);
            CHECK(rt->ready());
            CHECK_GT(rt->node_count(), 0);
            CHECK_GT(rt->paint_order().size(), static_cast<std::size_t>(0));
        }
        // Every scenario leaves a focused widget on its top layer (the capture
        // scenarios set focus explicitly for the screens that have focusable
        // widgets; the rest leave the default focus -1).
    }

    // Scenario ops are real: language_select mounts 15 language buttons.
    err.clear();
    CHECK_MSG(flow.apply_scenario("language_select", &err), err);
    const ScreenRuntime* lang_rt = flow.top();
    REQUIRE(lang_rt != nullptr);
    int lang_buttons = 0;
    for (const WidgetNode& n : lang_rt->model().nodes) {
        if (n.name.rfind("Lang_", 0) == 0) {
            ++lang_buttons;
        }
    }
    CHECK_EQ(lang_buttons, 15);
    CHECK(lang_rt->focused() >= 0);

    // bar_hud pushes the cooked board asset on top of main_hud.
    err.clear();
    CHECK_MSG(flow.apply_scenario("bar_hud", &err), err);
    CHECK_EQ(flow.stack_size(), 2);
    CHECK_EQ(flow.layer_screen(0), std::string("main_hud"));
    CHECK_EQ(flow.layer_asset(1), std::string("WB_MainGame_Board"));

    // boot samples the recovered Start animation (opacity/transform applied).
    err.clear();
    CHECK_MSG(flow.apply_scenario("boot", &err), err);
    CHECK_GT(flow.layer_animation_count(-1), static_cast<std::size_t>(0));
    CHECK(flow.layer_animation(-1, "Start") != nullptr);
    CHECK_EQ(flow.active_animation_count(-1), 1);

    // Unknown scenario fails with a clear error.
    err.clear();
    CHECK(!flow.apply_scenario("no_such_scenario", &err));
    CHECK(!err.empty());
}

// ---------------------------------------------------------------------------
// Flow dispatch: guards, actions, message localization, dispatch nesting
// ---------------------------------------------------------------------------

TEST_CASE("p18_flow_dispatch_title_new_game_and_overwrite_confirm")
{
    WidgetCatalog catalog;
    UiFlowRuntime flow;
    std::string err;
    REQUIRE(load_flow_fixture(catalog, flow, &err));

    // Without a save: New Game pushes difficulty select directly.
    REQUIRE(flow.replace_root("title", &err));
    FlowDispatchResult r = flow.dispatch("title.new_game");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_03.no_save"));
    CHECK_EQ(r.flow_id, std::string("flow_03"));
    CHECK_EQ(r.guard, std::string("top == title and not has_save"));
    CHECK_EQ(flow.stack_screens(),
             std::vector<std::string>({"title", "difficulty_select"}));

    // With a save: New Game opens the localized overwrite confirmation.
    REQUIRE(flow.apply_scenario("title_has_save", &err));
    REQUIRE(flow.state("has_save").truthy());
    r = flow.dispatch("title.new_game");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_04.has_save"));
    CHECK_EQ(flow.stack_screens(),
             std::vector<std::string>({"title", "settings_confirm"}));
    CHECK_EQ(flow.state("confirm_context").string_value, std::string("new_game"));
    const std::string expected_msg = catalog.localization().resolve(
        "UI", "SYS_05BTN_TTL_080", "en");
    CHECK(!expected_msg.empty());
    const ScreenRuntime* confirm = flow.top();
    REQUIRE(confirm != nullptr);
    const JsonValue* info = flow.screen_info("settings_confirm");
    REQUIRE(info != nullptr);
    const std::string widget = info->get_string("message_widget", "");
    REQUIRE(!widget.empty());
    const int msg_idx = confirm->find_node(widget);
    REQUIRE(msg_idx >= 0);
    CHECK_EQ(confirm->node_text(msg_idx), expected_msg);
    CHECK(confirm->node_visibility(msg_idx) == Visibility::Visible);

    // Yes: context-sensitive rule pops the dialog and pushes difficulty.
    r = flow.dispatch("settings_confirm.yes");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_04.yes"));
    CHECK_EQ(flow.stack_screens(),
             std::vector<std::string>({"title", "difficulty_select"}));

    // No: pops the dialog and records the cancellation trace.
    REQUIRE(flow.apply_scenario("title_has_save", &err));
    r = flow.dispatch("title.new_game");
    REQUIRE(r.accepted);
    r = flow.dispatch("settings_confirm.no");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_04.no"));
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"title"}));
    REQUIRE(flow.trace().size() == 1);
    CHECK_EQ(flow.trace()[0], std::string("trace:new_game_overwrite_cancelled"));

    // Guard-rejected event reports every rejected rule.
    REQUIRE(flow.replace_root("title", &err));
    r = flow.dispatch("settings.tab_sound");
    CHECK(!r.accepted);
    CHECK_EQ(r.reason, std::string("guard_rejected:flow_13.tab_sound"));
    CHECK_EQ(flow.stack_size(), 1);

    // Unknown event.
    r = flow.dispatch("does.not.exist");
    CHECK(!r.accepted);
    CHECK_EQ(r.reason, std::string("unknown_event"));
    CHECK_EQ(flow.states().count("does_not_exist"), static_cast<std::size_t>(0));

    // Dispatch log records accepted and rejected events since the last
    // scenario reset (title.new_game, settings_confirm.no, the guard-rejected
    // event and the unknown event).
    CHECK_EQ(flow.dispatch_log().size(), static_cast<std::size_t>(4));
    CHECK(flow.dispatch_log().back().reason == "unknown_event");
    CHECK_EQ(flow.dispatch_log()[2].reason,
             std::string("guard_rejected:flow_13.tab_sound"));

    // Unloaded runtime rejects dispatch with bindings_not_loaded.
    UiFlowRuntime unloaded;
    r = unloaded.dispatch("title.new_game");
    CHECK(!r.accepted);
    CHECK_EQ(r.reason, std::string("bindings_not_loaded"));
}

TEST_CASE("p18_flow_dispatch_settings_tabs_exit_and_urls")
{
    WidgetCatalog catalog;
    UiFlowRuntime flow;
    std::string err;
    REQUIRE(load_flow_fixture(catalog, flow, &err));

    // Title -> Settings -> tab switch updates state and the real switcher.
    REQUIRE(flow.replace_root("title", &err));
    FlowDispatchResult r = flow.dispatch("title.setting");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_07.settings"));
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"title", "settings"}));
    CHECK_EQ(flow.state("settings_page").number_value, 0.0);

    for (const auto& tab : std::vector<std::pair<std::string, int>>{
             {"settings.tab_sound", 1}, {"settings.tab_language", 2},
             {"settings.tab_basic", 0}}) {
        r = flow.dispatch(tab.first);
        CHECK(r.accepted);
        CHECK_EQ(flow.state("settings_page").number_value,
                 static_cast<double>(tab.second));
        REQUIRE(r.actions.size() == static_cast<std::size_t>(2));
        CHECK_EQ(r.actions[0].op, std::string("set_state"));
        CHECK_EQ(r.actions[0].target, std::string("settings_page"));
        CHECK_EQ(r.actions[1].op, std::string("set_switcher_index"));
        CHECK_EQ(r.actions[1].detail, std::to_string(tab.second));
        CHECK(r.actions[1].ok);
    }

    // Settings decide -> confirm dialog -> yes commits and pops; no discards.
    r = flow.dispatch("settings.decide");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_16.decide"));
    CHECK_EQ(flow.stack_screens(),
             std::vector<std::string>({"title", "settings", "settings_confirm"}));
    CHECK_EQ(flow.state("confirm_context").string_value, std::string("settings"));
    r = flow.dispatch("settings_confirm.yes");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_16.yes"));
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"title", "settings"}));
    CHECK_EQ(flow.trace().back(), std::string("trace:settings_commit"));

    r = flow.dispatch("settings.decide");
    CHECK(r.accepted);
    r = flow.dispatch("settings_confirm.no");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_16.no"));
    CHECK_EQ(flow.trace().back(), std::string("trace:settings_discard"));
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"title", "settings"}));

    // Settings back pops to title.
    r = flow.dispatch("settings.back");
    CHECK(r.accepted);
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"title"}));

    // Title exit opens the confirm dialog with the localized message; yes sets
    // quit_requested and pops.
    r = flow.dispatch("title.exit");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_08.exit"));
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"title", "settings_confirm"}));
    CHECK_EQ(flow.state("confirm_context").string_value, std::string("exit"));
    CHECK(!flow.quit_requested());
    const std::string exit_msg = catalog.localization().resolve("UI", "SYS_05BTN_TTL_020", "en");
    CHECK(!exit_msg.empty());
    // flow_08.exit action message key: populated from the bindings.
    const JsonValue* exit_rule = nullptr;
    for (const JsonValue& rj : flow.bindings().find("dispatch_rules")->array_items) {
        if (rj.get_string("id", "") == "flow_08.exit") {
            exit_rule = &rj;
        }
    }
    REQUIRE(exit_rule != nullptr);
    const JsonValue* acts = exit_rule->find("actions");
    REQUIRE(acts != nullptr && acts->is_array() && !acts->array_items.empty());
    if (acts->array_items[0].has("message_key")) {
        const std::string key = acts->array_items[0].get_string("message_key", "");
        const std::string expected = catalog.localization().resolve("UI", key, "en");
        const int msg_idx = flow.top()->find_node(
            flow.screen_info("settings_confirm")->get_string("message_widget", ""));
        REQUIRE(msg_idx >= 0);
        CHECK_EQ(flow.top()->node_text(msg_idx), expected);
        CHECK(!expected.empty());
    }
    r = flow.dispatch("settings_confirm.yes");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_08.yes"));
    CHECK(flow.quit_requested());
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"title"}));

    // External URLs are recorded, not opened.
    r = flow.dispatch("title.discord");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_10.discord"));
    REQUIRE(flow.external_urls().size() == 1);
    CHECK_EQ(flow.external_urls()[0],
             std::string("https://alliance-arts.co.jp/redirect/whoyou_discord/"));
    r = flow.dispatch("title.twitter");
    CHECK(r.accepted);
    r = flow.dispatch("title.issue");
    CHECK(r.accepted);
    r = flow.dispatch("title.stream_guide");
    CHECK(r.accepted);
    CHECK_EQ(flow.external_urls().size(), static_cast<std::size_t>(4));
    CHECK_EQ(flow.external_urls()[3],
             std::string("https://alliance-arts.co.jp/news-detail/2793/"));
}

TEST_CASE("p18_flow_dispatch_game_menu_game_over_choice_and_endings")
{
    WidgetCatalog catalog;
    UiFlowRuntime flow;
    std::string err;
    REQUIRE(load_flow_fixture(catalog, flow, &err));

    // Game menu open/close + blocked guard.
    REQUIRE(flow.replace_root("main_hud", &err));
    FlowDispatchResult r = flow.dispatch("main_hud.open_game_menu");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_17.open"));
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"main_hud", "game_menu"}));

    flow.set_state("blocks_game_menu", StateValue::make_bool(true));
    REQUIRE(flow.pop(&err));
    r = flow.dispatch("main_hud.open_game_menu");
    CHECK(!r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_17.blocked"));
    CHECK_EQ(r.reason, std::string("game_menu_blocked"));
    CHECK_EQ(flow.stack_size(), 1);

    flow.set_state("blocks_game_menu", StateValue::make_bool(false));
    r = flow.dispatch("main_hud.open_game_menu");
    REQUIRE(r.accepted);
    r = flow.dispatch("game_menu.trick_list");
    CHECK(r.accepted);
    CHECK_EQ(flow.stack_screens(),
             std::vector<std::string>({"main_hud", "game_menu", "trick_list"}));
    REQUIRE(flow.pop(&err));

    // Quit flow pushes the localized quit dialogue and pops on yes.
    r = flow.dispatch("game_menu.quit_button");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_20.quit_button"));
    CHECK_EQ(flow.stack_screens(),
             std::vector<std::string>({"main_hud", "game_menu", "game_menu_quit"}));
    CHECK_EQ(flow.state("confirm_context").string_value, std::string("game_menu_quit"));
    const std::string quit_msg = catalog.localization().resolve("UI", "SYS_05BTN_MNU_041", "en");
    CHECK(!quit_msg.empty());
    r = flow.dispatch("game_menu_quit.no");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_20.no"));
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"main_hud", "game_menu"}));
    r = flow.dispatch("game_menu.quit_button");
    REQUIRE(r.accepted);
    r = flow.dispatch("game_menu_quit.yes");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_20.yes"));
    CHECK(flow.quit_requested());
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"main_hud", "game_menu"}));

    // Back to title confirm (settings_confirm) -> replace root title.
    r = flow.dispatch("game_menu.title_button");
    CHECK(r.accepted);
    CHECK_EQ(flow.stack_screens(),
             std::vector<std::string>({"main_hud", "game_menu", "settings_confirm"}));
    CHECK_EQ(flow.state("confirm_context").string_value,
             std::string("game_menu_title"));
    r = flow.dispatch("settings_confirm.yes");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_19.yes"));
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"title"}));

    // Game over -> reveal choice via skip (nested present + focus), already
    // revealed trace on second skip, retry resets progress and returns to HUD.
    REQUIRE(flow.replace_root("main_hud", &err));
    r = flow.dispatch("game_over_triggered");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_22.game_over"));
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"main_hud", "game_over"}));
    CHECK(!flow.state("game_over_choice").truthy());
    r = flow.dispatch("game_over.skip");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_24.skip_reveal"));
    CHECK_EQ(flow.stack_screens(),
             std::vector<std::string>({"main_hud", "game_over", "choice"}));
    CHECK(flow.state("game_over_choice").truthy());
    CHECK(flow.layer(2) != nullptr && flow.layer(2)->focused() >= 0);
    r = flow.dispatch("game_over.skip");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_24.skip_already"));
    CHECK_EQ(flow.trace().back(), std::string("trace:choice_already_revealed"));
    r = flow.dispatch("game_over.retry");
    CHECK(!r.accepted);  // top is choice, not game_over
    r = flow.dispatch("choice.left");
    CHECK(r.accepted);
    CHECK_EQ(flow.state("choice_outcome").string_value, std::string("left"));
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"main_hud", "game_over"}));
    r = flow.dispatch("game_over.retry");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_25.retry"));
    CHECK(flow.state("reset_progress").truthy());
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"main_hud"}));

    // Difficulty flow: card selection + confirm, then ending flows.
    REQUIRE(flow.replace_root("difficulty_select", &err));
    r = flow.dispatch("difficulty.confirm");
    CHECK(!r.accepted);  // difficulty_selected is false
    r = flow.dispatch("difficulty.card_hard");
    CHECK(r.accepted);
    CHECK_EQ(flow.state("difficulty").number_value, 1.0);
    CHECK(flow.state("difficulty_selected").truthy());
    r = flow.dispatch("difficulty.confirm");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_12.yes"));
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"main_hud"}));
    CHECK_EQ(flow.trace().back(), std::string("trace:level_start"));

    r = flow.dispatch("ending_requested");
    CHECK(r.accepted);
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"main_hud", "ending"}));
    r = flow.dispatch("ending_finished");
    CHECK(r.accepted);
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"title"}));
    CHECK_EQ(flow.trace().back(), std::string("trace:ending_policy:return_to_title"));
    CHECK(!flow.state("blocks_game_menu").truthy());
    CHECK(!flow.state("game_over_choice").truthy());
    CHECK(!flow.state("reset_progress").truthy());

    r = flow.dispatch("ending_kari_requested");
    CHECK(r.accepted);
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"title", "ending_kari"}));
    r = flow.dispatch("ending_kari_finished");
    CHECK(r.accepted);
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"title", "game_over"}));

    // Tips / comic / choice_simple new game re-dispatch.
    r = flow.dispatch("tip_requested");
    CHECK(r.accepted);
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"title", "game_over", "tips"}));
    CHECK_EQ(flow.state("tips_page").number_value, 0.0);
    r = flow.dispatch("tips.back");
    CHECK(r.accepted);
    r = flow.dispatch("comic_requested");
    CHECK(r.accepted);
    CHECK(!flow.state("comic_skip_armed").truthy());
    r = flow.dispatch("comic.skip");
    CHECK(r.accepted);
    CHECK(flow.state("comic_skip_armed").truthy());
    r = flow.dispatch("comic_finished");
    CHECK(r.accepted);
    CHECK_EQ(flow.layer_screen(-1), std::string("game_over"));

    // choice_simple new_game pops then dispatches title.new_game (nested).
    REQUIRE(flow.apply_scenario("choice_simple", &err));
    REQUIRE(flow.stack_screens() == std::vector<std::string>({"title", "choice_simple"}));
    r = flow.dispatch("choice_simple.new_game");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_31.new_game"));
    CHECK_EQ(flow.stack_screens(),
             std::vector<std::string>({"title", "difficulty_select"}));
}

// ---------------------------------------------------------------------------
// Animations
// ---------------------------------------------------------------------------

TEST_CASE("p18_flow_animations_sample_play_advance_and_stop")
{
    WidgetCatalog catalog;
    UiFlowRuntime flow;
    std::string err;
    REQUIRE(load_flow_fixture(catalog, flow, &err));
    REQUIRE(flow.apply_scenario("boot", &err));

    const WidgetAnimation* start = flow.layer_animation(-1, "Start");
    REQUIRE(start != nullptr);
    CHECK_EQ(start->name, std::string("Start_INST"));
    CHECK_EQ(start->display_label, std::string("Start"));
    CHECK_GT(start->duration_seconds(), 0.0);
    CHECK(!start->empty());
    const std::size_t anim_count = flow.layer_animation_count(-1);
    CHECK_GT(anim_count, static_cast<std::size_t>(0));

    // sample_animation seeks the recovered animation and applies its opacity /
    // transform tracks to the layer's ScreenRuntime; effective layout opacity
    // changes between t=0 and the end of the recovered Start animation.
    ScreenRuntime* rt = flow.top();
    REQUIRE(rt != nullptr);
    std::string target;
    if (!start->float_tracks.empty()) {
        target = start->float_tracks[0].widget_name;
    } else if (!start->transform_tracks.empty()) {
        target = start->transform_tracks[0].widget_name;
    } else if (!start->visibility_tracks.empty()) {
        target = start->visibility_tracks[0].widget_name;
    }
    REQUIRE(!target.empty());
    int target_idx = -1;
    for (const WidgetNode& node : rt->model().nodes) {
        if (node.name == target) {
            target_idx = rt->find_node(node.path);
            break;
        }
    }
    CHECK_GE(target_idx, 0);
    const double dur = start->duration_seconds();

    CHECK_MSG(flow.sample_animation("Start", 0.0, -1, &err), err);
    CHECK_EQ(flow.active_animation_count(-1), 1);
    const float opacity_t0 =
        target_idx >= 0
            ? rt->layout().opacity[static_cast<std::size_t>(target_idx)]
            : -1.0f;
    CHECK_MSG(flow.sample_animation("Start", 0.5, -1, &err), err);
    const float opacity_t1 =
        target_idx >= 0
            ? rt->layout().opacity[static_cast<std::size_t>(target_idx)]
            : -1.0f;
    CHECK_NE(opacity_t0, opacity_t1);
    CHECK_NEAR(opacity_t0, 0.0f, 1e-4f);
    CHECK_NEAR(opacity_t1, 1.0f, 1e-4f);  // base render_opacity is 0; track overrides it
    CHECK_MSG(flow.sample_animation("Start", dur, -1, &err), err);
    const float opacity_end =
        target_idx >= 0
            ? rt->layout().opacity[static_cast<std::size_t>(target_idx)]
            : -1.0f;
    CHECK_NEAR(opacity_end, 0.0f, 1e-4f);

    // play/advance/stop with speed and loop.
    CHECK_MSG(flow.play_animation("Start", false, 2.0, -1, &err), err);
    CHECK_EQ(flow.active_animation_count(-1), 1);
    const double t_after = flow.advance_animations(0.1, -1);
    CHECK_NEAR(t_after, 0.2, 0.001);  // 0.1s wall * 2.0 speed
    CHECK_EQ(flow.active_animation_count(-1), 1);
    // Non-looping play clamps at the animation duration and stops advancing.
    const double t_end = flow.advance_animations(dur, -1);
    CHECK_NEAR(t_end, dur, 0.001);
    const double t_clamped = flow.advance_animations(1.0, -1);
    CHECK_NEAR(t_clamped, dur, 0.001);
    CHECK_MSG(flow.play_animation("Start", true, 1.0, -1, &err), err);
    const double t_wrapped = flow.advance_animations(dur + 0.5, -1);
    CHECK_NEAR(t_wrapped, 0.5, 0.001);  // looping wraps into [0, duration)
    CHECK_EQ(flow.active_animation_count(-1), 1);
    CHECK(flow.stop_animation("Start", -1));
    CHECK_EQ(flow.active_animation_count(-1), 0);

    // Unknown animation/animation on empty stack fails cleanly.
    err.clear();
    CHECK(!flow.sample_animation("NoSuchAnimation", 0.0, -1, &err));
    CHECK(!err.empty());
    err.clear();
    CHECK(!flow.play_animation("NoSuchAnimation", false, 1.0, -1, &err));
    CHECK(!err.empty());
    CHECK(!flow.stop_animation("NoSuchAnimation", -1));
    CHECK(!flow.stop_animation("Start", -1));

    UiFlowRuntime empty;
    REQUIRE(empty.load_bindings_file(repo_file("analysis/ui/runtime/p18_flow_bindings.json"),
                                     &err));
    empty.set_catalog(&catalog);
    err.clear();
    CHECK(!empty.sample_animation("Start", 0.0, -1, &err));
    CHECK(!err.empty());
    CHECK_EQ(empty.active_animation_count(-1), 0);
    CHECK_EQ(empty.advance_animations(0.5), 0.0);
}

// ---------------------------------------------------------------------------
// Timers (recovered p53 timer sites)
// ---------------------------------------------------------------------------

TEST_CASE("p18_flow_timers_arm_recovered_sites_and_advance")
{
    WidgetCatalog catalog;
    UiFlowRuntime flow;
    std::string err;
    REQUIRE(load_flow_fixture(catalog, flow, &err));

    const int created = flow.arm_recovered_timers();
    CHECK_EQ(created, 5);
    REQUIRE(flow.timers().size() == static_cast<std::size_t>(5));

    int resolved = 0;
    int unresolved = 0;
    for (const FlowTimer& t : flow.timers()) {
        CHECK(!t.name.empty());
        if (t.interval_resolved) {
            ++resolved;
            CHECK(t.interval > 0.0);
            CHECK(t.active);
        } else {
            ++unresolved;
            CHECK(!t.active);
            CHECK(!t.time_source.empty());
        }
    }
    CHECK_EQ(resolved, 4);
    CHECK_EQ(unresolved, 1);
    // The unresolved Blueprint-node interval is traced, not invented.
    bool traced_unresolved = false;
    for (const std::string& line : flow.trace()) {
        if (line.rfind("timer_unresolved_interval:", 0) == 0) {
            traced_unresolved = true;
        }
    }
    CHECK(traced_unresolved);

    // The resolved WB_Coin 0.02s looping timer fires 50 times in 1.0s.
    const std::string coin =
        "WB_Coin:ExecuteUbergraph_WB_Coin:K2Node_CreateDelegate_OutputDelegate_2";
    CHECK(flow.timer_valid(coin));
    const int fires = flow.advance_timers(1.0);
    CHECK_GT(fires, 0);
    for (const FlowTimer& t : flow.timers()) {
        if (t.name == coin) {
            CHECK_EQ(t.fire_count, 50);
            CHECK(t.looping);
        }
    }
    CHECK_EQ(flow.timer_events().size(), static_cast<std::size_t>(fires));

    // Explicit timer setup: one-shot, looping, max_once_per_frame.
    REQUIRE(flow.set_timer("test.oneshot", 0.5, false, false));
    CHECK(flow.timer_valid("test.oneshot"));
    CHECK_GT(flow.advance_timers(0.2), 0);
    CHECK(flow.timer_valid("test.oneshot"));
    flow.advance_timers(0.3);
    CHECK(!flow.timer_valid("test.oneshot"));

    REQUIRE(flow.set_timer("test.loop", 0.25, true, false));
    const int before = flow.advance_timers(1.0);
    CHECK_GE(before, 4);
    CHECK(flow.timer_valid("test.loop"));
    REQUIRE(flow.clear_timer("test.loop"));
    CHECK(!flow.timer_valid("test.loop"));
    CHECK(flow.clear_timer("test.loop"));  // known-but-inactive timer still found
    CHECK(!flow.timer_valid("test.loop"));
    CHECK(!flow.clear_timer("no_such_timer"));

    REQUIRE(flow.set_timer("test.once_frame", 0.016, true, true));
    int once_before = -1;
    for (const FlowTimer& t : flow.timers()) {
        if (t.name == "test.once_frame") {
            once_before = t.fire_count;
        }
    }
    CHECK_EQ(once_before, 0);
    // One advance_timers call is one frame: max_once_per_frame timers fire at
    // most once, while ordinary looping timers keep firing on their interval.
    const int frame_fires = flow.advance_timers(1.0);
    CHECK_GT(frame_fires, 1);
    int once_after = -1;
    for (const FlowTimer& t : flow.timers()) {
        if (t.name == "test.once_frame") {
            once_after = t.fire_count;
            CHECK_NEAR(t.remaining, 0.016, 1e-9);
        }
    }
    CHECK_EQ(once_after - once_before, 1);
    CHECK(flow.timer_valid("test.once_frame"));

    CHECK(!flow.set_timer("", 1.0, false));
    CHECK(!flow.set_timer("bad", 0.0, false));
    CHECK_EQ(flow.advance_timers(-1.0), 0);

    // Re-arm the recovered sites (the advances above expired the one-shot
    // timer), then resolve the Blueprint-node timer interval explicitly.
    CHECK(flow.arm_recovered_timers() == 5);
    std::vector<std::string> unresolved_names;
    for (const FlowTimer& t : flow.timers()) {
        if (!t.interval_resolved) {
            unresolved_names.push_back(t.name);
        }
    }
    CHECK_EQ(unresolved_names.size(), static_cast<std::size_t>(1));
    for (const std::string& name : unresolved_names) {
        CHECK(flow.set_timer(name, 0.1, true));
    }
    for (const FlowTimer& t : flow.timers()) {
        CHECK(t.interval_resolved);
        CHECK(t.active);
    }
    CHECK_EQ(flow.timers().size(), static_cast<std::size_t>(5));
}

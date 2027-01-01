// Headless r13 screen-manager / navigation tests over the committed x07 UI
// runtime bundle and extracted localization tables. No graphics backend or
// original game payload is required: every screen is instantiated through the
// r06 ScreenRuntime and inspected via logical controls, snapshots and traces.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <string>
#include <utility>
#include <vector>

#include "test_framework.h"
#include "ui/runtime/ui_json.h"
#include "ui/screens/screen_manager.h"
#include "ui/screens/ui_bindings.h"
#include "ui/screens/x07_bundle.h"

using namespace dg::ui;
using namespace dg::ui::screens;

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

bool init_manager(ScreenManager& manager, const ScreenManagerOptions& options = {})
{
    std::string error;
    const bool ok = manager.initialize(DG_UI_REPO_ROOT, options, &error);
    CHECK_MSG(ok, error);
    return ok;
}

void write_artifact(const char* name, const std::string& content)
{
    if (testfw::out_dir().empty()) {
        return;
    }
    std::error_code ec;
    std::filesystem::create_directories(testfw::out_dir(), ec);
    const std::string path = testfw::out_dir() + "/" + name;
    std::ofstream out(path, std::ios::binary);
    CHECK_MSG(out.good(), path);
    out << content;
    CHECK(out.good());
}

const TraceEntry* find_trace(const ScreenManager& manager, const std::string& type,
                             const std::string& action)
{
    const std::vector<TraceEntry>& trace = manager.trace();
    for (auto it = trace.rbegin(); it != trace.rend(); ++it) {
        if (it->type == type && it->action == action) {
            return &*it;
        }
    }
    return nullptr;
}

const TraceEntry* last_trace(const ScreenManager& manager)
{
    return manager.trace().empty() ? nullptr : &manager.trace().back();
}

std::string join_stack(const std::vector<std::string>& stack)
{
    std::string out;
    for (std::size_t i = 0; i < stack.size(); ++i) {
        if (i != 0) {
            out += ",";
        }
        out += stack[i];
    }
    return out;
}

bool json_parses(const std::string& text, JsonValue* out = nullptr)
{
    JsonValue value;
    std::string error;
    JsonValue* dst = out ? out : &value;
    const bool ok = parse_json(text, dst, &error);
    CHECK_MSG(ok, error);
    return ok;
}

std::string confirm_context_from_snapshot(const ScreenManager& manager)
{
    JsonValue snapshot;
    if (!json_parses(manager.snapshot_json(), &snapshot)) {
        return {};
    }
    const JsonValue* confirm = snapshot.find("confirm");
    if (!confirm || !confirm->is_object()) {
        return {};
    }
    return confirm->get_string("context");
}

std::string confirm_key_from_snapshot(const ScreenManager& manager)
{
    JsonValue snapshot;
    if (!json_parses(manager.snapshot_json(), &snapshot)) {
        return {};
    }
    const JsonValue* confirm = snapshot.find("confirm");
    if (!confirm || !confirm->is_object()) {
        return {};
    }
    return confirm->get_string("message_key");
}

int count_visible(const std::vector<ScreenControlView>& controls)
{
    int count = 0;
    for (const ScreenControlView& c : controls) {
        if (c.visible) {
            ++count;
        }
    }
    return count;
}

int count_focusable(const std::vector<ScreenControlView>& controls)
{
    int count = 0;
    for (const ScreenControlView& c : controls) {
        if (c.visible && c.enabled && c.focusable) {
            ++count;
        }
    }
    return count;
}

}  // namespace

TEST_CASE("r13_x07_bundle_registry_and_bindings_resolve_against_x07_data")
{
    ScreenManager manager;
    CHECK(init_manager(manager));
    CHECK(manager.ready());
    CHECK_EQ(manager.active_screen_id(), std::string("boot"));
    CHECK_EQ(join_stack(manager.stack()), std::string("boot"));
    CHECK(manager.layout_loaded());
    CHECK_EQ(manager.layout_load_error(), std::string(""));
    CHECK(!manager.quit_requested());

    // x07 committed derived bundle inventory.
    const X07Bundle& x07 = manager.x07();
    CHECK_EQ(x07.schema(), std::string("dgps4.ui_runtime_bundle/1"));
    CHECK_EQ(x07.screens().size(), static_cast<std::size_t>(17));
    CHECK_EQ(x07.packages().size(), static_cast<std::size_t>(101));
    CHECK_EQ(x07.widget_count(), static_cast<std::size_t>(1028));
    CHECK_EQ(x07.text_count(), static_cast<std::size_t>(279));
    CHECK_EQ(x07.dynamic_binding_count(), static_cast<std::size_t>(31));
    CHECK_EQ(x07.focusable_widget_count(), static_cast<std::size_t>(153));
    CHECK_EQ(x07.navigation_widget_count(), static_cast<std::size_t>(14));
    CHECK_EQ(x07.navigation_rules_extracted_count(), static_cast<std::size_t>(0));
    CHECK_EQ(x07.languages().size(), static_cast<std::size_t>(15));
    CHECK(x07.find_screen("title") != nullptr);
    CHECK(x07.find_package("WB_Title") != nullptr);
    CHECK(x07.find_package("WB_Setting_Confirm") != nullptr);
    CHECK(!x07.has_text_key("UI", "SYS_05BTN_END_000"));
    CHECK(x07.has_text_key("UI", "SYS_05BTN_TTL_000"));
    CHECK(x07.has_text_key("Trick", "SYS_00TRK_00_01"));

    // Extracted localization tables loaded by the manager (UI/System/Trick).
    CHECK_EQ(manager.catalog().localization().entry_count("UI"), static_cast<std::size_t>(172));
    CHECK_EQ(manager.catalog().localization().entry_count("System"),
             static_cast<std::size_t>(33));
    CHECK_EQ(manager.catalog().localization().entry_count("Trick"), static_cast<std::size_t>(72));
    CHECK_EQ(manager.catalog().localization().resolve("UI", "SYS_05BTN_END_000", "en"),
             std::string("Title Screen"));
    CHECK_EQ(manager.catalog().localization().resolve("UI", "SYS_05BTN_SET_060", "en"),
             std::string("Apply settings?"));

    // r13 screen registry: 18 screen defs, 20 layout refs (18 primary), 60 controls.
    const std::vector<ScreenDef>& defs = screen_defs();
    CHECK_EQ(defs.size(), static_cast<std::size_t>(18));
    int total_controls = 0;
    int total_layouts = 0;
    int primary_layouts = 0;
    int multi_layout_screens = 0;
    for (std::size_t i = 0; i < defs.size(); ++i) {
        const ScreenDef& def = defs[i];
        CHECK(!def.id.empty());
        CHECK(find_screen_def(def.id) == &def);
        for (std::size_t j = 0; j < i; ++j) {
            CHECK_NE(def.id, defs[j].id);
        }
        total_controls += static_cast<int>(def.controls.size());
        total_layouts += static_cast<int>(def.layouts.size());
        if (def.layouts.size() > 1) {
            ++multi_layout_screens;
        }
        int primaries = 0;
        for (const LayoutRef& layout : def.layouts) {
            CHECK(x07.find_package(layout.package) != nullptr);
            if (layout.primary) {
                ++primaries;
                ++primary_layouts;
            }
        }
        CHECK_EQ(primaries, 1);
        CHECK(!def.evidence.empty());
    }
    CHECK_EQ(total_controls, 60);
    CHECK_EQ(total_layouts, 20);
    CHECK_EQ(primary_layouts, 18);
    CHECK_EQ(multi_layout_screens, 2);
    const ScreenDef* boot = find_screen_def("boot");
    const ScreenDef* title = find_screen_def("title");
    const ScreenDef* settings = find_screen_def("settings");
    const ScreenDef* game_menu_quit = find_screen_def("game_menu_quit");
    const ScreenDef* game_over = find_screen_def("game_over");
    const ScreenDef* choice_simple = find_screen_def("choice_simple");
    CHECK(boot != nullptr && title != nullptr && settings != nullptr);
    CHECK(game_menu_quit != nullptr && game_over != nullptr && choice_simple != nullptr);
    CHECK_EQ(title->controls.size(), static_cast<std::size_t>(11));
    CHECK_EQ(settings->controls.size(), static_cast<std::size_t>(21));
    CHECK_EQ(game_over->layouts.size(), static_cast<std::size_t>(2));
    CHECK_EQ(choice_simple->layouts.size(), static_cast<std::size_t>(2));
    CHECK(!boot->interactive && !boot->has_focus);
    CHECK(!game_menu_quit->interactive && game_menu_quit->controls.empty());
    CHECK(!game_over->layouts[1].primary);
    CHECK_EQ(game_over->layouts[1].package, std::string("WB_Choise"));
    CHECK_EQ(choice_simple->layouts[1].package, std::string("WB_ChoiseSimpleButton"));

    // Binding report: every screen/layout/control/text/delegate resolves.
    const BindingReport& bindings = manager.bindings();
    CHECK_EQ(bindings.total, 328);
    CHECK_EQ(bindings.resolved, 328);
    CHECK_EQ(bindings.runtime_resolved, 2);
    CHECK_EQ(bindings.unresolved, 0);
    CHECK(bindings.failures().empty());
    CHECK_EQ(bindings.summary_line(),
             std::string("bindings: 328 total, 328 resolved (2 runtime-only string-table), 0 unresolved"));
    CHECK_EQ(bindings.count_kind(BindingKind::ScreenGroup, true), 17);
    CHECK_EQ(bindings.count_kind(BindingKind::ScreenPackage, true), 153);
    CHECK_EQ(bindings.count_kind(BindingKind::Focusable, true), 55);
    CHECK_EQ(bindings.count_kind(BindingKind::Delegate, true), 16);
    int runtime_only = 0;
    for (const ResolvedBinding& b : bindings.bindings) {
        CHECK(b.ok());
        if (b.status == BindingStatus::ResolvedRuntimeText) {
            ++runtime_only;
            CHECK_EQ(b.spec.key, std::string("SYS_05BTN_END_000"));
            CHECK_EQ(b.resolved_text, std::string("Title Screen"));
        }
    }
    CHECK_EQ(runtime_only, 2);

    // Without the localization store the two runtime-only UI table keys fail.
    X07Bundle standalone;
    std::string err;
    CHECK_MSG(standalone.load_file(std::string(DG_UI_REPO_ROOT) +
                                       "/analysis/ui/runtime/ui_layouts_bundle.json",
                                   &err),
              err);
    const BindingReport no_loc = resolve_bindings(standalone, nullptr, "en");
    CHECK_EQ(no_loc.total, 328);
    CHECK_EQ(no_loc.resolved, 326);
    CHECK_EQ(no_loc.runtime_resolved, 0);
    CHECK_EQ(no_loc.unresolved, 2);
    CHECK_EQ(no_loc.failures().size(), static_cast<std::size_t>(2));
    for (const ResolvedBinding* failure : no_loc.failures()) {
        CHECK_EQ(failure->spec.key, std::string("SYS_05BTN_END_000"));
        CHECK(failure->status == BindingStatus::MissingTextKey);
    }

    // Unknown-item register: 19 structured open items with unique ids.
    const std::vector<UnknownItem>& unknown = known_unknown_items();
    CHECK_EQ(unknown.size(), static_cast<std::size_t>(19));
    bool has_nav_rules = false;
    bool has_focus_policy = false;
    for (std::size_t i = 0; i < unknown.size(); ++i) {
        CHECK(!unknown[i].id.empty());
        CHECK(!unknown[i].area.empty());
        CHECK(!unknown[i].description.empty());
        CHECK(!unknown[i].evidence.empty());
        CHECK(!unknown[i].next_step.empty());
        for (std::size_t j = 0; j < i; ++j) {
            CHECK_NE(unknown[i].id, unknown[j].id);
        }
        has_nav_rules = has_nav_rules || unknown[i].id == "nav.rules_not_serialized";
        has_focus_policy = has_focus_policy || unknown[i].id == "nav.focus_order_policy";
    }
    CHECK(has_nav_rules);
    CHECK(has_focus_policy);

    // Reports are valid JSON with stable schema names.
    JsonValue json;
    CHECK(json_parses(bindings.to_json(), &json));
    CHECK(json.is_object());
    CHECK_EQ(json.get_string("schema"), std::string("dgps4.ui_bindings_report/1"));
    const JsonValue* summary = json.find("summary");
    CHECK(summary != nullptr && summary->is_object());
    CHECK_EQ(summary->get_int("total"), 328);
    CHECK_EQ(summary->get_int("unresolved"), 0);
    const std::string unknown_json = unknown_items_json();
    CHECK(json_parses(unknown_json, &json));
    CHECK_EQ(json.get_string("schema"), std::string("dgps4.ui_unknown_items/1"));
    CHECK_EQ(json.get_int("count"), 19);

    write_artifact("r13_bindings_report.json", bindings.to_json());
    write_artifact("r13_unknown_items.json", unknown_json);
}

TEST_CASE("r13_all_screens_instantiate_layouts_and_controls")
{
    ScreenManager manager;
    CHECK(init_manager(manager));

    // Boot is active from start().
    CHECK_EQ(manager.active_screen_id(), std::string("boot"));
    CHECK(manager.layout_loaded());
    CHECK(manager.active_runtime() != nullptr);
    CHECK(manager.active_runtime()->model().source == "extracted");
    CHECK_EQ(manager.active_runtime()->model().source_asset, std::string("WB_Boot"));
    CHECK(manager.active_controls().empty());

    int total_nodes = 0;
    for (const ScreenDef& def : screen_defs()) {
        if (def.id == "boot") {
            total_nodes += manager.active_runtime() ? manager.active_runtime()->node_count() : 0;
            continue;
        }
        CHECK_MSG(manager.open_screen(def.id), "open_screen failed: " + def.id);
        CHECK_EQ(manager.active_screen_id(), def.id);
        CHECK(manager.active_screen_def() == &def);
        CHECK(manager.layout_loaded());
        CHECK_EQ(manager.layout_load_error(), std::string(""));
        const ScreenRuntime* runtime = manager.active_runtime();
        CHECK(runtime != nullptr);
        if (!runtime) {
            continue;
        }
        CHECK(runtime->model().source == "extracted");
        CHECK_GT(runtime->node_count(), 0);
        if (!def.layouts.empty()) {
            CHECK_EQ(runtime->model().source_asset, def.layouts.front().package);
        }
        total_nodes += runtime->node_count();

        const std::vector<ScreenControlView> controls = manager.active_controls();
        CHECK_EQ(controls.size(), def.controls.size());
        for (const ScreenControlView& control : controls) {
            CHECK(!control.action.empty());
            CHECK(!control.package.empty());
            CHECK(!control.widget.empty());
            CHECK(control.runtime_target_present);
            CHECK(!control.runtime_target.empty());
        }
    }
    CHECK_EQ(total_nodes, 837);  // boot 12 + 17 non-boot primary layouts

    // Auxiliary runtime templates are loaded and reported for the two screens
    // with secondary packages (WB_Choise overlay, WB_ChoiseSimpleButton item).
    CHECK(manager.open_screen("game_over"));
    std::string snapshot = manager.snapshot_json();
    CHECK(snapshot.find("\"aux_layouts\":[{\"asset\":\"WB_Choise\",\"loaded\":true") !=
          std::string::npos);
    CHECK(snapshot.find("\"node_count\":29") != std::string::npos);
    CHECK(manager.open_screen("choice_simple"));
    snapshot = manager.snapshot_json();
    CHECK(snapshot.find("\"aux_layouts\":[{\"asset\":\"WB_ChoiseSimpleButton\",\"loaded\":true") !=
          std::string::npos);
    CHECK(snapshot.find("\"node_count\":2") != std::string::npos);
    CHECK(snapshot.find("\"node_count\":3") != std::string::npos);

    // Incomplete layout is still loadable and logically non-interactive.
    CHECK(manager.open_screen("game_menu_quit"));
    CHECK(manager.layout_loaded());
    CHECK(manager.active_controls().empty());
    CHECK(!manager.activate("anything"));
    CHECK_EQ(manager.stats().rejected, 1);
    const TraceEntry* rejected = last_trace(manager);
    CHECK(rejected != nullptr);
    CHECK_EQ(rejected->type, std::string("reject"));
    CHECK_EQ(rejected->fields.at("code"), std::string("screen_not_interactive"));
}

TEST_CASE("r13_title_guard_labels_and_logical_focus_navigation")
{
    ScreenManager manager;
    CHECK(init_manager(manager));
    CHECK(manager.handle_event("boot_finished"));
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title"));
    CHECK(manager.layout_loaded());

    const std::vector<ScreenControlView> controls = manager.active_controls();
    CHECK_EQ(controls.size(), static_cast<std::size_t>(11));
    CHECK_EQ(manager.focused_action(), std::string("new_game"));

    ScreenControlView view;
    CHECK(manager.find_control("new_game", &view));
    CHECK_EQ(view.label, std::string("New Game"));
    CHECK_EQ(view.label_source, std::string("localization:UI"));
    CHECK_EQ(view.label_key, std::string("SYS_05BTN_TTL_000"));
    CHECK(view.visible && view.enabled && view.focusable && view.default_focus && view.focused);
    CHECK(view.runtime_target_present && view.runtime_focusable);
    CHECK_EQ(view.runtime_target, std::string("Root/VerticalBox_0/Button_NewGame/NavButton"));
    CHECK_EQ(manager.active_runtime()->focused(),
             manager.active_runtime()->find_node(view.runtime_target));
    CHECK(manager.active_runtime()->can_focus(manager.active_runtime()->focused()));

    CHECK(manager.find_control("continue", &view));
    CHECK_EQ(view.label, std::string("Continue"));
    CHECK(view.visible);
    CHECK(!view.enabled && !view.focusable);
    CHECK(!view.focused);
    CHECK(view.runtime_target_present && view.runtime_focusable);

    CHECK(manager.find_control("challenge", &view));
    CHECK_EQ(view.label, std::string("99 Showdowns in Hell"));
    CHECK(!view.visible && !view.enabled && !view.focusable);
    CHECK(view.runtime_target_present);
    CHECK(!view.runtime_focusable);  // x07 Button_Challenge is Collapsed in WB_Title

    CHECK(manager.find_control("issue", &view));
    CHECK_EQ(view.label, std::string("Report a Bug"));
    CHECK_EQ(view.label_source, std::string("localization:UI"));
    CHECK_EQ(view.label_key, std::string("SYS_05BTN_TTL_060"));
    CHECK(manager.find_control("credits", &view));
    CHECK_EQ(view.label, std::string("CREDITS"));
    CHECK(manager.find_control("stream_guide", &view));
    CHECK_EQ(view.label, std::string("streaming guidelines"));
    CHECK(manager.find_control("delete_save", &view));
    CHECK_EQ(view.label, std::string("Delete Save Data"));

    // Guarded hidden/disabled controls are rejected rather than focused.
    CHECK(!manager.focus_control("continue"));
    CHECK_EQ(manager.stats().rejected, 1);
    CHECK_EQ(find_trace(manager, "reject", "continue")->fields.at("code"),
             std::string("disabled_control"));
    CHECK(!manager.focus_control("challenge"));
    CHECK_EQ(find_trace(manager, "reject", "challenge")->fields.at("code"),
             std::string("hidden_control"));
    CHECK(!manager.activate("continue"));
    CHECK(!manager.focus_control("does_not_exist"));

    // With no save and challenge locked, next skips Continue and Challenge.
    CHECK(manager.focus_next());
    CHECK_EQ(manager.focused_action(), std::string("setting"));
    CHECK_EQ(manager.active_runtime()->focused(),
             manager.active_runtime()->find_node("Root/VerticalBox_0/Button_Setting/NavButton"));

    // Direction aliases map to forward/backward logical traversal.
    CHECK(manager.focus_left());
    CHECK_EQ(manager.focused_action(), std::string("new_game"));
    CHECK(manager.focus_right());
    CHECK_EQ(manager.focused_action(), std::string("setting"));
    CHECK(manager.focus_down());
    CHECK_EQ(manager.focused_action(), std::string("exit"));
    CHECK(manager.focus_up());
    CHECK_EQ(manager.focused_action(), std::string("setting"));
    CHECK(manager.focus_prev());
    CHECK_EQ(manager.focused_action(), std::string("new_game"));
    CHECK(manager.focus_prev());  // wraps to last eligible control
    CHECK_EQ(manager.focused_action(), std::string("delete_save"));
    CHECK_EQ(manager.active_runtime()->focused(),
             manager.active_runtime()->find_node("Root/Button_DeleteSaveGame/NavButton"));
    CHECK(manager.focus_next());  // wraps to first
    CHECK_EQ(manager.focused_action(), std::string("new_game"));

    // Unlock save + challenge; Continue becomes enabled and Challenge visible.
    manager.set_state("has_save", StateValue::make_bool(true));
    CHECK(manager.find_control("continue", &view));
    CHECK(view.visible && view.enabled && view.focusable);
    manager.set_state("challenge_unlocked", StateValue::make_bool(true));
    CHECK(manager.find_control("challenge", &view));
    CHECK(view.visible && view.enabled && view.focusable);
    CHECK(!view.runtime_focusable);  // collapsed layout cannot mirror runtime focus

    CHECK(manager.focus_control("challenge"));
    CHECK_EQ(manager.focused_action(), std::string("challenge"));
    CHECK_EQ(manager.active_runtime()->focused(), -1);  // logical fallback recorded
    CHECK(manager.focus_next());
    CHECK_EQ(manager.focused_action(), std::string("setting"));
    CHECK_GE(manager.active_runtime()->focused(), 0);

    // Order over eligible controls: new_game, continue, challenge, setting, ...
    CHECK(manager.focus_control("new_game"));
    CHECK(manager.focus_next());
    CHECK_EQ(manager.focused_action(), std::string("continue"));
    CHECK(manager.focus_next());
    CHECK_EQ(manager.focused_action(), std::string("challenge"));
    CHECK(manager.focus_next());
    CHECK_EQ(manager.focused_action(), std::string("setting"));
}

TEST_CASE("r13_new_game_difficulty_confirm_delete_and_exit_flows")
{
    ScreenManager manager;
    CHECK(init_manager(manager));
    CHECK(manager.handle_event("boot_finished"));

    // No-save New Game -> DifficultySelect directly; Card_Normal preselected.
    CHECK(manager.activate("new_game"));
    CHECK_EQ(manager.active_screen_id(), std::string("difficulty_select"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title,difficulty_select"));
    CHECK(manager.layout_loaded());
    CHECK_EQ(manager.focused_action(), std::string("card_normal"));
    CHECK(manager.state_bool("difficulty_selected", false));
    CHECK_EQ(manager.state_string("difficulty"), std::string("normal"));
    ScreenControlView view;
    CHECK(manager.find_control("card_normal", &view));
    CHECK_EQ(view.label, std::string("[Straight]"));
    CHECK_EQ(view.label_source, std::string("localization:UI"));
    CHECK(manager.find_control("card_hard", &view));
    CHECK_EQ(view.label, std::string("[Strong]"));
    CHECK(manager.find_control("yes", &view));
    CHECK(view.enabled && view.focusable);
    CHECK_EQ(view.label, std::string("Confirm"));
    CHECK(manager.find_control("no", &view));
    CHECK_EQ(view.label, std::string("Back"));

    CHECK(manager.activate("card_hard"));
    CHECK_EQ(manager.state_string("difficulty"), std::string("hard"));
    CHECK_EQ(manager.focused_action(), std::string("card_hard"));
    CHECK(manager.activate("yes"));
    CHECK_EQ(manager.active_screen_id(), std::string("main_hud"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud"));
    CHECK(manager.layout_loaded());
    CHECK(manager.state_bool("in_game", false));
    CHECK_EQ(manager.state_string("current_level"), std::string("LV_Sandbox_MainGame"));
    CHECK_EQ(manager.state_string("last_level_options"), std::string("From=NewGame?"));
    CHECK_EQ(manager.state_string("last_level_entry"), std::string("new_game"));
    CHECK_EQ(manager.state_string("selected_difficulty"), std::string("hard"));
    CHECK_EQ(manager.focused_action(), std::string(""));
    const TraceEntry* level = find_trace(manager, "event", "level_start");
    CHECK(level != nullptr);
    CHECK_EQ(level->fields.at("level"), std::string("LV_Sandbox_MainGame"));
    CHECK_EQ(level->fields.at("options"), std::string("From=NewGame?"));
    CHECK_EQ(level->fields.at("difficulty"), std::string("hard"));
    CHECK_EQ(level->fields.at("start_new_game_with_difficulty"), std::string("true"));
    CHECK(manager.active_runtime() != nullptr);
    CHECK_EQ(manager.active_runtime()->focused(), -1);

    // Restart -> save exists path: New Game -> confirm dialog -> difficulty or back.
    manager.start();
    CHECK_EQ(manager.active_screen_id(), std::string("boot"));
    CHECK(manager.handle_event("boot_finished"));
    manager.set_state("has_save", StateValue::make_bool(true));
    CHECK(manager.activate("new_game"));
    CHECK_EQ(manager.active_screen_id(), std::string("settings_confirm"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title,settings_confirm"));
    CHECK_EQ(manager.focused_action(), std::string("yes"));
    CHECK_EQ(confirm_context_from_snapshot(manager), std::string("new_game"));
    CHECK_EQ(confirm_key_from_snapshot(manager), std::string("SYS_05BTN_TTL_080"));
    const int msg_node =
        manager.active_runtime()->find_node("CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText");
    CHECK_GE(msg_node, 0);
    const std::string msg = manager.active_runtime()->node_text(msg_node);
    CHECK(!msg.empty());
    CHECK_EQ(msg, manager.catalog().localization().resolve("UI", "SYS_05BTN_TTL_080", "en"));
    CHECK(manager.activate("no"));
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title"));
    CHECK_EQ(confirm_context_from_snapshot(manager), std::string(""));
    CHECK(manager.state_bool("has_save", false));

    CHECK(manager.activate("new_game"));
    CHECK(manager.activate("yes"));
    CHECK_EQ(manager.active_screen_id(), std::string("difficulty_select"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title,difficulty_select"));
    CHECK_EQ(manager.state_string("difficulty"), std::string("normal"));
    CHECK(manager.activate("no"));
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title"));

    // Delete Save Data confirm clears both save flags and disables Continue.
    manager.set_state("has_challenge_save", StateValue::make_bool(true));
    CHECK(manager.activate("delete_save"));
    CHECK_EQ(manager.active_screen_id(), std::string("settings_confirm"));
    CHECK_EQ(confirm_context_from_snapshot(manager), std::string("delete_save"));
    CHECK_EQ(confirm_key_from_snapshot(manager), std::string("SYS_05BTN_TTL_071"));
    CHECK(manager.activate("yes"));
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK(!manager.state_bool("has_save", true));
    CHECK(!manager.state_bool("has_challenge_save", true));
    CHECK(manager.find_control("continue", &view));
    CHECK(!view.enabled && !view.focusable);
    CHECK_EQ(confirm_context_from_snapshot(manager), std::string(""));

    // Exit confirm: No stays on title, Yes sets quit_requested and logs QuitGame.
    CHECK(manager.activate("exit"));
    CHECK_EQ(confirm_context_from_snapshot(manager), std::string("exit"));
    CHECK_EQ(confirm_key_from_snapshot(manager), std::string("SYS_05BTN_TTL_090"));
    CHECK(manager.activate("no"));
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK(!manager.quit_requested());
    CHECK(manager.activate("exit"));
    CHECK(manager.activate("yes"));
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title"));
    CHECK(manager.quit_requested());
    const TraceEntry* quit = find_trace(manager, "quit", "yes");
    CHECK(quit != nullptr);
    CHECK_EQ(quit->fields.at("verb"), std::string("QuitGame"));
    CHECK_EQ(quit->fields.at("context"), std::string("exit"));
    manager.start();
    CHECK(!manager.quit_requested());
    CHECK_EQ(manager.active_screen_id(), std::string("boot"));
}

TEST_CASE("r13_settings_tabs_rows_reset_and_apply_confirm")
{
    ScreenManager manager;
    CHECK(init_manager(manager));
    CHECK(manager.handle_event("boot_finished"));
    CHECK(manager.activate("setting"));
    CHECK_EQ(manager.active_screen_id(), std::string("settings"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title,settings"));
    CHECK(manager.layout_loaded());

    std::vector<ScreenControlView> controls = manager.active_controls();
    CHECK_EQ(controls.size(), static_cast<std::size_t>(21));
    CHECK_EQ(count_visible(controls), 17);
    CHECK_EQ(count_focusable(controls), 17);
    CHECK_EQ(manager.focused_action(), std::string("tab_basic"));
    ScreenControlView view;
    CHECK(manager.find_control("tab_basic", &view));
    CHECK_EQ(view.label, std::string("General Settings"));
    CHECK(manager.find_control("tab_sound", &view));
    CHECK_EQ(view.label, std::string("Sound Settings"));
    CHECK(manager.find_control("tab_language", &view));
    CHECK_EQ(view.label, std::string("Language Settings"));
    CHECK(manager.find_control("row_quality", &view));
    CHECK(view.visible && view.focusable);
    CHECK(manager.find_control("row_volume_master", &view));
    CHECK(!view.visible && !view.focusable);

    const ScreenDef* settings_def = find_screen_def("settings");
    CHECK(settings_def != nullptr);
    int rows = 0;
    for (const ControlDef& def : settings_def->controls) {
        if (def.action.rfind("row_", 0) == 0) {
            ++rows;
            const StateValue v = manager.state("setting." + def.action);
            CHECK(v.type == StateValue::Type::Number);
            CHECK_NEAR(v.number_value, 0.0, 1e-9);
        }
    }
    CHECK_EQ(rows, 15);

    // Sound tab switches runtime UINavSwitcher and filters row visibility.
    CHECK(manager.activate("tab_sound"));
    CHECK_EQ(manager.state_string("settings_page"), std::string("sound"));
    CHECK_EQ(manager.focused_action(), std::string("tab_sound"));
    controls = manager.active_controls();
    CHECK_EQ(count_visible(controls), 10);
    CHECK_EQ(count_focusable(controls), 10);
    CHECK(manager.find_control("row_quality", &view));
    CHECK(!view.visible && !view.focusable);
    CHECK(manager.find_control("row_volume_master", &view));
    CHECK(view.visible && view.focusable);
    const int sound_idx = manager.active_runtime()->find_node(
        "Root/PanelOverlay/Content/UINavSwitcher/PageSound/ColSoundLeft/Row_VolumeMaster/Overlay_Root/NavButton");
    const int basic_idx = manager.active_runtime()->find_node(
        "Root/PanelOverlay/Content/UINavSwitcher/PageBasic/ColBasicLeft/Row_Quality/NavButton");
    CHECK_GE(sound_idx, 0);
    CHECK_GE(basic_idx, 0);
    CHECK(manager.active_runtime()->can_focus(sound_idx));
    CHECK(!manager.active_runtime()->can_focus(basic_idx));

    CHECK(manager.focus_next());
    CHECK_EQ(manager.focused_action(), std::string("tab_language"));
    CHECK(manager.focus_prev());

    // Toggle sound row twice, then set and reset all rows to 0.
    CHECK(manager.activate("row_volume_master"));
    CHECK_EQ(manager.focused_action(), std::string("row_volume_master"));
    CHECK_NEAR(manager.state("setting.row_volume_master").number_value, 1.0, 1e-9);
    CHECK(manager.activate("row_volume_master"));
    CHECK_NEAR(manager.state("setting.row_volume_master").number_value, 0.0, 1e-9);
    CHECK(manager.activate("row_volume_master"));
    CHECK_NEAR(manager.state("setting.row_volume_master").number_value, 1.0, 1e-9);
    CHECK(manager.activate("reset_defaults"));
    for (const ControlDef& def : settings_def->controls) {
        if (def.action.rfind("row_", 0) == 0) {
            CHECK_NEAR(manager.state("setting." + def.action).number_value, 0.0, 1e-9);
        }
    }

    // Language page has no extracted option rows: only tabs/reset/decide/back.
    CHECK(manager.activate("tab_language"));
    CHECK_EQ(manager.state_string("settings_page"), std::string("language"));
    controls = manager.active_controls();
    CHECK_EQ(count_visible(controls), 6);
    CHECK_EQ(count_focusable(controls), 6);
    CHECK(manager.find_control("row_quality", &view));
    CHECK(!view.visible);
    CHECK(manager.find_control("row_volume_master", &view));
    CHECK(!view.visible);
    CHECK_EQ(manager.focused_action(), std::string("tab_language"));
    CHECK(manager.focus_next());
    CHECK_EQ(manager.focused_action(), std::string("reset_defaults"));

    // Back to basic; toggle two rows; confirm No via back(), then Yes apply.
    CHECK(manager.activate("tab_basic"));
    CHECK_EQ(count_visible(manager.active_controls()), 17);
    CHECK(manager.activate("row_quality"));
    CHECK(manager.activate("row_look_invert"));
    CHECK_NEAR(manager.state("setting.row_quality").number_value, 1.0, 1e-9);
    CHECK_NEAR(manager.state("setting.row_look_invert").number_value, 1.0, 1e-9);
    CHECK(manager.activate("decide"));
    CHECK_EQ(manager.active_screen_id(), std::string("settings_confirm"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title,settings,settings_confirm"));
    CHECK_EQ(confirm_context_from_snapshot(manager), std::string("settings"));
    CHECK_EQ(confirm_key_from_snapshot(manager), std::string("SYS_05BTN_SET_060"));
    const int msg_node =
        manager.active_runtime()->find_node("CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText");
    CHECK_GE(msg_node, 0);
    CHECK_EQ(manager.active_runtime()->node_text(msg_node), std::string("Apply settings?"));
    CHECK(!manager.state_bool("settings_applied", false));
    CHECK(manager.back());  // back_action "no"
    CHECK_EQ(manager.active_screen_id(), std::string("settings"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title,settings"));
    CHECK(!manager.state_bool("settings_applied", false));
    CHECK_EQ(confirm_context_from_snapshot(manager), std::string(""));
    CHECK_NEAR(manager.state("setting.row_quality").number_value, 1.0, 1e-9);

    CHECK(manager.activate("decide"));
    CHECK(manager.activate("yes"));
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title"));
    CHECK(manager.state_bool("settings_applied", false));
    CHECK(find_trace(manager, "state", "settings_applied") != nullptr);
    CHECK(manager.find_control("new_game", &view));
    CHECK_EQ(confirm_context_from_snapshot(manager), std::string(""));

    // Settings values persist when reopened; Back closes without applying.
    manager.set_state("settings_applied", StateValue::make_bool(false));
    CHECK(manager.activate("setting"));
    CHECK_EQ(manager.focused_action(), std::string("tab_basic"));
    CHECK_NEAR(manager.state("setting.row_quality").number_value, 1.0, 1e-9);
    CHECK(manager.back());
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK(!manager.state_bool("settings_applied", false));

    // Confirm Yes from the in-game menu returns to game_menu instead of title.
    CHECK(manager.replace_root("main_hud", "test_gameplay"));
    CHECK(manager.activate("open_game_menu"));
    CHECK(manager.activate("setting"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,game_menu,settings"));
    CHECK(manager.activate("decide"));
    CHECK(manager.activate("yes"));
    CHECK_EQ(manager.active_screen_id(), std::string("game_menu"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,game_menu"));
    CHECK(manager.state_bool("settings_applied", false));
}

TEST_CASE("r13_challenge_continue_choice_and_choice_simple_flows")
{
    ScreenManager manager;
    CHECK(init_manager(manager));
    CHECK(manager.handle_event("boot_finished"));
    manager.set_state("has_save", StateValue::make_bool(true));
    manager.set_state("has_challenge_save", StateValue::make_bool(true));
    manager.set_state("challenge_unlocked", StateValue::make_bool(true));
    manager.set_state("challenge_map_options", StateValue::make_string("ChallengeMapOpt"));
    manager.set_state("choice_option_label", StateValue::make_string("Challenge Continue"));

    // Continue with challenge save -> WB_ChoiseSimple ChallengeChoice.
    CHECK(manager.activate("continue"));
    CHECK_EQ(manager.active_screen_id(), std::string("choice_simple"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title,choice_simple"));
    CHECK(manager.layout_loaded());
    CHECK_EQ(manager.focused_action(), std::string("option"));
    ScreenControlView view;
    CHECK(manager.find_control("option", &view));
    CHECK_EQ(view.label, std::string("Challenge Continue"));
    CHECK_EQ(view.label_source, std::string("state:choice_option_label"));
    CHECK(view.focusable && view.default_focus && view.focused);
    CHECK_EQ(view.runtime_target, std::string("SizeBox_0/NavButton"));
    CHECK(view.runtime_target_present && view.runtime_focusable);
    CHECK(manager.find_control("new_game", &view));
    CHECK_EQ(view.label, std::string("New Game"));
    CHECK_EQ(view.label_source, std::string("runtime_text:UI"));
    CHECK_EQ(view.label_key, std::string("SYS_05BTN_TTL_000"));
    CHECK(view.focusable && !view.focused);
    CHECK_EQ(view.runtime_target, std::string("SizeBox_0/NavButton"));
    CHECK(manager.active_runtime()->focused() == -1);  // primary WB_ChoiseSimple has no focus target

    JsonValue snapshot;
    CHECK(json_parses(manager.snapshot_json(), &snapshot));
    const JsonValue* screen = snapshot.find("screen");
    CHECK(screen != nullptr && screen->is_object());
    const JsonValue* aux = screen->find("aux_layouts");
    CHECK(aux != nullptr && aux->is_array() && aux->array_items.size() == 1);
    CHECK_EQ(aux->array_items[0].get_string("asset"), std::string("WB_ChoiseSimpleButton"));
    CHECK_EQ(aux->array_items[0].get_string("runtime_focus"), std::string("SizeBox_0/NavButton"));

    CHECK(manager.focus_next());
    CHECK_EQ(manager.focused_action(), std::string("new_game"));
    CHECK(manager.focus_prev());
    CHECK_EQ(manager.focused_action(), std::string("option"));
    CHECK(manager.activate("option"));
    CHECK_EQ(manager.active_screen_id(), std::string("main_hud"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud"));
    CHECK_EQ(manager.state_string("choice_outcome"), std::string("option"));
    CHECK_EQ(manager.state_string("last_level_options"), std::string("From=Continue?"));
    CHECK_EQ(manager.state_string("last_level_entry"), std::string("continue"));
    const TraceEntry* opted = find_trace(manager, "event", "level_start");
    CHECK(opted != nullptr);
    CHECK_EQ(opted->detail, std::string("choice_simple_option"));
    CHECK_EQ(opted->fields.at("challenge_save"), std::string("true"));

    // Title Challenge -> StartChallengeFromTitle with challenge map options.
    CHECK(manager.replace_root("title", "test"));
    manager.set_state("has_save", StateValue::make_bool(false));
    manager.set_state("challenge_unlocked", StateValue::make_bool(true));
    manager.set_state("challenge_map_options", StateValue::make_string("From=ChallengeMap?"));
    CHECK(manager.activate("challenge"));
    CHECK_EQ(manager.active_screen_id(), std::string("main_hud"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud"));
    CHECK_EQ(manager.state_string("last_level_options"), std::string("From=ChallengeMap?"));
    CHECK_EQ(manager.state_string("last_level_entry"), std::string("challenge"));
    const TraceEntry* challenge = find_trace(manager, "event", "level_start");
    CHECK(challenge != nullptr);
    CHECK_EQ(challenge->detail, std::string("title_challenge"));
    CHECK_EQ(challenge->fields.at("challenge_unlocked"), std::string("true"));

    // Event-driven ChallengeChoice without a runtime label uses policy fallback.
    CHECK(manager.replace_root("title", "test"));
    manager.set_state("choice_option_label", StateValue::make_string(""));
    manager.set_state("challenge_map_options", StateValue::make_string("ChallengeOpt"));
    CHECK(manager.handle_event("challenge_choice_requested"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title,choice_simple"));
    CHECK(manager.find_control("option", &view));
    CHECK_EQ(view.label, std::string("Challenge Continue"));
    CHECK_EQ(view.label_source, std::string("policy:challenge_continue"));
    CHECK_EQ(view.label_key, std::string("choice_option_label"));
    CHECK(manager.activate("option"));
    CHECK_EQ(manager.active_screen_id(), std::string("main_hud"));
    CHECK_EQ(manager.state_string("last_level_options"), std::string("ChallengeOpt"));
    CHECK_EQ(manager.state_string("last_level_entry"), std::string("challenge"));
    CHECK_EQ(find_trace(manager, "event", "level_start")->fields.at("challenge_choice"),
             std::string("true"));

    // ChallengeChoice New Game -> title New Game flow (save=false => difficulty).
    manager.start();
    CHECK(manager.handle_event("boot_finished"));
    manager.set_state("has_save", StateValue::make_bool(true));
    manager.set_state("has_challenge_save", StateValue::make_bool(true));
    CHECK(manager.activate("continue"));
    CHECK_EQ(manager.active_screen_id(), std::string("choice_simple"));
    manager.set_state("has_save", StateValue::make_bool(false));
    CHECK(manager.activate("new_game"));
    CHECK_EQ(manager.active_screen_id(), std::string("difficulty_select"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title,difficulty_select"));
    CHECK_EQ(manager.state_string("choice_outcome"), std::string("new_game"));
    CHECK(manager.back());  // difficulty_select no -> title
    CHECK_EQ(manager.active_screen_id(), std::string("title"));

    // In-game WB_Choise labels: runtime state overrides and x07 CDO fallback.
    CHECK(manager.replace_root("main_hud", "test"));
    manager.set_state("choice_left_label", StateValue::make_string("Left Choice"));
    manager.set_state("choice_right_label", StateValue::make_string("Right Choice"));
    CHECK(manager.handle_event("choice_requested"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,choice"));
    CHECK_EQ(manager.focused_action(), std::string("left"));
    CHECK(manager.find_control("left", &view));
    CHECK_EQ(view.label, std::string("Left Choice"));
    CHECK_EQ(view.label_source, std::string("state:choice_left_label"));
    CHECK_EQ(view.runtime_target, std::string("CanvasPanel_12/Root_Hand_Left/NavButtonLeft/NavButton"));
    CHECK(view.runtime_focusable && view.focused);
    CHECK(manager.find_control("right", &view));
    CHECK_EQ(view.label, std::string("Right Choice"));
    CHECK_EQ(view.label_source, std::string("state:choice_right_label"));
    CHECK(manager.focus_next());
    CHECK_EQ(manager.focused_action(), std::string("right"));
    CHECK(manager.activate_focused());
    CHECK_EQ(manager.active_screen_id(), std::string("main_hud"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud"));
    CHECK_EQ(manager.state_string("choice_outcome"), std::string("right"));

    CHECK(manager.handle_event("choice_requested"));
    manager.set_state("choice_left_label", StateValue::make_string(""));
    manager.set_state("choice_right_label", StateValue::make_string(""));
    CHECK(manager.find_control("left", &view));
    CHECK(!view.label.empty());
    CHECK_EQ(view.label_source, std::string("x07:default:Default__WB_Choise_C.Text_Left"));
    CHECK(manager.find_control("right", &view));
    CHECK(!view.label.empty());
    CHECK_EQ(view.label_source, std::string("x07:default:Default__WB_Choise_C.Text_Right"));
    CHECK(manager.activate("left"));
    CHECK_EQ(manager.active_screen_id(), std::string("main_hud"));
    CHECK_EQ(manager.state_string("choice_outcome"), std::string("left"));
}

TEST_CASE("r13_main_hud_game_menu_trick_list_and_confirm_flows")
{
    ScreenManager manager;
    CHECK(init_manager(manager));
    CHECK(manager.replace_root("main_hud", "test_main_hud"));
    CHECK_EQ(manager.active_screen_id(), std::string("main_hud"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud"));
    CHECK(manager.layout_loaded());
    const ScreenDef* hud_def = find_screen_def("main_hud");
    CHECK(hud_def != nullptr);
    CHECK(hud_def->interactive && !hud_def->has_focus);
    CHECK(manager.focused_action().empty());

    ScreenControlView view;
    CHECK(manager.find_control("open_game_menu", &view));
    CHECK(view.visible && view.enabled);
    CHECK(!view.focusable && !view.default_focus);
    CHECK_EQ(view.label, std::string(""));
    CHECK_EQ(view.label_source, std::string(""));
    CHECK(view.runtime_target_present);
    CHECK(!view.runtime_focusable);
    CHECK_EQ(view.runtime_target, std::string("CanvasPanel_0/GameMenuOpenButton"));

    // bBlocksGameMenu=true rejects opening the game menu (DrawCard/Cheer gate).
    manager.set_state("blocks_game_menu", StateValue::make_bool(true));
    CHECK(!manager.activate("open_game_menu"));
    CHECK_EQ(manager.stats().rejected, 1);
    const TraceEntry* blocked = last_trace(manager);
    CHECK(blocked != nullptr);
    CHECK_EQ(blocked->fields.at("code"), std::string("game_menu_blocked"));
    CHECK_EQ(manager.active_screen_id(), std::string("main_hud"));
    CHECK(!manager.back());  // no back_action on main_hud
    CHECK_EQ(last_trace(manager)->fields.at("code"), std::string("no_back_action"));

    manager.set_state("blocks_game_menu", StateValue::make_bool(false));
    CHECK(manager.activate("open_game_menu"));
    CHECK_EQ(manager.active_screen_id(), std::string("game_menu"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,game_menu"));
    CHECK(manager.layout_loaded());
    CHECK_EQ(manager.focused_action(), std::string("trick_list"));
    CHECK_EQ(manager.active_controls().size(), static_cast<std::size_t>(5));
    CHECK(manager.find_control("trick_list", &view));
    CHECK_EQ(view.label, std::string("Drunken Deception"));
    CHECK_EQ(view.label_source, std::string("localization:UI"));
    CHECK(view.default_focus && view.focused);
    CHECK(manager.find_control("setting", &view));
    CHECK_EQ(view.label, std::string("Settings"));
    CHECK(manager.find_control("title_button", &view));
    CHECK_EQ(view.label, std::string("Title Screen"));
    CHECK(manager.find_control("quit_button", &view));
    CHECK_EQ(view.label, std::string("Quit Game"));
    CHECK(manager.find_control("back", &view));
    CHECK_EQ(view.label, std::string("Back"));

    // Settings from game menu stacks on top and Back returns to game menu.
    CHECK(manager.activate("setting"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,game_menu,settings"));
    CHECK(manager.activate("back"));
    CHECK_EQ(manager.active_screen_id(), std::string("game_menu"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,game_menu"));

    // Trick list.
    CHECK(manager.activate("trick_list"));
    CHECK_EQ(manager.active_screen_id(), std::string("trick_list"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,game_menu,trick_list"));
    CHECK(manager.layout_loaded());
    CHECK_EQ(manager.focused_action(), std::string("back"));
    CHECK(manager.find_control("back", &view));
    CHECK_EQ(view.label, std::string("Back"));
    CHECK(view.runtime_focusable && view.focused);
    CHECK(manager.back());
    CHECK_EQ(manager.active_screen_id(), std::string("game_menu"));
    CHECK_EQ(manager.focused_action(), std::string("trick_list"));

    // Title button confirm -> No stays; Yes replaces root with title.
    CHECK(manager.activate("title_button"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,game_menu,settings_confirm"));
    CHECK_EQ(confirm_context_from_snapshot(manager), std::string("game_menu_title"));
    CHECK_EQ(confirm_key_from_snapshot(manager), std::string("SYS_05BTN_MNU_040"));
    const int msg_node =
        manager.active_runtime()->find_node("CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText");
    CHECK_GE(msg_node, 0);
    CHECK_EQ(manager.active_runtime()->node_text(msg_node),
             manager.catalog().localization().resolve("UI", "SYS_05BTN_MNU_040", "en"));
    CHECK(manager.activate("no"));
    CHECK_EQ(manager.active_screen_id(), std::string("game_menu"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,game_menu"));
    CHECK_EQ(confirm_context_from_snapshot(manager), std::string(""));

    manager.set_state("in_game", StateValue::make_bool(true));
    manager.set_state("game_over_choice", StateValue::make_bool(true));
    CHECK(manager.activate("title_button"));
    CHECK(manager.activate("yes"));
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title"));
    CHECK(!manager.state_bool("in_game", true));
    CHECK(!manager.state_bool("game_over_choice", true));
    CHECK_EQ(confirm_context_from_snapshot(manager), std::string(""));

    // Quit button confirm -> Yes sets quit_requested and returns to game_menu.
    CHECK(manager.replace_root("main_hud", "test_main_hud"));
    CHECK(manager.activate("open_game_menu"));
    CHECK(manager.activate("quit_button"));
    CHECK_EQ(confirm_context_from_snapshot(manager), std::string("game_menu_quit"));
    CHECK_EQ(confirm_key_from_snapshot(manager), std::string("SYS_05BTN_MNU_041"));
    const int quit_msg_node =
        manager.active_runtime()->find_node("CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText");
    CHECK_GE(quit_msg_node, 0);
    CHECK_EQ(manager.active_runtime()->node_text(quit_msg_node),
             manager.catalog().localization().resolve("UI", "SYS_05BTN_MNU_041", "en"));
    CHECK(manager.activate("yes"));
    CHECK_EQ(manager.active_screen_id(), std::string("game_menu"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,game_menu"));
    CHECK(manager.quit_requested());
    CHECK(find_trace(manager, "quit", "yes") != nullptr);
    CHECK(manager.back());
    CHECK_EQ(manager.active_screen_id(), std::string("main_hud"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud"));
}

TEST_CASE("r13_game_over_ending_kari_and_ending_flows")
{
    ScreenManager manager;
    CHECK(init_manager(manager));
    CHECK(manager.replace_root("main_hud", "test_main_hud"));
    manager.set_state("retry_open_level_options", StateValue::make_string("From=Retry?"));
    CHECK(manager.handle_event("game_over_triggered"));
    CHECK_EQ(manager.active_screen_id(), std::string("game_over"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,game_over"));
    CHECK(manager.layout_loaded());
    CHECK(!manager.state_bool("game_over_choice", true));
    CHECK_EQ(manager.focused_action(), std::string(""));
    CHECK_EQ(manager.active_controls().size(), static_cast<std::size_t>(3));

    ScreenControlView view;
    CHECK(manager.find_control("skip", &view));
    CHECK(view.visible && view.enabled && !view.focusable);
    CHECK_EQ(view.label, std::string("Skip"));
    CHECK_EQ(view.label_source, std::string("literal"));
    CHECK(manager.find_control("title_screen", &view));
    CHECK(!view.visible && !view.focusable);
    CHECK(view.runtime_target_present);
    CHECK(!view.runtime_focusable);
    CHECK_EQ(view.label, std::string("Title Screen"));
    CHECK_EQ(view.label_source, std::string("runtime_text:UI"));
    CHECK_EQ(view.label_key, std::string("SYS_05BTN_END_000"));
    CHECK_EQ(view.runtime_target, std::string("CanvasPanel_12/Root_Hand_Left/NavButtonLeft/NavButton"));
    CHECK(manager.find_control("retry", &view));
    CHECK(!view.visible && !view.focusable);
    CHECK(view.runtime_target_present);
    CHECK(!view.runtime_focusable);
    CHECK_EQ(view.label, std::string("New Game"));
    CHECK_EQ(view.label_source, std::string("runtime_text:UI"));
    CHECK_EQ(view.label_key, std::string("SYS_05BTN_TTL_000"));

    // Timer event reveals WB_Choise; logical focus syncs to aux runtime.
    CHECK(manager.handle_event("game_over_choice_ready"));
    CHECK(manager.state_bool("game_over_choice", false));
    CHECK_EQ(manager.focused_action(), std::string("title_screen"));
    CHECK(manager.find_control("title_screen", &view));
    CHECK(view.visible && view.focusable && view.focused && view.runtime_focusable);
    CHECK_EQ(manager.active_runtime()->focused(), -1);  // primary WB_GameOver has no focus target
    JsonValue snapshot;
    CHECK(json_parses(manager.snapshot_json(), &snapshot));
    const JsonValue* screen = snapshot.find("screen");
    CHECK(screen != nullptr && screen->is_object());
    const JsonValue* aux = screen->find("aux_layouts");
    CHECK(aux != nullptr && aux->is_array() && aux->array_items.size() == 1);
    CHECK_EQ(aux->array_items[0].get_string("asset"), std::string("WB_Choise"));
    CHECK_EQ(aux->array_items[0].get_string("runtime_focus"),
             std::string("CanvasPanel_12/Root_Hand_Left/NavButtonLeft/NavButton"));

    CHECK(manager.focus_next());
    CHECK_EQ(manager.focused_action(), std::string("retry"));
    CHECK_EQ(manager.focus_next() ? manager.focused_action() : std::string(""),
             std::string("title_screen"));

    // Retry resets progress and re-enters LV_Sandbox_MainGame with retry options.
    CHECK(manager.activate("retry"));
    CHECK_EQ(manager.active_screen_id(), std::string("main_hud"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud"));
    CHECK_EQ(manager.state_string("current_level"), std::string("LV_Sandbox_MainGame"));
    CHECK_EQ(manager.state_string("last_level_options"), std::string("From=Retry?"));
    CHECK_EQ(manager.state_string("last_level_entry"), std::string("retry"));
    CHECK(manager.state_bool("in_game", false));
    CHECK(!manager.state_bool("game_over_choice", true));
    const TraceEntry* retry = find_trace(manager, "event", "retry");
    CHECK(retry != nullptr);
    CHECK_EQ(retry->fields.at("reset_progress"), std::string("true"));
    CHECK_EQ(retry->fields.at("options"), std::string("From=Retry?"));
    CHECK_EQ(find_trace(manager, "event", "level_start")->fields.at("reset_progress"),
             std::string("true"));

    // Skip reveals the choice early; a second skip is a traced no-op.
    CHECK(manager.handle_event("game_over_triggered"));
    CHECK_EQ(manager.focused_action(), std::string(""));
    CHECK(manager.activate("skip"));
    CHECK(manager.state_bool("game_over_choice", false));
    CHECK_EQ(manager.focused_action(), std::string("title_screen"));
    CHECK(manager.activate("skip"));
    CHECK_EQ(last_trace(manager)->detail, std::string("choice_already_revealed"));
    CHECK_EQ(manager.focused_action(), std::string("title_screen"));

    // Title -> OpenLevel Boot "From=Menu?" -> title root.
    CHECK(manager.activate("title_screen"));
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title"));
    CHECK(!manager.state_bool("game_over_choice", true));
    CHECK(!manager.state_bool("in_game", true));
    const TraceEntry* title_event = find_trace(manager, "event", "title_screen");
    CHECK(title_event != nullptr);
    CHECK_EQ(title_event->fields.at("level"), std::string("Boot"));
    CHECK_EQ(title_event->fields.at("options"), std::string("From=Menu?"));

    // Ending_01 -> WB_Ending_Kari -> WB_GameOver (T28 confirmed).
    CHECK(manager.replace_root("main_hud", "test_main_hud"));
    CHECK(manager.handle_event("ending_kari_requested"));
    CHECK_EQ(manager.active_screen_id(), std::string("ending_kari"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,ending_kari"));
    CHECK(manager.layout_loaded());
    CHECK_EQ(manager.active_runtime()->node_count(), 6);
    CHECK(manager.active_controls().empty());
    CHECK_EQ(manager.state("ending_id").number_value, 1.0);
    CHECK_EQ(manager.state_string("ending_name"), std::string("Ending_01"));
    CHECK(!manager.activate("anything"));
    CHECK_EQ(last_trace(manager)->fields.at("code"), std::string("screen_not_interactive"));
    CHECK(manager.handle_event("ending_kari_finished"));
    CHECK_EQ(manager.active_screen_id(), std::string("game_over"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,game_over"));
    CHECK(!manager.state_bool("game_over_choice", true));
    CHECK(manager.handle_event("game_over_choice_ready"));
    CHECK_EQ(manager.focused_action(), std::string("title_screen"));

    // Ending_02 (WB_Ending) -> event ending_finished -> policy root title.
    CHECK(manager.replace_root("main_hud", "test_main_hud"));
    manager.set_state("in_game", StateValue::make_bool(true));
    CHECK(manager.handle_event("ending_requested"));
    CHECK_EQ(manager.active_screen_id(), std::string("ending"));
    CHECK_EQ(join_stack(manager.stack()), std::string("main_hud,ending"));
    CHECK(manager.layout_loaded());
    CHECK_EQ(manager.active_runtime()->node_count(), 17);
    CHECK(manager.active_controls().empty());
    CHECK_EQ(manager.state("ending_id").number_value, 2.0);
    CHECK_EQ(manager.state_string("ending_name"), std::string("Ending_02"));
    CHECK(!manager.activate("anything"));
    CHECK(manager.handle_event("ending_finished"));
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title"));
    CHECK(!manager.state_bool("in_game", true));
    const TraceEntry* ending_done = find_trace(manager, "event", "ending_finished");
    CHECK(ending_done != nullptr);
    CHECK_EQ(ending_done->fields.at("policy"), std::string("return_to_title"));

    // Context-mismatched ending events are rejected.
    CHECK(!manager.handle_event("ending_kari_finished"));
    CHECK_EQ(last_trace(manager)->fields.at("code"), std::string("invalid_context"));
}

TEST_CASE("r13_tips_comic_language_credits_social_and_rejections")
{
    ScreenManager manager;
    CHECK(init_manager(manager));

    // Boot language-select prompt pushes on boot; Confirm returns to boot.
    CHECK(manager.handle_event("language_select_requested"));
    CHECK_EQ(manager.active_screen_id(), std::string("language_select"));
    CHECK_EQ(join_stack(manager.stack()), std::string("boot,language_select"));
    CHECK(manager.layout_loaded());
    CHECK_EQ(manager.focused_action(), std::string("confirm"));
    ScreenControlView view;
    CHECK(manager.find_control("confirm", &view));
    CHECK_EQ(view.label, std::string("Confirm"));
    CHECK_EQ(view.label_source, std::string("localization:UI"));
    CHECK(view.default_focus && view.focused);
    CHECK(!manager.handle_event("language_select_requested"));
    CHECK_EQ(last_trace(manager)->fields.at("code"), std::string("already_active"));
    CHECK(manager.activate("confirm"));
    CHECK(manager.state_bool("language_confirmed", false));
    CHECK_EQ(manager.active_screen_id(), std::string("boot"));
    CHECK_EQ(join_stack(manager.stack()), std::string("boot"));

    CHECK(manager.handle_event("boot_finished"));
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK(!manager.handle_event("boot_finished"));
    CHECK_EQ(last_trace(manager)->fields.at("code"), std::string("invalid_context"));

    // Tips overlay: Back default, Prev/Next wrap page counter 0..1.
    CHECK(manager.handle_event("tip_requested"));
    CHECK_EQ(manager.active_screen_id(), std::string("tips"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title,tips"));
    CHECK(manager.layout_loaded());
    CHECK_EQ(manager.focused_action(), std::string("back"));
    CHECK_EQ(manager.state("tips_page").number_value, 0.0);
    CHECK_EQ(manager.active_controls().size(), static_cast<std::size_t>(3));
    CHECK(manager.find_control("back", &view));
    CHECK_EQ(view.label, std::string("Back"));
    CHECK(view.default_focus && view.focused);
    CHECK(manager.find_control("prev_page", &view));
    CHECK_EQ(view.label, std::string("\xEF\xBC\x9C"));
    CHECK_EQ(view.label_source, std::string("literal"));
    CHECK(view.focusable);
    CHECK(manager.find_control("next_page", &view));
    CHECK_EQ(view.label, std::string("\xEF\xBC\x9E"));
    CHECK(view.focusable);
    CHECK(!manager.handle_event("tip_requested"));
    CHECK_EQ(last_trace(manager)->fields.at("code"), std::string("already_active"));
    CHECK(manager.activate("next_page"));
    CHECK_EQ(manager.focused_action(), std::string("next_page"));
    CHECK_EQ(manager.state("tips_page").number_value, 1.0);
    CHECK(manager.activate("next_page"));
    CHECK_EQ(manager.state("tips_page").number_value, 0.0);
    CHECK(manager.activate("prev_page"));
    CHECK_EQ(manager.state("tips_page").number_value, 1.0);
    CHECK(manager.activate("prev_page"));
    CHECK_EQ(manager.state("tips_page").number_value, 0.0);
    CHECK(manager.back());
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title"));

    // Comic overlay: Skip is non-focusable; first skip arms confirm, second dismisses.
    CHECK(manager.handle_event("comic_requested"));
    CHECK_EQ(manager.active_screen_id(), std::string("comic"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title,comic"));
    CHECK(manager.layout_loaded());
    CHECK(!manager.state_bool("comic_skip_armed", true));
    CHECK(manager.focused_action().empty());
    CHECK(manager.find_control("skip", &view));
    CHECK(view.visible && view.enabled && !view.focusable);
    CHECK_EQ(view.label, std::string("Skip"));
    CHECK_EQ(view.label_source, std::string("literal"));
    CHECK(view.runtime_target_present && !view.runtime_focusable);
    CHECK(!manager.handle_event("comic_requested"));
    CHECK_EQ(last_trace(manager)->fields.at("code"), std::string("already_active"));
    CHECK(manager.back());
    CHECK(manager.state_bool("comic_skip_armed", false));
    CHECK_EQ(manager.active_screen_id(), std::string("comic"));
    const TraceEntry* skip_confirm = find_trace(manager, "event", "comic_skip_confirm");
    CHECK(skip_confirm != nullptr);
    CHECK_EQ(skip_confirm->fields.at("message_key"),
             std::string("SYS_CONTINUE_EVE_SKIP_NORMAL"));
    CHECK_EQ(skip_confirm->fields.at("phase"), std::string("confirm"));
    CHECK(manager.back());
    CHECK(!manager.state_bool("comic_skip_armed", true));
    CHECK_EQ(manager.active_screen_id(), std::string("title"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title"));
    const TraceEntry* comic_done = find_trace(manager, "event", "comic_finished");
    CHECK(comic_done != nullptr);
    CHECK_EQ(comic_done->fields.at("policy"), std::string("dismiss_comic"));

    // Credits: Back focusable; scroll buttons non-focusable but activatable.
    CHECK(manager.activate("credits"));
    CHECK_EQ(manager.active_screen_id(), std::string("credits"));
    CHECK_EQ(join_stack(manager.stack()), std::string("title,credits"));
    CHECK(manager.layout_loaded());
    CHECK_EQ(manager.focused_action(), std::string("back"));
    CHECK(manager.active_controls().size() == static_cast<std::size_t>(3));
    CHECK(manager.find_control("back", &view));
    CHECK_EQ(view.label, std::string("Back"));
    CHECK(view.default_focus && view.focused);
    CHECK(manager.find_control("scroll_up", &view));
    CHECK(!view.focusable);
    CHECK_EQ(view.label, std::string("\xE2\x96\xB2"));
    CHECK_EQ(view.label_source, std::string("literal"));
    CHECK(manager.find_control("scroll_down", &view));
    CHECK(!view.focusable);
    CHECK_EQ(view.label, std::string("\xE2\x96\xBC"));
    CHECK_EQ(manager.state("credits_scroll").number_value, 0.0);
    CHECK(manager.activate("scroll_down"));
    CHECK_EQ(manager.state("credits_scroll").number_value, 1.0);
    CHECK(manager.activate("scroll_down"));
    CHECK_EQ(manager.state("credits_scroll").number_value, 2.0);
    CHECK(manager.activate("scroll_up"));
    CHECK_EQ(manager.state("credits_scroll").number_value, 1.0);
    CHECK(manager.activate("scroll_up"));
    CHECK_EQ(manager.state("credits_scroll").number_value, 0.0);
    CHECK(manager.activate("scroll_up"));
    CHECK_EQ(manager.state("credits_scroll").number_value, 0.0);
    CHECK(manager.back());
    CHECK_EQ(manager.active_screen_id(), std::string("title"));

    // External social links are traced as unresolved URL events, no navigation.
    const char* links[] = {"discord", "twitter", "issue", "stream_guide"};
    for (const char* link : links) {
        CHECK(manager.activate(link));
        CHECK_EQ(manager.active_screen_id(), std::string("title"));
        CHECK_EQ(manager.state_string("last_external_url_action"), std::string(link));
        const TraceEntry* event = find_trace(manager, "event", link);
        CHECK(event != nullptr);
        CHECK_EQ(event->detail, std::string("external_url_unresolved"));
        CHECK_EQ(event->fields.at("unknown"), std::string("flow.social_urls_unresolved"));
        CHECK_EQ(event->fields.at("url"), std::string("unresolved"));
    }

    // Unknown actions/events/screens are rejected with structured trace codes.
    CHECK(!manager.activate("nope"));
    CHECK_EQ(last_trace(manager)->fields.at("code"), std::string("unknown_control"));
    CHECK(!manager.handle_event("no_such_event"));
    CHECK_EQ(last_trace(manager)->fields.at("code"), std::string("unknown_event"));
    CHECK(!manager.open_screen("no_such_screen"));
    CHECK_EQ(last_trace(manager)->fields.at("code"), std::string("unknown_screen"));
    CHECK(!manager.back());
    CHECK_EQ(last_trace(manager)->fields.at("code"), std::string("no_back_action"));
}

TEST_CASE("r13_snapshot_and_trace_are_deterministic_with_stable_hashes")
{
    // FNV-1a 64 reference vectors and hash API consistency.
    CHECK_EQ(ScreenManager::fnv1a64(""), static_cast<std::uint64_t>(0xcbf29ce484222325ULL));
    CHECK_EQ(ScreenManager::fnv1a64("a"), static_cast<std::uint64_t>(0xaf63dc4c8601ec8cULL));
    CHECK_EQ(ScreenManager::fnv1a64("foobar"),
             static_cast<std::uint64_t>(0x85944171f73967e8ULL));

    ScreenManager a;
    ScreenManager b;
    CHECK(init_manager(a));
    CHECK(init_manager(b));
    const std::string boot_snapshot_a = a.snapshot_json();
    const std::string boot_trace_a = a.trace_json();
    CHECK_EQ(boot_snapshot_a, b.snapshot_json());
    CHECK_EQ(boot_trace_a, b.trace_json());
    CHECK_EQ(a.snapshot_hash(), ScreenManager::fnv1a64(boot_snapshot_a));
    CHECK_EQ(a.trace_hash(), ScreenManager::fnv1a64(boot_trace_a));
    CHECK_EQ(a.snapshot_hash_hex().size(), static_cast<std::size_t>(16));
    CHECK_EQ(a.trace_hash_hex().size(), static_cast<std::size_t>(16));
    CHECK_EQ(a.snapshot_hash_hex(), std::string("1f9ab0da4490dbf8"));
    CHECK_EQ(a.trace_hash_hex(), std::string("d0c70da8c0e3c962"));
    // hex strings decode to the same uint64 values
    CHECK_EQ(std::stoull(a.snapshot_hash_hex(), nullptr, 16),
             static_cast<unsigned long long>(a.snapshot_hash()));
    CHECK_EQ(std::stoull(a.trace_hash_hex(), nullptr, 16),
             static_cast<unsigned long long>(a.trace_hash()));

    JsonValue boot_json;
    CHECK(json_parses(boot_snapshot_a, &boot_json));
    CHECK_EQ(boot_json.get_string("schema"), std::string("dgps4.ui_screen_snapshot/1"));
    CHECK_EQ(boot_json.get_string("active_screen"), std::string("boot"));
    const JsonValue* stack = boot_json.find("stack");
    CHECK(stack != nullptr && stack->is_array() && stack->array_items.size() == 1);
    CHECK_EQ(stack->array_items[0].string_value, std::string("boot"));
    CHECK(boot_json.get_bool("ready"));
    CHECK(!boot_json.get_bool("quit_requested"));
    JsonValue trace_json;
    CHECK(json_parses(boot_trace_a, &trace_json));
    CHECK_EQ(trace_json.get_string("schema"), std::string("dgps4.ui_screen_trace/1"));
    CHECK_EQ(trace_json.get_int("count"), static_cast<int>(a.trace().size()));
    CHECK_GE(trace_json.get_int("count"), 2);
    const JsonValue* entries = trace_json.find("entries");
    CHECK(entries != nullptr && entries->is_array());
    CHECK_EQ(entries->array_items.size(), a.trace().size());
    int expected_seq = 1;
    for (const TraceEntry& entry : a.trace()) {
        CHECK_EQ(entry.seq, expected_seq);
        ++expected_seq;
    }
    CHECK_EQ(a.trace().front().type, std::string("init"));
    CHECK_EQ(a.trace().back().type, std::string("enter"));
    CHECK_EQ(a.trace().back().screen, std::string("boot"));

    write_artifact("r13_boot_snapshot.json", boot_snapshot_a);
    write_artifact("r13_boot_trace.json", boot_trace_a);

    // Run the same scripted interaction on both instances; outputs must match byte-for-byte.
    for (ScreenManager* manager : {&a, &b}) {
        CHECK(manager->handle_event("boot_finished"));
        manager->set_state("has_save", StateValue::make_bool(true));
        manager->set_state("challenge_unlocked", StateValue::make_bool(true));
        CHECK(manager->focus_next());
        CHECK(manager->focus_next());  // challenge (logical fallback)
        CHECK(manager->focus_next());  // setting
        CHECK(manager->activate_focused());  // settings
        CHECK(manager->activate("tab_sound"));
        CHECK(manager->activate("row_volume_master"));
        CHECK(manager->activate("decide"));
        CHECK(manager->activate("no"));
        CHECK(manager->activate("tab_basic"));
        CHECK(manager->activate("decide"));
        CHECK(manager->activate("yes"));
    }
    CHECK_EQ(a.active_screen_id(), std::string("title"));
    const std::string snapshot_a = a.snapshot_json();
    const std::string trace_a = a.trace_json();
    CHECK_EQ(snapshot_a, b.snapshot_json());
    CHECK_EQ(trace_a, b.trace_json());
    CHECK_EQ(a.snapshot_hash(), b.snapshot_hash());
    CHECK_EQ(a.trace_hash(), b.trace_hash());
    CHECK_EQ(a.snapshot_hash_hex(), b.snapshot_hash_hex());
    CHECK_EQ(a.trace_hash_hex(), b.trace_hash_hex());
    CHECK_EQ(a.snapshot_hash_hex().size(), static_cast<std::size_t>(16));
    CHECK_EQ(a.trace_hash_hex().size(), static_cast<std::size_t>(16));
    CHECK_EQ(a.snapshot_hash_hex(), std::string("9f1cea090414e136"));
    CHECK_EQ(a.trace_hash_hex(), std::string("79ac055105f078e4"));
    CHECK_EQ(a.snapshot_hash(), ScreenManager::fnv1a64(snapshot_a));
    CHECK_EQ(a.trace_hash(), ScreenManager::fnv1a64(trace_a));
    JsonValue flow_snapshot;
    CHECK(json_parses(snapshot_a, &flow_snapshot));
    CHECK_EQ(flow_snapshot.get_string("active_screen"), std::string("title"));
    const JsonValue* controls = flow_snapshot.find("controls");
    CHECK(controls != nullptr && controls->is_array() && controls->array_items.size() == 11);
    const JsonValue* csum = flow_snapshot.find("controls_summary");
    CHECK(csum != nullptr && csum->is_object());
    CHECK_EQ(csum->get_int("total"), 11);
    CHECK_EQ(csum->get_int("focusable"), 11);
    const JsonValue* state = flow_snapshot.find("state");
    CHECK(state != nullptr && state->is_object());
    CHECK(state->get_bool("has_save"));
    CHECK(state->get_bool("challenge_unlocked"));
    CHECK(state->get_bool("settings_applied"));
    CHECK_EQ(state->get_int("setting.row_volume_master"), 1);
    CHECK_EQ(state->get_string("settings_page"), std::string("basic"));
    const JsonValue* bindings = flow_snapshot.find("bindings");
    CHECK(bindings != nullptr && bindings->is_object());
    CHECK_EQ(bindings->get_int("total"), 328);
    CHECK_EQ(bindings->get_int("resolved"), 328);
    CHECK_EQ(bindings->get_int("runtime_resolved"), 2);
    CHECK_EQ(bindings->get_int("unresolved"), 0);
    CHECK_EQ(bindings->get_int("unknown_items"), 19);
    CHECK_EQ(flow_snapshot.find("x07")->get_int("navigation_rules_extracted"), 0);
    CHECK_EQ(flow_snapshot.find("screen")->get_int("node_count"), 73);

    write_artifact("r13_title_snapshot.json", snapshot_a);
    write_artifact("r13_title_trace.json", trace_a);

    // clear_trace resets entries/sequence but not stack or state.
    const ScreenManagerStats before = a.stats();
    a.clear_trace();
    CHECK(a.trace().empty());
    CHECK_EQ(a.stats().trace_entries, 0);
    CHECK_EQ(a.stats().enters, before.enters);
    CHECK_EQ(a.stats().actions, before.actions);
    CHECK_EQ(a.active_screen_id(), std::string("title"));
    CHECK(json_parses(a.trace_json()));
    CHECK_EQ(a.trace_json(), std::string("{\"schema\":\"dgps4.ui_screen_trace/1\",\"count\":0,\"entries\":[]}"));
    a.focus_next();
    CHECK_EQ(a.trace().size(), static_cast<std::size_t>(1));
    CHECK_EQ(a.trace().front().seq, 1);

    // reset() clears everything but keeps ready_; start() reproduces boot exactly.
    CHECK_EQ(std::stoull(a.snapshot_hash_hex(), nullptr, 16),
             static_cast<unsigned long long>(a.snapshot_hash()));
    CHECK_EQ(std::stoull(a.trace_hash_hex(), nullptr, 16),
             static_cast<unsigned long long>(a.trace_hash()));
    a.reset();
    CHECK(a.ready());
    CHECK(a.stack().empty());
    CHECK_EQ(a.active_screen_id(), std::string(""));
    CHECK(a.active_screen_def() == nullptr);
    CHECK(a.active_runtime() == nullptr);
    CHECK(!a.layout_loaded());
    CHECK(a.active_controls().empty());
    CHECK(a.trace().empty());
    CHECK_EQ(a.stats().enters, 0);
    CHECK_EQ(a.stats().leaves, 0);
    CHECK_EQ(a.stats().actions, 0);
    CHECK_EQ(a.stats().rejected, 0);
    CHECK(!a.quit_requested());
    CHECK(a.snapshot_json().find("\"screen\":null") != std::string::npos);
    CHECK(a.snapshot_json().find("\"controls\":[]") != std::string::npos);
    CHECK(a.snapshot_json().find("\"state\":{}") != std::string::npos);
    a.start();
    CHECK_EQ(a.active_screen_id(), std::string("boot"));
    CHECK_EQ(a.snapshot_json(), boot_snapshot_a);
    CHECK_EQ(a.trace_json(), boot_trace_a);
    CHECK_EQ(a.snapshot_hash(), ScreenManager::fnv1a64(boot_snapshot_a));
    CHECK_EQ(a.trace_hash(), ScreenManager::fnv1a64(boot_trace_a));
    CHECK_EQ(a.snapshot_hash_hex(), std::string("1f9ab0da4490dbf8"));
    CHECK_EQ(a.trace_hash_hex(), std::string("d0c70da8c0e3c962"));
}

TEST_CASE("r13_init_errors_reset_lifecycle_and_localized_language")
{
    ScreenManager manager;
    std::string error;
    CHECK(!manager.initialize("", {}, &error));
    CHECK(!manager.ready());
    CHECK(error.find("repo_root") != std::string::npos);
    CHECK(error.find("empty") != std::string::npos);

    error.clear();
    CHECK(!manager.initialize(std::string(DG_UI_REPO_ROOT) + "/no_such_directory_xyz", {}, &error));
    CHECK(!manager.ready());
    CHECK(error.find("catalog") != std::string::npos);

    ScreenManagerOptions bad_bundle;
    bad_bundle.x07_bundle_path = std::string(DG_UI_REPO_ROOT) + "/no_such_bundle_xyz.json";
    error.clear();
    CHECK(!manager.initialize(DG_UI_REPO_ROOT, bad_bundle, &error));
    CHECK(!manager.ready());
    CHECK(error.find("x07 bundle") != std::string::npos);

    // Failed initialization leaves the manager safely empty/reset.
    CHECK(manager.stack().empty());
    CHECK(manager.active_runtime() == nullptr);
    CHECK(manager.active_controls().empty());
    CHECK(manager.snapshot_json().find("\"ready\":false") != std::string::npos);

    // Japanese language resolves bindings and labels through the loaded tables.
    ScreenManager ja;
    ScreenManagerOptions ja_options;
    ja_options.language = "ja";
    CHECK(init_manager(ja, ja_options));
    CHECK_EQ(ja.language(), std::string("ja"));
    CHECK_EQ(ja.bindings().total, 328);
    CHECK_EQ(ja.bindings().resolved, 328);
    CHECK_EQ(ja.bindings().unresolved, 0);
    CHECK(ja.handle_event("boot_finished"));
    CHECK_EQ(ja.active_screen_id(), std::string("title"));
    ScreenControlView new_game;
    CHECK(ja.find_control("new_game", &new_game));
    CHECK(!new_game.label.empty());
    CHECK_NE(new_game.label, std::string("New Game"));
    CHECK_EQ(new_game.label, ja.catalog().localization().resolve("UI", "SYS_05BTN_TTL_000", "ja"));
    CHECK_EQ(new_game.label_source, std::string("localization:UI"));
    JsonValue snapshot;
    CHECK(json_parses(ja.snapshot_json(), &snapshot));
    CHECK_EQ(snapshot.get_string("language"), std::string("ja"));
    CHECK_EQ(ja.snapshot_hash_hex(), std::string("a91f3087c014587a"));
    write_artifact("r13_title_snapshot_ja.json", ja.snapshot_json());

    // Direct reset/start lifecycle.
    ja.reset();
    CHECK(ja.ready());
    CHECK(ja.stack().empty());
    CHECK(ja.state("has_save").is_null());
    CHECK(!ja.layout_loaded());
    ja.start();
    CHECK_EQ(ja.active_screen_id(), std::string("boot"));
    CHECK(ja.state("has_save").type == StateValue::Type::Bool);
    CHECK(ja.state("has_save").bool_value == false);
    CHECK(ja.state_bool("has_save", true) == false);
    CHECK_EQ(ja.stats().enters, 1);
    CHECK_EQ(ja.stats().leaves, 0);
    CHECK_EQ(ja.trace().size(), static_cast<std::size_t>(2));
}

// Wave-5 p18 helper slice (agent-7): recovered UMG focus navigation rules
// (analysis/ui/inputs/p44/ui_nav_rules.json) wired into ScreenRuntime, plus
// widget animation parse/sample/apply tests for ui_animation against the real
// extracted widget layouts. Uses only committed derived JSON — no game
// binaries or assets are read.
#include <cmath>
#include <cstddef>
#include <map>
#include <string>
#include <vector>

#include "test_framework.h"
#include "ui/flow/ui_animation.h"
#include "ui/flow/ui_navigation.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_screen_runtime.h"

using namespace dg::ui;
namespace flow = dg::ui::flow;

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

const char* kNavRulesRel = "analysis/ui/inputs/p44/ui_nav_rules.json";

std::string repo_path(const char* rel)
{
    return std::string(DG_UI_REPO_ROOT) + "/" + rel;
}

bool load_catalog(WidgetCatalog& catalog, std::string* err)
{
    return catalog.load_repo(DG_UI_REPO_ROOT, err);
}

bool load_runtime_screen(ScreenRuntime& rt, WidgetCatalog& catalog, const char* asset,
                         const char* rules_rel, std::string* err)
{
    if (!load_catalog(catalog, err)) {
        return false;
    }
    if (!rt.load_extracted(catalog, asset, InstantiateOptions{}, err)) {
        return false;
    }
    rt.set_viewport(1920.0f, 1080.0f);
    if (rules_rel != nullptr && !rt.load_navigation_rules(repo_path(rules_rel), err)) {
        return false;
    }
    return true;
}

bool load_repo_json(const char* rel, JsonValue* out, std::string* err)
{
    return load_json_file(repo_path(rel), out, err);
}

int node_at(const ScreenRuntime& rt, const char* path)
{
    const int idx = rt.find_node(path);
    CHECK_MSG(idx >= 0, std::string("missing node path: ") + path);
    return idx;
}

std::string describe_trace(const NavigationTrace& t)
{
    return "outcome=" + std::string(navigation_outcome_name(t.outcome)) +
           " owner=" + t.rule_owner + " source=" + t.rule_source +
           " rule=" + ui_navigation_rule_name(t.rule) + " target=" + t.target +
           " offset=" + std::to_string(t.bytecode_offset) +
           " from=" + std::to_string(t.from_node) + " to=" + std::to_string(t.to_node);
}

void expect_trace(const NavigationTrace& t, NavigationOutcome outcome, const char* owner,
                  const char* source, UINavigationRule rule, const char* target, int offset)
{
    const std::string d = describe_trace(t);
    CHECK_MSG(t.outcome == outcome, d);
    CHECK_MSG(t.rule_owner == owner, d);
    CHECK_MSG(t.rule_source == source, d);
    CHECK_MSG(t.rule == rule, d);
    CHECK_MSG(t.target == target, d);
    CHECK_MSG(t.bytecode_offset == offset, d);
}

bool parse_rules_text(const char* text, NavigationRules* out, std::string* err)
{
    JsonValue doc;
    std::string parse_err;
    if (!parse_json(text, &doc, &parse_err)) {
        if (err) *err = parse_err;
        return false;
    }
    return out->parse_document(doc, err);
}

}  // namespace

// ---------------------------------------------------------------------------
// Loader: recovered p44 ui_nav_rules.json
// ---------------------------------------------------------------------------

TEST_CASE("p18_nav_rules_loader_stats_and_effective_rules_match_recovered_input")
{
    NavigationRules rules;
    std::string err;
    CHECK_MSG(rules.load_file(repo_path(kNavRulesRel), &err), err);
    CHECK(!rules.empty());

    const NavigationRuleStats& st = rules.stats();
    CHECK_EQ(st.owners, 14);
    CHECK_EQ(st.owners_with_configured_rules, 13);
    CHECK_EQ(st.packages, 3);
    CHECK_EQ(st.directions_configured, 22);
    CHECK_EQ(st.directions_unset, 34);
    CHECK_EQ(st.serialized_explicit, 13);
    CHECK_EQ(st.serialized_wrap, 4);
    CHECK_EQ(st.serialized_stop, 1);
    CHECK_EQ(st.serialized_custom, 4);
    CHECK_EQ(st.serialized_other, 0);
    CHECK_EQ(st.runtime_override_calls, 5);
    CHECK_EQ(st.runtime_overrides_static, 2);
    CHECK_EQ(st.runtime_overrides_dynamic, 3);
    CHECK_EQ(st.rules_by_kind.size(), static_cast<std::size_t>(4));
    CHECK_EQ(st.rules_by_kind.at("Explicit"), 13);
    CHECK_EQ(st.rules_by_kind.at("Wrap"), 4);
    CHECK_EQ(st.rules_by_kind.at("Stop"), 1);
    CHECK_EQ(st.rules_by_kind.at("Custom"), 4);
    CHECK_EQ(rules.owners().size(), static_cast<std::size_t>(14));
    CHECK_EQ(rules.runtime_overrides().size(), static_cast<std::size_t>(5));

    // Runtime SetNavigationRuleExplicit calls: 2 static (WB_Title @251/@294)
    // and 3 dynamic local-array bindings (WB_MainGame_BeforeStart_V2).
    const RuntimeNavigationOverride* static_discord = nullptr;
    const RuntimeNavigationOverride* static_credits = nullptr;
    int main_game_dynamic = 0;
    for (const RuntimeNavigationOverride& o : rules.runtime_overrides()) {
        if (o.package == "WB_Title" && o.bytecode_offset == 251) static_discord = &o;
        if (o.package == "WB_Title" && o.bytecode_offset == 294) static_credits = &o;
        if (o.package == "WB_MainGame_BeforeStart_V2") ++main_game_dynamic;
    }
    CHECK(static_discord != nullptr);
    CHECK(static_credits != nullptr);
    CHECK_EQ(main_game_dynamic, 3);
    if (static_discord != nullptr) {
        CHECK(static_discord->direction == NavDirection::Up);
        CHECK_EQ(static_discord->direction_enum_value, 2);
        CHECK_EQ(static_discord->owner_expr, std::string("var:Button_Discord"));
        CHECK_EQ(static_discord->owner_widget, std::string("Button_Discord"));
        CHECK_EQ(static_discord->target_expr, std::string("var:Button_Credits"));
        CHECK_EQ(static_discord->target_widget, std::string("Button_Credits"));
        CHECK(!static_discord->is_local_array_item);
        CHECK_EQ(static_discord->function, std::string("ExecuteUbergraph_WB_Title"));
    }
    if (static_credits != nullptr) {
        CHECK(static_credits->direction == NavDirection::Down);
        CHECK_EQ(static_credits->direction_enum_value, 3);
        CHECK_EQ(static_credits->owner_widget, std::string("Button_Credits"));
        CHECK_EQ(static_credits->target_widget, std::string("Button_Discord"));
    }
    for (const RuntimeNavigationOverride& o : rules.runtime_overrides()) {
        if (o.package != "WB_MainGame_BeforeStart_V2") continue;
        CHECK(o.owner_widget.empty());
        CHECK(o.owner_expr.rfind("local:", 0) == 0);
        if (o.bytecode_offset == 3802) {
            CHECK(o.direction == NavDirection::Left);
            CHECK(o.is_local_array_item);
            CHECK(o.target_widget.empty());
        } else if (o.bytecode_offset == 4217) {
            CHECK(o.direction == NavDirection::Right);
            CHECK(o.is_local_array_item);
            CHECK(o.target_widget.empty());
        } else if (o.bytecode_offset == 4370) {
            CHECK(o.direction == NavDirection::Right);
            CHECK(!o.is_local_array_item);
            // Target is a static widget ref but the owner is a dynamic local
            // array item, so the override cannot be applied statically.
            CHECK_EQ(o.target_widget, std::string("WB_ChoiseHandItem_Right"));
            CHECK_EQ(o.target_expr, std::string("var:WB_ChoiseHandItem_Right"));
        } else {
            CHECK_MSG(false, "unexpected WB_MainGame_BeforeStart_V2 override offset " +
                                 std::to_string(o.bytecode_offset));
        }
    }

    // Runtime override precedence over the serialized export.
    EffectiveNavigationRule eff =
        rules.effective_rule("WB_Title", "Button_Discord", NavDirection::Up);
    CHECK(eff.configured);
    CHECK(eff.rule == UINavigationRule::Explicit);
    CHECK_EQ(eff.target_widget, std::string("Button_Credits"));
    CHECK(eff.from_runtime_override);
    CHECK_EQ(eff.bytecode_offset, 251);
    eff = rules.effective_rule("WB_Title", "Button_Credits", NavDirection::Down);
    CHECK(eff.configured);
    CHECK(eff.rule == UINavigationRule::Explicit);
    CHECK_EQ(eff.target_widget, std::string("Button_Discord"));
    CHECK(eff.from_runtime_override);
    CHECK_EQ(eff.bytecode_offset, 294);

    // Serialized rule behind the override still reports Button_StreamGuide.
    const NavigationOwnerRules* credits_owner =
        rules.find_owner("WB_Title", "Button_Credits", "WB_UINavButton_UseImage_C");
    CHECK(credits_owner != nullptr);
    if (credits_owner != nullptr) {
        const NavigationRuleData& down =
            credits_owner->directions[static_cast<std::size_t>(nav_direction_index(NavDirection::Down))];
        CHECK(down.configured);
        CHECK(down.rule == UINavigationRule::Explicit);
        CHECK_EQ(down.target_widget, std::string("Button_StreamGuide"));
        CHECK(!credits_owner->directions[static_cast<std::size_t>(
                  nav_direction_index(NavDirection::Up))].configured);
    }

    // Serialized Explicit/Wrap/Stop/Custom owners.
    eff = rules.effective_rule("WB_Title", "Button_StreamGuide", NavDirection::Up);
    CHECK(eff.configured);
    CHECK(eff.rule == UINavigationRule::Explicit);
    CHECK_EQ(eff.target_widget, std::string("Button_Credits"));
    CHECK(!eff.from_runtime_override);
    CHECK_EQ(eff.bytecode_offset, -1);
    CHECK_EQ(rules.effective_rule("WB_Title", "Button_StreamGuide", NavDirection::Down).target_widget,
             std::string("Button_Discord"));
    CHECK_EQ(rules.effective_rule("WB_Title", "Button_StreamGuide", NavDirection::Right).target_widget,
             std::string("Button_NewGame"));
    CHECK(!rules.effective_rule("WB_Title", "Button_StreamGuide", NavDirection::Left).configured);

    eff = rules.effective_rule("WB_Title", "VerticalBox_0", NavDirection::Up);
    CHECK(eff.configured);
    CHECK(eff.rule == UINavigationRule::Wrap);
    CHECK(eff.target_widget.empty());
    CHECK(!eff.from_runtime_override);
    CHECK(rules.effective_rule("WB_Title", "VerticalBox_0", NavDirection::Down).rule ==
          UINavigationRule::Wrap);
    CHECK_EQ(rules.effective_rule("WB_Title", "VerticalBox_0", NavDirection::Left).target_widget,
             std::string("Button_Discord"));
    CHECK_EQ(rules.effective_rule("WB_Title", "VerticalBox_0", NavDirection::Right).target_widget,
             std::string("Button_DeleteSaveGame"));

    eff = rules.effective_rule("WB_Setting", "DefaultButton", NavDirection::Up);
    CHECK(eff.configured);
    CHECK(eff.rule == UINavigationRule::Stop);
    CHECK(eff.target_widget.empty());
    CHECK_EQ(rules.effective_rule("WB_Setting", "Row_Quality", NavDirection::Up).target_widget,
             std::string("DefaultButton"));
    CHECK_EQ(rules.effective_rule("WB_Setting", "Row_VolumeMaster", NavDirection::Up).target_widget,
             std::string("DefaultButton"));

    const NavigationOwnerRules* language =
        rules.find_owner("WB_Setting", "LanguageButtonPanel", "UniformGridPanel");
    CHECK(language != nullptr);
    CHECK(language != nullptr && language->rules_extracted);
    for (int d = 0; d < 4; ++d) {
        const NavDirection dir = static_cast<NavDirection>(d);
        CHECK(!rules.effective_rule("WB_Setting", "LanguageButtonPanel", dir).configured);
    }

    eff = rules.effective_rule("WB_MainGame_BeforeStart_V2", "Card_11", NavDirection::Left);
    CHECK(eff.configured);
    CHECK(eff.rule == UINavigationRule::Custom);
    CHECK_EQ(eff.target_widget, std::string("CustomNav_ToHand"));
    CHECK_EQ(rules.effective_rule("WB_MainGame_BeforeStart_V2", "Card_11", NavDirection::Right).target_widget,
             std::string("CustomNav_ToHand"));
    CHECK(!rules.effective_rule("WB_MainGame_BeforeStart_V2", "Card_11", NavDirection::Up).configured);
    CHECK(!rules.effective_rule("WB_MainGame_BeforeStart_V2", "Card_11", NavDirection::Down).configured);

    eff = rules.effective_rule("WB_MainGame_BeforeStart_V2", "WB_ChoiseHandItem_Right",
                               NavDirection::Left);
    CHECK(eff.configured);
    CHECK(eff.rule == UINavigationRule::Custom);
    CHECK_EQ(eff.target_widget, std::string("CustomNav_ToCard"));
    CHECK(!eff.from_runtime_override);
    CHECK_EQ(rules.effective_rule("WB_MainGame_BeforeStart_V2", "WB_ChoiseHandItem_Right",
                                  NavDirection::Right).target_widget,
             std::string("CustomNav_ToCard"));
    CHECK(!rules.effective_rule("WB_MainGame_BeforeStart_V2", "WB_ChoiseHandItem_Right",
                                NavDirection::Up).configured);
    CHECK(!rules.effective_rule("WB_MainGame_BeforeStart_V2", "WB_ChoiseHandItem_Right",
                                NavDirection::Down).configured);

    // Owner lookup distinguishes package and class.
    CHECK(rules.find_owner("WB_Title", "Button_NewGame", "WB_UINavButton_UseImage_C") != nullptr);
    CHECK(rules.find_owner("WB_Title", "Button_NewGame", "WrongClass") == nullptr);
    CHECK(rules.find_owner("WB_Other", "Button_NewGame", "WB_UINavButton_UseImage_C") == nullptr);
    CHECK(rules.find_owner("WB_Title", "NoSuchWidget", "") == nullptr);
}

TEST_CASE("p18_nav_rules_loader_rejects_malformed_documents_and_parses_helpers")
{
    NavDirection dir = NavDirection::Down;
    CHECK(parse_nav_direction("Left", &dir));
    CHECK(dir == NavDirection::Left);
    CHECK(!parse_nav_direction("Diagonal", &dir));
    CHECK_EQ(nav_direction_index(NavDirection::Up), 0);
    CHECK_EQ(nav_direction_index(NavDirection::Down), 1);
    CHECK_EQ(nav_direction_index(NavDirection::Left), 2);
    CHECK_EQ(nav_direction_index(NavDirection::Right), 3);
    CHECK_EQ(std::string(nav_direction_name(NavDirection::Right)), std::string("Right"));

    UINavigationRule rule = UINavigationRule::Invalid;
    CHECK(parse_ui_navigation_rule("Explicit", &rule));
    CHECK(rule == UINavigationRule::Explicit);
    CHECK(parse_ui_navigation_rule("EUINavigationRule::Wrap", &rule));
    CHECK(rule == UINavigationRule::Wrap);
    CHECK(parse_ui_navigation_rule("CustomBoundary", &rule));
    CHECK(rule == UINavigationRule::CustomBoundary);
    CHECK(!parse_ui_navigation_rule("Teleport", &rule));
    CHECK_EQ(std::string(ui_navigation_rule_name(UINavigationRule::Stop)), std::string("Stop"));

    NavigationRules rules;
    std::string err;

    // Wrong schema.
    CHECK(!parse_rules_text(R"({"schema":"wrong/9","rules":[]})", &rules, &err));
    CHECK(!err.empty());

    // Unknown rule name.
    err.clear();
    CHECK(!parse_rules_text(
        R"({"schema":"dgps4.rev.ui_nav_rules/1","rules":[{"package":"P","owner_widget":"W",)"
        R"("directions_configured":{"Up":{"rule":"Teleport","target_widget":null}}}]})",
        &rules, &err));
    CHECK(err.find("Teleport") != std::string::npos);

    // Explicit without target_widget.
    err.clear();
    CHECK(!parse_rules_text(
        R"({"schema":"dgps4.rev.ui_nav_rules/1","rules":[{"package":"P","owner_widget":"W",)"
        R"("directions_configured":{"Up":{"rule":"Explicit"}}}]})",
        &rules, &err));
    CHECK(err.find("missing target_widget") != std::string::npos);

    // Duplicate owner.
    err.clear();
    CHECK(!parse_rules_text(
        R"({"schema":"dgps4.rev.ui_nav_rules/1","rules":[)"
        R"({"package":"P","owner_widget":"W","directions_configured":{}},)"
        R"({"package":"P","owner_widget":"W","directions_configured":{}}]})",
        &rules, &err));
    CHECK(err.find("duplicate owner") != std::string::npos);

    // Direction listed configured and unset.
    err.clear();
    CHECK(!parse_rules_text(
        R"({"schema":"dgps4.rev.ui_nav_rules/1","rules":[{"package":"P","owner_widget":"W",)"
        R"("directions_configured":{"Up":{"rule":"Stop","target_widget":null}},)"
        R"("directions_unset":["Up"]}]})",
        &rules, &err));

    // Runtime override whose EUINavigation enum value contradicts its direction name.
    err.clear();
    CHECK(!parse_rules_text(
        R"({"schema":"dgps4.rev.ui_nav_rules/1","rules":[],"runtime_overrides":[)"
        R"({"package":"P","function":"SetNavigationRuleExplicit","bytecode_offset":10,)"
        R"("direction":"Up","direction_enum_value":3,"owner_expr":"var:A","target_expr":"var:B"}]})",
        &rules, &err));
    CHECK(err.find("direction_enum_value") != std::string::npos);

    // Summary cross-check mismatch.
    err.clear();
    CHECK(!parse_rules_text(
        R"({"schema":"dgps4.rev.ui_nav_rules/1","summary":{"directions_configured":2},)"
        R"("rules":[{"package":"P","owner_widget":"W",)"
        R"("directions_configured":{"Up":{"rule":"Stop","target_widget":null}}}]})",
        &rules, &err));
    CHECK(err.find("directions_configured") != std::string::npos);

    // Minimal valid document, including EUINavigationRule:: prefix.
    err.clear();
    NavigationRules minimal;
    CHECK_MSG(parse_rules_text(
                  R"({"schema":"dgps4.rev.ui_nav_rules/1","rules":[{"package":"WB_Synthetic",)"
                  R"("owner_widget":"Box","directions_configured":{"Right":{"rule":)"
                  R"("EUINavigationRule::Explicit","target_widget":"Target"}}}]})",
                  &minimal, &err),
              err);
    CHECK_EQ(minimal.stats().owners, 1);
    CHECK_EQ(minimal.stats().directions_configured, 1);
    // Unlisted directions are counted as unset (Escape default): 3 of 4.
    CHECK_EQ(minimal.stats().directions_unset, 3);
    CHECK_EQ(minimal.stats().serialized_explicit, 1);
    EffectiveNavigationRule eff = minimal.effective_rule("WB_Synthetic", "Box", NavDirection::Right);
    CHECK(eff.configured);
    CHECK(eff.rule == UINavigationRule::Explicit);
    CHECK_EQ(eff.target_widget, std::string("Target"));
    CHECK(!minimal.effective_rule("WB_Synthetic", "Box", NavDirection::Left).configured);
}

// ---------------------------------------------------------------------------
// ScreenRuntime::move_focus with recovered rules
// ---------------------------------------------------------------------------

TEST_CASE("p18_nav_rules_wb_title_runtime_overrides_and_explicit_edges")
{
    WidgetCatalog catalog;
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_runtime_screen(rt, catalog, "WB_Title", kNavRulesRel, &err), err);
    CHECK(rt.has_navigation_rules());
    CHECK_EQ(rt.navigation_rules().stats().owners, 14);
    CHECK(rt.last_navigation().outcome == NavigationOutcome::None);

    const int newgame = node_at(rt, "Root/VerticalBox_0/Button_NewGame/NavButton");
    const int cont = node_at(rt, "Root/VerticalBox_0/Button_Continue/NavButton");
    const int setting = node_at(rt, "Root/VerticalBox_0/Button_Setting/NavButton");
    const int exit_node = node_at(rt, "Root/VerticalBox_0/Button_Exit/NavButton");
    const int discord = node_at(rt, "Root/VerticalBox_1/Button_Discord/NavButton");
    const int twitter = node_at(rt, "Root/VerticalBox_1/Button_Twitter/NavButton");
    const int issue = node_at(rt, "Root/VerticalBox_1/Overlay_Issue/Button_Issue/NavButton");
    const int credits = node_at(rt, "Root/VerticalBox_1/Button_Credits/NavButton");
    const int stream =
        node_at(rt, "Root/Box_StreamGuide/Overlay_StreamGuide/Button_StreamGuide/NavButton");
    const int del = node_at(rt, "Root/Button_DeleteSaveGame/NavButton");
    (void)cont;
    (void)setting;
    (void)twitter;
    (void)issue;

    // Runtime SetNavigationRuleExplicit @251: Button_Discord.Up -> Button_Credits
    // (serialized export says Button_StreamGuide; the runtime call wins).
    CHECK(rt.focus_node(discord));
    CHECK(rt.move_focus(NavDirection::Up));
    CHECK_EQ(rt.focused(), credits);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "Button_Discord",
                 "runtime_override", UINavigationRule::Explicit, "Button_Credits", 251);
    CHECK_EQ(rt.last_navigation().from_node, discord);
    CHECK_EQ(rt.last_navigation().to_node, credits);
    CHECK(rt.last_navigation().direction == NavDirection::Up);

    // Runtime SetNavigationRuleExplicit @294: Button_Credits.Down -> Button_Discord
    // (serialized export says Button_StreamGuide; the runtime call wins).
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), discord);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "Button_Credits",
                 "runtime_override", UINavigationRule::Explicit, "Button_Discord", 294);
    CHECK_EQ(rt.last_navigation().from_node, credits);
    CHECK_EQ(rt.last_navigation().to_node, discord);

    // Serialized explicit edges on Button_StreamGuide.
    CHECK(rt.focus_node(stream));
    CHECK(rt.move_focus(NavDirection::Up));
    CHECK_EQ(rt.focused(), credits);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "Button_StreamGuide",
                 "serialized", UINavigationRule::Explicit, "Button_Credits", -1);
    CHECK(rt.focus_node(stream));
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), discord);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "Button_StreamGuide",
                 "serialized", UINavigationRule::Explicit, "Button_Discord", -1);
    CHECK(rt.focus_node(stream));
    CHECK(rt.move_focus(NavDirection::Right));
    CHECK_EQ(rt.focused(), newgame);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "Button_StreamGuide",
                 "serialized", UINavigationRule::Explicit, "Button_NewGame", -1);

    // VerticalBox_1.Right -> Button_NewGame bubbles from Button_Discord.
    CHECK(rt.focus_node(discord));
    CHECK(rt.move_focus(NavDirection::Right));
    CHECK_EQ(rt.focused(), newgame);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "VerticalBox_1",
                 "serialized", UINavigationRule::Explicit, "Button_NewGame", -1);

    // Button_NewGame.Up -> Button_Exit.
    CHECK(rt.move_focus(NavDirection::Up));
    CHECK_EQ(rt.focused(), exit_node);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "Button_NewGame",
                 "serialized", UINavigationRule::Explicit, "Button_Exit", -1);

    // Button_Exit.Down -> Button_NewGame.
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), newgame);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "Button_Exit",
                 "serialized", UINavigationRule::Explicit, "Button_NewGame", -1);

    // VerticalBox_0.Right -> Button_DeleteSaveGame; Button_DeleteSaveGame.Left -> Button_NewGame.
    CHECK(rt.move_focus(NavDirection::Right));
    CHECK_EQ(rt.focused(), del);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "VerticalBox_0",
                 "serialized", UINavigationRule::Explicit, "Button_DeleteSaveGame", -1);
    CHECK(rt.move_focus(NavDirection::Left));
    CHECK_EQ(rt.focused(), newgame);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "Button_DeleteSaveGame",
                 "serialized", UINavigationRule::Explicit, "Button_NewGame", -1);
}

TEST_CASE("p18_nav_rules_wb_title_wrap_bubbling_and_boundary")
{
    WidgetCatalog catalog;
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_runtime_screen(rt, catalog, "WB_Title", kNavRulesRel, &err), err);

    const int newgame = node_at(rt, "Root/VerticalBox_0/Button_NewGame/NavButton");
    const int cont = node_at(rt, "Root/VerticalBox_0/Button_Continue/NavButton");
    const int setting = node_at(rt, "Root/VerticalBox_0/Button_Setting/NavButton");
    const int exit_node = node_at(rt, "Root/VerticalBox_0/Button_Exit/NavButton");
    const int discord = node_at(rt, "Root/VerticalBox_1/Button_Discord/NavButton");
    const int twitter = node_at(rt, "Root/VerticalBox_1/Button_Twitter/NavButton");
    const int issue = node_at(rt, "Root/VerticalBox_1/Overlay_Issue/Button_Issue/NavButton");
    const int credits = node_at(rt, "Root/VerticalBox_1/Button_Credits/NavButton");

    // Button_NewGame has no Down rule; bubbles to VerticalBox_0.Down = Wrap.
    CHECK(rt.focus_node(newgame));
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), cont);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedWrap, "VerticalBox_0",
                 "serialized", UINavigationRule::Wrap, "", -1);
    CHECK_EQ(rt.last_navigation().from_node, newgame);
    CHECK_EQ(rt.last_navigation().to_node, cont);

    // Continue.Down -> Setting, Setting.Down -> Exit (directional search in subtree).
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), setting);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedWrap, "VerticalBox_0",
                 "serialized", UINavigationRule::Wrap, "", -1);
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), exit_node);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedWrap, "VerticalBox_0",
                 "serialized", UINavigationRule::Wrap, "", -1);

    // Exit has its own serialized Down -> Button_NewGame, so the bottom of
    // VerticalBox_0 is handled explicitly and never reaches Down=Wrap.
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), newgame);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "Button_Exit",
                 "serialized", UINavigationRule::Explicit, "Button_NewGame", -1);

    // Exit.Up has no serialized rule -> VerticalBox_0.Up = Wrap -> nearest above is Setting.
    CHECK(rt.focus_node(exit_node));
    CHECK(rt.move_focus(NavDirection::Up));
    CHECK_EQ(rt.focused(), setting);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedWrap, "VerticalBox_0",
                 "serialized", UINavigationRule::Wrap, "", -1);

    // VerticalBox_1.Down = Wrap from Discord -> Twitter.
    CHECK(rt.focus_node(discord));
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), twitter);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedWrap, "VerticalBox_1",
                 "serialized", UINavigationRule::Wrap, "", -1);

    // Twitter.Down -> Issue, Issue.Down -> Credits within VerticalBox_1 subtree.
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), issue);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedWrap, "VerticalBox_1",
                 "serialized", UINavigationRule::Wrap, "", -1);
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), credits);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedWrap, "VerticalBox_1",
                 "serialized", UINavigationRule::Wrap, "", -1);

    // Credits is the bottom-most item, but its Down rule is overridden at runtime
    // (@294 -> Button_Discord), so the Wrap boundary is never reached.
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), discord);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "Button_Credits",
                 "runtime_override", UINavigationRule::Explicit, "Button_Discord", 294);

    // Credits.Up has no serialized rule -> VerticalBox_1.Up = Wrap -> nearest above is Issue.
    CHECK(rt.focus_node(credits));
    CHECK(rt.move_focus(NavDirection::Up));
    CHECK_EQ(rt.focused(), issue);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedWrap, "VerticalBox_1",
                 "serialized", UINavigationRule::Wrap, "", -1);

    // Boundary wrap: on WB_Title both vertical extremes of VerticalBox_0 carry
    // explicit rules (Button_NewGame.Up -> Exit, Button_Exit.Down -> NewGame),
    // which mask the Wrap boundary on the real screen. Attach the same recovered
    // VerticalBox_0 rules alone (no per-button rules) to exercise the boundary
    // wrap on the real layout geometry in both directions.
    NavigationRules box_only;
    CHECK_MSG(parse_rules_text(
                  R"({"schema":"dgps4.rev.ui_nav_rules/1","rules":[{"package":"WB_Title",)"
                  R"("owner_widget":"VerticalBox_0","owner_class":"VerticalBox",)"
                  R"("directions_configured":{)"
                  R"("Up":{"rule":"Wrap","target_widget":null},)"
                  R"("Down":{"rule":"Wrap","target_widget":null},)"
                  R"("Left":{"rule":"Explicit","target_widget":"Button_Discord"},)"
                  R"("Right":{"rule":"Explicit","target_widget":"Button_DeleteSaveGame"}}}]})",
                  &box_only, &err),
              err);
    rt.set_navigation_rules(box_only);
    CHECK(rt.focus_node(exit_node));
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), newgame);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedWrap, "VerticalBox_0",
                 "serialized", UINavigationRule::Wrap, "", -1);
    CHECK_EQ(rt.last_navigation().from_node, exit_node);
    CHECK_EQ(rt.last_navigation().to_node, newgame);
    CHECK(rt.focus_node(newgame));
    CHECK(rt.move_focus(NavDirection::Up));
    CHECK_EQ(rt.focused(), exit_node);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedWrap, "VerticalBox_0",
                 "serialized", UINavigationRule::Wrap, "", -1);
    CHECK_EQ(rt.last_navigation().from_node, newgame);
    CHECK_EQ(rt.last_navigation().to_node, exit_node);
}

TEST_CASE("p18_nav_rules_wb_title_horizontal_edges_fallback_and_unavailable_targets")
{
    WidgetCatalog catalog;
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_runtime_screen(rt, catalog, "WB_Title", kNavRulesRel, &err), err);

    const int newgame = node_at(rt, "Root/VerticalBox_0/Button_NewGame/NavButton");
    const int setting = node_at(rt, "Root/VerticalBox_0/Button_Setting/NavButton");
    const int exit_node = node_at(rt, "Root/VerticalBox_0/Button_Exit/NavButton");
    const int discord = node_at(rt, "Root/VerticalBox_1/Button_Discord/NavButton");
    const int del = node_at(rt, "Root/Button_DeleteSaveGame/NavButton");

    // VerticalBox_0.Left -> Button_Discord; VerticalBox_0.Right -> Button_DeleteSaveGame.
    CHECK(rt.focus_node(newgame));
    CHECK(rt.move_focus(NavDirection::Left));
    CHECK_EQ(rt.focused(), discord);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "VerticalBox_0",
                 "serialized", UINavigationRule::Explicit, "Button_Discord", -1);
    CHECK(rt.focus_node(setting));
    CHECK(rt.move_focus(NavDirection::Left));
    CHECK_EQ(rt.focused(), discord);
    CHECK(rt.focus_node(setting));
    CHECK(rt.move_focus(NavDirection::Right));
    CHECK_EQ(rt.focused(), del);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "VerticalBox_0",
                 "serialized", UINavigationRule::Explicit, "Button_DeleteSaveGame", -1);

    // Discord.Left is unset on Button_Discord and VerticalBox_1; nothing focusable
    // lies to the left, so it falls through to geometric scoring and stays put.
    CHECK(rt.focus_node(discord));
    CHECK(!rt.move_focus(NavDirection::Left));
    CHECK_EQ(rt.focused(), discord);
    CHECK(rt.last_navigation().outcome == NavigationOutcome::None);

    // Discord.Down bubbles to VerticalBox_1.Down = Wrap (existing rules kept).
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK(rt.last_navigation().outcome == NavigationOutcome::MovedWrap);

    // A collapsed explicit target (Button_Challenge inside the collapsed
    // Overlay_Challenge) cannot take focus -> TargetUnavailable, focus unchanged,
    // no geometric fallback invents another destination.
    const int challenge = rt.find_node(
        "Root/VerticalBox_0/Overlay_Challenge/Button_Challenge/NavButton");
    CHECK(challenge >= 0);
    if (challenge >= 0) {
        CHECK(!rt.can_focus(challenge));
    }

    NavigationRules synthetic;
    CHECK_MSG(parse_rules_text(
                  R"({"schema":"dgps4.rev.ui_nav_rules/1","rules":[{"package":"WB_Title",)"
                  R"("owner_widget":"Button_Exit","owner_class":"WB_UINavButton_UseImage_C",)"
                  R"("directions_configured":{)"
                  R"("Left":{"rule":"Explicit","target_widget":"Button_Challenge"},)"
                  R"("Down":{"rule":"Explicit","target_widget":"NoSuchWidget"}}}]})",
                  &synthetic, &err),
              err);
    rt.set_navigation_rules(synthetic);
    CHECK(rt.has_navigation_rules());
    CHECK(rt.focus_node(exit_node));
    CHECK(!rt.move_focus(NavDirection::Left));
    CHECK_EQ(rt.focused(), exit_node);
    expect_trace(rt.last_navigation(), NavigationOutcome::TargetUnavailable, "Button_Exit",
                 "serialized", UINavigationRule::Explicit, "Button_Challenge", -1);
    CHECK_EQ(rt.last_navigation().to_node, -1);
    CHECK(!rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), exit_node);
    expect_trace(rt.last_navigation(), NavigationOutcome::TargetUnavailable, "Button_Exit",
                 "serialized", UINavigationRule::Explicit, "NoSuchWidget", -1);

    // Clearing detaches rules; reloading another screen also resets them.
    rt.clear_navigation_rules();
    CHECK(!rt.has_navigation_rules());
    CHECK_MSG(rt.load_navigation_rules(repo_path(kNavRulesRel), &err), err);
    CHECK(rt.has_navigation_rules());
    CHECK_MSG(rt.load_extracted(catalog, "WB_Title", InstantiateOptions{}, &err), err);
    CHECK(!rt.has_navigation_rules());
    CHECK(rt.last_navigation().outcome == NavigationOutcome::None);
}

TEST_CASE("p18_nav_rules_wb_setting_stop_and_banner_explicit")
{
    WidgetCatalog catalog;
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_runtime_screen(rt, catalog, "WB_Setting", kNavRulesRel, &err), err);

    const int default_btn =
        node_at(rt, "Root/PanelOverlay/Content/HeaderOverlay/DefaultButton/NavButton");
    const int row_quality =
        node_at(rt, "Root/PanelOverlay/Content/UINavSwitcher/PageBasic/ColBasicLeft/Row_Quality/NavButton");
    const char* kMasterPath =
        "Root/PanelOverlay/Content/UINavSwitcher/PageSound/ColSoundLeft/Row_VolumeMaster/Overlay_Root/NavButton";
    const int row_master = node_at(rt, kMasterPath);

    // DefaultButton.Up = Stop: consumes the key, focus unchanged (no geometric fallback).
    CHECK(rt.focus_node(default_btn));
    CHECK(!rt.move_focus(NavDirection::Up));
    CHECK_EQ(rt.focused(), default_btn);
    expect_trace(rt.last_navigation(), NavigationOutcome::Stopped, "DefaultButton",
                 "serialized", UINavigationRule::Stop, "", -1);
    CHECK_EQ(rt.last_navigation().from_node, default_btn);
    CHECK_EQ(rt.last_navigation().to_node, -1);

    // Row_Quality.Up -> DefaultButton (explicit, owner is the outer row widget).
    CHECK(rt.focus_node(row_quality));
    CHECK(rt.move_focus(NavDirection::Up));
    CHECK_EQ(rt.focused(), default_btn);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "Row_Quality",
                 "serialized", UINavigationRule::Explicit, "DefaultButton", -1);

    // PageSound is the second UINavSwitcher child; Row_VolumeMaster.Up -> DefaultButton.
    CHECK(rt.set_switcher_index("Root/PanelOverlay/Content/UINavSwitcher", 1));
    CHECK(rt.can_focus(row_master));
    CHECK(rt.focus_node(row_master));
    CHECK(rt.move_focus(NavDirection::Up));
    CHECK_EQ(rt.focused(), default_btn);
    expect_trace(rt.last_navigation(), NavigationOutcome::MovedExplicit, "Row_VolumeMaster",
                 "serialized", UINavigationRule::Explicit, "DefaultButton", -1);

    // Row_VolumeMaster has no Down rule and no ancestor rule -> geometric fallback.
    CHECK(rt.focus_node(row_master));
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK(rt.focused() != row_master);
    CHECK(rt.last_navigation().outcome == NavigationOutcome::MovedGeometric);
    CHECK_EQ(rt.last_navigation().rule_source, std::string("geometric"));
    const int row_bgm = node_at(
        rt, "Root/PanelOverlay/Content/UINavSwitcher/PageSound/ColSoundLeft/Row_VolumeBGM/Overlay_Root/NavButton");
    CHECK_EQ(rt.focused(), row_bgm);

    // LanguageButtonPanel has an extracted (all-unset) navigation export; no rules apply.
    const NavigationOwnerRules* language =
        rt.navigation_rules().find_owner("WB_Setting", "LanguageButtonPanel", "UniformGridPanel");
    CHECK(language != nullptr);
    if (language != nullptr) {
        CHECK(language->rules_extracted);
        for (int d = 0; d < 4; ++d) {
            CHECK(!language->directions[static_cast<std::size_t>(d)].configured);
        }
    }
}

TEST_CASE("p18_nav_rules_wb_maingame_custom_rules_are_blocked_not_invented")
{
    WidgetCatalog catalog;
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_runtime_screen(rt, catalog, "WB_MainGame_BeforeStart_V2", kNavRulesRel, &err),
              err);

    // WB_ChoiseHandItem_Right.Left/Right = Custom(CustomNav_ToCard).
    const int choise_right = node_at(rt, "CanvasPanel_32/WB_ChoiseHandItem_Right/NavButton");
    CHECK(rt.can_focus(choise_right));
    CHECK(rt.focus_node(choise_right));
    CHECK(!rt.move_focus(NavDirection::Left));
    CHECK_EQ(rt.focused(), choise_right);
    expect_trace(rt.last_navigation(), NavigationOutcome::CustomBlocked,
                 "WB_ChoiseHandItem_Right", "serialized", UINavigationRule::Custom,
                 "CustomNav_ToCard", -1);
    CHECK_EQ(rt.last_navigation().to_node, -1);
    CHECK(!rt.move_focus(NavDirection::Right));
    CHECK_EQ(rt.focused(), choise_right);
    expect_trace(rt.last_navigation(), NavigationOutcome::CustomBlocked,
                 "WB_ChoiseHandItem_Right", "serialized", UINavigationRule::Custom,
                 "CustomNav_ToCard", -1);

    // Card_11 lives in WidgetSwitcher child index 1 (HorizontalBox_1); activate
    // that page to arrange it, then check Left/Right = Custom(CustomNav_ToHand).
    const int card11 =
        node_at(rt, "CanvasPanel_32/WidgetSwitcher/HorizontalBox_1/Card_11/NavButton");
    CHECK(rt.set_switcher_index("CanvasPanel_32/WidgetSwitcher", 1));
    CHECK_MSG(rt.can_focus(card11), "Card_11/NavButton must be focusable on page 1");
    CHECK(rt.focus_node(card11));
    CHECK(!rt.move_focus(NavDirection::Left));
    CHECK_EQ(rt.focused(), card11);
    expect_trace(rt.last_navigation(), NavigationOutcome::CustomBlocked, "Card_11",
                 "serialized", UINavigationRule::Custom, "CustomNav_ToHand", -1);
    CHECK(!rt.move_focus(NavDirection::Right));
    CHECK_EQ(rt.focused(), card11);
    expect_trace(rt.last_navigation(), NavigationOutcome::CustomBlocked, "Card_11",
                 "serialized", UINavigationRule::Custom, "CustomNav_ToHand", -1);

    // The three recovered SetNavigationRuleExplicit calls in this package bind
    // their owner to dynamic local-array items, so none are applied statically.
    const NavigationRules& rules = rt.navigation_rules();
    int dynamic_here = 0;
    for (const RuntimeNavigationOverride& o : rules.runtime_overrides()) {
        if (o.package == "WB_MainGame_BeforeStart_V2") {
            ++dynamic_here;
            CHECK(o.owner_widget.empty());
        }
    }
    CHECK_EQ(dynamic_here, 3);
    const EffectiveNavigationRule eff =
        rules.effective_rule("WB_MainGame_BeforeStart_V2", "WB_ChoiseHandItem_Right",
                             NavDirection::Left);
    CHECK(eff.configured);
    CHECK(eff.rule == UINavigationRule::Custom);
    CHECK_EQ(eff.target_widget, std::string("CustomNav_ToCard"));
    CHECK(!eff.from_runtime_override);
}

// ---------------------------------------------------------------------------
// ui_animation against real extracted layouts
// ---------------------------------------------------------------------------

TEST_CASE("p18_anim_parse_interp_visibility_and_curve_helpers")
{
    CHECK(flow::visibility_from_eslate_byte(0) == Visibility::Visible);
    CHECK(flow::visibility_from_eslate_byte(1) == Visibility::Collapsed);
    CHECK(flow::visibility_from_eslate_byte(2) == Visibility::Hidden);
    CHECK(flow::visibility_from_eslate_byte(3) == Visibility::HitTestInvisible);
    CHECK(flow::visibility_from_eslate_byte(4) == Visibility::SelfHitTestInvisible);

    flow::AnimCurve linear;
    linear.keys.push_back(flow::AnimKey{0.0, 0.0, flow::AnimInterp::Linear});
    linear.keys.push_back(flow::AnimKey{100.0, 10.0, flow::AnimInterp::Linear});
    CHECK_NEAR(linear.sample(0.0), 0.0, 1e-9);
    CHECK_NEAR(linear.sample(25.0), 2.5, 1e-9);
    CHECK_NEAR(linear.sample(100.0), 10.0, 1e-9);
    CHECK_NEAR(linear.sample(250.0), 10.0, 1e-9);

    flow::AnimCurve constant;
    constant.keys.push_back(flow::AnimKey{0.0, 0.0, flow::AnimInterp::Constant});
    constant.keys.push_back(flow::AnimKey{100.0, 10.0, flow::AnimInterp::Constant});
    CHECK_NEAR(constant.sample(0.0), 0.0, 1e-9);
    CHECK_NEAR(constant.sample(99.5), 0.0, 1e-9);
    CHECK_NEAR(constant.sample(100.0), 10.0, 1e-9);
    CHECK_NEAR(constant.sample(300.0), 10.0, 1e-9);

    // WB_InteractInputButton: two 1-float + 1-visibility animations.
    JsonValue doc;
    std::string err;
    CHECK_MSG(load_repo_json("analysis/ui/layouts/widgets/Bacchus/Art/UI/SeachMode/WB_InteractInputButton.json",
                             &doc, &err),
              err);
    const std::vector<flow::WidgetAnimation> anims = flow::parse_widget_animations(doc);
    CHECK_EQ(anims.size(), static_cast<std::size_t>(2));
    const flow::WidgetAnimation* fade_in = flow::find_animation(anims, "FadeIn_INST");
    const flow::WidgetAnimation* fade_out = flow::find_animation(anims, "FadeOut_INST");
    CHECK(fade_in != nullptr);
    CHECK(fade_out != nullptr);
    CHECK(flow::find_animation(anims, "Missing_INST") == nullptr);
    if (fade_in != nullptr && fade_out != nullptr) {
        CHECK_EQ(fade_in->float_tracks.size(), static_cast<std::size_t>(1));
        CHECK_EQ(fade_in->transform_tracks.size(), static_cast<std::size_t>(0));
        CHECK_EQ(fade_in->visibility_tracks.size(), static_cast<std::size_t>(1));
        CHECK_EQ(fade_out->float_tracks.size(), static_cast<std::size_t>(1));
        CHECK_EQ(fade_out->visibility_tracks.size(), static_cast<std::size_t>(1));
        CHECK_NEAR(fade_in->duration_seconds(), 18001.0 / 60000.0, 1e-9);
        CHECK_NEAR(fade_out->duration_seconds(), 15001.0 / 60000.0, 1e-9);
        CHECK_EQ(fade_in->tick_resolution, 60000.0);
        const flow::VisibilityTrack& vin = fade_in->visibility_tracks[0];
        CHECK_EQ(vin.widget_name, std::string("Overlay_31"));
        CHECK_EQ(vin.sample(0.0), 3);
        const flow::VisibilityTrack& vout = fade_out->visibility_tracks[0];
        CHECK_EQ(vout.widget_name, std::string("Overlay_31"));
        CHECK_EQ(vout.sample(0.0), 4);
        CHECK_EQ(vout.sample(14999.0), 4);
        CHECK_EQ(vout.sample(15000.0), 1);
    }
}

TEST_CASE("p18_anim_wb_title_parse_sample_and_apply_to_screen_runtime")
{
    JsonValue doc;
    std::string err;
    CHECK_MSG(load_repo_json("analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Title.json", &doc,
                             &err),
              err);
    const std::vector<flow::WidgetAnimation> anims = flow::parse_widget_animations(doc);
    CHECK_EQ(anims.size(), static_cast<std::size_t>(3));
    const flow::WidgetAnimation* fade_out = flow::find_animation(anims, "FadeOut_INST");
    const flow::WidgetAnimation* fade_in = flow::find_animation(anims, "FadeInV2_INST");
    const flow::WidgetAnimation* black_in = flow::find_animation(anims, "BlackIn_INST");
    CHECK(fade_out != nullptr);
    CHECK(fade_in != nullptr);
    CHECK(black_in != nullptr);
    if (fade_out == nullptr || fade_in == nullptr || black_in == nullptr) {
        return;
    }

    // FadeOut_INST: single RenderOpacity track; its binding targets the root
    // user-widget export name WB_Title_C_67 (is_root_widget) which is remapped
    // to the document root node "Root" (helper agent-33 fix).
    CHECK_NEAR(fade_out->duration_seconds(), 180001.0 / 60000.0, 1e-9);
    CHECK_EQ(fade_out->float_tracks.size(), static_cast<std::size_t>(1));
    CHECK_EQ(fade_out->transform_tracks.size(), static_cast<std::size_t>(0));
    CHECK_EQ(fade_out->visibility_tracks.size(), static_cast<std::size_t>(0));
    const flow::FloatTrack& fo = fade_out->float_tracks[0];
    CHECK_EQ(fo.widget_name, std::string("Root"));
    CHECK_EQ(fo.property, std::string("RenderOpacity"));
    CHECK_EQ(fo.curve.keys.size(), static_cast<std::size_t>(3));
    CHECK_NEAR(fo.curve.sample(0.0), 1.0, 1e-9);
    CHECK_NEAR(fo.curve.sample(15000.0), 1.0, 1e-9);
    CHECK_NEAR(fo.curve.sample(45000.0), 0.5, 1e-6);
    CHECK_NEAR(fo.curve.sample(75000.0), 0.0, 1e-9);
    CHECK_NEAR(fo.curve.sample(180000.0), 0.0, 1e-9);

    // FadeInV2_INST: 14 opacity + 10 transform tracks over 72001 ticks.
    CHECK_NEAR(fade_in->duration_seconds(), 72001.0 / 60000.0, 1e-9);
    CHECK_EQ(fade_in->float_tracks.size(), static_cast<std::size_t>(14));
    CHECK_EQ(fade_in->transform_tracks.size(), static_cast<std::size_t>(10));
    CHECK_EQ(fade_in->visibility_tracks.size(), static_cast<std::size_t>(0));

    // BlackIn_INST: single opacity track on "Black", 0 -> 1 over 60000 ticks.
    CHECK_NEAR(black_in->duration_seconds(), 60001.0 / 60000.0, 1e-9);
    CHECK_EQ(black_in->float_tracks.size(), static_cast<std::size_t>(1));
    CHECK_EQ(black_in->float_tracks[0].widget_name, std::string("Black"));
    CHECK_NEAR(black_in->float_tracks[0].curve.sample(30000.0), 0.5, 1e-6);

    // Sample FadeInV2 at t=0.9s (frame 54000): Overlay_StreamGuide opacity 0.5,
    // translation (-50, 0).
    std::vector<flow::ActiveAnimationRef> active;
    active.push_back(flow::ActiveAnimationRef{fade_in, 0.9, 1.0, false});
    flow::LayerAnimationState state = flow::sample_animation_state(active, {});
    CHECK_EQ(state.opacity_scale.size(), static_cast<std::size_t>(14));
    CHECK_EQ(state.transforms.size(), static_cast<std::size_t>(10));
    CHECK(state.visibility.empty());
    auto oit = state.opacity_scale.find("Overlay_StreamGuide");
    CHECK(oit != state.opacity_scale.end());
    if (oit != state.opacity_scale.end()) {
        CHECK_NEAR(oit->second, 0.5f, 1e-4f);
    }
    auto tit = state.transforms.find("Overlay_StreamGuide");
    CHECK(tit != state.transforms.end());
    if (tit != state.transforms.end()) {
        CHECK(tit->second.present);
        CHECK_NEAR(tit->second.translation.x, -50.0f, 1e-3f);
        CHECK_NEAR(tit->second.translation.y, 0.0f, 1e-4f);
    }

    // Apply to a real WB_Title ScreenRuntime.
    ScreenRuntime rt;
    WidgetCatalog catalog;
    CHECK_MSG(load_runtime_screen(rt, catalog, "WB_Title", nullptr, &err), err);
    const int overlay_idx = node_at(rt, "Root/Box_StreamGuide/Overlay_StreamGuide");
    const std::size_t overlay_sz = static_cast<std::size_t>(overlay_idx);
    CHECK_NEAR(rt.layout().opacity[overlay_sz], 1.0f, 1e-6f);

    flow::LayerAnimationState previous;
    std::vector<std::string> unresolved;
    flow::apply_animation_state(rt, state, &previous, &unresolved);
    CHECK(unresolved.empty());
    CHECK_NEAR(rt.layout().opacity[overlay_sz], 0.5f, 1e-4f);
    CHECK(rt.model().nodes[overlay_sz].render_transform.present);
    CHECK_NEAR(rt.model().nodes[overlay_sz].render_transform.translation.x, -50.0f, 1e-3f);
    CHECK(!previous.opacity_scale.empty());
    CHECK(!previous.transforms.empty());

    // Clear animation overrides -> original opacity/transform restored.
    flow::LayerAnimationState empty;
    flow::apply_animation_state(rt, empty, &previous, &unresolved);
    CHECK(unresolved.empty());
    CHECK_NEAR(rt.layout().opacity[overlay_sz], 1.0f, 1e-6f);
    CHECK(!rt.model().nodes[overlay_sz].render_transform.present);

    // BlackIn_INST at t=0.5s samples RenderOpacity 0.5 on "Black". The model's
    // base render_opacity for Root/Black is 0.0 (fade-in from transparent);
    // the owner added an absolute RenderOpacity override (UMG tracks replace
    // the authored RenderOpacity), so the effective opacity becomes 0.5 and
    // returns to the authored 0.0 when the animation state is cleared.
    const int black_idx = node_at(rt, "Root/Black");
    const std::size_t black_sz = static_cast<std::size_t>(black_idx);
    CHECK_NEAR(rt.model().nodes[black_sz].render_opacity, 0.0f, 1e-6f);
    CHECK_NEAR(rt.layout().opacity[black_sz], 0.0f, 1e-6f);
    std::vector<flow::ActiveAnimationRef> black_active;
    black_active.push_back(flow::ActiveAnimationRef{black_in, 0.5, 1.0, false});
    flow::LayerAnimationState black_state = flow::sample_animation_state(black_active, {});
    CHECK_EQ(black_state.opacity_scale.size(), static_cast<std::size_t>(1));
    auto bit = black_state.opacity_scale.find("Black");
    CHECK(bit != black_state.opacity_scale.end());
    if (bit != black_state.opacity_scale.end()) {
        CHECK_NEAR(bit->second, 0.5f, 1e-4f);
    }
    flow::apply_animation_state(rt, black_state, &previous, &unresolved);
    CHECK(unresolved.empty());
    CHECK_NEAR(rt.layout().opacity[black_sz], 0.5f, 1e-4f);
    flow::apply_animation_state(rt, empty, &previous, &unresolved);
    CHECK_NEAR(rt.layout().opacity[black_sz], 0.0f, 1e-6f);

    // FadeOut_INST binds the root user-widget export name WB_Title_C_67, which
    // parse remaps to the document root node "Root"; apply resolves it and
    // fades the whole title subtree (root opacity 0.5 -> children inherit 0.5).
    std::vector<flow::ActiveAnimationRef> fo_active;
    fo_active.push_back(flow::ActiveAnimationRef{fade_out, 0.75, 1.0, false});
    flow::LayerAnimationState fo_state = flow::sample_animation_state(fo_active, {});
    auto foit = fo_state.opacity_scale.find("Root");
    CHECK(foit != fo_state.opacity_scale.end());
    if (foit != fo_state.opacity_scale.end()) {
        CHECK_NEAR(foit->second, 0.5f, 1e-4f);
    }
    std::vector<std::string> fo_unresolved;
    flow::LayerAnimationState fo_prev;
    flow::apply_animation_state(rt, fo_state, &fo_prev, &fo_unresolved);
    CHECK(fo_unresolved.empty());
    CHECK_NEAR(rt.layout().opacity[overlay_sz], 0.5f, 1e-4f);
    flow::apply_animation_state(rt, empty, &fo_prev, &fo_unresolved);
    CHECK(fo_unresolved.empty());
    CHECK_NEAR(rt.layout().opacity[overlay_sz], 1.0f, 1e-6f);
}

TEST_CASE("p18_anim_wb_interact_visibility_and_wb_coin_transform_sampling")
{
    JsonValue doc;
    std::string err;

    // WB_InteractInputButton: FadeIn brings the collapsed Overlay_31 back as
    // HitTestInvisible while fading opacity 0 -> 1; FadeOut ends Collapsed.
    ScreenRuntime rt;
    WidgetCatalog catalog;
    CHECK_MSG(load_runtime_screen(rt, catalog, "WB_InteractInputButton", nullptr, &err), err);
    CHECK_MSG(load_repo_json("analysis/ui/layouts/widgets/Bacchus/Art/UI/SeachMode/WB_InteractInputButton.json",
                             &doc, &err),
              err);
    const std::vector<flow::WidgetAnimation> interact_anims = flow::parse_widget_animations(doc);
    const flow::WidgetAnimation* fade_in = flow::find_animation(interact_anims, "FadeIn_INST");
    const flow::WidgetAnimation* fade_out = flow::find_animation(interact_anims, "FadeOut_INST");
    CHECK(fade_in != nullptr);
    CHECK(fade_out != nullptr);
    if (fade_in == nullptr || fade_out == nullptr) {
        return;
    }
    const int overlay_idx = node_at(rt, "CanvasPanel_24/Overlay_31");
    const std::size_t overlay_sz = static_cast<std::size_t>(overlay_idx);
    CHECK(rt.node_visibility(overlay_idx) == Visibility::Collapsed);

    std::vector<flow::ActiveAnimationRef> in_active;
    in_active.push_back(flow::ActiveAnimationRef{fade_in, 0.0, 1.0, false});
    flow::LayerAnimationState in_state = flow::sample_animation_state(in_active, {});
    CHECK_EQ(in_state.opacity_scale.size(), static_cast<std::size_t>(1));
    CHECK_EQ(in_state.visibility.size(), static_cast<std::size_t>(1));
    auto iop = in_state.opacity_scale.find("Overlay_31");
    CHECK(iop != in_state.opacity_scale.end());
    if (iop != in_state.opacity_scale.end()) {
        CHECK_NEAR(iop->second, 0.0f, 1e-6f);
    }
    auto ivis = in_state.visibility.find("Overlay_31");
    CHECK(ivis != in_state.visibility.end());
    if (ivis != in_state.visibility.end()) {
        CHECK(ivis->second == Visibility::HitTestInvisible);
    }
    flow::LayerAnimationState previous;
    std::vector<std::string> unresolved;
    flow::apply_animation_state(rt, in_state, &previous, &unresolved);
    CHECK(unresolved.empty());
    CHECK(rt.node_visibility(overlay_idx) == Visibility::HitTestInvisible);
    CHECK_NEAR(rt.layout().opacity[overlay_sz], 0.0f, 1e-6f);

    // FadeOut at t=0.25s (frame 15000): opacity 0, Visibility -> Collapsed.
    std::vector<flow::ActiveAnimationRef> out_active;
    out_active.push_back(flow::ActiveAnimationRef{fade_out, 0.25, 1.0, false});
    flow::LayerAnimationState out_state = flow::sample_animation_state(out_active, {});
    auto oop = out_state.opacity_scale.find("Overlay_31");
    CHECK(oop != out_state.opacity_scale.end());
    if (oop != out_state.opacity_scale.end()) {
        CHECK_NEAR(oop->second, 0.0f, 1e-5f);
    }
    auto ovis = out_state.visibility.find("Overlay_31");
    CHECK(ovis != out_state.visibility.end());
    if (ovis != out_state.visibility.end()) {
        CHECK(ovis->second == Visibility::Collapsed);
    }
    flow::apply_animation_state(rt, out_state, &previous, &unresolved);
    CHECK(unresolved.empty());
    CHECK(rt.node_visibility(overlay_idx) == Visibility::Collapsed);
    CHECK_NEAR(rt.layout().opacity[overlay_sz], 0.0f, 1e-5f);

    // FadeOut at t=0: SelfHitTestInvisible with opacity 1.
    std::vector<flow::ActiveAnimationRef> out0_active;
    out0_active.push_back(flow::ActiveAnimationRef{fade_out, 0.0, 1.0, false});
    flow::LayerAnimationState out0_state = flow::sample_animation_state(out0_active, {});
    auto ov0 = out0_state.visibility.find("Overlay_31");
    CHECK(ov0 != out0_state.visibility.end());
    if (ov0 != out0_state.visibility.end()) {
        CHECK(ov0->second == Visibility::SelfHitTestInvisible);
    }
    auto op0 = out0_state.opacity_scale.find("Overlay_31");
    CHECK(op0 != out0_state.opacity_scale.end());
    if (op0 != out0_state.opacity_scale.end()) {
        CHECK_NEAR(op0->second, 1.0f, 1e-6f);
    }

    // Removing animations restores original Collapsed visibility and opacity 1.
    flow::LayerAnimationState empty;
    flow::apply_animation_state(rt, empty, &previous, &unresolved);
    CHECK(rt.node_visibility(overlay_idx) == Visibility::Collapsed);
    CHECK_NEAR(rt.layout().opacity[overlay_sz], 1.0f, 1e-5f);

    // WB_Coin.ShowChangeValue_INST: opacity + transform + visibility together.
    CHECK_MSG(load_repo_json("analysis/ui/layouts/widgets/Bacchus/Art/UI/Common/WB_Coin.json", &doc,
                             &err),
              err);
    const std::vector<flow::WidgetAnimation> coin_anims = flow::parse_widget_animations(doc);
    const flow::WidgetAnimation* show = flow::find_animation(coin_anims, "ShowChangeValue_INST");
    CHECK(show != nullptr);
    if (show == nullptr) {
        return;
    }
    CHECK_NEAR(show->duration_seconds(), 60001.0 / 60000.0, 1e-9);
    CHECK_EQ(show->float_tracks.size(), static_cast<std::size_t>(1));
    CHECK_EQ(show->transform_tracks.size(), static_cast<std::size_t>(1));
    CHECK_EQ(show->visibility_tracks.size(), static_cast<std::size_t>(1));
    CHECK_EQ(show->float_tracks[0].widget_name, std::string("Overlay_0"));
    CHECK_EQ(show->transform_tracks[0].widget_name, std::string("Overlay_0"));
    CHECK_EQ(show->visibility_tracks[0].widget_name, std::string("Money_text_ChangeValue"));
    CHECK_EQ(show->visibility_tracks[0].sample(0.0), 4);

    std::vector<flow::ActiveAnimationRef> coin_active;
    coin_active.push_back(flow::ActiveAnimationRef{show, 0.125, 1.0, false});
    flow::LayerAnimationState coin_mid = flow::sample_animation_state(coin_active, {});
    CHECK_EQ(coin_mid.opacity_scale.size(), static_cast<std::size_t>(1));
    CHECK_EQ(coin_mid.transforms.size(), static_cast<std::size_t>(1));
    CHECK_EQ(coin_mid.visibility.size(), static_cast<std::size_t>(1));
    auto cop = coin_mid.opacity_scale.find("Overlay_0");
    CHECK(cop != coin_mid.opacity_scale.end());
    if (cop != coin_mid.opacity_scale.end()) {
        CHECK_NEAR(cop->second, 0.5f, 1e-4f);
    }
    auto ctr = coin_mid.transforms.find("Overlay_0");
    CHECK(ctr != coin_mid.transforms.end());
    if (ctr != coin_mid.transforms.end()) {
        CHECK(ctr->second.present);
        CHECK_NEAR(ctr->second.translation.x, 0.0f, 1e-4f);
        CHECK_NEAR(ctr->second.translation.y, 15.0f, 1e-3f);
    }
    auto cvis = coin_mid.visibility.find("Money_text_ChangeValue");
    CHECK(cvis != coin_mid.visibility.end());
    if (cvis != coin_mid.visibility.end()) {
        CHECK(cvis->second == Visibility::SelfHitTestInvisible);
    }

    // At t=0.25s (frame 15000) opacity reaches 1.0 and the transform section
    // (range 0..15000 inclusive) settles at translation (0, 0).
    std::vector<flow::ActiveAnimationRef> coin_hold_active;
    coin_hold_active.push_back(flow::ActiveAnimationRef{show, 0.25, 1.0, false});
    flow::LayerAnimationState coin_hold = flow::sample_animation_state(coin_hold_active, {});
    auto chop = coin_hold.opacity_scale.find("Overlay_0");
    CHECK(chop != coin_hold.opacity_scale.end());
    if (chop != coin_hold.opacity_scale.end()) {
        CHECK_NEAR(chop->second, 1.0f, 1e-5f);
    }
    auto chtr = coin_hold.transforms.find("Overlay_0");
    CHECK(chtr != coin_hold.transforms.end());
    if (chtr != coin_hold.transforms.end()) {
        CHECK_NEAR(chtr->second.translation.y, 0.0f, 1e-4f);
    }

    // At t=0.5s (frame 30000) the transform section is inactive (dropped from
    // the layer state) while Overlay_0 holds opacity 1.0 until frame 51000.
    std::vector<flow::ActiveAnimationRef> coin_late_active;
    coin_late_active.push_back(flow::ActiveAnimationRef{show, 0.5, 1.0, false});
    flow::LayerAnimationState coin_late = flow::sample_animation_state(coin_late_active, {});
    CHECK(coin_late.opacity_scale.find("Overlay_0") != coin_late.opacity_scale.end());
    CHECK(coin_late.transforms.find("Overlay_0") == coin_late.transforms.end());
}

TEST_CASE("p18_anim_wb_gamemenu_linear_and_wb_runskill_blurstrength")
{
    JsonValue doc;
    std::string err;

    // WB_GameMenu.In_INST: 20 float + 16 transform tracks; Dim fades linearly 0->1.
    CHECK_MSG(load_repo_json("analysis/ui/layouts/widgets/Bacchus/Art/UI/GameMenu/WB_GameMenu.json",
                             &doc, &err),
              err);
    const std::vector<flow::WidgetAnimation> menu_anims = flow::parse_widget_animations(doc);
    CHECK_EQ(menu_anims.size(), static_cast<std::size_t>(3));  // In/Out/Exit
    const flow::WidgetAnimation* menu_in = flow::find_animation(menu_anims, "In_INST");
    const flow::WidgetAnimation* menu_out = flow::find_animation(menu_anims, "Out_INST");
    const flow::WidgetAnimation* menu_exit = flow::find_animation(menu_anims, "Exit_INST");
    CHECK(menu_in != nullptr);
    CHECK(menu_out != nullptr);
    CHECK(menu_exit != nullptr);
    if (menu_in == nullptr || menu_out == nullptr || menu_exit == nullptr) {
        return;
    }
    CHECK_NEAR(menu_in->duration_seconds(), 43201.0 / 60000.0, 1e-9);
    CHECK_EQ(menu_in->float_tracks.size(), static_cast<std::size_t>(20));
    // 17 transform tracks including the scale-only WB_Common_Frame section
    // (helper agent-33 closed the scale-only parse gap).
    CHECK_EQ(menu_in->transform_tracks.size(), static_cast<std::size_t>(17));
    CHECK_EQ(menu_in->visibility_tracks.size(), static_cast<std::size_t>(0));

    std::vector<flow::ActiveAnimationRef> menu_active;
    menu_active.push_back(flow::ActiveAnimationRef{menu_in, 0.075, 1.0, false});  // frame 4500
    flow::LayerAnimationState menu_state = flow::sample_animation_state(menu_active, {});
    auto dim = menu_state.opacity_scale.find("Dim");
    CHECK(dim != menu_state.opacity_scale.end());
    if (dim != menu_state.opacity_scale.end()) {
        CHECK_NEAR(dim->second, 0.5f, 1e-5f);
    }
    auto bg = menu_state.opacity_scale.find("BackgroundImage");
    CHECK(bg != menu_state.opacity_scale.end());
    if (bg != menu_state.opacity_scale.end()) {
        CHECK_NEAR(bg->second, 4500.0 / 10800.0, 1e-5f);
    }
    // WB_Common_Frame's Scale-only transform track (0: 1.05 -> 16800: 1.0) is
    // parsed and sampled even without a Translation channel (agent-33 fix).
    auto frame_tr = menu_state.transforms.find("WB_Common_Frame");
    CHECK(frame_tr != menu_state.transforms.end());
    if (frame_tr != menu_state.transforms.end()) {
        CHECK(frame_tr->second.present);
        CHECK(frame_tr->second.scale.x > 1.03f && frame_tr->second.scale.x < 1.05f);
        CHECK_NEAR(frame_tr->second.scale.x, frame_tr->second.scale.y, 1e-5f);
    }

    std::vector<flow::ActiveAnimationRef> menu_late_active;
    menu_late_active.push_back(flow::ActiveAnimationRef{menu_in, 0.6, 1.0, false});  // frame 36000
    flow::LayerAnimationState menu_late = flow::sample_animation_state(menu_late_active, {});
    auto soul = menu_late.opacity_scale.find("SoulPanel");
    CHECK(soul != menu_late.opacity_scale.end());
    if (soul != menu_late.opacity_scale.end()) {
        CHECK_NEAR(soul->second, 4800.0 / 8640.0, 1e-5f);
    }
    // SoulPanel Translation track: -24 @31200 -> 0 @42000 (cubic, zero end
    // tangents), so frame 36000 (u=4/9) evaluates to -24*(1 - 304/729).
    auto soul_tr = menu_late.transforms.find("SoulPanel");
    CHECK(soul_tr != menu_late.transforms.end());
    if (soul_tr != menu_late.transforms.end()) {
        CHECK(soul_tr->second.present);
        CHECK_NEAR(soul_tr->second.translation.x, -10200.0 / 729.0, 1e-3);
        CHECK_NEAR(soul_tr->second.translation.y, 0.0f, 1e-5f);
    }

    // WB_MainGame_RunSkill.Start_Full_INST: RenderOpacity + BlurStrength float tracks.
    CHECK_MSG(load_repo_json(
                  "analysis/ui/layouts/widgets/Bacchus/Art/UI/MainGame/RunSkill/WB_MainGame_RunSkill.json",
                  &doc, &err),
              err);
    const std::vector<flow::WidgetAnimation> skill_anims = flow::parse_widget_animations(doc);
    const flow::WidgetAnimation* start_full = flow::find_animation(skill_anims, "Start_Full_INST");
    CHECK(start_full != nullptr);
    if (start_full == nullptr) {
        return;
    }
    CHECK_NEAR(start_full->duration_seconds(), 180001.0 / 60000.0, 1e-9);
    CHECK_EQ(start_full->float_tracks.size(), static_cast<std::size_t>(2));
    CHECK_EQ(start_full->transform_tracks.size(), static_cast<std::size_t>(0));
    const flow::FloatTrack* blur = nullptr;
    const flow::FloatTrack* dark = nullptr;
    for (const flow::FloatTrack& t : start_full->float_tracks) {
        if (t.property == "BlurStrength") blur = &t;
        if (t.property == "RenderOpacity" && t.widget_name == "Dark") dark = &t;
    }
    CHECK(blur != nullptr);
    CHECK(dark != nullptr);
    if (blur != nullptr) {
        CHECK_EQ(blur->widget_name, std::string("BackgroundBlur_27"));
        CHECK_EQ(blur->curve.keys.size(), static_cast<std::size_t>(4));
        CHECK_NEAR(blur->curve.sample(0.0), 0.0, 1e-9);
        CHECK_NEAR(blur->curve.sample(9000.0), 0.0, 1e-9);
        CHECK_NEAR(blur->curve.sample(50000.0), 3.5, 1e-9);
        CHECK_NEAR(blur->curve.sample(129000.0), 3.5, 1e-9);
        CHECK_NEAR(blur->curve.sample(180000.0), 0.0, 1e-9);
    }
    if (dark != nullptr) {
        CHECK_EQ(dark->widget_name, std::string("Dark"));
        CHECK_NEAR(dark->curve.sample(60000.0), 0.3, 1e-9);
    }

    // sample_animation_state only emits RenderOpacity float tracks; BlurStrength
    // is parsed and sampleable but LayerAnimationState has no blur channel yet.
    std::vector<flow::ActiveAnimationRef> skill_active;
    skill_active.push_back(flow::ActiveAnimationRef{start_full, 1.0, 1.0, false});
    flow::LayerAnimationState skill_state = flow::sample_animation_state(skill_active, {});
    CHECK_EQ(skill_state.opacity_scale.size(), static_cast<std::size_t>(1));
    CHECK(skill_state.opacity_scale.find("BackgroundBlur_27") == skill_state.opacity_scale.end());
    auto dark_it = skill_state.opacity_scale.find("Dark");
    CHECK(dark_it != skill_state.opacity_scale.end());
    if (dark_it != skill_state.opacity_scale.end()) {
        CHECK_NEAR(dark_it->second, 0.3f, 1e-5f);
    }
}

TEST_CASE("p18_anim_known_gap_scale_only_transform_tracks_are_skipped")
{
    // Evidence for a concrete parser gap (ui_animation.cpp only creates a
    // TransformTrack when a Translation channel is present): the recovered
    // WB_MainGame_SkillCard_Draw.ChangeToCard_INST animation has a
    // MovieScene2DTransformTrack carrying 10 constant-interpolated Scale keys
    // on "Image" but no Translation channel, so parse_widget_animations drops
    // it and the animation comes back empty. This test pins the observed
    // behavior so fixing the parser updates it deliberately.
    JsonValue doc;
    std::string err;
    CHECK_MSG(load_repo_json(
                  "analysis/ui/layouts/widgets/Bacchus/Art/UI/MainGame/DrawCard/WB_MainGame_SkillCard_Draw.json",
                  &doc, &err),
              err);

    int raw_scale_channels = 0;
    int raw_scale_keys = 0;
    const JsonValue* anims = doc.find("animations");
    CHECK(anims != nullptr && anims->is_array());
    if (anims != nullptr && anims->is_array()) {
        for (const JsonValue& a : anims->array_items) {
            if (!a.is_object() || a.get_string("name", "") != "ChangeToCard_INST") continue;
            const JsonValue* bindings = a.find("bindings");
            if (bindings == nullptr || !bindings->is_array()) continue;
            for (const JsonValue& b : bindings->array_items) {
                const JsonValue* tracks = b.find("tracks");
                if (tracks == nullptr || !tracks->is_array()) continue;
                for (const JsonValue& t : tracks->array_items) {
                    const JsonValue* sections = t.find("sections");
                    if (sections == nullptr || !sections->is_array()) continue;
                    for (const JsonValue& s : sections->array_items) {
                        const JsonValue* channels = s.find("channels");
                        if (channels == nullptr || !channels->is_object()) continue;
                        const JsonValue* scale = channels->find("Scale");
                        if (scale == nullptr || !scale->is_array()) continue;
                        for (const JsonValue& ch : scale->array_items) {
                            ++raw_scale_channels;
                            const JsonValue* keys = ch.find("keys");
                            if (keys != nullptr && keys->is_array()) {
                                raw_scale_keys += static_cast<int>(keys->array_items.size());
                            }
                        }
                    }
                }
            }
        }
    }
    CHECK_EQ(raw_scale_channels, 2);
    CHECK_EQ(raw_scale_keys, 20);

    const std::vector<flow::WidgetAnimation> anims_parsed = flow::parse_widget_animations(doc);
    CHECK_EQ(anims_parsed.size(), static_cast<std::size_t>(2));  // Draw_INST, ChangeToCard_INST
    const flow::WidgetAnimation* change = flow::find_animation(anims_parsed, "ChangeToCard_INST");
    CHECK(change != nullptr);
    if (change != nullptr) {
        // Agent-33 fix: the scale-only transform section bound to widget
        // "Image" (10 constant keys, source display label "Image 10") is now
        // parsed as a real transform track instead of being skipped.
        CHECK_EQ(change->float_tracks.size(), static_cast<std::size_t>(0));
        CHECK_EQ(change->transform_tracks.size(), static_cast<std::size_t>(1));
        CHECK_EQ(change->visibility_tracks.size(), static_cast<std::size_t>(0));
        CHECK(!change->empty());
        if (!change->transform_tracks.empty()) {
            const flow::TransformTrack& tt = change->transform_tracks[0];
            CHECK_EQ(tt.widget_name, std::string("Image"));
            CHECK(!tt.scale_x.empty());
            CHECK_NEAR(tt.scale_x.sample(0.0), 1.39, 1e-4);
        }
    }
}

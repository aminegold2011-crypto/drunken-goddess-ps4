// Wave-5 recovered UMG widget focus navigation (p18 helper slice agent-7).
//
// Consumes the recovered WidgetNavigation evidence in
// analysis/ui/inputs/p44/ui_nav_rules.json (schema dgps4.rev.ui_nav_rules/1):
//   * 14 serialized UWidgetNavigation exports across 3 widget blueprints
//     (22 configured directions, 34 unset = engine default Escape/bubble),
//   * 5 runtime SetNavigationRuleExplicit(...) calls recovered from cooked
//     Blueprint bytecode (2 with static widget-name owners and targets,
//     3 bound to dynamic local-array items that cannot be applied statically).
//
// Semantics implemented here mirror Slate focus navigation bubbling:
// starting at the focused node, walk ancestors until one carries a configured
// rule for the requested direction (runtime SetNavigationRuleExplicit
// overrides take precedence over serialized rules). Explicit resolves the
// target widget's focus recipient (the outer widget node when focusable,
// otherwise its first focusable descendant such as NavButton inside
// WB_UINavButton_*). Wrap performs directional search inside the rule owner's
// subtree and wraps at the boundary to the opposite extreme. Stop consumes the
// key without moving focus. Custom rules record the recovered handler name
// (e.g. CustomNav_ToHand) as blocked: the handler bodies are Blueprint
// bytecode and are NOT reconstructed yet, so the runtime never invents a
// destination. Unconfigured directions bubble to the parent and finally fall
// back to the existing geometric navigation in ScreenRuntime::move_focus().
#pragma once

#include <array>
#include <cstdint>
#include <functional>
#include <map>
#include <string>
#include <vector>

#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_model.h"
#include "ui/runtime/ui_types.h"

namespace dg::ui {

enum class NavDirection { Up, Down, Left, Right };

// EUINavigationRule values (FWidgetNavigationData::Rule / SetNavigationRule).
enum class UINavigationRule : uint8_t {
    Escape = 0,          // bubble to parent / default directional navigation
    Explicit = 1,        // focus WidgetToFocus
    Wrap = 2,            // directional navigation with wrap at the boundary
    Stop = 3,            // consume the navigation without moving focus
    Custom = 4,          // Blueprint custom navigation delegate (handler name)
    CustomBoundary = 5,  // Blueprint custom navigation on boundary
    Invalid = 6,
};

const char* nav_direction_name(NavDirection direction);
const char* ui_navigation_rule_name(UINavigationRule rule);
int nav_direction_index(NavDirection direction);
bool parse_nav_direction(const std::string& text, NavDirection* out);
bool parse_ui_navigation_rule(const std::string& text, UINavigationRule* out);

// One configured direction of a recovered WidgetNavigation export.
struct NavigationRuleData {
    bool configured = false;       // Cooked property present (else unset/Escape)
    UINavigationRule rule = UINavigationRule::Escape;
    std::string target_widget;     // Explicit: widget name; Custom: handler name
};

// Serialized FWidgetNavigationData on one UWidget in a widget blueprint.
struct NavigationOwnerRules {
    std::string package;        // e.g. "WB_Title"
    std::string owner_widget;   // e.g. "Button_NewGame" / "VerticalBox_0"
    std::string owner_class;    // e.g. "WB_UINavButton_UseImage_C"
    std::string outer_path;     // e.g. "WB_Title_C.WidgetTree.Button_NewGame"
    std::string asset_path;     // "/Game/.../WB_Title.uasset"
    bool rules_extracted = false;
    // Indexed by nav_direction_index(): Up=0, Down=1, Left=2, Right=3.
    std::array<NavigationRuleData, 4> directions;
};

// A runtime SetNavigationRuleExplicit(...) call recovered from cooked
// Blueprint bytecode. owner_widget/target_widget are derived from the
// var:<Name> expressions (or explicit JSON fields when present) and stay
// empty for dynamic local:CallFunc_Array_Get_Item_* values.
struct RuntimeNavigationOverride {
    std::string package;
    std::string function;
    int bytecode_offset = 0;
    NavDirection direction = NavDirection::Up;
    int direction_enum_value = -1;
    std::string owner_expr;
    std::string owner_widget;   // empty when owner is a dynamic local array item
    bool is_local_array_item = false;
    std::string target_expr;
    std::string target_widget;  // empty when target is a dynamic local array item
    std::string raw_line;
};

// Effective rule after applying runtime override precedence.
struct EffectiveNavigationRule {
    bool configured = false;
    UINavigationRule rule = UINavigationRule::Escape;
    std::string target_widget;
    bool from_runtime_override = false;
    int bytecode_offset = -1;
};

struct NavigationRuleStats {
    int owners = 0;
    int owners_with_configured_rules = 0;
    int packages = 0;
    int directions_configured = 0;
    int directions_unset = 0;
    int serialized_explicit = 0;
    int serialized_wrap = 0;
    int serialized_stop = 0;
    int serialized_custom = 0;
    int serialized_other = 0;
    int runtime_override_calls = 0;
    int runtime_overrides_static = 0;
    int runtime_overrides_dynamic = 0;
    std::map<std::string, int> rules_by_kind;
};

// Parsed p44 ui_nav_rules.json (schema dgps4.rev.ui_nav_rules/1).
class NavigationRules {
public:
    bool load_file(const std::string& path, std::string* error = nullptr);
    bool parse_document(const JsonValue& document, std::string* error = nullptr);

    bool empty() const { return owners_.empty(); }
    const std::vector<NavigationOwnerRules>& owners() const { return owners_; }
    const std::vector<RuntimeNavigationOverride>& runtime_overrides() const
    {
        return runtime_overrides_;
    }
    const NavigationRuleStats& stats() const { return stats_; }

    // Finds an owner entry by package + widget name. An empty package matches
    // the first owner with that widget name (synthetic runtime screens).
    // When owner_class is non-empty it must also match the serialized class.
    const NavigationOwnerRules* find_owner(const std::string& package,
                                           const std::string& owner_widget,
                                           const std::string& owner_class = {}) const;

    // Returns the rule configured for owner+direction, preferring a static
    // runtime SetNavigationRuleExplicit override over the serialized export.
    EffectiveNavigationRule effective_rule(const std::string& package,
                                           const std::string& owner_widget,
                                           NavDirection direction) const;

private:
    std::vector<NavigationOwnerRules> owners_;
    std::vector<RuntimeNavigationOverride> runtime_overrides_;
    NavigationRuleStats stats_;
};

// Result of resolving recovered rules for one navigation key press.
enum class NavigationOutcome {
    None,
    MovedFirst,
    MovedExplicit,
    MovedWrap,
    MovedModelOverride,
    MovedGeometric,
    Stopped,
    CustomBlocked,
    TargetUnavailable,
};

const char* navigation_outcome_name(NavigationOutcome outcome);

struct NavigationTrace {
    NavigationOutcome outcome = NavigationOutcome::None;
    NavDirection direction = NavDirection::Up;
    int from_node = -1;
    int to_node = -1;
    std::string rule_owner;
    std::string rule_source;  // "serialized" | "runtime_override" | "model" | "geometric"
    UINavigationRule rule = UINavigationRule::Escape;
    std::string target;       // target widget name or custom handler name
    int bytecode_offset = -1;
};

struct NavigationResolution {
    enum class Kind {
        Unhandled,         // no configured rule on the focus bubble chain
        Move,              // focus should move to target_node
        Stop,              // Stop rule: consume key, focus unchanged
        CustomBlocked,     // Custom rule needs an unrecovered Blueprint delegate
        TargetUnavailable  // Explicit/Wrap rule found but target cannot take focus
    };

    Kind kind = Kind::Unhandled;
    int target_node = -1;
    NavigationTrace trace;
};

using FocusableQuery = std::function<bool(int)>;
using NodeRectQuery = std::function<UIRect(int)>;

// Resolves recovered navigation rules for the currently focused node.
// `can_focus` reports whether a node can currently take focus (focusable and
// hit-testable after layout); `node_rect` returns design-space rects.
NavigationResolution resolve_navigation(const ScreenModel& model,
                                       int focused_index,
                                       NavDirection direction,
                                       const NavigationRules& rules,
                                       const FocusableQuery& can_focus,
                                       const NodeRectQuery& node_rect);

}  // namespace dg::ui

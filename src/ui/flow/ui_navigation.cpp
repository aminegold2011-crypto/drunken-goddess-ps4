#include "ui/flow/ui_navigation.h"

#include <algorithm>
#include <cmath>
#include <limits>
#include <set>

namespace dg::ui {

namespace {

bool set_error(std::string* error, const std::string& message)
{
    if (error != nullptr) {
        *error = message;
    }
    return false;
}

std::string strip_rule_prefix(std::string value)
{
    static const std::string kPrefix = "EUINavigationRule::";
    if (value.rfind(kPrefix, 0) == 0) {
        value.erase(0, kPrefix.size());
    }
    return value;
}

std::string derive_var_widget(const std::string& expr)
{
    if (expr.rfind("var:", 0) == 0) {
        return expr.substr(4);
    }
    return {};
}

bool is_local_expr(const std::string& expr)
{
    return expr.rfind("local:", 0) == 0;
}

int expected_direction_enum(NavDirection direction)
{
    // EUINavigation: Left=0, Right=1, Up=2, Down=3.
    switch (direction) {
    case NavDirection::Left: return 0;
    case NavDirection::Right: return 1;
    case NavDirection::Up: return 2;
    case NavDirection::Down: return 3;
    }
    return -1;
}

const char* enum_rule_name(UINavigationRule rule)
{
    switch (rule) {
    case UINavigationRule::Escape: return "Escape";
    case UINavigationRule::Explicit: return "Explicit";
    case UINavigationRule::Wrap: return "Wrap";
    case UINavigationRule::Stop: return "Stop";
    case UINavigationRule::Custom: return "Custom";
    case UINavigationRule::CustomBoundary: return "CustomBoundary";
    case UINavigationRule::Invalid: return "Invalid";
    }
    return "Invalid";
}

bool check_summary_int(const JsonValue& summary, const char* key, int computed,
                       const std::string& context, std::string* error)
{
    const JsonValue* value = summary.find(key);
    if (value == nullptr || !value->is_number()) {
        return true;
    }
    const int expected = static_cast<int>(std::llround(value->number_value));
    if (expected != computed) {
        return set_error(error, context + " summary." + key + "=" +
                                    std::to_string(expected) + " but rules compute " +
                                    std::to_string(computed));
    }
    return true;
}

bool parse_owner_rules(const JsonValue& entry, std::size_t index,
                       std::vector<NavigationOwnerRules>* out, std::string* error)
{
    const std::string context = "ui_nav_rules.rules[" + std::to_string(index) + "]";
    if (!entry.is_object()) {
        return set_error(error, context + " is not an object");
    }
    NavigationOwnerRules owner;
    owner.package = entry.get_string("package", "");
    owner.owner_widget = entry.get_string("owner_widget", "");
    owner.owner_class = entry.get_string("owner_class", "");
    owner.outer_path = entry.get_string("outer_path", "");
    owner.asset_path = entry.get_string("asset_path", "");
    owner.rules_extracted = entry.get_bool("rules_extracted", false);
    if (owner.package.empty() || owner.owner_widget.empty()) {
        return set_error(error, context + " missing package or owner_widget");
    }
    for (const NavigationOwnerRules& existing : *out) {
        if (existing.package == owner.package && existing.owner_widget == owner.owner_widget) {
            return set_error(error, context + " duplicate owner " + owner.package + "/" +
                                        owner.owner_widget);
        }
    }

    const JsonValue* configured = entry.find("directions_configured");
    if (configured == nullptr || !configured->is_object()) {
        return set_error(error, context + " missing directions_configured object");
    }
    std::array<bool, 4> seen_configured{{false, false, false, false}};
    for (const auto& kv : configured->object_items) {
        NavDirection direction = NavDirection::Up;
        if (!parse_nav_direction(kv.first, &direction)) {
            return set_error(error, context + " unknown direction '" + kv.first + "'");
        }
        const std::size_t dir_index = static_cast<std::size_t>(nav_direction_index(direction));
        if (seen_configured[dir_index]) {
            return set_error(error, context + " duplicate direction " + kv.first);
        }
        if (!kv.second.is_object()) {
            return set_error(error, context + " direction " + kv.first + " is not an object");
        }
        const std::string rule_text = kv.second.get_string("rule", "");
        UINavigationRule rule = UINavigationRule::Invalid;
        if (!parse_ui_navigation_rule(rule_text, &rule)) {
            return set_error(error, context + " unknown rule '" + rule_text + "'");
        }
        NavigationRuleData data;
        data.configured = true;
        data.rule = rule;
        const JsonValue* target = kv.second.find("target_widget");
        if (target != nullptr && !target->is_null()) {
            if (!target->is_string()) {
                return set_error(error, context + " target_widget must be a string or null");
            }
            data.target_widget = target->string_value;
        }
        if ((rule == UINavigationRule::Explicit || rule == UINavigationRule::Custom) &&
            data.target_widget.empty()) {
            return set_error(error, context + " " + kv.first + " rule " + rule_text +
                                        " missing target_widget");
        }
        owner.directions[dir_index] = data;
        seen_configured[dir_index] = true;
    }

    const JsonValue* unset = entry.find("directions_unset");
    std::array<bool, 4> seen_unset{{false, false, false, false}};
    if (unset != nullptr && !unset->is_null()) {
        if (!unset->is_array()) {
            return set_error(error, context + " directions_unset must be an array");
        }
        for (const JsonValue& value : unset->array_items) {
            if (!value.is_string()) {
                return set_error(error, context + " directions_unset entry is not a string");
            }
            NavDirection direction = NavDirection::Up;
            if (!parse_nav_direction(value.string_value, &direction)) {
                return set_error(error, context + " unknown unset direction '" +
                                            value.string_value + "'");
            }
            const std::size_t dir_index = static_cast<std::size_t>(nav_direction_index(direction));
            if (seen_unset[dir_index]) {
                return set_error(error, context + " duplicate directions_unset " +
                                            value.string_value);
            }
            if (seen_configured[dir_index]) {
                return set_error(error, context + " direction " + value.string_value +
                                            " is both configured and unset");
            }
            seen_unset[dir_index] = true;
        }
    }
    for (int i = 0; i < 4; ++i) {
        const std::size_t dir_index = static_cast<std::size_t>(i);
        if (seen_configured[dir_index] && seen_unset[dir_index]) {
            return set_error(error, context + " direction listed configured and unset");
        }
        if (unset != nullptr && !unset->is_null() && !seen_configured[dir_index] &&
            !seen_unset[dir_index]) {
            return set_error(error, context + " direction missing from configured/unset: " +
                                        nav_direction_name(static_cast<NavDirection>(i)));
        }
    }
    out->push_back(std::move(owner));
    return true;
}

bool parse_runtime_override(const JsonValue& entry, std::size_t index,
                            std::vector<RuntimeNavigationOverride>* out, std::string* error)
{
    const std::string context = "ui_nav_rules.runtime_overrides[" + std::to_string(index) + "]";
    if (!entry.is_object()) {
        return set_error(error, context + " is not an object");
    }
    RuntimeNavigationOverride override_data;
    override_data.package = entry.get_string("package", "");
    override_data.function = entry.get_string("function", "");
    override_data.bytecode_offset = entry.get_int("bytecode_offset", 0);
    override_data.owner_expr = entry.get_string("owner_expr", "");
    override_data.target_expr = entry.get_string("target_expr", "");
    override_data.is_local_array_item = entry.get_bool("is_local_array_item", false);
    override_data.raw_line = entry.get_string("raw_line", "");
    if (override_data.package.empty()) {
        return set_error(error, context + " missing package");
    }
    const std::string direction_text = entry.get_string("direction", "");
    if (!parse_nav_direction(direction_text, &override_data.direction)) {
        return set_error(error, context + " unknown direction '" + direction_text + "'");
    }
    const int expected_enum = expected_direction_enum(override_data.direction);
    const JsonValue* direction_enum = entry.find("direction_enum_value");
    if (direction_enum != nullptr && direction_enum->is_number()) {
        override_data.direction_enum_value = static_cast<int>(direction_enum->number_value);
        if (override_data.direction_enum_value != expected_enum) {
            return set_error(error, context + " direction_enum_value " +
                                        std::to_string(override_data.direction_enum_value) +
                                        " does not match direction " + direction_text +
                                        " (expected " + std::to_string(expected_enum) + ")");
        }
    } else {
        override_data.direction_enum_value = expected_enum;
    }

    override_data.owner_widget = entry.get_string("owner_widget", "");
    if (override_data.owner_widget.empty() && !override_data.is_local_array_item &&
        !is_local_expr(override_data.owner_expr)) {
        override_data.owner_widget = derive_var_widget(override_data.owner_expr);
    }
    if (override_data.is_local_array_item || is_local_expr(override_data.owner_expr)) {
        override_data.owner_widget.clear();
    }
    override_data.target_widget = entry.get_string("target_widget", "");
    if (override_data.target_widget.empty() && !is_local_expr(override_data.target_expr)) {
        override_data.target_widget = derive_var_widget(override_data.target_expr);
    }
    if (is_local_expr(override_data.target_expr)) {
        override_data.target_widget.clear();
    }
    out->push_back(std::move(override_data));
    return true;
}

struct DirectionalScore {
    float primary = 0.0f;
    float perp = 0.0f;
    float score = 0.0f;
};

bool score_in_direction(const UIRect& current, const UIRect& candidate, NavDirection direction,
                        DirectionalScore* out)
{
    if (current.empty() || candidate.empty()) {
        return false;
    }
    const float cx = current.x + current.w * 0.5f;
    const float cy = current.y + current.h * 0.5f;
    const float tx = candidate.x + candidate.w * 0.5f;
    const float ty = candidate.y + candidate.h * 0.5f;
    float primary = 0.0f;
    float perp = 0.0f;
    switch (direction) {
    case NavDirection::Up:
        if (!(ty < cy - 0.5f)) return false;
        primary = cy - ty;
        perp = std::fabs(tx - cx);
        break;
    case NavDirection::Down:
        if (!(ty > cy + 0.5f)) return false;
        primary = ty - cy;
        perp = std::fabs(tx - cx);
        break;
    case NavDirection::Left:
        if (!(tx < cx - 0.5f)) return false;
        primary = cx - tx;
        perp = std::fabs(ty - cy);
        break;
    case NavDirection::Right:
        if (!(tx > cx + 0.5f)) return false;
        primary = tx - cx;
        perp = std::fabs(ty - cy);
        break;
    }
    out->primary = primary;
    out->perp = perp;
    out->score = primary + perp * 2.0f;
    return true;
}

int find_widget_node(const ScreenModel& model, const std::string& widget_name)
{
    if (widget_name.empty()) {
        return -1;
    }
    int best = -1;
    int best_depth = std::numeric_limits<int>::max();
    for (int i = 0; i < static_cast<int>(model.nodes.size()); ++i) {
        const WidgetNode& node = model.nodes[static_cast<std::size_t>(i)];
        if (node.name != widget_name) {
            continue;
        }
        if (node.depth < best_depth) {
            best = i;
            best_depth = node.depth;
        }
    }
    return best;
}

int find_focus_recipient(const ScreenModel& model, int node_index, const FocusableQuery& can_focus)
{
    if (node_index < 0 || node_index >= static_cast<int>(model.nodes.size())) {
        return -1;
    }
    if (can_focus(node_index)) {
        return node_index;
    }
    std::vector<int> stack;
    const WidgetNode& root = model.nodes[static_cast<std::size_t>(node_index)];
    for (auto it = root.children.rbegin(); it != root.children.rend(); ++it) {
        stack.push_back(*it);
    }
    while (!stack.empty()) {
        const int idx = stack.back();
        stack.pop_back();
        if (idx < 0 || idx >= static_cast<int>(model.nodes.size())) {
            continue;
        }
        if (can_focus(idx)) {
            return idx;
        }
        const WidgetNode& node = model.nodes[static_cast<std::size_t>(idx)];
        for (auto it = node.children.rbegin(); it != node.children.rend(); ++it) {
            stack.push_back(*it);
        }
    }
    return -1;
}

void collect_subtree_focusable(const ScreenModel& model, int owner_index, int exclude_index,
                               const FocusableQuery& can_focus, std::vector<int>* out)
{
    if (owner_index < 0 || owner_index >= static_cast<int>(model.nodes.size())) {
        return;
    }
    std::vector<int> stack;
    stack.push_back(owner_index);
    while (!stack.empty()) {
        const int idx = stack.back();
        stack.pop_back();
        if (idx < 0 || idx >= static_cast<int>(model.nodes.size())) {
            continue;
        }
        if (idx != exclude_index && can_focus(idx)) {
            out->push_back(idx);
        }
        const WidgetNode& node = model.nodes[static_cast<std::size_t>(idx)];
        for (auto it = node.children.rbegin(); it != node.children.rend(); ++it) {
            stack.push_back(*it);
        }
    }
    std::sort(out->begin(), out->end());
}

int resolve_wrap_target(const ScreenModel& model, int owner_index, int focused_index,
                        NavDirection direction, const FocusableQuery& can_focus,
                        const NodeRectQuery& node_rect)
{
    std::vector<int> subtree;
    collect_subtree_focusable(model, owner_index, focused_index, can_focus, &subtree);
    std::vector<int> all;
    if (subtree.empty()) {
        for (int i = 0; i < static_cast<int>(model.nodes.size()); ++i) {
            if (i != focused_index && can_focus(i)) {
                all.push_back(i);
            }
        }
    }
    const std::vector<int>& pool = subtree.empty() ? all : subtree;
    const UIRect current = node_rect(focused_index);

    // Normal directional search inside the wrap rule owner's subtree.
    int best = -1;
    float best_score = std::numeric_limits<float>::max();
    float best_perp = std::numeric_limits<float>::max();
    float best_primary = std::numeric_limits<float>::max();
    for (int idx : pool) {
        DirectionalScore s;
        if (!score_in_direction(current, node_rect(idx), direction, &s)) {
            continue;
        }
        const bool better =
            s.score < best_score - 1e-4f ||
            (std::fabs(s.score - best_score) <= 1e-4f &&
             (s.perp < best_perp - 1e-4f ||
              (std::fabs(s.perp - best_perp) <= 1e-4f && s.primary < best_primary - 1e-4f)));
        if (better) {
            best = idx;
            best_score = s.score;
            best_perp = s.perp;
            best_primary = s.primary;
        }
    }
    if (best >= 0) {
        return best;
    }

    // At the boundary: wrap to the opposite extreme, preferring alignment on
    // the perpendicular axis (Slate/UMG Wrap rule).
    const float cx = current.x + current.w * 0.5f;
    const float cy = current.y + current.h * 0.5f;
    float best_opposite = -std::numeric_limits<float>::max();
    float best_align = std::numeric_limits<float>::max();
    for (int idx : pool) {
        const UIRect r = node_rect(idx);
        if (r.empty()) {
            continue;
        }
        const float tx = r.x + r.w * 0.5f;
        const float ty = r.y + r.h * 0.5f;
        float opposite = 0.0f;
        float align = 0.0f;
        switch (direction) {
        case NavDirection::Up:
            opposite = ty - cy;
            align = std::fabs(tx - cx);
            break;
        case NavDirection::Down:
            opposite = cy - ty;
            align = std::fabs(tx - cx);
            break;
        case NavDirection::Left:
            opposite = tx - cx;
            align = std::fabs(ty - cy);
            break;
        case NavDirection::Right:
            opposite = cx - tx;
            align = std::fabs(ty - cy);
            break;
        }
        const bool better =
            opposite > best_opposite + 1e-4f ||
            (std::fabs(opposite - best_opposite) <= 1e-4f && align < best_align - 1e-4f);
        if (better) {
            best = idx;
            best_opposite = opposite;
            best_align = align;
        }
    }
    return best;
}

}  // namespace

const char* nav_direction_name(NavDirection direction)
{
    switch (direction) {
    case NavDirection::Up: return "Up";
    case NavDirection::Down: return "Down";
    case NavDirection::Left: return "Left";
    case NavDirection::Right: return "Right";
    }
    return "Up";
}

const char* ui_navigation_rule_name(UINavigationRule rule)
{
    return enum_rule_name(rule);
}

int nav_direction_index(NavDirection direction)
{
    switch (direction) {
    case NavDirection::Up: return 0;
    case NavDirection::Down: return 1;
    case NavDirection::Left: return 2;
    case NavDirection::Right: return 3;
    }
    return 0;
}

bool parse_nav_direction(const std::string& text, NavDirection* out)
{
    if (text == "Up") {
        if (out) *out = NavDirection::Up;
        return true;
    }
    if (text == "Down") {
        if (out) *out = NavDirection::Down;
        return true;
    }
    if (text == "Left") {
        if (out) *out = NavDirection::Left;
        return true;
    }
    if (text == "Right") {
        if (out) *out = NavDirection::Right;
        return true;
    }
    return false;
}

bool parse_ui_navigation_rule(const std::string& text, UINavigationRule* out)
{
    const std::string name = strip_rule_prefix(text);
    UINavigationRule rule = UINavigationRule::Invalid;
    if (name == "Escape") {
        rule = UINavigationRule::Escape;
    } else if (name == "Explicit") {
        rule = UINavigationRule::Explicit;
    } else if (name == "Wrap") {
        rule = UINavigationRule::Wrap;
    } else if (name == "Stop") {
        rule = UINavigationRule::Stop;
    } else if (name == "Custom") {
        rule = UINavigationRule::Custom;
    } else if (name == "CustomBoundary") {
        rule = UINavigationRule::CustomBoundary;
    } else {
        return false;
    }
    if (out) *out = rule;
    return true;
}

const char* navigation_outcome_name(NavigationOutcome outcome)
{
    switch (outcome) {
    case NavigationOutcome::None: return "none";
    case NavigationOutcome::MovedFirst: return "moved_first";
    case NavigationOutcome::MovedExplicit: return "moved_explicit";
    case NavigationOutcome::MovedWrap: return "moved_wrap";
    case NavigationOutcome::MovedModelOverride: return "moved_model_override";
    case NavigationOutcome::MovedGeometric: return "moved_geometric";
    case NavigationOutcome::Stopped: return "stopped";
    case NavigationOutcome::CustomBlocked: return "custom_blocked";
    case NavigationOutcome::TargetUnavailable: return "target_unavailable";
    }
    return "none";
}

bool NavigationRules::parse_document(const JsonValue& document, std::string* error)
{
    if (!document.is_object()) {
        return set_error(error, "ui_nav_rules document is not an object");
    }
    const std::string schema = document.get_string("schema", "");
    if (schema != "dgps4.rev.ui_nav_rules/1") {
        return set_error(error, "unsupported ui_nav_rules schema: '" + schema + "'");
    }
    const JsonValue* rules = document.find("rules");
    if (rules == nullptr || !rules->is_array()) {
        return set_error(error, "ui_nav_rules missing rules array");
    }
    std::vector<NavigationOwnerRules> owners;
    owners.reserve(rules->array_items.size());
    for (std::size_t i = 0; i < rules->array_items.size(); ++i) {
        if (!parse_owner_rules(rules->array_items[i], i, &owners, error)) {
            return false;
        }
    }
    std::vector<RuntimeNavigationOverride> overrides;
    const JsonValue* runtime = document.find("runtime_overrides");
    if (runtime != nullptr && !runtime->is_null()) {
        if (!runtime->is_array()) {
            return set_error(error, "ui_nav_rules runtime_overrides must be an array");
        }
        overrides.reserve(runtime->array_items.size());
        for (std::size_t i = 0; i < runtime->array_items.size(); ++i) {
            if (!parse_runtime_override(runtime->array_items[i], i, &overrides, error)) {
                return false;
            }
        }
    }

    NavigationRuleStats stats;
    stats.owners = static_cast<int>(owners.size());
    std::set<std::string> packages;
    for (const NavigationOwnerRules& owner : owners) {
        packages.insert(owner.package);
        bool any_configured = false;
        for (int d = 0; d < 4; ++d) {
            const NavigationRuleData& data = owner.directions[static_cast<std::size_t>(d)];
            if (!data.configured) {
                ++stats.directions_unset;
                continue;
            }
            any_configured = true;
            ++stats.directions_configured;
            ++stats.rules_by_kind[enum_rule_name(data.rule)];
            switch (data.rule) {
            case UINavigationRule::Explicit: ++stats.serialized_explicit; break;
            case UINavigationRule::Wrap: ++stats.serialized_wrap; break;
            case UINavigationRule::Stop: ++stats.serialized_stop; break;
            case UINavigationRule::Custom:
            case UINavigationRule::CustomBoundary: ++stats.serialized_custom; break;
            default: ++stats.serialized_other; break;
            }
        }
        if (any_configured) {
            ++stats.owners_with_configured_rules;
        }
    }
    stats.packages = static_cast<int>(packages.size());
    stats.runtime_override_calls = static_cast<int>(overrides.size());
    for (const RuntimeNavigationOverride& override_data : overrides) {
        const bool is_static = !override_data.is_local_array_item &&
                               !override_data.owner_widget.empty() &&
                               !override_data.target_widget.empty();
        if (is_static) {
            ++stats.runtime_overrides_static;
        } else {
            ++stats.runtime_overrides_dynamic;
        }
    }

    // Cross-check the summary block when the recovered file carries one.
    const JsonValue* summary = document.find("summary");
    if (summary != nullptr && summary->is_object()) {
        const std::string context = "ui_nav_rules";
        if (!check_summary_int(*summary, "navigation_owner_count", stats.owners, context, error) ||
            !check_summary_int(*summary, "navigation_export_count", stats.owners, context, error) ||
            !check_summary_int(*summary, "packages_with_navigation", stats.packages, context,
                               error) ||
            !check_summary_int(*summary, "directions_configured", stats.directions_configured,
                               context, error) ||
            !check_summary_int(*summary, "directions_unset", stats.directions_unset, context,
                               error) ||
            !check_summary_int(*summary, "owners_with_rules", stats.owners_with_configured_rules,
                               context, error) ||
            !check_summary_int(*summary, "owners_without_properties",
                               stats.owners - stats.owners_with_configured_rules, context,
                               error) ||
            !check_summary_int(*summary, "explicit_edges_serialized", stats.serialized_explicit,
                               context, error) ||
            !check_summary_int(*summary, "explicit_edges_runtime", stats.runtime_override_calls,
                               context, error) ||
            !check_summary_int(*summary, "explicit_edges_total",
                               stats.serialized_explicit + stats.runtime_override_calls, context,
                               error) ||
            !check_summary_int(*summary, "runtime_override_calls", stats.runtime_override_calls,
                               context, error)) {
            return false;
        }
        const JsonValue* kinds = summary->find("rules_by_kind");
        if (kinds != nullptr && kinds->is_object()) {
            std::map<std::string, int> expected_kinds;
            for (const auto& kv : kinds->object_items) {
                if (kv.second.is_number()) {
                    expected_kinds[kv.first] = static_cast<int>(std::llround(kv.second.number_value));
                }
            }
            if (expected_kinds != stats.rules_by_kind) {
                return set_error(error,
                                 "ui_nav_rules summary.rules_by_kind does not match rules");
            }
        }
    }

    owners_ = std::move(owners);
    runtime_overrides_ = std::move(overrides);
    stats_ = std::move(stats);
    return true;
}

bool NavigationRules::load_file(const std::string& path, std::string* error)
{
    JsonValue document;
    std::string parse_error;
    if (!load_json_file(path, &document, &parse_error)) {
        return set_error(error, "failed to load ui nav rules '" + path + "': " + parse_error);
    }
    return parse_document(document, error);
}

const NavigationOwnerRules* NavigationRules::find_owner(const std::string& package,
                                                        const std::string& owner_widget,
                                                        const std::string& owner_class) const
{
    for (const NavigationOwnerRules& owner : owners_) {
        if (!package.empty() && owner.package != package) {
            continue;
        }
        if (owner.owner_widget != owner_widget) {
            continue;
        }
        if (!owner_class.empty() && !owner.owner_class.empty() &&
            owner.owner_class != owner_class) {
            continue;
        }
        return &owner;
    }
    return nullptr;
}

EffectiveNavigationRule NavigationRules::effective_rule(const std::string& package,
                                                        const std::string& owner_widget,
                                                        NavDirection direction) const
{
    EffectiveNavigationRule result;
    for (const RuntimeNavigationOverride& override_data : runtime_overrides_) {
        if (override_data.is_local_array_item) {
            continue;
        }
        if (override_data.package != package || override_data.owner_widget.empty() ||
            override_data.owner_widget != owner_widget || override_data.target_widget.empty()) {
            continue;
        }
        if (override_data.direction != direction) {
            continue;
        }
        result.configured = true;
        result.rule = UINavigationRule::Explicit;
        result.target_widget = override_data.target_widget;
        result.from_runtime_override = true;
        result.bytecode_offset = override_data.bytecode_offset;
        return result;
    }
    if (const NavigationOwnerRules* owner = find_owner(package, owner_widget)) {
        const NavigationRuleData& data =
            owner->directions[static_cast<std::size_t>(nav_direction_index(direction))];
        if (data.configured) {
            result.configured = true;
            result.rule = data.rule;
            result.target_widget = data.target_widget;
        }
    }
    return result;
}

NavigationResolution resolve_navigation(const ScreenModel& model, int focused_index,
                                        NavDirection direction, const NavigationRules& rules,
                                        const FocusableQuery& can_focus,
                                        const NodeRectQuery& node_rect)
{
    NavigationResolution resolution;
    resolution.trace.direction = direction;
    resolution.trace.from_node = focused_index;
    if (focused_index < 0 || focused_index >= static_cast<int>(model.nodes.size()) ||
        !can_focus(focused_index)) {
        return resolution;
    }

    const auto make_resolution = [&resolution](NavigationResolution::Kind kind, int target_node) {
        resolution.kind = kind;
        resolution.target_node = target_node;
        return resolution;
    };

    int ancestor = focused_index;
    for (int guard = 0; guard < 4096 && ancestor >= 0 &&
                       ancestor < static_cast<int>(model.nodes.size());
         ++guard) {
        const WidgetNode& node = model.nodes[static_cast<std::size_t>(ancestor)];
        const NavigationOwnerRules* owner =
            rules.find_owner(model.source_asset, node.name, node.class_name);
        if (owner != nullptr) {
            const EffectiveNavigationRule effective =
                rules.effective_rule(owner->package, owner->owner_widget, direction);
            if (effective.configured) {
                resolution.trace.rule_owner = owner->owner_widget;
                resolution.trace.rule = effective.rule;
                resolution.trace.target = effective.target_widget;
                resolution.trace.rule_source =
                    effective.from_runtime_override ? "runtime_override" : "serialized";
                resolution.trace.bytecode_offset = effective.bytecode_offset;
                switch (effective.rule) {
                case UINavigationRule::Explicit: {
                    const int target_owner = find_widget_node(model, effective.target_widget);
                    if (target_owner < 0) {
                        return make_resolution(NavigationResolution::Kind::TargetUnavailable, -1);
                    }
                    const int recipient = find_focus_recipient(model, target_owner, can_focus);
                    if (recipient < 0) {
                        return make_resolution(NavigationResolution::Kind::TargetUnavailable, -1);
                    }
                    if (recipient == focused_index) {
                        return make_resolution(NavigationResolution::Kind::Stop, -1);
                    }
                    return make_resolution(NavigationResolution::Kind::Move, recipient);
                }
                case UINavigationRule::Wrap: {
                    const int target = resolve_wrap_target(model, ancestor, focused_index, direction,
                                                           can_focus, node_rect);
                    if (target < 0) {
                        return make_resolution(NavigationResolution::Kind::TargetUnavailable, -1);
                    }
                    return make_resolution(NavigationResolution::Kind::Move, target);
                }
                case UINavigationRule::Stop:
                    return make_resolution(NavigationResolution::Kind::Stop, -1);
                case UINavigationRule::Custom:
                case UINavigationRule::CustomBoundary:
                    return make_resolution(NavigationResolution::Kind::CustomBlocked, -1);
                case UINavigationRule::Escape:
                case UINavigationRule::Invalid:
                default:
                    // Configured Escape/Invalid bubbles to the parent; clear
                    // the trace so a lower owner does not claim the decision.
                    resolution.trace.rule_owner.clear();
                    resolution.trace.rule = UINavigationRule::Escape;
                    resolution.trace.target.clear();
                    resolution.trace.rule_source.clear();
                    resolution.trace.bytecode_offset = -1;
                    break;
                }
            }
        }
        if (node.parent == ancestor) {
            break;
        }
        ancestor = node.parent;
    }
    return resolution;
}

}  // namespace dg::ui

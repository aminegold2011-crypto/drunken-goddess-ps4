#include "ui/runtime/ui_screen_runtime.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace dg::ui {

namespace {

constexpr float kPointsToPixels = 4.0f / 3.0f;

StateValue lookup_state(const std::unordered_map<std::string, StateValue>& state,
                        const std::string& name)
{
    const auto it = state.find(name);
    return it == state.end() ? StateValue::make_null() : it->second;
}

bool is_pointer_button(PointerButton b, PointerButton expected)
{
    return b == expected;
}

// Layout-only panels can carry Visibility::Visible so their children receive
// hits, but they have no visual of their own and should not mask interactive
// or visual widgets painted below them (for example WB_Common_Frame in
// WB_Title covers the whole screen with an empty Overlay root).
bool is_layout_only_kind(WidgetKind kind)
{
    switch (kind) {
    case WidgetKind::CanvasPanel:
    case WidgetKind::Overlay:
    case WidgetKind::HorizontalBox:
    case WidgetKind::VerticalBox:
    case WidgetKind::SizeBox:
    case WidgetKind::ScaleBox:
    case WidgetKind::GridPanel:
    case WidgetKind::UniformGridPanel:
    case WidgetKind::WidgetSwitcher:
    case WidgetKind::ScrollBox:
    case WidgetKind::Spacer:
        return true;
    default:
        return false;
    }
}

bool is_solid_hit(const WidgetNode& node)
{
    return !is_layout_only_kind(node.kind) || node.focusable || !node.on_click.empty();
}

}  // namespace

ScreenRuntime::ScreenRuntime()
{
    recompute_view();
}

ScreenRuntime::~ScreenRuntime() = default;

void ScreenRuntime::reset_transient_state()
{
    state_.clear();
    for (const auto& kv : model_.initial_state) {
        state_[kv.first] = kv.second;
    }
    switcher_overrides_.clear();
    original_text_.clear();
    original_visibility_.clear();
    original_enabled_.clear();
    enabled_effective_.clear();
    original_percent_.clear();
    opacity_scale_.clear();
    render_opacity_.clear();
    original_blur_strength_.clear();
    original_transform_.clear();
    appended_ranges_.clear();
    focused_ = -1;
    hovered_ = -1;
    pressed_ = -1;
    pressed_button_ = PointerButton::Primary;
    clicks_.clear();
    actions_.clear();
    update_depth_ = 0;
    navigation_rules_ = NavigationRules{};
    has_navigation_rules_ = false;
    last_navigation_ = NavigationTrace{};
}

void ScreenRuntime::recompute_view()
{
    view_ = compute_view_transform(model_.design_width > 0.0f ? model_.design_width : 1920.0f,
                                   model_.design_height > 0.0f ? model_.design_height : 1080.0f,
                                   viewport_w_, viewport_h_, scale_mode_);
}

#if !defined(DG_TARGET_PS4) || !DG_TARGET_PS4
bool ScreenRuntime::load_synthetic(const std::string& json_text, std::string* error)
{
    ScreenModel next;
    if (!load_synthetic_screen(json_text, &next, error)) {
        return false;
    }
    model_ = std::move(next);
    reset_transient_state();
    recompute();
    return true;
}
#endif  // !DG_TARGET_PS4

bool ScreenRuntime::load_extracted(WidgetCatalog& catalog, const std::string& asset_name,
                                   const InstantiateOptions& options, std::string* error)
{
    ScreenModel next;
    if (!instantiate_extracted_widget(catalog, asset_name, options, &next, error)) {
        return false;
    }
    model_ = std::move(next);
    reset_transient_state();
    recompute();
    return true;
}

void ScreenRuntime::set_viewport(float width, float height)
{
    if (width <= 0.0f || height <= 0.0f) {
        return;
    }
    viewport_w_ = width;
    viewport_h_ = height;
    recompute_view();
}

void ScreenRuntime::set_scale_mode(ScaleMode mode)
{
    scale_mode_ = mode;
    recompute_view();
}

void ScreenRuntime::release_textures(RenderSink& sink)
{
    text_renderer_.release_textures(sink);
}

void ScreenRuntime::set_state(const std::string& name, StateValue value)
{
    state_[name] = std::move(value);
    request_recompute();
}

StateValue ScreenRuntime::state(const std::string& name) const
{
    return lookup_state(state_, name);
}

void ScreenRuntime::clear_state()
{
    state_.clear();
    request_recompute();
}

bool ScreenRuntime::is_drawn(int idx) const
{
    return idx >= 0 && static_cast<std::size_t>(idx) < layout_.flags.size() &&
           (layout_.flags[static_cast<std::size_t>(idx)] & kNodeDrawn) != 0;
}

bool ScreenRuntime::is_hit_testable(int idx) const
{
    return idx >= 0 && static_cast<std::size_t>(idx) < layout_.flags.size() &&
           (layout_.flags[static_cast<std::size_t>(idx)] & kNodeHit) != 0;
}

bool ScreenRuntime::is_arranged(int idx) const
{
    return idx >= 0 && static_cast<std::size_t>(idx) < layout_.flags.size() &&
           (layout_.flags[static_cast<std::size_t>(idx)] & kNodeArranged) != 0;
}

int ScreenRuntime::find_node(const std::string& path) const
{
    return model_.find_node(path);
}

const std::string& ScreenRuntime::node_text(int idx) const
{
    static const std::string kEmpty;
    if (idx < 0 || static_cast<std::size_t>(idx) >= model_.nodes.size()) {
        return kEmpty;
    }
    return model_.nodes[static_cast<std::size_t>(idx)].resolved_text;
}

UIRect ScreenRuntime::node_rect(int idx) const
{
    if (!is_arranged(idx) || static_cast<std::size_t>(idx) >= layout_.rects.size()) {
        return UIRect{};
    }
    return layout_.rects[static_cast<std::size_t>(idx)];
}

UIRect ScreenRuntime::node_screen_rect(int idx) const
{
    const UIRect r = node_rect(idx);
    if (r.empty()) {
        return UIRect{};
    }
    return view_.to_screen(r);
}

bool ScreenRuntime::set_text(const std::string& path, const std::string& text)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    const auto it = original_text_.find(idx);
    if (it == original_text_.end()) {
        original_text_[idx] = model_.nodes[static_cast<std::size_t>(idx)].resolved_text;
    }
    model_.nodes[static_cast<std::size_t>(idx)].resolved_text = text;
    request_recompute();
    return true;
}

bool ScreenRuntime::clear_text(const std::string& path)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    const auto it = original_text_.find(idx);
    if (it == original_text_.end()) {
        return false;
    }
    model_.nodes[static_cast<std::size_t>(idx)].resolved_text = it->second;
    original_text_.erase(it);
    request_recompute();
    return true;
}

Visibility ScreenRuntime::node_visibility(int idx) const
{
    if (idx < 0 || static_cast<std::size_t>(idx) >= model_.nodes.size()) {
        return Visibility::Visible;
    }
    return model_.nodes[static_cast<std::size_t>(idx)].visibility;
}

float ScreenRuntime::node_percent(int idx) const
{
    if (idx < 0 || static_cast<std::size_t>(idx) >= model_.nodes.size()) {
        return 1.0f;
    }
    return model_.nodes[static_cast<std::size_t>(idx)].percent;
}

bool ScreenRuntime::set_visibility(const std::string& path, Visibility visibility)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    if (original_visibility_.find(idx) == original_visibility_.end()) {
        original_visibility_[idx] = model_.nodes[static_cast<std::size_t>(idx)].visibility;
    }
    model_.nodes[static_cast<std::size_t>(idx)].visibility = visibility;
    request_recompute();
    return true;
}

bool ScreenRuntime::clear_visibility(const std::string& path)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    const auto it = original_visibility_.find(idx);
    if (it == original_visibility_.end()) {
        return false;
    }
    model_.nodes[static_cast<std::size_t>(idx)].visibility = it->second;
    original_visibility_.erase(it);
    request_recompute();
    return true;
}

bool ScreenRuntime::set_enabled(const std::string& path, bool enabled)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    if (original_enabled_.find(idx) == original_enabled_.end()) {
        original_enabled_[idx] = model_.nodes[static_cast<std::size_t>(idx)].enabled;
    }
    model_.nodes[static_cast<std::size_t>(idx)].enabled = enabled;
    request_recompute();
    return true;
}

bool ScreenRuntime::clear_enabled(const std::string& path)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    const auto it = original_enabled_.find(idx);
    if (it == original_enabled_.end()) {
        return false;
    }
    model_.nodes[static_cast<std::size_t>(idx)].enabled = it->second;
    original_enabled_.erase(it);
    request_recompute();
    return true;
}

bool ScreenRuntime::node_enabled(int idx) const
{
    if (idx < 0 || static_cast<std::size_t>(idx) >= model_.nodes.size()) {
        return false;
    }
    if (static_cast<std::size_t>(idx) >= enabled_effective_.size()) {
        return model_.nodes[static_cast<std::size_t>(idx)].enabled;
    }
    return enabled_effective_[static_cast<std::size_t>(idx)] != 0;
}

bool ScreenRuntime::set_percent(const std::string& path, float percent)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    if (original_percent_.find(idx) == original_percent_.end()) {
        original_percent_[idx] = model_.nodes[static_cast<std::size_t>(idx)].percent;
    }
    model_.nodes[static_cast<std::size_t>(idx)].percent = std::clamp(percent, 0.0f, 1.0f);
    request_recompute();
    return true;
}

bool ScreenRuntime::clear_percent(const std::string& path)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    const auto it = original_percent_.find(idx);
    if (it == original_percent_.end()) {
        return false;
    }
    model_.nodes[static_cast<std::size_t>(idx)].percent = it->second;
    original_percent_.erase(it);
    request_recompute();
    return true;
}

int ScreenRuntime::append_template_child(const std::string& parent_path, WidgetCatalog& catalog,
                                         const std::string& asset_name,
                                         const std::string& child_name,
                                         const InstantiateOptions& options, std::string* error)
{
    const int parent_idx = find_node(parent_path);
    if (parent_idx < 0) {
        if (error != nullptr) {
            *error = "parent node not found: " + parent_path;
        }
        return -1;
    }
    ScreenModel temp;
    if (!instantiate_extracted_widget(catalog, asset_name, options, &temp, error)) {
        return -1;
    }
    if (temp.nodes.empty()) {
        if (error != nullptr) {
            *error = "template has no widgets: " + asset_name;
        }
        return -1;
    }
    const std::string base_name = child_name.empty() ? asset_name : child_name;
    std::string root_path = parent_path + "/" + base_name;
    int suffix = 1;
    while (model_.path_index.find(root_path) != model_.path_index.end()) {
        root_path = parent_path + "/" + base_name + "_" + std::to_string(suffix++);
    }
    const int base_index = static_cast<int>(model_.nodes.size());
    const int count = static_cast<int>(temp.nodes.size());
    const int parent_depth = model_.nodes[static_cast<std::size_t>(parent_idx)].depth;
    const int temp_root_depth = temp.nodes[0].depth;
    const std::string temp_root_prefix = temp.nodes[0].path + "/";

    const std::string root_leaf = root_path.substr(parent_path.size() + 1);
    std::vector<WidgetNode> appended;
    appended.reserve(temp.nodes.size());
    for (std::size_t i = 0; i < temp.nodes.size(); ++i) {
        WidgetNode n = temp.nodes[i];
        if (i == 0) {
            // Keep node.name consistent with the mounted path leaf (the
            // template root is exposed under the requested child name).
            n.name = root_leaf;
        }
        const int old_parent = n.parent;
        std::string rel;
        if (i != 0) {
            if (n.path.compare(0, temp_root_prefix.size(), temp_root_prefix) == 0) {
                rel = n.path.substr(temp_root_prefix.size());
            } else {
                const std::size_t slash = n.path.find_last_of('/');
                rel = slash == std::string::npos ? n.path : n.path.substr(slash + 1);
            }
        }
        n.path = rel.empty() ? root_path : root_path + "/" + rel;
        n.depth = parent_depth + 1 + (i == 0 ? 0 : n.depth - temp_root_depth);
        if (n.depth <= parent_depth) {
            n.depth = parent_depth + 1;
        }
        n.parent = (i == 0)
                       ? parent_idx
                       : (old_parent >= 0 && old_parent < count ? base_index + old_parent
                                                                : parent_idx);
        for (int& c : n.children) {
            if (c >= 0 && c < count) {
                c = base_index + c;
            }
        }
        appended.push_back(std::move(n));
    }
    for (WidgetNode& n : appended) {
        const int idx = static_cast<int>(model_.nodes.size());
        model_.path_index[n.path] = idx;
        model_.nodes.push_back(std::move(n));
    }
    model_.nodes[static_cast<std::size_t>(parent_idx)].children.push_back(base_index);
    appended_ranges_[parent_idx].emplace_back(base_index, count);
    request_recompute();
    return base_index;
}

int ScreenRuntime::clear_appended_children(const std::string& parent_path)
{
    const int parent_idx = find_node(parent_path);
    if (parent_idx < 0) {
        return -1;
    }
    const auto it = appended_ranges_.find(parent_idx);
    if (it == appended_ranges_.end() || it->second.empty()) {
        return 0;
    }
    int removed = 0;
    auto& ranges = it->second;
    while (!ranges.empty()) {
        const int start = ranges.back().first;
        const int count = ranges.back().second;
        if (start < 0 || count <= 0 || start + count != node_count()) {
            break;
        }
        for (int idx = start; idx < start + count; ++idx) {
            model_.path_index.erase(model_.nodes[static_cast<std::size_t>(idx)].path);
        }
        model_.nodes.resize(static_cast<std::size_t>(start));
        removed += count;
        ranges.pop_back();
        const auto trim = [start](auto& map) {
            for (auto mit = map.begin(); mit != map.end();) {
                if (mit->first >= start) {
                    mit = map.erase(mit);
                } else {
                    ++mit;
                }
            }
        };
        trim(original_text_);
        trim(switcher_overrides_);
        trim(original_visibility_);
        trim(original_enabled_);
        trim(original_percent_);
        trim(opacity_scale_);
        trim(render_opacity_);
        trim(original_blur_strength_);
        trim(original_transform_);
    }
    if (ranges.empty()) {
        appended_ranges_.erase(it);
    }
    if (removed > 0) {
        const int remaining = node_count();
        auto& children = model_.nodes[static_cast<std::size_t>(parent_idx)].children;
        children.erase(std::remove_if(children.begin(), children.end(),
                                      [remaining](int c) { return c >= remaining; }),
                       children.end());
        request_recompute();
    }
    return removed;
}

bool ScreenRuntime::set_switcher_index(const std::string& path, int index)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    const WidgetNode& node = model_.nodes[static_cast<std::size_t>(idx)];
    if (node.kind != WidgetKind::WidgetSwitcher) {
        return false;
    }
    if (index < 0 || index >= static_cast<int>(node.children.size())) {
        return false;
    }
    switcher_overrides_[idx] = index;
    request_recompute();
    return true;
}

bool ScreenRuntime::set_opacity_scale(const std::string& path, float scale)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    opacity_scale_[idx] = std::max(0.0f, scale);
    request_recompute();
    return true;
}

bool ScreenRuntime::clear_opacity_scale(const std::string& path)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    opacity_scale_.erase(idx);
    request_recompute();
    return true;
}

bool ScreenRuntime::set_render_opacity(const std::string& path, float opacity)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    render_opacity_[idx] = std::clamp(opacity, 0.0f, 1.0f);
    request_recompute();
    return true;
}

bool ScreenRuntime::clear_render_opacity(const std::string& path)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    render_opacity_.erase(idx);
    request_recompute();
    return true;
}

bool ScreenRuntime::set_blur_strength(const std::string& path, float strength)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    auto& node = model_.nodes[static_cast<std::size_t>(idx)];
    if (original_blur_strength_.find(idx) == original_blur_strength_.end()) {
        original_blur_strength_[idx] = node.blur_strength;
    }
    node.blur_strength = std::max(0.0f, strength);
    request_recompute();
    return true;
}

bool ScreenRuntime::clear_blur_strength(const std::string& path)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    const auto it = original_blur_strength_.find(idx);
    if (it == original_blur_strength_.end()) {
        return false;
    }
    model_.nodes[static_cast<std::size_t>(idx)].blur_strength = it->second;
    original_blur_strength_.erase(it);
    request_recompute();
    return true;
}

bool ScreenRuntime::set_render_transform(const std::string& path,
                                         const RenderTransformData& transform)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    if (original_transform_.find(idx) == original_transform_.end()) {
        original_transform_[idx] = model_.nodes[static_cast<std::size_t>(idx)].render_transform;
    }
    model_.nodes[static_cast<std::size_t>(idx)].render_transform = transform;
    request_recompute();
    return true;
}

bool ScreenRuntime::clear_render_transform(const std::string& path)
{
    const int idx = find_node(path);
    if (idx < 0) {
        return false;
    }
    const auto it = original_transform_.find(idx);
    if (it == original_transform_.end()) {
        return false;
    }
    model_.nodes[static_cast<std::size_t>(idx)].render_transform = it->second;
    original_transform_.erase(it);
    request_recompute();
    return true;
}

void ScreenRuntime::refresh()
{
    if (update_depth_ == 0) {
        recompute();
    }
}

int ScreenRuntime::active_switcher_child(const WidgetNode& node) const
{
    if (node.children.empty()) {
        return -1;
    }
    int index = node.switcher_index;
    const int idx = static_cast<int>(&node - model_.nodes.data());
    const auto it = switcher_overrides_.find(idx);
    if (it != switcher_overrides_.end()) {
        index = it->second;
    }
    index = std::clamp(index, 0, static_cast<int>(node.children.size()) - 1);
    return node.children[static_cast<std::size_t>(index)];
}

Vec2f ScreenRuntime::measure_node_text(const WidgetNode& node, const std::string& text,
                                       float max_width)
{
    if (text.empty()) {
        return Vec2f{0.0f, 0.0f};
    }
    if (text_measure_) {
        return text_measure_(node, text, max_width);
    }
    TextStyle style;
    style.pixel_size =
        std::max(1.0f, node.text.font_size * kPointsToPixels);
    style.line_height_scale =
        node.text.line_height_percentage > 0.0f ? node.text.line_height_percentage : 1.0f;
    style.rgba = 0xFFFFFFFFu;
    switch (node.text.justify) {
    case TextJustify::Center: style.h_align = TextStyle::HAlign::Center; break;
    case TextJustify::Right: style.h_align = TextStyle::HAlign::Right; break;
    case TextJustify::Left:
    default: style.h_align = TextStyle::HAlign::Left; break;
    }
    style.v_align = TextStyle::VAlign::Top;
    style.snap_to_pixels = true;

    TextLayoutOptions options;
    options.max_width = max_width > 0.0f ? max_width : 0.0f;
    const TextMetrics m = text_renderer_.measure(fonts_, text, style, options);
    return Vec2f{m.width, m.height};
}

void ScreenRuntime::collect_paint_order(int idx)
{
    if (idx < 0 || static_cast<std::size_t>(idx) >= model_.nodes.size()) {
        return;
    }
    if (!is_drawn(idx)) {
        return;
    }
    paint_order_.push_back(idx);
    const WidgetNode& node = model_.nodes[static_cast<std::size_t>(idx)];
    if (node.kind == WidgetKind::CanvasPanel) {
        std::vector<int> ordered;
        ordered.reserve(node.children.size());
        for (int c : node.children) {
            if (is_drawn(c)) {
                ordered.push_back(c);
            }
        }
        std::stable_sort(ordered.begin(), ordered.end(), [this](int a, int b) {
            return model_.nodes[static_cast<std::size_t>(a)].slot.z_order <
                   model_.nodes[static_cast<std::size_t>(b)].slot.z_order;
        });
        for (int c : ordered) {
            collect_paint_order(c);
        }
    } else {
        for (int c : node.children) {
            collect_paint_order(c);
        }
    }
}

void ScreenRuntime::recompute()
{
    const std::size_t n = model_.nodes.size();
    std::vector<uint8_t> flags(n, 0);
    std::vector<float> opacity(n, 1.0f);
    std::vector<uint8_t> enabled_ok(n, 0);
    if (n > 0) {
        std::vector<uint8_t> arranged(n, 0);
        std::vector<uint8_t> draw_ok(n, 0);
        std::vector<uint8_t> hit_subtree_ok(n, 0);

        for (std::size_t i = 0; i < n; ++i) {
            const WidgetNode& node = model_.nodes[i];
            const int p = node.parent;
            const bool parent_arranged =
                p < 0 ? true : (p < static_cast<int>(n) && arranged[static_cast<std::size_t>(p)] != 0);
            const bool parent_enabled =
                p < 0 ? true
                      : (p < static_cast<int>(n) && enabled_ok[static_cast<std::size_t>(p)] != 0);
            enabled_ok[i] = (parent_enabled && node.enabled) ? 1 : 0;
            bool active_ok = true;
            if (p >= 0 && p < static_cast<int>(n) &&
                model_.nodes[static_cast<std::size_t>(p)].kind == WidgetKind::WidgetSwitcher) {
                active_ok = active_switcher_child(model_.nodes[static_cast<std::size_t>(p)]) ==
                            static_cast<int>(i);
            }
            bool binding_ok = true;
            if (node.visible_when.present) {
                StateValue actual = lookup_state(state_, node.visible_when.variable);
                if (node.visible_when.op == VisibilityBinding::Op::Equals &&
                    !actual.is_null() && node.visible_when.expected.type != actual.type) {
                    // Cross-type comparisons never match (e.g. string "3" vs number 3).
                    binding_ok = false;
                } else {
                    binding_ok = node.visible_when.evaluate(actual);
                }
            }
            const bool collapsed =
                node.visibility == Visibility::Collapsed || !binding_ok;
            const bool arr = parent_arranged && active_ok && !collapsed;
            arranged[i] = arr ? 1 : 0;

            const float parent_opacity =
                p >= 0 && p < static_cast<int>(n) ? opacity[static_cast<std::size_t>(p)] : 1.0f;
            float scale = 1.0f;
            const auto scale_it = opacity_scale_.find(static_cast<int>(i));
            if (scale_it != opacity_scale_.end()) {
                scale = scale_it->second;
            }
            float base_opacity = node.render_opacity;
            const auto override_it = render_opacity_.find(static_cast<int>(i));
            if (override_it != render_opacity_.end()) {
                base_opacity = override_it->second;
            }
            opacity[i] = std::clamp(
                parent_opacity * clamp01(clamp01(base_opacity) * scale), 0.0f, 1.0f);

            const bool parent_draw_ok =
                p < 0 ? true : (p < static_cast<int>(n) && draw_ok[static_cast<std::size_t>(p)] != 0);
            const bool draw = arr && parent_draw_ok && node.visibility != Visibility::Hidden;
            draw_ok[i] = draw ? 1 : 0;

            const bool parent_hit_ok = p < 0
                                           ? true
                                           : (p < static_cast<int>(n) &&
                                              hit_subtree_ok[static_cast<std::size_t>(p)] != 0);
            const bool hit_ancestor = arr && parent_hit_ok && enabled_ok[i] != 0;
            const bool hit = hit_ancestor && node.visibility == Visibility::Visible;
            hit_subtree_ok[i] =
                (hit_ancestor && (node.visibility == Visibility::Visible ||
                                  node.visibility == Visibility::SelfHitTestInvisible))
                    ? 1
                    : 0;

            uint8_t f = 0;
            if (arr) f |= kNodeArranged;
            if (draw) f |= kNodeDrawn;
            if (hit) f |= kNodeHit;
            flags[i] = f;
        }
    }
    enabled_effective_ = std::move(enabled_ok);

    const TextMeasureFn measure = [this](const WidgetNode& node, const std::string& text,
                                         float max_width) {
        return measure_node_text(node, text, max_width);
    };
    layout_ = compute_layout(model_, flags, opacity, measure);

    paint_order_.clear();
    if (n > 0 && is_drawn(0)) {
        collect_paint_order(0);
    }

    // Drop transient focus/hover/press state that is no longer valid.
    if (focused_ >= 0 && (!can_focus(focused_) || !is_hit_testable(focused_))) {
        focused_ = -1;
    }
    if (hovered_ >= 0 && (!is_hit_testable(hovered_) || !node_enabled(hovered_))) {
        hovered_ = -1;
    }
    if (pressed_ >= 0 && (!is_hit_testable(pressed_) || !node_enabled(pressed_))) {
        pressed_ = -1;
    }
}

bool ScreenRuntime::can_focus(int idx) const
{
    if (idx < 0 || static_cast<std::size_t>(idx) >= model_.nodes.size()) {
        return false;
    }
    return model_.nodes[static_cast<std::size_t>(idx)].focusable && node_enabled(idx) &&
           is_hit_testable(idx);
}

bool ScreenRuntime::focus_node(int idx)
{
    if (!can_focus(idx)) {
        return false;
    }
    focused_ = idx;
    return true;
}

bool ScreenRuntime::focus_path(const std::string& path)
{
    return focus_node(find_node(path));
}

bool ScreenRuntime::focus_first()
{
    for (int i = 0; i < node_count(); ++i) {
        if (can_focus(i)) {
            focused_ = i;
            return true;
        }
    }
    focused_ = -1;
    return false;
}

bool ScreenRuntime::clear_focus()
{
    const bool had = focused_ >= 0;
    focused_ = -1;
    return had;
}

bool ScreenRuntime::load_navigation_rules(const std::string& path, std::string* error)
{
    NavigationRules rules;
    if (!rules.load_file(path, error)) {
        return false;
    }
    set_navigation_rules(std::move(rules));
    return true;
}

void ScreenRuntime::set_navigation_rules(NavigationRules rules)
{
    navigation_rules_ = std::move(rules);
    has_navigation_rules_ = !navigation_rules_.empty();
}

void ScreenRuntime::clear_navigation_rules()
{
    navigation_rules_ = NavigationRules{};
    has_navigation_rules_ = false;
}

bool ScreenRuntime::move_focus(NavDirection dir)
{
    last_navigation_ = NavigationTrace{};
    last_navigation_.direction = dir;
    last_navigation_.from_node = focused_;
    if (!ready()) {
        return false;
    }
    if (focused_ < 0 || !can_focus(focused_)) {
        const bool ok = focus_first();
        if (ok) {
            last_navigation_.outcome = NavigationOutcome::MovedFirst;
            last_navigation_.to_node = focused_;
        }
        return ok;
    }
    if (has_navigation_rules_) {
        const auto can_focus_query = [this](int idx) { return this->can_focus(idx); };
        const auto rect_query = [this](int idx) { return this->node_rect(idx); };
        NavigationResolution resolution = resolve_navigation(
            model_, focused_, dir, navigation_rules_, can_focus_query, rect_query);
        last_navigation_ = resolution.trace;
        switch (resolution.kind) {
        case NavigationResolution::Kind::Move:
            if (resolution.target_node >= 0 && resolution.target_node != focused_) {
                focused_ = resolution.target_node;
                last_navigation_.to_node = focused_;
                last_navigation_.outcome =
                    last_navigation_.rule == UINavigationRule::Wrap
                        ? NavigationOutcome::MovedWrap
                        : NavigationOutcome::MovedExplicit;
                return true;
            }
            last_navigation_.outcome = NavigationOutcome::Stopped;
            return false;
        case NavigationResolution::Kind::Stop:
            last_navigation_.outcome = NavigationOutcome::Stopped;
            return false;
        case NavigationResolution::Kind::CustomBlocked:
            last_navigation_.outcome = NavigationOutcome::CustomBlocked;
            return false;
        case NavigationResolution::Kind::TargetUnavailable:
            last_navigation_.outcome = NavigationOutcome::TargetUnavailable;
            return false;
        case NavigationResolution::Kind::Unhandled:
            break;
        }
    }
    const WidgetNode& current = model_.nodes[static_cast<std::size_t>(focused_)];
    const std::string* override_path = nullptr;
    switch (dir) {
    case NavDirection::Up: override_path = &current.nav.up; break;
    case NavDirection::Down: override_path = &current.nav.down; break;
    case NavDirection::Left: override_path = &current.nav.left; break;
    case NavDirection::Right: override_path = &current.nav.right; break;
    }
    if (override_path && !override_path->empty()) {
        const int target = model_.find_node(*override_path);
        if (target >= 0 && can_focus(target)) {
            if (target == focused_) {
                last_navigation_.outcome = NavigationOutcome::Stopped;
                return false;
            }
            focused_ = target;
            last_navigation_.outcome = NavigationOutcome::MovedModelOverride;
            last_navigation_.rule_source = "model";
            last_navigation_.target = *override_path;
            last_navigation_.to_node = focused_;
            return true;
        }
    }

    const UIRect cur_rect = node_rect(focused_);
    const float cx = cur_rect.x + cur_rect.w * 0.5f;
    const float cy = cur_rect.y + cur_rect.h * 0.5f;
    int best = -1;
    float best_score = std::numeric_limits<float>::max();
    float best_perp = std::numeric_limits<float>::max();
    float best_primary = std::numeric_limits<float>::max();
    for (int i = 0; i < node_count(); ++i) {
        if (i == focused_ || !can_focus(i)) {
            continue;
        }
        const UIRect r = node_rect(i);
        if (r.empty()) {
            continue;
        }
        const float tx = r.x + r.w * 0.5f;
        const float ty = r.y + r.h * 0.5f;
        float primary = 0.0f;
        float perp = 0.0f;
        switch (dir) {
        case NavDirection::Up:
            if (!(ty < cy - 0.5f)) continue;
            primary = cy - ty;
            perp = std::fabs(tx - cx);
            break;
        case NavDirection::Down:
            if (!(ty > cy + 0.5f)) continue;
            primary = ty - cy;
            perp = std::fabs(tx - cx);
            break;
        case NavDirection::Left:
            if (!(tx < cx - 0.5f)) continue;
            primary = cx - tx;
            perp = std::fabs(ty - cy);
            break;
        case NavDirection::Right:
            if (!(tx > cx + 0.5f)) continue;
            primary = tx - cx;
            perp = std::fabs(ty - cy);
            break;
        }
        const float score = primary + perp * 2.0f;
        const bool better =
            score < best_score - 1e-4f ||
            (std::fabs(score - best_score) <= 1e-4f &&
             (perp < best_perp - 1e-4f ||
              (std::fabs(perp - best_perp) <= 1e-4f && primary < best_primary - 1e-4f)));
        if (better) {
            best = i;
            best_score = score;
            best_perp = perp;
            best_primary = primary;
        }
    }
    if (best < 0) {
        last_navigation_.outcome = NavigationOutcome::None;
        return false;
    }
    focused_ = best;
    last_navigation_.outcome = NavigationOutcome::MovedGeometric;
    last_navigation_.rule_source = "geometric";
    last_navigation_.to_node = focused_;
    return true;
}

void ScreenRuntime::trigger_click(int idx, PointerButton button)
{
    if (idx < 0 || static_cast<std::size_t>(idx) >= model_.nodes.size() || !node_enabled(idx)) {
        return;
    }
    const WidgetNode& node = model_.nodes[static_cast<std::size_t>(idx)];
    ClickEvent ev;
    ev.node = idx;
    ev.path = node.path;
    ev.action = node.on_click;
    ev.button = button;
    clicks_.push_back(ev);
    actions_.push_back(node.on_click.empty() ? node.path : node.on_click);
}

bool ScreenRuntime::activate()
{
    if (!can_focus(focused_)) {
        return false;
    }
    trigger_click(focused_, PointerButton::Primary);
    return true;
}

int ScreenRuntime::hit_test(float screen_x, float screen_y) const
{
    if (!ready() || paint_order_.empty()) {
        return -1;
    }
    float dx = 0.0f;
    float dy = 0.0f;
    if (!view_.to_design(screen_x, screen_y, &dx, &dy)) {
        return -1;
    }
    int fallback = -1;
    for (auto it = paint_order_.rbegin(); it != paint_order_.rend(); ++it) {
        const int idx = *it;
        if (!is_hit_testable(idx)) {
            continue;
        }
        const std::size_t ui = static_cast<std::size_t>(idx);
        if (ui >= layout_.rects.size() || ui >= layout_.clips.size()) {
            continue;
        }
        if (!layout_.rects[ui].contains(dx, dy)) {
            continue;
        }
        if (!layout_.clips[ui].contains(dx, dy)) {
            continue;
        }
        const WidgetNode& node = model_.nodes[ui];
        if (is_solid_hit(node)) {
            return idx;
        }
        if (fallback < 0) {
            fallback = idx;
        }
    }
    return fallback;
}

int ScreenRuntime::resolve_pointer_target(int hit) const
{
    if (hit >= 0 && !node_enabled(hit)) {
        return -1;
    }
    // Slate-style bubbling: a hit on a child (for example the TextBlock inside
    // a Button) is handled by the nearest interactive ancestor.
    for (int idx = hit; idx >= 0; idx = model_.nodes[static_cast<std::size_t>(idx)].parent) {
        const WidgetNode& node = model_.nodes[static_cast<std::size_t>(idx)];
        if (node.focusable || !node.on_click.empty()) {
            return idx;
        }
    }
    return hit;
}

void ScreenRuntime::pointer_move(float screen_x, float screen_y)
{
    hovered_ = resolve_pointer_target(hit_test(screen_x, screen_y));
}

bool ScreenRuntime::pointer_down(float screen_x, float screen_y, PointerButton button)
{
    const int hit = resolve_pointer_target(hit_test(screen_x, screen_y));
    hovered_ = hit;
    if (hit < 0) {
        pressed_ = -1;
        return false;
    }
    pressed_ = hit;
    pressed_button_ = button;
    if (can_focus(hit)) {
        focused_ = hit;
    }
    return true;
}

bool ScreenRuntime::pointer_up(float screen_x, float screen_y, PointerButton button)
{
    const int hit = resolve_pointer_target(hit_test(screen_x, screen_y));
    hovered_ = hit;
    const int down = pressed_;
    const PointerButton down_button = pressed_button_;
    pressed_ = -1;
    if (down < 0 || down != hit || !is_pointer_button(button, down_button)) {
        return false;
    }
    trigger_click(down, down_button);
    return true;
}

void ScreenRuntime::clear_events()
{
    clicks_.clear();
    actions_.clear();
}

}  // namespace dg::ui

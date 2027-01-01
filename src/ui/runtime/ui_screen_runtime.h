// Stateful runtime for data-driven UI screens (task r06).
//
// Owns an executable ScreenModel, runtime state/visibility bindings, layout
// results, focus/hover/press navigation and pointer hit testing. Rendering is
// done separately by ScreenRenderer in ui_screen_renderer.h so the runtime can
// be tested without any graphics backend.
#pragma once

#include <string>
#include <unordered_map>
#include <vector>

#include "ui/font_stack.h"
#include "ui/flow/ui_navigation.h"
#include "ui/render_sink.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_layout_engine.h"
#include "ui/runtime/ui_model.h"
#include "ui/text_renderer.h"

namespace dg::ui {

enum class PointerButton { Primary, Secondary };

struct ClickEvent {
    int node = -1;
    std::string path;
    std::string action;  // node.on_click, or empty when no action is bound
    PointerButton button = PointerButton::Primary;
};

class ScreenRuntime {
public:
    ScreenRuntime();
    ~ScreenRuntime();
    ScreenRuntime(const ScreenRuntime&) = delete;
    ScreenRuntime& operator=(const ScreenRuntime&) = delete;

    // Replaces the current screen. On failure the runtime keeps its previous
    // model and fills `error`.
#if !defined(DG_TARGET_PS4) || !DG_TARGET_PS4
    bool load_synthetic(const std::string& json_text, std::string* error = nullptr);
#endif
    bool load_extracted(WidgetCatalog& catalog, const std::string& asset_name,
                        const InstantiateOptions& options = {},
                        std::string* error = nullptr);

    bool ready() const { return !model_.nodes.empty(); }
    int node_count() const { return static_cast<int>(model_.nodes.size()); }
    const ScreenModel& model() const { return model_; }
    const LayoutResult& layout() const { return layout_; }
    const ViewTransform& view() const { return view_; }
    float viewport_width() const { return viewport_w_; }
    float viewport_height() const { return viewport_h_; }

    void set_viewport(float width, float height);
    void set_scale_mode(ScaleMode mode);
    ScaleMode scale_mode() const { return scale_mode_; }

    // Font stack used for measurement/rendering. Empty by default: with no
    // TrueType face loaded, glyph resolution reports missing codepoints and
    // no bitmap fallback font is substituted; callers load real faces here.
    FontStack& fonts() { return fonts_; }
    const FontStack& fonts() const { return fonts_; }
    TextRenderer& text_renderer() { return text_renderer_; }
    // Optional real-font text measurement callback (design-space pixels) used
    // by the wave-5 real-asset renderer so layout uses the prebaked font atlas
    // metrics. When unset, the legacy TextRenderer/FontStack measure is used.
    // Call before load_* (or call refresh() afterwards) for it to affect layout.
    void set_text_measure(TextMeasureFn fn) { text_measure_ = std::move(fn); }
    bool has_text_measure() const { return static_cast<bool>(text_measure_); }
    // Releases TextRenderer atlas textures created on `sink`; call before the
    // sink or runtime is destroyed.
    void release_textures(RenderSink& sink);

    // ---- Runtime state bindings -------------------------------------------
    void set_state(const std::string& name, StateValue value);
    StateValue state(const std::string& name) const;
    void clear_state();
    bool is_drawn(int idx) const;
    bool is_hit_testable(int idx) const;
    bool is_arranged(int idx) const;

    // ---- Runtime overrides ------------------------------------------------
    bool set_text(const std::string& path, const std::string& text);
    bool clear_text(const std::string& path);
    bool set_visibility(const std::string& path, Visibility visibility);
    bool clear_visibility(const std::string& path);
    // UWidget::SetIsEnabled equivalent. A disabled node stays arranged and
    // drawn, but is excluded from focus/hit-testing/activation along with its
    // descendants; the renderer draws disabled Buttons with their Disabled
    // brush and DisabledForeground.
    bool set_enabled(const std::string& path, bool enabled);
    bool clear_enabled(const std::string& path);
    bool node_enabled(int idx) const;
    bool set_percent(const std::string& path, float percent);
    bool clear_percent(const std::string& path);
    bool set_switcher_index(const std::string& path, int index);
    // Animation overrides (wave-5 flow runtime): multiplicative opacity scale
    // on top of the model's RenderOpacity and a full RenderTransform override.
    // Both are saved/restored like the other runtime overrides.
    bool set_opacity_scale(const std::string& path, float scale);
    bool clear_opacity_scale(const std::string& path);
    // Absolute RenderOpacity override (UMG RenderOpacity animation tracks
    // assign the property absolutely, so widgets authored with RenderOpacity=0
    // can fade in), unlike the multiplicative set_opacity_scale above.
    bool set_render_opacity(const std::string& path, float opacity);
    bool clear_render_opacity(const std::string& path);
    // Runtime BlurStrength override for BackgroundBlur widgets (UMG
    // FloatTrack "BlurStrength" sections); restores authored value on clear.
    bool set_blur_strength(const std::string& path, float strength);
    bool clear_blur_strength(const std::string& path);
    bool set_render_transform(const std::string& path, const RenderTransformData& transform);
    bool clear_render_transform(const std::string& path);
    void refresh();
    // Batching: coalesce recompute() while applying a set of animation
    // overrides; end_update() recomputes once when nesting returns to zero.
    void begin_update() { ++update_depth_; }
    void end_update()
    {
        if (update_depth_ > 0 && --update_depth_ == 0) {
            recompute();
        }
    }

    // ---- Dynamic child subtrees ------------------------------------------
    // Instantiates an extracted widget and appends the whole subtree as a
    // child of `parent_path`. `child_name` selects the path segment below the
    // parent (defaults to `asset_name`); collisions get a numeric suffix.
    // Returns the index of the appended root, or -1 on failure.
    int append_template_child(const std::string& parent_path, WidgetCatalog& catalog,
                              const std::string& asset_name,
                              const std::string& child_name = {},
                              const InstantiateOptions& options = {},
                              std::string* error = nullptr);
    // Removes every subtree previously appended to `parent_path` (most recent
    // first; appended ranges must reach the end of the node list). Returns the
    // number of removed nodes, or -1 when `parent_path` does not exist.
    int clear_appended_children(const std::string& parent_path);

    // ---- Queries ----------------------------------------------------------
    int find_node(const std::string& path) const;
    const std::string& node_text(int idx) const;
    Visibility node_visibility(int idx) const;
    float node_percent(int idx) const;
    UIRect node_rect(int idx) const;         // design space, empty if unarranged
    UIRect node_screen_rect(int idx) const;  // viewport space
    const std::vector<int>& paint_order() const { return paint_order_; }

    // ---- Focus / pointer input -------------------------------------------
    int focused() const { return focused_; }
    int hovered() const { return hovered_; }
    int pressed() const { return pressed_; }

    bool can_focus(int idx) const;
    bool focus_node(int idx);
    bool focus_path(const std::string& path);
    bool focus_first();
    bool clear_focus();
    bool move_focus(NavDirection dir);
    bool activate();

    // ---- Recovered widget navigation rules (p44 ui_nav_rules.json) --------
    // Optional extracted UWidgetNavigation rules + runtime
    // SetNavigationRuleExplicit overrides that drive move_focus(). Loading a
    // new screen resets the attached rules; attach after load_*().
    bool load_navigation_rules(const std::string& path, std::string* error = nullptr);
    void set_navigation_rules(NavigationRules rules);
    void clear_navigation_rules();
    bool has_navigation_rules() const { return has_navigation_rules_; }
    const NavigationRules& navigation_rules() const { return navigation_rules_; }
    // Trace of the most recent move_focus() call (rule owner/source/target,
    // outcome) for diagnostics and tests.
    const NavigationTrace& last_navigation() const { return last_navigation_; }

    int hit_test(float screen_x, float screen_y) const;
    void pointer_move(float screen_x, float screen_y);
    bool pointer_down(float screen_x, float screen_y,
                      PointerButton button = PointerButton::Primary);
    bool pointer_up(float screen_x, float screen_y,
                    PointerButton button = PointerButton::Primary);

    const std::vector<ClickEvent>& clicks() const { return clicks_; }
    const std::vector<std::string>& actions() const { return actions_; }
    void clear_events();

private:
    void reset_transient_state();
    void recompute();
    void request_recompute()
    {
        if (update_depth_ == 0) {
            recompute();
        }
    }
    void recompute_view();
    int active_switcher_child(const WidgetNode& node) const;
    int resolve_pointer_target(int hit) const;
    Vec2f measure_node_text(const WidgetNode& node, const std::string& text, float max_width);
    void trigger_click(int idx, PointerButton button);
    void collect_paint_order(int idx);

    ScreenModel model_;
    FontStack fonts_;
    TextRenderer text_renderer_;
    TextMeasureFn text_measure_;
    float viewport_w_ = 1920.0f;
    float viewport_h_ = 1080.0f;
    ScaleMode scale_mode_ = ScaleMode::Fit;
    ViewTransform view_;
    LayoutResult layout_;
    std::unordered_map<std::string, StateValue> state_;
    std::unordered_map<int, int> switcher_overrides_;
    std::unordered_map<int, std::string> original_text_;
    std::unordered_map<int, Visibility> original_visibility_;
    std::unordered_map<int, bool> original_enabled_;
    std::unordered_map<int, float> original_percent_;
    std::unordered_map<int, float> opacity_scale_;
    std::unordered_map<int, float> render_opacity_;
    std::unordered_map<int, float> original_blur_strength_;
    std::unordered_map<int, RenderTransformData> original_transform_;
    std::unordered_map<int, std::vector<std::pair<int, int>>> appended_ranges_;
    std::vector<int> paint_order_;
    std::vector<uint8_t> enabled_effective_;
    int focused_ = -1;
    int hovered_ = -1;
    int pressed_ = -1;
    PointerButton pressed_button_ = PointerButton::Primary;
    std::vector<ClickEvent> clicks_;
    std::vector<std::string> actions_;
    int update_depth_ = 0;
    NavigationRules navigation_rules_;
    bool has_navigation_rules_ = false;
    NavigationTrace last_navigation_;
};

}  // namespace dg::ui

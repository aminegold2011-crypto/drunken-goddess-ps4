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
#include "ui/render_sink.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_fonts.h"
#include "ui/runtime/ui_layout_engine.h"
#include "ui/runtime/ui_model.h"
#include "ui/text_renderer.h"

namespace dg::ui {

enum class NavDirection { Up, Down, Left, Right };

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
    bool load_synthetic(const std::string& json_text, std::string* error = nullptr);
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

    // Font stack used for measurement/rendering. Empty by default, which makes
    // TextRenderer use its deterministic embedded 5x7 bitmap fallback.
    FontStack& fonts() { return fonts_; }
    const FontStack& fonts() const { return fonts_; }
    TextRenderer& text_renderer() { return text_renderer_; }

    // Attaches the real font library (task p69 asset mode). When set, every
    // node's text is measured (and rendered by ScreenRenderer in asset mode)
    // with the ordered FontStack resolved from the node's FName/Typeface and
    // the requested UI language. Passing nullptr restores the legacy single
    // FontStack behaviour used by the deterministic 5x7 golden.
    void set_font_library(UiFontLibrary* library, std::string language = "en");
    UiFontLibrary* font_library() const { return font_library_; }
    const std::string& font_language() const { return font_language_; }

    // Resolves the FontStack + TextRenderer for `node` when a font library is
    // attached. Returns false when no library is attached or the font cannot
    // be resolved at all. `resolution` (optional) describes the stack chosen.
    bool resolve_node_font(const WidgetNode& node, const FontStack** stack,
                           TextRenderer** renderer,
                           const FontResolution** resolution = nullptr);

    // Releases TextRenderer atlas textures created on `sink`; call before the
    // sink or runtime is destroyed. Also releases every stack renderer of the
    // attached UiFontLibrary.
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
    bool set_percent(const std::string& path, float percent);
    bool clear_percent(const std::string& path);
    bool set_switcher_index(const std::string& path, int index);
    void refresh();

    // ---- Dynamic child subtrees ------------------------------------------
    // Instantiates an extracted widget and appends the whole subtree as a
    // child of `parent_path`. `child_name` selects the path segment below the
    // parent (defaults to `asset_name`); collisions get a numeric suffix.
    // When `fill_root_slot` is true the appended root gets a full-parent
    // CanvasPanel slot (anchors 0..1, zero offsets) so an independent
    // full-screen widget can be layered over the root layout, mirroring UE
    // AddToPlayerScreen(0) widgets sharing one 1920x1080 viewport.
    // Returns the index of the appended root, or -1 on failure.
    int append_template_child(const std::string& parent_path, WidgetCatalog& catalog,
                              const std::string& asset_name,
                              const std::string& child_name = {},
                              const InstantiateOptions& options = {},
                              std::string* error = nullptr,
                              bool fill_root_slot = false);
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
    void recompute_view();
    int active_switcher_child(const WidgetNode& node) const;
    int resolve_pointer_target(int hit) const;
    Vec2f measure_node_text(const WidgetNode& node, const std::string& text, float max_width);
    void trigger_click(int idx, PointerButton button);
    void collect_paint_order(int idx);

    ScreenModel model_;
    FontStack fonts_;
    TextRenderer text_renderer_;
    UiFontLibrary* font_library_ = nullptr;
    std::string font_language_ = "en";
    float viewport_w_ = 1920.0f;
    float viewport_h_ = 1080.0f;
    ScaleMode scale_mode_ = ScaleMode::Fit;
    ViewTransform view_;
    LayoutResult layout_;
    std::unordered_map<std::string, StateValue> state_;
    std::unordered_map<int, int> switcher_overrides_;
    std::unordered_map<int, std::string> original_text_;
    std::unordered_map<int, Visibility> original_visibility_;
    std::unordered_map<int, float> original_percent_;
    std::unordered_map<int, std::vector<std::pair<int, int>>> appended_ranges_;
    std::vector<int> paint_order_;
    int focused_ = -1;
    int hovered_ = -1;
    int pressed_ = -1;
    PointerButton pressed_button_ = PointerButton::Primary;
    std::vector<ClickEvent> clicks_;
    std::vector<std::string> actions_;
};

}  // namespace dg::ui

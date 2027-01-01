// Wave-5 real UI flow runtime (task p18).
//
// Drives the recovered original UI screen/widget flow on top of the data-driven
// ScreenRuntime + extracted e06 widget trees + the committed flow bindings
// (analysis/ui/runtime/p18_flow_bindings.json, built by
// tools/ui/build_p18_flow_bindings.py).
//
// What is real and testable here:
//   * screen stack (replace_root / push / pop) where every layer is a real
//     ScreenRuntime instantiated from the extracted original widget layout
//     (embedded UserWidgets expanded, real localization tables, real brushes
//     resolved later by the real-asset renderer);
//   * the 37 recovered p10 flows projected to ordered dispatch rules with
//     guards over runtime state (has_save, blocks_game_menu, confirm_context,
//     top screen, ...), action execution (push/pop/replace_root/set_state/
//     trace/reject/launch_url/dispatch/set_switcher_index/focus), confirm
//     dialog message localization and per-screen context state;
//   * runtime state propagated to every mounted layer;
//   * per-layer widget animations parsed from the original layout documents
//     (ui_animation) and sampled/applied to the layer's ScreenRuntime;
//   * recovered p53 timer sites (WB_Coin 0.02s loop, WB_GameOver_Gauge 0.05s
//     loop, WB_MainGame_DialogueText 1.0s one-shot / reveal interval,
//     WB_PlayerAnimation 0.041667s loop) plus generic set/clear/advance timers;
//   * real widget overrides (text/localized text, visibility, switcher page,
//     percent, focus, dynamic template children) used by the bindings
//     scenarios and by flow actions.
//
// Nothing here invents placeholder screens or fake assets: mounting fails with
// an explicit error when a widget layout or localization key is missing.
#pragma once

#include <cstddef>
#include <map>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

#include "ui/flow/ui_animation.h"
#include "ui/flow/ui_runtime_content.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_screen_runtime.h"

namespace dg::ui::flow {

struct FlowActionRecord {
    std::string flow_id;
    std::string rule_id;
    std::string op;
    std::string target;
    std::string detail;
    bool ok = true;
};

struct FlowDispatchResult {
    std::string event;
    std::string detail;
    bool accepted = false;
    std::string flow_id;
    std::string rule_id;
    std::string guard;
    std::string reason;
    std::vector<FlowActionRecord> actions;
    std::vector<std::string> stack_after;
};

struct FlowTimer {
    std::string name;
    std::string package;
    std::string function;
    std::string delegate_function;
    double interval = 0.0;
    double remaining = 0.0;
    bool looping = false;
    bool max_once_per_frame = false;
    bool active = false;
    int fire_count = 0;
    // Source of the interval in the p53 evidence ("literal" or the unresolved
    // Blueprint node name); resolved timers are armed, unresolved ones wait for
    // an explicit set_timer() with a measured interval.
    std::string time_source;
    bool interval_resolved = true;
};

class UiFlowRuntime {
public:
    UiFlowRuntime();
    ~UiFlowRuntime();
    UiFlowRuntime(const UiFlowRuntime&) = delete;
    UiFlowRuntime& operator=(const UiFlowRuntime&) = delete;

    // ---- Bindings ---------------------------------------------------------
    bool load_bindings_file(const std::string& path, std::string* error = nullptr);
    bool load_bindings_json(const JsonValue& doc, std::string* error = nullptr);
    bool loaded() const { return loaded_; }
    const JsonValue& bindings() const { return bindings_; }
    const std::string& bindings_path() const { return bindings_path_; }

    // ---- Environment ------------------------------------------------------
    void set_catalog(WidgetCatalog* catalog) { catalog_ = catalog; }
    WidgetCatalog* catalog() const { return catalog_; }
    void set_language(const std::string& language) { language_ = language; }
    const std::string& language() const { return language_; }
    void set_text_measure(TextMeasureFn fn) { text_measure_ = std::move(fn); }
    void set_viewport(float width, float height);
    void set_scale_mode(ScaleMode mode);
    float viewport_width() const { return viewport_w_; }
    float viewport_height() const { return viewport_h_; }

    // ---- Bindings queries -------------------------------------------------
    const std::vector<std::string>& screen_ids() const { return screen_ids_; }
    bool has_screen(const std::string& id) const;
    const JsonValue* screen_info(const std::string& id) const;
    std::size_t rule_count() const { return rules_.size(); }
    const std::vector<std::string>& scenario_ids() const { return scenario_ids_; }
    bool apply_scenario(const std::string& scenario_id, std::string* error = nullptr);

    // Composes recovered runtime content (apply_settings_content /
    // apply_language_select_content from ui_runtime_content) over every mounted
    // WB_Setting / WB_LanguageSelect layer using the recorded original defaults
    // (see recorded_settings_content_state). `settings_tab` selects the active
    // WB_Setting page (0 Basic, 1 Sound, 2 Language). apply_scenario() calls
    // this automatically after its initial/steps ops, deriving the tab from
    // the scenario's own UINavSwitcher op. Returns true when no layer needs
    // content or all layers compose successfully.
    bool apply_runtime_content(int settings_tab = 0, std::string* error = nullptr);

    // ---- Screen stack -----------------------------------------------------
    // `screen_or_asset` is a bindings screen id (e.g. "title") or a cooked
    // widget asset name (e.g. "WB_MainGame_Board").
    bool replace_root(const std::string& screen_or_asset, std::string* error = nullptr);
    bool push(const std::string& screen_or_asset, std::string* error = nullptr);
    bool pop(std::string* error = nullptr);
    void clear_stack();
    int stack_size() const { return static_cast<int>(stack_.size()); }
    ScreenRuntime* layer(int index);
    const ScreenRuntime* layer(int index) const;
    std::string layer_screen(int index) const;
    std::string layer_asset(int index) const;
    int top_index() const { return static_cast<int>(stack_.size()) - 1; }
    ScreenRuntime* top();
    const ScreenRuntime* top() const;
    std::vector<std::string> stack_screens() const;
    std::vector<std::string> stack_assets() const;
    const WidgetAnimation* layer_animation(int layer_index, const std::string& name) const;
    std::size_t layer_animation_count(int layer_index) const;

    // ---- Runtime state ----------------------------------------------------
    void set_state(const std::string& name, const StateValue& value);
    void set_state_json(const std::string& name, const JsonValue& value);
    StateValue state(const std::string& name) const;
    void clear_state(const std::string& name);
    const std::unordered_map<std::string, StateValue>& states() const { return state_; }
    bool eval_guard(const std::string& expr, std::string* error = nullptr) const;

    // ---- Generic scenario/override ops ------------------------------------
    bool apply_op(const JsonValue& op, std::string* error = nullptr);
    bool apply_ops(const JsonValue& ops, std::string* error = nullptr);

    // ---- Flow dispatch ----------------------------------------------------
    FlowDispatchResult dispatch(const std::string& event, const std::string& detail = {});

    // ---- Animations -------------------------------------------------------
    bool sample_animation(const std::string& name, double time_seconds,
                          int layer_index = -1, std::string* error = nullptr);
    bool play_animation(const std::string& name, bool loop = false, double speed = 1.0,
                        int layer_index = -1, std::string* error = nullptr);
    bool stop_animation(const std::string& name, int layer_index = -1);
    double advance_animations(double seconds, int layer_index = -1);
    int active_animation_count(int layer_index = -1) const;

    // ---- Timers -----------------------------------------------------------
    // Arms one timer per recovered p53 timer site (package/function/delegate/
    // interval/looping), named "<package>:<function>:<delegate_var>".
    int arm_recovered_timers();
    bool set_timer(const std::string& name, double interval, bool looping,
                   bool max_once_per_frame = false);
    bool clear_timer(const std::string& name);
    bool timer_valid(const std::string& name) const;
    int advance_timers(double seconds);
    const std::vector<FlowTimer>& timers() const { return timers_; }
    const std::vector<std::string>& timer_events() const { return timer_events_; }

    // ---- Focus / navigation ----------------------------------------------
    bool focus(const std::string& path, int layer_index = -1);
    bool move_focus(NavDirection dir, int layer_index = -1);

    // ---- Logs / produced side effects -------------------------------------
    const std::vector<std::string>& trace() const { return trace_; }
    bool quit_requested() const { return quit_requested_; }
    const std::vector<std::string>& external_urls() const { return external_urls_; }
    const std::vector<FlowDispatchResult>& dispatch_log() const { return dispatch_log_; }
    const std::vector<std::string>& last_errors() const { return last_errors_; }
    void clear_logs();

private:
    struct ActiveAnim {
        std::string name;   // canonical WidgetAnimation::name
        double time = 0.0;
        double speed = 0.0;
        bool loop = false;
        bool playing = false;
    };

    struct Layer {
        std::string screen_id;
        std::string asset;
        std::unique_ptr<ScreenRuntime> runtime;
        std::vector<WidgetAnimation> animations;
        std::vector<ActiveAnim> active;
        LayerAnimationState prev_state;
        std::vector<std::string> unresolved_anim_widgets;
    };

    struct Rule {
        std::string id;
        std::string flow;
        std::vector<std::string> events;
        std::string guard;
        std::vector<JsonValue> actions;
    };

    int resolve_layer(int index) const;
    bool mount_layer(const std::string& screen_or_asset, Layer* out, std::string* error);
    bool execute_actions(const Rule& rule, const std::vector<JsonValue>& actions,
                         const std::string& detail, FlowDispatchResult& result, int depth);
    bool execute_action(const Rule& rule, const JsonValue& action, const std::string& detail,
                        FlowDispatchResult& result, int depth);
    void recompute_layer_animation(Layer& layer);
    bool localize_key(const std::string& table, const std::string& key, std::string* out,
                      std::string* error) const;
    void push_trace(const std::string& line) { trace_.push_back(line); }
    void note_error(const std::string& line) { last_errors_.push_back(line); }

    bool loaded_ = false;
    JsonValue bindings_;
    std::string bindings_path_;
    NavigationRules nav_rules_;
    bool nav_rules_loaded_ = false;
    std::unordered_map<std::string, const JsonValue*> screen_index_;
    std::vector<std::string> screen_ids_;
    std::vector<std::string> scenario_ids_;
    std::vector<Rule> rules_;

    WidgetCatalog* catalog_ = nullptr;
    std::string language_ = "en";
    TextMeasureFn text_measure_;
    float viewport_w_ = 1920.0f;
    float viewport_h_ = 1080.0f;
    ScaleMode scale_mode_ = ScaleMode::Fit;

    std::vector<Layer> stack_;
    std::unordered_map<std::string, StateValue> state_;

    std::vector<FlowTimer> timers_;
    std::vector<std::string> timer_events_;

    std::vector<std::string> trace_;
    std::vector<std::string> last_errors_;
    std::vector<std::string> external_urls_;
    std::vector<FlowDispatchResult> dispatch_log_;
    bool quit_requested_ = false;
};

// Guard expression evaluator exported for tests. `lookup` resolves a state
// variable name to a StateValue; built-ins top/stack_depth/always/never are
// supplied by the caller through `top_screen` and `stack_depth`.
bool evaluate_flow_guard(const std::string& expr, const std::string& top_screen,
                         int stack_depth,
                         const std::unordered_map<std::string, StateValue>& state,
                         std::string* error = nullptr);

}  // namespace dg::ui::flow

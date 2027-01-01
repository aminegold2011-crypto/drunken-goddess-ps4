// Headless r13 UI screen manager.
//
// Drives the 18 evidenced screens registered in ui_bindings.h over the r06
// WidgetCatalog / ScreenRuntime and the committed x07 bundle:
//   - screen stack (open_screen / replace_root / leave_screen / back)
//   - typed state with guards + visibility and runtime state/text/switcher
//     mirroring
//   - logical focus (declaration-order clean-room policy) mirrored into the
//     instantiated runtime when an effectively focusable node exists
//   - flow/event dispatch with structured reject codes in the trace
//   - deterministic compact JSON snapshot + trace output with FNV-1a 64 hashes
//
// All layout packages, widget paths, delegates and labels resolve through the
// x07 bundle; policy decisions where extracted data is missing are listed in
// known_unknown_items() and noted in docs/architecture/ui_screens.md.
#pragma once

#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <vector>

#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_screen_runtime.h"
#include "ui/screens/ui_bindings.h"
#include "ui/screens/x07_bundle.h"

namespace dg::ui::screens {

struct ScreenManagerOptions {
    std::string x07_bundle_path;  // empty -> <repo_root>/analysis/ui/runtime/ui_layouts_bundle.json
    std::string language = "en";
    bool expand_embedded = true;
    int max_expand_depth = 8;
    int max_nodes = 2048;
    float viewport_width = 1920.0f;
    float viewport_height = 1080.0f;
};

// One evaluated control of the active screen. Mirrors the fields emitted in
// snapshot_json().controls[].
struct ScreenControlView {
    std::string action;
    std::string package;
    std::string widget;
    std::string label;
    std::string label_source;
    std::string label_key;
    std::string runtime_target;
    std::string note;
    bool visible = true;
    bool enabled = true;
    bool focusable = true;
    bool default_focus = false;
    bool focused = false;
    bool runtime_target_present = false;
    bool runtime_focusable = false;
};

struct TraceEntry {
    int seq = 0;  // 1-based, reset by clear_trace()/start()
    std::string type;    // init | enter | leave | action | state | focus | event | quit | reject
    std::string screen;
    std::string action;
    std::string detail;
    std::map<std::string, std::string> fields;
};

struct ScreenManagerStats {
    int trace_entries = 0;
    int enters = 0;
    int leaves = 0;
    int actions = 0;
    int rejected = 0;
};

class ScreenManager {
public:
    ScreenManager();
    ~ScreenManager();
    ScreenManager(const ScreenManager&) = delete;
    ScreenManager& operator=(const ScreenManager&) = delete;

    // ---- Lifecycle ---------------------------------------------------------
    // Loads the widget catalog, UI/System/Trick localization tables and the x07
    // bundle, resolves every r13 binding (fails closed when any is unresolved)
    // and starts on `boot`.
    bool initialize(const std::string& repo_root, const ScreenManagerOptions& options = {},
                    std::string* error = nullptr);
    void reset();
    void start();

    bool ready() const { return ready_; }
    const std::string& language() const { return options_.language; }
    const std::string& repo_root() const { return repo_root_; }
    const ScreenManagerOptions& options() const { return options_; }
    const X07Bundle& x07() const { return *x07_; }
    const BindingReport& bindings() const { return bindings_; }
    WidgetCatalog& catalog() { return *catalog_; }
    const WidgetCatalog& catalog() const { return *catalog_; }

    // ---- Active screen -----------------------------------------------------
    std::string active_screen_id() const;
    const ScreenDef* active_screen_def() const;
    const ScreenRuntime* active_runtime() const;
    ScreenRuntime* active_runtime();
    bool layout_loaded() const;
    const std::string& layout_load_error() const;
    const std::vector<std::string>& stack() const { return stack_ids_; }

    // ---- State -------------------------------------------------------------
    void set_state(const std::string& name, const StateValue& value);
    StateValue state(const std::string& name) const;
    bool state_bool(const std::string& name, bool fallback = false) const;
    std::string state_string(const std::string& name, const std::string& fallback = {}) const;
    int state_number_int(const std::string& name, int fallback = 0) const;

    // ---- Stack navigation --------------------------------------------------
    bool open_screen(const std::string& id);
    bool replace_root(const std::string& id, const std::string& reason = "replace_root");
    bool leave_screen(const std::string& reason = "leave");

    // ---- Focus / input -----------------------------------------------------
    bool focus_next();
    bool focus_prev();
    bool focus_up();
    bool focus_down();
    bool focus_left();
    bool focus_right();
    bool focus_control(const std::string& action);
    std::string focused_action() const;

    std::vector<ScreenControlView> active_controls() const;
    bool find_control(const std::string& action, ScreenControlView* out) const;

    // ---- Activation / events ----------------------------------------------
    bool activate(const std::string& action);
    bool activate_focused();
    bool back();
    bool handle_event(const std::string& name);

    // ---- Confirm dialog state ---------------------------------------------
    std::string confirm_message_key() const;
    std::string confirm_message_text() const;

    // ---- Output ------------------------------------------------------------
    bool quit_requested() const { return quit_requested_; }
    const ScreenManagerStats& stats() const { return stats_; }
    const std::vector<TraceEntry>& trace() const { return trace_; }
    void clear_trace();

    std::string snapshot_json() const;
    std::string trace_json() const;

    static std::uint64_t fnv1a64(const std::string& bytes);
    std::uint64_t snapshot_hash() const;
    std::uint64_t trace_hash() const;
    std::string snapshot_hash_hex() const;
    std::string trace_hash_hex() const;

private:
    struct ScreenInstance;

    struct LabelInfo {
        std::string text;
        std::string source;
        std::string key;
    };

    struct RuntimeTarget {
        bool present = false;
        bool focusable = false;
        int runtime_index = -1;
        std::string path;
    };

    bool can_use_active() const;
    ScreenInstance* active_instance();
    const ScreenInstance* active_instance() const;
    ScreenInstance* find_instance(const std::string& id);
    const ScreenInstance* find_instance(const std::string& id) const;

    void set_default_state();
    void set_state_silent(const std::string& name, const StateValue& value);
    void set_state_logged(const std::string& name, const StateValue& value);

    std::string resolve_localized_key(const std::string& table, const std::string& key) const;
    std::string resolve_x07_text_ref(const X07TextRef& ref) const;
    std::string resolve_x07_text(const std::string& package, const std::string& location) const;
    std::string resolve_key_anywhere(const std::string& key, const std::string& table_hint) const;
    LabelInfo resolve_control_label(const ScreenInstance& inst, const ControlDef& def) const;

    bool control_visible(const ControlDef& def) const;
    bool control_enabled(const ControlDef& def) const;
    RuntimeTarget runtime_target_for(const ScreenInstance& inst, const std::string& package,
                                     const std::string& widget) const;
    std::vector<ScreenControlView> build_controls(const ScreenInstance& inst) const;
    void sync_runtime_focus(ScreenInstance& inst, const ScreenControlView* focused);
    void apply_state_mirror(ScreenInstance& inst);
    void apply_runtime_overrides(ScreenInstance& inst);

    bool enter_internal(const std::string& id, bool replace_stack, const std::string& reason);
    bool pop_internal(const std::string& reason);
    void clear_stack_internal(const std::string& reason);
    void prepare_enter(ScreenInstance& inst);
    void prepare_leave(ScreenInstance& inst);
    void refresh_focus(ScreenInstance& inst, bool trace_focus, const std::string& detail = {});
    bool focus_action_internal(const std::string& action, const std::string& detail,
                               bool trace_focus);
    bool move_focus_logical(bool forward, const std::string& detail);

    void push_confirm(const std::string& context, const std::string& message_key);
    bool finish_title_new_game();
    bool begin_game_level(const std::string& options, const std::string& entry,
                          const std::string& detail,
                          const std::map<std::string, std::string>& extra);
    bool dispatch_action(ScreenInstance& inst, const ScreenControlView& control);

    void trace_entry(const std::string& type, const std::string& screen,
                     const std::string& action, const std::string& detail,
                     const std::map<std::string, std::string>& fields = {});
    void reject(const std::string& action, const std::string& code, const std::string& detail);

    bool ready_ = false;
    std::string repo_root_;
    ScreenManagerOptions options_;
    std::unique_ptr<WidgetCatalog> catalog_;
    std::unique_ptr<X07Bundle> x07_;
    BindingReport bindings_;
    std::vector<std::unique_ptr<ScreenInstance>> stack_;
    std::vector<std::string> stack_ids_;
    std::map<std::string, StateValue> state_;
    std::vector<TraceEntry> trace_;
    ScreenManagerStats stats_;
    int next_trace_seq_ = 1;
    bool quit_requested_ = false;
    std::string confirm_context_;
    std::string confirm_message_key_;
};

}  // namespace dg::ui::screens

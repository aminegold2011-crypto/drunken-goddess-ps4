// Headless UI screen manager for r13.
//
// Drives the evidenced screens registered in ui_bindings.h: a layer stack
// (root / modal / overlay), focus over resolved x07 controls, guarded action
// dispatch, clean-room flow state, and deterministic snapshot JSON + trace
// JSONL output. Optionally attaches r06 ScreenRuntime layouts (--with-layouts)
// to probe extracted layout instantiation and sync focus.
//
// All navigation targets and labels come from the x07 bundle bindings; policy
// decisions (where evidence is missing) are recorded in the trace and listed
// in known_unknown_items().
#pragma once

#include <map>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_screen_runtime.h"
#include "ui/screens/ui_bindings.h"
#include "ui/screens/x07_bundle.h"

namespace dg::ui::screens {

struct FlowOptions {
    const LocalizationStore* localization = nullptr;
    std::string language = "en";
    bool with_layouts = false;
    WidgetCatalog* catalog = nullptr;
};

struct Layer {
    std::string screen;
    std::string focus_action;
};

struct ActiveControl {
    std::string action;
    std::string binding_prefix;
    std::string package;
    std::string widget_path;
    std::string widget_class;
    std::string delegate_function;
    std::string label_key;
    std::string label_table;
    std::string label;
    std::string label_source;
    std::string note;
    bool focusable = true;
    bool visible = true;
    bool enabled = true;
    bool binding_ok = true;
    bool focused = false;
    std::string blocked_reason;
};

struct TraceEvent {
    int seq = 0;
    std::string type;
    std::string screen;
    std::string detail;
    std::map<std::string, std::string> fields;
};

struct LevelTransition {
    bool valid = false;
    std::string level;
    std::string options;
    std::string mode;
    std::string difficulty;
    std::string source;
};

struct DialogInfo {
    bool valid = false;
    std::string request;
    std::string message_key;
    std::string message_table;
    std::string message;
};

class ScreenManager {
public:
    ScreenManager(const X07Bundle& bundle, FlowOptions options = {});
    ScreenManager(const ScreenManager&) = delete;
    ScreenManager& operator=(const ScreenManager&) = delete;

    // ---- Configuration ----------------------------------------------------
    void set_language(const std::string& language);
    void set_localization(const LocalizationStore* localization);
    void set_layout_probe(WidgetCatalog* catalog, bool enabled);
    const FlowOptions& options() const { return options_; }
    const std::string& language() const { return language_; }

    // ---- Stack navigation -------------------------------------------------
    bool start(const std::string& screen_id = "boot", std::string* error = nullptr);
    bool push_screen(const std::string& screen_id, std::string* error = nullptr);
    bool pop_screen(std::string* error = nullptr);
    bool replace_root(const std::string& screen_id, std::string* error = nullptr);

    // ---- Focus / input ----------------------------------------------------
    bool focus_action(const std::string& action);
    bool focus_widget(const std::string& widget_path_or_name);
    bool focus_next();
    bool focus_prev();
    bool activate();
    bool press(const std::string& action);
    bool back();

    // ---- Events / simulation ---------------------------------------------
    bool event(const std::string& name, std::string* error = nullptr);
    bool simulate(const std::string& what, std::string* error = nullptr);
    bool choose_option(int index);
    bool choose_side(const std::string& side);

    // ---- State ------------------------------------------------------------
    void reset();
    void set_var(const std::string& key, const std::string& value, bool log_event = true);
    std::string get_var(const std::string& key, const std::string& fallback = {}) const;
    bool get_bool(const std::string& key, bool fallback = false) const;
    int get_int(const std::string& key, int fallback = 0) const;
    const std::map<std::string, std::string>& vars() const { return vars_; }

    // ---- Introspection ----------------------------------------------------
    const std::string& status() const { return status_; }
    std::string active_screen() const;
    const std::vector<Layer>& stack() const { return stack_; }
    std::vector<ActiveControl> controls_for(const std::string& screen_id) const;
    std::vector<ActiveControl> active_controls() const;
    ActiveControl focused_control() const;
    bool has_focus() const;
    const BindingReport& bindings() const { return bindings_; }
    const ResolvedBinding* binding(const std::string& id) const;
    const LevelTransition& last_level_transition() const { return last_level_; }
    DialogInfo dialog_info(const std::string& screen_id) const;
    const std::vector<TraceEvent>& trace() const { return trace_; }
    std::string trace_jsonl() const;
    std::string snapshot_json() const;

private:
    struct LayoutProbe {
        bool enabled = false;
        std::string asset;
        bool ok = false;
        int nodes = 0;
        std::string focused_widget;
        bool focused_node_found = false;
        bool focus_synced = false;
        std::string error;
    };

    void init_defaults(bool keep_language);
    void init_setting_rows();
    std::string row_setting_key(const std::string& action) const;
    void log(const std::string& type, const std::string& detail,
             std::map<std::string, std::string> fields = {});
    std::string lookup_text(const std::string& table, const std::string& key) const;
    const ResolvedBinding* binding_or_null(const std::string& id) const;
    ActiveControl build_control(const ScreenDef& def, const ControlDef& cd,
                                const std::string& action, int option_index) const;
    std::string choice_option_label(int index, std::string* source, std::string* key) const;
    void normalize_focus();
    void refresh_layout_probe();
    bool dispatch(const std::string& screen, const std::string& action);
    bool marker_log_blocked(const std::string& reason, const std::string& action,
                            const std::string& extra_detail = {});
    void transition_boot_to_title(const std::string& detail);
    bool boot_to_title_check();
    void open_confirm(const std::string& request);
    void open_difficulty();
    void open_settings(const std::string& caller);
    void open_challenge_choice();
    void title_new_game();
    void start_continue_normal();
    void start_challenge_new_game();
    void start_challenge_continue();
    void record_level(const std::string& level, const std::string& options,
                      const std::string& mode, const std::string& difficulty,
                      const std::string& source);
    bool finish_exit(const std::string& kind, const std::string& detail);
    bool replace_single(const std::string& screen_id);
    bool pop_or_fail(std::string* error);
    std::size_t top_index() const { return stack_.empty() ? 0 : stack_.size() - 1; }

    const X07Bundle& bundle_;
    FlowOptions options_;
    std::string language_;
    BindingReport bindings_;
    std::unordered_map<std::string, std::size_t> binding_index_;
    std::string status_ = "not_started";
    std::vector<Layer> stack_;
    std::map<std::string, std::string> vars_;
    std::vector<TraceEvent> trace_;
    int next_seq_ = 1;
    LevelTransition last_level_;
    LayoutProbe probe_;
    std::unique_ptr<ScreenRuntime> probe_runtime_;
};

}  // namespace dg::ui::screens

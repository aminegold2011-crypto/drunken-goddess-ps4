// Declarative r13 screen registry + binding resolution against the x07 UI
// bundle (analysis/ui/runtime/ui_layouts_bundle.json).
//
// Every navigable screen, its layout packages and every interactive control
// (widget, optional dynamic delegate, optional localization label) is
// described here as a binding target. resolve_bindings() turns those targets
// into concrete x07 package/widget/text references, reports unresolved items
// with structured statuses, and produces a deterministic JSON report.
//
// Runtime-only references (created by Blueprint code rather than a layout,
// e.g. WB_GameOver's runtime WB_Choise labels) are flagged explicitly as
// `runtime_text` / `runtime_var` so they are never silently treated as layout
// data.
#pragma once

#include <string>
#include <vector>

#include "ui/screens/x07_bundle.h"

namespace dg::ui {
class LocalizationStore;
}

namespace dg::ui::screens {

std::string json_escape(const std::string& s);
std::string json_quote(const std::string& s);

// ---------------------------------------------------------------------------
// Binding specs and resolution report
// ---------------------------------------------------------------------------

enum class BindingKind {
    ScreenGroup,   // x07 screen group entry exists
    ScreenPackage, // package exists and belongs to the named x07 screen group
    Package,       // package exists in the x07 bundle
    Widget,        // widget path or unique name exists in the package
    Focusable,     // widget exists and its x07 focus.focusable flag is true
    TextKey,       // localization key exists in x07 text_keys (or runtime table)
    Delegate,      // dynamic delegate binding exists on a widget component
};

const char* to_string(BindingKind kind);

enum class BindingStatus {
    Resolved,
    ResolvedRuntimeText,  // Blueprint runtime string-table key (not in x07 layouts)
    MissingPackage,
    MissingScreenGroup,
    NotInScreenGroup,
    MissingWidget,
    AmbiguousWidget,
    NotFocusable,
    MissingDelegate,
    MissingTextKey,
    TextMismatch,
};

const char* to_string(BindingStatus status);
bool binding_status_ok(BindingStatus status);

struct BindingSpec {
    std::string id;
    std::string screen;         // logical r13 screen id ("" for x07 group coverage)
    BindingKind kind = BindingKind::Widget;
    std::string package;        // x07 asset_name (e.g. WB_Title)
    std::string widget;         // widget path or unique widget name
    std::string component;      // Delegate: component name (defaults to widget name)
    std::string delegate;       // Delegate: delegate name (e.g. OnPressed)
    std::string table;          // TextKey: UI | System | Trick
    std::string key;            // TextKey: localization key
    std::string text_location;  // TextKey: exact x07 texts[].location to verify
    std::string label_widget;   // TextKey: widget whose component text uses `key`
    std::string x07_group;      // ScreenPackage group / optional widget group check
    bool runtime_text = false;  // TextKey referenced from Blueprint runtime only
    std::string note;
};

struct ResolvedBinding {
    BindingSpec spec;
    BindingStatus status = BindingStatus::Resolved;
    std::string resolved_package;
    std::string resolved_widget_path;
    std::string resolved_widget_name;
    std::string resolved_widget_class;
    std::string resolved_focus_source;
    std::string resolved_visibility;
    std::string resolved_delegate_function;
    std::string resolved_table;
    std::string resolved_key;
    std::string resolved_text;
    std::string detail;

    bool ok() const { return binding_status_ok(status); }
};

struct BindingReport {
    std::vector<ResolvedBinding> bindings;
    int total = 0;
    int resolved = 0;
    int runtime_resolved = 0;
    int unresolved = 0;

    std::vector<const ResolvedBinding*> failures() const;
    int count_kind(BindingKind kind, bool only_resolved) const;
    std::string to_json() const;
    // One-line summary: "bindings: 380 total, 380 resolved (4 runtime-only), 0 unresolved"
    std::string summary_line() const;
};

// ---------------------------------------------------------------------------
// Screen registry (controls resolve through the bindings above)
// ---------------------------------------------------------------------------

struct ControlDef {
    std::string action;          // screen-local semantic action (e.g. "new_game")
    std::string package;         // x07 package holding the widget (or template)
    std::string widget;          // widget path or unique widget name
    std::string delegate;        // optional dynamic delegate name (e.g. OnPressed)
    std::string component;       // optional delegate component name (default widget name)
    // Label resolution:
    //   label_mode "key"          -> localization key referenced by layout data
    //   label_mode "runtime_key"  -> string-table key referenced by Blueprint runtime
    //   label_mode "literal"      -> literal label (label_literal)
    //   label_mode "runtime_var"  -> state var (label_var), else x07 text at
    //                                label_fallback_location, else label_literal
    //   label_mode "choice_option"-> dynamic option label of a choice dialog
    //   label_mode ""             -> no label
    std::string label_mode;
    std::string label_key;
    std::string label_table;     // table override for runtime_key (default UI)
    std::string label_literal;
    std::string label_var;
    std::string label_fallback_location;
    std::string label_package;   // package for label verification (default package)
    std::string label_widget;    // widget whose texts must include label_key
    std::string guard;           // "" | "has_save" | "challenge_unlocked" | "difficulty_selected"
    std::string visibility;      // "" | "challenge_unlocked" | "game_over_choice" | "page"
    std::string page;            // "basic" | "sound" for visibility=="page"
    std::string x07_group;       // optional group membership check for `package`
    bool focusable = true;       // whether x07 marks the widget focusable
    bool default_focus = false;
    std::string note;
};

struct LayoutRef {
    std::string package;
    std::string x07_group;
    bool primary = false;        // instantiated by --with-layouts layout probe
    std::string note;
};

struct ScreenDef {
    std::string id;
    std::string title;
    std::string summary;
    std::vector<std::string> x07_groups;  // x07 screen groups consulted by this screen
    std::vector<LayoutRef> layouts;       // packages (layout + runtime helper packages)
    std::string layer = "root";           // "root" | "modal" | "overlay"
    bool interactive = true;
    bool has_focus = true;
    std::string back_action;              // action used by ScreenManager::back()
    std::vector<ControlDef> controls;
    std::string evidence;                 // docs/state_machine references (confirmed)
    std::string incompleteness;           // non-empty when the layout/flow has a known gap
    std::vector<std::string> tags;
};

const std::vector<ScreenDef>& screen_defs();
const ScreenDef* find_screen_def(const std::string& id);

// Specs for every r13 screen layout, control and extra layout text binding.
// resolve_bindings() prepends automatic x07 group/package coverage specs.
std::vector<BindingSpec> screen_binding_specs();

// If `specs` is null, resolves x07 group coverage + screen_binding_specs().
BindingReport resolve_bindings(const X07Bundle& bundle, const LocalizationStore* localization,
                               const std::string& language = "en",
                               const std::vector<BindingSpec>* specs = nullptr);

// ---------------------------------------------------------------------------
// Unknown / unresolved items register
// ---------------------------------------------------------------------------

struct UnknownItem {
    std::string id;
    std::string area;       // navigation | layout | binding | flow | text | policy
    std::string description;
    std::string evidence;
    std::string next_step;
};

const std::vector<UnknownItem>& known_unknown_items();
std::string unknown_items_json(const std::vector<UnknownItem>& items = known_unknown_items());

}  // namespace dg::ui::screens

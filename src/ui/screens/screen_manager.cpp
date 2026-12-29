#include "ui/screens/screen_manager.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <iomanip>
#include <locale>
#include <sstream>
#include <utility>

namespace dg::ui::screens {

namespace {

std::string join_path(const std::string& a, const std::string& b)
{
    if (a.empty()) {
        return b;
    }
    if (b.empty()) {
        return a;
    }
    const char last = a.back();
    if (last == '/' || last == '\\') {
        return a + b;
    }
    return a + "/" + b;
}

std::string bool_text(bool v)
{
    return v ? "true" : "false";
}

std::string format_number(double v)
{
    if (!std::isfinite(v)) {
        return "0";
    }
    if (std::fabs(v) < 1e15 && std::fabs(v - static_cast<double>(std::llround(v))) < 1e-9) {
        return std::to_string(static_cast<long long>(std::llround(v)));
    }
    std::ostringstream os;
    os.imbue(std::locale::classic());
    os << std::setprecision(12) << v;
    return os.str();
}

std::string state_value_json(const StateValue& v)
{
    switch (v.type) {
        case StateValue::Type::Bool: return bool_text(v.bool_value);
        case StateValue::Type::Number: return format_number(v.number_value);
        case StateValue::Type::String: return json_quote(v.string_value);
        case StateValue::Type::Null:
        default: return "null";
    }
}

std::string state_value_text(const StateValue& v)
{
    switch (v.type) {
        case StateValue::Type::Bool: return bool_text(v.bool_value);
        case StateValue::Type::Number: return format_number(v.number_value);
        case StateValue::Type::String: return v.string_value;
        case StateValue::Type::Null:
        default: return "null";
    }
}

uint64_t fnv1a64_bytes(const std::string& bytes)
{
    uint64_t hash = 14695981039346656037ULL;
    for (std::size_t i = 0; i < bytes.size(); ++i) {
        hash ^= static_cast<unsigned char>(bytes[i]);
        hash *= 1099511628211ULL;
    }
    return hash;
}

std::string hex64(uint64_t value)
{
    char buf[32];
    std::snprintf(buf, sizeof(buf), "%016llx", static_cast<unsigned long long>(value));
    return std::string(buf);
}

std::string runtime_focus_path(const ScreenRuntime* rt)
{
    if (!rt || rt->focused() < 0) {
        return {};
    }
    const ScreenModel& model = rt->model();
    if (static_cast<std::size_t>(rt->focused()) >= model.nodes.size()) {
        return {};
    }
    return model.nodes[static_cast<std::size_t>(rt->focused())].path;
}

bool path_has_widget_suffix(const std::string& path, const std::string& widget)
{
    if (widget.empty() || path.size() <= widget.size()) {
        return false;
    }
    if (path.compare(path.size() - widget.size(), widget.size(), widget) != 0) {
        return false;
    }
    return path[path.size() - widget.size() - 1] == '/';
}

struct LocalTarget {
    bool present = false;
    bool focusable = false;
    std::string path;
};

// Maps an x07/widget path onto the instantiated r06 model. Outer UserWidget
// wrappers in the extracted model are usually not focusable themselves; their
// expanded inner Button/NavButton child is. Prefer an effectively focusable
// node (can_focus == true), then a focusable-but-currently-hidden node, then
// the exact widget.
LocalTarget lookup_target_in_runtime(const ScreenRuntime& rt, const std::string& widget)
{
    LocalTarget out;
    if (!rt.ready() || widget.empty()) {
        return out;
    }
    const ScreenModel& model = rt.model();
    const int exact = model.find_node(widget);
    if (exact >= 0 && rt.can_focus(exact)) {
        out.present = true;
        out.focusable = true;
        out.path = model.nodes[static_cast<std::size_t>(exact)].path;
        return out;
    }

    const std::string prefix = widget + "/";
    int hidden_focusable = -1;
    int exact_or_suffix = exact;
    for (int i = 0; i < rt.node_count(); ++i) {
        const WidgetNode& node = model.nodes[static_cast<std::size_t>(i)];
        bool in_subtree = false;
        if (exact >= 0) {
            in_subtree = node.path.size() > prefix.size() &&
                         node.path.compare(0, prefix.size(), prefix) == 0;
        } else {
            in_subtree = path_has_widget_suffix(node.path, widget);
            if (in_subtree && exact_or_suffix < 0) {
                exact_or_suffix = i;
            }
        }
        if (!in_subtree || !node.focusable) {
            continue;
        }
        if (rt.can_focus(i)) {
            out.present = true;
            out.focusable = true;
            out.path = node.path;
            return out;
        }
        if (hidden_focusable < 0) {
            hidden_focusable = i;
        }
    }

    if (exact >= 0) {
        out.present = true;
        out.focusable = false;
        out.path = hidden_focusable >= 0
                       ? model.nodes[static_cast<std::size_t>(hidden_focusable)].path
                       : model.nodes[static_cast<std::size_t>(exact)].path;
        return out;
    }
    if (exact_or_suffix >= 0) {
        out.present = true;
        out.focusable = false;
        out.path = hidden_focusable >= 0
                       ? model.nodes[static_cast<std::size_t>(hidden_focusable)].path
                       : model.nodes[static_cast<std::size_t>(exact_or_suffix)].path;
    }
    return out;
}

}  // namespace

struct ScreenManager::ScreenInstance {
    std::string id;
    const ScreenDef* def = nullptr;
    std::string runtime_asset;
    bool layout_loaded = false;
    std::string layout_error;
    std::vector<std::unique_ptr<ScreenRuntime>> runtimes;
    std::vector<std::string> runtime_assets;
    std::vector<bool> runtime_loaded;
    std::vector<std::string> runtime_errors;
    std::string focused_action;
};

ScreenManager::ScreenManager() = default;
ScreenManager::~ScreenManager() = default;

bool ScreenManager::can_use_active() const
{
    return ready_ && !stack_.empty() && stack_.back() != nullptr;
}

ScreenManager::ScreenInstance* ScreenManager::active_instance()
{
    return stack_.empty() ? nullptr : stack_.back().get();
}

const ScreenManager::ScreenInstance* ScreenManager::active_instance() const
{
    return stack_.empty() ? nullptr : stack_.back().get();
}

ScreenManager::ScreenInstance* ScreenManager::find_instance(const std::string& id)
{
    for (auto it = stack_.rbegin(); it != stack_.rend(); ++it) {
        if (*it && (*it)->id == id) {
            return it->get();
        }
    }
    return nullptr;
}

const ScreenManager::ScreenInstance* ScreenManager::find_instance(const std::string& id) const
{
    for (auto it = stack_.rbegin(); it != stack_.rend(); ++it) {
        if (*it && (*it)->id == id) {
            return it->get();
        }
    }
    return nullptr;
}

// ---------------------------------------------------------------------------
// Initialization / lifecycle
// ---------------------------------------------------------------------------

bool ScreenManager::initialize(const std::string& repo_root, const ScreenManagerOptions& options,
                               std::string* error)
{
    ready_ = false;
    repo_root_ = repo_root;
    options_ = options;
    catalog_.reset();
    x07_.reset();
    bindings_ = BindingReport{};
    reset();

    if (repo_root_.empty()) {
        if (error) {
            *error = "repo_root is empty";
        }
        return false;
    }

    catalog_ = std::make_unique<WidgetCatalog>();
    std::string err;
    if (!catalog_->load_repo(repo_root_, &err)) {
        if (error) {
            *error = "catalog: " + (err.empty() ? std::string("load_repo failed") : err);
        }
        catalog_.reset();
        return false;
    }

    // load_repo loads the UI and System tables; the Trick table supplies the
    // SYS_00TRK_00_0x rank labels referenced by WB_TrickList.
    std::string loc_err;
    catalog_->load_text_tables(join_path(repo_root_, "analysis/gameplay/extracted/text"),
                               {"UI", "System", "Trick"}, &loc_err);
    if (catalog_->localization().entry_count("UI") == 0 ||
        catalog_->localization().entry_count("System") == 0 ||
        catalog_->localization().entry_count("Trick") == 0) {
        if (error) {
            *error = "localization: missing required UI/System/Trick table";
            if (!loc_err.empty()) {
                *error += " (" + loc_err + ")";
            }
        }
        catalog_.reset();
        return false;
    }

    x07_ = std::make_unique<X07Bundle>();
    const std::string bundle_path =
        options_.x07_bundle_path.empty()
            ? join_path(repo_root_, "analysis/ui/runtime/ui_layouts_bundle.json")
            : options_.x07_bundle_path;
    if (!x07_->load_file(bundle_path, &err)) {
        if (error) {
            *error = "x07 bundle: " + (err.empty() ? bundle_path : err);
        }
        x07_.reset();
        catalog_.reset();
        return false;
    }

    bindings_ = resolve_bindings(*x07_, &catalog_->localization(), options_.language);
    if (bindings_.unresolved > 0) {
        std::string first = "unknown";
        std::string first_detail;
        if (const ResolvedBinding* f = bindings_.failures().empty() ? nullptr : bindings_.failures().front()) {
            first = f->spec.id.empty() ? first : f->spec.id;
            first_detail = std::string(to_string(f->status)) + ": " + f->detail;
        }
        if (error) {
            *error = "bindings: " + std::to_string(bindings_.unresolved) +
                     " unresolved (first: " + first + " [" + first_detail + "])";
        }
        x07_.reset();
        catalog_.reset();
        return false;
    }

    ready_ = true;
    start();
    return true;
}

void ScreenManager::reset()
{
    stack_.clear();
    stack_ids_.clear();
    state_.clear();
    trace_.clear();
    stats_ = ScreenManagerStats{};
    next_trace_seq_ = 1;
    quit_requested_ = false;
    confirm_context_.clear();
    confirm_message_key_.clear();
}

void ScreenManager::start()
{
    if (!ready_) {
        return;
    }
    reset();
    set_default_state();
    trace_entry("init", "", "start", "initialized",
                {{"language", options_.language},
                 {"screens", std::to_string(screen_defs().size())},
                 {"bindings_total", std::to_string(bindings_.total)},
                 {"bindings_resolved", std::to_string(bindings_.resolved)},
                 {"bindings_runtime_resolved", std::to_string(bindings_.runtime_resolved)},
                 {"bindings_unresolved", std::to_string(bindings_.unresolved)}});
    enter_internal("boot", true, "start");
}

std::string ScreenManager::active_screen_id() const
{
    return stack_ids_.empty() ? std::string() : stack_ids_.back();
}

const ScreenDef* ScreenManager::active_screen_def() const
{
    const ScreenInstance* inst = active_instance();
    return inst ? inst->def : nullptr;
}

const ScreenRuntime* ScreenManager::active_runtime() const
{
    const ScreenInstance* inst = active_instance();
    if (!inst || inst->runtimes.empty()) {
        return nullptr;
    }
    return inst->runtimes.front().get();
}

ScreenRuntime* ScreenManager::active_runtime()
{
    ScreenInstance* inst = active_instance();
    if (!inst || inst->runtimes.empty()) {
        return nullptr;
    }
    return inst->runtimes.front().get();
}

bool ScreenManager::layout_loaded() const
{
    const ScreenInstance* inst = active_instance();
    return inst ? inst->layout_loaded : false;
}

const std::string& ScreenManager::layout_load_error() const
{
    static const std::string kEmpty;
    const ScreenInstance* inst = active_instance();
    return inst ? inst->layout_error : kEmpty;
}

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------

void ScreenManager::set_default_state()
{
    state_.clear();
    const auto setb = [this](const char* key, bool value) {
        state_[key] = StateValue::make_bool(value);
    };
    const auto setn = [this](const char* key, double value) {
        state_[key] = StateValue::make_number(value);
    };
    const auto sets = [this](const char* key, const char* value) {
        state_[key] = StateValue::make_string(value);
    };

    setb("has_save", false);
    setb("has_challenge_save", false);
    setb("challenge_unlocked", false);
    sets("difficulty", "normal");
    setb("difficulty_selected", true);  // policy: Card_Normal preselected
    sets("selected_difficulty", "normal");
    sets("settings_page", "basic");
    setb("settings_applied", false);
    sets("choice_left_label", "");
    sets("choice_right_label", "");
    sets("choice_option_label", "");
    sets("choice_context", "challenge_choice");
    sets("choice_outcome", "");
    setb("game_over_choice", false);
    setn("tips_page", 0);
    setn("tips_page_count", 2);
    setb("comic_skip_armed", false);
    setn("credits_scroll", 0);
    sets("current_level", "");
    sets("last_level_options", "");
    sets("last_level_entry", "");
    sets("challenge_map_options", "");
    sets("retry_open_level_options", "");
    setn("ending_id", 0);
    sets("ending_name", "");
    setb("language_confirmed", false);
    setb("blocks_game_menu", false);
    setb("in_game", false);
    sets("last_external_url_action", "");

    const ScreenDef* settings = find_screen_def("settings");
    if (settings) {
        for (const ControlDef& c : settings->controls) {
            if (c.action.rfind("row_", 0) == 0) {
                state_["setting." + c.action] = StateValue::make_number(0);
            }
        }
    }
}

void ScreenManager::set_state_silent(const std::string& name, const StateValue& value)
{
    state_[name] = value;
}

void ScreenManager::set_state_logged(const std::string& name, const StateValue& value)
{
    state_[name] = value;
    if (ScreenInstance* inst = active_instance()) {
        for (auto& rt : inst->runtimes) {
            if (rt) {
                rt->set_state(name, value);
            }
        }
    }
    const std::string detail = state_value_text(value);
    trace_entry("state", active_screen_id(), name, detail, {{"value", detail}});
}

void ScreenManager::set_state(const std::string& name, const StateValue& value)
{
    set_state_logged(name, value);
    if (ScreenInstance* inst = active_instance()) {
        apply_runtime_overrides(*inst);
        refresh_focus(*inst, false);
    }
}

StateValue ScreenManager::state(const std::string& name) const
{
    const auto it = state_.find(name);
    return it == state_.end() ? StateValue::make_null() : it->second;
}

bool ScreenManager::state_bool(const std::string& name, bool fallback) const
{
    const auto it = state_.find(name);
    if (it == state_.end() || it->second.is_null()) {
        return fallback;
    }
    const StateValue& v = it->second;
    if (v.type == StateValue::Type::Bool) {
        return v.bool_value;
    }
    if (v.type == StateValue::Type::Number) {
        return v.number_value != 0.0;
    }
    if (v.type == StateValue::Type::String) {
        return !v.string_value.empty() && v.string_value != "false" && v.string_value != "0";
    }
    return fallback;
}

std::string ScreenManager::state_string(const std::string& name, const std::string& fallback) const
{
    const auto it = state_.find(name);
    if (it == state_.end() || it->second.is_null()) {
        return fallback;
    }
    const StateValue& v = it->second;
    if (v.type == StateValue::Type::String) {
        return v.string_value;
    }
    if (v.type == StateValue::Type::Bool) {
        return bool_text(v.bool_value);
    }
    if (v.type == StateValue::Type::Number) {
        return format_number(v.number_value);
    }
    return fallback;
}

int ScreenManager::state_number_int(const std::string& name, int fallback) const
{
    const auto it = state_.find(name);
    if (it == state_.end() || it->second.is_null()) {
        return fallback;
    }
    const StateValue& v = it->second;
    if (v.type == StateValue::Type::Number) {
        return static_cast<int>(std::llround(v.number_value));
    }
    if (v.type == StateValue::Type::Bool) {
        return v.bool_value ? 1 : 0;
    }
    return fallback;
}

// ---------------------------------------------------------------------------
// Label / binding helpers
// ---------------------------------------------------------------------------

std::string ScreenManager::resolve_localized_key(const std::string& table,
                                                  const std::string& key) const
{
    if (key.empty() || !catalog_) {
        return {};
    }
    std::vector<std::string> candidates;
    const auto add = [&candidates](const std::string& raw) {
        if (raw.empty()) {
            return;
        }
        const std::string normalized = LocalizationStore::normalize_table(raw);
        if (normalized.empty()) {
            return;
        }
        if (std::find(candidates.begin(), candidates.end(), normalized) == candidates.end()) {
            candidates.push_back(normalized);
        }
    };
    add(table);
    add("UI");
    add("System");
    add("Trick");
    for (const std::string& t : candidates) {
        const std::string value = catalog_->localization().resolve(t, key, options_.language);
        if (!value.empty()) {
            return value;
        }
    }
    return {};
}

std::string ScreenManager::resolve_x07_text_ref(const X07TextRef& ref) const
{
    const bool is_string_table =
        ref.kind == "string_table" || ref.kind == "string_table_key" || !ref.table.empty();
    if (is_string_table && !ref.key.empty()) {
        const std::string table = ref.table.empty() ? ref.source_table : ref.table;
        const std::string value = resolve_localized_key(table, ref.key);
        if (!value.empty()) {
            return value;
        }
    }
    if (ref.kind == "literal" || ref.kind == "culture_invariant") {
        if (!ref.text.empty()) {
            return ref.text;
        }
        if (!ref.source_string.empty()) {
            return ref.source_string;
        }
        if (!ref.localized_string.empty()) {
            return ref.localized_string;
        }
        if (!ref.culture_invariant_string.empty()) {
            return ref.culture_invariant_string;
        }
        return ref.key;
    }
    if (!ref.localized_string.empty()) {
        return ref.localized_string;
    }
    if (!ref.text.empty()) {
        return ref.text;
    }
    if (!ref.source_string.empty()) {
        return ref.source_string;
    }
    if (!ref.culture_invariant_string.empty()) {
        return ref.culture_invariant_string;
    }
    return ref.key;
}

std::string ScreenManager::resolve_x07_text(const std::string& package,
                                             const std::string& location) const
{
    if (!x07_ || package.empty() || location.empty()) {
        return {};
    }
    const X07Package* pkg = x07_->find_package(package);
    if (!pkg) {
        return {};
    }
    const X07TextRef* ref = pkg->find_text(location);
    if (!ref) {
        return {};
    }
    return resolve_x07_text_ref(*ref);
}

std::string ScreenManager::resolve_key_anywhere(const std::string& key,
                                                 const std::string& table_hint) const
{
    if (key.empty()) {
        return {};
    }
    const std::string loc = resolve_localized_key(table_hint, key);
    if (!loc.empty()) {
        return loc;
    }
    if (x07_) {
        std::string table_out;
        if (const X07TextRef* ref = x07_->find_text_key_any(key, &table_out)) {
            const std::string value = resolve_x07_text_ref(*ref);
            if (!value.empty()) {
                return value;
            }
        }
    }
    return {};
}

ScreenManager::LabelInfo ScreenManager::resolve_control_label(const ScreenInstance& inst,
                                                               const ControlDef& def) const
{
    LabelInfo out;
    if (def.label_mode == "key") {
        out.key = def.label_key;
        std::string matched_table;
        if (catalog_) {
            std::vector<std::string> tables;
            if (!def.label_table.empty()) {
                tables.push_back(LocalizationStore::normalize_table(def.label_table));
            }
            for (const char* t : {"UI", "System", "Trick"}) {
                if (std::find(tables.begin(), tables.end(), t) == tables.end()) {
                    tables.push_back(t);
                }
            }
            for (const std::string& t : tables) {
                if (catalog_->localization().has_key(t, def.label_key)) {
                    matched_table = t;
                    out.text = catalog_->localization().resolve(t, def.label_key, options_.language);
                    break;
                }
            }
        }
        if (out.text.empty()) {
            out.text = resolve_localized_key(def.label_table, def.label_key);
        }
        if (!out.text.empty()) {
            out.source = "localization:" +
                         (matched_table.empty()
                              ? std::string("auto")
                              : matched_table);
        } else {
            out.source = "unresolved";
        }
        return out;
    }
    if (def.label_mode == "runtime_key") {
        const std::string table = def.label_table.empty() ? std::string("UI") : def.label_table;
        out.key = def.label_key;
        out.text = resolve_localized_key(table, def.label_key);
        if (out.text.empty()) {
            out.text = resolve_key_anywhere(def.label_key, table);
        }
        out.source = "runtime_text:" + LocalizationStore::normalize_table(table);
        return out;
    }
    if (def.label_mode == "literal") {
        out.text = def.label_literal;
        out.source = "literal";
        return out;
    }
    if (def.label_mode == "runtime_var") {
        out.key = def.label_var;
        const std::string value = state_string(def.label_var, "");
        if (!value.empty()) {
            out.text = value;
            out.source = "state:" + def.label_var;
            return out;
        }
        const std::string package = def.label_package.empty() ? def.package : def.label_package;
        const std::string fallback = resolve_x07_text(package, def.label_fallback_location);
        if (!fallback.empty()) {
            out.text = fallback;
            out.source = "x07:" + def.label_fallback_location;
            return out;
        }
        out.text = def.label_literal;
        out.source = def.label_literal.empty() ? "unresolved" : "literal";
        return out;
    }
    if (def.label_mode == "choice_option") {
        out.key = "choice_option_label";
        const std::string value = state_string("choice_option_label", "");
        if (!value.empty()) {
            out.text = value;
            out.source = "state:choice_option_label";
        } else {
            out.text = "Challenge Continue";  // policy fallback (GetChallengeContinueLabel unresolved)
            out.source = "policy:challenge_continue";
        }
        return out;
    }
    (void)inst;
    return out;
}

// ---------------------------------------------------------------------------
// Guards / visibility / runtime targets
// ---------------------------------------------------------------------------

bool ScreenManager::control_visible(const ControlDef& def) const
{
    if (def.visibility.empty()) {
        return true;
    }
    if (def.visibility == "challenge_unlocked") {
        return state_bool("challenge_unlocked", false);
    }
    if (def.visibility == "game_over_choice") {
        return state_bool("game_over_choice", false);
    }
    if (def.visibility == "page") {
        return state_string("settings_page", "basic") == def.page;
    }
    return true;
}

bool ScreenManager::control_enabled(const ControlDef& def) const
{
    if (def.guard.empty()) {
        return true;
    }
    if (def.guard == "has_save") {
        return state_bool("has_save", false);
    }
    if (def.guard == "challenge_unlocked") {
        return state_bool("challenge_unlocked", false);
    }
    if (def.guard == "difficulty_selected") {
        return state_bool("difficulty_selected", false);
    }
    return true;
}

ScreenManager::RuntimeTarget ScreenManager::runtime_target_for(const ScreenInstance& inst,
                                                               const std::string& package,
                                                               const std::string& widget) const
{
    RuntimeTarget out;
    if (widget.empty()) {
        return out;
    }
    int preferred = -1;
    for (std::size_t i = 0; i < inst.runtime_assets.size(); ++i) {
        if (inst.runtime_assets[i] == package) {
            preferred = static_cast<int>(i);
            break;
        }
    }
    const auto try_index = [&](int i) -> bool {
        if (i < 0 || static_cast<std::size_t>(i) >= inst.runtimes.size() || !inst.runtimes[i]) {
            return false;
        }
        const LocalTarget local = lookup_target_in_runtime(*inst.runtimes[i], widget);
        if (!local.present) {
            return false;
        }
        out.present = true;
        out.focusable = local.focusable;
        out.runtime_index = i;
        out.path = local.path;
        return true;
    };
    if (try_index(preferred)) {
        return out;
    }
    for (std::size_t i = 0; i < inst.runtimes.size(); ++i) {
        if (static_cast<int>(i) == preferred) {
            continue;
        }
        if (try_index(static_cast<int>(i))) {
            return out;
        }
    }
    return out;
}

std::vector<ScreenControlView> ScreenManager::build_controls(const ScreenInstance& inst) const
{
    std::vector<ScreenControlView> views;
    if (!inst.def) {
        return views;
    }
    views.reserve(inst.def->controls.size());
    for (const ControlDef& def : inst.def->controls) {
        ScreenControlView v;
        v.action = def.action;
        v.package = def.package;
        v.widget = def.widget;
        v.note = def.note;
        v.visible = control_visible(def);
        v.enabled = control_enabled(def);
        v.focusable = def.focusable && v.visible && v.enabled;
        v.default_focus = def.default_focus;
        const LabelInfo label = resolve_control_label(inst, def);
        v.label = label.text;
        v.label_source = label.source;
        v.label_key = label.key;
        const RuntimeTarget target = runtime_target_for(inst, def.package, def.widget);
        v.runtime_target_present = target.present;
        v.runtime_target = target.path;
        // Policy-hidden logical controls (e.g. game_over choice overlay until
        // revealed) are not considered runtime-focusable even if an auxiliary
        // runtime happens to hold the extracted widget.
        v.runtime_focusable = target.focusable && v.visible;
        v.focused = false;
        views.push_back(std::move(v));
    }
    for (ScreenControlView& v : views) {
        if (v.action == inst.focused_action && v.visible && v.enabled && v.focusable) {
            v.focused = true;
            break;
        }
    }
    return views;
}

std::vector<ScreenControlView> ScreenManager::active_controls() const
{
    const ScreenInstance* inst = active_instance();
    return inst ? build_controls(*inst) : std::vector<ScreenControlView>{};
}

bool ScreenManager::find_control(const std::string& action, ScreenControlView* out) const
{
    const std::vector<ScreenControlView> views = active_controls();
    for (const ScreenControlView& v : views) {
        if (v.action == action) {
            if (out) {
                *out = v;
            }
            return true;
        }
    }
    return false;
}

void ScreenManager::sync_runtime_focus(ScreenInstance& inst, const ScreenControlView* focused)
{
    for (auto& rt : inst.runtimes) {
        if (rt) {
            rt->clear_focus();
        }
    }
    if (!focused || !focused->visible || !focused->enabled || !focused->runtime_target_present ||
        !focused->runtime_focusable || focused->runtime_target.empty()) {
        return;
    }
    for (auto& rt : inst.runtimes) {
        if (!rt) {
            continue;
        }
        const int idx = rt->find_node(focused->runtime_target);
        if (idx >= 0 && rt->can_focus(idx)) {
            rt->focus_node(idx);
            return;
        }
    }
}

void ScreenManager::apply_state_mirror(ScreenInstance& inst)
{
    for (auto& rt : inst.runtimes) {
        if (!rt) {
            continue;
        }
        for (const auto& kv : state_) {
            rt->set_state(kv.first, kv.second);
        }
    }
}

void ScreenManager::apply_runtime_overrides(ScreenInstance& inst)
{
    if (inst.runtimes.empty() || !inst.runtimes.front()) {
        return;
    }
    ScreenRuntime& primary = *inst.runtimes.front();
    if (inst.id == "settings") {
        const std::string page = state_string("settings_page", "basic");
        int index = 0;
        if (page == "sound") {
            index = 1;
        } else if (page == "language") {
            index = 2;
        }
        primary.set_switcher_index("Root/PanelOverlay/Content/UINavSwitcher", index);
    }
    if (inst.id == "settings_confirm") {
        const std::string message = confirm_message_text();
        if (!message.empty()) {
            primary.set_text("CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText", message);
        }
    }
    if (inst.id == "choice" || inst.id == "game_over") {
        const char* left_action = inst.id == "choice" ? "left" : "title_screen";
        const char* right_action = inst.id == "choice" ? "right" : "retry";
        std::string left;
        std::string right;
        if (inst.def) {
            for (const ControlDef& c : inst.def->controls) {
                if (c.action == left_action) {
                    left = resolve_control_label(inst, c).text;
                } else if (c.action == right_action) {
                    right = resolve_control_label(inst, c).text;
                }
            }
        }
        const char* left_path =
            "CanvasPanel_12/Root_Hand_Left/Root_Hand_Left_text/WidgetSwitcher_Text_Left/TextBox_Left";
        const char* right_path =
            "CanvasPanel_12/Root_Hand_Right/Root_Hand_text_Right/WidgetSwitcher_Text_Right/FitSize_Right/FitScale_Right/TextBox_Right";
        for (auto& rt : inst.runtimes) {
            if (!rt || !rt->ready()) {
                continue;
            }
            if (!left.empty()) {
                rt->set_text(left_path, left);
            }
            if (!right.empty()) {
                rt->set_text(right_path, right);
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Stack transitions
// ---------------------------------------------------------------------------

bool ScreenManager::enter_internal(const std::string& id, bool replace_stack,
                                   const std::string& reason)
{
    if (!ready_) {
        reject(id, "not_initialized", "ScreenManager is not initialized");
        return false;
    }
    const ScreenDef* def = find_screen_def(id);
    if (!def) {
        reject(id, "unknown_screen", "screen id is not in the r13 registry");
        return false;
    }

    auto inst = std::make_unique<ScreenInstance>();
    inst->id = id;
    inst->def = def;

    const LayoutRef* primary = nullptr;
    for (const LayoutRef& ref : def->layouts) {
        if (ref.primary) {
            primary = &ref;
            break;
        }
    }
    if (!primary && !def->layouts.empty()) {
        primary = &def->layouts.front();
    }
    if (!primary) {
        inst->layout_loaded = false;
        inst->layout_error = "screen def has no layout package";
    } else {
        inst->runtime_asset = primary->package;
        for (const LayoutRef& ref : def->layouts) {
            auto rt = std::make_unique<ScreenRuntime>();
            InstantiateOptions io;
            io.language = options_.language;
            io.expand_embedded = options_.expand_embedded;
            io.max_expand_depth = options_.max_expand_depth;
            io.max_nodes = options_.max_nodes;
            std::string load_err;
            const bool ok = rt->load_extracted(*catalog_, ref.package, io, &load_err);
            if (ok) {
                rt->set_viewport(options_.viewport_width, options_.viewport_height);
            } else if (load_err.empty()) {
                load_err = "load_extracted failed";
            }
            if (&ref == primary) {
                inst->layout_loaded = ok;
                inst->layout_error = load_err;
            }
            inst->runtimes.push_back(std::move(rt));
            inst->runtime_assets.push_back(ref.package);
            inst->runtime_loaded.push_back(ok);
            inst->runtime_errors.push_back(load_err);
        }
    }

    if (replace_stack) {
        clear_stack_internal(reason);
    }
    stack_.push_back(std::move(inst));
    stack_ids_.push_back(id);
    ++stats_.enters;

    ScreenInstance& active = *stack_.back();
    std::map<std::string, std::string> fields;
    fields["asset"] = active.runtime_asset;
    fields["stack_size"] = std::to_string(stack_.size());
    fields["layer"] = def->layer;
    fields["layout_loaded"] = bool_text(active.layout_loaded);
    if (!active.layout_error.empty()) {
        fields["layout_error"] = active.layout_error;
    }
    trace_entry("enter", id, "enter", reason, fields);

    prepare_enter(active);
    refresh_focus(active, true, "enter");
    return true;
}

bool ScreenManager::pop_internal(const std::string& reason)
{
    if (stack_.empty()) {
        reject("pop", "empty_stack", reason);
        return false;
    }
    ScreenInstance* leaving = stack_.back().get();
    const std::string id = leaving->id;
    prepare_leave(*leaving);
    stack_.pop_back();
    stack_ids_.pop_back();
    ++stats_.leaves;
    trace_entry("leave", id, "leave", reason, {{"stack_size", std::to_string(stack_.size())}});
    if (!stack_.empty()) {
        refresh_focus(*stack_.back(), true, "resume");
    }
    return true;
}

void ScreenManager::clear_stack_internal(const std::string& reason)
{
    while (!stack_.empty()) {
        ScreenInstance* leaving = stack_.back().get();
        const std::string id = leaving->id;
        prepare_leave(*leaving);
        stack_.pop_back();
        stack_ids_.pop_back();
        ++stats_.leaves;
        trace_entry("leave", id, "leave", reason, {{"stack_size", std::to_string(stack_.size())}});
    }
}

void ScreenManager::prepare_enter(ScreenInstance& inst)
{
    if (inst.id == "difficulty_select") {
        // Policy: Card_Normal is preselected whenever the dialog opens.
        set_state_silent("difficulty", StateValue::make_string("normal"));
        set_state_silent("selected_difficulty", StateValue::make_string("normal"));
        set_state_silent("difficulty_selected", StateValue::make_bool(true));
    }
    apply_state_mirror(inst);
    apply_runtime_overrides(inst);
}

void ScreenManager::prepare_leave(ScreenInstance& inst)
{
    for (auto& rt : inst.runtimes) {
        if (rt) {
            rt->clear_focus();
        }
    }
    inst.focused_action.clear();
}

void ScreenManager::refresh_focus(ScreenInstance& inst, bool trace_focus,
                                  const std::string& detail)
{
    const std::vector<ScreenControlView> views = build_controls(inst);
    const std::string old = inst.focused_action;
    std::string next;
    for (const ScreenControlView& v : views) {
        if (v.action == old && v.visible && v.enabled && v.focusable) {
            next = old;
            break;
        }
    }
    if (next.empty()) {
        for (const ScreenControlView& v : views) {
            if (v.default_focus && v.visible && v.enabled && v.focusable) {
                next = v.action;
                break;
            }
        }
    }
    if (next.empty()) {
        for (const ScreenControlView& v : views) {
            if (v.visible && v.enabled && v.focusable) {
                next = v.action;
                break;
            }
        }
    }
    inst.focused_action = next;

    const ScreenControlView* focused = nullptr;
    for (const ScreenControlView& v : views) {
        if (v.action == next && v.visible && v.enabled && v.focusable) {
            focused = &v;
            break;
        }
    }
    sync_runtime_focus(inst, focused);

    if (!next.empty() && (trace_focus || next != old)) {
        trace_entry("focus", inst.id, next, detail.empty() ? std::string("focus") : detail);
    }
}

bool ScreenManager::focus_action_internal(const std::string& action, const std::string& detail,
                                          bool trace_focus)
{
    ScreenInstance* inst = active_instance();
    if (!can_use_active() || !inst) {
        reject(action, "no_active_screen", "focus requires an active screen");
        return false;
    }
    const std::vector<ScreenControlView> views = build_controls(*inst);
    const ScreenControlView* found = nullptr;
    for (const ScreenControlView& v : views) {
        if (v.action == action) {
            found = &v;
            break;
        }
    }
    if (!found) {
        reject(action, "unknown_control", "control action not found on " + inst->id);
        return false;
    }
    if (!found->visible) {
        reject(action, "hidden_control", "control is hidden by visibility policy");
        return false;
    }
    if (!found->enabled) {
        reject(action, "disabled_control", "control is disabled by guard");
        return false;
    }
    if (!found->focusable) {
        reject(action, "not_focusable", "control is not focusable");
        return false;
    }
    inst->focused_action = action;
    sync_runtime_focus(*inst, found);
    if (trace_focus) {
        trace_entry("focus", inst->id, action, detail.empty() ? std::string("focus") : detail);
    }
    return true;
}

bool ScreenManager::move_focus_logical(bool forward, const std::string& detail)
{
    ScreenInstance* inst = active_instance();
    if (!can_use_active() || !inst) {
        reject("focus", "no_active_screen", "focus navigation requires an active screen");
        return false;
    }
    const std::vector<ScreenControlView> views = build_controls(*inst);
    std::vector<const ScreenControlView*> eligible;
    for (const ScreenControlView& v : views) {
        if (v.visible && v.enabled && v.focusable) {
            eligible.push_back(&v);
        }
    }
    if (eligible.empty()) {
        reject(detail, "no_focusable_controls", "screen " + inst->id + " has no focusable controls");
        return false;
    }
    int current = -1;
    for (std::size_t i = 0; i < eligible.size(); ++i) {
        if (eligible[i]->action == inst->focused_action) {
            current = static_cast<int>(i);
            break;
        }
    }
    int target = 0;
    if (current < 0) {
        target = forward ? 0 : static_cast<int>(eligible.size()) - 1;
    } else if (forward) {
        target = (current + 1) % static_cast<int>(eligible.size());
    } else {
        target = (current - 1 + static_cast<int>(eligible.size())) %
                 static_cast<int>(eligible.size());
    }
    const ScreenControlView* chosen = eligible[static_cast<std::size_t>(target)];
    inst->focused_action = chosen->action;
    sync_runtime_focus(*inst, chosen);
    trace_entry("focus", inst->id, chosen->action, detail,
                {{"wrap", "true"}, {"rule", "declaration_order"}});
    return true;
}

// ---------------------------------------------------------------------------
// Public stack / focus / activation API
// ---------------------------------------------------------------------------

bool ScreenManager::open_screen(const std::string& id)
{
    return enter_internal(id, false, "open");
}

bool ScreenManager::replace_root(const std::string& id, const std::string& reason)
{
    return enter_internal(id, true, reason);
}

bool ScreenManager::leave_screen(const std::string& reason)
{
    return pop_internal(reason);
}

bool ScreenManager::focus_next()
{
    return move_focus_logical(true, "next");
}

bool ScreenManager::focus_prev()
{
    return move_focus_logical(false, "prev");
}

bool ScreenManager::focus_up()
{
    return move_focus_logical(false, "up");
}

bool ScreenManager::focus_down()
{
    return move_focus_logical(true, "down");
}

bool ScreenManager::focus_left()
{
    return move_focus_logical(false, "left");
}

bool ScreenManager::focus_right()
{
    return move_focus_logical(true, "right");
}

bool ScreenManager::focus_control(const std::string& action)
{
    return focus_action_internal(action, "focus_control", true);
}

std::string ScreenManager::focused_action() const
{
    const ScreenInstance* inst = active_instance();
    return inst ? inst->focused_action : std::string();
}

std::string ScreenManager::confirm_message_key() const
{
    return confirm_message_key_;
}

std::string ScreenManager::confirm_message_text() const
{
    if (confirm_message_key_.empty()) {
        return {};
    }
    return resolve_key_anywhere(confirm_message_key_, "UI");
}

void ScreenManager::push_confirm(const std::string& context, const std::string& message_key)
{
    confirm_context_ = context;
    confirm_message_key_ = message_key;
    if (!enter_internal("settings_confirm", false, "confirm:" + context)) {
        confirm_context_.clear();
        confirm_message_key_.clear();
    }
}

bool ScreenManager::activate(const std::string& action)
{
    ScreenInstance* inst = active_instance();
    if (!can_use_active() || !inst) {
        reject(action, "no_active_screen", "activation requires an active screen");
        return false;
    }
    if (!inst->def || !inst->def->interactive) {
        reject(action, "screen_not_interactive",
               "screen " + inst->id + " is declared non-interactive");
        return false;
    }
    const std::vector<ScreenControlView> views = build_controls(*inst);
    const ScreenControlView* found = nullptr;
    for (const ScreenControlView& v : views) {
        if (v.action == action) {
            found = &v;
            break;
        }
    }
    if (!found) {
        reject(action, "unknown_control", "control action not found on " + inst->id);
        return false;
    }
    if (!found->visible) {
        reject(action, "hidden_control", "control is hidden by visibility policy");
        return false;
    }
    if (!found->enabled) {
        reject(action, "disabled_control", "control is disabled by guard");
        return false;
    }
    const ScreenControlView control = *found;
    const std::string screen_before = inst->id;
    if (control.focusable) {
        inst->focused_action = control.action;
        sync_runtime_focus(*inst, &control);
    }
    trace_entry("action", screen_before, control.action, "activate");
    const bool ok = dispatch_action(*inst, control);
    if (ok) {
        ++stats_.actions;
    }
    return ok;
}

bool ScreenManager::activate_focused()
{
    ScreenInstance* inst = active_instance();
    if (!can_use_active() || !inst) {
        reject("activate_focused", "no_active_screen", "activation requires an active screen");
        return false;
    }
    if (inst->focused_action.empty()) {
        reject("activate_focused", "no_focus", "no logical control is focused");
        return false;
    }
    return activate(inst->focused_action);
}

bool ScreenManager::back()
{
    const ScreenDef* def = active_screen_def();
    if (!def) {
        reject("back", "no_active_screen", "back requires an active screen");
        return false;
    }
    if (def->back_action.empty()) {
        reject("back", "no_back_action", "screen " + def->id + " declares no back action");
        return false;
    }
    return activate(def->back_action);
}

// ---------------------------------------------------------------------------
// Flow handlers
// ---------------------------------------------------------------------------

bool ScreenManager::finish_title_new_game()
{
    if (state_bool("has_save", false)) {
        push_confirm("new_game", "SYS_05BTN_TTL_080");
        return true;
    }
    return enter_internal("difficulty_select", false, "title_new_game");
}

bool ScreenManager::begin_game_level(const std::string& options, const std::string& entry,
                                     const std::string& detail,
                                     const std::map<std::string, std::string>& extra)
{
    const std::string difficulty = state_string("difficulty", "normal");
    set_state_silent("current_level", StateValue::make_string("LV_Sandbox_MainGame"));
    set_state_silent("last_level_options", StateValue::make_string(options));
    set_state_silent("last_level_entry", StateValue::make_string(entry));
    set_state_silent("selected_difficulty", StateValue::make_string(difficulty));
    set_state_silent("blocks_game_menu", StateValue::make_bool(false));
    set_state_silent("game_over_choice", StateValue::make_bool(false));
    set_state_silent("comic_skip_armed", StateValue::make_bool(false));
    set_state_silent("tips_page", StateValue::make_number(0));
    set_state_silent("in_game", StateValue::make_bool(true));

    std::map<std::string, std::string> fields = extra;
    fields["level"] = "LV_Sandbox_MainGame";
    fields["options"] = options;
    fields["entry"] = entry;
    fields["difficulty"] = difficulty;
    trace_entry("event", active_screen_id(), "level_start", detail, fields);
    return enter_internal("main_hud", true, detail);
}

bool ScreenManager::dispatch_action(ScreenInstance& inst, const ScreenControlView& control)
{
    const std::string& a = control.action;
    const std::string& id = inst.id;

    if (id == "language_select") {
        if (a == "confirm") {
            set_state_logged("language_confirmed", StateValue::make_bool(true));
            if (stack_.size() > 1) {
                return pop_internal("language_confirmed");
            }
            return replace_root("title", "language_confirmed");
        }
    } else if (id == "title") {
        if (a == "new_game") {
            return finish_title_new_game();
        }
        if (a == "continue") {
            if (state_bool("has_challenge_save", false)) {
                set_state_silent("choice_context",
                                 StateValue::make_string("challenge_continue"));
                set_state_silent("choice_outcome", StateValue::make_string(""));
                return enter_internal("choice_simple", false,
                                      "title_continue_challenge_choice");
            }
            return begin_game_level("From=Continue?", "continue", "title_continue",
                                    {{"has_save", "true"}});
        }
        if (a == "challenge") {
            return begin_game_level(state_string("challenge_map_options", ""), "challenge",
                                    "title_challenge", {{"challenge_unlocked", "true"}});
        }
        if (a == "setting") {
            return enter_internal("settings", false, "title_setting");
        }
        if (a == "exit") {
            push_confirm("exit", "SYS_05BTN_TTL_090");
            return true;
        }
        if (a == "discord" || a == "twitter" || a == "issue" || a == "stream_guide") {
            set_state_silent("last_external_url_action", StateValue::make_string(a));
            trace_entry("event", id, a, "external_url_unresolved",
                        {{"unknown", "flow.social_urls_unresolved"}, {"url", "unresolved"}});
            return true;
        }
        if (a == "credits") {
            return enter_internal("credits", false, "title_credits");
        }
        if (a == "delete_save") {
            push_confirm("delete_save", "SYS_05BTN_TTL_071");
            return true;
        }
    } else if (id == "credits") {
        if (a == "back") {
            return pop_internal("credits_back");
        }
        if (a == "scroll_up") {
            const int current = state_number_int("credits_scroll", 0);
            const int next = current > 0 ? current - 1 : 0;
            set_state_logged("credits_scroll", StateValue::make_number(next));
            return true;
        }
        if (a == "scroll_down") {
            const int current = state_number_int("credits_scroll", 0);
            set_state_logged("credits_scroll", StateValue::make_number(current + 1));
            return true;
        }
    } else if (id == "difficulty_select") {
        if (a == "card_normal" || a == "card_hard") {
            const std::string value = a == "card_normal" ? "normal" : "hard";
            set_state_logged("difficulty", StateValue::make_string(value));
            set_state_logged("difficulty_selected", StateValue::make_bool(true));
            return true;
        }
        if (a == "yes") {
            return begin_game_level("From=NewGame?", "new_game", "difficulty_yes",
                                    {{"start_new_game_with_difficulty", "true"}});
        }
        if (a == "no") {
            return pop_internal("difficulty_cancelled");
        }
    } else if (id == "settings") {
        if (a == "tab_basic" || a == "tab_sound" || a == "tab_language") {
            const std::string page = a == "tab_basic"   ? "basic"
                                     : a == "tab_sound" ? "sound"
                                                        : "language";
            set_state_logged("settings_page", StateValue::make_string(page));
            apply_runtime_overrides(inst);
            refresh_focus(inst, false, "settings_page");
            return true;
        }
        if (a == "reset_defaults") {
            int rows = 0;
            if (inst.def) {
                for (const ControlDef& c : inst.def->controls) {
                    if (c.action.rfind("row_", 0) == 0) {
                        set_state_silent("setting." + c.action, StateValue::make_number(0));
                        ++rows;
                    }
                }
            }
            trace_entry("state", id, "reset_defaults", "0", {{"rows", std::to_string(rows)}});
            return true;
        }
        if (a.rfind("row_", 0) == 0) {
            const std::string key = "setting." + a;
            const int current = state_number_int(key, 0);
            const int next = current == 0 ? 1 : 0;
            set_state_logged(key, StateValue::make_number(next));
            return true;
        }
        if (a == "decide") {
            push_confirm("settings", "SYS_05BTN_SET_060");
            return true;
        }
        if (a == "back") {
            return pop_internal("settings_back");
        }
    } else if (id == "settings_confirm") {
        if (a == "yes") {
            const std::string context = confirm_context_;
            const std::string message_key = confirm_message_key_;
            if (context == "settings") {
                set_state_logged("settings_applied", StateValue::make_bool(true));
                pop_internal("settings_applied");
                if (active_screen_id() == "settings") {
                    pop_internal("settings_applied_close");
                }
                confirm_context_.clear();
                confirm_message_key_.clear();
                return true;
            }
            if (context == "new_game") {
                confirm_context_.clear();
                confirm_message_key_.clear();
                pop_internal("confirm_new_game");
                return enter_internal("difficulty_select", false, "confirm_new_game");
            }
            if (context == "exit") {
                quit_requested_ = true;
                trace_entry("quit", id, "yes", "quit_requested",
                            {{"context", context},
                             {"message_key", message_key},
                             {"verb", "QuitGame"}});
                pop_internal("quit_confirmed");
                confirm_context_.clear();
                confirm_message_key_.clear();
                return true;
            }
            if (context == "delete_save") {
                set_state_logged("has_save", StateValue::make_bool(false));
                set_state_silent("has_challenge_save", StateValue::make_bool(false));
                pop_internal("delete_save_confirmed");
                confirm_context_.clear();
                confirm_message_key_.clear();
                return true;
            }
            if (context == "game_menu_title") {
                pop_internal("confirm_game_menu_title");
                confirm_context_.clear();
                confirm_message_key_.clear();
                set_state_silent("in_game", StateValue::make_bool(false));
                set_state_silent("game_over_choice", StateValue::make_bool(false));
                return replace_root("title", "confirm_game_menu_title");
            }
            if (context == "game_menu_quit") {
                quit_requested_ = true;
                trace_entry("quit", id, "yes", "quit_requested",
                            {{"context", context},
                             {"message_key", message_key},
                             {"verb", "QuitGame"}});
                pop_internal("confirm_game_menu_quit");
                confirm_context_.clear();
                confirm_message_key_.clear();
                return true;
            }
            reject("yes", "unknown_confirm_context", "confirm context '" + context + "'");
            return false;
        }
        if (a == "no") {
            confirm_context_.clear();
            confirm_message_key_.clear();
            return pop_internal("confirm_rejected");
        }
    } else if (id == "main_hud") {
        if (a == "open_game_menu") {
            if (state_bool("blocks_game_menu", false)) {
                reject("open_game_menu", "game_menu_blocked",
                       "bBlocksGameMenu=true (DrawCard/Cheer)");
                return false;
            }
            return enter_internal("game_menu", false, "main_hud_open_game_menu");
        }
    } else if (id == "game_menu") {
        if (a == "trick_list") {
            return enter_internal("trick_list", false, "game_menu_trick_list");
        }
        if (a == "setting") {
            return enter_internal("settings", false, "game_menu_setting");
        }
        if (a == "title_button") {
            push_confirm("game_menu_title", "SYS_05BTN_MNU_040");
            return true;
        }
        if (a == "quit_button") {
            push_confirm("game_menu_quit", "SYS_05BTN_MNU_041");
            return true;
        }
        if (a == "back") {
            return pop_internal("game_menu_back");
        }
    } else if (id == "trick_list") {
        if (a == "back") {
            return pop_internal("trick_list_back");
        }
    } else if (id == "game_over") {
        if (a == "skip") {
            if (!state_bool("game_over_choice", false)) {
                set_state_logged("game_over_choice", StateValue::make_bool(true));
                refresh_focus(inst, true, "game_over_skip_reveal");
            } else {
                trace_entry("event", id, "skip", "choice_already_revealed");
                refresh_focus(inst, false);
            }
            return true;
        }
        if (a == "title_screen") {
            set_state_silent("game_over_choice", StateValue::make_bool(false));
            set_state_silent("in_game", StateValue::make_bool(false));
            trace_entry("event", id, "title_screen", "open_level",
                        {{"level", "Boot"}, {"options", "From=Menu?"}});
            return replace_root("title", "game_over.title_screen");
        }
        if (a == "retry") {
            const std::string options = state_string("retry_open_level_options", "");
            trace_entry("event", id, "retry", "reset_progress_and_reopen_level",
                        {{"reset_progress", "true"}, {"options", options}});
            return begin_game_level(options, "retry", "game_over.retry",
                                    {{"reset_progress", "true"}});
        }
    } else if (id == "choice") {
        if (a == "left" || a == "right") {
            set_state_logged("choice_outcome", StateValue::make_string(a));
            return pop_internal("choice_" + a);
        }
    } else if (id == "choice_simple") {
        if (a == "option") {
            const std::string context = state_string("choice_context", "challenge_choice");
            set_state_logged("choice_outcome", StateValue::make_string("option"));
            pop_internal("choice_simple_option");
            if (context == "challenge_continue") {
                return begin_game_level("From=Continue?", "continue", "choice_simple_option",
                                        {{"challenge_save", "true"}});
            }
            if (context == "challenge_choice") {
                return begin_game_level(state_string("challenge_map_options", ""), "challenge",
                                        "choice_simple_option",
                                        {{"challenge_choice", "true"}});
            }
            return true;
        }
        if (a == "new_game") {
            set_state_logged("choice_outcome", StateValue::make_string("new_game"));
            pop_internal("choice_simple_new_game");
            if (stack_.empty()) {
                enter_internal("title", true, "choice_simple_new_game");
            }
            return finish_title_new_game();
        }
    } else if (id == "tips") {
        if (a == "back") {
            return pop_internal("tips_back");
        }
        if (a == "prev_page" || a == "next_page") {
            int count = state_number_int("tips_page_count", 2);
            if (count < 1) {
                count = 1;
            }
            int page = state_number_int("tips_page", 0);
            page %= count;
            if (page < 0) {
                page += count;
            }
            page = a == "next_page" ? (page + 1) % count : (page - 1 + count) % count;
            set_state_logged("tips_page", StateValue::make_number(page));
            return true;
        }
    } else if (id == "comic") {
        if (a == "skip") {
            if (!state_bool("comic_skip_armed", false)) {
                set_state_logged("comic_skip_armed", StateValue::make_bool(true));
                trace_entry("event", id, "comic_skip_confirm",
                            resolve_key_anywhere("SYS_CONTINUE_EVE_SKIP_NORMAL", "UI"),
                            {{"message_key", "SYS_CONTINUE_EVE_SKIP_NORMAL"},
                             {"phase", "confirm"}});
                return true;
            }
            set_state_silent("comic_skip_armed", StateValue::make_bool(false));
            return handle_event("comic_finished");
        }
    }

    reject(a, "unhandled_action", "no flow handler for action on " + id);
    return false;
}

// ---------------------------------------------------------------------------
// Events
// ---------------------------------------------------------------------------

bool ScreenManager::handle_event(const std::string& name)
{
    if (!can_use_active()) {
        reject(name, "no_active_screen", "event requires an active screen");
        return false;
    }
    ScreenInstance* inst = active_instance();
    const std::string screen = inst->id;

    if (name == "boot_finished") {
        if (screen != "boot") {
            reject(name, "invalid_context", "boot_finished requires active boot");
            return false;
        }
        trace_entry("event", screen, name, "accepted");
        return replace_root("title", "boot_finished");
    }
    if (name == "language_select_requested") {
        if (screen == "language_select") {
            reject(name, "already_active", "language_select is already active");
            return false;
        }
        trace_entry("event", screen, name, "accepted");
        return enter_internal("language_select", false, "event:language_select_requested");
    }
    if (name == "game_over_triggered") {
        if (screen == "game_over") {
            reject(name, "already_active", "game_over is already active");
            return false;
        }
        set_state_silent("game_over_choice", StateValue::make_bool(false));
        trace_entry("event", screen, name, "accepted");
        return enter_internal("game_over", false, "event:game_over_triggered");
    }
    if (name == "game_over_choice_ready") {
        if (screen != "game_over") {
            reject(name, "invalid_context", "game_over_choice_ready requires active game_over");
            return false;
        }
        trace_entry("event", screen, name, "accepted");
        set_state_logged("game_over_choice", StateValue::make_bool(true));
        refresh_focus(*inst, true, "game_over_choice_ready");
        return true;
    }
    if (name == "tip_requested") {
        if (screen == "tips") {
            reject(name, "already_active", "tips is already active");
            return false;
        }
        set_state_silent("tips_page", StateValue::make_number(0));
        trace_entry("event", screen, name, "accepted");
        return enter_internal("tips", false, "event:tip_requested");
    }
    if (name == "comic_requested") {
        if (screen == "comic") {
            reject(name, "already_active", "comic is already active");
            return false;
        }
        set_state_silent("comic_skip_armed", StateValue::make_bool(false));
        trace_entry("event", screen, name, "accepted");
        return enter_internal("comic", false, "event:comic_requested");
    }
    if (name == "choice_requested") {
        if (screen == "choice") {
            reject(name, "already_active", "choice is already active");
            return false;
        }
        set_state_silent("choice_outcome", StateValue::make_string(""));
        trace_entry("event", screen, name, "accepted");
        return enter_internal("choice", false, "event:choice_requested");
    }
    if (name == "challenge_choice_requested") {
        if (screen == "choice_simple") {
            reject(name, "already_active", "choice_simple is already active");
            return false;
        }
        set_state_silent("choice_context", StateValue::make_string("challenge_choice"));
        set_state_silent("choice_outcome", StateValue::make_string(""));
        trace_entry("event", screen, name, "accepted");
        return enter_internal("choice_simple", false, "event:challenge_choice_requested");
    }
    if (name == "ending_requested") {
        if (screen == "ending") {
            reject(name, "already_active", "ending is already active");
            return false;
        }
        set_state_silent("ending_id", StateValue::make_number(2));
        set_state_silent("ending_name", StateValue::make_string("Ending_02"));
        trace_entry("event", screen, name, "accepted", {{"ending_id", "2"}});
        return enter_internal("ending", false, "event:ending_requested");
    }
    if (name == "ending_kari_requested") {
        if (screen == "ending_kari") {
            reject(name, "already_active", "ending_kari is already active");
            return false;
        }
        set_state_silent("ending_id", StateValue::make_number(1));
        set_state_silent("ending_name", StateValue::make_string("Ending_01"));
        trace_entry("event", screen, name, "accepted", {{"ending_id", "1"}});
        return enter_internal("ending_kari", false, "event:ending_kari_requested");
    }
    if (name == "ending_finished") {
        if (screen != "ending" && screen != "ending_kari") {
            reject(name, "invalid_context", "ending_finished requires active ending screen");
            return false;
        }
        trace_entry("event", screen, name, "accepted", {{"policy", "return_to_title"}});
        set_state_silent("in_game", StateValue::make_bool(false));
        set_state_silent("game_over_choice", StateValue::make_bool(false));
        return replace_root("title", "ending_finished");
    }
    if (name == "ending_kari_finished") {
        if (screen != "ending_kari") {
            reject(name, "invalid_context", "ending_kari_finished requires active ending_kari");
            return false;
        }
        set_state_silent("game_over_choice", StateValue::make_bool(false));
        trace_entry("event", screen, name, "accepted",
                    {{"next", "game_over"}, {"evidence", "T28"}});
        if (stack_.size() > 1) {
            pop_internal("ending_kari_finished");
            return enter_internal("game_over", false, "ending_kari_finished");
        }
        return enter_internal("game_over", true, "ending_kari_finished");
    }
    if (name == "comic_finished") {
        if (screen != "comic") {
            reject(name, "invalid_context", "comic_finished requires active comic");
            return false;
        }
        trace_entry("event", screen, name, "accepted", {{"policy", "dismiss_comic"}});
        return pop_internal("comic_finished");
    }

    reject(name, "unknown_event", "unrecognized event name");
    return false;
}

// ---------------------------------------------------------------------------
// Snapshot / trace output
// ---------------------------------------------------------------------------

void ScreenManager::trace_entry(const std::string& type, const std::string& screen,
                                const std::string& action, const std::string& detail,
                                const std::map<std::string, std::string>& fields)
{
    TraceEntry entry;
    entry.seq = next_trace_seq_++;
    entry.type = type;
    entry.screen = screen;
    entry.action = action;
    entry.detail = detail;
    entry.fields = fields;
    trace_.push_back(std::move(entry));
    stats_.trace_entries = static_cast<int>(trace_.size());
}

void ScreenManager::reject(const std::string& action, const std::string& code,
                           const std::string& detail)
{
    ++stats_.rejected;
    trace_entry("reject", active_screen_id(), action, detail, {{"code", code}});
}

void ScreenManager::clear_trace()
{
    trace_.clear();
    stats_.trace_entries = 0;
    next_trace_seq_ = 1;
}

std::string ScreenManager::snapshot_json() const
{
    std::ostringstream os;
    os << "{\"schema\":" << json_quote("dgps4.ui_screen_snapshot/1");
    os << ",\"ready\":" << bool_text(ready_);
    os << ",\"language\":" << json_quote(options_.language);
    os << ",\"active_screen\":" << json_quote(active_screen_id());
    os << ",\"stack\":[";
    for (std::size_t i = 0; i < stack_ids_.size(); ++i) {
        if (i != 0) {
            os << ",";
        }
        os << json_quote(stack_ids_[i]);
    }
    os << "]";
    os << ",\"stats\":{\"trace_entries\":" << stats_.trace_entries
       << ",\"enters\":" << stats_.enters
       << ",\"leaves\":" << stats_.leaves
       << ",\"actions\":" << stats_.actions
       << ",\"rejected\":" << stats_.rejected << "}";
    os << ",\"bindings\":{\"summary\":" << json_quote(bindings_.summary_line())
       << ",\"total\":" << bindings_.total
       << ",\"resolved\":" << bindings_.resolved
       << ",\"runtime_resolved\":" << bindings_.runtime_resolved
       << ",\"unresolved\":" << bindings_.unresolved
       << ",\"unknown_items\":" << known_unknown_items().size() << "}";
    os << ",\"x07\":{\"screens\":" << (x07_ ? x07_->screens().size() : 0)
       << ",\"packages\":" << (x07_ ? x07_->packages().size() : 0)
       << ",\"widgets\":" << (x07_ ? x07_->widget_count() : 0)
       << ",\"texts\":" << (x07_ ? x07_->text_count() : 0)
       << ",\"dynamic_bindings\":" << (x07_ ? x07_->dynamic_binding_count() : 0)
       << ",\"focusable_widgets\":" << (x07_ ? x07_->focusable_widget_count() : 0)
       << ",\"navigation_widgets\":" << (x07_ ? x07_->navigation_widget_count() : 0)
       << ",\"navigation_rules_extracted\":"
       << (x07_ ? x07_->navigation_rules_extracted_count() : 0) << "}";
    os << ",\"quit_requested\":" << bool_text(quit_requested_);
    os << ",\"confirm\":{\"context\":" << json_quote(confirm_context_)
       << ",\"message_key\":" << json_quote(confirm_message_key_)
       << ",\"message\":" << json_quote(confirm_message_text()) << "}";

    const ScreenInstance* inst = active_instance();
    if (!inst) {
        os << ",\"screen\":null";
        os << ",\"controls\":[]";
    } else {
        os << ",\"screen\":{\"id\":" << json_quote(inst->id)
           << ",\"title\":" << json_quote(inst->def ? inst->def->title : "")
           << ",\"layer\":" << json_quote(inst->def ? inst->def->layer : "")
           << ",\"interactive\":" << bool_text(inst->def && inst->def->interactive)
           << ",\"has_focus\":" << bool_text(inst->def && inst->def->has_focus)
           << ",\"back_action\":" << json_quote(inst->def ? inst->def->back_action : "")
           << ",\"runtime_asset\":" << json_quote(inst->runtime_asset)
           << ",\"layout_loaded\":" << bool_text(inst->layout_loaded)
           << ",\"layout_error\":" << json_quote(inst->layout_error)
           << ",\"node_count\":"
           << ((!inst->runtimes.empty() && inst->runtimes.front() && inst->layout_loaded)
                   ? inst->runtimes.front()->node_count()
                   : 0)
           << ",\"runtime_focus\":"
           << json_quote(runtime_focus_path(!inst->runtimes.empty() ? inst->runtimes.front().get()
                                                                     : nullptr))
           << ",\"focused_action\":" << json_quote(inst->focused_action)
           << ",\"aux_layouts\":[";
        for (std::size_t i = 1; i < inst->runtimes.size(); ++i) {
            if (i > 1) {
                os << ",";
            }
            const bool loaded = i < inst->runtime_loaded.size() && inst->runtime_loaded[i];
            os << "{\"asset\":" << json_quote(i < inst->runtime_assets.size()
                                                 ? inst->runtime_assets[i]
                                                 : std::string())
               << ",\"loaded\":" << bool_text(loaded)
               << ",\"error\":"
               << json_quote(i < inst->runtime_errors.size() ? inst->runtime_errors[i]
                                                             : std::string())
               << ",\"node_count\":"
               << ((loaded && inst->runtimes[i]) ? inst->runtimes[i]->node_count() : 0)
               << ",\"runtime_focus\":"
               << json_quote(loaded && inst->runtimes[i]
                                 ? runtime_focus_path(inst->runtimes[i].get())
                                 : std::string())
               << "}";
        }
        os << "]}";

        const std::vector<ScreenControlView> views = build_controls(*inst);
        int visible_count = 0;
        int enabled_count = 0;
        int focusable_count = 0;
        for (const ScreenControlView& v : views) {
            if (v.visible) ++visible_count;
            if (v.enabled) ++enabled_count;
            if (v.focusable) ++focusable_count;
        }
        os << ",\"controls\":[";
        for (std::size_t i = 0; i < views.size(); ++i) {
            const ScreenControlView& v = views[i];
            if (i != 0) {
                os << ",";
            }
            os << "{\"action\":" << json_quote(v.action)
               << ",\"package\":" << json_quote(v.package)
               << ",\"widget\":" << json_quote(v.widget)
               << ",\"label\":" << json_quote(v.label)
               << ",\"label_source\":" << json_quote(v.label_source)
               << ",\"label_key\":" << json_quote(v.label_key)
               << ",\"visible\":" << bool_text(v.visible)
               << ",\"enabled\":" << bool_text(v.enabled)
               << ",\"focusable\":" << bool_text(v.focusable)
               << ",\"default_focus\":" << bool_text(v.default_focus)
               << ",\"focused\":" << bool_text(v.focused)
               << ",\"runtime_target_present\":" << bool_text(v.runtime_target_present)
               << ",\"runtime_focusable\":" << bool_text(v.runtime_focusable)
               << ",\"runtime_target\":" << json_quote(v.runtime_target)
               << ",\"note\":" << json_quote(v.note) << "}";
        }
        os << "]";
        os << ",\"controls_summary\":{\"total\":" << views.size()
           << ",\"visible\":" << visible_count
           << ",\"enabled\":" << enabled_count
           << ",\"focusable\":" << focusable_count << "}";
    }

    std::map<std::string, StateValue> sorted_state(state_.begin(), state_.end());
    os << ",\"state\":{";
    bool first_state = true;
    for (const auto& kv : sorted_state) {
        if (!first_state) {
            os << ",";
        }
        first_state = false;
        os << json_quote(kv.first) << ":" << state_value_json(kv.second);
    }
    os << "}";
    os << "}";
    return os.str();
}

std::string ScreenManager::trace_json() const
{
    std::ostringstream os;
    os << "{\"schema\":" << json_quote("dgps4.ui_screen_trace/1");
    os << ",\"count\":" << trace_.size();
    os << ",\"entries\":[";
    for (std::size_t i = 0; i < trace_.size(); ++i) {
        const TraceEntry& e = trace_[i];
        if (i != 0) {
            os << ",";
        }
        os << "{\"seq\":" << e.seq
           << ",\"type\":" << json_quote(e.type)
           << ",\"screen\":" << json_quote(e.screen)
           << ",\"action\":" << json_quote(e.action)
           << ",\"detail\":" << json_quote(e.detail)
           << ",\"fields\":{";
        bool first_field = true;
        for (const auto& kv : e.fields) {
            if (!first_field) {
                os << ",";
            }
            first_field = false;
            os << json_quote(kv.first) << ":" << json_quote(kv.second);
        }
        os << "}}";
    }
    os << "]}";
    return os.str();
}

uint64_t ScreenManager::fnv1a64(const std::string& bytes)
{
    return fnv1a64_bytes(bytes);
}

uint64_t ScreenManager::snapshot_hash() const
{
    return fnv1a64(snapshot_json());
}

uint64_t ScreenManager::trace_hash() const
{
    return fnv1a64(trace_json());
}

std::string ScreenManager::snapshot_hash_hex() const
{
    return hex64(snapshot_hash());
}

std::string ScreenManager::trace_hash_hex() const
{
    return hex64(trace_hash());
}

}  // namespace dg::ui::screens

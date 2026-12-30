// Wave-5 real UI flow runtime (task p18). See ui_flow_runtime.h.
#include "ui/flow/ui_flow_runtime.h"
#include "ui/flow/ui_title_state_agent12.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdlib>
#include <string>
#include <utility>
#include <vector>

namespace dg::ui::flow {

namespace {

constexpr int kMaxDispatchDepth = 8;

StateValue json_to_state(const JsonValue& v)
{
    switch (v.type) {
    case JsonType::Bool:
        return StateValue::make_bool(v.bool_value);
    case JsonType::Number:
        return StateValue::make_number(v.number_value);
    case JsonType::String:
        return StateValue::make_string(v.string_value);
    case JsonType::Null:
    case JsonType::Array:
    case JsonType::Object:
    default:
        return StateValue::make_null();
    }
}

bool parse_visibility_token(const std::string& text, Visibility* out)
{
    if (text == "Visible") {
        *out = Visibility::Visible;
    } else if (text == "Collapsed") {
        *out = Visibility::Collapsed;
    } else if (text == "Hidden") {
        *out = Visibility::Hidden;
    } else if (text == "HitTestInvisible") {
        *out = Visibility::HitTestInvisible;
    } else if (text == "SelfHitTestInvisible") {
        *out = Visibility::SelfHitTestInvisible;
    } else {
        return false;
    }
    return true;
}

const WidgetAnimation* find_layer_animation(const std::vector<WidgetAnimation>& animations,
                                            const std::string& name)
{
    if (const WidgetAnimation* exact = find_animation(animations, name)) {
        return exact;
    }
    for (const WidgetAnimation& a : animations) {
        if (a.display_label == name) {
            return &a;
        }
    }
    return nullptr;
}

// Focuses `path`; when the addressed widget is a composite extracted
// UserWidget (e.g. WB_UINavButton_UseImage_C at Button_NewGame) whose own
// IsFocusable is false and whose expanded inner Button is the real focusable
// element (Button_NewGame/NavButton), descends to the first focusable
// descendant in model order. Returns the resolved node path or an empty
// string when `path` is missing or has no focusable node.
std::string focus_with_descendant_fallback(ScreenRuntime& rt, const std::string& path)
{
    const int idx = rt.find_node(path);
    if (idx < 0) {
        return {};
    }
    if (rt.focus_path(path)) {
        return rt.model().nodes[static_cast<std::size_t>(idx)].path;
    }
    const std::string prefix =
        rt.model().nodes[static_cast<std::size_t>(idx)].path + "/";
    for (int i = 0; i < rt.node_count(); ++i) {
        if (i == idx) {
            continue;
        }
        const WidgetNode& node = rt.model().nodes[static_cast<std::size_t>(i)];
        if (node.path.compare(0, prefix.size(), prefix) == 0 && rt.can_focus(i)) {
            if (rt.focus_node(i)) {
                return node.path;
            }
        }
    }
    return {};
}

// Re-applies the recovered WB_Title state projection (has_save ->
// Button_Continue enabled; challenge_unlocked/challenge_new -> Button_Challenge
// + ChallengeNewBadge visibility) to every mounted layer after a state change.
void apply_title_state_to_layers_agent12(UiFlowRuntime& flow)
{
    const auto lookup = [&flow](const std::string& name) {
        const auto& states = flow.states();
        const auto it = states.find(name);
        return it == states.end() ? StateValue::make_null() : it->second;
    };
    const agent12::TitleStateSnapshot snapshot = agent12::read_title_state(lookup);
    for (int i = 0; i < flow.stack_size(); ++i) {
        if (ScreenRuntime* rt = flow.layer(i)) {
            agent12::apply_title_state(*rt, snapshot);
        }
    }
}

// ---------------------------------------------------------------------------
// Guard expression evaluator.
//
// Grammar:
//   expr      := or
//   or        := and (("||" | "or") and)*
//   and       := not (("&&" | "and") not)*
//   not       := ("!" | "not") not | compare
//   compare   := primary (("==" | "!=" | "<" | "<=" | ">" | ">=") primary)?
//   primary   := "(" expr ")" | string | number | "true" | "false" | ident
//
// Identifiers resolve to: built-ins top/stack_depth/always/never, then runtime
// state, then the literal string spelled by the identifier. The literal
// fallback is what lets guards read `top == language_select` and
// `confirm_context == new_game` without quoting.
// ---------------------------------------------------------------------------
class GuardParser {
public:
    GuardParser(const std::string& expr, const std::string& top, int depth,
                const std::unordered_map<std::string, StateValue>& state)
        : expr_(expr), top_(top), depth_(depth), state_(state)
    {
    }

    StateValue parse()
    {
        StateValue v = parse_or();
        skip_ws();
        if (ok_ && pos_ != expr_.size()) {
            fail("unexpected trailing input at offset " + std::to_string(pos_));
        }
        return v;
    }

    bool ok() const { return ok_; }
    const std::string& error() const { return error_; }

private:
    void skip_ws()
    {
        while (pos_ < expr_.size() &&
               std::isspace(static_cast<unsigned char>(expr_[pos_])) != 0) {
            ++pos_;
        }
    }

    void fail(const std::string& message)
    {
        if (ok_) {
            ok_ = false;
            error_ = message;
        }
    }

    static bool is_ident_start(char c)
    {
        return std::isalpha(static_cast<unsigned char>(c)) != 0 || c == '_';
    }

    static bool is_ident_char(char c)
    {
        return std::isalnum(static_cast<unsigned char>(c)) != 0 || c == '_' || c == '.' ||
               c == ':' || c == '-';
    }

    bool match_char(char c)
    {
        skip_ws();
        if (pos_ < expr_.size() && expr_[pos_] == c) {
            ++pos_;
            return true;
        }
        return false;
    }

    bool peek_op(const char* op) const
    {
        const std::size_t n = std::char_traits<char>::length(op);
        return pos_ + n <= expr_.size() && expr_.compare(pos_, n, op) == 0;
    }

    bool match_op(const char* op)
    {
        skip_ws();
        if (peek_op(op)) {
            pos_ += std::char_traits<char>::length(op);
            return true;
        }
        return false;
    }

    bool match_word(const char* word)
    {
        skip_ws();
        const std::size_t n = std::char_traits<char>::length(word);
        if (pos_ + n > expr_.size() || expr_.compare(pos_, n, word) != 0) {
            return false;
        }
        if (pos_ + n < expr_.size() && is_ident_char(expr_[pos_ + n])) {
            return false;
        }
        pos_ += n;
        return true;
    }

    StateValue parse_or()
    {
        StateValue left = parse_and();
        while (ok_) {
            if (match_op("||") || match_word("or")) {
                StateValue right = parse_and();
                left = StateValue::make_bool(left.truthy() || right.truthy());
            } else {
                break;
            }
        }
        return left;
    }

    StateValue parse_and()
    {
        StateValue left = parse_not();
        while (ok_) {
            if (match_op("&&") || match_word("and")) {
                StateValue right = parse_not();
                left = StateValue::make_bool(left.truthy() && right.truthy());
            } else {
                break;
            }
        }
        return left;
    }

    StateValue parse_not()
    {
        skip_ws();
        if (pos_ < expr_.size() && expr_[pos_] == '!' && !peek_op("!=")) {
            ++pos_;
            StateValue v = parse_not();
            return StateValue::make_bool(!v.truthy());
        }
        if (match_word("not")) {
            StateValue v = parse_not();
            return StateValue::make_bool(!v.truthy());
        }
        return parse_compare();
    }

    StateValue parse_compare()
    {
        StateValue left = parse_primary();
        if (!ok_) {
            return left;
        }
        skip_ws();
        std::string op;
        for (const char* candidate : {"==", "!=", "<=", ">=", "<", ">"}) {
            if (peek_op(candidate)) {
                op = candidate;
                pos_ += op.size();
                break;
            }
        }
        if (op.empty()) {
            return left;
        }
        StateValue right = parse_primary();
        if (!ok_) {
            return StateValue::make_null();
        }
        if (op == "==") {
            return StateValue::make_bool(left.equals(right));
        }
        if (op == "!=") {
            return StateValue::make_bool(!left.equals(right));
        }
        if (left.type != StateValue::Type::Number || right.type != StateValue::Type::Number) {
            fail("ordered comparison needs numeric operands");
            return StateValue::make_null();
        }
        if (op == "<") {
            return StateValue::make_bool(left.number_value < right.number_value);
        }
        if (op == "<=") {
            return StateValue::make_bool(left.number_value <= right.number_value);
        }
        if (op == ">") {
            return StateValue::make_bool(left.number_value > right.number_value);
        }
        return StateValue::make_bool(left.number_value >= right.number_value);
    }

    StateValue resolve_ident(const std::string& name) const
    {
        if (name == "top") {
            return StateValue::make_string(top_);
        }
        if (name == "stack_depth") {
            return StateValue::make_number(static_cast<double>(depth_));
        }
        if (name == "always") {
            return StateValue::make_bool(true);
        }
        if (name == "never") {
            return StateValue::make_bool(false);
        }
        const auto it = state_.find(name);
        if (it != state_.end()) {
            return it->second;
        }
        return StateValue::make_string(name);
    }

    StateValue parse_primary()
    {
        skip_ws();
        if (pos_ >= expr_.size()) {
            fail("unexpected end of guard expression");
            return StateValue::make_null();
        }
        const char c = expr_[pos_];
        if (c == '(') {
            ++pos_;
            StateValue v = parse_or();
            if (!match_char(')')) {
                fail("missing ')' in guard expression");
            }
            return v;
        }
        if (c == '"' || c == '\'') {
            const char quote = c;
            ++pos_;
            std::string out;
            while (pos_ < expr_.size() && expr_[pos_] != quote) {
                if (expr_[pos_] == '\\' && pos_ + 1 < expr_.size()) {
                    ++pos_;
                }
                out.push_back(expr_[pos_++]);
            }
            if (pos_ >= expr_.size()) {
                fail("unterminated string in guard expression");
                return StateValue::make_null();
            }
            ++pos_;
            return StateValue::make_string(out);
        }
        if (std::isdigit(static_cast<unsigned char>(c)) != 0 || c == '-') {
            const char* begin = expr_.c_str() + pos_;
            char* end = nullptr;
            const double value = std::strtod(begin, &end);
            if (end == begin) {
                fail("bad number at offset " + std::to_string(pos_));
                return StateValue::make_null();
            }
            pos_ = static_cast<std::size_t>(end - expr_.c_str());
            return StateValue::make_number(value);
        }
        if (is_ident_start(c)) {
            const std::size_t start = pos_;
            while (pos_ < expr_.size() && is_ident_char(expr_[pos_])) {
                ++pos_;
            }
            const std::string name = expr_.substr(start, pos_ - start);
            if (name == "true") {
                return StateValue::make_bool(true);
            }
            if (name == "false") {
                return StateValue::make_bool(false);
            }
            return resolve_ident(name);
        }
        fail(std::string("unexpected character '") + c + "' at offset " +
             std::to_string(pos_));
        return StateValue::make_null();
    }

    const std::string& expr_;
    const std::string& top_;
    int depth_ = 0;
    const std::unordered_map<std::string, StateValue>& state_;
    std::size_t pos_ = 0;
    bool ok_ = true;
    std::string error_;
};

}  // namespace

bool evaluate_flow_guard(const std::string& expr, const std::string& top_screen,
                         int stack_depth,
                         const std::unordered_map<std::string, StateValue>& state,
                         std::string* error)
{
    std::size_t b = 0;
    std::size_t e = expr.size();
    while (b < e && std::isspace(static_cast<unsigned char>(expr[b])) != 0) {
        ++b;
    }
    while (e > b && std::isspace(static_cast<unsigned char>(expr[e - 1])) != 0) {
        --e;
    }
    if (b == e) {
        return true;
    }
    const std::string trimmed = expr.substr(b, e - b);
    GuardParser parser(trimmed, top_screen, stack_depth, state);
    const StateValue value = parser.parse();
    if (!parser.ok()) {
        if (error != nullptr) {
            *error = parser.error();
        }
        return false;
    }
    return value.truthy();
}

UiFlowRuntime::UiFlowRuntime() = default;
UiFlowRuntime::~UiFlowRuntime() = default;

bool UiFlowRuntime::load_bindings_file(const std::string& path, std::string* error)
{
    JsonValue doc;
    std::string err;
    if (!load_json_file(path, &doc, &err)) {
        if (error != nullptr) {
            *error = err;
        }
        return false;
    }
    if (!load_bindings_json(doc, &err)) {
        if (error != nullptr) {
            *error = err;
        }
        return false;
    }
    bindings_path_ = path;
    return true;
}

bool UiFlowRuntime::load_bindings_json(const JsonValue& doc, std::string* error)
{
    if (!doc.is_object() || doc.get_string("schema") != "dgps4.ui_flow_bindings/1") {
        if (error != nullptr) {
            *error = "not a dgps4.ui_flow_bindings/1 document";
        }
        return false;
    }
    bindings_ = doc;
    bindings_path_.clear();
    nav_rules_ = NavigationRules{};
    nav_rules_loaded_ = false;
    clear_stack();
    timers_.clear();
    timer_events_.clear();
    state_.clear();
    screen_index_.clear();
    screen_ids_.clear();
    scenario_ids_.clear();
    rules_.clear();
    loaded_ = false;

    if (const JsonValue* init = bindings_.find("initial_state"); init != nullptr &&
        init->is_object()) {
        for (const auto& kv : init->object_items) {
            state_[kv.first] = json_to_state(kv.second);
        }
    }
    if (const JsonValue* screens = bindings_.find("screens"); screens != nullptr &&
        screens->is_array()) {
        for (const JsonValue& s : screens->array_items) {
            if (!s.is_object()) {
                continue;
            }
            const std::string id = s.get_string("id", "");
            if (id.empty()) {
                continue;
            }
            screen_index_[id] = &s;
            screen_ids_.push_back(id);
        }
    }
    if (const JsonValue* scenarios = bindings_.find("scenarios"); scenarios != nullptr &&
        scenarios->is_array()) {
        for (const JsonValue& s : scenarios->array_items) {
            const std::string id = s.get_string("id", "");
            if (!id.empty()) {
                scenario_ids_.push_back(id);
            }
        }
    }
    if (const JsonValue* rules = bindings_.find("dispatch_rules"); rules != nullptr &&
        rules->is_array()) {
        for (const JsonValue& rj : rules->array_items) {
            if (!rj.is_object()) {
                continue;
            }
            Rule rule;
            rule.id = rj.get_string("id", "");
            rule.flow = rj.get_string("flow", "");
            rule.guard = rj.get_string("guard", "always");
            if (const JsonValue* events = rj.find("events"); events != nullptr &&
                events->is_array()) {
                for (const JsonValue& ev : events->array_items) {
                    if (ev.is_string()) {
                        rule.events.push_back(ev.string_value);
                    }
                }
            }
            if (const JsonValue* actions = rj.find("actions"); actions != nullptr &&
                actions->is_array()) {
                rule.actions = actions->array_items;
            }
            if (!rule.id.empty()) {
                rules_.push_back(std::move(rule));
            }
        }
    }
    loaded_ = true;
    return true;
}

void UiFlowRuntime::set_viewport(float width, float height)
{
    viewport_w_ = width;
    viewport_h_ = height;
    for (Layer& l : stack_) {
        if (l.runtime) {
            l.runtime->set_viewport(width, height);
        }
    }
}

void UiFlowRuntime::set_scale_mode(ScaleMode mode)
{
    scale_mode_ = mode;
    for (Layer& l : stack_) {
        if (l.runtime) {
            l.runtime->set_scale_mode(mode);
        }
    }
}

bool UiFlowRuntime::has_screen(const std::string& id) const
{
    return screen_index_.find(id) != screen_index_.end();
}

const JsonValue* UiFlowRuntime::screen_info(const std::string& id) const
{
    const auto it = screen_index_.find(id);
    return it == screen_index_.end() ? nullptr : it->second;
}

void UiFlowRuntime::clear_stack()
{
    stack_.clear();
}

int UiFlowRuntime::resolve_layer(int index) const
{
    if (stack_.empty()) {
        return -1;
    }
    if (index < 0) {
        return static_cast<int>(stack_.size()) - 1;
    }
    if (index >= static_cast<int>(stack_.size())) {
        return -1;
    }
    return index;
}

ScreenRuntime* UiFlowRuntime::layer(int index)
{
    const int i = resolve_layer(index);
    return i < 0 ? nullptr : stack_[static_cast<std::size_t>(i)].runtime.get();
}

const ScreenRuntime* UiFlowRuntime::layer(int index) const
{
    const int i = resolve_layer(index);
    return i < 0 ? nullptr : stack_[static_cast<std::size_t>(i)].runtime.get();
}

std::string UiFlowRuntime::layer_screen(int index) const
{
    const int i = resolve_layer(index);
    return i < 0 ? std::string() : stack_[static_cast<std::size_t>(i)].screen_id;
}

std::string UiFlowRuntime::layer_asset(int index) const
{
    const int i = resolve_layer(index);
    return i < 0 ? std::string() : stack_[static_cast<std::size_t>(i)].asset;
}

ScreenRuntime* UiFlowRuntime::top()
{
    return layer(-1);
}

const ScreenRuntime* UiFlowRuntime::top() const
{
    return layer(-1);
}

std::vector<std::string> UiFlowRuntime::stack_screens() const
{
    std::vector<std::string> out;
    out.reserve(stack_.size());
    for (const Layer& l : stack_) {
        out.push_back(l.screen_id.empty() ? l.asset : l.screen_id);
    }
    return out;
}

std::vector<std::string> UiFlowRuntime::stack_assets() const
{
    std::vector<std::string> out;
    out.reserve(stack_.size());
    for (const Layer& l : stack_) {
        out.push_back(l.asset);
    }
    return out;
}

const WidgetAnimation* UiFlowRuntime::layer_animation(int layer_index,
                                                     const std::string& name) const
{
    const int i = resolve_layer(layer_index);
    if (i < 0) {
        return nullptr;
    }
    return find_layer_animation(stack_[static_cast<std::size_t>(i)].animations, name);
}

std::size_t UiFlowRuntime::layer_animation_count(int layer_index) const
{
    const int i = resolve_layer(layer_index);
    if (i < 0) {
        return 0;
    }
    return stack_[static_cast<std::size_t>(i)].animations.size();
}

bool UiFlowRuntime::mount_layer(const std::string& screen_or_asset, Layer* out,
                                std::string* error)
{
    const auto fail = [error](const std::string& message) {
        if (error != nullptr) {
            *error = message;
        }
        return false;
    };
    if (!loaded_) {
        return fail("flow bindings not loaded");
    }
    if (catalog_ == nullptr) {
        return fail("no WidgetCatalog attached to UiFlowRuntime");
    }
    if (out == nullptr) {
        return fail("internal: null layer output");
    }
    std::string screen_id;
    std::string asset;
    const auto it = screen_index_.find(screen_or_asset);
    if (it != screen_index_.end()) {
        screen_id = screen_or_asset;
        asset = it->second->get_string("mount_asset", "");
    } else {
        asset = screen_or_asset;
    }
    if (asset.empty()) {
        return fail("screen '" + screen_or_asset + "' has no mount_asset in bindings");
    }
    std::string doc_error;
    const JsonValue* doc = catalog_->document(asset, &doc_error);
    if (doc == nullptr) {
        return fail("widget layout for '" + asset + "' not in catalog: " + doc_error);
    }

    auto runtime = std::make_unique<ScreenRuntime>();
    if (text_measure_) {
        runtime->set_text_measure(text_measure_);
    }
    InstantiateOptions options;
    options.language = language_;
    options.expand_embedded = true;
    options.max_expand_depth = 8;
    options.max_nodes = 2048;
    std::string load_error;
    if (!runtime->load_extracted(*catalog_, asset, options, &load_error)) {
        return fail("failed to instantiate '" + asset + "': " + load_error);
    }
    runtime->set_viewport(viewport_w_, viewport_h_);
    runtime->set_scale_mode(scale_mode_);
    // Attach the recovered p44 navigation rules (sibling analysis input under
    // the repo root derived from the bindings path). Missing rules leave the
    // geometric fallback active; they are never invented.
    if (!nav_rules_loaded_ && !bindings_path_.empty()) {
        const std::string marker = "analysis/ui/runtime/";
        const std::size_t pos = bindings_path_.find(marker);
        if (pos != std::string::npos) {
            const std::string rules_path =
                bindings_path_.substr(0, pos) + "analysis/ui/inputs/p44/ui_nav_rules.json";
            NavigationRules loaded_rules;
            std::string rules_error;
            if (loaded_rules.load_file(rules_path, &rules_error)) {
                nav_rules_ = std::move(loaded_rules);
            }
            nav_rules_loaded_ = true;
        }
    }
    if (!nav_rules_.empty()) {
        runtime->set_navigation_rules(nav_rules_);
    }
    for (const auto& kv : state_) {
        runtime->set_state(kv.first, kv.second);
    }
    {
        const auto lookup = [this](const std::string& name) {
            const auto it = state_.find(name);
            return it == state_.end() ? StateValue::make_null() : it->second;
        };
        agent12::apply_title_state(*runtime, agent12::read_title_state(lookup));
    }

    Layer layer;
    layer.screen_id = screen_id;
    layer.asset = asset;
    layer.animations = parse_widget_animations(*doc);
    layer.runtime = std::move(runtime);
    *out = std::move(layer);
    return true;
}

bool UiFlowRuntime::replace_root(const std::string& screen_or_asset, std::string* error)
{
    Layer mounted;
    if (!mount_layer(screen_or_asset, &mounted, error)) {
        return false;
    }
    stack_.clear();
    stack_.push_back(std::move(mounted));
    return true;
}

bool UiFlowRuntime::push(const std::string& screen_or_asset, std::string* error)
{
    Layer mounted;
    if (!mount_layer(screen_or_asset, &mounted, error)) {
        return false;
    }
    stack_.push_back(std::move(mounted));
    return true;
}

bool UiFlowRuntime::pop(std::string* error)
{
    if (stack_.empty()) {
        if (error != nullptr) {
            *error = "pop on empty stack";
        }
        return false;
    }
    if (stack_.size() <= 1) {
        if (error != nullptr) {
            *error = "cannot pop root layer (stack size " + std::to_string(stack_.size()) + ")";
        }
        return false;
    }
    stack_.pop_back();
    return true;
}

StateValue UiFlowRuntime::state(const std::string& name) const
{
    const auto it = state_.find(name);
    return it == state_.end() ? StateValue::make_null() : it->second;
}

void UiFlowRuntime::set_state(const std::string& name, const StateValue& value)
{
    state_[name] = value;
    if (name == "quit_requested") {
        quit_requested_ = value.truthy();
    }
    for (Layer& l : stack_) {
        if (l.runtime) {
            l.runtime->set_state(name, value);
        }
    }
    apply_title_state_to_layers_agent12(*this);
}

void UiFlowRuntime::set_state_json(const std::string& name, const JsonValue& value)
{
    set_state(name, json_to_state(value));
}

void UiFlowRuntime::clear_state(const std::string& name)
{
    // State variables are declared with defaults in the bindings'
    // initial_state. Clearing a variable restores its declared default (e.g.
    // has_save=false, choice_outcome="") rather than erasing it: an undeclared
    // identifier in a guard resolves to its own name (string literals such as
    // `top == title` rely on that), which would turn a cleared flag truthy.
    StateValue reset = StateValue::make_null();
    if (const JsonValue* init = bindings_.find("initial_state"); init != nullptr &&
        init->is_object()) {
        if (const JsonValue* declared = init->find(name); declared != nullptr) {
            reset = json_to_state(*declared);
        }
    }
    if (reset.type == StateValue::Type::Null) {
        state_.erase(name);
    } else {
        state_[name] = reset;
    }
    if (name == "quit_requested") {
        quit_requested_ = reset.truthy();
    }
    for (Layer& l : stack_) {
        if (l.runtime) {
            l.runtime->set_state(name, reset);
        }
    }
    apply_title_state_to_layers_agent12(*this);
}

bool UiFlowRuntime::eval_guard(const std::string& expr, std::string* error) const
{
    std::string top_screen;
    const int ti = top_index();
    if (ti >= 0) {
        top_screen = stack_[static_cast<std::size_t>(ti)].screen_id;
    }
    return evaluate_flow_guard(expr, top_screen, stack_size(), state_, error);
}

bool UiFlowRuntime::localize_key(const std::string& table, const std::string& key,
                                 std::string* out, std::string* error) const
{
    if (catalog_ == nullptr) {
        if (error != nullptr) {
            *error = "no WidgetCatalog attached (cannot resolve localization key " + key + ")";
        }
        return false;
    }
    const std::string resolved = catalog_->localization().resolve(table, key, language_);
    if (resolved.empty()) {
        if (error != nullptr) {
            *error = "missing localization text for table='" + table + "' key='" + key +
                     "' language='" + language_ + "'";
        }
        return false;
    }
    if (out != nullptr) {
        *out = resolved;
    }
    return true;
}

bool UiFlowRuntime::apply_scenario(const std::string& scenario_id, std::string* error)
{
    if (!loaded_) {
        if (error != nullptr) {
            *error = "flow bindings not loaded";
        }
        return false;
    }
    const JsonValue* scenarios = bindings_.find("scenarios");
    const JsonValue* scenario = nullptr;
    if (scenarios != nullptr && scenarios->is_array()) {
        for (const JsonValue& s : scenarios->array_items) {
            if (s.get_string("id", "") == scenario_id) {
                scenario = &s;
                break;
            }
        }
    }
    if (scenario == nullptr) {
        if (error != nullptr) {
            *error = "unknown scenario: " + scenario_id;
        }
        return false;
    }
    clear_stack();
    timers_.clear();
    timer_events_.clear();
    state_.clear();
    if (const JsonValue* init = bindings_.find("initial_state"); init != nullptr &&
        init->is_object()) {
        for (const auto& kv : init->object_items) {
            state_[kv.first] = json_to_state(kv.second);
        }
    }
    clear_logs();
    quit_requested_ = false;
    if (const auto qit = state_.find("quit_requested"); qit != state_.end()) {
        quit_requested_ = qit->second.truthy();
    }
    std::string err;
    if (const JsonValue* initial = scenario->find("initial"); initial != nullptr) {
        if (!apply_ops(*initial, &err)) {
            if (error != nullptr) {
                *error = "scenario '" + scenario_id + "' initial: " + err;
            }
            return false;
        }
    }
    if (const JsonValue* steps = scenario->find("steps"); steps != nullptr) {
        if (!apply_ops(*steps, &err)) {
            if (error != nullptr) {
                *error = "scenario '" + scenario_id + "' steps: " + err;
            }
            return false;
        }
    }
    // Wire the recovered runtime content (p88): WB_Setting rows/tabs/language
    // grid and WB_LanguageSelect language grid are generated at runtime by the
    // original game, so after the scenario ops compose them with the recorded
    // original defaults. The active settings tab follows the scenario's own
    // UINavSwitcher op (Basic 0 / Sound 1 / Language 2).
    int settings_tab = 0;
    for (const char* section : {"initial", "steps"}) {
        const JsonValue* ops = scenario->find(section);
        if (ops == nullptr || !ops->is_array()) {
            continue;
        }
        for (const JsonValue& op : ops->array_items) {
            if (op.get_string("op", "") == "set_switcher_index" &&
                op.get_string("path", "") == kSettingsSwitcherPath) {
                settings_tab = op.get_int("index", settings_tab);
            }
        }
    }
    if (settings_tab < 0 || settings_tab >= kSettingsTabCount) {
        settings_tab = 0;
    }
    if (!apply_runtime_content(settings_tab, &err)) {
        if (error != nullptr) {
            *error = "scenario '" + scenario_id + "' runtime content: " + err;
        }
        return false;
    }
    return true;
}

bool UiFlowRuntime::apply_runtime_content(int settings_tab, std::string* error)
{
    if (settings_tab < 0 || settings_tab >= kSettingsTabCount) {
        if (error != nullptr) {
            *error = "runtime content: settings tab out of range: " +
                     std::to_string(settings_tab);
        }
        return false;
    }
    bool needs_catalog = false;
    for (const Layer& layer : stack_) {
        if (layer.asset == kSettingScreenAsset ||
            layer.asset == kLanguageSelectScreenAsset) {
            needs_catalog = true;
            break;
        }
    }
    if (!needs_catalog) {
        return true;
    }
    if (catalog_ == nullptr) {
        if (error != nullptr) {
            *error = "runtime content: no WidgetCatalog attached";
        }
        return false;
    }
    const std::string language = normalize_content_language(language_);
    for (Layer& layer : stack_) {
        if (!layer.runtime) {
            continue;
        }
        std::string content_error;
        if (layer.asset == kSettingScreenAsset) {
            const SettingsContentState state =
                recorded_settings_content_state(language, settings_tab);
            SettingsBindingReport report;
            if (!apply_settings_content(*layer.runtime, *catalog_, state, &report,
                                        &content_error)) {
                if (error != nullptr) {
                    *error = "runtime content on layer '" + layer.screen_id +
                             "': " + content_error;
                }
                return false;
            }
        } else if (layer.asset == kLanguageSelectScreenAsset) {
            const SettingsContentState state =
                recorded_settings_content_state(language, 0);
            LanguageSelectBindingReport report;
            if (!apply_language_select_content(*layer.runtime, *catalog_, state, &report,
                                               &content_error)) {
                if (error != nullptr) {
                    *error = "runtime content on layer '" + layer.screen_id +
                             "': " + content_error;
                }
                return false;
            }
        }
    }
    return true;
}

bool UiFlowRuntime::apply_ops(const JsonValue& ops, std::string* error)
{
    if (!ops.is_array()) {
        if (error != nullptr) {
            *error = "ops must be a JSON array";
        }
        return false;
    }
    for (std::size_t i = 0; i < ops.array_items.size(); ++i) {
        std::string err;
        if (!apply_op(ops.array_items[i], &err)) {
            if (error != nullptr) {
                *error = "op #" + std::to_string(i) + ": " + err;
            }
            return false;
        }
    }
    return true;
}

bool UiFlowRuntime::apply_op(const JsonValue& op, std::string* error)
{
    const auto fail = [error](const std::string& message) {
        if (error != nullptr) {
            *error = message;
        }
        return false;
    };
    if (!op.is_object()) {
        return fail("op is not an object");
    }
    const std::string kind = op.get_string("op", "");
    const int layer_index = op.has("layer") ? op.get_int("layer", -1) : -1;
    ScreenRuntime* rt = nullptr;
    if (kind != "replace_root" && kind != "push" && kind != "push_asset" && kind != "pop" &&
        kind != "set_state" && kind != "clear_state" && kind != "set_language") {
        rt = layer(layer_index);
        if (rt == nullptr) {
            return fail("op '" + kind + "' has no target layer (layer index " +
                        std::to_string(layer_index) + ", stack size " +
                        std::to_string(stack_.size()) + ")");
        }
    }
    std::string err;
    if (kind == "replace_root") {
        const std::string target = op.has("screen") ? op.get_string("screen", "")
                                                    : op.get_string("asset", "");
        if (target.empty()) {
            return fail("replace_root requires 'screen' or 'asset'");
        }
        return replace_root(target, error);
    }
    if (kind == "push") {
        const std::string target = op.has("screen") ? op.get_string("screen", "")
                                                    : op.get_string("asset", "");
        if (target.empty()) {
            return fail("push requires 'screen' or 'asset'");
        }
        return push(target, error);
    }
    if (kind == "push_asset") {
        const std::string asset = op.get_string("asset", "");
        if (asset.empty()) {
            return fail("push_asset requires 'asset'");
        }
        return push(asset, error);
    }
    if (kind == "pop") {
        return pop(error);
    }
    if (kind == "set_state") {
        const std::string name = op.get_string("name", "");
        const JsonValue* value = op.find("value");
        if (name.empty() || value == nullptr) {
            return fail("set_state requires 'name' and 'value'");
        }
        set_state_json(name, *value);
        return true;
    }
    if (kind == "clear_state") {
        const std::string name = op.get_string("name", "");
        if (name.empty()) {
            return fail("clear_state requires 'name'");
        }
        clear_state(name);
        return true;
    }
    if (kind == "set_text") {
        const std::string path = op.get_string("path", "");
        if (path.empty()) {
            return fail("set_text requires 'path'");
        }
        std::string text;
        const std::string key = op.get_string("key", "");
        if (!key.empty()) {
            std::string table = op.get_string("table", "");
            if (table.empty()) {
                table = "DA_LocalizeTextData_UI";
            }
            if (!localize_key(table, key, &text, &err)) {
                return fail("set_text " + path + ": " + err);
            }
        } else if (op.has("text")) {
            text = op.get_string("text", "");
        } else {
            return fail("set_text requires 'key' or 'text'");
        }
        if (rt->find_node(path) < 0) {
            return fail("set_text: node not found: " + path);
        }
        if (!rt->set_text(path, text)) {
            return fail("set_text failed at " + path);
        }
        return true;
    }
    if (kind == "set_visibility") {
        const std::string path = op.get_string("path", "");
        if (path.empty()) {
            return fail("set_visibility requires 'path'");
        }
        Visibility vis = Visibility::Visible;
        if (!parse_visibility_token(op.get_string("value", ""), &vis)) {
            return fail("set_visibility: unknown value '" + op.get_string("value", "") + "'");
        }
        if (rt->find_node(path) < 0) {
            return fail("set_visibility: node not found: " + path);
        }
        if (!rt->set_visibility(path, vis)) {
            return fail("set_visibility failed at " + path);
        }
        return true;
    }
    if (kind == "set_switcher_index") {
        const std::string path = op.get_string("path", "");
        if (path.empty() || !op.has("index")) {
            return fail("set_switcher_index requires 'path' and 'index'");
        }
        if (rt->find_node(path) < 0) {
            return fail("set_switcher_index: node not found: " + path);
        }
        if (!rt->set_switcher_index(path, op.get_int("index", 0))) {
            return fail("set_switcher_index failed at " + path);
        }
        return true;
    }
    if (kind == "set_percent") {
        const std::string path = op.get_string("path", "");
        if (path.empty()) {
            return fail("set_percent requires 'path'");
        }
        const double value = op.has("percent") ? op.get_number("percent", 0.0)
                                               : op.get_number("value", 0.0);
        if (rt->find_node(path) < 0) {
            return fail("set_percent: node not found: " + path);
        }
        if (!rt->set_percent(path, static_cast<float>(value))) {
            return fail("set_percent failed at " + path);
        }
        return true;
    }
    if (kind == "focus") {
        const std::string path = op.get_string("path", "");
        if (path.empty()) {
            return fail("focus requires 'path'");
        }
        if (rt->find_node(path) < 0) {
            return fail("focus: node not found: " + path);
        }
        if (focus_with_descendant_fallback(*rt, path).empty()) {
            return fail("focus: node is not focusable: " + path);
        }
        return true;
    }
    if (kind == "mount_child") {
        const std::string parent = op.get_string("parent", "");
        const std::string asset = op.get_string("asset", "");
        const std::string name = op.get_string("name", "");
        if (parent.empty() || asset.empty()) {
            return fail("mount_child requires 'parent' and 'asset'");
        }
        if (catalog_ == nullptr) {
            return fail("mount_child: no WidgetCatalog attached");
        }
        InstantiateOptions options;
        options.language = language_;
        options.expand_embedded = true;
        options.max_expand_depth = 8;
        options.max_nodes = 2048;
        const int idx = rt->append_template_child(parent, *catalog_, asset, name, options, &err);
        if (idx < 0) {
            return fail("mount_child " + asset + " at " + parent + ": " + err);
        }
        return true;
    }
    if (kind == "sample_animation") {
        const std::string name = op.get_string("name", "");
        if (name.empty()) {
            return fail("sample_animation requires 'name'");
        }
        return sample_animation(name, op.get_number("time", 0.0), layer_index, error);
    }
    if (kind == "play_animation") {
        const std::string name = op.get_string("name", "");
        if (name.empty()) {
            return fail("play_animation requires 'name'");
        }
        return play_animation(name, op.get_bool("loop", false), op.get_number("speed", 1.0),
                              layer_index, error);
    }
    if (kind == "stop_animation") {
        const std::string name = op.get_string("name", "");
        if (name.empty()) {
            return fail("stop_animation requires 'name'");
        }
        if (!stop_animation(name, layer_index)) {
            return fail("stop_animation: animation not active: " + name);
        }
        return true;
    }
    if (kind == "advance_time" || kind == "advance_animations" ||
        kind == "advance_timers") {
        const double seconds = op.has("seconds") ? op.get_number("seconds", 0.0)
                                                 : op.get_number("dt", 0.0);
        if (seconds < 0.0) {
            return fail(kind + ": negative seconds");
        }
        if (kind == "advance_time" || kind == "advance_animations") {
            advance_animations(seconds, layer_index);
        }
        if (kind == "advance_time" || kind == "advance_timers") {
            advance_timers(seconds);
        }
        return true;
    }
    if (kind == "set_language") {
        const std::string lang = op.get_string("language", "");
        if (lang.empty()) {
            return fail("set_language requires 'language'");
        }
        language_ = lang;
        return true;
    }
    return fail("unknown op '" + kind + "'");
}

bool UiFlowRuntime::sample_animation(const std::string& name, double time_seconds,
                                     int layer_index, std::string* error)
{
    const int li = resolve_layer(layer_index);
    if (li < 0) {
        if (error != nullptr) {
            *error = "sample_animation: no target layer";
        }
        return false;
    }
    Layer& layer = stack_[static_cast<std::size_t>(li)];
    const WidgetAnimation* anim = find_layer_animation(layer.animations, name);
    if (anim == nullptr) {
        if (error != nullptr) {
            *error = "animation '" + name + "' not found on layer '" +
                     (layer.screen_id.empty() ? layer.asset : layer.screen_id) + "' (" +
                     std::to_string(layer.animations.size()) + " animations)";
        }
        return false;
    }
    ActiveAnim* slot = nullptr;
    for (ActiveAnim& a : layer.active) {
        if (a.name == anim->name) {
            slot = &a;
            break;
        }
    }
    if (slot == nullptr) {
        layer.active.push_back(ActiveAnim{});
        slot = &layer.active.back();
        slot->name = anim->name;
    }
    slot->time = time_seconds;
    slot->speed = 0.0;
    slot->loop = false;
    slot->playing = false;
    recompute_layer_animation(layer);
    return true;
}

bool UiFlowRuntime::play_animation(const std::string& name, bool loop, double speed,
                                   int layer_index, std::string* error)
{
    const int li = resolve_layer(layer_index);
    if (li < 0) {
        if (error != nullptr) {
            *error = "play_animation: no target layer";
        }
        return false;
    }
    Layer& layer = stack_[static_cast<std::size_t>(li)];
    const WidgetAnimation* anim = find_layer_animation(layer.animations, name);
    if (anim == nullptr) {
        if (error != nullptr) {
            *error = "animation '" + name + "' not found on layer '" +
                     (layer.screen_id.empty() ? layer.asset : layer.screen_id) + "'";
        }
        return false;
    }
    ActiveAnim* slot = nullptr;
    for (ActiveAnim& a : layer.active) {
        if (a.name == anim->name) {
            slot = &a;
            break;
        }
    }
    if (slot == nullptr) {
        layer.active.push_back(ActiveAnim{});
        slot = &layer.active.back();
        slot->name = anim->name;
    }
    // UMG PlayAnimation restarts the track from time 0 (a previous
    // sample_animation or completed play must not leak its time into playback).
    slot->time = 0.0;
    slot->speed = speed;
    slot->loop = loop;
    slot->playing = true;
    recompute_layer_animation(layer);
    return true;
}

bool UiFlowRuntime::stop_animation(const std::string& name, int layer_index)
{
    const int li = resolve_layer(layer_index);
    if (li < 0) {
        return false;
    }
    Layer& layer = stack_[static_cast<std::size_t>(li)];
    const WidgetAnimation* anim = find_layer_animation(layer.animations, name);
    const std::string canonical = anim != nullptr ? anim->name : name;
    const std::size_t before = layer.active.size();
    layer.active.erase(
        std::remove_if(layer.active.begin(), layer.active.end(),
                       [&canonical](const ActiveAnim& a) { return a.name == canonical; }),
        layer.active.end());
    if (layer.active.size() == before) {
        return false;
    }
    recompute_layer_animation(layer);
    return true;
}

double UiFlowRuntime::advance_animations(double seconds, int layer_index)
{
    const int li = resolve_layer(layer_index);
    if (li < 0) {
        return 0.0;
    }
    Layer& layer = stack_[static_cast<std::size_t>(li)];
    bool changed = false;
    double first_time = 0.0;
    bool have_first = false;
    for (ActiveAnim& a : layer.active) {
        if (a.playing) {
            a.time += seconds * a.speed;
            const WidgetAnimation* anim = find_animation(layer.animations, a.name);
            const double dur = anim != nullptr ? anim->duration_seconds() : 0.0;
            if (dur > 0.0) {
                if (a.loop) {
                    const double wrapped = std::fmod(a.time, dur);
                    a.time = wrapped < 0.0 ? wrapped + dur : wrapped;
                } else if (a.time >= dur) {
                    a.time = dur;
                    a.playing = false;
                }
            }
            changed = true;
        }
        if (!have_first) {
            first_time = a.time;
            have_first = true;
        }
    }
    if (changed) {
        recompute_layer_animation(layer);
    }
    return first_time;
}

int UiFlowRuntime::active_animation_count(int layer_index) const
{
    const int li = resolve_layer(layer_index);
    if (li < 0) {
        return 0;
    }
    return static_cast<int>(stack_[static_cast<std::size_t>(li)].active.size());
}

void UiFlowRuntime::recompute_layer_animation(Layer& layer)
{
    if (!layer.runtime) {
        return;
    }
    std::vector<ActiveAnimationRef> active;
    active.reserve(layer.active.size());
    for (const ActiveAnim& a : layer.active) {
        const WidgetAnimation* anim = find_animation(layer.animations, a.name);
        if (anim == nullptr) {
            continue;
        }
        ActiveAnimationRef ref;
        ref.animation = anim;
        ref.time_seconds = a.time;
        ref.speed = a.speed;
        ref.loop = a.loop;
        active.push_back(ref);
    }
    std::map<std::string, RenderTransformData> base_transforms;
    for (const WidgetNode& node : layer.runtime->model().nodes) {
        if (node.render_transform.present) {
            base_transforms[node.name] = node.render_transform;
        }
    }
    const LayerAnimationState state = sample_animation_state(active, base_transforms);
    layer.unresolved_anim_widgets.clear();
    apply_animation_state(*layer.runtime, state, &layer.prev_state,
                          &layer.unresolved_anim_widgets);
}

int UiFlowRuntime::arm_recovered_timers()
{
    timers_.clear();
    if (!loaded_) {
        return 0;
    }
    const JsonValue* timers = bindings_.find("timers");
    const JsonValue* sites = timers != nullptr ? timers->find("sites") : nullptr;
    if (sites == nullptr || !sites->is_array()) {
        return 0;
    }
    int created = 0;
    for (const JsonValue& site : sites->array_items) {
        if (!site.is_object()) {
            continue;
        }
        FlowTimer timer;
        timer.name = site.get_string("package", "") + ":" + site.get_string("function", "") +
                     ":" + site.get_string("delegate_var", "");
        timer.package = site.get_string("package", "");
        timer.function = site.get_string("function", "");
        timer.delegate_function = site.get_string("delegate_function", "");
        timer.looping = site.get_bool("looping", false);
        timer.max_once_per_frame = site.get_bool("max_once_per_frame", false);
        const JsonValue* time = site.find("time");
        if (time != nullptr && time->is_number()) {
            timer.interval = time->number_value;
            timer.interval_resolved = true;
            timer.time_source = "literal";
            timer.remaining = timer.interval;
            timer.active = timer.interval > 0.0;
        } else {
            timer.interval = 0.0;
            timer.interval_resolved = false;
            timer.time_source = time != nullptr && time->is_string()
                                    ? time->string_value
                                    : std::string("unresolved");
            timer.remaining = 0.0;
            timer.active = false;
            trace_.push_back("timer_unresolved_interval:" + timer.name + ":" +
                             timer.time_source);
        }
        if (!timer.name.empty()) {
            timers_.push_back(std::move(timer));
            ++created;
        }
    }
    return created;
}

bool UiFlowRuntime::set_timer(const std::string& name, double interval, bool looping,
                              bool max_once_per_frame)
{
    if (name.empty() || interval <= 0.0) {
        return false;
    }
    for (FlowTimer& t : timers_) {
        if (t.name == name) {
            t.interval = interval;
            t.remaining = interval;
            t.looping = looping;
            t.max_once_per_frame = max_once_per_frame;
            t.active = true;
            t.interval_resolved = true;
            t.time_source = "set_timer";
            return true;
        }
    }
    FlowTimer t;
    t.name = name;
    t.interval = interval;
    t.remaining = interval;
    t.looping = looping;
    t.max_once_per_frame = max_once_per_frame;
    t.active = true;
    t.interval_resolved = true;
    t.time_source = "set_timer";
    timers_.push_back(std::move(t));
    return true;
}

bool UiFlowRuntime::clear_timer(const std::string& name)
{
    for (FlowTimer& t : timers_) {
        if (t.name == name) {
            t.active = false;
            t.remaining = 0.0;
            return true;
        }
    }
    return false;
}

bool UiFlowRuntime::timer_valid(const std::string& name) const
{
    for (const FlowTimer& t : timers_) {
        if (t.name == name) {
            return t.active;
        }
    }
    return false;
}

int UiFlowRuntime::advance_timers(double seconds)
{
    if (seconds < 0.0) {
        return 0;
    }
    int total = 0;
    for (FlowTimer& t : timers_) {
        if (!t.active || t.interval <= 0.0) {
            continue;
        }
        t.remaining -= seconds;
        int fired = 0;
        while (t.active && t.remaining <= 1e-9 && fired < 100000) {
            ++t.fire_count;
            timer_events_.push_back("fire:" + t.name);
            ++total;
            ++fired;
            if (t.max_once_per_frame) {
                t.remaining = t.looping ? t.interval : 0.0;
                if (!t.looping) {
                    t.active = false;
                }
                break;
            }
            if (!t.looping) {
                t.remaining = 0.0;
                t.active = false;
                break;
            }
            t.remaining += t.interval;
        }
        if (t.remaining < 0.0) {
            t.remaining = 0.0;
        }
    }
    return total;
}

bool UiFlowRuntime::focus(const std::string& path, int layer_index)
{
    ScreenRuntime* rt = layer(layer_index);
    if (rt == nullptr) {
        return false;
    }
    return rt->focus_path(path);
}

bool UiFlowRuntime::move_focus(NavDirection dir, int layer_index)
{
    ScreenRuntime* rt = layer(layer_index);
    if (rt == nullptr) {
        return false;
    }
    return rt->move_focus(dir);
}

void UiFlowRuntime::clear_logs()
{
    trace_.clear();
    last_errors_.clear();
    external_urls_.clear();
    dispatch_log_.clear();
    timer_events_.clear();
    quit_requested_ = false;
}

bool UiFlowRuntime::execute_actions(const Rule& rule, const std::vector<JsonValue>& actions,
                                    const std::string& detail, FlowDispatchResult& result,
                                    int depth)
{
    for (const JsonValue& action : actions) {
        if (!execute_action(rule, action, detail, result, depth)) {
            return false;
        }
        if (!result.accepted) {
            break;
        }
    }
    return true;
}

bool UiFlowRuntime::execute_action(const Rule& rule, const JsonValue& action,
                                   const std::string& detail, FlowDispatchResult& result,
                                   int depth)
{
    const std::string op = action.get_string("op", "");
    const std::string target = action.get_string("target", "");
    std::string action_detail;
    bool ok = true;
    const auto record = [&](bool success, const std::string& note) {
        FlowActionRecord rec;
        rec.flow_id = rule.flow;
        rec.rule_id = rule.id;
        rec.op = op;
        rec.target = target;
        rec.detail = note;
        rec.ok = success;
        result.actions.push_back(std::move(rec));
    };

    if (op == "push") {
        std::string err;
        if (!push(target, &err)) {
            note_error("flow " + rule.id + " push " + target + ": " + err);
            result.reason = "action_failed:push:" + err;
            record(false, err);
            return false;
        }
        if (action.has("context")) {
            const std::string ctx = action.get_string("context", "");
            const std::string state_key = target == "choice_simple" ? "choice_context"
                                                                     : "confirm_context";
            set_state(state_key, StateValue::make_string(ctx));
            action_detail += " " + state_key + "=" + ctx;
        }
        if (action.has("message_key")) {
            const std::string key = action.get_string("message_key", "");
            std::string table = action.get_string("table", "");
            if (table.empty()) {
                table = "DA_LocalizeTextData_UI";
            }
            std::string text;
            if (!localize_key(table, key, &text, &err)) {
                note_error("flow " + rule.id + " push " + target + ": " + err);
                result.reason = "action_failed:locale:" + err;
                record(false, err);
                return false;
            }
            ScreenRuntime* rt = top();
            const JsonValue* info = screen_info(target);
            const std::string widget =
                info != nullptr ? info->get_string("message_widget", "") : std::string();
            if (rt == nullptr || widget.empty()) {
                const std::string msg =
                    "screen '" + target + "' has no message_widget binding for " + key;
                note_error("flow " + rule.id + ": " + msg);
                result.reason = "action_failed:message_widget:" + msg;
                record(false, msg);
                return false;
            }
            if (rt->find_node(widget) < 0 || !rt->set_text(widget, text)) {
                const std::string msg = "message widget '" + widget + "' not found on " + target;
                note_error("flow " + rule.id + ": " + msg);
                result.reason = "action_failed:message_widget:" + msg;
                record(false, msg);
                return false;
            }
            rt->set_visibility(widget, Visibility::Visible);
            if (info != nullptr && info->has("message_switcher")) {
                const std::string sw = info->get_string("message_switcher", "");
                const int sw_index = info->get_int("message_switcher_index", 0);
                if (!sw.empty()) {
                    rt->set_switcher_index(sw, sw_index);
                }
            }
            action_detail += " message_key=" + key + " text=" + text;
        }
        record(true, action_detail);
        return true;
    }
    if (op == "replace_root") {
        std::string err;
        if (!replace_root(target, &err)) {
            note_error("flow " + rule.id + " replace_root " + target + ": " + err);
            result.reason = "action_failed:replace_root:" + err;
            record(false, err);
            return false;
        }
        record(true, action_detail);
        return true;
    }
    if (op == "pop") {
        std::string err;
        if (!pop(&err)) {
            note_error("flow " + rule.id + " pop: " + err);
            result.reason = "action_failed:pop:" + err;
            record(false, err);
            return false;
        }
        record(true, action_detail);
        return true;
    }
    if (op == "present") {
        bool present = false;
        for (const Layer& l : stack_) {
            if (l.screen_id == target) {
                present = true;
                break;
            }
        }
        if (present) {
            record(true, "already_present");
            return true;
        }
        std::string err;
        if (!push(target, &err)) {
            note_error("flow " + rule.id + " present " + target + ": " + err);
            result.reason = "action_failed:present:" + err;
            record(false, err);
            return false;
        }
        record(true, "pushed");
        return true;
    }
    if (op == "set_state") {
        const JsonValue* value = action.find("value");
        if (value == nullptr || target.empty()) {
            ok = false;
            action_detail = "set_state missing target/value";
        } else {
            set_state_json(target, *value);
            action_detail = target;
        }
        record(ok, action_detail);
        return ok;
    }
    if (op == "clear_state") {
        clear_state(target);
        record(true, action_detail);
        return true;
    }
    if (op == "trace") {
        const std::string tdetail = action.has("detail") ? action.get_string("detail", "")
                                                         : detail;
        std::string line = "trace:" + target;
        if (!tdetail.empty()) {
            line += ":" + tdetail;
        }
        trace_.push_back(line);
        record(true, tdetail);
        return true;
    }
    if (op == "reject") {
        result.accepted = false;
        result.reason = target;
        record(true, "rejected:" + target);
        return true;
    }
    if (op == "launch_url") {
        external_urls_.push_back(target);
        trace_.push_back("launch_url:" + target);
        record(true, target);
        return true;
    }
    if (op == "dispatch") {
        if (depth + 1 > kMaxDispatchDepth) {
            const std::string msg = "dispatch depth exceeded at " + target;
            note_error("flow " + rule.id + ": " + msg);
            result.reason = "action_failed:" + msg;
            record(false, msg);
            return false;
        }
        const FlowDispatchResult inner = dispatch(target, detail);
        action_detail = "flow=" + inner.flow_id + " rule=" + inner.rule_id +
                        " accepted=" + (inner.accepted ? "true" : "false");
        if (!inner.accepted) {
            action_detail += " reason=" + inner.reason;
        }
        record(inner.accepted, action_detail);
        return true;
    }
    if (op == "focus") {
        const int li = resolve_layer(-1);
        if (li < 0) {
            const std::string msg = "focus: no layer on stack";
            note_error("flow " + rule.id + ": " + msg);
            result.reason = "action_failed:" + msg;
            record(false, msg);
            return false;
        }
        Layer* target_layer = &stack_[static_cast<std::size_t>(li)];
        if (target == "game_over.title_screen") {
            for (std::size_t i = stack_.size(); i > 0; --i) {
                Layer& candidate = stack_[i - 1];
                if (candidate.screen_id == "choice" || candidate.asset == "WB_Choise") {
                    target_layer = &candidate;
                    break;
                }
            }
        }
        bool focused = false;
        std::string resolved;
        if (target == "game_over.title_screen") {
            focused = target_layer->runtime->focus_first();
            if (focused && target_layer->runtime->focused() >= 0) {
                resolved = target_layer->runtime->model()
                               .nodes[static_cast<std::size_t>(
                                   target_layer->runtime->focused())]
                               .path;
            }
        } else {
            resolved = focus_with_descendant_fallback(*target_layer->runtime, target);
            focused = !resolved.empty();
        }
        if (!focused) {
            const std::string msg = "focus alias/path unresolved: " + target;
            note_error("flow " + rule.id + ": " + msg);
            result.reason = "action_failed:" + msg;
            record(false, msg);
            return false;
        }
        trace_.push_back("focus:" + target + ":" + resolved);
        action_detail = resolved;
        record(true, action_detail);
        return true;
    }
    if (op == "set_switcher_index") {
        const std::string path = action.get_string("path", "");
        const int index = action.get_int("index", 0);
        ScreenRuntime* rt = top();
        if (rt == nullptr || path.empty() || rt->find_node(path) < 0 ||
            !rt->set_switcher_index(path, index)) {
            const std::string msg = "set_switcher_index failed at '" + path + "'";
            note_error("flow " + rule.id + ": " + msg);
            result.reason = "action_failed:" + msg;
            record(false, msg);
            return false;
        }
        record(true, std::to_string(index));
        return true;
    }
    const std::string msg = "unsupported action op '" + op + "'";
    note_error("flow " + rule.id + ": " + msg);
    result.reason = "action_failed:" + msg;
    record(false, msg);
    return false;
}

FlowDispatchResult UiFlowRuntime::dispatch(const std::string& event, const std::string& detail)
{
    FlowDispatchResult result;
    result.event = event;
    result.detail = detail;
    if (!loaded_) {
        result.reason = "bindings_not_loaded";
        dispatch_log_.push_back(result);
        return result;
    }
    std::vector<std::string> rejected;
    for (const Rule& rule : rules_) {
        bool matches = false;
        for (const std::string& ev : rule.events) {
            if (ev == event) {
                matches = true;
                break;
            }
        }
        if (!matches) {
            continue;
        }
        std::string gerr;
        if (!eval_guard(rule.guard, &gerr)) {
            rejected.push_back(rule.id);
            continue;
        }
        result.accepted = true;
        result.flow_id = rule.flow;
        result.rule_id = rule.id;
        result.guard = rule.guard;
        if (!execute_actions(rule, rule.actions, detail, result, 0)) {
            if (result.reason.empty()) {
                result.reason = "action_failed";
            }
        }
        // Re-apply WB_Title state rules after accepted actions (e.g.
        // flow_09.yes clear_state has_save/has_challenge_save then pop).
        apply_title_state_to_layers_agent12(*this);
        result.stack_after = stack_screens();
        dispatch_log_.push_back(result);
        return result;
    }
    if (rejected.empty()) {
        result.reason = "unknown_event";
    } else {
        result.reason = "guard_rejected";
        for (std::size_t i = 0; i < rejected.size(); ++i) {
            result.reason += (i == 0 ? ":" : ",") + rejected[i];
        }
    }
    result.stack_after = stack_screens();
    dispatch_log_.push_back(result);
    return result;
}

}  // namespace dg::ui::flow

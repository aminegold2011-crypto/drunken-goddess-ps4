#include "ui/screens/x07_bundle.h"

#include <algorithm>

namespace dg::ui::screens {

namespace {

std::string jstr(const JsonValue& obj, const char* key, const std::string& def = {})
{
    return obj.get_string(key, def);
}

bool jbool(const JsonValue& obj, const char* key, bool def = false)
{
    return obj.get_bool(key, def);
}

int jint(const JsonValue& obj, const char* key, int def = 0)
{
    return obj.get_int(key, def);
}

void parse_text(const JsonValue& src, X07TextRef* out)
{
    if (!out) {
        return;
    }
    out->location = jstr(src, "location");
    out->scope = jstr(src, "scope");
    out->widget_path = jstr(src, "widget_path");
    out->property = jstr(src, "property");
    out->cdo_class = jstr(src, "cdo_class");
    out->cdo_struct = jstr(src, "cdo_struct");
    out->kind = jstr(src, "kind");
    out->history_type = jstr(src, "history_type");
    out->key = jstr(src, "key");
    out->table = jstr(src, "table");
    out->source_table = jstr(src, "source_table");
    out->name_space = jstr(src, "namespace");
    out->text = jstr(src, "text");
    out->source_string = jstr(src, "source_string");
    out->localized_string = jstr(src, "localized_string");
    out->culture_invariant_string = jstr(src, "culture_invariant_string");
    out->key_resolved = jbool(src, "key_resolved", false);
}

std::string text_key_id(const std::string& table, const std::string& key)
{
    return table + ":" + key;
}

}  // namespace

const X07Widget* X07Package::find_widget_by_path(const std::string& path) const
{
    for (const X07Widget& w : widgets) {
        if (w.path == path) {
            return &w;
        }
    }
    return nullptr;
}

const X07Widget* X07Package::find_widget_by_name(const std::string& name) const
{
    const X07Widget* found = nullptr;
    for (const X07Widget& w : widgets) {
        if (w.name == name) {
            if (found != nullptr) {
                return nullptr;  // ambiguous
            }
            found = &w;
        }
    }
    return found;
}

const X07Widget* X07Package::find_widget(const std::string& path_or_name) const
{
    if (path_or_name.empty()) {
        return nullptr;
    }
    if (const X07Widget* exact = find_widget_by_path(path_or_name)) {
        return exact;
    }
    if (path_or_name.find('/') != std::string::npos) {
        return nullptr;
    }
    return find_widget_by_name(path_or_name);
}

std::vector<const X07Widget*> X07Package::focusable_widgets() const
{
    std::vector<const X07Widget*> out;
    for (const X07Widget& w : widgets) {
        if (w.focusable) {
            out.push_back(&w);
        }
    }
    return out;
}

const X07DynamicBinding* X07Package::find_dynamic(const std::string& component,
                                                  const std::string& delegate) const
{
    for (const X07DynamicBinding& b : dynamic_bindings) {
        if (b.component == component && b.delegate == delegate) {
            return &b;
        }
    }
    return nullptr;
}

std::vector<const X07TextRef*> X07Package::texts_for_widget(const std::string& widget_path) const
{
    std::vector<const X07TextRef*> out;
    for (const X07TextRef& t : texts) {
        if (t.scope == "widget" && t.widget_path == widget_path) {
            out.push_back(&t);
        }
    }
    return out;
}

const X07TextRef* X07Package::find_text(const std::string& location) const
{
    for (const X07TextRef& t : texts) {
        if (t.location == location) {
            return &t;
        }
    }
    return nullptr;
}

bool X07Screen::contains_package(const std::string& asset_name) const
{
    return std::find(packages.begin(), packages.end(), asset_name) != packages.end();
}

bool X07Bundle::load_file(const std::string& path, std::string* error)
{
    JsonValue root;
    std::string parse_error;
    if (!load_json_file(path, &root, &parse_error)) {
        if (error) {
            *error = "failed to load x07 bundle '" + path + "': " + parse_error;
        }
        return false;
    }
    loaded_ = false;
    source_name_ = path;
    return parse_root(root, error);
}

bool X07Bundle::load_json_text(const std::string& json_text, const std::string& source_name,
                               std::string* error)
{
    JsonValue root;
    std::string parse_error;
    if (!parse_json(json_text, &root, &parse_error)) {
        if (error) {
            *error = "failed to parse x07 bundle '" + source_name + "': " + parse_error;
        }
        return false;
    }
    loaded_ = false;
    source_name_ = source_name;
    return parse_root(root, error);
}

bool X07Bundle::parse_root(const JsonValue& root, std::string* error)
{
    if (!root.is_object()) {
        if (error) {
            *error = "x07 bundle root is not an object";
        }
        return false;
    }
    const JsonValue* schema = root.find("schema");
    if (!schema || !schema->is_string()) {
        if (error) {
            *error = "x07 bundle is missing string 'schema'";
        }
        return false;
    }
    schema_ = schema->string_value;
    if (schema_ != "dgps4.ui_runtime_bundle/1") {
        if (error) {
            *error = "unsupported x07 bundle schema: " + schema_;
        }
        return false;
    }

    const JsonValue* screens = root.find("screens");
    const JsonValue* packages = root.find("packages");
    if (!screens || !screens->is_array() || !packages || !packages->is_object()) {
        if (error) {
            *error = "x07 bundle must contain 'screens' array and 'packages' object";
        }
        return false;
    }

    screens_.clear();
    screen_by_id_.clear();
    packages_.clear();
    package_order_.clear();
    text_keys_.clear();
    languages_.clear();
    widget_count_ = 0;
    text_count_ = 0;
    output_text_count_ = 0;
    dynamic_binding_count_ = 0;
    focusable_widget_count_ = 0;
    navigation_widget_count_ = 0;
    navigation_rules_extracted_count_ = 0;

    if (const JsonValue* loc = root.find("localization")) {
        if (loc->is_object()) {
            if (const JsonValue* langs = loc->find("languages")) {
                if (langs->is_array()) {
                    for (const JsonValue& l : langs->array_items) {
                        if (l.is_string()) {
                            languages_.push_back(l.string_value);
                        }
                    }
                }
            }
            if (const JsonValue* keys = loc->find("text_keys")) {
                if (keys->is_object()) {
                    for (const auto& kv : keys->object_items) {
                        const JsonValue& rec = kv.second;
                        X07TextRef t;
                        t.scope = "default";
                        t.kind = "string_table";
                        t.key = kv.first;
                        t.table = jstr(rec, "table");
                        t.name_space = jstr(rec, "namespace");
                        t.key_resolved = true;
                        if (!t.table.empty()) {
                            text_keys_[text_key_id(t.table, t.key)] = t;
                        }
                    }
                }
            }
        }
    }

    for (const JsonValue& s : screens->array_items) {
        if (!s.is_object()) {
            continue;
        }
        X07Screen screen;
        screen.id = jstr(s, "id");
        screen.order = jint(s, "order");
        screen.empty = jbool(s, "empty");
        auto read_strings = [&](const char* key, std::vector<std::string>* dst) {
            if (const JsonValue* arr = s.find(key)) {
                if (arr->is_array()) {
                    for (const JsonValue& v : arr->array_items) {
                        if (v.is_string()) {
                            dst->push_back(v.string_value);
                        }
                    }
                }
            }
        };
        read_strings("packages", &screen.packages);
        read_strings("primary_packages", &screen.primary_packages);
        read_strings("secondary_packages", &screen.secondary_packages);
        if (const JsonValue* totals = s.find("totals")) {
            if (totals->is_object()) {
                screen.widget_count = jint(*totals, "widgets");
                screen.text_count = jint(*totals, "texts");
            }
        }
        if (screen.id.empty()) {
            if (error) {
                *error = "x07 bundle screen entry has empty id";
            }
            return false;
        }
        screen_by_id_[screen.id] = screen;
        screens_.push_back(std::move(screen));
    }

    for (const auto& kv : packages->object_items) {
        const std::string& map_name = kv.first;
        const JsonValue& src = kv.second;
        if (!src.is_object()) {
            continue;
        }
        X07Package pkg;
        pkg.asset_name = jstr(src, "asset_name", map_name);
        if (pkg.asset_name.empty()) {
            pkg.asset_name = map_name;
        }
        pkg.package = jstr(src, "package");
        pkg.file = jstr(src, "file");
        pkg.runtime_path = jstr(src, "runtime_path");
        pkg.class_name = jstr(src, "class");
        pkg.parent_class = jstr(src, "parent_class");
        pkg.root_widget = jstr(src, "root_widget");
        pkg.root_widget_class = jstr(src, "root_widget_class");
        pkg.native_rooted = jbool(src, "native_rooted", false);
        if (const JsonValue* scr = src.find("screens")) {
            if (scr->is_object()) {
                if (const JsonValue* groups = scr->find("groups")) {
                    if (groups->is_array()) {
                        for (const JsonValue& g : groups->array_items) {
                            if (g.is_string()) {
                                pkg.screen_groups.push_back(g.string_value);
                            }
                        }
                    }
                }
                pkg.primary_screen = jstr(*scr, "primary");
            }
        }
        if (const JsonValue* widgets = src.find("widgets")) {
            if (widgets->is_array()) {
                for (const JsonValue& w : widgets->array_items) {
                    if (!w.is_object()) {
                        continue;
                    }
                    X07Widget out;
                    out.path = jstr(w, "path");
                    out.name = jstr(w, "name");
                    out.class_name = jstr(w, "class");
                    out.parent = jstr(w, "parent");
                    out.visibility = jstr(w, "visibility", "Visible");
                    out.depth = jint(w, "depth");
                    out.export_index = jint(w, "export_index");
                    if (const JsonValue* focus = w.find("focus")) {
                        if (focus->is_object()) {
                            out.focusable = jbool(*focus, "focusable", false);
                            out.focus_source = jstr(*focus, "source");
                            out.ui_nav = jbool(*focus, "ui_nav", false);
                        }
                    }
                    if (const JsonValue* children = w.find("children")) {
                        if (children->is_array()) {
                            for (const JsonValue& c : children->array_items) {
                                if (c.is_string()) {
                                    out.children.push_back(c.string_value);
                                }
                            }
                        }
                    }
                    if (const JsonValue* text = w.find("text")) {
                        if (text->is_object()) {
                            out.has_text = true;
                            parse_text(*text, &out.text);
                        }
                    }
                    if (const JsonValue* nav = w.find("navigation")) {
                        if (nav->is_object() && jbool(*nav, "present", false)) {
                            out.has_navigation = true;
                            out.navigation_rules_extracted = jbool(*nav, "rules_extracted", false);
                            ++navigation_widget_count_;
                            if (out.navigation_rules_extracted) {
                                ++navigation_rules_extracted_count_;
                            }
                        }
                    }
                    if (out.focusable) {
                        ++focusable_widget_count_;
                    }
                    ++widget_count_;
                    pkg.widgets.push_back(std::move(out));
                }
            }
        }
        if (const JsonValue* texts = src.find("texts")) {
            if (texts->is_array()) {
                for (const JsonValue& t : texts->array_items) {
                    if (!t.is_object()) {
                        continue;
                    }
                    X07TextRef out;
                    parse_text(t, &out);
                    ++text_count_;
                    if (out.kind == "string_table" && !out.key.empty() && !out.table.empty()) {
                        const std::string id = text_key_id(out.table, out.key);
                        if (text_keys_.find(id) == text_keys_.end()) {
                            X07TextRef key_ref;
                            key_ref.scope = "default";
                            key_ref.kind = "string_table";
                            key_ref.key = out.key;
                            key_ref.table = out.table;
                            key_ref.name_space = out.name_space;
                            key_ref.key_resolved = out.key_resolved;
                            text_keys_[id] = key_ref;
                        }
                    }
                    pkg.texts.push_back(std::move(out));
                }
            }
        }
        if (const JsonValue* dyn = src.find("dynamic_bindings")) {
            if (dyn->is_array()) {
                for (const JsonValue& group : dyn->array_items) {
                    if (!group.is_object()) {
                        continue;
                    }
                    const JsonValue* bindings = group.find("bindings");
                    if (!bindings || !bindings->is_array()) {
                        continue;
                    }
                    for (const JsonValue& b : bindings->array_items) {
                        if (!b.is_object()) {
                            continue;
                        }
                        X07DynamicBinding out;
                        out.array_property = jstr(b, "array_property");
                        out.component = jstr(b, "component");
                        out.delegate = jstr(b, "delegate");
                        out.function = jstr(b, "function");
                        if (!out.component.empty() || !out.delegate.empty() || !out.function.empty()) {
                            ++dynamic_binding_count_;
                            pkg.dynamic_bindings.push_back(std::move(out));
                        }
                    }
                }
            }
        }
        if (pkg.asset_name.empty()) {
            if (error) {
                *error = "x07 package has empty asset_name";
            }
            return false;
        }
        package_order_.push_back(pkg.asset_name);
        packages_[pkg.asset_name] = std::move(pkg);
    }

    if (screens_.empty() || packages_.empty()) {
        if (error) {
            *error = "x07 bundle contains no screens or no packages";
        }
        return false;
    }
    loaded_ = true;
    return true;
}

const X07Package* X07Bundle::find_package(const std::string& asset_name) const
{
    const auto it = packages_.find(asset_name);
    return it == packages_.end() ? nullptr : &it->second;
}

const X07Screen* X07Bundle::find_screen(const std::string& id) const
{
    const auto it = screen_by_id_.find(id);
    return it == screen_by_id_.end() ? nullptr : &it->second;
}

const X07TextRef* X07Bundle::find_text_by_key(const std::string& table, const std::string& key) const
{
    if (table.empty() || key.empty()) {
        return nullptr;
    }
    const auto it = text_keys_.find(text_key_id(table, key));
    return it == text_keys_.end() ? nullptr : &it->second;
}

const X07TextRef* X07Bundle::find_text_key_any(const std::string& key,
                                               std::string* table_out) const
{
    if (key.empty()) {
        return nullptr;
    }
    static const char* kTables[] = {"UI", "System", "Trick"};
    for (const char* table : kTables) {
        const X07TextRef* ref = find_text_by_key(table, key);
        if (ref != nullptr) {
            if (table_out) {
                *table_out = table;
            }
            return ref;
        }
    }
    for (const auto& kv : packages_) {
        for (const X07TextRef& t : kv.second.texts) {
            if (t.kind == "string_table" && t.key == key && !t.table.empty()) {
                if (table_out) {
                    *table_out = t.table;
                }
                return find_text_by_key(t.table, key);
            }
        }
    }
    return nullptr;
}

bool X07Bundle::has_text_key(const std::string& table, const std::string& key) const
{
    if (!table.empty()) {
        return find_text_by_key(table, key) != nullptr;
    }
    return find_text_key_any(key, nullptr) != nullptr;
}

}  // namespace dg::ui::screens

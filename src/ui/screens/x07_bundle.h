// Reader/index over the committed x07 runtime UI data bundle
// (analysis/ui/runtime/ui_layouts_bundle.json, schema dgps4.ui_runtime_bundle/1).
//
// Screen navigation in r13 resolves every screen/package/widget/text/dynamic
// delegate binding against this bundle instead of hard-coding layout paths.
// Only committed derived JSON is read; nothing here embeds game payloads.
#pragma once

#include <cstddef>
#include <string>
#include <unordered_map>
#include <vector>

#include "ui/runtime/ui_json.h"

namespace dg::ui::screens {

struct X07TextRef {
    std::string location;
    std::string scope;         // "widget" | "default" | ""
    std::string widget_path;
    std::string property;
    std::string cdo_class;
    std::string cdo_struct;
    std::string kind;          // string_table | literal | culture_invariant
    std::string history_type;
    std::string key;
    std::string table;         // logical table: UI | System | Trick
    std::string source_table;  // DA_LocalizeTextData_*
    std::string name_space;
    std::string text;
    std::string source_string;
    std::string localized_string;
    std::string culture_invariant_string;
    bool key_resolved = false;
};

struct X07Widget {
    std::string path;
    std::string name;
    std::string class_name;
    std::string parent;
    std::string visibility;
    int depth = 0;
    int export_index = 0;
    bool focusable = false;
    std::string focus_source;
    bool ui_nav = false;
    bool has_text = false;
    X07TextRef text;
    bool has_navigation = false;
    bool navigation_rules_extracted = false;
    std::vector<std::string> children;
};

struct X07DynamicBinding {
    std::string array_property;
    std::string component;
    std::string delegate;
    std::string function;
};

struct X07Package {
    std::string asset_name;
    std::string package;
    std::string file;
    std::string runtime_path;
    std::string class_name;
    std::string parent_class;
    std::string root_widget;
    std::string root_widget_class;
    bool native_rooted = false;
    std::vector<std::string> screen_groups;
    std::string primary_screen;
    std::vector<X07Widget> widgets;
    std::vector<X07TextRef> texts;
    std::vector<X07DynamicBinding> dynamic_bindings;

    const X07Widget* find_widget_by_path(const std::string& path) const;
    // Returns the widget only when `name` occurs exactly once in the package.
    const X07Widget* find_widget_by_name(const std::string& name) const;
    // Exact widget path first, then unique widget name.
    const X07Widget* find_widget(const std::string& path_or_name) const;
    std::vector<const X07Widget*> focusable_widgets() const;
    const X07DynamicBinding* find_dynamic(const std::string& component,
                                          const std::string& delegate) const;
    std::vector<const X07TextRef*> texts_for_widget(const std::string& widget_path) const;
    const X07TextRef* find_text(const std::string& location) const;
};

struct X07Screen {
    std::string id;
    int order = 0;
    bool empty = false;
    std::vector<std::string> packages;
    std::vector<std::string> primary_packages;
    std::vector<std::string> secondary_packages;
    int widget_count = 0;
    int text_count = 0;

    bool contains_package(const std::string& asset_name) const;
};

class X07Bundle {
public:
    bool load_file(const std::string& path, std::string* error = nullptr);
    bool load_json_text(const std::string& json_text, const std::string& source_name,
                        std::string* error = nullptr);

    bool loaded() const { return loaded_; }
    const std::string& source_name() const { return source_name_; }
    const std::string& schema() const { return schema_; }
    const std::vector<X07Screen>& screens() const { return screens_; }
    const std::vector<std::string>& package_order() const { return package_order_; }
    const std::unordered_map<std::string, X07Package>& packages() const { return packages_; }
    const std::vector<std::string>& languages() const { return languages_; }
    const std::unordered_map<std::string, X07TextRef>& localization_keys() const
    {
        return text_keys_;
    }

    const X07Package* find_package(const std::string& asset_name) const;
    const X07Screen* find_screen(const std::string& id) const;
    const X07TextRef* find_text_by_key(const std::string& table, const std::string& key) const;
    // Searches UI, System, Trick in that order when table is empty.
    const X07TextRef* find_text_key_any(const std::string& key, std::string* table_out = nullptr) const;
    bool has_text_key(const std::string& table, const std::string& key) const;

    std::size_t widget_count() const { return widget_count_; }
    std::size_t text_count() const { return text_count_; }
    std::size_t dynamic_binding_count() const { return dynamic_binding_count_; }
    std::size_t focusable_widget_count() const { return focusable_widget_count_; }
    std::size_t navigation_widget_count() const { return navigation_widget_count_; }
    std::size_t navigation_rules_extracted_count() const { return navigation_rules_extracted_count_; }
    std::size_t output_text_count() const { return output_text_count_; }

private:
    bool parse_root(const JsonValue& root, std::string* error);
    bool loaded_ = false;
    std::string source_name_;
    std::string schema_;
    std::vector<X07Screen> screens_;
    std::unordered_map<std::string, X07Screen> screen_by_id_;
    std::unordered_map<std::string, X07Package> packages_;
    std::vector<std::string> package_order_;
    std::unordered_map<std::string, X07TextRef> text_keys_;
    std::vector<std::string> languages_;
    std::size_t widget_count_ = 0;
    std::size_t text_count_ = 0;
    std::size_t output_text_count_ = 0;
    std::size_t dynamic_binding_count_ = 0;
    std::size_t focusable_widget_count_ = 0;
    std::size_t navigation_widget_count_ = 0;
    std::size_t navigation_rules_extracted_count_ = 0;
};

}  // namespace dg::ui::screens

// Catalog over the committed e06 extracted widget layouts (analysis/ui/layouts)
// and b06 UI inventory (analysis/ui/widget_inventory.json), plus localization
// tables extracted from the original game.
//
// Nothing here embeds game assets: only paths to committed derived JSON files
// under the repository are stored and lazily parsed.
#pragma once

#include <cstddef>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_model.h"

namespace dg::ui {

struct CatalogPackage {
    std::string asset_name;
    std::string package;
    std::string class_name;
    std::string parent_class;
    std::string file;
    std::string widget_output;
    int widgets = 0;
};

struct CatalogScreen {
    std::string id;
    int package_count = 0;
    std::vector<std::string> primary_assets;
};

struct CatalogInventoryInfo {
    std::string name;
    std::string package;
    std::string scope;
    std::string folder;
    std::string group;
    std::string role;
    std::string tier;
    std::string native_parent;
    int widget_tree_nodes = 0;
    int animations = 0;
};

class LocalizationStore {
public:
    static std::string normalize_table(const std::string& table);
    static std::string normalize_language(const std::string& language);

    // Loads one extracted DA_LocalizeTextData_*.json table (entries[].key /
    // entries[].texts{lang:string}). The table name is taken from `table` or
    // from the document's "name" field.
    bool load_table_file(const std::string& table, const std::string& path,
                         std::string* error = nullptr);

    // Loads DA_LocalizeTextData_<table>.json from `dir` for each requested
    // table. Returns true if at least one table loaded.
    int load_tables_from_dir(const std::string& dir,
                             const std::vector<std::string>& tables,
                             std::string* error = nullptr);

    // Loads the combined localization table (`data/localization/localization.json`:
    // entries keyed "TABLE.KEY" -> {locale: text}). Existing entries from the
    // per-table files are preserved (emplace) so the extracted tables stay
    // authoritative; this fills in namespaces that only exist in the combined
    // artifact (SYS_05BTN_SET, SYS_VERSION, SYS_05TRK, ...).
    bool load_combined_file(const std::string& path, std::string* error = nullptr);

    // Exact locale match, falling back to "en" when the requested locale is
    // missing. Returns an empty string when table/key/text are absent. If the
    // exact table has no such key, all loaded tables are searched by key so
    // widgets whose FText table path is generic (DA_LocalizeTextData_UI) still
    // find their namespace entry (e.g. SYS_05BTN_SET_000 -> "SETTINGS").
    std::string resolve(const std::string& table, const std::string& key,
                        const std::string& language) const;

    bool has_key(const std::string& table, const std::string& key) const;
    std::size_t entry_count(const std::string& table) const;
    std::size_t table_count() const { return tables_.size(); }

private:
    struct Entry {
        std::unordered_map<std::string, std::string> texts;  // normalized locale -> UTF-8
    };
    // normalized table -> key -> Entry
    std::unordered_map<std::string, std::unordered_map<std::string, Entry>> tables_;
};

// Resolves an FText-like TextSpec: localized table string (if table loaded),
// then source_string, text, localized_string, culture_invariant_string, key.
std::string resolve_ftext_text(const TextSpec& spec, const LocalizationStore* localization,
                               const std::string& language);

struct InstantiateOptions {
    std::string language = "en";
    bool expand_embedded = true;
    int max_expand_depth = 8;
    int max_nodes = 2048;
};

class WidgetCatalog {
public:
    bool load_repo(const std::string& repo_root, std::string* error = nullptr);
    bool load_layouts(const std::string& layouts_dir, std::string* error = nullptr);
    bool load_inventory(const std::string& inventory_path, std::string* error = nullptr);
    bool load_text_tables(const std::string& text_dir,
                          const std::vector<std::string>& tables = {"UI", "System"},
                          std::string* error = nullptr);

    bool loaded() const { return !packages_.empty(); }
    const std::vector<CatalogPackage>& packages() const { return packages_; }
    const std::vector<CatalogScreen>& screens() const { return screens_; }
    const CatalogPackage* find_package(const std::string& asset_name_or_class) const;
    const CatalogScreen* find_screen(const std::string& id) const;

    // Entry widget asset for a screen group. Uses an explicit curated mapping
    // for the main shipped screens and otherwise picks the primary package
    // with the most widget nodes.
    std::string entry_asset_for_screen(const std::string& group_id) const;

    // Lazily reads and caches widgets/<widget_output> JSON. The returned
    // pointer stays valid for the lifetime of the catalog.
    const JsonValue* document(const std::string& asset_name, std::string* error = nullptr);

    const CatalogInventoryInfo* inventory_info(const std::string& asset_name) const;
    const std::unordered_map<std::string, CatalogInventoryInfo>& inventory() const
    {
        return inventory_;
    }

    LocalizationStore& localization() { return localization_; }
    const LocalizationStore& localization() const { return localization_; }

    std::size_t loaded_document_count() const { return documents_.size(); }
    const std::vector<std::string>& warnings() const { return warnings_; }
    const std::string& layouts_dir() const { return layouts_dir_; }

private:
    std::string layouts_dir_;
    std::vector<CatalogPackage> packages_;
    std::vector<CatalogScreen> screens_;
    std::unordered_map<std::string, std::size_t> package_by_name_;
    std::unordered_map<std::string, std::size_t> screen_by_id_;
    std::unordered_map<std::string, std::shared_ptr<JsonValue>> documents_;
    std::unordered_map<std::string, std::string> document_errors_;
    std::unordered_map<std::string, CatalogInventoryInfo> inventory_;
    LocalizationStore localization_;
    std::vector<std::string> warnings_;
};

// Instantiates an extracted widget document as an executable ScreenModel.
// Embedded UserWidget classes (e.g. WB_UINavButton_UseImage_C) are expanded
// from their own extracted documents when `options.expand_embedded` is true.
bool instantiate_extracted_widget(WidgetCatalog& catalog, const std::string& asset_name,
                                  const InstantiateOptions& options, ScreenModel* out,
                                  std::string* error = nullptr);

}  // namespace dg::ui

#include "ui/runtime/ui_catalog.h"

#include <algorithm>
#include <cctype>

namespace dg::ui {

namespace {

std::string strip_c_suffix(const std::string& name)
{
    if (name.size() > 2 && name.compare(name.size() - 2, 2, "_C") == 0) {
        return name.substr(0, name.size() - 2);
    }
    return name;
}

std::string join_path(const std::string& a, const std::string& b)
{
    if (a.empty()) {
        return b;
    }
    if (a.back() == '/' || a.back() == '\\') {
        return a + b;
    }
    return a + "/" + b;
}

void set_error(std::string* error, const std::string& message)
{
    if (error) {
        *error = message;
    }
}

}  // namespace

std::string LocalizationStore::normalize_table(const std::string& table)
{
    static const std::string kPrefix = "DA_LocalizeTextData_";
    if (table.compare(0, kPrefix.size(), kPrefix) == 0) {
        return table.substr(kPrefix.size());
    }
    return table;
}

std::string LocalizationStore::normalize_language(const std::string& language)
{
    std::string out;
    out.reserve(language.size());
    for (char c : language) {
        if (c == '_') {
            out.push_back('-');
        } else {
            out.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(c))));
        }
    }
    return out;
}

bool LocalizationStore::load_table_file(const std::string& table, const std::string& path,
                                        std::string* error)
{
    JsonValue doc;
    std::string err;
    if (!load_json_file(path, &doc, &err)) {
        set_error(error, err);
        return false;
    }
    if (!doc.is_object()) {
        set_error(error, path + ": localization table is not an object");
        return false;
    }
    const JsonValue* entries = doc.find("entries");
    if (!entries || !entries->is_array()) {
        set_error(error, path + ": localization table missing entries array");
        return false;
    }
    std::string table_name = table;
    if (table_name.empty()) {
        table_name = doc.get_string("name");
    }
    if (table_name.empty()) {
        set_error(error, path + ": cannot determine localization table name");
        return false;
    }
    table_name = normalize_table(table_name);
    auto& key_map = tables_[table_name];
    std::size_t parsed = 0;
    for (const JsonValue& entry : entries->array_items) {
        if (!entry.is_object()) {
            continue;
        }
        const std::string key = entry.get_string("key");
        if (key.empty()) {
            continue;
        }
        Entry e;
        if (const JsonValue* texts = entry.find("texts")) {
            if (texts->is_object()) {
                for (const auto& kv : texts->object_items) {
                    if (kv.second.is_string()) {
                        e.texts[normalize_language(kv.first)] = kv.second.string_value;
                    }
                }
            }
        }
        key_map[key] = std::move(e);
        ++parsed;
    }
    if (parsed == 0) {
        set_error(error, path + ": localization table has no usable entries");
        return false;
    }
    return true;
}

int LocalizationStore::load_tables_from_dir(const std::string& dir,
                                            const std::vector<std::string>& tables,
                                            std::string* error)
{
    int loaded = 0;
    std::string last_error;
    for (const std::string& raw : tables) {
        const std::string table = normalize_table(raw);
        const std::string path = join_path(dir, "DA_LocalizeTextData_" + table + ".json");
        std::string err;
        if (load_table_file(table, path, &err)) {
            ++loaded;
        } else {
            last_error = err;
        }
    }
    if (loaded == 0 && error) {
        *error = last_error.empty() ? "no localization tables loaded" : last_error;
    }
    return loaded;
}

bool LocalizationStore::load_combined_file(const std::string& path, std::string* error)
{
    JsonValue doc;
    std::string err;
    if (!load_json_file(path, &doc, &err)) {
        set_error(error, err);
        return false;
    }
    const JsonValue* entries = doc.find("entries");
    if (!doc.is_object() || !entries || !entries->is_object()) {
        set_error(error, path + ": combined localization file has no entries object");
        return false;
    }
    std::size_t parsed = 0;
    for (const auto& kv : entries->object_items) {
        const std::size_t dot = kv.first.find('.');
        if (dot == std::string::npos || dot == 0 || dot + 1 >= kv.first.size() ||
            !kv.second.is_object()) {
            continue;
        }
        const std::string table = normalize_table(kv.first.substr(0, dot));
        const std::string key = kv.first.substr(dot + 1);
        Entry e;
        for (const auto& tkv : kv.second.object_items) {
            if (tkv.second.is_string()) {
                e.texts[normalize_language(tkv.first)] = tkv.second.string_value;
            }
        }
        if (!e.texts.empty()) {
            tables_[table].emplace(key, std::move(e));
            ++parsed;
        }
    }
    if (parsed == 0) {
        set_error(error, path + ": combined localization file has no usable entries");
        return false;
    }
    return true;
}

std::string LocalizationStore::resolve(const std::string& table, const std::string& key,
                                       const std::string& language) const
{
    if (key.empty()) {
        return {};
    }
    const std::string lang = normalize_language(language.empty() ? "en" : language);
    const auto pick = [&lang](const Entry& entry) -> std::string {
        const auto it = entry.texts.find(lang);
        if (it != entry.texts.end()) {
            return it->second;
        }
        if (lang != "en") {
            const auto en = entry.texts.find("en");
            if (en != entry.texts.end()) {
                return en->second;
            }
        }
        return {};
    };
    const auto t = tables_.find(normalize_table(table));
    if (t != tables_.end()) {
        const auto k = t->second.find(key);
        if (k != t->second.end()) {
            const std::string text = pick(k->second);
            if (!text.empty()) {
                return text;
            }
        }
    }
    // Fallback: the widget extractor records a generic table path for some
    // FTexts whose strings live under a different locres namespace; search the
    // remaining loaded tables for the exact key.
    for (const auto& tv : tables_) {
        if (t != tables_.end() && &tv == &*t) {
            continue;
        }
        const auto k = tv.second.find(key);
        if (k != tv.second.end()) {
            const std::string text = pick(k->second);
            if (!text.empty()) {
                return text;
            }
        }
    }
    return {};
}

bool LocalizationStore::has_key(const std::string& table, const std::string& key) const
{
    const auto t = tables_.find(normalize_table(table));
    if (t == tables_.end()) {
        return false;
    }
    return t->second.find(key) != t->second.end();
}

std::size_t LocalizationStore::entry_count(const std::string& table) const
{
    const auto t = tables_.find(normalize_table(table));
    return t == tables_.end() ? 0 : t->second.size();
}

std::string resolve_ftext_text(const TextSpec& spec, const LocalizationStore* localization,
                               const std::string& language)
{
    if (!spec.key.empty() && localization) {
        const std::string localized = localization->resolve(spec.table, spec.key, language);
        if (!localized.empty()) {
            return localized;
        }
    }
    if (!spec.source_string.empty()) {
        return spec.source_string;
    }
    if (!spec.text.empty()) {
        return spec.text;
    }
    if (!spec.localized_string.empty()) {
        return spec.localized_string;
    }
    if (!spec.culture_invariant_string.empty()) {
        return spec.culture_invariant_string;
    }
    if (!spec.key.empty()) {
        return spec.key;
    }
    return spec.source_string;
}

bool WidgetCatalog::load_repo(const std::string& repo_root, std::string* error)
{
    const std::string layouts = join_path(repo_root, "analysis/ui/layouts");
    if (!load_layouts(layouts, error)) {
        return false;
    }
    std::string inv_error;
    if (!load_inventory(join_path(repo_root, "analysis/ui/widget_inventory.json"), &inv_error)) {
        warnings_.push_back("inventory: " + inv_error);
    }
    std::string loc_error;
    if (!load_text_tables(join_path(repo_root, "analysis/gameplay/extracted/text"),
                          {"UI", "System"}, &loc_error)) {
        warnings_.push_back("localization: " + loc_error);
    }
    std::string combined_error;
    const std::string combined = join_path(repo_root, "data/localization/localization.json");
    if (!localization_.load_combined_file(combined, &combined_error)) {
        warnings_.push_back("localization combined: " + combined_error);
    }
    return true;
}

bool WidgetCatalog::load_layouts(const std::string& layouts_dir, std::string* error)
{
    layouts_dir_ = layouts_dir;
    packages_.clear();
    screens_.clear();
    package_by_name_.clear();
    screen_by_id_.clear();
    documents_.clear();
    document_errors_.clear();

    const std::string index_path = join_path(layouts_dir, "index.json");
    JsonValue index;
    std::string err;
    if (!load_json_file(index_path, &index, &err)) {
        set_error(error, err);
        return false;
    }
    if (!index.is_object() || index.get_string("schema") != "dgps4.ui_layout_index/1") {
        set_error(error, index_path + ": expected schema dgps4.ui_layout_index/1");
        return false;
    }
    const JsonValue* packages = index.find("packages");
    if (!packages || !packages->is_array()) {
        set_error(error, index_path + ": missing packages array");
        return false;
    }
    for (const JsonValue& p : packages->array_items) {
        if (!p.is_object()) {
            continue;
        }
        CatalogPackage pkg;
        pkg.asset_name = p.get_string("asset_name");
        pkg.package = p.get_string("package");
        pkg.class_name = p.get_string("class");
        pkg.parent_class = p.get_string("parent_class");
        pkg.file = p.get_string("file");
        pkg.widget_output = p.get_string("widget_output");
        if (const JsonValue* counts = p.find("counts")) {
            pkg.widgets = counts->get_int("widgets", 0);
        }
        if (pkg.asset_name.empty() || pkg.widget_output.empty()) {
            continue;
        }
        package_by_name_.emplace(strip_c_suffix(pkg.asset_name), packages_.size());
        packages_.push_back(std::move(pkg));
    }
    if (packages_.empty()) {
        set_error(error, index_path + ": no widget packages listed");
        return false;
    }

    const std::string screens_path = join_path(layouts_dir, "screens.json");
    JsonValue screens_doc;
    if (load_json_file(screens_path, &screens_doc, &err) && screens_doc.is_object() &&
        screens_doc.get_string("schema") == "dgps4.ui_layout_screens/1") {
        if (const JsonValue* screens = screens_doc.find("screens")) {
            if (screens->is_array()) {
                for (const JsonValue& s : screens->array_items) {
                    if (!s.is_object()) {
                        continue;
                    }
                    CatalogScreen screen;
                    screen.id = s.get_string("id");
                    screen.package_count = s.get_int("package_count", 0);
                    if (const JsonValue* prim = s.find("primary_packages")) {
                        if (prim->is_array()) {
                            for (const JsonValue& pe : prim->array_items) {
                                std::string name;
                                if (pe.is_string()) {
                                    name = pe.string_value;
                                } else if (pe.is_object()) {
                                    name = pe.get_string("asset_name");
                                }
                                if (!name.empty()) {
                                    screen.primary_assets.push_back(name);
                                }
                            }
                        }
                    }
                    if (!screen.id.empty()) {
                        screen_by_id_.emplace(screen.id, screens_.size());
                        screens_.push_back(std::move(screen));
                    }
                }
            }
        }
    } else {
        warnings_.push_back("screens.json unavailable or invalid: " + err);
    }
    return true;
}

bool WidgetCatalog::load_inventory(const std::string& inventory_path, std::string* error)
{
    JsonValue doc;
    std::string err;
    if (!load_json_file(inventory_path, &doc, &err)) {
        set_error(error, err);
        return false;
    }
    if (!doc.is_object() || doc.get_string("schema") != "dgps4.ui_inventory/1") {
        set_error(error, inventory_path + ": expected schema dgps4.ui_inventory/1");
        return false;
    }
    const JsonValue* widgets = doc.find("widgets");
    if (!widgets || !widgets->is_array()) {
        set_error(error, inventory_path + ": missing widgets array");
        return false;
    }
    inventory_.clear();
    for (const JsonValue& w : widgets->array_items) {
        if (!w.is_object()) {
            continue;
        }
        CatalogInventoryInfo info;
        info.name = w.get_string("name");
        info.package = w.get_string("package");
        info.scope = w.get_string("scope");
        info.folder = w.get_string("folder");
        info.group = w.get_string("group");
        info.role = w.get_string("role");
        info.tier = w.get_string("reconstruction_tier");
        info.native_parent = w.get_string("native_parent");
        if (const JsonValue* counts = w.find("counts")) {
            info.widget_tree_nodes = counts->get_int("widget_tree_nodes", 0);
            info.animations = counts->get_int("animations", 0);
        }
        if (!info.name.empty()) {
            inventory_[info.name] = std::move(info);
        }
    }
    return true;
}

bool WidgetCatalog::load_text_tables(const std::string& text_dir,
                                     const std::vector<std::string>& tables,
                                     std::string* error)
{
    const int loaded = localization_.load_tables_from_dir(text_dir, tables, error);
    return loaded > 0;
}

const CatalogPackage* WidgetCatalog::find_package(const std::string& asset_name_or_class) const
{
    const auto it = package_by_name_.find(strip_c_suffix(asset_name_or_class));
    if (it == package_by_name_.end()) {
        return nullptr;
    }
    return &packages_[it->second];
}

const CatalogScreen* WidgetCatalog::find_screen(const std::string& id) const
{
    const auto it = screen_by_id_.find(id);
    if (it == screen_by_id_.end()) {
        return nullptr;
    }
    return &screens_[it->second];
}

std::string WidgetCatalog::entry_asset_for_screen(const std::string& group_id) const
{
    static const std::unordered_map<std::string, std::string> kEntry = {
        {"title", "WB_Title"},
        {"boot", "WB_Boot"},
        {"main_hud", "WB_MainGame"},
        {"bar_drink", "WB_MainGame_Board"},
        {"result", "WB_MainGame_DrinkResult"},
        {"game_menu", "WB_GameMenu"},
        {"settings", "WB_Setting"},
        {"game_over", "WB_GameOver"},
        {"ending", "WB_Ending"},
        {"choice", "WB_Choise"},
        {"comic", "WB_ComicEvent"},
        {"tips", "WB_TipsList"},
        {"search_mode", "WB_SearchMode"},
    };
    const auto curated = kEntry.find(group_id);
    if (curated != kEntry.end() && find_package(curated->second)) {
        return curated->second;
    }
    const CatalogScreen* screen = find_screen(group_id);
    if (!screen) {
        return {};
    }
    std::string best;
    int best_widgets = -1;
    for (const std::string& asset : screen->primary_assets) {
        const CatalogPackage* p = find_package(asset);
        if (!p) {
            continue;
        }
        if (p->widgets > best_widgets) {
            best_widgets = p->widgets;
            best = p->asset_name;
        }
    }
    return best;
}

const JsonValue* WidgetCatalog::document(const std::string& asset_name, std::string* error)
{
    const std::string name = strip_c_suffix(asset_name);
    const auto cached = documents_.find(name);
    if (cached != documents_.end()) {
        return cached->second.get();
    }
    const CatalogPackage* pkg = find_package(name);
    if (!pkg) {
        set_error(error, "unknown widget asset: " + asset_name);
        return nullptr;
    }
    const auto failed = document_errors_.find(name);
    if (failed != document_errors_.end()) {
        set_error(error, failed->second);
        return nullptr;
    }
    const std::string path = join_path(layouts_dir_, pkg->widget_output);
    auto doc = std::make_shared<JsonValue>();
    std::string err;
    if (!load_json_file(path, doc.get(), &err)) {
        document_errors_[name] = err;
        set_error(error, err);
        return nullptr;
    }
    documents_[name] = doc;
    return doc.get();
}

const CatalogInventoryInfo* WidgetCatalog::inventory_info(const std::string& asset_name) const
{
    const auto it = inventory_.find(strip_c_suffix(asset_name));
    if (it == inventory_.end()) {
        return nullptr;
    }
    return &it->second;
}

}  // namespace dg::ui

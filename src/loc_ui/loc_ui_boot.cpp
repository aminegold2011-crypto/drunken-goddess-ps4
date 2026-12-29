#include "loc_ui/loc_ui_boot.h"

#include <utility>

namespace dg::loc_ui {
namespace {

const UiLanguage* find_ui(const LocUiRuntime& runtime, std::string_view id) {
  for (const UiLanguage& lang : runtime.languages()) {
    if (lang.id == id) {
      return &lang;
    }
  }
  return nullptr;
}

}  // namespace

std::vector<BootLanguageBinding> boot_language_bindings(
    const LocUiRuntime& runtime) {
  std::vector<BootLanguageBinding> out;
  if (!runtime.loaded()) {
    return out;
  }
  const auto& boot_langs = dg::gameplay::boot::supported_languages();
  out.reserve(boot_langs.size());
  for (std::size_t i = 0; i < boot_langs.size(); ++i) {
    BootLanguageBinding row;
    row.order = static_cast<int>(i);
    row.boot_code = std::string(boot_langs[i].code);
    row.display_key = std::string(boot_langs[i].display_key);
    const std::string ui_id = runtime.resolve_language_id(row.boot_code);
    const UiLanguage* lang = ui_id.empty() ? nullptr : find_ui(runtime, ui_id);
    if (lang != nullptr) {
      row.ui_language_id = lang->id;
      row.table_key = lang->key;
      row.ui_label = lang->ui_label;
      const dg::text::LookupResult result =
          runtime.localizer().lookup(lang->key, lang->table_code);
      row.label_found = result.found;
      row.resolved_label = result.text;
      row.resolved_language = result.resolved_language;
      row.fallback_index = result.fallback_index;
    }
    const dg::gameplay::boot::BootLanguage* boot_lang =
        dg::gameplay::boot::find_language(row.boot_code);
    row.boot_language_found =
        boot_lang != nullptr &&
        boot_lang->display_key == row.display_key &&
        dg::gameplay::boot::language_index(row.boot_code) == row.order;
    row.matches_boot =
        row.boot_language_found && lang != nullptr && row.label_found &&
        row.resolved_language == lang->table_code && row.fallback_index == 0 &&
        row.resolved_label == row.ui_label &&
        lang->bare_key == row.display_key &&
        lang->supported_language_culture == row.boot_code &&
        lang->order == row.order;
    out.push_back(std::move(row));
  }
  return out;
}

bool boot_languages_match(const LocUiRuntime& runtime) {
  const std::vector<BootLanguageBinding> bindings =
      boot_language_bindings(runtime);
  if (bindings.size() != 15) {
    return false;
  }
  for (const BootLanguageBinding& row : bindings) {
    if (!row.matches_boot) {
      return false;
    }
  }
  return true;
}

std::string boot_language_code_for(const LocUiRuntime& runtime,
                                   std::string_view ui_language_id) {
  const std::string ui_id = runtime.resolve_language_id(ui_language_id);
  if (ui_id.empty()) {
    return std::string();
  }
  const UiLanguage* lang = find_ui(runtime, ui_id);
  if (lang == nullptr) {
    return std::string();
  }
  return lang->supported_language_culture.empty()
             ? lang->id
             : lang->supported_language_culture;
}

BootNotice resolve_boot_notice(const LocUiRuntime& runtime,
                               std::string_view key,
                               std::string_view ui_language) {
  BootNotice notice;
  notice.requested_key = key.empty() ? std::string("SYS_STARTUP_000")
                                     : std::string(key);
  if (!runtime.loaded()) {
    return notice;
  }
  const UiLanguage* lang = nullptr;
  if (ui_language.empty()) {
    lang = &runtime.selected_language_info();
  } else {
    const std::string ui_id = runtime.resolve_language_id(ui_language);
    if (!ui_id.empty()) {
      lang = find_ui(runtime, ui_id);
    }
  }
  if (lang == nullptr) {
    lang = &runtime.default_language_info();
  }
  if (lang == nullptr) {
    return notice;
  }
  notice.ui_language_id = lang->id;
  notice.table_code = lang->table_code;
  const dg::text::LookupResult result =
      runtime.localizer().lookup(notice.requested_key, lang->table_code);
  notice.found = result.found;
  notice.resolved_key = result.resolved_key;
  notice.text = result.text;
  notice.resolved_language = result.resolved_language;
  notice.fallback_index = result.fallback_index;
  return notice;
}

bool apply_boot_language(LocUiRuntime& runtime,
                         std::string_view boot_language_code) {
  const std::string ui_id = runtime.resolve_language_id(boot_language_code);
  if (ui_id.empty()) {
    return false;
  }
  return runtime.select_language(ui_id);
}

bool set_boot_saved_language(const LocUiRuntime& runtime,
                             std::string_view ui_language_id,
                             dg::gameplay::boot::BootSystemData* data) {
  if (data == nullptr) {
    return false;
  }
  const std::string code = boot_language_code_for(runtime, ui_language_id);
  if (code.empty()) {
    return false;
  }
  data->has_saved_language = true;
  data->language_code = code;
  return true;
}

std::string boot_saved_language_ui_id(
    const LocUiRuntime& runtime,
    const dg::gameplay::boot::BootSystemData& data) {
  if (!data.has_saved_language || data.language_code.empty()) {
    return std::string();
  }
  return runtime.resolve_language_id(data.language_code);
}

dg::gameplay::boot::BootCallbacks make_boot_callbacks(LocUiRuntime& runtime) {
  dg::gameplay::boot::BootCallbacks callbacks;
  callbacks.apply_language = [&runtime](std::string_view language_code) {
    return apply_boot_language(runtime, language_code);
  };
  return callbacks;
}

BootRuntimeBinding configure_boot_runtime(
    LocUiRuntime& runtime, dg::gameplay::boot::BootOptions* options,
    dg::gameplay::boot::BootConfig* config) {
  BootRuntimeBinding out;
  if (options == nullptr) {
    out.error = "configure_boot_runtime: options must not be null";
    return out;
  }
  if (!runtime.loaded()) {
    out.error = "configure_boot_runtime: localization runtime is not loaded";
    return out;
  }
  out.language_count = runtime.languages().size();
  out.languages_match = boot_languages_match(runtime);
  if (!out.languages_match) {
    out.error =
        "configure_boot_runtime: boot language table does not match the "
        "localization index";
    return out;
  }
  if (config != nullptr) {
    std::string config_error;
    if (!dg::gameplay::boot::validate_boot_config(*config, &config_error)) {
      out.error = "configure_boot_runtime: invalid boot config: " + config_error;
      return out;
    }
  }

  std::string initial;
  if (!options->system_language_code.empty()) {
    initial = runtime.resolve_language_id(options->system_language_code);
  }
  if (initial.empty() && config != nullptr &&
      !config->default_language.empty()) {
    initial = runtime.resolve_language_id(config->default_language);
  }
  if (initial.empty()) {
    initial = runtime.selected_language();
  }
  if (initial.empty() || !runtime.select_language(initial)) {
    out.error = "configure_boot_runtime: cannot select an initial language";
    return out;
  }
  out.initial_ui_language = runtime.selected_language();
  out.initial_boot_code = boot_language_code_for(runtime, out.initial_ui_language);

  // b18 WB_Boot binds TextBlock_Heading/TextBlock_Body to two localized keys
  // (SYS_ATTENTION_010 / SYS_ATTENTION_020 by default) in BootConfig.
  const dg::gameplay::boot::BootConfig defaults;
  const std::string heading_key =
      (config != nullptr && !config->notice_heading_key.empty())
          ? config->notice_heading_key
          : defaults.notice_heading_key;
  const std::string body_key =
      (config != nullptr && !config->notice_body_key.empty())
          ? config->notice_body_key
          : defaults.notice_body_key;
  out.heading_notice =
      resolve_boot_notice(runtime, heading_key, out.initial_ui_language);
  if (!out.heading_notice.found) {
    out.error = "configure_boot_runtime: boot notice heading key \"" +
                heading_key + "\" is missing from the localization table";
    return out;
  }
  out.body_notice =
      resolve_boot_notice(runtime, body_key, out.initial_ui_language);
  if (!out.body_notice.found) {
    out.error = "configure_boot_runtime: boot notice body key \"" + body_key +
                "\" is missing from the localization table";
    return out;
  }
  out.notice = out.body_notice;
  out.notice.requested_key = heading_key + " + " + body_key;
  out.notice.resolved_key =
      out.heading_notice.resolved_key + " + " + out.body_notice.resolved_key;
  out.notice.text = out.heading_notice.text + "\n\n" + out.body_notice.text;
  options->notice_text = out.notice.text;
  out.ok = true;
  return out;
}

}  // namespace dg::loc_ui

// r22 optional bridge between dg::loc_ui and the g06 boot sequence.
//
// Keeps the core loc_ui library free of any boot dependency while giving the
// boot flow a checked path to:
//   * verify the g06 15-language table (`SYS_05BTN_LNG_000..140`) against the
//     localization index labels and font language mapping;
//   * resolve the localized WB_Boot notice heading/body keys from the b18
//     BootConfig (`SYS_ATTENTION_010` / `SYS_ATTENTION_020` by default);
//   * apply a boot/save/system language code to the runtime (`es-ES` -> `es`);
//   * seed a BootOptions/BootConfig pair and build BootCallbacks wired to the
//     runtime's language switcher.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/boot_sequence.h"
#include "loc_ui/loc_ui_runtime.h"

namespace dg::loc_ui {

// One row joining the g06 supported-language table with the localization index.
struct BootLanguageBinding {
  int order = 0;                        // 0..14 (boot and index order)
  std::string ui_language_id;           // runtime UI id, e.g. "es"
  std::string boot_code;                // g06 culture tag, e.g. "es-ES"
  std::string display_key;              // g06 bare key, e.g. "SYS_05BTN_LNG_080"
  std::string table_key;                // qualified table key
  std::string ui_label;                 // index ui_label
  std::string resolved_label;           // label resolved through dg::text
  std::string resolved_language;        // table language that supplied it
  std::size_t fallback_index = 0;
  bool label_found = false;
  bool boot_language_found = false;     // boot::find_language(boot_code)
  bool matches_boot = false;            // code/key/label agree with g06 + index
};

// Returns one binding per g06 supported language, in g06 order. When the
// runtime is not loaded, returns an empty vector.
std::vector<BootLanguageBinding> boot_language_bindings(const LocUiRuntime& runtime);
// True when there are 15 bindings and every binding matches_boot.
bool boot_languages_match(const LocUiRuntime& runtime);

// Canonical g06/save culture tag for a runtime UI language id ("es" -> "es-ES",
// "zh-Hans" -> "zh-Hans"); empty when the id is not supported.
std::string boot_language_code_for(const LocUiRuntime& runtime,
                                   std::string_view ui_language_id);

struct BootNotice {
  bool found = false;
  std::string requested_key;
  std::string resolved_key;
  std::string ui_language_id;
  std::string table_code;
  std::string text;
  std::string resolved_language;
  std::size_t fallback_index = 0;
};

// Resolves a localized text key for the boot bridge. `key` defaults to
// "SYS_STARTUP_000" (resolved via its bare alias, useful for smoke checks);
// configure_boot_runtime() resolves the b18 BootConfig notice heading/body
// keys (SYS_ATTENTION_010 / SYS_ATTENTION_020 by default). `ui_language`
// defaults to the runtime's selected language.
BootNotice resolve_boot_notice(const LocUiRuntime& runtime,
                               std::string_view key = "SYS_STARTUP_000",
                               std::string_view ui_language = "");

// Applies a g06 boot code, font/save tag or canonical runtime id. Returns true
// when recognized (and selects it in the runtime).
bool apply_boot_language(LocUiRuntime& runtime,
                         std::string_view boot_language_code);

// BootSystemData helpers: persist/restore the g06 culture tag ("es-ES").
// `set_boot_saved_language` returns false for unknown UI ids and leaves `data`
// untouched. `boot_saved_language_ui_id` returns "" when the data has no
// language or the stored tag is unsupported.
bool set_boot_saved_language(const LocUiRuntime& runtime,
                             std::string_view ui_language_id,
                             dg::gameplay::boot::BootSystemData* data);
std::string boot_saved_language_ui_id(
    const LocUiRuntime& runtime,
    const dg::gameplay::boot::BootSystemData& data);

// Returns BootCallbacks with `apply_language` wired to `apply_boot_language`.
// The runtime must outlive the returned callbacks.
dg::gameplay::boot::BootCallbacks make_boot_callbacks(LocUiRuntime& runtime);

struct BootRuntimeBinding {
  bool ok = false;
  std::string error;
  std::string initial_ui_language;   // selected runtime UI id
  std::string initial_boot_code;     // g06/save culture tag
  BootNotice heading_notice;         // localized notice heading for initial language
  BootNotice body_notice;            // localized notice body for initial language
  BootNotice notice;                 // heading + blank line + body, localized
  std::size_t language_count = 0;
  bool languages_match = false;
};

// Seeds BootOptions/BootConfig consumption from the runtime:
//   * requires a loaded runtime with boot_languages_match();
//   * validates `config` (when supplied) with validate_boot_config();
//   * selects the initial language from options.system_language_code, else
//     config.default_language, else the runtime default;
//   * fills options.notice_text from the localized b18 WB_Boot notice for
//     that language (config.notice_heading_key and config.notice_body_key,
//     defaults SYS_ATTENTION_010 / SYS_ATTENTION_020, joined by a blank line).
BootRuntimeBinding configure_boot_runtime(
    LocUiRuntime& runtime, dg::gameplay::boot::BootOptions* options,
    dg::gameplay::boot::BootConfig* config = nullptr);

}  // namespace dg::loc_ui

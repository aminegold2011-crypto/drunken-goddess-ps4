#include "runtime/bcs_runtime.h"

#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <system_error>
#include <utility>

#include "dg/save/error.hpp"

namespace dg::app {
namespace {

namespace boot = dg::gameplay::boot;
namespace ds = dg::save;

bool read_file_bytes(const std::string& path, std::string& out, std::string* error) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    if (error != nullptr) *error = "cannot open '" + path + "' for reading";
    return false;
  }
  std::ostringstream buffer;
  buffer << in.rdbuf();
  if (in.bad()) {
    if (error != nullptr) *error = "failed reading '" + path + "'";
    return false;
  }
  out = buffer.str();
  return true;
}

bool write_file_atomic(const std::string& path, const std::string& bytes,
                       std::string* error) {
  std::error_code ec;
  const std::filesystem::path target(path);
  if (target.has_parent_path()) {
    std::filesystem::create_directories(target.parent_path(), ec);
    if (ec) {
      if (error != nullptr) {
        *error = "cannot create directory for '" + path + "': " + ec.message();
      }
      return false;
    }
  }
  const std::string temp = path + ".tmp";
  {
    std::ofstream out(temp, std::ios::binary | std::ios::trunc);
    if (!out) {
      if (error != nullptr) *error = "cannot open '" + temp + "' for writing";
      return false;
    }
    out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
    out.flush();
    if (!out.good()) {
      if (error != nullptr) *error = "failed writing '" + temp + "'";
      return false;
    }
  }
  ec.clear();
  std::filesystem::rename(temp, target, ec);
  if (ec) {
    // Windows rename does not replace an existing destination.
    ec.clear();
    std::filesystem::remove(target, ec);
    ec.clear();
    std::filesystem::rename(temp, target, ec);
    if (ec) {
      if (error != nullptr) {
        *error = "failed to replace '" + path + "': " + ec.message();
      }
      return false;
    }
  }
  return true;
}

std::string save_error_detail(const ds::Result<std::string>& result) {
  std::string detail = ds::error_code_name(result.error().code);
  if (!result.error().message.empty()) {
    detail += ": " + result.error().message;
  }
  return detail;
}

std::string result_error_detail(const ds::Error& error) {
  std::string detail = ds::error_code_name(error.code);
  if (!error.message.empty()) {
    detail += ": " + error.message;
  }
  return detail;
}

// Typed defaults of the original first-run GameUserSettings.ini (the captured
// 2,232-byte template, sha256 270902ab...): BorderlessRenderResolution=
// (960,720) and the observed BCS defaults.  Used when the INI is missing or
// damaged so the in-memory settings match what save_bcs_settings() writes
// (the template), and a later in-session save does not clobber the captured
// borderless resolution with the uninitialized (0,0) CDO default.
ds::BcsGameUserSettings fresh_settings_defaults() {
  ds::Result<ds::IniDocument> fresh = ds::default_bcs_game_user_settings_ini();
  if (fresh.ok()) {
    ds::Result<ds::BcsGameUserSettings> typed =
        ds::bcs_game_user_settings_from_ini(fresh.value());
    if (typed.ok()) return typed.value();
  }
  return ds::BcsGameUserSettings{};
}

}  // namespace

ds::BcsPaths bcs_runtime_paths(const std::string& local_app_data,
                               const std::string& save_dir,
                               const std::string& config_dir) {
  std::string config_override;
  if (!config_dir.empty()) {
    config_override = (std::filesystem::path(config_dir) / ds::kBcsSettingsFileName)
                          .generic_string();
  } else if (!save_dir.empty() && local_app_data.empty()) {
    // Self-contained save root for CLI/test runs: keep the recovered file
    // name next to the BCS slots when no recovered app-data/config root is
    // supplied.
    config_override = (std::filesystem::path(save_dir) / ds::kBcsSettingsFileName)
                          .generic_string();
  }
  if (local_app_data.empty() && save_dir.empty() && config_dir.empty()) {
    return ds::default_bcs_paths();
  }
  return ds::bcs_paths_for_host(local_app_data, save_dir, config_override);
}

BcsBootSaveStore::BcsBootSaveStore(ds::BcsPaths paths) : paths_(std::move(paths)) {}

boot::BootSaveLoadResult BcsBootSaveStore::load() {
  ++load_calls_;
  boot::BootSaveLoadResult out;
  refuse_overwrite_newer_ = false;
  has_loaded_file_ = false;
  loaded_file_ = ds::BcsSystemSaveFile{};
  loaded_version_ = 0;
  last_load_error_.clear();

  std::error_code ec;
  system_file_present_ =
      std::filesystem::is_regular_file(paths_.system_data_path(), ec);
  ec.clear();
  game_data_present_ =
      std::filesystem::is_regular_file(paths_.game_data_path(), ec);
  ec.clear();
  challenge_data_present_ =
      std::filesystem::is_regular_file(paths_.challenge_data_path(), ec);

  auto base_data = [this]() {
    boot::BootSystemData data;
    data.has_game_save = game_data_present_;
    return data;
  };

  if (!system_file_present_) {
    out.status = boot::BootSaveStatus::NotFound;
    out.data = base_data();
    last_load_ = out;
    return out;
  }

  std::string bytes;
  std::string io_error;
  if (!read_file_bytes(paths_.system_data_path(), bytes, &io_error)) {
    out.status = boot::BootSaveStatus::IoError;
    out.data = base_data();
    out.error = io_error;
    last_load_error_ = io_error;
    last_load_ = out;
    return out;
  }

  ds::Result<ds::BcsSystemSaveFile> parsed = ds::load_bcs_system_save_file(bytes);
  if (!parsed.ok()) {
    const ds::Error& error = parsed.error();
    if (error.code == ds::ErrorCode::UnsupportedVersion) {
      // BootFlow has no "newer version" status: Corrupt makes it recover with
      // clean defaults while save() refuses to overwrite the newer file.
      out.status = boot::BootSaveStatus::Corrupt;
      out.error = "unsupported newer BCS_SystemSaveGame: " + result_error_detail(error);
      refuse_overwrite_newer_ = true;
    } else {
      out.status = boot::BootSaveStatus::Corrupt;
      out.error = result_error_detail(error);
    }
    out.data = base_data();
    last_load_error_ = out.error;
    last_load_ = out;
    return out;
  }

  ds::BcsSystemSaveFile& file = parsed.value();
  if (file.data.save_data_version > ds::kCurrentBcsSaveDataVersion) {
    out.status = boot::BootSaveStatus::Corrupt;
    out.error = "unsupported newer BCS_SystemSaveGame SaveDataVersion " +
                std::to_string(file.data.save_data_version) + " (host supports up to " +
                std::to_string(ds::kCurrentBcsSaveDataVersion) + ")";
    refuse_overwrite_newer_ = true;
    out.data = base_data();
    last_load_error_ = out.error;
    last_load_ = out;
    return out;
  }

  loaded_file_ = file;
  has_loaded_file_ = true;
  loaded_version_ = loaded_file_.data.save_data_version;
  out.status = boot::BootSaveStatus::Ok;
  // Host policy mapping (see header): a valid SystemData.sav records that the
  // first boot flow already ran; the recovered class has no explicit flag.
  out.data.has_played_boot_flow = true;
  out.data.has_saved_language = !loaded_file_.data.culture_name.empty();
  out.data.language_code = loaded_file_.data.culture_name;
  out.data.has_game_save = game_data_present_;
  last_load_ = out;
  return out;
}

bool BcsBootSaveStore::save(const boot::BootSystemData& data, std::string* error) {
  ++save_calls_;
  auto fail = [&](const std::string& detail) {
    last_save_detail_ = detail;
    if (error != nullptr) *error = detail;
    return false;
  };
  if (refuse_overwrite_newer_) {
    return fail("refusing to overwrite newer SystemData.sav (SaveDataVersion > " +
                std::to_string(ds::kCurrentBcsSaveDataVersion) + ")");
  }

  ds::BcsSystemSaveFile file;
  if (has_loaded_file_) {
    file = loaded_file_;  // preserves header + unknown properties verbatim
  }
  file.data.save_data_version = ds::kCurrentBcsSaveDataVersion;
  file.data.culture_name =
      data.has_saved_language ? data.language_code : std::string();

  ds::Result<std::string> encoded = ds::save_bcs_system_save_file(file);
  if (!encoded.ok()) {
    return fail("encode SystemData.sav failed: " + save_error_detail(encoded));
  }
  std::string write_error;
  if (!write_file_atomic(paths_.system_data_path(), encoded.value(), &write_error)) {
    return fail(write_error);
  }
  loaded_file_ = file;
  has_loaded_file_ = true;
  system_file_present_ = true;
  loaded_version_ = file.data.save_data_version;
  last_save_detail_ = "bcs:SystemData.sav version=" + std::to_string(loaded_version_) +
                      " culture=" +
                      (file.data.culture_name.empty() ? std::string("-")
                                                      : file.data.culture_name);
  if (error != nullptr) error->clear();
  return true;
}

BcsSettingsLoadResult load_bcs_settings(const std::string& ini_path) {
  BcsSettingsLoadResult out;
  out.settings = fresh_settings_defaults();
  if (ini_path.empty()) {
    out.detail = "no GameUserSettings.ini path";
    return out;
  }
  std::error_code ec;
  if (!std::filesystem::is_regular_file(ini_path, ec)) {
    out.detail = "GameUserSettings.ini not found (fresh captured template defaults)";
    return out;
  }
  out.file_found = true;
  std::string bytes;
  std::string io_error;
  if (!read_file_bytes(ini_path, bytes, &io_error)) {
    out.recovered = true;
    out.detail = io_error;
    return out;
  }
  ds::Result<ds::IniDocument> parsed = ds::IniDocument::parse(bytes);
  if (!parsed.ok()) {
    out.recovered = true;
    out.detail = "INI parse failed: " + result_error_detail(parsed.error());
    return out;
  }
  ds::Result<ds::BcsGameUserSettings> typed =
      ds::bcs_game_user_settings_from_ini(parsed.value(), &out.unknown_keys);
  if (!typed.ok()) {
    out.recovered = true;
    out.unknown_keys.clear();
    out.detail = "BCS settings validation failed: " +
                 result_error_detail(typed.error());
    return out;
  }
  out.settings = typed.value();
  out.parse_ok = true;
  out.detail = "loaded " + ini_path;
  return out;
}

bool save_bcs_settings(const std::string& ini_path,
                       const ds::BcsGameUserSettings& settings,
                       std::string* error) {
  if (ini_path.empty()) {
    if (error != nullptr) *error = "no GameUserSettings.ini path";
    return false;
  }
  ds::IniDocument doc;
  std::error_code ec;
  if (std::filesystem::is_regular_file(ini_path, ec)) {
    std::string bytes;
    std::string io_error;
    if (read_file_bytes(ini_path, bytes, &io_error)) {
      ds::Result<ds::IniDocument> parsed = ds::IniDocument::parse(bytes);
      if (parsed.ok()) {
        doc = parsed.take();
      } else {
        doc = ds::IniDocument{};
      }
    }
  }
  ds::Result<void> applied =
      ds::apply_bcs_game_user_settings_to_ini(doc, settings, true);
  if (!applied.ok()) {
    if (error != nullptr) *error = result_error_detail(applied.error());
    return false;
  }
  return write_file_atomic(ini_path, doc.serialize(), error);
}

}  // namespace dg::app

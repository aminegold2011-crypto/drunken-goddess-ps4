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

std::string result_error_detail(const ds::Error& error) {
  std::string detail = ds::error_code_name(error.code);
  if (!error.message.empty()) {
    detail += ": " + error.message;
  }
  return detail;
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

BcsBootSaveStore::BcsBootSaveStore(ds::BcsPaths paths)
    : paths_(std::move(paths)), slots_(paths_) {}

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

  // Recovered profile slot (GameData.sav / BCS_SaveGame): decode through the
  // typed codec instead of trusting bare file presence. Corrupt, foreign-class
  // or newer SaveDataVersion files are not a valid game save.
  ds::BcsSaveGameFile profile;
  game_save_probe_ = slots_.load_profile(profile);
  game_save_valid_ = game_save_probe_.state == dg::persistence::BcsSlotState::Ok;

  auto base_data = [this]() {
    boot::BootSystemData data;
    data.has_game_save = game_save_valid_;
    return data;
  };

  // Recovered system slot (SystemData.sav / BCS_SystemSaveGame).
  ds::BcsSystemSaveFile system_file;
  const dg::persistence::BcsSlotProbe system_probe =
      slots_.load_system(system_file);
  if (system_probe.state == dg::persistence::BcsSlotState::NotFound) {
    out.status = boot::BootSaveStatus::NotFound;
    out.data = base_data();
    last_load_ = out;
    return out;
  }
  if (system_probe.state == dg::persistence::BcsSlotState::IoError) {
    out.status = boot::BootSaveStatus::IoError;
    out.data = base_data();
    out.error = system_probe.detail;
    last_load_error_ = out.error;
    last_load_ = out;
    return out;
  }
  if (system_probe.state != dg::persistence::BcsSlotState::Ok) {
    // BootFlow has no "newer version" status: Corrupt makes it recover with
    // clean defaults while save() refuses to overwrite the newer file.
    out.status = boot::BootSaveStatus::Corrupt;
    out.error = system_probe.detail;
    refuse_overwrite_newer_ =
        system_probe.state == dg::persistence::BcsSlotState::UnsupportedNewer;
    out.data = base_data();
    last_load_error_ = out.error;
    last_load_ = out;
    return out;
  }

  loaded_file_ = std::move(system_file);
  has_loaded_file_ = true;
  loaded_version_ = loaded_file_.data.save_data_version;
  out.status = boot::BootSaveStatus::Ok;
  // Host policy mapping (see header): a valid SystemData.sav records that the
  // first boot flow already ran; the recovered class has no explicit flag.
  out.data.has_played_boot_flow = true;
  out.data.has_saved_language = !loaded_file_.data.culture_name.empty();
  out.data.language_code = loaded_file_.data.culture_name;
  out.data.has_game_save = game_save_valid_;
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

  ds::BcsSystemSaveFile file;
  if (has_loaded_file_) {
    file = loaded_file_;  // preserves header + unknown properties verbatim
  }
  file.data.save_data_version = ds::kCurrentBcsSaveDataVersion;
  file.data.culture_name =
      data.has_saved_language ? data.language_code : std::string();

  // Boot recovery policy: a corrupt SystemData.sav is replaced with clean
  // defaults; newer SaveDataVersion files stay protected inside the store.
  std::string slot_error;
  if (!slots_.save_system(file, &slot_error, /*allow_replace_corrupt=*/true)) {
    return fail(slot_error);
  }
  loaded_file_ = file;
  has_loaded_file_ = true;
  system_file_present_ = true;
  loaded_version_ = file.data.save_data_version;
  refuse_overwrite_newer_ = slots_.refuse_system_newer();
  last_save_detail_ = "bcs:SystemData.sav version=" + std::to_string(loaded_version_) +
                      " culture=" +
                      (file.data.culture_name.empty() ? std::string("-")
                                                      : file.data.culture_name);
  if (error != nullptr) error->clear();
  return true;
}

BcsSettingsLoadResult load_bcs_settings(const std::string& ini_path) {
  BcsSettingsLoadResult out;
  if (ini_path.empty()) {
    out.detail = "no GameUserSettings.ini path";
    return out;
  }
  std::error_code ec;
  if (!std::filesystem::is_regular_file(ini_path, ec)) {
    out.detail = "GameUserSettings.ini not found (recovered defaults)";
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

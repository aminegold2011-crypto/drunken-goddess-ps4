#include "dg/persistence/bcs_slots.hpp"

#include <cstdio>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <system_error>
#include <utility>

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

#include "dg/save/error.hpp"

namespace dg {
namespace persistence {
namespace {

namespace ds = dg::save;

std::string error_detail(const ds::Error& error) {
    std::string detail = ds::error_code_name(error.code);
    if (!error.message.empty()) {
        detail += ": " + error.message;
    }
    return detail;
}

bool read_file_bytes(const std::string& path, std::string& out,
                     std::string* error) {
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
                *error = "cannot create directory for '" + path + "': " +
                         ec.message();
            }
            return false;
        }
    }
    const std::string temp = path + ".tmp";
    {
        std::ofstream out(temp, std::ios::binary | std::ios::trunc);
        if (!out) {
            if (error != nullptr) {
                *error = "cannot open '" + temp + "' for writing";
            }
            return false;
        }
        out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
        out.flush();
        if (!out.good()) {
            if (error != nullptr) *error = "failed writing '" + temp + "'";
            out.close();
            std::error_code ignored;
            std::filesystem::remove(temp, ignored);
            return false;
        }
    }
#if defined(_WIN32)
    // Windows rename does not replace an existing destination; MoveFileExW
    // with REPLACE_EXISTING performs the replacement atomically.
    const std::wstring wide_temp = std::filesystem::path(temp).wstring();
    const std::wstring wide_target = std::filesystem::path(path).wstring();
    if (::MoveFileExW(wide_temp.c_str(), wide_target.c_str(),
                      MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) == 0) {
        const DWORD code = ::GetLastError();
        std::error_code ignored;
        std::filesystem::remove(temp, ignored);
        if (error != nullptr) {
            *error = "failed to replace '" + path + "' (win32 error " +
                     std::to_string(static_cast<unsigned long>(code)) + ")";
        }
        return false;
    }
#else
    ec.clear();
    std::filesystem::rename(temp, target, ec);
    if (ec) {
        std::error_code ignored;
        std::filesystem::remove(temp, ignored);
        if (error != nullptr) {
            *error = "failed to replace '" + path + "': " + ec.message();
        }
        return false;
    }
#endif
    return true;
}

bool stat_slot_file(const std::string& path, const char* file_name,
                    BcsSlotProbe& probe) {
    std::error_code ec;
    const bool exists = std::filesystem::exists(path, ec);
    if (ec) {
        probe.state = BcsSlotState::IoError;
        probe.detail = std::string("cannot stat ") + file_name + ": " +
                       ec.message();
        return false;
    }
    if (!exists) {
        probe.state = BcsSlotState::NotFound;
        probe.detail = std::string(file_name) + " not found";
        return false;
    }
    ec.clear();
    const bool regular = std::filesystem::is_regular_file(path, ec);
    if (ec || !regular) {
        probe.state = BcsSlotState::IoError;
        probe.detail = std::string(file_name) + " is not a regular file";
        return false;
    }
    return true;
}

void fill_unknowns(BcsSlotProbe& probe,
                   const std::vector<ds::GvasProperty>& unknown_properties,
                   const std::vector<std::string>& unknown_fields) {
    probe.unknown_property_count = unknown_properties.size();
    probe.unknown_fields = unknown_fields;
}

BcsSlotProbe decode_system_bytes(const std::string& bytes,
                                 ds::BcsSystemSaveFile* out) {
    BcsSlotProbe probe;
    probe.file_size = bytes.size();
    ds::Result<ds::BcsSystemSaveFile> parsed =
        ds::load_bcs_system_save_file(bytes);
    if (!parsed.ok()) {
        const ds::Error& error = parsed.error();
        if (error.code == ds::ErrorCode::UnsupportedVersion) {
            probe.state = BcsSlotState::UnsupportedNewer;
            probe.detail = "unsupported newer BCS_SystemSaveGame: " +
                           error_detail(error);
        } else {
            probe.state = BcsSlotState::Corrupt;
            probe.detail = error_detail(error);
        }
        return probe;
    }
    ds::BcsSystemSaveFile file = parsed.take();
    if (file.data.save_data_version > ds::kCurrentBcsSaveDataVersion) {
        probe.state = BcsSlotState::UnsupportedNewer;
        probe.detail = "unsupported newer BCS_SystemSaveGame SaveDataVersion " +
                       std::to_string(file.data.save_data_version) +
                       " (host supports up to " +
                       std::to_string(ds::kCurrentBcsSaveDataVersion) + ")";
        return probe;
    }
    probe.state = BcsSlotState::Ok;
    probe.data_version = file.data.save_data_version;
    probe.detail = "SystemData.sav version=" +
                   std::to_string(probe.data_version);
    fill_unknowns(probe, file.unknown_properties, file.unknown_fields);
    if (out != nullptr) *out = std::move(file);
    return probe;
}

BcsSlotProbe decode_profile_bytes(const std::string& bytes,
                                  ds::BcsSaveGameFile* out) {
    BcsSlotProbe probe;
    probe.file_size = bytes.size();
    ds::Result<ds::BcsSaveGameFile> parsed = ds::load_bcs_savegame_file(bytes);
    if (!parsed.ok()) {
        const ds::Error& error = parsed.error();
        if (error.code == ds::ErrorCode::UnsupportedVersion) {
            probe.state = BcsSlotState::UnsupportedNewer;
            probe.detail =
                "unsupported newer BCS_SaveGame: " + error_detail(error);
        } else {
            probe.state = BcsSlotState::Corrupt;
            probe.detail = error_detail(error);
        }
        return probe;
    }
    ds::BcsSaveGameFile file = parsed.take();
    if (file.game.save_data_version > ds::kCurrentBcsSaveDataVersion) {
        probe.state = BcsSlotState::UnsupportedNewer;
        probe.detail = "unsupported newer BCS_SaveGame SaveDataVersion " +
                       std::to_string(file.game.save_data_version) +
                       " (host supports up to " +
                       std::to_string(ds::kCurrentBcsSaveDataVersion) + ")";
        return probe;
    }
    probe.state = BcsSlotState::Ok;
    probe.data_version = file.game.save_data_version;
    probe.detail =
        "GameData.sav version=" + std::to_string(probe.data_version);
    fill_unknowns(probe, file.unknown_properties, file.unknown_fields);
    if (out != nullptr) *out = std::move(file);
    return probe;
}

BcsSlotProbe probe_system_path(const std::string& path,
                               ds::BcsSystemSaveFile* out) {
    BcsSlotProbe probe;
    if (!stat_slot_file(path, "SystemData.sav", probe)) {
        return probe;
    }
    std::string bytes;
    std::string io_error;
    if (!read_file_bytes(path, bytes, &io_error)) {
        probe.state = BcsSlotState::IoError;
        probe.detail = io_error;
        return probe;
    }
    return decode_system_bytes(bytes, out);
}

BcsSlotProbe probe_profile_path(const std::string& path,
                                ds::BcsSaveGameFile* out) {
    BcsSlotProbe probe;
    if (!stat_slot_file(path, "GameData.sav", probe)) {
        return probe;
    }
    std::string bytes;
    std::string io_error;
    if (!read_file_bytes(path, bytes, &io_error)) {
        probe.state = BcsSlotState::IoError;
        probe.detail = io_error;
        return probe;
    }
    return decode_profile_bytes(bytes, out);
}

}  // namespace

const char* bcs_slot_state_name(BcsSlotState state) {
    switch (state) {
        case BcsSlotState::Ok: return "ok";
        case BcsSlotState::NotFound: return "not_found";
        case BcsSlotState::Corrupt: return "corrupt";
        case BcsSlotState::UnsupportedNewer: return "unsupported_newer";
        case BcsSlotState::IoError: return "io_error";
        case BcsSlotState::UnresolvedClass: return "unresolved_class";
    }
    return "unknown";
}

ds::BcsSystemSaveFile make_current_system_file() {
    ds::BcsSystemSaveFile file;
    file.header = ds::default_gvas_header();
    file.data.save_data_version = ds::kCurrentBcsSaveDataVersion;
    return file;
}

ds::BcsSaveGameFile make_current_profile_file() {
    ds::BcsSaveGameFile file;
    file.header = ds::default_gvas_header();
    file.game.save_data_version = ds::kCurrentBcsSaveDataVersion;
    return file;
}

BcsSlotStore::BcsSlotStore(ds::BcsPaths paths) : paths_(std::move(paths)) {
    system_path_ = paths_.system_data_path();
    profile_path_ = paths_.game_data_path();
    challenge_path_ = paths_.challenge_data_path();
}

BcsSlotProbe BcsSlotStore::load_system(ds::BcsSystemSaveFile& out) {
    out = ds::BcsSystemSaveFile{};
    refuse_system_newer_ = false;
    BcsSlotProbe probe = probe_system_path(system_path_, &out);
    refuse_system_newer_ = probe.state == BcsSlotState::UnsupportedNewer;
    last_system_ = probe;
    return probe;
}

bool BcsSlotStore::save_system(const ds::BcsSystemSaveFile& file,
                               std::string* error, bool allow_replace_corrupt) {
    auto fail = [&](const std::string& detail) {
        if (error != nullptr) *error = detail;
        return false;
    };
    if (refuse_system_newer_) {
        return fail("refusing to overwrite newer SystemData.sav "
                    "(SaveDataVersion > " +
                    std::to_string(ds::kCurrentBcsSaveDataVersion) + ")");
    }
    if (last_system_.state == BcsSlotState::Corrupt &&
        !allow_replace_corrupt) {
        return fail("refusing to overwrite corrupt SystemData.sav: " +
                    last_system_.detail);
    }
    ds::Result<std::string> encoded = ds::save_bcs_system_save_file(file);
    if (!encoded.ok()) {
        return fail("encode SystemData.sav failed: " +
                    error_detail(encoded.error()));
    }
    std::string write_error;
    if (!write_file_atomic(system_path_, encoded.value(), &write_error)) {
        return fail(write_error);
    }
    BcsSlotProbe probe;
    probe.state = BcsSlotState::Ok;
    probe.file_size = encoded.value().size();
    probe.data_version = file.data.save_data_version;
    probe.detail =
        "SystemData.sav version=" + std::to_string(probe.data_version);
    fill_unknowns(probe, file.unknown_properties, file.unknown_fields);
    last_system_ = probe;
    refuse_system_newer_ = false;
    if (error != nullptr) error->clear();
    return true;
}

BcsSlotProbe BcsSlotStore::load_profile(ds::BcsSaveGameFile& out) {
    out = ds::BcsSaveGameFile{};
    refuse_profile_newer_ = false;
    BcsSlotProbe probe = probe_profile_path(profile_path_, &out);
    refuse_profile_newer_ = probe.state == BcsSlotState::UnsupportedNewer;
    last_profile_ = probe;
    return probe;
}

bool BcsSlotStore::save_profile(const ds::BcsSaveGameFile& file,
                                std::string* error, bool allow_replace_corrupt) {
    auto fail = [&](const std::string& detail) {
        if (error != nullptr) *error = detail;
        return false;
    };
    if (refuse_profile_newer_) {
        return fail("refusing to overwrite newer GameData.sav "
                    "(SaveDataVersion > " +
                    std::to_string(ds::kCurrentBcsSaveDataVersion) + ")");
    }
    if (last_profile_.state == BcsSlotState::Corrupt &&
        !allow_replace_corrupt) {
        return fail("refusing to overwrite corrupt GameData.sav: " +
                    last_profile_.detail);
    }
    ds::Result<std::string> encoded = ds::save_bcs_savegame_file(file);
    if (!encoded.ok()) {
        return fail("encode GameData.sav failed: " +
                    error_detail(encoded.error()));
    }
    std::string write_error;
    if (!write_file_atomic(profile_path_, encoded.value(), &write_error)) {
        return fail(write_error);
    }
    BcsSlotProbe probe;
    probe.state = BcsSlotState::Ok;
    probe.file_size = encoded.value().size();
    probe.data_version = file.game.save_data_version;
    probe.detail = "GameData.sav version=" + std::to_string(probe.data_version);
    fill_unknowns(probe, file.unknown_properties, file.unknown_fields);
    last_profile_ = probe;
    refuse_profile_newer_ = false;
    if (error != nullptr) error->clear();
    return true;
}

BcsSlotProbe BcsSlotStore::probe_system() const {
    return probe_system_path(system_path_, nullptr);
}

BcsSlotProbe BcsSlotStore::probe_profile() const {
    return probe_profile_path(profile_path_, nullptr);
}

BcsSlotProbe BcsSlotStore::probe_challenge() const {
    BcsSlotProbe probe;
    std::error_code ec;
    const bool exists = std::filesystem::exists(challenge_path_, ec);
    if (ec) {
        probe.state = BcsSlotState::IoError;
        probe.detail = "cannot stat ChallengeData.sav: " + ec.message();
        return probe;
    }
    if (!exists) {
        probe.state = BcsSlotState::NotFound;
        probe.detail = "ChallengeData.sav not found";
        return probe;
    }
    ec.clear();
    if (!std::filesystem::is_regular_file(challenge_path_, ec)) {
        probe.state = BcsSlotState::IoError;
        probe.detail = "ChallengeData.sav is not a regular file";
        return probe;
    }
    const std::uintmax_t size = std::filesystem::file_size(challenge_path_, ec);
    if (!ec) probe.file_size = static_cast<std::size_t>(size);
    // Recovered slot name but unconfirmed save class (p12-open-7): never guess.
    probe.state = BcsSlotState::UnresolvedClass;
    probe.detail = "ChallengeData.sav present; save class not confirmed "
                   "(p12-open-7) - not decoded";
    return probe;
}

}  // namespace persistence
}  // namespace dg

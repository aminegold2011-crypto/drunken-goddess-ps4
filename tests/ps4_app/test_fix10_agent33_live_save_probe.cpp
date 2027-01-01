// fix10 helper (agent-33) independent original-vs-port save/persistence probe.
//
// Evidence-gathering harness, NOT a ctest pass/fail test: it prints tab
// separated rows describing what the built tree actually does with:
//   * byte-exact live original save captures reconstructed from par06/agent39
//     evidence (GameData v19 2190 B, SystemData v1/en 1866 B) and the live
//     original GameUserSettings.ini (CRLF 2232 B);
//   * committed fixtures (FileVersion=4, future SaveDataVersion, corrupt INI);
//   * the PS4 RuntimeEngine persistence flow (fresh root, root pre-seeded with
//     the live original BCS saves, root pre-seeded with legacy DGRS files).
//
// The Python driver tools/rev/fix10_agent33_live_capture_probe.py parses the
// rows, merges them with the Python codec results and emits versioned evidence
// JSON with explicit PASS/MISMATCH verdicts per original-vs-port row.
#include "ps4_app/runtime_engine.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <string_view>
#include <system_error>
#include <vector>

#include "dg/save/bcs_paths.hpp"
#include "dg/save/bcs_save.hpp"
#include "dg/save/bcs_settings_ini.hpp"
#include "dg/save/gvas.hpp"

namespace fs = std::filesystem;
using dg::ps4app::RuntimeEngine;
using dg::ps4app::RuntimeEngineConfig;
using dg::ps4app::RuntimeEngineStatus;

namespace {

// ---------------------------------------------------------------------------
// Minimal self-contained SHA-256 (FIPS 180-4) for byte-exact evidence hashes.
// ---------------------------------------------------------------------------
class Sha256 {
 public:
  Sha256() { reset(); }
  void reset() {
    h_ = {0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
          0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u};
    len_ = 0;
    buf_len_ = 0;
  }
  void update(const uint8_t* data, size_t n) {
    len_ += static_cast<uint64_t>(n) * 8u;
    while (n > 0) {
      const size_t take = std::min<size_t>(n, 64 - buf_len_);
      std::memcpy(buf_.data() + buf_len_, data, take);
      buf_len_ += take;
      data += take;
      n -= take;
      if (buf_len_ == 64) {
        transform(buf_.data());
        buf_len_ = 0;
      }
    }
  }
  std::string hex() {
    const uint64_t bits = len_;
    const uint8_t pad = 0x80;
    update(&pad, 1);
    uint8_t zero = 0;
    while (buf_len_ != 56) update(&zero, 1);
    uint8_t lenbe[8];
    for (int i = 0; i < 8; ++i) {
      lenbe[7 - i] = static_cast<uint8_t>(bits >> (8 * i));
    }
    len_ = 0;  // update() after this point must not change the encoded length
    update_raw(lenbe, 8);
    std::string out;
    static const char* k = "0123456789abcdef";
    for (uint32_t w : h_) {
      for (int i = 3; i >= 0; --i) {
        const uint8_t b = static_cast<uint8_t>(w >> (8 * i));
        out.push_back(k[b >> 4]);
        out.push_back(k[b & 0xF]);
      }
    }
    return out;
  }

 private:
  static uint32_t rotr(uint32_t x, uint32_t n) { return (x >> n) | (x << (32 - n)); }
  void update_raw(const uint8_t* data, size_t n) {
    while (n > 0) {
      const size_t take = std::min<size_t>(n, 64 - buf_len_);
      std::memcpy(buf_.data() + buf_len_, data, take);
      buf_len_ += take;
      data += take;
      n -= take;
      if (buf_len_ == 64) {
        transform(buf_.data());
        buf_len_ = 0;
      }
    }
  }
  void transform(const uint8_t* block) {
    static const uint32_t k[64] = {
        0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu,
        0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u, 0xd807aa98u, 0x12835b01u,
        0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u,
        0xc19bf174u, 0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu,
        0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau, 0x983e5152u,
        0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u,
        0x06ca6351u, 0x14292967u, 0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu,
        0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
        0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u, 0xd192e819u,
        0xd6990624u, 0xf40e3585u, 0x106aa070u, 0x19a4c116u, 0x1e376c08u,
        0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu,
        0x682e6ff3u, 0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
        0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u};
    uint32_t w[64];
    for (int i = 0; i < 16; ++i) {
      w[i] = (static_cast<uint32_t>(block[i * 4]) << 24) |
             (static_cast<uint32_t>(block[i * 4 + 1]) << 16) |
             (static_cast<uint32_t>(block[i * 4 + 2]) << 8) |
             static_cast<uint32_t>(block[i * 4 + 3]);
    }
    for (int i = 16; i < 64; ++i) {
      const uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
      const uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
      w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = h_[0], b = h_[1], c = h_[2], d = h_[3];
    uint32_t e = h_[4], f = h_[5], g = h_[6], h = h_[7];
    for (int i = 0; i < 64; ++i) {
      const uint32_t S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const uint32_t ch = (e & f) ^ ((~e) & g);
      const uint32_t t1 = h + S1 + ch + k[i] + w[i];
      const uint32_t S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
      const uint32_t t2 = S0 + maj;
      h = g; g = f; f = e; e = d + t1;
      d = c; c = b; b = a; a = t1 + t2;
    }
    h_[0] += a; h_[1] += b; h_[2] += c; h_[3] += d;
    h_[4] += e; h_[5] += f; h_[6] += g; h_[7] += h;
  }
  std::array<uint32_t, 8> h_{};
  std::array<uint8_t, 64> buf_{};
  size_t buf_len_ = 0;
  uint64_t len_ = 0;
};

std::string sha256_hex(std::string_view bytes) {
  Sha256 s;
  s.update(reinterpret_cast<const uint8_t*>(bytes.data()), bytes.size());
  return s.hex();
}

std::string sha256_file(const fs::path& p) {
  std::ifstream in(p, std::ios::binary);
  if (!in) return "unreadable";
  std::string data((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
  return sha256_hex(data);
}

bool read_file(const fs::path& p, std::string& out) {
  std::ifstream in(p, std::ios::binary);
  if (!in) return false;
  out.assign((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
  return true;
}

std::string sanitize(std::string v) {
  for (char& c : v) {
    if (c == '\t' || c == '\n' || c == '\r') c = ' ';
  }
  return v;
}

void row(const std::string& group, const std::string& key, const std::string& value) {
  std::cout << "ROW\t" << group << '\t' << key << '\t' << sanitize(value) << '\n';
}

void file_row(const std::string& group, const fs::path& root, const fs::path& file) {
  std::error_code ec;
  const auto rel = fs::relative(file, root, ec);
  const std::string rels = ec ? file.filename().string() : rel.generic_string();
  const auto size = fs::file_size(file, ec);
  std::string head;
  {
    std::ifstream in(file, std::ios::binary);
    char buf[4] = {0, 0, 0, 0};
    in.read(buf, 4);
    static const char* k = "0123456789abcdef";
    for (int i = 0; i < 4; ++i) {
      const uint8_t b = static_cast<uint8_t>(buf[i]);
      head.push_back(k[b >> 4]);
      head.push_back(k[b & 0xF]);
    }
  }
  std::cout << "FILE\t" << group << '\t' << rels << '\t'
            << (ec ? std::string("?") : std::to_string(size)) << '\t'
            << sha256_file(file) << '\t' << head << '\n';
}

std::string join_ints(const std::vector<int32_t>& v) {
  std::string s;
  for (size_t i = 0; i < v.size(); ++i) {
    if (i) s.push_back(',');
    s += std::to_string(v[i]);
  }
  return s;
}

std::string join_ranks(const std::vector<std::pair<int32_t, int32_t>>& v) {
  std::string s;
  for (size_t i = 0; i < v.size(); ++i) {
    if (i) s.push_back(',');
    s += std::to_string(v[i].first) + ":" + std::to_string(v[i].second);
  }
  return s;
}

void probe_game_file(const std::string& group, const fs::path& path) {
  std::string bytes;
  if (!read_file(path, bytes)) {
    row(group, "read_error", path.string());
    return;
  }
  row(group, "input_bytes", std::to_string(bytes.size()));
  row(group, "input_sha256", sha256_hex(bytes));
  const dg::save::Result<dg::save::BcsSaveGameFile> loaded =
      dg::save::load_bcs_savegame_file(bytes);
  if (!loaded.ok()) {
    row(group, "ok", "0");
    row(group, "error_code", dg::save::error_code_name(loaded.error().code));
    row(group, "error_message", loaded.error().message);
    return;
  }
  const dg::save::BcsSaveGameFile& file = loaded.value();
  row(group, "ok", "1");
  row(group, "error_code", "Ok");
  row(group, "save_data_version", std::to_string(file.game.save_data_version));
  row(group, "coins", std::to_string(file.game.coins));
  row(group, "alcohol_max", std::to_string(file.game.alcohol_max));
  row(group, "unlocked_drink_ids", join_ints(file.game.unlocked_drink_ids));
  row(group, "seen_skill_ranks", join_ranks(file.game.seen_skill_ranks.entries));
  row(group, "last_saved_time_ticks", std::to_string(file.game.last_saved_time));
  row(group, "unknown_fields", std::to_string(file.unknown_fields.size()));
  row(group, "header_file_version", std::to_string(file.header.file_version));
  const dg::save::Result<std::string> saved = dg::save::save_bcs_savegame_file(file);
  if (!saved.ok()) {
    row(group, "save_ok", "0");
    row(group, "save_error_code", dg::save::error_code_name(saved.error().code));
    row(group, "save_error_message", saved.error().message);
    return;
  }
  row(group, "save_ok", "1");
  row(group, "roundtrip_bytes", std::to_string(saved.value().size()));
  row(group, "roundtrip_sha256", sha256_hex(saved.value()));
  row(group, "roundtrip_byte_exact", saved.value() == bytes ? "1" : "0");
}

void probe_system_file(const std::string& group, const fs::path& path) {
  std::string bytes;
  if (!read_file(path, bytes)) {
    row(group, "read_error", path.string());
    return;
  }
  row(group, "input_bytes", std::to_string(bytes.size()));
  row(group, "input_sha256", sha256_hex(bytes));
  const dg::save::Result<dg::save::BcsSystemSaveFile> loaded =
      dg::save::load_bcs_system_save_file(bytes);
  if (!loaded.ok()) {
    row(group, "ok", "0");
    row(group, "error_code", dg::save::error_code_name(loaded.error().code));
    row(group, "error_message", loaded.error().message);
    return;
  }
  const dg::save::BcsSystemSaveFile& file = loaded.value();
  row(group, "ok", "1");
  row(group, "error_code", "Ok");
  row(group, "save_data_version", std::to_string(file.data.save_data_version));
  row(group, "culture_name", file.data.culture_name);
  row(group, "unknown_fields", std::to_string(file.unknown_fields.size()));
  const dg::save::Result<std::string> saved =
      dg::save::save_bcs_system_save_file(file);
  if (!saved.ok()) {
    row(group, "save_ok", "0");
    row(group, "save_error_message", saved.error().message);
    return;
  }
  row(group, "save_ok", "1");
  row(group, "roundtrip_bytes", std::to_string(saved.value().size()));
  row(group, "roundtrip_sha256", sha256_hex(saved.value()));
  row(group, "roundtrip_byte_exact", saved.value() == bytes ? "1" : "0");
}

void probe_corrupt_game(const std::string& group, std::string bytes) {
  row(group, "input_bytes", std::to_string(bytes.size()));
  row(group, "input_sha256", sha256_hex(bytes));
  const dg::save::Result<dg::save::BcsSaveGameFile> loaded =
      dg::save::load_bcs_savegame_file(bytes);
  row(group, "ok", loaded.ok() ? "1" : "0");
  row(group, "error_code", loaded.ok() ? "Ok" : dg::save::error_code_name(loaded.error().code));
  if (!loaded.ok()) row(group, "error_message", loaded.error().message);
}

void probe_ini_file(const std::string& group, const fs::path& path, bool typed) {
  std::string bytes;
  if (!read_file(path, bytes)) {
    row(group, "read_error", path.string());
    return;
  }
  row(group, "input_bytes", std::to_string(bytes.size()));
  row(group, "input_sha256", sha256_hex(bytes));
  const dg::save::Result<dg::save::IniDocument> parsed =
      dg::save::IniDocument::parse(bytes);
  if (!parsed.ok()) {
    row(group, "parse_ok", "0");
    row(group, "error_code", dg::save::error_code_name(parsed.error().code));
    row(group, "error_message", parsed.error().message);
    return;
  }
  const dg::save::IniDocument& doc = parsed.value();
  row(group, "parse_ok", "1");
  row(group, "lines", std::to_string(doc.lines.size()));
  row(group, "sections", std::to_string(doc.section_count()));
  const std::vector<std::string> bcs_keys = doc.keys(dg::save::kBcsGameUserSettingsIniSection);
  size_t kv_total = 0;
  size_t crlf = 0;
  size_t lf = 0;
  for (const auto& line : doc.lines) {
    if (line.kind == dg::save::IniLine::Kind::KeyValue) ++kv_total;
    if (line.eol == "\r\n") ++crlf;
    if (line.eol == "\n") ++lf;
  }
  row(group, "key_values", std::to_string(kv_total));
  row(group, "bcs_section_keys", std::to_string(bcs_keys.size()));
  row(group, "crlf_lines", std::to_string(crlf));
  row(group, "lf_lines", std::to_string(lf));
  row(group, "has_metadata_comment", bytes.rfind(";METADATA", 0) == 0 ? "1" : "0");
  const auto serialized = dg::save::serialize_ini_document(doc);
  row(group, "reserialize_ok", serialized.ok() ? "1" : "0");
  if (serialized.ok()) {
    row(group, "reserialize_byte_exact", serialized.value() == bytes ? "1" : "0");
  }
  if (!typed) return;
  std::vector<std::string> unknown;
  const dg::save::Result<dg::save::BcsGameUserSettings> settings =
      dg::save::bcs_game_user_settings_from_ini(doc, &unknown);
  if (!settings.ok()) {
    row(group, "typed_ok", "0");
    row(group, "typed_error_code", dg::save::error_code_name(settings.error().code));
    row(group, "typed_error_message", settings.error().message);
    return;
  }
  row(group, "typed_ok", "1");
  row(group, "unknown_keys", std::to_string(unknown.size()));
  row(group, "sound_volume_master", std::to_string(settings.value().sound_volume_master));
  row(group, "look_sensitivity_mouse", std::to_string(settings.value().look_sensitivity_mouse));
  row(group, "search_field_of_view", std::to_string(settings.value().search_field_of_view));
  row(group, "move_key_preset", settings.value().move_key_preset);
  row(group, "borderless_x", std::to_string(settings.value().borderless_render_resolution_x));
  row(group, "borderless_y", std::to_string(settings.value().borderless_render_resolution_y));
  const dg::save::BcsPaths ps4_paths = dg::save::bcs_paths_for_ps4(".");
  row(group, "bcs_paths_ps4_root", ps4_paths.save_root);
  row(group, "bcs_paths_ps4_legacy_root", ps4_paths.legacy_save_root);
  row(group, "bcs_paths_ps4_ini", ps4_paths.game_user_settings_ini);
  row(group, "bcs_paths_ps4_game_data", ps4_paths.game_data_path());
  row(group, "bcs_paths_ps4_challenge_data", ps4_paths.challenge_data_path());
  row(group, "bcs_paths_ps4_system_data", ps4_paths.system_data_path());
  row(group, "bcs_paths_ps4_default_root", dg::save::bcs_paths_for_ps4().save_root);
  row(group, "bcs_paths_ps4_default_legacy_root",
      dg::save::bcs_paths_for_ps4().legacy_save_root);
  const dg::save::BcsPaths host_paths =
      dg::save::bcs_paths_for_host("C:/Users/runneradmin/AppData/Local");
  row(group, "bcs_paths_host_root", host_paths.save_root);
  row(group, "bcs_paths_host_legacy_root", host_paths.legacy_save_root);
  row(group, "bcs_paths_host_ini", host_paths.game_user_settings_ini);
}

void dump_tree(const std::string& group, const fs::path& root) {
  std::error_code ec;
  std::vector<fs::path> files;
  if (fs::exists(root, ec)) {
    for (const auto& e : fs::recursive_directory_iterator(root, ec)) {
      if (e.is_regular_file(ec)) files.push_back(e.path());
    }
  }
  std::sort(files.begin(), files.end());
  row(group, "file_count", std::to_string(files.size()));
  for (const auto& f : files) file_row(group, root, f);
}

RuntimeEngineConfig make_config(const fs::path& repo_root, const fs::path& save_root,
                                std::uint64_t* fake_clock) {
  RuntimeEngineConfig cfg;
  cfg.repo_root = repo_root.string();
  cfg.save_root = save_root.string();
  cfg.language = "en";
  cfg.system_language = "en";
  cfg.skip_splash = true;
  cfg.write_boot_outputs = false;
  cfg.allow_missing_assets = true;
  cfg.viewport_width = 1280;
  cfg.viewport_height = 720;
  if (fake_clock != nullptr) {
    cfg.state_clock = [fake_clock]() -> std::uint64_t {
      *fake_clock += 1000000ULL;
      return *fake_clock;
    };
  }
  return cfg;
}

void emit_status(const std::string& group, const std::string& phase,
                 const RuntimeEngineStatus& s, const std::string& error) {
  row(group, phase + "_persistence_ready", s.persistence_ready ? "1" : "0");
  row(group, phase + "_persistence_disk", s.persistence_disk ? "1" : "0");
  row(group, phase + "_has_game_save", s.has_game_save ? "1" : "0");
  row(group, phase + "_persistence_saves", std::to_string(s.persistence_saves));
  row(group, phase + "_persistence_loads", std::to_string(s.persistence_loads));
  row(group, phase + "_boot_phase", s.boot_phase);
  row(group, phase + "_boot_language", s.boot_language);
  row(group, phase + "_last_error", s.last_error);
  row(group, phase + "_error", error);
}

void scenario_fresh(const std::string& group, const fs::path& repo_root,
                    const fs::path& save_root) {
  std::error_code ec;
  fs::remove_all(save_root, ec);
  fs::create_directories(save_root, ec);
  std::uint64_t clock = 1000000000ULL;
  RuntimeEngine engine(make_config(repo_root, save_root, &clock));
  std::string error;
  const bool init_ok = engine.initialize(&error);
  row(group, "initialize_ok", init_ok ? "1" : "0");
  emit_status(group, "init", engine.status(), error);
  error.clear();
  const bool start_ok = engine.start(&error);
  row(group, "start_ok", start_ok ? "1" : "0");
  emit_status(group, "start", engine.status(), error);
  error.clear();
  const bool new_ok = engine.beginNewGame(&error);
  row(group, "new_game_ok", new_ok ? "1" : "0");
  emit_status(group, "new_game", engine.status(), error);
  error.clear();
  const bool save_ok = engine.openSaveLoad(&error);
  row(group, "save_load_ok", save_ok ? "1" : "0");
  emit_status(group, "save_load", engine.status(), error);
  engine.shutdown();
  dump_tree(group, save_root);
}

void scenario_seeded_original(const std::string& group, const fs::path& repo_root,
                              const fs::path& save_root, const fs::path& live_dir,
                              const fs::path& ini_crlf) {
  std::error_code ec;
  fs::remove_all(save_root, ec);
  fs::create_directories(save_root, ec);
  fs::copy_file(live_dir / "GameData_live_run1.sav", save_root / "GameData.sav",
                fs::copy_options::overwrite_existing, ec);
  fs::copy_file(live_dir / "SystemData_live.sav", save_root / "SystemData.sav",
                fs::copy_options::overwrite_existing, ec);
  fs::copy_file(ini_crlf, save_root / "GameUserSettings.ini",
                fs::copy_options::overwrite_existing, ec);
  row(group, "seed_game_sha256", sha256_file(save_root / "GameData.sav"));
  row(group, "seed_system_sha256", sha256_file(save_root / "SystemData.sav"));
  row(group, "seed_ini_sha256", sha256_file(save_root / "GameUserSettings.ini"));
  std::uint64_t clock = 2000000000ULL;
  RuntimeEngine engine(make_config(repo_root, save_root, &clock));
  std::string error;
  const bool init_ok = engine.initialize(&error);
  row(group, "initialize_ok", init_ok ? "1" : "0");
  emit_status(group, "init", engine.status(), error);
  error.clear();
  const bool start_ok = engine.start(&error);
  row(group, "start_ok", start_ok ? "1" : "0");
  emit_status(group, "start", engine.status(), error);
  engine.shutdown();
  row(group, "after_game_sha256", sha256_file(save_root / "GameData.sav"));
  row(group, "after_system_sha256", sha256_file(save_root / "SystemData.sav"));
  row(group, "after_ini_sha256", sha256_file(save_root / "GameUserSettings.ini"));
  dump_tree(group, save_root);
}

void scenario_seeded_legacy(const std::string& group, const fs::path& repo_root,
                            const fs::path& save_root, const fs::path& legacy_src) {
  std::error_code ec;
  fs::remove_all(save_root, ec);
  ec.clear();
  if (fs::exists(legacy_src, ec)) {
    // Destination must not exist for the recursive directory copy to place
    // the legacy tree at save_root/save/profile.sav (no pre-create).
    fs::copy(legacy_src, save_root, fs::copy_options::recursive |
                                         fs::copy_options::overwrite_existing, ec);
  }
  row(group, "copied_from", "seeded DGRS root: " + legacy_src.filename().string());
  row(group, "copy_ok", ec ? "0" : "1");
  if (ec) row(group, "copy_error", ec.message());
  dump_tree(group + "_before", save_root);
  std::uint64_t clock = 3000000000ULL;
  RuntimeEngine engine(make_config(repo_root, save_root, &clock));
  std::string error;
  const bool init_ok = engine.initialize(&error);
  row(group, "initialize_ok", init_ok ? "1" : "0");
  emit_status(group, "init", engine.status(), error);
  error.clear();
  const bool start_ok = engine.start(&error);
  row(group, "start_ok", start_ok ? "1" : "0");
  emit_status(group, "start", engine.status(), error);
  engine.shutdown();
  dump_tree(group, save_root);
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 7) {
    std::cerr << "usage: fix10_agent33_live_save_probe <fixtures_dir> <live_dir> "
                 "<ini_crlf> <repo_root> <work_dir> <rows_json_out>\n";
    return 2;
  }
  const fs::path fixtures = argv[1];
  const fs::path live = argv[2];
  const fs::path ini_crlf = argv[3];
  const fs::path repo_root = argv[4];
  const fs::path work_dir = argv[5];
  const fs::path rows_out = argv[6];
  std::error_code ec;
  fs::create_directories(work_dir, ec);
  row("meta", "cxx_standard", std::to_string(__cplusplus));

  // --- Codec rows on live original captures and fixtures ----------------
  probe_game_file("cpp_live_game_run1", live / "GameData_live_run1.sav");
  probe_game_file("cpp_live_game_run2", live / "GameData_live_run2.sav");
  probe_system_file("cpp_live_system", live / "SystemData_live.sav");
  probe_game_file("cpp_fixture_file_version4",
                  fixtures / "bcs_savegame_file_version4.sav");
  probe_game_file("cpp_fixture_future_data_version",
                  fixtures / "bcs_savegame_future_data_version.sav");
  probe_game_file("cpp_fixture_scalars", fixtures / "bcs_savegame_scalars.sav");
  probe_system_file("cpp_fixture_system_culture",
                    fixtures / "bcs_system_culture.sav");
  {
    std::string bytes;
    read_file(live / "GameData_live_run1.sav", bytes);
    probe_corrupt_game("cpp_corrupt_truncated", bytes.substr(0, 100));
    std::string bad_magic = bytes;
    if (bad_magic.size() >= 4) bad_magic[0] = 'X';
    probe_corrupt_game("cpp_corrupt_bad_magic", bad_magic);
  }

  // --- INI rows ---------------------------------------------------------
  probe_ini_file("cpp_ini_original_live", ini_crlf, true);
  probe_ini_file("cpp_ini_fixture_minimal",
                 fixtures / "game_user_settings_minimal.ini", true);
  probe_ini_file("cpp_ini_fixture_corrupt",
                 fixtures / "game_user_settings_corrupt.ini", false);

  // --- PS4 RuntimeEngine persistence flow --------------------------------
  scenario_fresh("rt_fresh", repo_root, work_dir / "rt_fresh_root");
  scenario_seeded_original("rt_seeded_original", repo_root,
                           work_dir / "rt_seeded_original_root", live, ini_crlf);
  scenario_seeded_legacy("rt_seeded_legacy", repo_root,
                         work_dir / "rt_seeded_legacy_root",
                         work_dir / "rt_fresh_root");

  std::ofstream out(rows_out, std::ios::binary);
  (void)out;
  std::cout << "DONE\trows_out\t" << rows_out.string() << '\n';
  return 0;
}

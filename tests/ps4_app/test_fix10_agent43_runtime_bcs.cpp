// fix10 helper (agent-43) independent original-vs-port acceptance harness for
// PS4 RuntimeEngine BCS persistence (par07 P07-A/P07-B/P07-D).
//
// Black-box harness: drives the public RuntimeEngine API and inspects the
// bytes it reads/writes on disk against the live original captures recorded
// from the shipping exe (agent-39 par06) and committed fixtures.  It uses only
// the baseline public headers so the same binary builds on the pre-fix
// candidate and on the fixed tree; every row prints PASS or MISMATCH and the
// Python driver tools/rev/fix10_agent43_runtime_bcs_acceptance.py composes the
// evidence JSON.
//
// Usage:
//   dg_fix10_agent43_runtime_bcs <work_dir> <live_dir> [--gate]
//     work_dir : scratch directory (wiped and recreated)
//     live_dir : directory holding the four byte-exact live originals
//                (GameData_live.sav, GameData_live_run2.sav, SystemData.sav,
//                 GameUserSettings.ini)
//     --gate   : exit 1 if any ROW is MISMATCH (default: exit 0 after printing)
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <map>
#include <set>
#include <string>
#include <string_view>
#include <system_error>
#include <utility>
#include <vector>

#include "dg/persistence/paths.hpp"
#include "dg/persistence/service.hpp"
#include "dg/save/bcs_paths.hpp"
#include "dg/save/bcs_save.hpp"
#include "dg/save/gameplay.hpp"
#include "dg/save/gvas.hpp"
#include "ps4_app/runtime_engine.h"

#ifndef DG_RUNTIME_ENGINE_REPO_ROOT
#define DG_RUNTIME_ENGINE_REPO_ROOT "."
#endif
#ifndef DG_SAVE_FIXTURE_DIR
#define DG_SAVE_FIXTURE_DIR "."
#endif

namespace fs = std::filesystem;
using dg::ps4app::RuntimeEngine;
using dg::ps4app::RuntimeEngineConfig;
using dg::ps4app::RuntimeEngineStatus;

namespace {

// ---------------------------------------------------------------------------
// SHA-256 (FIPS 180-4), self-contained so row details carry exact hashes.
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
    const uint8_t zero = 0;
    while (buf_len_ != 56) update(&zero, 1);
    uint8_t lenbe[8];
    for (int i = 0; i < 8; ++i) {
      lenbe[7 - i] = static_cast<uint8_t>(bits >> (8 * i));
    }
    len_ = 0;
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

std::string sanitize(std::string v) {
  for (char& c : v) {
    if (c == '\t' || c == '\n' || c == '\r') c = ' ';
  }
  return v;
}

int g_mismatches = 0;

void row(const std::string& id, bool pass, const std::string& detail) {
  if (!pass) ++g_mismatches;
  std::printf("ROW\t%s\t%s\t%s\n", id.c_str(), pass ? "PASS" : "MISMATCH",
              sanitize(detail).c_str());
}

void obs(const std::string& id, const std::string& detail) {
  std::printf("OBS\t%s\t%s\n", id.c_str(), sanitize(detail).c_str());
}

bool read_file(const fs::path& p, std::string& out) {
  std::ifstream in(p, std::ios::binary);
  if (!in) return false;
  out.assign((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
  return true;
}

bool write_file(const fs::path& p, std::string_view data) {
  std::error_code ec;
  if (p.has_parent_path()) fs::create_directories(p.parent_path(), ec);
  std::ofstream out(p, std::ios::binary | std::ios::trunc);
  if (!out) return false;
  out.write(data.data(), static_cast<std::streamsize>(data.size()));
  return out.good();
}

struct FileEntry {
  std::string rel;
  std::uintmax_t size = 0;
  std::string sha256;
  std::string head_hex;  // first 4 bytes as hex
  bool dgrs_magic = false;
};

std::vector<FileEntry> tree_files(const fs::path& root) {
  std::vector<FileEntry> out;
  std::error_code ec;
  if (!fs::exists(root, ec)) return out;
  for (auto it = fs::recursive_directory_iterator(root, ec);
       it != fs::recursive_directory_iterator(); it.increment(ec)) {
    if (ec) break;
    if (!it->is_regular_file(ec)) continue;
    FileEntry e;
    e.rel = fs::relative(it->path(), root, ec).generic_string();
    e.size = fs::file_size(it->path(), ec);
    std::string data;
    if (read_file(it->path(), data)) {
      e.sha256 = sha256_hex(data);
      static const char* k = "0123456789abcdef";
      for (size_t i = 0; i < 4; ++i) {
        const uint8_t b = i < data.size() ? static_cast<uint8_t>(data[i]) : 0;
        e.head_hex.push_back(k[b >> 4]);
        e.head_hex.push_back(k[b & 0xF]);
      }
      e.dgrs_magic = data.size() >= 4 && data.compare(0, 4, "DGRS") == 0;
    }
    out.push_back(std::move(e));
  }
  std::sort(out.begin(), out.end(),
            [](const FileEntry& a, const FileEntry& b) { return a.rel < b.rel; });
  return out;
}

std::string tree_summary(const std::vector<FileEntry>& files) {
  std::string s;
  for (const FileEntry& f : files) {
    if (!s.empty()) s += ",";
    s += f.rel + ":" + std::to_string(f.size) + ":" + f.sha256.substr(0, 12);
    if (f.dgrs_magic) s += "(DGRS)";
  }
  return s.empty() ? "(empty)" : s;
}

std::vector<const FileEntry*> dgrs_files(const std::vector<FileEntry>& files) {
  std::vector<const FileEntry*> out;
  for (const FileEntry& f : files) {
    if (f.dgrs_magic) out.push_back(&f);
  }
  return out;
}

// ---------------------------------------------------------------------------
// GVAS inspection (container strict; typed values read raw from properties so
// a SaveDataVersion policy difference never hides the on-disk value).
// ---------------------------------------------------------------------------
struct GvasInfo {
  bool exists = false;
  std::uintmax_t size = 0;
  std::string sha256;
  bool magic_gvas = false;
  bool parsed = false;
  std::string parse_error;
  int file_version = -1;
  std::string class_name;
  bool has_sdv = false;
  int32_t sdv = 0;
  bool has_culture = false;
  std::string culture;
};

GvasInfo inspect_gvas(const fs::path& p) {
  GvasInfo info;
  std::string bytes;
  if (!read_file(p, bytes)) return info;
  info.exists = true;
  info.size = bytes.size();
  info.sha256 = sha256_hex(bytes);
  info.magic_gvas = bytes.size() >= 4 && bytes.compare(0, 4, "GVAS") == 0;
  if (!info.magic_gvas) return info;
  dg::save::Result<dg::save::GvasDocument> parsed = dg::save::parse_gvas(bytes);
  if (!parsed.ok()) {
    info.parse_error = parsed.error().message;
    return info;
  }
  const dg::save::GvasDocument& doc = parsed.value();
  info.parsed = true;
  info.file_version = doc.header.file_version;
  info.class_name = doc.class_name.text();
  if (const dg::save::GvasProperty* sdv = doc.find("SaveDataVersion")) {
    if (sdv->type_name() == "IntProperty") {
      info.has_sdv = true;
      info.sdv = sdv->value.int_value;
    }
  }
  if (const dg::save::GvasProperty* c = doc.find("CultureName")) {
    if (c->type_name() == "StrProperty") {
      info.has_culture = true;
      info.culture = c->value.string_value.text();
    }
  }
  return info;
}

// ---------------------------------------------------------------------------
// Minimal independent INI structure scan (sections, key=value lines, CRLF).
// ---------------------------------------------------------------------------
struct IniInfo {
  bool exists = false;
  std::uintmax_t size = 0;
  std::string sha256;
  int crlf_lines = 0;
  int bare_lf_lines = 0;
  std::vector<std::string> sections;
  std::set<std::string> key_paths;  // "section/key"
  std::vector<std::string> key_names;  // "key" across all sections
  bool has_metadata_comment = false;
  bool bcs_section = false;
  int bcs_key_count = 0;
};

std::string trim_cr(std::string s) {
  while (!s.empty() && (s.back() == '\r' || s.back() == '\n')) s.pop_back();
  return s;
}

std::string trim_ws(const std::string& s) {
  size_t a = 0, b = s.size();
  while (a < b && (s[a] == ' ' || s[a] == '\t')) ++a;
  while (b > a && (s[b - 1] == ' ' || s[b - 1] == '\t')) --b;
  return s.substr(a, b - a);
}

IniInfo inspect_ini(const fs::path& p) {
  IniInfo info;
  std::string bytes;
  if (!read_file(p, bytes)) return info;
  info.exists = true;
  info.size = bytes.size();
  info.sha256 = sha256_hex(bytes);
  for (size_t i = 0; i < bytes.size(); ++i) {
    if (bytes[i] == '\n') {
      if (i > 0 && bytes[i - 1] == '\r') {
        ++info.crlf_lines;
      } else {
        ++info.bare_lf_lines;
      }
    }
  }
  std::string section;
  size_t pos = 0;
  while (pos <= bytes.size()) {
    size_t nl = bytes.find('\n', pos);
    std::string line = trim_cr(bytes.substr(pos, nl == std::string::npos ? std::string::npos : nl - pos));
    if (pos >= bytes.size()) break;
    pos = nl == std::string::npos ? bytes.size() + 1 : nl + 1;
    const std::string trimmed = trim_ws(line);
    if (trimmed.empty()) continue;
    if (trimmed[0] == ';') {
      if (trimmed.find("METADATA") != std::string::npos) info.has_metadata_comment = true;
      continue;
    }
    if (trimmed[0] == '[' && trimmed.back() == ']') {
      section = trimmed.substr(1, trimmed.size() - 2);
      info.sections.push_back(section);
      if (section == "/Script/Bacchus.BCS_GameUserSettings") info.bcs_section = true;
      continue;
    }
    const size_t eq = trimmed.find('=');
    if (eq != std::string::npos) {
      const std::string key = trim_ws(trimmed.substr(0, eq));
      info.key_paths.insert(section + "/" + key);
      info.key_names.push_back(key);
      if (section == "/Script/Bacchus.BCS_GameUserSettings") ++info.bcs_key_count;
    }
  }
  return info;
}

bool ini_preserves_seed(const IniInfo& seed, const IniInfo& after) {
  if (!after.exists) return false;
  if (!after.bcs_section) return false;
  for (const std::string& section : seed.sections) {
    if (std::find(after.sections.begin(), after.sections.end(), section) ==
        after.sections.end()) {
      return false;
    }
  }
  for (const std::string& key : seed.key_paths) {
    if (after.key_paths.find(key) == after.key_paths.end()) return false;
  }
  return true;
}

std::string join_sections(const std::vector<std::string>& sections) {
  std::string s;
  for (const std::string& x : sections) {
    if (!s.empty()) s += "|";
    s += x;
  }
  return s.empty() ? "(none)" : s;
}

// ---------------------------------------------------------------------------
// RuntimeEngine helpers.
// ---------------------------------------------------------------------------
RuntimeEngineConfig make_config(const fs::path& repo_root, const fs::path& save_root,
                                std::uint64_t* clock) {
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
  if (clock != nullptr) {
    cfg.state_clock = [clock]() -> std::uint64_t {
      *clock += 1'000'000ULL;
      return *clock;
    };
  }
  return cfg;
}

struct RunObs {
  bool init_ok = false;
  bool start_ok = false;
  bool persistence_ready = false;
  bool persistence_disk = false;
  bool has_game_save_after_init = false;
  bool has_game_save_after_start = false;
  bool has_game_save_final = false;
  std::uint64_t saves = 0;
  std::uint64_t loads = 0;
  std::string boot_language;
  std::string boot_phase;
  std::string save_root;
  std::string init_error;
  std::string start_error;
  std::string flow_error;
  bool flow_ok = false;
  bool open_saveload_ok = false;
  bool current_title = false;
  std::vector<std::string> notes;
};

RunObs run_engine(const fs::path& repo_root, const fs::path& save_root, bool full_flow,
                  bool open_saveload, std::uint64_t* clock) {
  RunObs o;
  RuntimeEngineConfig cfg = make_config(repo_root, save_root, clock);
  RuntimeEngine engine(cfg);
  std::string err;
  o.init_ok = engine.initialize(&err);
  o.init_error = err;
  if (!o.init_ok) return o;
  {
    const RuntimeEngineStatus& s = engine.status();
    o.persistence_ready = s.persistence_ready;
    o.persistence_disk = s.persistence_disk;
    o.has_game_save_after_init = s.has_game_save;
    o.save_root = s.save_root;
    o.notes = s.notes;
  }
  err.clear();
  o.start_ok = engine.start(&err);
  o.start_error = err;
  {
    const RuntimeEngineStatus& s = engine.status();
    o.has_game_save_after_start = s.has_game_save;
    o.boot_language = s.boot_language;
    o.boot_phase = s.boot_phase;
  }
  engine.tick(1.0 / 60.0);
  if (o.start_ok && full_flow) {
    err.clear();
    o.flow_ok = engine.runFullFlow(&err);
    o.flow_error = err;
    engine.tick(1.0 / 60.0);
  }
  if (o.start_ok && open_saveload) {
    err.clear();
    o.open_saveload_ok = engine.openSaveLoad(&err);
    engine.tick(1.0 / 60.0);
  }
  {
    const RuntimeEngineStatus& s = engine.status();
    o.saves = s.persistence_saves;
    o.loads = s.persistence_loads;
    o.has_game_save_final = s.has_game_save;
    if (o.boot_language.empty()) o.boot_language = s.boot_language;
    if (o.boot_phase.empty()) o.boot_phase = s.boot_phase;
    o.current_title = s.boot_reached_title;
  }
  engine.shutdown();
  return o;
}

// ---------------------------------------------------------------------------
// Scenarios.
// ---------------------------------------------------------------------------
constexpr const char* kGameDataLiveSha =
    "29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72";
constexpr const char* kGameDataLive2Sha =
    "67899788d0fa0522a5b0053e4583b7398bcded1f010cc6a507cba56694d9f80a";
constexpr const char* kSystemLiveSha =
    "7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0";
constexpr const char* kIniLiveSha =
    "270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d";

bool verify_live_inputs(const fs::path& live_dir) {
  struct Expect {
    const char* name;
    size_t size;
    const char* sha;
  };
  const Expect expects[] = {
      {"GameData_live.sav", 2190, kGameDataLiveSha},
      {"GameData_live_run2.sav", 2190, kGameDataLive2Sha},
      {"SystemData.sav", 1866, kSystemLiveSha},
      {"GameUserSettings.ini", 2232, kIniLiveSha},
  };
  bool all_ok = true;
  for (const Expect& e : expects) {
    std::string bytes;
    const bool ok_read = read_file(live_dir / e.name, bytes);
    const bool ok_size = ok_read && bytes.size() == e.size;
    const bool ok_sha = ok_read && sha256_hex(bytes) == e.sha;
    row(std::string("LIVE-INPUT-") + e.name, ok_size && ok_sha,
        std::string("bytes=") + (ok_read ? std::to_string(bytes.size()) : "missing") +
            " expected=" + std::to_string(e.size) + " sha256=" +
            (ok_read ? sha256_hex(bytes) : "n/a") + " expected_sha=" + e.sha);
    all_ok = all_ok && ok_size && ok_sha;
  }
  return all_ok;
}

void seed_live(const fs::path& live_dir, const fs::path& root) {
  std::error_code ec;
  fs::remove_all(root, ec);
  fs::create_directories(root, ec);
  fs::copy_file(live_dir / "GameData_live.sav", root / "GameData.sav",
                fs::copy_options::overwrite_existing, ec);
  fs::copy_file(live_dir / "SystemData.sav", root / "SystemData.sav",
                fs::copy_options::overwrite_existing, ec);
  fs::copy_file(live_dir / "GameUserSettings.ini", root / "GameUserSettings.ini",
                fs::copy_options::overwrite_existing, ec);
}

void scenario_fresh(const fs::path& repo_root, const fs::path& work,
                    std::uint64_t* clock) {
  const fs::path root = work / "fresh_root";
  std::error_code ec;
  fs::remove_all(root, ec);
  fs::create_directories(root, ec);

  const RunObs run = run_engine(repo_root, root, /*full_flow=*/true,
                                /*open_saveload=*/true, clock);
  const std::vector<FileEntry> files = tree_files(root);

  obs("fresh_status",
      "init=" + std::string(run.init_ok ? "1" : "0") + " start=" +
          std::string(run.start_ok ? "1" : "0") + " flow=" +
          std::string(run.flow_ok ? "1" : "0") + " saveload=" +
          std::string(run.open_saveload_ok ? "1" : "0") + " saves=" +
          std::to_string(run.saves) + " loads=" + std::to_string(run.loads) +
          " has_game_save_init=" +
          std::string(run.has_game_save_after_init ? "1" : "0") +
          " has_game_save_final=" +
          std::string(run.has_game_save_final ? "1" : "0") +
          " boot_lang=" + run.boot_language + " boot_phase=" + run.boot_phase +
          " save_root=" + run.save_root + " init_err=" + run.init_error +
          " start_err=" + run.start_error + " flow_err=" + run.flow_error);
  obs("fresh_tree", tree_summary(files));

  const GvasInfo gd = inspect_gvas(root / "GameData.sav");
  row("RT-FRESH-GAMEDATA",
      gd.exists && gd.magic_gvas && gd.parsed &&
          gd.class_name == "/Script/Bacchus.BCS_SaveGame",
      "exists=" + std::string(gd.exists ? "1" : "0") + " bytes=" +
          std::to_string(gd.size) + " sha256=" + gd.sha256 +
          " gvas=" + std::string(gd.magic_gvas ? "1" : "0") + " parsed=" +
          std::string(gd.parsed ? "1" : "0") + " class=" + gd.class_name +
          " parse_err=" + gd.parse_error);

  const GvasInfo sys = inspect_gvas(root / "SystemData.sav");
  row("RT-FRESH-SYSTEMDATA",
      sys.exists && sys.magic_gvas && sys.parsed &&
          sys.class_name == "/Script/Bacchus.BCS_SystemSaveGame",
      "exists=" + std::string(sys.exists ? "1" : "0") + " bytes=" +
          std::to_string(sys.size) + " sha256=" + sys.sha256 + " class=" +
          sys.class_name + " has_sdv=" + std::string(sys.has_sdv ? "1" : "0") +
          " sdv=" + std::to_string(sys.sdv) + " culture=" + sys.culture +
          " parse_err=" + sys.parse_error);

  row("RT-FRESH-SYSTEM-SDV", sys.parsed && sys.has_sdv && sys.sdv == 1,
      "has_SaveDataVersion=" + std::string(sys.has_sdv ? "1" : "0") +
          " value=" + std::to_string(sys.sdv) +
          " expected=1 (live original SystemData: first launch, run1 and run2 all 1866 B v1)");

  const IniInfo ini = inspect_ini(root / "GameUserSettings.ini");
  row("RT-FRESH-INI",
      ini.exists && ini.bcs_section && ini.bcs_key_count >= 16,
      "exists=" + std::string(ini.exists ? "1" : "0") + " bytes=" +
          std::to_string(ini.size) + " sha256=" + ini.sha256 + " sections=" +
          join_sections(ini.sections) + " bcs_section=" +
          std::string(ini.bcs_section ? "1" : "0") + " bcs_keys=" +
          std::to_string(ini.bcs_key_count) + " total_keys=" +
          std::to_string(ini.key_names.size()) + " crlf=" +
          std::to_string(ini.crlf_lines) + " bare_lf=" +
          std::to_string(ini.bare_lf_lines));

  const std::vector<const FileEntry*> dgrs = dgrs_files(files);
  bool legacy_layout = false;
  for (const FileEntry& f : files) {
    if (f.rel == "save/profile.sav" || f.rel == "save/system.sav" ||
        f.rel == "save/challenge.sav" || f.rel == "config/settings.sav") {
      legacy_layout = true;
    }
  }
  row("RT-FRESH-NO-DGRS", dgrs.empty() && !legacy_layout,
      "dgrs_files=" + std::to_string(dgrs.size()) + " legacy_layout=" +
          std::string(legacy_layout ? "1" : "0"));
  for (const FileEntry* f : dgrs) {
    obs("fresh_dgrs_file", f->rel + " bytes=" + std::to_string(f->size));
  }

  row("RT-FRESH-GAMEDATA-SDV", gd.parsed && gd.has_sdv && gd.sdv == 19,
      "has_SaveDataVersion=" + std::string(gd.has_sdv ? "1" : "0") +
          " value=" + std::to_string(gd.sdv) +
          " expected=19 (live original writer value: run1/run2 captures)");

  row("RT-FRESH-SYSTEM-CULTURE", sys.parsed && sys.has_culture && sys.culture == "en",
      "has_CultureName=" + std::string(sys.has_culture ? "1" : "0") +
          " value='" + sys.culture + "' expected='en' (live original SystemData)");

  // Reload with a second engine on the same root.
  const RunObs reload = run_engine(repo_root, root, /*full_flow=*/false,
                                   /*open_saveload=*/true, clock);
  row("RT-FRESH-RELOAD",
      reload.init_ok && reload.start_ok && reload.open_saveload_ok &&
          reload.has_game_save_after_init && reload.loads >= 1 &&
          reload.boot_language == "en",
      "init=" + std::string(reload.init_ok ? "1" : "0") + " start=" +
          std::string(reload.start_ok ? "1" : "0") + " saveload=" +
          std::string(reload.open_saveload_ok ? "1" : "0") +
          " has_game_save=" +
          std::string(reload.has_game_save_after_init ? "1" : "0") +
          " loads=" + std::to_string(reload.loads) + " saves=" +
          std::to_string(reload.saves) + " boot_lang=" + reload.boot_language);
}

void scenario_live_seeded(const fs::path& repo_root, const fs::path& live_dir,
                          const fs::path& work, std::uint64_t* clock) {
  const fs::path root = work / "live_seeded_root";
  seed_live(live_dir, root);
  const IniInfo seed_ini = inspect_ini(live_dir / "GameUserSettings.ini");

  const RunObs run = run_engine(repo_root, root, /*full_flow=*/false,
                                /*open_saveload=*/true, clock);
  const std::vector<FileEntry> files = tree_files(root);
  obs("live_seeded_status",
      "init=" + std::string(run.init_ok ? "1" : "0") + " start=" +
          std::string(run.start_ok ? "1" : "0") + " saveload=" +
          std::string(run.open_saveload_ok ? "1" : "0") + " ready=" +
          std::string(run.persistence_ready ? "1" : "0") + " has_game_save_init=" +
          std::string(run.has_game_save_after_init ? "1" : "0") +
          " has_game_save_final=" +
          std::string(run.has_game_save_final ? "1" : "0") + " loads=" +
          std::to_string(run.loads) + " saves=" + std::to_string(run.saves) +
          " boot_lang=" + run.boot_language + " boot_phase=" + run.boot_phase +
          " init_err=" + run.init_error + " start_err=" + run.start_error);
  obs("live_seeded_tree", tree_summary(files));

  row("RT-LIVE-ACCEPT",
      run.init_ok && run.start_ok && run.open_saveload_ok &&
          run.persistence_ready && run.has_game_save_after_init &&
          run.boot_language == "en" && run.boot_phase == "title",
      "init=" + std::string(run.init_ok ? "1" : "0") + " start=" +
          std::string(run.start_ok ? "1" : "0") + " ready=" +
          std::string(run.persistence_ready ? "1" : "0") +
          " has_game_save=" +
          std::string(run.has_game_save_after_init ? "1" : "0") +
          " boot_lang=" + run.boot_language + " boot_phase=" + run.boot_phase);

  const GvasInfo gd = inspect_gvas(root / "GameData.sav");
  row("RT-LIVE-GAMEDATA-PRESERVED",
      run.has_game_save_after_init && gd.exists && gd.parsed &&
          gd.class_name == "/Script/Bacchus.BCS_SaveGame" && gd.has_sdv &&
          gd.sdv == 19,
      "loaded=" + std::string(run.has_game_save_after_init ? "1" : "0") +
          " bytes=" + std::to_string(gd.size) + " sha256=" + gd.sha256 +
          " class=" + gd.class_name + " sdv=" + std::to_string(gd.sdv) +
          " parse_err=" + gd.parse_error);

  const GvasInfo sys = inspect_gvas(root / "SystemData.sav");
  row("RT-LIVE-SYSTEM-EN",
      run.has_game_save_after_init && sys.exists && sys.parsed &&
          sys.class_name == "/Script/Bacchus.BCS_SystemSaveGame" &&
          sys.has_culture && sys.culture == "en",
      "loaded=" + std::string(run.has_game_save_after_init ? "1" : "0") +
          " bytes=" + std::to_string(sys.size) + " sha256=" + sys.sha256 +
          " class=" + sys.class_name + " sdv=" + std::to_string(sys.sdv) +
          " culture='" + sys.culture + "'");

  const IniInfo ini = inspect_ini(root / "GameUserSettings.ini");
  const bool ini_ok = ini.exists &&
                      (ini.sha256 == kIniLiveSha ||
                       (ini_preserves_seed(seed_ini, ini) && ini.bare_lf_lines == 0));
  row("RT-LIVE-INI-PRESERVED",
      run.has_game_save_after_init && ini_ok,
      "loaded=" + std::string(run.has_game_save_after_init ? "1" : "0") +
          " bytes=" + std::to_string(ini.size) + " sha256=" + ini.sha256 +
          " expected_sha=" + kIniLiveSha + " crlf=" +
          std::to_string(ini.crlf_lines) + " bare_lf=" +
          std::to_string(ini.bare_lf_lines) + " sections=" +
          join_sections(ini.sections) + " keys=" +
          std::to_string(ini.key_names.size()));

  const std::vector<const FileEntry*> dgrs = dgrs_files(files);
  row("RT-LIVE-NO-DGRS", dgrs.empty(),
      "dgrs_files=" + std::to_string(dgrs.size()));
  for (const FileEntry* f : dgrs) {
    obs("live_seeded_dgrs_file", f->rel + " bytes=" + std::to_string(f->size));
  }
}

void scenario_live_roundtrip(const fs::path& repo_root, const fs::path& live_dir,
                             const fs::path& work, std::uint64_t* clock) {
  const fs::path root = work / "live_roundtrip_root";
  seed_live(live_dir, root);
  const IniInfo seed_ini = inspect_ini(live_dir / "GameUserSettings.ini");

  const RunObs run = run_engine(repo_root, root, /*full_flow=*/true,
                                /*open_saveload=*/true, clock);
  const std::vector<FileEntry> files = tree_files(root);
  obs("live_roundtrip_status",
      "init=" + std::string(run.init_ok ? "1" : "0") + " start=" +
          std::string(run.start_ok ? "1" : "0") + " flow=" +
          std::string(run.flow_ok ? "1" : "0") + " saveload=" +
          std::string(run.open_saveload_ok ? "1" : "0") + " saves=" +
          std::to_string(run.saves) + " loads=" + std::to_string(run.loads) +
          " has_game_save_init=" +
          std::string(run.has_game_save_after_init ? "1" : "0") +
          " has_game_save_final=" +
          std::string(run.has_game_save_final ? "1" : "0") + " flow_err=" +
          run.flow_error);
  obs("live_roundtrip_tree", tree_summary(files));
  obs("live_roundtrip_ini_seed", "bytes=" + std::to_string(seed_ini.size) +
      " keys=" + std::to_string(seed_ini.key_names.size()) +
      " sections=" + join_sections(seed_ini.sections));

  const std::vector<const FileEntry*> dgrs = dgrs_files(files);
  row("RT-LIVE-FLOW-NO-DGRS", dgrs.empty(),
      "dgrs_files=" + std::to_string(dgrs.size()));

  const GvasInfo gd = inspect_gvas(root / "GameData.sav");
  row("RT-LIVE-FLOW-GAMEDATA",
      run.has_game_save_after_init && gd.exists && gd.parsed &&
          gd.class_name == "/Script/Bacchus.BCS_SaveGame" && gd.has_sdv &&
          gd.sdv == 19,
      "loaded=" + std::string(run.has_game_save_after_init ? "1" : "0") +
          " exists=" + std::string(gd.exists ? "1" : "0") + " bytes=" +
          std::to_string(gd.size) + " sha256=" + gd.sha256 + " class=" +
          gd.class_name + " sdv=" + std::to_string(gd.sdv) + " parse_err=" +
          gd.parse_error);

  const GvasInfo sys = inspect_gvas(root / "SystemData.sav");
  row("RT-LIVE-FLOW-SYSTEM-EN",
      run.has_game_save_after_init && sys.exists && sys.parsed &&
          sys.class_name == "/Script/Bacchus.BCS_SystemSaveGame" &&
          sys.has_culture && sys.culture == "en",
      "loaded=" + std::string(run.has_game_save_after_init ? "1" : "0") +
          " bytes=" + std::to_string(sys.size) + " sha256=" + sys.sha256 +
          " class=" + sys.class_name + " sdv=" + std::to_string(sys.sdv) +
          " culture='" + sys.culture + "'");

  const IniInfo ini = inspect_ini(root / "GameUserSettings.ini");
  row("RT-LIVE-FLOW-INI-SHAPE",
      run.has_game_save_after_init && ini.exists && ini_preserves_seed(seed_ini, ini),
      "loaded=" + std::string(run.has_game_save_after_init ? "1" : "0") +
          " bytes=" + std::to_string(ini.size) + " sha256=" + ini.sha256 +
          " sections=" + join_sections(ini.sections) + " total_keys=" +
          std::to_string(ini.key_names.size()) + " bcs_keys=" +
          std::to_string(ini.bcs_key_count) + " crlf=" +
          std::to_string(ini.crlf_lines) + " bare_lf=" +
          std::to_string(ini.bare_lf_lines) + " metadata_comment=" +
          std::string(ini.has_metadata_comment ? "1" : "0") +
          " seed_keys=" + std::to_string(seed_ini.key_names.size()));

  const RunObs reload = run_engine(repo_root, root, /*full_flow=*/false,
                                   /*open_saveload=*/true, clock);
  row("RT-LIVE-FLOW-RELOAD",
      reload.init_ok && reload.start_ok && reload.open_saveload_ok &&
          reload.has_game_save_after_init && reload.loads >= 1 &&
          reload.boot_language == "en",
      "init=" + std::string(reload.init_ok ? "1" : "0") + " start=" +
          std::string(reload.start_ok ? "1" : "0") + " saveload=" +
          std::string(reload.open_saveload_ok ? "1" : "0") +
          " has_game_save=" +
          std::string(reload.has_game_save_after_init ? "1" : "0") +
          " loads=" + std::to_string(reload.loads) + " boot_lang=" +
          reload.boot_language);
}

void scenario_v4_fixture(const fs::path& repo_root, const fs::path& work,
                         std::uint64_t* clock) {
  const fs::path root = work / "v4_root";
  std::error_code ec;
  fs::remove_all(root, ec);
  fs::create_directories(root, ec);
  std::string fixture;
  const fs::path fixture_path =
      fs::path(DG_SAVE_FIXTURE_DIR) / "bcs_savegame_file_version4.sav";
  const bool copied = read_file(fixture_path, fixture) &&
                      write_file(root / "GameData.sav", fixture);

  const RunObs run = run_engine(repo_root, root, /*full_flow=*/false,
                                /*open_saveload=*/false, clock);
  const std::vector<FileEntry> files = tree_files(root);
  obs("v4_status",
      "fixture_copied=" + std::string(copied ? "1" : "0") + " init=" +
          std::string(run.init_ok ? "1" : "0") + " start=" +
          std::string(run.start_ok ? "1" : "0") + " has_game_save_init=" +
          std::string(run.has_game_save_after_init ? "1" : "0") +
          " has_game_save_final=" +
          std::string(run.has_game_save_final ? "1" : "0") + " ready=" +
          std::string(run.persistence_ready ? "1" : "0") + " init_err=" +
          run.init_error + " start_err=" + run.start_error);
  obs("v4_tree", tree_summary(files));

  row("RT-V4-LOAD",
      copied && run.init_ok && run.start_ok && run.persistence_ready &&
          run.has_game_save_after_init,
      "fixture=bcs_savegame_file_version4.sav init=" +
          std::string(run.init_ok ? "1" : "0") + " start=" +
          std::string(run.start_ok ? "1" : "0") + " has_game_save=" +
          std::string(run.has_game_save_after_init ? "1" : "0"));

  const std::vector<const FileEntry*> dgrs = dgrs_files(files);
  row("RT-V4-NO-DGRS", dgrs.empty(), "dgrs_files=" + std::to_string(dgrs.size()));
  for (const FileEntry& f : files) {
    if (f.rel == "GameData.sav") {
      obs("v4_gamedata_after", "bytes=" + std::to_string(f.size) + " sha256=" +
          f.sha256 + " head=" + f.head_hex);
    }
  }
}

void scenario_corrupt(const fs::path& repo_root, const fs::path& live_dir,
                      const fs::path& work, std::uint64_t* clock) {
  const fs::path root = work / "corrupt_root";
  std::error_code ec;
  fs::remove_all(root, ec);
  fs::create_directories(root, ec);
  std::string garbage = "GVAS";
  garbage.append(40, static_cast<char>(0xAB));
  write_file(root / "GameData.sav", garbage);
  std::string live_sys;
  if (read_file(live_dir / "SystemData.sav", live_sys) && live_sys.size() > 300) {
    write_file(root / "SystemData.sav", live_sys.substr(0, 300));  // truncated
  }
  write_file(root / "GameUserSettings.ini", "[broken\nnot_a_key_value\n");

  const RunObs run = run_engine(repo_root, root, /*full_flow=*/false,
                                /*open_saveload=*/false, clock);
  const std::vector<FileEntry> files = tree_files(root);
  obs("corrupt_status",
      "init=" + std::string(run.init_ok ? "1" : "0") + " start=" +
          std::string(run.start_ok ? "1" : "0") + " ready=" +
          std::string(run.persistence_ready ? "1" : "0") + " has_game_save=" +
          std::string(run.has_game_save_after_init ? "1" : "0") +
          " init_err=" + run.init_error + " start_err=" + run.start_error);
  obs("corrupt_tree", tree_summary(files));

  row("RT-CORRUPT-SAFE",
      run.init_ok && run.start_ok && run.persistence_ready &&
          !run.has_game_save_after_init,
      "init=" + std::string(run.init_ok ? "1" : "0") + " start=" +
          std::string(run.start_ok ? "1" : "0") + " ready=" +
          std::string(run.persistence_ready ? "1" : "0") +
          " has_game_save=" +
          std::string(run.has_game_save_after_init ? "1" : "0"));
}

void scenario_dgrs_seeded(const fs::path& repo_root, const fs::path& work,
                          std::uint64_t* clock) {
  const fs::path root = work / "dgrs_seeded_root";
  std::error_code ec;
  fs::remove_all(root, ec);
  fs::create_directories(root, ec);
  bool seeded = false;
  {
    const dg::persistence::PersistencePaths paths =
        dg::persistence::persistence_paths_for_root(root.string());
    const dg::persistence::PersistenceService service(paths);
    const dg::save::Result<void> dirs = service.ensure_directories();
    const dg::save::Result<void> saved =
        service.save_profile(dg::save::default_profile_save());
    seeded = dirs.ok() && saved.ok();
  }
  const std::vector<FileEntry> before = tree_files(root);
  obs("dgrs_seeded_before", tree_summary(before));

  const RunObs run = run_engine(repo_root, root, /*full_flow=*/false,
                                /*open_saveload=*/true, clock);
  const std::vector<FileEntry> after = tree_files(root);
  obs("dgrs_seeded_status",
      "seeded=" + std::string(seeded ? "1" : "0") + " init=" +
          std::string(run.init_ok ? "1" : "0") + " start=" +
          std::string(run.start_ok ? "1" : "0") + " has_game_save_init=" +
          std::string(run.has_game_save_after_init ? "1" : "0") +
          " has_game_save_final=" +
          std::string(run.has_game_save_final ? "1" : "0") + " loads=" +
          std::to_string(run.loads) + " saves=" + std::to_string(run.saves));
  obs("dgrs_seeded_after", tree_summary(after));

  const GvasInfo gd = inspect_gvas(root / "GameData.sav");
  const bool bcs_game_save = gd.exists && gd.parsed &&
                             gd.class_name == "/Script/Bacchus.BCS_SaveGame";
  row("RT-DGRS-SEEDED-POLICY",
      seeded && run.init_ok && run.start_ok && run.persistence_ready &&
          (!run.has_game_save_after_init || bcs_game_save),
      "seeded=" + std::string(seeded ? "1" : "0") + " init=" +
          std::string(run.init_ok ? "1" : "0") + " start=" +
          std::string(run.start_ok ? "1" : "0") + " has_game_save=" +
          std::string(run.has_game_save_after_init ? "1" : "0") +
          " bcs_GameData.sav=" + std::string(bcs_game_save ? "1" : "0"));
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 3) {
    std::fprintf(stderr,
                 "usage: %s <work_dir> <live_dir> [--gate]\n", argv[0]);
    return 2;
  }
  bool gate = false;
  for (int i = 3; i < argc; ++i) {
    if (std::string_view(argv[i]) == "--gate") gate = true;
  }
  const fs::path work = argv[1];
  const fs::path live_dir = argv[2];
  const fs::path repo_root = DG_RUNTIME_ENGINE_REPO_ROOT;
  std::error_code ec;
  fs::remove_all(work, ec);
  fs::create_directories(work, ec);
  if (ec) {
    std::fprintf(stderr, "cannot create work dir: %s\n", ec.message().c_str());
    return 2;
  }

  const bool live_ok = verify_live_inputs(live_dir);
  if (!live_ok) {
    std::fprintf(stderr, "live capture inputs missing or hash-mismatched\n");
    return 2;
  }

  std::uint64_t clock = 1'000'000'000ULL;
  scenario_fresh(repo_root, work, &clock);
  scenario_live_seeded(repo_root, live_dir, work, &clock);
  scenario_live_roundtrip(repo_root, live_dir, work, &clock);
  scenario_v4_fixture(repo_root, work, &clock);
  scenario_corrupt(repo_root, live_dir, work, &clock);
  scenario_dgrs_seeded(repo_root, work, &clock);

  std::printf("SUMMARY\tmismatches=%d gate=%s\n", g_mismatches,
              gate ? "on" : "off");
  if (gate && g_mismatches > 0) return 1;
  return 0;
}

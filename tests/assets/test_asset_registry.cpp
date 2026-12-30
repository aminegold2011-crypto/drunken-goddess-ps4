// test_asset_registry.cpp - Host unit tests for dg::assets::AssetRegistry (r10).
//
// The fixture is generated into the build directory by
// tests/assets/make_asset_registry_fixture.py from committed text fragments
// plus the committed synthetic source payloads. argv[1] is the generated asset
// root (containing manifest.json, packs/, video/).
#include "assets/asset_registry.h"

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <optional>
#include <sstream>
#include <string>
#include <string_view>
#include <system_error>
#include <vector>

namespace {

using namespace dg::assets;
using MountOptions = AssetRegistry::MountOptions;
namespace fs = std::filesystem;

int g_checks = 0;
int g_failures = 0;
std::string g_section = "init";

void FailMsg(const char* file, int line, const std::string& message) {
  ++g_failures;
  std::cout << "  FAIL [" << g_section << "] " << file << ":" << line << ": "
            << message << "\n";
}

#define CHECK(expr)                                                     \
  do {                                                                  \
    ++g_checks;                                                         \
    if (!(expr)) FailMsg(__FILE__, __LINE__, #expr);                    \
  } while (0)

#define CHECK_MSG(expr, msg)                                            \
  do {                                                                  \
    ++g_checks;                                                         \
    if (!(expr))                                                        \
      FailMsg(__FILE__, __LINE__, std::string(#expr) + " (" + (msg) + ")"); \
  } while (0)

#define CHECK_EQ(a, b)                                                  \
  do {                                                                  \
    ++g_checks;                                                         \
    const auto lhs_ = (a);                                              \
    const auto rhs_ = (b);                                              \
    if (!(lhs_ == rhs_)) {                                              \
      std::ostringstream os_;                                           \
      os_ << #a " == " #b " (got " << lhs_ << " vs " << rhs_ << ")";    \
      FailMsg(__FILE__, __LINE__, os_.str());                           \
    }                                                                   \
  } while (0)

void CheckStatus(const Status& status, ErrorCode expected, const char* label,
                 int line) {
  ++g_checks;
  if (status.code != expected) {
    std::ostringstream os;
    os << label << ": expected status " << error_code_name(expected)
       << ", got " << error_code_name(status.code) << " (" << status.message
       << ")";
    FailMsg("test_asset_registry.cpp", line, os.str());
  }
  if (status.code != ErrorCode::Ok && status.message.empty()) {
    FailMsg("test_asset_registry.cpp", line,
            std::string(label) + ": error status has empty message");
  }
}

#define CHECK_OK(status) CheckStatus((status), ErrorCode::Ok, #status, __LINE__)
#define CHECK_STATUS(status, code) \
  CheckStatus((status), (code), #status, __LINE__)

void BeginTest(const char* name) {
  g_section = name;
  std::cout << "[test] " << name << "\n";
}

// ---------------------------------------------------------------------------
// Filesystem helpers
// ---------------------------------------------------------------------------

std::optional<std::string> GetEnvValue(const char* name) {
#if defined(_MSC_VER)
  char* value = nullptr;
  size_t length = 0;
  if (_dupenv_s(&value, &length, name) != 0 || value == nullptr) {
    return std::nullopt;
  }
  std::string result(value);
  std::free(value);
  return result;
#else
  const char* value = std::getenv(name);
  if (value == nullptr) return std::nullopt;
  return std::string(value);
#endif
}

bool ReadTextFile(const fs::path& path, std::string& out) {
  std::ifstream in(path, std::ios::binary);
  if (!in) return false;
  std::ostringstream ss;
  ss << in.rdbuf();
  if (in.bad()) return false;
  out = ss.str();
  return true;
}

bool WriteTextFile(const fs::path& path, const std::string& text) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  if (!out) return false;
  out.write(text.data(), static_cast<std::streamsize>(text.size()));
  return static_cast<bool>(out);
}

bool ReadBytesFile(const fs::path& path, std::vector<uint8_t>& out) {
  std::ifstream in(path, std::ios::binary | std::ios::ate);
  if (!in) return false;
  const std::streamoff size = in.tellg();
  if (size < 0) return false;
  in.seekg(0, std::ios::beg);
  std::vector<uint8_t> data(static_cast<size_t>(size));
  if (!data.empty()) {
    in.read(reinterpret_cast<char*>(data.data()),
            static_cast<std::streamsize>(data.size()));
    if (in.gcount() != static_cast<std::streamsize>(data.size())) return false;
  }
  out = std::move(data);
  return true;
}

bool WriteBytesFile(const fs::path& path, const std::vector<uint8_t>& bytes) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  if (!out) return false;
  if (!bytes.empty()) {
    out.write(reinterpret_cast<const char*>(bytes.data()),
              static_cast<std::streamsize>(bytes.size()));
  }
  return static_cast<bool>(out);
}

bool CopyFixtureTo(const fs::path& fixture_dir, const fs::path& dest,
                   std::string& error) {
  std::error_code ec;
  fs::remove_all(dest, ec);
  if (ec) {
    error = "remove_all failed: " + ec.message();
    return false;
  }
  fs::copy(fixture_dir, dest,
           fs::copy_options::recursive | fs::copy_options::overwrite_existing,
           ec);
  if (ec) {
    error = "copy failed: " + ec.message();
    return false;
  }
  return true;
}

bool FlipFileByte(const fs::path& path, size_t offset) {
  std::vector<uint8_t> bytes;
  if (!ReadBytesFile(path, bytes) || offset >= bytes.size()) return false;
  bytes[offset] ^= 0xFFu;
  return WriteBytesFile(path, bytes);
}

bool ReplaceOnce(std::string& text, const std::string& from,
                 const std::string& to) {
  const size_t pos = text.find(from);
  if (pos == std::string::npos) return false;
  text.replace(pos, from.size(), to);
  return true;
}

// Replaces `"field":old_token` inside the manifest entry whose `"path"` is
// `entry_path`. Fails when the path or the field token is not found within the
// entry's JSON object window.
bool ReplaceEntryField(std::string& manifest_text, const std::string& entry_path,
                       const std::string& field, const std::string& old_token,
                       const std::string& new_token) {
  const std::string path_needle = "\"path\":\"" + entry_path + "\"";
  const size_t path_pos = manifest_text.find(path_needle);
  if (path_pos == std::string::npos) return false;
  const std::string from = "\"" + field + "\":" + old_token;
  const size_t field_pos = manifest_text.find(from, path_pos);
  if (field_pos == std::string::npos || field_pos > path_pos + 1600) {
    return false;
  }
  manifest_text.replace(field_pos, from.size(),
                        "\"" + field + "\":" + new_token);
  return true;
}

const AssetEntry* FindEntry(const std::vector<AssetEntry>& entries,
                            const std::string& path) {
  for (const AssetEntry& e : entries) {
    if (e.path == path) return &e;
  }
  return nullptr;
}

size_t PackIndex(const std::vector<PackEntry>& packs, const std::string& id) {
  for (size_t i = 0; i < packs.size(); ++i) {
    if (packs[i].id == id) return i;
  }
  return packs.size();
}

// ---------------------------------------------------------------------------
// Manifest validation tests
// ---------------------------------------------------------------------------

void CheckManifestError(const std::string& text, ErrorCode expected,
                        const char* label, int line) {
  ++g_checks;
  ManifestInfo info;
  info.build_id = "sentinel";
  const Status st =
      AssetRegistry::validate_manifest_json(text, &info, nullptr, nullptr);
  if (st.code != expected) {
    std::ostringstream os;
    os << label << ": expected " << error_code_name(expected) << ", got "
       << error_code_name(st.code) << " (" << st.message << ")";
    FailMsg("test_asset_registry.cpp", line, os.str());
  }
  if (st.code != ErrorCode::Ok && st.message.empty()) {
    FailMsg("test_asset_registry.cpp", line,
            std::string(label) + ": empty error message");
  }
  if (st.code != ErrorCode::Ok && info.build_id != "sentinel") {
    FailMsg("test_asset_registry.cpp", line,
            std::string(label) + ": output params modified on failure");
  }
}

#define EXPECT_MANIFEST_ERROR(label, text, code) \
  CheckManifestError((text), (code), (label), __LINE__)

void TestManifestValidation(const fs::path& fixture_dir) {
  BeginTest("manifest_validation");
  std::string manifest_text;
  CHECK_MSG(ReadTextFile(fixture_dir / "manifest.json", manifest_text),
            "read manifest.json");

  ManifestInfo info;
  std::vector<PackEntry> packs;
  std::vector<AssetEntry> entries;
  CHECK_OK(AssetRegistry::validate_manifest_json(manifest_text, &info, &packs,
                                                 &entries));
  CHECK_EQ(info.schema, std::string("dg.asset-manifest/1"));
  CHECK_EQ(info.manifest_version, 1u);
  CHECK_EQ(info.game_id, std::string("drunken-goddess-reflux"));
  CHECK_EQ(info.build_id, std::string("r10-synthetic-fixture"));
  CHECK_EQ(info.generated_utc, std::string("2026-12-29T00:00:00Z"));
  CHECK_EQ(info.asset_root, std::string("/app0/assets"));
  CHECK_EQ(info.byte_order, std::string("little"));
  CHECK_EQ(info.min_entry_alignment, 16u);
  CHECK_EQ(info.page_alignment, 4096u);
  CHECK_EQ(info.direct_memory_alignment, 2097152u);
  CHECK_EQ(packs.size(), static_cast<size_t>(9));
  CHECK_EQ(entries.size(), static_cast<size_t>(22));

  const AssetEntry* boot = FindEntry(entries, "data/boot_config");
  CHECK(boot != nullptr);
  if (boot != nullptr) {
    CHECK(boot->type == AssetCategory::Data);
    CHECK(boot->residency == AssetResidency::Resident);
    CHECK(boot->storage == AssetStorage::Pack);
    CHECK_EQ(boot->pack_id, std::string("core"));
    CHECK_EQ(boot->pack_index, 0);
    CHECK_EQ(boot->size, 109ull);
    CHECK_EQ(boot->raw_size, 109ull);
    CHECK(boot->has_sha256);
    CHECK_EQ(boot->meta.data.dataset, std::string("boot_config"));
    CHECK_EQ(boot->meta.data.encoding, std::string("utf-8"));
    CHECK_EQ(boot->meta.data.schema, std::string("config.v1"));
  }
  const AssetEntry* fam = FindEntry(entries, "textures/chara/fam_albedo");
  CHECK(fam != nullptr);
  if (fam != nullptr) {
    CHECK(fam->type == AssetCategory::Texture);
    CHECK(fam->gpu_direct);
    CHECK_EQ(fam->align, 256u);
    CHECK_EQ(fam->deps.size(), static_cast<size_t>(1));
    if (!fam->deps.empty()) {
      CHECK_EQ(fam->deps[0], std::string("shaders/gnm_fullscreen"));
    }
    CHECK_EQ(fam->meta.texture.width, 16u);
    CHECK_EQ(fam->meta.texture.height, 16u);
    CHECK_EQ(fam->meta.texture.pixel_format, std::string("bc7"));
  }
  const AssetEntry* stream = FindEntry(entries, "testdata/stream/probe");
  CHECK(stream != nullptr);
  if (stream != nullptr) {
    CHECK(stream->residency == AssetResidency::Stream);
    CHECK(stream->storage == AssetStorage::Pack);
    CHECK_EQ(stream->chunk_size, 4096u);
    CHECK(stream->has_chunk_size);
    CHECK_EQ(stream->offset % 4096ull, 0ull);
  }
  const AssetEntry* video = FindEntry(entries, "video/intro.mp4");
  CHECK(video != nullptr);
  if (video != nullptr) {
    CHECK(video->storage == AssetStorage::Loose);
    CHECK_EQ(video->pack_index, -1);
    CHECK_EQ(video->meta.video.width, 320u);
    CHECK(video->meta.video.has_fps);
  }

  // JSON syntax errors -> ManifestParseFailed.
  EXPECT_MANIFEST_ERROR("truncated json", "{\"schema\":", 
                        ErrorCode::ManifestParseFailed);
  EXPECT_MANIFEST_ERROR("trailing data", manifest_text + " trailing",
                        ErrorCode::ManifestParseFailed);
  EXPECT_MANIFEST_ERROR("duplicate object key",
                        "{\"schema\":\"dg.asset-manifest/1\",\"schema\":\"x\"}",
                        ErrorCode::ManifestParseFailed);

  // Schema / semantic errors -> ManifestInvalid.
  EXPECT_MANIFEST_ERROR("root array", "[]", ErrorCode::ManifestInvalid);
  EXPECT_MANIFEST_ERROR("minimal missing fields",
                        "{\"schema\":\"dg.asset-manifest/1\"}",
                        ErrorCode::ManifestInvalid);

  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "\"schema\":\"dg.asset-manifest/1\"",
                      "\"schema\":\"dg.asset-manifest/2\""));
    EXPECT_MANIFEST_ERROR("wrong schema", t, ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "\"game_id\":\"drunken-goddess-reflux\"",
                      "\"game_id\":\"other-game\""));
    EXPECT_MANIFEST_ERROR("wrong game_id", t, ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "\"asset_root\":\"/app0/assets\"",
                      "\"asset_root\":\"/data/assets\""));
    EXPECT_MANIFEST_ERROR("wrong asset_root", t, ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "\"byte_order\":\"little\"",
                      "\"byte_order\":\"big\""));
    EXPECT_MANIFEST_ERROR("wrong byte_order", t, ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "{\"schema\":", "{\"unexpected\":true,\"schema\":"));
    EXPECT_MANIFEST_ERROR("unexpected root key", t,
                          ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "\"align\":16", "\"align\":24"));
    EXPECT_MANIFEST_ERROR("invalid align", t, ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "\"page_alignment\":4096",
                      "\"page_alignment\":8192"));
    EXPECT_MANIFEST_ERROR("invalid page_alignment", t,
                          ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "\"path\":\"testdata/lru/b\"",
                      "\"path\":\"testdata/lru/a\""));
    EXPECT_MANIFEST_ERROR("duplicate entry path", t,
                          ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "\"pack\":\"audio_se\"", "\"pack\":\"nosuch\""));
    EXPECT_MANIFEST_ERROR("unknown pack reference", t,
                          ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "\"deps\":[\"shaders/gnm_fullscreen\"]",
                      "\"deps\":[\"no/such/asset\"]"));
    EXPECT_MANIFEST_ERROR("missing dependency", t, ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "\"deps\":[\"shaders/gnm_fullscreen\"]",
                      "\"deps\":[\"textures/chara/fam_albedo\"]"));
    EXPECT_MANIFEST_ERROR("self dependency", t, ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "\"deps\":[\"testdata/chain/leaf\"]",
                      "\"deps\":[\"testdata/chain/root\"]"));
    EXPECT_MANIFEST_ERROR("dependency cycle", t, ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceEntryField(t, "data/loc/ui_strings", "encoding",
                            "\"utf-8\"", "\"latin1\""));
    EXPECT_MANIFEST_ERROR("unsupported data encoding", t,
                          ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceEntryField(t, "textures/chara/fam_albedo", "gpu_direct",
                            "true", "false"));
    CHECK(ReplaceEntryField(t, "textures/chara/fam_albedo", "align", "256",
                            "16"));
    CHECK(ReplaceEntryField(t, "textures/chara/fam_albedo", "gpu_direct",
                            "false", "true"));
    EXPECT_MANIFEST_ERROR("gpu_direct align < 256", t,
                          ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "\"residency\":\"stream\",\"priority\":190,"
                         "\"chunk_size\":4096",
                      "\"residency\":\"stream\",\"priority\":190,"
                      "\"chunk_size\":2048"));
    EXPECT_MANIFEST_ERROR("stream chunk_size below 4096", t,
                          ErrorCode::ManifestInvalid);
  }
  {
    std::string t = manifest_text;
    CHECK(ReplaceOnce(t, "\"encoding\":\"utf-8\"",
                      "\"encoding\":\"utf-8\",\"bogus\":1"));
    EXPECT_MANIFEST_ERROR("unexpected meta property", t,
                          ErrorCode::ManifestInvalid);
  }
}

// ---------------------------------------------------------------------------
// Mount, lookup, resource paths
// ---------------------------------------------------------------------------

void TestMountAndLookup(const fs::path& fixture_dir) {
  BeginTest("mount_and_lookup");
  MountOptions options;
  options.asset_root = fixture_dir.string();
  AssetRegistry reg;
  CHECK_OK(AssetRegistry::mount(options, reg));
  CHECK(reg.mounted());
  CHECK_EQ(reg.root(), AssetRegistry::resolve_asset_root(fixture_dir.string()));
  CHECK_EQ(reg.manifest_info().build_id,
           std::string("r10-synthetic-fixture"));
  CHECK_EQ(reg.packs().size(), static_cast<size_t>(9));
  CHECK_EQ(reg.entries().size(), static_cast<size_t>(22));

  // Canonical ID lookup normalizes query paths.
  CHECK(reg.find("data/boot_config") != nullptr);
  CHECK(reg.find("DATA\\Boot_Config") != nullptr);
  CHECK(reg.find("data//boot_config") != nullptr);
  CHECK(reg.find("data/boot_config/") != nullptr);
  CHECK(reg.find("data/missing") == nullptr);
  CHECK(reg.find("") == nullptr);
  CHECK(reg.find("../escape") == nullptr);
  CHECK(reg.contains("testdata/chain/root"));
  CHECK(!reg.contains("testdata/chain/nope"));

  // All packs available, resource paths point below the resolved root.
  for (const PackEntry& pe : reg.packs()) {
    CHECK(pe.available);
    CHECK(pe.error.empty());
    CHECK_EQ(pe.resource_path, reg.root() + "/" + pe.path);
  }
  CHECK_EQ(reg.pack_resource_path("core"),
           reg.root() + "/packs/core.dgpack");
  CHECK_EQ(reg.pack_resource_path("misc"),
           reg.root() + "/packs/misc.dgpack");
  CHECK_EQ(reg.pack_resource_path("missing"), std::string(""));
  CHECK_EQ(reg.resource_path("data/boot_config"),
           reg.root() + "/packs/core.dgpack");
  CHECK_EQ(reg.resource_path("audio/bgm/title_theme"),
           reg.root() + "/packs/audio_bgm.dgpack");
  CHECK_EQ(reg.resource_path("video/intro.mp4"),
           reg.root() + "/video/intro.mp4");
  CHECK_EQ(reg.resource_path("missing"), std::string(""));
  CHECK_EQ(reg.loose_path("video/intro.mp4"),
           reg.root() + "/video/intro.mp4");
  CHECK_EQ(reg.loose_path("data/boot_config"), std::string(""));
  CHECK_EQ(reg.loose_path("missing"), std::string(""));

  // Resident entries loaded eagerly and pinned.
  CHECK(reg.is_cached("data/boot_config"));
  CHECK(reg.is_cached("shaders/gnm_fullscreen"));
  CHECK(reg.is_cached("fonts/ui_regular"));
  CHECK(!reg.is_cached("data/loc/ui_strings"));
  const CacheStats st = reg.stats();
  CHECK_EQ(st.cache_entries, 3ull);
  CHECK_EQ(st.cache_bytes, 429ull);
  CHECK_EQ(st.pinned_bytes, 429ull);
  CHECK_EQ(st.loads, 3ull);
  CHECK_EQ(st.bytes_read, 429ull);
  CHECK_EQ(st.cache_misses, 3ull);
  CHECK_EQ(st.cache_hits, 0ull);
  CHECK_EQ(st.evictions, 0ull);

  AssetBytes boot_bytes;
  CHECK_OK(reg.load("data/boot_config", boot_bytes));
  CHECK(boot_bytes != nullptr);
  if (boot_bytes != nullptr) CHECK_EQ(boot_bytes->size(), static_cast<size_t>(109));
  CHECK_EQ(reg.stats().cache_hits, 1ull);
  CHECK_EQ(reg.stats().loads, 3ull);

  // Resident entries are pinned; uncached/missing evictions report errors.
  CHECK_STATUS(reg.evict("data/boot_config"), ErrorCode::InvalidArgument);
  CHECK_STATUS(reg.evict("data/loc/ui_strings"), ErrorCode::NotFound);
  CHECK_STATUS(reg.evict("does/not/exist"), ErrorCode::NotFound);

  AssetBytes ignored;
  CHECK_STATUS(reg.load("does/not/exist", ignored), ErrorCode::NotFound);
  CHECK_STATUS(reg.load("video/intro.mp4", ignored), ErrorCode::Ok);

  // Cache controls: clear_cache drops only non-resident entries.
  CHECK(reg.is_cached("video/intro.mp4"));
  reg.clear_cache();
  CHECK(!reg.is_cached("video/intro.mp4"));
  CHECK(reg.is_cached("data/boot_config"));
  CHECK_EQ(reg.stats().evictions, 1ull);
  CHECK_EQ(reg.stats().bytes_evicted, 1500ull);
  CHECK_EQ(reg.stats().cache_bytes, 429ull);
  CHECK_EQ(reg.stats().cache_entries, 3ull);

  // Host/PS4 root helpers.
  CHECK_EQ(AssetRegistry::default_asset_root(true),
           std::string("/app0/assets"));
  CHECK_EQ(AssetRegistry::default_asset_root(false),
           std::string("./assets"));
  CHECK_EQ(AssetRegistry::resolve_asset_root("/app0/assets/"),
           std::string("/app0/assets"));
  CHECK_EQ(AssetRegistry::resolve_asset_root("C:\\tmp\\dg-assets\\"),
           std::string("C:\\tmp\\dg-assets"));

  const std::optional<std::string> old_env = GetEnvValue("DG_ASSET_ROOT");
  const bool had_env = old_env.has_value();
  const std::string saved_env = had_env ? *old_env : "";
#if defined(_WIN32)
  _putenv_s("DG_ASSET_ROOT", "");
#else
  unsetenv("DG_ASSET_ROOT");
#endif
  const std::string expected_default =
      AssetRegistry::compiled_for_ps4() ? std::string("/app0/assets")
                                        : std::string("./assets");
  CHECK_EQ(AssetRegistry::resolve_asset_root(""), expected_default);
#if defined(_WIN32)
  _putenv_s("DG_ASSET_ROOT", "C:\\tmp\\dg-env-assets\\");
#else
  setenv("DG_ASSET_ROOT", "C:\\tmp\\dg-env-assets\\", 1);
#endif
  CHECK_EQ(AssetRegistry::resolve_asset_root(""),
           std::string("C:\\tmp\\dg-env-assets"));
  // Explicit root wins over environment.
  CHECK_EQ(AssetRegistry::resolve_asset_root("/explicit/root/"),
           std::string("/explicit/root"));
#if defined(_WIN32)
  if (had_env) {
    _putenv_s("DG_ASSET_ROOT", saved_env.c_str());
  } else {
    _putenv_s("DG_ASSET_ROOT", "");
  }
#else
  if (had_env) {
    setenv("DG_ASSET_ROOT", saved_env.c_str(), 1);
  } else {
    unsetenv("DG_ASSET_ROOT");
  }
#endif

  // Mount from in-memory manifest text matches file mount.
  std::string manifest_text;
  CHECK_MSG(ReadTextFile(fixture_dir / "manifest.json", manifest_text),
            "read manifest.json");
  AssetRegistry from_text;
  CHECK_OK(AssetRegistry::mount_from_manifest_text(manifest_text, options,
                                                   from_text));
  CHECK(from_text.mounted());
  CHECK(from_text.find("data/boot_config") != nullptr);
  CHECK_EQ(from_text.packs().size(), reg.packs().size());
  CHECK_EQ(from_text.stats().pinned_bytes, 429ull);

  // Unmounted registry behavior.
  AssetRegistry unmounted;
  CHECK(!unmounted.mounted());
  CHECK(unmounted.root().empty());
  CHECK(unmounted.packs().empty());
  CHECK(unmounted.entries().empty());
  CHECK(unmounted.find("data/boot_config") == nullptr);
  CHECK(!unmounted.contains("data/boot_config"));
  CHECK(unmounted.resource_path("x").empty());
  CHECK(unmounted.pack_resource_path("x").empty());
  CHECK(unmounted.loose_path("x").empty());
  std::vector<std::string> order;
  CHECK(!unmounted.dependency_order("x", order));
  AssetBytes bytes;
  CHECK_STATUS(unmounted.load("x", bytes), ErrorCode::InvalidArgument);
  CHECK_STATUS(unmounted.preload("x"), ErrorCode::InvalidArgument);
  CHECK_STATUS(unmounted.preload_all(), ErrorCode::InvalidArgument);
  CHECK_STATUS(unmounted.evict("x"), ErrorCode::InvalidArgument);
  std::vector<uint8_t> stream_bytes;
  CHECK_STATUS(unmounted.stream_chunk("x", 0, stream_bytes),
               ErrorCode::InvalidArgument);
  CHECK_EQ(unmounted.stream_chunk_count("x"), 0u);
  CHECK_EQ(unmounted.cache_budget_bytes(), static_cast<size_t>(0));
  CHECK_EQ(unmounted.stats().loads, 0ull);
  unmounted.clear_cache();
  unmounted.set_cache_budget_bytes(1024);
  CHECK(!unmounted.is_cached("x"));
}

// ---------------------------------------------------------------------------
// Typed accessors
// ---------------------------------------------------------------------------

void TestTypedAccessors(const fs::path& fixture_dir) {
  BeginTest("typed_accessors");
  MountOptions options;
  options.asset_root = fixture_dir.string();
  AssetRegistry reg;
  CHECK_OK(AssetRegistry::mount(options, reg));

  // Text (data + meta.encoding=utf-8), resident and zlib preload.
  TextAsset text;
  CHECK_OK(reg.load_text("data/boot_config", text));
  CHECK(text.entry != nullptr);
  if (text.entry != nullptr) {
    CHECK_EQ(text.entry->path, std::string("data/boot_config"));
    CHECK(text.meta.has_schema);
    CHECK_EQ(text.meta.schema, std::string("config.v1"));
  }
  CHECK_EQ(text.meta.dataset, std::string("boot_config"));
  CHECK_EQ(text.meta.encoding, std::string("utf-8"));
  CHECK(text.text.find("\"boot\": true") != std::string::npos);
  CHECK(text.text.find("\"schema\": \"config.v1\"") != std::string::npos);

  TextAsset tables;
  CHECK_OK(reg.load_text("data/gameplay_tables", tables));
  CHECK_EQ(tables.text.size(), static_cast<size_t>(1770));
  CHECK(tables.text.find("Synthetic Drink 0") != std::string::npos);
  CHECK(reg.is_cached("data/gameplay_tables"));

  TextAsset loc_text;
  CHECK_OK(reg.load_text("data/loc/ui_strings", loc_text));
  CHECK_EQ(loc_text.text.size(), static_cast<size_t>(1295));
  CHECK(loc_text.meta.has_schema);

  // Data accessor.
  DataAsset data;
  CHECK_OK(reg.load_data("data/loc/ui_strings", data));
  CHECK(data.bytes != nullptr);
  if (data.bytes != nullptr) {
    CHECK_EQ(data.bytes->size(), static_cast<size_t>(1295));
    std::string as_string(data.bytes->begin(), data.bytes->end());
    CHECK(as_string == loc_text.text);
  }
  CHECK_EQ(data.meta.dataset, std::string("loc_ui_strings"));
  CHECK_EQ(data.format, std::string("json"));
  CHECK_EQ(data.raw_size, 1295ull);

  // Textures (including gpu_direct metadata + zlib/raw paths).
  TextureAsset fam;
  CHECK_OK(reg.load_texture("textures/chara/fam_albedo", fam));
  CHECK(fam.entry != nullptr);
  CHECK_EQ(fam.meta.width, 16u);
  CHECK_EQ(fam.meta.height, 16u);
  CHECK_EQ(fam.meta.pixel_format, std::string("bc7"));
  CHECK(fam.meta.srgb);
  CHECK_EQ(fam.meta.mip_count, 1u);
  CHECK(fam.gpu_direct);
  CHECK_EQ(fam.align, 256u);
  CHECK_EQ(fam.raw_size, 256ull);
  CHECK(fam.bytes != nullptr);
  if (fam.bytes != nullptr) CHECK_EQ(fam.bytes->size(), static_cast<size_t>(256));
  CHECK(reg.is_cached("shaders/gnm_fullscreen"));
  CHECK(reg.is_cached("textures/chara/fam_albedo"));

  TextureAsset title_bg;
  CHECK_OK(reg.load_texture("textures/ui/title_bg", title_bg));
  CHECK_EQ(title_bg.meta.width, 8u);
  CHECK_EQ(title_bg.meta.height, 8u);
  CHECK_EQ(title_bg.meta.pixel_format, std::string("rgba8"));
  CHECK(title_bg.gpu_direct);
  CHECK_EQ(title_bg.align, 256u);
  CHECK(title_bg.bytes != nullptr);
  if (title_bg.bytes != nullptr) {
    CHECK_EQ(title_bg.bytes->size(), static_cast<size_t>(256));
  }

  // Audio metadata + PCM payload.
  AudioAsset click;
  CHECK_OK(reg.load_audio("audio/se/click", click));
  CHECK(click.entry != nullptr);
  CHECK_EQ(click.meta.sample_rate, 8000u);
  CHECK_EQ(click.meta.channels, 1u);
  CHECK_EQ(click.meta.sample_format, std::string("s16le"));
  CHECK_EQ(click.meta.duration_ms, 32ull);
  CHECK(!click.meta.loop);
  CHECK(!click.meta.has_bitrate_kbps);
  CHECK_EQ(click.format, std::string("pcm_s16le"));
  CHECK_EQ(click.raw_size, 512ull);
  CHECK(click.bytes != nullptr);
  if (click.bytes != nullptr) CHECK_EQ(click.bytes->size(), static_cast<size_t>(512));

  // Fonts (resident TTF bytes + zlib atlas).
  FontAsset ui_font;
  CHECK_OK(reg.load_font("fonts/ui_regular", ui_font));
  CHECK_EQ(ui_font.meta.family, std::string("DG UI Sans"));
  CHECK_EQ(ui_font.meta.style, std::string("Regular"));
  CHECK_EQ(ui_font.meta.glyph_count, 256u);
  CHECK_EQ(ui_font.meta.kind, std::string("truetype"));
  CHECK_EQ(ui_font.format, std::string("ttf"));
  CHECK_EQ(ui_font.raw_size, 256ull);
  CHECK(ui_font.bytes != nullptr);
  if (ui_font.bytes != nullptr) {
    CHECK_EQ(ui_font.bytes->size(), static_cast<size_t>(256));
  }

  FontAsset atlas;
  CHECK_OK(reg.load_font("fonts/glyph_atlas", atlas));
  CHECK_EQ(atlas.meta.kind, std::string("atlas"));
  CHECK_EQ(atlas.raw_size, 627ull);
  CHECK(atlas.bytes != nullptr);
  if (atlas.bytes != nullptr) {
    CHECK_EQ(atlas.bytes->size(), static_cast<size_t>(627));
  }

  // Loose video metadata + platform resource path (no payload read into RAM).
  VideoAsset intro;
  CHECK_OK(reg.load_video("video/intro.mp4", intro));
  CHECK(intro.entry != nullptr);
  CHECK(intro.loose);
  CHECK_EQ(intro.meta.container, std::string("mp4"));
  CHECK_EQ(intro.meta.video_codec, std::string("h264"));
  CHECK_EQ(intro.meta.width, 320u);
  CHECK_EQ(intro.meta.height, 240u);
  CHECK_EQ(intro.meta.duration_ms, 1000ull);
  CHECK(intro.meta.has_fps);
  CHECK(intro.meta.fps > 29.9 && intro.meta.fps < 30.1);
  CHECK(intro.meta.has_has_audio);
  CHECK(!intro.meta.has_audio);
  CHECK(!intro.meta.has_audio_codec);
  CHECK_EQ(intro.size, 1500ull);
  CHECK_EQ(intro.resource_path, reg.root() + "/video/intro.mp4");
  CHECK(intro.bytes == nullptr);
  CHECK(!reg.is_cached("video/intro.mp4"));

  // Type mismatches and missing IDs.
  TextureAsset tex_bad;
  CHECK_STATUS(reg.load_texture("data/boot_config", tex_bad),
               ErrorCode::TypeMismatch);
  CHECK_STATUS(reg.load_texture("missing/asset", tex_bad),
               ErrorCode::NotFound);
  AudioAsset audio_bad;
  CHECK_STATUS(reg.load_audio("textures/ui/title_bg", audio_bad),
               ErrorCode::TypeMismatch);
  FontAsset font_bad;
  CHECK_STATUS(reg.load_font("data/boot_config", font_bad),
               ErrorCode::TypeMismatch);
  DataAsset data_bad;
  CHECK_STATUS(reg.load_data("audio/se/click", data_bad),
               ErrorCode::TypeMismatch);
  CHECK_STATUS(reg.load_data("data/raw_probe", data_bad),
               ErrorCode::TypeMismatch);
  TextAsset text_bad;
  CHECK_STATUS(reg.load_text("data/raw_probe", text_bad),
               ErrorCode::TypeMismatch);
  VideoAsset video_bad;
  CHECK_STATUS(reg.load_video("data/boot_config", video_bad),
               ErrorCode::TypeMismatch);

  // A data entry with encoding=binary is not loadable via load_text even
  // though load_data works.
  std::string manifest_text;
  CHECK_MSG(ReadTextFile(fixture_dir / "manifest.json", manifest_text),
            "read manifest.json");
  CHECK(ReplaceEntryField(manifest_text, "data/loc/ui_strings", "encoding",
                          "\"utf-8\"", "\"binary\""));
  AssetRegistry binary_reg;
  CHECK_OK(AssetRegistry::mount_from_manifest_text(manifest_text, options,
                                                   binary_reg));
  TextAsset binary_text;
  CHECK_STATUS(binary_reg.load_text("data/loc/ui_strings", binary_text),
               ErrorCode::TypeMismatch);
  DataAsset binary_data;
  CHECK_OK(binary_reg.load_data("data/loc/ui_strings", binary_data));
  CHECK_EQ(binary_data.meta.encoding, std::string("binary"));
}

// ---------------------------------------------------------------------------
// Residency, dependency ordering, preload and streaming
// ---------------------------------------------------------------------------

uint8_t StreamProbeByte(size_t index) {
  return static_cast<uint8_t>((index * 31u + 7u) & 0xFFu);
}

void TestResidencyAndDependencies(const fs::path& fixture_dir) {
  BeginTest("residency_dependencies_streaming");
  MountOptions options;
  options.asset_root = fixture_dir.string();
  AssetRegistry reg;
  CHECK_OK(AssetRegistry::mount(options, reg));

  // Resident cached, preload/ondemand/stream not yet loaded.
  CHECK(reg.is_cached("data/boot_config"));
  CHECK(reg.is_cached("shaders/gnm_fullscreen"));
  CHECK(reg.is_cached("fonts/ui_regular"));
  CHECK(!reg.is_cached("fonts/glyph_atlas"));
  CHECK(!reg.is_cached("textures/ui/title_bg"));
  CHECK(!reg.is_cached("data/gameplay_tables"));
  CHECK(!reg.is_cached("testdata/rank/preload"));
  CHECK(!reg.is_cached("testdata/chain/root"));
  CHECK(!reg.is_cached("testdata/stream/probe"));

  // Dependency order helper (deps first, entry last).
  std::vector<std::string> order;
  CHECK(reg.dependency_order("data/boot_config", order));
  CHECK_EQ(order.size(), static_cast<size_t>(1));
  if (order.size() == 1) CHECK_EQ(order[0], std::string("data/boot_config"));

  CHECK(reg.dependency_order("textures/chara/fam_albedo", order));
  CHECK_EQ(order.size(), static_cast<size_t>(2));
  if (order.size() == 2) {
    CHECK_EQ(order[0], std::string("shaders/gnm_fullscreen"));
    CHECK_EQ(order[1], std::string("textures/chara/fam_albedo"));
  }

  CHECK(reg.dependency_order("testdata/chain/root", order));
  CHECK_EQ(order.size(), static_cast<size_t>(3));
  if (order.size() == 3) {
    CHECK_EQ(order[0], std::string("testdata/chain/leaf"));
    CHECK_EQ(order[1], std::string("testdata/chain/mid"));
    CHECK_EQ(order[2], std::string("testdata/chain/root"));
  }
  std::vector<std::string> untouched = {"keep"};
  CHECK(!reg.dependency_order("missing/asset", untouched));
  CHECK_EQ(untouched.size(), static_cast<size_t>(1));

  // Loading root loads leaf and mid first, then self.
  const CacheStats before_chain = reg.stats();
  AssetBytes root_bytes;
  CHECK_OK(reg.load("testdata/chain/root", root_bytes));
  CHECK(root_bytes != nullptr);
  if (root_bytes != nullptr) {
    CHECK_EQ(root_bytes->size(), static_cast<size_t>(1295));
  }
  CHECK(reg.is_cached("testdata/chain/leaf"));
  CHECK(reg.is_cached("testdata/chain/mid"));
  CHECK(reg.is_cached("testdata/chain/root"));
  const CacheStats after_chain = reg.stats();
  CHECK_EQ(after_chain.dependency_loads - before_chain.dependency_loads, 2ull);
  CHECK_EQ(after_chain.loads - before_chain.loads, 3ull);
  CHECK_EQ(after_chain.cache_misses - before_chain.cache_misses, 3ull);
  CHECK_EQ(after_chain.bytes_read - before_chain.bytes_read, 1704ull);
  CHECK_EQ(after_chain.cache_hits - before_chain.cache_hits, 0ull);

  // Second load is a pure cache hit returning the shared buffer.
  AssetBytes root_again;
  CHECK_OK(reg.load("testdata/chain/root", root_again));
  CHECK(root_again == root_bytes);
  // Every resolved lookup is a cache hit: leaf, mid and root are all cached.
  CHECK_EQ(reg.stats().cache_hits - after_chain.cache_hits, 3ull);
  CHECK_EQ(reg.stats().loads - after_chain.loads, 0ull);

  // Stream entries reject whole-entry loads, including through typed APIs.
  AssetBytes stream_bytes;
  CHECK_STATUS(reg.load("audio/bgm/title_theme", stream_bytes),
               ErrorCode::StreamEntry);
  CHECK_STATUS(reg.load("testdata/stream/probe", stream_bytes),
               ErrorCode::StreamEntry);
  AudioAsset stream_audio;
  CHECK_STATUS(reg.load_audio("audio/bgm/title_theme", stream_audio),
               ErrorCode::StreamEntry);
  CHECK(!reg.is_cached("audio/bgm/title_theme"));

  // preload() and preload_all() in priority order.
  CHECK_OK(reg.preload("fonts/glyph_atlas"));
  CHECK(reg.is_cached("fonts/glyph_atlas"));
  AssetBytes atlas_bytes;
  CHECK_OK(reg.load("fonts/glyph_atlas", atlas_bytes));
  CHECK(atlas_bytes != nullptr);
  if (atlas_bytes != nullptr) {
    CHECK_EQ(atlas_bytes->size(), static_cast<size_t>(627));
  }
  CHECK_STATUS(reg.preload("testdata/stream/probe"), ErrorCode::StreamEntry);
  CHECK_STATUS(reg.preload("missing/asset"), ErrorCode::NotFound);

  reg.reset_stats();
  CHECK_OK(reg.preload_all());
  CHECK(reg.is_cached("fonts/glyph_atlas"));
  CHECK(reg.is_cached("textures/ui/title_bg"));
  CHECK(reg.is_cached("data/gameplay_tables"));
  CHECK(reg.is_cached("testdata/rank/preload"));
  const CacheStats pre = reg.stats();
  CHECK_EQ(pre.cache_hits, 1ull);   // glyph_atlas already cached
  CHECK_EQ(pre.cache_misses, 3ull); // title_bg, gameplay_tables, rank/preload
  CHECK_EQ(pre.loads, 3ull);
  CHECK_EQ(pre.bytes_read, 2326ull);
  CHECK_EQ(pre.dependency_loads, 0ull);

  // Stream chunks: 10,000 bytes in 4096-byte chunks -> 3 chunks.
  const std::string stream_id = "testdata/stream/probe";
  CHECK_EQ(reg.stream_chunk_count(stream_id), 3u);
  CHECK_EQ(reg.stream_chunk_count("data/boot_config"), 0u);
  CHECK_EQ(reg.stream_chunk_count("audio/bgm/title_theme"), 1u);
  CHECK_EQ(reg.stream_chunk_count("audio/voice/tutorial_01"), 1u);
  CHECK_EQ(reg.stream_chunk_count("missing/asset"), 0u);

  std::vector<uint8_t> assembled;
  std::vector<uint8_t> chunk;
  for (uint32_t i = 0; i < 3; ++i) {
    CHECK_OK(reg.stream_chunk(stream_id, i, chunk));
    const size_t expected_size =
        (i < 2) ? static_cast<size_t>(4096) : static_cast<size_t>(1808);
    CHECK_EQ(chunk.size(), expected_size);
    for (size_t j = 0; j < chunk.size(); ++j) {
      const size_t absolute = static_cast<size_t>(i) * 4096u + j;
      if (chunk[j] != StreamProbeByte(absolute)) {
        FailMsg(__FILE__, __LINE__, "stream chunk byte mismatch");
        break;
      }
    }
    assembled.insert(assembled.end(), chunk.begin(), chunk.end());
  }
  CHECK_EQ(assembled.size(), static_cast<size_t>(10000));
  CHECK(!reg.is_cached(stream_id));
  CHECK_EQ(reg.stats().stream_reads, 3ull);
  CHECK_EQ(reg.stats().stream_bytes, 10000ull);

  std::vector<uint8_t> bad_chunk;
  CHECK_STATUS(reg.stream_chunk(stream_id, 3, bad_chunk),
               ErrorCode::OutOfBounds);
  CHECK_STATUS(reg.stream_chunk(stream_id, 99, bad_chunk),
               ErrorCode::OutOfBounds);
  CHECK_STATUS(reg.stream_chunk("data/boot_config", 0, bad_chunk),
               ErrorCode::InvalidArgument);
  CHECK_STATUS(reg.stream_chunk("missing/asset", 0, bad_chunk),
               ErrorCode::NotFound);

  // Streamed audio chunk equals the first 2048 bytes (one chunk) and matches
  // the known synthetic payload size.
  CHECK_OK(reg.stream_chunk("audio/voice/tutorial_01", 0, chunk));
  CHECK_EQ(chunk.size(), static_cast<size_t>(1024));
  CHECK_STATUS(reg.stream_chunk("audio/voice/tutorial_01", 1, chunk),
               ErrorCode::OutOfBounds);
  // 3 probe chunks + 1 tutorial_01 chunk; failed requests are not counted.
  CHECK_EQ(reg.stats().stream_reads, 4ull);
  CHECK_EQ(reg.stats().stream_bytes, 10000ull + 1024ull);
}

// ---------------------------------------------------------------------------
// Cache budget, priority/LRU eviction and stats
// ---------------------------------------------------------------------------

void TestCachePolicy(const fs::path& fixture_dir) {
  BeginTest("cache_policy");
  MountOptions options;
  options.asset_root = fixture_dir.string();
  options.cache_budget_bytes = 0;  // unlimited at mount
  AssetRegistry reg;
  CHECK_OK(AssetRegistry::mount(options, reg));
  CHECK_EQ(reg.cache_budget_bytes(), static_cast<size_t>(0));

  const uint64_t pinned = reg.stats().pinned_bytes;
  CHECK_EQ(pinned, 429ull);
  const AssetEntry* lru_a = reg.find("testdata/lru/a");
  const AssetEntry* lru_b = reg.find("testdata/lru/b");
  const AssetEntry* lru_c = reg.find("testdata/lru/c");
  CHECK(lru_a != nullptr && lru_b != nullptr && lru_c != nullptr);
  if (lru_a == nullptr || lru_b == nullptr || lru_c == nullptr) return;
  CHECK_EQ(lru_a->raw_size, 300ull);
  CHECK_EQ(lru_b->raw_size, 300ull);
  CHECK_EQ(lru_c->raw_size, 109ull);

  // Budget holds resident pinned + two 300-byte entries.
  const size_t budget_two = static_cast<size_t>(pinned) + 600u;
  reg.set_cache_budget_bytes(budget_two);
  CHECK_EQ(reg.cache_budget_bytes(), budget_two);
  CHECK_EQ(reg.stats().evictions, 0ull);

  AssetBytes a_bytes;
  AssetBytes b_bytes;
  CHECK_OK(reg.load("testdata/lru/a", a_bytes));
  CHECK_OK(reg.load("testdata/lru/b", b_bytes));
  CHECK(reg.is_cached("testdata/lru/a"));
  CHECK(reg.is_cached("testdata/lru/b"));
  CHECK_EQ(reg.stats().cache_bytes, static_cast<uint64_t>(budget_two));
  CHECK_EQ(reg.stats().cache_entries, 5ull);

  // Touch A so B becomes the least-recently-used equal-priority victim.
  AssetBytes a_again;
  CHECK_OK(reg.load("testdata/lru/a", a_again));
  CHECK(a_again == a_bytes);

  AssetBytes c_bytes;
  CHECK_OK(reg.load("testdata/lru/c", c_bytes));
  CHECK(!reg.is_cached("testdata/lru/b"));
  CHECK(reg.is_cached("testdata/lru/a"));
  CHECK(reg.is_cached("testdata/lru/c"));
  CHECK_EQ(reg.stats().evictions, 1ull);
  CHECK_EQ(reg.stats().bytes_evicted, 300ull);
  CHECK_EQ(reg.stats().cache_bytes, pinned + 300ull + 109ull);
  CHECK_EQ(reg.stats().cache_entries, 5ull);

  // clear_cache drops non-resident entries only.
  reg.clear_cache();
  CHECK(!reg.is_cached("testdata/lru/a"));
  CHECK(!reg.is_cached("testdata/lru/c"));
  CHECK(reg.is_cached("data/boot_config"));
  CHECK_EQ(reg.stats().evictions, 3ull);
  CHECK_EQ(reg.stats().bytes_evicted, 300ull + 300ull + 109ull);
  CHECK_EQ(reg.stats().cache_bytes, pinned);
  CHECK_EQ(reg.stats().cache_entries, 3ull);

  // Priority eviction: higher priority number is evicted first.
  const size_t budget_priority = static_cast<size_t>(pinned) + 300u + 512u;
  reg.set_cache_budget_bytes(budget_priority);
  AssetBytes raw_probe;
  AssetBytes click;
  CHECK_OK(reg.load("data/raw_probe", raw_probe));   // priority 210, 300 B
  CHECK_OK(reg.load("audio/se/click", click));       // priority 100, 512 B
  CHECK_EQ(reg.stats().cache_bytes,
           static_cast<uint64_t>(budget_priority));

  AssetBytes too_big;
  CHECK_STATUS(reg.load("data/loc/ui_strings", too_big),
               ErrorCode::CacheLimitExceeded);  // 1295 B > free 812 B
  CHECK_EQ(reg.stats().cache_limit_hits, 1ull);
  CHECK_EQ(reg.stats().evictions, 3ull);  // nothing evicted on failed fit
  CHECK(reg.is_cached("data/raw_probe"));
  CHECK(reg.is_cached("audio/se/click"));

  CHECK_OK(reg.load("testdata/lru/c", c_bytes));  // 109 B -> evicts raw_probe
  CHECK(!reg.is_cached("data/raw_probe"));
  CHECK(reg.is_cached("audio/se/click"));
  CHECK(reg.is_cached("testdata/lru/c"));
  CHECK_EQ(reg.stats().evictions, 4ull);
  CHECK_EQ(reg.stats().bytes_evicted, 1009ull);

  // Residency rank: at equal priority, ondemand is evicted before preload.
  reg.clear_cache();  // evicts click (512) and lru/c (109)
  CHECK_EQ(reg.stats().evictions, 6ull);
  const size_t budget_rank = static_cast<size_t>(pinned) + 600u;
  reg.set_cache_budget_bytes(budget_rank);
  CHECK_OK(reg.preload("testdata/rank/preload"));       // priority 77, preload
  CHECK_OK(reg.load("testdata/rank/ondemand", too_big)); // priority 77, ondemand
  CHECK_EQ(reg.stats().cache_bytes, static_cast<uint64_t>(budget_rank));
  CHECK_OK(reg.load("testdata/lru/c", c_bytes));
  CHECK(!reg.is_cached("testdata/rank/ondemand"));
  CHECK(reg.is_cached("testdata/rank/preload"));
  CHECK(reg.is_cached("testdata/lru/c"));
  CHECK_EQ(reg.stats().evictions, 7ull);
  CHECK_EQ(reg.stats().bytes_evicted, 1630ull + 300ull);

  // Manual eviction.
  CHECK_OK(reg.evict("testdata/lru/c"));
  CHECK(!reg.is_cached("testdata/lru/c"));
  CHECK_EQ(reg.stats().evictions, 8ull);
  CHECK_EQ(reg.stats().bytes_evicted, 1930ull + 109ull);  // 2039
  CHECK_STATUS(reg.evict("testdata/lru/c"), ErrorCode::NotFound);
  CHECK_STATUS(reg.evict("data/boot_config"), ErrorCode::InvalidArgument);

  // Budget smaller than pinned resident bytes: trim evicts all evictables,
  // pinned stays, and new loads report CacheLimitExceeded.
  reg.set_cache_budget_bytes(1);
  CHECK(reg.is_cached("data/boot_config"));
  CHECK(!reg.is_cached("testdata/rank/preload"));
  CHECK_EQ(reg.stats().cache_bytes, pinned);
  CHECK_EQ(reg.stats().pinned_bytes, pinned);
  CHECK_EQ(reg.stats().cache_entries, 3ull);
  CHECK_EQ(reg.stats().evictions, 9ull);
  CHECK_STATUS(reg.load("testdata/lru/c", c_bytes),
               ErrorCode::CacheLimitExceeded);
  CHECK_EQ(reg.stats().cache_limit_hits, 2ull);

  // Unlimited budget accepts everything again.
  reg.set_cache_budget_bytes(0);
  CHECK_OK(reg.load("testdata/lru/c", c_bytes));
  CHECK(reg.is_cached("testdata/lru/c"));

  // reset_stats zeroes counters but preserves cache gauges.
  const CacheStats before_reset = reg.stats();
  reg.reset_stats();
  const CacheStats after_reset = reg.stats();
  CHECK_EQ(after_reset.cache_bytes, before_reset.cache_bytes);
  CHECK_EQ(after_reset.cache_entries, before_reset.cache_entries);
  CHECK_EQ(after_reset.pinned_bytes, before_reset.pinned_bytes);
  CHECK_EQ(after_reset.loads, 0ull);
  CHECK_EQ(after_reset.cache_hits, 0ull);
  CHECK_EQ(after_reset.cache_misses, 0ull);
  CHECK_EQ(after_reset.evictions, 0ull);
  CHECK_EQ(after_reset.bytes_read, 0ull);
  CHECK_EQ(after_reset.dependency_loads, 0ull);
  CHECK_EQ(after_reset.stream_reads, 0ull);
  AssetBytes cached_again;
  CHECK_OK(reg.load("testdata/lru/c", cached_again));
  CHECK_EQ(reg.stats().cache_hits, 1ull);
  CHECK_EQ(reg.stats().loads, 0ull);
  CHECK_EQ(reg.stats().cache_bytes, before_reset.cache_bytes);
}

// ---------------------------------------------------------------------------
// Failure / degraded-mode tests using writable fixture copies
// ---------------------------------------------------------------------------

void TestFailureModes(const fs::path& fixture_dir, const fs::path& temp_root) {
  BeginTest("failure_modes");
  const fs::path work = temp_root / "work";
  std::string copy_error;
  auto reset_work = [&]() -> bool {
    return CopyFixtureTo(fixture_dir, work, copy_error);
  };

  // Missing pack: strict mount fails; degraded mount keeps entries resolvable.
  CHECK_MSG(reset_work(), copy_error);
  {
    std::error_code ec;
    fs::remove(work / "packs" / "core.dgpack", ec);
    CHECK(!ec);

    MountOptions opts;
    opts.asset_root = work.string();
    AssetRegistry strict;
    CHECK_STATUS(AssetRegistry::mount(opts, strict),
                 ErrorCode::PackUnavailable);
    CHECK(!strict.mounted());

    opts.degrade_on_pack_failure = true;
    AssetRegistry degraded;
    CHECK_OK(AssetRegistry::mount(opts, degraded));
    CHECK(degraded.mounted());
    const size_t core_idx = PackIndex(degraded.packs(), "core");
    CHECK(core_idx < degraded.packs().size());
    if (core_idx < degraded.packs().size()) {
      CHECK(!degraded.packs()[core_idx].available);
      CHECK(!degraded.packs()[core_idx].error.empty());
      CHECK_EQ(degraded.packs()[core_idx].resource_path,
               degraded.root() + "/packs/core.dgpack");
    }
    const size_t audio_idx = PackIndex(degraded.packs(), "audio_se");
    CHECK(audio_idx < degraded.packs().size());
    if (audio_idx < degraded.packs().size()) {
      CHECK(degraded.packs()[audio_idx].available);
    }
    CHECK(degraded.find("data/boot_config") != nullptr);
    CHECK(degraded.find("shaders/gnm_fullscreen") != nullptr);
    CHECK_EQ(degraded.resource_path("data/boot_config"),
             degraded.root() + "/packs/core.dgpack");
    CHECK_EQ(degraded.stats().pinned_bytes, 0ull);
    CHECK(!degraded.is_cached("data/boot_config"));

    AssetBytes bytes;
    CHECK_STATUS(degraded.load("data/boot_config", bytes),
                 ErrorCode::PackUnavailable);
    CHECK_EQ(degraded.stats().failed_loads, 1ull);
    CHECK(!degraded.is_cached("data/boot_config"));
    CHECK_OK(degraded.load("audio/se/click", bytes));
    CHECK_OK(degraded.preload_all());
    CHECK(degraded.is_cached("fonts/glyph_atlas"));
    CHECK(degraded.is_cached("textures/ui/title_bg"));
    CHECK(degraded.is_cached("data/gameplay_tables"));
    CHECK(degraded.is_cached("testdata/rank/preload"));
  }

  // Missing pack with preload_on_mount in degraded mode skips its entries.
  CHECK_MSG(reset_work(), copy_error);
  {
    std::error_code ec;
    fs::remove(work / "packs" / "misc.dgpack", ec);
    CHECK(!ec);
    MountOptions opts;
    opts.asset_root = work.string();
    opts.degrade_on_pack_failure = true;
    opts.preload_on_mount = true;
    AssetRegistry degraded;
    CHECK_OK(AssetRegistry::mount(opts, degraded));
    CHECK(degraded.is_cached("fonts/glyph_atlas"));
    CHECK(degraded.is_cached("textures/ui/title_bg"));
    CHECK(degraded.is_cached("data/gameplay_tables"));
    CHECK(!degraded.is_cached("testdata/rank/preload"));
    AssetBytes bytes;
    CHECK_STATUS(degraded.load("testdata/rank/preload", bytes),
                 ErrorCode::PackUnavailable);
    std::vector<uint8_t> chunk;
    CHECK_STATUS(degraded.stream_chunk("testdata/stream/probe", 0, chunk),
                 ErrorCode::PackUnavailable);
    CHECK_STATUS(degraded.load("data/raw_probe", bytes),
                 ErrorCode::PackUnavailable);
    CHECK_OK(degraded.load("audio/se/click", bytes));
  }

  // Corrupt pack payload with SHA verification on/off.
  CHECK_MSG(reset_work(), copy_error);
  {
    CHECK(FlipFileByte(work / "packs" / "audio_se.dgpack", 300));
    MountOptions opts;
    opts.asset_root = work.string();
    AssetRegistry strict;
    CHECK_STATUS(AssetRegistry::mount(opts, strict),
                 ErrorCode::ChecksumMismatch);

    opts.verify_pack_sha256 = false;
    AssetRegistry no_sha;
    CHECK_OK(AssetRegistry::mount(opts, no_sha));
    AssetBytes bytes;
    CHECK_STATUS(no_sha.load("audio/se/click", bytes),
                 ErrorCode::ChecksumMismatch);
    CHECK_EQ(no_sha.stats().failed_loads, 1ull);
    CHECK(!no_sha.is_cached("audio/se/click"));
  }

  // Bad magic with pack SHA verification disabled surfaces the pack error.
  CHECK_MSG(reset_work(), copy_error);
  {
    std::vector<uint8_t> bytes;
    CHECK(ReadBytesFile(work / "packs" / "audio_se.dgpack", bytes));
    CHECK(bytes.size() > 8);
    if (bytes.size() > 8) {
      bytes[0] = 0;
      bytes[1] = 0;
      bytes[2] = 0;
      bytes[3] = 0;
      CHECK(WriteBytesFile(work / "packs" / "audio_se.dgpack", bytes));
    }
    MountOptions opts;
    opts.asset_root = work.string();
    opts.verify_pack_sha256 = false;
    AssetRegistry reg;
    CHECK_STATUS(AssetRegistry::mount(opts, reg), ErrorCode::BadMagic);

    opts.degrade_on_pack_failure = true;
    AssetRegistry degraded;
    CHECK_OK(AssetRegistry::mount(opts, degraded));
    AssetBytes payload;
    CHECK_STATUS(degraded.load("audio/se/click", payload),
                 ErrorCode::PackUnavailable);
  }

  // Truncated pack (manifest-declared size mismatch).
  CHECK_MSG(reset_work(), copy_error);
  {
    std::error_code ec;
    fs::resize_file(work / "packs" / "audio_se.dgpack", 100, ec);
    CHECK(!ec);
    MountOptions opts;
    opts.asset_root = work.string();
    AssetRegistry reg;
    CHECK_STATUS(AssetRegistry::mount(opts, reg),
                 ErrorCode::PackCatalogMismatch);
  }

  // Missing loose file: strict mount fails; lazy/degraded mount succeeds and
  // reports IoError on access.
  CHECK_MSG(reset_work(), copy_error);
  {
    std::error_code ec;
    fs::remove(work / "video" / "intro.mp4", ec);
    CHECK(!ec);
    MountOptions opts;
    opts.asset_root = work.string();
    AssetRegistry strict;
    CHECK_STATUS(AssetRegistry::mount(opts, strict), ErrorCode::IoError);

    opts.validate_loose_on_mount = false;
    AssetRegistry lazy;
    CHECK_OK(AssetRegistry::mount(opts, lazy));
    VideoAsset video;
    CHECK_STATUS(lazy.load_video("video/intro.mp4", video),
                 ErrorCode::IoError);

    opts.validate_loose_on_mount = true;
    opts.degrade_on_pack_failure = true;
    AssetRegistry degraded;
    CHECK_OK(AssetRegistry::mount(opts, degraded));
    CHECK(degraded.find("video/intro.mp4") != nullptr);
    CHECK_STATUS(degraded.load_video("video/intro.mp4", video),
                 ErrorCode::IoError);
  }

  // Wrong loose file size.
  CHECK_MSG(reset_work(), copy_error);
  {
    CHECK(WriteTextFile(work / "video" / "intro.mp4", "tiny"));
    MountOptions opts;
    opts.asset_root = work.string();
    AssetRegistry reg;
    CHECK_STATUS(AssetRegistry::mount(opts, reg), ErrorCode::SizeMismatch);

    opts.validate_loose_on_mount = false;
    AssetRegistry lazy;
    CHECK_OK(AssetRegistry::mount(opts, lazy));
    VideoAsset video;
    CHECK_STATUS(lazy.load_video("video/intro.mp4", video),
                 ErrorCode::SizeMismatch);
  }

  // Loose SHA mismatch: verify_loose_sha256 at mount and verify_entry_sha256
  // on video access.
  CHECK_MSG(reset_work(), copy_error);
  {
    CHECK(FlipFileByte(work / "video" / "intro.mp4", 100));
    MountOptions opts;
    opts.asset_root = work.string();
    opts.verify_loose_sha256 = true;
    AssetRegistry strict;
    CHECK_STATUS(AssetRegistry::mount(opts, strict),
                 ErrorCode::ChecksumMismatch);

    opts.verify_loose_sha256 = false;
    opts.verify_entry_sha256 = true;
    AssetRegistry entry_sha;
    CHECK_OK(AssetRegistry::mount(opts, entry_sha));
    const AssetEntry* video_entry = entry_sha.find("video/intro.mp4");
    CHECK(video_entry != nullptr && video_entry->has_sha256);
    VideoAsset video;
    CHECK_STATUS(entry_sha.load_video("video/intro.mp4", video),
                 ErrorCode::ChecksumMismatch);

    opts.verify_entry_sha256 = false;
    AssetRegistry no_sha;
    CHECK_OK(AssetRegistry::mount(opts, no_sha));
    CHECK_OK(no_sha.load_video("video/intro.mp4", video));
    CHECK(video.loose);
  }

  // Manifest valid but catalog disagrees with pack index (size mismatch).
  CHECK_MSG(reset_work(), copy_error);
  {
    std::string manifest_text;
    CHECK_MSG(ReadTextFile(work / "manifest.json", manifest_text),
              "read manifest");
    ManifestInfo info;
    std::vector<AssetEntry> entries;
    CHECK_OK(AssetRegistry::validate_manifest_json(manifest_text, &info,
                                                   nullptr, &entries));
    const AssetEntry* boot = FindEntry(entries, "data/boot_config");
    CHECK(boot != nullptr);
    if (boot != nullptr) {
      const std::string old_size = std::to_string(boot->size);
      const std::string new_size = std::to_string(boot->size + 1);
      CHECK(ReplaceEntryField(manifest_text, "data/boot_config", "size",
                              old_size, new_size));
      CHECK(ReplaceEntryField(manifest_text, "data/boot_config", "raw_size",
                              old_size, new_size));
    }
    std::vector<PackEntry> check_packs;
    std::vector<AssetEntry> check_entries;
    CHECK_OK(AssetRegistry::validate_manifest_json(
        manifest_text, nullptr, &check_packs, &check_entries));
    CHECK_MSG(WriteTextFile(work / "manifest.json", manifest_text),
              "write manifest");

    MountOptions opts;
    opts.asset_root = work.string();
    AssetRegistry reg;
    CHECK_STATUS(AssetRegistry::mount(opts, reg),
                 ErrorCode::PackCatalogMismatch);
  }

  // Entry SHA-256 verification on load.
  CHECK_MSG(reset_work(), copy_error);
  {
    std::string manifest_text;
    CHECK_MSG(ReadTextFile(work / "manifest.json", manifest_text),
              "read manifest");
    std::vector<AssetEntry> entries;
    CHECK_OK(AssetRegistry::validate_manifest_json(manifest_text, nullptr,
                                                   nullptr, &entries));
    const AssetEntry* click = FindEntry(entries, "audio/se/click");
    CHECK(click != nullptr);
    if (click != nullptr) {
      CHECK(click->has_sha256);
      const std::string zero_hash(64, '0');
      CHECK(ReplaceEntryField(manifest_text, "audio/se/click", "sha256",
                              "\"" + click->sha256 + "\"",
                              "\"" + zero_hash + "\""));
    }
    CHECK_MSG(WriteTextFile(work / "manifest.json", manifest_text),
              "write manifest");

    MountOptions opts;
    opts.asset_root = work.string();
    opts.verify_entry_sha256 = true;
    AssetRegistry reg;
    CHECK_OK(AssetRegistry::mount(opts, reg));
    AssetBytes bytes;
    CHECK_STATUS(reg.load("audio/se/click", bytes),
                 ErrorCode::ChecksumMismatch);
    CHECK_EQ(reg.stats().failed_loads, 1ull);
    CHECK(!reg.is_cached("audio/se/click"));

    opts.verify_entry_sha256 = false;
    AssetRegistry no_sha;
    CHECK_OK(AssetRegistry::mount(opts, no_sha));
    CHECK_OK(no_sha.load("audio/se/click", bytes));
  }

  // Manifest JSON/semantic failures through the file mount path.
  CHECK_MSG(reset_work(), copy_error);
  {
    CHECK(WriteTextFile(work / "manifest.json", "{not valid json"));
    MountOptions opts;
    opts.asset_root = work.string();
    AssetRegistry reg;
    CHECK_STATUS(AssetRegistry::mount(opts, reg),
                 ErrorCode::ManifestParseFailed);
  }
  CHECK_MSG(reset_work(), copy_error);
  {
    std::string manifest_text;
    CHECK_MSG(ReadTextFile(work / "manifest.json", manifest_text),
              "read manifest");
    CHECK(ReplaceOnce(manifest_text, "\"schema\":\"dg.asset-manifest/1\"",
                      "\"schema\":\"dg.asset-manifest/9\""));
    CHECK(WriteTextFile(work / "manifest.json", manifest_text));
    MountOptions opts;
    opts.asset_root = work.string();
    AssetRegistry reg;
    CHECK_STATUS(AssetRegistry::mount(opts, reg),
                 ErrorCode::ManifestInvalid);
  }

  // Missing manifest file.
  {
    const fs::path empty_root = temp_root / "empty_root";
    std::error_code ec;
    fs::create_directories(empty_root, ec);
    CHECK(!ec);
    MountOptions opts;
    opts.asset_root = empty_root.string();
    AssetRegistry reg;
    CHECK_STATUS(AssetRegistry::mount(opts, reg), ErrorCode::IoError);
  }

  // Failed mount leaves an already-mounted registry unchanged.
  CHECK_MSG(reset_work(), copy_error);
  {
    MountOptions good;
    good.asset_root = work.string();
    AssetRegistry reg;
    CHECK_OK(AssetRegistry::mount(good, reg));
    const std::string old_root = reg.root();
    const std::string old_build = reg.manifest_info().build_id;
    const size_t old_entries = reg.entries().size();
    MountOptions bad;
    bad.asset_root = (temp_root / "missing_root").string();
    CHECK_STATUS(AssetRegistry::mount(bad, reg), ErrorCode::IoError);
    CHECK(reg.mounted());
    CHECK_EQ(reg.root(), old_root);
    CHECK_EQ(reg.manifest_info().build_id, old_build);
    CHECK_EQ(reg.entries().size(), old_entries);

    // Also failed mount_from_manifest_text leaves `reg` unchanged.
    CHECK_STATUS(
        AssetRegistry::mount_from_manifest_text("{bad", good, reg),
        ErrorCode::ManifestParseFailed);
    CHECK_EQ(reg.root(), old_root);
    CHECK_EQ(reg.manifest_info().build_id, old_build);
  }
}

// Lazy (index-only, on-demand payload/stream reads) and legacy eager pack
// mounts must expose identical metadata, bytes, stream chunks and stats.
void TestLazyPacksParity(const fs::path& fixture_dir) {
  BeginTest("lazy_packs_parity");
  MountOptions lazy_opts;
  lazy_opts.asset_root = fixture_dir.string();
  lazy_opts.lazy_packs = true;
  AssetRegistry lazy;
  CHECK_OK(AssetRegistry::mount(lazy_opts, lazy));

  MountOptions eager_opts = lazy_opts;
  eager_opts.lazy_packs = false;
  AssetRegistry eager;
  CHECK_OK(AssetRegistry::mount(eager_opts, eager));

  CHECK(lazy.mounted());
  CHECK(eager.mounted());
  CHECK_EQ(lazy.entries().size(), eager.entries().size());
  if (lazy.entries().size() == eager.entries().size()) {
    for (size_t i = 0; i < lazy.entries().size(); ++i) {
      const AssetEntry& a = lazy.entries()[i];
      const AssetEntry& b = eager.entries()[i];
      CHECK_EQ(a.path, b.path);
      CHECK_EQ(a.raw_size, b.raw_size);
      CHECK_EQ(a.size, b.size);
      CHECK(a.residency == b.residency);
      CHECK(a.storage == b.storage);
      CHECK(a.codec == b.codec);
    }
  }
  CHECK_EQ(lazy.stats().loads, eager.stats().loads);
  CHECK_EQ(lazy.stats().bytes_read, eager.stats().bytes_read);
  CHECK_EQ(lazy.stats().pinned_bytes, eager.stats().pinned_bytes);

  const char* kLoadIds[] = {
      "audio/se/click",      "data/gameplay_tables",
      "testdata/chain/root", "fonts/glyph_atlas",
      "data/raw_probe",      "testdata/rank/preload",
  };
  for (const char* id : kLoadIds) {
    AssetBytes lazy_bytes;
    AssetBytes eager_bytes;
    CHECK_MSG(lazy.load(id, lazy_bytes).ok(), id);
    CHECK_MSG(eager.load(id, eager_bytes).ok(), id);
    CHECK(lazy_bytes != nullptr);
    CHECK(eager_bytes != nullptr);
    if (lazy_bytes != nullptr && eager_bytes != nullptr) {
      CHECK(*lazy_bytes == *eager_bytes);
    }
  }
  CHECK_EQ(lazy.stats().loads, eager.stats().loads);
  CHECK_EQ(lazy.stats().cache_misses, eager.stats().cache_misses);
  CHECK_EQ(lazy.stats().cache_hits, eager.stats().cache_hits);
  CHECK_EQ(lazy.stats().dependency_loads, eager.stats().dependency_loads);
  CHECK_EQ(lazy.stats().bytes_read, eager.stats().bytes_read);

  const char* kStreamIds[] = {
      "testdata/stream/probe",
      "audio/bgm/title_theme",
      "audio/voice/tutorial_01",
  };
  for (const char* id : kStreamIds) {
    const uint32_t count = lazy.stream_chunk_count(id);
    CHECK_EQ(count, eager.stream_chunk_count(id));
    for (uint32_t i = 0; i < count; ++i) {
      std::vector<uint8_t> lazy_chunk;
      std::vector<uint8_t> eager_chunk;
      CHECK_MSG(lazy.stream_chunk(id, i, lazy_chunk).ok(), id);
      CHECK_MSG(eager.stream_chunk(id, i, eager_chunk).ok(), id);
      CHECK(lazy_chunk == eager_chunk);

      std::vector<uint8_t> lazy_into(lazy_chunk.size());
      std::vector<uint8_t> eager_into(eager_chunk.size());
      size_t lazy_size = 0;
      size_t eager_size = 0;
      CHECK_MSG(lazy.stream_chunk_into(id, i, lazy_into.data(),
                                       lazy_into.size(), &lazy_size)
                    .ok(),
                id);
      CHECK_MSG(eager.stream_chunk_into(id, i, eager_into.data(),
                                        eager_into.size(), &eager_size)
                    .ok(),
                id);
      CHECK_EQ(lazy_size, eager_size);
      CHECK(lazy_into == eager_into);

      if (!lazy_into.empty()) {
        std::vector<uint8_t> too_small(lazy_into.size() - 1);
        size_t ignored = 0;
        CHECK_STATUS(lazy.stream_chunk_into(id, i, too_small.data(),
                                            too_small.size(), &ignored),
                     ErrorCode::InvalidArgument);
        CHECK_STATUS(eager.stream_chunk_into(id, i, too_small.data(),
                                             too_small.size(), &ignored),
                     ErrorCode::InvalidArgument);
      }
    }
  }
  CHECK_EQ(lazy.stats().stream_reads, eager.stats().stream_reads);
  CHECK_EQ(lazy.stats().stream_bytes, eager.stats().stream_bytes);

  CHECK_OK(lazy.preload_all());
  CHECK_OK(eager.preload_all());
  CHECK_EQ(lazy.stats().loads, eager.stats().loads);
  CHECK_EQ(lazy.stats().bytes_read, eager.stats().bytes_read);
  CHECK_EQ(lazy.stats().cache_bytes, eager.stats().cache_bytes);
  for (const AssetEntry& e : lazy.entries()) {
    if (e.residency == AssetResidency::Preload) {
      CHECK(lazy.is_cached(e.path));
      CHECK(eager.is_cached(e.path));
    }
  }
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 2 || argv[1][0] == '\0') {
    std::cerr << "usage: asset_registry_tests <generated-fixture-dir>\n";
    return 2;
  }
  const fs::path fixture_dir = fs::absolute(fs::path(argv[1]));
  if (!fs::is_regular_file(fixture_dir / "manifest.json")) {
    std::cerr << "FATAL: fixture manifest not found: "
              << (fixture_dir / "manifest.json").string() << "\n";
    return 2;
  }
  std::cout << "asset_registry_tests fixture=" << fixture_dir.string() << "\n";

  const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
  const fs::path temp_root =
      fs::temp_directory_path() /
      ("dg_asset_registry_tests_" + std::to_string(stamp));
  std::error_code ec;
  fs::remove_all(temp_root, ec);
  fs::create_directories(temp_root, ec);
  if (ec) {
    std::cerr << "FATAL: cannot create temp dir: " << ec.message() << "\n";
    return 2;
  }

  TestManifestValidation(fixture_dir);
  TestMountAndLookup(fixture_dir);
  TestTypedAccessors(fixture_dir);
  TestResidencyAndDependencies(fixture_dir);
  TestCachePolicy(fixture_dir);
  TestLazyPacksParity(fixture_dir);
  TestFailureModes(fixture_dir, temp_root);

  fs::remove_all(temp_root, ec);
  std::cout << "asset_registry_tests RESULT checks=" << g_checks
            << " failures=" << g_failures << "\n";
  return g_failures == 0 ? 0 : 1;
}

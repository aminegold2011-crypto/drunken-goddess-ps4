// r11 runtime shell - AssetRegistry mount seam.
//
// Wraps dg::assets::AssetRegistry mounting + optional probe loading and exposes
// a BootAssetSource adapter that either resolves the boot flow's logical asset
// ids through the mounted registry (strict mode) or accepts them through an
// explicit synthetic fallback (non-strict exploration mode).
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <set>
#include <string>
#include <string_view>
#include <vector>

#include "assets/asset_registry.h"
#include "gameplay/boot_sequence.h"

namespace dg::app {

struct AssetMountSummary {
  bool mounted = false;
  std::string error;
  std::string game_id;
  std::string build_id;
  std::string runtime_asset_root;  // manifest asset_root field
  std::uint32_t manifest_version = 0;
  std::size_t entry_count = 0;
  std::size_t pack_count = 0;
  std::size_t loose_count = 0;
};

struct AssetProbeResult {
  bool requested = false;
  bool ok = false;
  std::string id;
  std::uint64_t size = 0;
  std::string sha256;
  std::string error;
};

// BootAssetSource implementation backed by an AssetRegistry.
//
// strict == true:
//   has_asset() is true only for entries present in the registry and loads go
//   exclusively through AssetRegistry::load(); missing boot assets surface as
//   the BootFlow AssetMissing error state.
// strict == false:
//   ids absent from the registry are accepted through a synthetic fallback
//   (MemoryBootAssetSource) and counted in fallback_loads()/fallback_ids().
class RegistryBootAssetSource final
    : public dg::gameplay::boot::BootAssetSource {
 public:
  RegistryBootAssetSource(dg::assets::AssetRegistry& registry, bool strict);

  bool has_asset(std::string_view asset_id) const override;
  bool begin_load(std::string_view asset_id, std::string* error) override;
  void poll(double dt) override;
  bool is_loaded(std::string_view asset_id) const override;

  bool strict() const { return strict_; }
  std::size_t registry_loads() const { return registry_loads_; }
  std::size_t fallback_loads() const { return fallback_loads_; }
  std::size_t missing_assets() const { return missing_; }
  const std::vector<std::string>& loaded_ids() const { return loaded_ids_; }
  const std::vector<std::string>& fallback_ids() const { return fallback_ids_; }
  std::uint64_t registry_bytes_loaded() const { return registry_bytes_; }

 private:
  dg::assets::AssetRegistry* registry_ = nullptr;
  bool strict_ = false;
  std::set<std::string> loaded_;
  dg::gameplay::boot::MemoryBootAssetSource fallback_;
  std::size_t registry_loads_ = 0;
  std::size_t fallback_loads_ = 0;
  std::size_t missing_ = 0;
  std::uint64_t registry_bytes_ = 0;
  std::vector<std::string> loaded_ids_;
  std::vector<std::string> fallback_ids_;
};

struct AppAssets {
  dg::assets::AssetRegistry registry;
  AssetMountSummary summary;
  AssetProbeResult probe;
  std::shared_ptr<RegistryBootAssetSource> boot_source;
  dg::assets::CacheStats cache_stats;

  bool mounted() const { return summary.mounted; }
};

// Mounts `assets_dir` with `manifest_name` (both relative to the asset root).
// On failure `out.summary.error` explains why and false is returned.
bool mount_app_assets(AppAssets& out, const std::string& assets_dir,
                      const std::string& manifest_name, std::string* error);

// Loads one registry entry and fills `out` with raw size + SHA-256 of the
// returned bytes. Returns false (with `out.error`) on unknown/invalid entries.
bool probe_app_asset(AppAssets& assets, const std::string& entry_id,
                     AssetProbeResult& out, std::string* error);

// Deterministic one-line summary fragment used in the trace (no paths).
std::string app_assets_trace_line(const AppAssets& assets);

}  // namespace dg::app

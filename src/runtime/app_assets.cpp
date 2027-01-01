#include "runtime/app_assets.h"

#include <sstream>
#include <utility>

#include "runtime/sha256.h"

namespace dg::app {

namespace {

// Reads one registry entry, transparently gathering all chunks for
// residency=stream entries (AssetRegistry::load rejects those and directs
// callers to stream_chunk()).
dg::assets::Status read_registry_entry(dg::assets::AssetRegistry& registry,
                                       const std::string& id,
                                       dg::assets::AssetBytes& out) {
  const dg::assets::AssetEntry* entry = registry.find(id);
  if (entry != nullptr &&
      entry->residency == dg::assets::AssetResidency::Stream) {
    auto assembled = std::make_shared<std::vector<std::uint8_t>>();
    assembled->reserve(static_cast<std::size_t>(entry->raw_size));
    const std::uint32_t chunk_count = registry.stream_chunk_count(id);
    for (std::uint32_t index = 0; index < chunk_count; ++index) {
      std::vector<std::uint8_t> chunk;
      const dg::assets::Status status =
          registry.stream_chunk(id, index, chunk);
      if (!status.ok()) {
        return status;
      }
      assembled->insert(assembled->end(), chunk.begin(), chunk.end());
    }
    out = std::move(assembled);
    return dg::assets::Status::Ok();
  }
  dg::assets::AssetBytes bytes;
  const dg::assets::Status status = registry.load(id, bytes);
  if (!status.ok()) {
    return status;
  }
  out = std::move(bytes);
  return status;
}

}  // namespace

RegistryBootAssetSource::RegistryBootAssetSource(
    dg::assets::AssetRegistry& registry, bool strict)
    : registry_(&registry), strict_(strict) {}

bool RegistryBootAssetSource::has_asset(std::string_view asset_id) const {
  if (registry_ != nullptr && registry_->contains(asset_id)) {
    return true;
  }
  return !strict_;
}

bool RegistryBootAssetSource::begin_load(std::string_view asset_id,
                                         std::string* error) {
  const std::string id(asset_id);
  if (registry_ != nullptr && registry_->contains(id)) {
    dg::assets::AssetBytes bytes;
    const dg::assets::Status status = read_registry_entry(*registry_, id, bytes);
    if (!status.ok()) {
      if (error != nullptr) {
        *error = "asset registry load failed: " + status.message;
      }
      return false;
    }
    ++registry_loads_;
    if (bytes != nullptr) {
      registry_bytes_ += static_cast<std::uint64_t>(bytes->size());
    }
    loaded_.insert(id);
    loaded_ids_.push_back(id);
    return true;
  }
  if (strict_) {
    ++missing_;
    if (error != nullptr) {
      *error = "asset not present in mounted registry";
    }
    return false;
  }
  // Non-strict exploration mode: accept through the synthetic fallback.
  fallback_.add_asset(id);
  if (!fallback_.begin_load(id, error)) {
    return false;
  }
  ++fallback_loads_;
  fallback_ids_.push_back(id);
  loaded_.insert(id);
  return true;
}

void RegistryBootAssetSource::poll(double dt) { fallback_.poll(dt); }

bool RegistryBootAssetSource::is_loaded(std::string_view asset_id) const {
  const std::string id(asset_id);
  if (loaded_.find(id) != loaded_.end()) {
    return true;
  }
  return fallback_.is_loaded(id);
}

bool mount_app_assets(AppAssets& out, const std::string& assets_dir,
                      const std::string& manifest_name, std::string* error) {
  out.summary = AssetMountSummary{};
  out.probe = AssetProbeResult{};
  out.boot_source.reset();
  out.cache_stats = dg::assets::CacheStats{};

  if (assets_dir.empty()) {
    if (error != nullptr) {
      *error = "asset root must not be empty";
    }
    return false;
  }

  dg::assets::AssetRegistry::MountOptions options;
  options.asset_root = assets_dir;
  options.manifest_name = manifest_name;
  options.verify_pack_sha256 = true;
  options.verify_loose_sha256 = false;
  options.verify_entry_sha256 = false;
  // fix09 single /app0/movies layout: the bundle manifest declares 85 loose
  // video/movie_XX.mp4 entries, but packaged movies live only under
  // /app0/movies (staged by package_full.py) and are read directly by
  // VideoService. Loose files are therefore validated lazily on access, not
  // at mount; pack SHA-256 is still verified at mount.
  options.validate_loose_on_mount = false;

  dg::assets::AssetRegistry registry;
  const dg::assets::Status status =
      dg::assets::AssetRegistry::mount(options, registry);
  if (!status.ok()) {
    const std::string message =
        "failed to mount asset registry at '" + assets_dir + "': " +
        status.message;
    out.summary.error = message;
    if (error != nullptr) {
      *error = message;
    }
    return false;
  }

  out.registry = std::move(registry);
  out.summary.mounted = true;
  const dg::assets::ManifestInfo& info = out.registry.manifest_info();
  out.summary.game_id = info.game_id;
  out.summary.build_id = info.build_id;
  out.summary.runtime_asset_root = info.asset_root;
  out.summary.manifest_version = info.manifest_version;
  out.summary.entry_count = out.registry.entries().size();
  out.summary.pack_count = out.registry.packs().size();
  for (const dg::assets::AssetEntry& entry : out.registry.entries()) {
    if (entry.storage == dg::assets::AssetStorage::Loose) {
      ++out.summary.loose_count;
    }
  }
  out.cache_stats = out.registry.stats();
  return true;
}

bool probe_app_asset(AppAssets& assets, const std::string& entry_id,
                     AssetProbeResult& out, std::string* error) {
  out = AssetProbeResult{};
  out.requested = true;
  out.id = entry_id;
  if (!assets.mounted()) {
    out.error = "--asset-probe requires a mounted asset registry (--assets)";
    if (error != nullptr) {
      *error = out.error;
    }
    return false;
  }
  if (entry_id.empty()) {
    out.error = "--asset-probe id must not be empty";
    if (error != nullptr) {
      *error = out.error;
    }
    return false;
  }
  dg::assets::AssetBytes bytes;
  const dg::assets::Status status =
      read_registry_entry(assets.registry, entry_id, bytes);
  if (!status.ok()) {
    out.error = "asset probe '" + entry_id + "' failed: " + status.message;
    if (error != nullptr) {
      *error = out.error;
    }
    return false;
  }
  out.size = bytes != nullptr ? static_cast<std::uint64_t>(bytes->size()) : 0;
  out.sha256 = dg::runtime::sha256Hex(
      bytes != nullptr && !bytes->empty() ? bytes->data() : nullptr, out.size);
  out.ok = true;
  assets.cache_stats = assets.registry.stats();
  return true;
}

std::string app_assets_trace_line(const AppAssets& assets) {
  std::ostringstream os;
  if (!assets.mounted()) {
    os << "assets status=none";
    return os.str();
  }
  os << "assets status=mounted entries=" << assets.summary.entry_count
     << " packs=" << assets.summary.pack_count
     << " loose=" << assets.summary.loose_count
     << " manifest_version=" << assets.summary.manifest_version
     << " game=" << assets.summary.game_id
     << " build=" << assets.summary.build_id;
  if (assets.boot_source != nullptr) {
    os << " strict=" << (assets.boot_source->strict() ? 1 : 0)
       << " registry_loads=" << assets.boot_source->registry_loads()
       << " fallback_loads=" << assets.boot_source->fallback_loads()
       << " missing=" << assets.boot_source->missing_assets();
  }
  if (assets.probe.requested) {
    os << " probe_id=" << assets.probe.id
       << " probe_size=" << assets.probe.size
       << " probe_sha256=" << (assets.probe.ok ? assets.probe.sha256 : "-");
  }
  return os.str();
}

}  // namespace dg::app

#include "ps4_app/shared_assets.h"

#include <utility>

#include "assets/asset_registry.h"

namespace dg::ps4app {

bool adoptSharedAssetRegistry(
    const std::shared_ptr<dg::assets::AssetRegistry>& candidate,
    std::shared_ptr<dg::assets::AssetRegistry>& target) noexcept {
  if (!candidate || !candidate->mounted()) {
    return false;
  }
  try {
    target = candidate;
  } catch (...) {
    return false;
  }
  return true;
}

std::uint64_t assetPackBytes(
    const dg::assets::AssetRegistry* registry) noexcept {
  if (registry == nullptr) {
    return 0;
  }
  std::uint64_t total = 0;
  for (const dg::assets::PackEntry& pack : registry->packs()) {
    total += pack.bytes;
  }
  return total;
}

std::size_t assetPackCount(
    const dg::assets::AssetRegistry* registry) noexcept {
  return registry == nullptr ? 0 : registry->packs().size();
}

}  // namespace dg::ps4app

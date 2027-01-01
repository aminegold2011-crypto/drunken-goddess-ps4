// Shared asset registry helpers (fix02).
//
// The p95 candidate mounted every dgpack bundle twice on PS4: once in
// RuntimeEngine::Impl::initialize() and again in
// Ps4RuntimePorts::preparePackage(). Each AssetPack::open_memory() keeps the
// full pack bytes resident, so the 10 shipped packs (2,444,803,422 B) were
// held twice (4,889,606,844 B, ~4.55 GiB). These helpers centralize the
// adopt-or-mount decision used by RuntimeEngine and Ps4RuntimePorts:
// a mounted shared registry is adopted (zero extra mounts/bytes); otherwise
// the caller mounts exactly once. Portable C++17, no PS4 SDK headers.
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>

namespace dg::assets {
class AssetRegistry;
}

namespace dg::ps4app {

// Returns true when `candidate` is non-null and mounted(); in that case
// `target` is assigned the same shared registry (no mount, shared ownership)
// and the function returns true. Otherwise `target` is left unchanged and the
// function returns false (the caller must mount its own registry).
bool adoptSharedAssetRegistry(
    const std::shared_ptr<dg::assets::AssetRegistry>& candidate,
    std::shared_ptr<dg::assets::AssetRegistry>& target) noexcept;

// Sum of PackEntry.bytes for every declared pack in `registry` (the resident
// pack byte allocation); returns 0 when `registry` is null.
std::uint64_t assetPackBytes(
    const dg::assets::AssetRegistry* registry) noexcept;

// Number of declared packs in `registry`; returns 0 when null.
std::size_t assetPackCount(
    const dg::assets::AssetRegistry* registry) noexcept;

}  // namespace dg::ps4app

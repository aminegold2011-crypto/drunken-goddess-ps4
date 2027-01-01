// asset_manifest_internal.h - Internal manifest parser entry point shared by
// asset_manifest.cpp and asset_registry.cpp.
#pragma once

#include "assets/asset_registry.h"

#include <string_view>
#include <vector>

namespace dg::assets::detail {

// Parse and fully validate a dg.asset-manifest/1 document (schema + semantic
// rules from tools/ps4/validate_asset_manifest.py). On failure returns
// ManifestParseFailed (invalid JSON) or ManifestInvalid (schema/semantics).
Status parse_manifest_document(std::string_view json, ManifestInfo& info,
                               std::vector<PackEntry>& packs,
                               std::vector<AssetEntry>& entries);

}  // namespace dg::assets::detail

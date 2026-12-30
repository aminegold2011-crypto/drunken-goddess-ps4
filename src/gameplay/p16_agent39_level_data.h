// p16 agent-39: recovered BCS_GameLevelDataAsset draw-field mapping and
// EBCS_SearchModeInteractPointID byte -> cooked spot_short mapping.
//
// Source of truth (shipping UE 5.8 Win64 shipping executable, SHA-256
// 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082):
//   - CDO constructor 0x144de6870 initializes BCS_GameLevelDataAsset:
//       +0x28 LevelIndex            = 1   (0x144de689d)
//       +0x50 RerollCostBase        = 10  (0x144de68a8)
//       +0x54 VictoryCoinMultiplier = 2   (0x144de68b6)
//       +0x58 SoulDropCount         = 3   (0x144de68bd)
//       +0x5c UniqueSoulDrawRate    = 80  (0x144de693a)
//       +0x60 SoulSpotCandidates    = TArray<uint8>{8,7,3,9} (0x144de6a61)
//     Reflection property offset words agree: 0x1478efdf8/0x1478efe28 (+0x58),
//     0x1478efe50/0x1478efe80 (+0x5c), 0x1478eff78/0x1478effa8 (+0x60).
//   - GetLevelData 0x144e0aec0 maps 1-based level index to GameLevelDatas
//     (+0x118 ptr / +0x120 count, stride 0x28); invalid index/null -> nullptr.
//   - DrawSearchAssignments 0x144e2c080 reads level+0x60/+0x68 as the byte
//     candidate array and clamps limit from +0x58 and weight cap from +0x5c.
//   - Cooked DA_GameLevel_01..05 (analysis/gameplay/extracted/data/
//     game_levels.json, sha256 d832d43a...) omit all three draw fields, so the
//     runtime values are the CDO defaults for every level.
//   - EBCS_SearchModeInteractPointID enumeration array 0x1478d6e30 (34 entries,
//     descriptor count 0x22 at 0x14874b444) gives exact enum values 0..33.
//     spot_short values come from the cooked map actors (analysis/gameplay/
//     search_mode.json maps.interact_object_map.actors[], sha256 c01d12ea...):
//     29 actor-backed enum values map to their exact actor spot_short. None (0),
//     BarEntrance (1), FamRoomDocuments (27), FamRoomMemo (29) and
//     ToiletPaintingDoorSide (33) have no placed map actor and stay nullptr;
//     the 14 DA_InteractPoint assets are reported separately.
//
// This header is dependency-free C++17 and additive; consumers map
// CookedLevelDrawData to NativeDrawLevelData as:
//   bytes      = soul_spot_candidates
//   limit      = soul_drop_count
//   weight_cap = unique_soul_draw_rate
// Unknown enum bytes never resolve and must not be invented by callers.
//
// Evidence: analysis/gameplay/p16_agent39_level_data_evidence.json
// Probe:    tools/rev/p16_agent39_level_data_probe.py
#pragma once

#include <cstdint>
#include <vector>

namespace dg::gameplay::search::p16_agent39 {

// BCS_GameLevelDataAsset field offsets recovered from the shipping exe.
constexpr int kLevelIndexOffset = 0x28;
constexpr int kSoulDropCountOffset = 0x58;
constexpr int kUniqueSoulDrawRateOffset = 0x5c;
constexpr int kSoulSpotCandidatesOffset = 0x60;  // TArray<uint8> data ptr
constexpr int kSoulSpotCandidatesCountOffset = 0x68;

// CDO constructor defaults (0x144de6870); all 5 cooked levels omit the three
// draw fields, so these defaults are the effective runtime values.
constexpr int kDefaultSoulDropCount = 3;
constexpr int kDefaultUniqueSoulDrawRate = 80;
constexpr int kCookedGameLevelCount = 5;

// One entry of EBCS_SearchModeInteractPointID (exe array 0x1478d6e30).
struct InteractPointIdInfo {
  int value = 0;                     // enum numeric value 0..33
  const char* enum_name = nullptr;   // enumerator suffix, e.g. "PaintingLeft"
  const char* full_name = nullptr;   // "EBCS_SearchModeInteractPointID::PaintingLeft"
  const char* spot_short = nullptr;  // cooked map actor spot_short, or nullptr
  const char* interact_point_asset = nullptr;  // DA_InteractPoint_* package or nullptr
  bool has_map_actor = false;        // placed in LV_Sandbox_MainGame actor map
  bool has_interact_point_asset = false;  // DA_InteractPoint_* cooked export exists
};

// All 34 enumerators in exe array order (values 0..33).
const std::vector<InteractPointIdInfo>& interact_point_ids();

// nullptr outside 0..33 or for unknown bytes (never invents a spot).
const InteractPointIdInfo* find_interact_point(std::uint8_t value);

// Convenience mapping for placement adapters (byte -> map actor spot_short).
// Returns nullptr for unknown bytes and for values without a placed map actor
// (None=0, BarEntrance=1, FamRoomDocuments=27, FamRoomMemo=29,
// ToiletPaintingDoorSide=33).
const char* spot_short_for_interact_point(std::uint8_t value);

// DA_InteractPoint_* package for the 14 asset-backed enum values, else nullptr.
const char* interact_point_asset_for_interact_point(std::uint8_t value);

// Effective BCS_GameLevelDataAsset draw data for one cooked level.
struct CookedLevelDrawData {
  int level_index = 0;               // 1-based, recovered LevelIndex (+0x28)
  const char* asset_name = nullptr;  // "DA_GameLevel_01" .. "DA_GameLevel_05"
  int soul_drop_count = kDefaultSoulDropCount;         // +0x58
  int unique_soul_draw_rate = kDefaultUniqueSoulDrawRate;  // +0x5c
  std::vector<std::uint8_t> soul_spot_candidates;      // +0x60 TArray
  bool soul_drop_count_serialized = false;
  bool unique_soul_draw_rate_serialized = false;
  bool soul_spot_candidates_serialized = false;
};

// CDO default SoulSpotCandidates TArray<uint8> = {8,7,3,9}
// (8 PaintingLeft, 7 PaintingRight, 3 Gramophone, 9 Armor).
const std::vector<std::uint8_t>& default_soul_spot_candidates();

// Effective draw data for DA_GameLevel_01..05. All three draw fields are absent
// from every cooked asset, so each entry carries the CDO defaults.
const std::vector<CookedLevelDrawData>& cooked_level_draw_data();

// Mirrors GetLevelData 0x144e0aec0's 1-based bounds check over the 5 cooked
// levels. Returns nullptr for level_index < 1 or > 5.
const CookedLevelDrawData* find_cooked_level_draw_data(int one_based_level_index);

}  // namespace dg::gameplay::search::p16_agent39

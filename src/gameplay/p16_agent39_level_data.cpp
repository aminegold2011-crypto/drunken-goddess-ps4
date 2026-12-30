// p16 agent-39: recovered BCS_GameLevelDataAsset level-data and
// EBCS_SearchModeInteractPointID tables. See header for exe/cooked evidence.
#include "gameplay/p16_agent39_level_data.h"

namespace dg::gameplay::search::p16_agent39 {

namespace {

constexpr const char* kAssetBackRoomDoor =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_BackRoomDoor";
constexpr const char* kAssetBarPainting =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_BarPainting";
constexpr const char* kAssetBookPile =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_BookPile";
constexpr const char* kAssetDoorToBar =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_DoorToBar";
constexpr const char* kAssetDoorToToilet =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_DoorToToilet";
constexpr const char* kAssetFamRoomDocuments =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_FamRoomDocuments";
constexpr const char* kAssetFamRoomDoorInside =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_FamRoomDoorInside";
constexpr const char* kAssetFamRoomMemo =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_FamRoomMemo";
constexpr const char* kAssetFamRoomPainting =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_FamRoomPainting";
constexpr const char* kAssetKeyGoddessFragment =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_KeyGoddessFragment";
constexpr const char* kAssetKeyGold =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_KeyGold";
constexpr const char* kAssetKeySilver =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_KeySilver";
constexpr const char* kAssetStool =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_Stool";
constexpr const char* kAssetToiletPainting =
    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_ToiletPainting";

constexpr const char* kIds[] = {
    "None",
    "BarEntrance",
    "BackRoomDoor",
    "Gramophone",
    "GramophoneBox",
    "BookPile",
    "WallMirror",
    "PaintingRight",
    "PaintingLeft",
    "Armor",
    "CounterShelf",
    "FamWallet",
    "ToiletMirror",
    "Stool",
    "DoorToToilet",
    "DoorToBar",
    "KeyItemSpot00",
    "KeyItemSpot01",
    "SpecialPoint00",
    "ToiletPainting",
    "RabbitBarTable",
    "RabbitBox",
    "RabbitFamRoomSide",
    "RabbitUnderFamTable",
    "RabbitToilet",
    "RabbitTreasureBox",
    "FamRoomDoorInside",
    "FamRoomDocuments",
    "RabbitFamRoomChair",
    "FamRoomMemo",
    "RabbitArmorStool",
    "BarPainting",
    "FamRoomPainting",
    "ToiletPaintingDoorSide",
};

constexpr const char* kFullNames[] = {
    "EBCS_SearchModeInteractPointID::None",
    "EBCS_SearchModeInteractPointID::BarEntrance",
    "EBCS_SearchModeInteractPointID::BackRoomDoor",
    "EBCS_SearchModeInteractPointID::Gramophone",
    "EBCS_SearchModeInteractPointID::GramophoneBox",
    "EBCS_SearchModeInteractPointID::BookPile",
    "EBCS_SearchModeInteractPointID::WallMirror",
    "EBCS_SearchModeInteractPointID::PaintingRight",
    "EBCS_SearchModeInteractPointID::PaintingLeft",
    "EBCS_SearchModeInteractPointID::Armor",
    "EBCS_SearchModeInteractPointID::CounterShelf",
    "EBCS_SearchModeInteractPointID::FamWallet",
    "EBCS_SearchModeInteractPointID::ToiletMirror",
    "EBCS_SearchModeInteractPointID::Stool",
    "EBCS_SearchModeInteractPointID::DoorToToilet",
    "EBCS_SearchModeInteractPointID::DoorToBar",
    "EBCS_SearchModeInteractPointID::KeyItemSpot00",
    "EBCS_SearchModeInteractPointID::KeyItemSpot01",
    "EBCS_SearchModeInteractPointID::SpecialPoint00",
    "EBCS_SearchModeInteractPointID::ToiletPainting",
    "EBCS_SearchModeInteractPointID::RabbitBarTable",
    "EBCS_SearchModeInteractPointID::RabbitBox",
    "EBCS_SearchModeInteractPointID::RabbitFamRoomSide",
    "EBCS_SearchModeInteractPointID::RabbitUnderFamTable",
    "EBCS_SearchModeInteractPointID::RabbitToilet",
    "EBCS_SearchModeInteractPointID::RabbitTreasureBox",
    "EBCS_SearchModeInteractPointID::FamRoomDoorInside",
    "EBCS_SearchModeInteractPointID::FamRoomDocuments",
    "EBCS_SearchModeInteractPointID::RabbitFamRoomChair",
    "EBCS_SearchModeInteractPointID::FamRoomMemo",
    "EBCS_SearchModeInteractPointID::RabbitArmorStool",
    "EBCS_SearchModeInteractPointID::BarPainting",
    "EBCS_SearchModeInteractPointID::FamRoomPainting",
    "EBCS_SearchModeInteractPointID::ToiletPaintingDoorSide",
};

// 1 when the enum value is placed as an actor in the cooked interact map
// (search_mode.json maps.interact_object_map.actors): 29 values.
constexpr bool kHasMapActor[] = {
    false,  // 0 None
    false,  // 1 BarEntrance
    true,   // 2 BackRoomDoor
    true,   // 3 Gramophone
    true,   // 4 GramophoneBox
    true,   // 5 BookPile
    true,   // 6 WallMirror
    true,   // 7 PaintingRight
    true,   // 8 PaintingLeft
    true,   // 9 Armor
    true,   // 10 CounterShelf
    true,   // 11 FamWallet
    true,   // 12 ToiletMirror
    true,   // 13 Stool
    true,   // 14 DoorToToilet
    true,   // 15 DoorToBar
    true,   // 16 KeyItemSpot00
    true,   // 17 KeyItemSpot01
    true,   // 18 SpecialPoint00
    true,   // 19 ToiletPainting
    true,   // 20 RabbitBarTable
    true,   // 21 RabbitBox
    true,   // 22 RabbitFamRoomSide
    true,   // 23 RabbitUnderFamTable
    true,   // 24 RabbitToilet
    true,   // 25 RabbitTreasureBox
    true,   // 26 FamRoomDoorInside
    false,  // 27 FamRoomDocuments (asset-only spot)
    true,   // 28 RabbitFamRoomChair
    false,  // 29 FamRoomMemo (asset-only spot)
    true,   // 30 RabbitArmorStool
    true,   // 31 BarPainting
    true,   // 32 FamRoomPainting
    false,  // 33 ToiletPaintingDoorSide
};

// Cooked map actor spot_short for 29 enum values (maps.interact_object_map.
// actors[]). nullptr for None, BarEntrance, FamRoomDocuments, FamRoomMemo and
// ToiletPaintingDoorSide: none of those has a placed map actor. (FamRoomDocuments
// and FamRoomMemo still have DA_InteractPoint assets, reported separately.)
constexpr const char* kSpotShort[] = {
    nullptr,        nullptr,            "BackRoomDoor",     "Gramophone",
    "GramophoneBox", "BookPile",        "WallMirror",       "PaintingRight",
    "PaintingLeft", "Armor",            "CounterShelf",     "FamWallet",
    "ToiletMirror", "Stool",            "DoorToToilet",     "DoorToBar",
    "KeyItemSpot00", "KeyItemSpot01",   "SpecialPoint00",   "ToiletPainting",
    "RabbitBarTable", "RabbitBox",      "RabbitFamRoomSide", "RabbitUnderFamTable",
    "RabbitToilet", "RabbitTreasureBox", "FamRoomDoorInside", nullptr,
    "RabbitFamRoomChair", nullptr,      "RabbitArmorStool", "BarPainting",
    "FamRoomPainting", nullptr,
};

constexpr const char* kInteractPointAssets[] = {
    nullptr,                    // 0 None
    nullptr,                    // 1 BarEntrance
    kAssetBackRoomDoor,         // 2
    nullptr,                    // 3 Gramophone (map actor only)
    nullptr,                    // 4 GramophoneBox (map actor only)
    kAssetBookPile,             // 5
    nullptr,                    // 6 WallMirror (map actor only)
    nullptr,                    // 7 PaintingRight (map actor only)
    nullptr,                    // 8 PaintingLeft (map actor only)
    nullptr,                    // 9 Armor (map actor only)
    nullptr,                    // 10 CounterShelf (map actor only)
    nullptr,                    // 11 FamWallet (map actor only)
    nullptr,                    // 12 ToiletMirror (map actor only)
    kAssetStool,                // 13
    kAssetDoorToToilet,         // 14
    kAssetDoorToBar,            // 15
    kAssetKeySilver,            // 16 KeyItemSpot00
    kAssetKeyGold,              // 17 KeyItemSpot01
    kAssetKeyGoddessFragment,   // 18 SpecialPoint00
    kAssetToiletPainting,       // 19
    nullptr,                    // 20 RabbitBarTable
    nullptr,                    // 21 RabbitBox
    nullptr,                    // 22 RabbitFamRoomSide
    nullptr,                    // 23 RabbitUnderFamTable
    nullptr,                    // 24 RabbitToilet
    nullptr,                    // 25 RabbitTreasureBox
    kAssetFamRoomDoorInside,    // 26
    kAssetFamRoomDocuments,     // 27
    nullptr,                    // 28 RabbitFamRoomChair
    kAssetFamRoomMemo,          // 29
    nullptr,                    // 30 RabbitArmorStool
    kAssetBarPainting,          // 31
    kAssetFamRoomPainting,      // 32
    nullptr,                    // 33 ToiletPaintingDoorSide
};

}  // namespace

const std::vector<InteractPointIdInfo>& interact_point_ids() {
  static const std::vector<InteractPointIdInfo> table = [] {
    std::vector<InteractPointIdInfo> rows;
    rows.reserve(34);
    for (int value = 0; value < 34; ++value) {
      InteractPointIdInfo info;
      info.value = value;
      info.enum_name = kIds[value];
      info.full_name = kFullNames[value];
      info.spot_short = kSpotShort[value];
      info.interact_point_asset = kInteractPointAssets[value];
      info.has_map_actor = kHasMapActor[value];
      info.has_interact_point_asset = kInteractPointAssets[value] != nullptr;
      rows.push_back(info);
    }
    return rows;
  }();
  return table;
}

const InteractPointIdInfo* find_interact_point(std::uint8_t value) {
  if (value >= 34) return nullptr;
  return &interact_point_ids()[value];
}

const char* spot_short_for_interact_point(std::uint8_t value) {
  const InteractPointIdInfo* info = find_interact_point(value);
  return info != nullptr ? info->spot_short : nullptr;
}

const char* interact_point_asset_for_interact_point(std::uint8_t value) {
  const InteractPointIdInfo* info = find_interact_point(value);
  return info != nullptr ? info->interact_point_asset : nullptr;
}

const std::vector<std::uint8_t>& default_soul_spot_candidates() {
  static const std::vector<std::uint8_t> bytes = {8, 7, 3, 9};
  return bytes;
}

const std::vector<CookedLevelDrawData>& cooked_level_draw_data() {
  static const std::vector<CookedLevelDrawData> levels = [] {
    static constexpr const char* kNames[] = {
        "DA_GameLevel_01", "DA_GameLevel_02", "DA_GameLevel_03",
        "DA_GameLevel_04", "DA_GameLevel_05",
    };
    std::vector<CookedLevelDrawData> rows;
    rows.reserve(kCookedGameLevelCount);
    for (int i = 0; i < kCookedGameLevelCount; ++i) {
      CookedLevelDrawData row;
      row.level_index = i + 1;
      row.asset_name = kNames[i];
      row.soul_drop_count = kDefaultSoulDropCount;
      row.unique_soul_draw_rate = kDefaultUniqueSoulDrawRate;
      row.soul_spot_candidates = default_soul_spot_candidates();
      // All three properties are omitted from every cooked DA_GameLevel_0N.
      row.soul_drop_count_serialized = false;
      row.unique_soul_draw_rate_serialized = false;
      row.soul_spot_candidates_serialized = false;
      rows.push_back(row);
    }
    return rows;
  }();
  return levels;
}

const CookedLevelDrawData* find_cooked_level_draw_data(
    int one_based_level_index) {
  if (one_based_level_index < 1 ||
      one_based_level_index > kCookedGameLevelCount) {
    return nullptr;
  }
  return &cooked_level_draw_data()[static_cast<std::size_t>(
      one_based_level_index - 1)];
}

}  // namespace dg::gameplay::search::p16_agent39

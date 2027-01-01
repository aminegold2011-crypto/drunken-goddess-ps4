// p16 agent-39: tests for the recovered BCS_GameLevelDataAsset draw defaults
// and EBCS_SearchModeInteractPointID -> cooked map actor spot_short mapping.
//
// Evidence:
//   analysis/gameplay/p16_agent39_level_data_evidence.json
//   tools/rev/p16_agent39_level_data_probe.py (122/122 static checks)
// Executable evidence anchors:
//   CDO ctor 0x144de6870, GetLevelData 0x144e0aec0,
//   DrawSearchAssignments 0x144e2c080, enum array 0x1478d6e30 (34 entries).
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>

#include "gameplay/p16_agent39_level_data.h"
#include "gameplay/search_collection.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

using namespace dg::gameplay::search::p16_agent39;

namespace {

constexpr const char* kExpectedNames[34] = {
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

bool is_no_spot_value(int value) {
    return value == 0 || value == 1 || value == 27 || value == 29 || value == 33;
}

}  // namespace

DG_TEST(p16_agent39_enum_identity_and_count) {
    const auto& rows = interact_point_ids();
    DG_CHECK_EQ(rows.size(), static_cast<std::size_t>(34));
    for (int value = 0; value < 34; ++value) {
        const InteractPointIdInfo& info = rows[static_cast<std::size_t>(value)];
        DG_CHECK_EQ(info.value, value);
        DG_CHECK(info.enum_name != nullptr);
        DG_CHECK(info.full_name != nullptr);
        if (info.enum_name != nullptr) {
            DG_CHECK_EQ(std::string(info.enum_name), std::string(kExpectedNames[value]));
        }
        if (info.full_name != nullptr) {
            const std::string expected_full =
                std::string("EBCS_SearchModeInteractPointID::") + kExpectedNames[value];
            DG_CHECK_EQ(std::string(info.full_name), expected_full);
        }
        const InteractPointIdInfo* found =
            find_interact_point(static_cast<std::uint8_t>(value));
        DG_CHECK(found == &info);
    }
}

DG_TEST(p16_agent39_enum_unknown_bytes_never_invent) {
    DG_CHECK(find_interact_point(34) == nullptr);
    DG_CHECK(find_interact_point(35) == nullptr);
    DG_CHECK(find_interact_point(127) == nullptr);
    DG_CHECK(find_interact_point(255) == nullptr);
    DG_CHECK(spot_short_for_interact_point(34) == nullptr);
    DG_CHECK(spot_short_for_interact_point(255) == nullptr);
    DG_CHECK(interact_point_asset_for_interact_point(34) == nullptr);
    DG_CHECK(interact_point_asset_for_interact_point(255) == nullptr);
}

DG_TEST(p16_agent39_enum_spot_short_mapping) {
    const auto& rows = interact_point_ids();
    int mapped = 0;
    int actors = 0;
    int assets = 0;
    int no_spot = 0;
    for (const InteractPointIdInfo& info : rows) {
        const bool expect_spot = !is_no_spot_value(info.value);
        if (expect_spot) {
            ++mapped;
            DG_CHECK(info.spot_short != nullptr);
            if (info.spot_short != nullptr) {
                DG_CHECK_EQ(std::string(info.spot_short), std::string(info.enum_name));
            }
            DG_CHECK_EQ(std::string(spot_short_for_interact_point(
                            static_cast<std::uint8_t>(info.value))),
                        std::string(info.enum_name));
        } else {
            ++no_spot;
            DG_CHECK(info.spot_short == nullptr);
            DG_CHECK(spot_short_for_interact_point(
                         static_cast<std::uint8_t>(info.value)) == nullptr);
        }
        if (info.has_map_actor) ++actors;
        if (info.has_interact_point_asset) ++assets;
        DG_CHECK_EQ(info.has_map_actor, info.spot_short != nullptr);
        DG_CHECK_EQ(info.has_interact_point_asset,
                    info.interact_point_asset != nullptr);
    }
    DG_CHECK_EQ(mapped, 29);
    DG_CHECK_EQ(no_spot, 5);
    DG_CHECK_EQ(actors, 29);
    DG_CHECK_EQ(assets, 14);

    // Explicit placement bytes requested by agent-2 / p06 U02.
    DG_CHECK_EQ(std::string(spot_short_for_interact_point(8)), "PaintingLeft");
    DG_CHECK_EQ(std::string(spot_short_for_interact_point(7)), "PaintingRight");
    DG_CHECK_EQ(std::string(spot_short_for_interact_point(3)), "Gramophone");
    DG_CHECK_EQ(std::string(spot_short_for_interact_point(9)), "Armor");
    DG_CHECK_EQ(std::string(spot_short_for_interact_point(12)), "ToiletMirror");
    DG_CHECK_EQ(std::string(spot_short_for_interact_point(6)), "WallMirror");
}

DG_TEST(p16_agent39_interact_point_asset_mapping) {
    struct Expect {
        int value;
        const char* suffix;
    };
    const Expect expected[] = {
        {2, "BackRoomDoor"},
        {5, "BookPile"},
        {13, "Stool"},
        {14, "DoorToToilet"},
        {15, "DoorToBar"},
        {16, "KeySilver"},
        {17, "KeyGold"},
        {18, "KeyGoddessFragment"},
        {19, "ToiletPainting"},
        {26, "FamRoomDoorInside"},
        {27, "FamRoomDocuments"},
        {29, "FamRoomMemo"},
        {31, "BarPainting"},
        {32, "FamRoomPainting"},
    };
    int expected_count = 0;
    for (const Expect& e : expected) {
        const std::string wanted =
            std::string("/Game/Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_") +
            e.suffix;
        const char* actual = interact_point_asset_for_interact_point(
            static_cast<std::uint8_t>(e.value));
        DG_CHECK(actual != nullptr);
        if (actual != nullptr) {
            DG_CHECK_EQ(std::string(actual), wanted);
        }
        const InteractPointIdInfo* info =
            find_interact_point(static_cast<std::uint8_t>(e.value));
        DG_CHECK(info != nullptr);
        if (info != nullptr) {
            DG_CHECK(info->has_interact_point_asset);
        }
        ++expected_count;
    }
    DG_CHECK_EQ(expected_count, 14);
    // Asset-only spots still have no map actor spot_short.
    DG_CHECK(find_interact_point(27)->spot_short == nullptr);
    DG_CHECK(find_interact_point(29)->spot_short == nullptr);
    // Map-only spots have no DA_InteractPoint asset.
    DG_CHECK(!find_interact_point(3)->has_interact_point_asset);
    DG_CHECK(!find_interact_point(8)->has_interact_point_asset);
    DG_CHECK(!find_interact_point(12)->has_interact_point_asset);
}

DG_TEST(p16_agent39_cdo_defaults_and_field_offsets) {
    DG_CHECK_EQ(kLevelIndexOffset, 0x28);
    DG_CHECK_EQ(kSoulDropCountOffset, 0x58);
    DG_CHECK_EQ(kUniqueSoulDrawRateOffset, 0x5c);
    DG_CHECK_EQ(kSoulSpotCandidatesOffset, 0x60);
    DG_CHECK_EQ(kSoulSpotCandidatesCountOffset, 0x68);
    DG_CHECK_EQ(kDefaultSoulDropCount, 3);
    DG_CHECK_EQ(kDefaultUniqueSoulDrawRate, 80);
    DG_CHECK_EQ(kCookedGameLevelCount, 5);
    const std::vector<std::uint8_t> expected = {8, 7, 3, 9};
    DG_CHECK(default_soul_spot_candidates() == expected);
}

DG_TEST(p16_agent39_cooked_levels_use_cdo_defaults) {
    const auto& levels = cooked_level_draw_data();
    DG_CHECK_EQ(levels.size(), static_cast<std::size_t>(5));
    for (int i = 0; i < 5; ++i) {
        const CookedLevelDrawData& row = levels[static_cast<std::size_t>(i)];
        DG_CHECK_EQ(row.level_index, i + 1);
        DG_CHECK(row.asset_name != nullptr);
        if (row.asset_name != nullptr) {
            const std::string wanted = "DA_GameLevel_0" + std::to_string(i + 1);
            DG_CHECK_EQ(std::string(row.asset_name), wanted);
        }
        DG_CHECK_EQ(row.soul_drop_count, 3);
        DG_CHECK_EQ(row.unique_soul_draw_rate, 80);
        DG_CHECK(row.soul_spot_candidates == default_soul_spot_candidates());
        DG_CHECK(!row.soul_drop_count_serialized);
        DG_CHECK(!row.unique_soul_draw_rate_serialized);
        DG_CHECK(!row.soul_spot_candidates_serialized);
    }
}

DG_TEST(p16_agent39_get_level_data_bounds) {
    for (int level = 1; level <= 5; ++level) {
        const CookedLevelDrawData* row = find_cooked_level_draw_data(level);
        DG_CHECK(row != nullptr);
        if (row != nullptr) {
            DG_CHECK_EQ(row->level_index, level);
            DG_CHECK_EQ(row->soul_drop_count, 3);
            DG_CHECK_EQ(row->unique_soul_draw_rate, 80);
        }
    }
    DG_CHECK(find_cooked_level_draw_data(0) == nullptr);
    DG_CHECK(find_cooked_level_draw_data(-1) == nullptr);
    DG_CHECK(find_cooked_level_draw_data(-100) == nullptr);
    DG_CHECK(find_cooked_level_draw_data(6) == nullptr);
    DG_CHECK(find_cooked_level_draw_data(100) == nullptr);
    DG_CHECK(find_cooked_level_draw_data(0x7fffffff) == nullptr);
}

DG_TEST(p16_agent39_native_draw_level_data_adapter) {
    const CookedLevelDrawData* row = find_cooked_level_draw_data(2);
    DG_CHECK(row != nullptr);
    if (row == nullptr) return;
    dg::gameplay::search::NativeDrawLevelData native;
    native.bytes = row->soul_spot_candidates;
    native.limit = row->soul_drop_count;
    native.weight_cap = row->unique_soul_draw_rate;
    const std::vector<std::uint8_t> expected_bytes = {8, 7, 3, 9};
    DG_CHECK(native.bytes == expected_bytes);
    DG_CHECK_EQ(native.limit, 3);
    DG_CHECK_EQ(native.weight_cap, 80);
    // Default candidate order 8/7/3/9 resolves to PaintingLeft/PaintingRight/
    // Gramophone/Armor (4/4); ToiletMirror (12) and WallMirror (6) used by
    // guaranteed/fixed-spot souls also resolve.
    DG_CHECK_EQ(std::string(spot_short_for_interact_point(native.bytes[0])),
                "PaintingLeft");
    DG_CHECK_EQ(std::string(spot_short_for_interact_point(native.bytes[1])),
                "PaintingRight");
    DG_CHECK_EQ(std::string(spot_short_for_interact_point(native.bytes[2])),
                "Gramophone");
    DG_CHECK_EQ(std::string(spot_short_for_interact_point(native.bytes[3])),
                "Armor");
}

int main() { return run_gameplay_test_suite("p16 agent-39 level data"); }

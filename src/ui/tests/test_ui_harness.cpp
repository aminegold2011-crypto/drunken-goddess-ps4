// Host tests for the p69 real-asset UI screen harness:
//   * asset-mode RenderSink RGBA texture support + bilinear sampling
//   * UiAssetLibrary manifest resolution and decode/sha256 verification errors
//   * UiFontLibrary manifest resolution (FName/Typeface/language stacks)
//   * deterministic harness presets, PNG/PPM output and screen-tree JSON
//   * strict asset-mode rendering: no placeholder blocks, no 5x7 bitmap fallback
//
// Tests that need the locally extracted original textures/fonts (not committed)
// check for the cache roots and print a skip note when they are absent, so the
// suite stays runnable on clean CI hosts. Manifest/resolution, failure-path and
// sink tests always run.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <limits>
#include <string>
#include <vector>

#include "test_framework.h"
#include "ui/png_writer.h"
#include "ui/runtime/ui_assets.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_fonts.h"
#include "ui/runtime/ui_harness.h"
#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_sha256.h"
#include "ui/software_quad_sink.h"

using namespace dg::ui;

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

std::string scratch_dir(const std::string& name)
{
    std::filesystem::path base;
    if (!testfw::out_dir().empty()) {
        base = std::filesystem::path(testfw::out_dir());
    } else {
        base = std::filesystem::temp_directory_path() / "dg_ui_harness_tests";
    }
    base /= name;
    std::error_code ec;
    std::filesystem::remove_all(base, ec);
    std::filesystem::create_directories(base, ec);
    return base.string();
}

void write_text_file(const std::string& path, const std::string& text)
{
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    CHECK(out.good());
    out.write(text.data(), static_cast<std::streamsize>(text.size()));
    CHECK(out.good());
}

bool parse_or_fail(const std::string& json, JsonValue* out, const char* what)
{
    std::string err;
    const bool ok = parse_json(json, out, &err);
    CHECK_MSG(ok, std::string(what) + ": " + err);
    return ok;
}

const JsonValue* find_array_entry(const JsonValue& array, const std::string& key,
                                  const std::string& value)
{
    for (const JsonValue& item : array.array_items) {
        if (item.is_object() && item.get_string(key) == value) {
            return &item;
        }
    }
    return nullptr;
}

struct HarnessFixture {
    WidgetCatalog catalog;
    UiAssetLibrary assets;
    UiFontLibrary fonts;
    bool catalog_ok = false;
    bool assets_ok = false;
    bool fonts_ok = false;
    std::string error;

    HarnessFixture()
    {
        catalog_ok = catalog.load_repo(DG_UI_REPO_ROOT, &error);
        assets_ok = assets.load_repo_manifest(DG_UI_REPO_ROOT, &error);
        fonts_ok = fonts.load_repo_manifest(DG_UI_REPO_ROOT, &error);
    }

    HarnessRunContext context(int w = 960, int h = 540, const std::string& format = "png")
    {
        HarnessRunContext ctx;
        ctx.catalog = &catalog;
        ctx.assets = &assets;
        ctx.fonts = &fonts;
        ctx.viewport_w = w;
        ctx.viewport_h = h;
        ctx.language = "en";
        ctx.format = format;
        return ctx;
    }
};

bool texture_cache_present(const UiAssetLibrary& assets)
{
    const TextureAssetInfo* info = assets.find_runtime_path(
        "textures/ui/daialogue/bacchus_gui_16_title_psd/"
        "bacchus_gui_16_title_newgame_button_normal");
    if (!info || info->source_converted_filename.empty()) {
        return false;
    }
    return std::filesystem::exists(std::filesystem::path(assets.texture_root()) /
                                   info->source_converted_filename);
}

bool font_cache_present(const UiFontLibrary& fonts)
{
    const FontFaceInfo* face = fonts.find_face("oswald_medium");
    if (!face || face->source_payload.empty()) {
        return false;
    }
    return std::filesystem::exists(std::filesystem::path(fonts.font_root()) /
                                   face->source_payload);
}

bool real_asset_cache_present(const HarnessFixture& fx)
{
    return texture_cache_present(fx.assets) && font_cache_present(fx.fonts);
}

uint32_t read_u32_be(const std::vector<uint8_t>& data, std::size_t offset)
{
    CHECK_LE(offset + 4, data.size());
    return (static_cast<uint32_t>(data[offset]) << 24) |
           (static_cast<uint32_t>(data[offset + 1]) << 16) |
           (static_cast<uint32_t>(data[offset + 2]) << 8) |
           static_cast<uint32_t>(data[offset + 3]);
}

// Validates the complete PNG container: 8-byte signature, IHDR first with the
// expected dimensions/format, at least one IDAT, IEND last with zero length,
// and the CRC-32 of every chunk matches its stored CRC.
void check_png_container(const std::vector<uint8_t>& png, uint32_t width, uint32_t height)
{
    static const uint8_t sig[8] = {0x89, 'P', 'N', 'G', 0x0D, 0x0A, 0x1A, 0x0A};
    CHECK_GE(png.size(), static_cast<std::size_t>(8 + 25 + 12));
    CHECK(std::memcmp(png.data(), sig, 8) == 0);
    std::size_t offset = 8;
    int chunks = 0;
    int idats = 0;
    bool saw_ihdr = false;
    bool saw_iend = false;
    while (offset + 12 <= png.size()) {
        const uint32_t len = read_u32_be(png, offset);
        CHECK_LE(offset + 12 + static_cast<std::size_t>(len), png.size());
        const std::string type(reinterpret_cast<const char*>(png.data() + offset + 4), 4);
        const uint32_t stored_crc = read_u32_be(png, offset + 8 + len);
        const uint32_t actual_crc = png_crc32(png.data() + offset + 4, 4u + len);
        CHECK_EQ(stored_crc, actual_crc);
        if (chunks == 0) {
            CHECK_EQ(type, std::string("IHDR"));
            CHECK_EQ(len, 13u);
            CHECK_EQ(read_u32_be(png, offset + 8), width);
            CHECK_EQ(read_u32_be(png, offset + 12), height);
            CHECK_EQ(png[offset + 16], static_cast<uint8_t>(8));  // bit depth
            CHECK_EQ(png[offset + 17], static_cast<uint8_t>(6));  // RGBA
            CHECK_EQ(png[offset + 18], static_cast<uint8_t>(0));  // deflate
            CHECK_EQ(png[offset + 19], static_cast<uint8_t>(0));  // adaptive filters
            CHECK_EQ(png[offset + 20], static_cast<uint8_t>(0));  // no interlace
            saw_ihdr = true;
        } else if (type == "IDAT") {
            ++idats;
        } else if (type == "IEND") {
            CHECK_EQ(len, 0u);
            saw_iend = true;
            offset += 12;
            break;
        }
        ++chunks;
        offset += 12u + len;
    }
    CHECK(saw_ihdr);
    CHECK_GE(idats, 1);
    CHECK(saw_iend);
    CHECK_EQ(offset, png.size());  // no trailing bytes
}

}  // namespace

// ---------------------------------------------------------------------------
// Presets
// ---------------------------------------------------------------------------

TEST_CASE("p69 harness presets cover the eight listed screens deterministically")
{
    const std::vector<HarnessScreenSpec>& specs = harness_screen_specs();
    CHECK_EQ(specs.size(), static_cast<std::size_t>(8));
    const char* expected_ids[8] = {"title",    "menus",  "settings", "pause",
                                   "bar_hud",  "search", "result",   "language_select"};
    const char* expected_primary[8] = {"WB_Title", "WB_GameMenu", "WB_Setting",
                                       "WB_GameMenu", "WB_MainGame", "WB_SearchMode",
                                       "WB_SoulResult", "WB_LanguageSelect"};
    std::size_t total_frames = 0;
    for (std::size_t i = 0; i < 8; ++i) {
        const HarnessScreenSpec& s = specs[i];
        CHECK_EQ(s.id, std::string(expected_ids[i]));
        CHECK(!s.title.empty());
        CHECK(!s.source_group.empty());
        CHECK(!s.frames.empty());
        CHECK_EQ(s.frames[0].frame_id, s.id);
        CHECK_EQ(s.frames[0].frame_role, std::string("primary"));
        CHECK_EQ(s.frames[0].layout_asset, std::string(expected_primary[i]));
        CHECK(find_harness_screen(s.id) == &s);
        for (const HarnessFrameSpec& f : s.frames) {
            CHECK(!f.frame_id.empty());
            CHECK(!f.layout_asset.empty());
            CHECK(f.frame_role == "primary" || f.frame_role == "component");
            CHECK_EQ(f.frame_role == "primary", f.frame_id == s.id);
            bool has_static_pose_gap = false;
            for (const ScreenTreeNote& g : f.gaps) {
                CHECK(!g.code.empty());
                CHECK(!g.detail.empty());
                if (g.code == "umg_animations_static_pose") {
                    has_static_pose_gap = true;
                }
            }
            CHECK_MSG(has_static_pose_gap, f.frame_id);
            ++total_frames;
        }
    }
    CHECK_EQ(total_frames, static_cast<std::size_t>(44));
    // Every frame id is unique across all screens.
    for (const HarnessScreenSpec& sa : specs) {
        for (const HarnessFrameSpec& a : sa.frames) {
            int matches = 0;
            for (const HarnessScreenSpec& sb : specs) {
                for (const HarnessFrameSpec& b : sb.frames) {
                    if (a.frame_id == b.frame_id) {
                        ++matches;
                    }
                }
            }
            CHECK_EQ(matches, 1);
        }
    }
    CHECK(find_harness_screen("no_such_screen") == nullptr);
    // Documented overrides exist for the cooked-pose screens.
    const HarnessScreenSpec* title = find_harness_screen("title");
    CHECK(title != nullptr);
    CHECK_GE(title->frames[0].visibility_overrides.size(), static_cast<std::size_t>(2));
    CHECK_EQ(title->frames[0].visibility_overrides[0].path,
             std::string("Root/VerticalBox_1/Overlay_Issue"));
    CHECK_EQ(title->frames[0].visibility_overrides[1].path,
             std::string("Root/Box_StreamGuide"));
    const HarnessScreenSpec* search = find_harness_screen("search");
    CHECK(search != nullptr);
    CHECK_EQ(search->frames[0].composed_children.size(), static_cast<std::size_t>(2));
    const HarnessScreenSpec* hud = find_harness_screen("bar_hud");
    CHECK(hud != nullptr);
    CHECK_EQ(hud->frames[0].composed_children.size(), static_cast<std::size_t>(1));
    CHECK_EQ(hud->frames[0].composed_children[0].asset_name, std::string("WB_MainGame_Board"));
    CHECK_EQ(std::string(harness_visibility_name(Visibility::HitTestInvisible)),
             std::string("HitTestInvisible"));
    CHECK_EQ(std::string(harness_visibility_name(Visibility::Collapsed)),
             std::string("Collapsed"));
}

TEST_CASE("p69 screen tree number formatting is deterministic and trimmed")
{
    CHECK_EQ(format_tree_number(0.0), std::string("0"));
    CHECK_EQ(format_tree_number(-0.0001), std::string("0"));
    CHECK_EQ(format_tree_number(1.5), std::string("1.5"));
    CHECK_EQ(format_tree_number(1.23456), std::string("1.235"));
    CHECK_EQ(format_tree_number(-12.0), std::string("-12"));
    CHECK_EQ(format_tree_number(960.0), std::string("960"));
    // Non-finite values never leak "nan"/"inf" into the JSON.
    const double nan_v = std::numeric_limits<double>::quiet_NaN();
    const double inf_v = std::numeric_limits<double>::infinity();
    CHECK_EQ(format_tree_number(nan_v), std::string("0"));
    CHECK_EQ(format_tree_number(inf_v), std::string("0"));
}

// ---------------------------------------------------------------------------
// UiAssetLibrary
// ---------------------------------------------------------------------------

TEST_CASE("p69 asset library loads texture manifest and resolves brush classes")
{
    UiAssetLibrary assets;
    std::string err;
    CHECK_MSG(assets.load_repo_manifest(DG_UI_REPO_ROOT, &err), err);
    CHECK_EQ(assets.manifest_texture_count(), static_cast<std::size_t>(93));
    CHECK(assets.warnings().empty());
    CHECK_EQ(assets.assets().size(), static_cast<std::size_t>(93));
    // Sorted deterministic order + manifest integrity on every record.
    std::string prev;
    std::size_t direct = 0;
    std::size_t array_layers = 0;
    std::size_t paper_sprites = 0;
    for (const TextureAssetInfo& a : assets.assets()) {
        CHECK(!a.runtime_path.empty());
        CHECK(a.runtime_path > prev);
        prev = a.runtime_path;
        CHECK(!a.ue_path.empty());
        CHECK(!a.source_converted_filename.empty());
        CHECK_EQ(a.sha256.size(), static_cast<std::size_t>(64));
        CHECK_GT(a.width, 0u);
        CHECK_GT(a.height, 0u);
        CHECK_GT(a.converted_bytes, 0u);
        if (a.role == "direct") {
            ++direct;
        } else if (a.role == "texture_array_layer") {
            ++array_layers;
        } else if (a.role == "paper_sprite_texture") {
            ++paper_sprites;
        }
    }
    CHECK_EQ(direct, static_cast<std::size_t>(81));
    CHECK_EQ(array_layers, static_cast<std::size_t>(11));
    CHECK_EQ(paper_sprites, static_cast<std::size_t>(1));
    CHECK(assets.find_runtime_path("textures/does/not/exist") == nullptr);

    CHECK_EQ(UiAssetLibrary::normalize_ue_path("\\Game\\Dir\\T_A.T_A"),
             std::string("/Game/Dir/T_A"));
    CHECK_EQ(UiAssetLibrary::normalize_ue_path(" /Game/Dir/T_A.T_A "),
             std::string("/Game/Dir/T_A"));
    CHECK_EQ(UiAssetLibrary::normalize_ue_path("/Game/Dir/NoSuffix"),
             std::string("/Game/Dir/NoSuffix"));

    // Direct Texture2D resolves by UE path (with or without the .Object suffix).
    const TextureAssetInfo* ghost = assets.find_runtime_path(
        "textures/ui/art/character/ghost/texture_menu/t_ghost_a_menu/t_ghost_a_menu_0001");
    CHECK(ghost != nullptr);
    AssetResolution r = assets.resolve_resource(
        "Texture2D", ghost->name,
        "/Game/Bacchus/Art/Character/Ghost/Texture_Menu/T_GHOST_A_Menu/T_GHOST_A_Menu_0001."
        "T_GHOST_A_Menu_0001");
    CHECK(r.kind == AssetResolutionKind::Texture);
    CHECK_EQ(r.resolution, std::string("texture2d_direct"));
    CHECK(r.asset == ghost);
    CHECK_EQ(r.runtime_path, ghost->runtime_path);
    Brush brush;
    brush.has_resource = true;
    brush.resource_class = "Texture2D";
    brush.resource_name = ghost->name;
    brush.resource_path = ghost->ue_path + "." + ghost->name;
    AssetResolution rb = assets.resolve(brush);
    CHECK(rb.kind == AssetResolutionKind::Texture);
    CHECK(rb.asset == ghost);

    // PaperSprite resolves via its related Texture2D (recorded approximation).
    r = assets.resolve_resource(
        "PaperSprite", "T_GLASS_A_TYPEA_LOOP_0001_Sprite",
        "/Game/Bacchus/Art/Prop/Glass/Texture/T_GLASS_A_TYPEA_LOOP/"
        "T_GLASS_A_TYPEA_LOOP_0001_Sprite.T_GLASS_A_TYPEA_LOOP_0001_Sprite");
    CHECK(r.kind == AssetResolutionKind::Texture);
    CHECK_EQ(r.resolution, std::string("paper_sprite_related_texture"));
    CHECK_EQ(r.runtime_path,
             std::string("textures/ui/art/prop/glass/texture/t_glass_a_typea_loop/"
                         "t_glass_a_typea_loop_0001"));

    // Unconverted resource classes are reported with stable residual-gap codes.
    r = assets.resolve_resource("Material", "M_EventScript",
                                "/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript");
    CHECK(r.kind == AssetResolutionKind::Unsupported);
    CHECK_EQ(r.reason, std::string("material_not_converted"));
    CHECK_EQ(r.resolution, std::string("unsupported:Material"));
    r = assets.resolve_resource(
        "MaterialInstanceConstant", "MI_Boot_Fam_ChromaKey",
        "/Game/Bacchus/Art/UI/Boot/MI_Boot_Fam_ChromaKey.MI_Boot_Fam_ChromaKey");
    CHECK(r.kind == AssetResolutionKind::Unsupported);
    CHECK_EQ(r.reason, std::string("material_instance_not_converted"));
    CHECK_EQ(r.resolution, std::string("unsupported:MaterialInstanceConstant"));
    r = assets.resolve_resource("PaperSprite", "T_Missing_Sprite", "/Game/NoSuch/Sprite");
    CHECK(r.kind == AssetResolutionKind::Unsupported);
    CHECK_EQ(r.reason, std::string("paper_sprite_unresolved"));
    r = assets.resolve_resource("NiagaraSystem", "NS_NoSuch", "/Game/NoSuch/NS_NoSuch");
    CHECK(r.kind == AssetResolutionKind::Unsupported);
    CHECK_EQ(r.reason, std::string("unsupported_resource_class"));

    // Unknown Texture2D is an error path, never silently substituted.
    r = assets.resolve_resource("Texture2D", "T_Missing", "/Game/NoSuch/T_Missing.T_Missing");
    CHECK(r.kind == AssetResolutionKind::Unsupported);
    CHECK_EQ(r.resolution, std::string("unresolved_texture2d"));
    CHECK_EQ(r.reason, std::string("texture_not_in_manifest"));
    CHECK(!r.error.empty());
    CHECK(assets.resolve(Brush{}).kind == AssetResolutionKind::None);
}

TEST_CASE("p69 asset library verifies texture sha256 and missing files")
{
    const std::string root = scratch_dir("asset_errors");
    const std::string tex_root = root + "/textures";
    std::error_code ec;
    std::filesystem::create_directories(tex_root, ec);
    write_text_file(tex_root + "/fake.png", "notpng");
    const std::string manifest_path = root + "/manifest.json";
    write_text_file(
        manifest_path,
        "{\"assets\":{\"textures\":{"
        "\"textures/test/fake\":{\"runtime_path\":\"textures/test/fake\","
        "\"ue_path\":\"/Game/Test/T_Fake.T_Fake\",\"name\":\"T_Fake\",\"class\":\"Texture2D\","
        "\"role\":\"direct\",\"sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\","
        "\"width\":1,\"height\":1,\"converted_bytes\":6,\"source_converted_filename\":\"fake.png\"},"
        "\"textures/test/missing\":{\"runtime_path\":\"textures/test/missing\","
        "\"ue_path\":\"/Game/Test/T_Missing.T_Missing\",\"name\":\"T_Missing\",\"class\":\"Texture2D\","
        "\"role\":\"direct\",\"sha256\":\"1111111111111111111111111111111111111111111111111111111111111111\","
        "\"width\":1,\"height\":1,\"converted_bytes\":6,\"source_converted_filename\":\"missing.png\"}"
        "}}}");
    UiAssetLibrary assets;
    std::string err;
    CHECK_MSG(assets.load_manifest_file(manifest_path, &err), err);
    CHECK_EQ(assets.manifest_texture_count(), static_cast<std::size_t>(2));
    assets.set_texture_root(tex_root);
    const TextureAssetInfo* fake = assets.find_runtime_path("textures/test/fake");
    CHECK(fake != nullptr);
    const DecodedTexture* dec = assets.load_texture(*fake, &err);
    CHECK(dec == nullptr);
    CHECK(err.find("sha256 mismatch") != std::string::npos);
    // Failed decode is cached and returns the same error deterministically.
    err.clear();
    CHECK(assets.load_texture(*fake, &err) == nullptr);
    CHECK(err.find("sha256 mismatch") != std::string::npos);
    const TextureAssetInfo* missing = assets.find_runtime_path("textures/test/missing");
    CHECK(missing != nullptr);
    err.clear();
    CHECK(assets.load_texture(*missing, &err) == nullptr);
    CHECK(err.find("missing/unreadable") != std::string::npos);
    CHECK(assets.load_texture_by_runtime_path("textures/test/nope", &err) == nullptr);
    // Missing manifest file is reported through the error pointer.
    UiAssetLibrary bad;
    err.clear();
    CHECK(!bad.load_manifest_file(root + "/no_such_manifest.json", &err));
    CHECK(!err.empty());
}

// ---------------------------------------------------------------------------
// UiFontLibrary
// ---------------------------------------------------------------------------

TEST_CASE("p69 font library resolves FName typeface and language stacks")
{
    UiFontLibrary fonts;
    std::string err;
    CHECK_MSG(fonts.load_repo_manifest(DG_UI_REPO_ROOT, &err), err);
    CHECK_EQ(fonts.face_count(), static_cast<std::size_t>(17));
    CHECK_EQ(fonts.role_count(), static_cast<std::size_t>(5));
    CHECK_EQ(fonts.wrapper_count(), static_cast<std::size_t>(17));
    CHECK_EQ(fonts.language_count(), static_cast<std::size_t>(15));
    CHECK(fonts.faces_sorted().size() == 17);
    CHECK(fonts.find_face("oswald_medium") != nullptr);
    CHECK(fonts.find_face("no_such_face") == nullptr);
    CHECK(fonts.find_role("main") != nullptr);
    CHECK(fonts.find_role("heading") != nullptr);

    // Composite role (Font_Main), English culture stack.
    FontResolution res = fonts.describe("Font_Main", "Default", "en");
    CHECK_EQ(res.resolved_kind, std::string("composite"));
    CHECK_EQ(res.resolved_role, std::string("main"));
    CHECK_EQ(res.stack_key, std::string("en"));
    CHECK(!res.language_mapped_to_default);
    CHECK(!res.unknown_font_fallback);
    CHECK(!res.typeface_reordered);
    CHECK(res.error.empty());
    CHECK_GE(res.slots.size(), static_cast<std::size_t>(1));
    CHECK_EQ(res.slots[0].face_id, std::string("oswald_medium"));
    CHECK_EQ(res.stack_id, std::string("role:main:en"));

    // Empty FName resolves to the main role as well.
    res = fonts.describe("", "Default", "en");
    CHECK_EQ(res.resolved_kind, std::string("composite"));
    CHECK_EQ(res.stack_id, std::string("role:main:en"));

    // Heading role with a named fallback typeface override moves it to front.
    res = fonts.describe("Font_Heading", "SC", "en");
    CHECK_EQ(res.resolved_role, std::string("heading"));
    CHECK(res.typeface_reordered);
    CHECK(!res.slots.empty());
    CHECK_EQ(res.slots[0].face_id, std::string("noto_serif_sc_black"));
    CHECK_EQ(res.slots[0].origin, std::string("typeface_override"));
    CHECK_EQ(res.stack_id, std::string("role:heading:en:tf=SC"));

    // Language stack selection (ja) on Font_Main.
    res = fonts.describe("Font_Main", "Default", "ja");
    CHECK_EQ(res.stack_key, std::string("ja"));
    CHECK_EQ(res.stack_id, std::string("role:main:ja"));
    CHECK(!res.language_mapped_to_default);
    CHECK_GE(res.slots.size(), static_cast<std::size_t>(2));
    CHECK_EQ(res.slots[1].face_id, std::string("shippori_antique_b1_regular"));

    // Wrapper FName -> single wrapper face stack.
    res = fonts.describe("Amarante-Regular_Font", "", "en");
    CHECK_EQ(res.resolved_kind, std::string("wrapper"));
    CHECK_EQ(res.resolved_role, std::string("Amarante-Regular_Font"));
    CHECK_EQ(res.stack_id, std::string("wrapper:Amarante-Regular_Font"));
    CHECK_EQ(res.slots.size(), static_cast<std::size_t>(1));
    CHECK_EQ(res.slots[0].face_id, std::string("amarante_regular"));

    // Role name as FName resolves to the role's wrapper face.
    res = fonts.describe("prompt", "", "en");
    CHECK_EQ(res.resolved_kind, std::string("wrapper"));
    CHECK_EQ(res.stack_id, std::string("wrapper:promptfont_Font"));

    // Unknown FName and unknown language fall back explicitly and flag it.
    res = fonts.describe("NoSuchFont_Font", "", "en");
    CHECK(res.unknown_font_fallback);
    CHECK_EQ(res.resolved_kind, std::string("composite"));
    CHECK_EQ(res.resolved_role, std::string("main"));
    CHECK(!res.slots.empty());
    CHECK_EQ(res.stack_id, std::string("role:main:en:fallback"));
    res = fonts.describe("Font_Main", "Default", "zz-unknown");
    CHECK_EQ(res.stack_key, std::string("default"));
    CHECK(res.language_mapped_to_default);

    // Loading bytes is optional: only when the extracted cache is present.
    if (!font_cache_present(fonts)) {
        std::printf("         [note] extracted font cache absent; skipping font byte verification\n");
        return;
    }
    std::string acquire_err;
    FontStackInstance* inst = fonts.acquire("Font_Main", "Default", "en", &acquire_err);
    CHECK(inst != nullptr);
    CHECK_MSG(acquire_err.empty(), acquire_err);
    CHECK_GE(inst->face_ids.size(), static_cast<std::size_t>(1));
    CHECK_EQ(inst->face_ids[0], std::string("oswald_medium"));
    CHECK_GE(fonts.verified_face_count(), static_cast<std::size_t>(1));
    const LoadedFace* lf = fonts.loaded_face("oswald_medium");
    CHECK(lf != nullptr);
    CHECK(lf->loaded);
    CHECK(lf->hash_verified);
    CHECK_EQ(lf->bytes_actual, lf->bytes_manifest);
    CHECK_EQ(lf->sha256_actual, lf->sha256_manifest);
    CHECK(lf->face != nullptr);
    // Cached acquire returns the same stack instance with at least one face.
    FontStackInstance* inst2 = fonts.acquire("Font_Main", "Default", "en", &acquire_err);
    CHECK(inst2 == inst);
    CHECK_GE(inst->stack.size(), static_cast<std::size_t>(1));
    // Missing font root is reported as an error, never as a fallback face.
    UiFontLibrary missing;
    CHECK_MSG(missing.load_repo_manifest(DG_UI_REPO_ROOT, &err), err);
    missing.set_font_root(scratch_dir("no_fonts"));
    std::string missing_err;
    CHECK(missing.acquire("Font_Main", "Default", "en", &missing_err) != nullptr);
    CHECK(!missing_err.empty());
    CHECK_EQ(missing.verified_face_count(), static_cast<std::size_t>(0));
}

// ---------------------------------------------------------------------------
// SoftwareQuadSink RGBA path
// ---------------------------------------------------------------------------

TEST_CASE("p69 software quad sink uploads and bilinearly samples RGBA textures")
{
    SoftwareQuadSink sink(4, 2, 0x000000FFu);
    CHECK_EQ(sink.live_textures(), 0u);
    CHECK_EQ(sink.draw_calls(), 0u);

    const uint8_t rgba[2 * 1 * 4] = {
        255, 0, 0, 255,  // left texel: opaque red
        0, 0, 255, 255,  // right texel: opaque blue
    };
    const TextureId tex = sink.create_rgba_texture(2, 1, rgba);
    CHECK_NE(tex, kInvalidTexture);
    CHECK_EQ(sink.live_textures(), 1u);
    CHECK(sink.create_rgba_texture(0, 1, rgba) == kInvalidTexture);
    CHECK(sink.create_rgba_texture(1, 1, nullptr) == kInvalidTexture);

    TextQuad quad;
    quad.x = 0.0f;
    quad.y = 0.0f;
    quad.w = 4.0f;
    quad.h = 2.0f;
    quad.u0 = 0.0f;
    quad.v0 = 0.0f;
    quad.u1 = 1.0f;
    quad.v1 = 1.0f;
    quad.rgba = 0xFFFFFFFFu;
    quad.texture = tex;
    quad.rgba_texture = true;
    sink.draw_textured_quad(quad);
    CHECK_EQ(sink.draw_calls(), 1u);

    const std::vector<uint8_t>& px = sink.pixels();
    CHECK_EQ(px.size(), static_cast<std::size_t>(4 * 2 * 4));
    const auto at = [&](int x, int y, int c) -> int {
        return px[(static_cast<std::size_t>(y) * 4u + static_cast<std::size_t>(x)) * 4u +
                  static_cast<std::size_t>(c)];
    };
    // px0 center u=0.125 clamps to left texel; px3 clamps to right texel.
    CHECK_NEAR(at(0, 0, 0), 255, 1);
    CHECK_NEAR(at(0, 0, 2), 0, 1);
    CHECK_NEAR(at(3, 0, 0), 0, 1);
    CHECK_NEAR(at(3, 0, 2), 255, 1);
    // px1 center u=0.375 blends 75% red + 25% blue; px2 blends 25% / 75%.
    CHECK_NEAR(at(1, 0, 0), 191, 1);
    CHECK_NEAR(at(1, 0, 2), 64, 1);
    CHECK_NEAR(at(2, 0, 0), 64, 1);
    CHECK_NEAR(at(2, 0, 2), 191, 1);
    CHECK_EQ(at(0, 1, 3), 255);

    // update_rgba_texture replaces the texels (green/white 2x1).
    const uint8_t rgba2[2 * 1 * 4] = {0, 255, 0, 255, 255, 255, 255, 255};
    const TextureId tex2 = sink.create_rgba_texture(2, 1, rgba2);
    CHECK_NE(tex2, kInvalidTexture);
    sink.update_rgba_texture(tex, 2, 1, rgba2);
    sink.clear(0x000000FFu);
    quad.texture = tex;
    sink.draw_textured_quad(quad);
    CHECK_NEAR(at(0, 0, 1), 255, 1);
    CHECK_NEAR(at(0, 0, 0), 0, 1);
    CHECK_NEAR(at(1, 0, 0), 64, 1);
    CHECK_NEAR(at(1, 0, 1), 255, 1);
    sink.update_rgba_texture(kInvalidTexture, 2, 1, rgba2);  // ignored harmlessly

    sink.destroy_texture(tex);
    sink.destroy_texture(tex2);
    CHECK_EQ(sink.live_textures(), 0u);
    CHECK_EQ(sink.width(), 4u);
    CHECK_EQ(sink.height(), 2u);
}

// ---------------------------------------------------------------------------
// PNG encoder
// ---------------------------------------------------------------------------

TEST_CASE("p69 png writer encodes deterministic valid RGBA frames")
{
    const uint32_t w = 3;
    const uint32_t h = 2;
    std::vector<uint8_t> rgba(w * h * 4u);
    for (uint32_t i = 0; i < w * h; ++i) {
        rgba[i * 4u + 0u] = static_cast<uint8_t>(i * 40u);
        rgba[i * 4u + 1u] = static_cast<uint8_t>(255u - i * 30u);
        rgba[i * 4u + 2u] = static_cast<uint8_t>((i * 77u) & 0xFFu);
        rgba[i * 4u + 3u] = 255u;
    }
    std::vector<uint8_t> png1;
    std::vector<uint8_t> png2;
    std::string err;
    CHECK_MSG(encode_png_rgba(rgba.data(), w, h, &png1, &err), err);
    CHECK_MSG(encode_png_rgba(rgba.data(), w, h, &png2, &err), err);
    CHECK(png1 == png2);
    check_png_container(png1, w, h);
    CHECK(encode_png_rgba(png1.data(), w, h, &png2, &err));  // different content differs
    CHECK(png1 != png2);
    CHECK(!encode_png_rgba(nullptr, w, h, &png1, &err));
    CHECK(!encode_png_rgba(rgba.data(), 0, h, &png1, &err));
    // Round-trip through the file writer.
    const std::string out_dir = scratch_dir("png_out");
    const std::string out_path = out_dir + "/frame.png";
    CHECK_MSG(write_png_rgba(out_path, rgba.data(), w, h), err);
    std::ifstream in(out_path, std::ios::binary);
    CHECK(in.good());
    const std::vector<uint8_t> from_file((std::istreambuf_iterator<char>(in)),
                                         std::istreambuf_iterator<char>());
    CHECK(from_file == png1);
    // The encoded stream decodes back to the exact input pixels through the
    // independent stb_image decoder used by UiAssetLibrary (sha256-pinned).
    const std::string manifest_path = out_dir + "/manifest.json";
    write_text_file(manifest_path,
                    "{\"assets\":{\"textures\":{\"textures/test/frame\":{"
                    "\"runtime_path\":\"textures/test/frame\","
                    "\"ue_path\":\"/Game/Test/T_Frame.T_Frame\",\"name\":\"T_Frame\","
                    "\"class\":\"Texture2D\",\"role\":\"direct\",\"width\":3,\"height\":2,"
                    "\"converted_bytes\":28,\"source_converted_filename\":\"frame.png\","
                    "\"sha256\":\"" + sha256_hex(png1) + "\"}}}}");
    UiAssetLibrary lib;
    CHECK_MSG(lib.load_manifest_file(manifest_path, &err), err);
    lib.set_texture_root(out_dir);
    const DecodedTexture* dec = lib.load_texture_by_runtime_path("textures/test/frame", &err);
    CHECK_MSG(dec != nullptr, err);
    CHECK(dec->hash_verified);
    CHECK_EQ(dec->width, 3u);
    CHECK_EQ(dec->height, 2u);
    CHECK(dec->rgba == rgba);
    // Known check values for the CRC-32 / Adler-32 helpers.
    const uint8_t check[9] = {'1', '2', '3', '4', '5', '6', '7', '8', '9'};
    CHECK_EQ(png_crc32(check, 9), 0xCBF43926u);
    CHECK_EQ(png_adler32(check, 9), 0x091E01DEu);
}

// ---------------------------------------------------------------------------
// Harness rendering pipeline (full real-asset checks need the local cache)
// ---------------------------------------------------------------------------

TEST_CASE("p69 harness renders title with real assets PNG and screen-tree JSON")
{
    HarnessFixture fx;
    CHECK_MSG(fx.catalog_ok, fx.error);
    CHECK_MSG(fx.assets_ok, fx.error);
    CHECK_MSG(fx.fonts_ok, fx.error);
    if (!real_asset_cache_present(fx)) {
        std::printf("         [note] extracted texture/font cache absent; skipping real-asset render\n");
        return;
    }
    const HarnessScreenSpec* title = find_harness_screen("title");
    CHECK(title != nullptr);
    const HarnessFrameSpec& frame = title->frames[0];
    HarnessRunContext ctx = fx.context(960, 540, "png");

    HarnessFrameResult a;
    CHECK_MSG(run_harness_frame(*title, frame, ctx, &a), a.error);
    CHECK(a.ok);
    CHECK_MSG(a.pass(), a.error);
    CHECK_EQ(a.error_issues, 0);
    CHECK_EQ(a.unsupported_issues, 1);
    CHECK_EQ(a.approximation_issues, 0);
    CHECK_EQ(a.stats.placeholder_quads, 0u);
    CHECK_EQ(a.stats.bitmap_fallback_glyphs, 0u);
    CHECK_EQ(a.stats.missing_glyph_count, 0u);
    CHECK_EQ(a.stats.missing_texture_quads, 0u);
    CHECK_EQ(a.stats.font_errors, 0u);
    CHECK_GT(a.stats.textured_quads, 0u);
    CHECK_GT(a.stats.text_blocks, 0u);
    CHECK_GT(a.stats.text_quads, 0u);
    CHECK_GT(a.stats.unsupported_brush_quads, 0u);  // M_EventScript left undrawn
    CHECK_GT(a.draw_calls, 0u);
    CHECK_NE(a.fnv1a64, 0u);
    CHECK_EQ(a.frame_file, std::string("title.png"));
    CHECK_EQ(a.format, std::string("png"));
    CHECK_EQ(a.frame_role, std::string("primary"));
    CHECK_EQ(a.layout_asset, std::string("WB_Title"));
    CHECK_EQ(a.width, 960);
    CHECK_EQ(a.height, 540);
    CHECK_EQ(a.rgba.size(), static_cast<std::size_t>(960 * 540 * 4));
    // Frame is not blank: multiple colours appear in the framebuffer.
    uint32_t first = 0;
    std::memcpy(&first, a.rgba.data(), 4);
    std::size_t differing = 0;
    for (std::size_t i = 0; i + 4 <= a.rgba.size(); i += 4 * 997) {
        uint32_t v = 0;
        std::memcpy(&v, a.rgba.data() + i, 4);
        if (v != first) {
            ++differing;
        }
    }
    CHECK_GT(differing, static_cast<std::size_t>(0));

    // Deterministic PNG container with valid CRCs, dimensions and IEND.
    check_png_container(a.encoded_frame, 960, 540);

    // Screen-tree JSON parses and records real asset provenance + issues.
    JsonValue tree;
    parse_or_fail(a.tree_json, &tree, "title tree json");
    CHECK_EQ(tree.get_string("schema"), std::string("dgps4.host_ui_harness.screen_tree/1"));
    const JsonValue* harness = tree.find("harness");
    CHECK(harness != nullptr);
    CHECK_EQ(harness->get_string("task"), std::string("p69"));
    const JsonValue* screen = tree.find("screen");
    CHECK(screen != nullptr);
    CHECK_EQ(screen->get_string("id"), std::string("title"));
    CHECK_EQ(screen->get_string("frame_id"), std::string("title"));
    CHECK_EQ(screen->get_string("layout_asset"), std::string("WB_Title"));
    CHECK_EQ(screen->get_string("language"), std::string("en"));
    CHECK_EQ(screen->get_string("frame_role"), std::string("primary"));
    const JsonValue* composed = screen->find("composed_assets");
    CHECK(composed != nullptr && composed->is_array() && composed->array_items.empty());
    const JsonValue* screen_notes = screen->find("notes");
    CHECK(screen_notes != nullptr && screen_notes->is_array());
    CHECK_GE(screen_notes->array_items.size(), static_cast<std::size_t>(1));
    const JsonValue* gaps = screen->find("residual_gaps");
    CHECK(gaps != nullptr && gaps->is_array());
    CHECK_GE(gaps->array_items.size(), static_cast<std::size_t>(3));
    const JsonValue* state = tree.find("state");
    CHECK(state != nullptr);
    const JsonValue* overrides = state->find("applied_overrides");
    CHECK(overrides != nullptr && overrides->is_array());
    CHECK_EQ(overrides->array_items.size(), static_cast<std::size_t>(2));
    CHECK(overrides->array_items[0].string_value.find("Overlay_Issue=Collapsed") !=
          std::string::npos);
    CHECK(overrides->array_items[1].string_value.find("Box_StreamGuide=Collapsed") !=
          std::string::npos);

    const JsonValue* frame_json = tree.find("frame");
    CHECK(frame_json != nullptr);
    CHECK_EQ(frame_json->get_string("file"), std::string("title.png"));
    CHECK_EQ(frame_json->get_string("format"), std::string("png"));
    CHECK_EQ(frame_json->get_int("width"), 960);
    CHECK_EQ(frame_json->get_int("height"), 540);
    CHECK_EQ(frame_json->get_int("bytes"), static_cast<int>(a.encoded_frame.size()));
    CHECK_EQ(frame_json->get_string("fnv1a64").size(), static_cast<std::size_t>(18));
    CHECK_GT(frame_json->get_int("draw_calls"), 0);

    const JsonValue* textures_used = tree.find("textures_used");
    CHECK(textures_used != nullptr && textures_used->is_array());
    CHECK_GE(textures_used->array_items.size(), static_cast<std::size_t>(5));
    for (const JsonValue& t : textures_used->array_items) {
        CHECK(!t.get_string("runtime_path").empty());
        CHECK_EQ(t.get_string("sha256").size(), static_cast<std::size_t>(64));
        CHECK_GT(t.get_int("width"), 0);
        CHECK_GT(t.get_int("height"), 0);
        CHECK(t.get_bool("decoded"));
        CHECK(t.get_bool("hash_verified"));
        CHECK_EQ(t.get_string("decode_error"), std::string(""));
        CHECK(!t.find("nodes")->array_items.empty());
    }

    const JsonValue* fonts_used = tree.find("fonts_used");
    CHECK(fonts_used != nullptr && fonts_used->is_array());
    CHECK_GE(fonts_used->array_items.size(), static_cast<std::size_t>(1));
    for (const JsonValue& f : fonts_used->array_items) {
        CHECK(!f.get_string("stack_id").empty());
        CHECK_EQ(f.get_string("error"), std::string(""));
        const JsonValue* slots = f.find("slots");
        CHECK(slots != nullptr && slots->is_array());
        CHECK(!slots->array_items.empty());
        for (const JsonValue& slot : slots->array_items) {
            CHECK(slot.get_bool("loaded"));
            CHECK(slot.get_bool("hash_verified"));
            CHECK_EQ(slot.get_string("sha256_manifest").size(), static_cast<std::size_t>(64));
            CHECK_EQ(slot.get_string("sha256_manifest"), slot.get_string("sha256_actual"));
            CHECK_EQ(slot.get_int("bytes_manifest"), slot.get_int("bytes_actual"));
            CHECK_EQ(slot.get_string("error"), std::string(""));
        }
    }
    const JsonValue* manifests = tree.find("manifests");
    CHECK(manifests != nullptr);
    const JsonValue* tex_manifest = manifests->find("textures");
    CHECK(tex_manifest != nullptr);
    CHECK_EQ(tex_manifest->get_int("entries"), 93);
    CHECK(tex_manifest->find("library_warnings")->array_items.empty());
    const JsonValue* font_manifest = manifests->find("fonts");
    CHECK(font_manifest != nullptr);
    CHECK_EQ(font_manifest->get_int("faces"), 17);
    CHECK_EQ(font_manifest->get_int("roles"), 5);
    CHECK(font_manifest->find("library_errors")->array_items.empty());

    const JsonValue* render = tree.find("render");
    CHECK(render != nullptr);
    const JsonValue* stats = render->find("stats");
    CHECK(stats != nullptr);
    CHECK_EQ(stats->get_int("placeholder_quads"), 0);
    CHECK_EQ(stats->get_int("bitmap_fallback_glyphs"), 0);
    CHECK_EQ(stats->get_int("missing_glyph_count"), 0);
    CHECK_EQ(stats->get_int("missing_texture_quads"), 0);
    CHECK_GT(stats->get_int("textured_quads"), 0);
    CHECK_GT(stats->get_int("text_blocks"), 0);
    const JsonValue* issues = render->find("issues");
    CHECK(issues != nullptr && issues->is_array());
    CHECK_EQ(issues->array_items.size(), static_cast<std::size_t>(1));
    bool saw_material = false;
    for (const JsonValue& issue : issues->array_items) {
        const std::string severity = issue.get_string("severity");
        CHECK(severity == "unsupported" || severity == "approximation");
        if (issue.get_string("code") == "material_not_converted" &&
            issue.get_string("path") == "Root/Movie") {
            saw_material = true;
            CHECK_EQ(severity, std::string("unsupported"));
            CHECK_EQ(issue.get_string("brush_class"), std::string("Material"));
            CHECK_EQ(issue.get_string("brush_ue_path"),
                     std::string("/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript"));
        }
    }
    CHECK(saw_material);

    const JsonValue* nodes = tree.find("nodes");
    CHECK(nodes != nullptr && nodes->is_array());
    CHECK_EQ(static_cast<int>(nodes->array_items.size()), static_cast<int>(a.nodes));
    const JsonValue* movie = find_array_entry(*nodes, "path", "Root/Movie");
    CHECK(movie != nullptr);
    // The node is visible/painted, but its unconverted Material brush is
    // reported as unsupported and left undrawn (no placeholder substitute).
    CHECK(movie->get_bool("drawn"));
    const JsonValue* movie_brushes = movie->find("brushes");
    CHECK(movie_brushes != nullptr);
    const JsonValue* default_brush = movie_brushes->find("default");
    CHECK(default_brush != nullptr);
    CHECK_EQ(default_brush->get_string("status"), std::string("unsupported"));
    CHECK_EQ(default_brush->get_string("reason"), std::string("material_not_converted"));
    const JsonValue* issue_override =
        find_array_entry(*nodes, "path", "Root/VerticalBox_1/Overlay_Issue");
    CHECK(issue_override != nullptr);
    CHECK_EQ(issue_override->get_string("visibility"), std::string("Collapsed"));
    CHECK(!issue_override->get_bool("drawn"));

    // Byte-for-byte determinism across a fresh independent fixture.
    HarnessFixture fx2;
    CHECK(fx2.catalog_ok && fx2.assets_ok && fx2.fonts_ok);
    HarnessRunContext ctx2 = fx2.context(960, 540, "png");
    HarnessFrameResult b;
    CHECK_MSG(run_harness_frame(*title, frame, ctx2, &b), b.error);
    CHECK(b.ok && b.pass());
    CHECK_EQ(b.fnv1a64, a.fnv1a64);
    CHECK_EQ(b.draw_calls, a.draw_calls);
    CHECK(b.encoded_frame == a.encoded_frame);
    CHECK_EQ(b.tree_json, a.tree_json);

    // PPM output is the documented commit-friendly format (same pixels).
    HarnessFrameResult ppm;
    HarnessRunContext ctx_ppm = fx.context(960, 540, "ppm");
    CHECK_MSG(run_harness_frame(*title, frame, ctx_ppm, &ppm), ppm.error);
    CHECK(ppm.ok && ppm.pass());
    CHECK_EQ(ppm.fnv1a64, a.fnv1a64);
    CHECK_EQ(ppm.frame_file, std::string("title.ppm"));
    CHECK_EQ(ppm.encoded_frame.size(), static_cast<std::size_t>(15 + 960 * 540 * 3));
    CHECK(std::memcmp(ppm.encoded_frame.data(), "P6\n960 540\n255\n", 15) == 0);
    // PPM stores the same RGB pixels as the RGBA framebuffer.
    for (std::size_t i = 0; i < static_cast<std::size_t>(960 * 540); i += 4099) {
        CHECK_EQ(ppm.encoded_frame[15 + i * 3 + 0], a.rgba[i * 4 + 0]);
        CHECK_EQ(ppm.encoded_frame[15 + i * 3 + 1], a.rgba[i * 4 + 1]);
        CHECK_EQ(ppm.encoded_frame[15 + i * 3 + 2], a.rgba[i * 4 + 2]);
    }

    // Invalid format / viewport / missing context fail cleanly.
    HarnessFrameResult bad;
    HarnessRunContext ctx_bad = fx.context(960, 540, "bmp");
    CHECK(!run_harness_frame(*title, frame, ctx_bad, &bad));
    CHECK(!bad.ok);
    CHECK(bad.error.find("unsupported frame format") != std::string::npos);
    CHECK(!bad.pass());
    HarnessRunContext ctx_zero = fx.context(0, 540, "png");
    CHECK(!run_harness_frame(*title, frame, ctx_zero, &bad));
    CHECK(!bad.ok);
    HarnessRunContext ctx_null;
    CHECK(!run_harness_frame(*title, frame, ctx_null, &bad));
    CHECK(!bad.ok);
}

TEST_CASE("p69 harness strict asset mode fails without placeholders when cache is missing")
{
    const std::string empty = scratch_dir("empty_cache");
    HarnessFixture fx;
    CHECK_MSG(fx.catalog_ok, fx.error);
    CHECK_MSG(fx.assets_ok, fx.error);
    CHECK_MSG(fx.fonts_ok, fx.error);
    fx.assets.set_texture_root(empty);
    fx.fonts.set_font_root(empty);
    const HarnessScreenSpec* title = find_harness_screen("title");
    CHECK(title != nullptr);
    HarnessRunContext ctx = fx.context(320, 180, "ppm");
    HarnessFrameResult res;
    CHECK_MSG(run_harness_frame(*title, title->frames[0], ctx, &res), res.error);
    CHECK(res.ok);
    CHECK(!res.pass());
    CHECK_GT(res.error_issues, 0);
    CHECK_EQ(res.stats.placeholder_quads, 0u);
    CHECK_EQ(res.stats.bitmap_fallback_glyphs, 0u);
    CHECK_GT(res.stats.missing_texture_quads, 0u);
    CHECK_GT(res.stats.font_errors, 0u);
    CHECK_EQ(res.stats.text_blocks, 0u);  // no 5x7 fallback text was drawn
    CHECK_GT(res.stats.unsupported_brush_quads, 0u);  // M_EventScript still undrawn
    // Still emits an encoded frame and a tree with error issues.
    CHECK(!res.encoded_frame.empty());
    CHECK_EQ(res.encoded_frame.size(), static_cast<std::size_t>(15 + 320 * 180 * 3));
    JsonValue tree;
    parse_or_fail(res.tree_json, &tree, "missing-cache tree json");
    const JsonValue* render = tree.find("render");
    CHECK(render != nullptr);
    const JsonValue* issues = render->find("issues");
    CHECK(issues != nullptr);
    bool saw_texture_error = false;
    bool saw_font_error = false;
    for (const JsonValue& issue : issues->array_items) {
        if (issue.get_string("code") == "texture_decode_failed") {
            saw_texture_error = true;
            CHECK_EQ(issue.get_string("severity"), std::string("error"));
        }
        if (issue.get_string("code") == "font_load_failed") {
            saw_font_error = true;
            CHECK_EQ(issue.get_string("severity"), std::string("error"));
        }
        CHECK_NE(issue.get_string("code"), std::string("placeholder"));
    }
    CHECK(saw_texture_error);
    CHECK(saw_font_error);
    const JsonValue* stats = render->find("stats");
    CHECK(stats != nullptr);
    CHECK_EQ(stats->get_int("placeholder_quads"), 0);
    CHECK_EQ(stats->get_int("bitmap_fallback_glyphs"), 0);
    CHECK_EQ(stats->get_int("missing_glyph_count"), 0);
    const JsonValue* issue_counts = render->find("issue_counts");
    CHECK(issue_counts != nullptr);
    CHECK_EQ(issue_counts->get_int("error"), res.error_issues);
    CHECK_GT(issue_counts->get_int("error"), 0);
    const JsonValue* frame = tree.find("frame");
    CHECK_EQ(frame->get_int("bytes"), static_cast<int>(res.encoded_frame.size()));
    // No drawn node was rendered with a placeholder or bitmap fallback glyph.
    CHECK_EQ(res.stats.text_blocks, 0u);
}

TEST_CASE("p69 harness renders every primary screen deterministically from real assets")
{
    HarnessFixture fx;
    CHECK_MSG(fx.catalog_ok, fx.error);
    CHECK_MSG(fx.assets_ok, fx.error);
    CHECK_MSG(fx.fonts_ok, fx.error);
    if (!real_asset_cache_present(fx)) {
        std::printf("         [note] extracted texture/font cache absent; skipping primary screen renders\n");
        return;
    }
    std::vector<HarnessFrameResult> results;
    std::size_t tinted_screens = 0;
    for (const HarnessScreenSpec& screen : harness_screen_specs()) {
        HarnessRunContext ctx = fx.context(960, 540, "ppm");
        HarnessFrameResult res;
        CHECK_MSG(run_harness_frame(screen, screen.frames[0], ctx, &res), res.error);
        CHECK_MSG(res.ok, screen.id + ": " + res.error);
        CHECK_MSG(res.pass(), screen.id);
        CHECK_EQ(res.error_issues, 0);
        CHECK_EQ(res.stats.placeholder_quads, 0u);
        CHECK_EQ(res.stats.bitmap_fallback_glyphs, 0u);
        CHECK_EQ(res.stats.missing_glyph_count, 0u);
        CHECK_EQ(res.stats.missing_texture_quads, 0u);
        CHECK_EQ(res.stats.font_errors, 0u);
        CHECK_GT(res.stats.text_blocks, 0u);
        CHECK_GT(res.stats.textured_quads, 0u);
        if (res.stats.tint_only_quads > 0u) {
            ++tinted_screens;
        }
        CHECK_EQ(res.encoded_frame.size(), static_cast<std::size_t>(960 * 540 * 3 + 15));
        // stats.nodes_visited counts the painted nodes (runtime.paint_order()).
        CHECK_EQ(res.drawn, res.stats.nodes_visited);
        // Every primary screen also produced a parseable tree with the right id.
        JsonValue tree;
        parse_or_fail(res.tree_json, &tree, screen.id.c_str());
        const JsonValue* scr = tree.find("screen");
        CHECK(scr != nullptr);
        CHECK_EQ(scr->get_string("id"), screen.id);
        CHECK_EQ(scr->get_string("frame_id"), screen.id);
        CHECK_EQ(scr->get_string("layout_asset"), screen.frames[0].layout_asset);
        CHECK_EQ(tree.find("frame")->get_string("format"), std::string("ppm"));
        CHECK_EQ(tree.find("render")->find("issue_counts")->get_int("error"), 0);
        results.push_back(std::move(res));
    }
    CHECK_EQ(results.size(), static_cast<std::size_t>(8));
    // Most screens draw at least one tint-only (resource-less) brush; the
    // bar_hud/search composites happen to draw textured brushes only.
    CHECK_GE(tinted_screens, static_cast<std::size_t>(5));
    // Pause is documented as an alias of the WB_GameMenu layout.
    const std::size_t menus_idx = 1;
    const std::size_t pause_idx = 3;
    CHECK_EQ(results[pause_idx].fnv1a64, results[menus_idx].fnv1a64);
    CHECK(results[pause_idx].encoded_frame == results[menus_idx].encoded_frame);
    // All other primary screens render distinct pixels.
    for (std::size_t i = 0; i < results.size(); ++i) {
        for (std::size_t j = i + 1; j < results.size(); ++j) {
            if (i == menus_idx && j == pause_idx) {
                continue;
            }
            CHECK_NE(results[i].fnv1a64, results[j].fnv1a64);
        }
    }
    // Search composes the runtime-spawned HUD widgets; bar_hud composes the board.
    JsonValue search_tree;
    parse_or_fail(results[5].tree_json, &search_tree, "search tree");
    const JsonValue* search_screen = search_tree.find("screen");
    CHECK(search_screen != nullptr);
    const JsonValue* composed = search_screen->find("composed_assets");
    CHECK(composed != nullptr && composed->array_items.size() == 2);
    CHECK_EQ(composed->array_items[0].string_value,
             std::string("WB_SearchLevelRoundBanner"));
    CHECK_EQ(composed->array_items[1].string_value,
             std::string("WB_InteractInputButton"));
    JsonValue hud_tree;
    parse_or_fail(results[4].tree_json, &hud_tree, "bar_hud tree");
    const JsonValue* hud_composed = hud_tree.find("screen")->find("composed_assets");
    CHECK(hud_composed != nullptr && hud_composed->array_items.size() == 1);
    CHECK_EQ(hud_composed->array_items[0].string_value, std::string("WB_MainGame_Board"));
    // Title records the unconverted title-movie material as unsupported, no error.
    JsonValue title_tree;
    parse_or_fail(results[0].tree_json, &title_tree, "title tree");
    const JsonValue* issue_counts = title_tree.find("render")->find("issue_counts");
    CHECK(issue_counts != nullptr);
    CHECK_EQ(issue_counts->get_int("error"), 0);
    CHECK_GT(issue_counts->get_int("unsupported"), 0);
    // Language select records the unsupported boot chroma-key material.
    JsonValue lang_tree;
    parse_or_fail(results[7].tree_json, &lang_tree, "language_select tree");
    const JsonValue* lang_issues = lang_tree.find("render")->find("issues");
    CHECK(lang_issues != nullptr);
    bool saw_mic = false;
    for (const JsonValue& issue : lang_issues->array_items) {
        if (issue.get_string("code") == "material_instance_not_converted") {
            saw_mic = true;
            CHECK_EQ(issue.get_string("path"), std::string("Root/Fam"));
        }
    }
    CHECK(saw_mic);

    // Documented residual-gap codes are present in the trees (menus: blur
    // no-op + PaperSprite related-texture approximation; settings: blur no-op
    // + slider solid primitive approximations).
    JsonValue menus_tree;
    parse_or_fail(results[1].tree_json, &menus_tree, "menus tree");
    bool saw_bg_blur = false;
    bool saw_paper = false;
    for (const JsonValue& issue : menus_tree.find("render")->find("issues")->array_items) {
        const std::string code = issue.get_string("code");
        const std::string severity = issue.get_string("severity");
        CHECK(severity == "approximation");
        if (code == "background_blur_not_simulated") {
            saw_bg_blur = true;
        } else if (code == "paper_sprite_related_texture") {
            saw_paper = true;
        }
    }
    CHECK(saw_bg_blur);
    CHECK(saw_paper);
    JsonValue settings_tree;
    parse_or_fail(results[2].tree_json, &settings_tree, "settings tree");
    int sliders = 0;
    for (const JsonValue& issue : settings_tree.find("render")->find("issues")->array_items) {
        CHECK_EQ(issue.get_string("severity"), std::string("approximation"));
        if (issue.get_string("code") == "slider_solid_primitive") {
            ++sliders;
        }
    }
    CHECK_EQ(sliders, 3);
    // Unique frame ids in the manifest for the per-screen loop.
    std::vector<std::string> ids;
    for (const HarnessFrameResult& r : results) {
        CHECK_EQ(r.frame_id, r.screen_id);
        ids.push_back(r.frame_id);
    }
}

TEST_CASE("p69 harness component frames render with documented approximations")
{
    HarnessFixture fx;
    CHECK_MSG(fx.catalog_ok, fx.error);
    CHECK_MSG(fx.assets_ok, fx.error);
    CHECK_MSG(fx.fonts_ok, fx.error);
    if (!real_asset_cache_present(fx)) {
        std::printf("         [note] extracted texture/font cache absent; skipping component renders\n");
        return;
    }
    const char* interesting[8][2] = {
        {"title", "title__logo"},
        {"menus", "menus__trick_list"},
        {"settings", "settings__volume_row"},
        {"bar_hud", "bar_hud__board"},
        {"search", "search__interact_input_button"},
        {"search", "search__glass_label"},
        {"result", "result__drink"},
        {"result", "result__soul_trick"},
    };
    for (const auto& entry : interesting) {
        const HarnessScreenSpec* screen = find_harness_screen(entry[0]);
        CHECK(screen != nullptr);
        const HarnessFrameSpec* frame = nullptr;
        for (const HarnessFrameSpec& f : screen->frames) {
            if (f.frame_id == entry[1]) {
                frame = &f;
            }
        }
        CHECK_MSG(frame != nullptr, entry[1]);
        if (!frame) {
            continue;
        }
        HarnessRunContext ctx = fx.context(960, 540, "ppm");
        HarnessFrameResult res;
        CHECK_MSG(run_harness_frame(*screen, *frame, ctx, &res), res.error);
        CHECK_MSG(res.ok, frame->frame_id);
        CHECK_MSG(res.pass(), frame->frame_id);
        CHECK_EQ(res.error_issues, 0);
        CHECK_EQ(res.frame_role, std::string("component"));
        CHECK_EQ(res.stats.placeholder_quads, 0u);
        CHECK_EQ(res.stats.bitmap_fallback_glyphs, 0u);
        CHECK_EQ(res.stats.missing_glyph_count, 0u);
        CHECK_EQ(res.stats.missing_texture_quads, 0u);
        CHECK_EQ(res.stats.font_errors, 0u);
        JsonValue tree;
        parse_or_fail(res.tree_json, &tree, frame->frame_id.c_str());
        const JsonValue* screen_json = tree.find("screen");
        CHECK(screen_json != nullptr);
        CHECK_EQ(screen_json->get_string("frame_id"), frame->frame_id);
        CHECK_EQ(screen_json->get_string("frame_role"), std::string("component"));
        CHECK_EQ(tree.find("frame")->get_string("file"), frame->frame_id + ".ppm");
        CHECK_EQ(tree.find("screen")->get_string("layout_asset"), frame->layout_asset);
    }
    // Every one of the 44 documented frames renders without errors,
    // placeholders or 5x7 fallback glyphs, at a small viewport for speed.
    std::size_t frame_count = 0;
    for (const HarnessScreenSpec& screen : harness_screen_specs()) {
        for (const HarnessFrameSpec& frame : screen.frames) {
            HarnessRunContext ctx = fx.context(480, 270, "ppm");
            HarnessFrameResult res;
            CHECK_MSG(run_harness_frame(screen, frame, ctx, &res), frame.frame_id + ": " + res.error);
            CHECK_MSG(res.ok, frame.frame_id + ": " + res.error);
            CHECK_MSG(res.pass(), frame.frame_id);
            CHECK_EQ(res.error_issues, 0);
            CHECK_EQ(res.stats.placeholder_quads, 0u);
            CHECK_EQ(res.stats.bitmap_fallback_glyphs, 0u);
            CHECK_EQ(res.stats.missing_texture_quads, 0u);
            CHECK_EQ(res.stats.font_errors, 0u);
            CHECK_EQ(res.width, 480);
            CHECK_EQ(res.height, 270);
            ++frame_count;
        }
    }
    CHECK_EQ(frame_count, static_cast<std::size_t>(44));
}

TEST_CASE("p69 committed sample frames match regenerated primary frames")
{
    HarnessFixture fx;
    CHECK_MSG(fx.catalog_ok, fx.error);
    CHECK_MSG(fx.assets_ok, fx.error);
    CHECK_MSG(fx.fonts_ok, fx.error);
    if (!real_asset_cache_present(fx)) {
        std::printf("         [note] extracted texture/font cache absent; skipping sample verification\n");
        return;
    }
    const std::string sample_dir = std::string(DG_UI_REPO_ROOT) + "/docs/artifacts/ui_harness";
    JsonValue manifest;
    std::string err;
    const std::string manifest_path = sample_dir + "/manifest.json";
    CHECK_MSG(load_json_file(manifest_path, &manifest, &err), err);
    CHECK_EQ(manifest.get_string("schema"),
             std::string("dgps4.host_ui_harness.manifest/1"));
    CHECK_EQ(manifest.get_string("format"), std::string("ppm"));
    CHECK_EQ(manifest.get_int("width"), 960);
    CHECK_EQ(manifest.get_int("height"), 540);
    CHECK_EQ(manifest.get_int("frame_count"), 8);
    const JsonValue* frames = manifest.find("frames");
    CHECK(frames != nullptr && frames->array_items.size() == 8);
    const char* expected_ids[8] = {"title",    "menus",  "settings", "pause",
                                   "bar_hud",  "search", "result",   "language_select"};
    for (std::size_t i = 0; i < 8; ++i) {
        const JsonValue& f = frames->array_items[i];
        CHECK_EQ(f.get_string("screen_id"), std::string(expected_ids[i]));
        CHECK_EQ(f.get_string("frame_id"), std::string(expected_ids[i]));
        CHECK_EQ(f.get_string("frame_role"), std::string("primary"));
        CHECK(f.get_bool("ok"));
        CHECK(f.get_bool("pass"));
        const JsonValue* issue_counts = f.find("issue_counts");
        CHECK(issue_counts != nullptr);
        CHECK_EQ(issue_counts->get_int("error"), 0);
        const JsonValue* stats = f.find("stats");
        CHECK(stats != nullptr);
        CHECK_EQ(stats->get_int("placeholder_quads"), 0);
        CHECK_EQ(stats->get_int("bitmap_fallback_glyphs"), 0);
        CHECK_EQ(stats->get_int("missing_texture_quads"), 0);
        const HarnessScreenSpec* screen = find_harness_screen(f.get_string("screen_id"));
        CHECK(screen != nullptr);
        if (!screen) {
            continue;
        }
        // Regenerate the primary frame from the extracted original assets and
        // require byte-identical PPM and screen-tree JSON.
        HarnessRunContext ctx = fx.context(960, 540, "ppm");
        HarnessFrameResult res;
        CHECK_MSG(run_harness_frame(*screen, screen->frames[0], ctx, &res), res.error);
        CHECK_MSG(res.ok && res.pass(), screen->id);
        CHECK_EQ(res.frame_id, f.get_string("frame_id"));
        CHECK_EQ(res.fnv1a64, static_cast<uint64_t>(std::stoull(
                                  f.get_string("fnv1a64").substr(2), nullptr, 16)));
        CHECK_EQ(static_cast<int>(res.encoded_frame.size()), f.get_int("bytes"));
        CHECK_EQ(f.get_string("file"), res.frame_id + ".ppm");
        CHECK_EQ(f.get_string("tree"), res.frame_id + ".tree.json");
        std::vector<uint8_t> committed_ppm;
        CHECK_MSG(read_file_bytes(sample_dir + "/" + res.frame_id + ".ppm", &committed_ppm),
                  res.frame_id + ".ppm");
        CHECK(committed_ppm == res.encoded_frame);
        CHECK_EQ(sha256_hex(committed_ppm).size(), static_cast<std::size_t>(64));
        std::vector<uint8_t> committed_tree;
        CHECK_MSG(read_file_bytes(sample_dir + "/" + res.frame_id + ".tree.json", &committed_tree),
                  res.frame_id + ".tree.json");
        std::string committed_tree_text(committed_tree.begin(), committed_tree.end());
        // Checkouts may normalize text files to CRLF; compare LF-normalized.
        std::string normalized;
        normalized.reserve(committed_tree_text.size());
        for (char c : committed_tree_text) {
            if (c != '\r') {
                normalized.push_back(c);
            }
        }
        CHECK_EQ(normalized, res.tree_json);
    }
    // The committed sample directory contains exactly the 8 PPM + 8 tree +
    // manifest files announced by the manifest.
    std::size_t ppm_files = 0;
    std::size_t tree_files = 0;
    for (const auto& entry : std::filesystem::directory_iterator(sample_dir)) {
        const std::string name = entry.path().filename().string();
        if (name.size() > 4 && name.substr(name.size() - 4) == ".ppm") {
            ++ppm_files;
        } else if (name.size() > 10 && name.substr(name.size() - 10) == ".tree.json") {
            ++tree_files;
        }
    }
    CHECK_EQ(ppm_files, static_cast<std::size_t>(8));
    CHECK_EQ(tree_files, static_cast<std::size_t>(8));
}

TEST_CASE("p69 harness manifest JSON is schema-stable and deterministic")
{
    HarnessFrameResult a;
    a.ok = true;
    a.screen_id = "title";
    a.frame_id = "title";
    a.frame_role = "primary";
    a.layout_asset = "WB_Title";
    a.format = "png";
    a.frame_file = "title.png";
    a.width = 960;
    a.height = 540;
    a.nodes = 73;
    a.drawn = 43;
    a.draw_calls = 100;
    a.fnv1a64 = 0xDD396A6F2EC6D6A8ull;
    a.encoded_frame.assign(10, 0);
    a.stats.textured_quads = 10;
    a.stats.text_blocks = 10;
    a.stats.unsupported_brush_quads = 1;
    a.unsupported_issues = 1;
    const std::string m1 = build_harness_manifest_json({a}, "png", 960, 540, "en");
    const std::string m2 = build_harness_manifest_json({a}, "png", 960, 540, "en");
    CHECK_EQ(m1, m2);
    JsonValue doc;
    parse_or_fail(m1, &doc, "manifest");
    CHECK_EQ(doc.get_string("schema"), std::string("dgps4.host_ui_harness.manifest/1"));
    CHECK_EQ(doc.get_string("tool"), std::string("dg_ui_host_harness"));
    CHECK_EQ(doc.get_string("format"), std::string("png"));
    CHECK_EQ(doc.get_int("width"), 960);
    CHECK_EQ(doc.get_int("height"), 540);
    CHECK_EQ(doc.get_int("frame_count"), 1);
    const JsonValue* frames = doc.find("frames");
    CHECK(frames != nullptr && frames->array_items.size() == 1);
    const JsonValue& f = frames->array_items[0];
    CHECK_EQ(f.get_string("frame_id"), std::string("title"));
    CHECK_EQ(f.get_string("screen_id"), std::string("title"));
    CHECK_EQ(f.get_string("file"), std::string("title.png"));
    CHECK_EQ(f.get_string("tree"), std::string("title.tree.json"));
    CHECK(f.get_bool("ok"));
    CHECK(f.get_bool("pass"));
    CHECK_EQ(f.get_string("fnv1a64"), std::string("0xDD396A6F2EC6D6A8"));
    CHECK_EQ(f.get_int("draw_calls"), 100);
    CHECK_EQ(f.get_int("bytes"), 10);
    const JsonValue* issue_counts = f.find("issue_counts");
    CHECK(issue_counts != nullptr);
    CHECK_EQ(issue_counts->get_int("unsupported"), 1);
    CHECK_EQ(issue_counts->get_int("error"), 0);
    const JsonValue* stats = f.find("stats");
    CHECK(stats != nullptr);
    CHECK_EQ(stats->get_int("textured_quads"), 10);
    // Failure frame keeps pass=false and includes the error string.
    HarnessFrameResult bad;
    bad.frame_id = "bad";
    bad.ok = false;
    bad.error = "boom";
    const std::string m3 = build_harness_manifest_json({bad}, "ppm", 320, 180, "ja");
    JsonValue doc3;
    parse_or_fail(m3, &doc3, "manifest bad");
    const JsonValue& f3 = doc3.find("frames")->array_items[0];
    CHECK(!f3.get_bool("ok"));
    CHECK(!f3.get_bool("pass"));
    CHECK_EQ(f3.get_string("error"), std::string("boom"));
    CHECK_EQ(doc3.get_string("language"), std::string("ja"));
    // pass() requires ok, zero error issues and zero placeholders/bitmap glyphs.
    HarnessFrameResult p;
    p.ok = true;
    CHECK(p.pass());
    p.error_issues = 1;
    CHECK(!p.pass());
    p.error_issues = 0;
    p.stats.placeholder_quads = 1;
    CHECK(!p.pass());
    p.stats.placeholder_quads = 0;
    p.stats.bitmap_fallback_glyphs = 1;
    CHECK(!p.pass());
    p.stats.bitmap_fallback_glyphs = 0;
    p.ok = false;
    CHECK(!p.pass());
}

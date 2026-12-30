// Wave-5 real-asset 2D UI screen renderer (PS4 GNM/host counterpart of the
// legacy clean-room ScreenRenderer).
//
// Draws the extracted widget tree of ScreenRuntime with:
//   * real brush textures from ui.dgpack / textures.dgpack (BC7/BC3/BC1/BGRA8)
//     uploaded natively through RenderSink::create_texture (GPU-direct on the
//     d04/GNM path),
//   * real prebaked font atlas glyphs (R8 coverage pages) with the original
//     line metrics, kerning and replacement/.notdef policy,
//   * tint-only brushes / primitive fills as solid quads.
//
// Unlike the legacy ScreenRenderer it never invents placeholder colour blocks:
// unresolved resources or missing glyph pages are counted in RealRenderStats
// and reported as explicit gaps.
#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "ui/real/dg_texture_library.h"
#include "ui/real/font_atlas_runtime.h"
#include "ui/render_sink.h"
#include "ui/runtime/ui_screen_runtime.h"

namespace dg::ui::real {

struct RealRenderOptions {
    // The shipped UI draws focus/selection through brush swaps and text colours
    // (see draw_self/draw_text_block); the debug focus outline is opt-in only.
    bool draw_focus_outline = false;
    uint32_t focus_outline_rgba = 0xFFD040FFu;  // 0xRRGGBBAA
};

struct RealRenderStats {
    uint32_t nodes_visited = 0;
    uint32_t solid_quads = 0;           // tint-only fills (white 1x1 + tint)
    uint32_t texture_quads = 0;         // resolved real brush texture quads
    uint32_t glyph_quads = 0;           // emitted font atlas glyph quads
    uint32_t shadow_glyph_quads = 0;    // emitted shadow glyph quads
    uint32_t text_blocks = 0;
    // UMG class-default placeholder texts (key `TextBlockDefaultValue`,
    // namespace UMG, source "Text Block") are never authored content and are
    // skipped instead of drawn.
    uint32_t default_texts_skipped = 0;
    uint32_t focus_outlines = 0;
    uint32_t placeholder_quads = 0;     // always 0 (kept for legacy comparison)
    uint32_t unresolved_brushes = 0;    // brush resource not in the texture index
    // Movie/material brushes (e.g. WB_Title Root/Movie -> M_EventScript) are
    // video playback surfaces updated by the video pipeline, not static UI
    // textures; they are counted here instead of being mistaken for missing
    // textures or drawn as placeholders.
    uint32_t video_brushes = 0;
    // Movie-brush quads actually drawn from a registered decoded video frame
    // (RealScreenRenderer::register_video_frame). Zero when no frame is
    // registered, keeping the old counted-but-skipped behaviour intact.
    uint32_t video_quads = 0;
    // Non-texture brush resources preserved by the layout extractor:
    // Material/MaterialInstanceConstant effect brushes are counted (not drawn;
    // their shader graphs are not part of the converted bundle).
    // PaperSprite brushes are resolved to their linked Texture2D (the asset
    // converter registers the underlying texture under the `_Sprite` asset's
    // stripped name with role `paper_sprite_texture`, see
    // docs/formats/ui_runtime_bundle.md) and drawn as textured quads:
    // `sprite_brushes` counts every PaperSprite brush encountered,
    // `sprite_quads` the ones actually drawn, and
    // `unresolved_sprite_brushes` the ones with no indexed linked texture.
    uint32_t material_brushes = 0;
    uint32_t sprite_brushes = 0;
    uint32_t sprite_quads = 0;
    uint32_t unresolved_sprite_brushes = 0;
    uint32_t texture_upload_failures = 0;
    uint32_t texture_lookups = 0;
    uint32_t glyph_page_failures = 0;
    uint32_t glyph_quads_skipped = 0;
    uint32_t text_missing_glyphs = 0;   // replacement + .notdef glyphs drawn
    uint32_t text_replacement_glyphs = 0;
    uint32_t text_missing_boxes = 0;
    uint32_t transformed_nodes = 0;     // nodes with a non-identity UMG RenderTransform
    uint32_t transformed_quads = 0;     // quads emitted under a render transform
    uint32_t rotated_quads = 0;         // quads emitted with a rotated corner quad
    uint32_t fit_text_shrinks = 0;      // BCS_FitTextBlock nodes shrunk to fit
    std::vector<std::string> unresolved_resources;  // unique, sorted
    std::vector<std::string> video_brush_resources;    // unique, sorted
    std::vector<std::string> video_frames_used;        // unique, sorted asset keys
    std::vector<std::string> material_brush_resources; // unique, sorted
    std::vector<std::string> sprite_brush_resources;   // unique, sorted
    std::vector<std::string> texture_paths_used;       // unique, sorted
    std::vector<std::string> font_stacks_used;      // unique, sorted
};

// A registered decoded video frame uploaded for a movie brush. Frames are
// owned by RealScreenRenderer and destroyed with it (or by clear_video_frames).
struct RealVideoFrame {
    std::string asset_key;   // normalized brush asset key (lower-case leaf)
    uint32_t width = 0;
    uint32_t height = 0;
    TextureId texture = kInvalidTexture;
};

class RealScreenRenderer {
public:
    RealScreenRenderer(RenderSink& sink, DgTextureLibrary& textures, FontAtlasRuntime& fonts);
    ~RealScreenRenderer();

    RealScreenRenderer(const RealScreenRenderer&) = delete;
    RealScreenRenderer& operator=(const RealScreenRenderer&) = delete;

    // Renders the current ScreenRuntime screen into the sink (must be called
    // inside the sink's frame if the backend requires it). Never emits
    // placeholder blocks. Returns false only when the sink is unusable
    // (`error` filled).
    bool render(ScreenRuntime& runtime, const RealRenderOptions& options = {},
                std::string* error = nullptr);

    const RealRenderStats& stats() const { return stats_; }

    // Registers a decoded RGBA8 video frame (top-down, tightly packed) for a
    // movie brush resource (the /Game/Bacchus/Movie/... material brushes, e.g.
    // WB_Title Root/Movie -> M_EventScript and WB_Boot Root/AA_logo ->
    // MP_Logo_Video_Mat). `resource_key` may be the UE package path
    // ("/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript") or the asset
    // leaf name ("M_EventScript"); matching ignores case, path and object
    // suffix. The frame is uploaded to the sink once and drawn by matching
    // movie brushes on subsequent render() calls, filling the brush slot with
    // the real video surface (the brush tint/opacity still applies). Passing
    // an existing key replaces its frame; clear_video_frames() destroys all
    // frame textures. Returns false (with `error` filled) for an empty key,
    // zero dimensions, a null buffer or a sink that rejects RGBA textures.
    bool register_video_frame(const std::string& resource_key, uint32_t width,
                              uint32_t height, const uint8_t* rgba,
                              std::string* error = nullptr);
    bool has_video_frame(const std::string& resource_key) const;
    void clear_video_frames();
    uint32_t video_frame_count() const
    {
        return static_cast<uint32_t>(video_frames_.size());
    }

    // The white 1x1 RGBA texture used for tint-only fills. Destroyed in the
    // destructor if the sink still exists.
    TextureId white_texture() const { return white_; }

private:
    RenderSink& sink_;
    DgTextureLibrary& textures_;
    FontAtlasRuntime& fonts_;
    TextureId white_ = kInvalidTexture;
    RealRenderStats stats_{};
    std::map<std::string, RealVideoFrame> video_frames_;
};

// Resolves a PaperSprite brush (for example
// `/Game/.../T_GLASS_A_TYPEA_LOOP_0001_Sprite.T_GLASS_A_TYPEA_LOOP_0001_Sprite`)
// to the Texture2D it renders: the underlying asset name with the `_Sprite`
// suffix stripped (`T_GLASS_A_TYPEA_LOOP_0001`), looked up in the UI texture
// index where the asset converter registered it with role
// `paper_sprite_texture`. Returns nullptr for non-`_Sprite` resources or when
// no linked texture is indexed.
const UiTextureEntry* resolve_sprite_texture(const UiTextureIndex& index,
                                             std::string_view resource_name,
                                             std::string_view resource_path);

// Real text measure callback for ScreenRuntime::set_text_measure(): lays out
// with the prebaked font atlas at design-space pixel size (points * 4/3) and
// returns the measured width/height in design-space pixels.
TextMeasureFn make_real_text_measure(const FontAtlasRuntime& fonts);

}  // namespace dg::ui::real

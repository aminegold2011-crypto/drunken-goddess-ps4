// Native WB_OverkillBonus widget recovery (task p18 helper slice).
//
// The cooked package /Game/Bacchus/Art/UI/MainGame/WB_OverkillBonus has a
// native parent class BCS_OverkillBonusWidget and a WidgetTree with zero
// serialized widget nodes.  The widget tree is constructed in native code:
//
//   BCS_OverkillBonusWidget::RebuildWidget  (VA 0x144e75a80)
//     CanvasPanel  "OverkillRoot"       (WidgetTree root, HitTestInvisible)
//       Overlay    "OverkillBand"       (CanvasPanelSlot BandPosition/BandSize)
//         Image    "OverkillBackground" (BandBrush; fallback ColorAndOpacity
//                                        (0.08, 0.04, 0.02, 0.85) when
//                                        BandBrush.ResourceObject is null)
//         TextBlock "OverkillText"      (TextFont when TextFont.FontObject is
//                                        set, color (1,1,1,1), justify Center)
//
//   BCS_OverkillBonusWidget::NativeTick    (VA 0x144e76130)
//   BCS_OverkillBonusWidget::Show helper   (VA 0x144e762c0)
//   BCS_OverkillBonusWidget::Hide helper   (VA 0x144e76320)
//   BCS_OverkillBonusWidget::SetText helper(VA 0x144e76380)
//   BCS_ChobiCommand_ShowOverkillBonus     (VA 0x144d8a290)
//   BCS_ChobiCommand_HideOverkillBonus     (VA 0x144d8a200)
//
// Defaults come from the constructor (VA 0x144d0f480) and are overridden at
// runtime by the cooked CDO defaults in the extracted widget document
// (widget_blueprint.defaults: BandBrush, TextFont, BandPosition, BandSize).
#pragma once

#include <string>

#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_model.h"
#include "ui/runtime/ui_screen_runtime.h"

namespace dg::ui {

inline constexpr const char* kOverkillBonusAsset = "WB_OverkillBonus";
inline constexpr const char* kOverkillRootPath = "OverkillRoot";
inline constexpr const char* kOverkillBandPath = "OverkillRoot/OverkillBand";
inline constexpr const char* kOverkillBackgroundPath =
    "OverkillRoot/OverkillBand/OverkillBackground";
inline constexpr const char* kOverkillTextPath = "OverkillRoot/OverkillBand/OverkillText";

// Native widget properties (constructor defaults plus cooked CDO overrides).
struct OverkillBonusConfig {
    // BCS_OverkillBonusWidget ctor (0x144d0f480): +0x450 = (24, 200),
    // +0x460 = (300, 40), +0x470 = 0.15f, +0x474 = -120.0f,
    // +0x478 = 0.2f, +0x440 = white, +0x330 empty Brush, +0x3e0 default
    // FSlateFontInfo (FontObject null, size 24).
    Vec2f band_position{24.0f, 200.0f};
    Vec2f band_size{300.0f, 40.0f};
    float show_duration = 0.15f;
    float slide_offset_x = -120.0f;  // pixels, left of final position
    float hide_duration = 0.2f;
    Brush band_brush;
    std::string font_name;
    std::string font_path;
    std::string font_typeface;
    float font_size = 24.0f;
    Color text_color{1.0f, 1.0f, 1.0f, 1.0f};
};

// Constructor defaults before applying the cooked CDO.
OverkillBonusConfig overkill_bonus_native_config();

// Applies the cooked CDO `widget_blueprint.defaults` object fields onto
// `config` (BandPosition, BandSize, BandBrush, TextFont). Missing fields keep
// their existing values. Returns true when `defaults` is an object.
bool apply_overkill_bonus_defaults(const JsonValue& defaults, OverkillBonusConfig* config);

// Reads widget_blueprint.defaults from a dgps4.ui_widget_layout/1 document.
// Missing defaults leaves the constructor defaults untouched.
OverkillBonusConfig parse_overkill_bonus_config(const JsonValue& widget_document);

// Builds the four-node native widget tree (OverkillRoot -> OverkillBand ->
// {OverkillBackground, OverkillText}) as a ScreenModel.  `out_config` receives
// the configuration used for the tree.  Fails without modifying `out_model`
// when `widget_document` is not a dgps4.ui_widget_layout/1 object or
// `out_model` is null.
bool build_overkill_bonus_model(const JsonValue& widget_document,
                                const std::string& asset_name, ScreenModel* out_model,
                                OverkillBonusConfig* out_config = nullptr,
                                std::string* error = nullptr);

// Runtime controller that drives the native child tree through ScreenRuntime.
//
// The widget is detached (not in the viewport) until ShowOverkillBonus runs:
// detached maps to OverkillRoot visibility Collapsed; attached clears the
// visibility override and restores the model's HitTestInvisible root.
class OverkillBonusController {
public:
    explicit OverkillBonusController(ScreenRuntime& runtime,
                                     OverkillBonusConfig config = {});

    OverkillBonusController(const OverkillBonusController&) = delete;
    OverkillBonusController& operator=(const OverkillBonusController&) = delete;

    bool valid() const { return root_index_ >= 0; }
    const OverkillBonusConfig& config() const { return config_; }

    bool attached() const { return attached_; }
    bool showing() const { return showing_; }
    bool hiding() const { return hiding_; }
    float elapsed() const { return elapsed_; }
    float opacity() const { return opacity_; }
    Vec2f translation() const { return translation_; }
    Vec2f start_translation() const { return start_translation_; }
    float start_opacity() const { return start_opacity_; }
    const std::string& text() const { return text_; }

    // BCS_ChobiCommand_ShowOverkillBonus::Execute (0x144d8a290).
    //  * Widget absent: attach it, run the Show helper, then SetText.
    //  * Widget present and hiding (+0x4a1 != 0): run the Show helper (which
    //    cancels the hide and restarts the slide-in), then SetText.
    //  * Widget present and not hiding: Show helper is skipped; only SetText
    //    runs (an in-flight show animation is not restarted).
    bool show_command(const std::string& text);

    // BCS_ChobiCommand_HideOverkillBonus::Execute (0x144d8a200).
    // No-op (returns false) when the widget is absent; otherwise runs the Hide
    // helper. The command itself always reports false in the original binary.
    bool hide_command();

    // Native Show helper (0x144e762c0): word[+0x4a0]=1 (showing=1, hiding=0),
    // elapsed=0, RenderOpacity=0, RenderTranslation=(slideOffsetX, 0).
    void apply_show_helper();

    // Native Hide helper (0x144e76320): word[+0x4a0]=0x100 (showing=0,
    // hiding=1), elapsed=0, snapshot RenderOpacity/RenderTranslation; if
    // hideDuration <= 0 remove from parent immediately and clear hiding.
    void apply_hide_helper();

    // Native SetText helper (0x144e76380): forwards to OverkillText's SetText.
    bool set_text(const std::string& text);

    // Native NativeTick (0x144e76130) animation step. Only ticks while
    // attached. Returns true when the visual state was updated.
    bool tick(float dt);

private:
    void attach();
    void detach();
    void sync_visual();

    ScreenRuntime& runtime_;
    OverkillBonusConfig config_;
    int root_index_ = -1;
    int text_index_ = -1;
    bool attached_ = false;
    bool showing_ = false;
    bool hiding_ = false;
    float elapsed_ = 0.0f;
    float opacity_ = 1.0f;
    Vec2f translation_{0.0f, 0.0f};
    float start_opacity_ = 1.0f;
    Vec2f start_translation_{0.0f, 0.0f};
    std::string text_;
};

}  // namespace dg::ui

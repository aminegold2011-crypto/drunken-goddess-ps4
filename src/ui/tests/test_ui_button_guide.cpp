// Recovered BCS_ButtonGuideGlyph / BCS_ButtonGuideLibrary tests (task p18).
// The expected values come from the original shipping exe:
//   * default Glyphs TMap CDO constructor 0x144e4acd0,
//   * lookup 0x144e4b7c0 (empty-family fallback to Keyboard),
//   * RefreshGlyph 0x144e4a0f0 / SetAction 0x144e4a3c0 / 0x144e4a3d0,
//   * BCS_OperateGuideItem::SetAction 0x144e4bdd0.
#include <string>
#include <vector>

#include "test_framework.h"
#include "ui/runtime/ui_button_guide.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_screen_runtime.h"

using namespace dg::ui;

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

// UTF-8 bytes of the PromptFont codepoints returned by the default table.
const char* const kMenuKeyboard = "\xE2\x90\xAF";            // U+242F
const char* const kConfirmKeyboard = "\xE2\x90\xAE";         // U+242E
const char* const kSelectKeyboard = "\xE2\x90\xA4";          // U+2424
const char* const kGamepadSelect = "\xE2\x87\x8E";           // U+21CE
const char* const kInteractKeyboard = "\xEF\xBC\xA5";        // U+FF25
const char* const kMoveKeyboard = "\xEF\xBC\xB7\xEF\xBC\xA1\xEF\xBC\xB3\xEF\xBC\xA4";
                                                             // U+FF37 U+FF21 U+FF33 U+FF24
const char* const kMoveGamepad = "\xE2\x87\xB1";             // U+21F1

bool load_repo_catalog(WidgetCatalog& catalog, std::string* err = nullptr)
{
    std::string local;
    const bool ok = catalog.load_repo(DG_UI_REPO_ROOT, &local);
    if (err) {
        *err = local;
    }
    return ok;
}

int count_class(const ScreenRuntime& rt, const char* class_name)
{
    int count = 0;
    for (const WidgetNode& n : rt.model().nodes) {
        if (n.class_name == class_name) {
            ++count;
        }
    }
    return count;
}

const WidgetNode* find_node_const(const ScreenModel& model, const char* path)
{
    const auto it = model.path_index.find(path);
    if (it == model.path_index.end()) {
        return nullptr;
    }
    return &model.nodes[static_cast<std::size_t>(it->second)];
}

}  // namespace

TEST_CASE("button_guide: recovered default table and lookup fallback semantics")
{
    // Full 6 actions x 4 families from BCS_DeveloperSettings_ButtonGuide CDO.
    const std::string expected[6][4] = {
        {"\xE2\x90\xAF", "\xE2\x87\xBB", "\xE2\x87\xA8", "\xE2\x87\xBE"},  // Menu
        {"\xE2\x90\xAE", "\xE2\x87\x93", "\xE2\x87\xA3", "\xE2\x87\x92"},  // Confirm
        {"\xE2\x90\xA4", "\xE2\x87\x8E", "\xE2\x87\x8E", "\xE2\x87\x8E"},  // Select
        {"\xEF\xBC\xA5", "\xE2\x87\x93", "\xE2\x87\xA3", "\xE2\x87\x92"},  // Interact
        {"\xEF\xBC\xB7\xEF\xBC\xA1\xEF\xBC\xB3\xEF\xBC\xA4",
         "\xE2\x87\xB1", "\xE2\x87\xB1", "\xE2\x87\xB1"},                  // Move
        {"", "", "", ""},                                                   // Back
    };
    const ButtonGuideGlyphTable table = ButtonGuideGlyphTable::defaults();
    for (int action = 0; action < 6; ++action) {
        for (int family = 0; family < 4; ++family) {
            CHECK_EQ(table.glyphs[static_cast<std::size_t>(action)]
                                 [static_cast<std::size_t>(family)],
                     expected[action][family]);
            CHECK_EQ(table.lookup(action, family), expected[action][family]);
        }
    }

    // Back is empty for every family in the shipped table; native RefreshGlyph
    // collapses the widget when FText::IsEmpty is true.
    for (int family = 0; family < 4; ++family) {
        CHECK(table.lookup(5, family).empty());
    }
    CHECK_EQ(resolve_button_guide_glyph(ButtonGuideAction::Confirm,
                                        ButtonGuideDeviceFamily::Keyboard),
             std::string(kConfirmKeyboard));
    CHECK_EQ(resolve_button_guide_glyph(ButtonGuideAction::Select,
                                        ButtonGuideDeviceFamily::PlayStation),
             std::string(kGamepadSelect));
    CHECK_EQ(resolve_button_guide_glyph(ButtonGuideAction::Interact,
                                        ButtonGuideDeviceFamily::Switch),
             std::string("\xE2\x87\x92"));
    CHECK_EQ(resolve_button_guide_glyph(ButtonGuideAction::Move,
                                        ButtonGuideDeviceFamily::Xbox),
             std::string(kMoveGamepad));
    CHECK(resolve_button_guide_glyph(ButtonGuideAction::Back,
                                     ButtonGuideDeviceFamily::Switch)
              .empty());

    // Lookup edge cases recovered from 0x144e4b7c0 / 0x144e4b750:
    // missing action row and out-of-range families.
    CHECK(table.lookup(-1, 0).empty());
    CHECK(table.lookup(6, 0).empty());
    CHECK(table.lookup(99, 2).empty());
    CHECK_EQ(table.lookup(0, -7), std::string(kMenuKeyboard));
    CHECK_EQ(table.lookup(0, 42), std::string(kMenuKeyboard));

    // Empty selected family entry falls back to the Keyboard column.
    ButtonGuideGlyphTable custom = table;
    custom.glyphs[1][2].clear();  // Confirm / PlayStation empty -> Keyboard
    CHECK_EQ(custom.lookup(1, 2), std::string(kConfirmKeyboard));
    CHECK_EQ(custom.lookup(1, 0), std::string(kConfirmKeyboard));
    CHECK_EQ(custom.lookup(1, 1), std::string("\xE2\x87\x93"));
    CHECK_EQ(custom.lookup(1, 3), std::string("\xE2\x87\x92"));
    // If the Keyboard fallback itself is empty, the lookup yields empty even
    // when other gamepad entries are populated (e.g. selecting Keyboard).
    custom.glyphs[3][0].clear();
    CHECK(custom.lookup(3, 0).empty());
    CHECK_EQ(custom.lookup(3, 1), std::string("\xE2\x87\x93"));
    // An empty map row stays empty rather than borrowing another action.
    ButtonGuideGlyphTable empty_row;
    empty_row.glyphs[2] = {"", "", "", ""};
    empty_row.glyphs[3] = table.glyphs[3];
    CHECK(empty_row.lookup(2, 0).empty());
    CHECK_EQ(empty_row.lookup(3, 0), std::string(kInteractKeyboard));
}

TEST_CASE("button_guide: enum parsing mirrors extracted UEnum property strings")
{
    struct ActionCase {
        const char* text;
        ButtonGuideAction value;
    };
    const ActionCase actions[] = {
        {"EBCS_ButtonGuideAction::Menu", ButtonGuideAction::Menu},
        {"EBCS_ButtonGuideAction::Confirm", ButtonGuideAction::Confirm},
        {"EBCS_ButtonGuideAction::Select", ButtonGuideAction::Select},
        {"EBCS_ButtonGuideAction::Interact", ButtonGuideAction::Interact},
        {"EBCS_ButtonGuideAction::Move", ButtonGuideAction::Move},
        {"EBCS_ButtonGuideAction::Back", ButtonGuideAction::Back},
        {"Confirm", ButtonGuideAction::Confirm},
        {"Back", ButtonGuideAction::Back},
        {"BCS_ButtonGuideAction::Confirm", ButtonGuideAction::Confirm},
        {"BCS_ButtonGuideAction::Back", ButtonGuideAction::Back},
    };
    for (const ActionCase& c : actions) {
        ButtonGuideAction out = ButtonGuideAction::Menu;
        CHECK_MSG(parse_button_guide_action(c.text, &out), c.text);
        CHECK(out == c.value);
    }
    ButtonGuideAction action_out = ButtonGuideAction::Select;
    CHECK(!parse_button_guide_action("", &action_out));
    CHECK(!parse_button_guide_action("EBCS_ButtonGuideAction::Cancel", &action_out));
    CHECK(!parse_button_guide_action("EBCS_ButtonGuideDeviceFamily::Xbox", &action_out));
    CHECK(action_out == ButtonGuideAction::Select);
    CHECK_EQ(std::string(button_guide_action_name(ButtonGuideAction::Interact)),
             std::string("Interact"));
    CHECK_EQ(std::string(button_guide_action_name(ButtonGuideAction::Back)),
             std::string("Back"));

    struct FamilyCase {
        const char* text;
        ButtonGuideDeviceFamily value;
    };
    const FamilyCase families[] = {
        {"EBCS_ButtonGuideDeviceFamily::Keyboard", ButtonGuideDeviceFamily::Keyboard},
        {"EBCS_ButtonGuideDeviceFamily::Xbox", ButtonGuideDeviceFamily::Xbox},
        {"EBCS_ButtonGuideDeviceFamily::PlayStation",
         ButtonGuideDeviceFamily::PlayStation},
        {"EBCS_ButtonGuideDeviceFamily::Switch", ButtonGuideDeviceFamily::Switch},
        {"PlayStation", ButtonGuideDeviceFamily::PlayStation},
        {"BCS_ButtonGuideDeviceFamily::Xbox", ButtonGuideDeviceFamily::Xbox},
        {"BCS_ButtonGuideDeviceFamily::Switch", ButtonGuideDeviceFamily::Switch},
    };
    for (const FamilyCase& c : families) {
        ButtonGuideDeviceFamily out = ButtonGuideDeviceFamily::Keyboard;
        CHECK_MSG(parse_button_guide_device_family(c.text, &out), c.text);
        CHECK(out == c.value);
    }
    ButtonGuideDeviceFamily family_out = ButtonGuideDeviceFamily::Switch;
    CHECK(!parse_button_guide_device_family("", &family_out));
    CHECK(!parse_button_guide_device_family("EBCS_ButtonGuideAction::Confirm",
                                            &family_out));
    CHECK(family_out == ButtonGuideDeviceFamily::Switch);
    CHECK_EQ(std::string(button_guide_device_family_name(
                 ButtonGuideDeviceFamily::PlayStation)),
             std::string("PlayStation"));

    CHECK(is_button_guide_glyph_class("BCS_ButtonGuideGlyph"));
    CHECK(!is_button_guide_glyph_class("BCS_ButtonGuideGlyph_C"));
    CHECK(!is_button_guide_glyph_class("TextBlock"));
}

TEST_CASE("button_guide: all 12 extracted BCS_ButtonGuideGlyph widgets resolve natively")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    struct GlyphCase {
        const char* asset;
        const char* path;
        bool has_serialized_action;
        int action;
        const char* expected_utf8;
        const char* expected_font;
    };
    // Nine empty Back glyphs, two serialized non-Back glyphs (Select and
    // Interact) and the default (missing Action -> Menu = 0)
    // WB_GameMenu_OpenButton KeyGlyph.
    const GlyphCase cases[] = {
        {"WB_GameMenu", "Root/PanelOverlay/Content/BackGuideGlyph", true, 5, "",
         "promptfont_Font"},
        {"WB_GameMenu_OpenButton", "RootSize/OpenButton/ContentRow/KeyGlyph", false, 0,
         kMenuKeyboard, "promptfont_Font"},
        {"WB_TrickList", "Root/PanelOverlay/Content/BackGuideGlyph", true, 5, "",
         "promptfont_Font"},
        {"WB_MainGame_HandCheck", "Root/BackGuideGlyph", true, 5, "", "promptfont_Font"},
        {"WB_MainGame_StatusCheck", "Root/BackGuideGlyph", true, 5, "",
         "promptfont_Font"},
        {"WB_Common_OperateGuideItem", "HorizontalBox_22/GlyphText", true, 2,
         kSelectKeyboard, "promptfont_Font"},
        {"WB_InteractInputButton",
         "CanvasPanel_24/Overlay_31/HorizontalBox_0/KeyGlyph", true, 3,
         kInteractKeyboard, "promptfont_Font"},
        {"WB_SoulTrickResult", "Root/PanelOverlay/Content/BackGuideGlyph", true, 5, "",
         "promptfont_Font"},
        {"WB_Setting", "Root/PanelOverlay/Content/FooterOverlay/BackGuideGlyph", true, 5,
         "", "promptfont_Font"},
        {"WB_TipsList", "Root/PanelOverlay/Content/BackGuideGlyph", true, 5, "",
         "promptfont_Font"},
        {"WB_Credits", "Root/PanelOverlay/Content/FooterOverlay/BackGuideGlyph", true, 5,
         "", "promptfont_Font"},
        {"WB_DifficultySelect",
         "Root/PanelOverlay/Content/FooterOverlay/BackGuideGlyph", true, 5, "", ""},
    };

    for (const GlyphCase& c : cases) {
        ScreenRuntime rt;
        std::string load_err;
        CHECK_MSG(rt.load_extracted(catalog, c.asset, InstantiateOptions{}, &load_err),
                  std::string(c.asset) + ": " + load_err);
        CHECK_EQ(count_class(rt, "BCS_ButtonGuideGlyph"), 1);
        const int idx = rt.find_node(c.path);
        CHECK_MSG(idx >= 0, std::string(c.asset) + ": missing " + c.path);
        if (idx < 0) {
            continue;
        }
        const WidgetNode& node = rt.model().nodes[static_cast<std::size_t>(idx)];
        CHECK_EQ(node.class_name, std::string("BCS_ButtonGuideGlyph"));
        CHECK(node.kind == WidgetKind::TextBlock);
        CHECK_EQ(node.has_button_guide_action, c.has_serialized_action);
        CHECK_EQ(node.button_guide_action, c.action);
        // Raw UMG placeholder FText stays untouched; only resolved_text is
        // replaced with the recovered native PromptFont glyph.
        CHECK_EQ(node.text.key, std::string("TextBlockDefaultValue"));
        CHECK_EQ(node.text.source_string, std::string("Text Block"));
        CHECK_EQ(node.resolved_text, std::string(c.expected_utf8));
        CHECK_EQ(rt.node_text(idx), std::string(c.expected_utf8));
        CHECK_EQ(node.text.font_name, std::string(c.expected_font));
        // Every glyph string that is non-empty uses PromptFont and differs from
        // the placeholder. Empty Back glyphs stay hidden via the renderer's
        // default_texts_skipped branch (text.key placeholder + empty resolved).
        if (node.resolved_text.empty()) {
            CHECK_EQ(node.text.key, std::string("TextBlockDefaultValue"));
        } else {
            CHECK_EQ(node.text.font_name, std::string("promptfont_Font"));
            CHECK_NE(node.resolved_text, std::string("Text Block"));
            CHECK(!node.resolved_text.empty());
        }
        for (const std::string& warning : rt.model().warnings) {
            CHECK_MSG(warning.find("unknown EBCS_ButtonGuide") == std::string::npos,
                      warning);
        }
    }
}

TEST_CASE("button_guide: WB_Common_OperateGuide Item expansion routes In Text and propagates Action")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    ScreenRuntime rt;
    CHECK_MSG(rt.load_extracted(catalog, "WB_Common_OperateGuide",
                                InstantiateOptions{}, &err),
              err);

    // Three embedded WB_Common_OperateGuideItem_C instances expand in place.
    CHECK_EQ(count_class(rt, "BCS_ButtonGuideGlyph"), 3);
    CHECK_EQ(count_class(rt, "TextBlock"), 3);

    struct ItemCase {
        const char* item_path;
        bool outer_has_action;
        int outer_action;  // enum default (Menu = 0) when absent
        int glyph_action;  // instance override or embedded Select default
        const char* glyph_utf8;
        const char* textblock_key;  // promoted key, or design default on item 0
        const char* expected_label;
    };
    const ItemCase items[] = {
        {"HorizontalBox_0/WB_Common_OperateGuideItem", false, 0, 2, kSelectKeyboard,
         "816BFCA34C1681456E071C847E104CA3", "Select"},
        {"HorizontalBox_0/WB_Common_OperateGuideItem_1", true, 1, 1,
         "\xE2\x90\xAE",  // Confirm / Keyboard U+242E
         "C5B84CFB42B4F371E65F2D95ACBBA8A2",
         "\xE6\xB1\xBA\xE5\xAE\x9A / \xE5\xBC\x95\xE3\x81\x8F"},  // 決定 / 引く
        {"HorizontalBox_0/WB_Common_OperateGuideItem_2", true, 0, 0,
         "\xE2\x90\xAF",  // Menu / Keyboard U+242F
         "D03B96B046FC53AB05A9EB82B2AB1709",
         "\xE3\x83\x9D\xE3\x83\xBC\xE3\x82\xBA"},  // ポーズ
    };
    for (const ItemCase& c : items) {
        const int item_idx = rt.find_node(c.item_path);
        CHECK_MSG(item_idx >= 0, std::string("missing item ") + c.item_path);
        if (item_idx < 0) {
            continue;
        }
        const WidgetNode& item = rt.model().nodes[static_cast<std::size_t>(item_idx)];
        CHECK_EQ(item.class_name, std::string("WB_Common_OperateGuideItem_C"));
        CHECK_EQ(item.expanded_from, std::string("WB_Common_OperateGuideItem"));
        CHECK_EQ(item.has_button_guide_action, c.outer_has_action);
        CHECK_EQ(item.button_guide_action, c.outer_action);

        const std::string base = c.item_path;
        const int glyph_idx = rt.find_node(base + "/GlyphText");
        const int text_idx = rt.find_node(base + "/TextBlock_54");
        CHECK_MSG(glyph_idx >= 0, base + "/GlyphText");
        CHECK_MSG(text_idx >= 0, base + "/TextBlock_54");
        if (glyph_idx < 0 || text_idx < 0) {
            continue;
        }
        const WidgetNode& glyph = rt.model().nodes[static_cast<std::size_t>(glyph_idx)];
        const WidgetNode& text = rt.model().nodes[static_cast<std::size_t>(text_idx)];
        CHECK_EQ(glyph.class_name, std::string("BCS_ButtonGuideGlyph"));
        // Default item keeps its embedded serialized Select action; instances
        // with an explicit outer Action override it (native SetAction).
        CHECK_EQ(glyph.has_button_guide_action, true);
        CHECK_EQ(glyph.button_guide_action, c.glyph_action);
        CHECK_EQ(glyph.text.key, std::string("TextBlockDefaultValue"));
        CHECK_EQ(glyph.resolved_text, std::string(c.glyph_utf8));
        // Promoted In Text lands on TextBlock_54, matching the recovered
        // blueprint TextBlock_54.SetText(In Text), not on GlyphText.
        CHECK_EQ(text.text.key, std::string(c.textblock_key));
        const std::string expected_label = c.expected_label;
        CHECK_EQ(text.resolved_text, expected_label);
        CHECK_EQ(rt.node_text(text_idx), expected_label);
        CHECK_NE(glyph.resolved_text, expected_label);
    }

    // Default child did not supply In Text: its TextBlock_54 resolves the
    // embedded widget design default "Select"; Action-bearing instances do.
    const WidgetNode* default_text = find_node_const(
        rt.model(), "HorizontalBox_0/WB_Common_OperateGuideItem/TextBlock_54");
    CHECK(default_text != nullptr);
    if (default_text != nullptr) {
        CHECK_EQ(default_text->resolved_text, std::string("Select"));
    }
}

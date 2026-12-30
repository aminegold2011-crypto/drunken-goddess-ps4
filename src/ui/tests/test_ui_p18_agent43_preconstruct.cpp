// Host tests for recovered PreConstruct template semantics (p18 helper slice,
// agent-43). Uses only the committed extracted layouts (analysis/ui/layouts).
//
// Evidence: analysis/ui/umg_bytecode_lift.json
//   1. PreConstruct -> ExecuteUbergraph -> SizeBox_0->SizeBox.SetWidthOverride
//      (In Width Override) / SetHeightOverride (In Height Override) for
//      WB_UINavButton_Text, WB_UINavButton_NoImage, WB_UINavButton_UseImage,
//      WB_TutorialDialogButton and WB_ChoiseSimpleButton. The designer tree
//      keeps placeholder SizeBox_0 extents; the CDO defaults in
//      widget_blueprint.defaults are the runtime PreConstruct values.
//   2. PreConstruct -> ExecuteUbergraph simple FText parameter SetText bindings:
//      - WB_Common_OperateGuideItem: TextBlock_54.SetText(In Text) (TextBlock
//        label, not the BCS_ButtonGuideGlyph controller-glyph placeholder
//        GlyphText)
//      - WB_CommonButton: TextBlock.SetText(In Text)
//      - WB_ChoiseHandItem_Right: TextBox_Right.SetText(Text_Right)
//      - WB_MainGame_Board_Score: TextBlock_Name.SetText(Name)
//      - WB_Setting_TabButton / WB_Setting_VolumeRow: Label.SetText(LabelText)
//      Instances without an override receive the CDO default FText (empty when
//      absent). WB_MessageBlackBelt binds TextBlock_38.SetText(In Text) from
//      Construct, not PreConstruct.
#include <string>

#include "test_framework.h"
#include "ui/runtime/ui_catalog.h"

using namespace dg::ui;

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

void load_catalog(WidgetCatalog& catalog)
{
    std::string err;
    CHECK_MSG(catalog.load_repo(DG_UI_REPO_ROOT, &err), err);
}

void instantiate(WidgetCatalog& catalog, const char* asset, ScreenModel& model)
{
    InstantiateOptions options;
    options.language = "en";
    std::string err;
    CHECK_MSG(instantiate_extracted_widget(catalog, asset, options, &model, &err),
              std::string(asset) + ": " + err);
}

const WidgetNode* node_at(const ScreenModel& model, const std::string& path)
{
    const int idx = model.find_node(path);
    if (idx < 0) {
        return nullptr;
    }
    return &model.nodes[static_cast<std::size_t>(idx)];
}

void check_size_box(const ScreenModel& model, const std::string& path, float width,
                    float height)
{
    const WidgetNode* node = node_at(model, path);
    CHECK_MSG(node != nullptr, "missing node " + path);
    CHECK_MSG(node->kind == WidgetKind::SizeBox, "not a SizeBox: " + path);
    CHECK_MSG(node->has_width_override, "missing width override: " + path);
    CHECK_MSG(node->has_height_override, "missing height override: " + path);
    CHECK_NEAR(node->width_override, width, 0.01f);
    CHECK_NEAR(node->height_override, height, 0.01f);
}

void check_text(const ScreenModel& model, const std::string& path, const char* key,
                const char* resolved)
{
    const WidgetNode* node = node_at(model, path);
    CHECK_MSG(node != nullptr, "missing node " + path);
    CHECK_MSG(node->kind == WidgetKind::TextBlock, "not a TextBlock: " + path);
    CHECK_EQ(node->text.key, std::string(key));
    CHECK_EQ(node->resolved_text, std::string(resolved));
}

}  // namespace

TEST_CASE("p18 agent43: PreConstruct size override class defaults on embedded templates")
{
    WidgetCatalog catalog;
    load_catalog(catalog);

    // WB_Setting: DefaultButton has no outer overrides -> 380x66 class default
    // (designer SizeBox_0 is 488.4855x200). DecideButton overrides only width
    // (450) -> height still 66. BackButton overrides both (310x56).
    {
        ScreenModel m;
        instantiate(catalog, "WB_Setting", m);
        const WidgetNode* def =
            node_at(m, "Root/PanelOverlay/Content/HeaderOverlay/DefaultButton");
        CHECK(def != nullptr);
        CHECK_EQ(def->expanded_from, std::string("WB_UINavButton_Text"));
        check_size_box(m, "Root/PanelOverlay/Content/HeaderOverlay/DefaultButton", 380.0f,
                       66.0f);
        check_size_box(m, "Root/PanelOverlay/Content/FooterOverlay/DecideButton", 450.0f,
                       66.0f);
        check_size_box(m, "Root/PanelOverlay/Content/FooterOverlay/BackButton", 310.0f,
                       56.0f);

        // Promoted LabelText bindings still target the recovered inner nodes.
        check_text(m, "Root/PanelOverlay/Content/UINavSectionsPanel/TabBasic/Overlay_Root/Label",
                   "SYS_05BTN_SET_010", "General Settings");
        check_text(m,
                   "Root/PanelOverlay/Content/UINavSwitcher/PageBasic/ColBasicRight/"
                   "Row_LookSensitivity/Overlay_Root/HBox/Label",
                   "SYS_05BTN_SET_035", "Camera Sensitivity");
        check_text(m,
                   "Root/PanelOverlay/Content/UINavSwitcher/PageSound/ColSoundLeft/"
                   "Row_VolumeMaster/Overlay_Root/HBox/Label",
                   "SYS_05BTN_SET_040", "Master Volume");
    }

    // WB_Setting_Confirm: YesButton/NoButton use WB_TutorialDialogButton_C with
    // no outer size overrides -> 469.5x81.5.
    {
        ScreenModel m;
        instantiate(catalog, "WB_Setting_Confirm", m);
        const WidgetNode* yes = node_at(m, "CanvasPanel_12/DialogBox/YesButton");
        CHECK(yes != nullptr);
        CHECK_EQ(yes->expanded_from, std::string("WB_TutorialDialogButton"));
        check_size_box(m, "CanvasPanel_12/DialogBox/YesButton", 469.5f, 81.5f);
        check_size_box(m, "CanvasPanel_12/DialogBox/NoButton", 469.5f, 81.5f);
    }

    // WB_UINavButton_Text_C with only one outer override dimension.
    {
        ScreenModel m;
        instantiate(catalog, "WB_ItemGet", m);
        check_size_box(m, "Root/OkButton", 380.0f, 56.0f);  // class width, outer height
    }
    {
        ScreenModel m;
        instantiate(catalog, "WB_SoulTrickResult", m);
        check_size_box(m, "Root/PanelOverlay/Content/BackButton", 310.0f, 56.0f);
        check_size_box(m, "Root/PanelOverlay/Content/OkButton", 380.0f, 56.0f);
    }
    {
        ScreenModel m;
        instantiate(catalog, "WB_LanguageSelect", m);
        check_size_box(m, "Root/Content/DecideButton", 450.0f, 66.0f);
    }
    {
        ScreenModel m;
        instantiate(catalog, "WB_MainGame_StatusCheck", m);
        check_size_box(m, "Root/BackButton", 380.0f, 56.0f);
    }
    {
        ScreenModel m;
        instantiate(catalog, "WB_SoulResult", m);
        check_size_box(m, "Root/PanelOverlay/Content/OkButton", 380.0f, 56.0f);
    }
    {
        ScreenModel m;
        instantiate(catalog, "WB_SoulTrickHelpDialog", m);
        check_size_box(m, "Root/DialogBox/OkButton", 380.0f, 56.0f);
    }

    // WB_Choise: NavButtonLeft overrides width only -> 486.2039 x 100 (class
    // height default; designer is 488.4855x200). NavButtonRight overrides both.
    // Collapsed HelpNav instances still receive the PreConstruct overrides.
    {
        ScreenModel m;
        instantiate(catalog, "WB_Choise", m);
        const WidgetNode* left =
            node_at(m, "CanvasPanel_12/Root_Hand_Left/NavButtonLeft");
        CHECK(left != nullptr);
        CHECK_EQ(left->expanded_from, std::string("WB_UINavButton_NoImage"));
        check_size_box(m, "CanvasPanel_12/Root_Hand_Left/NavButtonLeft", 486.2039f,
                       100.0f);
        check_size_box(m, "CanvasPanel_12/Root_Hand_Right/NavButtonRight", 437.2373f,
                       437.5779f);
        check_size_box(m, "CanvasPanel_12/HelpNav_DrinkDeck", 200.0f, 100.0f);
        const WidgetNode* collapsed = node_at(m, "CanvasPanel_12/HelpNav_DrinkDeck");
        CHECK(collapsed != nullptr);
        CHECK(collapsed->visibility == Visibility::Collapsed);
    }
    {
        ScreenModel m;
        instantiate(catalog, "WB_MainGame_BeforeStart_V2", m);
        check_size_box(m, "CanvasPanel_32/StatusCheckNav", 200.0f, 100.0f);
        const WidgetNode* nav = node_at(m, "CanvasPanel_32/StatusCheckNav");
        CHECK(nav != nullptr);
        CHECK(nav->visibility == Visibility::Collapsed);
    }

    // WB_Title: WB_UINavButton_UseImage_C instances override both dimensions, so
    // the outer values win over the class defaults (200x100). The title pixel
    // golden therefore stays unchanged.
    {
        ScreenModel m;
        instantiate(catalog, "WB_Title", m);
        const WidgetNode* new_game = node_at(m, "Root/VerticalBox_0/Button_NewGame");
        CHECK(new_game != nullptr);
        CHECK_EQ(new_game->expanded_from, std::string("WB_UINavButton_UseImage"));
        check_size_box(m, "Root/VerticalBox_0/Button_NewGame", 400.0f, 70.0f);
        check_size_box(m, "Root/VerticalBox_1/Button_Discord", 362.5f, 71.0f);
        check_size_box(m, "Root/Button_DeleteSaveGame", 300.0f, 60.0f);
    }
}

TEST_CASE("p18 agent43: PreConstruct size defaults apply to standalone templates")
{
    WidgetCatalog catalog;
    load_catalog(catalog);

    struct Case {
        const char* asset;
        float width;
        float height;
    };
    const Case cases[] = {
        {"WB_UINavButton_Text", 380.0f, 66.0f},
        {"WB_UINavButton_NoImage", 200.0f, 100.0f},
        {"WB_UINavButton_UseImage", 200.0f, 100.0f},
        {"WB_TutorialDialogButton", 469.5f, 81.5f},
        {"WB_ChoiseSimpleButton", 469.5f, 81.5f},
    };
    for (const Case& c : cases) {
        ScreenModel m;
        instantiate(catalog, c.asset, m);
        check_size_box(m, "SizeBox_0", c.width, c.height);
    }
}

TEST_CASE("p18 agent43: PreConstruct SetText target bindings and class-default text")
{
    WidgetCatalog catalog;
    load_catalog(catalog);

    // WB_Common_OperateGuide: three embedded WB_Common_OperateGuideItem_C
    // instances. _1/_2 supply In Text; the plain instance gets the CDO default
    // 選択 (key 1750907248CB0D6C326F3F989A7AA8C7) because PreConstruct always
    // runs TextBlock_54.SetText(In Text). The BCS_ButtonGuideGlyph placeholder
    // GlyphText stays at the UMG default (promptfont), never receives In Text.
    {
        ScreenModel m;
        instantiate(catalog, "WB_Common_OperateGuide", m);
        int item_count = 0;
        for (const WidgetNode& n : m.nodes) {
            if (n.expanded_from == "WB_Common_OperateGuideItem") {
                ++item_count;
                CHECK(n.kind == WidgetKind::HorizontalBox);
            }
        }
        CHECK_EQ(item_count, 3);

        check_text(m, "HorizontalBox_0/WB_Common_OperateGuideItem/TextBlock_54",
                   "1750907248CB0D6C326F3F989A7AA8C7", "選択");
        check_text(m, "HorizontalBox_0/WB_Common_OperateGuideItem_1/TextBlock_54",
                   "C5B84CFB42B4F371E65F2D95ACBBA8A2", "決定 / 引く");
        check_text(m, "HorizontalBox_0/WB_Common_OperateGuideItem_2/TextBlock_54",
                   "D03B96B046FC53AB05A9EB82B2AB1709", "ポーズ");

        const char* glyph_paths[] = {
            "HorizontalBox_0/WB_Common_OperateGuideItem/GlyphText",
            "HorizontalBox_0/WB_Common_OperateGuideItem_1/GlyphText",
            "HorizontalBox_0/WB_Common_OperateGuideItem_2/GlyphText",
        };
        for (const char* path : glyph_paths) {
            const WidgetNode* glyph = node_at(m, path);
            CHECK_MSG(glyph != nullptr, std::string("missing ") + path);
            CHECK_EQ(glyph->text.key, std::string("TextBlockDefaultValue"));
            CHECK_EQ(glyph->text.name_space, std::string("UMG"));
            CHECK_EQ(glyph->text.font_name, std::string("promptfont_Font"));
        }
        // The label TextBlock keeps its own Font_Main style after SetText.
        const WidgetNode* label =
            node_at(m, "HorizontalBox_0/WB_Common_OperateGuideItem_1/TextBlock_54");
        CHECK(label != nullptr);
        CHECK_EQ(label->text.font_name, std::string("Font_Main"));
    }

    // Standalone WB_Common_OperateGuideItem template: its own PreConstruct
    // applies the CDO default In Text (no design-time literal "Select").
    {
        ScreenModel m;
        instantiate(catalog, "WB_Common_OperateGuideItem", m);
        check_text(m, "HorizontalBox_22/TextBlock_54", "1750907248CB0D6C326F3F989A7AA8C7",
                   "選択");
        const WidgetNode* glyph = node_at(m, "HorizontalBox_22/GlyphText");
        CHECK(glyph != nullptr);
        CHECK_EQ(glyph->text.key, std::string("TextBlockDefaultValue"));
        CHECK_EQ(glyph->text.name_space, std::string("UMG"));
    }

    // WB_MainGame_BeforeStart_V2 embeds WB_ChoiseHandItem_Right_C with promoted
    // Text_Right = SYS_05BTN_ING_030 -> TextBox_Right (localized), and
    // WB_MainGame_Board embeds WB_MainGame_Board_Score_C twice with promoted
    // Name -> TextBlock_Name (FEMME / YOU). Score/MAX keep their own literals.
    {
        ScreenModel m;
        instantiate(catalog, "WB_MainGame_BeforeStart_V2", m);
        const WidgetNode* hand = node_at(m, "CanvasPanel_32/WB_ChoiseHandItem_Right");
        CHECK(hand != nullptr);
        CHECK_EQ(hand->expanded_from, std::string("WB_ChoiseHandItem_Right"));
        check_text(
            m,
            "CanvasPanel_32/WB_ChoiseHandItem_Right/Root_Hand_Right/Root_Hand_text_Right/"
            "TextBox_Right",
            "SYS_05BTN_ING_030", "Pick a Shot");
    }
    {
        ScreenModel m;
        instantiate(catalog, "WB_MainGame_Board", m);
        const WidgetNode* fam = node_at(
            m,
            "CanvasPanel_24/WidgetSwitcher_117/Overlay_Score/HorizontalBox_65/SizeBox_0/"
            "Score_Fam");
        CHECK(fam != nullptr);
        CHECK_EQ(fam->expanded_from, std::string("WB_MainGame_Board_Score"));
        check_text(m,
                   "CanvasPanel_24/WidgetSwitcher_117/Overlay_Score/HorizontalBox_65/"
                   "SizeBox_0/Score_Fam/VerticalBox/TextBlock_Name",
                   "SYS_05BTN_BOARD_000", "FEMME");
        check_text(m,
                   "CanvasPanel_24/WidgetSwitcher_117/Overlay_Score/HorizontalBox_65/"
                   "SizeBox_1/Score_Player/VerticalBox/TextBlock_Name",
                   "SYS_05BTN_BOARD_010", "YOU");
        check_text(m,
                   "CanvasPanel_24/WidgetSwitcher_117/Overlay_Score/HorizontalBox_65/"
                   "SizeBox_1/Score_Player/VerticalBox/TextBlock_Score",
                   "D7038C9E4A8369E54E40EC988CCB9B8A", "47");
    }
    {
        ScreenModel m;
        instantiate(catalog, "WB_ChoiseHandItem_Right", m);
        check_text(m, "Overlay_19/Root_Hand_Right/Root_Hand_text_Right/TextBox_Right",
                   "005F04E047D062A225E16EB9242D552A", "XXXXXX");
    }
    {
        ScreenModel m;
        instantiate(catalog, "WB_MainGame_Board_Score", m);
        check_text(m, "Overlay_Score/VerticalBox/TextBlock_Name",
                   "FF01A0DE4CA7467046D6C1A44183BEC4", "FAM");
        check_text(m, "Overlay_Score/VerticalBox/TextBlock_Score",
                   "D7038C9E4A8369E54E40EC988CCB9B8A", "47");
    }

    // WB_CommonButton: PreConstruct -> TextBlock.SetText(In Text). Instances in
    // WB_MainGame_SelectSkillItem override In Text; the standalone template gets
    // the CDO default Accept.
    {
        ScreenModel m;
        instantiate(catalog, "WB_MainGame_SelectSkillItem", m);
        const WidgetNode* accept =
            node_at(m, "Overlay_15/HorizontalBox_0/Button_Accept");
        CHECK(accept != nullptr);
        CHECK_EQ(accept->expanded_from, std::string("WB_CommonButton"));
        check_text(m, "Overlay_15/HorizontalBox_0/Button_Accept/SizeBox_0/Base/TextBlock",
                   "5BB158EF45C79200A5F4C7A002F85CEB", "獲得");
        check_text(m, "Overlay_15/HorizontalBox_0/ButtonCancel/SizeBox_0/Base/TextBlock",
                   "69ED88EB45635C09333FAE88DEFDC376", "もどる");
    }
    {
        ScreenModel m;
        instantiate(catalog, "WB_CommonButton", m);
        check_text(m, "Overlay_0/SizeBox_0/Base/TextBlock",
                   "A1EB91BC4B30455282CC96918C27D3F0", "Accept");
    }

    // WB_Setting_TabButton: PreConstruct -> Label.SetText(LabelText). CDO default
    // is XXXXX; embedded instances override LabelText (checked above).
    {
        ScreenModel m;
        instantiate(catalog, "WB_Setting_TabButton", m);
        check_text(m, "SizeBox_Root/Overlay_Root/Label",
                   "FCD9B97D443196B2DB1882BE1CDB7763", "XXXXX");
    }

    // WB_Setting_VolumeRow: PreConstruct -> Label.SetText(LabelText); LabelText
    // has no serialized CDO default (empty FText), so the design-time "Volume"
    // literal is cleared when no instance override is supplied.
    {
        ScreenModel m;
        instantiate(catalog, "WB_Setting_VolumeRow", m);
        const WidgetNode* label = node_at(m, "SizeBox_Root/Overlay_Root/HBox/Label");
        CHECK(label != nullptr);
        CHECK(label->kind == WidgetKind::TextBlock);
        CHECK(label->text.present);
        CHECK(label->text.key.empty());
        CHECK(label->resolved_text.empty());
    }

    // WB_MessageBlackBelt binds TextBlock_38.SetText(In Text) from Construct
    // (not PreConstruct), so standalone instantiation keeps the design literal.
    {
        ScreenModel m;
        instantiate(catalog, "WB_MessageBlackBelt", m);
        check_text(m, "Overlay_18/TextBlock_38", "FC263AE846DD12418F3CEDBC3E2CBDDD",
                   "XXXXXXXX");
    }
}

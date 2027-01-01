#!/usr/bin/env python3
"""Derive the committed UI inventory from a `ui_probe` raw dump (task b06).

Pipeline (two stages, only stage 2 lives in Python):

  1. tools/ue5/ui_probe (C# / CUE4Parse 1.2.2.202612, EGame GAME_UE5_8)
       -> raw derived dump (outside the repo, e.g. C:\\dgps4-cache\\work\\ui_probe_raw.json)
  2. tools/ue5/scan_ui_assets.py (this script, stdlib only)
       -> analysis/ui/widget_inventory.json

The script never reads original game packages or media.  It only consumes the
derived JSON produced by ui_probe (schema ``dgps4.ui_probe/1``) and emits
compact, deterministic, human-readable metadata:

  * 218 UI packages: 214 under /Game/Bacchus/Art/UI + 4 related widget Blueprints
    (101 WidgetBlueprintGeneratedClass widgets in total)
  * widget trees reconstructed from WidgetTree.RootWidget + slot Parent/Content
    links, with curated layout / appearance / text / font / brush properties
  * resolved FText (en + ja) using the 17 localization tables from the dump
  * referenced widgets/fonts/textures/materials/media/sounds/scripts/data assets
  * role groups, per-widget roles/evidence, reconstruction priority tiers
  * non-widget UI assets (textures, media, materials, animation data assets)

Usage (from repo root, PowerShell):

  python tools/ue5/scan_ui_assets.py `
    --raw C:\\dgps4-cache\\work\\ui_probe_raw.json `
    --out analysis/ui/widget_inventory.json

  python tools/ue5/scan_ui_assets.py --raw ... --out ... --check   # verify no drift
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SCHEMA = "dgps4.ui_inventory/1"
PROBE_SCHEMA = "dgps4.ui_probe/1"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO_ROOT / "analysis" / "ui" / "widget_inventory.json"
DEFAULT_RAW = Path(os.environ.get("DG_UI_PROBE_RAW", r"C:\dgps4-cache\work\ui_probe_raw.json"))

ART_UI_PREFIX = "/Game/Bacchus/Art/UI/"
WIDGET_FOLDER_PREFIX = "/Game/Bacchus/"

# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def one_line(text: str, limit: int | None = None) -> str:
    if text is None:
        return ""
    s = str(text).replace("\r", " ").replace("\n", " / ")
    while "  " in s:
        s = s.replace("  ", " ")
    s = s.strip()
    if limit and len(s) > limit:
        s = s[: limit - 1] + "…"
    return s


def norm_lang(lang: str) -> str:
    return (lang or "").strip().lower()


def norm_package(path: str) -> str:
    """Canonicalise an object/package path reference to its package path.

    ``Texture2D'/Game/X/Y.Y'`` (inner path) or ``/Game/X/Y.Y:Sub`` -> ``/Game/X/Y``.
    """
    p = (path or "").strip()
    if not p.startswith("/"):
        return p
    if ":" in p:
        p = p.split(":", 1)[0]
    slash = p.rfind("/")
    dot = p.find(".", slash + 1)
    if dot != -1:
        p = p[:dot]
    return p


FULL_REF_RE = re.compile(r"^([A-Za-z0-9_]+)'([^']+)'$")
ANY_REF_RE = re.compile(r"([A-Za-z0-9_]+)'([^']+)'")
WIDGET_CLASS_SUFFIX = "_C"


def canonical_ref_string(value: str) -> str:
    """Normalise a string that is a full UObject reference; pass through others."""
    s = value.strip()
    m = FULL_REF_RE.match(s)
    if m and m.group(2).startswith("/"):
        return norm_package(m.group(2))
    if s.startswith("/") and " " not in s and s.count("/") >= 2:
        return norm_package(s)
    return value


def strip_enum(value):
    if isinstance(value, str) and "::" in value:
        return value.split("::", 1)[1]
    return value


def is_ftext(v) -> bool:
    return isinstance(v, dict) and v.get("kind") == "FText"


# ---------------------------------------------------------------------------
# Priority tiers, role groups and per-widget roles (explicit human curation)
# ---------------------------------------------------------------------------

PRIORITY_TIERS = [
    {
        "tier": "P0",
        "label": "Critical path / core vertical slice",
        "rationale": (
            "Required to run the shipped flow boot → disclaimer/language select → title hub → "
            "difficulty select → core MainGame turn loop (before-start hand + skill card, draw card, "
            "glass/status/hand check, board HUD + scores, fam rule banner, rope, coin flip, drink "
            "result) plus the hand-choice prompt and shared primitives (buttons, dialogue, frame, "
            "UINav buttons). Reconstruct these first; they unlock every other screen."
        ),
        "widgets": [
            "WB_Boot", "WB_LanguageSelect",
            "WB_Title", "WB_Title_Logo",
            "WB_DifficultySelect", "WB_DifficultyCard",
            "WB_CommonButton", "WB_CommonDialogue", "WB_Common_Frame",
            "WB_UINavButton_Text", "WB_UINavButton_NoImage", "WB_UINavButton_UseImage",
            "WB_MainGame", "WB_MainGame_DialogueText", "WB_MainGame_RountTurnCount",
            "WB_MainGame_Board", "WB_MainGame_Board_Score", "WB_MainGame_Board_Drink",
            "WB_MainGame_CurrentFamRule", "WB_MainGame_Rope",
            "WB_MainGame_BeforeStart_V2", "WB_MainGame_SkillCard", "WB_MainGame_DrawCard",
            "WB_MainGame_SelectGlassGuide", "WB_MainGame_StatusCheck",
            "WB_MainGame_StatusCheckButton", "WB_MainGame_HandCheck",
            "WB_MainGame_HandCheckButton",
            "WB_CoinFlip", "WB_MainGame_DrinkResult", "WB_MainGame_DrinkResult_Number",
            "WB_Choise", "WB_ChoiseHandItem_Right",
        ],
    },
    {
        "tier": "P1",
        "label": "Complete loop, menus and remaining main-game states",
        "rationale": (
            "Needed for a feature-complete single-player loop after P0: settings menu, pause/game "
            "menu + trick list, the remaining MainGame cards/actions/results (run-skill cut-in, "
            "skill-card draw/pick, coin-flip result, before-start base), comic event viewer, bar/"
            "search mode (interaction, item get, reward accept, soul results, level banner, glass "
            "label), player flipbook animation, growth/game-over, ending, and shared dialog/toast "
            "components (tutorial, black belt, letterbox, dialogue-for-search, autosave, coin, "
            "skip/cancel/help buttons)."
        ),
        "widgets": [
            "WB_Setting", "WB_Setting_ChoiceButton", "WB_Setting_ChoiceButtonLang",
            "WB_Setting_Confirm", "WB_Setting_OptionList", "WB_Setting_OptionRow",
            "WB_Setting_TabButton", "WB_Setting_VolumeRow",
            "WB_GameMenu", "WB_GameMenu_OpenButton", "WB_GameMenu_QuitDialogue",
            "WB_GameMenu_SoulButton", "WB_TrickList",
            "WB_MainGame_SkillCard_Draw", "WB_MainGame_SelectSkillCard",
            "WB_MainGame_SelectSkillItem", "WB_MainGame_SelectSkillItem_Hover",
            "WB_MainGame_RunSkill", "WB_CoinFlipResult", "WB_ComicEvent",
            "WB_SearchMode", "WB_InteractInputButton", "WB_ItemGet",
            "WB_RewardAcceptDialogue", "WB_SearchLevelRoundBanner", "WB_SoulResult",
            "WB_SoulResult_SoulIcon", "WB_SoulTrickHelpDialog", "WB_SoulTrickResult",
            "WB_GlassLabel", "WB_PlayerAnimation",
            "WB_GameOver", "WB_GameOver_Gauge", "WB_GameOver_StatusUp", "WB_LevelUpOk",
            "WB_Ending",
            "WB_CommonDialogue_ForSearch", "WB_Common_SkipButton", "WB_Common_TrickCancelButton",
            "WB_Guide_Button", "WB_LetterBox", "WB_MessageBlackBelt", "WB_SharedDialogue",
            "WB_TutorialDialog", "WB_TutorialDialogButton", "WB_AutoSaveToast", "WB_Coin",
        ],
    },
    {
        "tier": "P2",
        "label": "Secondary, alternate, FX and helper widgets",
        "rationale": (
            "Optional for first playable parity or replaceable with simplified equivalents: "
            "credits dialog (needs StaffRoll data), Niagara card-burn FX, CommonUI virtual pointer, "
            "menu list sub-components (trick card/rank panel), legacy/simple BeforeStart, board "
            "background, fam-rule suggestion/help, DrinkDeckBonus, OverkillBonus, alternate "
            "ChoiseSimple list, ending state widget, approach message, paper flipbook, tips list "
            "and operate guide."
        ),
        "widgets": [
            "WB_Credits", "WB_CardBurnFX", "WBP_VirtualPointer",
            "WB_TrickList_Card", "WB_TrickList_RankPanel",
            "WB_MainGame_BeforeStart", "WB_MainGame_Board_Back",
            "WB_MainGame_SuggestFamRule", "WB_MainGame_FamTrickHelpDialog",
            "WB_MainGame_DrinkDeckBonus", "WB_OverkillBonus",
            "WB_ChoiseSimple", "WB_ChoiseSimpleButton", "WB_Ending_Kari",
            "WB_ApproachMessage", "WB_PaperFlipbook", "WB_ShowImageCommand",
            "WB_TipsList", "WB_TipsList_Entry",
            "WB_Common_OperateGuide", "WB_Common_OperateGuideItem",
        ],
    },
]

ROLE_GROUPS = [
    {
        "id": "boot",
        "title": "Boot: warning/disclaimer, logo movies and language select",
        "kind": "screen",
        "role": "boot_sequence",
        "confidence": "confirmed",
        "description": (
            "First-run notice with the alcohol/disclaimer message and Start animation, localized "
            "publisher/studio opening movies (MP_Logo / T_PRERENDER_OP_{JP,EN,SC}) plus an animated "
            "fam standby video (MP_Boot_Fam / MT_Boot_Fam), followed by language selection reusing "
            "the settings language choice button."
        ),
        "evidence": [
            "Folder Boot (6 packages: WB_Boot, WB_LanguageSelect, AA_logo, MI_Boot_Fam_ChromaKey, MP_Boot_Fam, MT_Boot_Fam); native classes BCS_BootNoticeWidget and BCS_LanguageSelectWidget",
            "WB_Boot texts: SYS_ATTENTION_010 'A Request from Hell's Bar', SYS_ATTENTION_020 alcohol warning; animation Start_INST; functions OnLogoMovieFinished, Play LogoMovie, PreConstruct, RequestStart",
            "WB_Boot default props: OnFinishFadeOut, MediaPlayer, FamMediaPlayer, LogoMovieJP, LogoMovieEN, LogoMovieSC; refs MI_Boot_Fam_ChromaKey, MP_Logo_Video_Mat, MP_Boot_Fam, MP_Logo, FileMediaSource T_PRERENDER_OP_JP/EN/SC; embeds WB_Common_SkipButton",
            "WB_LanguageSelect default props: LanguageButtonClass -> WB_Setting_ChoiceButtonLang, FamMediaPlayer, FamMediaSource; refs MP_Boot_Fam, FileMediaSource T_FAM_STANDBY_A_TYPEC_07, MI_Boot_Fam_ChromaKey; embeds WB_UINavButton_Text",
        ],
        "widgets": ["WB_Boot", "WB_LanguageSelect"],
    },
    {
        "id": "title",
        "title": "Title screen menu and animated logo",
        "kind": "screen",
        "role": "title_menu",
        "confidence": "confirmed",
        "description": (
            "Title hub with New Game / Continue / 99 Showdowns in Hell (challenge) / Settings / "
            "Credits / Discord / X (Twitter) / Report a Bug / streaming guidelines / Delete Save "
            "Data / Quit Game buttons, DEMO + copyright labels, confirm texts, opening-door movie "
            "trigger (MP_EventScript) and fade animations; the logo widget composites the localized "
            "logo textures."
        ),
        "evidence": [
            "Folder Title (+ Title/Logo); native class BCS_MenuRootWidget (BCS_MenuRootWidget -> UINavWidget -> UserWidget -> Widget -> Visual)",
            "WB_Title text keys: SYS_05BTN_TTL_000 New Game, _005 99 Showdowns in Hell, _010 Continue, _020 Settings, _030 Quit Game, _040 Discord, _050 X (Twitter), _060 Report a Bug, _061 CREDITS, _063 streaming guidelines, _070 Delete Save Data, _071 Delete your save data?, _080 Overwrite your save data? ..., _090 Quit the game?, SYS_VERSION_DEMO_000 DEMO, SYS_COPYRIGHT (c)Alliance Arts Inc., SYS_05BTN_MNU_030 NEW",
            "WB_Title functions: Clear SaveData, OnChoiceDialogResult, OnConfirmDialogResult, OnDifficultySelected, Play Movie OpenDoor, RefreshChallengeButton, Start New Game, Start Quit, StartChallengeContinue, StartChallengeNewGame, Construct, PreConstruct; animations BlackIn_INST, FadeInV2_INST, FadeOut_INST",
            "WB_Title bound events (all OnPressedEvent): Button_Challenge, Button_Continue, Button_Credits, Button_Discord, Button_Exit, Button_NewGame (+ Button_NewGame_1), Button_QQ, Button_Setting, Button_StreamGuide, Button_X",
            "WB_Title embeds WB_Title_Logo, WB_Common_Frame, WB_MainGame_DialogueText, WB_UINavButton_UseImage; refs Font_Main, Base_Button_* + title03_Button_* textures, material/MediaPlayer MP_EventScript, sounds ClickButton + DoorBell; default props include MediaPlayer, DeleteSaveConfirmMessage, NewGameConfirmMessage, ExitConfirmMessage",
            "WB_Title_Logo functions Construct + Update Image; refs BACCHUS_logo_mihon_JP_fix, BACCHUS_logo_mihon_EN, BACCHUS_logo_A_RGB_SC_20260416",
        ],
        "widgets": ["WB_Title", "WB_Title_Logo"],
    },
    {
        "id": "difficulty",
        "title": "New-game difficulty selection",
        "kind": "screen",
        "role": "difficulty_select",
        "confidence": "confirmed",
        "description": (
            "Difficulty picker reachable from New Game; shows [Straight] and [Strong] cards with "
            "per-difficulty descriptions and run-modifier rows (Lives (number of candles), Max "
            "Intoxication, Starting Hand Size, Max Hand Size)."
        ),
        "evidence": [
            "Folder Title; native classes BCS_DifficultySelectDialog (WB_DifficultySelect) and BCS_DifficultyCard (WB_DifficultyCard)",
            "WB_DifficultySelect texts: SYS_SELECT_DIFFICULTY Difficulty, SYS_SELECT_DIFFICULTY_01_TITLE [Straight], _01_TEXT Straightforward difficulty..., _02_TITLE [Strong], _02_TEXT A stronger dose of difficulty..., SYS_05BTN_MNU_020-023 stat labels, SYS_05BTN_SET_051 Confirm, _052 Back",
            "WB_DifficultySelect embeds WB_DifficultyCard, WB_GameOver_Gauge, WB_Coin, WB_Common_Frame, WB_UINavButton_Text; references Font_Main, MiSans-Demibold_Font, line_0316, Opendialog sound; function OnPreviewChanged",
            "WB_DifficultyCard refs DialogueBox_Obi_White, T_CardCheck, checkbox_box, daialgue_0316 textures, Font_Main, ClickButton/FocusButton sounds; WB_Title.OnDifficultySelected opens this screen",
        ],
        "widgets": ["WB_DifficultySelect", "WB_DifficultyCard"],
    },
    {
        "id": "credits",
        "title": "Credits dialog",
        "kind": "screen",
        "role": "credits_dialog",
        "confidence": "confirmed",
        "description": "Scrollable credits overlay opened from the title screen; roll text comes from the staff-roll data asset.",
        "evidence": [
            "Folder Title; native class BCS_CreditsDialog",
            "Default prop RollData -> /Game/Bacchus/EventScript/StaffRoll/DA_StaffRoll (BCS_StaffRollDataAsset); embeds WB_Common_Frame + WB_UINavButton_Text; refs Font_Main, promptfont_Font, Opendialog sound; no FText of its own",
        ],
        "widgets": ["WB_Credits"],
    },
    {
        "id": "settings",
        "title": "Settings menu (tabs, option rows, volume, language, confirm)",
        "kind": "screen",
        "role": "settings_menu",
        "confidence": "confirmed",
        "description": (
            "Settings screen with General / Sound / Language tabs, option rows (Graphics Quality, "
            "Display Settings, Resolution, Frame Rate, Text Speed, Camera Sensitivity, Invert "
            "Camera, Keyboard, Special Effects, Exploration FOV, Movement Speed), volume rows "
            "(Master Volume, Music, Sound Effects, Voice), a language button and an apply-settings "
            "confirm dialog (YES/NO)."
        ),
        "evidence": [
            "Folder Setting (+ Setting/Texture); native classes BCS_SettingMenuWidget, BCS_SettingOptionList, BCS_SettingOptionRow, BCS_SettingChoiceButton, BCS_SettingTabButton, BCS_SettingVolumeRow, BCS_SettingConfirmDialog",
            "WB_Setting text keys: SYS_05BTN_SET_000 SETTINGS, _010 General Settings, _011 Sound Settings, _012 Language Settings, _020-_022 'Change ... settings.', _030 Graphics Quality, _031 Display Settings, _032 Resolution, _033 Frame Rate, _034 Text Speed, _035 Camera Sensitivity, _036 Invert Camera, _040-_043 Master Volume/Music/Sound Effects/Voice, _050 Default, _051 Confirm, _052 Back, _070 Keyboard, _ADD_000 Special Effects, _ADD_010 Exploration FOV, _ADD_020 Movement Speed",
            "WB_Setting default props: TabDescriptions, LanguageButtonClass -> WB_Setting_ChoiceButtonLang, OptionListClass -> WB_Setting_OptionList, ConfirmDialogClass -> WB_Setting_Confirm; embeds WB_Setting_OptionRow, WB_Setting_TabButton, WB_Setting_VolumeRow, WB_Common_Frame, WB_MainGame_DialogueText, WB_UINavButton_Text; refs title03_Button_* + DialogueBox_sub textures, Font_Main/promptfont_Font, CancelSelected sound",
            "WB_Setting_Confirm texts SYS_05BTN_SET_060 'Apply settings?', _061 YES, _062 NO; animation FadeIn_INST; referenced by WB_Setting, WB_GameMenu and WB_ComicEvent (their ConfirmDialogClass / SkipConfirmDialogClass props)",
            "WB_Setting_ChoiceButtonLang is referenced by WB_LanguageSelect (LanguageButtonClass) and WB_Setting; WB_Setting_ChoiceButton is the item class of WB_Setting_OptionList",
        ],
        "widgets": [
            "WB_Setting", "WB_Setting_ChoiceButton", "WB_Setting_ChoiceButtonLang",
            "WB_Setting_Confirm", "WB_Setting_OptionList", "WB_Setting_OptionRow",
            "WB_Setting_TabButton", "WB_Setting_VolumeRow",
        ],
    },
    {
        "id": "game_menu",
        "title": "In-game pause menu, trick list and quit confirmation",
        "kind": "screen",
        "role": "game_menu",
        "confidence": "confirmed",
        "description": (
            "Pause/game menu overlay containing Settings, Title Screen, Quit Game, run status "
            "summary (LEVEL, Lives (number of candles), Max Intoxication, Starting Hand Size, Max "
            "Hand Size, Souls) and the Drunken Deception trick list entry point; includes an open "
            "button, a quit dialogue and a reusable soul button."
        ),
        "evidence": [
            "Folder GameMenu; native classes BCS_GameMenuWidget, BCS_GameMenuOpenButton, BCS_GameMenuSoulButton",
            "WB_GameMenu: 83 tree nodes, 348 exports, animations Exit_INST/In_INST/Out_INST; functions Construct, PlayExitAnimation",
            "WB_GameMenu text keys: SYS_05BTN_MNU_000 MENU, _010 Drunken Deception, _011 Settings, _012 Title Screen, _013 Quit Game, _014 Back, _015 LEVEL, _020 Max Intoxication, _021 Lives (number of candles), _022 Starting Hand Size, _023 Max Hand Size, _024 Souls, _030 NEW, _040 Return to the title screen? ..., _041 Quit the game? ..., plus literal numeric/JP placeholders",
            "WB_GameMenu default props: SoulButtonClass -> WB_GameMenu_SoulButton, TrickListWidgetClass -> WB_TrickList, ConfirmDialogClass -> WB_Setting_Confirm, QuitScript -> CS_Menu_Exit (CBS_ScriptAsset), QuitDialogueWidgetClass -> WB_GameMenu_QuitDialogue, ConfirmTitleMessage, ConfirmQuitMessage",
            "WB_GameMenu embeds WB_Common_Frame, WB_MainGame_DialogueText, WB_UINavButton_Text; refs T_GLASS_A_TYPEA_LOOP_0001_Sprite (PaperSprite), DialogueBox_*/EXPbar_* textures, Font_Main, SE sounds",
            "WB_TrickList text keys include SYS_00TRK_00_01-04 (Lv. 1/2/3/MAX), SYS_05BTN_MNU_050 ???, _051 Required Intoxication: {0}, _010 Drunken Deception; default props CardClass -> WB_TrickList_Card, RankPanelClass -> WB_TrickList_RankPanel, CardBackTexture -> T_CARD_I_99_Background (TrickList_Card/RankPanel are embedded through these classes)",
        ],
        "widgets": [
            "WB_GameMenu", "WB_GameMenu_OpenButton", "WB_GameMenu_QuitDialogue",
            "WB_GameMenu_SoulButton", "WB_TrickList", "WB_TrickList_Card",
            "WB_TrickList_RankPanel",
        ],
    },
    {
        "id": "main_game_hud",
        "title": "Main game battle HUD: board, scores, round counter, fam rule, rope, bonuses, dialogue",
        "kind": "screen",
        "role": "main_game_hud",
        "confidence": "confirmed",
        "description": (
            "Always-on battle HUD pieces for the drinking/board game: dialogue textbox, board "
            "layout with FEMME/YOU score panels and drink slot, level/round/turn counter, "
            "current/suggested fam rule banner + help dialog, rope interaction and drink-deck / "
            "overkill bonus callouts."
        ),
        "evidence": [
            "Folders MainGame, MainGame/Board, MainGame/Round, MainGame/FamRule, MainGame/Rope; native classes BCS_DialogueTextWidget, BCS_FamTrickHelpDialogWidget, BCS_OverkillBonusWidget (other widgets in this group are plain UserWidget Blueprints)",
            "WB_MainGame: functions Construct, Initialize, Out Coin UI, Pop Coin UI, PreConstruct; default prop 'Dialogue Class' -> WB_MainGame_DialogueText; embeds WB_Coin, WB_Common_OperateGuide, WB_GameMenu_OpenButton, WB_MainGame_CurrentFamRule, WB_MainGame_RountTurnCount, WB_MainGame_SelectGlassGuide, WB_MainGame_StatusCheckButton",
            "WB_MainGame_Board texts SYS_05BTN_BOARD_000 FEMME / _010 YOU; functions Initialize, OnStartGamePhase; embeds WB_MainGame_Board_Score; WB_MainGame_Board_Back embeds WB_MainGame_Board_Drink; WB_MainGame_Board_Drink functions Change DrinkData, Reset, default prop Current DrinkData -> DA_Drink_0040, texts 'XXXXXXXX' / '+5'",
            "WB_MainGame_Board_Score: animations Change_INST/Change_OLD_INST; functions CountUp, OnUpdatedAlcoholMax_Event, OnUpdatedAlcohol_Event, Play Change Value Animation, SetBCS_ViewModel_MainGameDrinkerStatus; default props Name, Score Text Color, CountUp Count",
            "WB_MainGame_RountTurnCount: text keys SYS_05BTN_TURN_000 'Level {0}', _010 'Round {0}', _020 TURN; functions FadeIn, FadeOut, Update Level Text; animations In_INST/Out_INST/RoundUp_INST; embeds WB_Guide_Button",
            "WB_MainGame_CurrentFamRule: text SYS_05BTN_ING_060 Femme's Deception, functions Start In / Start Out, animations In_INST/Out_INST, references WB_MainGame_FamTrickHelpDialog; WB_MainGame_FamTrickHelpDialog embeds WB_MainGame_SuggestFamRule + WB_TutorialDialogButton",
            "WB_MainGame_DialogueText: functions CompleteTextReveal, Update Text, On FinishRead, OnChangedCulture, Auto Out, Out, Tick; animations FadeIn_INST/FadeOut_INST/WaitLoop_INST; material MI_FontGlow_Outline; texts are 'WWWW...' placeholders",
            "WB_MainGame_Rope: animations Hide_INST/Show_INST/Use_INST, function FadeOut, texture Bacchus_GUI_11_Item_layout_...; WB_MainGame_DrinkDeckBonus: literal '+28' + SYS_05BTN_ING_010 Challenge Bonus, animations FadeIn/FadeOut; WB_OverkillBonus: native-only BCS_OverkillBonusWidget with no tree, default props BandBrush, TextFont, BandPosition, BandSize, refs Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi",
        ],
        "widgets": [
            "WB_MainGame", "WB_MainGame_DialogueText", "WB_MainGame_RountTurnCount",
            "WB_MainGame_Board", "WB_MainGame_Board_Back", "WB_MainGame_Board_Drink",
            "WB_MainGame_Board_Score", "WB_MainGame_CurrentFamRule",
            "WB_MainGame_SuggestFamRule", "WB_MainGame_FamTrickHelpDialog",
            "WB_MainGame_Rope", "WB_OverkillBonus", "WB_MainGame_DrinkDeckBonus",
        ],
    },
    {
        "id": "main_game_cards",
        "title": "Main game hand, skill-card and draw-card widgets",
        "kind": "screen",
        "role": "main_game_cards",
        "confidence": "confirmed",
        "description": (
            "Before-start hand overview (UINav screen listing starting cards; V2 is the current "
            "BattleHandClass), skill-card item, legacy simple BeforeStart, draw-card flow, "
            "skill-card draw animation and skill-card / skill-item selection widgets."
        ),
        "evidence": [
            "Folders MainGame, MainGame/BeforeStart, MainGame/DrawCard, MainGame/SelectSkillCard, MainGame/SelectSkillItem; native classes BCS_HandCardsWidget (extends BCS_MenuRootWidget) and UINavComponent (WB_MainGame_SkillCard)",
            "WB_MainGame_BeforeStart_V2: 85 tree nodes (largest widget in the inventory); functions Add Card, CustomNav_ToCard, CustomNav_ToHand, GetHandPageIndex, OnFocused_Event, OnReturn, OnSelected_Event, OnUnfocused_Event, Setup Navigation, SyncHandCards; texts SYS_05BTN_ING_030 Pick a Shot, _080 Hand Size Limit Exceeded, _081 Discard",
            "WB_MainGame_BeforeStart_V2 default props include DiscardBurnMaterial, DiscardBurnBakeMaterial, DiscardBurnFXClass, DiscardBurnSound, DiscardMessage, DiscardButtonLabel; property refs WB_CardBurnFX, WB_MainGame_StatusCheck, M_BurnPBake, M_SkillCardBurn, TrickCard_Lost sound; embeds WB_MainGame_SkillCard, WB_ChoiseHandItem_Right, WB_Coin, WB_CommonDialogue, WB_Common_Frame, WB_GameMenu_OpenButton, WB_MainGame_CurrentFamRule, WB_MainGame_DialogueText, WB_MainGame_StatusCheckButton, WB_UINavButton_NoImage",
            "WB_MainGame_SkillCard: functions CanUse, Change SkillData, Focused, OnNavigatedFrom, OnNavigatedTo, Pressed, UnFocusd; animations Error_INST/Focus_INST/Start_INST/UnFocus_INST; default props SkillData -> DA_SkillItemV2_0001, OnFocused, OnUnfocused, OnSelected",
            "WB_MainGame_DrawCard: animations FadeIn_INST/FadeOut_INST; functions Change To Card, On Drawed, PopCoinUI, OutCoinUI, Replace Tag, RequestFadeOut, Start Draw; embeds WB_Coin + WB_Common_Frame; WB_MainGame_SkillCard_Draw: animations ChangeToCard_INST/Draw_INST, functions Change To Card, GetDrawCardTexture, Request Draw, default props Skill Data -> DA_SkillItemV2_0003, Drink Data -> DA_Drink_0010",
            "WB_MainGame_SelectSkillCard embeds WB_CommonDialogue; WB_MainGame_SelectSkillItem texts 'もどる'/'獲得', default prop Skill Item Data -> DA_SkillItemV2_0001; WB_MainGame_SelectSkillItem_Hover embeds WB_CommonDialogue",
            "WB_MainGame_HandCheck default props BattleHandClass -> WB_MainGame_BeforeStart_V2, CardClass -> WB_MainGame_SkillCard, DialogueClass -> WB_CommonDialogue",
        ],
        "widgets": [
            "WB_MainGame_BeforeStart", "WB_MainGame_BeforeStart_V2", "WB_MainGame_SkillCard",
            "WB_MainGame_DrawCard", "WB_MainGame_SkillCard_Draw",
            "WB_MainGame_SelectSkillCard", "WB_MainGame_SelectSkillItem",
            "WB_MainGame_SelectSkillItem_Hover",
        ],
    },
    {
        "id": "main_game_actions",
        "title": "Main game phase widgets: status/hand check, select-glass guide, run-skill cut-in",
        "kind": "screen",
        "role": "main_game_actions",
        "confidence": "confirmed",
        "description": (
            "Turn-phase controls and overlays: View Status / View Hand buttons with status-check "
            "and hand-check panels, glass-selection guide, and the run-skill cut-in with its media "
            "player, chroma-key material, skip button and post-process volume actor."
        ),
        "evidence": [
            "Folders MainGame/SelectGlass, MainGame/StatusCheck, MainGame/RunSkill; native classes BCS_StatusCheckWidget, BCS_StatusCheckButton (WB_MainGame_StatusCheckButton and WB_MainGame_HandCheckButton), BCS_HandCheckWidget, BCS_RunSkillWidget",
            "WB_MainGame_StatusCheckButton text SYS_05BTN_ING_090 View Status; WB_MainGame_HandCheckButton text SYS_05BTN_ING_091 View Hand, default props Phase, ScreenClass -> WB_MainGame_HandCheck; WB_MainGame_HandCheck default props BattleHandClass/CardClass/DialogueClass and embeds WB_Common_Frame + WB_UINavButton_Text",
            "WB_MainGame_SelectGlassGuide text SYS_BATTLE_GRASSCHOSEN Choose, functions StartIn/StartOut, animations In_INST/Out_INST",
            "WB_MainGame_RunSkill: functions OnOpened, On Finished Show Desc, Skip Movie, SyncGamePause, End, Tick; animations Fade_INST/Finish_INST/Start_Full_INST/Start_INST; default props MediaPlayer, OnEnd; property refs MP_MainGame_Runskill, BaseM_ChromaKeySimple, Bacchus_GUI_03_FamLINE_fam_serif_shadow; embeds WB_Common_SkipButton + WB_MainGame_DialogueText",
            "Non-widget assets in MainGame/RunSkill: MP_MainGame_Runskill (MediaPlayer), MP_MainGame_Runskill_Video (MediaTexture), T_MainGame_RunSkillFrame (Texture2D), BP_RunSkillPostProcessVolume (BlueprintGeneratedClass)",
        ],
        "widgets": [
            "WB_MainGame_SelectGlassGuide", "WB_MainGame_StatusCheck",
            "WB_MainGame_StatusCheckButton", "WB_MainGame_HandCheck",
            "WB_MainGame_HandCheckButton", "WB_MainGame_RunSkill",
        ],
    },
    {
        "id": "main_game_results",
        "title": "Main game results: coin flip and drink result",
        "kind": "screen",
        "role": "main_game_results",
        "confidence": "confirmed",
        "description": (
            "Coin-flip first-player selection (paper flipbook + result banner) and the drink "
            "result panel showing player/fam result images with a two-digit counter built from "
            "N2 digit textures."
        ),
        "evidence": [
            "Folders MainGame/CoinFlip, MainGame/DrinkResult; all plain UserWidget Blueprints",
            "WB_CoinFlip embeds WB_PaperFlipbook; functions GetCurrentFlipbookFrame, IsCurrentFront?, Destruct, Construct; default prop OnPressed; WB_CoinFlipResult animation Start_INST",
            "WB_MainGame_DrinkResult: functions Show Result Fam, Show Result Player, Show Number Imager, Update Image, End; default props Drinked Player -> DA_Drink_0020, Drinked Fam -> DA_Drink_0010; animations FadeIn_Fam_INST, FadeIn_INST, FadeIn_Player_INST; embeds WB_MainGame_DrinkResult_Number",
            "WB_MainGame_DrinkResult_Number: default props Number, NumberTextures -> N2_-_Number_blackborder + N2_0..N2_9_Number_blackborder; functions GetNumberTexture, Init; animation FadeIn_INST; Common/Number/T2DA_Number (Texture2DArray) exists in the folder and is unreferenced by serialized properties",
        ],
        "widgets": [
            "WB_CoinFlip", "WB_CoinFlipResult", "WB_MainGame_DrinkResult",
            "WB_MainGame_DrinkResult_Number",
        ],
    },
    {
        "id": "choice",
        "title": "Hand choice prompt and generic choice list",
        "kind": "screen",
        "role": "choice_prompt",
        "confidence": "confirmed",
        "description": (
            "Dramatic left/right hand choice overlay (hand textures + T2DArray_Choise_Wait texture "
            "array, focus/yes/no animations, Chobi* command functions) plus a compact generic "
            "choice-list widget/button used for simple selections."
        ),
        "evidence": [
            "Folder Choice; native classes BCS_HandChoiceWidget (extends BCS_MenuRootWidget), BCS_ChoiceListWidget (WB_ChoiseSimple), UINavComponent (WB_ChoiseHandItem_Right, WB_ChoiseSimpleButton)",
            "WB_Choise: 56 tree nodes; animations FadeIn_INST/FadeOut_INST/Focus_HandLeft_INST/Focus_HandRight_INST/No_INST/No_Loop_INST/Yes_INST; functions ChobiSetText, ChobiSetChoices, ChobiSetSkillItem, ChobiSetTexture, ChobiSetTextureArray, ChobiChangeImage, ChobiChangeImageTexture, ChobiPlayIn, ChobiPlayOut, ChobiChoiceLeft, ChobiChoiceRight, Add SubWidget, Update Use Money Count",
            "WB_Choise default props: Text_Left, Text_Right, UseMoney, UseMoneyCount, OnPressedLeft/Right, OnPressedLeftFast/OnPressedRightFast, OnChoiceSelected, LockInputAfterSelectSeconds; literal texts '違う酒を頼む', 'この酒を飲む', placeholders 'XXXXXXXX'/'10'; refs T2DArray_Choise_Wait + Bacchus_GUI_06_HandUI_* textures; embeds WB_PlayerAnimation, WB_MainGame_HandCheckButton, WB_UINavButton_NoImage",
            "WB_ChoiseHandItem_Right: animations FadeIn/FadeOut/Focus/Yes, embeds WB_PlayerAnimation; WB_ChoiseSimple default props ChoiceButtonClass -> WB_ChoiseSimpleButton, HelpButtonClass -> WB_Guide_Button",
        ],
        "widgets": [
            "WB_Choise", "WB_ChoiseHandItem_Right", "WB_ChoiseSimple",
            "WB_ChoiseSimpleButton",
        ],
    },
    {
        "id": "comic",
        "title": "Comic event viewer (illustrated event cutscenes)",
        "kind": "screen",
        "role": "comic_event",
        "confidence": "confirmed",
        "description": (
            "Full-screen comic event/cutscene viewer with image switching, fade in/out, skip "
            "confirmation via WB_Setting_Confirm and the shared Chobi* command functions. "
            "Comic/Movie holds 11 BCS_FamAnimationDataAsset payloads (DA_ComicMovie_*) and the "
            "folder also has MP_Comic_Movie / MT_Comic_Movie media objects."
        ),
        "evidence": [
            "Folders Comic and Comic/Movie; native class BCS_ComicEventWidget; Comic/Movie contains 11 BCS_FamAnimationDataAsset payloads: DA_ComicMovie_Corrido, EV010_090, EV030_030, Painful, PlayerBloodVomit, PukeyCorrido, SpecialArt000/010/020/030, Title (FInstancedStruct payload not decoded by ui_probe); Comic/ also has MP_Comic_Movie + MT_Comic_Movie",
            "WB_ComicEvent: 20 tree nodes; functions Change Image, Update Display Image, Get Current Display Image, OnMouseMove, Add Move Input, Play FadeIn, Play FadeOut, ChobiSet*/ChobiChangeImage/ChobiPlayIn/ChobiPlayOut; animations ChangeImage_INST, FadeIn_INST, FadeOut_INST",
            "WB_ComicEvent default props: Texture, MoveLocation, SkipConfirmDialogClass -> WB_Setting_Confirm, SkipConfirmMessage; text SYS_CONTINUE_EVE_SKIP_NORMAL 'Skip the event scenes?'; refs T_EVENT_000_095, T_EVENT_000_120, Bacchus_GUI_03_FamLINE_fam_serif_shadow; embeds WB_Common_Frame, WB_Common_SkipButton, WB_MainGame_DialogueText",
        ],
        "widgets": ["WB_ComicEvent"],
    },
    {
        "id": "search_mode",
        "title": "Bar/search exploration mode: interaction, item get, soul results, reward accept, glass labels",
        "kind": "screen",
        "role": "search_mode",
        "confidence": "confirmed",
        "description": (
            "UI for the non-battle bar/search exploration scene (asset folder is spelled "
            "'SeachMode'): root HUD, input-guide button, item-get popup, reward-accept dialogue, "
            "level/round banner, soul-result screen + icon, soul-trick help and result panels "
            "(reusing game-menu trick card/rank widgets), and the world-space glass label."
        ),
        "evidence": [
            "Folder SeachMode + /Game/Bacchus/Gameplay/Prop/Glass/WB_GlassLabel; native classes BCS_InputGuideWidget, BCS_ItemGetWidget, BCS_LevelRoundBannerWidget, BCS_SoulResultWidget, BCS_SoulResultIcon, BCS_SoulTrickHelpDialogWidget, BCS_SoulTrickResultWidget",
            "WB_SearchMode itself has only 3 tree nodes, function Construct, animation FadeInMessage_INST, no FText and no serialized property refs; it embeds WB_Coin and WB_MainGame_DialogueText (search-mode text is fed at runtime)",
            "WB_SoulResult: 56 tree nodes, 13 texts (SYS_05BTN_MNU_020-023 stat labels, _060 OK, literal '(+0)'/'0'); default props SoulIconClass -> WB_SoulResult_SoulIcon, SoulButtonClass -> WB_GameMenu_SoulButton; embeds WB_Common_Frame + WB_UINavButton_Text",
            "WB_SoulTrickResult texts include SYS_00TRK_00_01-04 Lv. 1/2/3/MAX, SYS_05BTN_MNU_051 Required Intoxication: {0}, _050 ???, _010 Drunken Deception, _014 Back, _060 OK; default props CardClass -> WB_TrickList_Card, RankPanelClass -> WB_TrickList_RankPanel, CardBackTexture -> T_CARD_I_99_Background; WB_SoulTrickHelpDialog refs WB_TrickList_RankPanel and embeds WB_UINavButton_Text",
            "WB_ItemGet text SYS_05BTN_MNU_060 OK, embeds WB_CommonDialogue_ForSearch + WB_UINavButton_Text; WB_InteractInputButton animations FadeIn/FadeOut, functions OnHideGuide/OnShowGuide/Start/End; WB_RewardAcceptDialogue literal sample text 'サンプルダイアログ見出し１６文字' + placeholders",
            "WB_SearchLevelRoundBanner text keys SYS_05BTN_TURN_000/010 + literals 'Level {0}'/'Round {0}', default props LevelFormat/RoundFormat; WB_GlassLabel functions SetFocused/SetLabel, default props DigitTextures/DigitFocusTextures -> Common/Number N2_*/N3_* digit textures",
        ],
        "widgets": [
            "WB_SearchMode", "WB_InteractInputButton", "WB_ItemGet",
            "WB_RewardAcceptDialogue", "WB_SearchLevelRoundBanner", "WB_SoulResult",
            "WB_SoulResult_SoulIcon", "WB_SoulTrickHelpDialog", "WB_SoulTrickResult",
            "WB_GlassLabel",
        ],
    },
    {
        "id": "player_animation",
        "title": "Player/fam flipbook animation widget (Chobi* API)",
        "kind": "component",
        "role": "player_flipbook_animation",
        "confidence": "confirmed",
        "description": (
            "Texture-array driven player/fam frame animation widget (`Chobi*` function family) "
            "with auto-start/remove, chroma-key material toggle and max-frame/timer controls. "
            "It is the concrete implementation behind the brief's 'BCS_ChobiWidget' family; no "
            "class named BCS_ChobiWidget exists in this build (see mapping_clues)."
        ),
        "evidence": [
            "Folder PlayerAnimation; native class UserWidget",
            "WB_PlayerAnimation functions: Change Animation, ChobiChangeImage, ChobiChangeImageTexture, ChobiPlayIn, ChobiPlayOut, ChobiSetChoices, ChobiSetSkillItem, ChobiSetText, ChobiSetTexture, ChobiSetTextureArray, Construct, PreConstruct, Start Timer, Update Texture Index",
            "Default props: Texture2DArray, MaxFrame, Timer_UpdateTextureIndex, OnFinished, Auto Remove When Finished, AutoStart, Image Offset, Image Reverse Offset, UseChromaKey; animation FadeIn_INST; refs T2DArray_Player_Cheer + BaseM_T2DArrayAnimation; embedded by WB_Choise and WB_ChoiseHandItem_Right",
            "WB_Choise, WB_ComicEvent and WB_PlayerAnimation share the ChobiSet*/ChobiChangeImage/ChobiPlayIn/ChobiPlayOut functions; WB_MessageBlackBelt exposes ChobiSetText. Mapping lists BCS_ChobiWidgetInterface (Interface) but no BCS_ChobiWidget class",
        ],
        "widgets": ["WB_PlayerAnimation"],
    },
    {
        "id": "game_over",
        "title": "Growth screen / game over, level-up gauge and status-up",
        "kind": "screen",
        "role": "game_over_growth",
        "confidence": "confirmed",
        "description": (
            "End-of-run growth/game-over screen (BCS_GrowthScreenWidget) with level/EXP gauge, "
            "per-stat status-up rows, skip button, level-up OK dialog and retry/title/choice hooks."
        ),
        "evidence": [
            "Folder GameOver; native classes BCS_GrowthScreenWidget and BCS_TutorialDialogWidget (WB_LevelUpOk); WB_GameOver_Gauge / WB_GameOver_StatusUp are plain UserWidget Blueprints",
            "WB_GameOver: functions Add Status Up Item, Get Display Growth Name, Init, On Finish Update, On LevelUp, On Retry, On Title, Show Choise UI, SkipGrowth; animations FadeIn_INST/FadeOut_INST; default props bPlayFadeIn, LevelUpOkWidgetClass -> WB_LevelUpOk; embeds WB_Common_SkipButton + WB_GameOver_Gauge; no FText of its own",
            "WB_GameOver_Gauge: 19 tree nodes, animation LevelUp_INST; functions Init, SetXPTableDifficulty, SkipToEnd, Start Update, Update, Update Next XP, Update Text; default props 'LevelUp Satus Data', OnFinishUpdate, OnLevelUp; refs DataTable DT_PlayerLevelStatus, EXPbar_Positive/Negative textures, T_GLASS_A_TYPEA_LOOP_0001_Sprite; texts SYS_05BTN_MNU_015 LEVEL + numeric placeholders 10/50/10/100",
            "WB_GameOver_StatusUp: function Update, animation FadeIn_INST, default prop 'Category Text', refs Triangle_arrow + line_0316, texts 'XXXXXXXX'/'24'/'18'; WB_LevelUpOk embeds WB_TutorialDialogButton + WB_UINavButton_NoImage",
        ],
        "widgets": [
            "WB_GameOver", "WB_GameOver_Gauge", "WB_GameOver_StatusUp",
            "WB_LevelUpOk",
        ],
    },
    {
        "id": "ending",
        "title": "Ending screens and ending state widget",
        "kind": "screen",
        "role": "ending",
        "confidence": "confirmed",
        "description": (
            "Ending presentation widget with ending title (BAD END / PERDITION) plus the "
            "Gameplay/MainGame/State/ED state widget showing an Ending ID and returning to game over."
        ),
        "evidence": [
            "Folders Ending (+ Ending/Thumbnail with 11 unreferenced T_ENDING_000..100 textures) and Gameplay/MainGame/State/ED; native class BCS_EndingWidget",
            "WB_Ending literal texts: 'BAD END', 'PERDITION', '「これで永遠に一緒だね？」'; embeds WB_Common_Frame",
            "WB_Ending_Kari literal texts 'Ending ID 00' + JP line; functions Construct, To GameOver",
        ],
        "widgets": ["WB_Ending", "WB_Ending_Kari"],
    },
    {
        "id": "tips",
        "title": "Tips / notes list",
        "kind": "screen",
        "role": "tips_list",
        "confidence": "confirmed",
        "description": "Paged notes/tips list with entry widgets, data bound to DA_Tips.",
        "evidence": [
            "Folder Tips; native classes BCS_TipsListWidget, BCS_TipsEntryButton",
            "WB_TipsList text keys: SYS_BAR_TIPS Notes, SYS_05BTN_MNU_014 Back, SYS_05BTN_MNU_030 NEW (in Entry), literals '1 / 2', '＜', '＞'; default props TipsData -> /Game/Bacchus/Gameplay/MainGame/Tips/DA_Tips, EntryClass -> WB_TipsList_Entry, ColumnCount, EntriesPerPage, ReturnSound, LockedSound, OpenEntrySound, bBlocksGameMenu",
            "WB_TipsList_Entry: texts '？？？？？' + SYS_05BTN_MNU_030 NEW; functions OnNavigatedFrom, OnNavigatedTo",
        ],
        "widgets": ["WB_TipsList", "WB_TipsList_Entry"],
    },
    {
        "id": "operate_guide",
        "title": "Control / operate guide overlay",
        "kind": "component",
        "role": "operate_guide",
        "confidence": "likely",
        "description": "Small control hint list (BCS_OperateGuideItem) showing button glyph + action text; the shared instance carries three guide items.",
        "evidence": [
            "Folder OperateGuide; native class BCS_OperateGuideItem",
            "WB_Common_OperateGuide: 4 tree nodes (root + 3 WB_Common_OperateGuideItem children), literal texts '決定 / 引く' and 'ポーズ'",
            "WB_Common_OperateGuideItem: default prop In Text, functions Construct/PreConstruct, literal texts '選択' and 'Select'",
        ],
        "widgets": ["WB_Common_OperateGuide", "WB_Common_OperateGuideItem"],
    },
    {
        "id": "common_ui",
        "title": "Shared UI primitives: buttons, navigation buttons, dialogs, toasts and overlays",
        "kind": "component",
        "role": "common_component",
        "confidence": "confirmed",
        "description": (
            "Reusable UMG widgets and UINav button components under Common/, Common/Number, "
            "Common/Texture and UINav/ (plus gameplay-folder shared widgets): buttons, dialogs, "
            "toasts, skip/cancel/help controls, letterbox, black-belt message, paper flipbook, "
            "coin counter and concept/image helper widgets."
        ),
        "evidence": [
            "Folders Common (+ Common/Number, Common/Texture) and UINav; native classes BCS_ApproachMessageWidget, BCS_AutoSaveToastWidget, BCS_CommonFrameWidget, BCS_SkipButton (WB_Common_SkipButton + WB_Common_TrickCancelButton), BCS_HelpOpenButton, BCS_MessageBlackBeltWidget, BCS_TutorialDialogWidget, UINavComponent (WB_UINavButton_NoImage/Text/UseImage, WB_TutorialDialogButton, WB_ChoiseSimpleButton)",
            "Texts across the group: SYS_AUTOSAVE_000 Autosave Complete, literal Accept, SYS_05BTN_ING_022 Unavailable, SYS_05BTN_ING_021 Required Intoxication, SYS_05BTN_MNU_014 Back, SYS_05BTN_MNU_060 OK, SYS_05BTN_ING_060 Femme's Deception, 'スキップ', '選択'/'Select'",
            "High-fan-in shared widgets in widget_embedding_graph: WB_Common_Frame, WB_UINavButton_Text/NoImage/UseImage, WB_MainGame_DialogueText, WB_CommonDialogue, WB_Common_SkipButton, WB_PlayerAnimation, WB_Guide_Button, WB_Coin",
            "WB_Coin animations In_INST/Out_INST/ShowChangeValue_INST/Update_INST, functions On Update Coin, Sync Coin, Update Coin Text; WB_MessageBlackBelt ChobiSetText + Start_INST; WB_CommonDialogue functions Change Manual, Change By SkillItem, Update Skill Name Text, Request In, RequestOut, ApplyMainTextHeight",
            "WB_Common_Frame refs FRAME_HEADING_NORMAL/SERIF + T_MainGame_RunSkillFrame, Font_Heading/Font_Main, properties bAutoPlayFadeIn, HeadingFrameTexture, HeadingFrameSerifTexture; WB_Common_SkipButton literal 'スキップ'; WB_AutoSaveToast text SYS_AUTOSAVE_000",
        ],
        "widgets": [
            "WB_ApproachMessage", "WB_AutoSaveToast", "WB_Coin", "WB_CommonButton",
            "WB_CommonDialogue", "WB_CommonDialogue_ForSearch", "WB_Common_Frame",
            "WB_Common_SkipButton", "WB_Common_TrickCancelButton", "WB_Guide_Button",
            "WB_LetterBox", "WB_MessageBlackBelt", "WB_PaperFlipbook", "WB_SharedDialogue",
            "WB_ShowImageCommand", "WB_TutorialDialog", "WB_TutorialDialogButton",
            "WB_UINavButton_NoImage", "WB_UINavButton_Text", "WB_UINavButton_UseImage",
        ],
    },
    {
        "id": "fx",
        "title": "Card burn FX widget (Niagara UI)",
        "kind": "component",
        "role": "card_burn_fx",
        "confidence": "confirmed",
        "description": (
            "World/screen-space Niagara UI widget used when cards burn (skill card burn effect); "
            "bundled under Art/Prop/Skill/BurnFX and referenced by WB_MainGame_BeforeStart_V2."
        ),
        "evidence": [
            "Folder /Game/Bacchus/Art/Prop/Skill/BurnFX (outside Art/UI); native class UserWidget; tree contains a NiagaraUIWidget node",
            "References NiagaraSystem NS_CardBurnFX + Material M_UI_BurnFireField; property-referenced by WB_MainGame_BeforeStart_V2 via DiscardBurnFXClass (sibling refs there: M_BurnPBake, M_SkillCardBurn)",
        ],
        "widgets": ["WB_CardBurnFX"],
    },
    {
        "id": "engine_commonui",
        "title": "CommonUI virtual pointer widget (plugin-provided look)",
        "kind": "component",
        "role": "commonui_virtual_pointer",
        "confidence": "confirmed",
        "description": (
            "CommonUI plugin virtual cursor/pointer (hover/pressed/drag/hold progress states), "
            "cooked under /CommonUI; only relevant if the PS4 port keeps a virtual pointer."
        ),
        "evidence": [
            "Package /CommonUI/WBP_VirtualPointer; native class CommonUserWidget",
            "Functions Construct, PreConstruct, OnVirtualPointerHoldProgress, OnVirtualPointerVisualStateChanged, SetDefaultVisualState, SetDragVisualState, SetHoldVisualState, SetHoverVisualState, SetPressedVisualState",
            "References materials M_UI_HoldProgress and M_UI_VirtualPointer (both /CommonUI)",
        ],
        "widgets": ["WBP_VirtualPointer"],
    },
]

ROLE_OVERRIDES = {
    # boot / title
    "WB_Boot": "boot_disclaimer",
    "WB_LanguageSelect": "language_select",
    "WB_Title": "title_menu",
    "WB_Title_Logo": "title_logo",
    "WB_DifficultySelect": "difficulty_select",
    "WB_DifficultyCard": "difficulty_card",
    "WB_Credits": "credits_dialog",
    # settings
    "WB_Setting": "settings_menu",
    "WB_Setting_ChoiceButton": "settings_choice_button",
    "WB_Setting_ChoiceButtonLang": "settings_language_choice_button",
    "WB_Setting_Confirm": "settings_confirm_dialog",
    "WB_Setting_OptionList": "settings_option_list",
    "WB_Setting_OptionRow": "settings_option_row",
    "WB_Setting_TabButton": "settings_tab_button",
    "WB_Setting_VolumeRow": "settings_volume_row",
    # game menu
    "WB_GameMenu": "game_menu",
    "WB_GameMenu_OpenButton": "game_menu_open_button",
    "WB_GameMenu_QuitDialogue": "game_menu_quit_dialogue",
    "WB_GameMenu_SoulButton": "soul_button",
    "WB_TrickList": "trick_list",
    "WB_TrickList_Card": "trick_card",
    "WB_TrickList_RankPanel": "trick_rank_panel",
    # main game hud
    "WB_MainGame": "maingame_hud_root",
    "WB_MainGame_DialogueText": "maingame_dialogue_text",
    "WB_MainGame_RountTurnCount": "maingame_round_turn_counter",
    "WB_MainGame_Board": "maingame_board",
    "WB_MainGame_Board_Back": "maingame_board_back",
    "WB_MainGame_Board_Drink": "maingame_board_drink",
    "WB_MainGame_Board_Score": "maingame_board_score",
    "WB_MainGame_CurrentFamRule": "maingame_fam_rule_banner",
    "WB_MainGame_SuggestFamRule": "maingame_suggest_fam_rule",
    "WB_MainGame_FamTrickHelpDialog": "maingame_fam_trick_help",
    "WB_MainGame_Rope": "maingame_rope",
    "WB_OverkillBonus": "maingame_overkill_bonus",
    "WB_MainGame_DrinkDeckBonus": "maingame_drink_deck_bonus",
    # main game cards
    "WB_MainGame_BeforeStart": "maingame_before_start_legacy",
    "WB_MainGame_BeforeStart_V2": "maingame_before_start_hand",
    "WB_MainGame_SkillCard": "maingame_skill_card_item",
    "WB_MainGame_DrawCard": "maingame_draw_card",
    "WB_MainGame_SkillCard_Draw": "maingame_skill_card_draw",
    "WB_MainGame_SelectSkillCard": "maingame_select_skill_card",
    "WB_MainGame_SelectSkillItem": "maingame_select_skill_item",
    "WB_MainGame_SelectSkillItem_Hover": "maingame_select_skill_item_hover",
    # main game actions
    "WB_MainGame_SelectGlassGuide": "maingame_select_glass_guide",
    "WB_MainGame_StatusCheck": "maingame_status_check",
    "WB_MainGame_StatusCheckButton": "maingame_status_check_button",
    "WB_MainGame_HandCheck": "maingame_hand_check",
    "WB_MainGame_HandCheckButton": "maingame_hand_check_button",
    "WB_MainGame_RunSkill": "maingame_run_skill_cutin",
    # main game results
    "WB_CoinFlip": "maingame_coin_flip",
    "WB_CoinFlipResult": "maingame_coin_flip_result",
    "WB_MainGame_DrinkResult": "maingame_drink_result",
    "WB_MainGame_DrinkResult_Number": "maingame_drink_result_number",
    # choice
    "WB_Choise": "hand_choice_prompt",
    "WB_ChoiseHandItem_Right": "hand_choice_item",
    "WB_ChoiseSimple": "choice_list",
    "WB_ChoiseSimpleButton": "choice_list_button",
    # comic
    "WB_ComicEvent": "comic_event_viewer",
    # search mode
    "WB_SearchMode": "search_mode_root",
    "WB_InteractInputButton": "search_interact_button",
    "WB_ItemGet": "search_item_get",
    "WB_RewardAcceptDialogue": "search_reward_accept",
    "WB_SearchLevelRoundBanner": "search_level_round_banner",
    "WB_SoulResult": "soul_result",
    "WB_SoulResult_SoulIcon": "soul_result_icon",
    "WB_SoulTrickHelpDialog": "soul_trick_help_dialog",
    "WB_SoulTrickResult": "soul_trick_result",
    "WB_GlassLabel": "glass_world_label",
    # player animation / game over / ending
    "WB_PlayerAnimation": "player_flipbook_animation",
    "WB_GameOver": "growth_gameover_screen",
    "WB_GameOver_Gauge": "growth_level_gauge",
    "WB_GameOver_StatusUp": "growth_status_up",
    "WB_LevelUpOk": "levelup_confirm",
    "WB_Ending": "ending_screen",
    "WB_Ending_Kari": "ending_state_widget",
    # tips / operate guide
    "WB_TipsList": "tips_list",
    "WB_TipsList_Entry": "tips_list_entry",
    "WB_Common_OperateGuide": "operate_guide",
    "WB_Common_OperateGuideItem": "operate_guide_item",
    # common
    "WB_ApproachMessage": "approach_message",
    "WB_AutoSaveToast": "autosave_toast",
    "WB_Coin": "coin_counter",
    "WB_CommonButton": "common_button",
    "WB_CommonDialogue": "common_dialogue",
    "WB_CommonDialogue_ForSearch": "common_dialogue_search",
    "WB_Common_Frame": "common_frame",
    "WB_Common_SkipButton": "skip_button",
    "WB_Common_TrickCancelButton": "trick_cancel_button",
    "WB_Guide_Button": "help_button",
    "WB_LetterBox": "letter_box",
    "WB_MessageBlackBelt": "message_black_belt",
    "WB_PaperFlipbook": "paper_flipbook",
    "WB_SharedDialogue": "shared_dialogue",
    "WB_ShowImageCommand": "show_image_command",
    "WB_TutorialDialog": "tutorial_dialog",
    "WB_TutorialDialogButton": "tutorial_dialog_button",
    "WB_UINavButton_NoImage": "uinav_button_no_image",
    "WB_UINavButton_Text": "uinav_button_text",
    "WB_UINavButton_UseImage": "uinav_button_image",
    # fx / engine
    "WB_CardBurnFX": "card_burn_fx",
    "WBP_VirtualPointer": "commonui_virtual_pointer",
}

KIND_ORDER = [
    "widgets", "fonts", "textures", "texture_arrays", "materials", "media",
    "media_sources", "fx", "sprites", "sounds", "other", "scripts",
]
KIND_BY_CLASS = {
    "WidgetBlueprintGeneratedClass": "widgets",
    "Font": "fonts",
    "Texture2D": "textures",
    "Texture2DArray": "texture_arrays",
    "Material": "materials",
    "MaterialInstanceConstant": "materials",
    "MediaPlayer": "media",
    "MediaTexture": "media",
    "FileMediaSource": "media_sources",
    "SoundWave": "sounds",
    "SoundCue": "sounds",
    "NiagaraSystem": "fx",
    "PaperSprite": "sprites",
}

NOISE_EXPORT_TYPES = {
    "WidgetBlueprintGeneratedClass",
    "WidgetTree",
    "WidgetAnimation",
    "WidgetNavigation",
    "ComponentDelegateBinding",
    "Function",
}

SKIP_NODE_PROPS = {
    "Slots", "Slot", "Parent", "Content", "RootWidget", "Navigation",
    "UberGraphFrame", "bHasScriptImplementedTick", "bHasScriptImplementedPaint",
}

SKIP_DEFAULT_PROPS = {
    "UberGraphFrame", "bHasScriptImplementedTick", "bHasScriptImplementedPaint",
}

SLOT_PROP_MAP = [
    ("Padding", "padding"),
    ("Size", "size"),
    ("HorizontalAlignment", "horizontal_alignment"),
    ("VerticalAlignment", "vertical_alignment"),
]

PLACEHOLDER_RE = re.compile(r"^[?XxWa* ]+$")
TIMELINE_FN_RE = re.compile(r"^(Finished|OnCompleted|OnAborted|OnStarted|OnFailed)_[0-9A-Fa-f]{32}$")
BOUND_EVENT_RE = re.compile(
    r"^BndEvt__(?P<widget>.+)_K2Node_ComponentBoundEvent_(?P<idx>\d+)_(?P<event>.+)__DelegateSignature$"
)


# ---------------------------------------------------------------------------
# Loading + localization
# ---------------------------------------------------------------------------


class Context:
    def __init__(self, raw: dict, raw_path: Path, raw_bytes: bytes):
        self.raw = raw
        self.raw_path = raw_path
        self.raw_bytes = raw_bytes
        self.raw_sha = sha256_bytes(raw_bytes)

        if raw.get("schema") != PROBE_SCHEMA:
            raise SystemExit(f"unexpected probe schema: {raw.get('schema')!r} (expected {PROBE_SCHEMA!r})")

        self.ui_packages = [dict(x) for x in raw["ui_packages"]]
        self.ui_by_pkg = {x["package"]: x for x in self.ui_packages}
        if len(self.ui_by_pkg) != len(self.ui_packages):
            raise SystemExit("duplicate package paths in ui_packages")
        self.ui_pkg_set = set(self.ui_by_pkg)
        self.package_classes = raw.get("package_classes", {})
        self.asset_hints = raw.get("asset_hints", {})
        self.mapping_supertypes = raw.get("mapping_supertypes", {})
        self.mapping_widget_types = raw.get("mapping_widget_types", [])

        # localization tables (language casing differs in System table)
        self.languages = list(raw["localization_tables"][0]["languages"]) if raw["localization_tables"] else []
        self.loc_entries = {}
        self.loc_by_key = {}
        self.table_summaries = []
        casing_notes = []
        base_raw = list(self.languages)
        for t in raw["localization_tables"]:
            idx = {norm_lang(l): i for i, l in enumerate(t["languages"])}
            if list(t["languages"]) != base_raw:
                casing_notes.append(f"{t['asset']} ({', '.join(t['languages'])})")
            ie, ij = idx["en"], idx["ja"]
            for e in t["entries"]:
                texts = e["texts"]
                rec = {
                    "table": t["asset"],
                    "key": e["key"],
                    "en": texts[ie] if ie < len(texts) else "",
                    "ja": texts[ij] if ij < len(texts) else "",
                }
                self.loc_entries[(t["asset"], e["key"])] = rec
                self.loc_by_key.setdefault(e["key"], rec)
            self.table_summaries.append({
                "asset": t["asset"],
                "file": t.get("file"),
                "entry_count": len(t["entries"]),
                "languages": len(t["languages"]),
            })
        self.loc_casing_note = casing_notes

        # per-UI-package reference graph
        self.refs = {}  # pkg -> {target: {"count": n, "type_hints": set()}}
        for pkg in self.ui_packages:
            self.refs[pkg["package"]] = collect_package_refs(pkg)

        self.widget_pkgs = [x for x in self.ui_packages if x["cooked_class"] == "WidgetBlueprintGeneratedClass"]
        self.widget_names = sorted(x["package"].rsplit("/", 1)[-1] for x in self.widget_pkgs)
        if len(set(self.widget_names)) != len(self.widget_names):
            raise SystemExit("duplicate widget names among widget Blueprints")
        self.widget_by_name = {x["package"].rsplit("/", 1)[-1]: x for x in self.widget_pkgs}
        self.widget_name_by_pkg = {x["package"]: x["package"].rsplit("/", 1)[-1] for x in self.widget_pkgs}

    def asset_id(self, package: str) -> str:
        if package.startswith(ART_UI_PREFIX):
            return package[len(ART_UI_PREFIX):]
        return package

    def folder_of(self, package: str) -> str:
        if package.startswith(ART_UI_PREFIX):
            rel = package[len(ART_UI_PREFIX):]
            return rel.rsplit("/", 1)[0] if "/" in rel else ""
        if package.startswith(WIDGET_FOLDER_PREFIX):
            return package[len(WIDGET_FOLDER_PREFIX):].rsplit("/", 1)[0]
        return package.lstrip("/").rsplit("/", 1)[0]

    # -- text helpers -------------------------------------------------------

    def resolve_key(self, table: str, key: str):
        rec = self.loc_entries.get((table, key))
        if rec is None:
            rec = self.loc_by_key.get(key)
        return rec

    def ftext_plain(self, v: dict) -> str:
        if v.get("history") == "StringTableEntry":
            key = v.get("key") or ""
            rec = self.resolve_key(v.get("table") or "", key)
            if rec:
                label = f"{key}: {one_line(rec['en'], 120)}"
            else:
                label = f"{key} (unresolved)"
        else:
            label = one_line(v.get("localized") or v.get("source") or v.get("text") or "", 160)
        return label

    def ftext_record(self, v: dict) -> dict:
        if v.get("history") == "StringTableEntry":
            table = v.get("table") or ""
            key = v.get("key") or ""
            rec = self.resolve_key(table, key)
            out = {"table": table, "key": key}
            if rec:
                out["en"] = rec["en"]
                out["ja"] = rec["ja"]
                if rec["table"] != table:
                    out["resolved_from_table"] = rec["table"]
            else:
                out["unresolved"] = True
                if v.get("source"):
                    out["source"] = v["source"]
            return out
        val = v.get("localized") or v.get("source") or v.get("text") or ""
        out = {"literal": val}
        if v.get("source") and v.get("localized") and v["source"] != v["localized"]:
            out["source"] = v["source"]
        if v.get("namespace"):
            out["namespace"] = v["namespace"]
        return out

    # -- generic value cleaning --------------------------------------------

    def clean_value(self, v, text_mode: str = "plain"):
        if is_ftext(v):
            return self.ftext_plain(v) if text_mode == "plain" else self.ftext_record(v)
        if isinstance(v, dict):
            out = {}
            for k, val in v.items():
                if k == "ResourceObject" and isinstance(val, str):
                    out[k] = canonical_ref_string(val)
                else:
                    out[k] = self.clean_value(val, text_mode)
            return out
        if isinstance(v, list):
            return [self.clean_value(x, text_mode) for x in v]
        if isinstance(v, str):
            return canonical_ref_string(v)
        return v

    # -- references ---------------------------------------------------------

    def classify_ref(self, target: str, type_hints) -> tuple[str, str | None]:
        cls = self.package_classes.get(target)
        if target.startswith("/Script/"):
            return "scripts", cls
        if cls:
            return KIND_BY_CLASS.get(cls, "other"), cls
        hints = sorted(type_hints or [])
        if "Class" in hints and not cls:
            return "scripts", None
        for h in hints:
            if h in KIND_BY_CLASS:
                return KIND_BY_CLASS[h], None
        return "other", None


def collect_package_refs(pkg: dict) -> dict:
    counts = collections.defaultdict(lambda: {"count": 0, "type_hints": set()})
    own = pkg["package"]

    def walk(v):
        if is_ftext(v):
            return
        if isinstance(v, dict):
            for z in v.values():
                walk(z)
        elif isinstance(v, list):
            for z in v:
                walk(z)
        elif isinstance(v, str):
            matched = False
            for m in ANY_REF_RE.finditer(v):
                inner = m.group(2)
                if inner.startswith("/"):
                    matched = True
                    tgt = norm_package(inner)
                    if tgt.startswith("/") and tgt.count("/") >= 2 and tgt != own:
                        rec = counts[tgt]
                        rec["count"] += 1
                        rec["type_hints"].add(m.group(1))
            if not matched and v.startswith("/") and " " not in v and v.count("/") >= 2:
                tgt = norm_package(v)
                if tgt != own:
                    counts[tgt]["count"] += 1

    for e in pkg["exports"]:
        for p in e.get("properties", []):
            walk(p.get("value"))
    return dict(counts)


# ---------------------------------------------------------------------------
# Widget tree reconstruction
# ---------------------------------------------------------------------------


def prop_value(export: dict, name: str):
    for p in export.get("properties", []):
        if p["name"] == name:
            return p["value"]
    return None


def is_noise_export(e: dict) -> bool:
    t = e.get("export_type") or ""
    return t in NOISE_EXPORT_TYPES or t.startswith("MovieScene")


def wt_tail(ref) -> str | None:
    if not isinstance(ref, str):
        return None
    marker = ":WidgetTree."
    i = ref.find(marker)
    if i == -1:
        return None
    return ref[i + len(marker):].rstrip("'")


def resolve_named(ref, names: set[str]) -> str | None:
    tail = wt_tail(ref)
    if tail is None:
        return None
    if tail in names:
        return tail
    cands = [n for n in names if tail.endswith("." + n)]
    if cands:
        return max(cands, key=len)
    return None


def build_slot(ctx: Context, sprops: dict) -> dict:
    slot = {}
    ld = sprops.get("LayoutData")
    if isinstance(ld, dict):
        layout = {}
        for k in ("Offsets", "Anchors", "Alignment"):
            if k in ld and ld[k] not in (None, "", {}):
                layout[k.lower()] = ctx.clean_value(ld[k])
        if layout:
            slot["layout_data"] = layout
    for raw_k, out_k in SLOT_PROP_MAP:
        if raw_k in sprops:
            v = strip_enum(ctx.clean_value(sprops[raw_k]))
            if v not in (None, "", {}):
                slot[out_k] = v
    if sprops.get("bAutoSize") is True:
        slot["auto_size"] = True
    z = sprops.get("ZOrder")
    if isinstance(z, int) and z != 0:
        slot["z_order"] = z
    return slot


def clean_node_props(ctx: Context, export: dict) -> tuple[dict, bool]:
    props = {}
    is_var = False
    for p in export.get("properties", []):
        pn = p["name"]
        if pn == "bIsVariable":
            is_var = bool(p["value"])
            continue
        if pn in SKIP_NODE_PROPS or pn.startswith("bOverride_"):
            continue
        val = ctx.clean_value(p["value"], "plain")
        if pn in ("Visibility", "HorizontalAlignment", "VerticalAlignment"):
            val = strip_enum(val)
        if pn == "Visibility" and val == "Visible":
            continue
        if isinstance(val, bool) and val is False:
            continue
        if val is None or val == "" or val == {} or val == []:
            continue
        props[pn] = val
    return props, is_var


def build_widget_tree(ctx: Context, pkg: dict):
    """Reconstruct the UMG widget tree of one Widget Blueprint package.

    Returns ``(tree, stats, errors, facts)``.

    Key details of the cooked unversioned data:

    * Widget tree nodes are the exports whose ``outer_index`` is the
      ``WidgetTree`` export and that are not class/tree/animation/slot objects.
      Widget *names* are unique within the tree, but slot export *names* are not
      unique across a package (e.g. several panels each own an ``OverlaySlot_0``).
      Every slot export's ``outer_index`` is its parent panel's ``export_index``,
      so slots are keyed by export index and the ``Slots`` array of a panel is
      matched by ``(parent name, slot name)`` via the ``:WidgetTree.<Parent>.<Slot>``
      reference tail.
    """
    exports = pkg["exports"]
    wt = next((e for e in exports if e["export_type"] == "WidgetTree"), None)
    facts = {"slot_count": 0, "notes": []}
    if wt is None:
        return None, None, [], {"notes": ["no WidgetTree export"]}

    wt_idx = wt["export_index"]
    widget_by_name = {}
    widget_by_idx = {}
    for e in exports:
        if e.get("outer_index") == wt_idx and not is_noise_export(e):
            widget_by_name[e["name"]] = e
            widget_by_idx[e["export_index"]] = e
    if not widget_by_name:
        return None, None, [], {"notes": ["WidgetTree has no widget node exports (native-only widget)"]}
    widget_names = set(widget_by_name)

    root_name = resolve_named(prop_value(wt, "RootWidget"), widget_names)
    if not root_name:
        return None, None, [f"WidgetTree.RootWidget reference could not be resolved: {prop_value(wt, 'RootWidget')!r}"], facts

    # slots keyed by export_index; parent panel = slot.outer_index
    slots_by_idx = {}
    for e in exports:
        t = e.get("export_type") or ""
        if t.endswith("Slot"):
            slots_by_idx[e["export_index"]] = {
                "index": e["export_index"],
                "name": e["name"],
                "parent_idx": e.get("outer_index"),
                "props": {p["name"]: p["value"] for p in e.get("properties", [])},
            }

    errors = []
    children_by_parent = collections.defaultdict(list)  # parent export idx -> [(slot_idx, child_name)]
    slot_content = {}
    for sidx in sorted(slots_by_idx):
        s = slots_by_idx[sidx]
        sp = s["props"]
        parent_name = resolve_named(sp.get("Parent"), widget_names)
        child_name = resolve_named(sp.get("Content"), widget_names)
        parent_export = widget_by_idx.get(s["parent_idx"])
        actual_parent = parent_export["name"] if parent_export else None
        if parent_name != actual_parent:
            errors.append(
                f"slot {s['name']} (#{sidx}): Parent ref {parent_name!r} != outer panel {actual_parent!r}"
            )
            continue
        if not child_name:
            errors.append(f"slot {s['name']} (#{sidx}): unresolved Content {sp.get('Content')!r}")
            continue
        slot_content[sidx] = child_name
        children_by_parent[s["parent_idx"]].append((sidx, child_name))

    # order each panel's children by its serialized Slots array when available
    ordered_children = {}
    for pidx, pe in widget_by_idx.items():
        links = children_by_parent.get(pidx, [])
        if not links:
            ordered_children[pidx] = []
            continue
        by_slot_idx = {sidx: cn for sidx, cn in links}
        by_slot_name = {slots_by_idx[sidx]["name"]: sidx for sidx in by_slot_idx}
        order = []
        slots_val = prop_value(pe, "Slots")
        if isinstance(slots_val, dict) and isinstance(slots_val.get("items"), list):
            pname = pe["name"]
            for item in slots_val["items"]:
                t = wt_tail(item)
                if t is None:
                    continue
                sn = None
                if t.startswith(pname + ".") and t[len(pname) + 1:] in by_slot_name:
                    sn = t[len(pname) + 1:]
                elif t in by_slot_name:
                    sn = t
                if sn is not None:
                    sidx = by_slot_name[sn]
                    if sidx not in order:
                        order.append(sidx)
        # any slot linked via Parent/outer but absent from the Slots array: append in slot-name order
        for sidx in sorted(by_slot_idx, key=lambda i: slots_by_idx[i]["name"]):
            if sidx not in order:
                order.append(sidx)
        ordered_children[pidx] = [(sidx, by_slot_idx[sidx]) for sidx in order]

    reached = set()
    node_types = collections.Counter()
    variable_names = []
    max_depth = [0]

    def make_node(name: str, slot_idx: int | None, depth: int) -> dict:
        e = widget_by_name[name]
        eidx = e["export_index"]
        if eidx in reached:
            errors.append(f"cycle/duplicate node {name}")
            return {"name": name, "type": e["export_type"]}
        reached.add(eidx)
        max_depth[0] = max(max_depth[0], depth)
        node = {"name": name, "type": e["export_type"]}
        node_types[e["export_type"]] += 1
        if e.get("class") and e["class"] != e["export_type"]:
            node["class"] = e["class"]
        if slot_idx is not None:
            slot = build_slot(ctx, slots_by_idx[slot_idx]["props"])
            if slot:
                node["slot"] = slot
        props, is_var = clean_node_props(ctx, e)
        if is_var:
            node["is_variable"] = True
            variable_names.append(name)
        if props:
            node["props"] = props
        kids = ordered_children.get(eidx, [])
        if kids:
            node["children"] = [make_node(cn, sidx, depth + 1) for sidx, cn in kids]
        return node

    tree = make_node(root_name, None, 0)

    expected = set(widget_by_idx)
    unreached = sorted(widget_by_idx[i]["name"] for i in (expected - reached))
    if unreached:
        errors.append(f"unreached widget exports: {unreached}")
    unused_slots = sorted(slots_by_idx[i]["name"] for i in (set(slots_by_idx) - set(slot_content)))
    if unused_slots:
        errors.append(f"unused slot exports: {unused_slots}")
    facts["slot_count"] = len(slot_content)
    stats = {
        "nodes": len(reached),
        "max_depth": max_depth[0],
        "slot_count": len(slot_content),
        "node_types": dict(sorted(node_types.items())),
        "variable_count": len(variable_names),
    }
    facts["variables"] = sorted(variable_names)
    return tree, stats, errors, facts


# ---------------------------------------------------------------------------
# FText / fonts / widget details
# ---------------------------------------------------------------------------


def collect_ftexts(ctx: Context, node: str, prop: str, value, out: list):
    if is_ftext(value):
        out.append((node, prop, value))
        return
    if isinstance(value, dict):
        for z in value.values():
            collect_ftexts(ctx, node, prop, z, out)
    elif isinstance(value, list):
        for z in value:
            collect_ftexts(ctx, node, prop, z, out)


def collect_font_dicts(value, out: list):
    if isinstance(value, dict):
        fo = value.get("FontObject")
        if isinstance(fo, str):
            out.append({
                "package": canonical_ref_string(fo),
                "typeface": value.get("TypefaceFontName"),
                "size": value.get("Size"),
            })
        for z in value.values():
            collect_font_dicts(z, out)
    elif isinstance(value, list):
        for z in value:
            collect_font_dicts(z, out)


def extract_animations(pkg: dict) -> list[dict]:
    anims = []
    for e in pkg["exports"]:
        if e["export_type"] != "WidgetAnimation":
            continue
        props = {p["name"]: p["value"] for p in e.get("properties", [])}
        bindings = []
        ab = props.get("AnimationBindings")
        if isinstance(ab, dict) and isinstance(ab.get("items"), list):
            for it in ab["items"]:
                if not isinstance(it, dict):
                    continue
                b = {"widget": it.get("WidgetName")}
                sw = it.get("SlotWidgetName")
                if sw and sw != "None":
                    b["slot_widget"] = sw
                if it.get("bIsRootWidget"):
                    b["is_root"] = True
                dyn = it.get("DynamicBinding")
                if isinstance(dyn, dict) and dyn.get("Function") not in (None, "", "None"):
                    b["dynamic_function"] = dyn.get("Function")
                bindings.append(b)
        rec = {"name": e["name"]}
        label = props.get("DisplayLabel")
        if label and label != e["name"]:
            rec["display_label"] = label
        rec["bindings"] = bindings
        anims.append(rec)
    anims.sort(key=lambda z: z["name"])
    return anims


def extract_functions(pkg: dict) -> tuple[list[str], list[dict], int]:
    funcs = []
    bound_events = []
    timeline = 0
    seen_bound = set()
    for e in pkg["exports"]:
        if e["export_type"] != "Function":
            continue
        name = e["name"]
        if name.startswith("ExecuteUbergraph") or name.startswith("Default__"):
            continue
        m = BOUND_EVENT_RE.match(name)
        if name.startswith("BndEvt__"):
            if m:
                key = (m.group("widget"), m.group("event"))
                if key not in seen_bound:
                    seen_bound.add(key)
                    bound_events.append({"widget": m.group("widget"), "event": m.group("event")})
            continue
        if name.endswith("__DelegateSignature"):
            continue
        if TIMELINE_FN_RE.match(name):
            timeline += 1
            continue
        funcs.append(name)
    return sorted(set(funcs)), sorted(bound_events, key=lambda z: (z["widget"], z["event"])), timeline


def build_widget_record(ctx: Context, pkg: dict, group_by_widget: dict, tier_by_widget: dict,
                        role_group_by_widget: dict, internal_refs_count: dict, font_usage: dict) -> dict:
    name = pkg["package"].rsplit("/", 1)[-1]
    exports = pkg["exports"]
    errors = []

    # native parent from Default__ export class hierarchy
    default_export = None
    for e in exports:
        if e["name"].startswith("Default__") and not is_noise_export(e):
            default_export = e
            break
    generated_class = pkg.get("primary_export_name") or f"{name}_C"
    native_parent = None
    if default_export:
        hier = default_export.get("class_hierarchy") or []
        gen = hier[0] if hier else generated_class
        if len(hier) > 1:
            native_parent = hier[1]
        elif pkg.get("primary_class_hierarchy"):
            ph = pkg["primary_class_hierarchy"]
            native_parent = ph[1] if len(ph) > 1 else None
    native_chain = []
    if native_parent:
        c = native_parent
        guard = 0
        while c and c not in native_chain and guard < 20:
            guard += 1
            native_chain.append(c)
            nxt = ctx.mapping_supertypes.get(c)
            if not nxt or nxt == c:
                break
            c = nxt

    tree, stats_or_err, tree_error_list, facts = build_widget_tree(ctx, pkg)
    if tree is not None and stats_or_err is not None:
        tree_stats = stats_or_err
    else:
        tree_stats = None
        errors.extend(tree_error_list)

    animations = extract_animations(pkg)
    functions, bound_events, timeline_callbacks = extract_functions(pkg)

    # default class properties
    default_props = {}
    if default_export:
        for p in default_export.get("properties", []):
            if p["name"] in SKIP_DEFAULT_PROPS:
                continue
            default_props[p["name"]] = ctx.clean_value(p["value"], "record")

    # texts + font usage across non-noise exports
    ftext_occurrences = []
    texts = []
    seen_texts = set()
    for e in exports:
        if is_noise_export(e):
            continue
        node_name = e["name"]
        for p in e.get("properties", []):
            collect_ftexts(ctx, node_name, p["name"], p.get("value"), ftext_occurrences)
            fonts = []
            collect_font_dicts(p.get("value"), fonts)
            for f in fonts:
                fu = font_usage.setdefault(f["package"], {
                    "assets": set(), "widgets": set(), "typefaces": set(),
                    "sizes": set(), "occurrences": 0,
                })
                fu["assets"].add(ctx.asset_id(pkg["package"]))
                fu["widgets"].add(name)
                if f["typeface"] and f["typeface"] != "None":
                    fu["typefaces"].add(f["typeface"])
                if f["size"] is not None:
                    fu["sizes"].add(f["size"])
                fu["occurrences"] += 1
    for node_name, prop, ft in ftext_occurrences:
        rec = ctx.ftext_record(ft)
        key = json.dumps({"node": node_name, "prop": prop, **rec}, ensure_ascii=False, sort_keys=True)
        if key in seen_texts:
            continue
        seen_texts.add(key)
        texts.append({"node": node_name, "prop": prop, **rec})
    texts.sort(key=lambda z: (z["node"], z["prop"], z.get("key") or z.get("literal") or ""))

    # references grouped by kind
    refs = ctx.refs[pkg["package"]]
    grouped = collections.defaultdict(list)
    for target in sorted(refs):
        rec = refs[target]
        kind, cls = ctx.classify_ref(target, rec["type_hints"])
        entry = {
            "package": target,
            "name": target.rsplit("/", 1)[-1],
            "count": rec["count"],
        }
        if kind != "widgets":
            entry["scope"] = "ui" if target in ctx.ui_pkg_set else "external"
            if cls:
                entry["class"] = cls
        grouped[kind].append(entry)
    references = {k: grouped[k] for k in KIND_ORDER if k in grouped}
    for k in sorted(grouped):
        if k not in references:
            references[k] = grouped[k]

    referrers = sorted(
        ctx.widget_name_by_pkg[r] if r in ctx.widget_name_by_pkg else ctx.asset_id(r)
        for r in internal_refs_count.get(pkg["package"], [])
    )

    gid = group_by_widget[name]
    group = role_group_by_widget[gid]
    record = {
        "name": name,
        "id": ctx.asset_id(pkg["package"]),
        "package": pkg["package"],
        "file": pkg["file"],
        "scope": pkg["scope"],
        "folder": ctx.folder_of(pkg["package"]),
        "generated_class": generated_class,
        "native_parent": native_parent,
        "native_chain": native_chain,
        "group": gid,
        "role": ROLE_OVERRIDES.get(name, group["role"]),
        "role_confidence": group["confidence"],
        "reconstruction_tier": tier_by_widget[name],
        "counts": {
            "exports": pkg["export_count"],
            "top_level_exports": pkg["top_level_export_count"],
            "properties": pkg["property_count"],
            "widget_tree_nodes": tree_stats["nodes"] if tree_stats else 0,
            "animations": len(animations),
            "functions": len(functions),
            "bound_events": len(bound_events),
        },
        "widget_tree": tree if tree is not None else None,
        "tree_stats": tree_stats,
        "variables": facts.get("variables", []),
        "animations": animations,
        "functions": functions,
        "bound_events": bound_events,
        "drawing_callbacks_skipped": timeline_callbacks,
        "default_properties": default_props,
        "texts": texts,
        "references": references,
        "embeds": [],
        "embedded_by": [],
        "referenced_by": referrers,
    }
    if errors:
        record["tree_errors"] = errors
    if tree is None and not errors:
        note = facts["notes"][0] if facts.get("notes") else "No WidgetTree root resolved"
        record["notes"] = [
            f"{note}; inspect default_properties for native styling (widget has no Blueprint widget tree)."
        ]
    elif tree is None:
        record["notes"] = [f"No widget tree: {errors[0]}"]
    return record


# ---------------------------------------------------------------------------
# Main analysis
# ---------------------------------------------------------------------------


def validate_definitions(ctx: Context):
    all_widgets = set(ctx.widget_names)
    # role groups partition
    seen = {}
    for g in ROLE_GROUPS:
        for w in g["widgets"]:
            if w in seen:
                raise SystemExit(f"widget {w} appears in groups {seen[w]} and {g['id']}")
            if w not in all_widgets:
                raise SystemExit(f"unknown widget {w} in group {g['id']}")
            seen[w] = g["id"]
    missing = sorted(all_widgets - set(seen))
    if missing:
        raise SystemExit(f"widgets missing from ROLE_GROUPS: {missing}")
    # priority tiers partition
    seen_t = {}
    for t in PRIORITY_TIERS:
        for w in t["widgets"]:
            if w in seen_t:
                raise SystemExit(f"widget {w} appears in tiers {seen_t[w]} and {t['tier']}")
            if w not in all_widgets:
                raise SystemExit(f"unknown widget {w} in tier {t['tier']}")
            seen_t[w] = t["tier"]
    missing_t = sorted(all_widgets - set(seen_t))
    if missing_t:
        raise SystemExit(f"widgets missing from PRIORITY_TIERS: {missing_t}")
    # every widget gets a specific role
    missing_role = sorted(w for w in all_widgets if w not in ROLE_OVERRIDES)
    if missing_role:
        raise SystemExit(f"widgets missing from ROLE_OVERRIDES: {missing_role}")


def analyze(raw: dict, raw_path: Path, raw_bytes: bytes) -> dict:
    ctx = Context(raw, raw_path, raw_bytes)
    validate_definitions(ctx)

    group_by_widget = {}
    role_group_by_widget = {}
    for g in ROLE_GROUPS:
        role_group_by_widget[g["id"]] = g
        for w in g["widgets"]:
            group_by_widget[w] = g["id"]
    tier_by_widget = {}
    for t in PRIORITY_TIERS:
        for w in t["widgets"]:
            tier_by_widget[w] = t["tier"]

    # reverse internal graph across ALL UI packages
    internal_refs_count = collections.defaultdict(list)  # target -> [referrer pkg]
    for pkg in ctx.ui_packages:
        for target in ctx.refs[pkg["package"]]:
            if target in ctx.ui_pkg_set and target != pkg["package"]:
                internal_refs_count[target].append(pkg["package"])

    font_usage = {}
    widgets = []
    for pkg in sorted(ctx.widget_pkgs, key=lambda z: z["package"]):
        widgets.append(build_widget_record(
            ctx, pkg, group_by_widget, tier_by_widget, role_group_by_widget,
            internal_refs_count, font_usage,
        ))

    # sanity: widget names unique + all 101 have trees or expected note
    widget_by_name = {w["name"]: w for w in widgets}
    widget_nodes_total = sum(w["counts"]["widget_tree_nodes"] for w in widgets)
    tree_errors = [(w["name"], w["tree_errors"]) for w in widgets if w.get("tree_errors")]
    if tree_errors:
        raise SystemExit(f"widget tree reconstruction errors: {tree_errors}")
    widgets_with_tree = [w["name"] for w in widgets if w["widget_tree"] is not None]
    widgets_without_tree = [w["name"] for w in widgets if w["widget_tree"] is None]

    # widget-to-widget embedding derived from child widget class names in the trees
    # (node.type == "<WidgetName>_C"); merge embedders into referenced_by so the
    # reverse dependency view is complete even though import-table edges are absent.
    embedders = collections.defaultdict(set)
    for w in widgets:
        found = set()

        def walk(node):
            if not isinstance(node, dict):
                return
            t = node.get("type") or ""
            if t.endswith(WIDGET_CLASS_SUFFIX):
                base = t[: -len(WIDGET_CLASS_SUFFIX)]
                if base in widget_by_name and base != w["name"]:
                    found.add(base)
            for c in node.get("children") or []:
                walk(c)

        walk(w.get("widget_tree"))
        w["embeds"] = sorted(found)
        for base in found:
            embedders[base].add(w["name"])
    widget_embedding_graph = {}
    embed_edges = 0
    for w in widgets:
        emb = sorted(embedders.get(w["name"], set()))
        w["embedded_by"] = emb
        embed_edges += len(w["embeds"])
        merged = (set(w.get("referenced_by", [])) | set(emb)) - {w["name"]}
        w["referenced_by"] = sorted(merged)
        if w["embeds"] or emb:
            widget_embedding_graph[w["name"]] = {
                "embeds": w["embeds"],
                "embedded_by": emb,
            }

    # non-widget UI assets
    non_widgets = []
    for pkg in sorted(ctx.ui_packages, key=lambda z: z["package"]):
        if pkg["cooked_class"] == "WidgetBlueprintGeneratedClass":
            continue
        primary_export = None
        if pkg.get("primary_export_index") is not None:
            idx = pkg["primary_export_index"]
            if isinstance(idx, int) and 0 <= idx < len(pkg["exports"]):
                primary_export = pkg["exports"][idx]
        if primary_export is None:
            primary_export = pkg["exports"][0] if pkg["exports"] else None
        props = {}
        if primary_export:
            for p in primary_export.get("properties", []):
                props[p["name"]] = ctx.clean_value(p["value"], "record")
        rec = {
            "asset_id": ctx.asset_id(pkg["package"]),
            "name": pkg["package"].rsplit("/", 1)[-1],
            "package": pkg["package"],
            "file": pkg["file"],
            "scope": pkg["scope"],
            "folder": ctx.folder_of(pkg["package"]),
            "cooked_class": pkg["cooked_class"],
            "exports": pkg["export_count"],
            "properties": props,
            "referenced_by": sorted(ctx.asset_id(r) for r in internal_refs_count.get(pkg["package"], [])),
        }
        if pkg["cooked_class"] == "BCS_FamAnimationDataAsset":
            rec["notes"] = ["FamAnimationData is an FInstancedStruct; ui_probe does not decode its payload."]
        if pkg["cooked_class"] == "BlueprintGeneratedClass":
            rec["notes"] = ["Blueprint class/actor placed in the UI folder (post-process volume), not a widget."]
        non_widgets.append(rec)

    # external references (not part of the 218 UI packages)
    ext = {}
    for pkg in ctx.ui_packages:
        aid = ctx.asset_id(pkg["package"])
        for target, rec in ctx.refs[pkg["package"]].items():
            if target in ctx.ui_pkg_set:
                continue
            e = ext.setdefault(target, {
                "occurrences": 0, "type_hints": set(), "referenced_by": set(),
            })
            e["occurrences"] += rec["count"]
            e["type_hints"] |= rec["type_hints"]
            e["referenced_by"].add(aid)
    external_references = []
    for target in sorted(ext):
        e = ext[target]
        kind, cls = ctx.classify_ref(target, e["type_hints"])
        item = {
            "package": target,
            "name": target.rsplit("/", 1)[-1],
            "class": cls,
            "declared_types": sorted(e["type_hints"]),
            "kind": kind,
            "occurrences": e["occurrences"],
            "referenced_by": sorted(e["referenced_by"]),
        }
        hint = ctx.asset_hints.get(target)
        if hint:
            if hint.get("class"):
                item["class"] = item["class"] or hint["class"]
            props = hint.get("properties") or {}
            if props:
                item["hints"] = ctx.clean_value(props, "record")
        external_references.append(item)
    ext_by_pkg = {e["package"]: e for e in external_references}

    # attach external hints for media inventory later
    internal_reuse = {}
    for target in sorted(internal_refs_count):
        referrers = sorted(ctx.asset_id(r) for r in set(internal_refs_count[target]))
        if referrers:
            internal_reuse[ctx.asset_id(target)] = referrers

    # font inventory
    font_inventory = []
    font_pkgs = set(font_usage)
    for e in external_references:
        if e["kind"] == "fonts":
            font_pkgs.add(e["package"])
    for w in widgets:
        for entry in w["references"].get("fonts", []):
            font_pkgs.add(entry["package"])
    for fp in sorted(font_pkgs):
        fu = font_usage.get(fp, {"assets": set(), "widgets": set(), "typefaces": set(), "sizes": set(), "occurrences": 0})
        ext_entry = ext_by_pkg.get(fp)
        referrers = set(fu["assets"])
        if ext_entry:
            referrers |= set(ext_entry["referenced_by"])
        sizes = sorted(fu["sizes"], key=lambda s: float(s) if isinstance(s, (int, float)) else 0.0)
        font_inventory.append({
            "package": fp,
            "name": fp.rsplit("/", 1)[-1],
            "class": ctx.package_classes.get(fp, "Font"),
            "kind": "fonts",
            "referenced_by": sorted(referrers),
            "reference_occurrences": ext_entry["occurrences"] if ext_entry else sum(
                e["count"] for w in widgets for e in w["references"].get("fonts", []) if e["package"] == fp
            ),
            "font_struct_occurrences": fu["occurrences"],
            "typefaces": sorted(fu["typefaces"]),
            "sizes": sizes,
        })

    # media inventory (MediaPlayer / MediaTexture / FileMediaSource, internal + external)
    media_inventory = []
    media_classes = {"MediaPlayer", "MediaTexture", "FileMediaSource"}
    candidates = {}
    for nw in non_widgets:
        if nw["cooked_class"] in media_classes:
            candidates[nw["package"]] = ("ui", nw["properties"], nw["referenced_by"])
    for e in external_references:
        if e.get("class") in media_classes or e["kind"] == "media_sources":
            candidates[e["package"]] = ("external", e.get("hints", {}), e["referenced_by"])
    for mp in sorted(candidates):
        scope, props, refs_by = candidates[mp]
        cls = ctx.package_classes.get(mp) or (
            "FileMediaSource" if (isinstance(props, dict) and "FilePath" in props) else None
        )
        rec = {
            "package": mp,
            "name": mp.rsplit("/", 1)[-1],
            "class": cls,
            "scope": scope,
            "referenced_by": sorted(refs_by),
        }
        if isinstance(props, dict):
            if "FilePath" in props:
                rec["file_path"] = props["FilePath"]
            if "Loop" in props:
                rec["loop"] = props["Loop"]
            if "MediaPlayer" in props:
                rec["media_player"] = props["MediaPlayer"]
        media_inventory.append(rec)

    # localization usage summary
    used_keys = {}
    unresolved = []
    text_occurrences = 0
    literal_occurrences = 0
    placeholder_literals = collections.defaultdict(set)
    literal_texts = []
    for w in widgets:
        for t in w["texts"]:
            text_occurrences += 1
            if "key" in t:
                rec = ctx.resolve_key(t.get("table") or "", t["key"])
                if rec:
                    uk = used_keys.setdefault(t["key"], {
                        "table": rec["table"], "key": t["key"],
                        "en": rec["en"], "ja": rec["ja"], "widgets": set(),
                    })
                    uk["widgets"].add(w["name"])
                else:
                    unresolved.append({"widget": w["name"], "node": t["node"], "prop": t["prop"], "table": t.get("table"), "key": t["key"]})
            else:
                literal_occurrences += 1
                lit = t.get("literal", "")
                literal_texts.append({"widget": w["name"], "node": t["node"], "prop": t["prop"], "text": lit})
                if len(lit.strip()) >= 2 and PLACEHOLDER_RE.match(lit.strip()):
                    placeholder_literals[lit.strip()].add(w["name"])
    if unresolved:
        raise SystemExit(f"unresolved localization keys: {unresolved[:10]} ({len(unresolved)} total)")
    ui_keys = []
    for k in sorted(used_keys):
        rec = used_keys[k]
        ui_keys.append({
            "table": rec["table"], "key": k, "en": rec["en"], "ja": rec["ja"],
            "widgets": sorted(rec["widgets"]),
        })
    localization = {
        "languages": ctx.languages,
        "language_count": len(ctx.languages),
        "language_casing_note": (
            "Tables with non-canonical language casing: " + "; ".join(ctx.loc_casing_note)
            + ". Resolution is case-insensitive and matching is by language index in each table."
            if ctx.loc_casing_note else "All tables share identical language order and casing."
        ),
        "tables": ctx.table_summaries,
        "total_entries": sum(t["entry_count"] for t in ctx.table_summaries),
        "text_occurrences_in_widgets": text_occurrences,
        "localized_key_occurrences": text_occurrences - literal_occurrences,
        "literal_occurrences": literal_occurrences,
        "unique_keys_used_in_widgets": len(ui_keys),
        "unresolved_keys": [],
        "ui_keys": ui_keys,
    }

    # readable text clues per widget (compact)
    text_clues = {}
    for w in widgets:
        lines = []
        for t in w["texts"]:
            if "key" in t:
                rec = ctx.resolve_key(t.get("table") or "", t["key"])
                en = one_line(rec["en"], 180) if rec else "?"
                line = f"{t['key']}: {en}"
            else:
                line = f'"{one_line(t.get("literal", ""), 120)}"'
            if line not in lines:
                lines.append(line)
        if lines:
            text_clues[w["name"]] = lines

    # role groups output with widget summaries + external refs union
    widgets_by_group = collections.defaultdict(list)
    for w in widgets:
        widgets_by_group[w["group"]].append(w)
    role_groups_out = []
    for g in ROLE_GROUPS:
        ws = sorted(widgets_by_group.get(g["id"], []), key=lambda z: z["name"])
        ext_union = collections.defaultdict(set)
        for w in ws:
            for kind, entries in w["references"].items():
                for e in entries:
                    if kind == "widgets":
                        continue
                    if e.get("scope") == "external":
                        ext_union[kind].add(e["package"])
        name_list = [w["name"] for w in ws]
        group_entry = {
            "id": g["id"],
            "title": g["title"],
            "kind": g["kind"],
            "role": g["role"],
            "confidence": g["confidence"],
            "description": g["description"],
            "evidence": g["evidence"],
            "widgets": name_list,
            "widget_count": len(ws),
            "tier_mix": dict(sorted(collections.Counter(w["reconstruction_tier"] for w in ws).items())),
            "external_references": {
                k: sorted(ext_union[k]) for k in KIND_ORDER if k in ext_union
            },
        }
        role_groups_out.append(group_entry)

    # priority tiers output
    tier_widgets = {w["name"]: w for w in widgets}
    priority_out = {
        "method": (
            "Tiers are curated by reuse and dependency: P0 is the shipped boot→title→difficulty→"
            "core MainGame loop plus shared primitives; P1 completes the loop and menus; P2 holds "
            "secondary/alternate/FX/helper widgets. Every one of the 101 widgets is assigned to "
            "exactly one tier (validated by the script)."
        ),
        "tiers": [],
    }
    for t in PRIORITY_TIERS:
        ws = [tier_widgets[n] for n in t["widgets"]]
        priority_out["tiers"].append({
            "tier": t["tier"],
            "label": t["label"],
            "rationale": t["rationale"],
            "count": len(ws),
            "groups": sorted(set(w["group"] for w in ws)),
            "widgets": [w["name"] for w in ws],
        })

    # folder inventory (art_ui) + related packages
    folder_members = collections.defaultdict(lambda: {"packages": 0, "widgets": [], "other_assets": []})
    for w in widgets:
        if w["scope"] == "art_ui":
            fm = folder_members[w["folder"]]
            fm["packages"] += 1
            fm["widgets"].append(w["name"])
    for nw in non_widgets:
        if nw["scope"] == "art_ui":
            fm = folder_members[nw["folder"]]
            fm["packages"] += 1
            fm["other_assets"].append({"asset_id": nw["asset_id"], "name": nw["name"], "class": nw["cooked_class"]})
    folder_inventory = []
    for folder in sorted(folder_members):
        fm = folder_members[folder]
        folder_inventory.append({
            "folder": folder or "(root)",
            "packages": fm["packages"],
            "widgets": sorted(fm["widgets"]),
            "other_assets": sorted(fm["other_assets"], key=lambda z: z["asset_id"]),
        })
    related_packages = []
    for w in widgets:
        if w["scope"] != "art_ui":
            related_packages.append({
                "name": w["name"],
                "package": w["package"],
                "file": w["file"],
                "scope": w["scope"],
                "folder": w["folder"],
                "native_parent": w["native_parent"],
                "reason": "WidgetBlueprintGeneratedClass outside /Game/Bacchus/Art/UI; related UI widget (referenced by or co-located with UI assets) or /CommonUI plugin asset.",
                "referenced_by": w["referenced_by"],
            })
    related_packages.sort(key=lambda z: z["package"])

    # mapping clues
    native_parents = sorted({w["native_parent"] for w in widgets if w["native_parent"]})
    native_parent_chains = {}
    for np in native_parents:
        chain = []
        c = np
        guard = 0
        while c and c not in chain and guard < 20:
            guard += 1
            chain.append(c)
            nxt = ctx.mapping_supertypes.get(c)
            if not nxt or nxt == c:
                break
            c = nxt
        native_parent_chains[np] = chain
    chobi_like = sorted(k for k in ctx.mapping_supertypes if "ChobiWidget" in k or k in (
        "BCS_FitTextBlock", "BCS_ButtonGuideGlyph", "BCS_ChobiAssetTable", "BCS_ChobiWidgetInterface",
    ))
    mapping_clues = {
        "widget_mapping_types_count": len(ctx.mapping_widget_types),
        "widget_mapping_types": ctx.mapping_widget_types,
        "native_parent_chains": native_parent_chains,
        "chobi_widget_existence": {
            "BCS_ChobiWidget_exact_match_in_mapping_supertypes": "BCS_ChobiWidget" in ctx.mapping_supertypes,
            "BCS_ChobiWidget_exact_match_in_package_names": sum(1 for p in ctx.package_classes if "ChobiWidget" in p),
            "chobi_widget_like_types": {k: ctx.mapping_supertypes.get(k) for k in chobi_like},
            "interpretation": (
                "No class named BCS_ChobiWidget exists in the shipped mappings or packages. The "
                "Chobi* widget API is a set of Blueprint functions implemented on WB_PlayerAnimation, "
                "WB_Choise, WB_ComicEvent and WB_MessageBlackBelt (ChobiSetText/ChobiChangeImage/"
                "ChobiPlayIn/ChobiSetTextureArray/...). BCS_ChobiWidgetInterface exists as an "
                "interface; BCS_FitTextBlock and BCS_ButtonGuideGlyph are native TextBlock subclasses "
                "used directly in widget trees."
            ),
        },
    }

    # scope notes / existence checks
    ui_package_count_under_bacchus_ui = sum(1 for p in ctx.package_classes if p.startswith("/Game/Bacchus/UI/"))
    art_ui_package_count = sum(1 for p in ctx.package_classes if p.startswith(ART_UI_PREFIX))
    notes = [
        "/Game/Bacchus/UI (named in the task brief) does not exist in the mounted package set; "
        "the real UI root is /Game/Bacchus/Art/UI.",
        "Widget Blueprints outside Art/UI are small in number and included as related_widget scope "
        "(plus /CommonUI/WBP_VirtualPointer from the CommonUI plugin).",
        "Only serialized property references are extracted; soft/import package tables are not "
        "resolved by CUE4Parse for these unversioned IoStore packages. Referenced packages that "
        "are not in package_classes (e.g. /Script/Engine) appear with class=null and scripts kind.",
        "Widget-to-widget relationships: 'embeds'/'embedded_by' are derived from child widget "
        "class names in each widget tree (node.type '<Widget>_C', e.g. WB_UINavButton_UseImage_C); "
        "'referenced_by' is the union of those embedders and class-typed property referrers "
        "(e.g. default properties like ConfirmDialogClass). Other Blueprint/import-table edges "
        "are not serialized in properties and are therefore not represented.",
        "FText values with StringTableEntry history resolve through the 17 DA_LocalizeTextData_* "
        "tables (en/ja indexes by table language order). Base-history texts are designer literals "
        "or placeholders (e.g. 'XXXXXXXX', 'aaaa', '??'); they are not runtime-localized.",
    ]

    raw_summary = raw.get("summary", {})
    summary = {
        "packages_scanned_by_probe": raw_summary.get("packages_scanned"),
        "probe_loaded_ok": raw_summary.get("loaded_ok"),
        "probe_failed": raw_summary.get("failed"),
        "ui_packages": len(ctx.ui_packages),
        "art_ui_packages": sum(1 for x in ctx.ui_packages if x["scope"] == "art_ui"),
        "related_widget_packages": sum(1 for x in ctx.ui_packages if x["scope"] == "related_widget"),
        "widget_blueprints_total": len(widgets),
        "widget_blueprints_art_ui": sum(1 for w in widgets if w["scope"] == "art_ui"),
        "widget_blueprints_related": sum(1 for w in widgets if w["scope"] != "art_ui"),
        "widget_trees_reconstructed": len(widgets_with_tree),
        "widgets_without_widget_tree": widgets_without_tree,
        "widget_tree_nodes_total": widget_nodes_total,
        "slot_nodes_total": sum(w["tree_stats"]["slot_count"] for w in widgets if w["tree_stats"]),
        "non_widget_ui_packages": len(non_widgets),
        "ui_package_classes": dict(sorted(collections.Counter(x["cooked_class"] for x in ctx.ui_packages).items())),
        "widget_native_parents": dict(sorted(collections.Counter(w["native_parent"] for w in widgets if w["native_parent"]).items())),
        "role_groups": len(role_groups_out),
        "priority_tiers": {t["tier"]: t["count"] for t in priority_out["tiers"]},
        "widget_embedding_edges": embed_edges,
        "external_referenced_packages": len(external_references),
        "external_reference_occurrences": sum(e["occurrences"] for e in external_references),
        "internal_ui_reuse_targets": len(internal_reuse),
        "fonts_referenced": len(font_inventory),
        "media_packages": len(media_inventory),
        "texts": {
            "occurrences_in_widget_properties": text_occurrences,
            "localized_key_occurrences": text_occurrences - literal_occurrences,
            "literal_occurrences": literal_occurrences,
            "unique_keys_used_in_widgets": len(ui_keys),
            "unresolved_key_occurrences": 0,
            "placeholder_literal_variants": len(placeholder_literals),
        },
        "localization_tables": len(ctx.table_summaries),
        "localization_entries": sum(t["entry_count"] for t in ctx.table_summaries),
        "data_quality": {
            "widget_tree_errors": 0,
            "unresolved_text_keys": 0,
            "missing_packages_from_probe": len(raw.get("failed_packages", [])),
        },
    }

    provenance = {
        "probe_schema": raw.get("schema"),
        "probe_tool": raw.get("tool"),
        "cue4parse_version": raw.get("cue4parse_version"),
        "engine": (raw.get("engine") or {}).get("egame"),
        "engine_note": (raw.get("engine") or {}).get("note"),
        "usmap": raw.get("mappings"),
        "raw_dump": {
            "file": raw_path.name,
            "bytes": len(raw_bytes),
            "sha256": ctx.raw_sha,
        },
        "inputs_policy": "No absolute host paths or original game bytes are embedded in this file.",
    }

    out = {
        "schema": SCHEMA,
        "generated_by": "tools/ue5/scan_ui_assets.py",
        "provenance": provenance,
        "scope_notes": notes,
        "existence_checks": {
            "packages_under_/Game/Bacchus/UI": ui_package_count_under_bacchus_ui,
            "packages_under_/Game/Bacchus/Art/UI": art_ui_package_count,
            "packages_with_ChobiWidget_in_name": sum(1 for p in ctx.package_classes if "ChobiWidget" in p),
            "BCS_ChobiWidget_in_mapping_supertypes": "BCS_ChobiWidget" in ctx.mapping_supertypes,
        },
        "summary": summary,
        "folder_inventory": folder_inventory,
        "related_packages": related_packages,
        "reconstruction_priority": priority_out,
        "role_groups": role_groups_out,
        "widgets": widgets,
        "non_widget_assets": non_widgets,
        "external_references": external_references,
        "font_inventory": font_inventory,
        "media_inventory": media_inventory,
        "widget_embedding_graph": widget_embedding_graph,
        "internal_reuse": internal_reuse,
        "localization": localization,
        "text_clues": text_clues,
        "literal_texts": literal_texts,
        "placeholder_literals": [
            {"literal": lit, "widgets": sorted(ws)} for lit, ws in sorted(placeholder_literals.items())
        ],
        "mapping_clues": mapping_clues,
        "reproduction": {
            "commands": [
                "dotnet build tools/ue5/ui_probe/UiProbe.csproj -c Release -v minimal",
                "dotnet run --project tools/ue5/ui_probe -c Release --no-build -- --paks <original>/Content/Paks --out <work>/ui_probe_raw.json",
                "python tools/ue5/scan_ui_assets.py --raw <work>/ui_probe_raw.json --out analysis/ui/widget_inventory.json",
                "python tools/ue5/scan_ui_assets.py --raw <work>/ui_probe_raw.json --out analysis/ui/widget_inventory.json --check",
            ],
            "pipeline": "tools/ue5/ui_probe -> raw derived JSON (outside repo) -> tools/ue5/scan_ui_assets.py -> this file",
        },
    }
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def serialize(out: dict) -> bytes:
    text = json.dumps(out, ensure_ascii=False, indent=1) + "\n"
    return text.encode("utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", default=str(DEFAULT_RAW), help=f"ui_probe raw JSON (default: {DEFAULT_RAW})")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help=f"inventory JSON output (default: {DEFAULT_OUT})")
    ap.add_argument("--check", action="store_true", help="do not write; exit 1 if --out differs from generated bytes")
    ap.add_argument("--quiet", action="store_true", help="suppress progress lines")
    args = ap.parse_args(argv)

    raw_path = Path(args.raw)
    out_path = Path(args.out)
    if not raw_path.exists():
        print(f"[scan-ui] raw dump not found: {raw_path}", file=sys.stderr)
        return 2
    raw_bytes = raw_path.read_bytes()
    try:
        raw = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"[scan-ui] failed to parse raw dump: {exc}", file=sys.stderr)
        return 2

    try:
        out = analyze(raw, raw_path, raw_bytes)
    except SystemExit as exc:
        print(f"[scan-ui] validation failed: {exc}", file=sys.stderr)
        return 1
    data = serialize(out)
    digest = sha256_bytes(data)

    if args.check:
        if not out_path.exists():
            print(f"[scan-ui] CHECK FAILED: missing {out_path}", file=sys.stderr)
            return 1
        existing = out_path.read_bytes()
        if existing != data:
            print(
                f"[scan-ui] CHECK FAILED: {out_path} differs (existing sha256={sha256_bytes(existing)}, "
                f"generated sha256={digest})",
                file=sys.stderr,
            )
            return 1
        print(f"[scan-ui] CHECK OK {out_path} ({len(data)} bytes, sha256={digest})")
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    if not args.quiet:
        s = out["summary"]
        print(
            f"[scan-ui] raw={raw_path.name} ({len(raw_bytes)} bytes, sha256={out['provenance']['raw_dump']['sha256']})"
        )
        print(
            f"[scan-ui] ui_packages={s['ui_packages']} widgets={s['widget_blueprints_total']} "
            f"trees={s['widget_trees_reconstructed']} nodes={s['widget_tree_nodes_total']} "
            f"slots={s['slot_nodes_total']} non_widget={s['non_widget_ui_packages']}"
        )
        print(
            f"[scan-ui] texts: occurrences={s['texts']['occurrences_in_widget_properties']} "
            f"keys={s['texts']['unique_keys_used_in_widgets']} literals={s['texts']['literal_occurrences']} "
            f"unresolved={s['texts']['unresolved_key_occurrences']}; external_refs={s['external_referenced_packages']} "
            f"fonts={s['fonts_referenced']} media={s['media_packages']}"
        )
        try:
            shown = out_path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
        except ValueError:
            shown = str(out_path)
        print(f"[scan-ui] wrote {shown} ({len(data)} bytes, sha256={digest})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

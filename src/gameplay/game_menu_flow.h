// Drunken Goddess Reflux PS4 port - WB_GameMenu native flow (p05 Q6).
//
// Pure host/PS4-portable state model for the recovered BCS_GameMenuWidget /
// WB_GameMenu quit-to-title flow.  Recovered evidence:
//   * analysis/gameplay/bar_state_machine_recovered.json:
//       questions.Q6 and native_functions entries for BCS_GameMenuWidget /
//       WB_GameMenu (ctor 0x144e5e450, OnWidgetInitialized 0x144e60760,
//       TitleButton 0x144e617d0, QuitButton 0x144e617b0, BackButton 0x144e5fc80,
//       OpenConfirmDialog 0x144e60b70, OnConfirmDialogResult 0x144e60190,
//       DeferredConfirmExecute 0x144e5e7e0, HandleOutAnimationFinished
//       0x144e60320).
//   * analysis/ui/layouts/widgets/Bacchus/Art/UI/GameMenu/WB_GameMenu.json:
//       ConfirmDialogClass=WB_Setting_Confirm_C, ConfirmTitleMessage key
//       SYS_05BTN_MNU_040, ConfirmQuitMessage key SYS_05BTN_MNU_041 and the
//       MenuButtons text keys.
//   * analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json:
//       localized values for those keys (verified by the helper tool).
//
// The module owns only the recovered native state machine and emits ordered
// platform requests (show confirm dialog, schedule deferred callback, play menu
// cue, create quit transition widget, close menu, execute console command,
// open level).  It does not call UE/engine code and does not invent symbols for
// the small set of unresolved engine helpers listed in the report.
//
// No owner files (bar_rules.*, main_game_session.*, generator or existing
// tests) are modified by this module; it is a new helper-owned slice.
#pragma once

#include <array>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace dg::gameplay::menu {

// [this+0x6c8] confirm mode (1=Title, 2=Quit); also stored in the deferred
// callback byte (+8) by OnConfirmDialogResult 0x144e60190.
enum class ConfirmMode : std::uint8_t {
    None = 0,
    Title = 1,
    Quit = 2,
};

enum class MenuButton : std::uint8_t {
    TrickList = 0,
    Setting,
    Title,
    Quit,
    Back,
};

// Native button bindings installed by OnWidgetInitialized 0x144e60760 on the
// NavComponent delegate block (comp+0x358): layout slot -> handler VA.
struct ButtonBinding {
    MenuButton button;
    const char* name;
    const char* slot_offset;  // slot on NavComponent, e.g. "+0x620"
    std::uint64_t handler_va;
    const char* widget_path;
    const char* text_key;
};

inline constexpr std::array<ButtonBinding, 5> kButtonBindings{{
    {MenuButton::TrickList, "TrickListButton", "+0x610", 0x144e60d70ull,
     "Root/PanelOverlay/Content/MenuButtons/TrickListButton",
     "SYS_05BTN_MNU_010"},
    {MenuButton::Setting, "SettingButton", "+0x618", 0x144e60ce0ull,
     "Root/PanelOverlay/Content/MenuButtons/SettingButton",
     "SYS_05BTN_MNU_011"},
    {MenuButton::Title, "TitleButton", "+0x620", 0x144e617d0ull,
     "Root/PanelOverlay/Content/MenuButtons/TitleButton",
     "SYS_05BTN_MNU_012"},
    {MenuButton::Quit, "QuitButton", "+0x628", 0x144e617b0ull,
     "Root/PanelOverlay/Content/MenuButtons/QuitButton",
     "SYS_05BTN_MNU_013"},
    {MenuButton::Back, "BackButton", "+0x630", 0x144e5fc80ull,
     "Root/PanelOverlay/Content/BackButton", "SYS_05BTN_MNU_014"},
}};

// Evidence constants (addresses are image-base-relative VAs from the shipping
// Windows UE 5.8 executable as recorded by p05; offsets are WB_GameMenu fields).
namespace native {

inline constexpr std::uint64_t kWidgetClassCtorVa = 0x144e5e450ull;
inline constexpr std::uint64_t kWidgetVtableVa = 0x147903f68ull;
inline constexpr std::uint64_t kOnWidgetInitializedVa = 0x144e60760ull;
inline constexpr std::uint64_t kOpenTrickListVa = 0x144e60d70ull;
inline constexpr std::uint64_t kSettingButtonVa = 0x144e60ce0ull;
inline constexpr std::uint64_t kTitleButtonVa = 0x144e617d0ull;
inline constexpr std::uint64_t kQuitButtonVa = 0x144e617b0ull;
inline constexpr std::uint64_t kOpenConfirmDialogVa = 0x144e60b70ull;
inline constexpr std::uint64_t kOnConfirmDialogResultVa = 0x144e60190ull;
inline constexpr std::uint64_t kDeferredConfirmExecuteVa = 0x144e5e7e0ull;
inline constexpr std::uint64_t kHandleOutAnimationFinishedVa = 0x144e60320ull;
inline constexpr std::uint64_t kBackButtonVa = 0x144e5fc80ull;

inline constexpr std::uint64_t kFieldEntryAnimation = 0x560;
inline constexpr std::uint64_t kFieldExitAnimation = 0x568;
inline constexpr std::uint64_t kFieldConfirmDialogClass = 0x650;
inline constexpr std::uint64_t kFieldQuitPrepFname = 0x658;
inline constexpr std::uint64_t kFieldQuitTransitionWidgetClass = 0x660;
inline constexpr std::uint64_t kFieldConfirmTitleMessage = 0x698;
inline constexpr std::uint64_t kFieldConfirmQuitMessage = 0x6a8;
inline constexpr std::uint64_t kFieldConfirmMode = 0x6c8;
inline constexpr std::uint64_t kFieldDialogInProgress = 0x6c9;
inline constexpr std::uint64_t kFieldOutAnimation = 0x6ca;

inline constexpr int kConfirmDialogZOrder = 120;   // 0x78
inline constexpr int kQuitTransitionZOrder = 3;
inline constexpr std::uint64_t kAddToScreenVa = 0x144cb7410ull;

inline constexpr const char* kConfirmDialogClass = "WB_Setting_Confirm_C";
inline constexpr const char* kConfirmDialogClassPath =
    "/Game/Bacchus/Art/UI/Setting/WB_Setting_Confirm.WB_Setting_Confirm_C";
inline constexpr const char* kQuitScriptPath =
    "/Game/Bacchus/EventScript/Menu/CS_Menu_Exit.CS_Menu_Exit";
inline constexpr const char* kQuitScriptName = "CS_Menu_Exit";

inline constexpr const char* kConfirmTitleMessageKey = "SYS_05BTN_MNU_040";
inline constexpr const char* kConfirmQuitMessageKey = "SYS_05BTN_MNU_041";
inline constexpr const char* kTitleButtonTextKey = "SYS_05BTN_MNU_012";
inline constexpr const char* kQuitButtonTextKey = "SYS_05BTN_MNU_013";
// WB_GameOver K[97] uses SYS_05BTN_END_000 ("Title Screen"); WB_GameMenu's
// TitleButton uses SYS_05BTN_MNU_012 instead.  Kept here to prevent mix-ups.
inline constexpr const char* kGameOverTitleTextKey = "SYS_05BTN_END_000";

inline constexpr const char* kFromMenuOption = "From=Menu?";
inline constexpr const char* kQuitConsoleCommand = "quit";
inline constexpr const char* kQuitCueKey = "Q";
inline constexpr const char* kBackCueKey = "C";
inline constexpr const char* kCueEmitterVa = "0x144dbc940";

}  // namespace native

// Runtime configuration.  Defaults match the cooked WB_GameMenu asset layout:
// ConfirmDialogClass, QuitScript and QuitDialogueWidgetClass are set, and the
// layout contains In_INST/Out_INST/Exit_INST animations.  Optional branches from
// DeferredConfirmExecute ([0x658]/[0x660]) and BackButton ([0x568]) can be
// disabled for guard tests.
struct GameMenuConfig {
    bool has_exit_animation = true;               // [0x568] non-null
    bool entry_animation_playing = false;         // runtime [0x560] animation state
    bool has_quit_prep_fname = true;              // [0x658] valid entry
    bool has_quit_transition_widget_class = true; // [0x660] valid widget class
    bool destroyed = false;                       // weak pointer invalid when deferred fires
    // Resolved by native helper 0x144cec630(0)->[0x118] in the original build;
    // that engine symbol is not recovered, so the adapter supplies the string.
    std::string title_level_name;
};

enum class ActionKind : std::uint8_t {
    ShowConfirmDialog,
    ScheduleDeferredConfirm,
    PlayMenuCue,
    CreateQuitTransitionWidget,
    RequestClose,
    ExecuteConsoleCommand,
    OpenLevel,
    StopEntryAnimation,
    PlayExitAnimation,
};

const char* action_kind_name(ActionKind kind);
const char* confirm_mode_name(ConfirmMode mode);
const char* menu_button_name(MenuButton button);

// One ordered platform request emitted by the native flow.  Not every field is
// used by every ActionKind.
struct GameMenuAction {
    ActionKind kind = ActionKind::ShowConfirmDialog;
    ConfirmMode mode = ConfirmMode::None;  // ShowConfirmDialog / ScheduleDeferredConfirm
    std::string text_key;                  // ShowConfirmDialog message key
    int z_order = 0;                       // ShowConfirmDialog (120) / transition widget (3)
    std::string cue_key;                   // PlayMenuCue ("C" or "Q")
    int close_arg0 = 0;                    // RequestClose: (this, arg0, 0)
    int close_arg1 = 0;
    std::string command;                   // ExecuteConsoleCommand ("quit")
    std::string level_name;                // OpenLevel
    std::string options;                   // OpenLevel ("From=Menu?" or empty)
    bool absolute = false;                 // OpenLevel absolute flag (native b=1)
};

struct GameMenuState {
    ConfirmMode confirm_mode = ConfirmMode::None;  // [0x6c8]
    bool dialog_in_progress = false;               // [0x6c9]
    bool out_animation = false;                    // [0x6ca]
    bool deferred_pending = false;                 // callback scheduled -> 0x144e5e7e0
    ConfirmMode deferred_mode = ConfirmMode::None; // callback+8 mode byte snapshot
    bool deferred_executed = false;                // deferred callback ran
    bool entry_animation_playing = false;          // [0x560] still playing
    bool close_requested = false;                  // vtable+0x5c8 was called
    bool console_quit_requested = false;           // 0x142978a40 "quit" issued
    bool title_travel_requested = false;           // 0x142892ed0 title travel issued
};

// Native flow for the Q6 recovered quit-to-title / confirm dialog path.
// Only the Q6 buttons are handled; TrickList/Setting handlers
// (0x144e60d70 / 0x144e60ce0) are outside this recovered slice and return false
// from press_button().
class GameMenuFlow {
public:
    explicit GameMenuFlow(GameMenuConfig config = {});

    // WB_GameMenu::TitleButton 0x144e617d0 -> OpenConfirmDialog(mode=1).
    bool press_title();
    // WB_GameMenu::QuitButton 0x144e617b0 -> OpenConfirmDialog(mode=2).
    bool press_quit();
    // WB_GameMenu::BackButton 0x144e5fc80 (cue "C", exit animation or close).
    bool press_back();
    // Dispatch Title/Quit/Back; returns false for out-of-scope buttons.
    bool press_button(MenuButton button);

    // Dialog result delegate 0x144e60190 (confirmed/cancelled).
    void on_dialog_result(bool confirmed);

    // Deferred callback target 0x144e5e7e0 (fire time 0.0 after confirm).
    bool execute_deferred_confirm();

    // Exit animation finished callback 0x144e60320.
    bool handle_out_animation_finished();

    void set_entry_animation_playing(bool playing);
    void set_destroyed(bool destroyed);
    void set_title_level_name(std::string level_name);

    const GameMenuConfig& config() const { return config_; }
    const GameMenuState& state() const { return state_; }
    const std::vector<GameMenuAction>& actions() const { return actions_; }
    void clear_actions() { actions_.clear(); }

private:
    bool open_confirm_dialog(ConfirmMode mode, const char* message_key);
    void emit(GameMenuAction action);

    GameMenuConfig config_;
    GameMenuState state_;
    std::vector<GameMenuAction> actions_;
};

// Convenience predicates for tests / adapters.
bool is_q6_button(MenuButton button);
const ButtonBinding* find_button_binding(MenuButton button);

}  // namespace dg::gameplay::menu

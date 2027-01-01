// Agent-39 helper slice for p17: recovered BCS wait/dialogue/external command
// family. All tables and branch order are recovered from the original shipping
// executable (image base 0x140000000) and cross-checked by the generated
// artifacts analysis/gameplay/bcs_family_recovered.json and
// tests/vectors/bcs_handler_vectors.json.
#include "dg/story/recovered_bcs_handlers.hpp"

#include <cmath>
#include <cstdlib>
#include <string_view>
#include <unordered_map>
#include <utility>

namespace dg::story::recovered {
namespace {

const char* const kTables =
R"DGBCS(
// ==== SPECS ====
WaitNext|BCS_ChobiCommand_WaitNext|BCS_ChobiCommand|wait|wait|wait_next|void_or_unspecified|1|1|0x147892cc8|0x147892f68|0x144d75640|0x144d754a0|0x2a0|888|256|34|||sub_144d759c0,sub_144d74ec0|exe handler 0x144d75640 size 888, ctor 0x144d754a0, vtable 0x147892cc8, slot84 0x147892f68; p09 contract + agent-39 capstone disassembly|Resets R, rejects skip, validates ctx/world/widget, subscribes W delegate, requires 32-byte payload dword at +0xa8, resolves target at +0xf0, arms wait max 0.0f and returns true; failure paths return false.
WaitConfirm|BCS_ChobiCommand_WaitConfirm|BCS_ChobiCommand|wait|wait|wait_confirm|returns_true_and_false|1|0|0x147892018|0x1478922b8|0x144d8d600|0x144d8d320|0x2a0|2615|256|1|||sub_144d8d160|exe handler 0x144d8d600 size 2615, ctor 0x144d8d320, vtable 0x147892018, slot84 0x1478922b8; p09 contract + agent-39 capstone disassembly|Top-level tree recovered (reset, ctx/world/ActiveDialog class checks, widget flag, delegate bind, wait arm 0.0f, confirm/cancel/timer branches); nested dialog-widget cleanup helper internals are only partially modeled.
WaitChoice|BCS_ChobiCommand_WaitChoice|BCS_ChobiCommand|wait|wait|wait_choice|returns_true_and_false|1|1|0x147891970|0x147891c10|0x144d8cbb0|0x144d8c690|0x2a0|822|232|22|WaitChoice|BCS_ChobiCommand_WaitChoiceWithHelp|sub_144d5c070|exe handler 0x144d8cbb0 size 822, ctor 0x144d8c690, vtable 0x147891970, slot84 0x147891c10; p09 contract + agent-39 capstone disassembly|Resets, checks ctx/world/choices, optionally selects skip or default choice index, resolves widget class, binds choice delegate, arms MaxWaitSeconds timer, invokes virtual +0x2f8 and branches on selected/canceled/timer/widget-result/owner notify.
WaitChoiceWithHelp|BCS_ChobiCommand_WaitChoiceWithHelp|BCS_ChobiCommand_WaitChoice|wait|wait|wait_choice|returns_true_and_false|1|1|0x147891cc0|0x147891f60|0x144d8cbb0|0x144d8d0c0|0x2a0|822|248|11|WaitChoice|BCS_ChobiCommand_WaitChoice|sub_144d5c070|exe handler 0x144d8cbb0 size 822, ctor 0x144d8d0c0, vtable 0x147891cc0, slot84 0x147891f60; p09 contract + agent-39 capstone disassembly|Shares Execute 0x144d8cbb0 with WaitChoice; adds schema Help array at 0xe8; constructor chains WaitChoice and zeroes Help storage.
WaitEvent|BCS_ChobiCommand_WaitEvent|BCS_ChobiCommand|wait|wait|wait_event|void_or_unspecified|1|1|0x147892340|0x1478925e0|0x144d75010|0x144d74d60|0x2a0|881|208|1||||exe handler 0x144d75010 size 881, ctor 0x144d74d60, vtable 0x147892340, slot84 0x1478925e0; p09 contract + agent-39 capstone disassembly|Requires context and Tag, requires event object (vtable +0x2e8), subscribes delegate, requires event flag dword +0xb8, sets byte +0xc8, arms timer with native MaxWaitSeconds at +0xa0 and returns true; earlier failures return false.
WaitScriptTime|BCS_ChobiCommand_WaitScriptTime|BCS_ChobiCommand|wait|wait|wait_script_time|returns_true_and_false|1|1|0x147893378|0x147893618|0x144d7a730|0x144d7a700|0x2a0|131|160|12||||exe handler 0x144d7a730 size 131, ctor 0x144d7a700, vtable 0x147893378, slot84 0x147893618; p09 contract + agent-39 capstone disassembly|Returns (float)(Seconds@0x98 - (world+0x858 - (double)context+0x12c)) > 0.0f after ctx/world guard; notifies 0x144486710 on the true branch.
WaitMovieTime|BCS_ChobiCommand_WaitMovieTime|BCS_ChobiCommand|wait|wait|wait_movie_time|returns_true_and_false|1|1|0x1478929a0|0x147892c40|0x144d8e9c0|0x144d8e8b0|0x2a0|600|192|2|||sub_144d8ec40|exe handler 0x144d8e9c0 size 600, ctor 0x144d8e8b0, vtable 0x1478929a0, slot84 0x147892c40; p09 contract + agent-39 capstone disassembly|Resets and cancels old timer, rejects skip, validates movie object/player/ticking, rejects elapsed ticks*1e-7 >= Seconds, requires world, arms MaxWaitSeconds timer and binds timer delegate.
WaitPickKeyItems|BCS_ChobiCommand_WaitPickKeyItems|BCS_ChobiCommand|wait|wait|wait_pick_key_items|void_or_unspecified|1|0|0x147892fe8|0x147893288|0x144d77b90|0x144d76870|0x2a0|2895|440|2|||sub_144d78790|exe handler 0x144d77b90 size 2895, ctor 0x144d76870, vtable 0x147892fe8, slot84 0x147893288; p09 contract + agent-39 capstone disassembly|Top-level reset/world/selection-subsystem/item-resolution branches recovered; item-entry animation/selection subobject internals and shifted native layout above 0xd0 are only partially modeled.
WaitSelectGlass|BCS_ChobiCommand_WaitSelectGlass|BCS_ChobiCommand|wait|wait|wait_select_glass|returns_true_and_false|1|0|0x1478936a0|0x147893940|0x144d6e4e0|0x144d6def0|0x2a0|1662|208|4||||exe handler 0x144d6e4e0 size 1662, ctor 0x144d6def0, vtable 0x1478936a0, slot84 0x147893940; p09 contract + agent-39 capstone disassembly|Top-level reset/ctx/subsystem/PlacementHandler class checks, arm wait, candidate-list and selection invocation branches recovered; selection subsystem internals are partially modeled.
WaitCameraFade|BCS_ChobiCommand_WaitCameraFade|BCS_ChobiCommand|wait|wait|wait_camera_fade|returns_true_and_false|1|1|0x147891648|0x1478918e8|0x144d68bc0|0x144d68ac0|0x2a0|511|184|3|||sub_144d68de0|exe handler 0x144d68bc0 size 511, ctor 0x144d68ac0, vtable 0x147891648, slot84 0x1478918e8; p09 contract + agent-39 capstone disassembly|Requires viewport, rejects skip, requires fade-layer flag &8 and active fade value >0, arms MaxWaitSeconds timer; world-null path completes wait immediately, otherwise binds timer delegate and returns true.
WaitFullscreenMovie|BCS_ChobiCommand_WaitFullscreenMovie|BCS_ChobiCommand|wait|wait|wait_fullscreen_movie|returns_true_and_false|1|1|0x147892668|0x147892908|0x144d8e6a0|0x144d8e590|0x2a0|402|184|4|||sub_144d8e800|exe handler 0x144d8e6a0 size 402, ctor 0x144d8e590, vtable 0x147892668, slot84 0x147892908; p09 contract + agent-39 capstone disassembly|Requires world and world+0x9e8 movie object, rejects zero movie id, stores weak references, binds callback sub_144d8e800, arms MaxWaitSeconds timer (default 15.0f) and returns true.
Dialogue|BCS_ChobiCommand_Dialogue|CBS_Command_Dialogue|dialogue|dialogue|dialogue|void_or_unspecified|1|0|0x147860f98|0x147861238|0x144d7c790|0x144d7bee0|0x2a0|3639|336|978|Dialogue|BCS_ChobiCommand_DialogueNoVoice,BCS_ChobiCommand_VoiceSyncDialogue|HandleTextAnimationFinished,HandleTextRevealed|exe handler 0x144d7c790 size 3639, ctor 0x144d7bee0, vtable 0x147860f98, slot84 0x147861238; p09 contract + agent-39 capstone disassembly|Top-level reset R, global/skip cleanup fallback, ctx/widget-context/speech-parameter/text-object checks, callbacks and start branches recovered; full 3639-byte handler text-animation/voice subpaths remain partially modeled.
DialogueNoVoice|BCS_ChobiCommand_DialogueNoVoice|BCS_ChobiCommand_Dialogue|dialogue|dialogue|dialogue|void_or_unspecified|1|0|0x147860f98|0x147861238|0x144d7c790|0x144d7e720|0x2a0|3639|336|42|Dialogue|BCS_ChobiCommand_Dialogue,BCS_ChobiCommand_VoiceSyncDialogue|HandleTextAnimationFinished,HandleTextRevealed|exe handler 0x144d7c790 size 3639, ctor 0x144d7e720, vtable 0x147860f98, slot84 0x147861238; p09 contract + agent-39 capstone disassembly|Shares Dialogue Execute 0x144d7c790; constructor chains Dialogue and sets native byte +0xc0=1 (no p09 own properties).
VoiceSyncDialogue|BCS_ChobiCommand_VoiceSyncDialogue|BCS_ChobiCommand_DialogueNoVoice|dialogue|dialogue|dialogue|void_or_unspecified|1|0|0x147891320|0x1478915c0|0x144d7c790|0x144d8c660|0x2a0|3639|336|12|Dialogue|BCS_ChobiCommand_Dialogue,BCS_ChobiCommand_DialogueNoVoice|HandleTextAnimationFinished,HandleTextRevealed|exe handler 0x144d7c790 size 3639, ctor 0x144d8c660, vtable 0x147891320, slot84 0x1478915c0; p09 contract + agent-39 capstone disassembly|Shares Dialogue Execute 0x144d7c790; constructor chains DialogueNoVoice and sets native byte +0xc1=1 (no p09 own properties).
ChoiceDialogue|BCS_ChobiCommand_ChoiceDialogue|BCS_ChobiCommand_Dialogue|dialogue|dialogue|dialogue|returns_false_or_dynamic|1|0|0x147861278|0x147861518|0x144d7b470|0x144d7b440|0x2a0|188|336|1|ChoiceDialogue|BCS_ChobiCommand_AcceptDialogue||exe handler 0x144d7b470 size 188, ctor 0x144d7b440, vtable 0x147861278, slot84 0x147861518; p09 contract + agent-39 capstone disassembly|Acquires ctx+0x80 weak target with class check, rejects 0x141205d60 != 0, stores resolved object, then tail-jumps to Dialogue (0x144d7c790); nested dialogue internals partially modeled.
AcceptDialogue|BCS_ChobiCommand_AcceptDialogue|BCS_ChobiCommand_ChoiceDialogue|dialogue|dialogue|dialogue|returns_false_or_dynamic|1|0|0x147861570|0x147861810|0x144d7b470|0x144d7b410|0x2a0|188|336|3|ChoiceDialogue|BCS_ChobiCommand_ChoiceDialogue||exe handler 0x144d7b470 size 188, ctor 0x144d7b410, vtable 0x147861570, slot84 0x147861810; p09 contract + agent-39 capstone disassembly|Shares Execute 0x144d7b470 with ChoiceDialogue; constructor chains Dialogue base and writes its own vtable.
PlaySE|BCS_ChobiCommand_PlaySE|BCS_ChobiCommand|external|audio|play_se|returns_false|1|1|0x1478748a0|0x147874b40|0x144d64e40|0x144d64c20|0x2a0|550|192|116||||exe handler 0x144d64e40 size 550, ctor 0x144d64c20, vtable 0x1478748a0, slot84 0x147874b40; p09 contract + agent-39 capstone disassembly|Resolves Sound struct, checks type, applies skip no-op/simple/advanced audio paths, validates audio and handle, issues play and handle cleanup; always returns false.
StopSE|BCS_ChobiCommand_StopSE|BCS_ChobiCommand|external|audio|stop_se|returns_false|1|1|0x147890658|0x1478908f8|0x144d65810|0x144d657d0|0x2a0|95|168|4||||exe handler 0x144d65810 size 95, ctor 0x144d657d0, vtable 0x147890658, slot84 0x1478908f8; p09 contract + agent-39 capstone disassembly|If audio manager exists, binds command handle and calls 0x144d4fe20 with Name@0x98 and FadeOutTime@0xa0; always returns false.
PlayBGM|BCS_ChobiCommand_PlayBGM|BCS_ChobiCommand|external|audio|play_bgm|returns_false|1|1|0x147872510|0x1478727b0|0x144d64890|0x144d646d0|0x2a0|436|184|38||||exe handler 0x144d64890 size 436, ctor 0x144d646d0, vtable 0x147872510, slot84 0x1478727b0; p09 contract + agent-39 capstone disassembly|Validates audio manager and Sound resolution, clamps FadeIn/FadeOut to >=0 with skip->0, validates handle unless keep, calls 0x144d4f700 and returns false.
StopBGM|BCS_ChobiCommand_StopBGM|BCS_ChobiCommand|external|audio|stop_bgm|returns_false|1|1|0x14788f2f8|0x14788f598|0x144d65790|0x144d65760|0x2a0|55|160|24||||exe handler 0x144d65790 size 55, ctor 0x144d65760, vtable 0x14788f2f8, slot84 0x14788f598; p09 contract + agent-39 capstone disassembly|If audio manager exists, calls 0x144d4d070(1,max(FadeOutTime@0x98,0),0); always returns false.
SetBGMVolume|BCS_ChobiCommand_SetBGMVolume|BCS_ChobiCommand|external|audio|set_bgm_volume|returns_true_and_false|1|1|0x14787b1f8|0x14787b498|0x144d653e0|0x144d65230|0x2a0|269|168|59||||exe handler 0x144d653e0 size 269, ctor 0x144d65230, vtable 0x14787b1f8, slot84 0x14787b498; p09 contract + agent-39 capstone disassembly|Validates audio/handle, binds handle, duration = skip ? 0 : Duration@0x9c, calls 0x144d4fae0, arms Duration timer and returns true only when Wait@0xa0 and duration>0; otherwise false.
PlayFamAnim|BCS_ChobiCommand_PlayFamAnim|BCS_ChobiCommand|external|animation|play_fam_anim|returns_true_and_false|1|1|0x147872b68|0x147872e08|0x144d6a3b0|0x144d6a120|0x2a0|539|200|95|PlayFamAnim|BCS_ChobiCommand_PlayFamAnimKeepCamera,BCS_ChobiCommand_PlayFamAnimNoVoice||exe handler 0x144d6a3b0 size 539, ctor 0x144d6a120, vtable 0x147872b68, slot84 0x147872e08; p09 contract + agent-39 capstone disassembly|Resets, validates ctx/anim subsystem/Anim struct, sets up class or special anim handle, binds HandlePlayed/HandleFinished delegates, arms wait with (Wait&&Max>0 ? max(HoldFirstFrame,0)+Max : Max), calls handle virtual +0x2a0 and returns true.
)DGBCS"
R"DGBCS(PlayFamAnimNoVoice|BCS_ChobiCommand_PlayFamAnimNoVoice|BCS_ChobiCommand_PlayFamAnim|external|animation|play_fam_anim|returns_true_and_false|1|1|0x147872ec0|0x147873160|0x144d6a3b0|0x144d6b7c0|0x2a0|539|280|6|PlayFamAnim|BCS_ChobiCommand_PlayFamAnim,BCS_ChobiCommand_PlayFamAnimKeepCamera||exe handler 0x144d6a3b0 size 539, ctor 0x144d6b7c0, vtable 0x147872ec0, slot84 0x147873160; p09 contract + agent-39 capstone disassembly|Shares PlayFamAnim Execute 0x144d6a3b0; adds player-anim/camera/script schema fields and constructor defaults.
PlayFamAnimKeepCamera|BCS_ChobiCommand_PlayFamAnimKeepCamera|BCS_ChobiCommand_PlayFamAnimNoVoice|external|animation|play_fam_anim|returns_true_and_false|1|1|0x1478731b8|0x147873458|0x144d6a3b0|0x144d6a900|0x2a0|539|304|2|PlayFamAnim|BCS_ChobiCommand_PlayFamAnim,BCS_ChobiCommand_PlayFamAnimNoVoice||exe handler 0x144d6a3b0 size 539, ctor 0x144d6a900, vtable 0x1478731b8, slot84 0x147873458; p09 contract + agent-39 capstone disassembly|Shares PlayFamAnim Execute 0x144d6a3b0; constructor chains PlayFamAnimNoVoice and writes hidden zero qwords at 0x118/0x120/0x128.
PlaySearchFamAnim|BCS_ChobiCommand_PlaySearchFamAnim|BCS_ChobiCommand_PlayFamAnim|external|animation|play_fam_anim|returns_true_and_false|1|1|0x147874bb8|0x147874e58|0x144d6c540|0x144d6c510|0x2a0|52|200|309|PlaySearchFamAnim|||exe handler 0x144d6c540 size 52, ctor 0x144d6c510, vtable 0x147874bb8, slot84 0x147874e58; p09 contract + agent-39 capstone disassembly|Own precheck requires ctx and search-anim subsystem (0x144d573c0), then tail-jumps to PlayFamAnim Execute 0x144d6a3b0; failure returns 0.
FadeIn|BCS_ChobiCommand_FadeIn|BCS_ChobiCommand|external|fade|fade_in|returns_true_and_false|1|1|0x147864cf8|0x147864f98|0x144d65f10|0x144d65ed0|0x2a0|538|160|247||||exe handler 0x144d65f10 size 538, ctor 0x144d65ed0, vtable 0x147864cf8, slot84 0x147864f98; p09 contract + agent-39 capstone disassembly|Requires ctx/viewport; updates fade object if valid; fade-layer path starts fade, notifies owner if needed, returns false when Wait=0, else arms Duration timer and returns true; zero duration path calls immediate world fade and returns false.
FadeOut|BCS_ChobiCommand_FadeOut|BCS_ChobiCommand|external|fade|fade_out|returns_true_and_false|1|1|0x147865010|0x1478652b0|0x144d661f0|0x144d661b0|0x2a0|849|168|74||||exe handler 0x144d661f0 size 849, ctor 0x144d661b0, vtable 0x147865010, slot84 0x1478652b0; p09 contract + agent-39 capstone disassembly|Requires ctx/viewport; RGB-nonzero color requires fade object and arms only when duration>0 && Wait; black color updates fade object, starts fade, notifies owner if needed, handles immediate duration<=0 or arms Duration timer when Wait.
StartMainGame|BCS_ChobiCommand_StartMainGame|BCS_ChobiCommand|external|flow|start_main_game|returns_false|1|1|0x14788ec98|0x14788ef38|0x144d74a90|0x144d74a60|0x2a0|63|160|18||||exe handler 0x144d74a90 size 63, ctor 0x144d74a60, vtable 0x14788ec98, slot84 0x14788ef38; p09 contract + agent-39 capstone disassembly|Requires ctx and main-game subsystem 0x144d56ca0, then calls 0x144df81f0(sub, EventScene@0x98); always returns false.
StartSearchMode|BCS_ChobiCommand_StartSearchMode|BCS_ChobiCommand|external|flow|start_search_mode|returns_false|1|1|0x14788efc0|0x14788f260|0x144d74b00|0x144d74ad0|0x2a0|71|160|6||||exe handler 0x144d74b00 size 71, ctor 0x144d74ad0, vtable 0x14788efc0, slot84 0x14788f260; p09 contract + agent-39 capstone disassembly|Requires ctx and search subsystem 0x144d56dc0, then calls 0x144e200f0(sub, Win@0x98, EventScene@0x99); always returns false.
// ==== FIELDS ====
WaitNext|RequiredContextClass|ClassProperty|||0|1|
WaitNext|ActiveInstance|WeakObjectProperty|||0|1|
WaitNext|TimerWorld|WeakObjectProperty|||0|1|
WaitConfirm|Message|TextProperty|0x98|0x98|0|0|
WaitConfirm|Widget|StructProperty(InstancedStruct)|0xa8|0xa8|0|0|
WaitConfirm|ActiveDialog|ObjectProperty|0xb8|0xb8|0|0|
WaitConfirm|RequiredContextClass|ClassProperty|||0|1|
WaitConfirm|ActiveInstance|WeakObjectProperty|||0|1|
WaitConfirm|TimerWorld|WeakObjectProperty|||0|1|
WaitChoice|Choices|ArrayProperty<TextProperty>|0x98|0x98|0|0|
WaitChoice|Widget|StructProperty(InstancedStruct)|0xa8|0xa8|0|0|
WaitChoice|MaxWaitSeconds|FloatProperty|0xb8|0xb8|0|0|
WaitChoice|ActiveWidget|ObjectProperty|0xc0|0xc0|0|0|
WaitChoice|RequiredContextClass|ClassProperty|||0|1|
WaitChoice|ActiveInstance|WeakObjectProperty|||0|1|
WaitChoice|TimerWorld|WeakObjectProperty|||0|1|
WaitChoiceWithHelp|Help|ArrayProperty<EnumProperty<ByteProperty>>|0xe8|0xe8|0|0|
WaitChoiceWithHelp|Choices|ArrayProperty<TextProperty>|0x98|0x98|0|1|
WaitChoiceWithHelp|Widget|StructProperty(InstancedStruct)|0xa8|0xa8|0|1|
WaitChoiceWithHelp|MaxWaitSeconds|FloatProperty|0xb8|0xb8|0|1|
WaitChoiceWithHelp|ActiveWidget|ObjectProperty|0xc0|0xc0|0|1|
WaitChoiceWithHelp|RequiredContextClass|ClassProperty|||0|1|
WaitChoiceWithHelp|ActiveInstance|WeakObjectProperty|||0|1|
WaitChoiceWithHelp|TimerWorld|WeakObjectProperty|||0|1|
WaitEvent|Tag|StructProperty(GameplayTag)|0x98|0x98|0|0|
WaitEvent|MaxWaitSeconds|FloatProperty|0xa8|0xa0|1|0|Execute reads float MaxWaitSeconds at cmd+0xa0; schema places it at 0xa8.
WaitEvent|RequiredContextClass|ClassProperty|||0|1|
WaitEvent|ActiveInstance|WeakObjectProperty|||0|1|
WaitEvent|TimerWorld|WeakObjectProperty|||0|1|
WaitScriptTime|Seconds|FloatProperty|0x98|0x98|0|0|
WaitScriptTime|RequiredContextClass|ClassProperty|||0|1|
WaitScriptTime|ActiveInstance|WeakObjectProperty|||0|1|
WaitScriptTime|TimerWorld|WeakObjectProperty|||0|1|
WaitMovieTime|Seconds|FloatProperty|0x98|0x98|0|0|
WaitMovieTime|MaxWaitSeconds|FloatProperty|0x9c|0x9c|0|0|
WaitMovieTime|RequiredContextClass|ClassProperty|||0|1|
WaitMovieTime|ActiveInstance|WeakObjectProperty|||0|1|
WaitMovieTime|TimerWorld|WeakObjectProperty|||0|1|
WaitPickKeyItems|Items|ArrayProperty<StructProperty(BCS_ChobiPickKeyItemEntry)>|0x98|0x98|0|0|
WaitPickKeyItems|MoveTime|FloatProperty|0xa8|0xa8|0|0|
WaitPickKeyItems|HoverScale|FloatProperty|0xac|0xac|0|0|
WaitPickKeyItems|AppearTime|FloatProperty|0xb0|0xb0|0|0|
WaitPickKeyItems|AppearOffset|StructProperty(Vector)|0xb8|0xb8|0|0|
WaitPickKeyItems|AppearStartScale|FloatProperty|0xc8|0xc8|0|0|0.0f at 0xc8; high dword 0xcc holds hidden float -2.5f.
WaitPickKeyItems|AppearFadeParameter|NameProperty|0xd0|0xd4|1|0|Constructor writes FName 'O' at 0xd4; schema says 0xd0; extra float 1.0f is written at 0xd0.
WaitPickKeyItems|AppearInterval|FloatProperty|0xd8|0xdc|1|0|Constructor writes float 0.15f at 0xdc; schema says 0xd8.
WaitPickKeyItems|AppearStyle|EnumProperty<ByteProperty>|0xdc|0xdc|1|0|Schema offset 0xdc overlaps the float 0.15f written by the constructor; native enum value not established.
WaitPickKeyItems|DropHeight|FloatProperty|0xe0|0xe0|0|0|Constructor writes byte 0 at 0xe0; full float width not established.
WaitPickKeyItems|DropHoldTime|FloatProperty|0xe4|0xe4|0|0|float 8.2f at 0xe4.
WaitPickKeyItems|DropTime|FloatProperty|0xe8|0xe8|0|0|float 1/12 (0x3daaaaab) at 0xe8; hidden float 0.0f at 0xec.
WaitPickKeyItems|DropStretch|StructProperty(Vector)|0xf0|0xf0|0|0|64-bit constants 1.0 (0xf0) and 0.88 (0xf8).
WaitPickKeyItems|LandSquash|StructProperty(Vector)|0x100|0x100|0|0|64-bit constants 1.04 (0x100) and 1.0 (0x108).
WaitPickKeyItems|LandSquashTime|FloatProperty|0x110|0x110|0|0|64-bit constants 1.08 (0x110) and 0.95 (0x118).
WaitPickKeyItems|DropSE|StructProperty(InstancedStruct)|0x118|0x118|0|0|
WaitPickKeyItems|ShowInfo|BoolProperty|0x128|0x138|1|0|Constructor writes byte 1 at native 0x138; schema places ShowInfo at 0x128 (which receives 0x14115eda0 in the constructor).
WaitPickKeyItems|PickSE|StructProperty(InstancedStruct)|0x130|0x130|0|0|
WaitPickKeyItems|SelectionSubsystem|ObjectProperty|0x140|0x140|0|0|
WaitPickKeyItems|ResolvedPickSE|ObjectProperty|0x148|0x148|0|0|
WaitPickKeyItems|ResolvedDropSE|ObjectProperty|0x150|0x150|0|0|
WaitPickKeyItems|KeyInfoWidget|ObjectProperty|0x158|0x158|0|0|
WaitPickKeyItems|RequiredContextClass|ClassProperty|||0|1|
WaitPickKeyItems|ActiveInstance|WeakObjectProperty|||0|1|
WaitPickKeyItems|TimerWorld|WeakObjectProperty|||0|1|
WaitSelectGlass|Remove|BoolProperty|0x98|0x98|0|0|
WaitSelectGlass|PlacementHandler|ObjectProperty|0xa0|0xa0|0|0|
WaitSelectGlass|SelectionSubsystem|ObjectProperty|0xa8|0xa8|0|0|
WaitSelectGlass|GlassSelectInputOwner|ObjectProperty|0xb0|0xb0|0|0|
WaitSelectGlass|CandidateGlasses|ArrayProperty<ObjectProperty>|0xb8|0xb8|0|0|
WaitSelectGlass|RequiredContextClass|ClassProperty|||0|1|
WaitSelectGlass|ActiveInstance|WeakObjectProperty|||0|1|
WaitSelectGlass|TimerWorld|WeakObjectProperty|||0|1|
WaitCameraFade|MaxWaitSeconds|FloatProperty|0x98|0x98|0|0|
WaitCameraFade|RequiredContextClass|ClassProperty|||0|1|
WaitCameraFade|ActiveInstance|WeakObjectProperty|||0|1|
WaitCameraFade|TimerWorld|WeakObjectProperty|||0|1|
WaitFullscreenMovie|MaxWaitSeconds|FloatProperty|0x98|0x98|0|0|
WaitFullscreenMovie|RequiredContextClass|ClassProperty|||0|1|
WaitFullscreenMovie|ActiveInstance|WeakObjectProperty|||0|1|
WaitFullscreenMovie|TimerWorld|WeakObjectProperty|||0|1|
Dialogue|WaitTimeAfterFinishTextAnimation|FloatProperty|0x98|0x98|0|0|
Dialogue|Auto|BoolProperty|0x9c|0x9c|0|0|
Dialogue|MaxWaitSeconds|FloatProperty|0xa0|0xa0|0|0|
Dialogue|TextSpeed|FloatProperty|0xa4|0xa4|0|0|
Dialogue|Style|EnumProperty<ByteProperty>|0xa8|0xa8|0|0|
Dialogue|Voice|StructProperty(InstancedStruct)|0xb0|0xb0|0|0|
Dialogue|VoiceComponent|ObjectProperty|0xc0|0xc0|0|0|
Dialogue|Speaker|NameProperty|||0|1|
Dialogue|Text|TextProperty|||0|1|
Dialogue|RequiredContextClass|ClassProperty|||0|1|
Dialogue|ActiveInstance|WeakObjectProperty|||0|1|
Dialogue|TimerWorld|WeakObjectProperty|||0|1|
DialogueNoVoice|WaitTimeAfterFinishTextAnimation|FloatProperty|0x98|0x98|0|1|
DialogueNoVoice|Auto|BoolProperty|0x9c|0x9c|0|1|
DialogueNoVoice|MaxWaitSeconds|FloatProperty|0xa0|0xa0|0|1|
DialogueNoVoice|TextSpeed|FloatProperty|0xa4|0xa4|0|1|
DialogueNoVoice|Style|EnumProperty<ByteProperty>|0xa8|0xa8|0|1|
DialogueNoVoice|Voice|StructProperty(InstancedStruct)|0xb0|0xb0|0|1|
DialogueNoVoice|VoiceComponent|ObjectProperty|0xc0|0xc0|0|1|
DialogueNoVoice|Speaker|NameProperty|||0|1|
DialogueNoVoice|Text|TextProperty|||0|1|
DialogueNoVoice|RequiredContextClass|ClassProperty|||0|1|
DialogueNoVoice|ActiveInstance|WeakObjectProperty|||0|1|
DialogueNoVoice|TimerWorld|WeakObjectProperty|||0|1|
VoiceSyncDialogue|WaitTimeAfterFinishTextAnimation|FloatProperty|0x98|0x98|0|1|
VoiceSyncDialogue|Auto|BoolProperty|0x9c|0x9c|0|1|
VoiceSyncDialogue|MaxWaitSeconds|FloatProperty|0xa0|0xa0|0|1|
VoiceSyncDialogue|TextSpeed|FloatProperty|0xa4|0xa4|0|1|
VoiceSyncDialogue|Style|EnumProperty<ByteProperty>|0xa8|0xa8|0|1|
VoiceSyncDialogue|Voice|StructProperty(InstancedStruct)|0xb0|0xb0|0|1|
VoiceSyncDialogue|VoiceComponent|ObjectProperty|0xc0|0xc0|0|1|
VoiceSyncDialogue|Speaker|NameProperty|||0|1|
VoiceSyncDialogue|Text|TextProperty|||0|1|
VoiceSyncDialogue|RequiredContextClass|ClassProperty|||0|1|
VoiceSyncDialogue|ActiveInstance|WeakObjectProperty|||0|1|
VoiceSyncDialogue|TimerWorld|WeakObjectProperty|||0|1|
ChoiceDialogue|WaitTimeAfterFinishTextAnimation|FloatProperty|0x98|0x98|0|1|
ChoiceDialogue|Auto|BoolProperty|0x9c|0x9c|0|1|
ChoiceDialogue|MaxWaitSeconds|FloatProperty|0xa0|0xa0|0|1|
ChoiceDialogue|TextSpeed|FloatProperty|0xa4|0xa4|0|1|
ChoiceDialogue|Style|EnumProperty<ByteProperty>|0xa8|0xa8|0|1|
ChoiceDialogue|Voice|StructProperty(InstancedStruct)|0xb0|0xb0|0|1|
ChoiceDialogue|VoiceComponent|ObjectProperty|0xc0|0xc0|0|1|
ChoiceDialogue|Speaker|NameProperty|||0|1|
ChoiceDialogue|Text|TextProperty|||0|1|
ChoiceDialogue|RequiredContextClass|ClassProperty|||0|1|
ChoiceDialogue|ActiveInstance|WeakObjectProperty|||0|1|
ChoiceDialogue|TimerWorld|WeakObjectProperty|||0|1|
AcceptDialogue|WaitTimeAfterFinishTextAnimation|FloatProperty|0x98|0x98|0|1|
AcceptDialogue|Auto|BoolProperty|0x9c|0x9c|0|1|
AcceptDialogue|MaxWaitSeconds|FloatProperty|0xa0|0xa0|0|1|
AcceptDialogue|TextSpeed|FloatProperty|0xa4|0xa4|0|1|
)DGBCS"
R"DGBCS(AcceptDialogue|Style|EnumProperty<ByteProperty>|0xa8|0xa8|0|1|
AcceptDialogue|Voice|StructProperty(InstancedStruct)|0xb0|0xb0|0|1|
AcceptDialogue|VoiceComponent|ObjectProperty|0xc0|0xc0|0|1|
AcceptDialogue|Speaker|NameProperty|||0|1|
AcceptDialogue|Text|TextProperty|||0|1|
AcceptDialogue|RequiredContextClass|ClassProperty|||0|1|
AcceptDialogue|ActiveInstance|WeakObjectProperty|||0|1|
AcceptDialogue|TimerWorld|WeakObjectProperty|||0|1|
PlaySE|Sound|StructProperty(InstancedStruct)|0x98|0x98|0|0|
PlaySE|Volume|FloatProperty|0xa8|0xa8|0|0|
PlaySE|Name|NameProperty|0xb0|0xac|1|0|Execute reads FName Name at 0xac; schema says 0xb0.
PlaySE|Loop|BoolProperty|0xb8|0xb4|1|0|Execute reads byte Loop at 0xb4; schema says 0xb8.
PlaySE|FadeInTime|FloatProperty|0xbc|0xb8|1|0|Execute reads float FadeInTime at 0xb8; schema says 0xbc.
PlaySE|bKeepAfterScriptEnd|BoolProperty|0xc0|0xbc|1|0|Execute reads byte keep flag at 0xbc; schema says 0xc0.
PlaySE|RequiredContextClass|ClassProperty|||0|1|
PlaySE|ActiveInstance|WeakObjectProperty|||0|1|
PlaySE|TimerWorld|WeakObjectProperty|||0|1|
StopSE|Name|NameProperty|0x98|0x98|0|0|
StopSE|FadeOutTime|FloatProperty|0xa0|0xa0|0|0|
StopSE|RequiredContextClass|ClassProperty|||0|1|
StopSE|ActiveInstance|WeakObjectProperty|||0|1|
StopSE|TimerWorld|WeakObjectProperty|||0|1|
PlayBGM|Sound|StructProperty(InstancedStruct)|0x98|0x98|0|0|
PlayBGM|FadeInTime|FloatProperty|0xa8|0xa8|0|0|
PlayBGM|FadeOutTime|FloatProperty|0xac|0xac|0|0|
PlayBGM|bKeepAfterScriptEnd|BoolProperty|0xb0|0xb0|0|0|
PlayBGM|RequiredContextClass|ClassProperty|||0|1|
PlayBGM|ActiveInstance|WeakObjectProperty|||0|1|
PlayBGM|TimerWorld|WeakObjectProperty|||0|1|
StopBGM|FadeOutTime|FloatProperty|0x98|0x98|0|0|
StopBGM|RequiredContextClass|ClassProperty|||0|1|
StopBGM|ActiveInstance|WeakObjectProperty|||0|1|
StopBGM|TimerWorld|WeakObjectProperty|||0|1|
SetBGMVolume|Volume|FloatProperty|0x98|0x98|0|0|
SetBGMVolume|Duration|FloatProperty|0x9c|0x9c|0|0|
SetBGMVolume|Wait|BoolProperty|0xa0|0xa0|0|0|
SetBGMVolume|RequiredContextClass|ClassProperty|||0|1|
SetBGMVolume|ActiveInstance|WeakObjectProperty|||0|1|
SetBGMVolume|TimerWorld|WeakObjectProperty|||0|1|
PlayFamAnim|Anim|StructProperty(InstancedStruct)|0x98|0x98|0|0|
PlayFamAnim|Wait|BoolProperty|0xa8|0xa8|0|0|
PlayFamAnim|MaxWaitSeconds|FloatProperty|0xac|0xac|0|0|
PlayFamAnim|HoldFirstFrame|FloatProperty|0xb0|0xb0|0|0|
PlayFamAnim|AnimationProxy|ObjectProperty|0xb8|0xb8|0|0|
PlayFamAnim|RequiredContextClass|ClassProperty|||0|1|
PlayFamAnim|ActiveInstance|WeakObjectProperty|||0|1|
PlayFamAnim|TimerWorld|WeakObjectProperty|||0|1|
PlayFamAnimNoVoice|NoAnimationObjects|BoolProperty|0xc8|0xc8|0|0|
PlayFamAnimNoVoice|PlayerAnim|StructProperty(InstancedStruct)|0xd0|0xd0|0|0|
PlayFamAnimNoVoice|PlayerAnimMaxFrame|IntProperty|0xe0|0xe0|0|0|
PlayFamAnimNoVoice|PlayerAnimAutoRemove|BoolProperty|0xe4|0xe4|0|0|
PlayFamAnimNoVoice|CameraOffsetOnPlay|BoolProperty|0xe5|0xe5|0|0|
PlayFamAnimNoVoice|CameraOffset|StructProperty(Vector)|0xe8|0xe8|0|0|
PlayFamAnimNoVoice|Script|StructProperty(InstancedStruct)|0xf8|0xf8|0|0|
PlayFamAnimNoVoice|Anim|StructProperty(InstancedStruct)|0x98|0x98|0|1|
PlayFamAnimNoVoice|Wait|BoolProperty|0xa8|0xa8|0|1|
PlayFamAnimNoVoice|MaxWaitSeconds|FloatProperty|0xac|0xac|0|1|
PlayFamAnimNoVoice|HoldFirstFrame|FloatProperty|0xb0|0xb0|0|1|
PlayFamAnimNoVoice|AnimationProxy|ObjectProperty|0xb8|0xb8|0|1|
PlayFamAnimNoVoice|RequiredContextClass|ClassProperty|||0|1|
PlayFamAnimNoVoice|ActiveInstance|WeakObjectProperty|||0|1|
PlayFamAnimNoVoice|TimerWorld|WeakObjectProperty|||0|1|
PlayFamAnimKeepCamera|NoAnimationObjects|BoolProperty|0xc8|0xc8|0|1|
PlayFamAnimKeepCamera|PlayerAnim|StructProperty(InstancedStruct)|0xd0|0xd0|0|1|
PlayFamAnimKeepCamera|PlayerAnimMaxFrame|IntProperty|0xe0|0xe0|0|1|
PlayFamAnimKeepCamera|PlayerAnimAutoRemove|BoolProperty|0xe4|0xe4|0|1|
PlayFamAnimKeepCamera|CameraOffsetOnPlay|BoolProperty|0xe5|0xe5|0|1|
PlayFamAnimKeepCamera|CameraOffset|StructProperty(Vector)|0xe8|0xe8|0|1|
PlayFamAnimKeepCamera|Script|StructProperty(InstancedStruct)|0xf8|0xf8|0|1|
PlayFamAnimKeepCamera|Anim|StructProperty(InstancedStruct)|0x98|0x98|0|1|
PlayFamAnimKeepCamera|Wait|BoolProperty|0xa8|0xa8|0|1|
PlayFamAnimKeepCamera|MaxWaitSeconds|FloatProperty|0xac|0xac|0|1|
PlayFamAnimKeepCamera|HoldFirstFrame|FloatProperty|0xb0|0xb0|0|1|
PlayFamAnimKeepCamera|AnimationProxy|ObjectProperty|0xb8|0xb8|0|1|
PlayFamAnimKeepCamera|RequiredContextClass|ClassProperty|||0|1|
PlayFamAnimKeepCamera|ActiveInstance|WeakObjectProperty|||0|1|
PlayFamAnimKeepCamera|TimerWorld|WeakObjectProperty|||0|1|
PlaySearchFamAnim|Anim|StructProperty(InstancedStruct)|0x98|0x98|0|1|
PlaySearchFamAnim|Wait|BoolProperty|0xa8|0xa8|0|1|
PlaySearchFamAnim|MaxWaitSeconds|FloatProperty|0xac|0xac|0|1|
PlaySearchFamAnim|HoldFirstFrame|FloatProperty|0xb0|0xb0|0|1|
PlaySearchFamAnim|AnimationProxy|ObjectProperty|0xb8|0xb8|0|1|
PlaySearchFamAnim|RequiredContextClass|ClassProperty|||0|1|
PlaySearchFamAnim|ActiveInstance|WeakObjectProperty|||0|1|
PlaySearchFamAnim|TimerWorld|WeakObjectProperty|||0|1|
FadeIn|Duration|FloatProperty|0x98|0x98|0|0|
FadeIn|Wait|BoolProperty|0x9c|0x9c|0|0|
FadeIn|RequiredContextClass|ClassProperty|||0|1|
FadeIn|ActiveInstance|WeakObjectProperty|||0|1|
FadeIn|TimerWorld|WeakObjectProperty|||0|1|
FadeOut|Duration|FloatProperty|0x98|0x98|0|0|
FadeOut|Color|StructProperty(Color)|0xa0|0x9c|1|0|Execute and constructor use packed dword Color at 0x9c; schema says 0xa0.
FadeOut|Wait|BoolProperty|0xb0|0xa0|1|0|Execute and constructor use byte Wait at 0xa0; schema says 0xb0.
FadeOut|RequiredContextClass|ClassProperty|||0|1|
FadeOut|ActiveInstance|WeakObjectProperty|||0|1|
FadeOut|TimerWorld|WeakObjectProperty|||0|1|
StartMainGame|EventScene|BoolProperty|0x98|0x98|0|0|
StartMainGame|RequiredContextClass|ClassProperty|||0|1|
StartMainGame|ActiveInstance|WeakObjectProperty|||0|1|
StartMainGame|TimerWorld|WeakObjectProperty|||0|1|
StartSearchMode|Win|BoolProperty|0x98|0x98|0|0|
StartSearchMode|EventScene|BoolProperty|0x99|0x99|0|0|
StartSearchMode|RequiredContextClass|ClassProperty|||0|1|
StartSearchMode|ActiveInstance|WeakObjectProperty|||0|1|
StartSearchMode|TimerWorld|WeakObjectProperty|||0|1|
// ==== CTORS ====
CTOR|BCS_ChobiCommand_WaitNext|0x144d754a0|agent39_disasm|capstone disassembly of shipping constructor 0x144d754a0; writes vtable 0x147892cc8
CTOR|BCS_ChobiCommand_WaitConfirm|0x144d8d320|agent39_disasm|capstone disassembly of shipping constructor 0x144d8d320; writes vtable 0x147892018
CFIELD|Message|0x98|empty FText (0x1411e5940)|empty
CFIELD|Widget|0xa8|zero-initialised instanced struct (0x14115eda0)|None
CFIELD|ActiveDialog|0xb8|null object pointer (qwords 0xb8..0xe0 zeroed)|None
CTOR|BCS_ChobiCommand_WaitChoice|0x144d8c690|agent39_disasm|capstone disassembly of shipping constructor 0x144d8c690; writes vtable 0x147891970
CFIELD|Choices|0x98|empty TArray (+0x98 data, +0xa0 count)|[]
CFIELD|Widget|0xa8|zero-initialised instanced struct (0x14115eda0)|None
CFIELD|MaxWaitSeconds|0xb8|float32 0x00000000|0.0
CFIELD|ActiveWidget|0xc0|null object pointer (qword 0xc0 zeroed)|None
CTOR|BCS_ChobiCommand_WaitChoiceWithHelp|0x144d8d0c0|agent39_disasm|capstone disassembly of shipping constructor 0x144d8d0c0; writes vtable 0x147891cc0
CFIELD|Help|0xe8|empty TArray (+0xe8 data, +0xf0 count)|[]
CTOR|BCS_ChobiCommand_WaitEvent|0x144d74d60|agent39_disasm|capstone disassembly of shipping constructor 0x144d74d60; writes vtable 0x147892340
CFIELD|Tag|0x98|zero-initialised instanced struct (qword 0x98 zeroed)|None
CFIELD|MaxWaitSeconds|0xa0|float32 0x00000000 at native offset 0xa0 (schema 0xa8)|0.0
CTOR|BCS_ChobiCommand_WaitScriptTime|0x144d7a700|agent39_disasm|capstone disassembly of shipping constructor 0x144d7a700; writes vtable 0x147893378
CFIELD|Seconds|0x98|float32 0x00000000|0.0
CTOR|BCS_ChobiCommand_WaitMovieTime|0x144d8e8b0|agent39_disasm|capstone disassembly of shipping constructor 0x144d8e8b0; writes vtable 0x1478929a0
CFIELD|Seconds|0x98|float32 0x00000000|0.0
CFIELD|MaxWaitSeconds|0x9c|float32 0x41200000|10.0
CTOR|BCS_ChobiCommand_WaitPickKeyItems|0x144d76870|agent39_disasm|capstone disassembly of shipping constructor 0x144d76870; writes vtable 0x147892fe8
CFIELD|Items|0x98|empty TArray (+0x98 data, +0xa0 count)|[]
CFIELD|MoveTime|0xa8|float32 0x3eb33333|0.35
CFIELD|HoverScale|0xac|float32 0x3f933333|1.15
CFIELD|AppearTime|0xb0|float32 0x3f8ccccd|1.1
CFIELD|AppearOffset|0xb8|zeroed 16-byte struct (qwords 0xb8,0xc0)|zeroed
CFIELD|AppearStartScale|0xc8|float32 0x00000000; hidden float -2.5f at 0xcc|0.0
CFIELD|AppearFadeParameter|0xd4|FName via 0x141304720('O') at native 0xd4; extra float 1.0f at 0xd0; schema 0xd0|O
CFIELD|AppearInterval|0xdc|float32 0x3e19999a at native 0xdc; schema 0xd8|0.15
CFIELD|DropHeight|0xe0|byte 0 at 0xe0|0
CFIELD|DropHoldTime|0xe4|float32 0x41033333|8.2
CFIELD|DropTime|0xe8|float32 0x3daaaaab; hidden float 0.0f at 0xec|0.083333336
CFIELD|DropStretch|0xf0|64-bit constants 1.0 (0x3ff0000000000000), 0.88 (0x3fec28f5c0000000)|1.0,0.88
CFIELD|LandSquash|0x100|64-bit constants 1.04 (0x3ff0a3d700000000), 1.0 (0x3ff0000000000000)|1.04,1.0
CFIELD|LandSquashTime|0x110|64-bit constants 1.08 (0x3ff147ae20000000), 0.95 (0x3fee666660000000)|1.08,0.95
CFIELD|ShowInfo|0x138|byte 1 at native 0x138; schema 0x128|true
CTOR|BCS_ChobiCommand_WaitSelectGlass|0x144d6def0|agent39_disasm|capstone disassembly of shipping constructor 0x144d6def0; writes vtable 0x1478936a0
CFIELD|Remove|0x98|byte 0|false
CFIELD|PlacementHandler|0xa0|null object pointer (qword 0xa0 zeroed)|None
CFIELD|SelectionSubsystem|0xa8|null object pointer (qword 0xa8 zeroed)|None
CFIELD|GlassSelectInputOwner|0xb0|null object pointer (qword 0xb0 zeroed)|None
CFIELD|CandidateGlasses|0xb8|empty TArray (+0xb8 data, +0xc0 count)|[]
CTOR|BCS_ChobiCommand_WaitCameraFade|0x144d68ac0|agent39_disasm|capstone disassembly of shipping constructor 0x144d68ac0; writes vtable 0x147891648
CFIELD|MaxWaitSeconds|0x98|float32 0x41200000|10.0
CTOR|BCS_ChobiCommand_WaitFullscreenMovie|0x144d8e590|agent39_disasm|capstone disassembly of shipping constructor 0x144d8e590; writes vtable 0x147892668
CFIELD|MaxWaitSeconds|0x98|float32 0x41700000|15.0
CTOR|BCS_ChobiCommand_Dialogue|0x144d7bee0|agent39_disasm|capstone disassembly of shipping constructor 0x144d7bee0; writes vtable 0x147860f98
CFIELD|WaitTimeAfterFinishTextAnimation|0x98|float32 0x00000000|0.0
CFIELD|Auto|0x9c|byte 0|false
CFIELD|MaxWaitSeconds|0xa0|float32 0x41f00000|30.0
CFIELD|TextSpeed|0xa4|float32 0x3f800000|1.0
CFIELD|Style|0xa8|byte 0 (enum)|0
CFIELD|Voice|0xb0|zero-initialised instanced struct (0x14115eda0)|None
CFIELD|VoiceComponent|0xc0|null object pointer (qword 0xc0 zeroed)|None
CTOR|BCS_ChobiCommand_DialogueNoVoice|0x144d7e720|agent39_disasm|capstone disassembly of shipping constructor 0x144d7e720; writes vtable 0x147860f98
CTOR|BCS_ChobiCommand_VoiceSyncDialogue|0x144d8c660|agent39_disasm|capstone disassembly of shipping constructor 0x144d8c660; writes vtable 0x147891320
CTOR|BCS_ChobiCommand_ChoiceDialogue|0x144d7b440|agent39_disasm|capstone disassembly of shipping constructor 0x144d7b440; writes vtable 0x147861278
CTOR|BCS_ChobiCommand_AcceptDialogue|0x144d7b410|agent39_disasm|capstone disassembly of shipping constructor 0x144d7b410; writes vtable 0x147861570
CTOR|BCS_ChobiCommand_PlaySE|0x144d64c20|agent39_disasm|capstone disassembly of shipping constructor 0x144d64c20; writes vtable 0x1478748a0
CFIELD|Sound|0x98|zero-initialised instanced struct (0x14115eda0)|None
CFIELD|Volume|0xa8|float32 0x3f800000|1.0
CFIELD|Name|0xac|FName None (8 bytes; schema 0xb0)|None
CFIELD|Loop|0xb4|byte 0 (schema 0xb8)|false
CFIELD|FadeInTime|0xb8|float32 0x00000000 (schema 0xbc)|0.0
CFIELD|bKeepAfterScriptEnd|0xbc|byte 0 (schema 0xc0)|false
CTOR|BCS_ChobiCommand_StopSE|0x144d657d0|agent39_disasm|capstone disassembly of shipping constructor 0x144d657d0; writes vtable 0x147890658
CFIELD|Name|0x98|FName None (qword zeroed)|None
CFIELD|FadeOutTime|0xa0|float32 0x3f000000|0.5
)DGBCS"
R"DGBCS(CTOR|BCS_ChobiCommand_PlayBGM|0x144d646d0|p09|exe ctor disassembly; writes vtable 0x147872510
CFIELD|FadeInTime|0xa8|float32 0x3f800000|1.0
CFIELD|FadeOutTime|0xac|float32 0x3f800000|1.0
CFIELD|bKeepAfterScriptEnd|0xb0|byte 0|false
CTOR|BCS_ChobiCommand_StopBGM|0x144d65760|agent39_disasm|capstone disassembly of shipping constructor 0x144d65760; writes vtable 0x14788f2f8
CFIELD|FadeOutTime|0x98|float32 0x3f800000|1.0
CTOR|BCS_ChobiCommand_SetBGMVolume|0x144d65230|agent39_disasm|capstone disassembly of shipping constructor 0x144d65230; writes vtable 0x14787b1f8
CFIELD|Volume|0x98|float32 0x3f800000|1.0
CFIELD|Duration|0x9c|float32 0x3f000000|0.5
CFIELD|Wait|0xa0|byte 0|false
CTOR|BCS_ChobiCommand_PlayFamAnim|0x144d6a120|agent39_disasm|capstone disassembly of shipping constructor 0x144d6a120; writes vtable 0x147872b68
CFIELD|Anim|0x98|zero-initialised instanced struct (0x14115eda0)|None
CFIELD|Wait|0xa8|byte 1|true
CFIELD|MaxWaitSeconds|0xac|float32 0x41f00000|30.0
CFIELD|HoldFirstFrame|0xb0|float32 0x00000000|0.0
CFIELD|AnimationProxy|0xb8|null object pointer (qword 0xb8 zeroed)|None
CTOR|BCS_ChobiCommand_PlayFamAnimNoVoice|0x144d6b7c0|agent39_disasm|capstone disassembly of shipping constructor 0x144d6b7c0; writes vtable 0x147872ec0
CFIELD|NoAnimationObjects|0xc8|byte 0|false
CFIELD|PlayerAnim|0xd0|zero-initialised instanced struct (0x14115eda0)|None
CFIELD|PlayerAnimMaxFrame|0xe0|int32 0|0
CFIELD|PlayerAnimAutoRemove|0xe4|byte 1 (word 0xe4=0x0001)|true
CFIELD|CameraOffsetOnPlay|0xe5|byte 0|false
CFIELD|CameraOffset|0xe8|zeroed 16-byte struct (0x14862d270, 16 zero bytes)|zeroed
CFIELD|Script|0xf8|zero-initialised struct (0x14862d280 zero, 0x14115eda0 at +0x100, word 0x110=0)|None
CTOR|BCS_ChobiCommand_PlayFamAnimKeepCamera|0x144d6a900|agent39_disasm|capstone disassembly of shipping constructor 0x144d6a900; writes vtable 0x1478731b8
CTOR|BCS_ChobiCommand_PlaySearchFamAnim|0x144d6c510|agent39_disasm|capstone disassembly of shipping constructor 0x144d6c510; writes vtable 0x147874bb8
CTOR|BCS_ChobiCommand_FadeIn|0x144d65ed0|p09|exe ctor disassembly; writes vtable 0x147864cf8
CFIELD|Duration|0x98|float32 0x3f800000|1.0
CFIELD|Wait|0x9c|byte 1|true
CTOR|BCS_ChobiCommand_FadeOut|0x144d661b0|p09|exe ctor disassembly; writes vtable 0x147865010
CFIELD|Duration|0x98|float32 0x3f800000|1.0
CFIELD|Color|0x9c|dword 0xff000000 copied from 0x146945604 (opaque black)|4278190080
CFIELD|Wait|0xa0|byte 1|true
CTOR|BCS_ChobiCommand_StartMainGame|0x144d74a60|agent39_disasm|capstone disassembly of shipping constructor 0x144d74a60; writes vtable 0x14788ec98
CFIELD|EventScene|0x98|byte 0|false
CTOR|BCS_ChobiCommand_StartSearchMode|0x144d74ad0|agent39_disasm|capstone disassembly of shipping constructor 0x144d74ad0; writes vtable 0x14788efc0
CFIELD|Win|0x98|byte 1|true
CFIELD|EventScene|0x99|byte 0|false
// ==== EVIDENCE ====
0x144d563d0|bcs_arm_wait_timer|Clears completion byte +0x90, cancels old timer, if maxWait>0 and world valid binds weak world+0x88 and timer handle+0x80.
0x144d56560|bcs_cancel_wait_timer|Cancels timer handle +0x80 when present and clears weak timer world/owner storage.
0x144d56700|bcs_complete_wait|First call sets completion byte +0x90, cancels timer and tail-calls 0x144486980; later calls only cancel.
0x144d56740|bcs_command_context|Tail-jump to 0x144d616a0 command context lookup.
0x144d56750|bcs_wait_skip_requested|Returns command context != null && byte[ctx+0x135] != 0.
0x144d8c7b0|WaitChoice_Reset|WaitChoice reset helper invoked at handler entry and cleanup branches.
0x144d8d4a0|WaitConfirm_Reset|WaitConfirm reset helper.
0x144d7c2a0|Dialogue_Reset|Dialogue reset helper called with tag 'R'; 'N'/'F' used on failure/finish paths.
0x144d6a1e0|PlayFamAnim_Reset|PlayFamAnim handler reset helper.
0x144d77540|WaitPickKeyItems_Reset|WaitPickKeyItems reset helper.
0x144d6df80|WaitSelectGlass_Reset|WaitSelectGlass reset helper.
0x144d8e920|WaitMovieTime_Reset|WaitMovieTime reset helper.
0x144d5d300|color_non_black|Returns true when any RGB byte (bits 0..23) of packed color is non-zero; alpha ignored.
0x144d5d1f0|fade_object_valid|Returns [fade_object+0x48] != 0.
0x146945604|opaque_black_constant|Packed dword 0xff000000 copied by FadeOut constructor.
0x1469262f8|movie_tick_to_seconds|Float64 constant 1e-7 used to convert WaitMovieTime ticks to seconds.
0x14862d270|camera_offset_zero_constants|PlayFamAnimNoVoice constructor copies 16 zero bytes to +0xe8 and 8 zero bytes to +0xf8.
0x14115eda0|instanced_struct_empty_init|Empty instanced-struct initializer used by several constructors.
0x144d7b470|ChoiceDialogue_Execute|Shared ChoiceDialogue/AcceptDialogue handler acquiring target then tail-jumping to Dialogue.
0x144d7c790|Dialogue_Execute|Shared Dialogue/DialogueNoVoice/VoiceSyncDialogue handler.
0x144d8cbb0|WaitChoice_Execute|Shared WaitChoice/WaitChoiceWithHelp handler.
0x144d6a3b0|PlayFamAnim_Execute|Shared PlayFamAnim/PlayFamAnimNoVoice/PlayFamAnimKeepCamera handler.
0x144d6c540|PlaySearchFamAnim_Execute|Prechecks search-anim subsystem then tail-jumps to 0x144d6a3b0.
)DGBCS";

std::vector<std::string> split_pipe(const std::string& line) {
  std::vector<std::string> out;
  std::size_t start = 0;
  while (true) {
    const std::size_t pos = line.find('|', start);
    if (pos == std::string::npos) {
      out.push_back(line.substr(start));
      break;
    }
    out.push_back(line.substr(start, pos - start));
    start = pos + 1;
  }
  return out;
}

uint64_t parse_u64(const std::string& text) {
  if (text.empty()) return 0;
  return static_cast<uint64_t>(std::strtoull(text.c_str(), nullptr, 0));
}

BcsGroup parse_group(const std::string& text) {
  if (text == "wait") return BcsGroup::Wait;
  if (text == "dialogue") return BcsGroup::Dialogue;
  return BcsGroup::External;
}

BcsReturnContract parse_contract(const std::string& text) {
  if (text == "returns_true_and_false") return BcsReturnContract::ReturnsTrueAndFalse;
  if (text == "returns_false_or_dynamic") return BcsReturnContract::ReturnsFalseOrDynamic;
  if (text == "returns_false") return BcsReturnContract::ReturnsFalse;
  return BcsReturnContract::VoidOrUnspecified;
}

std::vector<std::string> split_csv(const std::string& text) {
  std::vector<std::string> out;
  if (text.empty()) return out;
  std::size_t start = 0;
  while (true) {
    const std::size_t pos = text.find(',', start);
    if (pos == std::string::npos) {
      out.push_back(text.substr(start));
      break;
    }
    out.push_back(text.substr(start, pos - start));
    start = pos + 1;
  }
  return out;
}

struct Tables {
  std::vector<BcsHandlerSpec> specs;
  std::vector<BcsCtorDefaults> ctors;
  std::vector<BcsEvidenceRef> refs;
};

Tables parse_tables() {
  enum class Section { None, Specs, Fields, Ctors, Evidence };
  Section section = Section::None;
  Tables tables;
  std::unordered_map<std::string, std::size_t> spec_index;
  std::string_view raw(kTables);
  std::size_t line_start = 0;
  while (line_start <= raw.size()) {
    std::size_t line_end = raw.find('\n', line_start);
    if (line_end == std::string_view::npos) line_end = raw.size();
    std::string line(raw.substr(line_start, line_end - line_start));
    if (!line.empty() && line.back() == '\r') line.pop_back();
    line_start = line_end + 1;
    if (line.empty()) continue;
    if (line.rfind("// ==== SPECS", 0) == 0) {
      section = Section::Specs;
      continue;
    }
    if (line.rfind("// ==== FIELDS", 0) == 0) {
      section = Section::Fields;
      continue;
    }
    if (line.rfind("// ==== CTORS", 0) == 0) {
      section = Section::Ctors;
      continue;
    }
    if (line.rfind("// ==== EVIDENCE", 0) == 0) {
      section = Section::Evidence;
      continue;
    }
    const std::vector<std::string> p = split_pipe(line);
    if (section == Section::Specs && p.size() >= 22) {
      BcsHandlerSpec spec;
      spec.short_name = p[0];
      spec.class_name = p[1];
      spec.parent_class = p[2];
      spec.group = parse_group(p[3]);
      spec.category = p[4];
      spec.event_kind = p[5];
      spec.return_contract = parse_contract(p[6]);
      spec.in_schema = p[7] == "1";
      spec.fully_reversed = p[8] == "1";
      spec.vtable_va = parse_u64(p[9]);
      spec.slot84_va = parse_u64(p[10]);
      spec.execute_va = parse_u64(p[11]);
      spec.ctor_va = parse_u64(p[12]);
      spec.slot84_offset = static_cast<uint32_t>(parse_u64(p[13]));
      spec.execute_size = static_cast<uint32_t>(parse_u64(p[14]));
      spec.class_size = static_cast<uint32_t>(parse_u64(p[15]));
      spec.decoded_exports = static_cast<uint32_t>(parse_u64(p[16]));
      spec.shared_handler_group = p[17];
      spec.shared_with = split_csv(p[18]);
      spec.callbacks = split_csv(p[19]);
      spec.evidence = p[20];
      spec.handler_note = p[21];
      spec_index[spec.short_name] = tables.specs.size();
      tables.specs.push_back(std::move(spec));
    } else if (section == Section::Fields && p.size() >= 8) {
      auto it = spec_index.find(p[0]);
      if (it == spec_index.end()) continue;
      BcsSchemaField field;
      field.name = p[1];
      field.type = p[2];
      field.schema_offset = p[3];
      field.native_offset = p[4];
      field.offset_conflict = p[5] == "1";
      field.inherited = p[6] == "1";
      field.note = p[7];
      tables.specs[it->second].schema_fields.push_back(std::move(field));
    } else if (section == Section::Ctors && !p.empty()) {
      if (p[0] == "CTOR" && p.size() >= 5) {
        BcsCtorDefaults ctor;
        ctor.class_name = p[1];
        ctor.ctor_va = p[2];
        ctor.provenance = p[3];
        ctor.evidence = p[4];
        tables.ctors.push_back(std::move(ctor));
      } else if (p[0] == "CFIELD" && p.size() >= 5 && !tables.ctors.empty()) {
        BcsCtorFieldDefault field;
        field.property = p[1];
        field.offset = p[2];
        field.encoding = p[3];
        field.value = p[4];
        tables.ctors.back().fields.push_back(std::move(field));
      }
    } else if (section == Section::Evidence && p.size() >= 3) {
      BcsEvidenceRef ref;
      ref.va = parse_u64(p[0]);
      ref.name = p[1];
      ref.summary = p[2];
      tables.refs.push_back(std::move(ref));
    }
  }
  return tables;
}

const Tables& tables() {
  static const Tables parsed = parse_tables();
  return parsed;
}

std::string handler_path(const BcsHandlerSpec& spec) {
  return spec.shared_handler_group.empty() ? spec.short_name : spec.shared_handler_group;
}

void arm_wait(BcsWaitState& state, float max_wait_seconds, bool world_valid) {
  state.completion_flag = false;
  bcs_cancel_wait_timer(state);
  if (max_wait_seconds > 0.0f && world_valid) {
    state.timer_armed = true;
    state.timer_seconds = max_wait_seconds;
    state.world_bound = true;
  }
}

// ---- Shared handler bodies recovered as helpers --------------------------

BcsEvalResult eval_dialogue_body(const BcsCommandState& state,
                                 const BcsHostContext& ctx,
                                 BcsHostHooks& hooks,
                                 const std::string& path) {
  (void)state;
  BcsEvalResult r;
  r.path = path;
  hooks.record("reset:R");
  if (ctx.dialogue_global_active || !ctx.context_present || !ctx.skip_requested) {
    hooks.record("cleanup_existing");
    if (ctx.dialogue_existing_active) {
      r.decision = "existing_active";
      return r;
    }
    hooks.record("finish_other_dialogue");
  }
  if (!ctx.dialogue_context_present) {
    r.decision = "context_missing";
    return r;
  }
  if (!ctx.dialogue_widget_context_present) {
    r.decision = "widget_context_missing";
    return r;
  }
  hooks.record("setup_speech");
  if (!ctx.dialogue_callbacks_bind_ok) {
    r.decision = "bind_failed";
    return r;
  }
  if (!ctx.dialogue_text_object_present) {
    hooks.record("reset:N");
    r.decision = "text_missing";
    return r;
  }
  hooks.record("start_text");
  r.return_value = true;
  r.decision = "started";
  return r;
}

BcsEvalResult eval_play_fam_anim_body(const BcsHandlerSpec& spec,
                                      const BcsCommandState& state,
                                      const BcsHostContext& ctx,
                                      BcsHostHooks& hooks,
                                      const std::string& path) {
  (void)spec;
  BcsEvalResult r;
  r.path = path;
  hooks.record("reset:PlayFamAnim");
  if (!ctx.context_present) {
    r.decision = "context_missing";
    return r;
  }
  if (!ctx.anim_context_present) {
    r.decision = "anim_context_missing";
    return r;
  }
  if (!state.anim_resolved) {
    r.decision = "anim_unresolved";
    return r;
  }
  hooks.record(state.anim_type_special ? "setup_special_anim" : "setup_class_anim");
  if (!state.anim_handle_valid) {
    r.decision = "handle_missing";
    return r;
  }
  hooks.record("bind_anim_callbacks");
  float arm_seconds = state.max_wait_seconds;
  if (state.max_wait_seconds > 0.0f && state.wait) {
    const float hold = state.hold_first_frame > 0.0f ? state.hold_first_frame : 0.0f;
    arm_seconds = hold + state.max_wait_seconds;
  }
  arm_wait(r.wait, arm_seconds, ctx.world_present);
  hooks.record("play_anim");
  r.return_value = true;
  r.decision = "armed";
  return r;
}

}  // namespace

// ---- Public metadata accessors -------------------------------------------

std::string_view to_string(BcsGroup group) {
  switch (group) {
    case BcsGroup::Wait: return "wait";
    case BcsGroup::Dialogue: return "dialogue";
    case BcsGroup::External: return "external";
  }
  return "external";
}

std::string_view to_string(BcsReturnContract contract) {
  switch (contract) {
    case BcsReturnContract::VoidOrUnspecified: return "void_or_unspecified";
    case BcsReturnContract::ReturnsTrueAndFalse: return "returns_true_and_false";
    case BcsReturnContract::ReturnsFalseOrDynamic: return "returns_false_or_dynamic";
    case BcsReturnContract::ReturnsFalse: return "returns_false";
  }
  return "void_or_unspecified";
}

const std::vector<BcsHandlerSpec>& bcs_handler_specs() {
  return tables().specs;
}

const BcsHandlerSpec* find_bcs_handler(std::string_view short_name) {
  for (const BcsHandlerSpec& spec : tables().specs) {
    if (spec.short_name == short_name) return &spec;
  }
  return nullptr;
}

const BcsHandlerSpec* find_bcs_handler_by_class(std::string_view class_name) {
  for (const BcsHandlerSpec& spec : tables().specs) {
    if (spec.class_name == class_name) return &spec;
  }
  return nullptr;
}

const std::vector<BcsCtorDefaults>& bcs_ctor_defaults() {
  return tables().ctors;
}

const BcsCtorDefaults* find_bcs_ctor_defaults(std::string_view class_name) {
  for (const BcsCtorDefaults& ctor : tables().ctors) {
    if (ctor.class_name == class_name) return &ctor;
  }
  return nullptr;
}

const std::vector<BcsEvidenceRef>& bcs_evidence_refs() {
  return tables().refs;
}

// ---- Shared wait-helper state machine ------------------------------------

void bcs_arm_wait_timer(BcsWaitState& state, float max_wait_seconds, bool world_valid) {
  arm_wait(state, max_wait_seconds, world_valid);
}

void bcs_cancel_wait_timer(BcsWaitState& state) {
  state.timer_armed = false;
  state.timer_seconds = 0.0f;
  state.world_bound = false;
}

bool bcs_complete_wait(BcsWaitState& state) {
  if (state.completion_flag) {
    bcs_cancel_wait_timer(state);
    return false;
  }
  state.completion_flag = true;
  bcs_cancel_wait_timer(state);
  state.completion_notified = true;
  return true;
}

bool bcs_wait_skip_requested(const BcsHostContext& ctx) {
  return ctx.context_present && ctx.skip_requested;
}

void BcsHostHooks::record(std::string call) {
  calls.push_back(std::move(call));
}

void BcsHostHooks::callback(std::string name) {
  callbacks.push_back(std::move(name));
}

// ---- Handler evaluation ---------------------------------------------------

BcsEvalResult eval_bcs_handler(const BcsHandlerSpec& spec,
                               const BcsCommandState& state,
                               const BcsHostContext& ctx,
                               BcsHostHooks& hooks) {
  BcsEvalResult r;
  r.path = handler_path(spec);
  const std::string& h = spec.short_name;

  if (h == "WaitScriptTime") {
    if (!ctx.context_present || !ctx.world_present) {
      r.decision = "guard_missing";
      return r;
    }
    const double remaining = static_cast<double>(state.seconds) -
                             (state.world_time_seconds -
                              static_cast<double>(state.context_time_seconds));
    if (static_cast<float>(remaining) > 0.0f) {
      hooks.record("notify_wait");
      r.return_value = true;
      r.decision = "time_remaining";
    } else {
      r.decision = "time_elapsed";
    }
    return r;
  }

  if (h == "WaitNext") {
    hooks.record("reset:R");
    if (ctx.skip_requested) {
      r.decision = "skipped";
      return r;
    }
    if (!ctx.context_present || !ctx.world_present || !ctx.widget_context_present ||
        !ctx.widget_present || !ctx.widget_class_valid) {
      r.decision = "guard_missing";
      return r;
    }
    hooks.record("subscribe:W");
    if (!ctx.widget_delegate_bind_ok) {
      r.decision = "bind_failed";
      return r;
    }
    if (!state.event_payload_ready) {
      r.decision = "payload_empty";
      return r;
    }
    hooks.record("arm_wait");
    arm_wait(r.wait, 0.0f, ctx.world_present);
    hooks.record("resolve_target");
    r.return_value = true;
    r.decision = "armed";
    return r;
  }

  if (h == "WaitEvent") {
    hooks.record("reset:WaitEvent");
    if (!ctx.context_present) {
      r.decision = "context_missing";
      return r;
    }
    if (!state.has_tag) {
      r.decision = "no_tag";
      return r;
    }
    if (!ctx.event_object_present) {
      r.decision = "no_event_object";
      return r;
    }
    hooks.record("subscribe:W");
    if (!state.event_received) {
      r.decision = "no_event";
      return r;
    }
    hooks.record("arm_wait");
    arm_wait(r.wait, state.max_wait_seconds, ctx.world_present);
    r.return_value = true;
    r.decision = "armed";
    return r;
  }

  if (h == "WaitChoice" || h == "WaitChoiceWithHelp") {
    hooks.record("reset:WaitChoice");
    if (!ctx.context_present) {
      r.decision = "context_missing";
      return r;
    }
    if (!ctx.world_present) {
      r.decision = "world_missing";
      return r;
    }
    if (state.choices_count == 0) {
      r.decision = "no_choices";
      return r;
    }
    if (ctx.widget_context_present) {
      hooks.record(ctx.skip_requested ? "select_skip_index" : "select_default");
    }
    if (!ctx.widget_present) {
      r.decision = "widget_missing";
      return r;
    }
    if (!ctx.widget_class_valid) {
      r.decision = "widget_invalid";
      return r;
    }
    hooks.record("bind_widget_event");
    if (!ctx.widget_delegate_bind_ok) {
      r.decision = "bind_failed";
      return r;
    }
    hooks.widget_event_subscribed = true;
    if (ctx.widget_context_present && ctx.choice_optional_owner_present) {
      hooks.record("bind_owner_event");
    }
    hooks.record("arm_wait");
    arm_wait(r.wait, state.max_wait_seconds, ctx.world_present);
    hooks.record("widget_call");
    if (state.choices_selected) {
      bcs_cancel_wait_timer(r.wait);
      hooks.record("cleanup:selected");
      r.return_value = true;
      r.decision = "selected";
      return r;
    }
    if (state.choice_canceled) {
      if (state.cancel_reason > 0) hooks.record("notify_cancel_reason");
      hooks.record("complete_wait");
      bcs_complete_wait(r.wait);
      r.return_value = true;
      r.decision = "canceled";
      return r;
    }
    if (state.wait_timer_fired || state.widget_call_true) {
      r.return_value = true;
      r.decision = "widget_result";
      return r;
    }
    hooks.record("cancel_wait");
    bcs_cancel_wait_timer(r.wait);
    hooks.record("notify_owner");
    r.decision = "waiting";
    return r;
  }

  if (h == "WaitConfirm") {
    hooks.record("reset:WaitConfirm");
    if (!ctx.context_present) {
      r.decision = "context_missing";
      return r;
    }
    if (!ctx.world_present) {
      r.decision = "world_missing";
      return r;
    }
    if (!ctx.active_dialogue_widget_present) {
      r.decision = "no_active_dialogue";
      return r;
    }
    if (!ctx.active_dialogue_class_valid) {
      r.decision = "class_invalid";
      return r;
    }
    if (!ctx.confirm_world_bind_ok) {
      r.decision = "world_bind_failed";
      return r;
    }
    hooks.record("set_widget_flag");
    hooks.record("update_dialogs");
    hooks.record("bind_delegate");
    if (!ctx.widget_delegate_bind_ok) {
      r.decision = "bind_failed";
      return r;
    }
    hooks.widget_event_subscribed = true;
    if (ctx.confirm_optional_owner_present) hooks.record("bind_owner");
    hooks.record("arm_wait");
    arm_wait(r.wait, 0.0f, ctx.world_present);
    hooks.record("confirm_show");
    if (state.confirm_success) {
      hooks.record("complete_wait");
      bcs_complete_wait(r.wait);
      r.return_value = true;
      r.decision = "confirmed";
      return r;
    }
    if (state.confirm_cancel) {
      if (state.confirm_cancel_reason > 0) hooks.record("notify_cancel_reason");
      hooks.record("complete_wait");
      bcs_complete_wait(r.wait);
      r.return_value = true;
      r.decision = "canceled";
      return r;
    }
    if (state.wait_timer_fired) {
      hooks.record("complete_wait");
      bcs_complete_wait(r.wait);
      r.return_value = true;
      r.decision = "timer_fired";
      return r;
    }
    r.decision = "pending";
    return r;
  }

  if (h == "WaitMovieTime") {
    hooks.record("reset:WaitMovieTime");
    bcs_cancel_wait_timer(r.wait);
    if (ctx.skip_requested) {
      r.decision = "skipped";
      return r;
    }
    if (!ctx.movie_object_present) {
      r.decision = "movie_missing";
      return r;
    }
    if (!ctx.movie_player_present) {
      r.decision = "player_missing";
      return r;
    }
    if (!ctx.movie_ticking) {
      r.decision = "not_ticking";
      return r;
    }
    const double elapsed = static_cast<double>(state.movie_elapsed_ticks) * kMovieTickToSeconds;
    if (elapsed >= static_cast<double>(state.seconds)) {
      r.decision = "elapsed";
      return r;
    }
    if (!ctx.world_present) {
      r.decision = "world_missing";
      return r;
    }
    hooks.record("bind_timer");
    arm_wait(r.wait, state.max_wait_seconds, true);
    r.return_value = true;
    r.decision = "armed";
    return r;
  }

  if (h == "WaitFullscreenMovie") {
    hooks.record("clear_fields");
    if (!ctx.world_present) {
      r.decision = "world_missing";
      return r;
    }
    if (!ctx.fullscreen_movie_object_present) {
      r.decision = "movie_missing";
      return r;
    }
    if (state.movie_id == 0) {
      r.decision = "movie_id_zero";
      return r;
    }
    hooks.record("bind_delegate");
    arm_wait(r.wait, state.max_wait_seconds, true);
    r.return_value = true;
    r.decision = "armed";
    return r;
  }

  if (h == "WaitPickKeyItems") {
    hooks.record("reset:WaitPickKeyItems");
    if (!ctx.context_present || !ctx.world_present) {
      r.decision = "guard_missing";
      return r;
    }
    if (!ctx.selection_subsystem_present) {
      r.decision = "selection_missing";
      return r;
    }
    if (state.items_count == 0) {
      r.decision = "no_items";
      return r;
    }
    if (state.resolved_item_count == 0) {
      r.decision = "no_resolved_items";
      return r;
    }
    hooks.record("resolve_items");
    if (!ctx.widget_delegate_bind_ok) {
      r.decision = "bind_failed";
      return r;
    }
    hooks.record("arm_wait");
    arm_wait(r.wait, state.max_wait_seconds, ctx.world_present);
    r.return_value = true;
    r.decision = "armed";
    return r;
  }

  if (h == "WaitSelectGlass") {
    hooks.record("reset:WaitSelectGlass");
    if (!ctx.context_present) {
      r.decision = "context_missing";
      return r;
    }
    if (!ctx.selection_subsystem_present) {
      r.decision = "selection_missing";
      return r;
    }
    hooks.record("setup_selection");
    if (!state.placement_handler_present) {
      r.decision = "placement_missing";
      return r;
    }
    if (!state.placement_class_valid) {
      r.decision = "placement_invalid";
      return r;
    }
    hooks.record("arm_wait");
    arm_wait(r.wait, state.max_wait_seconds, ctx.world_present);
    if (!state.candidate_glasses_present) {
      bcs_cancel_wait_timer(r.wait);
      r.decision = "no_candidates";
      return r;
    }
    if (state.selection_rejected) {
      bcs_cancel_wait_timer(r.wait);
      r.decision = "rejected";
      return r;
    }
    if (state.active_glass_match) {
      hooks.record("select_active");
      r.return_value = true;
      r.decision = "matched";
      return r;
    }
    hooks.record("request_select");
    r.return_value = true;
    r.decision = "requested";
    return r;
  }

  if (h == "WaitCameraFade") {
    if (!ctx.viewport_present) {
      r.decision = "viewport_missing";
      return r;
    }
    if (ctx.skip_requested) {
      r.decision = "skipped";
      return r;
    }
    if (!ctx.viewport_fade_layer_enabled) {
      r.decision = "fade_layer_disabled";
      return r;
    }
    if (!ctx.viewport_fade_active) {
      r.decision = "fade_inactive";
      return r;
    }
    arm_wait(r.wait, state.max_wait_seconds, ctx.world_present);
    if (!ctx.world_present) {
      hooks.record("complete_no_world");
      bcs_complete_wait(r.wait);
      r.return_value = true;
      r.decision = "no_world";
      return r;
    }
    hooks.record("bind_timer");
    r.return_value = true;
    r.decision = "armed";
    return r;
  }

  if (h == "Dialogue" || h == "DialogueNoVoice" || h == "VoiceSyncDialogue") {
    return eval_dialogue_body(state, ctx, hooks, handler_path(spec));
  }

  if (h == "ChoiceDialogue" || h == "AcceptDialogue") {
    if (!ctx.dialogue_context_present) {
      r.decision = "context_missing";
      return r;
    }
    if (!ctx.dialogue_target_present) {
      r.decision = "target_missing";
      return r;
    }
    if (ctx.dialogue_target_rejected) {
      r.decision = "target_rejected";
      return r;
    }
    hooks.record("acquire_target");
    BcsEvalResult inner = eval_dialogue_body(state, ctx, hooks, "Dialogue");
    r.return_value = inner.return_value;
    r.wait = inner.wait;
    r.decision = "tail_" + inner.decision;
    return r;
  }

  if (h == "PlaySE") {
    if (!state.sound_resolved) {
      r.decision = "sound_unresolved";
      return r;
    }
    hooks.record("query_sound");
    const bool is_playing = state.sound_is_playing;
    const bool loop = state.loop;
    const bool has_name = state.has_name;
    const bool keep = state.keep_after_script_end;
    const float volume = state.volume;
    if (ctx.skip_requested) {
      if (!loop && !is_playing && !has_name && !keep) {
        r.decision = "skip_noop";
        return r;
      }
    }
    const bool simple_path = !has_name && volume <= 0.0f && !is_playing && !keep;
    if (!ctx.audio_present) {
      r.decision = "audio_missing";
      return r;
    }
    if (!keep && !ctx.audio_handle_ok) {
      r.decision = "handle_missing";
      return r;
    }
    if (!keep) hooks.record("acquire_handle");
    hooks.record(simple_path ? "play_simple" : "play_advanced");
    if (!keep) hooks.record("attach_handle_cleanup");
    r.decision = "issued";
    return r;
  }

  if (h == "StopSE") {
    if (!ctx.audio_present) {
      r.decision = "audio_missing";
      return r;
    }
    hooks.record("stop_se");
    r.decision = "issued";
    return r;
  }

  if (h == "PlayBGM") {
    if (!ctx.audio_present) {
      r.decision = "audio_missing";
      return r;
    }
    if (!state.sound_resolved) {
      r.decision = "sound_unresolved";
      return r;
    }
    hooks.record("query_sound");
    const bool keep = state.bgm_keep_after_script_end;
    if (!keep && !ctx.audio_handle_ok) {
      r.decision = "handle_missing";
      return r;
    }
    hooks.record("play_bgm");
    r.decision = "issued";
    return r;
  }

  if (h == "StopBGM") {
    if (!ctx.audio_present) {
      r.decision = "audio_missing";
      return r;
    }
    hooks.record("stop_bgm");
    r.decision = "issued";
    return r;
  }

  if (h == "SetBGMVolume") {
    if (!ctx.audio_present) {
      r.decision = "audio_missing";
      return r;
    }
    if (!ctx.audio_handle_ok) {
      r.decision = "handle_missing";
      return r;
    }
    hooks.record("acquire_handle");
    hooks.record("set_volume");
    const float duration = ctx.skip_requested ? 0.0f : state.duration;
    if (state.wait && duration > 0.0f) {
      arm_wait(r.wait, duration, ctx.world_present);
      r.return_value = true;
      r.decision = "armed";
      return r;
    }
    r.decision = "applied";
    return r;
  }

  if (h == "PlayFamAnim" || h == "PlayFamAnimNoVoice" || h == "PlayFamAnimKeepCamera") {
    return eval_play_fam_anim_body(spec, state, ctx, hooks, handler_path(spec));
  }

  if (h == "PlaySearchFamAnim") {
    if (!ctx.context_present) {
      r.decision = "context_missing";
      return r;
    }
    if (!ctx.search_anim_subsystem_present) {
      r.decision = "search_anim_unavailable";
      return r;
    }
    BcsEvalResult inner = eval_play_fam_anim_body(spec, state, ctx, hooks, "PlaySearchFamAnim");
    inner.decision = "tail_" + inner.decision;
    return inner;
  }

  if (h == "FadeIn") {
    if (!ctx.context_present) {
      r.decision = "context_missing";
      return r;
    }
    if (!ctx.viewport_present) {
      r.decision = "viewport_missing";
      return r;
    }
    const bool has_fade_object = ctx.fade_object_present && ctx.fade_object_valid;
    if (has_fade_object) hooks.record("fade_object_update");
    if (ctx.viewport_fade_layer_enabled) {
      if (state.duration > 0.0f) {
        hooks.record("fade_start");
        if (!has_fade_object) hooks.record("notify_owner");
        if (!state.wait) {
          r.decision = "applied";
          return r;
        }
        arm_wait(r.wait, state.duration, ctx.world_present);
        r.return_value = true;
        r.decision = "armed";
        return r;
      }
      hooks.record("immediate_fade");
      r.decision = "immediate";
      return r;
    }
    if (state.duration <= 0.0f) {
      hooks.record("immediate_fade");
      r.decision = "immediate";
      return r;
    }
    if (!state.wait) {
      r.decision = "not_waiting";
      return r;
    }
    arm_wait(r.wait, state.duration, ctx.world_present);
    r.return_value = true;
    r.decision = "armed";
    return r;
  }

  if (h == "FadeOut") {
    if (!ctx.context_present) {
      r.decision = "context_missing";
      return r;
    }
    if (!ctx.viewport_present) {
      r.decision = "viewport_missing";
      return r;
    }
    const float duration = ctx.skip_requested ? 0.0f : state.duration;
    const bool has_fade_object = ctx.fade_object_present && ctx.fade_object_valid;
    const bool non_black = (state.color & 0x00ffffffu) != 0;
    if (non_black) {
      if (!has_fade_object) {
        r.decision = "fade_object_missing";
        return r;
      }
      hooks.record("fade_object_nonblack");
      if (duration > 0.0f && state.wait) {
        arm_wait(r.wait, duration, ctx.world_present);
        r.return_value = true;
        r.decision = "armed";
        return r;
      }
      r.decision = "applied";
      return r;
    }
    if (has_fade_object) hooks.record("fade_object_update");
    hooks.record("fade_start_black");
    if (!has_fade_object) hooks.record("notify_owner");
    if (duration <= 0.0f) {
      hooks.record("immediate_fade");
      r.decision = "immediate";
      return r;
    }
    if (state.wait) {
      arm_wait(r.wait, duration, ctx.world_present);
      r.return_value = true;
      r.decision = "armed";
      return r;
    }
    r.decision = "applied";
    return r;
  }

  if (h == "StartMainGame") {
    if (!ctx.context_present || !ctx.main_game_subsystem_present) {
      r.decision = "subsystem_missing";
      return r;
    }
    hooks.record("start_main_game");
    r.decision = "issued";
    return r;
  }

  if (h == "StartSearchMode") {
    if (!ctx.context_present || !ctx.search_subsystem_present) {
      r.decision = "subsystem_missing";
      return r;
    }
    hooks.record("start_search_mode");
    r.decision = "issued";
    return r;
  }

  r.decision = "unknown_handler";
  return r;
}

BcsEvalResult eval_bcs_handler(std::string_view short_name,
                               const BcsCommandState& state,
                               const BcsHostContext& ctx,
                               BcsHostHooks& hooks) {
  const BcsHandlerSpec* spec = find_bcs_handler(short_name);
  if (spec == nullptr) {
    BcsEvalResult r;
    r.decision = "unknown_handler";
    return r;
  }
  return eval_bcs_handler(*spec, state, ctx, hooks);
}

}  // namespace dg::story::recovered

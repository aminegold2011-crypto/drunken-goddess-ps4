# Boot and Title Screen Flow — Recovered from the Original Shipping Build (p03)

Status: **recovered static/runtime model, schema-validated and replay-tested**.
Task: `p03` (owner agent-10, wave 5 real faithful port).

This document specifies the original Windows UE 5.8 shipping build's startup,
first-language-select, boot notice/logo video, title screen, and title-to-game
transition flow. Every state, transition, guard, timer, function and string is
backed by an address in `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, cooked
bytecode/layout/text/event-script data, or the live `p02` capture. Unproven
details are listed as explicit open items with a next probe; nothing is guessed.

## Artifacts

| Path | Bytes | SHA-256 | Role |
| --- | ---: | --- | --- |
| `analysis/gameplay/boot_flow_recovered.json` | 349453 | `41f359e316ae8fb7788b9ebf681c75268a630d17e4e08927bb8be75e70800d86` | Deterministic model (17 states, 38 transitions, 25 guards, 18 timers, 26 events, 57 native functions, 28 strings, 16 title handlers, 4 event scripts, 9 open items, 10 legacy corrections). |
| `schemas/gameplay/boot_flow_recovered.schema.json` | 30239 | `35078b0dacc1ec8616582dc9d5177ced2aeb1444b337367c002bb0a00a8b686d` | JSON Schema Draft 2020-12 for the model. |
| `tools/rev/p03_boot_flow_probe.py` | 24360 | `a67cf6dbde6e3afc60bb13415b0ae141460d4a4d2887a7326aeabfc5e89d8c4a` | Deterministic PE probe (stdlib only) that verifies exe identity and records functions/strings/immediates/call and lea sites. |
| `analysis/rev/p03_exe_probe.json` | 63029 | `bef49c69f455108d1e7e40dcca8c595c8e88c6f098eab7164a7585c61da5b17d` | Committed probe output: 41 functions, 21 strings, 5 immediate checks, 211 call sites, 36 `lea` references. |
| `analysis/rev/p03_p48_facts.json` | 47022 | `3c004b39a1a40da36df7d7a7600dc0fd2103bae7a55fa823c868f7b4b03cb0b7` | Compact derived copy of the p48 boot dossier/evidence (43 functions, 18 strings, 3 CDO defaults, Boot.umap graph, 16 WB_Title handlers, 5 open questions) so p03 builds and verifies offline. |
| `tools/rev/p03_boot_flow_model.py` | 236494 | `63a32d1dd153c46b45eb2ce415713dba7d9a51e8e2c158a564d039cba223a46b` | Deterministic builder, builtin JSON-schema subset validator, optional `jsonschema` validator, semantic checker. |
| `tools/rev/p03_boot_flow_sim.py` | 22341 | `c83f4ec7184e017aee405032a6c3a6fdf87570899c46c6a654d6d81750370e30` | Deterministic state-machine simulator and fixture checker. |
| `tests/gameplay/test_boot_flow_recovered.py` | 24737 | `a122d42234f4607177c99915690a89d5b9c3c9a13ddca1d1c1e397375f1292f9` | 30 unittest cases covering determinism, schema, semantics, helpers, negatives and trace replay. |
| `tests/traces/p03_boot_flow/*.json` | 28 files | — | Hand-authored trace fixtures (`dgps4.gameplay.boot-flow-trace/1`), one per covered path. |

Original executable identity (never committed): `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`, entry RVA `0x67cb628`. The exe lives only at
`C:\dgps4-cache\original\...` in the fleet cache.

## Reproduce and verify

Run from the repository root (Python 3.12, `-X utf8`):

```powershell
python -X utf8 tools\rev\p03_boot_flow_probe.py --check          # needs original exe
python -X utf8 tools\rev\p03_boot_flow_model.py --write          # regenerate model
python -X utf8 tools\rev\p03_boot_flow_model.py --check --jsonschema
python -X utf8 tools\rev\p03_boot_flow_sim.py --check
python -X utf8 tools\rev\p03_boot_flow_sim.py --trace tests\traces\p03_boot_flow\01_first_run_en_natural_end.json
python -X utf8 tests\gameplay\test_boot_flow_recovered.py -v
```

The model and simulator are offline-reproducible: they read only committed
evidence (`analysis/rev/p03_exe_probe.json`, `analysis/rev/p03_p48_facts.json`,
`analysis/gameplay/boot_b18_evidence.json`, `analysis/gameplay/event_scripts_decoded.json`,
cooked layout/text JSON under `analysis/ui/layouts/...` and
`analysis/gameplay/extracted/text/...`, `data/config/boot_config.json`). The live
PE probe check in the unittest is skipped automatically when the exe is absent.

## Recovered flow at a glance

```text
engine_preinit
  -> boot_beginplay            Boot.umap ExecuteUbergraph_Boot @1229 -> ShouldPlayBootFlow(self)
       | true                                    | false
       v                                           v
  language_select                             title_wait_delay  <-------------------+
    | immediate_finish (NeedsFirstLanguageSelect false)  |                           |
    | language_decided / timeout (open p48_o4)           |                           |
    +------------------> boot_notice_logo                |                           |
                           | natural_end / skip / autoadvance / null_player         |
                           +---------------------------+                           |
                                                       v                           |
                                                  title_wait_delay --0.2 s--> title_menu
                                                                                 |  |
   title_difficulty_select <-- new_game (no save) / confirm NewGame --------------+  |
        | difficulty_selected                                                        |
        v                                                                           |
   title_transition_newgame --CS_Title_NewGame--> LV_Sandbox_MainGame (From=NewGame?)

   title_confirm_dialogs (NewGame/DeleteSaveData/Exit/ChallengeNewGame)
   title_choice_dialog (ChallengeChoice: 1 continue, 2 overwrite-confirm)
   title_settings_menu / title_credits_dialog (return edges open p03_o1)
   title_transition_continue --CS_Title_Continue--> LV_Sandbox_MainGame (From=Continue?)
   title_transition_challenge --CS_Title_Continue/challenge path--> LV_Sandbox_MainGame (options open)
   title_transition_exit --CS_Title_Exit--> quit_game (QuitGame @2306)
```

Observed live order in `p02` (first launch, `-nosplash`, 960x540 WARP) matches the
static order exactly:

| Time (ms) | Observable | Recovered state | Evidence |
| ---: | --- | --- | --- |
| 482 | session start | `engine_preinit` | p02 trace seq 1/2 |
| 1410 | window found, title `"PUKEY GODDESS SHOT TRICK  "` (2 trailing spaces) | `engine_preinit` | p02 trace seq 4 (`p03_o3` conflict with report narrative `"Drunken Goddess Reflux"`) |
| 32399 | black first frame (WARP startup) | boot map pending | p02 seq 8 `shots/001_probe_01.png` |
| 96823 | language select: 15 buttons + Confirm | `language_select` | p02 seq 16 `shots/002_probe_02.png` |
| 136524, 138695 | ENTER x2 | `language_select` -> confirm | p02 seq 20, 24 |
| 143010 | Alliance Arts splash with Skip | `boot_notice_logo` | p02 seq 28 `shots/003_after_lang_confirm.png` |
| 183758 | "A Request from Hell's Bar" notice artwork + Skip | `boot_notice_logo` | p02 seq 35 `shots/004_after_splash_wait.png` |
| 190364 | Drunken Goddess Reflux logo + Skip | `boot_notice_logo` | p02 seq 42 `shots/005_after_splash_wait2.png` |
| 240554 | Title menu, Ver.1.0.2, Continue/Delete disabled | `title_menu` | p02 seq 49 `shots/006_video_05.png` |
| 314767+ | Title still displayed; first click; capture lasts to 3,864,333 ms | `title_menu` | p02 seq 74 and seq 1292 termination |

Launch args in p02: `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`.
Because `-nosplash` was passed, the Windows engine platform splash is unobserved
(`p03_o2`).

## 1. Engine pre-init and platform splash

`engine_preinit` records only the documented engine startup ordering from
`analysis/gameplay/boot_sequence.json` (configs, RHI, `FPlatformSplash::Show`,
Slate, MoviePlayer, PostInitRHI, fonts, first PreLoadScreen) before the first map.
The Windows splash is separate from `WB_Boot`; b15 labels
`FPlatformSplash::Show` at file offset `0x75534b0` and CVar
`WindowsApplication.ShowSplash` / `-nosplash`. p03 did not disassemble
`FPlatformSplash`, and p02 passed `-nosplash`, so no visual/timing claim is made
(`p03_o2`). State confidence is `inferred`.

Transition `t_engine_to_boot_map` (`engine_boot_done`) loads
`/Game/Bacchus/Maps/Boot.Boot` (`DefaultEngine.ini`, `boot_config.json#maps.boot_map`).

## 2. Boot map BeginPlay and `ShouldPlayBootFlow` gate

Evidence:
`Boot.umap` `ExecuteUbergraph_Boot` (kismet summary in `analysis/rev/p03_p48_facts.json#boot_umap_graph`),
`bootflow_should_thunk` `0x144cd22d0` -> `bootflow_should_impl` `0x144e481b0` ->
`bootflow_gate` `0x144e47d70`, plus `bootflow_has_played_thunk` `0x144ccf540`.

`ExecuteUbergraph_Boot` entry `@1229` calls `ShouldPlayBootFlow(self)`; `@1250`
branches:

- **true** -> `@575` `ShowFirstLanguageSelectIfNeeded(self, WB_LanguageSelect_C, 10000)`,
  binds `OnFinished -> @560`, then `@713 Activate()`.
- **false** -> `@1269` `CallLocalVirtual Show Title()` (straight to
  `title_wait_delay`).

### `ShouldPlayBootFlow` pseudocode (confirmed code; token values open `p48_o1`)

```c
// 0x144e481b0: resolve subsystem
world = GetWorldFromContextObject(GEngine /* global 0x1489a1348 */, ctx, 1 /* 0x14304a500 */);
if (!world) return false;
inst = *(void**)((char*)world + 0x228);
cls  = BCS_BootFlowSubsystem::StaticClass();            // 0x144cc4200
sub  = FindSubsystem(inst + 0x100, cls);                // 0x142f072e0
if (!sub) return false;
return BootFlowGate(sub, world);                        // tail-jump 0x144e47d70

// 0x144e47d70
opts = *(FString*)(*(char**)((char*)ctx + 0x1a8) + 0x2a8); // +0x2b0
from = ExtractQueryOption(opts, L"From");                  // 0x142892fb0, key 0x146964608
if (from != null && stricmp(from, L"Menu") == 0) return false;  // 0x14793dac8, 0x1411a8eb0
dev  = GetDefault<UBCS_DeveloperSettings_UserSettings>();  // 0x144cec630
tok  = FNameToString(*(FName*)(*(char**)((char*)dev + 0x118) + 0x270)); // 0x1413126a0
saved = sub->SavedToken;                                   // FString at sub+0x38 (+0x40 capacity)
token_match = (stricmp(saved, tok) == 0);                  // 0x1411a8eb0
if (sub->PlayedFlag /* byte +0x48 */ == 0 || token_match) {
    sub->PlayedFlag = 1;
    return true;
}
return false;
```

Key points:

- `HasPlayedBootFlow` (`0x144ccf540`) simply returns byte `[sub+0x48]`. It does
  **not** read a save file; the gate performs no save I/O in this path.
- `From=Menu` is matched case-insensitively and bypasses language select and the
  boot notice entirely, without setting `[+0x48]`.
- On a fresh process `[+0x48] == 0` so the first launch always takes the true
  branch. Replay after `[+0x48]` is set depends on the saved token FString
  (`sub+0x38/+0x40`) matching the developer-settings FName
  (`[[CDO+0x118]+0x270]`); the token name/persistence is open (`p48_o1`; adjacent
  string candidate `SkipBootFlow` at `0x147869dd0`).
- p02 observed the true branch on a fresh capture (`p02` language select at
  96.8 s); the false branch is confirmed statically only.

## 3. First-language selection (`language_select`)

### Boot.umap async call

`@575 ShowFirstLanguageSelectIfNeeded(self, WB_LanguageSelect_C, 10000)` is
implemented by `langselect_show_thunk` `0x144cd2360` -> `langselect_show_impl`
`0x144e47c60`: spawns `UBCS_AsyncAction_FirstLanguageSelect` (class accessor
`0x144cc65a0`, size `0x70`; disambiguated in the model as
`p48_async_langselect_class` because the widget class accessor `0x144d05fa0` has
`langselect_class`), stores context at `+0x40`, class/arg at `+0x58`, timeout
`10000` at `+0x68`, calls virtual `+0x2b0` (Activate) and returns the object.
`OnFinished` is bound to `@560` which calls `@939 Start Boot Flow @1355`.

### `NeedsFirstLanguageSelect` (verified disassembly, corrected semantics)

Function `settings_needs_lang` `0x144dc0750` (thunk `0x144d35a80`):

```asm
; 0x144dc0750  (54 bytes)
push rbx
sub  rsp, 0x20
mov  rbx, rcx
call 0x1412842c0                 ; get settings object
mov  rcx, rax
lea  rdx, [rip+0x2b7a458]        ; 0x14793abc0 = UTF-16 "NoLanguageSelect"
call 0x1412d38c0                 ; read bool config key
test al, al
je   0x144dc0779
xor  al, al                      ; NoLanguageSelect == true -> false
ret
0x144dc0779:
cmp  dword ptr [rbx+0x70], 1
setle al                         ; return ([settings+0x70] <= 1)
ret
```

**Critical finding (corrects the earlier p48 summary):** `[settings+0x70]` is the
FString `Num` (length including the NUL terminator) of the saved-language FString
at `settings+0x68`, not an installed-language count.

- `settings_apply_lang_entry` `0x144dc1920` at `0x144dc1987` does
  `lea rcx,[rsi+0x68]; mov rdx,rdi; call 0x14115f950` (`FString::operator=`)
  and returns true on success. It is called by `SetLanguageByIndex`
  (`settings_set_lang` `0x144dc1ef0`) after persisting the language.
- `settings_delete_lang` `0x144dbd7d0` at `0x144dbd7d6` does
  `add rcx,0x68; xor edx,edx; call 0x141178ab0` (FString reset) before removing
  `SystemData` entries with `0x14287c260` / `0x14287b720`.
- `settings_save_lang` `0x144dc19c0` at `0x144dc19c6` does
  `cmp dword ptr [rcx+0x70], 1; jg return` — it returns immediately when a saved
  language is already present; otherwise it reads
  `UBCS_DeveloperSettings_UserSettings+0x118`, gets the saved-culture candidate
  via `0x144dbf460`, resolves a language index via `0x144db3c30`, and calls
  `0x144dc1920` to persist and assign the entry string to `+0x68`.

Therefore:

```c
bool NeedsFirstLanguageSelect(settings) {
    if (ReadConfigBool(GetSettingsObject(), L"NoLanguageSelect")) return false;
    return settings->SavedLanguageFString.Num /* dword [settings+0x70] */ <= 1;
}
```

| `NoLanguageSelect` | saved-language FString at `+0x68` | `Num [+0x70]` | `NeedsFirstLanguageSelect` | Result |
| --- | --- | ---: | --- | --- |
| true | unset (`null`) | 0 | false | immediate finish, no widget |
| true | `"en"` | 3 | false | immediate finish, no widget |
| false | unset (`null`) | 0 | true | show `WB_LanguageSelect` |
| false | `""` | 1 | true | show `WB_LanguageSelect` |
| false | `"en"` | 3 | false | immediate finish, no widget |

### Activate and decision (0x144e477b0)

`langselect_activate` (virtual `+0x2b0`) calls `settings_get` `0x144dbdc30` and
`NeedsFirstLanguageSelect` `0x144dc0750`.

- **false**: jump `0x144e479b6`; when the widget pointer at async `+0x60` is null,
  `0x144e479f7` calls `langselect_complete` `0x144e47a10` (clears timer via
  `0x144c98020`, tail-calls virtual `+0x2b8` completion broadcast). No
  `WB_LanguageSelect` is created. The `OnFinished -> Boot.umap @560 -> Start Boot
  Flow @1355` edge is supported by the p48 node summary and bytecode binding, but
  the exact multicast dispatch chain is not fully lifted (`p48_o5`), so
  `t_lang_bypass_immediate` is labelled `inferred`.
- **true**: validates the widget class with `langselect_validate_class`
  `0x144e47750` against `BCS_LanguageSelectWidget::StaticClass` `0x144d05fa0`,
  calls `CreateWidget` `0x143dc77f0`, binds the decision delegate through
  `AddDelegateToMulticast` `0x144c9b3c0`, and calls `SetWidgetTimeout`
  `0x143dc4f40` with the stored `10000` ms. If timeout setup fails it calls
  `langselect_unbind` `0x144e47b50`. Otherwise it waits for the decision.

`HandleLanguageDecided` (`langselect_decided_thunk` `0x144ccf200` -> impl
`0x144e47a70`): guard `byte[async+0x6c] == 0`; calls `langselect_unbind`
`0x144e47b50` (removes FName `HandleLanguageDecided` `0x14793dab0` from
`source+0x560`, calls virtual `[source+0x2c0]`, clears `+0x60`), releases `+0x50`,
clears timer handle `+0x30` via `0x144c98020`, sets `+0x6c = 1`, and tail-calls
virtual `+0x2b8`.

`CommitLanguage` (`langselect_commit` `0x144e49730`): reads
`BCS_DeveloperSettings_UserSettings` `0x144cec630`, `settings_get` `0x144dbdc30`,
and the selected index at `[widget+0x5b0]` (checked at `0x144e49762`), then calls
`SetLanguageByIndex` (`0x144dc1ef0`), which applies culture
(`0x14297b170`), updates developer settings, and calls `settings_apply_lang_entry`
`0x144dc1920` (persisting and assigning saved-language FString `+0x68`).

`WB_LanguageSelect` layout (`analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_LanguageSelect.json`):
16 exports, 7 widgets (all reachable), 6 slots, 1 text (`SYS_05BTN_SET_051`
"Confirm"), 4 asset refs, class hierarchy
`WB_LanguageSelect_C -> BCS_LanguageSelectWidget -> BCS_MenuRootWidget -> UINavWidget -> UserWidget -> Widget -> Visual -> Object`,
15 language buttons using `WB_Setting_ChoiceButtonLang_C` (observed in p02
shot 002). The widget's own bytecode is absent from the p48 kismet dump
(`p48_o5`).

**Timeout (`p48_o4`)**: `SetWidgetTimeout` `0x143dc4f40` fires after `10000` ms
with `guards [async+0x6c] == 0` (no decision yet). The completion path runs
virtual `+0x2b8` -> `OnFinished` -> Start Boot Flow, but which language is
auto-selected is unresolved. The model marks `t_lang_timeout` as `open`; the
simulator sets `culture = null`, `boot_logo_variant = null`, adds open flag
`p48_o4_timeout_auto_language_unresolved`, and records `t_lang_timeout` in
`open_transitions_taken`.

`t_lang_decided` is `confirmed` (native decision/commit functions, layout
defaults, and p02 ENTER x2 -> boot logo observed). `t_lang_bypass_immediate` is
`inferred` (p48 node summary + verified complete call; broadcast chain `p48_o5`).
`t_lang_timeout` is `open` (`p48_o4`, `p48_o5`).

## 4. Boot notice and localized logo video (`boot_notice_logo`)

### Boot.umap Start Boot Flow @1355

`SetActorTickEnabled(false)`; `GetPlayerController(0)->bShowMouseCursor = true`;
`Create WB_Boot_C`; bind `OnFinishFadeOut -> Show Title`; `AddToPlayerScreen(10000)`;
at `@484` if `IsValid(WB_Boot)` -> `@523 RequestStart()`.

### WB_Boot RequestStart and movie setup

WB_Boot `RequestStart @787` drives the Fam media player loop; `@73` closes the
Fam player; `@120` calls
`OpenSourceLatent(MediaPlayer, GetLocalizedLogoMovie(), Tracks {0,-1,-1,-1,-1,-1,0}, TrackSelection=1, SeekTimeType=1, PlayOnOpen=0, Loop=0)`,
then `BeginLogoMovie` (`bootnotice_begin_thunk` `0x144ccd5a0` -> impl
`0x144e48530`).

`BeginLogoMovie` `0x144e48530` pseudocode (confirmed):

```c
if (this->EntryLatch /* byte +0x37c */ != 0) return;  // entry latch
this->EntryLatch = 1;
this->MediaPlayer = player;                            // +0x360
this->AutoAdvance = ReadConfigBool(GetSettingsObject(), L"BootNoticeAutoAdvance"); // +0x379, string 0x14793db58
BindDelegate(player + 0x30, FName "HandleLogoMovieEndReached" /* 0x14793dad8 */, 0x144c97f10);
CallVirtual(this, +0x2c8); CallVirtual(result, +0xd40);
this->SkipButton /* +0x330 if present */->SetSkipAvailable(true);  // 0x144e5bca0
if (this->AutoAdvance && this->FinishGuard /* byte +0x37d */ == 0) {
    UnbindDelegate(player + 0x30, ...);
    ClosePlayer(player);                                // 0x143c25730
    SkipButton->SetSkipAvailable(false);
    DispatchFinish(this, 1);                            // 0x144ccc4c0(this, 1)
}
if (player == null) { if (+0x37d == 0) { +0x37d = 1; DispatchFinish(this, 0); } }
```

`HandleLogoMovieEndReached` thunk `0x144ccf220` -> `0x144e48af0`: `r8 = "End"`
(`0x1469d5f00`), `dl = 0`, tail `0x144e48770`.
Skip handler `0x144e48b80`: if `[+0x37c] != 0`, `r8 = "Skip"` (`0x146962c60`),
`dl = 1`, tail `0x144e48770`; otherwise return.

Common finish `0x144e48770`: if `[+0x37d] == 0`, set `+0x37d = 1`; unbind
`HandleLogoMovieEndReached` from `player+0x30`; if `dl != 0` close player
(`0x143c25730`); `SetSkipAvailable(false)` on SkipButton; dispatch
`0x144ccc4c0(this, dl)` (UFUNCTION dispatch by dynamic FName lookup `0x1414ca620`
+ vtable `+0x250`). The `r8` `"End"`/`"Skip"` string is never read by
`0x144e48770`. `WB_Boot OnLogoMovieFinished @904 -> @607 OnFinishFadeOut -> Boot
@1729 Show Title`.

### Timings and CDO defaults

`UBCS_BootNoticeWidget` CDO constructor `0x144cc9220` writes:

| Property | Offset | Value | Raw imm | Instruction |
| --- | --- | ---: | --- | --- |
| `HoldTime` | `+0x338` | 5.0 s | `0x40a00000` | `0x144cc9244` |
| `FadeInEndTime` | `+0x33c` | 0.5 s | `0x3f000000` | `0x144cc92b1` |
| `MinInputTime` | `+0x340` | 0.5 s | `0x3f000000` | `0x144cc92bb` |

`WB_Boot` layout (`analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_Boot.json`):
44 exports, 10 widgets, 9 slots, 2 texts (`SYS_ATTENTION_010` "A Request from
Hell's Bar", `SYS_ATTENTION_020` alcohol notice), 1 animation `Start_INST`
(range `0..330001` ticks, Exclusive end, display rate `20/1`), 8 asset refs, 0
issues. `Start_INST` keys at ticks 0 / 30000 / 300000 / 330000 with
`ticks_per_second=60000` give 0 / 0.5 / 5.0 / 5.5 s: **0.5 s fade-in, 4.5 s hold,
0.5 s fade-out, 5.5 s total**. `FadeInEndTime` and `MinInputTime` match 0.5 s,
but `HoldTime = 5.0 s` is 0.5 s longer than the 4.5 s animation hold; whether it
counts from fade-in end or beginning is open (`p48_o2`).

`boot_config.json` prior host timings `0.25/0.75/0.1/0.05 s` and timeout `5.0 s`
are synthetic (`timing_status`), not recovered defaults. `boot_config.json`
`notice_auto_advance: true` is also a prior host projection contradicted by p02
(three logo video frames with Skip were observed); the live run behaved as
`false`, while the UserSettings default remains open (`p03_o4`).

### Localized logo video selection (`GetLocalizedLogoMovie` 0x144e488c0)

Ordered rules (confirmed disassembly, ignore-case `StartsWith` mode 1):

1. culture starts with `ja` (count 2, `0x144e48953`) -> `LogoMovieJP`
   (`+0x348`) = asset `T_PRERENDER_OP_JP`.
2. culture starts with `zh-Hans` (count 7, `0x144e4897d`) OR
   `stricmp(culture,"zh-CN")==0` (`0x144e489ba`) OR `stricmp(culture,"zh-SG")==0`
   (`0x144e489d8`) -> `LogoMovieSC` (`+0x358`) = `T_PRERENDER_OP_SC`.
3. otherwise, including `zh-Hant`, or null result -> `LogoMovieEN` (`+0x350` at
   `0x144e489ed`) = `T_PRERENDER_OP_EN`.

Fam clip: `T_FAM_STANDBY_A_TYPEC_07` (`FamMediaSource` default; 1.0 s clip from
`boot_config.json#notice_timeline.fam_clip_seconds`, not re-probed by p03).
Strings: `ja` `0x14719cfd4`, `zh-Hans` `0x14793aac0`, `zh-CN` `0x14793db88`,
`zh-SG` `0x14793db98`.

### Boot notice edges

- `t_notice_natural_end`: End (`dl=0`), player kept open in common finish; then
  WB_Boot `@73` closes it after `OnLogoMovieFinished`. `confirmed`, open
  `p48_o2`.
- `t_notice_skip`: Skip (`dl=1`), player closed by common finish. `confirmed`,
  open `p48_o2`.
- `t_notice_autoadvance`: `BootNoticeAutoAdvance == true && [+0x37d] == 0`,
  immediate dispatch `(this, 1)` in `BeginLogoMovie`. `confirmed` code path;
  default open `p48_o2`/`p03_o4`; p02 shows the branch was not taken.
- `t_notice_null_player`: null MediaPlayer path dispatches `(this, 0)` once.
  `inferred`; not observed in p02; covered by no fixture (explicitly excluded in
  the transition-coverage test).

## 5. Show Title delay (`title_wait_delay`)

`Boot.umap ExecuteUbergraph_Boot` normal ShowTitle chain (confirmed bytecode,
corroborated by p02 and p40):

`@1729 Delay(0.2 s)` -> `@15 RemoveFromParent(WB_Boot)`; `Create(WB_Title_C)`;
`AddToPlayerScreen(0)`; `@193` bind events; `@216 LoadAsset(LV_Sandbox_MainGame)`;
`@1114 OnLoaded PrintString("Loaded MainGame Level")`.

The offset-sorted bytecode also contains `@379 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, '')`
and DevelopmentBuild `@1285 r.SetRes 1920x1080f` (surrounded by
`@1319/@1659/@1694/@1724/@1222`). p02 shows `WB_Title` still displayed at
+240.6 s and for minutes afterwards; p40 independently concluded the normal
ShowTitle path is `LoadAsset @216`. The exact latent/DevelopmentBuild guard
chaining is open (`p48_o3`); `t_title_show` is `confirmed` with open `p48_o3`.

WB_Title animations (layout `analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Title.json`,
231 exports, 29 widgets, 28 slots, 17 text keys, 3 animations, 11 asset refs):

| Animation | Range (ticks) | Derived (60000 tps) | Call sites |
| --- | --- | ---: | --- |
| `FadeInV2_INST` | `0..72001` | 1.2000167 s | Construct reports 1.0 s call @7348; Continue/Exit/Challenge/NewGame report 1.5 s calls |
| `FadeOut_INST` | `0..180001` | 3.0000167 s | `WB_Common_Frame.Play FadeOut` on transition paths |
| `BlackIn_INST` | `0..60001` | 1.0000167 s | on Black widget; no call site identified in p48 summary |

How the reported 1.0 s/1.5 s call durations map to the 1.2 s intrinsic range is
not disassembled (`p48_o3`); `timer_cs_exit_fadeout` (script FadeOut 3.0 s) is a
separate EventScript command.

## 6. Title menu (`title_menu`)

`WB_Title_C : BCS_MenuRootWidget`, `UINavWidget` hierarchy. Layout text and
defaults verified from `WB_Title.json`; the 17 text keys resolve across
`DA_LocalizeTextData_UI` (buttons: `SYS_05BTN_TTL_000` New Game,
`SYS_05BTN_TTL_010` Continue, `SYS_05BTN_TTL_020` Settings, `SYS_05BTN_TTL_030`
Quit Game, `SYS_05BTN_TTL_040` Discord, `SYS_05BTN_TTL_050` X (Twitter),
`SYS_05BTN_TTL_061` CREDITS, `SYS_05BTN_TTL_063` streaming guidelines,
`SYS_05BTN_TTL_070` Delete Save Data, `SYS_05BTN_TTL_071` delete confirm,
`SYS_05BTN_TTL_080` overwrite save (with carry-over note), `SYS_05BTN_TTL_081`
overwrite save, `SYS_05BTN_TTL_090` quit confirm, `SYS_05BTN_TTL_005` "99
Showdowns in Hell", `SYS_05BTN_MNU_030` "NEW") and `DA_LocalizeTextData_System`
(`SYS_VERSION_000` "Ver.1.0.2", `SYS_VERSION_DEMO_000` "DEMO",
`SYS_COPYRIGHT` "©Alliance Arts Inc."). Earlier drafts claimed the version/copyright
keys were absent from the UI table; they are present in the **System** table and
the model now checks them there.

### PreConstruct (ubergraph offset 7726 -> 6959)

- `@7149 Version.SetText(IsDemoBuild ? SYS_VERSION_DEMO_000 : SYS_VERSION_000)`.
- `@7238 BranchByGameEdition`: edition 0 -> `@337`; edition 1 -> `@175`
  (`Overlay_Issue` + `Box_StreamGuide` visible, explicit Discord/Credits
  navigation); other -> pop-flow.
- `@628 OpenSourceLatent(MediaPlayer, T_PRERENDER_TITLE, Tracks {0,-1,-1,-1,-1,-1,0}, TrackSelection=1, SeekTimeType=1, PlayOnOpen=1, Loop=1)`
  (looping title prerender).

### Construct (7348)

`FadeInV2 1.0 s` (`Finished_3392 -> @8184`); `@7541 DoesSaveDataExist ->
@7583 Button_Continue.SetIsEnabled`; `@7628 GetGameInstanceSubsystem(BCS_AudioSubsystem)`;
`@7658 SetBGM(0, bgm010)`; `@7711 RefreshChallengeButton()`. p02 first run shows
`Ver.1.0.2`, New Game enabled, Continue and Delete Save Data disabled, Settings
and Quit Game present (matching no-save state), consistent with `DoesSaveDataExist() == false`.

### Title logo switcher (`WB_Title_Logo`)

Layout (`analysis/ui/layouts/widgets/Bacchus/Art/UI/Logo/WB_Title_Logo.json`):
4 widgets, `WidgetSwitcher_20` children:

| Index | Widget | Asset |
| ---: | --- | --- |
| 0 | `LogoEn` | `BACCHUS_logo_mihon_EN` |
| 1 | `LogoJp` | `BACCHUS_logo_mihon_JP_fix` |
| 2 | `Logozn` | `BACCHUS_logo_A_RGB_SC_20260416` |

Update Image rule (kismet, case-insensitive equality): `NotEqual_StriStri(culture,'en')`
-> 0; `'ja'` -> 1; `'zh-Hans'` -> 2; default -> 0. `zh-Hant` intentionally maps
to 0 (EN logo). Note the difference from boot video: `zh-CN` and `zh-SG` get the
SC **boot video** via stricmp aliases, but the title switcher requires exact
`zh-Hans` so those aliases get title index 0.

Full 15-language matrix (`logo_selection.language_matrix`, checked in semantic
tests): `en` EN/0; `ja` JP/1; `zh-Hans` SC/2; `zh-Hant` EN/0; `ko`, `ru`, `fr`,
`de`, `es-ES`, `es-419`, `it`, `pt-BR`, `pl`, `tr`, `th` EN/0. Config
`logo_variant_for_language` agrees with the recovered rule for all 15 languages.

### Title handlers (16 entries, p48 kismet)

| # | Handler | Ubergraph offset | Action / transitions |
| ---: | --- | ---: | --- |
| 0 | `Button_NewGame` | 6681 | `@2342 DoesSaveDataExist`: true -> `@2428 OpenConfirmDialog(WB_Setting_Confirm_C, SYS_05BTN_TTL_080, 'NewGame', 120)`; false -> `@2475 OpenDifficultySelect(WB_DifficultySelect_C, 120)`. `t_title_newgame_nosave`, `t_title_newgame_hassave`. |
| 1 | `Button_NewGame_1` (Delete Save Data) | 6912 | `OpenConfirmDialog(..., SYS_05BTN_TTL_071, 'DeleteSaveData', 120)`. `t_title_delete_save`. Disabled without save per p02. |
| 2 | `Button_Continue` | 6686 | `@3938 PrepareNormalContinueFromTitle`; false -> pop-flow (`t_title_continue_blocked`); true -> `@4020 SetMenuInputLocked(true)`, `FadeInV2 1.5 s`, `bStartNewGame=false`, `OpenDoor`, `StopAllBGM(3f)`, `FadeOut`, `RunScriptAsync(CS_Title_Continue)`; `OnCompleted @2101 -> @2120 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=Continue?')` (`t_title_continue`, `t_continue_load`). |
| 3 | `Button_Challenge` | 8271 | `MarkChallengeSeen`; `DoesChallengeSaveExist`: false -> lock, `bStartNewGame=false`, `StartChallengeFromTitle` (`t_title_challenge_nosave`, inferred chaining); true -> `OpenChoiceDialog(WB_ChoiseSimple_C, [GetChallengeContinueLabel(), SYS_05BTN_TTL_000], 'ChallengeChoice', 120)` (`t_title_challenge_choice`). |
| 4 | `Button_Setting` | 6691 | `@6024 OpenSettingMenu(GetOwningPlayer(), false)`; `@6106 RunSettingMenuScript(self, CS_Title_Settings)`. `t_title_setting`. |
| 5 | `Button_Exit` | 6696 | `OpenConfirmDialog(..., SYS_05BTN_TTL_090, 'Exit', 120)`. Confirmed Exit -> `@8144 Start Quit -> @8179 -> @7747`: lock, `FadeInV2 1.5 s`, `StopAllBGM(3f)`, `FadeOut`, `RunScriptAsync(CS_Title_Exit)`; `OnCompleted @2287 -> @2306 QuitGame(self, NoObject, 0, false)`. `t_title_exit`, `t_confirm_exit`, `t_exit_quit`. |
| 6 | `Button_Credits` | 8276 | `OpenCreditsDialog(WB_Credits_C, 120)`. `t_title_credits`. |
| 7 | `Button_QQ` | 6809 | `LaunchURL('https://x.com/pukeygoddess')`. `t_title_link_qq`. |
| 8 | `Button_Discord` | 6743 | `LaunchURL('https://alliance-arts.co.jp/redirect/whoyou_discord/ ')` (verbatim trailing space in bytecode). `t_title_link_discord`. |
| 9 | `Button_X` | 6848 | `LaunchURL('https://steamcommunity.com/app/4150720/discussions/')`. `t_title_link_x`. |
| 10 | `Button_StreamGuide` | 8716 | `LaunchURL('https://alliance-arts.co.jp/news-detail/2793/')`. `t_title_link_streamguide`. |
| 11 | `OnDifficultySelected` | 8185 | `StartNewGameWithDifficulty(Difficulty)` -> `Start New Game`; lock; `PlayManagedSE(DoorBell)`; `AsyncSaveData`; `bStartNewGame=true`; `FadeInV2 1.5 s`; `OpenDoor`; `FadeOut`; `RunScriptAsync(CS_Title_NewGame)`; `OnCompleted @1916 -> @1935 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=NewGame?')`. `t_difficulty_selected`, `t_newgame_load`. |
| 12 | `OnConfirmDialogResult` | 7926 | `!bConfirmed` -> return (`t_confirm_cancelled`). Confirmed: `'ChallengeNewGame'` -> `@7992 StartChallengeNewGame -> @8301 -> @4901` (`t_confirm_challenge_newgame`, inferred chaining); `'NewGame'` -> `@8063 OpenDifficultySelect(WB_DifficultySelect_C, 120)` (`t_confirm_newgame`); `'Exit'` -> Start Quit (`t_confirm_exit`); any other request (DeleteSaveData) -> `@2501 DeleteSavedLanguage()` (`settings_delete_lang` `0x144dbd7d0`), `@2563 Clear SaveData()` (refreshes Continue button + `RefreshChallengeButton`), `@2607 PlayManagedSE(ClickButton_Important, 'None')` (`t_confirm_delete_save`, inferred order `p48_o3`). |
| 13 | `OnChoiceDialogResult` | 8429 | `'ChallengeChoice'` else return (`t_choice_dismissed`). `ChoiceIndex==1` -> `StartChallengeContinue`, `PlayManagedSE(DoorBell)`, lock, `bStartNewGame=false`, `PrepareChallengeContinueFromTitle`; false -> unlock; true -> `FadeInV2 1.5 s`, `OpenDoor`, `RunScriptAsync(CS_Title_Continue)`, `OnCompleted @3719 -> @3768 GetChallengeStartMapOptions -> @3818 OpenLevelBySoftObjectPtr(..., options)` (`t_choice_continue_challenge`, inferred chaining `p48_o3`). `ChoiceIndex==2` -> `MakeLiteralText(SYS_05BTN_TTL_081)` -> `OpenConfirmDialog(WB_Setting_Confirm_C, text, 'ChallengeNewGame', 120)` (`t_choice_newgame`). |
| 14 | `Construct` | 7348 | See above; maps to `t_title_show`. |
| 15 | `PreConstruct` | 7726 | See above; maps to `t_title_show`. |

All `Open*Dialog` calls pass literal `120`; whether that is seconds, frames or
ticks is unconfirmed (`p03_o1`). Return/dismiss edges after sub-dialogs
(`title_difficulty_select`, `title_confirm_dialogs`, `title_choice_dialog`,
`title_settings_menu`, `title_credits_dialog`) are not present in the p48
WB_Title handler summary and are intentionally omitted rather than invented
(`p03_o1`). Confirmed dialog result callbacks are modelled because they are
explicitly in handler #12/#13.

### Title transition event scripts (decoded from `analysis/gameplay/event_scripts_decoded.json`)

| Script | Execution order (verified properties) | OnCompleted |
| --- | --- | --- |
| `CS_Title_NewGame` | `Comment`; `Dialogue` `SYS_NEWGAME_000` ("Abandon all despair, ye who enter here."), `Auto=true` | `@1916 -> @1935 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=NewGame?')` |
| `CS_Title_Continue` | `Comment`; `Comment`; `SetBGMVolume(Volume=0.3, Duration=0.3)`; `PlaySE("/Game/Bacchus/Audio/ME/me001.me001")`; `Random` with 3 `Weight` candidates -> `Dialogue` `SYS_CONTINUE_000` / `SYS_CONTINUE_010` / `SYS_CONTINUE_020` (`Auto=true`) | `@2101 -> @2120 OpenLevelBySoftObjectPtr(..., 'From=Continue?')`; challenge path `@3719 -> @3768 GetChallengeStartMapOptions -> @3818 OpenLevelBySoftObjectPtr(..., options)` |
| `CS_Title_Exit` | `Comment`; `Comment`; `SetBGMVolume(Volume=0.0, Duration=0.3)`; `PlaySE("/Game/Bacchus/Audio/ME/me007.me007")`; `FadeOut(Duration=3.0, Wait=false)`; `Random` with 3 candidates -> `Dialogue` `SYS_EXIT_000` / `SYS_EXIT_010` / `SYS_EXIT_020`; `Wait(Seconds=1.25)` | `@2287 -> @2306 QuitGame(self, NoObject, 0, false)` |
| `CS_Title_Settings` | `Comment`; `Random` with 4 candidates -> `Dialogue` `SYS_SETTINGS_000` / `_010` / `_020` / `_030`; `Wait(Seconds=0.5)`; `Dialogue_1` (empty properties) | Setting menu lifecycle owned elsewhere; closing edge open `p03_o1` |

The EventScript decoder resolves nested `Commands`/`Candidates` and property
references through 1-based `package_index` into `exports`; every Dialogue `Text`
resolves to `{table: "DA_LocalizeTextData_System", key: ...}` in the model.

### Title input gating (kismet)

`BP_PlayerController_Boot`:
- `OnRootWidgetAdded @306`: `bShowMouseCursor=true`, `SetIgnoreLookInput(true)`,
  `SetIgnoreMoveInput(true)`, `SetInputMode_GameAndUIEx(self, ActiveWidget, 1, true, false)`.
- `OnRootWidgetRemoved @420`: cursor off, ignore flags off, `SetInputMode_GameOnly(self, false)`.
- `IA_ToggleDebugMenu @10 -> BCS_ImGuiEditorSubsystem::ToggleDebugMenu`.

`Boot.umap Start Boot Flow @1355` sets cursor true and actor tick false. Title
transitions call `SetMenuInputLocked(true)` before fade/script;
`PrepareChallengeContinueFromTitle` false calls `SetMenuInputLocked(false)`.
`BCS_BootNoticeWidget` Skip binding/availability (`0x144e48c80` init,
`0x144e5bca0`) is confirmed, but `0x144e48290` input gating and `MinInputTime`
consumption are open (`p48_o2`).

## State table (17)

| State | Phase | Owner | Confidence | Summary / key evidence |
| --- | --- | --- | --- | --- |
| `engine_preinit` | engine | FEngineLoop / FPlatformSplash | inferred | Engine ordering before first map; platform splash separate (`p03_o2`). |
| `boot_beginplay` | boot | Boot.umap `@1229` + `BCS_BootFlowSubsystem::ShouldPlayBootFlow` | confirmed | Gate on `From=Menu`, `[+0x48]`, token FString vs dev FName (`0x144e481b0`, `0x144e47d70`). |
| `language_select` | boot | `UBCS_AsyncAction_FirstLanguageSelect` `0x144cc65a0` + `WB_LanguageSelect_C` | confirmed | `ShowFirstLanguageSelectIfNeeded(WB_LanguageSelect_C, 10000)` `0x144e47c60`; `NeedsFirstLanguageSelect` `0x144dc0750`; `Activate` `0x144e477b0`; wait/decide/timeout. |
| `boot_notice_logo` | boot | `WB_Boot_C : BCS_BootNoticeWidget` | confirmed | Fam clip, localized logo movie, notice/skip, `0x144e48530`/`0x144e48770`. |
| `title_wait_delay` | boot | Boot.umap ShowTitle `@1729/@15/@193/@216/@1114` | confirmed | 0.2 s delay, remove WB_Boot, create WB_Title, `LoadAsset` MainGame (`p48_o3` latent/dev open). |
| `title_menu` | title | `WB_Title_C : BCS_MenuRootWidget` | confirmed | PreConstruct/Construct + 11 button handlers + 4 URLs; p02 Title shot. |
| `title_difficulty_select` | title_dialog | `WB_DifficultySelect_C` modal | confirmed | `OpenDifficultySelect(..., 120)`; `OnDifficultySelected @8185` (`p03_o1` returns). |
| `title_confirm_dialogs` | title_dialog | `WB_Setting_Confirm_C` modal | confirmed | Request IDs `NewGame`, `DeleteSaveData`, `Exit`, `ChallengeNewGame` (`@7926`). |
| `title_choice_dialog` | title_dialog | `WB_ChoiseSimple_C` modal | confirmed | `ChallengeChoice` with continue/new labels (`@8429`). |
| `title_settings_menu` | title_dialog | `WB_Setting_Menu` | confirmed | `OpenSettingMenu` `@6024` + `RunSettingMenuScript(CS_Title_Settings)` `@6106` (`p03_o1` return). |
| `title_credits_dialog` | title_dialog | `WB_Credits_C` modal | confirmed | `OpenCreditsDialog(WB_Credits_C, 120)` `@8276` (`p03_o1` return). |
| `title_transition_newgame` | title_transition | WB_Title new-game blocks | confirmed | `StartNewGameWithDifficulty` -> `CS_Title_NewGame` -> `From=NewGame?`. |
| `title_transition_continue` | title_transition | WB_Title Continue blocks | confirmed | `PrepareNormalContinueFromTitle` -> `CS_Title_Continue` -> `From=Continue?`. |
| `title_transition_challenge` | title_transition | WB_Title challenge blocks | inferred | No-save start, choice continue, confirm overwrite; `GetChallengeStartMapOptions` unresolved (`p48_o3`). |
| `title_transition_exit` | title_transition | WB_Title Start Quit blocks | confirmed | `CS_Title_Exit` -> `QuitGame(self, NoObject, 0, false)`. |
| `quit_game` | terminal | `QuitGame` | confirmed | `@2306`; p02 termination is harness exit, not Quit Game. |
| `main_game_level` | terminal | `LV_Sandbox_MainGame` | confirmed | NewGame/Continue options literal; challenge options open; gameplay owned by other tasks. |

## Transition table (38)

Confidence and open items match the JSON. All transitions are reachable from
`engine_preinit`; every non-terminal state's `exits` equals its outgoing
transition IDs (checked in `semantic_checks`). 37 of 38 transitions are exercised
by trace fixtures; the only exception is `t_notice_null_player` (null MediaPlayer
edge, inferred/untested by design).

| ID | From -> To | Event | Guard | Conf. | Key action / address | Open |
| --- | --- | --- | --- | --- | --- | --- |
| `t_engine_to_boot_map` | engine_preinit -> boot_beginplay | `engine_boot_done` | — | confirmed | Load `Boot.umap`; `ReceiveBeginPlay -> ExecuteUbergraph_Boot(1229)` | `p03_o2` |
| `t_boot_begin_gate_true` | boot_beginplay -> language_select | `gate_true` | `g_should_play_boot_flow` | confirmed | `@575 ShowFirstLanguageSelectIfNeeded(..., 10000)`, bind `OnFinished @560`, `@713 Activate()` | `p48_o1` |
| `t_boot_begin_gate_false` | boot_beginplay -> title_wait_delay | `gate_false` | `g_should_play_boot_flow` false | confirmed | `@1269 Show Title()` | `p48_o1` |
| `t_lang_bypass_immediate` | language_select -> boot_notice_logo | `immediate_finish` | `NeedsFirstLanguageSelect()==false` | inferred | `langselect_activate` -> `langselect_complete` `0x144e47a10` -> `@560` -> `@939 Start Boot Flow @1355` | `p48_o5`, `p03_o4` |
| `t_lang_decided` | language_select -> boot_notice_logo | `language_decided` | `[async+0x6c]==0` | confirmed | `0x144e47a70` unbind/timer/`+0x6c=1`; `CommitLanguage 0x144e49730` -> `0x144dc1ef0` | `p48_o5` |
| `t_lang_timeout` | language_select -> boot_notice_logo | `timeout` | `[async+0x6c]==0` | open | `0x143dc4f40` 10000 ms; auto-decided language unresolved | `p48_o4`, `p48_o5` |
| `t_notice_natural_end` | boot_notice_logo -> title_wait_delay | `natural_end` | `[+0x37d]==0` | confirmed | `0x144e48af0` (`dl=0`) -> `0x144e48770`; WB_Boot `@904 -> @607 -> Show Title @1729` | `p48_o2` |
| `t_notice_skip` | boot_notice_logo -> title_wait_delay | `skip` | `[+0x37c]!=0 && [+0x37d]==0` | confirmed | `0x144e48b80` (`dl=1`) -> `0x144e48770` closes player `0x143c25730` | `p48_o2` |
| `t_notice_autoadvance` | boot_notice_logo -> title_wait_delay | `autoadvance` | `BootNoticeAutoAdvance && [+0x37d]==0` | confirmed | `0x144e48530` immediate dispatch `(this,1)` | `p48_o2`, `p03_o4` |
| `t_notice_null_player` | boot_notice_logo -> title_wait_delay | `null_player` | player==null && `[+0x37d]==0` | inferred | `0x144e48530` dispatch `(this,0)` once | `p48_o2` |
| `t_title_show` | title_wait_delay -> title_menu | `title_show` | — | confirmed | `@1729 Delay(0.2)` -> `@15` remove WB_Boot, create WB_Title, `@216 LoadAsset`; WB_Title Construct | `p48_o3` |
| `t_title_newgame_nosave` | title_menu -> title_difficulty_select | `new_game` | `!DoesSaveDataExist()` | confirmed | `@2342` false -> `@2475 OpenDifficultySelect(...,120)` | `p03_o1` |
| `t_title_newgame_hassave` | title_menu -> title_confirm_dialogs | `new_game` | `DoesSaveDataExist()` | confirmed | `@2428 OpenConfirmDialog(..., 'NewGame', 120)` | `p03_o1` |
| `t_title_delete_save` | title_menu -> title_confirm_dialogs | `delete_save` | save present | confirmed | `@6912 OpenConfirmDialog(..., 'DeleteSaveData', 120)` | `p03_o1` |
| `t_title_continue_blocked` | title_menu -> title_menu | `continue` | `!PrepareNormalContinueFromTitle()` | inferred | `@3938` false -> pop-flow return | `p48_o3` |
| `t_title_continue` | title_menu -> title_transition_continue | `continue` | `DoesSaveDataExist && PrepareNormalContinueFromTitle` | confirmed | lock, `FadeInV2 1.5`, OpenDoor, StopAllBGM, FadeOut, `CS_Title_Continue` | `p48_o3` |
| `t_title_challenge_nosave` | title_menu -> title_transition_challenge | `challenge` | `!DoesChallengeSaveExist()` | inferred | `@4901` lock, `bStartNewGame=false`, `StartChallengeFromTitle` | `p48_o3` |
| `t_title_challenge_choice` | title_menu -> title_choice_dialog | `challenge` | `DoesChallengeSaveExist()` | confirmed | `@4695 OpenChoiceDialog(WB_ChoiseSimple_C, [...], 'ChallengeChoice', 120)` | `p03_o1` |
| `t_title_setting` | title_menu -> title_settings_menu | `setting` | — | confirmed | `@6024 OpenSettingMenu`; `@6106 CS_Title_Settings` | `p03_o1` |
| `t_title_exit` | title_menu -> title_confirm_dialogs | `exit` | — | confirmed | `@6696 OpenConfirmDialog(..., 'Exit', 120)` | `p03_o1` |
| `t_title_credits` | title_menu -> title_credits_dialog | `credits` | — | confirmed | `@8276 OpenCreditsDialog(WB_Credits_C, 120)` | `p03_o1` |
| `t_title_link_qq` | title_menu -> title_menu | `link_qq` | — | confirmed | `@6809 LaunchURL('https://x.com/pukeygoddess')` | — |
| `t_title_link_discord` | title_menu -> title_menu | `link_discord` | — | confirmed | `@6743 LaunchURL('https://alliance-arts.co.jp/redirect/whoyou_discord/ ')` (trailing space) | — |
| `t_title_link_x` | title_menu -> title_menu | `link_x` | — | confirmed | `@6848 LaunchURL('https://steamcommunity.com/app/4150720/discussions/')` | — |
| `t_title_link_streamguide` | title_menu -> title_menu | `link_streamguide` | — | confirmed | `@8716 LaunchURL('https://alliance-arts.co.jp/news-detail/2793/')` | — |
| `t_confirm_cancelled` | title_confirm_dialogs -> title_menu | `confirm_result` | `!bConfirmed` | confirmed | `@7926` return | — |
| `t_confirm_newgame` | title_confirm_dialogs -> title_difficulty_select | `confirm_result` | `bConfirmed && RequestId=='NewGame'` | confirmed | `@8063 OpenDifficultySelect(...,120)` | `p03_o1` |
| `t_confirm_exit` | title_confirm_dialogs -> title_transition_exit | `confirm_result` | `bConfirmed && RequestId=='Exit'` | confirmed | `@8144 Start Quit -> @8179 -> @7747` | — |
| `t_confirm_challenge_newgame` | title_confirm_dialogs -> title_transition_challenge | `confirm_result` | `bConfirmed && RequestId=='ChallengeNewGame'` | inferred | `@7992 StartChallengeNewGame -> @8301 -> @4901` | `p48_o3` |
| `t_confirm_delete_save` | title_confirm_dialogs -> title_menu | `confirm_result` | `bConfirmed && RequestId not in {NewGame,Exit,ChallengeNewGame}` | inferred | `@2501 DeleteSavedLanguage()`; `@2563 Clear SaveData()`; `@2607 PlayManagedSE(ClickButton_Important)` | `p48_o3` |
| `t_choice_continue_challenge` | title_choice_dialog -> title_transition_challenge | `choice_result` | `RequestId=='ChallengeChoice' && ChoiceIndex==1` | inferred | `@8529 StartChallengeContinue`; `PrepareChallengeContinueFromTitle`; `FadeInV2 1.5`; OpenDoor; `CS_Title_Continue`; `GetChallengeStartMapOptions` | `p48_o3` |
| `t_choice_newgame` | title_choice_dialog -> title_confirm_dialogs | `choice_result` | `RequestId=='ChallengeChoice' && ChoiceIndex==2` | confirmed | `@8588 MakeLiteralText(SYS_05BTN_TTL_081)` -> `@8669 OpenConfirmDialog(..., 'ChallengeNewGame', 120)` | `p03_o1` |
| `t_choice_dismissed` | title_choice_dialog -> title_menu | `choice_result` | `RequestId!='ChallengeChoice'` | confirmed | `@8429` return | — |
| `t_difficulty_selected` | title_difficulty_select -> title_transition_newgame | `difficulty_selected` | — | confirmed | `@8185 StartNewGameWithDifficulty`; `Start New Game`; `AsyncSaveData`; `CS_Title_NewGame` | `p48_o3` |
| `t_newgame_load` | title_transition_newgame -> main_game_level | `script_completed` | — | confirmed | `@1916 -> @1935 OpenLevelBySoftObjectPtr(..., 'From=NewGame?')` | — |
| `t_continue_load` | title_transition_continue -> main_game_level | `script_completed` | — | confirmed | `@2101 -> @2120 OpenLevelBySoftObjectPtr(..., 'From=Continue?')` | — |
| `t_challenge_load` | title_transition_challenge -> main_game_level | `script_completed` | — | inferred | `@3719 -> @3768 GetChallengeStartMapOptions -> @3818 OpenLevelBySoftObjectPtr(..., options)` | `p48_o3` |
| `t_exit_quit` | title_transition_exit -> quit_game | `script_completed` | — | confirmed | `@2287 -> @2306 QuitGame(self, NoObject, 0, false)` | — |

## Guard table (25)

| ID | Expression | Kind | Confidence | Open items |
| --- | --- | --- | --- | --- |
| `g_should_play_boot_flow` | `UBCS_BootFlowSubsystem::ShouldPlayBootFlow(self) == true` | boolean_call | confirmed | `p48_o1` |
| `g_boot_flow_from_menu` | `stricmp(ExtractOption(WorldStartupOptions,'From'),'Menu')==0 -> gate false` | string_compare_ignore_case | confirmed | — |
| `g_boot_flow_token_match` | `stricmp(saved_token([subsys+0x38]/[+0x40]), FName::ToString([[GetDefault<UBCS_DeveloperSettings_UserSettings>+0x118]+0x270]))==0` | string_compare_ignore_case | confirmed_code_value_open | `p48_o1` |
| `g_boot_flow_first_play` | `byte[subsys+0x48] == 0` | byte_flag | confirmed | `p48_o1` |
| `g_has_played_boot_flow_flag` | `bool HasPlayedBootFlow() == byte[subsys+0x48]` | byte_flag | confirmed | `p48_o1` |
| `g_needs_first_language_select` | `NoLanguageSelect==true -> false; else saved_language_num [settings+0x70] <= 1` (FString at `+0x68` empty) | boolean_call | confirmed | `p03_o4` |
| `g_no_language_select_config` | `bool NoLanguageSelect == true -> NeedsFirstLanguageSelect() false` | config_bool | confirmed_code_default_open | `p03_o4` |
| `g_langselect_decided_guard` | `byte[async+0x6c] == 0` | byte_flag | confirmed | `p48_o4` |
| `g_boot_notice_auto_advance` | `BootNoticeAutoAdvance==true && byte[this+0x37d]==0` | config_bool | confirmed_code_default_open_p02_observed_false | `p48_o2`, `p03_o4` |
| `g_notice_entry_latch` | `byte[this+0x37c]==0` entry; skip requires `!=0` | byte_flag | confirmed | `p48_o2` |
| `g_notice_finish_once` | `byte[this+0x37d]==0`, set to 1 by finish | byte_flag | confirmed | `p48_o2` |
| `g_logo_rule_ja` | `culture.StartsWith('ja', ignore-case, count=2) -> LogoMovieJP [+0x348]` | culture_prefix | confirmed | — |
| `g_logo_rule_sc` | `StartsWith('zh-Hans', ignore-case, count=7) \|\| stricmp('zh-CN')==0 \|\| stricmp('zh-SG')==0 -> LogoMovieSC [+0x358]` | culture_prefix | confirmed | — |
| `g_logo_rule_en_fallback` | otherwise or null -> `LogoMovieEN [+0x350]` | culture_fallback | confirmed | — |
| `g_save_data_exists` | `BCS_PlayerProgressSubsystem::DoesSaveDataExist()` | boolean_call | confirmed | `p03_o4` |
| `g_challenge_save_exists` | `DoesChallengeSaveExist()` | boolean_call | confirmed | `p48_o3` |
| `g_continue_allowed` | `BCS_PlayerProgressSubsystem::PrepareNormalContinueFromTitle()` | boolean_call | confirmed | `p48_o3` |
| `g_confirm_confirmed` | `bConfirmed == true` (false returns immediately) | callback_bool | confirmed | — |
| `g_request_id_newgame` | `RequestId == 'NewGame'` | string_equality | confirmed | — |
| `g_request_id_exit` | `RequestId == 'Exit'` | string_equality | confirmed | — |
| `g_request_id_challenge_newgame` | `RequestId == 'ChallengeNewGame'` | string_equality | confirmed | `p48_o3` |
| `g_request_id_delete_or_other` | `RequestId not in {'NewGame','Exit','ChallengeNewGame'}` | string_dispatch_else | confirmed_dispatch_order_open | `p48_o3` |
| `g_choice_request_id_match` | `RequestId == 'ChallengeChoice'` | string_equality | confirmed | — |
| `g_choice_index_1` | `ChoiceIndex == 1` (continue challenge) | int_equality | confirmed | `p48_o3` |
| `g_choice_index_2` | `ChoiceIndex == 2` (ChallengeNewGame confirm) | int_equality | confirmed | `p03_o1` |

## Timer table (18)

| ID | Owner / source | Value | Status / notes | Open |
| --- | --- | --- | --- | --- |
| `timer_language_select_timeout` | `UBCS_AsyncAction_FirstLanguageSelect`; Boot `@575` passes `10000`; stored at `+0x68` by `0x144e47c60`; `SetWidgetTimeout 0x143dc4f40`; handle `+0x30` cleared by `0x144c98020` | 10000 ms (10.0 s) | value confirmed, auto-decided language/callback open | `p48_o4`, `p48_o5` |
| `timer_notice_hold` | CDO `HoldTime` `+0x338`, `0x144cc9244`, raw `0x40a00000` | 5.0 s | semantics vs 4.5 s animation hold open | `p48_o2` |
| `timer_notice_fade_in_end` | CDO `FadeInEndTime` `+0x33c`, `0x144cc92b1`, raw `0x3f000000` | 0.5 s | confirmed | `p48_o2` |
| `timer_notice_min_input` | CDO `MinInputTime` `+0x340`, `0x144cc92bb`, raw `0x3f000000` | 0.5 s | confirmed | `p48_o2` |
| `timer_start_animation` | WB_Boot `Start_INST` export 41, range `0..330001`, display `20/1` | 5.5 s total: show 0.5 / hold 4.5 / fade-out 0.5 (keys 0/30000/300000/330000 @ 60000 tps) | layout confirmed | `p48_o2` |
| `timer_fam_clip` | `T_FAM_STANDBY_A_TYPEC_07` via `boot_config.json` | 1.0 s | prior config value, raw clip not re-probed | `p48_o2` |
| `timer_title_show_delay` | Boot `@1729 Delay` | 0.2 s | confirmed | `p48_o3` |
| `timer_title_construct_fadein_call` | WB_Title Construct `@7348` | reported 1.0 s call; `FadeInV2_INST` intrinsic 1.2000167 s | call confirmed, rate mapping open | `p48_o3` |
| `timer_title_anim_fadeinv2` | WB_Title `FadeInV2_INST`, range `0..72001` | 1.2000167 s | layout confirmed; call sites report 1.5 s (transitions) or 1.0 s (Construct) | `p48_o3` |
| `timer_title_anim_fadeout` | WB_Title `FadeOut_INST`, range `0..180001` | 3.0000167 s | layout confirmed | `p48_o3` |
| `timer_title_anim_blackin` | WB_Title `BlackIn_INST`, range `0..60001` | 1.0000167 s | layout confirmed, no call site identified | — |
| `timer_dialog_timeout` | WB_Title `Open*Dialog` literal `120` | 120 (unit unconfirmed) | call confirmed | `p03_o1` |
| `timer_cs_settings_wait` | `CS_Title_Settings` `Wait` | 0.5 s | confirmed | — |
| `timer_title_transition_fadein_call` | WB_Title Continue/Exit/Challenge/NewGame blocks | reported 1.5 s call | call confirmed, mapping open | `p48_o3` |
| `timer_cs_continue_bgm_fade` | `CS_Title_Continue` `SetBGMVolume` | 0.3 s (volume 0.3 -> 0.3) | confirmed | — |
| `timer_cs_exit_bgm_fade` | `CS_Title_Exit` `SetBGMVolume` | 0.3 s (volume 0.0, duration 0.3) | confirmed | — |
| `timer_cs_exit_fadeout` | `CS_Title_Exit` `FadeOut` | 3.0 s, `Wait=false` | confirmed | — |
| `timer_cs_exit_wait` | `CS_Title_Exit` `Wait` | 1.25 s | confirmed | — |

## Native functions and strings

The model contains 57 native functions with addresses, sizes (probe functions),
p48 IDs, and summaries:

- **27 overlap** (`p03_probe+p48`) with probe size and p48 instruction count;
- **14 probe-only** (`p03_probe_only`) from the deterministic PE probe;
- **16 p48-only** (`p48_only`) from the p48 dossier, including the async
  language-select class `0x144cc65a0` (`p48_async_langselect_class`), the
  settings thunks (`0x144d35a80`, `0x144d34b40`, `0x144d34990`, `0x144d36bc0`,
  `0x144d36600`, `0x144d347f0`), helper `stricmp 0x1411a8eb0`, `StartsWith
  0x14117b870`, query-option parser `0x142892fb0`, `FName::ToString 0x1413126a0`,
  and developer-settings CDO accessor `0x144cec630`.

ID disambiguation: the p03 probe's `langselect_class` is `0x144d05fa0`
(`BCS_LanguageSelectWidget` static class, used by ShowFirstLanguageSelectIfNeeded
and `langselect_validate_class`); p48's `langselect_class` is `0x144cc65a0`
(`UBCS_AsyncAction_FirstLanguageSelect` static class), canonical model ID
`p48_async_langselect_class`. Both are retained.

28 strings are recorded: 21 from the probe (UTF-16 literals and ASCII FNames such
as `From` `0x146964608`, `Menu` `0x14793dac8`, `NoLanguageSelect` `0x14793abc0`,
`BootNoticeAutoAdvance` `0x14793db58`, `HandleLogoMovieEndReached` `0x14793dad8`,
`HandleLanguageDecided` `0x14793dab0`, `SetLanguageByIndex` `0x14792a848`,
`DecideButton` `0x1478eee60`, `OnLanguageDecided` `0x1478eee20`,
`SystemData` `0x14793aa88`, `StartupMovies` `0x14716d4d8`, class names) plus 7 p48
strings (`BCS_AsyncAction_FirstLanguageSelect`, `BCS_DeveloperSettings_UserSettings`,
`HoldTime`, `FadeInEndTime`, `MinInputTime`, `ShouldPlayBootFlow`, candidate
`SkipBootFlow` `0x147869dd0`).

Probe immediate checks (5): `0x144cc9244` (`mov [rbx+0x338], 0x40a00000` 5.0f),
`0x144cc92b1` (`[rbx+0x33c], 0x3f000000` 0.5f), `0x144cc92bb`
(`[rbx+0x340], 0x3f000000` 0.5f), `0x144dc0779` (`cmp [rbx+0x70],1; setle al`,
recorded as `SavedCulture.Len() < 2`), and `0x144e49762`
(`mov ecx, [rbx+0x5b0]` selected language index). Probe scan produces 211 exact
call sites and 36 `lea` references; all evidence refs in the model are checked
for address/key existence by `semantic_checks`.

## Data assets and evidence summary

Layouts (from `analysis/ui/layouts/widgets/Bacchus/Art/UI/...`):

| Layout | Exports | Widgets | Slots | Texts | Animations | Asset refs | Issues | Hierarchy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `Boot/WB_Boot.json` | 44 | 10 | 9 | 2 | 1 (`Start_INST`) | 8 | 0 | `WB_Boot_C -> BCS_BootNoticeWidget -> UserWidget -> Widget -> Visual -> Object` |
| `Boot/WB_LanguageSelect.json` | 16 | 7 | 6 | 1 | 0 | 4 | 0 | `WB_LanguageSelect_C -> BCS_LanguageSelectWidget -> BCS_MenuRootWidget -> UINavWidget -> UserWidget ...` |
| `Title/WB_Title.json` | 231 | 29 | 28 | 17 | 3 (`FadeOut_INST`, `FadeInV2_INST`, `BlackIn_INST`) | 11 | 0 | `WB_Title_C -> BCS_MenuRootWidget -> UINavWidget -> UserWidget ...` |
| `Logo/WB_Title_Logo.json` | 13 | 4 | 3 | 0 | 0 | 3 | 0 | `WB_Title_Logo_C -> UserWidget ...` |

Localized text: `analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json`
(172 entries) and `DA_LocalizeTextData_System.json` (33 entries). All 15
languages present for referenced keys. `SYS_ATTENTION_010`/`_020` are the boot
notice title/body (`WB_Boot`), `SYS_05BTN_SET_051` is Confirm
(`WB_LanguageSelect`), and WB_Title uses the UI button keys plus
`SYS_VERSION_DEMO_000`/`SYS_COPYRIGHT` from System. `SYS_VERSION_000` =
`"Ver.1.0.2"` matches p02 Title screenshot. `SYS_WINDOW_TITLE_010` (`Drunken
Goddess Reflux` EN / `PUKEY GODDESS SHOT TRICK` JA) is recorded for the open
window-title issue (`p03_o3`).

`data/config/boot_config.json` maps are confirmed (`Boot.Boot`,
`LV_Sandbox_MainGame`); languages (15 with display keys `SYS_05BTN_LNG_000..140`);
prior synthetic timings and `notice_auto_advance=true` are explicitly retained
with notes/corrections, not used as recovered defaults.

## Corrections to prior b15/b18 and boot_config claims (10)

1. **`order_language_vs_notice_logo`**: prior b15/b18 implied boot notice/logo
   before language select. Recovered order is language select first (`Boot.umap
   @575 -> OnFinished @560 -> Start Boot Flow @1355`); p02 observed 96.8 s
   language select -> 143.0 s Alliance Arts splash -> 183.8 s notice -> 190.4 s
   logo -> 240.6 s Title.
2. **`boot_flow_gate`**: `HasPlayedBootFlow` is only runtime byte `[+0x48]`, not a
   loaded save flag; gate handles `From=Menu`, token compare, and no save I/O;
   token persistence open (`p48_o1`).
3. **`notice_timer_defaults`**: CDO writes HoldTime 5.0 / FadeInEndTime 0.5 /
   MinInputTime 0.5; Start_INST keys 0/0.5/5.0/5.5 s; prior host timings
   (0.25/0.75/0.1/0.05 s) synthetic; HoldTime-vs-4.5 s open (`p48_o2`).
4. **`logo_asset_selection`**: SC only for `zh-Hans` prefix or `zh-CN`/`zh-SG`
   aliases; `zh-Hant` explicitly falls back to EN; boot logo selected as MP4
   `T_PRERENDER_OP_*` via OpenSourceLatent after Fam clip
   `T_FAM_STANDBY_A_TYPEC_07`.
5. **`title_actions`**: 11 button handlers (not only New Game/Continue/Settings/
   Exit), including Delete Save Data, Challenge, Credits, and four URL links;
   `From=NewGame?` / `From=Continue?` travel options; Continue gated by
   `DoesSaveDataExist`.
6. **`splash`**: visible boot branding comes from `WB_Boot`, separate from the
   Windows engine splash (`FPlatformSplash::Show` `0x75534b0`, `-nosplash`);
   p02 screenshots show the Logo/Promotion video frames with Skip.
7. **`showtitle_latent_dev_blocks`**: normal ShowTitle is 0.2 s delay -> remove
   WB_Boot -> create/show WB_Title -> `LoadAsset @216`; `@379 OpenLevel` and
   `@1285 r.SetRes` belong to DevelopmentBuild/latent blocks (p02 Title persists
   at +240.6 s; p40 agrees); exact guard chaining open (`p48_o3`).
8. **`boot_config_timing_and_autoadvance`**: recovered values replace synthetic
   config timings; `BootNoticeAutoAdvance` code path exists but p02 observed it
   false (video + Skip shown); default open (`p03_o4`).
9. **`language_select_after_notice_order`**: re-confirmed corrected order via
   bytecode and p02 timeline.
10. **`window_title_observation_conflict`**: p02 trace window title is
    `"PUKEY GODDESS SHOT TRICK  "` while report narrative says `"Drunken Goddess
    Reflux"`; both recorded, override/restore code unproven (`p03_o3`).

## Open items and next probes

| ID | Question | Next probe |
| --- | --- | --- |
| `p48_o1` | Source/persistence of `BCS_BootFlowSubsystem [+0x38]/[+0x40]` saved token FString and what `[[UBCS_DeveloperSettings_UserSettings+0x118]+0x270]` FName names (`SkipBootFlow @0x147869dd0` candidate). | Find writes to `+0x38/+0x40` and CDO initializer of `BCS_DeveloperSettings_UserSettings` (`0x144db1f30` / `0x144cec630` class layout); xrefs to `0x147869dd0` via vtable/property registration. |
| `p48_o2` | Exact semantics of `BCS_BootNoticeWidget` flags `+0x379/+0x37a/+0x37b/+0x37c/+0x37d`, input gating `0x144e48290`, and how CDO `HoldTime=5.0` composes with `Start_INST` 4.5 s hold. | Decompile `0x144e48290`, `0x144e48c80` and wait/timeline consumers (`BCS_WaitDelayOrInputDelegate`) to map flags/timers. |
| `p48_o3` | Exact WB_Title/Boot ubergraph block chaining for CS scripts, `DeleteSaveData -> DeleteSavedLanguage -> ClearSaveData` (and AsyncSaveData interactions), and ShowTitle latent/DevelopmentBuild `@379`/`@1285` guards; `GetChallengeStartMapOptions` value. | Lift Boot/WB_Title ubergraph CFG with jump targets/push-pop continuation stack or run a live title capture using the p02/ueintrospect harness. |
| `p48_o4` | Exact auto-decided language on the 10 s language-select timeout. | Decompile async action virtual `+0x2b0/+0x2b8` and timer set at `+0x30` in `0x144e47c60`/`0x144e47a70`. |
| `p48_o5` | WB_LanguageSelect internal widget flow absent from kismet dump (5 packages with functions: Boot, WB_Boot, WB_Title, WB_Title_Logo, BP_PlayerController_Boot; no WB_LanguageSelect package). | Dump WB_LanguageSelect bytecode with `tools/rev/ui_kismet_dump` (extend package filter) and lift Construct/handlers/OnFinished dispatch. |
| `p03_o1_title_dialog_returns` | Closing/timeout transitions after WB_Setting_Menu, WB_Credits, WB_DifficultySelect, WB_Setting_Confirm, WB_ChoiseSimple; `Open*Dialog` literal `120` unit. | Dump kismet for those widgets and WB_Common_Frame; lift close/cancel callbacks and UINav timeout binding unit. |
| `p03_o2_engine_platform_splash_visual` | Windows engine splash (`FPlatformSplash::Show 0x75534b0`, `WindowsApplication.ShowSplash`, `-nosplash`) unobserved in p02 and not disassembled. | Launch shipping exe without `-nosplash` in interactive WARP session and capture first frames; locate implementation via p01 index. |
| `p03_o3_window_title_override` | p02 trace title `"PUKEY GODDESS SHOT TRICK  "` vs p02 report `"Drunken Goddess Reflux"`; override/restore helpers unproven (strings `BacchusBootWindowTitle @0x7554af0`, `BacchusBoot @0x7554b20`, `LastWindowTitle @0x7554a70/0x7939c68`, `SYS_WINDOW_TITLE_010 @0x7939be0`, `SystemData @0x7939c88`). | Xref these strings, decompile override/restore helpers, log `GetWindowText` through language select and title. |
| `p03_o4_user_settings_defaults` | Defaults for `NoLanguageSelect`, `BootNoticeAutoAdvance`, token FName, and `BCS_BootFlowSubsystem`/`BCS_GameUserSettings` CDO values. | Locate `UBCS_DeveloperSettings_UserSettings` CDO/ini defaults under `[/Script/Bacchus.BCS_DeveloperSettings_UserSettings]` in shipped ini/cooked config; xref token FName property. |

The simulator does not assume defaults for open UserSettings values; every trace
supplies them explicitly.

## Simulator and trace fixtures

Usage:

```powershell
python -X utf8 tools\rev\p03_boot_flow_sim.py --list
python -X utf8 tools\rev\p03_boot_flow_sim.py --check
python -X utf8 tools\rev\p03_boot_flow_sim.py --trace tests\traces\p03_boot_flow\13_language_timeout_open_p48_o4.json
```

Trace schema `dgps4.gameplay.boot-flow-trace/1` fields:

- `initial.world_options` (string, query-style e.g. `?From=Menu?`);
- `initial.boot_flow`: `played_flag` 0/1, `saved_token` string|null,
  `dev_token` string|null;
- `initial.settings`: `no_language_select` bool, `saved_culture` string|null
  (empty string or null means saved-language FString `Num <= 1`; non-empty means
  saved language present), `boot_notice_autoadvance` bool, `culture` string|null;
- `initial.save`: `data_exists`, `challenge_exists`, `continue_prepare_ok`,
  `challenge_continue_prepare_ok` booleans;
- `events`: list of `{event, ...payload}` (`language_decided` needs `index`
  0..14; `confirm_result` needs `confirmed`, `request_id`; `choice_result`
  needs `request_id`, `choice_index`; `difficulty_selected` needs `difficulty`);
- `expected.states`, `expected.transitions`, `expected.final` subset checked by
  `compare_expected`.

28 fixtures cover: first-run EN natural end (01), JA Skip (02), zh-Hans (03),
zh-CN/zh-SG alias bypass (04/05), zh-Hant fallback (06), `From=Menu`
case-insensitive gate bypass (07), played flag + token mismatch direct title
(08), token match replay (09), NoLanguageSelect bypass (10), saved-language
bypass (11), BootNoticeAutoAdvance (12), 10 s timeout open `p48_o4` (13),
New Game no-save -> difficulty -> `From=NewGame?` (14), Continue blocked no save
(15), Continue with save -> `From=Continue?` (16), New Game with save confirm
cancel (17) / confirm ok (18), delete save confirm (19), Exit confirm quit (20) /
cancel (21), Challenge no save (22), challenge save choice continue (23),
challenge choice new game confirm (24), other request dismissed (25), four title
links (26), Settings open (27), Credits open (28).

Negative/edge tests in `tests/gameplay/test_boot_flow_recovered.py` cover schema
rejection of malformed models, missing/invalid `saved_culture`, unknown events,
invalid language indices (15, -1, `True`), case-insensitive option extraction
and token matching, logo/logo-switcher matrices including alias differences,
timeout open flags and unresolved culture, and title URL literals (including the
Discord trailing space).

## Handoff

- Consumer runtime code should drive the boot/title flow from
  `analysis/gameplay/boot_flow_recovered.json` (or regenerate it with the
  builder) and use real assets/layouts/texts — no synthetic timing constants
  from the old clean-room prototype.
- Implemented static behavior is ready to port: gate logic (`From=Menu`, token
  compare, `[+0x48]`), language-select bypass/commit, localized logo selection
  with exact alias rules, boot notice natural-end/Skip/auto-advance, ShowTitle
  delay + `LoadAsset`, title UI + handlers + URLs, EventScript command order and
  texts, and map travel options (`From=NewGame?`, `From=Continue?`).
- Remaining recovery work is tracked in the 9 open items above (notably WB
  kismet for dialogs/language-select, timeout auto-language, token persistence,
  bootnotice flag semantics, and window title/platform splash).

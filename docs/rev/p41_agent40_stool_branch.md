# p41 agent-40 — Stool branch, missing `CS_EVENT_060_00`, RunScript graph, and native RunScript unresolved-target semantics

Task: `p41` (HELPER slice, agent 40, branch `agent-40/help-p41`).
Artifact: `analysis/rev/p41_agent40_stool_branch.json` (220,456 bytes, SHA-256 `3c6257d8351958229ce5fa2c3ec341ee71cae3d007a857242268506d6b1853e9`).
Deterministic probe: `tools/rev/p41_agent40_stool_probe.py` (stdlib only).

Everything below is from the shipping executable and cooked/decoded data, except items explicitly marked **peer-confirmed** or **hypothesis**. Reproduce with:

```powershell
python tools/rev/p41_agent40_stool_probe.py --check
# PASS: p41_agent40_stool_probe --check anchors=36 strings=9 runscript_edges=153 owners=42 targets=49 missing=1 loc_keys=11 loc_rows=165 languages=15 json_sha256=3c6257d8351958229ce5fa2c3ec341ee71cae3d007a857242268506d6b1853e9 bytes=220456
```

## 1. Inputs verified

| Input | Size | SHA-256 |
|---|---:|---|
| `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | 151,393,064 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| `analysis/gameplay/event_scripts_decoded.json` | 3,447,156 | `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c` |
| `analysis/gameplay/event_scripts.json` | 4,889,228 | `8ddfa40b39a76dd3b8d1e843cb7d64b1ec053c4fae9b189fd402b48ad3fbe69c` |
| `analysis/gameplay/classes.json` | 1,370,392 | `1eaae5b1b572f6af8754ac15df00aec944e850d3719b5c56dd2ac0bb40b21b36` |
| `analysis/metadata/engine.json` | 420,840 | `98f72c4cccccaaab086efebb144c86c05e60c3e3e839fede7b53101c70bf51d5` |
| `analysis/text/extracted/localization_long.json` | 3,227,363 | `e09b9e916dd294f51f03bacc1e77b2ab91aab87b4ef6708b16b8a659d73a846a` |
| `analysis/text/localization_map.json` | 937,486 | `dd8b441cf019c900e478a63c702e0d80e757e2d041b15323a996356225d90429` |

Decoded input: 126 assets, 6,547 exports, 0 failures. The shipping exe is PE64, image base `0x140000000`.

## 2. Exact stool branch tree (`CS_Serach_ConfirmFinishSearch`)

Original package and object name are **`CS_Serach_ConfirmFinishSearch`** (`Serach`, an original typo — do not normalize it when resolving the asset). Root export 50 `CBS_ScriptAsset`, 51 exports, execution order exports `[25, 26, 27, 28, 43]` = `CBS_Command_Comment_4..7` then `CBS_Command_If_0`. `package_index` in the decoded property references is 1-based (`export_index = package_index - 1`).

### 2.1 Outer IF (export 43 `CBS_Command_If_0`)

- Condition: export 11 `BCS_ChobiCondition_FamInRoom_0` (`BCS_ChobiCondition_FamInRoom`).
- **ThenCommands** (single command):
  - export 8 `BCS_ChobiCommand_ShowBlackBelt_0` — `Text = DA_LocalizeTextData_UI:SYS_BAR_FAMROOM_STOOL` ("Femme is resting in the back room.").
  - No seated sequence and no switch run on this branch.
- **ElseCommands** — 18 entries (10 non-comment commands + 8 comments), exact order:
  1. export 29 Comment_0
  2. export 1 `BCS_ChobiCommand_PlaySE_0` — `Sound = /Game/Bacchus/Audio/SE/SitDown.SitDown`
  3. export 0 `BCS_ChobiCommand_FadeOut_0` — `Duration = 0.2`
  4. export 30 Comment_1
  5. export 3 `BCS_ChobiCommand_PreloadClass_0` — `Class = /Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Start.GA_MainGameState_Start_C`
  6. export 5 `BCS_ChobiCommand_SetDepthOfField_0` — `Target = MainGameFam`, `Fstop = 0.8`, `Duration = 0.15`
  7. export 2 `BCS_ChobiCommand_PlaySearchFamAnim_0` — `Anim = /Game/Bacchus/Gameplay/Character/Fam/Anim/Idle/DA_FamAnim_Idle_A_02.DA_FamAnim_Idle_A_02`, `Wait = false`
  8. export 9 `BCS_ChobiCommand_ShowSearchFam_0`
  9. export 6 `BCS_ChobiCommand_SetPlayerLocation_0` — `Location = (x=0, y=0, z=95)`
  10. export 7 `BCS_ChobiCommand_SetPlayerRotation_0` — `Rotation = (pitch=0, yaw=-90, roll=0)`
  11. export 4 `BCS_ChobiCommand_SetCameraOffset_0` — `Location = (x=90, y=-60, z=10)`
  12–17. exports 31–35 Comment_2..6
  18. export 49 `CBS_Command_Switch_0`
  19. after the switch: export 36 Comment_7

### 2.2 Switch (export 49) — 5 cases in exact order (exports 20–24)

| Case | Export | Conditions (serialized order; export index) | Commands | `RunScript` target | Target cooked? |
|---:|---:|---|---|---|---|
| 0 | 20 `CBS_Command_Case_0` | `BCS_ChobiCondition_DemoBuild_0` (exp 10); `BCS_ChobiCondition_HasKey_0` exp 15 `KeyItemID=KEY_GOLD` | exp 37 Comment; exp 44 `CBS_Command_RunScript_0` | `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00` | **NO — absent** |
| 1 | 21 `CBS_Command_Case_1` | `BCS_ChobiCondition_HasKey_0` exp 16 `KeyItemID=KEY_SILVER`; `BCS_ChobiCondition_GameLevel_0` exp 12 (no serialized `Op`/`Value`) | exp 38 Comment; exp 45 `RunScript` | `/Game/Bacchus/EventScript/Event/EVENT_040/CS_EVENT_040_00` | yes |
| 2 | 22 `CBS_Command_Case_2` | `BCS_ChobiCondition_HasKey_0` exp 17 `KeyItemID=KEY_GOLD`; `BCS_ChobiCondition_GameLevel_0` exp 13 `Value=2` | exp 39–40 Comments; exp 46 `RunScript` | `/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00` | yes |
| 3 | 23 `CBS_Command_Case_3` | `BCS_ChobiCondition_GameLevel_0` exp 14 `Value=3`; `BCS_ChobiCondition_HasKey_0` exp 18 `KEY_SILVER`; `BCS_ChobiCondition_HasKey_1` exp 19 `KEY_GOLD` | exp 41 Comment; exp 47 `RunScript` | `/Game/Bacchus/EventScript/Event/EVENT_120/CS_EVENT_120_00` | yes |
| 4 | 24 `CBS_Command_Case_4` | none (default) | exp 42 Comment; exp 48 `RunScript` | `/Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal` | yes |

Case 0 is dead in shipping: the generic Case condition list is conjunctive (**peer-confirmed**: `docs/gameplay/search_mode.md` §8.5, agent-41/48/60 templates), and the `DemoBuild` predicate is a hard-coded false stub (§5.4). Its target package is also absent from the cooked game. This is not a case where `CS_EVENT_060_01` fills in for a missing `_00`.

## 3. Full `CBS_Command_RunScript` reference graph (126 decoded assets)

Counts independently recomputed by the probe from every decoded export:

- **153** `CBS_Command_RunScript` command exports across **42** owning scripts.
- **49** unique normalized target packages.
- **1 missing target**: `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`, referenced only by `CS_Serach_ConfirmFinishSearch` export 44 (case 0).
- All other normalized targets exist among the 126 decoded `CBS_ScriptAsset` packages. The missing `CS_EVENT_060_00` is the only unresolved `RunScript` target in the graph.
- `event_scripts.json` inventory (217 total entries; 126 kind `event_script`, `cbs_scriptasset_count=126`) has no asset entry for `CS_EVENT_060_00`; the path appears only in `CS_Serach_ConfirmFinishSearch` name/reference tables. `search_mode.json` `asset_reference_check` lists it as missing with `referenced_by=["script:CS_Serach_ConfirmFinishSearch"]` (the other listed missing package, `T_SRS_G_NoGradient`, is the already-resolved texture false positive outside this slice).

### 3.1 EVENT_060 / EVENT_070 nodes and edges

| Asset | Exports (root) | Inbound `RunScript` | Outbound `RunScript` |
|---|---:|---|---|
| `CS_EVENT_060_00` (`Event/EVENT_060`) | **absent** | intended from stool exp 44 (dead case) | n/a |
| `CS_EVENT_060_01` (`Event/EVENT_060`) | 33 (root 32) | **only** `CS_EVENT_070_00` exp 43 | none |
| `CS_EVENT_070_00` (`Event/EVENT_070`) | 53 (root 52) | **only** stool exp 46 (case 2) | exp 43 → `CS_EVENT_060_01`; exp 44 → `CS_Search_BarDrink` |
| `CS_EVENT_070_01` (`Event/EVENT_070`) | 16 (root 15) | **only** `/Game/Bacchus/EventScript/Battle/CS_Battle_Start` exp 36 | none |

`CS_EVENT_060_01` flow (19 non-comment nodes): `PlayFamAnim` → Dialogue `EVE_060_010` → `PlayFamAnim` → Dialogue `EVE_060_020` → Dialogue (no text key) → FadeOut 0.2 → `HideSubLevel` (`LV_Sandbox_SearchMode_Fam`) → `SetKeyItemDisplayHidden` → `SetCameraOffset (32,0,-16)` → `PlaySearchFamAnim DA_FamAnim_Drink_A_Key` → FadeIn 0.5 → Wait 3.8 → FadeOut 0.2 → `SetCameraOffset (90,-60,10)` → `PlayFamAnim` → `ShowSubLevel` → Wait 0.2 → FadeIn 0.5 → Dialogue `EVE_060_050`. No `RunScript` commands.

`CS_EVENT_070_00` flow: root Dialogue export 0 uses `EVE_060_000`; root `If BarDrinkUsed` selects `WaitChoice` (choices `SYS_05BTN_CHO_000`, `SYS_05BTN_CHO_010`) vs `WaitChoiceWithHelp` (adds `SYS_05BTN_CHO_020`, help `BarDrink` on the third); root `Switch` on `CBS_Condition_ResultIndex`: case exp 23 (default/result 0) starts with `RunScript` exp 43 → `CS_EVENT_060_01` then Dialogue `EVE_070_000`, etc.; case exp 24 (`Value=2`) handles the cancel/return path; case exp 25 (`Value=3`) runs `RunScript` exp 44 → `CS_Search_BarDrink`.

`CS_EVENT_070_01` flow: creates no `RunScript` outbound edges; its Dialogue export 1 uses `EVE_070_010`.

## 4. Localization keys

`EVE_060*`, `EVE_070*`, and `SYS_BAR_FAMROOM_STOOL`: **11 keys × 15 languages = 165 text rows** in `localization_long.json`. All 15 languages (`de,en,es,es-419,fr,it,ja,ko,pl,pt-BR,ru,th,tr,zh-Hans,zh-Hant`) are present for every key (full text in JSON).

| Key | English text | `localization_map` ref categories | Decoded script hit(s) |
|---|---|---|---|
| `EVE_060_000` | "Darling. Are you in the mood to keep going?\nOr perhaps something else is on your mind?" | Audio/Voice, EventScript | `CS_EVENT_070_00` exp 0 |
| `EVE_060_005` | "I want to play with Femme." | **none (`ref_count=0`)** | **none** |
| `EVE_060_010` | "Ahhh... That's my Darling.\nBut... Then... Yes!" | Audio/Voice, EventScript | `CS_EVENT_060_01` exp 0 |
| `EVE_060_020` | "You don't need a key like this, do you?" | Audio/Voice, EventScript | `CS_EVENT_060_01` exp 1 |
| `EVE_060_025` | "I want the key." | **none (`ref_count=0`)** | **none** |
| `EVE_060_030` | "Huh? That's wrong. Wrong, wrong, wrong.\nYou're meant to be in Hell with me forever, Darling." | Audio/Voice only | none |
| `EVE_060_040` | "I'm not letting you leave here alive." | Audio/Voice only | none |
| `EVE_060_050` | "Hehe. Haha. Ahahahaha.\nYour key... I went and swallowed it." | Audio/Voice, EventScript | `CS_EVENT_060_01` exp 3 |
| `EVE_070_000` | "Darling. Darling. Darling. Darling. Darling!\nI'll make you happy. I'll save you. So..." | Audio/Voice, EventScript | `CS_EVENT_070_00` exp 1 |
| `EVE_070_010` | "Let's be happy together in a Hell all our own." | Audio/Voice, EventScript | `CS_EVENT_070_01` exp 1 |
| `SYS_BAR_FAMROOM_STOOL` | "Femme is resting in the back room." | EventScript only | `CS_Serach_ConfirmFinishSearch` exp 8 |

**Finding (confirmed):** four `EVE_060` keys have no decoded EventScript reference: `EVE_060_005` and `EVE_060_025` have zero map refs; `EVE_060_030` and `EVE_060_040` have Audio/Voice refs only. **Hypothesis (explicitly unproven):** those four strings may have belonged to the missing `CS_EVENT_060_00` dialogue/choices (the wording resembles two choices and two dialogue lines), but no cooked script proves their placement. Keep all keys and 15-language rows; do not fabricate their usage.

## 5. Native `CBS_Command_RunScript` unresolved-target semantics

### 5.1 Class, vtable and entry

- Reflection (`classes.json` + raw exe checks): `CBS_Command_RunScript` module `/Script/ChobiScript`, registration function `0x14447c820` (prologue bytes verified `4c8bdc4883ec7884c90f85a300000048`), class record file offset `0x755f330`, class slot `0x148ad2100`.
- Vtable `0x147564408`, class-name UTF-16 string at `0x1475646e8` = `CBS_Command_RunScript`.
  - Slot 84 @ `0x1475646a8` → `0x14448eb60` (`Execute` / guard, verified qword).
  - Slot 90 @ `0x1475646d8` → `0x14448eae0` debug label: formats UTF-16 `RunScript %s` (`0x14756c2f0`) from the script path.
- `BCS_Settings` has `MaxNestedScriptDepth = 8` (`event_scripts_decoded` context; `analysis/metadata/engine.json` `configs/default_game_ini/chobi_script_settings`).

### 5.2 Failure checks in `0x14448eb60` (all return `false`)

1. **Missing target asset (the `CS_EVENT_060_00` path).** `0x14448eb94` calls `0x144484390(&this->Script@+0x80, this, CBS_ScriptAsset)`. When the asset package cannot be resolved, `0x14448eb9c` tests `rax` and `0x14448eb9f` jumps (`je 0x14448ef9b`) to the failure block. It references UTF-16 `"the script asset could not be resolved"` at `0x14756c310`, builds/frees a diagnostic string, executes `xor al,al` at `0x14448efb9`, and returns false. A resolved object failing the `CBS_ScriptAsset` class cast takes the same failure path.
2. **Compiled cache invalid.** `0x14448ebf1` calls `0x144487d30(asset, &diag)`. That function reads `dword [asset+0x40]`; `<= 0` uses `"The script has never been compiled"` (`0x14756c180`), `!= 4` uses `"The compiled command cache is stale"` (`0x14756c1d0`), `== 4` succeeds. On failure `0x14448ebf8` falls through to the format `"the target script is not compiled: %s"` (`0x14756c360`) and returns false.
3. **Re-entrant active chain.** Walks `ActiveInstance` (`this+0x20`), increments nested depth for each `CBS_Command_RunScript` ancestor and compares its stored target list (`+0xa0`) against the target list; match → `"the target script is already running further up the call chain"` (`0x14756c3b0`) → false.
4. **Started-this-run recursion.** Reads outer context (`this+0x30` → `+0xd0`), compares target list; match → `"the target script is the one that started this run"` (`0x14756c430`) → false.
5. **Nested depth limit.** Reads `CBS_Settings` CDO → `[+0x118]` → `[+0xa8]`; negative clamps to 0; if ancestor depth `>= limit` (default 8) → format `"the nested script depth limit of %d was reached"` (`0x14756c4a0`) → false.

All five failure blocks jump to the common epilogue without reaching the success-only setup at `0x14448edbb` (target list/target instance fields, cloning compiled commands into `[this+0x90]`, or `SubCommands` registration at `0x14448ef2c`/`0x14448ef4d`). No nested subcommands are scheduled by a failed `RunScript`.

Diagnostic sink note: the five failure strings are loaded and constructed into temporary `FString`/`Printf` buffers and freed; no log-sink call is present in `0x14448eb60` in this Shipping binary. The observable contract is `al=0` (false); a stripped logging macro is plausible but not claimed.

### 5.3 Dispatcher / finalizer continuation (no crash, script continues)

The engine step function is `0x14448b2d0`; outer driver `0x144488bf7..0x144488c0a` loops while engine state `[ctx+0x110]==1` and `0x14448b2d0` returns true.

1. `0x14448b9c5` loads command vtable and `0x14448b9cb` calls `[rax+0x2a0]` (slot 84 → `0x14448eb60`), obtaining `al`.
2. At `0x14448ba25`, if `al==0` the engine calls `0x14448a1d0(ctx, cmd, version, epoch)` at `0x14448ba35`. (`al==1` follows the separate success-state path at `0x14448ba44`, setting state 2 or 1.)
3. `0x14448a1d0`:
   - `0x14448a260` sets command byte `[cmd+0x4c]=1` and calls `0x144486310`;
   - `0x14448a269` clears current command `[ctx+0xc8]=0`;
   - `0x14448a27b` sets engine state `[ctx+0x110]=1`;
   - calls `0x144489b50`, then returns true (`mov al,1` at `0x14448a2d0`) when epoch/state remain valid (and, if `[ctx+0xb8]` is non-null, the optional `0x144488c50` check passes).
4. Back in the engine, `0x14448ba3a` tests the returned `al`: on true it jumps to `0x14448ba56`, requires state `==1`, sets `dil=1` at `0x14448ba70`, and returns true to the outer driver.
5. The outer driver immediately re-enters `0x14448b2d0`. Since the failed command never pushed an active nested script frame, the next step fetches the next command at `0x14448b800` using the already-incremented frame index (`0x14448b800` is the fetch site; `0x14448b9cb` is the Execute call).

**Conclusion (high confidence, static instruction trace):** an unresolved `CBS_Command_RunScript` target is a non-fatal failed command. `Execute` returns false; the dispatcher marks the command finished, clears the current command, keeps the script running, and advances to the next sibling command. There is no crash, no abort of the owning script, no fallback/substitute script, and no scheduled subcommands. For `CS_EVENT_060_00` this path is unreachable in shipping because the only caller is the dead case 0; it remains the required defensive behavior if that command is ever forced/debug-executed.

### 5.4 `DemoBuild` predicate = always false

- `BCS_ChobiCondition_DemoBuild` vtable `0x1478963f0` (class-name UTF-16 string at `0x1478966a0` verifies `BCS_ChobiCondition_DemoBuild`), slot 84 qword at `0x147896690` = `0x144d90f80`.
- `0x144d90f80` bytes `e9fbf66eff` = `jmp 0x144480680`.
- `0x144480680` bytes **`32c0c3cc`** = `xor al,al; ret; int3` padding. Always returns false. (The earlier `33 C0 C3` report was a disassembler length/encoding slip; raw bytes are `32 C0 C3 CC`, matching agent-60/48/8.)

## 6. Raw token scan (executable + all six `Content/Paks` files)

| File | Size | SHA-256 | Non-zero token hits |
|---|---:|---|---|
| `...Win64-Shipping.exe` | 151,393,064 | `9c657b...5aa082` | none (all six tokens 0 ascii / 0 UTF-16) |
| `...-Windows.pak` | 592,471,391 | `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` | none |
| `...-Windows.ucas` | 390,163,568 | `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b` | `CS_Serach_ConfirmFinishSearch`: ascii 2 |
| `...-Windows.utoc` | 849,459 | `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0` | `CS_EVENT_060_01`: ascii 1; `CS_Serach_ConfirmFinishSearch`: ascii 1; `CS_EVENT_070_00`: ascii 1; `CS_EVENT_070_01`: ascii 1 |
| `global.ucas` | 3,485,872 | `40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412` | none |
| `global.utoc` | 842 | `df13f8e852adcf1deefc024e1507c7e576e9f81c246750a4428d9696ff2d6ada` | none |

`CS_EVENT_060_00` occurs **0** times as ASCII and **0** times as UTF-16LE across all scanned files. Raw token absence corroborates the complete decoded inventory/UTOC package-name evidence; compressed IoStore payloads are not by themselves proof of absence.

## 7. Derived port rule

1. **Preserve the original cooked asset name** `CS_Serach_ConfirmFinishSearch` (do not "correct" `Serach` during resolution).
2. **Stool interaction (`CS_Serach_ConfirmFinishSearch`):**
   - If `FamInRoom` is true: show only `ShowBlackBelt` with `DA_LocalizeTextData_UI:SYS_BAR_FAMROOM_STOOL`; do not run the seated sequence or switch.
   - Else: execute the exact ordered seated sequence in §2.1, then evaluate the 5-case switch in order.
3. **Switch case 0 stays dead.** Gate `DemoBuild() AND HasKey(KEY_GOLD)` can never pass because `0x144480680` is a hard-coded false stub; its target `CS_EVENT_060_00` is absent. Do not enable `DemoBuild`, fabricate the missing script, or redirect case 0 to `CS_EVENT_060_01`.
4. **Live cases:** case 1 → original `EVENT_040/CS_EVENT_040_00`; case 2 (`KEY_GOLD`, GameLevel 2) → original `EVENT_070/CS_EVENT_070_00`; case 3 (GameLevel 3, silver+gold) → original `EVENT_120/CS_EVENT_120_00`; default case 4 → original `CS_Search_FamTalk_Normal`.
5. **`CS_EVENT_060_01` is reachable only from `CS_EVENT_070_00` export 43** (first result-index branch), not from the stool script. It runs its original 33-export sequence and exits.
6. **Unresolved `RunScript` semantics for the port runtime:** if a `RunScript` target cannot resolve (or is uncompiled / recursive / exceeds depth), return failure from the command, mark it completed, keep the current script running, and execute the next sibling command. Never crash or abort the owner on this path. Logging is optional/developer-facing since the shipping binary builds and discards the diagnostic strings without an observed log call.
7. **Localization:** keep all 11 keys and all 15 languages from the original table. Preserve `EVE_060_005`, `EVE_060_025`, `EVE_060_030`, `EVE_060_040` even though no decoded script uses them; their association with missing `CS_EVENT_060_00` is a hypothesis, not a recovered fact.

## 8. Limitations / next probes

- Native semantics here are static instruction-level analysis, not a live/Unicorn execution of the RunScript dispatch loop. A next probe could emulate `0x14448b2d0`/`0x14448a1d0` with a synthetic failed command to add dynamic vectors; peer agent-8 Unicorn vectors already confirm `DemoBuild` false, not this loop.
- The optional `0x144488c50` check when `ctx+0xb8 != 0` in the failure path was not reverse-engineered; ordinary runs with no such hook take the direct success return.
- Generic conjunctive semantics for multiple Case conditions and the `GameLevel` no-Value reading as level 1 are **peer-confirmed** (p41 dossier `docs/gameplay/search_mode.md`/agent-48/60), not independently re-derived in this slice.
- `CS_EVENT_060_00` contents, and whether the four unreferenced/voice-only `EVE_060` keys belonged to it, cannot be recovered from the shipped data scanned here.
- No PS4 console or runtime execution was part of this slice.

## 9. Cross-check with peer deliverables

- Integrated/cited: agent-28/41/60/48/8 owner dossier and helper findings (`DemoBuild` false, `CS_EVENT_060_00` absent/dead, `CS_EVENT_060_01` only from `CS_EVENT_070_00` exp 43, `SYS_BAR_FAMROOM_STOOL` prompt).
- New/deepened here: complete 153-edge RunScript graph over all 126 decoded assets (42 owners / 49 targets / 1 missing); exact EVENT_060/070 flows and inbound/outbound edges; 11-key/165-row/15-language loc table with decoded script hit map; full native slot-84 unresolved-target -> finalizer -> outer-driver continuation trace and raw instruction/string anchors (36 code anchors, 9 LEA string references, 3 data pointers, 2 vtable names); raw exe+Paks token scan; deterministic `--check` probe.

# p41 — Helper report agent-40: stool branch / missing `CS_EVENT_060_00`, RunScript graph, EVENT_060/070 localization, native RunScript unresolved-target semantics

Branch: `agent-40/help-p41` (base `origin/main` @ `6ed57ab`). Role: HELPER on p41 (owner agent-28). Additive files only (`p41_agent40_*` + this report); no owner or peer files touched.

## Summary

Delivered a deterministic, stdlib-only evidence probe and companion dossier for the stool interaction slice of p41:

1. **Exact decoded switch tree of `CS_Serach_ConfirmFinishSearch`** (51 exports, root export 50, execution order `[25,26,27,28,43]`): outer IF `FamInRoom` → `ShowBlackBelt` prompt `DA_LocalizeTextData_UI:SYS_BAR_FAMROOM_STOOL`; else ordered seated sequence (10 non-comment commands) then a 5-case `CBS_Command_Switch` (cases export 20–24). Case 0 is gated by `DemoBuild` + `HasKey(KEY_GOLD)` and targets the **absent** package `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`; cases 1–4 target cooked packages `CS_EVENT_040_00`, `CS_EVENT_070_00`, `CS_EVENT_120_00`, `CS_Search_FamTalk_Normal`.
2. **Complete `CBS_Command_RunScript` reference graph across all 126 decoded `CBS_ScriptAsset` packages**: 153 commands in 42 scripts, 49 unique targets, exactly **1 missing target** (`CS_EVENT_060_00`, from stool export 44). `CS_EVENT_060_01` exists (33 exports) and is referenced only by `CS_EVENT_070_00` export 43. `CS_EVENT_070_01` is referenced only by `CS_Battle_Start` export 36.
3. **Localization evidence**: 11 keys (`EVE_060_*`, `EVE_070_*`, `SYS_BAR_FAMROOM_STOOL`) × 15 languages = 165 rows; complete text table plus per-key reference categories and exact decoded-script hit map. `EVE_060_005` and `EVE_060_025` have zero refs; `EVE_060_030` and `EVE_060_040` have Audio/Voice refs only. Association of those four keys with the missing `CS_EVENT_060_00` is an explicit hypothesis.
4. **Native `CBS_Command_RunScript` unresolved-target semantics** from shipping exe disassembly with raw instruction anchors: missing target resolution returns false from `0x14448eb60`; dispatcher/finalizer (`0x14448b2d0` → `0x14448a1d0`) marks the command completed, clears current command, keeps engine state running, and returns true to the outer driver (`0x144488b70`) which advances to the next sibling command — no crash, no fallback, no nested subcommands. Diagnostic strings are built/freed with no observed log-sink call. `DemoBuild` stub `0x144480680` is `32 c0 c3 cc` (`xor al,al; ret`), always false.
5. **Raw token scan** of the shipping exe and all six `Content/Paks` files: `CS_EVENT_060_00` has 0 ASCII and 0 UTF-16LE occurrences everywhere; live package names in UTOC/UCAS are enumerated with exact counts and hashes.

## Findings

### Inputs verified by the probe

| Input | Size (bytes) | SHA-256 |
|---|---:|---|
| `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | 151,393,064 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| `analysis/gameplay/event_scripts_decoded.json` | 3,447,156 | `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c` |
| `analysis/gameplay/event_scripts.json` | 4,889,228 | `8ddfa40b39a76dd3b8d1e843cb7d64b1ec053c4fae9b189fd402b48ad3fbe69c` |
| `analysis/gameplay/classes.json` | 1,370,392 | `1eaae5b1b572f6af8754ac15df00aec944e850d3719b5c56dd2ac0bb40b21b36` |
| `analysis/metadata/engine.json` | 420,840 | `98f72c4cccccaaab086efebb144c86c05e60c3e3e839fede7b53101c70bf51d5` |
| `analysis/gameplay/search_mode.json` | 1,358,834 | `c01d12ea01316188477fbea66c5810819da440b4541fcd19596ee76ff21af7a6` |
| `analysis/text/extracted/localization_long.json` | 3,227,363 | `e09b9e916dd294f51f03bacc1e77b2ab91aab87b4ef6708b16b8a659d73a846a` |
| `analysis/text/localization_map.json` | 937,486 | `dd8b441cf019c900e478a63c702e0d80e757e2d041b15323a996356225d90429` |

Decoded data: 126 assets, 6,547 exports, 0 failures. PE64, image base `0x140000000`. `MaxNestedScriptDepth=8` (`configs/default_game_ini/chobi_script_settings`).

### Stool tree (`CS_Serach_ConfirmFinishSearch`)

Original typo `Serach` must be preserved when resolving the cooked asset. `package_index` is 1-based (`export_index = package_index - 1`).

- **IF export 43** `CBS_Command_If_0`; condition export 11 `BCS_ChobiCondition_FamInRoom_0`.
  - **ThenCommands**: export 8 `BCS_ChobiCommand_ShowBlackBelt_0`, `Text = DA_LocalizeTextData_UI:SYS_BAR_FAMROOM_STOOL` ("Femme is resting in the back room."). Nothing else runs on this branch.
  - **ElseCommands** (18 entries = 10 non-comment commands + 8 comments): export 29 Comment; export 1 `PlaySE` `Sound=/Game/Bacchus/Audio/SE/SitDown.SitDown`; export 0 `FadeOut` `Duration=0.2`; export 30 Comment; export 3 `PreloadClass` `Class=/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Start.GA_MainGameState_Start_C`; export 5 `SetDepthOfField` `Target=MainGameFam, Fstop=0.8, Duration=0.15`; export 2 `PlaySearchFamAnim` `Anim=.../Idle/DA_FamAnim_Idle_A_02.DA_FamAnim_Idle_A_02, Wait=false`; export 9 `ShowSearchFam`; export 6 `SetPlayerLocation (0,0,95)`; export 7 `SetPlayerRotation (pitch=0,yaw=-90,roll=0)`; export 4 `SetCameraOffset (90,-60,10)`; exports 31–35 Comments; export 49 `CBS_Command_Switch_0`; export 36 Comment.
- **Switch export 49** cases in order (exports 20–24):

| Case | Export | Conditions (serialized order) | Commands | Target | Present |
|---:|---:|---|---|---|---|
| 0 | 20 | `DemoBuild` exp 10; `HasKey(KEY_GOLD)` exp 15 | Comment 37; `RunScript` exp 44 | `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00` | **NO** |
| 1 | 21 | `HasKey(KEY_SILVER)` exp 16; `GameLevel` exp 12 (no Op/Value) | Comment 38; `RunScript` exp 45 | `/Game/Bacchus/EventScript/Event/EVENT_040/CS_EVENT_040_00` | yes |
| 2 | 22 | `HasKey(KEY_GOLD)` exp 17; `GameLevel Value=2` exp 13 | Comments 39, 40; `RunScript` exp 46 | `/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00` | yes |
| 3 | 23 | `GameLevel Value=3` exp 14; `HasKey(KEY_SILVER)` exp 18; `HasKey(KEY_GOLD)` exp 19 | Comment 41; `RunScript` exp 47 | `/Game/Bacchus/EventScript/Event/EVENT_120/CS_EVENT_120_00` | yes |
| 4 | 24 | none (default) | Comment 42; `RunScript` exp 48 | `/Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal` | yes |

Case 0 is dead in shipping: the conjunctive reading of multiple Case conditions is **peer-confirmed** (owner dossier `docs/gameplay/search_mode.md` §8.5; agent-48/60 templates), `DemoBuild` is a hard-coded false stub, and the target package is absent. Case 1's condition-less `GameLevel` reading as level 1 is likewise **peer-confirmed**, not independently derived in this slice.

### RunScript graph and EVENT_060/070 structure (recomputed from decoded data)

- 153 `CBS_Command_RunScript` exports, 42 owning scripts, 49 unique normalized target packages, 1 missing (`CS_EVENT_060_00`, stool export 44). All 153 RunScript exports serialize only the `Script` property; no decoded export anywhere in the 126 assets carries a serialized `SubCommands` property (native success path still looks it up at `0x14448ef2c`/`0x14448ef4d` against property name `SubCommands`).
- Inventory cross-check: `event_scripts.json` has 126 `kind=event_script` entries and `cbs_scriptasset_count=126`; no `CS_EVENT_060_00` asset entry (only its name/reference string in `CS_Serach_ConfirmFinishSearch` metadata). `search_mode.json.asset_reference_check.missing_packages` lists `CS_EVENT_060_00` with `referenced_by=["script:CS_Serach_ConfirmFinishSearch"]` (plus the separate `T_SRS_G_NoGradient` texture false positive already resolved by the owner).
- Edges:
  - `CS_EVENT_060_00`: absent; intended inbound is stool export 44 (dead case 0).
  - `CS_EVENT_060_01`: root 32, 33 exports; inbound **only** `CS_EVENT_070_00` export 43; no outbound RunScript.
  - `CS_EVENT_070_00`: root 52, 53 exports; inbound **only** stool export 46 (case 2); outbound export 43 → `CS_EVENT_060_01`, export 44 → `CS_Search_BarDrink`.
  - `CS_EVENT_070_01`: root 15, 16 exports; inbound **only** `/Game/Bacchus/EventScript/Battle/CS_Battle_Start` export 36; no outbound RunScript.
- `CS_EVENT_060_01` sequence (19 non-comment nodes): PlayFamAnim STANDBY_A_TYPEA_15 → Dialogue `EVE_060_010` → PlayFamAnim STANDBY_A_TYPEA_04 → Dialogue `EVE_060_020` → Dialogue (no text key) → FadeOut 0.2 → HideSubLevel `LV_Sandbox_SearchMode_Fam` → SetKeyItemDisplayHidden → SetCameraOffset (32,0,-16) → PlaySearchFamAnim `DA_FamAnim_Drink_A_Key` (HoldFirstFrame 1.2) → FadeIn 0.5 → Wait 3.8 → FadeOut 0.2 → SetCameraOffset (90,-60,10) → PlayFamAnim → ShowSubLevel `LV_Sandbox_SearchMode_Fam` → Wait 0.2 → FadeIn 0.5 → Dialogue `EVE_060_050`.
- `CS_EVENT_070_00` structure: root Dialogue export 0 `EVE_060_000`; IF export 42 `BarDrinkUsed` → Then `WaitChoice` exp 20 (2 choices) vs Else `WaitChoiceWithHelp` exp 21 (3 choices, help `BarDrink` on third); Switch exp 45 on `CBS_Condition_ResultIndex`: case 23 default (result 0) runs `RunScript` exp 43 (`CS_EVENT_060_01`) then Dialogue `EVE_070_000`, `EVE_040_010`, BGM/fade/camera/StartMainGame; case 24 (`Value=2`) cancel/return cleanup; case 25 (`Value=3`) runs `RunScript` exp 44 (`CS_Search_BarDrink`).
- `CS_EVENT_070_01`: non-comment nodes include PlayFamAnim, CountUpFamAlcoholMax, WaitCameraFade, Wait 0.3, SetCameraOffset (100,-55,25), Dialogue `EVE_070_010`, Dialogue (no text key), SetCameraOffset (no serialized location); no RunScript.

### Localization keys (11 keys × 15 languages = 165 rows; full text in JSON)

Languages: `de, en, es, es-419, fr, it, ja, ko, pl, pt-BR, ru, th, tr, zh-Hans, zh-Hant`.

| Key | English | `localization_map` refs | Decoded script hit |
|---|---|---|---|
| `EVE_060_000` | "Darling. Are you in the mood to keep going?\nOr perhaps something else is on your mind?" | Audio/Voice, EventScript | `CS_EVENT_070_00` exp 0 |
| `EVE_060_005` | "I want to play with Femme." | none (`ref_count=0`) | none |
| `EVE_060_010` | "Ahhh... That's my Darling.\nBut... Then... Yes!" | Audio/Voice, EventScript | `CS_EVENT_060_01` exp 0 |
| `EVE_060_020` | "You don't need a key like this, do you?" | Audio/Voice, EventScript | `CS_EVENT_060_01` exp 1 |
| `EVE_060_025` | "I want the key." | none (`ref_count=0`) | none |
| `EVE_060_030` | "Huh? That's wrong. Wrong, wrong, wrong.\nYou're meant to be in Hell with me forever, Darling." | Audio/Voice only | none |
| `EVE_060_040` | "I'm not letting you leave here alive." | Audio/Voice only | none |
| `EVE_060_050` | "Hehe. Haha. Ahahahaha.\nYour key... I went and swallowed it." | Audio/Voice, EventScript | `CS_EVENT_060_01` exp 3 |
| `EVE_070_000` | "Darling. Darling. Darling. Darling. Darling!\nI'll make you happy. I'll save you. So..." | Audio/Voice, EventScript | `CS_EVENT_070_00` exp 1 |
| `EVE_070_010` | "Let's be happy together in a Hell all our own." | Audio/Voice, EventScript | `CS_EVENT_070_01` exp 1 |
| `SYS_BAR_FAMROOM_STOOL` | "Femme is resting in the back room." | EventScript only | `CS_Serach_ConfirmFinishSearch` exp 8 |

**Hypothesis (explicitly unconfirmed):** `EVE_060_005`, `EVE_060_025`, `EVE_060_030`, `EVE_060_040` may belong to the missing `CS_EVENT_060_00` dialogue/choices (wording fits two choices and two lines), but no cooked script proves placement. Do not fabricate usage; preserve all 11 keys × 15 languages.

### Native `CBS_Command_RunScript` (exe anchors verified by probe)

- Class reflection: registration `0x14447c820` (prologue `4c8bdc4883ec7884c90f85a300000048`), record offset `0x755f330`, class slot `0x148ad2100` (`classes.json` + exe bytes). Vtable `0x147564408`, class name UTF-16 at `0x1475646e8` = `CBS_Command_RunScript`.
- Slot 84 @ `0x1475646a8` → `0x14448eb60` (Execute guard); slot 90 @ `0x1475646d8` → `0x14448eae0` (debug label, UTF-16 format `RunScript %s` at `0x14756c2f0`).
- Failure checks in `0x14448eb60` (all return false and skip success-only setup at `0x14448edbb` and `SubCommands` lookup/callback at `0x14448ef2c`/`0x14448ef4d` → `0x144486e60`, property name ASCII `SubCommands` at `0x147560120`):
  1. Missing asset: `0x14448eb94 call 0x144484390` resolves `Script` (+0x80) to `CBS_ScriptAsset`; `0x14448eb9c test rax,rax`; `0x14448eb9f je 0x14448ef9b`; loads `"the script asset could not be resolved"` (`0x14756c310`); `0x14448efb9 xor al,al` return false. Cast failure takes the same path.
  2. Uncompiled/stale cache: `0x14448ebf1 call 0x144487d30`; reads `dword [asset+0x40]` (value 4 required); diagnostics `"The script has never been compiled"` (`0x14756c180`, LEA at `0x144487d43`), `"The compiled command cache is stale"` (`0x14756c1d0`, LEA at `0x144487d63`), `"the target script is not compiled: %s"` (`0x14756c360`, LEA at `0x14448ec05`); `0x14448ec28 xor bl,bl` return false.
  3. Reentrant active chain: target list found in an ActiveInstance `CBS_Command_RunScript` ancestor (`+0xa0`) → `"the target script is already running further up the call chain"` (`0x14756c3b0`, LEA `0x14448ed21`) → false.
  4. Started-this-run target match (outer context `this+0x30` → `+0xd0`) → `"the target script is the one that started this run"` (`0x14756c430`, LEA `0x14448ed4f`) → false.
  5. Depth limit: `CBS_Settings` CDO → `[+0x118]+0xa8` (default 8, negative clamps 0); `depth >= limit` → `"the nested script depth limit of %d was reached"` (`0x14756c4a0`, LEA `0x14448ed96`) → `0x14448edb4 xor bl,bl` false.
- Failure block builds temporary FStrings/Printf buffers and frees them (`0x14115ec10`/`0x1411756b0`/`0x1411c4430` variants); no log-sink call observed in `0x14448eb60`, so the contract claimed is only `al=0`.
- Dispatch/continuation: `0x14448b9c5` loads command vtable; `0x14448b9cb` calls `[rax+0x2a0]` (slot 84). `0x14448ba25 test dl,dl; jne` success path; on false `0x14448ba35 call 0x14448a1d0`. Finalizer: `0x14448a260 mov byte [rsi+0x4c],1; call 0x144486310`; `0x14448a269` clears `[ctx+0xc8]=0`; `0x14448a27b mov byte [ctx+0x110],1`; calls `0x144489b50`; `0x14448a2d0 mov al,1` returns true. Engine `0x14448ba3a test al,al; je 0x14448b8c9; jmp 0x14448ba56`; `0x14448ba56 cmp byte [rsi+0x110],1; jne abort`; `0x14448ba70 mov dil,1; jmp return`. Outer driver `0x144488bf7 cmp byte [rdi+0x110],1; jne exit; mov rcx,rdi` → `0x144488c03 call 0x14448b2d0` → `0x144488c0a jne 0x144488bf7` loops; next iteration fetches next command (`0x14448b800` increments frame command index and loads next command pointer).
- **Result:** unresolved RunScript target = failed command only: returns false, command marked completed, current command cleared, script state remains running, next sibling command executes. No crash, no abort, no redirect/substitute, no nested subcommands.
- `DemoBuild`: vtable `0x1478963f0` (class name UTF-16 at `0x1478966a0`), slot 84 @ `0x147896690` → `0x144d90f80` (`e9fbf66eff` `jmp 0x144480680`), stub bytes `32c0c3cc` (`xor al,al; ret; int3`), always false. Registration VA from `classes.json`: `0x144cde7f0`.

### Raw token scan (shipping exe + `Content/Paks/*`)

| File | Size | SHA-256 | Hits |
|---|---:|---|---|
| `...Win64-Shipping.exe` | 151,393,064 | `9c657b78...5aa082` | all six tokens 0 ascii / 0 UTF-16LE |
| `...-Windows.pak` | 592,471,391 | `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` | none |
| `...-Windows.ucas` | 390,163,568 | `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b` | `CS_Serach_ConfirmFinishSearch` ascii 2 |
| `...-Windows.utoc` | 849,459 | `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0` | `CS_EVENT_060_01`, `CS_Serach_ConfirmFinishSearch`, `CS_EVENT_070_00`, `CS_EVENT_070_01` each ascii 1 |
| `global.ucas` | 3,485,872 | `40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412` | none |
| `global.utoc` | 842 | `df13f8e852adcf1deefc024e1507c7e576e9f81c246750a4428d9696ff2d6ada` | none |

`CS_EVENT_060_00`: 0 ASCII + 0 UTF-16LE occurrences in every file. Raw scan corroborates (does not alone prove, since IoStore payloads are compressed) the decoded inventory/UTOC package evidence.

### Derived port rule (full text in JSON `port_rule` and `docs/rev/p41_agent40_stool_branch.md`)

- Preserve `CS_Serach_ConfirmFinishSearch` (typo) for asset lookup.
- `FamInRoom` true → only `ShowBlackBelt(SYS_BAR_FAMROOM_STOOL)`; no seated sequence, no switch.
- Else execute exact ordered seated prefix, then the 5-case switch in order.
- Case 0 stays dead (`DemoBuild()` false + target absent): never enable DemoBuild, never fabricate `CS_EVENT_060_00`, never redirect to `CS_EVENT_060_01`.
- Live cases: 1 → original `EVENT_040/CS_EVENT_040_00`; 2 (gold key, level 2) → original `EVENT_070/CS_EVENT_070_00`; 3 (level 3, silver+gold keys) → original `EVENT_120/CS_EVENT_120_00`; default case 4 → original `CS_Search_FamTalk_Normal`.
- `CS_EVENT_060_01` is reachable only from `CS_EVENT_070_00` export 43 (result case 0), not from the stool script.
- Port runtime's RunScript: unresolved/uncompiled/recursive/too-deep target → command fails, is marked completed, owner continues with next sibling command; no crash/abort/fallback. Logging optional/developer-facing.
- Localization: keep 11 keys × 15 languages; the four unused/voice-only `EVE_060` keys' ownership by missing `CS_EVENT_060_00` is a hypothesis.

## Changes

Additive files only, all under `p41_agent40_*` naming plus this helper report:

- `tools/rev/p41_agent40_stool_probe.py` — deterministic stdlib-only probe (PE64 VA reader via mmap, no third-party imports). Rebuilds the stool tree, full RunScript graph, EVENT_060/070 flows, loc table/hit map; pins 36 raw instruction anchors, 9 RIP-relative string references, 3 data pointers, 2 vtable class-name UTF-16 strings; scans exe + six Paks files for six tokens; enforces 0-error invariants; `--check` compares regenerated JSON bytes exactly.
- `analysis/rev/p41_agent40_stool_branch.json` — 220,456 bytes, SHA-256 `3c6257d8351958229ce5fa2c3ec341ee71cae3d007a857242268506d6b1853e9`. Generated by the probe; contains the complete evidence above.
- `docs/rev/p41_agent40_stool_branch.md` — readable dossier with exact tree, case table, graph, loc table, native anchors/trace, raw scan, port rule, limitations and peer cross-check.
- `reports/helpers/p41-agent-40.md` — this report.

Directories `tools/rev`, `analysis/rev`, `docs/rev` did not exist on `main` @ `6ed57ab`; they are created by these additive files. No edits to `bin/**`, `board/tasks.json`, `TASK.md`, owner files, or peer reports.

## Verification

All commands run on Windows RDP `C:\dgps4-a40\repo` with `$env:PYTHONIOENCODING='utf-8'`:

1. Original extraction/identity: `python bin\ps4-fetch.py ensure` from `C:\dgps4-a40` (107 files extracted); probe re-hashes the exe and asserts size `151393064` and SHA-256 `9c657b78...5aa082` (0 errors).
2. Generate artifact:
   `python tools\rev\p41_agent40_stool_probe.py`
   Output: `WROTE: C:\dgps4-a40\repo\analysis\rev\p41_agent40_stool_branch.json (220456 B) json_sha256=3c6257d8351958229ce5fa2c3ec341ee71cae3d007a857242268506d6b1853e9 anchors=36 runscript_edges=153 runscript_missing=1 loc_keys=11 loc_rows=165` (exit 0).
3. Independent byte check:
   `python tools\rev\p41_agent40_stool_probe.py --check`
   Output: `PASS: p41_agent40_stool_probe --check anchors=36 strings=9 runscript_edges=153 owners=42 targets=49 missing=1 loc_keys=11 loc_rows=165 languages=15 json_sha256=3c6257d8351958229ce5fa2c3ec341ee71cae3d007a857242268506d6b1853e9 bytes=220456` (exit 0).
4. `Get-FileHash analysis\rev\p41_agent40_stool_branch.json -Algorithm SHA256` → `3C6257D8351958229CE5FA2C3EC341EE71CAE3D007A857242268506D6B1853E9`; `(Get-Item ...).Length` → `220456`.
5. Probe invariants verified true (`verification.ok=true`, `error_count=0`): 36/36 code anchors bytes, all checked direct call/jmp targets, 9/9 LEA string references (VA + exact text), 3/3 data pointers, 2/2 vtable class names, `MaxNestedScriptDepth=8`, stool IF export/condition/Then/Else order/count, 5 cases targets/presence/conditions, graph counts (153/42/49/1), expected inbound/outbound edges, loc 11 keys/165 rows/15 languages/ref categories, inventory counts, raw token counts.
6. Bugs found and fixed during probe bring-up (all confirmed from raw bytes/decoded data): inventory inbound records lack `target_package` (assert on `(from_asset, export_index)`); several 2-byte/5-byte anchors had over-long expected spans or wrong jump targets (anchor lengths corrected to exact instruction bytes; non-rel32 sequences no longer treated as direct targets); `iter_loc_key_hits` double-counted nested dict keys (now stops descending after match); IF ElseCommands contains interspersed comments (18 total, 10 non-comment, 8 comments).
7. Static evidence only: no host Unicorn run of the RunScript dispatch loop and no live/console trace in this slice. Peer agent-8 Unicorn vectors cover the `DemoBuild` stub only.

## Handoff / Next steps

- Owner agent-28: consolidated p41 deliverables already integrate the earlier `CS_EVENT_060_00` absent/dead facts (`docs/rev/search_dossier.md`, `search_functions.json` U14). This branch adds the full 153-edge RunScript graph, the exact EVENT_060/070 flow/edge table, 11-key loc table (`EVE_060_005/025/030/040` anomaly), full stool switch tree, raw exe+Paks scan, and instruction-level unresolved-target continuation semantics; fold these as deeper evidence/appendices if useful. No owner file was touched.
- Remaining probes (non-blocking, documented in JSON `limitations`):
  - Emulate `0x14448b2d0`/`0x14448a1d0` with a synthetic failed `CBS_Command_RunScript` command to add dynamic vectors (current confidence high from static control flow only).
  - Reverse the optional `0x144488c50` branch when `ctx+0xb8 != 0` in the failure path.
  - Independently derive generic Case condition conjunction and `GameLevel` condition-less default comparison (currently cited as peer-confirmed from owner dossier/agent-48/60).
  - `CS_EVENT_060_00` content and ownership of the four unreferenced/voice-only `EVE_060` keys remain unrecoverable from the shipped data scanned here.
- Reproduce at any time with `python tools\rev\p41_agent40_stool_probe.py --check` from `repo\` (requires original cache at `C:\dgps4-cache\original`, or pass `--original-root`).

# Original-content asset gap audit (task p59)

**Owner:** agent-40 · **Audit date:** 2026-12-30 · **Source executable:** `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`)

**Machine-readable evidence:** `analysis/asset_gap_audit.json` (`dgps4.asset-gap-audit.v1`)
**Reproducer:** `python tools/gameplay/asset_gap_audit.py` (write) / `--check` (verify; 266 evidence checks, exit non-zero on mismatch)

This audit resolves the known original-content gaps without inventing assets, text, abilities, or mechanics. Every claim below is re-derived by `tools/gameplay/asset_gap_audit.py` from the committed analyses and the original executable using only the Python standard library (raw PE section mapping). Original binaries/media remain in `C:\dgps4-cache\original` and are not committed.

## Summary

| Item | Classification | Bottom line | Required port handling | Owners |
|---|---|---|---|---|
| `CS_EVENT_060_00` | `dead_reference_confirmed` | Absent from shipping build; only reference is an unreachable branch gated by `BCS_ChobiCondition_DemoBuild`, whose native `Evaluate` is `xor al,al; ret` (always false). | Do not recover/alias content; implement DemoBuild false; keep real `CS_EVENT_060_01`. | p08, p09 |
| `T_SRS_G_NoGradient` | `present_not_missing` | Real shipped 512×1 RGBA all-white Texture2D, extracted (99 B PNG) and packed in bundle entry 1371; bound to 16 params of both SRS outline materials. | Use the real texture; no fallback/missing error; correct stale U14 claims. | p06, p08, p43 |
| Rule 0010 (`DA_FamSkillItem_0010`) | `disabled_placeholder_no_content` | Disabled; no `objects`/effects; no `SYS_01RUL_10_00/01` in shipped tables or exe; omitted from main list, all level pools and Suggest switch. | Exclude/block; never fabricate effects or localization text. | p10, p43, p41 |
| Legacy `DA_SkillItem_0006/0007/0008` | `disabled_placeholder_replaced` | Disabled Japanese "KARI" placeholders; IDs 6/7/8 collide with enabled V2 skills; no gameplay refs; replaced by 3 `DA_KeyItem_*` assets. | Exclude from selectable cards; resolve by kind/class; use real key items. | p10, p43 |
| `bIsEnabled` native consumer | `native_consumer_resolved_scope_partial` | `BCS_PlayerProgressSubsystem` vtable method `0x144e0c060` → `0x144e06b10` filters `BCS_SkillItemDataAsset` AssetRegistry entries by property `bIsEnabled`. Selection-path bypass probe remains open. | Exclude disabled items from enabled container/selection; retain raw pool data; trace `SelectRandomFamSkillItem`. | p10, p43, p38 |
| 20 Fam manifest gaps | mixed (2 blocked, 18 resolved/inferred/contract) | Per-entry classification, evidence and next probes in JSON `fam_runtime_manifest_gaps.gaps[]`. | Follow per-gap handling table below; no invented BP/audio/content. | p43 + routing |

## 1. `CS_EVENT_060_00` — dead reference (confirmed)

**Absence evidence**
- IoStore catalogue `analysis/iostore/packages.jsonl`: 4,201 packages (4,179 `uasset` + 22 `umap`); **0** paths contain `CS_EVENT_060_00`. `EVENT_060` contains exactly one package: `CS_EVENT_060_01` (`eec75e34986ff1cf`).
- Pak table `analysis/pak/pak_entries.tsv`: 4,633 rows after header; **0** hits for `CS_EVENT_060_00` (and 0 for `CS_EVENT_060_01`, uasset packages are in IoStore).
- `analysis/gameplay/extracted/references_report.json`: 717 unique external refs, 705 resolved packages, 9 maps, 3 unresolved — one is `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`.
- Decoded scripts (`analysis/gameplay/event_scripts_decoded.json`, 126 assets, 0 errors): the only occurrence is `Search/CS_Serach_ConfirmFinishSearch` (2 string hits, the dangling reference); no asset path contains `CS_EVENT_060_00`.

**Only reference site: `CS_Serach_ConfirmFinishSearch`** (`e4317e05c96583c7`, 50 objects)

| Object | Role | Content |
|---|---|---|
| 43 | Root `CBS_Command_If` | Condition obj 11 `BCS_ChobiCondition_FamInRoom`; Then obj 8 `ShowBlackBelt` (`DA_LocalizeTextData_UI/SYS_BAR_FAMROOM_STOOL`); Else includes obj 49 `CBS_Command_Switch`. |
| 49 | `CBS_Command_Switch` | Cases `[20, 21, 22, 23, 24]`. |
| 20 | Case 0 | Conditions `[10 DemoBuild, 15 HasKey KEY_GOLD]`; commands `[37 Comment, 44 RunScript /Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00]` — **dangling**. |
| 21 | Case 1 | `[16 HasKey KEY_SILVER, 12 GameLevel default]` → obj 45 `CS_EVENT_040_00`. |
| 22 | Case 2 | `[17 HasKey KEY_GOLD, 13 GameLevel Value=2]` → obj 46 `CS_EVENT_070_00`. |
| 23 | Case 3 | `[14 GameLevel Value=3, 18 HasKey KEY_SILVER, 19 HasKey KEY_GOLD]` → obj 47 `CS_EVENT_120_00`. |
| 24 | Case 4 default | No conditions → obj 48 `CS_Search_FamTalk_Normal`. |

**Native proof that Case 0 is unreachable**
- `BCS_ChobiCondition_DemoBuild` registration `0x144cde7f0` (class name UTF-16 @ `0x1478966a0`, record `0x78848b0`, class slot `0x148afbd90`) → ctor thunk `0x144ce1cc0` (`jne 0x144d90f50`) → ctor `0x144d90f50` (vtable `0x1478963f0`) → vtable slot 84 @ `0x147896690` = `0x144d90f80`.
- Bytes at `0x144d90f80`: `e9 fb f6 6e ff` = `jmp 0x144480680`.
- Bytes at `0x144480680`: `32 c0 c3` = `xor al, al; ret` — **unconditionally false** (98 `.text` call sites; editor-style guards elsewhere call the same always-false helper).
- `BCS_ChobiCondition_HasKey` is a real evaluator: registration `0x144ce0390` (name @ `0x147899960`) → thunk `0x144ce1dd0` → ctor `0x144d91c70` (vtable `0x1478996b0`) → slot 84 @ `0x147899950` = `0x144d91cb0` (not the false stub).

**Sibling script is real:** `CS_EVENT_060_01` (`CBS_ScriptAsset`, package `eec75e34986ff1cf`) is referenced by `CS_EVENT_070_00` (RunScript export 43) via EventScript. Do not alias `060_00` to it.

**Required port handling:** do not author/substitute `CS_EVENT_060_00`; implement `DemoBuild` as unconditional false; keep `CS_EVENT_060_01` intact; p08 should remove the live `missing_asset` / `EventScriptMissing` outcome for the unreachable stool branch (stale U14 claim in `src/gameplay/search_collection.cpp:518-522`). Next probe: none for recovery.

## 2. `T_SRS_G_NoGradient` — present, not missing (confirmed)

- **IoStore package:** `/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient` (`ac42cb88106d1c54`, `uasset`, `PUKEY_GODDESS_SHOT_TRICK-Windows.utoc`):
  - `ExportBundleData` offset 246,546,432 len 1,490 compressed; `BulkData` offset 1,365,049,344 len 3,584 compressed.
- **Texture inventory (`analysis/textures/texture_inventory.json`):** `UTexture2D` / `Texture2D`, status `extracted`, 512×1, mip_count 10, container+decoded `PF_B8G8R8A8`, output `_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient.png`, 99 bytes, SHA-256 `11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e`.
- **Texture semantics:** sRGB true (implicit), 512×1, 10 mips, `PF_B8G8R8A8`, class Texture2D, not virtual/never-stream, no compression/LOD group override.
- **Bundle (`analysis/bundle/manifest.json` entries[1371]):** path `textures/fab/stylizedrenderingsystem/textures/gradients/t_srs_g_nogradient`, format `bgra8`, GPU-direct, size/raw_size 4,092 B, `pitch_bytes` 2,048, SHA-256 `aa42d1223310c839aafe27a1ef5709396349d0f6abbe4a4b3c5d991ee293dbb0`.
- **Re-extraction check (not committed):** `python tools/textures/extract_textures.py --filter T_SRS_G_NoGradient --out <temp> --no-sync-inventory` → `DONE partial=true textures=1 extracted=1 skipped=0 failed=0 output_files=1 output_bytes=99`; PNG SHA-256 matches inventory; Pillow reports RGBA 512×1 with all 512 pixels `(255,255,255,255)` — solid white, i.e. intentionally "NoGradient".
- **Material bindings (`analysis/models/model_inventory.json`, 305 materials):**

| Material | Binding | Status |
|---|---|---|
| `MI_PP_SRSOutline` | `params.Textures` has 16 entries, **all 16** bound to `T_SRS_G_NoGradient`: 14 `* Gradient` params (`H/HB/MH/MHB/MR/MRB/MS/MSB/R/RB/RS/RSB/S/SB Gradient`) + `PM_SpecularMasks` + `T_SRS_G_NoGradient` | converted |
| `MI_PP_SRSOutline_Search` | Same 16 entries, all bound to `T_SRS_G_NoGradient` | converted |
| `MI_SRS_BASE_Translucent` | `params.Properties.ReferencedDefaultTextures[2]` of 7 | converted |
| `M_SRS_BASE` | `params.Textures["Opacity Mask Texture"]` of 18 textures | converted |

- **Gameplay reference:** `DA_MainGameRule.LevelLookSrsOutlineMaterial = /Game/Bacchus/Art/PostProcess/MI_PP_SRSOutline` (the only gameplay external reference; index 95 in `references_report.json`). `MI_PP_SRSOutline_Search` has 0 external gameplay refs; the texture has 0 extracted external gameplay refs because it is material-internal.

**Required port handling:** use the real extracted/packed texture for SRS post-process bindings (bundle entry 1371 or the 512×1 white PNG); verify GNM sRGB sampling and opaque-white semantics; keep all 16 bindings on both PP materials and the default/opacity bindings; do not implement a procedural/placeholder fallback or report a missing texture. Next probe: none for asset recovery; PS4 outline-pass visual verification remains.

## 3. Rule 0010 (`DA_FamSkillItem_0010`) — disabled, content-less placeholder

- **Fam skill census:** 19 `DA_FamSkillItem_0001..0019`; `bIsEnabled` flag present only on **0005, 0010, 0016**, all `false`.
- **0010 properties (exact keys `bIsEnabled, SkillItemID, ItemName, Icon, SkillDataMap`; no `objects` key):**
  - `bIsEnabled:false`, `SkillItemID:10`, `ItemName = DA_LocalizeTextData_FamRule/SYS_01RUL_10_00`, `Icon = RuleIcon_10`.
  - One `EBCS_SkillType::ActiveSkill` entry: 3× `RuleIcon_10` icons, `SkillName` = `SYS_01RUL_10_00`, rank `"0"` with `SkillEffects: []` and `SkillDescriptionMain` = `SYS_01RUL_10_01`; `SkillVideo`, `SkillScript`, `ReactionScript`, `AfterCheerScript` all `null`.
  - No effect objects/abilities at all; package exists (`a81e0c82777b1aa6`).
- **Localization absence:** `DA_LocalizeTextData_FamRule.json` has 38 entries = `SYS_01RUL_PV_00/01` + 01..09 and 11..19 `_00/_01`; **only** `SYS_01RUL_10_00`/`_01` are absent from every extracted text table and appear 0 times (ASCII and UTF-16LE) in the executable.
- **Omission evidence:** `DA_MainGameRule.FamSkillItemDataAssets` has 18 entries and omits only 0010; no `DA_GameLevel_01..05` `FamSkillItems` pool contains 0010.
- **`CS_Battle_FamRule_Suggest` (`1236ccfeedffbc43`, 160 objects):** Switch object 93 inside If object 73 has 19 conditional cases keyed by `CBS_Condition_ArgInt {Key:"FamSkillID"}` with values **1..9 and 11..19** (no 10), plus unconditional default case object 58 (`CBS_Command_Case_18`, empty properties).
- **Disabled but real peers:** 0005 has `RequiredUnlockedSpecialDrinkCount:1`, loc `SYS_01RUL_05_00/01` ("Inferno Seven"), object 1 `BCS_SkillEffect_ActivateDirectorAbility_Fam → GA_FamSkillEffect_InfernoSeven`, is in the main list and **all five** GameLevel pools (weight 1.0, cost 50, scaling None). 0016 has `CutInCategory:Card`, loc `SYS_01RUL_16_00/01` ("Blind Shuffle"), object 1 → native `BCS_FamSkillAbility_BlindShuffleTricks` (registration `0x144cea9a0`), is in the main list and levels 04–05 (weight 1.5, cost 200).
- **RuleIcon_10:** package `075548bbb274c3e0`; texture inventory `extracted`, 704×436 `PF_DXT5`→`PF_R8G8B8A8`, PNG 61,405 B, SHA-256 `0efa39e6cac4654cce1c6602a33cc2d95a777cdaa0ddb216420601a35be0f0ef`; bundle entries[1311] `textures/art/prop/skill/texture/rule/ruleicon_10`, bc3 306,944 B, SHA-256 `0edf23f1a2cf881e78b104adf71f6867a50bf1979d7977209e8a2837df46d09e`. RuleIcon_05 similarly extracted (704×436, package `569aa45441e6ff9a`).
- **Deck:** `DA_FamSkillItem_Deck` has 20 `DeckItems` all `{SkillItemDataAsset:null, NeedRoundCount:0}`; runtime composition absent (b17.open.4 blocked).

**Required port handling:** keep 0010 blocked/excluded; never synthesize effects, ranks, videos, scripts, or `SYS_01RUL_10_00/01` text; do not add a Suggest case for FamSkillID 10; retain 0005/0016 data (effects, loc, main list, pools) and handle their disabled flag per the native filter finding below. Correct the stale `src/gameplay/rules/rules.h:202-212` comment (0005 is actually in levels 01–05) and `reports/tasks/g03.md`/`r03.md` notes. Next probe: `SelectRandomFamSkillItem` caller trace (below).

## 4. Legacy disabled skill placeholders `DA_SkillItem_0006/0007/0008` (confirmed)

- `analysis/gameplay/extracted/data/skill_items.json`: 21 `BCS_SkillItemDataAsset` assets = 18 `DA_SkillItemV2_*` (IDs 1–10, 101–104, 201–204; no `bIsEnabled` property) + 3 legacy disabled placeholders.
- Legacy fields (all `bIsEnabled:false`, `bIsSpecial:true`, Japanese literal strings, `SkillDataMap` keys `ActiveSkill` + `Immediately`, empty `RankDataMap`, no `objects`, no loc keys):

| Asset | ID | ItemName / SkillName (literal) | Icon | Package |
|---|---|---|---|---|
| `DA_SkillItem_0006` | 6 | 銀の鍵 / 魔法の扉を開く | `GUI_Item_KEY_SILVER_KARI` | `57c601368ae69803` |
| `DA_SkillItem_0007` | 7 | 金の鍵 / 幸運の扉を開く | `GUI_Item_KEY_GOLD_KARI` | `de990be5a87818f5` |
| `DA_SkillItem_0008` | 8 | ファムの鍵 / 何かの扉を開く | `GUI_Item_KEY_FAMROOM_KARI` | `785b7e08d609fcec` |

- **ID collisions:** legacy IDs 6/7/8 collide with enabled `DA_SkillItemV2_0006/0007/0008`; identity must include kind/class, not just SkillItemID.
- **Legacy icon packages/textures:** `GUI_Item_KEY_SILVER_KARI` (`859c96597e5ec947`, 300×300 `PF_DXT5`, PNG 22,290 B, SHA-256 `2703bf7f…`), `GUI_Item_KEY_GOLD_KARI` (`293019647d590840`, 31,568 B, `ed3b350b…`), `GUI_Item_KEY_FAMROOM_KARI` (`b3057b8a802110f3`, 20,860 B, `1790aa7a…`).
- **Reference surface:** zero external refs in `references_report.json`, zero refs in `DA_MainGameRule`; one inventory row each; each appears twice in `skill_items.json` (asset path + name). `DA_MainGameRule.CheckSkillItem = DA_SkillItemV2_0001`.
- **Current replacements (`key_items.json`, 3 `BCS_KeyItemDataAsset`):**
  - `DA_KeyItem_Gold` (`551972f607652045`): `KEY_GOLD`, loc `SYS_00KEY_02_00/01`, icon `Skillcard_GoldKey_KARI` (636×832 extracted), spot `KeyItemSpot01`.
  - `DA_KeyItem_Silver` (`e65960620a0e0c35`): `KEY_SILVER`, loc `SYS_00KEY_01_00/01`, icon `Skillcard_SilverKey_KARI` (636×832 extracted), spot `KeyItemSpot00`.
  - `DA_KeyItem_GoddessFragment` (`3996abcfa95057c3`): `KEY_GODDESS_FRAGMENT`, loc `SYS_00KEY_03_00/01`, spot `SpecialPoint00`, `UnlockDrinksOnFirstGrant=[DA_Drink_0120]`, `GrantOnFamDefeatedBy=DA_SkillItemV2_0009`.

**Required port handling:** never expose legacy 0006–0008 as selectable cards or enabled skills; keep only as archived legacy data (their 300×300 KARI icon textures are valid extracted assets); resolve key-item behavior through the three `DA_KeyItem_*` assets; keep current `find_enabled_skill_by_id` / `skill_card_is_selectable` legacy exclusion (matches native filter). Same open selection-path probe applies.

## 5. Native `bIsEnabled` filter — `BCS_PlayerProgressSubsystem`

**Chain (validated in the executable by the audit tool):**
1. Registration `0x144cfba40` (`BCS_PlayerProgressSubsystem`, `/Script/Bacchus`, class name UTF-16 @ `0x147919bd0`, record `0x78fb0b0`, class slot `0x148afe418`) has lea to ctor thunk `0x144d0f5c0` → `jmp 0x144d11460`.
2. Ctor `0x144d11460` lea @ `0x144d1147e` → vtable `0x14790b3c0`; slot index **85** @ `0x14790b668` = `0x144e0c060`.
3. `0x144e0c060` calls `0x144e06b10` at `0x144e0c141` (the only `.text` call site) after a guard call to the always-false helper.
4. `0x144e06b10` (span 0x7e2 bytes to `0x144e072f2`):
   - RIP-LEA xrefs to ASCII `"bIsEnabled"` @ `0x147392bc0` at `0x144e06c1b` and `0x144e06fac` (encoding `4c 8d 05`), followed by `mov edx, 0xa` (10-char FName) and call `0x141303e40` (property-name lookup).
   - Calls `BCS_SkillItemDataAsset::StaticClass` `0x144cff420` at `0x144e06f33` and `0x144e07194` (base class of `BCS_FamSkillItemDataAsset`).
   - Adds filtered assets via `0x144e03ff0` at `0x144e06ecb` and `0x144e0726a`.
   - Calls always-false `0x144480680` at `0x144e06c08` and `0x144e06f99` (likely editor-only guards, never taken in shipping; hypothesis).

**Finding (confirmed scope):** the subsystem's enabled-item container excludes `BCS_SkillItemDataAsset` subclasses with `bIsEnabled=false` — Fam 0005/0010/0016 and legacy skill 0006/0007/0008. Current port behavior (`find_enabled_skill_by_id`, `skill_card_is_selectable` legacy false, `fam_rule_eligible` rejects `!enabled`) is consistent with this container filter.

**Remaining unresolved scope:** `SelectRandomFamSkillItem` (`0x144d279a0`, helper `0x144df6c00` reads `[rbx+0x6b0]`/`[rbx+0x698]`) is not yet traced to determine whether it reads the filtered subsystem container or the raw `DA_GameLevel.FamSkillItems` pool. This matters because 0005/0016 are disabled yet serialized in the main list and level pools. Until traced, keep disabled Fam rules excluded from selection (conservative) and do not delete them from raw pool data. **Next probe:** disassemble/trace `0x144d279a0 → 0x144df6c00` and its callers; observe an original-build run where pools include 0005/0016.

## 6. The 20 Fam manifest gaps (classification, handling, next probe)

The exact gap strings, evidence, handling and owners are in `analysis/asset_gap_audit.json` → `fam_runtime_manifest_gaps.gaps[0..19]`. Summary:

| # | Topic | Classification / status | Required handling | Next probe | Owners |
|---|---|---|---|---|---|
| 0 | BP bodies/bytecode (`BP_BT0000`, `GA_MainGame_*`, anim BPs, widgets) | `runtime_behavior_inferred` / serialized defaults confirmed, bytecode undecoded | Use native/serialized condition semantics + request data; keep BP hooks blocked | UE5.8 BP bytecode decompile or runtime trace | p43, p09, p41, p38 |
| 1 | MediaPlayer/PaperZD/PaperFlipbook runtime | `engine_behavior_inferred` | Data-driven media/flipbook playback; engine parity pending | Verify engine semantics + PS4 playback | p43 |
| 2 | Chooser evaluator `fam_chooser_eval.py` (143 vectors) | `reimplemented_data_driven_self_tested` | Keep 143-vector parity incl. fallback `DA_FamAnim_Idle_A_00` | Run evaluator in PS4 sequence runtime | p43, p10 |
| 3 | Raw audio payloads; Voice selection | `payload_not_extracted` | Extract real 52 SoundWaves payloads; no synthesized audio | Decode Voice selection + payload extraction | p43 |
| 4 | `DA_FamSkillItem_Deck` 20 empty slots | `blocked_missing_runtime_data` | Keep empty/blocked; do not invent deck | Find deck-building code/save fixture | p10, p43 |
| 5 | Cut-in condition runtime inputs | `partially_resolved_contract` | Pass computed trick + table level via request hooks | Trace callers/save paths | p43, p38 |
| 6 | `CS_EVENT_060_00` absent | `dead_reference_confirmed` | DemoBuild false; unreachable; keep `060_01` | None | p08, p09 |
| 7 | BP bodies; animation playback/cut-in flow | `runtime_behavior_inferred` | Keep deterministic serialized sequence + hooks | BP bytecode/trace call order | p43, p09 |
| 8 | `FamTrickCutIn` entry If empty props | `resolved_native_default` | `cutin_movie_branch`: default simplifies to `computed_trick == None` (ctor `0x144d91800` writes Op=Equal, Value=None; base negate false) | None (caller trace = gap 5) | p43 |
| 9 | Trailing `FamTableLevel Value=4` no Op | `resolved_native_default` | `trailing_level_predicate`: default Op=Equal (ctor `0x144d916e0`) → table level == 4 | None (caller trace = gap 5) | p43 |
| 10 | 23/62 DAs Loop=UseMediaPlayerSetting | `resolved_runtime_default_with_override` | Default loop=false with `loop_source=media_player_setting_unresolved`; per-play override | Resolve actual MediaPlayer Loop default | p43 |
| 11 | Curve keyframes (6 assets, 13 keys) decoded | `data_decoded_not_evaluated` | Carry decoded curves/modifiers as data | Decode BP timeline callers/evaluation | p43 |
| 12 | PaperFlipbook pixels external | `data_driven_external_pixels` | Resolve real sprite textures via inventory/bundle + `texture_at()` | PS4 upload/render validation | p43, p06 |
| 13 | Fullscreen `T_FAM_RULE_CUTIN` movie | `runtime_interface_gap` | Emit request (chroma_key=true, wait=false); route via d11 or add layer; movie 1920×1080 24 fps 42f 1.749958 s 653,707 B sha `0e528c17…`, no audio | Implement/verify fullscreen layer on PS4 | p43, p41 |
| 14 | Trick cut-in SoundCue names only | `payload_not_extracted` | Map `FemmeTrick_Bottle/Rule/Card/Combo1/Combo2` to real SE payloads | Extract cue→wave mapping | p43 |
| 15 | Chooser row evaluation not run by PS4 sequence | `runtime_parity_gap` | Execute/verify parity evaluator in runtime or prove precomputed lists | Host/device parity validation | p43, p10 |
| 16 | Deck 20 empty slots (duplicate) | `blocked_missing_runtime_data` | Same as gap 4 | Same as gap 4 | p10, p43 |
| 17 | Rig transforms, mouth clips, DrinkerStatus thresholds | `serialized_defaults_only` | Carry serialized transforms/clip names/thresholds (AlcoholMax=15, LevelUpThreshold=5, offset max=2); no invented BP construction/lip-sync/transitions | Decode BP_BT0000 construction, lip-sync sampling, DrinkerStatus transitions | p43, p41 |
| 18 | `PlayFamAnimNoVoice`/`KeepCamera`/`PreloadFamAnim` flags | `request_metadata_only` | Carry `no_voice`/`keep_camera`/`tag` metadata only; no guessed behavior | Locate handlers/call sites and trace | p43, p09, p38 |
| 19 | Blocking in-scene cut-in 42f@24fps = 1.75 s | `documented_reconstruction` | Keep deterministic 1.75 s wait before trailing check/idle loop as reconstruction | Decode BP call order/wait semantics | p43 |

**Manifest headline checks:** 786 selected packages, 537 main assets, 189 event scripts, 72 animation DAs (62 media + 10 flipbook), 54 movies, 30 flipbooks (15 character/328 frames, 6 event_010/58 frames, 9 trick/42 frames), 52 audio waves (15 SE/37 Voice @48 kHz), 11 mouth clips, 2 chooser tables, 19 trick skill items, 9 cut-in entries — all match `fam_runtime_manifest.json`.

**b17 resolutions carried forward** (`fam_animations.json` `resolutions.items`): `b11.open.1_cs_event_060_00` resolved; `b11.open.2_cutin_condition_defaults` resolved; `b11.open.3_curve_key_data` resolved; `b11.chooser_semantics` resolved_inferred (143/143); `b11.binding.movies` resolved; `b11.binding.typeb_mapping` resolved; `b11.binding.flipbooks` resolved; `b11.binding.audio` resolved; `b11.open.4_deck_runtime_composition` blocked.

## 7. Stale claims to correct

| Location | Stale claim | Correction |
|---|---|---|
| `reports/tasks/g03.md:65` (U14), `:31` | Flags `CS_EVENT_060_00` missing and `T_SRS_G_NoGradient` not modeled | `CS_EVENT_060_00` is an unreachable dead reference (DemoBuild always false); `T_SRS_G_NoGradient` is real, extracted and packed (entry 1371). |
| `src/gameplay/search_collection.cpp:518-522` (U14) | Says `T_SRS_G_NoGradient` absent, requests flat gradient fallback; stool branch returns `missing_asset=true` + `EventScriptMissing` | NoGradient present; branch 0 unreachable; remove missing-asset outcome for the dead branch. |
| `src/gameplay/rules/rules.h:202-212` | Says `bIsEnabled` meaning unresolved / "NOT used to filter level fam pools"; says 0005 in levels 01–04 | Native filter found in `BCS_PlayerProgressSubsystem` (`0x144e06b10`); 0005 is in levels **01–05**, 0016 in 04–05; selection-path probe remains open. |
| `reports/tasks/r03.md:49` | `bIsEnabled` consumer unresolved | Consumer identified; scope limited to enabled-item container until `SelectRandomFamSkillItem` traced. |

## 8. Owner routing and peer cross-checks

- **p06 (agent-1):** NoGradient present (real white 512×1 texture; use it, no fallback); flipbook sprite/texture pixels (gap 12); correct g03 U14. Peer cross-check: agent-1 confirmed DemoBuild always-false and NoGradient is a real Texture2D "not missing, deliberately NoGradient".
- **p08 (agent-23):** `CS_EVENT_060_00` dead reference, search tree U14 correction, remove unreachable missing_asset path. Peer cross-check: agent-23 independently confirmed `CS_Battle_FamRule_Suggest` has no FamSkillID 10 case.
- **p09 (agent-4):** EventScript VM handling — keep `CS_EVENT_060_01` (called by `CS_EVENT_070_00`), do not alias 060_00, implement DemoBuild false short-circuit; BP bytecode gaps 0/7; command flag gap 18.
- **p10 (agent-12):** rule 0010/legacy/`bIsEnabled` rules handling; deck gaps 4/16; chooser parity gaps 2/15; fix `rules.h` comment.
- **p38 (agent-7):** native condition chains (DemoBuild/HasKey/PPS filter); ChobiScript/caller traces for gaps 0/5/6/8/9/18.
- **p41 (agent-28):** localization absence `SYS_01RUL_10_00/01` (do not invent UI text); widgets/BP gap 0; fullscreen movie layer gap 13; rig/mouth gap 17; SRS outline material presence.
- **p43 (agent-20):** Fam/skill runtime — rule 0010/legacy/enabled selection, deck, cut-in sequence, animation/media/flipbook/audio/chooser/curves/rig/command flags (all 20 manifest gaps).

## 9. Open blockers and next probes

1. **`bIsEnabled` selection path** — trace `SelectRandomFamSkillItem` (`0x144d279a0 → 0x144df6c00`) to decide filtered container vs raw level pool; keep 0005/0016 excluded until resolved (p10, p43, p38).
2. **Deck runtime composition** (gaps 4/16, b17.open.4) — cooked deck has 20 empty slots; need deck-building code or live/save fixture (p10, p43).
3. **Blueprint bytecode** (gaps 0/7) — BP_BT0000, GA_MainGame_*, animation BPs, widgets not decompiled (p43, p09, p41, p38).
4. **Engine runtime parity** (gaps 1/2/15/19) — MediaPlayer/PaperZD/PaperFlipbook semantics, chooser execution in PS4 runtime, 1.75 s cut-in wait reconstructed (p43, p10).
5. **Audio payloads & Voice selection** (gaps 3/14) — payloads not extracted; Voice selection unmapped (p43).
6. **Cut-in caller inputs** (gaps 5/8/9) — callers/save paths computing computed trick/table level not fully traced (p43, p38).
7. **Curve timeline evaluation** (gap 11) — 6 assets/13 keys decoded, not evaluated (p43).
8. **Fullscreen movie layer** (gap 13) — sequence runtime lacks dedicated fullscreen layer; playable via d11 `open_media_player` (p43, p41).
9. **Rig/lip-sync/DrinkerStatus** (gap 17) — BP construction/lip-sync sampling/transitions undecoded; serialized defaults carried (p43, p41).
10. **Command flag semantics** (gap 18) — PlayFamAnimNoVoice/KeepCamera/PreloadFamAnim metadata only (p43, p09, p38).

## 10. Verification performed

```
python tools/gameplay/asset_gap_audit.py
  WROTE analysis/asset_gap_audit.json: 154015 bytes, 266 checks passed, sha256=a81b2539bf9ea1fd956b7d316145609bf1f463e574b7d9f83bab68ab640e49ba
python tools/gameplay/asset_gap_audit.py --check
  OK analysis/asset_gap_audit.json matches generated output: 154015 bytes, 266 checks, sha256=a81b2539...
python tools/gameplay/validate_extracted.py
  checks passed: 11778
  OK: C:\dgps4-a40\repo\analysis\gameplay\extracted passed 11778 checks
python tools/gameplay/fam_b17_probe.py
  checks=133/133 failed=0
  native_conditions=4 constructors, 2 evaluators, 2 comparators; compare_op=133 checks total
  curves=6 chooser=143/143 bindings=movies:54 flipbooks:30 audio:52
```

No original game binaries/media were created or committed; the temporary re-extracted `T_SRS_G_NoGradient.png` (99 B) stayed outside the repo in the temp directory. PS4 runtime/render items are explicitly pending; no console PASS is claimed.

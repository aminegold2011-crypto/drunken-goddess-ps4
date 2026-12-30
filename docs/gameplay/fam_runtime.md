# Fam animation, trick cut-in and runtime contract

Task b11 mapped the Fam character assets; task b17 resolves the b11 open
questions against the original Windows UE 5.8 shipping build (never committed)
and adds reproducible probes. This document is the narrative companion to:

| Artifact | Size | SHA-256 |
| --- | ---: | --- |
| `analysis/gameplay/fam_animations.json` (generator v1.1.0, 604/604 checks) | 3,088,333 | `08ccdad2772c1af42df1886e4bf0f14226be2003a6ed883b9a8e5c3353ed3e7c` |
| `analysis/gameplay/fam_runtime_manifest.json` (`dgps4.fam-runtime.v1`) | 159,957 | `1e4317e8aba5b09a2948c5f8d318938cec53fc70e8b9879eb14d4fb388a19ace` |
| `tools/ue5/fam_animations_inventory.py` (v1.1.0) | 217,392 | `7ca2752d2a0a438862f054dad20d80863453308512d6f4f71615f37a348982a0` |
| `tools/gameplay/fam_b17_probe.py` | 54,415 | `3ea7b4b62c02cff1d4ba668cd5f09a69b6d109193a48655c6b51484728436ce5` |
| `tools/gameplay/fam_chooser_eval.py` | 31,207 | `73fc701c6e84570ab7f4cc18f9a2198b43cf8659a95f82aaf722e707f35adf48` |
| `tools/gameplay/build_fam_runtime_manifest.py` (runtime manifest reducer) | 22,412 | `ebe9950a1f50273dffb0592b98571c77376bffbbb6c992fd467016a8e803c614` |

Evidence levels used below: **confirmed** = observed in cooked assets or native
x86-64 code; **inferred** = derived from serialized rows/settings and checked
by a clean-room evaluator; **blocked** = absent from the shipping data.

## 1. Asset inventory kept from b11

- 786 unique packages (537 main + 189 event scripts - 21 overlap + 29 trick + 52
  audio), 72 `BCS_FamAnimationDataAsset` records (62 media-backed, 10
  flipbook-backed), 54 mp4 videos, 30 PaperFlipbooks, 158 sprites, 186
  textures, 11 mouth clips, 2 ChooserTables, 126 script assets, 19 skill items,
  9 trick cut-in entries, 52 SoundWave metadata records.
- b11 correction (confirmed): `DA_FamAnim_Idle_C_06_Loop` is **media-backed** by
  `T_FAM_STANDBY_A_TYPEC_06` (19 frames, 0.791667 s at 24 fps,
  `MediaPlayerOptions.loop=Enabled`). `DA_FamAnim_Idle_C_02` is the flipbook DA:
  `PF_FAM_STANDBY_A_TYPEC_02_FRONT`/`_BACK` (6+6 frames, 0.4 s, loop=true,
  keep_loaded=true).
- 3 animation DAs remain unreferenced by chooser or script path:
  `DA_FamAnim_Idle_A_01`, `DA_FamAnim_Idle_A_04`,
  `DA_FamAnim_STANDBY_A_TYPEA_CLOSE`.

## 2. Resolved b11 open questions

### 2.1 `CS_EVENT_060_00` is a dead reference (confirmed)

- Searched the complete IoStore catalogue (`analysis/iostore/packages.jsonl`,
  4,201 records = 4,179 uasset + 22 umap), the pak data rows
  (`analysis/pak/pak_entries.tsv`, 4,633 rows) and all 126 decoded script
  assets (`analysis/gameplay/event_scripts_decoded.json`): **0 matches** for
  `CS_EVENT_060_00`.
- The only reference is a dangling `CBS_Command_RunScript` path in
  `/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch` export 44
  (parent case export 20, `CBS_Command_Case_0`), targeting
  `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00`.
- The sibling `CS_EVENT_060_01` exists in IoStore and the decoded script set
  and is referenced by `CS_EVENT_070_00` export 43.
- Resolution: treat the target as dead in the shipping build; the script
  content is unrecoverable from cooked data. Recorded in
  `scripts.summary.run_script_targets_unresolved_details` and
  `resolutions.items[b11.open.1_cs_event_060_00]`.

### 2.2 Cut-in condition defaults and branch polarity (confirmed)

Native analysis in `tools/gameplay/fam_b17_probe.py` reads the PE sections of
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`, PE32+ AMD64) and disassembles the constructors, evaluators and
comparators needed to pin the missing serialized defaults.

| Condition | Cooked serialized props | Native default / explicit op | Predicate | Branch |
| --- | --- | --- | --- | --- |
| Entry If `BCS_ChobiCondition_FamTrickCutIn` | `{}` (no Op, Value or `bNegate`) | ctor `0x144d91800`: Op byte `+0x38=0` (`ECBS_CompareOp::Equal`), Value byte `+0x39=0` (`EBCS_FamTrickCutIn::None`); base ctor `0x14447e970` sets `bNegate +0x28=false` | `computed_trick == None` | ThenCommands plays fullscreen `T_FAM_RULE_CUTIN` (chroma_key=true, wait=false); ElseCommands runs the switch + `PlayFamTrickCutIn` |
| Switch case conditions (Bottle/Rule/Card) | explicit `Value` enum | equality switch on computed enum | `computed_trick == Bottle/Rule/Card` | single SE `FemmeTrick_Bottle/Rule/Card` |
| Default switch case combo If `FamTableLevel` | `Op=GreaterOrEqual`, `Value=4` | explicit op 5 (`GreaterOrEqual`) | `current_table_level >= 4` | `FemmeTrick_Combo2` else `FemmeTrick_Combo1` |
| Trailing root If `FamTableLevel` | `{"Value": 4}` (no Op) | ctor `0x144d916e0`: Op byte `+0x38=0` (`Equal`), Value dword `+0x3c=1` default overridden by serialized 4 | `current_table_level == 4` | ThenCommands plays `DA_FamAnim_Idle_C_06_Loop` (wait=false) |

Supporting native code:

- `BCS_ChobiCondition_FamTrickCutIn::Evaluate` at `0x144d91840` tail-jumps to
  `0x144d61630` (64-bit comparator) using jump table `0x144d6167c`.
- `BCS_ChobiCondition_FamTableLevel::Evaluate` at `0x144d91720` tail-jumps to
  `0x14448d300` (32-bit comparator) using jump table `0x14448d34c`.
- Both comparators map `ECBS_CompareOp` values 0..5 (`Equal`, `NotEqual`, `Less`,
  `LessOrEqual`, `Greater`, `GreaterOrEqual`) to `sete`, `setne`, `setl`,
  `setle`, `setg`, `setge`; out-of-range ops return false.
- Trick pair combiner `0x144dce340` maps up to two item category bytes (item
  `+0x154`) to `EBCS_FamTrickCutIn` 0..9 (`None=0`, `Bottle=1`, `Rule=2`,
  `Card=3`, `BottleBottle=4`, `BottleRule=5`, `BottleCard=6`, `RuleRule=7`,
  `RuleCard=8`, `CardCard=9`), corroborated by
  `analysis/gameplay/event_command_schema.json` (689,679 bytes, SHA-256
  `d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2`).

Consequences for the `CS_Battle_FamRule_CutIn` flow: after `Wait 0.33 s`, a
non-trick cut-in (`computed_trick == None`) plays the chroma-key fullscreen
movie `T_FAM_RULE_CUTIN`; a real trick (Bottle/Rule/Card pair) takes the Else
branch, picks the single/combo SE and plays `DA_FamTrickCutIn`, which maps the
9 enum keys to the 9 42-frame/24 fps/1.75 s `PF_FAM_TRICK_TYPE-*` flipbooks.
Afterwards, when the current table level is exactly 4, the trailing If starts
`DA_FamAnim_Idle_C_06_Loop` (the media-backed C_06 loop).

The manifest records this in `scripts.cutin_semantics.condition_semantics`,
`trick_sequence.cutin_flow.branch_note`,
`trick_sequence.summary.flow_summary.post_cutin_condition_note`, and
`playback.reconstruction_plan[5]`. Raw serialized tree properties are preserved
unchanged (`{}` and `{"Value": 4}`).

p72 moved these rules into the host runtime (`src/gameplay/fam_trick_rules.cpp`,
covered by the `gameplay.rule_vectors` fixture): the combiner
`combine_fam_trick_cutin_categories` mirrors `0x144dce340`, the entry check
`eval_fam_trick_cutin_condition` and trailing check
`eval_fam_table_level_condition` mirror the native evaluators and comparator
tables, and `select_fam_trick_cutin_sound` implements the exact single/combo
selection. `FamTrickCutInRequest` no longer accepts explicit branch/predicate
hooks; it carries only `selected_categories` (up to two skill items) and
`table_level`, both still supplied by untraced gameplay callers.

### 2.3 Curve keyframe data (confirmed)

`analysis/gameplay/extracted/data/curves.json` (4,081 bytes, SHA-256
`cd4ecc396caf96f7d9f12014c3b2444ae6b1c113b04068eacd2dac708f0fe885`) contains
all 6 curve assets and 13 `FRichCurveKey` records with `InterpMode`,
`TangentMode`, `TangentWeightMode`, `Time`, `Value`, `ArriveTangent`,
`ArriveTangentWeight`, `LeaveTangent`, `LeaveTangentWeight`.
`playback.curve_vectors` mirrors them keyed by asset name with `package_path`,
`class`, `curve_property`, `key_count` and exact `keys`.

| Curve | Class | Property | Keys |
| --- | --- | --- | ---: |
| `CurveFloat_GlassMoveToCenter` | CurveFloat | `FloatCurve` | 2 |
| `CurveFloat_WaitSelectedGlass_EmissivePlane` | CurveFloat | `FloatCurve` | 3 |
| `CurveFloat_WinItemDrop` | CurveFloat | `FloatCurve` | 2 |
| `CurveVector_CameraOffset_Drink` | CurveVector | `FloatCurves` | 3 |
| `CurveVector_FamAnim_DrinkStrong` | CurveVector | `FloatCurves` | 1 |
| `CurveVector_FamAnim_Idle_C_01` | CurveVector | `FloatCurves` | 2 |

Total 13 keys. The runtime manifest still carries curve modifiers as data only;
the C++ runtime does not yet evaluate these curves.

### 2.4 Chooser table semantics (inferred, evaluated)

`tools/gameplay/fam_chooser_eval.py` implements the serialized
`CT_MovieSource_Fam_V3` / `_Demo` `ChooserTable` semantics:

- Rows are evaluated in serialized order; the first row whose filter columns
  all match wins; no match returns the root fallback `DA_FamAnim_Idle_A_00`.
- Root `tags` column: `All` / `InputInRowValue` / `match_exact=false`
  (hierarchical GameplayTag containment). Idle subtable `tags` column: `Any` /
  `RowValueInInput` / `match_exact=true` (equality).
- `AlcoholCurrent` and `CurrentGameLevel` are inclusive `[min, max]` ranges with
  `bNoMin`/`bNoMax` unbounded flags and `bWrapInput=false`.
- `bIsMultipleOfTenRound` is `MatchAny` / `MatchFalse` / `MatchTrue`.
- Output column `CurrentPhase` writes the selected row's float value to
  `BCS_MainGameSubsystem.CurrentPhase` (fallback 0.0).
- Self-test: **143/143 vectors pass** (V3 124, Demo 19), 0 exact-only invariance
  mismatches. V3 root shape 17 rows, subtables 9/9/9/33/6/11/11/11/11; Demo root
  14 rows, subtables 3/3/3/21/2/3/3/3/3.

Sample CLI results:

| Query | Result | Path | Notes |
| --- | --- | --- | --- |
| V3 `Drink.Strong`, level 5, alcohol 36, bool false | `DA_FamAnim_Drink_Strong_B_00` | root 7 -> sub 7 | no fallback |
| V3 `Idle.Smile`, level 5, alcohol 999, bool true | `DA_FamAnim_STANDBY_A_TYPEA_02` | root 3 -> sub 18 | `CurrentPhase=0.0` |
| V3 `Idle.Unknown`, level 5, alcohol 0, bool false | `DA_FamAnim_Idle_A_00` | `[]` | fallback `root_unmatched` |
| Demo `FinalCheers`, level 1, alcohol 0, bool false | `DA_FamAnim_Idle_A_00` | `[]` | fallback `root_unmatched` |

The semantics are inferred from serialized column settings/rows, not executed
inside Unreal Engine; the clean-room evaluator is the reproducibility check.

## 3. Binding resolutions

### 3.1 Movies and media sources (confirmed)

- 54 `FileMediaSource` assets join 54 extracted mp4s 1:1 by path (bytes,
  sha256, decode/cross-checks pass; `movies.matched` 54/54).
- 62 media-backed animation DAs share 53 unique sources; 9 sources are shared
  by two DAs: `Drink_Weak_A_00` + `_NoVoice` (`T_FAM_DRINK_A_TYPEA_01`),
  `Drink_Final_C_00` + `Drink_Strong_C_00` (`T_FAM_DRINK_A_TYPEC_02`),
  `Idle_A_00..04` + `STANDBY_A_TYPEA_01..05`
  (`T_FAM_STANDBY_A_TYPEA_01..05`), `Idle_C_06` + `Idle_C_06_Loop`
  (`T_FAM_STANDBY_A_TYPEC_06`), `Idle_C_07` + `Result_Final_C_00`
  (`T_FAM_STANDBY_A_TYPEC_07`).
- `T_FAM_RULE_CUTIN` is the only media source not referenced by a Fam DA. It
  is referenced by `CS_Battle_FamRule_CutIn` export 2 (`PlayFullscreenMovie`,
  `chroma_key=true`, `wait=false`) and is 1920x1080 H.264 Main@L4.2, no audio,
  not faststart; the other 53 movies are 2560x1440 Main@L5.0 + AAC stereo and
  need the PS4 1080p L4.2 transcode.

### 3.2 `T_FAM_STANDBY_A_TYPEB_01` mapping (confirmed)

- Asset/package: `/Game/Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEB_01`.
- Serialized `FilePath`: `./Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEB.mp4`.
- The `FilePath` equals the pak-relative path (`virtual_path_matches_pak=true`),
  the extracted video manifest entry and the UCAS `media_source_ref`; bytes and
  SHA-256 match the pak mp4: 969,718 bytes, SHA-256
  `44ea0ca393b451ae0cc982f2d0420a8c4f545d6396858628ebbce03df7acbf39`,
  24 frames / 1.0 s, 2560x1440 Main@L5.0, AAC stereo.
- Referenced by `DA_FamAnim_Idle_B_00`. Resolution: map by the asset's
  `FilePath` virtual path, not by the `_01` asset-name stem; the only
  filename stem mismatch among the 54 sources is recorded in
  `movies.summary.mismatches`.

### 3.3 Flipbooks (confirmed)

- 30 PaperFlipbooks: character 15 (328 frames), event_010 6 (58 frames), trick
  9 (42 frames at 24 fps = 1.75 s each). 6 character flipbooks omit
  `FramesPerSecond` and use the 15 fps fallback.
- The 10 flipbook-backed Fam DAs reference 20 unique FRONT/BACK flipbooks and
  all resolve. The 9 `PF_FAM_TRICK_TYPE-*` flipbooks are referenced by
  `DA_FamTrickCutIn`; `PF_FAM_CHEERS_A_TYPEA` is the only flipbook with no
  reference from the dumped Fam DAs.

### 3.4 Audio (confirmed metadata)

- 52 SoundWaves at 48 kHz: 15 stereo SE + 37 mono Voice.
- 13/15 SE waves are referenced by EventScript `PlaySE` (`CloseFamDoor`,
  `Drinking`, `FamPunch`, `FemmeTrick_Bottle/Card/Combo1/Combo2/Rule`,
  `KeyPuke`, `LEVEL4_OVERKILL_PUKE_SE`, `OpenFamDoor`, `PaperPuke`,
  `SealFemme`). `CheersReaction` and `DrinkingReaction` have no direct `PlaySE`.
- 0/37 Voice waves are directly referenced by `PlaySE`; they use the
  dialogue/voice path. Scripts carry 74 distinct `PlaySE` names, so 61 names
  refer to non-Fam sound assets outside this 52-wave set.

## 4. Runtime contract and remaining unknowns

`analysis/gameplay/fam_runtime_manifest.json` is the compact input for the
C++17 host runtime (`src/gameplay/fam_manifest.cpp`, `fam_runtime.{h,cpp}`):
72 animations, 54 media sources, 30 flipbooks, the cut-in flow, 9 cut-in
entries, 19 skill items, `CT_MovieSource_Fam_V3` phase rows, and 20 `gaps`
entries (13 runtime gaps + 7 playback limitations). The b17 build updated the
gap/limitation texts with the resolved condition semantics and curve/chooser
status while keeping counts stable.

Still open / blocked:

- **Blocked:** `DA_FamSkillItem_Deck` runtime composition. The cooked asset has
  20 slots with `SkillItemDataAsset=None` and `need_round_count=0`; gameplay
  code/save data that fills the deck is not in the asset or dumps. Next step:
  inspect deck-building gameplay code or observe a live/save fixture.
- Blueprint/gameplay callers that supply the two selected skill categories and
  current `FamTableLevel` are not decompiled. Since p72 the C++ runtime no
  longer takes `cutin_movie_branch` or `trailing_level_predicate`: it computes
  the trick via the native combiner (`combine_fam_trick_cutin_categories`,
  `0x144dce340`), evaluates the entry and trailing predicates with the native
  evaluators (`eval_fam_trick_cutin_condition`,
  `eval_fam_table_level_condition`), and selects the SE with the native
  single/combo rules (`select_fam_trick_cutin_sound`). The request carries only
  `selected_categories` and `table_level`; see
  `docs/gameplay/search_scoring_fam_refactor.md`.
- Voice-clip selection inside the dialogue/voice system (37 waves) is not
  decoded, and raw audio payloads remain out of scope.
- `PF_FAM_CHEERS_A_TYPEA` has no serialized reference from the dumped Fam DAs;
  its runtime use (if any) is outside the dumped set.
- The C++ sequence runtime has not been executed inside Unreal or on PS4; the
  host tests use synthetic DGFV media fixtures and the shipped manifest.

## 5. Reproduction

From the repo root (PowerShell; originals stay in `C:\dgps4-cache\original`):

```powershell
# Typed dumps (see tools/ue5/fam_dump/README.md) -> %TEMP%\fam_*_typed.json
python tools\ue5\fam_animations_inventory.py `
  --typed-dir "$env:TEMP" --out analysis\gameplay\fam_animations.json
# bytes=3088333 sha256=08ccdad... validation=604/604 failed=0

python tools\gameplay\fam_b17_probe.py --json-out "$env:TEMP\fam_b17_probe.json"
# checks=133/133 failed=0

python tools\gameplay\fam_chooser_eval.py --json-out "$env:TEMP\fam_chooser.json"
# cases=143 passed=143 failed=0

python tools\gameplay\build_fam_runtime_manifest.py
python tools\gameplay\build_fam_runtime_manifest.py --check
```

The probe needs the original Shipping.exe (or `--exe PATH` / `DG_ORIGINAL_EXE`)
for the native condition disassembly; it never copies original binaries or
media into the repo.

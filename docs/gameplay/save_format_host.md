# Host save format loader/serializer (task p73)

Status: **host-verified** against the recovered UE 5.8 shipping-binary format and
live probe captures. PS4 hardware execution of the same serializers is
**console-PENDING** (no console hardware in this task; mount/save_io verification
belongs to p27/p65).

This document maps every byte written or read by the host persistence layer in
`src/save/` to exe evidence, probe captures or a labelled hypothesis:

| Layer | Code | Tests |
|---|---|---|
| GVAS container + tagged properties | `src/save/include/dg/save/gvas.hpp`, `src/save/src/gvas.cpp` | `test_bcs_save.cpp` (`gvas_*`) |
| Typed BCS save classes | `src/save/include/dg/save/bcs_save.hpp`, `src/save/src/bcs_save.cpp` | `test_bcs_save.cpp` (`typed_*`, `unknown_*`, `version_*`, `corrupt_*`, `enum_*`) |
| `GameUserSettings.ini` lossless doc + typed BCS settings | `src/save/include/dg/save/bcs_settings_ini.hpp`, `src/save/src/bcs_settings_ini.cpp` | `settings_ini_*`, `game_user_settings_gvas` |
| On-disk locations / PS4 root | `src/save/include/dg/save/bcs_paths.hpp`, `src/save/src/bcs_paths.cpp` | `paths_host_ps4_and_overrides` |
| Fixture generator (independent Python encoder) | `tools/save/gen_bcs_fixtures.py` | `--check` reproduces all 14 committed fixtures byte-for-byte |
| Host test runner | `tools/save/run_host_tests.py` | builds and runs the 4 test binaries |

Confidence labels used below: **confirmed** = observed in the shipping exe
disassembly or in bytes/state captured from the running original build;
**probable** = directly implied by confirmed bytes but the writer branch was not
single-stepped; **hypothesis** = plausible extension that has not been observed;
**console-PENDING** = host-tested only, awaits PS4 hardware evidence.

## 1. Evidence inventory

Original shipping executable:
`C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(image base `0x140000000`, so VAs below are file-independent RVA-style VAs).

| Evidence | What it proves |
|---|---|
| `C:\dgps4-a51\save_tomem.txt` / `save_mem_full.txt`, writer VA **`0x14289ad60`** | `SaveGameToMemory` builds the complete GVAS byte stream: header, class name, property list, terminator, 4-byte trailer. |
| `C:\dgps4-a51\save_load_full.txt`, loader VA **`0x142890130`** | Magic comparison against `0x53415647` ("GVAS") at `0x142890283`; file-version read/compare; header/property parsing; rejection paths. |
| `C:\dgps4-a51\save_slot_full.txt`, `SaveGameToSlot` VA **`0x1428b0590`** | Slot file contains the raw `SaveGameToMemory` bytes (no compression/outer envelope); header writer call. |
| `C:\dgps4-a51\load_slot_full.txt`, `LoadGameFromSlot` VA **`0x1428905b0`** | Slot load reads the raw `.sav` and hands it to the loader. |
| `C:\dgps4-a51\gvas_header.txt`, `hdr_ser.txt` | Header serializer VA **`0x1428a2480`** and helpers **`0x1412a15c0`**, **`0x1412a1690`**, **`0x1412fb1f0`** (custom-version set), **`0x1413bb4c0`**; header layout. |
| `C:\dgps4-a51\savepath_disasm.txt` | Legacy save directory scan/migration VA **`0x1461b0cf0`**: `%LOCALAPPDATA%/../LocalLow/AllianceArts/DrunkenGoddessReflux/*.sav`. |
| `C:\dgps4-a51\savepath2_disasm.txt` | Active save path VA **`0x1461b1090`**: `%LOCALAPPDATA%` + `..` + `LocalLow` + `AllianceArts` + `PUKEY_GODDESS_SHOT_TRICK` + `%s.sav`. |
| `C:\dgps4-a51\mappings_save.txt` | Usmap reflection shapes: `BCS_SaveGame` 46 props, `BCS_SearchSaveState` 12, `BCS_SearchSavedSoulAssignment` 2, `BCS_SearchSavedRabbitAssignment` 3, `BCS_SystemSaveGame` 2, `BCS_GameUserSettings` 18 (incl. super). |
| `C:\dgps4-a51\mappings_misc.txt`, `mappings_enums.txt` | `EBCS_Difficulty` (0 Normal, 1 Hard, 2 `EBCS_MAX`), `EBCS_TextSpeedType` (0 Slow, 1 Normal, 2 Fast, 3 Maximum, 4 `EBCS_MAX`), `EBCS_ScreenResolutionType`, `UGameUserSettings` shape. |
| `C:\dgps4-a51\tools_tmp\probe32.log` | Live `BCS_GameUserSettings` CDO raw values (defaults). |
| `C:\dgps4-a51\tools_tmp\probe33.log` | Live `/Script/Bacchus.BCS_SaveGame` and `/Script/Bacchus.BCS_SystemSaveGame` CDO raw bytes (defaults). |
| `C:\dgps4-a51\tools_tmp\probe34.js` / `probe34.log` | Loads default GVAS into an in-memory object via `0x142890130` and dumps `SearchState` at object `+0x280`: first bytes `00 01 00 00 ...` -> `bInProgress=false`, `bWin=true`; other fields zero/`None`. |
| `C:\dgps4-a51\tools_tmp\probe31.log`, `probe_out/p31_*.sav` | Original-loader tolerance observations: `FileVersion=4` accepted, `FileVersion=2` rejected, UE4 523 / UE5 1019 accepted, bad magic rejected, wrong class rejected, truncated rejected; system-save capture `p31_i_system_class.sav`; map/name probes. |
| `C:\dgps4-a51\probe_out\*.sav` (73 files) | Captured saves from the original build; hashes matched to fixtures in section 8. |
| `C:\dgps4-a51\probe_out` INI captures and logs | Observed `GameUserSettings.ini` section/key layout, `TextSpeedType=EBCS_TextSpeedType_*` spelling, Windows config path. |

The prior-wave docs `docs/gameplay/save_schema.md` and
`docs/architecture/save_schema_evidence.md` remain useful name/offset context,
but where they say "hypothesized" (e.g. int vs float for settings) this document
and `mappings_save.txt` supersede them with reflected property types.

## 2. GVAS container (`.sav`)

Every committed `.sav` is a raw UE 5.8 `GVAS` stream. The default
`bcs_savegame_default.sav` (1763 bytes) shows the exact shipping header; offsets
are identical across all classes up to the class-name FString:

| Offset | Size | Field | Value / wire form | Evidence |
|---|---:|---|---|---|
| `0x000` | 4 | Magic | ASCII `GVAS` (`47 56 41 53`, LE dword `0x53415647`) | loader compare at `0x142890283`; rejects mismatch (probe `g_badmagic` -> null). |
| `0x004` | i32 | `FileVersion` | `3` | loader file-version check (VA `0x142890130`); writer emits 3. Probe: 2 rejected, 4 accepted by original. |
| `0x008` | i32 | `UE4Version` | `522` (`0x20a`) | Loader/header writer (`0x1428a2480`); USB/package version. Probe `e_ue4_523` accepted by original. |
| `0x00c` | i32 | `UE5Version` | `1018` (`0x3fa`) | same; probe `f_ue5_1019` accepted. |
| `0x010` | u16 | `EngineMajor` | `5` | header writer helpers `0x1412a15c0`/`0x1412a1690`; bytes pinned in captures. |
| `0x012` | u16 | `EngineMinor` | `8` | same. |
| `0x014` | u16 | `EnginePatch` | `4` | same. |
| `0x016` | u32 | `EngineChangelist` | `58902052` (`0x0382c624`) | same. |
| `0x01a` | FString | `EngineBranch` | `++UE5+Release-5.8` (len `18`, 22 bytes total, ends `0x030`) | saved header bytes at `0x1a`; matches UE 5.8 branch string. |
| `0x030` | i32 | `CustomVersionFormat` | `3` | header serializer; host refuses anything else. |
| `0x034` | i32 | `CustomVersionCount` | `83` (`0x53`) | captured default header; count check bounded by remaining bytes. |
| `0x038` | 83 × 20 | `CustomVersions[]` | each entry = 16 raw GUID bytes + i32 version; total `1660` bytes ending `0x6b4` | computed by `0x1412fb1f0` / `0x1413bb4c0` call path; full list pinned in `default_gvas_header()` and `gen_bcs_fixtures.py`. First entry: GUID `22d5549c be4f26a8 46072194 d082b461`, version 44. |
| `0x6b4` | FString | `SaveGameClassName` | `/Script/Bacchus.BCS_SaveGame` (len `29`, 33 bytes) or `/Script/Bacchus.BCS_SystemSaveGame` (len `35`, 39 bytes) or `/Script/Bacchus.BCS_GameUserSettings` | loader reads class name into the object; wrong class rejected by original (`h_badclass` -> null) and by host (`KindMismatch`). |
| after class | u8 | leading byte | observed `0x00` | present in every captured writer output; semantics not identified (probable UE object/class serialization flag). Preserved verbatim as `class_leading_byte`; host does not require 0 on parse but default writer emits 0. |
| next | var | Property list | repeated tagged properties terminated by FString `"None"` (`05 00 00 00 4e 6f 6e 65 00`) | writer/loader property loop; loader entry point `0x142890130`. |
| end | 4 | Trailer | `00 00 00 00` (default file: `0x6df..0x6e2`) | writer emits 4 zero bytes after `None`; host requires exactly 4 trailing bytes and preserves them (`GvasDocument::trailer`). |

Default-file arithmetic: `0x038 + 83*20 = 0x6b4`; class string `0x6b4 + 33 = 0x6d5`;
leading byte at `0x6d5`; `None` at `0x6d6..0x6de`; trailer `0x6df..0x6e2`;
total `0x6e3 = 1763` bytes.

### 2.1 FString wire form (`confirmed`)

`i32 length` followed by data:

* `length == 0`: empty string, no bytes follow.
* `length > 0`: `length` ANSI bytes including the trailing NUL (so the FString
  for `"None"` is `len=5`, `4e 6f 6e 65 00`).
* `length < 0`: `-length` UTF-16LE code units including the NUL terminator
  (e.g. a non-ASCII label). The codec keeps the raw `length`/`bytes` pair so
  parse -> serialize is byte-exact for both encodings
  (`gvas_additional_kinds_and_utf16`). A host test expectation that mis-added
  the NUL was corrected during p73 (`test_bcs_save.cpp`, `café` case: length
  `-5` code units including NUL, not `-4`).

### 2.2 Tagged property grammar (`confirmed`)

```
FString property_name
TypeTree type_tree          // FString type_name; i32 child_count; child trees recursively
i32 declared_payload_size
u8 tag_byte
u8 payload[declared_payload_size]
```

Captured examples from `bcs_savegame_scalars.sav` (first property at `0x6d6`):

| Property | TypeTree | Size | Tag | Payload |
|---|---|---|---:|---:|---|
| `SaveDataVersion` | `IntProperty` (0 children) | 4 | `0x00` | `03 00 00 00` |
| `bChallengeBattleUsesLevel4` | `BoolProperty` (0 children) | 0 | `0x10` | *(none)* |
| `UnlockedDrinkIDs` | `ArrayProperty -> [IntProperty]` | 16 | `0x00` | `count=3` + 3 × i32 `1,2,3` |
| `Difficulty` | `EnumProperty -> [EBCS_Difficulty -> [/Script/Bacchus], ByteProperty]` | 26 | `0x00` | FString `EBCS_Difficulty::Hard` (len 22 + NUL = 23 bytes) |
| `LastSavedTime` | `StructProperty -> [DateTime -> [/Script/CoreUObject]]` | 8 | `0x08` | i64/`FDateTime` ticks `0x0123456789ABCDEF` |

`BoolProperty` carries its value in the tag byte (`0x10` true, `0x00` false) and
declares size 0. Native `DateTime` and `IntPoint` struct payloads are emitted
with tag byte `0x08` (8 raw ticks, or two i32 coordinates); all other observed
property tags are `0x00`.

### 2.3 Modeled property kinds and payloads

| Kind | TypeTree shape | Payload | Evidence |
|---|---|---|---|
| `IntProperty` | leaf | i32 (4) | `SaveDataVersion`, etc. in captures; mappings |
| `UInt32Property` | leaf | u32 (4) | generic UE scalar support; tested synthetic |
| `Int64Property`/`UInt64Property` | leaf | 8 bytes | generic UE scalar support; tested synthetic |
| `FloatProperty`/`DoubleProperty` | leaf | f32/f64 | `DialogueTextSpeedScale` is `FloatProperty` in mappings |
| `StrProperty` | leaf | FString | `CultureName` in `bcs_system_culture.sav` |
| `NameProperty` | leaf | FString | `SpotName`/`SoulID` in `bcs_savegame_soul_array.sav`; `AcquiredSoulCounts` keys |
| `EnumProperty` | `EnumProperty -> [EnumName -> [Package], ByteProperty]` | FString `EnumName::Member` | `Difficulty` capture; `EBCS_Difficulty::Hard` |
| `StructProperty` native `DateTime` | `StructProperty -> [DateTime -> [/Script/CoreUObject]]` | u64 ticks (8) | `LastSavedTime` capture; tag `0x08` |
| `StructProperty` native `IntPoint` | `StructProperty -> [IntPoint -> [/Script/CoreUObject]]` | two i32 (`X`,`Y`) | `BorderlessRenderResolution` mapping type; INI `(X=..,Y=..)`; GVAS test |
| `StructProperty` custom `BCS_*` | `StructProperty -> [StructName -> [/Script/Bacchus]]` | nested tagged property list + FString `"None"` | `SearchState` in `bcs_savegame_search_state.sav` |
| `ArrayProperty` | `ArrayProperty -> [ElemType]` | i32 count + elements; scalar elements untagged; `StructProperty` elements are tagged property lists each ending in `"None"` | `UnlockedDrinkIDs`; `SoulAssignments` in `bcs_savegame_soul_array.sav` |
| `MapProperty` | `MapProperty -> [KeyType, ValueType]` | i32 removedCount + i32 entryCount + entries (`key`, `value`); removed keys come first (`removedCount=0` in captures) | `EachRoundWinCounts` (Int->Int) in `bcs_savegame_map_int_int.sav`; `AcquiredSoulCounts` (Name->Int) in `bcs_savegame_map_name_int.sav` |

Array-of-struct note: captured `SoulAssignments` element emits both fields
(`SpotName="None"`, `SoulID="None"`) even though they equal class defaults; the
typed writer mirrors that (`emit_soul_element`/`emit_rabbit_element`).
Array count sanity: parser rejects negative counts and counts exceeding the
remaining input bound (`ParseError`), tested with a mutated huge count and with
truncated payloads.

### 2.4 Unknown / forward properties (`confirmed` behaviour, host policy explicit)

* A modeled container property whose value type is not modeled (unknown scalar
  or complex type tree) is preserved as raw payload bytes with
  `GvasProperty::unknown_type = true`; `GvasDocument::has_unknown_properties()`
  reports it. Serialization writes the raw payload verbatim and recomputes the
  declared size from those bytes.
* A **known type with an unknown name** in a typed class (e.g. a forward
  `FutureFlag` `BoolProperty` inside `BCS_SaveGame`) is kept in the typed
  `*File::unknown_properties` vector, appended after the known properties on
  write, and reported through `unknown_fields` as
  `"<Class>.<Name> (<PropertyType>)"` e.g. `BCS_SaveGame.FutureFlag (BoolProperty)`.
* Nested unknowns are preserved and reported with their path
  (`BCS_SaveGame.SearchState.FutureNested (IntProperty)`), and array-element
  unknowns are reported without the class prefix
  (`FutureElementBonus (IntProperty)`). Documented so consumers can match text.
* Unknown **enum members** are not silently kept: load/save returns
  `ErrorCode::ValidationFailed` (e.g. `EBCS_Difficulty::Nightmare` or a bare
  `Hard` without `Enum::`). This prevents guessing semantics for a newer enum.
* `load_*_file` + `save_*_file` (and `load_*` + `save_*` with extra properties)
  round-trip `bcs_savegame_unknown_field.sav` byte-for-byte, including after
  editing a known field.

## 3. Typed BCS classes

All typed property order follows the reflected schema order in
`mappings_save.txt` (which is also the order observed in captured writer output).
Defaults come from live CDO probes (`probe32/33/34`).

### 3.1 `BCS_SaveGame` (`/Script/Bacchus.BCS_SaveGame`, slot `GameData`)

46 properties. Canonical serializer rules (`confirmed` from captures, mirrored in
`bcs_savegame_to_properties`):

* scalar/bool/name/enum/DateTime/struct properties equal to their class default
  are omitted;
* empty arrays and maps are omitted;
* array-of-struct elements emit all fields regardless of defaults;
* maps preserve insertion/wire order (`BcsMap` is vector-backed, not sorted);
* non-empty properties are emitted in schema order.

| # | Property | Type | Default | Notes |
|---:|---|---|---|---|
| 0 | `SaveDataVersion` | Int | 0 | captures carry 3; host supports 0..3 and refuses >3 |
| 1 | `ClearRoundIndex` | Int | 0 | |
| 2 | `GameLevel` | Int | 1 | probe33 raw `01000000` |
| 3 | `LevelWinCount` | Int | 0 | |
| 4 | `ChallengeMaxStartedInternalLevel` | Int | 1 | probe33 |
| 5 | `ChallengeBattleRound` | Int | 0 | |
| 6 | `bChallengeBattleUsesLevel4` | Bool | false | |
| 7 | `ChallengeBGMGameLevel` | Int | 0 | |
| 8 | `EachRoundWinCounts` | Map<Int,Int> | empty | capture `map_int_int`; map payload removedCount=0 |
| 9 | `UnlockedDrinkIDs` | Array<Int> | empty | capture `scalars` |
| 10 | `CurrentSkillItemIDs` | Array<Int> | empty | |
| 11 | `SkillItemRanks` | Map<Int,Int> | empty | |
| 12 | `SeenSkillRanks` | Map<Int,Int> | empty | |
| 13 | `AchievedEndingIDs` | Array<Int> | empty | |
| 14 | `EndingIDsReachedThisRun` | Array<Int> | empty | |
| 15 | `bHasSeenFamRuleSuggest` | Bool | false | |
| 16 | `bHasSeenDrinkDeckHelp` | Bool | false | |
| 17 | `bHasSeenFirstPlayHelp` | Bool | false | |
| 18 | `bHasSeenLevelHelp` | Bool | false | |
| 19 | `bHasSeenFamTrickHelp` | Bool | false | |
| 20 | `bHasAcquiredRabbitMemo` | Bool | false | |
| 21 | `AcquiredTipIDs` | Array<Name> | empty | |
| 22 | `ReadTipIDs` | Array<Name> | empty | |
| 23 | `SeenPaintingIDs` | Array<Name> | empty | |
| 24 | `bHasPressedChallengeButton` | Bool | false | |
| 25 | `bFamInRoom` | Bool | false | |
| 26 | `bFamRoomMorningTalkPending` | Bool | false | |
| 27 | `OneNightCount` | Int | 0 | |
| 28 | `bHasWonAgainstFam` | Bool | false | |
| 29 | `AlcoholMax` | Int | 0 | |
| 30 | `PersistentAlcoholMaxBonus` | Int | 0 | |
| 31 | `Coins` | Int | 0 | |
| 32 | `LP` | Int | 0 | |
| 33 | `InitialActiveTrickCount` | Int | 0 | |
| 34 | `PlayerLevel` | Int | 1 | probe33 |
| 35 | `TotalXP` | Int | 0 | |
| 36 | `Difficulty` | Enum<EBCS_Difficulty> | Normal | value string `EBCS_Difficulty::Normal/Hard`; non-default emits EnumProperty |
| 37 | `RunAlcoholConsumed` | Int | 0 | |
| 38 | `bBarDrinkBonusPending` | Bool | false | |
| 39 | `LastSavedTime` | Struct<DateTime> | 0 ticks | tag `0x08`, 8-byte ticks |
| 40 | `AcquiredSoulCounts` | Map<Name,Int> | empty | capture `map_name_int` |
| 41 | `OwnedKeyItemIDs` | Array<Name> | empty | |
| 42 | `EverAcquiredKeyItemIDs` | Array<Name> | empty | |
| 43 | `PendingNextRoundSoulIDs` | Array<Name> | empty | |
| 44 | `RecentAcquiredSoulIDs` | Array<Name> | empty | |
| 45 | `SearchState` | Struct<`BCS_SearchSaveState`> | default state | nested tagged list + `None` |

Default object serializes to zero properties -> the 1763-byte fixture that
matches 35 original-build captures.

### 3.2 `BCS_SearchSaveState` (nested struct, 12 properties)

| Property | Type | Default |
|---|---|---|
| `bInProgress` | Bool | false |
| `bWin` | Bool | **true** (probe34 `00 01` at `SearchState+0`) |
| `PlayerAlcohol` | Int | 0 |
| `FamAlcohol` | Int | 0 |
| `RemainingSearchCount` | Int | 0 |
| `MaxSearchCount` | Int | 0 |
| `SoulAssignments` | Array<Struct `BCS_SearchSavedSoulAssignment`> | empty |
| `RabbitSpotName` | Name | `"None"` |
| `bRabbitFound` | Bool | false |
| `RabbitAssignments` | Array<Struct `BCS_SearchSavedRabbitAssignment`> | empty |
| `bFamRoomDocumentsRead` | Bool | false |
| `bBarDrinkUsed` | Bool | false |

Nested element schemas (mappings):

* `BCS_SearchSavedSoulAssignment`: `SpotName` Name (`"None"`), `SoulID` Name (`"None"`).
* `BCS_SearchSavedRabbitAssignment`: `SpotName` Name (`"None"`), `MemoID` Name (`"None"`), `bFound` Bool (false).

Canonical emission: when `SearchState` is non-default, only non-default fields
are emitted (e.g. `bcs_savegame_search_state.sav` emits `bInProgress=true`,
`PlayerAlcohol=15`, `FamAlcohol=20`, `MaxSearchCount=5`; `bWin` default true is
absent). Soul/rabbit array elements always emit every field in schema order
(`bcs_savegame_soul_array.sav`: `SpotName=None`, `SoulID=None`). If nested
unknown fields are attached, they are appended after known struct fields and
surfaced in `unknown_fields`.

### 3.3 `BCS_SystemSaveGame` (`/Script/Bacchus.BCS_SystemSaveGame`, slot `SystemData`)

| Property | Type | Default |
|---|---|---|
| `SaveDataVersion` | Int | 0 |
| `CultureName` | Str | `""` |

Default file is 1769 bytes (class-name string is 6 bytes longer than
`BCS_SaveGame`). `bcs_system_culture.sav` carries `SaveDataVersion=3` and
`CultureName="en-US"`. `SaveDataVersion > 3` is refused with
`UnsupportedVersion` on both load and save; negative is `ValidationFailed`.

### 3.4 `BCS_GameUserSettings` (GVAS view, 18 properties)

Used if settings are carried as a GVAS object (same codec); the on-disk Windows
settings file is the INI described in section 5.

| Property | Type | Default | Observed in INI? |
|---|---|---|---|
| `TextSpeedType` | Enum<`EBCS_TextSpeedType`> | Normal (1) | yes (16 observed keys) |
| `SoundVolumeMaster` | Int | 100 | yes |
| `SoundVolumeBGM` | Int | 100 | yes |
| `SoundVolumeSE` | Int | 100 | yes |
| `SoundVolumeVoice` | Int | 100 | yes |
| `LookSensitivityMouse` | Int | 3 | yes |
| `LookSensitivityGamepad` | Int | 3 | yes |
| `bSpecialScreenEffect` | Bool | true | yes |
| `SearchFieldOfView` | Int | 80 | yes |
| `SearchMoveSpeedPercent` | Int | 100 | yes |
| `bInvertLookYMouse` | Bool | false | yes |
| `bInvertLookYGamepad` | Bool | false | yes |
| `MoveKeyPreset` | Name | `"WASD"` | yes |
| `BorderlessRenderResolution` | Struct<IntPoint> | (0,0) | yes (`(X=0,Y=0)`) |
| `DialogueTextSpeedScale` | Float | 1.0 | **no** (GVAS-only unless present in INI) |
| `bDialogueIgnoreUserTextSpeed` | Bool | false | **no** (GVAS-only unless present) |
| `bBacchusDefaultsApplied` | Bool | true | yes |
| `bMoveKeyPresetInitialized` | Bool | true | yes |

The GVAS typed serializer omits default-valued fields and emits enums as
`EBCS_TextSpeedType::<Member>`. Defaults match probe32 raw CDO bytes:
`TextSpeedType=01`, volumes `0x64`, sensitivity `03`, `bSpecialScreenEffect=01`,
FOV `0x50`, speed `0x64`, inverts `00`, `MoveKeyPreset` FName `WASD`,
resolution 8 zero bytes, `DialogueTextSpeedScale=0x3f800000` (1.0f),
`bDialogueIgnoreUserTextSpeed=00`, `bBacchusDefaultsApplied=01`,
`bMoveKeyPresetInitialized=01`.

### 3.5 Enum spellings

| Enum | Members | GVAS value | INI value |
|---|---|---|---|
| `EBCS_Difficulty` | 0 Normal, 1 Hard (2 = `EBCS_MAX` sentinel) | `EBCS_Difficulty::Normal`, `EBCS_Difficulty::Hard` | `EBCS_Difficulty_Normal`/`..._Hard` (**hypothesis**, not observed in an original INI); reader also accepts `::` and bare member |
| `EBCS_TextSpeedType` | 0 Slow, 1 Normal, 2 Fast, 3 Maximum (4 = `EBCS_MAX`) | `EBCS_TextSpeedType::<Member>` | `EBCS_TextSpeedType_Slow`/`Normal`/`Fast`/`Maximum` (observed `EBCS_TextSpeedType_Fast` in captured INI) |

`EBCS_MAX` sentinels are rejected as values (`ValidationFailed`).

## 4. Version, error and corruption policy

Host policy is intentionally stricter than the original loader where the
original tolerates newer containers:

| Situation | Original loader (probe31) | Host (`parse_gvas` / typed loaders) |
|---|---|---|
| Magic != `GVAS` | rejects (`g_badmagic` -> null) | `ErrorCode::InvalidEnvelope` |
| `FileVersion < 3` (e.g. 2) | rejects (`d_ver2` -> null) | `UnsupportedVersion` |
| `FileVersion > 3` (e.g. 4) | tolerates (`c_ver4` saved 1763 B) | **`UnsupportedVersion`** (strict host policy; writer always 3) |
| `CustomVersionFormat != 3` | not probed | `UnsupportedVersion` |
| `UE4Version < 522` / `UE5Version < 1018` | not probed lower | `UnsupportedVersion` |
| `UE4Version=523` / `UE5Version=1019` | tolerates | accepted (`>=` threshold) |
| Wrong class name for typed file | rejects (`h_badclass` -> null) | `KindMismatch` |
| Truncated header/body/trailer | rejects (`j_truncated` -> null) | `ParseError` (`InvalidEnvelope` if cut before 4 magic bytes) |
| Extra bytes after 4-byte trailer | n/a | `ParseError` |
| Declared payload size/count out of bounds | loader guards | `ParseError` (tested with huge array count, payload truncations at 16 cut points) |
| `SaveDataVersion > 3` (e.g. 4) | not probed | `UnsupportedVersion` on load and save |
| `SaveDataVersion < 0` | n/a | `ValidationFailed` |
| Duplicate known property | n/a | `ParseError` |
| Known property with wrong type (e.g. bool `SaveDataVersion`, str `GameLevel`) | n/a | `KindMismatch` |
| Unknown enum member | n/a | `ValidationFailed` |
| Unknown property name/type | would be skipped/ignored by game logic | preserved verbatim + reported explicitly (section 2.4) |

The generic `parse_gvas` runs first, so a future `SaveDataVersion=4` file is
still syntactically readable as a `GvasDocument` while the typed loader refuses
it; the future fixture's header/generic parse is covered by tests.

`bcs_savegame_future_data_version.sav` modifies only the property, so a generic
document parse succeeds and `load_bcs_savegame` fails with `UnsupportedVersion`.
`bcs_savegame_file_version4.sav` fails even at `parse_gvas` with
`UnsupportedVersion` (and typed system load also refuses it).

## 5. `GameUserSettings.ini`

Observed original path (Windows):
`%LOCALAPPDATA%/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/GameUserSettings.ini`.

The document model (`IniDocument`) is line-based and lossless:

* line kinds: blank, comment (`;` or `#` after optional whitespace), section
  `[Name]`, key-value `Key=Value` (split at first `=`; key trimmed, value raw
  after `=`);
* every line keeps its exact text and exact EOL (`\r\n`, `\n`, `\r`, or empty);
  untouched lines are emitted verbatim, modified keys regenerate `key=value`
  with the existing line's EOL;
* `newline` is auto-detected from the first line (`\r\n` default);
* strict parse: any other non-blank line -> `ErrorCode::ParseError` including
  the 1-based line number (tested with `game_user_settings_corrupt.ini` line 3);
* `find`/`get` return the first matching key in the section;
* `set` updates the first matching key in an existing section (fails if the key
  or section is missing or value contains a newline);
* `add_key` inserts after the last key-value of an existing section, or appends
  a new section (with blank-line separation) when `add_section=true`;
* `keys` lists keys in file order; `serialize()` is byte-exact for untouched
  documents.

Typed BCS section: `[/Script/Bacchus.BCS_GameUserSettings]`, 16 observed keys
in this on-disk order:

```
TextSpeedType=EBCS_TextSpeedType_<Member>
SoundVolumeMaster=<int>          SoundVolumeBGM=<int>
SoundVolumeSE=<int>              SoundVolumeVoice=<int>
LookSensitivityMouse=<int>       LookSensitivityGamepad=<int>
bSpecialScreenEffect=<True|False>
SearchFieldOfView=<int>          SearchMoveSpeedPercent=<int>
bInvertLookYMouse=<True|False>   bInvertLookYGamepad=<True|False>
MoveKeyPreset=<name>             BorderlessRenderResolution=(X=<int>,Y=<int>)
bBacchusDefaultsApplied=<True|False>
bMoveKeyPresetInitialized=<True|False>
```

Rules:

* Reading (`bcs_game_user_settings_from_ini`): if the section is absent, return
  class defaults (no error); missing keys keep defaults; malformed values
  (non-int, non-bool, bad enum, bad `(X=..,Y=..)`, non-finite float) return
  `ValidationFailed` naming the key. Keys in the section outside the 18 BCS
  properties (e.g. the two GVAS-only keys or a forward field) are reported in
  `unknown_keys` and left untouched in the document.
* Writing (`apply_bcs_game_user_settings_to_ini`): on an **empty** document
  with `create_if_missing=true` it emits the observed fresh-install layout via
  `write_fresh_bcs_game_user_settings_ini`: `;METADATA`, `[ScalabilityGroups]`
  (12 keys), `[/Script/Bacchus.BCS_GameUserSettings]` (16 BCS keys + 42
  inherited `UGameUserSettings` keys incl. repeated benchmark step keys),
  `[/Script/Engine.GameUserSettings]` (1 key),
  `[/Script/Bacchus.BCS_UserSettingsSubsystem]` (1 key), all CRLF with a
  trailing blank line (81 lines, 72 key lines). Machine/run-derived values come
  from the optional `FreshSettingsIniRuntime*` (neutral defaults when null);
  `write_fresh_settings_ini` (Python) / `write_fresh_bcs_game_user_settings_ini`
  (C++) refuse a non-empty document with `ValidationFailed`. On a **non-empty**
  document it updates/adds the 16 observed keys in the order above inside the
  existing section; if the section is absent and `create_if_missing=true`,
  appends it with those 16 keys. Inherited engine keys (`ResolutionSizeX/Y`,
  `FullscreenMode`, etc.), `[ScalabilityGroups]`,
  `[/Script/Engine.GameUserSettings]`, `[/Script/Bacchus.BCS_UserSettingsSubsystem]`,
  comments and all other lines stay untouched. `DialogueTextSpeedScale` and
  `bDialogueIgnoreUserTextSpeed` are written **only** if the INI already
  contains them (they are absent from the observed original file).
* The typed reader reports every unknown key line in file order (repeated
  `LastCPUBenchmarkSteps`/`LastGPUBenchmarkSteps` each count: 42 entries on a
  fresh document, 35 distinct names) and keeps the first occurrence for
  duplicate BCS keys (matching the C++ reader).
* Live original Windows boot captures: boot1 2232 B sha256 `270902ab...`,
  boot2 `5065f731...`, boot3 2231 B `b81a52d1...` (all 4 sections / 72 keys /
  81 CRLF lines / trailing blank; boot1/2/3 differ only in the 11 benchmark
  lines). The runtime-parameterized fresh writer reproduces all three
  byte-exact; the neutral default output is 2197 B sha256
  `a7f18248760456c8c66a95d2f9884d6f8e347dc69bdf029bad20c2c9122c509e`.
* The committed `game_user_settings.ini` fixture (1386 B, 51 lines, CRLF) is a
  synthetic document mirroring the observed section/key layout, including
  `[ScalabilityGroups]` and the other sections, with non-default test values
  (e.g. `TextSpeedType=EBCS_TextSpeedType_Fast`, `SoundVolumeMaster=80`,
  `ResolutionSizeX=1280`). `game_user_settings_minimal.ini` (124 B, LF) tests
  defaults/missing keys; `game_user_settings_corrupt.ini` (74 B, LF) tests
  strict-parse rejection at line 3. The CRLF fixture is exempted from LF
  normalization via `src/save/tests/fixtures/** -text` in `.gitattributes`.

## 6. Paths and slots

| Item | Host value / rule | Evidence |
|---|---|---|
| Active save dir | `%LOCALAPPDATA%/../LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK` | VA `0x1461b1090` builds `LOCALAPPDATA` + `..` + `LocalLow` + `AllianceArts` + project name; probe captures under `probe_out`. |
| Save file | `<save_root>/<slot>.sav` | `%s.sav` format in `0x1461b1090`; raw GVAS bytes. |
| Legacy save dir | `%LOCALAPPDATA%/../LocalLow/AllianceArts/DrunkenGoddessReflux` | scan/migration at VA `0x1461b0cf0`. Exposed as `legacy_save_root`; host path builder does not auto-migrate. |
| Settings file | `%LOCALAPPDATA%/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/GameUserSettings.ini` | recovered config path / captured INI. |
| Slots | `GameData` (BCS_SaveGame), `ChallengeData` (challenge save; slot string at object `+0x408`), `SystemData` (BCS_SystemSaveGame) | `GameData` at BCS_PlayerProgressSubsystem object `+0x3f8`; `ChallengeData` at `+0x408`; `SystemData` used with `SaveGameToSlot` (VA `0x1428b0590`) call sites. |
| Host overrides | `DG_SAVE_DIR` overrides save root; `DG_CONFIG_DIR` overrides full INI path; explicit `bcs_paths_for_host(local_app_data, save_override, config_override)` | implemented + tested; deterministic tests avoid touching real user dirs. |
| Slot validation | empty, `.`, `..`, or any name containing `/`, `\`, `:`, NUL -> `slot_path()` returns `""` | host safety rule; tested. |
| PS4 default | `/data/DrunkenGoddessReflux` (`kPs4BcsSaveRoot`); settings file defaults to `<root>/GameUserSettings.ini`; PS4 build path selected when `__ORBIS__` or `DG_PLATFORM_PS4` is defined; explicit `bcs_paths_for_ps4(save_override, config_override)` | Agreed interface with p27/p65 (p27 delivered `/data/DrunkenGoddessReflux`); **console-PENDING** for mount/save_io hardware verification. Host tests cover the path rules via `bcs_paths_for_ps4` and `DG_PLATFORM_PS4` simulation. |

Host default when `LOCALAPPDATA` is unset falls back to relative
`LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK` and
`PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/GameUserSettings.ini`.

## 7. Host API summary

```cpp
// GVAS container
Result<GvasDocument> parse_gvas(std::string_view bytes);
Result<std::string> serialize_gvas(const GvasDocument& document);
GvasHeader default_gvas_header();          // shipping 5.8.4 header incl. 83 custom versions
GvasDocument make_gvas_document(std::string_view class_name);

// Typed file-level (preserve header + unknown properties)
Result<BcsSaveGameFile> load_bcs_savegame_file(std::string_view bytes);
Result<std::string> save_bcs_savegame_file(const BcsSaveGameFile& file);
Result<BcsSystemSaveFile> load_bcs_system_save_file(std::string_view bytes);
Result<std::string> save_bcs_system_save_file(const BcsSystemSaveFile& file);
Result<BcsGameUserSettingsFile> load_bcs_game_user_settings_file(std::string_view bytes);
Result<std::string> save_bcs_game_user_settings_file(const BcsGameUserSettingsFile& file);

// Convenience typed wrappers (optional unknown_fields out-param)
Result<BcsSaveGame> load_bcs_savegame(std::string_view, std::vector<std::string>* = nullptr);
Result<std::string> save_bcs_savegame(const BcsSaveGame&, const std::vector<GvasProperty>& extra = {});
// ... same for BcsSystemSaveGame and BcsGameUserSettings

// INI
Result<IniDocument> IniDocument::parse(std::string_view bytes);
Result<BcsGameUserSettings> bcs_game_user_settings_from_ini(
    const IniDocument&, std::vector<std::string>* unknown_keys = nullptr);
Result<void> apply_bcs_game_user_settings_to_ini(
    IniDocument&, const BcsGameUserSettings&, bool create_if_missing = true,
    const FreshSettingsIniRuntime* runtime = nullptr);
Result<void> write_fresh_bcs_game_user_settings_ini(
    IniDocument&, const BcsGameUserSettings&,
    const FreshSettingsIniRuntime* runtime = nullptr);

// Paths
BcsPaths default_bcs_paths();
BcsPaths bcs_paths_for_host(local_appdata, save_override = {}, config_override = {});
BcsPaths bcs_paths_for_ps4(save_override = {}, config_override = {});
```

No exceptions are used across the API; errors are `Result<T>` with
`ErrorCode::{InvalidEnvelope, UnsupportedVersion, ParseError, KindMismatch,
ValidationFailed, NotFound, ...}` plus a human-readable message. The same
sources build in host and `DG_PLATFORM_PS4` simulation (`dg_save_bcs_tests` and
`dg_save_bcs_tests_ps4sim`). File-system I/O and PS4 `save_io` belong to the
persistence/PS4 layers (p27/p65); these codecs operate on bytes/paths only.

## 8. Fixtures and provenance

All 14 fixtures live in `src/save/tests/fixtures/` and are excluded from text
normalization (`.gitattributes`: `src/save/tests/fixtures/** -text`). They
contain no real user data. `python tools/save/gen_bcs_fixtures.py --write`
regenerates them deterministically using only the Python standard library, and
`--check` verifies bytes and pinned SHA-256/size against `EXPECTED` (14 fixtures,
0 failures at delivery). In addition, `src/save/tests/live_fixtures/` holds
capture-derived fixtures excluded from that generator: `game_user_settings_fresh_live.ini`
(2,232 B, sha256 `270902ab...`, the live original Windows boot1
`GameUserSettings.ini`; also exempted from text normalization in
`.gitattributes`).

| Fixture | Bytes | Layer | Provenance | SHA-256 |
|---|---:|---|---|---|
| `bcs_savegame_default.sav` | 1763 | BCS_SaveGame zero-prop default | **byte-identical** to 35 original captures among 73 `probe_out/*.sav`, incl. `bcs_savegame_default.sav`, `BCS_SaveGame_default2.sav`, `def_dump.sav` | `f447f99c8a5871bb38bd039d4cbe1739dd5390f5cfc137536fefaa62086a5fb2` |
| `bcs_savegame_scalars.sav` | 2327 | ints/bool/int-array/enum/DateTime | **byte-identical** to `probe_out/bcs_savegame_scalars.sav` and `reloaded_scalars.sav` | `1b01c3b02731f161bbe8987b8f4871c69084c80b17c807d8910212870a8bf2be` |
| `bcs_savegame_search_state.sav` | 2208 | nested `BCS_SearchSaveState` | **byte-identical** to `probe_out/bcs_savegame_name0.sav` and `bcs_savegame_struct.sav` | `f86d2d3be313ff9e3faa4258ca9bcd5892d34301640d8460e176ba08bba5d2ce` |
| `bcs_savegame_soul_array.sav` | 2107 | array of `BCS_SearchSavedSoulAssignment` | **byte-identical** to `probe_out/m_v_arrstruct_a3.sav` | `6fda7192c88bef905328602a61baabc5d77a6cc6a33f9855bbbde4534204f92e` |
| `bcs_savegame_map_int_int.sav` | 1924 | `MapProperty` Int->Int | **byte-identical** to `probe_out/map3_a_map_2pairs.sav` and `p31_b_map_reload.sav` | `a2236f0945be8f70a9bc045b351d531922bb8d4bbc4a43a00c8b6af860e634e4` |
| `bcs_savegame_map_name_int.sav` | 1876 | `MapProperty` Name->Int | **byte-identical** to `probe_out/p31_a_name_int_map.sav` | `128b69d5679e1c5a4e0af62eda892b24c6f80688f14acb1ee0cc54f412d4650e` |
| `bcs_savegame_unknown_field.sav` | 1804 | forward `FutureFlag` Bool | **synthetic** (host-policy fixture, built from recovered grammar; matches 0 captures) | `18063dfa9c5b2ffd0186a548e32919bc62aa7f29e086c0e446926fc7d4218b0c` |
| `bcs_savegame_future_data_version.sav` | 1812 | `SaveDataVersion=4` refusal | **synthetic** (matches 0 captures) | `908d832592b96003fbc0617b80bd45a00bbbe919ea6878a1a2d074630518e343` |
| `bcs_savegame_file_version4.sav` | 1763 | header `FileVersion=4` refusal | **synthetic** (matches 0 captures; probe31's `p31_c_ver4.sav` was the original tolerating v4, not this fixture) | `37655aea99ace9fc2e7f33651e1d9986cfd025cccabbd46581992a436e2128de` |
| `bcs_system_default.sav` | 1769 | BCS_SystemSaveGame zero-prop default | **byte-identical** to `probe_out/BCS_SystemSaveGame_default2.sav` | `4bc2ebdeb2ec01d3b429e6a065b3fe0643d79061bf44d115fc489a2f55824b2a` |
| `bcs_system_culture.sav` | 1869 | system `SaveDataVersion=3`, `CultureName=en-US` | **byte-identical** to `probe_out/p31_i_system_class.sav` and `systemsave_culture.sav` | `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071` |
| `game_user_settings.ini` | 1386 | INI 4 sections, 27 keys in the BCS section (16 observed BCS + 11 inherited engine keys), CRLF, 51 lines | **synthetic text** mirroring observed section/key layout (no original capture committed) | `f0170b0810659efe1bb413205aac73003c869b82082a9c5c92931a77103215ce` |
| `game_user_settings_minimal.ini` | 124 | INI BCS section, 3 keys, LF | **synthetic text** | `50c6bc8858d50e3455236231c97ebb25b7da5a9710467f5cebd9685d49ec5b85` |
| `game_user_settings_corrupt.ini` | 74 | INI malformed line, LF | **synthetic text** | `9c9de21b4dd66985a76e4c565ec0fdaea0537e6e481178872f7131c5971fc589` |

Summary: 8/11 `.sav` fixtures are byte-identical to original-build probe
captures (covering default, scalars, nested struct, struct array, both map
shapes, and both system-save shapes); 3 `.sav` fixtures (`unknown_field`,
`future_data_version`, `file_version4`) and all 3 `.ini` files are synthetic
and explicitly labelled. No original game binary, media, or captured bytes are
committed: the fixtures are generated from the recovered grammar by the Python
encoder, whose output matches captured hashes.

Independent cross-check: the C++ serializer (`gvas.cpp`/`bcs_save.cpp`) and the
Python generator (`gen_bcs_fixtures.py`) are two separate implementations of the
same recovered spec; both produce the exact 14 fixture byte streams and pinned
hashes. The C++ tests load each fixture, compare typed values/defaults, verify
round-trips byte-for-byte, and feed generator-built docs (UTF-16, UInt32,
Int64/UInt64, Float/Double, IntPoint, unknown raw types) through the codec.

## 9. What is confirmed vs hypothesis vs pending

Confirmed from exe/probes:

* GVAS header bytes, 83 custom version entries, class leading zero byte,
  property grammar, type-tree shapes for observed properties, bool tag `0x10`,
  DateTime tag `0x08`, map payload `removedCount + count + entries`, array
  layout, `None` terminator and 4-byte trailer.
* Typed schema names/types/order from usmap (`mappings_save.txt`), class CDO
  defaults from probe32/33/34, canonical omission behaviour visible in every
  capture, original loader acceptance/rejection observations from probe31.
* Slot names/paths (`0x1461b1090`, `0x1461b0cf0`, slot offsets), INI section and
  16-key observed layout, `EBCS_TextSpeedType_*` spelling, enum member values.
* Host test suite results: `dg_save_bcs_tests` and `dg_save_bcs_tests_ps4sim`
  each pass 16 TEST_CASEs / 693 checks; existing `dg_save_tests` and
  `dg_save_tests_ps4sim` each pass 31 tests / 1186 checks.

Hypotheses / limits (documented, not presented as observed):

* INI difficulty spelling `EBCS_Difficulty_Hard`/`_Normal` and acceptance of
  bare members: extrapolated from the observed `EBCS_TextSpeedType_*` pattern;
  no original INI carrying a non-default difficulty has been captured yet.
* Meaning of the single `0x00` byte after the save class name is unknown
  (probable UE serialization flag); parser preserves it rather than assuming.
* Whether the original writer omits *every* defaulted property in every state
  is inferred from captures (default-file zero props, defaulted `bWin`/scalar
  omissions); host mirrors this canonical form and preserves unknown fields.
* Custom version GUIDs are recorded verbatim in capture order; their semantic
  names are not decoded and not needed for byte-exact round-trip. Host accepts
  any bounded custom version list as long as `CustomVersionFormat == 3`;
  whether the original loader validates individual entries is not probed.
* Host strictness for `FileVersion > 3` deliberately differs from the original
  loader's observed tolerance (probe31 `c_ver4`); this is a policy choice so a
  newer save is never misread, and is covered by tests.
* `dialogue_text_speed_scale`/`dialogue_ignore_user_text_speed` writing in INI
  only when keys already exist is a host policy based on their absence in the
  observed INI, not an observed writer branch for those two keys.

Console-PENDING:

* PS4 save root `/data/DrunkenGoddessReflux` mount/permissions and `save_io`
  read/write of these exact bytes on hardware (p27/p65 delivered host-tested
  path/persistence integration; no PS4 hardware evidence in p73).
* Real PS4 input/settings UI driving `apply_bcs_game_user_settings_to_ini` and
  reading resulting INI on console.

## 10. Reproduce

From `repo/` on Windows (CMake, ctest and a C++17 compiler on PATH):

```powershell
python tools\save\gen_bcs_fixtures.py --check
python tools\save\run_host_tests.py --clean
```

Expected: generator reports `14 fixtures (checked), 0 failure(s)`, ctest reports
`100% tests passed, 0 tests failed out of 4`, and each of the four binaries
prints its per-test `[PASS]` lines and totals (host + PS4-sim variants).

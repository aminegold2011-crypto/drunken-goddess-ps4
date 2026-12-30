# p45 helper agent-57 — BCS_SystemSaveGame / SystemData.sav + LastWindowTitle INI slice

Companion evidence: `analysis/rev/p45_agent57_system_save.json`;
probe/codec: `tools/rev/p45_agent57_probe.py`;
tests: `tests/rev/test_p45_agent57_system_save.py`;
vectors: `tests/rev/p45_agent57_vectors/`.

Source of truth is the original shipping executable
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151393064 bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`). The exe is never committed; the probe verifies
253 static anchors and 14 code-range SHA-256 digests against it.

Confidence labels used below:

- **CONFIRMED** — observed in exe bytes / decoded instructions / captured file.
- **HYPOTHESIS** — consistent with observed call sites but not fully decompiled.
- **HOST-POLICY** — port validation/writer choice, not proven original behaviour.

## TL;DR / corrections to earlier p45 notes

1. **`LastWindowTitle` is not a reflected save property and is not in
   `SystemData.sav`.** It is a config-only key in `GameUserSettings.ini` under
   section `[/Script/Bacchus.BCS_UserSettingsSubsystem]`, read with a GConfig
   GetString helper and written with GConfig SetString + Flush. `SystemData.sav`
   (`BCS_SystemSaveGame`) holds only `SaveDataVersion` (IntProperty, C++ `+0x28`)
   and `CultureName` (StrProperty, C++ `+0x30`). **CONFIRMED.**
2. **Config globals (init `0x141289590`):**
   `0x148842fc0` = `Game` (`GGameIni`, `Game.ini`) and `0x148842fd0` =
   `GameUserSettings` (`GGameUserSettingsIni`, `GameUserSettings.ini`).
   `ProjectDisplayedTitle` reads/writes use **`Game.ini` (`0x148842fc0`)**;
   `LastWindowTitle` and `[Internationalization] Culture` use
   **`GameUserSettings.ini` (`0x148842fd0`)**. **CONFIRMED.**
3. The property pointer array at `0x147927430` has **two** entries
   (`0x1479273c0`, `0x1479273f8`). `0x147927440` is the adjacent `EndingID`
   descriptor of another class, not a third property. **CONFIRMED.**
4. In-exe writers set `SaveDataVersion=1` (`0x144dbf86a`, `0x144dc1944`);
   real captured saves show `3`. No exe-side upper-bound check on this field was
   found here; the host gate `0..3` (`>3` → `UNSUPPORTED_VERSION`, `<0` →
   `VALIDATION_FAILED`) is **HOST-POLICY** (same as p12).
5. New helper addresses in this slice (missing from prior owner JSON):
   `0x141287c90`, `0x141295300`, `0x141291b50`, `0x1412823b0`, `0x144dbcc90`,
   `0x14446c670` startup block, `0x144dc1920`, `0x144dbd7d0`, `0x144dc0750`,
   `0x144dc19c0`, `0x144dc1ef0`.

## 1. Config-name globals (`0x141289590`, 2262 B, sha256 `d7edb812…b06a8`)

The initializer references ASCII literals (char*, not UTF-16) and assigns
FString global slots in this order:

| Logical config | Literal | Global | Literal `lea` | Global `lea` |
|---|---|---|---|---|
| Engine | `0x146956128` "Engine" | `0x148842f10` | `0x141289797` | `0x1412897a8` |
| Game | `0x146956130` "Game" | `0x148842fc0` | `0x1412897fa` | `0x14128980e` |
| Input | `0x146956138` "Input" | `0x148842fb0` | `0x14128985d` | `0x141289871` |
| DeviceProfiles | `0x146956140` "DeviceProfiles" | `0x148843000` | `0x1412898c0` | `0x1412898d4` |
| GameUserSettings | `0x146956150` "GameUserSettings" | `0x148842fd0` | `0x141289923` | `0x141289937` |

`0x148838da8` is loaded into `rcx` as the config context handle in
GetString/SetString/Flush call sites; its internal role is not decoded further.
Evidence of use:

- Title delegate reads `ProjectDisplayedTitle` with config `0x148842fc0`
  (`lea rax @0x144dbcdf5`); startup restore writes `ProjectDisplayedTitle`
  with config `0x148842fc0` (`lea r8 @0x14446c727`).
- Title delegate reads/writes `LastWindowTitle` with config `0x148842fd0`
  (`lea rbx @0x144dbd11d`).
- `Initialize` reads/writes `[Internationalization] Culture` with config
  `0x148842fd0` (`lea r15 @0x144dbf81c`).

## 2. `BCS_SystemSaveGame` (`SystemData.sav`)

### 2.1 Registration, class record, constructor

- Registration `0x144d2d340..0x144d2d41d` (221 B, sha256 `1ef4c94f…95fe3c`):
  outer name wide `0x147931d40` "BCS_SystemSaveGame", package wide
  `0x1478458c0` "/Script/Bacchus", engine wide `0x1469550c8` "Engine", class
  slot global `0x148affe48` (static-register slot `0x148affe50`), ctor pointer
  `0x144d31700` (`lea rax @0x144d2d3ab`), stack args object size `0x40`,
  alignment 8, flags `0x10000000`, class registration call `0x1413ec640`
  (`@0x144d2d3e1`).
- Class record `0x1479276f8`:
  `[0x144d2d340, 0x147927718 → wide "UBCS_SystemSaveGame", 0x148affe48, 0]`.
- Constructor `0x144d31700..0x144d31736` (54 B, sha256 `ab989413…a2e16f8`):
  base call `0x1420f8210` at `0x144d31714`; vtable `0x147931aa0`
  (`lea @0x144d31719`, first qwords `0x144d32cb0`, `0x141148e30`,
  `0x1414c90b0`); writes `[rbx]=vtable`, dword `[rbx+0x28]=0`,
  qword `[rbx+0x30]=0`, qword `[rbx+0x38]=0`.
- Factory helper `0x144dbc590..0x144dbc61e` (142 B, sha256 `cb164613…ea5414`)
  looks up class `0x144d2d340` and constructs a new object
  (`0x1414e9aa0`/`0x1414fdda0`; exact engine helper names HYPOTHESIS).

### 2.2 Reflected property descriptors (stride `0x38`)

| Field | `SaveDataVersion` | `CultureName` |
|---|---|---|
| Descriptor VA | `0x1479273c0` | `0x1479273f8` |
| Name pointer | `0x1478e1480` ASCII "SaveDataVersion" | `0x1478a07f0` ASCII "CultureName" |
| qword +0x08 | 0 | 0 |
| Flags qword +0x10 | `0x0010000001000014` | `0x0010000001000014` |
| Type id +0x18 | `3` (`IntProperty`) | `0x15` (`StrProperty`) |
| qwords +0x20/+0x28 | 0 / 0 | 0 / 0 |
| Offset/dim +0x30 | `0x280001` → C++ offset `0x28`, dim 1 | `0x300001` → C++ offset `0x30`, dim 1 |

Property pointer array `0x147927430`: `[0x1479273c0, 0x1479273f8]`.
Metadata payload `0x1479274b8..0x147927520` includes registration pointer at
`0x1479274d0` (`0x144d2d340`), property array pointer at `0x1479274f8`
(`0x147927430`), and `0x147927510` → ASCII "Name" (`0x146963990`).

### 2.3 GVAS wire layout (`/Script/Bacchus.BCS_SystemSaveGame`)

- Header prefix before class FString = **1716 B (`0x6b4`)**, sha256
  `d057fa717d33f47a61b79986ac35d2c57cc83fd13c383cebf8af0686bfe60510`:
  magic `GVAS`, FileVersion 3, UE4Version 522, UE5Version 1018, engine
  5.8.4 CL 58902052 branch `++UE5+Release-5.8`, CustomVersionFormat 3,
  83 × (16-byte GUID + i32 version), then class FString
  `/Script/Bacchus.BCS_SystemSaveGame` (39 wire bytes: i32 35 + 34 ASCII chars
  + NUL).
- Body: one leading byte `0x00`; tagged property list
  (`name FString | type FString + i32 child count + children | i32 size | u8 tag | payload`);
  terminator FString `None`; 4-byte trailer = i32 GUID presence flag.
  Per agent-11's GVAS core probe (branch `agent-11/help-p45`, defensible
  writer/loader evidence `0x1412fd4a4..0x1412fd4ac`, `0x1412a1700` via
  `0x1414474ff`/`0x141447333`), the writer emits only 0 or 1: 0 = EOF,
  1 = 16-byte `FGuid` follows. Captured `SystemData.sav` end with flag 0
  (`00 00 00 00`). The host codec parses and round-trips both forms. The
  post-class leading byte semantics remain undecoded (agent-11 bounded-static
  blocker: emitted from `[UClass_vtable+0x2d0]` at `0x14145f4cc`) and is
  preserved as-is.
- Known properties (order observed `SaveDataVersion`, `CultureName`):
  - `SaveDataVersion`: `IntProperty`, no type children, tag 0, payload 4-byte
    LE i32, default 0, omitted when default.
  - `CultureName`: `StrProperty`, no type children, tag 0, payload UE FString
    (ASCII `i32 len incl NUL`; UTF-16 `i32 -units`), default empty (i32 0),
    omitted when default.
- Sizes reproduced by the probe: default 0-prop **1769 B**; v3 `en-US`
  **1869 B**; v3 `日本語` UTF-16 **1871 B**; exe-writer shape v1 `en-US`
  **1869 B**; v1 without culture **1818 B**.
- We reproduce the three p12 capture-identical vectors byte-exactly
  (hashes in §4).

### 2.4 Save/load flows (CONFIRMED calls/branches)

`Initialize` (`0x144dbf700..0x144dbfb4f`, 1103 B, sha256 `ac5985be…86ffea`):

```text
0x144dbf700  Initialize(this)
  cache refs (+0x30..+0x50) via 0x144dbff90
  copy 4 dwords from settings object (+0x1c4..+0x1d0) -> this+0x58..+0x64   (HYPOTHESIS on source offsets)
  clear this+0x68 FString (0x141178ab0)
  if DoesSaveGameExist("SystemData", 0) [0x14287c260 @0x144dbf78d]:
      obj = LoadGameFromSlot("SystemData", 0) [0x1428905b0 @0x144dbf7c0]
      if IsA(obj, BCS_SystemSaveGame) [0x144d2d340 @0x144dbf7cf]:
          this+0x68 = obj+0x30 CultureName [0x14115f950 @0x144dbf810]
  GetString(config=0x148842fd0, "Internationalization", "Culture") [0x141287620 @0x144dbf842]
  if found:
      if this+0x68.Length <= 1 and configLen > 1:
          obj = NewSystemSaveGame(this) [0x144dbc590 @0x144dbf862]
          obj+0x28 = 1                   [0x144dbf86a: c7 40 28 01 00 00 00]
          obj+0x30 = config culture
          ok = SaveGameToSlot(obj, "SystemData", 0) [0x14289af20 @0x144dbf8a6]
          if ok: this+0x68 = config culture
      if runtime culture Length > 1:
          SetString(config=0x148842fd0, "Internationalization", "Culture", ...)
              [0x141291b50 @0x144dbf8f9]
          Flush(config=0x148842fd0, 0) [0x1412823b0 @0x144dbf90a]
  apply culture 0x144dbcaf0 @0x144dbf912
  ... benchmark checks, delegate registration, inlined -nullrhi block ...
```

`SaveSystemData` helper (`0x144dc1920..0x144dc19b7`, 151 B, sha256
`a6a702e2…89f0c6`), likely `(this, FString* culture)`:

```text
0x144dc1920  SaveSystemData(this, culture)
  obj = NewSystemSaveGame(this)          [0x144dbc590 @0x144dc1935]
  obj+0x28 = 1                           [0x144dc1944: c7 40 28 01 00 00 00]
  obj+0x30 = *culture                    [0x14115f950 @0x144dc194b]
  slot = FString("SystemData")           [wide 0x14793aa88, 0x14115ec10 @0x144dc195c]
  ok = SaveGameToSlot(obj, slot, 0)      [0x14289af20 @0x144dc196c]
  if ok: this+0x68 = *culture; return true   [0x14115f950 @0x144dc198e]
  else return false
```

Callers:

- `SaveCurrentLanguageIfNotSaved` thunk `0x144d36600` (jmp `0x144dc19c0`
  @`0x144d36615`), impl `0x144dc19c0..0x144dc1b19` (345 B, sha256
  `ea1929b0…a2a384`): returns immediately if saved culture length
  `[this+0x70] > 1` (`cmp dword [rcx+0x70],1; jg` at `0x144dc19c6`);
  otherwise resolves current language entry (calls `0x144dbf460`,
  `0x14296fa50`, `0x144db3c30`) and calls `SaveSystemData(this, entry)` at
  `0x144dc1b04`.
- `SetLanguageByIndex` thunk `0x144d36bc0` → impl `0x144dc1ef0..0x144dc1f68`
  (120 B, sha256 `3f495630…6f8d76`), thunk call `0x144d36c2e`: gets world/
  subsystem via `0x144cec630(0)` and `+0x118`, bounds-checks index against
  `[obj+0x210]`, computes entry `[obj+0x208] + index*0x30` (48-byte entries),
  calls `0x14297b170`, then `SaveSystemData(this, entry)` at `0x144dc1f53`.
- `DeleteSavedLanguage` thunk `0x144d347f0` (jmp `0x144dbd7d0` @`0x144d34805`),
  impl `0x144dbd7d0..0x144dbd846` (118 B, sha256 `2841b7f4…2c27054`): clears
  `this+0x68` (`0x141178ab0` @`0x144dbd7dc`), if `DoesSaveGameExist("SystemData",0)`
  then `DeleteGameInSlot("SystemData",0)` (`0x14287b720` @`0x144dbd82c`).
- `NeedsFirstLanguageSelect` thunk `0x144d35a80` (call at `0x144d35a9e`), impl
  `0x144dc0750..0x144dc0786` (54 B, sha256 `9b24a56d…063f9a4`):
  `GetCommandLineW` (`0x1412842c0` @`0x144dc0759`) + `FParse::Param` with wide
  literal `0x14793abc0` "NoLanguageSelect" (`0x1412d38c0` @`0x144dc0768`);
  if present returns false, else `this+0x70 <= 1` (saved culture empty).

## 3. `BCS_UserSettingsSubsystem` and `LastWindowTitle`

### 3.1 Registration, class record, constructor, vtable, function table

- Registration `0x144d2cbf0..0x144d2ccd1` (225 B, sha256 `ed11c585…4f1024a`):
  slot global `0x148afffe0` (`mov rax,[rip+…] @0x144d2cbff`; `lea r8`
  @`0x144d2cc2c`), static registration `0x148afffe8` + record `0x14792ad50`
  (`cl!=0` path), wide name `0x1479347f0` "BCS_UserSettingsSubsystem",
  package `0x1478458c0` "/Script/Bacchus", ctor `0x144d31b70`
  (`lea rax @0x144d2cc5f`), r9 helper `0x144d34070` (`lea r9 @0x144d2cc1a`),
  stack args object size `0x1c8`, alignment 8, flags `0x10000000`, register
  call `0x1413ec640` @`0x144d2cc95`.
- Class record `0x14792b7e8`:
  `[0x144d2cbf0, 0x14792b808 → wide "UBCS_UserSettingsSubsystem", 0x148afffe0, 0]`.
- Constructor `0x144d31b70..0x144d31cfb` (395 B, sha256 `256f9f44…12d4f6b`):
  base call `0x142ef0f70` @`0x144d31b88`; vtable `0x147934410` @`0x144d31b8f`;
  initializes fields (e.g. `+0x58..+0x64 = 100`, `+0x68..+0x98 = 0`, etc.;
  full byte range is hash-pinned by the probe).
- Vtable `0x147934410` slots checked: `+0x280=0x141453580`,
  `+0x288=0x141148e30`, `+0x290=0x141148e30`, `+0x298=0x141199070`,
  `+0x2a0=0x14113cb30`, **`+0x2a8=0x144dbf700` (Initialize)**,
  **`+0x2b0=0x144dbd700` (Deinitialize)**, `+0x2b8=0`.
- Function table `0x1479346d0`, 18 entries (16 B each: ASCII name ptr + fn ptr),
  followed at `0x1479347f0` by the wide class name:

| # | Name | Thunk |
|---|---|---|
| 0 | AddGameMenuBlock | `0x144d34230` |
| 1 | ApplySavedSoundVolumes | `0x144d342c0` |
| 2 | ApplySoundVolumes | `0x144d342e0` |
| 3 | CanOpenGameMenu | `0x144d34560` |
| 4 | DeleteSavedLanguage | `0x144d347f0` |
| 5 | GetCurrentLanguageIndex | `0x144d34990` |
| 6 | GetDefaultCulture | `0x144d34b40` |
| 7 | GetSavedSoundVolumes | `0x144d34fe0` |
| 8 | IsGameMenuOpen | `0x144d358f0` |
| 9 | IsSettingMenuOpen | `0x144d35a30` |
| 10 | NeedsFirstLanguageSelect | `0x144d35a80` |
| 11 | OpenGameMenu | `0x144d35ef0` |
| 12 | OpenSettingMenu | `0x144d36040` |
| 13 | RemoveGameMenuBlock | `0x144d36290` |
| 14 | RunGameMenuScript | `0x144d36460` |
| 15 | RunSettingMenuScript | `0x144d36530` |
| 16 | SaveCurrentLanguageIfNotSaved | `0x144d36600` |
| 17 | SetLanguageByIndex | `0x144d36bc0` |

`Deinitialize` (`0x144dbd700..0x144dbd7c3`, 195 B, sha256 `7a25a8b9…d68826708`)
unbinds five delegate/event handles (`+0x198` source `0x14869d9e8`; `+0x1a0`
engine `+0x120` via `0x1411fe4f0`; `+0x1a8` source `0x1486cb840`; `+0x188`
source `0x1486cd070`; `+0x190` source `0x148651ae8`) with `0x1411a2ed0` and
zeroes them.

### 3.2 `LastWindowTitle` is config-only (CONFIRMED)

- The ASCII token `LastWindowTitle` does not occur in the exe; there are
  exactly two UTF-16 literals: `0x147555870` (startup read) and `0x14793aa68`
  (runtime read/write).
- No property descriptor for it exists; `BCS_SystemSaveGame` descriptors are
  only `SaveDataVersion` and `CultureName`.
- Runtime cache in the subsystem: FString at `this+0x1b0`, initialized flag byte
  at `this+0x1c0`.

### 3.3 Runtime title delegate `0x144dbcc90..0x144dbd218`

1416 B, sha256 `bd5c0109…5045d8f` (probe hashes the full function through ret at
`0x144dbd217`; `.pdata` also lists a chained 305-byte first fragment). Flow
(CONFIRMED names/config globals/calls; exact title text formula partly
HYPOTHESIS):

```text
0x144dbcc90  OnWindowTitleUpdate()
  ... early object/gate checks ...
  if [this+0x1c0] == 0:                      # build base title once
      local = empty FString (literal 0x146922a20)
      GetString(config=0x148842fc0 Game.ini, key=ProjectDisplayedTitle 0x146eebe50,
                section="/Script/EngineSettings.GeneralProjectSettings" 0x1469e6950)
          [0x141287c90 @0x144dbce13; lea key @0x144dbce05, lea section @0x144dbce0c]
      combine with project title fields at object+0x308/+0x318/+0x320
      store in [this+0x1b0]                  # lea rsi,[r14+0x1b0] @0x144dbcf2d
      [this+0x1c0] = 1                       # 41 c6 86 c0 01 00 00 00 01 @0x144dbcf93
  build candidate from cached/current title + suffix; optional virtual call [r15+0x508]+0xe0
  GetString(config=0x148842fd0 GameUserSettings.ini,
            section="/Script/Bacchus.BCS_UserSettingsSubsystem" 0x14793aa10,
            key="LastWindowTitle" 0x14793aa68)
      [0x141287620 @0x144dbd143; config lea @0x144dbd11d]
  compare configured value vs candidate (length/content)
  if missing or empty or different:
      SetString(config=0x148842fd0, section, "LastWindowTitle", candidate)
          [0x141295300 @0x144dbd19f]
      Flush(config=0x148842fd0, 0)           # [0x1412823b0 @0x144dbd1b0]
  cleanup and return
```

### 3.4 Startup restore block `0x14446c670` (CONFIRMED call sequence)

```text
0x14446c690  GetCommandLineW 0x1412842c0
0x14446c698  lea wide "NoEOS" 0x1475558d0
0x14446c69f  FParse::Param 0x1412d38c0           # guards on -NoEOS (branch effect HYPOTHESIS)
0x14446c6f7  GetString 0x141287620(config=0x148842fd0 GameUserSettings.ini,
             section="/Script/Bacchus.BCS_UserSettingsSubsystem" 0x1475557b0,
             key="LastWindowTitle" 0x147555870)
             if missing or len <= 1 -> cleanup at 0x14446c884
0x14446c70f  lea wide "Game" 0x146939a30
0x14446c71b  call 0x141304720
0x14446c727  lea Game.ini global 0x148842fc0
0x14446c731  call 0x141280120
0x14446c74e  call 0x14126fef0
0x14446c782  call 0x1411ef900                     # build title FString
0x14446c79c  SetString 0x141295500(config=0x148842fc0 Game.ini,
             section="/Script/EngineSettings.GeneralProjectSettings" 0x147555810,
             key="ProjectDisplayedTitle" 0x146eebe50)
0x14446c7e7  call 0x141299e50
0x14446c80a  lea wide "BacchusBootWindowTitle" 0x1475558f0
0x14446c816  call 0x141304720
0x14446c81b  lea wide "BacchusBootWindowTitle" 0x1475558f0
0x14446c82a  call 0x14115ec10
0x14446c84b  call 0x141273f70 (arg word 0x50 = 80)
0x14446c87f  call 0x1412717a0                     # cleanup
```

Interpretation (HYPOTHESIS): at boot, restore `LastWindowTitle` from
`GameUserSettings.ini` into `Game.ini` `ProjectDisplayedTitle` and set the
initial boot window title from `BacchusBootWindowTitle`. Helper semantics of
`0x141280120`, `0x14126fef0`, `0x141273f70` remain to be decompiled if exact
window-title behaviour is needed.

### 3.5 Captured INI evidence

Owner capture `tests/rev/p45_vectors/ini/real_GameUserSettings_640x360.ini`
(agent-54/p45): 1932 B, sha256 `f438d2f3…50cdda7`, UTF-8 no BOM, CRLF. Its
BCS section starts at offset 1845, size 87 B, sha256
`b64347aa…3e893ba7`:

```text
[/Script/Bacchus.BCS_UserSettingsSubsystem]\r\n
LastWindowTitle=Drunken Goddess Reflux\r\n
\r\n
```

The probe reproduces that exact 87-byte slice as
`tests/rev/p45_agent57_vectors/agent57_ini_real_section.ini`.

## 4. Host codec, INI helper, and vectors

`tools/rev/p45_agent57_probe.py` is stdlib-only and provides:

- PE parser + RIP-relative instruction operand decoder + 253 anchors and
  14 code digests. `--check --require-exe` exits nonzero on any mismatch.
- GVAS parser/validator/writer for `BCS_SystemSaveGame`:
  `parse_system_save()`, `validate_system_save()`, `load_system_save()`,
  `SystemSaveDocument.serialize()`. Error codes: `INVALID_ENVELOPE`,
  `UNSUPPORTED_VERSION`, `PARSE_ERROR`, `KIND_MISMATCH`, `VALIDATION_FAILED`.
  Host policy: strict FileVersion==3 / tolerant >=3 and package minimums as in
  p12; `SaveDataVersion` 0..3; unknown properties preserved raw; default values
  omitted (`SaveDataVersion=0`, empty `CultureName`).
- Lossless host INI helper (`get_last_window_title`, `set_last_window_title`,
  `read_ini_title`, `write_ini_title`): UTF-8 strict, case-insensitive section/
  key matching, preserves unrelated lines and EOLs when replacing/inserting,
  refuses CR/LF in titles. This is **HOST-POLICY**; it does not claim to copy
  UE's full SaveConfig normalisation/order. It is a minimal fixed-slice helper:
  agent-12's live-verified INI codec (`docs/rev/p45_agent12_live_and_conformance.md`)
  is authoritative for full `GameUserSettings.ini` parsing. Known divergences
  vs live: this helper rejects non-UTF-8 input with `VALIDATION_FAILED` while
  live drops invalid-UTF-8 lines, and it does not emulate UE SaveConfig
  key-reordering/duplicate-key rewrite semantics.

### Vector hashes (all committed, `.gitattributes` pins `-text -eol`)

| File | Bytes | SHA-256 |
|---|---|---|
| `bcs_system_default.sav` | 1769 | `4bc2ebdeb2ec01d3b429e6a065b3fe0643d79061bf44d115fc489a2f55824b2a` |
| `bcs_system_culture_v3_enus.sav` | 1869 | `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071` |
| `bcs_system_v3_utf16_ja.sav` | 1871 | `681964339fd55bec5e6384a3947780d6b4488f14259fd0cb9bcd98c8b47770a7` |
| `agent57_system_v1_enus.sav` | 1869 | `f0805f6774bda9a54a7b853774f8cffbd2d457ec023b80888c43976ca13e039b` |
| `agent57_system_v1_noculture.sav` | 1818 | `de2b5d5a0be1e47abcc2fb97b9678be21ec293e7b77a8f7bf01f4ab8151d8e4e` |
| `agent57_system_unknown_prop.sav` | 1912 | `2edf704b02a9d1ce62f3df0ef4151a8a3858a41cb2afaa9309d31e79ec73d2fd` |
| `agent57_system_v4_newer.sav` | 1869 | `ea38229a36f7a0632680d8fea54b466037b2c55866d159706d70933334d073b6` |
| `agent57_system_guid_trailer.sav` | 1885 | `3d53a5fbd7e817867a3ccf45ac62d193e73cc7f62a4da8f25e48d19fd4f91c74` |
| `agent57_ini_real_section.ini` | 87 | `b64347aad94ccb0e9e9aa08c3e6bfcfd4d81fdf0a3aa4fc67fb6adb73e893ba7` |
| `agent57_ini_section_no_key.ini` | 63 | `c48b5fe372147fb9507ff906980773a78a31e36f2d648eda4d0af9ff300305b9` |
| `agent57_ini_no_section.ini` | 100 | `e6b1ff1763cc7983222ec471bce8c0901f6ec64f31682bcc753e27d088b4d05e` |
| `agent57_ini_lf_section.ini` | 83 | `43b105d479f255ac865e97ce84014cdb48c717fb610acab3c7356bba4123a8ad` |

The first three match p12 capture-identical vectors byte-for-byte; the
remaining nine are agent-57 vectors for exe-writer shape (v1), unknown
property preservation, newer-version refusal, GUID-flag-1 trailer, and INI
present/absent/EOL cases.

### Verification commands (agent-57 RDP, 2026-12-30)

```text
python tools/rev/p45_agent57_probe.py --check --require-exe --emit-vectors tests/rev/p45_agent57_vectors
EXE CHECK OK: anchors=253 failed=0 code_digests=14 digest_failed=0 sha256=9c657b7870bdf0cb...

python -m unittest tests.rev.test_p45_agent57_system_save -v
Ran 21 tests in 0.739s
OK
```

The test suite skips exe-anchor tests cleanly when the original exe is absent;
CLI missing-exe behavior (`--check` returns 0 with `exe_missing`, `--require-exe`
returns 1) is tested without the exe.

## 5. Open items / handoff

1. Exact base-title formula in `0x144dbcc90` (concatenation of
   `ProjectDisplayedTitle` + project fields + suffix/optional virtual call) and
   helper semantics in startup restore (`0x141280120`, `0x14126fef0`,
   `0x141273f70`) are not fully decompiled. The INI key/section/config file,
   read/write/flush call sites, and comparison/update branch are confirmed.
2. Exe-side upper-bound check for `SaveDataVersion` (if any) not located; host
   `0..3` gate is explicit HOST-POLICY. Exe writers set 1; real captures have 3.
3. UE `SaveConfig` full rewrite ordering/normalization was not compared; host
   INI helper is intentionally line-preserving and lossless for untouched text.
   agent-12's live matrix is authoritative for full INI behaviour.
4. p12/p73/owner host policy divergences (FileVersion strictness, leading byte
   preservation, trailer GUID flag=1 support) remain owner/integrator policy
   decisions; the probe exposes both strict/tolerant policies, preserves the
   leading byte, and supports trailer flag 0 and 1+16-byte GUID.

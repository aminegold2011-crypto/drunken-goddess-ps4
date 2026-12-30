# p41 helper findings (agent-47) — U16 Base FText / SetGlassLabel and U17 `CBS_Condition_ResultIndex`

Scope: two residual slices of the p41 / p06 search-function dossier.

- **U16** — Base-history `FText` resolution and label path for
  `BCS_ChobiCommand_SetGlassLabel` (`BCS_Glass::SetGlassLabel` / `HasGlassLabel`).
- **U17** — `CBS_Condition_ResultIndex` constructor / eval / defaults / compare helper,
  propertyless condition defaults in the decoded scripts, native condition and command
  constructor defaults, and the missing `CS_EVENT_060_00` cross-check.

Source of truth: original Windows shipping build
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(size 151,393,064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`) and the derived cooked-data manifests already in
`analysis/gameplay/` (all ultimately extracted from the original game files). No iOS-port
artifact, runtime capture, or console evidence is used.

Evidence labels used below:

- **static** — PE bytes, disassembly constants, vtables and jump tables read directly from
  the shipping exe.
- **emulated** — Unicorn x86-64 execution of small self-contained functions.
- **asset-side** — raw/decoded cooked JSON and localization tables derived from game files.
- **inference** — conclusion composed from verified pieces; hypotheses are marked.

Reproduce everything with:

```text
python tools/rev/p41_agent47_probe.py --emit analysis/rev/p41_agent47_facts.json --check
```

The probe is deterministic (two consecutive runs produced the same JSON SHA-256
`f22314f9258829834d1e27a68e87b39d084a077a2f6caf3b36a28b99891f229f`) and currently passes
**372/372 checks**. All addresses, byte signatures, distributions and vector outputs cited
below are in `analysis/rev/p41_agent47_facts.json`.

---

## U17 — `CBS_Condition_ResultIndex`

### Class, reflection, schema (static + asset-side)

- Reflection record (`analysis/gameplay/classes.json`, `chobiscript_classes`):
  record name `UCBS_Condition_ResultIndex`, module `/Script/ChobiScript`, parent
  `CBS_Condition`, registration function `0x144479600` (size 221), record file offset
  `0x7559500`, class slot `0x148ad1cc8`.
- Vtable `0x147566188`. UTF-16 name at `0x147566438` = `CBS_Condition_ResultIndex` (static).
- Slot `+0x2a0` = `0x14448f730` (condition eval), slot `+0x2a8` = `0x1444870e0`
  (debug label). The debug label reads `"None"` at `0x146925790` when its base pointer is
  null; the non-null formatting branch was not decoded further.
- Schema (`event_command_schema.json`): super `CBS_Condition`, own 2, total 4, properties in
  order:
  1. `Op` — `EnumProperty` over `ECBS_CompareOp` (inner `ByteProperty`)
  2. `Value` — `IntProperty`
  3. `bNegate` — `BoolProperty` (inherited/base slot)
  4. `ActiveInstance` — `WeakObjectProperty` (base slot)
- `ECBS_CompareOp` entries (asset-side): `0 Equal, 1 NotEqual, 2 Less, 3 LessOrEqual,
  4 Greater, 5 GreaterOrEqual, 6 ECBS_MAX`.
- This class lives in `/Script/ChobiScript`; it is **not** any native
  `BCS_ChobiCondition_*` class in `/Script/Bacchus`.

### Constructors and field layout (static)

- Derived ctor `0x14448f6f0`:
  - calls `0x1414f2300` then base ctor `0x14447e970`;
  - sets vtable `0x147566188`;
  - `byte [this+0x38] = 0` → `Op = Equal` (bytes `c6433800`);
  - `dword [this+0x3c] = 1` → `Value = 1` (bytes `c7433c01000000`).
- Base ctor `0x14447e970`:
  - calls `0x1414e9bf0`, sets vtable `0x147565030`;
  - `byte [this+0x28] = 0` → `bNegate = false`;
  - `qword [this+0x2c] = 0` → `ActiveInstance = null`.
- `bNegate` (`+0x28`) is initialised but is **not read** in the disassembled ctor/eval bytes
  of this class; whether a base-class wrapper applies it elsewhere was not traced.

### Eval (`+0x2a0`, `0x14448f730`) (static + emulated vector)

```text
this = rcx
scratch = 0 at [rsp+0x38]
ctx = 0x144487040(this, &scratch)        ; call 0x144487040
if ctx == 0: return false                ; 0x14448f780: xor al,al; ret
value = dword [this+0x3c]                ; ebx
cur   = 0x144487810(ctx)                 ; eax = dword [ctx+0x180]
op    = byte [this+0x38]
al    = 0x14448d300(cur, value, op)      ; args: rdx=cur, r8d=value, ecx=op
return al != 0
```

- Context resolution `0x144487040`:
  - resolves the weak pointer at `this+0x2c` via `0x141505fd0` / `0x141504aa0`;
  - reads `ctx_obj = [resolved+0xc0]` and validates it via `0x144486260`;
  - validates the selected object at `[ctx_obj+0x10]` with `0x144486260`; bounds-checks
    index `[ctx_obj+0x38]` against array length `[ctx_obj+0x30]`; checks member equality
    `[array + index*8] == selected`; returns the context or null.
- `0x144487810` is `mov eax,[rcx+0x180]; ret` (result index getter), verified by emulation
  (`0x12345678` returned unchanged).
- `0x144487820` copies qword `[rcx+0x178]` to `[rdx]` and returns `rdx` (selected-object
  getter), verified by emulation.

### Compare helper `0x14448d300` (static + emulated)

Argument convention: `ecx = op`, `edx = current`, `r8d = candidate` (result of
`arg1 cmp arg2`). Exact bytes (verified):

```text
80 f9 05 77 41                cmp cl,5 ; ja  out_of_range (0x14448d346)
4c 8d 0d f4 2c b7 fb          lea r9,[rip-...]        ; jump-table base 0x14448d34c
0f b6 c1                      movzx eax,cl
41 8b 84 81 4c d3 48 04       mov eax,[r9+rax*4+0x448d34c]
49 03 c1                      add rax,r9
ff e0                         jmp rax
```

Six 5-byte case blocks, each `41 3b d0` (`cmp edx,r8d`) + a `setcc al` + `c3`:

| op | enum | case VA | setcc | condition |
|----|------|---------|-------|-----------|
| 0 | Equal | `0x14448d31c` | `0f94c0` | `cur == value` |
| 1 | NotEqual | `0x14448d323` | `0f95c0` | `cur != value` |
| 2 | Less | `0x14448d32a` | `0f9cc0` | `cur < value` |
| 3 | LessOrEqual | `0x14448d331` | `0f9ec0` | `cur <= value` |
| 4 | Greater | `0x14448d338` | `0f9fc0` | `cur > value` |
| 5 | GreaterOrEqual | `0x14448d33f` | `0f9dc0` | `cur >= value` |

Out-of-range (`op > 5`, i.e. `ECBS_MAX` or garbage) at `0x14448d346` is `32 c0 c3`
(`xor al,al; ret`) → always false. The jump table at `0x14448d34c` resolves to the six case
VAs above.

Emulated truth table: 800 vectors (`op 0..7` × `cur -3..6` × `val -3..6`) executed in
Unicorn with 0 mismatches against the table above; ops 6 and 7 always returned false.

### Distribution in decoded scripts, propertyless conditions (asset-side)

Across the 126 decoded event scripts (`analysis/gameplay/event_scripts_decoded.json`,
6547 exports decoded, 0 errors):

- 70 `CBS_Condition_ResultIndex` instances: **51 with serialized properties, 19
  propertyless**.
- The **only** ever-serialized property is `Value`: 51 instances
  (`2`:19, `3`:14, `4`:10, `5`:6, `6`:1, `30`:1). `Op`, `bNegate` and `ActiveInstance`
  never appear in serialized data (0 occurrences) — they always take constructor defaults
  unless the engine CDO differs (not observed in asset data).
- Therefore every serialized instance has `Op = Equal` (default) and no negation.

The 19 propertyless instances (all named `CBS_Condition_ResultIndex_0`):

| asset index | asset path | export indices |
|-------------|------------|----------------|
| 29 | `/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_00` | 75 |
| 30 | `/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_01` | 147 |
| 35 | `/Game/Bacchus/EventScript/Event/EVENT_030/CS_EVENT_030_00` | 48 |
| 36 | `/Game/Bacchus/EventScript/Event/EVENT_040/CS_EVENT_040_00` | 58 |
| 40 | `/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00` | 49 |
| 49 | `/Game/Bacchus/EventScript/Event/EVENT_120/CS_EVENT_120_00` | 226, 231, 235, 239 |
| 51 | `/Game/Bacchus/EventScript/Event/EVENT_220/CS_EVENT_220_00` | 77 |
| 83 | `/Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal` | 288, 295, 301, 307, 312, 315 |
| 95 | `/Game/Bacchus/EventScript/Search/FamRoom/CS_Search_FamRoomDocuments` | 8 |
| 96 | `/Game/Bacchus/EventScript/Search/FamRoom/CS_Search_FamRoomDoor` | 34 |
| 97 | `/Game/Bacchus/EventScript/Search/FamRoom/CS_Search_FamRoomExit` | 21 |

With defaults `Op=Equal, Value=1`, each propertyless condition evaluates
`selectedResultIndex == 1` (after context selection). Combined with peer agent-45's script
analysis (omitted `ResultIndex()` acts as the first/default `WaitChoice` branch, with
1-based choice indexing), this is an **inference** from exe defaults + script branch usage;
it was not observed in a running game. The default `ActiveInstance` is null, so the context
getter depends on base-class/world binding (not traced here) before the comparison can run.

### Native condition and command constructor defaults (static + asset-side)

Native `/Script/Bacchus` classes use the same `Op` (`+0x38`, byte) / `Value` (`+0x3c`,
dword) layout and the same compare helper `0x14448d300`:

| class | ctor VA | vtable VA | ctor defaults | eval tail |
|-------|---------|-----------|---------------|-----------|
| `BCS_ChobiCondition_GameLevel` | `0x144d91930` | `0x1478990b8` | `Op @+0x38 = 0`, `Value @+0x3c = 1` | `r8d=[this+0x3c]` @`0x144d91a16`; `edx=[obj+0x19c]` @`0x144d91a1a`; `cl=[this+0x38]` @`0x144d91a20`; jmp `0x14448d300` @`0x144d91a2e` |
| `BCS_ChobiCondition_RemainLife` | `0x144d92740` | `0x14789b760` | `Op = 0`, `Value = 1` | `r8d=[this+0x3c]` @`0x144d92826`; `edx=[obj+0x244]` (remaining life) @`0x144d9282a`; `cl=[this+0x38]` @`0x144d92830`; jmp compare @`0x144d9283e` |
| `BCS_ChobiCondition_ChallengeBGMLevel` | `0x144d90a20` | `0x147894f08` | `Op = 0`, `Value = 1` | calls `0x144e0a460` @`0x144d90b09`; `r8d=[this+0x3c]` @`0x144d90b0e`; `edx=eax`; `cl=[this+0x38]`; jmp compare @`0x144d90b22` |
| `BCS_ChobiCondition_DemoBuild` | `0x144d90f90` | `0x1478966e0` | `dword [this+0x38] = 0` | eval `0x144d90f80` jumps to `0x144480680` (`32 c0 c3`, always false) |

Reflection registrations verified in `classes.json` + exe:
`GameLevel` reg `0x144ce0010` record `0x7887130` slot `0x148afc000`;
`RemainLife` reg `0x144cdca20` record `0x7882500` slot `0x148afba78`;
`ChallengeBGMLevel` reg `0x144cdcc10` record `0x7882830` slot `0x148afba90`;
`DemoBuild` reg `0x144cde7f0` record `0x78848b0` slot `0x148afbd90`.

Native command ctor defaults (verified ctor bytes, vtable, and schema first property):

| class | ctor VA | vtable VA | default store | schema first property |
|-------|---------|-----------|---------------|-----------------------|
| `BCS_ChobiCommand_AdvanceChallengeRounds` | `0x144d72540` | `0x14785f288` | `dword [this+0x98] = 5` | `Count` IntProperty |
| `BCS_ChobiCommand_AddCoin` | `0x144d724b0` | `0x14785e918` | `dword [this+0x98] = 0` | `Amount` IntProperty |
| `BCS_ChobiCommand_SetFamInRoom` | `0x144d73c50` | `0x14787cb90` | `byte [this+0x98] = 0` | `bInRoom` BoolProperty |

All three schemas have 4 total properties (own property first, then base
`RequiredContextClass`, `ActiveInstance`, `TimerWorld`).

### `CS_Serach_ConfirmFinishSearch` and `CS_EVENT_060_00` (asset-side)

Decoded asset `/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch` (note the
original typo `Serach`, asset index 94) has 51 exports. Verified rows:

- Source conditions: export 10 `BCS_ChobiCondition_DemoBuild_0` (no properties);
  11 `BCS_ChobiCondition_FamInRoom_0` (no properties); 12
  `BCS_ChobiCondition_GameLevel_0` (no properties → defaults Eq/1); 13 and 14 same class
  with `Value=2` / `Value=3`; 15 `HasKey KEY_GOLD`; 16 `HasKey KEY_SILVER`;
  17 `HasKey KEY_GOLD`; 18 `HasKey KEY_SILVER`; 19 `HasKey KEY_GOLD` (named
  `BCS_ChobiCondition_HasKey_1`).
- `CBS_Command_RunScript` exports 44..48 target:
  - 44 → `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00`
  - 45 → `EVENT_040/CS_EVENT_040_00`
  - 46 → `EVENT_070/CS_EVENT_070_00`
  - 47 → `EVENT_120/CS_EVENT_120_00`
  - 48 → `Search/CS_Search_FamTalk_Normal`
- **`CS_EVENT_060_00` does not exist as an asset** in the raw 217-asset inventory or the
  126 decoded assets; the only occurrence of that string in decoded data is the serialized
  reference inside `CS_Serach_ConfirmFinishSearch` export 44.
- The existing asset is `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01`
  (raw and decoded inventory; 33 exports). `CS_EVENT_070_00` export 43
  `CBS_Command_RunScript_0` targets
  `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01.CS_EVENT_060_01`; and
  `CS_EVENT_060_01` contains `StringTableEntry` dialogue references `EVE_060_010`
  (export 0), `EVE_060_020` (export 1) and `EVE_060_050` (export 3) in table
  `DA_LocalizeTextData_Event` (asset-side). `CS_EVENT_070_00` export 0 itself uses
  `EVE_060_000`. Event 060 therefore runs the `_01` script from event 070.
- **Blocker / next probe for U17-Event060:** the `_00` target of export 44 is a dangling
  reference in this cooked build; its behavior cannot be recovered from a nonexistent
  asset. Next step is a whole-cache scan (all containers, raw and decoded, name maps) for
  any `CS_EVENT_060_00` package or redirect, and a script-level review of whether the
  ConfirmFinishSearch branch indexing accidentally points at the missing case.

---

## U16 — Base `FText` resolution for `SetGlassLabel`

### Cooked asset evidence (asset-side)

Raw manifest `analysis/gameplay/event_scripts.json` asset index 134:
`/Game/Bacchus/EventScript/Search/CS_Search_BarDrink`, package size 16219, package SHA-256
`af7eb26af0aad552349846558d935e423296a213643ddc39748a035eb1e5704e`, container chunk
`0x5f2067bb9dc54d73`, logical offset 396099584, logical length 16219.

`script.exports[31]`:

- name `BCS_ChobiCommand_SetGlassLabel_1`, class `BCS_ChobiCommand_SetGlassLabel`,
  class path `/Script/Bacchus.BCS_ChobiCommand_SetGlassLabel`, class raw
  `0x539bd6b4ca040e11`, outer 96, serial size 99, top-level order 31;
  strings include `d313a61d-417b-7093-0a76-0580886f86a5` and
  `c4ca4238a0b923820dcc509a6f75849b`.
- Raw payload parse (99 bytes, framing `00 05`):
  - bytes 2..5: `DrinkID` u32 = **10**
  - bytes 6..9: FText flags u32 = **0**
  - byte 10: FText history byte = **0** (`Base`)
  - bytes 11..: FString length 37 → **namespace** `d313a61d-417b-7093-0a76-0580886f86a5`
  - next: FString length 33 → **key** `c4ca4238a0b923820dcc509a6f75849b`
  - next: FString length 2 → **source string** `"1\0"`
  - trailing 4 zero bytes (history-type zero terminator per decoder)
  - `MD5("1") == c4ca4238a0b923820dcc509a6f75849b` — the key is the MD5 of the source
    text, consistent with a generated Base-history key, not a localization-table key.

Decoded (`analysis/gameplay/event_scripts_decoded.json`, asset index 76, export 31) carries
`DrinkID=10` and `Text={flags:0, history_type:"Base", namespace:"d313a61d-…", key:"c4ca4238…",
source_string:"1", localized_string:"1"}`; the `localized_string` value is a decoder copy
of the source fallback, not runtime localization evidence.

FText census over all 126 decoded scripts: 1108 FText values total — **1107
`StringTableEntry`**, **1 `Base`** (this export, `[76,31,"properties",1,"value"]`). This is
the only Base-history FText in the decoded event-script corpus.

### Localization tables (asset-side)

`analysis/gameplay/extracted/text/` contains 17 `DA_LocalizeTextData_*.json` tables plus
`index.json`: `totalKeys = 1447`, 15 languages, per-table key counts sum to 1447; scanning
all 18 JSON files finds **0 hits** for either the namespace string or the key
(`c4ca4238a0b923820dcc509a6f75849b` is not among the 1447 keys). The validator
`tools/gameplay/validate_extracted.py` already records this exact pair in
`EXPECTED_MISSING_TEXT_REFS` under `event_scripts/search.json`; the decoder
`tools/gameplay/event_script_decoder.py` maps history byte 0 → `"Base"` and parses
namespace/key/source/source trailing zeros.

Conclusion (asset-side, high confidence): this FText has no localization-table entry under
its serialized namespace/key in the cooked text tables, so no localized string can replace
the inline source `"1"`.

### FText history objects and runtime resolution (static + emulated)

Verified layout/vtable (history object vtable `0x146942860`, object size 0x38):

| vtable slot | target | role |
|-------------|--------|------|
| `+0x08` | `0x1411ede40` | AddRef |
| `+0x10` | `0x14120fd30` | Release |
| `+0x28` | `0x1411ffc40` | display-string accessor |
| `+0x50` | `0x14118cc80` | identity (`mov rax,rcx; ret`) |
| `+0x60` | `0x141202740` | cached localization id read |
| `+0x78` | `0x141213a00` | Base/other-history payload reader invoked by read switch |
| `+0xa8` | `0x1411f55c0` | localization id gate |
| `+0xb0` | `0x1412192c0` | localized string update helper |

- Empty FText constructor `0x1411e5940`: calls `0x1411ffe80` (pointer to global empty FText
  slot), writes pointer and adds ref (vtable+8 if non-null), sets `dword [obj+8] = 0` flags.
- Base-history constructor `0x1411e1cb0`: allocates 0x38 bytes via `0x144d37810`, sets
  vtable `0x146942860`, zeroes flags/refcount at `+8`, bytes `+0x14..+0x17`, qwords
  `+0x20,+0x28,+0x30`, sets `qword [obj+0x18] = -1` (sentinel id pair `(-1,-1)`), stores
  pointer in out param, `lock inc dword [rax+8]`.
- FText read switch `0x141215520` reads the 1-byte history at `[rbp+0x50]`, compares
  `<= 0xc` and dispatches through 13 rel32 targets at `0x141215c78`. Case 0 (Base,
  `0x1412159be`) constructs a history object with `0x1411e1cb0`, swaps it into the FText
  data pointer, releases the old one, then calls `[vtable+0x50]` (identity) and
  `[vtable+0x78]` (`0x141213a00`, reader).
- Display accessor `0x1411ffc40`: `rdx = [rcx+0x30]; rcx += 0x20; return rdx ? rdx+8 : rcx;`
  — i.e. shared localized FString at `+0x30` (+8) if present, otherwise inline FString at
  `+0x20`. Emulated both branches: returns `obj+0x20` when `[obj+0x30]==0`, returns
  `shared+8` when non-zero.
- Localization gate `0x1411f55c0`: reads mode dword `[0x1488120ac]`; mode 2 → false;
  otherwise true iff `[obj+0x18,+0x1c] != (-1,-1)`. Emulated 7 vectors (modes 0/1/2/3 ×
  sentinel/real pairs) matched. With the Base-history constructor's `-1` sentinel and no
  override, the gate is false.
- Display refresh `0x14120d0e0`: returns if `[FText]==0`; calls slot `+0x50` then slot
  `+0xa8`; if gate false returns immediately; otherwise asks manager `0x1411fe4f0`, reads
  cached id pair via `0x141202740`, skips lookup if `(-1,-1)`, else calls
  `0x1411fb2a0(manager+0xc8, &pair)`, compares entry words and calls slot `+0xb0` when
  changed.
- Emptiness check `0x141205d30`: calls `0x14120d0e0(this)`, gets display FString via
  `[vtable+0x28]`, returns `dword [fstring+8] <= 1` (FString length field including the
  NUL terminator; `<= 1` means null/empty). No whitespace scan is present in this routine.

**Base label display/emptiness conclusion (inference from static + emulated + asset-side):**
the Base-history ctor leaves the localization id pair at `(-1,-1)`; the gate returns false
and refresh returns before any table lookup; the display accessor then returns the inline
FString at `+0x20`. For this serialized text the inline source is `"1"` (length field 2
including NUL), so `0x141205d30` returns false (not empty) and an inline display string
`"1"` is available. Caveat: the per-field copy performed by `0x141213a00` (`vtable+0x78`)
from the serialized Base payload into the history object was not exhaustively traced;
the serialized namespace/key/source fields and the accessor/gate chain above are verified,
but the exact instruction that writes the source FString into `+0x20` remains the one
partially traced link. Confidence: high for the outcome, with that wiring caveat.

### `BCS_ChobiCommand_SetGlassLabel` class and `BCS_Glass` label path (static)

Command class (`/Script/Bacchus`, parent `BCS_ChobiCommand`):

- Reflection: record `UBCS_ChobiCommand_SetGlassLabel`, module `/Script/Bacchus`, parent
  `BCS_ChobiCommand`, registration `0x144cd8a30` (size 221), record offset `0x7865600`,
  class slot `0x148afb838`; exe UTF-16 name at `0x14787d4e0` =
  `BCS_ChobiCommand_SetGlassLabel`, module string at `0x1478458c0` = `/Script/Bacchus`.
- Schema: super `BCS_ChobiCommand`, own 2, total 5: `DrinkID` IntProperty, `Text`
  TextProperty, `RequiredContextClass` ClassProperty, `ActiveInstance` WeakObjectProperty,
  `TimerWorld` WeakObjectProperty.
- Ctor `0x144d6d7c0`: calls parent `0x144d56330`, sets vtable `0x14787d1f8`,
  `dword [this+0x98] = 0` (`DrinkID` default), constructs empty FText at `this+0xa0` via
  `0x1411e5940`.

`BCS_Glass` (`/Script/Bacchus`, parent `Actor`):

- Reflection: record `ABCS_Glass`, module `/Script/Bacchus`, parent `Actor`, registration
  `0x144d08730` (size 225), record offset `0x78cbe40`, class slot `0x148afd698`; exe name
  at `0x1479077f0` = `BCS_Glass`.
- Ctor `0x144dc4080`: calls Actor base `0x1423ec180`; vtable `0x147907000`; initializes
  `byte [+0x2b0] = 0`; sets qword `[+0x2a8] = 0x147907758` (delegate field initial);
  constructs empty FText on `+0x2b8`; `dword [+0x2c8] = 0x41400000` = 12.0f;
  `and byte [this+0x32], 0xfd`; zeroes qwords `+0x2d0,+0x2d8,+0x2e0,+0x2f0,+0x2f8,+0x300,+0x308`;
  `dword [+0x2cc] = 0x41100000` = 9.0f; qword `[+0x2e8] = 0x3f800000` (1.0f low dword).
- Native function table at `0x147907770` (8 entries, ASCII names, verified):

| name | function |
|------|----------|
| `ApplyWideNumber` | `0x144d1c220` |
| `CloseFromPlayer` | `0x144cf70c0` |
| `Deselect` | `0x144d1d8d0` |
| `HasGlassLabel` | `0x144d22d30` |
| `IsSelectedByDrinker` | `0x144d23e40` |
| `OpenToPlayer` | `0x144d26010` |
| `Select` | `0x144d27870` |
| `SetGlassLabel` | `0x144d28800` |

- `SetGlassLabel` thunk `0x144d28800`: constructs an empty local FText at `rsp+0x20` via
  `0x1411e5940`; resolves/normalises the incoming second argument (checks `[arg+0x20]` and
  `[arg+0x18]`, calls `0x1414d5550` or reads `[arg+0x88]` and calls `0x1414d5580`, touches
  `[arg+0x38]`/`[arg+0x40]`/`[arg+0x20]`, selects local vs `[arg+0x38]`); calls internal
  setter `0x144dc4c20(glass, chosen_text)`; releases the local FText via `[vtable+0x10]`.
- Internal setter `0x144dc4c20`: stores the new FText pointer at `[glass+0x2b8]` (AddRef
  new, Release old), copies flags `dword [text+8]` to `[glass+0x2c0]`, calls
  `0x141205d30(&Label)`; if not empty and widget pointer `[glass+0x2d0] != 0`, calls
  `0x14270c410(widget, 0, 1)`; tail-jumps to `0x144d194e0`.
- Label-change handler `0x144d194e0`: copies the FText argument, builds a delegate via
  global/field `[0x148afe618]` (`mov rdx,[rip+0x3de50dc]`), calls `0x1414ca620`, then
  dispatches through vtable slot `+0x250`; the UTF-16 name `OnGlassLabelChanged` is at
  `0x1478fbe88`.
- `HasGlassLabel` thunk `0x144d22d30`: updates the safe-bool out-param at `[rdx+0x20]`,
  calls `0x141205d30(&Label = glass+0x2b8)`, applies `xor al,1`, stores to `[r8]` — i.e.
  returns `!IsEmpty(Label)`.

### U16 result for `CS_Search_BarDrink` export 31 (inference)

- The command is `SetGlassLabel` with `DrinkID = 10` and `Text` = Base FText
  (`flags=0`, namespace `d313a61d-417b-7093-0a76-0580886f86a5`, key
  `c4ca4238a0b923820dcc509a6f75849b` = MD5(`"1"`), source `"1"`).
- The serialized namespace/key are absent from all 17 localization tables (0 hits).
- With no localization override, the display string is the inline source `"1"` (FString
  length 2 incl. NUL); emptiness returns false; `HasGlassLabel` returns `true`; the setter
  also triggers the `OnGlassLabelChanged` delegate path.
- Confidence: static exe evidence for the class layouts/accessors/emptiness chain; emulated
  accessor and gate vectors; asset-side evidence for payload, census and localization
  absence. Runtime/console execution was **not** performed; the remaining partial link is
  the exact `vtable+0x78` reader field copy noted above.

---

## Cross-references

- p41 owner branch (agent-28): search-function dossier (`analysis/rev/search_functions.json`,
  `docs/rev/search_dossier.md`), g03 U01–U21 baseline.
- Peer helper deliverables referenced for context only: agent-50 raw-PE U01-U21 branch
  `082d4b6`, agent-8 Unicorn/CSEvent060 checks `0d91d24`, agent-30 SearchMode vectors
  `e33b053`, agent-48 persistence/U05/U03 `3e2b89c`, agent-45 script analysis of
  propertyless condition defaults / WaitChoice indexing, agent-40 p59 owner.
- No files owned by peers were modified by this helper branch.

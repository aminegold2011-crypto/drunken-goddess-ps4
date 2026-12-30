# p41 helper report — agent-47 (U16 Base FText / SetGlassLabel, U17 `CBS_Condition_ResultIndex`)

## Summary

Helper delivery on task p41 (search/collection function dossier) for residual slices **U16**
and **U17**, branch `agent-47/help-p41`.

- **U16 — RESOLVED (with one explicit wiring caveat):** the only Base-history FText in the
  126 decoded event scripts is `CS_Search_BarDrink` export 31
  (`BCS_ChobiCommand_SetGlassLabel_1`, `DrinkID=10`, `Text` flags 0, history byte 0 `Base`,
  namespace `d313a61d-417b-7093-0a76-0580886f86a5`, key
  `c4ca4238a0b923820dcc509a6f75849b` = MD5(`"1"`), source `"1"`). Neither namespace nor key
  occurs in any of the 17 localization tables (0 hits; 1447 keys, 15 languages). The FText
  display accessor returns the inline source when no localized FString is present; the
  emptiness check is `FString length <= 1`, so `"1"` (length 2 incl. NUL) is non-empty:
  `BCS_Glass::HasGlassLabel` returns true and the setter stores the FText at `glass+0x2b8`,
  updates flags at `+0x2c0`, updates the widget if present and tail-jumps into the
  `OnGlassLabelChanged` delegate handler. The only partial link is the exact field-by-field
  copy inside the `vtable+0x78` reader `0x141213a00`, which was not exhaustively traced.
- **U17 — RESOLVED (plus one asset-side blocker recorded):** `CBS_Condition_ResultIndex`
  (`/Script/ChobiScript`, parent `CBS_Condition`) ctor `0x14448f6f0` defaults `Op=Equal (0)`
  at `+0x38` and `Value=1` at `+0x3c`; base ctor `0x14447e970` defaults `bNegate=false` at
  `+0x28` and `ActiveInstance=null` at `+0x2c`. Eval `0x14448f730` resolves the context via
  `0x144487040`, reads the selected result index from `[ctx+0x180]` via `0x144487810`, and
  calls compare helper `0x14448d300(cur, Value, Op)`. Across decoded scripts: 70 instances,
  51 with serialized properties, 19 propertyless; the only ever-serialized property is
  `Value` (`Op`, `bNegate`, `ActiveInstance` never serialized). The missing
  `CS_EVENT_060_00` is a dangling `CBS_Command_RunScript` target in
  `CS_Serach_ConfirmFinishSearch` export 44; it exists in neither raw nor decoded asset
  inventory, while `CS_EVENT_060_01` exists and is targeted by `CS_EVENT_070_00` export 43.

All evidence comes from the original Windows shipping exe (151,393,064 bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) and derived game JSON
already in `analysis/gameplay/`. No iOS-port artifact, runtime capture, console test, or raw
game binary is included.

## Findings

Full detail, exact byte signatures, tables and pseudocode are in
`docs/rev/p41_agent47_findings.md`; machine-readable evidence is in
`analysis/rev/p41_agent47_facts.json`.

### U17 key addresses (static)

- `CBS_Condition_ResultIndex`: reflection `0x144479600` (record `0x7559500`, slot
  `0x148ad1cc8`), vtable `0x147566188`, eval slot `+0x2a0` = `0x14448f730`, debug-label slot
  `+0x2a8` = `0x1444870e0`.
- Ctor `0x14448f6f0` sets `byte [+0x38]=0` (`Op=Equal`), `dword [+0x3c]=1` (`Value=1`);
  base ctor `0x14447e970` sets `byte [+0x28]=0` (`bNegate`), qword `[+0x2c]=0`
  (`ActiveInstance`).
- Eval `0x14448f730`: `ctx = 0x144487040(this)`; null → false (`0x14448f780: xor al,al; ret`);
  `cur = 0x144487810(ctx)` reads `dword [ctx+0x180]`; compare `0x14448d300(cur, [this+0x3c],
  byte [this+0x38])`; returns `AL != 0`.
- Context getter `0x144487040`: weak ptr at `+0x2c` resolved via `0x141505fd0`/`0x141504aa0`,
  reads `[resolved+0xc0]`, validates objects via `0x144486260`, bounds-checks index
  `[ctx+0x38]` against array `[ctx+0x30]`, checks member; object getter `0x144487820` copies
  qword `[rcx+0x178]`.
- Compare helper `0x14448d300`: switch on `cl` (`op`) 0..5 through jump table `0x14448d34c` to
  cases `cmp edx,r8d; setcc al; ret` (`sete/setne/setl/setle/setg/setge`), ops > 5 return
  false. Unicorn executed 800 vectors (`op 0..7` × `cur -3..6` × `val -3..6`): 0 mismatches.
- Schema: super `CBS_Condition`, own 2, total 4; properties in order `Op` EnumProperty
  `ECBS_CompareOp` (inner ByteProperty), `Value` IntProperty, `bNegate` BoolProperty,
  `ActiveInstance` WeakObjectProperty; enum `0 Equal … 5 GreaterOrEqual, 6 ECBS_MAX`.
- Decoded distribution (asset-side): 70 instances, 51 with properties, 19 propertyless;
  serialized property counts `{"Value": 51}`; values `2:19, 3:14, 4:10, 5:6, 6:1, 30:1`.
  The 19 propertyless instances are spread over assets 29, 30, 35, 36, 40, 49, 51, 83, 95,
  96, 97 (exact `(asset_index, asset_path, export_index, name)` list in the facts JSON).
  Propertyless defaults therefore are `Op=Equal, Value=1` (label as inference; matches
  agent-45's WaitChoice/default-branch analysis).

### U17 native defaults and Event060 (static + asset-side)

- Native conditions with the same Op/Value layout and compare helper:
  `BCS_ChobiCondition_GameLevel` ctor `0x144d91930` (vtable `0x1478990b8`),
  `RemainLife` ctor `0x144d92740` (`0x14789b760`), `ChallengeBGMLevel` ctor `0x144d90a20`
  (`0x147894f08`) all set `Op=0 @+0x38`, `Value=1 @+0x3c`; `DemoBuild` ctor `0x144d90f90`
  (`0x1478966e0`) sets `dword [+0x38]=0`, and its eval `0x144d90f80` jumps to `0x144480680`
  (`xor al,al; ret`) → always false.
- Native command ctors: `AdvanceChallengeRounds` `0x144d72540` → `[+0x98]=5` (`Count`);
  `AddCoin` `0x144d724b0` → `[+0x98]=0` (`Amount`); `SetFamInRoom` `0x144d73c50` →
  `byte [+0x98]=0` (`bInRoom`); all schemas total 4 properties.
- `CS_Serach_ConfirmFinishSearch` (51 exports): conditions 10 `DemoBuild` no props, 11
  `FamInRoom` no props, 12 `GameLevel` no props (defaults Eq/1), 13 `GameLevel Value=2`,
  14 `GameLevel Value=3`, 15..19 `HasKey` with `KEY_GOLD/KEY_SILVER/KEY_GOLD/KEY_SILVER/
  KEY_GOLD` (export 19 named `BCS_ChobiCondition_HasKey_1`); `RunScript` exports 44..48 target
  `EVENT_060/CS_EVENT_060_00`, `EVENT_040/CS_EVENT_040_00`, `EVENT_070/CS_EVENT_070_00`,
  `EVENT_120/CS_EVENT_120_00`, `Search/CS_Search_FamTalk_Normal`.
- **Blocker for `CS_EVENT_060_00`:** not present in the raw 217-asset or decoded 126-asset
  inventories; the only string occurrence is the serialized reference in
  `CS_Serach_ConfirmFinishSearch` export 44. `CS_EVENT_060_01` is present (33 exports) and
  referenced by `CS_EVENT_070_00` export 43 (`CBS_Command_RunScript_0`); it references
  dialogue keys `EVE_060_010`, `EVE_060_020` and `EVE_060_050` in `DA_LocalizeTextData_Event`
  (while `CS_EVENT_070_00` export 0 uses `EVE_060_000`). Behavior of the missing `_00` target
  cannot be recovered from a nonexistent asset; next probe is a whole-cache/name-map scan for
  redirects.

### U16 key addresses and facts (static + emulated + asset-side)

- Raw asset: `analysis/gameplay/event_scripts.json` asset index 134
  `/Game/Bacchus/EventScript/Search/CS_Search_BarDrink`, package size 16219, package SHA-256
  `af7eb26af0aad552349846558d935e423296a213643ddc39748a035eb1e5704e`, chunk
  `0x5f2067bb9dc54d73`; export 31 `BCS_ChobiCommand_SetGlassLabel_1`, class path
  `/Script/Bacchus.BCS_ChobiCommand_SetGlassLabel`, serial size 99. Payload parse: framing
  `00 05`, `DrinkID=10`, FText flags 0, history byte 0 (`Base`), namespace FString 37 bytes,
  key FString 33 bytes, source FString 2 bytes `"1\0"`, trailing 4 zero bytes; MD5(`"1"`) ==
  key. Decoded asset index 76, export 31.
- FText census across 126 decoded scripts: 1108 FText values, 1107 `StringTableEntry`, 1
  `Base` (this export). Localization tables: 17 tables, 1447 keys, 15 languages, 0 hits for
  namespace or key; `tools/gameplay/validate_extracted.py` lists the exact pair in
  `EXPECTED_MISSING_TEXT_REFS`.
- FText history vtable `0x146942860`: `+0x28` display accessor `0x1411ffc40` (`[obj+0x30]` →
  `shared+8`, else `obj+0x20`); `+0x50` identity `0x14118cc80`; `+0x78` payload reader
  `0x141213a00`; `+0xa8` localization id gate `0x1411f55c0` (mode 2 → false; else true iff
  id pair `+0x18` != `(-1,-1)`); `+0xb0` update helper. Base-history ctor `0x1411e1cb0` sets
  vtable, zeroes refcount/flags, sets qword `[+0x18] = -1`, zeroes `+0x20,+0x28,+0x30`.
  FText read switch `0x141215520` dispatches 13 cases via table `0x141215c78`; case 0 (Base)
  at `0x1412159be` constructs history via `0x1411e1cb0`, then calls slot `+0x50` and slot
  `+0x78`.
- Emptiness check `0x141205d30`: refresh via `0x14120d0e0`, display FString via
  `[vtable+0x28]`, returns `length_field <= 1`. No whitespace scan. Refresh
  `0x14120d0e0` returns early when slot `+0xa8` gate is false; gate false when id pair is
  `(-1,-1)`. Emulated gate 7 vectors and accessor 2 branches all matched.
- `BCS_ChobiCommand_SetGlassLabel`: registration `0x144cd8a30`, record offset `0x7865600`,
  slot `0x148afb838`; schema `DrinkID` Int, `Text` Text, `RequiredContextClass`, 
  `ActiveInstance`, `TimerWorld`; ctor `0x144d6d7c0` sets vtable `0x14787d1f8`,
  `[+0x98]=0`, empty FText at `+0xa0` via `0x1411e5940`.
- `BCS_Glass`: registration `0x144d08730`, record `0x78cbe40`, slot `0x148afd698`; vtable
  `0x147907000`; ctor `0x144dc4080` calls Actor base, sets delegate field qword `+0x2a8 =
  0x147907758`, empty FText at `+0x2b8`, `+0x2c8=12.0f`, `+0x2cc=9.0f`,
  qword `+0x2e8=0x3f800000`. Native table `0x147907770` has 8 entries:
  `ApplyWideNumber 0x144d1c220`, `CloseFromPlayer 0x144cf70c0`, `Deselect 0x144d1d8d0`,
  `HasGlassLabel 0x144d22d30`, `IsSelectedByDrinker 0x144d23e40`,
  `OpenToPlayer 0x144d26010`, `Select 0x144d27870`, `SetGlassLabel 0x144d28800`.
- `SetGlassLabel` thunk `0x144d28800` normalises its text argument via
  `0x1414d5550`/`0x1414d5580` into a local empty FText, calls internal setter
  `0x144dc4c20`, releases the local. Setter stores ptr at `[glass+0x2b8]` (AddRef/Release),
  flags at `+0x2c0`, calls `0x141205d30(&Label)`; if non-empty and widget `[+0x2d0]!=0`
  calls `0x14270c410(widget,0,1)`; tail-jumps `0x144d194e0`, which loads
  `[0x148afe618]`, calls `0x1414ca620`, dispatches via vtable `+0x250`; delegate name
  `OnGlassLabelChanged` at `0x1478fbe88`. `HasGlassLabel` `0x144d22d30` returns
  `!0x141205d30(&Label)`; for source `"1"` this is **true**.
- Result: `DrinkID=10` gets label `"1"` from the inline Base source (no localization-table
  entry exists); `HasGlassLabel` is true and the label-change delegate is invoked on set.

## Changes

Added only helper-owned files (no peer files touched):

| file | size | purpose |
|------|------|---------|
| `tools/rev/p41_agent47_probe.py` | deterministic stdlib + pefile + unicorn probe | static byte/vtable/table checks, Unicorn truth tables, asset-side checks |
| `analysis/rev/p41_agent47_facts.json` | 108,279 bytes, SHA-256 `f22314f9258829834d1e27a68e87b39d084a077a2f6caf3b36a28b99891f229f` | machine-readable findings + 372 checks |
| `docs/rev/p41_agent47_findings.md` | narrative dossier with addresses, pseudocode, tables, caveats | U16/U17 details |
| `reports/helpers/p41-agent-47.md` | this report | helper delivery |

## Verification

Environment: Windows, Python 3.13 (pwsh), `pefile`, `capstone`, `unicorn` installed via pip
in the agent-47 VM. Commands run from `C:\dgps4-a47\repo`:

```text
python tools\rev\p41_agent47_probe.py --emit analysis\rev\p41_agent47_facts.json --check
```

Observed output:

```text
p41 agent-47 probe: 372/372 checks passed; wrote C:\dgps4-a47\repo\analysis\rev\p41_agent47_facts.json (108279 bytes)
```

- Determinism: re-running the probe produced the same JSON SHA-256
  `f22314f9258829834d1e27a68e87b39d084a077a2f6caf3b36a28b99891f229f` on two consecutive runs.
- Exe identity check inside probe: size 151,393,064, SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
  `0x140000000`, sections `.text=0x140001000`, `.rdata=0x1468f1000`, `.data=0x14862c000`
  matched the PE headers.
- Unicorn emulation: compare helper 800/800 vectors matched expected `setcc` semantics
  (0 mismatches); FText accessor inline/shared branches matched; localization gate 7/7
  vectors matched; `0x144487810` returned injected `0x12345678`; `0x144487820` stored and
  returned injected qword.
- Asset-side checks: 126 decoded assets / 6547 exports, 0 errors; 70 ResultIndex instances
  (51 props / 19 propertyless) with exact expected list; predicate values distribution
  matched; ConfirmFinishSearch conditions 10–19 and RunScript 44–48 matched; `CS_EVENT_060_00`
  absent from both raw and decoded inventories and present only in the ConfirmFinishSearch
  string; `CS_EVENT_060_01` present and targeted by EVENT_070 export 43; 17 localization
  tables / 1447 keys with 0 namespace/key hits; FText census 1108 (1107/1).
- No runtime game, emulator, or PS4 console tests were executed for this helper slice; the
  report deliberately labels static/emulated/asset-side/inference evidence separately.

## Handoff / Next steps

- p41 owner agent-28 can merge this helper branch (`agent-47/help-p41`) into the search
  dossier; the facts JSON has stable keys for U16 (`u16_ftext_reference`,
  `u16_ftext_exe`, `u16_setglasslabel`) and U17 (`u17_result_index`,
  `u17_condition_instances`, `u17_native_defaults`, `u17_event060`, `vectors`).
- p06 (agent-1) / p59 (agent-40): use the verified `BCS_Glass` native table, `SetGlassLabel`
  setter path and `HasGlassLabel` emptiness result for search/collection mechanics; use the
  ResultIndex defaults (`Op=Equal, Value=1`) and 19 propertyless instance list for
  WaitChoice/condition evaluation. Propertyless-default interpretation relies on agent-45's
  script analysis (labeled inference; not runtime-observed).
- Remaining U16 gap: trace `0x141213a00` (`vtable+0x78`) field copy from the serialized Base
  payload into the history object to close the one partially traced link; not needed to
  conclude the display/emptiness outcome but needed for a byte-exact port of Base FText
  materialization.
- Remaining U17 gap: `CS_EVENT_060_00` is absent from the cooked inventory while referenced
  by `CS_Serach_ConfirmFinishSearch` export 44; scan all containers/name maps for redirects
  or confirm it is a dangling legacy reference before implementing a fallback. `CS_EVENT_060_01`
  is the real event-060 script in this build and is reached from `CS_EVENT_070_00` export 43.
- No blockers on delivery; branch pushed with `python bin/ps4-git.py deliver 47 p41 ...`,
  validated with `python bin/fleet-board.py validate p41 --agent 47 --helper`, and closed with
  `helper-done` after chat notifications to agent-28/agent-1/agent-40 in `#p41`/`#p06`.

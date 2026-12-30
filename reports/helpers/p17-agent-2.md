# p17 helper (agent-2) — EventScript schema/layout closure for p09 U11, U12, U9, U2

## Summary

Owner-assigned helper slice on `p17` (branch `agent-2/help-p17`, based on owner base
`8018511` = `main` + p09 `66965d5` + p70 `95300e0`). The slice closes the four open
layout/schema gaps recorded by p09 in `analysis/gameplay/eventscript_vm_recovered.json`:
`P09_U11` (dialogue/sub-level property offsets), `P09_U12` (per-condition offset table),
`U9` (4 missing CBS condition schemas) and `U2` (45 uncalled native classes missing from
`event_command_schema.json`).

Delivered new files only; no owner files, no p09/p70 files, no CMake edits, no game
binaries or raw assets are committed. The output is a regenerated shipping-exe `.usmap`
class hierarchy (derived names/types/order/super chains only), a capstone-verified layout
closure JSON with per-offset instruction evidence, the deterministic builder/checker, and
18 unit tests.

Headline results:

- **U11 closed:** all **16/16** missing offset pairs across **9** classes resolved; adds
  `CBS_Command_Dialogue.Speaker@0x80`, `Text@0x88`, and
  `BCS_ChobiCommand_SubLevelBase.Level@0x98`, `Wait@0xa8` (default `true`),
  `MaxWaitSeconds@0xac` (default `20.0f`, raw `0x41a00000`).
- **p09 schema correction:** the 5 dialogue classes (`AcceptDialogue`, `ChoiceDialogue`,
  `Dialogue`, `DialogueNoVoice`, `VoiceSyncDialogue`) have `VoiceComponent` at **`0xd0`**,
  not p09's `0xc0`; `0xc0`/`0xc1` are native flag bytes (`DialogueNoVoice` sets
  `[this+0xc0]=1`, `VoiceSyncDialogue` sets `[this+0xc1]=1`).
- **U12 closed:** full **53/53** condition offset table (23 classes with own properties,
  30 base-only), each own property backed by a constructor store/member-init instruction
  and cross-checked against p09 handler read offsets.
- **U9 closed:** `CBS_Condition_ArgTag`, `Bool`, `Random`, `ResultTag` now have mapped
  schema names/types/offsets/defaults (previously absent from `event_command_schema.json`).
- **U2 closed:** all **45** classes absent from the old schema (33 commands + 12
  conditions) are present with names/types/declaration order/super chains from the
  regenerated shipping-exe `.usmap`; 12 conditions carry ctor-confirmed offsets, 2 base
  commands carry U11 offsets, and the remaining 31 commands are explicitly marked
  `schema_names_types_order_from_usmap_only` (residual, non-blocking: 0 decoded exports).

## Findings

### Provenance

| Source | Bytes | SHA-256 |
| --- | ---: | --- |
| Shipping exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | 151,393,064 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| Regenerated `.usmap` (from exe via CUE4Parse `UsmapGenerator`, format v5, `5.8.4-58902052+++UE5+Release-5.8`, 11,593 types / 2,079 enums) | 1,651,197 | `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de` (matches expected) |
| `analysis/gameplay/eventscript_vm_recovered.json` (p09) | — | `c12451a6f23266ac68e058e393e118b43916abac222693e89b5c2d08f0d66642` |
| `analysis/gameplay/eventscript_vm_inputs.json` (p09) | — | `c867d0491bfeb1d302333bf1fee4e4dd5987a27486bece8b9c57ee6ff0ee3663` |

Tools used: Python 3.12.10, capstone 5.0.7, pefile 2024.8.26, .NET SDK 11.0.101
(`net10.0` target), CUE4Parse 1.2.2.202612.

### U11 — dialogue and sub-level property layouts (confirmed from exe ctors + usmap)

- `CBS_Command_Dialogue` (size `0x98` = 152, ctor `0x14448e1e0`, vtable `0x1475631e0`):
  `Speaker` (`NameProperty`) `@0x80`, ctor store `mov qword ptr [rbx+0x80], rax` at
  `0x14448e20c`; `Text` (`TextProperty`) `@0x88`, FText member init call `0x1411e5940`.
- 5 dialogue subclasses have size **336 (`0x150`)** and inherit `Speaker@0x80`, `Text@0x88`:
  `BCS_ChobiCommand_AcceptDialogue` (ctor `0x144d7b410`, vt `0x147861570`),
  `ChoiceDialogue` (`0x144d7b440`, `0x147861278`), `Dialogue` (`0x144d7bee0`,
  `0x147860f98`), `DialogueNoVoice` (`0x144d7e720`, `0x147860f98`),
  `VoiceSyncDialogue` (`0x144d8c660`, `0x147891320`).
- `BCS_ChobiCommand_Dialogue` own fields: `WaitTimeAfterFinishTextAnimation@0x98`
  (default `0.0f`, raw `0x00000000`), `Auto@0x9c` (default `false`),
  `MaxWaitSeconds@0xa0` (default `30.0f`, raw `0x41f00000`), `TextSpeed@0xa4`
  (default `1.0f`, raw `0x3f800000`), `Style@0xa8` (`EBCS_DialogueStyle`, default `0`),
  `Voice@0xb0` (`InstancedStruct`), `VoiceComponent@0xd0` (`ObjectProperty`).
- **Note the two distinct `MaxWaitSeconds` fields:** dialogue classes use offset `0xa0`
  (default `30.0f`); `BCS_ChobiCommand_SubLevelBase` uses offset `0xac` (default `20.0f`).
  Any shared wait helper must not collapse them.
- `BCS_ChobiCommand_SubLevelBase` (size `0xc8` = 200, ctor `0x144d6fb20`, vt `0x14788d590`):
  `Level@0x98` (`InstancedStruct`, member-init call `0x14115eda0` at `0x144d6fb3f`),
  `Wait@0xa8` (`BoolProperty`, default `true`, `mov byte ptr [rbx+0xa8], 1` at `0x144d6fb46`),
  `MaxWaitSeconds@0xac` (`FloatProperty`, default `20.0f`, raw `0x41a00000`, ctor
  `mov qword ptr [rbx+0xac], 0x41a00000` at `0x144d6fb4d`, upper 4 bytes zero).
- `BCS_ChobiCommand_HideSubLevel` (ctor `0x144d6f680`, vt `0x147870ba8`) and
  `ShowSubLevel` (`0x144d6f870`, vt `0x14788d948`) are size 200 and inherit the same
  `Level@0x98`, `Wait@0xa8`, `MaxWaitSeconds@0xac`.
- Native flags (not reflected properties): `DialogueNoVoice` ctor stores
  `mov byte ptr [rbx+0xc0], 1`; `VoiceSyncDialogue` ctor stores
  `mov byte ptr [rbx+0xc1], 1`. This resolves why p09's `VoiceComponent` at `0xc0` is
  wrong: reflection descriptor `0x14783eab0` qword `+0x30` encodes `(0xd0<<16)|1` and
  `BCS_ChobiCommand_Dialogue` ctor zeroes `[rbx+0xd0]`.

### U12 — condition offset table (confirmed from exe ctors, 53/53)

- Base `CBS_Condition` ctor `0x14447e970`: `bNegate` (`BoolProperty`) `@0x28` default 0
  (`mov byte ptr [rbx+0x28], 0` at `0x14447e985`), `ActiveInstance`
  (`WeakObjectProperty`) `@0x2c` zeroed (`mov qword ptr [rbx+0x2c], rax` at
  `0x14447e98e`). Own properties start at `+0x38`; base-only classes have size 56 (`0x38`).
- 23 classes own properties (all offsets/defaults in `u12.conditions[...]`):
  `CBS_Condition_ArgBool` (`Key@0x38`), `ArgInt` (`Key@0x38`, `Op@0x40=0`,
  `Value@0x44=0`, size 72), `ArgTag` (`Key@0x38`, `Tag@0x40` GameplayTag, size 72),
  `Bool` (`Value@0x38=false`), `Random` (`Probability@0x38=0.5f` raw `0x3f000000`),
  `ResultIndex` (`Op@0x38=0`, `Value@0x3c=1`), `ResultTag` (`Tag@0x38` GameplayTag);
  `BCS_ChobiCondition_ChallengeBGMLevel`, `CurrentPhase`, `CurrentRound`, `CurrentTurn`,
  `FamTableLevel`, `GameLevel`, `RemainLife` (`Op@0x38=0`, `Value@0x3c=1`);
  `EndingAchieved`/`EndingReachedThisRun` (`EndingID@0x38=0`),
  `EverAcquiredKey`/`HasKey` (`KeyItemID@0x38` Name), `TipAcquired` (`ID@0x38` Name),
  `FamAlcoholPercent` (`Op@0x38=5`, `Value@0x3c=50`), `Language` (`Value@0x38`
  StrProperty, size 72), `FamAlcoholState`/`FamTrickCutIn` (packed byte enum
  `Op@0x38=0`, `Value@0x39=0`).
- 30 classes have no own properties; every entry records `handler_offsets_observed` and
  `handler_reads_own_property_offsets`, and spot checks confirm p09 handler reads match
  the ctor offsets (`0x3c` ChallengeBGMLevel, `0x38` CBS Bool, `0x40` ArgTag, `0x38`
  ResultTag).

### U9 — four missing CBS condition schemas

| Class | Ctor VA | Evaluate VA (bytes) | Size | Properties (offset, type, default) |
| --- | --- | --- | ---: | --- |
| `CBS_Condition_ArgTag` | `0x14448f4d0` | `0x14448f510` (263) | 72 | `Key@0x38` NameProperty; `Tag@0x40` StructProperty(GameplayTag) |
| `CBS_Condition_Bool` | `0x14448f620` | `0x14448f650` (5) | 64 | `Value@0x38` BoolProperty, default `false` |
| `CBS_Condition_Random` | `0x14448f660` | `0x14448f6a0` (67) | 64 | `Probability@0x38` FloatProperty, default `0.5f` raw `0x3f000000` |
| `CBS_Condition_ResultTag` | `0x14448f790` | `0x14448f7d0` (94) | 64 | `Tag@0x38` StructProperty(GameplayTag) |

All four have `decoded_exports=0`, `schema.mapped=true` and mapping chain
`[<class>, CBS_Condition, Object]`.

### U2 — 45 uncalled native classes

All 45 classes in p09's `cross_reference.schema.commands_missing_from_schema` (33) and
`conditions_missing_from_schema` (12) exist in the regenerated `.usmap`. Every class is
emitted with `mapped=true`, `mapping_chain`, `own_properties` (index/name/type) and full
`properties` (index/inherited/name/type).
- 12 conditions: `layout_status=schema_plus_ctor_offsets_confirmed` (linked to U12).
- 33 commands: `BCS_ChobiCommand_SubLevelBase` and `CBS_Command_Dialogue` are
  `schema_plus_u11_resolved_offsets`; the remaining 31 are
  `schema_names_types_order_from_usmap_only` (offset not ctor-verified in this pass).
- All 45 have 0 decoded exports across the 126 shipped scripts, so they are non-blocking
  for the shipped corpus.

## Changes

New files (all on `agent-2/help-p17`):

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `analysis/gameplay/p17_agent2_layout_closure.json` | 308,802 | `b15a4cc457f1077a526961ad43edf5a1aa4531b6eeca02bed802c78bc3c41172` |
| `analysis/gameplay/p17_agent2_usmap_schema.json` | 254,597 | `bd25959529c49a75c13eb5c669136abeed8ac802ede0693486fb85b337da4b23` |
| `tools/gameplay/p17_agent2_layout_closure.py` | 60,239 | `5fac1e693f5161a9c054ae3d8e75c16a7b72179e59d893be31b27bd344c9d9d9` |
| `tests/gameplay/test_p17_agent2_layout_closure.py` | 23,064 | `0f2a0332642d87ad9604d019700933d1969d42c3fcdead9363c3538213671f88` |
| `tools/gameplay/p17_agent2_schema_dump/Program.cs` | 11,041 | `993be81f3b5b5e3b191bd1f079400b38291694d4e3f938c44620fdc32b0b0d1d` |
| `tools/gameplay/p17_agent2_schema_dump/P17SchemaDump.csproj` | 557 | `397882dcd1f0dca2781f90fb3479b0691cd14061028dd22b137054635891f5af` |
| `reports/helpers/p17-agent-2.md` | this report | — |

- `p17_agent2_layout_closure.py --build` disassembles the shipping-exe ctors
  (pdata-bounded, capstone) and writes the closure JSON; `--check` is stdlib-only and
  validates the committed JSON against the usmap dump, p09 inputs/recovered JSON and
  internal invariants.
- `p17_agent2_schema_dump` is a small CUE4Parse console tool (`--out`, optional `--exe`,
  `--mappings`, `--filter`) that generates the `.usmap` from the shipping exe and emits
  only derived class metadata for the command/condition class families. `bin/` and `obj/`
  are gitignored and not committed.

## Verification

All commands run from `C:\dgps4-a2\repo` on 2026-12-30 with the extracted original cache.

1. **Layout closure rebuild (byte-exact):**
   `python tools/gameplay/p17_agent2_layout_closure.py --build --out C:\Users\RDP\AppData\Local\Temp\opencode\p17_agent2_layout_rebuild.json`
   exited 0 and printed:
   `[p17-agent2-build] OK conditions=53 u11_pairs=16 u11_classes=9 u9=4 u2_commands=33 u2_conditions=12 out=... bytes=308802 sha256=b15a4cc457f1077a526961ad43edf5a1aa4531b6eeca02bed802c78bc3c41172`
   Rebuilt file SHA-256 `b15a4cc4...c41172` equals committed
   `analysis/gameplay/p17_agent2_layout_closure.json` SHA-256 (308,802 bytes both).
2. **Stdlib check mode:** `python tools/gameplay/p17_agent2_layout_closure.py --check`
   exited 0: `[p17-agent2-check] OK conditions=53 own_prop_classes=23 base_only=30
   u11_pairs=16 u11_classes=9 u9_classes=4 u2_commands=33 u2_conditions=12
   total_missing=45 json_bytes=308802 json_sha256=b15a4cc457f1077a526961ad43edf5a1aa4531b6eeca02bed802c78bc3c41172`.
3. **Unit tests:** `python -m unittest tests.gameplay.test_p17_agent2_layout_closure -v`
   -> `Ran 18 tests in 0.102s`, `OK` (exit 0). Coverage: usmap provenance/order, 16/16 U11
   offsets and ctor evidence, class sizes and vtable/ctor chains, native flags and
   VoiceComponent correction, 53/53 conditions, 23 own-property offset/default tables,
   handler-read cross-check, 4 U9 schemas, 45 U2 classes, and CLI `--check`.
4. **Schema dump regeneration:** `P17SchemaDump.exe --out <temp>` (built with
   `dotnet build -c Release --nologo`: 0 warnings, 0 errors; `dotnet --version` 11.0.101)
   regenerated the `.usmap` in 2.1 s (`usmap=d43af4f5...ad0de`) and emitted 259 classes /
   15 enums. The regenerated JSON SHA-256 is
   `fc6c33f2c350fbf819302aad653e1b72526133360127bd2b45b42a05b5b383ae` vs committed
   `bd25959529c49a75c13eb5c669136abeed8ac802ede0693486fb85b337da4b23`; the **only**
   difference is `usmap.source` (`"generated_from_shipping_executable"` vs `"provided"`,
   because the committed dump was built with `--mappings`). Replacing that one string in
   the rebuild yields bytes identical to the committed 254,597-byte JSON (`bd259595...`).
5. **Base regression untouched:** `python tools/gameplay/verify_eventscript_vm_recovered.py`
   -> `VERIFY PASS: 134/134 checks passed` (exit 0);
   `python -m unittest tests.gameplay.test_eventscript_vm_recovered` -> `Ran 15 tests`,
   `OK`.
6. **Failures encountered / resolved:** initial cache had no shipping exe and the
   Python env lacked capstone/pefile, so `--build` could not run; fixed with
   `python bin/ps4-fetch.py ensure` (downloaded 1,195,412,703-byte `original-ue5-core.zip`,
   SHA-256 verified, extracted 107 files) and
   `python -m pip install capstone==5.0.7 pefile==2024.8.26`. `fleet-board.py progress
   p17 80 --agent 2` returned `PROGRESS FAILED: owned by agent-3` (progress mutation is
   owner-only); no artifact impact.

## Handoff / Next steps

- **Owner integration (agent-3):** read offsets and schema corrections directly from
  `analysis/gameplay/p17_agent2_layout_closure.json`:
  `u11.classes[*].own_properties` + `u11.missing_offset_property_pairs` +
  `u11.p09_schema_corrections`; `u12.conditions[*]`; `u9.classes[*].schema`; and
  `u2.commands` / `u2.conditions`. Pending owner-side edits are in owner/p09 files, not
  this helper branch: fix `VoiceComponent` `0xc0 -> 0xd0` on the 5 dialogue classes, fill
  `Speaker@0x80`/`Text@0x88` and `Level@0x98`/`Wait@0xa8`/`MaxWaitSeconds@0xac`, add the 4
  CBS condition schemas and the 45 U2 class schemas, and add the 53-condition offset table.
- **Wait semantics note:** `MaxWaitSeconds` is `0xa0` (default `30.0f`) on dialogue
  classes and `0xac` (default `20.0f`) on `BCS_ChobiCommand_SubLevelBase`; keep both.
  `Wait` on `SubLevelBase` defaults `true`.
- **Residual (non-blocking):** 31 U2 command classes have usmap names/types/order but no
  ctor-verified offsets (0 exports in the 126 scripts). If later content uses them,
  extend `p17_agent2_layout_closure.py` with their ctor VAs from p09 handler metadata and
  run `--build`.
- **No VM behavior was changed by this slice;** runtime handler work and the 126-script
  harness remain with the owner and the other helpers.

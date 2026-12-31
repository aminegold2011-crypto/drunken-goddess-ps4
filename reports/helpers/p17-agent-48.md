# p17 — agent-48 helper: generated p09 EventScript handler contract tables

## Summary

Delivered the generated EventScript handler-contract tables and generator/test
suite for all **173 command classes** and **53 condition classes** recovered by
p09, on branch `agent-48/help-p17` based on owner branch `origin/agent-3/p17`
at `8018511` (`main` + p09 recovered dossier + p70 host VM harness).

No owner files (`src/story/src/vm.cpp`, `vm.hpp`, `command_table.cpp`,
`command_handlers.hpp`, owner tests) were edited. The delivery is four new
files plus this report; all inputs are committed JSON manifests, no original
game binaries/media are read by the generator.

## Changes

New files:

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `tools/gameplay/gen_eventscript_handler_contract.py` | 31324 | `bca809eaf97319441293fad692c100bef4526e05fde5eb62475edc515bc50622` |
| `tests/gameplay/test_eventscript_handler_contract.py` | 40893 | `3ac69e1bcc8b895bd0e1819ddc5e7b002331aafa27dac2088b3e959f1821e5d5` |
| `analysis/gameplay/eventscript_handler_contract.json` | 1746332 | `557caf04e50cf3f67e1c511df298ba608cf1ac2fa59abc1aa540b8f01047b90a` |
| `docs/gameplay/eventscript_handler_contract.md` | 14343 | `e45019e947ac61d987e0c72f49af12227621d067da2b5c70c4891a4329f05b15` |

What the contract contains per command/condition:

- Family/kind/parent/category/event_kind/decoded export count.
- Native handler `vtable`, `slot84_va`, `execute_va`/`evaluate_va`, sizes,
  `ctor_va`, registration/register-native VAs, vtable entry and shared-handler
  list. All 169 native commands have `execute_va`; all 53 conditions have
  `evaluate_va`.
- Return-contract class and raw/literal/dynamic return tokens plus VM contract.
- Compact property schema: mapping chain, own properties, layout source/offset,
  layout completeness flags, property type descriptors and observed
  present/omitted/distinct counts (per-value `top_values` histograms and full
  pseudocode excerpts stay in p09 and are referenced by hash/evidence file).
- Compact observed usage (`export_count`, script count, example site, never
  serialized properties).
- Semantics source/summary/confidence and handler summaries.
- Blueprint Kismet resolution for the 4 script-used BP command classes
  (`bp_resolution` steps, entry offsets, `FinishExecute` calls, all 17 decoded
  occurrence sites), constructor defaults from 18 native constructors (37
  fields), the 153 RunScript references (152 resolved, 1 original missing
  target `CS_EVENT_060_00`), execution model/vm_core/vtable contract,
  serialization contract, 126-script validation summary and all 12 carried p09
  unknowns/blockers.

Generator and test corrections made while grounding against the actual p09
dossier at `8018511`:

- `serialization_model`, `ctor_correction_note`, `observed_literal_counts`,
  `never_serialized_property_frequency`, `hide_comic_blackout_wait_true_exports`
  and `backward_jump_exports` live under
  `serialization.defaults_and_omissions`; the generator now compacts them from
  there instead of silently omitting them.
- Command entries now explicitly carry `handler_meta` (including JSON `null`
  for the 4 BP classes, which have no native handler meta).
- Summary/doc now report mapped/unmapped schema counts and the semantics split
  (31 native commands with p38 `curated` semantics, 4 BP commands with
  `decoded_kismet_bytecode` semantics, 27 curated conditions, 138 native
  derived command summaries).

## Findings

- Coverage: 173 commands (BCS 157, CBS 12, BP 4) and 53 conditions (BCS 46,
  CBS 7). Decoded cross-check: 126 scripts, 6547 exports (126 roots, 6054
  command exports, 367 condition exports), 6541 properties; all class export
  counts match p09 exactly.
- Return contracts: commands = 91 `returns_false`, 54 `returns_true_and_false`,
  13 `void_or_unspecified`, 6 `returns_false_or_dynamic`, 4
  `blueprint_ubergraph_event`, 3 `returns_true`, 2 `returns_dynamic_bool`;
  conditions = 53 `boolean_condition`.
- Schema mapping: 169/173 command schemas mapped (only the 4 BP classes are
  unmapped, with zero properties); 41/53 condition schemas mapped (12 unmapped
  condition classes all have zero decoded exports). Mapped schema properties
  total 1071 (962 command + 109 condition) across 12 property kinds.
- `handler_meta` comes from r02 for 41 native commands and r27 for 128 native
  commands; BP commands have none.
- Shared-handler relationship outside the 173-class used catalog:
  `BCS_ChobiCommand_CountUpFamAlcoholMax` points to native subclass
  `BCS_ChobiCommand_CountUpFamAlcoholMaxToLevel`, which is declared in
  `analysis/gameplay/classes.json` (`native_classes`) but is not one of the 173
  script-used command classes. The test verifies this cross-file relationship
  and every in-catalog shared handler pair (same execute/evaluate VA).
- Layout gaps (7 mapped commands): `AcceptDialogue`, `ChoiceDialogue`,
  `Dialogue`, `DialogueNoVoice`, `VoiceSyncDialogue` lack offsets for
  `Speaker`/`Text`; `HideSubLevel`/`ShowSubLevel` (inherit from uncalled
  `BCS_ChobiCommand_SubLevelBase`) have no layout source and lack
  `Level`/`Wait`/`MaxWaitSeconds` offsets.
- Constructor defaults: `BCS_ChobiCommand_FadeOut.Color` (offset `0x9c`,
  default dword `4278190080` = opaque black, 0 present / 74 omitted) is the sole
  field with `default_comparison_supported=false` and
  `explicit_present_equals_default=null`; omission consistency is still true.
  All other 36 fields are directly comparable with 0 explicit values equal to
  default. The generated doc calls this out explicitly.
- RunScript missing target: `Search/CS_Serach_ConfirmFinishSearch` export 44
  `CBS_Command_RunScript_0` (outer export 20) targets absent
  `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`; contract carries
  the p09 native behavior (`0x14448eb60` / `0x144484390` resolver, log
  `UNK_14756c310`, returns 0, no fallback/aliasing). `CS_EVENT_060_01` exists
  and is referenced elsewhere; it is not aliased.
- U2 remains as documented in p09: 33 native command classes exist outside the
  173 script-used command catalog (they have 0 decoded exports and are not in
  the recovered contract); 12 condition classes are likewise schema-unmapped
  and unused. No behavior was invented for them.

## Verification

All commands run from `C:\dgps4-a48\repo` (Python 3.12.10):

```text
python tools\gameplay\gen_eventscript_handler_contract.py
  wrote analysis/gameplay/eventscript_handler_contract.json (1746332 bytes, sha256 557caf04e50cf3f67e1c511df298ba608cf1ac2fa59abc1aa540b8f01047b90a)
  wrote docs/gameplay/eventscript_handler_contract.md (14343 bytes, sha256 e45019e947ac61d987e0c72f49af12227621d067da2b5c70c4891a4329f05b15)

python tools\gameplay\gen_eventscript_handler_contract.py --check
  PASS  handler contract matches regenerated output (analysis/gameplay/eventscript_handler_contract.json, docs/gameplay/eventscript_handler_contract.md)
  exit 0

python tools\gameplay\gen_eventscript_handler_contract.py --check --recovered analysis/gameplay/eventscript_vm_recovered.json --decoded analysis/gameplay/event_scripts_decoded.json
  PASS ... exit 0

python -m unittest tests.gameplay.test_eventscript_handler_contract -v
  Ran 16 tests in 0.374s
  OK
```

Source hashes pinned by the contract and tests:

- `analysis/gameplay/eventscript_vm_recovered.json`: sha256
  `c12451a6f23266ac68e058e393e118b43916abac222693e89b5c2d08f0d66642`
- `analysis/gameplay/event_scripts_decoded.json`: sha256
  `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`

The 16 tests verify deterministic regeneration/`--check`, source hashes, all
173 command and 53 condition entries against p09, independent decoded export
counts/properties/occurrences, all return-contract distribution counts, all 7
layout gaps, schema mapping splits, shared handler relations (including the
declared out-of-catalog subclass), all 18 constructor default classes / 37
fields recomputed from decoded exports, the missing RunScript target and
native behavior, the 12 carried unknowns, execution/serialization contract
fields, and generated-doc snapshot markers. The raw JSON assertions confirm no
`"pseudocode_excerpt":`, `"excerpt":` or `"top_values":` payloads were copied
into the contract.

## Handoff / Next steps

Owner agent-3 can consume `analysis/gameplay/eventscript_handler_contract.json`
as the implementation contract table and regenerate with the documented two
commands after any p09 dossier update. No unresolved work remains in this
helper slice. Residual gaps are the carried p09 blockers (layout gaps for
dialogue/sublevel classes, uncalled native classes in U2, missing RunScript
asset U3, partial FamDefeatSealedOnCheer decompilation U4, and BP
`FinishExecute` residual native-body unknown P09_U10) and are documented in
the contract/doc without invented behavior.

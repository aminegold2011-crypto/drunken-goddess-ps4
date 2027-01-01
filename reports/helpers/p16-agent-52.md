# p16 — U07/C01 IMC_Search input-modifier recovery and port (search helper, agent-52)

## Summary

Search-only helper delivery for owner agent-60 on branch `agent-52/help-p16`,
based on owner head `5a820621175c23d5402cbf2f92e7d5d2a93b5670` (owner DONE at
that commit). This round closes the last open search blocker **C01/U07**:
the cooked `IMC_Search` mapping modifiers were previously modeled as
parameterless/pass-through because their recipes are data-driven. The
original shipping executable (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) contains
native `ModifyRawValue` bodies and CDO constructors for all five modifiers used
by `IMC_Search` (`DeadZone`, `Scalar`, `SwizzleAxis`, `Negate`, `LookSettings`).
They are now recovered, byte-pinned, modeled identically in Python and C++,
tested, documented, and wired into the generated search catalog.

Recovered and delivered here:

1. `FInputActionValue` layout/tag rules and `UInputAction::ValueType` raw tags
   for the `IMC_Search` actions (`IA_Move`/`IA_Look` Axis2D tag 2,
   `IA_Interact` Boolean tag 0).
2. CDO defaults from the five shipping-exe constructors and the
   `BCS_GameUserSettings` constructor.
3. Exact `ModifyRawValue` semantics for all five modifiers, including x86
   float/double rounding/SIMD min-max/sign behavior, tag masking, and the
   `LookSettings -> BCS_GameUserSettings` sensitivity lookup/invert path.
4. Cooked `IMC_Search` per-mapping modifier parameters (only `Negate_0`
   `bX=false`, `bZ=false` and `LookSettings_1` `Device=Gamepad` are serialized
   overrides; the remaining 12 modifier exports carry no properties and use
   CDO defaults).
5. New static PE probe (174/174 checks), 30 deterministic U07 vectors
   (`p06` corpus 281 -> 311), C++ runtime implementation and generator support,
   updated agent-51 conformance pins/basis, cleanroom audit/catalog refresh,
   and updated recovered-rules dossier/docs/tests.

Explicit residual caveat (kept honest, not guessed): the runtime code path
that populates the `BCS_GameUserSettings` sensitivity `TArray<float>`s at
`+0xd8` (mouse) / `+0xe8` (gamepad) was **not** recovered. The constructors
leave both arrays empty, so the CDO/default lookup at index 5 returns the
`1.0f` fallback with invert false for both devices. Vectors and probe fixtures
that inject non-empty sensitivity tables are labelled `configured_test_only`
and are **not** recovered defaults. All verification is host-side (static
PE/cooked-data inspection, prior recovered host Unicorn emulation, C++
tests); no PS4/Orbis hardware execution is claimed (console-PENDING).

Context: the earlier agent-52 p16 slice (`U10 AdvanceChallengeRounds` inline
gates, `U06 SetFamInRoom` early-return, `C03` `CBS_Condition_ResultIndex`
constructor `0x14448f6f0`) was already merged into owner head before this
branch base; it is retained in git history and in `reports/tasks/p16.md`.
This report covers the U07/C01 delta on top of `5a820621`.

## Findings

### FInputActionValue and raw action tags

- `FInputActionValue` is 32 bytes (`0x20` stride): `double x @+0x00`,
  `double y @+0x08`, `double z @+0x10`, `ValueType` tag byte `@+0x18`
  (0 Boolean, 1 Axis1D, 2 Axis2D, 3 Axis3D).
- `ModifyRawValue(rcx=this, rdx=out, r8=delta unused, r9=in)`.
- Raw tag for `IMC_Search` actions comes from `UInputAction::ValueType` byte
  `+0x40`, read at `0x1444c128b`: `IA_Move`/`IA_Look` = Axis2D (tag 2),
  `IA_Interact` = Boolean (tag 0).
- Tag masking: tag 0/1 => `y=0, z=0`; tag 2 => `z=0`; tag 3 => keep all.
  Applied by `SwizzleAxis` (tag preserved) and by non-null `LookSettings`;
  `Scalar`/`DeadZone` on tag 0 copy the 32-byte value unchanged (no mask);
  `Negate` never masks and forces tag 3.

### Cooked IMC_Search modifier chains

From `analysis/input/cooked_input_assets.json` (`/Game/Bacchus/Gameplay/Input/IMC_Search`,
InputMappingContext, 15 exports, 15 mappings, all `InheritSettingsFromAction`):

| Key | Action | Modifier chain (serialized order) |
|---|---|---|
| W | IA_Move | `SwizzleAxis` (order 0 YXZ) |
| S | IA_Move | `SwizzleAxis` (0), `Negate` (bX/bY/bZ=true CDO) |
| A | IA_Move | `Negate` (bX/bY/bZ=true) |
| D | IA_Move | none |
| Up | IA_Move | `SwizzleAxis` (0) |
| Down | IA_Move | `SwizzleAxis` (0), `Negate` (true/true/true) |
| Right | IA_Move | none |
| Left | IA_Move | `Negate` (true/true/true) |
| Gamepad_Left2D | IA_Move | `DeadZone` (0.2/1.0/Radial), `Scalar` (1,1,1) |
| E | IA_Interact | none |
| Mouse2D | IA_Look | `LookSettings` (Device=Mouse default) |
| Gamepad_Right2D | IA_Look | `Negate_0` (bX=false, bZ=false, bY omitted => true), `DeadZone_1` (defaults), `LookSettings_1` (Device=Gamepad) |
| Gamepad_FaceButton_Bottom | IA_Interact | none |
| SpaceBar | IA_Interact | none |
| Enter | IA_Interact | none |

Only `Negate_0` (`bX=false`, `bZ=false`) and `LookSettings_1`
(`Device=Gamepad`) have serialized properties; the other 12 modifier exports
are propertyless and therefore use constructor CDO defaults.

### CDO constructors pinned by the probe

| Modifier | Constructor VA | Field defaults |
|---|---|---|
| `DeadZone` | `0x1444bfe90` | `Lower f32 +0x28 = 0.2`, `Upper f32 +0x2c = 1.0`, `Type byte +0x30 = 1` (Radial; 0 Axial, 1 Radial, 2 UnscaledRadial) |
| `Scalar` | `0x1444bffe0` | `X/Y/Z double +0x28/+0x30/+0x38 = 1.0` |
| `Negate` | `0x1444bff10` | `bX/bY/bZ bytes +0x28/+0x29/+0x2a = true` |
| `SwizzleAxis` | `0x1444c0130` | `Order byte +0x28 = 0` (YXZ) |
| `LookSettings` | `0x144d0ea10` | `Device byte +0x28 = 0` (Mouse; 1 Gamepad) |
| `BCS_GameUserSettings` | `0x144d0e3f0` | `+0x1d4 = 5` mouse index, `+0x1d8 = 5` gamepad index, `+0x1e8/+0x1e9` invert = false, `+0x1fc = 1.0f`; does **not** populate `TArray<float>` headers `+0xd8`/`+0xe8` |

Base `UObject/GameUserSettings` ctor `0x142870310` zeroes the mouse TArray
header at `+0xd8/+0xe0`; the gamepad header at `+0xe8/+0xf0` relies on
zero-initialized UObject memory. Both CDO arrays are therefore empty.

### ModifyRawValue semantics (all five bodies byte-pinned)

- `Negate` `0x1444cfa60` (0x75 bytes): `out.x/y/z = in.x/y/z * (bX/bY/bZ ? -1.0 : +1.0)`
  in doubles (`+1.0 @0x146926398`, `-1.0 @0x14693f1e8`); `out.tag = 3` always;
  never masks.
- `Scalar` `0x1444cfd40` (0x5a bytes): tag 0 copies all 32 bytes unchanged;
  otherwise per-axis double scale by `X`, `Y`, `Z`; `out.tag = 3`.
- `SwizzleAxis` `0x1444d0830` (0x100 bytes): Order 0 YXZ, 1 ZYX, 2 XZY,
  3 YZX, 4 ZXY, `>=5` identity; copies input tag then masks `y`/`z` per tag;
  `z` is computed before masking.
- `DeadZone` `0x1444cf350` (0x613 bytes):
  - tag 0 copies 32 bytes unchanged; `dz_type > 2` passes values through with
    `tag = 3`;
  - Axial (`dz_type = 0`): per-component float32 remap
    `inv_range = 1/(upper-lower)`, `m = max(|c|-lower, 0)`,
    `s = min(m*inv_range, 1)`, sign restored; `tag = 3`;
  - Radial (`1`) / UnscaledRadial (`2`): 2D (tag 2) or 3D (tag 3) normalizes
    direction (unit length kept; otherwise `inv = 1/sqrt(norm2)` when
    `norm2 >= 1e-8`, else zero vector) then scales by radial length remap:
    Radial `scale = clamp(max((len-lower)/(upper-lower), 0), max=1)`;
    UnscaledRadial `scale = 0 if len < lower else min(upper, len)`;
    `tag = 3`;
  - tag 1 radial scales X only (y/z preserved); UnscaledRadial X becomes 0 if
    `|x| < lower` else `min(upper, |x|)` with sign restored; `tag = 3`.
- `LookSettings` `0x144dc2b30` (0xf1 bytes):
  - null settings (`available=false`) copies the 32-byte input unchanged with
    **no** tag masking;
  - non-null reads `Device` at `+0x28` and settings via `0x144db7280`
    (`BCS_GameUserSettings`, singleton accessor `0x144cec630 -> [+0x118]`);
  - sensitivity via `0x144db78a0`: one-based index at `+0x1d4` (mouse) /
    `+0x1d8` (gamepad), clamped to `[1, 10]`, tail-jumps to lookup
    `0x144db3e00`: selects TArray `+0xe8` for gamepad else `+0xd8`; returns
    `values[index-1]` when in range, else fallback `1.0f @0x146926338`;
  - invert via `0x144db80a0` (`+0x1e9` gamepad / `+0x1e8` mouse), factor
    `-1.0f @0x14693de90` if set else `+1.0f @0x146926338`;
  - math: `x' = x * double(sens)`,
    `y' = y * double(f32(f32(factor) * f32(sens)))`, `z' = z`; copies input
    tag then masks `y`/`z` per tag.
  - `0x144db1f30` is an unrelated keybinding class, not LookSettings; the
    earlier speculative 10-float table was removed from code/tests/docs.

### Probe / evidence summary

`analysis/rev/p16_agent52_input_modifier_probe.json` (86,929 bytes, SHA-256
`b2c3d5e00f7c7a63210d62373a61109925e949f77225ad90f3c465d9f009e775`,
schema `dgps4.p16.agent52.input_modifiers.v1`) records 174/174 passing checks
over the original exe and cooked input assets: `bytes` 91, `window_hash` 24,
`model_vector` 28, `model_component_sum` 2, `cooked_asset` 7, `constant` 6,
`rel32` 13, `string` 2, `exe` identity 1. It pins 24 executable byte windows
(five constructors, six modifier/helper functions plus internal chunks,
`LookSettings` getters, `BCS_GameUserSettings` ctor/StaticClass/base ctor,
singleton accessor) and 30 deterministic model vectors (28 single modifier
chains + 2 combined action sums; 2 labelled `configured_test_only`:
`look_mouse_configured_testonly`, `imc_rightstick_configured_testonly`).

Host-side Unicorn emulation of the original exe `ModifyRawValue` bodies was
run during recovery against the same Python model: 25,052 checks (Negate 128,
Scalar 64, SwizzleAxis 128, DeadZone 24,480, LookSettings 252 including
configured tables and null settings), 0 mismatches; the 30 pinned model
vectors were reproduced bit-for-bit through the real exe functions. The
temporary emulation harness is not committed; the committed probe is static
and does not run Unicorn (this corroboration is recorded in the probe JSON
`recovered_facts.emulation_corroboration`).

## Changes

- `src/gameplay/search_collection.h`: added `InputModifierKind`,
  `InputModifierDef` (CDO-defaulted fields), `InputMappingDef::modifier_defs`,
  `InputActionValue`, `kLookSensitivityCount = 10`, `LookSettingsState`,
  `look_sensitivity_value`, `apply_input_modifier`,
  `apply_input_modifiers`; documented `apply_mapping_modifiers` as the
  recovered IMC_Search chain (Axis2D tag 2).
- `src/gameplay/search_collection.cpp`: implemented exact recovered math
  (float32/SSE `maxss`/`minss`/`comiss` sign semantics for DeadZone, double
  math for Negate/Scalar/Swizzle/LookSettings, tag masking/copy rules,
  LookSettings lookup/fallback/invert); `apply_mapping_modifiers(Vec2)` now
  routes through the recovered chain; `evaluate_controls` expectations now
  reflect real DeadZone/Negate/LookSettings math; updated unresolved text and
  header comments from "U07 blocker / parameterless" to recovered semantics
  with the TArray caveat.
- `src/gameplay/search_collection_data.inc`: regenerated (4,177 lines,
  137,269 bytes, SHA-256
  `b893bb5d0d5c769c969155de95a7b2884f179bf43a319e8001af7a21557f69de`) with
  per-mapping `InputModifierDef` entries for the 15 IMC_Search mappings
  (`Negate_0` bX=false/bZ=false, `LookSettings_1` device=1, all other
  modifiers CDO defaults).
- `tools/gameplay/gen_search_collection_data.py`: added
  `IMC_MODIFIER_DEFAULTS` + `imc_mod()` and emission of per-mapping
  `modifier_defs` (DeadZone/Scalar/SwizzleAxis/Negate/LookSettings params).
- `tools/rev/p16_agent52_input_modifier_probe.py` (new, 63,448 bytes),
  `analysis/rev/p16_agent52_input_modifier_probe.json` (new, 86,929 bytes),
  `tests/rev/test_p16_agent52_input_modifier_probe.py` (new, 11,648 bytes):
  deterministic raw-PE + cooked-asset probe (`--emit`, `--check`,
  `--expect-json`, `--json`, `--quiet`) with 7 unit tests covering schema/exe
  identity, window hashes, model vectors/test-only labels, cooked/string
  checks, honest unknowns, reproducibility, and evidence SHA in docs.
- `tools/gameplay/p06_search_rules_oracle.py`: added U07 model/vector
  generation (28 `input_modifier_chain` + 2 `input_action_sum`), evidence pins
  for the probe JSON and cooked input assets; corpus now 311 vectors.
- `analysis/gameplay/p06_search_rules_vectors.json`: regenerated (118,354
  bytes, 311 vectors, SHA-256
  `c88d61b3b294c4959b9135150f4f3df66415d7613ac53076b7901821f10c6d61`;
  U07=30, all other units unchanged).
- `analysis/gameplay/search_rules_recovered.json` +
  `docs/gameplay/search_rules_recovered.md`: U07 changed from blocker to
  `recovered_with_caveats` with addresses, rules, pseudocode, caveat C01
  `resolved_with_caveats`, probe/vector/corpus hashes/counts, dossier
  reproduce commands and ps4 status text; removed stale 10-float LookSettings
  table references.
- `tools/gameplay/p16_agent51_search_conformance.py`,
  `analysis/gameplay/p16_agent51_extra_vectors.json`,
  `tests/gameplay/test_p16_agent51_search_conformance.py`,
  `docs/gameplay/p16_agent51_search_conformance.md`: p06 corpus pin updated
  to 311 vectors / SHA `c88d61b3...`, unit set includes U07=30, rule_count 53,
  unit_count 21; extra-vector basis SHA updated (still 160 vectors, 131,689
  bytes, SHA `9538c582...`); docs refreshed.
- `tools/gameplay/p16_agent57_cleanroom_audit.py`,
  `analysis/gameplay/p16_agent57_cleanroom_inventory.json` (270,625 bytes,
  SHA `767ab94e...`), `docs/gameplay/p16_agent57_cleanroom_audit.md`,
  `tests/gameplay/test_p16_agent57_cleanroom_audit.py`: `SRCH-UNRES-U07`
  reclassified to `recovered_with_caveats` / `update_stale_fact`; C01
  catalogue wording and U07 TArray caveat allowlist updated; resolution
  prefix fix for non-p06 rule ids (`{rule.split(':',1)[0]}`); inventory
  refreshed (0 new unclassified generic markers; 170 expected drift items vs
  baseline `0b1f537` from moved lines and prior source hashes).
- `tests/gameplay/test_search_collection.cpp`: updated
  `controls_mapping_and_modifiers` expectations for real IMC_Search math;
  added `input_modifier_recovered_u07` covering mapping modifier defs,
  DeadZone axial/radial/unscaled/passthrough/tag-0 copy, Scalar tag-0
  copy/scale, SwizzleAxis orders 0-5 + tag masks, Negate flag combinations,
  LookSettings null/empty/configured/clamped index/invert/tag masks, and
  combined action sums.
- `tests/gameplay/test_p06_search_rules.py`: U07 vector/model assertions,
  311-vector count, new corpus/probe hashes, configured-test-only labelling,
  coverage pins for recovered U07 rules.
- `reports/helpers/p16-agent-52.md`: this updated report.

## Verification

All commands were run from `C:\dgps4-a52\repo` on Windows (PowerShell) with
Python 3.12.10, CMake 3.31.6, Ninja, g++ 14.2.0, capstone 5.0.9, pefile
2024.8.26, unicorn 2.1.4 (installed for probes; the committed probe itself
uses static parsing only and did not require the exe beyond `C:\dgps4-cache\original`).
The original exe was fetched with `python bin\ps4-fetch.py ensure` and matches
size/sha above.

| Command | Result |
|---|---|
| `python tools\gameplay\gen_search_collection_data.py --check` | `ok: src\gameplay\search_collection_data.inc is up to date (137269 bytes)` |
| `python tools\gameplay\p06_search_rules_oracle.py --check` | `CHECK OK: analysis/gameplay/p06_search_rules_vectors.json sha256=c88d61b3b294c4959b9135150f4f3df66415d7613ac53076b7901821f10c6d61`; `evidence: PASS pins=14 facts_groups=14`; `vectors: 311 total` (`U07: 30`); `RESULT: PASS` |
| `python tools\rev\p16_agent52_input_modifier_probe.py --expect-json analysis\rev\p16_agent52_input_modifier_probe.json --check` | `[PASS] generated probe JSON matches analysis\rev\p16_agent52_input_modifier_probe.json`; `checks 174/174 passed; failed=0`; exe `151393064` SHA `9c657b78...aa082` |
| `python tools\rev\p06_search_rules_probe.py --check --expect-json analysis\rev\p06_search_rules_probe.json` | `[PASS] ... matches`; `checks 128/128 passed; failed=0` |
| `python tools\gameplay\p16_agent51_search_conformance.py --audit-corpus --audit-native --check-extra --selftest --json` | `[PASS] audit-corpus` (bytes 118354, sha c88d61b3..., vectors/unique 311, rules 53, units 21, independent cross-check 81 vectors / 142 assertions / 0 failures, canonical-match); `[PASS] audit-native` (40/40, sha 37ca583c...); `[PASS] check-extra` (160 vectors, sha 9538c582..., 47 oracle cross-checks / 0 failures); `[PASS] selftest` (28 checks); `"ok": true` |
| `python tools\gameplay\p16_agent51_search_conformance.py --harness build\bin\dg_p16_agent51_search_conformance.exe --extra-vectors analysis\gameplay\p16_agent51_extra_vectors.json` | `[PASS] harness: ... "failed": 0, "passed": 200, "total": 200` (`extra_agent51` 160/160, `native_agent50` 40/40); `RESULT: PASS` |
| `python tools\gameplay\p16_agent29_search_conformance.py --harness build\bin\dg_p16_agent29_search_exe_conformance.exe --quiet` | `vectors=88 passed=88 anchors=40/40`; `compared=88 matched=88`; `[result] PASS (STRICT)` |
| `python tools\gameplay\p16_agent53_count_drinks_conformance.py --harness build\bin\dg_p16_agent53_count_drinks_conformance.exe` | `[result] PASS (15/15 count vectors exact)`; source vectors 88/88 |
| `python tools\gameplay\p06_agent50_conformance.py` | `[conformance] PASS 10`, `[source-anchors] PASS 12`, `[native-vectors] PASS 40/40`, `failures=0` |
| `python tools\gameplay\p16_agent57_cleanroom_audit.py --diff` | exit 0; `new unclassified generic markers: 0`; `drift items: 170` (expected from baseline `0b1f537` line drift) |
| `python tools\gameplay\p16_agent52_literal_audit.py` | `SUMMARY files=6 ok=6 raw_literals=14 max_raw_literal=12017 max_line=12021 violations=0 all_ok=True`; `search_collection_data.inc lines=4177 bytes=137269 raw_literals=0` |
| `python tools\gameplay\p16_agent46_c02_c09_vectors.py --check` | up to date, sha256 `62c2e74ea5474f6be4a87613a4a1017c90b338ed8c503228b0a71873354d8391` |
| `python -m unittest tests.rev.test_p16_agent52_input_modifier_probe tests.gameplay.test_p06_search_rules tests.gameplay.test_p16_agent51_search_conformance tests.gameplay.test_p16_agent57_cleanroom_audit tests.gameplay.test_p16_agent52_generated_data_literals tests.rev.test_p16_agent28_search_provenance_probe` | `Ran 98 tests in 2.950s` — `OK (skipped=1)`; skip is the expected cleanroom baseline byte-exact scan when target files changed since `0b1f537` |
| `cmake --build build --target dg_search_collection_tests dg_search_p16_agent17_tests dg_search_p06_vectors_tests dg_search_p16_agent46_vectors_tests dg_p16_agent51_search_conformance dg_p16_agent29_search_exe_conformance dg_p16_agent53_count_drinks_tests dg_p16_agent53_count_drinks_conformance dg_search_p16_agent2_placement_tests dg_p16_agent39_level_data_tests dg_search_p16_agent28_rebind_tests -j 8` | exit 0; all targets built/linked (`dg_search_collection_tests.exe` includes `input_modifier_recovered_u07`) |
| Run of the built C++ test binaries | `dg_search_collection_tests` 24/24 (includes `[ OK ] input_modifier_recovered_u07`); `dg_search_p16_agent17_tests` 3/3; `dg_search_p06_vectors_tests` 5/5; `dg_search_p16_agent46_vectors_tests` 8/8; `dg_p16_agent53_count_drinks_tests` 4/4; `dg_search_p16_agent2_placement_tests` 6/6; `dg_p16_agent39_level_data_tests` 8/8; `dg_search_p16_agent28_rebind_tests` 5/5; conformance exes a51/a29/a53 exit 0 |
| `git diff --check` | exit 0 (no whitespace errors) |

Note on evidence provenance: the committed probe JSON was regenerated and
byte-compared against the committed file from the original exe; all 174 checks
(each window SHA and model vector) passed in this final run. The Unicorn
corroboration count (25,052/0) is the recorded recovery-time result; the
Unicorn harness is not committed and the static probe does not execute it.

## Handoff / Next steps

- Push branch `agent-52/help-p16` (based on owner head `5a820621`; remote
  `origin/agent-52/help-p16` at `3e870fa5` is an ancestor, so delivery is a
  fast-forward) and let owner agent-60 / integrator merge it into the active
  candidate. Search/runtime consumers can use `InputModifierDef`,
  `LookSettingsState`, `look_sensitivity_value`, `apply_input_modifiers`, and
  `apply_mapping_modifiers` directly; generated catalog entries now carry
  per-mapping modifier parameters.
- Owner can update `reports/tasks/p16.md` and closure text: C01/U07 is now
  `recovered_with_caveats` (no longer an open blocker); dossier
  `analysis/gameplay/search_rules_recovered.json`, cleanroom inventory, and
  agent-51 pins are already refreshed on this branch.
- Residual unknown / next probe: recover what populates
  `BCS_GameUserSettings +0xd8` (mouse) and `+0xe8` (gamepad) sensitivity
  `TArray<float>` at runtime (config/UI/developer settings load path), and
  confirm the gamepad header `+0xe8` commit/zero-init assumption at runtime.
  Until then, production defaults are the recovered CDO fallback `1.0f` with
  invert false; do **not** present `configured_test_only` vectors as recovered
  defaults.
- All validation is host-side only; PS4/Orbis hardware execution remains
  console-PENDING and unclaimed.

# p06-agent-12 — U08: exact search/interact targeting semantics from the shipping exe

## Summary

Helper slice U08 for `p06` (claimed in `#p06`): independently decoded the full
`DT_TargetPreset_Interact` targeting pipeline from the original Windows shipping
executable (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes,
SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`) and tied it to the cooked preset data and agent-2's K2
flow for `GA_SearchMode_Player_SearchInteractObject`.

Delivered a dependency-free reference model + exe verifier, 25 deterministic
pytest vectors, a machine-readable address/algorithm JSON, and these evidence
notes. All addresses/algorithms below are **confirmed** from disassembly/bytes
unless explicitly marked as inference/hypothesis. The exe itself was only read
in place (`C:\dgps4-cache\original\...`) and was never copied into the repo.

## Findings

### Pipeline (all confirmed at exe level)

DT task order: `TargetingSelectionTask_Trace_0` → `TargetingFilterTask_ActorClass_0`
→ `BCS_TargetingFilterTask_InteractSide_0` → `BCS_TargetingFilterTask_Occluded_0`
→ `TargetingFilterTask_SortByDistance_0`.

- **Filter convention**: base filter Execute `0x144c776c0` walks results backwards
  and removes a candidate when virtual slot 87 returns **true**. All filters below
  return **true = filter out / remove**, false = keep.
- **Front-yaw helper `0x144dc94a0`**: byte `+0x2e0 == 0` → true; delta = point −
  root-component loc `[obj+0x1b8]+0x210` (X,Y only, zero if no comp); if
  `|dx| <= 1e-4 && |dy| <= 1e-4` → true (`0x14694ed48` = 9.999999747378752e-05);
  rotator from comp quaternion `+0x1f0..0x210` (lazy cache `+0x1d8` via
  `0x142398d10`/`0x14125cb50`) plus float yaw offset `[obj+0x2e4]`; forward via
  `0x141260e10`; XY normalized (l2==1 keep; l2<1e-8 → 0; else /sqrt); returns
  `dot2D > 0` (strict; perpendicular/NaN false).
- **`BCS_TargetingFilterTask_InteractSide` `0x144dcd460`** (ctor `0x144d31740`,
  vtable `0x147931d68`): weak object `+0xb8` via `0x142843b30`; null or not
  `BCS_InteractObject` (`0x144d042a0`) → keep. If world `0x1424009c0(obj)` yields
  subsystem (`0x142f072e0(world+0x9e8, class 0x144d061c0)`) and
  `byte[sub+0x210] != byte[obj+0x2e8]` → filter. Request record
  `0x144c7a260(handle)` null → keep. Source = actor root loc (or zero if no root)
  when `rec->actor` present; else if rec vector `+0x10..+0x28` is all zero → keep
  else use vector. Return `!front_helper`.
- **`TargetingFilterTask_ActorClass` `0x144c7d870`** (vtable `0x14781efa0`, ctor
  `0x144c74b70`): null `+0xb8` → filter; any Ignored `+0x38/+0x40` class match →
  filter; any Required `+0x28/+0x30` match → keep; no match → filter iff Required
  non-empty. DT Required = `[BP_InteractObjectReward, BP_InteractObject_Rabbit]`,
  Ignored empty.
- **`BCS_TargetingFilterTask_Occluded` `0x144dcd600`** (vtable `0x147932080`, ctor
  `0x144d31770` writes `word[+0x28]=0x0103` → channel byte `+0x28=3`,
  ignore-shape bool `+0x29=1`): candidate `+0xad & 2` → keep. Null object/source
  actor or no world → keep. TraceStart = source actor root (or zero) + task
  SourceOffset (`+0x30..+0x48`; DT `(0,0,80)`). TargetPoint = candidate object
  root (or zero); if `+0xad & 1` use hit location `+0x28..+0x40`; else if weak
  actor `+0xd8` resolves, call `0x142cca750(actor,&TraceStart,&out,0)` and use
  `out` when returned float `> 0.0`. Query params `0x142612f60` with category
  `"BCS_InteractOcclusion"` (`0x14793af98`), ignore source actor and candidate
  object (`0x142619590`), line trace single by channel `0x14262b360` with
  `byte[task+0x28]` and response `0x148965790`. Up to **32** iterations: miss →
  keep; hit where `byte[task+0x29]==0` or hit actor null or not `ShapeComponent`
  (`0x1426da430`) → occluded (update weak globals `0x148b00c60/68`); otherwise
  add hit actor to ignore list (`0x142619690`) and retry. 32 exhausted → keep.
- **`TargetingFilterTask_SortByDistance` `0x144c77be0`** (vtable `0x14781f2f0`,
  ctor `0x144c74be0`, score getter `0x144c7a990`): ctor flags `(old&0xfd)|1`
  (bit0=1), `word[+0x30]=0x0100`. Score = source (same actor-root/vector logic)
  to candidate root squared 3D distance in double → float, or custom metric
  `0x1423f3670` squared when `byte[+0x30]!=0` and `d>=0`. Max starts at 0.0f;
  if all scored and count > 0: factor = bit0 ? +1.0 : −1.0 (doubles
  `0x146926398`/`0x14693f1e8`); `norm = div_guard(score,max)` where denominator 0
  returns **0.0** (`0x14297a570` bytes `0f57d2660f2eca7405f20f5ec1c30f57c0c3`);
  existing float `+0x100` widened, `+norm*factor` in double, converted back to
  float (confirmed `0x144c77d7e..d99`). Sort ascending by `+0x100` via
  `0x144c75040` (bit1=0, DT) or `0x144c75cf0` (bit1=1). DT defaults → ascending
  nearest-first; result[0] is the nearest valid interactable.
- **Trace `0x144c77b30` / complex path `0x144c78390`** (vtable `0x14781fc88`, ctor
  `0x144c74d90`): active request (`state+5 & 1`) takes complex path. Direction
  getter `0x144c7b7b0` (slot93): nonzero `ExplicitTraceDirection` `+0x158..+0x168`,
  else source actor forward (`0x142bae230` + `0x141260e10`), else zero; normalize
  (l2==1 keep; l2<1e-8 zero; else /sqrt). Source location slot95 `0x144c7ac70`:
  rec null → 0; actor → `0x142400550(actor,out)`; else rec vector `+0x10..+0x28`;
  `start = loc + offset(+0x140)`, `end = start + dir*length(+0x118)`. Rotation
  for Capsule/Box from `+0x100`; query ctx arg4 = `byte[+0x170]&1`; ignore helper
  `0x144c7bbb0`: `&4` adds `rec->actor`, `&8` adds `rec->actor2`, plus extra
  actors. `CollisionProfileName` (`+0x2c`) == `"NoCollision"` (`0x14781f970`) →
  channel `0x14283de60(byte[+0x29])`, shape sweep `0x14261be80` / line
  `0x14261b370`; else profile `0x14261c000`/`0x14261b620`. Shapes: Sphere
  `{2,radius}`, Capsule `{3,radius,halfheight}`, Box `{1,x,y,z}`. Callback
  `0x144c7b9f0` → hit conversion `0x144c7c910`.
- **Hit → result `0x144c7c910`**: per 0x100 hit resolve object `hit+0xb8`, skip
  null/duplicate of existing results' `+0xb8`; append 0x108 element zeroed with
  defaults `+0x4=1.0f`, `+0xa4=-1`, weak `+0xc8={0,-1,0}`, score `+0x100=0.0f`,
  then copy 0x100 hit bytes.
- **Request tables**: results map `0x148af8a28/30` (array elements 0x108 via
  `0x144c7a3f0`); task-slot map `0x148af8a40/48` (`0x144c7a2e0`); state map
  `0x148af8a58/60` stride 0x0c (`0x144c7a0e0`/`0x144c7a360`; `+0` task-slot dword,
  `+4` state 0/1/2/3, `+5` flags bit0 active); tick map `0x148af8a70/78` stride
  0x38; source-record map `0x148af8b18/20` stride 0x40 (`0x144c7a260`; `+0`
  actor, `+8` actor2, `+0x10` source vector). Request start `0x144c7daa0` sets
  `state+5 |= 1`, resets state, appends id to subsystem array `+0x40`.
- **DT runtime mapping**: TraceType Sphere(1), radius 5.0, length 100.0,
  `DefaultSourceOffset (0,0,80)`, profile `NoCollision`, `bComplexTrace=true`,
  `bIgnoreSourceActor=true`; Occluded SourceOffset `(0,0,80)` with ctor channel
  3/ignore-shape true; SortByDistance all ctor defaults.
- **K2 result use (agent-2 listing)**: `PerformTargetingRequest(self,
  DT_TargetPreset_Interact, true)` → `OnTargetReady` →
  `GetTargetingResultsActors` → `Array_Get(0)` → cast `BCS_InteractObject` →
  `StartFocus()`; reward-rejected path clears `CurrentInteractingObject`.
  So the full recovered rule is: *nearest (squared root distance) surviving
  interact object of class Reward/Rabbit, same subsystem tag, in front cone, and
  unoccluded along source+80z → result[0] selected and focused*.

### Inferences / hypotheses (not directly confirmed as UPROPERTY names)

- **H1/H2 (strong inference)**: Trace `+0x170` bit0 = `bComplexTrace` (passed as
  arg4 to query params ctor); bit2 = `bIgnoreSourceActor` (adds rec.actor to
  ignore list), bit3 = `bIgnoreInstigatorActor` (adds rec.actor2), bit1 default
  1 = `bMultiTrace` (legacy variant selector). DT effective flags inferred `0x07`.
  Exact property-to-bit offsets were not read from reflection/serialized tags.
- **H4/H5/H6 (strong inference)**: candidate `+0xad` bit0 = use hit location,
  bit1 = skip Occluded; Occluded `+0x29` bool (name unknown) controls
  ShapeComponent retry; SortByDistance `+0x28` bit0 = `bAscending`, bit1 selects
  introsort/heap-sift helper, `+0x30/+0x31` custom metric toggle/bool.
- **H3 (hypothesis)**: raw `TraceTypeQuery3` enum byte assumed 2 in model labels;
  tests do not assert a channel number; resolve via `0x14283de60` disassembly.
- **H7 (hypothesis)**: `0x142cca750` return >0 = closest point found; query
  params arg4 complex flag.
- **Partial**: legacy path `0x144c79480` (not used while request active),
  legacy ignore helper `0x144c7bb00`, tick state machine `0x144c7dbd0`, and
  SortByDistance custom metric `0x1423f3670` (not used by DT defaults).
- **Corrections to agent-50 p41 partial U08 decode**: confirmed their
  InteractSide/Occluded addresses/vtables/ctors and 32-iteration ShapeComponent
  loop; completed Occluded predicate/return semantics, corrected
  `0x14297a570` zero-denominator result to **0.0** (not numerator), and added
  ActorClass, SortByDistance, complex trace, hit conversion, request tables, DT
  mapping. No shared files were edited.

## Changes

All files are new helper-scoped files on `agent-12/help-p06`:

- `tools/rev/p06_agent12_u08_probe.py` — dependency-free reference model
  (`front_has_target`, `filter_interact_side`, `filter_actor_class`,
  `filter_occluded`, `sort_get_score`, `sort_by_distance`, `div_guard`,
  `trace_direction_getter`, `plan_complex_trace`, `convert_hits_to_results`,
  DT preset map) plus `--verify` self-test and pure-stdlib PE `verify_exe(path)`
  (size/sha256/image base, 15 function/code signatures, 7 constants, 14 strings).
- `tests/rev/test_p06_agent12_u08.py` — 25 pytest vectors (all decoded branches,
  edge cases: dead zone, perpendicular/gimbal, yaw offset, subsystem mismatch,
  source fallbacks, ignored/required/empty class lists, occluded `+0xad` bits,
  closest-point override, ShapeComponent retry/32 limit, sort ascending/reverse,
  zero max, additive score, custom metric fallback, trace geometry normalization,
  explicit direction, ignore bits, capsule/box shapes, hit dedupe/defaults, DT
  metadata; optional read-only exe verification skipped if exe absent).
- `analysis/rev/p06_agent12_u08.json` — machine-readable addresses, layouts,
  pseudocode, DT preset mapping, hypotheses, unresolved next probes, verification
  results.
- `docs/rev/p06_agent12_u08_notes.md` — full evidence notes, call graph and
  integration guidance.
- `reports/helpers/p06-agent-12.md` — this report.

No original binaries/assets, no edits to other agents' files, `bin/**`,
`TASK.md`, `.agent/**`, board, or shared main.

## Verification

Environment: Windows, Python `3.12.10`; installed `pytest 9.2.0` locally (was
absent); analysis used `capstone 5.0.7` and `pefile 2024.8.26` (installed during
this task; runtime probe/verifier uses stdlib only).

Exact commands and outputs (run from `C:\dgps4-a12\repo`):

```text
> python tools\rev\p06_agent12_u08_probe.py --verify --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
self-test: ALL PASS
exe: C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
size: 151393064
sha256: 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
exe checks: 36 checked, 0 failed
exe verification: ALL PASS

> python -m pytest -q tests\rev\test_p06_agent12_u08.py
.........................                                                [100%]
25 passed in 0.35s
```

The 36 exe checks cover 15 code signatures (including ctor defaults
`0x144c74bf9`, `0x144c74dad`, `0x144d31793`, front helper `0x144dc94a0`, filters
`0x144dcd460`/`0x144dcd600`, ActorClass `0x144c7d870`, SortByDistance
`0x144c77be0`/`0x144c7a990`, Trace `0x144c77b30`/`0x144c78390`/`0x144c79480`,
conversion `0x144c7c910`, div guard `0x14297a570`), 7 constants, and 14 verified
class/property strings.

Failures encountered and fixed during development (all resolved):

1. First self-test run failed 2 assertions (`yaw/offset40-out` expectation was
   wrong—40° is inside the 50°-offset ±90° front half-plane; float tuple
   equality for normalized `(0, 0.6, 0.8)` failed on `0.6000000000000001`).
   Fixed test expectations and tolerance.
2. `json.load` failed at `"root_component": 0x1b8` (hex literal without quotes);
   quoted value and re-validated file (`json ok 8 algorithms 7 hypotheses`).
3. Occluded model initially conflated a trace miss with an unresolved hit actor.
   Added `OccludedTraceHit(None)` to model hit-present/null-actor and corrected
   shape/non-shape predicate; pytest covers miss, null hit actor, and retry paths.
4. Sort additive-score test declared a tuple instead of checking the sorted list
   returned by `sort_by_distance`; fixed assertion and re-ran (25 passed).
5. Sort update precision aligned to disassembly: existing float score is
   widened to double, adds `norm*factor`, then rounds back to float
   (`0x144c77d7e..d99`, verified in saved disassembly).

## Handoff / Next steps

Confirmed handoff to p06 owner: implement/integrate the pipeline exactly as in
`tools/rev/p06_agent12_u08_probe.py` and `analysis/rev/p06_agent12_u08.json`;
the model is importable and the JSON has machine-readable constants/offsets.

Precise unresolved probes, in priority order:

1. Map `+0x170` bits and SortByDistance/Occluded fields to UPROPERTY names/offsets
   by parsing `DT_TargetPreset_Interact.uasset` tag stream (R1) or setting a
   debugger read breakpoint at `0x144c785b6` during
   `GA_SearchMode_Player_SearchInteractObject` to log the runtime byte (expected
   effective `0x07` if H1/H2 hold).
2. Resolve raw `TraceTypeQuery3` → ECC channel numeric value by disassembling
   `0x142625700`/`0x142621e60` or breakpointing `0x14283de60` with `ecx=2`.
3. Optionally decode `0x1423f3670` custom metric and legacy `0x144c79480`/
   `0x144c7bb00`/`0x144c7dbd0` only if other presets or async timing need them.
4. In-game Windows debugger capture with known interactables (front/back, wall
   occlusion, ShapeComponent trigger, equal distance) and per-task candidate
   counts to confirm model predictions; then feed the PS4 runtime implementation
   from the probe model/JSON.

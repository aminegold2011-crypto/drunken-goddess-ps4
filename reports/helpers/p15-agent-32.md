# p15 helper (agent-32) — U04/U05/U06 DrinkResultEffects consumer pipeline and payloads

## Summary

Additive helper work on branch `agent-32/help-p15` (base `8deae2f`, owner
agent-20's p15 branch) recovering the p04 residual cluster U04/U05/U06 that the
owner p15 report left partial: the native `BCS_DrinkResultEffect` consumer
pipeline, all native payload transforms and post-apply hooks, preview/core
ordering, OverkillOnly list mutation/filtering, cleanup, state/TP/bust tail.

Deliverables are new files only; no owner files were modified. The pure-Python
model, deterministic probe/evidence and unittest suite all pass against the
original shipping exe.

## Findings

Source binary: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size
151,393,064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`. All evidence is static exe disassembly (capstone 5.0.7) plus
committed cooked Blueprint evidence; no live breakpoint.

Confirmed anchors (VA):

- Dispatch: `0x144cf5720` `GetApplyResultToAlcohol` (`[vtable+0x2b8]` native,
  UFunction for BP) and `0x144cf5990` `PostApply` (`[vtable+0x2c0]`).
- Vtables: BCS_DrinkResultEffect `0x1478c2a20` (apply `0x144cf57b0` identity,
  post `0x144479830` ret); AddAlcohol `0x1478c2ce8` (apply `0x144dabbe0`
  `alcohol + int32[+0x70]` no clamp, post `0x144dabc10` decrements
  OwnerSkillItem `+0xa4`); GiveDeltaAlcohol `0x1478c2fb0` (apply `0x144dabbf0`
  stores `max(alcohol,0)` at `+0x70` and returns 0, post `0x144dabce0` ->
  `0x144dab980`); InvertAlcohol `0x1478c3370` (apply `0x144dabe10`);
  OverkillOnly `0x1478c3688` (apply `0x144dd6880`, `+0x78` default 6, actor
  bonus clamped >=1 default 10, unclamped final subtraction).
- `0x144da9910` per-drink AddAlcohol list application has two branches:
  `drink+0x54 != 0` max-only (only improving results kept, no zero floor) vs
  `== 0` overwrite chain with final floor at 0; both clamp arguments and result
  to [-99, 99]; null drink returns 0.
- Preview `0x144daa870` (wrappers `0x144daa850`/`0x144daacc0` flag 0,
  `0x144daace0` flag 1): per-drink `clamp(cvttss2si(f32(Alcohol)*mult),-99,99)`,
  default 1.0f, no drink field writes; `L = copy(status.DrinkResultEffects)`;
  `0x144da8ea0` extras pre-filter runs only when owner is `BCS_Drinker_Player`
  (`0x144ceb590`) and `world+0x228 -> 0x144da8e20` resolves; optional flag 1
  removes all OverkillOnly from `L` (`0x144da90a0`, class getter
  `0x144ce6f00` = `BCS_DrinkResultEffect_OverkillOnly`); F = AddAlcohol
  (`0x144ce4950`); pass 2 sums per-drink results; `0x144dd6a00` moves first
  OverkillOnly in `L` to end; global transform loop skips AddAlcohol and
  applies GetApplyResultToAlcohol; for GiveDeltaAlcohol (`0x144ce4a30`)
  accumulates `int32[effect+0x70]` after Apply overwrote it; owner
  `BCS_Drinker` (`0x144ce7a90`) + `0x144d9c800(owner)` true forces returned
  delta 0 while out_total still written.
- Core `0x144da9b50` (wrapper `0x144da9a40` calls `0x144dab130` for flag r9b):
  pass 1 writes `drink+0x50 FinalAlcohol`, sums `drink+0x5c` TP, appends drink
  history; conditional `0x144da8ea0` in-place prefilter keeps effect iff null
  effect, null OwnerSkillItem, invalid owner class, owner `+0xa3==0`, or owner
  identity in extras list at `world+0x228` -> `+0x300/+0x308`. Flag semantics
  confirmed from disassembly: `flag != 0` makes `L` a copy with ALL
  OverkillOnly stably removed (inline `0x144da90a0` at
  `0x144da9e58..0x144da9fb0`) and skips the tail bust check; `flag == 0` aliases
  `status.DrinkResultEffects`, so `0x144dd6a00` mutates actual order (first
  OverkillOnly moved to end), and the bust check runs when current >= max.
  Pass 2 writes `drink+0x58 ResultAlcohol`; global loop applies non-Add effects
  in order; PostApply always walks the actual status array; cleanup keeps
  `!bDoOnce && (owner null || owner.a3==0 || owner.a4>0)` and writes count to
  `+0x1b0`; `LastDrinkAlcoholPower(+0x1a1) = running >= 5`; state update gated
  by `0x144d9c800`; TotalTP clamp 0..3 gated by `0x144d9c820` and broadcast on
  raw change; OnDrinked/OnUpdatedAlcoholByDrink/OnBusted events; fam flag reset.
- `0x144dab980` GiveDeltaAlcohol post helper: first InvertAlcohol then first
  OverkillOnly transform; apply via `0x144da9700` (positive delta increments
  TotalAlcoholConsumed, tail `0x144dab010` with prev=current); if new current
  >= max, wouldBust (`r13>0 && oldAlcohol < max + bonus_if_overkill`) calls
  `0x144df2b70` only when `!oldBusted && actor && OwnerSkillItem`, then always
  calls Bust `0x144da9860`.

## Changes

Added (all inside `repo/`, all new files):

- `tools/gameplay/p15_agent32_model.py` — recovered pure-Python model; fixed
  `core_pipeline` to disassembly semantics (flag 0/!=0, float32 delta pipeline,
  OverkillOnly copy filter/alias move, post-apply, cleanup, state/TP/bust).
- `tools/gameplay/p15_agent32_probe.py` — 32 raw 16-byte exe signatures, 5
  vtable slot pairs, 141 capstone instruction assertions, 57 model vectors
  (MV01-MV57); regenerates/checks evidence against the exe.
- `analysis/gameplay/p15_agent32_evidence.json` — generated evidence (schema
  `p15_agent32_evidence_v1`, 45,125 bytes, sha256
  `BABCB4929F7E7676E0978AA6ED14C530C2B070406D9B0BB9083A144C75AA2001`).
- `tests/gameplay/test_p15_agent32_drink_result_effects.py` — 62 unittest
  cases (evidence integrity, binary verification, payload edges, 0x144da9910
  branches, preview, core, GiveDelta post helper, helper predicates).
- `docs/gameplay/p15_agent32_u04_u05_u06.md` — recovered semantics summary,
  anchors, unresolved list, cross-check notes against owner p15 docs.
- `reports/helpers/p15-agent-32.md` — this report.

Note for integrator: owner `bar_rules` `preview_give_delta_add()` simplifies
GiveDeltaAlcohol to base_total + stored payload; native `0x144daa870` applies
the effect in the global loop (overwriting `+0x70` with `max(running,0)` and
returning 0) and accumulates the overwritten payload into out_total. Owner's
`drink_apply(..., bust_skip)` maps to the core flag==0/!=0 behavior above.

## Verification

Environment: Python 3.12.10 (`C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe`),
capstone 5.0.7 installed with `python -m pip install --quiet capstone pefile`.
Original exe fetched via `python bin\ps4-fetch.py ensure`.

Commands and results (cwd `C:\dgps4-a32\repo`):

- `python tools\gameplay\p15_agent32_probe.py`
  -> `p15_agent32 model vectors: 57/57 PASS`
- `python tools\gameplay\p15_agent32_probe.py --emit`
  -> `WROTE analysis\gameplay\p15_agent32_evidence.json (45125 bytes)`
- `python tools\gameplay\p15_agent32_probe.py --check`
  -> `CHECK PASS: analysis\gameplay\p15_agent32_evidence.json matches (57 vectors, 32 signatures, 141 instruction checks)`
- `python tools\gameplay\p15_agent32_probe.py --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"`
  -> `sha256=PASS size=PASS signatures=32/32 vtables=5/5 instructions=141/141`
- `python tests\gameplay\test_p15_agent32_drink_result_effects.py -v`
  -> `Ran 62 tests in 0.620s` `OK` (includes ShippingExeBinaryTests executed
  against the local original exe, not skipped).

Failures found and fixed during verification: the resumed WIP model raised
`TypeError: core_pipeline() got an unexpected keyword argument
'apply_effects_flag'` because its body was stale relative to the probe/doc;
after aligning `core_pipeline` to the disassembly, vectors MV25, MV28 and MV29
failed (expected values encoded the stale flag=0-empty-L / keep-Overkill
semantics); the vectors and two core tests were corrected to the confirmed
flag semantics, after which all 57 vectors and 62 tests pass and the evidence
JSON was regenerated byte-stably.

## Handoff / Next steps

- Integrator can fold `tools/gameplay/p15_agent32_model.py` semantics into
  `src/gameplay/bar_rules.*` / session controller to close the U04/U05/U06
  "partial" holes; keep explicit blockers in `unresolved_mechanics()`.
- Remaining unresolved probes (no invention): decode `0x144d9c800` and
  `0x144d9c820` owner-drinker gates (FName globals `0x148b00888`/`0x148b00890`);
  decode `0x144dab130` relation predicate; find producer of
  `world+0x228` extras list `+0x300/+0x308`; resolve Fam rule 0006 /
  `GA_FamSkillEffect_Astakila` static link; run a live x64dbg breakpoint on
  `0x144da9b50` to observe `r9b` from `0x144dab130` and an actual
  GiveDelta/Overkill drink sequence; model remaining cooked BP-only
  `BCS_DrinkResultEffect` subclasses if any exist beyond MultiplyAlco.

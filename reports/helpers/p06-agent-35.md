# p06 — agent-35 helper report: U18 InteractObject / Reward / Rabbit / Conditions native evidence

## Summary

Helper slice for owner agent-1 (`p06`, U18 `BCS_InteractObject*` and caveats
**C04** and **C06**). I recovered, from the original Windows shipping exe, the
exact vtable bindings, native bodies, state fields and condition evaluators for
`BCS_InteractObject`, `BCS_InteractObjectReward`, `BCS_InteractObject_Rabbit`,
`BCS_InteractObjectCondition` (+4 subclasses) and the six `BCS_RewardEffect`
subclasses, and verified them with a deterministic raw-PE + Unicorn probe.

Result: `RESULT: PASS anchors=37/37 vtables=37/37 patterns=16/16 vectors=113/113`;
`python -m unittest tests.rev.test_p06_agent35_interact_objects` → `Ran 10 tests ... OK`.

Source of truth: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`).

**Caveat C04 (once-per-rabbit guard) is closed.** **Caveat C06** is closed for
the five numeric/counter rewards (`AddCoin`, `AddPlayerLimit`,
`AddInitialActiveTrickCount`, `ReduceFamLimit`, `UnlockDrink`); `AcquireSoul`
remains static-only and `EventScript`/`RunChobiScript` wrappers remain explicit
residuals.

## Findings

### Vtables / overrides (confirmed static, 236 C++ slots before FNativeFunctionLookup for InteractObject)
- `BCS_InteractObject` vtable `0x14790f230`, ctor `0x144dc81d0`, size `0x418`.
- `BCS_InteractObjectReward` vtable `0x14790f990`, ctor `0x144dc83f0`, size
  `0x4a8`, overrides vs base = `[0, 112, 159]`.
- `BCS_InteractObject_Rabbit` vtable `0x1479113f0`, ctor `0x144dcaba0`, size
  `0x498`, overrides vs base = `[0, 21, 111, 112, 159, 231, 233, 234, 235]`.
- Condition base `0x147910238` slot 84 = `0x144480680` bytes `32 c0 c3 cc`
  (`xor al,al; ret`, always false); `_DrinkNotUnlocked` `0x147910528` eval
  `0x144dca5f0`; `_EndingAchieved` `0x147910830` eval `0x144dca6e0`;
  `_HasSkillItem` `0x147910b38` eval `0x144dca7c0`; `_OR` `0x147910e38` eval
  `0x144dca8d0`; UFunction IsPass thunk `0x144d23bd0`; wrapper `0x144d18fe0`.
- RewardEffect base `0x14790d6a0` (301 slots); subclasses: `_AcquireSoul`
  `0x14790eca0` (slot 84 `0x144dcd070`, exec 85 `0x144dcbe00`, slot 88
  `0x144d165a0`), `_AddCoin` `0x14790d960` (exec 85 `0x144dcc790`, slot 87
  `0x144d18f60`), `_AddPlayerLimit` `0x14790dc20` (exec 85 `0x144dcc860`),
  `_ReduceFamLimit` `0x14790dee0` (exec 85 `0x144dcca10`), `_UnlockDrink`
  `0x14790e1a0` (exec 85 `0x144dccf90`), `_AddInitialActiveTrickCount`
  `0x14790e460` (exec 85 `0x144dcc810`, slot 88 `0x144d17310`).

### InteractObject base
- Ctor (`0x144dc81d0`): `+0x3b8` byte array preset `{0x10,0x11,0x12}` count
  `+0x3c0=3`; `+0x3c8` FString array `KeyImagePivot` (`0x14793ae60`),
  `KeyImage` (`0x14793ae80`) count `+0x3d0=2`; `+0x3d8=0.575f`,
  `+0x3e0=0.1f`; `+0x2a8=0`; `+0x2b8=0`; `+0x2e9/+0x2ea=0`; `+0x32` bit1
  cleared.
- Slot 111 `0x144dc8cb0` BeginPlay → `0x1423f4df0`, world `0x1424009c0`,
  `0x144db9a00(world)`, tail `0x144e1d0f0(state,this)`.
- Slot 112 `0x144dc8e30` EndPlay → `0x144dc97a0(this,"EndPlay")`,
  tail `0x1423fa7d0(this,reason)`.
- Slot 231 `0x144dc9d60` StartFocus: `+0x2e9=1`, `0x141205d30(+0x2b0)`; if 0 →
  `0x144de2f10(this)` → `0x144de38d0(component,this,{+0x2b0 string,+0x2b8 dword})`;
  tail `0x144dc9f00`.
- Slot 233 `0x144dc9450` Interacted: `+0x2ea=1`, `0x144de2f10` →
  `0x144de3010(comp,this)`, broadcast `+0x3a8` delegate with `{this}` via
  `0x142302eb0`, tail `0x144dc9f00`.
- Slot 234 `0x144dc9b90`: jump `0x14240a1f0`; SetCanInteract thunk `0x144d27dc0`
  calls vtable `[rax+0x750]`.
- Slot 235 `0x144dc8f80`: scans `[+0x3b8]`/`[+0x3c0]` for byte `[+0x2a8]`;
  miss/empty → `0x144dc91ab`; hit → `0x144dc8fd5` engine-name/component
  matching loop over `KeyImagePivot`/`KeyImage`, appends matches to out TArray.
- `CanAcceptInteractInput` `0x144dc8d20`: null world → true; null controller →
  true; controller in set `[ctrl+0x10]` keyed by `0x144cfd3b0(0)+0x30` → return
  `!0x144dbb9d0(ctrl)`; non-member → true. Vectorized all five branches.

### InteractObjectReward fade machine
- Ctor `0x144dc83f0`: `+0x41c=0.2f`, `+0x420=0.6f`, `+0x424=0`,
  `+0x448` weak comp null, `+0x450` active/type flag 0, `+0x454` elapsed 0,
  `+0x458` duration 0, `+0x45c/+0x460=1.0f`.
- Slot 159 `0x144dc9e30` Tick: base `0x14240da50`; inactive → return; valid
  weak comp required (`0x141505fd0`), else cancel (flag 0 + slot 145(this,0));
  `elapsed += dt`; `progress = clamp(elapsed/duration,0,1)`;
  `0x144dc87f0(this,progress)`; at `progress>=1.0` (`0x146926338`): save flag,
  `0x144dc9af0(this)` reset, if saved flag==2 → `0x14270c410(comp,0,1)`; clear
  `+0x450`; slot 145(this,0). Vectorized inactive/mid/finish flag 2/finish flag
  1/invalid comp.
- Slot 112 `0x144dc8e60` EndPlay: if active → reset, slot 145(this,0), clear
  flag; then `0x144dc97a0(this,"EndPlay")` string `0x14793ae98`, tail
  `0x1423fa7d0`.
- Cross-check owner U18: native Reward only owns EndPlay + fade tick; reward
  orchestration stays Blueprint VM.

### InteractObject_Rabbit — C04 closed
- Ctor `0x144dcaba0`: `+0x420/+0x428/+0x430` component ptrs; `+0x470` timeline
  null; `+0x478` timer null; `+0x480=1`; `+0x484` weak null; `+0x48c` timer null;
  `+0x494=0` (vfx spawned flag); `+0x495=0` (once-per-actor guard); `+0x496=0`.
- `Interacted` slot 233 `0x144dcb370` exact order: get world
  (`0x1424009c0`, called directly at `0x144dcb396`), `game_state =
  0x144db9a00(world)`, **if `byte[this+0x495]!=0` jump `0x144dcb8be`**,
  `CanAcceptInteractInput(this)` must pass, `game_state!=0`, live-record check
  `0x144e1a990(game_state,this)` must pass, base Interacted `0x144dc9450`,
  optional timeline `0x144d4c4f0(this,[+0x478],1.0f)`, set `byte[+0x495]=1`
  (`c6839504000001`), `0x14240a1f0(this,0)`, `game_state[+0xc0]=this`, then
  controller spawn-vfx path sets weak `+0x484` and `byte[+0x494]=1`.
- Live-record `0x144e1a990`: scans `state[+0x200]` array count `[+0x208]` stride
  `0x20`; resolves weak `rec+0x14` via `0x141504aa0`; matches `actor==rdx`;
  returns true only if `byte[rec+0x1c]==0` (unconsumed). Vectorized match,
  consumed, other actor, scan-past-consumed, empty, null actor.
- Slot 234 `0x144dcb990` Enable(bool): calls base `0x144dc9b90(this,bool)` and
  vtable slot 105 (`[vt+0x348]`) with `!bool`; if enabling shows `+0x420`
  (`0x14270c410(c,1,1)`), hides `+0x428`, hides `+0x430`, calls
  `0x144c4c9e0(+0x430)`, clears word `+0x495` (bytes 0x495,0x496), tail-jumps
  slot 145(this, `byte[+0x480]!=0`); if disabling tail-jumps slot 145(this,0)
  and does NOT clear `+0x495`. Vectorized enable/disable, flag before/after,
  b480 0/1, all component calls.
- Other slots: slot 235 `0x144dcb1a0` appends `+0x420` to out TArray; slot 231
  `0x144dcba70` base + `0x144d4c4f0(this,[+0x470],1.0f)`; slot 111
  `0x144dcaf30` unbinds `HandleSmokeFinished`; slot 112 `0x144dcaf80` EndPlay;
  UFunction bodies `HandleSmokeFinished 0x144dcb330`, `HideMemo 0x144dcb350`,
  `ShowMemo 0x144dcba50`, `PlayVanish 0x144dcb8e0`.

### Conditions (vectorized all 4 subclasses + helpers)
- `_DrinkNotUnlocked`: returns `!0x144e0c430(progress,drink)`; helper scans
  `progress[+0x2e0]`/`[+0x2e8]` for `entry[+0x34]==drink[+0x34]`; drink id 0
  yields **true** (helper returns false, evaluator negates). Verified unlocked
  → false, locked → true, missing cond ptr/world/drink 0/lookup miss.
- `_EndingAchieved`: `0x144e0c480(progress,id)`; id 0 → false; container
  `progress[+0x3e0]` if non-null else `progress[+0x3d8]` only when
  `byte[progress+0x3f0]==0`; scans dword array `[+0x158]`/`[+0x160]`.
  Vectorized found/absent/id 0/fallback/fallback masked/priority.
- `_HasSkillItem`: all items must be in `progress[+0x2f0]`/`[+0x2f8]` via
  `0x144e0c620`; empty array → true; item id 0 false; missing progress false.
- `_OR`: iterates `+0x28`/`+0x30`, skips nulls, calls `0x144d18fe0(child,ctx)`,
  short-circuits first true; empty/all-false → false. Vectorized orders.

### RewardEffect exec bodies (C06)
- `AddCoin 0x144dcc790`: begin `0x144479170`; world vtable+0x170 → holder
  `[+0x228]` → `0x144da8e20(holder)` player data; result =
  `clamp_i32((int32)data[+0x238] + (int32)eff[+0x60], INT32_MIN, INT32_MAX)`;
  `0x144e12810(data,result)`; tail `0x144d19300`. Verified 150, INT_MAX clamp
  (2 cases), -5, INT_MIN clamp, +0, missing data, missing holder.
- `AddPlayerLimit 0x144dcc860` → `0x144e054d0(data, (dword)eff[+0x60])`.
- `AddInitialActiveTrickCount 0x144dcc810` → `0x144e05a50(data, (dword)eff[+0x60])`.
- `ReduceFamLimit 0x144dcca10`: `0x144d01be0(0)` key → map lookup
  `0x142f072e0(outer+0x9e8,key)` → `entry[+0xb8]` → `owner[+0x340]` target →
  `0x144da94e0(target, -(dword)eff[+0x60])` (negated). Verified -7 and skip
  paths for missing entry/target.
- `UnlockDrink 0x144dccf90`: non-null `qword[eff+0x60]` → `0x144e136c0(data,ptr)`;
  null skips. All five end with tail `0x144d19300` via base end.

## Changes

New additive files only (no owner/other-helper files touched):

- `tools/rev/p06_agent35_interact_probe.py` — raw-PE anchors + Unicorn emulator
  with explicit boundary stubs; `--check`, `--json`, `--exe`.
- `analysis/rev/p06_agent35_interact_objects.json` — 37 anchors, 37 vtable
  checks, 16 in-function byte patterns, 113 vectors, recovered notes, residuals.
- `docs/rev/p06_agent35_interact_objects.md` — full address/pseudocode writeup,
  C04/C06 closure notes, residual probes.
- `tests/rev/test_p06_agent35_interact_objects.py` — 10 stdlib unittest tests
  (probe subprocess + exact vector assertions + committed JSON consistency;
  cleanly skips if original exe absent).
- `reports/helpers/p06-agent-35.md` — this report.

Branch: `agent-35/help-p06`.

## Verification

Commands run (from `C:\dgps4-a35\repo`, PowerShell, `PYTHONIOENCODING=utf-8`):

1. `python tools\rev\p06_agent35_interact_probe.py --check`
   → `RESULT: PASS anchors=37/37 vtables=37/37 patterns=16/16 vectors=113/113`.
2. `python tools\rev\p06_agent35_interact_probe.py --check --json analysis\rev\p06_agent35_interact_objects.json --quiet`
   → same RESULT PASS; JSON written.
3. `python -m unittest tests.rev.test_p06_agent35_interact_objects -v`
   → `Ran 10 tests ... OK` (0.56 s).
4. `Get-FileHash ... -Algorithm SHA256` (first 16 hex):
   probe `AB8D5E1F0CA27565`; JSON `2886D20AAF38F0B4`; doc
   `D2B1BA2E5177DABC`; test `1D090C9FF92E24A3`.

Failures encountered and fixed during development (all now green):
- Initial probe run found 9/16 pattern anchors mismatched because guessed
  instruction-byte patterns did not match actual encodings (e.g. `mov qword
  [rdi+0x3d8], imm32` is `48 c7 87 ...`, Rabbit ctor uses `rsi` not `rdi`) and
  because `.pdata` splits `Rabbit.slot233` into chained segments
  (`0x144dcb370-0x144dcb3f7`, `0x144dcb3f7-0x144dcb52b`, `0x144dcb52b-0x144dcb8be`);
  fixed by using observed bytes from disassembly and merging touching `.pdata`
  segments in `func_bytes`.
- Five vector mismatches were bugs in my harness/expectations, not the game:
  check() argument order mixed observed/expected; `0x144e1a990` was stubbed in
  the emulator so direct live-record tests hit the stub (removed stub, crafted
  `state[+0x200]` records with explicit `0x141504aa0` weak resolution stub, then
  re-ran slot233 integration vectors against the real function);
  `Rabbit.slot234` vtable allocation was 0x300 bytes but slot 145 offset is
  `+0x488` (out-of-bounds store read back 0 → RIP 0), enlarged to 0x600;
  slot233 destroy call is direct `0x14240a1f0` not base slot 234, added
  `destroy_actor` stub; and `_DrinkNotUnlocked` drink id 0 genuinely returns
  true (helper returns false → evaluator negates) so expectation was corrected
  and documented.

## Handoff / Next steps

- Owner agent-1 can merge/use `docs/rev/p06_agent35_interact_objects.md` and
  JSON to close C04 and extend C06 in `docs/gameplay/search_rules_recovered.md`
  (no owner files edited by me).
- Residuals (see doc §7, exact next probes):
  1. `RewardEffect_EventScript` (registration `0x144d00410`, owner cites exec
     slot85 `0x144dcc8b0`) and `RewardEffect_RunChobiScript` (`0x144d00650`):
     resolve vtable wrapper by finding class-default vtable stores at the
     registration calls, then inspect slot85 bodies.
  2. `AcquireSoul 0x144dcbe00` full flow: vectorize with staged subsystem
     stubs; cross-check agent-13/50 first.
  3. `RewardEffect` slots 87/88 (`0x144d18f60`, `0x144d17310`, `0x144d165a0`):
     static anchors only (gating helpers).
  4. `Rabbit.slot159 0x144dcbab0` proximity math, `PlayVanish` tail
     `0x144c466e0`, `IO.slot235` full name-match loop, `IO.slot231`
     `0x144de38d0` semantics, `Reward` fade apply curve `0x144dc87f0`.
  5. Semantic label of Rabbit `+0x420` component needs asset/UI or runtime
     observation (code shows show/hide/append behaviour only).
- All evidence is host-side Windows exe analysis. PS4 console conformance
  (GNM/rendering, audio, input) is **console-PENDING**; no PS4 hardware claim.

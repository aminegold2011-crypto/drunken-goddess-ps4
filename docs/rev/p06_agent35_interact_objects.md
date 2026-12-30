# p06 helper (agent-35) — U18 InteractObject / Reward / Rabbit / Conditions native evidence

Task: `p06` (helper slice for owner agent-1, caveats **C04** and **C06** of
`docs/gameplay/search_rules_recovered.md`).

Source of truth: original Windows shipping exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`),
image base `0x140000000`.

Everything below is either:

* **CONFIRMED (static)** — read from raw PE bytes / disassembly at the cited VA
  and re-checked by the probe's byte anchors (`--check`), or
* **CONFIRMED (emulated)** — executed with Unicorn on the real function body,
  with only external UE5 runtime/subsystem services replaced by explicit stubs
  at their call boundaries (stub names and calls are recorded per vector in
  `analysis/rev/p06_agent35_interact_objects.json`), or
* **RESIDUAL** — clearly marked below; not vectorized yet, with the exact next
  probe.

No clean-room logic is used, and no original game bytes are committed.

## Evidence bundle

| File | Purpose |
| --- | --- |
| `tools/rev/p06_agent35_interact_probe.py` | deterministic raw-PE anchors + Unicorn vectors; `--check`, `--json` |
| `analysis/rev/p06_agent35_interact_objects.json` | full evidence: anchors (37), vtable checks (37), in-function byte patterns (16), vectors (113), recovered field/behaviour notes, residuals |
| `tests/rev/test_p06_agent35_interact_objects.py` | stdlib `unittest`; runs the probe against the original exe and asserts exact vector results |

Reproduce:

```powershell
python tools\rev\p06_agent35_interact_probe.py --check
python tools\rev\p06_agent35_interact_probe.py --check --json analysis\rev\p06_agent35_interact_objects.json
python -m unittest tests.rev.test_p06_agent35_interact_objects -v
```

Observed result: `RESULT: PASS anchors=37/37 vtables=37/37 patterns=16/16 vectors=113/113`;
tests `Ran 10 tests ... OK`.

## 1. Class vtables and override map (CONFIRMED static)

All vtables are arrays of direct function pointers in `.rdata` (C++ virtual
slots first, then `FNativeFunctionLookup {name, thunk}` pairs). The probe scans
only pointers into `.text`; IO has **236** C++ slots before the native lookup
pairs.

| Class | vtable | ctor | size | C++ slots | overrides vs base |
| --- | --- | --- | --- | --- | --- |
| `BCS_InteractObject` | `0x14790f230` | `0x144dc81d0` | `0x418` | 236 | base (slot 0 dtor `0x144d14bf0`) |
| `BCS_InteractObjectReward` | `0x14790f990` | `0x144dc83f0` | `0x4a8` | 236 | `0, 112, 159` |
| `BCS_InteractObject_Rabbit` | `0x1479113f0` | `0x144dcaba0` | `0x498` | 236 | `0, 21, 111, 112, 159, 231, 233, 234, 235` |
| `BCS_InteractObjectCondition` | `0x147910238` | `0x144d0ea90` | — | 85 | slot 84 (`0x2a0`) eval |
| `_DrinkNotUnlocked` | `0x147910528` | `0x144d0eac0` | — | 85 | slot 84 `0x144dca5f0` |
| `_EndingAchieved` | `0x147910830` | `0x144d0eb00` | — | 85 | slot 84 `0x144dca6e0` |
| `_HasSkillItem` | `0x147910b38` | `0x144d0eb30` | — | 85 | slot 84 `0x144dca7c0` |
| `_OR` | `0x147910e38` | `0x144d0eb70` | — | 85 | slot 84 `0x144dca8d0` |
| `BCS_RewardEffect` base | `0x14790d6a0` | — | — | 301 | exec slot 85, CanExecute slot 88 |
| `_AcquireSoul` | `0x14790eca0` | — | `0x60` | 301 | slot 84 `0x144dcd070`, slot 85 `0x144dcbe00`, slot 88 `0x144d165a0` |
| `_AddCoin` | `0x14790d960` | — | `0x68` | 301 | slot 85 `0x144dcc790`, slot 87 `0x144d18f60` |
| `_AddPlayerLimit` | `0x14790dc20` | — | `0x68` | 301 | slot 85 `0x144dcc860`, slot 87 `0x144d18f60` |
| `_ReduceFamLimit` | `0x14790dee0` | — | `0x68` | 301 | slot 85 `0x144dcca10`, slot 87 `0x144d18f60` |
| `_UnlockDrink` | `0x14790e1a0` | — | `0x68` | 301 | slot 85 `0x144dccf90` |
| `_AddInitialActiveTrickCount` | `0x14790e460` | — | `0x68` | 301 | slot 85 `0x144dcc810`, slot 87 `0x144d18f60`, slot 88 `0x144d17310` |

`BCS_InteractObject` condition base slot 84 is literally `32 c0 c3 cc`
(`xor al, al; ret; int3` at `0x144480680`) — the base condition always returns
false.

## 2. `BCS_InteractObject` base (CONFIRMED static + emulated predicates)

### Constructor defaults (`0x144dc81d0`)

Exact byte patterns checked by the probe:

* `+0x3b8` `TArray<uint8>` initialized at `0x144dc8350` from stack preset
  `{0x10, 0x11, 0x12}` (`66c74424701011 c644247212`), count `+0x3c0` = 3
  (`mov dword [rsi+8], 3`, `0x144dc835c`); `+0x2a8` = 0 is the byte compared
  against this array in slot 235.
* `+0x3c8` `TArray<FString>` preset `KeyImagePivot` (`0x14793ae60`) and
  `KeyImage` (`0x14793ae80`), count `+0x3d0` = 2.
* `+0x3d8` = float `0.575` (`0x3f933333`, qword store at `0x144dc8332`),
  `+0x3e0` = float `0.1` (`0x3dcccccd`, `0x144dc833d`).
* `+0x2b0/+0x2c0/+0x2d0` FStrings; `+0x2e0` byte 0; `+0x2e4` dword 0; `+0x2e8`
  word 0; `+0x2e9`, `+0x2ea` bytes 0; `+0x2f0` 0xb8-byte struct; `+0x3a8`
  delegate; `+0x32` bit 1 cleared (`and byte [rdi+0x32], 0xfd`).

### Virtual slots

| slot | VA | behaviour |
| --- | --- | --- |
| 111 | `0x144dc8cb0` | BeginPlay: `0x1423f4df0`, world via `0x1424009c0`, `0x144db9a00(world)` → game state, tail `0x144e1d0f0(state,this)` |
| 112 | `0x144dc8e30` | EndPlay: `0x144dc97a0(this, "EndPlay" @0x14793ae98)`, tail `0x1423fa7d0(this, reason)` |
| 231 | `0x144dc9d60` | StartFocus: `byte[this+0x2e9]=1`; calls `0x141205d30(this+0x2b0)`; if 0 → `0x144de2f10(this)`, if non-null calls `0x144de38d0(component, this, {+0x2b0 string, +0x2b8 dword})`; tail `0x144dc9f00` |
| 233 | `0x144dc9450` | Interacted: `byte[this+0x2ea]=1`; `0x144de2f10(this)` then `0x144de3010(component,this)` if non-null; broadcast delegate `+0x3a8` with `{this}` via `0x142302eb0`; tail `0x144dc9f00` |
| 234 | `0x144dc9b90` | jump `0x14240a1f0` (engine actor set/toggle); UFUNCTION `SetCanInteract` thunk `0x144d27dc0` calls vtable `[rax+0x750]` (slot 234) |
| 235 | `0x144dc8f80` | see below |

### Slot 235 (collect interactable component list) + `CanAcceptInteractInput`

* `CanAcceptInteractInput` (`0x144dc8d20`, CONFIRMED emulated):
  1. `world = 0x1424009c0(this)`; if null → **true**.
  2. `ctrl = 0x142faec90(world)`; if null → **true**.
  3. `key = 0x144cfd3b0(0)`; check membership of `key+0x30` in the set at
     `[ctrl+0x10]` (`+0x30` array, `+0x38` count); if not a member → **true**.
  4. Member → return `!0x144dbb9d0(ctrl)`.
* Slot 235 (`0x144dc8f80`, CONFIRMED static + partial emulated):
  scans byte array `[this+0x3b8]` count `[this+0x3c0]` for `byte[this+0x2a8]`.
  No match / empty array jumps `0x144dc91ab` (epilogue, no output append).
  Match at `0x144dc8fd5` resolves the engine object (`0x1426dc680(0)`), compares
  `0x1423f0c40` vs `0x1425dec60`, calls virtual `0x1423e7490`/`0x1423e78f0`,
  then walks the string array `[this+0x3c8]` count `[this+0x3d0]`
  (`KeyImagePivot`, `KeyImage`) matching component name indices and appending
  matched objects to the output `TArray` in `rdx`. Vectors cover the
  no-match/empty early return vs reaching the match continuation
  `0x144dc8fd5`; the full name-matching loop is static-only (RESIDUAL).

## 3. `BCS_InteractObjectReward` fade state machine (CONFIRMED static + emulated)

Constructor `0x144dc83f0` defaults (raw immediates checked by anchors): `+0x418`
byte 0; `+0x41c` float `0.2` (`0x3ecccccd`); `+0x420` float `0.6` (`0x3f19999a`);
`+0x424` byte 0; `+0x428..0x440` null; `+0x448` null weak component ptr; `+0x450`
byte 0 (fade active/type flag); `+0x454` float 0.0 (elapsed); `+0x458` float 0.0
(duration); `+0x45c` float 1.0; `+0x460` float 1.0; `+0x468..0x49f` vector
constants; `+0x498` points at `0x146945580`.

* **slot 159** (`0x144dc9e30`, Tick, `dt` in `xmm1`) — CONFIRMED emulated:
  1. Calls base tick `0x14240da50(this, dt)`.
  2. If `byte[this+0x450]==0` → return.
  3. If weak `this+0x448` is invalid (`0x141505fd0` false): `byte[+0x450]=0`;
     tail vtable slot 145 (`[vtable+0x488]`)(this, 0); return.
  4. `float[+0x454] += dt`; `progress = clamp(float[+0x454] / float[+0x458],
     0, 1)`; call `0x144dc87f0(this, progress)` (fade apply).
  5. If `progress >= 1.0` (`0x146926338` = `1.0f`): save `flag = byte[+0x450]`;
     call `0x144dc9af0(this)` (reset helper); if `flag == 2` → resolve weak
     `this+0x448` via `0x141504aa0` → component, call `0x14270c410(comp, 0, 1)`;
     set `byte[+0x450]=0`; call vtable slot 145(this, 0).
  Vectors confirm: inactive → base tick only; active mid fade
  (`elapsed 0.25 + 0.25 = 0.5`, progress `0.5`, still active); finish with
  flag 2 → reset, component call `(comp,0,1)`, flag 0, slot 145 edx 0; finish
  with flag 1 → reset, no component call, flag 0, slot 145 edx 0; invalid weak
  component → flag 0 + slot 145 edx 0, no fade/reset.
* **slot 112** (`0x144dc8e60`, EndPlay) — CONFIRMED emulated: if
  `byte[+0x450]!=0` → `0x144dc9af0(this)`, slot 145(this,0), byte `+0x450=0`;
  then `0x144dc97a0(this, "EndPlay")` and tail `0x1423fa7d0(this, reason)`.
* Helper `0x144dc9af0`: resolves weak `+0x448`; if valid calls
  `0x14240bef0(comp, +0x468)`, `0x14270a820(comp, +0x480)`, and
  `0x144c4a5a0(comp, +0x498)` (reset placement/params on the fade target).

Cross-check with owner U18: native `BCS_InteractObjectReward` only overrides
EndPlay cleanup and the fade tick; the search/reward orchestration (effect
binding, `OnEndedDelegate`, `bIsSpendSearchCost`) stays in Blueprint VM logic
already recovered by agent-1/2. Caveat **C06** native effect execution is
covered in section 6.

## 4. `BCS_InteractObject_Rabbit` (CONFIRMED static + emulated) — resolves caveat **C04**

Constructor `0x144dcaba0` creates components at `+0x418/+0x420/+0x428/+0x430`
and zeroes `+0x438`, `+0x43c`, `+0x448/+0x450/+0x458`; initializes FString
`+0x460`; `+0x470` timeline ptr null, `+0x478` timer null, `+0x480 = 1`
(`c6868004000001`), `+0x484` weak spawned-vfx ptr null, `+0x48c` timer null,
word `+0x494 = 0` (`6689ae94040000`), `+0x496 = 0`.

Component roles (from native bodies):

* `+0x420`: component A — shown on enable, hidden by `PlayVanish`, appended to
  the output array by slot 235 (semantic label not proven; see RESIDUAL).
* `+0x428`: memo component — targets of UFUNCTIONs `HideMemo`/`ShowMemo`;
  hidden on enable.
* `+0x430`: smoke/vfx component — `HandleSmokeFinished` hides it, `PlayVanish`
  shows it then calls `0x144c466e0(+0x430)`; enable hides it and calls
  `0x144c4c9e0(+0x430)` cleanup.

### Slot 233 `Interacted` (`0x144dcb370`) — exact order

```
call 0x1424009c0(this)                    ; get world
r15 = 0
if world == 0: rdi = 0 else rdi = 0x144db9a00(world)   ; game state
if byte[this+0x495] != 0: goto 0x144dcb8be             ; 1) once-per-actor guard
if !CanAcceptInteractInput(this): goto 0x144dcb8be     ; 2) input predicate
if rdi == 0: goto 0x144dcb8be                          ; 3) game state required
if !0x144e1a990(rdi, this): goto 0x144dcb8be           ; 4) live registry record
0x144dc9450(this)                                      ; 5) base Interacted
if this[+0x478] != 0: 0x144d4c4f0(this, this[+0x478], 1.0f)  ; timer/timeline
byte[this+0x495] = 1                                   ; 6) set guard (c6839504000001)
0x14240a1f0(this, 0)                                   ; 7) actor destroy/toggle
game_state[+0xc0] = this                               ; record interacted actor
... controller check, spawn vfx (+0x830/+0x848), weak-store +0x484, byte[+0x494]=1
```

`0x144e1a990` (live-record check, CONFIRMED emulated): scans
`[state+0x200]` array count `[state+0x208]`, stride `0x20`; for each entry
resolves weak ptr at `+0x14` (`0x141504aa0`) and matches `actor == rdx`; returns
true only when `byte[entry+0x1c]==0` (unconsumed live record). Vectors cover
matching live → true, consumed (`+0x1c=1`) → false, other actor → false,
scan past a consumed record to a later live record → true, empty registry →
false, null actor → false.

Vectors on slot 233 confirm:

* `+0x495 == 1` blocks before `CanAcceptInteractInput`/live-record/base
  (`get_world` is still called twice: once directly, once inside the world-null
  branch); stop at `0x144dcb8be`, flag unchanged.
* null world blocks, flag unchanged.
* no controller → `CanAcceptInteractInput == true`, then empty live registry
  blocks.
* controller in local set with predicate true → `CanAccept` false blocks.
* consumed record blocks.
* success: base Interacted called once, `+0x495` set to 1, `0x14240a1f0(this,0)`
  called, stops at `0x144dcb442`; timer skipped when `+0x478` null.
* success without controller and with non-member controller (predicate true).

`+0x495` is reset only by slot 234 enable (`word[+0x495]=0`, clearing bytes
`+0x495` and `+0x496`). **C04 is closed**: the once-per-rabbit guard is native,
per-actor, in `byte[+0x495]`, set on successful interaction and restored on
re-enable.

### Other rabbit slots

* **slot 234** `SetCanInteract/Enable(bool)` (`0x144dcb990`, CONFIRMED emulated):
  base `0x144dc9b90(this, bool)`; vtable slot 105 (`[vt+0x348]`) called with
  `!bool`. If enabling: `0x14270c410(+0x420,1,1)`,
  `0x14270c410(+0x428,0,1)`, `0x14270c410(+0x430,0,1)`,
  `0x144c4c9e0(+0x430)`, `word[+0x495]=0`, tail-jump slot 145
  (`[vt+0x488]`)(this, `byte[+0x480]!=0`). If disabling: tail-jump slot 145
  (this, 0), no component calls, guard NOT cleared.
* **slot 235** (`0x144dcb1a0`, CONFIRMED emulated): if `+0x420` non-null,
  appends it to the output `TArray<ptr>` in `rdx` (growing via `0x14113f360`).
* **slot 231** (`0x144dcba70`, CONFIRMED emulated): base slot 231 StartFocus;
  if `+0x470` non-null calls `0x144d4c4f0(this, +0x470, 1.0f)` (`xmm2=1.0`).
* **UFUNCTION wrappers** (static):
  `HandleSmokeFinished` `0x144dcb330` → `0x14270c410(+0x430,0,1)`;
  `HideMemo` `0x144dcb350` → `0x14270c410(+0x428,0,1)`;
  `ShowMemo` `0x144dcba50` → `0x14270c410(+0x428,1,1)`;
  `PlayVanish` `0x144dcb8e0` → `0x14270c410(+0x420,0,1)`,
  `0x14270c410(+0x430,1,1)`, tail `0x144c466e0(+0x430)`.
* **slot 111** `0x144dcaf30`: base slot 111, unbinds `HandleSmokeFinished`
  (`0x14793aee8`) from `+0x430+0x608` (`0x144c9b3c0`), tail `0x144d19c10`.
* **slot 112** `0x144dcaf80`: EndPlay clears `+0x48c`, `0x144dcb920` vfx reset,
  removes self from `+0x430+0x608` list.
* **slot 21** `0x144dcaee0`: clears `+0x48c` weak timer, `0x144dcb920`, tail
  `0x141452fa0`.
* **slot 159** `0x144dcbab0`: base tick + player/camera proximity handling
  (static only — RESIDUAL).

## 5. `BCS_InteractObjectCondition` evaluators (CONFIRMED static + emulated)

Common prologue of `0x144dca5f0 / 0x144dca6e0 / 0x144dca7c0`: require cond
pointer field, non-null context `rdx`, `ctx->vtable[0x170]` non-null, and
`outer->[+0x228]` (holder) non-null; resolve progress via
`0x142f072e0(holder+0x100, 0x144cfba40(0))`. `0x1489189c0` is zeroed in
emulation so the UE GC-refcount branch is skipped deterministically.

| Condition | eval VA | field | exact semantics |
| --- | --- | --- | --- |
| base | `0x144480680` | — | `xor al,al; ret` → always false |
| `_DrinkNotUnlocked` | `0x144dca5f0` | `+0x28` drink ptr | returns `!0x144e0c430(progress, drink)`; helper `0x144e0c430` returns false if `drink+0x34==0` or progress missing, else true iff some non-null entry of progress `[+0x2e0]`/`[+0x2e8]` has `entry[+0x34]==drink[+0x34]`. Consequence: drink id 0 yields **true** (not unlocked) because the helper returns false and evaluator negates. |
| `_EndingAchieved` | `0x144dca6e0` | `+0x28` dword ending id | tail `0x144e0c480(progress, id)`. Helper: id 0 → false; container = `progress[+0x3e0]` if non-null, else `progress[+0x3d8]` only when `byte[progress+0x3f0]==0`; scans container dword array `[+0x158]` count `[+0x160]` for id. |
| `_HasSkillItem` | `0x144dca7c0` | `+0x28` item array, `+0x30` count | every item must satisfy `0x144e0c620(progress,item)`; empty array → true (vacuous). Helper: `item+0x34==0` false; else scans progress `[+0x2f0]`/`[+0x2f8]` for `entry[+0x34]==item[+0x34]`; missing progress → false. |
| `_OR` | `0x144dca8d0` | `+0x28` condition array, `+0x30` count | iterates; null entries skipped; each non-null child via `0x144d18fe0(child, ctx)`; short-circuits on first true; empty/all-false → false. |

`0x144d18fe0` (wrapper, static): gets class default info via
`0x1414ca620(0x148afe6a0)`; if `byte[[rax+0xd8]] & 0x80` calls vtable slot
`[r9+0x2a0]` directly, else calls `[r9+0x250]` with an out bool on stack. The
UFunction thunk `0x144d23bd0` (`IsPass`) invokes `[rax+0x2a0]`.

## 6. `BCS_RewardEffect` native exec bodies (C06) (CONFIRMED static + emulated)

Slot 85 is the native exec body; slots 87/88 are helper predicates. All
non-discussed functions are external subsystem calls stubbed explicitly.

| Effect | exec VA | size | verified native semantics |
| --- | --- | --- | --- |
| `AddCoin` | `0x144dcc790` | `0x68` | `0x144479170`; world (`[vt+0x170]`), `outer[+0x228]` holder, `0x144da8e20(holder)` → player data; value = clamped signed 64 sum of `(int32)eff[+0x60]` and `(int32)data[+0x238]` to `[INT32_MIN, INT32_MAX]`; `0x144e12810(data, value)`; tail `0x144d19300`. Vectors: 100+50→150, INT_MAX+50→INT_MAX, INT_MAX-16+20→INT_MAX, -10+5→-5, INT_MIN+8-100→INT_MIN, +0, missing data/holder → no `set_coin`, base end still runs. |
| `AddPlayerLimit` | `0x144dcc860` | `0x68` | same lookup; `0x144e054d0(data, (dword)eff[+0x60])`; base end. Vector: forwards 300 as `edx`, skip when data missing. |
| `AddInitialActiveTrickCount` | `0x144dcc810` | `0x68` | same lookup; `0x144e05a50(data, (dword)eff[+0x60])`; base end. Vector: forwards 2. |
| `ReduceFamLimit` | `0x144dcca10` | `0x68` | `0x144d01be0(0)` map key → `0x142f072e0(outer+0x9e8, key)` → entry[+0xb8] outer → `[outer+0x340]` target → `0x144da94e0(target, -(dword)eff[+0x60])` (negated); base end. Vectors: 7 → `edx = -7` on +0x340 target; missing lookup entry/target skips call. |
| `UnlockDrink` | `0x144dccf90` | `0x68` | guard `qword[eff+0x60]!=0`; same data lookup; `0x144e136c0(data, qword[eff+0x60])`; base end. Vectors: forwards ptr, null payload skips. |
| `AcquireSoul` | `0x144dcbe00` | `0x60` | static summary only: gated by `[+0x38]`, `[+0x91]`, `0x141505fd0(+0x68)`; calls `0x144479170`, world/state, `0x144e1b410`, `0x144d76130`, `0x144e293e0`, `0x144e2d440`, `0x144e1b250` etc. (large flow; see agent-13/50 AcquireSoul work). Slot 84 `0x144dcd070`, slot 88 `0x144d165a0`. RESIDUAL: not fully vectorized here. |

Owner caveat C06 is therefore closed for `AddCoin`, `AddPlayerLimit`,
`AddInitialActiveTrickCount`, `ReduceFamLimit`, `UnlockDrink` (the five small
numeric/counter effects that gate search rewards); `AcquireSoul` remains mostly
static in this slice, and `RewardEffect_EventScript` /
`RewardEffect_RunChobiScript` registration wrappers were not resolved here
(see RESIDUAL).

## 7. Residuals / next probes

1. `RewardEffect_EventScript` (owner cites exec slot 85 `0x144dcc8b0`,
   registration `0x144d00410`) and `RewardEffect_RunChobiScript` (registration
   `0x144d00650`): resolve their vtable/wrapper by locating the registration
   calls' class-default vtable stores (same method used for the other six
   effects), then anchor slot 85 and inspect `0x144dcc8b0` body.
2. `AcquireSoul` full flow (`0x144dcbe00`): vectorize with staged subsystem
   stubs per call site; cross-check agent-13/50 reports first to avoid
   duplication.
3. `RewardEffect` slot 87/88 helpers (`0x144d18f60`, `0x144d17310`,
   `0x144d165a0`): static anchors only; not needed for numeric effect results
   but relevant to effect gating UI.
4. `Rabbit.slot159` (`0x144dcbab0`) player/camera proximity math and
   `PlayVanish` tail `0x144c466e0`; `IO.slot235` full name-matching loop and
   `IO.slot231` `0x144de38d0` semantics; `Reward` fade apply
   `0x144dc87f0` internal curve (only progress forwarding is vectorized).
5. `+0x420` rabbit component semantic label (visual mesh vs burn/memo): needs
   asset/UI names or runtime observation; code-only evidence shows the call
   pattern above.
6. All of this is host-side evidence from the Windows shipping exe. PS4
   runtime conformance (GNM/rendering, audio, input) is console-PENDING; no
   PS4 hardware claim is made here.

## 8. Owner integration notes

* `docs/gameplay/search_rules_recovered.md` U05 caveat C04: replace "pending"
  with the native evidence in section 4 (slot 233 guard order, `+0x495` once
  flag, live-record `0x144e1a990`, slot 234 reset).
* U18 caveat C06: attach section 6 for the five numeric effects; leave
  AcquireSoul/EventScript/Chobi as explicit residuals.
* Suggested canonical machine-readable inputs: this bundle's JSON
  (`analysis/rev/p06_agent35_interact_objects.json`), which does not modify any
  owner file.

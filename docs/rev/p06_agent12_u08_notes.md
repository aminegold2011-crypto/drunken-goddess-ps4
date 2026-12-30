# U08 (p06 / agent-12) — search/interact targeting semantics from the shipping exe

Reverse-engineered semantics of the `DT_TargetPreset_Interact` targeting pipeline
and the `GA_SearchMode_Player_SearchInteractObject` result handling, recovered
from the original Windows shipping executable.

- Target: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- Size: `151393064` bytes
- SHA-256: `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- Image base: `0x140000000`
- Method: Capstone 5.0.7 disassembly over PE section VA mapping + direct byte
  reads of constants/strings; no Ghidra, no exe patching, no running of the game.
- Assets: task order and serialized values cross-referenced from
  `analysis/gameplay/search_mode.json` (`DT_TargetPreset_Interact`, lines
  24040–24118) and `docs/gameplay/search_mode.md`; K2 flow from agent-2's p06
  listing (`GA_SearchMode_Player_SearchInteractObject`).

Reproducible artifacts:

| Artifact | Purpose |
|---|---|
| `tools/rev/p06_agent12_u08_probe.py` | Executable reference model + `--verify` (self-test vectors + optional exe signature/constant/string checks). Pure Python (exe checks use stdlib `struct`, no third-party deps). |
| `tests/rev/test_p06_agent12_u08.py` | 25 pytest vectors covering every decoded branch plus optional exe verification. |
| `analysis/rev/p06_agent12_u08.json` | Machine-readable address map, struct layouts, pseudocode, DT mapping, hypotheses, unresolved probes. |

Rerun:

```powershell
python tools\rev\p06_agent12_u08_probe.py --verify `
  --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
python -m pytest -q tests\rev\test_p06_agent12_u08.py
```

Latest local result: self-test `ALL PASS`; exe `36 checked, 0 failed`; pytest
`25 passed`.

---

## 1. Pipeline overview

`DT_TargetPreset_Interact` has five targeting tasks executed in this order:

1. **`TargetingSelectionTask_Trace_0`** (`TargetingSelectionTask_Trace`) — sweeps
   a sphere (radius 5) forward 100 units from the player/request source with a
   `(0,0,80)` source offset; `CollisionProfileName = NoCollision` forces the
   channel branch; `bComplexTrace = true`; `bIgnoreSourceActor = true`. Produces
   the initial candidate result array (one entry per distinct resolved
   `BCS_InteractObject` at weak `+0xb8`, stride `0x108`).
2. **`TargetingFilterTask_ActorClass_0`** (`TargetingFilterTask_ActorClass`) —
   keeps only candidates whose class chain matches required classes
   `BP_InteractObjectReward` or `BP_InteractObject_Rabbit`; ignored list empty.
3. **`BCS_TargetingFilterTask_InteractSide_0`** — keeps candidates with the same
   subsystem tag as `BCS_SearchModeSubsystem+0x210` (`+0x2e8`) and whose source
   position is in front of the object (using its cached rotator + yaw offset,
   2D cone, dead zone).
4. **`BCS_TargetingFilterTask_Occluded_0`** — removes candidates hidden from the
   source actor (+ `SourceOffset (0,0,80)`) when traced toward the candidate;
   ShapeComponent hits are added to the ignore list and retried (max 32).
5. **`TargetingFilterTask_SortByDistance_0`** — computes squared 3D distance from
   source to each candidate object root, normalizes by max score, adds
   `+norm` (ascending default) to candidate score `+0x100`, and sorts ascending.
   Therefore **result element 0 is the nearest surviving candidate**.

`GA_SearchMode_Player_SearchInteractObject` (K2, agent-2 listing):
`AbilityTask_PerformTargeting.PerformTargetingRequest(self, DT_TargetPreset_Interact, true)`
→ bind `OnTargetReady` → `ReadyForActivation()` → on ready:
`GetGameInstanceSubsystem(TargetingSubsystem)` → `GetTargetingResultsActors`
→ `Array_Get(Targets, 0)` → dynamic cast to `BCS_InteractObject` → assign
`Current Intractable Object` → `StartFocus()`. The reward-rejected path clears
`BCS_SearchModeSubsystem.CurrentInteractingObject`.

Confirmed filter convention: base filter Execute (`0x144c776c0`) walks the
results TArray backwards, calls virtual slot 87 per candidate, and removes the
candidate (memmove `0x1467d653b`, decrement count) when slot 87 returns **true**.
So slot 87 returns **true = filter out / remove**, **false = keep**.

---

## 2. Confirmed address map

### 2.1 Task classes

| Class | Vtable | StaticClass / ctor | Slot 85 Execute / slot 87 Filter | Wide name |
|---|---|---|---|---|
| `TargetingSelectionTask_Trace` | `0x14781fc88` (96 slots) | static class `0x144c71d50`, ctor `0x144c74d90`, native size `0x178` | Execute `0x144c77b30`; complex path `0x144c78390`, legacy `0x144c79480` | `0x14781ac62` |
| `TargetingFilterTask_ActorClass` | `0x14781efa0` | static class `0x144c73ac0`, ctor `0x144c74b70` | slot87 `0x144c7d870` | `0x1478186b2` |
| `TargetingFilterTask_SortByDistance` | `0x14781f2f0` | static class `0x144c71c70`, ctor `0x144c74be0` | Execute `0x144c77be0`; score getter slot87 `0x144c7a990` | `0x147818a62` |
| `BCS_TargetingFilterTask_InteractSide` | `0x147931d68` | ctor `0x144d31740` | slot87 `0x144dcd460` | `0x14792b022` |
| `BCS_TargetingFilterTask_Occluded` | `0x147932080` | ctor `0x144d31770` | slot87 `0x144dcd600` | `0x14792b942` |
| `TargetingFilterTask_BasicFilterTemplate` | — | — | prep slot84 `0x144c7ba90`; exec slot85 `0x144c776c0` | `0x1478187c2` |

Shared base slots: slot84 `0x144c7ba90` (state/task check, sets `state+4=1`),
slots 86/87 default `0x141148e30` (returns 0).

Trace native function table (9 getters) at `0x14781a9f0`; vtable extras:
88 `0x144c7b6c0` rotation, 89 `0x144c7b330` box half extents,
90 `0x144c7b440` capsule half height, 91 `0x144c7b6b0` radius,
92 `0x144c7b950` trace length, 93 `0x144c7b7b0` trace direction,
94 `0x144c7b030` source offset, 95 `0x144c7ac70` source location.

### 2.2 Key helper functions

| VA | Role |
|---|---|
| `0x144dc94a0` | Front-yaw helper (`front_has_target`) |
| `0x144c7d870` | ActorClass filter slot87 |
| `0x144c7a990` | SortByDistance `GetScore` |
| `0x14297a570` | Double division guard: `a/b`, or `0.0` when `b == 0` (bytes `0f57d2660f2eca7405f20f5ec1c30f57c0c3`) |
| `0x144c75040` / `0x144c75cf0` | Ascending sort helpers (introsort / heap-sift) selected by SortByDistance byte `+0x28` bit1 |
| `0x144c7b7b0` | Trace direction getter (ExplicitTraceDirection else source actor forward) |
| `0x144c7ac70` | Source location getter: rec null → 0; rec->actor → `0x142400550(actor,out)`; else rec `+0x10..+0x28` vector |
| `0x144c7bbb0` | Complex trace ignore helper (`task+0x170 & 4` → rec->actor; `& 8` → rec->actor2; plus extra actors via `0x1426195f0`) |
| `0x144c7bb00` | Legacy trace ignore helper (separate `[ext+0x78]` bits 2/4/8; not used by DT complex path) |
| `0x144c7b9f0` | Complex async callback → converts hits, sets `state+4=3` |
| `0x144c7c910` | Hit → result conversion, dedupe by weak `+0xb8` |
| `0x142843b30` / `0x141504aa0` | Weak object/actor resolution (`+0xb8` object, `+0xd8` actor) |
| `0x1424009c0` | `GetWorld`-style actor lookup used by InteractSide/Occluded |
| `0x142cca750` | Actor closest-point helper for Occluded target override |
| `0x142612f60` | Query params ctor |
| `0x142619590` / `0x142619690` / `0x1426195f0` | Query ignore add (two actors / hit actor / TArray) |
| `0x14262b360` | Line trace single by channel used in Occluded loop |
| `0x14283de60` | Trace type query → collision channel wrapper |
| `0x14261be80` / `0x14261b370` | Complex shape sweep / line trace by channel |
| `0x14261c000` / `0x14261b620` | Complex shape sweep / line trace by profile |
| `0x1423f3670` | SortByDistance custom metric helper (only when byte `+0x30 != 0`; not used by DT) |

### 2.3 Request/result tables (runtime globals)

| Global | Data/count VAs | Entry stride | Getter |
|---|---|---|---|
| Results | `0x148af8a28` / `0x148af8a30` | `0x18` map entries; result array elements `0x108` | `0x144c7a3f0` (creates via `0x144c73ff0`), TArray ptr via `0x144c7a160` |
| Task slots | `0x148af8a40` / `0x148af8a48` | `0x10` | `0x144c7a2e0` |
| State | `0x148af8a58` / `0x148af8a60` | `0x0c` | `0x144c7a0e0` / get-or-add `0x144c7a360` |
| Tick requests | `0x148af8a70` / `0x148af8a78` | `0x38` | `0x144c7a500` (init `0x144c7bd90`; tick `0x144c7dbd0`) |
| Source records | `0x148af8b18` / `0x148af8b20` | `0x40` | `0x144c7a260` |

Request lifecycle (confirmed pieces):
`0x144c7daa0` (request start/register, called from `0x144c7c26b` / `0x144c7da51`
/ `0x144c80498`) initializes tick-map entry (`0x144c7bd90`: subsystem ptr `+0`,
source vector `+0x20/+0x28`), gets state record via `0x144c7a360`, sets
`state+5 |= 1` (active), `[state]=0`, `state+4=0`, appends request id to
subsystem TArray `[sub+0x40]` count `[+0x48]` cap `[+0x4c]`.
`0x144c7d240` clears bit2, `0x144c76660`/`0x144c76950` set bit1. Trace slot85
(`0x144c77b30`) takes the complex path iff the state record exists and
`state+5 & 1` is set.

### 2.4 Verified constants and strings

| VA | Value | Use |
|---|---|---|
| `0x146926398` | double `1.0` | direction/XY norm equality; SortByDistance ascending factor |
| `0x14693f1e8` | double `-1.0` | SortByDistance descending factor |
| `0x1469262f0` | double `9.99999993922529e-09` | vector length-squared zero threshold (`l2 < 1e-8`) |
| `0x14694ed48` | double `9.999999747378752e-05` | front-helper dead zone (`|dx|` and `|dy|` <= ~1e-4) |
| `0x146952d88` | double `0.017453292519943295` | degrees → radians (π/180) |
| `0x146952eb8` | double `360.0` | rotator normalization |
| `0x14693de90` | float `-1.0` | closest-point failure return |
| `0x14862d270..0x14862d288` | 24 zero bytes + double `1.0` | default vector (0,0,0) / quaternion identity |
| `0x14862d470` / `0x14862d480` | default rotation constants | Trace rotation defaults |
| `NoCollision` (wide) | `0x14781f970` | Trace profile comparison (`0x14130a6e0`) |
| `BCS_InteractOcclusion` (ascii) | `0x14793af98` | Occluded query category string |
| `bAscending`, `bComplexTrace`, `bMultiTrace`, `bIgnoreSourceActor`, `bIgnoreInstigatorActor`, `ExplicitTraceDirection` | `0x14781b910`, `0x14781abd0`, `0x14781abe0`, `0x146d263d0`, `0x14781bdf0`, `0x14781abb8` | Property-name evidence for hypotheses (offsets not parsed from reflection) |
| `ETargetingTraceType::Line/Sphere/Capsule/Box` | `0x147818e80/ea0/ec0/ee0` | Trace type enum strings |

All 36 exe checks (15 signatures, 7 constants, 14 strings) pass via
`--verify --exe`.

---

## 3. Decoded semantics

### 3.1 Front-yaw helper `0x144dc94a0`

Confirmed full function:

1. If `byte[obj+0x2e0] == 0` → return true.
2. Owner component `[obj+0x1b8]`; its location at `+0x210/+0x218/+0x220`
   (double X,Y,Z); if null, location is `(0,0,0)`.
3. `dx = target.x - loc.x`, `dy = target.y - loc.y` (Z unused).
4. If `|dx| <= 1e-4` AND `|dy| <= 1e-4` → return true (dead zone).
5. Rotator: component quaternion at `comp+0x1f0..+0x210` with lazy cached
   rotator at `comp+0x1d8` (`+0x20/+0x28/+0x30` pitch/yaw/roll doubles);
   helpers `0x142398d10` / recompute `0x14125cb50`; no component → zero rotator.
6. Yaw += `float[obj+0x2e4]` (front yaw offset).
7. Forward vector via `0x141260e10` (rotator degrees → unit vector).
8. Normalize only X,Y: if `l2 == 1.0` keep; elif `l2 < 1e-8` → `(0,0)`; else
   divide by `sqrt(l2)`. (So pitch straight down yields zero XY → dot 0 → false.)
9. Return `fx*dx + fy*dy > 0.0` (strict; perpendicular or NaN is false).

### 3.2 `BCS_TargetingFilterTask_InteractSide` `0x144dcd460`

Returns true (filter out):

1. Resolve object from candidate `+0xb8` via `0x142843b30`; if null → false.
2. `obj->IsA(BCS_InteractObject class 0x144d042a0)` false → false.
3. World-like `0x1424009c0(obj)`; if non-null get subsystem
   `0x142f072e0(world+0x9e8, BCS_SearchModeSubsystem class 0x144d061c0)`.
   If subsystem exists and `byte[sub+0x210] != byte[obj+0x2e8]` → true.
4. Request record `0x144c7a260(*(u32*)handle)`; null → false.
5. Source position:
   - `rec->actor` non-null: actor root component location if it exists, else
     `(0,0,0)`.
   - actor null: if record vector `+0x10..+0x28` is all zero → false (keep);
     else use that vector.
6. Return `!front_has_target(obj, source)`.

### 3.3 `TargetingFilterTask_ActorClass` `0x144c7d870`

Returns true (filter out):

1. Resolve object from candidate `+0xb8`; null → true.
2. IgnoredActorClassFilters TArray at task `+0x38` (data) / `+0x40` (count):
   compare candidate's class chain (class pointer `[obj+0x10]`, chain via
   `[class+0x30]`, count `[class+0x38]`) against each filter class descriptor
   (`+0x30`). Any match → true.
3. RequiredActorClassFilters at task `+0x28` (data) / `+0x30` (count): any match
   → false (keep).
4. No match: return `required_count > 0` (empty required list keeps; non-empty
   with no match filters out).

DT preset: Required = `[BP_InteractObjectReward, BP_InteractObject_Rabbit]`,
Ignored empty.

### 3.4 `BCS_TargetingFilterTask_Occluded` `0x144dcd600`

Ctor `0x144d31770` writes `word[+0x28] = 0x0103` → trace channel byte `+0x28 = 3`
(`TraceTypeQuery3`), `ignore_shape_components` byte `+0x29 = 1`; SourceOffset
`+0x30..+0x48` defaults to zero; DT serializes `(0,0,80)`. (InteractSide ctor
`0x144d31740` only calls base and sets vtable `0x147931d68`.)

Returns true (filter out / occluded):

1. If candidate byte `+0xad & 2` → false (skip occlusion).
2. Resolve candidate object (`+0xb8`) and source actor from request record
   (`0x144c7a260(handle)->actor`); if either null → false.
3. World from source actor `0x1424009c0`; null → false.
4. `TraceStart = actor_root_loc(source actor or (0,0,0)) + task.SourceOffset`.
5. `TargetPoint = root_loc(candidate object or (0,0,0))`.
   - If candidate `+0xad & 1`: `TargetPoint = candidate[+0x28..+0x40]` hit loc.
   - Else if weak actor `+0xd8` (via `0x141504aa0`) resolves:
     `ret = 0x142cca750(actor, &TraceStart, &out, 0)`; if `ret > 0.0` (float
     `comiss`/`jbe`), `TargetPoint = out`.
6. Build query params (`0x142612f60`, category globals `0x148b00c50/58`, string
   `BCS_InteractOcclusion`), add source actor and candidate object to ignore
   list (`0x142619590`).
7. Loop up to 32 iterations: zero `0x100` hit struct; call
   `0x14262b360(world, &hit, &TraceStart, &TargetPoint, byte[task+0x28], &ctx, 0x148965790)`.
   - Miss → false (keep).
   - Hit: resolve hit actor from hit `+0xd8` via `0x141504aa0`.
     If `byte[task+0x29] == 0` OR hit actor null OR hit actor is NOT
     `ShapeComponent` (class `0x1426da430`) → update weak global candidates
     `0x148b00c60/0x148b00c68` and return true (occluded).
     Else add hit actor to ignore list (`0x142619690`), increment, continue.
8. 32 exhausted → false (keep).

### 3.5 `TargetingFilterTask_SortByDistance` `0x144c77be0` + `0x144c7a990`

Ctor `0x144c74be0`: `byte[+0x28] = (old & 0xfd) | 1` (bit0 = 1 default,
bit1 = 0), `word[+0x30] = 0x0100` (byte `+0x30 = 0`, byte `+0x31 = 1`).

`GetScore` (`0x144c7a990`) returns float:

- Source position: request record (if null → 0); if `rec->actor` present →
  root component loc or 0; else if record vector nonzero → record vector; else 0.
- Resolve candidate object `+0xb8`; null → `0.0f`.
- If `byte[task+0x30] != 0`: call `0x1423f3670(obj, &source, byte[task+0x31],
  &out, 0)`. If float `d >= 0` (`comiss` with NaN/negative falling back) return
  `float(d*d)`; else fall through to root distance.
- Root component loc (or 0) minus source: squared 3D distance computed in
  doubles then converted to single-precision float (`cvtsd2ss`).

Execute (`0x144c77be0`):

1. State bookkeeping: if active and task matches → `state+4 = 2`.
2. Iterate result array, compute each score into temp float array, track
   `max` starting at `0.0f` (`maxss`).
3. If all candidates scored and count > 0:
   - `factor = byte[task+0x28] & 1 ? +1.0 : -1.0` (double);
   - for each candidate: `norm = div_guard(score, max)` (double; `max == 0`
     yields `0.0`, **not** `score`); existing `float[+0x100]` is widened,
     `+ norm*factor` in double, converted back to float and stored (confirmed
     `0x144c77d7e..0x144c77d99`).
4. Sort ascending by `+0x100`: if `byte[+0x28] & 2` → `0x144c75cf0`
   (heap-sift); else `0x144c75040` (introsort).
5. If active and task matches → `state+4 = 3`.

DT defaults: flags `1` → ascending, normalized score ascending → nearest first;
bit1 0 → introsort; byte `+0x30 = 0` → squared root-component distance; byte
`+0x31 = 1`.

### 3.6 Trace task `0x144c77b30` / complex path `0x144c78390`

Ctor `0x144c74d90` defaults: TraceType byte `+0x28 = 0` (Line), channel
`+0x29 = 0`, CollisionProfileName qword `+0x2c = 0`, radius `+0x38 = 10.0`,
capsule half height `+0x60 = 10.0`, box extents `+0x88/+0xb0/+0xd8 = 10.0`,
rotation `+0x100` zero, length `+0x118 = 10.0`, source offset `+0x140` zero,
explicit direction `+0x158` zero, flags byte `+0x170 = (old & 0xf2) | 2`
(bit1 = 1, bits 0/2/3 = 0, upper bits preserved).

Slot85 `0x144c77b30`: gets state record `0x144c7a0e0(handle)`; if record and
`flags & 1` (active) and task matches (`0x144c7a2e0`): `state+4 = 2`. Re-fetches;
if record exists and still active → complex path `0x144c78390`; else legacy
path `0x144c79480`.

Complex path confirmed:

1. World: `world(rec->actor)` else `world(rec->actor2)` else task world.
2. Direction: dispatch via `0x144c7b700` → slot93 `0x144c7b7b0`:
   - `ExplicitTraceDirection` (`+0x158/+0x160/+0x168`) nonzero → copy it.
   - Else rec/actor present and actor check (`0x141457020(rec, 0x142b8a990(0))`)
     → `0x142bae230(rec->actor, &rotator)` + `0x141260e10` → forward.
     Fallback `0x144c7a6d0(rec->actor, out)` covers alternate lookup.
   - Else zero vector.
3. Normalize direction: `l2 == 1` keep; `l2 < 1e-8` → zero; else divide by
   `sqrt(l2)` (`l2` is 3D length squared).
4. Source location: slot95 `0x144c7ac70`: rec null → zero; `rec->actor` →
   `0x142400550(actor, out)`; else record vector `+0x10..+0x28`.
   `start = source_loc + source_offset` (slot94, task `+0x140`).
   `length` from slot92 (`+0x118`); `end = start + dir*length`.
5. Rotation: for TraceType 2 (Capsule) / 3 (Box) call `0x144c7b450` (slot88,
   task `+0x100`), otherwise default zero rotation (`0x14862d470/0x14862d480`).
6. Query context: `0x142612f60(&ctx, qword[0x148af8e38], &world, byte[task+0x170] & 1, 0)`.
7. Ignore actors via `0x144c7bbb0(task, handle, &ctx)`:
   `task+0x170 & 4` → add `rec->actor`; `& 8` → add `rec->actor2`; plus
   additional actors from slot87 getter via `0x1426195f0`.
8. Async callback object (0x28 bytes, vtable `0x146922b70` → `0x1478202b0`,
   handle/thread/task weak ptr/callback `0x144c7b9f0`) stored in TArray.
9. Branch on `CollisionProfileName` (`+0x2c`) compared with `NoCollision` via
   `0x14130a6e0`:
   - equal → channel `0x14283de60(byte[task+0x29])`; shape types 1/2/3 →
     `0x14261be80` (sphere/capsule/box sweep), type 0 → `0x14261b370` (line);
   - not equal → profile branch: shape → `0x14261c000`, line → `0x14261b620`.
10. Shape encodings: Sphere `{dword 2, radius}`; Capsule `{dword 3, radius,
    half_height}`; Box `{dword 1, x, y, z}`; Line no shape.

DT preset mapping: TraceType = Sphere (1), radius 5.0, length 100.0,
`DefaultSourceOffset = (0,0,80)`, `CollisionProfileName = NoCollision`,
`ExplicitTraceDirection` unset (zero) → direction comes from source actor
forward, `bComplexTrace = true`, `bIgnoreSourceActor = true`.

Callback `0x144c7b9f0`: on request id != 0 calls
`0x144c7c910(task, &requestId, datum+0x150)`; then re-fetches state and, if
still active with matching task, sets `state+4 = 3`.

### 3.7 Hit → result conversion `0x144c7c910`

Confirmed:

1. Return if request id == 0 or hit count <= 0.
2. Results TArray via `0x144c7a3f0(id)`, element stride `0x108`.
3. For each 0x100-byte hit: resolve object from `hit+0xb8` via `0x142843b30`;
   null → skip. Scan existing results resolving their `+0xb8`; duplicate → skip.
4. Append: zero 0x100 bytes, write defaults — float `+0x4 = 1.0f`, dword
   `+0xa4 = -1`, weak ptr struct at `+0xc8 = {qword 0, dword -1, byte 0}`,
   float `+0x100 = 0.0f` — then copy the 0x100 hit bytes. Score remains 0 until
   SortByDistance.

Legacy path `0x144c79480` (partial, not exercised by the DT when a request is
active): same prologue/start/length/shape setup; tests `byte[task+0x170] & 2` at
`0x144c797ce` to pick single vs multi trace variants and allocates hit arrays
when bit1 is 0; shared hit→result dedupe loop; ignore helper `0x144c7bb00`
reads separate `[ext+0x78]` bits 2/4/8 instead of `task+0x170`.

---

## 4. Data layouts

Candidate/result element (stride `0x108`):

| Offset | Meaning |
|---|---|
| `+0x04` | float `1.0f` default from hit conversion |
| `+0x28..+0x40` | FVector hit location (doubles); Occluded target when `+0xad & 1` |
| `+0xad` | bit0 = use hit location as Occluded target; bit1 = skip Occluded |
| `+0xb8` | weak object pointer (resolves to `BCS_InteractObject`) |
| `+0xc8` | weak ptr default `{qword 0, dword -1, byte 0}` |
| `+0xd8` | weak actor pointer (Occluded closest-point target) |
| `+0x100` | float score (0 default; SortByDistance adds signed normalized score) |

Request source record (stride `0x40`): `+0x0` actor, `+0x8` actor2,
`+0x10..+0x28` FVector source vector, `+0x4` state byte, `+0x5` flags byte
(bit0 active).

Request state record (stride `0x0c` map entry): `+0x0` task-slot index dword,
`+0x4` state byte (0/1/2/3), `+0x5` flags byte (bit0 active, bit1/bit2 async).

`BCS_InteractObject`: root component `+0x1b8` (loc `+0x210/218/220`, quat
`+0x1f0..+0x210`, rotator cache `+0x1d8`), front-restricted byte `+0x2e0`,
front yaw offset float `+0x2e4`, subsystem tag byte `+0x2e8`.

Trace task: see §3.6. ActorClass: Required `+0x28/+0x30`, Ignored `+0x38/+0x40`.
SortByDistance: flags `+0x28`, custom metric `+0x30/+0x31`. Occluded: channel
`+0x28`, ignore-shape bool `+0x29`, SourceOffset `+0x30/+0x38/+0x40`.

---

## 5. Confidence, hypotheses, and unresolved probes

Confirmed by direct exe instructions/bytes: every address and algorithm above
except where explicitly marked partial/inferred. Constants and 36 signatures
are rechecked by the probe's `--verify --exe`.

Strong inference (behavior confirmed; UPROPERTY→raw-bit name mapping inferred):

- **H1** Trace byte `+0x170` bit0 = `bComplexTrace` (fed to query params ctor
  arg4; ctor default 0; DT serializes true). Evidence: `0x144c785b6..c2`.
- **H2** Trace `+0x170` bit2 = `bIgnoreSourceActor` (gates adding `rec->actor`
  to ignore list), bit3 = `bIgnoreInstigatorActor` (adds `rec->actor2`), bit1
  default 1 = `bMultiTrace` (legacy variant selector). Property strings exist
  at the VAs listed above. DT `bIgnoreSourceActor=true` → inferred effective
  flags `0x02|0x01|0x04 = 0x07`.
- **H4** Candidate `+0xad` bit0 = use stored hit location as Occluded target;
  bit1 = skip Occluded (branches in `0x144dcd600`; source field names unknown).
- **H5** Occluded byte `+0x29` is a bool (name unknown): ctor default true;
  true ignores ShapeComponent hits and retries; false lets any hit occlude.
- **H6** SortByDistance `+0x28` bit0 = `bAscending`; bit1 selects sort helper;
  `+0x30/+0x31` are custom-metric toggle and bool. Names for bit1 and
  `+0x30/+0x31` not located.

Hypotheses / unresolved (next probes):

- **H3** Raw `TraceTypeQuery3` numeric value in `+0x29`: model uses `2` only
  as placeholder label (tests do not assert a channel number); exe resolves via
  `0x14283de60(byte[task+0x29])`. Probe: disassemble/wrap `0x142625700` +
  `0x142621e60` or breakpoint `0x14283de60` with `ecx=2`.
- **H7** `0x142cca750` return > 0 meaning closest point found; `0x142612f60`
  arg4 meaning complex-trace flag. Probe: inspect callee bodies or log returns
  in-game around interact-object collision shapes.
- Exact UPROPERTY offsets for `+0x170` bits, SortByDistance names, and Occluded
  `+0x29` name: parse cooked preset tag stream / reflection, or set debugger
  read breakpoint at `0x144c785b6` during `GA_SearchMode_Player_SearchInteractObject`.
- Legacy trace path `0x144c79480`, ignore helper `0x144c7bb00`, async state
  machine `0x144c7dbd0` only partially decoded (not used by DT while request
  active). SortByDistance custom metric `0x1423f3670` partially decoded (not
  used by DT defaults).
- In-game confirmation vector still needed: known interactables with front/back,
  wall vs ShapeComponent occlusion, equal distances; compare per-task candidate
  counts in results array with the model's vector tests.

## 6. Cross-check with agent-50 (p41 partial decode)

Agreements: InteractSide/Occluded addresses, vtables, ctors, Occluded early-out
`[+0xad]&2`, object/source/world checks, SourceOffset, line trace
`0x14262b360`, ShapeComponent class `0x1426da430`, 32-iteration loop, front
helper `0x144dc94a0`.

Extensions/corrections from this slice: full return/loop semantics for Occluded
(true = occluded/filter out; loop exhaustion keeps; `+0x29` true retries
ShapeComponent hits, false occludes immediately); `0x14297a570` returns 0 on
zero denominator; full ActorClass, SortByDistance, trace complex geometry,
hit→result conversion, request table layouts, and DT runtime mapping.

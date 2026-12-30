# p06 helper agent-55 — U13 Data_PlayerSearch decode + native consumer proof

Scope: p06 helper slice **U13** (`Data_PlayerSearch` float payload; g03 prototype
line "Exposes component defaults (max walk 105, camera Z 65), `*_known=false`")
plus an independent byte-level U14 cross-check and deterministic vectors.

All VAs below use the shipping image base `0x140000000`. Original analyzed:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(size `151,393,064`, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).

## 1. Recovered result (confirmed)

`Data_PlayerSearch` is **not** an opaque float blob. It is a
`BCS_SearchModeCharacterDataAsset` with a 2-entry `InstancedPropertyBag` and a
10-byte serialized payload:

| order | PropertyBag entry | type | asset value | native offset | class default |
|---|---|---|---|---|---|
| 1 | `MoveSpeed` | Float | **280.0f** (`0x438c0000`) | DataAsset `+0x680` | 150.0f |
| 2 | `CameraRotationSpeedRate` | Float | **1.5f** (`0x3fc00000`) | DataAsset `+0x688` | 1.0f |

`CameraRotationSpeedRate` is **not** a camera position/Z value. It is the input
look-sensitivity multiplier read by `BP_Player_Search` in the `IA_Look` graph
(agent-2 K2 evidence: `AddControllerYawInput(CameraRotationSpeedRate * X)` and
`AddControllerPitchInput(-Y * CameraRotationSpeedRate)`).

The prototype's "camera Z 65" is also real, but **not in `Data_PlayerSearch`**:
`BP_Player_Search` export `GameplayCamera_GEN_VARIABLE` (class
`GameplayCameraComponent`) has `RelativeLocation = {X: 0, Y: 0, Z: 65.0}`.
The "max walk 105" is the `CharMoveComp` CDO `MaxWalkSpeed=105.0` /
`MaxWalkSpeedCrouched=105.0` that exists **before** `BeginPlay` applies
`Data_PlayerSearch.MoveSpeed` and the user's speed percent.

## 2. Asset evidence: raw package + cooked JSON

Raw package extracted independently with CUE4Parse (VFS key
`PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Search/Player/Data_PlayerSearch.uasset`):

- size `502` bytes, SHA-256 `ff275bf960173879b232c58ffa893a9a8c462cb43449885429619b7e0b4861eb`
  (matches the committed extraction manifest entry in
  `analysis/extraction/manifest.part-001.jsonl`, whose BLAKE3-160 verification is
  `b14cd4d362d0a3e1ede10b3fbcc27c5e8a3c1f1ec3de48ed6b34d63097d25357`).
- header `00 00 00 00 78 01 00 00` (HeaderSize `0x178`).
- payload at raw offset `0x1e4`: `00 05 00 00 8c 43 00 00 c0 3f` (10 bytes);
  `280.0f` at `0x1e6`, `1.5f` at `0x1ea`; package tail
  `... 0a 00 00 00 | 00 05 00 00 8c 43 00 00 c0 3f | 00 00 00 00 c1 83 2a 9e`.
- ASCII names inside the package include `Data_PlayerSearch`, `MoveSpeed`,
  `CameraRotationSpeedRate`.

Cooked JSON export (`CookedJsonExport`; optional `--data-json` in the probe):

- `cooked_class = BCS_SearchModeCharacterDataAsset`, root export `Data_PlayerSearch`.
- Root property `PropertyBag` (`StructProperty`, `struct_type=InstancedPropertyBag`)
  has `PropertyDescs.count = 2`, `SerialSize = 10`:
  1. `Name=MoveSpeed`, `ValueType=Float`, `PropertyFlags=Edit`,
     `ID={A:968267513, B:1173918594, C:773116080, D:3586413942}`
  2. `Name=CameraRotationSpeedRate`, `ValueType=Float`, `PropertyFlags=Edit`,
     `ID={A:2657351939, B:1221003982, C:1335037374, D:1191538278}`

Descriptor-order → payload mapping is proven by native reflection offsets
(below), native ctor defaults (`150.0f` first, `1.0f` second) and runtime
consumers (`MoveSpeed`→`MaxWalkSpeed`; `CameraRotationSpeedRate`→actor`+0x688`).

## 3. Native exe evidence

### 3.1 `BCS_SearchModeCharacterDataAsset`

- `StaticClass` `0x144d07df0`; ctor thunk `0x144d0fc00` (`jne` to) ctor
  `0x144dc2450` (size `0x259`); vtable `0x14791b008`.
- Ctor initializes bag at `[this+0x28]` via `0x14115eda0`, then adds two float
  properties with `0x1413dec50`:
  - `0x144dc25d6` loads `xmm2` from `0x146a1f590` = `150.0f` (`00001643`);
  - `0x144dc25ee` loads `xmm2` from `0x146926338` = `1.0f` (`0000803f`).
- Reflection descriptors prove native property offsets:
  - slot `0x1478ef400` name `SearchModeCharacterDataAsset` → packed offset `0x6800001` → `+0x680`;
  - slot `0x1478ef458` name `CameraRotationSpeedRate` → packed offset `0x6880001` → `+0x688`.

### 3.2 `BCS_SearchModeCharacter`

- `StaticClass` `0x144d05700`; ctor thunk `0x144d0df60` → ctor `0x144dc1f70`
  (size `0x14a`); vtable `0x14790b990`.
- Ctor defaults (`0x144dc1f70`):
  - `+0x688 = 1.0f` (`CameraRotationSpeedRate`)
  - `+0x69c = 1.0f` (speed multiplier)
  - `+0x698 = 0` (base `MaxWalkSpeed` snapshot)
  - `+0x6a0 = 0` (delegate handle)
  - `+0x6a8 = -1` (`0xffffffff`, cached percent)
  - `+0x678` default subobject `AbilitySystem` (`BCS_AbilitySystemComponent`, class `0x144cc5bd0`)
  - `+0x690` default subobject `SteamNativeBridge` (`SIB_SteamNativeInputBridge`, class `0x144c65720`)
- Reflection descriptors: `SearchModeCharacterDataAsset` at `+0x680`,
  `CameraRotationSpeedRate` at `+0x688`, `AbilitySystem` at `+0x678`,
  `SteamNativeBridge` at `+0x690`.

### 3.3 `BeginPlay` — vtable slot 111 = `0x144dc2150` (size `0x250`)

1. Calls super `0x1425ad550` at `0x144dc2171`.
2. `rbx = [rdi+0x680]` (DataAsset); if non-null:
   - FName `MoveSpeed` → PropertyBag get `0x1413d6260`; if valid (table lookup
     at `0x144dc21b4`) writes float `[rsp+0x40]` to
     `[CharacterMovement+0x288]` (`0x144dc21ba..0x144dc21cf`), where
     `CharacterMovement = [rdi+0x330]`.
   - FName `CameraRotationSpeedRate` → PropertyBag get; if valid writes float
     to `[rdi+0x688]` (`0x144dc2203..0x144dc2209`).
3. Unconditionally snapshots `[rdi+0x698] = [ [rdi+0x330] + 0x288 ]` (`0x144dc2211`).
4. `GetGameUserSettings()` = `0x144db7280` (`[0x1489a1348]`). If non-null:
   - builds 16-byte delegate `{fn=0x144dc2400, pad=0}`, calls
     `0x144d43090(rcx=&settings+0x1a8, rdx=&out, r8=character, r9=&delegate)`
     and stores returned handle at `[rdi+0x6a0]` (`0x144dc222e..0x144dc2269`).
5. Quantized percent (`0x144dc2270..0x144dc228b`):
   `ecx = settings ? 0x144db7d20(settings) : 100` (`0x64` fallback), then
   `[rdi+0x6a8] = ecx`.
6. Speed formula (`0x144dc229d..0x144dc22e4`, exact bytes verified in probe):
   - `xmm1 = [rdi+0x69c] * [rdi+0x698]` (float32)
   - `xmm0 = (float)percent * 0.01f` (`0x1469262c8`, float32)
   - `xmm1 = xmm1 * xmm0` → target `MaxWalkSpeed`
   - `xmm0 = [CharacterMovement+0x288] - xmm1`; `andps` abs mask `0x146926520`;
     `comiss xmm0, [0x14693de04]` (`1e-8f`); write `[cm+0x288] = target` only
     if `|current - target| > 1e-8f`.
7. Registers this actor on `BCS_SearchModeSubsystem` (`0x144d061c0`) via world
   subsystem lookup `0x142f072e0(rcx=&world+0x9e8, rdx=subsystem)` and actor
   list `0x141502df0(rcx=subsystem+0x60, rdx=&actor)` (`0x144dc22e7..0x144dc237e`).

Formula in float32 (multiplier is `1.0f` in original):
`MaxWalkSpeed = f32( f32(1.0f * MoveSpeed) * f32(float(percent) * 0.01f) )`.

### 3.4 Recalc — `0x144dc20c0` (size `0x83`)

Same steps 5–6 without asset load/callback registration: gets settings, calls
`0x144db7d20` (or `100`), writes `[rdi+0x6a8]`, recomputes
`target = 1.0f * [rdi+0x698] * (float(pct) * 0.01f)` and writes
`[CharacterMovement+0x288]` when delta `> 1e-8f`.

### 3.5 Delegate callback / EndPlay

- Callback `0x144dc2400` (size `0x42`): calls `GetGameUserSettings` (returns null → return);
  `eax = 0x144db7d20(settings)`; compares to `[rdi+0x6a8]`; if different
  tail-jumps to `0x144dc20c0` (Recalc).
- EndPlay — vtable slot 112 = `0x144dc23a0` (size `0x55`): if `[rdi+0x6a0] != 0`
  and `GetGameUserSettings()` non-null, calls `0x141176cc0(settings+0x1a8, handle)`,
  clears `[rdi+0x6a0]`, and tail-jumps to `0x142ba1780` (EndPlay-like with
  reason in `edx`).

### 3.6 `BCS_GameUserSettings` + developer settings + quantizer

- `BCS_GameUserSettings::StaticClass` `0x144d09080`; ctor `0x144d0e3f0`
  (size `0xe0`): `[+0x1e0]=80` (`SearchFieldOfView`), `[+0x1e4]=100`
  (`SearchMoveSpeedPercent`); reflection descriptors confirm both offsets.
- `GetGameUserSettings` `0x144db7280` (size `0x4f`): global `[0x1489a1348]`
  (BSS, runtime only) with class check against `0x144d09080`.
- `BCS_DeveloperSettings_UserSettings` `StaticClass` `0x144cec630`; ctor
  `0x144db1f30` sets:
  - `+0x114 = 50` (`MinSearchMoveSpeedPercent`)
  - `+0x118 = 130` (`MaxSearchMoveSpeedPercent`)
  - `+0x11c = 10` (`SearchMoveSpeedPercentInterval`)
  - `+0x120 = 100` (`DefaultSearchMoveSpeedPercent`)
- Quantizer `0x144db7d20` (size `0xd5`):
  ```
  I = max(1, interval)
  steps = max(1, trunc((max - min) / I))
  upper = min + steps * I
  c = clamp(q, min, upper)
  d = c - min
  x = 2.0 * (double)d / (double)I + 0.5      // double 0.5 @0x146926380
  n = cvtsd2si(x)                             // round-half-even
  step = n >> 1                               // sar
  if (step * I + min >= upper) step = steps   // cap
  return min + step * I
  ```
  For non-negative `d` this equals `min + min(steps, floor((2d + I)/(2I))) * I`
  (nearest step; exact half-step ties round up).
- Setter `0x144db8d30` (size `0xe6`): stores `[this+0x1e4] = edx`, then applies
  the same clamp/quantize and writes the result back to `[this+0x1e4]`.
  Direct callsites: `0x144d294be`, `0x144e95b8d`. Direct quantizer callsites:
  `0x144d20c7e`, `0x144dc20d6` (Recalc), `0x144dc227d` (BeginPlay),
  `0x144dc2421` (callback), `0x144e979e9`.

## 4. `BP_Player_Search` consumer facts (cooked JSON + agent-2 K2)

From `BP_Player_Search.uasset.json` (extracted to temp, not committed):

- CDO `Default__BP_Player_Search_C`: `SearchModeCharacterDataAsset` =
  `Data_PlayerSearch.Data_PlayerSearch`; `Is Won = true`; `Search Mode UI Class`
  = `WB_SearchMode.WB_SearchMode_C`.
- `CharMoveComp` (`CharacterMovementComponent`): `MaxWalkSpeed=105.0`,
  `MaxWalkSpeedCrouched=105.0`, `bApplyGravityWhileJumping=false`,
  `bUseControllerDesiredRotation=true`.
- `CollisionCylinder` (`CapsuleComponent`): `CapsuleHalfHeight=90.0`.
- `GameplayCamera_GEN_VARIABLE` (`GameplayCameraComponent`):
  `RelativeLocation = {X:0, Y:0, Z:65.0}`; `CameraReference` points at
  `/Game/Bacchus/Gameplay/Camera/CA_PlayerCamera.CA_PlayerCamera`.
- `EnhancedInputActionDelegateBinding`: 3 bindings —
  `IA_Interact` (`Started`), `IA_Move` (`Triggered`), `IA_Look` (`Triggered`).
- Agent-2 K2 graph (`reports/helpers/p06-agent-2.md`): `IA_Look` reads
  `CameraRotationSpeedRate` (`actor+0x688`) as yaw/pitch multiplier; `IA_Move`
  has no `MoveSpeed` or `CharacterMovement` reference. The real search walk
  speed therefore comes solely from the native `BeginPlay`/`Recalc` formula,
  not from Blueprint input code.

## 5. Deterministic vectors

Quantizer with defaults (min=50, max=130, interval=10), selected vectors:

| input | -100 | 0 | 49 | 50 | 54 | 55 | 64 | 65 | 74 | 75 | 94 | 95 | 104 | 105 | 114 | 115 | 124 | 125 | 130 | 131 | 999 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| output | 50 | 50 | 50 | 50 | 50 | 60 | 60 | 70 | 70 | 80 | 90 | 100 | 100 | 110 | 110 | 120 | 120 | 130 | 130 | 130 | 130 |

Alternate dev config (min=0, max=100, interval=25):
`-5→0, 0→0, 12→0, 13→25, 37→25, 50→50, 62→50, 63→75, 87→75, 88→100, 100→100, 150→100`.
Interval `0` or negative is treated as `1` (`I=max(1,interval)`), giving identity
for in-range integers with min=50/max=130.

`MaxWalkSpeed` at multiplier `1.0f` (float32 hex in parentheses):

| base \ pct | 50 | 60 | 70 | 80 | 90 | 100 | 110 | 120 | 130 |
|---|---|---|---|---|---|---|---|---|---|
| 280.0 (Data_PlayerSearch) | 140 (`430c0000`) | 167.999985 (`4327ffff`) | 196 (`43440000`) | 223.999985 (`435fffff`) | 252 (`437c0000`) | 280 (`438c0000`) | 308 (`439a0000`) | 335.999969 (`43a7ffff`) | 364 (`43b60000`) |
| 150.0 (class default) | 75 (`42960000`) | 89.9999924 (`42b3ffff`) | 105 (`42d20000`) | 119.999992 (`42efffff`) | 135 (`43070000`) | 150 (`43160000`) | 165 (`43250000`) | 179.999985 (`4333ffff`) | 195 (`43430000`) |
| 105.0 (BP CDO before BeginPlay) | 52.5 (`42520000`) | 62.9999962 (`427bffff`) | 73.5 (`42930000`) | 83.9999924 (`42a7ffff`) | 94.5 (`42bd0000`) | 105 (`42d20000`) | 115.5 (`42e70000`) | 125.999992 (`42fbffff`) | 136.5 (`43088000`) |

The non-integer results show the original float32 multiply chain
(`(pct * 0.01f)` first), not double math.

## 6. Independent U14 byte cross-check

- `0x144480680`: bytes `32 c0 c3 cc` = `xor al, al; ret; int3` from byte 0 (and
  followed by `0xCC` padding) → always returns false.
- `0x144d90f80`: bytes `e9 fb f6 6e ff` = `jmp 0x144480680` (rel32
  `0xff6ef6fb`), followed by `0xCC` padding → the DemoBuild predicate resolves
  to constant false in this shipping executable.

`T_SRS_G_NoGradient` asset-level semantics are owned by agent-23/agent-13; this
helper only confirms the DemoBuild predicate above.

## 7. Reproduction

```powershell
python repo\tools\rev\p06_agent55_probe.py --check
python repo\tools\rev\p06_agent55_probe.py --check `
  --raw-package <raw Data_PlayerSearch.uasset> `
  --data-json <Data_PlayerSearch.uasset.json> `
  --bp-json <BP_Player_Search.uasset.json>
python repo\tools\rev\p06_agent55_probe.py --print-vectors
python -m unittest discover -s repo\tests\rev -p "test_p06_agent55_u13.py" -v
```

Expected: `OVERALL: PASS` (exe sha256, 10 function SHA-256 ranges, 12 entry
points, vtable 111/112, 8 UTF-16 strings, 10 reflection slots, 4 float + 1 double
constants, 6 formula/callback windows, 8 init patterns, 7 direct call sites;
manifest always checkable from the repo; raw package/JSON checks when those
local files are provided) and `Ran 8 tests ... OK`.

## 8. Confidence / open items

- **Confirmed (byte-verified, rerunnable):** every address, offset, constant,
  formula, quantizer vector and BP field above.
- **Confirmed from agent-2 K2 (not re-decompiled here):** `IA_Look` Yaw/Pitch
  expressions using `CameraRotationSpeedRate`; `IA_Move` has no speed logic.
- **Hypothesis / naming only:** the property/event name of the delegate at
  `GameUserSettings+0x1a8` is not symbol-resolved in the stripped exe; the
  registration/callback/removal behavior is proven from instructions.
- **Blockers:** none for U13. No console hardware run was performed; all claims
  are host-side static/asset evidence.

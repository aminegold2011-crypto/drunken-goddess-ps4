# p06 helper agent-55 — U13 Data_PlayerSearch decode + native consumer proof

## Summary

Resolved **U13** end-to-end on branch `agent-55/help-p06`: `Data_PlayerSearch`
is a `BCS_SearchModeCharacterDataAsset` whose `InstancedPropertyBag` holds
`MoveSpeed = 280.0f` and `CameraRotationSpeedRate = 1.5f`; the native consumer
`BCS_SearchModeCharacter` (vtable slot 111 `0x144dc2150`) writes `MoveSpeed` to
`CharacterMovement(+0x330)->MaxWalkSpeed(+0x288)`, snapshots it at actor
`+0x698`, and writes `CameraRotationSpeedRate` to actor `+0x688` (read by
`BP_Player_Search` `IA_Look`, agent-2 K2). Final `MaxWalkSpeed` is
`1.0f * base * (Quantize(GameUserSettings.SearchMoveSpeedPercent) * 0.01f)`
with the quantizer clamping/rounding to the shipping developer range
`50..130` step `10` (nearest step, half-step ties up).

The g03 prototype line for U13 mixed three different things; recovered sources:
"max walk 105" is the `CharMoveComp` CDO value before `BeginPlay` applies
`Data_PlayerSearch`; "camera Z 65" is `BP_Player_Search`
`GameplayCamera_GEN_VARIABLE` `RelativeLocation = (0, 0, 65)`, **not** a
`Data_PlayerSearch` field; `Data_PlayerSearch` itself carries `MoveSpeed 280.0`
and `CameraRotationSpeedRate 1.5`.

Also performed an independent byte-level U14 cross-check of the DemoBuild
predicate (`0x144480680 = 32 c0 c3 cc`; `0x144d90f80 = e9 fb f6 6e ff` jmp).

## Findings

All VAs use image base `0x140000000`. Shipping exe:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size `151,393,064`, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

**Confirmed — asset decode**

- Raw `Data_PlayerSearch.uasset` (extracted independently with CUE4Parse via
  VFS key `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Search/Player/Data_PlayerSearch.uasset`):
  502 bytes, SHA-256
  `ff275bf960173879b232c58ffa893a9a8c462cb43449885429619b7e0b4861eb`,
  matching the committed manifest entry (`analysis/extraction/manifest.part-001.jsonl`,
  BLAKE3-160 `b14cd4d362d0a3e1ede10b3fbcc27c5e8a3c1f1ec3de48ed6b34d63097d25357`).
- Package header `00 00 00 00 78 01 00 00`; 10-byte payload at raw offset
  `0x1e4`: `00 05 00 00 8c 43 00 00 c0 3f`; `280.0f` (`0x438c0000`) at
  `0x1e6`, `1.5f` (`0x3fc00000`) at `0x1ea`; package tail
  `... 0a 00 00 00 | 00 05 00 00 8c 43 00 00 c0 3f | 00 00 00 00 c1 83 2a 9e`.
- Cooked JSON export (`CookedJsonExport`): `cooked_class =
  BCS_SearchModeCharacterDataAsset`, root `Data_PlayerSearch`, property
  `PropertyBag` (`InstancedPropertyBag`), `SerialSize = 10`, descriptors in
  order:
  1. `MoveSpeed`, `ValueType=Float`, `PropertyFlags=Edit`,
     `ID={A:968267513,B:1173918594,C:773116080,D:3586413942}`
  2. `CameraRotationSpeedRate`, `ValueType=Float`, `PropertyFlags=Edit`,
     `ID={A:2657351939,B:1221003982,C:1335037374,D:1191538278}`
- Descriptor-to-offset mapping is proven natively: reflection slots give
  `SearchModeCharacterDataAsset -> +0x680` (slot `0x1478ef400`, packed
  `0x6800001`), `CameraRotationSpeedRate -> +0x688` (slot `0x1478ef458`, packed
  `0x6880001`); the native ctor `0x144dc2450` adds the two Float props with
  defaults `150.0f` (`0x146a1f590`) then `1.0f` (`0x146926338`); `BeginPlay`
  reads the same two names and stores `MoveSpeed` into `MaxWalkSpeed` and
  `CameraRotationSpeedRate` into `+0x688`. Therefore asset values are
  `MoveSpeed=280.0f`, `CameraRotationSpeedRate=1.5f`.

**Confirmed — exe consumer chain**

- `BCS_SearchModeCharacter`: `StaticClass 0x144d05700`, ctor thunk `0x144d0df60`
  → ctor `0x144dc1f70` (size `0x14a`, SHA-256 `f251374c...df361`), vtable
  `0x14790b990`. Ctor defaults: `+0x688=1.0f`, `+0x69c=1.0f`, `+0x698=0`,
  `+0x6a0=0`, `+0x6a8=-1`; default subobjects `AbilitySystem` (`BCS_AbilitySystemComponent`,
  class `0x144cc5bd0`) at `+0x678` and `SteamNativeBridge`
  (`SIB_SteamNativeInputBridge`, class `0x144c65720`) at `+0x690`.
- Slot 111 = `0x144dc2150` (size `0x250`, SHA-256 `ff7d4c12...8da8b`), slot 112
  = `0x144dc23a0` (size `0x55`).
- `0x144dc2150` (BeginPlay-like):
  1. super `0x1425ad550`;
  2. DataAsset `[+0x680]` non-null → PropertyBag get `MoveSpeed` → valid →
     `[cm+0x288] = value` (`cm = [rdi+0x330]`); PropertyBag get
     `CameraRotationSpeedRate` → valid → `[rdi+0x688] = value`;
  3. `[rdi+0x698] = [cm+0x288]` (base snapshot);
  4. if `GetGameUserSettings()` (`0x144db7280`, global `[0x1489a1348]`)
     non-null: register delegate via `0x144d43090(rcx=&settings+0x1a8,
     rdx=&out, r8=character, r9=&{0x144dc2400,0})`, store handle at `[rdi+0x6a0]`;
  5. `percent = settings ? 0x144db7d20(settings) : 100`; `[rdi+0x6a8] = percent`;
  6. speed formula at `0x144dc229d`:
     `xmm1 = [rdi+0x69c] * [rdi+0x698]`; `xmm0 = float(percent) * 0.01f`
     (`0x1469262c8`); `xmm1 *= xmm0`; write `[cm+0x288] = xmm1` only if
     `|[cm+0x288] - xmm1| > 1e-8f` (`0x14693de04`; abs mask `0x146926520`);
  7. register actor on `BCS_SearchModeSubsystem` (`0x144d061c0`) via
     `0x142f072e0(&world+0x9e8, subsystem)` and list insert
     `0x141502df0(rcx=subsystem+0x60, rdx=&actor)`.
- `Recalc 0x144dc20c0` (size `0x83`, SHA-256 `e80e9323...6d4accb`) repeats
  steps 5–6 with no asset load; `OnSettingsChanged 0x144dc2400` (size `0x42`)
  calls `0x144db7d20(settings)`, compares to `[rdi+0x6a8]`, and tail-jumps to
  Recalc on mismatch; `EndPlay 0x144dc23a0` removes handle `[rdi+0x6a0]` via
  `0x141176cc0(settings+0x1a8, handle)`, zeroes it, and tail-jumps `0x142ba1780`.
- `BCS_GameUserSettings` (`StaticClass 0x144d09080`, ctor `0x144d0e3f0`):
  `SearchFieldOfView +0x1e0 = 80`, `SearchMoveSpeedPercent +0x1e4 = 100`
  (reflection slots `0x1478d14e0`/`0x1478d1580`).
- `BCS_DeveloperSettings_UserSettings` (`StaticClass 0x144cec630`, ctor
  `0x144db1f30`): `+0x114 Min=50`, `+0x118 Max=130`, `+0x11c Interval=10`,
  `+0x120 Default=100` (reflection slots confirm all four offsets).
- Quantizer `0x144db7d20` (size `0xd5`, SHA-256 `eab98d9c...87902a`) and
  setter `0x144db8d30` (size `0xe6`, SHA-256 `e57117d5...7d124`):
  `I=max(1,interval)`, `steps=max(1,trunc((max-min)/I))`, `upper=min+steps*I`,
  `c=clamp(q,min,upper)`, `x=2*(c-min)/I+0.5` (double 0.5 at `0x146926380`),
  `n=cvtsd2si(x)` (round-half-even), `step=n>>1`, cap `step` at `steps`, result
  `min+step*I`, written back to `[this+0x1e4]` by the setter. Direct call sites
  verified: quantizer from `0x144d20c7e`, `0x144dc20d6`, `0x144dc227d`,
  `0x144dc2421`, `0x144e979e9`; setter from `0x144d294be`, `0x144e95b8d`.
- Effective quantizer: nearest multiple of 10 in `[50,130]`; half-step ties
  round up (e.g. `55→60`, `105→110`, `125→130`); out-of-range inputs clamp
  (`-100→50`, `999→130`).

**Confirmed — `BP_Player_Search` data**

- CDO `Default__BP_Player_Search_C`: `SearchModeCharacterDataAsset =
  Data_PlayerSearch.Data_PlayerSearch`; `Is Won = true`; `Search Mode UI Class =
  WB_SearchMode.WB_SearchMode_C`.
- `CharMoveComp`: `MaxWalkSpeed=105.0`, `MaxWalkSpeedCrouched=105.0`,
  `bApplyGravityWhileJumping=false`, `bUseControllerDesiredRotation=true`;
  `CollisionCylinder.CapsuleHalfHeight=90.0`.
- `GameplayCamera_GEN_VARIABLE` (`GameplayCameraComponent`):
  `RelativeLocation={X:0,Y:0,Z:65.0}`, `CameraReference =
  CA_PlayerCamera`.
- `EnhancedInputActionDelegateBinding`: 3 bindings — `IA_Interact` (`Started`),
  `IA_Move` (`Triggered`), `IA_Look` (`Triggered`).
- Agent-2 K2 (`reports/helpers/p06-agent-2.md`): `IA_Look` applies
  `AddControllerYawInput(CameraRotationSpeedRate * X)` /
  `AddControllerPitchInput(-Y * CameraRotationSpeedRate)`; `IA_Move` has no
  `MoveSpeed`/`CharacterMovement` reference.

**Confirmed — vectors (float32)**

`MaxWalkSpeed = base * float32(pct * 0.01f)` at multiplier `1.0f`:

- base `280.0` (asset): pct `50,60,70,80,90,100,110,120,130` →
  `140 (430c0000)`, `167.999985 (4327ffff)`, `196 (43440000)`,
  `223.999985 (435fffff)`, `252 (437c0000)`, `280 (438c0000)`,
  `308 (439a0000)`, `335.999969 (43a7ffff)`, `364 (43b60000)`.
- base `150.0` (class default): `75 (42960000)`, `89.9999924 (42b3ffff)`,
  `105 (42d20000)`, `119.999992 (42efffff)`, `135 (43070000)`,
  `150 (43160000)`, `165 (43250000)`, `179.999985 (4333ffff)`,
  `195 (43430000)`.
- base `105.0` (BP CDO): `52.5 (42520000)`, `62.9999962 (427bffff)`,
  `73.5 (42930000)`, `83.9999924 (42a7ffff)`, `94.5 (42bd0000)`,
  `105 (42d20000)`, `115.5 (42e70000)`, `125.999992 (42fbffff)`,
  `136.5 (43088000)`.

**Confirmed — independent U14 byte check**

- `0x144480680` first bytes `32 c0 c3 cc` (`xor al, al; ret; int3` + padding)
  → always returns false.
- `0x144d90f80` first bytes `e9 fb f6 6e ff` → `jmp 0x144480680` (then `0xCC`
  padding). Matches agent-13/agent-50 correction to the p41 prose
  (`32 C0 C3 CC`, not `33 C0 C3`).

**Hypotheses / limits**

- Delegate property/event name at `GameUserSettings+0x1a8` is not
  symbol-resolved in the stripped exe; registration/callback/removal semantics
  are proven from instructions.
- `T_SRS_G_NoGradient` asset semantics are owned by agent-23/agent-13; only the
  DemoBuild predicate bytes were independently checked here.
- Static/asset evidence only; no PS4/Orbis hardware run was performed.

## Changes

New files only (all helper-scoped):

- `tools/rev/p06_agent55_probe.py` — stdlib-only deterministic probe:
  `--check` verifies exe size/SHA-256, 10 full-function SHA-256 ranges, 12
  entry-point/prefix anchors, vtable slots 111/112, 8 UTF-16 class/FName
  strings, 10 reflection property descriptor slots/offsets, constants, 6 exact
  formula/callback code windows, 8 ctor init patterns, 7 direct call sites;
  optional `--raw-package`, `--data-json`, `--bp-json` checks; manifest entry
  check from the repo. `--emit-evidence PATH` and `--print-vectors` included.
- `analysis/rev/p06_agent55_u13.json` (34,763 bytes) — generated evidence
  manifest (`dgps4.p06.agent55.u13/1`) with checks, addresses, hashes, BP/data
  extraction summaries and vectors.
- `tests/rev/test_p06_agent55_u13.py` — 8 unittest/pytest-compatible tests:
  quantizer default vectors, alt-config vectors, interval clamp, half-step
  ties, three walk-speed tables (exact float32 + hex), evidence consistency,
  live exe anchors (skipped only if original exe absent).
- `docs/rev/p06_agent55_u13_notes.md` — technical dossier of the U13 proof and
  vectors for the owner's `search_rules_recovered` deliverable.
- `reports/helpers/p06-agent-55.md` — this report.

No original game assets, binaries, extracted JSON blobs, secrets or peer files
were committed or modified.

## Verification

Commands and observed results (run from `C:\dgps4-a55`):

1. Full probe with optional local artifacts:
   `python repo\tools\rev\p06_agent55_probe.py --check --raw-package
   C:\Users\RDP\AppData\Local\Temp\opencode\p06a55\rawdump\Data_PlayerSearch.uasset
   --data-json C:\dgps4-cache\extracted\p06a55_json\Bacchus\Gameplay\Search\Player\Data_PlayerSearch.uasset.json
   --bp-json C:\dgps4-cache\extracted\p06a55_bp\Bacchus\Gameplay\Search\Player\BP_Player_Search.uasset.json
   --emit-evidence repo\analysis\rev\p06_agent55_u13.json`
   → every group `PASS` (`10/10` function ranges, `12/12` entry points,
   `2/2` vtable, `8/8` strings, `10/10` reflection slots, `4/4` float + `1/1`
   double constants, `6/6` code windows, `8/8` init patterns, `7/7` direct call
   sites, manifest, raw package, data JSON, BP JSON) and `OVERALL: PASS`.
2. Repo-only probe:
   `python repo\tools\rev\p06_agent55_probe.py --check`
   → exe + manifest checks PASS, optional raw/JSON checks `[SKIP] not provided`,
   `OVERALL: PASS`.
3. Vectors:
   `python repo\tools\rev\p06_agent55_probe.py --print-vectors`
   → matches the vector tables above (e.g. `100->100`, `55->60`, `125->130`;
   `280 @ 60 -> 167.999985 0x4327ffff`).
4. Tests:
   `python -m unittest discover -s repo\tests\rev -p "test_p06_agent55_u13.py" -v`
   → `Ran 8 tests in 0.118s` / `OK` (pytest is not installed on a55; tests are
   unittest-discoverable and pytest-compatible).

Re-run recipe for any VM with the original cache: `python bin\ps4-fetch.py ensure`
then command 2 and 4. Raw/JSON optional artifacts can be regenerated via
CUE4Parse/`CookedJsonExport` (`tools/ue5/cooked_json_export`); their hashes are
recorded in the evidence JSON and manifest.

## Handoff / Next steps

- **Agent-1 (owner p06):** fold U13 into `search_rules_recovered.*` using
  `docs/rev/p06_agent55_u13_notes.md` §1–§5 and
  `analysis/rev/p06_agent55_u13.json`; `Data_PlayerSearch` values and consumer
  formulas are confirmed, no blocker. `docs/gameplay/search_mode.md`/README
  lines that still say `Data_PlayerSearch` root decode fails can now cite the
  PropertyBag decode (`MoveSpeed 280.0`, `CameraRotationSpeedRate 1.5`) and the
  native `MaxWalkSpeed` formula. This helper did not edit those owner files.
- **p45/settings owner:** `SearchMoveSpeedPercent` is `+0x1e4` (ctor default
  100, setter `0x144db8d30` clamps/quantizes through
  `BCS_DeveloperSettings_UserSettings` `+0x114/+0x118/+0x11c/+0x120`); the
  quantizer is shared with any load/save profile probe.
- **Open probes if desired:** symbol name of the `GameUserSettings+0x1a8`
  delegate event; behavior with non-default developer ranges; console runtime
  confirmation (not claimed).
- Branch `agent-55/help-p06` delivered via `bin\ps4-git.py deliver 55 p06 ...`;
  helper report finalized for `helper-done`.

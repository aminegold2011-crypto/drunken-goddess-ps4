# p45 — Save, profile and settings serialization dossier

Task: `p45` (agent-54). Scope: `BCS_GameUserSettings` + `UGameUserSettings` settings/profile serialization in `GameUserSettings.ini`, the GVAS container, `BCS_PlayerProgressSubsystem` / `BCS_SaveGame` orchestration cross-checks, and `MySaveModule` `.sav` paths/migration.

Machine-readable companion: `analysis/rev/save_functions.json` (`dgps4.p45.save_functions.v1`).
Deterministic verifier and vectors: `tools/rev/p45_save_probe.py`, `tests/rev/p45_vectors/`.

## 1. Source binary and verification summary

All addresses below are virtual addresses (VA) in the original Windows shipping build:

- File: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- Size: `151393064` bytes
- SHA-256: `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- Image base: `0x140000000`, PE32+ x86-64

Last local verification (Python 3.12.10, stdlib-only probe):

```text
python tools/rev/p45_save_probe.py write-vectors --vectors tests/rev/p45_vectors --real-ini <real capture>
wrote 20 vectors (10 ini, 10 gvas; 33588 bytes) + manifest.json -> tests/rev/p45_vectors

python tools/rev/p45_save_probe.py check --vectors tests/rev/p45_vectors --exe <original exe>
p45 check: PASS (480 checks, 0 failures)
  vectors: 20 files, 33588 bytes (ini=10, gvas=10)
  real INI: 1932 B sha256 f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7 | 72 lines all CRLF | 4 sections | BCS section 49 keys = 16 BCS + 33 inherited | Version=5 line 46 | typed OK
  edit INI: 1933 B sha256 e85a2b64b8362d898ac254be26986a1266500c2407df19dd64e6259803e2cedf | changed lines [17, 18, 24] | matches p12+p73
  default GVAS: 1763 B sha256 f447f99c8a5871bb38bd039d4cbe1739dd5390f5cfc137536fefaa62086a5fb2 | 83 custom versions | round-trip OK | matches p12 pinned vector
exe anchors: PASS (size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082; code=99 strings=34 vtable_slots=14)

python -m py_compile tools/rev/p45_save_probe.py
# exit 0
```

The probe checks 99 raw code-byte anchors, 34 string anchors and 14 vtable slots directly against the PE image; no external Python packages are needed.

Independent 2026-12-30 live reproduction (fresh `%LOCALAPPDATA%\PUKEY_GODDESS_SHOT_TRICK`, shipping exe launched with the same `-nullrhi -nosound -windowed -ResX=640 -ResY=360 -unattended` flags, stopped after 16 s):

```text
GameUserSettings.ini: 1932 B sha256 f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7 (exact match)
UINavigation.ini:     9060 B sha256 1ebb2aef795b99213497c0bf13880278651fdb5cf1a7bfc27205bd336dd1660d
Engine.ini:           not written under Saved/Config
```

Folded engine-layer helper probe (`origin/agent-34/help-p45` @ `c25c681`, cherry-picked at `85cf7cd`):

```text
python tools/rev/p45_agent34_probe.py --check --ini tests/rev/p45_agent34_vectors/GameUserSettings.capture.ini
p45_agent34_probe: exe_sha256=9c657b78... size=151393064 anchors=34 thunk_table=92 functions=14 checks=217/217 status=pass
capture: raw_bytes=1860 raw_sha256=cbb62c6e... canonical_bytes=1932 canonical_sha256=f438d2f3...

python -m unittest tests.rev.test_p45_agent34_engine_settings -v
Ran 11 tests ... OK
```

Cooked config extraction used to close the Engine.ini class-name gap:

```text
python tools/extract_pak_oodle.py --out <temp dir>
DefaultEngine.ini: 31594 bytes sha256=ac22925ab4df4e7d8af1da520c006d22429ddb55fe28f8a6248a4077972c98f8 entry=0x106a4
line 79: GameUserSettingsClassName = /Script/Bacchus.BCS_GameUserSettings
```

## 2. `GameUserSettings.ini` format and real runtime capture

### 2.1 Real capture (confirmed)

Shipping runtime capture (`-nullrhi -nosound -windowed -ResX=640 -ResY=360 -unattended`):

- Committed vector: `tests/rev/p45_vectors/ini/real_GameUserSettings_640x360.ini`
- Size: `1932` bytes; SHA-256 `f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7`
- UTF-8 without BOM; CRLF only (72 CRLF lines, 0 bare LF, 0 bare CR); 72 logical lines.
- First line: `;METADATA=(Diff=true, UseCommands=true)`.

Section order and key counts:

| Section | Keys | Contents |
|---|---:|---|
| `ScalabilityGroups` | 12 | `sg.*` quality groups |
| `/Script/Bacchus.BCS_GameUserSettings` | 49 | lines 17–32 = 16 BCS keys; lines 33–65 = 33 inherited `UGameUserSettings` keys (including `Version=5` at line 46) |
| `/Script/Engine.GameUserSettings` | 1 | `bUseDesiredScreenHeight=False` |
| `/Script/Bacchus.BCS_UserSettingsSubsystem` | 1 | `LastWindowTitle=Drunken Goddess Reflux` |

The 16 BCS keys, in original writer order:

| Line | Key | Observed value |
|---:|---|---|
| 17 | `TextSpeedType` | `EBCS_TextSpeedType_Normal` |
| 18 | `SoundVolumeMaster` | `100` |
| 19 | `SoundVolumeBGM` | `100` |
| 20 | `SoundVolumeSE` | `100` |
| 21 | `SoundVolumeVoice` | `100` |
| 22 | `LookSensitivityMouse` | `3` |
| 23 | `LookSensitivityGamepad` | `3` |
| 24 | `bSpecialScreenEffect` | `True` |
| 25 | `SearchFieldOfView` | `80` |
| 26 | `SearchMoveSpeedPercent` | `100` |
| 27 | `bInvertLookYMouse` | `False` |
| 28 | `bInvertLookYGamepad` | `False` |
| 29 | `MoveKeyPreset` | `WASD` |
| 30 | `BorderlessRenderResolution` | `(X=0,Y=0)` |
| 31 | `bBacchusDefaultsApplied` | `True` |
| 32 | `bMoveKeyPresetInitialized` | `True` |

The 33 inherited engine keys follow in this exact order: `bUseVSync`, `bUseDynamicResolution`, `ResolutionSizeX`, `ResolutionSizeY`, `LastUserConfirmedResolutionSizeX`, `LastUserConfirmedResolutionSizeY`, `FullscreenMode`, `LastConfirmedFullscreenMode`, `PreferredFullscreenMode`, `DisplayID`, `DisplayIndex`, `LastUserConfirmedDisplayID`, `LastUserConfirmedDisplayIndex`, `Version`, `AudioQualityLevel`, `LastConfirmedAudioQualityLevel`, `FrameRateLimit`, `DynamicResolutionFrameTarget`, `DesiredScreenWidth`, `DesiredScreenHeight`, `LastUserConfirmedDesiredScreenWidth`, `LastUserConfirmedDesiredScreenHeight`, `LastRecommendedScreenWidth`, `LastRecommendedScreenHeight`, `LastCPUBenchmarkResult`, `LastGPUBenchmarkResult`, `LastGPUBenchmarkMultiplier`, `bUseHDRDisplayOutput`, `bUseHDRDisplayCalibration`, `HDRDisplayOutputNits`, `HDRPaperWhiteNits`, `HDRUILuminanceNits`, `bIsHDRUILuminanceSeparate`.

The 1280x720/no-resolution capture differs from 640x360 only at lines 35–38 (`ResolutionSizeX/Y` and `LastUserConfirmedResolutionSizeX/Y`: 640/360 -> 853/640); `DesiredScreenWidth/Height` remain 1280/720. `UINavigation.ini` (5 lines, 1 section, 2 keys) is outside p45 settings semantics and was round-tripped by p12/p73.

`DialogueTextSpeedScale` (ctor default `1.0f`, `+0x1fc`) and `bDialogueIgnoreUserTextSpeed` (ctor default false, `+0x200`) are **not** in `GameUserSettings.ini`; they are GVAS-only/non-`CPF_Config` properties.

### 2.2 `Version=5` gate (confirmed)

`Version=5` is an engine settings-schema gate inside the inherited key block, distinct from GVAS `FileVersion=3` and `SaveDataVersion=19`.

- Static engine-bootstrap helper `0x142895750` reads `Version` through config helper `0x141285720` (call at `0x142895834`).
- At `0x142895841`: `83 7c 24 54 05 0f 85 ...` = `cmp dword [rsp+0x54], 5; jne skip`. Only `Version == 5` proceeds to display-setting reads (`bUseDesktopResolution`, `FullscreenMode`, `ResolutionSizeX/Y`, `DisplayID`, `DisplayIndex`, `bUseHDRDisplayOutput`) and applies them via `0x14283dca0` / `0x143058c60` / `0x1430570b0` and GEngine vtable `+0x78`/`+0xe0`.
- The probe's `version_newer_6.ini` and `version_missing.ini` vectors model this explicitly: values still parse, but the version gate is `skip` (`schema_status` `newer` / `missing`).
- The section read by the bootstrap is resolved dynamically: it reads `[/Script/Engine.Engine] GameUserSettingsClassName` from the Engine config file, defaults to `/Script/Engine.GameUserSettings`, and then reads `Version` and the remaining keys from the GameUserSettings config file under that resolved class section. Cooked `Config/DefaultEngine.ini` line 79 sets `GameUserSettingsClassName = /Script/Bacchus.BCS_GameUserSettings` (`pak` entry `0x106a4`, 31594 B, SHA-256 `ac22925ab4df4e7d8af1da520c006d22429ddb55fe28f8a6248a4077972c98f8`), which is why the live capture stores `Version=5` inside `[/Script/Bacchus.BCS_GameUserSettings]`. See section 2.8.

### 2.3 Config globals, path and base `UGameUserSettings` (confirmed/partial)

- Config globals init `0x141289590`: `lea` wide `GameUserSettings` at `0x141289923`; stores FString data pointer into `0x148842fd0` (length/flags at `0x148842fd8`/`0x148842fdc`). The same init sets the Engine config name global `0x148842f10` from `Engine` (`0x146956128`) at `0x141289797..0x1412897cb`. These are BSS runtime-initialized, not file initial bytes.
- Full path composition (confirmed in section 2.8): `<base>Saved[_<sanitized -saveddirsuffix>]/Config/Windows/GameUserSettings.ini`.
- Base path/flush helpers: `0x1411947c0` (saved base dir), `0x1412c9030` (AppendBaseDir), `0x141457c90` (config load), `0x14145e770` (config flush), `0x141287620` / `0x141285720` / `0x141284ab0` (config string/int/bool-like accessors).
- `UGameUserSettings` vtable `0x146f10d60`, size `0x1a8`, ctor `0x142869ff0`.
- `LoadSettings` `0x142890ae0` (vtable `+0x2e0`): calls config load `0x141457c90` at `0x142890cad`; reads `r.FullScreenMode` (`0x14692e7d8`) at `0x142890d22`; path pieces include `Windows`, `/`, `GGameUserSettingsIni`, `.ini` (`0x146955e74`).
- `SaveSettings` `0x14289afd0` (vtable `+0x2e8`): calls config flush `0x14145e770` at `0x14289b090` with flag `0x4000`; AppendBaseDir `0x1412c9030` at `0x14289b0f4`; writes `WindowPositions`.
- `SetToDefaults` `0x14289c640` (vtable `+0x318`): resolved defaults from global `0x14891f288` into `+0x88/+0x8c` and `+0x90/+0x94`; `+0x98=-1`; desired screen `+0x104/+0x10c=1280/720` copied to `+0x110/+0x114`; `+0x120/+0x124=-1.0f`; `+0x118/+0x11c=-1.0f`; `+0x148=1.0f`; `+0x150=1000`; `+0x154/+0x158=203.0f`; clears `+0x29`, `+0x14c`, `+0x15c`; invokes vtable `+0x320`/`+0x340`/`+0x350`.
- `ValidateSettings` `0x1428a1f90` (vtable `+0x2d8`): calls `[+0x348]` (`0x14288e8a0`), `LoadSettings(1)`, `[+0x348]` again, `SetToDefaults` if needed, `0x141304350("GameUserSettings")` plus `0x141280120`/`0x14127d890`, reload, bounds/display reset `0x14289bd50`, copies confirmed fields, calls `0x1428832a0`, fills defaults, tail-jumps `[+0x350]` (`0x1428a1d50`).
- Base settings native wrappers: `0x1425d71c0` LoadSettings (dispatch `0x1425d7235`, `ff 90 e0 02 00 00`), `0x1425d7250` SaveSettings (`0x1425d7268`, `ff a0 e8 02 00 00`), `0x1425de050` SetToDefaults (`0x1425de068`, `ff a0 18 03 00 00`), `0x14263d370` ValidateSettings (`0x14263d388`, `ff a0 d8 02 00 00`). `UGameUserSettings` native table `0x146f110c0` has 92 entries (e.g. `GetGameUserSettings 0x1428a9990`, `ApplySettings 0x1428a38a0`, `ConfirmVideoMode 0x142640390`, `GetDefaultResolution 0x1428a9440`).

### 2.4 `BCS_GameUserSettings` class, defaults and validation (confirmed)

Reflection: package `/Script/Bacchus` (`0x1478458c0`); class name wide `BCS_GameUserSettings` at `0x1479067e0` (also `0x1478d45d2`); static class slot `0x148afd920`; config name `GameUserSettings` (`0x146963618`); class size `0x208`, align 8, flags `0x10000004`; ctor `0x144d0e3f0`; `VTableHelper` `0x14447e850` is `31 c0 c3` (`xor eax,eax; ret`); superclass thunk `0x144d19d60` -> `0x142865c70`; native table `0x1479065f0` with 31 wrappers registered through `0x144d1a030`.

BCS vtable `0x147906290`:

| Slot | Function | Role |
|---|---|---|
| `+0x2a0` | `0x144d18570` | BCS override (entry verified; body not fully decoded) |
| `+0x2a8` | `0x144db6f80` | BCS override (entry verified; body not fully decoded) |
| `+0x2b8` | `0x1428791f0` | inherited/shared helper |
| `+0x2c0` | `0x14289ba50` | quality/apply helper used by `0x144db8c90` |
| `+0x2c8` | `0x142884220` | fallback used by `GetQualityIndex` |
| `+0x2d8` | `0x144db8e50` | `ValidateSettings` |
| `+0x2e0` | `0x142890ae0` | inherited `LoadSettings` |
| `+0x2e8` | `0x144d19b70` | `SaveSettings` override (entry verified; body not fully decoded) |
| `+0x2f0` | `0x14289a1d0` | inherited base hook |
| `+0x318` | `0x14289c640` | inherited `SetToDefaults` |
| `+0x348` | `0x14288e8a0` | inherited base hook |
| `+0x350` | `0x1428a1d50` | inherited base hook |
| `+0x358` | `0x144db75b0` | BCS override (entry verified; body not fully decoded) |

Constructor defaults (`0x144d0e3f0`, raw store anchors `0x144d0e414`, `0x144d0e451`, `0x144d0e458/462/46c`, `0x144d0e476/480`, `0x144d0e48a`, `0x144d0e491`, `0x144d0e49b`, `0x144d0e4b8`):

- `TextSpeedType +0x1c0 = 1`; `SoundVolumeMaster/BGM/SE/Voice +0x1c4..+0x1d0 = 100` each; `LookSensitivityMouse/Gamepad +0x1d4/+0x1d8 = 5`; `bSpecialScreenEffect +0x1dc = true`; `SearchFieldOfView +0x1e0 = 80`; `SearchMoveSpeedPercent +0x1e4 = 100`.
- `bInvertLookYMouse +0x1e8 = false`, `bInvertLookYGamepad +0x1e9 = false`; `MoveKeyPreset +0x1ec = WASD` (FName); `BorderlessRenderResolution +0x1f4` from global `0x14891f288`; `DialogueTextSpeedScale +0x1fc = 1.0f`; `bDialogueIgnoreUserTextSpeed +0x200 = false`; `bBacchusDefaultsApplied +0x201 = false`; `bMoveKeyPresetInitialized +0x202 = false`; bytes `+0x203 = 0`, `+0x204 = 0`; TArray `+0x1a8` max 2.

18 reflected properties (16 `CPF_Config` properties present in INI + 2 non-config GVAS-only properties):

| Property | Offset | Type | INI | Ctor | Capture |
|---|---|---:|---|---:|---|
| `TextSpeedType` | `0x1c0` | enum byte | yes | 1 | `Normal` (1) |
| `SoundVolumeMaster` | `0x1c4` | int32 | yes | 100 | 100 |
| `SoundVolumeBGM` | `0x1c8` | int32 | yes | 100 | 100 |
| `SoundVolumeSE` | `0x1cc` | int32 | yes | 100 | 100 |
| `SoundVolumeVoice` | `0x1d0` | int32 | yes | 100 | 100 |
| `LookSensitivityMouse` | `0x1d4` | int32 | yes | 5 | 3 |
| `LookSensitivityGamepad` | `0x1d8` | int32 | yes | 5 | 3 |
| `bSpecialScreenEffect` | `0x1dc` | bool | yes | true | True |
| `SearchFieldOfView` | `0x1e0` | int32 | yes | 80 | 80 |
| `SearchMoveSpeedPercent` | `0x1e4` | int32 | yes | 100 | 100 |
| `bInvertLookYMouse` | `0x1e8` | bool | yes | false | False |
| `bInvertLookYGamepad` | `0x1e9` | bool | yes | false | False |
| `MoveKeyPreset` | `0x1ec` | FName | yes | WASD | WASD |
| `BorderlessRenderResolution` | `0x1f4` | FIntPoint | yes | from `0x14891f288` | `(X=0,Y=0)` |
| `DialogueTextSpeedScale` | `0x1fc` | float32 | no | 1.0f | absent (GVAS only) |
| `bDialogueIgnoreUserTextSpeed` | `0x200` | bool | no | false | absent (GVAS only) |
| `bBacchusDefaultsApplied` | `0x201` | bool | yes | false | True |
| `bMoveKeyPresetInitialized` | `0x202` | bool | yes | false | True |

`ValidateSettings` `0x144db8e50` (anchors at `0x144db8f26`, `0x144db9034`, `0x144db904f`, `0x144db913b`, `0x144db9176`, `0x144db9199`; constants 60.0f at `0x14694ed94`, 1e-8f at `0x14693de04`, 0.01f at `0x1469262c8`):

```text
Base_ValidateSettings(this)                         // 0x1428a1f90
if (!this->bMoveKeyPresetInitialized /*+0x202*/):
    name = build default preset FName from dwords [0x11,0x1e,0x1f,0x20]  // 0x1468f22a0, lower->upper
    this->MoveKeyPreset = resolve preset FName(name)                    // 0x144db3ce0
    word[this+0x202] = 0x0101                                           // +0x202=1, +0x203=1

if (!this->bBacchusDefaultsApplied /*+0x201*/):
    profile = subsystem_from(0x144cec630)->[+0x118]
    apply difficulty/profile mode via 0x14289b550(profile+0xb8)
    switch profile[+0xbc]:
        0: vsync=false, frame_limit=30.0f
        1/other: vsync=true, frame_limit=60.0f
        2: vsync=true, frame_limit=0.0f                               // 0x14289c970 / 0x14289b540
    TextSpeedType(+0x1c0) = clamp(profile[+0xd0], 0, 3)
    volumes(+0x1c4..+0x1d0) = profile[+0x138..]
    sensitivity(+0x1d4/+0x1d8) = clamp(profile[+0xf8], 1, 10)
    0x144db8c90(this, profile+0x48)                                    // quality selection
    this->byte[+0x204] = profile->byte[+0x4c]
    zero this+0x30 via 0x142d90c00
    this->bBacchusDefaultsApplied = 1; this->byte[+0x203] = 1
else:
    update this+0x203 from 0x142883420(this) compared to 60.0f with 1e-8f tolerance
    compare 0x144db7b40(this) with 0x142d800f0 using 0.01f tolerance; update this+0x30/+0x50
```

BCS helpers (all verified in exe; entry bytes checked for representative helpers):

- `GetLookSensitivity 0x144db7870` (axis 1 -> `+0x1d8`, else `+0x1d4`; clamp 1..10); `GetLookSensitivityScale 0x144db78a0` (clamp then `0x144db3e00(profile, axis, val)`).
- `GetMoveKeyPreset 0x144db7920` (`0x144db3da0(profile, +0x1ec)`, fallback profile `+0x128/+0x130`); `GetMoveKeyPresetIndex 0x144db79b0`; `SetMoveKeyPreset 0x144db89a0` (validates FName, updates `+0x1ec` and globals `0x14874f5a4`/`0x14874f598`).
- `GetQualityIndex 0x144db7a60` (profile `+0x40` count; vtable `+0x2c8` fallback `0x142d7fff0(this+0x30)`; matches profile `+0x38` table); `0x144db7b40` calls `0x1428838a0`; `0x144db8c90` applies a profile quality index (`this+0x50=profile+0x84`, `this+0x30=0x144db7b40(this)`).
- `GetSearchFieldOfView 0x144db7bc0` (snaps `+0x1e0` to profile `+0x100` min / `+0x104` max / `+0x108` count, double math and `+0.5` at `0x146926380`); `SetSearchFieldOfView 0x144db8d10`; `GetSearchMoveSpeedPercent 0x144db7d20` (profile `+0x114/+0x118/+0x11c`); `SetSearchMoveSpeedPercent 0x144db8d30`.
- `GetTextSpeedParam 0x144db7f50` (profile `+0xc0` table, count `+0xc8`, 12-byte entries, fallback 0.1f with flag 1); `0x144db74a0` (if `+0x200 != 0` use profile `+0xd0` clamp 0..3 else `+0x1c0`); `GetTextRevealIntervalSeconds 0x144db7e00` (global `0x1489a1348`, calls `0x144db74a0`, reads `+0x1fc`, fallback 0.1f; body partially decoded).
- `GetBorderlessRenderResolution 0x144db7490` returns qword `this+0x1f4`; `GetWindowModeIndex 0x144db8000` (`0x1428838a0`: 0->1, 1->2, 2/other->0); `SetWindowModeIndex 0x144db8e20` (0 -> `0x14289b550(this,2)`, 1 -> 0, other -> 1); `SetFrameRateIndex 0x144db88b0` (0: vsync=false/30.0f, 1: true/60.0f, 2/other: true/0.0f).
- Wrapper `GetBacchusUserSettings 0x144d1e520` -> core `0x144db7280` via `0x1430490d0`/`0x144d09080`.

### 2.5 Enum spellings and writer wire forms (confirmed)

- `EBCS_TextSpeedType`: `Slow=0`, `Normal=1`, `Fast=2`, `Maximum=3` (`EBCS_MAX=4`). Exe strings: `EBCS_TextSpeedType_Slow 0x1478f5510`, `_Normal 0x1478f5528`, `_Fast 0x1478f5548`, `_Maximum 0x1478f5570`; real INI uses `EBCS_TextSpeedType_Normal`.
- `EBCS_Difficulty`: `Normal=0`, `Hard=1` (`EBCS_MAX=2`). Exe strings are `EBCS_Difficulty::Normal 0x14789f720` and `EBCS_Difficulty::Hard 0x14789f738`. The underscore forms `EBCS_Difficulty_Normal`/`_Hard` used by p73 are absent from exe and from the real capture; treat as an unverified helper extension until a call site is proven.
- Unknown enum members in the probe (`EBCS_TextSpeedType_Turbo`) are reported as `unknown_enum_member` and never guessed.
- Canonical writer booleans are `True`/`False`; bool wire `1`/`0` and noncanonical IntPoint forms are hand-edited cases (see divergence matrix).

### 2.6 Lossless editing and cross-codec byte identity (confirmed)

Real capture modified at exactly three lines:

- `TextSpeedType=EBCS_TextSpeedType_Maximum` (line 17)
- `SoundVolumeMaster=77` (line 18)
- `bSpecialScreenEffect=False` (line 24)

Result: `1933` bytes, changed lines `[17, 18, 24]`, SHA-256 `e85a2b64b8362d898ac254be26986a1266500c2407df19dd64e6259803e2cedf`. p12 Python, p73 C++ and p45 probe/agent-53 harness produce byte-identical output.

### 2.7 INI corrupt/newer vectors (strict p45 probe policy)

`tests/rev/p45_vectors/ini/` contains 10 vectors:

| Vector | Behavior checked |
|---|---|
| `real_GameUserSettings_640x360.ini` | 1932 B capture, 72 CRLF lines, 4 sections, 49 BCS-section keys, typed OK, Version=5 |
| `edit_real_3fields.ini` | 3-line deterministic edit, SHA `e85a2b64...` |
| `version_newer_6.ini` | `Version=6` parses/round-trips; `schema_status=newer`; gate `skip` |
| `version_missing.ini` | `Version` removed; missing keys reported; gate `skip` |
| `unknown_enum.ini` | `EBCS_TextSpeedType_Turbo` -> `unknown_enum_member`; no guessing |
| `future_unknown_key.ini` | `FutureGameplayToggle=True` preserved verbatim; reported as unknown; 50 section keys |
| `bom_utf8.ini` | UTF-8 BOM -> strict error `bom_present` |
| `invalid_utf8.ini` | trailing 0xFF -> strict error `invalid_utf8` |
| `truncated_mid_value.ini` | cut inside enum value -> partial line parses; unknown enum + missing keys; no final EOL |
| `no_final_crlf.ini` | last blank line/CRLF removed -> lossless round-trip, last line has no EOL |

Important distinction: these strict rejections are **p45 verifier policy** for deterministic testing of writer-produced files, not proven original-loader behavior for hand-edited files. The shipping exe's tolerance for BOM/invalid UTF-8/`1|0`/noncanonical IntPoint remains a blocker (`p45-o1`).

### 2.8 Engine-level `UGameUserSettings` INI/config layer (folded from agent-34)

Source: `analysis/rev/p45_agent34_engine_settings.json` (66660 B, SHA-256 `9cb0dc1e6a4bf8a13b0922e1a2fb7ba55a84a18ea1ad64265f9d941e24968b02`), `docs/rev/p45_agent34_engine_settings.md`, `tools/rev/p45_agent34_probe.py`, `tests/rev/test_p45_agent34_engine_settings.py`, `tests/rev/p45_agent34_vectors/` (15 bootstrap + 8 path policy vectors + LF-normalized capture copy), `reports/helpers/p45-agent-34.md`. Helper commit `c25c681` was cherry-picked to owner branch commit `85cf7cd`.

#### Class-name indirection and static bootstrap `0x142895750`

`0x142895750` is a static engine-bootstrap helper (278 instructions), not a `UGameUserSettings` virtual. It has exactly one direct `E8` caller, `0x144469513` inside startup function `0x1444692fa` ("System settings and cvar init").

1. Calls `0x14288fbd0(0)` for lazy config setup.
2. Builds section string `/Script/Engine.Engine` (`0x146eec058`) and preloads default class name `/Script/Engine.GameUserSettings` (`0x146eec070`).
3. Reads `GameUserSettingsClassName` (`0x146eec090`) from the Engine config global `0x148842f10` via `GetString 0x141287620` at `0x142895798`.
4. Uses the resolved class-name string as the section for all subsequent reads from the GameUserSettings config global `0x148842fd0` (empty string if the class name is empty; repeated select at `0x1428957ec`/`0x142895801`).
5. Reads `Version` (`0x146957c18`, default `0`, `GetInt 0x141285720` at `0x142895834`). Gate at `0x142895839`/`0x142895841`: `found && Version == 5`; otherwise skips all seven display-key reads.
6. Post-gate reads in order, with initialized missing-key defaults:

| Key | Literal VA | Getter | Missing default |
|---|---|---|---:|
| `bUseDesktopResolution` | `0x146f11708` | Bool | `false` |
| `FullscreenMode` | `0x146f11738` | Int | `1` |
| `ResolutionSizeX` | `0x146f11758` | Int | dword `[0x14891f288]` |
| `ResolutionSizeY` | `0x146f11778` | Int | dword `[0x14891f28c]` |
| `DisplayID` | `0x146f11798` | String | empty FString |
| `DisplayIndex` | `0x146f117b0` | Int | `-1` |
| `bUseHDRDisplayOutput` | `0x146f117d0` | Bool | `false` |

7. `FullscreenMode` normalization (`0x1428958a5..0x1428958bb`): raw `0 -> 0`, `1 -> 1`, any other value `-> 2`.
8. Desktop-resolution fallback condition (`0x142895966..0x14289598e`): taken iff `bUseDesktopResolution && ResolutionSizeX == 0 && ResolutionSizeY == 0 && normalized FullscreenMode != 2`. It enumerates displays via `0x1415b5ff0`/`0x1415aa060`, substitutes selected display rect (`+0x30`/`+0x34`) or primary rect when index is out of range, and frees the list with `0x14159e000`.
9. After merge point `0x142895a44` (always executed): calls `0x1430c7c80`; if true, checks cached cvar `r.HDR.EnableHDROutput` (`0x146f11800`) via GameEngine vtable `+0xe0` and calls `0x141f7d680(..., 0x3000000, ...)`; resolves display metrics; optionally calls `0x14283dca0` when the original `cl` arg is set; calls `0x143058c60(display_index)` and `0x1430570b0(X, Y, normalizedMode)`; calls GameEngine (`0x148808418`, lazy `0x1411a80a0`) vtable `+0x78` and `+0xe0`.

**Class-name value proven from cooked config:** `Config/DefaultEngine.ini` line 79 under `[/Script/Engine.Engine]` contains `GameUserSettingsClassName = /Script/Bacchus.BCS_GameUserSettings`. The cooked file was independently extracted from pak entry `0x106a4` with `tools/extract_pak_oodle.py` (31594 B, SHA-256 `ac22925ab4df4e7d8af1da520c006d22429ddb55fe28f8a6248a4077972c98f8`) and matches `analysis/metadata/engine.json` (`engine_settings`) and `analysis/gameplay/boot_sequence.json`. The fresh live run wrote no `Engine.ini` under `Saved/Config`; the class name is cooked pak config, not a runtime override. This resolves agent-34's Engine.ini capture gap.

#### Path composition and suffix sanitization

`LoadSettings 0x142890ae0` and `SaveSettings 0x14289afd0` build:

```text
<base>Saved[_<sanitized-suffix>]/Config/Windows/GameUserSettings.ini
```

- `ProjectSavedDir 0x1412d3fd0`: takes base from `0x1412d41b0` (cached override `0x1412c8230` if non-empty, fallback `0x14119ff30`), appends wide `Saved` (`0x146957be8`) via `0x141163df0`, parses wide `-saveddirsuffix=` (`0x14695b7c0`) from the command line (`0x1412842c0` -> `0x1412dccd0`), sanitizes each `wchar_t` against whitelist `_0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz` (`0x14695b740`) using `wcschr 0x1467d6565`, removes invalid characters in place via `0x141176ec0`, and appends `_` (`0x1469285e4`) + suffix only if non-empty. Appends `/` (`0x146939da4`).
- `ConfigDir 0x1411947c0` (cached at `0x14880bc68`): calls `ProjectSavedDir` and appends `Config/` (`0x146939df0`).
- Both Load and Save append `Windows` (`0x14693da20`), `/`, the GameUserSettings config FString global `0x148842fd0`, and `.ini` (`0x146955e74`). The config filename global is independent of the class-name section resolved from Engine config.

#### Additional vtable/thunk facts

- Parent vtable `0x146f10d60`: `+0x348 = 0x14288e8a0` is the `Version == 5` predicate (`cmp dword [rcx+0xec],5; sete al; ret`); `+0x350 = 0x1428a1d50` is the setter (`mov dword [rcx+0xec],5; ret`). Agent-34's probe checks 18 parent slot entries + 6 BCS slot entries (28 vtable checks); owner probe additionally anchors parent `+0x358 = 0x142883420` and 13 other slots. 92 entries of reflection thunk table `0x146f110c0` are decoded (including `LoadSettings 0x1425d71c0` -> `[+0x2e0]`, `SaveSettings 0x1425d7250` -> `[+0x2e8]`, `ValidateSettings 0x14263d370` -> `[+0x2d8]`, `SetToDefaults 0x1425de050` -> `[+0x318]`).
- BCS vtable `0x147906290` overrides `+0x2a0 = 0x144d18570`, `+0x2a8 = 0x144db6f80`, `+0x2d8 = 0x144db8e50`, `+0x2e8 = 0x144d19b70`, `+0x358 = 0x144db75b0`; inherits `+0x2e0 = 0x142890ae0` LoadSettings and `+0x318 = 0x14289c640` SetToDefaults. `0x144d19b70` calls parent SaveSettings `0x14289afd0`; `0x144db8e50` calls parent ValidateSettings `0x1428a1f90`.
- Helper probe passes 217/217 checks (exe 6, anchors 34, vtable 28, thunks 31, functions 73, flow 35, capture 10) and 11/11 unit tests.

## 3. GVAS container format

### 3.1 Loader/writer rules (confirmed/partial)

- `LoadGameFromMemory` / GVAS loader core `0x142890130`: magic compare at `0x142890283` (`cmp dword [rsp+0x50], 0x53415647`); FileVersion read and `cmp [rsp+0x54], 3; jl legacy` at `0x1428902f1`; for `>=3` reads UE4/UE5 package version via `0x1412a15c0` and engine version via `0x1412a1690`, then feeds archive vtable `+0x100`/`+0x110`; for FileVersion `>=2` reads custom format and calls custom-version reader `0x1412fb1f0`, then vtable `+0x68`; reads class FString via `0x14115fda0`; resolves class; serializes object through `[obj vtable+0xc8]` at `0x142890546`.
- **No upper-bound check on FileVersion.** Original loader branches only on `<3`; FileVersion 4 is accepted in live probe31 evidence (agent-22/agent-53), FileVersion 2 rejected. p12/p73 strict host policy `FileVersion == 3` is host policy, not original validation; p12 `ORIGINAL_TOLERANT_POLICY` mirrors the unbounded v3 parse.
- `FSaveGameHeader` serializer `0x1428a2480` (called from writer `0x14289aea1`).
- `SaveGameToMemory` core `0x14289ad60`: FMemoryWriter ctor `0x1412ec0f0`; writer magic/version stores at `0x14289ae36`/`0x14289ae3e` (`GVAS`, FileVersion 3); serializes header and object.
- `SaveGameToSlot 0x1428b0590`: raw GVAS bytes; duplicate magic/version stores at `0x1428b074b`/`0x1428b0753`. No checksum, compression, or wrapper envelope.
- `LoadGameFromSlot 0x1428905b0`: reads raw slot bytes and calls GVAS loader; second magic compare at `0x142890768`.

### 3.2 Header layout and pinned default (confirmed)

Default `/Script/Bacchus.BCS_SaveGame` header is exactly `1763` bytes, SHA-256 `f447f99c8a5871bb38bd039d4cbe1739dd5390f5cfc137536fefaa62086a5fb2`, with 83 custom versions and empty property list (`None` terminator):

| Offset | Size | Field | Default |
|---|---:|---|---|
| `0x000` | 4 | Magic | `GVAS` (LE dword `0x53415647`) |
| `0x004` | 4 | FileVersion | `3` |
| `0x008` | 4 | UE4Version | `522` |
| `0x00c` | 4 | UE5Version | `1018` |
| `0x010` | 2 | EngineMajor | `5` |
| `0x012` | 2 | EngineMinor | `8` |
| `0x014` | 2 | EnginePatch | `4` |
| `0x016` | 4 | EngineChangelist | `58902052` |
| `0x01a` | 22 | Branch FString | `++UE5+Release-5.8` (i32 len 18 incl NUL + 18 B) |
| `0x030` | 4 | CustomVersionFormat | `3` |
| `0x034` | 4 | CustomVersionCount | `83` |
| `0x038` | 1660 | CustomVersionTable | 83 x (16-byte GUID + i32 version) |
| `0x6b4` | 33 | Class FString | `/Script/Bacchus.BCS_SaveGame` (i32 len 29 + 29 B) |
| `0x6d5` | 1 | Post-class leading byte | `0x00` (meaning unresolved; preserved) |
| `0x6d6` | 9 | Empty property-list terminator | `05 00 00 00 "None" 00` |
| `0x6df` | 4 | Trailer | `00 00 00 00` (meaning unresolved; preserved) |

Class variants: `/Script/Bacchus.BCS_GameUserSettings` default header is `1771` bytes SHA `026bf8f71a170a94a8fb48dc2d9371b2cf7e6c1a560210c8255a725c36ac6e52`; `/Script/Bacchus.BCS_SystemSaveGame` is `1769` bytes (separate class, out of BCS_SaveGame scope).

### 3.3 GVAS vectors and corrupt/newer cases

`tests/rev/p45_vectors/gvas/` contains 10 vectors:

| Vector | Bytes | SHA-256 (prefix) | Expected behavior |
|---|---:|---|---|
| `default_BCS_SaveGame_83.sav` | 1763 | `f447f99c...` | parse/round-trip; 83 custom versions; matches p12 default vector |
| `default_BCS_GameUserSettings_83.sav` | 1771 | `026bf8f7...` | parse/round-trip; class variant |
| `fileversion_4_83.sav` | 1763 | `37655aea...` | parses/preserves; no upper bound; matches p12 `file_version4` hash |
| `fileversion_65_83.sav` | 1763 | `c84e08c7...` | parses/preserves newer FileVersion |
| `fileversion_2_legacy.sav` | 44 | `e15e7599...` | legacy `<3` marker identical to p12 `p12_file_version2.sav`; rejected `legacy_file_version` |
| `bad_magic.sav` | 1763 | `97d0ed79...` | `XGVS` rejected `bad_magic` |
| `truncated_header_1600.sav` | 1600 | `c36e959e...` | cut inside custom version table; rejected `truncated` |
| `custom_format_4.sav` | 1763 | `993faac0...` | structural parse with `custom_version_format_not_3` warning; host p73 refuses !=3 |
| `unknown_class.sav` | 1766 | `275916f7...` | container preserved; class resolution fails (p12 `KindMismatch` vs p73 `UnknownClass`) |
| `leading1_trailer_nonzero.sav` | 1763 | `6a4df20e...` | leading byte `0x01` and trailer `DEADBEEF` preserved verbatim; p73 typed save canonicalizes to 0 |

`parse_gvas` in the probe is intentionally container-scope: non-empty tagged property lists return `properties_not_modeled`; p12/p73 own property wire grammar. Structural `FileVersion >= 3` parsing has no upper bound; malformed magic/truncation/counts reject. The probe verifies every vector is deterministically regenerated byte-for-byte from the embedded 83-entry custom-version table.

## 4. `BCS_SaveGame` save orchestration and `SaveDataVersion`

Cross-checked from helper agent-22 (`origin/agent-22/help-p45` @ `3fe145c`, report `reports/helpers/p45-agent-22.md`, evidence `analysis/rev/p45_agent22_save_orchestration.json` 106050 B SHA `95c500103dc2549c6bcb9f9bf921673a6ffdb8f9f35eb883f16c7c7c7479aaf3`), with p45 probe independently checking the raw-byte anchors below.

### 4.1 Property layout and writers (confirmed static)

- Reflection descriptor array `0x1478e0598`: 69 entries = method pointer `0x144d0b1b0` + 68 descriptors (48 non-template, 20 template). `SaveDataVersion` descriptor `0x1478de9e0`, name ptr `0x1478e1480` (`SaveDataVersion`), flags `0x0010000001000004`, type 3 (`IntProperty`), dim 1, offset field `0x28`. Duplicate registration `0x1479273c0` (flags `0x0010000001000014`, offset `0x28`).
- Five subsystem populate/write sites store dword `0x13` (`19`) to `[obj+0x28]`:

| Function | Store VA | Bytes |
|---|---|---|
| `0x144e0608a` | `0x144e06242` | `c7402813000000` |
| save entry `0x144e06510` (cold `0x144e06618`) | `0x144e06799` | `c7402813000000` |
| `0x144e0f912` | `0x144e0fc19` | `c7402813000000` |
| `0x144e10844` | `0x144e10bb1` | `c7402813000000` |
| `0x144e13730` | `0x144e13740` | `c7422813000000` |

- Save entry `0x144e06510` is called from `0x144e094d3` (reset/new), `0x144e0de47` (save after mutation), `0x144e0e063` (challenge save), and tail-jumped from `0x144e0fccb`. It reuses `[subsystem+0x3d8]` if present; otherwise `BCS_SaveGame::StaticClass(0)` `0x144d0b220` -> `NewObject 0x14287b1f0` -> cast -> store `[subsystem+0x3d8]`; routes mode 0 to `[+0x3e0]` and mode 1 to `[+0x3e8]`, populates fields, copies `OneNightCount` via `0x144e09c70`, then stamps 19. Existing objects are re-populated and re-stamped.

### 4.2 Loader lower-bound gates: no newer-version refusal (confirmed)

Every inspected comparison on `[save+0x28]` is a signed lower-bound branch (`jl`/`jge`):

| Gate | VA | Bytes | Effect |
|---|---|---|---|
| v<1 | `0x144e11c44` | `44397a287d` | legacy defaults |
| v<2 | `0x144e11acf` | `837828027d09` | legacy Coins cap |
| v<3 | `0x144e11bcb` | `837828037c08` | v<3 derives `+0x240` from `max(0, AlcoholMax - +0x23c)`; v>=3 reads `+0x1c0` |
| v<5 | `0x144e12123` | `837828057d0f` | v<5 calls `0x144e0d030` and sets `[subsystem+0x41b]=1` |
| v>=19 | `0x144e11c06` | `837a28137c06` | v<19 skips; v>=19 enables post-19 LP clamp when flag non-zero |
| v<7 reset | `0x144e0de7d` | `837a28077d6c` | resets 0x50-byte SearchState at `save+0x280` via `0x144e04bc0` |
| v<7 getter | `0x144e181ba` | `837828077c10` | v<7 false; v>=7 requires byte `save+0x280 != 0` |
| v<7 restore | `0x144e1e070` | `837828070f8c09040000` | legacy early path |
| v<14 | `0x144e16c20` | `837e280e4c8be00f8c` | v<14 legacy; v>=14 reads search fields `save+0x2b8/+0x2c0` |

Consequences:

- Values `>= 19` (19, 20, 100, `0x7fffffff`) take the identical latest branch.
- Negative values (`-1`, `-2147483648`) take all legacy branches.
- `4/5/6` take legacy `<5` migration and `<7` SearchState reset; none are refused.

This contradicts the p12/p73 host typed policy "valid `0..3`; `>3` refused as `UNSUPPORTED_VERSION`" as a description of original `BCS_SaveGame` behavior. That policy is host-only and should be corrected/documented. `SaveDataVersion=3` in p73's `reloaded_scalars.sav` / `bcs_savegame_scalars.sav` came from a hand-built probe17 GVAS fixture re-saved through generic `SaveGameToMemory 0x14289ad60`, not from the subsystem writer; those fixtures remain valid syntax tests, not faithful subsystem-writer value tests. `BCS_SystemSaveGame` captures show `SaveDataVersion=3` for a different class and are not generalized to `BCS_SaveGame`.

### 4.3 Subsystem slots, `ChallengeData` and `DemoBuild` (confirmed)

- Subsystem ctor `0x144d11460`, vtable `0x14790b3c0`; slot strings `GameData` at `+0x3f8` (`0x14692b208`) and `ChallengeData` at `+0x408` (`0x147919c08`). SystemData string exists at `0x147617116` (wide).
- GameData loader `0x144e0e300`: checks `DemoBuild` stub `0x144480680`, returns early if true; guards `+0x419`; reuses `[+0x3e0]` or `LoadGameFromSlot` on `GameData`; casts via `BCS_SaveGame::StaticClass`; reset helper `0x144e0de70`; `SetActiveSave 0x144e13420(this,0,obj)`.
- ChallengeData loader `0x144e0df20`: first runs gate `0x144e0c3a0` (manager `[+0x2d0]`, `[manager+0x248]!=0`, ending ID present in `AchievedEndingIDs` at `save+0x158/+0x160`); loads slot `ChallengeData` via `LoadGameFromSlot 0x1428905b0`; **casts via `BCS_SaveGame::StaticClass` at call site `0x144e0df9e`** (the slot is `BCS_SaveGame`, not a separate challenge class); rejects unless `[obj+0x30] == max(1, [manager+0x120])` at `0x144e0dfcb/0x144e0dfd0`; resets and calls `SetActiveSave(this,1,obj)`, then sets `+0x232=1`.
- `DemoBuild` stub `0x144480680` bytes are `32 c0 c3 cc...` = `xor al,al; ret` -> **false**. Earlier p12/p73 notes claiming true are wrong.
- `SetActiveSave 0x144e13420`: guard `+0x419`, mode/slot bookkeeping, `ApplyLoadedSave(this,1)` when `[+0x3d8]!=0`, copies `[save+0x1b4]` to `[subsystem+0x260]`, clears `+0x232`.
- `SaveGameData 0x144e0d150`: chooses `[+0x3e0]`, else `[+0x3d8]` when mode 0; requires non-null and byte `[obj+0x1b0]==0` (then sets 1); normal path `SaveGameToSlot` at `0x144e0d1f7` writes slot `GameData`; fallback listener `0x144e0e6a0` + `0x144e0e3f0`.
- Delete/reset `0x144e09660`: clears `+0x1b0/+0x1b8/+0x1c0/+0x1c8/+0x1d4`, requires `+0x418==0 && +0x419==0`, loads GameData if mode 1, deletes `ChallengeData` slot (`0x144e096f3`; not DemoBuild) and `GameData` slot (`0x144e09752`, then `0x144e11540`).
- Async refresh `0x144e13350`: guards `+0x418/+0x419`, loads GameData if mode 1, caches/restores `+0x254` around `0x144e106f0`, success path `0x142f057b0 -> 0x144e124c0`.
- Corrupt/default rules: no checksum or compression; bad magic/truncation/wrong class return null/false, no on-disk default substituted; first-save default object allocated in memory via `StaticClass`+`NewObject`.

## 5. `MySaveModule` paths and legacy migration (confirmed)

Active path builder `0x1461b1090(this, out, slot)`:

1. Reads environment variable `LOCALAPPDATA` (`0x1474c7a78`) via `0x14131acf0`; empty env selects empty FString `0x146922a20`.
2. Joins five segments via `0x1412c6290`: `[%LOCALAPPDATA%, "..", "LocalLow", "AllianceArts", "PUKEY_GODDESS_SHOT_TRICK"]` (`..` `0x146939da8`, `LocalLow` `0x1474c7ad0`, `AllianceArts` `0x14793b368`, `PUKEY_GODDESS_SHOT_TRICK` `0x147936a30`).
3. Formats filename `%s.sav` (`0x147e4d210`) via `0x1411756b0`; joins directory + filename (`0x1461b11a1`).
4. Calls lazy legacy migration `0x1461b0cf0` under critical section `0x148b37c88` (`0x1461b1246`), stores result bool at `0x148b37c84`.
5. Resulting slots:
   - `%LOCALAPPDATA%\..\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK\GameData.sav`
   - `...\ChallengeData.sav`
   - `...\SystemData.sav`

Note the `.sav` root is `%LOCALAPPDATA%\..\LocalLow\...`, while `GameUserSettings.ini` is observed at `%LOCALAPPDATA%\PUKEY_GODDESS_SHOT_TRICK\Saved\Config\Windows\GameUserSettings.ini`.

Legacy migration `0x1461b0cf0`:

- If active dir exists (platform vtable `+0x118` at `0x1461b0e08`), return true.
- Else build legacy dir `%LOCALAPPDATA%\..\LocalLow\AllianceArts\DrunkenGoddessReflux` (`0x147e4d1e0`) via `0x1412c6290` (`0x1461b0df0`); if legacy dir missing return true.
- Enumerate `*.sav` (`0x14705fad0` at `0x1461b0e74`, enumerator `0x1411b0700`, vtable `+0x78` at `0x1461b0e7f`); copy/move each entry to active dir via platform vtable `+0x208` (`0x1461b0fc2`); failures>0 invoke vtable `+0x1f8` (`0x1461b101e`); return true (`0x1461b106d`).
- Copies only `.sav` files; does not touch INI files, rename, or delete the legacy dir. One-time lazy initialization through active path builder.

No PS4/Orbis path exists in these Windows functions; console save mount/root remains host policy (console-PENDING).

## 6. Cross-checks with p12, p73 and helpers

### 6.1 p12 and p73 branches

- p12 Python: `origin/agent-52/p12` @ `44d88732056ee871a6e3350112b660eca55e849f`; docs `docs/gameplay/save_format_recovered.md`, evidence `analysis/gameplay/save_format_recovered.json` (SHA `e17cac06410f27babd20c8908154e2696798253b3b486ebc12aea24ee37bd210`).
- p73 C++: `origin/agent-51/p73` @ `eb2366b15ef2adf6f247cbbcca55e03f253b241f`; docs `docs/gameplay/save_format_host.md`, `src/save/*`.

Both agree on the real 640/1280 INI parse/round-trip/apply and produce the exact 1933-byte edit output (SHA `e85a2b64...`). Default GVAS `f447f99c...` matches pinned p12 and p73 shared fixtures; 11 shared `.sav` fixtures are byte-identical between p12 and p73.

### 6.2 Agent-53 differential verification (pass, 0 failures)

`analysis/rev/p45_agent53_verification.json` (173971 B, SHA `0cb5166cbe0c8c357d8cf87f8892f9c330ec27d3295b7f81a999f5782547ecf5`) records 116 commands, 51.22 s, 0 failures:

- INI edge matrix: 40 cases, 34 agreements, 6 divergences. p12 strict rejects / p73 accepts: UTF-8 BOM, invalid UTF-8, bool `1`, bool `0`, spaced IntPoint `(X=0, Y=0)`, lowercase `(x=5,y=7)`. None are produced by the original writer; hand-edited exe reload is unprobed.
- GVAS matrix: 37 cases; both strict codecs agree on accept/reject in all 37 (13 accepted, 24 rejected). Accept/reject divergence with p12 tolerant only: p12 tolerant accepts `file_version_4`, `file_version_65`, `fixture_file_version4`, `ue4_521`, `ue5_1017`, none accepted by strict p12/p73. Error naming divergence: `class_unknown` is p12 `KindMismatch` vs p73 `UnknownClass`. Typed round-trip divergence: `leading_byte_1`/`trailer_nonzero` preserved by p12 but p73 typed save canonicalizes both to `0`.
- p12/p73 strict GVAS host policy refuses FileVersion 4/65 and `SaveDataVersion` >3; exe contradicts this for original loader/writer (no FileVersion upper bound; subsystem stamps 19; no upper-bound refusal). p73 strict policy is host policy only.

### 6.3 Agent-22 orchestration helper

Adopted findings and independently re-verified anchors: `SaveDataVersion +0x28`, writers stamp 19, nine lower-bound gates, no upper-bound refusal, `ChallengeData` slot is `BCS_SaveGame` with GameLevel check, `DemoBuild` stub false, raw no-checksum GVAS slot writes, MySaveModule active/legacy paths, and v3 capture provenance. Agent-22's evidence: `analysis/rev/p45_agent22_save_orchestration.json` (106050 B, SHA `95c500103dc2549c6bcb9f9bf921673a6ffdb8f9f35eb883f16c7c7c7479aaf3`); probe `tools/rev/p45_agent22_probe.py` (70789 B, SHA `ff5395b84d98bbb59ef57864a8992133b0955509a6efb262bee75dab5146c059`).

### 6.4 Capture byte-preservation caveat

The committed helper capture copy `analysis/rev/p45_agent53_capture/GameUserSettings.ini` on `origin/agent-53/help-p45` is a 1860-byte LF-normalized blob (SHA `cbb62c6e...`) because the root `.gitattributes` normalizes text files to LF, whereas the live capture and report hash are 1932 bytes CRLF SHA `f438d2f3...`. The p45 vector directory adds `tests/rev/p45_vectors/.gitattributes` with `* -text -eol`; the committed p45 `ini/real_GameUserSettings_640x360.ini` therefore preserves the exact 1932-byte CRLF bytes (verified by `git check-attr` and staged-blob checks). A fresh 2026-12-30 live run reproduced the exact 1932-byte GameUserSettings.ini and 9060-byte UINavigation.ini hashes, confirming the capture is deterministic.

### 6.5 Agent-34 engine-level INI helper (folded)

Agent-34's slice was delivered on `origin/agent-34/help-p45` @ `c25c681` (7 new files only) and cherry-picked to owner branch at `85cf7cd`:

- `analysis/rev/p45_agent34_engine_settings.json` (66660 B, SHA `9cb0dc1e...`) — 217/217 probe checks, schema `p45_agent34_engine_settings_v1`.
- `docs/rev/p45_agent34_engine_settings.md` (23343 B, SHA `85aaf29b...`), `tools/rev/p45_agent34_probe.py` (48148 B), `tests/rev/test_p45_agent34_engine_settings.py` (11/11 OK), `tests/rev/p45_agent34_vectors/` (15 bootstrap + 8 path policy vectors + LF-normalized capture), `reports/helpers/p45-agent-34.md`.

Adopted facts: static bootstrap `0x142895750` single caller `0x144469513`; Engine config class-name lookup from `0x148842f10` (default `/Script/Engine.GameUserSettings`) selects section in GameUserSettings config `0x148842fd0`; `found && Version==5` gate; 7 display keys/defaults; FullscreenMode normalization and desktop fallback; path/suffix sanitization; parent `+0x348`/`+0x350` Version predicate/setter; 92-entry reflection thunk table. Owner resolution: cooked `Config/DefaultEngine.ini` line 79 confirms `/Script/Bacchus.BCS_GameUserSettings`; fresh live run writes no `Engine.ini`.

## 7. Confirmed findings vs hypotheses/blockers

Confirmed:

- Real INI structure, 16 BCS keys, 33 inherited keys, Version=5 gate, CRLF-no-BOM output, deterministic editable byte identity.
- BCS class/reflection geometry, ctor defaults, `ValidateSettings` flow and helper roles, base config functions/vtable slots.
- GVAS header layout/default hash, loader/writer key addresses, FileVersion `<3`-only branch, no upper bound, raw no-envelope slot writes.
- `SaveDataVersion=19` writer stamps, lower-bound-only loader gates, no newer refusal.
- GameData/ChallengeData slots (`BCS_SaveGame`), GameLevel check, DemoBuild stub false.
- MySaveModule Windows path/migration behavior and guards.
- Engine-level `UGameUserSettings` bootstrap/class-name/section/path rules (section 2.8): cooked `DefaultEngine.ini` line 79 resolves `GameUserSettingsClassName` to `/Script/Bacchus.BCS_GameUserSettings`; `Version==5` gate skips all display reads otherwise; FullscreenMode 0/1/other -> 0/1/2; desktop fallback condition; suffix sanitizer whitelist; `ConfigDir/ProjectSavedDir` path formula.
- p12/p73 differential facts above.

Hypotheses / partially decoded / blockers:

1. **Hand-edited INI tolerance (blocker):** original exe behavior for BOM/invalid UTF-8/`1|0`/spaced/lowercase IntPoint/duplicates is unprobed; strict p45 parser policy is not exe proof.
2. **BCS SaveSettings full body (blocker):** `0x144d19b70`, base Load/Save internal branches, and BCS override entries `0x144d18570`/`0x144db6f80`/`0x144db75b0` are entry-verified only.
3. **GVAS leading byte/trailer semantics (open):** offset `0x6d5` byte and 4-byte trailer `0x6df` preserved verbatim; purpose unresolved. p73 typed save zeroes them.
4. **SaveDataVersion runtime field effects (open):** static branch proof only; no live single-step of values `-1,0,3,4,7,14,19,20`.
5. **Host policy alignment (open):** p12/p73 strict `FileVersion==3`, `SaveDataVersion 0..3` policy and typed canonicalization diverge from exe evidence.
6. **PS4 save root (console-PENDING):** Windows path/migration is exe-backed; PS4 mount/root is host policy.
7. **Pending helpers (11/12/44/50/57):** agent-34 was folded at owner commit `85cf7cd` (217/217 probe, 11/11 tests) and its Engine.ini gap resolved from cooked `DefaultEngine.ini:79`; agent-53 and agent-22 were already incorporated. Helpers 11 (GVAS core), 12 (live perturbation), 44 (BCS thunks), 50 (SaveSettings body/p45-o2) and later-joining agent-57 (SystemSaveGame/UserSettingsSubsystem) had not delivered work commits at final cutoff.

## 8. Handoff / Next steps

- **Integrator:** pick up owner files `analysis/rev/save_functions.json`, `docs/rev/save_dossier.md`, `tools/rev/p45_save_probe.py`, `tests/rev/p45_vectors/` (including nested `.gitattributes`) and report `reports/tasks/p45.md`, plus the folded agent-34 helper files (`analysis/rev/p45_agent34_engine_settings.json`, `docs/rev/p45_agent34_engine_settings.md`, `tools/rev/p45_agent34_probe.py`, `tests/rev/test_p45_agent34_engine_settings.py`, `tests/rev/p45_agent34_vectors/`, `reports/helpers/p45-agent-34.md`). The vectors use byte-exact storage so `tests/rev/p45_vectors/ini/real_GameUserSettings_640x360.ini` keeps CRLF on any platform. Any later helper output from agents 11/12/44/50 should be reviewed under disjoint `p45_agentNN_*` paths and reconciled.
- **p12 (agent-52) / p73 (agent-51):** document or revise host `SaveDataVersion` policy (exe writer stamps 19, loaders have only lower bounds), document strict-vs-tolerant FileVersion policy, and preserve leading byte/trailer on typed GVAS round-trips. Consider p73 `legacy_save_candidates` parity and verify `EBCS_Difficulty_*` spelling only if an actual call site is proven.
- **p45-o1 next probe:** pre-seed edited INIs (BOM, invalid UTF-8, bool `1`/`0`, spaced/lowercase IntPoint) and launch the shipper under isolated `LOCALAPPDATA` with `-nullrhi -nosound -windowed -unattended`; observe rewrite/preserve/reject behavior.
- **p45-o2/o3/o4 next probe:** trace/breakpoint `SaveSettings` and load/save paths with crafted GVAS leading-byte/trailer and SaveDataVersion values under isolated `LOCALAPPDATA`; confirm field outputs and resave canonicalization.
- **PS4:** implement console save root/mount and suspend-save handling as explicit host policy; no Windows path evidence should be reused as console evidence.

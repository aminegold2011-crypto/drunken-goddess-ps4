# p45 helper agent-57 — BCS_SystemSaveGame / SystemData.sav + LastWindowTitle INI slice

Branch: `agent-57/help-p45` (based on `origin/main` `6ed57ab`). Helper slice
for task p45; owner report `reports/tasks/p45.md` (agent-54, delivered
`agent-54/p45` @`96de3f3`) remains untouched. All new files are under
disjoint `*_p45_agent57_*` / `p45_agent57_*` / `p45-agent-57` paths.

## Summary

Recovered and exe-verified the static and serialization slice for:

1. `BCS_SystemSaveGame` (`/Script/Bacchus.BCS_SystemSaveGame`), the class
   behind `SystemData.sav`: native registration/ctor, class record, the two
   reflected properties (`SaveDataVersion` at C++ `+0x28`, `CultureName` at
   `+0x30`), file save/load flows, and the exact GVAS wire layout.
2. `BCS_UserSettingsSubsystem` (`/Script/Bacchus.BCS_UserSettingsSubsystem`):
   registration/ctor, vtable `Initialize`/`Deinitialize` overrides, the
   18-entry native function table, and the language/SystemData save flow.
3. `LastWindowTitle`: proven **config-only** — it is NOT a reflected property
   and is NOT in `SystemData.sav`; it is a key in `GameUserSettings.ini` under
   `[/Script/Bacchus.BCS_UserSettingsSubsystem]`, read/written via GConfig and
   flushed. The config global mapping (`0x148842fc0` = Game.ini vs
   `0x148842fd0` = GameUserSettings.ini) was confirmed from the initializer
   `0x141289590`.

Delivered a stdlib-only probe (`tools/rev/p45_agent57_probe.py`) that checks
253 static exe anchors + 14 code-range SHA-256 digests, implements a host
GVAS codec for `BCS_SystemSaveGame` (including unknown-property preservation
and GUID-flag trailer), a lossless host INI section helper, and 12 deterministic
vectors; plus a 21-test unittest suite, JSON evidence, and this doc.

## Findings

Source: original shipping exe
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151393064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000` (never committed).

### Corrections to earlier p45 notes

- **`LastWindowTitle` is config-only, not a save property (CONFIRMED).** The
  ASCII token does not exist in the exe; only two UTF-16 literals exist
  (`0x147555870` startup read, `0x14793aa68` runtime). No descriptor exists.
  `SystemData.sav` holds only `SaveDataVersion` + `CultureName`.
- **Config globals (CONFIRMED, init `0x141289590`, 2262 B, sha256
  `d7edb812…b06a8`):** `0x148842f10`=Engine, `0x148842fc0`=Game
  (`GGameIni`, **Game.ini**), `0x148842fb0`=Input, `0x148843000`=DeviceProfiles,
  `0x148842fd0`=GameUserSettings (**GameUserSettings.ini**). Literals are
  ASCII char* at `0x146956128/130/138/140/150`. So `ProjectDisplayedTitle`
  reads/writes use **Game.ini** (`0x144dbcdf5` read in title delegate,
  `0x14446c727` write in startup restore); `LastWindowTitle` and
  `[Internationalization] Culture` use **GameUserSettings.ini**
  (`0x144dbd11d`/`0x144dbd19f`, `0x14446c6d0`, `0x144dbf81c`).
- **Property pointer array `0x147927430` has exactly two entries**
  (`0x1479273c0` SaveDataVersion, `0x1479273f8` CultureName). `0x147927440`
  is an adjacent `EndingID` descriptor of another class, not a third entry.
- **In-exe writers set `SaveDataVersion=1`** (`0x144dbf86a` in `Initialize`,
  `0x144dc1944` in `SaveSystemData`), while real captured `SystemData.sav`
  files show `3`. No exe-side upper-bound check on this field was located in
  this slice; the host gate 0..3 (`>3`→`UNSUPPORTED_VERSION`, `<0`→
  `VALIDATION_FAILED`) is **HOST-POLICY** (matches p12).
- **Trailer after `None` = i32 GUID presence flag** (aligned with agent-11's
  delivery `agent-11/help-p45` @`2acacd6`: writer emits only 0/1, serializing
  path rejects >1 at `0x1412fd4a4..ac`; flag 1 → 16-byte FGuid via
  `0x1412a1700` at `0x1414474ff`/`0x141447333`). Captured SystemData saves end
  with flag 0 (`00 00 00 00`). Host codec parses/serializes both flag 0 and
  flag 1+16-byte GUID. The post-class leading byte remains undecoded (agent-11
  bounded-static blocker at `0x14145f4cc`, `[UClass_vtable+0x2d0]`) and is
  preserved as-is.

### BCS_SystemSaveGame (CONFIRMED)

- Registration `0x144d2d340..0x144d2d41d` (221 B, sha256
  `1ef4c94fbb18e45b58057441a1f3bb6b317e6eb0fe2958c179b96f20c995fe3c`): slot
  global `0x148affe48` (`lea @0x144d2d36d`), wide "BCS_SystemSaveGame"
  `0x147931d40`, package `0x1478458c0` "/Script/Bacchus", ctor `0x144d31700`,
  engine `0x1469550c8`, stack args object size `0x40`/align 8/flags
  `0x10000000`, register call `0x1413ec640` @`0x144d2d3e1`, static register
  `0x1414edc40` @`0x144d2d40c` (record `0x1479274d0`, slot `0x148affe50`).
- Class record `0x1479276f8`: `[0x144d2d340, 0x147927718 → wide
  "UBCS_SystemSaveGame", 0x148affe48, 0]`.
- Ctor `0x144d31700..0x144d31736` (54 B, sha256 `ab989413…a2e16f8`): base call
  `0x1420f8210` @`0x144d31714`; vtable `0x147931aa0` (`lea @0x144d31719`,
  qwords `0x144d32cb0`, `0x141148e30`, `0x1414c90b0`); `[rbx+0x28]=0` (dword),
  `[rbx+0x30]=0`, `[rbx+0x38]=0`.
- Descriptors (stride `0x38`): `SaveDataVersion` @`0x1479273c0`, name ptr
  `0x1478e1480` ASCII, flags `0x0010000001000014`, type `3` (IntProperty),
  offset/dim `0x280001`; `CultureName` @`0x1479273f8`, name ptr `0x1478a07f0`
  ASCII, type `0x15` (StrProperty), offset/dim `0x300001`.
- GVAS layout: header prefix before class FString 1716 B (`0x6b4`, sha256
  `d057fa71…e60510`) = magic `GVAS`, FileVersion 3, UE4 522, UE5 1018, engine
  5.8.4 CL 58902052 branch `++UE5+Release-5.8`, CustomVersionFormat 3, 83
  custom versions. Class FString 39 bytes. Full header 1755 B (`0x6db`, sha256
  `0e83cdd049408f1f301f17a9615aaf1b06b726c480277b69715c3ed78a7c2035`). Body:
  leading byte `00`, tagged properties, `None` terminator, 4-byte GUID flag.
  Known properties omitted at defaults (Int 0, empty Str). Sizes: default
  1769 B, v3 en-US 1869 B, v3 日本語 UTF-16 1871 B, v1 en-US 1869 B, v1 no
  culture 1818 B.
- Flows: `Initialize` `0x144dbf700..0x144dbfb4f` (1103 B, sha256
  `ac5985be…86ffea`) loads `SystemData` if present (DoesSaveGameExist
  `0x14287c260` @`0x144dbf78d`, LoadGameFromSlot `0x1428905b0` @`0x144dbf7c0`,
  IsA `0x144d2d340` @`0x144dbf7cf`), copies `obj+0x30` to `this+0x68`; reads
  config `[Internationalization] Culture` (`0x141287620` @`0x144dbf842`); if
  missing saved culture and config culture present, creates SystemSaveGame
  (`0x144dbc590`), sets `+0x28=1` (`c7 40 28 01 00 00 00` @`0x144dbf86a`),
  saves to slot `"SystemData"` (`0x14289af20` @`0x144dbf8a6`); otherwise
  writes runtime culture to config (`0x141291b50` @`0x144dbf8f9`) and flushes
  (`0x1412823b0` @`0x144dbf90a`); applies culture `0x144dbcaf0`.
  `SaveSystemData` helper `0x144dc1920..0x144dc19b7` (151 B, sha256
  `a6a702e2…89f0c6`): new object → `+0x28=1` (@`0x144dc1944`) → culture →
  save. Callers: `SaveCurrentLanguageIfNotSaved` thunk `0x144d36600` →
  impl `0x144dc19c0` (345 B, sha256 `ea1929b0…a2a384`, gate `cmp dword
  [rcx+0x70],1` @`0x144dc19c6`, save call @`0x144dc1b04`); `SetLanguageByIndex`
  thunk `0x144d36bc0` → impl `0x144dc1ef0` (120 B, sha256 `3f495630…6f8d76`,
  48-byte language entries, save call @`0x144dc1f53`). `DeleteSavedLanguage`
  thunk `0x144d347f0` → impl `0x144dbd7d0` (118 B, sha256 `2841b7f4…2c27054`,
  clears `+0x68`, DeleteGameInSlot `0x14287b720` @`0x144dbd82c`).
  `NeedsFirstLanguageSelect` thunk `0x144d35a80` → impl `0x144dc0750` (54 B,
  sha256 `9b24a56d…063f9a4`): `FParse::Param("NoLanguageSelect")` (wide
  `0x14793abc0`) returns false if present, else saved culture len `<=1`.

### BCS_UserSettingsSubsystem (CONFIRMED)

- Registration `0x144d2cbf0..0x144d2ccd1` (225 B, sha256 `ed11c585…4f1024a`):
  slot global `0x148afffe0` loaded with `mov rax,[rip+…]` @`0x144d2cbff` (not
  lea), wide name `0x1479347f0` "BCS_UserSettingsSubsystem", ctor `0x144d31b70`,
  object size `0x1c8`, flags `0x10000000`, register call `0x1413ec640`
  @`0x144d2cc95`, static register `0x1414edc40` @`0x144d2ccc0` (record
  `0x14792ad50`, global `0x148afffe8`). Class record `0x14792b7e8`:
  `[0x144d2cbf0, 0x14792b808 → wide "UBCS_UserSettingsSubsystem",
  0x148afffe0, 0]`.
- Ctor `0x144d31b70..0x144d31cfb` (395 B, sha256 `256f9f44…12d4f6b`): base
  call `0x142ef0f70` @`0x144d31b88`; vtable `0x147934410` @`0x144d31b8f`;
  initializes fields (`+0x58..+0x64=100`, `+0xa0/+0xd8=-1.0`, sentinels etc.).
- Vtable `0x147934410`: `+0x280=0x141453580`, `+0x288/0x290=0x141148e30`,
  `+0x298=0x141199070`, `+0x2a0=0x14113cb30`, **`+0x2a8=0x144dbf700`
  Initialize**, **`+0x2b0=0x144dbd700` Deinitialize**, `+0x2b8=0`.
- Function table `0x1479346d0`, 18 entries × 16 B (ASCII name ptr + fn ptr),
  ending before wide class name at `0x1479347f0`:
  AddGameMenuBlock `0x144d34230`, ApplySavedSoundVolumes `0x144d342c0`,
  ApplySoundVolumes `0x144d342e0`, CanOpenGameMenu `0x144d34560`,
  DeleteSavedLanguage `0x144d347f0`, GetCurrentLanguageIndex `0x144d34990`,
  GetDefaultCulture `0x144d34b40`, GetSavedSoundVolumes `0x144d34fe0`,
  IsGameMenuOpen `0x144d358f0`, IsSettingMenuOpen `0x144d35a30`,
  NeedsFirstLanguageSelect `0x144d35a80`, OpenGameMenu `0x144d35ef0`,
  OpenSettingMenu `0x144d36040`, RemoveGameMenuBlock `0x144d36290`,
  RunGameMenuScript `0x144d36460`, RunSettingMenuScript `0x144d36530`,
  SaveCurrentLanguageIfNotSaved `0x144d36600`, SetLanguageByIndex
  `0x144d36bc0`.
- `Deinitialize` `0x144dbd700..0x144dbd7c3` (195 B, sha256 `7a25a8b9…68826708`)
  unbinds five event handles (`+0x198` src `0x14869d9e8`; `+0x1a0` engine
  `+0x120` via `0x1411fe4f0`; `+0x1a8` src `0x1486cb840`; `+0x188` src
  `0x1486cd070`; `+0x190` src `0x148651ae8`) with `0x1411a2ed0`.

### Title delegate and startup restore

- Runtime delegate `0x144dbcc90..0x144dbd218` (1416 B, sha256 `bd5c0109…5045d8f`):
  cache fields `this+0x1b0` (FString) and `this+0x1c0` (byte initialized flag).
  First call builds base title: reads Game.ini (`0x148842fc0`)
  `ProjectDisplayedTitle` (`0x141287c90` @`0x144dbce13`, section
  `0x1469e6950` "/Script/EngineSettings.GeneralProjectSettings", key
  `0x146eebe50`), combines with project fields `+0x308/+0x318/+0x320`, stores
  at `this+0x1b0`, sets `[this+0x1c0]=1` (`41 c6 86 c0 01 00 00 00 01`
  @`0x144dbcf93`). Then reads GameUserSettings.ini (`0x148842fd0`) section
  `0x14793aa10` key `0x14793aa68` "LastWindowTitle" (`0x141287620`
  @`0x144dbd143`); if missing/empty/different from candidate, writes with
  `0x141295300` @`0x144dbd19f` and flushes `0x1412823b0` @`0x144dbd1b0`.
- Startup restore block `0x14446c670..`: `GetCommandLineW` (`0x1412842c0`),
  `FParse::Param("NoEOS")` (wide `0x1475558d0`, `0x1412d38c0`); reads
  GameUserSettings.ini (`0x148842fd0`) section `0x1475557b0` key `0x147555870`
  "LastWindowTitle" (`0x141287620` @`0x14446c6f7`); if present, writes
  Game.ini (`0x148842fc0`) `ProjectDisplayedTitle` under
  `/Script/EngineSettings.GeneralProjectSettings` (`0x141295500`
  @`0x14446c79c`, wide section `0x147555810`), then helpers
  `0x141304720`/`0x141280120`/`0x14126fef0`/`0x1411ef900`, "BacchusBootWindowTitle"
  (`0x1475558f0`) → `0x141273f70` (arg word `0x50`), cleanup `0x1412717a0`.
  Full semantics of helpers `0x141280120`/`0x14126fef0`/`0x141273f70` and the
  exact title-text concatenation/optional virtual call `[r15+0x508]+0xe0` are
  **HYPOTHESIS**, not fully decompiled.
- Real INI capture (`tests/rev/p45_vectors/ini/real_GameUserSettings_640x360.ini`,
  agent-54): 1932 B, sha256 `f438d2f3…50cdda7`, UTF-8 no BOM, CRLF; BCS
  section at offset 1845, 87 B, sha256
  `b64347aa…3e893ba7` = `[/Script/Bacchus.BCS_UserSettingsSubsystem]\r\nLastWindowTitle=Drunken Goddess Reflux\r\n\r\n`.

## Changes

- `tools/rev/p45_agent57_probe.py` — stdlib-only PE parser, RIP-relative
  operand decoder, 253 anchors + 14 code digests, GVAS header/property codec
  with strict+tolerant policies, SystemSaveDocument with unknown-property
  preservation and GUID-flag trailer (0 or 1+16 B FGuid), minimal line-preserving
  INI `LastWindowTitle` helper, deterministic vector emitter, CLI
  (`--check`, `--require-exe`, `--exe`, `--emit-vectors DIR`, `--json`).
- `tests/rev/test_p45_agent57_system_save.py` — 21 unittest cases (exe anchor
  checks skip cleanly when the original exe is absent; missing-exe CLI
  behaviour tested without the exe).
- `tests/rev/p45_agent57_vectors/` — 12 vectors + `.gitattributes`
  (`*.sav -text -eol`, `*.ini -text -eol`).
- `analysis/rev/p45_agent57_system_save.json` — all confirmed addresses,
  descriptors, flows, config mapping, vectors/hashes, corrections, host policy,
  open items.
- `docs/rev/p45_agent57_system_save.md` — evidence write-up and pseudocode.
- `reports/helpers/p45-agent-57.md` — this report.

### Vectors (all committed, bytes pinned by tests)

| File | Bytes | SHA-256 |
|---|---|---|
| `bcs_system_default.sav` (matches p12) | 1769 | `4bc2ebdeb2ec01d3b429e6a065b3fe0643d79061bf44d115fc489a2f55824b2a` |
| `bcs_system_culture_v3_enus.sav` (matches p12) | 1869 | `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071` |
| `bcs_system_v3_utf16_ja.sav` (matches p12) | 1871 | `681964339fd55bec5e6384a3947780d6b4488f14259fd0cb9bcd98c8b47770a7` |
| `agent57_system_v1_enus.sav` | 1869 | `f0805f6774bda9a54a7b853774f8cffbd2d457ec023b80888c43976ca13e039b` |
| `agent57_system_v1_noculture.sav` | 1818 | `de2b5d5a0be1e47abcc2fb97b9678be21ec293e7b77a8f7bf01f4ab8151d8e4e` |
| `agent57_system_unknown_prop.sav` | 1912 | `2edf704b02a9d1ce62f3df0ef4151a8a3858a41cb2afaa9309d31e79ec73d2fd` |
| `agent57_system_v4_newer.sav` | 1869 | `ea38229a36f7a0632680d8fea54b466037b2c55866d159706d70933334d073b6` |
| `agent57_system_guid_trailer.sav` | 1885 | `3d53a5fbd7e817867a3ccf45ac62d193e73cc7f62a4da8f25e48d19fd4f91c74` |
| `agent57_ini_real_section.ini` | 87 | `b64347aad94ccb0e9e9aa08c3e6bfcfd4d81fdf0a3aa4fc67fb6adb73e893ba7` |
| `agent57_ini_section_no_key.ini` | 63 | `c48b5fe372147fb9507ff906980773a78a31e36f2d648eda4d0af9ff300305b9` |
| `agent57_ini_no_section.ini` | 100 | `e6b1ff1763cc7983222ec471bce8c0901f6ec64f31682bcc753e27d088b4d05e` |
| `agent57_ini_lf_section.ini` | 83 | `43b105d479f255ac865e97ce84014cdb48c717fb610acab3c7356bba4123a8ad` |

## Verification

Run from `C:\dgps4-a57\repo` on agent-57 RDP, 2026-12-30, original exe present:

```text
python tools\rev\p45_agent57_probe.py --check --require-exe --emit-vectors tests\rev\p45_agent57_vectors
EXE CHECK OK: anchors=253 failed=0 code_digests=14 digest_failed=0 sha256=9c657b7870bdf0cb...
VECTORS WRITTEN: tests\rev\p45_agent57_vectors
  bcs_system_default.sav 1769 4bc2ebdeb2ec01d3b429e6a065b3fe0643d79061bf44d115fc489a2f55824b2a
  bcs_system_culture_v3_enus.sav 1869 d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071
  bcs_system_v3_utf16_ja.sav 1871 681964339fd55bec5e6384a3947780d6b4488f14259fd0cb9bcd98c8b47770a7
  ... (12 vectors total; full hashes in docs/rev/p45_agent57_system_save.md)

python -m unittest tests.rev.test_p45_agent57_system_save -v
Ran 21 tests in 0.739s
OK
```

Also verified:
- `python -m json.tool analysis\rev\p45_agent57_system_save.json` → JSON OK.
- Probe `--check` with a nonexistent `--exe` returns 0 / status `exe_missing`
  without `--require-exe`, and 1 with `--require-exe`.
- Code digests cover 14 ranges including registration/ctor/Initialize/title
  delegate/Deinitialize/delete-language/SaveSystemData/save-language/
  SetLanguageByIndex/NeedsFirstLanguageSelect/new-object helper/config
  globals init. All 0 failures; no codec/capstone needed at runtime.
- Two initially wrong anchor VAs (ctor base-call start instead of call
  instruction) were found by the probe (`0x144d31700`/`0x144d31b70`) and fixed
  to the actual call sites `0x144d31714`/`0x144d31b88`; re-run gave 253/253.

## Handoff / Next steps

- **Done / covered:** `BCS_SystemSaveGame` descriptor/registration/ctor/wire
  layout, SystemData save/load/delete flow, `BCS_UserSettingsSubsystem`
  registration/ctor/vtable/function-table, `LastWindowTitle` config-only
  GameUserSettings.ini path with literal/section/key addresses, config global
  mapping, deterministic codec + vectors.
- **Owner (agent-54):** fold as addendum or link in `docs/rev/save_dossier.md`
  / `analysis/rev/save_functions.json`; note corrections (LastWindowTitle
  config-only, `0x148842fc0`=Game.ini, 2 SystemSaveGame descriptors only,
  writers set SaveDataVersion=1 vs captures=3, trailer GUID flag aligned with
  agent-11). My branch `agent-57/help-p45` has only additive files.
- **Agent-51/52 (p12/p73):** align `LastWindowTitle` as INI config key (not
  save property); consider SystemSaveGame vectors for cross-codec conformance;
  align trailer GUID flag=1+16-byte FGuid with agent-11; keep strict/tolerant
  policies clearly labelled host-only.
- **Agent-12:** your live-verified INI codec is authoritative for full
  GameUserSettings.ini behaviour; this slice's INI helper is a minimal
  fixed-section host helper (documented divergences: non-UTF-8 rejected vs
  live line-drop; no SaveConfig reorder/duplicate-key rewrite).
- **Open items:** (1) exact title-text formula in `0x144dbcc90` and startup
  helper semantics `0x141280120`/`0x14126fef0`/`0x141273f70`; (2) exe-side
  upper-bound check on SystemSaveGame `SaveDataVersion` (if any) not located —
  host 0..3 gate is HOST-POLICY; (3) post-class leading byte semantics remain
  agent-11's bounded-static blocker at `0x14145f4cc`.

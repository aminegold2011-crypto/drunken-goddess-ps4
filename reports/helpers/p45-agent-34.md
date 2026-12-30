# p45 helper (agent-34) — engine-level `UGameUserSettings` config / INI layer

## Summary

Independent helper slice for p45 covering the **engine-level
`UGameUserSettings` INI / configuration layer** of the original shipping
Windows executable. This is disjoint from the p45 owner's save/profile/settings
dossier and from GVAS, BCS reflection, and live INI parser work; agent-53's
published live capture is used only as an external cross-check.

Delivered on branch `agent-34/help-p45`:

- `tools/rev/p45_agent34_probe.py` — standalone pefile + capstone probe that
  verifies the exe fingerprint, ANSI/UTF-16LE string anchors, parent and BCS
  vtables, the 92-entry reflection thunk table, 14 engine-layer functions, and
  the bootstrap gate/defaults control flow. Optional `--ini` check validates a
  real `GameUserSettings.ini` capture.
- `analysis/rev/p45_agent34_engine_settings.json` — generated evidence
  (`p45_agent34_engine_settings_v1`), 217/217 checks passing with the capture.
- `docs/rev/p45_agent34_engine_settings.md` — dossier of recovered addresses,
  path composition, class-name indirection, Version==5 gate, fullscreen
  normalisation, desktop fallback, defaults, and vtable/thunk mapping.
- `tests/rev/p45_agent34_vectors/policy_vectors.json` — 15 bootstrap vectors
  and 8 path vectors encoding the recovered rules.
- `tests/rev/p45_agent34_vectors/GameUserSettings.capture.ini` — LF-normalised
  verbatim copy of agent-53's runtime 640x360 capture (canonical CRLF SHA-256
  `f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7`).
- `tests/rev/test_p45_agent34_engine_settings.py` — stdlib `unittest` suite:
  11 tests, all passing on this VM (including re-running the probe CLI against
  the shipping exe); the live-exe test skips cleanly where the exe is absent.

No owner files were modified and no original game binaries/assets are
committed.

## Findings

### Exe identity and anchors (Confirmed exe)

Shipping exe: size `151,393,064` bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`. The probe checks `.text` (`0x140001000..0x1468f0bac`), `.rdata`
(`0x1468f1000..0x14862bdec`) and `.data` (`0x14862c000..0x148b738e8`).

34 anchors are checked with exact encoding. Notably `/` (`0x146939da4` and
`0x1469372b4`), `Config/` (`0x146939df0`), `Saved` (`0x146957be8`),
`-saveddirsuffix=` (`0x14695b7c0`) and the INI keys are **UTF-16LE**, while
`Engine` (`0x146956128`), `GameUserSettings` (`0x146956150`), `Windows`
(`0x14693da20`), `.ini` (`0x146955e74`), `WindowPositions` (`0x146ef3018`) and
`/Script/Engine.Engine` / `/Script/Engine.GameUserSettings`
(`0x146eec058`/`0x146eec070`) are **ANSI** single-byte strings.

### Config path composition (Confirmed exe; live path confirmed runtime)

- Config filename globals (runtime-initialised during startup, not fixed disk
  data): `0x148842f10` = `"Engine"` (written at `0x141289797..0x1412897eb`),
  `0x148842fd0` = `"GameUserSettings"` (written at
  `0x141289923..0x141289973`). `GConfig` slot `0x148838da8`; `GameEngine` global
  `0x148808418`.
- `ProjectSavedDir` (`0x1412d3fd0`) = `<base>Saved[_<sanitised-suffix>]/`.
  `-saveddirsuffix=` is parsed from the command line, sanitised against
  `_0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz`
  (`0x14695b740`) by character deletion (`0x141176ec0`, memmove + decrement),
  and appended as `_suffix` only when non-empty (`cmp ecx,1 / jle`).
- `ConfigDir` (`0x1411947c0`, cached in `0x14880bc68`) appends wide `Config/`
  (`0x141189410`).
- `LoadSettings` (`0x142890ae0`) and `SaveSettings` (`0x14289afd0`) build
  `ConfigDir + "Windows" + "/" + <GameUserSettings> + ".ini"`, i.e.
  `<base>Saved[_suffix]/Config/Windows/GameUserSettings.ini`, matching the live
  path `%LOCALAPPDATA%\PUKEY_GODDESS_SHOT_TRICK\Saved\Config\Windows\GameUserSettings.ini`.

### Class-name indirection and Version==5 gate (Confirmed exe)

`0x142895750` is the static engine bootstrap helper, unrelated to the UObject
`LoadSettings` virtual; a full `.text` scan for direct `E8` callers finds
exactly one: `0x144469513` inside startup function `0x1444692fa`
("System settings and cvar init").

Sequence:

1. `0x14288fbd0(0)` performs lazy `GConfig` setup.
2. Builds section `"/Script/Engine.Engine"` (`0x146eec058`) and default class
   `"/Script/Engine.GameUserSettings"` (`0x146eec070`).
3. Reads `[/Script/Engine.Engine] GameUserSettingsClassName` (`0x146eec090`)
   via `0x141287620` from the **Engine** config file global `0x148842f10`,
   with the default class pre-initialising the out FString.
4. For all subsequent reads, the section argument is the resolved class-name
   string data pointer when non-empty (`cmp dword [rsp+0x48], r15d` /
   `cmovne rdx, qword ptr [rsp+0x40]`), otherwise the empty wide literal at
   `0x146922a20`; the config file argument is the **GameUserSettings** global
   `0x148842fd0`.
5. Reads `Version` (`0x146957c18`) via GetInt into a zero-initialised local and
   gates at `0x142895839`: `test al,al; je 0x142895a44` and
   `cmp dword [rsp+0x54],5; jne 0x142895a44`. On failure all remaining reads
   are skipped (including the trailing `bUseHDRDisplayOutput` read placed just
   before the merge point).
6. On `Version==5`, reads in order: `bUseDesktopResolution` (Bool, default
   false), `FullscreenMode` (Int, default 1), `ResolutionSizeX` (Int, default
   from global dword `0x14891f288`), `ResolutionSizeY` (Int, default from global
   dword `0x14891f28c`), `DisplayID` (String, default empty),
   `DisplayIndex` (Int, default -1), `bUseHDRDisplayOutput` (Bool, default
   false).
7. Fullscreen normalisation at `0x1428958a5..0x1428958bb`: raw `0 -> 0`,
   `1 -> 1`, any other value `-> 2` (including negative values).
8. Desktop fallback branch condition at `0x142895966..0x14289598e`:
   `bUseDesktopResolution == true && ResolutionSizeX == 0 && ResolutionSizeY == 0 && normalised FullscreenMode != 2`.
   On true it enumerates displays via `0x1415b5ff0`/`0x1415aa060`, uses the
   selected display rect (`+0x30`/`+0x34`) or primary rect fallback, frees the
   list with `0x14159e000`, then calls `0x143058c60(displayIndex)` and
   `0x1430570b0(width, height, fullscreenMode)`; if the original `cl` argument
   (`r14b`) is set it first calls `0x14283dca0`. Also handles cached
   `r.HDR.EnableHDROutput` (`0x146f11800`) via GameEngine vtable `+0xe0` and
   calls `0x141f7d680(..., 0x3000000, ...)` when `0x1430c7c80()` is true.

**Capture gap found:** agent-53's live `GameUserSettings.ini` places
`Version=5` in `[/Script/Bacchus.BCS_GameUserSettings]` (line 46), contains no
`[/Script/Engine.Engine]` section and no `GameUserSettingsClassName` key. This
is only consistent with the two-file indirection if the live `Engine.ini`
contains `[/Script/Engine.Engine] GameUserSettingsClassName=/Script/Bacchus.BCS_GameUserSettings`.
The `Engine.ini` capture is the missing artefact for a complete live proof of
this indirection on the BCS subclass; until captured the class-name value
`/Script/Bacchus.BCS_GameUserSettings` is **Inferred** from the capture, while
the indirection mechanism itself is **Confirmed exe**.

### Config getters (Confirmed exe)

- `0x141287620` (GetString): logs tag `GetString` `0x146955ec8`, calls
  `0x141280f50`, uses `AcquireSRWLockShared`/`ReleaseSRWLockShared`; callers
  pre-initialise out with the default, and on miss leave it untouched.
- `0x141285720` (GetInt): calls GetString then `_wtoi` via IAT `0x1468f2768`.
- `0x141284ab0` (GetBool): calls GetString then `0x1412a9d10`.
- `0x141280120` references `FindBranch` (`0x146955e80`) and is used with
  `0x14127d890` by `ValidateSettings`; `0x141285090` handles `%sINI=`
  (`0x1469560f8`) command-line INI overrides.

### Vtable, BCS overrides, and reflection thunks (Confirmed exe)

Parent vtable `0x146f10d60` slots verified: `+0x2a0=0x142875ca0`,
`+0x2a8=0x1428751a0`, `+0x2b0=0x14288dbe0`, `+0x2b8=0x1428791f0`,
`+0x2c0=0x14289ba50`, `+0x2c8=0x142884220`, `+0x2d0=0x14288daf0`,
`+0x2d8=0x1428a1f90` ValidateSettings, `+0x2e0=0x142890ae0` LoadSettings,
`+0x2e8=0x14289afd0` SaveSettings, `+0x2f0=0x14289a1d0`,
`+0x318=0x14289c640` SetToDefaults, `+0x320=0x142883190`,
`+0x330=0x14289acc0`, `+0x338=0x142875160`, `+0x340=0x14113cb30`,
`+0x348=0x14288e8a0` (`cmp dword [rcx+0xec],5; sete al; ret`),
`+0x350=0x1428a1d50` (`mov dword [rcx+0xec],5; ret`), `+0x358=0x142883420`.

BCS-derived vtable `0x147906290` overrides `+0x2a0=0x144d18570`,
`+0x2a8=0x144db6f80`, `+0x2d8=0x144db8e50`, `+0x2e8=0x144d19b70`,
`+0x358=0x144db75b0`; it inherits parent `+0x2e0` (LoadSettings) and `+0x318`
(SetToDefaults). BCS ValidateSettings calls parent `0x1428a1f90`; BCS
SaveSettings calls parent `0x14289afd0`. `.rdata` pointers `0x147906568`
(`0x144db8e50`, `+0x2d8`) and `0x147906578` (`0x144d19b70`, `+0x2e8`) both
resolve to the `0x147906290` base.

Reflection table `0x146f110c0` holds 92 `{name_ptr, thunk_ptr}` entries; all 92
are recorded in the JSON. The 15 core thunk->slot edges include LoadSettings
idx 56 `0x1425d71c0` -> `call [rax+0x2e0]` at `0x1425d7235`, SaveSettings idx
60 `0x1425d7250` -> `jmp [rax+0x2e8]` at `0x1425d7268`, ValidateSettings idx
91 `0x14263d370` -> `jmp [rax+0x2d8]` at `0x14263d388`, SetToDefaults idx 86
`0x1425de050` -> `jmp [rax+0x318]` at `0x1425de068`.

### Virtual behaviour (Confirmed exe)

- `LoadSettings` `0x142890ae0` (237 insns): config cache slots `+0x30`/`+0x48`,
  calls `0x14288fbd0`, `0x141457c90`, `0x142d800f0`, `0x142872c90`, builds the
  INI path, calls `0x14145e770`, and calls vtable `+0x2b8` ConfirmVideoMode;
  references `r.FullScreenMode` (`0x14692e7d8`). No GVAS involvement.
- `SaveSettings` `0x14289afd0` (134 insns): `0x142d8e980`, FName
  `WindowPositions` via `0x141303e40`, `0x141474750`, `0x14288fbd0`, config
  cache `+0x30`/`+0x48`, `0x14145a6c0`, `0x14145e770`, same INI path.
- `ValidateSettings` `0x1428a1f90` (141 insns): if `+0x348` false calls
  `+0x2e0` LoadSettings(dl=1), rechecks `+0x348`, calls `+0x318` SetToDefaults;
  writes flags `+0x28`/`+0x29`; finds branch for FName `GameUserSettings`
  (`0x141304350`, string `0x146956150`), calls `0x141280120`/`0x14127d890`,
  calls LoadSettings again. Then if `+0x88`/`+0x8c` are not both > 0 unsigned,
  calls `0x14289bd50` with fallback pair from `0x1486d0138`/`0x1486d013c`
  (writes pair, clears `+0x100`, updates `+0x30` via vtable `+0x320` or clamps
  to `max(old, 0.0f)`). Copies `+0xb0 -> +0xb4`, `+0x88/+0x8c -> +0x90/+0x94`,
  `+0xc0 -> +0xd8`, `+0xd0 -> +0xe8`; if FullscreenMode==1 calls
  `0x1428832a0` twice; copies `+0x104/+0x10c -> +0x110/+0x114`; clears `+0x14c`
  when `+0x340` (SupportsHDRDisplayOutput) is false while `+0x14c != 0`;
  copies `+0xf0 -> +0xf4`; tail `jmp [rax+0x350]` writes Version 5 at `+0xec`.
- `SetToDefaults` `0x14289c640` (157 insns): writes `+0x98` qword -1, `+0xb0`
  =1, `+0xf8`=0, `+0x100`=0, `+0x104`/`+0x110`=1280, `+0x10c`/`+0x114`=720,
  `+0x118`/`+0x11c`/`+0x120`/`+0x124`=-1.0f, `+0x148`=1.0f, `+0x150`=1000,
  `+0x154`/`+0x158`=203.0f, `+0x88/+0x8c/+0x90/+0x94` from runtime global pair
  `0x14891f288`, clears arrays/string `+0xc0`, writes `+0xd0=-1`, copies
  `+0xc0 -> +0xd8` and `+0xd0 -> +0xe8`, lazily reads `r.FullScreenMode` into
  `+0xb8`, checks `nullrhi`, clears `+0x29/+0x14c/+0x15c`. The live capture
  matches the exported names/defaults (`HDRDisplayOutputNits=1000`,
  `HDRPaperWhiteNits=203.000000`, `HDRUILuminanceNits=203.000000`,
  `DesiredScreenWidth/Height=1280/720`, benchmark sentinels -1/1).

## Changes

Added only helper-owned files on `agent-34/help-p45`:

- `tools/rev/p45_agent34_probe.py` (executable-style Python probe, verification
  groups: exe, anchors, vtable, thunks, functions, flow, optional capture).
- `analysis/rev/p45_agent34_engine_settings.json` (generated evidence).
- `docs/rev/p45_agent34_engine_settings.md` (dossier).
- `tests/rev/p45_agent34_vectors/policy_vectors.json` (vectors).
- `tests/rev/p45_agent34_vectors/GameUserSettings.capture.ini` (agent-53
  runtime capture fixture, LF-normalised, with attribution).
- `tests/rev/test_p45_agent34_engine_settings.py` (11 tests).
- `reports/helpers/p45-agent-34.md` (this report).

No changes were made to `analysis/rev/save_functions.json`,
`docs/rev/save_dossier.md`, `tools/rev/p45_save_probe.py`, `tests/rev/p45_vectors/`,
`reports/tasks/p45.md`, other agents' reports, or `main`.

## Verification

Commands run from `C:\dgps4-a34\repo` (Windows, Python 3.12.10, pefile
2024.8.26, capstone 5.0.7):

1. `python tools\rev\p45_agent34_probe.py --check --ini tests\rev\p45_agent34_vectors\GameUserSettings.capture.ini`
   -> `p45_agent34_probe: exe_sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 anchors=34 thunk_table=92 functions=14 checks=217/217 status=pass`;
   `capture: raw_bytes=1860 raw_sha256=cbb62c6ead01f116e5deb1d68853fff12c0e9b6c3f147e8ac7bae24274fb8eee canonical_bytes=1932 canonical_sha256=f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7`.
2. `python tools\rev\p45_agent34_probe.py --check --no-write` ->
   `checks=207/207 status=pass` (without capture).
3. `python tests\rev\test_p45_agent34_engine_settings.py -v` ->
   `Ran 11 tests ... OK`: 3 policy-vector tests (15 bootstrap + 8 path vectors),
   2 capture fixture tests, 5 evidence JSON tests, and 1 probe CLI re-run with
   live exe + capture.
4. Independent checks used during recovery (capstone disassembly of
   `0x142895750`, `0x142890ae0`, `0x14289afd0`, `0x1428a1f90`, `0x14289c640`,
   `0x14289bd50`, `0x14288fbd0`, `0x1412d3fd0`, `0x1411947c0`, `0x141163bd0`,
   `0x141176ec0`, `0x14115eb50`, `0x141161ee0`, plus vtable pointer scans and
   thunk table decode) produced the anchors and control-flow bytes asserted by
   the probe. A mid-work correction fixed an earlier wrong assumption that
   `Config/` and `/` were ANSI; the bytes at `0x146939df0`/`0x146939da4` are
   UTF-16LE, as asserted.

What worked: probe is deterministic and re-runnable from the committed script;
all 217 checks passed with the live capture; the policy oracle matched all 15
bootstrap and 8 path vectors; capture canonical CRLF digest matched agent-53's
published digest exactly.

What did not work / limits: no live `Engine.ini` was available, so the BCS
class-name value and empty-`GameUserSettingsClassName` behaviour remain
inferred; base directory providers `0x1412c8230`/`0x14119ff30` were not fully
decoded; the probe requires the original exe (not committed) and skips the CLI
test on machines without it.

## Handoff / Next steps

- Owner agent-54 delivered the owner p45 files at `agent-54/p45@3654f3a`
  while this helper branch was finishing. Owner can still fold sections 2-4 of
  `docs/rev/p45_agent34_engine_settings.md` and the JSON evidence into the p45
  dossier as an addendum: engine config path composition, Engine-file
  class-name indirection, Version==5 pre-load gate, FullscreenMode
  normalisation, desktop-resolution fallback predicate, and the vtable/thunk
  address map.
- Peers agent-52/agent-51/agent-53: the two-file section indirection explains
  why `Version=5` is written under the BCS section in the live INI while the
  bootstrap reads it from the class-name-resolved section in the
  `GameUserSettings` config file. Please capture
  `%LOCALAPPDATA%\PUKEY_GODDESS_SHOT_TRICK\Saved\Config\Windows\Engine.ini` (or
  the equivalent log of `[/Script/Engine.Engine] GameUserSettingsClassName`) in
  the next live run to close the remaining inferred link.
- Next probe if needed: decode `0x1412c8230`/`0x14119ff30` for `-saveddir=`
  override semantics and runtime-test `GameUserSettingsClassName=` empty value
  against the bootstrap's empty-section branch.
- Reproduce with:
  `python tools\rev\p45_agent34_probe.py --check --ini tests\rev\p45_agent34_vectors\GameUserSettings.capture.ini`
  and `python tests\rev\test_p45_agent34_engine_settings.py -v`.

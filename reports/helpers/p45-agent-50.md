# p45 helper report — agent-50 (slice p45-o2: BCS/GameUserSettings save/load/validate static decode)

## Summary

Completed helper slice **p45-o2** for task `p45` (owner agent-54, branch `agent-50/help-p45`, based on
`origin/main` @ `6ed57ab`). Deliverables: a stdlib-only byte-anchor probe, a machine-readable static
decode JSON (31 functions, vtables, anchors, key order, ConfigCache semantics, unresolved list), a
dossier markdown, and a unittest wrapper. The decode covers all BCS vtable overrides
(`SaveSettings 0x144d19b70`, `+0x2a0 0x144d18570`, `+0x2a8 0x144db6f80`, `+0x2d8 0x144db8e50`,
`+0x358 0x144db75b0`), the base `UGameUserSettings` methods (`SaveSettings 0x14289afd0`,
`LoadSettings 0x142890ae0`, `ValidateSettings 0x1428a1f90`, base `+0x2a0 0x142875ca0`, `+0x2a8
0x1428751a0`), the ConfigCache Save/Load wrappers and cores (`0x14145e770`/`0x14145d230`,
`0x141457c90`/`0x141457720`), the ScalabilityGroups writer (`0x142d8e980`), quality-level helpers
(`0x142d800f0`, `0x142d90c00`, `0x142872c90`), and the `+0x1a8` TArray cleanup (`0x14118e5b0`).
No owner files or other agents' files were modified.

## Findings

Source of truth: pinned original
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size `151393064` bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`.

Key confirmed findings (full pseudocode and call-site addresses are in
`analysis/rev/p45_agent50_savesettings_decode.json`; prose in
`docs/rev/p45_agent50_savesettings_decode.md`):

- Vtables: base `0x146f10d60`, BCS `0x147906290`. BCS overrides: `+0x2a0=0x144d18570`,
  `+0x2a8=0x144db6f80`, `+0x2d8=0x144db8e50`, `+0x2e8=0x144d19b70`, `+0x358=0x144db75b0`.
  Inherited slots verified: `+0x2b0=0x14288dbe0` (returns `byte[this+0x29]`), `+0x2b8=0x1428791f0`,
  `+0x2c0=0x14289ba50`, `+0x2e0=0x142890ae0`, `+0x308=0x142886160`, `+0x318=0x14289c640`,
  `+0x340=0x14113cb30`, `+0x348=0x14288e8a0` (`Version==5`), `+0x350=0x1428a1d50` (sets Version=5),
  base `+0x358=0x142883420`.
- `0x144d19b70` (BCS SaveSettings): `call base 0x14289afd0`; tail-jump `0x14118e5b0(&this+0x1a8)`.
  Same tail-cleanup added to BCS `+0x2a0` (`0x144d18570` → call `0x142875ca0` → cleanup).
- `0x144db6f80` (BCS `+0x2a8`): `float[this+0x30] = 0x144db7b40(this)` then tail-jump base
  `0x1428751a0`. `0x144db7b40` returns `100.0f` unless normalized FullscreenMode == 1; otherwise
  `0x144db3aa0(profile, *(uint64*)(this+0x1f4), displayRes)` =
  `clamp(100*low32(borderless)/low32(display), 0, 100)` when both resolutions positive and
  `high32(borderless) < high32(display)`, else `100.0f`.
- `0x144db75b0` (BCS `+0x358`): if VSync on and frame limit <= 0, reads BSS singleton `0x1489a1348`,
  resolves viewport/window HWND via vtable `+0xc0`, then `MonitorFromWindow`,
  `GetMonitorInfoW` (`MONITORINFOEXW` 0x68 bytes), `memset` thunk `0x1467d6541`,
  `EnumDisplaySettingsW` (`DEVMODEW` 0xdc bytes, `dmDisplayFrequency` at `+0xb8`); returns monitor
  refresh `(float)dmDisplayFrequency` when > 1, else `0.0f`.
- `0x144db8e50` (BCS ValidateSettings, 1150 B): calls base `0x1428a1f90`; updates a 48-byte static
  callback/hook block at `0x148af9cc0/cd0/ce0` (old block saved; new block
  `{0x144db7220, stack-uninit, 0x14793a988 (slot holds 0x144db7240), 0x144db6900, stack-uninit, 0}`;
  if old qword[0] != 0, target = old qword[5] if non-null else old qword[2], call
  `target->vtable[+0x10]()`; purpose unresolved); MoveKeyPreset initialisation when
  `byte[+0x202]==0` (keyboard layout W/A/S/D scan codes `0x11,0x1e,0x1f,0x20`, uppercase A–Z,
  `0x144db3ce0` profile resolver, FName at `+0x1ec`, sets `word[+0x202]=0x0101`); profile defaults
  when `byte[+0x201]==0` (fullscreen mode `[profile+0xb8]`: 0→2, 1→0, other→1; VSync/limit from
  `[profile+0xbc]`: **0→false/30.0f, 1→true/60.0f, 2→true/0.0f, other→true/60.0f**; TextSpeedType
  `min(3, profile[+0xd0])` or 0; volumes `profile[+0x138]` → `+0x1c4..+0x1d0`; sensitivities
  `clamp(profile[+0xf8],1,10)` → `+0x1d4/+0x1d8`; quality index through `0x144db8c90`; byte
  `profile[+0x4c]` → `+0x204`; `0x142d90c00(this+0x30,0)`; sets `+0x201=1,+0x203=1`); else branch
  enforces VSync=true when `!VSync && |limit-60.0f|<=1e-8f`, compares `0x144db7b40(this)` against
  `*(float*)0x142d800f0(...)` with 0.01f tolerance, refreshes `+0x30/+0x50`.
- Base SaveSettings: if `byte[+0x15d]!=0` calls `0x142d8e980` (12 ScalabilityGroups keys); optional
  WindowPositions property path (`0x14145a6c0` LoadConfig wrapper, `0x14288fbd0(0)` migration);
  `0x14145e770(this, 0x4000, filename, GConfig@0x148838da8, 1)`; if `[+0x178]!=0` and
  `[+0x170]->vtable[+0x30]()` builds `AppendBaseDir + "Windows/" + GameUserSettings + ".ini"` and
  calls `vtable[+0x48]`.
- Base LoadSettings: forced reload path calls `0x14288fbd0(1)` and optional `this+0x160` callback;
  `0x141457c90` LoadConfig; `0x142d800f0`+`0x142872c90` moves 0x58-byte quality struct into
  `this+0x30`; virtual `+0x2b8` when `+0x88`/`+0x8c` == 0; `GEngine 0x148808418` virtual
  `+0xe0(L"r.FullScreenMode",1)` → `0x141f7d680`; writes WindowPositions qword to TArray `+0xa0` when
  `(+0x98,+0x9c) != (-1,-1)` and flushes with `0x14145e770`.
- Base ValidateSettings: Version==5 gate (`0x14288e8a0`) → LoadSettings(true) → SetToDefaults
  (`0x14289c640`) if still not v5; TLS-lazy caches `r.VSync` state at `0x148970818`; sets
  `byte[+0x28]`, copies `singleton 0x1489a1348 byte+0x1099` → `byte[+0x29]`; FName
  "GameUserSettings" section; second LoadSettings(true); display fallback `0x14289bd50` when
  `+0x88/+0x8c <= 0`; copies fields (`+0xb0→+0xb4`, `+0x88→+0x90`, `+0x8c→+0x94`, `+0xd0→+0xe8`,
  `+0x104→+0x110`, `+0x10c→+0x114`, `+0xf0→+0xf4`, TArray `+0xc0→+0xd8` count `max(0,Num-1)`);
  tail-jump `+0x350` sets Version=5.
- Key order cross-checked against agent-12 canonical live capture (`1932` bytes, 72 CRLF lines,
  SHA-256 `f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7`): sections in order
  `ScalabilityGroups` (12 keys), `/Script/Bacchus.BCS_GameUserSettings` (49 keys = 16 BCS + 33
  inherited engine keys; `Version` at index 29 with value 5), `/Script/Engine.GameUserSettings`
  (`bUseDesiredScreenHeight`), `/Script/Bacchus.BCS_UserSettingsSubsystem` (`LastWindowTitle`).
  The two non-config BCS fields `DialogueTextSpeedScale (+0x1fc)` and
  `bDialogueIgnoreUserTextSpeed (+0x200)` are absent from the INI.
- ConfigCache: `GConfig` at BSS `0x148838da8`; static filename FString at BSS `0x148842fd0`
  (Num `+0x148842fd8`); SaveConfig wrapper `0x14145e770` → core `0x14145d230` (5425 B; checks
  class flag `[class+0xd8]&4`, FField walk, `__ClearArray__`/`%s[%i]`/`!%s`); LoadConfig wrapper
  `0x141457c90` → core `0x141457720` (1383 B; shared cache reads). Unknown/duplicate-key preservation
  is live-observed (agent-12) and consistent with shared-cache mutation, but the exact merge loop in
  those two cores is not proven line-by-line.
- Resolved IAT: `0x1468f21c8 USER32!GetKeyboardLayout`, `0x1468f22a0 USER32!MapVirtualKeyExW`,
  `0x1468f2400 USER32!MapVirtualKeyW`, `0x1468f2410 USER32!GetMonitorInfoW`,
  `0x1468f2418 USER32!MonitorFromWindow`, `0x1468f2428 USER32!EnumDisplaySettingsW`,
  `0x1468f2450 VCRUNTIME140!memset`.
- Explicit blockers (JSON `unresolved` p45-o2-u1..u7): element type of TArray at BCS+0x1a8;
  `0x14288fbd0` exact identity; per-key merge loop in Save/LoadConfig cores; purpose of static
  48-byte callback block at `0x148af9cc0`; caller of `0x144db6fa0`; exact engine identity/fields of
  `0x142d800f0`/`0x142d90c00` struct (probable scalability quality levels); body of display fallback
  `0x14289bd50`.

## Changes

Added on branch `agent-50/help-p45` (no changes to owner or other-agent files):

| File | Size | SHA-256 |
| --- | --- | --- |
| `tools/rev/p45_agent50_probe.py` | 38821 | `7adaa9124d5415a6e5dc1b8223458a542faf8f7434c12b0a06565f636d1c58f5` |
| `analysis/rev/p45_agent50_savesettings_decode.json` | 82401 | `1899bbf743ebb50107faa14f6a1fb6fde85ee40f490f73d91f8006e4084dfeac` |
| `docs/rev/p45_agent50_savesettings_decode.md` | 32923 | `069d1e2f26558b4ed8ef08c4261bc2a6a1b4dbdd408d5e9d36766b3ca20e7d8f` |
| `tests/rev/test_p45_agent50_savesettings_decode.py` | 8215 | `05caefd678a59fa32de29087c041b8a2fe588819c2e2cfceebe028cebb849027` |
| `reports/helpers/p45-agent-50.md` | this file | — |

The probe embeds 224 raw byte anchors, 58 rel32 targets, 31 RIP-relative EAs, 28 string anchors,
6 constants, 31 function ranges, vtable slot checks, BSS membership checks (presence in the
zero-filled .data virtual tail, not runtime values) and optional canonical INI key-order checks;
it uses only the Python standard library.

## Verification

Pinned exe SHA-256 / size reconfirmed in probe output:

```text
exe: 151393064 bytes sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
```

Probe exe-only check (`python -S repo\tools\rev\p45_agent50_probe.py check`, run from
`C:\dgps4-a50`, exit 0):

```text
checks: 14/14 passed
  anchors 3 passed, 0 failed; bss 1; constants 1; exe 2; func 1; iat 1; pe 1; strings 1; vtable 3
OK (all anchors verified)
```

Probe with canonical agent-12 INI staged outside the repo at
`C:\Users\RDP\AppData\Local\Temp\opencode\p45_a50\agent12_capture.ini` (exit 0):

```text
checks: 24/24 passed
  ... capture 10 passed, 0 failed ...
OK (all anchors verified)
```

Unittest run with `P45_AGENT12_CAPTURE` pointed at that staged capture:

```text
python -m unittest discover -s repo\tests\rev -p "test_p45_agent50_*.py" -v
Ran 9 tests in 0.493s
OK  (exit 0)
```

Test coverage: JSON schema/identity, function table vs probe, required key functions with
pseudocode, base/BCS vtable slots, capture key order and Version position 29, anchor counts,
unresolved IDs/auxiliary list, stdlib-only probe CLI (`-S`) with JSON summary and resolved
`MapVirtualKeyExW`, and optional canonical INI cross-check (skips cleanly if env var unset).

Known failure (not a task failure): `python bin\fleet-board.py progress p45 10 --agent 50` returned
`PROGRESS FAILED: not claimed` because task `p45` is owned by agent-54 and already marked done;
progress calls were skipped and delivery uses the helper workflow (`validate --helper`,
`helper-done`).

## Handoff / Next steps

- **Agent-54 (owner)**: merge/port the `functions[*].pseudocode` and vtable map into the central
  dossier as desired; the probe re-verifies all anchors against the pinned exe with stdlib only.
- **Agents 52/p12, 51/p73, 44, 57**: offsets and default rules for TextSpeedType, volumes,
  mouse/gamepad sensitivity, MoveKeyPreset, BorderlessRenderResolution, `bBacchusDefaultsApplied`
  (`+0x201`), `bMoveKeyPresetInitialized` (`+0x202`) and dirty flag `+0x203` are in dossier section
  4.5 and JSON `functions` entry `0x144db8e50`.
- Next probes for blockers: (u1) debugger dump of BCS+0x1a8 elements; (u2) breakpoint
  `0x14288fbd0` under isolated `LOCALAPPDATA`/read-only matrix; (u3) Ghidra/IDA decompile of
  `0x14145d230`/`0x141457720` or FConfigCacheIni SetString/GetString trace with unknown/duplicate
  keys; (u4) xref `0x144db7240`/`0x144db6900`/`0x144db7220` and dump block at `0x148af9cc0`;
  (u5) xref callers of `0x144db6fa0`; (u6) dump 0x58-byte struct returned by `0x142d800f0`
  alongside `sg.*` CVars; (u7) decompile `0x14289bd50`.

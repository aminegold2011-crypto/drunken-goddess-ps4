# p45-o2 — BCS_GameUserSettings Save/Load/Validate static decode (agent-50)

Status: **helper deliverable complete for slice p45-o2**. Static evidence comes from the pinned
original Windows shipping executable; behaviour is cross-checked against the canonical live INI
capture committed by agent-12 on `origin/agent-12/help-p45` (not re-committed here). All
addresses are image VAs (image base `0x140000000`).

Artifacts of this slice:

| Artifact | Purpose |
| --- | --- |
| `tools/rev/p45_agent50_probe.py` | stdlib-only PE parser + byte-anchor verifier (no capstone needed at runtime) |
| `analysis/rev/p45_agent50_savesettings_decode.json` | machine-readable decode: 31 functions, vtables, 224 byte anchors, 58 rel32 targets, 31 RIP EAs, 28 string anchors, 6 constants, key order, ConfigCache semantics, unresolved list |
| `docs/rev/p45_agent50_savesettings_decode.md` | this dossier |
| `tests/rev/test_p45_agent50_savesettings_decode.py` | unittest wrapper around the probe and JSON invariants |

## 1. Source of truth and tooling

- Executable: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  - size `151393064` bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  - image base `0x140000000`; PE sections: `.text` VA `0x140001000` vsize `0x68efbac` raw `0x600`; `.rdata` VA `0x1468f1000`; `.data` VA `0x14862c000` vsize `0x5478e8` rawsize `0x1cb600` (raw end `0x1487f7600`; everything above is zero-filled BSS tail in the file image); `.pdata` VA `0x148b74000`; `.reloc` VA `0x1491a0000`.
- Static disassembly: Python 3 + capstone 5.0.7 (scratch only; not a deliverable dependency). The committed probe embeds raw byte anchors, rel32 target values, RIP-relative EA values, decoded string bytes, float constants and function ranges, so it re-verifies the pinned exe with the standard library alone.
- Live cross-check: `origin/agent-12/help-p45:analysis/rev/p45_agent12_capture/GameUserSettings.ini` — 1932 bytes, 72 CRLF lines, SHA-256 `f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7`. It is staged read-only outside the repo for probe/test runs and is **not** committed here.

## 2. Vtable map

Base vtable `UGameUserSettings` at `0x146f10d60` (size 0x1a8), BCS vtable at `0x147906290`.

| Slot | Base `0x146f10d60` | BCS `0x147906290` | Notes |
| --- | --- | --- | --- |
| `+0x2a0` | `0x142875ca0` | `0x144d18570` | BCS override: base + tail-call cleanup of `this+0x1a8` |
| `+0x2a8` | `0x1428751a0` | `0x144db6f80` | BCS override: compute borderless percent then base |
| `+0x2b0` | `0x14288dbe0` | inherited | leaf `return byte[this+0x29]` |
| `+0x2b8` | `0x1428791f0` | inherited | called from base LoadSettings when `+0x88`/`+0x8c` == 0 |
| `+0x2c0` | `0x14289ba50` | inherited | `add rcx,0x30; jmp 0x142d904e0` (quality index setter) |
| `+0x2d8` | `0x1428a1f90` | `0x144db8e50` | BCS ValidateSettings override |
| `+0x2e0` | `0x142890ae0` | inherited | LoadSettings |
| `+0x2e8` | `0x14289afd0` | `0x144d19b70` | BCS SaveSettings override |
| `+0x308` | `0x142886160` | inherited | used on singleton `0x1489a1348` in base +0x2a8 |
| `+0x318` | `0x14289c640` | inherited | SetToDefaults |
| `+0x340` | `0x14113cb30` | inherited | conditional clear of byte `+0x14c` in base Validate |
| `+0x348` | `0x14288e8a0` | inherited | leaf `return dword[this+0xec] == 5` (Version==5 predicate) |
| `+0x350` | `0x1428a1d50` | inherited | leaf `dword[this+0xec]=5; ret` |
| `+0x358` | `0x142883420` | `0x144db75b0` | BCS override: effective frame-rate limit / monitor refresh detection |

## 3. Function boundary table (31 functions, verified by probe)

| VA | End | Size | Role | Confidence |
| --- | --- | --- | --- | --- |
| `0x144d19b70` | `0x144d19b8f` | 31 | BCS SaveSettings (`+0x2e8`) | confirmed static + live |
| `0x144d18570` | `0x144d1858f` | 31 | BCS `+0x2a0` override | confirmed static |
| `0x144db6f80` | `0x144db6fa0` | 32 | BCS `+0x2a8` override | confirmed static |
| `0x144db8e50` | `0x144db92ce` | 1150 | BCS ValidateSettings (`+0x2d8`) | confirmed static + live-capture cross-check |
| `0x144db75b0` | `0x144db77ea` | 570 | BCS `+0x358` frame-limit override | confirmed static |
| `0x144db7b40` | `0x144db7bb3` | 115 | borderless percent helper | confirmed static |
| `0x144db3aa0` | `0x144db3af3` | 83 | percent clamp helper | confirmed static |
| `0x144db3ce0` | `0x144db3d95` | 181 | MoveKeyPreset FName resolver | confirmed static |
| `0x144db6fa0` | `0x144db70ef` | 335 | internal display/resolution refresh helper (not a vtable slot) | confirmed static; caller unresolved |
| `0x144db8c90` | `0x144db8d0a` | 122 | apply profile quality index; refresh `+0x50`/`+0x30` | confirmed static |
| `0x14289afd0` | `0x14289b208` | 568 | base SaveSettings (`+0x2e8`) | confirmed static + live |
| `0x142890ae0` | `0x142890df0` | 784 | base LoadSettings (`+0x2e0`) | confirmed static + live |
| `0x1428a1f90` | `0x1428a220a` | 634 | base ValidateSettings (`+0x2d8`) | confirmed static + owner dossier |
| `0x14288e8a0` | `0x14288e8ab` | 11 | Version==5 predicate | confirmed static |
| `0x1428a1d50` | `0x1428a1d5b` | 11 | set Version=5 | confirmed static |
| `0x14289b540` | `0x14289b549` | 9 | SetFrameRateLimit: `float[this+0xf8]=xmm1` | confirmed static |
| `0x14289c970` | `0x14289c974` | 4 | SetVSyncEnabled: `byte[this+0x28]=dl` | confirmed static |
| `0x1428838a0` | `0x1428838be` | 30 | normalize FullscreenMode `+0xb0` (0→0, 1→1, else→2) | confirmed static |
| `0x142883420` | `0x142883429` | 9 | GetFrameRateLimit: `return float[this+0xf8]` | confirmed static |
| `0x14136ccc0` | `0x14136ccc5` | 5 | GetVSyncEnabled: `return byte[this+0x28] != 0` | confirmed static |
| `0x142875ca0` | `0x142875d2e` | 142 | base `+0x2a0` wrapper | partially decoded |
| `0x1428751a0` | `0x142875472` | 722 | base `+0x2a8` display/vsync/frame-limit apply | structure confirmed; helper symbols unresolved |
| `0x141457c90` | `0x141457d16` | 134 | LoadConfig wrapper | structure confirmed |
| `0x14145e770` | `0x14145e8ca` | 346 | SaveConfig wrapper (`flags=0x4000`) | structure confirmed |
| `0x14145a6c0` | `0x14145a6e5` | 37 | LoadConfig property wrapper (`or r9d,9`) | confirmed static |
| `0x14145d230` | `0x14145e761` | 5425 | SaveConfig core (FField walk / GConfig writes) | structure only; merge loop unresolved |
| `0x141457720` | `0x141457c87` | 1383 | LoadConfig core (GConfig cache → UObject) | structure only; merge loop unresolved |
| `0x14118e5b0` | `0x14118e6b8` | 264 | 16-byte-element array cleanup/compaction (BCS `+0x1a8`) | mechanics confirmed; element type unresolved |
| `0x142d8e980` | `0x142d8ed91` | 1041 | ScalabilityGroups writer thunk (12 `sg.*` keys) | confirmed static |
| `0x142d800f0` | `0x142d803be` | 718 | build scalability quality-levels snapshot struct | structure confirmed; engine symbol unresolved |
| `0x142872c90` | `0x142872d8a` | 250 | move 0x58-byte quality struct into `this+0x30` | confirmed static |

Additional call-site-confirmed helpers (not full decodes): `0x142d90c00` (scalability apply/clamp helper), `0x14289bd50` (display/resolution fallback in base Validate), `0x14288fbd0` (Windows user-config migration pass), `0x1428832a0` (display resolution metrics). See JSON `auxiliary_functions`.

## 4. BCS overrides

### 4.1 `0x144d19b70` — BCS SaveSettings (`vtable +0x2e8`), 31 B

```
push rbx; sub rsp,0x20; mov rbx,rcx
call 0x14289afd0            ; base SaveSettings(this)
lea rcx,[rbx+0x1a8]
add rsp,0x20; pop rbx
jmp 0x14118e5b0             ; tail-call array cleanup/compaction on this+0x1a8
```

`0x14118e5b0` treats `this+0x1a8` as a TArray-like header (`Data +0`, `Num +8`, `Max +0xc`,
re-entrancy counter `+0x14`) with 16-byte elements (`ptr +0`, `dword +8`); it scans live elements
through virtual predicates `+0x50`/`+0x28`, removes dead ones via `0x141151930`, and grows capacity
with `0x1411400d0`. The ctor `0x144d0e3f0` leaves `Num=0`, `Max=2`. Element semantic type is
**unresolved** (`p45-o2-u1`).

### 4.2 `0x144d18570` — BCS `+0x2a0` override, 31 B

```
call 0x142875ca0            ; base +0x2a0
lea rcx,[rbx+0x1a8]
jmp 0x14118e5b0             ; same array cleanup
```

Base `0x142875ca0` (partial): constructs a scoped local (`0x142613c10`), calls `0x142875bb0(this, dl)`,
invokes virtual `+0x2a8` (`0x142875ce0`), destroys the local (`0x142615740`), calls
`0x142302eb0(this+0x198, &stack_struct)`, then invokes virtual `+0x2e8` (SaveSettings) and returns
through a stack cookie. Exact semantics of `0x142875bb0`/`0x142302eb0` remain open.

### 4.3 `0x144db6f80` — BCS `+0x2a8` override, 32 B

```
call 0x144db7b40            ; eax/xmm0 = borderless resolution percent
movss [rbx+0x30], xmm0      ; first dword of this+0x30 struct
jmp 0x1428751a0             ; base +0x2a8
```

`0x144db7b40(this)` (115 B):
- If `0x1428838a0(this) != 1` (normalized FullscreenMode != 1) return `100.0f`.
- `profile = (*0x144cec630(0))->field_118` (lazy init `0x1413ee610`).
- `0x1428832a0(this, &metrics)` yields display resolution; calls
  `0x144db3aa0(profile, *(uint64*)(this+0x1f4) /*BorderlessRenderResolution*/, display_qword)`.

`0x144db3aa0` (83 B): if both resolutions have positive low/high 32-bit halves and
`high32(borderless) < high32(display)`, returns
`clamp(100.0f * (float)low32(borderless) / (float)low32(display), 0.0f, 100.0f)`; otherwise
`100.0f` (constant `0x42c80000` at `0x1469263f0`, zero via `xorps`).

### 4.4 `0x144db75b0` — BCS `+0x358` frame-limit override, 570 B

- `if (!GetVSyncEnabled(this)) return GetFrameRateLimit(this);`
- `if (GetFrameRateLimit(this) > 0.0f) return GetFrameRateLimit(this);`
- Only when VSync is on and frame limit <= 0: tries to detect the current monitor refresh rate:
  - Reads BSS singleton `0x1489a1348`; if non-null calls `0x14282da60(0)` for the world and checks it
    against the singleton's world list (`+0x10`: data `+0x30`, count `+0x38`).
  - Acquires a shared reference (`lock cmpxchg` +1 on `dword[obj+8]` via `+0x13e0/+0x13e8`), resolves
    a viewport/window object through `0x1416ec400` (flags 4/8) and calls its vtable `+0xc0` to obtain
    an HWND; releases temporaries with `0x141151540`.
  - `MonitorFromWindow(hwnd, 1)` (`IAT 0x1468f2418`); if non-null:
    `MONITORINFOEXW mi` (cbSize `0x68`) via `GetMonitorInfoW` (`IAT 0x1468f2410`), then
    `DEVMODEW dm` zeroed (`memset` thunk `0x1467d6541` → `IAT 0x1468f2450 VCRUNTIME140!memset`,
    size `0xdc`) and `EnumDisplaySettingsW(device, -1, &dm)` (`IAT 0x1468f2428`); if it succeeds and
    `dm.dmDisplayFrequency > 1`, returns `(float)dm.dmDisplayFrequency` (field at `dm+0xb8`).
  - Otherwise returns `0.0f`.

### 4.5 `0x144db8e50` — BCS ValidateSettings (`vtable +0x2d8`), 1150 B

Confirmed flow (static, cross-checked against live capture):

1. `call 0x1428a1f90` — base ValidateSettings.
2. Static 48-byte block at `0x148af9cc0` / `0x148af9cd0` / `0x148af9ce0` (three xmmwords, BSS).
   The old six qwords are copied to stack; the new block is written as
   `{ 0x144db7220, stack-uninit, 0x14793a988 (that slot holds 0x144db7240), 0x144db6900,
   stack-uninit, 0 }` (the two "stack-uninit" lanes are read by `movaps` from frame slots never
   written earlier in the function; only the qword at `+0x78` is explicitly zeroed before the third
   xmmword store). If the old qword[0] is non-null, the code chooses target = old qword[5] if
   non-null else old qword[2], loads its vtable pointer and calls `[vtable+0x10]`. `0x144db7240`
   returns a pointer to `0x14793a988` and copies a qword into an output struct; `0x144db7220` is a
   thunk that calls `[rdx]`; `0x144db6900` forwards to `0x144db6a00`. Exact purpose of this
   callback/hook block is **unresolved** (`p45-o2-u4`).
3. `if (byte[this+0x202] == 0)` — MoveKeyPreset initialisation (config key
   `bMoveKeyPresetInitialized`):
   - `layout = GetKeyboardLayout(0)` (`IAT 0x1468f21c8`).
   - Scan codes `[0x11, 0x1e, 0x1f, 0x20]` (W/A/S/D): `vk = MapVirtualKeyExW(scan, 1, layout)`
     (`IAT 0x1468f22a0`), fail if 0; `ch = MapVirtualKeyExW(vk, 2, layout)`, fail if 0, <0, or
     `> 0x7f`; if `(uint16)(ch - 0x61) < 0x1a` (ASCII a–z) subtract 0x20 (branchless `sbb/and/sub`);
     append wide char to a local FString via `0x141161b40`. On any failure the local FString is
     freed with `0x1411c4430` and left empty.
   - `profile = (*0x144cec630(0))->field_118`; `out = 0x144db3ce0(profile, &out, &local)`;
     `FName[this+0x1ec] = *out` (MoveKeyPreset).
   - `word[this+0x202] = 0x0101` → `+0x202=1` and dirty flag `+0x203=1`.
   - `0x144db3ce0` (181 B): if candidate Num > 1, scans profile table `[profile+0x128]` (count
     `[profile+0x130]`, stride `0x58`); for entries with name Num > 1 compares via
     `0x1411a8eb0(entry+0x48, in->data)` and returns the entry's first qword (FName at entry+0).
     Fallback returns table entry 0 qword if count != 0 else 0.
4. `if (byte[this+0x201] == 0)` — apply Bacchus profile defaults (config key
   `bBacchusDefaultsApplied`):
   - `mode = profile[+0xb8]`: 0 → `SetFullscreenMode(this, 2)`; 1 → `0`; otherwise → `1`
     (call `0x14289b550`).
   - `profile[+0xbc]`: **0 → VSync false, limit 30.0f; 1 → VSync true, limit 60.0f;
     2 → VSync true, limit 0.0f; other → VSync true, limit 60.0f.**
     Calls `0x14289c970(this, vsync)` and `0x14289b540(this, limit)`.
   - `byte[this+0x1c0] = (profile[+0xd0] > 0) ? min(3, profile[+0xd0]) : 0` (TextSpeedType).
   - `dword[this+0x1c4..0x1d0] = profile[+0x138]` (four sound volumes; xmmword copy).
   - `r12 = clamp(profile[+0xf8], 1, 10)`; `dword[this+0x1d4] = dword[this+0x1d8] = r12`
     (mouse/gamepad sensitivity).
   - `0x144db8c90(this, profile[+0x48])`: if `0 <= idx < profile[+0x40]`, calls virtual `+0x2c0`
     (`0x14289ba50` → quality setter) with `profile->table_38[idx]`, sets `dword[this+0x50]` from
     `profile[+0x84]`, refreshes `this+0x30` via `0x144db7b40`.
   - `byte[this+0x204] = profile->byte[+0x4c]`.
   - `0x142d90c00(this+0x30, 0)`; `byte[this+0x201] = 1`; `byte[this+0x203] = 1`.
5. Else branch:
   - `limit = GetFrameRateLimit(this)`; if `!GetVSyncEnabled(this)` and
     `fabs(limit - 60.0f) <= 1e-8f`: `SetVSyncEnabled(this, 1)` and `byte[this+0x203]=1`
     (this explains the live "FrameRateLimit=60 + VSync=False → VSync=True" observation).
   - `profile = ...->field_118`; `esi = profile[+0x84]`;
     `xmm7 = 0x144db7b40(this)`; `xmm6 = *(float*)0x142d800f0(&metrics)`; two local FStrings freed.
   - `changed = fabs(xmm6 - xmm7) > 0.01f || fabs(float[this+0x30] - xmm7) > 0.01f`.
   - If `dword[this+0x50] != esi || changed`: `float[this+0x30] = xmm7; dword[this+0x50] = esi;
     0x142d90c00(this+0x30, 0); if (changed) byte[this+0x203] = 1`.

### 4.6 `0x144db6fa0` — internal refresh helper, 335 B (not a vtable target)

Confirmed static body: profile lookup; if `profile[+0x40] > 0`, calls `[vtable+0x2c0]` with
`*(int*)profile[+0x38][0]`, sets `dword[this+0x50] = profile[+0x84]`, refreshes `float[this+0x30]`
via `0x144db7b40`; sets VSync off (`0x14289c970(this,0)`) and frame limit 30.0f
(`0x14289b540(this,30.0f)`); if normalized mode == 1, calls `0x1428832a0(this,&res)` and
`0x144db39e0(profile,&out,res.qword)`; when `out.xy == res.xy`, loads default borderless resolution
qword from BSS `0x14891f288` into `this+0x1f4`; refreshes `this+0x30` via `0x144db7b40`, calls
`0x142d90c00(this+0x30,0)`, invokes virtual `+0x2a8`, then if mode == 1 re-reads metrics and
returns `0x144db7b40(this)` else calls `0x142884f00(this,&res)`. Caller not traced (`p45-o2-u5`).

## 5. Base UGameUserSettings methods

### 5.1 `0x14289afd0` — SaveSettings (568 B)

- If `byte[this+0x15d] != 0`: call `0x142d8e980(&static FString @ 0x148842fd0)`, which writes the 12
  `ScalabilityGroups` keys (`sg.ResolutionQuality` float via `0x141295030`, then 11 `sg.*Quality`
  ints via `0x141295260`; uses GConfig `0x148838da8` and the static config filename).
- `class = *(void**)(this+0x10)`; build FName `"WindowPositions"` via `0x141303e40(&local, 0xf,
  "WindowPositions", 1)`; `prop = 0x141474750(class, name)`.
- If `prop != 0`: `0x14288fbd0(0)`; filename = `*(int*)0x148842fd8 != 0 ? static FString 0x148842fd0 :
  L"" @ 0x146922a20`; `0x14145a6c0(this, class, filename, 0, prop)` (inside: `or r9d,9` →
  `0x141457c90` LoadConfig wrapper).
- Always: filename as above; `0x14145e770(this, 0x4000, filename, GConfig @ 0x148838da8, 1)`
  (SaveConfig wrapper; `0x4000` = CPF_Config).
- If `*(int*)(this+0x178) == 0` return; if `*(void**)(this+0x170) != 0` and its virtual `+0x30`()
  returns true: build `AppendBaseDir() ("0x1412c9030") + "Windows" + "/" + static GameUserSettings +
  ".ini"` (strings `0x14693da20`, `0x146939da4`, `0x146955e74`), then call virtual `+0x48` on
  `this+0x170` with the path; free temporaries.

### 5.2 `0x142890ae0` — LoadSettings (784 B)

- If `dl` (bForceReload) is true: if `*(int*)(this+0x168) != 0 && *(void**)(this+0x160) != 0` and
  virtual `+0x30`() on `this+0x160` is true, build the same `AppendBaseDir + "Windows/" +
  GameUserSettings + ".ini"` path and call virtual `+0x48` on `this+0x160`; then call
  `0x14288fbd0(1)`.
- `0x141457c90(this, Class(+0x10), filename, 0, 0, 0)` — LoadConfig wrapper.
- `0x142d800f0(&metrics)` then `0x142872c90(this+0x30, &metrics)` — move 0x58-byte quality-levels
  struct; free two local FStrings.
- If `*(int*)(this+0x88) == 0 || *(int*)(this+0x8c) == 0`: virtual `+0x2b8` (base `0x1428791f0`).
- `GEngine = 0x148808418` (lazy init `0x1411a80a0`); `cvar = GEngine->vtable[+0xe0](L"r.FullScreenMode"
  @ 0x14692e7d8, 1)`; if cvar non-null: `0x141f7d680(cvar, *(int*)(this+0xb8), 0x3000000, 0)`.
- `x = dword[this+0x98]; y = dword[this+0x9c]`; if either != -1: TArray at `this+0xa0`; if
  `Num[+0xa8]==0` call `0x14113f800` to allocate 8-byte element(s); store qword
  `((uint64)(uint32)y << 32) | (uint32)x` at `*[this+0xa0]`; then
  `0x14145e770(this, 0x4000, filename, GConfig, 1)` flush.

### 5.3 `0x1428a1f90` — ValidateSettings (634 B)

- `if (virtual[+0x348]()) goto 0x1428a208c;` (Version==5 already → skip load/reset).
- Otherwise `virtual[+0x2e0](this, 1)` (LoadSettings(true)); re-check `virtual[+0x348]()`; if still
  false: `virtual[+0x318](this)` (SetToDefaults).
- TLS/global lazy init block: compares guard/state at `0x148970820` and TLS slot `0x132c` (via
  `0x148b732f0`), slow path `0x1467caa68`/`0x1467ca9fc` → GEngine `0x148808418` (lazy
  `0x1411a80a0`) → virtual `+0xe0`(L`r.VSync`, 1) → cvar vtable `+0x68` getter (or 0); stores cached
  state at `0x148970818`.
- `this->byte_28 = (*(int*)0x148970818 != 0)` (VSync).
- `if (singleton 0x1489a1348 != 0) this->byte_29 = *(byte*)(singleton+0x1099)`.
- `name = FName("GameUserSettings")` via `0x141304350`; `0x141280120(GConfig, name, &local)`;
  free local; `0x14127d890(result)`; then `virtual[+0x2e0](this, 1)` (LoadSettings(true)) again.
- At `0x1428a208c`: if `dword[+0x88] > 0 && dword[+0x8c] > 0` skip; else load qword at BSS
  `0x1486d0138` and call `0x14289bd50(this, qword)`.
- Copy `+0xb0 → +0xb4`, `+0x88 → +0x90`, `+0x8c → +0x94`.
- `0x1411624c0(dst=this+0xd8, src=[this+0xc0], count=(dword[this+0xc8] > 0 ? dword[this+0xc8]-1 : 0))`.
- `dword[+0xe8] = dword[+0xd0]`.
- If `dword[+0xb0] == 1`: `0x1428832a0(this, &tmp)`; if still `dword[+0xb0] == 1`, call
  `0x1428832a0(this, &tmp)` again.
- `dword[+0x110] = dword[+0x104]; dword[+0x114] = dword[+0x10c]`.
- If `byte[+0x14c] != 0 && !virtual[+0x340](this)` then `byte[+0x14c] = 0`.
- `dword[+0xf4] = dword[+0xf0]`; tail-jump `virtual[+0x350]` (sets `dword[+0xec] = 5`).

## 6. Config / ConfigCache semantics

**Statically confirmed**

- `GConfig` (`FConfigCacheIni*`) global pointer lives at `0x148838da8` (BSS tail, runtime-initialised;
  zero in the file image). It is passed to the SaveConfig wrapper `0x14145e770` and read directly by
  `0x142d8e980` and LoadConfig paths.
- The static filename FString is at `0x148842fd0` with Num at `0x148842fd8` (BSS tail). Call sites
  use it when Num != 0, otherwise the empty literal `L""` at `0x146922a20`.
- Save path: `0x14145e770` (SaveConfig wrapper, 346 B) initialises a local context
  (`0x14115f9e0`), calls the 5425-byte core `0x14145d230(this, &ctx, filename)`, frees temporaries
  (`0x1411c4430`), cleans locals (`0x1411400d0`, `0x141151160`), stack cookie. The core checks
  `[class+0xd8] & 4` (`CLASS_Config`), walks the FField chain with FField::GetFName/GetName
  (debug strings `0x14697d7e8`, `0x1469845a8`), handles arrays with `__ClearArray__`, `%s[%i]`,
  `!%s` literals, and references `%sUnreal Engine/Engine/Config/User%s.ini` path template.
- Load path: `0x141457c90` (LoadConfig wrapper, 134 B) initialises a local context (`0x14115f9e0`),
  calls the 1383-byte core `0x141457720(this, Class, filename, flags, out, 0, 0)`, frees a temp
  FString. The core queries the shared GConfig cache (`0x141456480`, `0x141459a30`, `0x141458a50`,
  `0x14145e010`, `0x141181070`, `0x141454450`, `0x141458cd0`, `0x141459280`, `0x141459830`), copies
  arrays via `0x1411624c0`, and uses `"None"` (`0x146925790`) for empty names.
- LoadSettings does not parse the INI itself; it populates UObject properties through LoadConfig from
  the shared cache and then flushes with `0x14145e770` only when `WindowPositions` is not `(-1,-1)`.
- `0x14145a6c0` (LoadConfig property wrapper) is `or r9d, 9; call 0x141457c90` — used in
  SaveSettings only when the `WindowPositions` FProperty exists.
- `0x14288fbd0` — Windows user-config migration/path pass, called with `0` from SaveSettings (only
  when WindowPositions property exists) and with `bForceReload` from LoadSettings. References
  `%sINI=`, `ini`, `%s%s/%s.ini`, `Windows`, `GameUserSettings`,
  `AutomigrateUserDataToLowIntegrity`, `SaveToUserDir`, `ExpectLowIntegrityLevel`,
  `ExpectMediumIntegrityLevel`; calls `0x1412c9030`, `0x141285090`, integrity-check helpers
  `0x14132b100`/`0x14132b280`, `0x14126f790`, `0x14128b0d0`, `0x1412d8070`. Exact symbol unresolved
  (`p45-o2-u2`).

**Inferred from live capture + consistent with static structure (not proven line-by-line)**

- Agent-12's live matrix reports: unknown keys and duplicates preserved in place, missing known keys
  appended at end of section, read-only file unchanged, BOM stripped, invalid UTF-8 line dropped.
  This is consistent with LoadConfig/SaveConfig mutating the shared FConfigFile/GConfig cache in
  place instead of rebuilding the file, and with the static fact that LoadConfig/LoadSettings have no
  independent parser. The exact merge loop inside `0x14145d230` / `0x141457720` is **not decoded**
  (`p45-o2-u3`).
- BCS first-run default semantics (reset keys when profile defaults not applied, MoveKeyPreset
  derivation, VSync/60 rule) are explained by the BCS ValidateSettings branches in section 4.5 and
  match agent-12's observations.

## 7. Quality-levels struct and helper functions

- `0x142d800f0` (718 B) builds a 0x58-byte struct: `+0x30 = -1.0f`, `+0x34 = -1.0f`, FStrings at
  `+0x38`/`+0x48` zeroed; calls `0x142d901a0()`; if BSS byte `0x148991244 != 0`, copies cached
  values from globals `0x1486c6480..0x1486c64c8`; otherwise reads a float from global object
  `0x148990380`/override `0x148990388` (vtable `+0xd0`) and 11 ints from global object/override
  pairs (`0x148990340/348`, `0x1489901b8/1c0`, `0x1489903e0/3e8`, `0x14898ff98/fa0`,
  `0x14898f848/850`, `0x14898f988/990`, `0x14898fed0/ed8`, `0x14898f898/8a0`, `0x1489901d0/1d8`,
  `0x1489901a0/1a8`, `0x14898fcc0/fcc8`) through vtable `+0xc8`. This is a **probable scalability
  quality-levels snapshot** (ResolutionQuality + 11 sg quality groups; exact engine symbol
  unresolved, `p45-o2-u6`).
- `0x142872c90` moves the 0x58-byte struct into `this+0x30` (copies 14 dwords, steals FStrings
  after freeing destination buffers).
- `0x142d90c00(this+0x30, dl)` is called from BCS ValidateSettings (`0x144db9176`, `0x144db9281`),
  `0x144db6fa0`, and base +0x2a8 (`0x14287533d`). It clamps/applies the quality-level values against
  per-group global CVar-like objects via `0x142d697f0` (11 call sites at `0x142d91188`, `0x142d911a3`,
  ...) and manages a 16-byte-element global TArray at `0x1486c6468` (helpers `0x141151930`,
  `0x1411400d0`, virtual `+0x50`/`+0x28`). Label: scalability quality-level apply/clamp helper.
- Base +0x2a8 `0x1428751a0` (722 B): calls virtual `+0x2d8` first; builds `"SystemSettings"` and reads
  key `r.Vsync` via `0x141285720(GConfig, section-or-empty, L"r.Vsync" @ 0x146f116a0, &out,
  0x148842f10)`; on failure falls back to resolving `r.VSync` cvar via GEngine `0x148808418` and sets
  `"1"`/`"0"` from `this+0x28` using cvar vtable `+0xa8`/`+0xb0`; then
  `al = virtual[+0x2b0](this)` (base `0x14288dbe0` returns `byte[this+0x29]`) and stores it at
  `byte[0x1489a1348 + 0x1099]`; calls `0x14305bcd0()`, `xmm0 = virtual[+0x358](this)` (BCS override),
  `max(xmm0, 0.0f)`, then `singleton_0x1489a1348->vtable[+0x308](xmm0)`; if `virtual[+0x2b0](this)`
  and `byte[this+0x15d] != 0`, calls `0x142d90c00(this+0x30, 0)`; then `0x143049640`, `0x1414716a0`,
  `0x14255cbc0`, `0x142565fc0`, lazy GEngine `0x1411a80a0`, `GEngine->vtable[+0x78]()`,
  `0x1430c7c80`, `0x14287e260(this, enabled, dword[this+0x150], 1)`, `0x142578850`. Several helper
  symbols remain unresolved; structure and call list are anchored in the probe and JSON.

## 8. Key order and canonical capture cross-check

Canonical live capture (agent-12, `origin/agent-12/help-p45`): 1932 bytes, 72 CRLF lines, SHA-256
`f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7`, starts with
`;METADATA=(Diff=true, UseCommands=true)`. Sections in order:

1. `ScalabilityGroups` — 12 keys: `sg.ResolutionQuality`, `sg.ViewDistanceQuality`,
   `sg.AntiAliasingQuality`, `sg.ShadowQuality`, `sg.GlobalIlluminationQuality`,
   `sg.ReflectionQuality`, `sg.PostProcessQuality`, `sg.TextureQuality`, `sg.EffectsQuality`,
   `sg.FoliageQuality`, `sg.ShadingQuality`, `sg.LandscapeQuality`.
2. `/Script/Bacchus.BCS_GameUserSettings` — 49 keys:
   - 16 BCS keys in order: `TextSpeedType`, `SoundVolumeMaster`, `SoundVolumeBGM`, `SoundVolumeSE`,
     `SoundVolumeVoice`, `LookSensitivityMouse`, `LookSensitivityGamepad`, `bSpecialScreenEffect`,
     `SearchFieldOfView`, `SearchMoveSpeedPercent`, `bInvertLookYMouse`, `bInvertLookYGamepad`,
     `MoveKeyPreset`, `BorderlessRenderResolution`, `bBacchusDefaultsApplied`,
     `bMoveKeyPresetInitialized`.
   - 33 inherited engine keys in order: `bUseVSync`, `bUseDynamicResolution`, `ResolutionSizeX`,
     `ResolutionSizeY`, `LastUserConfirmedResolutionSizeX`, `LastUserConfirmedResolutionSizeY`,
     `FullscreenMode`, `LastConfirmedFullscreenMode`, `PreferredFullscreenMode`, `DisplayID`,
     `DisplayIndex`, `LastUserConfirmedDisplayID`, `LastUserConfirmedDisplayIndex`, `Version`,
     `AudioQualityLevel`, `LastConfirmedAudioQualityLevel`, `FrameRateLimit`,
     `DynamicResolutionFrameTarget`, `DesiredScreenWidth`, `DesiredScreenHeight`,
     `LastUserConfirmedDesiredScreenWidth`, `LastUserConfirmedDesiredScreenHeight`,
     `LastRecommendedScreenWidth`, `LastRecommendedScreenHeight`, `LastCPUBenchmarkResult`,
     `LastGPUBenchmarkResult`, `LastGPUBenchmarkMultiplier`, `bUseHDRDisplayOutput`,
     `bUseHDRDisplayCalibration`, `HDRDisplayOutputNits`, `HDRPaperWhiteNits`,
     `HDRUILuminanceNits`, `bIsHDRUILuminanceSeparate`.
   - `Version` sits at index 29 (16 BCS + index 13 in the inherited list; 1-based key 30 of 49),
     matching the class layout where Version follows LastUserConfirmedDisplayIndex.
3. `/Script/Engine.GameUserSettings` — 1 key: `bUseDesiredScreenHeight`.
4. `/Script/Bacchus.BCS_UserSettingsSubsystem` — 1 key: `LastWindowTitle`.

Static explanation: `ScalabilityGroups` is written explicitly by `0x142d8e980` before SaveConfig
when `byte[this+0x15d] != 0`. BCS fields absent from the INI: the two non-config BCS fields
`DialogueTextSpeedScale` (`+0x1fc`) and `bDialogueIgnoreUserTextSpeed` (`+0x200`). The subsystem key
`LastWindowTitle` comes from the BCS_UserSettingsSubsystem config object, not from
`UGameUserSettings::SaveSettings`. Exact per-key emission order is inside the FField walk of
`0x14145d230`; it is confirmed by the pinned capture hash rather than line-by-line decompilation.

## 9. Resolved IAT imports (verified in probe)

| IAT slot | Import | Used by |
| --- | --- | --- |
| `0x1468f21c8` | `USER32.dll!GetKeyboardLayout` | BCS Validate `0x144db8f35` (`ecx=0`) |
| `0x1468f22a0` | `USER32.dll!MapVirtualKeyExW` | BCS Validate `0x144db8f76` (mode 1) and `0x144db8f88` (mode 2) |
| `0x1468f2400` | `USER32.dll!MapVirtualKeyW` | resolved IAT entry (anchored in probe) |
| `0x1468f2410` | `USER32.dll!GetMonitorInfoW` | BCS `+0x358` `0x144db774b` |
| `0x1468f2418` | `USER32.dll!MonitorFromWindow` | BCS `+0x358` `0x144db76fc` |
| `0x1468f2428` | `USER32.dll!EnumDisplaySettingsW` | BCS `+0x358` `0x144db7786` |
| `0x1468f2450` | `VCRUNTIME140.dll!memset` | thunk `0x1467d6541` in BCS `+0x358` |

The probe resolves these from the PE import directory on the pinned exe and checks them by name;
`--json` prints the resolved table.

## 10. Verification

Commands (run from `C:\dgps4-a50`):

```powershell
python repo\tools\rev\p45_agent50_probe.py check
python repo\tools\rev\p45_agent50_probe.py check --ini <staged agent-12 GameUserSettings.ini> --json
python -m unittest repo.tests.rev.test_p45_agent50_savesettings_decode -v
```

Observed at delivery time:

- `check` (exe only): `checks: 14/14 passed`, `OK (all anchors verified)`.
- `check --ini <capture> --json`: `24/24 passed`, `"ok": true`, `"failures": []` — covers 224 raw
  byte anchors, 58 rel32 targets, 31 RIP-relative EAs, 28 string anchors, 6 constants, 31 function
  ranges, vtable slots, BSS membership (not values) and canonical INI key order.
- Exact hashes/sizes and test output are repeated in `reports/helpers/p45-agent-50.md`.

## 11. Confidence and unresolved items

Confirmed statically (`confirmed`): all 31 function boundaries, vtable slot values, BCS SaveSettings
wrapper, BCS `+0x2a0` wrapper, BCS `+0x2a8`/`0x144db7b40`/`0x144db3aa0` percent path, BCS `+0x358`
monitor refresh path, BCS ValidateSettings control flow and profile-default branch values,
`0x144db3ce0` MoveKeyPreset resolver, `0x144db6fa0` body, base Save/Load/Validate bodies, ConfigCache
wrapper/core structure, ScalabilityGroups writer call structure, key order in the pinned live
capture.

Explicit blockers / unresolved (also in JSON `unresolved`):

| ID | Unresolved | Next probe |
| --- | --- | --- |
| `p45-o2-u1` | Element semantic type of TArray at BCS `+0x1a8` cleaned by `0x14118e5b0` | x64dbg breakpoint on `0x14118e5b0` during SaveSettings; dump element ptr/vtable |
| `p45-o2-u2` | Exact identity/semantics of `0x14288fbd0` Windows migration pass; correlation with key preservation | breakpoint `0x14288fbd0` with edited INI under isolated `LOCALAPPDATA`, readonly file and `bDeleteSaves` |
| `p45-o2-u3` | Per-key merge loop / duplicate / unknown-key handling inside `0x14145d230`/`0x141457720` | decompile both cores in Ghidra/IDA or trace FConfigCacheIni GetString/SetString calls with duplicate/unknown keys |
| `p45-o2-u4` | Purpose of 48-byte callback/hook block `0x148af9cc0` (new block `{0x144db7220, uninit, 0x14793a988, 0x144db6900, uninit, 0}`, old callback via qword[5] else qword[2]) | xref `0x144db7240`/`0x144db6900`/`0x144db7220` callers and dump the block before/after BCS ValidateSettings under debugger |
| `p45-o2-u5` | Caller/purpose of internal helper `0x144db6fa0` | xref callers of `0x144db6fa0` across `.text` |
| `p45-o2-u6` | Exact engine identity/field meaning of `0x142d800f0`/`0x142d90c00` struct (candidate scalability quality levels) | breakpoint `0x142d800f0` return, dump 0x58 bytes alongside `sg.*` CVars; xref `0x142d90c00` |
| `p45-o2-u7` | Body/role of display fallback `0x14289bd50` called from base ValidateSettings | decompile `0x14289bd50` and xref callees `0x143dbe0a0`, `0x143dc7b50`, `0x14289c100` |

## 12. Handoff

- **Owner agent-54**: JSON `functions[*].pseudocode` for `0x144d19b70`, `0x144d18570`,
  `0x144db6f80`, `0x144db75b0`, `0x144db8e50`, `0x14289afd0`, `0x142890ae0`, `0x1428a1f90` can be
  merged into the central save dossier; all byte anchors are re-verifiable via
  `tools/rev/p45_agent50_probe.py` with stdlib only.
- **Agent-52 / p12, agent-51 / p73, agent-44, agent-57**: field offset/value mappings for
  `TextSpeedType` (`+0x1c0`), volumes (`+0x1c4..0x1d0`), sensitivities (`+0x1d4/+0x1d8`),
  MoveKeyPreset (`+0x1ec`), BorderlessRenderResolution (`+0x1f4`), `bBacchusDefaultsApplied`
  (`+0x201`), `bMoveKeyPresetInitialized` (`+0x202`) and dirty flag `+0x203` are in section 4.5.
  Note `+0x30` first float is borderless width percentage (not an engine CVar); quality levels
  occupy `+0x30..+0x87` (0x58 bytes) and are moved from profile defaults.
- Follow-up probes listed in section 11; none blocks merging the current static decode.

# p45 helper (agent-44) — BCS_GameUserSettings native table bodies

Supplementary exe-verified RE for task `p45`. Scope is the 31-entry native
function table of `BCS_GameUserSettings` at `0x1479065f0` and the helper bodies
those entries reach. `SaveSettings` (`0x144d19b70`) and the
`BCS_GameUserSettings` vtable overrides (`0x144d18570`, `0x144db6f80`,
`0x144db75b0`) are out of scope (owner/agent-50 slice). This document adds
body-level formulas, field/constant evidence and reference vectors to the
owner dossier on `origin/agent-54/p45` (`96de3f3`), without editing it.

Pinned source binary:

- `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- size `151,393,064` bytes, SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- image base `0x140000000`

Tooling: Python 3.12.10 stdlib probe (`tools/rev/p45_agent44_probe.py`),
capstone 5.0.7 and pefile 2024.8.26 used only during recovery; the committed
probe needs neither (it parses the PE sections itself).

## Verification summary

```text
python repo\tools\rev\p45_agent44_probe.py selftest
selftest ok: 21 vector groups, 151 cases
python repo\tools\rev\p45_agent44_probe.py check --exe <pinned exe>
sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 table=31/31 calls=29/29
anchors=117/117 constants=13/13 strings=4/4 ok=True
```

- `table=31/31`: every entry at `0x1479065f0` (16 bytes: FName char* + thunk
  VA) matches the expected ASCII name and thunk address. Entry 31 would be
  `0x1479066e0`; the 31st entry ends at `0x1479065f0 + 31*16 = 0x1479067e0`,
  which is the UTF-16 class name `BCS_GameUserSettings` (verified), proving
  the table length is 31.
- `calls=29/29`: each non-inline thunk contains a direct `E8 rel32` call whose
  target equals the recorded core VA. Entries 16 and 29 are implemented inline
  inside the thunk (no core call).
- `anchors=117/117`: exact machine-code bytes at 31 thunk starts, 29 core
  starts, and 57 targeted body snippets (including the inline thunk-0
  prologue and two extra helper bodies): 2,870 bytes / 803 instructions of
  code snippets, not a dump.
- `constants=13/13`, `strings=4/4`: IEEE-754 constants and UTF-16 anchors listed
  below.

CLI: `check --exe`, `selftest`, `write-analysis --exe --out`. The committed
`analysis/rev/p45_agent44_bcs_settings.json` was produced by `write-analysis`
with the pinned exe (schema `dgps4.p45_agent44.bcs_settings.v1`).

## Native table (31 entries)

| # | Name | Thunk VA | Core VA | Direct call site |
|---:|---|---:|---:|---:|
| 0 | AdvanceTextReveal | `0x144d1bc00` | `0x144db6bf0` | `0x144d1bcbc` |
| 1 | AdvanceTextRevealCount | `0x144d1bce0` | `0x144db6d50` | `0x144d1bd8d` |
| 2 | GetBacchusUserSettings | `0x144d1e520` | `0x144db7280` | `0x144d1e53c` |
| 3 | GetBorderlessRenderResolution | `0x144d1e640` | `0x144db7490` | `0x144d1e663` |
| 4 | GetFrameRateIndex | `0x144d1f800` | `0x144db77f0` | `0x144d1f81e` |
| 5 | GetLookSensitivity | `0x144d1ffe0` | `0x144db7870` | `0x144d20053` |
| 6 | GetLookSensitivityScale | `0x144d20070` | `0x144db78a0` | `0x144d200e3` |
| 7 | GetMoveKeyPreset | `0x144d201b0` | `0x144db7920` | `0x144d201d3` |
| 8 | GetMoveKeyPresetIndex | `0x144d201f0` | `0x144db79b0` | `0x144d2020e` |
| 9 | GetQualityIndex | `0x144d205f0` | `0x144db7a60` | `0x144d2060e` |
| 10 | GetSearchFieldOfView | `0x144d20c30` | `0x144db7bc0` | `0x144d20c4e` |
| 11 | GetSearchMoveSpeedPercent | `0x144d20c60` | `0x144db7d20` | `0x144d20c7e` |
| 12 | GetTextRevealIntervalSeconds | `0x144d21970` | `0x144db7e00` | `0x144d2198c` |
| 13 | GetTextSpeedParam | `0x144d219a0` | `0x144db7f50` | `0x144d219c3` |
| 14 | GetWindowModeIndex | `0x144d21ec0` | `0x144db8000` | `0x144d21ede` |
| 15 | IsLookYInverted | `0x144d23ae0` | `0x144db80a0` | `0x144d23b53` |
| 16 | IsSpecialScreenEffectEnabled | `0x144d241b0` | inline | — |
| 17 | RunQualityBenchmark | `0x144d27720` | `0x144db8350` | `0x144d2779a` |
| 18 | SetBorderlessRenderResolution | `0x144d27d40` | `0x144db8800` | `0x144d27da6` |
| 19 | SetFrameRateIndex | `0x144d28770` | `0x144db88b0` | `0x144d287de` |
| 20 | SetLookSensitivity | `0x144d28c50` | `0x144db8910` | `0x144d28d04` |
| 21 | SetLookSensitivityAll | `0x144d28d20` | `0x144db8940` | `0x144d28d8e` |
| 22 | SetLookYInverted | `0x144d28db0` | `0x144db8970` | `0x144d28e68` |
| 23 | SetLookYInvertedAll | `0x144d28e80` | `0x144db8990` | `0x144d28ef2` |
| 24 | SetMoveKeyPreset | `0x144d29050` | `0x144db89a0` | `0x144d290c0` |
| 25 | SetMoveKeyPresetByIndex | `0x144d290e0` | `0x144db8c20` | `0x144d2914e` |
| 26 | SetQualityIndex | `0x144d29330` | `0x144db8c90` | `0x144d2939e` |
| 27 | SetSearchFieldOfView | `0x144d293c0` | `0x144db8d10` | `0x144d2942e` |
| 28 | SetSearchMoveSpeedPercent | `0x144d29450` | `0x144db8d30` | `0x144d294be` |
| 29 | SetSpecialScreenEffectEnabled | `0x144d29a70` | inline | — |
| 30 | SetWindowModeIndex | `0x144d29c80` | `0x144db8e20` | `0x144d29cee` |

Thunk argument signatures (from type-helper calls in the wrappers; types
`0x14149dd00`=FInt, `0x14149e1d0`=FName, `0x14149d6d0`=FBool,
`0x1414bb700`=FStruct, `0x141430fa0`=FEnum, arg-stepping helpers
`0x1414d5550`/`0x1414d5580`):

- `AdvanceTextReveal(FInt cur_slot, int target) -> void` (thunk puts the
  first FInt in a slot pointer `rsi` and the second in `edx`; core reads
  `[rcx]`, computes the new count and writes it back through `rcx`; exact
  C++ parameter type of the first slot inferred from dataflow).
- `AdvanceTextRevealCount(int cur, int target) -> int` (thunk passes the
  first FInt in `ecx` and second in `edx`, matching the core register use).
- `GetLookSensitivity(byte axis) -> int`;
  `GetLookSensitivityScale(byte axis) -> float`.
- `RunQualityBenchmark(bool apply) -> int`.
- `SetBorderlessRenderResolution(FIntPoint value)` (8-byte struct copy).
- `SetLookSensitivity(byte axis, int value) -> void`;
  `SetLookYInverted(byte axis, bool value) -> void`.
- `SetMoveKeyPreset(FName name) -> void`;
  `SetSpecialScreenEffectEnabled(bool value) -> void`.
- All other getters take no args; all other setters take one `FInt` (or
  no-arg `GetTextRevealIntervalSeconds` returning float, `GetTextSpeedParam`
  returning a 12-byte struct, `GetMoveKeyPreset` returning FName qword).
  Exact per-entry param/return strings are in the analysis JSON.

## Object and config layout reached by this slice

`this` (size `0x208`, `BCS_GameUserSettings`) fields referenced by these 31
entries:

| Offset | Type | Meaning / evidence |
|---|---|---|
| `+0x28` | u8 | `bUseVSync`; written by `0x14289c970` (`mov [rcx+0x28],dl`) |
| `+0x30` | f32 | quality scale; written by `0x144db7b40` result, restored/snapshotted in RQB |
| `+0x34..+0x5c` | i32[11] | scalability group values (11 ints; min used by fallback; `+0x50` set to `cfg+0x84`) |
| `+0x60`, `+0x64` | f32 | quality struct floats copied in RQB snapshot |
| `+0x68/+0x70`, `+0x78/+0x80` | TArray<float> | two quality arrays copied by `0x14115d520`/`0x1467d6535` in RQB |
| `+0x88`, `+0x8c` | i32 | `ResolutionSizeX/Y`; read by `0x142884f00` |
| `+0xb0` | i32 | `FullscreenMode` raw; mapped by `0x1428838a0`, written by `0x14289b550` |
| `+0xc0/+0xd0` | map | resolution lookup passed to `0x1415aa060` inside `0x1428832a0` |
| `+0xf8` | f32 | `FrameRateLimit`; read `0x142883420`, written `0x14289b540` |
| `+0x100` | i32 | zeroed by `0x14289b550` on mode change |
| `+0x108` | u8 | branch in `0x14289b550` (0: `maxss(self+0x30,0)`, else vtable`+0x320`) |
| `+0x118` | ptr | lazy `BCS_DeveloperSettings_UserSettings` config object (`0x1413ee610`) |
| `+0x124` | f32 | benchmark raw score, read after `vtable[0x330]` in `RunQualityBenchmark` |
| `+0x1c0` | u8 | `TextSpeedType` (0..3) |
| `+0x1d4`, `+0x1d8` | i32 | mouse/gamepad look sensitivity |
| `+0x1dc` | u8 | `bSpecialScreenEffect` |
| `+0x1e0`, `+0x1e4` | i32 | search FOV / move-speed percent |
| `+0x1e8`, `+0x1e9` | u8 | invert-Y mouse / gamepad |
| `+0x1ec` | FName qword | `MoveKeyPreset` |
| `+0x1f4` | FIntPoint qword | `BorderlessRenderResolution` (lo=X, hi=Y) |
| `+0x1fc` | f32 | `DialogueTextSpeedScale` (interval input) |
| `+0x200` | u8 | `bDialogueIgnoreUserTextSpeed` (honored only by `0x144db74a0`) |

Config object `cfg = [[0x144cec630(0)]+0x118]` (lazy `0x1413ee610`):

| Offset | Type | Meaning / evidence |
|---|---|---|
| `+0x38` | i32* | quality level table (`GetQualityIndex`/`SetQualityIndex`) |
| `+0x40` | i32 | quality level count; also clamp bound in `0x144db3b50`/inline threshold scan and acceptance value (`idx == count-1`) in `0x144db3710` |
| `+0x50`, `+0x58` | f32*, i32 | resolution threshold array/count; compared as **float32** (`cmpleps`/`comiss`) |
| `+0x64` | f32 | benchmark multiplier (applied only if finite and `>1.0`) |
| `+0x68`, `+0x6c` | i32 | resolution-scale base width/height |
| `+0x70`, `+0x74` | f32 | `pow` exponent; scale cap (`max(cap,1.0f)`) |
| `+0x78`, `+0x7c` | i32, u8 | benchmark min height; candidate-list enabled flag |
| `+0x84` | i32 | copied to `self+0x50` by `SetQualityIndex` |
| `+0xa0`, `+0xa8` | qword*, i32 | benchmark candidate resolutions `{w,h}` array/count |
| `+0xc0`, `+0xc8`, `+0xd0` | struct[12]*, i32, i32 | text-speed param table/count; forced type index (override path) |
| `+0xd8`, `+0xe8` | TArray<float> | sensitivity curves for axis != 1 / axis == 1 (ptr@0, count@8) |
| `+0x100`,`+0x104`,`+0x108` | i32 | FOV min, max, divisions |
| `+0x114`,`+0x118`,`+0x11c` | i32 | move-speed min, max, divisions |
| `+0x128`, `+0x130` | struct[0x58]*, i32 | move-key preset array/count; FName qword compared at +0 |

## Core body semantics (confirmed unless marked partial/blocker)

### Frame rate and window mode

`GetFrameRateIndex 0x144db77f0`:
```text
rate = f32 [this+0xf8]                       // 0x142883420
if 0.0 < rate <= 30.0f: return 0             // comiss/jbe/ja ordering excludes NaN
if !0x14136ccc0(this) (VSync flag): return 1
return (rate <= 0.0 or NaN) ? 2 : 1          // comiss+setbe; inc eax
```
`SetFrameRateIndex 0x144db88b0` (branch table confirmed from bytes at
`0x144db88be..0x144db88e7`):

| input index | `this+0x28` (u8 VSync) | `this+0xf8` (f32) |
|---:|---:|---:|
| 0 | 0 | 30.0f (`0x146952f20`) |
| 1 | 1 | 60.0f (`0x14694ed94`) |
| 2 | 1 | 0.0f |
| any other (e.g. -1, 3, 99) | 1 | 60.0f |

It calls `0x14289c970(this, dl)` then `0x14289b540(this, xmm1, rate)`.

`0x1428838a0(this)` reads `[this+0xb0]`: 0→0, 1→1, anything else→2.

`GetWindowModeIndex 0x144db8000`: `raw = 0x1428838a0(this)` (always 0/1/2):
0→1, 1→2, 2→0 (`xor eax,eax`). A hypothetical raw>=3 falls to `0x144db801e`
and returns 2, but is unreachable through `0x1428838a0`.

`SetWindowModeIndex 0x144db8e20`: maps index 0→2, 1→0, other→1, then
tail-calls `0x14289b550(this, mapped)`.

`0x14289b550(this, arg)`:
```text
if [this+0xb0] == arg: return                 // raw compare, early exit
mapped = arg==0 ? 0 : arg==1 ? 1 : 2
[this+0xb0] = mapped
[this+0x100] = 0
if byte[this+0x108] == 0:
    [this+0x30] = maxss([this+0x30], 0.0f)    // NaN -> 0.0f
else:
    [this+0x30] = vtable[0x320](this)
```

### Look sensitivity and invert-Y

- `GetLookSensitivity 0x144db7870`: field = axis==1 ? `+0x1d8` : `+0x1d4`;
  signed clamp to `[1,10]` (`cmovl`/`cmovg`).
- `GetLookSensitivityScale 0x144db78a0`: clamp same field, then
  `0x144db3e00(cfg, axis, clamped)`:
  base = axis==1 ? `cfg+0xe8` : `cfg+0xd8`; index = clamped-1; if
  `0 <= index < count` return f32 array[index], else `1.0f`.
- `SetLookSensitivity 0x144db8910`: clamp value to `[1,10]`, store to
  `axis==1 ? +0x1d8 : +0x1d4`.
- `SetLookSensitivityAll 0x144db8940`: clamp once, store to `+0x1d4` and `+0x1d8`.
- `IsLookYInverted 0x144db80a0`: `axis==1 ? byte[+0x1e9] : byte[+0x1e8]`.
- `SetLookYInverted 0x144db8970`: store `r8b` to that byte.
- `SetLookYInvertedAll 0x144db8990`: store `dl` to `+0x1e8` and `+0x1e9`.
- `IsSpecialScreenEffectEnabled 0x144d241b0` (inline in thunk): reads byte
  `[this+0x1dc]` into result byte, advances `[fframe+0x20]` if non-null.
- `SetSpecialScreenEffectEnabled 0x144d29a70` (inline wrapper): parses FBool
  (type `0x14149d6d0`) into a dword and writes `byte[this+0x1dc] = (arg!=0)`.

### Quality index and resolution scale

`GetQualityIndex 0x144db7a60`:
```text
cfg = config()
if cfg.count(+0x40) == 0: return -1
cur = vtable[0x2c8](this)
if cur < 0: cur = min_signed(11 int32 at this+0x34..this+0x5c) // 0x142d7fff0
if cfg.count(+0x40) <= 1: return 0
best = 0; bestDist = |cfg.levels[0] - cur|
for i in 1..count-1:
    d = |cfg.levels[i] - cur|
    if d < bestDist: best = i; bestDist = d      // ties keep earlier index
return best
```
Levels are signed int32 (sub/neg/cmovs abs). `0x142d7fff0` takes `this+0x30`
and computes a signed min over `[+4],[+8],...,[+0x2c]` = 11 int32 at
`this+0x34..this+0x5c`.

`SetQualityIndex 0x144db8c90` (idx in edx):
```text
if idx < 0 or idx >= cfg.count(+0x40): return
vtable[0x2c0](this, cfg.levels[idx])              // owner: 0x14289ba50
[this+0x50] = cfg+0x84
[this+0x30] = 0x144db7b40(this)
```

`0x144db3b50(cfg, res)`:
```text
if cfg.count(+0x40) == 0: return -1
n = count of cfg.thresholds[0..cfg+0x58) (f32) <= res
idx = min(n, cfg.count(+0x40) - 1)
return max(0, idx)
```
The threshold loop is SIMD 8-wide `cmpleps` (`0x14692aba0` all-ones mask) and
1-wide `comiss ... cmovb` tail; both compare **float32** values and treat NaN
as not `<=`.

`0x144db3aa0(cfg, overrideQword, currentQword) -> f32`:
```text
ow,oh = (lo,hi) int32 of overrideQword; cw,ch = (lo,hi) int32 of currentQword
if ow<=0 or oh<=0 or cw<=0 or ch<=0: return 100.0f
if oh >= ch: return 100.0f
p = f32( f32(float(oh) * 100.0f) / f32(float(ch)) )
return maxss(minss(p, 100.0f), 0.0f)
```

`0x144db7b40(this) -> f32`:
```text
if 0x1428838a0(this) != 1: return 100.0f
cfg = config()
0x1428832a0(this, &pair8)                         // writes {w,h}; returns &pair8
return 0x144db3aa0(cfg, [this+0x1f4], qword(pair8))
```

`0x1428832a0(this, out8)`: external "current display/borderless resolution"
query. Confirmed: seeds the 8-byte output from a game-viewport/display lookup
(if global `0x148946490` non-null calls `0x141605890`, otherwise
TLS/game-thread path); then calls `0x1415aa060` with the local object and
`this+0xc0`/`this+0xd0` (map-like lookup, entry stride `0x70`); if the lookup
returns a valid index, overwrites the pair with
`entry[+0x48]-entry[+0x40]` (X) and `entry[+0x4c]-entry[+0x44]` (Y). Returns
`out8`. Exact internal semantics of the external lookup remain partially
unresolved (see blockers). It is only used as an opaque `{width,height}` pair
here.

`0x144db73f0(this, out8)`:
```text
if 0x1428838a0(this) == 1:
    0x1428832a0(this, &pair8)                     // pair8 holds ints w=+0, h=+4
    pct  = 0x144db7b40(this)
    scale = f32(pct * 0.02f)                      // 0.02f at 0x146a81350
    for each dim v in (w,h):
        t = f32(f32(float(v)) * scale) + 0.5f     // addss, f32
        out = sar(cvtss2si(t), 1)                 // round-half-even, then >>1
else:
    0x142884f00(this, out)                        // copies dwords +0x88,+0x8c
```
(`sar` on signed result; cvtss2si uses default MXCSR round-to-nearest-even.)

`0x144db40f0(cfg, res, dimsQword) -> f32`:
```text
if cfg+0x68 <=0 or cfg+0x6c <=0 or lo(dims)<=0 or hi(dims)<=0 or !(cfg+0x70>0):
    return res                                     // comiss jbe: <=0 or NaN
base = double(cfg+0x68) * double(cfg+0x6c)
area = double(hi(dims)) * double(lo(dims))
p = pow(base / area, double(f32(cfg+0x70)))        // CRT pow via thunk
cap = maxss(f32(cfg+0x74), 1.0f)
p = minsd(p, double(cap))                          // NaN -> cap
return f32(f32(p) * res)
```
`0x1467d66a3` reaches CRT `pow` imported at IAT `0x1468f2a38`.

`0x144db3440(cfg, res, flagByte) -> f32`:
```text
if flagByte != 0: return res
if res <= 0.0f or !_finite(double(res)): return res   // comiss jbe covers NaN
m = cfg+0x64
if !_finite(double(m)) or m <= 1.0f: return res
return f32(m * res)                                  // mulss
```
`_finite` is imported at IAT `0x1468f2910`.

`0x144db6970(dst, src)`: copies 14 dwords (`+0x00..+0x34`) then two 16-byte
blocks at `+0x38` and `+0x48` via `0x14138fc30` — a `0x58`-byte quality
snapshot copy.

### RunQualityBenchmark (0x144db8350)

```text
TLS guard boilerplate (TLS index global 0x148b732f0, slot +0x132c vs
  0x1488100e4; lazy init path at 0x144db86e9)
cfg = config()
if cfg+0x40 == 0: return -1
snap = copy of quality struct at this+0x30 (0x38 bytes) plus deep copies of
       TArray at this+0x68 (count +0x70) and this+0x78 (count +0x80)
       via 0x14115d520 (element size 4) + 0x1467d6535 memcpy
QueryPerformanceCounter(&t0); vtable[0x330](this, 10, 1.0f, 1.0f);
QueryPerformanceCounter(&t1)                    // timestamps not used later
score = f32 [this+0x124]
cfg2 = config()                                 // fresh lookup
adj   = 0x144db3440(cfg2, score, byte[0x1489c3b99])
valid = score > 0.0f and _finite(double(score)) // on RAW score before adj
if apply && valid && 0x1428838a0(this) == 1:
    0x1428832a0(this, &current)                 // qword {w,h}
    0x144db3710(cfg, &cand, adj, current)       // xmm2=adj, r9=current
    if cand == current (both dwords): selected = qword [0x14891f288]
    else:                            selected = cand
    [this+0x1f4] = selected
    [this+0x30] = 0x144db7b40(this)
0x144db73f0(this, &dims)
scale = 0x144db40f0(cfg, adj, dims)
if valid:
    idx = 0x144db3b50(cfg, scale)
    if idx != -1:
        0x144db6970(this+0x30, snap)            // restore snapshot
        SetQualityIndex(this, idx)              // 0x144db8c90
        0x142d90c00(this+0x30, 0)
        free temp arrays; return idx
0x144db6970(this+0x30, snap)                    // restore snapshot
free temp arrays; return -1
```
Note `valid` (`bl`) is computed from raw `this+0x124` (`comiss > 0` and
`_finite(double(raw))`), while the multiplier is computed from
`cfg2+0x64` and that raw score; and the default-global substitution happens
when the candidate picker returns the unchanged current pair.

### Benchmark candidate picker (0x144db3710) and builder (0x144db34b0)

`0x144db3710(cfg, out8, res, currentQword)`:
```text
if byte[cfg+0x7c] == 0: return current
cw,ch = int32 lo/hi(current)
if cw<=0 or ch<=0 or res<=0 or !_finite(double(res)): return current
if cfg+0x40 == 0 or ch < cfg+0x78: return current
candidates = 0x144db34b0(cfg, current)
for i = count-1 down to 0:
    cand = candidates[i]; w, h = lo, hi int32
    if h < cfg+0x78: continue
    scaled = 0x144db40f0 formula inline on cand (same checks, pow, cap)
    idx = 0x144db3b50 formula inline on cfg thresholds (float32)
    if idx == cfg+0x40 - 1: out = cand; free; return
    last = cand
out = (last exists) ? last : current
free candidates via 0x1411c4430; return
```
(`rbx` is preloaded with `current` and overwritten by each passing candidate;
the early-return paths write `out` then free the candidate array.)

`0x144db34b0(cfg, out, currentQword)`:
```text
if lo(current)<=0 or hi(current)<=0:
    out = copy of cfg candidates array (cfg+0xa0 ptr, cfg+0xa8 count)
    return                                      // no 0x144db1bc0 postprocess
curW, curH = lo, hi int32
for each qword {a,b} in cfg+0xa0[0..cfg+0xa8):
    if b <= 0 or b >= curH: skip
    if any existing entry has same b: skip       // dedupe by height
    scaledW = round_half_even(2.0*b*curW/curH + 0.5) >> 1   // double math
    w = (abs(a - scaledW) > 1) ? scaledW : a
    append {w, b}
append current qword {curW, curH}
0x144db1bc0(out.ptr, out.count, byte, &tempQword) // unresolved postprocess;
                                                  // args after count read from temp
```
`0x144db1bc0` operates on the candidate qword array with a recursive
partition/select-like pattern and CRT calls; its exact transform is **not**
decoded (blocker). The probe models the scan in `0x144db3710` over a supplied
candidate list, not the output ordering of `0x144db1bc0`.

### Text speed and reveal timing

Struct layout for `GetTextSpeedParam` / `0x144db74a0`: 12 bytes at `cfg+0xc0`:
`{ float value @0; int32 n @4; uint8 flag @8 (dword @8 read) }`.

Fallback constant (written to stack): `{ value=0.1f (0x3dcccccd), n=1 @+4,
flag=0 @+8 }`.

`GetTextSpeedParam 0x144db7f50` (table entry 13):
```text
cfg = config()
idx = byte[this+0x1c0]                          // zero-extended
if idx < cfg.count(+0xc8): return cfg.table[idx]
return fallback {0.1f,1,0}
```
It does **not** read `this+0x200` or `cfg+0xd0`.

`0x144db74a0(this, out) -> ptr` (used by entries 0/1/12):
```text
if byte[this+0x200] == 0:
    idx = byte[this+0x1c0]
    if idx < cfg.count(+0xc8): copy table[idx] to out; return out
    return fallback
else:
    cfg = config()
    if cfg == null: return fallback
    idx = min_signed(cfg+0xd0, 3)
    idx = max_signed(idx, 0)
    if idx < cfg.count(+0xc8): copy table[idx] to out; return out
    return fallback
```
Clamp is signed `cmovl`/`cmovg`: negative forced index → 0, `>3` → 3.

Reveal step helper used by `AdvanceTextReveal 0x144db6bf0` and
`AdvanceTextRevealCount 0x144db6d50` (`cur` = current count, `target`):
```text
if singleton absent (global 0x1489a1348 path returns null):
    param = fallback; interval = 1.0f
else:
    param = 0x144db74a0(singleton); interval = f32[singleton+0x1fc]
if param.flag != 0 or interval == 0.0f (or ucomiss unordered):
    result = target
else:
    n = max_signed(1, param.n)
    if interval == 1.0f:
        delta = n
    else:
        iv = maxss(interval, 0.1f)
        pf = maxss(param.value, 0.001f)
        x  = f32(f32(float(n) / pf) * iv)
        e  = cvtss2si(f32(-0.5f - f32(x * (1/15f))))  // round-half-even
        delta = max_signed(1, -sar(e, 1))
    result = (cur + delta < target) ? cur + delta : target
# entry 0 writes result through first arg slot; entry 1 returns it
```
Constants: `0.1f` `0x146952cf4`, `0.001f` `0x1469262c4`, `-0.5f`
`0x146926430`, `1/15f` `0x147163318`, `1.0f` `0x146926338`, `30.0f`
`0x146952f20`; `ucomiss interval,1.0f; je` takes the `delta=n` path, so
`interval==1.0f` is special-cased before the division.

`GetTextRevealIntervalSeconds 0x144db7e00` (ignores wrapper `this`; resolves
singleton via global `0x1489a1348`):
```text
if singleton absent: param=fallback; interval=1.0f
else: param=0x144db74a0(singleton); interval=f32[singleton+0x1fc]
if param.flag != 0 or interval == 0.0f/NaN: return 0.001f
eff = maxss(param.value, 0.001f)
if interval == 1.0f: return eff
iv = maxss(interval, 0.1f)
n  = max_signed(1, param.n)
x  = f32(f32(float(n) / eff) * iv)
e  = cvtss2si(f32(-0.5f - f32(x * (1/15f))))
delta = max_signed(1, -sar(e, 1))
return maxss(f32(float(delta) / x), 1/30f)      // 1/30f at 0x146c1dac8
```

### Search FOV / move-speed snapping

`GetSearchFieldOfView 0x144db7bc0` reads `raw = i32[this+0x1e0]` and uses
`mn=cfg+0x100`, `mx=cfg+0x104`, `divs=cfg+0x108`.
`GetSearchMoveSpeedPercent 0x144db7d20` reads `+0x1e4` and uses
`mn=cfg+0x114`, `mx=cfg+0x118`, `divs=cfg+0x11c`. Both bodies are identical
except those offsets (`snap_grid`):
```text
r10  = max_signed(1, divs)
step = trunc_toward_zero((mx - mn) / r10)         // idiv
r11  = max_signed(1, step)
gridMax = r11 * r10 + mn                          // 32-bit wrap
ecx  = (raw < gridMax) ? raw : gridMax            // signed cmovl
eax  = (mn < ecx) ? ecx : mn                      // signed cmovl
d    = eax - mn
x    = (double(2*d) / double(r10)) + 0.5
q    = sar(cvtsd2si_rne(x), 1)                    // 64-bit then 32-bit use
if q * r10 + mn < gridMax: r11 = q
out  = r11 * r10 + mn
return (mn < out) ? out : mn
```
`SetSearchFieldOfView 0x144db8d10`: store edx to `+0x1e0`, call getter, store
result back. `SetSearchMoveSpeedPercent 0x144db8d30`: store edx to `+0x1e4`,
inline the same snap computation and store result back.

### Move-key presets

`0x144db3da0(cfg, nameQword) -> int`: linear scan `cfg+0x128` count `cfg+0x130`,
stride `0x58`, comparing full qword at offset 0; return index or -1.

- `GetMoveKeyPreset 0x144db7920`: if `lookup(this+0x1ec) != -1` return
  `this+0x1ec`; else if `cfg+0x130 == 0` return 0 (NAME_None); else return
  first entry FName qword `[cfg+0x128]`.
- `GetMoveKeyPresetIndex 0x144db79b0`: resolves effective FName with the same
  fallback and calls `0x144db3da0`; empty list yields -1.
- `SetMoveKeyPreset 0x144db89a0`: lookup `name`; if invalid return. If stored
  `this+0x1ec` already equals `name`, return. Otherwise store `+0x1ec=name`,
  then listener/notification path (globals `0x14874f590`/`0x14874f5a4`,
  vtable+0x50 / vtable+0x28, helper `0x141151930`, `0x1411400d0`) and iterate
  subsystem array at `[0x1489a1348+0x12b0]` count `+0x12b8` invoking
  `vtable+0x2c0` / `0x142fafdd0`. (Exact listener object types not recovered
  here; control flow and addresses confirmed.)
- `SetMoveKeyPresetByIndex 0x144db8c20`: if `0 <= idx < cfg+0x130`, call
  `SetMoveKeyPreset(cfg+0x128 + idx*0x58 FName)`; else no-op.

### Borderless resolution and singleton lookup

- `GetBorderlessRenderResolution 0x144db7490`: `result = qword[this+0x1f4]`.
- `SetBorderlessRenderResolution 0x144db8800`: `qword[this+0x1f4] = arg`.
- `GetBacchusUserSettings 0x144db7280`:
  ```text
  g = [0x1489a1348]; if g == 0: return 0
  obj = 0x1430490d0(g); if obj == 0: return 0
  tok = 0x144d09080(0)
  arr = [obj+0x10]                         // owner/GC array object
  idx = sign_extend32(dword[tok+0x38])
  if idx > [arr+0x38]: return 0            // no lower-bound check in code
  if [arr+0x30][idx] != tok+0x30: return 0
  return obj
  ```
  The same GC-token check is inlined at the top of entries 0/1/12 before
  calling `0x144db74a0` and reading `obj+0x1fc`.

## Cross-check against owner dossier (origin/agent-54/p45)

Owner report/dossier (`reports/tasks/p45.md`, `docs/rev/save_dossier.md`)
matches this slice on fields, defaults, `GetLookSensitivity`,
`GetSearchFieldOfView` snapping, `GetTextRevealIntervalSeconds` call to
`0x144db74a0`, and table location. Refinements from body-level evidence:

1. **`SetFrameRateIndex` "other"**: owner text says `2/other: true/0.0f`.
   Bytes at `0x144db88be..0x144db88e7` route only original `index==2` to the
   `0.0f` path; `index>=3` and negatives fall to `0x144db88d1` (`60.0f`,
   VSync=1), same as index 1.
2. **`GetWindowModeIndex` "2/other->0"**: raw mode from `0x1428838a0` is
   always 0/1/2 (`else->2`); inside `0x144db8000` raw 2 → 0, and an
   impossible raw>=3 returns 2 (not 0).
3. **Text speed fallback**: owner notes "fallback 0.1f with flag 1". Stack
   stores show `{value=0.1f @0, n=1 @+4, flag=0 @+8}`; the `1` is the `n`
   field at `+4`, the flag byte at `+8` is zero.
4. **`cfg+0x50` thresholds are float32**, not int32: both `0x144db3b50` and
   the inlined copy in `0x144db3710` use `cmpleps`/`comiss`. Threshold count
   `cfg+0x58` is independent of quality count `cfg+0x40` (used for clamp).
5. **`GetTextSpeedParam` override distinction**: table entry 13
   (`0x144db7f50`) reads only byte `+0x1c0`; the `+0x200`/`cfg+0xd0` override
   lives only in helper `0x144db74a0` reached from `AdvanceTextReveal*` and
   `GetTextRevealIntervalSeconds`.
6. **`GetMoveKeyPreset` fallback**: with a non-empty preset array and an
   unknown stored FName, it returns the first preset's FName, not NAME_None;
   only an empty array yields 0.
7. **`RunQualityBenchmark` details**: the `valid` flag is computed from raw
   `this+0x124` (`>0` and `_finite(double)`), not from the multiplied value;
   the multiplier (`cfg+0x64`) is applied only if finite and `>1.0`. The
   borderless candidate update runs only when `apply && valid && raw window
   mode == 1`; an unchanged candidate pair substitutes default global
   `[0x14891f288]`.
8. **`GetQualityIndex` fallback minimum is over 11 int32** at
   `this+0x34..this+0x5c` (`0x142d7fff0` reads `[+4]..[+0x2c]`), not 10.
9. **`GetBacchusUserSettings` returns the resolved object `obj`** from
   `0x1430490d0(global)`, not `token+0x30`; `token+0x30` is only the pointer
   compared against `[obj+0x10][+0x30][idx]`.

## Evidence levels and blockers

| Item | Status | Evidence |
|---|---|---|
| 31 table entries, names, thunks, core calls | confirmed | 31/31 table read + 29/29 rel32 call targets |
| Object/config field offsets reached above | confirmed | 117 code anchors + branch/offset reads |
| Arithmetic formulas (`snap_grid`, reveal step/interval, resolution percent/scale/index, multiplier, candidate scan) | confirmed | full body disassembly + reference vectors |
| `0x144db34b0` candidate builder except postprocess | confirmed | body 0x144db34b0 |
| `0x144db1bc0` postprocess on candidate list | **blocker** | 167+ instruction recursive/partition code with CRT calls; exact transform not decoded. It can affect 0x144db3710 candidate order/dedup. Next probe: dump full body with argument annotations and trace a small synthetic candidate array under a debugger/symbolic executor. |
| `0x1428832a0` current display resolution internals | **partial** | external lookup via `0x141605890` + map `0x1415aa060` (stride 0x70, fields +0x40..+0x4c) confirmed; underlying display/TLS object fields unresolved. Treated as opaque `{w,h}`. Next probe: inspect `0x141605890` return object layout. |
| `SetMoveKeyPreset` listener/subsystem notification types | **partial** | call chain/globals confirmed; downstream virtual types not classified. |
| SaveSettings / vtable overrides | out of scope | owner/agent-50 slice; excluded here |
| Console behavior | not applicable | host RE only |

## Artifacts

- `tools/rev/p45_agent44_probe.py` — stdlib PE reader, verifier, reference
  models, vectors, CLI.
- `analysis/rev/p45_agent44_bcs_settings.json` — generated schema v1 dossier
  (table, signatures, helpers, fields, constants, 117 anchors, 21 vector
  groups / 151 cases, embedded verification result).
- `tests/rev/test_p45_agent44_bcs_settings.py` — unittest runner for probe
  selftest, JSON determinism, and exe-gated anchor verification (test skips
  exe checks only when no original binary is present; here the pinned exe was
  present and verified).
- `reports/helpers/p45-agent-44.md` — helper report.

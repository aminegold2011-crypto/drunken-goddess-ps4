# BCS_FitTextBlock — recovered scale-to-box algorithm

Task: `p35` (renderer/text parity). Source of truth: original shipping
executable `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`)
and the extracted widgets under `analysis/ui/layouts/widgets/`.

Machine-readable evidence and self-checking reference vectors:
`analysis/text/fit_textblock_evidence.json`, reproduced by
`python tools/text/probe_fit_textblock.py --write` (add `--skip-exe` on hosts
without the original binary; `--check` verifies the committed evidence).

## Confidence legend

- **confirmed** — direct disassembly, constants, or layout JSON evidence.
- **hypothesis** — semantic name inferred from UE 5.8 UMG behavior / field copy
  pattern; the numeric behavior is implemented regardless.

## Widget defaults (confirmed)

Constructor `0x144e8f0f5`, destructor `0x144e8fca0`, property descriptor
`0x793f7e0`; setter `bFitToBox` at `0x144e8efa0`.

| Widget field | Offset | Default |
| --- | --- | --- |
| `bFitToBox` | `+0x348` | `true` |
| `NoWrapMinScale` | `+0x34c` | `0.8` |
| `MinScale` | `+0x350` | `0.6` |
| `NoWrapPreferredLanguages` | `+0x358` | `["ja", "zh"]` |
| `FitVerticalAlignment` | `+0x368` | `2` (layout `VAlign_Top` = `0`) |

## Layout context fed to the solver wrapper (confirmed)

Caller `0x144e91640` (wrapper call at `0x144e91aba`) builds the context passed to
`0x144e901a0`:

| Context field | Meaning |
| --- | --- |
| `+0x58` | base font size in px (`> 0` required) |
| `+0x9c` | available width in px (`> 0` required) |
| `+0xa0` | available height in px (`> 0` required) |
| `+0xa8` | copied from widget `+0x34c` = `NoWrapMinScale` |
| `+0xac` | copied from widget `+0x350` = `MinScale` |
| `+0xb1` | set to 1 when the active culture matches an entry of widget `+0x358` (`NoWrapPreferredLanguages`) |

`ctx[+0x9c]`/`ctx[+0xa0]` are the widget's available box (built from the
widget's `FVector2D` at the call site); the wrapper applies a 1.0 px inset:
`avail_w = max(bound_w - 1.0, 0)`, `avail_h = max(bound_h - 1.0, 0)`.

## Three-pass solver (`0x144e901a0`, confirmed)

Constants (all verified by the probe from the image):

| Constant | VA | Value |
| --- | --- | --- |
| solver epsilon | `0x14693de04` | `1e-8` |
| fit epsilon | `0x1469262b8` | `1e-4` |
| scale grid step | `0x14692631c` | `0.5` |
| negative step | `0x146926430` | `-0.5` |
| min clamped size | `0x1469263ac` | `4.0` |
| fraction clamp | `0x146926338` | `1.0` |
| abs mask | `0x146926520` | `7fffffff` x4 |

Setup:

```
font  = ctx[+0x58]
min4  = min(font, 4.0)
min_px = clamp(clamp(ctx[+0xac], 0, 1) * font, min4, font)   # MinScale px
nw_px  = clamp(clamp(ctx[+0xa8], 0, 1) * font, min4, font)   # NoWrapMinScale px
pass0_lower = min_px if ctx[+0xb1] else nw_px
```

Each pass calls the solver `0x144e8f780` with `(ctx, dl, xmm2=upper,
xmm3=lower, sil, mode)`:

| Pass | `dl` (wrap) | `sil` | `upper` | `lower` | `mode` | Gate |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 0 (no wrap) | 1 | `font` | `pass0_lower` | 0 | always |
| 1 | 1 (wrap at `avail_w`) | 1 | `font` | `min_px` | 1 | pass 0 failed |
| 2 | 1 (wrap at `avail_w`) | 0 | `min_px` | `min4` | 2 | passes 0,1 failed and `min_px > min4 + 1e-4` |

If pass 2 is gated out or fails, the output keeps zero scale with `out[+6] = 2`
and the wrapper reports failure. `dl` selects `SetWrapTextAt(avail_w)` (1) vs
`SetWrapTextAt(0)` (0) and is written to `out[+4]`; `out[+6]` receives the
pass/mode id; `out[+0]` is the chosen absolute font size in px; `out[+5]` is the
fits flag; `out[+8]`/`out[+0x10]` hold the measured width/height doubles.

## Candidate grid generation (`0x144e8f780`, confirmed)

- **mode 0/1**: if `upper < lower - 1e-4` the grid is empty and goes to the
  fallback append. Otherwise append `upper, upper-0.5, ...` while
  `cand >= lower - 1e-4`. With `sil == 0` the first candidate equal to `upper`
  (`|cand - upper| <= 1e-8`) is skipped. After the loop, if
  `lower + 1e-4 < last_candidate` (or the grid is empty and `sil == 0` and
  `lower < upper - 1e-4`), the exact `lower` is appended when `sil != 0` or
  `lower < upper - 1e-4`.
- **mode 2**: `k0 = ((cvtss2si(((base - upper) * 4) - 0.5) >> 1) + 1)` and
  candidates are `base - k*0.5` for `k = k0, k0+1, ...` while
  `cand >= lower - 1e-4` (i.e. a 0.5 px grid strictly below `upper`), with the
  same exact-`lower` append rule. If the first grid point is already below
  `lower - 1e-4`, only the exact-`lower` fallback remains.

The result is always sorted descending.

## Binary search and measure (`0x144e8f780` + `0x144e8f610`, confirmed)

`fits(scale)` is true when `avail_w >= measured_w && avail_h >= measured_h`
(doubles compared with `comisd`). The solver binary-searches the descending
array for the first fitting candidate (largest fitting scale). If none fits it
returns false. Otherwise, it re-measures at the chosen scale only when
`|prev_scale - chosen| > 1e-8` or the previous `dl` byte differs from the
current `dl`; then it stores `out[+6] = mode` and returns true.

The measure helper lays the text out at the candidate size with
`WrapTextAt = dl ? avail_w : 0`, reads the measured size (`0x14185cdf0`), and
stores the fits flag at `out[+5]`.

## Layout overrides observed (confirmed)

Across all extracted widget layouts there are 14 `BCS_FitTextBlock` widgets
(13 `Font_Main`, 1 `Font_Heading`; sizes 14.4 to 80 px):

- `MinScale = 0.5`: 6 widgets
- `NoWrapMinScale = 0.5`: 4 widgets
- `NoWrapPreferredLanguages = ["ja", "zh", "th"]`: 2 widgets
- `FitVerticalAlignment = VAlign_Top`: 1 widget
- line height 0.8 / 0.9, margins, shadows, center justification as recorded in
  `analysis/text/fit_textblock_evidence.json` (`layout_scan`).

## Open questions / next probes

- Wrap/line-break shaping is Slate (`0x14185cdf0`/`0x14186eb80`) and is not
  reimplemented by the probe; the port uses its own recovered/metrics-driven
  text layout for the wrap pass and validates the solver grid/pass decisions
  with deterministic vectors.
- Applying `out[+0]`/`out[+6]` back into the widget render transform beyond the
  wrapper (`0x144e91ad2..`) is only partially decoded; a runtime pixel capture
  from the original game would close the final layout parity gap.

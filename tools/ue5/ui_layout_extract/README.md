# ui_layout_extract (task e06)

Decodes the shipped UE5 WidgetBlueprint packages (`WB_*` / `WBP_*`) with
[CUE4Parse](https://github.com/FabianFG/CUE4Parse) `1.2.2.202612` and writes
deterministic, derived JSON layout metadata to `analysis/ui/layouts/`.

It reads the original Windows game cache only (`C:\dgps4-cache\original\...`);
no original game files, textures, fonts, audio or raw package bytes are
copied or committed.

## Requirements

- .NET 10 SDK (project targets `net10.0`)
- Original game cache populated by `python bin\ps4-fetch.py ensure`
  (`Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.{pak,ucas,utoc}` and
  `Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`)
- A `.usmap` mapping. Cooked packages are unversioned
  (`PKG_UnversionedProperties`) and cannot be decoded without one. By default
  the tool generates a temporary mapping from the shipping executable with
  `UsmapGenerator.Generate` into `%TEMP%\dgps4_e06_ui_layout_extract.usmap`;
  the mapping is not committed.

## Usage

```powershell
dotnet run --project tools\ue5\ui_layout_extract -c Release -- `
  --out-dir analysis\ui\layouts
```

Options:

| Option | Default | Meaning |
| --- | --- | --- |
| `--paks <dir>` | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks` | Mounted pak/ucas/utoc directory |
| `--out-dir <dir>` | `analysis\ui\layouts` (relative to cwd) | Output directory; **recreates `<out-dir>\widgets`** and overwrites `index.json` and `screens.json` |
| `--exe <shipping.exe>` | `<paks>\..\..\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | Used to generate the `.usmap` when `--mappings` is not given |
| `--mappings <file.usmap>` | generated from `--exe` | Reuse an existing mapping instead of generating one |
| `--game <EGame>` | `GAME_UE5_8` | CUE4Parse version container |
| `--assets <list>` | all mounted `WB_*`/`WBP_*` widget packages | Semicolon/comma list or `@file` of package paths (content-relative like `Bacchus/Art/UI/Title/WB_Title.uasset` or full mount keys). Useful for spot checks |

Discovery default: every mounted `.uasset` whose file name starts with `WB_` or
`WBP_` is loaded and kept only if it exports a non-`Default__`
`WidgetBlueprintGeneratedClass`. In the shipped build that is 101 of 101
candidates; skipped non-widget candidates and load failures are listed in
`index.json`.

## Outputs

- `analysis/ui/layouts/index.json` — schema `dgps4.ui_layout_index/1`: mapping
  provenance (without host paths), totals, per-screen totals, and one entry per
  widget package (class hierarchy, root widget, screen groups, counts, widget
  JSON path, failures).
- `analysis/ui/layouts/screens.json` — schema `dgps4.ui_layout_screens/1`:
  screen-group aggregates with primary/secondary package lists and totals.
- `analysis/ui/layouts/widgets/<Content-relative-path>.json` — one file per
  package, schema `dgps4.ui_widget_layout/1`: class/CDO metadata, pre-order flat
  widget list with normalized slots, texts, animations, asset refs and issues.
  Engine plugin content keeps its pak path under `widgets/Engine/Plugins/...`.

See `analysis/ui/layouts/README.md` for the full field schema and caveats.

## Determinism and safety

- Packages, screens, asset refs, maps and reference lists are sorted with
  ordinal comparisons.
- Floats are rounded to 4 decimals (`AwayFromZero`), `-0` is normalized to `0`;
  NaN/Infinity are emitted as strings.
- Files are UTF-8 without BOM, LF line endings, trailing newline. No timestamps,
  machine names, absolute host paths or mapping file paths are written.
- No texture/font/audio payloads are extracted; only object reference paths are
  recorded.

## Verification

```powershell
dotnet build tools\ue5\ui_layout_extract -c Release
dotnet run --project tools\ue5\ui_layout_extract -c Release --no-build -- --out-dir analysis\ui\layouts
```

Re-running should produce identical hashes for `index.json`, `screens.json` and
all 101 widget files. The committed JSON outputs were produced by the command
above and total `3302029` bytes across 103 JSON files; `index.json` sha256
`dc46786499a603639c3c7efc06cdbcb8b640a361bb004f70153bc017a0a8e315`,
`screens.json` sha256
`22aa8b3531093d900471676d880a8f17e2a606151b61877be29641af91d5a508`.

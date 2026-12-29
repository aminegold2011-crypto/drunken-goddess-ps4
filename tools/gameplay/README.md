# Gameplay data extraction (task b09)

This directory contains the deterministic extractor used to produce
`analysis/gameplay/skill_items.json` for task **b09 — Bar / drink / skill-item
rule research**.

Everything is derived from the original Windows UE5.6 build in
`C:\dgps4-cache\original` (never committed). No iOS-port artifact is read,
referenced, or required.

## Files

| Path | Purpose |
| --- | --- |
| `extract_b09.py` | Self-contained Python parser for the main IoStore container (`.utoc`/`.ucas`), Zen package headers, unversioned property headers, localization tables, and the gameplay data assets. Emits `analysis/gameplay/skill_items.json`. |
| `cue_meta_dump/` | Small C# helper using `CUE4Parse 1.2.2.202612` (`EGame.GAME_UE5_6`, empty type mappings) to resolve package import/export metadata that is awkward to recover from hashed Zen import IDs in pure Python. |
| `meta_targets.txt` | Sorted list of the 157 target asset basenames (62 data assets + 17 localization tables + 10 bar-system assets + 68 skill-effect blueprint classes). |
| `../../analysis/gameplay/skill_items.json` | Generated inventory manifest (source of truth for extracted identifiers, imports, payload hex, localization text, evidence levels, and gaps). |

## Prerequisites

- Python 3.10+ (stdlib only; Oodle is called through `ctypes`).
- .NET SDK 10 for `cue_meta_dump` (NuGet restore of `CUE4Parse 1.2.2.202612`).
- An Oodle data decompression DLL compatible with this build. The local run
  used `oodle-data-shared.dll` from the WorkingRobot/OodleUE
  `2026-06-04-1357` `clang-cl-x64-release.zip` release. The DLL is **not**
  committed (external binary; do not add binaries to the repo). Pass its path
  with `--oodle`.

## Reproduce

Run from the repository root. Paths below are the fleet defaults; change them
if the original cache or Oodle DLL lives elsewhere.

### 1. Build resolved import/export metadata

```powershell
dotnet run --project tools/gameplay/cue_meta_dump/cue_meta_dump.csproj -- `
  "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks" `
  "C:\Users\RDP\AppData\Local\Temp\opencode\b09\meta_clean.json" `
  "tools/gameplay/meta_targets.txt"
```

Expected final line: `packages=157 errors=0` (an MSB3246 warning about a
non-managed native DLL in the NuGet package is harmless and was observed in
the local run).

`meta_targets.txt` can be regenerated from the container directory index by
matching basenames:

- `DA_Drink_NNNN` (12), `DA_SkillItemV2_NNNN` (18), `DA_SkillItem_NNNN` (3),
  `DA_FamSkillItem_NNNN` (19), `DA_FamSkillItem_Deck`, `DA_FamTrickCutIn`,
  `DA_DeckTemplateNN` (4), `DA_KeyItem_*` (3), `DA_MainGameRule`
- `DA_LocalizeTextData_*` (17)
- `BP_Drink`, `BP_DrinkPlacementHandler`, `BP_SkillItem`,
  `BP_SkillItemPlacementHandler`, `BP_DrinkEffect_*`, `BP_DrinkResultEffect_*`,
  `SM_DrinkPlane` (10)
- `BP_SkillEffect_*`, `GA_FamSkillEffect_*`, `GA_SkillEffect_*` (68)

### 2. Extract the manifest

```powershell
python tools/gameplay/extract_b09.py `
  --paks "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks" `
  --oodle "C:\Users\RDP\AppData\Local\Temp\opencode\b09\oodle\bin\oodle-data-shared.dll" `
  --meta "C:\Users\RDP\AppData\Local\Temp\opencode\b09\meta_clean.json" `
  --out "analysis\gameplay\skill_items.json"
```

Expected console output:

- `wrote analysis\gameplay\skill_items.json bytes 363711`
- summary: `drinks=12`, `skill_items_v2=18` (`active=10`, `buff_debuff=8`),
  `skill_items_legacy=3`, `fam_skill_items=19`, `fam_skill_item_deck=1`,
  `fam_trick_cutin=1`, `deck_templates=4`, `key_items=3`,
  `main_game_rule=1`, `bar_system_assets=10`, `effect_catalog_assets=68`,
  `localization_tables=17`, `localization_entries_total=1447`
- `oodle_decompress_calls 68`
- `missing_localization_keys` contains only `SYS_01RUL_10_00` and
  `SYS_01RUL_10_01` (a real data gap; see `extraction_gaps` G3).

The run is deterministic: two runs over the same inputs produced identical
SHA-256 `3310DEFB806711A41C2C00B29E1BE4148F40315BBDF38770F02E006C54199DBE`
(363,711 bytes).

## What the Python parser covers

- Main IoStore `.utoc` (version 8, 5,970 TOC entries, 24,930 compression
  blocks, 5,365 files with paths) and `.ucas` chunk reads; Oodle blocks are
  decompressed through `OodleLZ_Decompress`.
- Zen package headers (name batch, import map, export map, payloads) and
  unversioned property headers (schema property indices + zero masks).
- `DA_LocalizeTextData_*` tables: 15 languages per table, per-entry key and
  strings, trailing 4 zero bytes. `DA_LocalizeTextData_System` spells
  `zh-Hans`/`zh-Hant`/`pt-BR` differently from the other 16 tables; labels are
  canonicalized to the `Drink` table casing while preserving raw labels under
  `localization.language_label_variants`.
- Drink IDs/keys/textures/base+bonus skill imports; V2 skill item IDs, exact
  text-key sets, localized level descriptions, card textures, scripts, media,
  effect blueprint classes, and effect export raw payloads with candidate
  numeric interpretations; legacy 3-item layout (embedded Japanese
  name/description, two GUID strings, texture); FamRule items (keys, names,
  descriptions, ability classes, GA blueprints, icons); deck/template payloads;
  key items; main game rule raw payload and resolved references; bar-system
  assets; skill-effect class catalog.

## Evidence boundaries / known gaps

The full machine-readable list is `extraction_gaps` in
`analysis/gameplay/skill_items.json`. Summary:

- **No `.usmap`/type mappings**: target packages use unversioned properties
  (`PackageFlags 0x80002200`; legacy skill items `0x80042200`). Property names
  and exact types cannot be recovered with CUE4Parse empty mappings; the
  manifest records schema indices, raw payload hex, and candidate scalar
  interpretations only. Field semantics are deliberately not claimed.
- **Main `.pak` v12** was not decoded; only the IoStore container is covered.
- **FamRule 10 localization** (`SYS_01RUL_10_00/01`) is absent from all 17
  localization tables even though `DA_FamSkillItem_0010` references it.
- **Effect semantics** (e.g. 90/30/60, +1..+4/-1..-4, 2.0/3.0) are candidate
  decodes; confirm against `BP_SkillEffect_*` / `GA_FamSkillEffect_*` bytecode
  or runtime tests before treating them as rules.
- **Drink ABV fields** are not decoded from payload bytes; only localized
  rule text mentions specific ABV values (e.g. Water -3, Hellspirytus 9).

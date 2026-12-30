# p45 helper (agent-12) — live-exe INI matrix, exe anchors, and p12/p73 differential conformance

Independent verification slice for task **p45** (save/profile/settings serialization
dossier). All work here is helper-owned (`*_agent12_*`, `tests/rev/p45_agent12_live/`,
`tests/rev/test_p45_agent12_conformance.py`, `reports/helpers/p45-agent-12.md`) and does
not modify owner artifacts (`analysis/rev/save_functions.json`, `docs/rev/save_dossier.md`,
`tools/rev/p45_save_probe.py`, `tests/rev/p45_vectors/`, `reports/tasks/p45.md`).

## 1. Scope and independence

Three disjoint deliverables, all reproducible from the committed scripts and the original
Windows shipping build (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):

1. **Static anchors** (`tools/rev/p45_agent12_anchor_probe.py` → `analysis/rev/p45_agent12_anchors.json`):
   PE identity, GVAS magic/version comparisons, `LoadSettings` version gate, UGameUserSettings /
   BCS_GameUserSettings vtables and save functions, path-building functions and their string refs.
2. **Live-exe behavioral matrix** (`tools/rev/p45_agent12_live_probe.py` →
   `analysis/rev/p45_agent12_live_matrix.json`, vectors in `tests/rev/p45_agent12_live/`):
   120 isolated launches of the real exe against the real `%LOCALAPPDATA%` settings path, each
   case starting from a controlled profile state and observing the post-exit files.
3. **p12 (Python) vs p73 (C++) differential conformance**
   (`tools/rev/p45_agent12_conformance.py` + `tools/rev/p45_agent12_p73_driver.cpp` →
   `analysis/rev/p45_agent12_conformance.json`): both implementations run on the same 16 GVAS
   and 181 unique INI inputs (live vectors + each peer's own fixtures/vectors).

All behavior statements below are observed from the committed artifacts; hypotheses and
environment-specific effects are labeled explicitly.

## 2. Provenance

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `tools/rev/p45_agent12_live_probe.py` | 47,126 | `0080e8370090d391540f171bfd4052899be02209dd02318224e8fa77fd1989b1` |
| `tools/rev/p45_agent12_anchor_probe.py` | 17,667 | `26beac5e278546408f70d4fb6c89d133201693bc333baa00f034950128699649` |
| `tools/rev/p45_agent12_conformance.py` | 31,690 | `adc0d65c807ad316376b7af41ab4ecc2d2704dcdcf4a9dc7d95bc607c5c4f15e` |
| `tools/rev/p45_agent12_p73_driver.cpp` | 20,095 | `e1deb8ef9a186e5d2f689523ae594ab0442ab8c6dbbcbc1dac7a243b6bb3502b` |
| `analysis/rev/p45_agent12_anchors.json` | 29,977 | `1831557f44ac992f1e2ad389e6d36ae589ff777515b4ac0d73a8f536f3f6ee80` |
| `analysis/rev/p45_agent12_live_matrix.json` | 1,645,919 | `e1faa635be25b93d081fac12e1ba87b601637596ad746993df950ab116754620` |
| `analysis/rev/p45_agent12_conformance.json` | 963,739 | `2f008c8bf662312f5e5e141c120bc26a1a381ff4fd595b8ba9661d14b0008d0c` |
| `analysis/rev/p45_agent12_capture/GameUserSettings.ini` | 1,932 | `f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7` |
| `analysis/rev/p45_agent12_capture/UINavigation.ini` | 9,060 | `1ebb2aef795b99213497c0bf13880278651fdb5cf1a7bfc27205bd336dd1660d` |
| `tests/rev/p45_agent12_live/` (246 `.ini` vectors) | 533,387 | per-file hashes recorded in matrix JSON and checked by test |

JSON manifests are stored LF-normalized per the repository `analysis/**/*.json text eol=lf`
policy. The vector directory and capture directory each carry a `.gitattributes` with
`* -text -eol` so mixed CRLF/LF, BOM, invalid-UTF-8, and CRLF capture bytes survive checkouts
byte-exactly; their hashes are pinned in the matrix JSON and regression test.

Conformance toolchain recorded in the JSON: MinGW `g++.exe` 14.2.0
(`x86_64-posix-seh-rev2, Built by MinGW-Builds project`), compiled driver EXE SHA-256
`7aef2afc460c98a3c57d9fc8fa3f1dc66c41f252f00fa9cefcd74044f5886e49`; 14 p73 sources
combined SHA-256 `97eeedb326517d882838d09d2f5a1419daf7b96fa5fde48ff5a09a7853cb37d1`;
p12 codec (`tools/gameplay/bcs_save_codec.py`) 81,811 bytes SHA-256
`7330025dd32aad82cb2d6fa4215b70352f47c2b4b384631797c628f4fb61361f`.
Peer worktrees used at capture time: p12 at commit `44d88732056ee871a6e3350112b660eca55e849f`,
p73 at commit `eb2366b15ef2adf6f247cbbcca55e03f253b241f`.

## 3. Reproduce

```powershell
# From repo root. Requires the original exe for 1 and 2; 3 requires both peer worktrees;
# step 4 requires none of them (committed evidence only).

# 1. Anchors (read-only on exe)
python tools\rev\p45_agent12_anchor_probe.py `
  --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe `
  --out analysis\rev\p45_agent12_anchors.json

# 2. Live matrix (~5 min; wipes/restores %LOCALAPPDATA%\DrunkenGoddessReflux\Saved)
python tools\rev\p45_agent12_live_probe.py `
  --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe `
  --out analysis\rev\p45_agent12_live_matrix.json `
  --vectors-dir tests\rev\p45_agent12_live `
  --capture-dir analysis\rev\p45_agent12_capture

# 3. Differential conformance (fresh compile of driver; ~30-60 s)
python tools\rev\p45_agent12_conformance.py `
  --p12-root C:\Users\RDP\AppData\Local\Temp\opencode\p12 `
  --p73-root C:\Users\RDP\AppData\Local\Temp\opencode\p73 `
  --cxx C:\mingw64\bin\g++.exe `
  --work-dir C:\Users\RDP\AppData\Local\Temp\opencode\p45_conf_build `
  --out analysis\rev\p45_agent12_conformance.json

# 4. Deterministic regression test over committed artifacts
python -m unittest discover -s tests/rev -p "test_p45_agent12_conformance.py" -v
```

## 4. Static anchors (all verified)

PE: image base `0x140000000`, SizeOfImage `0x93de000`, 8 sections
(`.text`, `.rdata`, `.data`, `.pdata`, `.msvcjmc`, `_RDATA`, `.rsrc`, `.reloc`).

Code anchors (disassembled at file-backed VAs, bytes matched):

- GVAS magic compare at `0x142890283`: `cmp dword ptr [rsp+0x50], 0x53415647` (`"GVAS"`), followed by
  `je 0x14289029e`.
- GVAS file-version compare at `0x1428902f1`: `cmp dword ptr [rsp+0x54], 3`; `jl 0x142890308`.
- `LoadSettings` version gate in function `0x142895750`:
  `cmp dword ptr [rsp+0x54], 5` at `0x142895841`, `jne 0x142895a44` at `0x142895846`.
  This is the static counterpart of the live Version=5 gate behavior below.

vtables and functions:

- `UGameUserSettings` vtable `0x146f10d60`: `+0x2d8` → `0x1428a1f90` (ValidateSettings, 202 insns),
  `+0x2e0` → `0x142890ae0` (LoadSettings, 186), `+0x2e8` → `0x14289afd0` (SaveSettings, 134),
  `+0x318` → `0x14289c640` (SetToDefaults, 120).
- `BCS_GameUserSettings` vtable `0x147906290`: `+0x2d8` → `0x144db8e50` (**overridden** ValidateSettings, 274),
  `+0x2e0` → `0x142890ae0` (inherited LoadSettings), `+0x2e8` → `0x144d19b70`
  (**overridden** SaveSettings, 39 insns; calls base `SaveSettings` `0x14289afd0` at `0x144d19b79`
  and tail-jumps to `0x14118e5b0` at `0x144d19b8a`), `+0x318` → `0x14289c640` (inherited SetToDefaults).
- Save-path function `0x1461b1090` (93 insns, end `0x1461b1214`) contains RIP-relative references to
  `LOCALAPPDATA`, `DrunkenGoddessReflux`, `LocalLow`, `AllianceArts`, `PUKEY_GODDESS_SHOT_TRICK`, `%s.sav`.
- Save-enumeration function `0x1461b0cf0` (227 insns, end `0x1461b1089`) references `LocalLow`,
  `AllianceArts`, `*.sav`.
- String presence counts (UTF-16 / ASCII): `LocalLow` 1/0, `LOCALAPPDATA` 1/0, `AllianceArts` 1/0,
  `PUKEY_GODDESS_SHOT_TRICK` 4/2, `DrunkenGoddessReflux` 1/0, `GameUserSettings` 6/7, `.ini` 76/4,
  `UINavigation` 10/30.

## 5. Live-exe behavioral matrix

### 5.1 Method and caveats

Every case ran the exe with baseline args
`-nullrhi -nosound -windowed -ResX=640 -ResY=360 -unattended` (fresh-resolution cases override
`-ResX/-ResY/-windowed`). Before each case the real profile path was wiped and the intended input
files were written; after a bounded grace window the exe was killed (`killed=true`). "Observed
rewrite" (`rewritten`) means the watched file changed during the run, not that bytes differ from
input (a canonical rewrite of an already-canonical input, e.g. `control_rewrite_baseline`, is
`rewritten=false`). Mutated INI inputs carry a `sg.ResolutionQuality=50` canary so a rewrite is
forced and the output shows the normalized loaded values.

Run result: **120/120 cases completed** (run7, EXIT=0); 0 `timed_out`, 0 `exited_early`,
120 `killed`; 116 observed rewrite; 4 `no_rewrite_observed`
(`control_rewrite_baseline`, `readonly_file`, `uinav_control_rewrite`, `uinav_nondefault`).
Every case produced three files under `Saved/Config/`: `CrashReportClient/UECC-Windows-<hash>/CrashReportClient.ini`,
`Windows/GameUserSettings.ini`, `Windows/UINavigation.ini`.

Notes on earlier flakes: two cases (`int_empty_sens`, `version_4_with_engine`) initially timed out
under heavy VM load; after hardening the probe grace window and file-lock retries they completed
normally in run7 and all artifacts derive from that run. `readonly_file` leaves the settings file
untouched but still creates/rewrites canonical `UINavigation.ini`.

Vector export: 246 files, 533,387 bytes — 120 `.out.GameUserSettings.ini`, 116
`.in.GameUserSettings.ini` (fresh cases have no input settings), 4+3 `UINavigation.ini` pairs for
the fresh/control/garbage cases (the probe intentionally does not export every uinav output).
The test asserts the exact 246-file set and hashes match the matrix JSON.

### 5.2 Canonical fresh profile (confirmed)

`fresh_default_640x360` produced a 1,932-byte CRLF file, SHA-256
`f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7`, with section order
`[ScalabilityGroups]`, `[/Script/Bacchus.BCS_GameUserSettings]`,
`[/Script/Engine.GameUserSettings]`, `[/Script/Bacchus.BCS_UserSettingsSubsystem]`.

BCS section (49 keys) holds **both** the 16 Bacchus gameplay keys and the UGameUserSettings
engine keys (ResolutionSize, FullscreenMode, Version, FrameRateLimit, DesiredScreenWidth/Height,
VSync, HDR, etc.). Defaults observed: TextSpeedType `Normal`, volumes 100, mouse/gamepad
sensitivity 3, bSpecialScreenEffect True, SearchFieldOfView 80, SearchMoveSpeedPercent 100,
invert flags False, MoveKeyPreset `WASD`, BorderlessRenderResolution `(X=0,Y=0)`,
bBacchusDefaultsApplied/bMoveKeyPresetInitialized True; engine keys Resolution 640x360,
FullscreenMode 1, PreferredFullscreenMode 1, Version 5, FrameRateLimit `30.000000`,
Desired 1280x720, bUseVSync False, bUseDynamicResolution False, HDR False, Nits 1000,
PaperWhite/Luminance 203.000000. Engine section contains only
`bUseDesiredScreenHeight=False`; subsystem section only `LastWindowTitle=Drunken Goddess Reflux`.
`[ScalabilityGroups]` holds 12 `sg.*` values (sg.ResolutionQuality 100) — 12 engine-related keys
parsed separately from the 49-key BCS map.

`fresh_default_640x360`, `control_rewrite_canary`, `bacchus_defaults_applied_false`,
`version_4_bacchus_false` etc. converging on SHA `f438d2f362ed...` is expected: each rewrites to
the canonical default bytes.

**Environment-sensitive fresh launch:** `fresh_1280x720` and `fresh_ultrawide_1920x1080` both
settled at ResolutionSize 853x640 with Desired 1280x720 (byte-identical 1,932 B output SHA
`c9d5053983b9...`); `fresh_fullscreen_1280x720` produced 1,024x768 (1,934 B, SHA
`3a44a3079a35...`). These look like host-desktop/work-area clamps under this RDP session
(`-nullrhi`), not game constants. Do not encode 853x640/1024x768 as defaults; re-probe on a
normal 1080p desktop before drawing conclusions about resolution scaling or sg.ResolutionQuality
formula. This is a hypothesis consistent with the three observed outputs.

### 5.3 Version gate (confirmed)

- `Version` in the BCS section is authoritative. `version_both_5`, `version_bcs_bad_engine5`,
  and BCS=5 with Engine=4/abc pass the gate when BCS Version resolves to 5, preserving engine keys
  (e.g. `version_both_5` and `version_bcs_bad_engine5` both output 1,942 B SHA `40f25333bcb7...`,
  `version_bcs5_engine4` `9dad97078cd4...`, `version_bcs5_engine_bad` `0e1f4c20366f...`).
- If BCS Version is missing/unparseable, Engine-section `Version` is consulted:
  `version_engine_5_only` passes (out `1cb0a3870786...`, FrameRateLimit 60 kept, VSync forced True),
  while `version_engine_4_only`, `version_engine_bad_only`, and `version_bcs4_engine5` all fail
  (out `b3437df65c8a...`). `version_bcs4_engine5` failing despite Engine=5 proves BCS Version
  takes precedence when present.
- Gate failures (`version_4`, `version_6`, `version_missing`, `version_bad_word` → 1,928 B SHA
  `f52e596d80d4...`; `version_empty` → SHA `00a8f2f35b8e...`): engine/UGameUserSettings keys reset
  to defaults (FrameRateLimit `0.000000`, FullscreenMode 1, Resolution 640x360, bUseVSync False),
  while BCS-owned gameplay keys still load and are preserved (e.g. TextSpeedType Fast,
  SoundVolumeMaster 42), BCS output `Version=5`, Engine-section `Version` removed.
- `version_4_with_engine` (all non-default keys, Version=4) keeps all 16 BCS gameplay keys and
  `PreferredFullscreenMode=2`, resets engine values to defaults, writes `Version=5`, drops the
  conflicting Engine Version, and yields SHA `fb218f9b08a2...` (1,938 B) with
  `sg.ResolutionQuality=2.86457992` from the scalability/perf computation path (not a raw copy).
- `version_5_all_control` passes and preserves the full non-default engine payload (1,931 B, SHA
  `fe15a049c255...`; bUseHDRDisplayOutput False under `-windowed`).

### 5.4 FrameRateLimit / VSync rule (confirmed)

With the gate passing, input `FrameRateLimit=60.000000` + `bUseVSync=False`
(`frame_limit_fps60_vsync_false`) rewrites `bUseVSync=True` (out `bbce83a95980...`), same as
explicit VSync True. 0 / 144 fps with VSync False stay False (`version_bcs5...` variants and
`frame_limit_fps144_vsync_false` SHA `a56e64a54c22...`). Gate-failing Version=4 resets
FrameRateLimit to 0 and leaves VSync False.

### 5.5 Migration flags (confirmed)

- `bBacchusDefaultsApplied=False` triggers migration: resets TextSpeedType Fast→Normal, all four
  volume keys→100, both sensitivities→3, bUseVSync True→False, FullscreenMode 2→1,
  FrameRateLimit 60→`30.000000`, sets flag True. It does **not** touch other BCS keys
  (`bSpecialScreenEffect=False`, FOV 85, speed 110, invert flags True, MoveKeyPreset ArrowKeys,
  Borderless `(X=11,Y=22)`, ResolutionSize 1024x576, PreferredFullscreenMode 2,
  bUseDynamicResolution True are all preserved in `bacchus_migration_full`, output 1,946 B SHA
  `4d6a4fe5ad2e...`).
- `bMoveKeyPresetInitialized=False` and a missing flag (`move_key_preset_initialized_missing`,
  `bacchus_defaults_key_missing`) behave as unset → migrate: only MoveKeyPreset→`WASD` and flag→True
  (`move_key_migration_full` keeps TextSpeed Fast, volumes, sensitivities, 60fps/VSync True,
  FullscreenMode 2, output 1,927 B SHA `f7b88671f766...`).
- Fresh baseline flags already True; setting False on default values reproduces baseline SHA.
- `version_4_movekey_false` shows both paths run on a failing version: engine reset + MoveKey
  migration → `b3437df65c8a...`; `version_4_bacchus_false` with defaults → baseline `f438d2f362ed...`.

### 5.6 Enum / bool / int / IntPoint parsing (confirmed at INI level)

- **Enum**: only full `EBCS_TextSpeedType_*` names are accepted, trimmed and case-insensitive,
  canonicalized (`ebcs_textspeedtype_fast`, leading/trailing spaces → `EBCS_TextSpeedType_Fast`,
  output SHA `1b8e0a880f44...`). `EBCS_TextSpeedType::Fast`, bare `Fast`, invalid/member sentinel
  values are rejected and leave/fall back to `Normal` (identical to baseline SHA).
- **Bool**: accepted `True/False` any case, `1/0`, `yes/no`, with trimmed surrounding spaces
  (`True`,`True`,`False` etc.). `off`, `on`, `2`, `-1`, `random` are ignored leaving prior/class
  defaults (bSpecialScreenEffect stays True, bInvertLookYMouse stays False → baseline SHA).
  Empty value leaves class default (bInvert False, bSpecial True). `yes` parsed True,
  `no` parsed False (both keys) — note p12/p73 both reject `yes`/empty at typed level.
- **Int**: trimming, `+37`→37, fractional prefix `3.5`→3, trailing junk `42abc`→42, `007`→7,
  `0x10`→0, negative preserved (`-5`), overflow saturates int32 (`99999999999`→2147483647,
  `-99999999999`→-2147483648). Empty or alpha (`abc`) leaves prior/class default: for
  `LookSensitivityMouse` both `abc` and empty yield **5** (class default), not the migrated
  default 3 (out SHA `39061052bfec...`); `SoundVolumeMaster` alpha/empty yields 100.
- **IntPoint**: `(X = 11, Y = 22)`, `(x=11,y=22)`, `(X=11,Y=22)junk` all canonicalize to
  `(X=11,Y=22)` (out SHA `64ff1fb78d71...`); bare `(11,22)` rejected → `(0,0)`; negatives kept
  (`(-11,-22)`); overflow clamps X to 2147483647.

### 5.7 INI reader/writer quirks, duplicates, unknown keys, UINavigation (confirmed)

- Writer emits CRLF and starts every output with the generated
  `;METADATA=(Diff=true, UseCommands=true)` header; it preserves section/key order and unknown
  sections/keys, strips UTF-8 BOM (1,933→1,931 B, SHA `8ff10c850079...`), drops invalid-UTF-8
  lines (1,952→1,931 B, same SHA), normalizes LF/no-EOL/spaces-around-equals
  (`key_spaces_around_equals`, `lf_only_line_endings`, `no_trailing_newline` all →
  `8ff10c850079...`), drops user comment lines while keeping the generated metadata header,
  and appends missing keys/sections. Empty/garbage-only files rewrite to defaults
  (`f438d2f362ed...`). Garbage or semicolon comment lines inside BCS are ignored/dropped.
- `section_name_trailing_space` (`[/Script/Bacchus.BCS_GameUserSettings ]` at top, real section
  later): live exe drops the malformed trailing-space header and rewrites canonical baseline
  `f438d2f362ed...` (1,932 B). This directly resolves the p12-vs-p73 discrepancy in p12's favor.
- Duplicate keys are preserved in output (all occurrences kept, not deduplicated). Observed
  canonicalization: `dup_fast_then_bogus` (Fast then `...Bogus`) rewrites the last to `...Normal`
  while keeping the first `...Fast`; other duplicate pairs (`Slow/Fast`, `Fast/Slow`, `Bogus/Fast`,
  `Bogus/Slow`) are preserved verbatim including invalid `Bogus` lines. This is a quirky
  line-preserving writer behavior; report it as observed, do not infer general duplicate resolution.
- Unknown keys (`UnknownConfigKey`, GVAS-only `DialogueTextSpeedScale`, `bDialogueIgnoreUserTextSpeed`)
  are preserved with values trimmed; float-looking unknown values are passed through as text
  (`nan`, `abc`, `1e2`, `2.500000`, `0.5`, etc. observed in outputs) without typed validation.
  Lowercase key casing is preserved; `soundvolumemaster=42` is not matched to the BCS key and is
  left untouched.
- `readonly_file`: settings file left byte-identical (canary retained, SHA `53bdb01963e6...`),
  rewrite failure silent; canonical UINavigation created.
- `UINavigation.ini` canonical file is 9,060 bytes, CRLF (5 CRLF line endings), with the
  generated `;METADATA=(Diff=true, UseCommands=true)` header, one section
  `/Script/UINavigation.UINavDefaultInputSettings`, keys `DefaultEnhancedInputMappings=` (a single
  8,942-byte line) and `DefaultInputVersion=0`. Existing canonical or modified file (`DefaultInputVersion=7` +
  `CustomUnknownKey=hello`, 9,084 B SHA `a9c42a59e683...`) is preserved byte-identically (no rewrite).
  Garbage input is replaced by canonical 9,060 B SHA `1ebb2aef795b...`.

## 6. p12 vs p73 differential conformance

Harness: `tools/rev/p45_agent12_conformance.py` imported p12's Python codec and compiled
`p45_agent12_p73_driver.cpp` against p73's 14 save sources with MinGW g++ 14.2.0. Every unique
input is labeled with its source (`live/...`, `p12_static/...`, `p73_fixture/...`). The report
records raw parser/typed results, applied bytes, reserialization bytes/hashes, unknown-key lists,
and agreement booleans; the summaries below were independently recomputed in the regression test.

### 6.1 GVAS (16 fixtures)

- 15/16 byte/strict agree; **16/16 semantic agree**. One ordering-only difference:
  `p12_savegame_forward_props.sav` — both keep the same unknown-field set, but p12 lists
  `BCS_SaveGame.FutureByte`, `BCS_SaveGame.FutureStruct`, `BCS_SaveGame.SearchState.FutureNested`
  while p73 lists `SearchState.FutureNested` first. Resaved bytes still equal.
- Both parse generic 14, typed-parse 13, typed-fail-together 3:
  `bcs_savegame_file_version4.sav` and `p12_file_version2.sav` fail generic too (version gate);
  `bcs_savegame_future_data_version.sav` is generic-ok but typed-fail in both.
- Resave bytes equal input for 13/13 passing modern fixtures.

### 6.2 INI (181 unique inputs, 253 labels)

- Byte-strict agree 166; semantic agree 173; 15 `all_agree=false` (8 semantic disagreements +
  7 ordering-only diffs). Categories: `applied_equal` 8, `applied_semantic_equal` 1,
  `parse_ok_agree` 2, `typed_ok_agree` 5, `unknown_keys_equal` 1, `unknown_keys_sorted_equal` 1.
- Both parse OK 174; both typed-OK 137; both typed-reject 32.

**8 semantic disagreements (all reproduced live-exe behavior guides the verdict):**

| id | Input | p12 | p73 | Live exe | Closer |
|---:|---|---|---|---|---|
| 7 | `live/bom_utf8_nondefault.in...` (`a9fa201c3391...`, 1,933 B) | parse FAIL (BOM) | parse/typed OK | accepts, strips BOM → `8ff10c850079...` | **p73** |
| 119 | `live/invalid_utf8_comment.in...` (`cecb9eed7d64...`, 1,952 B) | parse FAIL (invalid UTF-8) | parse/typed OK | accepts, drops bad line → `8ff10c850079...` | **p73** |
| 14 | `live/bool_numeric_1_0.in...` (`40d09f729564...`) | typed FAIL (bool 1/0) | typed OK | accepts 1→True, 0→False → `3f4d5357495c...` | **p73** |
| 16 | `live/bool_tok_0.in...` (`48d490fbd5ad...`) | typed FAIL (bool 0) | typed OK | accepts 0→False | **p73** |
| 18 | `live/bool_tok_1.in...` (`369db3ac1971...`) | typed FAIL (bool 1) | typed OK | accepts 1→True | **p73** |
| 111 | `live/intpoint_lowercase.in...` (`0b8d1aef419f...`) | typed FAIL (IntPoint lowercase) | typed OK | accepts `(x=11,y=22)` → `(X=11,Y=22)` | **p73** |
| 117 | `live/intpoint_spaces.in...` (`e5e7ad2d270e...`) | typed FAIL (IntPoint spaces) | typed OK | accepts `(X = 11, Y = 22)` → `(X=11,Y=22)` | **p73** |
| 142 | `live/section_name_trailing_space.in...` (`47ffad5f6d80...`, 1,972 B) | treats `[BCS ]` as foreign section: 33 unknown engine keys, applied unchanged 1,972 B | trims section name, injects 16 BCS keys into `[BCS ]`, applied 2,396 B | drops malformed header, canonical 1,932 B `f438d2f362ed...` | **p12** |

Actionable interpretation for owners:

- p12 should relax INI decoding to tolerate a leading UTF-8 BOM and invalid UTF-8 bytes the way
  the live writer does (or match the agreed policy), and p12's typed bool/IntPoint parsers are
  stricter than both p73 and live (bool `0/1`, lowercase/spaced IntPoint, and line-preserving
  handling of numeric bool tokens).
- p73 should **not** trim arbitrary section header names: live treats `[/... ]` with trailing
  whitespace as a distinct/dropped section, and p12's behavior (unknown section) is closer on that
  probe. At minimum p73 should not inject BCS keys into a whitespace-suffixed header.
- Both strict typed parsers reject 32 inputs that the live exe accepts/defaults (strict bool rejects
  `yes`/`on`/empty; strict enum rejects lowercase; strict int/IntPoint reject trailing junk/overflow).
  The live behavior is permissive with default/fallback semantics; if the typed layer is meant to
  model load behavior rather than validate edge-case configs, this gap should be documented or
  aligned deliberately. Neither codec is authoritative on these tokens; the live matrix is.

**7 ordering-only diffs (semantic agree true):** ids 2 (`bacchus_defaults_key_missing`),
120/121 (`key_case_lowercase_soundvolume` in/out), 124 (`missing_keys_volume_and_preset`), 132
(`move_key_preset_initialized_missing`), 177 (`p12_settings_gvas_keys.ini`), 179
(`p12_settings_minimal.ini` + `game_user_settings_minimal.ini`). Cause: when inserting missing
keys, p12 emits schema order while p73 appends at end of section. Both reserializations are
semantically equal. Live-exe outputs confirm it appends missing keys at the end of the section
(e.g. `missing_keys_volume_and_preset.out` ends the BCS section with `SoundVolumeMaster=100`,
`MoveKeyPreset=WASD`; `bacchus_defaults_key_missing.out` ends with
`bBacchusDefaultsApplied=True`), so p73's append order matches live while p12's schema-order
insertion differs byte-wise.

## 7. Regression test

`tests/rev/test_p45_agent12_conformance.py` is a dependency-free `unittest` suite (24 tests)
reading only committed JSON/capture/vector files. It checks:

- anchors: PE identity/sections, all 3 code anchors bytes/opcodes, vtables + 4 slots each,
  overridden save function call/tail targets, function lengths, string refs, save-path RIP refs;
- live matrix: 120 unique cases, exact 4 no-rewrite cases, 3 produced files per case, capture
  hashes, exact 246-file / 533,387-byte vector set with every per-file size/SHA matching matrix,
  fresh defaults/section layout, version-gate pass/fail hashes and reset semantics, 60fps/VSync
  rule, enum/bool/int/IntPoint expectations, migration behavior, writer/duplicate/BOM/read-only/
  UINavigation quirks;
- conformance: toolchain hashes vs committed sources, recomputed GVAS/INI summaries, exact
  semantic-disagreement IDs/labels/outcomes, ordering-only IDs, typed-fail-both count and probes.

Latest run (after one test-script fix removing a stale GVAS `parse_ok` key access):
`Ran 24 tests in 0.061s — OK`.

## 8. Handoff / remaining probes

- p45 owner (agent-54) can lift `analysis/rev/p45_agent12_anchors.json`,
  `analysis/rev/p45_agent12_live_matrix.json`, and the live-vector directory directly into the
  dossier; they are standalone and hash-pinned.
- p12/p73 owners should treat section 6 as an actionable differential report; the live matrix
  resolves 7 of 8 semantic disagreements toward p73 and 1 toward p12, while flagging 32 strict-typed
  rejections that the live exe tolerates.
- Re-probe resolution/sg.ResolutionQuality behavior on a non-RDP 1080p desktop before encoding any
  resolution-clamp constant; the current 853x640 / 1024x768 fresh-launch values are host-dependent
  observations.
- Not covered by this helper slice (owner/other helpers): actual GVAS savegame round-trip from a
  live play session (only INI settings were live-probed), UINavigation mappings content decoding,
  and console/PS4 runtime behavior.

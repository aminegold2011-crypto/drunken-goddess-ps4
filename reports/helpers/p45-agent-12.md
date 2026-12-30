# p45 — helper agent-12: live-exe INI behavioral matrix, exe anchors, and p12/p73 differential conformance

## Summary

Independent p45 helper slice on branch `agent-12/help-p45`. No owner files touched; all
artifacts are `*_agent12_*` helper files under `analysis/rev/`, `docs/rev/`, `tests/rev/`,
`tools/rev/`, plus this report.

Delivered three reproducible evidence products against the original Windows shipping exe
(151,393,064 bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):

1. **Static exe anchors** — PE identity, GVAS magic/version comparisons, Version=5 gate,
   UGameUserSettings/BCS_GameUserSettings vtables and save functions, save-path string refs.
2. **Live-exe matrix** — 120 isolated launches on the real `%LOCALAPPDATA%` profile path with
   controlled INI inputs (fresh, version gate, migrations, enum/bool/int/IntPoint tokens,
   duplicates, writer quirks, BOM/invalid UTF-8, read-only, UINavigation), with 246 exported
   vector files and a canonical fresh-profile capture.
3. **p12 vs p73 differential conformance** — fresh-compiled p73 C++ driver + p12 Python codec run
   over 16 GVAS inputs and 181 unique INI inputs (253 labels), with exact disagreements and
   live-exe adjudication.

A dependency-free regression suite (`tests/rev/test_p45_agent12_conformance.py`, 24 tests)
re-verifies every hash, count, live observation, and conformance summary from committed files.

## Findings

### Anchors (all matched)

- PE base `0x140000000`, SizeOfImage `0x93de000`, 8 sections.
- GVAS magic `cmp dword ptr [rsp+0x50], 0x53415647` at `0x142890283`; file-version
  `cmp dword ptr [rsp+0x54], 3; jl` at `0x1428902f1`.
- Version=5 gate: `cmp dword ptr [rsp+0x54], 5` at `0x142895841`,
  `jne 0x142895a44` at `0x142895846`, inside function `0x142895750`.
- `UGameUserSettings` vtable `0x146f10d60`: `+0x2d8=0x1428a1f90` ValidateSettings,
  `+0x2e0=0x142890ae0` LoadSettings, `+0x2e8=0x14289afd0` SaveSettings,
  `+0x318=0x14289c640` SetToDefaults.
- `BCS_GameUserSettings` vtable `0x147906290`: `+0x2d8=0x144db8e50` override Validate,
  `+0x2e0=0x142890ae0` inherited Load, `+0x2e8=0x144d19b70` override Save (calls base at
  `0x144d19b79`, tail-jumps `0x14118e5b0` at `0x144d19b8a`), `+0x318=0x14289c640` inherited
  SetToDefaults.
- Save-path function `0x1461b1090` RIP-references `LOCALAPPDATA`, `DrunkenGoddessReflux`,
  `LocalLow`, `AllianceArts`, `PUKEY_GODDESS_SHOT_TRICK`, `%s.sav`; enumeration function
  `0x1461b0cf0` references `LocalLow`, `AllianceArts`, `*.sav`.

### Live-exe matrix (120/120 completed)

Run7 exited 0: 120 unique cases, 0 `timed_out`, 0 `exited_early`, 120 killed, 116 rewrite
observed, 4 no-rewrite (`control_rewrite_baseline`, `readonly_file`, `uinav_control_rewrite`,
`uinav_nondefault`); every case produced the 3 expected config files. Two earlier timeout flakes
(`int_empty_sens`, `version_4_with_engine`) were load-related and pass after grace-window/file-lock
hardening.

- Fresh canonical `GameUserSettings.ini`: 1,932 B CRLF SHA
  `f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7`; 4 sections; BCS section
  has 16 BCS keys + 33 inherited UGameUserSettings keys in the same section; Engine section only
  `bUseDesiredScreenHeight=False`; subsystem section `LastWindowTitle=Drunken Goddess Reflux`.
- Fresh `UINavigation.ini`: 9,060 B LF SHA
  `1ebb2aef795b99213497c0bf13880278651fdb5cf1a7bfc27205bd336dd1660d`; modified canonical file
  (9,084 B SHA `a9c42a59e683...`, `DefaultInputVersion=7`, unknown key preserved) is left
  byte-identical; garbage input is replaced with canonical bytes.
- Fresh resolution launches are host-environment sensitive: 1280x720 and 1920x1080 windowed both
  wrote ResolutionSize 853x640 (SHA `c9d5053983b9...`), fullscreen 1280x720 wrote 1024x768 (SHA
  `3a44a3079a35...`). Documented as an RDP/work-area observation/hypothesis; re-probe on a normal
  desktop before encoding clamp constants.
- Version gate: BCS `Version` authoritative; Engine `Version` is fallback only when BCS is
  missing/unparseable. `version_engine_5_only` passes (out `1cb0a3870786...`); `version_bcs4_engine5`,
  `version_engine_4_only`, `version_engine_bad_only` fail (out `b3437df65c8a...`);
  `version_both_5`/`version_bcs_bad_engine5` pass (`40f25333bcb7...`);
  `version_4`/`version_6`/`version_missing`/`version_bad_word` fail (`f52e596d80d4...`).
  On failure engine keys reset to defaults but BCS gameplay keys still load/preserve, BCS output
  `Version=5`, Engine Version removed. `version_4_with_engine` preserves all 16 BCS keys and
  `PreferredFullscreenMode=2`, resets engine values, outputs `fb218f9b08a2...` with
  `sg.ResolutionQuality=2.86457992`.
- FrameRateLimit 60 + VSync False forces VSync True (`bbce83a95980...`); 0/144 keep False.
- Migrations: `bBacchusDefaultsApplied=False` resets TextSpeed→Normal, 4 volumes→100, both
  sensitivities→3, VSync→False, FullscreenMode→1, FrameRateLimit→30, flag→True, while preserving
  bSpecialScreenEffect=False, FOV 85, speed 110, invert flags True, MoveKeyPreset ArrowKeys,
  Borderless `(X=11,Y=22)`, Resolution 1024x576, PreferredFullscreenMode 2, DynamicResolution
  True (`bacchus_migration_full` SHA `4d6a4fe5ad2e...`). Missing/false MoveKey flag resets only
  MoveKeyPreset→WASD and flag→True (`move_key_migration_full` SHA `f7b88671f766...`).
- Parsing tokens: enum trims/case-folds full `EBCS_TextSpeedType_Fast` only (lowercase/spaces
  accepted → canonical, SHA `1b8e0a880f44...`); colon/bare/sentinel/invalid rejected→Normal.
  Bool accepts True/False any case, 1/0, yes/no, trimmed; ignores off/on/2/-1/random and leaves
  defaults. Int trims, accepts `+37`→37, `3.5`→3, `42abc`→42, `0x10`→0, `007`→7, saturates
  int32 overflow; invalid/empty leaves class/current default (`LookSensitivityMouse` abc/empty→5,
  not migrated 3; SHA `39061052bfec...`). IntPoint accepts spaces/lowercase/trailing junk with
  canonical `(X=11,Y=22)` SHA `64ff1fb78d71...`, rejects bare tuple→(0,0), preserves negatives,
  clamps overflow X.
- Writer/INI: BOM stripped (1,933→1,931 B), invalid UTF-8 line dropped (1,952→1,931 B, both SHA
  `8ff10c850079...`), comments dropped, CRLF output, missing keys appended at end of section,
  missing sections appended, `[BCS ]` trailing-space header dropped, duplicates preserved
  verbatim (except `...Fast` followed by `...Bogus` rewrites second to `...Normal`), unknown and
  GVAS-only keys preserved with trimmed values (nan/abc/1e2 passed as text), lowercase key not
  matched to BCS key, read-only file silently untouched (SHA `53bdb01963e6...`).

### Conformance (live adjudicates)

- GVAS 16: byte/strict agree 15, semantic agree 16; only `p12_savegame_forward_props.sav` differs
  in unknown-field order (set equal, resave bytes equal). Generic OK 14, typed OK 13 both,
  typed-fail-both 3 (`bcs_savegame_file_version4.sav`, `p12_file_version2.sav` generic+typed fail;
  `bcs_savegame_future_data_version.sav` generic OK/typed fail). Resave equals input 13/13.
- INI 181 unique inputs / 253 labels: byte-strict agree 166, semantic agree 173; 15 disagreements
  (8 semantic + 7 ordering-only). Both parse OK 174, typed OK 137, typed-fail-both 32.
- **8 semantic disagreements:** ids 7 (BOM) and 119 (invalid UTF-8) — p12 parse fails, p73
  accepts, live accepts → p73 closer; ids 14/16/18 (bool 1/0) and 111/117 (IntPoint lowercase/
  spaces) — p12 typed fails, p73 typed OK, live accepts/canonicalizes → p73 closer; id 142
  (`[BCS ]` trailing-space section, 1,972 B input) — p12 treats as foreign (33 unknown engine
  keys, applied unchanged 1,972 B), p73 trims and injects 16 BCS keys (2,396 B), live drops the
  malformed header and writes baseline `f438d2f362ed...` → p12 closer.
- **7 ordering-only diffs:** ids 2, 120, 121, 124, 132, 177, 179 (semantic equal); p12 inserts
  missing keys in schema order, p73 appends at end of section. Live outputs confirm append-at-end
  (e.g. `missing_keys_volume_and_preset.out` ends BCS with `SoundVolumeMaster=100`,
  `MoveKeyPreset=WASD`), so p73 matches live byte order and p12 differs.
- **32 typed-fail-both:** both strict typed parsers reject inputs live tolerates (bool yes/on/
  empty, enum lowercase, int trailing junk/overflow, IntPoint trailing junk, float nan/abc).
  Documented as strict-parser vs live permissive fallback gap for owners.

## Changes

- `tools/rev/p45_agent12_anchor_probe.py` (17,667 B, SHA
  `26beac5e278546408f70d4fb6c89d133201693bc333baa00f034950128699649`) — exe anchor verifier.
- `tools/rev/p45_agent12_live_probe.py` (47,126 B, SHA
  `0080e8370090d391540f171bfd4052899be02209dd02318224e8fa77fd1989b1`) — 120-case live runner.
- `tools/rev/p45_agent12_conformance.py` (31,690 B, SHA
  `adc0d65c807ad316376b7af41ab4ecc2d2704dcdcf4a9dc7d95bc607c5c4f15e`) and
  `tools/rev/p45_agent12_p73_driver.cpp` (20,095 B, SHA
  `e1deb8ef9a186e5d2f689523ae594ab0442ab8c6dbbcbc1dac7a243b6bb3502b`) — p12/p73 harness.
- `analysis/rev/p45_agent12_anchors.json` (29,977 B, SHA
  `1831557f44ac992f1e2ad389e6d36ae589ff777515b4ac0d73a8f536f3f6ee80`) — all anchors verified.
- `analysis/rev/p45_agent12_live_matrix.json` (1,645,919 B, SHA
  `e1faa635be25b93d081fac12e1ba87b601637596ad746993df950ab116754620`) — live matrix.
- `analysis/rev/p45_agent12_conformance.json` (963,739 B, SHA
  `2f008c8bf662312f5e5e141c120bc26a1a381ff4fd595b8ba9661d14b0008d0c`) — conformance results.
  (JSON manifests are LF-normalized per repo `analysis/**/*.json text eol=lf` policy; hashes above
  are the committed LF bytes.)
- `analysis/rev/p45_agent12_capture/{GameUserSettings.ini,UINavigation.ini}` — canonical captures
  plus `.gitattributes` (`* -text -eol`) preserving CRLF bytes.
- `tests/rev/p45_agent12_live/` — 246 `.ini` vectors, 533,387 B, plus `.gitattributes`
  (`* -text -eol`) preserving mixed CRLF/LF, BOM, and invalid-UTF-8 fixture bytes.
- `tests/rev/test_p45_agent12_conformance.py` (47,755 B, SHA
  `541a72e66703edfed63a854eab4caa5dd18dbbee0e3f4f887e5d7cf5ac4eff20`) — 24-test artifact suite
  including byte-exact `.gitattributes` guards.
- `docs/rev/p45_agent12_live_and_conformance.md` (26,405 B, SHA
  `10462de58567b46162387b79850612014f284e442d945e89d3700146b943b532`) — full dossier-style notes.
- `reports/helpers/p45-agent-12.md` — this report.

## Verification

- Live run: `python tools\rev\p45_agent12_live_probe.py ...` (run7) → EXIT=0, "wrote ... 120
  cases"; 120 unique, 0 timed_out, 0 exited_early, all killed; 246 vectors / 533,387 B.
- Conformance: `python tools\rev\p45_agent12_conformance.py --p12-root ... --p73-root ... --cxx
  C:\mingw64\bin\g++.exe --work-dir ... --out analysis\rev\p45_agent12_conformance.json` → EXIT=0;
  toolchain g++ 14.2.0, driver EXE SHA `7aef2afc460c98a3c57d9fc8fa3f1dc66c41f252f00fa9cefcd74044f5886e49`,
  p73 14 sources SHA `97eeedb326517d882838d09d2f5a1419daf7b96fa5fde48ff5a09a7853cb37d1`, p12 codec
  SHA `7330025dd32aad82cb2d6fa4215b70352f47c2b4b384631797c628f4fb61361f` (81,811 B).
- Peer tests observed earlier: p12 `python -m unittest discover -s tests/gameplay -p
  "test_bcs_save_codec.py" -v` → 73 tests OK; p73 `python tools\save\run_host_tests.py --cxx
  C:\mingw64\bin\g++.exe --build-dir ...` → ctest 4/4, dg_save_tests 31/1186, bcs_save 693 checks
  0 failures.
- Regression suite: `python -m unittest discover -s tests/rev -p
  "test_p45_agent12_conformance.py" -v` → `Ran 24 tests in 0.048s — OK` (after adding the byte-exact
  `.gitattributes` guards). Initial draft failed once with `KeyError: 'parse_ok'` on GVAS p12
  results (GVAS schema uses `generic_ok` not `parse_ok`); fixed and reran green. No unchecked items
  remain. A staged-index check (`git show :<path>` hashes) confirms committed blobs keep the vector
  and capture CRLF/BOM bytes matching the matrix JSON.
- Delivery sequence run from `C:\dgps4-a12` for this report:
  `python bin\ps4-git.py deliver 12 p45 "p45 helper: live-exe matrix, anchors, p12/p73 conformance"`,
  `python bin\fleet-board.py validate p45 --agent 12 --helper`, and
  `python bin\fleet-board.py helper-done p45 --agent 12 --note "p45 helper delivered: 120-case live
  matrix, anchors, p12/p73 conformance, 24-test suite"`.

## Handoff / Next steps

- Owner agent-54 has already delivered p45 v2 (`agent-54/p45 @96de3f3`) with helpers 11/12/44/50/57
  listed pending; this helper branch is available for fold as an addendum (live-vector matrix +
  adjudicated p12/p73 discrepancies + regression suite).
- p12/p73 owners (agents 51/52): act on the 8 semantic disagreements (p73 closer on 7, p12 closer
  on `[BCS ]` section trimming) and decide policy for the 32 strict-typed rejections of live-tolerated
  tokens; re-run `p45_agent12_conformance.py` after changes and refresh the JSON hash in the test.
- Re-probe fresh resolution/sg.ResolutionQuality on a standard non-RDP 1080p desktop before any
  clamp/formula constants; current 853x640/1024x768 outputs are host observations.
- Not in scope of this helper slice: live play-session GVAS save capture (only INI settings were
  live-probed), UINavigation huge mapping content decode, console/PS4 runtime behavior.

# fix10 — helper agent-51: BCS/GVAS/INI differential audit and live-schema parity

## Summary

Independent, non-overlapping helper audit of the in-flight `fix10` BCS save
persistence work (owner `agent-30`): C++ save codec vs the repo Python
reference codec (`tools/gameplay/bcs_save_codec.py`), plus the four live
original captures (GameData run1/run2, SystemData, GameUserSettings.ini) and
the live-original schema. I built a standalone C++ probe against the owner's
6-file working-tree snapshot (`C:\dgps4-a30\repo`, branch `agent-30/fix10` not
yet pushed to origin at audit time), fuzzed 1313 deterministic GVAS/INI
inputs (2746 case/mode pairs), ran a 2260-pair typed-loader mutation
differential on live GameData/SystemData, and analysed the live INI/GVAS
schema against port defaults.

Headline results:

* **HIGH blocker confirmed on the newer snapshot:** the SaveDataVersion cap
  is still `3` (`bcs_save.hpp:50`, `bcs_save.cpp:1058/1074/1198/1214`), so both
  strict and tolerant C++ typed loaders reject the live original GameData
  (`SaveDataVersion=19`). The Python reference also caps at 3
  (`bcs_save_codec.py:1444`), which masks the bug in a naive differential.
  Raising the cap in an analysis-only copy changes **804** typed results and
  exposes **42 status + 46 byte** C++/Python divergences on mutated inputs.
* **All unmutated originals/fixtures agree:** strict/tolerant GVAS, typed
  SystemData, and INI parse/apply round-trip the valid fixtures and the live
  INI byte-identically across C++ and Python; C++ `ini_apply` on the live
  2232-byte original INI reproduces it byte-for-byte (`sha256
  270902ab...`). Fresh empty-INI apply is 464 B `sha256 e57b3c0a...` in both.
* **Real gaps found:** C++ typed readers ignore the property `tag_byte` and
  the `/Script/CoreUObject` DateTime leaf package; C++/Python disagree on
  missing-NUL tolerance; typed save canonicalization (header/trailer/leading
  byte) and non-ASCII string handling differ; the two languages have
  **conflicting committed tests** for missing-key INI insertion order; Python
  corrupts a section-only INI with no trailing EOL; C++/Python differ on
  BOM, whitespace IntPoint, empty Name, and duplicate-key counting.
* **Not verified (blocker):** owner RuntimeEngine/bcs_runtime wiring, legacy
  scan/copy integration, PS4/Orbis build and ELF, and board acceptance were
  not in the snapshot / not pushed. All evidence is host-only; PS4 console
  verification remains console-PENDING.

## Findings

### 1. Owner snapshot reviewed

Snapshot copied read-only from `C:\dgps4-a30\repo\src\save` (branch
`agent-30/fix10`; `git ls-remote origin refs/heads/agent-30/fix10` empty at
review time). Base commit of my branch: `a520f1f10b4615923f5560f90e2937974afea171`.

| file | bytes | sha256 |
|---|---|---|
| `include/dg/save/bcs_save.hpp` | 17387 | `07482896b1513becd734bf8d3f3629a771fe6030b17be7f4e295041bb1778fae` |
| `include/dg/save/gvas.hpp` | 8681 | `9703bb8d7603ac75cd514532a1d139b8941bc7f18796eb674cca8aa6e00a6b1f` |
| `include/dg/save/save_io.hpp` | 2419 | `b8f7fce13f383ae4cdb801be8eaf57c3c77aaf2cf757d9470f8005bb8d1a9c29` |
| `src/bcs_save.cpp` | 74603 | `bdbc38a3f83c91cd91fc9cc9e6532a013a3d3148bec9df1623b2f645850fe69a` |
| `src/gvas.cpp` | 47214 | `e101b7845e4163ebebfdd33b30e7a3a2681fbf1a22cba5519261033c0d054a21` |
| `src/save_io.cpp` | 23164 | `6e487d937982f65a4e92d25a365e1988d05e781fd78fad761a572d57df1d959c` |

Compared with agent-43's prior review, `bcs_save.hpp`, `gvas.hpp`,
`bcs_save.cpp`, `gvas.cpp` are unchanged; only `save_io.hpp/.cpp` changed
(added `directory_exists`, `list_directory`, `remove_directory`; Windows
`GetFileAttributesW`/`FindFirstFileW` paths plus POSIX `stat`/`opendir`/`rmdir`
branches). The probe compiled and ran with these files; the POSIX branch was
not compiled on Windows (agent-12 Orbis build covers it).

### 2. SaveDataVersion cap — HIGH blocker still present

* `bcs_save.hpp:50`: `constexpr int32_t kCurrentBcsSaveDataVersion = 3;`
  with comment "real captures carry SaveDataVersion=3" — contradicted by the
  live original GameData capture (`SaveDataVersion=19`, 2190 B, `sha256
  29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72`).
* Both `load_bcs_savegame` / `load_bcs_savegame_tolerant` call the same
  `bcs_savegame_from_properties` check at `bcs_save.cpp:1058`; writers refuse
  too (`:1074`). Probe output on the live GameData:
  `gd_strict` and `gd_tolerant` → `ERR UnsupportedVersion "BCS_SaveGame.SaveDataVersion 19 is newer than supported version 3"`;
  `gvas_strict`/`gvas_tolerant` succeed (2190 B, FNV `c7ecd44d...`).
  Live SystemData (SDV 1) → both strict and tolerant OK (1866 B, FNV
  `22813731...`).
* In the typed mutation run, the owner probe rejects all **402** live
  GameData-derived cases in both modes; the analysis-only cap-raised copy
  (`owner_snapshot_nocap`, private work tree, never applied to owner/repo
  sources) changes **804** statuses (389 `gd_strict` + 415 `gd_tolerant`).
* Python reference has the same cap (`bcs_save_codec.py:1444`), so the
  cross-language fuzz alone cannot surface this; agent-2 is concurrently
  working the Python codec SDV slice (per board helper note). Owner and
  agent-2 need one consistent policy: accept live SDV 19 (at minimum on
  tolerant load) without dropping unknown/newer properties, and make the
  writer emit a supported version (or preserve parsed version) consistently.

### 3. Live GVAS typed decode (Python, analysis-only SDV-cap bypass)

* GameData: class `/Script/Bacchus.BCS_SaveGame`, SDV 19, 0 unknown
  properties, 6 fields differ from port defaults: `SaveDataVersion` 19 vs 0,
  `UnlockedDrinkIDs` `[10, 20]` vs `[]`, `SeenSkillRanks` `{1:0, 2:0, 3:0}`
  vs `{}`, `AlcoholMax` 15 vs 0, `Coins` 100 vs 0, `LastSavedTime`
  `639343702546640000` vs 0. Run1 vs run2 differ only in `LastSavedTime`
  (`639343705084250000` in run2). Properties: `SaveDataVersion` Int,
  `UnlockedDrinkIDs` Array, `SeenSkillRanks` Map, `AlcoholMax` Int, `Coins`
  Int, `LastSavedTime` StructProperty(DateTime, `/Script/CoreUObject`, size 8).
* SystemData: class `/Script/Bacchus.BCS_SystemSaveGame`, SDV 1,
  `CultureName='en'`, 0 unknown properties; port default is SDV 0,
  `CultureName=''`.
* Risk to watch in owner wiring: a loader that starts from defaults and only
  applies known fields must preserve these live values (especially
  `UnlockedDrinkIDs`, `SeenSkillRanks`, `AlcoholMax`, `Coins`,
  `LastSavedTime`, `CultureName`), not overwrite them with defaults. The
  fresh port GameData/SystemData defaults are materially different from the
  live originals.

### 4. Differential fuzz (owner snapshot probe vs Python reference)

1313 corpus files, 2746 (case, mode) pairs, 0 crashes/hangs, wall 1.09 s.
Totals: `agree_ok=1830`, `agree_err=816`, `status_mismatch=41`,
`bytes_mismatch=59`, `code_diff=34`.

| mode | total | agree_ok | agree_err | status_mismatch | bytes_mismatch | code_diff |
|---|---|---|---|---|---|---|
| gvas_strict | 1255 | 810 | 400 | 18 | 27 | 17 |
| gvas_tolerant | 1255 | 881 | 329 | 18 | 27 | 17 |
| gd_strict | 55 | 21 | 34 | 0 | 0 | 0 |
| gd_tolerant | 55 | 22 | 33 | 0 | 0 | 0 |
| sys_strict | 4 | 4 | 0 | 0 | 0 | 0 |
| sys_tolerant | 4 | 4 | 0 | 0 | 0 | 0 |
| set_strict | 1 | 0 | 1 | 0 | 0 | 0 |
| set_tolerant | 1 | 0 | 1 | 0 | 0 | 0 |
| ini_parse | 58 | 49 | 8 | 1 | 0 | 0 |
| ini_apply | 58 | 37 | 12 | 4 | 5 | 0 |

Columns are additive (`total = agree_ok + agree_err + status_mismatch +
bytes_mismatch`); `code_diff` is a subset of `agree_err`. All mismatches are
on mutated/synthetic inputs; no unmutated `.sav` fixture or live capture
(`GameData`, `GameData_run2`, `SystemData`, `GameUserSettings.ini`)
mismatched. (Two fixture INIs, `game_user_settings_minimal.ini` and
`p12_settings_gvas_keys.ini`, mismatch only on `ini_apply` bytes due to the
insertion-order contract conflict below.)

* **GVAS status mismatches (18/mode, 36 total):** C++ `parse_gvas` eagerly
  validates NUL terminators, FString/array bounds and type-tree shape; Python
  parses opaque payloads. C++ rejects 18 mutated cases Python accepts
  (`ParseError` vs `OK`): missing-NUL class/type-tree/property/engine-branch/
  Str values, out-of-bounds FString/UTF-16 lengths, array count out of
  bounds. This is stricter C++ validation, not silent corruption; the team
  should decide the canonical contract, but for loading real saves C++ being
  stricter on corrupt mutations is safe.
* **GVAS bytes mismatches (27 distinct cases ×2 modes = 54):** all are
  non-ASCII corruptions in TypeTree node names (`flip`/`randflip` live
  cases; len deltas +12 for 15 cases, +14 for 2, +15 for 1, +20 for 9).
  Cause: C++ `GvasFString::from_text` (`gvas.cpp:610-689`) decodes bytes ≥0x80
  as UTF-8 and replaces invalid bytes with U+FFFD, so re-serializing
  `tree.name` (`gvas.cpp:470`) inflates/changes the FString; Python's
  serializer preserves raw node-name bytes. Valid ASCII fixtures and all
  live captures round-trip byte-exact. Low real-world impact (live TypeTrees
  are ASCII), but it is a real C++/Python serialization divergence.
* **GVAS code diffs (17 distinct cases ×2 modes = 34):** header length
  mutations (`hdr_*__branch_len_*`): C++ `ParseError`, Python
  `UNSUPPORTED_VERSION`; both reject.
* **INI status/bytes mismatches:** see section 6.

### 5. Typed-loader mutation differential (live GameData/SystemData)

1130 live-capture-derived cases (base captures plus flip/header/truncation/
SDV/random mutations) × 2 typed modes = 2260 pairs. Owner probe (SDV cap 3)
vs analysis-only nocap probe vs Python reference with its cap bypassed
in-process:

* `owner_vs_nocap_status_diff=804` (all live GameData cases; owner
  `UnsupportedVersion` → nocap `OK` mostly; 402 cases × 2 modes).
* Post-bypass C++ nocap vs Python: `agree_ok=1451`, `agree_err=721`,
  `status_mismatch=42`, `bytes_mismatch=46`, `code_diff=36` (all 36 code
  diffs are C++ `ParseError` vs Python `UNSUPPORTED_VERSION` on header length
  mutations; both reject).

Status divergences (42 = 21 cases ×2 modes):

* **`py_reject_property_tag` (5 cases ×2 = 10):** C++ typed readers ignore
  `GvasProperty::tag_byte` (parsed in `gvas.cpp:383`, used only for bool at
  `:400`); Python `decode_value` enforces tag 0x00 for normal kinds, 0x08 for
  DateTime/IntPoint, 0x00/0x10 for bool (`bcs_save_codec.py:1311-1322`).
  C++ accepts, Python rejects: GameData `off2034` (`AlcoholMax` tag
  0x00→0xff), `off2168` (`LastSavedTime` tag 0x08→0xf7), `randflip 33`,
  `randflip 56`; SystemData `off1845`.
* **`py_reject_typetree_mismatch` (11 GameData cases ×2 = 22):** C++
  `read_datetime_prop` (`bcs_save.cpp:335-345`) checks `StructProperty` →
  child `DateTime` → kind/unknown_type but not the leaf
  `children[0].children[0].name == "/Script/CoreUObject"`; Python validates
  the full type-tree signature. C++ accepts mutated leaf package, Python
  `KIND_MISMATCH`: `flip off2150..2158` (inside `/Script/CoreUObject`),
  `randflip 00`, `randflip 52`. Same pattern exists in
  `read_int_point_prop` (`bcs_save.cpp:347-356`).
* **`cpp_reject_fstring_missing_nul` (5 cases ×2 = 10):** C++ `read_fstring`
  (`gvas.cpp:135-162`) requires the trailing NUL; Python tolerates its
  absence on these mutated inputs. C++ `ParseError`, Python `OK`: GameData
  `off47` (engine branch), `off1769`/`off2048` (property name); SystemData
  `off1852` (StrProperty value) and offset 47.

Bytes divergences (46 = 23 cases ×2 modes):

* **Header/trailer/leading-byte canonicalization (21 cases ×2 = 42):** C++
  typed writers rebuild a canonical GVAS header (leading byte 0, trailer
  `00000000`), Python `TypedFile` preserves the parsed
  `class_leading_byte`/`trailer` (`bcs_save_codec.py` typed save). Cases:
  GameData `hdr_*__leading_byte_1/2/255`, `hdr_*__trailer_gvas/ffffffff/00000001`,
  `flip off2186..2189` (trailer), `randflip 10` (post-class leading byte
  0x00→0x40 at offset 1749); SystemData same 6 `hdr` cases and `flip
  off1862..1865` (trailer). All real originals/fixtures have canonical
  leading 0 / zero trailer, so no valid-file impact; optional to preserve
  parsed header bytes for symmetry.
* **Non-ASCII typed string (2 SystemData cases ×2 = 4):** mutating
  `CultureName` bytes off1850/off1851 (`en` → non-ASCII): C++ `from_text`
  UTF-8 decode → U+FFFD (`fd ff 6e 00`) whereas Python preserves latin-1
  U+009A; only ASCII real data observed so no live impact.

### 6. Live INI schema parity and INI contract divergences

Live `GameUserSettings.ini` (2232 B, `sha256 270902ab...`): 81 CRLF lines,
4 sections — `[ScalabilityGroups]`, `[/Script/Bacchus.BCS_GameUserSettings]`,
`[/Script/Engine.GameUserSettings]`, `[/Script/Bacchus.BCS_UserSettingsSubsystem]`;
72 key lines total, 58 in the BCS section / 51 unique (7 duplicate lines:
`LastCPUBenchmarkSteps` ×2 at lines 59-60, `LastGPUBenchmarkSteps` ×7 at
lines 61-67); `;METADATA=(Diff=true, UseCommands=true)` comment near top;
blank lines at 75, 78 and 81; file ends `\r\n\r\n`. The 16 observed BCS keys are all
present in exact canonical order; 35 unique unknown inherited-engine keys.
Only typed field differing from port defaults is `BorderlessRenderResolution`
(live `(960,720)` vs default `(0,0)`). Fresh Python default INI is 464 B
`sha256 e57b3c0a...`, 1 section / 16 keys, missing the other 3 sections,
35 engine keys and `;METADATA`; C++ empty-INI apply produces the identical
464 B file.

C++ probe on live INI: `ini_parse` and `ini_apply` both produce 2232 B
byte-identical to the input (`sha256 270902ab...`), so parsing/applying the
real file loses nothing in C++. Python `apply_settings_to_ini` also preserves
all sections/lines except the missing-key insertion-order case below.

Confirmed INI divergences (all on synthetic/edited inputs):

1. **Insertion-order test-contract conflict:** C++ `add_key` appends missing
   keys at section end keeping existing key positions; Python inserts each
   missing canonical key after the previously processed canonical key.
   `src/save/tests/test_bcs_save.cpp:1513-1522` asserts C++ order
   (`keys[2] == bSpecialScreenEffect` on minimal INI), while
   `tests/gameplay/test_bcs_save_codec.py:1102-1129,1131-1145` asserts
   canonical order with GVAS-only keys at the end. Both test suites cannot
   hold simultaneously if C++/Python outputs must match. Live original always
   contains all 16 keys, so it cannot disambiguate. Byte differences observed:
   minimal INI both 444 B (`cpp fnv e8e0a2d6...` vs `py eac8444a...`),
   `p12_settings_gvas_keys.ini` both 511 B (`cpp 2178abe9...` vs
   `py dfd243f4...`).
2. **Python bug — section header with no trailing EOL:** input
   `[/Script/Bacchus.BCS_GameUserSettings]` (no EOL). C++ emits valid
   462 B with header on its own CRLF line; Python concatenates header and
   first key into one line (`[/Script/Bacchus.BCS_GameUserSettings]TextSpeedType=...`),
   i.e. a corrupt INI. Needs a Python fix + regression test.
3. **Duplicate-key API count:** C++ `IniDocument::keys()` returns raw key
   lines including duplicates (58 in live BCS section → probe `props=42`
   "unknown" lines, 42 = 58 − 16 known); Python `keys()` dedupes (51 unique →
   35 unknown keys). Settings values are identical; only count/API semantics
   differ. Could confuse callers/tests; document or align.
4. **BOM:** C++ accepts UTF-8 BOM + live INI and round-trips 2235 B; Python
   rejects `INI starts with a UTF-8 BOM` (`bcs_save_codec.py:1650`). Live
   original has no BOM.
5. **IntPoint whitespace:** C++ accepts `(X=960, Y=720)` and
   `( X=960 , Y=720 )` and normalizes on apply to canonical
   `(X=960,Y=720)` (2232 B = live output `270902ab...`); Python
   `_RESOLUTION_RE` (`bcs_save_codec.py:1623`) rejects both with
   `VALIDATION_FAILED`.
6. **Empty Name:** `MoveKeyPreset=` — C++ accepts/trims empty (2228 B);
   Python rejects `empty Name value` (`bcs_save_codec.py:1825`).
7. Agreement confirmed on: bad bool/enum/float, NaN/Inf, NUL byte, vertical
   tab/form feed, overly long value, missing BCS section, scalability-only
   INI, leading blank lines, corrupt line (both reject), CRLF/LF/CR/mixed
   EOL round-trips.

### 7. Valid base round-trip

Python reference on 27 committed `.sav` fixtures/vectors: 26 byte-exact, 1
expected rejection (`vector/p12_file_version2.sav`: `UNSUPPORTED_VERSION`
FileVersion 2 older than v3; the C++ strict probe also rejects it, both agree).
C++ strict rejects `bcs_savegame_file_version4.sav` (FileVersion 4) while
tolerant C++ accepts it (1763 B, FNV `cacd6e39...`); Python behaves the same
(`DEFAULT_POLICY` rejects FileVersion 4, `ORIGINAL_TOLERANT_POLICY` accepts
byte-exact), matching the intended tolerant loader design.

## Changes

Helper-only additions on branch `agent-51/help-fix10` (no owner source files
or other agents' files modified):

* `tools/rev/fix10_agent51_codec_probe.cpp` — C++ probe: strict/tolerant GVAS,
  typed BCS load/save, INI parse/apply, TSV output (status/code/len/FNV-1a-64/
  props/cls/detail).
* `tools/rev/fix10_agent51_build_probe.sh` — builds the probe with g++ C++17
  against the repo or `--save-root <owner snapshot>`.
* `tools/rev/fix10_agent51_extract_live.py` — materializes the four live
  original captures from `reports/evidence/fix10/agent43/original_live_captures.json`
  into a work dir with size/sha256 verification (no original bytes committed).
* `tools/rev/fix10_agent51_schema_analysis.py` — live INI/GVAS schema vs port
  defaults, fresh INI comparison, base round-trip, machine-readable JSON.
* `tools/rev/fix10_agent51_differential_fuzz.py` — deterministic corpus
  builder + C++↔Python differential runner (valid/mutated/truncated/boundary
  GVAS+INI).
* `tools/rev/fix10_agent51_typed_check.py` — typed mutation differential with
  optional analysis-only SDV-cap-raised probe.
* `tools/rev/fix10_agent51_inspect_case.py` — per-case C++/Python diff dumper.
* `tools/rev/fix10_agent51_README.md` — reproduction steps and key results.
* `reports/evidence/fix10/agent51/owner_snapshot_manifest.json`,
  `differential_summary.json`, `typed_mutations_summary.json`,
  `live_smoke_probe.json`, `ini_contract_divergences.json`,
  `schema_parity.json` — derived, compact evidence (no raw original captures).

## Verification

Toolchain: Windows, Python 3.12.10, `g++.exe (x86_64-posix-seh-rev2,
MinGW-Builds) 14.2.0` (Git bash), repo branch `agent-51/help-fix10` at
`a520f1f10b4615923f5560f90e2937974afea171` (base = `origin/agent-2/p95`
candidate).

Commands (run from `repo/`; work dir `C:\dgps4-a51\work\fix10_agent51`):

```bash
bash tools/rev/fix10_agent51_build_probe.sh \
  --save-root /c/dgps4-a51/work/fix10_agent51/owner_snapshot \
  --out /c/dgps4-a51/work/fix10_agent51/repo_verify/probe_owner
# built codec_probe.exe sha256 1d8aba31a0d1a1029192c891513ef5a44520d5478214691dc3671ecfba644c89
python tools/rev/fix10_agent51_extract_live.py \
  --captures-json ../work/fix10_agent51/original_live_captures.json \
  --out-dir ../work/fix10_agent51/repo_verify/live_extract
# 4/4 OK: GameData 2190 29699fef...; run2 2190 67899788...; SystemData 1866 7f28e230...;
# GameUserSettings.ini 2232 270902ab...
python tools/rev/fix10_agent51_schema_analysis.py \
  --live-dir ../work/fix10_agent51/live \
  --json-out ../work/fix10_agent51/repo_verify/schema_analysis.json
python tools/rev/fix10_agent51_differential_fuzz.py \
  --probe ../work/fix10_agent51/repo_verify/probe_owner/codec_probe.exe \
  --live-dir ../work/fix10_agent51/live \
  --cases-dir ../work/fix10_agent51/repo_verify/cases \
  --out ../work/fix10_agent51/repo_verify/differential_owner_full.json \
  --label owner-snapshot-portable --max-report 500
# corpus: 1313 files; manifest 2746 pairs; 0.63s; crashes=0;
# totals status_mismatch=41 bytes_mismatch=59 code_diff=34 agree_ok=1830 agree_err=816
python tools/rev/fix10_agent51_typed_check.py \
  --cases-json ../work/fix10_agent51/differential_owner_cases.json \
  --owner-probe ../work/fix10_agent51/repo_verify/probe_owner/codec_probe.exe \
  --nocap-probe ../work/fix10_agent51/probe_nocap/codec_probe.exe \
  --out ../work/fix10_agent51/repo_verify/typed_mutations_nocap.json \
  --manifest ../work/fix10_agent51/repo_verify/typed_mutations.tsv
# entries=2260 cases=1130; owner_vs_nocap_status_diff=804;
# nocap_vs_py status_mismatch=42 bytes_mismatch=46 code_diff=36 agree_ok=1451 agree_err=721
```

The analysis-only `probe_nocap` (`sha256 7aa93b85...`) is a private copy of
the owner snapshot with only `kCurrentBcsSaveDataVersion` set to `2147483647`
in `owner_snapshot_nocap/src/save/include/dg/save/bcs_save.hpp`; it was never
written into the owner snapshot, `repo/`, or any shared branch. Once the owner
lifts the cap, rerun step 5 with `--nocap-probe` omitted.

Live smoke probe (owner probe, key lines):

```
l0  gvas_tolerant OK  len=2190 fnv=c7ecd44db0f6df9b props=6 /Script/Bacchus.BCS_SaveGame
l1  gd_strict     ERR UnsupportedVersion (SaveDataVersion 19 newer than supported version 3)
l2  gd_tolerant   ERR UnsupportedVersion (same)
l3  gvas_tolerant OK  len=2190 fnv=a0ff78e370ca6857 (GameData run2)
l4  gd_tolerant   ERR UnsupportedVersion (run2)
l5  sys_strict    OK  len=1866 fnv=22813731637fe896
l6  sys_tolerant  OK  len=1866 fnv=22813731637fe896
l7  ini_parse     OK  len=2232 fnv=6c0dddd69b4500c1 props=4
l8  ini_apply     OK  len=2232 fnv=6c0dddd69b4500c1 props=42
l10 gd_strict     ERR UnsupportedVersion (file_version4 fixture, host accepts only 3)
l11 gd_tolerant   OK  len=1763 fnv=cacd6e3951946308
l12 gvas_strict   ERR UnsupportedVersion (p12_file_version2.sav, both reject)
```

Probe re-run from the committed tools reproduced the same corpus (1313),
counts (2746; 41/59/34/1830/816; typed 804/42/46/36/1451/721), live INI
byte-identity (`cpp ini_apply` dump `sha256 270902ab...` = input; empty-INI
dump 464 B `sha256 e57b3c0a...`), and inspect diffs recorded in the evidence
JSONs. `extract_live.py` re-run into a fresh directory verified all four
sha256 values OK.

## Handoff / Next steps

1. **Owner agent-30:** push `agent-30/fix10` so the fixed tree (RuntimeEngine,
   `bcs_runtime`, legacy scan, tests) can be fetched, built and re-audited;
   the 6-file snapshot could not verify wiring or the PS4 ELF. Then relax the
   SaveDataVersion cap for tolerant (and strict if agreed) load so live
   GameData v19 loads; align with agent-2's Python codec change (both cap
   sites: `bcs_save.cpp:1058/1074/1198/1214` and
   `bcs_save_codec.py:1444`). Re-run `fix10_agent51_typed_check.py` with the
   owner probe as both inputs; expected post-fix residual on live mutation
   corpus is the 42 status + 46 byte policy divergences below (unless the
   team decides to tighten C++/Python to one contract).
2. **C++ typed validation gaps to decide (recommended: validate in C++ or
   document divergence):** check `GvasProperty::tag_byte` in BCS typed readers
   (currently ignored, `gvas.cpp:383/400`), and validate the
   `/Script/CoreUObject` DateTime/IntPoint leaf package in
   `read_datetime_prop`/`read_int_point_prop` (`bcs_save.cpp:335-356`).
   Missing-NUL FString strictness (`gvas.cpp:135-162`) vs Python tolerance is
   the inverse direction; pick the strict contract.
3. **INI contract:** resolve the conflicting insertion-order tests
   (`test_bcs_save.cpp:1490-1522` vs `test_bcs_save_codec.py:1102-1145`) so
   C++ and Python agree on missing-key insertion; fix Python's section-only
   no-EOL corruption bug (add regression test); decide policy for BOM,
   IntPoint whitespace, empty Name, and duplicate-key `keys()` semantics.
4. **Serialization symmetry (low priority):** C++ `GvasFString::from_text`
   UTF-8→UTF-16 replacement vs Python raw-byte preservation for non-ASCII
   TypeTree/Str values; typed-save canonical vs preserved leading/trailer.
   Valid ASCII originals are unaffected.
5. **Re-run on the pushed branch:** every helper tool is portable
   (`tools/rev/fix10_agent51_*`, README has exact commands); re-run with
   `--save-root` pointing at the fixed tree once `agent-30/fix10` lands, and
   coordinate with agent-12's Orbis ELF verification and agent-43's 26-row
   acceptance harness. All findings here are host-only; **PS4 console
   persistence (GVAS/INI save/load on hardware) remains console-PENDING.**

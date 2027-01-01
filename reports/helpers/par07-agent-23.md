# par07 (helper agent-23) — P07-D corrupt / missing / legacy save handling vs original loader + legacy scan

## Summary

Row claimed: **P07-D** (corrupt/missing/legacy save handling, original loader
`0x142890130` and legacy scan/migration `0x1461b0cf0`), in the `par07` thread.

Independent evidence was produced against candidate commit
**`a520f1f10b4615923f5560f90e2937974afea171`** (`origin/agent-2/p95` tip, fetched
2027-01-01; worktree `C:\dgps4-a23\work\par07_a23\cand`, full Release build with
tests, 658/658 targets built) and the shipping Windows executable
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
`origin/main` (`b2ebf335`) does not contain the p95 save code; the probe pins the
p95 commit. If p95 advances, re-run the tool (one command, see Verification).

Verdict for the row: **MISMATCH (confirmed)**. The largest gaps are: the
original legacy `DrunkenGoddessReflux\*.sav` scan/migration is not implemented
on any host path; the C++ host loader hard-rejects container versions the
original loader accepts (`FileVersion >= 4`, and it would also reject a real
`FileVersion=2` legacy layout); and a `SystemData.sav` with `FileVersion=4`
causes the host runtime to mark it "newer", refuse overwrite and stall boot at
the Notice phase. The PS4 target does not read BCS GVAS saves at all and writes
legacy DGRS files under `/data/DrunkenGoddessReflux/save/save/...`.

Two owner P07-D table rows were refined by static disassembly: neither bad
magic (`g_badmagic`) nor `FileVersion=2` (`d_ver2`) is an explicit gate in
`0x142890130`. Bad magic jumps straight to the class FString read with the
error flag never re-checked; `FileVersion<3` takes a legacy one-i32 package
version branch. Probe31's rejections are therefore indirect (garbage class
name / 4-byte misalignment or malformed legacy body), not unconditional
version checks.

## Findings

| ID | Item | Original (evidence) | Port on a520f1f1 (observed) | Verdict |
|---|---|---|---|---|
| D1 | Legacy `DrunkenGoddessReflux/*.sav` migration | `0x1461b0cf0` scans and MoveFiles `*.sav` when active dir absent (static) | not wired anywhere on host; legacy files ignored and then orphaned (end-to-end runtime probe) | **MISMATCH (high)** |
| D2 | `FileVersion >= 4` | no upper bound; same `>=3` path (static; probe31 `c_ver4` accepted) | C++ rejects `UnsupportedVersion`; Python tolerant OK; runtime `FileVersion=4` SystemData → refuse overwrite, boot stalls at Notice | **MISMATCH (medium-high)** |
| D3 | `FileVersion < 3` legacy branch | legacy branch reads one i32 package version (static); no explicit reject; `FileVersion<2` skips custom-version block | C++ and Python (strict **and** tolerant) reject all `FileVersion != 3` / `< 3` | **MISMATCH (medium)** |
| D4 | `CustomVersionFormat` | only low byte dispatched (`movzx r8d, byte`; `3`→v3, `1`→fmt1, other incl `2`→fmt2); no reject | C++ and Python (both policies) reject any full i32 `!= 3` (e.g. `0x103`, `-2147483645`) | **MISMATCH (medium)** |
| D5 | Bad magic | sets flag, jumps to class FString read at stream offset 4 (header skipped, flag never re-checked); normal bad-magic file fails indirectly at class resolve | both reject immediately with `INVALID_ENVELOPE` (safe; outcome matches for `dv_badmagic`) | MATCH for normal files / **policy difference** |
| D6 | Trailing bytes after 4-byte trailer | no remaining-length check after object serialize call `0x142890546`; predicted accepted (static, not live-validated) | C++ `ParseError`; Python strict+tolerant `PARSE_ERROR` | **MISMATCH (low, host strictness)** |
| D7 | `SaveDataVersion > 3` | generic loader parses property; game-level gate not disassembled/probed | generic OK roundtrip; typed `UnsupportedVersion`; runtime refuses overwrite and stalls boot at Notice (`refused_newer=1`) | expected typed policy / **game-level UNPROVEN** |
| D8 | Class mismatch / empty class | loader instantiates class named in file; empty class → resolve fails; caller-side casts not inspected | C++ typed `KindMismatch`; Python `load_typed` dispatches by declared class (accepts cross-class); Python generic accepts empty class (C++ ParseError) | mostly MATCH; **Python divergence (low)** |
| D9 | Corrupt `SystemData.sav` | post-corruption game logic not probed | recovered to defaults, continues, overwrites corrupt file with no `.corrupt`/`.bak` quarantine | **original UNPROVEN**; data-loss risk, inconsistent with PS4 store |
| D10 | Malformed `GameUserSettings.ini` | corruption handling not probed | recovered defaults, overwrites malformed INI, no backup | **original UNPROVEN** |
| D11 | PS4 target persistence | original is Windows-only; PS4 is port policy (p27/p65 `/data/DrunkenGoddessReflux/<slot>.sav`) | `ps4_app` uses DGRS `PersistenceService` → `/data/DrunkenGoddessReflux/save/save/{profile,challenge,system}.sav`, `save/config/settings.sav`; BCS GVAS store unused on PS4 | **MISMATCH / architectural (high, known SAVE-04)** |
| D12 | Missing save (fresh install) | file-missing branch is outside loader; subsystem handling not disassembled | `not_found_defaults`, creates `SystemData.sav` 1866 B (sha `4f779c25…`) + default INI 464 B, reaches Title/Gameplay | MATCH (sensible baseline) |

### D1 — Legacy scan/migration is absent (end-to-end proof)

Original (static disassembly of the shipping exe):

- Slot path builder `0x1461b1090` builds
  `%LOCALAPPDATA% + ".." + "LocalLow" + "AllianceArts" + "PUKEY_GODDESS_SHOT_TRICK" + "%s.sav"`
  and calls `0x1461b0cf0` once behind a global guard at `0x1461b1246`
  (result byte stored at `0x1461b1252`).
- `0x1461b0cf0`: if active dir exists (IPlatformFile `[vtable+0x118]`
  DirectoryExists, `0x1461b0d4b`) → returns immediately (`jne 0x1461b106d`);
  otherwise builds legacy dir `LOCALAPPDATA + ".." + LocalLow + AllianceArts +
  "DrunkenGoddessReflux"` (`0x1461b0deb` call `0x1412c6290`), tests it
  (`0x1461b0e08`), enumerates `"*.sav"` (`0x14705fad0`, FindFiles
  `[vtable+0x200]` at `0x1461b0e3f`), calls MoveFile `[vtable+0x208]` per entry
  (`0x1461b0fc2`), counts moves, and if >0 calls one more IPlatformFile virtual
  `[vtable+0x1f8]` with the active-dir string (`0x1461b1004..0x1461b101e`; the
  slot's semantic was not resolved in this session — do not infer whether it
  deletes the legacy dir or creates the active dir). No content validation of
  moved files.

Port: `bcs_paths_for_host()` computes `legacy_save_root`, but `git grep
legacy_save_root` shows it is consumed only by `bcs_paths.cpp`/tests/docs; Python
only exposes the pure path helper `legacy_save_candidates`. No migration or
fallback scan runs before `BcsBootSaveStore::load()`.

End-to-end runtime probe (`rt_legacy` in the JSON): fake `%LOCALAPPDATA%` tree
with legacy `DrunkenGoddessReflux\SystemData.sav` (crafted `CultureName="ja"`,
sha256 `9820d1ca5f415be56f1944cc54fed2b218f5b6dae189304fa651dba6027a68c7`)
and `GameData.sav` (sha256 `1b01c3b0…`), active dir absent (the exact trigger
condition of `0x1461b0cf0`). After `dg_runtime.exe --local-app-data <fake>` ran
100 ticks of the boot script:

- legacy `SystemData.sav` and `GameData.sav` are still untouched (same hashes);
- the active dir was created with a **new** `SystemData.sav` (1866 B, sha256
  `4f779c2556ab23f669b610600fbe303cbce2785cd7659bbf0017f3d672686be1`, fresh
  defaults, language `en`), and no `GameData.sav`;
- boot trace: `boot 2|1|load_system_data|boot_checks|not_found_defaults`,
  summary `boot_active_language=en`.

Control `rt_control_active`: the same `SystemData.sav` placed directly in the
active dir gives `boot 2|1|load_system_data|boot_checks|ok`, summary
`boot_active_language=ja`, and the file is not rewritten (sha unchanged). Root
cause is therefore only the missing legacy scan, not the loader.

### D2 — `FileVersion >= 4` and the `FileVersion=4` SystemData boot stall

Original: `cmp [rsp+0x54],3; jl 0x142890308` at `0x1428902f1` with no upper
bound; `>=3` reads two i32 via `0x1412a15c0` at `0x142890301`. Owner probe31
`c_ver4` observed acceptance.

Port probe: `dv_fv4_patched`, `dv_fv5_patched`, `fx_file_version4` →
C++ `UnsupportedVersion` ("unsupported GVAS FileVersion 4 (host loader accepts
only 3)"); Python strict `UNSUPPORTED_VERSION`; Python tolerant (`strict=False,
max_file_version=None`) parses OK and typed load OK. C++ has no tolerant policy.

Runtime `rt_fv4_system` (crafted `bcs_system_culture.sav` with FileVersion
patched to 4, v3 body): boot trace
`recovered_corrupt:unsupported newer BCS_SystemSaveGame: UnsupportedVersion:
unsupported GVAS FileVersion 4 (host loader accepts only 3)`; summary_save
`refused_newer=1`, `system_version=0`; the file is preserved (sha
`37175469…` unchanged); summary `boot_phase=Notice`, `entered_gameplay=0`,
`boot_title_reached=0`. A container version the original loader loads is
therefore treated like a newer `SaveDataVersion` and blocks the host boot flow.

### D3 — `FileVersion < 3`

Original: `0x1428902f1` `jl 0x142890308` reads **one** i32 package version at
`0x142890319`, maps it through setter `0x141309eb0` (`{value,0}`) and rejoins at
`0x142890379`; `cmp [rsp+0x54],2; jl 0x142890426` at `0x1428903ad` skips the
custom-version block only for `FileVersion < 2`. There is no explicit version
rejection anywhere in `0x142890130`.

- `dv_fv2_v3layout` (v3 body with FileVersion patched to 2) would be misaligned
  by 4 bytes (one i32 vs two read) and fail later; this is consistent with
  probe31 `d_ver2` rejection rather than a version gate.
- `p12_file_version2.sav` is 44 zero-padded bytes (FileVersion=2, package
  version 504 then zeros); it fails the legacy body / empty class resolution
  indirectly. Ports: C++ `UnsupportedVersion`, Python strict+tolerant
  `UNSUPPORTED_VERSION` ("FileVersion 2 is older than the recovered v3 layout").
- `dv_fv2_legacy_crafted` (single i32 522, engine 4.27, cvf=2, count=0, class
  `BCS_SaveGame`) is rejected by both ports before reading the body; the
  original takes the legacy branch. Final acceptance of a real legacy file is
  **unproven** here because the fmt-2 custom-version container body
  (`0x1412fb29c`) was not decoded.

### D4 — `CustomVersionFormat` low-byte dispatch

Original: `0x1428903c5` reads an i32 into `[rbp-0x80]`, but `0x142890405` does
`movzx r8d, byte ptr [rbp-0x80]` before calling `0x1412fb1f0` at `0x142890412`.
Dispatch at `0x1412fb250`: byte 3 → v3 container, byte 1 → fmt1 parser
(`0x1412fb3d8`), other incl. byte 2 → fmt2 parser (`0x1412fb29c`). High bits of
the i32 are discarded: `0x103` and `0x80000003` are byte 3 and parse the v3
container normally; no format is rejected outright.

Port: `dv_cvf_lowbyte3_0x103` and `dv_cvf_highbit_low3` (v3 body unchanged) are
rejected by C++ ("unsupported CustomVersionFormat 259") and by Python under
**both** strict and `ORIGINAL_TOLERANT_POLICY` ("CustomVersionFormat 259 not
supported (only 3)"). `dv_cvf_1/2/0` are likewise rejected rather than
dispatched to other container parsers.

### D5/D6 — Bad magic, trailing bytes

- Bad magic: `0x142890283` mismatch stores `[rsp+0x54]=1` and jumps to
  `0x142890426` with the stream still at offset 4 (class FString read); the
  flag is never re-read afterwards. `dv_badmagic` (`XXXX` + valid header) thus
  fails indirectly at class resolution, matching probe31 `g_badmagic`'s outcome
  for a different reason. `dv_badmagic_class_at4` (`XXXX` + valid class FString
  + leading byte + `None` + trailer) is statically predicted to load; both
  ports return `INVALID_ENVELOPE`. Prediction is not live-validated.
- Trailing bytes: no end-of-stream check exists after the object virtual call
  `[rcx+0xc8]` at `0x142890546`. `dv_trailing_4` / `dv_trailing_1` are
  statically predicted accepted; C++ returns `ParseError: trailing bytes after
  GVAS trailer` and Python (both policies) `PARSE_ERROR: 4 unexpected trailing
  bytes after 4-byte trailer`. `dv_truncated_100` and `dv_empty` are rejected
  by all as expected (`PARSE_ERROR` / `INVALID_ENVELOPE`).

### D7/D8 — SaveDataVersion, class mismatch, empty class

- `bcs_savegame_file_version4`/`future_data_version` probes reproduce the owner
  baseline: generic C++ and Python parse OK and roundtrip; typed SaveDataVersion
  4 → `UnsupportedVersion` in C++ and Python strict **and** tolerant; runtime
  `rt_newer_system` (`SaveDataVersion=4` SystemData) → `refused_newer=1`,
  file preserved (sha `ea38229a…` unchanged), boot stuck at `Notice`
  (`entered_gameplay=0`). Original loader-level acceptance is static; the
  original game-level version gate was not inspected.
- Cross-class: C++ `load_bcs_savegame_file` on a System file and vice versa
  return `KindMismatch`. Python `load_typed` selects the schema from the declared
  class (so a cross-class file loads as its declared type); it has no expected
  class parameter — callers validating a slot must check separately. Original
  loader instantiates the declared class; caller-side casts were not inspected.
- `dv_class_empty`: C++ generic `ParseError: empty save game class name`; Python
  strict+tolerant generic OK (class `""`, roundtrip true), typed
  `KIND_MISMATCH`; original class resolve returns null → reject. Low divergence
  in the Python container layer.

### D9/D10 — Corrupt host saves and malformed INI (behavior recorded, original UNPROVEN)

- `rt_corrupt` (100-byte truncated SystemData): boot line
  `recovered_corrupt:ParseError: invalid custom version count`; continues and
  overwrites with fresh 1866 B `SystemData.sav` (sha `4f779c25…`).
- `rt_corrupt_badmagic` (`XXXX` + 64 zero bytes): boot line
  `recovered_corrupt:InvalidEnvelope: bad GVAS magic (expected 47 56 41 53)`;
  same overwrite. No `.corrupt` quarantine and no `.bak` is created. Contrast:
  the PS4 legacy DGRS `PersistenceService` quarantines corrupt primaries and
  recovers from `.bak`. Original post-corruption handling was not probed and is
  marked UNPROVEN, not claimed as a mismatch; the lack of backup on host is a
  data-loss risk.
- `rt_malformed_ini` (`p12_settings_malformed.ini`, 74 B sha `9c9de21b…`):
  Python `IniDocument.parse` → `PARSE_ERROR: INI line 3: malformed line 'this
  line has no equals sign'`; runtime summary_save `settings_found=1
  settings_parse_ok=0 settings_recovered=1 settings_written=1`, file replaced by
  464 B defaults (sha `e57b3c0a…`), no backup. `rt_missing` produces the same
  464 B default from absence. Original INI corruption handling was not probed.

### D11 — PS4 target uses DGRS under `save/save`, not BCS GVAS

`src/ps4_app/runtime_engine.cpp:323-339` resolves default
`PersistencePathOptions{app_name="DrunkenGoddessReflux"}`:
`resolveAppPaths` → `/data/DrunkenGoddessReflux/save`;
`PersistencePaths` then joins `save/profile.sav`, `save/challenge.sav`,
`save/system.sav`, `save/slots/slot_N.sav`, `config/settings.sav` and
`config/achievements.sav`. `probe_cpp paths` confirms the resulting composition:
`/data/DrunkenGoddessReflux/save/save/profile.sav`,
`/data/DrunkenGoddessReflux/save/save/system.sav`,
`/data/DrunkenGoddessReflux/save/config/settings.sav`,
`/data/DrunkenGoddessReflux/save/save/slots/slot_0.sav`; legacy root
`/data/drunken-goddess-reflux/settings.json` and `/saves/slot_0.json` (d09,
not original `*.sav`). The BCS path helper (`bcs_paths_for_ps4()`) returns
`/data/DrunkenGoddessReflux/{SystemData,GameData,ChallengeData}.sav` but is not
consumed by `src/ps4_app`. So on PS4, original-format saves are never read or
migrated and the port's legacy DGRS format is written at the doubled path
(known `SAVE-04` in `docs/RELEASE_GAPS.md`; independently reproduced here).

## Changes

Branch `agent-23/help-par07` (created from `origin/main` `b2ebf335`; helper
evidence only, no product code modified):

- `tools/ps4/par07/agent23/probe_p07d.py` — deterministic probe runner
  (variants, C++/Python codec comparison, path probe, `dg_runtime` runtime
  cases); sha256 `f3dfcdb48478539105c173dc75e4e4e64acc9444032474df11f382a6df138b20`.
- `tools/ps4/par07/agent23/probe_cpp.cpp` — C++ harness against candidate
  `libdg_save.a`/`libdg_persistence.a`; sha256
  `d2e686d21cdf56f4b5d3a6dc88e14de5d07a2c7ec339aa8ed4d771f52027e8ed`.
- `reports/evidence/par07/agent23/p07d_probe_results.json` — full evidence
  (100,372 B, sha256
  `ae8e8458b7f221b171bb34dcb8caba0c03f84d18cd2534c96e8a88abc0fa1f12`).
- `reports/evidence/par07/agent23/p07d_probe_stdout.txt` — digest
  (7,076 B, sha256 `00bdb28cc642dd4c44d003cb9c038d91b43913cbd26205c332e40512c33de6b1`).
- `reports/evidence/par07/agent23/candidate_tests.txt` — reproduced baseline
  test log (3,387 B, sha256 `9d2fbd23a0588c9b17bbeeb6213a2edb9a9c2440b8e0a56a8f62eb99ac4f56d9`).
- `reports/evidence/par07/agent23/.gitattributes` — `* -text`, pins evidence
  bytes against CRLF/EOL normalization.
- `reports/evidence/par07/agent23/rerun_20270101/` — fresh-RDP re-run evidence:
  `p07d_probe_results.json` (98,267 B, sha256
  `9b714c5a312ea4774d352861c16e090fff9dbb40448ac2cb784bd87721d3c9b0`),
  `stdout.txt` (7,046 B, sha256
  `4c647f2c43a9f0de060bf2cb386634c25595f6b0b4428b281c2d30f5d4814c28`),
  `compare.py` (1,177 B, sha256
  `ee8e5b9671849b0a584a1294f9eabf4f96c0831be146b18de798d84a848720bc`).
- `reports/evidence/par07/agent23/README.md` — reproduction instructions and
  provenance labels.
- `reports/helpers/par07-agent-23.md` — this report.

Correction note: the first helper commit (`0c24f5cb`) quoted the pre-commit
CRLF working-copy sizes/hashes for the three evidence files (`103,218` /
`1a3de89e…`, `7,125` / `c956cd13…`, `3,458` / `53c89423…`); the repo's
`* text=auto eol=lf` rule normalized those blobs to LF on commit, so those
numbers did not match the committed bytes. The values above are the exact
committed-blob SHA-256 values and `.gitattributes` (`* -text`) now prevents
any future EOL rewrite of this evidence directory.

## Verification

Environment: Windows RDP `C:\dgps4-a23`, MinGW g++ 64-bit, CMake + Ninja,
Python 3. Candidate worktree at `a520f1f10b4615923f5560f90e2937974afea171`.

Build (inside `C:\dgps4-a23\work\par07_a23\cand`):

```powershell
cmake -S . -B build-par07 -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=g++
cmake --build build-par07
# [657/658].. linked all targets, including build-par07\bin\dg_runtime.exe
```

Tests reproduced on the candidate (`candidate_tests.txt`):

| Target | Result |
|---|---|
| `dg_save_bcs_tests.exe` / `_ps4sim.exe` | `bcs_save tests: 693 checks, 0 failures` (both) |
| `dg_save_tests.exe` / `_ps4sim.exe` | `Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0` (both) |
| `dg_persistence_tests.exe` | `Summary: 25/25 tests passed, 0 failed checks` |
| `dg_runtime_app_tests.exe` | `Summary: 26/26 tests passed, 0 failed checks` |
| `dg_ps4_runtime_engine_tests.exe` | `dg_ps4_runtime_engine_tests: PASS` |
| `python -m unittest tests.gameplay.test_bcs_save_codec` | `Ran 73 tests ... OK` |

Probe run:

```powershell
cd C:\dgps4-a23\work\par07_a23\cand
python C:\dgps4-a23\repo\tools\ps4\par07\agent23\probe_p07d.py --candidate . ^
  --out C:\Users\RDP\AppData\Local\Temp\opencode\par07_a23\p07d_probe_results.json ^
  --work C:\Users\RDP\AppData\Local\Temp\opencode\par07_a23\run
```

Result counts from `p07d_probe_results.json`: 25 crafted/fixture variants x
C++ generic + typed + Python strict/tolerant; 3 crafted System fixtures; 8
`dg_runtime.exe` cases (`rt_missing`, `rt_legacy`, `rt_control_active`,
`rt_corrupt`, `rt_corrupt_badmagic`, `rt_newer_system`, `rt_fv4_system`,
`rt_malformed_ini`). Key hashes and outputs are quoted in Findings; the
per-variant machine-readable expected-original/basis/evidence fields are in the
JSON (`variants[].expected_original`, `.basis`, `.evidence`).

### Fresh-RDP resume verification (2027-01-01, after free-limit replacement)

The first session delivered `0c24f5cb` and then hit the provider free limit
before `fleet-board.py validate/helper-done`. On the replacement RDP the
checkpoint restored `work\par07_a23\cand` (build artifacts intact, worktree
`.git` link dangling) and the committed evidence. Resume checks actually run:

- Original exe re-hashed on this RDP: 151,393,064 B sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  (matches the pinned original).
- Clean detached worktree `work\par07_a23\cand_fresh` created at
  `a520f1f10b4615923f5560f90e2937974afea171` from `origin/agent-2/p95`.
- Preserved build artifacts used for the re-run, hashed:
  `dg_runtime.exe` 4,442,516 B
  `0a19393ec774974a032323021886d67131f7282098f7c041a55e461fbb7ae887`;
  `libdg_save.a` 1,366,348 B
  `dd832cc9864647106550c3ceb4644d362cdffb6681423bf9b381edacebcdc3d0`;
  `libdg_persistence.a` 411,558 B
  `3e41bb3b6e99ae3b49dfdcb2ab4ed119d2599c3946a83dd476de7061a728ae0d`;
  `libdg_platform.a` 223,384 B
  `10f592d41eb5c987a0597ab1adc93088e8ba4644a5f17a5046c0497e1f92b7ff`;
  `libdg_core.a` 290,564 B
  `5fd7bb6116c2d1aa7e5a5545e433f97fc7e87de4ab71cd5594e27778b6144b23`.
- Re-ran the probe (`--candidate work\par07_a23\cand_fresh --build-dir
  work\par07_a23\cand\build-par07 --runtime-exe ...\dg_runtime.exe --out
  work\par07_a23\rerun\p07d_probe_results.json --work
  work\par07_a23\rerun\run`): rc=0, same runtime case digests (`rt_legacy`
  `not_found_defaults`, `rt_control_active` `ok`, `rt_corrupt`/`rt_corrupt_badmagic`
  recovered, `rt_newer_system`/`rt_fv4_system` `refusing` + `refused_newer=1` +
  `system_version=0`, `rt_malformed_ini` `settings_recovered=1`), 73 Python
  tests OK. Committed evidence vs fresh re-run JSON:
  **115 raw diffs, 0 semantic diffs** — every diff is an absolute scratch path
  (`cand` vs `cand_fresh`, temp vs work dir, relative vs absolute exe arg) or
  the unittest elapsed-time line (`work\par07_a23\rerun\cmp2.py`). Normalized
  re-run evidence is committed under `rerun_20270101/`.
- Re-ran the five host test executables from the restored build:
  `dg_save_bcs_tests.exe` 693 checks/0 failures; `dg_save_tests.exe` 31
  tests/1186 checks/0 failed; `dg_persistence_tests.exe` 25/25;
  `dg_runtime_app_tests.exe` 26/26; `dg_ps4_runtime_engine_tests.exe` PASS.
- Fixed the evidence-hash normalization defect described under Changes
  (`.gitattributes` `* -text`, corrected sizes/hashes in this report and
  `README.md`).

Limits / blocked items (honest scope):

- The original Windows game was not executed on this RDP. All
  "expected original" statements are static disassembly of the shipping exe
  (VAs cited) or owner-provided probe31 observations (labelled
  `owner-probe31` in JSON). Raw probe31 logs on agent-51 could not be fetched
  (`ssh agent-51` timed out).
- `dv_badmagic_class_at4`, `dv_trailing_4`, `dv_cvf_1/2/0` and the final accept
  of `dv_fv2_legacy_crafted` remain static predictions because they require a
  live original run or undecoded fmt-1/fmt-2 container layouts.
- Original game-level behavior for corrupt/newer SystemData and malformed INI
  was not disassembled; those rows are recorded as UNPROVEN, not mismatches.
- PS4 hardware behavior remains console-PENDING (host-tested paths only).

## Handoff / Next steps

- Timing note for owner/integrator: `fleet-board.py show par07` records the
  owner report `done` at 2027-01-01T03:15:17Z (`agent-34/par07`), while this
  P07-D helper report was first pushed at 03:39:14Z (free-limit interrupt before
  `helper-done`; finalised on the resumed RDP). The owner report's P07-D section
  is therefore owner-covered only and does not yet contain these helper
  refinements (D1–D12, legacy-scan end-to-end proof, `FileVersion=4` SystemData
  boot stall, `CustomVersionFormat` low-byte dispatch, trailing-byte tolerance).
  Integrator/next par07 round should fold this helper report or open a P07-D
  fix task; no board fix task is correctly scoped for it at report time
  (`fix10` is movie/audio only).
- Owner agent-34 (`par07`): fold the P07-D refinements into the task report —
  legacy scan absence is now proven end-to-end (`rt_legacy` vs
  `rt_control_active`); `d_ver2`/`g_badmagic` rejections in probe31 are indirect
  (legacy branch / class-read jump), not explicit loader gates; add
  `CustomVersionFormat` low-byte dispatch, `FileVersion>=4` acceptance (including
  the `rt_fv4_system` boot stall), and trailing-byte tolerance. Merge/cherry-pick
  this helper branch for tool + evidence.
- Fix queue: recommend a fix task for host BCS legacy migration (perform the
  `DrunkenGoddessReflux\*.sav` scan/move once before the first load when the
  active dir is absent, mirroring `0x1461b0cf0`), a C++ tolerant policy for
  `FileVersion>=3` and low-byte `CustomVersionFormat` (and avoid mapping
  `FileVersion>3` to `refuse_overwrite_newer`), and optional `.corrupt`
  quarantine for corrupt host `SystemData.sav`/INI (matching the PS4 DGRS store
  behavior).
- PS4 wiring (`fix06`/`fix10` scope, `SAVE-04`): decide whether PS4 runtime uses
  the BCS GVAS store at `/data/DrunkenGoddessReflux/<Slot>.sav` or keeps DGRS;
  settle the `save/save` composition and verify on hardware. Until then PS4
  does not read original-format saves.
- Re-run the probe after any p95/persistence change:
  `python tools/ps4/par07/agent23/probe_p07d.py --candidate <worktree> --out <json>`;
  the tool needs only the built candidate worktree (`build-par07` libs +
  `dg_runtime.exe`) and the committed save vectors.

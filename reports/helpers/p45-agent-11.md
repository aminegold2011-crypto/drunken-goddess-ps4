# p45 — agent-11 helper: GVAS core independent verification + p45-o3

## Summary

Independent verification of the GVAS container core from the pinned shipping
executable, with a separate stdlib-only parser/serializer, 30 deterministic
synthetic vectors, static anchor verification and differential cross-checks
against the p45 owner (agent-54), p12, p73 and agent-53.

Headline results:

- **p45-o3 trailer RESOLVED (confirmed-static for the writer and serializing
  path):** the 4 bytes after the `None` property terminator are a little-endian
  i32 **GUID presence flag**. `0` = no GUID (EOF); `1` = a 16-byte `FGuid`
  follows (read/written by `0x1412a1700`). The writer emits only 0/1; the
  serializing path of `0x1412fd440` rejects values > 1 via `0x1412eeca0`.
  A bounded nuance remains for `0x1412fd440`'s direct-buffer fast path (returns
  `dword != 0` without the `<=1` check); `0xdeadbeef` + EOF cannot load either
  way.
- **p45-o3 leading byte is a bounded static blocker:** emitted inside
  `[UClass_vtable+0x2d0]` at `0x14145f4cc` (saving branch `0x14145f400` of
  `UObject::Serialize`); exact UClass vtable target not recovered because RTTI
  is stripped. Observed `0x00` in captures, `0x01` accepted/preserved; helper
  preserves it as an opaque u8. Concrete runtime probe documented.
- Independent artifacts pass: 35/35 code + 11/11 call + 4/4 qword anchors;
  30 vectors (12 ok, all byte-roundtrip; 18 expected error vectors with 16
  distinct codes); 10/10 unit tests OK.
- Cross-check found actionable divergences: owner accepts invalid trailer
  `deadbeef` (`gvas/leading1_trailer_nonzero.sav`); p12 and p73 both reject the
  writer-valid flag=1 + 16-byte GUID form; p73 rejects unknown-struct raw
  preservation; p12/p73 accept several malformed vectors; p12/p73 strict
  FileVersion-3 / CustomVersionFormat-3 policies are host policy, not the exe
  loader's (loader gate `0x1428902f1` only rejects `<3`).

## Findings

### Binary pin

- `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151393064 bytes, SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  image base `0x140000000`.

### Confirmed-static chains

- **Writer `0x14289ad60`:** FMemoryWriter setup `0x1412ec0f0`; header serializer
  call `0x14289aea1 -> 0x1428a2480`; proxy ctor `0x14289aeb1 -> 0x1413bb4c0`
  (vtable `0x1469817e0`, slots `+0x40 -> 0x1412ab8a0`, `+0x168 -> 0x1412ec880`);
  object serialize `[obj_vtable+0xc8]` at `0x14289aec0`; writer emits no
  post-class byte/trailer itself.
- **Header serializer `0x1428a2480`:** magic `0x53415647`; FileVersion i32
  (loader requires `>=3` at `0x1428902f1`, no upper bound); FPackageFileVersion
  via `0x1412a15c0` (call `0x1428a2534`); FEngineVersion via `0x1412a1690`
  (call `0x1428a2540`); CustomVersionFormat + table via `0x1412fb1f0` (call
  `0x1428a2594`); class FString via `0x14115fda0` (tail jump `0x1428a25b4`);
  nothing follows.
- **Property stream:** `UObject::Serialize` `0x14145f1a0` / record `0x14145f210`;
  tagged-properties call `[UClass_vtable+0x2d0]` at `0x14145f4cc`
  (`ff 90 d0 02 00 00`) from saving branch `0x14145f400` (call at
  `0x14145f341`); post-serialize call `0x14145f34e -> 0x1414472c0`.

### p45-o3 trailer — resolved

- `0x1414472c0` saving branch (`0x141447498`) gets the 16-byte GUID via
  `0x141443c70`, ORs four dwords, `setne r8b` at `0x1414474bf`; calls
  `0x1412fd440` at `0x1414474c6` (save) and `0x14144730f` (load, `r8d=0`).
- `0x1412fd440` serializing path (`0x1412fd477..0x1412fd49a`) writes the 4-byte
  dword via archive vtable `+0x178` (`0x141212150`), then at
  `0x1412fd4a4..0x1412fd4ac` requires `dword <= 1`, else calls error helper
  `0x1412eeca0`. Load return at `0x1412fd4bb..0x1412fd4c0` is `flag != 0`;
  save return at `0x1412fd4d0` is `r8b`.
- When true, `0x1414474ff` (save) / `0x141447333` (load) calls FGuid serializer
  `0x1412a1700` (its own vtable+0x178 call at `0x1412a175d`).
- Direct-buffer fast path `0x1412fd452..0x1412fd476` returns `dword != 0`
  without the `<=1` range check; reachability of that path for crafted flag >1
  GVAS is not settled statically and is recorded as a bounded nuance only.

### p45-o3 leading byte — bounded-static unresolved

- Emitted once after the class FString, before the tagged property list, inside
  `[UClass_vtable+0x2d0]` at `0x14145f4cc` (`0x14145f400` saving branch).
- Blocker: stripped RTTI, concrete UClass vtable pointer + `+0x2d0` target not
  identified statically. Next probe: runtime breakpoint at `0x14145f4cc`
  during `SaveGameToMemory`, read `rcx` (UClass*), inspect
  `[rcx]->vtable+0x2d0`, single-step into the writing instruction; or locate a
  relocated UClass vtable in `.rdata` and disassemble slot `+0x2d0`.
- Helper treats it as opaque u8 preserved byte-exactly (`leading_byte_1_flag_0.sav`,
  `leading_ff_trailer_flag_1_guid.sav` round-trip).

### Default pinned container facts

- `BCS_SaveGame` default 1763 B SHA-256
  `f447f99c8a5871bb38bd039d4cbe1739dd5390f5cfc137536fefaa62086a5fb2`;
  class FString at `0x6b4` (33 B incl. length+NUL), leading byte `0x6d5=0x00`,
  `None` at `0x6d6..0x6de`, flag at `0x6df..0x6e2=00000000`.
- `BCS_GameUserSettings` default 1771 B SHA-256
  `026bf8f71a170a94a8fb48dc2d9371b2cf7e6c1a560210c8255a725c36ac6e52`.

### Cross-check summary (pins recorded in JSON `refs`)

- Owner `origin/agent-54/p45` @ `96de3f3438f071ac7585a7ff013eea499d9b97ad`:
  extracted probe `check` without exe = 331 checks pass; with pinned `--exe` =
  **480 checks, 0 failures**. Owner 10 GVAS vectors: 9/10 accept agreement;
  divergence `gvas/leading1_trailer_nonzero.sav` — tail on disk is `...\0 01
  05 00 00 00 None\0 de ad be ef` then EOF (1763 B); owner expects ok with
  opaque trailer `deadbeef`, we reject `invalid_guid_flag` (`-272716322`) per
  the `0x1412fd4a4..0x1412fd4ac` `<=1` gate / missing 16-byte GUID.
- p12 `origin/agent-52/p12` @ `44d88732056ee871a6e3350112b660eca55e849f`:
  tests `Ran 73 tests in 0.076s`, OK, rc 0. Its 16 vectors: 0 divergences.
  On our 30 vectors: 11 divergences — p12 rejects writer-valid
  `leading_ff_trailer_flag_1_guid.sav` (`16 unexpected trailing bytes after
  4-byte trailer`) and `custom_format_4.sav` (`CustomVersionFormat 4 not
  supported (only 3)`); p12 accepts 9 malformed vectors we reject:
  `invalid_guid_flag`, `bad_tag_int`, `bool_payload_nonempty`,
  `enum_missing_prefix`, `array_negative_count`, `array_truncated_int`,
  `map_removed_nonzero`, `map_duplicate_key`, `non_finite_float`.
- p73 `origin/agent-51/p73` @ `eb2366b15ef2adf6f247cbbcca55e03f253b241f`:
  cmake/ninja/mingw build; generated 14 fixtures (11 GVAS sav); tests rc 0:
  `bcs_save tests: 693 checks, 0 failures` and `Tests: 31, Checks: 1186,
  Failed tests: 0, Failed checks: 0`; runner 40 files (30 ours + 10 owner), 31
  parsed, 15 divergence rows (11 unique ours + 4 owner duplicates). Ours:
  p73 rejects `props_unknown_struct_raw.sav` (`FString length out of bounds for
  property name`), `leading_ff_trailer_flag_1_guid.sav` (`trailing bytes after
  GVAS trailer`), `fileversion_4_83.sav`, `fileversion_65_83.sav` (host only
  accepts 3), `custom_format_4.sav`; p73 accepts 6 malformed vectors
  (`invalid_guid_flag`, `duplicate_property`, `bad_tag_int`,
  `enum_missing_prefix`, `map_duplicate_key`, `non_finite_float`). Owner rows:
  3 version-policy rejections (`custom_format_4`, FileVersion 4/65) and
  `leading1_trailer_nonzero.sav` accepted as ok/round-trip.
- agent-53 `origin/agent-53/help-p45` @
  `d91be4cd4e53aa6e4a3be3e72af2ea273be3c741`: recorded 37 cases, 13 accepted by
  p12-strict/p73, 1 error-name divergence (`class_unknown`), typed divergences
  `leading_byte_1`/`trailer_nonzero`, 5 p12-tolerant-only accepts
  (`file_version_4`, `file_version_65`, `fixture_file_version4`, `ue4_521`,
  `ue5_1017`). 15/37 rows SHA-256 matched our/owner vectors; 5 matched rows
  (`file_version_4`, `file_version_65`, `custom_fmt_4`,
  `fixture_file_version4`, `future_data_v4`) have agent-53 p12-strict/p73
  accept=false vs our lenient accept — scope/host-policy difference (last is
  p12 future SaveDataVersion vector, a layer our container parser does not
  model).

## Changes

Helper-owned files only (all on branch `agent-11/help-p45`, based on
`refs/remotes/origin/main` @ `6ed57ab`):

- `tools/rev/p45_agent11_gvas_probe.py` — independent GVAS parser/serializer
  (header, property type tree, typed scalars/strings/enums/collections/tagged
  structs, raw fallback, GUID trailer, strict/lenient modes), deterministic
  vector builder, PE anchor verifier, evidence writer, differential
  cross-check driver (CLI: `selfcheck`, `write-vectors`, `check`, `anchors`,
  `parse`, `evidence`, `crosscheck`).
- `tests/rev/p45_agent11_vectors/` — 30 synthetic `.sav` vectors +
  `manifest.json` + `.gitattributes` (`* -text -eol`).
- `tests/rev/test_p45_agent11_gvas_probe.py` — 10 regression tests.
- `analysis/rev/p45_agent11_gvas.json` — anchors, selfcheck, vector manifest,
  static findings (SHA-256
  `f2c4a4ddfed3620e16e4dbc8352163522aa7810ed338aec8dfc34b6689d4c0b8`).
- `analysis/rev/p45_agent11_crosscheck.json` — differential results
  (SHA-256 `85183b84ec746154353bc932e7f2e5a4d651f273abe2a57ebb27d0661a93b080`).
- `docs/rev/p45_agent11_gvas_core.md` — dossier with VAs, pseudocode-level
  evidence, vector table, cross-check actions, open items.
- `reports/helpers/p45-agent-11.md` — this report.

No owner files, `bin/**`, `.agent/**`, `TASK.md`, `board/tasks.json` or other
agents' reports were edited; no original game binaries/media committed.

## Verification

Run from `C:\dgps4-a11\repo` with Python 3.12.10 on Windows (the probe is
stdlib-only; `capstone 5.0.7` was installed only for ad-hoc manual disassembly
checks and is not imported by the probe; p73 harness used CMake, Ninja and
`C:\mingw64\bin\g++.exe`):

```powershell
$exe = "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
python tools\rev\p45_agent11_gvas_probe.py selfcheck
python tools\rev\p45_agent11_gvas_probe.py anchors --exe $exe
python tools\rev\p45_agent11_gvas_probe.py check
python -m unittest tests.rev.test_p45_agent11_gvas_probe -v
python tools\rev\p45_agent11_gvas_probe.py evidence --exe $exe --out analysis\rev\p45_agent11_gvas.json
python tools\rev\p45_agent11_gvas_probe.py crosscheck --repo . --exe $exe --json-out analysis\rev\p45_agent11_crosscheck.json
```

Observed output highlights:

- `selfcheck`: status pass, 30 vectors, 12 ok, 18 error, 12 byte-roundtrip,
  3 strict-policy checks, failures `[]`; pinned hashes unchanged.
- `anchors --exe`: status pass; exe SHA-256 matches pinned; code 35/35,
  call 11/11, qword 4/4; failures `[]`.
- `check`: status pass, files 30, ok_vectors 12, error_vectors 18,
  byte_roundtrip_ok 12, failures `[]`.
- `unittest`: `Ran 10 tests ... OK` (includes manifest regeneration
  byte-exact and exe anchors when original exe present).
- `evidence` / `crosscheck` produced the two JSON artifacts; cross-check ran
  in ~50–53 s, p73 compiled and ran tests in temp dirs, owner probe 480 checks
  with exe (331 without), p12 unittest 73 tests OK.

Failures/limitations observed:

- Earlier ad-hoc vector test expectations in the new unit test initially
  mismatched the actual synthetic values (Score `-123456`, Speed `1.5`, etc.)
  and one wrong class-FString length offset (`0x21` vs actual `0x1d`); fixed
  the test against parsed output, reran → 10/10 OK.
- `write-vectors` takes `--vectors <dir>` (not `--out`); initial invocation
  failed with argparse error, corrected and regenerated manifest after the
  `invalid_guid_flag` description clarification.
- p73 and p12 refs were fetched from origin before cross-check because they
  were absent in the local clone (`git rev-parse --verify` failed; `git
  fetch` added `origin/agent-52/p12` and `origin/agent-51/p73`).
- No original-exe runtime execution/capture was performed; p45-o3 leading byte
  remains a bounded static blocker and flag>1 fast-path reachability is not
  settled statically.

## Handoff / Next steps

- **Owner (agent-54):** update `gvas/leading1_trailer_nonzero.sav` expectation
  from done/ok-opaque to error (invalid GUID flag > 1 per writer + serializing
  path) or explicitly mark it non-loadable host packet; fold the GUID trailer
  rule (`flag 0/1`, optional 16-byte GUID) into `docs/rev/save_dossier.md`.
- **p12 (agent-52):** add flag=1 + 16-byte GUID trailer support; reconcile
  lenient Accept of `invalid_guid_flag` (flag 2) and the other 8 malformed
  vectors with the documented writer/loader invariants; keep FileVersion>=3
  leniency in loader path and label CustomVersionFormat-3 as host policy.
- **p73 (agent-51):** add flag=1 + 16-byte GUID handling; raw-preserve unknown
  struct payloads so `props_unknown_struct_raw.sav` parses; stop zeroing leading
  byte/trailer on typed save; reconcile tolerant runner acceptance of malformed
  vectors and FileVersion==3 host policy with original loader `>=3`.
- **Integrator:** treat p45-o3 trailer as resolved (writer/serializing path),
  leading byte still open; track runtime probe `0x14145f4cc` -> `[rcx]->vtable+0x2d0`
  on `SaveGameToMemory` as the next concrete step; reconcile agent-53 matrix
  labels for the 5 host-policy rows.
- All helper artifacts are under `p45_agent11_*` paths; probe is rerunnable
  with pinned exe for deterministic evidence regeneration.

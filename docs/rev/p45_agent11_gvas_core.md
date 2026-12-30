# p45 agent-11 — GVAS core serialization dossier (independent helper)

Task: `p45` (save/profile/settings serialization dossier), helper slice for agent-11.
Scope: **independent static verification of the GVAS container core** from the
shipping executable, plus an independent parser/serializer with its own vectors
and differential cross-checks against the owner (agent-54) and the consumers
(p12, p73, agent-53). This document does not modify or replace the owner dossier
(`docs/rev/save_dossier.md` on `origin/agent-54/p45`); it is a cross-check and
resolution of `p45-o3` from a second, independent evidence chain.

## Binary pin

| Item | Value |
| --- | --- |
| Executable | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` |
| Size | 151393064 bytes |
| SHA-256 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| Image base | `0x140000000` |
| Tool | `tools/rev/p45_agent11_gvas_probe.py` (stdlib-only; PE32+ VA mapping + anchor byte scan) |

All VAs below are image-relative virtual addresses in the pinned executable.
Evidence classes used throughout:

- **confirmed-static** — instruction bytes / call targets / structure layout
  checked in the pinned exe by the probe (`anchors --exe`).
- **observed** — measured in synthetic vectors and/or committed captures.
- **host-policy** — deliberate stricter behavior of the helper parser or
  consumer, not claimed as original exe behavior.
- **blocker** — bounded static-analysis gap with a concrete next probe.

## Evidence artifacts

| Artifact | Purpose |
| --- | --- |
| `tools/rev/p45_agent11_gvas_probe.py` | Independent parser/serializer, deterministic vector builder, exe anchor verifier, differential cross-check driver |
| `analysis/rev/p45_agent11_gvas.json` | Anchor results (35 code / 11 call / 4 qword), selfcheck, vector manifest, static findings |
| `analysis/rev/p45_agent11_crosscheck.json` | Differential results vs owner (`origin/agent-54/p45`), p12, p73, agent-53 |
| `tests/rev/p45_agent11_vectors/` | 30 `.sav` vectors + `manifest.json` + `.gitattributes` (`* -text -eol` keeps binary bytes exact) |
| `tests/rev/test_p45_agent11_gvas_probe.py` | 10 regression tests (selfcheck, vectors, manifest regeneration, layout offsets, trailer rule, strict policies, exe anchors) |

## Recovered GVAS container layout

The 1763-byte default `BCS_SaveGame` vector (pinned SHA-256
`f447f99c8a5871bb38bd039d4cbe1739dd5390f5cfc137536fefaa62086a5fb2`) lays out as:

| Offset | Size | Field |
| --- | --- | --- |
| `0x000` | 4 | Magic dword `0x53415647` (`GVAS` on disk) |
| `0x004` | 4 | `FileVersion` i32 = 3 |
| `0x008` | 4 | `UE4Version` i32 = 522 |
| `0x00c` | 4 | `UE5Version` i32 = 1018 |
| `0x010` | 8 | Engine version: u16 major 5, u16 minor 8, u16 patch 4, u32 changelist 58902052 |
| `0x01a` | 22 | Engine branch FString (`"++UE5+Release-5.8"` + NUL, length 21) |
| `0x030` | 4 | `CustomVersionFormat` i32 = 3 |
| `0x034` | 4 | Custom version count i32 = 83 |
| `0x038` | 1660 | 83 × (16-byte GUID + i32 version) |
| `0x6b4` | 33 | Class FString (`"/Script/Bacchus.BCS_SaveGame"` + NUL; length 29) |
| `0x6d5` | 1 | Post-class leading byte (`0x00` in default capture; opaque) |
| `0x6d6` | 9 | Property-list terminator FString `None` (`05 00 00 00 "None\0"`) |
| `0x6df` | 4 | GUID presence flag i32 = 0 (`00 00 00 00`); file ends here |

Default `BCS_GameUserSettings` is 1771 bytes, same 83-entry header, class
`/Script/Bacchus.BCS_GameUserSettings`, pinned SHA-256
`026bf8f71a170a94a8fb48dc2d9371b2cf7e6c1a560210c8255a725c36ac6e52`.

## Static evidence chains (confirmed-static)

All byte patterns and call targets below are re-verified by
`anchors --exe` (35 code anchors, 11 call anchors, 4 qword anchors — all pass).

### 1. Writer chain — `0x14289ad60`

1. FMemoryWriter setup (`0x1412ec0f0`); archive flag helper call
   `0x14289adec -> 0x1412eedd0`.
2. Header serializer call at `0x14289aea1 -> 0x1428a2480`.
3. Proxy archive construct at `0x14289aeb1 -> 0x1413bb4c0` (vtable
   `0x1469817e0`; qword slots `+0x40 -> 0x1412ab8a0`,
   `+0x168 -> 0x1412ec880`).
4. Object serialization `[obj_vtable+0xc8]` at `0x14289aec0`.
5. Proxy destructor; **the writer itself emits no post-class byte or trailer** —
   everything after the class FString comes from object/proxy serialize.

### 2. Header serializer — `0x1428a2480`

Emission order in the function:

1. Magic dword `0x53415647` (loader compares at `0x142890283`); loader's
   `FileVersion` gate at `0x1428902f1` requires `>= 3` (`cmp dword [rsp+0x54],3`
   / `jl`) with **no upper-bound check**.
2. `FileVersion` i32.
3. `FPackageFileVersion`: UE4 i32, UE5 i32 via `0x1412a15c0`
   (call at `0x1428a2534`).
4. `FEngineVersion`: u16×3 + u32 changelist + branch FString via `0x1412a1690`
   (call at `0x1428a2540`).
5. `CustomVersionFormat` i32 + table via `0x1412fb1f0` (call at `0x1428a2594`).
6. Class FString via `0x14115fda0` (tail jump at `0x1428a25b4`). **Nothing
   follows the class FString in the header serializer.**

### 3. Property stream and post-serialize hook

- `UObject::Serialize(FArchive&)` at `0x14145f1a0` (record variant
  `0x14145f210`; record call at `0x14145f341 -> 0x14145f400`).
- Saving branch calls tagged-properties through `[UClass_vtable+0x2d0]` at
  `0x14145f4cc` (`ff 90 d0 02 00 00`).
- Post-serialize call at `0x14145f34e -> 0x1414472c0` (this is where the
  trailer is written/read).

## p45-o3 resolution

### Trailer: 4-byte GUID presence flag — **resolved** (confirmed-static writer + serializing path)

Evidence from `0x1414472c0` and `0x1412fd440`:

1. `0x1414472c0` is invoked after the property stream (`0x14145f34e`). It
   branches on archive flags at `0x1414472e7`/`0x1414472ef`; the saving branch
   at `0x141447498` obtains the object's 16-byte GUID via `0x141443c70`,
   ORs its four dwords, and executes `setne r8b` at `0x1414474bf` — the flag is
   **1 iff the GUID is nonzero**, otherwise 0.
2. Save path calls `0x1412fd440` at `0x1414474c6` with `r8b = flag`; load path
   calls the same function at `0x14144730f` with `r8d = 0` so `0x1412fd440`
   reads the flag from the archive.
3. `0x1412fd440`:
   - Direct-buffer fast path at `0x1412fd452..0x1412fd476`: reads a 4-byte
     dword from the buffer and returns `dword != 0`.
   - Serializing path: initializes a stack dword to 0 when `[archive+0x28] & 1`
     (load), evaluates `[archive+0x28] & 1` at `0x1412fd477`, writes the 4-byte
     dword through archive vtable `+0x178` (`0x141212150`, call site
     `0x1412fd49a`), then compares `dword <= 1` at `0x1412fd4a4..0x1412fd4a7`
     and calls error helper `0x1412eeca0` at `0x1412fd4ac` when the value is
     greater than 1.
   - Return: load path returns `flag != 0` at `0x1412fd4bb..0x1412fd4c0`; save
     path returns the input flag (`r8b`).
4. When the flag is true, `0x1414474cf` falls through to call `0x1412a1700` at
   `0x1414474ff` (save) or `0x141447333` (load), which reads/writes the 16-byte
   `FGuid` (`0x1412a1700` writes four dwords, using archive vtable `+0x178` at
   `0x1412a175d`).

**Wire rule:** the 4 bytes after the `None` property-list terminator are a
little-endian i32 GUID presence flag. `0` = no GUID (end of file); `1` = a
16-byte object GUID follows. The original writer only emits 0 or 1.

**Bounded nuance (not overclaimed):** `0x1412fd440`'s direct-buffer fast path
reads the dword and returns `dword != 0` *without* the `<= 1` range check.
Whether a crafted GVAS load with flag > 1 can reach that fast path instead of
the serializing load path is not settled statically. Independent of that
nuance, a crafted `0xdeadbeef` trailer with no 16 GUID bytes cannot load in the
original either way: either the serializing path rejects > 1 at
`0x1412fd4a4..0x1412fd4ac`, or flag-present requires a 16-byte GUID that is not
there. The helper parser rejects values outside `{0,1}` (`invalid_guid_flag`) as
writer-invalid; a flag of 1 requires exactly 16 GUID bytes and no trailing data.

### Leading byte after class FString — **bounded-static unresolved exact target**

- The header serializer (`0x1428a2480`) ends after the class FString; the writer
  (`0x14289ad60`) goes from `0x14289aec0` object serialize directly to proxy
  teardown and emits nothing itself. The proxy (`0x1413bb4c0`) is a forwarding
  archive (`+0x40 -> 0x1412ab8a0`, `+0x168 -> 0x1412ec880`), not a byte emitter.
- Therefore the single leading byte is emitted inside the property stream, i.e.
  within the `[UClass_vtable+0x2d0]` call at `0x14145f4cc` from the saving
  branch `0x14145f400` of `UObject::Serialize`.
- Observed values: `0x00` in default captures; `0x01` accepted and preserved
  byte-exactly by the owner vector and our `leading_byte_1_flag_0.sav`.
- **Blocker:** RTTI is stripped, so the concrete `UClass` vtable pointer and the
  `+0x2d0` target function are not identified statically. Confidence:
  bounded-static.
- **Next probe:** set a runtime breakpoint on `0x14145f4cc` during
  `SaveGameToMemory` in the original exe; read `rcx` (the `UClass*`), resolve
  `[rcx]->vtable + 0x2d0`, single-step the writer to the instruction emitting
  the byte. Alternative: locate the relocated `UClass` vtable reference in
  `.rdata` and disassemble slot `+0x2d0`. Until then the helper treats the byte
  as an opaque u8, preserved exactly on round-trip.

## Independent parser/serializer (`tools/rev/p45_agent11_gvas_probe.py`)

The tool is intentionally independent of the owner probe and of p12/p73: it
implements its own PE/VA reader, FString codec, property type tree, payload
codec, serializer and deterministic vector builder from the wire grammar above.
It is Python standard library only; `crosscheck` additionally invokes git,
Python, cmake/ninja/mingw for the p73 harness and extracts p73 to a temp dir.

Behavior summary:

- Header: magic `GVAS`, FileVersion >= 3 (lenient accepts 4/65 with warning
  `file_version_not_3`; strict requires 3 and UE4 >= 522 / UE5 >= 1018);
  `legacy_file_version` error below 3 at the same bound as the loader gate.
- Custom version table: i32 format + i32 count + count*(16-byte GUID + i32).
  Lenient preserves format 4 with warning `custom_version_format_not_3`
  (table layout presumed v3 — host assumption); strict rejects with
  `unsupported_custom_version_format` (host policy matching p12/p73).
- Class FString: opaque text; unknown classes parse (class resolution is outside
  container framing).
- Post-class leading byte: opaque u8, preserved.
- Tagged properties: FString name, type tree, i32 size, u8 tag, payload.
  Typed codec covers Int32/UInt32/Int64/UInt64/Float/Double/Bool (value in tag
  bit `0x10`, payload size must be 0), Str/Name/Enum/Byte, tagged Struct
  (DateTime, IntPoint, Vector, Guid, etc.), nested tagged property lists,
  ArrayProperty (including arrays of Struct), MapProperty (Int/Name keys).
  FString negative length = UTF-16LE payload; zero-length raw preserved.
  Unmodeled types/structs (e.g. `MyStruct` in `props_unknown_struct_raw.sav`)
  are preserved as raw payload bytes with typed=false so round-trip is exact
  without inventing layouts.
- Trailer: i32 GUID flag in `{0,1}`, optional 16-byte GUID, no trailing bytes.
- Vector checks: 30 vectors total = 12 ok (all 12 byte-roundtrip exact, 3 also
  exercise strict-policy rejection) + 18 expected errors with 16 distinct error
  codes. All validated in memory by `selfcheck`, from disk by `check`, and
  regenerated byte-identically by the unit test.

## Vector matrix (30 synthetic independent vectors)

All vectors are deterministically generated by the probe; the manifest embeds
size, SHA-256, provenance `synthetic-independent-p45-agent11`, description and
expected fields/round-trip. `tests/rev/p45_agent11_vectors/.gitattributes` is
`* -text -eol` so the bytes survive git.

| Vector | Bytes | SHA-256 (16 hex) | Expected |
| --- | --- | --- | --- |
| default_BCS_SaveGame_83.sav | 1763 | f447f99c8a5871bb | ok |
| default_BCS_GameUserSettings_83.sav | 1771 | 026bf8f71a170a94 | ok |
| props_all_scalars.sav | 2843 | 3144f69bd5e248c5 | ok |
| props_collections.sav | 2423 | a677072e4d8c1bf1 | ok |
| props_unicode_strings.sav | 1908 | eb2f2669807d71e3 | ok |
| props_unknown_struct_raw.sav | 1853 | 192bf88bf0c0e798 | ok |
| leading_byte_1_flag_0.sav | 1763 | 13bbda8d1edc558b | ok |
| leading_ff_trailer_flag_1_guid.sav | 1779 | 940e64608ffbddf2 | ok |
| fileversion_4_83.sav | 1763 | 37655aea99ace9fc | ok, strict=unsupported_file_version |
| fileversion_65_83.sav | 1763 | c84e08c71b331d11 | ok, strict=unsupported_file_version |
| custom_format_4.sav | 1763 | 993faac083a9dca3 | ok, strict=unsupported_custom_version_format |
| unknown_class.sav | 1766 | 275916f7e69868d1 | ok |
| bad_magic.sav | 1763 | 97d0ed79571ce094 | error: bad_magic |
| fileversion_2_legacy.sav | 44 | 641df2145ea9fdd0 | error: legacy_file_version |
| truncated_header_1600.sav | 1600 | c36e959e724a8a51 | error: truncated |
| invalid_guid_flag.sav | 1763 | 2adb35087f6c929e | error: invalid_guid_flag |
| truncated_guid.sav | 1771 | 14d216a1de6dfdad | error: truncated_guid |
| trailing_byte.sav | 1764 | 242c0f3974850e07 | error: trailing_bytes |
| truncated_trailer.sav | 1761 | eaf8a17e61e778c2 | error: truncated_trailer |
| duplicate_property.sav | 1841 | fdb710f2a3e5af70 | error: duplicate_property |
| bad_tag_int.sav | 1803 | b9d5d163d01303f1 | error: unexpected_property_tag |
| bool_payload_nonempty.sav | 1802 | 399246d5213ad6fa | error: invalid_bool_payload |
| enum_missing_prefix.sav | 1872 | 537fa9619b899627 | error: invalid_enum_value |
| array_negative_count.sav | 1825 | 074002a47d9d0d80 | error: invalid_array_count |
| array_truncated_int.sav | 1831 | 406f1048aae5c192 | error: truncated |
| map_removed_nonzero.sav | 1847 | 4215ca9078e174f7 | error: non_zero_map_removed_count |
| map_duplicate_key.sav | 1863 | 78ab799a6974bfa4 | error: duplicate_map_key |
| non_finite_float.sav | 1807 | a694e00cbc8d2554 | error: non_finite_float |
| property_size_overflow.sav | 1802 | ab332677b42ee315 | error: invalid_property_size |
| truncated_property_payload.sav | 1796 | 37a2baf0f00778a6 | error: truncated |

Notes on key vectors:

- `leading_ff_trailer_flag_1_guid.sav` (1779 B): leading byte `0xff`, GUID flag
  1, followed by a 16-byte nonzero object GUID; it is a writer-valid form per
  the resolved `0x1414472c0` path (nonzero GUID => flag 1 + FGuid) and
  round-trips byte-exactly.
- `props_all_scalars.sav`: 16 properties, 15 typed + 1 raw (`Blob` unknown
  struct payload); nested `Nested` struct contains typed tagged properties.
- `props_unicode_strings.sav`: UTF-16 FString with negative i32 char count
  (`Grüße 世界`), zero-length Str and Name strings.
- `props_collections.sav`: 5 typed collections (`Array[Int]`, `Array[Str]`,
  `Array[MyStruct]`, `Map[Int,Int]`, `Map[Name,Int]`).
- The 18 error vectors cover magic, legacy version, truncation at header /
  trailer / GUID / payload / array element, invalid GUID flag, trailing bytes,
  duplicate tags, bad Bool tag/payload, Enum missing prefix, negative array
  count, map removed-count, duplicate map key, non-finite float, and property
  size overflow.

## Differential cross-check (`analysis/rev/p45_agent11_crosscheck.json`)

Harness pins (recorded in the JSON `refs` block):

| Target | Ref | Commit |
| --- | --- | --- |
| Owner p45 | `origin/agent-54/p45` | `96de3f3438f071ac7585a7ff013eea499d9b97ad` |
| p12 | `origin/agent-52/p12` | `44d88732056ee871a6e3350112b660eca55e849f` |
| p73 | `origin/agent-51/p73` | `eb2366b15ef2adf6f247cbbcca55e03f253b241f` |
| agent-53 helper | `origin/agent-53/help-p45` | `d91be4cd4e53aa6e4a3be3e72af2ea273be3c741` |

### Owner p45 (agent-54)

- Extracted owner probe `tools/rev/p45_save_probe.py` + `tests/rev/p45_vectors`
  to a temp dir. `check --vectors ... --json` (no exe): status pass, 331 checks,
  0 failures. With `--exe <pinned>`: status pass, **480 checks**, 0 failures.
- Owner's 10 GVAS vectors vs our lenient parser: **9/10 accept agreement**,
  warning-only differences for `fileversion_4_83`, `fileversion_65_83`,
  `unknown_class` (we emit warnings; owner does not).
- **1 divergence:** `gvas/leading1_trailer_nonzero.sav` (1763 B). Owner expects
  parse ok + round-trip with `post_class_leading_byte=1`, `trailer_hex=deadbeef`.
  Our parser rejects `invalid_guid_flag` (value `-272716322`).
  - Verified tail bytes on disk: `... BCS_SaveGame\0 | 01 | 05 00 00 00 None\0 |
    de ad be ef` with EOF immediately after the 4 bytes.
  - Evidence supports rejection as a writer/loader-valid GVAS: flag `0xdeadbeef`
    is not emitted by the writer (only 0/1) and cannot load in the original
    either via the serializing path's `<= 1` gate or by requiring a 16-byte GUID
    that is absent. The owner's "opaque 4-byte trailer" model is a host
    preservation policy, not original loader behavior; the owner probe should
    either mark this vector error/invalid or explicitly label it
    "opaque-preserved, not loadable by original". Owner's other 9 vectors agree.

### p12 (agent-52)

- Tests: `Ran 73 tests in 0.076s`, `OK`, returncode 0.
- p12's own 16 vectors vs our parser: **0 divergences** (both tolerant and
  strict match on all 16).
- p12 on our 30 vectors: **11 divergences**:
  - **p12 rejects two writer-valid forms** we accept:
    - `leading_ff_trailer_flag_1_guid.sav` — `PARSE_ERROR: 16 unexpected
      trailing bytes after 4-byte trailer`. p12 only models a raw 4-byte
      trailer and does not read the optional 16-byte GUID when flag=1; the exe
      evidence (`0x1414474ff` / `0x141447333` -> `0x1412a1700`) proves the GUID
      is part of the format. **p12 needs the flag=1 + 16-byte GUID path.**
    - `custom_format_4.sav` — `UNSUPPORTED_VERSION: CustomVersionFormat 4 not
      supported (only 3)`. Our lenient mode preserves it with a warning; this
      is a host-policy choice in p12 vs. exe leniency (our static evidence only
      pins the format/table call at `0x1428a2594 -> 0x1412fb1f0`, not a format
      gate). Keep FileVersion>=3 per `0x1428902f1`; CustomVersionFormat 4
      acceptance is unverified on the exe and should be labeled host-policy in
      p12 if retained.
  - **p12 accepts 9 malformed/writer-invalid vectors** we reject (p12 reports
    ok + round-trip): `invalid_guid_flag`, `bad_tag_int`,
    `bool_payload_nonempty`, `enum_missing_prefix`, `array_negative_count`,
    `array_truncated_int`, `map_removed_nonzero`, `map_duplicate_key`,
    `non_finite_float`. These are permissive round-trip behaviors. At minimum
    `invalid_guid_flag` (flag 2) conflicts with the exe's `<= 1` gate on the
    serializing path (`0x1412fd4a4..0x1412fd4ac`). Others are structural
    invariants the exe property reader enforces (e.g. Bool size 0, Enum prefix,
    non-negative counts, finite floats) — p12 should decide per case whether it
    is a deliberate opaque pass-through or needs tightening, and document that
    choice. The p12 implementation was not modified by this helper.

### p73 (agent-51)

- Toolchain used for the extracted harness: cmake, ninja, mingw g++
  (`C:\mingw64\bin\g++.exe`). Generated fixtures: 14 written (11 `.sav`
  GVAS fixtures); generated fixture output included WROTE lines with SHA-256.
- Builds/tests succeeded: `dg_save_bcs_tests.exe` rc 0 — `bcs_save tests: 693
  checks, 0 failures`; `dg_save_tests.exe` rc 0 — `Tests: 31, Checks: 1186,
  Failed tests: 0, Failed checks: 0`.
- Runner result: 40 files run (30 of ours + 10 owner), 31 parsed. Divergences
  (15 rows; 11 unique names from our vectors, 4 duplicate-name owner rows):
  - **p73 rejects 5 writer/loader-valid forms** we accept:
    - `props_unknown_struct_raw.sav` — `ParseError: FString length out of bounds
      for property name`. p73 attempts to parse an unmodeled struct's payload
      as a tagged property list; raw preservation is needed for forward
      compatibility (unknown structs). p73 should fall back to raw payload when
      typed struct parse fails.
    - `leading_ff_trailer_flag_1_guid.sav` — `ParseError: trailing bytes after
      GVAS trailer` (same missing optional 16-byte GUID path as p12).
    - `fileversion_4_83.sav` / `fileversion_65_83.sav` — `UnsupportedVersion:
      ... host loader accepts only 3`. Host strict policy, not the exe loader
      (`0x1428902f1` only rejects `< 3`). Owner dossier also flags this.
    - `custom_format_4.sav` — `UnsupportedVersion: unsupported
      CustomVersionFormat 4` (host policy).
  - **p73 accepts 6 malformed vectors** we reject (runner reports ok +
    round-trip): `invalid_guid_flag`, `duplicate_property`, `bad_tag_int`,
    `enum_missing_prefix`, `map_duplicate_key`, `non_finite_float`. Note p73's
    runner may be exercising a tolerant parse mode; regardless, flag 2 conflicts
    with the exe `<= 1` gate and duplicate property/tag/map-key cases violate
    writer invariants. Integrator should reconcile with p73's tolerant policy.
  - Owner rows: `custom_format_4.sav` (owner), `fileversion_4_83.sav` (owner),
    `fileversion_65_83.sav` (owner) rejected for the same strict version policy;
    `leading1_trailer_nonzero.sav` (owner) accepted by p73 as ok/round-trip
    (same divergence as owner: invalid 0xdeadbeef flag accepted as opaque
    trailer; p73 also canonicalizes leading/trailer per owner dossier, though
    the runner's roundtrip flag is true — reconcile runner semantics).

### Agent-53 helper matrix

- Recorded summary from `origin/agent-53/help-p45`: 37 cases,
  `p12_strict_and_p73_accept_agree: true`, accepted 13/37 by both, 1 error-code
  naming divergence (`class_unknown`: p12 `KindMismatch` vs p73
  `UnknownClass`), typed round-trip divergences `leading_byte_1` and
  `trailer_nonzero`, and five `p12_tolerant_only_accepts` (`file_version_4`,
  `file_version_65`, `fixture_file_version4`, `ue4_521`, `ue5_1017`).
- **15 of 37 rows matched by SHA-256** to our/owner vectors: baseline
  (`default_BCS_SaveGame_83`), `file_version_4`, `file_version_65`,
  `custom_fmt_4`, `leading_byte_1`, `fixture_file_version4`,
  `unknown_field_fixture`, `system_default`, `system_culture`,
  `settings_gvas_nondefault`, `p12_forward_props`, `p12_search_populated`,
  `p12_system_utf16`, `p12_file_version2`, `future_data_v4`.
- 5 matched rows have `agent53_p12_strict_ok=false` and
  `agent53_p73_ok=false` while our lenient container parser accepts:
  `file_version_4`, `file_version_65`, `custom_fmt_4`,
  `fixture_file_version4`, and `future_data_v4` (the last maps to
  `p12/bcs_savegame_future_data_version.sav`, which p12/p73 reject on their
  host SaveDataVersion policy, a layer our container parser does not model).
  These are scope/host-policy differences (lenient GVAS framing vs p12/p73
  typed policy), not parser disagreements on wire layout; integrator should
  reconcile agent-53's matrix labels with the per-consumer policy table.

### Cross-check takeaways for integration

1. **Adopt the GUID trailer rule** from `0x1414472c0`/`0x1412fd440`/
   `0x1412a1700`: flag 0 = EOF, flag 1 = 16-byte GUID follows; writer emits
   only 0/1; the serializing path rejects >1. Update the owner's
   `leading1_trailer_nonzero.sav` expectation (0xdeadbeef invalid) and make
   p12/p73 accept flag=1 + 16-byte GUID.
2. **Keep FileVersion>=3 leniency** in the real loader path (no upper bound at
   `0x1428902f1`); host strict `==3` is a policy that should be documented and
   not conflated with original behavior. Same for CustomVersionFormat 4
   (host policy, unverified on exe).
3. **Raw-preserve unknown struct payloads** (p73 currently fails
   `props_unknown_struct_raw.sav`).
4. **Decide writer-invariant strictness per consumer** (p12/p73 currently accept
   malformed tags/flags/maps/floats in tolerant mode); the exe evidence only
   directly pins the GUID flag `<=1` gate and the structural grammar; other
   checks are helper invariants and should be labeled accordingly.
5. **Leading byte remains an opaque u8** until the runtime vtable+0x2d0 probe
   closes it; all consumers should preserve it byte-exactly (p73's typed save
   zeroing it is a known divergence per owner dossier).

## Verification commands and observed results

Run from `repo` on Windows, Python 3.12.10 (stdlib only for the probe; unit
tests require `unittest` only; optional `--exe` points at the original):

```powershell
$exe = "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
python tools\rev\p45_agent11_gvas_probe.py selfcheck
python tools\rev\p45_agent11_gvas_probe.py anchors --exe $exe
python tools\rev\p45_agent11_gvas_probe.py check
python -m unittest tests.rev.test_p45_agent11_gvas_probe -v
python tools\rev\p45_agent11_gvas_probe.py write-vectors --vectors tests\rev\p45_agent11_vectors
python tools\rev\p45_agent11_gvas_probe.py parse tests\rev\p45_agent11_vectors\default_BCS_SaveGame_83.sav
python tools\rev\p45_agent11_gvas_probe.py evidence --exe $exe --out analysis\rev\p45_agent11_gvas.json
python tools\rev\p45_agent11_gvas_probe.py crosscheck --repo . --exe $exe --json-out analysis\rev\p45_agent11_crosscheck.json
```

Observed on this branch:

- `selfcheck`: status pass, 30 vectors, 12 ok, 18 error, 12 byte-roundtrip,
  3 strict-policy checks, failures `[]`.
- `anchors --exe`: status pass; SHA-256 matches pinned; code 35/35, call 11/11,
  qword 4/4; failures `[]`.
- `check`: schema `p45_agent11_gvas_vector_check_v1`, status pass, files 30,
  ok_vectors 12, error_vectors 18, byte_roundtrip_ok 12, failures `[]`.
- `unittest`: `Ran 10 tests`, `OK` (includes manifest regeneration byte-exact
  and exe anchors when the original exe is present; skips only the anchor test
  if `DG_P45_EXE` / default path is absent).
- `evidence` / `crosscheck` outputs are the two JSON artifacts above
  (cross-check completed in ~50–53 s; p73 extracted build/test + owner probe
  + p12 unittest all invoked in temp dirs, no repo mutation outside the JSON).
- Checked JSON SHA-256 (current files):
  `analysis/rev/p45_agent11_gvas.json` =
  `f2c4a4ddfed3620e16e4dbc8352163522aa7810ed338aec8dfc34b6689d4c0b8`;
  `analysis/rev/p45_agent11_crosscheck.json` =
  `85183b84ec746154353bc932e7f2e5a4d651f273abe2a57ebb27d0661a93b080`.

## Open items / next steps

- **Leading byte exact emitter (bounded blocker):** runtime breakpoint on
  `0x14145f4cc` during `SaveGameToMemory` in the original exe, read `rcx`
  (`UClass*`), resolve `[rcx]->vtable+0x2d0`, single-step; or locate the
  relocated UClass vtable in `.rdata` and disassemble slot `+0x2d0`. Record
  whether the byte is a class-serialization flag (bool) or a counted field and
  how the loader consumes non-zero values.
- **GUID flag >1 load path:** confirm at runtime whether a crafted flag > 1
  during `LoadGameFromMemory` reaches `0x1412fd452..0x1412fd476` (returns
  `dword != 0` without range check) or the serializing path (error). This does
  not change the writer rule or the invalidity of `0xdeadbeef` + EOF.
- **CustomVersionFormat gate:** no static exe gate was identified for format
  values other than 3; p12/p73 strict format-3 policy is host policy. If exact
  original behavior matters, probe the loader/header path with format != 3.
- **Consumer reconciliation:** owner p45 expected `leading1_trailer_nonzero.sav`
  as ok (opaque trailer); p12/p73 lack flag=1 GUID handling and both accept
  several malformed vectors in tolerant paths; p73 fails unknown struct raw
  preservation. See per-consumer sections above for recommended actions.

## Reproduction and constraints

- Deterministic probes only; all synthetic vectors regenerate byte-identically
  from `tools/rev/p45_agent11_gvas_probe.py` and are checked against
  `tests/rev/p45_agent11_vectors/manifest.json`.
- No original game binary, capture, or media is committed; only source,
  scripts, small synthetic vectors and JSON/doc evidence under helper-owned
  `p45_agent11_*` paths and `reports/helpers/p45-agent-11.md`.

# Save / profile / settings format — recovered from the shipping build (p12)

Task: `p12` ("Recover exact save/profile/settings format and behavior"), owner
agent-52. Status: **recovered and verified on host**; PS4 persistence is
console-PENDING. Companion artifacts:

- `analysis/gameplay/save_format_recovered.json` — machine-readable spec
  (every header field, all 83 custom versions, all typed schemas, policy
  matrix, INI keys, paths, vectors, exe anchors, open items).
- `schemas/gameplay/save_format_recovered.schema.json` — JSON Schema
  (draft 2020-12) for the analysis JSON.
- `tools/gameplay/bcs_save_codec.py` — independent Python reference
  parser/serializer (stdlib only): generic GVAS AST, typed `BCS_SaveGame` /
  `BCS_SystemSaveGame` / `BCS_GameUserSettings`, lossless `GameUserSettings.ini`
  model, path/slot helpers, CLI.
- `tools/gameplay/gen_save_vectors.py` + `tests/gameplay/save_vectors/` —
  deterministic generator, 20 pinned test vectors and manifest.
- `tests/gameplay/test_bcs_save_codec.py` — 74-test stdlib `unittest` suite.
- `tools/gameplay/build_save_format_analysis.py`,
  `tools/gameplay/validate_save_format.py` — deterministic analysis builder and
  stdlib validator.

This document supersedes the clean-room sketch in `docs/gameplay/save_schema.md`.

## 0. Source of truth and scope split

- Original binary: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  - size `151,393,064` bytes, SHA-256
    `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
    image base `0x140000000`.
  - Engine `5.8.4`, changelist `58902052` (`0x0382c624`), branch
    `++UE5+Release-5.8`.
  - p12 tooling: Python 3.12.10, capstone 5.0.7, pefile 2024.8.26.
- Ownership split agreed with peers:
  - **p12 (agent-52, this document):** GVAS container, tagged-property
    grammar, `BCS_SaveGame` / `BCS_SystemSaveGame` / `BCS_GameUserSettings`
    typed schemas, load-policy and corrupt/newer-save behavior, save paths and
    slots, lossless INI document model, test vectors.
  - **p45 (agent-54):** `BCS_GameUserSettings` gameplay settings semantics and
    INI wiring in the port.
  - **p73 (agent-51):** host C++ save library under `src/save/` and its
    companion `docs/gameplay/save_format_host.md`. p12 did **not** modify
    `src/save/*`; the Python codec, vectors and tests live at disjoint paths.
- Evidence labels used below:
  - **confirmed** — read directly from shipping-exe disassembly or from
    original-build bytes (captured `.sav` / `GameUserSettings.ini`).
  - **probable** — implied by confirmed bytes but the exact writer branch was
    not single-stepped by p12.
  - **hypothesis** — plausible extension not yet observed in the original
    build.
  - **host policy** — deliberate port rule, possibly stricter than the
    original loader.
  - **console-PENDING** — host-tested only.

Live-probe observations (original loader/CDO probes 31–34, usmap property
shapes, original `GameUserSettings.ini` captures) come from p73's committed
evidence. p12 independently verified the committed fixture bytes/hashes, the
shipping-exe disassembly listed in §1/§8, the default header bytes and the
regeneration of all 11 recovered-spec `.sav` files from its own encoder; p12
did not re-run the live Windows probe harness (`p12-open-9`).

## 1. GVAS container (confirmed)

The save file is a raw UE 5.8 `GVAS` stream with **no** compression, outer
envelope, checksum or size prefix (`SaveGameToSlot` `0x1428b0590` builds the
bytes from the in-memory writer; `LoadGameFromSlot` slot helper `0x1428905b0`
reads the file and calls the loader core). The whole-file checksum/validation
the brief asks about does **not** exist in this format: validation is the magic
check, version checks, class resolution and structural parsing only.

### 1.1 Fixed header (default save, 1763 bytes = `0x6E3`)

| Offset | Size | Field | Type | Shipping value | Evidence |
|---:|---:|---|---|---|---|
| `0x000` | 4 | `Magic` | `char[4]` | `"GVAS"` (`47 56 41 53`, LE dword `0x53415647`) | loader `cmp dword [rsp+0x50], 0x53415647` at `0x142890283` |
| `0x004` | 4 | `FileVersion` | i32 | `3` | loader reads i32 then `cmp [rsp+0x54], 3; jl legacy` at `0x1428902f1`; writer `0x14289ad60` sets 3 |
| `0x008` | 4 | `UE4Version` | i32 | `522` (`0x20a`) | `FPackageFileVersion` serializer `0x1412a15c0`, called at `0x142890301` |
| `0x00C` | 4 | `UE5Version` | i32 | `1018` (`0x3fa`) | same call; package version passed to archive vtable `+0x100` / engine version to `+0x110` at `0x142890394`/`0x1428903a7` |
| `0x010` | 2 | `EngineMajor` | u16 | `5` | `FEngineVersion` serializer `0x1412a1690`, called at `0x142890382` |
| `0x012` | 2 | `EngineMinor` | u16 | `8` | `0x1412a1690` |
| `0x014` | 2 | `EnginePatch` | u16 | `4` | `0x1412a1690` |
| `0x016` | 4 | `EngineChangelist` | u32 | `58902052` (`0x0382c624`) | `0x1412a1690` |
| `0x01A` | 22 | `EngineBranch` | FString | `"++UE5+Release-5.8"` (length prefix `18` = 17 chars + NUL) | `0x1412a1690`; ends at `0x030` |
| `0x030` | 4 | `CustomVersionFormat` | i32 | `3` | loader reads i32 at `0x1428903b4..0x1428903ca`, passes its low byte (`movzx r8d, byte [rbp-0x80]`) to `0x1412fb1f0` at `0x142890412`; writer sets 3 (`0x1428a2480`) |
| `0x034` | 4 | `CustomVersionCount` | i32 | `83` (`0x53`) | `FCustomVersionContainer` serializer `0x1412fb1f0` |
| `0x038` | 1660 | `CustomVersions[83]` | 83 × (16 raw GUID bytes + i32 version) | full table in §1.2 | ends at `0x6B4`; identical in every capture |
| `0x6B4` | 33 | `SaveGameClassName` | FString | `"/Script/Bacchus.BCS_SaveGame"` (length `29` = 28 chars + NUL) | read at `0x142890426` via `0x14115fda0`; resolved to a class object at `0x14289044d..0x14289046d` |
| `0x6D5` | 1 | `PostClassLeadingByte` | u8 | `0x00` | first byte after class FString; **semantics not decoded**, preserved verbatim |
| `0x6D6` | var | `Properties` | tagged property list | 0 properties for a default save | see §2 |
| `0x6D6` | 9 | `PropertyListTerminator` | FString | `"None"` (`05 00 00 00 4e 6f 6e 65 00`) | tagged property list terminator |
| `0x6DF` | 4 | `Trailer` | u8[4] | `00 00 00 00` | last 4 bytes of every capture; **semantics not decoded**, preserved verbatim |
| `0x6E3` | — | end | — | `1763` bytes | `0x038 + 83*20 = 0x6B4`; `+33 = 0x6D5`; `+1 = 0x6D6`; `+9 = 0x6DF`; `+4 = 0x6E3` |

Class-name variants (all start at `0x6B4`; the body then follows the FString):

| Class | FString length prefix | Wire bytes | Default file size |
|---|---:|---:|---:|
| `/Script/Bacchus.BCS_SaveGame` | 29 | 33 | 1763 |
| `/Script/Bacchus.BCS_SystemSaveGame` | 35 | 39 | 1769 (`0x6E9`) |
| `/Script/Bacchus.BCS_GameUserSettings` | 37 | 41 | one-property GVAS view (not the Windows on-disk settings format) |

### 1.2 FString wire form (confirmed)

- `i32` length prefix.
- `0` → empty string, no following bytes.
- `> 0` → `length` bytes of single-byte (ANSI/ASCII) text including a trailing
  `0x00`.
- `< 0` → `-length` UTF-16LE code units including a trailing `0x0000`
  terminator; byte count is `2 * -length`.
- The codec keeps the original text/encoding so parse→serialize is byte-exact;
  writer emits ANSI when the text is representable (no authored BCS string
  needs UTF-16 except user/system-supplied `CultureName` such as `日本語`).

### 1.3 Loader core pseudocode (`0x142890130`, confirmed disassembly)

```text
LoadGameFromMemory(reader, out_obj):
  if reader is empty: return null                              ; [rcx+8] == 0 guard
  archive = FMemoryArchive(reader)                             ; call 0x1412ec0f0
  magic = archive.ReadU32()                                    ; 0x142890243/0x142890283
  if magic == 0x53415647 ("GVAS"):
      file_version = archive.ReadI32()                         ; 0x1428902af
      if file_version >= 3:                                    ; 0x1428902f1
          package_version = ReadPackageFileVersion(archive)    ; call 0x1412a15c0
      else:
          # legacy FileVersion < 3 path: reads a single i32 package version
          # and maps it via 0x141309eb0. Shipping writer never emits this;
          # probe31 observed FileVersion=2 rejected.
          package_version = LegacyMap(archive.ReadI32())       ; 0x142890319, 0x141309eb0
      engine_version = ReadEngineVersion(archive)              ; call 0x1412a1690
      archive.vtable[+0x100](package_version)                  ; 0x142890394
      archive.vtable[+0x110](engine_version)                   ; 0x1428903a7
      if file_version >= 2:                                    ; 0x1428903ad
          custom_format = archive.ReadI32()                    ; 0x1428903c5
          ReadCustomVersions(archive, (u8)custom_format)       ; 0x1412fb1f0
          archive.vtable[+0x68](custom_version_container)      ; 0x142890423
  class_name = archive.ReadFString()                           ; 0x142890426 -> 0x14115fda0
  cls = ResolveClass(class_name)                               ; 0x1413dfda0 + 0x1413f7c00
  if cls == null: return failure (error log path 0x142890475..) ; probe31 h_badclass
  obj = NewObject(cls)                                         ; 0x141456240
  InitObject(obj)                                              ; 0x14138b180 / 0x1413bb4c0
  obj.vtable[+0xc8](archive)                                   ; 0x142890546: tagged properties
  return obj
```

Notes proven by the disassembly: there is **no upper bound** on `FileVersion`
(only `cmp < 3`); `FileVersion >= 2` triggers the i32 custom-version-format
read; the magic mismatch path jumps to the class-name read and ultimately fails
class resolution (probe31 `g_badmagic` observed rejection). The property body
is object serialization through `[obj vtable + 0xc8]`; the loader's per-property
loop was not single-stepped by p12 — the wire grammar in §2 is recovered from
the committed original-build captures (every captured file parses exactly,
generic and typed round-trips are byte-exact, and unknown properties stay
intact).

Writer counterpart (`0x14289ad60` SaveGameToMemory core): constructs an
`FMemoryWriter`-style archive (ctor `0x1412ec0f0`, vtable `0x1469449f0`), fills
the header (magic, FileVersion 3, engine version 5.8.4 CL 58902052, branch,
custom format 3, 83 custom versions, class FString) through the bidirectional
serializer `0x1428a2480` (called at `0x14289aea1`), then serializes the object
through `[vtable + 0xc8]`.

### 1.4 Custom version table (83 entries, confirmed bytes)

Each entry is 16 raw GUID bytes followed by an i32 version. The table is
identical in all captures. Full machine-readable copy:
`analysis/gameplay/save_format_recovered.json → gvas_header.custom_versions`.
The GUIDs are opaque Engine/plugin custom-version IDs; their semantic names
were not decoded in p12.

| # | GUID (hex) | Version |
|---:|---|---:|
| 0 | 22d5549cbe4f26a846072194d082b461 | 44 |
| 1 | a35c9162f74b8e1cc7120ea3f79d21c8 | 44 |
| 2 | 240d40cc7b4ee9e083a2f99b27c0c0dc | 0 |
| 3 | e432d8b00d4f891fb77ecfaca24afd36 | 10 |
| 4 | 2843c6e1534d2ca2868e6ca38cbd1764 | 0 |
| 5 | 3cc15e37fb48e406f08400b57e712a26 | 4 |
| 6 | ed68b0e4e94294f40bda31a241bb462e | 40 |
| 7 | 3f74fccf8044b043df14919373201d17 | 37 |
| 8 | b5492bb0e94420bbb73204a36003e452 | 3 |
| 9 | 5c10e4a4b549a159c440c5a7eedf7e54 | 0 |
| 10 | c931c839dc47e65a179c449a7c8e1c3e | 0 |
| 11 | 331bf078984feaebea84b4b9a25ab9cc | 20 |
| 12 | 0f383166e0434d2d27cf09805aa95669 | 0 |
| 13 | 9f8bf812fc4a75880cd97ca629bd3a38 | 49 |
| 14 | 4ce75a7b104c70d2985758a95a2a210b | 13 |
| 15 | 186929d7dd4bd61da864e29d8438c13c | 3 |
| 16 | 7852a1c2fe4ae7bfff90176c55f71d53 | 1 |
| 17 | d4a3ac6ec14cec40ed8b86b7c58f4209 | 3 |
| 18 | dd75e5292746a3e076d2109deadc2c23 | 17 |
| 19 | 5da643af4749d37f8e3e739805bbc1d9 | 15 |
| 20 | ec6c266b8f4bc71ed9e40ba307fc4209 | 1 |
| 21 | 613df70dea473fa2e98927b79a49410c | 1 |
| 22 | 86181d60844f64acded316aad6c7ea0d | 268 |
| 23 | 5b2cbc8de043a754bbfc68a76090a27d | 8 |
| 24 | b7064c5bf84a632470bf5b80ddd0f5cd | 15 |
| 25 | 686308e7584c236b701b3984915e2616 | 20 |
| 26 | d6bcff9d58014f49821221e288a8923c | 11 |
| 27 | acd0aef26f41fe9a7faa6486fcd626fa | 1 |
| 28 | 0b1f4f17a545c6b4e82e3fb17d91fbd0 | 10 |
| 29 | 834af9356c4058e2f50918a37c241096 | 41 |
| 30 | 6ec18fb6e2421b8b5c2153b4fe448805 | 1 |
| 31 | 0685e1b2c2cf7342bbf44ea507ba8b75 | 1 |
| 32 | 3689f564ba421bfd897296ba4efad0d5 | 1 |
| 33 | 81d57d69ab414fe6ec514aaa28b6b7be | 123 |
| 34 | 425e9bd8464dbd24a8ac1284791764df | 68 |
| 35 | 525dda5948493212785978b88be9b870 | 9 |
| 36 | 27d80e6f954809a68d99919ca40e1890 | 2 |
| 37 | e38bd5308242ea9559b1e3a66ab0ebd8 | 1 |
| 38 | e79e7f713a49b0e93291b3880781381b | 24 |
| 39 | aa1c1ee25e4247afd46abf89bba8444c | 0 |
| 40 | 7e154a13a349e2d53c844e8d319efe98 | 5 |
| 41 | fc09c46886499570d2ac6389835186c4 | 3 |
| 42 | 2e20139579b2a1ebbae57ff1f2c390ab | 5 |
| 43 | 1c1be3b6ec119fd2859f7e85e270996f | 1 |
| 44 | 40eb564adc11f5107e34d392e76ac9b2 | 3 |
| 45 | f215c2dcd04cb46ca0a29396236d6abe | 2 |
| 46 | 8a991784ec43c0bb19d1b38122272d07 | 19 |
| 47 | 004a8ad7974658e8b519a8bab4467d48 | 18 |
| 48 | 86f879551f4c3a937b08ba832fb96163 | 2 |
| 49 | 52be2f610b4053da914f0d917c85b19f | 1 |
| 50 | 0153d279f841af47e710cfad165c4197 | 2 |
| 51 | 753f4e80494b8870068cd6a4dcb67e3c | 5 |
| 52 | f448d01e684c2e2fa453d0892d108ff1 | 1 |
| 53 | eab762a43a4e99f41fecc199b2e12482 | 4 |
| 54 | 4f359d502f49e6f6b28549a71c633c07 | 0 |
| 55 | bdfdb52e104dac018ff33681daa59333 | 5 |
| 56 | 78563412785634127856341278563412 | 5 |
| 57 | 8ee1af23584ee14c52c2618db7be53b9 | 11 |
| 58 | 3ef0a495e4490b7e56d343bad987ff94 | 7 |
| 59 | 194d0c4370495471699b6987e5b090df | 15 |
| 60 | bd32feaa144c9553255e6ab6ddd13210 | 1 |
| 61 | f20a68fba34bef59b519a8ba3d44c873 | 2 |
| 62 | 0eb75099174e1ab40dfaccbbd67f8157 | 1 |
| 63 | fa7af5fc8342765058e6a9b9322da0ff | 93 |
| 64 | 3113e22823471f5064fa10811eda10ea | 19 |
| 65 | def0c460344c268b017293aacc09ff5d | 1 |
| 66 | a98ccb8b7c492b64549875abe15c8744 | 1 |
| 67 | 27c22654b245314b1fed9b9b26b17f32 | 2 |
| 68 | ed0a3111614d552ea39a67af2c08a1c5 | 17 |
| 69 | ed0a3111614d552ea39a67af2a08a1c5 | 7 |
| 70 | 4e7ce782a5432333c5136bb4f30d3197 | 0 |
| 71 | 7b47250901403d7673d6919d11b4750b | 1 |
| 72 | 1b218842c6164845b267761a002a7a50 | 1 |
| 73 | e7a30463594f5900bd21fc8c4efd2177 | 0 |
| 74 | 9b9549dce74dc05388ea5691395d7c5e | 25 |
| 75 | fb0c82a75943a720142c548c50cf2396 | 43 |
| 76 | 1a5c8ae60dcac342b24114b0ddf2c128 | 33 |
| 77 | 85d2f3b7085e1c4a719f6b2d148a0ec5 | 6 |
| 78 | aae1ed937573ca10288af94da057b149 | 14 |
| 79 | 78bbdff6e4a050bb4db8184023afcb60 | 14 |
| 80 | 9b3549dce74dc05388ea2691395d1c5e | 0 |
| 81 | 965196abfc08d8458d22d7b79e56ad78 | 1 |
| 82 | cdb08acbde4b8ce7931362a862efe914 | 0 |

## 2. Tagged property grammar (confirmed bytes; parser loop not single-stepped)

After the post-class leading byte, the object body is a tagged property list:

```text
property_list := property* FString("None")
property      := FString(name)
                 type_tree
                 i32 payload_size
                 u8  tag
                 u8[payload_size] payload
type_tree     := FString(type_name)
                 i32 child_count
                 type_tree * child_count
```

- Terminator `None` is an ordinary FString (`05 00 00 00 "None" 00`) and is
  present at every nesting level (including nested struct bodies).
- After the top-level terminator there are exactly 4 trailing bytes (`00 00 00 00`
  in every capture; `Trailer`). Generic parse preserves the post-class leading
  byte and trailer verbatim (any value), so a capture with non-zero bytes still
  round-trips.
- Duplicate property names in one property list are refused by the host codec
  (`PARSE_ERROR`; original behavior not probed).
- Unknown property names **and** unknown property types are preserved raw in
  the generic AST. The typed loader keeps unknown top-level/nested properties in
  `unknown_properties`, appends them after known properties on write, and lists
  them through `unknown_paths()` as
  `BCS_SaveGame.<Name> (<PropertyType>)` / `BCS_SaveGame.SearchState.<Name> (<PropertyType>)`.
- `payload_size` is the byte length of the payload that follows the tag byte
  (not including the tag). It must be non-negative and fit in the remaining
  input.
- The writer only uses property tags `0x00`, `0x08` (native structs) and `0x10`
  (Bool true). The codec accepts those where the original captures prove them
  and validates them per type (see §4). Bool payload size is always 0; `0x10`
  means true, `0x00` means false. All scalar/array/map/struct properties use
  tag `0x00`, except `DateTime` and `IntPoint` which use tag `0x08`.

### 2.1 Property types used by BCS saves

| Property type | TypeTree | Payload | Tag |
|---|---|---|---|
| `IntProperty` | `IntProperty` (0 children) | i32 | `0x00` |
| `UInt32Property` | `UInt32Property` | u32 | `0x00` |
| `Int64Property` | `Int64Property` | i64 | `0x00` |
| `UInt64Property` | `UInt64Property` | u64 | `0x00` |
| `FloatProperty` | `FloatProperty` | f32 | `0x00` |
| `DoubleProperty` | `DoubleProperty` | f64 | `0x00` |
| `BoolProperty` | `BoolProperty` (0 children) | none (`size = 0`) | `0x10` true / `0x00` false |
| `StrProperty` | `StrProperty` | FString | `0x00` |
| `NameProperty` | `NameProperty` | FString | `0x00` |
| `EnumProperty` | `EnumProperty` → [ `<EnumName>` → [`/Script/Bacchus`], `ByteProperty` ] | FString `"<EnumName>::<Member>"` | `0x00` |
| `StructProperty` `DateTime` | `StructProperty` → [`DateTime` → [`/Script/CoreUObject`]] | u64 ticks | `0x08` |
| `StructProperty` `IntPoint` | `StructProperty` → [`IntPoint` → [`/Script/CoreUObject`]] | two i32 `(X, Y)` | `0x08` |
| `StructProperty` `BCS_SearchSaveState` | `StructProperty` → [`BCS_SearchSaveState` → [`/Script/Bacchus`]] | nested property list + `FString("None")` | `0x00` |
| `ArrayProperty` | `ArrayProperty` → [ element TypeTree ] | `i32 count` + elements | `0x00` |
| `MapProperty` | `MapProperty` → [ key TypeTree, value TypeTree ] | see below | `0x00` |

Array payloads:

- Scalar/Name elements are untagged fixed-width values (`i32` for
  `IntProperty`; FString for `NameProperty`) with no per-element header.
- `StructProperty` elements are a tagged property list each (all fields of the
  element schema are emitted even when equal to the default, followed by
  `FString("None")`). This is confirmed by captured `SoulAssignments` arrays
  and by probe-created arrays of `BCS_SearchSavedSoulAssignment` /
  `BCS_SearchSavedRabbitAssignment`.
- Element count must be non-negative and fit the remaining payload; trailing
  bytes after the declared elements are rejected.

Map payloads (confirmed bytes):

```text
i32 field0          # 0 in every captured map; interpreted as removed-key count (hypothesis)
i32 count
count * (key, value)
```

- Key/value encodings: `IntProperty` = i32; `NameProperty` = FString. No
  per-entry tagged headers.
- Wire/insertion order is preserved on parse and emitted in dict iteration
  order.
- `field0 != 0` is **not** supported: the removed-key layout was not recovered
  and the host codec refuses it (`PARSE_ERROR`). Duplicate map keys are also
  refused.

## 3. Enums (confirmed member names/values; INI spelling partly confirmed)

From shipping exe string anchors and reflected mappings (probe32/33, p73
evidence), independently re-checked in p12 codec tables:

| Enum | Members (values) | Sentinel |
|---|---|---|
| `EBCS_Difficulty` | `Normal`=0, `Hard`=1 | `EBCS_MAX`=2 (not a valid value) |
| `EBCS_TextSpeedType` | `Slow`=0, `Normal`=1, `Fast`=2, `Maximum`=3 | `EBCS_MAX`=4 (not a valid value) |

- GVAS representation is always `EnumName::Member` (e.g.
  `EBCS_Difficulty::Hard`, captured in `bcs_savegame_scalars.sav`).
- INI representation observed in original captures is `EnumName_Member` (e.g.
  `EBCS_TextSpeedType_Fast`). The reader additionally accepts `::` and bare
  member text; the writer emits the observed `_` spelling. `EBCS_MAX`,
  unknown members, wrong case and missing text are rejected
  (`VALIDATION_FAILED`).

## 4. Load policies, refusal behavior and error codes

Two codec policies:

- `DEFAULT_POLICY = LoadPolicy(strict=True, max_file_version=64)` — port
  header policy: `FileVersion == 3`, `UE4Version >= 522`, `UE5Version >= 1018`,
  `CustomVersionFormat == 3`. `SaveDataVersion` is a typed game-data property
  and is **not** capped by either policy (any int32 >= 0 is accepted).
- `ORIGINAL_TOLERANT_POLICY = LoadPolicy(strict=False, max_file_version=None)`
  — mirrors the observed original loader: `FileVersion >= 3` takes the same v3
  layout with **no upper bound** (probe31 accepted FileVersion 4); package
  versions are not floor-checked (probe31 accepted UE4 523 / UE5 1019). The
  original loader `0x142890130` only compares `FileVersion` against signed
  lower bounds (`< 3` / `< 2`); it has no upper bound, and the live original
  writer emits `SaveDataVersion=19` for GameData and `SaveDataVersion=1`
  (`CultureName="en"`) for SystemData (agent-39 par06 captures, re-verified
  byte-exact by fix10 agents 33/43).

Error codes (`CodecError.code`): `INVALID_ENVELOPE`, `UNSUPPORTED_VERSION`,
`PARSE_ERROR`, `KIND_MISMATCH`, `VALIDATION_FAILED`. The CLI prints them in a
single line and exits 1 on failure.

| Situation | Original loader (observed / probe) | Strict host | Tolerant host |
|---|---|---|---|
| Magic ≠ `GVAS` / input < 4 bytes | rejects (probe31 `g_badmagic`) | `INVALID_ENVELOPE` | `INVALID_ENVELOPE` |
| `FileVersion < 3` (e.g. 2) | rejects (probe31 `d_ver2`); loader has legacy branch at `0x1428902f1` | `UNSUPPORTED_VERSION` | `UNSUPPORTED_VERSION` |
| `FileVersion > 3` (e.g. 4) | **tolerates** (probe31 `c_ver4`); no upper bound in `0x142890130` | `UNSUPPORTED_VERSION` | accepts, parses v3 layout |
| `UE4Version < 522` / `UE5Version < 1018` | not probed lower | `UNSUPPORTED_VERSION` | accepted (no floor) |
| `UE4Version 523` / `UE5Version 1019` | tolerates | accepted | accepted |
| `CustomVersionFormat != 3` | not probed; loader passes low byte to `0x1412fb1f0` | `UNSUPPORTED_VERSION` | `UNSUPPORTED_VERSION` |
| `CustomVersionCount` negative / > 4096 / table truncated | loader bounds-checks | `PARSE_ERROR` | `PARSE_ERROR` |
| Wrong class name for typed schema | rejects (probe31 `h_badclass`); class resolution at `0x14289044d..` | `KIND_MISMATCH` | `KIND_MISMATCH` |
| Truncated header/body/trailer | rejects (probe31 `j_truncated`) | `PARSE_ERROR` | `PARSE_ERROR` |
| Extra bytes after the 4-byte trailer | not probed | `PARSE_ERROR` | `PARSE_ERROR` |
| Declared property size negative / beyond remaining input | not probed | `PARSE_ERROR` | `PARSE_ERROR` |
| Array/map count negative / beyond input | not probed | `PARSE_ERROR` | `PARSE_ERROR` |
| Duplicate property name in a property list | not probed | `PARSE_ERROR` | `PARSE_ERROR` |
| Known property with wrong TypeTree | not probed | `KIND_MISMATCH` | `KIND_MISMATCH` |
| Unknown property name (known or unknown TypeTree) | game logic ignores unknown property | preserved verbatim + reported in `unknown_fields` | same |
| Unknown enum member / `EBCS_MAX` / missing prefix | not probed | `VALIDATION_FAILED` | `VALIDATION_FAILED` |
| `SaveDataVersion > 3` (e.g. 4, live 19) | no probed refusal; live writer emits GameData 19 / SystemData 1 | accepted, value preserved verbatim on re-save | same |
| `SaveDataVersion < 0` | not probed | `VALIDATION_FAILED` (host sanity check) | `VALIDATION_FAILED` (host sanity check) |
| Map first i32 ≠ 0 | not probed | `PARSE_ERROR` (layout not recovered) | same |
| Duplicate map key | not probed | `PARSE_ERROR` | same |
| Bool payload non-empty / tag not `0x00`/`0x10` | not probed | `PARSE_ERROR` | same |
| `DateTime`/`IntPoint` tag ≠ `0x08`, scalar tag ≠ `0x00` | not probed | `PARSE_ERROR` | same |
| Trailing bytes inside struct/array/map payload | not probed | `PARSE_ERROR` | same |
| Wrong payload size for fixed scalar (e.g. 8-byte Int) | not probed | `PARSE_ERROR` | same |
| Non-finite float/double, bool where int expected, int out of range | not probed | `VALIDATION_FAILED` | same |
| Struct payload missing `None` terminator | not probed | `PARSE_ERROR` | same |

`SaveDataVersion` is read from the typed values. The former host cap of 3 was
removed: the original loader has no upper bound on either `FileVersion` or
`SaveDataVersion`, and the live original writer emits 19 (GameData) and 1
(SystemData). Any int32 `>= 0` is accepted on load and save and preserved
verbatim on re-save; `< 0` or non-int is `VALIDATION_FAILED` (host sanity
check, not originally probed). Generic parsing does not inspect it, and the
future-data-version vector `bcs_savegame_future_data_version.sav`
(`SaveDataVersion=4`) round-trips generic and typed byte-exact under both
policies. `new_fresh_save_file()` builds a fresh GameData with
`SaveDataVersion=19` and a fresh SystemData with `SaveDataVersion=1`,
`CultureName="en"`; the SystemData output is byte-identical to the live
original capture (1866 B, sha256 `7f28e230...`). The CDO/class default stays 0
so zero-property default fixtures stay unchanged.

## 5. Typed save schemas

Schemas were recovered from reflected property shapes (p73 probe
`mappings_save.txt` + CDO probes 32/33/34), then pinned by bytes. Defaults are
the CDO values. The GVAS typed serializer omits any property equal to its
class default (empty arrays/maps are defaults; string/Name default is
`"None"` for the search struct, empty for `CultureName`), emits non-empty
properties in schema order, emits array-of-struct elements with all fields
regardless of defaults, preserves map insertion order, and appends unknown
properties after known ones.

### 5.1 `BCS_SaveGame` — class `/Script/Bacchus.BCS_SaveGame`, slot `GameData` (46 properties)

Default object serializes to zero properties → the 1763-byte default file.
Defaults marked `*` were checked in both codec and tests.

| # | Property | Type | Default | Notes |
|---:|---|---|---|---|
| 0 | `SaveDataVersion` | Int | 0 | CDO default 0; fresh writer emits 19; any int32 >= 0 accepted and preserved |
| 1 | `ClearRoundIndex` | Int | 0 | |
| 2 | `GameLevel` | Int | 1 * | |
| 3 | `LevelWinCount` | Int | 0 | |
| 4 | `ChallengeMaxStartedInternalLevel` | Int | 1 * | |
| 5 | `ChallengeBattleRound` | Int | 0 | |
| 6 | `bChallengeBattleUsesLevel4` | Bool | false * | probe33 CDO |
| 7 | `ChallengeBGMGameLevel` | Int | 0 | |
| 8 | `EachRoundWinCounts` | Map<Int,Int> | `{}` | wire order preserved |
| 9 | `UnlockedDrinkIDs` | Array<Int> | `[]` | |
| 10 | `CurrentSkillItemIDs` | Array<Int> | `[]` | |
| 11 | `SkillItemRanks` | Map<Int,Int> | `{}` | |
| 12 | `SeenSkillRanks` | Map<Int,Int> | `{}` | |
| 13 | `AchievedEndingIDs` | Array<Int> | `[]` | |
| 14 | `EndingIDsReachedThisRun` | Array<Int> | `[]` | |
| 15 | `bHasSeenFamRuleSuggest` | Bool | false | |
| 16 | `bHasSeenDrinkDeckHelp` | Bool | false | |
| 17 | `bHasSeenFirstPlayHelp` | Bool | false | |
| 18 | `bHasSeenLevelHelp` | Bool | false | |
| 19 | `bHasSeenFamTrickHelp` | Bool | false | |
| 20 | `bHasAcquiredRabbitMemo` | Bool | false | |
| 21 | `AcquiredTipIDs` | Array<Name> | `[]` | |
| 22 | `ReadTipIDs` | Array<Name> | `[]` | |
| 23 | `SeenPaintingIDs` | Array<Name> | `[]` | |
| 24 | `bHasPressedChallengeButton` | Bool | false | |
| 25 | `bFamInRoom` | Bool | false | |
| 26 | `bFamRoomMorningTalkPending` | Bool | false | |
| 27 | `OneNightCount` | Int | 0 | |
| 28 | `bHasWonAgainstFam` | Bool | false | |
| 29 | `AlcoholMax` | Int | 0 | |
| 30 | `PersistentAlcoholMaxBonus` | Int | 0 | |
| 31 | `Coins` | Int | 0 | |
| 32 | `LP` | Int | 0 | |
| 33 | `InitialActiveTrickCount` | Int | 0 | |
| 34 | `PlayerLevel` | Int | 1 * | |
| 35 | `TotalXP` | Int | 0 | |
| 36 | `Difficulty` | Enum<`EBCS_Difficulty`> | `Normal` | emits `EBCS_Difficulty::<Member>` |
| 37 | `RunAlcoholConsumed` | Int | 0 | |
| 38 | `bBarDrinkBonusPending` | Bool | false | |
| 39 | `LastSavedTime` | Struct<`DateTime`> | 0 | tag `0x08`, u64 ticks |
| 40 | `AcquiredSoulCounts` | Map<Name,Int> | `{}` | |
| 41 | `OwnedKeyItemIDs` | Array<Name> | `[]` | |
| 42 | `EverAcquiredKeyItemIDs` | Array<Name> | `[]` | |
| 43 | `PendingNextRoundSoulIDs` | Array<Name> | `[]` | |
| 44 | `RecentAcquiredSoulIDs` | Array<Name> | `[]` | |
| 45 | `SearchState` | Struct<`BCS_SearchSaveState`> | defaults | nested tagged list + `None`; omitted when all defaults |

### 5.2 `BCS_SearchSaveState` — nested struct (12 fields)

| # | Property | Type | Default |
|---:|---|---|---|
| 0 | `bInProgress` | Bool | false |
| 1 | `bWin` | Bool | **true** (probe34 CDO bytes `00 01`) |
| 2 | `PlayerAlcohol` | Int | 0 |
| 3 | `FamAlcohol` | Int | 0 |
| 4 | `RemainingSearchCount` | Int | 0 |
| 5 | `MaxSearchCount` | Int | 0 |
| 6 | `SoulAssignments` | Array<Struct<`BCS_SearchSavedSoulAssignment`>> | `[]` |
| 7 | `RabbitSpotName` | Name | `"None"` |
| 8 | `bRabbitFound` | Bool | false |
| 9 | `RabbitAssignments` | Array<Struct<`BCS_SearchSavedRabbitAssignment`>> | `[]` |
| 10 | `bFamRoomDocumentsRead` | Bool | false |
| 11 | `bBarDrinkUsed` | Bool | false |

Because `bWin` defaults to **true**, a non-default `bWin=false` is emitted as a
`BoolProperty` with tag `0x00` and size 0 (vector
`p12_savegame_search_populated.sav`). When `SearchState` itself is all-default
it is omitted from `BCS_SaveGame` (so `bInProgress=false, bWin=true` are the
in-memory values after loading the default file).

### 5.3 Struct-array element schemas

`BCS_SearchSavedSoulAssignment` (2 fields, element writer emits both even when
default):

| # | Property | Type | Default |
|---:|---|---|---|
| 0 | `SpotName` | Name | `"None"` |
| 1 | `SoulID` | Name | `"None"` |

`BCS_SearchSavedRabbitAssignment` (3 fields, all emitted):

| # | Property | Type | Default |
|---:|---|---|---|
| 0 | `SpotName` | Name | `"None"` |
| 1 | `MemoID` | Name | `"None"` |
| 2 | `bFound` | Bool | false |

### 5.4 `BCS_SystemSaveGame` — class `/Script/Bacchus.BCS_SystemSaveGame`, slot `SystemData` (2 properties)

| # | Property | Type | Default |
|---:|---|---|---|
| 0 | `SaveDataVersion` | Int | 0 |
| 1 | `CultureName` | Str | `""` |

Default 0-property file is 1769 bytes (`0x6E9`); class name is 6 bytes longer
than `BCS_SaveGame`. `CultureName` is a plain FString and can be UTF-16LE
(`p12_system_utf16.sav`: `日本語`, negative length `-4`). The live original
writer emits `SaveDataVersion=1`, `CultureName="en"` for a fresh SystemData
(1866 B, sha256 `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`,
agent-39 par06 capture re-verified by fix10 agents 33/43);
`new_fresh_save_file(CLASS_SYSTEM_SAVEGAME)` reproduces those bytes exactly.

### 5.5 `BCS_GameUserSettings` — class `/Script/Bacchus.BCS_GameUserSettings` (18 properties)

This is the GVAS view of the settings object (used if settings are serialized
inside a GVAS container). On Windows the live settings file is the INI document
in §6. Defaults match probe32 CDO raw bytes.

| # | Property | Type | Default | Observed in original INI? |
|---:|---|---|---|---|
| 0 | `TextSpeedType` | Enum<`EBCS_TextSpeedType`> | `Normal` (1) | yes |
| 1 | `SoundVolumeMaster` | Int | 100 | yes |
| 2 | `SoundVolumeBGM` | Int | 100 | yes |
| 3 | `SoundVolumeSE` | Int | 100 | yes |
| 4 | `SoundVolumeVoice` | Int | 100 | yes |
| 5 | `LookSensitivityMouse` | Int | 3 | yes |
| 6 | `LookSensitivityGamepad` | Int | 3 | yes |
| 7 | `bSpecialScreenEffect` | Bool | **true** | yes |
| 8 | `SearchFieldOfView` | Int | 80 | yes |
| 9 | `SearchMoveSpeedPercent` | Int | 100 | yes |
| 10 | `bInvertLookYMouse` | Bool | false | yes |
| 11 | `bInvertLookYGamepad` | Bool | false | yes |
| 12 | `MoveKeyPreset` | Name | `"WASD"` | yes |
| 13 | `BorderlessRenderResolution` | Struct<`IntPoint`> | `(0, 0)` | yes |
| 14 | `DialogueTextSpeedScale` | Float | `1.0` | **no** (GVAS-only) |
| 15 | `bDialogueIgnoreUserTextSpeed` | Bool | false | **no** (GVAS-only) |
| 16 | `bBacchusDefaultsApplied` | Bool | **true** | yes |
| 17 | `bMoveKeyPresetInitialized` | Bool | **true** | yes |

Tag checks observed in `p12_settings_gvas_nondefault.sav`: `TextSpeedType`
first, `BorderlessRenderResolution` tag `0x08`, `bSpecialScreenEffect=false`
tag `0x00`, `bInvertLookYMouse=true` tag `0x10`.

## 6. `GameUserSettings.ini`

### 6.1 Path and layout

- Observed Windows file (p73 capture): `%LOCALAPPDATA%/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/GameUserSettings.ini`.
  The exe contains only the generic strings `GameUserSettings`
  (`0x146956150`), `.ini` (`0x146955e74`) and
  `/Script/Engine.GameUserSettings` (`0x146eec07f`); `Saved/Config/Windows` is
  composed at runtime and is taken from the p73 capture (not single-stepped in
  p12). `C:\Users\...\AppData\Local\PUKEY_GODDESS_SHOT_TRICK\Saved\Config\Windows\GameUserSettings.ini`
  is the concrete path template.
- Encoding UTF-8 without BOM (host strict parser rejects a BOM as not observed
  in the original). Each line keeps its own EOL (`\r\n`, `\n`, `\r`, or empty
  at EOF); the lossless document model reproduces every untouched byte. New
  lines use the first line's EOL (`\r\n` by default).
- Line kinds: blank; comment (`;` or `#` after optional whitespace); section
  `[Name]`; key `Key=Value` split at the first `=` with the key trimmed and the
  value kept raw. Any other line is a parse error naming the 1-based line
  number (`p12_settings_malformed.ini`: `PARSE_ERROR ... line 3`).
- BCS section: `[/Script/Bacchus.BCS_GameUserSettings]`.
- The captured original file (`game_user_settings.ini`, p73) has 4 sections in
  this order: `ScalabilityGroups`, `/Script/Bacchus.BCS_GameUserSettings`,
  `/Script/Engine.GameUserSettings`, `/Script/Bacchus.BCS_UserSettingsSubsystem`.
  p12's synthetic `p12_settings_full.ini` vector mirrors that section order.
- The BCS section also carries inherited engine keys in the original capture
  (`bUseVSync`, `ResolutionSizeX`, `FullscreenMode` observed alongside the 16
  BCS keys); these are reported in `unknown_keys`, untouched on write.
- Three live original Windows boot captures (fix10 helper evidence a39,
  reconstructed byte-exact from ordered `(section,key,value)` pairs): boot1
  first launch 2232 B sha256 `270902ab...`, boot2 after language select 2232 B
  `5065f731...`, boot3 after new-game flow 2231 B `b81a52d1...`. All three have
  the same layout: leading `;METADATA=(Diff=true, UseCommands=true)`, 4
  sections, 72 key lines, 81 CRLF lines and a trailing blank line. boot1/2/3
  differ only in the 11 benchmark lines (`LastCPUBenchmarkResult`,
  `LastGPUBenchmarkResult`, 2x `LastCPUBenchmarkSteps`, 7x
  `LastGPUBenchmarkSteps`); the length difference is digit count. Section sizes:
  `ScalabilityGroups` 12 keys; `[/Script/Bacchus.BCS_GameUserSettings]` 58 keys
  (16 BCS + 42 inherited `UGameUserSettings` keys, including repeated benchmark
  step keys); `[/Script/Engine.GameUserSettings]` 1 key
  (`bUseDesiredScreenHeight=False`); `[/Script/Bacchus.BCS_UserSettingsSubsystem]`
  1 key (`LastWindowTitle=Drunken Goddess Reflux`).

### 6.2 Keys and value formats

Observed BCS keys in file order (16):

```text
TextSpeedType
SoundVolumeMaster
SoundVolumeBGM
SoundVolumeSE
SoundVolumeVoice
LookSensitivityMouse
LookSensitivityGamepad
bSpecialScreenEffect
SearchFieldOfView
SearchMoveSpeedPercent
bInvertLookYMouse
bInvertLookYGamepad
MoveKeyPreset
BorderlessRenderResolution
bBacchusDefaultsApplied
bMoveKeyPresetInitialized
```

Two further schema keys (`DialogueTextSpeedScale`,
`bDialogueIgnoreUserTextSpeed`) are **not** present in the captured original
INI; the host policy leaves them absent unless an INI already contains them.

| Type | Read | Write |
|---|---|---|
| Int | optional sign + decimal digits, trimmed; i32 range | decimal |
| Bool | case-insensitive `True` / `False` | `True` / `False` |
| Float | finite Python float (`nan`/`inf` rejected) | `%.6f` (observed: `FrameRateLimit=30.000000`, `LastRecommendedScreenWidth=-1.000000`, benchmark values); `sg.ResolutionQuality` uses general format (observed `93.75`) |
| Enum | `EBCS_TextSpeedType_<Member>`, or `EBCS_TextSpeedType::<Member>`, or bare `<Member>`; `EBCS_MAX` rejected | `EBCS_TextSpeedType_<Member>` (observed spelling) |
| Name | non-empty text (trimmed) | raw text |
| IntPoint | exactly `(X=<int>,Y=<int>)` | `(X=<int>,Y=<int>)` |

Read rules:

- Section absent → class defaults, no error.
- Missing keys → defaults.
- Malformed value → `VALIDATION_FAILED` naming `BCS_GameUserSettings.<Key>`.
- Keys in the section outside the 18 BCS properties → reported in
  `unknown_keys`, untouched.

Write rules (`apply_settings_to_ini` / `build_fresh_settings_ini_document`):

- Empty document (fresh save) and `create_if_missing=True`: emits the observed
  fresh-install layout above — `;METADATA`, `[ScalabilityGroups]` 12 keys,
  `[/Script/Bacchus.BCS_GameUserSettings]` 16 BCS keys + 42 inherited keys,
  `[/Script/Engine.GameUserSettings]`, `[/Script/Bacchus.BCS_UserSettingsSubsystem]`,
  CRLF with trailing blank. The 16 BCS values come from the typed settings
  (class defaults when absent, including `BorderlessRenderResolution=(X=0,Y=0)`);
  the inherited/scalability/benchmark/window-title values come from an explicit
  `FreshSettingsIniRuntime` input (Python dataclass / C++ struct). Its defaults
  are neutral (zero/empty/false counts, 1.0 benchmark multiplier, 2+7 zero
  benchmark steps, engine defaults for HDR nits/window title; no captured
  benchmark or display data baked in); the live boot1/2/3 documents are
  reproduced byte-exact when given their observed runtime values (including
  `BorderlessRenderResolution=(X=960,Y=720)`).
  `create_if_missing=False` on an empty document leaves it untouched and C++
  returns `NotFound`; the dedicated fresh writer returns `VALIDATION_FAILED` on
  a non-empty document.
- Existing section (non-empty document): updates the 16 observed keys in
  canonical order; missing observed keys are inserted after the last present
  canonical key (or after the header if none). `DialogueTextSpeedScale` and
  `bDialogueIgnoreUserTextSpeed` are updated **only if already present**.
- Missing section on a non-empty document (and `create_if_missing=True`):
  appends `[/Script/Bacchus.BCS_GameUserSettings]` with the 16 observed keys in
  canonical order, separated from existing content by one blank line; a final
  existing line lacking an EOL is terminated first so the result stays
  parseable.
- All other sections, comments, inherited engine keys, blank lines and unknown
  keys remain byte-for-byte intact. A second apply with the resulting values is
  byte-idempotent.
- Typed reader: first occurrence wins for duplicate BCS keys (matching C++),
  and every unknown key line in file order is reported (repeated
  `LastCPUBenchmarkSteps`/`LastGPUBenchmarkSteps` each count; 42 on a fresh
  document, 35 distinct names).

`p12_settings_full.ini` is p12's synthetic CRLF document with non-default values
for the 16 observed keys plus the 3 inherited keys, comments (`;` and `#`) and
the other sections. `p12_settings_minimal.ini` (LF, 3 keys) and
`p12_settings_gvas_keys.ini` (LF, 2 GVAS-only keys + `TextSpeedType`) cover
defaults and the GVAS-only-key policy. These INI vectors are p12-authored
synthetic text modelled on the observed layout; the malformed/minimal bytes
coincide with p73's `game_user_settings_corrupt.ini` / `game_user_settings_minimal.ini`.

## 7. Paths and slots

### 7.1 Windows (confirmed exe strings/flow; path format from p73 captures)

Active save path builder `0x1461b1090` composes the slots from the segments:

```text
%LOCALAPPDATA%  +  ".."  +  "LocalLow"  +  "AllianceArts"  +  "PUKEY_GODDESS_SHOT_TRICK"  +  "<slot>.sav"
```

String anchors: `LOCALAPPDATA` `0x1474c7a78`, `..` `0x146939da8`, `LocalLow`
`0x1474c7ad0`, `AllianceArts` `0x14793b368`, `PUKEY_GODDESS_SHOT_TRICK`
`0x147936a30`, format `%s.sav` `0x147e4d209`/`0x147e4d210`. Normalised root:

```text
C:/Users/<user>/AppData/LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK
  GameData.sav
  ChallengeData.sav
  SystemData.sav
```

Legacy scan `0x1461b0cf0` scans
`%LOCALAPPDATA%/../LocalLow/AllianceArts/DrunkenGoddessReflux` for `*.sav`
(strings `DrunkenGoddessReflux` `0x147e4d1e0`, `*.sav` `0x14705fad0`) and
migrates old saves; the active builder calls it once behind a global guard
(`0x1461b1246`). `legacy_save_candidates(local, slot)` returns
`[legacy_root/<slot>.sav, active_root/<slot>.sav]`.

- `GameData` — `BCS_SaveGame` (slot FString at `BCS_PlayerProgressSubsystem`
  object `+0x3f8`, p73 probe).
- `ChallengeData` — slot FString at subsystem object `+0x408` (p73 probe).
  p12 did not locate a separate challenge save class; it is treated as
  `BCS_SaveGame` until shown otherwise (`p12-open-7`).
- `SystemData` — `BCS_SystemSaveGame` (used with `SaveGameToSlot` `0x1428b0590`
  call sites).

Slot-name validation is **host policy** (not an exe check): `slot_path(root,
slot)` returns `""` for empty, `.`, `..`, names containing `/`, `\`, `:` or
NUL, or ending in `.`/space; otherwise `<normalised root>/<slot>.sav`.

### 7.2 PS4 (host policy, console-PENDING)

Agreed interface with p27/p65: save root `/data/DrunkenGoddessReflux`, settings
`/data/DrunkenGoddessReflux/GameUserSettings.ini`, slot files
`/data/DrunkenGoddessReflux/<slot>.sav`. This is a port policy; PS4 hardware
mount/save_io behavior is console-PENDING (`p12-open-8`).

## 8. Exe anchors (p12 first-hand disassembly unless noted)

| VA | Function | Role / p12 evidence |
|---|---|---|
| `0x142890130` | LoadGameFromMemory / GVAS loader core | magic `cmp` at `0x142890283`; `FileVersion` `<3` branch `0x1428902f1`; package version `0x142890301` → `0x1412a15c0`; engine version `0x142890382` → `0x1412a1690`; archive vtables `+0x100`/`+0x110`; custom format i32 `0x1428903b4..` + call `0x1412fb1f0` (`0x142890412`) + vtable `+0x68`; class FString `0x142890426` via `0x14115fda0`; class resolve `0x1413f7c00`; object serialize vtable `+0xc8` (`0x142890546`) |
| `0x1428a2480` | FSaveGameHeader serializer | bidirectional header fields + custom versions + class; called from writer at `0x14289aea1` |
| `0x14289ad60` | SaveGameToMemory core | fills header (magic `0x53415647`, FileVersion 3, 5.8.4 CL 58902052, branch, format 3, 83 custom versions, class), then serializes object |
| `0x1412a15c0` | FPackageFileVersion serializer | UE4Version + UE5Version pair |
| `0x1412a1690` | FEngineVersion serializer | major/minor/patch u16, changelist u32, branch FString |
| `0x1412fb1f0` | FCustomVersionContainer serializer | custom-version entries (16-byte GUID + i32) |
| `0x1413bb4c0` | custom-version format/state init | stores format byte at `[rdi+0x98]`; called with `r8b=1` at `0x142890530` |
| `0x1413bba30` | archive teardown helper | called at `0x14289054d` |
| `0x1428b0590` | SaveGameToSlot | writes raw GVAS bytes for a slot; header-writer call at `0x1428b07b3` |
| `0x1428905b0` | LoadGameFromSlot slot helper | reads `.sav` bytes; magic check at `0x142890768` |
| `0x1461b1090` | Active save path builder | builds LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK path + `%s.sav`; calls legacy scan at `0x1461b1246` |
| `0x1461b0cf0` | Legacy save scan/migration | `DrunkenGoddessReflux/*.sav` scan |
| `0x1474c7a78` etc. | Literal strings | paths, header branch, `GameUserSettings`, `.ini`, `/Script/Engine.GameUserSettings` |

## 9. Test vectors (`tests/gameplay/save_vectors/`)

20 files + `manifest.json`, total **32,193 bytes**. All 16 `.sav` vectors are
regenerated byte-for-byte by the p12 Python encoder; the 11 recovered-spec
`.sav` hashes are pinned in `tools/gameplay/gen_save_vectors.py`
(`PINNED_SPEC_HASHES`) and independently match p73's committed fixtures
(8 byte-identical to original-build captures, 3 synthetic spec variants). The
remaining 5 `.sav` and 4 `.ini` files are p12 synthetic vectors.

| File | Bytes | SHA-256 | Provenance | Description |
|---|---:|---|---|---|
| `bcs_savegame_default.sav` | 1763 | `f447f99c8a5871bb38bd039d4cbe1739dd5390f5cfc137536fefaa62086a5fb2` | capture-identical | BCS_SaveGame default (0 properties) |
| `bcs_savegame_file_version4.sav` | 1763 | `37655aea99ace9fc2e7f33651e1d9986cfd025cccabbd46581992a436e2128de` | synthetic | default body, header FileVersion=4; strict refuses, tolerant accepts |
| `bcs_savegame_future_data_version.sav` | 1812 | `908d832592b96003fbc0617b80bd45a00bbbe919ea6878a1a2d074630518e343` | synthetic | SaveDataVersion=4; generic + typed round-trip OK and value preserved (no cap; live original writer emits GameData 19) |
| `bcs_savegame_map_int_int.sav` | 1924 | `a2236f0945be8f70a9bc045b351d531922bb8d4bbc4a43a00c8b6af860e634e4` | capture-identical | Map<Int,Int> EachRoundWinCounts `[(1,10),(2,20)]` |
| `bcs_savegame_map_name_int.sav` | 1876 | `128b69d5679e1c5a4e0af62eda892b24c6f80688f14acb1ee0cc54f412d4650e` | capture-identical | Map<Name,Int> AcquiredSoulCounts `[(SoulABC,3)]` |
| `bcs_savegame_scalars.sav` | 2327 | `1b01c3b02731f161bbe8987b8f4871c69084c80b17c807d8910212870a8bf2be` | capture-identical | Int/Bool/Array<Int>/Enum<Difficulty>/DateTime coverage |
| `bcs_savegame_search_state.sav` | 2208 | `f86d2d3be313ff9e3faa4258ca9bcd5892d34301640d8460e176ba08bba5d2ce` | capture-identical | nested BCS_SearchSaveState, default `bWin` omitted |
| `bcs_savegame_soul_array.sav` | 2107 | `6fda7192c88bef905328602a61baabc5d77a6cc6a33f9855bbbde4534204f92e` | capture-identical | Array<BCS_SearchSavedSoulAssignment> emitting all default fields |
| `bcs_savegame_unknown_field.sav` | 1804 | `18063dfa9c5b2ffd0186a548e32919bc62aa7f29e086c0e446926fc7d4218b0c` | synthetic | unknown BoolProperty `FutureFlag` preserved verbatim |
| `bcs_system_culture.sav` | 1869 | `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071` | capture-identical | BCS_SystemSaveGame SaveDataVersion=3 CultureName=en-US |
| `bcs_system_default.sav` | 1769 | `4bc2ebdeb2ec01d3b429e6a065b3fe0643d79061bf44d115fc489a2f55824b2a` | capture-identical | BCS_SystemSaveGame default (0 properties) |
| `p12_file_version2.sav` | 44 | `e15e75999d406595df3d003df87e2b352c9464d5403d6ed7735ebc645065f87c` | synthetic | legacy FileVersion=2 marker; refused under both policies |
| `p12_savegame_forward_props.sav` | 2188 | `7234d28d6b6154bbb538a215a6ac43b4acbd66aec26018a93e6116f9d74e1ab1` | synthetic | unknown props at top level and nested (`Int8Property`, `StructProperty`, `IntProperty`) preserved |
| `p12_savegame_search_populated.sav` | 3186 | `4e05b15ca3370520b92a7f39e02efb73ea8029789a53487e73ce83f6dc9d94a3` | synthetic | populated SearchState incl. non-default `bWin=false`, 2 soul + 2 rabbit elements |
| `p12_settings_full.ini` | 883 | `50948d5017d3f226eabbc140e9b121255cb4e4b52e1231158560cb5319d2662d` | synthetic | CRLF INI, 4 sections, 16 observed BCS keys + 3 inherited engine keys |
| `p12_settings_gvas_keys.ini` | 143 | `e178208102b0eb9a49e878eff26eee52ab6af5ba1c18ec32c6c82a642ad1bf6e` | synthetic | LF INI with the two GVAS-only keys + TextSpeedType |
| `p12_settings_gvas_nondefault.sav` | 2458 | `547e42a5d66035ff90862662e0a11a4d831e6f8de1c6e7c38a494f49dd4255b3` | synthetic | BCS_GameUserSettings GVAS view with non-default values |
| `p12_settings_malformed.ini` | 74 | `9c9de21b4dd66985a76e4c565ec0fdaea0537e6e481178872f7131c5971fc589` | synthetic | malformed line at line 3 → `PARSE_ERROR` |
| `p12_settings_minimal.ini` | 124 | `50c6bc8858d50e3455236231c97ebb25b7da5a9710467f5cebd9685d49ec5b85` | synthetic | LF INI with 3 keys, remainder defaults |
| `p12_system_utf16.sav` | 1871 | `681964339fd55bec5e6384a3947780d6b4488f14259fd0cb9bcd98c8b47770a7` | synthetic | BCS_SystemSaveGame CultureName `日本語` (UTF-16LE FString, negative length) |

Reproduce from the repo root (`python` = 3.12.10):

```powershell
python tools\gameplay\gen_save_vectors.py --check
python -m unittest discover -s tests\gameplay -p "test_bcs_save_codec.py" -v
python tools\gameplay\build_save_format_analysis.py --check
python tools\gameplay\validate_save_format.py
python tools\gameplay\bcs_save_codec.py info tests\gameplay\save_vectors\bcs_savegame_scalars.sav
```

Expected: generator `20 vectors + manifest.json checked, 0 failure(s), pinned
spec hashes 11/11 match`; unittest `Ran 74 tests ... OK`; analysis check prints
the on-disk SHA-256 (`d927ca11728af4652525eda75a97094e669742b25a229b5c10763a45fca901bc`
for the committed JSON); validator prints `OK ... 20 vectors checked (32193
bytes), pinned spec hashes 11/11 match`. Coverage of the 74 tests includes:

- header bytes/offsets, constant pins, 83-entry table, FString encodings and
  malformed FStrings;
- all 20 vectors: manifest/hash/regeneration equality, generic round-trip
  (byte-exact), typed round-trip (byte-exact), strict vs tolerant policies;
- corruption: bad magic/short input, FileVersion 0/1/2/4/5/1000/65, package
  version floors, custom-version format/count bounds, truncation at every byte
  of the default fixture and sampled offsets of a large fixture, trailing
  bytes, duplicate properties, wrong TypeTree (`KIND_MISMATCH`), unknown
  class, `SaveDataVersion` >= 0 acceptance/preservation and negative
  rejection, fresh-save writer values (GameData 19, SystemData 1/`en`), enum
  validation, array/map hostile counts
  (negative/huge/removed-count/non-zero/duplicate key), tag/size validation,
  NaN/Inf/type/range validation;
- schema defaults and omission rules (`bWin` default true, default-true
  settings bools, array-of-struct all-field emission, map insertion order,
  unknown props preserved and still round-tripping after edits);
- INI lossless parse/serialize, comments/BOM/newline handling, malformed line
  diagnostics, enum spellings, read defaults, apply/add/update semantics,
  GVAS-only key policy, idempotence;
- Windows/legacy/PS4 paths, slot validation, legacy candidates, CLI `info` /
  `roundtrip` / `paths` and failure exit codes.

`analysis/gameplay/save_format_recovered.json` (81,111 bytes, SHA-256
`d927ca11728af4652525eda75a97094e669742b25a229b5c10763a45fca901bc`) was
validated with both the repo's stdlib validator (which also re-runs the
analysis builder and vector checks) and `jsonschema` 4.26.0
`Draft202012Validator` (schema valid, 0 errors; a deliberate mutation produced
4 errors, confirming the schema is not vacuous). `jsonschema` is not part of the
repo's stdlib-only toolchain; the stdlib validator implements the schema
keywords used.

## 10. Confidence summary, open items and reconciliation

Confirmed directly by p12:

- GVAS magic/version fields, header layout and exact default bytes; 83-entry
  custom-version table; class FStrings; loader/writer function addresses and
  order of header operations (`0x142890130` disassembly).
- No checksum/compression/envelope; raw GVAS bytes; exactly 4 trailing bytes;
  post-class leading byte present.
- Typed schemas (property names/types/defaults) and byte-exact round-trip of
  all 11 recovered-spec `.sav` vectors (8 capture-identical) and the 5 p12
  `.sav` vectors with the independent Python codec.
- Serialization rules proven by captures: omission of defaults, Bool tag
  `0x10`/`0x00`, `DateTime`/`IntPoint` tag `0x08`, array-of-struct all-field
  emission, map wire order, unknown-property preservation.
- Active/legacy Windows path strings and builders (`0x1461b1090`,
  `0x1461b0cf0`).
- Lossless INI document model, section/16-key layout, value forms and
  update/add behavior (unit-tested; INI text is synthetic).

Open items (also `open_items` in the analysis JSON):

- `p12-open-1` (hypothesis): semantics of the post-class leading byte (`0x00`)
  and the 4-byte trailer (`00 00 00 00`); preserved verbatim. Next probe: step
  the object serialization vtable `+0xc8` / loader to see whether the byte is a
  serialization flag and what writes the trailer.
- `p12-open-2` (hypothesis): map payload first i32 named "removed-key count"
  by UE analogy; always 0 in captures; non-zero refused. Next probe: craft a
  map deletion in the original build or inspect the UE 5.8 MapProperty
  serializer.
- `p12-open-3` (hypothesis): INI `EBCS_Difficulty_Normal/_Hard` spelling and
  reader acceptance of `::` / bare members extrapolated from observed
  `EBCS_TextSpeedType_*`; no original INI with non-default difficulty
  captured. Next probe: set Difficulty=Hard in the original UI and capture the
  INI.
- `p12-open-4` (hypothesis): INI float format `%.6f` and update-only-if-present
  handling of the two GVAS-only keys are host policies inferred from the
  absence of those keys in captured INI. Next probe: trigger a settings write
  with these keys present in the original build.
- `p12-open-5` (confirmed-with-policy-gap): original loader tolerates
  `FileVersion > 3` with no upper bound; p12 strict policy accepts only 3 and
  tolerant policy mirrors the unbounded v3 parse. Package-version floors
  (522/1018) are host-strictness only; original did not probe lower values.
- `p12-open-6` (not-probed): `CustomVersionFormat != 3` and individual custom
  version entries; host refuses format != 3 and accepts any bounded list.
- `p12-open-7` (unresolved-class): `ChallengeData` slot string is known
  (`+0x408`) but p12 did not locate a distinct challenge save class; treated
  as `BCS_SaveGame`. Next probe: inspect the ChallengeData `SaveGameToSlot`
  call site / reflected class.
- `p12-open-8` (console-PENDING): PS4 save root `/data/DrunkenGoddessReflux`
  and `save_io` read/write are host-tested only; need hardware byte-hash
  comparison of `GameData.sav`, `SystemData.sav`, `GameUserSettings.ini`.
- `p12-open-9` (probe-provenance): live-probe observations (probe31–34, usmap
  shapes, original INI capture) are cited from p73's committed evidence; p12
  independently verified exe disassembly, default header bytes, all 14 p73
  fixture hashes, and regeneration of the 11 spec `.sav` bytes from its own
  encoder, but did not re-run the live probe harness.

Reconciliation with peers:

- **p73 (`origin/agent-51/p73`, commit `eb2366b`)**: p12 independently
  reproduced every one of the 11 spec `.sav` hashes from its own Python codec
  and nested `CUSTOM_VERSIONS` table at wire offsets `0x38..0x6B3`; this
  agrees with p73's C++ `GvasHeader` defaults, typed values and roundtrip
  claims. p12 adds a stricter/tolerant policy split, explicit test vectors for
  `FileVersion=2/4`, `SaveDataVersion=4`, UTF-16 strings, unknown nested
  properties and a 73-test suite (74 tests after fix10's SaveDataVersion-cap
  removal and live-capture checks) at disjoint paths. p12 did not modify
  `src/save/*`, `tools/save/*`, or `docs/gameplay/save_format_host.md`.
- **p45 (agent-54)**: p45 owns `BCS_GameUserSettings` + INI semantics; p12's
  INI codec and 18-property GVAS schema use the same property names and enum
  names communicated by agent-54 (`EBCS_Difficulty::Normal/Hard`,
  `EBCS_TextSpeedType_Slow/Normal/Fast/Maximum`). Any divergence found in
  p45's delivered branch should be reconciled in favour of exe anchors plus
  captured INI text.

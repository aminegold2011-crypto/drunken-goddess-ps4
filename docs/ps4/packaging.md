# PS4 packaging and launch path (unsigned homebrew)

> **Scope note (wave 5, reconciled by p94 on 2026-12-30T17:15Z).** `main` still
> carries the historical wave-4 packaging pipeline described here. Wave-5
> packaging tooling (`bundle_reference.py`, `release_split.py`, versioned
> references), the bundle-v2 build and the full-mode PKG repack live on unmerged
> branches `agent-31/p66`, `agent-46/p84`, `agent-4/p30` and `agent-51/p93`.
> Two wave-5 **v2.0 prereleases are published and artifact-verified**:
> `bundle-uniform720-v2` (102 assets, 2,564,463,802 B) and `ps4-fake-pkg-v2.0`
> (7 assets, 2,574,936,406 B; joined PKG 2,574,843,904 B sha256
> `9fa31ab5...`, magic `7f434e54`, validate 28/0, extract 106/106). However the
> published PKG embeds the p21 GNM-ON ELF `796913c1...` without p29 device
> markers or p28 runtime, so a **v2.1 repack (`p93`) is required**; the p85
> final gate returned **BLOCKED** (15 blockers) and no final release exists.
> See [RELEASE_NOTES.md](../RELEASE_NOTES.md) for exact hashes/commands and
> [project_status.md](../project_status.md) for canonical status.

Status: research complete and host-verified (2026-12-29, agent-47, task `c04`);
reconciled to wave-5 v2.0/v2.1 packaging state by `p94`. This document
describes the **unsigned / fake-PKG** PS4 path: compiled OpenOrbis ELF ->
fSELF/OELF -> `eboot.bin` -> GP4 project -> fake `.pkg` -> install and launch
on a GoldHEN-enabled PS4. The wave-5 package carries converted original assets
(`.dgpack` packs + loose movies), the GNM runtime ELF, `.sb` shaders and the
original-derived runtime metadata; raw original `.pak/.ucas/.utoc`/media stay
in the RDP cache and are never committed.

Evidence labels used below:

- **Confirmed** - observed directly on the host in this task, or read from the pinned public source/release artifact.
- **Unverified** - needs a real PS4 test console (no console was available for this task).
- **Open** - decision or fact that still has to be supplied by testers / integrators.

No Sony proprietary SDK files, signing keys, or original game files are required or included by this pipeline.
LibOrbisPkg builds an **unsigned fake PKG** using its public fake keyset; the real console installs it only after a homebrew enabler (GoldHEN) removes/patches signature and install checks.

---

## 1. Pipeline overview

```text
C/C++ sources
  -- clang/clang++ (--target=x86_64-pc-freebsd12-elf ...) --> *.o
  -- ld.lld (-m elf_x86_64 -pie --script link.x ...)     --> game.elf  (PS4 ELF, ET_SCE_EXEC_ASLR)
  -- create-fself -in=game.elf -out=game.oelf --eboot=eboot.bin --paid 0x3800000000000011
                                                         --> eboot.bin (fSELF) + game.oelf (intermediate)
staging directory (see section 2)
  -- PkgTool.Core sfo_new / sfo_setentry                 --> sce_sys/param.sfo
  -- create-gp4 -out pkg.gp4 --content-id=... --files "..." --> pkg.gp4
  -- PkgTool.Core pkg_build pkg.gp4 <output_dir>         --> <CONTENT_ID>.pkg  (fake PKG)
  -- PkgTool.Core pkg_validate <CONTENT_ID>.pkg          --> 28/28 [OK] checks
```

The verified reference run was the upstream `samples/hello_world` project from OpenOrbis v0.5.4
(`TITLE_ID=BREW00083`, `CONTENT_ID=IV0000-BREW00083_00-HELLOWORLD000000`) on a Windows host with
LLVM clang 20.1.8 and .NET SDKs 8-11. Results:

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `main.o` | 86,704 | - |
| `hello_world.elf` | 1,749,448 | - |
| `hello_world.oelf` | 1,824,984 | - |
| `eboot.bin` (fSELF, magic `4f 15 3d 1d`) | 1,211,200 | `985d120fd96b4d66501726f3a17a516374fef2b3087ae5547819a057399ecdd8` |
| `sce_sys/param.sfo` (source, before build) | 504 | `e6961b4920b486f82eac3aa09c9d2cb7c37799a33af18088f6c22419d57c80c5` |
| `IV0000-BREW00083_00-HELLOWORLD000000.pkg` (fake PKG, magic `7f 43 4e 54` = `\x7fCNT`) | 6,619,136 | `86a3922072e476eb1cae9d7a6f248ccd9393ddf4545d6b8fbaf4173494e49171` |

### 1.1 Compile and link the OpenOrbis ELF (Confirmed)

Flags follow `samples/hello_world/Makefile` and `build.bat` from v0.5.4. Example:

```powershell
$env:OO_PS4_TOOLCHAIN = "C:\path\to\OpenOrbis\PS4Toolchain"
clang++ --target=x86_64-pc-freebsd12-elf -fPIC -funwind-tables -c `
  -isysroot "$env:OO_PS4_TOOLCHAIN" `
  -isystem "$env:OO_PS4_TOOLCHAIN/include" `
  -isystem "$env:OO_PS4_TOOLCHAIN/include/c++/v1" `
  -o main.o main.cpp

ld.lld main.o -o hello_world.elf -m elf_x86_64 -pie `
  --script "$env:OO_PS4_TOOLCHAIN/link.x" --eh-frame-hdr `
  -L"$env:OO_PS4_TOOLCHAIN/lib" -lc -lkernel -lc++ "$env:OO_PS4_TOOLCHAIN/lib/crt1.o"
```

The release archive contains the OpenOrbis headers, libs, `link.x`, samples and prebuilt helper tools,
but **not** clang/lld: install LLVM separately (the README asks for clang and lld; host check used LLVM 20.1.8).

### 1.2 Create `eboot.bin` with `create-fself` (Confirmed)

```powershell
$env:OO_PS4_TOOLCHAIN = "C:\path\to\OpenOrbis\PS4Toolchain"
& "$env:OO_PS4_TOOLCHAIN\bin\windows\create-fself.exe" `
  -in=hello_world.elf -out=hello_world.oelf `
  -eboot="eboot.bin" --paid 0x3800000000000011
```

`create-fself` verifies the input ELF, produces the intermediate `.oelf` (PS4-flavoured ELF with
`.sce_dynlib_data`), then writes a fake SELF (`fSELF`) to the `-eboot` path. Output `eboot.bin` is placed
relative to the current directory unless an absolute path is passed. Only `eboot.bin` goes into the package;
the `.oelf` is not shipped.

`create-fself -h` output from the v0.5.4 release (Confirmed):

| Flag | Default | Meaning |
|---|---|---|
| `-in` | (required) | input ELF path |
| `-out` | derived from `-in` if omitted | output OELF path (kept when explicitly supplied; removed if auto-generated) |
| `-eboot` | - | output `eboot.bin` path (exclusive with `-lib`) |
| `-lib` | - | output PRX/library path (exclusive with `-eboot`) |
| `-paid` | `4035225266123964433` = `0x3800000000000011` | program authentication ID |
| `-sdkver` | `16777297` = `0x1000051` | SDK version integer written to process/module param |
| `-ptype` | empty -> `fake` (`SELF_PTYPE_FAKE = 0x1`) | `fake`, `npdrm_exec`, `npdrm_dynlib`, `system_exec`, `system_dynlib`, `host_kernel`, `secure_module`, `secure_kernel` |
| `-appversion` | `0` | application version |
| `-fwversion` | `0` | firmware version |
| `-authinfo` | empty | authentication info (optional hex signature block) |
| `-libname`, `-library-path` | empty | library build options |

`OO_PS4_TOOLCHAIN` must be set in the environment, otherwise the tool exits immediately with
`The 'OO_PS4_TOOLCHAIN' environment variable is not set...` (exit -1).

### 1.3 Create `sce_sys/param.sfo` (Confirmed)

Create the directory `sce_sys/` in the staging directory and run these commands from the staging root
(paths below use the v0.5.4 Windows names; Linux/macOS use `bin/linux/PkgTool.Core` or `bin/macos/PkgTool.Core`):

```powershell
$pkgtool = "$env:OO_PS4_TOOLCHAIN\bin\windows\PkgTool.Core.exe"
& $pkgtool sfo_new sce_sys/param.sfo
& $pkgtool sfo_setentry sce_sys/param.sfo APP_TYPE --type Integer --maxsize 4 --value 1
& $pkgtool sfo_setentry sce_sys/param.sfo APP_VER --type Utf8 --maxsize 8 --value '1.00'
& $pkgtool sfo_setentry sce_sys/param.sfo ATTRIBUTE --type Integer --maxsize 4 --value 0
& $pkgtool sfo_setentry sce_sys/param.sfo CATEGORY --type Utf8 --maxsize 4 --value 'gd'
& $pkgtool sfo_setentry sce_sys/param.sfo CONTENT_ID --type Utf8 --maxsize 48 --value 'IV0000-BREW00083_00-HELLOWORLD000000'
& $pkgtool sfo_setentry sce_sys/param.sfo DOWNLOAD_DATA_SIZE --type Integer --maxsize 4 --value 0
& $pkgtool sfo_setentry sce_sys/param.sfo SYSTEM_VER --type Integer --maxsize 4 --value 0
& $pkgtool sfo_setentry sce_sys/param.sfo TITLE --type Utf8 --maxsize 128 --value 'OpenOrbis Hello World Sample'
& $pkgtool sfo_setentry sce_sys/param.sfo TITLE_ID --type Utf8 --maxsize 12 --value 'BREW00083'
& $pkgtool sfo_setentry sce_sys/param.sfo VERSION --type Utf8 --maxsize 8 --value '1.00'
```

`PkgTool.Core` targets `netcoreapp3.0`. On hosts that only have newer .NET runtimes (this Windows host had
6, 8, 9, 10 and 11), without .NET Core 3.0 the executable prints
`You must install or update .NET to run this application... Framework: 'Microsoft.NETCore.App', version '3.0.0'`.
Setting `DOTNET_ROLL_FORWARD=Major` makes it run on the installed runtime; verified
`PkgTool.Core.exe version` output:

```text
PkgTool (c) 2020 Maxton
LibOrbisPkg version 0.2.231.0
PkgTool version 0.2.231.0
```

`param.sfo` is a little-endian SFO (`\x00PSF` header). The source file created above is 504 bytes.
At `pkg_build` time LibOrbisPkg injects two extra entries into the embedded SFO:
`PUBTOOLINFO` (for example `c_date=20261229,img0_l0_size=7,img0_l1_size=0,img0_sc_ksize=512,img0_pc_ksize=832`)
and `PUBTOOLVER` (`0x02890000`). The SFO extracted back from the built PKG was 1,076 bytes and therefore
does not hash-match the source SFO; its other entries were identical (verified with `sfo_listentries`).

### 1.4 Generate the GP4 project with `create-gp4` (Confirmed)

```powershell
& "$env:OO_PS4_TOOLCHAIN\bin\windows\create-gp4.exe" `
  -out pkg.gp4 --content-id=IV0000-BREW00083_00-HELLOWORLD000000 `
  --files "eboot.bin sce_sys/about/right.sprx sce_sys/param.sfo sce_sys/icon0.png sce_module/libSceFios2.prx sce_module/libc.prx"
```

All `orig_path` entries are resolved relative to the directory containing `pkg.gp4`
(`Path.GetDirectoryName(proj)` in `PkgTool/Program.cs`). The v0.5.4 XML contains:

- `<volume_type>pkg_ps4_app</volume_type>`, `<volume_id>PS4VOLUME</volume_id>`, current timestamp in `<volume_ts>`
- `<package content_id="..." passcode="00000000000000000000000000000000" storage_type="digital50" app_type="full" />`
- one chunk (`chunk_count="1"`), one scenario (`scenario id="0" type="sp" initial_chunk_count="1"`), scenario text `0`
- `<files img_no="0">` with `<file targ_path="..." orig_path="..." />` for each input file
- `<rootdir>` with directory entries inferred from the file list

**Release binary vs source note (Confirmed):** the v0.5.4 release `create-gp4.exe` only accepts
`-content-id`, `-files`, `-out`; `-path` is rejected (`flag provided but not defined: -path`, exit 2),
even though the `OpenOrbis/create-gp4` master source (`cmd/create-gp4/main.go`, commit `bf8e66e`) contains
a `-path` walker. The release binary also always emits fixed root directories in `<rootdir>`
(`sce_sys/about`, `sce_module`, `assets/audio`, `assets/fonts`, `assets/images`, `assets/misc`, `assets/videos`)
even when `--files` only names `a.txt b.txt` (verified with a probe run). Those fixed directories are harmless
for our layout, but `-path` must not be used with the released tool.

`--files` is split on plain spaces by `create-gp4` (`strings.Split(files, " ")` in source; the release behaves
likewise), so **file names and directory names must not contain spaces**. The helper script rejects paths with
spaces and XML-special characters.

### 1.5 Build the fake PKG with `PkgTool.Core pkg_build` (Confirmed)

```powershell
$env:DOTNET_ROLL_FORWARD = "Major"
New-Item -ItemType Directory -Force out | Out-Null   # must exist; see note below
& "$env:OO_PS4_TOOLCHAIN\bin\windows\PkgTool.Core.exe" pkg_build pkg.gp4 out
```

- Output is `<output_directory>/<CONTENT_ID>.pkg`. With `out` omitted/`.` and `CONTENT_ID=IV0000-BREW00083_00-HELLOWORLD000000`,
  the file is `IV0000-BREW00083_00-HELLOWORLD000000.pkg`.
- `pkg_build` validates the GP4 with `Gp4Validator` first. Fatal errors abort; warnings are printed and building continues.
- The output directory is **not created automatically**. Passing a non-existent directory crashes with an unhandled
  `System.IO.DirectoryNotFoundException` in `LibOrbisPkg.PKG.PkgBuilder.Write` (observed). Create it first.
- `pkg_build` reads source files relative to the GP4 directory, so the GP4 must sit in the staging root (or use
  matching relative paths); the output directory may be anywhere.

### 1.6 Validate and inspect the PKG (Confirmed)

```powershell
& $pkgtool pkg_validate 'IV0000-BREW00083_00-HELLOWORLD000000.pkg'
& $pkgtool pkg_listentries 'IV0000-BREW00083_00-HELLOWORLD000000.pkg'
& $pkgtool pkg_extract --verbose 'IV0000-BREW00083_00-HELLOWORLD000000.pkg' extracted
```

`pkg_validate` exit 0 and printed 28 `[OK]` lines (1 `Limit`, 25 `Hash`, 2 `Signature`):
`PKG Size @ 0x418`; digests for Content, Game, Header, Major Param, Param, ENTRY_KEYS, IMAGE_KEY,
GENERAL_DIGESTS, METAS, ENTRY_NAMES, LICENSE_DAT, LICENSE_INFO, PSRESERVED_DAT, PARAM_SFO,
PLAYGO_CHUNK_DAT, PLAYGO_CHUNK_SHA, PLAYGO_MANIFEST_XML, ICON0_PNG, PFS Signed, PFS Image, Body,
Digest Table, SC Entries Hash 1/2, PKG Header @ 0xFE0; `PKG Header Signature @ 0x1000`;
`Debug RIF Signature @ 0x3600`.

`pkg_listentries` showed 14 entries (entry table):

| Index | Entry | Stored where | Notes |
|---:|---|---|---|
| 0 | `DIGESTS` | PKG body | digest table |
| 1 | `ENTRY_KEYS` | PKG body | |
| 2 | `IMAGE_KEY` | PKG body | encrypted fake EKPFS |
| 3 | `GENERAL_DIGESTS` | PKG body | |
| 4 | `METAS` | PKG body | |
| 5 | `ENTRY_NAMES` | PKG body | |
| 6 | `LICENSE_DAT` | PKG body | generated by LibOrbisPkg |
| 7 | `LICENSE_INFO` | PKG body | generated by LibOrbisPkg |
| 8 | `PSRESERVED_DAT` | PKG body | 0x2000 zero bytes |
| 9 | `PARAM_SFO` | PKG entry | built from `sce_sys/param.sfo` + `PUBTOOLINFO`/`PUBTOOLVER` |
| 10 | `PLAYGO_CHUNK_DAT` | PKG body | GD packages |
| 11 | `PLAYGO_CHUNK_SHA` | PKG body | GD packages |
| 12 | `PLAYGO_MANIFEST_XML` | PKG body | GD packages |
| 13 | `ICON0_PNG` | PKG entry | byte-identical to `sce_sys/icon0.png` (hash checked) |

`pkg_extract` extracts the inner PFS content only: 5 files in the reference run
(`uroot/eboot.bin`, `uroot/sce_module/libc.prx`, `uroot/sce_module/libSceFios2.prx`,
`uroot/sce_sys/about/right.sprx`, auto-generated `uroot/sce_sys/keystone`). All four authored files matched
their staging SHA-256 after extraction. `param.sfo` and `icon0.png` are not in the inner PFS because
`PFSBuilder` excludes `sce_sys` files whose relative name is a known PKG entry name (`EntryNames.NameToId` in
LibOrbisPkg `Enums.cs`); they are retrieved with `pkg_extractentry <pkg> 9 out.sfo` and
`pkg_extractentry <pkg> 13 out.png` (the extracted icon matched SHA-256 `f05a2231...`).

---

## 2. Required artifact layout and assets

### 2.1 Staging directory tree

Observed output (`pkg_extract`) and OpenOrbis sample sources establish this layout:

```text
<staging>/
  eboot.bin                         # fSELF from create-fself; required to launch
  sce_sys/
    param.sfo                       # required; PKG entry PARAM_SFO (index 9)
    icon0.png                       # required by OpenOrbis docs; 512x512 24-bit RGB PNG; PKG entry ICON0_PNG
    about/
      right.sprx                    # legal notice PRX; present in all 17 OpenOrbis v0.5.4 samples
    keystone                        # NOT authored in staging; PkgTool creates this 96-byte file in the inner PFS
    pic0.png / pic1.png / snd0.at9 / trophy/trophyXX.trp   # optional recognized entries, unverified
  sce_module/
    libc.prx                        # OpenOrbis stub module (v0.5+ changelog); sample size 52,800
    libSceFios2.prx                 # OpenOrbis stub module; sample size 52,816
  assets/
    audio/ fonts/ images/ misc/ videos/   # arbitrary runtime assets included via GP4
```

Enforcement and provenance (Confirmed):

- `Gp4Validator` hard-fails only for missing `sce_sys/param.sfo` (and missing listed source files, duplicate
  target paths, content ID length != 36, passcode length != 32). `PkgBuilder` throws `Missing param.sfo!` if
  that file is absent. `eboot.bin` and `icon0.png` are documented requirements in OpenOrbis
  `docs/MD/Building Homebrew.md` but are not explicitly checked by those code paths; always include them.
- `sce_sys/about/right.sprx`: identical in all 17 samples (102,864 bytes, SHA-256
  `e3416f9c6152276b494982baf7b65ebcd8052274ffc42f95a776318022842b64`). Not hard-enforced by validator; ship it.
- `sce_module/libc.prx` (52,800 bytes, SHA-256 `39ad53672bb0b14895f8465eb1619478ab935f5afe5dbf69c15f02cfc0a75ce6`) and
  `sce_module/libSceFios2.prx` (52,816 bytes, SHA-256 `3f8236c5996cf8e9917b8d27706d9743f6603d89de3b9859eacbb9f466b19c01`):
  OpenOrbis CHANGELOG v0.5 says these stub/empty modules are provided and should be placed in `sce_module/`
  in the homebrew package (in conjunction with Mira/GoldHEN-type enablers). Copy them from the toolchain
  samples (e.g. `samples/hello_world/sce_module/`).
- `sce_sys/keystone`: never authored in staging; `pkg_extract` shows a 96-byte generated file in the inner PFS.
- Optional `sce_sys` names recognized by LibOrbisPkg `EntryNames` and promoted to PKG entries include
  `pic0.png`, `pic1.png`, `snd0.at9`, `icon0.dds`, `pic0.dds`, `pic1.dds`, `changeinfo/changeinfo.xml`,
  `icon0_00..30.png`, `icon0_00..30.dds`, `pic1_00..30.png`, `pic1_00..30.dds`, `keymap_rp/...`, and
  `trophy/trophy00..99.trp`. Only `icon0.png` was tested here; dimensions/format constraints of the optional
  entries are **Unverified** and they should be added only when a concrete UI/audio requirement exists.

### 2.2 Icon rules

OpenOrbis `Building Homebrew.md` states: `icon0` must be a **512x512 PNG without alpha transparency**,
24-bit PNG (not 32-bit). The upstream `samples/hello_world/sce_sys/icon0.png` measured here (Confirmed):
83,082 bytes, PNG signature `89 50 4e 47 0d 0a 1a 0a`, IHDR width=512, height=512, bit depth=8, color type=2
(truecolor RGB, no alpha), SHA-256 `f05a2231d10ac03296af14f1554788380e900a04242fa9215bb1cae2631dbf7d`.
Use `color type 2` / 8-bit RGB for the game icon. `pic0.png`, `pic1.png`, `snd0.at9` are optional
recognized entries and were not exercised.

**Wave-5 icon status (p94 audit, honest gap):** the published `ps4-fake-pkg-v2.0`
`icon0.png` is 38,221 B, SHA-256
`594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e`; it is
generated procedurally by `scripts/ps4/ci/make_ps4_icon.py` unless `--icon`
is supplied and is **not** final original-game branding. Supplying a real
512x512 24-bit RGB `icon0` derived from original art is an explicit PENDING
gap (tracked in the wave-5 gap reconciliation), not a claim of final
branding.

### 2.3 Staging layout for Drunken Goddess Reflux (proposed)

Runtime package metadata proposed for the port (change only via integrator decision; none of this is a store submission):

| Field | Proposed value | Constraint |
|---|---|---|
| `TITLE_ID` | `DGOD00001` | 4 letters + 5 digits; matches `CONTENT_ID[7:16]` |
| `CONTENT_ID` | `IV0000-DGOD00001_00-DRUNKENGODDESS00` | 36 chars, regex below |
| `TITLE` | `Drunken Goddess Reflux` | UTF-8, max 128 bytes |
| `VERSION` / `APP_VER` | `1.00` | max 8 bytes |
| `CATEGORY` | `gd` | starts with `g` for `pkg_ps4_app` |
| `APP_TYPE` | `1` | paid standalone full app |
| `ATTRIBUTE` | `0` | |
| `SYSTEM_VER` | `0` | sample value; min firmware check not yet set |
| `DOWNLOAD_DATA_SIZE` | `0` | |
| GP4 passcode | `00000000000000000000000000000000` | exactly 32 chars |

Package staging should be a build directory outside git (the repo `.gitignore` excludes images, audio, video,
fonts and `build/`, `dist/`, `out/`), for example `dist/ps4/stage/`:

```text
dist/ps4/stage/
  eboot.bin
  sce_sys/param.sfo
  sce_sys/icon0.png
  sce_sys/about/right.sprx
  sce_module/libc.prx
  sce_module/libSceFios2.prx
  assets/...
```

Assets are mounted read-only in the application sandbox. OpenOrbis documents the package root as `/App0/`
(so `assets/images/title.png` becomes `/App0/assets/images/title.png` in app code); exact casing/sandbox
behavior on GoldHEN is **Unverified** until tested on console. Every runtime file must be listed in the GP4
(`create-gp4 --files ...`), otherwise it is not in the package and file opens will fail. Do not ship original
UE5 `.pak/.ucas/.utoc` files or extracted proprietary media; stage only clean-room/redistributable runtime
assets produced by the port tasks.

---

## 3. Filename, Content ID and metadata rules

### 3.1 Rules enforced by the tools (Confirmed from `Gp4Validator.cs`)

- `CONTENT_ID` length must be **36** characters (fatal if not).
- Format regex: `^[A-Z]{2}[0-9]{4}-[A-Z]{4}[0-9]{5}_00-[A-Z0-9]{16}$` (warning if not matched).
  Example: `IV0000-BREW00083_00-HELLOWORLD000000` = `IV` + `0000` - `BREW` + `00083` `_00` - `HELLOWORLD000000` (16 chars).
  OpenOrbis docs recommend `IV0000-BREWXXXXX_00-YYYYYYYYYY000000` for homebrew (5 X digits, 10 Y + 6 digits = 16).
- `TITLE_ID` must match the start of `CONTENT_ID` after `XX0000-`:
  validator checks `sfoContentId.Substring(7).StartsWith(sfoTitleId)`. Samples use the 9-char
  `BREW00083` form; SFO field max size is 12 bytes. Mismatch is a warning.
- `CATEGORY` must start with `g` for `pkg_ps4_app` (warning otherwise).
- `passcode` in GP4 must be exactly 32 characters (fatal otherwise).
- Duplicate `targ_path` values are fatal; missing `orig_path` source files are fatal.
- Missing `sce_sys/param.sfo` is fatal.
- Output PKG filename is always `<CONTENT_ID>.pkg` (`PkgTool/Program.cs`).

### 3.2 SFO field summary (Confirmed via `sfo_listentries`)

| Entry | Type | Max size (bytes) | Reference value | Notes |
|---|---|---:|---|---|
| `APP_TYPE` | Integer | 4 | `1` | paid standalone full app |
| `APP_VER` | Utf8 | 8 | `1.00` | 5 bytes stored incl. NUL |
| `ATTRIBUTE` | Integer | 4 | `0` | |
| `CATEGORY` | Utf8 | 4 | `gd` | game digital |
| `CONTENT_ID` | Utf8 | 48 | `IV0000-BREW00083_00-HELLOWORLD000000` | 36 chars + NUL = 37 bytes stored |
| `DOWNLOAD_DATA_SIZE` | Integer | 4 | `0` | |
| `SYSTEM_VER` | Integer | 4 | `0` | |
| `TITLE` | Utf8 | 128 | `OpenOrbis Hello World Sample` | UTF-8 bytes, not characters |
| `TITLE_ID` | Utf8 | 12 | `BREW00083` | 9-char convention |
| `VERSION` | Utf8 | 8 | `1.00` | |

At build time `PkgBuilder` adds `PUBTOOLINFO` and `PUBTOOLVER` to the embedded SFO automatically; do not
author them in staging.

### 3.3 Path / naming rules for our assets

- Use POSIX `/` separators in the GP4 `--files` list; the tool converts Windows separators in source paths,
  but the GP4 `targ_path` is slash-delimited and matched literally inside the package.
- **No spaces** in any staged file or directory name that is passed through `create-gp4 --files` (it splits
  `--files` on spaces). Avoid `" & < >` as well (the GP4 XML is written without escaping).
- Keep paths ASCII, relative, and unique; do not include build leftovers (`pkg.gp4`, `*.pkg`, `.gitkeep`,
  `.DS_Store`, logs) in the staging tree. The helper skips dot-prefixed files and `pkg.gp4`/`*.pkg`.
- `create-gp4`'s output file (`pkg.gp4`) must be in the staging root for `PkgTool.Core pkg_build` to resolve
  `orig_path` values (unless an absolute layout is built by another tool).
- The package layout has one read-only image chunk (`chunk_count=1`); there is no multi-chunk/playgo
  patching from `create-gp4`.

---

## 4. Launching homebrew on a test PS4

### 4.1 Enabler stage: GoldHEN and exploits (Confirmed from releases/docs; console run Unverified)

GoldHEN is the homebrew enabler used for this path (debug settings, package installer hooks, remote package
install, `/data/pkg` support). Public release facts (checked 2026-12-29):

- Latest public GitHub release: **GoldHEN v2.4b18**, marked prerelease, published 2024-10-28.
  Asset `GoldHEN_v2.4b18.7z`: 258,065 bytes, SHA-256
  `d0c84c79f65df5afc79a00c578f33ab1aa70aeb9c205f1e789895dc7d4fca38d`.
- Archive contents (confirmed with 7-Zip): `goldhen.bin` (260,160 bytes, SHA-256
  `eb9fee5e9e3618c0a144a6fc6b8fc1ec7e89cf06483ad64ae7c1085efc9525a3`),
  `pppnw_stage2/stage2_v1.03.7z` (2,163 bytes, SHA-256
  `633b2d6618b223f8f0abce77ed6fd0b8ea43b8e0b73e1a62e44c0a928c56ab03`), plus `README.md`, `CHANGELOG.md`,
  `CHEATMENU.md`, `THANKS.md`.
- Supported firmware listed in the v2.4b18 release notes: **5.05, 6.71 / 6.72, 9.00, 9.60,
  10.00 / 10.01, 10.50, 10.70 / 10.71, 11.00**.
- The release notes state v2.4b18 supports both prior WebKit exploits and PPPwn, and for PPPwn it
  requires the custom stage2 from `SiSTR0/PPPwn` (`goldhen` branch, commit `4881793fb485db306b1edc3f9b6f6fa470d015b2`,
  2025-07-25, default branch `goldhen`). GoldHEN repo master HEAD is `3bb36e7a9fdc3f38147f7c59c6cbc464c9ca395c`
  (2026-02-10), ahead of the release tag; the repository notes source is currently private (only prebuilt
  payloads/docs are public). Do not expect newer public binaries in the repo than 2.4b18.
- Features relevant to testers (from GoldHEN README/v2.4b18 notes): Debug Settings, Remote Package Install,
  Internal pkg installation support (`/data/pkg`), FTP server on port 2121, BinLoader server on port 9090
  (experimental), Klog server on port 3232, plugins, cheat menu.

Exploit delivery paths:

1. **WebKit exploit** on an already supported firmware (5.05 / 6.72 / 9.00 etc.): run the firmware's
   WebKit exploit entry and load `goldhen.bin` as the enabler payload. Exact exploit hosting varies by
   firmware and is outside this repo; use the host console's existing offline exploit workflow.
2. **PPPwn** for firmware 7.00-11.00 (TheOfficialFloW/PPPwn, commit
   `fb4ab5ffa97e083775ccad3a95e2348fc6b53e1c`, 2024-06-16, lists 7.00-11.00 target firmwares): requires a
   Linux host with Ethernet + cable, PS4 set to PPPoE on a wired LAN, `stage1`/`stage2` built for the target
   firmware (`make -C stage1 FW=1100`, etc.), and simultaneous PS4 "Test Internet Connection" + host
   `pppwn.py` start (see pinned README). For GoldHEN the `stage2` must be the SiSTR0 custom stage2 (the
   archive's `pppnw_stage2/stage2_v1.03.7z`); the upstream proof-of-concept stage2 only prints `PPPwned`.
3. **Newer firmware (Open):** firmwares above 11.00 are outside GoldHEN 2.4b18's stated support. The
   GoldHEN org contains `henloader_lp` (commit `15f49b2e...`, 2026-02-21) describing Lapse (9.00-12.02) and
   Poops (9.00-13.00) based loaders with GoldHEN v2.4b18.7; that path was not investigated or tested here.
   Confirm the tester console firmware before choosing an exploit path.

### 4.2 Install and run the fake PKG (console step: Unverified)

Confirmed pieces from upstream docs: OpenOrbis `Building Homebrew.md` says a built PKG can be placed on a USB
drive and installed through the "Debug Menu" on a jailbroken PS4; GoldHEN lists Debug Settings, Remote Package
Install, and internal `/data/pkg` installation support as features. The exact menu clicks and remote-install
port for GoldHEN 2.4b18 are **not verified on hardware** here. Proposed tester procedure:

1. Confirm the console firmware is in the GoldHEN 2.4b18 supported list and load GoldHEN (section 4.1).
   Verify GoldHEN is active (for example its settings/FTP/Klog services are reachable).
2. Copy `<CONTENT_ID>.pkg` to a USB drive (FAT32/exFAT; MBR partition table is the usual homebrew
   recommendation for PS4 USB media) or place it for a supported install route:
   - GoldHEN Debug Settings -> Package Installer (OpenOrbis docs call this "Debug Menu"), or
   - GoldHEN Remote Package Install / internal `/data/pkg` feature (check the exact GoldHEN 2.4b18 UI and
     service port on the test console).
3. Install the package. `param.sfo` `TITLE` / `icon0.png` provide the home-screen entry; fake PKG signature is
   accepted only while the enabler patches install/launch checks.
4. Launch the title from the PS4 home screen. For debugging, GoldHEN's Klog server (port 3232) and FTP (2121)
   are listed in the README; check the app did not fail before `main()` and that `/App0/assets/...` opens.
5. Record for the test report: PS4 model, exact firmware, exploit + GoldHEN version/hash, install route,
   install result/error codes, launch result, and whether assets load.

### 4.3 Developer/direct ELF paths (context, not the release artifact)

These exist for payload development and should not be confused with the OpenOrbis `eboot.bin`/fake PKG path:

- GoldHEN BinLoader on TCP port 9090 accepts PS4 payload binaries (README flags it experimental); the
  loaded `goldhen.bin` itself is a payload, not an OpenOrbis application.
- `ps4-payload-dev/sdk` (commit `ec404898c2829712d9b774cbf5ee6ad5c388a949`, 2026-12-05) builds ELF payloads;
  `ps4-payload-dev/elfldr` (commit `7c06abbf6e645ba8522a63c61dca1976c2961c32`, 2026-12-09) and
  `ps-payload-dev/elfldr-nxg` (commit `31388293b7bc563af68be92df09308c808887bb8`, 2026-12-27) load payload
  ELFs over TCP after a kernel exploit + `bin_loader.lua`/remote_lua_loader (e.g. Lapse via port 9026; bins
  on port 9020/9021).
- Those loaders target payload ELFs (`ps4-payload-sdk`/`lib-ptrace`), not the fSELF application package
  produced by `create-fself`. Running an OpenOrbis `eboot.bin` directly via a payload loader is **not**
  a supported/documented route here; use the fake PKG path for the game.

---

## 5. Limitations, risks and open questions

- **No PS4 hardware verification yet.** The entire artifact build and host-side validation is confirmed; real
  install and launch of our package on GoldHEN is Unverified and is the main acceptance gate for testers.
- **Enabler required.** Unsigned fake PKGs cannot be installed or launched on stock firmware. GoldHEN 2.4b18
  is a prerelease from 2024-10-28 and supports up to 11.00; firmware >11.00 needs a different exploit/HEN
  route (Lapse/Poops/henloader_lp) which is Open and untested for our package.
- **Fake keys only.** LibOrbisPkg signs with its public fake keyset and zero passcode; this is for homebrew
  test consoles only. No Sony SDK, proprietary signing keys, or PSN submission is possible or attempted.
- **Single-chunk package / large assets.** `create-gp4` generates one chunk and one scenario; LibOrbisPkg
  encodes file entry data size in 32 bits (`PkgBuilder.cs` casts `file.Size` to `uint`), so keep each
  packaged file below 4 GiB and avoid assuming multi-chunk/playgo support. The reference package is only
  6.6 MB; memory/time behavior of PkgTool and the console for a large game package is Unverified.
- **Non-reproducible bytes by default.** `create-gp4` writes the current local time to `<volume_ts>`, and
  PkgBuilder writes the current UTC date into `PUBTOOLINFO` (`c_date=...`), so two builds on different
  timestamps/days are not byte-identical even with identical staging. Pin/record artifact hashes with the
  build date in reports.
- **`create-gp4` quirks:** release binary has no `-path`, splits `--files` on spaces, writes unescaped XML,
  and always emits fixed root dirs (`sce_sys/about`, `sce_module`, `assets/*`). Keep staging filenames
  simple ASCII with no spaces.
- **.NET runtime:** OpenOrbis v0.5.4 `PkgTool.Core` requires `netcoreapp3.0`; either install .NET Core 3.0
  or set `DOTNET_ROLL_FORWARD=Major` (works on .NET 8/9/10/11 here). The OpenOrbis GitHub README still lists
  the old .NET Core 3.0 runtime link. `pkg_build` does not create its output directory (create it first).
- **SFO validation is shallow:** `Gp4Validator` only checks CONTENT_ID/TITLE_ID/CATEGORY basics; it does not
  verify `icon0.png` dimensions/format, presence of `eboot.bin`, presence of `sce_module` stubs, or
  `right.sprx`. The helper script adds icon/eboot checks and warnings.
- **Original UE5 files never staged raw:** raw original `.pak/.ucas/.utoc`, `.exe`, the shipping executable
  and raw extracted media remain in `C:\dgps4-cache\original` and are never staged, committed or shipped.
  Wave-5 packages contain only the port's converted payloads (`.dgpack` packs, loose MP4 movies converted from
  the original videos, derived manifests) and the compiled runtime/shaders; historical wave-4 packages
  contained prototype assets. `.gitignore` excludes binary media extensions, so keep staging in an untracked
  build directory.
- **Icon asset ownership:** `sce_sys/icon0.png` must be a real 512x512 24-bit RGB PNG without alpha; the
  upstream sample icon is fine as a temporary smoke-test placeholder only, not as final branding. PKG v2.0's
  icon is procedurally generated (`38,221 B`, sha256 `594aa72c...`) and is an explicit PENDING gap until a
  real 512x512 RGB icon derived from original art is supplied; never claim final branding for the procedural
  icon.
- **Open questions for testers/integrators:**
  1. What exact PS4 model/firmware can testers provide, and is it within GoldHEN 2.4b18 support (<=11.00)?
  2. Which install route works on that console (Debug Settings Package Installer from USB vs Remote Package
     Install vs `/data/pkg`) and what are the exact GoldHEN menu steps/ports?
  3. Does the fake PKG install and launch with `TITLE_ID=DGOD00001` / `CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00`
     (or the integrator-approved metadata)?
  4. Is `/App0/` (exact case) the correct runtime prefix for assets, and do open/read calls work under
     GoldHEN for our runtime libraries?
  5. Does the wave-5 GNM runtime fit PS4 memory/GPU limits with the real converted UE5-derived asset set
     (2,681 entries / 2,563,189,791 B payload in bundle v2)? Large-package runtime performance remains
     unverified on console (p34 software-rasterizer parity only; console metrics PENDING; coordinate with
     `p31`/`p34`/`p95`).

---

## 6. Pinned resources and versions used for verification

All public sources cloned to `C:\dgps4-cache\third_party` (never committed); release archives pinned by SHA-256.

| Resource | Version / ref | Commit or hash | Notes |
|---|---|---|---|
| OpenOrbis-PS4-Toolchain | tag `v0.5.4` (release 2026-01-04) | `b458dfd9d2f5c40aa249b127c9b9b4488afdc686` | `toolchain-llvm-18.tar.gz`, 158,688,666 bytes, SHA-256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`; master HEAD `0a1aaf9dd4a92695538bdeb09fb056d06dd11725` (2026-02-27, only 1 header line ahead) |
| OpenOrbis-PS4-Toolchain | tag `v0.5.3` (release 2025-02-17) | `6929bafac0b565692ed61e66032a79185ee9cf65` | checked `toolchain-llvm-18.2.zip`, 158,409,243 bytes, SHA-256 `5006bb8629a40093b712fac971456fa4d5ad3fafaadb16d11c10b8a93b8b496f`; embeds same PkgTool 0.2.231.0 |
| create-fself | OpenOrbis master | `f2da6229684ce320f673c06fceac9c218f621788` (2025-04-27) | fSELF/OELF flags and code checked; release exe built in v0.5.4 |
| create-gp4 | OpenOrbis master | `bf8e66e9e9bdd92e41e1697893bc8098a151fa24` (2022-01-18) | source has `-path`; release binary does not (see section 1.4) |
| LibOrbisPkg (upstream, maxton) | master | `643477263b2644e0803e0f58b8726ea4e3f3b7d4` (2020-07-26) | originally LGPLv3 project by Maxton |
| LibOrbisPkg (OpenOrbis fork) | master | `92a4e7f8e5914cb06b52ba3ae6b0675da438a051` (2026-08-22) | `TargetFramework net8.0`; source for validator/builder/EntryNames checked; release tools embed 0.2.231.0 |
| GoldHEN | release `2.4b18` (prerelease, 2024-10-28) | release tag; master HEAD `3bb36e7a9fdc3f38147f7c59c6cbc464c9ca395c` (2026-02-10); beta `f2cd6f8ec51b6291ef961dc6aa721c96556dbeb4` | `GoldHEN_v2.4b18.7z` 258,065 bytes SHA-256 `d0c84c79f65df5afc79a00c578f33ab1aa70aeb9c205f1e789895dc7d4fca38d`; `goldhen.bin` 260,160 bytes SHA-256 `eb9fee5e...`; `pppnw_stage2/stage2_v1.03.7z` 2,163 bytes SHA-256 `633b2d66...` |
| PPPwn (TheOfficialFloW) | master | `fb4ab5ffa97e083775ccad3a95e2348fc6b53e1c` (2024-06-16) | upstream PoC, supports FW 7.00-11.00; stage2 only prints `PPPwned` |
| PPPwn (SiSTR0, GoldHEN) | branch `goldhen` | `4881793fb485db306b1edc3f9b6f6fa470d015b2` (2025-07-25) | custom GoldHEN stage2 referenced by release notes; default branch is `goldhen` |
| henloader_lp (GoldHEN org) | main | `15f49b2e18b3f233dcbc9744b8aa527d54e1fb5d` (2026-02-21) | Lapse/Poops loader notes; not tested |
| ps4-payload-dev/sdk | master | `ec404898c2829712d9b774cbf5ee6ad5c388a949` (2026-12-05) | payload SDK (alternative ELF loader path) |
| ps4-payload-dev/elfldr | master | `7c06abbf6e645ba8522a63c61dca1976c2961c32` (2026-12-09) | payload ELF loader over TCP |
| ps-payload-dev/elfldr-nxg | main | `31388293b7bc563af68be92df09308c808887bb8` (2026-12-27) | unified PS4/PS5 payload loader; ports 9020/9021 docs |
| remote_lua_loader (shahrilnet) | main | `7c2840e47506f258fc815533d5f7ed7c842cbc3c` (2026-06-20) | Lapse + `bin_loader.lua` dev flow (port 9026/9020/9021) |

Key URLs:

- https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain (release: https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain/releases/tag/v0.5.4)
- https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain/blob/v0.5.4/docs/MD/Building%20Homebrew.md
- https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain/blob/v0.5.4/samples/hello_world/Makefile
- https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain/blob/v0.5.4/samples/hello_world/hello_world/build.bat
- https://github.com/OpenOrbis/create-fself and https://github.com/OpenOrbis/create-gp4
- https://github.com/maxton/LibOrbisPkg and https://github.com/OpenOrbis/LibOrbisPkg
- https://github.com/GoldHEN/GoldHEN/releases/tag/2.4b18 and https://github.com/GoldHEN/GoldHEN
- https://github.com/TheOfficialFloW/PPPwn and https://github.com/SiSTR0/PPPwn
- https://github.com/GoldHEN/henloader_lp
- https://github.com/ps4-payload-dev/sdk, https://github.com/ps4-payload-dev/elfldr, https://github.com/ps-payload-dev/elfldr-nxg, https://github.com/shahrilnet/remote_lua_loader

---

## 7. Helper script (`scripts/ps4/build_pkg.py`)

A small stdlib-only Python 3 wrapper in `repo/scripts/ps4/build_pkg.py` removes manual quoting errors and
encodes the verified rules above. It does not compile/link and does not ship assets; it packages a prepared
staging directory:

```powershell
# Optional: generate sce_sys/param.sfo when staging does not already have one
python scripts/ps4/build_pkg.py sfo --staging dist/ps4/stage `
  --title-id DGOD00001 --content-id IV0000-DGOD00001_00-DRUNKENGODDESS00 `
  --title "Drunken Goddess Reflux" --version 1.00 --force

# Validate staging files, write pkg.gp4, build fake PKG, run pkg_validate
python scripts/ps4/build_pkg.py package --staging dist/ps4/stage --out dist/ps4/out `
  --title-id DGOD00001 --content-id IV0000-DGOD00001_00-DRUNKENGODDESS00 `
  --title "Drunken Goddess Reflux" --version 1.00
```

Defaults: `TITLE_ID=DGOD00001`, `CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00`,
`TITLE=Drunken Goddess Reflux`, `VERSION=1.00` (the proposed metadata table above). Toolchain is discovered
from `--toolchain` or `$OO_PS4_TOOLCHAIN` (Windows `bin/windows/*.exe`, Linux `bin/linux`, macOS
`bin/macos`). The script sets `DOTNET_ROLL_FORWARD=Major` if unset, creates the output directory, checks that
`eboot.bin` and a conforming 512x512 24-bit RGB `sce_sys/icon0.png` exist, warns if `right.sprx` or the
`sce_module` stubs are missing, skips dotfiles and generated GP4/PKG files, rejects whitespace/XML-special
paths, and runs `PkgTool.Core pkg_validate` on the result unless `--skip-validate` is passed.

---

## 8. Full package pipeline (app + x12 asset bundle → GP4/PKG/fSELF)

Task `s14` adds the end-to-end packaging path that combines the runtime app binary with the converted
`x12` asset bundle into one fake PKG and verifies every layer with hashes.

### 8.1 Components and CI job

| Path | Role |
| --- | --- |
| `scripts/ps4/ci/build-ps4-full-package.sh` | Entry point: builds/accepts the app ELF, runs `create-fself` (unless a prebuilt `PS4_EBOOT` is given or dry-run), invokes `package_full.py`, writes `build-info.txt` + `SHA256SUMS.txt`. |
| `scripts/ps4/package_full.py` | Validation + staging + packaging + extraction verifier. Supports `--mode fixture\|full`, `--dry-run`, metadata, reference dir, hardlink control, `--keep-extract`. Emits `package-report.json` (`dg.ps4-package-report/1`). |
| `scripts/ps4/ci/make_fixture_bundle.py` | Builds the tiny synthetic `x12`-format bundle (committed fixtures via `tools/assets/build_game_bundle.py`) for fixture mode. Not shippable game data. |
| `scripts/ps4/build_pkg.py` | Unchanged `c04` staging→SFO→`create-gp4`→`pkg_build`→`pkg_validate` helper reused by `package_full.py`. |
| `.github/workflows/build-ps4.yml` job `ps4-full-package` | `ubuntu-latest`, timeout 45 min, pinned actions; restores/verifies OpenOrbis v0.5.4, installs clang-18/lld-18/binutils/ninja-build + PkgTool.Core libssl1.1 compat, runs `build-ps4-full-package.sh` (fixture mode by default), uploads `ps4-full-package-<run_id>-<run_attempt>` from `$PS4_OUT_DIR`, publishes build info/checksums/PKG log tail to the job summary. |

`workflow_dispatch` inputs for the job: `package_mode` (`fixture` default or `full`), `bundle_dir` (required
for `full`, path to a validated `x12` bundle directory with payloads), `dry_run` (validate/plan only), plus
the shared `upload_artifacts`.

### 8.2 Modes

| Mode | Input | What it does |
| --- | --- | --- |
| `fixture` (default) | App target `drunken_goddess` built with `cmake/toolchains/ps4.cmake` (or `PS4_ELF` / `PS4_EBOOT`), synthetic bundle auto-generated into scratch. | Full validation → staging → GP4 → PKG → `pkg_validate` → `pkg_extract` hash comparison → checksums. Used by CI while the final `s12` ELF and the real ~2.5 GiB bundle payloads are unavailable on `main`. |
| `full` | `PS4_BUNDLE_DIR=<x12 bundle dir>` + app target/ELF/eboot. | Same code path, but validates the real bundle: `validate_asset_manifest.py --verify-payloads`, explicit loose payload SHA-256 checks, `bundle_lock.json` packs/loose/totals consistency, 2.5 GiB budget, and by default exact match against the pinned `analysis/bundle` reference hashes/counts (`--reference-dir` is verified against those pins). `PS4_ALLOW_NONREFERENCE_BUNDLE=1` accepts another valid bundle (used for smoke-testing with the fixture bundle). |
| dry-run | `PS4_PACKAGE_DRY_RUN=1` (or `package_full.py --dry-run`) with either mode. | Builds/validates app inputs and bundle (schema/payloads/budget/reference), verifies every planned bundle asset source exists and matches its recorded size, and writes `package-report.json` with the planned asset records and app input state (`fself=would-run-create-fself` when only the ELF is supplied); creates no staging tree, PKG, GP4 or extraction. |

Fixture mode is a packaging/validation harness only: the synthetic bundle has 9 packs, 18 entries (17 packed
+ 1 loose `video/intro.mp4`), total 17,997 bytes and manifest SHA-256
`0d811c69aea707ebce8568f771b600eef8ad0fc1ae6f1b67500663cbec3725ca` (`build_id=ps4-fixture-bundle-v1`).
The committed `x12` reference bundle metadata (`analysis/bundle`) describes 10 packs (2,424,889,454 bytes),
85 loose videos (118,386,369 bytes), 2,633 entries, total 2,543,275,823 bytes, budget headroom 141,078,737 bytes;
its payloads remain uncommitted.

### 8.3 Package layout and validation checks

Staging tree (`work-dir/stage`, removed or kept only in scratch; `--keep-extract` keeps `extract/`):

| Staged path | Source | Fixture bytes | PKG location |
| --- | --- | ---: | --- |
| `eboot.bin` | CMake ELF → `create-fself` fSELF, or supplied `PS4_EBOOT` | 1,432,752 | inner PFS (`uroot/eboot.bin`) |
| `sce_sys/about/right.sprx` | OpenOrbis `samples/hello_world/sce_sys/about/right.sprx` | 102,864 | inner PFS |
| `sce_module/libc.prx` | OpenOrbis sample stub | 52,800 | inner PFS |
| `sce_module/libSceFios2.prx` | OpenOrbis sample stub | 52,816 | inner PFS |
| `sce_sys/param.sfo` | generated by `build_pkg.py` | 504 | PKG header (`PARAM_SFO`) |
| `sce_sys/icon0.png` | clean-room `scripts/ps4/ci/make_ps4_icon.py` (or `--icon`) | 38,221 | PKG header (`ICON0_PNG`) |
| `assets/manifest.json` | bundle manifest | 8,269 | inner PFS |
| `assets/packs/*.dgpack` | every manifest pack (hardlinked, else copied) | 16,494 total | inner PFS |
| `assets/video/*.mp4` | every loose manifest entry | 1,503 total | inner PFS |

Fixture staging: 17 files / 1,706,223 bytes (11 asset files = 26,266 bytes, 11 hardlinks, 0 copies). Full mode
would stage 1 manifest + 10 packs + 85 loose videos + eboot + 3 modules = 100 inner-PFS files plus the two PKG
header entries (expected from `analysis/bundle/manifest.json`; not executed here because payloads/s12 are absent).

Checks enforced for a real (non-dry-run) build:

1. **Bundle:** manifest schema `dg.asset-manifest/1`, `asset_root=/app0/assets`; `validate_asset_manifest.py
   --root ... --verify-payloads` (schema/semantics, pack size+SHA-256, entry bounds, zlib inflate, payload
   SHA-256); explicit SHA-256 + size verification of every loose payload; `bundle_lock.json` build_id/complete/
   gaps/manifest/index/SHA256SUMS/totals/packs/loose consistency; budget ≤ 2,684,354,560 bytes; in `full` mode
   exact SHA-256/count match against the pinned `x12` reference metadata (`analysis/bundle`).
2. **App:** ELF magic `7f454c46`, `readelf -h` reports `ELF64`, `X86-64`, `DYN`; `create-fself` output OELF magic
   `7f454c46` with `readoelf` reporting `SCE Executable` + `EM_X86_64`; fSELF eboot magic `4f153d1d`.
3. **SFO:** `CONTENT_ID`, `TITLE_ID`, `TITLE`, `VERSION`, `APP_VER`, `CATEGORY` equal the requested metadata.
4. **PKG:** magic `7f434e54`; `PkgTool.Core pkg_validate` reports exactly 28 `[OK]` (1 `Limit`, 25 `Hash`,
   2 `Signature`) and 0 `[FAIL]`; `pkg_listentries` reports ≥14 entries including `PARAM_SFO` and `ICON0_PNG`.
5. **Extraction:** `PkgTool.Core pkg_extract --verbose` extracts into scratch; every staged inner-PFS file
   (eboot, 3 sample files, all `assets/**`) must exist under `uroot/` with identical size and SHA-256, and no
   unexpected or missing files may appear under `uroot/assets/`.
6. **Artifacts/checksums:** `package-report.json`, `full-package.pkg-build.txt`, `pkg-listentries.txt`,
   `pkg-extract.log`, `pkg.gp4`, the PKG, ELF/OELF/eboot, build/fixture/icon/manifest logs, `build-info.txt`
   (mode, metadata, hashes/sizes, validation counts) and `SHA256SUMS.txt` (SHA-256 of every top-level file in
   `PS4_OUT_DIR` except itself, `*name` binary markers).

### 8.4 Commands

```bash
# CI-equivalent Linux fixture build (after install-openorbis-ci.sh + clang-18/lld-18 + compat libssl1.1)
export OO_PS4_TOOLCHAIN=/opt/pacbrew/ps4/openorbis
export PS4_OUT_DIR="$PWD/artifacts"
export PS4_COMPAT_LIBDIR=/opt/pacbrew/ps4/libssl1.1/usr/lib/x86_64-linux-gnu
PS4_PACKAGE_MODE=fixture bash scripts/ps4/ci/build-ps4-full-package.sh

# Full mode with a real x12 bundle directory (payloads required; reference hashes enforced)
PS4_PACKAGE_MODE=full PS4_BUNDLE_DIR=/path/to/x12-bundle \
  bash scripts/ps4/ci/build-ps4-full-package.sh

# Full mode smoke test against the synthetic fixture bundle, or plan-only dry-run
PS4_PACKAGE_MODE=full PS4_ALLOW_NONREFERENCE_BUNDLE=1 PS4_BUNDLE_DIR=build/assets/fixture-bundle \
  PS4_ELF=build/ps4/drunken_goddess.elf PS4_EBOOT=build/ps4/drunken_goddess.eboot.bin \
  bash scripts/ps4/ci/build-ps4-full-package.sh
PS4_PACKAGE_DRY_RUN=1 PS4_PACKAGE_MODE=fixture bash scripts/ps4/ci/build-ps4-full-package.sh
```

Windows Git Bash (verified for this task; OpenOrbis `bin/windows/*.exe` is auto-detected via `uname` and
`cygpath -m` converts paths for native tools):

```bash
export OO_PS4_TOOLCHAIN="C:/Users/<user>/openorbis/extract/OpenOrbis/PS4Toolchain"
export PS4_OUT_DIR="C:/Users/<user>/s14_out"
export PS4_BUILD_ROOT="C:/Users/<user>/s14_build"
PS4_JOBS=4 PS4_PACKAGE_MODE=fixture bash scripts/ps4/ci/build-ps4-full-package.sh
```

Direct Python entry points:

```bash
python scripts/ps4/ci/make_fixture_bundle.py --out build/assets/fixture-bundle --json
python scripts/ps4/package_full.py --mode fixture --out dist/ps4-full \
  --toolchain "$OO_PS4_TOOLCHAIN" --work-dir dist/ps4-full/work
python scripts/ps4/package_full.py --mode full --bundle-dir /path/to/x12-bundle \
  --elf build/ps4/drunken_goddess.elf --eboot build/ps4/drunken_goddess.eboot.bin \
  --out dist/ps4-full --toolchain "$OO_PS4_TOOLCHAIN"
```

Environment knobs: `PS4_TITLE_ID`, `PS4_CONTENT_ID`, `PS4_TITLE`, `PS4_VERSION`, `PS4_CMAKE_TARGET`,
`PS4_RENDER_PS4_GNM` (default `OFF`), `PS4_CLANG/PS4_CXX/PS4_LD/PS4_AR/PS4_RANLIB`, `PS4_READELF`,
`PS4_CMAKE_GENERATOR`, `PS4_PACKAGE_KEEP_EXTRACT=1`, `PS4_PACKAGE_NO_HARDLINK=1`, `PS4_REFERENCE_DIR`,
`PS4_ALLOW_NONREFERENCE_BUNDLE=1`, `PS4_ELF`, `PS4_EBOOT`, `PS4_JOBS`.

### 8.5 Recorded verification run (2026-12-29, Windows Git Bash, OpenOrbis v0.5.4)

> The detailed run below was recorded on base `origin/main` `c4f5026`. Before delivery the branch
> was fast-forwarded to `dde2147` (s13/r26 merges) and the fixture chain was re-run successfully:
> ELF 2,039,736 bytes SHA-256 `e9db78a2da5a294252145be773b7765a55845aecd3858f26bfe12240b3e2fc39`,
> PKG 6,619,136 bytes SHA-256 `3591c0202055cab3bc5c28bbb1708b4fec79712f30cc19ddc36d467916a292f4`,
> `pkg.gp4` `97f295d9f65eae3af88d961dffa17c5254e26c658be163b487d7ba496f4edf04`, staging
> 17 files / 1,707,007 bytes, 28 `pkg_validate` `[OK]` / 0 `[FAIL]`, 15/15 extract matched,
> `app_fself=created-from-elf`.

Toolchain archive `toolchain-llvm-18.tar.gz` (158,688,666 bytes) verified SHA-256
`3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`; host compiler clang/LLD 20.1.8, CMake 3.31.6,
Ninja, Python 3.12.10. Output dir `s14_final_fixture`:

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 6,619,136 | `0fb00ac559bba03cf434465501e6e1054f8de44544dccdca4862e1edd742123b` |
| `drunken_goddess.elf` | 2,032,784 | `3b141adbb7607475c554429ae590a0344ae5cae02dabbb50cfe36d57910116e1` |
| `drunken_goddess.eboot.bin` | 1,432,752 | `351578fd9db88b684d06037c32a99e2b106115922d1a382abd8238764f4de1dc` |
| `drunken_goddess.oelf` | 2,116,192 | `8ad692da97d389494268db66218ae74986c383bb9e9ea7a1624922ca9bab6e3a` |
| `pkg.gp4` | 2,392 | `648a96830ee74c5391eac4461ce9499d943d4606ca14164eaf5b4f09dd0f68b9` |
| `SHA256SUMS.txt` | 1,656 | `79001643c3a44ccc53b334d4c0f16b75fcae569855c611532daf6c9aa917d363` |

Fixture run: exit 0, `status=ok`, `pkg_validate` 28 `[OK]` (`{'Hash': 25, 'Limit': 1, 'Signature': 2}`), 0 `[FAIL]`,
`pkg_listentries` 14 entries (`PARAM_SFO`, `ICON0_PNG` present), `pkg_extract` 15/15 staged inner-PFS files matched
by size + SHA-256 (extraction tree removed), PKG magic `7f434e54`, SFO fields
`CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00`, `TITLE_ID=DGOD00001`, `TITLE=Drunken Goddess Reflux`,
`VERSION=APP_VER=1.00`, `CATEGORY=gd`; `fself=created-from-elf`.

Additional runs:

- Dry-run fixture (`PS4_PACKAGE_DRY_RUN=1`): exit 0, `status=dry-run-ok`; only ELF/readelf, fixture bundle
  logs, `manifest-validator.log`, `package-full.log`, `package-report.json`, `build-info.txt`, `SHA256SUMS.txt`
  were written; no staging/PKG/GP4/extraction.
- Full mode with the synthetic fixture bundle and `PS4_ALLOW_NONREFERENCE_BUNDLE=1`: exit 0, `status=ok`,
  `reference_verified=false`, `allow_nonreference=true`, 28 `[OK]` / 0 `[FAIL]`, 15/15 extract files matched,
  PKG 6,619,136 bytes SHA-256 `f180033148ea22f3172fb6092116a322908eb843067ef2b9dc469dc06d2a4924`,
  `pkg.gp4` SHA-256 `cd13170904bef65c1dd510d4bf566972da131e5ada4e675df919376ece6e264b`.
- Full mode reference enforcement negative test (same fixture bundle, `PS4_ALLOW_NONREFERENCE_BUNDLE=0`):
  exit 1 with `bundle does not match the committed x12 reference metadata (analysis/bundle)` listing manifest
  `0d811c...` vs `2e4720...`, lock `a4e2ce...` vs `21a572...`, index `bfa802...` vs `7a8e88...`, SHA256SUMS
  `10d3d1...` vs `25e61b...`, total 17,997 vs 2,543,275,823, packs 9 vs 10, entries 18 vs 2633, loose 1 vs 85;
  no PKG was produced (only diagnostic logs/build-info/SHA256SUMS).

### 8.6 Reproducibility notes and remaining full-mode blockers

- The fixture manifest is deterministic (`0d811c69...` across runs; `build_game_bundle.py` verification reports
  `determinism=true` with `--check-determinism`). `bundle_lock.json` fragment hashes still differ per fixture run
  because the ephemeral fixture `source_root` temp path is embedded in the generated fragment JSON; manifest,
  packs, videos, `sha256_index.json` and `SHA256SUMS` are unchanged.
- `create-fself` OELF/eboot bytes are deterministic for identical input ELF path + contents, but change when the
  input ELF path differs even with identical content (observed with a copied ELF). `create-gp4`/PkgTool also
  embed the current local/UTC timestamps (`volume_ts`, `PUBTOOLINFO c_date`), so the PKG, `pkg.gp4`, logs and
  `SHA256SUMS.txt` are **not** byte-reproducible across builds/days; always record the timestamp and hash together.
- Not yet executed: real `x12` payload bundle + final `s12` app ELF packaging (payloads ~2.5 GiB and `C:\dgps4-cache`
  are absent on this agent; `s12` was still in progress). The Linux `ps4-full-package` CI job was added and
  statically validated (`scripts/ps4/ci/validate-workflow.py`: 0 errors) but has not run on GitHub Actions from
  this Windows agent. Next full-path command once the bundle directory and ELF exist:
  `PS4_PACKAGE_MODE=full PS4_BUNDLE_DIR=<x12-bundle> bash scripts/ps4/ci/build-ps4-full-package.sh`
  (expected inner-PFS count 100 files, 2,633 manifest entries, 10 packs, 85 loose files; default metadata
  `DGOD00001` / `IV0000-DGOD00001_00-DRUNKENGODDESS00`).

---

## 9. Wave-5 packaging tooling: bundle-v2 reference, extra staging and split release (`p66`)

Status: implemented and host-verified with a synthetic fixture and with local real v1 bundle payloads
(2026-12-30, agent-31, task `p66`). **No real bundle-v2 / wave-5 runtime PKG release is produced or claimed
here** - rebuilding the real bundle from the wave-5 tree and packaging the final runtime ELF is task `p30`
(depends on `p28`/`p29`, bundle v2 planning `p84`). This section defines the exact pipeline `p30` runs.

### 9.1 Extra staged files (GNM shaders, prepared movies, movies)

`scripts/ps4/package_full.py` stages the x12 bundle under `<staging>/assets/`. Wave-5 packages additionally
need compiled GNM `.sb` shaders and prepared-video files that are not part of the x12 bundle manifest:

| Option | Staged at | Rules |
| --- | --- | --- |
| `--shader-dir HOST_DIR` | `assets/shaders/<name>` | top-level non-hidden non-empty `*.sb` files only; at least one required |
| `--prepared-movies-manifest HOST` | `assets/prepared_movies_manifest.json` | single non-empty file, shorthand for `--extra-file` |
| `--extra-file HOST STAGE_REL` | `STAGE_REL` | repeatable; `STAGE_REL` must start with `assets/` or `movies/`, no `..`/empty segments, `[A-Za-z0-9._/-]+`, no collision with app files, bundle entries or another extra |

Extras are checksummed before staging, collision-checked against bundle asset paths (`assets/<rel>`), staged
by hardlink/copy with size + SHA-256 verification, included in the `pkg_extract` comparison (every inner-PFS
staged file, including extras, must extract and match 100%), and recorded in `package-report.json`:

- top level: `extra_asset_file_count`, `extra_asset_total_bytes`;
- `staging.extra_asset_file_count`, `staging.extra_asset_total_bytes`, `staging.extras[]` entries with
  `path`, `kind` (`shader` or `extra`), `bytes`, `sha256` (host source paths are not written to the report).

### 9.2 Versioned bundle-v2 reference (`scripts/ps4/bundle_reference.py`)

The legacy full-mode reference `analysis/bundle/` has no `reference.json`; `package_full.py` therefore
keeps its pinned x12 v1 hashes (`manifest.json 2e4720f6...`, `bundle_lock.json 21a572d8...`,
`sha256_index.json 7a8e888e...`, `SHA256SUMS 25e61b00...`, 10 packs, 2633 entries, 85 loose,
2,543,275,823 bytes; `reference_kind="pinned-x12-v1"`). Hand-editing those constants for bundle v2 is not
supported. Instead:

```bash
# 1. Fully validate the candidate bundle and write versioned reference metadata (small text files).
python scripts/ps4/bundle_reference.py create \
  --bundle-dir build/assets/bundle_uniform720 \
  --out analysis/bundle_v2 \
  --label bundle-uniform720-v2 \
  --generated-utc 2026-01-01T00:00:00Z

# 2. Re-verify the reference directory on its own.
python scripts/ps4/bundle_reference.py verify --reference-dir analysis/bundle_v2

# 3. Package with that reference (no pinned-constant edit).
python scripts/ps4/package_full.py --mode full \
  --bundle-dir build/assets/bundle_uniform720 \
  --reference-dir analysis/bundle_v2 \
  --elf out/drunken_goddess.elf --out out \
  --shader-dir build/assets/shaders \
  --prepared-movies-manifest build/assets/prepared_movies_manifest.json
```

`bundle_reference.py create` runs the exact same full validation as `package_full.py` (manifest validator
`--verify-payloads`, lock/index/SHA256SUMS consistency, 2.5 GiB budget, every loose payload SHA-256), copies
`manifest.json`, `bundle_lock.json`, `sha256_index.json` and `SHA256SUMS` into `--out`, and writes
`reference.json` (`schema=dg.ps4-bundle-reference/1`, `label`, `build_id`, per-file `bytes`/`sha256`,
`counts`, `totals`, `reference_file_sha256`, `validator_line`). The reference contains metadata only, never
payloads, so it is safe to commit as derived evidence.

`package_full.py --reference-dir DIR` behaviour:

- `DIR/reference.json` present -> schema `dg.ps4-bundle-reference/1`; the reference directory is self-verified
  (sizes/SHA-256 of the four metadata files) and the candidate bundle must match `build_id`, all four
  metadata SHA-256 hashes, counts (`packs`, `entries`, `loose_entries`) and totals
  (`pack_bytes`, `loose_bytes`, `total_bytes`). Report records `reference_kind="versioned-reference-json"`,
  `reference_label`, `reference_meta` (`schema`, `label`, `reference_file`, `reference_file_sha256`) and
  `reference_verified=true`.
- `DIR/reference.json` absent -> legacy pinned v1 path (`reference_kind="pinned-x12-v1"`); the four
  metadata files in `DIR` must still match the pinned hashes. `analysis/bundle/` stays on this path.
- Mismatch fails packaging (no PKG) unless `--allow-nonreference-bundle` is given; the error lists each
  mismatching field. `--allow-nonreference-bundle` is only for dry-runs/tests with a different valid bundle.

### 9.3 `reproduce.sh` generator (`scripts/ps4/ci/write_reproduce.py`)

The wrapper calls `write_reproduce.py` after packaging and before `build-info.txt`/split-release. The
generated `reproduce.sh` records mode/dry-run, metadata, repo commit, toolchain path/version/SHA-256,
Python, reference dir, `PS4_BUNDLE_DIR`, shader dir, prepared-movies manifest, `PS4_EXTRA_FILES` mappings,
split-release settings and observed provenance from `package-report.json` (status, bundle build_id/manifest
SHA-256, counts/totals, reference verified/kind/label, PKG bytes/SHA-256, eboot, extra counts). Inputs use
overridable `${VAR:-default}` expansion so a replay can redirect `PS4_OUT_DIR`/`PS4_BUILD_ROOT`; the
fixture replay is directly runnable, while full replay requires `PS4_BUNDLE_DIR` to point at the validated
bundle payloads and defaults `PS4_REFERENCE_DIR` to the committed reference dir. Because `create-gp4`/
PkgTool embed timestamps, replay reproduces the deterministic checks (bundle metadata hashes, counts/totals,
`pkg_validate` 28/28, extract 100%, split verify) but not byte-identical PKG bytes; the script records the
observed original hash and invokes `release_split.py verify` when split output exists.

### 9.4 Split-release harness (`scripts/ps4/release_split.py`)

GitHub release assets must stay strictly `< 2 GiB` (`2,147,483,648` bytes), while a full PKG with the real
bundle is larger. `release_split.py` is stdlib-only and has three subcommands:

```bash
# Split a verified built PKG into release/ with parts + manifests/checksums (auto-verifies).
python scripts/ps4/release_split.py split \
  --pkg out/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg \
  --report out/package-report.json --build-info out/build-info.txt \
  --reproduce out/reproduce.sh --out out/release
  # optional: --chunk-size BYTES (default 1992294400 = 1,900 MiB), --force,
  #           --generated-utc TIMESTAMP

# Verify every part/file/hash and report consistency (optionally compare a joined PKG).
python scripts/ps4/release_split.py verify --release-dir out/release --json
python scripts/ps4/release_split.py verify --release-dir out/release \
  --full-pkg out/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg

# Verify then concatenate parts back into the exact original PKG.
python scripts/ps4/release_split.py join --release-dir out/release \
  --out /path/outside/release/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
```

Split contract (`schema=dg.ps4-release-split/1`):

- Parts are `<pkg>.part-aa`, `<pkg>.part-ab`, ..., `az`, `ba`, ..., `zz`, `aaa`... (v1-compatible naming);
  every part is strictly `<= chunk_bytes` and `< 2 GiB`; default chunk 1,900 MiB. `--pkg` must be a valid
  PKG (magic `7f434e54`) whose `package-report.json` (`schema=dg.ps4-package-report/1`, `status=ok`, same
  name/size/SHA-256, magic) and `build-info.txt` (`pkg_name`/`pkg_bytes`/`pkg_sha256`) agree with it.
- `release/` contains the parts plus `package-report.json`, `build-info.txt`, `reproduce.sh`,
  `release-manifest.json` and `SHA256SUMS.txt`; the unsplit full PKG is NOT copied into `release/`.
- `release-manifest.json` records full-PKG `name`/`bytes`/`sha256`/`magic`, `split` (`algorithm`,
  `chunk_bytes`, `part_count`, `part_size_limit_bytes`, `max_part_bytes`, `naming`), ordered `parts[]`
  (`name`, `bytes`, `sha256`), shipped `files[]` and `join` commands.
- `SHA256SUMS.txt` (new in p66) has two comment lines - `# full_package=<pkg> bytes=<n> sha256=<hash>` and
  `# split parts concatenate in listed order; verify with scripts/ps4/release_split.py verify` - followed by
  `<sha256>  <name>` for every part, `package-report.json`, `build-info.txt`, `reproduce.sh` and
  `release-manifest.json`. It is compatible with `sha256sum -c SHA256SUMS.txt` and also carries the full-PKG
  hash for consumers that only download parts. The historical v1 release (`ps4-fake-pkg-v1.0`) predates
  this tool: its `SHA256SUMS.txt` listed the standalone full `.pkg` plus `.part-aa`/`.part-ab` and only
  `package-report.json` + `build-info.txt` (no `release-manifest.json`/`reproduce.sh`). Do not mix formats.
- `verify` recomputes every part hash and the concatenated full-PKG hash/size, checks shipped file
  sizes/hashes, rejects unexpected files in `release/`, checks SHA256SUMS coverage matches exactly, and
  cross-checks the report/build-info; `join` verifies first, joins to a path outside `release/`, and checks
  the final size/SHA-256 against the manifest.

### 9.5 Wrapper and CI wiring

`scripts/ps4/ci/build-ps4-full-package.sh` additions (all optional; defaults preserve prior behaviour):

| Env | Default | Meaning |
| --- | --- | --- |
| `PS4_SPLIT_RELEASE` | `0` | `1` = run `release_split.py split` after `status=ok` and fail the wrapper if split fails; dry-run skips split |
| `PS4_SPLIT_CHUNK_BYTES` | `1992294400` | passed as `--chunk-size` |
| `PS4_SHADER_DIR` | unset | passed as `--shader-dir` |
| `PS4_PREPARED_MOVIES_MANIFEST` | unset | passed as `--prepared-movies-manifest` |
| `PS4_EXTRA_FILES` | unset | newline-separated `HOST<TAB>STAGE_REL` lines, passed as repeated `--extra-file` |
| `PS4_REFERENCE_DIR` | `analysis/bundle` in full mode | passed as `--reference-dir`; relative paths are resolved against the repo root |

The wrapper writes `reproduce.sh` before `build-info.txt` (which records `reproduce_script`,
`split_release`, `split_chunk_bytes`, `shader_dir`, `prepared_movies_manifest`, `extra_file_count`,
`extra_file_N`, `bundle_reference_*`, `extra_asset_*`, report status/counts and PKG hashes). The top-level
`SHA256SUMS.txt` still covers only top-level files (it excludes `release/`, whose own `SHA256SUMS.txt` covers
the split artifacts). `.github/workflows/build-ps4.yml` job `ps4-full-package` adds workflow-dispatch inputs
`split_release` (default `true`; build events always split), `shader_dir`, `prepared_movies_manifest` and
`reference_dir` (default `<workspace>/analysis/bundle`; use `analysis/bundle_v2` after committing the v2
reference), maps them to the env above, and prints `release/SHA256SUMS.txt` in the job summary when present.

### 9.6 Exact real bundle-v2 / PKG v2 pipeline for `p30`

1. Build the complete wave-5 bundle (all original-asset converted payloads; out of scope here) and validate
   it: `python tools/ps4/validate_asset_manifest.py <bundle>/manifest.json --verify-payloads` (plus the
   `bundle_lock.json`/`sha256_index.json`/`SHA256SUMS` consistency checks) and confirm total bytes
   `<= 2,684,354,560` (2.5 GiB).
2. Generate and commit the versioned reference metadata (small text, no payloads):
   `python scripts/ps4/bundle_reference.py create --bundle-dir <bundle> --out analysis/bundle_v2 --label bundle-uniform720-v2 --generated-utc <UTC>` then
   `python scripts/ps4/bundle_reference.py verify --reference-dir analysis/bundle_v2`. Never hand-edit hashes
   and never commit payloads under `analysis/`.
3. Build the wave-5 runtime ELF (or have CI compile it) and stage the compiled GNM `.sb` shaders plus the
   prepared-movies manifest produced by the video pipeline. If the bundle v2 payload tree lives outside the
   repo (expected for ~2.5 GiB), configure the CI job inputs
   `package_mode=full`, `bundle_dir=<runner-visible bundle path>`, `reference_dir=analysis/bundle_v2`,
   `shader_dir=<runner-visible shader dir>`, `prepared_movies_manifest=<runner-visible manifest>`,
   `split_release=true` (or run the wrapper locally with `PS4_PACKAGE_MODE=full`, `PS4_BUNDLE_DIR`,
   `PS4_REFERENCE_DIR=analysis/bundle_v2`, `PS4_SHADER_DIR`, `PS4_PREPARED_MOVIES_MANIFEST`,
   `PS4_SPLIT_RELEASE=1`).
4. Verify `package-report.json`: `status=ok`, `reference_verified=true`,
   `reference_kind="versioned-reference-json"`, `reference_label` matches the v2 label,
   `pkg_validate.fail_checks=0`, `pkg_validate.ok_checks=28`,
   `pkg_extract.matched_files == pkg_extract.checked_files`.
5. Verify and join the split release independently:
   `python scripts/ps4/release_split.py verify --release-dir <out>/release --full-pkg <out>/<CONTENT_ID>.pkg`
   and `python scripts/ps4/release_split.py join --release-dir <out>/release --out <scratch>/<CONTENT_ID>.pkg`
   (joined SHA-256 equals the report/`build-info.txt` PKG hash). Publish `release/` parts + `SHA256SUMS.txt`
   + `release-manifest.json` + report/build-info/reproduce; record every size/SHA-256 and the timestamp in
   the `p30` report.

### 9.7 Recorded p66 verification (synthetic fixture only - not a release)

Windows Git Bash on agent-31, OpenOrbis v0.5.4 toolchain (`C:\dgps4-cache\third_party\openorbis\v0.5.4\OpenOrbis\PS4Toolchain`,
archive SHA-256 `3C7CD5BB...EABE4526`), Python 3.12.10. The automation used the committed fixture path of
`scripts/ps4/ci/build-ps4-full-package.sh` with `PS4_PACKAGE_MODE=fixture`, `PS4_SPLIT_RELEASE=1`,
`PS4_SPLIT_CHUNK_BYTES=3000000`, a synthetic 2-file shader dir (`dg_ui2d.frag.sb` 52 B, `dg_ui2d.vert.sb`
59 B; plain text test fixtures, **not** real GNM shaders), a synthetic `prepared_movies_manifest.json`
(78 B) and a synthetic `movies/extra_movie.bin` (34 B). Result: `status=ok`, 9 packs / 18 entries / 1 loose
fixture bundle (`manifest.json` SHA-256 `0d811c69aea707ebce8568f771b600eef8ad0fc1ae6f1b67500663cbec3725ca`),
staging 21 files / 3,281,838 bytes including 4 extras / 223 bytes, `pkg_validate` 28 `[OK]`
(`Limit 1, Hash 25, Signature 2`) / 0 `[FAIL]`, `pkg_listentries` 14 entries, `pkg_extract` 19/19 staged
files verified, `app_fself=created-from-elf`. PKG 6,619,136 bytes SHA-256
`30d893f9e16b561d8825440b5a971a600fc4842ba5167dc82efdc70dd764b53b`; split at 3,000,000-byte chunks into
3 parts (`part-aa` 3,000,000 B `e6fa580c...`, `part-ab` 3,000,000 B `816a7dbd...`, `part-ac` 619,136 B),
`release_split.py verify --full-pkg` and `join` both passed and the joined PKG SHA-256 matched. Extras in
`package-report.json`: `assets/shaders/dg_ui2d.frag.sb` `4c64f5c7...`, `assets/shaders/dg_ui2d.vert.sb`
`131d2783...`, `assets/prepared_movies_manifest.json` `3ad8fbaa...`, `movies/extra_movie.bin` `8ba82099...`.
Re-running `reproduce.sh` with redirected `PS4_OUT_DIR`/`PS4_BUILD_ROOT` (fresh replay `generated_utc
2026-12-30T01:41:01Z`) passed all checks (28/28 validate, 19/19 extract match, 3-part split verify) with a
different PKG SHA-256 `449dcb8e6e2894a16bdacaefb9757dedab08e250d820b8df5114222c8015bd2f` (parts `a45e0833...`,
`4fbaba00...`, `71c02864...`) because timestamps are embedded - the expected non-byte-reproducibility
documented in 8.6; the unchanged trailing part `71c02864...` shows only the timestamp-bearing head differs.
These fixture numbers are synthetic test evidence only and must not be published as a release.

Unit tests: `python tests/ps4/test_release_split.py` (17 tests OK) and
`python tests/ps4/test_bundle_reference.py` (15 tests OK), wired into `tools/ci/validate_repo.py` as
`release-split-unittest` and `bundle-reference-unittest`.

### 9.8 Additional full-mode pipeline validation with real v1 bundle payloads (tooling test, NOT a v2 release)

On the same host, `scripts/ps4/bundle_reference.py create` was run against the locally present, ignored
`build/assets/bundle_uniform720` payload tree (its four metadata files match the committed `analysis/bundle`
v1 hashes exactly; 10 packs / 2633 entries / 85 loose / 2,543,275,823 bytes) with label
`real-v1-bundle-reference-test`, producing a versioned reference directory (`reference.json` SHA-256
`eadf69a6faf1b43c62313023405f6284270cfd190e1f5272cdab9f2930d4ccff`). `bundle_reference.py verify` exited 0.
Running the full wrapper (`PS4_PACKAGE_MODE=full`, `PS4_BUNDLE_DIR` = that v1 payload tree,
`PS4_REFERENCE_DIR` = the generated reference dir, `PS4_ELF` = fixture-build ELF, `PS4_SPLIT_RELEASE=1`,
default chunk 1,900 MiB = 1,992,294,400 B) completed in 2m34.7s with exit 0:

- `status=ok`, `reference_verified=true`, `reference_kind=versioned-reference-json`,
  `reference_label=real-v1-bundle-reference-test`; budget headroom 141,078,737 bytes.
- `pkg_validate` 28 `[OK]` / 0 `[FAIL]`, `pkg_listentries` 14 entries, `pkg_extract` verified **100/100**
  staged inner-PFS files (bundle packs/loose files + app files).
- PKG 2,554,134,528 bytes SHA-256 `a0ce314e32255980152813a228645da619176614c3a12f7070d8673d0b3e3dc7`
  (cross-checked with `release_split.py verify --full-pkg`: exit 0, joined hash equal).
- Split `release/`: `part-aa` 1,992,294,400 B SHA-256 `566cf77a...`, `part-ab` 561,840,128 B SHA-256
  `1402f61f7eb8dcfdd8910d27bbd87dbea814f2a767b9197cb41149ce4c093ef1`; the part-ab hash happens to equal
  the historical v1 release's published part-ab hash (tail of the same v1 payload data), which is a useful
  compatibility check for the default 1,900 MiB chunk/naming. `release/SHA256SUMS.txt` has 6 entries
  (2 parts + report + build-info + reproduce + release-manifest), `release-manifest.json` SHA-256
  `0eb7b99e4f6473d6e9398e063e4a6a9fa49801282aec5b1753b2386271cc4eb7`; `verify` and `join` both exit 0 and the
  joined PKG matched the original size/SHA-256 (joined temp copy removed afterwards).

This validates the complete full-mode tool path at real payload scale, but it is **not** a release and not
a bundle v2: the bundle is the historical v1 payload set and the ELF is the current tree's fixture-built
binary, not the wave-5 real runtime. The real v2 bundle reference and final PKG belong to `p30`.
CI/workflow static check: `python scripts/ps4/ci/validate-workflow.py` passes (51 steps, 4 pinned actions,
toolchain v0.5.4, 0 errors).

## 10. Declared packaging-input lock, fail-closed provenance and portable reproduce (fix11, 2027-01-01)

### 10.1 What is declared

The full-mode package no longer reads ambient host paths for its extras/shaders/prepared
manifest. `analysis/packaging/release_inputs.lock.json` (schema `dg.ps4-packaging-lock/1`,
label `dg-release-inputs-v2`, 90,327 B, SHA-256
`57b81492bc6ee2e97d55b03b64db9821db965e2e708241b59ca3ce0227725f70`) pins every staged
input:

- 314 `extras`: 182 `repo`-origin tracked files (including the 25 `data/gameplay/*.json`
  files refreshed by the deliberate P95-30 source-pin refresh, the uniform720 prepared
  manifest copies and the 3 boot pins), 85 `bundle`-origin loose movies and 47 external
  `inputs` (baked font-atlas `.r8` pages). `legacy_tsv_rows=313`.
- 7 GNM shaders under `analysis/packaging/shaders/gnm/*.sb` (+ `shader-manifest.json`
  2,954 B SHA-256 `456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073`).
- Prepared-movies manifest `analysis/video/prepared_movies_manifest.json` (292,017 B,
  SHA-256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`) staged at
  `analysis/video/`, `assets/` and `movies/`.
- Totals: **321 staged extras** (`182 repo + 85 bundle + 47 inputs + 7 shaders`),
  191,386,894 B extras + 2,052 B shaders = **191,388,946 B**.

Verify the lock against a checkout, the validated v2 bundle and the external inputs root:

```bash
python scripts/ps4/packaging_lock.py verify \
  --lock analysis/packaging/release_inputs.lock.json --repo-root . \
  --bundle-dir <bundle_v2> --inputs-root <runtime_inputs> --out <lock-verify.json>
```

Output (clean rebuild host): `[packaging-lock] verified ... sha256=57b81492... extras=314
shaders=7 repo=182 bundle=85 inputs=47 total_bytes=191388946`, exit 0. A tampered lock
entry fails closed (`error: packaging lock verification failed (2 problem(s)) ...`, exit 2).

### 10.2 Fail-closed full-build provenance and path-free eboot

- `PS4_PACKAGE_MODE=full` requires a clean git checkout (`repo_tree_dirty=0`) at the
  declared commit (`PS4_REPO_COMMIT`, default `git rev-parse HEAD`); a dirty worktree or a
  mismatched `PS4_REPO_COMMIT` aborts before configure/staging. `package_full.py` stages
  only lock-resolved inputs (fail-closed if any hash/size is missing or differs).
- `build-info.txt` records `repo_commit_at_build`, `repo_head`, `repo_tree_dirty`,
  `packaging_lock` / `packaging_lock_sha256`, `packaging_inputs_verified=true`, the
  staged origin counts and `prepared_movies_manifest_sha256`. `pkg_report_sha256` is now
  the SHA-256 of `package-report.json` bytes (the canonical build-info wrongly stored the
  PKG hash there).
- `create-fself` is invoked with cwd = ELF directory and **relative**
  `-in=drunken_goddess.elf -out=drunken_goddess.oelf -eboot=drunken_goddess.eboot.bin
  --paid 0x3800000000000011` (`create_fself_input_path=drunken_goddess.elf`). Any absolute
  `-in` embeds the build-host path in the eboot: the canonical eboot `38ff5b9e...` carries
  `C:/dgps4-a30/.../out/drunken_goddess.elf` (offset 6668713, 32 B larger than the
  path-free `438d8177...` for ELF `a1b86d9f...`).
- `reproduce.sh` (generated by `scripts/ps4/ci/write_reproduce.py`) contains no
  drive-letter/host paths in active lines, pins `repo_commit_at_build`, the packaging lock
  path, GNM/OpenH264 ON, and requires `PS4_BUNDLE_DIR`, `PS4_INPUTS_ROOT`,
  `PS4_OPENGNM_*` and `PS4_OPENH264_*` from the caller.
- `tools/ps4/release_gate/verify_p30_release.py` single-file mode now checks build-info
  provenance fields (`repo_commit_at_build`, `repo_tree_dirty`, `packaging_lock_sha256`,
  `packaging_inputs_verified`, `pkg_report_sha256 == sha256(package-report.json)`) and
  cross-checks build-info against `reproduce.sh` (`provenance.reproduce_repo_commit`,
  `provenance.repo_commit_match`, `provenance.reproduce_packaging_lock`,
  `provenance.reproduce_inputs_root`, `provenance.reproduce_render_gnm`,
  `provenance.reproduce_openh264`) plus `reproduce.no_build_host_paths`.

### 10.3 Clean rebuild from the declared commit (2027-01-01)

Clean detached worktree at declared source commit `a780bf3f77d9eee62f098e61fd3b30e3cee55ae6`
(C1; the earlier `34698075` rebuild compiled the same sources and produced the identical
ELF/eboot/oelf), `repo_tree_dirty=0`; real v2 bundle payload validated (`analysis/bundle_v2`
reference `bundle-uniform720-v2`, manifest `e74af7a2...`, 10 packs / 2,681 entries / 85 loose,
pack bytes 2,444,803,422 + loose 118,386,369 = 2,563,189,791 B <= 2.5 GiB, validator
`payloads=verified`); real locked payloads verified (`packaging_lock.py verify`:
`extras=314 shaders=7 repo=182 bundle=85 inputs=47 total_bytes=191388946`); OpenOrbis
PS4Toolchain working checkout (the copied tree carries no version marker so
`build-info.txt` records `openorbis_version=unknown` / `openorbis_sha256=unknown`),
clang/LLD 20.1.8, CMake 3.31.6, Ninja;
`PS4_RENDER_PS4_GNM=ON`, `PS4_VIDEO_ENABLE_OPENH264=ON`. Command: full wrapper
`scripts/ps4/ci/build-ps4-full-package.sh` with `PS4_PACKAGE_MODE=full`,
`PS4_BUNDLE_DIR=<bundle_v2>`, `PS4_INPUTS_ROOT=<runtime_inputs>`, pinned OpenGNM/OpenH264
include+lib dirs, `PS4_OUT_DIR=<out>`, `PS4_BUILD_ROOT=<build>`. Result: 243/243 compile
targets, exit 0.

| artifact | bytes | SHA-256 |
|---|---:|---|
| `drunken_goddess.elf` | 9,092,056 | `881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d` |
| `drunken_goddess.eboot.bin` | 7,382,432 | `c7fe8be153a318dd434ae66f48ff476299d8a2c905b18e81c4b53f761d3c068f` |
| `drunken_goddess.oelf` | 9,329,944 | `d1cd4a9115124c1ed3f32c95952567c4936ca9e809eb07c4fa6d631306e25591` |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 2,785,411,072 | `5cbfb73b202fb8da6efb6420ae7af2056ed2069088416ecdee3cb3e666ba383e` |
| `package-report.json` | 283,462 | `fc5b75a74fbf5e1f6e159123ba4f95322be569e371aed9395fdeadcda00b52eb` |
| `reproduce.sh` | 5,498 | `147eaa872e64bde06a56c375377901363799a9c3b8eed0bc1cefd5e881c292d0` |
| `build-info.txt` | 3,759 | `a21dc0f89cb88dec5379172248e3d501143dda0181aa1b3d5a6fcccb89319f45` |
| `release-manifest.json` (single-file stage) | 788 | `3a803523abf09073b207ce9b0a0285c0d1121e05421ea60bd5e53c34e8d2adc9` |

ELF/eboot/oelf are deterministic across clean rebuilds (identical hashes at `34698075` and
`a780bf3f`). PKG bytes embed create-gp4/PkgTool timestamps, so the PKG SHA-256 differs per
run while `pkg_bytes` and the deterministic content pins stay identical; record the observed
PKG hash with its run (the `34698075` run observed `a1191098...`; this run `5cbfb73b...`).

`package-report.json`: `status=ok`, `pkg_validate` 28 `[OK]` / 0 `[FAIL]` (Hash 25,
Limit 1, Signature 2), `pkg_listentries` 14 entries, `pkg_extract` 421/421 staged files
matched. Independent single-file verifier on the metadata+hardlink staging dir with
`--reference-dir analysis/bundle_v2` and expected PKG/bundle values:
`[p30-verify] PASS mode=release checks=171/171 failed=0 errors=0 warnings=0`; every
provenance check listed in 10.2 is PASS. Negative controls (all rejected with exit 1/2):
dirty-tree build abort, `PS4_REPO_COMMIT` mismatch abort, tampered lock entry, tampered
build-info `repo_tree_dirty=1`, legacy `pkg_report_sha256=<pkg sha>`,
`packaging_inputs_verified=false`, host path injected into `reproduce.sh`, tampered
`repo_commit_at_build`.

### 10.4 Relationship to the canonical v2.1 package and residual host-path surface

- Canonical published v2.1 `c1d9a22a...` (2,784,952,320 B, ELF `a1b86d9f...` 8,561,560 B,
  eboot `38ff5b9e...` with host path) was produced before this fix. The clean rebuild from
  the declared merged source commit above embeds RuntimeEngine + GNM/OpenH264 ON + p16
  delta + the current 182 repo-origin inputs, and has a path-free eboot; it is a new
  package (`2,785,411,072` B) and does **not** overwrite the published link. Its payload
  manifest copies are `370f53cf...` (uniform720), so the p95 statement that the tracked
  uniform720 manifest was absent from the canonical package was stale; agent-60 verified
  all three manifest copies in the canonical PKG equal `370f53cf...`.
- `origin/main` (`c51e2131`, merged fix12) still lacks RuntimeEngine (3 files
  `src/ps4_app/runtime_engine.{cpp,h}` + `tests/ps4_app/test_runtime_engine.cpp`, 9
  `runtime_engine` CMake lines), the wave-5 shaders and packaging lock; tag
  `ps4-fake-pkg-v2.1` points at `35e15dee` (ELF `cbf7fdd3...` tag rebuild, no
  RuntimeEngine). Reconciling main/tag requires the integrator to merge `agent-5/fix11`
  (`origin/main` + `a780bf3f` merge-tree dry run is clean: exit 0, tree `e4c6ef0b`,
  0 conflicts; `a520f1f1` dry run also clean: tree `1f79bf7c`).
- ELF, eboot, oelf and `reproduce.sh` contain zero host-path tokens. The PKG payload still
  carries 11 committed text metadata files with historical absolute paths inherited from
  the repo inputs (pinned by the lock, not emitted by this build): 3 copies of
  `prepared_movies_manifest.json` (`C:/...` preparation paths), `analysis/fonts/font_inventory.json`
  (79 `C:/Users/pafuhana1213/Downloads/...` references), `font_atlas_fragment.json`,
  `font_fragment.json`, `analysis/ui/inputs/p44/ui_nav_rules.json`,
  `analysis/video/video_inventory.json`, `analysis/gameplay/blueprint_probe.json`,
  `data/gameplay/diagnostics.json`, `data/config/save_schema.json` (180 occurrences
  total). Sanitizing them would require regenerating committed derived manifests, the
  lock and downstream pins; they are recorded as a documented residual surface rather
  than silently rewritten.

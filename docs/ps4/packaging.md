# PS4 packaging and launch path (unsigned homebrew)

Status: research complete and host-verified (2026-12-29, agent-47, task `c04`).
This document describes the current **unsigned / fake-PKG** PS4 path for our clean-room port:
compiled OpenOrbis ELF -> fSELF/OELF -> `eboot.bin` -> GP4 project -> fake `.pkg` -> install and
launch on a GoldHEN-enabled PS4.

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
    manifest.json                   # DG package: dg.asset-manifest/1 (see section 8.3)
    packs/*.dgpack                  # DG package: packed assets (see section 8.3)
  movies/
    movie_XX.mp4                    # DG package: 85 loose uniform720 movies (single /app0/movies layout)
    prepared_movies_manifest.json   # DG package: canonical prepared manifest, staged once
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
Use `color type 2` / 8-bit RGB for our clean-room icon. `pic0.png`, `pic1.png`, `snd0.at9` are optional
recognized entries and were not exercised.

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
- **No original UE5 assets in package:** the package must contain only clean-room/redistributable runtime
  assets. Original `.pak/.ucas/.utoc` and media remain in `C:\dgps4-cache\original` and are never staged or
  committed. `.gitignore` excludes binary media extensions, so keep staging in an untracked build directory.
- **Icon asset ownership:** `sce_sys/icon0.png` must be a real 512x512 24-bit RGB PNG without alpha; the
  upstream sample icon is fine as a temporary smoke-test placeholder only, not as final branding. Final
  clean-room art is an open supply item.
- **Open questions for testers/integrators:**
  1. What exact PS4 model/firmware can testers provide, and is it within GoldHEN 2.4b18 support (<=11.00)?
  2. Which install route works on that console (Debug Settings Package Installer from USB vs Remote Package
     Install vs `/data/pkg`) and what are the exact GoldHEN menu steps/ports?
  3. Does the fake PKG install and launch with `TITLE_ID=DGOD00001` / `CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00`
     (or the integrator-approved metadata)?
  4. Is `/App0/` (exact case) the correct runtime prefix for assets, and do open/read calls work under
     GoldHEN for our runtime libraries?
  5. Does the clean-room runtime fit PS4 memory/GPU limits with the planned UE5-derived asset set? (Large
     package and runtime performance remain unverified; coordinate with `c01`/`c02`/`c03`/`c05` etc.)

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
| `scripts/ps4/package_full.py` | Validation + staging + packaging + extraction verifier. Supports `--mode fixture\|full`, `--dry-run`, metadata, reference dir, hardlink control, `--keep-extract`, `--prepared-movies-manifest` (full mode; default committed canonical `analysis/video/prepared_movies_manifest.json`). Emits `package-report.json` (`dg.ps4-package-report/1`) with `staging.movie_layout=single-/app0/movies`, `assets_video_duplicate_count`, `prepared_movies_manifest`, asset/movie counts+bytes, and `validation.pkg_extract.movies_files_checked`. |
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
| `full` | `PS4_BUNDLE_DIR=<x12 bundle dir>` + app target/ELF/eboot (+ optional `PS4_PREPARED_MOVIES_MANIFEST`, default committed canonical manifest). | Same code path, but validates the real bundle: `validate_asset_manifest.py --verify-payloads`, explicit loose payload SHA-256 checks, `bundle_lock.json` packs/loose/totals consistency, 2.5 GiB budget, and by default exact match against the pinned `analysis/bundle` reference hashes/counts (`--reference-dir` is verified against those pins). `PS4_ALLOW_NONREFERENCE_BUNDLE=1` accepts another valid bundle (used for smoke-testing with the fixture bundle or freshly built bundles). Loose `video/movie_XX.mp4` entries are staged at `movies/movie_XX.mp4` (single `/app0/movies` layout); the prepared manifest is strictly validated against the staged movie payloads (85 videos, schema/policy `uniform720`, contiguous indices, `output_relpath`/`app0_path`, output bytes/SHA-256, summary outputs/passed/inputs/failed/escalated/output_bytes/pack digest recomputation) and staged once at `movies/prepared_movies_manifest.json`. No `/app0/assets/video/` entries are created. |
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
| `movies/movie_XX.mp4` | every loose bundle `video/*.mp4` entry, mapped to the single `/app0/movies` layout (fix09) | 1,503 (`movies/intro.mp4`) | inner PFS |
| `movies/prepared_movies_manifest.json` | full mode only: validated canonical prepared manifest, staged once | — (fixture has none) | inner PFS |

Fixture staging (fix09, OpenOrbis v0.5.4 with a fake fSELF eboot): 17 staged files / 274,526 bytes,
11 hardlinks, 0 copies; 10 asset files (24,763 B = manifest 8,269 B + 9 packs 16,494 B) + 1 movie
(`movies/intro.mp4`, 1,503 B) = 11 asset/movie records; no prepared manifest and no `assets/video/`.
`pkg_extract` verified 15/15 inner-PFS files with 1/1 movies matched. Full mode with the 85-movie bundle
stages 1 manifest + 9 packs = 10 asset files (57,785 B in the fix09 synthetic-pack proof) + 85 movie payloads
+ 1 prepared manifest (118,678,386 B) = 96 records, 102 staged files / 118,984,431 bytes, 96 hardlinks;
`pkg_extract` verified 100/100 inner-PFS files with 86/86 movies matched and 0 `assets/video/` entries.

Checks enforced for the single movie layout: bundle loose `video/...` names must be flat `video/movie_XX.mp4`
(or `movies/...`), any `assets/video/` or nested/unsafe name is rejected; the prepared manifest must describe
exactly the staged movies (matching bytes and SHA-256 per index, no missing/extra entries) and be byte-identical
to the staged file; `pkg_extract` verifies the exact expected sets under `uroot/assets/` and `uroot/movies/`
(no extra, missing or duplicate `assets/video` copies).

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
   (eboot, 3 sample files, all `assets/**` and `movies/**`) must exist under `uroot/` with identical size and
   SHA-256, and no unexpected or missing files may appear under `uroot/assets/` or `uroot/movies/`
   (in particular `uroot/assets/video/` must be empty/absent).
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
`PS4_ALLOW_NONREFERENCE_BUNDLE=1`, `PS4_PREPARED_MOVIES_MANIFEST`, `PS4_ELF`, `PS4_EBOOT`, `PS4_JOBS`.
`build-info.txt` also emits `staging_movie_layout`, `staging_asset_file_count`, `staging_asset_total_bytes`,
`staging_movie_file_count`, `staging_movie_total_bytes` and `pkg_extract_movies_files`.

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
- fix09 full-mode proof (2027-01-01, Windows, OpenOrbis v0.5.4 + fake fSELF eboot): a valid synthetic-pack
  bundle (9 packs / 17 packed entries from committed fixtures + the 85 real canonical `uniform720` loose
  movie payloads = 102 entries, 118,402,863 B total) packaged with `--mode full --allow-nonreference-bundle`
  and the committed canonical prepared manifest. Result: `status=ok`, `reference_verified=false`, staging
  `assets=10 (57,785 B)`, `movies=86 (118,678,386 B)` (`movie_layout=single-/app0/movies`,
  `assets_video_duplicate_count=0`, prepared manifest `movies/prepared_movies_manifest.json` 292,017 B sha256
  `370f53cf…`), PKG 124,321,792 B sha256 `eaa167b2bc59a458936b4c8b5c34bc36647dd8dca5d97ca705c8474d671b1118`,
  28/28 `pkg_validate` `[OK]` / 0 `[FAIL]`, `pkg_extract` 100/100 inner-PFS files matched (86/86 movies),
  extracted `uroot/movies/` = 85 `movie_XX.mp4` + `prepared_movies_manifest.json`, `uroot/assets/video/` absent.
  Evidence: `reports/evidence/fix09/owner/package_full/`. Fixture mode re-run in the same session: PKG
  6,619,136 B sha256 `7e7af77e11cb1891…`, 28/28 `pkg_validate` OK, 15/15 `pkg_extract` matched,
  `movies/intro.mp4` only.
- Not yet executed: real `x12` payload bundle (2.5 GiB real packs, 2,633 entries) + final `s12` app ELF
  packaging on console (payloads ~2.5 GiB and `C:\dgps4-cache` are absent on this agent; `s12` was still in
  progress). The Linux `ps4-full-package` CI job was added and statically validated
  (`scripts/ps4/ci/validate-workflow.py`: 0 errors) but has not run on GitHub Actions from this Windows agent.
  Next full-path command once the bundle directory and ELF exist:
  `PS4_PACKAGE_MODE=full PS4_BUNDLE_DIR=<x12-bundle> bash scripts/ps4/ci/build-ps4-full-package.sh`
  (expected inner-PFS count 100 files, 2,633 manifest entries, 10 packs, 85 loose files; default metadata
  `DGOD00001` / `IV0000-DGOD00001_00-DRUNKENGODDESS00`) — note that the legacy v1 `bundle_lock` x10/x11
  hashes drift from current fragments (see `docs/RELEASE_GAPS.md` section 6.2), so a freshly built bundle
  either needs `PS4_ALLOW_NONREFERENCE_BUNDLE=1` or regenerated reference metadata.

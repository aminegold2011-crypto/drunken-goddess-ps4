# OpenOrbis PS4 toolchain install + sample ELF build

Scripts to reproducibly install the [OpenOrbis PS4 Toolchain](https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain)
on Ubuntu GitHub runners and build the upstream `samples/hello_world` sample as a PS4 ELF
(OELF) plus `eboot.bin`.

## Pinned toolchain

- Release: `v0.5.4` (published 2026-01-04)
- Asset: `toolchain-llvm-18.tar.gz` (158,688,666 bytes)
- SHA-256: `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`
  (matches the digest reported by the GitHub Releases API)
- Archive root prefix: `OpenOrbis/PS4Toolchain/` (stripped with `tar --strip-components=2`)
- Host compiler/linker expected major version: LLVM 18 (`clang`, `clang++`, `ld.lld`)

## Install

```bash
# Default prefix /opt/pacbrew/ps4/openorbis; uses sudo only for /opt writes
bash scripts/ps4/install-openorbis.sh --install-deps

# Custom prefix and cache
bash scripts/ps4/install-openorbis.sh \
  --prefix /opt/pacbrew/ps4/openorbis \
  --cache-dir "$HOME/.cache/openorbis"

source /opt/pacbrew/ps4/openorbis/env.sh   # exports OO_PS4_TOOLCHAIN and PATH
```

The installer:

1. Checks host commands (`curl`, `tar`, `sha256sum`, `awk`, `od`) and, with `--install-deps`,
   installs `clang lld make ca-certificates` through `apt-get`.
2. Reuses a cached archive at `$OPENORBIS_CACHE_DIR/<asset>` only when its SHA-256 matches the pin.
3. Extracts into a staging directory, validates required headers/libs/tools and ELF magic, and
   writes `env.sh`, `INSTALL_INFO` and `TOOL_SHA256SUMS` into the prefix.
4. Replaces the prefix atomically-ish (`mv` from staging; sudo used only when the prefix parent is
   not writable). Re-running with the same version/SHA is a no-op unless `--force` is given.
5. Appends `OO_PS4_TOOLCHAIN`, `OO_PS4_TOOLCHAIN_VERSION`, `OPENORBIS_PREFIX` to `$GITHUB_ENV`
   and `<prefix>/bin/linux` to `$GITHUB_PATH` when running in GitHub Actions.

Pinned checksums live in `install-openorbis.sh`; other releases require `--sha256`/`OPENORBIS_SHA256`.
The cache stores only the verified tarball (151 MiB); the extracted tree (283 MiB) is rebuilt per
runner, so a restored prefix can never be stale or partially updated.

## Build the hello sample

```bash
bash scripts/ps4/build-hello.sh \
  --toolchain /opt/pacbrew/ps4/openorbis \
  --out-dir "$PWD/build/ps4-hello"
```

`build-hello.sh` copies `samples/hello_world` and `samples/_common` from the toolchain into a
scratch work directory, runs the sample's own `Makefile` with `make eboot.bin`, and passes
`CC=clang`, `CCX=clang++`, `LD=ld.lld` binaries whose major version matches the toolchain's LLVM
variant. It verifies ELF magic (`7f454c46`), FSElf/eboot magic (`4f153d1d`), confirms `readoelf`
reports `SCE Executable` + `EM_X86_64` for `hello_world.oelf`, writes `SHA256SUMS`, and removes the
scratch work directory unless `--keep-work` is passed.

Outputs in `--out-dir`: `hello_world.elf` (linker ELF), `hello_world.oelf` (Orbis ELF produced by
`create-fself`), `eboot.bin` (FSElf), `readoelf-headers.txt` (oelf), `readoelf-elf-headers.txt`
(linker ELF), `readoelf-all.txt` (oelf), `build.log`, `SHA256SUMS`, and `file.txt` when `file(1)` is
available.

## CI

`.github/workflows/ps4-openorbis-ci.yml` runs on `ubuntu-24.04` for changes under `scripts/ps4/**`:
it restores/saves `~/.cache/openorbis` keyed by the pinned asset SHA, runs the installer, records
host/tool versions, builds the ELF, and prints sizes, hashes and `readoelf` output in the job log.
The extracted prefix and build outputs live only on the ephemeral runner; only the 151 MiB tarball
is cached.

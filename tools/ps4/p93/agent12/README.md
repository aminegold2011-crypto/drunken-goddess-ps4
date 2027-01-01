# p93 agent-12 independent final v2.1 artifact verifier

`verify_final_v21_agent12.py` is an independent, fail-closed verifier for the
p93 final **single-file** PS4 fake PKG v2.1 deliverable. It was written from
the recovery requirements and original-artifact invariants, not by invoking
another helper's verifier.

## What it verifies

* **Delivery identity (single file):** one canonical `.pkg` (no `.part-*`
  split parts in the filename or release directory, no `TEST-INCOMPLETE` /
  `NOT-RELEASE` / `interim` label on the filename/label/delivery metadata),
  byte size + SHA-256 equal the declared delivery identity (CLI and/or
  `--delivery-json`), magic `7f434e54`, and the hash is not any forbidden
  identity (v2.0 `9fa31ab5`, interim `6c411665`, pre-fix 318-extra `625189d9`,
  draft `50899a05`/`e68992e0`).
* **Release metadata:** `package-report.json` (`dg.ps4-package-report/1`,
  status `ok`, mode `full`, not dry-run/fixture), `build-info.txt`,
  `SHA256SUMS.txt` (`pkg` hash present, metadata hashes match), `reproduce.sh`
  (`PS4_SPLIT_RELEASE=0`, `PS4_PACKAGE_MODE=full`, `PS4_EXTRA_FILES` and
  uniform720 prepared manifest referenced), and label scans.
* **Corrected runtime-complete staging (321 extras / 423 staged / 96 assets):**
  prefix counts analysis 184 / movies 86 / data 43 / assets 8; 3 boot-required
  files pinned (`blueprint_probe.json` `f65d1295...`, `title.json`
  `f393fbe3...`, `video_inventory.json` `a706f8b9...`); 7 pinned GNM `.sb`
  shaders (manifest `8cfd506e...`); 47 font atlas pages; 85 movie payloads in
  both `movies/movie_XX.mp4` and `assets/video/movie_XX.mp4`.
* **uniform720 prepared movie manifest:** three identical copies under
  `assets/`, `analysis/video/`, `movies/`, not the stale action-policy
  `1df0c144...`; schema/policy `uniform720`; 85/85 passed, 0 failed, 0
  escalated; all records `action=transcode`, `ok=true`, all verify flags true,
  `High@L4.0`, 1280x720; outputs match the independent `bundle-uniform720-v2`
  reference manifest (`e74af7a2...`, 10 packs, 85 loose payloads, 118,386,369
  bytes); independently recomputed pack digest
  `a670e088...` from `analysis/video/extracted_manifest.json`
  (`5a3c8e2b...`) + bundle loose payload hashes; each extracted movie's real
  MP4 `tkhd` box parsed independently (no ffprobe) and required to be
  1280x720.
* **OpenOrbis PkgTool.Core on the actual bytes:** `pkg_validate` 28 `[OK]`
  (25 Hash / 1 Limit / 2 Signature), 0 `[FAIL]`; `pkg_listentries` 14
  entries; fresh `pkg_extract` into an empty directory; extracted `uroot/`
  hashed 1:1 against the report's staged files (421 non-header files + 96-byte
  `sce_sys/keystone`), rejecting missing/unexpected/mismatched files.
* **Final ELF + fSELF:** report/build-info ELF is the allowed canonical
  identity `a1b86d9f...` 8,561,560 B (p95+p87 5ad3c14a GNM-ON ELF built with
  the console shader dir `/app0/assets/shaders`), or an explicit
  `--declared-elf-sha256` (e.g. `f5f288ed` 8,424,520 B or `950c7ed0` 8,539,832
  B candidates), and never a forbidden ELF (p21 `796913c1`, interim `d6942f9a`,
  auto-flow `931aa31a`, the pre-fix `be81fbd2` whose compile-time shader dir is
  the host path `C:/Program Files/Git/app0/assets/shaders` that fails GNM init
  on PS4, and the unreviewed `277b75e1`); extracted `eboot.bin` has fSELF magic
  `4f153d1d` and matches report/build-info, not forbidden eboot identities.
  With `--elf PATH` the ELF bytes are scanned: zero Windows host-path tokens
  (`C:/`, `C:\`, `D:/`, `Program Files`, `\Users\`) and exactly one
  `/app0/assets/shaders` token; the embedded ELF path string is recovered from
  the shipped eboot, the ELF is placed at that path, and `create-fself.exe` is
  re-run to reproduce `eboot.bin` and `.oelf` **byte-for-byte** (forward-slash
  paths, as produced by the MSYS build).

## Usage

```powershell
$env:DOTNET_ROLL_FORWARD='Major'
python tools\ps4\p93\agent12\verify_final_v21_agent12.py `
  --pkg  path\to\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --release-dir path\to\release_metadata `
  --pkg-sha256 <declared sha256> --pkg-bytes <declared bytes> `
  --delivery-json path\to\final_delivery.json `
  --elf path\to\final\drunken_goddess.elf `
  --bundle-v2-manifest path\to\analysis\bundle_v2\manifest.json `
  --pkgtool path\to\PS4Toolchain\bin\windows\PkgTool.Core.exe `
  --create-fself path\to\PS4Toolchain\bin\windows\create-fself.exe `
  --toolchain-root path\to\PS4Toolchain `
  --work-dir work\p93_verify\agent12 `
  --output analysis\release_gate\p93_agent12\final_verify.json
```

Exit codes: `0` PASS (all checks), `1` FAIL (fail closed), `2` usage / setup
error. `--release-dir` must contain `package-report.json` / `build-info.txt`
as produced by `build-ps4-full-package.sh` (or the owner's final metadata
set). `--bin` defaults are only convenience; pass explicit tool paths in CI.

`create-fself.exe` needs an OpenOrbis PS4Toolchain root with `lib/`
(`libkernel.so` etc.); the workspace copy is `work/PS4Toolchain` (bin/windows
copied from the p93 build toolchain + lib/ from OpenOrbis v0.5.4). The
verifier sets `DOTNET_ROLL_FORWARD=Major`,
`DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1` for PkgTool.Core and
`OO_PS4_TOOLCHAIN` for create-fself.

## Tests

```powershell
python -m unittest discover -s tools/ps4/p93/agent12 -p "test_*.py" -v
```

21 unit tests cover SHA/magic helpers, delivery JSON field extraction,
MP4 `tkhd` parsing (v0/v1/track selection), check-collector accounting,
pinned identities, and fail-closed CLI behavior (missing package, dummy package
with forbidden TEST label/magic, bad CLI args).

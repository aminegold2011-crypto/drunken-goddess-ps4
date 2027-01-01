# p93 helper (agent-40) independent release verifiers

Fail-closed, stdlib-only audit tools for the Drunken Goddess Reflux PS4 PKG
release chain (`bundle-uniform720-v2` and `ps4-fake-pkg-v2.1`).  None of the
tools trust the release's own verifier code; they re-fetch / re-join /
re-extract the artifacts and compare against pinned anchors.

## `audit_bundle_v2.py`

Independent audit of a locally downloaded `bundle-uniform720-v2` release
directory (all 102 GitHub assets: manifest, lock, SHA256SUMS, sha256_index,
10 `.dgpack` packs, 85 loose movies, reports, fragments):

- re-hashes every asset and checks the 96 `SHA256SUMS` lines + metadata anchors
  (`reference.json` on agent-51/p93);
- verifies 12/12 fragment files and that all 2681 fragment entries equal the
  manifest (2 story entries defer sha/raw_size to the orchestrator; 1
  non-blocking drift on `analysis/audio/audio_fragment.json` is reported);
- maps every repo `data/**` source file into the bundle and compares bytes;
- extracts the 21 p86 scoring/result/session-controller data inputs straight
  out of the packs and compares byte-for-byte with the source tree
  (`gameplay/scoring` anchor `5a9e1baa...`, 4235 B, `data` pack offset
  2836320 zlib, schema `dgps4.gameplay.scoring/1`, 20 rows, totals
  normal=1372 / hard=1934);
- runs `tools/ps4/validate_asset_manifest.py --root <dir> --verify-payloads`
  (2596 packed entries inflated + hashed, 85 loose movies hashed).

## `fetch_github_release.py`

Downloads every asset of a GitHub release tag through the GitHub API asset
URL, verifies the API-reported size and `sha256:` digest, and writes release
metadata + a download log outside the asset directory.  The token is read
from an env var (`PROJECT_TOKEN` by default) and never printed/persisted.
Exit code 3 means the tag does not exist (HTTP 404).

## `verify_release_pkg.py`

Independent audit of a flat split-release directory (`release-manifest.json`,
`SHA256SUMS.txt`, `package-report.json`, `build-info.txt`, `reproduce.sh`,
`*.pkg.part-aa`, `*.pkg.part-ab`):

1. Release metadata: `dg.ps4-release-split/1` schema, 2 parts < 2 GiB with
   Excel-style suffixes (`part-aa`, `part-ab`), contiguous sizes, on-disk
   sha256/bytes for every part and shipped file, exact `SHA256SUMS.txt`
   coverage including `release-manifest.json`.
2. Joins the parts and checks full PKG size/sha256/magic `7f434e54` against
   `release-manifest.json` and `package-report.json`.
3. Embedded provenance: `dg.ps4-package-report/1` full-mode status; final
   runtime ELF anchor (default `be81fbd2...`, 8,424,520 B; explicit rejection
   of the auto-flow ELF `931aa31a...`, v2.0 `796913c1...`, rehearsal
   `abc48516...`); `fself=created-from-elf`; `bundle-uniform720-v2` reference
   anchors (manifest `e74af7a2...`, lock `f5ca5af2...`, SHA256SUMS
   `294a0307...`, sha256_index `aa97b981...`, reference.json
   `11333767...`), 10 packs / 2681 entries / 2596 packed / 85 loose, totals
   and budget (2,563,189,791 <= 2,684,354,560), validator `payloads=verified`;
   8 extras = 7 pinned GNM `.sb` shaders (`clear.frag` be391a2b, `dg_2d`
   vert/frag, `dg_scene3d` vert/frag, `tri_static` vert/frag; manifest
   `8cfd506e...`) + `assets/prepared_movies_manifest.json` (`1df0c144...`,
   165,744 B, 85 videos); 96 bundle assets = manifest + 10 packs + 85 movies;
   110 staging files with exact kinds/paths/hashes; `pkg_validate` 28 OK /
   0 FAIL (Hash 25, Limit 1, Signature 2); `pkg_listentries` 14 entries;
   `pkg_extract` 108/108.  `build-info.txt` is cross-checked field by field
   against the report (note: `pkg_report_sha256` in build-info is emitted as
   the PKG sha256, not the package-report.json hash).
4. Optional `--pkgtool <dir>` with `PkgTool.Core.exe`: re-runs
   `pkg_validate`, `pkg_listentries`, `pkg_extract --verbose` on the
   independently joined PKG (`DOTNET_ROLL_FORWARD=Major`,
   `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`).
5. Extracted tree audit (from a fresh `pkg_extract` or `--extract-dir`):
   - every expected in-image file compared byte-for-byte with the report's
     staged hash (108/108).  PkgTool also emits a generated 96-byte
     `sce_sys/keystone` (sha256 `d09eb8ab...`) and does not write the header
     entries `sce_sys/icon0.png`/`sce_sys/param.sfo` into `uroot`; both are
     recorded, not failures;
   - `validate_asset_manifest.py --root uroot/assets --verify-payloads`;
   - the 21 p86 inputs extracted from the extracted packs, 19 compared
     byte-for-byte with the source tree and 2 generated aggregates
     (`data/ui/font_atlas`, `data/ui/layouts`) verified by manifest payload;
   - the 7 extracted `assets/shaders/*.sb` and
     `assets/prepared_movies_manifest.json` against pinned hashes (and
     optional `--prepared-source` byte compare);
   - `eboot.bin` fSELF anchor against report/build-info, plus with `--elf`
     and `--create-fself-dir`: reads the absolute ELF path embedded in the
     eboot, recreates that exact path locally, runs `create-fself.exe`
     (`-in=<embedded path> -out=... -eboot=... --paid 0x3800000000000011`,
     `OO_PS4_TOOLCHAIN=<toolchain root>`) and requires the reproduced eboot
     to be byte-identical to the extracted one (only the paths created by
     the tool are removed afterwards).

### Example

```powershell
$env:PYTHONIOENCODING = 'utf-8'
python tools/ps4/p93/agent40/fetch_github_release.py `
  --tag ps4-fake-pkg-v2.1 --out-dir work\pkg_v21 --log work\pkg_v21_download.json
python tools/ps4/p93/agent40/verify_release_pkg.py `
  --release-dir work\pkg_v21 --work-dir work\pkg_v21_work `
  --pkgtool work\toolchain\windows `
  --elf work\elf\final.elf --create-fself-dir work\toolchain\windows `
  --source-root work\wt_p91 --bundle-sums work\bundle_v2\SHA256SUMS `
  --prepared-source work\wt_owner\analysis\video\prepared_movies_manifest.json `
  --out work\pkg_v21_audit.json
```

Exit codes: 0 = all blocking checks passed, 2 = blocking failure, 1 = usage/IO.

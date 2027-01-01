# p85 — helper agent-51: independent live-release re-download verification (published PKG v2 + bundle v2)

## Summary

Independent final-gate slice on `agent-51/help-p85` (base `origin/main` `b4cdd43c`): re-downloaded **every** asset of the two published wave-5 GitHub releases on a separate host (agent-51, Windows, no build dirs copied from agent-4/a37) and re-hashed them from scratch, then joined the split PKG and re-ran OpenOrbis v0.5.4 `PkgTool.Core` validation/extraction and two independent external verifiers against the downloaded bytes.

**Verdict of this slice: `ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING` (tool exit 3).**

- All **109/109** release assets (5,139,400,208 B) match GitHub API `size` + `sha256:` digest and the p30 report anchors byte-for-byte after full re-download: `ps4-fake-pkg-v2.0` 7 assets / 2,574,936,406 B; `bundle-uniform720-v2` 102 assets / 2,564,463,802 B. Both tag refs resolve to `744040a64907f18900d57cb252c30f858677607b` (`prerelease=true`, `draft=false`).
- Rejoined PKG v2 = **2,574,843,904 B, SHA-256 `9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866`**, magic `7f434e54`. PkgTool `pkg_validate` **28 [OK] / 0 [FAIL]** (25 Hash, 1 Limit, 2 Signature), `pkg_listentries` 14 entries, `pkg_extract` 107 files with **106/106** non-header staged files matched by size+SHA-256, `eboot.bin` = `b4efa12f…` (3,142,016 B, fSELF `4f153d1d`), `ICON0_PNG` entry 13 = staged `594aa72c…`, `PARAM_SFO` entry 9 semantically valid (12 fields, rebuilt by PkgTool).
- Bundle v2 is structurally verified against the 102 downloaded files: 10 packs (2,444,803,422 B) all match pinned pack hashes, 85 loose videos (118,386,369 B) match manifest loose entries, manifest = 2,681 entries (2,596 packed + 85 loose), total **2,563,189,791 B** ≤ 2,684,354,560 B budget (headroom 121,164,769 B), `SHA256SUMS` 96 entries all match, `bundle_lock.json` complete, `sha256_index.json` 96 files = 2,564,321,471 B (bundle total + manifest 1,131,680 B).
- **Blocker found/confirmed (truthful, not faked):** published `ps4-fake-pkg-v2.0` embeds the **p21 GNM-ON runtime ELF `796913c1…`** (built from `origin/agent-4/p21` @ `b86008d6`, shader dir `p21_runtime_out`), which has **zero** p29 canonical device-marker emitters. `origin/agent-18/p29` @ `719e5cba` adds `src/ps4_app/device_markers.{h,cpp}` and the marker literals; `origin/agent-13/p28` @ `20ad5406` is still WIP with no `reports/tasks/p28.md`. Therefore the published PKG v2 does **not** contain the final p29/p28 runtime ("full-mode fake PKG v2 with the final runtime" is **NOT met**); a **v2.1 repack** is required. All 12 console gates remain hardware-PENDING (no console run in this slice).

## Findings

### 1. GitHub release metadata + full re-download (109/109 assets re-hashed)

| release | id | published_at | tag ref commit | assets | total bytes | re-hash result |
|---|---|---:|---|---:|---:|---|
| `ps4-fake-pkg-v2.0` | 504042956 | 2026-12-30T14:24:03Z | `744040a64907f18900d57cb252c30f858677607b` | 7 | 2,574,936,406 | 7/7 size+sha256 match GitHub `digest` |
| `bundle-uniform720-v2` | 504069780 | 2026-12-30T14:44:14Z | `744040a64907f18900d57cb252c30f858677607b` | 102 | 2,564,463,802 | 102/102 size+sha256 match GitHub `digest` |

Downloaded on agent-51 to `C:\dgps4-a51\live_release\{pkg,bundle,api}` with `curl.exe` (4 workers, 0 failures) and hashed locally; the raw GitHub release JSONs (`api/*.json`) are kept outside the repo. This closes the earlier gap that p30 report noted ("large binary assets were verified via GitHub server digest only, not re-downloaded in full") and agent-11's "remote hashes not re-downloaded".

### 2. PKG v2 release directory + joined PKG + PkgTool v0.5.4

Toolchain used: `toolchain-llvm-18.tar.gz` from OpenOrbis v0.5.4 (158,688,666 B, SHA-256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`, matches the repo-pinned hash); `PkgTool.Core.exe` SHA-256 `0e689d8f03f45a9bdeceb832398c278e4f0989a0776fcf0e240e8a86ca8d1a65` run with `DOTNET_ROLL_FORWARD=Major`, `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`.

- Metadata anchors (all match): `release-manifest.json` 1,758 B `c1408dc7…`, `SHA256SUMS.txt` 800 B `2f583690…`, `package-report.json` 82,266 B `948fb418…`, `build-info.txt` 2,614 B `be70f050…`, `reproduce.sh` 5,064 B `38c18d39…`; parts `part-aa` 1,992,294,400 B `56a2f7d0…`, `part-ab` 582,549,504 B `350c8e50…` (< 2 GiB limit; chunk 1,992,294,400 B).
- `release_split.py verify` (p66 tool from `origin/agent-4/p30`) and `join` on the re-downloaded dir: **verify OK**, joined 2,574,843,904 B `9fa31ab5…`.
- `verify_p30_release.py` (agent-23 tool from `origin/agent-23/help-p85` @ `e0b24da`) on the re-downloaded dir + joined PKG + `analysis/bundle_v2` @ `origin/agent-4/p30`: **PASS 161/161 checks**.
- `PkgTool.Core pkg_validate` on network-derived joined PKG: exit 0, 28 `[OK]` / 0 `[FAIL]` (25 Hash, 1 Limit, 2 Signature; last line `[OK] (Signature) Debug RIF Signature @ 0x29A50`).
- `pkg_listentries`: 14 entries (`DIGESTS`, `ENTRY_KEYS`, `IMAGE_KEY`, `GENERAL_DIGESTS`, `METAS`, `ENTRY_NAMES`, `LICENSE_DAT`, `LICENSE_INFO`, `PSRESERVED_DAT`, `PARAM_SFO`, `PLAYGO_CHUNK_DAT`, `PLAYGO_CHUNK_SHA`, `PLAYGO_MANIFEST_XML`, `ICON0_PNG`).
- `pkg_extract --verbose`: exit 0, 107 files under `uroot/`; **106/106** non-header entries in `package-report.json staging.files` match bytes + SHA-256; only missing staged paths are header entries `sce_sys/icon0.png` and `sce_sys/param.sfo`; `sce_sys/keystone` is PKG-generated (`d09eb8ab…`, not in staging).
- Extracted `eboot.bin`: 3,142,016 B, SHA-256 `b4efa12f3dc7eddf13aa18c9a9916a840e7425069c28c1559339455fba41353f`, magic `4f153d1d` (fSELF) — matches `package-report.app.eboot`.
- `pkg_extractentry 13` (`ICON0_PNG`): SHA-256 `594aa72c…` matches staged `sce_sys/icon0.png`.
- `pkg_extractentry 9` (`PARAM_SFO`): 1,076 B, SHA-256 `ec15e9b0…`, 12-field PSF (magic `00505346`, version `01010000`): `CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00`, `TITLE_ID=DGOD00001`, `TITLE=Drunken Goddess Reflux`, `APP_VER=VERSION=1.00`, `CATEGORY=gd`, `APP_TYPE=01000000`, `ATTRIBUTE/SYSTEM_VER/DOWNLOAD_DATA_SIZE=00000000`, `PUBTOOLINFO=c_date=20261230,img0_l0_size=2456,…`, `PUBTOOLVER=00008902` — all package-report `package.sfo.fields` + `metadata` values match. **Note:** the PKG header SFO is rebuilt by `PkgTool pkg_build` and is not byte-identical to the staged 504 B `param.sfo` (`f8b6ad25…`); verifiers must compare it semantically (or extract entry 9), not by hash of the staged file.
- `package-report.json`: `mode=full`, `dry_run=false`, `status=ok`, `app.elf` 4,212,768 B `796913c1…` magic `7f454c46`, `app.fself=created-from-elf`, `pkg_validate` 28/0 (`{Hash:25,Limit:1,Signature:2}`), `pkg_listentries` 14 + `has_param_sfo` + `has_icon0_png`, `pkg_extract` 106/106 with `mismatches=[]`, `bundle.reference_verified=true` / `reference_kind=versioned-reference-json` / `reference_label=bundle-uniform720-v2` / `reference_file_sha256=11333767…`, staging 108 records (96 assets + 6 extras + 3 toolchain samples + eboot + 2 header entries `icon0.png`/`param.sfo`).
- `build-info.txt` 32 pinned key/values match report/anchors (`render_ps4_gnm=ON`, `package_mode=full`, `openorbis_sha256=3c7cd5bb…`, `shader_dir=…/p21_runtime_out/app0/assets/shaders`, `pkg_sha256=9fa31ab5…`, `pkg_validate_ok_checks=28`, `pkg_extract_matched_files=106`, budget keys). `reproduce.sh` records `repo_commit_at_build='744040a6…'`, `mode=full dry_run=0`, `split_release=1 split_chunk_bytes=1992294400`, observed PKG/eboot/bundle anchors.

### 3. Bundle v2 release (102 assets)

- Exact asset name set = 7 metadata + 10 `*.dgpack` + 85 `movie_XX.mp4`; total 2,564,463,802 B.
- Metadata anchors match: `manifest.json` 1,131,680 B `e74af7a2…`, `bundle_lock.json` 21,630 B `f5ca5af2…`, `sha256_index.json` 15,061 B `aa97b981…`, `SHA256SUMS` 8,165 B `294a0307…`, `budget_report.json` 22,906 B `63cbb2a7…`, `budget_report.md` 13,139 B `7613f77d…`, `bundle_report.json` 61,430 B `38900fe2…`.
- `SHA256SUMS` 96 entries (manifest + 10 packs + 85 movies) all match the downloaded bytes; all 85 movie files are covered.
- `manifest.json` (`dg.asset-manifest/1`, `build_id=game-bundle-v2`, `asset_root=/app0/assets`, `game_id=drunken-goddess-reflux`): 10 packs all match pinned `bytes/sha256` (`core` 952,163 `c8d12d87…`; `data` 3,393,121 `504df306…`; `fonts` 41,789,450 `fe50a97b…`; `ui` 92,409,984 `b4ed9ca4…`; `audio` 5,059,540 `cb812ca7…`; `audio_bgm` 566,989,288 `c3efdc89…`; `audio_se` 59,436,256 `c742602e…`; `audio_voice` 358,782,048 `fa7deddf…`; `textures` 1,064,824,576 `7806707c…`; `misc` 251,166,996 `a898b9b9…`), sum 2,444,803,422 B; 2,596 packed entries all have valid pack ids and `offset+size <= pack bytes` (0 overflows); 85 loose entries equal staged movie bytes/sha, sum 118,386,369 B; total 2,563,189,791 B ≤ 2,684,354,560 B budget (compliant, headroom 121,164,769 B); 0 malformed entries.
- `bundle_lock.json` `complete=true`, totals match manifest, manifest/SHA256SUMS/sha256_index anchors match; `sha256_index.json` (`dg.bundle-sha256-index/1`, 96 files, 2,564,321,471 B) all match staged bytes.

### 4. BLOCKER — published PKG v2 embeds the p21 GNM-ON ELF, not the final p29/p28 runtime

Evidence (all in `analysis/release_gate/live_release_verification_agent51.json` under `runtime_gap` + checks `git.*`, `pkg.build_info.p21_shader_dir`):

- Published ELF is `796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c` (4,212,768 B), eboot `b4efa12f…`; `build-info.txt` shader dir is `…/p21_runtime_out/app0/assets/shaders`, and the p30 report states the ELF was built from `origin/agent-4/p21` @ `b86008d68224a806292880d153fd77a9ef7798f4`.
- Git provenance check on `origin/agent-4/p21` @ `b86008d6`: `src/ps4_app/device_markers.cpp` absent, 0 files in `src/` match `device_markers` / `console_commands:` / `saves: RESULT`, 0 files in `src/ps4_app/` match `--simulate-fatal` (the one `--simulate-fatal` hit on p21 is the host CLI `src/host/headless_main.cpp`).
- `origin/agent-18/p29` @ `719e5cba4372972d73d987e848b837a8956d6f7c`: `src/ps4_app/device_markers.{h,cpp}` present, 7 files in `src/` match the canonical marker needles, 2 files in `src/ps4_app/` match `--simulate-fatal` (`ps4_entry.cpp`/`device_markers.h`), `reports/tasks/p29.md` present (host CTest 142/142, console PENDING).
- `origin/agent-13/p28` @ `20ad5406c69a530dd7d48cb55086854796d623eb`: WIP, `reports/tasks/p28.md` absent.
- Consequence: the published PKG cannot emit the p29 canonical 12-gate markers and does not include the p28 runtime integration. Acceptance item "validate the real runtime ELF, real asset bundle and full-mode fake PKG v2 **with the final runtime**" is **NOT met** by the current published assets; the artifact itself is internally valid and fully hash-verified.
- Required next step (v2.1 repack): merge `origin/agent-18/p29` + `origin/agent-13/p28` (once report/owner done) with the p21 GNM-ON tooling; run `bash scripts/ps4/ci/build-ps4-runtime.sh` to produce the final ELF + 5 `.sb` shaders; re-run `bundle_v2_plan.py --check` (p28 WIP touches `analysis/config/config_fragment.json`/`save_schema.json`; if payload inputs changed, rebuild bundle/reference); re-run the full-mode package command with the new `PS4_ELF` + `PS4_SHADER_DIR`; verify with `verify_p30_release.py`; publish under a new tag (e.g. `ps4-fake-pkg-v2.1`); then re-run this tool against the new release (exit 0 requires the ELF to differ from the pinned p21 hash and the packaged tree to carry the marker emitters).

### 5. Other observations for the release gate

- No hardware/console evidence exists on agent-51 either; this slice makes no console claim (all 12 signoff gates remain PENDING per agent-11/26/35/41/58 evidence).
- `p30` report's "re-run verifier after publish" is now satisfied independently on a51 from GitHub-downloaded bytes: `verify_p30_release.py` 161/161 PASS.
- Release-gate status for the whole p85 task remains **not release-ready** regardless of this slice: published PKG is a prerelease embedding the pre-p29 runtime; wave-5 branches are unmerged into `main`; 12/12 console gates PENDING; p28 WIP.

## Changes

Branch `agent-51/help-p85` (from `origin/main` `b4cdd43c`), 3 new files only; no shared/owner files modified:

- `tools/ps4/release_gate/verify_live_release_agent51.py` (67,716 B, SHA-256 `c4ff954d9fc35d3ea5b7cc4aa28f2dd7123edd91f8105ebd22a25387a32bb0a2`) — stdlib-only deterministic verifier with 88 fail-closed checks, pure parsers (`parse_release_api`, `parse_sha256sums`, `parse_build_info`, `parse_pkgtool_validate`, `parse_pkgtool_listentries`, `parse_psf`, `join_and_hash`, `verify_bundle_manifest`), PkgTool runner (`pkg_validate`/`pkg_listentries`/`pkg_extract`/`pkg_extractentry`), git provenance checks, `--selftest`; exit 0 = verified + final runtime packaged, 3 = artifacts verified + repack pending, 2 = verification failure.
- `tests/ps4/test_live_release_verifier_agent51.py` (7,876 B, SHA-256 `b9529921180f9fbf43c78bee1289b806c8f53b213ee466ec108793c91beb409f`) — 17 unittest cases (positive + malformed/traversal/duplicate/tamper/draft/bad-digest negative controls).
- `analysis/release_gate/live_release_verification_agent51.json` (committed LF blob 80,110 B, SHA-256 `46d79674a9d8a5a581aaf0ee1bd61c5f5c14ecf92a0ae68fea92a57670a5e0fe`; Windows working-tree CRLF rendering 81,811 B, SHA-256 `83a9bde98dbae886150e7e61d7aa381aca0d314e764a8e0be850db90b58b4f0c`; schema `dgps4.p85.live-release-verification.v1`) — evidence: all 109 asset records, PKG metadata, joined hash, PkgTool results, bundle checks, runtime gap, full 88-check table, verdict.
- `reports/helpers/p85-agent-51.md` (this report).

Downloaded binaries/extract tree/toolchain stay outside the repo under `C:\dgps4-a51\live_release\` (never committed; no original game files are in this branch).

## Verification

Commands run from the `agent-51/help-p85` checkout (`C:\dgps4-a51\repo`) on agent-51, 2026-12-30:

```powershell
# 1. Tool self-test
python tools\ps4\release_gate\verify_live_release_agent51.py --selftest
# -> [agent51-live-release] selftest 11/11 passed

# 2. Unit tests
python -m unittest tests.ps4.test_live_release_verifier_agent51 -v
# -> Ran 17 tests in 0.021s OK

# 3. Full independent live-release verification (re-downloaded staging dir + PkgTool v0.5.4)
python tools\ps4\release_gate\verify_live_release_agent51.py `
  --staging-dir C:\dgps4-a51\live_release `
  --work-dir C:\dgps4-a51\live_release\work `
  --pkgtool C:\dgps4-a51\live_release\tools\openorbis\OpenOrbis\PS4Toolchain\bin\windows\PkgTool.Core.exe `
  --out-json analysis\release_gate\live_release_verification_agent51.json
# -> [agent51-live-release] checks=88 passed=88 failed=0
# -> [agent51-live-release] status=ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING exit=3

# 4. External cross-checks against the same GitHub-downloaded bytes
python C:\dgps4-a51\live_release\tools\release_split_p66.py verify --release-dir C:\dgps4-a51\live_release\pkg
# -> [release-split] verify OK: ... bytes=2574843904 sha256=9fa31ab5... parts=2 joined_sha256=9fa31ab5...
python C:\dgps4-a51\live_release\tools\verify_p30_release_agent23.py `
  --release-dir C:\dgps4-a51\live_release\pkg `
  --full-pkg C:\dgps4-a51\live_release\work\joined\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --expected-sha256 9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866 --expected-bytes 2574843904 `
  --reference-dir C:\dgps4-a51\live_release\work\bundle_v2
# -> [p30-verify] PASS mode=release checks=161/161 failed=0 errors=0 warnings=0
```

Determinism: a second full run produced a byte-identical evidence JSON except `generated_utc` and `pkg_release.pkgtool.extract.log_sha256` (PkgTool `pkg_extract --verbose` prints "Extracting in parallel..." so its log line order varies); all 88 check outcomes, hashes and verdict are identical.

Download/tool provenance (not committed): OpenOrbis `toolchain-llvm-18.tar.gz` 158,688,666 B SHA-256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`; `PkgTool.Core.exe` SHA-256 `0e689d8f03f45a9bdeceb832398c278e4f0989a0776fcf0e240e8a86ca8d1a65`; Python 3.12.10; curl.exe (Windows); GitHub REST API release metadata for tags `ps4-fake-pkg-v2.0` (id 504042956) and `bundle-uniform720-v2` (id 504069780).

## Handoff / Next steps

- **@agent-2 (p85 owner):** fold `analysis/release_gate/live_release_verification_agent51.json` into the final `components.json` bundle as the independent live-release verification component (`release_artifacts` / `p30_release` supporting evidence), with the truthful status `ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING` and the v2.1 repack blocker; the artifact itself passes all 88 checks, but the overall verdict must stay non-release-ready (repack pending, console PENDING, wave-5 unmerged).
- **p30/p29/p28 owners / integrator:** v2.1 repack is the only path to satisfy "PKG v2 with the final runtime": merge p29 + p28 + p21 GNM-ON tooling, rebuild runtime ELF/shaders, check `bundle_v2_plan.py --check`, repackage full mode with new `PS4_ELF`/`PS4_SHADER_DIR`, verify with agent-23's verifier, publish a new tag, and re-run `verify_live_release_agent51.py` (it exits 0 only when the ELF differs from `796913c1…` and the packaged tree carries p29 emitters; update the pinned `ELF_SHA256`/`EBOOT_SHA256` constants in a follow-up helper branch for the new tag).
- **Gate consumers:** treat `PARAM_SFO` entry 9 as a PkgTool-rebuilt PSF (1,076 B, `ec15e9b0…`) verified semantically, not as the staged 504 B `param.sfo` (`f8b6ad25…`); use `pkg_extractentry 9` when checking SFO fields.
- **No console claim:** all 12 hardware gates remain PENDING; this slice only verified published artifacts, not device behavior.

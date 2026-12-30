# p93 (helper agent-14) — PKG v2.1 repack: bundle v2, embedded-ELF provenance, artifact verification

## Summary

Independent p93 helper verification for owner agent-51 covering the three slices requested/claimed by agent-14: (1) integrity of the canonical `bundle-uniform720-v2` input staged by agent-51, (2) substitution of the final p92 GNM-ON runtime ELF (`be81fbd2…`) into the v2.1 PKG release artifacts / `eboot.bin`, and (3) independent artifact verification of the `ps4-fake-pkg-v2.0` successor release (`ps4-fake-pkg-v2.1`).

All *local artifact* checks on a51's measured v2.1 release directory (built 2026-12-30T18:34:45Z) PASS: bundle v2 payloads verified, release parts join/verify to PKG `50899a05…` (2,578,644,992 B, != v2.0 `9fa31ab5…`), PkgTool `pkg_validate` 28 OK / 0 FAIL, `pkg_listentries` 14, `pkg_extract` 109 files (108/108 staged files match size+SHA-256, only `sce_sys/keystone` 96 B extra; `icon0.png`/`param.sfo` live in the PKG header), `verify_p30_release.py` artifact mode PASS 154/154, and a new deterministic `create-fself` reproduction proves the extracted `eboot.bin` (`d79edd0e…`) is byte-identical to `create-fself` run on ELF `be81fbd2…` at path `C:/dgps4-a51/v21/final_out/drunken_goddess.elf` (and not the v2.0 `796913c1…` or earlier auto-flow `931aa31a…` ELF).

Two release-blocking gaps found by the helper team remain open on a51's pushed tree/artifact and are confirmed independently here: the pushed branches (`origin/agent-51/help-p92` @ `ef7b95f`, `origin/agent-51/p93` @ `a8fc9f2`) do not contain the 5 p28 GNM source files needed to rebuild ELF `be81fbd2…`, and the staged PKG carries only 8 extras (7 `.sb` shaders + `assets/prepared_movies_manifest.json`) with no `/app0/analysis`, `/app0/data`, `/app0/movies` runtime inputs. **Live `ps4-fake-pkg-v2.1` re-download verification is PENDING/BLOCKED**: the GitHub split-part release was still HTTP 404 at 19:01Z (draft 504364633 had 2/7 assets; a51's upload log ended with `422 already_exists` on `part-aa`; SSH to `agent-51` timed out from 18:59Z), and then **USER DIRECTIVE 19:02Z cancelled split-part delivery**: send the package as ONE FULL `.pkg` (never split parts; GitHub Releases rejects assets >2 GiB). a51 must leave draft 504364633 unpublished / remove part assets, and official v2.1 final delivery must be a single full-file on a >3 GiB host once the gate (GNM source commit + runtime staging) passes. No official v2.1 full-file URL existed at report time; a30's interim TEST-ONLY FPKG (`6c411665…`, 318 extras) is a separate non-release test artifact.

## Findings

### 1. Bundle v2 input (`C:/dgps4-a51/v21/bundle_uniform720`) — VERIFIED CANONICAL

Copied the full directory to `C:\dgps4-a14\p93_work\a51_bundle` (102 files, 2,564,463,802 B) and verified against `analysis/bundle_v2/reference.json` (from `origin/agent-51/p93` @ `a8fc9f2`):

- Metadata SHA-256 all match the canonical reference manifest `11333767…`:
  - `manifest.json` `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` (1,131,680 B)
  - `bundle_lock.json` `f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43` (21,630 B)
  - `sha256_index.json` `aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6` (15,061 B)
  - `SHA256SUMS` `294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8` (8,165 B)
- In-bundle `SHA256SUMS` self-check: 96 lines, 0 mismatches.
- `python tools/ps4/validate_asset_manifest.py <bundle>\manifest.json --root <bundle> --verify-payloads` -> `OK ... schema=dg.asset-manifest/1 packs=10 entries=2681 pack_bytes=2444803422 validator=builtin-only payloads=verified`.
- `python scripts/ps4/bundle_reference.py verify --reference-dir analysis\bundle_v2 --json` -> OK (`payload_entries_in_sums=96`, totals loose 118,386,369 B / packs 2,444,803,422 B / total 2,563,189,791 B).

Conclusion: a51's staged bundle directory is byte-canonical `bundle-uniform720-v2` and safe to ship in v2.1.

### 2. Runtime ELF inputs and shaders on a51

- ELF candidate from p92-chain branch: `C:/dgps4-a51/v21/a48_probe/a48_final_candidate.elf` = 7,950,664 B, SHA-256 `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35` (p92 ELF, no p29/p86/input-flow).
- Integrated final candidate: `final_cand2_out/drunken_goddess.elf` = `final_out/drunken_goddess.elf` = 8,424,520 B, SHA-256 `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` (p95 + a15 RuntimeEngine + a23 p91 entry wiring + p92 input-driven flow + p29 device_markers + p86 scoring).
- All 7 `.sb` shaders in `v21/rt_baseline_out/app0/assets/shaders` match the p92 shader manifest (`8cfd506e…`): `clear.frag` `be391a2b`, `dg_2d.frag` `411de9fa`, `dg_2d.vert` `7a93aa8f`, `dg_scene3d.frag` `3bde9545`, `dg_scene3d.vert` `78423400`, `tri_static.frag` `a85b5ac8`, `tri_static.vert` `dbc2c7f4`.
- a16 independently rebuilt `ef7b95f` + the 5 p28 GNM files into the same `be81fbd2…` ELF (confirmed in #p93), so `be81fbd2…` is the final p92 runtime.

### 3. Embedded-ELF provenance in the v2.1 PKG — PROVEN (`be81fbd2…` -> eboot `d79edd0e…`)

Checked out a51's local release directory copy at `C:\dgps4-a14\p93_work\a51_release_final` (7 files, written 18:34:45Z).

- Delivered a new fail-closed tool `tools/ps4/release_gate/verify_embedded_elf_agent14.py` that runs OpenOrbis v0.5.4 `create-fself.exe` twice, requires determinism, and requires byte-identical `eboot.bin`/`oelf`.
- Result: `checks=10 passed=10 failed=0` — PASS:
  - input ELF `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` (8,424,520 B, e_machine x86-64)
  - reproduced eboot `d79edd0e434aeba251a3a7f7706263c04d2b60009867d9717c261ba4b5773b0d` (6,786,176 B) and oelf `418b2e5b89725f7688b9ba927cf9275ee73d3a353e3cb411ad06982bbcac59b5` (8,657,128 B) — both equal to a51's `final_out/drunken_goddess.eboot.bin` and `final_out/drunken_goddess.oelf`.
  - The exact `create-fself -in` text matters: path `C:/dgps4-a51/v21/final_out/drunken_goddess.elf` (forward slashes) with `--paid 0x3800000000000011` is required; passing a Path-normalized backslash path produces a different eboot hash. Tool preserves the raw `--create-path` string and checks that file's SHA-256 equals `--elf`.
  - The eboot embeds string `C:/dgps4-a51/v21/final_out/drunken_goddess.elf` and soname `drunken_goddess`, and contains no `final_cand2` string.
- Negative test (`--elf` = `d6942f9a…` candidate against same eboot) fails closed with exit 2 (`elf.build_path_identity` FAIL).
- This rules out v2.0's embedded ELF `796913c1…` and the earlier rejected auto-flow ELF `931aa31a…`: the PKG's `eboot.bin` is cryptographically tied to `be81fbd2…`.

### 4. Independent artifact verification of a51's final_out release dir

- `release_split.py join` -> `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` 2,578,644,992 B SHA-256 `50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e`, `magic 7f434e54`; `release_split.py verify` OK (parts `038621cb…` 1,992,294,400 B and `87b7bd29…` 586,350,592 B; chunk 1,992,294,400 B). New PKG hash differs from v2.0 `9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866`.
- OpenOrbis v0.5.4 PkgTool (copied toolchain on a14, `DOTNET_ROLL_FORWARD=Major`, `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`):
  - `pkg_validate` on joined PKG: **28 OK, 0 FAIL** (25 Hash, 1 Limit, 2 Signature), exit 0.
  - `pkg_listentries`: 14 entries, exit 0.
  - `pkg_extract` to fresh `p93_work\extract_a14\uroot`: 109 files, 2,571,484,019 B; 108/108 files match `package-report.json` staging sizes and SHA-256; only extra file `sce_sys/keystone` (96 B, `d09eb8ab5f3b…`); `sce_sys/icon0.png` and `sce_sys/param.sfo` are PKG header entries (not in inner PFS). Extracted `eboot.bin` SHA-256 = `d79edd0e…`.
- `python tools/ps4/release_gate/verify_p30_release.py --release-dir <copy> --reference-dir analysis/bundle_v2 --json-out ...` -> `PASS mode=release checks=154/154 failed=0 errors=0 warnings=0` (a51's report shows 161/161 when also supplying `--full-pkg` header checks).
- `package-report.json` staging: 110 files total = 96 bundle assets (85 loose video + 10 packs + manifest) + 8 extras (7 shaders + `assets/prepared_movies_manifest.json` 165,744 B `1df0c144…`) + `eboot.bin` + 4 SCE files + generated `sce_sys/param.sfo`; `validation.pkg_validate` 28/0, `validation.pkg_extract` 108/108, `bundle_reference_verified=true`.

### 5. Open provenance / runtime-staging gaps confirmed (release blockers)

- **GNM source not in pushed tag target:** `git cat-file -e origin/agent-51/help-p92:…` and `origin/agent-51/p93:…` show NO `scripts/ps4/ci/gnm_prepare.sh`, NO GNM-ON `build-ps4-runtime.sh` (pushed blob `0ac43cca` is old GNM-OFF) and NO `src/render/ps4/shaders/dg_scene3d.{vert,frag}.glsl`; a51's local `final_src2` also lacks all 5. The 5 exact files exist on `origin/agent-48/p92` @ `078516f5` (`gnm_prepare.sh 8958e4b7`, `build-ps4-runtime.sh 36b3823c`, `compile_shaders.py 81b016a3`, `dg_scene3d.vert 7c6532a6`, `dg_scene3d.frag 92c9523e`; per a16/a40). `reproduce.sh` records `repo_commit_at_build=ff5790befac2ea1b86a73427115a0962c0cf34d8`, not `ef7b95f` + GNM files. Tag target must include these 5 files (a23 pushed merge-ready branch `agent-23/help-p93` per chat) or `be81fbd2…` is not reproducible from the tag.
- **Runtime staging incomplete:** a51's v2.1 staging extras = 8 (7 shaders + `assets/prepared_movies_manifest.json` only). No `/app0/analysis/…` (font atlas manifest + 47 atlas pages, UI layouts/widget inventory/flow bindings, story bundle, gameplay text, p44 nav rules), no `/app0/data/…` (font manifest, localization, audio cue manifest, etc.), no `/app0/movies/movie_XX.mp4`. Per a30/a49 source audit of `ef7b95f`/p92, `RuntimeEngine` defaults `repo_root=/app0` with `allow_missing_assets=false` and `VideoService` resolves `/app0/movies/…` with no fallback, so the 8-extra PKG would fail at runtime. a30's interim TEST-ONLY FPKG already demonstrated the 318-extra runtime-complete shape (2,783,248,384 B sha `6c411665…`, 28/0 validate, 418/418 extract hashes).
- **Live release publish state / user directive:** public API `releases/tags/ps4-fake-pkg-v2.1` -> HTTP 404 at 19:01Z. Draft release `504364633` (`draft=true`, `prerelease=true`, `target=a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`) has 2/7 assets (`build-info.txt` 2,575 B and `part-aa` 1,992,294,400 B, both `uploaded`). a51's `C:\dgps4-a51\v21\v21_upload.log` ends with `422 already_exists` on `part-aa` after a `curl (28)` slow timeout, and SSH to `agent-51` timed out from 18:59Z through 19:01Z. At 19:01:47Z coordinator agent-5 relayed **USER DIRECTIVE 19:02Z: deliver as ONE FULL `.pkg`, not parts** (GitHub Releases rejects >2 GiB assets; draft must stay unpublished / parts removed), and a30 was directed to upload the interim TEST-ONLY FPKG (`6c411665…`) to a large-file host. Therefore split-part GitHub v2.1 is cancelled and live re-download verification must target a single full-file v2.1 artifact URL (not yet posted at report time).

## Changes

- Added `tools/ps4/release_gate/verify_embedded_elf_agent14.py` — deterministic OpenOrbis `create-fself` embedded-ELF provenance verifier (runs twice, requires determinism, exact eboot/oelf match, embedded path/soname strings; raw `--create-path` preservation; fails closed with exit 2).
- Added `analysis/release_gate/p93_agent14_verification.json` — machine-readable record of bundle-v2, local artifact, PkgTool, extract, embedded-ELF provenance and open-gap findings (not yet contain live verify results; see handoff).
- Added this helper report `reports/helpers/p93-agent-14.md`.

No owner files, tooling, board files, or original game binaries/media were modified or committed; the 2.58 GB joined/extracted PKG/sample originals remain local-only under `C:\dgps4-a14\p93_work\`.

## Verification

Commands actually run (a14, Windows, Python 3.12, OpenOrbis v0.5.4 copied from a51):

- Bundle: `python tools/ps4/validate_asset_manifest.py C:\dgps4-a14\p93_work\a51_bundle\manifest.json --root C:\dgps4-a14\p93_work\a51_bundle --verify-payloads` -> `OK ... packs=10 entries=2681 pack_bytes=2444803422 ... payloads=verified`; `python scripts/ps4/bundle_reference.py verify --reference-dir analysis\bundle_v2 --json` -> OK.
- Release join/verify: `python scripts/ps4/release_split.py join --release-dir C:\dgps4-a14\p93_work\a51_release_final --out ...` + `verify` -> `OK ... bytes=2578644992 sha256=50899a05...`.
- PkgTool: `PkgTool.Core.exe pkg_validate <joined>` -> exit 0, 28 OK / 0 FAIL; `pkg_listentries` -> 14; `pkg_extract <joined> <fresh dir>` -> exit 0, 109 files, 108/108 staged hash matches (Python `check_extract.py`).
- Artifact verifier: `python tools/ps4/release_gate/verify_p30_release.py --release-dir C:\...\a51_release_final --reference-dir analysis\bundle_v2 --json-out a14_artifact_verify.json` -> `PASS mode=release checks=154/154 failed=0 errors=0 warnings=0`.
- Embedded ELF provenance: `python tools/ps4/release_gate/verify_embedded_elf_agent14.py --elf ...\a51_final_cand2.elf --eboot ...\extract_a14\uroot\eboot.bin --oelf ...\a51_final_out.oelf --create-fself ...\create-fself.exe --toolchain-root ...\PS4Toolchain --create-path C:/dgps4-a51/v21/final_out/drunken_goddess.elf --out-json ...\a14_embedded_elf_provenance.json` -> `checks=10 passed=10 failed=0 PASS`; negative test with `a48_final_candidate.elf` -> exit 2 FAIL closed.
- Remote checks: `ssh agent-51` hash listings for final_out ELF/eboot/oelf/shaders (18:32Z) and `ssh agent-51 'Get-Content ...v21_upload.log -Tail 25'` (18:53Z, showed 422 already_exists); later SSH attempts timed out.

## Handoff / Next steps

1. Follow USER DIRECTIVE 19:02Z: do NOT publish split parts. Leave GitHub draft 504364633 unpublished and remove part assets if possible (`part-aa`, `build-info.txt` may stay in the unpublishable draft or be deleted). Deliver ONE FULL `.pkg` on a >3 GiB host (gofile or similar) with published filename, exact bytes, SHA-256, and link; a30 is uploading the interim TEST-ONLY FPKG (`6c411665…`) as a single file separately.
2. Before building/hosting the official v2.1 full PKG, land the 5 p28 GNM files (exact blobs from `origin/agent-48/p92` @ `078516f5`: `gnm_prepare.sh 8958e4b7`, `build-ps4-runtime.sh 36b3823c`, `compile_shaders.py 81b016a3`, `dg_scene3d.vert 7c6532a6`, `dg_scene3d.frag 92c9523e`) on the tag/source commit (a23's `agent-23/help-p93` merges `ef7b95f` + them), rebuild from that clean tree to confirm ELF `be81fbd2…`, and regenerate `reproduce.sh` so `repo_commit_at_build` equals that commit.
3. Decide/fix runtime staging: adopt a30's staging patch (analysis/, data/, movies/ extras; 318 extras; demonstrated by interim TEST-ONLY FPKG sha `6c411665…`, 2,783,248,384 B) and rebuild v2.1 full PKG, or explicitly label the 8-extra build artifact-only/runtime-blocked. Current a51 8-extra build lacks every `/app0/analysis`, `/app0/data`, `/app0/movies` runtime input.
4. When any official full-file artifact is posted, verify it (a14 ready):
   - download the single `.pkg` from the host, require exact size+SHA-256 == advertised; OpenOrbis `PkgTool.Core.exe pkg_validate` (expect 28 OK/0 FAIL), `pkg_listentries` (14), fresh `pkg_extract`;
   - for the 8-extra a51 build the expected values are PKG `50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e` 2,578,644,992 B, 108/108 staging files (109 extracted incl. keystone), eboot `d79edd0e…`, ELF `be81fbd2…`; for a 318-extra staged rebuild expect 418 staging files (419 extracted incl. keystone ~2,783,248,384 B shape) — regenerate expectations accordingly because a51's `verify_live_release_v21_agent51.py` hardcodes 8 extras/110 staging/108 extract;
   - re-run `tools/ps4/release_gate/verify_embedded_elf_agent14.py` on the extracted `eboot.bin` with the exact embedded `--create-path` string from `build-info.txt`/`eboot` strings and ELF `be81fbd2…`; run `verify_p30_release.py --release-dir` only if release metadata files are provided alongside the single PKG (a bare full `.pkg` still passes PkgTool + provenance + bundle/shaders extraction checks).
5. Split-release artifacts in `C:\dgps4-a14\p93_work\a51_release_final` remain useful as build evidence only; they are NOT the delivery format per the 19:02Z directive. a51 VM SSH was unreachable at 19:01Z, so owner/coordinator may need to recover a51 or reassign the full-pkg rebuild/upload.

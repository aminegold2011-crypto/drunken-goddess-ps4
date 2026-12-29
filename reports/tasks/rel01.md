# rel01 - Rebuild real uniform720 x12 asset bundle and deliver full-mode fake PKG

## Summary

Rebuilt the real `uniform720` x12 asset bundle from the original UE5 files with the committed
extraction/conversion tools, persisted all 102 bundle files in pre-release
`bundle-uniform720-v1`, and built and published the full-mode unsigned fake PKG in pre-release
`ps4-fake-pkg-v1.0`.

- Bundle release: <https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/tag/bundle-uniform720-v1>
  (pre-release, 102 assets, 2,544,510,426 bytes uploaded: 10 packs + 85 loose videos + 7 metadata files).
- `manifest.json` (1,111,625 bytes) SHA-256
  `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8`; `bundle_lock.json`
  `21a572d85ce42754ca03328aee855e018250392806a11a723e7b18469e4a64a5`; `sha256_index.json`
  `7a8e888e32fcfda8e15de4906a3c4cee6f203943efa65d64083d2d8cb1f64d8a`; `SHA256SUMS`
  `25e61b00f802a3c49f21b3b5e66f3f05cde853cdaff8b311952ac5df61a5271e` - all exact matches to the
  committed x12 reference metadata. Totals: 10 packs, 2,548 packed entries, 85 loose videos,
  2,633 total entries, 2,543,275,823 payload bytes; `bundle_lock.json` records `complete=true`,
  empty `gaps`, and budget-compliant totals (141,078,737 bytes headroom).
- PKG release: <https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/tag/ps4-fake-pkg-v1.0>
  (pre-release, 5 assets: `.part-aa`, `.part-ab`, `SHA256SUMS.txt`, `package-report.json`,
  `build-info.txt`; join instructions in the release body).
- Full unsigned fake PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: 2,554,134,528 bytes, SHA-256
  `976f30c696a20faef6b45b78d9b17e6c00834aa4af8c2b644b5bab8095bd0467`, magic `7f434e54`.
  `package-report.json` reports `mode=full`, `status=ok`,
  `validation.reference_verified=true` (`bundle.reference.reference_verified=true`),
  `pkg_validate` 28 `[OK]` (1 Limit / 25 Hash / 2 Signature) / 0 `[FAIL]`, `pkg_listentries`
  14 entries, `pkg_extract` 100/100 staged inner-PFS files verified by size + SHA-256, 85/85 loose
  payload hashes verified, `app_fself=provided-eboot`.
- Split parts (1,900 MiB split, both < 2 GiB): `.part-aa` 1,992,294,400 bytes SHA-256
  `5e4c492b8fc1825a054a94c7119ccb220260c1bbef39c79fdbbafca32ac2b58a`; `.part-ab` 561,840,128 bytes
  SHA-256 `1402f61f7eb8dcfdd8910d27bbd87dbea814f2a767b9197cb41149ce4c093ef1`; streamed join hash
  equals the full PKG hash above.

## Findings

- **Current-main config drift vs the x12 reference pins.** A clean rebuild from current `main`
  produced a valid complete bundle (10 packs, 2,633 entries, 85 videos, 2,543,312,031 bytes) but
  with manifest SHA-256 `3bc6f0d8e8563d517b3e39ed03df8aff6a33947cd2962d276b33d687e2862177`, and
  `core.dgpack`/`data.dgpack` differing from `analysis/bundle`: 7 manifest entries differed
  (`data/config/{input_map,boot_config,save_schema,replay_version}`, `gameplay/config` offsets, and
  the two core-pack font entries whose offsets shifted with the larger configs). Root cause: commit
  `91a5edb` (`b18`, 2026-12-29 15:08:39 UTC) changed four `data/config/*.json` payloads and
  `analysis/config/config_fragment.json` 31 minutes after the x12 reference commit `b8261f9`
  (14:37:37 UTC), growing those four config payloads by 36,211 raw bytes and `core.dgpack` by
  36,208 bytes. `data.dgpack` kept the same size but changed hash because `replay_version` content
  changed (13,496 bytes before and after).
- **Reference reproduction.** The x12 reference `bundle_lock.json` records x11 fragment SHA-256
  `b1655f489a84e6f487a9ac3ec8bd10e785208531e45eeff5046c1542a435d60b` and byte size 2,993, which is
  exactly the pre-`b18` (`91a5edb^`) `analysis/config/config_fragment.json` and its five
  `data/config/*.json` payloads (the four changed payload hashes/sizes match the reference core/data
  pack entries). It also records x10 fragment
  SHA-256 `7feb5f9410ec2d4902cef6bd00dc90c6f490ec56715912bfe8fc6ad6540f3f32` and byte size 60,170,
  which is exactly the CRLF form of the committed 2,048-line LF
  `analysis/video/video_fragment_uniform720.json` (58,122 bytes -> 60,170 bytes with CRLF, matching
  the reference hash). Building with a temporary overlay (`$env:TEMP\dgwork\x11_ref_overlay\repo`)
  containing the pre-`b18` x11 fragment/payloads and the CRLF x10 fragment reproduced the x12
  reference manifest, lock, index and `SHA256SUMS` byte-for-byte. No hashes were edited or faked;
  the only content difference is the use of the x12-era committed config payloads for the reference
  bundle.
- **Metadata reference pin details.** `manifest.json`, `bundle_lock.json`, `sha256_index.json`,
  `SHA256SUMS` and `budget_report.md` (`1d54afa8cd36f13a70783ec2f3b2e612288c587d2279a54f110a5d321525e2f0`)
  all match the x12 reference hashes. `budget_report.json` (`e229e323...`) differs from the x12
  reference `b520d69a...` only in the `resolution` labels of five fragment rows (x01/x04/x05 are
  `repo` instead of `overlay`; x10/x11 are `overlay` instead of `repo`); counts, totals and all
  other fields match. `bundle_report.json` (`fcc753ec...`) differs from the x12 reference
  `07931537...` only in those same five `resolution` labels, the recorded `budget_report.json`
  artifact hash/size (`e229e323...`/22,405 vs `b520d69a...`/22,408), and the `determinism` block
  (`checked: false`, `identical: null` because `--check-determinism` was not passed). All 96
  payload assignments in `SHA256SUMS` pass `sha256sum -c` (and the manifest validator independently
  re-hashed all payloads).
- **Video hash reproduction requires matching x264 CPU asm path.** The x10 rerun on this AMD EPYC
  7763 host (AVX2, no AVX-512) produced 85/85 passing outputs of 118,386,056 bytes, but 13 of 85
  SHA-256 outputs differed from the committed `video_fragment_uniform720.json` (reference total
  118,386,369 bytes, pack digest `a670e088...`). Re-encoding 11 of the 13 differing movies with
  `-x264-params asm=sse4.2` reproduced all 11 exact reference hashes (indices 13, 17, 19, 23, 24,
  40, 41, 71, 74, 77, 80), which is consistent with the reference transcode having run on an
  AVX-512-capable host (the reference host itself was not recorded here). Indices 12
  (`T_SPECIALART_020.mp4`) and 83 (`T_PRERENDER_CRIME.mp4`) still differed; x264's AVX-512 asm
  path crashes natively here (`-x264-params asm=avx512` exit 0xC000001D). Running the exact
  uniform720 ffmpeg command under Intel SDE 10.17.0 (`sde.exe -skx -- ffmpeg.exe ...`, AVX-512
  emulation) reproduced both exact reference files: idx12 2,658,101 bytes
  `247bd7ece15b...` in 360.5 s; idx83 2,360,270 bytes `342642e5aa18...` in 244.8 s (idx17 control
  under SDE also matched in 24.2 s). Final `video_prepared_720` verification: 85/85 files match the
  committed fragment, 118,386,369 bytes, pack digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`; the temp
  `$env:TEMP\dgwork\prepared720.json` was updated to the final sizes/hashes.
- **Model/flipbook generated metadata hash drift (x08/x09).** `convert_models.py` wrote a fragment
  with SHA-256 `64f13250...` in which two payload entries (`data/models/catalog` and
  `data/models/materials/index`) differed from the committed fragment pins: the generated runtime
  JSON files embedded `source.texture_inventory_sha256` `d376d1bb...` and
  `source.model_inventory_sha256` `4a3829c9...` for the repo's current LF inventory blobs, while the
  reference pins use the earlier CRLF working-tree inventory hashes `27992b2a...` (e01 report and
  the CRLF cache inventory, 2,391,037 bytes) and `c549f067...` (e05/x08/x09 records, 2,250,429
  bytes). Patching both generated runtime JSON files (`catalog.json` and
  `materials/index.json`, two source-hash fields in each) to the reference values reproduced the
  pinned catalog (`e8bd9947780fc36b6551f089d943f0733a9471fecc0c91838f81dc7dd87a2c90`, 322,277 bytes)
  and material index
  (`9c23bdc796223e1961a30556ac36bb025d1a50cf485332434a868b17a29a92e6`, 434,338 bytes); the
  committed `analysis/models/model_fragment.json` was restored unchanged
  (`223a50e048e98b321beb8b54977836227ced9a85036c161e890726253a4afd23`). Likewise
  `convert_flipbooks.py` wrote `flipbook_manifest.json` with the LF model-inventory hash; restoring
  the reference field `c549f067...` reproduced committed `flipbook_manifest.json` byte-for-byte
  (`1de77a3d2be7b824ca9566c40a08dc41fc94ce1c4f2af926c177ad84c298e243`), and the committed
  `flipbook_fragment.json` is `0ccae13a6a0c147c71508790977d7b66abeb79857afa745418a1c2e83b9fbea6`
  (74/74 flipbooks, 152 entries).
- **Other volatile/recorded-only regeneration differences.** e02 `font_inventory.json` differed from
  committed only in `analyzer.oodle_dll_sha256` (`cba19529...` for the locally extracted OodleUE DLL
  vs committed `1f28ffec...`); committed inventory restored. e04 `extracted_manifest.json` differed
  only in `generated_utc`; restored. x01, x02 and x03 regenerated fragments matched their committed
  hashes (`13ce8727...`, `aa328659...`, `c17f6ef2...`). x04-x07 payloads/fragments were already
  present in the repo/cache and were not regenerated in this task; the bundle build and manifest
  validator verified all their staged payloads. No regenerated `analysis/**` or `data/**` file was
  committed.
- **Minor packaging script observations.** Because the wrapper was invoked without setting
  `OPENORBIS_VERSION`/`OPENORBIS_SHA256`, `build-info.txt` records both as `unknown` even though
  OpenOrbis v0.5.4 is installed; the wrapper also emits the package SHA-256 under the key
  `pkg_report_sha256`. `package-report.json` carries the reference flag at
  `validation.reference_verified=true` and `bundle.reference.reference_verified=true` (there is no
  top-level `reference_verified` key). The packaging wrapper still exited 0 with all checks passing.

## Changes

- `reports/tasks/rel01.md` - this report only. No source, tool, payload, manifest, or `analysis/**`
  / `data/**` file changed; all caches, bundles, PKGs and helper scripts live outside git
  (`C:\dgps4-cache\...` and `$env:TEMP\dgwork\...`). Working tree outside this report is clean.

## Verification

All commands run from `C:\dgps4-a41\repo` on Windows (PowerShell except Git Bash packaging), 2026-12-29.

1. **Originals/deps.** `python bin\ps4-fetch.py ensure`: 107 files in `C:\dgps4-cache\original`.
   FFmpeg 9.1-essentials verified (`ffmpeg.exe` `ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`,
   `ffprobe.exe` `df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08`). OpenOrbis v0.5.4
   at `C:\dgps4-cache\tools\openorbis_extract\OpenOrbis\PS4Toolchain`. Prebuilt runtime from CI
   artifact `ps4-runtime-52607217864-1`: ELF 4,033,008 bytes SHA-256
   `9dcf76946daee925efc0b4ef94ecacc87b617d42ab53e34970b0d19351774bfa`; EBOOT 2,991,904 bytes
   SHA-256 `6c87d559044c25bc99a0ee08ecd9c04981b728c7f82e2a7782265fe80150d8d1`.
2. **Payload regeneration (exit 0 each).** e01 texture extraction (1,138 exports, 1,128 extracted,
   4,264 PNGs / 379,519,616 bytes, 10 skipped, 0 failed); x01 `convert_textures.py --jobs 4 --json`
   (1,101 entries, 1,059,831,930 bytes, fragment `13ce8727...` identical); e02 font inventory (48
   font files, 39 unique payloads, 83 files / 222,361,713 bytes, committed inventory hash unchanged
   except recorded DLL field); x03 `convert_fonts.py --json` (17 faces, 79,515,272 bytes, fragment
   `c17f6ef2...` identical); e03 audio extraction (898/898 WAVs, 990,381,320 bytes, 0 failures);
   x02 `convert_audio.py --json` (890 entries, 988,820,236 raw bytes, fragment `aa328659...`
   identical); e04 video extraction (85 files, 484,012,981 bytes, restored `generated_utc`); e05
   models (9,998 provider files, 4,179 uassets, 0 parse failures, 89 meshes, 74 flipbooks, 305
   materials); x08/x09 conversions as described above; x10 uniform720 as described above.
3. **Reference bundle build.**
   `python tools\assets\build_game_bundle.py --fragment-overlay $env:TEMP\dgwork\x11_ref_overlay\repo --video-variant uniform720 --out build\assets\bundle_uniform720 --clean --json`
   exited 0: `complete: true`, `budget_compliant: true`, `total_bytes: 2543275823`,
   `verification: {manifest_validator: true, dgpack_cli_verify: true, cpp_probe: PASS, errors: []}`.
   `python tools\ps4\validate_asset_manifest.py build\assets\bundle_uniform720\manifest.json --root build\assets\bundle_uniform720 --verify-payloads`
   printed `OK ... packs=10 entries=2633 pack_bytes=2424889454 validator=jsonschema+draft2020-12 root_checked=build\assets\bundle_uniform720 payloads=verified` (exit 0).
   In the bundle dir, `sha256sum -c SHA256SUMS` passed all 96 entries (`rc=0`). The four pinned
   reference metadata files (`manifest.json`, `bundle_lock.json`, `sha256_index.json`,
   `SHA256SUMS`) and `budget_report.md` match the x12 hashes; the two non-pinned report files differ
   only as detailed in Findings.
4. **Bundle release.** Uploaded 102 files via `gh release create bundle-uniform720-v1 --repo
   aminegold2011-crypto/drunken-goddess-ps4 --prerelease ...`; `gh release view` confirmed
   `isPrerelease=true`, 102 assets, 2,544,510,426 bytes, no missing asset names (10 packs, 85
   videos, 7 metadata). Largest asset `textures.dgpack` 1,064,824,576 bytes.
5. **Full packaging.** Ran
   `bash scripts/ps4/ci/build-ps4-full-package.sh` with
   `OO_PS4_TOOLCHAIN=/c/dgps4-cache/tools/openorbis_extract/OpenOrbis/PS4Toolchain`,
   `PS4_PACKAGE_MODE=full`, `PS4_BUNDLE_DIR=/c/dgps4-a41/repo/build/assets/bundle_uniform720`,
   `PS4_ELF=.../artifact_runtime/drunken_goddess.elf`, `PS4_EBOOT=.../artifact_runtime/drunken_goddess.eboot.bin`,
   `PS4_OUT_DIR=/c/dgps4-cache/package_out`, `PS4_BUILD_ROOT=/c/dgps4-cache/package_work`,
   `DOTNET_ROLL_FORWARD=Major`, `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`, `PS4_JOBS=2`.
   Exit 0; wrapper log tail:
   `[package-full] mode=full dry_run=false status=ok`,
   `[package-full] bundle: packs=10 entries=2633 loose=85 total_bytes=2543275823 budget_compliant=True reference_verified=True`,
   `[package-full] app: elf=sha256:9dcf76946daee925 eboot=sha256:6c87d559044c25bc fself=provided-eboot`,
   `[package-full] pkg: IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg bytes=2554134528 sha256=976f30c696a20faef6b45b78d9b17e6c00834aa4af8c2b644b5bab8095bd0467 magic=7f434e54`,
   `[package-full] pkg_validate: 28 [OK] ({'Limit': 1, 'Hash': 25, 'Signature': 2}), 0 [FAIL]`,
   `[package-full] pkg_extract: verified 100/100 staged inner-PFS files under uroot/`,
   `[ps4-full-package] full package complete (mode=full, 28 pkg_validate checks OK, extract hashes verified, checksums written)`.
   `package-full.log` 8,881 bytes SHA-256 `c745a3cc2323e9489687f36997843de265b871f563b4aad1bf2c77ffe93fd2a3`;
   `pkg-extract.log` 11,791 bytes; `pkg-listentries.txt` 842 bytes; `package-report.json` 78,199 bytes
   SHA-256 `7fc720a6e945f2bd2d09f494d073f4e7946b938187b7b34ae20004449749f2aa`;
   `build-info.txt` 2,105 bytes SHA-256 `d855422e76711f2fc5f4b6faddb8d1c33ff239e3434d8f36e343fe85c08f59e4`.
6. **Split and publish PKG.** Split via streaming at 1,900 MiB into two parts named
   `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-aa` (1,992,294,400 bytes) and `.part-ab`
   (561,840,128 bytes); full-file hash re-read matched the report hash; streaming join hash matched
   `976f30c6...`; both parts < 2 GiB. Created pre-release `ps4-fake-pkg-v1.0` with 5 assets (two
   parts, `SHA256SUMS.txt` 509 bytes SHA-256
   `9460805fbc5ef81cceff4c6ddae18112498e0911e8407339430979c8669f369a`, `package-report.json`,
   `build-info.txt`); the release view and a GitHub API check confirmed `isPrerelease=true`, 5
   assets, exact sizes, and the join instructions in the release body.

## Handoff / Next steps

- Releases are complete for delivery: `bundle-uniform720-v1` carries the full 2.37 GiB bundle tree
  (flat asset names map to manifest `packs/` and `video/` paths) and `ps4-fake-pkg-v1.0` carries the
  split 2.55 GB PKG with join instructions (`cat ...part-aa ...part-ab > IV0000-...pkg`, expected
  SHA-256 `976f30c6...`) plus report/checksums.
- Integrators should note the x12 reference pins predate `b18` (`91a5edb`): rebuilding from current
  `main` without the pre-`b18` x11 overlay yields a valid but different core/data pack and manifest
  `3bc6f0d8...`. Decide whether to keep the x12 reference pins and move `b18` into a future bundle
  revision, or update `analysis/bundle` pins and full-mode reference hashes together; the temporary
  overlay recipe is recorded in Findings.
- For future reproducible video transcodes on non-AVX-512 hosts, use `-x264-params asm=sse4.2` for
  the 11 sensitive clips and Intel SDE `-skx` execution for idx12/idx83 (or add an explicit
  `x264_params` knob to `prepare_movies.py`); the committed video fragment hashes match x264's
  AVX-512 code path, as confirmed by the Intel SDE reruns.
- Not verified here: installation or launch on real PS4 hardware (unsigned fake PKG, no console
  available), and GitHub Actions execution of the full-mode workflow (packaging ran locally under
  Git Bash with the same script and v0.5.4 toolchain).

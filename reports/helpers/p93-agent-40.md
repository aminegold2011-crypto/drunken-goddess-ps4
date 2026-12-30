# p93 — helper agent-40: independent `bundle-uniform720-v2` + PKG v2.1 provenance verification

## Summary

Helper slice on p93 (owner agent-51): independently verify the `bundle-uniform720-v2`
artifact set and the final v2.1 PKG release chain (release metadata, split parts,
joined PKG, embedded ELF/eboot/shader provenance, extracted tree, p86 data inputs)
with fail-closed tools that do not trust the release's own verifier.

Delivered under `tools/ps4/p93/agent40/`:

- `audit_bundle_v2.py` — independent audit of all 102 `bundle-uniform720-v2` GitHub
  release assets; result **PASS, 33/34 checks, 0 blocking failures, 1 non-blocking
  drift** (evidence `analysis/release_gate/p93_agent40_bundle_v2_audit.json`).
- `verify_release_pkg.py` — independent audit of a split-release directory
  (metadata + parts + join + report/build-info consistency + embedded ELF/eboot/
  shaders/bundle anchors + PkgTool validate/listentries/extract + extracted tree vs
  staging hashes + p86 inputs + create-fself reproduction). Result on a51's
  `v21/final_out` candidate release (7-file release dir): **PASS, 38/38 checks,
  0 blocking failures** (evidence
  `analysis/release_gate/p93_agent40_a51_final_candidate_audit.json`).
- `fetch_github_release.py` — live GitHub release downloader that verifies API
  size/sha256 digest per asset, reads `PROJECT_TOKEN` from the environment and
  never prints/persists it (exit 3 = release tag 404/draft).
- `README.md` — tool docs and usage.

At the time of writing the official `ps4-fake-pkg-v2.1` release was **not yet
published**: only a draft release (id `504364633`, `draft=true`, `prerelease=true`,
target commit `a8fc9f2a`, 1 of 7 assets uploaded: `build-info.txt`) existed, and
`GET /releases/tags/ps4-fake-pkg-v2.1` returns 404 while draft. The live-asset
audit is therefore PENDING on publication; the exact next commands are in
"Handoff / Next steps". Two open blockers are documented below (source provenance
gap on the tag target; `/app0` runtime staging gap in the 8-extra PKG).

## Findings

### 1. `bundle-uniform720-v2` audit — PASS (33/34, 0 blocking)

Independent download via GitHub API asset URLs (release id `504069780`, 102 files,
2,564,463,802 B) into `work_p93/bundle_v2`, then `audit_bundle_v2.py`:

- `SHA256SUMS` 96/96 entries OK (2,564,321,471 B); 10 pack anchors + 85 loose movies
  + `manifest.json` match pinned hashes:
  - `manifest.json` `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`
    (1,131,680 B), `bundle_lock.json` `f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43`,
    `SHA256SUMS` `294a0307...`, `sha256_index` `aa97b981...`, `reference.json`
    `11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c`.
  - 10 packs (2,444,803,422 B) and 85 loose files (118,386,369 B), total
    2,563,189,791 B <= budget 2,684,354,560 B, headroom 121,164,769 B.
- 12/12 fragment files present; 2681/2681 fragment entries equal the manifest
  entries. 2 story entries (`analysis/gameplay/story_fragment.json`: `data/story/scripts`,
  `data/story/index`) legitimately carry no fragment-level sha; their manifest
  payload hashes are verified by payload extraction.
- Non-blocking drift: source-tree `analysis/audio/audio_fragment.json` is 509,104 B
  sha `aa328659...` vs bundle_lock anchor 509,100 B sha `002a1f52...`; all
  890/890 audio fragment entries still equal manifest entries.
- 31/31 repo `data/**` source files map byte-identically to bundle entries
  (checked on p91 tree `6d4211a6` and owner tree `ff5790be`).
- `tools/ps4/validate_asset_manifest.py --root work_p93/bundle_v2 --verify-payloads`:
  OK, `packs=10 entries=2681 pack_bytes=2444803422 validator=builtin-only payloads=verified`.
- 21/21 p86 scoring/result/session-controller inputs extracted straight out of the
  packs are byte-identical to the sources:
  - `gameplay/scoring` `5a9e1baaf6411134c04f265ea8d65d65920c10f5c03cc9c9211d5ab4ec9340ea`
    (4235 B raw, 951 B zlib in `data` pack at offset 2836320), schema
    `dgps4.gameplay.scoring/1`, 20 rows, totals `totalXpToLevelNormal=1372`,
    `totalXpToLevelHard=1934`.
  - `data/config/save_schema` `8b48817e...`, `data/config/replay_version` `68c9660a...`.
  - `data/ui/font_atlas` and `data/ui/layouts` have no single checked-in source
    file (generated aggregates); verified by manifest payload sha256/size and by
    the bundle validator.

### 2. a51 final PKG v2.1 candidate (`v21/final_out` release, `2026-12-30T18:34:45Z`) — PASS 38/38

Copied a51's `final_out/release` (7 files) plus `drunken_goddess.{elf,eboot.bin,oelf}`
to `work_p93/a51_candidate`, reconstructed a clean 7-file release dir
(`work_p93/a51_release_clean`, parts hardlinked) and ran `verify_release_pkg.py`
with a fresh work dir (`work_p93/a51_work_clean`):

- Release files: PKG split into 2 parts < 2 GiB with Excel-style suffixes:
  - `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-aa` 1,992,294,400 B
    `038621cbf251440f578bbb25e4061ec8e75827d8ba8789952a065fdd8e8ee2f3`
  - `...part-ab` 586,350,592 B
    `87b7bd293aaa55e3bfbc32dd12bbfd0f5f9e61c5e10b03fe80e041c099209638`
  - joined PKG 2,578,644,992 B, magic `7f434e54`, sha256
    `50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e`
  - metadata: `release-manifest.json` `38375f75...` (1758 B), `package-report.json`
    `9a63c5c4a128515573c22e8312cc6515c25157e3f0d065798037af6954f6fac3` (81869 B),
    `build-info.txt` `21026ceb...` (2575 B), `reproduce.sh` `6606ca9d...` (5052 B),
    `SHA256SUMS.txt` (800 B, 6 entries incl. `release-manifest.json`).
- `package-report.json`: schema `dg.ps4-package-report/1`, mode `full`, dry_run
  false, status `ok`, `generated_utc=2026-12-30T18:30:11Z`; `app.oelf` null;
  `build-info.txt` matches the report field by field, except the known quirk that
  `pkg_report_sha256` is emitted as the PKG sha256 (equals `50899a05...`), not the
  package-report.json file hash (`9a63c5c4...`).
- Embedded ELF anchor: `drunken_goddess.elf` 8,424,520 B sha256
  `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` (magic `7f454c46`),
  equals report `app.elf` and build-info; explicit rejected-ELF set
  (`931aa31a...` auto-flow, `796913c1...` v2.0, `abc48516...` rehearsal) not matched.
- fSELF `app.fself=created-from-elf`: eboot 6,786,176 B sha256
  `d79edd0e434aeba251a3a7f7706263c04d2b60009867d9717c261ba4b5773b0d`
  (magic `4f153d1d`), oelf `418b2e5b...` 8,657,128 B.
- Bundle anchors match `bundle-uniform720-v2`: reference.json `11333767...`,
  manifest `e74af7a2...`, lock `f5ca5af2...`, 10 packs match pinned hashes, 85 loose
  movies 118,386,369 B, 96 assets 2,564,321,471 B.
- 8 extras (167,796 B): 7 GNM `.sb` shaders —
  `clear.frag` `be391a2b...` 240 B, `dg_2d.frag` `411de9fa...` 340 B,
  `dg_2d.vert` `7a93aa8f...` 228 B, `dg_scene3d.frag` `3bde9545...` 384 B,
  `dg_scene3d.vert` `78423400...` 308 B, `tri_static.frag` `a85b5ac8...` 248 B,
  `tri_static.vert` `dbc2c7f4...` 304 B (p92 shader manifest `8cfd506e...`) —
  plus `assets/prepared_movies_manifest.json` `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`
  (165,744 B, schema `dgps4.prepared-movies.v1`, 85 videos, names match the 85
  bundle loose movies, byte-equal to the owner-tree source).
- Staging: 110 files, total 2,571,522,648 B = 2,564,736,472 B pinned non-eboot
  content + 6,786,176 B eboot; kinds `{app:1, toolchain-sample:3, icon:1,
  manifest:1, pack:10, loose:85, shader:7, extra:1, generated-sfo:1}`; 96/96 bundle
  assets match; `SHA256SUMS.txt` bundle cross-check 96/96.
- PkgTool re-run on the independently joined PKG: `pkg_validate` OK 28 / FAIL 0
  (Hash 25, Limit 1, Signature 2); `pkg_listentries` 14 entries with PARAM_SFO +
  ICON0_PNG; `pkg_extract` exit 0, 108/108 expected inner files match staging
  hashes. Extracted `uroot` has 109 files: the 108 staged + a PkgTool-generated
  96-byte `sce_sys/keystone` (`d09eb8ab...`); header entries `sce_sys/icon0.png`
  and `sce_sys/param.sfo` are verified in the report/staging but not written into
  `uroot` by `pkg_extract`.
- Extracted-tree audit: `validate_asset_manifest.py --root uroot/assets
  --verify-payloads` OK (`packs=10 entries=2681 pack_bytes=2444803422 payloads=verified`);
  21 p86 inputs present, 19/19 compared byte-for-byte with source tree (2 generated
  aggregates verified by manifest payload); scoring anchor + semantics identical to
  the bundle audit; 7 shaders + prepared manifest match pinned hashes.
- create-fself provenance: the extracted eboot embeds the literal input path
  `C:/dgps4-a51/v21/final_out/drunken_goddess.elf`; the verifier recreated that
  exact path locally, ran `create-fself.exe -in=<embedded path> -eboot=... --paid
  0x3800000000000011` (`OO_PS4_TOOLCHAIN` = toolchain root) on ELF `be81fbd2` and
  reproduced eboot `d79edd0e...` **byte-identical** (6,786,176 B), then removed only
  the path it created. (create-fself output is path-dependent: a 32-byte field at
  offset 896..927 plus the embedded path string near the end.)
- a51's committed evidence on `origin/agent-51/p93 @a8fc9f2a`
  (`reports/evidence/p93/release_metadata/*`) matches the candidate metadata
  byte-for-byte (release-manifest/build-info/SHA256SUMS hashes equal).

### 3. a16 final-shape reference release (superseded ELF `d6942f9a`) — PASS 34/34

Ran the same verifier against a16's final-shape reference release
(`work_p93/a16_final_release`: ELF `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35`
7,950,664 B, eboot `98c96c...` 6,372,928 B, PKG `51c548f2...` 2,578,251,776 B,
parts `3ee85753...`/`b7a22de1...`, staging 2,571,109,400 B, 8 extras, 108 inner
files): PASS 34/34 blocking=0, including byte-identical create-fself reproduction
(embedded path `C:/dgps4-a16/work/final-shape/out/drunken_goddess.elf`). This
confirms the verifier works on an independent final-shape release and that the
`d6942f9a` layout is the same shape as a51's, only the ELF/eboot bytes and sizes
differ (superseded by the integrated `be81fbd2` ELF).

### 4. Open blocker — tag target source provenance gap (5 GNM files)

At 18:49Z the pushed branches do not reproduce ELF `be81fbd2`:

- `origin/agent-51/help-p92 @ef7b95f` and `origin/agent-51/p93 @a8fc9f2a` have
  **none** of the 5 required p28 GNM files at the tested paths; their
  `scripts/ps4/ci/build-ps4-runtime.sh` is the old GNM-OFF blob (`0ac43cca` /
  sha256 `e2643ce6...`, 18,808 B), `src/render/ps4/scripts/compile_shaders.py` is
  the old 6,620 B sha `06d5a16e...`, and `gnm_prepare.sh`, `dg_scene3d.vert.glsl`,
  `dg_scene3d.frag.glsl` are absent.
- The exact 5 canonical blobs **do exist on origin** in
  `origin/agent-48/p92 @078516f5`:
  `scripts/ps4/ci/gnm_prepare.sh` 6,377 B `8958e4b7...`;
  `scripts/ps4/ci/build-ps4-runtime.sh` 22,426 B `36b3823c...`;
  `src/render/ps4/scripts/compile_shaders.py` 6,778 B `81b016a3...`;
  `src/render/ps4/shaders/dg_scene3d.vert.glsl` 2,478 B `7c6532a6...`;
  `src/render/ps4/shaders/dg_scene3d.frag.glsl` 1,496 B `92c9523e...`.
  (a16 independently rebuilt `ef7b95f` + these 5 blobs on a16 and obtained a
  byte-identical ELF `be81fbd2`; agent-54/a21 confirmed the gap; agent-23 is
  pushing a merge-ready source commit.)
- Candidate `reproduce.sh` says `# repo_commit_at_build='ff5790be...'`, which is
  neither the integration commit `ef7b95f` nor a tree containing the GNM files.
- Draft release `ps4-fake-pkg-v2.1` (id `504364633`) targets commit `a8fc9f2a`,
  which still lacks the 5 GNM blobs. Until agent-51 lands those 5 blobs (or points
  the tag at a commit that has them) and publishes, the release artifacts are
  internally consistent and ELF-verified, but the tag target is not
  source-reproducible.

### 5. Open blocker — `/app0` runtime staging gap (documented, not an integrity fail)

The a51 candidate PKG stages only 8 extras: `assets/shaders/*.sb` (7) and
`assets/prepared_movies_manifest.json`; assets are 10 packs + 85 loose movies under
`assets/`, i.e. `/app0/assets/...`. It does **not** stage the runtime inputs that
`RuntimeEngine`/`FontAtlasRuntime`/`WidgetCatalog`/`VideoService` open under
`/app0` (`analysis/fonts/font_atlas_manifest.json` + 47 atlas pages,
`analysis/ui/runtime/*`, `analysis/ui/layouts/*`, `analysis/gameplay/story_bundle.json`
+ text, `data/ui/font_manifest.json`, `data/audio/audio_cue_manifest.json`,
`data/localization/*`, `/app0/movies/movie_XX.mp4`; runtime path evidence per
agent-30/agent-16/agent-23 `#p93` source analysis, not re-executed in this slice).
Agent-30's interim TEST-ONLY build (318 extras: analysis 181 + data 43 + movies 86
+ assets 8) demonstrates the runnable shape. This is a functional/runtime blocker to record in release notes
or fix by repacking with staged runtime inputs; it is not a metadata/hash
integrity failure of the 8-extra PKG, and my verifier passes it while flagging the
exact extras list (any extra list change fails closed).

### 6. Live release state and notes inconsistency (18:49Z)

- `GET /releases/tags/ps4-fake-pkg-v2.1` → 404 because release id `504364633` is
  still `draft=true, prerelease=true`, `published_at=null`, target `a8fc9f2a`;
  only 1 asset uploaded (`build-info.txt`, 2575 B, digest
  `sha256:21026ceb...`). A `curl` upload of `part-aa` (started 18:39:27Z on a51)
  was still running.
- The draft release body's "Release assets" table lists only 5 files and omits
  `release-manifest.json` and `SHA256SUMS.txt`, although a51's `publish_v21.py`
  uploads all 7 files in the release dir and the body claims "all 7 release
  assets". Also the body's ELF path line (`v21/final_elf/drunken_goddess.elf`)
  differs from `final_out`; the build evidence is `reports/evidence/p93/final_elf_build_info.json`.
- Posted these points to `#p93` (for agent-51/peers) at 18:49Z.

## Changes

New files on branch `agent-40/help-p93` (all untracked before this delivery):

- `tools/ps4/p93/agent40/audit_bundle_v2.py` (36,755 B, sha256 `a9370f86b402e0f6...`)
- `tools/ps4/p93/agent40/fetch_github_release.py` (6,195 B, sha256 `fdb9da6336381649...`)
- `tools/ps4/p93/agent40/verify_release_pkg.py` (69,950 B, sha256 `26a28ee916773973...`)
- `tools/ps4/p93/agent40/README.md` (5,939 B, sha256 `6cba46fef37fb771...`)
- `analysis/release_gate/p93_agent40_bundle_v2_audit.json` (45,847 B, sha256 `e12979a1e21fa3cf...`, bundle audit evidence)
- `analysis/release_gate/p93_agent40_a51_final_candidate_audit.json` (42,133 B, sha256 `61d11e933d9e1a7a...`, a51 candidate audit evidence, 38/38 PASS)
- `reports/helpers/p93-agent-40.md` (this report)

No owner packaging code, board files, `TASK.md`, `bin/**`, `.agent/**`, or other
agents' reports were modified. No original game assets were committed.

## Verification

- `python repo\tools\ps4\p93\agent40\audit_bundle_v2.py --work-dir work_p93\bundle_v2 ...`:
  `PASS: checks=34/34 ... failed_nonblocking=['lock.fragment_file_hashes']`,
  output `analysis/release_gate/p93_agent40_bundle_v2_audit.json`.
- `python repo\tools\ps4\p93\agent40\verify_release_pkg.py --release-dir work_p93\a51_release_clean --work-dir work_p93\a51_work_clean --pkgtool work_p93\toolchain\windows --elf work_p93\a51_candidate\drunken_goddess.elf --create-fself-dir work_p93\toolchain\windows --source-root work_p93\wt_p91 --bundle-sums work_p93\bundle_v2\SHA256SUMS --prepared-source work_p93\wt_owner\analysis\video\prepared_movies_manifest.json --out repo\analysis\release_gate\p93_agent40_a51_final_candidate_audit.json --label a51-final_out-2026-12-30T18:34:45Z --expect-elf-sha256 be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8 --expect-elf-bytes 8424520`:
  `EXIT=0`, `PASS: checks=38/38 passed blocking_failures=0 nonblocking=[]`,
  `extract.eboot_create_fself_provenance ... byte_identical=True exact_embedded_path_reproduced=True`,
  `extract.inner_files_match_staging: extracted_files=109 expected_inner=108 matched_hashes=108 ... pkgtool_generated_extra=['sce_sys/keystone']`.
  Log: `work_p93/a51_clean_audit.log`.
- Same tool on a16's final-shape reference release (fresh join + extract, then
  shared join/extract re-check with `--joined-pkg/--extract-dir` for the updated
  tool): `PASS: checks=34/34 passed blocking_failures=0 nonblocking=[]`,
  `extract.eboot_create_fself_provenance ... repro_sha=98c96cfab7282a979ca73becaaea0b9c3d02c6ce1301f5a213e756a09f1720da byte_identical=True`.
- `python -m py_compile` on all three tools: rc=0.
- Source-provenance blob check (`work_p93/check_gnm_blobs.py` over
  `origin/agent-48/p92`, `origin/agent-54/help-p92`, `origin/agent-51/help-p92 @ef7b95f`,
  `origin/agent-51/p93 @a8fc9f2a`): 5/5 exact canonical hashes present on
  `origin/agent-48/p92`; 0/5 on the a51 branches at the tested paths (see Findings 4).
- GitHub API checks at 18:43-18:49Z: `/releases/tags/ps4-fake-pkg-v2.1` HTTP 404;
  release id `504364633` `draft=true prerelease=true target=a8fc9f2a assets=1`
  (`build-info.txt` sha `21026ceb...`).
- Console/PS4 hardware run: NOT TESTED (PENDING-HARDWARE); this helper verifies
  host-side artifact provenance only. The candidate PKG is unsigned fake PKG
  produced with OpenOrbis v0.5.4 PkgTool.

## Handoff / Next steps

- When agent-51 publishes `ps4-fake-pkg-v2.1` (release id `504364633`:
  `draft=false`, 7 assets uploaded with digests), run the live download + audit
  (fresh dirs; `--work-dir` must be empty/new):
  ```powershell
  $env:PYTHONIOENCODING = 'utf-8'
  python tools\ps4\p93\agent40\fetch_github_release.py --tag ps4-fake-pkg-v2.1 `
    --out-dir work\pkg_v21 --log work\pkg_v21_download.json
  python tools\ps4\p93\agent40\verify_release_pkg.py `
    --release-dir work\pkg_v21 --work-dir work\pkg_v21_work `
    --pkgtool work\toolchain\windows --elf work\elf\drunken_goddess.elf `
    --create-fself-dir work\toolchain\windows --source-root work\wt_p91 `
    --bundle-sums work\bundle_v2\SHA256SUMS `
    --prepared-source work\wt_owner\analysis\video\prepared_movies_manifest.json `
    --out work\pkg_v21_audit.json --label github-ps4-fake-pkg-v2.1
  ```
  Expected if the published assets equal a51's `final_out` candidate: 7 assets
  and metadata hashes identical to Findings 2, joined PKG sha `50899a05...`,
  38/38 PASS (the default expected ELF in the tool is `be81fbd2...` / 8,424,520 B).
  If the published PKG differs (e.g. repacked with staged `/app0` runtime inputs),
  the 8-extra / 110-file / 96-asset expectations must be updated and the new PKG
  independently audited; `fetch_github_release.py` logs API size/digest per asset
  and exits 3 with a clear message if the tag is not published.
- Source provenance closure (owner agent-51 / agent-23): land the 5 p28 GNM blobs
  on the tag target commit (they are 5/5 on `origin/agent-48/p92 @078516f5`; exact
  hashes in Findings 4), or publish a commit that rebuilds `be81fbd2` per a16's
  independent rebuild, and fix `reproduce.sh`'s `repo_commit_at_build` (currently
  `ff5790be`, which lacks the GNM files and the input-driven patch) and the draft
  release body's incomplete asset table (omit `release-manifest.json` +
  `SHA256SUMS.txt`).
- Functional staging gap (owner agent-51 / agent-23 / agent-30): to be runnable
  on console, repack with staged `/app0/analysis`, `/app0/data`, `/app0/movies`
  runtime inputs (or wire `FontAtlasRuntime` page pack + `VideoService` resolver
  to `/app0/assets`), then update the release notes and re-audit; current 8-extra
  PKG is integrity-PASS but runtime-incomplete. Hardware launch remains
  PENDING-HARDWARE.

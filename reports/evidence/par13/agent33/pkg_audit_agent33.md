# P13-A — independent PKG pin / payload / original-provenance audit (agent-33)

- Generated (UTC): `2027-01-01T03:22:46Z`
- Tool: `tools/ps4/par13/agent33/audit_pkg_pins_agent33.py` sha256 `0374ff30c6bf2a7f030434877ef7e19660e96f6eceae70f66f7a1f8ea6bef5ef`
- Schema: `dgps4.par13.agent33.pkg-pin-audit/1`

## Verdict

- Final artifact pin audit: **PASS** (artifact checks 28/28 pass, pin failures 0; all checks incl. metadata claims 49/50 pass)
- Final original-vs-port provenance: **PASS**
- Interim crash package: **MISMATCH_REJECTED** (identity matches reported crash PKG 6c411665: True)
- P13-A overall status: **PASS_WITH_CAVEATS**
- Release-ready claim: **NO** — owner p93/p95 final verdicts report BLOCKED/NOT_RELEASE_READY with 0/12 console gates PASS; this host-only pin audit verifies artifact identity/pins/provenance but cannot verify PS4 install/boot

### Caveats / blockers

- Embedded ELF (a1b86d9f…, 8,561,560 B) and OELF (8314eaeb…, 8,797,320 B) exact pins were NOT re-derived from the extracted PKG: PkgTool converts the ELF/OELF into the shipped eboot.bin (FSELF, 6,904,240 B 38ff5b9e…). The eboot pin itself matches declared metadata and the eboot contains a clean NUL-delimited /app0/assets/shaders token (1 embedded \x7fELF magic). Clean-room/from-source ELF rebuild claims belong to other parity rows and were not re-run here.
- The canonical package was assembled from prebuilt inputs; reproduce.sh/build-info reference absolute build-host paths on dgps4-a30 (636 `C:/dgps4-a*` tokens in reproduce.sh) and ELF/OELF were built with compiler/linker/cmake=unused in build-info. Pins match, but this audit does not claim a from-source reproducible rebuild of the ELF/OELF.
- No PS4 hardware exists in this fleet: final package was extracted/validated on host only. Owner p93/p95 truth gate states 0/12 physical console gates PASS and release_ready=false; the interim crash root causes are fixed in the payload metadata/paths, but actual console install/boot/play verification of c1d9a22a remains BLOCKED/PENDING.
- Tracked repo defaults differ from the shipped payload: analysis/video/prepared_movies_manifest.json is stale 1df0c144/165,744 B (action policy) at main b2ebf335, p93 d8d0a25f and p95 a520f1f1, while the PKG payload ships uniform720 370f53cf/292,017 B. The PKG itself is correct; rebuilding from repo defaults would regress unless the manifest is fixed (tracked as a finding for P13-C).
- build-info.txt `pkg_report_sha256` mislabels the PKG hash (c1d9a22a…) as package-report hash; actual package-report.json sha256 is acecfb6f… (correctly pinned in SHA256SUMS.txt, release-manifest.json and final_delivery.package_report_sha256).
- PkgTool rewrites the 504 B pre-pack param.sfo (f8b6ad25…) into the 1,076 B header PARAM_SFO (f2d9feb3…, fields/identity match) and adds a 96 B sce_sys/keystone on extraction; this explains staging 423 files/2,762,861,862 B vs extracted 422 files/2,762,823,233 B (delta 38,629 = 504 + 38,221 - 96). build-info `pkg_extract_checked_files=421` equals staging minus the 2 header entries.

## Declared identity

- Canonical final PKG: `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` — 2784952320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`
- Declared label: `ps4-fake-pkg-v2.1 final single-file`; release tag `ps4-fake-pkg-v2.1`; source_commit `5ad3c14af19980e608cbaf7f840f82773c52d967`
- Declared ELF sha256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` (8561560 B); OELF sha256 `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3`
- Prepared movies manifest pin `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`; bundle manifest pin `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`
- Declared metadata files: `package-report.json` 272190 B `acecfb6f088d771f…`; `build-info.txt` 2776 B `2f973fc08064ad81…`; `release-manifest.json` 789 B `732400311ee014b3…`; `SHA256SUMS.txt` 646 B `ff70bcb4a9e05008…`; `reproduce.sh` 96268 B `7f539d3abfed7ecc…`; `final_delivery.json` 2331 B `4bdaa760aa33062f…`

## Final PKG audit (`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`)

| Item | Result | Evidence |
|---|---|---|
| PKG bytes/sha256/md5/magic | PASS | 2784952320 B / `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` / `2ff15c6578807a96f54cb398f18ca41a` / `7f434e54`; single-file=True |
| PkgTool validate | PASS | 28 OK / 0 FAIL (structural PKG hashes/signatures) |
| PkgTool listentries | PASS | 14 header entries incl. PARAM_SFO + ICON0_PNG |
| Extracted tree | 422 files / 2762823233 B | staging 421/421 pinned entries match |
| Boot pins | 3/3 | `analysis/gameplay/blueprint_probe.json` f65d1295f700…; `analysis/gameplay/extracted/event_scripts/title.json` f393fbe3eca5…; `analysis/video/video_inventory.json` a706f8b9012a… |
| Shaders | 7/7 | `clear.frag.sb` 240, `dg_2d.frag.sb` 340, `dg_2d.vert.sb` 228, `dg_scene3d.frag.sb` 384, `dg_scene3d.vert.sb` 308, `tri_static.frag.sb` 248, `tri_static.vert.sb` 304 |
| Extras | 321/321 | 191388946 B; 314 extra + 7 shader |
| EBoot | PASS | 6904240 B `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`; clean NUL token=True, bad Git prefix=0 |
| Bundle manifest/packs/loose | PASS | `assets/manifest.json` e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953; packs 10/10, entries 2681 (packed 2596, loose 85/85) |
| Prepared movies manifests | PASS | 3 copies `370f53cf05af…` 292017 B policy=`uniform720`, outputs match active manifest 85/85 |
| SFO labels | PASS | CONTENT_ID=`IV0000-DGOD00001_00-DRUNKENGODDESS00`, TITLE=`Drunken Goddess Reflux`, TITLE_ID=`DGOD00001`, VERSION=`1.00`; icon0 `594aa72c10f0…`; post-pack SFO 1076 B vs pre-pack staging 504 B (PkgTool rewrite=True) |

Staging byte reconciliation: {"staging_total": 2762861862, "extract_total": 2762823233, "delta": 38629, "explanation": "staging_total - extract_total = pre-pack param.sfo + icon0 - auto-added keystone", "prepack_param_sfo": 504, "icon0": 38221, "keystone_actual": 96, "expected_delta": 38629, "ok": true}

## Interim crash package audit (`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`)

- Observed: 2783248384 B, sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`, md5 `b969116a7c79717b5c768f4bb501d628`, magic `7f434e54`
- Identity equals reported user-crash interim package: **True**
- PkgTool validate: 28 OK / 0 FAIL (structurally valid PKG; rejection is due to stale/mismatched payload, not corrupt header hashes)
- Tree: 419 files / 2761293162 B; boot pins 0/3; extras 315/321; staging entries 414/421
- Manifests in tree: [('analysis/video/prepared_movies_manifest.json', '1df0c144', 165744, 'action', {'copy': 18, 'remux_faststart': 1, 'transcode': 66}), ('assets/prepared_movies_manifest.json', '1df0c144', 165744, 'action', {'copy': 18, 'remux_faststart': 1, 'transcode': 66}), ('movies/prepared_movies_manifest.json', '1df0c144', 165744, 'action', {'copy': 18, 'remux_faststart': 1, 'transcode': 66})]
- Interim manifest output hashes match shipped payload: 66/85 (mismatch 19/85: {'copy': 18, 'remux_faststart': 1}); declared output_bytes=376766973 vs actual 118386369
- EBoot: 6372928 B `7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f`; clean NUL token=False, bad Git shader path=True (`C:/Program Files/Git/app0/assets/shaders`)

### Final vs interim tree diff

- Only in final (3): `analysis/gameplay/blueprint_probe.json` (f65d1295f700…, 119926 B), `analysis/gameplay/extracted/event_scripts/title.json` (f393fbe3eca5…, 8457 B), `analysis/video/video_inventory.json` (a706f8b9012a…, 491557 B)
- Only in interim (0): none
- Changed (4):
  - `analysis/video/prepared_movies_manifest.json`: final 292017 B `370f53cf05af…` → interim 165744 B `1df0c1441440…`
  - `assets/prepared_movies_manifest.json`: final 292017 B `370f53cf05af…` → interim 165744 B `1df0c1441440…`
  - `eboot.bin`: final 6904240 B `38ff5b9ef735…` → interim 6372928 B `7922a2a2d695…`
  - `movies/prepared_movies_manifest.json`: final 292017 B `370f53cf05af…` → interim 165744 B `1df0c1441440…`

## Original-vs-port provenance

- Original exe: 151393064 B `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`)
- Original pak: 592471391 B `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` — shipped `video_inventory.json` source pin matches: True
- Original movie entries verified from pak bytes: 85/85 (484012981 B); final manifest inputs match original bytes: 85/85
- Port movies (ffprobe): 85/85 = 1280x720 h264; profiles=['High']
- Original movies (ffprobe): 85 probed; resolutions=['1320x600', '1920x1080', '2560x1440']; profiles=['High', 'Main']; max duration delta=0.0s
- Final prepared manifest pack digest: `policy=uniform720 actions={'transcode': 85} recomputed_pack_digest=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa declared=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`

## Metadata / repo claims audit

- FAIL `build_info:pkg_report_sha256_is_package_report_hash`: build_info.pkg_report_sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 package-report.json actual=acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51; value equals PKG sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 (MISLABELED: holds PKG hash)
- Note: SHA256SUMS entry 'IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg' (c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755) is not in release_metadata dir (expected: the .pkg itself is distributed separately)
- Note: build-info.txt key `pkg_report_sha256` holds the PKG sha256 (c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755) instead of the package-report.json sha256 (acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51); the `package-report.json` file itself is listed correctly in SHA256SUMS.txt and release-manifest.json.
- Note: Packaging provenance: canonical package pins match, but the package is not reproducible from the committed repo tree alone without external build-host inputs: reproduce.sh has 324 lines referencing build-host path `work/p93` (636 `C:/dgps4-a*` tokens, hosts=['dgps4-a30']); ELF/OELF were prebuilt inputs to the packaging step (compiler=unused linker=unused cmake=unused in build-info); this audit did not rerun a from-source rebuild.
- Note: final_delivery.shader_manifest_sha256 (8cfd506e...) is the CRLF-converted hash of shader-manifest.json (LF form hash 456d857f.../2954 B, git working copy); the 7 shader blob pins themselves match (see final.tree.shaders).

| Repo tree | HEAD | contains 5ad3c14a | tracked movies manifest |
|---|---|---|---|
| p93_final | `d8d0a25f634d` | False | `1df0c1441440` 165744 B policy=action matches shipped=False |
| p95_tip | `a520f1f10b46` | True | `1df0c1441440` 165744 B policy=action matches shipped=False |
| main_b2ebf335 | `b2ebf335ecd8` | False | `1df0c1441440` 165744 B policy=action matches shipped=False |
- Repository finding: Tracked repo `analysis/video/prepared_movies_manifest.json` is stale (stale action-policy manifest) in: p93_final@d8d0a25f=1df0c144/165744B, p95_tip@a520f1f1=1df0c144/165744B, main_b2ebf335@b2ebf335=1df0c144/165744B; shipped PKG payload uses uniform720 370f53cf/292017B. The packaged payload is correct, but a rebuild from the repo default would pick the stale manifest.
- Repository finding: declared final_delivery.source_commit 5ad3c14a is NOT an ancestor of p93_final HEAD d8d0a25f
- Repository finding: declared final_delivery.source_commit 5ad3c14a is NOT an ancestor of main_b2ebf335 HEAD b2ebf335

## Inputs pinned by this audit

- final_pkg: `D:\work\a33_par13\final_dl\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` — 2784952320 B `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
- interim_pkg: `D:\work\a33_par13\interim_dl\TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` — 2783248384 B `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`
- original_pak: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak` — 592471391 B `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`
- original_exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` — 151393064 B `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- final_param_sfo: `None` — 1076 B `f2d9feb375ac29d17de815b426f2325c1c28d2ffdd0c861a5259d4a6e703af2a`
- final_icon0: `None` — 38221 B `594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e`
- interim_param_sfo: `None` — 1076 B `5d2ecec769c7686cfacc651d16756afe59d177d08567b5c8eb04778864fa84c6`
- interim_icon0: `None` — 38221 B `594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e`

Full structured evidence (all checks, 321 extra pins, 85 movie rows, 423 staging entries): `pkg_audit_agent33.json`.


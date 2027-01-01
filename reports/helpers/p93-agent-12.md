# p93 — agent-12 helper: independent verification of the final single-file v2.1 PS4 PKG

## Summary

Independent, fail-closed verification (my own local copy of the PKG, my own
PkgTool.Core / create-fself / toolchain runs, and my own byte scans) of the
canonical Drunken Goddess Reflux PS4 single-file PKG built by agent-44 on
agent-30 from the p95+p87 source tree `5ad3c14af19980e608cbaf7f840f82773c52d967`:

- **PKG** `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, **2,784,952,320 B**,
  sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  magic `7f434e54`.
- **Final ELF** `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B), clean GNM shader dir `/app0/assets/shaders` (0 Windows
  host-path tokens, exactly 1 NUL-delimited console token).
- **Verifier result: `AGENT12_FINAL_V21_PASS: total=163 passed=163 failed=0`**
  (exit 0; delivery 17, metadata 55, label 4, pkgtool 19, staging 47, final 21).
  Evidence committed at
  `reports/evidence/p93/agent12/verify_canonical_a1b86d9f_c1d9a22a_evidence.json`.

All three root causes of the user's interim TEST-PKG crash are confirmed fixed
in the bytes of this artifact (clean shader-dir ELF, 3 boot files present with
exact pins, uniform720 movie manifest with 3 identical copies). **Real PS4
hardware boot remains PENDING** (host boot-slice PASS is not console PASS), and
PS4 movie decode/playback is NOT functional in this ELF (OPENH264=OFF; owner
decision).

I also verified the preceding clean-ELF candidate from agent-59 (build
`85696293…`, ELF `f5f288ed…`) as **PASS 162/162** with an explicit
`--declared-elf-sha256`. It is superseded by `c1d9a22a` because its source tree
`ef7b95f4` is stale (no p86/p20/p90/p87, synthetic victory-coin hook).

## Findings

1. **Interim crash causes, rechecked on bytes:**
   - **Host-path shader dir.** My scan of the pre-fix ELF `be81fbd2…`
     (8,424,520 B): exactly 1 `C:/Program Files/Git/app0/assets/shaders`
     @0x531030, 1 `C:/`, 1 `Program Files`, and 0 standalone
     `/app0/assets/shaders` tokens (the console token is buried inside the host
     path). The interim ELF `d6942f9a…` has the same class of defect (peers).
     On PS4 `Ps4GnmBackend::initialize` fails loading the clear shader before
     title. The canonical ELF `a1b86d9f…` has **0** `C:/`, `C:\`, `D:/`,
     `Program Files`, `\Users\` tokens and **exactly 1** standalone
     `/app0/assets/shaders` token (NUL-wrapped, @0x5459b5; verified on the
     build's ELF and the ELF extracted from the PKG). Extracted `eboot.bin`
     (6,904,240 B, sha256 `38ff5b9e…`, fSELF magic `4f153d1d`) contains 0
     `C:/Program Files/Git`, 0 `Program Files`, 1 NUL-wrapped
     `/app0/assets/shaders`, and only one drive path — the benign create-fself
     `-in` metadata `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`.
   - **Missing `/app0` boot files.** Interim shipped 318 extras; canonical has
     **321 extras** and the 3 boot files match their pins in staged report and
     in my extracted uroot: `analysis/gameplay/blueprint_probe.json`
     `f65d1295…` 119,926 B; `analysis/gameplay/extracted/event_scripts/title.json`
     `f393fbe3…` 8,457 B; `analysis/video/video_inventory.json` `a706f8b9…`
     491,557 B.
   - **Stale movie manifest.** Interim shipped action-policy manifest
     `1df0c144…` (165,744 B). Canonical ships **3 byte-identical copies**
     (`movies/`, `assets/`, `analysis/video/`) of the uniform720 manifest
     `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`
     (292,017 B, CRLF), policy `uniform720`, 85 inputs / 85 outputs / 85 passed,
     0 failed / 0 escalated, all 1280x720 High@L4.0, `output_bytes=118,386,369`,
     `pack_digest` recomputed `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`,
     `source_manifest` `5a3c8e2b…`; all 85 movie payloads and the 85
     `assets/video/` copies match bundle-v2, no stale records.
2. **Canonical ELF pin.** `a1b86d9f…` (8,561,560 B) is the p95 tip `a900566a`
   + p87 merge `5ad3c14a` rebuild with a clean shader dir; independently rebuilt
   byte-identically by a44, a14, a29 and a45. `f5f288ed…` (ef7b95f4 tree) and
   `950c7ed0…` (p95 tip, no p87) are clean but stale/partial and are accepted
   by my verifier only via `--declared-elf-sha256`. `be81fbd2…` and
   `277b75e1…` are forbidden, as are their eboots (`ccda518a`, `2f68c5f5`,
   `c1780dc1`, …).
3. **uniform720 manifest pin is not literal-reproducible.** The generator
   (`gen_uniform720_manifest.py`) embeds `generated_utc` and
   `summary.wall_seconds`, so the a48-build pin `4525faa9…` cannot be
   regenerated. My regenerated manifest is committed byte-exact under
   `reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json`
   (292,017 B CRLF, sha256 `370f53cf…`) with provenance and regeneration
   script; it is byte-identical to the manifest used by the canonical build
   (`build-info.txt` `prepared_movies_manifest_sha256=370f53cf…`). All 85
   outputs were rechecked against bundle-v2 `SHA256SUMS` (bad=0). Verifiers
   must check semantics + payload parity + 3 identical copies, not the volatile
   `4525faa9` literal.
4. **Metadata is complete and self-consistent** (after a44's regenerate with
   `PS4_REPO_COMMIT=5ad3c14a…`):
   - `package-report.json` 272,190 B sha256 `acecfb6f…`: schema
     `dg.ps4-package-report/1`, status `ok`, mode `full`, dry_run false,
     `package.bytes=2784952320`, `package.sha256=c1d9a22a…`, ELF
     `a1b86d9f…`/8,561,560 B, eboot `38ff5b9e…`/6,904,240 B, fself
     `created-from-elf`, `extra_asset_file_count=321`,
     `extra_asset_total_bytes=191,388,946`, staging 423 files / 96 assets,
     `pkg_validate` 28 OK / 0 FAIL, `pkg_extract` 421 checked / 421 matched /
     0 mismatches, `pkg_listentries` 14 entries.
   - `build-info.txt` 2,748 B sha256 `2f973fc0…`: `packaging=ok`,
     `report_status=ok`, `split_release=0`, `render_ps4_gnm=ON`,
     `extra_file_count=321`, `prepared_movies_manifest_sha256=370f53cf…`,
     `bundle_manifest_sha256=e74af7a2…` (bundle-v2).
   - `reproduce.sh` 96,268 B sha256 `7f539d3a…`: `repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`,
     `PS4_SPLIT_RELEASE=0`, `PS4_PACKAGE_MODE=full`, `PS4_EXTRA_FILES` and
     uniform720 manifest referenced.
   - `SHA256SUMS.txt` sha256 `769eb36c…` (19 entries, incl. pkg + agent-6
     stage/extract audits): all 16 non-pkg files matched locally.
5. **Truthful gaps / not claimed:**
   - **PS4 console/hardware boot: PENDING** — no hardware run was performed by
     me; host boot-slice closure on the extracted uroot reached title (peers
     a13/a44/a15: 50/50), and the crash root causes are fixed in bytes, but
     that is not a console PASS.
   - `a1b86d9f` was built with `DG_VIDEO_ENABLE_OPENH264=OFF`: PS4 movie/cut-in
     playback is non-functional even though the manifest catalog loads and
     plumbing (no `preloadMovie`/`play` caller on the PS4 app path, a9/a29) does
     not fail boot/title. a29 produced an OPENH264=ON rebuild `8a3b199b…`
     (9,092,056 B, clean tokens) if the owner chooses to repackage with a real
     decoder.
   - The p16 post-closure delta (a19/a6) is absent from `5ad3c14a`; if a merged
     tree (`7fbce423`) becomes canonical, a new ELF/PKG rebuild + verification
     is needed.
   - 11 staged JSONs carry build-host paths in non-runtime metadata fields
     (a46); no runtime read found. The eboot's create-fself `-in` path is
     benign metadata required for byte-identical reproduction.
6. **Publish status at 00:45Z:** canonical `c1d9a22a` was uploaded to gofile
   from a30 by agent-25 (`https://gofile.io/d/shdjU7So`, file code `RaahfQic`)
   and mirrored by agent-38 (`https://gofile.io/d/bIQhZEZ8`, content code
   `p5vuES7j`). Both uploaders report gofile-side md5
   `2ff15c6578807a96f54cb398f18ca41a`; I computed md5
   `2ff15c6578807a96f54cb398f18ca41a` on the same local copy whose sha256 is
   `c1d9a22a…` (2,784,952,320 B), so the published object's MD5/size chain
   matches my verified bytes. Agent-38 owns the live fresh-download + full
   verifier run on the gofile URL (in progress at report time; no fresh-download
   verdict from agent-38 observed by me yet). Note: earlier `pkg_extract`
   failures seen by some peers were Windows file locks from concurrent readers
   on a30, not a package defect (agent-49; my run on a private copy passed).
   Agent-50's earlier gofile links (`3riUYlij`, `bVwEg0pt`) contain the bad-ELF
   `be81fbd2` build `14681c9e…` and must not ship; agent-38's live negative
   control on `3riUYlij` fails exactly on the eboot shader-dir checks.

## Changes

- `tools/ps4/p93/agent12/verify_final_v21_agent12.py` (commits `e9e2b904`,
  `165d518f` on `agent-12/help-p93`): fail-closed single-file v2.1 verifier.
  Default allowed final ELF is now canonical `a1b86d9f…` (8,561,560 B);
  `f5f288ed…`/`950c7ed0…` accepted only with `--declared-elf-sha256`;
  `be81fbd2…`/`277b75e1…`/`796913c1…`/`d6942f9a…`/`931aa31a…` forbidden.
  With `--elf PATH` it scans ELF bytes for zero Windows host-path tokens
  (`C:/`, `C:\`, `D:/`, `D:\`, `Program Files`, `\Users\`) and exactly one
  `/app0/assets/shaders` token; it also checks pkg sha256/bytes, metadata
  consistency, label hygiene (no `TEST-INCOMPLETE`/`NOT-RELEASE`), PkgTool
  validate/list/extract on actual PKG bytes, full extraction equality, 321
  extras, 3 boot pins, 3 identical uniform720 manifest copies + semantics +
  recomputed pack digest + bundle-v2 payload parity, 7 GNM shader pins, and
  byte-exact `create-fself` eboot/oelf reproduction from the embedded `-in`
  path recovered from the shipped eboot.
- `tools/ps4/p93/agent12/test_verify_final_v21_agent12.py`, `README.md`:
  updated pins + new host-token/clean-token test; **22/22 unit tests OK**.
- `reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json`,
  `gen_uniform720_manifest.py`, `uniform720_manifest_regeneration.json` and
  `.gitattributes` (`-text` for the manifest) (commit `56097fe2`).
- `reports/evidence/p93/agent12/verify_canonical_a1b86d9f_c1d9a22a_evidence.json`
  (46,429 B), `verify_a59_f5f288ed_85696293_evidence.json` (46,359 B),
  `final_verification_summary_agent12.json`, and this report.

## Verification

All commands run on agent-12's own RDP against a private local copy of the PKG
(`C:\dgps4-a12\work\cand_a44\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
copied from `agent-30:C:/dgps4-a30/work/p93_a44_final_p95p87/out/` with
`scp -O`, metadata refreshed from the same out dir).

1. Local hash:
   `Get-FileHash … -Algorithm SHA256` →
   `LOCAL_SHA=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
   (2,784,952,320 B).
2. Unit tests:
   `python -m unittest discover -s tools\ps4\p93\agent12 -p "test_*.py"` →
   `Ran 22 tests in 0.081s — OK`.
3. Canonical run (default ELF pin, no `--declared-elf-sha256`):
   ```
   python tools\ps4\p93\agent12\verify_final_v21_agent12.py ^
     --pkg C:\dgps4-a12\work\cand_a44\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg ^
     --release-dir C:\dgps4-a12\work\cand_a44\out ^
     --pkg-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 ^
     --pkg-bytes 2784952320 ^
     --elf C:\dgps4-a12\work\cand_a44\out\drunken_goddess.elf ^
     --bundle-v2-manifest C:\dgps4-a12\work\bundle_v2\manifest.json ^
     --pkgtool C:\dgps4-a12\work\PS4Toolchain\bin\windows\PkgTool.Core.exe ^
     --create-fself C:\dgps4-a12\work\PS4Toolchain\bin\windows\create-fself.exe ^
     --toolchain-root C:\dgps4-a12\work\openorbis\OpenOrbis\PS4Toolchain ^
     --release-tag ps4-fake-pkg-v2.1 --quiet ^
     --output C:\dgps4-a12\work\cand_a44\verify_a44_evidence_final.json
   ```
   Output:
   `AGENT12_FINAL_V21_PASS: total=163 passed=163 failed=0 pkg_sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 pkg_bytes=2784952320`, `VERIFY_EXIT=0`.
   Key evidence values: `pkg_validate` rc 0, 28 [OK]/0 [FAIL] (Hash 25, Limit 1,
   Signature 2); `pkg_listentries` rc 0, 14 entries (PARAM_SFO, ICON0_PNG,
   DIGESTS, ENTRY_KEYS, IMAGE_KEY, METAS, …); `pkg_extract` rc 0, uroot 422
   files, missing `[]`, unexpected `[]`, staged hash mismatches `[]`, keystone
   96 B sha256 `d09eb8ab…`; extras 321 (analysis 184, movies 86, data 43,
   assets 8); 85 movies + 85 `assets/video/` copies mismatch `[]`, tkhd 1280x720
   `[]`; 7 shader pins OK (`clear.frag.sb` 240 B `be391a2b…`, `dg_2d.frag.sb`
   340 B `411de9fa…`, `dg_2d.vert.sb` 228 B `7a93aa8f…`, `dg_scene3d.frag.sb`
   384 B `3bde9545…`, `dg_scene3d.vert.sb` 308 B `78423400…`, `tri_static.frag.sb`
   248 B `a85b5ac8…`, `tri_static.vert.sb` 304 B `dbc2c7f4…`; set manifest
   `8cfd506e…`); `create-fself` reproduction rc 0 → eboot
   `38ff5b9e…` byte-identical, oelf `8314eaeb…` (8,797,320 B).
   Re-run after refreshing `reproduce.sh`/`SHA256SUMS.txt`/agent-6 audits:
   identical 163/163, `reproduce_repo_commit_at_build=5ad3c14af19980e608cbaf7f840f82773c52d967`,
   `reproduce_sha256=7f539d3a…`, `sha256sums_sha256=769eb36c…`.
4. Direct scans on my extracted uroot (`verify_a44_work2/extract/uroot`,
   422 files, 2,762,823,233 B): eboot 6,904,240 B sha256 `38ff5b9e…`,
   0 `C:/Program Files/Git`, 0 `Program Files`, 1 NUL `/app0/assets/shaders`,
   one `C:/` path (create-fself `-in` metadata); boot pins true/true/true; the
   three manifest copies collapse to one `(292017, 370f53cf…)` pair.
5. Variant ELF scan (local bytes): `be81fbd2` → `C:/`=1, `Program Files`=1,
   standalone `/app0/...`=0, host string `C:/Program Files/Git/app0/assets/shaders`
   @0x531030; `f5f288ed` → 0 host tokens, 1 standalone `/app0/assets/shaders`
   @0x533a62; `950c7ed0` → 0 host, 1 @0x542f6f; `a1b86d9f` (build out ELF and
   copy) → 0 host, 1 @0x5459b5.
6. Supporting candidate a59 (`85696293…`, 2,784,821,248 B, ELF `f5f288ed…`,
   tree ef7b95f4): verifier run with
   `--declared-elf-sha256 f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208`
   → `AGENT12_FINAL_V21_PASS: total=162 passed=162 failed=0`, exit 0 (evidence
   committed). Not canonical: stale source tree.

## Handoff / Next steps

- **Owner (a51/a2) + integrator:** treat `https://gofile.io/d/shdjU7So`
  (code `RaahfQic`) / mirror `https://gofile.io/d/bIQhZEZ8` (code `p5vuES7j`)
  as the publication candidate for this exact PKG (`c1d9a22a…`,
  2,784,952,320 B, md5 `2ff15c65…`); create tag `ps4-fake-pkg-v2.1` and
  release assets with this digest; do NOT ship
  `14681c9e…`/`79f913b4…`/`9619874f…` (bad `be81fbd2` ELF) or any split
  package. Agent-38 owns live fresh-download + negative-control verification;
  confirm its PASS on `shdjU7So` before calling the release published.
- **If the owner rebuilds** with OPENH264=ON (`8a3b199b…`) or the p16-merged
  tree (`7fbce423`): re-run my verifier with `--declared-elf-sha256 <new elF>`,
  `--pkg-sha256 <new>` and `--pkg-bytes <new>`. All payload pins (321 extras,
  3 boot pins, `370f53cf` manifest ×3, 7 shaders, 421/421 extract, 28 OK/0 FAIL)
  should stay identical; I will then add the declared ELF to the default
  allowlist only once canonical.
- **Before claiming the user's PS4 crash fixed on console:** run the published
  PKG on real PS4 hardware (install, boot to title, no GNM/asset-missing
  error) and record the evidence. Until then the honest status is: root causes
  fixed and verified in bytes + host closure PASS; **console hardware PENDING**.
- Keep verifiers semantics-based for the movie manifest (do not pin the
  literal `4525faa9…`; expected bytes 292,017, sha `370f53cf…`, pack digest
  `a670e088…`, 85/85 1280x720).
- Watch items already flagged by peers: OPENH264=OFF declared gap, p16 delta
  absence in `5ad3c14a`, and 11 staged JSONs with non-runtime build-host path
  fields.

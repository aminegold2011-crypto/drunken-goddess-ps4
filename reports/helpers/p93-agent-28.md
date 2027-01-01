# p93 — agent-28 helper: P93-21 independent staging/hash audit

## Summary

**Verdict: PASS (32/32 checks) for canonical final candidate PKG `c1d9a22a`.**

I independently audited the canonical final candidate
`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
(2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
magic `7f434e54`) — the a44 build carrying raw ELF
`a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` (source tree
`5ad3c14a`, p95+p87) and eboot `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`.

The audit is my own implementation (`tools/ps4/p93/agent28/audit_staging_agent28.py`);
no a58/a12/a44 verifier code was reused. Expected pins were gathered independently from the
repository at `5ad3c14a` (boot pins, bundle SHA256SUMS, tracked extras), from agent-30's
staging source inputs hashed directly on a30 (`runtime_inputs` over the 313-source TSV +
the 7 shader `.sb` files), and from agent-12's committed canonical uniform720 manifest
(`370f53cf`). The builder's `build-info.txt` / `package-report.json` were used only as a
*consistency cross-check* against measured bytes, never as the source of truth.

Controls: **1 positive + 28 negative = 29/29 OK**. The positive control (the real final
artifact) PASSes 32/32. Every negative control FAILs with its expected failing check id(s);
a canary snapshot confirms the real extracted tree was never modified (all tampering done
on hardlink clones with unlink-and-rewrite).

## Findings

### 1. Own extraction, validation, layout

- My own `PkgTool.Core.exe pkg_validate` on the local PKG copy: **exit 0, 28 `[OK]` / 0 `[FAIL]`**
  (Hash 25, Limit 1, Signature 2). Log committed at
  `reports/evidence/p93/agent28/pkg-validate.agent28.txt` (1,206 B, sha
  `0ba34f9861d22322...`).
- My own `pkg_listentries`: **14 entries**, in order
  `DIGESTS, ENTRY_KEYS, IMAGE_KEY, GENERAL_DIGESTS, METAS, ENTRY_NAMES, LICENSE_DAT,
  LICENSE_INFO, PSRESERVED_DAT, PARAM_SFO, PLAYGO_CHUNK_DAT, PLAYGO_CHUNK_SHA,
  PLAYGO_MANIFEST_XML, ICON0_PNG` — identical content to a44's log (my file is CRLF+BOM,
  sha `7c4a71d5...`; a30 LF sha `9176dd00...`).
- My own `pkg_extract` (21.8 s, exit 0) produced `uroot` with **422 files, 2,762,823,233 B**:
  `analysis` 184, `assets` 104, `data` 43, `movies` 86, `sce_module` 2, `sce_sys` 2,
  `eboot.bin` 1. No staged `param.sfo`, `icon0.png` or `pkg.gp4` leaks into the uroot.
  `assets/` = `manifest.json` + 10 `packs/` + 85 `assets/video/movie_XX.mp4` + 7 `shaders/` +
  `prepared_movies_manifest.json`; `movies/` = 85 mp4 + manifest.
- Staging closure (matches package-report): staging 423 = 422 uroot files + staged
  `param.sfo` + `icon0.png` − PkgTool-generated `sce_sys/keystone`; assets (core) 96;
  extras 321. `extra_asset_total_bytes` 191,388,946.

### 2. Packaged entries (PARAM_SFO / ICON0_PNG)

- `pkg_extractentry` 9 (`PARAM_SFO`): **1,076 B, sha256
  `f2d9feb375ac29d17de815b426f2325c1c28d2ffdd0c861a5259d4a6e703af2a`**, contains
  `IV0000-DGOD00001_00-DRUNKENGODDESS00`, `DGOD00001`, `Drunken Goddess Reflux`,
  `APP_VER`, `CATEGORY`, `TITLE_ID`, `CONTENT_ID`, `VERSION`.
- `pkg_extractentry` 13 (`ICON0_PNG`): **38,221 B, sha256
  `594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e`**, valid PNG
  signature, IHDR 512x512.
- Note: the builder's staged GP4 `sce_sys/param.sfo` input is 504 B
  (sha `f8b6ad25...`, built on a30, not in the uroot); PkgTool writes its own expanded
  1,076 B `PARAM_SFO` entry (`PUBTOOLINFO`/`PUBTOOLVER` etc. per a9/a13). The packaged entry
  is the one that ships and the one audited here.

### 3. Boot pins (3/3 exact)

| path | bytes | sha256 | git blob @5ad3c14a |
|---|---|---|---|
| `analysis/gameplay/blueprint_probe.json` | 119,926 | `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` | identical |
| `analysis/gameplay/extracted/event_scripts/title.json` | 8,457 | `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d` | identical |
| `analysis/video/video_inventory.json` | 491,557 | `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817` | identical |

### 4. Uniform720 manifest + 85 movies

- Manifest **3 identical copies** at `movies/prepared_movies_manifest.json`,
  `assets/prepared_movies_manifest.json`, `analysis/video/prepared_movies_manifest.json`:
  **292,017 B, sha256
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`**. The stale
  repo-tip manifest `1df0c144...` (165,744 B) is rejected (see caveat 2).
- Independent semantic recomputation from the JSON: schema `dgps4.prepared-movies.v1`,
  policy `uniform720`, 85 videos, index 0..84, all `ok`, all `output` 1280x720 h264
  High@L4.0 `yuv420p`, faststart true, has_ctts false, all verify flags true, action
  `transcode`; sum output bytes **118,386,369**; my from-scratch SHA-256 over the ASCII
  digest lines `index\taction\tinput_sha256\toutput_sha256\toutput_bytes\n` reproduces
  `pack_digest_sha256 = a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`.
- Payloads **170/170**: every `movies/movie_XX.mp4` and `assets/video/movie_XX.mp4` matches
  the manifest output bytes+sha (85+85, no mismatch).
- Own MP4 box parser on **85/85** `movies/*.mp4`: `ftyp` present, `moov` before `mdat`
  (faststart), **no `ctts` box**, `tkhd` width=1280 height=720, `stsd` has `avc1`, plus
  `mp4a` exactly where `output.has_audio` is true.
- Original-game coverage **85/85**: every manifest video matches
  `analysis/video/video_inventory.json` by name, source `sha256`, `data_size` and
  `pak_path_relative_to_mount` (all 85 original cutscene sources from
  `PUKEY_GODDESS_SHOT_TRICK/Content/Paks`), no missing/extra record. Source profile
  e.g. first `T_EVENT_010_090` 1,265,876 B sha `6a3a4002...` (original 1320x600) →
  uniform 1280x720 output.

### 5. Shaders (7/7)

`assets/shaders/`: `clear.frag.sb` 240 B `be391a2b...`, `dg_2d.frag.sb` 340 B
`411de9fa...`, `dg_2d.vert.sb` 228 B `7a93aa8f...`, `dg_scene3d.frag.sb` 384 B
`3bde9545...`, `dg_scene3d.vert.sb` 308 B `78423400...`, `tri_static.frag.sb` 248 B
`a85b5ac8...`, `tri_static.vert.sb` 304 B `dbc2c7f4...`. I re-implemented the PSSL/OrbShdr
structural validation and PS4 CRC32 in the auditor (without importing builder code): 7/7
valid, and my recomputed sorted manifest (3,059 B, CRLF) has sha256
`8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` = pinned `validate_sb.py
--target base --manifest` digest.

### 6. Bundle manifest / packs / loose movies

- `assets/manifest.json` **1,131,680 B, sha256
  `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`**; schema
  `dg.asset-manifest/1`, build_id `game-bundle-v2`, **10 packs, 2,681 entries, 85 loose**.
- 10 packs **2,444,803,422 B**: each pack file's bytes+sha256 match the bundle manifest
  record *and* the independently fetched `origin/agent-1/help-p95:analysis/bundle_v2/SHA256SUMS`
  (core `c8d12d87` 952,163 B; data `504df306` 3,393,121 B; fonts `fe50a97b` 41,789,450 B; ui
  `b4ed9ca4` 92,409,984 B; audio `cb812ca7` 5,059,540 B; audio_bgm `c3efdc89` 566,989,288 B;
  audio_se `c742602e` 59,436,256 B; audio_voice `fa7deddf` 358,782,048 B; textures `7806707c`
  1,064,824,576 B; misc `a898b9b9` 251,166,996 B).
- 85 loose entries = `video/movie_00.mp4`..`movie_84.mp4`, 118,386,369 B: each matches the
  bundle entry and SHA256SUMS; `assets/video/` directory contains exactly those 85 names;
  SHA256SUMS map is complete (96 paths = manifest + 10 packs + 85 videos) and `manifest.json`
  line matches.
- Bundle total **2,563,189,791 B** (packs + loose) ≤ 2,684,354,560 B budget, headroom
  121,164,769 B (consistent with build-info/package-report).

### 7. Extras — 321 exact set and bytes

Independent expectation = 313 source entries (hashed by me on a30 from
`C:/dgps4-a30/work/p93/runtime_inputs` over agent-12's 313 source→dest TSV, total
191,094,877 B) + 8 assets extras (7 shaders 2,052 B + canonical manifest 292,017 B) =
**321 files, 191,388,946 B**. Measured extras in uroot = exactly that set:
`analysis` 184, `assets` 8, `data` 43, `movies` 86; **0 missing, 0 unexpected, 321/321
bytes+sha256 match** (every payload re-hashed from the PKG extract, not from report).
Git cross-check at `5ad3c14a`: 180 extras are git-tracked, **179 match** the tree blobs; the
single mismatch is `analysis/video/prepared_movies_manifest.json` (git blob `1df0c144`,
165,744 B vs shipped/source canonical `370f53cf`, 292,017 B) — repo drift, not a candidate
regression.

### 8. Raw ELF + eboot (PKG) identity, tokens, binding

- Raw ELF (a30 out): 8,561,560 B, sha `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`;
  contains `/app0/assets/shaders` **exactly once, NUL-wrapped**; 0 occurrences of `C:/`,
  `C:\`, `Program Files`, `Program Files/Git`, `\Users\`, `dgps4-a`.
- `eboot.bin` extracted from PKG: 6,904,240 B, sha
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`, magic `4f153d1d`;
  same NUL-wrapped `/app0/assets/shaders` token exactly once; 0 `Program Files`,
  `Program Files/Git`, `\Users\`; exactly **one** `C:/` string: the create-fself `-in`
  metadata path `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`
  (benign host-path metadata inside the SELF, not a shader/asset path). ELF header copy
  `7f454c46` present at eboot+0x120.
- **ELF ↔ SELF payload binding**: the eboot's SELF entry data equals the raw ELF's
  PT_LOAD segments byte-for-byte — PH0 (0x4000..0x4c9010, 5,001,232 B), PH1
  (0x4c9010..0x6351d8, 1,491,400 B), PH2 (0x638000..0x654650, 116,304 B), PH3 first
  entry 0x658000..0x65c000 (16,384 B) complete; PH3 tail 0x65c000..0x65c458 (1,112 B)
  identical except the 4-byte SELF entry header field at +16 (`01 81 50 04` in ELF vs
  `51 00 00 01` in eboot). Total matched PT_LOAD payload bytes **6,626,428 of 6,626,432**
  (+ ELF header). This independently proves the shipped eboot embeds the a1b86d9f ELF.
- Clean-but-stale ELF/eboot `f5f288ed`/`75457076` and bad ELF/eboot `be81fbd2`/`2f68c5f5`
  both FAIL (identity + binding; bad also on host shader path tokens) — controls N14–N17.

### 9. Metadata consistency (measured vs declared)

- `build-info.txt` 2,776 B sha `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc`:
  all 60+ fields checked against measured bytes (packaging=ok, package_mode=full,
  dry_run=0, render_ps4_gnm=ON, split_release=0, content/title IDs/title/version,
  pkg/elf/eboot bytes+sha, extra_file_count=321, extra_file_list_count=313,
  extra_asset_total_bytes=191,388,946, prepared_movies_manifest_sha256=370f53cf,
  bundle_manifest_sha256=e74af7a2, bundle_packs=10, entries=2681, loose=85,
  pack_bytes=2,444,803,422, loose_bytes=118,386,369, total=2,563,189,791, budget=2,684,354,560,
  headroom=121,164,769, validate 28/0, listentries 14, extract 421/421) — **0 mismatches**.
- `package-report.json` 272,190 B sha
  `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51`: status ok / mode full /
  dry_run false; package identity block matches measured; pkg_validate/ listentries blocks
  match; `staging.file_count` 423 and all 423 `staging.files` records match measured bytes
  (the only two not in uroot are staged `sce_sys/param.sfo` and `sce_sys/icon0.png`); all
  321 `staging.extras` and 96 `staging.assets` records equal my measured hashes; extra
  count/bytes, assets, validation.pkg_extract 421/421, bundle_manifest line
  (`packs=10 entries=2681 ... payloads=verified`), budget block all consistent.
- `reproduce.sh` 96,268 B sha
  `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c`: contains
  `repo_commit_at_build='5ad3c14a...'`, `mode=full`, `split_release=0`.
- `SHA256SUMS.txt` (17 entries, 1,482 B, sha `769eb36cdfbba95a3f2b825a502f6e9fececa3098af33e4fbda3738407109023`):
  all **10 listed artifacts present locally verify** (PKG, build-info, elf, eboot, oelf,
  package-report, reproduce.sh, full-package.pkg-build.txt, pkg-extract.log, pkg-listentries.txt);
  the other 7 listed files (`pkg.gp4`, `create-fself.log`, `icon.log`, `package-full.log`,
  `manifest-validator.log`, `oelf-header.txt`, `readelf-header.txt`) were not downloaded to
  this RDP and are not staging payload. (a44's earlier 19-entry/1,664 B/b7e43bc2 SHA256SUMS
  announcement is superseded; actual a30 out SHA256SUMS is this 17-entry/769eb36c file, as
  a9/a55 also observed.)

### 10. Caveats / limits

- **Repo drift**: `analysis/video/prepared_movies_manifest.json` on `main`/`5ad3c14a` is the
  stale `1df0c144` (165,744 B, old action policy) while the candidate ships canonical
  uniform720 `370f53cf` (292,017 B) in all 3 copies. The PKG is correct, but a rebuild from
  repo defaults without the a30 override would regress; owner/integrator should reconcile
  the repo file (a37/a49/a55 flagged the same).
- **Build provenance (not a staging/hash finding)**: a44's build tree is a copy of a59's
  tree (`a8fc9f2a`) with the p95+p87 ELF `a1b86d9f` injected from the `5ad3c14a` build;
  reproduce.sh pins `5ad3c14a`. Byte-level artifact content is fully verified here; the
  provenance caveat is tracked by a18/a44/a51.
- **eboot host-path metadata**: one benign `C:/dgps4-a30/.../drunken_goddess.elf` string from
  `create-fself` `-in` remains in SELF metadata; no runtime asset/shader path uses a host
  path. If zero host strings are mandated, rebuild with a neutral `-in` path (cosmetic).
- OPENH264=OFF movie playback on console, PS4 hardware boot test, p16 delta and v2.1 tag are
  outside P93-21 and remain owner (a51) / p95 release-gate open items; this audit verifies
  artifact bytes/staging only, not runtime playback.
- I audited the c1d9a22a artifact copy fetched from a30; the withdrawn a50 build
  `14681c9e` (bad ELF `be81fbd2`) and interim `6c411665` are explicitly excluded (withdrawn
  sha list in spec).

## Changes

- Added `tools/ps4/p93/agent28/audit_staging_agent28.py` (60,896 B, sha
  `b78840e9e98dfbcfb2b21dca9eb14114afcc4f0ff36b951643f0505593ded641`) — standalone
  stdlib auditor with 32 checks: package label/identity/not-split, PkgTool logs, SFO/ICON0
  entries, uroot layout, core files, boot pins, 3x manifest copies, manifest semantics,
  170 movie payloads, independent MP4 box probe, original video_inventory coverage,
  independent .sb validation + manifest digest, bundle manifest/packs/loose movies, extras
  set+hashes, ELF/eboot identity+token scans+binding, metadata cross-checks. Exit 0 PASS /
  1 FAIL, JSON evidence output.
- Added `tools/ps4/p93/agent28/run_controls_agent28.py` (18,887 B, sha
  `f2c342b5a794659f36858693eaec21136eb6872d414c42570f4e195bdad67001`) — hardlink-clone
  positive/negative control harness with real-tree canary.
- Added `reports/evidence/p93/agent28/`:
  - `expected_p93_final_agent28.json` (20,684 B, sha `10dee6d51b89613c...`) — independent
    expected-final spec (candidate pins, layout, boot pins, uniform720 spec, shaders,
    bundle packs/SHA256SUMS, extras core, SFO/ICON0 pins, ELF/eboot rules).
  - `expected_extras_source_agent30.json` (80,387 B, sha `c8f479e2b0d49b62...`) — 313
    source-hashed extras with git-5ad3c14a cross-check metadata.
  - `audit_final_c1d9a22a.json` (14,059 B, sha `a03c330f350a5930...`) — full 32-check audit
    evidence (`verdict: PASS`, measurements + per-check details).
  - `controls_final_c1d9a22a.json` (14,768 B, sha `f57c2eb9e580e7dd...`) — all 29 control
    results, canary=true.
  - `pkg-validate.agent28.txt` (1,206 B, sha `0ba34f9861d22322...`);
    `pkg-listentries.agent28.txt` (857 B, sha `7c4a71d558dc0c59...`);
    `candidate_SHA256SUMS.txt` (1,482 B, sha `769eb36cdfbba95a...`, copy of
    candidate out `SHA256SUMS.txt`).
- Added this report.

## Verification

Commands run on this RDP (`C:\dgps4-a28`; candidate copy at
`work\p93\final\candidate_a44\`, own extraction at `work\p93\final\extract_a44\uroot`):

```
# own PkgTool validation (DOTNET_ROLL_FORWARD=Major, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1)
PkgTool.Core.exe pkg_validate  IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg  -> exit 0, 28 [OK] / 0 [FAIL]
PkgTool.Core.exe pkg_listentries ...                                      -> 14 entries
PkgTool.Core.exe pkg_extract ... uroot                                    -> exit 0, 422 files
PkgTool.Core.exe pkg_extractentry 9 / 13                                  -> PARAM_SFO 1076 B f2d9feb3,
                                                                             ICON0_PNG 38221 B 594aa72c
python repo\tools\ps4\p93\agent28\audit_staging_agent28.py \
  --uroot <extract_a44\uroot> --pkg <candidate_a44\...pkg> --elf <candidate_a44\drunken_goddess.elf> \
  --spec repo\reports\evidence\p93\agent28\expected_p93_final_agent28.json \
  --extras-source repo\reports\evidence\p93\agent28\expected_extras_source_agent30.json \
  --build-info <...\build-info.txt> --package-report <...\package-report.json> \
  --reproduce <...\reproduce.sh> --sha256sums <...\SHA256SUMS.txt> --artifact-dir <candidate_a44> \
  --param-sfo <...\param.sfo.agent28.bin> --icon0 <...\icon0.png.agent28.png> \
  --pkg-validate-log <...\pkg-validate.agent28.log> --pkg-listentries-log <...\pkg-listentries.agent28.txt> \
  --out repo\reports\evidence\p93\agent28\audit_final_c1d9a22a.json
  -> AGENT28_STAGING_AUDIT_PASS checks=32/32 failed=0   (exit 0, 7.2 s)

python repo\tools\ps4\p93\agent28\run_controls_agent28.py --uroot ... --candidate-dir ... \
  --controls-dir work\p93\controls --spec ... --extras-source ... \
  --out repo\reports\evidence\p93\agent28\controls_final_c1d9a22a.json --temp <temp>\agent28_controls
  -> CONTROLS 29/29 ok; negative 28/28; canary=True   (exit 0, ~3.5 min)
```

Auditor checks (all 32 PASS on the real final artifact): `package_label`,
`package_identity`, `package_not_split`, `pkgtool_pkg_validate_log`,
`pkgtool_pkg_listentries_log`, `sfo_entry`, `icon0_entry`, `layout_counts`, `core_files`,
`boot_pins`, `uniform720_manifest_copies`, `uniform720_manifest_semantics`,
`uniform720_movie_payloads`, `uniform720_mp4_containers`, `uniform720_original_inventory`,
`shaders`, `bundle_manifest`, `bundle_packs`, `bundle_loose_movies`, `extras_set`,
`extras_hashes`, `elf_identity`, `elf_shader_path`, `elf_no_host_tokens`,
`eboot_identity`, `eboot_shader_path`, `eboot_no_host_tokens`, `elf_eboot_binding`,
`metadata_build_info`, `metadata_package_report`, `metadata_reproduce`,
`metadata_sha256sums`.

Negative controls (each on a hardlink clone; all FALSE-pass = 0; expected check ids all
present in `actual_failed_ids`; full sets in `controls_final_c1d9a22a.json`):

| control | tamper | key failing checks (expected/observed) |
|---|---|---|
| P0 positive | none (real c1d9a22a) | PASS 32/32 |
| N01 | delete boot pin `title.json` | layout_counts, boot_pins, extras_set (+hashes/report) |
| N02 | flip byte in `blueprint_probe.json` | boot_pins, extras_hashes |
| N03 | stale manifest `1df0c144` in `movies/` | uniform720_manifest_copies, extras_hashes |
| N04 | manifest width 1200 all 3 copies + spec pin overlay | uniform720_manifest_semantics |
| N05 | flip byte in `movies/movie_00.mp4` | uniform720_movie_payloads, extras_hashes |
| N06 | flip byte in `assets/video/movie_01.mp4` | uniform720_movie_payloads, bundle_loose_movies |
| N07 | delete `movies/movie_84.mp4` | uniform720_movie_payloads, extras_set, layout_counts |
| N08 | delete extra `data/gameplay/tips.json` | extras_set, extras_hashes, layout_counts |
| N09 | add unexpected `data/gameplay/agent28_unexpected.json` | extras_set, layout_counts |
| N10 | append byte to `tips.json` | extras_hashes, layout_counts |
| N11 | flip byte in `assets/shaders/clear.frag.sb` | shaders, extras_hashes |
| N12 | flip byte in `assets/packs/core.dgpack` | bundle_packs, metadata_package_report |
| N13 | append byte to `assets/manifest.json` | bundle_manifest, metadata_package_report |
| N14 | eboot replaced by bad `be81fbd2` (host shader path) | eboot_identity, eboot_shader_path, eboot_no_host_tokens, elf_eboot_binding |
| N15 | eboot replaced by clean-stale `f5f288ed` | eboot_identity, elf_eboot_binding |
| N16 | ELF replaced by bad `be81fbd2` | elf_identity, elf_shader_path, elf_no_host_tokens, elf_eboot_binding |
| N17 | ELF replaced by clean-stale `f5f288ed` | elf_identity, elf_eboot_binding |
| N18 | real ELF + appended host-token garbage | elf_identity, elf_shader_path, elf_no_host_tokens |
| N19 | PKG renamed `TEST-INCOMPLETE-NOT-RELEASE-interim...pkg` (hardlink) | package_label |
| N20 | split sibling `...pkg.0` present | package_not_split |
| N21 | truncated fake PKG (same name) | package_identity |
| N22 | build-info `split_release=1` | metadata_build_info |
| N23 | build-info `extra_file_count=320` | metadata_build_info |
| N24 | package-report `extra_asset_file_count: 0` | metadata_package_report |
| N25 | PARAM_SFO entry replaced | sfo_entry |
| N26 | ICON0 PNG tail byte flipped | icon0_entry |
| N27 | expected-extras overlay with one wrong hash | extras_hashes |
| N28 | `video_inventory.json` with 1 movie dropped | uniform720_original_inventory, boot_pins |

Real extracted-tree canary: sizes+mtime_ns of all 422 files identical before/after
controls (`real_tree_unmodified_canary: true`).

Cross-check consistency with peer independent runs (read-only): a37 106/106 PASS, a13
112/112 PASS, a46 0 FAIL, a9 55/55 PASS, a55 PASS — all on the same c1d9a22a pins and the
same stale-manifest / staged-SFO / eboot-metadata findings reported here.

## Handoff / Next steps

- **P93-21 result: PASS** for canonical candidate `c1d9a22a` (staging/hash audit complete;
  no discrepancies found between the shipped artifact and independently derived pins).
- Owner/integrator remaining items outside P93-21 (not blocking this verdict):
  reconcile stale repo `analysis/video/prepared_movies_manifest.json` (`1df0c144`) to the
  canonical uniform720 `370f53cf`; ensure final evidence/tag/release references a1b86d9f
  (not be81fbd2); PS4 console boot test of this exact sha; decision on OPENH264=OFF
  playback; optional neutral `-in` path rebuild to drop the benign eboot `C:/` metadata
  string; p16 delta decision.
- Rerun: `audit_staging_agent28.py` only needs a PkgTool extracted uroot, the PKG, raw ELF
  and a candidate out dir containing the metadata files (paths above); it exits 0 on PASS
  and writes the JSON evidence. `run_controls_agent28.py` regenerates all 29 controls in
  ~3.5 minutes using hardlink clones (needs the bad/stale ELF+eboot fixtures and stale
  `1df0c144` manifest, available on a30 / repo main).

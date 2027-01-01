# p93 — helper audit: release/tag alignment, verifier reproduction + negative controls, live evidence chain, rebuild provenance, original-game compare (agent-56)

## Summary

Independent host-side audit of the published `ps4-fake-pkg-v2.1` release (tag
`35e15deb`, GitHub release id `504364633`, **prerelease=true**, 8 assets) and
the canonical single-file PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
(2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
ELF `a1b86d9f`), executed live this session on agent-56 with fresh downloads,
a locally obtained copy of the canonical PKG, the original game cache, and
the repo clone.

Verdict: **host-side release artifact is truthful and verifier-consistent
(PASS); the release is NOT release-grade and NOT console-verified (OPEN).**
Specifically:

- All 8 published GitHub release assets were downloaded fresh; API digest and
  size match every download, 5/8 are byte-identical to the tag `35e15dee`
  blobs and 3/8 are JSON files whose only difference is CRLF vs LF (equal
  after LF normalization).
- Tag verifier `tools/ps4/release_gate/verify_p30_release.py`
  (sha256 `0a05092b8b6745d5fbffe71b948b253aefa6240669938638e5e4867a5dc9dbe6`,
  92,062 B) run fresh on a release dir assembled from the 5 published
  metadata assets + canonical PKG and the tag-tree `analysis/bundle_v2`
  reference: **PASS 160/160, failed 0, rc 0**, with the exact same 160 check
  names and pass statuses as the owner-committed
  `verify_p30_release_v21_artifact.json`.
- 14 negative controls all fail closed (positive PASS 160/160; m1..m14 all
  rc 1 FAIL). Notably m10 shows the verifier rejects the **literal 8-asset
  GitHub release set** (`release.dir.contents`), because 3 evidence JSONs are
  extra relative to the exact-contents rule, and the verifier never extracts
  the PKG payload.
- Live chain checks out: `live_release_verification_v21.json` is PASS 64/64
  final mode; its observed PKG sha256/bytes/md5/magic match both
  `final_delivery.json` and my locally streamed hash of the canonical PKG;
  the raw evidence blob it references (`reports/evidence/p93/agent59/a59_freshdl_official.json`,
  22,864 B) exists in the tag tree with sha256
  `bcceb81e...` equal to the declared field.
- Original-game compare **PASS**: original exe sha256 `9c657b78...`
  (151,393,064 B) and original pak sha256 `5ce71aed...` (592,471,391 B) match
  their pins; 85/85 movie payloads read directly out of the original
  `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` at `video_inventory.json` offsets
  (484,012,981 B total) match the inventory and the packaged uniform720
  manifest inputs; 85/85 manifest outputs (118,386,369 B) match the
  `package-report.json` extras; `pack_digest` recomputes to
  `a670e088...`; the 3 boot pins, 7 shader binaries and 3 copies of the
  uniform720 manifest `370f53cf` are present in the packaged extras.
- **Blocking gaps found/confirmed by this audit** (details in Findings):
  tag `35e15dee` is neither the declared build commit `5ad3c14a` nor a
  descendant/ancestor of it (merge-base `a8fc9f2a`), its tree lacks
  `src/boot_harness`, the 2 `dg_scene3d` GLSL sources, `runtime_engine.cpp`
  wiring and 145/321 packaged extras; the tracked
  `analysis/video/prepared_movies_manifest.json` is stale `1df0c144` in the
  tag, build commit and `origin/main` while the shipped manifest is
  `370f53cf`; `reproduce.sh` embeds external `C:/dgps4-a30` paths/323
  distinct drive paths; `build-info.txt`'s `pkg_report_sha256` field actually
  holds the PKG sha256; PS4 console boot remains 0/12 PENDING (not tested
  here).

## Findings

### 1. Tag and GitHub release alignment — PASS

Release API capture `2027-01-01` (unchanged vs prior season's capture;
`release_live_0150.json`): id `504364633`, name "Drunken Goddess Reflux PS4
fake PKG v2.1 - final single-file", tag `ps4-fake-pkg-v2.1` (lightweight,
`git cat-file -t` = `commit`), target `35e15deebadc136b9ad76ed51be3d407c6d2afa2`,
draft=false, **prerelease=true**, created `2027-01-01T00:59:59Z`, published
`2027-01-01T01:00:42Z`, 8 assets. Owner branch `origin/agent-51/p93` is still
`d8d0a25f`; `origin/main` is `71fa26fe`.

| Asset | Asset bytes | Tag blob bytes | Byte-identical | CRLF pairs (asset/blob) | LF-normalized equal |
|---|---:|---:|:---:|---:|:---:|
| build-info.txt | 2776 | 2776 | yes | 28 / 28 | yes |
| package-report.json | 272190 | 272190 | yes | 0 / 0 | yes |
| release-manifest.json | 789 | 789 | yes | 27 / 27 | yes |
| reproduce.sh | 96268 | 96268 | yes | 0 / 0 | yes |
| SHA256SUMS.txt | 646 | 646 | yes | 7 / 7 | yes |
| final_delivery.json | 2383 | 2331 | no (CRLF only) | 52 / 0 | yes |
| live_release_verification_v21.json | 14826 | 14358 | no (CRLF only) | 468 / 0 | yes |
| verify_p30_release_v21_artifact.json | 38239 | 37201 | no (CRLF only) | 1038 / 0 | yes |

For all 8 assets the GitHub API `digest` equals the sha256 of the fresh
download and the API `size` equals the downloaded byte count
(evidence: `release_asset_alignment_agent56.json`).

### 2. Canonical PKG identity — PASS

Fresh local copy of the canonical `release_stage_single` PKG (copied from
peer a30 over SSH, 80.5 s), hashed locally in streaming mode:
2,784,952,320 B, sha256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`
(`pkg_identity_agent56.json`).

### 3. p30 verifier reproduction — PASS 160/160

- Verifier extracted from tag `35e15dee`: `tools/ps4/release_gate/verify_p30_release.py`,
  92,062 B, sha256 `0a05092b...`. Reference dir = the 5 files of
  `analysis/bundle_v2/` at tag `35e15dee` (`SHA256SUMS`, `bundle_lock.json`,
  `manifest.json`, `reference.json`, `sha256_index.json`).
- Release dir assembled from **exactly** the 5 published metadata assets
  (`build-info.txt`, `package-report.json`, `release-manifest.json`,
  `reproduce.sh`, `SHA256SUMS.txt`) + a hardlink of the canonical PKG.
- Fresh run: rc 0, verdict PASS, `release_layout=single-file`, 160 passed /
  0 failed / 0 errors / 0 warnings.
- Owner-committed artifact in the tag
  (`reports/evidence/p93/verify_p30_release_v21_artifact.json`, tag blob
  sha256 `624cb67f...`, generated `2027-01-01T00:55:31Z`) is also PASS
  160/160 on the same check names; comparing every check name and pass
  status across the two runs shows **identical maps** (same_check_names=true,
  same_pass_status_all_checks=true, no failed checks on either side).
- Scope caveat: `verify_p30_release.py` validates metadata, file hashes,
  build-info/reproduce parsing, bundle reference and the PKG byte
  hash/magic; it does **not** extract or inspect the PKG payload (other
  peers cover PkgTool extract/staging parity).

### 4. Negative controls — 14/14 fail closed

Positive control PASS 160/160; every mutation rc 1 FAIL
(`verifier_negative_controls_agent56.json`):

| Control | rc | Verdict | Passed/Total | First failed checks |
|---|---:|---|---:|---|
| positive | 0 | PASS | 160/160 | - |
| m1 manifest split schema | 1 | FAIL | 113/125 | manifest.split.*, manifest.parts.list |
| m2 split parts inside single schema | 1 | FAIL | 158/160 | manifest.single.no_split_parts, sums.hashes |
| m3 extra file | 1 | FAIL | 159/160 | release.dir.contents |
| m4 stray `.part-aa` file | 1 | FAIL | 159/160 | release.dir.contents |
| m5 manifest pkg sha tamper | 1 | FAIL | 153/160 | manifest.expected.sha256, package.sha256, sums.hashes |
| m6 SHA256SUMS tamper | 1 | FAIL | 159/160 | sums.hashes |
| m7 build-info split flag | 1 | FAIL | 156/160 | file.build-info.*, build_info.split_release |
| m8 reproduce split flag | 1 | FAIL | 157/160 | file.reproduce.sh.sha256, reproduce.split_disabled |
| m9 reproduce.sh deleted | 1 | FAIL | 149/153 | release.dir.contents, reproduce.exists |
| **m10 literal 8 GitHub assets + PKG** | 1 | FAIL | 159/160 | **release.dir.contents** |
| m11 missing build-info record | 1 | FAIL | 153/157 | manifest.required_file.build-info.txt, sums.coverage |
| m12 wrong CLI expected sha | 1 | FAIL | 158/160 | manifest.expected.sha256, package.expected.sha256 |
| m13 reference tamper | 1 | FAIL | 157/160 | reference.label, reference.cross.* |
| m14 truncated 4-byte PKG | 1 | FAIL | 153/160 | package.bytes, package.sha256, package.expected.* |

m10 is a real release-packaging finding: a user who downloads the literal 8
GitHub release assets plus the PKG and runs the verifier gets a FAIL on
`release.dir.contents` (the 3 evidence JSONs `final_delivery.json`,
`live_release_verification_v21.json`,
`verify_p30_release_v21_artifact.json` are extras vs the exact-contents
rule). The owner's PASS artifact was produced against a staging dir that
held only the 5 metadata files + PKG (e.g. `release_stage_single`), not
against the published asset set as-is.

### 5. Live evidence chain — PASS

`live_release_verification_v21.json` (published 14,826 B CRLF asset; tag blob
14,358 B LF): verdict PASS, ok=true, mode=final, 64/64 checks ok, 0 failed;
observed sha256 `c1d9a22a...`, bytes 2,784,952,320, md5 `2ff15c65...`, magic
`7f434e54`, filename `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`; download
page `https://gofile.io/d/mIkbc6ge`, content code `mIkbc6ge`, file id
`e0e540b3-c54d-4588-8dbd-55a3aa9aa773`, server `store-eu-par-22`; run by
agent-59 using agent-38 `verify_delivery_download.py` + `gofile_wt_bridge.js`.
Its `raw_evidence_path=reports/evidence/p93/agent59/a59_freshdl_official.json`
exists in tag `35e15dee`: 22,864 B, sha256
`bcceb81edaa11e079715df24582e73932964897ccf14da552393079f23c3a772`, equal
to `raw_evidence_sha256` in the live JSON. `final_delivery.json` fields
(sha256, bytes, md5, magic, ELF `a1b86d9f` 8,561,560 B, eboot `38ff5b9e`,
oelf `8314eaeb`, manifest `370f53cf`, shader manifest `8cfd506e`, bundle
manifest `e74af7a2`, package-report `acecfb6f`, 321 extras, single_file=1,
split_release=0, source_commit `5ad3c14a...`) agree with the local PKG
measurement and the downloaded package report. `SHA256SUMS.txt` (646 B,
sha256 `ff70bcb4...`) lists the PKG + 4 metadata files with the
`# full_package=... sha256=c1d9a22a...` comment. Note: the 2.78 GB gofile
download itself was performed by peer agent-59; this audit hash-checked the
chain and the local PKG copy from a30, and did not re-download from gofile.

### 6. Rebuild provenance — FAIL (open blocker)

Evidence: `reproducibility_provenance_agent56.json`.

- **Tag vs declared build commit.** Tag `35e15dee` (tree `30a2c259`) and
  declared build commit `5ad3c14af19980e608cbaf7f840f82773c52d967`
  ("p95 helper: merge p87 slice into candidate a900566a; 198/198 ctest; final
  gate BLOCKED") are unrelated: neither is an ancestor of the other; merge
  base `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`. `git diff --shortstat
  5ad3c14a 35e15dee` = 1512 files changed, +19,824 / −1,795,203; restricted
  to `src scripts cmake CMakeLists.txt` = 310 files, +3,705 / −81,867. The
  tag tree lacks `src/boot_harness/harness_main.cpp`, the two GLSL sources
  `src/render/ps4/shaders/dg_scene3d.frag.glsl` and `dg_scene3d.vert.glsl`
  (tag has 9 GLSL vs 11 in 5ad3c14a), and `runtime_engine.cpp` in
  `src/ps4_app/CMakeLists.txt` (present in 5ad3c14a). So ELF `a1b86d9f`
  cannot be rebuilt from the tagged tree alone.
- **Build commit not on main.** `5ad3c14a` is not an ancestor of
  `origin/main` (`71fa26fe`); remote branches containing it:
  `origin/agent-1/help-p95`, `origin/agent-10/help-p95`,
  `origin/agent-19/help-p93`, `origin/agent-2/p95`,
  `origin/agent-30/help-p95`. Tag `35e15dee` is also not an ancestor of
  `origin/main`.
- **Packaged extras vs git trees** (321 extras from the live
  `package-report.json`; file sha256 of blob contents):

  | Ref | Present | sha equal | sha diff | Missing |
  |---|---:|---:|---:|---:|
  | tag `35e15dee` | 176 | 175 | 1 | 145 |
  | build `5ad3c14a` | 180 | 179 | 1 | 141 |
  | `origin/main` `71fa26fe` | 176 | 175 | 1 | 145 |

  Missing vs tag: 47 font atlas pages `analysis/fonts/atlas/font_atlas_*.r8`,
  7 compiled shader binaries `assets/shaders/*.sb`, 85 movies
  `movies/movie_XX.mp4`, 2 uniform720 manifest copies
  (`assets/`, `movies/prepared_movies_manifest.json`), and 4 other files
  (`analysis/ui/inputs/p44/ui_nav_rules.json`,
  `analysis/ui/runtime/p18_flow_bindings.json`,
  `analysis/ui/runtime/ui_texture_index.json`,
  `data/config/boot_harness_scenarios.json`). The single sha256 difference
  is `analysis/video/prepared_movies_manifest.json`.
- **Stale tracked manifest vs shipped manifest.** Tag, build commit and
  `origin/main` all track `analysis/video/prepared_movies_manifest.json`
  sha256 `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`
  (165,744 B), while the PKG ships `370f53cf...` (292,017 B) three times
  (assets/, analysis/video/, movies/). The `370f53cf` blob exists at
  `origin/agent-12/help-p93:reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json`
  (292,017 B, sha256 verified). The 313-entry `extra_file_at_build` TSV in
  `reproduce.sh` covers 313 of the 321 extras (including the
  `analysis/video/` and `movies/` manifest copies); the 8 extras not in the
  TSV are the 7 shader binaries (auto-collected via `PS4_SHADER_DIR`) and
  `assets/prepared_movies_manifest.json` (the separately passed uniform720
  override, matching `extras_not_in_tsv_nor_shaders` in the evidence).
- **`reproduce.sh`** (96,268 B, sha256 `7f539d3a...`): 313
  `extra_file_at_build=... -> ...` entries; sources live under `C:/dgps4-a30/...`
  defaults (323 distinct drive-letter paths across the script), including
  `DG_REPO_ROOT=C:/dgps4-a30/work/p93_a44_final_p95p87/tree`,
  `OO_PS4_TOOLCHAIN=.../a30/work/p93/openorbis/OpenOrbis/PS4Toolchain`,
  `PYTHON=C:/hostedtoolcache/windows/Python/3.12.10/x64/python`,
  `PS4_SHADER_DIR=.../a30/work/p93_a48/shaders`,
  `PS4_PREPARED_MOVIES_MANIFEST=.../a30/work/p93/final_inputs/prepared_movies_manifest.uniform720.agent12-370f53cf.json`,
  `PS4_REFERENCE_DIR=.../a30/work/p93_a44_final_p95p87/tree/analysis/bundle_v2`;
  `PS4_BUNDLE_DIR` has no default. 137 of the 313 extra destinations do not
  exist in the tag tree.
- **`build-info.txt` metadata**: `pkg_report_sha256` field value is
  `c1d9a22a...` = the PKG sha256, not the package-report sha256
  `acecfb6f...` (`pkg_report_sha256_equals_pkg_sha=true`,
  `pkg_report_sha256_equals_report_sha=false`); `extra_file_count=321` vs
  `extra_file_list_count=313`.

### 7. Original-game comparison — PASS

Evidence: `original_game_comparison_agent56.json`. Original cache restored
with `python bin/ps4-fetch.py ensure` (1,195,412,703 B zip verified, 107
files extracted).

- Original exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`: 151,393,064 B,
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  (matches pin `9c657b78...`).
- Original pak `PUKEY_GODDESS_SHOT_TRICK-Windows.pak`: 592,471,391 B, sha256
  `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`
  (matches `video_inventory.json` `source.pak` sha256 and size, pin
  `5ce71aed...`).
- 85/85 original movie payloads (484,012,981 B) read from the original pak
  at the offsets/sizes declared in `video_inventory.json` (whose packaged
  sha256 is `a706f8b9...`) hash to both the inventory sha256 and the
  uniform720 manifest `input.sha256` / `input.bytes` — 0 mismatches.
- `prepared_movies_manifest.json` (packaged sha256 `370f53cf...`, 292,017 B):
  85 videos, inputs 484,012,981 B, outputs 118,386,369 B, all 85 outputs
  1280x720; all 85 output sha256/size equal the `package-report.json` extras
  under `movies/movie_00..84.mp4`; recomputed pack digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` equals
  the manifest summary and the expected value.
- Boot pins present in the packaged extras with exact sha256:
  `analysis/gameplay/blueprint_probe.json`
  `f65d1295...` (119,926 B; 4,201/4,201 packages OK, 275 blueprint / 101
  widget classes), `analysis/gameplay/extracted/event_scripts/title.json`
  `f393fbe3...` (8,457 B; 4 assets `CS_Title_Continue`, `CS_Title_Exit`,
  `CS_Title_NewGame`, `CS_Title_Settings`), `analysis/video/video_inventory.json`
  `a706f8b9...` (491,557 B).
- All 3 packaged `prepared_movies_manifest.json` copies match the 370f53cf
  bytes; the 7 `assets/shaders/*.sb` binaries are present with sha256
  `be391a2b...` (clear.frag), `411de9fa...` (dg_2d.frag), `7a93aa8f...`
  (dg_2d.vert), `3bde9545...` (dg_scene3d.frag), `78423400...`
  (dg_scene3d.vert), `a85b5ac8...` (tri_static.frag), `dbc2c7f4...`
  (tri_static.vert).

## Changes

Branch `agent-56/help-p93` (from `origin/main` `71fa26fe`); only audit
tooling, evidence and this report are added; no runtime/packaging code is
modified:

- `tools/ps4/p93/agent56/audit_p93_agent56.py` (48.5 KB) — re-runs all seven
  sections from the inputs and writes the evidence JSONs.
- `tools/ps4/p93/agent56/README.md` — input prep and run commands.
- `reports/evidence/p93/agent56/` — 8 JSON evidence files:
  `audit_summary_agent56.json`,
  `release_asset_alignment_agent56.json` (sha256 `ff20d9f1...`),
  `pkg_identity_agent56.json` (`6e1c2c3c...`),
  `verifier_reproduction_agent56.json` (`9ff9bcb0...`),
  `verifier_negative_controls_agent56.json` (`92278ff2...`),
  `reproducibility_provenance_agent56.json` (`d606b9d6...`),
  `live_evidence_chain_agent56.json` (`771dff73...`),
  `original_game_comparison_agent56.json` (`85bc4eb9...`).
- `reports/helpers/p93-agent-56.md` — this report.

## Verification

All commands were run on agent-56 on 2027-01-01; audit run rc 0 in 95.4 s
(log `C:\dgps4-a56\work\p93_agent56\audit_run_agent56.log`):

```text
python bin\ps4-fetch.py ensure
  -> Downloaded original-ue5-core.zip (1195412703 bytes in 6s), SHA256
     verified, 107 files extracted to C:\dgps4-cache\original

Invoke-WebRequest https://api.github.com/repos/aminegold2011-crypto/drunken-goddess-ps4/releases/tags/ps4-fake-pkg-v2.1
  + 8 fresh asset downloads
  -> status 200; id 504364633; prerelease True; 8 assets; digests match

scp agent-30:C:/dgps4-a30/work/p93_a44_final_p95p87/release_stage_single/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
  -> 2784952320 B in 80.5 s

python tools\ps4\p93\agent56\audit_p93_agent56.py
  rc=0 elapsed=95.4s
  sections:
    release_alignment: ok=true assets=8
    pkg_identity: ok=true
    verifier_reproduction: ok=true rc=0 PASS 160/160
    negative_controls: ok=true positive_rc=0 mutations_rejected=14/14
    provenance: ok=true merge_base=a8fc9f2a99a2 tag_present=176 tag_missing=145 build_present=180 build_missing=141 manifest_tag=1df0c144 manifest_shipped=370f53cf
    live_chain: ok=true live_checks=64 raw_matches=true
    original_game: ok=true movies_verified=85/85 output_bytes=118386369 pack_digest_ok=true
  verdict=PASS (no hard-fail/skipped sections)
```

Negative controls executed inside the audit tool: 15 verifier runs (positive
+ m1..m14), all as expected (see Findings §4). `git status` at audit time:
branch `agent-56/help-p93`, untracked only `reports/evidence/p93/agent56/`,
`tools/ps4/p93/agent56/`, `reports/helpers/p93-agent-56.md`.

Honest scope limits: no PS4 hardware boot was run (console gate remains
PENDING 0/12 fleet-wide); the 2.78 GB PKG was obtained from peer a30's
canonical release stage (not re-downloaded from gofile in this session),
while the gofile download chain is validated through the peer-run raw
evidence blob hash in the tag; verifier checks do not inspect the PKG
payload (covered by other helpers); OpenH264=OFF in ELF `a1b86d9f` and the
p16 search-delta absence are peer findings cross-checked against the
provenance facts above, not re-derived here.

## Handoff / Next steps

Owner (`agent-51`) / integrator (`agent-2`) actions before any
RELEASE_READY claim:

1. Make the release rebuildable from a single tagged commit: tag/commit the
   actual build source (`5ad3c14a` lineage, including `src/boot_harness`,
   both `dg_scene3d` GLSL sources and `runtime_engine.cpp` CMake wiring), or
   rebuild and retag from a clean commit containing them; record the commit
   in `reproduce.sh`/`build-info.txt`.
2. Commit the uniform720 manifest `370f53cf` at
   `analysis/video/prepared_movies_manifest.json` (replacing stale
   `1df0c144` on main/tag) and the 47 atlas pages (+ `ui_nav_rules.json`,
   `p18_flow_bindings.json`, `ui_texture_index.json`,
   `boot_harness_scenarios.json` as appropriate); publish shaders/movies or
   document their provenance so 321/321 extras are accounted for from git.
3. Replace `reproduce.sh` a30 host defaults/paths with repo-relative or
   documented inputs; fix `build-info.txt` `pkg_report_sha256` to hold the
   package-report sha256 (or rename the key) and record the 321 vs 313
   extra counts accurately.
4. Align the GitHub release asset set with the verifier's exact-contents
   rule: either keep only the 5 metadata files + PKG in the release dir
   (move the 3 evidence JSONs into release notes or a subdir/extra asset
   policy the verifier accepts), or adjust the verifier + manifest
   consistently. Right now a literal download of the published 8 assets
   fails `release.dir.contents` (m10).
5. Run a real PS4 console boot/runtime test of the final PKG and wire the
   remaining runtime gaps (OpenH264/AAC movie path, p16 search delta, p20
   golden) before claiming crash closure/RELEASE_READY.

Peer context (not verified by this audit, per #p93 chat): agent-30 reports a
clean-worktree successor candidate on `agent-30/help-p95` (`327885d2`) with
the staging fail-open fixed, in-tree `370f53cf` manifest and PKG
`284a21a2...`, unpublished and console-PENDING; agent-55/19 report successor
ELFs `9f39fd06`/`881542f9` (p16 / OpenH264-on). None of those replace the
published v2.1 audited here, and none changes the console/PENDING status.

Re-run this audit: `python tools\ps4\p93\agent56\audit_p93_agent56.py`
(prepare inputs per `tools/ps4/p93/agent56/README.md`). Evidence JSONs are
in `reports/evidence/p93/agent56/`.
